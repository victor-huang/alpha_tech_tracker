"""Ticker-specific rules: choose on the ticker's own 2026 sessions only, then run unchanged on its earlier years.
Choices made on 2026 (no older data looked at):
  A  patterns positive in both 2026 halves (consistent inside 2026), ranked by 2026 total
  B  top 5 patterns by 2026 total
  S  10:00 state switch: per state (gap / 30-min move / opening volume) the 2026-best later pattern
  K  handover chain picked greedily on 2026
  D  the 09:35 drive, then the 10:00 state switch takes over
% of the position added up, net 15 bps a round trip ($ at $10k a trade = % x 100).
usage: ticker_oos.py TICKER"""
import os
import sys

os.environ["LAB_START"] = "2020-01-01"
T = sys.argv[1].upper()
sys.argv = [sys.argv[0], T]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

f, C, var = lab.build()
n = len(f)
yr = f.day.dt.year.values
h = np.where(f.day.dt.month.values <= 6, 1, 2)
fit = yr == 2026
years = sorted(set(yr))
P = {k: lab.single(C, v) for k, v in var.items()}


def row(x):
    x = np.asarray(x, float)
    out = {}
    for y in years:
        m = yr == y
        out[y] = np.nansum(x[m])
    out["trades<2026"] = int(np.sum(~np.isnan(x[~fit])))
    out["%/tr <2026"] = np.nanmean(x[~fit]) if out["trades<2026"] else np.nan
    out["%/tr 2026"] = np.nanmean(x[fit])
    out["yrs+ <2026"] = f"{sum(out[y] > 0 for y in years if y < 2026)}/{sum(1 for y in years if y < 2026)}"
    return out


pd.set_option("display.width", 250); pd.set_option("display.max_rows", 100)
print(f"=== {T}: {n} sessions {f.day.min():%Y-%m-%d}..{f.day.max():%Y-%m-%d}; chosen on 2026 only, tested on earlier years")
print("sum|open->close| %: " + " ".join(f"{y}:{f.o2c.abs()[yr == y].sum():.0f}" for y in years))
t26 = {k: (np.nansum(v[fit & (h == 1)]), np.nansum(v[fit & (h == 2)]), np.nansum(v[fit])) for k, v in P.items()}
A = sorted([k for k, v in t26.items() if v[0] > 0 and v[1] > 0], key=lambda k: -t26[k][2])
B = sorted(t26, key=lambda k: -t26[k][2])[:5]
print(f"\n-- A: patterns positive in both 2026 halves ({len(A)} of {len(P)})")
print(pd.DataFrame({k: row(P[k]) for k in A}).T.round(2).to_string())
print("\n-- B: top 5 by 2026 total")
print(pd.DataFrame({k: row(P[k]) for k in B}).T.round(2).to_string())
bask = {}
if A:
    bask["A basket (each pattern 1/len)"] = np.nanmean(np.column_stack([np.nan_to_num(P[k]) for k in A]), 1)
    bask["A top 1"] = P[A[0]]
bask["B basket"] = np.nanmean(np.column_stack([np.nan_to_num(P[k]) for k in B]), 1)
pick, st = lab.state_pick(C, var, f, fit)
bask["S 10:00 state switch"] = lab.single(C, lab.apply_state(var, pick, st, n))
legs = lab.greedy(C, var, fit)
bask["K chain " + " > ".join(legs)] = lab.chain(C, [var[k] for k in legs])[0]
dr = max(["drive@09:35/c", "drive@09:35/s", "drive>0.05@09:35/c", "drive>0.05@09:35/s"], key=lambda k: np.nansum(P[k][fit]))
bask[f"D {dr} then state switch"] = lab.chain(C, [var[dr], lab.apply_state(var, pick, st, n)])[0]
print("\n-- Baskets and switches (state picks: " + ", ".join(f"{s}={k}" for s, k in pick.items()) + ")")
print(pd.DataFrame({k: row(v) for k, v in bask.items()}).T.round(2).to_string())
tot = pd.DataFrame({k: [np.nansum(v[yr == y]) for y in years] for k, v in P.items()}, index=years).T
print("\n-- rank corr of all 80 pattern totals, 2026 vs each earlier year: " +
      " ".join(f"{y}:{tot[2026].rank().corr(tot[y].rank()):+.2f}" for y in years if y < 2026))
pd.to_pickle({"f": f, "P": P, "A": A, "B": B, "pick": pick, "legs": legs}, f"oos_{T}.pkl")
