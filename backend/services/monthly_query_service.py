"""Monthly ranking query service (top players, chart, heatmap)."""
from collections import defaultdict

from services import monthly_repository as repo
from services.ranking_stats import _downsample_points, calculate_hourly_stats
from services.heatmap_time import (
    HEATMAP_DEFAULT_HOURS,
    HEATMAP_MAX_HOURS,
    _empty_heatmap,
    build_heatmap_response,
)
from services.timeutil import now_ms
from services.ttl_cache import TTLCache

top_players_cache = TTLCache(60)
chart_cache = TTLCache(120)
heatmap_cache = TTLCache(60)
MAX_CHART_POINTS_PER_SERIES = 300


def clear_monthly_query_cache():
    top_players_cache.clear()
    chart_cache.clear()
    heatmap_cache.clear()


def clear_monthly_heatmap_cache():
    """Clear in-memory heatmap cache only."""
    heatmap_cache.clear()


def get_top_players(monthly_id, limit=10):
    """Return monthly top-N scores with previous-hour speed stats."""
    cache_key = ('top', int(monthly_id), limit)
    cached = top_players_cache.get(cache_key)
    if cached is not None:
        return cached

    period = repo.get_monthly(int(monthly_id))
    if not period:
        return None

    current_time_ms = now_ms()
    # end_at == 0 means open-ended
    anchor_ts = current_time_ms if period.end_at == 0 or current_time_ms < period.end_at else period.end_at
    end_ts = (anchor_ts // 3600000) * 3600000
    start_ts = end_ts - 3600000
    is_new = period.start_at > start_ts

    top_scores = repo.get_monthly_top_scores(int(monthly_id), limit)
    if not top_scores:
        return []

    uids = [s.uid for s in top_scores]
    history = repo.get_monthly_history_for_uids(int(monthly_id), uids, start_ts, end_ts)
    by_uid = defaultdict(list)
    for record in history:
        by_uid[record.uid].append(record)

    player_data = []
    for score in top_scores:
        player_history = by_uid[score.uid]
        hourly_speed, run_count, average_pt = calculate_hourly_stats(
            player_history, start_ts, end_ts, is_new
        )

        player_data.append({
            'uid': score.uid,
            'name': score.name,
            'pt': score.pt,
            'rank': score.rank or 0,
            'signature': score.signature,
            'score_updated_at': score.updated_at,
            'hourly_speed': hourly_speed,
            'run_count': run_count if run_count > 0 else '-',
            'average_pt': average_pt if run_count > 0 else '-',
            'speed_rank': 0,
        })

    player_data.sort(key=lambda p: p['hourly_speed'], reverse=True)
    for index, player in enumerate(player_data):
        player['speed_rank'] = index + 1
    player_data.sort(key=lambda p: p['rank'])
    return top_players_cache.set(cache_key, player_data)


def get_chart_series(monthly_id, interval='15m'):
    """Return monthly PT chart series. interval: '15m' | '1h'."""
    cache_key = ('chart', int(monthly_id), interval)
    cached = chart_cache.get(cache_key)
    if cached is not None:
        return cached

    bucket_ms = 3600000 if interval == '1h' else 900000
    rows = repo.get_monthly_chart_points_aggregated(int(monthly_id), bucket_ms)
    if not rows:
        return {}

    user_points = defaultdict(list)
    name_map = {}
    for uid, name, bucket_ts, pt in rows:
        name_map[uid] = name or uid
        user_points[uid].append({'t': bucket_ts, 'pt': pt})

    series = {}
    for uid, points_list in user_points.items():
        points_list.sort(key=lambda p: p['t'])
        sampled = _downsample_points(points_list, MAX_CHART_POINTS_PER_SERIES)
        series[uid] = {'name': name_map.get(uid, uid), 'points': sampled}
    return chart_cache.set(cache_key, series)


def get_heatmap(monthly_id, limit=10, hours=HEATMAP_DEFAULT_HOURS, uids=None):
    """Return cached 48h monthly heatmap payload."""
    hours = min(max(1, hours), HEATMAP_MAX_HOURS)
    uid_key = tuple(sorted(str(u) for u in uids)) if uids else None
    cache_key = ('heat', int(monthly_id), limit, hours, uid_key)
    cached = heatmap_cache.get(cache_key)
    if cached is not None:
        return cached

    period = repo.get_monthly(int(monthly_id))
    if not period:
        return _empty_heatmap(hours)

    if uids:
        target_uids = [str(u) for u in uids]
    else:
        target_uids = [str(s.uid) for s in repo.get_monthly_top_scores(int(monthly_id), limit)]

    rows = repo.get_monthly_heatmap_cache_rows(int(monthly_id))
    if not rows:
        return _empty_heatmap(hours)

    return heatmap_cache.set(cache_key, build_heatmap_response(rows, target_uids, hours))
