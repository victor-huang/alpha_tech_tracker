"""The fourth slot of the high-growth ticker patterns engine: its switch, its rules, and that the book does the same with it as
without it. Replays compare the whole with the ledger (`hgtp_replay.py run`)."""
import json
from dataclasses import replace
from datetime import datetime, time, timedelta
from pathlib import Path

import pandas as pd
import pytest

import alpha_tech_tracker.op_momentum_strategy as op
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts import hgtp_evaluate, hgtp_report
from alpha_tech_tracker.op_momentum_strategy.cli import hgtp
from alpha_tech_tracker.op_momentum_strategy.cli.strategies import StartRefused
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.config import ConfigError, load_config, parse_config
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.rules import evaluate, inputs
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.strategy import HighGrowthTickerPatternsStrategy
from alpha_tech_tracker.op_momentum_strategy.strategies.base import CLOSED, ENTRY_FAILED, FILLED, Universe
from alpha_tech_tracker.op_momentum_strategy.strategies.daily_context import FLAT, UP
from alpha_tech_tracker.op_momentum_strategy.strategies.runner import StrategyRunner
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.bars import FiveMinAggregator
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.feed import BarFeed
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.intents import ADD, ENTER, INFO, SKIP
from tests.op_momentum_trade_engine.test_hgtp_reports import _round_trip, _trades
from tests.op_momentum_trade_engine.test_hgtp_strategy import DAY, DOUBLE, FADE, FOLLOW, IDLE, Day, _at, _ctx, _rule

CONFIGS = Path(op.__path__[0]) / "monitor_configs"
WITH, BEFORE = (load_config(CONFIGS / f"{name}_hgtp.json") for name in ("2027-01-04", "2026-12-31"))
RAW = json.loads((CONFIGS / "2027-01-04_hgtp.json").read_text())
SPEC = {r.key: r for r in WITH.fourth_slot_rules}
BUY = {"rule": "gap_fade", "entry": "09:35", "side": "long", "params": {"gap_adr": 0.25}}
TO_NOON = {**BUY, "exit": "12:00"}
_UNIVERSE = Universe(("AA",))
DIP = {"rule": "vwap_dip_buy", "entry": "12:30", "side": "long", "stage": "up", "params": {"vwap_adr": 0.3}}


@pytest.fixture
def day(monkeypatch):
    return lambda *rules, **options: Day(monkeypatch, *rules, **options)


def _switched(mode):
    raw = json.loads(json.dumps(RAW))
    raw["fourth_slot"]["mode"] = mode
    return parse_config(raw)


# --- the switch ------------------------------------------------------------------------------------


def test_the_book_of_the_config_is_the_one_before():
    assert (WITH.rules, WITH.additions, WITH.capital, WITH.slots) == (BEFORE.rules, BEFORE.additions, BEFORE.capital, BEFORE.slots)
    assert [r.ticker for r in WITH.fourth_rules] == ["SPCX", "CRWD", "FTNT", "MPC", "ALAB", "APP", "BE"]


def test_on():
    assert (WITH.total_slots, WITH.total_capital) == (4, 40_000)
    assert {"SPCX", "FTNT"} < set(WITH.tickers)


@pytest.mark.parametrize("config", [_switched("off"), BEFORE], ids=["off", "not in the config"])
def test_off(config):
    assert (config.total_slots, config.total_capital, config.fourth_rules) == (3, 30_000, ())
    assert config.tickers == BEFORE.tickers and config.active_rules == BEFORE.active_rules
    assert not HighGrowthTickerPatternsStrategy(config).universe().volume


def test_shadow():
    config = _switched("shadow")
    assert (config.total_slots, config.total_capital) == (3, 30_000)
    assert {r.mode for r in config.fourth_rules} == {"shadow"} and config.tickers == WITH.tickers


def _slot(*rules, mode="live", **more):
    return {**RAW, "fourth_slot": {"mode": mode, "rules": list(rules), **more}}


@pytest.mark.parametrize("raw,says", [
    ({**RAW, "fourth_slot": {"rules": []}}, "missing mode"),
    (_slot(mode="on"), "has to be one of live, shadow, off"),
    (_slot(_rule("FTNT", BUY), slots=2), "unknown slots"),
    (_slot(), "none of its rules is"),
    (_slot(_rule("FTNT", BUY, mode="off")), "none of its rules is"),
    (_slot(_rule("FTNT", BUY, rank=1.0)), "have no rank"),
    (_slot(_rule("PLTR", BUY)), "listed twice: PLTR:gap_fade"),
    (_slot(_rule("DELL", BUY)), "DELL:gap_fade enters before the book's DELL:prior_strong_close_short"),
    (_slot(_rule("QQQ", BUY)), "traded and only read"),
])
def test_what_is_refused(raw, says):
    with pytest.raises(ConfigError, match=says):
        parse_config(raw)


