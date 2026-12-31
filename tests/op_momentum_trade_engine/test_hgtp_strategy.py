"""The high-growth ticker patterns strategy against the runner's contract, with a sink that only notes what it is given, and
then in the shared runner. The rules, the book and the prior-session values have their own tests; the whole strategy is
compared with the frozen ledger by `hgtp_replay.py run`."""
import json
from dataclasses import replace
from datetime import date, datetime, time, timedelta

import pandas as pd
import pytest

from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns import strategy as strategy_module
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.config import parse_config
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.strategy import HighGrowthTickerPatternsStrategy
from alpha_tech_tracker.op_momentum_strategy.strategies.base import (
    ADDED, ALREADY_SENT, CLOSE_FAILED, CLOSED, ENTRY_FAILED, FILLED, Report, SessionContext,
)
from alpha_tech_tracker.op_momentum_strategy.strategies.checks import RESTRICTED
from alpha_tech_tracker.op_momentum_strategy.strategies.daily_context import FLAT, UP, DayContext
from alpha_tech_tracker.op_momentum_strategy.strategies.runner import StrategyRunner
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.intents import ADD, ENTER, EXIT, INFO, MOC, SKIP, STOP, SYSTEM
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import ET

DAY, HALF_DAY = date(2026, 12, 1), date(2026, 12, 24)
# prior close 100, ADR 10: a gap of 6 is 0.6 ADR, and a stop of 0.3 ADR is 3 away
FADE = {"rule": "gap_fade", "entry": "09:35", "params": {"gap_adr": 0.5}}
FOLLOW = {"rule": "gap_follow", "entry": "10:00", "params": {"gap_adr": 0.16}, "stop_adr": 0.3}
DRIVE = {"rule": "gap_first_bar_up_long", "entry": "09:35", "exit": "14:00", "side": "long", "params": {"gap_adr": 0.25}}
CATCH_UP = {"rule": "qqq_catchup_long", "entry": "10:30", "side": "long"}


IDLE = {"name": "idle", "source": "idle", "when": {"trades": 1, "no_more_entries": True}, "share": 0.5}
DOUBLE = {"name": "double", "source": "backup", "when": {"trades": 2, "latest": "10:00"}, "multiple": 1.0,
          "into": "just_opened"}


def _config(*rules, slots=3, additions=(), fourth=(), switch="live"):
    return parse_config({"account": "x", "capital": 30_000, "slots": slots, "reference_tickers": ["QQQ"],
                         "additions": list(additions), "backup_capital": 20_000,
                         **({"fourth_slot": {"mode": switch, "rules": list(fourth)}} if fourth else {}),
                         "rules": [dict(rank=0.0, **r) if "rank" not in r else r for r in rules]})


def _rule(ticker, base, **changes):
    return {"ticker": ticker, **base, **changes}


def _ctx(ticker, **changes):
    base = DayContext(ticker=ticker, session=DAY, tradable=True, skip_reason=None, prior_open=100, prior_high=105,
                      prior_low=95, prior_close=100, close_before_prior=100, raw_prior_close=100, adr=10, prior_adr=10,
                      ma20=100, ma50=100, stage=FLAT)
    return replace(base, **changes)


def _at(text, day=DAY):
    return ET.localize(datetime.combine(day, time.fromisoformat(text)))


