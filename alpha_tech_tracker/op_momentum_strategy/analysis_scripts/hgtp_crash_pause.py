"""Research step R1 of the high-growth ticker patterns: does a pause during a crash day help?

Two samples, 2020-01-02 onward:
  book      the live settings' ledger, simulated again bar by bar ($30k capital, 3 slots, whole shares) with the strategy's
            own rules, trades and book; without a mechanism it has to give live_signals.csv trade for trade
  universe  dip-buys on tickers nobody picked: the study's point-in-time gap-down universe (univ/gapdown_univ.py: ADR 4-7%,
            gap below -0.5 ADR on an MA-down day, up from 09:30 to 10:00, bought at 10:00), at most 3 a day, deepest gap
            first, $10k each

Mechanisms (each alone):
  C1  emergency stop on the trades held to the close: 5-min close 0.75 / 1.0 / 1.5 ADR beyond the entry
  C2  daily loss limit, checked at every 5-min close on open + closed P&L after cost: at -3 / -5 / -7% of the capital no new
      entries ("halt"), or that and everything closed at that bar's close ("flat")
  C3  no dip-buy while QQQ, at the decision bar's close, is 1.5 / 2 / 3% under its prior close and below its open
  C4  at most 1 / 2 dip-buys a day
Dip-buys: the longs of BE, PLTR, CRWD, ALAB and MRNA. Exits by a mechanism are at the 5-min close, from the bar after the
entry to the 15:40 bar, at the study's cost plus --exit-slip bps.

Rules, fixed before the first run (2026-12-23):
  1. A setting passes a period when, against no mechanism, it loses less on QQQ's 20 worst days of the period (close to
     close), has a smaller worst day, no deeper max drawdown, and gives up at most 10% of the P&L (of its size, when the
     P&L is negative).
  2. Per mechanism (C2 halt and flat apart) the setting is chosen on the book's 2020-23: of those that pass, the one with
     the smallest worst day, then the higher P&L. None passes: the mechanism is out.
  3. The chosen setting has to pass, unchanged, on the book's 2024-26 and on the universe in both periods.
  4. The user's rule on top: over all years it cuts the book's max drawdown by at least a quarter and gives up at most 10%
     of its P&L.
The whole grid is printed, so that a different reading of the rules can be checked.

usage: hgtp_crash_pause.py [--exit-slip BPS] [--study-dir DIR]   (the universe needs the study's folder of outputs)"""
import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts import hgtp_replay as replay  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.book import DailyBook  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.config import load_config  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.ranks import FixedRanks  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.trades import LAST_STOP_BAR  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.strategies.daily_context import context_table, daily_bars  # noqa: E402

START, END = date(2020, 1, 1), date(2026, 12, 18)
CAPITAL, SLOTS, BARS = 30_000, 3, 78
LAST_CHECK = replay._bar_number(LAST_STOP_BAR)
DIP_TICKERS = {"BE", "PLTR", "CRWD", "ALAB", "MRNA"}
PERIODS = {"2020-23": (2020, 2023), "2024-26": (2024, 2026), "all": (2020, 2026)}
STUDY = "logs/stock_pattern_20261212"
GRID = ([("C1", f"{x} ADR", dict(stop=x)) for x in (0.75, 1.0, 1.5)]
        + [("C2 halt", f"-{x}%", dict(limit=x)) for x in (3, 5, 7)]
        + [("C2 flat", f"-{x}%", dict(limit=x, flat=True)) for x in (3, 5, 7)]
        + [("C3", f"QQQ -{x}%", dict(qqq=x)) for x in (1.5, 2, 3)]
        + [("C4", f"max {x}", dict(dips=x)) for x in (1, 2)])


class Candidate:
    """A signal with what the simulation needs. closes: the session's 78 closes, NaN for a missing bar."""

    def __init__(self, day, ticker, side, bar, price, closes, adr, cost, usd, dip, stop=None, signal=None, refused=None):
        self.day, self.ticker, self.side, self.bar, self.price = day, ticker, side, bar, price
        self.closes, self.adr, self.cost, self.usd, self.dip = closes, adr, cost, usd, dip
        self.stop, self.signal, self.refused = stop, signal, refused

    def pnl(self, price, slip=0.0):
        return self.usd * (self.side * (price / self.price - 1) - (self.cost + slip) / 100)


