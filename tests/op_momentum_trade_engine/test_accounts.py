"""Named broker accounts: accounts.json, --account and the check that the keys belong to the account. No broker is called."""
import json
import subprocess
from pathlib import Path

import pytest

import alpha_tech_tracker.op_momentum_strategy as op
import alpha_tech_tracker.op_momentum_strategy.accounts as accounts
import alpha_tech_tracker.op_momentum_strategy.config as config
import alpha_tech_tracker.op_momentum_strategy.fetch_broker_pnl as pnl
import alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine as engine_cli
from alpha_tech_tracker.op_momentum_strategy.accounts import AccountError, account_client, check_flags, load_account
from alpha_tech_tracker.op_momentum_strategy.config import build_execution_client
from alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine import parse_args

PAPER = {"broker": "alpaca", "live": False, "account_number": "PA1", "api_key": "paper-key", "secret_key": "paper-secret"}
LIVE = {"broker": "alpaca", "live": True, "account_number": "77", "api_key": "live-key", "secret_key": "live-secret"}
CLIENT = "alpha_tech_tracker.trade_api.alpaca_client.client.AlpacaAPIClient"


@pytest.fixture
def file(tmp_path, monkeypatch):
    """accounts.json with a paper and a live account; call it to write another content."""
    path = tmp_path / "accounts.json"

    def write(content):
        path.write_text(content if isinstance(content, str) else json.dumps(content))
        return path

    write({"paper": PAPER, "real": LIVE})
    monkeypatch.setattr(accounts, "ACCOUNTS_FILE", path)
    return write


@pytest.fixture
def broker(mocker):
    """The client class; the account it says it is depends on the keys."""
    client = mocker.patch(CLIENT)
    client.side_effect = lambda **options: mocker.Mock(options=options, **{"get_accounts.return_value": {
        "account_id": {"paper-key": "PA1", "live-key": 77}.get(options["api_key"], "other")}})
    return client


class TestLoadAccount:
    def test_reads_the_section(self, file):
        account = load_account("real")
        assert (account.name, account.broker, account.live, account.account_number, account.api_key) == (
            "real", "alpaca", True, "77", "live-key")

    def test_the_keys_and_the_number_don_t_show_when_it_is_printed(self, file):
        text = repr(load_account("real"))
        assert "live-key" not in text and "live-secret" not in text and "77" not in text

    def test_no_file(self, tmp_path):
        with pytest.raises(AccountError, match="there is no .*nothing.json"):
            load_account("paper", tmp_path / "nothing.json")

    def test_no_such_account_names_those_there_are(self, file):
        with pytest.raises(AccountError, match="no account papr .*there: paper, real"):
            load_account("papr")

    @pytest.mark.parametrize("change,message", [
        ({"api_key": ""}, "not filled in.*api_key"), ({"secret_key": "..."}, "not filled in.*secret_key"),
        ({"account_number": 77}, "not a text: account_number"), ({"live": "false"}, "live has to be true or false"),
        ({"api_key": "paper-key "}, "space or line break in: api_key"),
        ({"secret_key": "paper-\nsecret"}, "space or line break in: secret_key"),
        ({"live": 0}, "live has to be true or false"), ({"broker": "etrade"}, "only alpaca"),
        ({"apikey": "x"}, "missing or unknown: apikey")])
    def test_a_wrong_section(self, file, change, message):
        file({"paper": {**PAPER, **change}})
        with pytest.raises(AccountError, match=message) as error:
            load_account("paper")
        assert "paper-secret" not in str(error.value)

    @pytest.mark.parametrize("key", sorted(PAPER))
    def test_a_missing_key(self, file, key):
        file({"paper": {k: v for k, v in PAPER.items() if k != key}})
        with pytest.raises(AccountError, match=f"missing or unknown: {key}"):
            load_account("paper")

    @pytest.mark.parametrize("content", ["", "{", "[]", '{"paper": 1}'])
    def test_a_broken_file(self, file, content):
        file(content)
        with pytest.raises(AccountError):
            load_account("paper")

    def test_an_account_written_twice(self, file):
        file('{"paper": %s, "paper": %s}' % (json.dumps(PAPER), json.dumps(LIVE)))
        with pytest.raises(AccountError, match="written twice: paper"):
            load_account("paper")


