"""Replays the high-growth ticker patterns book with the strategy's own code (daily_context, rules, trades, book).

  book   the book over the cached SIP 5-min bars: every signal with its % a trade and what became of it
         --lab-settings  the study's backtest: rolling ranks, restricted shorts traded, stops until the close, only days
                         with all 78 bars and the lab's volume warm-up (backtest_result/hgtp_baseline/lab_signals.csv)
         without it      the live settings: the config's ranks, restricted shorts skipped, no stop check after 15:45, whole
                         shares of a slot (live_signals.csv)

         --additions     what the config's additions to open positions make on top (live settings only), by addition and
                         together; shadow ones apart. --additions-out writes them (live_additions.csv)

  run    the live strategy itself, day by day through the shared runner (mock fills, a fake clock, the tickers' bars in random
         order), then every signal, trade and addition compared with `book`. --restart HH:MM[:SS] kills the engine then and starts a
         new one from its state file; no value = no restart
         --broker sim  the same with the real order code and a simulated broker that fills at the last bar's close: the timed exit
                       instead of the closing auction; after each day the broker has to be flat and its cash the P&L of the CSV
         --logs-out FOLDER  also the files the engine writes with mock fills, for hgtp_report.py --mock --logs FOLDER

P&L is after the study's cost: 15 bps a round trip, or 1 cent + 5 bps when that is more. Exits are at the last bar's close.
usage: hgtp_replay.py book [--config FILE] [--start 2020-01-01] [--end 2026-12-18] [--lab-settings] [--capital N ...]
                           [--out CSV] [--additions] [--additions-out CSV]
       hgtp_replay.py run [--config FILE] [--start 2026-10-01] [--end 2026-12-18] [--restart HH:MM:SS ...]
                          [--broker mock|sim] [--logs-out FOLDER]"""
import argparse
import csv
import math
import random
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import date, datetime, time, timedelta
from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.book import SHADOW, SLOT_TAKEN, DailyBook  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.config import load_config  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.journal import DecisionLog  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.ranks import FixedRanks, RollingRanks  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.rules import evaluate  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.trades import LAST_STOP_BAR, STOP, PatternTrade  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.strategy import HISTORY_DAYS, HighGrowthTickerPatternsStrategy  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.strategies.additions import Additions, Position  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.strategies.checks import entry_refusal  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.strategies.daily_context import (  # noqa: E402
    FULL_SESSION_BARS, context_at, context_table, daily_bars,
)
from alpha_tech_tracker.op_momentum_strategy.strategies.runner import StrategyRunner  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.strategies.sim_broker import SimBroker, SimClock, simulated  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.strategies.slots import EvenSlots  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import ET  # noqa: E402

OP = ROOT / "alpha_tech_tracker" / "op_momentum_strategy"
DATA_END = date(2026, 12, 18)  # of the study's cached bars
CONFIG = OP / "monitor_configs" / "2026-12-22_hgtp.json"  # the book of the studies and of the frozen ledgers
BOOK = OP / "monitor_configs" / "2026-12-31_hgtp.json"  # the book as it is now: DELL in place of CRWD, two new BE rules
LOG_PREFIX = "hgtp_engine_mock"
COLUMNS = ["day", "ticker", "rule", "side", "entry_bar", "exit_bar", "stopped", "entry", "exit", "pct", "score", "taken",
           "outcome"]
LISTED = {"SPCX": date(2026, 6, 12)}  # the symbol was an ETF before
ADDITION_COLUMNS = ["day", "addition", "mode", "ticker", "rule", "side", "time", "money", "shares", "price", "exit", "pct",
                    "usd", "usd_whole"]


@lru_cache(maxsize=None)
def _lab(end):
    """The study's bar loader (its split table and session cuts). Its module reads the command line when imported."""
    sys.path.insert(0, str(OP / "analysis_scripts" / "ten_ticker_intraday_dec_2026"))
    argv, sys.argv = sys.argv, ["ticker_switch_lab.py", "QQQ", "--end", end.isoformat()]
    try:
        import ticker_switch_lab
    finally:
        sys.argv = argv
    return ticker_switch_lab


