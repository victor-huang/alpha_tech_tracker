"""rule_health.py's question for the rules the high-growth engine trades now (BE's two rules of 2026-12-31 in place of its old buy): did a rule's health, measured on its trades until then, say
what it made next?  Every signal at $10k with the study's cost.  1 $ a trade in the next 3 months after a month end, by state then, and against the rule's own average.  2 pausing: trade a rule
only while a metric is good, decided before each trade (a paused rule is still followed on paper).  3 cycles against shuffled months.  4 the running-shortfall alarm: each rule and all together.
5 today.  6 steadiness, for the monthly log: $ a trade without the best tenth of trades (rule_bounce.py's best sign), half-years in profit.  The rules were chosen with all of this in view, so levels flatter; the differences between good and bad times are the test.  Ranges = 5-95%.  usage: rule_health_book.py [--end YYYY-MM-DD] (seconds)"""
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
LAST = sys.argv[sys.argv.index("--end") + 1] if "--end" in sys.argv else "2026-12-30"
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ARGV, sys.argv = sys.argv, sys.argv[:1]
import rule_pool as rp  # noqa: E402

sys.argv = ARGV  # rule_pool must not see --end, the worker processes must

NOW = {n: b for n, b in rp.BOOK.items() if b[0] != "BE"}
END = date(*map(int, LAST.split("-")))


def study(t):
    rp.END = END; days, keys, X = rp.pool(t); days = pd.DatetimeIndex(days); col = lambda *k: X[:, keys.index(k)]
    take = lambda v: pd.Series(v * 100, days).dropna()
    if t == "BE":
        down = ~np.isnan(col("prior_dir_fade", 0, "09:35", "close", "long", "all"))  # closed below its open the day before
        return {"BE gap-down after down day": take(np.where(down, col("gap_fade", .5, "09:35", "close", "long", "all"), np.nan)), "BE downtrend short": take(col("green_gap_down", 0, "09:45", "close", "short", "down"))}
    return {n: take(col(*b[1:])) for n, b in NOW.items() if b[0] == t}


