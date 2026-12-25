"""Offline regression tests: python -m unittest discover -s tests -t . -p test_player_name_history.py."""
import multiprocessing
import os
import sys
import tempfile
import unittest
from unittest.mock import patch
from flask import Flask

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from models import db, PlayerNameHistory, PlayerNameObservation
from routes.player import player_bp
from services.player_name_history import record_names, get_name_history, init_name_history
from services import player_query_service as query
from services import event_ingestion, monthly_ingestion


def initialize_in_process(database_uri, barrier, observation=None):
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = database_uri
    db.init_app(app)
    with app.app_context():
        try:
            barrier.wait(timeout=15)
            with patch("services.player_name_history.now_ms", return_value=250):
                init_name_history()
            if observation:
                record_names([observation], 500)
        finally:
            db.engine.dispose()


class NameHistoryTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.app = Flask(__name__)
        self.app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + self.directory.name + '/test.db'
        self.app.config['SQLALCHEMY_BINDS'] = {'degrees': 'sqlite:///:memory:'}
        db.init_app(self.app)
        self.app.register_blueprint(player_bp, url_prefix='/api/player')
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        query.player_cache.clear()

    def tearDown(self):
        db.session.remove()
        for engine in db.engines.values():
            engine.dispose()
        self.context.pop()
        self.directory.cleanup()

    def test_missing_time_is_filled_once_on_upgrade(self):
        with db.engine.begin() as connection:
            connection.execute(PlayerNameHistory.__table__.insert().values(
                uid='123', name='旧名', first_seen=None, last_observed=100))
        with patch('services.player_name_history.now_ms', return_value=200):
            init_name_history()
        expected = [{'id': 1, 'name': '旧名', 'first_seen': 200}]
        self.assertEqual(get_name_history(123), expected)
        with patch('services.player_name_history.now_ms', return_value=300):
            init_name_history()
            record_names([{'uid': 123, 'name': '旧名'}])
        self.assertEqual(get_name_history(123), expected)

    def test_concurrent_legacy_migration_and_same_name_writes(self):
        PlayerNameHistory.__table__.drop(db.engine)
        PlayerNameObservation.__table__.drop(db.engine)
        with db.engine.begin() as connection:
            connection.exec_driver_sql("""
                CREATE TABLE player_name_history (
                    uid VARCHAR NOT NULL, name VARCHAR NOT NULL,
                    last_seen BIGINT NOT NULL, PRIMARY KEY (uid, name))
            """)
            connection.exec_driver_sql(
                "INSERT INTO player_name_history VALUES ('123', '旧名', 100), ('123', '当前名', 200)")
        context = multiprocessing.get_context('spawn')
        barrier = context.Barrier(2)
        processes = [context.Process(target=initialize_in_process, args=(
            self.app.config['SQLALCHEMY_DATABASE_URI'], barrier,
            {'uid': 123, 'name': '新名'})) for _ in range(2)]
        try:
            for process in processes:
                process.start()
            for process in processes:
                process.join(timeout=30)
                self.assertEqual(process.exitcode, 0)
        finally:
            for process in processes:
                if process.is_alive():
                    process.terminate()
                    process.join()
        expected = [
            {'id': 3, 'name': '新名', 'first_seen': 500},
            {'id': 2, 'name': '当前名', 'first_seen': 250},
            {'id': 1, 'name': '旧名', 'first_seen': 250},
        ]
        self.assertEqual(get_name_history(123), expected)
        init_name_history()
        record_names([{'uid': 123, 'name': '新名'}], 600)
        self.assertEqual(get_name_history(123), expected)
        record_names([{'uid': 123, 'name': '旧名'}], 700)
        self.assertEqual(get_name_history(123)[0],
                         {'id': 4, 'name': '旧名', 'first_seen': 700})

    def test_concurrent_startup_and_restart_preserve_history(self):
        PlayerNameHistory.__table__.drop(db.engine)
        PlayerNameObservation.__table__.drop(db.engine)
        context = multiprocessing.get_context('spawn')  # Windows process semantics
        for existing_table in (False, True):
            barrier = context.Barrier(2)
            processes = [
                context.Process(target=initialize_in_process, args=(
                    self.app.config['SQLALCHEMY_DATABASE_URI'], barrier))
                for _ in range(2)
            ]
            try:
                for process in processes:
                    process.start()
                for process in processes:
                    process.join(timeout=30)
                    self.assertEqual(process.exitcode, 0)
            finally:
                for process in processes:
                    if process.is_alive():
                        process.terminate()
                        process.join()
            if not existing_table:
                record_names([{'uid': 123, 'name': '保留名字'}], 100)
            self.assertEqual(get_name_history(123), [
                {'id': 1, 'name': '保留名字', 'first_seen': 100}])

    def test_name_changes_reuse_and_unchanged_first_seen(self):
        for name, timestamp in [('旧名', 100), ('新名', 200), ('旧名', 300), ('旧名', 400), ('新名', 350)]:
            record_names([{'uid': '00123', 'name': name}], timestamp)
        record_names([{'uid': 123, 'name': '  '}, {'uid': None, 'name': 'bad'}], 400)
        record_names([{'uid': 456, 'name': '旧名'}], 500)
        db.session.remove()
        db.engine.dispose()
        self.assertEqual(get_name_history(123), [
            {'id': 3, 'name': '旧名', 'first_seen': 300},
            {'id': 2, 'name': '新名', 'first_seen': 200},
            {'id': 1, 'name': '旧名', 'first_seen': 100}])

    def test_query_records_and_cache_only_reads_history(self):
        with patch.object(query.client, 'get_player_profile', return_value={'data': {'profile': {'userName': '名字'}}}) as profile, \
             patch.object(query.client, 'get_player_cheer', return_value={'data': []}), \
             patch.object(query, 'extract_area_item_levels', return_value=[]):
            first = self.app.test_client().get('/api/player/123').get_json()
            self.assertEqual(first['name_history'][0]['name'], '名字')
            record_names([{'uid': 123, 'name': '榜单新名'}], first['name_history'][0]['first_seen'])
            second = self.app.test_client().get('/api/player/123').get_json()
            self.assertEqual(profile.call_count, 1)
            self.assertEqual(second['name_history'][1], first['name_history'][0])
            self.assertEqual(second['name_history'][0]['name'], '榜单新名')
            query.player_cache.clear()
            profile.return_value = {'data': {'profile': {'user': {'name': '又改名'}}}}
            third = self.app.test_client().get('/api/player/123').get_json()
            self.assertEqual({r['name'] for r in third['name_history']}, {'名字', '榜单新名', '又改名'})

    def test_failed_query_does_not_record(self):
        with patch.object(query.client, 'get_player_profile', return_value=None), \
             patch.object(query.client, 'get_player_cheer', return_value=None):
            self.assertEqual(self.app.test_client().get('/api/player/123').status_code, 404)
            self.assertEqual(get_name_history(123), [])

    def test_minute_polling_does_not_replay_stale_names_after_two_changes(self):
        event_top = {'users': [{'uid': '123', 'name': '旧名'}], 'points': []}
        monthly_top = {'users': [{'uid': '123', 'name': '旧名'}], 'points': []}
        with patch.object(event_ingestion.client, 'get_event_top_data', return_value=event_top), \
             patch.object(monthly_ingestion.tracker_client, 'get_monthly_top', return_value=monthly_top):
            event_ingestion.refresh_event_top_data('1')
            monthly_ingestion.refresh_monthly_top(1)
            for name in ['中间名', '新名']:
                event_top['users'][0]['name'] = name
                event_ingestion.refresh_event_top_data('1')
                monthly_ingestion.refresh_monthly_top(1)
            expected = get_name_history(123)
            self.assertEqual([r['name'] for r in expected], ['新名', '中间名', '旧名'])

            # Unchanged feed must not replay an old name
            db.session.remove()
            db.engine.dispose()
            init_name_history()
            for _ in range(5):
                monthly_ingestion.refresh_monthly_top(1)
                event_ingestion.refresh_event_top_data('1')
            self.assertEqual(get_name_history(123), expected)

            # Catch-up to current name creates no duplicate
            monthly_top['users'][0]['name'] = '新名'
            monthly_ingestion.refresh_monthly_top(1)
            self.assertEqual(get_name_history(123), expected)
            # Return to previous name appends a new row
            event_top['users'][0]['name'] = '旧名'
            event_ingestion.refresh_event_top_data('1')
            monthly_ingestion.refresh_monthly_top(1)
            self.assertEqual([r['name'] for r in get_name_history(123)],
                             ['旧名', '新名', '中间名', '旧名'])

    def test_sources_are_independent_and_stale_observations_are_ignored(self):
        for source, name, timestamp in [
            ('event:jp:1', '旧名', 100),
            ('event:jp:2', '新名', 200),
            ('profile:jp', '新名', 300),
            ('event:jp:1', '旧名', 400),
            ('event:jp:2', '新名', 500),
            ('profile:jp', '又改名', 600),
            ('event:jp:2', '新名', 700),
            ('profile:jp', '旧名', 550),
            ('profile:jp', '又改名', 800),
        ]:
            record_names([{'uid': 123, 'name': name}], timestamp, source=source)
        self.assertEqual([r['name'] for r in get_name_history(123)],
                         ['又改名', '新名', '旧名'])

    def test_event_ingestion_paths_record_without_new_points(self):
        top = {'users': [{'uid': '123', 'name': '活动名'}], 'points': []}
        with patch.object(event_ingestion.client, 'get_event_top_data', return_value=top), \
             patch.object(event_ingestion.repo, 'get_event', return_value=None), \
             patch.object(event_ingestion.repo, 'append_player_score_history_if_missing', return_value=0):
            event_ingestion.compute_speeds_and_store('1', top)
            self.assertEqual(get_name_history(123)[0]['name'], '活动名')
            top['users'][0]['name'] = '刷新名'
            event_ingestion.refresh_event_top_data('1')
            top['users'][0]['name'] = '回填名'
            event_ingestion.backfill_event_history('1')
            self.assertEqual({r['name'] for r in get_name_history(123)}, {'活动名', '刷新名', '回填名'})

    def test_monthly_ingestion_paths_record_without_new_points(self):
        top = {'users': [{'uid': '123', 'name': '月榜名'}], 'points': []}
        with patch.object(monthly_ingestion.tracker_client, 'get_monthly_top', return_value=top):
            monthly_ingestion.refresh_monthly_top(1)
            top['users'][0]['name'] = '月榜回填名'
            monthly_ingestion.backfill_monthly_history(1)
            self.assertEqual({r['name'] for r in get_name_history(123)}, {'月榜名', '月榜回填名'})


if __name__ == '__main__':
    unittest.main()
