from argparse import Namespace
from datetime import date

import pandas as pd
import pytest
from alpaca.data.enums import DataFeed

from alpha_tech_tracker.op_momentum_strategy.analysis_scripts import ticker_stats_report
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.ticker_stats_report import (
    aggregate_option_volume,
    clamp_end_for_sip,
    classify_daily_trend,
    collect_results,
    compute_opening_volume_stats,
    compute_option_volume_stats,
    compute_or_direction_stats,
    compute_session_snapshot,
    compute_week_pin_price,
    fetch_option_volume_stats,
    gate_state,
    latest_sip_date,
    pending_close_note,
    resolve_followthrough_threshold,
    session_split_factors,
    with_next_session,
)

MARKET_TZ = "America/New_York"


def _et(stamp: str):
    return pd.Timestamp(stamp, tz=MARKET_TZ)


class TestLatestSipDate:
    def test_returns_today_once_extended_hours_have_ended(self):
        assert latest_sip_date(_et("2026-08-21 20:00")) == date(2026, 8, 21)

    def test_returns_today_late_in_the_evening(self):
        assert latest_sip_date(_et("2026-08-21 23:30")) == date(2026, 8, 21)

    def test_returns_yesterday_during_the_session(self):
        assert latest_sip_date(_et("2026-08-21 14:15")) == date(2026, 8, 20)

    def test_returns_yesterday_just_before_extended_hours_end(self):
        assert latest_sip_date(_et("2026-08-21 19:59")) == date(2026, 8, 20)

    def test_returns_yesterday_before_the_open(self):
        assert latest_sip_date(_et("2026-08-21 06:30")) == date(2026, 8, 20)


class TestClampEndForSip:
    def test_leaves_iex_requests_untouched(self):
        assert clamp_end_for_sip(
            date(2026, 8, 21), DataFeed.IEX, _et("2026-08-21 10:00")
        ) == date(2026, 8, 21)

    def test_allows_today_after_extended_hours(self):
        assert clamp_end_for_sip(
            date(2026, 8, 21), DataFeed.SIP, _et("2026-08-21 20:05")
        ) == date(2026, 8, 21)

    def test_pulls_today_back_during_the_session(self):
        assert clamp_end_for_sip(
            date(2026, 8, 21), DataFeed.SIP, _et("2026-08-21 11:00")
        ) == date(2026, 8, 20)

    def test_clamps_a_future_end_date_to_the_latest_available(self):
        assert clamp_end_for_sip(
            date(2026, 12, 31), DataFeed.SIP, _et("2026-08-21 21:00")
        ) == date(2026, 8, 21)

    def test_leaves_a_past_end_date_untouched(self):
        assert clamp_end_for_sip(
            date(2026, 7, 1), DataFeed.SIP, _et("2026-08-21 11:00")
        ) == date(2026, 7, 1)

    def test_uses_the_current_time_when_none_is_given(self, mocker):
        mocker.patch(
            "alpha_tech_tracker.op_momentum_strategy.analysis_scripts."
            "ticker_stats_report.pd.Timestamp.now",
            return_value=_et("2026-08-21 20:30"),
        )

        assert clamp_end_for_sip(date(2026, 8, 25), DataFeed.SIP) == date(2026, 8, 21)


class TestResolveFollowthroughThreshold:
    def test_scales_to_the_adr_when_a_factor_is_given(self):
        threshold, basis = resolve_followthrough_threshold(
            {"avg_range_pct": 8.0}, 0.8, 0.25
        )

        assert (threshold, basis) == (2.0, "0.25xADR")

    def test_falls_back_to_the_flat_bar_without_a_factor(self):
        assert resolve_followthrough_threshold({"avg_range_pct": 8.0}, 0.8, 0) == (
            0.8,
            "flat",
        )

    def test_falls_back_to_the_flat_bar_without_daily_history(self):
        assert resolve_followthrough_threshold(None, 0.8, 0.25) == (0.8, "flat")

    def test_falls_back_when_the_adr_is_zero(self):
        assert resolve_followthrough_threshold({"avg_range_pct": 0.0}, 0.8, 0.25) == (
            0.8,
            "flat",
        )


