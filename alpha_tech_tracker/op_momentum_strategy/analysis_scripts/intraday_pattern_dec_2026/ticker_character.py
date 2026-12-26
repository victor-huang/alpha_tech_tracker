"""Overnight and intraday gains and daily range by month of 2026 (with QQQ), then how the session moves since SPLIT against earlier in 2026:
half hours, does the move so far carry on, simple 09:35 / 10:00 / 12:00 / 14:00 trades to the close, link with QQQ.
SIP 5-min bars, $10k a trade, 15 bps.  Run from the repo root. usage: ticker_character.py TICKER [--split 2026-09-25] [--end 2026-12-24]"""
import sys
from datetime import date
from pathlib import Path

OP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(OP / "analysis_scripts" / "ten_ticker_intraday_dec_2026"), str(OP / "analysis_scripts"), str(OP.parents[1])]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import hgtp_replay as h  # noqa: E402

opt = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
T, END = sys.argv[1].upper(), date.fromisoformat(opt("--end", "2026-12-24"))
SPLIT = opt("--split", "2026-09-25")


def load(t):
    r=[]
    for d,x in sorted(h._lab(END).load(t,full_only=False).items()):
        c=x.Close.values; r.append((pd.Timestamp(d),x.Open.values[0],x.High.max(),x.Low.min(),c[-1],len(x),c[min(5,len(c)-1)]))
    f=pd.DataFrame(r,columns="d o h l c n c10".split()).set_index("d"); f["pc"]=f.c.shift(); return f
for t in (T, "QQQ"):
    f=load(t); g=f[f.index>="2026-01-01"].copy()
    g["on"]=g.o/g.pc-1; g["intra"]=g.c/g.o-1; g["tot"]=g.c/g.pc-1; g["rng"]=(g.h-g.l)/g.pc*100; g["am"]=g.c10/g.o-1; g["rest"]=g.c/g.c10-1
    print("\n",t,len(g),"sessions",g.index[0].date(),g.index[-1].date(),"prior close",round(g.pc.iloc[0],2),"last",round(g.c.iloc[-1],2),"short sessions",(g.n<78).sum(),"gaps in dates",f.index.to_series().diff().dt.days.loc["2026"].max())
    comp=lambda s:((1+s).prod()-1)*100
    for k in ("on","intra","tot","am","rest"): print(k,"compounded",round(comp(g[k]),1),"sum",round(g[k].sum()*100,1),"up%",round((g[k]>0).mean()*100),"avg|x|",round(g[k].abs().mean()*100,2),"t",round(g[k].mean()/g[k].std()*len(g)**.5,2))
    print("ADR% year",round(g.rng.mean(),2),"median",round(g.rng.median(),2),"last20",round(g.rng.tail(20).mean(),2),"$ last20",round((g.h-g.l).tail(20).mean(),2),"max",round(g.rng.max(),1),g.rng.idxmax().date())
    print("cost buy open sell close 15bps: $10k",round((g.intra.sum()*1e4)-15*len(g)),"overnight",round(g.on.sum()*1e4-15*len(g)))
    m=g.groupby(g.index.strftime("%m")).agg(on=("on",comp),intra=("intra",comp),tot=("tot",comp),adr=("rng","mean"),n=("on","size")); print(m.round(1).to_string())
    print("best/worst intraday",(g.intra.nlargest(3)*100).round(1).to_dict(),(g.intra.nsmallest(3)*100).round(1).to_dict())