def test_a_slot_that_is_off_may_be_empty():
    assert parse_config(_slot(mode="off")).fourth_rules == ()


# --- its rules ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("key,ctx,open_,fires", [
    ("SPCX:down_day_gap_up_buy", dict(prior_open=101), 100.1, True), ("SPCX:down_day_gap_up_buy", dict(prior_open=101), 100, False),
    ("SPCX:down_day_gap_up_buy", dict(prior_open=99), 100.1, False),
    ("MPC:gap_down_below_ma8_buy", dict(ma8=100.1), 99.9, True), ("MPC:gap_down_below_ma8_buy", dict(ma8=100.1), 100, False),
    ("MPC:gap_down_below_ma8_buy", dict(ma8=100), 99.9, False), ("MPC:gap_down_below_ma8_buy", {}, 99.9, False),
    ("FTNT:gap_fade", {}, 97.4, True), ("FTNT:gap_fade", {}, 97.5, False), ("FTNT:gap_fade", {}, 110, False),
])
def test_the_rules_at_0935(key, ctx, open_, fires):
    ctx, bars = _ctx("X", **ctx), {SPEC[key].ticker: {time(9, 30): dict(open=open_, high=200, low=1, close=open_)}}
    assert (evaluate(SPEC[key], ctx, bars) is not None) == fires
    if ctx.ma8 == ctx.ma8:  # known
        assert (inputs(SPEC[key], ctx, bars)["distance"] > 0) == fires


def _until_noon(last, volume=100.0, before=100.0):
    """36 bars, all at `before` but the last."""
    start = datetime.combine(DAY, time(9, 30))
    closes = [before] * 35 + [last]
    return {(start + timedelta(minutes=5 * i)).time(): dict(open=c, high=c, low=c, close=c, volume=volume)
            for i, c in enumerate(closes)}


def _dip(bars, stage=UP):
    signal = evaluate(SPEC["ALAB:vwap_dip_buy"], _ctx("ALAB", stage=stage), {"ALAB": bars})
    return signal and signal.side


def test_the_dip_under_the_vwap():
    # VWAP = (35 x 100 + p) / 36 with even volume: 3 below it at p = 100 - 3 x 36 / 35
    assert _dip(_until_noon(96.9)) == 1 and _dip(_until_noon(96.95)) is None
    assert _dip(_until_noon(96.9), FLAT) is None, "only in an uptrend"
    bars = _until_noon(96.9)
    bars[time(12, 25)]["volume"] = 2_000.0  # it pulls the VWAP down to itself
    assert _dip(bars) is None
    assert _dip({**_until_noon(96.9), time(12, 30): dict(open=1, high=1, low=1, close=1, volume=1e9)}) == 1, "later bars don't count"


def test_no_dip_without_the_volume_or_with_too_few_bars():
    assert _dip(_until_noon(90, volume=float("nan"))) is None and _dip(_until_noon(90, volume=0.0)) is None
    bars = _until_noon(90)
    assert _dip({t: b for t, b in bars.items() if t not in (time(10), time(11))}) == 1
    assert _dip({t: b for t, b in bars.items() if not time(10) <= t < time(10, 30)}) is None
    assert _dip({t: {k: v for k, v in b.items() if k != "volume"} for t, b in bars.items()}) is None


# --- one trade at a time, by the order of the list ---------------------------------------------------------


def _entered(d):
    return [i.ticker for i in d.of(ENTER)]


def test_the_first_in_the_list_gets_it_next_to_a_full_book(day):
    d = day(_rule("AA", FADE), slots=1, fourth=[_rule("SS", BUY), _rule("TT", BUY)])
    for ticker in ("TT", "SS", "AA"):
        d.bar(ticker, "09:30", 93)
    assert _entered(d) == ["AA", "SS"] and "fourth slot" in d.of(ENTER)[1].message and "fourth" not in d.of(ENTER)[0].message
    assert [i.message for i in d.of(SKIP)] == ["SKIP 09:35 TT | gap_fade long @ 93.00 | fourth slot | the fourth slot is taken | score 0.00"]