@pytest.mark.parametrize(
    "stamp,expected",
    [
        ("2026-08-22 21:00", date(2026, 8, 22)),
        ("2026-08-23 12:00", date(2026, 8, 22)),
    ],
)
class TestWeekendBehaviour:
    def test_weekend_dates_resolve_without_special_casing(self, stamp, expected):
        assert latest_sip_date(_et(stamp)) == expected


def _daily(closes):
    return pd.DataFrame(
        {"Close": closes},
        index=pd.date_range("2024-01-01", periods=len(closes), freq="B"),
    )


def _label(closes):
    states = classify_daily_trend(_daily(closes))
    return states[max(states)]["label"]


class TestClassifyDailyTrend:
    def test_steady_advance_is_strong_up(self):
        assert _label([100 + i * 0.5 for i in range(260)]) == "STRONG_UP"

    def test_steady_decline_is_strong_down(self):
        assert _label([300 - i * 0.5 for i in range(260)]) == "STRONG_DOWN"

    def test_advance_then_drop_below_ma50_is_up_pullback(self):
        rising = [100 + i * 0.5 for i in range(260)]
        dip = rising[-1] * 0.80
        assert _label(rising + [dip, dip]) == "UP_PULLBACK"

    def test_decline_then_pop_above_ma50_is_down_bounce(self):
        falling = [300 - i * 0.5 for i in range(260)]
        pop = falling[-1] * 1.30
        assert _label(falling + [pop, pop]) == "DOWN_BOUNCE"

    def test_old_advance_now_flat_above_ma200_is_uptrend(self):
        assert _label([100 + i * 0.5 for i in range(150)] + [175.0] * 110) == "UPTREND"

    def test_old_decline_now_flat_below_ma200_is_downtrend(self):
        assert _label([300 - i * 0.5 for i in range(150)] + [225.0] * 110) == "DOWNTREND"

    def test_conflicting_slopes_are_mixed(self):
        declining = [300 - i * 0.5 for i in range(220)]
        rally = [declining[-1] + i * 1.0 for i in range(1, 21)]
        assert _label(declining + rally) == "MIXED"

    def test_returns_empty_without_enough_history(self):
        assert classify_daily_trend(_daily([100.0] * 50)) == {}

    def test_returns_empty_for_an_empty_frame(self):
        assert classify_daily_trend(pd.DataFrame()) == {}

    def test_reports_distance_from_both_moving_averages(self):
        states = classify_daily_trend(_daily([100 + i * 0.5 for i in range(260)]))
        row = states[max(states)]

        assert row["vs_ma50_pct"] > 0
        assert row["vs_ma200_pct"] > row["vs_ma50_pct"]

    def test_flat_band_widens_with_a_larger_threshold(self):
        gentle = [100 + i * 0.02 for i in range(260)]
        assert classify_daily_trend(_daily(gentle), flat_pct=0.01)[
            max(classify_daily_trend(_daily(gentle), flat_pct=0.01))
        ]["slopes"][20] == "up"
        assert classify_daily_trend(_daily(gentle), flat_pct=5.0)[
            max(classify_daily_trend(_daily(gentle), flat_pct=5.0))
        ]["slopes"][20] == "flat"


class TestComputeWeekPinPrice:
    @pytest.fixture
    def daily(self):
        index = pd.bdate_range("2026-07-01", "2026-09-25").date
        return pd.DataFrame({"Close": range(1, len(index) + 1)}, index=index, dtype=float)

    def test_weekday_pins_on_prior_friday(self, daily):
        _, pin_asof = compute_week_pin_price(daily, date(2026, 9, 23))

        assert pin_asof == date(2026, 9, 18)

    def test_sunday_pins_on_friday_just_closed(self, daily):
        _, pin_asof = compute_week_pin_price(daily, date(2026, 9, 27))

        assert pin_asof == date(2026, 9, 25)

    def test_saturday_pins_on_friday_just_closed(self, daily):
        _, pin_asof = compute_week_pin_price(daily, date(2026, 9, 26))

        assert pin_asof == date(2026, 9, 25)

    def test_pin_is_ma_of_last_n_closes(self, daily):
        pin_price, _ = compute_week_pin_price(daily, date(2026, 9, 27), ma_period=3)

        last_three = daily["Close"].iloc[-3:]
        assert pin_price == pytest.approx(last_three.mean())


