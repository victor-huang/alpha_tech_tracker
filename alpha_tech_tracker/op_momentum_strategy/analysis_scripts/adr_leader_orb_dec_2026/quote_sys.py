"""Real quoted spreads for the actual ADR-top-10 system trades: 30 random trades a year 2017-2026, spread at the entry
5-min, at the stop-exit time proxy (12:00) and at 15:55.  out: quote_sys.csv"""
import os
from datetime import datetime, timedelta
import numpy as np, pandas as pd, pytz
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockQuotesRequest
from alpaca.data.enums import DataFeed
NY = pytz.timezone("America/New_York")
cli = StockHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])
d = pd.read_pickle("system_N10_all_flat10.pkl")
smp = d.groupby("year", group_keys=False).apply(lambda g: g.sample(30, random_state=3))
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
    b = NY.localize(datetime.combine(day, datetime.min.time()))
    try:
        se = spread(r.ticker, b + timedelta(hours=9, minutes=30 + 5 * j), b + timedelta(hours=9, minutes=35 + 5 * j))
        sm = spread(r.ticker, b + timedelta(hours=12), b + timedelta(hours=12, minutes=5))
        sx = spread(r.ticker, b + timedelta(hours=15, minutes=55), b + timedelta(hours=15, minutes=59, seconds=59))
    except Exception as e:
        print("ERR", r.ticker, day, e, flush=True); continue
    rows.append(dict(ticker=r.ticker, day=day, year=day.year, j=j, adr=r.adr_pct, spr_entry=se, spr_mid=sm, spr_exit=sx))
    if len(rows) % 30 == 0:
        print(len(rows), flush=True); pd.DataFrame(rows).to_csv("quote_sys.csv", index=False)
q = pd.DataFrame(rows); q.to_csv("quote_sys.csv", index=False)
print(q.groupby("year")[["spr_entry", "spr_mid", "spr_exit"]].median().round(1))
print("DONE")
