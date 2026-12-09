"""One-shot script to audit, re-sync, and rebuild T10 scores & player_degrees.

Why this exists:
  Older versions of event_ingestion stored every historical participant returned
  in Bestdori's `users` array into `scores` with `rank = 0`, and older
  `update_t10_achievements` copied those `rank = 0` rows into `degrees.db`
  (`player_degrees`) with `degree_id = 50` (T10).

Operations:
  1. Audit `scores` for ended events in data.db; re-fetch final snapshots via
     `parse_and_store_event_data` (latest-snapshot-only) for polluted events
     (or all ended events with `--reingest-all`).
  2. Delete invalid `player_degrees` rows (rank <= 0, rank > 10, event 5001) and
     rebuild `player_degrees` from verified `scores` for all ended events.
  3. Delete any invalid `monthly_scores` rows (rank <= 0 or rank > 10).

Usage:
  python rebuild_t10_data.py --dry-run                # preview only, no writes
  python rebuild_t10_data.py                          # fix polluted events + rebuild degrees
  python rebuild_t10_data.py --reingest-all           # re-fetch ALL ended events from upstream
  python rebuild_t10_data.py --skip-fetch             # offline cleanup/rebuild from local DB only
  python rebuild_t10_data.py --events 340,341         # limit to specific event IDs
"""
import argparse
import time
from sqlalchemy import Integer, cast, or_

from models import AppState, Event, MonthlyScore, PlayerDegree, Score, db
from scheduler import (
    _get_valid_event_t10_scores,
    get_degree_id_for_rank,
    sync_event_player_degrees,
)
from services.event_ingestion import parse_and_store_event_data
from services.event_query_service import clear_event_heatmap_cache
from services.heatmap import (
    compute_event_heatmap_cache_from_db,
    compute_heatmap_cache,
    has_unpruned_heatmap_history,
    heatmap_cache_has_all_top_uids,
)
from services.player_career_service import clear_career_cache
from services.timeutil import now_ms


def _is_polluted_score_set(rows):
    """Return True if an event's Score rows contain legacy/invalid entries."""
    if not rows:
        return False
    if len(rows) > 10:
        return True
    seen_uids = set()
    seen_ranks = set()
    for s in rows:
        if not isinstance(s.rank, int) or isinstance(s.rank, bool) or s.rank < 1 or s.rank > 10:
            return True
        uid = str(s.uid)
        if uid in seen_uids or s.rank in seen_ranks:
            return True
        seen_uids.add(uid)
        seen_ranks.add(s.rank)
    return False


