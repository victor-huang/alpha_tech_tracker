"""Nasdaq-100 members on 2025-12-31 by 2025 return (dividends and splits in); 5 drawn at random from the top 20%, seed fixed before looking: 20251231.
-> logs/stock_pattern_20261212/blind_pick.csv, read by blind_2025.py.  Run from the repo root."""
import os
import random
import pandas as pd
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.data.enums import Adjustment, DataFeed
from alpha_tech_tracker.research.index_membership import members_as_of
m=sorted(members_as_of("2025-12-31",["NDX100"])-{"GOOG"})
c=StockHistoricalDataClient(os.environ["ALPACA_API_KEY"],os.environ["ALPACA_SECRET_KEY"])
d=c.get_stock_bars(StockBarsRequest(symbol_or_symbols=m,timeframe=TimeFrame.Day,start=pd.Timestamp("2024-12-30"),end=pd.Timestamp("2026-01-01"),adjustment=Adjustment.ALL,feed=DataFeed.SIP)).df.close.unstack(0)
d.index=pd.DatetimeIndex(d.index.date); r=(d.loc["2025-12-31"]/d.loc["2024-12-31"]-1).dropna().sort_values(ascending=False)
print(len(m),"members, no full-year price:",sorted(set(m)-set(r.index))); k=round(len(r)*.2); top=r.head(k); print(k,(top*100).round(0).to_dict())
draw=random.Random(20251231).sample(sorted(top.index),5); print("DRAW",draw); pd.DataFrame(dict(ret=top,drawn=[t in draw for t in top.index])).to_csv("logs/stock_pattern_20261212/blind_pick.csv")