def test_the_file_is_not_in_git():
    folder = Path(op.__path__[0])
    ignored = subprocess.run(["git", "check-ignore", "accounts.json", "accounts.json.bak"], cwd=folder, stdout=subprocess.PIPE)
    assert ignored.stdout.split() == [b"accounts.json", b"accounts.json.bak"]


@pytest.mark.parametrize("name,live_flag,broker,message", [
    ("paper", False, None, None), ("paper", False, "alpaca", None), ("real", True, None, None),
    ("real", False, None, "--live is missing"), ("paper", True, None, "is a paper account"),
    ("paper", False, "tradestation", "says tradestation")])
def test_the_command_line_has_to_agree(file, name, live_flag, broker, message):
    if message is None:
        return check_flags(load_account(name), live_flag, broker)
    with pytest.raises(AccountError, match=message):
        check_flags(load_account(name), live_flag, broker)


class TestClient:
    @pytest.mark.parametrize("name,key,paper", [("paper", "paper-key", True), ("real", "live-key", False)])
    def test_uses_the_section_s_keys_only(self, file, broker, monkeypatch, name, key, paper):
        monkeypatch.setenv("ALPACA_API_KEY", "ANOTHER_ENGINE")
        monkeypatch.setitem(config._ALPACA_PAPER_KEYS, "api_key", "WAVE_ENGINE")
        monkeypatch.setattr(config, "EXECUTION_BROKER", "tradestation")
        client = build_execution_client(is_paper=paper, sip_quote_client="quotes", account=load_account(name))
        assert client.options == dict(api_key=key, secret_key=key.replace("key", "secret"), is_paper_trading=paper,
                                      sip_quote_client="quotes")

    def test_the_wrong_mode_never_reaches_the_broker(self, file, broker):
        with pytest.raises(AccountError, match="--live is missing"):
            build_execution_client(is_paper=True, account=load_account("real"))
        broker.assert_not_called()

    def test_keys_of_another_account(self, file, broker):
        file({"paper": {**PAPER, "account_number": "PA2"}})
        with pytest.raises(AccountError, match="its keys belong to another account"):
            account_client(load_account("paper"))

    @pytest.mark.parametrize("code,said", [(None, "ConnectionError"), (401, "ConnectionError 401")])
    def test_a_broker_that_doesn_t_answer(self, file, mocker, code, said):
        """An error of the HTTP library can have the request's headers, with the keys, in its text."""
        error = ConnectionError("Invalid header value b'paper-secret'")
        if code:
            error.status_code = code
        mocker.patch(CLIENT).return_value.get_accounts.side_effect = error
        with pytest.raises(AccountError, match=f"did not say which account it is .{said}.$") as raised:
            account_client(load_account("paper"))
        assert raised.value.__cause__ is None and raised.value.__suppress_context__


