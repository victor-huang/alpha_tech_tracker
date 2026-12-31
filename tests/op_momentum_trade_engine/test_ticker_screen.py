from datetime import date, datetime, timedelta

import pandas as pd
import pytest

from alpaca.data.enums import Adjustment

from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.ticker_screen import (
    NEW_YORK,
    core_results,
    daily_stats,
    delisted_stocks,
    fetch_daily,
    is_fund,
    monitor_config,
    parse_args,
    rank,
    resolve_rank_shorts,
    screen,
    stock_universe,
)
from alpha_tech_tracker.op_momentum_strategy.wave_setup_monitor import load_config

DAY = date(2026, 10, 1)
MODULE = "alpha_tech_tracker.op_momentum_strategy.analysis_scripts.ticker_screen"


def _daily(close, high, low, volume, sessions=130):
    index = [DAY + timedelta(days=i) for i in range(sessions)]
    return pd.DataFrame({"Close": close, "High": high, "Low": low, "Volume": volume}, index=index)


def _stats(rows):
    return pd.DataFrame(rows, columns=["ticker", "close", "dollar_vol", "range_pct"]).set_index("ticker")


class TestStockUniverse:
    def test_keeps_tradable_nyse_and_nasdaq_stocks(self):
        assets = [{"symbol": "AMD", "exchange": "NASDAQ", "tradable": True, "name": "Advanced Micro Devices"},
                  {"symbol": "XOM", "exchange": "NYSE", "tradable": True, "name": "Exxon Mobil"},
                  {"symbol": "OTCX", "exchange": "OTC", "tradable": True, "name": "Some OTC"},
                  {"symbol": "HALT", "exchange": "NYSE", "tradable": False, "name": "Halted"},
                  {"symbol": "BRK.B", "exchange": "NYSE", "tradable": True, "name": "Berkshire"}]

        assert stock_universe(assets) == ["AMD", "XOM"]

    def test_drops_funds(self):
        assets = [{"symbol": "TQQQ", "exchange": "NASDAQ", "tradable": True, "name": "ProShares UltraPro QQQ"},
                  {"symbol": "IBIT", "exchange": "NASDAQ", "tradable": True, "name": "iShares Bitcoin Trust ETF"}]

        assert stock_universe(assets) == []

    @pytest.mark.parametrize("name,expected", [("SPDR S&P 500 ETF Trust", True), ("Direxion Daily Semis 3X", True),
                                               ("NVIDIA Corporation", False), (None, False)])
    def test_is_fund(self, name, expected):
        assert is_fund(name) is expected


class TestDailyStats:
    def test_dollar_volume_and_range(self):
        stats = daily_stats({"AMD": _daily(100.0, 104.0, 99.0, 2_000_000)})

        assert stats.loc["AMD"].to_dict() == pytest.approx({"close": 100.0, "dollar_vol": 200_000_000.0, "range_pct": 5.0})

    def test_skips_short_history(self):
        assert daily_stats({"NEW": _daily(100.0, 104.0, 99.0, 1, sessions=20)}).empty


class TestScreen:
    def test_top_by_volume_then_range(self):
        stats = _stats([("A", 50.0, 3e9, 5.0), ("B", 50.0, 2e9, 3.0), ("C", 50.0, 1e9, 6.0)])

        assert screen(stats, top_volume=2, min_range=4.0, min_price=10.0).index.tolist() == ["A"]

    def test_price_floor_applies_before_the_volume_rank(self):
        stats = _stats([("PENNY", 5.0, 9e9, 9.0), ("A", 50.0, 1e9, 5.0)])

        assert screen(stats, top_volume=1, min_range=4.0, min_price=10.0).index.tolist() == ["A"]


