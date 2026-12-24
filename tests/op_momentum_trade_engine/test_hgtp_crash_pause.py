"""The crash-pause study's day simulation (analysis_scripts/hgtp_crash_pause.py)."""

from datetime import date, time

import numpy as np
import pytest

from alpha_tech_tracker.op_momentum_strategy.analysis_scripts import hgtp_crash_pause as study
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.rules import RuleSpec, Signal

DAY = date(2026, 12, 1)
QQQ = (100.0, 99.0, np.full(78, 97.0))  # 3% down and below its open all day


def _candidate(ticker, prices=(), side=1, bar=0, dip=True, stop=None, usd=10_000, cost=0.0, refused=None):
    """Entered at 100; prices: {bar: close}, each lasting until the next."""
    closes, price = [], 100.0
    for k in range(78):
        price = dict(prices).get(k, price)
        closes.append(price)
    signal = Signal(RuleSpec(ticker, "gap_fade", time(9, 35)), side, 100.0, stop)
    return study.Candidate(DAY, ticker, side, bar, 100.0, np.array(closes), 5.0, cost, usd, dip, stop, signal, refused)


def _run(candidates, dips=None, **options):
    return {c.ticker: (round(usd, 2), k, reason)
            for c, usd, k, reason in study.simulate_day(candidates, study.book_chooser(dips), QQQ, **options)}


def test_without_a_mechanism_a_trade_ends_at_its_stop_or_the_close():
    trades = _run([_candidate("A", {10: 80.0, 77: 90.0}), _candidate("B", {10: 98.0, 11: 90.0}, stop=99.0)])
    assert trades == {"A": (-1000, 77, "close"), "B": (-200, 10, "stop")}


@pytest.mark.parametrize("side,price", [(1, 95.0), (-1, 105.0)])
def test_the_emergency_stop(side, price):
    assert _run([_candidate("A", {20: price}, side=side)], stop=1.0)["A"] == (-500, 20, "emergency stop")
    assert _run([_candidate("A", {20: price}, side=side)], stop=1.0, slip=10)["A"] == (-510, 20, "emergency stop")
    assert _run([_candidate("A", {20: 100 + (price - 100) * 0.99}, side=side)], stop=1.0)["A"][2] == "close"
    assert _run([_candidate("A", {75: price}, side=side)], stop=1.0)["A"][2] == "close"  # after the 15:40 bar
    assert _run([_candidate("A", {20: price}, side=side, stop=100 - side * 9.0)], stop=1.0)["A"][2] == "close"


def test_the_loss_limit_counts_open_and_closed_trades_after_cost():
    a, b = _candidate("A", {5: 95.0}, stop=96.0), _candidate("B", {8: 96.1}, cost=0.2)  # -500, then -390 - 20
    late = _candidate("C", bar=12)
    assert _run([a, b, late], limit=3) == {"A": (-500, 5, "stop"), "B": (-410, 77, "close")}
    assert _run([a, b, late], limit=3, flat=True) == {"A": (-500, 5, "stop"), "B": (-410, 8, "loss limit")}
    assert set(_run([a, b, late], limit=3.1)) == {"A", "B", "C"}


def test_a_falling_market_stops_only_dip_buys():
    candidates = [_candidate("A"), _candidate("B", dip=False)]
    assert set(_run(candidates, qqq_drop=3)) == {"B"}
    assert set(_run(candidates, qqq_drop=3.1)) == {"A", "B"}


def test_the_cap_on_dip_buys_leaves_the_slot_to_others():
    candidates = [_candidate(t) for t in "AB"] + [_candidate(t, dip=False, bar=5) for t in "CD"]
    assert set(_run(candidates, dips=1)) == {"A", "C", "D"}
    assert set(_run([_candidate("A", refused="restricted")] + candidates[1:], dips=1)) == {"B", "C", "D"}


def test_what_makes_a_setting_fail():
    base = dict(pnl=1000, crash=-100, worst=-50, drawdown=-80)
    assert study.failed(dict(pnl=900, crash=-99, worst=-49, drawdown=-80), base) == []
    assert study.failed(dict(pnl=899, crash=-100, worst=-50, drawdown=-81), base) == [
        "20 days", "worst day", "drawdown", "P&L"]
    assert study.failed(dict(base, pnl=-1101, crash=0, worst=0), dict(base, pnl=-1000)) == ["P&L"]
