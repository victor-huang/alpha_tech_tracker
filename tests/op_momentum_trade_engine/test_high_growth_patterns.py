"""The high-growth ticker patterns strategy: rules, trades, book, ranks, config, slots and the short-sale check."""
import copy
import json
from dataclasses import replace
from datetime import date, datetime, time
from pathlib import Path

import numpy as np
import pytest

import alpha_tech_tracker.op_momentum_strategy as op
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns import book as book_module
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.book import DailyBook
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.config import ConfigError, load_config, parse_config
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.ranks import FixedRanks, RollingRanks
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.rules import RuleSpec, Signal, evaluate
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.trades import LAST_STOP_BAR, PatternTrade
from alpha_tech_tracker.op_momentum_strategy.strategies.checks import (
    RESTRICTED, SPLIT, entry_refusal, short_sale_restricted, split_suspected,
)
from alpha_tech_tracker.op_momentum_strategy.strategies.daily_context import DOWN, FLAT, UP, DayContext
from alpha_tech_tracker.op_momentum_strategy.strategies.slots import EvenSlots

CONFIG_FILE = Path(op.__path__[0]) / "monitor_configs" / "2026-12-22_hgtp.json"
CONFIG = load_config(CONFIG_FILE)
RAW = json.loads(CONFIG_FILE.read_text())
WITH_DELL = load_config(CONFIG_FILE.with_name("2026-12-28_hgtp.json"))  # DELL in place of CRWD
NOW = load_config(CONFIG_FILE.with_name("2026-12-31_hgtp.json"))  # and BE with two new rules
SPEC = {r.key: r for r in NOW.rules + WITH_DELL.rules + CONFIG.rules}
DAY = date(2026, 12, 1)


def _ctx(**changes):
    """Prior close 100, ADR 10, so the gap in ADR is (open - 100) / 10."""
    base = DayContext(ticker="X", session=DAY, tradable=True, skip_reason=None, prior_open=100, prior_high=105,
                      prior_low=95, prior_close=100, close_before_prior=100, raw_prior_close=100, adr=10, prior_adr=10,
                      ma20=100, ma50=100, stage=FLAT)
    return replace(base, **changes)


def _bars(open_, closes):
    """{start time: bar}: the first bar opens at open_; closes = {"09:30": close, ...}."""
    out = {}
    for text, close in closes.items():
        out[time.fromisoformat(text)] = {"open": open_, "high": max(open_, close), "low": min(open_, close),
                                         "close": close}
    return out


def _side(key, ctx, own, qqq=None):
    spec = SPEC[key]
    signal = evaluate(spec, ctx, {spec.ticker: own, "QQQ": qqq or {}})
    return signal.side if signal else 0


@pytest.mark.parametrize("key,open_,close,side", [
    ("BE:gap_fade", 105.1, 106, 0), ("BE:gap_fade", 94.9, 94, 1), ("BE:gap_fade", 105, 106, 0),
    ("PLTR:gap_fade", 94.9, 94, 1), ("PLTR:gap_fade", 105.1, 106, 0),
    ("CRWD:gap_down_bounce", 94.9, 95, 1), ("CRWD:gap_down_bounce", 94.9, 94.9, 0),
    ("CRWD:gap_down_bounce", 95, 96, 0), ("CRWD:gap_down_bounce", 105.1, 106, 0),
])
def test_gap_rules_at_0935(key, open_, close, side):
    assert _side(key, _ctx(), _bars(open_, {"09:30": close})) == side


@pytest.mark.parametrize("prior_open,stage,side", [
    (91.9, DOWN, -1), (108.1, DOWN, 1), (92, DOWN, 0), (91.9, FLAT, 0), (91.9, UP, 0),
])
def test_prior_big_fade(prior_open, stage, side):
    assert _side("ALAB:prior_big_fade", _ctx(prior_open=prior_open, stage=stage), _bars(100, {"09:30": 101})) == side


