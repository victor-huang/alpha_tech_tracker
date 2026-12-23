"""Restricted shorts in the book, and how many a 0.7-delta put can stand in for at each slot size."""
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
P = pd.read_pickle("picks.pkl"); S = P[P.side == -1].copy(); keep = []
for t, g in S.groupby("ticker"):
    A = lab.load(t, full_only=False); dl = lab.daily(A); ses = sorted(A); pos = {d: i for i, d in enumerate(ses)}
    for i, x in g.iterrows():
        k = pos[x.day]; pc = dl.close[ses[k-1]]; ppc = dl.close[ses[k-2]]
        today = A[x.day].Low.values[:x.b + 1].min() <= 0.9 * pc; carried = A[ses[k-1]].Low.min() <= 0.9 * ppc
        keep.append((i, today, carried))
K = pd.DataFrame(keep, columns=["i", "today", "carried"]).set_index("i"); S = S.join(K); R = S[S.today | S.carried]
print(f"shorts {len(S)}, restricted {len(R)}: ${R.pct.sum()*100:+,.0f}; today {int(R.today.sum())}, carried only {int((~R.today & R.carried).sum())}; by ticker {R.ticker.value_counts().to_dict()}; by year {R.day.dt.year.value_counts().sort_index().to_dict()}")
for slot in (10000, 10000/3):
    one = R.entry_raw * 100 * 0.7; n = np.maximum(1, np.rint(slot / one)); ok = one <= 1.5 * slot
    exp = np.where(ok, n * one, 0)
    print(f"slot ${slot:,.0f}: a put fits {int(ok.sum())} of {len(R)} (stock price up to ${1.5*slot/70:,.0f}); their P&L as shorts ${(R.pct[ok]/100*slot).sum():+,.0f}, mean ${(R.pct[ok]/100*slot).mean():+,.0f} a trade; stock exposure vs slot: median {np.median(exp[ok])/slot:.2f}x, max {exp.max()/slot:.2f}x")
R.to_pickle("restricted.pkl")
print("since Feb 2024:", int((R.day >= "2024-02-01").sum()))
