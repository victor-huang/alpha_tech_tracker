"""Combine the gap-follow and trend20 10:00 rules on one ticker ($10k a trade, net 15 bps).
Both trade the 09:30-10:00 direction at 10:00; they differ in the filter (gap same way / prior close on that side of MA20).
usage: combine_rules.py [TICKER]"""
import sys
import numpy as np
import pandas as pd

T = sys.argv[1].upper() if len(sys.argv) > 1 else "QBTS"
d = pd.read_pickle(f"oos_{T}.pkl"); f, P = d["f"], d["P"]
yr = f.day.dt.year.values
g_ = ~np.isnan(P["gapfollow@10:00/s"]); t_ = ~np.isnan(P["trend20@10:00/c"])
mc, ms = P["mom@10:00/c"], P["mom@10:00/s"]  # same entry and side; c = to close, s = 0.3 ADR stop
nan = np.full(len(f), np.nan)
R = {
    "gap follow /stop": P["gapfollow@10:00/s"],
    "trend follow /close": P["trend20@10:00/c"],
    "trend follow /stop": P["trend20@10:00/s"],
    "either fires /close": np.where(g_ | t_, mc, nan),
    "either fires /stop": np.where(g_ | t_, ms, nan),
    "either: gap days stop, trend-only days close": np.where(g_, ms, np.where(t_, mc, nan)),
    "both agree /close": np.where(g_ & t_, mc, nan),
    "both agree /stop": np.where(g_ & t_, ms, nan),
    "gap only (trend disagrees) /stop": np.where(g_ & ~t_, ms, nan),
    "trend only (no gap signal) /close": np.where(t_ & ~g_, mc, nan),
    "every day 30-min direction /close": mc,
}
# switch by recent results: each day use the rule with the better P&L over its last N trades before today
for N in (20, 40):
    a, b = pd.Series(P["gapfollow@10:00/s"]), pd.Series(P["trend20@10:00/c"])
    ra = a.dropna().rolling(N).sum().reindex(a.index).ffill().shift(1)
    rb = b.dropna().rolling(N).sum().reindex(b.index).ffill().shift(1)
    use_a = (ra > rb).values
    R[f"switch to the rule better over its last {N} trades"] = np.where(use_a, a.values, b.values)
R["two $10k slots: gap follow + trend follow"] = np.nansum(np.column_stack([P["gapfollow@10:00/s"], P["trend20@10:00/c"]]), 1)
R["two $10k slots: gap follow + trend follow"][~(g_ | t_)] = np.nan
rows = {}
for k, x in R.items():
    r = {}
    for y in (2023, 2024, 2025, 2026):
        v = x[yr == y]
        r[y] = np.nansum(v) * 100
    o = x[(yr >= 2023) & (yr <= 2025)]
    r["2023-25"] = np.nansum(o) * 100
    r["trades 23-25"] = int(np.sum(~np.isnan(o)))
    r["$/trade 23-25"] = np.nanmean(o) * 100
    r["yrs+"] = sum(r[y] > 0 for y in (2023, 2024, 2025, 2026))
    rows[k] = r
pd.set_option("display.width", 250)
print(f"{T}: $ at $10k a trade, net 15 bps; days gap fires {g_.sum()}, trend fires {t_.sum()}, both {(g_ & t_).sum()}")
print(pd.DataFrame(rows).T.round(0).to_string())