@pytest.mark.parametrize("prior_low,stage,side", [(99, DOWN, 1), (98, DOWN, 0), (99, UP, 0)])
def test_prior_weak_close_buy(prior_low, stage, side):
    ctx = _ctx(prior_low=prior_low, prior_high=prior_low + 10, stage=stage)
    assert _side("ALAB:prior_weak_close_buy", ctx, _bars(100, {"09:30": 101})) == side


@pytest.mark.parametrize("close,qqq,side", [(101, 501, 1), (101, 499, 0), (99, 501, 0), (100, 501, 0), (99, 499, 0)])
def test_qqq_agree_long(close, qqq, side):
    assert _side("APP:qqq_agree_long", _ctx(), _bars(100, {"09:30": 90, "09:40": close}),
                 _bars(500, {"09:30": 510, "09:40": qqq})) == side


@pytest.mark.parametrize("close,qqq,stage,side", [(99, 501, UP, 1), (99, 501, FLAT, 0), (101, 501, UP, 0),
                                                  (99, 499, UP, 0)])
def test_qqq_catchup_long(close, qqq, stage, side):
    assert _side("MRNA:qqq_catchup_long", _ctx(stage=stage), _bars(100, {"09:30": 110, "10:25": close}),
                 _bars(500, {"09:30": 490, "10:25": qqq})) == side


@pytest.mark.parametrize("open_,close,ma20,follow,agree", [
    (101.7, 102, 99, 1, 1), (101.7, 102, 101, 1, 0), (101.7, 101, 99, 0, 0), (101.6, 102, 99, 0, 0),
    (98.3, 98, 101, -1, -1), (98.3, 98, 99, -1, 0), (98.3, 99, 101, 0, 0), (101.7, 101.7, 99, 0, 0),
])
def test_gap_follow_and_gap_trend_agree(open_, close, ma20, follow, agree):
    bars = _bars(open_, {"09:30": 100, "09:55": close})
    assert _side("SNDK:gap_follow", _ctx(ma20=ma20), bars) == follow
    assert _side("QBTS:gap_trend_agree", _ctx(ma20=ma20), bars) == agree


@pytest.mark.parametrize("open_,close,side", [(102.6, 103, 1), (97.4, 98, 1), (102.6, 102.6, 0), (97.4, 97, 0), (102.5, 103, 0),
                                              (97.5, 98, 0)])
def test_gap_first_bar_up_long(open_, close, side):
    assert _side("DELL:gap_first_bar_up_long", _ctx(), _bars(open_, {"09:30": close})) == side


@pytest.mark.parametrize("prior_low,close,side", [(92, 99, -1), (92, 101, 0), (92, 100, 0), (93, 99, 0), (95, 99, 0)])
def test_prior_strong_close_short(prior_low, close, side):
    ctx = _ctx(prior_low=prior_low, prior_high=prior_low + 10)  # closed at 100: 0.8, 0.7 and 0.5 of the range
    assert _side("DELL:prior_strong_close_short", ctx, _bars(100, {"09:30": 105, "09:55": close})) == side


@pytest.mark.parametrize("prior_open,open_,side", [(101, 94.9, 1), (99, 94.9, 0), (100, 94.9, 0), (101, 95, 0), (101, 106, 0)])
def test_down_day_gap_down_buy(prior_open, open_, side):
    assert _side("BE:down_day_gap_down_buy", _ctx(prior_open=prior_open), _bars(open_, {"09:30": 90})) == side


@pytest.mark.parametrize("prior_open,open_,stage,side", [(99, 99.9, DOWN, -1), (99, 90, DOWN, -1), (101, 99.9, DOWN, 0), (100, 99.9, DOWN, 0),
                                                         (99, 100, DOWN, 0), (99, 101, DOWN, 0), (99, 99.9, FLAT, 0), (99, 99.9, UP, 0)])
def test_up_day_gap_down_short(prior_open, open_, stage, side):
    """Whatever the price did since the open."""
    for price in (85, 110):
        assert _side("BE:up_day_gap_down_short", _ctx(prior_open=prior_open, stage=stage), _bars(open_, {"09:30": 100, "09:40": price})) == side


