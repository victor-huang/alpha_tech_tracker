import csv
from datetime import datetime

import pytest

from alpha_tech_tracker.op_momentum_strategy.analysis_scripts import overnight_fill_test as c0
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import ET

MODULE = "alpha_tech_tracker.op_momentum_strategy.analysis_scripts.overnight_fill_test"


def _quote(bid, ask, last=None):
    return {"QuoteResponse": {"QuoteData": [{"All": {"bid": bid, "ask": ask, "last": last}}]}}


def _row(ticker, action, filled_qty):
    return {"ticker": ticker, "action": action, "filled_qty": str(filled_qty)}


@pytest.fixture
def fills_csv(tmp_path):
    return tmp_path / "fills.csv"


class TestTrade:
    def test_buy_uses_limit_orders_without_a_market_order(self, mocker, fills_csv):
        client = mocker.MagicMock()
        client.get_stock_quote.return_value = _quote(99.0, 101.0)
        place = mocker.patch(f"{MODULE}.place_stock_order", return_value={"total_filled_qty": 1})

        c0.trade(client, "ORCL", 1, "BUY_OPEN", fills_csv)

        place.assert_called_once_with(client, "ORCL", 1, "BUY_OPEN", signal_price=100.0, limit_attempts=2,
                                      market_fallback=False)

    def test_signal_price_is_the_sip_last_trade(self, mocker, fills_csv):
        client = mocker.MagicMock()
        client.get_stock_quote.return_value = _quote(96.96, 100.10, last=97.02)
        place = mocker.patch(f"{MODULE}.place_stock_order", return_value={"total_filled_qty": 1})

        c0.trade(client, "ORCL", 1, "BUY_OPEN", fills_csv)

        assert place.call_args.kwargs["signal_price"] == 97.02

    def test_sell_ends_with_a_market_order(self, mocker, fills_csv):
        client = mocker.MagicMock()
        client.get_stock_quote.return_value = _quote(99.0, 101.0)
        place = mocker.patch(f"{MODULE}.place_stock_order", return_value={"total_filled_qty": 1})

        c0.trade(client, "ORCL", 1, "SELL_CLOSE", fills_csv)

        assert place.call_args.kwargs["market_fallback"] is True

    def test_writes_the_fill(self, mocker, fills_csv):
        client = mocker.MagicMock()
        client.get_stock_quote.return_value = _quote(99.0, 101.0)
        mocker.patch(f"{MODULE}.place_stock_order",
                     return_value={"total_filled_qty": 1, "avg_fill_price": 100.5, "order_id": "o1"})

        c0.trade(client, "ORCL", 1, "BUY_OPEN", fills_csv)

        with fills_csv.open() as handle:
            row = next(csv.DictReader(handle))
        assert (row["ticker"], row["filled_qty"], row["avg_fill_price"], row["mid"]) == ("ORCL", "1", "100.5",
                                                                                         "100.0")

    def test_order_error_writes_nothing_filled(self, mocker, fills_csv):
        client = mocker.MagicMock()
        client.get_stock_quote.return_value = _quote(99.0, 101.0)
        mocker.patch(f"{MODULE}.place_stock_order", side_effect=RuntimeError("rejected"))

        row = c0.trade(client, "ORCL", 1, "BUY_OPEN", fills_csv)

        assert row["filled_qty"] == 0


class TestBoughtShares:
    def test_bought_minus_sold(self):
        rows = [_row("ORCL", "BUY_OPEN", 2), _row("AMD", "BUY_OPEN", 1), _row("ORCL", "SELL_CLOSE", 1)]

        assert c0.bought_shares(rows) == {"ORCL": 1, "AMD": 1}

    def test_sold_out_ticker_dropped(self):
        rows = [_row("AMD", "BUY_OPEN", 1), _row("AMD", "SELL_CLOSE", 1)]

        assert c0.bought_shares(rows) == {}


class TestRunBuy:
    def test_skips_a_ticker_the_account_holds(self, mocker):
        client = mocker.MagicMock()
        client.get_open_positions.return_value = {"ORCL": {"qty": 3.0}}
        trade = mocker.patch(f"{MODULE}.trade")

        c0.run_buy(client, ["ORCL", "AMD"], 1, c0.FILLS_CSV)

        trade.assert_called_once_with(client, "AMD", 1, "BUY_OPEN", c0.FILLS_CSV)


