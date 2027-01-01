"""A ticker's top 20% of rules in 2024 against its top 20% in 2025: how many are the same, what kind they are, and what each set made in 2024, 2025 and 2026.
The 20 best Nasdaq-100 members of 2024; rule_pool.py's rules with 10+ trades in each of 2024 and 2025, ranked by the t-stat of the one year.  Overlap by luck is 20%; also shown
is the overlap of one ticker's 2024 set with another ticker's 2025 set.  Then the best five different rules of each year, and the sets chosen on all years since 2020.
7 bps, $10k a trade; ranges = 5-95% of 2,000 resamples of the months.  Run from the repo root.  usage: top_rules_2024_vs_2025.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = sys.argv[:1]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from rule_hindsight import TWIN, Search  # noqa: E402
from rules_to_2024 import TICKERS, fill_gaps  # noqa: E402

FEWEST, TOP = 10, .2
YEARS = (2024, 2025, 2026)


def study(ticker):
    fill_gaps(ticker); S = Search(ticker, 7); yr = np.asarray(S.days.year); st = {y: S.stats((yr == y).astype(np.float32)) for y in YEARS}; ok = (st[2024][0] >= FEWEST) & (st[2025][0] >= FEWEST)
    best = lambda t: ok & (t >= np.quantile(t[ok], 1 - TOP)); a, b = best(st[2024][2]), best(st[2025][2]); long_a, long_b = (best(S.stats(((yr >= 2020) & (yr <= y)).astype(np.float32))[2]) for y in (2024, 2025))
    sets = {"top 20% of 2024": a, "top 20% of 2025": b, "in both": a & b, "2024 only": a & ~b, "2025 only": b & ~a, "all rules": ok, "top 20% of 2020-24": long_a, "top 20% of 2020-25": long_b}; f = {y: S.shortlist(*st[y], FEWEST, ok, 5) for y in (2024, 2025)}
    for y in f: m = np.zeros(len(ok), bool); m[f[y]] = True; sets[f"best five of {y}"] = m
    mon = pd.PeriodIndex(S.days, freq="M"); M = np.array([mon == m for m in pd.period_range("2024-01", "2026-12", freq="M")], np.float32); n, v = M @ S.on, M @ S.x * 100
    out = {k: (n[:, m].sum(1), v[:, m].sum(1), int(m.sum()), [(st[y][1][m] > 0).sum() for y in YEARS], [(st[y][0][m] > 0).sum() for y in YEARS]) for k, m in sets.items()}
    back = (S.z[:, f[2024]].T @ S.z[:, f[2025]] >= TWIN).any(1).sum(); T = {y: pd.Series(st[y][2][ok]).rank() for y in YEARS}
    kinds = {k: {c: pd.Series([S.keys[i][j] for i in np.flatnonzero(m)]).value_counts() for c, j in (("side", 4), ("stage", 5), ("signal", 0), ("entry", 2), ("exit", 3))} for k, m in list(sets.items())[:6]}
    five = [dict(ticker=ticker, chosen=y, rule="/".join(map(str, S.keys[i])), **{f"n{u}": int(st[u][0][i]) for u in YEARS}, **{f"y{u}": st[u][1][i] * 100 for u in YEARS}) for y in f for i in f[y]]
    return ticker, out, dict(ticker=ticker, rules=int(ok.sum()), same=(a & b).sum() / a.sum() * 100, corr_24_25=T[2024].corr(T[2025]), corr_25_26=T[2025].corr(T[2026]), same_long=(long_a & long_b).sum() / long_a.sum() * 100, five_back=int(back)), kinds, five, ({S.keys[i] for i in np.flatnonzero(a)}, {S.keys[i] for i in np.flatnonzero(b)}, {S.keys[i] for i in np.flatnonzero(ok)})


def main():
    pd.set_option("display.width", 230, "display.max_rows", 300, "display.max_columns", 40); rng = np.random.default_rng(6)
    with ProcessPoolExecutor(5) as p: R = list(p.map(study, TICKERS))
    rows = []
    for k in R[0][1]:
        r = dict(set=k, rules=sum(q[1][k][2] for q in R))
        for j, y in enumerate(YEARS):
            n, v = sum(q[1][k][0] for q in R)[12 * j:12 * j + 12], sum(q[1][k][1] for q in R)[12 * j:12 * j + 12]; i = rng.integers(0, 12, (2000, 12)); z = v[i].sum(1) / np.maximum(n[i].sum(1), 1)
            r.update({f"${y}": v.sum() / n.sum(), f"range{y}": f"{np.percentile(z, 5):+.0f} to {np.percentile(z, 95):+.0f}", f"up{y}": f"{sum(q[1][k][3][j] for q in R) / sum(q[1][k][4][j] for q in R):.0%}"})
        rows.append(r)
    print("=== $ a trade by year"); print(pd.DataFrame(rows).round(1).to_string(index=False))
    c = pd.DataFrame([q[2] for q in R]); per = lambda q, k, j: q[1][k][1][12 * j:12 * j + 12].sum() / max(q[1][k][0][12 * j:12 * j + 12].sum(), 1)
    for nm, k, j in (("set24_in_24", "top 20% of 2024", 0), ("set24_in_25", "top 20% of 2024", 1), ("set25_in_25", "top 20% of 2025", 1), ("set24_in_26", "top 20% of 2024", 2), ("set25_in_26", "top 20% of 2025", 2)): c[nm] = [per(q, k, j) for q in R]
    print("\n=== by ticker: % of the 2024 set that is in the 2025 set (luck 20), rank correlations, $ a trade"); print(c.round(2).to_string(index=False)); print("average", c.drop(columns="ticker").mean().round(2).to_dict())
    other = [len({k for k in R[i][5][0] if k in R[j][5][2]} & R[j][5][1]) / max(len({k for k in R[i][5][0] if k in R[j][5][2]}), 1) * 100 for i in range(20) for j in range(20) if i != j]; print("one ticker's 2024 set in another ticker's 2025 set:", round(np.mean(other), 1))
    print("\n=== what kind of rules, % of the set")
    for col in ("side", "stage", "entry", "exit", "signal"):
        W = pd.DataFrame({k: pd.concat([q[3][k][col] for q in R]).groupby(level=0).sum() for k in ("all rules", "top 20% of 2024", "top 20% of 2025", "in both")}).fillna(0); W = W / W.sum() * 100; W["change"] = W["top 20% of 2025"] - W["top 20% of 2024"]; print(col); print((W.reindex(W.change.abs().sort_values(ascending=False).index)).round(1).head(12).to_string())
    F = pd.DataFrame([x for q in R for x in q[4]]); F.to_csv("logs/stock_pattern_20261212/top_rules_2024_vs_2025.csv", index=False); print("\n=== the best rule of each ticker in 2024 and in 2025 ($)"); print(F.groupby(["ticker", "chosen"], sort=False).head(1).round(0).to_string(index=False))


if __name__ == "__main__":
    main()
