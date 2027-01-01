from datetime import date, time

import numpy as np
import pandas as pd
import pytest

from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.best_entry_window import (
    entry_outcome,
    is_half_day,
    market_label,
    market_relation,
    pick_best,
    session_windows,
    summarize_windows,
    walk_forward,
)

MARKET_TZ = "America/New_York"


def _outcome(rows, stop=1.0, target=2.0):
    o, h, l, c = np.array(rows, dtype=float).T
    return entry_outcome(o, h, l, c, 0, stop, target)


def _rows(days, pnl_by_window):
    return pd.DataFrame([
        {"session": day, "side": "long", "window": window, "run": pnl + 1, "pnl": pnl,
         "hit": float(pnl > 0), "adr_pct": 2.0}
        for day in days for window, pnl in pnl_by_window(day).items()
    ])


class TestEntryOutcome:
    def test_target_before_stop_is_a_success(self):
        outcome = _outcome([(100, 101, 99.5, 101), (101, 103, 100.5, 102), (102, 102, 98, 98)])
        assert outcome == (3, 2, True)

    def test_stop_before_target_keeps_only_the_earlier_run(self):
        outcome = _outcome([(100, 101, 99.5, 101), (101, 101, 98.5, 99), (99, 110, 99, 110)])
        assert outcome == (1, -1, False)

    def test_bar_touching_both_counts_as_a_stop(self):
        assert _outcome([(100, 103, 98, 102)]) == (0, -1, False)

    def test_gap_through_the_stop_fills_at_the_open(self):
        assert _outcome([(100, 100.5, 99.5, 100), (97, 98, 96, 97)])[1] == -3

    def test_neither_hit_exits_at_the_close(self):
        outcome = _outcome([(100, 100.5, 99.5, 100), (100, 101, 99.5, 100.75)])
        assert outcome == (1, 0.75, False)


def test_session_windows_scores_shorts_on_a_falling_day():
    prices = np.linspace(100, 96, 13)
    index = pd.date_range(pd.Timestamp("2026-09-01 09:30", tz=MARKET_TZ), periods=12, freq="5min")
    frame = pd.DataFrame({"Open": prices[:-1], "High": prices[:-1], "Low": prices[1:],
                          "Close": prices[1:]}, index=index)

    rows = {(r["side"], r["window"]): r for r in session_windows(frame, 4.0, 0.25, 0.5, 30, 0)}

    assert rows[("short", time(9, 30))]["hit"] == 1
    assert rows[("short", time(9, 30))]["pnl"] == pytest.approx(0.5)
    assert rows[("long", time(9, 30))]["hit"] == 0
    assert rows[("long", time(9, 30))]["pnl"] < 0


def test_pick_best_needs_an_above_average_run():
    summary = pd.DataFrame({
        "side": "long", "window": [time(9, 30), time(10), time(10, 30)],
        "run": [0.5, 0.2, 0.6], "run_avg": 0.43, "pnl": [0.1, 0.9, 0.05], "sessions": 20,
    })
    assert pick_best(summary)["window"] == time(9, 30)
    assert pick_best(summary, "short") is None


def test_walk_forward_never_sees_the_scored_day():
    days = [date(2026, 9, d) for d in range(1, 5)]

    def pnl(day):
        sign = -1.0 if day == days[-1] else 1.0
        return {time(9, 30): sign, time(10): -sign}

    check = walk_forward(_rows(days, pnl), sessions=3, check_sessions=10)

    assert list(check["session"]) == [days[-1]]
    assert check["promised_pnl"].iloc[0] == 1.0
    assert check["pnl"].iloc[0] == -1.0


def test_summarize_windows_reports_the_side_average():
    summary = summarize_windows(
        _rows([date(2026, 9, 1), date(2026, 9, 2)], lambda d: {time(9, 30): 1.0, time(10): -1.0})
    )
    assert list(summary["hit_avg"]) == [0.5, 0.5]
    assert list(summary["sessions"]) == [2, 2]


def test_market_relation_measures_an_inverse_mover():
    moves = np.array([1.0, -1.0, 2.0, -2.0, 1.0])
    index = [date(2026, 9, d) for d in range(1, 7)]
    bench = pd.DataFrame({"Close": 100 * np.cumprod(np.r_[1, 1 + moves / 100])}, index=index)
    ticker = pd.DataFrame({"Close": 100 * np.cumprod(np.r_[1, 1 - 2 * moves / 100])}, index=index)
    stamps = pd.date_range(pd.Timestamp("2026-09-02 09:30", tz=MARKET_TZ), periods=5, freq="30min")

    relation = market_relation(
        ticker, bench, pd.Series(-2 * moves, stamps), pd.Series(moves, stamps), sessions=5
    )

    assert relation["label"] == "AGAINST"
    assert relation["beta"] == pytest.approx(-2)
    assert relation["intraday_beta"] == pytest.approx(-2)
    assert relation["same_way"] == 0
    assert relation["on_down"] == pytest.approx(3)


def test_market_label_bands():
    assert [market_label(c) for c in (0.7, 0.3, 0.0, -0.4)] == [
        "WITH", "loosely with", "independent", "AGAINST"]


def test_half_days():
    assert is_half_day(date(2026, 11, 27)) and is_half_day(date(2025, 12, 24))
    assert not is_half_day(date(2026, 11, 20))
