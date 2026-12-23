"""The book under the settings the engine would really run: fixed ranks, restricted shorts skipped (the next-ranked signal at
that entry time takes the slot), last stop check 15:45, no 78-bar / volume warm-up filter, even slots in whole shares."""
import os, sys
os.environ["LAB_START"] = "2020-01-01"
REPO = "/Users/victorhuang/work/alpha_tech_tracker"
sys.path[:0] = [REPO, REPO + "/alpha_tech_tracker/op_momentum_strategy/analysis_scripts/ten_ticker_intraday_dec_2026"]
sys.argv = [sys.argv[0], "BE"]
import numpy as np, pandas as pd
import alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest as bt
def ro_fetch(tickers, start, end, source="alpaca", feed=None, **kw):
    out = {}
    for t in tickers:
        p = bt._cache_path(t, start, end, bt._cache_source(source, feed), "5min")
        if not p.exists(): assert t in ("SNDK", "CRWV") and end.year == 2024, p.name; continue
        out[t] = bt._load_cache(p, "5min")
    return out
import ticker_switch_lab as lab
lab.fetch_bars = ro_fetch
L = pd.read_pickle("ledger_all.pkl").reset_index(drop=True); L["key"] = L.ticker + ":" + L.rule
order = ["QBTS:agree","RGTI:agree","ASTS:agree","BE:gapfade","ALAB:prevbig-fade","ALAB:weak-close","CRWD:bounce","PLTR:gapdown-buy",
         "SNDK:gap10","CRWV:gap10","APP:qqq-agree-long","MRNA:qqq-catchup"]
if os.path.exists("restr_all.pkl"): L["restricted"] = pd.read_pickle("restr_all.pkl")
else:
    res = pd.Series(False, index=L.index)
    for t, g in L[L.side == -1].groupby("ticker"):
        A = lab.load(t, full_only=False); dl = lab.daily(A); ses = sorted(A); pos = {d: i for i, d in enumerate(ses)}
        for i, x in g.iterrows():
            k = pos[x.day]; pc = dl.close[ses[k-1]]; ppc = dl.close[ses[k-2]]
            res[i] = A[x.day].Low.values[:x.b + 1].min() <= 0.9 * pc or A[ses[k-1]].Low.min() <= 0.9 * ppc
    res.to_pickle("restr_all.pkl"); L["restricted"] = res
# late stops (75 / 76) held to the close
late = L.stopped & L.e.isin([75, 76]); print("late stops among all signals:", int(late.sum()))
adj = {("CRWV", "2026-02-25"): 98.06, ("SNDK", "2026-09-08"): 1737.85}
def book(X, fixed, skip, slots=3):
    base = X[X.warm & (X.day >= "2020-01-01")].groupby("key").pct.mean() if fixed else None
    hist = {k: [] for k in order}; out = []; capped = 0
    for day, g in X.groupby("day", sort=True):
        g = g.set_index("key")
        if {"ALAB:prevbig-fade", "ALAB:weak-close"} <= set(g.index) and np.isclose(g.pct["ALAB:prevbig-fade"], g.pct["ALAB:weak-close"]): g = g.drop("ALAB:weak-close")
        fired = [k for k in order if k in g.index]
        score = {k: base[k] if fixed else (np.mean(hist[k]) if len(hist[k]) >= 5 else 0.0) for k in fired}; take = []
        ok = [k for k in fired if not (skip and g.restricted[k])]
        for b in sorted(set(g.b)): take += sorted([k for k in ok if g.b[k] == b], key=lambda k: -score[k])[:max(0, slots - len(take))]
        capped += len(ok) > slots
        for k in take: out.append({**g.loc[k].to_dict(), "key": k, "day": day})
        for k in fired: hist[k].append(g.pct[k])
    P = pd.DataFrame(out); return P[P.day >= "2020-01-01"], capped
def show(nm, P, capped, cap=None):
    if cap is None: u = P.pct * 100; c = 30000
    else: slot = cap / 3; sh = np.floor(slot / P.entry_raw); u = sh * P.entry_raw * P.pct / 100; c = cap
    d = u.groupby(P.day).sum(); eq = d.cumsum(); m = d.resample("M").sum(); y = P.day.dt.year
    print(f"{nm:58s} {len(P):5d} trades ${u.sum():>8,.0f}  maxDD {(eq-eq.cummax()).min()/c:6.1%}  worst day {d.min()/c:6.1%}  months+ {(m>0).sum()}/{(m!=0).sum()}  "
          f"2020-23 {int((y<=2023).sum())} tr ${u[y<=2023].mean():5.1f}/tr  2026 {int((y==2026).sum())} tr ${u[y==2026].sum():>7,.0f}  capped {capped}")
    return u
W = L[L.warm]
P0, c0 = book(W, False, False); show("lab settings (rolling ranks, all shorts, 78-bar days)", P0, c0)
P1, c1 = book(W, True, False); show("+ fixed ranks", P1, c1)
P2, c2 = book(W, True, True); show("+ restricted shorts skipped, slot refilled", P2, c2)
P3, c3 = book(L, True, True); show("+ no 78-bar / volume warm-up filter", P3, c3)
for cap in (30000, 10000): show(f"= live settings, capital ${cap:,}, whole shares", P3, c3, cap)
P3.to_pickle("live_picks.pkl")
u = P3.pct * 100; y = P3.day.dt.year
print("live settings by year ($10k a trade):", {int(k): (int(v), int((y == k).sum())) for k, v in u.groupby(y).sum().round(0).items()})
print("2020-23 mean", round(u[y <= 2023].mean(), 1), "sd", round(u[y <= 2023].std(), 0), "| fixed rank order:", W[W.day >= "2020-01-01"].groupby("key").pct.mean().sort_values(ascending=False).round(2).to_dict())
print("\nfixed vs rolling ranks by year:")
for nm, Q in (("rolling", P0), ("fixed", P1)): print("  ", nm, {int(k): int(round(v)) for k, v in (Q.pct * 100).groupby(Q.day.dt.year).sum().items()})