def _occ(root, strike, expiry="261016", side="C"):
    return f"{root}{expiry}{side}{int(strike * 1000):08d}"


def _contract(symbol, expiry, strike, option_type="call"):
    return {"symbol": symbol, "expiration_date": expiry, "strike_price": strike, "option_type": option_type}


class TestAggregateOptionVolume:
    @pytest.fixture
    def chain(self):
        strikes = [float(k) for k in range(90, 111)]
        return [_contract(f"C{int(k)}", "2026-10-16", k) for k in strikes] + \
            [_contract(f"P{int(k)}", "2026-10-16", k, "put") for k in strikes]

    def test_sums_calls_and_puts_separately(self, chain):
        volumes = {"C100": {date(2026, 10, 9): 30}, "P100": {date(2026, 10, 9): 10}}

        result = aggregate_option_volume(chain, volumes, {date(2026, 10, 9): 100.0}, strikes_around=2)

        assert result[date(2026, 10, 9)] == {"call": 30, "put": 10}

    def test_excludes_strikes_outside_the_band(self, chain):
        volumes = {"C103": {date(2026, 10, 9): 50}}

        result = aggregate_option_volume(chain, volumes, {date(2026, 10, 9): 100.0}, strikes_around=2)

        assert result.get(date(2026, 10, 9), {"call": 0})["call"] == 0

    def test_band_follows_each_sessions_own_close(self, chain):
        volumes = {"C105": {date(2026, 10, 8): 40, date(2026, 10, 9): 40}}
        closes = {date(2026, 10, 8): 100.0, date(2026, 10, 9): 105.0}

        result = aggregate_option_volume(chain, volumes, closes, strikes_around=2)

        assert result.get(date(2026, 10, 8), {"call": 0})["call"] == 0
        assert result[date(2026, 10, 9)]["call"] == 40

    def test_counts_same_day_expiry(self, chain):
        volumes = {"C100": {date(2026, 10, 16): 25}}

        result = aggregate_option_volume(chain, volumes, {date(2026, 10, 16): 100.0}, strikes_around=2)

        assert result[date(2026, 10, 16)]["call"] == 25

    def test_excludes_contracts_beyond_max_dte(self, chain):
        volumes = {"C100": {date(2026, 9, 1): 25}}

        result = aggregate_option_volume(chain, volumes, {date(2026, 9, 1): 100.0},
                                         max_dte=30, strikes_around=2)

        assert date(2026, 9, 1) not in result


class TestComputeOptionVolumeStats:
    @staticmethod
    def _series(days, call=100, put=100):
        return {d: {"call": call, "put": put} for d in days}

    def test_ratio_against_prior_sessions_average(self):
        per_session = self._series(pd.bdate_range("2026-09-28", "2026-10-08").date)
        per_session[date(2026, 10, 9)] = {"call": 300, "put": 100}

        stats = compute_option_volume_stats(per_session, date(2026, 10, 9), baseline_sessions=5)

        assert stats["call_ratio"] == pytest.approx(3.0)
        assert stats["put_ratio"] == pytest.approx(1.0)
        assert stats["total_ratio"] == pytest.approx(2.0)

    def test_flags_each_side_at_or_above_spike_multiple(self):
        per_session = self._series(pd.bdate_range("2026-09-28", "2026-10-08").date)
        per_session[date(2026, 10, 9)] = {"call": 300, "put": 100}

        stats = compute_option_volume_stats(per_session, date(2026, 10, 9), spike_mult=2.0)

        assert stats["spike_sides"] == ["total", "call"]

    def test_monthly_expiry_day_left_out_of_baseline(self):
        per_session = self._series(pd.bdate_range("2026-09-14", "2026-09-25").date)
        per_session[date(2026, 9, 18)] = {"call": 10_000, "put": 10_000}

        stats = compute_option_volume_stats(per_session, date(2026, 9, 25), baseline_sessions=10)

        assert stats["total_avg"] == pytest.approx(200)

    def test_marks_a_monthly_expiry_session(self):
        per_session = self._series(pd.bdate_range("2026-09-08", "2026-09-18").date)

        stats = compute_option_volume_stats(per_session, date(2026, 9, 18))

        assert stats["monthly_expiry_session"] is True

    def test_returns_none_with_a_single_session(self):
        assert compute_option_volume_stats(self._series([date(2026, 10, 9)]), date(2026, 10, 9)) is None


