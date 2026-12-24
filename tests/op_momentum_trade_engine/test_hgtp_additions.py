import copy
import json
from dataclasses import replace
from datetime import date, time
from pathlib import Path

import pandas as pd
import pytest

import alpha_tech_tracker.op_momentum_strategy as op
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts import hgtp_replay
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.book import DailyBook
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.config import ConfigError, parse_config
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.ranks import FixedRanks
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.rules import RuleSpec, Signal
from alpha_tech_tracker.op_momentum_strategy.strategies.additions import Addition, AdditionRule, Additions, Position
from alpha_tech_tracker.op_momentum_strategy.strategies.daily_context import FLAT, UP, DayContext

RAW = json.loads((Path(op.__path__[0]) / "monitor_configs" / "2026-12-22_hgtp.json").read_text())
T0935, T0945, T1000, T1030 = time(9, 35), time(9, 45), time(10), time(10, 30)
IDLE = AdditionRule("idle", "idle", 2, no_more_entries=True)
THIRD = AdditionRule("third", "backup", 3, latest=T1000)


def _day(*rules, backup=30_000, max_position=2.0):
    return Additions(rules, 30_000, 3, backup, max_position)


def _money(additions):
    return {(a.rule.name, a.ticker): round(a.money, 2) for a in additions}


A, B, C = Position("A", 10_000, T0935), Position("B", 9_000, T1000), Position("C", 10_000, T1000)


def test_idle_money_waits_until_nothing_else_can_be_entered():
    day = _day(IDLE)
    assert day.decide(T1000, 2, True, [A, B]) == []
    assert _money(day.decide(T1030, 2, False, [A, B])) == {("idle", "A"): 5_000, ("idle", "B"): 5_000}


def test_idle_money_goes_to_the_one_still_open():
    assert _money(_day(IDLE).decide(T1000, 2, False, [A])) == {("idle", "A"): 10_000}


@pytest.mark.parametrize("trades", [1, 3])
def test_the_number_of_trades_has_to_be_exact(trades):
    assert _day(IDLE).decide(T1000, trades, False, [A]) == []


def test_a_share_of_the_idle_money():
    rule = AdditionRule("half", "idle", 1, no_more_entries=True, share=0.5)
    assert _money(_day(rule, max_position=3).decide(T0935, 1, False, [A])) == {("half", "A"): 10_000}


@pytest.mark.parametrize("multiple,backup,expected", [
    (0.5, 30_000, (5_000, 4_500)), (1.0, 30_000, (10_000, 9_000)), (1.5, 90_000, (15_000, 13_500)),
    (3.0, 90_000, (30_000, 27_000))])
def test_a_multiple_is_added_to_what_the_position_cost(multiple, backup, expected):
    rule = AdditionRule("third", "backup", 3, multiple=multiple)
    out = _day(rule, backup=backup, max_position=4).decide(T1000, 3, False, [A, B])
    assert tuple(a.money for a in out) == expected


def test_only_the_positions_just_opened():
    rule = AdditionRule("third", "backup", 3, into="just_opened")
    assert [a.ticker for a in _day(rule).decide(T1000, 3, False, [A, B, C])] == ["B", "C"]


def test_too_late_for_the_third_trade():
    assert _day(THIRD).decide(T1030, 3, False, [A]) == []


def test_too_little_backup_money_shrinks_every_part_alike():
    out = _day(THIRD, backup=14_500).decide(T1000, 3, False, [A, B, C])
    assert _money(out) == {("third", "A"): 5_000, ("third", "B"): 4_500, ("third", "C"): 5_000}


def test_max_position_counts_everything_added():
    first = AdditionRule("first", "backup", 3, multiple=0.8)
    second = AdditionRule("second", "backup", 3, multiple=0.8)
    assert _money(_day(first, second).decide(T1000, 3, False, [A])) == {("first", "A"): 8_000, ("second", "A"): 2_000}
    assert _money(_day(first).decide(T1000, 3, False, [Position("A", 10_000, T0935, added=6_000)])) == {
        ("first", "A"): 4_000}