def simulate_day(candidates, choose, qqq, stop=None, limit=None, flat=False, qqq_drop=None, slip=0.0):
    """[(candidate, P&L, exit bar, reason)] of one day. choose(candidates of one entry bar) returns those entered.
    qqq: (its prior close, its open, its closes)."""
    done, open_, last, halted = [], [], {}, False

    def leave(c, k, reason):
        open_.remove(c)
        forced = reason in ("emergency stop", "loss limit")
        done.append((c, c.pnl(last[id(c)], slip / 100 if forced else 0.0), k, reason))

    for k in range(BARS):
        for c in list(open_):
            price = c.closes[k]
            if np.isnan(price):
                continue
            last[id(c)] = price
            if k > LAST_CHECK:
                continue
            if c.stop is not None and c.side * (price - c.stop) < 0:
                leave(c, k, "stop")
            elif c.stop is None and stop is not None and c.side * (price - c.price) <= -stop * c.adr:
                leave(c, k, "emergency stop")
        if limit is not None and not halted and k <= LAST_CHECK:
            total = sum(x[1] for x in done) + sum(c.pnl(last[id(c)]) for c in open_)
            if total <= -limit / 100 * CAPITAL:
                halted = True
                if flat:
                    for c in list(open_):
                        leave(c, k, "loss limit")
        now = [c for c in candidates if c.bar == k]
        if not now or halted:
            continue
        prior, first, closes = qqq
        if qqq_drop is not None and closes[k] <= prior * (1 - qqq_drop / 100) and closes[k] < first:
            now = [c for c in now if not c.dip]
        for c in choose(now):
            open_.append(c)
            last[id(c)] = c.price
    for c in list(open_):
        leave(c, BARS - 1, "close")
    return done


def book_chooser(dips=None):
    """The strategy's own DailyBook, with the refusals of the live settings and a cap on dip-buys."""
    book, taken = DailyBook(SLOTS, FixedRanks()), []

    def choose(now):
        by_key = {c.signal.key: c for c in now}

        def enter(signal):
            c = by_key[signal.key]
            if c.refused:
                return c.refused
            if dips is not None and c.dip and sum(t.dip for t in taken) >= dips:
                return "dip-buy cap"
            taken.append(c)
            return None

        before = len(taken)
        book.select([c.signal for c in now], enter)
        return taken[before:]
    return choose


def universe_chooser(dips=None):
    return lambda now: now[:min(SLOTS, dips or SLOTS)]  # sorted, deepest gap first


def _closes(frame):
    closes = np.full(BARS, np.nan)
    for t, price in zip(frame.index, frame.Close.values):
        k = replay._bar_number(t.time())
        if 0 <= k < BARS:
            closes[k] = price
    return closes


def _book_ticker(ticker, rules, order):
    lab = replay._lab(END)
    sessions, out = lab.load(ticker, full_only=False), []
    adr = context_table(daily_bars(sessions)).adr
    for day, signal, f in replay.ticker_signals(ticker, rules, START, END, False):
        frame = sessions[day]
        factor = f["entry"] / signal.entry_price
        shares = replay.EvenSlots(CAPITAL, SLOTS).shares(f["entry"])
        cost = max(0.15, 1.0 / frame.Open.values[0] + 0.05)
        out.append((order[signal.key], Candidate(
            day, ticker, signal.side, f["entry_bar"], signal.entry_price, _closes(frame), adr[day], cost,
            shares * signal.entry_price * factor, signal.side == 1 and ticker in DIP_TICKERS, signal.stop, signal,
            f["refusal"])))
    return out


