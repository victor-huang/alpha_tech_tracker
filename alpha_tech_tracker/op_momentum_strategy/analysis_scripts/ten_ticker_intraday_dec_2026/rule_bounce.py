"""Which rules bounce back?  rule_pool.py's one-sided rules (any stage) on the 29 tickers of rule_health.py, 10 bps.  At every month end: rules with a good record (t over 1.5 in the 24 months
before the last 3, 10+ trades) that then lost in the last 3 months (slump), or went on winning.  Signs known then, against the $ a trade of the next 6 months (4+ trades): best less worst fifth.
"all signs" = the average rank of the nine signs, fixed beforehand.  --plant 60: a fifth of the ideas (ticker, signal, side) get a lasting edge of $60 a trade: what the test shows when rules
that bounce back exist.  $ at $10k a trade; ranges = 5-95%, blocks of 6 months.  usage: rule_bounce.py [--plant 60] (half a minute)"""
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
PLANT = float(sys.argv[2]) if sys.argv[1:2] == ["--plant"] else 0.
sys.argv = sys.argv[:1]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rule_health as rh  # noqa: E402

M = len(rh.MONTHS); AHEAD = 6
SIGNS = {"t of its whole past": "t", "number of past trades": "n", "share of half-years in profit": "halves", "$ a trade without its best tenth": "trim", "odd and even trades both good (the worse half)": "split", "similar settings, $ a trade": "near",
         "similar settings, share in profit": "near_up", "same rule on the other tickers, 24 months": "others", "earlier slumps it came back from": "back"}