class Day:
    """A session the test moves by hand. `answer`: what sink says to an entry."""

    def __init__(self, monkeypatch, *rules, slots=3, now="09:00", contexts=None, day=DAY, additions=(), **slot):
        contexts = contexts or {}
        monkeypatch.setattr(strategy_module, "day_context", lambda ticker, daily, session: contexts.get(ticker, _ctx(ticker)))
        self.day, self.clock, self.intents, self.answer = day, _at(now, day), [], {}
        self.config = _config(*rules, slots=slots, additions=additions, **slot)
        self.start()

    def start(self):
        self.strategy = HighGrowthTickerPatternsStrategy(self.config)
        self.strategy.sink = self.take
        universe = self.strategy.universe()
        empty = pd.DataFrame(columns=["open", "high", "low", "close"], index=pd.DatetimeIndex([], tz=ET), dtype=float)
        self.bars = {t: empty for t in universe.traded + universe.read}
        close = time(13) if self.day == HALF_DAY else time(16)
        self.strategy.start_session(SessionContext(self.day, close, close < time(16), time(close.hour - 1, 55), self.bars,
                                                   lambda: self.clock))
        return self

    def restart(self, now):
        """From the state as it would be on disk; the bars so far are back, none of them is delivered."""
        state, bars = json.loads(json.dumps(self.strategy.state())), self.bars
        self.clock = _at(now)
        self.start()
        self.strategy.restore(state)
        self.bars.update(bars)
        return self

    def take(self, intent):
        self.intents.append(intent)
        if intent.kind in (ENTER, ADD):
            json.dumps(self.strategy.state())
            return self.answer.get(intent.ticker)

    def bar(self, ticker, start, close, open_=None, low=None, late=1, volume=None):
        open_ = close if open_ is None else open_
        stamp = _at(start, self.day)
        row = dict(open=open_, high=max(open_, close), low=min(open_, close) if low is None else low, close=close)
        row.update({} if volume is None else dict(volume=volume))
        self.bars[ticker] = pd.concat([self.bars[ticker], pd.DataFrame(row, index=pd.DatetimeIndex([stamp]), dtype=float)])
        self.clock = max(self.clock, stamp + timedelta(minutes=5, seconds=late))
        self.strategy.on_bar(ticker, dict(row, time=stamp))
        return self

    def tick(self, now):
        self.clock = _at(now, self.day)
        self.strategy.on_time(self.clock)
        return self

    def report(self, kind, ticker, unconfirmed=False):
        trade = self.strategy.trades[ticker]
        self.strategy.on_report(Report(kind, f"{ticker}|{trade.rule}|{trade.entry_time.isoformat()}", ticker, trade.rule, 100,
                                       1.0, unconfirmed))
        return self

    def of(self, *kinds):
        return [i for i in self.intents if i.kind in kinds]

    def orders(self):
        return [(i.action, i.ticker, i.order, i.price) for i in self.of(ENTER, EXIT)]


@pytest.fixture
def day(monkeypatch):
    return lambda *rules, **options: Day(monkeypatch, *rules, **options)


def test_a_day_from_entry_to_close(day):
    d = day(_rule("BE", FADE)).bar("BE", "09:30", 107, open_=106)
    entry, = d.of(ENTER)
    assert (entry.action, entry.ticker, entry.setup, entry.side, entry.price, entry.stop, entry.entry_time) == (
        "SHORT", "BE", "gap_fade", -1, 107.0, None, _at("09:30"))
    d.report(FILLED, "BE").bar("BE", "15:45", 150).tick("15:54:59")
    assert len(d.orders()) == 1
    d.bar("BE", "15:50", 104).tick("15:55:01")
    d.tick("15:55:02").report(CLOSED, "BE").tick("15:55:03")
    assert d.orders()[1:] == [("COVER", "BE", MOC, 104.0)], "once"
    assert d.of(EXIT)[0].entry_time == entry.entry_time


class TestExitTime:
    @pytest.fixture
    def bought(self, day):
        return lambda: day(_rule("DE", DRIVE)).bar("DE", "09:30", 107, open_=106).report(FILLED, "DE").bar("DE", "13:50", 108)

    def test_sold_with_the_last_bar_before_it_like_any_order_of_the_day(self, bought):
        d = bought()
        assert len(d.orders()) == 1
        d.bar("DE", "13:55", 109).tick("14:00:02").tick("14:00:40").report(CLOSED, "DE").tick("15:56")
        assert d.orders()[1:] == [("SELL", "DE", "bar_close", 109.0)], "once, and not MOC: that is worked until the close"

    def test_a_missing_bar_holds_it_up_for_30_seconds_only(self, bought):
        d = bought().tick("14:00:29")
        assert len(d.orders()) == 1
        d.tick("14:00:30")
        assert d.orders()[1:] == [("SELL", "DE", "bar_close", 108.0)]

    def test_after_a_restart(self, bought):
        d = bought().restart("14:20").tick("14:20:01")
        assert d.orders()[1:] == [("SELL", "DE", "bar_close", 108.0)]
        d.restart("14:21").tick("14:21:01")
        assert len(d.orders()) == 3, "without a report the exit is given again; the runner knows if it was sent"


