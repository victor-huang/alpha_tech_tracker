"""analysis_scripts/paper_slot/paper_log.py: which rule gets the slot, what is logged, and the catch-up of missed sessions."""
import importlib.util
from datetime import date, time, timedelta
from pathlib import Path

import pandas as pd
import pytest

from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import is_trading_day

PATH = Path(__file__).resolve().parents[2] / "alpha_tech_tracker/op_momentum_strategy/analysis_scripts/paper_slot/paper_log.py"
spec = importlib.util.spec_from_file_location("paper_log", PATH)
pl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pl)

DAY = date(2027, 1, 12)  # a Tuesday
STARTS = [(pd.Timestamp("2027-01-01 09:30") + pd.Timedelta(minutes=5 * i)).time() for i in range(78)]


def bars(first, last, width=1.0):
    close = pd.Series([first + (last - first) * i / 77 for i in range(78)], index=STARTS)
    return pd.DataFrame(dict(open=close, high=close + width, low=close - width, close=close))


def history(until, count=25, level=100.0):
    days, day = [], until
    while len(days) < count:
        day -= timedelta(days=1)
        if is_trading_day(day):
            days.append(day)
    return {d: bars(level, level) for d in days}


@pytest.fixture
def sessions():
    """Flat at 100 with a range of 2 for every ticker, and flat today: nothing signals but ANT."""
    out = {t: history(DAY) for t in ("SPCX", "FTNT", "MPC", "ANT")}
    for own in out.values():
        own[DAY] = bars(100, 100)
    return out


def quote(ticker, day, at):
    return 99.9, 100.1


def rows(sessions, day=DAY):
    return {r["rule"].split()[0] + ("*" if "after" in r["rule"] else ""): r for r in pl.day_rows(day, sessions, quote)}


def red_yesterday(own):
    own[max(d for d in own if d < DAY)] = bars(100, 97)


def test_quiet_day_has_only_the_watched_rule(sessions):
    got = rows(sessions)
    assert [got[k]["status"] for k in ("SPCX", "FTNT", "MPC", "ANT", "FTNT*")] == ["no signal"] * 3 + ["watched", "no signal"]


def test_priority_and_lost_signals_keep_their_result(sessions):
    red_yesterday(sessions["SPCX"])
    sessions["SPCX"][DAY] = bars(98, 99)
    sessions["FTNT"][DAY] = bars(99, 101)
    got = rows(sessions)
    assert got["SPCX"]["status"] == "TRADE" and got["SPCX"]["sell_time"] == "12:00"
    assert got["FTNT"]["status"] == "lost the slot" and got["FTNT"]["net"] == pytest.approx(1e4 * (101 / 99 - 1) - 8, abs=0.01)
    assert sum(r["status"] == "TRADE" for r in got.values()) == 1


def test_ftnt_needs_more_than_a_quarter_adr(sessions):
    sessions["FTNT"][DAY] = bars(99.5, 101)  # exactly 0.25 of the 2-point range
    assert rows(sessions)["FTNT"]["status"] == "no signal"
    sessions["FTNT"][DAY] = bars(99.49, 101)
    assert rows(sessions)["FTNT"]["status"] == "TRADE"


def test_mpc_sells_at_two(sessions):
    red_yesterday(sessions["MPC"])
    sessions["MPC"][DAY] = bars(96, 98)
    got = rows(sessions)["MPC"]
    assert got["status"] == "TRADE"
    assert got["exit_bar"] == pytest.approx(sessions["MPC"][DAY].close[time(13, 55)], abs=1e-4)


def test_buying_at_the_ask_and_selling_at_the_bid(sessions):
    assert rows(sessions)["ANT"]["quotes"] == pytest.approx(1e4 * (99.9 / 100.1 - 1), abs=0.01)


def test_half_day_is_not_traded(sessions):
    day = date(2026, 12, 24)
    assert {r["status"] for r in pl.day_rows(day, sessions, quote)} == {"half-day"}


