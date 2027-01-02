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
    return pd.DataFrame(dict(open=close, high=close + width, low=close - width, close=close, volume=1000))


def history(until, count=65, level=100.0):
    days, day = [], until
    while len(days) < count:
        day -= timedelta(days=1)
        if is_trading_day(day):
            days.append(day)
    return {d: bars(level, level) for d in days}


@pytest.fixture
def sessions():
    """Flat at 100 with a range of 2 for every ticker, and flat today: nothing signals but ANT."""
    out = {t: history(DAY, 290 if t == "FTNT" else 65) for t in sorted({r.ticker for r in pl.RULES})}
    for own in out.values():
        own[DAY] = bars(100, 100)
    return out


def quote(ticker, day, at):
    return 99.9, 100.1


def rows(sessions, day=DAY):
    return {r["rule"].split()[0] + (" retake" + r["rule"].split(",")[1] if "MA200" in r["rule"] else "*" if " after " in r["rule"] else " dip" if "dip" in r["rule"] else ""): r for r in pl.day_rows(day, sessions, quote)}


def red_yesterday(own):
    own[max(d for d in own if d < DAY)] = bars(100, 97)


def test_quiet_day_has_only_the_watched_rule(sessions):
    got = rows(sessions)
    assert {k: r["status"] for k, r in got.items() if r["status"] != "no signal"} == {"ANT": "watched"} and len(got) == len(pl.RULES)


def test_priority_and_lost_signals_keep_their_result(sessions):
    red_yesterday(sessions["SPCX"])
    sessions["SPCX"][DAY] = bars(98, 99)
    sessions["FTNT"][DAY] = bars(99, 101)
    got = rows(sessions)
    assert got["SPCX"]["status"] == "TRADE" and got["SPCX"]["exit_time"] == "12:00"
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


def test_crwd_goes_before_ftnt_and_after_spcx(sessions):
    sessions["CRWD"][DAY] = bars(98.9, 100)  # 0.55 ADR down, but the first bar has closed at its open
    sessions["FTNT"][DAY] = bars(99, 101)
    assert rows(sessions)["FTNT"]["status"] == "TRADE"
    sessions["CRWD"][DAY].loc[time(9, 30), "close"] = 99.0
    got = rows(sessions)
    assert (got["CRWD"]["status"], got["FTNT"]["status"]) == ("TRADE", "lost the slot")
    assert got["CRWD"]["exit_time"] == "16:00"
    red_yesterday(sessions["SPCX"])
    sessions["SPCX"][DAY] = bars(98, 99)
    assert [rows(sessions)[k]["status"] for k in ("SPCX", "CRWD")] == ["TRADE", "lost the slot"]


def test_dell_is_bought_after_a_gap_either_way_and_never_takes_the_slot(sessions):
    for open_ in (99.4, 100.6):
        sessions["DELL"][DAY] = bars(open_, 103)
        sessions["DELL"][DAY].loc[time(9, 30), "close"] = open_ + 0.1
        got = rows(sessions)
        assert (got["DELL"]["status"], got["DELL"]["exit_time"], got["DELL*"]["status"]) == ("watched", "14:00", "no signal")


@pytest.fixture
def strong_close(sessions):
    """DELL closed at the top of its range yesterday and falls today."""
    own = sessions["DELL"]
    last = max(d for d in own if d < DAY)
    own[last] = bars(99, 101, width=0.1)
    own[DAY] = bars(101, 97)
    return sessions


def test_the_dell_short_earns_when_it_falls(strong_close):
    got, today = rows(strong_close)["DELL*"], strong_close["DELL"][DAY]
    assert (got["status"], got["entry_time"], got["exit_time"]) == ("watched", "10:00", "16:00")
    assert got["entry_bar"] == pytest.approx(today.close[time(9, 55)], abs=1e-4)
    assert got["net"] == pytest.approx(-1e4 * (97 / today.close[time(9, 55)] - 1) - 7, abs=0.01) and got["net"] > 0
    assert (got["entry_quote"], got["exit_quote"]) == (99.9, 100.1), "sold at the bid, bought back at the ask"
    assert got["quotes"] == pytest.approx(-1e4 * (100.1 / 99.9 - 1), abs=0.01)