class TestCoreResults:
    def test_overnight_counts_only_on_allowed_nights(self):
        legs = pd.DataFrame([("AMD", DAY, "drive long", 1.0), ("AMD", DAY, "overnight long", 2.0),
                             ("AMD", DAY + timedelta(days=1), "overnight long", -3.0)],
                            columns=["ticker", "day", "leg", "pct"])

        row = core_results(legs, {DAY: True, DAY + timedelta(days=1): False}).loc["AMD"]

        assert (row.drive_sum, row.night_sum, row.core_sum, row.core_per_trade) == (1.0, 2.0, 3.0, 1.5)

    def _legs_with_shorts(self):
        return pd.DataFrame([("AMD", DAY, "drive long", 1.0), ("AMD", DAY, "drive short + re-entry", 4.0),
                             ("AMD", DAY + timedelta(days=1), "drive short + re-entry", -1.0)],
                            columns=["ticker", "day", "leg", "pct"])

    def test_drive_short_every_day_and_on_gated_days(self):
        row = core_results(self._legs_with_shorts(), {}, short_days={DAY}).loc["AMD"]

        assert (row.short_trades, row.short_sum, row.gated_short_trades, row.gated_short_sum) == (2, 3.0, 1, 4.0)

    def test_score_is_the_core_sum_unless_shorts_are_ranked(self):
        scores = {mode: core_results(self._legs_with_shorts(), {}, {DAY}, mode).loc["AMD"]
                  for mode in ("none", "gated", "all")}

        assert {m: (r.score, r.score_trades) for m, r in scores.items()} == {"none": (1.0, 1), "gated": (5.0, 2),
                                                                             "all": (4.0, 3)}


class TestResolveRankShorts:
    def test_switched_ranks_with_shorts_below_the_200_day_ma(self):
        assert resolve_rank_shorts("switched", [100.0] * 199 + [90.0]) == "all"

    def test_switched_is_long_only_above_the_200_day_ma(self):
        assert resolve_rank_shorts("switched", [100.0] * 199 + [110.0]) == "none"

    def test_other_modes_unchanged(self):
        assert resolve_rank_shorts("gated", []) == "gated"


class TestRank:
    def test_best_first_and_thin_history_last(self):
        passers = _stats([("A", 50.0, 3e9, 5.0), ("B", 50.0, 2e9, 5.0), ("NEW", 50.0, 1e9, 5.0)])
        results = pd.DataFrame({"score_trades": [70, 70, 5], "score": [1.0, 9.0, 50.0]}, index=["A", "B", "NEW"])

        assert rank(passers, results).index.tolist() == ["B", "A", "NEW"]


class TestMonitorConfig:
    def test_loads_in_the_monitor(self, tmp_path):
        picks = pd.DataFrame({"drive_sum": [12.345], "night_sum": [-1.0]}, index=["SNDK"])
        path = tmp_path / "config.json"
        path.write_text(pd.io.json.dumps(monitor_config(picks, DAY, DAY - timedelta(days=90))))

        assert [spec.name for spec in load_config(path)["SNDK"]] == ["drive long", "overnight always"]


class TestParseArgs:
    def test_defaults(self):
        args = parse_args([])

        assert (args.top_volume, args.min_range, args.min_price, args.lookback, args.picks,
                args.rank_shorts) == (150, 4.0, 10.0, 63, 5, "none")


def _bars(closes_by_ticker):
    if not closes_by_ticker:
        return pd.DataFrame()
    rows = [(t, pd.Timestamp("2026-10-01") + pd.Timedelta(days=i)) for t, closes in closes_by_ticker.items()
            for i in range(len(closes))]
    index = pd.MultiIndex.from_tuples(rows, names=["symbol", "timestamp"])
    closes = [c for values in closes_by_ticker.values() for c in values]
    return pd.DataFrame({"open": closes, "close": closes, "high": closes, "low": closes, "volume": 1.0,
                         "trade_count": 1.0, "vwap": closes}, index=index)


