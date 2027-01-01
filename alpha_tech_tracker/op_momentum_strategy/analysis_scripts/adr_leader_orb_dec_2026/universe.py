"""Point-in-time universe by month (decided at the prior month-end): S&P 500 + Nasdaq-100 members on that day, plus the
500 most liquid non-members (pool_universe.csv) and 300 liquid mid caps (midcap_universe.csv) of that month-end.
out: universe.pkl  (DataFrame month -> ticker, sources)"""
import os, sys
import pandas as pd
HERE = os.environ.get("LEADERS_DIR", "/Users/victorhuang/work/alpha_tech_tracker/logs/stock_pattern_20261212/leaders_dt")
sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpha_tech_tracker.research import index_membership as im
spans = im.load()
P = os.path.dirname(HERE)
pool = pd.read_csv(f"{P}/pool_universe.csv"); mid = pd.read_csv(f"{P}/midcap_universe.csv")
rows = []
for me in sorted(set(pool.month_end)):
    d = pd.Timestamp(me)
    sp5 = im.members_as_of(d.date(), ["SP500"], spans); ndx = im.members_as_of(d.date(), ["NDX100"], spans)
    nxt = (d + pd.offsets.MonthBegin(1)).strftime("%Y-%m")
    for t in sp5: rows.append((nxt, t, "SP500"))
    for t in ndx: rows.append((nxt, t, "NDX"))
    for t in pool[pool.month_end == me].ticker: rows.append((nxt, t, "pool"))
    for t in mid[mid.month_end == me].ticker: rows.append((nxt, t, "mid"))
u = pd.DataFrame(rows, columns=["month", "ticker", "src"])
u.to_pickle(f"{HERE}/universe.pkl")
have = set(x[:-4] for x in os.listdir(f"{P}/bars_v2"))
g = u.groupby("month").ticker.nunique()
cov = u.drop_duplicates(["month", "ticker"]).assign(h=lambda x: x.ticker.isin(have)).groupby("month").h.mean()
print(pd.DataFrame({"n": g, "with_bars": cov.round(3)}).iloc[::12])