def _sessions(ticker, end):
    first = LISTED.get(ticker, date.min)
    return {day: bars for day, bars in _lab(end).load(ticker, full_only=False).items() if day.date() >= first}


def _by_time(frame):
    rows = zip(frame.Open.values, frame.High.values, frame.Low.values, frame.Close.values, frame.Volume.values)
    return {t.time(): dict(open=o, high=h, low=l, close=c, volume=v) for t, (o, h, l, c, v) in zip(frame.index, rows)}


def _raw_factor(day, splits):
    factor = 1.0
    for split_day, ratio in splits:
        if day < pd.Timestamp(split_day):
            factor *= ratio
    return factor


def _volume_warm(sessions, reference):
    """Days on which the lab's 20-day relative volume exists; it has no value on the first 20 full days."""
    full = [d for d in sorted(sessions) if len(sessions[d]) == FULL_SESSION_BARS and d in reference]
    volume = pd.Series({d: sessions[d].Volume.values[:6].sum() for d in full})
    return set((volume / volume.rolling(20).mean().shift(1)).dropna().index)


def _bar_number(t):
    return ((t.hour - 9) * 60 + t.minute - 30) // 5


def run_trade(signal, day, bars, last_stop_bar):
    trade = PatternTrade(signal.ticker, signal.spec.rule, signal.side, datetime.combine(day, signal.spec.decision_bar),
                         signal.entry_price, signal.stop, last_stop_bar, signal.spec.exit)
    for t, bar in bars.items():
        if trade.on_bar(datetime.combine(day, t), bar["close"]):
            return trade
    last = max(bars)
    trade.close_at(datetime.combine(day, last), bars[last]["close"])
    return trade


def ticker_signals(ticker, rules, start, end, lab_settings):
    """[(day, signal, facts)] of one ticker's rules."""
    return ticker_history(ticker, rules, start, end, lab_settings)[0]


def _later(signal, own, trade, ctx, times):
    """{entry time: (price, refusal)} at which money can be added while the trade is open."""
    out = {}
    for t in times:
        bar = replace(signal.spec, entry=t).decision_bar
        if t < signal.spec.entry or bar >= trade.exit_time.time() or bar not in own:
            continue
        low = min(b["low"] for x, b in own.items() if x <= bar)
        out[t] = (own[bar]["close"], entry_refusal(signal.side, ctx, own[time(9, 30)]["open"], low))
    return out


def ticker_history(ticker, rules, start, end, lab_settings, times=()):
    """(signals as in ticker_signals, {day: DayContext}). times: the book's entry times, for the additions."""
    lab = _lab(end)
    sessions = _sessions(ticker, end)
    # the lab's days are those with all of QQQ's bars; at 09:35 nobody knows yet whether it will have them
    reference = lab.load("QQQ", full_only=lab_settings)
    daily = daily_bars(sessions)
    table = context_table(daily)
    splits = lab.sp.SPLITS.get(ticker, [])
    warm = _volume_warm(sessions, reference) if lab_settings else None
    out, contexts = [], {}
    for i, day in enumerate(daily.index):
        if day < pd.Timestamp(start) or day not in reference or (lab_settings and day not in warm):
            continue
        factor = _raw_factor(day, splits)
        ctx = context_at(ticker, daily.iloc[:i], table.iloc[i], day.date(), factor)
        contexts[day] = ctx
        if not ctx.tradable:
            continue
        own = _by_time(sessions[day])
        bars = {ticker: own, "QQQ": _by_time(reference[day])}
        for spec in rules:
            signal = evaluate(spec, ctx, bars)
            if signal is None:
                continue
            seen = {name: {t: b for t, b in x.items() if t <= spec.decision_bar} for name, x in bars.items()}
            assert evaluate(spec, ctx, seen) == signal, f"{spec.key} {day.date()} looks ahead"
            trade = run_trade(signal, day.date(), own, None if lab_settings else LAST_STOP_BAR)
            cost = max(0.15, 1.0 / own[time(9, 30)]["open"] + 0.05)
            low = min(b["low"] for b in seen[ticker].values())
            out.append((day, signal, dict(
                pct=signal.side * (trade.exit_price / trade.entry_price - 1) * 100 - cost,
                entry=signal.entry_price * factor, exit=trade.exit_price * factor,
                entry_bar=_bar_number(trade.entry_time), exit_bar=_bar_number(trade.exit_time),
                stopped=trade.exit_reason == STOP, cost=cost, factor=factor,
                later=_later(signal, own, trade, ctx, times),
                refusal=None if lab_settings else entry_refusal(signal.side, ctx, own[time(9, 30)]["open"], low))))
    return out, contexts


