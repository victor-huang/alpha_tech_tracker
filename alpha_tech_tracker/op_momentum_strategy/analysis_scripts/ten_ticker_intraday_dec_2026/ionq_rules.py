"""IONQ as a book ticker (doc section 23), at the planned live settings (restricted shorts skipped, $10k a trade).

  scan   the 2026-first pick over pattern_persistence.py's pool: rules positive in both halves of 2026 and what they did
         before (reads persistence_IONQ.pkl, written by `pattern_persistence.py IONQ`; --pickle gives its path)
  rules  every book rule unchanged on IONQ, the variants of its two leads, and lead 1 on the book's other tickers
  book   the 12-rule book with IONQ for QBTS or added, the slot conflicts of IONQ's rule, and QBTS below $10
IONQ's rule is the last one in ionq_book.json (the book's config plus that rule; a study file, not a live config), which
sizing_live.py --config also takes.
Run from the repo root. usage: ionq_rules.py scan|rules|book [--end 2026-12-23] [--pickle FILE]"""
import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hgtp_replay as h  # noqa: E402

START = date(2020, 1, 1)
CONFIG = Path(__file__).resolve().parent / "ionq_book.json"


class Signals:
    """Replaces hgtp_replay.ticker_signals: each rule is computed once; min_price can be set per ticker."""

    def __init__(self):
        self.raw, self.context, self.memo, self.min_price = h.ticker_signals, h.context_at, {}, {}
        h.ticker_signals, h.context_at, h.ProcessPoolExecutor = self, self._context_at, ThreadPoolExecutor

    def _context_at(self, ticker, before, row, session, factor=1.0):
        return self.context(ticker, before, row, session, factor, self.min_price.get(ticker, 10.0))

    def __call__(self, ticker, rules, start, end, lab_settings):
        out = []
        for r in rules:
            key = (ticker, r.rule, r.entry, r.side, r.stage, str(sorted(r.params.items())), r.stop_adr,
                   self.min_price.get(ticker))
            if key not in self.memo:
                self.memo[key] = self.raw(ticker, [r], start, end, lab_settings)
            out += [(day, replace(s, spec=r), f) for day, s, f in self.memo[key]]
        return sorted(out, key=lambda x: x[0])

    def pct(self, rule, end):
        got = [(d, f["pct"]) for d, _, f in self(rule.ticker, [rule], START, end, False) if not f["restricted"]]
        return pd.Series([p for _, p in got], index=pd.DatetimeIndex([d for d, _ in got]), dtype=float)


def line(p):
    if len(p) < 2:
        return f"{len(p)} trades"
    return (f"{len(p):3d} {p.sum() * 100:+7,.0f} avg {p.mean() * 100:+5.0f} t {p.mean() / (p.std() / len(p) ** 0.5):+.1f} "
            f"win {(p > 0).mean():.0%} worst {p.min() * 100:+.0f}")


def show(name, p):
    years = " ".join(f"{y}:{v.sum() * 100:+.0f}/{len(v)}" for y, v in p.groupby(p.index.year))
    print(f"{name:36s} 2026: {line(p[p.index.year == 2026])} | before: {line(p[p.index.year < 2026])} | {years}")


def scan(pickle):
    d = pd.read_pickle(pickle)
    day, x = pd.to_datetime(d["day"]), d["X"]
    now, first = day.year == 2026, day.month <= 6

    def total(m):
        return np.nansum(x[m], 0), (~np.isnan(x[m])).sum(0)
    (a, n), (b, k), (h1, _), (h2, _) = total(now), total(~now), total(now & first), total(now & ~first)
    with np.errstate(all="ignore"):
        t = np.nanmean(x[now], 0) / (np.nanstd(x[now], 0, ddof=1) / np.sqrt(n))
    r = pd.DataFrame({"trades": n, "usd": a, "t": t, "h1": h1, "h2": h2, "before": b, "trades_before": k}, index=d["names"])
    r = r[r.trades >= 15]
    both, top = r[(r.h1 > 0) & (r.h2 > 0)], r.nlargest(20, "t")
    print(f"{len(r)} rules with 15+ trades in 2026; {len(both)} positive in both halves; {(r.t > 2).sum()} with t > 2 "
          f"(best {r.t.max():.2f})")
    for name, y in (("all", r), ("both halves +", both), ("top 20 by t", top)):
        print(f"  before 2026, {name:14s} {y.before.sum() / y.trades_before.sum():+.1f} $ a trade, {(y.before > 0).mean():.0%} positive")
    print(both.sort_values("t", ascending=False).head(15).round(1).to_string())


