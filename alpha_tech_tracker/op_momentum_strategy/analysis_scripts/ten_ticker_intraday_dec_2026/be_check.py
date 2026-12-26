"""Is BE's gap fade (gap > 0.5 ADR, enter 09:35 against the gap, hold to the close) fading, or in a normal losing stretch?
Results by period and side, the last 25 trades against every earlier run of 25 (in $ and in daily ranges), gaps filled,
and the 12-rule book without BE, or with one side only, its slots given to the next signals (config ranks, 3 slots, $10k a trade).
The default book buys only on BE since 2026-12-26; this script puts BE's shorts back, so it also keeps track of them.
Run from the repo root. usage: be_check.py [--end 2026-12-23]"""
import argparse
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hgtp_replay as h  # noqa: E402
from spcx_book import fall, refill  # noqa: E402

LAST = pd.Timestamp("2026-09-28")


def stats(x):
    p = x.pct * 100
    return dict(n=len(p), usd=p.sum(), avg=p.mean(), won=(p > 0).mean() * 100, t=p.mean() / p.std() * len(p) ** .5 if len(p) > 2 else np.nan,
                avg_adr=(x.gross / x.adr).mean(), filled=x.filled.mean() * 100, adr=x.adr.mean())


def table(title, groups):
    print(f"\n{title}\n" + pd.DataFrame({k: stats(x) for k, x in groups if len(x)}).T.round(2).to_string())


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 23)); end = ap.parse_args().end
    cfg = h.load_config(h.CONFIG); cfg = replace(cfg, rules=tuple(replace(r, side="both") if r.ticker == "BE" else r for r in cfg.rules))
    led = h.run_book(cfg, date(2020, 1, 1), end); led["day"] = pd.to_datetime(led.day)
    full = led[led.taken | led.outcome.str.contains("slot|full", case=False, na=False)]; base = led[led.taken]
    if set(refill(full).index) != set(base.index):
        sys.exit("the refill does not match run_book")
    s = {pd.Timestamp(d): x for d, x in h._lab(end).load("BE", full_only=False).items()}
    d = pd.DataFrame({k: dict(o=x.Open.values[0], h=x.High.max(), l=x.Low.min(), c=x.Close.values[-1], c0=x.Close.values[0]) for k, x in sorted(s.items())}).T
    d["pc"] = d.c.shift(); d["adr"] = ((d.h - d.l) / d.c * 100).rolling(20).mean().shift(); d["gap"] = (d.o / d.pc - 1) * 100
    d["filled"] = np.where(d.gap > 0, d.l <= d.pc, d.h >= d.pc)
    d["trend20"] = (d.pc / d.c.shift(21) - 1) * 100
    be = base[base.ticker == "BE"].join(d[["pc", "adr", "gap", "filled", "trend20", "c", "c0"]], on="day"); be["gross"] = be.side * (be.c / be.c0 - 1) * 100
    skipped = led[(led.ticker == "BE") & ~led.taken]; print(f"BE signals {(led.ticker == 'BE').sum()}, taken {len(be)}; not taken since 2026: {skipped[skipped.day >= '2026-01-01'].outcome.value_counts().to_dict()}")
    print("check, my gross less the replay's (points):", round(((be.gross - be.pct) - np.maximum(.15, 0)).abs().max(), 2))
    y26 = be[be.day >= "2026-01-01"]; last, before = be[be.day >= LAST], be[be.day < LAST]
    table("by year", be.groupby(be.day.dt.year)); table("2026 by month", y26.groupby(y26.day.dt.strftime("%m")))
    table("side", [(f"{a} {b}", x[x.side == v]) for a, x in (("2020-25", be[be.day < "2026"]), ("2026 to Sep 25", y26[y26.day < LAST]), ("last 13 wks", last)) for b, v in (("long", 1), ("short", -1))])
    table("buys by year", be[be.side > 0].groupby(be.day.dt.year)); table("shorts by year", be[be.side < 0].groupby(be.day.dt.year))
    print("\nlimits per side (drawn at random from its own trades)")
    for nm, v in (("buys", 1), ("shorts", -1), ("both", 0)):
        p = (be[be.side == v] if v else be).pct.values * 100; m = np.random.default_rng(1).choice(p, (20000, 30)).mean(1); r = pd.Series(p).rolling(30).mean()
        print(f"  {nm:7s} {len(p)} trades, sd {p.std():,.0f}, max drawdown {fall(pd.Series(p)):+,.0f}, 30-trade mean p5 {np.percentile(m, 5):+.0f}, P(<0) {(m < 0).mean():.0%}, 60-trade mean p5 {np.percentile(np.random.default_rng(2).choice(p, (20000, 60)).mean(1), 5):+.0f}, won {(p > 0).mean():.0%}, avg {p.mean():+.0f}, last 30 {r.iloc[-1]:+.0f}, lowest {r.min():+.0f}")
    big = (be.gap.abs() / be.adr); table("gap size in ADR", [(f"{a} {lo}-{hi}", x[(big[x.index] > lo) & (big[x.index] <= hi)]) for a, x in (("before", before), ("last", last)) for lo, hi in ((0, .75), (.75, 1.1), (1.1, 9))])
    table("20-day trend before the trade, against or with the fade", [(f"{a} {b}", x[(x.side * x.trend20 > 0) == v]) for a, x in (("before", before), ("last", last)) for b, v in (("with trend", True), ("against", False))])
    n = len(last); rng = np.random.default_rng(1); print(f"\nthe last {n} trades against earlier runs of {n}")
    for nm, v in (("$", be.pct * 100), ("ADR units", be.pct / be.adr)):
        a = v[be.day < LAST].values; now = v[be.day >= LAST].sum(); runs = np.convolve(a, np.ones(n), "valid"); boot = rng.choice(a, (20000, n)).sum(1)
        e = np.r_[0, v.cumsum()]; dd = e - np.maximum.accumulate(e)
        print(f"  {nm:10s} now {now:+,.2f}; earlier runs this bad {(runs <= now).mean():.1%} (worst {runs.min():+,.2f}); drawn at random {(boot <= now).mean():.1%}; drawdown now {dd[-1]:,.2f}, deepest before {dd[:len(a) + 1].min():,.2f}")
    g = d[(d.gap.abs() > .5 * d.adr)]; fill = g.filled.astype(float)
    half = fill.groupby([f"{k.year}H{1 if k.month <= 6 else 2}" for k in fill.index]).agg(["mean", "size"])
    print("\ngaps > 0.5 ADR filled in the session: " + ", ".join(f"{k} {u[0] * 100:.0f}% of {u[1]:.0f}" for k, u in half.iterrows()) + f"; last 180 days {fill[fill.index > pd.Timestamp(end) - pd.Timedelta(days=180)].mean():.0%}, last 13 weeks {fill[fill.index >= LAST].mean():.0%}")
    p30 = be.pct.rolling(30).mean() * 100; print(f"mean of the last 30 trades {p30.iloc[-1]:+.0f} (written pause level -90); share of earlier 30-trade windows below -90 {(p30[be.day < LAST].dropna() < -90).mean():.0%}")
    print("\nlast 13 weeks, trade by trade"); print(last.assign(usd=last.pct * 100)[["day", "side", "gap", "adr", "trend20", "filled", "usd"]].round(1).to_string(index=False))
    books = {"book": base, "no BE": refill(full[full.ticker != "BE"]), "BE long only": refill(full[(full.ticker != "BE") | (full.side > 0)]), "BE short only": refill(full[(full.ticker != "BE") | (full.side < 0)]),
             "long, rank 1.34": refill(full[(full.ticker != "BE") | (full.side > 0)].assign(score=lambda x: x.score.where(x.ticker != "BE", 1.34)))}
    days = pd.DatetimeIndex(sorted(led.day.unique())); print("\nthe book, freed slots refilled: P&L, max drawdown, trades")
    spans = [("2020-26", "2020-01-01", "2027"), ("2020-25", "2020-01-01", "2026"), ("2026", "2026-01-01", "2027"), ("since Jun 23", "2026-06-23", "2027"), ("last 13 wks", LAST, "2027")]
    print(f"{'':14s}" + "".join(f"{a:>26s}" for a, _, _ in spans))
    for nm, t in books.items():
        p = t.groupby("day").pct.sum().mul(100).reindex(days).fillna(0)
        print(f"{nm:14s}" + "".join(f"{f'{q.sum():+,.0f} {fall(q):+,.0f} {k}':>26s}" for q, k in ((p[(days >= a) & (days < b)], ((t.day >= a) & (t.day < b)).sum()) for _, a, b in spans)))
    key = lambda t: set(zip(t.day, t.ticker, t.rule)); add = books["no BE"]; add = add[[u not in key(base) for u in zip(add.day, add.ticker, add.rule)]]
    print("trades that take BE's slots:", len(add), f"{add.pct.sum() * 100:+,.0f}; 2026", (add.day >= "2026").sum(), f"{add[add.day >= '2026'].pct.sum() * 100:+,.0f}")
    print("\nbook and without BE, by year"); print(pd.DataFrame({k: t.groupby(t.day.dt.year).pct.sum() * 100 for k, t in books.items()}).round(0).T.to_string())


if __name__ == "__main__":
    main()
