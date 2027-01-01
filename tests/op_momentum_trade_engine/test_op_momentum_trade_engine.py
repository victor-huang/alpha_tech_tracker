from argparse import Namespace
from unittest.mock import Mock, patch

import pytest

from alpha_tech_tracker.op_momentum_strategy import config
from alpha_tech_tracker.op_momentum_strategy import op_momentum_trade_engine as engine_cli
from alpha_tech_tracker.op_momentum_strategy.contract_selector import (
    ITMOptionContractSelector,
    TimePremiumContractSelector,
)
from alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine import (
    _build_contract_selector,
    _build_market_data_client,
    _build_option_price_monitor,
    _build_sip_quote_client,
    _resolve_is_paper,
    missing_account_error,
    missing_live_flag_error,
    parse_args,
)
from alpha_tech_tracker.op_momentum_strategy.option_price_monitor import (
    OptionPriceMonitor,
    TradeEngineStrikeSelector,
)

from conftest import _make_alpaca_client


def _args(**kwargs):
    defaults = {
        "option_selector": "standard",
        "time_premium_pct_cap": 0.01,
        "collect_option_prices": False,
        "option_price_interval": 300,
        "tickers": None,
        "feed": "iex",
        "replay_date": None,
        "replay_start": None,
        "replay_end": None,
    }
    defaults.update(kwargs)
    return Namespace(**defaults)


class TestBuildContractSelector:
    def test_returns_itm_selector_when_option_selector_is_standard(self):
        client = _make_alpaca_client()
        selector = _build_contract_selector(_args(option_selector="standard"), client)
        assert isinstance(selector, ITMOptionContractSelector)

    def test_returns_time_premium_selector_when_option_selector_is_time_premium(self):
        client = _make_alpaca_client()
        selector = _build_contract_selector(_args(option_selector="time-premium"), client)
        assert isinstance(selector, TimePremiumContractSelector)

    def test_time_premium_selector_uses_pct_cap_from_args(self):
        client = _make_alpaca_client()
        selector = _build_contract_selector(
            _args(option_selector="time-premium", time_premium_pct_cap=0.02), client
        )
        from decimal import Decimal
        assert selector._time_premium_pct_cap == Decimal("0.02")


class TestBuildOptionPriceMonitor:
    def test_returns_none_when_collect_option_prices_is_false(self):
        client = _make_alpaca_client()
        selector = Mock()
        monitor = _build_option_price_monitor(
            _args(collect_option_prices=False), client, None, selector
        )
        assert monitor is None

    def test_returns_option_price_monitor_when_collect_option_prices_is_true(self):
        client = _make_alpaca_client()
        selector = Mock()
        monitor = _build_option_price_monitor(
            _args(collect_option_prices=True), client, ["TSLA"], selector
        )
        assert isinstance(monitor, OptionPriceMonitor)

    def test_monitor_wraps_contract_selector_in_trade_engine_strike_selector(self):
        client = _make_alpaca_client()
        selector = Mock()
        monitor = _build_option_price_monitor(
            _args(collect_option_prices=True), client, ["TSLA"], selector
        )
        assert isinstance(monitor._contract_selector, TradeEngineStrikeSelector)
        assert monitor._contract_selector._selector is selector

    def test_monitor_uses_interval_from_args(self):
        client = _make_alpaca_client()
        selector = Mock()
        monitor = _build_option_price_monitor(
            _args(collect_option_prices=True, option_price_interval=120),
            client, ["TSLA"], selector,
        )
        assert monitor._interval == 120

    def test_monitor_uses_default_tickers_when_none_provided(self):
        client = _make_alpaca_client()
        selector = Mock()
        with patch(
            # _build_option_price_monitor moved to the cli.clients module; the
            # default-ticker fallback resolves TICKERS from there.
            "alpha_tech_tracker.op_momentum_strategy.cli.clients.TICKERS",
            ["TSLA", "NVDA"],
        ):
            monitor = _build_option_price_monitor(
                _args(collect_option_prices=True), client, None, selector
            )
        assert monitor._tickers == ["TSLA", "NVDA"]


class TestResolveIsPaper:
    def test_default_is_paper(self):
        assert _resolve_is_paper(_args()) is True

    def test_live_flag_is_not_paper(self):
        assert _resolve_is_paper(_args(live=True)) is False

    def test_replay_without_live_is_paper(self):
        assert _resolve_is_paper(_args(replay_date="2026-04-01")) is True

    def test_replay_range_without_live_is_paper(self):
        assert _resolve_is_paper(_args(replay_start="2026-04-01", replay_end="2026-04-10")) is True

    def test_replay_with_live_flag_is_not_paper(self):
        assert _resolve_is_paper(_args(live=True, replay_date="2026-04-01")) is False

    def test_replay_range_with_live_flag_is_not_paper(self):
        assert _resolve_is_paper(_args(live=True, replay_start="2026-04-01", replay_end="2026-04-10")) is False


