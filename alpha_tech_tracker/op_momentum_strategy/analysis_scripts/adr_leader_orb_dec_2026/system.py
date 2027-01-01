"""ADR-leader ORB system, portfolio view.  Each month-end: top N by ADR% in the pit universe (dv20 > $50M).  Each day,
each name: OCO stop orders at the 5-min opening range high/low; first break = the trade, stop at the other side, out at
15:55.  FILTER=with -> only when the first break agrees with the first bar's colour.  $10k a trade.
Cost model COST: flat:<bps> | quote (half the real quoted spread at entry and exit + 5 bps, fitted by ADR from quote_fit.csv)
usage: system.py N FILTER COST"""
import sys
import numpy as np, pandas as pd
import lib
N = int(sys.argv[1]) if len(sys.argv) > 1 else 10
FILTER = sys.argv[2] if len(sys.argv) > 2 else "all"
COST = sys.argv[3] if len(sys.argv) > 3 else "quote"
V = "or1any_eod"
x = pd.read_pickle("orb2_x.pkl")
s = lib.sessions(); mf = lib.month_features(s)
u = pd.read_pickle("universe.pkl").drop_duplicates(["month", "ticker"])
mf = mf.merge(u[["month", "ticker"]].rename(columns={"month": "next_month"}), on=["next_month", "ticker"])
mf = mf[mf.dv20 > 50e6]
p = mf.sort_values("adr_pct", ascending=False).groupby("next_month").head(N)[["next_month", "ticker"]].rename(columns={"next_month": "month"})
d = x.merge(p, on=["month", "ticker"]).dropna(subset=[V])
if FILTER == "with":
    d = d[np.sign(d.m0) * d.or1any_d > 0]
if COST.startswith("flat"):
    d["c"] = float(COST.split(":")[1])
else:
    q = pd.read_csv("quote_fit.csv").dropna()
    q["half_rt"] = (q.spr_entry + q.spr_exit) / 2
    # fit half_rt = a + b * adr%  (robust: median per ADR bucket, linear interpolation)
    q["a"] = q.adr * 100
    qb = q.groupby(pd.cut(q.a, [0, 2, 3, 4, 6, 8, 12, 100]), observed=True).agg(a=("a", "median"), h=("half_rt", "median"))
    d["c"] = np.interp(d.adr_pct * 100, qb.a.values, qb.h.values) + 5
d["net"] = (d[V] - d.c)  # $ at $10k = bps
daily = d.groupby("day").net.sum()
cap = N * 10_000
days = pd.Series(0.0, index=pd.to_datetime(sorted(s[s.ticker == "QQQ"].day[s.year >= 2017].unique())))
daily = daily.reindex(days.index).fillna(0)
eq = daily.cumsum()
y = daily.groupby(daily.index.year).agg(["sum", "count"])
yr = pd.DataFrame({"net $k": (y["sum"] / 1000).round(1), "ret % on N x $10k": (y["sum"] / cap * 100).round(1),
                   "trades": d.groupby("year").size(), "gross bps": d.groupby("year")[V].mean().round(1),
                   "cost bps": d.groupby("year").c.mean().round(1), "win %": d.groupby("year").net.apply(lambda z: (z > 0).mean() * 100).round(0),
                   "sharpe": (daily.groupby(daily.index.year).apply(lambda z: z.mean() / z.std() * np.sqrt(252))).round(2)})
dd = (eq - eq.cummax()).min()
print(f"N={N} filter={FILTER} cost={COST}: capital ${cap:,}; total net ${daily.sum():,.0f}; max DD ${dd:,.0f}; "
      f"sharpe {daily.mean() / daily.std() * np.sqrt(252):.2f}")
print(yr.to_string())
m = daily.groupby(daily.index.strftime("%Y-%m")).sum()
print(f"months positive: {(m > 0).mean():.0%} ({(m > 0).sum()}/{len(m)}); 2025-26 months positive {(m[m.index >= '2025'] > 0).mean():.0%}")
d.to_pickle(f"system_N{N}_{FILTER}_{COST.replace(':', '')}.pkl")
