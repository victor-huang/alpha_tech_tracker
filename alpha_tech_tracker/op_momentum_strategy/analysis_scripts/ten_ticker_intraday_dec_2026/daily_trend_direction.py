"""Does the daily or weekly chart tell which way a stock goes during the day?  The 20 best Nasdaq-100 members of 2024.  Every reading uses closes up to the session before
(plus the open or the 10:00 price where it says so) and gives buy, short or nothing; the trade follows it from 09:35 (or 10:00) to the close, both ways, $10k, 7 bps.
A reading that loses before costs is a fade: turn the sign.  Judged on 2020-24, checked on 2025 and 2026; ranges = 5-95% of 2,000 resamples of the months.
Then: the best reading per ticker, all readings together (ridge regression fitted on 2020-24), the rule pool split by side and stage, and the same readings on the overnight move.
Run from the repo root.  usage: daily_trend_direction.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = ["ticker_switch_lab.py", "APP", "--end", "2026-12-24"]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402
from rule_hindsight import Search  # noqa: E402

TICKERS = "APP MSTR PLTR NVDA AXON AVGO CEG MRVL NFLX DASH META ARM TTD TSLA FTNT ISRG AMZN BKNG TMUS COST".split()
COST, PERIODS = 7, {"2020-24": (2020, 2024), "2025": (2025, 2025), "2026": (2026, 2026)}


def sessions(t):
    g = lab.load(t, full_only=False); rows = {}
    for d, x in g.items():
        k = x.index.time; a, b = x.Close[k <= time(9, 30)], x.Close[k <= time(9, 55)]
        if len(x) >= 40 and len(a) and len(b): rows[d] = (x.Open.iloc[0], x.High.max(), x.Low.min(), x.Close.iloc[-1], a.iloc[-1], b.iloc[-1], len(x) > 42)
    return pd.DataFrame(rows, index=["o", "h", "l", "c", "p935", "p1000", "full"]).T.sort_index().astype(float)


def readings(d, q):
    c, s = d.c, np.sign; ma = {n: c.rolling(n).mean() for n in (8, 20, 50, 200)}; adr = (d.h - d.l).rolling(20).mean(); o2c = d.c / d.o - 1; qc = q.c.reindex(d.index); wk = c.resample("W-FRI").last().dropna(); w = s(wk - wk.rolling(10).mean()); w.index = w.index + pd.Timedelta(days=1)  # a week counts from the day after it ends
    stack = np.where((ma[8] > ma[20]) & (ma[20] > ma[50]), 1, np.where((ma[8] < ma[20]) & (ma[20] < ma[50]), -1, 0)); st = pd.Series(stack, d.index).astype(float); far = (c - ma[20]) / adr; dn3 = (c < c.shift()) & (c.shift() < c.shift(2)); up3 = (c > c.shift()) & (c.shift() > c.shift(2))
    B = {**{f"close vs MA{n}": s(c - ma[n]) for n in ma}, "MA8 vs MA20": s(ma[8] - ma[20]), "MA20 vs MA50": s(ma[20] - ma[50]), "MA50 vs MA200": s(ma[50] - ma[200]), "MA8/20/50 in order": st, "MA20 slope, 5 days": s(ma[20] - ma[20].shift(5)), "MA50 slope, 10 days": s(ma[50] - ma[50].shift(10)),
         **{f"{n}-day return": s(c - c.shift(n)) for n in (1, 5, 20, 60)}, "20-day closing high / low": (c >= c.rolling(20).max()).astype(float) - (c <= c.rolling(20).min()), "2+ ADR from MA20": s(far) * (far.abs() > 2), "MA50 trend, 2-day pullback": ((c > ma[50]) & dn3).astype(float) - ((c < ma[50]) & up3), "20-day return vs QQQ": s(c / c.shift(20) - qc / qc.shift(20)),
         "intraday gain, last 20 days": s(o2c.rolling(20).sum()), "intraday gain, last 60 days": s(o2c.rolling(60).sum()), "QQQ close vs MA20": s(qc - qc.rolling(20).mean()), "QQQ close vs MA50": s(qc - qc.rolling(50).mean())}
    F = pd.DataFrame(B).shift(1); F["week close vs 10-week MA"] = w.reindex(d.index, method="ffill"); F["buy every day"] = 1.; gap, mv = s(d.o - c.shift()), s(d.p1000 - d.o); t, m = F["MA20 vs MA50"], F["close vs MA50"]
    F["MA20 vs MA50, gap agrees"] = t * (gap == t); F["MA20 vs MA50, gap against it"] = t * (gap == -t); late = pd.DataFrame({"10:00: MA20 vs MA50, first 30 min agree": t * (mv == t), "10:00: MA20 vs MA50, first 30 min against it": t * (mv == -t), "10:00: close vs MA50, first 30 min agree": m * (mv == m), "10:00: close vs MA50, first 30 min against it": m * (mv == -m)})
    return F, late


def one(t):
    d, q = sessions(t), sessions("QQQ"); F, late = readings(d, q); r, r10, night = (d.c / d.p935 - 1) * 1e4, (d.c / d.p1000 - 1) * 1e4, (d.o.shift(-1) / d.c - 1) * 1e4; ok = (d.full > 0) & (d.index >= "2020-01-01") & F["close vs MA50"].notna(); keep = lambda x: x[ok]
    after = F.shift(-1)  # known at tonight's close
    S = Search(t, 7); yr = np.asarray(S.days.year); side = np.array([k[4] + " / " + k[5] for k in S.keys]); pool = []
    for p, (a, b) in PERIODS.items():
        w = ((yr >= a) & (yr <= b)).astype(np.float32); n, v, _ = S.stats(w)
        for u in set(side): pool.append(dict(period=p, group=u, n=n[side == u].sum(), v=v[side == u].sum() * 100))
    return t, keep(F), keep(late), keep(r), keep(r10), keep(night), keep(after), pool


def table(cols, get, rng, cost=COST):
    out = []
    for c in cols:
        z = pd.concat(get(c)); z = z[z.g.notna() & (z.s != 0) & z.s.notna()]; y = z.index.year; row = dict(reading=c)
        for p, (a, b) in PERIODS.items():
            k = z[(y >= a) & (y <= b)]; pnl = k.s * k.g; m = pnl.groupby(k.index.to_period("M")).agg(["sum", "size"]).values; i = rng.integers(0, len(m), (2000, len(m))); u = m[i].sum(1); u = u[:, 0] / u[:, 1]
            row.update({f"n {p}": len(k), f"$ {p}": pnl.mean() - cost, f"range {p}": f"{np.percentile(u, 5) - cost:+.0f} to {np.percentile(u, 95) - cost:+.0f}", f"right {p}": (pnl > 0).mean() * 100})
        out.append(row)
    return pd.DataFrame(out).sort_values("$ 2020-24", ascending=False).round(1)


def main():
    pd.set_option("display.width", 250, "display.max_rows", 200, "display.max_columns", 40); rng = np.random.default_rng(4)
    with ProcessPoolExecutor(5) as p: R = list(p.map(one, TICKERS))
    pair = lambda s, g: pd.DataFrame(dict(s=s, g=g)); names = list(R[0][1].columns)
    A = table(names, lambda c: [pair(q[1][c], q[3]) for q in R], rng); print("=== follow the reading from 09:35 to the close: $ a trade after 7 bps, % of days right"); print(A.to_string(index=False)); print("\n=== from 10:00"); print(table(list(R[0][2].columns), lambda c: [pair(q[2][c], q[4]) for q in R], rng).to_string(index=False))
    g = A[["$ 2020-24", "$ 2025", "$ 2026"]] + COST; print("\nreadings that point the same way before costs as in 2020-24:", {c: f"{(np.sign(g[c]) == np.sign(g['$ 2020-24'])).sum()} of {len(g)}" for c in ("$ 2025", "$ 2026")}, "correlation with 2020-24", g.corr().round(2).iloc[0].to_dict())
    rows = []
    for q in R:
        y = q[3].index.year; G = q[1].drop(columns="buy every day").mul(q[3], axis=0); on = q[1].drop(columns="buy every day").fillna(0) != 0; e = y <= 2024; n = on[e].sum(); mean = G[e].sum() / n.clip(lower=1); t = (mean / (G[e].where(on[e]).std() / np.sqrt(n))).where(n >= 60); c = t.abs().idxmax(); f = np.sign(t[c]); r = dict(ticker=q[0], reading=c, way="follow" if f > 0 else "fade", before=f * mean[c] - COST)
        for p, u in (("25", 2025), ("26", 2026)): k = (y == u) & on[c].values; r.update({f"n{p}": k.sum(), f"y{p}": (f * G[c][k]).sum() - COST * k.sum()})
        rows.append(r)
    b = pd.DataFrame(rows); print("\n=== the best reading of each ticker on 2020-24, follow or fade"); print(b.round(0).to_string(index=False)); print("$ a trade 2025", round(b.y25.sum() / b.n25.sum(), 1), "2026", round(b.y26.sum() / b.n26.sum(), 1), "tickers up", (b.y25 > 0).sum(), (b.y26 > 0).sum())
    X = pd.concat([q[1].drop(columns="buy every day").fillna(0) for q in R]); r = pd.concat([q[3] for q in R]); ok = r.notna(); X, r = X[ok], r[ok]; y = X.index.year; e = y <= 2024; mu = X[e].mean(); Z = (X - mu).values; clip = r.clip(-1000, 1000).values; w = np.linalg.solve(Z[e].T @ Z[e] + .1 * e.sum() * np.eye(Z.shape[1]), Z[e].T @ (clip[e] - clip[e].mean())); s = Z @ w + clip[e].mean(); cut = np.quantile(np.abs(s[e]), .8)
    print("\n=== all readings together, fitted on 2020-24: $ a trade")
    for nm, k in (("every day", np.ones(len(s), bool)), ("strongest fifth", np.abs(s) >= cut)): print(nm, {p: f"{(np.sign(s) * r.values)[k & (y >= a) & (y <= b_)].mean() - COST:+.1f} ({(k & (y >= a) & (y <= b_)).sum()} trades, right {((np.sign(s) * r.values)[k & (y >= a) & (y <= b_)] > 0).mean():.0%})" for p, (a, b_) in PERIODS.items()})
    P = pd.DataFrame([x for q in R for x in q[7]]).groupby(["group", "period"])[["n", "v"]].sum(); print("\n=== all rules of the pool by side / stage (MA20 vs MA50): $ a trade"); print((P.v / P.n).unstack().round(1).to_string())
    print("\n=== the same readings held overnight, close to next open, before costs"); print(table(["buy every day", "close vs MA20", "close vs MA50", "close vs MA200", "MA20 vs MA50", "MA8/20/50 in order", "20-day return", "60-day return", "QQQ close vs MA50"], lambda c: [pair(q[6][c], q[5]) for q in R], rng, 0).to_string(index=False))


if __name__ == "__main__":
    main()
