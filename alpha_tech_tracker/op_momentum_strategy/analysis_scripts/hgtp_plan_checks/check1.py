import pandas as pd, numpy as np
W = "/Users/victorhuang/work/alpha_tech_tracker/logs/stock_pattern_20261212/switch10/"
T = ["QBTS","RGTI","ASTS","BE","ALAB","CRWD","PLTR","SNDK","CRWV","APP","MRNA"]
D = {t: pd.read_pickle(f"{t}.pkl") for t in T}
L = pd.concat([D[t]["ledger"] for t in T], ignore_index=True)
def col(t, k, long=False):
    d = pd.read_pickle(f"{W}persistence_{t}{'_long' if long else ''}.pkl")
    return pd.Series(d["X"][:, d["names"].index(k)] / 100, index=pd.to_datetime(d["day"])).dropna()
ref = {("QBTS","agree"): col("QBTS","agree@10:00/s|all"), ("RGTI","agree"): col("RGTI","agree@10:00/s|all"),
       ("ASTS","agree"): col("ASTS","agree@10:00/s|all"), ("BE","gapfade"): col("BE","gapfade@09:35/c|all"),
       ("ALAB","prevbig-fade"): col("ALAB","prevbig-fade@09:35/c|ma-down"), ("ALAB","weak-close"): col("ALAB","prevweak-buy@09:35/c|ma-down",True),
       ("PLTR","gapdown-buy"): col("PLTR","gapfade@09:35/c|all",True), ("MRNA","qqq-catchup"): col("MRNA","qqq-catchup@10:30/c|ma-up",True)}
g, dr = col("CRWD","gapfade@09:35/c|all",True), col("CRWD","drive@09:35/c|all",True)
ref[("CRWD","bounce")] = g[g.index.isin(dr.index)]
for t, k, n in (("SNDK","gap","gap10"),("CRWV","gap","gap10"),("APP","qqqA","qqq-agree-long")):
    ref[(t, n)] = pd.read_pickle(f"{W}extra_{t}.pkl")[k].dropna()
print("rebuild vs study pickles (the 78-bar, volume-warm-up sessions only)")
for (t, r), s in ref.items():
    mine = L[(L.ticker == t) & (L.rule == r) & L.warm].set_index("day").pct
    j = pd.concat([s.rename("ref"), mine.rename("me")], axis=1)
    print(f"  {t:5s}{r:16s} ref {len(s):4d} mine {len(mine):4d}  only-ref {int(j.me.isna().sum())} only-mine {int(j.ref.isna().sum())}  max |diff| {(j.ref-j.me).abs().max():.2e}")
L.to_pickle("ledger_all.pkl")
