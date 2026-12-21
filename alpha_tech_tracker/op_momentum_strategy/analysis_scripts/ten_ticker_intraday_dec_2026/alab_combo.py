"""Combine prior-big-day fade (MA-down) with weak-close buy (MA-down), both 09:35 -> close, $10k a trade.
Versions: one trade a day (union; long on overlap; opposite signals cancel), two slots (both trade, $20k on overlap).
usage: alab_combo.py [TICKER]"""
import sys
import numpy as np
import pandas as pd

T = (sys.argv[1] if len(sys.argv) > 1 else "ALAB").upper()
a, b = pd.read_pickle(f"persistence_{T}.pkl"), pd.read_pickle(f"persistence_{T}_long.pkl")
assert (a["day"] == b["day"]).all()
col = lambda d, k: d["X"][:, d["names"].index(k)]
PB = col(a, "prevbig-fade@09:35/c|ma-down")                 # both sides
PBL = col(b, "prevbig-fade@09:35/c|ma-down")                # its long side
PBS = np.where(np.isnan(PBL), PB, np.nan)                   # its short side
WK = col(b, "prevweak-buy@09:35/c|ma-down")                 # long only
day = pd.to_datetime(a["day"]); yr = day.year.values; years = sorted(set(yr))
has = lambda x: ~np.isnan(x)
conflict = has(PBS) & has(WK)
one = np.where(has(PBL), PBL, np.where(has(WK) & ~conflict, WK, np.where(has(PBS) & ~conflict, PBS, np.nan)))
two = np.where(has(PB) | has(WK), np.nan_to_num(PB) + np.nan_to_num(WK), np.nan)
ntwo = has(PB).astype(int) + has(WK).astype(int)
longonly = np.where(has(PBL), PBL, WK)
print(f"=== {T}: {len(day)} sessions {day[0].date()}..{day[-1].date()}; overlaps: prevbig long & weak {int((has(PBL) & has(WK)).sum())},"
      f" prevbig short & weak (cancel) {int(conflict.sum())}")


def show(nm, x, n=None):
    n = has(x).astype(int) if n is None else n
    cum = np.cumsum(np.nan_to_num(x)); dd = (cum - np.maximum.accumulate(cum)).min()
    last = np.asarray(day >= day[-1] - pd.Timedelta(days=91))
    t = x[has(x)]
    cells = " ".join(f"{np.nansum(x[yr == y]) / 1e3:+5.1f}k/{n[yr == y].sum():<3d}" for y in years)
    print(f"  {nm:34s} {cells} | {t.sum() / 1e3:+6.1f}k {n.sum():4d} {t.sum() / n.sum():+5.0f}/tr win {np.mean(t > 0):.0%}"
          f" dd {dd / 1e3:+.1f}k last3m {np.nansum(x[last]) / 1e3:+.1f}k/{n[last].sum()}")
    return x


print("  cells: $ / trades by year " + " ".join(map(str, years)))
show("prior-big-day fade|ma-down", PB)
show("  its buy side", PBL)
show("  its short side", PBS)
show("weak-close buy|ma-down", WK)
show("combo: one trade a day", one)
show("combo: two slots", two, ntwo)
show("combo: long only (no shorts)", longonly)
m = pd.Series(np.nan_to_num(one), index=day).resample("M").sum() / 1e3
g = pd.DataFrame({"y": m.index.year, "m": m.index.month, "v": m.values}).pivot(index="y", columns="m", values="v")
g["Year"] = g.sum(1)
print("\n-- one trade a day, by month ($k)"); print(g.round(1).to_string())
print(f"   months positive {(m > 0).sum()}/{(m != 0).sum()}")
