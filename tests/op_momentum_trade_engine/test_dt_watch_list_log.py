from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.dt_watch_list_log import (
    _option_volume_spike_line,
    build_shortlist,
    write_watchlist,
)


def _volume(total, call, put, spike_sides):
    return {"option_volume": {
        "total_ratio": total, "call_ratio": call, "put_ratio": put, "spike_sides": spike_sides,
    }}


class TestOptionVolumeSpikeLine:
    def test_lists_spiking_tickers_with_side_ratios(self):
        results = {"PLTR": _volume(3.4, 3.9, 2.6, ["total", "call", "put"])}

        line = _option_volume_spike_line(results)

        assert line == "**Options-volume spikes**: PLTR (3.4x total, calls 3.9x, puts 2.6x)\n"

    def test_skips_tickers_without_a_spike(self):
        results = {"SPOT": _volume(1.1, 1.0, 1.2, [])}

        assert _option_volume_spike_line(results).startswith("No options-volume spikes")

    def test_shows_na_for_a_side_with_no_baseline(self):
        results = {"FN": _volume(2.5, 2.5, None, ["total", "call"])}

        assert "puts n/a" in _option_volume_spike_line(results)

    def test_ignores_error_rows(self):
        results = {"MDB": {"option_volume": {"error": "no daily bars"}}}

        assert _option_volume_spike_line(results).startswith("No options-volume spikes")


def _long_bias(long_blocked=False):
    side = {"days": 3, "avg_eod_pct": 1.0, "followed_through": 2, "eod_wins": 2, "eod_scored": 3,
            "worst_eod_pct": -0.5}
    return {
        "or_direction": {2: {"bull": side, "bear": {"days": 0, "avg_eod_pct": None}}},
        "gate": {"long_blocked": long_blocked, "short_blocked": False},
        "option_skew": {"error": "skipped"}, "trend": {}, "volume": None,
    }


class TestBenchmarkIsContextOnly:
    """QQQ below its MA20 is reported but no longer blocks longs."""

    def test_long_stays_a_candidate_when_benchmark_is_below_its_ma20(self, tmp_path):
        enterable, blocked = build_shortlist({"INTC": _long_bias()}, 2)
        context = {**TestWriteWatchlist.CONTEXT, "benchmark_above_ma": False}

        text = write_watchlist(tmp_path, enterable, blocked, context, 2).read_text()

        assert "| INTC |" in text
        assert "QQQ closed BELOW its daily MA20" in text
        assert "BLOCKED" not in text

    def test_ma20_extension_still_blocks(self):
        enterable, blocked = build_shortlist({"PLTR": _long_bias(long_blocked=True)}, 2)

        assert not enterable["long"]
        assert [row["ticker"] for row, _ in blocked["long"]] == ["PLTR"]


class TestWriteWatchlist:
    CONTEXT = {"end_date": "2026-12-24", "expiry": "2027-01-15", "regime_symbol": "QQQ",
               "benchmark_above_ma": True}

    def _text(self, tmp_path, **extra):
        empty = {"long": [], "short": []}
        return write_watchlist(tmp_path, empty, empty, {**self.CONTEXT, **extra}, 2).read_text()

    def test_carries_the_pending_close_note(self, tmp_path):
        assert "NOTE: rerun later" in self._text(tmp_path, pending_close_note="NOTE: rerun later")

    def test_no_note_by_default(self, tmp_path):
        assert "NOTE" not in self._text(tmp_path)