def test_no_dell_short_under_the_short_sale_restriction_or_before_ten(strong_close):
    facts, today = pl.facts_of(strong_close["DELL"], DAY), strong_close["DELL"][DAY]
    assert pl.strong_close_then_down(facts, today[:5]) == (None, "yesterday closed at 95% of its range (needs over 70%), no bar ending 10:00")
    today.loc[time(9, 40), "low"] = 90.0  # over 10% under yesterday's 101
    assert "restriction" in rows(strong_close)["DELL*"]["why"]


def test_fills_of_a_short(strong_close, tmp_path, capsys):
    path = tmp_path / "ledger.csv"
    pl.log(path, DAY, pd.Timestamp(f"{DAY} 17:00", tz=pl.NY), FakeMarket(strong_close))
    pl.fill(path, str(DAY), "dell", 100.0, 99.0)
    assert "yours +100" in capsys.readouterr().out
    pl.report(path)
    assert "1 trades +100" in capsys.readouterr().out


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

    def sessions(self, start, end, feed="sip", tickers=None):
        return {t: {d: b for d, b in own.items() if d <= end.date()} for t, own in self.data.items() if t in (tickers or self.data)}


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


# --- alerts ---
@pytest.fixture
def sent(monkeypatch):
    out = []
    monkeypatch.setattr(pl, "send", out.append)
    return out


FTNT, SPCX = dict(ticker="FTNT", text="BUY 50 FTNT"), dict(ticker="SPCX", text="BUY 64 SPCX")


def test_a_trade_is_alerted_once_a_day(sent, tmp_path):
    path = tmp_path / "new" / "alerted.json"
    for day in (DAY, DAY, DAY + timedelta(days=1)):
        pl.alert_signal(path, day, FTNT, "IEX")
    assert sent == ["BUY 50 FTNT (IEX)"] * 2


@pytest.mark.parametrize("early,late,expected", [
    (None, None, []), (None, FTNT, ["BUY 50 FTNT (full)"]),
    (FTNT, SPCX, ["BUY 50 FTNT (IEX)", "CORRECTION, not FTNT: BUY 64 SPCX (full)"]),
    (FTNT, None, ["BUY 50 FTNT (IEX)", "CORRECTION, not FTNT: no trade today after all (full)"])])
def test_the_full_market_corrects_the_early_alert(sent, tmp_path, early, late, expected):
    path = tmp_path / "alerted.json"
    pl.alert_signal(path, DAY, early, "IEX")
    for _ in range(2):
        pl.alert_signal(path, DAY, late, "full")
    assert sent == expected


class LiveMarket:
    """The full market until yesterday, IEX today."""

    def __init__(self, sessions):
        self.all = sessions

    def sessions(self, start, end, feed="sip", tickers=None):
        return {t: {d: b.iloc[:1] if d == DAY else b for d, b in own.items() if (d == DAY) == (feed == "iex")} for t, own in self.all.items() if t in (tickers or self.all)}


def test_signal_returns_the_trade_of_the_slot(sessions):
    now = pd.Timestamp("2027-01-12 09:36", tz=pl.NY)
    assert pl.signal(now, LiveMarket(sessions)) == (None, None, "IEX only, preliminary"), "ANT is only watched"
    red_yesterday(sessions["SPCX"])
    sessions["FTNT"][DAY] = bars(99, 99)
    trade, _, _ = pl.signal(now, LiveMarket(sessions))
    assert trade == dict(ticker="SPCX", text="BUY 100 SPCX at about 100.00 (09:35), sell 12:00 | SPCX red day + gap up")


