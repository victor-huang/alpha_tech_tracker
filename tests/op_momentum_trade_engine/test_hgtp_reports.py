"""What the high-growth engine writes down and what is made of it: the decision log, the report with the stop rule, the
evaluation and the heartbeat."""
import csv
import json
from datetime import date, datetime, time, timedelta
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from alpha_tech_tracker.op_momentum_strategy import accounts
from alpha_tech_tracker.op_momentum_strategy import config as engine_config
from alpha_tech_tracker.op_momentum_strategy import fetch_broker_pnl
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts import hgtp_evaluate, hgtp_replay, hgtp_report
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns import heartbeat, journal
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.config import load_config
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.rules import RULE_TYPES, evaluate, inputs
from alpha_tech_tracker.op_momentum_strategy.strategies.base import FILLED
from alpha_tech_tracker.op_momentum_strategy.strategies.daily_context import DOWN, UP
from alpha_tech_tracker.op_momentum_strategy.strategies.runner import TRADE_COLUMNS
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import ET
from tests.op_momentum_trade_engine.test_hgtp_strategy import FADE, FOLLOW, HALF_DAY, IDLE, Day, _config, _ctx, _rule

DAY = date(2026, 12, 1)
CONFIG = load_config(hgtp_replay.CONFIG)
MOCK = "hgtp_engine_mock"


def _at(text, day=DAY):
    return ET.localize(datetime.combine(day, time.fromisoformat(text)))


# --- distance and inputs ---------------------------------------------------------------------


