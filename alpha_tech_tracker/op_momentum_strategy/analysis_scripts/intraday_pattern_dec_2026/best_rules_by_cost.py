"""Which of ipo_weeks.py's rules made money in 2026 at a given cost, which of them also did over 2020-25, and what luck gives (random day
directions).  $10k a trade.  Prints top_fifth_rules.py's report first and reuses its arrays.  Run from the repo root.
usage: best_rules_by_cost.py TICKER [COST bps, default 5]"""
import sys
from pathlib import Path

if len(sys.argv) < 3: sys.argv.append("5")
exec(compile(open(Path(__file__).with_name("top_fifth_rules.py")).read(), "top_fifth_rules", "exec"))
y26=idx>="2026-01-01"; tot=X[y26].sum(0); n=H[y26].sum(0); old=TT["old"]
print("rules",len(tot),"positive 2026",(tot>0).sum(),(tot>0).mean(),"| >1000",(tot>1000).sum(),"| also positive old",((tot>0)&(old>0)).sum())
mon=idx[y26].month
def row(j):
    m=[X[y26][mon==k,j].sum() for k in range(1,13)]; w=(G[y26][:,j]>0).sum()/n[j]
    return f"{names[j]:62s} {tot[j]:+6.0f}/{n[j]:<3d} {tot[j]/n[j]:+4.0f} win {w:.0%} mo+ {sum(v>0 for v in m)}/12 best mo {max(m):+.0f} H1 {TT['H1'][j]:+.0f} H2 {TT['H2'][j]:+.0f} rec {X[idx>='2026-09-25',j].sum():+.0f} | old {old[j]:+.0f}/{N['old'][j]} yrs {sum(X[idx.year==q,j].sum()>0 for q in range(2020,2026))}/6"
print("\ntop 2026"); [print(row(j)) for j in distinct(np.argsort(-tot),12)]
c=np.nonzero((tot>0)&(old>0))[0]; print("\npositive in 2026 and 2020-25"); [print(row(j)) for j in distinct(c[np.argsort(-tot[c])],10)]
X0y=X0[y26]; b=[]; p=[]
for _ in range(1000):
    v=rng.choice([-1.,1.],y26.sum())@X0y-COST*n; b.append(v.max()); p.append((v>0).mean())
print("luck best 2026: median",np.median(b),"share>=real",(np.array(b)>=tot.max()).mean(),"| positive share median",np.median(p),"5-95",np.percentile(p,[5,95]))
print("\nbuy the gap down, 09:35-14:00, by year")
for k in ("fade the gap, longs 09:35-14:00 | any day","fade the gap, longs 09:35-14:00 | yesterday big body","fade the gap, longs 09:35-14:00 | big gap","fade the gap, longs 09:35-14:00 | below MA8"):
    j=[i for i,x in enumerate(names) if " ".join(x.split())==k][0]; print(row(j),f"| old win {(G[per['old']][:,j]>0).sum()/N['old'][j]:.0%}"); print("   by year",[(int(q),round(X[idx.year==q,j].sum()),int(H[idx.year==q,j].sum())) for q in range(2020,2027)])
A7=per["H1"]|per["H2"]|per["old"]; n7=H[A7].sum(0); X7=X[A7]; T7=X7.sum(0); tt=T7/np.sqrt((X7**2).sum(0))
for k in ("fade the gap, longs 09:35-14:00 | any day","fade the gap 09:35-14:00 | big gap","fade the gap 09:35-14:00 | any day"):
    j=[i for i,x in enumerate(names) if " ".join(x.split())==k][0]; v=X7[:,j]; print(row(j),"| 2020-26",round(T7[j]),"t",round(tt[j],2),"rank by t",int((tt>tt[j]).sum())+1,"| w/o best 5 days",round(np.sort(v)[:-5].sum()),"| 2021-25",round(X[(idx.year>2020)&(idx.year<2026),j].sum()))
print("\nbest 2020-26 by t"); [print(row(j),round(tt[j],2)) for j in distinct(np.argsort(-tt),6)]
Z=X0[A7]; b=[];bt=[]
for _ in range(500):
    P=rng.choice([-1.,1.],len(Z))@Z; s=P-COST*n7; b.append(s.max()); bt.append((s/np.sqrt((X7**2).sum(0))).max())
print("luck 2020-26: best $ median",round(np.median(b)),"real",round(T7.max()),"share",(np.array(b)>=T7.max()).mean(),"| best t median",round(np.median(bt),2),"real",round(tt.max(),2),"share",(np.array(bt)>=tt.max()).mean())
