"""Monthly ranking ingestion from GarupaSpeedTracker API."""
from services import tracker_client, monthly_repository as repo
from services.timeutil import now_ms
from services.player_name_history import record_names
from services.ranking_snapshot import latest_snapshot_by_uid
from services.tracker_client import TrackerError

BESTDORI = "https://bestdori.com"
# Use logo.png (banner.png is a shared placeholder)
MONTHLY_BANNER_PATH = "/assets/jp/event/{asset}/images_rip/logo.png"


def resolve_banner_url(asset_bundle_name):
    if not asset_bundle_name:
        return None
    return f"{BESTDORI}{MONTHLY_BANNER_PATH.format(asset=asset_bundle_name)}"


def _server_value(arr, index=0):
    """Return server entry from 5-element array (default 0=jp)."""
    if not arr:
        return None
    if isinstance(arr, list):
        val = arr[index] if index < len(arr) else arr[0]
        return val
    return arr


def ingest_monthly_master_list():
    """Fetch and upsert monthly periods from tracker info.json."""
    data = tracker_client.get_monthly_info()
    count = 0
    for mid_str, meta in (data or {}).items():
        try:
            mid = int(mid_str)
        except (TypeError, ValueError):
            continue
        if not isinstance(meta, dict):
            continue
        repo.upsert_monthly(
            monthly_id=mid,
            name=_server_value(meta.get('monthlyRankingName')) or f'月度 {mid}',
            start_at=int(_server_value(meta.get('startAt')) or 0),
            end_at=int(_server_value(meta.get('endAt')) or 0),
            banner_url=resolve_banner_url(meta.get('assetBundleName')),
            description=None,
        )
        count += 1
    return count


def _user_name_map(users):
    return {str(u.get('uid')): (u.get('name') or '') for u in (users or []) if u.get('uid')}


def _latest_scores_from_snapshot(monthly_id, points, users):
    """Build current top score rows from the latest snapshot timestamp."""
    user_map = {}
    for u in users:
        uid = str(u.get('uid'))
        if uid:
            user_map[uid] = u

    latest_by_uid = latest_snapshot_by_uid(points)

    now_ts = now_ms()
    rows = []
    for uid, point in latest_by_uid.items():
        ts, pt = point['timestamp'], point['pt']
        u = user_map.get(uid, {})
        rows.append({
            'monthly_id': monthly_id,
            'uid': uid,
            'name': u.get('name') or '',
            'pt': pt,
            'rank': 0,  # assigned by PT sort below
            'signature': u.get('introduction') or '',
            'degree_id': None,
            'updated_at': ts or now_ts,
        })
    rows.sort(key=lambda r: r['pt'], reverse=True)
    for i, r in enumerate(rows, start=1):
        r['rank'] = i
    return rows


def refresh_monthly_top(monthly_id):
    """Replace MonthlyScore and append new MonthlyChartPoint rows."""
    monthly_id = int(monthly_id)
    try:
        snapshot = tracker_client.get_monthly_top(monthly_id)
    except TrackerError as e:
        print(f"[monthly_ingestion] monthly={monthly_id} skipped: {e}")
        return 0

    points = snapshot.get('points') or []
    users = snapshot.get('users') or []
    record_names(users, source=f'monthly:{tracker_client.TRACKER_SERVER}:{monthly_id}')
    if not points:
        return 0

    score_rows = _latest_scores_from_snapshot(monthly_id, points, users)
    if score_rows:
        repo.replace_monthly_scores(monthly_id, score_rows)

    # Filter per-uid max ts so mid-month entrants keep earlier points
    last_ts_by_uid = repo.get_monthly_last_stored_ts_by_uid(monthly_id)
    name_map = _user_name_map(users)
    new_points = []
    for p in points:
        ts = int(p.get('time') or p.get('timestamp') or 0)
        uid = str(p.get('uid'))
        if ts <= last_ts_by_uid.get(uid, 0):
            continue
        new_points.append({
            'uid': uid,
            'name': name_map.get(uid, ''),
            'timestamp': ts,
            'pt': int(p.get('value') or 0),
        })
    if not new_points:
        return 0
    return repo.append_monthly_chart_points_if_missing(monthly_id, new_points)


def backfill_monthly_history(monthly_id):
    """Backfill all history points for monthly_id."""
    monthly_id = int(monthly_id)
    try:
        snapshot = tracker_client.get_monthly_top(monthly_id, force=True)
    except TrackerError as e:
        print(f"[monthly_ingestion] monthly={monthly_id} backfill skipped: {e}")
        return 0

    points = snapshot.get('points') or []
    users = snapshot.get('users') or []
    record_names(users, source=f'monthly:{tracker_client.TRACKER_SERVER}:{monthly_id}')
    if not points:
        return 0

    score_rows = _latest_scores_from_snapshot(monthly_id, points, users)
    if score_rows:
        repo.replace_monthly_scores(monthly_id, score_rows)

    name_map = _user_name_map(users)
    rows = [{
        'uid': str(p.get('uid')),
        'name': name_map.get(str(p.get('uid')), ''),
        'timestamp': int(p.get('time') or p.get('timestamp') or 0),
        'pt': int(p.get('value') or 0),
    } for p in points if p.get('time') or p.get('timestamp')]
    return repo.append_monthly_chart_points_if_missing(monthly_id, rows)


def record_active_monthly_top():
    """Refresh the active monthly period; returns 0 if none active."""
    current = repo.get_current_or_latest_monthly()
    if not current:
        return 0
    if not repo.is_monthly_period_active(current):
        return 0
    return refresh_monthly_top(current.monthly_id)
