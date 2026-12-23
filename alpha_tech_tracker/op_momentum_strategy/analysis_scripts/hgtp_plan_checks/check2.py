import pandas as pd, numpy as np
from datetime import time
import sys; sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import session_close
T = ["QBTS","RGTI","ASTS","BE","ALAB","CRWD","PLTR","SNDK","CRWV","APP","MRNA"]
L = pd.read_pickle("ledger_all.pkl")
print("(1) signals on sessions the lab drops because the day did not end with 78 bars (unknowable at 09:35)")
p = L[~L.full]
print(p[["day","ticker","rule","side","bars","pct"]].round(2).to_string(index=False)); print("   sum $ at 10k:", round(p.pct.sum()*100))
print("\n(1b) full sessions dropped only by the volume warm-up:"); w = L[L.full & ~L.warm]; print(w[["day","ticker","rule","pct"]].round(2).to_string(index=False))
print("\n(2) data-gap sessions (<90% of bars -> NaN row) after the ticker's first 60 sessions, and how long the context stays blank")
for t in T:
    d = pd.read_pickle(f"{t}.pkl"); dly, bars, C = d["dly"], d["bars"], d["ctx"]
    gaps = [x for x in dly.index[dly.close.isna()] if list(dly.index).index(x) >= 60]
    # blank ADR / MA20 / MA50 sessions caused by gaps, price >= $10 only
    adr_blank = C.adr.isna() | C.ma20.isna(); ma50_blank = C.ma50.isna() | (C.ma50 - C.ma50.shift(10)).isna()
    after = np.arange(len(C)) >= 60
    px = dly.close.ffill().shift(1)
    recent = [f"{g.date()}({bars[g]})" for g in gaps if g >= pd.Timestamp("2024-01-01")]
    print(f"  {t:5s} gap sessions {len(gaps):4d} (since 2024: {len(recent)}) | sessions with blank ADR/MA20 {int((adr_blank & after).sum()):4d}"
          f" (since 2024 {int((adr_blank & after & (C.index >= '2024-01-01')).sum())}) | blank MA50/slope {int((ma50_blank & after).sum()):4d}"
          f" (since 2024 {int((ma50_blank & after & (C.index >= '2024-01-01')).sum())}) {' '.join(recent[:8])}")
