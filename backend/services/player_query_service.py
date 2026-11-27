import os
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from services.bestdori_client import client
from services.ttl_cache import TTLCache
from services.player_name_history import record_names, get_name_history


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAYER_DB_PATH = os.path.join(BASE_DIR, 'players.db')

player_cache = TTLCache(60)
card_cache = TTLCache(3600)  # 1 hour TTL, bounded
characters_cache = TTLCache(24 * 3600)
area_items_cache = TTLCache(24 * 3600)


def get_card_data(card_id):
    cached = card_cache.get(card_id)
    if cached is not None:
        return cached
    data = client.get_card(card_id)
    if data:
        card_cache.set(card_id, data)
    return data


def get_characters():
    cached = characters_cache.get('characters')
    if cached is not None:
        return cached
    data = client.get_characters()
    if data:
        return characters_cache.set('characters', data)
    return {}


def get_area_items():
    cached = area_items_cache.get('area_items')
    if cached is not None:
        return cached
    data = client.get_area_items()
    if data:
        return area_items_cache.set('area_items', data)
    return {}


def get_localized_name(value):
    if isinstance(value, list):
        for index in (3, 2, 0, 1):
            if index < len(value) and value[index]:
                return value[index]
        for item in value:
            if item:
                return item
        return ''
    return str(value) if value else ''


def get_localized_names(value, fallback_id=''):
    if isinstance(value, list):
        default_name = get_localized_name(value)
        jp = value[0] if len(value) > 0 and value[0] else None
        en = value[1] if len(value) > 1 and value[1] else None
        tw = value[2] if len(value) > 2 and value[2] else None
        cn = value[3] if len(value) > 3 and value[3] else None
        return {
            'zh': cn or tw or default_name or f'道具 {fallback_id}',
            'ja': jp or default_name or f'エリアアイテム {fallback_id}',
            'en': en or jp or default_name or f'Area Item {fallback_id}',
        }
    if value:
        text = str(value)
        return {'zh': text, 'ja': text, 'en': text}
    return {
        'zh': f'道具 {fallback_id}',
        'ja': f'エリアアイテム {fallback_id}',
        'en': f'Area Item {fallback_id}',
    }


def extract_area_item_levels(profile):
    area_items_meta = get_area_items()
    enabled_area_items = profile.get('enabledUserAreaItems', {}).get('entries', [])
    items_by_id = {}

    for item in enabled_area_items:
        item_id = str(item.get('areaItemCategory'))
        if not item_id or item_id == 'None':
            continue

        level = item.get('level') or 0
        meta = area_items_meta.get(item_id) or {}
        raw_name = meta.get('areaItemName') or meta.get('name')
        name = get_localized_name(raw_name) or f'道具 {item_id}'
        existing = items_by_id.get(item_id)
        if existing and existing['level'] >= level:
            continue

        items_by_id[item_id] = {
            'id': item_id,
            'name': name,
            'names': get_localized_names(raw_name, item_id),
            'level': level
        }

    return sorted(items_by_id.values(), key=lambda row: int(row['id']) if row['id'].isdigit() else row['id'])