def _day_bars(open_, close, minutes=60):
    prices = np.linspace(open_, close, minutes // 5 + 1)[1:]
    return {(datetime.combine(DAY, time(9, 30)) + timedelta(minutes=5 * i)).time():
            dict(open=open_ if i == 0 else p, high=max(open_, p), low=min(open_, p), close=p) for i, p in enumerate(prices)}


@pytest.mark.parametrize("rule", CONFIG.active_rules, ids=lambda r: r.key)
def test_a_rule_fires_only_past_its_cutoff(rule):
    rng, fired = np.random.default_rng(1), 0
    for _ in range(400):
        prior_open, prior_close = 100 + rng.normal(0, 6, 2)
        ctx = _ctx(rule.ticker, prior_open=prior_open, prior_close=prior_close, prior_high=max(prior_open, prior_close) + 2,
                   prior_low=min(prior_open, prior_close) - rng.uniform(0, 4), ma20=100 + rng.normal(0, 5),
                   stage=DOWN if rule.stage == "down" else UP)
        bars = {t: _day_bars(*(prior_close + rng.normal(0, 5, 2))) for t in (rule.ticker, "QQQ")}
        signal, seen = evaluate(rule, ctx, bars), inputs(rule, ctx, bars)
        if signal is not None:
            fired += 1
            assert seen["distance"] > 0 and seen["price"] == signal.entry_price
        assert ("reference_move_pct" in seen) == (RULE_TYPES[rule.rule].reference is not None)
    assert fired


def test_without_bars_only_the_prior_values():
    rule = CONFIG.active_rules[0]
    assert set(inputs(rule, _ctx(rule.ticker), {})) == {"stage", "prior_close", "adr", "ma20"}


# --- the decision log ---------------------------------------------------------------------------


@pytest.fixture
def log(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "commit_id", lambda: "abc1234")
    config = _config(_rule("AAA", FADE))
    return journal.DecisionLog(tmp_path, MOCK, config, lambda: _at("09:35:03"), earnings=lambda ticker: "yes")


def test_a_row_in_the_decision_log(log):
    log(dict(entry="09:35", kind="rule", name="AAA:gap_fade", ticker="AAA", mode="live", outcome="taken", score=0.123456789))
    log(dict(entry="09:35", kind="rule", name="BBB:gap_fade", ticker="BBB", mode="live", outcome="no signal", score=None))
    with log.path(DAY).open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert [(r["name"], r["score"], r["session"], r["earnings"], r["commit"], r["written_at"]) for r in rows] == [
        ("AAA:gap_fade", "0.123457", "2026-12-01", "yes", "abc1234", "09:35:03"),
        ("BBB:gap_fade", "", "2026-12-01", "yes", "abc1234", "09:35:03")]
    assert list(rows[0]) == journal.COLUMNS


def test_the_config_s_id_changes_with_the_config():
    a, b = _config(_rule("AAA", FADE)), _config(_rule("AAA", FADE), slots=2)
    assert journal.config_id(a) == journal.config_id(_config(_rule("AAA", FADE))) != journal.config_id(b)


def test_earnings_tags():
    release = pd.Timestamp("2026-11-30 16:05", tz="America/New_York")

    def load(ticker):
        return {"AAA": [release], "BBB": [release - timedelta(days=30)], "CCC": []}[ticker]
    tags = journal.EarningsTags(["AAA", "BBB", "CCC"], DAY, load)
    tags._thread.join(20)
    assert [tags(t) for t in ("AAA", "BBB", "CCC", "DDD")] == ["yes", "", "unknown", "unknown"]


def test_a_calendar_that_fails_leaves_the_tags_unknown():
    def load(ticker):
        raise OSError("no web")
    tags = journal.EarningsTags(["AAA"], DAY, load)
    tags._thread.join(20)
    assert tags("AAA") == "unknown"


def _run_strategy_day(note, *rules, additions=(), contexts=None, monkeypatch=None):
    day = Day(monkeypatch, *rules, contexts=contexts, additions=additions)
    day.strategy.journal = note
    return day


def test_every_rule_of_the_entry_time_gets_a_row(monkeypatch):
    rows = []
    rules = [_rule("AAA", FADE), _rule("BBB", FADE), _rule("CCC", FADE), _rule("DDD", FADE), _rule("EEE", FOLLOW)]
    day = _run_strategy_day(rows.append, *rules, monkeypatch=monkeypatch,
                            contexts={"CCC": _ctx("CCC", tradable=False, skip_reason="too few bars")})
    day.bar("AAA", "09:30", 106).bar("BBB", "09:30", 101).bar("CCC", "09:30", 106).tick("09:35:02").tick("09:35:31").tick("09:40")
    got = {r["name"]: r["outcome"] for r in rows}
    assert got == {"AAA:gap_fade": "taken", "BBB:gap_fade": "no signal", "CCC:gap_fade": "not traded: too few bars",
                   "DDD:gap_fade": "no bar"}
    assert next(r for r in rows if r["name"] == "BBB:gap_fade")["distance"] == pytest.approx(-0.4)


def test_a_half_day_has_its_rows_too(monkeypatch):
    """Else the report would say that the engine decided nothing."""
    rows = []
    day = Day(monkeypatch, _rule("AAA", FADE), day=HALF_DAY, contexts={"AAA": _ctx("AAA", tradable=False, skip_reason="early close")})
    day.strategy.journal = rows.append
    day.bar("AAA", "09:30", 106).tick("09:35:31")
    assert [r["outcome"] for r in rows] == ["not traded: early close"] and not day.strategy.trades


def test_an_addition_gets_a_row(monkeypatch):
    rows = []
    day = _run_strategy_day(rows.append, _rule("AAA", FADE), additions=[IDLE], monkeypatch=monkeypatch)
    day.bar("AAA", "09:30", 106).report(FILLED, "AAA").tick("09:35:20")
    got = [r for r in rows if r["kind"] == "addition"]
    assert [(r["name"], r["ticker"], r["side"], r["outcome"]) for r in got] == [("idle", "AAA", -1, "sent")]
    assert got[0]["money"] > 0 and got[0]["shares"] > 0


def test_a_log_that_can_t_be_written_stops_nothing(monkeypatch):
    def full(row):
        raise OSError("disk full")
    day = _run_strategy_day(full, _rule("AAA", FADE), monkeypatch=monkeypatch)
    day.bar("AAA", "09:30", 106).tick("09:40")
    assert "AAA" in day.strategy.trades


# --- the trades CSVs ----------------------------------------------------------------------------------


def _trades(folder, day, *rows, prefix=MOCK):
    """rows: (ticker, setup, action, price, shares, order, pnl, signal_price)"""
    with (folder / f"{prefix}_trades_{day}.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(TRADE_COLUMNS)
        for ticker, setup, action, price, shares, order, pnl, wanted in rows:
            writer.writerow([f"{day}T10:00:00-05:00", ticker, setup, action, price, shares, order, pnl, wanted, 1])


def _round_trip(ticker, setup, pnl, price=100.0, shares=100):
    return [(ticker, setup, "BUY", price, shares, "bar_close", "", price),
            (ticker, setup, "SELL", price + pnl / shares, shares, "moc", pnl, price + pnl / shares)]


def test_the_money_of_a_trade_and_of_its_addition_apart(tmp_path):
    _trades(tmp_path, DAY, ("BE", "gap_fade", "SHORT", 100.0, 50, "bar_close", "", 100.1),
            ("BE", "gap_fade", "SHORT", 98.0, 25, "add:third_trade", "", 98.0),
            ("BE", "gap_fade", "COVER", 95.0, 50, "moc", 216.67, 95.0),
            ("BE", "gap_fade", "COVER", 95.0, 25, "moc", 108.33, 95.0))
    trades, booked = hgtp_report.load_trades(tmp_path, MOCK)
    t = trades.iloc[0]
    assert (t.own, t.added, t.pnl, t.open_shares) == (pytest.approx(250), {"third_trade": pytest.approx(75)}, 325, 0)
    assert t.per_unit == pytest.approx(500) and [b["pnl"] for b in booked] == [216.67, 108.33]


def test_what_a_trade_left_open_and_what_was_sold_by_hand(tmp_path):
    _trades(tmp_path, DAY, ("BE", "gap_fade", "BUY", 100.0, 50, "bar_close", "", 100.0),
            ("BE", "gap_fade", "SELL", "", 20, "by_hand", "", 100.0),
            ("BE", "gap_fade", "SELL", "", 30, "FAILED", "", 100.0))
    t = hgtp_report.load_trades(tmp_path, MOCK)[0].iloc[0]
    assert (t.open_shares, t.unpriced, t.pnl) == (30, 20, 0)


def test_an_exit_a_day_later_belongs_to_its_trade(tmp_path):
    entry, leave = _round_trip("BE", "gap_fade", -300.0)
    _trades(tmp_path, DAY, entry)
    _trades(tmp_path, date(2026, 12, 2), leave)
    trades, booked = hgtp_report.load_trades(tmp_path, MOCK)
    daily, counts = hgtp_report.book_days(trades, booked)
    assert (len(trades), trades.pnl[0], list(daily), list(counts)) == (1, -300, [0, -300], [1, 0])
    assert trades.open_shares[0] == 0 and hgtp_report.load_trades(tmp_path, MOCK, last=DAY)[0].open_shares[0] == 100
    assert hgtp_report.load_trades(tmp_path, MOCK, first=date(2026, 12, 2))[0].empty


def test_an_exit_without_its_entry_still_counts_for_the_book(tmp_path):
    _trades(tmp_path, DAY, _round_trip("BE", "gap_fade", -300.0)[1])
    daily, counts = hgtp_report.book_days(*hgtp_report.load_trades(tmp_path, MOCK))
    assert (daily.sum(), counts.sum()) == (-300, 0)


def test_the_mock_engine_s_files_are_not_the_paper_engine_s(tmp_path):
    _trades(tmp_path, DAY, *_round_trip("BE", "gap_fade", 100.0))
    assert hgtp_report.load_trades(tmp_path, "hgtp_engine")[0].empty


# --- thresholds and the stop rule ------------------------------------------------------------------------


def test_the_thresholds_of_the_frozen_ledger():
    limits = hgtp_report.thresholds(hgtp_report.read_baseline())
    book = {r.key for r in load_config(hgtp_replay.BOOK).active_rules}
    assert book < set(limits) and {r.key for r in CONFIG.active_rules} < set(limits), "the book as it is and the one before"
    assert set(limits) - book == {"CRWD:gap_down_bounce"}
    assert {k.split(":")[0] for k, v in limits.items() if v["judge"] == 60} == {"DELL", "APP", "CRWV", "ASTS"}
    assert limits["BE:gap_fade"]["trades"] == 115, "the buys only, from the newest ledger that has it"
    assert [limits[f"BE:{rule}"]["trades"] for rule in ("down_day_gap_down_buy", "up_day_gap_down_short")] == [63, 85]
    fade = limits["ALAB:prior_big_fade"]
    assert (fade["trades"], round(fade["mean"]), round(fade["drop"], -2)) == (41, 270, -1200)


LIMITS = dict(judge=30, p5=-20.0, drop=-1000.0)


@pytest.mark.parametrize("usd,why", [([-50.0] * 29, None), ([-50.0] * 30, "last 30 trades -$50 a trade, below -$20"),
                                     ([-50.0] * 30 + [100.0] * 30, None), ([-2001.0], "drawdown -$2,001"), ([-1999.0], None),
                                     ([], None)])
def test_when_a_rule_is_flagged(usd, why):
    found = hgtp_report.judge_rule(np.array(usd), LIMITS)
    assert found is None if why is None else found.startswith(why)


def _daily(*usd, each=1):
    days = [DAY + timedelta(days=i) for i in range(len(usd))]
    return pd.Series(usd, index=days, dtype=float), pd.Series([each] * len(usd), index=days)


@pytest.mark.parametrize("daily,fires", [
    (_daily(-7499), False), (_daily(-7500), True), (_daily(5000, -7400), False), (_daily(5000, -7500), True),
    (_daily(-7500, 9000), True), (_daily(10, -11, each=125), True), (_daily(10, -11, each=124), False), (_daily(-10, 11, each=125), False)])
def test_the_stop_rule(daily, fires):
    assert (hgtp_report.stop_rule(*daily, 30_000) is not None) == fires


@pytest.fixture
def report(tmp_path, monkeypatch, capsys):
    sent = []
    monkeypatch.setattr(engine_config, "_notify", sent.append)
    monkeypatch.setattr(engine_config, "_load_config", lambda *a: None)

    def run(*flags, day=DAY):
        sent.clear()
        hgtp_report.main(["--mock", "--logs", str(tmp_path), "--config", str(hgtp_replay.CONFIG), "--day", str(day), *flags])
        return SimpleNamespace(text=capsys.readouterr().out, sent=list(sent))
    return run


def test_a_losing_record_pauses_the_engine_until_it_was_reviewed(report, tmp_path):
    pause, later = tmp_path / f"{MOCK}_pause", DAY + timedelta(days=1)
    _trades(tmp_path, DAY, *_round_trip("BE", "gap_fade", -8000.0))
    assert "STOP RULE" in report().text and not pause.exists()  # only said without --enforce
    first = report("--enforce")
    assert "PAUSED, no entries: stop rule: 2026-12-01" in first.text and pause.exists() and len(first.sent) == 1
    assert not report("--enforce").sent  # told once
    report("--reviewed", "feed was broken")
    assert not pause.exists()
    assert "STOP RULE" not in report("--enforce").text and not pause.exists()
    _trades(tmp_path, later, *_round_trip("BE", "gap_fade", -7400.0))
    assert "STOP RULE" not in report("--enforce", day=later).text
    _trades(tmp_path, later, *_round_trip("BE", "gap_fade", -7600.0))
    assert "STOP RULE" in report("--enforce", day=later).text and pause.exists()
    note = json.loads((tmp_path / f"{MOCK}_reviews.jsonl").read_text())
    assert note["note"] == "feed was broken" and note["paused"].startswith("stop rule")


def test_a_review_before_the_open_leaves_the_day_in_the_stop_rule(tmp_path):
    review, later = hgtp_report.Review(tmp_path, MOCK), DAY + timedelta(days=1)
    entry, leave = _round_trip("BE", "gap_fade", -8000.0)
    _trades(tmp_path, DAY, entry)
    review.done(_at("08:00", later), "seen")
    _trades(tmp_path, later, leave, *_round_trip("APP", "qqq_agree_long", -100.0))
    daily, counts = hgtp_report.book_days(*hgtp_report.load_trades(tmp_path, MOCK), after=review.last())
    assert (list(daily.index), list(daily), list(counts)) == ([later], [-8100], [1])  # also what was entered before it
    review.done(_at("12:00", later), "seen again")
    assert hgtp_report.book_days(*hgtp_report.load_trades(tmp_path, MOCK), after=review.last())[0].empty


def test_what_is_told_of_a_day(report, tmp_path):
    later = DAY + timedelta(days=1)
    entry, leave = _round_trip("BE", "gap_fade", -300.0)
    _trades(tmp_path, DAY, entry)
    _trades(tmp_path, later, leave)
    _log_rows(tmp_path, ("APP:qqq_agree_long", "taken", 0.1), ("BE:gap_fade", "taken", 0.1))
    first, second = report("--notify").sent[0], report("--notify", day=later).sent[0]
    assert "APP:qqq_agree_long" in first and "its order failed or never filled" in first and "10 of 12 rules" in first
    assert first.count("its order failed") == 1
    assert "2026-12-02: -$300" in second and "closed BE:gap_fade of 2026-12-01  -$300" in second and "12 of 12 rules" in second


def test_a_pause_of_the_user_keeps_its_text(report, tmp_path):
    (tmp_path / f"{MOCK}_pause").write_text("on holiday")
    _trades(tmp_path, DAY, *_round_trip("BE", "gap_fade", -8000.0))
    assert "PAUSED, no entries: on holiday" in report("--enforce").text


def test_since_does_not_hide_a_loss_from_the_stop_rule(report, tmp_path):
    _trades(tmp_path, DAY, *_round_trip("BE", "gap_fade", -8000.0))
    assert "STOP RULE" in report("--since", "2026-12-02", day=date(2026, 12, 2)).text


def test_a_day_without_files(report):
    got = report("--notify", "--enforce")
    assert "no trades, no signals" in got.text and "Stop rule: not fired" in got.text and "+$0 in 0 trades" in got.sent[0]


def test_the_report_goes_out_without_the_web(report, tmp_path, monkeypatch):
    def fail(*args):
        raise OSError("a key")
    monkeypatch.setattr(hgtp_report, "recompute", fail)
    monkeypatch.setattr(hgtp_report, "character_lines", fail)
    _trades(tmp_path, DAY, *_round_trip("BE", "gap_fade", -8000.0))
    got = report("--enforce", "--recompute", str(DAY), "--character")
    assert "could not be recomputed (OSError)" in got.sent[0] and "STOP RULE" in got.sent[0] and "a key" not in got.text


def test_a_holiday(report, monkeypatch):
    monkeypatch.setattr(hgtp_report, "recompute", lambda *args: 1 / 0)
    got = report("--recompute", "2026-12-25", day=date(2026, 12, 25)).text
    assert "recomputed" not in got and "no decision was written" not in got


def test_a_review_needs_words_and_mock_has_no_broker(report):
    for flags in (["--reviewed", " "], ["--broker"]):
        with pytest.raises(SystemExit):
            report(*flags)


@pytest.mark.parametrize("fees,flat,pnl,says", [(-1.2, True, 100.0, "the same"), (-1.2, True, 101.0, "DIFFERENT"),
                                                (0.0, False, 100.0, "did not end the day FLAT")])
def test_the_broker_s_side(mocker, fees, flat, pnl, says):
    mocker.patch.object(accounts, "load_account", return_value=accounts.Account("x", "alpaca", False, "PA1", "k", "s"))
    ask = mocker.patch.object(fetch_broker_pnl, "fetch_alpaca_daily_pnl",
                              return_value={str(DAY): {"pnl": 100.0 + fees, "fees": fees, "flat": flat}})
    assert says in hgtp_report.broker_line(CONFIG, DAY, pnl)
    assert ask.call_args[0][0]["alpaca"]["base_url"] == fetch_broker_pnl._ALPACA_PAPER_URL


# --- once more ----------------------------------------------------------------------------------------------


def _log_rows(folder, *rows):
    frame = pd.DataFrame([dict(session=str(DAY), kind="rule", ticker=n.split(":")[0], name=n, outcome=o, distance=d) for n, o, d in rows],
                         columns=journal.COLUMNS)
    frame.to_csv(folder / f"{MOCK}_decisions_{DAY}.csv", index=False)
    return hgtp_report.load_decisions(folder, MOCK)


def _recomputed(entry, leave):
    signal = SimpleNamespace(outcome="taken", signal=SimpleNamespace(entry_price=entry))
    return {"BE:gap_fade": signal}, {f"BE|gap_fade|{_at('09:35').isoformat()}": SimpleNamespace(simulated_exit_mid=leave)}


def test_the_same_day_recomputed(tmp_path):
    log = _log_rows(tmp_path, ("BE:gap_fade", "taken", 0.2), ("CRWD:gap_down_bounce", "no signal", -0.3))
    _trades(tmp_path, DAY, *_round_trip("BE", "gap_fade", 100.0))
    trades, _ = hgtp_report.load_trades(tmp_path, MOCK)
    assert hgtp_report.differences(DAY, *_recomputed(100.0, 101.0), trades, log) == []
    assert hgtp_report.differences(DAY, *_recomputed(99.9, 101.0), trades, log) == [
        "BE:gap_fade: entry +10.0 bps, exit -0.0 bps worse than recomputed"]


def test_a_signal_only_one_side_had(tmp_path):
    log = _log_rows(tmp_path, ("BE:gap_fade", "no signal", -0.004), ("CRWD:gap_down_bounce", "taken", 0.01))
    trades, _ = hgtp_report.load_trades(tmp_path, MOCK)
    assert hgtp_report.differences(DAY, *_recomputed(100.0, 101.0), trades, log) == [
        "BE:gap_fade: engine no signal (distance to the cutoff -0.004), recomputed taken",
        "CRWD:gap_down_bounce: engine taken (distance to the cutoff +0.010), recomputed no signal"]


def test_an_entry_that_never_filled(tmp_path):
    log = _log_rows(tmp_path, ("BE:gap_fade", "taken", 0.2))
    trades, _ = hgtp_report.load_trades(tmp_path, MOCK)
    assert hgtp_report.differences(DAY, *_recomputed(100.0, 101.0), trades, log) == ["BE:gap_fade: the entry never filled"]


def test_a_shadow_addition_is_worth_the_exit_of_its_position(tmp_path):
    rows = [dict(session=str(DAY), kind="addition", name="double", ticker="BE", mode="shadow", outcome="shadow", side=1, price=99.0, shares=10),
            dict(session=str(DAY), kind="addition", name="double", ticker="APP", mode="shadow", outcome="shadow", side=1, price=99.0, shares=10)]
    pd.DataFrame(rows, columns=journal.COLUMNS).to_csv(tmp_path / f"{MOCK}_decisions_{DAY}.csv", index=False)
    _trades(tmp_path, DAY, *_round_trip("BE", "gap_fade", 100.0))
    trades, _ = hgtp_report.load_trades(tmp_path, MOCK)
    lines = hgtp_report.additions_lines(trades, hgtp_report.load_decisions(tmp_path, MOCK))
    assert len(lines) == 1 and "1 additions" in lines[0] and "+$20" in lines[0]


def test_the_last_row_of_a_repeated_decision_counts(tmp_path):
    log = _log_rows(tmp_path, ("BE:gap_fade", "no bar", None), ("BE:gap_fade", "taken", 0.2))
    assert list(log.outcome) == ["taken"]


def test_a_rule_without_a_decision_is_named(tmp_path):
    log = _log_rows(tmp_path, *[(r.key, "no signal", -0.1) for r in CONFIG.active_rules[1:]])
    assert hgtp_report.missing_rules(DAY, CONFIG, log) == [CONFIG.active_rules[0].key]


def test_replayed_fills_are_told_to_nobody(monkeypatch, mocker):
    from alpha_tech_tracker.op_momentum_strategy import position_monitor
    sent = mocker.patch.object(position_monitor, "_notify")
    stamps = pd.date_range(_at("09:30"), periods=78, freq="5min")
    frame = pd.DataFrame(dict(Open=106.0, High=106.0, Low=106.0, Close=106.0, Volume=100.0), index=stamps)
    from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns import strategy as strategy_module
    monkeypatch.setattr(strategy_module, "day_context", lambda ticker, daily, session: _ctx(ticker))
    _, _, positions, left = hgtp_replay.run_day(_config(_rule("AAA", FADE)), DAY, {"AAA": frame, "QQQ": frame})
    assert len(positions) == 1 and not left
    sent.assert_not_called()


# --- the evaluation --------------------------------------------------------------------------------------------


def test_new_ranks_and_nothing_else():
    raw = json.loads(hgtp_replay.CONFIG.read_text())
    rows = pd.DataFrame([{"rule": "BE:gap_fade", "signals": 10, "rank here": 1.23}, {"rule": "APP:qqq_agree_long", "signals": 0, "rank here": np.nan}])
    new = hgtp_evaluate.new_config(raw, rows)
    changed = [(a["ticker"], b["rank"]) for a, b in zip(raw["rules"], new["rules"]) if a != b]
    assert changed == [("BE", 1.23)] and {**new, "rules": 0} == {**raw, "rules": 0}


def test_an_existing_config_is_never_overwritten(tmp_path, mocker):
    run = mocker.patch.object(hgtp_evaluate, "run_book")
    path = tmp_path / "mine.json"
    path.write_text("mine")
    with pytest.raises(SystemExit):
        hgtp_evaluate.main(["--write-config", str(path)])
    assert path.read_text() == "mine" and not run.called


# --- the heartbeat -----------------------------------------------------------------------------------------------


@pytest.fixture
def beat(tmp_path, monkeypatch):
    monkeypatch.setattr(heartbeat, "_is_running", lambda pid: True)
    monkeypatch.setattr(heartbeat, "_read_pid", lambda path: 1 if path == str(tmp_path / f"{MOCK}.pid") else None)
    config = _config(_rule("AAA", FADE))

    def check(clock, session=DAY, day=DAY, prefix=MOCK, **seen):
        state = {"session": str(session), "bars_seen": {t: _at(stamp, day).isoformat() for t, stamp in seen.items()}}
        (tmp_path / f"{MOCK}_state.json").write_text(json.dumps(state))
        return heartbeat.problems(tmp_path, prefix, _at(clock, day), config)
    return check


def test_a_healthy_engine_is_not_mentioned(beat):
    assert beat("09:20") == [] and beat("09:36") == []
    assert beat("10:15", AAA="10:05", QQQ="10:05") == [] and beat("10:17:01", AAA="10:10", QQQ="10:10") == []


def test_late_bars(beat):
    assert beat("10:17:01", AAA="10:10", QQQ="10:05") == ["no 10:10 bar of QQQ (halted, or the feed)"]
    assert beat("09:41") == ["no 09:30 bar of any ticker"]


def test_an_engine_that_is_not_there_or_not_ready(beat):
    assert beat("09:20", prefix="hgtp_engine") == ["the engine is not running"]
    assert beat("09:20", session=date(2026, 11, 30)) == ["the engine is running but has not prepared today's session"]


@pytest.mark.parametrize("day,clock,quiet", [(date(2026, 12, 25), "10:15", True), (date(2026, 12, 24), "13:05", True),
                                             (date(2026, 12, 24), "12:05", False), (date(2026, 12, 26), "10:15", True)])
def test_days_and_times_without_a_session(beat, day, clock, quiet):
    assert (beat(clock, day=day, prefix="hgtp_engine") == []) == quiet


def test_the_check_itself_failing_is_told(tmp_path, monkeypatch, capsys):
    sent = []
    monkeypatch.setattr(engine_config, "_notify", sent.append)
    monkeypatch.setattr(engine_config, "_load_config", lambda *a: None)
    assert heartbeat.main(["--mock", "--logs", str(tmp_path)], _at("09:20")) == 1
    assert "the check itself failed" in sent[0]
    assert heartbeat.main(["--mock", "--logs", str(tmp_path), "--no-notify"], _at("09:20")) == 1 and len(sent) == 1
