"""Session times for the wave setup strategy."""

from datetime import datetime, time, timedelta

import pytz

from alpha_tech_tracker.op_momentum_strategy.market_calendar import (  # noqa: F401 (re-exported)
    is_trading_day,
    previous_trading_day,
)

ET = pytz.timezone("America/New_York")
MARKET_OPEN = time(9, 30)
PRE_OPEN_ALERT = time(9, 25)
REGULAR_CLOSE = time(16, 0)
EARLY_CLOSE = time(13, 0)
AFTER_CLOSE_MINUTES = 5
BAR_MINUTES = 5


def _now_et():
    return datetime.now(ET)


def session_close(day):
    """13:00 on NYSE early-close days (July 3 Mon-Thu, the day after Thanksgiving, Dec 24 on a
    trading day), else 16:00."""
    if day.month == 7 and day.day == 3 and day.weekday() <= 3:
        return EARLY_CLOSE
    if day.month == 11 and day.weekday() == 4 and 23 <= day.day <= 29:
        return EARLY_CLOSE
    if day.month == 12 and day.day == 24 and is_trading_day(day):
        return EARLY_CLOSE
    return REGULAR_CLOSE


def regular_session(bars):
    """One day's bars from 09:30 up to that day's close, without premarket and after-hours bars."""
    if bars.empty:
        return bars
    clock = bars.index.time
    return bars[(clock >= MARKET_OPEN) & (clock < session_close(bars.index[0].date()))]


def regular_bars(bars):
    """`regular_session` for bars spanning any number of days."""
    if bars.empty:
        return bars
    minutes = bars.index.hour * 60 + bars.index.minute
    days = bars.index.normalize()
    keep = (minutes >= _minute_of_day(MARKET_OPEN)) & (minutes < _minute_of_day(REGULAR_CLOSE))
    early = [day for day in days.unique() if session_close(day.date()) < REGULAR_CLOSE]
    if early:
        keep &= ~(days.isin(early) & (minutes >= _minute_of_day(EARLY_CLOSE)))
    return bars if keep.all() else bars[keep]


def _minute_of_day(clock):
    return clock.hour * 60 + clock.minute


def period_start(timestamp):
    return timestamp.replace(second=0, microsecond=0) - timedelta(minutes=timestamp.minute % BAR_MINUTES)