class TestEngine:
    @pytest.fixture
    def engine(self, file, broker, monkeypatch, mocker, tmp_path):
        for name in ("_load_config", "_daemon_stop", "_run_daemon", "_run_foreground"):
            mocker.patch.object(engine_cli, name)
        mocker.patch.object(engine_cli, "_read_pid", return_value=None)
        monkeypatch.setattr(config, "EXECUTION_BROKER", "tradestation")
        monkeypatch.setattr(config, "TRADESTATION_ENVIRONMENT", "live")

        def main(*argv):
            monkeypatch.setattr("sys.argv", ["engine", *argv, "--log-file", str(tmp_path / "engine.log")])
            engine_cli.main()
        return main

    @pytest.mark.parametrize("argv,message", [
        (["--account", "real"], "--live is missing"), (["--account", "paper", "--live"], "is a paper account"),
        (["--account", "nobody"], "no account nobody"),
        (["--account", "paper", "--execution-broker", "tradestation"], "says tradestation")])
    @pytest.mark.parametrize("action", ["run", "start", "restart"])
    def test_a_refused_start_touches_nothing(self, engine, action, argv, message):
        with pytest.raises(SystemExit, match=message):
            engine(action, *argv)
        for name in ("_daemon_stop", "_run_daemon", "_run_foreground"):
            getattr(engine_cli, name).assert_not_called()

    def test_keys_of_another_account_stop_the_start(self, engine, file):
        file({"paper": {**PAPER, "account_number": "PA2"}})
        with pytest.raises(SystemExit, match="another account"):
            engine("restart", "--account", "paper")
        engine_cli._daemon_stop.assert_not_called()

    def test_the_account_reaches_the_engine_whatever_config_json_says(self, engine):
        engine("start", "--account", "real", "--live")
        assert engine_cli._run_daemon.call_args[0][0].broker_account == load_account("real")

    def test_without_the_flag_accounts_json_is_not_read(self, engine, file, broker, monkeypatch):
        monkeypatch.setattr(config, "TRADESTATION_ACCOUNT_KEY", "123")
        file("broken")
        engine("start", "--live")
        assert engine_cli._run_daemon.call_args[0][0].broker_account is None
        broker.assert_not_called()

    def test_stop_and_status_don_t_need_the_account(self, engine, file):
        file("broken")
        for action in ("stop", "status"):
            with pytest.raises(SystemExit) as exit_info:
                engine(action, "--account", "paper")
            assert exit_info.value.code == 0

    @pytest.mark.parametrize("argv", [["--replay-date", "2026-04-01"], ["--replay-start", "2026-04-01"]])
    def test_not_for_a_replay(self, argv, capsys):
        with pytest.raises(SystemExit):
            parse_args(["run", "--account", "paper", *argv])
        assert "a replay has no broker account" in capsys.readouterr().err

    @pytest.mark.parametrize("strategy,mock", [("or", False), ("or", True), ("wave-setups", False)])
    @pytest.mark.parametrize("path", ["_run_foreground", "_run_daemon"])
    def test_every_way_to_build_the_client_passes_it_on(self, file, mocker, strategy, mock, path):
        for name in ("_configure_logging", "_build_sip_quote_client", "_build_contract_selector", "build_engine",
                     "run_wave_strategy", "_daemonize", "_write_pid", "_remove_pid"):
            mocker.patch.object(engine_cli, name)
        build = mocker.patch.object(engine_cli, "build_execution_client")
        args = parse_args(["run", "--strategy", strategy, "--account", "paper"] + ["--mock-trade-execution"] * mock)
        args.broker_account = load_account("paper")
        getattr(engine_cli, path)(args, [], "x.log")
        assert build.call_args[1]["account"] == args.broker_account and build.call_args[1]["broker"] is None


class TestFetchBrokerPnl:
    @pytest.fixture
    def run(self, file, monkeypatch, mocker, capsys):
        get = mocker.patch.object(pnl.requests, "get")
        get.return_value.json.return_value = []

        def main(*argv):
            monkeypatch.setattr("sys.argv", ["pnl", *argv, "--start", "2026-12-01", "--end", "2026-12-02"])
            pnl.main()
            return [(c[0][0], c[1]["headers"]["APCA-API-KEY-ID"]) for c in get.call_args_list], capsys.readouterr().out
        return main

    @pytest.mark.parametrize("name,host,key", [("paper", "paper-api", "paper-key"), ("real", "api", "live-key")])
    def test_a_named_account(self, run, name, host, key):
        calls, out = run("--account", name)
        assert calls == [(f"https://{host}.alpaca.markets/v2/account/activities/{kind}", key) for kind in ("FILL", "FEE")]
        assert f"No fills found for {name} " in out

    def test_config_json_as_before(self, run, tmp_path):
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"alpaca": {"api_key": "old", "secret_key": "s"}}))
        calls, _ = run("--broker", "alpaca", "--config", str(path))
        assert calls[0] == ("https://api.alpaca.markets/v2/account/activities/FILL", "old")

    @pytest.mark.parametrize("argv", [[], ["--broker", "alpaca", "--account", "paper"], ["--account", "nobody"]])
    def test_needs_one_known_account(self, run, argv):
        with pytest.raises(SystemExit):
            run(*argv)