def run_book(config, start, end, lab_settings=False, workers=6):
    """Every signal of the config's live rules, the fourth slot's too, with what the book did with it."""
    return run_with_additions(config, start, end, lab_settings, workers)[0]


def run_with_additions(config, start, end, lab_settings=False, workers=6):
    """(run_book's ledger, the additions to its trades at the config's capital)"""
    rules, fourth = ([r for r in part if r.mode == "live"] for part in (config.rules, config.fourth_rules))
    order = {r.key: i for i, r in enumerate(rules + fourth)}
    by_ticker = {t: [r for r in rules + fourth if r.ticker == t] for t in dict.fromkeys(r.ticker for r in rules + fourth)}
    with ProcessPoolExecutor(workers) as pool:
        times = sorted({r.entry for r in rules})  # the book's: nothing is added to the fourth slot
        jobs = {t: pool.submit(ticker_history, t, specs, start, end, lab_settings, times)
                for t, specs in by_ticker.items()}
        found = [x for job in jobs.values() for x in job.result()[0]]
        contexts = {t: job.result()[1] for t, job in jobs.items()}
    days = {}
    for day, signal, facts in found:
        days.setdefault(day, []).append((signal, facts))
    ranks = RollingRanks() if lab_settings else FixedRanks()
    rows, added = [], []
    for day in sorted(days):
        facts = {s.key: f for s, f in days[day]}
        signals = sorted((s for s, _ in days[day]), key=lambda s: order[s.key])
        book = DailyBook(config.slots, ranks)

        decisions = []
        today = {t: c[day] for t, c in contexts.items() if day in c}
        additions = Additions(config.additions, config.capital, config.slots, config.backup_capital, config.max_position)
        grown = {}  # money added so far, by ticker
        for entry in times:
            decisions += book.select([s for s in signals if s.spec in rules and s.spec.entry == entry],
                                     lambda s: facts[s.key]["refusal"])
            taken = {d.signal.ticker: d.signal for d in decisions if d.taken}
            added += _add(additions, entry, book.more_entries(rules, today, entry), taken, facts, grown, day)
        for d in decisions + _fourth_slot(signals, fourth, facts, book):
            f = facts[d.signal.key]
            rows.append(dict(f, day=day, ticker=d.signal.ticker, rule=d.signal.spec.rule, side=d.signal.side, score=d.score,
                             taken=d.taken, outcome=d.outcome))
        for d in decisions:  # the day's results count from the next day on
            if d.score is not None:
                ranks.record(d.signal.spec, facts[d.signal.key]["pct"])
    ledger = pd.DataFrame(rows, columns=COLUMNS)
    ledger = ledger.sort_values(["day", "entry_bar", "ticker", "rule"], kind="stable").reset_index(drop=True)
    return ledger, pd.DataFrame(added, columns=ADDITION_COLUMNS)