def test_the_next_one_gets_it_when_the_first_is_refused(day):
    d = day(_rule("AA", FADE), fourth=[_rule("SS", BUY), _rule("TT", BUY)])
    d.answer = {"SS": "halted"}
    d.bar("AA", "09:30", 100).bar("SS", "09:30", 93).bar("TT", "09:30", 93)
    assert _entered(d) == ["SS", "TT"]


def test_a_missing_bar_of_the_slot_does_not_hold_up_the_book(day):
    d = day(_rule("AA", FADE), fourth=[_rule("SS", BUY)]).bar("AA", "09:30", 93)
    assert _entered(d) == ["AA"]
    d.tick("09:35:29").bar("SS", "09:30", 93)
    assert _entered(d) == ["AA", "SS"]


def test_it_waits_for_the_book(day):
    d = day(_rule("AA", FADE), fourth=[_rule("SS", BUY)]).bar("SS", "09:30", 93)
    assert _entered(d) == []
    assert _entered(d.tick("09:35:30")) == ["SS"], "without the book's bar half a minute later"


def _noon(d, ticker, close):
    for start, bar in _until_noon(close).items():
        d.bars[ticker] = pd.concat([d.bars[ticker], pd.DataFrame(bar, index=pd.DatetimeIndex([_at(start.isoformat())]), dtype=float)])
    d.clock = _at("12:30:01")
    d.strategy.on_bar(ticker, dict(time=_at("12:25"), close=close))
    return d


@pytest.fixture
def morning(day):
    """SS bought at 09:35 in the fourth slot, to be sold at 12:00; TT may be bought at 12:30."""
    def run(first, **options):
        d = day(_rule("AA", FADE), fourth=[_rule("SS", first), _rule("TT", DIP)], contexts={"TT": _ctx("TT", stage=UP)}, **options)
        return d.bar("AA", "09:30", 100).bar("SS", "09:30", 93).report(FILLED, "SS")
    return run


def test_free_again_once_the_trade_is_closed(morning):
    d = morning(TO_NOON).bar("SS", "11:55", 95)
    assert d.orders()[-1][:2] == ("SELL", "SS")
    assert _entered(_noon(d.report(CLOSED, "SS"), "TT", 90)) == ["SS", "TT"]


def test_not_free_while_the_sale_is_out(morning):
    d = _noon(morning(TO_NOON).bar("SS", "11:55", 95), "TT", 90)
    assert _entered(d) == ["SS"] and "the fourth slot is taken" in d.of(SKIP)[-1].message


def test_not_free_while_it_is_held_to_the_close(morning):
    assert _entered(_noon(morning(BUY), "TT", 90)) == ["SS"]


def test_a_failed_entry_frees_it_but_an_unconfirmed_one_does_not(day):
    for unconfirmed, tickers in ((False, ["SS", "TT"]), (True, ["SS"])):
        d = day(_rule("AA", FADE), fourth=[_rule("SS", BUY), _rule("TT", DIP)], contexts={"TT": _ctx("TT", stage=UP)})
        d.bar("AA", "09:30", 100).bar("SS", "09:30", 93).report(ENTRY_FAILED, "SS", unconfirmed)
        assert _entered(_noon(d, "TT", 90)) == tickers


def test_after_a_restart(morning):
    d = morning(TO_NOON).restart("11:00")
    assert _entered(_noon(d, "TT", 90)) == ["SS"], "still held"
    d = morning(TO_NOON).bar("SS", "11:55", 95).report(CLOSED, "SS").restart("12:10")
    assert _entered(_noon(d, "TT", 90)) == ["SS", "TT"]


def test_a_state_from_before_there_was_a_slot(day):
    d = day(_rule("AA", FADE), fourth=[_rule("SS", BUY)]).bar("AA", "09:30", 93)
    state = d.strategy.state()
    del state["fourth"]
    d.clock = _at("11:00")
    d.start().strategy.restore(json.loads(json.dumps(state)))
    d.bar("SS", "09:30", 93)
    assert _entered(d) == ["AA"] and d.of(INFO)[-1].message == "09:35 fourth slot came too late to trade: 1 signals missed"


def test_a_ticker_the_book_has_traded_is_not_for_it(day):
    d = day(_rule("TT", FADE), fourth=[_rule("TT", DIP), _rule("UU", DIP)], contexts={t: _ctx(t, stage=UP) for t in ("TT", "UU")})
    d.bar("TT", "09:30", 93).report(FILLED, "TT").report(CLOSED, "TT")
    d.bars["TT"] = d.bars["TT"][:0]
    assert _entered(_noon(d, "TT", 90)) == ["TT"]
    assert _entered(_noon(d, "UU", 90)) == ["TT", "UU"]


