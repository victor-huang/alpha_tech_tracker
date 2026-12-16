import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

import pandas as pd
import pytest

from alpha_tech_tracker.op_momentum_strategy import wave_setup_monitor as wsm
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts import wave_monitor_replay as replay

ET = wsm.ET
SESSION = date(2026, 11, 11)
WARMUP_SESSION = date(2026, 11, 10)


def _session_bars(day, start_price):
    stamps = pd.date_range(ET.localize(datetime.combine(day, wsm.MARKET_OPEN)), periods=78, freq="5min")
    prices = [start_price + 0.1 * i for i in range(len(stamps))]
    return pd.DataFrame({"open": prices, "high": [p + 0.5 for p in prices], "low": [p - 0.5 for p in prices],
                         "close": [p + 0.2 for p in prices]}, index=stamps)


def _bundle():
    bars = pd.concat([_session_bars(WARMUP_SESSION, 100.0), _session_bars(SESSION, 110.0)])
    days = [SESSION - timedelta(days=n) for n in range(300, 0, -1)]
    daily = pd.DataFrame({"high": [101.0] * len(days), "close": [100.0] * len(days)}, index=days)
    return replay.Bundle({"AMD": bars, "QQQ": bars.copy()}, {"AMD": daily, "QQQ": daily.copy()}, {"AMD": []})


@pytest.fixture
def config(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"tickers": {"AMD": [{"setup": "drive long"}]}}))
    return path


@pytest.fixture
def no_signals(mocker):
    return mocker.patch.object(wsm, "evaluate_setup", return_value=[])


class TestBundle:
    def test_round_trips_through_its_folder(self, tmp_path):
        bundle = _bundle()
        bundle.releases = {"AMD": [ET.localize(datetime(2026, 11, 4, 16, 5))]}
        bundle.save(tmp_path)

        loaded = replay.Bundle.load(tmp_path)

        pd.testing.assert_frame_equal(loaded.bars["AMD"], bundle.bars["AMD"], check_freq=False)
        assert loaded.daily["AMD"].index[0] == bundle.daily["AMD"].index[0]
        assert loaded.releases == bundle.releases

    def test_daily_closes_stop_before_the_session(self):
        closes = _bundle().daily_closes_loader(["AMD", "MSFT"], SESSION)

        assert len(closes["AMD"]) == 300
        assert closes["MSFT"] == []

    def test_trend_daily_bars_stop_before_the_session(self):
        frame = _bundle().trend_daily_loader(["AMD"], SESSION - timedelta(days=10))["AMD"]

        assert max(frame.index) < SESSION - timedelta(days=10)
        assert list(frame.columns) == ["high", "close"]


class TestReplayClient:
    def test_history_is_the_bundle_between_start_and_end(self):
        client = replay.ReplayClient(_bundle())
        start = ET.localize(datetime.combine(SESSION, wsm.MARKET_OPEN))

        frame = client.fetch_bars(["AMD"], start, start + timedelta(minutes=5))["AMD"]

        assert list(frame.index) == [start]


class TestRunReplay:
    def test_monitor_rebuilds_every_streamed_session_bar(self, tmp_path, config, no_signals, mocker):
        built = mocker.spy(replay, "build_monitor")

        replay.run_replay(_bundle(), [SESSION], ["--config", str(config), "--no-short-setups"], tmp_path / "out")

        monitor = built.spy_return
        expected = _bundle().session_bars("AMD", SESSION)
        streamed = monitor.bars["AMD"][monitor.bars["AMD"].index.date == SESSION]
        pd.testing.assert_frame_equal(streamed, expected, check_freq=False)

    def test_writes_the_state_after_each_session(self, tmp_path, config, no_signals):
        out = replay.run_replay(_bundle(), [SESSION], ["--config", str(config), "--no-short-setups"], tmp_path / "out")

        state = json.loads((out / f"state_{SESSION}.json").read_text())
        assert state["session"] == SESSION.isoformat()
        assert not (out / "work").exists()

    def test_restart_stops_and_starts_a_fresh_monitor(self, tmp_path, config, no_signals):
        restart = ET.localize(datetime.combine(SESSION, datetime.strptime("12:00", "%H:%M").time()))

        out = replay.run_replay(_bundle(), [SESSION], ["--config", str(config), "--no-short-setups"],
                                tmp_path / "out", restarts=[restart])

        notes = (out / "notifications.txt").read_text()
        assert "[replay] process stop 2026-11-11 12:00" in notes
        assert "[replay] process start 2026-11-11 12:00" in notes

    def test_same_inputs_give_identical_outputs(self, tmp_path, config, no_signals):
        argv = ["--config", str(config), "--no-short-setups"]
        first = replay.run_replay(_bundle(), [SESSION], argv, tmp_path / "a")
        second = replay.run_replay(_bundle(), [SESSION], argv, tmp_path / "b")

        assert replay.compare_runs(first, second) == []


