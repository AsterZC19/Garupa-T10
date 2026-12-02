"""Offline regressions: python -m unittest discover -s backend -p test_ranking_stats.py."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from flask import Flask

from models import db, Event, Score, PlayerScoreHistory
from services import event_ingestion, event_query_service, statistics
from services.heatmap_time import _activity_counts_by_uid, _hour_floor, _heatmap_window
from services.ranking_stats import calculate_hourly_stats


HOUR_MS = 3600000
MIN_MS = 60000


def _pt_row(ts, pt, uid='1'):
    return SimpleNamespace(uid=uid, timestamp=ts, pt=pt)


class RankingStatsTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        app.config['SQLALCHEMY_BINDS'] = {'degrees': 'sqlite:///:memory:'}
        db.init_app(app)
        self.context = app.app_context()
        self.context.push()
        db.create_all()
        event_ingestion._last_stored_ts.clear()
        event_query_service.clear_event_query_cache()
        statistics.hourly_stats_cache.clear()
        statistics.hourly_stats_cache_ended.clear()

    def tearDown(self):
        db.session.remove()
        for engine in db.engines.values():
            engine.dispose()
        self.context.pop()
        event_ingestion._last_stored_ts.clear()
        event_query_service.clear_event_query_cache()
        statistics.hourly_stats_cache.clear()
        statistics.hourly_stats_cache_ended.clear()

    def test_keep_latest_point_per_minute_preserves_raw_ms_and_deduplicates(self):
        base = 1796205600000  # exact hour boundary
        raw_points = [
            {'uid': '100', 'time': base - 4500, 'value': 10000},   # 18:59:55.5
            {'uid': '100', 'time': base - 50000, 'value': 9000},   # 18:59:10.0 (older in same min)
            {'uid': '100', 'time': base + 56300, 'value': 22195},  # 19:00:56.3
            {'uid': '100', 'time': base + 12000, 'value': 10000},  # 19:00:12.0 (older in same min)
            {'uid': '200', 'time': base - 4500, 'value': 5000},
        ]
        result = event_ingestion.keep_latest_point_per_minute(raw_points)
        self.assertEqual(result, [
            {'uid': '100', 'time': base - 4500, 'value': 10000},
            {'uid': '200', 'time': base - 4500, 'value': 5000},
            {'uid': '100', 'time': base + 56300, 'value': 22195},
        ])

    def test_event_350_straddling_boundaries_match_true_t1_and_t2_stats(self):
        """Reproduces Event 350: ~61s Bestdori polls straddling start_ts and end_ts.

        Previously, flooring timestamps shifted -4.5s -> -60s and +56.3s -> 0s,
        dropping T1's first run from hourly_speed while counting it in run_count,
        and adding T2's post-hour run to hourly_speed while excluding it from run_count.
        """
        start_ts = 1796205600000
        end_ts = start_ts + HOUR_MS

        db.session.add(Event(
            event_id='350',
            name='Event 350',
            start_at=start_ts - 24 * HOUR_MS,
            end_at=end_ts + 24 * HOUR_MS,
        ))
        db.session.commit()

        # Build 27 runs for T1 (~12,158/run, total +328,275) with a run at +56.3s
        # and 27 runs for T2 (~11,738/run, total +316,935) with an extra run at end_ts + 51.4s.
        t1_start_pt = 21835610
        t2_start_pt = 17039555
        t1_run_deltas = [12195] + [12157] * 25 + [12155]  # sum = 328275
        t2_run_deltas = [11738] * 26 + [11747]            # sum = 316935
        self.assertEqual(sum(t1_run_deltas), 328275)
        self.assertEqual(sum(t2_run_deltas), 316935)

        points = [
            # Before start_ts (-4.5s)
            {'uid': '28245527', 'time': start_ts - 4500, 'value': t1_start_pt},
            {'uid': '82905961', 'time': start_ts - 4500, 'value': t2_start_pt},
        ]
        # +56.3s: T1 already finished run #1; T2 has not yet finished run #1
        t1_cur = t1_start_pt + t1_run_deltas[0]
        t2_cur = t2_start_pt
        points.append({'uid': '28245527', 'time': start_ts + 56300, 'value': t1_cur})
        points.append({'uid': '82905961', 'time': start_ts + 56300, 'value': t2_cur})

        # Remaining 26 runs for T1 and all 27 runs for T2 spread inside the hour, ending at end_ts - 9.6s
        for i in range(26):
            ts = start_ts + (i + 2) * 120000
            t1_cur += t1_run_deltas[i + 1]
            t2_cur += t2_run_deltas[i]
            points.append({'uid': '28245527', 'time': ts, 'value': t1_cur})
            points.append({'uid': '82905961', 'time': ts, 'value': t2_cur})

        # At end_ts - 9.6s: T1 holds steady, T2 finishes its 27th run
        t2_cur += t2_run_deltas[26]
        points.append({'uid': '28245527', 'time': end_ts - 9600, 'value': t1_cur})
        points.append({'uid': '82905961', 'time': end_ts - 9600, 'value': t2_cur})

        # After end_ts (+51.4s): T2 finishes a 28th run (belongs to NEXT hour!)
        points.append({'uid': '28245527', 'time': end_ts + 51400, 'value': t1_cur})
        points.append({'uid': '82905961', 'time': end_ts + 51400, 'value': t2_cur + 11775})

        payload = {
            'users': [
                {'uid': '28245527', 'name': 'T1'},
                {'uid': '82905961', 'name': 'T2'},
            ],
            'points': points,
        }
        with patch.object(event_ingestion.client, 'get_event_top_data', return_value=payload):
            event_ingestion.refresh_event_top_data('350')

        with patch.object(event_query_service, 'now_ms', return_value=end_ts + 60000):
            top = event_query_service.get_top_players('350', limit=10)

        by_uid = {p['uid']: p for p in top}
        dt_h = ((end_ts - 9600) - (start_ts - 4500)) / HOUR_MS

        # T1: 328,275 PT over 27 runs -> avg 12,158 (NOT 316,080 / 11,706)
        self.assertEqual(by_uid['28245527']['run_count'], 27)
        self.assertEqual(by_uid['28245527']['average_pt'], 328275 // 27)
        self.assertEqual(by_uid['28245527']['hourly_speed'], round(328275 / dt_h))
        self.assertEqual(by_uid['28245527']['speed_rank'], 1)

        # T2: 316,935 PT over 27 runs -> avg 11,738 (NOT 328,710 / 12,174)
        self.assertEqual(by_uid['82905961']['run_count'], 27)
        self.assertEqual(by_uid['82905961']['average_pt'], 316935 // 27)
        self.assertEqual(by_uid['82905961']['hourly_speed'], round(316935 / dt_h))
        self.assertEqual(by_uid['82905961']['speed_rank'], 2)

    def test_partial_hour_window_does_not_inflate_average_pt(self):
        """Reproduces Event 335 rank 10: 19 min of data (9 runs) must not scale average_pt by 60/19."""
        start_ts = 1783504800000
        end_ts = start_ts + HOUR_MS
        base_pt = 34079824
        deltas = [76704, 77000, 76992, 76888, 77528, 76864, 77504, 77232, 77056]  # sum = 693768

        history = [_pt_row(start_ts + 41 * MIN_MS, base_pt)]
        cur = base_pt
        for idx, d in enumerate(deltas):
            cur += d
            history.append(_pt_row(start_ts + (43 + idx * 2) * MIN_MS, cur))
        history.append(_pt_row(end_ts, cur))

        hourly_speed, run_count, average_pt = calculate_hourly_stats(history, start_ts, end_ts, is_new=False)
        self.assertEqual(run_count, 9)
        self.assertEqual(hourly_speed, round(693768 / (18 / 60)))
        self.assertEqual(average_pt, 693768 // 9)  # 77,085, NOT 243,427

    def test_stale_pre_window_gap_does_not_count_bogus_run(self):
        """Reproduces Event 336 rank 10: a 530m-old point before start_ts must not add a bogus run."""
        start_ts = 1784368800000
        end_ts = start_ts + HOUR_MS
        history = [
            _pt_row(start_ts - 530 * MIN_MS, 55487402),  # stale pre-window point (> 15m before start_ts)
            _pt_row(start_ts + 23 * MIN_MS, 61187177),   # first point in [start_ts, end_ts)
        ]
        cur = 61187177
        for i in range(14):
            cur += 32391
            history.append(_pt_row(start_ts + (25 + i * 2) * MIN_MS, cur))
        history.append(_pt_row(end_ts, cur))

        hourly_speed, run_count, average_pt = calculate_hourly_stats(history, start_ts, end_ts, is_new=False)
        self.assertEqual(run_count, 14)  # NOT 15
        self.assertEqual(average_pt, 32391)
        self.assertEqual(hourly_speed, round((14 * 32391) / (28 / 60)))

    def test_edge_cases_and_unsorted_history(self):
        start_ts = 1796205600000
        end_ts = start_ts + HOUR_MS

        # Empty / is_new / single point
        self.assertEqual(calculate_hourly_stats([], start_ts, end_ts, is_new=False), (0, 0, 0))
        self.assertEqual(calculate_hourly_stats([_pt_row(start_ts, 100)], start_ts, end_ts, is_new=False), (0, 0, 0))
        self.assertEqual(
            calculate_hourly_stats([_pt_row(start_ts, 100), _pt_row(end_ts - MIN_MS, 200)], start_ts, end_ts, is_new=True),
            (0, 0, 0),
        )

        # Jump strictly before start_ts, flat inside [start_ts, end_ts) -> no runs
        flat_after_start = [
            _pt_row(start_ts - 2 * MIN_MS, 77325043),
            _pt_row(start_ts - MIN_MS, 77325314),
            _pt_row(start_ts, 77325314),
            _pt_row(end_ts - MIN_MS, 77325314),
        ]
        self.assertEqual(calculate_hourly_stats(flat_after_start, start_ts, end_ts, is_new=False), (0, 0, 0))

        # Single run spanning 1 hour inside [start_ts, end_ts)
        single_run = [
            _pt_row(start_ts - MIN_MS, 10000),
            _pt_row(start_ts + 15 * MIN_MS, 15220),
            _pt_row(end_ts - MIN_MS, 15220),
        ]
        self.assertEqual(calculate_hourly_stats(single_run, start_ts, end_ts, is_new=False), (5220, 1, 5220))

        # Decreasing/corrupt PT (delta_pt <= 0) with dip-rebound below peak_pt -> 0 runs
        corrupt = [
            _pt_row(start_ts, 20000),
            _pt_row(start_ts + 20 * MIN_MS, 10000),
            _pt_row(start_ts + 40 * MIN_MS, 15000),
            _pt_row(end_ts - MIN_MS, 15000),
        ]
        speed, runs, avg = calculate_hourly_stats(corrupt, start_ts, end_ts, is_new=False)
        self.assertEqual(speed, 0)
        self.assertEqual(runs, 0)
        self.assertEqual(avg, 0)

        # Unsorted input produces the same result as sorted input
        unsorted = [
            _pt_row(end_ts - MIN_MS, 30000),
            _pt_row(start_ts + 30 * MIN_MS, 20000),
            _pt_row(start_ts - MIN_MS, 10000),
        ]
        self.assertEqual(calculate_hourly_stats(unsorted, start_ts, end_ts, is_new=False), (20000, 2, 10000))

    def test_hourly_stats_matches_heatmap_on_post_boundary_raw_timestamps(self):
        """Cross-check against heatmap_time._activity_counts_by_uid on ~61s raw ms polls.

        Reproduces Event 350 clean Bestdori timestamps landing at +6.98s and +19.89s
        after :00:00, which previously diverged under find_closest_point.
        """
        h0 = 1796198400000  # 17:00 JST (exact hour boundary)
        h1 = h0 + HOUR_MS   # 18:00 JST
        h2 = h1 + HOUR_MS   # 19:00 JST

        raw_pts = [
            # Pre-h0 baseline (-54.02s before 17:00)
            (h0 - 54020, 100000),
            # +6.98s after 17:00 (closer to 17:00 than -54.02s, MUST count in [h0, h1))
            (h0 + 6980, 112000),
            # 25 more runs inside [h0, h1)
            *[(h0 + (i + 2) * 120000, 112000 + (i + 1) * 12000) for i in range(25)],
            # Last point in [h0, h1) (-41.11s before 18:00)
            (h1 - 41112, 112000 + 26 * 12000),
            # +19.89s after 18:00 (closer to 18:00 than -41.11s, MUST count in [h1, h2), NOT [h0, h1))
            (h1 + 19888, 112000 + 27 * 12000),
            # Another run inside [h1, h2)
            (h1 + 30 * MIN_MS, 112000 + 28 * 12000),
            # Point in [h2, h2 + 1h)
            (h2 + 10000, 112000 + 29 * 12000),
        ]
        history = [_pt_row(ts, pt, uid='1') for ts, pt in raw_pts]

        ref_now = h2 + 60000
        hours = 4
        hm = _activity_counts_by_uid({'1': raw_pts}, ref_now=ref_now, hours=hours)['1']
        oldest, _ = _heatmap_window(ref_now, hours)

        for start_ts, expected_runs in ((h0, 27), (h1, 2)):
            end_ts = start_ts + HOUR_MS
            _, run_count, average_pt = calculate_hourly_stats(history, start_ts, end_ts, is_new=False)
            hm_count = hm[_hour_floor(start_ts) - oldest]
            self.assertEqual(hm_count, expected_runs)
            self.assertEqual(run_count, hm_count)
            self.assertEqual(average_pt, 12000)

    def test_hourly_stats_matches_heatmap_on_mixed_legacy_floored_and_raw_timestamps(self):
        """Cross-check against heatmap_time when legacy minute-floored rows coexist with raw ms rows.

        Reproduces live prod Event 350 DB state: (19:00:00.000, pt_190056) and
        (20:00:00.000, pt_200051) alongside raw ms points.
        """
        start_ts = 1796205600000  # 19:00:00.000
        end_ts = start_ts + HOUR_MS  # 20:00:00.000

        t1_pts = [
            (start_ts - MIN_MS, 21835610),        # legacy floored 18:59:00.000
            (start_ts - 4491, 21835610),          # raw 18:59:55.509
            (start_ts, 21835610 + 12195),         # legacy floored 19:00:00.000 (from 19:00:56.346)
            (start_ts + 56346, 21835610 + 12195), # raw 19:00:56.346
        ]
        t2_pts = [
            (start_ts - MIN_MS, 17039555),
            (start_ts - 4491, 17039555),
            (start_ts, 17039555),
            (start_ts + 56346, 17039555),
        ]
        t1_cur = 21835610 + 12195
        t2_cur = 17039555
        for i in range(26):
            ts = start_ts + (i + 2) * 120000
            t1_cur += 12157
            t2_cur += 11738
            t1_pts.append((ts, t1_cur))
            t2_pts.append((ts, t2_cur))

        # 27th run for T2 at 19:59:50.436 (plus legacy floored 19:59:00.000)
        t2_cur += 11747
        t1_pts.extend([(end_ts - MIN_MS, t1_cur), (end_ts - 9564, t1_cur)])
        t2_pts.extend([(end_ts - MIN_MS, t2_cur), (end_ts - 9564, t2_cur)])

        # Post-boundary jump for T2 at 20:00:51.418 AND legacy floored 20:00:00.000
        t1_pts.extend([(end_ts, t1_cur), (end_ts + 51418, t1_cur)])
        t2_pts.extend([(end_ts, t2_cur + 11775), (end_ts + 51418, t2_cur + 11775)])

        ref_now = end_ts + 60000
        hours = 3
        hm = _activity_counts_by_uid({'t1': t1_pts, 't2': t2_pts}, ref_now=ref_now, hours=hours)
        oldest, _ = _heatmap_window(ref_now, hours)
        hour_idx = _hour_floor(start_ts) - oldest

        for uid, pts, expected_delta in (
            ('t1', t1_pts, t1_cur - 21835610),
            ('t2', t2_pts, t2_cur - 17039555),
        ):
            history = [_pt_row(ts, pt, uid=uid) for ts, pt in pts]
            _, run_count, average_pt = calculate_hourly_stats(history, start_ts, end_ts, is_new=False)
            self.assertEqual(hm[uid][hour_idx], 27)
            self.assertEqual(run_count, hm[uid][hour_idx])
            self.assertEqual(average_pt, expected_delta // 27)

    def test_dip_rebound_monotonicity_matches_heatmap(self):
        """Dip-rebound below peak_pt must not be counted as an extra run (matches heatmap_time.py)."""
        start_ts = 1796205600000
        end_ts = start_ts + HOUR_MS

        raw_pts = [
            (start_ts - 5000, 10000),
            (start_ts + 10 * MIN_MS, 15000),  # new peak -> run #1
            (start_ts + 20 * MIN_MS, 12000),  # dip
            (start_ts + 30 * MIN_MS, 14000),  # rebound below peak (not a run)
            (start_ts + 40 * MIN_MS, 15000),  # rebound equal to peak (not a run)
            (start_ts + 50 * MIN_MS, 20000),  # new peak -> run #2
        ]
        history = [_pt_row(ts, pt, uid='dip') for ts, pt in raw_pts]

        ref_now = end_ts + 60000
        hours = 3
        hm = _activity_counts_by_uid({'dip': raw_pts}, ref_now=ref_now, hours=hours)['dip']
        oldest, _ = _heatmap_window(ref_now, hours)
        hm_count = hm[_hour_floor(start_ts) - oldest]

        _, run_count, average_pt = calculate_hourly_stats(history, start_ts, end_ts, is_new=False)
        self.assertEqual(hm_count, 2)
        self.assertEqual(run_count, hm_count)
        self.assertEqual(average_pt, (20000 - 10000) // 2)

        # Also verify statistics.calculate_hourly_stats uses peak_pt monotonicity
        db.session.add(Event(event_id='351', name='Event 351', start_at=start_ts - HOUR_MS, end_at=end_ts + HOUR_MS))
        db.session.add_all([
            PlayerScoreHistory(event_id='351', uid='dip', name='Dip', timestamp=ts, pt=pt)
            for ts, pt in raw_pts
        ])
        db.session.commit()
        stats = {item['hour_timestamp']: item for item in statistics.calculate_hourly_stats('351')}
        self.assertEqual(stats[start_ts]['hourly_speed'], 10000)
        self.assertEqual(stats[start_ts]['run_count'], 2)
        self.assertEqual(stats[start_ts]['average_pt'], 5000)

    def test_statistics_hourly_stats_aligns_speed_and_run_count_boundaries(self):
        base = 1796205600000  # hour 0
        db.session.add(Event(event_id='350', name='Event 350', start_at=base - HOUR_MS, end_at=base + 5 * HOUR_MS))
        # Player A: jump at base belongs to [base, base + 1h), and jump at base + 1h belongs to [base + 1h, base + 2h).
        rows = [
            PlayerScoreHistory(event_id='350', uid='A', name='A', timestamp=base - MIN_MS, pt=10000),
            PlayerScoreHistory(event_id='350', uid='A', name='A', timestamp=base, pt=20000),
            PlayerScoreHistory(event_id='350', uid='A', name='A', timestamp=base + 30 * MIN_MS, pt=31000),
            PlayerScoreHistory(event_id='350', uid='A', name='A', timestamp=base + HOUR_MS, pt=42000),
            # Player B: enters mid-hour (no point < base), so excluded from speed and run_count in hour 0
            PlayerScoreHistory(event_id='350', uid='B', name='B', timestamp=base + 20 * MIN_MS, pt=5000),
            PlayerScoreHistory(event_id='350', uid='B', name='B', timestamp=base + 40 * MIN_MS, pt=15000),
        ]
        db.session.add_all(rows)
        db.session.commit()

        result = statistics.calculate_hourly_stats('350')
        by_hour = {item['hour_timestamp']: item for item in result}
        self.assertIn(base, by_hour)
        # Hour [base, base + 1h): Player A gained 21,000 (10,000 -> 20,000 -> 31,000) over 2 runs -> avg 10,500
        self.assertEqual(by_hour[base]['hourly_speed'], 21000)
        self.assertEqual(by_hour[base]['run_count'], 2)
        self.assertEqual(by_hour[base]['average_pt'], 10500)
        # Hour [base + 1h, base + 2h): Player A gained 11,000 (31,000 -> 42,000) over 1 run -> avg 11,000
        self.assertIn(base + HOUR_MS, by_hour)
        self.assertEqual(by_hour[base + HOUR_MS]['hourly_speed'], 11000)
        self.assertEqual(by_hour[base + HOUR_MS]['run_count'], 1)
        self.assertEqual(by_hour[base + HOUR_MS]['average_pt'], 11000)


if __name__ == '__main__':
    unittest.main()
