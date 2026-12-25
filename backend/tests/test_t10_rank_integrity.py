"""Offline regression tests for T10 rank=0/polluted data bug fixes and rebuild script."""
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

from flask import Flask

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from scripts import rebuild_t10_data
import scheduler
from models import (
    AppState,
    Event,
    MonthlyRanking,
    MonthlyScore,
    PlayerDegree,
    PlayerSongDegree,
    Score,
    db,
)
from routes.degree import degree_bp
from routes.player import player_bp
from services.player_career_service import clear_career_cache
from services import player_query_service


class T10RankIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.app = Flask(__name__)
        self.app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(self.tmpdir.name, 'data.db')
        self.app.config['SQLALCHEMY_BINDS'] = {
            'degrees': 'sqlite:///' + os.path.join(self.tmpdir.name, 'degrees.db')
        }
        db.init_app(self.app)
        self.app.register_blueprint(player_bp, url_prefix='/api/player')
        self.app.register_blueprint(degree_bp, url_prefix='/api/degrees')

        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        clear_career_cache()
        player_query_service.player_cache.clear()

    def tearDown(self):
        db.session.remove()
        for engine in db.engines.values():
            engine.dispose()
        self.context.pop()
        self.tmpdir.cleanup()
        clear_career_cache()
        player_query_service.player_cache.clear()

    def test_get_degree_id_for_rank_rejects_zero_and_invalid(self):
        self.assertEqual(scheduler.get_degree_id_for_rank(1), 47)
        self.assertEqual(scheduler.get_degree_id_for_rank(2), 48)
        self.assertEqual(scheduler.get_degree_id_for_rank(3), 49)
        self.assertEqual(scheduler.get_degree_id_for_rank(4), 50)
        self.assertEqual(scheduler.get_degree_id_for_rank(10), 50)
        for bad in (0, -1, 11, 100, None, True, False):
            self.assertIsNone(scheduler.get_degree_id_for_rank(bad))

    def test_career_and_degrees_routes_reject_rank_zero_and_out_of_range(self):
        db.session.add(Event(event_id='340', name='Ev340', event_type='versus', start_at=100, end_at=200))
        db.session.add(Event(event_id='341', name='Ev341', event_type='versus', start_at=300, end_at=400))
        db.session.add_all([
            Score(event_id='340', uid='1001', name='Ghost', pt=5000, rank=0),
            Score(event_id='341', uid='1001', name='Ghost', pt=5000, rank=11),
            Score(event_id='341', uid='1001', name='Ghost', pt=5000, rank=None),
        ])
        db.session.add_all([
            PlayerDegree(uid='1001', event_id='340', rank=0, degree_id=50),
            PlayerDegree(uid='1001', event_id='341', rank=11, degree_id=50),
            PlayerDegree(uid='1001', event_id='5001', rank=1, degree_id=47),
        ])
        db.session.add(MonthlyRanking(monthly_id=20, name='M20', start_at=100, end_at=200))
        db.session.add_all([
            MonthlyScore(monthly_id=20, uid='1001', name='Ghost', pt=100, rank=0),
            MonthlyScore(monthly_id=20, uid='1001', name='Ghost', pt=100, rank=11),
        ])
        db.session.add(PlayerSongDegree(event_id=340, music_id=1, uid='1001', rank=0, score=1000))
        db.session.commit()

        client = self.app.test_client()
        career_resp = client.get('/api/player/1001/career')
        self.assertEqual(career_resp.status_code, 200)
        self.assertEqual(
            career_resp.get_json(),
            {'uid': '1001', 'events': [], 'monthly': [], 'song_ranking_records': []},
        )

        deg_resp = client.get('/api/degrees/player/1001/all_degrees')
        self.assertEqual(deg_resp.status_code, 200)
        self.assertEqual(deg_resp.get_json(), [])

    def test_get_player_filters_invalid_cheer_rankings(self):
        fake_profile = {
            'data': {
                'profile': {
                    'user': {'name': 'Tester'},
                    'mainDeckUserSituations': {'entries': []},
                    'enabledUserAreaItems': {'entries': []},
                }
            }
        }
        fake_cheer = {
            'data': [
                {'eventId': 340, 'ranking': 0},
                {'eventId': 341, 'ranking': None},
                {'eventId': 342, 'ranking': 11},
                {'eventId': 5001, 'ranking': 1},
                {'eventId': 343, 'ranking': 5},
                {'eventId': 344, 'ranking': 1},
            ]
        }
        with patch.object(player_query_service.client, 'get_player_profile', return_value=fake_profile), \
             patch.object(player_query_service.client, 'get_player_cheer', return_value=fake_cheer), \
             patch.object(player_query_service, 'record_names'), \
             patch.object(player_query_service, 'get_name_history', return_value=[]):
            res = player_query_service.get_player(99999)
        self.assertIsNotNone(res)
        self.assertEqual(
            res['t10_events'],
            [{'event_id': 344, 'rank': 1}, {'event_id': 343, 'rank': 5}],
        )

    def test_rebuild_script_reingests_polluted_events_and_cleans_degrees(self):
        # Event 340: polluted scores (rank=0 ghost player + valid player) and bad player_degrees
        db.session.add(Event(event_id='340', name='Polluted', event_type='versus', start_at=100, end_at=200))
        db.session.add_all([
            Score(event_id='340', uid='ghost', name='Ghost', pt=100, rank=0),
            Score(event_id='340', uid='real1', name='Real1', pt=9000, rank=1),
        ])
        db.session.add_all([
            PlayerDegree(uid='ghost', event_id='340', rank=0, degree_id=50),
            PlayerDegree(uid='ghost2', event_id='340', rank=10, degree_id=50),
            PlayerDegree(uid='real1', event_id='340', rank=2, degree_id=48),  # wrong rank
            PlayerDegree(uid='legacy', event_id='100', rank=3, degree_id=49),  # valid legacy without Event row
        ])
        db.session.add(MonthlyScore(monthly_id=20, uid='ghost', name='Ghost', pt=10, rank=0))
        db.session.commit()

        def fake_parse_and_store(eid):
            # Replace polluted event 340 scores with true final T10
            Score.query.filter_by(event_id=str(eid)).delete()
            db.session.add_all([
                Score(event_id=str(eid), uid='real1', name='Real1', pt=9000, rank=1),
                Score(event_id=str(eid), uid='real2', name='Real2', pt=8000, rank=2),
            ])
            db.session.commit()
            return True

        # Dry run must not mutate DB
        with patch.object(rebuild_t10_data, 'parse_and_store_event_data', side_effect=fake_parse_and_store) as mock_fetch:
            dry_summary = rebuild_t10_data.audit_and_rebuild_t10(dry_run=True, sleep_seconds=0)
            mock_fetch.assert_not_called()
        self.assertEqual(dry_summary['polluted_score_events'], ['340'])
        self.assertEqual(dry_summary['invalid_degrees_deleted'], 1)
        self.assertEqual(dry_summary['invalid_monthly_scores_deleted'], 1)
        self.assertEqual(PlayerDegree.query.filter_by(uid='ghost').count(), 1)

        # Live run fixes everything
        with patch.object(rebuild_t10_data, 'parse_and_store_event_data', side_effect=fake_parse_and_store) as mock_fetch:
            summary = rebuild_t10_data.audit_and_rebuild_t10(dry_run=False, sleep_seconds=0)
            mock_fetch.assert_called_once_with('340')

        self.assertEqual(summary['reingested_events'], ['340'])
        self.assertEqual(summary['invalid_degrees_deleted'], 1)
        self.assertEqual(summary['invalid_monthly_scores_deleted'], 1)

        # Only real1 (rank 1) and real2 (rank 2) remain for event 340; valid legacy event 100 is preserved
        ev340_degrees = [
            (d.uid, d.rank, d.degree_id)
            for d in PlayerDegree.query.filter_by(event_id='340').order_by(PlayerDegree.rank.asc()).all()
        ]
        self.assertEqual(ev340_degrees, [('real1', 1, 47), ('real2', 2, 48)])
        self.assertIsNotNone(PlayerDegree.query.filter_by(uid='legacy', event_id='100', rank=3).first())
        self.assertEqual(MonthlyScore.query.count(), 0)
        state = AppState.query.filter_by(key='last_processed_t10_event_id').first()
        self.assertEqual(state.value, '340')


if __name__ == '__main__':
    unittest.main()