class TestCompareRuns:
    def test_reports_a_differing_file(self, tmp_path):
        for name, text in (("a", "x"), ("b", "y")):
            (tmp_path / name).mkdir()
            (tmp_path / name / "alerts.csv").write_text(text)

        assert replay.compare_runs(tmp_path / "a", tmp_path / "b") == ["alerts.csv: differs"]

    def test_reports_a_file_only_one_run_has(self, tmp_path):
        (tmp_path / "a").mkdir()
        (tmp_path / "b").mkdir()
        (tmp_path / "a" / "alerts.csv").write_text("x")

        assert replay.compare_runs(tmp_path / "a", tmp_path / "b") == [f"alerts.csv: only in {tmp_path / 'a'}"]


def _job(close=100.0, windows=None):
    bars = _session_bars(SESSION, close)
    return ("AMD", wsm.build_setup_spec("drive long"), bars, windows or {"reaction": set(), "eve": set()},
            bars.index[0])


class TestJobKey:
    def test_same_inputs_give_the_same_key(self):
        assert replay.job_key(_job()) == replay.job_key(_job())

    def test_different_bars_give_a_different_key(self):
        assert replay.job_key(_job(100.0)) != replay.job_key(_job(100.01))

    def test_different_earnings_windows_give_a_different_key(self):
        assert replay.job_key(_job()) != replay.job_key(_job(windows={"reaction": {SESSION}, "eve": set()}))


class TestEvaluationCache:
    def test_a_miss_evaluates_and_stores(self, tmp_path, mocker):
        evaluate = mocker.Mock(return_value=[{"setup": "drive long"}])
        cached = replay.EvaluationCache(tmp_path).wrap(evaluate)

        assert cached(_job()) == [{"setup": "drive long"}]
        evaluate.assert_called_once()

    def test_a_hit_skips_the_evaluation(self, tmp_path, mocker):
        replay.EvaluationCache(tmp_path).wrap(mocker.Mock(return_value=[]))(_job())
        evaluate = mocker.Mock(return_value=[])
        cache = replay.EvaluationCache(tmp_path)

        cache.wrap(evaluate)(_job())

        evaluate.assert_not_called()
        assert (cache.hits, cache.misses) == (1, 0)

    def test_run_replay_evaluates_through_the_cache(self, tmp_path, config, no_signals):
        cache = replay.EvaluationCache(tmp_path / "cache")

        replay.run_replay(_bundle(), [SESSION], ["--config", str(config), "--no-short-setups"], tmp_path / "out",
                          cache=cache)

        assert cache.misses == no_signals.call_count > 0


class TestWarmCache:
    def test_a_warmed_cache_serves_every_replay_evaluation(self, tmp_path, config, no_signals, mocker):
        mocker.patch.object(replay, "ProcessPoolExecutor", ThreadPoolExecutor)
        replay.warm_cache(_bundle(), wsm.load_config(config), [SESSION], tmp_path / "cache", workers=2)
        cache = replay.EvaluationCache(tmp_path / "cache")

        replay.run_replay(_bundle(), [SESSION], ["--config", str(config), "--no-short-setups"], tmp_path / "out",
                          cache=cache)

        assert cache.misses == 0
        assert cache.hits > 0


def _write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join([",".join(header)] + [",".join(r) for r in rows]) + "\n")


MONITOR_HEADER = ["time", "ticker", "setup", "action", "price", "stop", "target", "message"]
ENGINE_HEADER = ["time", "ticker", "setup", "action", "price", "shares", "order", "pnl"]