lab=h._lab(END); V=lab.load(T,full_only=False); Q=lab.load("QQQ",full_only=False)
days=sorted(V); d=pd.DataFrame([(pd.Timestamp(k),V[k].Open.values[0],V[k].High.max(),V[k].Low.min(),V[k].Close.values[-1],len(V[k])) for k in days],columns="d o h l c n".split()).set_index("d")
d["adr"]=(d.h-d.l).rolling(20).mean().shift(); d["pc"]=d.c.shift(); d["po"]=d.o.shift(); d["ma20"]=d.c.rolling(20).mean().shift(); d["ma50"]=d.c.rolling(50).mean().shift(); d["c5"]=d.c.shift(6)
d=d[(d.index>="2026-01-01")&(d.n==78)]; K=[k for k in days if pd.Timestamp(k) in d.index and len(Q[k])==78]; d=d.loc[[pd.Timestamp(k) for k in K]]
C=np.array([V[k].Close.values for k in K]); H=np.array([V[k].High.values for k in K]); Lw=np.array([V[k].Low.values for k in K]); QC=np.array([Q[k].Close.values for k in K]); QO=np.array([Q[k].Open.values[0] for k in K])
rec=(d.index>=SPLIT); P={"recent":rec,"Jul-split":(d.index>="2026-07-01")&~rec,"Jan-Jun":d.index<"2026-07-01","earlier":~rec}
o=d.o.values; gap=((d.o-d.pc)/d.adr).values; body=((d.pc-d.po)/d.adr).values
path=np.column_stack([o,C[:,5::6]]); step=np.diff(np.log(path),axis=1)*100
n=["open"]+[f"{9+(30+30*k)//60}:{(30+30*k)%60:02d}" for k in range(1,13)]
print(pd.DataFrame({f"{k} {w}":(step[m].sum(0) if w=="sum" else (step[m]>0).mean(0)*100) for k,m in P.items() for w in ("sum","up%")},index=n).round(1).to_string())
def rk(a,b): return pd.Series(a).rank().corr(pd.Series(b).rank())
print("\nrank corr of move so far with rest of day:")
for t,b in (("09:35",0),("10:00",5),("10:30",11),("12:00",29),("14:00",53)): print(t,{k:round(rk((C[m,b]/o[m]-1),(C[m,77]/C[m,b]-1)),2) for k,m in P.items()})
def st(y,m): 
    z=y[m]; return f"{(z*1e4-15).mean():+5.0f}/{len(z):3d} {np.mean(z*1e4>15):.0%} {(z*1e4-15).sum():+7.0f}"
sg=np.sign; f=lambda b,s,x=77:(s*(C[:,x]/C[:,b]-1))
E={"buy 09:35-close":(f(0,1),np.ones(len(d),bool)),"gap up >.25, buy":(f(0,1),gap>.25),"gap down >.25, buy":(f(0,1),gap<-.25),"small gap, buy":(f(0,1),abs(gap)<=.25),
"yest up, buy":(f(0,1),body>.25),"yest down, buy":(f(0,1),body<-.25),"above MA20, buy":(f(0,1),(d.pc>d.ma20).values),"below MA20, buy":(f(0,1),(d.pc<d.ma20).values),"below MA20, short":(f(0,-1),(d.pc<d.ma20).values),
"5d run up, buy":(f(0,1),(d.pc>d.c5).values),"5d run down, buy":(f(0,1),(d.pc<d.c5).values),
"10:00 follow":(f(5,sg(C[:,5]-o)),np.ones(len(d),bool)),"10:00 follow >.5adr":(f(5,sg(C[:,5]-o)),abs(C[:,5]-o)/d.adr.values>.5),"10:00 dip buy":(f(5,1),C[:,5]<o),"10:00 strength buy":(f(5,1),C[:,5]>o),
"10:00 QQQ way":(f(5,sg(QC[:,5]-QO)),np.ones(len(d),bool)),"10:00 against QQQ":(f(5,-sg(QC[:,5]-QO)),np.ones(len(d),bool)),"QQQ down@10, buy":(f(5,1),QC[:,5]<QO),"QQQ up@10, buy":(f(5,1),QC[:,5]>QO),
"12:00 follow":(f(29,sg(C[:,29]-o)),np.ones(len(d),bool)),"14:00 follow":(f(53,sg(C[:,53]-o)),np.ones(len(d),bool))}
print("\n$ a trade / trades, won, total (15 bps)"); print(pd.DataFrame({k:{p:st(y,m&c) for p,m in P.items()} for k,(y,c) in E.items()}).T.to_string())
r=(C[:,77]/o-1); qr=(QC[:,77]/QO-1); print("\ncorr with QQQ open-close",{k:round(np.corrcoef(r[m],qr[m])[0,1],2) for k,m in P.items()},"avg |oc|",{k:round(abs(r[m]).mean()*100,2) for k,m in P.items()},"adr%",{k:round(((d.h-d.l)/d.pc)[m].mean()*100,2) for k,m in P.items()},"up days",{k:round((r[m]>0).mean(),2) for k,m in P.items()},"sum",{k:round(r[m].sum()*100,1) for k,m in P.items()})
tr=abs(r)*100>.6*((d.h-d.l)/d.o*100).values; print("trend-day share (|oc|>.6 range)",{k:round(tr[m].mean(),2) for k,m in P.items()})
