"""Early-close (13:00 ET) days in the opening-range backtest and the intraday analysis scripts.

The SIP feed keeps sending 5-min bars to 15:55 on those days; they are after-hours prints.
"""
from datetime import date, datetime, time
from unittest.mock import Mock

import pandas as pd
import pytest

from alpha_tech_tracker.op_momentum_strategy import op_momentum_backtest as backtest
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts import (
    intraday_leg_timing,
    or_winrate_pc_backtest,
    wave_risk_reward,
)

ET = "America/New_York"
HALF_DAY = date(2026, 11, 27)
FULL_DAY = date(2026, 11, 30)
DAYS = [date(2026, 11, d) for d in (18, 19, 20, 23, 24, 25)] + [HALF_DAY, FULL_DAY, date(2026, 12, 1)]
HALF_DAY_LAST_BAR = time(12, 50)  # the last bar a backtest trade may use: it ends at 12:55


def _frame(rows):
    index = pd.DatetimeIndex([pd.Timestamp(stamp, tz=ET) for stamp, *_ in rows])
    columns = ["Open", "High", "Low", "Close", "Volume"]
    return pd.DataFrame([row[1:] for row in rows], index=index, columns=columns)


def _stamps(day, start, end):
    return pd.date_range(f"{day} {start}", f"{day} {end}", freq="5min")


def _rising_bars(days=DAYS):
    """Regular-session bars only, each closing a cent above the one before: every OR is bullish."""
    rows, price = [], 100.0
    for day in days:
        last = "12:55" if day == HALF_DAY else "15:55"
        for stamp in _stamps(day, "09:30", last):
            price += 0.01
            rows.append((stamp, price - 0.005, price + 0.002, price - 0.007, price, 1000))
    return _frame(rows)


def _outside_session_bars(days=DAYS):
    """Premarket and after-hours bars, far from the session's prices and on heavy volume."""
    rows = []
    for day in days:
        close = "13:00" if day == HALF_DAY else "16:00"
        for stamp in list(_stamps(day, "04:00", "09:25")) + list(_stamps(day, close, "19:55")):
            rows.append((stamp, 50.0, 250.0, 40.0, 50.0, 1_000_000))
    return _frame(rows)


def _with_outside_session(bars, days=DAYS):
    return pd.concat([bars, _outside_session_bars(days)]).sort_index()


def _signals(bars, **kwargs):
    kwargs.setdefault("opening_bars", 3)
    return backtest.compute_signals_with_backtest(bars, **kwargs)


def _row(results, day):
    rows = results[results["date"] == day] if not results.empty else results
    assert len(rows) == 1, f"expected one trade on {day}, got {len(rows)}"
    return rows.iloc[0]


def _close_at(bars, day, clock):
    return round(bars.loc[pd.Timestamp(f"{day} {clock}", tz=ET), "Close"], 2)


class TestRegularBars:
    def test_each_day_ends_at_its_own_close(self):
        from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import regular_bars

        kept = regular_bars(_with_outside_session(_rising_bars()))

        pd.testing.assert_frame_equal(kept, _rising_bars())

    def test_timezone_naive_index(self):
        from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import regular_bars

        bars = _with_outside_session(_rising_bars())
        bars.index = bars.index.tz_localize(None)

        assert list(regular_bars(bars).index) == list(_rising_bars().index.tz_localize(None))

    def test_empty_frame(self):
        from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import regular_bars

        assert regular_bars(pd.DataFrame()).empty