def audit_and_rebuild_t10(
    *,
    reingest_all=False,
    skip_fetch=False,
    dry_run=False,
    sleep_seconds=0.5,
    event_ids=None,
):
    """Audit and repair scores, player_degrees, and monthly_scores."""
    current_time_ms = now_ms()
    query = Event.query.filter(
        Event.event_id != '5001',
        Event.end_at > 0,
        Event.end_at < current_time_ms,
    )
    if event_ids:
        target_ids = {str(eid).strip() for eid in event_ids if str(eid).strip()}
        query = query.filter(Event.event_id.in_(target_ids))

    ended_events = query.order_by(cast(Event.event_id, Integer).asc()).all()

    summary = {
        'ended_events_checked': len(ended_events),
        'polluted_score_events': [],
        'reingested_events': [],
        'failed_reingest_events': [],
        'invalid_scores_deleted': 0,
        'invalid_degrees_deleted': 0,
        'degree_events_rebuilt': [],
        'degrees_removed': 0,
        'degrees_added': 0,
        'invalid_monthly_scores_deleted': 0,
    }

    # --- Step 1: Audit and re-sync scores for ended events ---
    for event in ended_events:
        eid = str(event.event_id)
        rows = Score.query.filter_by(event_id=eid).all()
        polluted = _is_polluted_score_set(rows)
        if polluted:
            summary['polluted_score_events'].append(eid)

        needs_fetch = reingest_all or polluted
        if needs_fetch and not skip_fetch:
            if dry_run:
                print(
                    f"[DRY RUN] Event {eid} ({event.name}): would re-fetch scores from upstream "
                    f"(rows={len(rows)}, polluted={polluted})"
                )
            else:
                ok = parse_and_store_event_data(eid)
                if ok:
                    summary['reingested_events'].append(eid)
                    print(f"[REINGEST] Event {eid}: refreshed final scores from upstream.")
                else:
                    summary['failed_reingest_events'].append(eid)
                    print(f"[WARN] Event {eid}: failed to re-fetch from upstream.")
                if sleep_seconds > 0:
                    time.sleep(sleep_seconds)
        elif polluted and skip_fetch:
            invalid_rows = [
                s for s in rows
                if not isinstance(s.rank, int) or isinstance(s.rank, bool) or s.rank < 1 or s.rank > 10
            ]
            if invalid_rows:
                summary['invalid_scores_deleted'] += len(invalid_rows)
                if dry_run:
                    print(
                        f"[DRY RUN] Event {eid}: would delete {len(invalid_rows)} invalid score row(s)."
                    )
                else:
                    for s in invalid_rows:
                        db.session.delete(s)
                    summary['reingested_events']  # keep existing keys intact
                    # Mark for heatmap cache check below
                    polluted = True

    # Clean up any leftover invalid scores (rank <= 0 / > 10 / NULL or dummy event 5001)
    if not event_ids:
        bad_scores_q = Score.query.filter(
            or_(
                Score.event_id == '5001',
                Score.rank.is_(None),
                Score.rank < 1,
                Score.rank > 10,
            )
        )
        bad_scores_count = bad_scores_q.count()
        if bad_scores_count:
            if dry_run:
                print(f"[DRY RUN] Would delete {bad_scores_count} remaining invalid score row(s).")
            else:
                deleted = bad_scores_q.delete(synchronize_session=False)
                summary['invalid_scores_deleted'] += deleted
                print(f"[CLEAN] Deleted {deleted} remaining invalid score row(s).")

    if not dry_run:
        db.session.commit()

    # --- Step 2: Clean & rebuild player_degrees in degrees.db ---
    bad_degrees_q = PlayerDegree.query.filter(
        or_(
            PlayerDegree.event_id == '5001',
            PlayerDegree.rank.is_(None),
            PlayerDegree.rank < 1,
            PlayerDegree.rank > 10,
        )
    )
    if event_ids:
        target_ids = {str(eid).strip() for eid in event_ids if str(eid).strip()}
        bad_degrees_q = bad_degrees_q.filter(PlayerDegree.event_id.in_(target_ids))

    bad_degrees_count = bad_degrees_q.count()
    summary['invalid_degrees_deleted'] = bad_degrees_count
    if bad_degrees_count:
        if dry_run:
            print(f"[DRY RUN] Would delete {bad_degrees_count} invalid player_degrees row(s) (rank <= 0 / > 10 / 5001).")
        else:
            bad_degrees_q.delete(synchronize_session=False)
            db.session.commit()
            print(f"[CLEAN] Deleted {bad_degrees_count} invalid player_degrees row(s).")

    max_processed_id = 0
    for event in ended_events:
        eid = str(event.event_id)
        if eid.isdigit():
            max_processed_id = max(max_processed_id, int(eid))

        t10_scores = _get_valid_event_t10_scores(eid)
        if not t10_scores:
            continue

        expected_set = {
            (str(s.uid), int(s.rank), get_degree_id_for_rank(int(s.rank)))
            for s in t10_scores
        }
        existing_rows = PlayerDegree.query.filter_by(event_id=eid).all()
        existing_set = {
            (str(d.uid), d.rank, d.degree_id)
            for d in existing_rows
        }

        if existing_set != expected_set:
            removed = len(existing_set - expected_set)
            added = len(expected_set - existing_set)
            summary['degree_events_rebuilt'].append(eid)
            summary['degrees_removed'] += removed
            summary['degrees_added'] += added
            if dry_run:
                print(
                    f"[DRY RUN] Event {eid}: player_degrees mismatch "
                    f"(remove {removed}, add {added})."
                )
            else:
                sync_event_player_degrees(eid, t10_scores)

    if not dry_run:
        if not event_ids and max_processed_id > 0:
            state = AppState.query.filter_by(key='last_processed_t10_event_id').first()
            if not state:
                state = AppState(key='last_processed_t10_event_id', value=str(max_processed_id))
                db.session.add(state)
            else:
                state.value = str(max(int(state.value or 0), max_processed_id))
        db.session.commit()

    # --- Step 3: Clean invalid monthly_scores ---
    if not event_ids:
        bad_monthly_q = MonthlyScore.query.filter(
            or_(
                MonthlyScore.rank.is_(None),
                MonthlyScore.rank < 1,
                MonthlyScore.rank > 10,
            )
        )
        bad_monthly_count = bad_monthly_q.count()
        summary['invalid_monthly_scores_deleted'] = bad_monthly_count
        if bad_monthly_count:
            if dry_run:
                print(f"[DRY RUN] Would delete {bad_monthly_count} invalid monthly_scores row(s).")
            else:
                bad_monthly_q.delete(synchronize_session=False)
                db.session.commit()
                print(f"[CLEAN] Deleted {bad_monthly_count} invalid monthly_scores row(s).")

    if not dry_run:
        for event in ended_events:
            eid = str(event.event_id)
            if eid in summary['reingested_events'] or not heatmap_cache_has_all_top_uids(eid):
                if has_unpruned_heatmap_history(event):
                    compute_event_heatmap_cache_from_db(eid)
                elif not skip_fetch:
                    compute_heatmap_cache(eid)
        clear_career_cache()
        clear_event_heatmap_cache()

    return summary