def test_a_source_is_shared_by_its_rules():
    rules = [AdditionRule(n, "backup", 3) for n in ("one", "two")]
    out = _day(*rules, backup=12_000, max_position=4).decide(T1000, 3, False, [A])
    assert _money(out) == {("one", "A"): 10_000, ("two", "A"): 2_000}


def test_a_shadow_rule_uses_no_money_and_sees_none_used():
    shadow = AdditionRule("shadow", "backup", 3, mode="shadow")
    for rules in ((shadow, THIRD), (THIRD, shadow)):
        assert _money(_day(*rules, backup=10_000).decide(T1000, 3, False, [A])) == {
            ("shadow", "A"): 10_000, ("third", "A"): 10_000}


def test_a_rule_that_is_off_does_nothing():
    assert _day(AdditionRule("x", "backup", 3, mode="off")).decide(T1000, 3, False, [A]) == []


def test_once_a_day_also_after_a_restart_and_with_nothing_to_add_to():
    day = _day(THIRD)
    assert day.decide(T0945, 3, False, []) == []
    again = _day(THIRD)
    again.restore(json.loads(json.dumps(day.state())))
    assert again.decide(T1000, 3, False, [A]) == []


def test_used_money_survives_a_restart():
    first, second = AdditionRule("one", "backup", 2), AdditionRule("two", "backup", 3)
    day = _day(first, second, backup=12_000, max_position=4)
    day.decide(T0935, 2, True, [A])
    again = _day(first, second, backup=12_000, max_position=4)
    again.restore(json.loads(json.dumps(day.state())))
    assert _money(again.decide(T1000, 3, False, [C])) == {("two", "C"): 2_000}


def _ctx(ticker, stage=FLAT, tradable=True):
    return DayContext(ticker=ticker, session=date(2026, 12, 1), tradable=tradable, skip_reason=None, prior_open=1,
                      prior_high=1, prior_low=1, prior_close=1, close_before_prior=1, raw_prior_close=1, adr=1, prior_adr=1,
                      ma20=1, ma50=1, stage=stage)


def _rule(ticker, entry, **more):
    return RuleSpec(ticker, "gap_fade", entry, params={"gap_adr": 0.5}, **more)


@pytest.mark.parametrize("rule,ctx,possible", [
    (_rule("M", T1030, stage="up"), _ctx("M", UP), True),
    (_rule("M", T1030, stage="up"), _ctx("M"), False),
    (_rule("M", T1030), _ctx("M", tradable=False), False),
    (_rule("M", T1000), _ctx("M"), False),
    (_rule("M", T1030, mode="shadow"), _ctx("M"), False),
    (_rule("M", T1030), _ctx("X"), False),
    (_rule("DONE", T1030), _ctx("DONE"), False)])
def test_whether_more_entries_are_possible(rule, ctx, possible):
    book = DailyBook(3, FixedRanks())
    book.select([Signal(_rule("DONE", T0935), 1, 100.0, None)], lambda s: None)
    assert book.more_entries([rule], {ctx.ticker: ctx}, T1000) is possible


def test_no_more_entries_without_a_slot():
    book = DailyBook(1, FixedRanks())
    book.select([Signal(_rule("DONE", T0935), 1, 100.0, None)], lambda s: None)
    assert not book.more_entries([_rule("M", T1030)], {"M": _ctx("M")}, T1000)


def test_the_checked_in_additions():
    config = parse_config(RAW)
    assert (config.backup_capital, config.max_position) == (30_000, 2.0)
    assert config.additions == (
        AdditionRule("idle_slot", "idle", 2, no_more_entries=True),
        AdditionRule("third_trade", "backup", 3, latest=T1000, into="just_opened"),
        AdditionRule("third_trade_all", "backup", 3, latest=T1000, mode="shadow"))