class TestEntryTimes:
    def test_waits_for_every_ticker_of_the_time_so_the_best_rank_goes_first(self, day):
        d = day(_rule("AA", FOLLOW, rank=0.1), _rule("BB", FOLLOW, rank=0.9), slots=1)
        for ticker in ("AA", "BB"):
            d.bar(ticker, "09:30", 102, open_=102)
        d.bar("AA", "09:55", 104).tick("10:00:05")
        assert d.orders() == []
        d.bar("BB", "09:55", 105)
        assert d.orders() == [("BUY", "BB", "bar_close", 105.0)]
        assert [i.message for i in d.of(SKIP)] == [
            "SKIP 10:00 AA | gap_follow long @ 104.00 | stop 101.00 | no slot left | score 0.10"]

    def test_waits_for_qqq(self, day):
        d = day(_rule("MR", CATCH_UP)).bar("MR", "09:30", 100).bar("QQQ", "09:30", 500).bar("MR", "10:25", 99)
        assert d.orders() == []
        d.bar("QQQ", "10:25", 501)
        assert d.orders() == [("BUY", "MR", "bar_close", 99.0)]

    def test_a_halted_ticker_holds_the_others_up_for_30_seconds_only(self, day):
        d = day(_rule("AA", FADE), _rule("BB", FADE)).bar("AA", "09:30", 94, open_=94).tick("09:35:29")
        assert d.orders() == []
        d.tick("09:35:30")
        assert [o[:2] for o in d.orders()] == [("BUY", "AA")]
        assert [i.message for i in d.of(SKIP)] == ["SKIP 09:35 BB | no 09:30 or no 09:30 bar"]
        d.bar("BB", "09:30", 94, open_=94, late=60).tick("09:36:01")
        assert len(d.orders()) == 1, "its bar came too late"

    def test_a_ticker_that_can_t_trade_today_is_not_waited_for(self, day):
        d = day(_rule("AA", FADE), _rule("BB", FADE), _rule("CC", FADE, stage="up"),
                contexts={"BB": _ctx("BB", tradable=False, skip_reason="data gap")})
        d.bar("AA", "09:30", 94, open_=94)
        assert [o[:2] for o in d.orders()] == [("BUY", "AA")]

    def test_nothing_is_decided_before_the_bar_has_ended(self, day):
        d = day(_rule("AA", FADE, stage="up"), _rule("AA", FOLLOW)).tick("09:34:59")
        assert d.strategy.decided == set()
        d.tick("09:35")
        assert d.strategy.decided == {time(9, 35)}

    def test_too_late_is_reported_not_traded(self, day):
        d = day(_rule("AA", FADE), _rule("BB", FADE)).bar("AA", "09:30", 94, open_=94).tick("09:36:30")
        assert d.orders() == []
        assert [x.outcome for x in d.strategy.decisions] == ["missed: too late"]
        assert d.strategy.book.used == 0

    def test_an_engine_started_after_an_entry_time_doesn_t_trade_it(self, day):
        d = day(_rule("AA", FADE), _rule("AA", FOLLOW, side="short"), now="09:35:45")
        d.bar("AA", "09:30", 94, open_=94, late=46)
        assert d.orders() == []
        d.bar("AA", "09:55", 93)
        assert d.orders() == [("SHORT", "AA", "bar_close", 93.0)]

    def test_an_engine_started_within_the_half_minute_trades_what_the_day_s_bars_say(self, day):
        """They come one after the other then, and the broker's answers may have taken the rest of the half minute."""
        d = day(_rule("AA", FOLLOW), now="10:00:25")
        d.clock = _at("10:00:45")
        d.bar("AA", "09:30", 102, open_=102)
        assert d.strategy.decided == set() and not d.of(SKIP, SYSTEM)
        d.bar("AA", "09:55", 104)
        assert d.orders() == [("BUY", "AA", "bar_close", 104.0)]

    def test_signals_missed_before_a_late_start_are_counted(self, day):
        d = day(_rule("AA", FOLLOW), now="10:20")
        for start, price in (("09:30", 102), ("09:35", 102), ("09:55", 104)):
            d.bar("AA", start, price)
        assert [x.outcome for x in d.strategy.decisions] == ["missed: too late"] and not d.of(SKIP, SYSTEM)[1:]

    def test_a_shadow_rule_is_only_reported(self, day):
        d = day(_rule("AA", FADE, mode="shadow"), _rule("BB", FOLLOW)).bar("AA", "09:30", 94, open_=94)
        assert d.orders() == [] and "shadow rule" in d.of(INFO)[-1].message and d.strategy.trades == {}