def rules(signals, config, lead, end):
    print("-- the book's rules unchanged, on IONQ")
    show("QBTS itself: gap_trend_agree", signals.pct(next(r for r in config.rules if r.ticker == "QBTS"), end))
    done = set()
    for r in config.rules:
        shape = (r.rule, r.side, r.stage, r.stop_adr)
        if r is not lead and shape not in done:
            done.add(shape)
            show(f"{r.ticker}'s {r.rule} {r.side}", signals.pct(replace(r, ticker="IONQ"), end))
    print("-- lead 1: buy after a big down day (MA-down)")
    for move in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
        show(f"move > {move} ADR", signals.pct(replace(lead, params={"move_adr": move}), end))
    for stop in (0.2, 0.4, 0.5, None):
        show(f"stop {stop}", signals.pct(replace(lead, stop_adr=stop), end))
    show("the short side", signals.pct(replace(lead, side="short"), end))
    print("-- lead 1 unchanged on the book's other tickers")
    pool = []
    for ticker in dict.fromkeys(r.ticker for r in config.rules if r is not lead):
        pool.append(signals.pct(replace(lead, ticker=ticker), end))
        show(ticker, pool[-1])
    show("all of them", pd.concat(pool).sort_index())
    print("-- lead 2: follow a gap up at 10:00, to the close")
    follow = replace(next(r for r in config.rules if r.key == "SNDK:gap_follow"), ticker="IONQ", side="long", stop_adr=None)
    for gap in (0.1, 0.16, 0.25, 0.35):
        show(f"gap > {gap} ADR", signals.pct(replace(follow, params={"gap_adr": gap}), end))
    return follow


def book_line(name, ledger):
    taken = ledger[ledger.taken]
    d = taken.groupby("day").pct.sum() * 100
    fall = (d.cumsum() - d.cumsum().cummax()).min() / 300
    years = " ".join(f"{y}:{v:+.0f}" for y, v in d.groupby(d.index.year).sum().items())
    print(f"{name:26s} {len(taken)} trades {d.sum():+,.0f} drawdown {fall:.1f}% | {years}")


def books(signals, config, lead, end):
    plain = [r for r in config.rules if r is not lead]
    qbts = next(r for r in plain if r.ticker == "QBTS")
    swap = replace(qbts, ticker="IONQ")
    follow = replace(next(r for r in plain if r.key == "SNDK:gap_follow"), ticker="IONQ", side="long", stop_adr=None, rank=0.5)

    def run(some):
        return h.run_book(replace(config, rules=tuple(some)), START, end)
    book = run(plain)
    with_lead = run([*plain, lead])
    for name, ledger in (("book", book), ("IONQ for QBTS", run([swap if r is qbts else r for r in plain])),
                         ("QBTS and IONQ, same rule", run([*plain, swap])), ("no QBTS", run([r for r in plain if r is not qbts])),
                         ("+ buy after big down day", with_lead), ("+ follow gap up", run([*plain, follow])),
                         ("+ lead, ranked first", run([*plain, replace(lead, rank=9.0)]))):
        book_line(name, ledger)
    own = with_lead[with_lead.ticker == "IONQ"]
    before = book[book.taken].groupby("day").size().reindex(own.day).fillna(0).astype(int)
    kept = set(zip(with_lead[with_lead.taken].day, with_lead[with_lead.taken].ticker))
    out = book[book.taken & ~pd.Series(list(zip(book.day, book.ticker)), index=book.index).isin(kept)]
    print(f"\nIONQ signals {len(own)}, on days with this many book trades: {before.value_counts().sort_index().to_dict()}")
    print(f"skipped {len(own[~own.taken])} ({own[~own.taken].pct.sum() * 100:+,.0f}); pushed out {len(out)} "
          f"({out.pct.sum() * 100:+,.0f}) for IONQ's {own[own.day.isin(out.day)].pct.sum() * 100:+,.0f} on those days")
    print("\nQBTS by prior close, no price limit")
    signals.min_price["QBTS"] = 1.0
    lab = h._lab(end)
    prior = h.context_table(h.daily_bars(lab.load("QBTS", full_only=False))).prior_close
    p = signals.pct(qbts, end)
    under = prior.reindex(p.index) < 10
    for name, m in (("last 6 months", p.index >= pd.Timestamp(end) - pd.DateOffset(months=6)), ("all", p.index.year > 0)):
        print(f"  {name}: $10+ {line(p[m & ~under])} | under $10 {line(p[m & under])}")
    signals.min_price["QBTS"] = 5.0
    book_line("book, QBTS from $5", run(plain))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("part", choices=("scan", "rules", "book"))
    parser.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 23))
    parser.add_argument("--pickle", default="logs/stock_pattern_20261212/switch10/persistence_IONQ.pkl")
    args = parser.parse_args()
    if args.part == "scan":
        return scan(args.pickle)
    config = h.load_config(CONFIG)
    {"rules": rules, "book": books}[args.part](Signals(), config, config.rules[-1], args.end)


if __name__ == "__main__":
    main()
