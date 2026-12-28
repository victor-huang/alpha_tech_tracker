"""Do rules chosen on 2020-24 work in 2025 and 2026?  Tickers: the 20 best Nasdaq-100 members of 2024 (monthly_best.py's list), and the five drawn there.  Per ticker, from
rule_pool.py's rules with 40+ trades before 2025: the best by t-stat, the best five different ones, the five with the biggest total, the best five of those that made money in every year,
all that made money in every year, and all rules.  Also rules chosen on the 20 tickers together (each day's average over the tickers), and the best five that went on to
make money in 2025, looked at in 2026.  Then frozen.  7 bps, $10k a trade; ranges = 5-95% of 2,000 resamples of the months.  Run from the repo root.  usage: rules_to_2024.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = sys.argv[:1]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from monthly_best import fill_gaps  # noqa: E402
from rule_hindsight import TWIN, Search  # noqa: E402

TICKERS = "APP MSTR PLTR NVDA AXON AVGO CEG MRVL NFLX DASH META ARM TTD TSLA FTNT ISRG AMZN BKNG TMUS COST".split()
DRAWN, CUT, FEWEST = {"AXON", "ARM", "TTD", "ISRG", "META"}, pd.Timestamp("2025-01-01"), 40


def study(ticker):
    fill_gaps(ticker); S = Search(ticker, 7); yr = np.asarray(S.days.year); years = [y for y in range(2020, 2025) if (yr == y).sum() >= 40]; Y = np.array([yr == y for y in years + [2025, 2026]], np.float32); n, v = Y @ S.on, Y @ S.x * 100; k = len(years)
    N, V, t = S.stats(S.window(pd.Timestamp("2020-01-01"), CUT)); every = np.ones(len(N), bool); steady = ((v[:k] > 0) | (n[:k] < 3)).all(0) & ((n[:k] >= 3).sum(0) >= min(3, k)) & (N >= FEWEST)
    five = S.shortlist(N, V, t, FEWEST, every, 5); sets = {"best rule": five[:1], "best five": five, "five biggest totals": S.shortlist(N, V, V, FEWEST, every, 5), "best five, up every year": S.shortlist(N, V, t, FEWEST, steady, 5), "all, up every year": list(np.flatnonzero(steady)), "all rules": list(np.flatnonzero(N >= FEWEST)),
                                                               "best five, also up in 2025": [i for i in five if v[k][i] > 0], "buy the open": [S.at[("long", 0, "09:35", "close", "long", "all")]]}
    mon = pd.PeriodIndex(S.days, freq="M"); late = pd.period_range("2025-01", "2026-12", freq="M"); M = np.array([mon == m for m in late], np.float32); mn, mv = M @ S.on, M @ S.x * 100
    out = {name: (N[i].sum(), V[i].sum() * 100, mn[:, i].sum(1), mv[:, i].sum(1), v[k][i], n[k][i], v[k + 1][i], n[k + 1][i]) for name, i in sets.items()}
    rows = [dict(ticker=ticker, rule="/".join(map(str, S.keys[i])), n=int(N[i]), t=t[i], before=V[i] * 100 / N[i], n25=int(n[k][i]), y25=v[k][i], n26=int(n[k + 1][i]), y26=v[k + 1][i]) for i in five]
    ok = N >= FEWEST; return ticker, out, rows, dict(ticker=ticker, corr25=pd.Series(t[ok]).rank().corr(pd.Series(v[k][ok] / np.maximum(n[k][ok], 1)).rank()), corr26=pd.Series(t[ok]).rank().corr(pd.Series(v[k + 1][ok] / np.maximum(n[k + 1][ok], 1)).rank()), steady=int(steady.sum()), rules=int(ok.sum())), (S.keys, S.days, S.on, S.x)


def line(name, parts, rng):
    n0, v0 = sum(p[0] for p in parts), sum(p[1] for p in parts); n, v = sum(p[2] for p in parts), sum(p[3] for p in parts); r = dict(chosen=name, before=v0 / max(n0, 1))
    for y, s, a, b in ((2025, slice(0, 12), 4, 5), (2026, slice(12, 24), 6, 7)):
        nn, vv = n[s], v[s]; d = rng.integers(0, 12, (2000, 12)); z = vv[d].sum(1) / np.maximum(nn[d].sum(1), 1); up, on = np.concatenate([p[a] for p in parts]), np.concatenate([p[b] for p in parts])
        r.update({f"n{y}": int(nn.sum()), f"${y}": round(vv.sum() / max(nn.sum(), 1), 1), f"range{y}": f"{np.percentile(z, 5):+.0f} to {np.percentile(z, 95):+.0f}", f"up{y}": f"{(up[on > 0] > 0).mean():.0%}"})
    return r


def main():
    pd.set_option("display.width", 230, "display.max_rows", 400, "display.max_colwidth", 60); rng = np.random.default_rng(3)
    with ProcessPoolExecutor(5) as p: res = list(p.map(study, TICKERS))
    for title, who in (("20 tickers", set(TICKERS)), ("the five drawn", DRAWN)): print(f"\n=== {title}: $ a trade, chosen on 2020-24"); print(pd.DataFrame([line(k, [q[1][k] for q in res if q[0] in who], rng) for k in res[0][1]]).round(1).to_string(index=False))
    # one rule for all tickers: day average over the tickers that traded
    days = pd.DatetimeIndex(sorted(set().union(*[set(q[4][1]) for q in res]))); keys = sorted(set().union(*[set(q[4][0]) for q in res]), key=str); col = {k: i for i, k in enumerate(keys)}; on, x, by = np.zeros((len(days), len(keys)), np.float32), np.zeros((len(days), len(keys)), np.float32), np.zeros(len(keys), int)
    for _, _, _, _, (ks, d, o, z) in res: r, c = np.searchsorted(days, d), [col[k] for k in ks]; on[np.ix_(r, c)] += o; x[np.ix_(r, c)] += z; by[c] += 1
    P = Search.__new__(Search); P.on, P.x = (on > 0).astype(np.float32), x / np.maximum(on, 1); z = P.x - P.x.mean(0); P.z = z / np.maximum(np.sqrt((z ** 2).sum(0)), 1e-9); early = (days < CUT).astype(np.float32); N, V, t = P.stats(early); keep = P.shortlist(N, V, t, 200, by >= 15, 5); f = lambda a, b, i: x[(days >= a) & (days < b)][:, i].sum() * 100 / max(on[(days >= a) & (days < b)][:, i].sum(), 1)
    print("\n=== rules chosen on the 20 tickers together: $ a trade"); print(pd.DataFrame([dict(rule="/".join(map(str, keys[i])), t=t[i], before=f("2020", CUT, i), n25=int(on[days.year == 2025][:, i].sum()), y25=f(CUT, "2026-01-01", i), n26=int(on[days.year == 2026][:, i].sum()), y26=f("2026-01-01", "2027-01-01", i)) for i in keep]).round(1).to_string(index=False))
    c = pd.DataFrame([q[3] for q in res]); print("\n=== rank before 2025 against rank after (correlation over all rules of a ticker)"); print(c.round(2).to_string(index=False)); print("average", c[["corr25", "corr26"]].mean().round(2).to_dict())
    X = pd.DataFrame([r for q in res for r in q[2]]); X.to_csv("logs/stock_pattern_20261212/rules_to_2024.csv", index=False); X["p25"], X["p26"] = X.y25 / X.n25, X.y26 / X.n26; a, b = X.y25 > 0, X.y26 > 0
    print(f"\n=== the best five of each ticker: {len(X)} rules, up in 2025 {a.sum()}, in 2026 {b.sum()}, in both {(a & b).sum()} (chance, if the years are unrelated: {a.mean() * b.mean() * len(X):.0f})"); print(X[(a & b)].sort_values("t", ascending=False).round(1).to_string(index=False)); print("\nthe five drawn"); print(X[X.ticker.isin(DRAWN)].round(1).to_string(index=False))
    print("\n$ by ticker, best five:", {q[0]: (int(q[1]["best five"][3][:12].sum()), int(q[1]["best five"][3][12:].sum())) for q in res})


if __name__ == "__main__":
    main()
