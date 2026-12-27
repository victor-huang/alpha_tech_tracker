"""Three trades in the 3 slots: $10k more in all of them (the study's rule), or only in those that opened with the third one (the mock engine's
`third_trade`)?  The book with DELL for CRWD, CRWD in the shared 4th slot, idle money as before (dell_sizing.py).  "until 10:00": nothing added when the
third trade comes at 10:30, as in the engine.  Not compounded.  Run from the repo root.  usage: doubling_method.py [--end 2026-12-24]"""
import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_ticker_book import rule_trades  # noqa: E402  (sets the bar history first)
import hgtp_replay as h  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import dell_sizing  # noqa: E402,F401  (DELL's cost)
import sizing_four_slots as sf  # noqa: E402
import sizing_live as sz  # noqa: E402
from dell_book import dell_trades, refillable  # noqa: E402
from fourth_slot import share  # noqa: E402
from spcx_book import FIRST, fall, refill, spcx_trades  # noqa: E402


def three(which, usd=10_000, until=sz.AT_1000):
    """which: "all", "new" (opened with the third) or "old" (open before it)."""
    def plan(m, d):
        if len(d.book) != 3: return sf.today(m, d)
        bar = sf.third(d.book)
        if bar > until: return []
        return sf.each(m, [t for t in d.book if which == "all" or (t.entry_bar == bar) == (which == "new")], bar, usd)
    return plan


PLANS = {"idle only": lambda m, d: sf.today(m, d, dbl=0), "all three (the study)": three("all", until=99), "all three, until 10:00": three("all"), "just opened, until 10:00 (the mock)": three("new"),
         "just opened": three("new", until=99), "only those open before": three("old", until=99), "all three, $6k each": three("all", 6_000, 99), "all three, $7.5k each": three("all", 7_500, 99),
         "just opened, $12.5k each, until 10:00": three("new", 12_500), "just opened, $15k each, until 10:00": three("new", 15_000)}


def build(end):
    """The book's days since 2020: (Money, [Day, ...], DatetimeIndex)."""
    cfg = h.load_config(h.CONFIG); led = h.run_book(cfg, date(2020, 1, 1), end); led["day"] = pd.to_datetime(led.day); full = refillable(led, end)
    dell = dell_trades(end, 7); dell = dell[dell.rule.isin(["gap", "short"])].sort_values(["day", "entry_bar"]).groupby("day").head(1)
    book = refill(pd.concat([full[full.ticker != "CRWD"], dell], ignore_index=True)); pool = {"SPCX": spcx_trades(end), "CRWD": full[full.ticker == "CRWD"], "FTNT": rule_trades("FTNT-biggap", end, 8), "MPC": rule_trades("MPC", end, 7)}
    prices = sz.Prices([*cfg.tickers, "SPCX", "FTNT", "MPC", "DELL"], end); prices.restricted_shorts_skipped = True; m = sf.Money(prices); stage = prices.context["MRNA"].stage == 1
    rows = lambda x: {d: list(g.sort_values(["entry_bar", "score"], ascending=[True, False], kind="stable").itertuples()) for d, g in x.groupby("day")}
    days = pd.DatetimeIndex([d for d in map(pd.Timestamp, sorted(h._lab(end).load("QQQ", full_only=False))) if d >= pd.Timestamp("2020-01-01")])
    b, s = rows(book), rows(share(pool, list(pool))); D = [sf.Day(d, b.get(d, []), s.get(d, []), bool(stage.get(d, False))) for d in days]
    return m, D, days


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 24)); end = ap.parse_args().end
    m, D, days = build(end)
    per = {"2020-25": days < "2026", "2026": days >= "2026", "since Jun 23": days >= FIRST}; T, U = {}, {}
    for n, plan in PLANS.items():
        x = [[y for y in plan(m, d) if y[2]] for d in D]; T[n] = p = pd.Series([sum(t.pct for t in d.book + d.slot) * 100 + sum(m.added(t, k) * u / 1e4 for t, k, u in y) for d, y in zip(D, x)], days)
        U[n] = pd.Series([sum(u for *_, u in y) if len(d.book) == 3 else 0 for d, y in zip(D, x)], days); peak = max(len(d.book + d.slot) * 1e4 + sum(u for *_, u in y) for d, y in zip(D, x))
        five = lambda q: q.nsmallest(max(1, len(q) // 20)).mean()
        print(f"{n:38s} peak ${peak / 1000:.0f}k | " + " | ".join(f"{k} {p[w].sum():+8,.0f} dd {fall(p[w]):+7,.0f} worst {p[w].min():+6,.0f} worst 5% of days {five(p[w]):+5,.0f} sharpe {p[w].mean() / p[w].std() * 252 ** .5:.2f}"
              + (f" doubling {p[w].sum() - T['idle only'][w].sum():+7,.0f} on ${U[n][w].sum() / 1e6:.2f}m = {(p[w].sum() - T['idle only'][w].sum()) / U[n][w].sum() * 1e4:+4.0f}/$10k" if U[n][w].sum() else "") for k, w in per.items()))
    F = pd.DataFrame(T); print("\nby year"); print(F.groupby(F.index.year).sum().round(0).astype(int).T.to_string())
    third = [(d, sf.third(d.book)) for d in D if len(d.book) == 3]; print("\nthree-trade days by the time of the third trade and how many opened with it:", pd.Series([(k, sum(t.entry_bar == k for t in d.book)) for d, k in third if d.day.year == 2026]).value_counts().sort_index().to_dict(), "(2026)")
    a, n = F["all three (the study)"], F["just opened, until 10:00 (the mock)"]; rng = np.random.default_rng(9)
    for k, w in per.items():
        z = (a - n)[w].values; r = z[rng.integers(0, len(z), (3000, len(z)))].sum(1); print(f"{k}: all three minus the mock {z.sum():+,.0f}, 5-95% {np.percentile(r, 5):+,.0f} to {np.percentile(r, 95):+,.0f}, below zero {(r < 0).mean():.0%}")
    for n in ("all three (the study)", "just opened, until 10:00 (the mock)"): print("worst days", n, F[n].nsmallest(5).round(0).astype(int).rename(lambda d: str(d.date())).to_dict())


if __name__ == "__main__":
    main()
