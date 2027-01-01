"""Stratified quote sample over all ORB trades (or1any) 2018-2026, by ADR bucket: real quoted spread at the entry 5-min
and at 15:55.  out: quote_fit.csv"""
import os
from datetime import datetime, timedelta
import numpy as np, pandas as pd, pytz
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockQuotesRequest
from alpaca.data.enums import DataFeed
NY = pytz.timezone("America/New_York")
cli = StockHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])
x = pd.read_pickle("orb2_x.pkl").dropna(subset=["or1any_eod"])
x = x[x.year >= 2018]
x["b"] = pd.cut(x.adr_pct * 100, [0, 2, 3, 4, 6, 8, 100])
smp = x.groupby("b", group_keys=False).apply(lambda g: g.sample(40, random_state=2))
def spread(t, t0, t1):
    q = cli.get_stock_quotes(StockQuotesRequest(symbol_or_symbols=t, start=t0, end=t1, feed=DataFeed.SIP)).df
    if q is None or len(q) == 0:
        return np.nan
    q = q[(q.bid_price > 0) & (q.ask_price > q.bid_price)]
    mid = (q.bid_price + q.ask_price) / 2
    return float(((q.ask_price - q.bid_price) / mid * 1e4).median())
rows = []
for _, r in smp.iterrows():
    day = pd.Timestamp(r.day).date(); j = int(r.or1any_j)
    base = NY.localize(datetime.combine(day, datetime.min.time()))
    try:
        se = spread(r.ticker, base + timedelta(hours=9, minutes=30 + 5 * j), base + timedelta(hours=9, minutes=35 + 5 * j))
        sx = spread(r.ticker, base + timedelta(hours=15, minutes=55), base + timedelta(hours=15, minutes=59, seconds=59))
    except Exception as e:
        print("ERR", r.ticker, day, e, flush=True); continue
    rows.append(dict(ticker=r.ticker, day=day, year=day.year, j=j, adr=r.adr_pct, dv20=r.dv20, spr20=r.spr20, spr_entry=se, spr_exit=sx))
    if len(rows) % 20 == 0:
        print(len(rows), flush=True); pd.DataFrame(rows).to_csv("quote_fit.csv", index=False)
q = pd.DataFrame(rows); q.to_csv("quote_fit.csv", index=False)
q["b"] = pd.cut(q.adr * 100, [0, 2, 3, 4, 6, 8, 100])
print(q.groupby("b")[["spr_entry", "spr_exit", "spr20"]].median().round(1))