def _fourth_slot(signals, rules, facts, book):
    """The day's decisions of the fourth slot, once the book's are made: the slot is free again when its trade has ended."""
    slot, decisions, ends = DailyBook(1, FixedRanks(), set(book.traded), SLOT_TAKEN), [], {}
    for entry in sorted({r.entry for r in rules}):
        for ticker in [t for t, end in ends.items() if end < _bar_number(entry)]:
            slot.free_slot(ticker)
        new = slot.select([s for s in signals if s.spec in rules and s.spec.entry == entry], lambda s: facts[s.key]["refusal"])
        ends.update({d.signal.ticker: facts[d.signal.key]["exit_bar"] for d in new if d.taken})
        decisions += new
    return decisions


def _add(additions, entry, more_entries, taken, facts, grown, day):
    """The additions of one entry time, filled at its price."""
    slot = EvenSlots(additions.capital, additions.slots)
    positions = []
    for ticker, signal in taken.items():
        f = facts[signal.key]
        price, refusal = f["later"].get(entry, (None, "closed"))
        shares = slot.shares(f["entry"])
        if refusal is None and shares:  # none: one share costs more than the slot
            positions.append(Position(ticker, shares * f["entry"], signal.spec.entry,
                                      grown.get(ticker, 0.0)))
    rows = []
    for a in additions.decide(entry, len(taken), more_entries, positions):
        if a.rule.mode == "live":
            grown[a.ticker] = grown.get(a.ticker, 0.0) + a.money
        signal = taken[a.ticker]
        f = facts[signal.key]
        price = f["later"][entry][0] * f["factor"]
        pct = signal.side * (f["exit"] / price - 1) * 100 - f["cost"]
        rows.append(dict(day=day, addition=a.rule.name, mode=a.rule.mode, ticker=a.ticker, rule=signal.spec.rule,
                         side=signal.side, time=entry.strftime("%H:%M"), money=a.money, shares=a.shares(price), price=price, exit=f["exit"],
                         pct=pct, usd=a.money * pct / 100, usd_whole=a.shares(price) * price * pct / 100))
    return rows


class _History:
    """The market data client of a replayed session: every bar that has ended when the engine asks."""

    def __init__(self, frames):
        self.frames = frames

    def warmup(self, tickers, start, end):
        return {t: f[(f.index >= start) & (f.index <= end)] for t, f in self.frames.items() if t in tickers}


def _bars_until(ticker, start, end):
    """The study's bars of one ticker, long enough before `start` for the strategy's history; none before its listing."""
    sessions = _sessions(ticker, DATA_END)
    first = pd.Timestamp(start) - timedelta(days=HISTORY_DAYS + 10)
    parts = [bars for day, bars in sorted(sessions.items()) if first <= day <= pd.Timestamp(end)]
    frame = pd.concat(parts) if parts else next(iter(sessions.values()))[:0]
    return ticker, frame.tz_localize(ET) if frame.index.tz is None else frame.tz_convert(ET)


def _last_close(today, clock):
    """The quote of the simulated broker: the close of the last bar that has ended; from 15:55 on the day's last one, at which
    the ledger's trades end."""
    def quote(ticker):
        frame = today[ticker]
        if clock.now.time() < time(15, 55):
            frame = frame[frame.index <= clock.now - timedelta(minutes=5)]
        cents = round(float(frame.Close.iloc[-1]) * 100, 4)  # some closes have fractions of a cent, orders can't
        return math.floor(cents) / 100, math.ceil(cents) / 100
    return quote


def _rows_match_cash(folder, broker):
    """What is wrong with the broker's side of a day, or None."""
    rows = [r for path in Path(folder).glob("*_trades_*.csv") for r in csv.DictReader(open(path, newline=""))]
    pnl = sum(float(r["pnl"]) for r in rows if r["action"] in ("SELL", "COVER") and r["order"] != "FAILED")
    if broker.held() or broker.working():
        return f"the broker still has {broker.held()} and {len(broker.working())} working orders"
    if abs(pnl - broker.cash) > 0.02 * max(len(rows), 1):
        return f"P&L {pnl:.2f}, cash at the broker {broker.cash:.2f}"
    return None


