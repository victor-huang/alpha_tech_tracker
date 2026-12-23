"""Prior-session values of a ticker (strategies/daily_context.py)."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from alpha_tech_tracker.op_momentum_strategy.strategies.daily_context import (
    context_table, daily_bars, day_context,
)

SESSION = date(2026, 7, 1)


def _daily(close, spread=2.0):
    close = np.asarray(close, float)
    index = pd.bdate_range(end="2026-06-30", periods=len(close))
    return pd.DataFrame({"open": close - 0.5, "high": close + spread / 2, "low": close - spread / 2, "close": close},
                        index=index)


def _session_bars(day, n, price=10.0, names=("Open", "High", "Low", "Close")):
    index = pd.date_range(f"{day:%Y-%m-%d} 09:30", periods=n, freq="5min")
    return pd.DataFrame(np.tile([price, price + 1, price - 1, price + 0.5], (n, 1)), index=index, columns=names)


@pytest.mark.parametrize("names", [("Open", "High", "Low", "Close"), ("open", "high", "low", "close")])
def test_daily_bars(names):
    days = [pd.Timestamp("2026-06-29"), pd.Timestamp("2026-06-30")]
    daily = daily_bars({d: _session_bars(d, 78, names=names) for d in reversed(days)})
    assert list(daily.index) == days
    assert daily.iloc[0].tolist() == [10.0, 11.0, 9.0, 10.5]


def test_a_session_with_missing_bars_is_a_blank_day():
    full, short, half = pd.Timestamp("2026-06-29"), pd.Timestamp("2026-06-30"), pd.Timestamp("2025-11-28")
    daily = daily_bars({full: _session_bars(full, 71), short: _session_bars(short, 70), half: _session_bars(half, 42)})
    assert not daily.loc[full].isna().any() and daily.loc[short].isna().all() and not daily.loc[half].isna().any()


def test_values_of_the_sessions_before():
    daily = _daily(np.arange(100, 180))
    ctx = day_context("BE", daily, SESSION)
    assert ctx.tradable and ctx.skip_reason is None
    assert (ctx.prior_open, ctx.prior_high, ctx.prior_low, ctx.prior_close) == (178.5, 180, 178, 179)
    assert ctx.adr == ctx.prior_adr == 2.0
    assert ctx.ma20 == np.arange(160, 180).mean() and ctx.ma50 == np.arange(130, 180).mean()
    assert ctx.stage == 1


@pytest.mark.parametrize("close,stage", [
    (np.arange(100, 180), 1), (np.arange(180, 100, -1), -1), (np.full(80, 50.0), 0), (np.arange(100, 130), 0),
])
def test_stage(close, stage):
    assert day_context("BE", _daily(close), SESSION).stage == stage


def test_the_session_itself_and_later_days_change_nothing():
    daily = _daily(np.random.RandomState(1).normal(100, 5, 90))
    for day in daily.index[60:80]:
        before = day_context("BE", daily[daily.index < day], day.date())
        assert before == day_context("BE", daily, day.date())
        row = context_table(daily).loc[day]
        assert (before.adr, before.ma20, before.stage) == (row.adr, row.ma20, row.stage)


def test_a_blank_day_blocks_the_ticker_for_21_sessions():
    daily = _daily(np.arange(100, 180))
    daily.iloc[-21] = np.nan
    ctx = day_context("BE", daily, SESSION)
    assert not ctx.tradable and "data gap" in ctx.skip_reason and str(daily.index[-21].date()) in ctx.skip_reason
    daily = _daily(np.arange(100, 180))
    daily.iloc[-22] = np.nan
    ctx = day_context("BE", daily, SESSION)
    assert ctx.tradable and ctx.stage == 0


def test_skips():
    assert "history" in day_context("BE", _daily(np.arange(100, 110)), SESSION).skip_reason
    assert "history" in day_context("BE", _daily([]), SESSION).skip_reason
    cheap = _daily(np.full(60, 6.0))
    assert "$10" in day_context("BE", cheap, SESSION).skip_reason
    assert day_context("BE", cheap, SESSION, raw_factor=2).tradable
    assert day_context("BE", cheap, SESSION, raw_factor=2).raw_prior_close == 12
    assert "early close" in day_context("BE", _daily(np.full(60, 50.0)), date(2026, 11, 27)).skip_reason


@pytest.mark.parametrize("day,regular", [("2026-06-29", 78), ("2025-11-28", 42)])
def test_bars_outside_the_regular_hours_do_not_count(day, regular):
    day = pd.Timestamp(day)
    whole = _session_bars(day, regular)
    before = _session_bars(day, 6, price=500.0).set_index(pd.date_range(f"{day:%Y-%m-%d} 09:00", periods=6, freq="5min"))
    after = _session_bars(day, 6, price=1.0).set_index(
        pd.date_range(whole.index[-1] + pd.Timedelta("5min"), periods=6, freq="5min"))
    assert daily_bars({day: pd.concat([before, whole, after])}).equals(daily_bars({day: whole}))
    short = whole.iloc[:int(regular * 0.8)]  # the bars after the close don't fill up a session with a gap
    assert daily_bars({day: pd.concat([short, after, after])}).isna().values.all()


def test_the_session_before_has_to_be_there():
    daily = _daily(np.arange(100, 180))
    ctx = day_context("BE", daily.iloc[:-1], SESSION)
    assert not ctx.tradable and "2026-06-30" in ctx.skip_reason
    ctx = day_context("BE", daily.drop(daily.index[-2]), SESSION)  # the short-sale check needs that close
    assert not ctx.tradable and "2026-06-29" in ctx.skip_reason
    assert day_context("BE", daily, SESSION).tradable
    # Monday after a long weekend, and the day after a day of mourning
    daily.index = pd.bdate_range(end="2026-07-02", periods=80)
    assert day_context("BE", daily, date(2026, 7, 6)).tradable
    daily.index = pd.bdate_range(end="2025-01-08", periods=80)
    assert day_context("BE", daily, date(2025, 1, 10)).tradable
    # 12-31 is a session, also when New Year's Day falls on a Saturday
    daily.index = pd.bdate_range(end="2021-12-31", periods=80)
    assert day_context("BE", daily, date(2022, 1, 3)).tradable


@pytest.mark.parametrize("ago,unknown", [(21, True), (22, True), (60, True), (61, False)])
def test_a_stage_that_cannot_be_known_says_so(ago, unknown):
    daily = _daily(np.arange(100, 180))
    daily.iloc[-ago] = np.nan
    ctx = day_context("BE", daily, SESSION)
    assert (ctx.stage_unknown is not None) is unknown and (ctx.stage == 0) is unknown
    if unknown:
        assert f"back in {61 - ago} sessions" in ctx.stage_unknown


@pytest.mark.parametrize("sessions,unknown", [(59, True), (60, False)])
def test_a_new_listing_has_no_stage_for_60_sessions(sessions, unknown):
    ctx = day_context("BE", _daily(np.arange(100, 100 + sessions)), SESSION)
    assert ctx.tradable and (ctx.stage_unknown is not None) is unknown and (ctx.stage == 0) is unknown


def test_a_ticker_that_does_not_move_is_skipped():
    assert not day_context("BE", _daily(np.full(60, 50.0), spread=0.0), SESSION).tradable


def test_the_range_known_a_session_earlier_is_needed_too():
    assert not day_context("BE", _daily(np.arange(100, 120)), SESSION).tradable
    assert day_context("BE", _daily(np.arange(100, 121)), SESSION).tradable