def test_without_additions():
    raw = {k: v for k, v in RAW.items() if k not in ("additions", "backup_capital", "max_position")}
    config = parse_config(raw)
    assert config.additions == () and config.backup_capital == 0


@pytest.mark.parametrize("edit,message", [
    (lambda c: c.update(backup_capital=0), "needs backup_capital"),
    (lambda c: c.update(backup_capital=-1), "backup_capital"),
    (lambda c: c.update(backup_capital=None), "backup_capital"),
    (lambda c: c.update(max_position=1.5), "max_position is 1.5"),
    (lambda c: c.update(max_position=0.5), "max_position"),
    (lambda c: c.update(max_position="2"), "max_position"),
    (lambda c: c.update(additions={}), "list"),
    (lambda c: c.update(additions=["x"]), "object"),
    (lambda c: c["additions"].append(c["additions"][0]), "same name"),
    (lambda c: c["additions"][0].update(source="cash"), "source"),
    (lambda c: c["additions"][0].update(name=" "), "name"),
    (lambda c: c["additions"][0].update(share=1.1), "share"),
    (lambda c: c["additions"][0].update(share=0), "share"),
    (lambda c: c["additions"][0].update(multiple=1.0), "unknown multiple"),
    (lambda c: c["additions"][0].pop("share"), "missing share"),
    (lambda c: c["additions"][0]["when"].update(trades=3), "no slot is idle"),
    (lambda c: c["additions"][0]["when"].update(trades=0), "trades"),
    (lambda c: c["additions"][0]["when"].update(trades=True), "trades"),
    (lambda c: c["additions"][0]["when"].update(no_more_entries=1), "no_more_entries"),
    (lambda c: c["additions"][0]["when"].update(no_more_entries=False), "needs no_more_entries"),
    (lambda c: c["additions"][0]["when"].pop("no_more_entries"), "needs no_more_entries"),
    (lambda c: c["additions"][0].update(into="just_opened"), "misses the trades"),
    (lambda c: c["additions"][1]["when"].update(no_more_entries=True), "misses the trades"),
    (lambda c: c["additions"][0]["when"].update(profit=1), "unknown profit"),
    (lambda c: c["additions"][0].update(when=None), "when"),
    (lambda c: c["additions"][1].update(multiple=-1), "multiple"),
    (lambda c: c["additions"][1].update(multiple=float("nan")), "multiple"),
    (lambda c: c["additions"][1].update(multiple=3.0), "makes a position 4 slots"),
    (lambda c: c["additions"][1].update(into="winners"), "into"),
    (lambda c: c["additions"][1].update(mode="on"), "mode"),
    (lambda c: c["additions"][1]["when"].update(latest="10:03"), "latest"),
    (lambda c: c["additions"][1]["when"].update(trades=4), "never 4 trades"),
])
def test_wrong_additions_are_refused(edit, message):
    raw = copy.deepcopy(RAW)
    edit(raw)
    with pytest.raises(ConfigError, match=message):
        parse_config(raw)


def test_doubling_gives_the_same_shares_again():
    for price in (33.1, 7.07, 181.23, 1003.9):
        for shares in range(1, 300):
            assert Addition(THIRD, "A", shares * price).shares(price) == shares
    assert Addition(THIRD, "A", 99.99).shares(100.0) == 0


@pytest.mark.parametrize("positions", [
    [A, A], [Position("A", 0, T1000)], [Position("A", float("nan"), T1000)], [Position("A", float("inf"), T1000)],
    [Position("A", 1, T1000, added=float("nan"))]])
def test_positions_that_make_no_sense_are_an_error_and_use_nothing_up(positions):
    day = _day(THIRD)
    with pytest.raises(ValueError):
        day.decide(T1000, 3, False, positions)
    assert day.state() == {"done": [], "used": {"idle": 0.0, "backup": 0.0}}