def _went_wrong(notes, runner):
    """The engine's safety nets end at the same prices as its own orders: that they were needed shows only in what it said
    and in the reasons of its exits. Live an error in the strategy is alerted instead of raised."""
    bad = [n for n in notes for text in ("ERROR", "FAILED", "STILL OPEN", "NOT FLAT", "LEFT OVER", "BY HAND", "TOO LATE") if text in n]
    bad += [f"{key} closed for {p.exit_reason}" for key, p in runner.positions.items() if p.exit_reason not in ("stop", "close", "bar_close")]
    return "; ".join(bad) or None


def run_day(config, day, frames, restarts=(), seed=0, sim=False, logs=None):
    """One session of the strategy in the shared runner: (the strategy at the end, its decisions, its positions, those it left open).
    frames: each ticker's bars up to the session, split-adjusted as of it. logs: a folder for the files the engine writes with
    mock fills: the trades CSV and the decision log."""
    shuffle, clock = random.Random(seed), SimClock(ET.localize(datetime.combine(day, time(9))))
    today = {t: f[f.index.date == day] for t, f in frames.items()}
    decisions, notes = {}, []
    broker = SimBroker(clock, _last_close(today, clock)) if sim else None
    # mock: the closing orders at 16:00, at the last bar's close: the closing auction the ledger assumes
    options = (dict(mock=False, execution_client=broker, exit_mode="timed", after_close_minutes=15) if sim
               else dict(close_lead_minutes=0))

    def engine(folder):
        journal = None if logs is None else DecisionLog(folder, LOG_PREFIX, config, clock, earnings=lambda ticker: "")
        strategy = HighGrowthTickerPatternsStrategy(config, journal=journal)
        runner = StrategyRunner(strategy, _History(frames), capital=config.total_capital, slots=config.total_slots,
                                state_file=Path(folder) / "state.json", trades_dir=folder, notify=notes.append,
                                now=clock, **options)
        if logs is not None:
            runner.file_prefix = LOG_PREFIX
        runner.prepare()
        return runner

    def keep(runner):
        for d in runner.strategy.decisions:
            decisions[d.signal.key] = d

    stops = [ET.localize(datetime.combine(day, t)) for t in restarts]
    with tempfile.TemporaryDirectory() as folder, simulated(clock):
        runner = engine(folder)

        def move(to):
            nonlocal runner
            while stops and stops[0] <= to:  # killed: nothing is saved on the way out
                clock.now = max(stops.pop(0), clock.now)
                keep(runner)
                runner = engine(folder)
            clock.now = max(to, clock.now)  # orders take time

        for minute in range(5, 391, 5):
            end = ET.localize(datetime.combine(day, time(9, 30))) + timedelta(minutes=minute)
            stamp = end - timedelta(minutes=5)
            order = [t for t in frames if stamp in today[t].index]
            shuffle.shuffle(order)
            for i, ticker in enumerate(order):
                move(max(clock.now, end + timedelta(seconds=i * min(1, 12 / len(order)))))  # in 12 s however many there are
                row = today[ticker].loc[stamp]
                runner._on_bar(ticker, dict(time=stamp, open=float(row.Open), high=float(row.High), low=float(row.Low),
                                            close=float(row.Close), volume=float(row.Volume)))
                if minute < 390:  # the closing auction comes after all the last bars
                    runner.tick()
            for seconds in (31, 200):
                move(end + timedelta(seconds=seconds))
                runner.tick()
        left = runner.open_positions()
        keep(runner)
        runner.finish()
        wrong = (_rows_match_cash(folder, broker) or _went_wrong(notes, runner)) if sim else None
        assert not wrong, f"{day}: {wrong}"
        if logs is not None:
            logs.mkdir(parents=True, exist_ok=True)
            for path in Path(folder).glob(f"{LOG_PREFIX}_*.csv"):
                shutil.copy(str(path), str(logs / path.name))
    return runner.strategy, decisions, runner.positions, left