def test_entry_price_and_stop():
    signal = evaluate(SPEC["SNDK:gap_follow"], _ctx(), {"SNDK": _bars(98, {"09:30": 97, "09:55": 96})})
    assert (signal.side, signal.entry_price, signal.stop) == (-1, 96, 99)
    signal = evaluate(replace(SPEC["BE:gap_fade"], side="both"), _ctx(), {"BE": _bars(110, {"09:30": 111})})
    assert (signal.side, signal.entry_price, signal.stop) == (-1, 111, None)


def test_no_signal_without_the_bars_or_on_a_skipped_ticker():
    spec, bars = SPEC["APP:qqq_agree_long"], _bars(100, {"09:30": 101, "09:40": 101})
    assert evaluate(spec, _ctx(), {"APP": bars, "QQQ": bars})
    assert evaluate(spec, _ctx(tradable=False, skip_reason="early close"), {"APP": bars, "QQQ": bars}) is None
    for missing in ({"APP": bars}, {"QQQ": bars}, {"APP": _bars(100, {"09:30": 101}), "QQQ": bars},
                    {"APP": _bars(100, {"09:40": 101}), "QQQ": bars}):
        assert evaluate(spec, _ctx(), missing) is None


@pytest.mark.parametrize("spec", SPEC.values(), ids=lambda s: s.key)
def test_bars_after_the_decision_bar_change_nothing(spec):
    rng, fired = np.random.RandomState(7), 0
    times = [time(9 + (30 + 5 * k) // 60, (30 + 5 * k) % 60) for k in range(78)]
    for _ in range(300):
        def path(level):
            prices = level * (1 + np.cumsum(rng.normal(0, 0.01, 79)))
            return {t: {"open": o, "high": max(o, c), "low": min(o, c), "close": c}
                    for t, o, c in zip(times, prices, prices[1:])}
        bars = {spec.ticker: path(rng.uniform(85, 115)), "QQQ": path(500)}
        ctx = _ctx(ma20=rng.uniform(90, 110), prior_open=rng.uniform(85, 115), prior_low=rng.uniform(95, 100), prior_high=rng.uniform(100, 105),
                   stage={"up": UP, "down": DOWN, "all": FLAT}[spec.stage])
        cut = {name: {t: b for t, b in x.items() if t <= spec.decision_bar} for name, x in bars.items()}
        signal = evaluate(spec, ctx, bars)
        assert evaluate(spec, ctx, cut) == signal
        fired += signal is not None
    assert fired > 10


# --- trades ---------------------------------------------------------------


def test_the_last_stop_check_is_the_1540_bar_unless_told_otherwise():
    assert LAST_STOP_BAR == time(15, 40) == _trade().last_stop_bar
    assert not _trade().on_bar(datetime(2026, 12, 1, 15, 45), 50)
    assert _trade(last_stop_bar=None).on_bar(datetime(2026, 12, 1, 15, 45), 50)


def _trade(side=1, stop=97.0, **more):
    return PatternTrade("SNDK", "gap_follow", side, datetime(2026, 12, 1, 9, 55), 100.0, stop, **more)


def test_a_stop_needs_a_close_beyond_it():
    trade = _trade()
    assert not trade.on_bar(datetime(2026, 12, 1, 9, 55), 90)  # the decision bar itself
    assert not trade.on_bar(datetime(2026, 12, 1, 10, 0), 97.0)  # touched only
    assert trade.on_bar(datetime(2026, 12, 1, 10, 5), 96.5)
    assert (trade.exit_price, trade.exit_reason, trade.exit_time) == (96.5, "stop", datetime(2026, 12, 1, 10, 5))
    assert not trade.on_bar(datetime(2026, 12, 1, 10, 10), 90)
    trade.close_at(datetime(2026, 12, 1, 15, 55), 120)
    assert trade.exit_price == 96.5


def test_a_short_stops_above():
    trade = _trade(side=-1, stop=103.0)
    assert not trade.on_bar(datetime(2026, 12, 1, 10, 0), 103.0)
    assert trade.on_bar(datetime(2026, 12, 1, 10, 5), 103.1)


def test_no_stop_check_after_the_last_stop_bar():
    trade = _trade(last_stop_bar=time(15, 40))
    assert not trade.on_bar(datetime(2026, 12, 1, 15, 45), 50)
    trade.close_at(datetime(2026, 12, 1, 15, 55), 51)
    assert (trade.exit_reason, trade.exit_price) == ("close", 51)
    assert _trade(last_stop_bar=time(15, 40)).on_bar(datetime(2026, 12, 1, 15, 40), 50)


def test_a_trade_without_a_stop_is_held():
    assert not _trade(stop=None).on_bar(datetime(2026, 12, 1, 10, 0), 1)


def test_a_trade_with_an_exit_time_ends_with_the_bar_before_it():
    trade = _trade(stop=None, exit_at=time(14, 0))
    assert not trade.on_bar(datetime(2026, 12, 1, 9, 55), 99) and not trade.on_bar(datetime(2026, 12, 1, 13, 50), 101)
    assert trade.on_bar(datetime(2026, 12, 1, 13, 55), 102)
    assert (trade.exit_price, trade.exit_reason, trade.exit_time) == (102, "time", datetime(2026, 12, 1, 13, 55))
    late = _trade(stop=None, exit_at=time(14, 0))  # the bar of 13:55 never came
    assert late.on_bar(datetime(2026, 12, 1, 14, 5), 103) and late.exit_reason == "time"
    stopped = _trade(exit_at=time(14, 0))
    assert stopped.on_bar(datetime(2026, 12, 1, 13, 55), 90) and stopped.exit_reason == "stop"


def test_a_trade_saved_before_exit_times_existed_is_still_read():
    d = _trade().to_dict()
    del d["exit_at"]
    assert PatternTrade.from_dict(d) == _trade()


@pytest.mark.parametrize("trade", [_trade(), _trade(stop=None, last_stop_bar=time(15, 40)), _trade(exit_at=time(14, 0))])
def test_trade_round_trip(trade):
    assert PatternTrade.from_dict(json.loads(json.dumps(trade.to_dict()))) == trade
    trade.close_at(datetime(2026, 12, 1, 15, 55), 101.0)
    assert PatternTrade.from_dict(json.loads(json.dumps(trade.to_dict()))) == trade


# --- book and ranks -------------------------------------------------------


def _signal(ticker, rank=0.0, side=1, rule="gap_fade", price=100.0, stop=None, mode="live"):
    return Signal(RuleSpec(ticker, rule, time(9, 35), rank=rank, mode=mode), side, price, stop)


def _outcomes(decisions):
    return {d.signal.key: d.outcome for d in decisions}


def test_the_best_scores_take_the_slots():
    signals = [_signal("A", 0.1), _signal("B", 0.9), _signal("C", 0.5), _signal("D", 0.5)]
    decisions = DailyBook(3, FixedRanks()).select(signals, lambda s: None)
    assert [d.signal.ticker for d in decisions if d.taken] == ["B", "C", "D"]
    assert _outcomes(decisions)["A:gap_fade"] == book_module.CAPPED


def test_an_earlier_entry_time_goes_first_whatever_the_score():
    book = DailyBook(1, FixedRanks())
    assert book.select([_signal("A", 0.1)], lambda s: None)[0].taken
    assert book.select([_signal("B", 0.9)], lambda s: None)[0].outcome == book_module.CAPPED


def test_a_refused_signal_leaves_its_slot_to_the_next():
    signals = [_signal("A", 0.9), _signal("B", 0.5)]
    decisions = DailyBook(1, FixedRanks()).select(signals, lambda s: "halted" if s.ticker == "A" else None)
    assert _outcomes(decisions) == {"A:gap_fade": "halted", "B:gap_fade": "taken"}


def test_a_failed_entry_frees_the_slot_but_not_the_ticker():
    book = DailyBook(1, FixedRanks())
    book.select([_signal("A")], lambda s: None)
    book.free_slot("A")
    book.free_slot("A")  # reported twice
    assert book.select([_signal("A")], lambda s: None)[0].outcome == book_module.TICKER_TRADED
    assert book.select([_signal("B")], lambda s: None)[0].taken
    book.free_slot("A")
    assert book.select([_signal("C")], lambda s: None)[0].outcome == book_module.CAPPED


def test_a_shadow_rule_is_reported_but_never_entered():
    sent = []
    signals = [_signal("A", 0.9, mode="shadow"), _signal("A", 0.1, rule="other"), _signal("B", 0.2)]
    decisions = DailyBook(2, FixedRanks()).select(signals, lambda s: sent.append(s.key))
    assert sent == ["B:gap_fade", "A:other"]  # the same trade as the shadow rule's, and still a trade of its own
    assert _outcomes(decisions) == {"A:gap_fade": book_module.SHADOW, "A:other": "taken", "B:gap_fade": "taken"}


def test_an_entry_on_its_way_counts_as_entered():
    book, seen = DailyBook(2, FixedRanks()), []

    def crash(signal):
        seen.append(book.state())
        raise TimeoutError

    with pytest.raises(TimeoutError):
        book.select([_signal("A")], crash)
    assert seen == [{"holders": ["A"], "traded": ["A"]}] and book.state() == seen[0]
    assert book.select([_signal("A")], lambda s: None)[0].outcome == book_module.TICKER_TRADED
    assert book.select([_signal("B")], lambda s: "refused")[0].outcome == "refused"
    assert book.state() == seen[0]


def test_a_book_goes_on_after_a_restart():
    book = DailyBook(3, FixedRanks())
    book.select([_signal("A"), _signal("B")], lambda s: None)
    book.free_slot("B")
    after = DailyBook(3, FixedRanks())
    after.restore(json.loads(json.dumps(book.state())))
    assert after.used == 1
    decisions = after.select([_signal(t) for t in "ABCDE"], lambda s: None)
    assert [d.outcome for d in decisions] == [book_module.TICKER_TRADED] * 2 + ["taken"] * 2 + [book_module.CAPPED]


def test_two_rules_with_the_same_trade_count_once():
    fade, weak = _signal("ALAB", 0.1, rule="prior_big_fade"), _signal("ALAB", 0.9, rule="prior_weak_close_buy")
    decisions = DailyBook(3, FixedRanks()).select([fade, weak], lambda s: None)
    assert _outcomes(decisions) == {"ALAB:prior_big_fade": "taken",
                                    "ALAB:prior_weak_close_buy": book_module.SAME_TRADE}
    assert [d.score for d in decisions if not d.taken] == [None]


def test_one_position_per_ticker():
    short, long = _signal("ALAB", 0.9, side=-1, rule="prior_big_fade"), _signal("ALAB", 0.1, rule="other")
    decisions = DailyBook(3, FixedRanks()).select([short, long], lambda s: None)
    assert [d.outcome for d in decisions] == ["taken", book_module.TICKER_TRADED]


def test_rolling_ranks_count_from_five_signals():
    ranks, spec = RollingRanks(), SPEC["BE:gap_fade"]
    for pct in (1, 2, 3, 4):
        ranks.record(spec, pct)
    assert ranks.score(spec) == 0
    ranks.record(spec, 5)
    assert ranks.score(spec) == 3
    assert ranks.score(SPEC["APP:qqq_agree_long"]) == 0


# --- config ---------------------------------------------------------------


def test_the_checked_in_config():
    assert len(CONFIG.rules) == 12 and len(CONFIG.tickers) == 11
    assert (CONFIG.capital, CONFIG.slots, CONFIG.exit_mode, CONFIG.reference_tickers) == (30000, 3, "timed", ("QQQ",))
    assert SPEC["MRNA:qqq_catchup_long"].decision_bar == time(10, 25)


def test_the_most_shares_an_order_may_have():
    assert CONFIG.max_shares is None and parse_config({**RAW, "max_shares": 1}).max_shares == 1


def test_the_config_with_dell():
    assert len(WITH_DELL.rules) == 13 and len(WITH_DELL.tickers) == 11
    assert set(WITH_DELL.tickers) ^ set(CONFIG.tickers) == {"DELL", "CRWD"}
    assert {r.key: r.exit for r in WITH_DELL.rules if r.exit} == {"DELL:gap_first_bar_up_long": time(14, 0)}
    assert WITH_DELL.additions == CONFIG.additions and SPEC["DELL:prior_strong_close_short"].side == "short"
    assert next(r for r in WITH_DELL.rules if r.ticker == "BE").side == "long"


def test_the_config_with_the_new_rules_of_be():
    be = {r.rule: r for r in NOW.rules if r.ticker == "BE"}
    assert {name: (r.mode, r.side, r.entry, r.stage, r.stop_adr, r.exit) for name, r in be.items()} == {
        "down_day_gap_down_buy": ("live", "long", time(9, 35), "all", None, None),
        "up_day_gap_down_short": ("live", "short", time(9, 45), "down", None, None),
        "gap_fade": ("shadow", "long", time(9, 35), "all", None, None)}
    assert [r for r in NOW.rules if r.ticker != "BE"] == [r for r in WITH_DELL.rules if r.ticker != "BE"]
    assert (NOW.additions, NOW.capital, NOW.slots) == (WITH_DELL.additions, WITH_DELL.capital, WITH_DELL.slots)


def _edited(edit):
    raw = copy.deepcopy(RAW)
    edit(raw)
    return raw


@pytest.mark.parametrize("edit,message", [
    (lambda c: c.pop("account"), "missing account"),
    (lambda c: c.update(slot=3), "unknown slot"),
    (lambda c: c.update(capital=0), "capital"),
    (lambda c: c.update(slots=2.5), "slots"),
    (lambda c: c.update(max_shares=0), "max_shares"),
    (lambda c: c.update(max_shares=1.0), "max_shares"),
    (lambda c: c.update(allocation="weighted"), "allocation"),
    (lambda c: c.update(exit={"mode": "late"}), "exit mode"),
    (lambda c: c.update(restrictions={"short_action": "put"}), "short_action"),
    (lambda c: c.update(reference_tickers=[]), "reference_tickers"),
    (lambda c: c.update(reference_tickers=["QQQ", "BE"]), "only read"),
    (lambda c: c["rules"].append(c["rules"][0]), "listed twice"),
    (lambda c: c["rules"][0].update(rule="gap_fad"), "no such rule type"),
    (lambda c: c["rules"][0].update(params={}), "params"),
    (lambda c: c["rules"][0].update(params={"gap_adr": 0.2, "x": 1}), "params"),
    (lambda c: c["rules"][0].update(stop_adr=-1), "stop_adr"),
    (lambda c: c["rules"][0].update(entry="9:35"), "entry"),
    (lambda c: c["rules"][0].update(entry="09:33"), "entry"),
    (lambda c: c["rules"][0].update(entry="09:30"), "entry"),
    (lambda c: c["rules"][0].update(entry="15:55"), "entry"),
    (lambda c: c["rules"][0].update(exit="10:00"), "exit has to come after"),
    (lambda c: c["rules"][0].update(exit="14:02"), "exit has to be the end"),
    (lambda c: c["rules"][0].update(exit="16:00"), "exit has to be the end"),
    (lambda c: c["rules"][0].update(rule="prior_strong_close_short", params={"range_share": 0.7}, side="long"), "only ever shorts"),
    (lambda c: c["rules"][0].update(side="buy"), "side"),
    (lambda c: c["rules"][0].update(stage="ma-up"), "stage"),
    (lambda c: c["rules"][0].update(mode="on"), "mode"),
    (lambda c: c["rules"][0].update(rank=None), "rank"),
    (lambda c: c["rules"][0].update(enabled=True), "unknown enabled"),
    (lambda c: c.update(exit=None), "exit has to be an object"),
    (lambda c: c.update(restrictions=[]), "restrictions has to be an object"),
    (lambda c: c.update(account=""), "account"),
    (lambda c: c.update(account=None), "account"),
    (lambda c: c.update(capital=float("nan")), "capital"),
    (lambda c: c.update(capital=float("inf")), "capital"),
    (lambda c: c.update(reference_tickers="QQQ"), "list"),
    (lambda c: c.update(reference_tickers=["qqq"]), "capitals"),
    (lambda c: c.update(rules=None), "list"),
    (lambda c: c.update(rules=["BE"]), "object"),
    (lambda c: c.update(rules=[]), "none is live"),
    (lambda c: c["rules"][0].update(side=["long"]), "side"),
    (lambda c: c["rules"][5].update(params={"range_share": 1.01}), "share"),
    (lambda c: c["rules"][6].update(side="short"), "only ever buys"),
    (lambda c: c["rules"][0].update(ticker="qbts"), "capitals"),
    (lambda c: c["rules"][0].update(ticker=" QBTS"), "capitals"),
    (lambda c: c["rules"][0].update(rule=["gap_fade"]), "no such rule type"),
    (lambda c: c["rules"][0].update(params=None), "params"),
    (lambda c: c["rules"][0].update(params={"gap_adr": -0.16}), "positive"),
    (lambda c: c["rules"][0].update(params={"gap_adr": float("nan")}), "positive"),
    (lambda c: c["rules"][0].update(stop_adr=float("inf")), "stop_adr"),
    (lambda c: c["rules"][0].update(rank=float("nan")), "rank"),
    (lambda c: c["rules"][0].update(entry="10:00:00.5"), "entry"),
    (lambda c: c["rules"][0].update(entry="10:00+00:00"), "entry"),
])
def test_a_wrong_config_is_refused(edit, message):
    with pytest.raises(ConfigError, match=message):
        parse_config(_edited(edit))


def test_a_rule_that_is_off_is_not_active():
    config = parse_config(_edited(lambda c: (c["rules"][3].update(mode="off"), c["rules"][6].update(mode="shadow"))))
    assert "BE" not in config.tickers and "CRWD" in config.tickers and len(config.active_rules) == 11


def test_a_broken_file_names_itself(tmp_path):
    path = tmp_path / "book.json"
    path.write_text("{")
    with pytest.raises(ConfigError, match="book.json"):
        load_config(path)


# --- shared parts ---------------------------------------------------------


@pytest.mark.parametrize("capital,price,shares", [(30000, 100, 100), (30000, 100.01, 99), (10000, 2167, 1),
                                                  (10000, 3334, 0)])
def test_even_slots(capital, price, shares):
    assert EvenSlots(capital, 3).shares(price) == shares


@pytest.mark.parametrize("low_today,prior_low,restricted", [
    (95, 95, False), (90, 95, True), (90.1, 95, False), (95, 180, True), (95, 181, False), (95, float("nan"), False),
])
def test_short_sale_restricted(low_today, prior_low, restricted):
    close_before_prior = 200 if prior_low > 100 else 100
    assert short_sale_restricted(low_today, 100, prior_low, close_before_prior) is restricted


@pytest.mark.parametrize("prior_close", [33.3, 71.13, 12.7, 1040.1, 0.7])
def test_a_drop_of_exactly_10_percent_is_restricted(prior_close):
    low = float(f"{prior_close * 0.9:.6f}")
    assert short_sale_restricted(low, prior_close, prior_close, prior_close)
    assert not short_sale_restricted(low * 1.0001, prior_close, prior_close, prior_close)


@pytest.mark.parametrize("open_today,suspected", [
    (100, False), (63.5, False), (55.01, False), (54.9, True), (50, True), (144.9, False), (200, True),
    (float("nan"), True),
])
def test_split_suspected(open_today, suspected):
    assert split_suspected(open_today, 100) is suspected


def test_a_key_written_twice_is_an_error(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(CONFIG_FILE.read_text().replace('"slots": 3,', '"slots": 3, "capital": 90000,'))
    with pytest.raises(ConfigError, match="twice.*capital"):
        load_config(path)


@pytest.mark.parametrize("side,open_today,low_today,refusal", [
    (-1, 95, 91, None), (-1, 95, 90, RESTRICTED), (1, 95, 80, None), (1, 50, 50, SPLIT), (-1, 50, 50, SPLIT),
])
def test_entry_refusal(side, open_today, low_today, refusal):
    assert entry_refusal(side, _ctx(), open_today, low_today) == refusal
