"""Per-trade watch list: rules that make a lot per trade even when they fire rarely. $10k a trade, P&L in $, cost =
max(15 bps, one $0.01 tick + 5 bps), sessions with a prior close below $10 skipped (lab defaults).

Rule pool (fixed in advance): the 80 pattern variants of ticker_switch_lab, each also restricted to MA-up, MA-consolidation
and MA-down days (prior daily closes; stage_wf definition), plus the QBTS gap + trend agree rule and its three MA subsets.

Selection, applied mechanically to any fit period:
  a rule qualifies with >= MIN_N trades, >= +$MIN_PT a trade, and a positive total in both halves of the fit sessions;
  one rule per entry base + stage (the better exit); ranked by $ a trade; top K kept.
Because a big pool and few trades make high $/trade easy to find by chance, every table shows the same numbers for all
qualifying rules and for the whole pool as the yardstick.
  A  chosen on 2026 -> each earlier year
  B  walk-forward: chosen on all earlier years -> the next year (2026 included)
Writes per_trade_watch_{T}.csv (the ledger: rule, chosen on, then each test year's $, trades) and prints it.
usage: per_trade_watch.py TICKER"""
import os
import sys

os.environ.setdefault("LAB_START", "2020-01-01")
T = sys.argv[1].upper()
sys.argv = [sys.argv[0], T]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

MIN_N, MIN_PT, K = 6, 100.0, 8
f, C, var = lab.build()
yr = f.day.dt.year.values
years = sorted(set(yr))
st = f.st_ma.values
base = {k: lab.single(C, v) for k, v in var.items()}
g_ = ~np.isnan(base["gapfollow@10:00/s"]); t_ = ~np.isnan(base["trend20@10:00/c"])
base["agree@10:00/s"] = np.where(g_ & t_, base["mom@10:00/s"], np.nan)
R = {}
for k, x in base.items():
    R[k + "|all"] = x
    for s, nm in ((1, "up"), (0, "cons"), (-1, "down")):
        R[f"{k}|ma-{nm}"] = np.where(st == s, x, np.nan)


def stats(x, m):
    v = x[m]
    n = int(np.sum(~np.isnan(v)))
    return np.nansum(v) * 100, n


def select(fit):
    idx = np.nonzero(fit)[0]
    h1 = np.zeros_like(fit); h1[idx[: len(idx) // 2]] = True
    h2 = fit & ~h1
    q = {}
    for k, x in R.items():
        tot, n = stats(x, fit)
        if n < MIN_N or tot / n < MIN_PT:
            continue
        if stats(x, h1)[0] > 0 and stats(x, h2)[0] > 0:
            q[k] = tot / n
    best = {}
    for k, v in q.items():
        b = k.split("|")[0].rsplit("/", 1)[0] + "|" + k.split("|")[1]
        if b not in best or v > q[best[b]]:
            best[b] = k
    return sorted(best.values(), key=lambda k: -q[k])[:K], q


def pooled(keys, m):
    if not keys:
        return 0.0, 0
    x = np.column_stack([R[k] for k in keys])[m]
    return np.nansum(x) * 100, int(np.sum(~np.isnan(x)))


def fmt(v, n):
    return f"{v / 1000:+.1f}k/{n} ({v / n:+.0f})" if n else "  -  "


pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200); pd.set_option("display.max_colwidth", 40)
print(f"=== {T}: {len(f)} sessions {f.day.min():%Y-%m-%d}..{f.day.max():%Y-%m-%d}; pool {len(R)} rules; "
      f"qualify: >= {MIN_N} trades, >= +${MIN_PT:.0f}/trade, both halves positive; top {K}")
print("cells: $ total / trades ($ a trade)")
ledger = []

# A
fit = yr == 2026
top, q = select(fit)
early = [y for y in years if y < 2026]
print(f"\n-- A: chosen on 2026 ({len(q)} rules qualify)")
rows = []
for k in top:
    r = {"rule": k, "2026": fmt(*stats(R[k], fit))}
    for y in early:
        r[str(y)] = fmt(*stats(R[k], yr == y))
    v, n = stats(R[k], yr < 2026)
    r["earlier"] = fmt(v, n)
    rows.append(r)
    ledger.append({"ticker": T, "rule": k, "chosen_on": "2026", "fit $/trade": round(stats(R[k], fit)[0] / max(1, stats(R[k], fit)[1])),
                   **{f"{y} $": round(stats(R[k], yr == y)[0]) for y in early},
                   **{f"{y} n": stats(R[k], yr == y)[1] for y in early}})
if rows:
    print(pd.DataFrame(rows).set_index("rule").to_string())
qual = list(q)
for nm, keys in ((f"top {K}", top), ("all qualifying", qual), ("whole pool", list(R))):
    print(f"   {nm:<15}" + "  ".join(f"{y}: {fmt(*pooled(keys, yr == y))}" for y in early) +
          f"   earlier: {fmt(*pooled(keys, yr < 2026))}")

# B
print("\n-- B: walk-forward, chosen on all earlier years -> the next year")
wf = []
for y in years[1:]:
    fit = yr < y
    if fit.sum() < 120:
        continue
    keys, q = select(fit)
    v, n = pooled(keys, yr == y)
    va, na = pooled(list(q), yr == y)
    vp, np_ = pooled(list(R), yr == y)
    wf.append({"year": y, "top K": fmt(v, n), "all qualifying": fmt(va, na), "whole pool": fmt(vp, np_),
               "picks": ", ".join(keys) or "(none)"})
    for k in keys:
        ledger.append({"ticker": T, "rule": k, "chosen_on": f"<{y}", f"{y} $": round(stats(R[k], yr == y)[0]),
                       f"{y} n": stats(R[k], yr == y)[1]})
if wf:
    w = pd.DataFrame(wf)
    print(w.drop(columns="picks").to_string(index=False))
    for r in wf:
        print(f"   {r['year']} picks: {r['picks']}")
L = pd.DataFrame(ledger)
L.to_csv(f"per_trade_watch_{T}.csv", index=False)
print(f"\nledger: per_trade_watch_{T}.csv ({len(L)} rows)")