class TestRefusedAndFailedEntries:
    def _two(self, day, **options):
        d = day(_rule("AA", FADE, rank=0.9), _rule("BB", FADE, rank=0.1), _rule("CC", FOLLOW), slots=1, **options)
        return d

    def _open(self, d):
        return d.bar("CC", "09:30", 102, open_=102).bar("AA", "09:30", 94, open_=94).bar("BB", "09:30", 94, open_=94)

    def test_a_refused_entry_gives_its_slot_to_the_next_signal(self, day):
        d = self._two(day)
        d.answer["AA"] = "one share costs more than a slot"
        self._open(d)
        assert [o[1] for o in d.orders()] == ["AA", "BB"] and list(d.strategy.trades) == ["BB"]
        assert any("one share costs more than a slot" in i.message for i in d.of(SKIP))

    def test_already_sent_is_not_a_refusal(self, day):
        d = self._two(day)
        d.answer["AA"] = ALREADY_SENT
        self._open(d)
        assert [o[1] for o in d.orders()] == ["AA"] and d.strategy.book.used == 1

    @pytest.mark.parametrize("unconfirmed,later", [(False, ["CC"]), (True, [])])
    def test_the_slot_of_a_failed_entry_is_free_for_a_later_time_only(self, day, unconfirmed, later):
        d = self._open(self._two(day)).report(ENTRY_FAILED, "AA", unconfirmed).tick("09:35:20")
        assert [o[1] for o in d.orders()] == ["AA"]
        d.bar("CC", "09:55", 104)
        assert [o[1] for o in d.orders()[1:]] == later

    def test_a_restricted_short_is_not_sent(self, day):
        d = day(_rule("AA", FADE)).bar("AA", "09:30", 107, open_=106, low=89.9)
        assert d.orders() == [] and RESTRICTED in d.of(SKIP)[0].message
        assert [i.message for i in d.of(SYSTEM)] == [f"NOT TRADED AA | gap_fade short @ 107.00 | {RESTRICTED}"]


class TestTheLastBar:
    """At the closing-order time the clock is often ahead of the bar that ends then (12-28-2026: DELL's came a second late)."""

    def _open(self, new_day, *tickers, **options):
        d = new_day(*(_rule(t, FADE) for t in tickers), **options)
        for t in tickers:
            d.bar(t, "09:30", 107, open_=106)
        for t in tickers:
            d.report(FILLED, t)
        return d

    def test_is_waited_for_by_each_position_on_its_own(self, day):
        d = self._open(day, "AA", "BB").bar("AA", "15:45", 105).bar("BB", "15:45", 105).bar("BB", "15:50", 103, late=0)
        d.tick("15:55")
        assert d.orders()[2:] == [("COVER", "BB", MOC, 103.0)]
        d.bar("AA", "15:50", 104).tick("15:55:02").tick("15:55:40")
        assert d.orders()[3:] == [("COVER", "AA", MOC, 104.0)], "at its price, once"

    def test_for_30_seconds_at_most(self, day):
        d = self._open(day, "AA").bar("AA", "15:45", 105).tick("15:55:29")
        assert not d.of(EXIT)
        assert d.tick("15:55:30").orders()[1:] == [("COVER", "AA", MOC, 105.0)]

    def test_on_a_half_day(self, day):
        d = self._open(day, "AA", day=HALF_DAY).bar("AA", "12:45", 105).tick("12:55")
        assert not d.of(EXIT)
        assert d.bar("AA", "12:50", 104).tick("12:55:02").orders()[1:] == [("COVER", "AA", MOC, 104.0)]

    def test_is_the_one_that_ended_before_a_closing_time_inside_a_bar(self, day):
        """Closing-auction orders go out at 15:48: the bar that ends at 15:45."""
        d = self._open(day, "AA").bar("AA", "15:40", 105)
        d.strategy.context = replace(d.strategy.context, close_orders_at=time(15, 48))
        assert not d.tick("15:47:59").of(EXIT)
        assert d.tick("15:48").orders()[1:] == [("COVER", "AA", MOC, 105.0)]