def ci(a, b, months, rng, f):
    """5-95% of f(sums of a, sums of b) with blocks of 3 months redrawn; a, b: per-trade arrays (value, flag)."""
    g = np.unique((months.year * 12 + months.month - 1) // 3, return_inverse=True)[1]; k = g.max() + 1; T = np.stack([np.bincount(g, w, k) for w in (a, b)] + [np.bincount(g, a * b, k), np.bincount(g, minlength=k)]); u = T[:, rng.integers(0, k, (2000, k))].sum(2); return "{:+.0f} to {:+.0f}".format(*np.nanpercentile(f(*u), [5, 95]))


def steadiness(x):
    trim = lambda s: np.sort(s.values)[:len(s) - max(1, len(s) // 10)].mean() if len(s) > 1 else np.nan  # without the best tenth of trades, at least one
    h = x.groupby(x.index.year * 2 + (x.index.month > 6)).agg(["sum", "size"]); h = h[h["size"] >= 3]
    return dict(trades=len(x), avg=x.mean(), without_best=trim(x), avg_2025on=x["2025":].mean(), without_best_2025on=trim(x["2025":]), half_years_up=f"{(h['sum'] > 0).sum()} of {len(h)}")


def main():
    pd.set_option("display.width", 220, "display.max_columns", 40); rng = np.random.default_rng(8)
    with ProcessPoolExecutor(8) as p: B = {n: s for r in p.map(study, ["BE"] + list(dict.fromkeys(b[0] for b in NOW.values()))) for n, s in r.items()}
    rows, trades = [], []
    for n, x in B.items():
        v, d = x.values, x.index; c = np.r_[0, v.cumsum()]
        for e in pd.date_range("2021-01-31", "2026-09-30", freq="M"):
            old, last, before, nxt = x[:e], x[e - pd.DateOffset(months=3) + pd.Timedelta(days=1):e], x[e - pd.DateOffset(months=27):e - pd.DateOffset(months=3)], x[e + pd.Timedelta(days=1):e + pd.DateOffset(months=3)]
            if len(old) < 10 or len(last) < 3 or len(before) < 8 or len(nxt) < 2: continue
            rows.append(dict(rule=n, e=e, t=before.mean() / before.std() * len(before) ** .5, last=last.mean(), l20=old[-20:].mean(), n=len(nxt), s=nxt.sum(), dev=nxt.sum() - len(nxt) * v.mean()))
        for i in range(10, len(v)): r3 = v[(d < d[i]) & (d >= d[i] - pd.DateOffset(months=3))]; trades.append(dict(rule=n, day=d[i], x=v[i], dev=v[i] - v.mean(), l10=v[i - 10:i].mean(), l20=v[max(0, i - 20):i].mean(), m3=r3.mean() if len(r3) >= 3 else np.nan, y=v[(d < d[i]) & (d >= d[i] - pd.DateOffset(months=12))].mean() if ((d < d[i]) & (d >= d[i] - pd.DateOffset(months=12))).sum() >= 8 else np.nan, low=c[i] - c[:i + 1].max(), won=v[i - 1] > 0, sd=v.std()))
    E = pd.DataFrame(rows); print(f"{len(B)} rules, {sum(map(len, B.values()))} trades {min(s.index[0] for s in B.values()).date()} to {max(s.index[-1] for s in B.values()).date()}; {len(E)} rule-month-ends")
    print("\n=== 1 state at a month end, next 3 months: $ a trade, and against the rule's own average"); out = []
    for name, m in {"healthy": (E.t > 1) & (E["last"] > 0), "fading": (E.t > 1) & (E["last"] <= 0), "unproven, winning": (E.t <= 1) & (E["last"] > 0), "unproven, losing": (E.t <= 1) & (E["last"] <= 0), "last 20 trades up": E.l20 > 0, "last 20 trades down": E.l20 <= 0, "all": E.n > 0}.items():
        k = E[m]; q = k.groupby(k.e.dt.to_period("Q"))[["s", "dev", "n"]].sum().values; u = q[rng.integers(0, len(q), (2000, len(q)))].sum(1); out.append(dict(state=name, cases=len(k), rules=k.rule.nunique(), last3=k["last"].mean(), next3=k.s.sum() / k.n.sum(), against_own=k.dev.sum() / k.n.sum(), range="{:+.0f} to {:+.0f}".format(*np.percentile(u[:, 1] / u[:, 2], [5, 95]))))
    print(pd.DataFrame(out).round(0).to_string(index=False)); T = pd.DataFrame(trades); T["m"] = T.day.dt.to_period("M")
    print("\n=== 2 pausing a rule while a metric is bad: every trade from a rule's 11th on"); out = []
    for name, m in {"last 10 trades losing": T.l10 <= 0, "last 20 trades losing": T.l20 <= 0, "last 3 months losing": T.m3 <= 0, "last 12 months losing": T.y <= 0, "more than 3 usual trades below its best": T.low < -3 * T.sd, "last trade lost": ~T.won}.items():
        ok = ~T[{"last 3 months losing": "m3", "last 12 months losing": "y"}.get(name, "x")].isna(); t = T[ok]; m = m[ok]; f = lambda a, b, ab, n: ab / b - (a - ab) / (n - b)
        for since, z in (("all", t), ("2025", t[t.day >= "2025"])): w = m[z.index]; out.append(dict(pause_when=name, since=since, paused=int(w.sum()), traded=int((~w).sum()), d_paused=z.x[w].mean(), d_traded=z.x[~w].mean(), own_difference=z.dev[w].mean() - z.dev[~w].mean(), range=ci(z.dev.values, w.values.astype(float), z.day.dt, rng, f), always=z.x.sum(), with_pause=z.x[~w].sum()))
    print(pd.DataFrame(out).round(0).to_string(index=False))
    M = pd.DataFrame({n: s.groupby(s.index.to_period("M")).mean() for n, s in B.items()}).reindex(pd.period_range("2020-01", "2026-12", freq="M")); V = ((M - M.mean()) / M.std()).values; lag = lambda W: [np.nanmean(W[:-h] * W[h:]) for h in range(1, 13)]; sh = []
    for _ in range(1000):
        W = V.copy()
        for j in range(W.shape[1]): k = np.flatnonzero(~np.isnan(W[:, j])); W[k, j] = W[rng.permutation(k), j]
        sh.append(lag(W))
    print("\n=== 3 cycles: a rule's month against its month 1-12 later, and the 5-95% of shuffled months"); print(pd.DataFrame([lag(V), np.percentile(sh, 5, 0), np.percentile(sh, 95, 0)], ["real", "low", "high"], range(1, 13)).round(2).to_string())
    print("\n=== 4 alarm: running shortfall below half of the edge, level set so that a working rule gives it by mistake within 100 trades half the time"); res = np.concatenate([(s["2025":] - s["2025":].mean()).values for s in B.values()])
    def level(edge):
        z = rng.choice(res, (3000, 100)) + edge; c, top = np.zeros(3000), np.zeros(3000)
        for i in range(100): c = np.maximum(0, c + edge / 2 - z[:, i]); top = np.maximum(top, c)
        return np.median(top)
    h = level(60); every = pd.concat(B.values()).sort_index(); every = every["2023":]; line = {}
    for n, s in list(B.items()) + [("all rules together", every)]:
        c, al = 0., []
        for d, v in s["2023":].items():
            c = max(0, c + 30 - v)
            if c > h: al.append(d); c = 0.
        aft = [s[d + pd.Timedelta(days=1):d + pd.DateOffset(months=3)] for d in al]; aft = pd.concat(aft) if aft else pd.Series(dtype=float); line[n] = dict(alarms=len(al), last_alarm=al[-1].date() if al else "-", after_alarm=aft.mean(), n_after=len(aft), usual=s["2023":].mean(), now_pct=c / h * 100)
    print(f"level ${h:,.0f} for an edge of $60; since 2023"); print(pd.DataFrame(line).T.to_string())
    print("\n=== 5 today"); print(pd.DataFrame({n: dict(trades=len(s), all=s.mean(), y2025=s["2025"].mean(), y2026=s["2026"].mean(), t24=(b := s["2024-10":"2026-09"]).mean() / b.std() * len(b) ** .5, last3=s["2026-10":].mean(), n3=len(s["2026-10":]), last20=s[-20:].mean(), below_best=s.sum() - max(0, s.cumsum().max()), since_frozen=s["2026-12-28":].sum(), n_new=len(s["2026-12-28":])) for n, s in B.items()}).T.round(1).to_string())
    print("\n=== 6 steadiness: $ a trade without the best tenth of trades; half-years with 3+ trades in profit"); print(pd.DataFrame([dict(rule=n, **steadiness(s)) for n, s in B.items()]).sort_values("without_best", ascending=False).round(1).to_string(index=False))


if __name__ == "__main__":
    main()
