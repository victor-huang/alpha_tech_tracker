"""Book trades vs real costs: NBBO quoted spread (Alpaca SIP) in the minute after the entry bar and in the last minute
before 16:00, for a sample of each rule's trades; round-trip cost = half spread in + half spread out. Also lists book
trades on NYSE early-close days and the session after one. usage: audit_costs.py [N per rule]"""
import os
import sys
from datetime import datetime, timedelta
import numpy as np
import pandas as pd
import pytz
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockQuotesRequest
from alpaca.data.enums import DataFeed

N = int(sys.argv[1]) if len(sys.argv) > 1 else 15
NY = pytz.timezone("America/New_York")
cli = StockHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])


def pk(t, k, long=False):
    d = pd.read_pickle(f"persistence_{t}{'_long' if long else ''}.pkl")
    return pd.Series(d["X"][:, d["names"].index(k)] / 100, index=pd.to_datetime(d["day"])).dropna()


g, dr = pk("CRWD", "gapfade@09:35/c|all", True), pk("CRWD", "drive@09:35/c|all", True)
rules = {("QBTS", "agree", 30): pk("QBTS", "agree@10:00/s|all"), ("RGTI", "agree", 30): pk("RGTI", "agree@10:00/s|all"),
         ("ASTS", "agree", 30): pk("ASTS", "agree@10:00/s|all"), ("BE", "gapfade", 5): pk("BE", "gapfade@09:35/c|all"),
         ("ALAB", "prevbig", 5): pk("ALAB", "prevbig-fade@09:35/c|ma-down"),
         ("ALAB", "weak", 5): pk("ALAB", "prevweak-buy@09:35/c|ma-down", True), ("CRWD", "bounce", 5): g[g.index.isin(dr.index)]}
early = pd.to_datetime(["2020-11-27", "2020-12-24", "2021-11-26", "2022-11-25", "2023-07-03", "2023-11-24", "2024-07-03",
                        "2024-11-29", "2024-12-24", "2025-07-03", "2025-11-28", "2025-12-24", "2026-11-27"])
after = pd.to_datetime(["2020-11-30", "2020-12-28", "2021-11-29", "2022-11-28", "2023-07-05", "2023-11-27", "2024-07-05",
                        "2024-12-02", "2024-12-26", "2025-07-07", "2025-12-01", "2025-12-26", "2026-11-30"])
print("-- book trades on an early-close day / the session after one")
for (t, r, _), s in rules.items():
    a, b = s[s.index.isin(early)], s[s.index.isin(after)]
    if len(a) or len(b):
        print(f"  {t} {r}: on early close {[(str(x.date()), round(v * 100)) for x, v in a.items()]}  after {[(str(x.date()), round(v * 100)) for x, v in b.items()]}")


def spr(t, t0, t1):
    q = cli.get_stock_quotes(StockQuotesRequest(symbol_or_symbols=t, start=t0, end=t1, feed=DataFeed.SIP)).df
    if q is None or len(q) == 0:
        return np.nan
    q = q[(q.bid_price > 0) & (q.ask_price > q.bid_price)]
    return float(((q.ask_price - q.bid_price) / ((q.ask_price + q.bid_price) / 2) * 1e4).median())


rows = []
for (t, r, mins), s in rules.items():
    smp = s[s.index >= "2024-01-01"]
    smp = smp.sample(min(N, len(smp)), random_state=1)
    for d in smp.index:
        base = NY.localize(datetime.combine(d.date(), datetime.min.time()))
        te = base + timedelta(hours=9, minutes=30 + mins)
        tx = base + timedelta(hours=15, minutes=59)
        try:
            se, sx = spr(t, te, te + timedelta(minutes=1)), spr(t, tx, tx + timedelta(minutes=1))
        except Exception as e:
            print("ERR", t, d.date(), e); continue
        rows.append(dict(ticker=t, rule=r, day=d.date(), entry_bps=se, exit_bps=sx, rt_bps=(se + sx) / 2))
q = pd.DataFrame(rows); q.to_csv("audit_costs.csv", index=False)
print(f"\n-- quoted spreads, sample of up to {N} trades per rule from 2024 on (bps); assumed round-trip cost = 15 bps")
print(q.groupby(["ticker", "rule"]).agg(n=("rt_bps", "size"), entry_med=("entry_bps", "median"), exit_med=("exit_bps", "median"),
                                        rt_med=("rt_bps", "median"), rt_p90=("rt_bps", lambda x: x.quantile(.9)),
                                        rt_max=("rt_bps", "max")).round(1).to_string())