class TestEngineParity:
    def _monitor(self, tmp_path):
        _write_csv(tmp_path / "monitor" / "wave_setup_alerts_2026-11-11.csv", MONITOR_HEADER, [
            ["2026-11-11T09:35:02", "AMD", "drive long", "BUY", "100.5", "99", "", "BUY AMD"],
            ["2026-11-11T09:40:02", "AMD", "drive long", "SOLD", "99", "99", "", "SOLD AMD"],
            ["2026-11-11T15:50:30", "AMD", "overnight always", "BUY", "101", "", "", "BUY AMD at the close"],
            ["2026-11-11T10:00:02", "AMD", "reversal piercing", "LOW?", "98", "", "", "LOW? AMD"],
        ])
        return tmp_path / "monitor"

    def test_matches_when_the_engine_traded_every_intraday_entry_and_exit(self, tmp_path):
        _write_csv(tmp_path / "engine" / "wave_strategy_engine_trades_2026-11-11.csv", ENGINE_HEADER, [
            ["2026-11-11T09:35:02", "AMD", "drive long", "BUY", "100.5000", "19", "bar_close", ""],
            ["2026-11-11T09:40:02", "AMD", "drive long", "SOLD", "99.0000", "19", "stop", "-28.50"],
        ])

        assert replay.engine_parity(self._monitor(tmp_path), tmp_path / "engine") == ([], 2, 2)

    def test_reports_an_alerted_trade_the_engine_did_not_take(self, tmp_path):
        _write_csv(tmp_path / "engine" / "wave_strategy_engine_trades_2026-11-11.csv", ENGINE_HEADER, [
            ["2026-11-11T09:35:02", "AMD", "drive long", "BUY", "100.5000", "19", "bar_close", ""],
        ])

        problems, _, _ = replay.engine_parity(self._monitor(tmp_path), tmp_path / "engine")

        assert problems == ["only in the monitor: ('2026-11-11', 'AMD', 'drive long', 'SOLD', 99.0)"]



class TestEngineParityWithOvernightHolds:
    HEADER = ENGINE_HEADER + ["signal_price"]

    def _monitor(self, tmp_path):
        _write_csv(tmp_path / "monitor" / "wave_setup_alerts_2026-11-11.csv", MONITOR_HEADER, [
            ["2026-11-11T15:50:30", "AMD", "overnight always", "BUY", "101", "", "", "BUY AMD at the close"],
        ])
        _write_csv(tmp_path / "monitor" / "wave_setup_alerts_2026-11-12.csv", MONITOR_HEADER, [
            ["2026-11-12T09:25:00", "AMD", "overnight always", "SELL", "", "", "", "SELL AMD at the open"],
            ["2026-11-12T09:35:02", "AMD", "overnight always", "SOLD", "103", "", "", "SOLD AMD open 103"],
        ])
        return tmp_path / "monitor"

    def _engine(self, tmp_path, sold_price):
        _write_csv(tmp_path / "engine" / "wave_strategy_engine_trades_2026-11-11.csv", self.HEADER, [
            ["2026-11-11T15:50:31", "AMD", "overnight always", "BUY", "101.0200", "9", "close_limit", "", "101.0000"],
        ])
        _write_csv(tmp_path / "engine" / "wave_strategy_engine_trades_2026-11-12.csv", self.HEADER, [
            ["2026-11-12T09:30:04", "AMD", "overnight always", "SOLD", sold_price, "9", "open_limit", "17.82", ""],
        ])
        return tmp_path / "engine"

    def test_matches_the_hold_with_the_exit_at_any_fill(self, tmp_path):
        engine = self._engine(tmp_path, "102.9000")

        assert replay.engine_parity(self._monitor(tmp_path), engine, overnight=True) == ([], 2, 2)

    def test_leaves_the_holds_out_by_default(self, tmp_path):
        engine = self._engine(tmp_path, "102.9000")

        assert replay.engine_parity(self._monitor(tmp_path), engine) == ([], 0, 0)

    def test_reports_a_hold_the_engine_did_not_sell(self, tmp_path):
        engine = self._engine(tmp_path, "102.9000")
        (engine / "wave_strategy_engine_trades_2026-11-12.csv").unlink()

        problems, _, _ = replay.engine_parity(self._monitor(tmp_path), engine, overnight=True)

        assert problems == ["only in the monitor: ('2026-11-12', 'AMD', 'overnight always', 'SOLD', None)"]


