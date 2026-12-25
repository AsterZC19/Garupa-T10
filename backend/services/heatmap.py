"""Event heatmap cache computation (Asia/Tokyo hourly buckets)."""
import json
from collections import defaultdict

from services import event_repository as repo
from services.bestdori_client import client
from services.heatmap_time import (
    HEATMAP_MAX_HOURS,
    _activity_counts_by_uid,
    _heatmap_window,
    _hour_to_utc_ms,
    covers_window,
)
from services.timeutil import now_ms

TOP_UID_COUNT = 10


def _select_target_uids(event_id, latest_pt, top_count=TOP_UID_COUNT):
    """Prefer current scores top-N UIDs, falling back to latest_pt."""
    top_scores = repo.get_top_scores(event_id, top_count)
    target_uids = [str(s.uid) for s in top_scores]
    if len(target_uids) >= top_count:
        return target_uids[:top_count]
    seen = set(target_uids)
    for uid, _ in sorted(latest_pt.items(), key=lambda kv: kv[1][1], reverse=True):
        if uid not in seen:
            target_uids.append(uid)
            seen.add(uid)
            if len(target_uids) >= top_count:
                break
    return target_uids


def _store_heatmap_cache(event_id, pts_by_uid, latest_pt, event_end, hours):
    """Compute and store heatmap counts from pts_by_uid; return stored count."""
    ref_now = max(v[0] for v in latest_pt.values())
    if event_end is not None and ref_now > event_end:
        ref_now = event_end

    counts_by_uid = _activity_counts_by_uid(pts_by_uid, ref_now, hours)
    if not counts_by_uid:
        return None

    target_uids = _select_target_uids(event_id, latest_pt, TOP_UID_COUNT)
    newest = _heatmap_window(ref_now, hours)[1]
    ref_ts = _hour_to_utc_ms(newest)

    rows = []
    for uid in target_uids:
        counts = counts_by_uid.get(uid)
        if counts is None:
            continue
        rows.append((uid, json.dumps(counts), ref_ts))

    if not rows:
        return None

    repo.replace_heatmap_cache(event_id, rows)
    return len(rows)


def heatmap_cache_has_all_top_uids(event_id, top_count=TOP_UID_COUNT):
    """Return True if event_heatmap_cache covers current top-N UIDs."""
    top_scores = repo.get_top_scores(event_id, top_count)
    if not top_scores:
        return True
    cached_uids = {uid for uid, _, _ in repo.get_heatmap_cache_rows(event_id)}
    return all(str(s.uid) in cached_uids for s in top_scores)


def has_unpruned_heatmap_history(event, hours=HEATMAP_MAX_HOURS):
    """Return True if local PlayerScoreHistory has not been pruned to the tail."""
    if not event:
        return False
    ref_upper = now_ms()
    if event.end_at and event.end_at > 0:
        ref_upper = min(ref_upper, event.end_at)
    min_ts = repo.get_event_min_history_ts(event.event_id)
    if not min_ts:
        return False
    # Pruned if event spans >4h but earliest point is within 2h of end
    if event.start_at and event.start_at < ref_upper - 4 * 3600000 and min_ts > ref_upper - 2 * 3600000:
        return False
    return True


def compute_heatmap_cache(event_id, hours=HEATMAP_MAX_HOURS):
    """Fetch 60s eventtop points and persist top-10 heatmap cache."""
    event_id = str(event_id)
    top_json = client.get_event_top_data(event_id, server='jp', interval=60000)
    points = top_json.get('points', []) if top_json else []
    if not points:
        return None

    event = repo.get_event(event_id)
    event_end = event.end_at if event and event.end_at and event.end_at > 0 else None

    pts_by_uid = defaultdict(list)
    latest_pt = {}
    for p in points:
        uid = str(p.get('uid'))
        ts = int(p['time'])
        val = int(p['value'])
        pts_by_uid[uid].append((ts, val))
        if uid not in latest_pt or ts > latest_pt[uid][0]:
            latest_pt[uid] = (ts, val)

    return _store_heatmap_cache(event_id, pts_by_uid, latest_pt, event_end, hours)


def heatmap_cache_covers_window(event_id, end_at_ms):
    """Return True if cache covers the event end hour."""
    latest_ref_ts = repo.get_heatmap_cache_latest_ref_ts(event_id)
    return covers_window(latest_ref_ts, end_at_ms)


def compute_event_heatmap_cache_from_db(event_id, hours=HEATMAP_MAX_HOURS):
    """Recompute event heatmap cache from local PlayerScoreHistory."""
    event_id = str(event_id)
    event = repo.get_event(event_id)
    if not event:
        return None

    ref_upper = now_ms()
    event_end = event.end_at if event.end_at and event.end_at > 0 else None
    if event_end is not None:
        ref_upper = min(ref_upper, event_end)
    start_ts = ref_upper - (hours + 4) * 3600000  # 4h baseline buffer

    rows = repo.get_chart_history(event_id, start_ts=start_ts, end_ts=ref_upper)
    if not rows:
        return None

    pts_by_uid = defaultdict(list)
    latest_pt = {}
    for row in rows:
        uid = str(row.uid)
        ts = int(row.timestamp)
        val = int(row.pt)
        pts_by_uid[uid].append((ts, val))
        if uid not in latest_pt or ts > latest_pt[uid][0]:
            latest_pt[uid] = (ts, val)

    return _store_heatmap_cache(event_id, pts_by_uid, latest_pt, event_end, hours)