class TestFetchOptionVolumeStats:
    @pytest.fixture
    def daily(self):
        index = pd.bdate_range("2026-09-28", "2026-10-09")
        return pd.DataFrame({"Close": [100.0] * len(index)}, index=index)

    @pytest.fixture
    def client(self, mocker):
        client = mocker.Mock()
        client.get_option_contracts_in_window.return_value = [
            _contract(_occ("TSLA", k), "2026-10-16", float(k)) for k in range(90, 111)
        ]
        client.get_option_daily_volumes.side_effect = lambda symbols, start, end: {
            symbol: {d: 100 for d in pd.bdate_range(start, end).date} for symbol in symbols
        }
        return client

    def test_fetches_volume_only_for_strikes_inside_the_band(self, client, daily):
        fetch_option_volume_stats(client, "TSLA", daily, date(2026, 10, 9), 5, 45, 2, 2.0)

        symbols = client.get_option_daily_volumes.call_args.args[0]
        assert sorted(symbols) == sorted(_occ("TSLA", k) for k in range(98, 103))

    def test_sums_the_band_for_the_session(self, client, daily):
        stats = fetch_option_volume_stats(client, "TSLA", daily, date(2026, 10, 9), 5, 45, 2, 2.0)

        assert stats["calls"] == 500
        assert stats["total_ratio"] == pytest.approx(1.0)

    def test_returns_error_when_the_client_raises(self, client, daily):
        client.get_option_contracts_in_window.side_effect = RuntimeError("rate limited")

        stats = fetch_option_volume_stats(client, "TSLA", daily, date(2026, 10, 9), 5, 45, 2, 2.0)

        assert stats == {"error": "RuntimeError: rate limited"}

    def test_returns_error_without_daily_bars(self, client):
        stats = fetch_option_volume_stats(
            client, "TSLA", pd.DataFrame(), date(2026, 10, 9), 5, 45, 2, 2.0
        )

        assert stats == {"error": "no daily bars"}

    def test_skips_adjusted_contracts(self, client, daily):
        client.get_option_contracts_in_window.return_value += [
            _contract(_occ("1TSLA", 100), "2026-10-16", 100.0)
        ]

        fetch_option_volume_stats(client, "TSLA", daily, date(2026, 10, 9), 5, 45, 2, 2.0)

        symbols = client.get_option_daily_volumes.call_args.args[0]
        assert _occ("1TSLA", 100) not in symbols

    def test_centres_pre_split_windows_on_the_raw_close(self, client):
        index = pd.bdate_range("2026-09-28", "2026-10-09")
        daily = pd.DataFrame({"Close": [50.0] * (len(index) - 1) + [100.0]}, index=index)
        factors = {d: 2.0 for d in index.date[:-1]}

        stats = fetch_option_volume_stats(
            client, "TSLA", daily, date(2026, 10, 9), 5, 45, 2, 2.0, factors
        )

        assert stats["call_avg"] == pytest.approx(1000)
        assert stats["call_ratio"] == pytest.approx(0.5)


def _five_min_sessions(sessions, close=100.0, volume=100):
    stamps = [
        pd.Timestamp(f"{session} {clock}", tz=MARKET_TZ)
        for session in sessions
        for clock in ("09:30", "09:35", "09:40", "15:55")
    ]
    return pd.DataFrame({"Close": close, "Volume": volume}, index=pd.DatetimeIndex(stamps))


class TestSessionSplitFactors:
    def test_raw_over_adjusted_close_before_a_split(self):
        bars = _five_min_sessions(["2026-11-19"], close=800.0)
        daily = pd.DataFrame({"Close": [100.0]}, index=pd.to_datetime(["2026-11-19"]))

        assert session_split_factors(bars, daily) == {date(2026, 11, 19): pytest.approx(8.0)}

    def test_closing_auction_gap_is_not_a_split(self):
        bars = _five_min_sessions(["2026-11-19"], close=101.0)
        daily = pd.DataFrame({"Close": [100.0]}, index=pd.to_datetime(["2026-11-19"]))

        assert session_split_factors(bars, daily) == {date(2026, 11, 19): 1.0}

    def test_empty_without_daily_bars(self):
        assert session_split_factors(_five_min_sessions(["2026-11-19"]), pd.DataFrame()) == {}