def load_book():
    config = load_config(replay.CONFIG)
    order = {r.key: i for i, r in enumerate(config.rules)}
    tickers = {t: [r for r in config.rules if r.ticker == t] for t in dict.fromkeys(r.ticker for r in config.rules)}
    with ProcessPoolExecutor(6) as pool:
        jobs = [pool.submit(_book_ticker, t, rules, order) for t, rules in tickers.items()]
        found = sorted((x for job in jobs for x in job.result()), key=lambda x: (x[1].day, x[0]))
    return [c for _, c in found]


def load_qqq():
    """{day: (prior close, open, closes)}, and the close-to-close return of each day."""
    sessions = replay._lab(END).load("QQQ", full_only=False)
    close = daily_bars(sessions).close
    prior = close.shift(1)
    days = {d: (prior[d], x.Open.values[0], _closes(x)) for d, x in sessions.items() if d >= pd.Timestamp(START)}
    return days, (close / prior - 1)[close.index >= pd.Timestamp(START)]


def load_universe(study_dir):
    study_dir = Path(study_dir).resolve()
    os.environ.update(BARS_DIR=str(study_dir / "bars_v2"), AUTO_SPLITS="1")
    sys.path.insert(0, str(study_dir))
    import sndk_patterns as sp
    trades = pd.read_csv(study_dir / "switch10" / "univ" / "gapdown_univ_trades.csv", parse_dates=["day"])
    trades = trades[trades.day >= pd.Timestamp(START)]
    trades = trades.sort_values(["day", "gap", "ticker"]).groupby("day").head(SLOTS)  # no mechanism brings in a fourth
    out = []
    for ticker, rows in trades.groupby("ticker"):
        days, bars = sp.load(ticker)
        at = {pd.Timestamp(d): i for i, d in enumerate(days)}
        for r in rows.itertuples():
            closes = bars[at[r.day], 3].astype(float)
            assert abs((closes[-1] / closes[5] - 1) * 1e4 - r.e1000_L_ns) < 0.5, (ticker, r.day)
            out.append((r.gap, Candidate(r.day, ticker, 1, 5, closes[5], closes, r.adr_pct * r.pc, r.cost / 100, 10_000,
                                         True)))
    return [c for _, c in sorted(out, key=lambda x: (x[1].day, x[0]))]


def simulate(candidates, chooser, qqq_days, slip=0.0, stop=None, limit=None, flat=False, qqq=None, dips=None):
    days, rows = {}, []
    for c in candidates:
        days.setdefault(c.day, []).append(c)
    for day, today in days.items():
        for c, usd, k, reason in simulate_day(today, chooser(dips), qqq_days[day], stop, limit, flat, qqq, slip):
            rows.append((day, c.ticker, c.signal.spec.rule if c.signal else "gap_down", c.bar, k, reason, usd))
    return pd.DataFrame(rows, columns=["day", "ticker", "rule", "entry_bar", "exit_bar", "reason", "usd"])


def measures(trades, returns, years):
    lo, hi = years
    returns = returns[(returns.index.year >= lo) & (returns.index.year <= hi)]
    daily = trades.groupby("day").usd.sum().reindex(returns.index).fillna(0)
    equity = daily.cumsum()
    return dict(pnl=daily.sum(), crash=daily[returns.nsmallest(20).index].sum(), worst=daily.min(),
                drawdown=(equity - equity.cummax().clip(lower=0)).min())


def failed(m, base):
    """Which parts of rule 1 a setting misses."""
    out = [] if m["crash"] > base["crash"] else ["20 days"]
    out += [] if m["worst"] > base["worst"] else ["worst day"]
    out += [] if m["drawdown"] >= base["drawdown"] else ["drawdown"]
    return out + ([] if m["pnl"] >= base["pnl"] - 0.1 * abs(base["pnl"]) else ["P&L"])