def test_a_missing_exit_bar_still_uses_the_slot(sessions):
    red_yesterday(sessions["SPCX"])
    sessions["SPCX"][DAY] = bars(98, 99).drop(time(11, 55))
    sessions["FTNT"][DAY] = bars(99, 101)
    got = rows(sessions)
    assert got["SPCX"]["status"] == "NO DATA" and got["SPCX"]["net"] is None
    assert got["FTNT"]["status"] == "lost the slot"


class FakeMarket:
    quote = staticmethod(quote)

    def __init__(self, sessions):
        self.data = sessions

    def sessions(self, start, end, feed="sip"):
        return {t: {d: b for d, b in own.items() if d <= end.date()} for t, own in self.data.items()}


def test_log_catches_up_once_and_keeps_own_fills(sessions, tmp_path):
    path, market = tmp_path / "ledger.csv", FakeMarket(sessions)
    before = max(d for d in sessions["ANT"] if d < DAY)
    at = lambda clock: pd.Timestamp(f"{DAY} {clock}", tz=pl.NY)
    pl.log(path, before, at("16:10"), market)  # today's close is not settled yet
    assert set(pl.read(path).day) == {str(before)}
    pl.fill(path, str(before), "ant", 100.0, 101.0)
    assert len(pl.log(path, before, at("16:30"), market)) == len(pl.RULES)
    assert len(pl.log(path, before, at("16:40"), market)) == 0
    ledger = pl.read(path)
    assert not ledger.duplicated(["day", "rule"]).any()
    assert ledger.my_exit.dropna().tolist() == [101.0]


def test_a_missing_quote_is_tried_again(sessions, tmp_path):
    path, now, market = tmp_path / "ledger.csv", pd.Timestamp(f"{DAY} 17:00", tz=pl.NY), FakeMarket(sessions)
    market.quote = lambda *a: (None, None)
    pl.log(path, DAY, now, market)
    assert pl.read(path).quotes.notna().sum() == 0
    market.quote = quote
    pl.log(path, DAY, now, market)
    ledger = pl.read(path)
    assert ledger.quotes.notna().sum() == 1 and len(ledger) == len(pl.RULES)


def test_fill_asks_which_of_two_trades_of_a_ticker(sessions, tmp_path):
    path, now = tmp_path / "ledger.csv", pd.Timestamp(f"{DAY} 17:00", tz=pl.NY)
    red_yesterday(sessions["FTNT"])
    sessions["FTNT"][DAY] = bars(96, 90)  # a gap down, and later a dip below the MA20
    pl.log(path, DAY, now, FakeMarket(sessions))
    with pytest.raises(SystemExit, match="which one"):
        pl.fill(path, str(DAY), "FTNT", 96, 90)
    pl.fill(path, str(DAY), "ftnt after 10:30", 94, 90)
    ledger = pl.read(path).set_index("rule")
    assert ledger.my_entry["FTNT after 10:30"] == 94 and pd.isna(ledger.my_entry["FTNT gap down"])


def test_the_dip_rule_says_how_far_it_has_looked(sessions):
    red_yesterday(sessions["FTNT"])
    facts = pl.facts_of(sessions["FTNT"], DAY)
    assert "10:35 not reached" in pl.dip_below_ma20(facts, sessions["FTNT"][DAY][:12])[1]
    flat = bars(97, 97, width=0.1)
    assert "to 11:00" in pl.dip_below_ma20(facts, flat[:18])[1]


def test_a_day_without_data_is_tried_again(sessions, tmp_path):
    path, now = tmp_path / "ledger.csv", pd.Timestamp(f"{DAY} 17:00", tz=pl.NY)
    whole = sessions["MPC"].pop(DAY)
    pl.log(path, DAY, now, FakeMarket(sessions))
    assert (pl.read(path).status == "NO DATA").sum() == 1
    sessions["MPC"][DAY] = whole
    pl.log(path, DAY, now, FakeMarket(sessions))
    ledger = pl.read(path)
    assert (ledger.status == "NO DATA").sum() == 0 and len(ledger) == len(pl.RULES)
