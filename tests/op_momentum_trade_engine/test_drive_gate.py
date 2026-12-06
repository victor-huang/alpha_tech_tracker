from datetime import date, datetime, timedelta

import pandas as pd
import pytest

from alpha_tech_tracker.op_momentum_strategy.signal_stats import Result
from alpha_tech_tracker.op_momentum_strategy.wave_strategy import drive_gate
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import ET

SESSION = date(2026, 12, 7)


def _bars(days):
    index = pd.DatetimeIndex([ET.localize(datetime.combine(d, datetime.min.time()).replace(hour=9, minute=30))
                              for d in days])
    return pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0}, index=index)


def _days(count):
    return [SESSION - timedelta(days=i) for i in range(count, 0, -1)]


def _results(pct_by_day):
    def results(ticker, bars, days):
        return [Result(ticker, "drive", d, pct) for d, pct in pct_by_day.items() if d in days]

    return results


class TestPicksGate:
    def test_on_when_the_picks_drive_long_made_money(self, mocker):
        days = _days(3)
        mocker.patch.object(drive_gate, "drive_long_results", side_effect=_results({days[0]: -1.0, days[2]: 1.5}))

        on, total, used, missing = drive_gate.picks_gate({"AMD": _bars(days)}, SESSION, sessions=3)

        assert (on, total, used, missing) == (True, pytest.approx(0.4), 3, [])

    def test_off_when_the_picks_drive_long_lost(self, mocker):
        days = _days(3)
        mocker.patch.object(drive_gate, "drive_long_results", side_effect=_results({days[1]: -0.5}))

        on, _, _, _ = drive_gate.picks_gate({"AMD": _bars(days)}, SESSION, sessions=3)

        assert on is False

    def test_counts_only_the_last_sessions(self, mocker):
        days = _days(4)
        mocker.patch.object(drive_gate, "drive_long_results", side_effect=_results({days[0]: 5.0, days[3]: -1.0}))

        on, total, used, _ = drive_gate.picks_gate({"AMD": _bars(days)}, SESSION, sessions=3)

        assert (on, total, used) == (False, pytest.approx(-1.05), 3)

    def test_sums_over_the_picks(self, mocker):
        days = _days(2)
        mocker.patch.object(drive_gate, "drive_long_results",
                            side_effect=lambda t, bars, wanted: [
                                Result(t, "drive", days[1], 3.0 if t == "AMD" else -1.0)])

        on, total, _, _ = drive_gate.picks_gate({"AMD": _bars(days), "MU": _bars(days)}, SESSION, sessions=2)

        assert (on, total) == (True, pytest.approx(1.9))

    def test_charges_the_setup_reports_cost_per_trade(self, mocker):
        days = _days(2)
        mocker.patch.object(drive_gate, "drive_long_results", side_effect=_results({days[0]: 0.03, days[1]: 0.03}))

        on, total, _, _ = drive_gate.picks_gate({"AMD": _bars(days)}, SESSION, sessions=2)

        assert (on, total) == (False, pytest.approx(-0.04))

    def test_names_the_picks_without_bars(self, mocker):
        mocker.patch.object(drive_gate, "drive_long_results", return_value=[])

        _, _, _, missing = drive_gate.picks_gate({"AMD": _bars(_days(2)), "MU": None}, SESSION)

        assert missing == ["MU"]

    def test_ignores_bars_from_the_session_itself(self, mocker):
        results = mocker.patch.object(drive_gate, "drive_long_results", return_value=[])

        drive_gate.picks_gate({"AMD": _bars(_days(2) + [SESSION])}, SESSION)

        assert set(results.call_args.args[1].index.date) == set(_days(2))


class TestDecide:
    def test_always_is_on_without_loading_history(self, mocker):
        history = mocker.Mock()

        decision = drive_gate.decide("always", ["AMD"], SESSION, history)

        assert decision.on is True
        history.assert_not_called()

    def test_off_is_off(self, mocker):
        assert drive_gate.decide("off", ["AMD"], SESSION, mocker.Mock()).on is False

    def test_picks_loads_history_to_the_previous_close(self, mocker):
        history = mocker.Mock(return_value={})

        drive_gate.decide("picks", ["AMD"], SESSION, history)

        tickers, start, end = history.call_args.args
        assert (tickers, end, end - start) == (["AMD"], ET.localize(datetime(2026, 12, 4, 16, 0)), timedelta(days=45))

    def test_picks_reports_the_sum_and_the_sessions(self, mocker):
        mocker.patch.object(drive_gate, "picks_gate", return_value=(True, 4.25, 21, []))

        decision = drive_gate.decide("picks", ["AMD", "MU"], SESSION, mocker.Mock(return_value={}))

        assert (decision.on, decision.message) == (True, "drive long 2 slots: ON (picks AMD MU, 21 sessions +4.25%)")

    def test_picks_names_the_tickers_without_data(self, mocker):
        mocker.patch.object(drive_gate, "picks_gate", return_value=(False, -1.0, 21, ["MU"]))

        decision = drive_gate.decide("picks", ["AMD", "MU"], SESSION, mocker.Mock(return_value={}))

        assert decision.message.endswith("; no data: MU")

    def test_picks_is_off_when_the_history_fails(self, mocker):
        decision = drive_gate.decide("picks", ["AMD"], SESSION, mocker.Mock(side_effect=ConnectionError("down")))

        assert decision.on is False
        assert "no drive long history" in decision.message


class TestHistoryDays:
    def test_default_sessions_use_the_minimum_window(self):
        assert drive_gate.history_days(21) == drive_gate.GATE_HISTORY_DAYS

    def test_longer_lookback_widens_the_window(self):
        assert drive_gate.history_days(60) == 99


class TestGateFromState:
    def test_returns_the_saved_decision_of_the_session(self):
        state = {"drive_gate": {"session": "2026-12-07", "on": True, "message": "on"}}

        assert drive_gate.gate_from_state(state, SESSION).on is True

    def test_ignores_a_decision_from_another_session(self):
        state = {"drive_gate": {"session": "2026-12-04", "on": True, "message": "on"}}

        assert drive_gate.gate_from_state(state, SESSION) is None
