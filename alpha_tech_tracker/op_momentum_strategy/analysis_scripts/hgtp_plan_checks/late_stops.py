"""(A) what ignoring stops after the 15:40 bar's close costs; (D) sessions a data gap blocks."""
import numpy as np, pandas as pd
P = pd.read_pickle("picks.pkl"); P["y"] = P.day.dt.year
st = P[P.stopped]
print(f"book trades {len(P)}; with a stop rule {int(P.key.isin(['QBTS:agree','RGTI:agree','ASTS:agree','SNDK:gap10','CRWV:gap10']).sum())}; stopped {len(st)}; exit bar of late stops:",
      st[st.e >= 74].e.value_counts().sort_index().to_dict())
diff = []
for i, x in st[st.e.isin([75, 76])].iterrows():
    d = pd.read_pickle(f"{x.ticker}.pkl"); c = d["dly"].close[x.day]
    m = x.exit_raw / 1.0
    # same price basis: entry_raw/exit_raw are raw; daily close is split-adjusted -> scale by raw multiplier from the entry
    ctx = d["ctx"].loc[x.day]
    import importlib
    diff.append((x.day.date(), x.key, int(x.side), int(x.e), x.entry_raw, x.exit_raw, c))
D = pd.DataFrame(diff, columns=["day", "key", "side", "e", "entry", "stop_exit", "close_adj"])
SPL = {"SNDK": [("2026-11-20", 8)], "CRWD": [("2026-07-02", 4)]}
def mult(k, day):
    m = 1.0
    for s, r in SPL.get(k.split(":")[0], []):
        if pd.Timestamp(day) < pd.Timestamp(s): m *= r
    return m
D["close"] = [c * mult(k, d) for c, k, d in zip(D.close_adj, D.key, D.day)]
D["usd_at_stop"] = D.side * (D.stop_exit / D.entry - 1) * 1e4; D["usd_at_close"] = D.side * (D.close / D.entry - 1) * 1e4
D["change"] = D.usd_at_close - D.usd_at_stop
print(D[["day", "key", "side", "e", "entry", "stop_exit", "close", "change"]].round(2).to_string(index=False))
print(f"holding those {len(D)} to the close instead: ${D.change.sum():+,.0f} in total at $10k a trade, worst ${D.change.min():+,.0f}")
print("\nsessions blocked by a data gap after the first 70 sessions of a ticker's history:")
tot = 0
for t in P.ticker.unique():
    d = pd.read_pickle(f"{t}.pkl"); dl = d["dly"]; cx = d["ctx"]
    live = cx.index[70:]; bad_days = dl.index[dl.close.isna()]
    a = cx.loc[live]; blocked = a[a[["adr", "pc", "ma20"]].isna().any(axis=1)]; stage = a[a.ma50.isna() | a.ma50.shift(10).isna()]
    recent = blocked[blocked.index >= "2024-01-01"]
    tot += len(blocked)
    print(f"  {t}: bad sessions since 2020 {int((bad_days >= '2020-01-01').sum())} (since 2024 {int((bad_days >= '2024-01-01').sum())}), blocked sessions {len(blocked)} (since 2024 {len(recent)}), stage unknown {len(stage)}")
print("  total blocked", tot)
