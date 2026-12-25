"""Offline regressions for heatmap cache self-healing after T10 cheater purge."""
import json
import sys
import os
import unittest
from unittest.mock import patch

from flask import Flask

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from models import db, Event, EventHeatmapCache, PlayerScoreHistory, Score
from routes import events as events_route
from routes.events import events_bp
from services import event_query_service, heatmap as heatmap_service
from scripts import rebuild_t10_data
import scheduler


class HeatmapCacheSelfHealTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        app.config['SQLALCHEMY_BINDS'] = {'degrees': 'sqlite:///:memory:'}
        app.config['TESTING'] = True
        app.register_blueprint(events_bp, url_prefix='/api/events')
        db.init_app(app)
        self.app = app
        self.client = app.test_client()
        self.context = app.app_context()
        self.context.push()
        db.create_all()

        event_query_service.clear_event_query_cache()
        events_route._last_heatmap_refresh_time.clear()
        events_route._last_missing_uid_recompute.clear()

        # Ended event 349: start_at=1000h ago, end_at=10h ago
        self.now_ms = 1_800_000_000_000
        self.end_at = self.now_ms - 10 * 3600_000
        self.start_at = self.end_at - 150 * 3600_000
        db.session.add(Event(
            event_id='349',
            name='Test Event 349',
            start_at=self.start_at,
            end_at=self.end_at,
            updated_at=self.now_ms,
        ))

        # Current T10 in scores: 9 original + replacement 68007276 (cheater 119307291 purged)
        self.current_uids = [f'u{i}' for i in range(1, 10)] + ['68007276']
        for idx, uid in enumerate(self.current_uids, start=1):
            pt = 50_000_000 - idx * 1_000_000
            db.session.add(Score(
                event_id='349',
                uid=uid,
                name=f'Player {uid}',
                pt=pt,
                rank=idx,
                updated_at=self.end_at + 60_000,
            ))

        # Stale event_heatmap_cache: still has old 10 UIDs (cheater 119307291, missing 68007276)
        stale_uids = [f'u{i}' for i in range(1, 10)] + ['119307291']
        stale_counts = json.dumps([0] * 96)
        stale_ref_ts = self.end_at - 50 * 3600_000
        for uid in stale_uids:
            db.session.add(EventHeatmapCache(
                event_id='349',
                uid=uid,
                counts=stale_counts,
                ref_ts=stale_ref_ts,
                updated_at=self.end_at - 50 * 3600_000,
            ))

        # PlayerScoreHistory: unpruned history for current_uids AND cheater 119307291 (with higher PT!)
        t0 = self.end_at - 10 * 3600_000
        t1 = self.end_at - 2 * 3600_000
        t2 = self.end_at - 1 * 3600_000
        for uid in self.current_uids:
            db.session.add(PlayerScoreHistory(event_id='349', uid=uid, name=uid, pt=10_000_000, timestamp=t0))
            db.session.add(PlayerScoreHistory(event_id='349', uid=uid, name=uid, pt=20_000_000, timestamp=t1))
            db.session.add(PlayerScoreHistory(event_id='349', uid=uid, name=uid, pt=30_000_000, timestamp=t2))

        # Cheater had higher historical PT than 68007276 before being purged
        db.session.add(PlayerScoreHistory(event_id='349', uid='119307291', name='cheater', pt=99_000_000, timestamp=t1))
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        for engine in db.engines.values():
            engine.dispose()
        self.context.pop()
        event_query_service.clear_event_query_cache()
        events_route._last_heatmap_refresh_time.clear()
        events_route._last_missing_uid_recompute.clear()

    def test_ended_event_heatmap_self_heals_missing_t10_uid_from_db(self):
        uids_param = ','.join(self.current_uids)
        with patch('routes.events.now_ms', return_value=self.now_ms), \
             patch('services.heatmap.now_ms', return_value=self.now_ms), \
             patch('routes.events._refresh_executor.submit') as mock_bg:
            resp = self.client.get(f'/api/events/349/heatmap?uids={uids_param}')
            self.assertEqual(resp.status_code, 200)
            data = resp.get_json()

            # Replacement T6/T10 UID 68007276 must now have heatmap data, cheater must not
            self.assertIn('68007276', data['players'])
            self.assertNotIn('119307291', data['players'])
            self.assertEqual(sum(data['players']['68007276']['counts']), 2)
            self.assertGreater(data['ref_ts'], 0)
            # Must NOT trigger Bestdori background refresh
            mock_bg.assert_not_called()

        # Verify event_heatmap_cache in DB was updated to current T10
        cached_uids = {r.uid for r in EventHeatmapCache.query.filter_by(event_id='349').all()}
        self.assertEqual(cached_uids, set(self.current_uids))

    def test_zero_history_uid_does_not_recompute_or_loop(self):
        # Cache already has u1..u9 and 68007276; replace u9 in scores with a UID that has 0 history rows
        EventHeatmapCache.query.filter_by(event_id='349', uid='119307291').update({'uid': '68007276'})
        Score.query.filter_by(event_id='349', uid='u9').delete()
        db.session.add(Score(
            event_id='349', uid='zero_hist', name='NoHistory', pt=1_000_000, rank=10, updated_at=self.end_at
        ))
        db.session.commit()

        uids_param = ','.join([u for u in self.current_uids if u != 'u9'] + ['zero_hist'])
        with patch('routes.events.now_ms', return_value=self.now_ms), \
             patch('routes.events.compute_event_heatmap_cache_from_db', wraps=heatmap_service.compute_event_heatmap_cache_from_db) as mock_recompute, \
             patch('routes.events._refresh_executor.submit') as mock_bg:
            resp1 = self.client.get(f'/api/events/349/heatmap?uids={uids_param}')
            resp2 = self.client.get(f'/api/events/349/heatmap?uids={uids_param}')
            self.assertEqual(resp1.status_code, 200)
            self.assertEqual(resp2.status_code, 200)
            self.assertNotIn('zero_hist', resp1.get_json()['players'])
            mock_recompute.assert_not_called()
            mock_bg.assert_not_called()

    def test_missing_uid_with_out_of_window_history_recomputes_at_most_once(self):
        # Cache already has current_uids; add a UID whose only history row is older than the 96h window
        EventHeatmapCache.query.filter_by(event_id='349', uid='119307291').update({'uid': '68007276'})
        old_ts = self.end_at - 120 * 3600_000
        db.session.add(PlayerScoreHistory(event_id='349', uid='ancient_uid', name='Ancient', pt=100, timestamp=old_ts))
        db.session.commit()

        uids_param = ','.join(self.current_uids + ['ancient_uid'])
        with patch('routes.events.now_ms', return_value=self.now_ms), \
             patch('services.heatmap.now_ms', return_value=self.now_ms), \
             patch('routes.events.compute_event_heatmap_cache_from_db', wraps=heatmap_service.compute_event_heatmap_cache_from_db) as mock_recompute:
            self.client.get(f'/api/events/349/heatmap?uids={uids_param}')
            self.client.get(f'/api/events/349/heatmap?uids={uids_param}')
            self.client.get(f'/api/events/349/heatmap?uids={uids_param}')
            self.assertEqual(mock_recompute.call_count, 1)

    def test_rebuild_t10_data_updates_stale_heatmap_cache(self):
        with patch('scripts.rebuild_t10_data.now_ms', return_value=self.now_ms), \
             patch('services.heatmap.now_ms', return_value=self.now_ms):
            rebuild_t10_data.audit_and_rebuild_t10(skip_fetch=True, dry_run=False, event_ids=['349'])

        cached_uids = {r.uid for r in EventHeatmapCache.query.filter_by(event_id='349').all()}
        self.assertEqual(cached_uids, set(self.current_uids))

    def test_scheduler_refresh_heals_ended_event_when_scores_updated_after_cache(self):
        # Make cache cover end_at, but still miss 68007276 while scores.updated_at > cache.updated_at
        EventHeatmapCache.query.filter_by(event_id='349').update({
            'ref_ts': self.end_at,
            'updated_at': self.end_at,
        })
        db.session.commit()

        fake_top = {
            'points': [
                {'uid': uid, 'time': self.end_at - 3600_000, 'value': 10_000_000}
                for uid in self.current_uids + ['119307291']
            ] + [
                {'uid': uid, 'time': self.end_at - 1800_000, 'value': 20_000_000}
                for uid in self.current_uids
            ] + [
                {'uid': '119307291', 'time': self.end_at - 1800_000, 'value': 99_000_000}
            ]
        }
        with patch('scheduler.now_ms', return_value=self.now_ms), \
             patch('services.heatmap.client.get_event_top_data', return_value=fake_top):
            scheduler.refresh_heatmap_cache(self.app)

        cached_uids = {r.uid for r in EventHeatmapCache.query.filter_by(event_id='349').all()}
        self.assertEqual(cached_uids, set(self.current_uids))


if __name__ == '__main__':
    unittest.main()