def _run_days(config, days, frames, factors, restarts, sim, logs):
    signals, trades, added = [], [], []
    for day in days:
        first, last = (ET.localize(datetime.combine(d, time(0))) for d in (day - timedelta(days=HISTORY_DAYS + 5),
                                                                           day + timedelta(days=1)))
        near = {t: f[(f.index >= first) & (f.index < last)][["Open", "High", "Low", "Close"]] * factors[day][t]
                for t, f in frames.items()}
        near = {t: f.assign(Volume=frames[t].Volume.reindex(f.index) / factors[day][t]) for t, f in near.items()}
        strategy, decisions, positions, left = run_day(config, day, near, restarts, day.toordinal(), sim, logs)
        assert not left, f"{day}: still open after the closing orders: {left}"
        signals += [dict(day=day, key=key, side=d.signal.side, score=d.score, outcome=d.outcome) for key, d in decisions.items()]
        for key, p in positions.items():
            ticker, rule, stamp = key.split("|")
            shares, price = strategy.fills[ticker]
            more = [r for r in strategy.added if r["ticker"] == ticker and r["outcome"] == "sent"]
            assert p.shares == shares + sum(r["filled"] for r in more), f"{day} {key}: {p.shares} shares"
            trades.append(dict(day=day, key=f"{ticker}:{rule}", side=1 if p.signal == "BULLISH" else -1,
                               entry_bar=_bar_number(datetime.fromisoformat(stamp)), shares=shares,
                               entry=price, exit=float(p.exit_fill_price if sim else p.simulated_exit_mid),
                               stopped=p.exit_reason == "stop"))
        added += [dict(r, day=day, key=f"{r['ticker']}:{r['name']}") for r in strategy.added]
    return signals, trades, added


def run_engine(config, start, end, restarts=(), workers=6, sim=False, logs=None):
    """(every decision, every trade, every addition) of the strategy in the runner, as data frames"""
    with ProcessPoolExecutor(workers) as pool:
        frames = dict(pool.map(_bars_until, *zip(*[(t, start, end) for t in config.tickers + config.reference_tickers])))
        days = [d for d in sorted(set(frames["QQQ"].index.date)) if start <= d <= end]
        splits = _lab(DATA_END).sp.SPLITS
        factors = {d: {t: _raw_factor(pd.Timestamp(d), splits.get(t, [])) for t in frames} for d in days}
        jobs = [pool.submit(_run_days, config, days[i::workers], frames, factors, restarts, sim, logs) for i in range(workers)]
        parts = [j.result() for j in jobs]
    return tuple(pd.DataFrame([row for part in parts for row in part[i]] or None, columns=None if any(p[i] for p in parts) else
                              ["day", "key"]).sort_values(["day", "key"]).reset_index(drop=True) for i in (0, 1, 2))


def addition_differences(ledger, added, cents=0):
    """What the strategy added otherwise than the ledger, one text each. An addition below one share isn't sent. cents: by which
    the fills may differ; an addition is as large as what its position cost."""
    def rows(frame, time_column, name):
        return {(pd.Timestamp(r["day"]).date(), r[name], r["ticker"]): (r["mode"], r[time_column], int(r["shares"]),
                                                                       round(r["money"], 4), round(r["price"], 6))
                for r in frame.to_dict("records")}
    want, got = rows(ledger, "time", "addition"), rows(added, "entry", "name")

    def same(a, b):
        if a is None or b is None or not cents:
            return a == b
        return (a[:2] == b[:2] and a[4] == b[4] and abs(a[3] - b[3]) <= cents / 100 * (a[2] + 1) and abs(a[2] - b[2]) <= 1)

    out = [f"{at}: ledger {want.get(at)}, strategy {got.get(at)}" for at in sorted(set(want) | set(got))
           if not same(want.get(at), got.get(at))]
    refused = [r for r in added.to_dict("records") if r["outcome"] not in ("sent", SHADOW) and r["shares"]]
    return out + [f"{r['day']} {r['key']}: {r['outcome']}" for r in refused]


