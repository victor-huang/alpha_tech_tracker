"""Rules of rule_pool.py that made money in a recent stretch AND in most half-years before it: 60+ trades, up in 70%+ of the half-years, 20+ $ a trade, 8+ trades and a gain in the stretch.
The best different ones by period (days after END are not used to choose), the coin-flip check, whether picking this way worked at eight past dates, then the best one in detail: years, entry and exit
neighbours, without its best days, the days it shares with the ticker's book rules, and the same rule on the other book tickers.  $ a trade at $10k, the study's cost.  Run from the repo root.
LAST = the last session to load; a later one only adds days "after".  usage: steady_rule.py [TICKER] [START] [END] [LAST] [--bps N]   (N = this ticker's cost, the others keep the study's)"""
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rule_pool  # noqa: E402

OTHERS, T, HALF = "BE QBTS RGTI ASTS ALAB DELL PLTR SNDK CRWV APP MRNA CRWD".split(), pd.Timestamp, pd.DateOffset(months=6)
FLIPS, FEWEST = 60, 60
BPS = float(sys.argv.pop(sys.argv.index("--bps") + 1)) if "--bps" in sys.argv else None; sys.argv = [a for a in sys.argv if a != "--bps"]  # round-trip cost instead of the study's


def search(ticker, last, bps=None):
    from rule_hindsight import Search
    rule_pool.END = last; return Search(ticker, bps)


def trades(S, key):
    if key not in S.at: return pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    i = S.at[key]; m = S.on[:, i] > 0; return pd.Series(S.x[m, i] * 100, S.days[m])


def show(x): return f"{x.mean():+.0f} ({len(x)}, {(x > 0).mean():.0%})" if len(x) else "-"


def periods(x, a, b):
    d = x.index; y = T(f"{a.year}-01-01"); p = y - pd.DateOffset(years=1); return {f"before {p.year}": show(x[d < p]), str(p.year): show(x[(d >= p) & (d < y)]), f"{a.year} before": show(x[(d >= y) & (d < a)]), "stretch": show(x[(d >= a) & (d <= b)]), "after": show(x[d > b])}


def steady(S, end, since, X=None):
    """(steady rules, share of half-years up, trades, t) with the days to `end`."""
    X = S.x if X is None else X; m = np.asarray(S.days <= end); h = np.asarray(S.days.year * 2 + (S.days.month > 6)); H = sorted(set(h[m])); s = np.array([X[m & (h == k)].sum(0) for k in H]); n = np.array([S.on[m & (h == k)].sum(0) for k in H])
    act, N = n >= 3, n.sum(0); share = ((s > 0) & act).sum(0) / np.maximum(act.sum(0), 1); mean = s.sum(0) / np.maximum(N, 1); t = mean / np.sqrt(np.maximum((X[m] ** 2).sum(0) / np.maximum(N, 1) - mean ** 2, 1e-9)) * np.sqrt(N); r = m & np.asarray(S.days >= since)
    return (share >= .7) & (act.sum(0) >= 6) & (N >= FEWEST) & (mean > .2) & (S.on[r].sum(0) >= 8) & (X[r].sum(0) > 0), share, N, t


def best(S, r, size): return S.shortlist(r[2], np.ones(len(r[2])), np.where(r[0], r[3], -9), FEWEST, r[0], size)


def elsewhere(key, last, ticker): x = trades(search(ticker, last), key); return ticker, dict(all=show(x), total=round(x.sum()), sum=x.sum(), n=len(x))


def main():
    name, a, b, last = (sys.argv[1:] + ["BE", "2026-04-26", "2026-10-31", "2026-12-30"][len(sys.argv) - 1:])[:4]; last = date.fromisoformat(last); sys.argv = sys.argv[:1]; a, b = T(a), T(b); pd.set_option("display.width", 230, "display.max_columns", 40); S = search(name, last, BPS); R = steady(S, b, a); top = best(S, R, 12); label = lambda i: "/".join(map(str, S.keys[i]))
    print(f"=== {R[0].sum()} steady rules of {len(S.keys)}; the best different ones"); print(pd.DataFrame([dict(rule=label(i), t=round(R[3][i], 1), halves=f"{R[1][i]:.0%}", **periods(trades(S, S.keys[i]), a, b)) for i in top]).to_string(index=False))
    rng = np.random.default_rng(5); cost = BPS / 100 if BPS else .07 if name == "DELL" else .15; gross = S.x + cost * S.on; L = [steady(S, b, a, rng.choice([-1, 1], len(S.days)).astype(np.float32)[:, None] * gross - cost * S.on) for _ in range(FLIPS)]; c = np.array([l[0].sum() for l in L]); t = np.array([l[3][l[0]].max() if l[0].any() else 0 for l in L])
    print(f"\ncoin flips: {np.median(c):.0f} steady rules, as many as here in {(c >= R[0].sum()).mean():.0%}; best t {np.median(t):.1f}, as good as here in {(t >= R[3][R[0]].max()).mean():.0%}")
    print("\n=== picked the same way at past dates, the six months after"); W = []
    for e in map(T, ("2022-12-31", "2023-06-30", "2023-12-31", "2024-06-30", "2024-12-31", "2025-06-30", "2025-12-31", "2026-06-30")): r = steady(S, e, e - HALF); m = np.asarray((S.days > e) & (S.days <= e + HALF)); n, x = S.on[m].sum(0), S.x[m].sum(0) * 100; k = best(S, r, 3); W.append(dict(date=e.date(), steady=r[0].sum(), steady_next=x[r[0]].sum() / max(n[r[0]].sum(), 1), all_next=x.sum() / n.sum(), top3_next=x[k].sum() / max(n[k].sum(), 1)))
    W = pd.DataFrame(W); print(W.round(0).to_string(index=False)); print("average", W.iloc[:, 2:].mean().round(0).to_dict())
    key = S.keys[top[0]]; x = trades(S, key); old = x[x.index < a]; err = lambda v: v.std(ddof=1) / len(v) ** .5; print(f"\n=== {label(top[0])}: {show(x)} error {err(x):.0f}, total {x.sum():+,.0f}, without the best 3 {x.sort_values()[:-3].sum():+,.0f}, average win {x[x > 0].mean():+.0f}, loss {x[x <= 0].mean():+.0f}, worst {x.min():+.0f}, last trades { {str(k.date()): round(v) for k, v in x[-5:].items()} }, deepest fall {(x.cumsum().cummax().clip(lower=0) - x.cumsum()).max():,.0f}; before the stretch {show(old)} error {err(old):.0f}")
    print(x.groupby(x.index.year).agg(["size", "mean", "sum"]).round(0).T.to_string()); print(pd.DataFrame({f"{e} {q}": dict(all=show(trades(S, key[:2] + (e, q) + key[4:])), **periods(trades(S, key[:2] + (e, q) + key[4:]), a, b)) for e in rule_pool.ENTRY for q in rule_pool.EXITS}).T.to_string())
    for n, k in rule_pool.BOOK.items():
        if k[0] == name: y = trades(S, k[1:]); print(f"days shared with {n}: this rule {show(x[x.index.isin(y.index)])}, that one {show(y[y.index.isin(x.index)])}")
    with ProcessPoolExecutor(5) as p: E = pd.DataFrame(dict(p.map(partial(elsewhere, key, last), [o for o in OTHERS if o != name]))).T
    print("\n=== the same rule on the other tickers"); print(E[["all", "total"]].to_string()); print(f"together {E['sum'].sum() / E.n.sum():+.0f} a trade, {E.n.sum()} trades")


if __name__ == "__main__":
    main()