def study(t, plant=0.):
    rh.rp.END = rh.END
    if t not in rh.BOOK_T: rh.fill_gaps(t)
    days, keys, X = rh.rp.pool(t, 10); mo = pd.PeriodIndex(pd.DatetimeIndex(days), freq="M"); at = np.asarray(mo.year * 12 + mo.month - 1 - 2020 * 12); idx = [i for i, k in enumerate(keys) if k[5] == "all" and k[4] != "both" and (~np.isnan(X[:, i])).sum() >= 30]
    K = [keys[i][:5] for i in idx]; X = X[:, idx] * 100; coin = np.random.default_rng(1000 + rh.ALL_T.index(t)); real = {}
    for k in K: real.setdefault((k[0], k[4]), coin.random() < .2)
    if plant: X = X + plant * np.array([real[k[0], k[4]] for k in K])
    on = ~np.isnan(X); Z = np.nan_to_num(X); dm = np.eye(M)[at]; N, S, Q = dm.T @ on, dm.T @ Z, dm.T @ Z ** 2; C = [np.vstack([np.zeros(len(K)), v.cumsum(0)]) for v in (N, S, Q)]
    win = lambda e, a, b: [c[max(e + 1 - b, 0)] - c[max(e + 1 - a, 0)] for c in C]  # months from a back to b back, as of the end of month e
    near = [[j for j, q in enumerate(K) if q[0] == k[0] and q[4] == k[4] and sum(u != v for u, v in zip(q[1:4], k[1:4])) == 1] for k in K]; rows = []; T = [np.flatnonzero(on[:, i]) for i in range(len(K))]
    for e in range(rh.FIRST, M - AHEAD):
        n, s, q = win(e, 27, 3); l, ls = win(e, 3, 0)[:2]; f, fs = C[0][e + 1 + AHEAD] - C[0][e + 1], C[1][e + 1 + AHEAD] - C[1][e + 1]
        with np.errstate(all="ignore"): tt = s / np.sqrt(np.maximum(n * q - s * s, 1e-9) / np.maximum(n - 1, 1))
        n24, s24 = win(e, 24, 0)[:2]
        for i in np.flatnonzero((n >= 10) & (tt > 1.5) & (l >= 3) & (f >= 4)):
            j = T[i][at[T[i]] <= e]; x = X[j, i]; c = x.cumsum(); h = np.bincount(at[j] // 6, x); hn = np.bincount(at[j] // 6); h = h[hn >= 3]; top = np.maximum.accumulate(np.r_[0, c]); dd = np.r_[0, c] - top; deep = dd < -3 * x.std(); back, inn = 0, False
            for p in range(len(dd)):
                if deep[p]: inn = True
                elif inn and dd[p] == 0: back += 1; inn = False
            m = [z for z in near[i] if n24[z] >= 8]; z = np.sort(x)
            rows.append(dict(ticker=t, key=K[i], e=e, slump=ls[i] <= 0, last=ls[i] / l[i], before=s[i] / n[i], t=x.mean() / (x.std() + 1e-9) * len(x) ** .5, n=len(x), halves=(h > 0).mean() if len(h) else np.nan, trim=z[:len(z) - max(1, len(z) // 10)].mean(), split=min(x[::2].mean(), x[1::2].mean()),
                             near=s24[m].sum() / n24[m].sum() if len(m) > 1 else np.nan, near_up=(s24[m] > 0).mean() if len(m) > 1 else np.nan, back=back, f=f[i], fs=fs[i], real=real[K[i][0], K[i][4]]))
    return pd.DataFrame(rows), {k: (N[:, i], S[:, i]) for i, k in enumerate(K)}


def main():
    pd.set_option("display.width", 220, "display.max_columns", 40); rng = np.random.default_rng(9)
    with ProcessPoolExecutor(8) as p: R = list(p.map(partial(study, plant=PLANT), rh.ALL_T))
    E = pd.concat([r[0] for r in R], ignore_index=True); tot = {}
    for _, m in R:
        for k, (n, s) in m.items(): a = tot.setdefault(k, np.zeros((2, M))); a[0] += n; a[1] += s
    own = {(t, k): v for t, (_, m) in zip(rh.ALL_T, R) for k, v in m.items()}
    def others(r): a, (n, s) = tot[r.key], own[r.ticker, r.key]; w = slice(max(r.e - 23, 0), r.e + 1); k = a[0][w].sum() - n[w].sum(); return (a[1][w].sum() - s[w].sum()) / k if k >= 30 else np.nan
    E["others"] = [others(r) for r in E.itertuples()]; yr = E.e // 12 + 2020; E["block"] = E.e // 6; base = sum(a[1].sum() for a in tot.values()) / sum(a[0].sum() for a in tot.values())
    print(f"{len(E)} cases of {E.groupby(['ticker', 'key']).ngroups} rules, month ends {rh.MONTHS[E.e.min()]} to {rh.MONTHS[E.e.max()]}; all rules, all trades: ${base:.0f} a trade" + (f"; planted ${PLANT:.0f} in {E.real.mean():.0%} of the cases" if PLANT else ""))
    for name, g in (("SLUMP: good record, lost in the last 3 months", E[E.slump]), ("STILL WINNING: good record, up in the last 3 months", E[~E.slump])):
        g = g.copy()
        for s in SIGNS.values(): g[s + "_r"] = (g[s] + rng.normal(0, 1e-9, len(g))).groupby(g.e).rank(pct=True)
        g["score"] = g[[s + "_r" for s in SIGNS.values()]].mean(axis=1); g["score_r"] = g.score.groupby(g.e).rank(pct=True); per = lambda k: k.fs.sum() / k.f.sum() if k.f.sum() else np.nan; y = yr[g.index]
        print(f"\n=== {name}: {len(g)} cases; before {np.average(g.before):+.0f}, last 3 months {np.average(g['last']):+.0f}, next 6 months {per(g):+.0f} a trade; {((g.fs / g.f) > 0).mean():.0%} made money"); rows = []
        for lab, s in list(SIGNS.items()) + [("all signs", "score")]:
            a, b = g[g[s + "_r"] > .8], g[g[s + "_r"] <= .2]; u, v = [k.groupby("block")[["fs", "f"]].sum().reindex(sorted(g.block.unique()), fill_value=0).values for k in (a, b)]; i = rng.integers(0, len(u), (2000, len(u))); p, q = u[i].sum(1), v[i].sum(1); gap = lambda m: per(a[m[a.index]]) - per(b[m[b.index]])
            rows.append({"sign": lab, "best fifth": per(a), "worst fifth": per(b), "difference": per(a) - per(b), "range": "{:+.0f} to {:+.0f}".format(*np.nanpercentile(p[:, 0] / p[:, 1] - q[:, 0] / q[:, 1], [5, 95])), "2021-23": gap(y <= 2023), "2024-25": gap((y >= 2024) & (y <= 2025)), "2026": gap(y == 2026), "best: made money %": ((a.fs / a.f) > 0).mean() * 100, **({"best: planted %": a.real.mean() * 100, "worst: planted %": b.real.mean() * 100} if PLANT else {})})
        print(pd.DataFrame(rows).round(0).to_string(index=False))


if __name__ == "__main__":
    main()