class TestFetchDaily:
    END = DAY + timedelta(days=1)

    @pytest.fixture
    def client(self, mocker, tmp_path):
        mocker.patch(f"{MODULE}.MARKET_DAILY_CACHE_DIR", tmp_path)
        client = mocker.patch(f"{MODULE}.StockHistoricalDataClient").return_value
        client.get_stock_bars.side_effect = lambda request: mocker.Mock(df=_bars(
            {t: [1.0, 2.0] for t in request.symbol_or_symbols if t != "GONE"}))
        return client

    def requested(self, client):
        return [call.args[0].symbol_or_symbols for call in client.get_stock_bars.call_args_list]

    def test_splits_each_batch_by_symbol(self, mocker, tmp_path):
        mocker.patch(f"{MODULE}.MARKET_DAILY_CACHE_DIR", tmp_path)
        frame = _bars({"AMD": [1.0, 2.0], "MU": [3.0]})
        client = mocker.patch(f"{MODULE}.StockHistoricalDataClient").return_value
        client.get_stock_bars.return_value = mocker.Mock(df=frame)

        daily = fetch_daily(["AMD", "MU"], DAY, self.END)

        assert (daily["AMD"]["Close"].tolist(), daily["MU"]["Close"].tolist()) == ([1.0, 2.0], [3.0])

    def test_complete_window_is_not_downloaded_twice(self, client):
        fetch_daily(["AMD", "MU"], DAY, self.END)
        fetch_daily(["AMD", "MU"], DAY, self.END)

        assert client.get_stock_bars.call_count == 1

    def test_cached_frames_match_the_downloaded_ones(self, client):
        first = fetch_daily(["AMD", "MU"], DAY, self.END)
        second = fetch_daily(["AMD", "MU"], DAY, self.END)

        for ticker in ("AMD", "MU"):
            pd.testing.assert_frame_equal(first[ticker], second[ticker])
        assert list(second["AMD"].columns) == ["Open", "High", "Low", "Close", "Volume"]

    def test_downloaded_frames_are_capitalized_bars(self, client):
        daily = fetch_daily(["AMD"], DAY, self.END)

        assert list(daily["AMD"].index) == [pd.Timestamp("2026-10-01"), pd.Timestamp("2026-10-02")]

    def test_extra_tickers_download_only_the_missing_ones(self, client):
        fetch_daily(["AMD"], DAY, self.END)
        fetch_daily(["AMD", "MU"], DAY, self.END)

        assert self.requested(client) == [["AMD"], ["MU"]]

    def test_returns_only_the_requested_tickers(self, client):
        fetch_daily(["AMD", "MU"], DAY, self.END)

        assert set(fetch_daily(["AMD"], DAY, self.END)) == {"AMD"}

    def test_tickers_without_bars_are_not_requested_again(self, client):
        first = fetch_daily(["AMD", "GONE"], DAY, self.END)
        second = fetch_daily(["AMD", "GONE"], DAY, self.END)

        assert (set(first), set(second), client.get_stock_bars.call_count) == ({"AMD"}, {"AMD"}, 1)

    def test_adjustments_are_cached_separately(self, client):
        fetch_daily(["AMD"], DAY, self.END)
        fetch_daily(["AMD"], DAY, self.END, Adjustment.RAW)

        assert client.get_stock_bars.call_count == 2

    def test_window_ending_today_is_not_cached(self, client, tmp_path):
        today = datetime.now(NEW_YORK).date()
        fetch_daily(["AMD"], DAY, today)
        fetch_daily(["AMD"], DAY, today)

        assert (client.get_stock_bars.call_count, list(tmp_path.iterdir())) == (2, [])

    def test_unreadable_cache_file_is_a_miss(self, client, tmp_path):
        (tmp_path / "daily_split_2026-10-01_2026-10-02.pkl.gz").write_bytes(b"partial")

        daily = fetch_daily(["AMD"], DAY, self.END)

        assert set(daily) == {"AMD"}

    def test_no_temporary_file_is_left_behind(self, client, tmp_path):
        fetch_daily(["AMD"], DAY, self.END)

        assert [p.suffix for p in tmp_path.iterdir()] == [".gz"]


class TestDelistedStocks:
    def test_former_nyse_and_nasdaq_stocks_not_listed_today(self):
        assets = [{"symbol": "BBBY", "exchange": "NASDAQ", "name": "Bed Bath & Beyond"},
                  {"symbol": "AMD", "exchange": "NASDAQ", "name": "Advanced Micro Devices"},
                  {"symbol": "XOTC", "exchange": "OTC", "name": "Some OTC"},
                  {"symbol": "OLDETF", "exchange": "NYSE", "name": "Old Fund ETF"}]

        assert delisted_stocks(assets, ["AMD"]) == ["BBBY"]