class TestStops:
    def _open(self, day):
        """Long at 104 with the stop at 101."""
        return day(_rule("AA", FOLLOW)).bar("AA", "09:30", 102, open_=102).bar("AA", "09:55", 104)

    def test_on_a_close_beyond_it(self, day):
        d = self._open(day).report(FILLED, "AA").bar("AA", "10:00", 101, low=90)
        assert len(d.orders()) == 1, "the low doesn't count, nor a close at the stop"
        d.bar("AA", "10:05", 100.9).bar("AA", "10:10", 99).tick("15:55:30")
        assert d.orders()[1:] == [("SELL", "AA", STOP, 100.9)]

    def test_not_on_the_last_bars(self, day):
        d = self._open(day).report(FILLED, "AA").bar("AA", "15:45", 90).tick("15:55:30")
        assert d.orders()[1:] == [("SELL", "AA", MOC, 90.0)]

    def test_that_was_hit_while_the_entry_was_still_out(self, day):
        d = self._open(day).bar("AA", "10:00", 100).bar("AA", "10:05", 103)
        assert len(d.orders()) == 1
        d.report(FILLED, "AA")
        assert d.orders()[1:] == [("SELL", "AA", STOP, 103.0)]

    def test_a_failed_close_is_left_to_the_runner(self, day):
        d = self._open(day).report(FILLED, "AA").bar("AA", "10:00", 100).report(CLOSE_FAILED, "AA").tick("10:05:30")
        assert len(d.orders()) == 2
        d.report(CLOSED, "AA").tick("15:55:30")
        assert len(d.orders()) == 2

    def test_the_slot_stays_used(self, day):
        d = day(_rule("AA", FOLLOW), _rule("MR", CATCH_UP), slots=1)
        for ticker, price in (("AA", 102), ("MR", 100), ("QQQ", 500)):
            d.bar(ticker, "09:30", price)
        d.bar("AA", "09:55", 104).report(FILLED, "AA").bar("AA", "10:00", 100).report(CLOSED, "AA")
        d.bar("MR", "10:25", 99).bar("QQQ", "10:25", 501)
        assert [o[:2] for o in d.orders()] == [("BUY", "AA"), ("SELL", "AA")]


class TestAdditions:
    def _two(self, day, *additions, **options):
        """AA in at 09:35, BB at 10:00, both filled: 100 shares at 1.0 as far as the reports say."""
        d = day(_rule("AA", FADE), _rule("BB", FOLLOW), additions=additions, **options)
        d.bar("BB", "09:30", 102, open_=102).bar("AA", "09:30", 94, open_=94).report(FILLED, "AA").tick("09:35:03")
        assert not d.of(ADD)
        d.bar("BB", "09:55", 104).report(FILLED, "BB")
        return d

    def _adds(self, d):
        return [(i.action, i.ticker, i.name, round(i.money, 2), i.price) for i in d.of(ADD)]

    def test_just_opened_waits_for_every_position_s_bar(self, day):
        d = self._two(day, DOUBLE).tick("10:00:05")
        assert self._adds(d) == [], "AA's 09:55 bar isn't there yet, its price and stop are unknown"
        d.bar("AA", "09:55", 95).tick("10:00:06").tick("10:00:07")
        assert self._adds(d) == [("BUY", "BB", "double", 100.0, 104.0)]
        add, = d.of(ADD)
        assert (add.setup, add.side, add.entry_time) == ("gap_follow", 1, _at("09:55"))

    def test_not_while_an_entry_is_out(self, day):
        d = day(_rule("AA", FADE), additions=[IDLE]).bar("AA", "09:30", 94, open_=94).tick("09:35:03")
        assert not d.of(ADD)
        d.report(FILLED, "AA").tick("09:35:20")
        assert self._adds(d) == [("BUY", "AA", "idle", 10_000.0, 94.0)]

    def test_nothing_goes_into_a_position_without_bars_today(self, day):
        """After a restart whose history request gave nothing for the ticker."""
        d = day(_rule("AA", FADE), additions=[IDLE]).bar("AA", "09:30", 94, open_=94).report(FILLED, "AA")
        d.bars["AA"] = d.bars["AA"].iloc[:0]
        d.tick("09:35:20").tick("09:35:31")
        assert not d.of(ADD) and d.strategy.added_for == {time(9, 35)}

    def test_five_minutes_after_the_entry_time_it_is_too_late(self, day):
        d = day(_rule("AA", FADE), additions=[IDLE]).bar("AA", "09:30", 94, open_=94).tick("09:40:01").report(FILLED, "AA")
        d.tick("09:40:02")
        assert not d.of(ADD) and d.strategy.added_for == {time(9, 35)}

    def test_a_stopped_trade_counts_but_gets_nothing(self, day):
        everything = {**DOUBLE, "into": "all_open"}
        d = self._two(day, everything)
        d.bar("AA", "09:55", 95).bar("BB", "10:00", 90).tick("10:00:31")
        assert [i.ticker for i in d.of(ADD)] == ["AA"]

    def test_a_restricted_short_gets_nothing(self, day):
        d = day(_rule("AA", FADE), additions=[IDLE]).bar("AA", "09:30", 107, open_=106)
        d.bars["AA"].loc[:, "low"] = 89.0
        d.report(FILLED, "AA").tick("09:35:20")
        assert d.orders() and not d.of(ADD)

    def test_a_shadow_addition_is_only_noted(self, day):
        d = self._two(day, {**DOUBLE, "mode": "shadow"}).bar("AA", "09:55", 95).tick("10:00:06")
        row, = d.strategy.added
        assert not d.of(ADD) and (row["ticker"], row["outcome"], row["price"]) == ("BB", "shadow rule", 104.0)
        assert "SHADOW 10:00 BB | double" in d.of(INFO)[-1].message and d.strategy.grown == {}

    def test_what_became_of_it_is_noted(self, day):
        d = self._two(day, DOUBLE).bar("AA", "09:55", 95).tick("10:00:06")
        d.strategy.on_report(Report(ADDED, "k", "BB", "gap_follow", 0, 104.5, name="double"))
        row, = d.strategy.added
        assert (row["outcome"], row["fill_price"]) == ("sent", 104.5) and d.strategy.status["BB"] == "open"

    def test_a_refusal(self, day):
        d = day(_rule("AA", FADE), additions=[IDLE]).bar("AA", "09:30", 94, open_=94).report(FILLED, "AA")
        d.answer["AA"] = "paused"
        d.tick("09:35:20").tick("09:35:21")
        assert len(d.of(ADD)) == 1 and d.strategy.added[0]["outcome"] == "paused" and "paused" in d.of(SKIP)[-1].message

    @pytest.mark.parametrize("sent", [False, True])
    def test_killed_between_the_decision_and_the_order(self, day, sent, monkeypatch):
        """The state on the disk has the decision: it is not taken again, and what wasn't sent is sent."""
        d = day(_rule("AA", FADE), additions=[IDLE]).bar("AA", "09:30", 94, open_=94).report(FILLED, "AA")
        saved = []
        take = d.take

        def killed(intent):
            if intent.kind == ADD:
                saved.append(json.loads(json.dumps(d.strategy.state())))
                raise KeyboardInterrupt
            return take(intent)

        d.strategy.sink = killed
        with pytest.raises(KeyboardInterrupt):
            d.tick("09:35:20")
        d.strategy.state = lambda: saved[0]
        d.restart("09:36").tick("09:36:01")
        if sent:
            d.answer["AA"] = ALREADY_SENT
        assert self._adds(d) == [("BUY", "AA", "idle", 10_000.0, 94.0)] and d.strategy.added[0]["outcome"] == "sent"
        assert not d.strategy.pending

    def test_a_restart_before_and_after_the_decision(self, day):
        once = {**DOUBLE, "when": {"trades": 1}, "into": "all_open"}
        d = day(_rule("AA", FADE), _rule("BB", FOLLOW), additions=[once])
        d.bar("BB", "09:30", 102, open_=102).bar("AA", "09:30", 94, open_=94).report(FILLED, "AA")
        d.restart("09:35:20").tick("09:35:21")
        assert self._adds(d) == [("BUY", "AA", "double", 100.0, 94.0)]
        d.restart("09:36").bar("AA", "09:55", 95).bar("BB", "09:55", 101).tick("10:00:03")
        assert len(d.of(ADD)) == 1 and d.strategy.added_for == {time(9, 35), time(10)}

    def test_a_position_without_its_bar_gets_nothing_after_the_wait(self, day):
        d = self._two(day, {**DOUBLE, "into": "all_open"}).tick("10:00:31")
        assert [i.ticker for i in d.of(ADD)] == ["BB"]

    def test_a_restart_later_sends_nothing(self, day):
        d = day(_rule("AA", FADE), additions=[IDLE]).bar("AA", "09:30", 94, open_=94).report(FILLED, "AA")
        d.restart("09:41").tick("09:41:01")
        assert not d.of(ADD)