def test_the_result_is_sent_once_and_for_todays_slot_trade_only(sent, sessions, tmp_path):
    path = tmp_path / "alerted.json"
    sessions["FTNT"][DAY] = bars(99, 100)
    ledger = pd.DataFrame(pl.day_rows(DAY, sessions, quote), columns=pl.COLUMNS)
    pl.alert_result(path, ledger, DAY + timedelta(days=1))
    assert not sent
    for _ in range(2):  # the second run after a day whose quotes were missing, or that was logged by hand
        pl.alert_result(path, ledger, DAY)
    assert sent == ["FTNT 101 sh 99.00 -> 100.00: +93 after costs | total +93 in 1 trades"]


def test_the_result_and_the_trade_are_noted_apart(sent, sessions, tmp_path):
    path = tmp_path / "alerted.json"
    sessions["FTNT"][DAY] = bars(99, 100)
    ledger = pd.DataFrame(pl.day_rows(DAY, sessions, quote), columns=pl.COLUMNS)
    pl.alert_signal(path, DAY, FTNT, "full")
    pl.alert_result(path, ledger, DAY)
    pl.alert_signal(path, DAY, FTNT, "full")
    pl.alert_result(path, ledger, DAY)
    assert len(sent) == 2


def test_the_result_is_sent_after_a_log_by_hand(sent, sessions, tmp_path, monkeypatch):
    sessions["FTNT"][DAY] = bars(99, 100)
    path, now = tmp_path / "ledger.csv", pd.Timestamp(f"{DAY} 16:45", tz=pl.NY)
    monkeypatch.setattr(pl, "Market", lambda: FakeMarket(sessions))
    monkeypatch.setattr(pl.pd.Timestamp, "now", staticmethod(lambda tz=None: now), raising=False)
    for extra in ([], ["--notify"], ["--notify"]):
        monkeypatch.setattr("sys.argv", ["paper_log", "--ledger", str(path), "--start", str(DAY), "log"] + extra)
        pl.main()
    assert len(sent) == 1


# --- the midday dip, last user of the slot ---
def uptrend(own):
    """65 sessions rising 0.5 a day to 100, with a range of about 2.5; today 100 until 12:00, then down 1.5 (0.6 ADR)."""
    past = sorted(d for d in own if d < DAY)
    for i, d in enumerate(past):
        own[d] = bars(100 - 0.5 * (len(past) - i), 100 - 0.5 * (len(past) - i - 1))
    today = bars(100, 100, width=0.1)
    today.loc[time(12, 0):, ["open", "high", "low", "close"]] -= 1.5
    own[DAY] = today


def test_the_dip_is_bought_at_half_past_twelve(sessions):
    uptrend(sessions["BE"])
    sessions["BE"][DAY].loc[time(15, 55), "close"] = 99.5
    got = rows(sessions)
    assert (got["BE dip"]["status"], got["BE dip"]["entry_time"], got["BE dip"]["exit_time"]) == ("TRADE", "12:30", "16:00")
    assert got["BE dip"]["net"] == pytest.approx(1e4 * (99.5 / 98.5 - 1) - 10, abs=0.01)
    assert [got[k]["status"] for k in ("ALAB dip", "APP dip")] == ["no signal"] * 2


def test_no_dip_without_an_uptrend_or_far_enough_below_the_vwap(sessions):
    sessions["BE"][DAY] = bars(100, 80)
    assert rows(sessions)["BE dip"]["why"].startswith("no uptrend")
    uptrend(sessions["BE"])
    sessions["BE"][DAY].loc[time(12, 0):, ["open", "high", "low", "close"]] += 1.0  # half a point down: 0.2 ADR
    got = rows(sessions)["BE dip"]
    assert got["status"] == "no signal" and "needs under" in got["why"]


def test_the_vwap_weighs_by_volume_and_ignores_later_bars(sessions):
    uptrend(sessions["BE"])
    facts, today = pl.facts_of(sessions["BE"], DAY), sessions["BE"][DAY]
    assert pl.midday_dip(facts, today)[0] == time(12, 25)
    late = today.copy()
    late.loc[time(12, 30):, "volume"] = 10 ** 9
    assert pl.midday_dip(facts, late) == pl.midday_dip(facts, today)
    today.loc[time(12, 0):time(12, 25), "volume"] = 10 ** 6  # nearly all the volume traded at the low price
    assert pl.midday_dip(facts, today)[0] is None


