"""Monthly ranking routes.

GET /api/monthly/
GET /api/monthly/current
GET /api/monthly/<monthly_id>
GET /api/monthly/<monthly_id>/top_players
GET /api/monthly/<monthly_id>/chart
GET /api/monthly/<monthly_id>/heatmap
"""
from concurrent.futures import ThreadPoolExecutor
import threading
import time

from flask import Blueprint, current_app, jsonify, request

from services.monthly_ingestion import (
    backfill_monthly_history,
    ingest_monthly_master_list,
    refresh_monthly_top,
)
from services.monthly_query_service import (
    clear_monthly_query_cache,
    clear_monthly_heatmap_cache,
    get_chart_series,
    get_heatmap,
    get_top_players,
)
from services.monthly_heatmap import compute_monthly_heatmap_cache
from services.heatmap_time import HEATMAP_MAX_HOURS
from services.timeutil import now_ms
from services import monthly_repository as repo

monthly_bp = Blueprint('monthly', __name__)

_refresh_executor = ThreadPoolExecutor(max_workers=1)
_last_master_ingest = {'ts': 0}
_last_top_refresh = {}
_last_heatmap_refresh = {}
_last_missing_uid_recompute = {}
_last_backfill = {}
_heatmap_recompute_lock = threading.Lock()
REFRESH_COOLDOWN = 30
MASTER_INGEST_TTL = 3600  # s


def _bg_top_refresh(app, monthly_id):
    try:
        with app.app_context():
            app.logger.info(f"Monthly background top refresh for {monthly_id}...")
            refresh_monthly_top(monthly_id)
            clear_monthly_query_cache()
    except Exception as e:
        _last_top_refresh[monthly_id] = 0
        app.logger.error(f"Monthly top refresh failed for {monthly_id}: {e}")


def _bg_backfill(app, monthly_id):
    """Backfill monthly history in background on the shared single-thread executor."""
    try:
        with app.app_context():
            app.logger.info(f"Monthly background backfill for {monthly_id}...")
            backfill_monthly_history(monthly_id)
            clear_monthly_query_cache()
    except Exception as e:
        _last_backfill[monthly_id] = 0
        app.logger.error(f"Monthly backfill failed for {monthly_id}: {e}")


def _bg_heatmap_refresh(app, monthly_id):
    try:
        with app.app_context():
            app.logger.info(f"Monthly background heatmap refresh for {monthly_id}...")
            with _heatmap_recompute_lock:
                compute_monthly_heatmap_cache(monthly_id)
            clear_monthly_query_cache()
    except Exception as e:
        _last_heatmap_refresh[monthly_id] = 0
        app.logger.error(f"Monthly heatmap refresh failed for {monthly_id}: {e}")


def _recompute_monthly_heatmap_if_stale(monthly_id):
    """Recompute active monthly heatmap cache if newer snapshots exist."""
    with _heatmap_recompute_lock:
        max_snapshot_ts = repo.get_monthly_last_stored_ts(monthly_id)
        if not max_snapshot_ts:
            return
        cache_updated_at = repo.get_monthly_heatmap_latest_updated_at(monthly_id)
        if cache_updated_at is not None and max_snapshot_ts <= cache_updated_at:
            return
        if compute_monthly_heatmap_cache(monthly_id) is not None:
            clear_monthly_heatmap_cache()


def _recompute_monthly_heatmap_for_missing_uids(monthly_id, missing_uids):
    """Recompute monthly heatmap cache from local DB for missing UIDs."""
    last_by_uid = repo.get_monthly_last_stored_ts_by_uid(monthly_id)
    max_missing_ts = max((last_by_uid.get(str(u), 0) for u in missing_uids), default=0)
    if not max_missing_ts:
        return False

    attempt_key = (int(monthly_id), tuple(sorted(str(u) for u in missing_uids)))
    with _heatmap_recompute_lock:
        if _last_missing_uid_recompute.get(attempt_key) == max_missing_ts:
            return False
        if len(_last_missing_uid_recompute) > 100:
            _last_missing_uid_recompute.clear()
        _last_missing_uid_recompute[attempt_key] = max_missing_ts
        if compute_monthly_heatmap_cache(monthly_id) is not None:
            clear_monthly_heatmap_cache()
            return True
    return False


def _int_arg(value, default, min_value=None, max_value=None):
    """Parse int query param with fallback and optional [min_value, max_value] clamp."""
    try:
        val = int(value)
    except (TypeError, ValueError):
        val = default
    if min_value is not None and val < min_value:
        val = min_value
    if max_value is not None and val > max_value:
        val = max_value
    return val


