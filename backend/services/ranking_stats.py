"""Shared chart sampling and hourly statistics for event and monthly rankings."""

def row_timestamp(row):
    return row.timestamp


def row_pt(row):
    return row.pt


def _downsample_points(points, max_points):
    """Downsample a sorted list of {t, pt} dicts to at most max_points, preserving peaks."""
    if len(points) <= max_points:
        return points

    result = [points[0]]
    remaining_slots = max_points - 2  # reserve for first and last
    if remaining_slots <= 0:
        result.append(points[-1])
        return result

    inner = points[1:-1]
    bucket_size = max(1, len(inner) // remaining_slots)

    for i in range(0, len(inner), bucket_size):
        bucket = inner[i:i + bucket_size]
        # pick the point with the highest pt in each bucket to preserve peaks
        result.append(max(bucket, key=lambda p: p['pt']))

    result.append(points[-1])
    return result


def find_closest_point(scores, target_ts):
    if not scores:
        return None
    return min(scores, key=lambda score: abs(row_timestamp(score) - target_ts))


PRE_WINDOW_MAX_GAP_MS = 15 * 60 * 1000


def find_last_point_before(scores, target_ts):
    relevant_scores = [score for score in scores if row_timestamp(score) < target_ts]
    return max(relevant_scores, key=row_timestamp) if relevant_scores else None


def calculate_hourly_stats(player_history, start_ts, end_ts, is_new):
    hourly_speed = 0
    run_count = 0
    average_pt = 0

    if player_history and not is_new:
        ordered = sorted(player_history, key=row_timestamp)
        window_points = [
            record for record in ordered
            if start_ts <= row_timestamp(record) < end_ts
        ]
        if not window_points:
            return hourly_speed, run_count, average_pt

        pre_point = find_last_point_before(ordered, start_ts)
        if pre_point is not None and (start_ts - row_timestamp(pre_point)) <= PRE_WINDOW_MAX_GAP_MS:
            start_point = pre_point
        else:
            start_point = window_points[0]
        end_point = window_points[-1]

        start_point_ts = row_timestamp(start_point)
        end_point_ts = row_timestamp(end_point)
        if start_point_ts < end_point_ts:
            delta_pt = row_pt(end_point) - row_pt(start_point)
            time_diff_h = (end_point_ts - start_point_ts) / 3600000
            if time_diff_h > 0 and delta_pt > 0:
                hourly_speed = round(delta_pt / time_diff_h)

            # Align to [start_ts, end_ts) and monotonic peak_pt (matching heatmap_time.py).
            peak_pt = row_pt(start_point)
            for record in window_points:
                if row_timestamp(record) <= start_point_ts:
                    continue
                pt = row_pt(record)
                if pt > peak_pt:
                    run_count += 1
                    peak_pt = pt

            if run_count > 0 and delta_pt > 0:
                average_pt = delta_pt // run_count
    return hourly_speed, run_count, average_pt