class TestComputeOpeningVolumeStats:
    SESSIONS = ["2026-11-18", "2026-11-19", "2026-11-20"]

    def test_ratio_against_prior_sessions(self):
        stats = compute_opening_volume_stats(_five_min_sessions(self.SESSIONS), 3, 20)

        assert stats["ratio"] == pytest.approx(1.0)

    def test_scales_pre_split_volume_by_the_factor(self):
        factors = {date(2026, 11, 18): 8.0, date(2026, 11, 19): 8.0}

        stats = compute_opening_volume_stats(_five_min_sessions(self.SESSIONS), 3, 20, factors)

        assert stats["baseline_avg"] == pytest.approx(2400)
        assert stats["ratio"] == pytest.approx(0.125)


def _ohlc(closes, last_day="2026-12-23"):
    """Daily bars ending on `last_day`, each with a 2% range around its close."""
    close = pd.Series(closes, index=pd.bdate_range(end=last_day, periods=len(closes)).date)
    return pd.DataFrame(
        {"Open": close, "High": close * 1.01, "Low": close * 0.99, "Close": close, "Volume": 100.0}
    )


class TestWithNextSession:
    def test_adds_the_next_weekday(self):
        extended = with_next_session(_ohlc([1.0, 2.0], "2026-12-22"), _et("2026-12-22 21:00"))

        assert extended.index[-1] == date(2026, 12, 23)

    def test_skips_holidays_and_weekends(self):
        extended = with_next_session(_ohlc([1.0, 2.0], "2026-12-24"), _et("2026-12-27 21:00"))

        assert extended.index[-1] == date(2026, 12, 28)

    def test_keeps_a_timestamp_index(self):
        extended = with_next_session(_daily([1.0, 2.0]), _et("2026-12-22 21:00"))

        assert extended.index[-1] == pd.Timestamp("2024-01-03")

    def test_leaves_todays_open_session_as_the_newest(self):
        daily = _ohlc([1.0, 2.0], "2026-12-22")

        assert with_next_session(daily, _et("2026-12-22 10:00")).equals(daily)

    def test_adds_the_next_session_after_an_early_close(self):
        extended = with_next_session(_ohlc([1.0, 2.0], "2026-12-24"), _et("2026-12-24 13:30"))

        assert extended.index[-1] == date(2026, 12, 28)

    def test_does_not_change_the_input(self):
        daily = _ohlc([1.0, 2.0])

        with_next_session(daily, _et("2026-12-27 21:00"))

        assert len(daily) == 2

    def test_empty_frame_stays_empty(self):
        assert with_next_session(pd.DataFrame()).empty

    def test_gate_uses_the_last_completed_close(self):
        daily = _ohlc([100.0] * 29 + [120.0])

        gate = gate_state(with_next_session(daily, _et("2026-12-27 21:00")), True)

        assert gate["ma20_distance_pct"] == pytest.approx((120 / 101 - 1) * 100)
        assert gate["long_blocked"]


class TestPendingCloseNote:
    def test_warns_between_the_close_and_the_data(self):
        assert "2026-12-28" in pending_close_note(date(2026, 12, 28), _et("2026-12-28 17:00"))

    def test_warns_after_an_early_close(self):
        assert pending_close_note(date(2026, 12, 24), _et("2026-12-24 13:30"))

    @pytest.mark.parametrize("entering, now", [
        (date(2026, 12, 28), "2026-12-28 08:00"),
        (date(2026, 12, 29), "2026-12-28 20:30"),
        (date(2026, 12, 1), "2026-12-28 17:00"),
        (None, "2026-12-28 17:00"),
    ])
    def test_silent_otherwise(self, entering, now):
        assert pending_close_note(entering, _et(now)) == ""


