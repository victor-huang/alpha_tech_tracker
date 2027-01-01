"""Does switching the intraday rule when the stock crosses its daily MA20 / MA50 work?  Side = yesterday's close against the average.
14 rules and "no trade" on each side: picked on one period and traded on the next, re-picked yearly and monthly, against never
switching and against the same labels shifted to random dates; fixed ideas; the 10 sessions after a break.  $10k a trade, 15 bps.
Run from the repo root. usage: ma_switch.py TICKER [--split 2026-09-25] [--end 2026-12-24]"""
import os
import sys
from datetime import date
from pathlib import Path

OP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(OP / "analysis_scripts" / "ten_ticker_intraday_dec_2026"), str(OP / "analysis_scripts"), str(OP.parents[1])]
os.environ.setdefault("LAB_START", "2019-06-01")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import hgtp_replay as h  # noqa: E402

opt = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
T, END = sys.argv[1].upper(), date.fromisoformat(opt("--end", "2026-12-24"))
SPLIT = opt("--split", "2026-09-25")
COST = 15
lab=h._lab(END); V,Q=lab.load(T,full_only=False),lab.load("QQQ",full_only=False)
d=pd.DataFrame([(pd.Timestamp(k),v.Open.values[0],v.High.max(),v.Low.min(),v.Close.values[-1],len(v)) for k,v in sorted(V.items())],columns="d o h l c n".split()).set_index("d")
qd=pd.Series({pd.Timestamp(k):v.Close.values[-1] for k,v in sorted(Q.items())})
d["pc"]=d.c.shift(); d["po"]=d.o.shift()
for n in (20,50): d[f"ma{n}"]=d.c.rolling(n).mean().shift(); d[f"q{n}"]=(qd.shift()>qd.rolling(n).mean().shift()).reindex(d.index)
d=d.dropna(); k=[x for x in d.index if d.n[x]==78 and x in Q and len(Q[x])==78] if d.index[0] in Q else [x for x in d.index if d.n[x]==78 and x.date() in Q and len(Q[x.date()])==78]
key=(lambda x:x) if d.index[0] in Q else (lambda x:x.date())
d=d.loc[k]; C=np.array([V[key(x)].Close.values for x in k]); QC=np.array([Q[key(x)].Close.values for x in k]); QO=np.array([Q[key(x)].Open.values[0] for x in k]); o=d.o.values
sg=np.sign; r0=C[:,77]/C[:,0]-1; r5=C[:,77]/C[:,5]-1; ones=np.ones(len(d))
base={"buy":(r0,ones),"short":(r0,-ones),"QQQ's way":(r0,sg(QC[:,0]-QO)),"against QQQ":(r0,-sg(QC[:,0]-QO)),"first bar":(r0,sg(C[:,0]-o)),"fade first bar":(r0,-sg(C[:,0]-o)),
 "gap's way":(r0,sg(o-d.pc.values)),"fade gap":(r0,-sg(o-d.pc.values)),"yesterday's way":(r0,sg((d.pc-d.po).values)),"against yesterday":(r0,-sg((d.pc-d.po).values)),
 "10:00 follow":(r5,sg(C[:,5]-o)),"10:00 fade":(r5,-sg(C[:,5]-o)),"10:00 QQQ":(r5,sg(QC[:,5]-QO)),"10:00 vs QQQ":(r5,-sg(QC[:,5]-QO))}
P={a:np.where(s==0,0,s*r*1e4-COST) for a,(r,s) in base.items()}; P["no trade"]=np.zeros(len(d)); N=list(P); M=np.array([P[a] for a in N])
yr=d.index.year.values; rec=d.index>=SPLIT; e26=(yr==2026)&~rec; old=(yr>=2020)&(yr<2026); y26=yr==2026
sig={"MA20":(d.pc>d.ma20).values,"MA50":(d.pc>d.ma50).values,"MA20>MA50":(d.ma20>d.ma50).values}
f=lambda x:f"{x.sum():+7.0f}/{len(x)}"
print("days",len(d),d.index[0].date(),{"2020-25":old.sum(),"e26":e26.sum(),"rec":rec.sum()})
print("\nMA position 2026 by month: % days above; crosses")
for s,a in sig.items(): print(s,pd.Series(a[y26]).groupby(d.index[y26].month).mean().mul(100).round(0).astype(int).to_dict(),"crosses 2026",int((np.diff(a[y26].astype(int))!=0).sum()),"a year 2020-25",round((np.diff(a[old].astype(int))!=0).sum()/6,1))
print("crosses since Sep:",{s:[f"{d.index[i+1]:%m-%d}{'up' if a[i+1] else 'dn'}" for i in np.nonzero(np.diff(a.astype(int)))[0] if d.index[i+1]>=pd.Timestamp('2026-08-25')] for s,a in sig.items()})
for s in ("MA20","MA50"):
    a=sig[s]; print(f"\n{s}: P&L/days above | below"); print(pd.DataFrame({n:{f"{pn} {w}":f(P[n][m&(a if w=='above' else ~a)]) for pn,m in (("2020-25",old),("Jan-Sep",e26),("recent",rec)) for w in ("above","below")} for n in N[:-1]}).T.to_string())
