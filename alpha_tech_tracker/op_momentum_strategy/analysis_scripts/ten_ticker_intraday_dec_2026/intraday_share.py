"""2025 gain of the Nasdaq-100 members of 2025-12-31 split into overnight and open -> close (log, dividends and splits in)
-> logs/stock_pattern_20261212/intraday_share_2025.csv, read by blind_2025.py --intraday.  Run from the repo root."""
import os
import numpy as np, pandas as pd
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.data.enums import Adjustment, DataFeed
from alpha_tech_tracker.research.index_membership import members_as_of
m=sorted(members_as_of("2025-12-31",["NDX100"])-{"GOOG"})
c=StockHistoricalDataClient(os.environ["ALPACA_API_KEY"],os.environ["ALPACA_SECRET_KEY"])
f=c.get_stock_bars(StockBarsRequest(symbol_or_symbols=m,timeframe=TimeFrame.Day,start=pd.Timestamp("2024-12-30"),end=pd.Timestamp("2026-01-01"),adjustment=Adjustment.ALL,feed=DataFeed.SIP)).df
o,cl,h,l=(f[k].unstack(0) for k in ("open","close","high","low"))
for x in (o,cl,h,l): x.index=pd.DatetimeIndex(x.index.date)
y=cl.index.year==2025
R=pd.DataFrame(dict(total=np.log(cl.loc["2025-12-31"]/cl.loc["2024-12-31"]),intra=np.log(cl/o)[y].sum(),adr=((h/l-1)[y].mean()*100)))
R["ret"]=(np.exp(R.total)-1)*100; R["intra_ret"]=(np.exp(R.intra)-1)*100; R["share"]=R.intra/R.total; R=R.sort_values("ret",ascending=False); R["rank"]=range(1,len(R)+1)
print(R.head(20).round(2).to_string()); q=R[(R.ret>0)&(R.share>=.6)]; print("\npass anywhere in the index, gain > 0:",len(q)); print(q.round(2).to_string()); R.to_csv("logs/stock_pattern_20261212/intraday_share_2025.csv")