def differences(ledger, signals, trades, config, cents=0):
    """What the strategy did otherwise than the ledger, one text each. cents: by which its fills may differ."""
    slot, out = EvenSlots(config.capital, config.slots), []
    expected = {(row.day.date(), f"{row.ticker}:{row.rule}"): row for row in ledger.itertuples()}
    got = {(row.day, row.key): row for row in signals.itertuples()}
    traded = {(row.day, row.key): row for row in trades.itertuples()}
    for at in sorted(set(expected) | set(got) | set(traded)):
        want, signal, trade = expected.get(at), got.get(at), traded.get(at)
        if want is None and trade is None and signal.outcome == SHADOW:  # logged only; the ledger has the live rules
            continue
        if want is None:
            out.append(f"{at}: not in the ledger")
        elif signal is None or signal.outcome != want.outcome or signal.side != want.side:
            out.append(f"{at}: ledger {want.outcome}, strategy {signal and signal.outcome}")
        elif want.taken != (trade is not None):
            out.append(f"{at}: taken {want.taken}, traded {trade is not None}")
        elif trade is not None and not (
                (trade.side, trade.entry_bar, trade.stopped, trade.shares) == (want.side, want.entry_bar, want.stopped,
                                                                              slot.shares(want.entry))
                and max(abs(trade.entry - want.entry), abs(trade.exit - want.exit)) < cents / 100 + 1e-6):
            out.append(f"{at}: ledger {want.entry} -> {want.exit} x{slot.shares(want.entry)} stopped {want.stopped}, strategy "
                       f"{trade.entry} -> {trade.exit} x{trade.shares} stopped {trade.stopped}")
    return out


def dollars(taken, capital=None, slots=3):
    """P&L of each trade: at $10k a trade, or in whole shares of a slot of `capital`."""
    if capital is None:
        return taken.pct * 100
    shares = taken.entry.map(EvenSlots(capital, slots).shares)
    return shares * taken.entry * taken.pct / 100


def summary(label, usd, days, capital, trades=None):
    daily = usd.groupby(days).sum()
    equity = daily.cumsum()
    months = daily.resample("M").sum()
    return (f"{label:28s} {len(usd) if trades is None else trades:5d} trades  ${usd.sum():+10,.0f}  max drawdown {(equity - equity.cummax()).min() / capital:6.1%}  "
            f"worst day {daily.min() / capital:6.1%}  months up {(months > 0).sum()}/{(months != 0).sum()}")