def calculate_bp(profile):
    main_deck = profile.get('mainDeckUserSituations', {}).get('entries', [])
    if not main_deck:
        return None, []

    characters = get_characters()
    area_items_meta = get_area_items()
    enabled_area_items = profile.get('enabledUserAreaItems', {}).get('entries', [])

    total_perf, total_tech, total_vis = 0, 0, 0
    enriched_cards = []
    card_list = []
    card_ids = [entry['situationId'] for entry in main_deck]
    with ThreadPoolExecutor(max_workers=min(5, len(card_ids))) as executor:
        card_data_map = dict(zip(card_ids, executor.map(get_card_data, card_ids)))

    for entry in main_deck:
        card_id = entry['situationId']
        card_data = card_data_map.get(card_id)
        if not card_data:
            enriched_cards.append({"situationId": card_id})
            continue

        char_id = str(card_data.get('characterId'))
        band_id = int(characters.get(char_id, {}).get('bandId', 0))
        attr = card_data.get('attribute')

        base_stats_map = card_data.get('stat', {}).get(str(entry['level']), {})
        p = base_stats_map.get('performance', 0)
        t = base_stats_map.get('technique', 0)
        v = base_stats_map.get('visual', 0)

        append = entry.get('userAppendParameter', {})
        p += append.get('performance', 0) + append.get('characterPotentialPerformance', 0) + append.get('characterBonusPerformance', 0)
        t += append.get('technique', 0) + append.get('characterPotentialTechnique', 0) + append.get('characterBonusTechnique', 0)
        v += append.get('visual', 0) + append.get('characterPotentialVisual', 0) + append.get('characterBonusVisual', 0)

        card_list.append({
            'p': p, 't': t, 'v': v,
            'attr': attr, 'band_id': band_id,
            'data': card_data, 'entry': entry
        })

    for card in card_list:
        card_p, card_t, card_v = card['p'], card['t'], card['v']
        bonus_p, bonus_t, bonus_v = 0, 0, 0

        for item in enabled_area_items:
            item_id = str(item.get('areaItemCategory'))
            item_lv = item.get('level')
            meta = area_items_meta.get(item_id)
            if not meta:
                continue

            target_attrs = meta.get('targetAttributes', [])
            target_bands = [int(b) for b in meta.get('targetBandIds', [])]
            if card['attr'] not in target_attrs or card['band_id'] not in target_bands:
                continue

            p_rate = meta.get('performance', {}).get(str(item_lv), [0])[0]
            t_rate = meta.get('technique', {}).get(str(item_lv), [0])[0]
            v_rate = meta.get('visual', {}).get(str(item_lv), [0])[0]

            bonus_p += card_p * p_rate / 100
            bonus_t += card_t * t_rate / 100
            bonus_v += card_v * v_rate / 100

        total_perf += card_p + bonus_p
        total_tech += card_t + bonus_t
        total_vis += card_v + bonus_v

        append = card['entry'].get('userAppendParameter', {})
        card_bonus = sum(append.get(key, 0) for key in (
            'characterPotentialPerformance',
            'characterPotentialTechnique',
            'characterPotentialVisual',
            'characterBonusPerformance',
            'characterBonusTechnique',
            'characterBonusVisual'
        ))

        enriched_cards.append({
            "situationId": card['entry']['situationId'],
            "rarity": card['data'].get('rarity'),
            "attribute": card['attr'],
            "bandId": card['band_id'],
            "trainingStatus": card['entry'].get('trainingStatus') == 'done',
            "resourceSetName": card['data'].get('resourceSetName'),
            "rip_id": str(card['entry']['situationId'] // 50).zfill(3),
            "skillLevel": card['entry'].get('skillLevel', 1),
            "limitBreakRank": card['entry'].get('limitBreakRank', 0),
            "cardBonus": int(card_bonus)
        })

    return {
        'performance': int(total_perf),
        'technique': int(total_tech),
        'visual': int(total_vis),
        'total': int(total_perf + total_tech + total_vis)
    }, enriched_cards


def init_player_db():
    with sqlite3.connect(PLAYER_DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS players (
                uid INTEGER PRIMARY KEY,
                name TEXT,
                last_updated INTEGER,
                t10_events TEXT
            )
        ''')
        conn.commit()


def get_player(uid):
    cached = player_cache.get(uid)
    if cached is not None:
        return {**cached, "name_history": get_name_history(uid)}

    now = time.time()
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            profile_future = executor.submit(client.get_player_profile, uid)
            cheer_future = executor.submit(client.get_player_cheer, uid)
            profile_response = profile_future.result()
            cheer_response = cheer_future.result()

        api_data = (profile_response or {}).get('data', {})
        if not api_data or not api_data.get('profile'):
            return None

        profile = api_data.get('profile', {})
        player_name = profile.get('user', {}).get('name') or profile.get('userName')

        record_names([{'uid': uid, 'name': player_name}])

        t10_events = []
        cheer_data = (cheer_response or {}).get('data', [])
        for event in cheer_data:
            ranking = event.get('ranking')
            event_id = event.get('eventId')
            if (
                event_id is not None
                and str(event_id) != '5001'
                and isinstance(ranking, int)
                and not isinstance(ranking, bool)
                and 1 <= ranking <= 10
            ):
                t10_events.append({
                    "event_id": event_id,
                    "rank": ranking
                })
        t10_events.sort(key=lambda x: x['event_id'], reverse=True)

        bp_data, enriched_cards = calculate_bp(profile)
        player_data = {
            "uid": uid,
            "name": player_name,
            "name_history": get_name_history(uid),
            "last_updated": int(now),
            "t10_events": t10_events,
            "profile": profile,
            "bp": bp_data,
            "enriched_cards": enriched_cards,
            "area_items": extract_area_item_levels(profile)
        }
        return player_cache.set(uid, player_data)
    except Exception as e:
        print(f"An unexpected error occurred in get_player for UID {uid}: {e}")
        return None
