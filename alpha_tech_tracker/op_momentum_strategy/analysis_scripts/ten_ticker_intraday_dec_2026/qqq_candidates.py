"""Next-ticker candidates from the current Nasdaq-100: 2026 intraday range (ADR %), sessions since 2020 with an unadjusted
close >= $10, and years with 100+ such sessions. usage: qqq_candidates.py"""
import os
from datetime import datetime
import pandas as pd
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.data.enums import Adjustment, DataFeed
from alpha_tech_tracker.research import index_membership as im

TESTED = {"QBTS", "RGTI", "ASTS", "BE"}
syms = sorted(im.members_as_of("2026-12-18", ["NDX100"], im.load()))
cl = StockHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])


def get(adj):
    out = []
    for i in range(0, len(syms), 50):
        r = StockBarsRequest(symbol_or_symbols=syms[i:i + 50], timeframe=TimeFrame.Day, start=datetime(2020, 1, 1),
                             end=datetime(2026, 12, 19), adjustment=adj, feed=DataFeed.SIP)
        out.append(cl.get_stock_bars(r).df)
    return pd.concat(out).reset_index()


A, R = get(Adjustment.SPLIT), get(Adjustment.RAW)
rows = []
for t in syms:
    a, r = A[A.symbol == t], R[R.symbol == t]
    if len(a) < 50:
        continue
    a26 = a[a.timestamp >= "2026-01-01"]
    adr = ((a26.high - a26.low) / a26.close.shift(1)).mean() * 100
    o2c = ((a26.close - a26.open).abs() / a26.open).mean() * 100
    ok = r[r.close >= 10]
    yrs = ok.groupby(ok.timestamp.dt.year).size()
    rows.append(dict(ticker=t, adr26=adr, absO2C26=o2c, px=r.close.iloc[-1], first=a.timestamp.iloc[0].date(),
                     sess10=len(ok), yrs100=int((yrs >= 100).sum()), dvol26M=(a26.close * a26.volume).mean() / 1e6))
d = pd.DataFrame(rows).sort_values("adr26", ascending=False)
d["tested"] = d.ticker.isin(TESTED)
d.to_csv("qqq_candidates.csv", index=False)
print(d.head(30).round(2).to_string(index=False))