class TestRunSell:
    def test_sells_no_more_than_the_broker_holds(self, mocker):
        client = mocker.MagicMock()
        client.get_open_positions.return_value = {"ORCL": {"qty": 1.0}}
        mocker.patch(f"{MODULE}.read_rows", return_value=[_row("ORCL", "BUY_OPEN", 2)])
        mocker.patch(f"{MODULE}.wait_for_open")
        trade = mocker.patch(f"{MODULE}.trade")

        c0.run_sell(client, c0.FILLS_CSV)

        trade.assert_called_once_with(client, "ORCL", 1, "SELL_CLOSE", c0.FILLS_CSV)

    def test_skips_a_ticker_the_broker_does_not_hold(self, mocker):
        client = mocker.MagicMock()
        client.get_open_positions.return_value = {}
        mocker.patch(f"{MODULE}.read_rows", return_value=[_row("AMD", "BUY_OPEN", 1)])
        mocker.patch(f"{MODULE}.wait_for_open")
        trade = mocker.patch(f"{MODULE}.trade")

        c0.run_sell(client, c0.FILLS_CSV)

        trade.assert_not_called()

    def test_nothing_bought_does_not_wait(self, mocker):
        mocker.patch(f"{MODULE}.read_rows", return_value=[])
        wait = mocker.patch(f"{MODULE}.wait_for_open")

        c0.run_sell(mocker.MagicMock(), c0.FILLS_CSV)

        wait.assert_not_called()


class TestWaitForOpen:
    def test_sleeps_until_0930(self, mocker):
        sleep = mocker.MagicMock()

        c0.wait_for_open(now=lambda: ET.localize(datetime(2026, 12, 11, 9, 29, 15)), sleep=sleep)

        sleep.assert_called_once_with(45.0)

    def test_after_the_open_does_not_sleep(self, mocker):
        sleep = mocker.MagicMock()

        c0.wait_for_open(now=lambda: ET.localize(datetime(2026, 12, 11, 9, 30, 2)), sleep=sleep)

        sleep.assert_not_called()


class TestAccount:
    @pytest.fixture
    def build(self, tmp_path, mocker):
        mocker.patch(f"{MODULE}.OUT_DIR", tmp_path)
        mocker.patch(f"{MODULE}.FILLS_CSV", tmp_path / "fills.csv")
        mocker.patch(f"{MODULE}.LIVE_FILLS_CSV", tmp_path / "fills_live.csv")
        mocker.patch(f"{MODULE}._load_config")
        mocker.patch(f"{MODULE}._build_sip_quote_client")
        mocker.patch(f"{MODULE}.wait_for_open")
        return mocker.patch(f"{MODULE}.build_execution_client")

    def test_paper_is_the_default(self, build):
        c0.main(["sell"])

        assert build.call_args.kwargs["is_paper"] is True

    def test_live_flag_uses_the_live_account(self, build):
        c0.main(["sell", "--live"])

        assert build.call_args.kwargs["is_paper"] is False

    def test_live_sell_ignores_shares_bought_on_paper(self, build, mocker, tmp_path):
        c0._write_row(_row("AMD", "BUY_OPEN", 1), tmp_path / "fills.csv")
        build.return_value.get_open_positions.return_value = {"AMD": {"qty": 5.0}}
        trade = mocker.patch(f"{MODULE}.trade")

        c0.main(["sell", "--live"])

        trade.assert_not_called()

    def test_live_buy_is_recorded_in_the_live_file(self, build, mocker, tmp_path):
        build.return_value.get_open_positions.return_value = {}
        build.return_value.get_stock_quote.return_value = _quote(99.0, 101.0)
        mocker.patch(f"{MODULE}.place_stock_order", return_value={"total_filled_qty": 2})

        c0.main(["buy", "--live", "--tickers", "TSLA", "--shares", "2"])

        assert c0.bought_shares(c0.read_rows(tmp_path / "fills_live.csv")) == {"TSLA": 2}
