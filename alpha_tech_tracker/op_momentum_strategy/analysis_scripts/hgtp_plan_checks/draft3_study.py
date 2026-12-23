import sys, io, contextlib
import numpy as np, pandas as pd
sys.argv=['top3_book.py']
with contextlib.redirect_stdout(io.StringIO()) as buf:
    import top3_book as b
P=b.P.copy(); P=P[P.day>='2020-01-01'].reset_index(drop=True); P['usd']=P.pct*100
P['ticker']=P.rule.str.split(':').str[0]
print('trades',len(P),'total',round(P.usd.sum()))
sys.argv=['x','QQQ']
import ticker_switch_lab as lab
ses={t:lab.load(t) for t in list(P.ticker.unique())+['QQQ']}
B={0:0,0.5:2,1:5,1.5:11}
rows=[]
for r in P.itertuples():
    x=ses[r.ticker][r.day]; C=x.Close.values; e=C[B[b.slot[r.rule]]]
    cost=max(.15,1/x.Open.values[0]+.05)
    hit=None
    for s in (1,-1):
        g=lambda k:s*(C[k]/e-1)*100-cost
        if abs(g(77)-r.pct)<1e-6: hit=(s,'close',g(76)*100,g(75)*100)
    if hit is None:
        for k in range(B[b.slot[r.rule]]+1,77):
            for s in (1,-1):
                if abs(s*(C[k]/e-1)*100-cost-r.pct)<1e-6: hit=hit or (s,'stop',r.usd,r.usd)
    rows.append(hit or (0,'unmatched',r.usd,r.usd))
P[['side','exit','u1555','u1550']]=rows
print(P.exit.value_counts().to_dict())
def dd(x): 
    q=x.cumsum(); return (q-q.cummax().clip(lower=0)).min()
print('EXIT 16:00 / 15:55 / 15:50:',[ (round(P[c].sum()),round(dd(P.groupby('day')[c].sum()))) for c in ('usd','u1555','u1550')])
print(P.groupby(P.day.dt.year)[['usd','u1555','u1550']].sum().round(0).to_string())
# SSR
f=[]
for t in P.ticker.unique():
    try: d=pd.read_csv(f'facts_{t}.csv',parse_dates=['day']); d['ticker']=t; f.append(d)
    except Exception as ex: print(t,ex)
F=pd.concat(f)[['day','ticker','ssr_carry']]
P=P.merge(F,on=['day','ticker'],how='left')
Qd=lab.daily(lab.load('QQQ',full_only=False))
dl={t:lab.daily(lab.load(t,full_only=False)).close.shift(1) for t in P.ticker.unique()}
P['intr']=[ses[r.ticker][r.day].Low.values[:B[b.slot[r.rule]]+1].min()/dl[r.ticker].get(r.day,np.nan)<=.9 for r in P.itertuples()]
m=(P.side<0)&(P.ssr_carry.fillna(False).astype(bool)|P.intr)
print('SSR shorts',m.sum(),round(P.usd[m].sum()),'book without',round(P.usd[~m].sum()),'dd',round(dd(P[~m].groupby('day').usd.sum())), P[m].groupby(P.day.dt.year).usd.agg(['size','sum']).round(0).to_dict())
# idle
allq=[d for d in sorted(ses['QQQ']) if d>=pd.Timestamp('2020-01-01')]
n=P.groupby('day').size().reindex(allq).fillna(0)
print('sessions',len(allq),'trade-count dist',n.value_counts().sort_index().to_dict(),'by yr zero share',(n==0).groupby(n.index.year).mean().round(2).to_dict())
q=pd.DataFrame({'o':[ses['QQQ'][d].Close.values[12] for d in allq],'c':[ses['QQQ'][d].Close.values[76] for d in allq]},index=allq)
q['intra']=(q.c/q.o-1)*100
cl=Qd.close; ma=cl.rolling(200).mean(); on=((cl>ma)&(cl>cl.shift(10)))
q['on']=on.shift(1).reindex(allq).fillna(False).astype(bool)
q['free']=(3-n).clip(lower=0)*10000
z=n==0
for nm,mk in (('zero-trade days',z),('zero-trade & QQQ trend on',z&q.on),('all days free cash',q.free>0),('all days free & trend on',(q.free>0)&q.on)):
    u=((q.intra-.02)/100*q.free)[mk]; print('QQQ 10:35->15:55',nm,mk.sum(),'days $',round(u.sum()),'dd',round(dd(u)),u.groupby(u.index.year).sum().round(0).to_dict())
op=Qd.open.shift(-1); on_=(op/cl-1)*100
# splits none for QQQ
for nm,mk in (('always',cl.notna()),('trend on',on)):
    s=((on_-.02)*300)[mk&(cl.index>='2020-01-01')].dropna(); print('QQQ overnight $30k',nm,len(s),round(s.sum()),'dd',round(dd(s)),s.groupby(s.index.year).sum().round(0).to_dict())
# crash pause
dip=(P.side>0)&P.rule.isin(['CRWD:bounce','PLTR:gapdown-buy','ALAB:weak-close','ALAB:prevbig-fade','BE:gapfade','MRNA:qqq-catchup'])
print('dip longs',dip.sum(),round(P.usd[dip].sum()),P[dip].groupby(P.day.dt.year).usd.sum().round(0).to_dict())
r=cl.pct_change(); 
sig={'close<prior 20d low':cl<cl.shift(1).rolling(20).min(),'5d<=-5%':cl/cl.shift(5)-1<=-.05,'10d<=-7%':cl/cl.shift(10)-1<=-.07,
'dd from 20d high<=-8%':cl/cl.rolling(20).max()-1<=-.08,'dd from 50d high<=-10%':cl/cl.rolling(50).max()-1<=-.10,'10d vol>=35%':r.rolling(10).std()*252**.5>=.35,'1d<=-3%':r<=-.03,'<MA50':cl<cl.rolling(50).mean()}
base=P.groupby('day').usd.sum()
print('base',round(base.sum()),'dd',round(dd(base)),'worst day',round(base.min()))
for k,s in sig.items():
    on1=s.shift(1).fillna(False).astype(bool); a=P.day.map(on1).fillna(False).astype(bool)
    for w,mm in (('dips',a&dip),('all',a)):
        x=P[~mm].groupby('day').usd.sum()
        print(f"{k:24s} {w:4s} paused {mm.sum():4d} ${P.usd[mm].sum():+7.0f} 20-23 {P.usd[mm&(P.day<'2024')].sum():+6.0f} 24-26 {P.usd[mm&(P.day>='2024')].sum():+6.0f} | book {x.sum():.0f} dd {dd(x):.0f} days on {int(on1[on1.index>='2020'].sum())}")
g=ses['QQQ']; wd=(cl/cl.shift(1)-1)
w=wd[wd.index>='2020'].nsmallest(20).index
print('20 worst QQQ days: book',round(base.reindex(w).sum()),'dips',round(P[dip&P.day.isin(w)].usd.sum()))
P.to_csv('picks.csv',index=False)
