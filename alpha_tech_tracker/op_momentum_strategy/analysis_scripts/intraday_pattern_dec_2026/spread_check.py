"""Real trading cost: quoted spread and the spread trades actually paid (2 x |price - mid|), first 20 seconds after 09:35 and 14:00
(or --times), median of 14 random days, July - December 2026 (or --start / --end; Alpaca SIP).  Needs the ALPACA_* keys.  usage: spread_check.py TICKER ... [--times HH:MM:SS ...]"""
import argparse, os, pandas as pd, numpy as np
from concurrent.futures import ThreadPoolExecutor
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockQuotesRequest, StockTradesRequest
from alpaca.data.enums import DataFeed
ap=argparse.ArgumentParser(); ap.add_argument("tickers",nargs="+"); ap.add_argument("--times",nargs="+",default=["09:35:00","14:00:00"]); ap.add_argument("--start",default="2026-07-06"); ap.add_argument("--end",default="2026-12-18"); a_=ap.parse_args()
cli=StockHistoricalDataClient(os.environ["ALPACA_API_KEY"],os.environ["ALPACA_SECRET_KEY"])
def one(a):
    t,d,tm=a; t0=pd.Timestamp(f"{d.date()} {tm}",tz="America/New_York"); k=dict(symbol_or_symbols=t,start=t0.to_pydatetime(),end=(t0+pd.Timedelta(seconds=20)).to_pydatetime(),feed=DataFeed.SIP,limit=3000)
    try:
        q=cli.get_stock_quotes(StockQuotesRequest(**k)).df.reset_index(); x=cli.get_stock_trades(StockTradesRequest(**k)).df.reset_index()
        q=q[(q.bid_price>0)&(q.ask_price>q.bid_price)]; q["mid"]=(q.bid_price+q.ask_price)/2; q["qs"]=(q.ask_price-q.bid_price)/q.mid*1e4
        m=pd.merge_asof(x.sort_values("timestamp"),q[["timestamp","mid","qs"]].sort_values("timestamp"),on="timestamp").dropna(subset=["mid"])
        m["e"]=2*(m.price-m.mid).abs()/m.mid*1e4
        rnd=m[m["size"]>=20]
        return dict(t=t,d=d.date(),tm=tm,price=q.mid.median(),quoted=q.qs.median(),usd=(q.ask_price-q.bid_price).median(),eff=m.e.median(),eff20=rnd.e.median(),effw=np.average(m.e,weights=m["size"]),trades=len(m),quotes=len(q),dup=(q.bid_exchange!=q.ask_exchange).mean())
    except Exception as e: return dict(t=t,d=d.date(),tm=tm,err=str(e)[:50])
days=pd.bdate_range(a_.start,a_.end); days=days[np.random.default_rng(2).choice(len(days),14,replace=False)]
jobs=[(t,d,tm) for d in days for t in a_.tickers for tm in a_.times]
with ThreadPoolExecutor(4) as ex: o=pd.DataFrame(list(ex.map(one,jobs)))
if "err" in o: print("errors",o.err.notna().sum(),o.err.dropna().unique()[:3])
print(o.groupby(["t","tm"])[["price","usd","quoted","eff","eff20","effw","trades","quotes","dup"]].median().round(2).to_string())