@pytest.fixture
def live_tradestation(monkeypatch):
    monkeypatch.setattr(config, "EXECUTION_BROKER", "tradestation")
    monkeypatch.setattr(config, "TRADESTATION_ENVIRONMENT", "live")


@pytest.mark.usefixtures("live_tradestation")
class TestMissingLiveFlagError:
    @pytest.mark.parametrize("argv", [
        ["run"],
        ["start"],
        ["restart"],
        ["run", "--strategy", "wave-setups"],
        ["run", "--execution-broker", "tradestation"],
        ["start", "--replay-date", "2026-04-01"],  # only `run` replays
        ["run", "--replay-start", "2026-04-01"],  # a range needs both ends
    ])
    def test_refuses_a_live_account(self, argv):
        assert "--live is missing" in missing_live_flag_error(parse_args(argv))

    @pytest.mark.parametrize("argv", [
        ["start", "--live"],
        ["start", "--mock-trade-execution"],
        ["run", "--replay-date", "2026-04-01"],
        ["run", "--replay-start", "2026-04-01", "--replay-end", "2026-04-10"],
        ["start", "--execution-broker", "alpaca"],  # paper account
    ])
    def test_allows_live_mock_replay_and_alpaca_paper(self, argv):
        assert missing_live_flag_error(parse_args(argv)) is None

    @pytest.mark.parametrize("environment, refused", [("sim", False), ("live", True), ("simulation", True)])
    def test_only_the_sim_environment_is_not_live(self, monkeypatch, environment, refused):
        monkeypatch.setattr(config, "TRADESTATION_ENVIRONMENT", environment)
        assert bool(missing_live_flag_error(parse_args(["run"]))) is refused

    @pytest.mark.parametrize("sandbox, refused", [(True, False), (False, True)])
    def test_etrade_is_live_outside_the_sandbox(self, monkeypatch, sandbox, refused):
        monkeypatch.setattr(config, "ETRADE_SANDBOX", sandbox)
        assert bool(missing_live_flag_error(parse_args(["run", "--execution-broker", "etrade"]))) is refused


@pytest.mark.usefixtures("live_tradestation")
class TestMissingAccountError:
    @pytest.mark.parametrize("argv, key, environment, refused", [
        (["start", "--live"], None, "live", True),
        (["restart", "--live"], "", "live", True),
        (["start", "--live"], "123", "live", False),
        (["start", "--live"], None, "sim", False),
        (["start", "--live", "--execution-broker", "alpaca"], None, "live", False),
        (["start", "--live", "--account", "hgtp_live"], None, "live", False),
        (["start", "--mock-trade-execution"], None, "live", False),
        (["run", "--replay-date", "2026-04-01"], None, "live", False),
    ])
    def test_a_live_login_needs_its_account_named(self, monkeypatch, argv, key, environment, refused):
        monkeypatch.setattr(config, "TRADESTATION_ACCOUNT_KEY", key)
        monkeypatch.setattr(config, "TRADESTATION_ENVIRONMENT", environment)
        assert bool(missing_account_error(parse_args(argv))) is refused


@pytest.mark.usefixtures("live_tradestation")
class TestMainLiveGuard:
    @pytest.fixture
    def engine(self, monkeypatch, mocker, tmp_path):
        """main() with everything that acts replaced; call it with the command line."""
        for name in ("_load_config", "_daemon_stop", "_run_daemon", "_run_foreground", "build_execution_client"):
            mocker.patch.object(engine_cli, name)
        mocker.patch.object(engine_cli, "_read_pid", return_value=None)

        def main(*argv):
            monkeypatch.setattr("sys.argv", ["engine", *argv, "--log-file", str(tmp_path / "engine.log")])
            engine_cli.main()
        return main

    @pytest.mark.parametrize("action", ["run", "start", "restart"])
    def test_refused_start_touches_nothing(self, engine, action):
        with pytest.raises(SystemExit) as exit_info:
            engine(action)

        assert "--live is missing" in exit_info.value.code
        engine_cli._daemon_stop.assert_not_called()
        engine_cli._run_daemon.assert_not_called()
        engine_cli._run_foreground.assert_not_called()

    def test_a_live_restart_without_an_account_touches_nothing(self, engine):
        with pytest.raises(SystemExit) as exit_info:
            engine("restart", "--live")

        assert "account_key is not set" in exit_info.value.code
        engine_cli._daemon_stop.assert_not_called()

    def test_restart_with_live_goes_ahead(self, engine, monkeypatch):
        monkeypatch.setattr(config, "TRADESTATION_ACCOUNT_KEY", "123")
        engine("restart", "--live")

        engine_cli._daemon_stop.assert_called_once()
        engine_cli._run_daemon.assert_called_once()

    def test_stop_and_status_need_no_flag(self, engine):
        for action in ("stop", "status"):
            with pytest.raises(SystemExit) as exit_info:
                engine(action)
            assert exit_info.value.code == 0

        engine_cli._daemon_stop.assert_called_once()


