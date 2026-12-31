"""NYSE trading days, the one calendar all engines and backtests use. Session hours are in wave_strategy/session.py."""

from datetime import date, timedelta
from functools import lru_cache

import pandas as pd
from pandas.tseries.holiday import (
    AbstractHolidayCalendar,
    GoodFriday,
    Holiday,
    USLaborDay,
    USMartinLutherKingJr,
    USMemorialDay,
    USPresidentsDay,
    USThanksgivingDay,
    nearest_workday,
    sunday_to_monday,
)


class _NYSEHolidayCalendar(AbstractHolidayCalendar):
    rules = [
        # on a Saturday it is not made up for: the Friday before is a trading day
        Holiday("New Year's Day", month=1, day=1, observance=sunday_to_monday),
        USMartinLutherKingJr,
        USPresidentsDay,
        GoodFriday,
        USMemorialDay,
        Holiday("Juneteenth", month=6, day=19, start_date="2022-01-01", observance=nearest_workday),
        Holiday("Independence Day", month=7, day=4, observance=nearest_workday),
        USLaborDay,
        USThanksgivingDay,
        Holiday("Christmas Day", month=12, day=25, observance=nearest_workday),
    ]


_CALENDAR = _NYSEHolidayCalendar()


@lru_cache(maxsize=None)
def _holidays(year: int) -> frozenset:
    return frozenset(day.date() for day in _CALENDAR.holidays(start=f"{year}-01-01", end=f"{year}-12-31"))


def is_market_holiday(day: date) -> bool:
    """A weekday the NYSE is closed on (weekends are not holidays)."""
    day = pd.Timestamp(day).date()
    return day.weekday() < 5 and day in _holidays(day.year)


def is_trading_day(day: date) -> bool:
    return day.weekday() < 5 and not is_market_holiday(day)


def previous_trading_day(day: date) -> date:
    day -= timedelta(days=1)
    while not is_trading_day(day):
        day -= timedelta(days=1)
    return day
