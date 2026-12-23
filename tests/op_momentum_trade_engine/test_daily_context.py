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


def test_a_blank_day_blocks_the_ticker_for_20_sessions():
    daily = _daily(np.arange(100, 180))
    daily.iloc[-20] = np.nan
    ctx = day_context("BE", daily, SESSION)
    assert not ctx.tradable and "data gap" in ctx.skip_reason and str(daily.index[-20].date()) in ctx.skip_reason
    daily = _daily(np.arange(100, 180))
    daily.iloc[-21] = np.nan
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