class TestBuildMarketDataClient:
    def test_returns_none_for_alpaca_source(self):
        with patch("alpha_tech_tracker.op_momentum_strategy.config._load_config"):
            result = _build_market_data_client(_args(market_data_source="alpaca"))
        assert result is None

    def test_returns_none_when_market_data_source_missing(self):
        with patch("alpha_tech_tracker.op_momentum_strategy.config._load_config"):
            result = _build_market_data_client(_args())
        assert result is None

    def test_returns_tradestation_client_for_tradestation_source(self):
        from alpha_tech_tracker.trade_api.tradestation.market_data_client import (
            TradeStationMarketDataClient,
        )
        mock_ts_client = Mock()
        with patch("alpha_tech_tracker.op_momentum_strategy.config._load_config"), \
             patch(
                 "alpha_tech_tracker.trade_api.tradestation.client.TradeStationAPIClient",
                 return_value=mock_ts_client,
             ):
            mock_ts_client.verify_session.return_value = True
            result = _build_market_data_client(_args(market_data_source="tradestation"))

        assert isinstance(result, TradeStationMarketDataClient)
        mock_ts_client.restore_session.assert_called_once()

    def test_raises_when_tradestation_session_invalid(self):
        import pytest
        mock_ts_client = Mock()
        with patch("alpha_tech_tracker.op_momentum_strategy.config._load_config"), \
             patch(
                 "alpha_tech_tracker.trade_api.tradestation.client.TradeStationAPIClient",
                 return_value=mock_ts_client,
             ):
            mock_ts_client.verify_session.return_value = False
            with pytest.raises(RuntimeError, match="TradeStation session invalid"):
                _build_market_data_client(_args(market_data_source="tradestation"))


_TS_TOKENS_PATH = "alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine._build_sip_quote_client"
_TS_CLIENT_IMPORT = "alpha_tech_tracker.trade_api.tradestation.client.TradeStationAPIClient"
_TS_TOKENS_CONFIG = "alpha_tech_tracker.op_momentum_strategy.config._TRADESTATION_SESSION_TOKENS"
_TS_ENV_CONFIG = "alpha_tech_tracker.op_momentum_strategy.config.TRADESTATION_ENVIRONMENT"


class TestBuildSipQuoteClient:
    def test_returns_none_when_feed_is_not_iex(self):
        result = _build_sip_quote_client(_args(feed="sip"))
        assert result is None

    def test_returns_none_when_feed_attribute_missing(self):
        result = _build_sip_quote_client(Namespace())
        assert result is None

    def test_returns_none_when_no_access_token(self):
        with patch(_TS_TOKENS_CONFIG, {"access_token": ""}):
            result = _build_sip_quote_client(_args(feed="iex"))
        assert result is None

    def test_returns_none_when_tokens_dict_is_empty(self):
        with patch(_TS_TOKENS_CONFIG, {}):
            result = _build_sip_quote_client(_args(feed="iex"))
        assert result is None

    def test_returns_none_when_session_expired(self):
        mock_ts = Mock()
        mock_ts.verify_session.return_value = False
        with patch(_TS_TOKENS_CONFIG, {"access_token": "tok"}), \
             patch(_TS_ENV_CONFIG, "Live"), \
             patch(_TS_CLIENT_IMPORT, return_value=mock_ts):
            result = _build_sip_quote_client(_args(feed="iex"))
        assert result is None
        mock_ts.restore_session.assert_called_once()

    def test_returns_ts_client_when_session_valid(self):
        mock_ts = Mock()
        mock_ts.verify_session.return_value = True
        with patch(_TS_TOKENS_CONFIG, {"access_token": "tok"}), \
             patch(_TS_ENV_CONFIG, "Live"), \
             patch(_TS_CLIENT_IMPORT, return_value=mock_ts):
            result = _build_sip_quote_client(_args(feed="iex"))
        assert result is mock_ts

    def test_returns_none_when_ts_init_raises(self):
        with patch(_TS_TOKENS_CONFIG, {"access_token": "tok"}), \
             patch(_TS_ENV_CONFIG, "Live"), \
             patch(_TS_CLIENT_IMPORT, side_effect=Exception("import error")):
            result = _build_sip_quote_client(_args(feed="iex"))
        assert result is None
