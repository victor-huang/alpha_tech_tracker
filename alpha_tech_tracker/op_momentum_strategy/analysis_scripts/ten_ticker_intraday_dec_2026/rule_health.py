"""Can a rule's health be measured with the data known at the time?  rule_pool.py's one-sided rules (any stage) on the book's 11 tickers and the 20 best Nasdaq-100 members of 2024, 10 bps.
At every month end each rule is scored on its trades until then; the score is compared with the $ a trade of the next 3 months (3+ trades).
1 every metric: average rank correlation, and best less worst fifth.  2 the same among the rules that looked good then (t of the last 24 months over 1.5): does the metric tell which go on?
3 states: healthy / fading / emerging / dead.  4 cycles: does a rule's month say something about its months 1-12 later, against the same trades with the months shuffled?
5 how many trades until a dead rule is noticed.  6 the book's rules today.  $ at $10k a trade; ranges = 5-95% of 2,000 resamples of blocks of 3 months.
--plant 60: gives every rule an edge of $60 that is switched on and off for 6 months on average, to see what the test would show if such cycles existed (parts 1-4).
usage: rule_health.py [--plant 60] (half a minute)"""
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
PLANT = float(sys.argv[2]) if sys.argv[1:2] == ["--plant"] else 0.; sys.argv = sys.argv[:1]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rule_pool as rp  # noqa: E402
from rules_to_2024 import TICKERS, fill_gaps  # noqa: E402

END = date(2026, 12, 30); MONTHS = pd.period_range("2020-01", "2026-12", freq="M"); FIRST = 18; LAST = len(MONTHS) - 3; HAVE = 10  # fewest past trades
BOOK_T = list(dict.fromkeys(b[0] for b in rp.BOOK.values())); ALL_T = list(dict.fromkeys(BOOK_T + TICKERS))


def study(t, plant=0.):
    """Per rule and month: trades, sum, sum of squares; and what the last 10 / 20 / 40 trades and the equity curve said at each month end."""
    rp.END = END
    if t not in BOOK_T: fill_gaps(t)
    days, keys, X = rp.pool(t, 10); mo = pd.PeriodIndex(pd.DatetimeIndex(days), freq="M"); at = np.asarray(mo.year * 12 + mo.month - 1 - 2020 * 12); out = {}; M = len(MONTHS); coin = np.random.default_rng(ALL_T.index(t))
    for i, k in enumerate(keys):
        if k[5] != "all" or k[4] == "both": continue
        j = np.flatnonzero(~np.isnan(X[:, i])); x = X[j, i] * 100; a = np.zeros((9, M))
        if len(x) < 30: continue
        m = at[j]
        if plant: x = x + plant * (((coin.random(M) < 1 / 6).cumsum() + coin.integers(2)) % 2)[m]
        a[0] = np.bincount(m, minlength=M); a[1] = np.bincount(m, x, M); a[2] = np.bincount(m, x * x, M); c = np.r_[0, x.cumsum()]; n = a[0].cumsum().astype(int); top = np.maximum.accumulate(c); w = np.r_[0, (x > 0).cumsum()]
        for q, z in enumerate((10, 20, 40)): lo = np.maximum(n - z, 0); a[3 + q] = np.where(n >= HAVE, (c[n] - c[lo]) / np.maximum(n - lo, 1), np.nan)
        lo = np.maximum(n - 20, 0); a[6] = np.where(n >= HAVE, (w[n] - w[lo]) / np.maximum(n - lo, 1), np.nan); a[7] = np.where(n >= HAVE, (c[n] - top[n]) / (x.std() + 1), np.nan); a[8] = np.where(n >= HAVE, [-(v - np.flatnonzero(c[:v + 1] == top[v])[0]) for v in n], np.nan); out[k[:5]] = a
    book = {}
    for name, b in rp.BOOK.items():
        if b[0] == t: _, k2, X2 = rp.pool(t); v = X2[:, k2.index(b[1:])]; j = ~np.isnan(v); book[name] = pd.Series(v[j] * 100, pd.DatetimeIndex(days if len(days) == len(v) else _)[j])
    return t, out, book