def report(name, candidates, chooser, qqq_days, returns, slip):
    base_trades = simulate(candidates, chooser, qqq_days)
    base = {p: measures(base_trades, returns, y) for p, y in PERIODS.items()}
    rows, results = [], {}
    for mechanism, setting, options in [("none", "", {})] + GRID:
        trades = simulate(candidates, chooser, qqq_days, slip, **options)
        both = base_trades.merge(trades, on=["day", "ticker", "rule"], how="outer", suffixes=("", "_new"))
        changed = int((both.usd.fillna(1e9) - both.usd_new.fillna(1e9)).abs().gt(1e-6).sum())
        m = {p: measures(trades, returns, y) for p, y in PERIODS.items()}
        results[mechanism, setting] = m
        for p in PERIODS:
            misses = failed(m[p], base[p]) if mechanism != "none" else []
            rows.append(dict(mechanism=mechanism, setting=setting, period=p, **{k: round(v) for k, v in m[p].items()},
                             changed=changed if p == "all" else "",
                             result="" if mechanism == "none" else "pass" if not misses else "misses " + ", ".join(misses)))
    table = pd.DataFrame(rows)
    for p in PERIODS:
        print(f"\n=== {name}, {p} ($; crash = QQQ's 20 worst days of the period)")
        print(table[table.period == p].drop(columns="period").to_string(index=False))
    return base, results


def verdict(book, universe):
    (base, results), (ubase, uresults) = book, universe
    print("\n=== verdict")
    cut = {k: 1 - m["all"]["drawdown"] / base["all"]["drawdown"] for k, m in results.items() if k[0] != "none"}
    best = max(cut, key=cut.get)
    print(f"rule 4 wants the book's max drawdown cut by 25%; the best of all settings, {' '.join(best)}, cuts {cut[best]:.1%}")
    for mechanism in dict.fromkeys(m for m, _, _ in GRID):
        passing = [s for m, s, _ in GRID if m == mechanism and not failed(results[m, s]["2020-23"], base["2020-23"])]
        if not passing:
            print(f"{mechanism:8s} no setting passes the book's 2020-23: out")
            continue
        s = max(passing, key=lambda x: (results[mechanism, x]["2020-23"]["worst"], results[mechanism, x]["2020-23"]["pnl"]))
        m, u = results[mechanism, s], uresults[mechanism, s]
        checks = {"book 2024-26": failed(m["2024-26"], base["2024-26"])}
        checks.update({f"universe {p}": failed(u[p], ubase[p]) for p in ("2020-23", "2024-26")})
        checks["user's rule"] = (([] if m["all"]["drawdown"] >= 0.75 * base["all"]["drawdown"] else ["drawdown not cut by 25%"])
                                 + ([] if m["all"]["pnl"] >= 0.9 * base["all"]["pnl"] else ["P&L"]))
        print(f"{mechanism:8s} {s} chosen (passing: {', '.join(passing)}); "
              + "; ".join(f"{k}: {'pass' if not v else 'misses ' + ', '.join(v)}" for k, v in checks.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--exit-slip", type=float, default=0.0, help="extra cost in bps of an exit by a mechanism")
    parser.add_argument("--study-dir", default=str(ROOT / STUDY))
    args = parser.parse_args()
    qqq_days, returns = load_qqq()
    book = load_book()
    ledger = simulate(book, book_chooser, qqq_days)
    frozen = pd.read_csv(replay.OP / "backtest_result" / "hgtp_baseline" / "live_signals.csv", parse_dates=["day"])
    taken = frozen[frozen.taken]
    both = ledger.merge(taken.assign(usd=replay.dollars(taken, CAPITAL)), on=["day", "ticker", "rule"], how="outer")
    assert len(both) == len(taken) and (both.usd_x - both.usd_y).abs().max() < 1e-6, "not the frozen ledger's trades"
    print(f"book: {len(ledger)} trades, ${ledger.usd.sum():+,.0f}, the frozen ledger's trade for trade")
    first = report("book, $30k", book, book_chooser, qqq_days, returns, args.exit_slip)
    with ProcessPoolExecutor(1) as pool:  # a process of its own: the study's modules read their settings when imported
        universe = pool.submit(load_universe, args.study_dir).result()
    last = max(c.day for c in universe)
    second = report("point-in-time gap-down universe, max 3 a day at $10k", universe, universe_chooser, qqq_days,
                    returns[returns.index <= last], args.exit_slip)
    verdict(first, second)


if __name__ == "__main__":
    main()
