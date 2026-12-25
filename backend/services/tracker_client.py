"""GarupaSpeedTracker HTTP client (monthly ranking)."""
import os
import requests

from services.ttl_cache import TTLCache
from services.data_source_config import GARUPA_TRACKER_BASE, MONTHLY_INFO_API_URL, MONTHLY_TOP_API_URL

# 0=jp, 1=en, 2=tw, 3=cn
TRACKER_SERVER = int(os.environ.get('GARUPA_TRACKER_SERVER', '0'))
TRACKER_TIMEOUT = int(os.environ.get('GARUPA_TRACKER_TIMEOUT', '30'))

_info_cache = TTLCache(300)
_top_cache = TTLCache(30)


class TrackerError(Exception):
    pass


def _get_json(path, params=None, timeout=TRACKER_TIMEOUT, *, url=None):
    url = url or f'{GARUPA_TRACKER_BASE}/{path.lstrip("/")}'
    try:
        resp = requests.get(url, params=params, timeout=timeout)
    except requests.exceptions.RequestException as e:
        raise TrackerError(f'tracker request failed: {url}: {e}') from e
    if resp.status_code != 200:
        raise TrackerError(f'tracker HTTP {resp.status_code}: {url}')
    try:
        return resp.json()
    except Exception as e:
        raise TrackerError(f'tracker invalid json: {url}: {e}') from e


def get_monthly_info(force=False):
    """GET monthlyRanking/info.json."""
    if not force:
        cached = _info_cache.get('info')
        if cached is not None:
            return cached
    data = _get_json('monthlyRanking/info.json', url=MONTHLY_INFO_API_URL)
    return _info_cache.set('info', data or {})


def get_monthly_top(monthly_id, force=False):
    """GET monthlyRanking/top for monthly_id."""
    cache_key = ('top', int(monthly_id))
    if not force:
        cached = _top_cache.get(cache_key)
        if cached is not None:
            return cached
    data = _get_json('monthlyRanking/top', {
        'server': TRACKER_SERVER,
        'monthlyId': int(monthly_id),
    }, url=MONTHLY_TOP_API_URL)
    if data is None:
        data = {'points': [], 'users': []}
    return _top_cache.set(cache_key, data)