def test_the_dip_waits_for_its_bar_and_needs_sixty_sessions(sessions):
    uptrend(sessions["BE"])
    facts = pl.facts_of(sessions["BE"], DAY)
    assert pl.midday_dip(facts, sessions["BE"][DAY][:35]) == (None, "uptrend, no bar ending 12:30")
    for d in sorted(sessions["BE"])[:6]:
        del sessions["BE"][d]
    assert rows(sessions)["BE dip"]["status"] == "NO DATA"


def test_the_dip_gets_the_slot_only_when_it_is_free(sessions):
    for t in ("ALAB", "APP"):
        uptrend(sessions[t])
    got = rows(sessions)
    assert (got["ALAB dip"]["status"], got["APP dip"]["status"]) == ("TRADE", "lost the slot"), "one dip a day"
    red_yesterday(sessions["SPCX"])
    sessions["SPCX"][DAY] = bars(98, 99)
    got = rows(sessions)
    assert (got["SPCX"]["status"], got["ALAB dip"]["status"]) == ("TRADE", "TRADE"), "SPCX is sold at 12:00"
    del sessions["SPCX"][DAY]
    sessions["FTNT"][DAY] = bars(99, 101)
    got = rows(sessions)
    assert (got["FTNT"]["status"], got["ALAB dip"]["status"]) == ("TRADE", "lost the slot")


@pytest.fixture
def spcx_and_dip(sessions):
    red_yesterday(sessions["SPCX"])
    sessions["SPCX"][DAY] = bars(98, 99)
    uptrend(sessions["BE"])
    return sessions


def test_the_totals_stay_apart(spcx_and_dip, sent, tmp_path, capsys):
    path = tmp_path / "ledger.csv"
    pl.log(path, DAY, pd.Timestamp(f"{DAY} 17:00", tz=pl.NY), FakeMarket(spcx_and_dip))
    ledger = pl.read(path).set_index("rule")
    slot, dip = ledger.net["SPCX red day + gap up"], ledger.net["BE midday dip"]
    capsys.readouterr()
    pl.report(path)
    lines = {x[:36].strip(): x[36:].split() for x in capsys.readouterr().out.splitlines()}
    assert lines["THE SLOT, without the midday dip"][:3] == ["1", "100%", f"{slot:+.0f}"]
    assert lines["THE MIDDAY DIP, last in the slot"][:3] == ["1", "0%", f"{dip:+.0f}"]
    pl.alert_result(tmp_path / "alerted.json", pl.read(path), DAY)
    assert len(sent) == 2 and f"| total {slot:+.0f} in 1 trades" in sent[0] and f"| midday dip total {dip:+.0f} in 1 trades" in sent[1]


class MiddayMarket(FakeMarket):
    """12:31: the full market to 12:15, IEX for the whole morning at other prices."""

    def sessions(self, start, end, feed="sip", tickers=None):
        shift = 0.05 if feed == "iex" else 0
        last = time(12, 25) if feed == "iex" else time(12, 10)
        return {t: {d: (b[b.index <= last] + shift if d == DAY else b) for d, b in own.items() if feed == "sip" or d == DAY} for t, own in self.data.items() if t in (tickers or self.data)}


def test_the_dip_is_seen_on_time_with_the_last_bars_of_iex(spcx_and_dip, sent, tmp_path):
    now, path = pd.Timestamp(f"{DAY} 12:31", tz=pl.NY), tmp_path / "alerted.json"
    trade, dip, feed = pl.signal(now, MiddayMarket(spcx_and_dip))
    assert trade["ticker"] == "SPCX" and dip["text"].startswith("BUY 101 BE at about 98.55 (12:30), sell 16:00")
    pl.alert_signal(path, DAY, trade, "IEX")
    for _ in range(2):
        pl.alert_signal(path, DAY, trade, feed)
        pl.alert_signal(path, DAY, dip, feed, key="dip")
    assert [x.split()[2] for x in sent] == ["SPCX", "BE"]
    pl.alert_signal(path, DAY, None, "full market", key="dip")
    assert sent[2] == "CORRECTION, not BE: no midday dip today after all (full market)"