class TestEngineParityWithBrokerFills:
    HEADER = ENGINE_HEADER + ["signal_price"]

    def _monitor(self, tmp_path):
        _write_csv(tmp_path / "monitor" / "wave_setup_alerts_2026-11-11.csv", MONITOR_HEADER, [
            ["2026-11-11T09:35:02", "AMD", "drive long", "BUY", "100.5", "99", "", "BUY AMD"],
            ["2026-11-11T09:40:02", "AMD", "drive long", "SOLD", "99", "99", "", "SOLD AMD"],
        ])
        return tmp_path / "monitor"

    def test_matches_on_the_strategys_price_not_the_fill(self, tmp_path):
        _write_csv(tmp_path / "engine" / "wave_strategy_engine_trades_2026-11-11.csv", self.HEADER, [
            ["2026-11-11T09:35:02", "AMD", "drive long", "BUY", "100.5300", "19", "bar_close", "", "100.5000"],
            ["2026-11-11T09:40:02", "AMD", "drive long", "SOLD", "98.9700", "19", "stop", "-29.64", "99.0000"],
        ])

        assert replay.engine_parity(self._monitor(tmp_path), tmp_path / "engine") == ([], 2, 2)

    def test_a_failed_close_and_its_retry_count_as_one_exit(self, tmp_path):
        _write_csv(tmp_path / "engine" / "wave_strategy_engine_trades_2026-11-11.csv", self.HEADER, [
            ["2026-11-11T09:35:02", "AMD", "drive long", "BUY", "100.5300", "19", "bar_close", "", "100.5000"],
            ["2026-11-11T09:40:02", "AMD", "drive long", "SOLD", "", "19", "FAILED", "", "99.0000"],
            ["2026-11-11T09:45:02", "AMD", "drive long", "SELL", "98.8000", "19", "RETRY", "-32.87", ""],
        ])

        assert replay.engine_parity(self._monitor(tmp_path), tmp_path / "engine") == ([], 2, 2)

    def test_a_late_fill_row_is_not_another_exit(self, tmp_path):
        _write_csv(tmp_path / "engine" / "wave_strategy_engine_trades_2026-11-11.csv", self.HEADER, [
            ["2026-11-11T09:35:02", "AMD", "drive long", "BUY", "100.5300", "19", "bar_close", "", "100.5000"],
            ["2026-11-11T09:40:02", "AMD", "drive long", "SOLD", "99.0000", "19", "stop", "-28.69", "99.0000"],
            ["2026-11-11T09:45:02", "AMD", "drive long", "SELL", "98.8000", "19", "LATE_FILL", "-32.87", ""],
        ])

        assert replay.engine_parity(self._monitor(tmp_path), tmp_path / "engine") == ([], 2, 2)

class TestEngineReplay:
    def test_writes_the_engines_trades_and_turns_notifications_back_on(self, tmp_path, config, no_signals, mocker):
        enable = mocker.spy(replay, "enable_notifications")
        engine = replay.SimpleNamespace(balance=20000, slots=10, overnight_holds=False)

        out = replay.run_replay(_bundle(), [SESSION], ["--config", str(config), "--no-short-setups"], tmp_path / "out",
                                engine=engine)

        state = json.loads((out / f"state_{SESSION}.json").read_text())
        assert state["positions"] == {}
        enable.assert_called_once()

    def test_the_qqq_sleeve_is_bought_and_carried_in_the_state(self, tmp_path, config, no_signals):
        engine = replay.SimpleNamespace(balance=20000, slots=10, overnight_holds=False, qqq_sleeve="overnight")

        out = replay.run_replay(_bundle(), [SESSION], ["--config", str(config), "--no-short-setups"], tmp_path / "out",
                                engine=engine)

        state = json.loads((out / f"state_{SESSION}.json").read_text())
        assert [key.split("|")[:2] for key in state["positions"]] == [["QQQ", "qqq sleeve"]]

    def test_the_qqq_sleeve_needs_qqq_in_the_bundle(self, tmp_path, config):
        bundle = _bundle()
        del bundle.bars["QQQ"]
        engine = replay.SimpleNamespace(balance=20000, slots=10, overnight_holds=False, qqq_sleeve="overnight")

        with pytest.raises(ValueError, match="no QQQ 5-min bars"):
            replay.run_replay(bundle, [SESSION], ["--config", str(config)], tmp_path / "out", engine=engine)


class TestEngineParityWithQqqSleeve:
    def test_leaves_the_sleeve_out(self, tmp_path):
        _write_csv(tmp_path / "monitor" / "wave_setup_alerts_2026-11-11.csv", MONITOR_HEADER, [])
        _write_csv(tmp_path / "engine" / "wave_strategy_engine_trades_2026-11-11.csv", ENGINE_HEADER, [
            ["2026-11-11T15:50:31", "QQQ", "qqq sleeve", "BUY", "600.0000", "33", "close_limit", ""],
        ])

        assert replay.engine_parity(tmp_path / "monitor", tmp_path / "engine") == ([], 0, 0)


class TestEnginePnl:
    def test_splits_the_plan_and_the_sleeve(self, tmp_path):
        _write_csv(tmp_path / "wave_strategy_engine_trades_2026-11-11.csv", ENGINE_HEADER, [
            ["2026-11-11T09:35:02", "AMD", "drive long", "BUY", "100.5000", "19", "bar_close", ""],
            ["2026-11-11T09:40:02", "AMD", "drive long", "SOLD", "99.0000", "19", "stop", "-28.50"],
            ["2026-11-11T09:30:04", "QQQ", "qqq sleeve", "SELL", "605.0000", "33", "open_limit", "165.00"],
        ])

        assert replay.engine_pnl(tmp_path) == (-28.5, 165.0)