class TestBacktest:
    def test_half_day_trade_ends_before_the_13_00_close(self):
        bars = _with_outside_session(_rising_bars())

        trade = _row(_signals(bars), HALF_DAY)

        assert trade["exit_reason"] == "end_of_day"
        assert trade["exit_price"] == _close_at(bars, HALF_DAY, "12:50")
        assert trade["total_post_bars"] == 38  # 09:45 .. 12:50

    def test_full_day_still_ends_at_15_50(self):
        bars = _with_outside_session(_rising_bars())

        trade = _row(_signals(bars), FULL_DAY)

        assert trade["exit_price"] == _close_at(bars, FULL_DAY, "15:50")
        assert trade["total_post_bars"] == 74

    @pytest.mark.parametrize("window", ["09:30", "10:00", "11:45"])
    def test_premarket_and_after_hours_bars_change_nothing(self, window):
        """Covers both kinds of day, and the averages and volume baselines of later days."""
        options = dict(opening_start_time=window, or_bar_lookback=3, trailing_ma_switch="after-arm",
                       min_first_bar_volume_mult=0.5)
        clean = _signals(_rising_bars(), **options)

        assert {HALF_DAY, FULL_DAY} <= set(clean["date"])
        pd.testing.assert_frame_equal(_signals(_with_outside_session(_rising_bars()), **options), clean)

    def test_averages_computed_by_the_caller_are_recomputed_without_the_dropped_bars(self):
        bars = _with_outside_session(_rising_bars())
        for period in (20, 50, 200):
            bars[f"MA{period}"] = bars["Close"].rolling(period).mean()

        pd.testing.assert_frame_equal(_signals(bars), _signals(_rising_bars()))

    def test_no_entry_without_a_later_bar_to_exit_on(self):
        bars = _with_outside_session(_rising_bars())

        results = _signals(bars, opening_start_time="12:35")  # entry 12:50 on the half day

        assert HALF_DAY not in set(results["date"])
        assert _row(results, FULL_DAY)["total_post_bars"] > 0

    def test_latest_half_day_entry_has_bars_left_to_exit_on(self):
        bars = _with_outside_session(_rising_bars())

        trade = _row(_signals(bars, opening_start_time="12:30"), HALF_DAY)  # entry 12:45

        assert trade["total_post_bars"] == 2  # 12:45 and 12:50
        assert trade["exit_price"] == _close_at(bars, HALF_DAY, "12:50")

    def test_window_after_the_early_close_does_not_trade(self):
        results = _signals(_with_outside_session(_rising_bars()), opening_start_time="13:15")

        assert HALF_DAY not in set(results["date"])
        assert FULL_DAY in set(results["date"])

    def test_only_after_hours_bars_give_no_trades(self):
        bars = _rising_bars()
        bars.index = bars.index + pd.Timedelta(hours=7)  # 16:30 onwards

        assert _signals(bars).empty

    def test_empty_frame(self):
        assert _signals(pd.DataFrame()).empty


def _reversal_day(day, trigger_clock):
    """A bearish 12:00 OR stopped out at 12:20, then a close above the OR high at `trigger_clock`."""
    specs = {
        "12:00": (102, 102, 99, 101.0),
        "12:05": (101, 101, 99, 100.0),
        "12:10": (100, 100, 98, 98.5),
        "12:15": (98.5, 99, 98, 98.2),
        "12:20": (99.5, 100, 99, 99.8),
    }
    rows = []
    for stamp in _stamps(day, "12:00", "12:55"):
        clock = stamp.strftime("%H:%M")
        bar = specs.get(clock, (99, 100, 99, 99.5))
        if clock >= trigger_clock:
            bar = (103, 104, 102, 103.5)
        rows.append((stamp, *bar, 1000))
    bars = _frame(rows)
    return bars.assign(MA20=105.0, MA50=105.0, MA200=105.0)


class TestReEntryCutoff:
    @pytest.mark.parametrize("day, trigger, reversals", [
        (date(2026, 11, 25), "12:50", 1),  # control: a full day takes this reversal
        (HALF_DAY, "12:45", 1),
        (HALF_DAY, "12:50", 0),
    ])
    def test_no_new_reversal_in_the_last_minutes_before_the_close(self, day, trigger, reversals):
        results = _signals(_reversal_day(day, trigger), opening_start_time="12:00", enable_reversal=True)

        assert int(results["is_reversal"].sum()) == reversals


class TestQqqOrAlignment:
    def test_an_opening_range_running_past_the_early_close_is_left_out(self, mocker):
        mocker.patch.object(backtest, "fetch_bars",
                            return_value={"QQQ": _with_outside_session(_rising_bars())})

        skip_bull, skip_bear = backtest.build_qqq_or_alignment(DAYS[0], DAYS[-1], 3, "12:50")

        assert FULL_DAY in skip_bear
        assert HALF_DAY not in skip_bull | skip_bear