# --- FTNT after it retook its 200-day average, only watched ---
def retaken(own, ago, last=104.0):
    """Closes at 100, ten at 95, then 103 from the retake on, `ago` sessions before DAY, and `last` yesterday; today opens there and rises."""
    past = sorted(d for d in own if d < DAY)
    for i, d in enumerate(past):
        back = len(past) - i  # 1: yesterday
        own[d] = bars(*[103.0 if back <= ago else 95.0 if back <= ago + 10 else 100.0] * 2)
    own[past[-1]] = bars(last, last)
    own[DAY] = bars(last, last + 2)


def retake_status(sessions):
    got = rows(sessions)
    return got["FTNT retake 1-20"]["status"], got["FTNT retake 21-40"]["status"]


@pytest.mark.parametrize("ago,expected", [(1, ("watched", "no signal")), (20, ("watched", "no signal")),
                                          (21, ("no signal", "watched")), (40, ("no signal", "watched")), (41, ("no signal", "no signal"))])
def test_the_retake_counts_its_sessions(sessions, ago, expected):
    retaken(sessions["FTNT"], ago)
    sessions["FTNT"][DAY].loc[time(9, 30), "close"] += 0.1
    assert retake_status(sessions) == expected
    assert rows(sessions)["FTNT"]["status"] == "no signal"


def test_the_retake_needs_a_first_bar_up_and_the_three_averages(sessions):
    retaken(sessions["FTNT"], 10)
    assert retake_status(sessions)[0] == "no signal", "the first bar closed at the open"
    sessions["FTNT"][DAY].loc[time(9, 30), "close"] += 0.1
    got = rows(sessions)["FTNT retake 1-20"]
    assert got["status"] == "watched" and got["why"].startswith("session 10 after") and got["exit_time"] == "16:00"
    assert got["net"] == pytest.approx(1e4 * (106 / 104.1 - 1) - 8, abs=0.01)
    retaken(sessions["FTNT"], 30, last=100.5)  # above the 50 and 200-day averages, under the 20-day one
    sessions["FTNT"][DAY].loc[time(9, 30), "close"] += 0.1
    assert "not above MA20" in rows(sessions)["FTNT retake 21-40"]["why"]


def test_the_gap_down_rule_goes_first_and_the_retake_never_takes_the_slot(sessions):
    retaken(sessions["FTNT"], 10)
    sessions["FTNT"][DAY] = bars(103, 105)
    sessions["FTNT"][DAY].loc[time(9, 30), "close"] += 0.1
    got = rows(sessions)
    assert got["FTNT"]["status"] == "TRADE" and "gap down rule" in got["FTNT retake 1-20"]["why"]
    sessions["FTNT"][DAY] = bars(104, 106)
    sessions["FTNT"][DAY].loc[time(9, 30), "close"] += 0.1
    red_yesterday(sessions["MPC"])
    sessions["MPC"][DAY] = bars(96, 98)
    got = rows(sessions)
    assert (got["FTNT retake 1-20"]["status"], got["MPC"]["status"]) == ("watched", "TRADE")


def test_the_retake_needs_261_sessions_and_only_ftnt_gets_them(sessions):
    closes = pl.facts_of(sessions["FTNT"], DAY).closes
    assert pl.sessions_since_retake(closes[-261:]) is None
    with pytest.raises(TypeError):
        pl.sessions_since_retake(closes[-260:])
    asked = []

    class Asked(FakeMarket):
        def sessions(self, start, end, feed="sip", tickers=None):
            asked.append((start, tickers))
            return super().sessions(start, end, feed, tickers)
    assert set(pl.with_history(Asked(sessions), DAY, pd.Timestamp(f"{DAY} 17:00", tz=pl.NY))) == set(sessions)
    assert asked == [(DAY - timedelta(days=100), None), (DAY - timedelta(days=420), ["FTNT"])]
