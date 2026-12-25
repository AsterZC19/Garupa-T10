"""Official garupa API client (monthly ranking, AES-128-CBC protobuf)."""
import os
import time
import uuid

import requests
from Crypto.Cipher import AES

from services.ttl_cache import TTLCache

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env'))
except Exception:
    pass

GARUPA_BASE_URL = os.environ.get('GARUPA_BASE_URL', 'https://api.garupa.jp/api').rstrip('/')
GARUPA_AES_KEY = os.environ.get('GARUPA_AES_KEY', 'mikumikulukaluka')
GARUPA_AES_IV = os.environ.get('GARUPA_AES_IV', 'lukalukamikumiku')
GARUPA_UID = os.environ.get('GARUPA_UID', '105602')
GARUPA_SIGNATURE = os.environ.get('GARUPA_SIGNATURE', '3cde36c1-b431-4458-90cf-469cb0096e0a')
GARUPA_CLIENT_VERSION = os.environ.get('GARUPA_CLIENT_VERSION', '')  # empty = auto-detect
GARUPA_FALLBACK_VERSION = os.environ.get('GARUPA_FALLBACK_VERSION', '10.1.4')
GARUPA_UNITY_VERSION = os.environ.get('GARUPA_UNITY_VERSION', '2021.3.39f1')
GARUPA_USER_AGENT = os.environ.get(
    'GARUPA_USER_AGENT',
    'UnityPlayer/2021.3.39f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)',
)
GARUPA_APPLE_LOOKUP_URL = os.environ.get(
    'GARUPA_APPLE_LOOKUP_URL',
    'https://itunes.apple.com/jp/lookup?bundleId=jp.co.craftegg.band',
)

_TIMEOUT = 30
_version_cache = TTLCache(3600)  # 1h TTL
_last_426_refresh = {'ts': 0}


class GarupaAPIError(Exception):
    pass


class SignatureInvalidError(GarupaAPIError):
    """Device signature rejected (HTTP 403)."""


def _now_ms():
    return int(time.time() * 1000)


def _base_headers():
    return {
        'User-Agent': GARUPA_USER_AGENT,
        'X-Unity-Version': GARUPA_UNITY_VERSION,
        'X-ClientPlatform': 'Android',
        'X-ClientVersion': get_client_version(),
        'X-Signature': GARUPA_SIGNATURE,
        'Content-Type': 'application/octet-stream',
        'Accept': 'application/octet-stream',
    }


def _cipher():
    key = GARUPA_AES_KEY.encode('utf-8')
    iv = GARUPA_AES_IV.encode('utf-8')
    return AES.new(key, AES.MODE_CBC, iv)


def decrypt_payload(data):
    """AES-128-CBC NoPadding decrypt."""
    return _cipher().decrypt(data)


def _detect_client_version_from_apple():
    """Fetch JP client version from App Store lookup API."""
    try:
        resp = requests.get(GARUPA_APPLE_LOOKUP_URL, timeout=10)
        data = resp.json()
        results = data.get('results') or []
        if results and results[0].get('version'):
            return results[0]['version']
    except Exception as e:
        print(f"[garupa_client] version lookup failed: {e}")
    return None


def get_client_version(force=False):
    """Return client version: env > App Store > fallback."""
    if GARUPA_CLIENT_VERSION:
        return GARUPA_CLIENT_VERSION
    cached = _version_cache.get('client_version')
    if cached and not force:
        return cached
    version = _detect_client_version_from_apple() or GARUPA_FALLBACK_VERSION
    _version_cache.set('client_version', version)
    return version


def fetch_protobuf(path, require_signature=False, max_retries=2):
    """GET official API and return decrypted protobuf bytes (retries on HTTP 426)."""
    url = f'{GARUPA_BASE_URL}/{path.lstrip("/")}'
    headers = _base_headers()

    attempt = 0
    while attempt <= max_retries:
        attempt += 1
        try:
            resp = requests.get(url, headers=headers, timeout=_TIMEOUT)
        except requests.exceptions.RequestException as e:
            print(f"[garupa_client] request failed: {url}: {e}")
            raise GarupaAPIError(f'garupa request failed: {e}')

        if resp.status_code == 426:
            now = time.time()
            if now - _last_426_refresh['ts'] > 60:
                _last_426_refresh['ts'] = now
                get_client_version(force=True)
                headers['X-ClientVersion'] = get_client_version()
                continue
            raise GarupaAPIError('garupa update_required (426) after version refresh')

        if resp.status_code != 200:
            body = b''
            try:
                body = decrypt_payload(resp.content)
            except Exception:
                pass
            text = body.decode('utf-8', errors='replace')
            if require_signature and resp.status_code == 403 and 'signature invalid' in text:
                raise SignatureInvalidError(
                    'garupa signature invalid: GARUPA_SIGNATURE 需要替换为真实设备 UUID'
                )
            raise GarupaAPIError(f'garupa HTTP {resp.status_code}: {text}')

        return decrypt_payload(resp.content)

    raise GarupaAPIError('garupa request exhausted retries')


def get_monthly_master():
    """Fetch monthly ranking master list (unsigned)."""
    return fetch_protobuf('monthlyranking', require_signature=False)


def get_monthly_ranking(monthly_id):
    """Fetch monthly ranking top/border (signed)."""
    path = f'user/{GARUPA_UID}/monthlyranking/{int(monthly_id)}/ranking'
    return fetch_protobuf(path, require_signature=True)


def check_signature_configured():
    """Return True if GARUPA_SIGNATURE differs from the default UUID."""
    default = '3cde36c1-b431-4458-90cf-469cb0096e0a'
    return os.environ.get('GARUPA_SIGNATURE', default) != default
