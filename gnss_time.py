"""
gnss_time.py - convert calendar dates to GPS week and seconds of week (TOW)

GPS time counts seconds continuously from 6 Jan 1980 00:00:00 and never adds
leap seconds. Broadcast ephemerides use "seconds of the GPS week" (0..604800),
so every time in the SPP code is converted to that form.
"""

from datetime import datetime

GPS_EPOCH = datetime(1980, 1, 6)
SECONDS_PER_WEEK = 604800.0
HALF_WEEK = 302400.0


def gps_week_tow(t):
    """datetime in GPS time -> (GPS week, seconds of week)."""
    dt = t - GPS_EPOCH
    total = dt.days * 86400.0 + dt.seconds + dt.microseconds * 1e-6
    week = int(total // SECONDS_PER_WEEK)
    return week, total - week * SECONDS_PER_WEEK


def wrap_week(dt):
    """Time difference in seconds, corrected for a week rollover (IS-GPS-200, 20.3.3.4.3).
    If two times sit on either side of Sunday 00:00, their raw difference is about
    +-604800 s, which is wrong by one week."""
    if dt > HALF_WEEK:
        dt -= SECONDS_PER_WEEK
    elif dt < -HALF_WEEK:
        dt += SECONDS_PER_WEEK
    return dt
