"""Project-wide UTC unix millisecond clock."""
import time

HOUR_MS = 3600000
DAY_MS = 86400000


def now_ms():
    """Return current UTC epoch time in ms."""
    return int(time.time() * 1000)
