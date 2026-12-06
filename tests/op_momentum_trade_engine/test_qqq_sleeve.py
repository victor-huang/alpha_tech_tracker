import json

import pytest

from alpha_tech_tracker.op_momentum_strategy.wave_strategy import qqq_sleeve


class TestSleeveRule:
    def test_above_the_ma_and_up_over_10_sessions_is_on(self):
        on, why = qqq_sleeve.sleeve_rule([400.0] * 199, 500.0)

        assert on
        assert why == "QQQ 500.00, above its 200-day MA 400.50, +25.0% over 10 sessions"

    def test_the_ma_drops_closes_before_the_last_199(self):
        on, _ = qqq_sleeve.sleeve_rule([30000.0] + [400.0] * 199, 500.0)

        assert on

    def test_below_the_close_10_sessions_back_is_off(self):
        on, _ = qqq_sleeve.sleeve_rule([400.0] * 189 + [510.0] + [400.0] * 9, 500.0)

        assert not on

    def test_fewer_than_199_closes_is_off(self):
        on, why = qqq_sleeve.sleeve_rule([400.0] * 198, 500.0)

        assert (on, why) == (False, "QQQ has too little daily history")


class TestIsSleeveKey:
    @pytest.mark.parametrize("key, expected", [("QQQ|qqq sleeve|2026-10-06T15:45:00-04:00", True),
                                               ("AMD|drive long|2026-10-06T09:30:00-04:00", False),
                                               ("odd", False)])
    def test_the_setup_part_names_the_sleeve(self, key, expected):
        assert qqq_sleeve.is_sleeve_key(key) is expected


class TestSleeveHeld:
    def _state(self, tmp_path, positions):
        path = tmp_path / "state.json"
        path.write_text(json.dumps({"positions": positions}))
        return path

    def test_an_open_sleeve_is_held(self, tmp_path):
        path = self._state(tmp_path, {"QQQ|qqq sleeve|t": {"is_closed": False}})

        assert qqq_sleeve.sleeve_held(path)

    def test_a_sold_sleeve_is_not_held(self, tmp_path):
        path = self._state(tmp_path, {"QQQ|qqq sleeve|t": {"is_closed": True}})

        assert not qqq_sleeve.sleeve_held(path)

    def test_a_sleeve_whose_sale_failed_is_held(self, tmp_path):
        path = self._state(tmp_path, {"QQQ|qqq sleeve|t": {"is_closed": True}})
        state = json.loads(path.read_text())
        state["failed_closes"] = {"QQQ|qqq sleeve|t": 1}
        path.write_text(json.dumps(state))

        assert qqq_sleeve.sleeve_held(path)

    def test_plan_positions_are_not_the_sleeve(self, tmp_path):
        path = self._state(tmp_path, {"AMD|drive long|t": {"is_closed": False}})

        assert not qqq_sleeve.sleeve_held(path)

    def test_a_missing_state_file_holds_nothing(self, tmp_path):
        assert not qqq_sleeve.sleeve_held(tmp_path / "missing.json")
