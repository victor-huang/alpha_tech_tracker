import argparse

import numpy as np
import pandas as pd
import pytest

from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.drive_daily_wave_check import (
    books,
    daily_wave_trend,
    drive_trade,
    fetch_bars,
    main,
    parse_setting,
    session_frame,
    setting_label,
)

MARKET_TZ = "America/New_York"
MODULE = "alpha_tech_tracker.op_momentum_strategy.analysis_scripts.drive_daily_wave_check"
SETTING = (3, 0.236, 0.10)


def _session(day, rows, first="09:30"):
    """5-min bars from `first` on `day`, rows of (open, high, low, close)."""
    index = pd.date_range(pd.Timestamp(f"{day} {first}", tz=MARKET_TZ), periods=len(rows), freq="5min")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=index)


def _daily(closes, start="2026-01-05"):
    days = pd.bdate_range(start, periods=len(closes))
    return pd.DataFrame({"open": closes, "high": closes, "low": closes, "close": closes}, index=days)


def _flat_day_bars(day, price):
    """Three flat bars at `price`: a session whose daily close is `price` and whose drive is flat (no trade)."""
    return _session(day, [(price, price, price, price)] * 3)


UP_THEN_DOWN = [100, 105, 110, 115, 120, 125, 130, 135, 140, 145, 150, 135, 134, 133]


class TestParseSetting:
    def test_parses_length_bounce_and_minimum_change(self):
        assert parse_setting("5:0.382:0.15") == (5, 0.382, 0.15)

    def test_rejects_a_malformed_setting(self):
        with pytest.raises(argparse.ArgumentTypeError):
            parse_setting("5:0.382")

    def test_label_names_each_part(self):
        assert setting_label((3, 0.236, 0.10)) == "len3 b0.236 m0.1"


class TestDriveTrade:
    def test_green_first_bar_without_a_stop_is_held_to_the_close(self):
        session = _session("2026-09-02", [(100, 101.2, 99.8, 101), (101, 102, 100.5, 101.5), (101.5, 103, 101, 102)]).to_numpy()

        direction, bps = drive_trade(session, cost_bps=0.0)

        assert direction == 1
        assert bps == pytest.approx((102 / 101 - 1) * 1e4)

    def test_long_stop_fills_at_the_first_close_below_the_first_bar_low(self):
        session = _session("2026-09-02", [(100, 101.2, 99.8, 101), (100.5, 100.6, 99.5, 99.6), (99.6, 103, 99.5, 102)]).to_numpy()

        _, bps = drive_trade(session, cost_bps=0.0)

        assert bps == pytest.approx((99.6 / 101 - 1) * 1e4)

    def test_red_first_bar_is_a_short(self):
        session = _session("2026-09-02", [(101, 101.2, 99.8, 100), (100, 100.5, 98.5, 99), (99, 99.5, 97.5, 98)]).to_numpy()

        direction, bps = drive_trade(session, cost_bps=2.0)

        assert direction == -1
        assert bps == pytest.approx((1 - 98 / 100) * 1e4 - 2.0)

    def test_flat_first_bar_is_not_traded(self):
        session = _session("2026-09-02", [(100, 101, 99, 100), (100, 102, 99, 101)]).to_numpy()

        direction, bps = drive_trade(session)

        assert direction == 0
        assert np.isnan(bps)


class TestDailyWaveTrend:
    def test_trend_is_zero_before_the_first_wave_completes(self):
        trend, waves = daily_wave_trend(_daily(UP_THEN_DOWN[:11]), SETTING)

        assert waves.empty
        assert (trend == 0).all()

    def test_retrace_past_the_bounce_confirms_the_up_wave_and_turns_the_trend_down(self):
        trend, waves = daily_wave_trend(_daily(UP_THEN_DOWN), SETTING)

        assert waves.iloc[0].direction == 1
        assert waves.iloc[0].high == 150
        assert trend.iloc[11:].tolist() == [-1, -1, -1]

    def test_close_back_above_the_wave_high_turns_the_trend_up(self):
        trend, _ = daily_wave_trend(_daily(UP_THEN_DOWN + [151]), SETTING)

        assert trend.iloc[-1] == 1


class TestSessionFrame:
    def _bars(self, closes):
        days = pd.bdate_range("2026-01-05", periods=len(closes))
        return pd.concat([_flat_day_bars(d.date(), c) for d, c in zip(days, closes)])

    def test_trend_used_on_a_session_is_the_one_known_at_the_previous_close(self):
        frame = session_frame(self._bars(UP_THEN_DOWN), [SETTING], "2026-01-01")
        trend, _ = daily_wave_trend(_daily(UP_THEN_DOWN), SETTING)

        assert frame[f"trend {setting_label(SETTING)}"].iloc[12] == trend.iloc[11]

    def test_overnight_return_runs_from_the_previous_close_to_the_open(self):
        frame = session_frame(self._bars([100, 110]), [SETTING], "2026-01-01")

        assert frame.overnight.iloc[1] == pytest.approx(0.10)

    def test_sessions_not_starting_at_0930_are_dropped(self):
        bars = pd.concat([_flat_day_bars("2026-01-05", 100), _session("2026-01-06", [(100, 100, 100, 100)] * 3, first="10:00")])

        frame = session_frame(bars, [SETTING], "2026-01-01")

        assert len(frame) == 1


class TestBooks:
    def test_with_wave_book_skips_drives_against_the_trend(self):
        label = f"trend {setting_label(SETTING)}"
        frame = pd.DataFrame({"drive_dir": [1, -1, 1], "drive_bps": [100.0, 50.0, -30.0], label: [1, 1, -1],
                              "r10": [1, 1, 1], "open_close": [0.0, 0.0, 0.0], "overnight": [0.0, 0.0, 0.0]},
                             index=pd.bdate_range("2026-01-05", periods=3))

        with_wave = books(frame, [SETTING])[f"Drive only with the daily wave ({setting_label(SETTING)})"]

        assert with_wave.tolist() == [0.01, 0.0, 0.0]


class TestFetchBars:
    def test_cached_bars_are_read_without_calling_alpaca(self, mocker, tmp_path):
        cached = _flat_day_bars("2026-01-05", 100)
        cached.to_pickle(tmp_path / "FTNT_2026-01-01_2026-01-31.pkl")
        client = mocker.patch(f"{MODULE}.StockHistoricalDataClient")

        bars = fetch_bars("FTNT", pd.Timestamp("2026-01-01").date(), pd.Timestamp("2026-01-31").date(), str(tmp_path))

        client.assert_not_called()
        pd.testing.assert_frame_equal(bars, cached)


class TestMain:
    def test_writes_every_tickers_sessions_and_prints_a_summary(self, mocker, tmp_path, capsys):
        days = pd.bdate_range("2026-01-05", periods=len(UP_THEN_DOWN))
        bars = pd.concat([_flat_day_bars(d.date(), c) for d, c in zip(days, UP_THEN_DOWN)])
        mocker.patch(f"{MODULE}.fetch_bars", return_value=bars)
        out = tmp_path / "sessions.csv"

        main(["FTNT", "MU", "--start", "2026-01-01", "--end", "2026-01-31", "--wave-settings", "3:0.236:0.10",
              "--csv-out", str(out)])

        written = pd.read_csv(out)
        assert sorted(written.ticker.unique()) == ["FTNT", "MU"]
        assert "Summary" in capsys.readouterr().out