def test_a_fill_after_the_closing_time_is_closed_at_once(day):
    d = day(_rule("BE", FADE)).bar("BE", "09:30", 107, open_=106).tick("15:55:30").report(FILLED, "BE").tick("15:55:31")
    assert d.orders()[1:] == [("COVER", "BE", MOC, 107.0)]


def test_a_position_without_bars_today_doesn_t_keep_the_others_open(day):
    """After a restart whose history request gave nothing for one ticker."""
    d = day(_rule("AA", FADE), _rule("BB", FADE)).bar("AA", "09:30", 94, open_=94).bar("BB", "09:30", 93, open_=94)
    d.report(FILLED, "AA").report(FILLED, "BB")
    d.bars["AA"] = d.bars["AA"].iloc[:0]
    d.tick("15:55:30")
    assert d.orders()[2:] == [("SELL", "AA", MOC, 94.0), ("SELL", "BB", MOC, 93.0)]


def test_a_report_may_come_twice(day):
    d = day(_rule("AA", FADE), _rule("BB", FADE)).bar("AA", "09:30", 94, open_=94).bar("BB", "09:30", 94, open_=94)
    d.report(FILLED, "AA").report(FILLED, "AA").report(ENTRY_FAILED, "BB").report(ENTRY_FAILED, "BB")
    d.tick("15:55:30").report(CLOSED, "AA").report(CLOSED, "AA").report(FILLED, "AA").tick("15:56")
    assert d.orders()[2:] == [("SELL", "AA", MOC, 94.0)]