def back(A, k):
    """Sum over the last k months up to and with each month."""
    c = np.concatenate([np.zeros(A.shape[:2] + (1,)), A.cumsum(2)], 2); i = np.arange(A.shape[2]) + 1; return c[:, :, i] - c[:, :, np.maximum(i - k, 0)]


def ranks(v): r = np.empty(len(v)); r[np.argsort(v, kind="stable")] = np.arange(len(v)); return r


def resample(G, rng):
    """5-95% of a mean over month ends, in blocks of 3."""
    G = np.asarray(G, float); b = [G[i:i + 3] for i in range(0, len(G), 3)]; b = np.array([(np.nansum(q), np.isfinite(q).sum()) for q in b]); u = b[rng.integers(0, len(b), (2000, len(b)))].sum(1); return np.percentile(u[:, 0] / u[:, 1], [5, 95])


def main():
    pd.set_option("display.width", 230, "display.max_rows", 200, "display.max_columns", 40); rng = np.random.default_rng(6)
    with ProcessPoolExecutor(8) as p: R = list(p.map(partial(study, plant=PLANT), ALL_T))
    keys = sorted({k for _, o, _ in R for k in o}); A = np.full((9, len(R), len(keys), len(MONTHS)), np.nan); A[:3] = 0
    for a, (_, o, _) in enumerate(R):
        for k, v in o.items(): A[:, a, keys.index(k)] = v
    N, S, Q = A[:3]; print(f"{len(R)} tickers, {len(keys)} rules, {int((N.sum(2) > 0).sum())} ticker-rules, month ends {MONTHS[FIRST]} to {MONTHS[LAST - 1]}")
    with np.errstate(all="ignore"):
        per = lambda k, few: np.where(back(N, k) >= few, back(S, k) / back(N, k), np.nan)
        def tstat(k, few): n, s, q = back(N, k), back(S, k), back(Q, k); return np.where(n >= few, s / np.sqrt(np.maximum(n * q - s * s, 1e-9) / np.maximum(n - 1, 1)), np.nan)
        def others(k):  # the same rule on the other tickers
            n, s = back(N, k), back(S, k); return np.where(n.sum(0) - n >= 20, (s.sum(0) - s) / (n.sum(0) - n), np.nan)
        def old_new(k):  # the last k months against the 24 before, in errors
            n, s, q = back(N, k), back(S, k), back(Q, k); n2, s2, q2 = (back(B, k + 24) - back(B, k) for B in (N, S, Q)); v = lambda n, s, q: (q / n - (s / n) ** 2) / n; return np.where((n >= 5) & (n2 >= HAVE), (s / n - s2 / n2) / np.sqrt(v(n, s, q) + v(n2, s2, q2)), np.nan)
        half = np.stack([np.where(back(N, 6)[:, :, np.maximum(np.arange(len(MONTHS)) - 6 * h, 0)] >= 3, np.sign(back(S, 6)[:, :, np.maximum(np.arange(len(MONTHS)) - 6 * h, 0)]), np.nan) for h in range(4)])
        side = np.array([k[4] == "long" for k in keys]); tick = np.stack([np.where(side == z, 1, 0) for z in (True, False)]); sn, ss = back(N, 1), back(S, 1); same = np.zeros_like(sn)
        for z in (True, False): c = side == z; same[:, c] = ss[:, c].sum(1, keepdims=True) / np.maximum(sn[:, c].sum(1, keepdims=True), 1)
        metric = {"$ a trade, last month": per(1, 3), "$ a trade, last 3 months": per(3, 5), "$ a trade, last 12 months": per(12, HAVE), "last 10 trades": A[3], "last 20 trades": A[4], "last 40 trades": A[5], "days right, last 20 trades": A[6],
                  "t, last 12 months": tstat(12, HAVE), "t, last 24 months": tstat(24, HAVE), "t, all of its past": tstat(99, HAVE), "half-years in profit, of 4": np.nanmean(half > 0, 0) + 0 * per(24, HAVE), "decay: 3 months against 24 before": old_new(3), "decay: 6 months against 24 before": old_new(6),
                  "how far below its best (in trades' size)": A[7], "trades since its best": A[8], "same rule, other tickers, 1 month": others(1), "same rule, other tickers, 3 months": others(3), "same rule, other tickers, 12 months": others(12), "same side on the ticker, last month": same}
        fn = sum(np.concatenate([N[:, :, h:], np.zeros(N.shape[:2] + (h,))], 2) for h in (1, 2, 3)); fs = sum(np.concatenate([S[:, :, h:], np.zeros(S.shape[:2] + (h,))], 2) for h in (1, 2, 3)); F = np.where(fn >= 3, fs / fn, np.nan)
    good = metric["t, last 24 months"] > 1.5; ends = range(FIRST, LAST)

    def judge(v, pick):
        ic, gap, hi = [], [], []
        for e in ends:
            f, n, z = F[:, :, e], fn[:, :, e], v[:, :, e]; ok = np.isfinite(f) & np.isfinite(z) & pick[:, :, e]
            if ok.sum() < 50: ic.append(np.nan); gap.append(np.nan); hi.append(np.nan); continue
            z, f, n = z[ok] + rng.normal(0, 1e-9, ok.sum()), f[ok], n[ok]; r = ranks(z) / len(z); ic.append(np.corrcoef(r, ranks(f))[0, 1]); u, d = r >= .8, r < .2; a = np.average(f[u], weights=n[u]); hi.append(a); gap.append(a - np.average(f[d], weights=n[d]))
        return np.array(ic), np.array(gap), np.array(hi)

    yr = np.array([MONTHS[e].year for e in ends]); every = np.ones_like(good)
    for title, pick in (("1 all rules", every), ("2 only rules that looked good then (t of 24 months over 1.5)", good)):
        rows = []
        for n, v in metric.items():
            ic, gap, hi = judge(v, pick); lo, up = resample(gap, rng); rows.append(dict(metric=n, corr=np.nanmean(ic), best_fifth=np.nanmean(hi), less_worst=np.nanmean(gap), range=f"{lo:+.0f} to {up:+.0f}", y21_23=np.nanmean(gap[yr <= 2023]), y24_25=np.nanmean(gap[(yr >= 2024) & (yr <= 2025)]), y26=np.nanmean(gap[yr == 2026]), months_up=np.nanmean(gap > 0) * 100))
        print(f"\n=== {title}: next 3 months, $ a trade"); print(pd.DataFrame(rows).round(2).to_string(index=False, float_format=lambda x: f"{x:.2f}" if abs(x) < 1 else f"{x:.0f}"))
    T24, D = metric["t, last 24 months"], per(3, 5); had = (back(N, 27) - back(N, 3)) >= HAVE
    with np.errstate(all="ignore"): n2, s2, q2 = (back(B, 27) - back(B, 3) for B in (N, S, Q)); told = np.where(had, s2 / np.sqrt(np.maximum(n2 * q2 - s2 * s2, 1e-9) / np.maximum(n2 - 1, 1)), np.nan)
    st = {"healthy: good before, good last 3 months": (told > 1.5) & (D > 0), "fading: good before, losing last 3 months": (told > 1.5) & (D <= 0), "emerging: nothing before, strong last 3 months": (told < 0) & (tstat(3, 5) > 1.5), "dead: losing before and now": (told < 0) & (D <= 0), "all": np.isfinite(told) & np.isfinite(D)}
    print("\n=== 3 states at a month end (before = the 24 months before the last 3), $ a trade in the next 3 months"); rows = []
    for n, m in st.items():
        g = np.array([np.average(F[:, :, e][k], weights=fn[:, :, e][k]) if (k := m[:, :, e] & np.isfinite(F[:, :, e])).sum() > 5 else np.nan for e in ends]); lo, up = resample(g, rng); b = np.array([np.average(D[:, :, e][k], weights=back(N, 3)[:, :, e][k]) if (k := m[:, :, e]).sum() > 5 else np.nan for e in ends]); rows.append(dict(state=n, share=m[:, :, FIRST:LAST].sum() / st["all"][:, :, FIRST:LAST].sum() * 100, last3=np.nanmean(b), next3=np.nanmean(g), range=f"{lo:+.0f} to {up:+.0f}", y21_23=np.nanmean(g[yr <= 2023]), y24_25=np.nanmean(g[(yr >= 2024) & (yr <= 2025)]), y26=np.nanmean(g[yr == 2026])))
    print(pd.DataFrame(rows).round(0).to_string(index=False))
    with np.errstate(all="ignore"): V = np.where(N >= 2, S / N, np.nan)
    keep = np.isfinite(V).sum(2) >= 24; V = V[keep]; V = (V - np.nanmean(V, 1, keepdims=True)) / np.nanstd(V, 1, keepdims=True); V = V[rng.permutation(len(V))[:8000]]
    def lags(W): return [np.nanmean(W[:, :-h] * W[:, h:]) for h in range(1, 13)]
    shuf = []
    for _ in range(60): o = rng.permutation(V.shape[1]); shuf.append(lags(V[:, o]))  # whole months, so rules that move together stay together
    print(f"\n=== 4 cycles: correlation of a rule's month with its month 1-12 later ({keep.sum()} ticker-rules, {len(V)} drawn), against shuffled months"); print(pd.DataFrame(dict(lag=range(1, 13), real=lags(V), low=np.percentile(shuf, 5, 0), high=np.percentile(shuf, 95, 0))).round(3).T.to_string(header=False))
    if PLANT: return
    book = {n: x for _, _, b in R for n, x in b.items()}; res = np.concatenate([(x["2025":] - x["2025":].mean()).values for x in book.values()]); sd = res.std(); e0 = np.mean([x["2025":].mean() for x in book.values()])
    print(f"\n=== 5 noticing a dead rule: the book's trades since 2025, average ${e0:.0f}, spread ${sd:.0f} a trade; an alarm that a rule still working gives by mistake once in 100 trades (half of them)")
    def run(edge, h, half, z=4000, L=2000):
        x = rng.choice(res, (z, L)) + edge; c = np.zeros(z); hit = np.full(z, L)
        for i in range(L):
            c = np.maximum(0, c + half - x[:, i]); new = (c > h) & (hit == L); hit[new] = i + 1
            if (hit < L).mean() > .5: break
        return np.median(hit)
    for edge in (e0, 60, 30):
        lo, up = 0., 60 * sd
        for _ in range(14): h = (lo + up) / 2; lo, up = (h, up) if run(edge, h, edge / 2) < 100 else (lo, h)
        print(f"working = ${edge:.0f} a trade:", {f"falls to ${v:.0f}": f"half noticed after {run(v, h, edge / 2):.0f} trades" for v in (0, -edge / 2, -edge)})
    print("a rule of the book trades about", round(np.mean([len(x["2025":]) for x in book.values()]) / 24, 1), "times a month")
    print("\n=== 6 the book's rules on 2026-12-30 (chosen with this period in view)"); rows = []
    for n, x in book.items():
        a = x[:"2026-09-30"]["2024-10":]; b = x["2026-10":]; c = x.cumsum(); rows.append(dict(rule=n, before=a.mean(), n=len(a), t=a.mean() / a.std() * len(a) ** .5, last3=b.mean(), n3=len(b), last20=x[-20:].mean(), diff_in_errors=(b.mean() - a.mean()) / np.sqrt(a.var() / len(a) + b.var() / len(b)), below_best=c.iloc[-1] - c.cummax().iloc[-1], state=("healthy" if b.mean() > 0 else "fading") if a.mean() / a.std() * len(a) ** .5 > 1.5 else "unproven, winning" if b.mean() > 0 else "unproven, losing"))
    print(pd.DataFrame(rows).round(1).to_string(index=False))


if __name__ == "__main__":
    main()
