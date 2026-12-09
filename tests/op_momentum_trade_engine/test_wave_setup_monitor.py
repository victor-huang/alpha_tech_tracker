import csv
import json
from datetime import date, datetime, time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import pytz

from alpha_tech_tracker.op_momentum_strategy import wave_setup_monitor as monitor_module
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.wave_risk_reward_backtest import TradeSimulator
from alpha_tech_tracker.op_momentum_strategy.reversal_watch import ReversalSignal
from alpha_tech_tracker.op_momentum_strategy.wave_setup_monitor import (
    FiveMinAggregator,
    LiveTrade,
    WaveSetupMonitor,
    build_setup_spec,
    evaluate_setup,
    generate_config,
    is_trading_day,
    load_config,
    open_overnight_tickers,
    parse_args,
    previous_trading_day,
    session_close,
)

ET = pytz.timezone("America/New_York")
SESSION = date(2026, 10, 6)
FIXTURES = Path(__file__).parent / "fixtures"


def _ts(text):
    return ET.localize(datetime.strptime(text, "%Y-%m-%d %H:%M"))


def _bar(text, o, h, l, c):
    return {"time": _ts(text), "open": o, "high": h, "low": l, "close": c}


class TestBuildSetupSpec:
    def test_box_label_keeps_only_its_signal_groups(self):
        spec = build_setup_spec("box break")

        assert spec.groups == frozenset({"narrow-box break", "wide-box break"})
        assert (spec.exit_mode, spec.params.box_signals) == ("target", True)

    def test_drive_long_uses_its_setup_options(self):
        spec = build_setup_spec("drive long")

        assert (spec.params.opening_drive, spec.params.box_signals, spec.exit_mode) == ("long", False, "eod")
        assert spec.groups is None

    def test_overnight_setup_is_flagged(self):
        assert build_setup_spec("overnight ma200").overnight

    def test_unknown_setup_is_an_error(self):
        with pytest.raises(ValueError):
            build_setup_spec("moon shot")


