"""Buy every gap down at 09:35, sell at 14:00, on several tickers, by year 2020-26.  $10k a trade.  Run from the repo root.
usage: gap_down_buy.py [COST bps, default 5]"""
import os
import sys
os.environ.setdefault("LAB_START", "2019-11-01")
from datetime import date
B="alpha_tech_tracker/op_momentum_strategy/analysis_scripts/"
sys.path[:0]=[B+"ten_ticker_intraday_dec_2026",B]
import pandas as pd
import hgtp_replay as h
lab=h._lab(date(2026,12,24)); c=float(sys.argv[1]) if len(sys.argv)>1 else 5
for t in ("MPC","VLO","PSX","XOM","CVX","COP","SLB","QQQ"):
    try: s=lab.load(t,full_only=False)
    except Exception as e: print(t,"no data",str(e)[:60]); continue
    a=sorted(s); rows=[]
    for p,x in zip(a,a[1:]):
        if len(s[x])!=78 or pd.Timestamp(x)<pd.Timestamp("2020-01-01"): continue
        o=s[x].Open.values[0]; C=s[x].Close.values; pc=s[p].Close.values[-1]
        rows.append((pd.Timestamp(x),o/pc-1,C[53]/C[0]-1))
    d=pd.DataFrame(rows,columns=["d","gap","r"]).set_index("d"); r=d.r*1e4-c; g=d.gap<0
    y=r[g].groupby(r[g].index.year).agg(["sum","count"]); o_=r[g&(d.index<"2026")]; n_=r[g&(d.index>="2026")]
    tt=lambda x:x.mean()/x.std()*len(x)**.5
    print(f"{t}: gap down old {o_.sum():+.0f}/{len(o_)} {o_.mean():+.1f} t {tt(o_):+.1f} | 2026 {n_.sum():+.0f}/{len(n_)} {n_.mean():+.1f} t {tt(n_):+.1f} | all t {tt(r[g]):+.1f} | OTHER days avg old {r[~g&(d.index<'2026')].mean():+.1f} 2026 {r[~g&(d.index>='2026')].mean():+.1f}")
    print("   ",{int(k):int(v) for k,v in y["sum"].items()})
