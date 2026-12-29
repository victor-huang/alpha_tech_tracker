"""The simulator order test, against the stand-in TradeStation server. Nothing is sent."""
import json

import pytest

import alpha_tech_tracker.op_momentum_strategy.analysis_scripts.tradestation_order_test as order_test
from alpha_tech_tracker.op_momentum_strategy.accounts import Account
from tests.op_momentum_trade_engine.test_wave_tradestation import TradeStationServer, _client, _ts

ACCOUNT = Account("sim", "tradestation", False, "SIM1M", shared=True)


@pytest.fixture
def server(mocker):
    mocker.patch.object(order_test, "_now", return_value=_ts("2026-10-06 11:00"))
    mocker.patch("time.sleep")
    mocker.patch.object(order_test, "POSITIONS_SECONDS", 0)
    return TradeStationServer()


class TestRun:
    def test_every_step_passes(self, server, tmp_path):
        steps = order_test.run(_client(server), ACCOUNT, "KO", "PFE", tmp_path)
        assert len(steps) == 8 and all(steps.values()), steps

    def test_four_orders_of_one_share(self, server, tmp_path):
        order_test.run(_client(server), ACCOUNT, "KO", "PFE", tmp_path)
        filled = [o["Legs"][0] for o in server.orders if o["Status"] == "FLL"]
        assert sorted((leg["Symbol"], leg["BuyOrSell"], leg["ExecQuantity"]) for leg in filled) == [
            ("KO", "Buy", "1"), ("KO", "Sell", "1"), ("PFE", "BuyToCover", "1"), ("PFE", "SellShort", "1")]

    def test_a_refused_short_fails_and_leaves_nothing_open(self, server, tmp_path):
        server.refuse_shorts = True
        steps = order_test.run(_client(server), ACCOUNT, "KO", "PFE", tmp_path)
        assert not all(steps.values()) and not any(server.held.values())

    def test_an_error_after_the_entries_leaves_nothing_open(self, server, tmp_path, mocker):
        mocker.patch.object(order_test.WaveStrategyRunner, "finish", side_effect=RuntimeError)
        with pytest.raises(RuntimeError):
            order_test.run(_client(server), ACCOUNT, "KO", "PFE", tmp_path)
        assert not any(server.held.values())


class TestRefusals:
    def test_shares_already_held(self, server):
        server.held["KO"] = 5
        assert order_test.check(_client(server), ("KO", "PFE")) == ["the account already holds KO +5"]

    def test_more_shares_than_the_test_traded_are_left_alone(self, server):
        server.held["KO"] = 5
        order_test.close_left_over(_client(server), ("KO",))
        assert server.held["KO"] == 5

    def test_a_live_account(self, server, tmp_path):
        file = tmp_path / "accounts.json"
        file.write_text(json.dumps({"x": {"broker": "tradestation", "live": True, "account_number": "555"}}))
        with pytest.raises(SystemExit, match="only runs at the TradeStation simulator"):
            order_test.main(["run", "--account", "x", "--accounts-file", str(file)])

    def test_outside_the_hours(self, server, tmp_path, mocker):
        mocker.patch.object(order_test, "_now", return_value=_ts("2026-10-06 16:30"))
        file = tmp_path / "accounts.json"
        file.write_text(json.dumps({"x": {"broker": "tradestation", "live": False, "account_number": "SIM1M"}}))
        with pytest.raises(SystemExit, match="run it from"):
            order_test.main(["run", "--account", "x", "--accounts-file", str(file)])
