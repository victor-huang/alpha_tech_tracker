from datetime import date, timedelta

import pytest

from alpha_tech_tracker.op_momentum_strategy import contract_selector, selectors, trade_engine
from alpha_tech_tracker.op_momentum_strategy.market_calendar import (
    is_market_holiday,
    is_trading_day,
    previous_trading_day,
)
from alpha_tech_tracker.op_momentum_strategy.wave_strategy import session

# the NYSE's published holidays
NYSE_HOLIDAYS = {
    2026: [(1, 1), (1, 19), (2, 16), (4, 3), (5, 25), (6, 19), (7, 3), (9, 7), (11, 26), (12, 25)],
    2027: [(1, 1), (1, 18), (2, 15), (3, 26), (5, 31), (6, 18), (7, 5), (9, 6), (11, 25), (12, 24)],
}


def _weekdays(year):
    day = date(year, 1, 1)
    while day.year == year:
        if day.weekday() < 5:
            yield day
        day += timedelta(days=1)


@pytest.mark.parametrize("year", sorted(NYSE_HOLIDAYS))
def test_the_calendar_is_the_published_one(year):
    closed = [day for day in _weekdays(year) if is_market_holiday(day)]

    assert closed == [date(year, month, day) for month, day in NYSE_HOLIDAYS[year]]


@pytest.mark.parametrize("year", sorted(NYSE_HOLIDAYS))
def test_every_engine_has_the_same_trading_days(year):
    days = list(_weekdays(year))

    assert [not contract_selector._is_nyse_holiday(d) for d in days] == [session.is_trading_day(d) for d in days]
    assert selectors._trading_days_in_range(days[0], days[-1]) == [d for d in days if is_trading_day(d)]


def test_new_years_day_on_a_saturday_leaves_the_friday_open():
    assert is_trading_day(date(2021, 12, 31))
    assert is_trading_day(date(2027, 12, 31))


def test_juneteenth_is_a_holiday_from_2022():
    assert is_trading_day(date(2020, 6, 19))
    assert not is_trading_day(date(2023, 6, 19))


def test_the_day_after_mlk_day_looks_back_to_friday():
    assert previous_trading_day(date(2027, 1, 19)) == date(2027, 1, 15)
    assert trade_engine._prior_trading_day(date(2027, 1, 19)) == date(2027, 1, 15)
    assert trade_engine._next_trading_day(date(2027, 1, 15)) == date(2027, 1, 19)