def test_a_report_on_an_unknown_trade_is_an_error(day):
    with pytest.raises(ValueError, match="never sent"):
        day(_rule("AA", FADE)).strategy.on_report(Report(FILLED, "AA|gap_fade|x", "AA", "gap_fade", 1, 1.0))


class TestRestart:
    def _day(self, day):
        d = day(_rule("AA", FOLLOW), _rule("BB", FOLLOW), slots=1).bar("AA", "09:30", 102).bar("BB", "09:30", 102)
        return d.bar("AA", "09:55", 104).bar("BB", "09:55", 104).report(FILLED, "AA")

    def test_goes_on_where_it_was(self, day):
        d = self._day(day)
        before = d.strategy.state()
        d.restart("10:03")
        assert d.strategy.state() == before
        d.bar("AA", "10:00", 103).tick("10:05:40")
        assert len(d.orders()) == 1, "nothing bought again"
        d.bar("AA", "10:05", 100)
        assert d.orders()[1:] == [("SELL", "AA", STOP, 100.0)] and d.of(EXIT)[0].entry_time == _at("09:55")

    def test_a_stop_hit_in_the_meantime_is_sold_at_once(self, day):
        d = self._day(day).restart("10:12").bar("AA", "10:00", 100).bar("AA", "10:05", 102)
        assert d.orders()[1:] == [("SELL", "AA", STOP, 100.0)]

    @pytest.mark.parametrize("closing", ["stop", "close"])
    def test_an_exit_that_was_out_is_given_again(self, day, closing):
        d = self._day(day)
        d = d.bar("AA", "10:00", 100) if closing == "stop" else d.bar("AA", "15:50", 105).tick("15:55")
        d.restart("15:56").tick("15:56:01").tick("15:56:02")
        first, again = d.of(EXIT)
        assert (first.order, first.price, first.entry_time) == (again.order, again.price, again.entry_time)

    def test_in_the_middle_of_an_entry_time(self, day):
        """AA had gone out when the engine died; BB still gets its chance, AA doesn't go out twice."""
        d = day(_rule("AA", FADE, rank=0.9), _rule("BB", FADE)).bar("AA", "09:30", 94, open_=94)
        saved = []
        take = d.take
        d.strategy.sink = lambda intent: saved.append(json.loads(json.dumps(d.strategy.state()))) or take(intent)
        d.bar("BB", "09:30", 94, open_=94)
        d.intents.clear()
        d.strategy.state = lambda: saved[0]
        d.restart("09:35:20").tick("09:35:21")
        assert [o[1] for o in d.orders()] == ["BB"]
        assert d.strategy.status == {"AA": "sent", "BB": "sent"}

    def test_a_ticker_already_in_is_not_among_the_missed(self, day):
        d = day(_rule("AA", FADE), _rule("BB", FADE)).bar("AA", "09:30", 94, open_=94).bar("BB", "09:30", 94, open_=94)
        d.strategy.decided.clear()
        d.strategy.book.traded.discard("BB")
        d.intents.clear()
        d.restart("09:50").tick("09:50:01")
        assert d.orders() == [] and [x.signal.ticker for x in d.strategy.decisions] == ["BB"]


class TestBeforeTheOpen:
    def test_what_is_not_traded_today_is_said_once(self, day):
        d = day(_rule("AA", FADE), _rule("BB", FADE, stage="up"), _rule("CC", FADE, stage="up"), contexts={
            "AA": _ctx("AA", tradable=False, skip_reason="data gap on 2026-11-20, back in 14 sessions"),
            "BB": _ctx("BB", stage_unknown="30 sessions of history"), "CC": _ctx("CC", stage=UP)})
        assert [i.message for i in d.intents] == [
            "not traded today: AA (data gap on 2026-11-20, back in 14 sessions), BB:gap_fade (30 sessions of history)"]
        assert d.intents[0].kind == SYSTEM

    def test_a_half_day(self, day):
        d = day(_rule("AA", FADE), day=HALF_DAY, contexts={"AA": _ctx("AA", tradable=False, skip_reason="early close")})
        assert [i.message for i in d.intents] == ["no trades today: early close"]

    def test_the_universe_is_the_active_rules_tickers(self, day):
        universe = day(_rule("AA", FADE), _rule("AA", FOLLOW), _rule("BB", FADE, mode="off")).strategy.universe()
        assert (universe.traded, universe.read) == (("AA",), ("QQQ",)) and universe.history_days == 110