def best(a,m): 
    u,v=M[:,m&a].sum(1),M[:,m&~a].sum(1); return int(u.argmax()),int(v.argmax())
def run(a,ij,m): return np.where(a,M[ij[0]],M[ij[1]])[m]
print("\npick the best rule for each side on one period, trade it on the other (single = best one rule, never switched)")
rng=np.random.default_rng(0)
for s,a in sig.items():
    for ln,fit,test in (("Jan-Sep -> recent",e26,rec),("recent -> Jan-Sep",rec,e26),("2020-25 -> 2026",old,y26),("2026 -> 2020-25",y26,old)):
        ij=best(a,fit); one=int(M[:,fit].sum(1).argmax())
        pl=[]
        for _ in range(400):
            b=np.roll(a,rng.integers(30,len(a)-30)); pl.append(run(b,best(b,fit),test).sum())
        t=run(a,ij,test).sum(); print(f"{s:10s} {ln:18s} above: {N[ij[0]]:17s} below: {N[ij[1]]:17s} fit {run(a,ij,fit).sum():+7.0f} test {t:+7.0f} | single {N[one]:15s} {M[one,test].sum():+7.0f} | shifted labels as good {np.mean(np.array(pl)>=t):.0%}")
    tot=[];by={}
    for y in range(2021,2027):
        ij=best(a,(yr<y)&(yr>=2020)); by[y]=round(run(a,ij,yr==y).sum())
    ij1={y:round(M[int(M[:,(yr<y)&(yr>=2020)].sum(1).argmax()),yr==y].sum()) for y in range(2021,2027)}
    print(f"   yearly walk-forward {by} = {sum(by.values()):+d}; never switched {ij1} = {sum(ij1.values()):+d}")
    mo=d.index.to_period("M"); ms=sorted(set(mo[yr>=2021])); w={}
    for L in (3,6):
        z=[]
        for m in ms:
            fit=(mo<m)&(mo>=m-L); z.append(run(a,best(a,fit),mo==m).sum())
        zz=pd.Series(z,index=ms); w[L]=(round(zz.sum()),zz.groupby(zz.index.year).sum().round().astype(int).to_dict())
    print("   monthly re-pick, last 3 / 6 months:",w)
print("\nfixed ideas"); ideas={"buy above, cash below":("buy","no trade"),"buy above, short below":("buy","short"),"short above, buy below":("short","buy"),"against QQQ above, QQQ's way below":("against QQQ","QQQ's way"),"QQQ's way above, against below":("QQQ's way","against QQQ"),"follow 10:00 above, fade below":("10:00 follow","10:00 fade"),"cash above, buy below":("no trade","buy")}
for s in ("MA20","MA50"):
    for n,(x,y) in ideas.items():
        z=np.where(sig[s],P[x],P[y]); print(f"{s} {n:36s} 2020-25 {z[old].sum():+7.0f}  Jan-Sep {z[e26].sum():+7.0f}  recent {z[rec].sum():+7.0f}  yrs+ {sum(z[yr==q].sum()>0 for q in range(2020,2027))}/7")
print("\nafter a fresh break (first 10 sessions): buy / QQQ's way")
for s in ("MA20","MA50"):
    a=sig[s]; c=np.r_[False,np.diff(a.astype(int))!=0]; age=np.zeros(len(a),int); g=99
    for i in range(len(a)): g=0 if c[i] else g+1; age[i]=g
    for w,m1 in (("up",a),("down",~a)): print(s,w,{n:{pn:f(P[n][m&m1&(age<10)]) for pn,m in (("2020-25",old),("Jan-Sep",e26),("recent",rec))} for n in ("buy","QQQ's way","against QQQ")})
