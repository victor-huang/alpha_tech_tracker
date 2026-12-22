"""Nasdaq-100 big caps that performed best in 2026 and have a large ADR: market cap (latest shares x last close),
2026 return, 12-month return, 2026 ADR %, $10+ history. Reads qqq_candidates.csv. usage: qqq_bigcap.py"""
import json
import os
from datetime import datetime
import pandas as pd
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.data.enums import Adjustment, DataFeed

c = pd.read_csv("qqq_candidates.csv")
sh = json.load(open(os.path.expanduser("~/work/alpha_tech_tracker/market_data/top_performers/shares.json")))
cl = StockHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])
syms = c.ticker.tolist(); out = []
for i in range(0, len(syms), 50):
    r = StockBarsRequest(symbol_or_symbols=syms[i:i + 50], timeframe=TimeFrame.Day, start=datetime(2025, 12, 1),
                         end=datetime(2026, 12, 19), adjustment=Adjustment.ALL, feed=DataFeed.SIP)
    out.append(cl.get_stock_bars(r).df)
b = pd.concat(out).reset_index()
rows = []
for t in syms:
    x = b[b.symbol == t].set_index("timestamp").close
    if len(x) < 20:
        continue
    pre = x[x.index < "2026-01-01"]
    r26 = x.iloc[-1] / pre.iloc[-1] - 1 if len(pre) else float("nan")
    s = sh.get(t, {}).get("shares", {})
    shares = s[max(s)] if s else float("nan")
    rows.append(dict(ticker=t, ret26=r26 * 100, mcapB=shares * c.loc[c.ticker == t, "px"].iloc[0] / 1e9))
d = c.merge(pd.DataFrame(rows), on="ticker")
d.to_csv("qqq_bigcap.csv", index=False)
cols = ["ticker", "mcapB", "ret26", "adr26", "absO2C26", "first", "yrs100", "dvol26M"]
print("-- big caps (>= $50B), 2026 return >= +25%, by ADR"); print(d[(d.mcapB >= 50) & (d.ret26 >= 25)].sort_values("adr26", ascending=False)[cols].round(1).to_string(index=False))
print("\n-- all >= $50B by ADR (top 20)"); print(d[d.mcapB >= 50].sort_values("adr26", ascending=False)[cols].head(20).round(1).to_string(index=False))
