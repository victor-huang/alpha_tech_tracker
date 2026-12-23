"""How many fired / nearly fired signals sit close to a cutoff (feed differences can flip them)."""
import numpy as np, pandas as pd
tot = 0; near = {0.005: 0, 0.01: 0, 0.02: 0}
for t, cut in {"QBTS": .16, "RGTI": .16, "ASTS": .16, "SNDK": .16, "CRWV": .16, "BE": .5, "PLTR": .5, "CRWD": .5}.items():
    d = pd.read_pickle(f"{t}.pkl"); L = d["ledger"]; L = L[L.warm & (L.day >= "2025-01-01")]
    C = d["ctx"]; o = d["dly"].open; g = ((o - C.pc) / C.adr).reindex(L.day).abs() - cut
    tot += len(L); 
    for k in near: near[k] += int((g < k).sum())
    print(f"  {t:5s} fired since 2025 {len(L):4d}, within 0.01 ADR above the gap cutoff {int((g < .01).sum())}, within 0.02 {int((g < .02).sum())}; ADR {(C.adr / C.pc).reindex(L.day).median() * 100:.1f}% -> 0.01 ADR = {(C.adr / C.pc).reindex(L.day).median() * 100:.0f} bps of price")
print("total", tot, near)
