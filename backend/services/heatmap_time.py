"""Heatmap hour-bucketing (Asia/Tokyo) and response builder.

counts[0] is oldest; ref_ts is the UTC ms start of the newest bucket.
"""
import datetime as dt
import json
from collections import defaultdict
from zoneinfo import ZoneInfo

HEATMAP_TIMEZONE = 'Asia/Tokyo'
HEATMAP_TZ = ZoneInfo(HEATMAP_TIMEZONE)
HEATMAP_DEFAULT_HOURS = 48
HEATMAP_MAX_HOURS = 96
HOUR_MS = 3600000


def _hour_floor(ts_ms):
    """Return Asia/Tokyo wall-clock hour index since epoch."""
    local = dt.datetime.fromtimestamp(ts_ms / 1000, HEATMAP_TZ)
    wall_utc = dt.datetime(
        local.year, local.month, local.day, local.hour,
        tzinfo=dt.timezone.utc,
    )
    return int(wall_utc.timestamp()) // 3600


def _hour_to_utc_ms(hour_index):
    """Convert Asia/Tokyo wall-clock hour index to UTC ms start."""
    wall_utc = dt.datetime.fromtimestamp(hour_index * 3600, dt.timezone.utc)
    offset_ms = wall_utc.astimezone(HEATMAP_TZ).utcoffset().total_seconds() * 1000
    return int(int(wall_utc.timestamp()) * 1000 - offset_ms)


def _heatmap_window(ref_now, hours):
    """Return (oldest, newest) wall-clock hour indices."""
    newest = _hour_floor(ref_now)
    return newest - (hours - 1), newest


def _activity_counts_by_uid(pts_by_uid, ref_now, hours):
    """Count new PT highs per Asia/Tokyo hour; returns uid -> list[int] (oldest first)."""
    oldest, newest = _heatmap_window(ref_now, hours)
    result = {}
    for uid, pts in pts_by_uid.items():
        pts = [p for p in pts if p[0] <= ref_now]
        if not pts:
            continue
        pts.sort(key=lambda x: x[0])
        counts = [0] * hours
        # Track monotonic peak_pt so dips/rebounds do not double-count
        peak_pt = pts[0][1]
        for cur_ts, cur_pt in pts[1:]:
            if cur_pt > peak_pt:
                h = _hour_floor(cur_ts)
                if oldest <= h <= newest:
                    counts[h - oldest] += 1
                peak_pt = cur_pt
        result[uid] = counts
    return result


def covers_window(latest_ref_ts, end_at_ms):
    """Return True if latest_ref_ts covers end_at_ms hour."""
    if latest_ref_ts is None:
        return False
    return latest_ref_ts >= _hour_to_utc_ms(_hour_floor(end_at_ms))


def _parse_counts(counts_json):
    if not counts_json:
        return None
    try:
        parsed = json.loads(counts_json)
        if isinstance(parsed, list):
            return [int(c) for c in parsed]
    except Exception:
        return None
    return None


def _empty_heatmap(hours):
    return {
        'timezone': HEATMAP_TIMEZONE,
        'hours': hours,
        'ref_ts': 0,
        'global_max': 0,
        'players': {},
    }


def build_heatmap_response(rows, target_uids, hours):
    """Assemble heatmap API payload for target_uids from cache rows."""
    stored = {}
    ref_ts = 0
    for uid, counts_json, row_ref_ts in rows:
        counts = _parse_counts(counts_json)
        if counts is None:
            continue
        stored[uid] = counts
        if row_ref_ts and row_ref_ts > ref_ts:
            ref_ts = row_ref_ts

    global_max = 0
    players = {}
    for uid in target_uids:
        counts = stored.get(uid)
        if counts is None:
            continue
        counts = counts[-hours:]
        players[uid] = {'counts': counts}
        global_max = max(global_max, max(counts))

    return {
        'timezone': HEATMAP_TIMEZONE,
        'hours': hours,
        'ref_ts': ref_ts,
        'global_max': global_max,
        'players': players,
    }
