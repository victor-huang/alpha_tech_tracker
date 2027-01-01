"""Real NBBO quoted spreads (Alpaca SIP quotes) at the ORB entry minute and at 15:55 for a random sample of adr20 / or1any
trades in 2025-2026, vs the AR estimate (spr20) used as cost.  out: quote_check.csv"""
import os, sys
from datetime import datetime, timedelta
import numpy as np, pandas as pd
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockQuotesRequest
from alpaca.data.enums import DataFeed
import pytz
NY = pytz.timezone("America/New_York")
cli = StockHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])
x = pd.read_pickle("orb2_x.pkl")
import lib
s = lib.sessions(); mf = lib.month_features(s)
u = pd.read_pickle("universe.pkl").drop_duplicates(["month", "ticker"])
mf = mf.merge(u[["month", "ticker"]].rename(columns={"month": "next_month"}), on=["next_month", "ticker"])
mf = mf[mf.dv20 > 50e6]
p = mf.sort_values("adr_pct", ascending=False).groupby("next_month").head(20)[["next_month", "ticker"]].rename(columns={"next_month": "month"})
d = x.merge(p, on=["month", "ticker"]).dropna(subset=["or1any_eod"])
d = d[d.year >= int(sys.argv[2]) if len(sys.argv) > 2 else d.year >= 2025]
smp = d.sample(int(sys.argv[1]) if len(sys.argv) > 1 else 60, random_state=1)
rows = []
def spread(t, t0, t1):
    q = cli.get_stock_quotes(StockQuotesRequest(symbol_or_symbols=t, start=t0, end=t1, feed=DataFeed.SIP)).df
    if q is None or len(q) == 0:
        return np.nan, 0
    q = q[(q.bid_price > 0) & (q.ask_price > q.bid_price)]
    mid = (q.bid_price + q.ask_price) / 2
    return float(((q.ask_price - q.bid_price) / mid * 1e4).median()), len(q)
for _, r in smp.iterrows():
    day = pd.Timestamp(r.day).date()
    j = int(r.or1any_j)
    te = NY.localize(datetime.combine(day, datetime.min.time()) + timedelta(hours=9, minutes=30 + 5 * j))
    try:
        se, ne = spread(r.ticker, te, te + timedelta(minutes=5))
        tx = NY.localize(datetime.combine(day, datetime.min.time()) + timedelta(hours=15, minutes=55))
        sx, nx = spread(r.ticker, tx, tx + timedelta(minutes=4, seconds=59))
    except Exception as e:
        print("ERR", r.ticker, day, e); continue
    rows.append(dict(ticker=r.ticker, day=day, j=j, spr_entry=se, spr_exit=sx, n_entry=ne, spr20=r.spr20, adr=r.adr_pct, gross=r.or1any_eod))
    print(rows[-1], flush=True)
q = pd.DataFrame(rows); q.to_csv("quote_check.csv", index=False)
q["rt_half"] = (q.spr_entry + q.spr_exit) / 2
print(q[["spr_entry", "spr_exit", "rt_half", "spr20"]].describe().round(1))