class TestWinRatePutCallBacktest:
    def _outcomes(self, bars, trailing_start=10 ** 6):
        return or_winrate_pc_backtest.build_session_outcomes(
            bars, 3, time(14, 15), trailing_start, False, 8
        )

    def test_half_day_time_exit_is_the_13_00_close(self):
        outcomes = self._outcomes(_with_outside_session(_rising_bars()))

        assert outcomes[HALF_DAY]["exit_bar"] == "12:55"
        assert outcomes[FULL_DAY]["exit_bar"] == "14:10"

    def test_premarket_and_after_hours_bars_change_nothing(self):
        clean = self._outcomes(_rising_bars(), trailing_start=1)

        assert {HALF_DAY, FULL_DAY} <= set(clean)
        assert self._outcomes(_with_outside_session(_rising_bars()), trailing_start=1) == clean


class TestLegTimingSessions:
    def test_keeps_each_days_regular_session(self):
        sessions = dict(intraday_leg_timing.regular_sessions(_with_outside_session(_rising_bars())))

        pd.testing.assert_frame_equal(pd.concat(list(sessions.values())), _rising_bars())
        assert sessions[HALF_DAY].index[-1].time() == time(12, 55)

    def test_day_with_only_after_hours_bars_is_not_a_session(self):
        assert intraday_leg_timing.regular_sessions(_outside_session_bars()) == []


class TestRunAnalysisSessions:
    def test_keeps_each_days_regular_session(self):
        script = pytest.importorskip(
            "alpha_tech_tracker.op_momentum_strategy.analysis_scripts.intraday_run_analysis"
        )

        sessions = dict(script.session_frames(_with_outside_session(_rising_bars())))

        pd.testing.assert_frame_equal(pd.concat(list(sessions.values())), _rising_bars())


class TestWaveRegularHours:
    def test_premarket_and_after_hours_bars_are_dropped(self):
        frame = wave_risk_reward.regular_hours(_with_outside_session(_rising_bars()))

        pd.testing.assert_frame_equal(frame, wave_risk_reward.regular_hours(_rising_bars()))
        assert frame[frame.index.date == HALF_DAY].index[-1].time() == time(12, 55)
        assert frame[frame.index.date == FULL_DAY].index[-1].time() == time(15, 55)

    def test_no_overnight_entry_from_an_after_hours_bar(self):
        frame = wave_risk_reward.regular_hours(_with_outside_session(_rising_bars()))
        params = wave_risk_reward.WaveRiskRewardParams(overnight_hold="always", box_signals=False)

        result = wave_risk_reward.analyze_bars(wave_risk_reward.add_moving_averages(frame), params)

        entries = {signal["time"].date() for signal in result["signals"]}
        assert FULL_DAY in entries
        assert HALF_DAY not in entries


def test_day_cutoffs_move_with_the_early_close():
    assert backtest._day_cutoffs(FULL_DAY) == (time(15, 55), time(15, 48))
    assert backtest._day_cutoffs(HALF_DAY) == (time(12, 55), time(12, 48))
    assert backtest._day_cutoffs(datetime(2026, 12, 24).date()) == (time(12, 55), time(12, 48))


@pytest.mark.parametrize("live", [True, False])
def test_the_engines_averages_leave_out_the_bars_after_an_early_close(live):
    from alpha_tech_tracker.op_momentum_strategy.signal_engine import LiveSignalEngine
    index = pd.date_range("2026-12-24 09:30", "2026-12-24 16:00", freq="5min", tz="America/New_York")
    bars = pd.DataFrame({c: 100.0 for c in ("Open", "High", "Low", "Close", "Volume")}, index=index)
    bars.loc[bars.index.hour >= 13, "Close"] = 500.0
    client = Mock()
    client.warmup.return_value = client.fetch_bars.return_value = {"AMD": bars}
    engine = LiveSignalEngine(tickers=["AMD"], opening_bars=3, on_signal=lambda e: None, market_data_client=client)

    if live:
        engine.start()
    else:
        engine._warmup_from_cache(date(2026, 12, 28), market_data_client=client)

    history = engine._history["AMD"]
    assert (len(history), history["MA20"].iloc[-1]) == (42, 100.0)