def test_in_shadow_its_signals_are_only_noted(day):
    d = day(_rule("AA", FADE), fourth=[_rule("SS", BUY)], switch="shadow").bar("AA", "09:30", 93).bar("SS", "09:30", 93)
    assert _entered(d) == ["AA"] and "shadow rule" in d.of(INFO)[-1].message


# --- the additions are the book's -------------------------------------------------------------------------------


def test_neither_counted_nor_added_to(day):
    """Two trades of the book double what came last; the slot's trade is no third or second one."""
    d = day(_rule("AA", FADE), _rule("BB", FOLLOW), additions=[DOUBLE], fourth=[_rule("SS", BUY)])
    d.bar("AA", "09:30", 93).bar("BB", "09:30", 103).bar("SS", "09:30", 93)
    d.report(FILLED, "AA").report(FILLED, "SS").tick("09:36")
    assert not d.of(ADD), "one trade in the book"
    for ticker, close in (("AA", 93), ("SS", 93), ("BB", 104)):
        d.bar(ticker, "09:55", close)
    d.report(FILLED, "BB").tick("10:01")
    assert [i.ticker for i in d.of(ADD)] == ["BB"]


def test_idle_money_goes_into_the_book_s_trades_only(day):
    d = day(_rule("AA", FADE), additions=[IDLE], fourth=[_rule("SS", BUY)]).bar("AA", "09:30", 93).bar("SS", "09:30", 93)
    d.report(FILLED, "SS").report(FILLED, "AA").tick("09:36")
    assert [(i.ticker, i.money) for i in d.of(ADD)] == [("AA", 10_000)], "half of the two idle slots, none of it for SS"


def test_its_order_does_not_hold_up_the_additions(day):
    d = day(_rule("AA", FADE), additions=[IDLE], fourth=[_rule("SS", BUY)]).bar("AA", "09:30", 93).bar("SS", "09:30", 93)
    d.report(FILLED, "AA").tick("09:36")
    assert [i.ticker for i in d.of(ADD)] == ["AA"], "SS has not been filled yet"


# --- volume, on its way from the feed -----------------------------------------------------------------------------


def test_the_volume_of_five_minutes(mocker):
    got = []
    feed = BarFeed(mocker.Mock(), on_bar=lambda t, bar: got.append(bar), on_backfill=None, alert=None, now=lambda: _at("10:05"),
                   volume=True)
    feed.start_session(DAY, ["AA"], time(16), _at("09:00"))
    for minute in range(5):
        feed.on_minute_bar(mocker.Mock(symbol="AA", timestamp=_at(f"10:0{minute}"), open=1, high=1, low=1, close=1, volume=10 + minute))
    assert got[0]["volume"] == 60


def test_minutes_that_come_again_count_once():
    got = []
    bars = FiveMinAggregator(lambda ticker, bar: got.append(bar))
    for minute in (0, 1, 2, 0, 1, 2, 3, 4):  # the stream was reconnected after the third
        bars.add("AA", _at(f"10:0{minute}"), 1, 1, 1, 1, 10)
    assert [bar["volume"] for bar in got] == [50]


@pytest.mark.parametrize("volume", [True, False])
def test_the_bars_a_strategy_sees(mocker, tmp_path, volume):
    stamps = pd.DatetimeIndex([_at("09:30")])
    frame = pd.DataFrame(dict(Open=1.0, High=1.0, Low=1.0, Close=1.0, Volume=7.0), index=stamps)
    client = mocker.Mock(warmup=mocker.Mock(return_value={"AA": frame}))
    strategy = mocker.Mock(universe=lambda: replace(_UNIVERSE, volume=volume), state=lambda: {})
    runner = StrategyRunner(strategy, client, state_file=tmp_path / "s.json", trades_dir=tmp_path, notify=lambda text: None,
                            now=lambda: _at("09:36"))
    runner.prepare()
    runner._on_bar("AA", dict(time=_at("09:35"), open=2.0, high=2.0, low=2.0, close=2.0, volume=9.0))
    assert ("volume" in runner.bars["AA"]) == volume
    assert not volume or runner.bars["AA"].volume.tolist() == [7.0, 9.0]


# --- start and report ---------------------------------------------------------------------------------------------------