class TestCollectResultsEntryState:
    """The last close (a one-day jump) must reach the regime, gate and trend."""

    @pytest.fixture
    def collected(self, mocker):
        def run(closes):
            daily = _ohlc(closes)
            mocker.patch.object(ticker_stats_report, "AlpacaAPIClient")
            mocker.patch.object(ticker_stats_report, "fetch_bars", return_value={})
            mocker.patch.object(
                ticker_stats_report, "fetch_daily_bars",
                side_effect=lambda tickers, *args, **kwargs: {t: daily for t in tickers},
            )
            mocker.patch.object(
                ticker_stats_report, "reference_price", return_value=(closes[-1], "daily-close")
            )
            return collect_results(Namespace(
                tickers=["AAA"], weeks=[1], or_bars=3, bands=[12], followthrough_adr_factor=0.25,
                followthrough_pct=0.8, expiry="2027-01-15", end="2026-12-23", feed="sip",
                trend_slope_lookback=10, trend_flat_pct=0.5, trend_cross_lookback=10,
                trend_thrust_vol=1.5, skip_options=True, skip_option_volume=True,
                regime_symbol="QQQ",
            ))
        return run

    def test_last_close_above_ma20_allows_longs(self, collected):
        _, context = collected([100.0] * 259 + [120.0])

        assert context["benchmark_allows_longs"] is True

    def test_last_close_below_ma20_blocks_longs(self, collected):
        _, context = collected([100.0] * 258 + [101.0, 80.0])

        assert context["benchmark_allows_longs"] is False

    def test_last_close_past_the_cap_blocks_the_ticker(self, collected):
        results, _ = collected([100.0] * 259 + [120.0])

        assert results["AAA"]["gate"]["long_blocked"]

    def test_trend_reads_the_last_close(self, collected):
        results, _ = collected([100.0] * 259 + [120.0])
        trend = results["AAA"]["trend"]

        assert trend[max(trend)]["vs_ma50_pct"] == pytest.approx((120 / 100.4 - 1) * 100)


def _session_bars(day, prices):
    """Five-minute bars from {clock: close}; high and low equal the close."""
    index = pd.DatetimeIndex([pd.Timestamp(f"{day} {clock}", tz=MARKET_TZ) for clock in prices])
    close = list(prices.values())
    opens = [100.0] * len(close)
    return pd.DataFrame(
        {"Open": opens, "High": close, "Low": close, "Close": close, "Volume": 100}, index=index
    )


# The opening window closes at 102, above its midpoint of 101: a bull session.
BULL_OPEN = {"09:30": 100.0, "09:35": 101.0, "09:40": 102.0}


class TestEarlyCloseSessions:
    HALF_DAY = {**BULL_OPEN, "12:45": 103.02, "12:55": 104.04, "13:00": 90.0, "15:45": 80.0,
                "15:55": 150.0}

    def test_scores_ten_minutes_before_the_early_close(self):
        stats = compute_or_direction_stats(_session_bars("2026-12-24", self.HALF_DAY), 3, 5, 0.5)

        assert stats["bull"]["avg_eod_pct"] == pytest.approx(1.0)

    def test_max_gain_ignores_after_hours_bars(self):
        stats = compute_or_direction_stats(_session_bars("2026-12-24", self.HALF_DAY), 3, 5, 0.5)

        assert stats["bull"]["best_max_gain_pct"] == pytest.approx(2.0)

    def test_full_session_still_scores_at_1550(self):
        prices = {**BULL_OPEN, "12:45": 90.0, "15:45": 103.02, "15:50": 95.0, "15:55": 95.0}

        stats = compute_or_direction_stats(_session_bars("2026-12-23", prices), 3, 5, 0.5)

        assert stats["bull"]["avg_eod_pct"] == pytest.approx(1.0)

    def test_snapshot_ends_at_the_early_close(self):
        snapshot = compute_session_snapshot(
            _session_bars("2026-12-24", self.HALF_DAY), 3, date(2026, 12, 24), []
        )

        assert snapshot["eod_pct"] == pytest.approx(2.0)
        assert snapshot["drawdown_pct"] == pytest.approx(1.0)

    def test_split_factor_uses_the_early_close(self):
        bars = _session_bars("2026-12-24", self.HALF_DAY)
        daily = pd.DataFrame({"Close": [104.04]}, index=[date(2026, 12, 24)])

        assert session_split_factors(bars, daily) == {date(2026, 12, 24): 1.0}
