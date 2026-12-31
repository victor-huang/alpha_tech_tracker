"""One extra $10k slot next to the 12-rule book's three: FTNT (gap down over 0.25 ADR), MPC (gap down below its MA8) and SPCX (red day + gap up)
share it, one trade a day; the FTNT buy after 10:30 and the book's own signals that found no slot can fill it when it is free.
The book's three slots never change.  Costs: FTNT 8 bps, MPC 7, FTNT after 10:30 5, SPCX and the book 15 (or 1 cent + 5 when more).
Not compounded.  Run from the repo root.  usage: fourth_slot.py [--end 2026-12-24]"""
import argparse
import itertools
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_ticker_book import dip_trades, rule_trades  # noqa: E402  (sets the bar history first)
import hgtp_replay as h  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from spcx_book import FIRST, fall, spcx_trades  # noqa: E402


def share(pools, order):
    """One trade a day: the earliest entry, ties by the order of the names."""
    t = pd.concat([pools[n].assign(src=n, prio=i) for i, n in enumerate(order)], ignore_index=True)
    return t.sort_values(["day", "entry_bar", "prio", "score"], ascending=[True, True, True, False], kind="stable").groupby("day").head(1)


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 24)); end = ap.parse_args().end
    led = h.run_book(h.load_config(h.CONFIG), date(2020, 1, 1), end); led["day"] = pd.to_datetime(led.day); base = led[led.taken]
    held = set(zip(base.day, base.ticker)); over = led[led.outcome == "no slot left"]; over = over[[k not in held for k in zip(over.day, over.ticker)]]
    pools = {"SPCX": spcx_trades(end), "FTNT": rule_trades("FTNT-biggap", end, 8), "MPC": rule_trades("MPC", end, 7), "FTNT 10:35": dip_trades("FTNT-dip", 5), "book overflow": over}
    s = h._lab(end).load("QQQ", full_only=False); days = pd.DatetimeIndex([d for d in map(pd.Timestamp, sorted(s)) if d >= pd.Timestamp("2020-01-01")])
    day = lambda t: t.groupby("day").pct.sum().mul(100).reindex(days).fillna(0)
    B = day(base); per = {"2020-25": days < "2026", "2026": days >= "2026", "since Jun 23": days >= FIRST}; cut = lambda t, k: t[t.day.isin(days[per[k]])]
    print("alone, $ / trades ($ a trade)")
    for n, t in pools.items(): print(f"  {n:14s}" + " | ".join(f"{k} {cut(t, k).pct.sum() * 100:+8,.0f}/{len(cut(t, k)):<4d}({(cut(t, k).pct.mean() if len(cut(t, k)) else 0) * 100:+4.0f})" for k in per))
    three = [set(pools[n].day) for n in ("SPCX", "FTNT", "MPC")]; m = per["since Jun 23"]; c = pd.Series([sum(d in x for x in three) for d in days], days)
    print(f"09:35 signals a day since Jun 23: {c[m].value_counts().sort_index().to_dict()}; 2026: {c[per['2026']].value_counts().sort_index().to_dict()}; 2020-25: {c[per['2020-25']].value_counts().sort_index().to_dict()}")
    print(f"\n{'the book, 3 slots':50s}" + " | ".join(f"{k} {B[w].sum():+8,.0f}{'':24s}dd {fall(B[w]):+6,.0f}" for k, w in per.items())); keep = {}
    sets = [["FTNT"], ["MPC"], ["SPCX"], ["FTNT", "MPC"], ["SPCX", "FTNT"], ["SPCX", "FTNT", "MPC"], ["SPCX", "FTNT", "MPC", "FTNT 10:35"], ["book overflow"], ["SPCX", "FTNT", "MPC", "book overflow"], ["SPCX", "FTNT", "MPC", "FTNT 10:35", "book overflow"], ["SPCX", "FTNT", "MPC", "book overflow", "FTNT 10:35"]]
    for o in sets:
        t = share(pools, o); D = day(t); keep[tuple(o)] = (t, D)
        print(f"+ {' > '.join(o):48s}" + " | ".join(f"{k} {D[w].sum():+8,.0f}/{len(cut(t, k)):<4d}({cut(t, k).pct.mean() * 100 if len(cut(t, k)) else 0:+4.0f}) {len(cut(t, k)) / w.sum():4.0%} dd {fall((B + D)[w]):+6,.0f}" for k, w in per.items()))
    print("\npriority among the three, slot P&L: " + "; ".join(f"{' > '.join(o)} " + " / ".join(f"{day(share(pools, o))[w].sum():+,.0f}" for w in per.values()) for o in itertools.permutations(("SPCX", "FTNT", "MPC"))))
    for o in (("SPCX", "FTNT", "MPC"), ("SPCX", "FTNT", "MPC", "FTNT 10:35")):
        t, D = keep[o]; print(f"\n{' > '.join(o)}"); m = per["2026"]
        for k in per: print(f"  {k}: from " + ", ".join(f"{n} {g.pct.sum() * 100:+,.0f}/{len(g)}" for n, g in cut(t, k).groupby("src")) + f"; won {(cut(t, k).pct > 0).mean():.0%}; correlation with the book {B[per[k]].corr(D[per[k]]):+.2f}; slot on the book's losing days {D[per[k] & (B < 0).values].sum():+,.0f}, on its idle days {D[per[k] & (B == 0).values].sum():+,.0f}; slot alone drawdown {fall(D[per[k]]):+,.0f}")
        print("  by year", D.resample("Y").sum().round(0).astype(int).set_axis(range(2020, 2027)).to_dict()); print("  2026 by month", D[m].resample("M").sum().round(0).astype(int).tolist(), " book", B[m].resample("M").sum().round(0).astype(int).tolist())
        z = D.values; rng = np.random.default_rng(3); w = z[rng.integers(0, len(z), (2000, len(z)))].sum(1); q = D[m].sort_values(); print(f"  2020-26 {z.sum():+,.0f}, resampled 5-95% {np.percentile(w, 5):+,.0f} to {np.percentile(w, 95):+,.0f}; 2026 without the 5 best days {q[:-5].sum():+,.0f}")


if __name__ == "__main__":
    main()
