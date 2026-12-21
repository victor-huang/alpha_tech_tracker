"""Ticker-specific intraday patterns with as little hindsight as possible. $10k a trade, P&L in $, cost = max(15 bps,
one $0.01 tick + 5 bps) a round trip.

The selection procedure is fixed in advance and applied mechanically to any fit period:
  1. candidates = pattern variants (of the 80 in ticker_switch_lab) with 20+ trades in the fit period and a positive total
     in both its halves (by date);
  2. one variant per entry (the better of to-close / stop), ranked by fit total;
  3. trade the top 3, each $10k (none if there are no candidates).
Tests:
  A  fit on 2026 -> every earlier year (the QBTS-style question), all candidates reported, not only survivors;
     plus whether being a 2026 candidate raises the chance of making money in an earlier year (vs non-candidates)
  B  walk-forward: fit on the previous year only, and on all earlier years -> test the year (2026 included)
  C  the QBTS rule, untouched by this ticker's data: 10:00 gap follow + 20-day trend agree, 0.3 ADR stop
usage: ticker_wf.py TICKER"""
import os
import sys

os.environ["LAB_START"] = "2020-01-01"
T = sys.argv[1].upper()
sys.argv = [sys.argv[0], T]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

K = 3
f, C, var = lab.build()
yr = f.day.dt.year.values
years = sorted(set(yr))
P = {k: lab.single(C, v) for k, v in var.items()}


def select(fit):
    idx = np.nonzero(fit)[0]
    h1, h2 = idx[: len(idx) // 2], idx[len(idx) // 2:]
    cand = {}
    for k, x in P.items():
        if np.sum(~np.isnan(x[fit])) < 20:
            continue
        if np.nansum(x[h1]) > 0 and np.nansum(x[h2]) > 0:
            cand[k] = np.nansum(x[fit])
    best = {}
    for k, v in cand.items():
        base = k.rsplit("/", 1)[0]
        if base not in best or v > cand[best[base]]:
            best[base] = k
    ranked = sorted(best.values(), key=lambda k: -cand[k])
    return ranked[:K], sorted(cand, key=lambda k: -cand[k])


def basket(keys, mask):
    if not keys:
        return 0.0, 0
    x = np.column_stack([P[k] for k in keys])[mask]
    return np.nansum(x) * 100, int(np.sum(~np.isnan(x)))


def usd(v):
    return f"{v / 1000:+.1f}k"


pd.set_option("display.width", 250); pd.set_option("display.max_rows", 120)
print(f"=== {T}: {len(f)} sessions {f.day.min():%Y-%m-%d}..{f.day.max():%Y-%m-%d}; $10k a trade, "
      f"cost = max(15 bps, 1 tick + 5 bps)")
pr = f.groupby(yr).agg(px=("px", "median"), cost=("cost", "median"), oc=("o2c", lambda x: x.abs().mean()),
                       rng=("rng", "mean"), days=("day", "size"))
print("median price / median round-trip cost % / avg |open->close| % / avg range % by year")
print(pr.round(2).to_string())

# A: fit 2026 -> earlier years
fit26 = yr == 2026
top, cand = select(fit26)
print(f"\n-- A: chosen on 2026 only. {len(cand)} candidates (positive in both 2026 halves, 20+ trades); top {K}: {top}")
rows = {}
for k in cand:
    r = {y: np.nansum(P[k][yr == y]) * 100 for y in years}
    r["trades<2026"] = int(np.sum(~np.isnan(P[k][~fit26])))
    r["$/trade<2026"] = np.nanmean(P[k][~fit26]) * 100 if r["trades<2026"] else np.nan
    r["top3"] = "*" if k in top else ""
    rows[k] = r
if rows:
    print(pd.DataFrame(rows).T.round(0).to_string())
for lab_, keys in ((f"top {K} basket", top), ("all-candidate basket", cand)):
    print(f"   {lab_:<22}" + "  ".join(f"{y}: {usd(basket(keys, yr == y)[0])} ({basket(keys, yr == y)[1]})" for y in years))
early = [y for y in years if y < 2026]
tot = pd.DataFrame({k: [np.nansum(v[yr == y]) for y in years] for k, v in P.items()}, index=years).T
isc = tot.index.isin(cand)
print("   share of variants positive in each earlier year, 2026 candidates vs the rest: " +
      "  ".join(f"{y}: {np.mean(tot.loc[isc, y] > 0) * 100:.0f}% vs {np.mean(tot.loc[~isc, y] > 0) * 100:.0f}%"
                for y in early))
print("   rank corr of the 80 variant totals, 2026 vs each earlier year: " +
      " ".join(f"{y}:{tot[2026].rank().corr(tot[y].rank()):+.2f}" for y in early))

# B: walk-forward
print(f"\n-- B: walk-forward, top {K} chosen by the same procedure, tested on the next year")
wf = []
for i, y in enumerate(years[1:], 1):
    test = yr == y
    for lab_, fit in (("previous year", yr == years[i - 1]), ("all earlier", yr < y)):
        if fit.sum() < 120:
            continue
        keys, c_ = select(fit)
        v, n = basket(keys, test)
        wf.append({"year": y, "fit": lab_, "$": round(v), "trades": n, "$/trade": round(v / n) if n else 0,
                   "picks": ", ".join(keys) or "(none)"})
w = pd.DataFrame(wf)
if len(w):
    print(w.to_string(index=False))
    print(w.groupby("fit")["$"].agg(["sum", lambda s: f"{(s > 0).sum()}/{len(s)}"]).rename(
        columns={"sum": "total $", "<lambda_0>": "years +"}).to_string())

# C: the QBTS rule, fixed
g_ = ~np.isnan(P["gapfollow@10:00/s"]); t_ = ~np.isnan(P["trend20@10:00/c"])
agree = np.where(g_ & t_, P["mom@10:00/s"], np.nan)
gonly = np.where(g_ & ~t_, P["mom@10:00/s"], np.nan)
print("\n-- C: the QBTS rule, untouched by this ticker's data ($, trades)")
for lab_, x in (("gap + trend agree, stop", agree), ("gap follow, stop", P["gapfollow@10:00/s"]),
                ("trend follow, close", P["trend20@10:00/c"]), ("gap against trend (QBTS: skip)", gonly)):
    print(f"   {lab_:<32}" + "  ".join(f"{y}: {usd(np.nansum(x[yr == y]) * 100)} ({int(np.sum(~np.isnan(x[yr == y])))})"
                                       for y in years))
pd.to_pickle({"f": f, "P": P, "top26": top, "cand26": cand, "wf": w}, f"wf_{T}.pkl")