# --- the replay ---

def _session(closes, low=None):
    """5-min bars from 09:30, flat but for their closes."""
    return {time(9 + (30 + 5 * i) // 60, (30 + 5 * i) % 60): dict(open=100.0, high=c, low=low or c, close=c)
            for i, c in enumerate(closes)}


def _later(closes, side=1, stop=None, low=None):
    signal = Signal(_rule("A", T0935), side, closes[0], stop)
    ctx = replace(_ctx("A"), prior_close=100.0, prior_low=100.0, close_before_prior=100.0)
    own = _session(closes, low)
    trade = hgtp_replay.run_trade(signal, date(2026, 12, 1), own, time(15, 40))
    return hgtp_replay._later(signal, own, trade, ctx, [T0935, T0945, T1000])


def test_money_can_be_added_at_the_bar_that_ends_at_the_entry_time():
    assert _later([100, 101, 102, 103, 104, 105, 106]) == {T0935: (100, None), T0945: (102, None), T1000: (105, None)}


def test_not_on_the_bar_that_stops_the_trade_or_later():
    assert set(_later([100, 101, 90, 90, 90, 90, 90], stop=95.0)) == {T0935}


def test_a_short_that_has_become_restricted_is_named():
    later = _later([100, 99, 98, 89, 92, 92, 92], side=-1)
    assert later[T0945][1] is None and later[T1000][1] == "short-sale restriction"


def _added(rules, trades, factor=1.0, entry=T1000):
    """The rows of one entry time. trades: {ticker: (side, exit price, refusal)}, all entered at 10:00 at 100."""
    taken = {t: Signal(_rule(t, T1000), side, 100.0 / factor, None) for t, (side, _, _) in trades.items()}
    facts = {taken[t].key: dict(entry=100.0, exit=out, cost=0.15, factor=factor, later={entry: (100.0 / factor, refusal)})
             for t, (_, out, refusal) in trades.items()}
    return pd.DataFrame(hgtp_replay._add(_day(*rules), entry, False, taken, facts, {}, pd.Timestamp("2026-12-01")))


def test_an_addition_earns_the_move_less_the_cost():
    rows = _added([THIRD], {"A": (1, 102.0, None), "B": (-1, 102.0, None), "C": (1, 102.0, "short-sale restriction")})
    assert list(rows.ticker) == ["A", "B"] and list(rows.shares) == [100, 100]
    assert list(rows.usd_whole) == pytest.approx([185.0, -215.0])


def test_a_later_split_does_not_change_an_addition():
    plain, split = (_added([THIRD], {t: (1, 102.0, None) for t in "ABC"}, factor) for factor in (1.0, 10.0))
    pd.testing.assert_frame_equal(plain, split)


def test_the_summary_keeps_shadow_money_apart():
    config = parse_config(RAW)
    day = pd.Timestamp("2026-12-01")
    taken = pd.DataFrame(dict(day=[day], entry=[100.0], pct=[1.0]))
    added = pd.DataFrame(dict(day=[day, day], addition=["third_trade", "third_trade_all"], mode=["live", "shadow"],
                              money=[10_000.0, 30_000.0], usd_whole=[50.0, 700.0]))
    lines = hgtp_replay.additions_summary(config, taken, added).splitlines()
    assert "all live" in lines[-1] and "+150 " in lines[-1] and "added $+50 " in lines[-1]
    assert "shadow" in lines[3] and "+800 " in lines[3]


def test_a_trade_too_expensive_for_its_slot_gets_no_money():
    signal = Signal(_rule("A", T1000), 1, 100.0, None)
    facts = {signal.key: dict(entry=20_000.0, exit=20_100.0, cost=0.15, factor=200.0, later={T1000: (100.0, None)})}
    assert hgtp_replay._add(_day(THIRD), T1000, False, {"A": signal}, facts, {}, pd.Timestamp("2026-12-01")) == []