def additions_summary(config, taken, added):
    """The book in whole shares of its slots, alone and with the additions."""
    base = dollars(taken, config.capital, config.slots).groupby(taken.day).sum()

    def line(label, rows):
        total = pd.concat([base, rows.set_index("day").usd_whole])
        early = rows[rows.day.dt.year < 2025].usd_whole.sum()
        most = rows.groupby("day").money.sum().max() if len(rows) else 0
        return (summary(label, total, total.index, config.capital, len(taken))
                + f"  added ${rows.usd_whole.sum():+,.0f} on {rows.day.nunique()} days (before 2025 ${early:+,.0f}), "
                  f"${most:,.0f} at most")

    added = added.assign(day=pd.to_datetime(added.day))
    lines = [line("book alone", added[:0])]
    for rule in config.additions:
        if rule.mode != "off":
            lines.append(line(f"+ {rule.name} ({rule.mode})", added[added.addition == rule.name]))
    return "\n".join(lines + [line("+ all live additions", added[added["mode"] == "live"])])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    book = commands.add_parser("book")
    book.add_argument("--config", default=str(CONFIG))
    book.add_argument("--start", type=date.fromisoformat, default=date(2020, 1, 1))
    book.add_argument("--end", type=date.fromisoformat, default=DATA_END)
    book.add_argument("--lab-settings", action="store_true")
    book.add_argument("--capital", type=float, nargs="+", default=[30_000, 10_000])
    book.add_argument("--out")
    book.add_argument("--additions", action="store_true")
    book.add_argument("--additions-out")
    run = commands.add_parser("run")
    run.add_argument("--config", default=str(CONFIG))
    run.add_argument("--start", type=date.fromisoformat, default=date(2026, 10, 1))
    run.add_argument("--end", type=date.fromisoformat, default=DATA_END)
    run.add_argument("--restart", type=time.fromisoformat, nargs="*", default=[])
    run.add_argument("--broker", choices=["mock", "sim"], default="mock")
    run.add_argument("--logs-out", type=Path, metavar="FOLDER")
    args = parser.parse_args()
    if args.command == "run":
        if args.end > DATA_END:
            parser.error(f"the study's bars end on {DATA_END}")
        if args.logs_out is not None and args.logs_out.exists() and any(args.logs_out.iterdir()):
            parser.error(f"{args.logs_out} is not empty")
        config = load_config(args.config)
        signals, trades, more = run_engine(config, args.start, args.end, sorted(args.restart), sim=args.broker == "sim",
                                           logs=args.logs_out)
        ledger, added = run_with_additions(config, args.start, DATA_END)
        ledger, added = (f[f.day <= pd.Timestamp(args.end)] for f in (ledger, added))
        cents = int(args.broker == "sim")
        wrong = differences(ledger, signals, trades, config, cents) + addition_differences(added, more, cents)
        print(f"{len(ledger)} signals and {int(ledger.taken.sum())} trades in the ledger, {len(signals)} and {len(trades)} by the "
              f"strategy, {len(added)} and {len(more)} additions: {'MATCH' if not wrong else f'{len(wrong)} DIFFERENT'}")
        print("\n".join(wrong[:20]))
        sys.exit(bool(wrong))
    if args.lab_settings and (args.additions or args.additions_out):
        parser.error("the additions are replayed at the live settings only")
    config = load_config(args.config)
    ledger, added = run_with_additions(config, args.start, args.end, args.lab_settings)
    in_fourth = (ledger.ticker + ":" + ledger.rule).isin([r.key for r in config.fourth_slot_rules])
    every, fourth, ledger = ledger, ledger[in_fourth & ledger.taken], ledger[~in_fourth]
    taken = ledger[ledger.taken]
    print(f"{len(ledger)} signals; not taken: {ledger[~ledger.taken].outcome.value_counts().to_dict()}")
    print(summary("$10k a trade", dollars(taken), taken.day, 30_000))
    if not args.lab_settings:
        for capital in args.capital:
            print(summary(f"${capital:,.0f}, whole shares", dollars(taken, capital, config.slots), taken.day, capital))
    if args.additions:
        print(additions_summary(config, taken, added))
    if len(fourth):
        both = pd.concat([taken, fourth])
        print(summary("fourth slot, $10k a trade", dollars(fourth), fourth.day, 10_000))
        print(summary("the book and it", dollars(both), both.day, 40_000))
        by_rule = (fourth.pct * 100).groupby(fourth.ticker + ":" + fourth.rule).agg(["size", "sum", "mean"])
        print("\n".join(f"  {key:28s} {r['size']:4.0f} trades  ${r['sum']:+8,.0f}  ${r['mean']:+5.0f} a trade" for key, r in by_rule.iterrows()))
    if args.out:
        every.to_csv(args.out, index=False)
    if args.additions_out:
        added.round(6).to_csv(args.additions_out, index=False)


if __name__ == "__main__":
    main()