def _history(day=DAY, price=100.0, sessions=70):
    """Flat 5-min bars before `day`: close 100, range 10."""
    days = [d for d in pd.bdate_range(end=pd.Timestamp(day) - timedelta(days=1), periods=sessions + 5)
            if d.date() not in (date(2026, 11, 26), date(2026, 9, 7))]
    index = pd.DatetimeIndex([d + timedelta(hours=9, minutes=30 + 5 * i) for d in days for i in range(78)]).tz_localize(ET)
    return pd.DataFrame({"Open": price, "High": price + 5, "Low": price - 5, "Close": price}, index=index)


def test_in_the_runner_with_real_prior_values_and_a_restart(tmp_path):
    """No stand-ins: history -> prior values -> signal -> position -> restart -> stop."""
    clock, notes = [_at("09:00")], []

    class Market:
        def __init__(self, frames):
            self.frames = frames

        def warmup(self, tickers, start, end):
            return self.frames

    def engine(frames):
        runner = StrategyRunner(HighGrowthTickerPatternsStrategy(_config(_rule("AA", FOLLOW), _rule("NEW", FADE))),
                                Market(frames), capital=30_000, slots=3, state_file=tmp_path / "state.json", trades_dir=tmp_path,
                                notify=notes.append, now=lambda: clock[0])
        runner.prepare()
        return runner

    past = _history()
    runner = engine({"AA": past, "QQQ": past})
    assert runner.strategy.day["AA"].adr == pytest.approx(10) and runner.strategy.day["AA"].tradable
    assert notes == ["[strategy engine] not traded today: NEW (0 sessions of history, 21 needed)"]
    today = []
    for start, close in (("09:30", 102.0), ("09:55", 104.0)):
        clock[0] = _at(start) + timedelta(minutes=5, seconds=1)
        today.append((_at(start), close))
        runner._on_bar("AA", dict(time=_at(start), open=102.0, high=105.0, low=101.0, close=close))
    position, = runner.open_positions()
    assert (position.ticker, position.shares, float(position.hard_stop_price)) == ("AA", 96, 101.0)

    clock[0] = _at("10:06")
    today.append((_at("10:00"), 100.0))
    index = pd.DatetimeIndex([stamp for stamp, _ in today])
    frame = pd.DataFrame({"Open": 102.0, "High": 105.0, "Low": 99.0, "Close": [c for _, c in today]}, index=index)
    again = engine({"AA": pd.concat([past, frame]), "QQQ": past})
    assert again.open_positions() == []
    assert again.positions[f"AA|gap_follow|{_at('09:55').isoformat()}"].exit_reason == "stop"
    assert again.strategy.status == {"AA": "done"}


class TestOfficialCloses:
    """The day's helper has a prior close of 100 for every ticker."""

    def _start(self, day, answer):
        d = day(_rule("AA", FADE), _rule("BB", FADE))
        d.strategy = HighGrowthTickerPatternsStrategy(d.config, answer)
        d.strategy.sink = d.take
        d.intents.clear()
        d.strategy.start_session(SessionContext(DAY, time(16), False, time(15, 55), d.bars, lambda: d.clock))
        return d, [i.message for i in d.of(SYSTEM)]

    def test_a_close_that_is_too_far_off_stops_the_ticker(self, day):
        asked = []
        d, said = self._start(day, lambda tickers, on: asked.append((tuple(tickers), on)) or {"AA": 102.0, "BB": 100.9})
        prior = d.strategy.day["BB"].prior_close
        assert prior == 100 and not d.strategy.day["AA"].tradable and d.strategy.day["BB"].tradable
        assert said == ["not traded today: AA (prior close 100.00, officially 102.00)"]
        (tickers, on), = asked
        assert tickers == ("AA", "BB") and on < DAY

    def test_without_an_answer_the_book_trades(self, day):
        def fails(tickers, on):
            raise ConnectionError("secret")
        d, said = self._start(day, fails)
        assert all(ctx.tradable for ctx in d.strategy.day.values())
        assert said == ["the prior closes were not checked, no official ones (ConnectionError)"]

    def test_one_that_is_missing_is_named(self, day):
        d, said = self._start(day, lambda tickers, on: {"AA": 100.0})
        assert d.strategy.day["BB"].tradable and said == ["the prior close was not checked, no official one: BB"]
