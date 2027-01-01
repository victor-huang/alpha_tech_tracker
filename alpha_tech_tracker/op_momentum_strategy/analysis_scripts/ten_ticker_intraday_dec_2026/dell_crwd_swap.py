"""DELL (gap + short, dell_book.py) in the book's 3 slots in place of CRWD, and CRWD in the shared 4th slot; against the other plans.
$10k a trade, not compounded, DELL pays COST bps.  Run from the repo root.  usage: dell_crwd_swap.py [--cost 7] [--end 2026-12-24]"""
import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dell_book import dell_trades, refillable  # noqa: E402  (sets the bar history first)
from add_ticker_book import rule_trades  # noqa: E402
import hgtp_replay as h  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from fourth_slot import share  # noqa: E402
from spcx_book import FIRST, fall, refill, spcx_trades  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--cost", type=float, default=7); ap.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 24)); a = ap.parse_args()
    led = h.run_book(h.load_config(h.CONFIG), date(2020, 1, 1), a.end); led["day"] = pd.to_datetime(led.day); base = led[led.taken]
    full = refillable(led, a.end); assert set(refill(full).index) == set(base.index), "the refill does not match run_book"
    dell = dell_trades(a.end, a.cost); dell = dell[dell.rule.isin(["gap", "short"])].sort_values(["day", "entry_bar"]).groupby("day").head(1)
    s = h._lab(a.end).load("QQQ", full_only=False); days = pd.DatetimeIndex([d for d in map(pd.Timestamp, sorted(s)) if d >= pd.Timestamp("2020-01-01")])
    day = lambda t: t.groupby("day").pct.sum().mul(100).reindex(days).fillna(0)
    per = {"2020-25": days < "2026", "2026": days >= "2026", "since Jun 23": days >= FIRST, "since Oct 26": days >= "2026-10-26"}; cut = lambda t, k: t[t.day.isin(days[per[k]])]
    crwd = full[full.ticker == "CRWD"]; pool = {"SPCX": spcx_trades(a.end), "FTNT": rule_trades("FTNT-biggap", a.end, 8), "MPC": rule_trades("MPC", a.end, 7), "DELL": dell, "CRWD": crwd}
    three = {"book": base, "book + DELL": refill(pd.concat([full, dell], ignore_index=True)), "DELL for CRWD": refill(pd.concat([full[full.ticker != "CRWD"], dell], ignore_index=True))}
    old = ["SPCX", "FTNT", "MPC"]
    plans = {"now: book | S F M": ("book", old), "book | S F M DELL": ("book", old + ["DELL"]), "book + DELL | S F M": ("book + DELL", old), "DELL for CRWD | S F M": ("DELL for CRWD", old),
             "DELL for CRWD | S F M CRWD": ("DELL for CRWD", old + ["CRWD"]), "DELL for CRWD | S F CRWD M": ("DELL for CRWD", ["SPCX", "FTNT", "CRWD", "MPC"]),
             "DELL for CRWD | S CRWD F M": ("DELL for CRWD", ["SPCX", "CRWD", "FTNT", "MPC"]), "DELL for CRWD | CRWD S F M": ("DELL for CRWD", ["CRWD"] + old)}
    print("CRWD's signals " + " | ".join(f"{k} {cut(crwd, k).pct.sum() * 100:+,.0f}/{len(cut(crwd, k))}, taken by the book {cut(crwd[crwd.taken], k).pct.sum() * 100:+,.0f}/{int(cut(crwd, k).taken.sum())}" for k in per)); T = {}
    print("3 slots | 4th slot in order (S SPCX, F FTNT, M MPC); change against now")
    for n, (b, o) in plans.items():
        f = share(pool, o); T[n] = D = day(three[b]) + day(f); N = T["now: book | S F M"]
        print(f"{n:28s}" + " | ".join(f"{k} {D[m].sum():+8,.0f} ({D[m].sum() - N[m].sum():+7,.0f}) dd {fall(D[m]):+6,.0f} worst {D[m].min():+6,.0f} sh {D[m].mean() / D[m].std() * 252 ** .5:.2f}" for k, m in per.items()))
        if "CRWD" in o: print("      4th slot: " + "; ".join(f"{k} " + ", ".join(f"{u} {v.pct.sum() * 100:+,.0f}/{len(v)}" for u, v in cut(f, k).groupby("src")) for k in per))
    print("\nby year, change against now"); rng = np.random.default_rng(6); N = T["now: book | S F M"]
    for n, D in T.items(): d = D - N; print(f"  {n:28s}{d.groupby(d.index.year).sum().round(0).astype(int).to_dict()}")
    best = T["DELL for CRWD | S F M CRWD"]; print("\nDELL for CRWD | S F M CRWD minus another plan, resampled 5-95% of 2020-26")
    for n in list(plans)[:4]: d = (best - T[n]).values; w = d[rng.integers(0, len(d), (2000, len(d)))].sum(1); print(f"  {n:28s}{d.sum():+,.0f}: {np.percentile(w, 5):+,.0f} to {np.percentile(w, 95):+,.0f}, below zero {(w < 0).mean():.0%}")
    print("\n2026 by month"); [print(f"  {n:28s}{T[n]['2026'].resample('M').sum().round(0).astype(int).tolist()}") for n in ("now: book | S F M", "book | S F M DELL", "DELL for CRWD | S F M CRWD")]


if __name__ == "__main__":
    main()