class TestGenerateConfig:
    def _report(self, tmp_path, rows):
        with (tmp_path / "trades.csv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["ticker", "setup", "exit", "net_pct", "entry_time"])
            writer.writeheader()
            writer.writerows([dict({"entry_time": "2026-09-01 10:00:00-04:00"}, **row) for row in rows])
        return tmp_path

    def test_types_limit_the_setups(self, tmp_path):
        report = self._report(tmp_path, [
            {"ticker": "AMD", "setup": "drive short", "exit": "eod", "net_pct": 9.0},
            {"ticker": "AMD", "setup": "drive long", "exit": "eod", "net_pct": 3.0},
        ])

        config = generate_config(report, ["AMD"], types=["long", "overnight"])

        assert [s["setup"] for s in config["tickers"]["AMD"]] == ["drive long"]
        assert config["types"] == ["long", "overnight"]

    def test_setups_need_the_minimum_trades(self, tmp_path):
        report = self._report(tmp_path, [
            {"ticker": "AMD", "setup": "bounce long", "exit": "target", "net_pct": 9.0},
            {"ticker": "AMD", "setup": "drive long", "exit": "eod", "net_pct": 1.0},
            {"ticker": "AMD", "setup": "drive long", "exit": "eod", "net_pct": 1.0},
        ])

        config = generate_config(report, ["AMD"], min_trades=2)

        assert [s["setup"] for s in config["tickers"]["AMD"]] == ["drive long"]

    def test_lookback_ranks_only_the_last_sessions(self, tmp_path):
        report = self._report(tmp_path, [
            {"ticker": "AMD", "setup": "bounce long", "exit": "target", "net_pct": 9.0,
             "entry_time": "2026-08-03 10:00:00-04:00"},
            {"ticker": "AMD", "setup": "drive long", "exit": "eod", "net_pct": 1.0,
             "entry_time": "2026-09-01 09:30:00-04:00"},
        ])

        config = generate_config(report, ["AMD"], lookback_sessions=1)

        assert [s["setup"] for s in config["tickers"]["AMD"]] == ["drive long"]
        assert config["window"] == "2026-09-01..2026-09-01"

    def test_picks_each_tickers_best_setups_one_per_family(self, tmp_path):
        report = self._report(tmp_path, [
            {"ticker": "AMD", "setup": "overnight always", "exit": "next open", "net_pct": 9.0},
            {"ticker": "AMD", "setup": "overnight ma200", "exit": "next open", "net_pct": 8.0},
            {"ticker": "AMD", "setup": "drive long", "exit": "eod", "net_pct": 3.0},
            {"ticker": "AMD", "setup": "drive long", "exit": "target", "net_pct": 50.0},
            {"ticker": "AMD", "setup": "bounce long", "exit": "target", "net_pct": -1.0},
        ])

        config = generate_config(report, ["AMD"], top_n=3)

        assert [s["setup"] for s in config["tickers"]["AMD"]] == ["overnight always", "drive long"]

    def test_ticker_missing_from_the_report_is_an_error(self, tmp_path):
        report = self._report(tmp_path, [{"ticker": "AMD", "setup": "drive long", "exit": "eod", "net_pct": 1.0}])

        with pytest.raises(ValueError, match="META"):
            generate_config(report, ["AMD", "META"])

    def test_config_round_trips_through_load_config(self, tmp_path):
        path = tmp_path / "config.json"
        path.write_text(json.dumps({"tickers": {"AMD": [{"setup": "drive long"}, "pullback long C1"]}}))

        setups = load_config(path)

        assert [s.name for s in setups["AMD"]] == ["drive long", "pullback long C1"]


class TestFiveMinAggregator:
    def _collect(self):
        emitted = []
        return emitted, FiveMinAggregator(lambda ticker, bar: emitted.append((ticker, bar)))

    def test_emits_when_the_fifth_minute_arrives(self):
        emitted, aggregator = self._collect()
        for minute, price in enumerate([10.0, 11.0, 9.0, 10.5, 10.2]):
            aggregator.add("AMD", _ts(f"2026-10-06 09:3{minute}"), price, price + 0.1, price - 0.1, price)

        assert len(emitted) == 1
        bar = emitted[0][1]
        assert (bar["time"], bar["open"], bar["high"], bar["low"], bar["close"], bar["minutes"]) == (
            _ts("2026-10-06 09:30"), 10.0, 11.1, 8.9, 10.2, 5)

    def test_emits_an_incomplete_period_when_the_next_one_starts(self):
        emitted, aggregator = self._collect()
        aggregator.add("AMD", _ts("2026-10-06 09:31"), 10.0, 10.0, 10.0, 10.0)
        aggregator.add("AMD", _ts("2026-10-06 09:36"), 11.0, 11.0, 11.0, 11.0)

        assert [(b["time"], b["minutes"]) for _, b in emitted] == [(_ts("2026-10-06 09:30"), 1)]

    def test_flushes_a_period_after_the_grace(self):
        emitted, aggregator = self._collect()
        aggregator.add("AMD", _ts("2026-10-06 09:31"), 10.0, 10.0, 10.0, 10.0)

        aggregator.flush_due(_ts("2026-10-06 09:35"))
        assert emitted == []
        aggregator.flush_due(ET.localize(datetime(2026, 10, 6, 9, 35, 21)))
        assert len(emitted) == 1


class TestLiveTradeMatchesBacktest:
    @pytest.mark.parametrize("exit_mode", ["target", "target-trail", "giveback", "eod"])
    @pytest.mark.parametrize("side", [1, -1])
    def test_same_exit_as_the_trade_simulator(self, exit_mode, side):
        rng = np.random.default_rng(7 + side)
        for _ in range(40):
            closes = 100 + np.cumsum(rng.normal(0, 0.4, 20))
            opens = np.r_[closes[0], closes[:-1]]
            highs = np.maximum(opens, closes) + rng.uniform(0, 0.3, 20)
            lows = np.minimum(opens, closes) - rng.uniform(0, 0.3, 20)
            index = pd.date_range(_ts("2026-10-06 14:20"), periods=20, freq="5min")
            bars = pd.DataFrame({"open": opens, "high": highs, "low": lows, "close": closes}, index=index)
            entry = closes[0]
            stop, target = (entry - 0.6, entry + 0.8) if side == 1 else (entry + 0.6, entry - 0.8)
            signal = {"time": index[0], "signal": "breakout" if side == 1 else "breakdown", "gap": False,
                      "box_mode": "breakout", "reverses": None, "regime": "up",
                      "risk_reward": {"stop": stop, "target": target, "risk": 0.6}}
            expected = TradeSimulator(bars).run(signal, exit_mode)

            trade = LiveTrade(ticker="X", setup="s", exit_mode=exit_mode, entry_time=index[0], side=side,
                              entry=entry, stop=stop, target=target, risk=0.6, last_bar=index[0])
            for stamp, row in bars.iloc[1:].iterrows():
                outcome = trade.on_bar({"time": stamp, **{k: float(row[k]) for k in ("open", "high", "low", "close")}})
                if outcome:
                    break
            if trade.status == "open":
                trade.close_at(index[-1], closes[-1], "eod")

            assert (trade.outcome, trade.exit_time, trade.exit_price) == pytest.approx(
                (expected["outcome"], expected["exit_time"], expected["exit"]))


class TestLiveTradeState:
    def test_numpy_values_save_as_plain_json(self):
        trade = LiveTrade(ticker="AMD", setup="pullback long", exit_mode="target-trail", entry_time=_ts(
            "2026-10-06 10:00"), side=1, entry=np.float64(100.0), stop=99.0, target=101.0, risk=1.0,
            last_bar=_ts("2026-10-06 10:00"))
        trade.on_bar({"time": _ts("2026-10-06 10:05"), "open": np.float64(100.0), "high": np.float64(101.5),
                      "low": np.float64(99.8), "close": np.float64(101.2)})

        restored = LiveTrade.from_dict(json.loads(json.dumps(trade.to_dict())))

        assert (restored.target_reached, restored.peak, restored.last_bar) == (True, 101.2, _ts("2026-10-06 10:05"))


class TestEvaluateSetup:
    def test_keeps_only_signals_on_the_bar_and_in_the_setups_groups(self, mocker):
        bar_time = _ts("2026-10-06 10:00")
        rr = {"stop": 99.0, "target": 102.0, "risk": 1.0, "rr": 2.0}
        signals = [
            {"time": bar_time, "signal": "breakout", "gap": False, "box_mode": "breakout", "reverses": None,
             "price": 100.0, "risk_reward": rr},
            {"time": bar_time, "signal": "fade_long", "gap": False, "box_mode": "reversion", "reverses": None,
             "price": 100.0, "risk_reward": rr},
            {"time": _ts("2026-10-06 09:55"), "signal": "breakout", "gap": False, "box_mode": "breakout",
             "reverses": None, "price": 100.0, "risk_reward": rr},
        ]
        mocker.patch.object(monitor_module, "analyze_bars", return_value={"signals": signals})

        fired = evaluate_setup(("AMD", build_setup_spec("box break"), None, None, bar_time))

        assert [(f["signal"], f["time"]) for f in fired] == [("breakout", bar_time)]


class FakeClient:
    def __init__(self, history):
        self.history = history
        self.subscribed = None

    def warmup(self, tickers, start, end):
        return {t: self.history.get(t, pd.DataFrame()) for t in tickers}

    def fetch_bars(self, tickers, start, end):
        return {}

    def subscribe_bars(self, callback, *tickers):
        self.subscribed = tickers

    def start(self):
        pass

    def stop(self):
        pass

    def reconnect(self):
        pass


def _history(day_closes):
    """Capitalised 5-min bars: one bar per (timestamp text, close)."""
    index = pd.DatetimeIndex([_ts(t) for t, _ in day_closes])
    closes = [c for _, c in day_closes]
    return pd.DataFrame({"Open": closes, "High": closes, "Low": closes, "Close": closes, "Volume": 1.0}, index=index)


class _Clock:
    def __init__(self, text):
        self.value = _ts(text)

    def __call__(self):
        return self.value

    def set(self, text):
        self.value = _ts(text)


def _monitor(tmp_path, setups, clock, history=None, releases=None, closes=None, **kwargs):
    alerts = []
    monitor = WaveSetupMonitor(
        {t: [build_setup_spec(s) for s in names] for t, names in setups.items()},
        FakeClient(history or {}), state_file=tmp_path / "state.json", alerts_dir=tmp_path,
        notify=alerts.append, now=clock, releases_loader=lambda t: (releases or {}).get(t, []),
        daily_closes_loader=lambda tickers, session: closes or {}, **kwargs)
    return monitor, alerts


class TestMonitorSignals:
    def test_signal_opens_a_trade_and_alerts_buy(self, tmp_path, mocker):
        clock = _Clock("2026-10-06 09:20")
        monitor, alerts = _monitor(tmp_path, {"AMD": ["drive long"]}, clock)
        monitor.prepare()
        signal = {"ticker": "AMD", "setup": "drive long", "signal": "drive_long", "time": _ts("2026-10-06 09:30"),
                  "price": 101.0, "stop": 100.0, "target": 103.0, "risk": 1.0, "rr": 2.0}
        mocker.patch.object(monitor_module, "evaluate_setup", return_value=[signal])

        clock.set("2026-10-06 09:35")
        monitor._on_five_min_bar("AMD", _bar("2026-10-06 09:30", 100.0, 101.2, 100.0, 101.0))

        assert alerts == ["[wave] BUY AMD | drive long | ~101.00 (09:30 bar close) | stop 100.00 | "
                          "hold to the close (stop only)"]
        assert monitor.trades[0].status == "open"

    def test_same_signal_is_not_alerted_twice(self, tmp_path, mocker):
        clock = _Clock("2026-10-06 09:35")
        monitor, alerts = _monitor(tmp_path, {"AMD": ["drive long"]}, clock)
        monitor.prepare()
        signal = {"ticker": "AMD", "setup": "drive long", "signal": "drive_long", "time": _ts("2026-10-06 09:30"),
                  "price": 101.0, "stop": 100.0, "target": 103.0, "risk": 1.0, "rr": 2.0}
        mocker.patch.object(monitor_module, "evaluate_setup", return_value=[signal])

        monitor._submit_evaluations("AMD", signal["time"])
        monitor._submit_evaluations("AMD", signal["time"])

        assert len(alerts) == 1

    def test_stop_hit_alerts_sell(self, tmp_path):
        clock = _Clock("2026-10-06 10:00")
        monitor, alerts = _monitor(tmp_path, {"AMD": ["drive long"]}, clock)
        monitor.prepare()
        monitor.trades.append(LiveTrade(ticker="AMD", setup="drive long", exit_mode="eod", entry_time=_ts(
            "2026-10-06 09:30"), side=1, entry=101.0, stop=100.0, target=103.0, risk=1.0,
            last_bar=_ts("2026-10-06 09:30")))

        monitor._update_trades("AMD", _bar("2026-10-06 09:35", 100.5, 100.6, 99.5, 99.8))

        assert alerts == ["[wave] SELL AMD | drive long | stop hit on the 09:35 bar @ 100.00 | -0.99%"]

    def test_no_entries_from_the_close_decision_bar_on(self, tmp_path, mocker):
        clock = _Clock("2026-10-06 15:50")
        monitor, _ = _monitor(tmp_path, {"AMD": ["drive long"]}, clock)
        monitor.prepare()
        evaluate = mocker.patch.object(monitor, "_submit_evaluations")

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 15:45", 100.0, 100.0, 100.0, 100.0))

        evaluate.assert_not_called()


def _amd_history(until):
    """AMD 5-min bars for 2026-08-31 and 2026-09-01 before `until`, as the market data client returns them."""
    frame = pd.read_csv(FIXTURES / "amd_5min_2026-09-01.csv", index_col="time")
    frame.index = pd.to_datetime(frame.index, utc=True).tz_convert(ET)
    return frame[frame.index < _ts(until)].rename(columns=str.capitalize)


def _amd_bar(text):
    frame = pd.read_csv(FIXTURES / "amd_5min_2026-09-01.csv", index_col="time")
    frame.index = pd.to_datetime(frame.index, utc=True).tz_convert(ET)
    return {"time": _ts(text), **frame.loc[_ts(text)].to_dict()}


def _reversal(text, side="bottom"):
    return ReversalSignal(ticker="AMD", time=_ts(text), side=side, pattern="push", price=100.0, extreme=99.5,
                          move_bars=3.2)


class TestReversalAlerts:
    def test_patterns_on_one_bar_send_one_alert(self, tmp_path):
        clock = _Clock("2026-09-01 10:30")
        monitor, alerts = _monitor(tmp_path, {"AMD": []}, clock, history={"AMD": _amd_history("2026-09-01 10:30")})
        monitor.prepare()

        clock.set("2026-09-01 10:35")
        monitor._on_five_min_bar("AMD", _amd_bar("2026-09-01 10:30"))

        assert alerts == ["[wave] LOW? AMD | piercing + push | ~454.10 (10:30 bar close) | wave down 5.5 avg bars, "
                          "low 452.30"]

    def test_alert_is_logged_to_the_csv(self, tmp_path):
        clock = _Clock("2026-09-01 10:30")
        monitor, _ = _monitor(tmp_path, {"AMD": []}, clock, history={"AMD": _amd_history("2026-09-01 10:30")})
        monitor.prepare()

        monitor._on_five_min_bar("AMD", _amd_bar("2026-09-01 10:30"))

        with (tmp_path / "wave_setup_alerts_2026-09-01.csv").open() as handle:
            row = list(csv.DictReader(handle))[-1]
        assert (row["ticker"], row["setup"], row["action"], row["price"]) == (
            "AMD", "reversal piercing + push", "LOW?", "454.095")

    def test_warm_up_bars_alert_nothing(self, tmp_path):
        clock = _Clock("2026-09-01 10:40")
        monitor, alerts = _monitor(tmp_path, {"AMD": []}, clock, history={"AMD": _amd_history("2026-09-01 10:40")})

        monitor.prepare()

        assert alerts == []

    def test_restart_does_not_repeat_an_alert(self, tmp_path):
        clock = _Clock("2026-09-01 10:30")
        first, _ = _monitor(tmp_path, {"AMD": []}, clock, history={"AMD": _amd_history("2026-09-01 10:30")})
        first.prepare()
        first._on_five_min_bar("AMD", _amd_bar("2026-09-01 10:30"))
        restarted, alerts = _monitor(tmp_path, {"AMD": []}, clock, history={"AMD": _amd_history("2026-09-01 10:30")})
        restarted.prepare()

        restarted._on_five_min_bar("AMD", _amd_bar("2026-09-01 10:30"))

        assert alerts == []

    def test_turned_off_alerts_nothing(self, tmp_path):
        clock = _Clock("2026-09-01 10:30")
        monitor, alerts = _monitor(tmp_path, {"AMD": []}, clock, history={"AMD": _amd_history("2026-09-01 10:30")},
                                   reversal_patterns=[])
        monitor.prepare()

        monitor._on_five_min_bar("AMD", _amd_bar("2026-09-01 10:30"))

        assert alerts == []

    def test_no_alert_on_the_sessions_last_bar(self, tmp_path, mocker):
        clock = _Clock("2026-09-01 15:55")
        monitor, alerts = _monitor(tmp_path, {"AMD": []}, clock, history={"AMD": _amd_history("2026-09-01 15:55")})
        monitor.prepare()
        mocker.patch.object(monitor.reversal_watches["AMD"], "update", return_value=[_reversal("2026-09-01 15:55")])

        monitor._on_five_min_bar("AMD", _bar("2026-09-01 15:55", 100.0, 100.2, 99.8, 100.0))

        assert alerts == []
        assert monitor.alerted == set()

    def test_no_alert_on_an_early_close_days_last_bar(self, tmp_path, mocker):
        clock = _Clock("2026-11-27 12:55")
        monitor, alerts = _monitor(tmp_path, {"AMD": []}, clock)
        monitor.prepare()
        mocker.patch.object(monitor.reversal_watches["AMD"], "update", return_value=[_reversal("2026-11-27 12:55")])

        monitor._on_five_min_bar("AMD", _bar("2026-11-27 12:55", 100.0, 100.2, 99.8, 100.0))

        assert alerts == []

    def test_a_low_and_a_high_on_one_bar_send_two_alerts(self, tmp_path, mocker):
        clock = _Clock("2026-09-01 11:00")
        monitor, alerts = _monitor(tmp_path, {"AMD": []}, clock)
        monitor.prepare()
        mocker.patch.object(monitor.reversal_watches["AMD"], "update", return_value=[
            _reversal("2026-09-01 11:00", "bottom"), _reversal("2026-09-01 11:00", "top")])

        monitor._on_five_min_bar("AMD", _bar("2026-09-01 11:00", 100.0, 100.2, 99.8, 100.0))

        assert [a.split(" | ")[0] for a in alerts] == ["[wave] LOW? AMD", "[wave] HIGH? AMD"]

    def test_watch_error_does_not_block_the_setups(self, tmp_path, mocker):
        clock = _Clock("2026-09-01 11:00")
        monitor, alerts = _monitor(tmp_path, {"AMD": ["drive long"]}, clock)
        monitor.prepare()
        mocker.patch.object(monitor.reversal_watches["AMD"], "update", side_effect=ZeroDivisionError)
        evaluate = mocker.patch.object(monitor, "_submit_evaluations")

        monitor._on_five_min_bar("AMD", _bar("2026-09-01 11:00", 100.0, 100.2, 99.8, 100.0))

        evaluate.assert_called_once()
        assert alerts == []

    def test_watch_rebuild_error_turns_off_its_alerts(self, tmp_path, mocker):
        clock = _Clock("2026-09-01 11:00")
        mocker.patch.object(monitor_module.ReversalWatch, "from_bars", side_effect=ValueError)
        monitor, _ = _monitor(tmp_path, {"AMD": []}, clock)

        monitor.prepare()

        assert monitor.reversal_watches == {}

    def test_no_alert_until_a_delayed_feed_gap_is_backfilled(self, tmp_path, mocker):
        clock = _Clock("2026-09-01 11:00")
        monitor, alerts = _monitor(tmp_path, {"AMD": []}, clock)
        monitor.prepare()
        monitor.backfill = (_ts("2026-09-01 10:30"), _ts("2026-09-01 10:46"))
        mocker.patch.object(monitor.reversal_watches["AMD"], "update", return_value=[_reversal("2026-09-01 11:00")])

        monitor._on_five_min_bar("AMD", _bar("2026-09-01 11:00", 100.0, 100.2, 99.8, 100.0))

        assert alerts == []

    def test_out_of_order_bar_rebuilds_the_watch_silently(self, tmp_path, mocker):
        clock = _Clock("2026-09-01 10:40")
        monitor, alerts = _monitor(tmp_path, {"AMD": []}, clock, history={"AMD": _amd_history("2026-09-01 10:40")})
        monitor.prepare()
        monitor.bars["AMD"] = monitor.bars["AMD"].drop(_ts("2026-09-01 10:30"))
        stale = monitor.reversal_watches["AMD"]

        monitor._on_five_min_bar("AMD", _amd_bar("2026-09-01 10:30"))

        assert alerts == []
        assert monitor.reversal_watches["AMD"] is not stale

    def test_backfilled_bars_reach_the_watch(self, tmp_path):
        clock = _Clock("2026-10-06 11:16")
        monitor, _ = _monitor(tmp_path, {"AMD": []}, clock, history={"AMD": _history([("2026-10-06 10:35", 100.0)])})
        monitor.prepare()
        monitor.client.fetch_bars = lambda tickers, start, end: {"AMD": _history([("2026-10-06 10:40", 101.0)])}
        monitor.backfill = (_ts("2026-10-06 10:40"), _ts("2026-10-06 10:45"))

        monitor._run_backfill(clock())

        assert monitor.reversal_watches["AMD"].last_time == _ts("2026-10-06 10:40")

    def test_backfill_replay_alerts_nothing_and_later_bars_still_alert(self, tmp_path):
        clock = _Clock("2026-09-01 10:30")
        history = _amd_history("2026-09-01 10:30")
        monitor, alerts = _monitor(tmp_path, {"AMD": []}, clock,
                                   history={"AMD": history[history.index < _ts("2026-09-01 10:00")]})
        monitor.prepare()
        gap = history[history.index >= _ts("2026-09-01 10:00")]
        monitor.client.fetch_bars = lambda tickers, start, end: {"AMD": gap}
        monitor.backfill = (_ts("2026-09-01 10:00"), _ts("2026-09-01 10:14"))
        monitor._run_backfill(clock())

        monitor._on_five_min_bar("AMD", _amd_bar("2026-09-01 10:30"))

        assert len(alerts) == 1 and alerts[0].startswith("[wave] LOW? AMD | piercing + push")


class TestSignalStatsAlert:
    def _monitor(self, tmp_path, mocker, **kwargs):
        clock = _Clock("2026-10-06 09:00")
        history = {"AMD": _history([("2026-10-05 15:55", 100.0)]), "META": _history([("2026-10-05 15:55", 50.0)])}
        return _monitor(tmp_path, {"AMD": ["drive long"]}, clock, history=history, **kwargs)

    def test_sends_the_stats_at_start(self, tmp_path, mocker):
        monitor, alerts = self._monitor(tmp_path, mocker, stats_tickers=["AMD", "META"],
                                        stats_daily_loader=lambda tickers, session: {})
        monitor.prepare()
        stats = mocker.patch.object(monitor_module, "signal_stats", return_value="signal stats ...")

        monitor.send_signal_stats()

        assert alerts == ["[wave] signal stats ..."]
        assert sorted(stats.call_args.args[0]) == ["AMD", "META"]

    def test_fetches_only_the_stats_tickers_it_does_not_monitor(self, tmp_path, mocker):
        monitor, _ = self._monitor(tmp_path, mocker, stats_tickers=["AMD", "META"],
                                   stats_daily_loader=lambda tickers, session: {})
        monitor.prepare()
        mocker.patch.object(monitor_module, "signal_stats", return_value="signal stats ...")
        warmup = mocker.spy(monitor.client, "warmup")

        monitor.send_signal_stats()

        assert warmup.call_args.args[0] == ["META"]
        assert warmup.call_args.args[2] == _ts("2026-10-05 16:00")

    def test_error_is_logged_not_raised(self, tmp_path, mocker):
        monitor, alerts = self._monitor(tmp_path, mocker, stats_tickers=["AMD"],
                                        stats_daily_loader=lambda tickers, session: {})
        monitor.prepare()
        mocker.patch.object(monitor_module, "signal_stats", side_effect=ValueError)

        monitor.send_signal_stats()

        assert alerts == []

    def test_missing_daily_closes_are_noted(self, tmp_path, mocker):
        def failing_loader(tickers, session):
            raise RuntimeError("no daily data")

        monitor, alerts = self._monitor(tmp_path, mocker, stats_tickers=["AMD"], stats_daily_loader=failing_loader)
        monitor.prepare()

        monitor.send_signal_stats()

        assert alerts[0].splitlines()[-1] == "overnight ma200: daily closes unavailable, no holds counted"

    def test_a_ticker_whose_history_fails_is_listed(self, tmp_path, mocker):
        monitor, alerts = self._monitor(tmp_path, mocker, stats_tickers=["AMD", "META"],
                                        stats_daily_loader=lambda tickers, session: {})
        monitor.prepare()
        mocker.patch.object(monitor.client, "warmup", side_effect=RuntimeError("TradeStation error"))

        monitor.send_signal_stats()

        assert alerts[0].splitlines()[-1] == "no data: META"

    def test_sent_once_per_session(self, tmp_path, mocker):
        monitor, alerts = self._monitor(tmp_path, mocker, stats_tickers=["AMD"],
                                        stats_daily_loader=lambda tickers, session: {})
        monitor.prepare()
        mocker.patch.object(monitor_module, "signal_stats", return_value="signal stats ...")
        monitor.send_signal_stats()
        restarted, restarted_alerts = self._monitor(tmp_path, mocker, stats_tickers=["AMD"],
                                                    stats_daily_loader=lambda tickers, session: {})
        restarted.prepare()

        restarted.send_signal_stats()

        assert (len(alerts), restarted_alerts) == (1, [])

    def test_history_requests_take_the_client_lock(self, tmp_path, mocker):
        monitor, _ = self._monitor(tmp_path, mocker, stats_tickers=["AMD", "META"],
                                   stats_daily_loader=lambda tickers, session: {})
        monitor.prepare()
        mocker.patch.object(monitor_module, "signal_stats", return_value="signal stats ...")
        held = []
        monitor.client.warmup = lambda tickers, start, end: held.append(monitor.client_lock.locked()) or {}

        monitor.send_signal_stats()

        assert held == [True]

    def test_earnings_windows_reach_the_stats(self, tmp_path, mocker):
        release = ET.localize(datetime(2026, 10, 5, 16, 5))
        monitor, _ = self._monitor(tmp_path, mocker, stats_tickers=["AMD"], releases={"AMD": [release]},
                                   stats_daily_loader=lambda tickers, session: {})
        monitor.prepare()
        stats = mocker.patch.object(monitor_module, "signal_stats", return_value="signal stats ...")

        monitor.send_signal_stats()

        assert date(2026, 10, 5) in stats.call_args.args[2]["AMD"]["eve"]

    def test_end_to_end_message(self, tmp_path, mocker):
        monitor, alerts = self._monitor(tmp_path, mocker, stats_tickers=["AMD"],
                                        stats_daily_loader=lambda tickers, session: {})
        monitor.prepare()

        monitor.send_signal_stats()

        assert alerts[0].splitlines()[0] == "[wave] signal stats, last 1 session (10-05 to 10-05), 1 ticker:"

    def test_run_starts_the_stats_thread(self, tmp_path, mocker):
        clock = _Clock("2026-10-06 16:10")
        monitor, _ = _monitor(tmp_path, {"AMD": []}, clock, stats_tickers=["AMD"])
        mocker.patch.object(monitor, "prepare")
        mocker.patch.object(monitor, "start_stream")
        mocker.patch.object(monitor, "finish")
        thread = mocker.patch.object(monitor_module.threading, "Thread")

        monitor.run()

        assert thread.call_args.kwargs["target"] == monitor.send_signal_stats
        thread.return_value.start.assert_called_once()


class TestLoadDailyCloseSeries:
    def test_closes_before_the_session_by_date(self, mocker):
        daily = pd.DataFrame({"close": [10.0, 11.0, 12.0]},
                             index=pd.to_datetime(["2026-10-02", "2026-10-05", "2026-10-06"]))
        mocker.patch.object(monitor_module, "fetch_daily_bars", return_value={"AMD": daily})

        closes = monitor_module._load_daily_close_series(["AMD", "META"], date(2026, 10, 6))

        assert closes["AMD"].to_dict() == {date(2026, 10, 2): 10.0, date(2026, 10, 5): 11.0}
        assert closes["META"].empty


class TestLoadDailyBars:
    def test_highs_and_closes_before_the_session(self, mocker):
        daily = pd.DataFrame({"High": [10.5, 11.5, 12.5], "Close": [10.0, 11.0, 12.0]},
                             index=pd.to_datetime(["2026-10-02", "2026-10-05", "2026-10-06"]))
        mocker.patch.object(monitor_module, "fetch_daily_bars", return_value={"AMD": daily})

        bars = monitor_module._load_daily_bars(["AMD", "META"], date(2026, 10, 6))

        assert bars["AMD"].to_dict("index") == {date(2026, 10, 2): {"high": 10.5, "close": 10.0},
                                                date(2026, 10, 5): {"high": 11.5, "close": 11.0}}
        assert bars["META"].empty


class TestReversalAfterErrors:
    def test_watch_error_rebuilds_the_watch(self, tmp_path, mocker):
        clock = _Clock("2026-09-01 11:00")
        monitor, _ = _monitor(tmp_path, {"AMD": []}, clock)
        monitor.prepare()
        broken = monitor.reversal_watches["AMD"]
        mocker.patch.object(broken, "update", side_effect=ZeroDivisionError)

        monitor._on_five_min_bar("AMD", _bar("2026-09-01 11:00", 100.0, 100.2, 99.8, 100.0))

        assert monitor.reversal_watches["AMD"] is not broken

    def test_failed_backfill_pauses_reversal_alerts(self, tmp_path, mocker):
        clock = _Clock("2026-09-01 11:30")
        monitor, alerts = _monitor(tmp_path, {"AMD": []}, clock)
        monitor.prepare()
        mocker.patch.object(monitor.client, "fetch_bars", side_effect=RuntimeError("down"))
        monitor.backfill = (_ts("2026-09-01 10:30"), _ts("2026-09-01 10:46"))
        monitor._run_backfill(clock())
        mocker.patch.object(monitor.reversal_watches["AMD"], "update", return_value=[_reversal("2026-09-01 11:30")])

        monitor._on_five_min_bar("AMD", _bar("2026-09-01 11:30", 100.0, 100.2, 99.8, 100.0))

        assert alerts == []


QQQ_FALLING = {"QQQ": [100.0] * 49 + [90.0]}
QQQ_RISING = {"QQQ": [100.0] * 49 + [110.0]}
RETEST_ON = ("retest", "drive", "overnight")


class TestShortSetups:
    def _monitor(self, tmp_path, clock, closes=None, **kwargs):
        return _monitor(tmp_path, {"AMD": []}, clock, closes=QQQ_FALLING if closes is None else closes, **kwargs)

    def test_gate_on_when_qqq_is_below_its_50_day_ma(self, tmp_path):
        monitor, _ = self._monitor(tmp_path, _Clock("2026-10-06 09:00"))

        monitor.prepare()

        assert monitor.shorts_on
        assert monitor.short_gate_text == "short setups on: QQQ closed 90.00, below its 50-day MA 99.80"

    def test_no_drive_short_when_the_gate_is_off(self, tmp_path):
        monitor, alerts = self._monitor(tmp_path, _Clock("2026-10-06 09:35"), closes=QQQ_RISING)
        monitor.prepare()

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 09:30", 100.0, 101.0, 98.5, 99.0))

        assert alerts == []

    def test_red_first_bar_alerts_a_drive_short(self, tmp_path):
        monitor, alerts = self._monitor(tmp_path, _Clock("2026-10-06 09:35"))
        monitor.prepare()

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 09:30", 100.0, 101.0, 98.5, 99.0))

        assert alerts == ["[wave] SHORT AMD | short drive | ~99.00 (09:30 bar close) | stop 101.00 | cover at the close"]
        assert (monitor.trades[0].side, monitor.trades[0].stop) == (-1, 101.0)

    def test_re_entry_below_the_stop_out_level_after_a_stop(self, tmp_path):
        monitor, alerts = self._monitor(tmp_path, _Clock("2026-10-06 09:35"))
        monitor.prepare()
        monitor._on_five_min_bar("AMD", _bar("2026-10-06 09:30", 100.0, 101.0, 98.5, 99.0))
        monitor._on_five_min_bar("AMD", _bar("2026-10-06 09:35", 99.5, 101.5, 99.4, 101.2))

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 09:40", 101.2, 101.3, 100.2, 100.5))

        assert alerts[1].startswith("[wave] COVER AMD | short drive | stop hit on the 09:35 bar @ 101.00")
        assert alerts[2] == ("[wave] SHORT AMD | short drive re-entry | ~100.50 (09:40 bar close), back below the "
                             "stop-out level 101.00 | no stop | cover at the close")
        assert monitor.trades[-1].stop is None

    def test_only_one_re_entry(self, tmp_path):
        monitor, alerts = self._monitor(tmp_path, _Clock("2026-10-06 09:35"))
        monitor.prepare()
        for stamp, bar in (("09:30", (100.0, 101.0, 98.5, 99.0)), ("09:35", (99.5, 101.5, 99.4, 101.2)),
                           ("09:40", (101.2, 101.3, 100.2, 100.5)), ("09:45", (100.5, 100.6, 100.0, 100.2))):
            monitor._on_five_min_bar("AMD", _bar(f"2026-10-06 {stamp}", *bar))

        assert sum("re-entry" in a for a in alerts) == 1

    def test_no_re_entry_with_the_drive_short_re_entry_off(self, tmp_path):
        monitor, alerts = self._monitor(tmp_path, _Clock("2026-10-06 09:35"), drive_short_reentry=False)
        monitor.prepare()
        for stamp, bar in (("09:30", (100.0, 101.0, 98.5, 99.0)), ("09:35", (99.5, 101.5, 99.4, 101.2)),
                           ("09:40", (101.2, 101.3, 100.2, 100.5))):
            monitor._on_five_min_bar("AMD", _bar(f"2026-10-06 {stamp}", *bar))

        assert len(alerts) == 2
        assert alerts[1].startswith("[wave] COVER AMD | short drive | stop hit")

    def test_no_stop_short_holds_to_the_close(self, tmp_path):
        trade = LiveTrade(ticker="AMD", setup="short drive re-entry", exit_mode="eod", entry_time=_ts("2026-10-06 09:40"),
                          side=-1, entry=100.0, stop=None, target=None, risk=None, last_bar=_ts("2026-10-06 09:40"))

        assert trade.on_bar(_bar("2026-10-06 09:45", 100.0, 130.0, 99.0, 125.0)) is None

    def test_retest_fill_opens_a_short_with_its_stop(self, tmp_path, mocker):
        monitor, alerts = self._monitor(tmp_path, short_setups=RETEST_ON, clock=_Clock("2026-10-06 10:05"))
        monitor.prepare()
        mocker.patch.object(monitor.short_watches["AMD"], "update",
                            return_value=[{"kind": "entry", "fill": 109.5, "stop": 112.0, "stopped": False}])

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 10:05", 108.0, 109.8, 107.9, 109.0))

        assert alerts == ["[wave] SHORTED AMD | short retest | limit filled ~109.50 (10:05 bar) | stop 112.00 | cover "
                          "at the close"]
        assert (monitor.trades[0].setup, monitor.trades[0].entry) == ("short retest", 109.5)

    def test_retest_stopped_on_the_fill_bar(self, tmp_path, mocker):
        monitor, alerts = self._monitor(tmp_path, short_setups=RETEST_ON, clock=_Clock("2026-10-06 10:05"))
        monitor.prepare()
        mocker.patch.object(monitor.short_watches["AMD"], "update",
                            return_value=[{"kind": "entry", "fill": 109.5, "stop": 112.0, "stopped": True}])

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 10:05", 108.0, 112.5, 107.9, 112.0))

        assert alerts[1].startswith("[wave] COVER AMD | short retest | stop hit on the fill bar @ 112.00")
        assert monitor.trades[0].status == "closed"

    def test_new_lower_high_lowers_the_stop(self, tmp_path, mocker):
        monitor, alerts = self._monitor(tmp_path, short_setups=RETEST_ON, clock=_Clock("2026-10-06 10:30"))
        monitor.prepare()
        monitor.trades.append(LiveTrade(ticker="AMD", setup="short retest", exit_mode="eod", side=-1, entry=109.5,
                                        stop=112.0, target=None, entry_time=_ts("2026-10-06 10:05"),
                                        last_bar=_ts("2026-10-06 10:25")))
        mocker.patch.object(monitor.short_watches["AMD"], "update", return_value=[{"kind": "trail", "peak": 108.0}])

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 10:30", 107.0, 107.5, 106.5, 106.8))

        assert monitor.trades[0].stop == 108.0
        assert alerts == ["[wave] LOWER STOP AMD | short retest | stop 108.00 (new lower rally high)"]

    def test_armed_limit_is_alerted(self, tmp_path, mocker):
        monitor, alerts = self._monitor(tmp_path, short_setups=RETEST_ON, clock=_Clock("2026-10-06 10:00"))
        monitor.prepare()
        mocker.patch.object(monitor.short_watches["AMD"], "update",
                            return_value=[{"kind": "arm", "level": 109.5, "stop": 112.0}])

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 10:00", 108.0, 108.5, 107.0, 107.5))

        assert alerts == ["[wave] SHORT LIMIT AMD | short retest | sell limit 109.50 from the next bar | stop 112.00 "
                          "once filled | cancel at 15:00 or when replaced"]

    def test_overnight_short_at_the_close_and_cover_next_morning(self, tmp_path):
        clock = _Clock("2026-10-06 15:50")
        monitor, alerts = self._monitor(tmp_path, clock, history={"AMD": _history([("2026-10-06 15:45", 100.0)])})
        monitor.prepare()
        monitor.tick()
        assert alerts[-1] == "[wave] SHORT AMD | short overnight | at the close (MOC), ref 100.00 (15:45 bar) | cover at the next open"
        monitor.finish()

        clock.set("2026-10-07 09:00")
        nxt, next_alerts = self._monitor(tmp_path, clock)
        nxt.prepare()
        nxt.tick()
        clock.set("2026-10-07 09:25")
        nxt.tick()

        assert next_alerts[-1] == "[wave] COVER AMD | short overnight | at the open (MOO before 09:28), shorted 100.00 on 10-06"

    def test_overnight_short_skips_the_night_into_earnings(self, tmp_path):
        clock = _Clock("2026-10-06 15:50")
        release = ET.localize(datetime(2026, 10, 6, 16, 5))
        monitor, alerts = self._monitor(tmp_path, clock, history={"AMD": _history([("2026-10-06 15:45", 100.0)])},
                                        releases={"AMD": [release]})
        monitor.prepare()

        monitor.tick()

        assert alerts[-1] == "[wave] SKIP AMD | short overnight | earnings release before the next open"
        assert monitor.trades == []

    def test_retest_is_off_by_default(self, tmp_path):
        monitor, _ = self._monitor(tmp_path, _Clock("2026-10-06 10:00"))

        monitor.prepare()

        assert monitor.short_watches == {}

    def test_short_tickers_limit_the_shorts(self, tmp_path):
        monitor, alerts = self._monitor(tmp_path, _Clock("2026-10-06 09:35"), short_tickers=["QQQ"])
        monitor.prepare()

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 09:30", 100.0, 101.0, 98.5, 99.0))

        assert alerts == []


class TestShortReviewFixes:
    def test_gated_session_skips_the_long_overnight_hold(self, tmp_path):
        clock = _Clock("2026-10-06 15:50")
        monitor, alerts = _monitor(tmp_path, {"AMD": ["overnight always"]}, clock,
                                   history={"AMD": _history([("2026-10-06 15:45", 100.0)])},
                                   closes={**QQQ_FALLING, "AMD": [100.0] * 250})
        monitor.prepare()

        monitor.tick()

        assert alerts[0].startswith("[wave] SKIP AMD | overnight always | the overnight short is on today "
                                 "(overnight short on: QQQ")
        assert [t.setup for t in monitor.trades] == ["short overnight"]

    def test_gated_session_keeps_the_hold_when_the_overnight_short_is_off(self, tmp_path):
        clock = _Clock("2026-10-06 15:50")
        monitor, alerts = _monitor(tmp_path, {"AMD": ["overnight always"]}, clock,
                                   history={"AMD": _history([("2026-10-06 15:45", 100.0)])},
                                   closes={**QQQ_FALLING, "AMD": [100.0] * 250}, short_setups=("drive",))
        monitor.prepare()

        monitor.tick()

        assert monitor.shorts_on
        assert [t.setup for t in monitor.trades] == ["overnight always"]
        assert not any("SKIP" in a for a in alerts)

    def test_ungated_session_keeps_the_long_overnight_hold(self, tmp_path):
        clock = _Clock("2026-10-06 15:50")
        monitor, alerts = _monitor(tmp_path, {"AMD": ["overnight always"]}, clock,
                                   history={"AMD": _history([("2026-10-06 15:45", 100.0)])},
                                   closes={**QQQ_RISING, "AMD": [100.0] * 250})
        monitor.prepare()

        monitor.tick()

        assert [t.setup for t in monitor.trades] == ["overnight always"]

    def test_configured_drive_short_is_not_alerted_twice(self, tmp_path, mocker):
        mocker.patch.object(monitor_module, "evaluate_setup", return_value=[])
        monitor, alerts = _monitor(tmp_path, {"AMD": ["drive short"]}, _Clock("2026-10-06 09:35"), closes=QQQ_FALLING)
        monitor.prepare()

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 09:30", 100.0, 101.0, 98.5, 99.0))

        assert alerts == []

    def test_configured_drive_short_stop_out_gets_the_re_entry(self, tmp_path, mocker):
        mocker.patch.object(monitor_module, "evaluate_setup", return_value=[])
        monitor, alerts = _monitor(tmp_path, {"AMD": ["drive short"]}, _Clock("2026-10-06 09:40"), closes=QQQ_FALLING)
        monitor.prepare()
        config_trade = LiveTrade(ticker="AMD", setup="drive short", exit_mode="eod", side=-1, entry=99.0, stop=101.0,
                                 target=97.0, risk=2.0, entry_time=_ts("2026-10-06 09:30"), last_bar=_ts("2026-10-06 09:30"))
        config_trade.close_at(_ts("2026-10-06 09:35"), 101.0, "stop")
        monitor.trades.append(config_trade)

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 09:40", 101.2, 101.3, 100.2, 100.5))

        assert alerts == ["[wave] SHORT AMD | short drive re-entry | ~100.50 (09:40 bar close), back below the "
                          "stop-out level 101.00 | no stop | cover at the close"]

    def test_extra_tickers_get_no_reversal_watch(self, tmp_path):
        monitor, _ = _monitor(tmp_path, {"AMD": [], "QQQ": []}, _Clock("2026-10-06 09:00"), extra_tickers={"QQQ"})

        monitor.prepare()

        assert set(monitor.reversal_watches) == {"AMD"}

    def test_extra_tickers_are_left_out_of_the_signal_stats(self, tmp_path, mocker):
        monitor, _ = _monitor(tmp_path, {"AMD": [], "QQQ": []}, _Clock("2026-10-06 09:00"), extra_tickers={"QQQ"},
                              stats_tickers=["AMD"], stats_daily_loader=lambda tickers, session: {})
        monitor.prepare()
        stats = mocker.patch.object(monitor_module, "signal_stats", return_value="signal stats ...")

        monitor.send_signal_stats()

        assert stats.call_args.args[4] == ["AMD"]


QQQ_ABOVE_MA200_BELOW_MA50 = {"QQQ": [80.0] * 150 + [120.0] * 49 + [100.0]}


class TestOvernightShortGate:
    def _monitor(self, tmp_path, clock, closes, **kwargs):
        history = {"AMD": _history([("2026-10-06 15:45", 100.0)])}
        return _monitor(tmp_path, {"AMD": ["overnight always"]}, clock, history=history,
                        closes={**closes, "AMD": [100.0] * 250}, **kwargs)

    def test_defaults_to_the_short_gate(self, tmp_path):
        monitor, _ = self._monitor(tmp_path, _Clock("2026-10-06 09:00"), QQQ_FALLING)

        monitor.prepare()

        assert (monitor.overnight_short_gate, monitor.overnight_short_on) == ("qqq-ma50", True)

    def test_ma200_gate_keeps_the_overnight_short_off_above_the_200_day_ma(self, tmp_path):
        clock = _Clock("2026-10-06 15:50")
        monitor, alerts = self._monitor(tmp_path, clock, QQQ_ABOVE_MA200_BELOW_MA50, overnight_short_gate="qqq-ma200")
        monitor.prepare()

        monitor.tick()

        assert monitor.shorts_on
        assert [t.setup for t in monitor.trades] == ["overnight always"]
        assert alerts[0].startswith("[wave] BUY AMD | overnight always")

    def test_ma200_gate_turns_the_overnight_short_on_below_the_200_day_ma(self, tmp_path):
        monitor, _ = self._monitor(tmp_path, _Clock("2026-10-06 09:00"), {"QQQ": [120.0] * 199 + [100.0]},
                                   overnight_short_gate="qqq-ma200")

        monitor.prepare()

        assert monitor.overnight_short_text == "overnight short on: QQQ closed 100.00, below its 200-day MA 119.90"

    def test_drive_short_keeps_its_own_gate(self, tmp_path):
        monitor, alerts = self._monitor(tmp_path, _Clock("2026-10-06 09:35"), QQQ_ABOVE_MA200_BELOW_MA50,
                                        overnight_short_gate="qqq-ma200")
        monitor.prepare()

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 09:30", 100.0, 101.0, 98.5, 99.0))

        assert alerts[-1].startswith("[wave] SHORT AMD | short drive")


class TestOpenOvernightTickers:
    def test_tickers_with_open_or_pending_overnight_trades(self, tmp_path):
        state = tmp_path / "state.json"
        state.write_text(json.dumps({"trades": [
            {"ticker": "QQQ", "exit_mode": "next open", "status": "open"},
            {"ticker": "MRNA", "exit_mode": "next open", "status": "pending"},
            {"ticker": "AMD", "exit_mode": "next open", "status": "closed"},
            {"ticker": "SNDK", "exit_mode": "eod", "status": "open"}]}))

        assert open_overnight_tickers(state) == ["MRNA", "QQQ"]

    def test_missing_state_file(self, tmp_path):
        assert open_overnight_tickers(tmp_path / "none.json") == []


def _drive_long(entry_time="2026-10-06 09:30", entry=101.0, stop=100.0, **kwargs):
    return LiveTrade(ticker="AMD", setup="drive long", signal="drive_long", exit_mode="eod", side=1, entry=entry,
                     stop=stop, target=103.0, risk=entry - stop, entry_time=_ts(entry_time), last_bar=_ts(entry_time),
                     **kwargs)


class TestDriveTrail:
    def _monitor(self, tmp_path, clock, **kwargs):
        return _monitor(tmp_path, {"AMD": ["drive long"]}, clock, drive_trail=True, **kwargs)

    def test_new_higher_dip_raises_the_stop(self, tmp_path, mocker):
        mocker.patch.object(monitor_module, "evaluate_setup", return_value=[])
        monitor, alerts = self._monitor(tmp_path, _Clock("2026-10-06 10:30"))
        monitor.prepare()
        monitor.trades.append(_drive_long())
        mocker.patch.object(monitor.drive_trackers["AMD"], "turn", return_value=("up", 100.6))

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 10:30", 101.5, 102.0, 101.2, 101.8))

        assert monitor.trades[0].stop == 100.6
        assert alerts == ["[wave] RAISE STOP AMD | drive long | stop 100.60 (new higher dip low)"]

    def test_lower_dip_leaves_the_stop(self, tmp_path, mocker):
        mocker.patch.object(monitor_module, "evaluate_setup", return_value=[])
        monitor, alerts = self._monitor(tmp_path, _Clock("2026-10-06 10:30"))
        monitor.prepare()
        monitor.trades.append(_drive_long())
        mocker.patch.object(monitor.drive_trackers["AMD"], "turn", return_value=("up", 99.8))

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 10:30", 101.5, 102.0, 101.2, 101.8))

        assert (monitor.trades[0].stop, alerts) == (100.0, [])

    def test_stop_is_checked_before_it_is_raised(self, tmp_path, mocker):
        mocker.patch.object(monitor_module, "evaluate_setup", return_value=[])
        monitor, alerts = self._monitor(tmp_path, _Clock("2026-10-06 10:30"))
        monitor.prepare()
        monitor.trades.append(_drive_long())
        mocker.patch.object(monitor.drive_trackers["AMD"], "turn", return_value=("up", 100.6))

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 10:30", 100.4, 100.5, 99.9, 100.2))

        assert (monitor.trades[0].outcome, monitor.trades[0].exit_price) == ("stop", 100.0)
        assert not any("RAISE STOP" in a for a in alerts)

    def test_off_by_default(self, tmp_path):
        monitor, _ = _monitor(tmp_path, {"AMD": ["drive long"]}, _Clock("2026-10-06 09:00"))

        monitor.prepare()

        assert monitor.drive_trackers == {}


class TestDriveTrailCatchUp:
    def _restored(self, tmp_path, trade):
        (tmp_path / "state.json").write_text(json.dumps({"session": "2026-10-06", "alerted": [], "done": {},
                                                         "trades": [trade.to_dict()]}))

    def _history(self, lows):
        index = pd.DatetimeIndex([_ts(f"2026-10-06 {t}") for t in ("09:30", "09:35", "09:40")])
        return pd.DataFrame({"Open": [101.0, 101.5, 101.6], "High": [101.5, 102.0, 102.0], "Low": lows,
                             "Close": [101.0, 101.8, 101.7], "Volume": 1.0}, index=index)

    def test_restart_raises_the_restored_stop_once(self, tmp_path, mocker):
        mocker.patch.object(monitor_module, "evaluate_setup", return_value=[])
        mocker.patch.object(monitor_module.TurnTracker, "turn", side_effect=[None, ("up", 100.6), None])
        self._restored(tmp_path, _drive_long(entry_time="2026-10-06 09:30"))
        monitor, alerts = _monitor(tmp_path, {"AMD": ["drive long"]}, _Clock("2026-10-06 09:45"), drive_trail=True,
                                   history={"AMD": self._history([100.8, 101.0, 101.2])})

        monitor.prepare()

        assert monitor.trades[0].stop == 100.6
        assert alerts == ["[wave] RAISE STOP AMD | drive long | stop 100.60 (caught up after a restart)"]

    def test_restart_replay_checks_the_raised_stop_on_later_bars(self, tmp_path, mocker):
        mocker.patch.object(monitor_module, "evaluate_setup", return_value=[])
        mocker.patch.object(monitor_module.TurnTracker, "turn", side_effect=[None, ("up", 100.6), None])
        self._restored(tmp_path, _drive_long(entry_time="2026-10-06 09:30"))
        monitor, alerts = _monitor(tmp_path, {"AMD": ["drive long"]}, _Clock("2026-10-06 09:45"), drive_trail=True,
                                   history={"AMD": self._history([100.8, 100.5, 100.4])})

        monitor.prepare()

        assert (monitor.trades[0].outcome, monitor.trades[0].exit_price) == ("stop", 100.6)

    def test_out_of_order_bar_raises_missed_stops(self, tmp_path, mocker):
        mocker.patch.object(monitor_module, "evaluate_setup", return_value=[])
        monitor, alerts = _monitor(tmp_path, {"AMD": ["drive long"]}, _Clock("2026-10-06 09:45"), drive_trail=True,
                                   history={"AMD": self._history([100.8, 101.0, 101.2])})
        monitor.prepare()
        monitor.trades.append(_drive_long(entry_time="2026-10-06 09:30"))
        monitor.bars["AMD"] = monitor.bars["AMD"].drop(_ts("2026-10-06 09:35"))
        mocker.patch.object(monitor_module.TurnTracker, "turn", side_effect=[None, ("up", 100.6), None])

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 09:35", 101.5, 102.0, 101.0, 101.8))

        assert monitor.trades[0].stop == 100.6
        assert alerts == ["[wave] RAISE STOP AMD | drive long | stop 100.60 (caught up after a data gap)"]


class TestDriveReentry:
    def _monitor(self, tmp_path, clock, **kwargs):
        history = {"AMD": _history([("2026-10-06 09:30", 101.0), ("2026-10-06 09:35", 99.6),
                                    ("2026-10-06 09:40", 99.2)])}
        return _monitor(tmp_path, {"AMD": ["drive long"]}, clock, history=history, drive_reentry=True, **kwargs)

    def _stopped(self, exit_price=100.0):
        trade = _drive_long()
        trade.close_at(_ts("2026-10-06 09:35"), exit_price, "stop")
        return trade

    def test_buys_back_above_the_stop_out_level(self, tmp_path, mocker):
        mocker.patch.object(monitor_module, "evaluate_setup", return_value=[])
        monitor, alerts = self._monitor(tmp_path, _Clock("2026-10-06 09:45"))
        monitor.prepare()
        monitor.trades.append(self._stopped())

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 09:45", 99.6, 100.4, 99.5, 100.3))

        assert alerts == ["[wave] BUY AMD | drive long re-entry | ~100.30 (09:45 bar close), back above the stop-out "
                          "level 100.00 | stop 99.20 | hold to the close"]
        assert (monitor.trades[-1].side, monitor.trades[-1].stop) == (1, 99.2)

    def test_level_is_the_stop_not_a_gapped_fill(self, tmp_path, mocker):
        mocker.patch.object(monitor_module, "evaluate_setup", return_value=[])
        monitor, alerts = self._monitor(tmp_path, _Clock("2026-10-06 09:45"))
        monitor.prepare()
        monitor.trades.append(self._stopped(exit_price=99.0))

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 09:45", 99.6, 99.9, 99.5, 99.8))

        assert alerts == []

    def test_only_once(self, tmp_path, mocker):
        mocker.patch.object(monitor_module, "evaluate_setup", return_value=[])
        monitor, alerts = self._monitor(tmp_path, _Clock("2026-10-06 09:45"))
        monitor.prepare()
        monitor.trades.append(self._stopped())
        monitor._on_five_min_bar("AMD", _bar("2026-10-06 09:45", 99.6, 100.4, 99.5, 100.3))
        monitor.trades[-1].close_at(_ts("2026-10-06 09:50"), 99.2, "stop")

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 09:55", 99.4, 100.6, 99.3, 100.5))

        assert sum("re-entry" in a for a in alerts) == 1

    def test_not_after_1500(self, tmp_path, mocker):
        mocker.patch.object(monitor_module, "evaluate_setup", return_value=[])
        monitor, alerts = self._monitor(tmp_path, _Clock("2026-10-06 15:05"))
        monitor.prepare()
        monitor.trades.append(self._stopped())

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 15:00", 99.6, 100.4, 99.5, 100.3))

        assert alerts == []


class TestDriveOptionArguments:
    def test_off_by_default(self):
        args = parse_args(["run"])

        assert (args.drive_trail, args.drive_reentry) == (False, False)

    def test_turned_on(self):
        args = parse_args(["run", "--drive-trail", "--drive-reentry"])

        assert (args.drive_trail, args.drive_reentry) == (True, True)


class TestShortArguments:
    def test_all_three_by_default_with_the_qqq_gate(self):
        args = parse_args(["run"])

        assert (args.short_setups, args.short_gate, args.no_short_setups) == (["drive", "overnight"], "qqq-ma50", False)

    def test_drive_short_re_entry_is_on_by_default(self):
        assert parse_args(["run"]).no_drive_short_reentry is False

    def test_drive_short_re_entry_can_be_turned_off(self):
        assert parse_args(["run", "--no-drive-short-reentry"]).no_drive_short_reentry is True

    def test_retest_is_opt_in(self):
        assert parse_args(["run", "--short-setups", "retest", "drive"]).short_setups == ["retest", "drive"]

    def test_unknown_gate_is_rejected(self):
        with pytest.raises(SystemExit):
            parse_args(["run", "--short-gate", "vix"])

    def test_new_gates_are_accepted(self):
        args = parse_args(["run", "--short-gate", "qqq-ma50-down10", "--overnight-short-gate", "qqq-ma200"])

        assert (args.short_gate, args.overnight_short_gate) == ("qqq-ma50-down10", "qqq-ma200")

    def test_overnight_short_gate_defaults_to_none(self):
        assert parse_args(["run"]).overnight_short_gate is None


def _daily(closes):
    index = [date(2025, 1, 1) + pd.Timedelta(days=i) for i in range(len(closes))]
    return pd.DataFrame({"high": [c + 1.0 for c in closes], "close": closes}, index=index)


DAILY_RISING = _daily([100.0 + i for i in range(220)])
DAILY_FALLING = _daily([320.0 - i for i in range(220)])


def _daily_loader(daily):
    return lambda tickers, session: {t: daily[t] for t in tickers if t in daily}


class TestTrendFilters:
    def _monitor(self, tmp_path, clock, setups, daily, closes=None, **kwargs):
        return _monitor(tmp_path, setups, clock, closes=closes, trend_daily_loader=_daily_loader(daily), **kwargs)

    def test_off_by_default(self, tmp_path):
        monitor, alerts = _monitor(tmp_path, {"AMD": ["pullback long"]}, _Clock("2026-10-06 09:00"))

        monitor.prepare()

        assert (monitor.trend_blocked, alerts) == ({}, [])

    def test_pullback_long_is_not_evaluated_without_a_higher_high(self, tmp_path, mocker):
        monitor, _ = self._monitor(tmp_path, _Clock("2026-10-06 10:00"), {"AMD": ["pullback long", "drive long"]},
                                   {"AMD": DAILY_FALLING, "QQQ": DAILY_RISING}, trend_filters=["pullback"])
        monitor.prepare()
        evaluate = mocker.patch.object(monitor_module, "evaluate_setup", return_value=[])

        monitor._submit_evaluations("AMD", _ts("2026-10-06 09:55"))

        assert [call.args[0][1].name for call in evaluate.call_args_list] == ["drive long"]

    def test_pullback_long_is_evaluated_on_a_higher_high(self, tmp_path):
        monitor, _ = self._monitor(tmp_path, _Clock("2026-10-06 09:00"), {"AMD": ["pullback long"]},
                                   {"AMD": DAILY_RISING, "QQQ": DAILY_RISING}, trend_filters=["pullback"])

        monitor.prepare()

        assert monitor.trend_blocked == {}

    def test_start_up_alert_lists_what_is_off(self, tmp_path):
        monitor, alerts = self._monitor(tmp_path, _Clock("2026-10-06 09:00"), {"AMD": ["pullback long C1"]},
                                        {"AMD": DAILY_FALLING, "QQQ": DAILY_RISING},
                                        trend_filters=["pullback", "overnight"])

        monitor.prepare()

        assert alerts == ["[wave] trend filters | overnight holds on: QQQ 319.00, above its 200-day MA 219.50, +3.2% "
                          "over 10 sessions | AMD off: pullback long C1 (10-session high 111.00 vs 121.00 before)"]

    def test_overnight_hold_skipped_when_qqq_fails(self, tmp_path):
        history = {"AMD": _history([("2026-10-06 15:45", 102.0)])}
        clock = _Clock("2026-10-06 15:50")
        monitor, alerts = _monitor(tmp_path, {"AMD": ["overnight always"]}, clock, history,
                                   trend_filters=["overnight"],
                                   trend_daily_loader=_daily_loader({"QQQ": DAILY_FALLING}))
        monitor.prepare()

        monitor.tick()

        assert alerts[-1] == ("[wave] SKIP AMD | overnight always | trend filter: QQQ 101.00, below its 200-day MA "
                              "200.50, -9.0% over 10 sessions")
        assert monitor.trades == []

    def test_daily_bars_failure_turns_the_filtered_setups_off(self, tmp_path):
        def failing(tickers, session):
            raise RuntimeError("no data")

        monitor, _ = _monitor(tmp_path, {"AMD": ["pullback long"]}, _Clock("2026-10-06 09:00"),
                              trend_filters=["pullback"], trend_daily_loader=failing)

        monitor.prepare()

        assert monitor.trend_blocked == {"AMD": {"pullback long": "too little daily history"}}


class TestTrendFilterArguments:
    def test_none_by_default(self):
        assert parse_args(["run"]).trend_filters == []

    def test_choices(self):
        assert parse_args(["run", "--trend-filters", "pullback", "overnight"]).trend_filters == ["pullback", "overnight"]

    def test_drive_short_filter_was_removed(self):
        with pytest.raises(SystemExit):
            parse_args(["run", "--trend-filters", "drive-short"])


class TestReversalArguments:
    def test_all_patterns_by_default(self):
        args = parse_args(["run"])

        assert (args.reversal_patterns, args.no_reversal_alerts) == (["piercing", "push", "long_tail"], False)

    def test_chosen_patterns(self):
        assert parse_args(["run", "--reversal-patterns", "push", "piercing"]).reversal_patterns == ["push", "piercing"]

    def test_unknown_pattern_is_rejected(self):
        with pytest.raises(SystemExit):
            parse_args(["run", "--reversal-patterns", "engulfing"])


class TestSignalStatsArguments:
    def test_the_21_setup_tape_tickers_by_default(self):
        args = parse_args(["run"])

        assert (len(args.stats_tickers), args.no_signal_stats) == (21, False)

    def test_chosen_tickers(self):
        assert parse_args(["run", "--stats-tickers", "AMD", "META"]).stats_tickers == ["AMD", "META"]

    def test_turned_off(self):
        assert parse_args(["run", "--no-signal-stats"]).no_signal_stats


class TestMonitorClose:
    def test_close_alert_closes_intraday_trades_and_buys_the_overnight_hold(self, tmp_path):
        clock = _Clock("2026-10-06 15:50")
        history = {"AMD": _history([("2026-10-06 15:45", 102.0)])}
        monitor, alerts = _monitor(tmp_path, {"AMD": ["drive long", "overnight always"]}, clock, history)
        monitor.prepare()
        monitor.trades.append(LiveTrade(ticker="AMD", setup="drive long", exit_mode="eod", entry_time=_ts(
            "2026-10-06 09:30"), side=1, entry=101.0, stop=100.0, target=103.0, risk=1.0,
            last_bar=_ts("2026-10-06 15:45")))

        monitor.tick()

        assert alerts == [
            "[wave] SELL AMD | drive long | at the close (MOC) | +0.99% at 102.00",
            "[wave] BUY AMD | overnight always | at the close (MOC), ref 102.00 (15:45 bar) | sell at the next open",
        ]

    def test_waits_for_every_tickers_decision_bar(self, tmp_path):
        clock = _Clock("2026-10-06 15:50")
        history = {"AMD": _history([("2026-10-06 15:45", 102.0)]), "META": _history([("2026-10-06 15:40", 700.0)])}
        monitor, alerts = _monitor(tmp_path, {"AMD": ["overnight always"], "META": ["overnight always"]}, clock,
                                   history)
        monitor.prepare()

        monitor.tick()
        assert alerts == []
        clock.set("2026-10-06 15:51")
        monitor.tick()
        assert len(alerts) == 2

    def test_overnight_hold_skips_the_night_into_earnings(self, tmp_path):
        clock = _Clock("2026-10-06 15:50")
        history = {"AMD": _history([("2026-10-06 15:45", 102.0)])}
        monitor, alerts = _monitor(tmp_path, {"AMD": ["overnight always"]}, clock, history,
                                   releases={"AMD": [datetime(2026, 10, 6, 16, 0)]})
        monitor.prepare()

        monitor.tick()

        assert alerts == ["[wave] SKIP AMD | overnight always | earnings release before the next open"]
        assert monitor.trades == []

    def test_overnight_ma200_filter_blocks_below_the_average(self, tmp_path):
        clock = _Clock("2026-10-06 15:50")
        history = {"AMD": _history([("2026-10-06 15:45", 90.0)])}
        monitor, alerts = _monitor(tmp_path, {"AMD": ["overnight ma200"]}, clock, history,
                                   closes={"AMD": [100.0] * 210})
        monitor.prepare()

        monitor.tick()

        assert alerts == []

    def test_last_bar_sets_the_overnight_entry_and_closes_intraday(self, tmp_path):
        clock = _Clock("2026-10-06 16:00")
        monitor, _ = _monitor(tmp_path, {"AMD": ["overnight always"]}, clock)
        monitor.prepare()
        hold = LiveTrade(ticker="AMD", setup="overnight always", exit_mode="next open", entry_time=_ts(
            "2026-10-06 15:45"), side=1, entry=102.0, status="pending", last_bar=_ts("2026-10-06 15:45"))
        closing = LiveTrade(ticker="AMD", setup="drive long", exit_mode="eod", entry_time=_ts("2026-10-06 09:30"),
                            side=1, entry=101.0, stop=100.0, target=103.0, risk=1.0, status="closing",
                            last_bar=_ts("2026-10-06 15:45"))
        monitor.trades += [hold, closing]

        monitor._update_trades("AMD", _bar("2026-10-06 15:55", 102.0, 102.6, 101.9, 102.5))

        assert (hold.status, hold.entry) == ("open", 102.5)
        assert (closing.status, closing.exit_price, closing.outcome) == ("closed", 102.5, "close")


class TestMonitorNextMorning:
    def _hold(self):
        return LiveTrade(ticker="AMD", setup="overnight always", exit_mode="next open",
                         entry_time=_ts("2026-10-05 15:45"), side=1, entry=100.0, status="open",
                         last_bar=_ts("2026-10-05 15:55"))

    def test_restores_overnight_holds_and_alerts_sell_at_the_open(self, tmp_path):
        (tmp_path / "state.json").write_text(json.dumps({"session": "2026-10-05", "alerted": ["x"],
                                                         "trades": [self._hold().to_dict()]}))
        clock = _Clock("2026-10-06 09:25")
        monitor, alerts = _monitor(tmp_path, {"AMD": ["overnight always"]}, clock)
        monitor.prepare()

        monitor.tick()

        assert alerts == ["[wave] SELL AMD | overnight always | at the open (MOO before 09:28), bought 100.00 on 10-05"]
        assert monitor.alerted == set()

    def test_first_bar_closes_the_hold_at_the_open(self, tmp_path):
        (tmp_path / "state.json").write_text(json.dumps({"session": "2026-10-05", "trades": [self._hold().to_dict()]}))
        clock = _Clock("2026-10-06 09:35")
        monitor, _ = _monitor(tmp_path, {"AMD": ["overnight always"]}, clock)
        monitor.prepare()

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 09:30", 103.0, 104.0, 102.0, 103.5))

        hold = monitor.trades[0]
        assert (hold.status, hold.exit_price, hold.outcome) == ("closed", 103.0, "next open")
        assert hold.pnl_pct() == pytest.approx(3.0)

    def test_restart_mid_session_catches_up_and_keeps_alerted_keys(self, tmp_path):
        trade = LiveTrade(ticker="AMD", setup="drive long", exit_mode="eod", entry_time=_ts("2026-10-06 09:30"),
                          side=1, entry=101.0, stop=100.0, target=103.0, risk=1.0, last_bar=_ts("2026-10-06 09:30"))
        (tmp_path / "state.json").write_text(json.dumps({"session": "2026-10-06", "alerted": ["AMD|drive long|k"],
                                                         "trades": [trade.to_dict()]}))
        history = {"AMD": _history([("2026-10-06 09:30", 101.0), ("2026-10-06 09:35", 99.0), ("2026-10-06 09:40", 99.5)])}
        clock = _Clock("2026-10-06 09:42")
        monitor, _ = _monitor(tmp_path, {"AMD": ["drive long"]}, clock, history)

        monitor.prepare()

        assert (monitor.trades[0].status, monitor.trades[0].outcome) == ("closed", "stop")
        assert "AMD|drive long|k" in monitor.alerted
        assert monitor.bars["AMD"].index[-1] == _ts("2026-10-06 09:35")


class TestWarmup:
    def test_before_the_open_warms_up_to_the_previous_close(self, tmp_path, mocker):
        clock = _Clock("2026-10-06 09:00")
        monitor, _ = _monitor(tmp_path, {"AMD": ["drive long"]}, clock)
        warmup = mocker.spy(monitor.client, "warmup")

        monitor.prepare()

        assert warmup.call_args.args[2] == _ts("2026-10-05 16:00")

    def test_delayed_feed_warms_up_to_16_minutes_ago_and_backfills_later(self, tmp_path):
        clock = _Clock("2026-10-06 11:00")
        monitor, _ = _monitor(tmp_path, {"AMD": ["drive long"]}, clock)
        calls = []

        def warmup(tickers, start, end):
            calls.append(end)
            if end > _ts("2026-10-06 10:45"):
                raise RuntimeError("subscription does not permit querying recent SIP data")
            return {"AMD": _history([("2026-10-06 10:35", 100.0)])}

        monitor.client.warmup = warmup
        monitor.client.fetch_bars = lambda tickers, start, end: {
            "AMD": _history([("2026-10-06 10:40", 101.0), ("2026-10-06 10:50", 102.0)])}
        monitor.prepare()

        assert calls == [_ts("2026-10-06 11:00"), _ts("2026-10-06 10:44")]
        clock.set("2026-10-06 11:10")
        monitor.tick()
        assert len(monitor.bars["AMD"]) == 1
        clock.set("2026-10-06 11:16")
        monitor.tick()
        assert list(monitor.bars["AMD"]["close"]) == [100.0, 101.0, 102.0]
        assert monitor.backfill is None


class TestOnMinuteBar:
    def test_ignores_pre_market_and_other_tickers(self, tmp_path):
        clock = _Clock("2026-10-06 09:00")
        monitor, _ = _monitor(tmp_path, {"AMD": ["drive long"]}, clock)
        monitor.prepare()
        add = []
        monitor.aggregator.add = lambda *a: add.append(a)

        for symbol, stamp in (("AMD", "2026-10-06 09:10"), ("TSLA", "2026-10-06 09:31"), ("AMD", "2026-10-06 09:31")):
            monitor.on_minute_bar(SimpleNamespace(symbol=symbol, timestamp=_ts(stamp), open=1, high=1, low=1, close=1))

        assert [a[1] for a in add] == [_ts("2026-10-06 09:31")]
        assert monitor.last_minute_at is not None


class TestMarketCalendar:
    @pytest.mark.parametrize("day", [date(2027, 1, 18), date(2027, 2, 15), date(2026, 6, 19), date(2026, 11, 26)])
    def test_holidays_are_not_trading_days(self, day):
        assert not is_trading_day(day)

    def test_columbus_day_trades(self):
        assert is_trading_day(date(2026, 10, 12))

    def test_previous_trading_day_skips_the_weekend_and_mlk(self):
        assert previous_trading_day(date(2027, 1, 19)) == date(2027, 1, 15)

    @pytest.mark.parametrize("day, close", [
        (date(2026, 11, 27), time(13, 0)),
        (date(2026, 12, 24), time(13, 0)),
        (date(2025, 7, 3), time(13, 0)),
        (date(2026, 10, 6), time(16, 0)),
    ])
    def test_early_closes(self, day, close):
        assert session_close(day) == close


class TestEarlyCloseDay:
    def test_close_alert_moves_with_the_close_and_skips_the_overnight_hold(self, tmp_path):
        clock = _Clock("2026-11-27 12:50")
        history = {"AMD": _history([("2026-11-27 12:45", 102.0)])}
        monitor, alerts = _monitor(tmp_path, {"AMD": ["drive long", "overnight always"]}, clock, history)
        monitor.prepare()
        monitor.trades.append(LiveTrade(ticker="AMD", setup="drive long", exit_mode="eod", entry_time=_ts(
            "2026-11-27 09:30"), side=1, entry=101.0, stop=100.0, target=103.0, risk=1.0,
            last_bar=_ts("2026-11-27 12:45")))

        monitor.tick()

        assert alerts == ["[wave] SELL AMD | drive long | at the close (MOC) | +0.99% at 102.00"]
        assert (monitor.last_bar, monitor.session_end) == (time(12, 55), time(13, 5))


class TestDataOutage:
    def _started(self, tmp_path, clock):
        monitor, alerts = _monitor(tmp_path, {"AMD": ["drive long"]}, clock)
        monitor.prepare()
        monitor.start_stream()
        return monitor, alerts

    def test_alerts_once_when_data_stops_and_again_when_it_returns(self, tmp_path):
        clock = _Clock("2026-10-06 09:00")
        monitor, alerts = self._started(tmp_path, clock)

        for stamp in ("2026-10-06 09:34", "2026-10-06 09:35", "2026-10-06 09:40"):
            clock.set(stamp)
            monitor.tick()
        assert alerts == ["[wave] no market data since 09:30; no alerts until it returns (check the feed / data "
                          "subscription, see the log)"]

        clock.set("2026-10-06 09:41")
        monitor.on_minute_bar(SimpleNamespace(symbol="AMD", timestamp=_ts("2026-10-06 09:40"), open=1, high=1, low=1,
                                              close=1))
        assert alerts[-1].startswith("[wave] market data restored at 09:41 after a gap from 09:30")
        assert monitor.backfill == (_ts("2026-10-06 09:30"), _ts("2026-10-06 09:41"))

    def test_reconnects_at_most_every_timeout(self, tmp_path, mocker):
        clock = _Clock("2026-10-06 09:00")
        monitor, _ = self._started(tmp_path, clock)
        reconnect = mocker.spy(monitor.client, "reconnect")

        for stamp in ("2026-10-06 09:33", "2026-10-06 09:34", "2026-10-06 09:36"):
            clock.set(stamp)
            monitor.tick()

        assert reconnect.call_count == 2


class TestLateStart:
    def _hold(self):
        return LiveTrade(ticker="AMD", setup="overnight always", exit_mode="next open",
                         entry_time=_ts("2026-10-05 15:45"), side=1, entry=100.0, status="open",
                         last_bar=_ts("2026-10-05 15:55"))

    def test_sell_alert_after_the_open_says_now(self, tmp_path):
        (tmp_path / "state.json").write_text(json.dumps({"session": "2026-10-05", "trades": [self._hold().to_dict()]}))
        clock = _Clock("2026-10-06 11:00")
        monitor, alerts = _monitor(tmp_path, {"AMD": ["overnight always"]}, clock)
        monitor.prepare()

        monitor.tick()

        assert "SELL AMD | overnight always | now (monitor started after the open)" in alerts[0]

    def test_exit_on_a_later_first_bar_is_marked_late(self, tmp_path):
        (tmp_path / "state.json").write_text(json.dumps({"session": "2026-10-05", "trades": [self._hold().to_dict()]}))
        clock = _Clock("2026-10-06 11:05")
        monitor, _ = _monitor(tmp_path, {"AMD": ["overnight always"]}, clock)
        monitor.prepare()

        monitor._on_five_min_bar("AMD", _bar("2026-10-06 11:00", 104.0, 104.0, 104.0, 104.0))

        assert (monitor.trades[0].outcome, monitor.trades[0].exit_price) == ("late open", 104.0)


class TestFinish:
    def _open_drive(self, tmp_path, clock):
        monitor, alerts = _monitor(tmp_path, {"AMD": ["drive long"]}, clock,
                                   history={"AMD": _history([("2026-10-06 10:55", 102.0)])})
        monitor.prepare()
        monitor.trades.append(LiveTrade(ticker="AMD", setup="drive long", exit_mode="eod",
                                        entry_time=_ts("2026-10-06 09:30"), side=1, entry=101.0, stop=100.0,
                                        target=103.0, risk=1.0, status="open", last_bar=_ts("2026-10-06 09:30")))
        return monitor, alerts

    def test_a_stop_before_the_session_end_keeps_the_open_trades(self, tmp_path):
        monitor, _ = self._open_drive(tmp_path, _Clock("2026-10-06 11:00"))

        monitor.finish(session_over=False)

        saved = json.loads((tmp_path / "state.json").read_text())
        assert [t["status"] for t in saved["trades"]] == ["open"]

    def test_the_session_end_closes_the_open_trades(self, tmp_path):
        monitor, _ = self._open_drive(tmp_path, _Clock("2026-10-06 16:05"))

        monitor.finish()

        assert monitor.trades[0].status == "closed"

    def test_an_interrupted_run_only_saves_the_state(self, tmp_path, mocker):
        monitor, _ = _monitor(tmp_path, {"AMD": ["drive long"]}, _Clock("2026-10-06 11:00"))
        for name in ("prepare", "start_stream", "finish"):
            mocker.patch.object(monitor, name)
        mocker.patch.object(monitor, "tick", side_effect=KeyboardInterrupt)
        mocker.patch.object(monitor.feed, "stop")

        with pytest.raises(KeyboardInterrupt):
            monitor.run()

        monitor.finish.assert_called_once_with(False)

    def test_state_is_saved_when_the_summary_notification_fails(self, tmp_path):
        clock = _Clock("2026-10-06 16:05")
        monitor, _ = _monitor(tmp_path, {"AMD": ["overnight always"]}, clock)
        monitor.prepare()
        monitor.trades.append(LiveTrade(ticker="AMD", setup="overnight always", exit_mode="next open",
                                        entry_time=_ts("2026-10-06 15:45"), side=1, entry=100.0, status="open",
                                        last_bar=_ts("2026-10-06 15:55")))

        def broken(message):
            raise OSError("telegram down")

        monitor.notify = broken
        monitor.finish()

        saved = json.loads((tmp_path / "state.json").read_text())
        assert [t["setup"] for t in saved["trades"]] == ["overnight always"]

    def test_missing_daily_history_is_reported_at_start(self, tmp_path):
        clock = _Clock("2026-10-06 09:00")
        monitor, alerts = _monitor(tmp_path, {"AMD": ["overnight ma200"]}, clock, closes={"AMD": [100.0] * 50})

        monitor.prepare()

        assert alerts == ["[wave] overnight moving-average filter has too little daily history for AMD; their "
                          "filtered overnight holds will not fire today"]


class TestStartOnMacOS:
    def test_start_launches_a_detached_run_instead_of_forking(self, tmp_path, mocker):
        config = tmp_path / "config.json"
        config.write_text(json.dumps({"tickers": {"AMD": ["drive long"]}}))
        mocker.patch.object(monitor_module.sys, "platform", "darwin")
        mocker.patch.object(monitor_module, "_load_config")
        daemonize = mocker.patch.object(monitor_module, "_daemonize")
        popen = mocker.patch.object(monitor_module.subprocess, "Popen", return_value=SimpleNamespace(pid=4321))
        log_file = str(tmp_path / "monitor.log")

        monitor_module.main(["start", "--config", str(config), "--pid-file", str(tmp_path / "m.pid"),
                             "--log-file", log_file, "--market-data-source", "tradestation"])

        daemonize.assert_not_called()
        command = popen.call_args.args[0]
        assert command[1:4] == ["-m", monitor_module.MODULE, "run"]
        assert command[-3:] == ["--detached", "--log-file", log_file]
        assert popen.call_args.kwargs["start_new_session"] is True


class TestConfigRefresh:
    def test_refresh_runs_the_setup_report_then_ranks_its_last_63_sessions(self, tmp_path, mocker):
        report_dir = tmp_path / "report"
        mocker.patch.object(monitor_module, "refresh_report", return_value=report_dir)
        generate = mocker.patch.object(monitor_module, "generate_config", return_value={
            "window": "w", "types": ["long"], "tickers": {}})
        config_path = tmp_path / "config.json"

        monitor_module.main(["config", "--refresh", "--tickers", "AMD", "META", "--types", "long", "overnight",
                             "--min-trades", "3", "--config", str(config_path), "--workers", "0"])

        assert monitor_module.refresh_report.call_args.args == (["AMD", "META"], 63, 1)
        assert generate.call_args.args == (str(report_dir), ["AMD", "META"], 3, ["long", "overnight"], 3, 63)
        assert json.loads(config_path.read_text())["window"] == "w"


class TestRunMonitorShortTickers:
    def _run(self, mocker, argv):
        mocker.patch.object(monitor_module, "load_config", return_value={"AMD": [], "MU": []})
        mocker.patch.object(monitor_module, "build_market_data_client")
        mocker.patch.object(monitor_module, "open_overnight_tickers", return_value=[])
        mocker.patch.object(monitor_module.signal_module, "signal")
        monitor_class = mocker.patch.object(monitor_module, "WaveSetupMonitor")

        monitor_module._run_monitor(monitor_module.parse_args(["run", "--workers", "0"] + argv))

        return monitor_class.call_args

    def test_shorts_trade_the_config_tickers_without_qqq(self, mocker):
        call = self._run(mocker, ["--short-setups", "drive"])

        assert call.kwargs["short_tickers"] == ["AMD", "MU"]
        assert set(call.args[0]) == {"AMD", "MU"}

    def test_the_drive_short_re_entry_flag_reaches_the_monitor(self, mocker):
        call = self._run(mocker, ["--short-setups", "drive", "--no-drive-short-reentry"])

        assert call.kwargs["drive_short_reentry"] is False

    def test_explicit_short_tickers_are_kept(self, mocker):
        call = self._run(mocker, ["--short-setups", "drive", "--short-tickers", "AMD", "QQQ"])

        assert call.kwargs["short_tickers"] == ["AMD", "QQQ"]
