"""Reference only (hindsight): 2026 top-20 performers in QQQ (NDX), SPY (SP500) and the R1000 proxy (our universe)."""
import sys, pandas as pd, numpy as np
sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpha_tech_tracker.research import index_membership as im
panel = pd.read_pickle("../adj_close_panel.pkl")
u = pd.read_pickle("universe.pkl")
start, end = pd.Timestamp("2025-12-31"), panel.index[-1]
p0 = panel.loc[:start].iloc[-1]; p1 = panel.loc[end]
ret = (p1 / p0 - 1) * 100
spans = im.load()
lists = {"NDX": im.members_as_of(start.date(), ["NDX100"], spans), "SP500": im.members_as_of(start.date(), ["SP500"], spans),
         "R1000~": set(u[u.month == "2026-01"].ticker)}
out = {}
for k, m in lists.items():
    r = ret[ret.index.isin(m)].dropna().sort_values(ascending=False).head(20)
    out[k] = r
    print(k, "top 20 2026 YTD to", end.date()); print(r.round(0).to_string())
allt = sorted(set().union(*[set(v.index) for v in out.values()]))
print(len(allt), "unique:", " ".join(allt))
open("hindsight_2026_tickers.txt", "w").write(" ".join(allt))