def main():
    parser = argparse.ArgumentParser(description="Audit, clean, and rebuild T10 scores and player_degrees")
    parser.add_argument('--dry-run', action='store_true', help='Preview issues without modifying databases')
    parser.add_argument('--reingest-all', action='store_true', help='Re-fetch final scores from upstream for ALL ended events')
    parser.add_argument('--skip-fetch', action='store_true', help='Offline mode: do not call upstream APIs')
    parser.add_argument('--sleep', type=float, default=0.5, help='Delay in seconds between upstream requests (default: 0.5)')
    parser.add_argument('--events', type=str, default='', help='Comma-separated event IDs to process (default: all ended)')
    args = parser.parse_args()

    event_ids = [e.strip() for e in args.events.split(',') if e.strip()] if args.events else None

    from app import app
    with app.app_context():
        db.create_all()
        summary = audit_and_rebuild_t10(
            reingest_all=args.reingest_all,
            skip_fetch=args.skip_fetch,
            dry_run=args.dry_run,
            sleep_seconds=args.sleep,
            event_ids=event_ids,
        )

    print("\n" + "=" * 60)
    print("T10 AUDIT & REBUILD SUMMARY" + (" (DRY RUN)" if args.dry_run else ""))
    print("=" * 60)
    print(f"Ended events checked:            {summary['ended_events_checked']}")
    print(f"Polluted score events found:     {len(summary['polluted_score_events'])}")
    print(f"Events re-ingested from API:     {len(summary['reingested_events'])}")
    print(f"Events failed re-ingest:         {len(summary['failed_reingest_events'])}")
    print(f"Invalid scores deleted:          {summary['invalid_scores_deleted']}")
    print(f"Invalid player_degrees deleted:  {summary['invalid_degrees_deleted']}")
    print(f"Events with degrees rebuilt:     {len(summary['degree_events_rebuilt'])}")
    print(f"Degree rows removed / added:     -{summary['degrees_removed']} / +{summary['degrees_added']}")
    print(f"Invalid monthly_scores deleted:  {summary['invalid_monthly_scores_deleted']}")


if __name__ == '__main__':
    main()
