from collections import defaultdict

from services.ranking_stats import _downsample_points, calculate_hourly_stats

from services import event_repository as repo
from services.heatmap_time import (
    HEATMAP_DEFAULT_HOURS,
    HEATMAP_MAX_HOURS,
    _empty_heatmap,
    build_heatmap_response,
)
from services.timeutil import now_ms
from services.ttl_cache import TTLCache


chart_cache = TTLCache(120)
chart_cache_ended = TTLCache(3600)  # 1h TTL
top_players_cache = TTLCache(60)
heatmap_cache = TTLCache(60)
MAX_CHART_POINTS_PER_SERIES = 300


def clear_event_query_cache():
    chart_cache.clear()
    chart_cache_ended.clear()
    top_players_cache.clear()
    heatmap_cache.clear()


def clear_event_heatmap_cache():
    """Clear in-memory heatmap cache only."""
    heatmap_cache.clear()


def get_chart_series(event_id, interval='15m'):
    cache_key = (str(event_id), interval)
    cached = chart_cache.get(cache_key)
    if cached is not None:
        return cached
    cached = chart_cache_ended.get(cache_key)
    if cached is not None:
        return cached

    event = repo.get_event(event_id)
    current_time_ms = now_ms()
    is_old_event = (
        event and event.end_at > 0
        and current_time_ms > event.end_at + 24 * 3600 * 1000
    )

    rows = repo.get_chart_data_cache(event_id, interval)

    if not rows:
        if is_old_event:
            return {}

        bucket_ms = 3600000 if interval == '1h' else 900000
        rows = repo.get_chart_history_aggregated(event_id, bucket_ms)
        if not rows:
            rows = repo.get_chart_history_aggregated_fallback(event_id, bucket_ms)
        if not rows:
            return {}

    # rows: (uid, name, bucket_ts, pt)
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

    if is_old_event:
        return chart_cache_ended.set(cache_key, series)
    return chart_cache.set(cache_key, series)


def get_top_players(event_id, limit=10):
    cache_key = (str(event_id), limit)
    cached = top_players_cache.get(cache_key)
    if cached is not None:
        return cached

    event = repo.get_event(event_id)
    if not event:
        return None

    current_time_ms = now_ms()
    anchor_ts = current_time_ms if current_time_ms < event.end_at else event.end_at
    end_ts = (anchor_ts // 3600000) * 3600000
    start_ts = end_ts - 3600000
    is_new_event = event.start_at > start_ts

    top_scores = repo.get_top_scores(event_id, limit)
    if not top_scores:
        return []

    top_player_uids = [score.uid for score in top_scores]
    history_records = repo.get_history_for_uids(event_id, top_player_uids, start_ts, end_ts)

    scores_by_uid = defaultdict(list)
    for record in history_records:
        scores_by_uid[record.uid].append(record)

    player_data = []
    for index, score in enumerate(top_scores):
        player_history = scores_by_uid[score.uid]
        hourly_speed, run_count, average_pt = calculate_hourly_stats(
            player_history, start_ts, end_ts, is_new_event
        )

        player_data.append({
            'uid': score.uid,
            'name': score.name,
            'pt': score.pt,
            'rank': score.rank or index + 1,
            'signature': score.signature,
            'score_updated_at': score.updated_at,
            'hourly_speed': hourly_speed,
            'run_count': run_count if run_count > 0 else '-',
            'average_pt': average_pt if run_count > 0 else '-',
            'speed_rank': 0
        })

    player_data.sort(key=lambda player: player['hourly_speed'], reverse=True)
    for index, player in enumerate(player_data):
        player['speed_rank'] = index + 1

    player_data.sort(key=lambda player: player['rank'])
    return top_players_cache.set(cache_key, player_data)


# 48h heatmap


def get_heatmap(event_id, limit=10, hours=HEATMAP_DEFAULT_HOURS, uids=None):
    """Return cached 48h heatmap counts for target UIDs (or top limit by PT)."""
    hours = min(max(1, hours), HEATMAP_MAX_HOURS)
    uid_key = tuple(sorted(str(u) for u in uids)) if uids else None
    cache_key = ('cached', str(event_id), limit, hours, uid_key)
    cached = heatmap_cache.get(cache_key)
    if cached is not None:
        return cached

    event = repo.get_event(event_id)
    if not event:
        return _empty_heatmap(hours)

    if uids:
        target_uids = [str(u) for u in uids]
    else:
        target_uids = [str(s.uid) for s in repo.get_top_scores(event_id, limit)]

    rows = repo.get_heatmap_cache_rows(event_id)
    if not rows:
        return _empty_heatmap(hours)

    return heatmap_cache.set(cache_key, build_heatmap_response(rows, target_uids, hours))
