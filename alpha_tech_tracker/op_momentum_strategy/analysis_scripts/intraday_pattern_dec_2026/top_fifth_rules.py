"""Do the best fifth of ipo_weeks.py's rules in January - June 2026 stay in the best fifth, and make money, in Q3, Q4 and 2020-25?
Rules with 15+ trades in each half of 2026; luck = each day's direction made random.  $10k a trade, COST bps (default 15).  Reuses the bars and rules of
ipo_weeks.py up to its search.  Run from the repo root. usage: top_fifth_rules.py TICKER [COST]"""
import contextlib
import io
import sys
from pathlib import Path

T = sys.argv[1]; COST = float(sys.argv[2]) if len(sys.argv) > 2 else 15.0
src=open(Path(__file__).with_name("ipo_weeks.py")).read()
a_='g, q = ses(T), ses("QQQ"); days = sorted(g)'
assert src.count(a_)==1
src=src.replace(a_,'g, q = ses(T), ses("QQQ"); bad = sorted(d for d in g if len(g[d]) < 30 or len(q.get(d, [])) < 30); g = {d: x for d, x in g.items() if d not in bad}; days = sorted(g)')
cut=src.index("names = list(R); G ="); sys.argv=["ipo_weeks.py",T,"2019-11-20","2026-07-01"]
ns={}
with contextlib.redirect_stdout(io.StringIO()): exec(compile(src[:cut],"ipo","exec"),ns)
import numpy as np, pandas as pd
print("dropped",[str(x) for x in ns["bad"]])
R=ns["R"]; idx=pd.to_datetime([ns["days"][i] for i in ns["trade"]]); names=np.array(list(R)); G=np.array([R[k] for k in names]).T-COST
per={"H1":(idx>="2026-01-01")&(idx<"2026-07-01"),"H2":idx>="2026-07-01","Q3":(idx>="2026-07-01")&(idx<"2026-10-01"),"Q4":idx>="2026-10-01","old":(idx>="2020-01-01")&(idx<"2026-01-01")}
N={k:(~np.isnan(G[m])).sum(0) for k,m in per.items()}; ok=(N["H1"]>=15)&(N["H2"]>=15)&(N["Q3"]>=5)&(N["Q4"]>=5)
G=G[:,ok]; names=names[ok]; N={k:v[ok] for k,v in N.items()}; X=np.nan_to_num(G); H=~np.isnan(G)
A={k:X[m].sum(0)/np.maximum(N[k],1) for k,m in per.items()}; TT={k:X[m].sum(0) for k,m in per.items()}
print(len(idx),{k:int(m.sum()) for k,m in per.items()},"rules",len(names))
def t(k): 
    m=per[k]; sd=np.sqrt(np.maximum((X[m]**2).sum(0)/N[k]-A[k]**2,1)); return A[k]/sd*np.sqrt(N[k])
def top(v,q=.8): return v>=np.quantile(v,q)
for nm,sc in (("$ a trade",A),("total $",TT)):
    a=top(sc["H1"]); print(f"\nranked by {nm}: cutoff H1 {np.quantile(sc['H1'],.8):+.0f}; top-20% rules {a.sum()}, avg H1 {A['H1'][a].mean():+.0f}/trade")
    for k in ("H2","Q3","Q4","old"):
        print(f"  {k}: still top 20% {top(sc[k])[a].mean():.0%} | made money {(TT[k][a]>0).mean():.0%} (all rules {(TT[k]>0).mean():.0%}) | avg $/trade {TT[k][a].sum()/N[k][a].sum():+.1f} (all {TT[k].sum()/N[k].sum():+.1f}) | avg total {TT[k][a].mean():+.0f}")
    qs=pd.qcut(pd.Series(sc["H1"]).rank(method="first"),5,labels=False).values
    print("  H1 quintile (worst->best): H2 $/trade",[round(TT["H2"][qs==i].sum()/N["H2"][qs==i].sum(),1) for i in range(5)],"positive H2",[f"{(TT['H2'][qs==i]>0).mean():.0%}" for i in range(5)],"in H2 top20",[f"{top(sc['H2'])[qs==i].mean():.0%}" for i in range(5)])
    print("  rank corr H1-H2",round(pd.Series(sc["H1"]).rank().corr(pd.Series(sc["H2"]).rank()),2))
a=top(A["H1"]); s=a&top(A["H2"]); s3=a&top(A["Q3"])&top(A["Q4"]); p3=s3
print("\nsurvivors H2",s.sum(),"top20 in H1,Q3,Q4",s3.sum(), "of these positive 2020-25",round((TT["old"][s3]>0).mean(),2), "H2-survivors positive 2020-25",round((TT["old"][s]>0).mean(),2),"all rules",round((TT["old"]>0).mean(),2))
# luck: random day signs on gross
rng=np.random.default_rng(3); X0=np.where(H,X+COST,0); y=per["H1"]|per["H2"]; res=[]
cols=np.arange(len(names))
for _ in range(400):
    z=rng.choice([-1.,1.],len(idx))
    av={k:(z[per[k]]@X0[per[k]])/N[k]-COST for k in ("H1","H2","Q3","Q4")}; u=top(av["H1"]); res.append((top(av["H2"])[u].mean(),(av["H2"][u]>0).mean(),(u&top(av["Q3"])&top(av["Q4"])).sum()))
res=np.array(res); print("luck: median / 5-95%: stay top20",np.round(np.percentile(res[:,0],[5,50,95]),2),"positive",np.round(np.percentile(res[:,1],[5,50,95]),2),"count all three",np.percentile(res[:,2],[5,50,95]), "luck>=real count",(res[:,2]>=s3.sum()).mean())
def show(j): return f"{names[j]:66s} H1 {A['H1'][j]:+4.0f}/{N['H1'][j]:<3d} Q3 {A['Q3'][j]:+4.0f}/{N['Q3'][j]:<3d} Q4 {A['Q4'][j]:+4.0f}/{N['Q4'][j]:<3d} 2026 {TT['H1'][j]+TT['H2'][j]:+6.0f} | 2020-25 {A['old'][j]:+4.0f}/{N['old'][j]:<4d} {TT['old'][j]:+7.0f} yrs+ {sum(X[idx.year==q,j].sum()>0 for q in range(2020,2026))}/6"
def distinct(order,k):
    out=[]
    for j in order:
        if all(np.corrcoef(X[y][:,j],X[y][:,i])[0,1]<.8 for i in out): out.append(j)
        if len(out)==k: break
    return out
print("\nstayed top 20% in H1, Q3 and Q4 (different ones, by 2026 total)"); c=np.nonzero(s3)[0]; D=distinct(c[np.argsort(-(TT["H1"]+TT["H2"])[c])],20); [print(show(j)) for j in D]
print("\nbest 12 of H1 by $ a trade"); [print(show(j)) for j in distinct(np.argsort(-t("H1")),12)]
print("\nof all-three survivors, positive in 4+ of 6 earlier years:"); [print(show(j)) for j in distinct([j for j in c[np.argsort(-TT["old"][c])] if TT["old"][j]>0],10)]