def _ensure_master_ingested():
    """Fetch master list if DB is empty or TTL expired."""
    now = time.time()
    if repo.count_monthly() > 0 and now - _last_master_ingest['ts'] < MASTER_INGEST_TTL:
        return True
    try:
        count = ingest_monthly_master_list()
        _last_master_ingest['ts'] = now
        clear_monthly_query_cache()
        return count > 0
    except Exception as e:
        current_app.logger.error(f"Monthly master ingest failed: {e}")
        return repo.count_monthly() > 0


@monthly_bp.route('/', methods=['GET'])
def list_monthly():
    _ensure_master_ingested()
    return jsonify([repo.serialize_monthly(p) for p in repo.list_monthly()])


@monthly_bp.route('/current', methods=['GET'])
def current_monthly():
    _ensure_master_ingested()
    period = repo.get_current_or_latest_monthly()
    if not period:
        return jsonify({'error': 'no monthly ranking'}), 404
    return jsonify(repo.serialize_monthly(period))


@monthly_bp.route('/<int:monthly_id>', methods=['GET'])
def get_monthly(monthly_id):
    _ensure_master_ingested()
    period = repo.get_monthly(monthly_id)
    if not period:
        try:
            ingest_monthly_master_list()
            period = repo.get_monthly(monthly_id)
        except Exception as e:
            current_app.logger.error(f"Monthly ingest failed for {monthly_id}: {e}")
    if not period:
        return jsonify({'error': 'monthly not found'}), 404
    return jsonify(repo.serialize_monthly(period))


@monthly_bp.route('/<int:monthly_id>/top_players', methods=['GET'])
def get_monthly_top_players(monthly_id):
    limit = _int_arg(request.args.get('limit'), 10, min_value=1, max_value=50)
    period = repo.get_monthly(monthly_id)
    if not period:
        return jsonify({'error': 'monthly not found'}), 404

    current_time_ms = now_ms()
    is_active = repo.is_monthly_period_active(period, current_time_ms)
    force_refresh = request.args.get('force') == 'true'
    now = time.time()
    last = _last_top_refresh.get(monthly_id, 0)
    if (is_active or force_refresh) and now - last >= REFRESH_COOLDOWN:
        _last_top_refresh[monthly_id] = now
        _refresh_executor.submit(_bg_top_refresh, current_app._get_current_object(), monthly_id)

    if repo.get_monthly_last_stored_ts(monthly_id) == 0:
        if now - _last_backfill.get(monthly_id, 0) >= REFRESH_COOLDOWN:
            _last_backfill[monthly_id] = now
            _refresh_executor.submit(_bg_backfill, current_app._get_current_object(), monthly_id)

    player_data = get_top_players(monthly_id, limit)
    if player_data is None:
        return jsonify({'error': 'monthly not found'}), 404
    return jsonify(player_data)


@monthly_bp.route('/<int:monthly_id>/chart', methods=['GET'])
def get_monthly_chart(monthly_id):
    interval = request.args.get('interval', '15m')
    if not repo.get_monthly(monthly_id):
        return jsonify({'error': 'monthly not found'}), 404
    return jsonify(get_chart_series(monthly_id, interval))


@monthly_bp.route('/<int:monthly_id>/heatmap', methods=['GET'])
def get_monthly_heatmap(monthly_id):
    limit = _int_arg(request.args.get('limit'), 10, min_value=1, max_value=50)
    hours = _int_arg(request.args.get('hours'), 48, min_value=1, max_value=HEATMAP_MAX_HOURS)
    uids_raw = request.args.get('uids', '')
    uids = [u for u in uids_raw.split(',') if u] if uids_raw else None

    period = repo.get_monthly(monthly_id)
    if not period:
        return jsonify({'error': 'monthly not found'}), 404

    current_time_ms = now_ms()
    if repo.is_monthly_period_active(period, current_time_ms):
        _recompute_monthly_heatmap_if_stale(monthly_id)

    result = get_heatmap(monthly_id, limit=limit, hours=hours, uids=uids)

    expected_uids = [str(u) for u in uids] if uids else [str(s.uid) for s in repo.get_monthly_top_scores(monthly_id, limit)]
    missing_uids = [u for u in expected_uids if u not in result['players']]
    if missing_uids and _recompute_monthly_heatmap_for_missing_uids(monthly_id, missing_uids):
        result = get_heatmap(monthly_id, limit=limit, hours=hours, uids=uids)

    if result['ref_ts'] == 0:
        worthwhile = repo.is_monthly_period_active(period, current_time_ms) or (
            period.end_at > 0 and 0 < (current_time_ms - period.end_at) <= 7 * 24 * 3600 * 1000
        )
        if worthwhile:
            now = time.time()
            if now - _last_heatmap_refresh.get(monthly_id, 0) >= REFRESH_COOLDOWN:
                _last_heatmap_refresh[monthly_id] = now
                _refresh_executor.submit(_bg_heatmap_refresh, current_app._get_current_object(), monthly_id)

    return jsonify(result)
