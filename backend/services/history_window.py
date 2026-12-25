"""Indexed history reads for hourly statistics, including nearest boundary points."""
from sqlalchemy import func, select, union_all

from models import db


def get_history_window(model, period_column, period_id, uids, start_ts, end_ts):
    # Include predecessor for run counts and both neighbors for boundary speed.
    queries = []
    for uid in dict.fromkeys(uids):
        scope = (period_column == period_id, model.uid == uid)
        before = select(func.max(model.timestamp)).where(
            *scope, model.timestamp < start_ts
        ).scalar_subquery()
        after = select(func.min(model.timestamp)).where(
            *scope, model.timestamp > end_ts
        ).scalar_subquery()
        queries.append(select(model.uid, model.timestamp, model.pt).where(
            *scope,
            model.timestamp >= func.coalesce(before, start_ts),
            model.timestamp <= func.coalesce(after, end_ts),
        ))
    if not queries:
        return []
    # Chunk UNION ALL to bound SQL parameter count.
    rows = []
    for offset in range(0, len(queries), 50):
        rows.extend(db.session.execute(
            union_all(*queries[offset:offset + 50]).order_by('timestamp')
        ).all())
    if len(queries) > 50:
        rows.sort(key=lambda row: row.timestamp)
    return rows