@pytest.fixture
def files(tmp_path, monkeypatch, mocker):
    """args for a config with the slot's switch at `mode`, and a state file with shares of SPCX."""
    monkeypatch.setattr(hgtp, "_LOG_DIR", str(tmp_path))
    monkeypatch.setattr(hgtp, "_now_et", lambda: _at("11:00"))

    def write(mode, mock=True, session=DAY.isoformat(), closed=False):
        path = tmp_path / "book.json"
        path.write_text(json.dumps({**RAW, "fourth_slot": {**RAW["fourth_slot"], "mode": mode}}))
        args = mocker.Mock(hgtp_config=str(path), hgtp_capital=None, hgtp_slots=None, mock_trade_execution=mock)
        hgtp.state_file(args).write_text(json.dumps({"session": session, "positions": {
            "SPCX|down_day_gap_up_buy|2026-12-01T09:30:00-05:00": {"is_closed": closed, "shares": 5}}}))
        return args
    return write


def test_it_can_t_be_switched_off_while_it_holds_something(files):
    for mock in (True, False):
        with pytest.raises(StartRefused, match="SPCX:down_day_gap_up_buy still open"):
            hgtp.check_open_rules(files("off", mock))
        hgtp.check_open_rules(files("live", mock))
        hgtp.check_open_rules(files("off", mock, closed=True))
    with pytest.raises(StartRefused):
        hgtp.check_open_rules(files("off", mock=False, session="2026-11-30"))
    hgtp.check_open_rules(files("off", mock=True, session="2026-11-30"))  # yesterday's mock shares are nobody's


def test_a_rule_can_t_be_taken_out_while_it_holds_something(files):
    """Also when its ticker stays in the config for the book's rules."""
    args = files("live")
    state = {"session": DAY.isoformat(), "positions": {"BE|vwap_dip_buy|2026-12-01T12:25:00-05:00": {"is_closed": False, "shares": 5}}}
    hgtp.state_file(args).write_text(json.dumps(state))
    hgtp.check_open_rules(args)
    Path(args.hgtp_config).write_text(json.dumps({key: value for key, value in RAW.items() if key != "fourth_slot"}))
    with pytest.raises(StartRefused, match="BE:vwap_dip_buy still open"):
        hgtp.check_open_rules(args)


@pytest.mark.parametrize("mode,needed", [("live", 40_000), ("off", 30_000)])
def test_the_money_it_needs(mocker, mode, needed):
    for power, refused in ((needed, False), (needed * 0.85, True)):
        client = mocker.Mock(**{"get_accounts.return_value": {"buying_power": power}})
        why = hgtp._obstacle(_switched(mode), client, object(), 0.0)
        assert (why is not None) == refused


def test_apart_in_the_report(tmp_path, capsys):
    _trades(tmp_path, DAY, *_round_trip("PLTR", "gap_fade", 100.0), *_round_trip("FTNT", "gap_fade", -40.0))

    def text(config):
        hgtp_report.main(["--mock", "--logs", str(tmp_path), "--config", str(CONFIGS / config), "--day", str(DAY)])
        return capsys.readouterr().out
    out = text("2027-01-04_hgtp.json")
    assert "Book: +$100 in 1 trades" in out and "Fourth slot (live): -$40 in 1 trades" in out and "(fourth slot)" in out
    book, slot = out.split("The fourth slot's rules:")
    assert "FTNT:gap_fade" not in book.split("Rules, $")[1] and "SPCX:down_day_gap_up_buy" in slot
    assert "Fourth slot" not in text("2026-12-31_hgtp.json")


def test_the_evaluation_keeps_the_book_apart():
    signals = pd.DataFrame([dict(day=pd.Timestamp(DAY), ticker=ticker, rule="gap_fade", taken=True, pct=pct)
                            for ticker, pct in (("PLTR", 1.0), ("FTNT", 0.5))])
    table = hgtp_evaluate.by_year(signals, WITH)
    assert (table.loc["book", 2026], table.loc["fourth slot", 2026]) == (100, 50)
    assert hgtp_evaluate.of_book(signals, WITH).ticker.tolist() == ["PLTR"]
    assert hgtp_evaluate.with_every_rule(_switched("shadow")).fourth_rules == WITH.fourth_rules
    assert hgtp_evaluate.with_every_rule(_switched("off")).fourth_rules == ()


def test_every_rule_has_its_backtest():
    limits = hgtp_report.thresholds(hgtp_report.read_baseline(fourth_slot={r.key for r in WITH.fourth_rules}))
    assert {r.key for r in WITH.active_rules} <= set(limits)
