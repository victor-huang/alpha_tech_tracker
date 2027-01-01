"""Do the daily and weekly charts say which rules to look at?  Trend states known before the open (daily closes through the day before), for every rule of
rule_pool.py: MA20, MA50, MA20 over MA50, a 20% swing once it is confirmed, the 10-week average of finished weeks and its slope; next to them the 20% swings
with their true turning points, as seen afterwards on the chart.
1 by state: the stock's open -> close move, $ a trade of all buy rules and of all short rules.  2 choosing with the chart: every month since 2022 the best 3 rules of
all earlier days with the same state, traded on the days in that state, against the best 3 of all earlier days.  29 tickers, 10 bps, $10k a trade.
Run from the repo root.  usage: chart_regime.py [--show DELL]"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from blind_2025 import PICKS  # noqa: E402
from rule_hindsight import Search  # noqa: E402
from rule_pool import BOOK, END  # noqa: E402

SWING, SHOW = .2, sys.argv[sys.argv.index("--show") + 1].upper() if "--show" in sys.argv else "DELL"
CHOOSE = ["above MA50", "swing up, confirmed", "above 10-week MA"]


def swings(c):
    """(pivots [(day number, price, +1 top / -1 bottom)], direction known at each close, true direction of each close's move)"""
    d, hi, lo, known, piv = 0, 0, 0, np.zeros(len(c)), []
    for i, p in enumerate(c):
        if d >= 0 and p > c[hi]: hi = i
        if d <= 0 and p < c[lo]: lo = i
        if d >= 0 and p < c[hi] * (1 - SWING): piv.append((hi, c[hi], 1)); d, lo = -1, i
        elif d <= 0 and p > c[lo] * (1 + SWING): piv.append((lo, c[lo], -1)); d, hi = 1, i
        known[i] = d
    true, last = np.zeros(len(c)), 0
    for i, _, k in piv: true[last + 1:i + 1] = k; last = i
    true[last + 1:] = d; return piv, known, true


def states(ticker):
    import ticker_switch_lab as lab
    s = lab.load(ticker, full_only=False); days = pd.DatetimeIndex(sorted(s)); c = pd.Series([s[d].Close.values[-1] for d in days], days); up = lambda x: pd.Series(np.where(x, 1., -1.), days).where(x.index >= days[60] if hasattr(x, "index") else True)
    m20, m50 = c.rolling(20).mean(), c.rolling(50).mean(); piv, known, true = swings(c.values); wk = c.resample("W-FRI").last().dropna(); w10 = wk.rolling(10).mean()
    past = lambda z: z.reindex(days, method="ffill")  # a week's value from its Friday on; everything is shifted a day below
    S = pd.DataFrame({"above MA20": np.sign(c - m20), "above MA50": np.sign(c - m50), "MA20 over MA50": np.sign(m20 - m50), "swing up, confirmed": known, "above 10-week MA": past(np.sign(wk - w10)), "10-week MA rising": past(np.sign(w10.diff(2)))}, days).shift(1)
    S["swing up, seen afterwards"] = true; return S, [(days[i], p, k) for i, p, k in piv], c


def study(ticker):
    S = Search(ticker, 10); import ticker_switch_lab as lab; lab.END = END
    st, piv, close = states(ticker); st = st.reindex(S.days); side = np.array([{"long": 1, "short": -1}.get(k[4], 0) for k in S.keys]); hold = S.x[:, S.at[("long", 0, "09:35", "close", "long", "all")]] + .1; rows, pick = [], []
    use = S.on.sum(0) >= 40; B, H = use & (side > 0) & np.array([k[5] == "all" for k in S.keys]), use & (side < 0) & np.array([k[5] == "all" for k in S.keys]); f = lambda m: (S.x[:, m].sum(1) * 100, S.on[:, m].sum(1)); (bv, bn), (hv, hn) = f(B), f(H); q = S.days.year * 4 + S.days.quarter
    for n in st:
        for v, nm in ((1, "up"), (-1, "down")):
            k = (st[n] == v).values
            for y in np.unique(q): z = k & (q == y); rows.append(dict(ticker=ticker, state=n, dir=nm, q=y, year=(y - 1) // 4, days=z.sum(), move=hold[z].sum(), bv=bv[z].sum() / B.sum(), bn=bn[z].sum() / B.sum(), hv=hv[z].sum() / H.sum(), hn=hn[z].sum() / H.sum()))
    every = np.ones(len(S.keys), bool); T0 = pd.Timestamp("2020-01-01")
    for asof in pd.date_range("2022-01-01", "2026-12-01", freq="MS"):
        w, nxt = S.window(T0, asof), S.window(asof, asof + pd.DateOffset(months=1))
        if w.sum() < 200 or not nxt.sum(): continue
        j = S.shortlist(*S.stats(w), 20, every, 3); n, v, _ = S.stats(nxt); base = dict(ticker=ticker, asof=asof); pick.append(dict(base, way="no chart: all earlier days", n=n[j].sum(), v=v[j].sum() * 100))
        for c in CHOOSE:
            tn = tv = 0
            for d in (1, -1):
                k = (st[c] == d).values.astype(np.float32)
                if (w * k).sum() < 60: continue
                j2 = S.shortlist(*S.stats(w * k), 15, every, 3); a, b, _ = S.stats(nxt * k); tn += a[j2].sum(); tv += b[j2].sum() * 100
            pick.append(dict(base, way="chart: " + c, n=tn, v=tv))
    show = None
    if ticker == SHOW: show = dict(piv=piv, close=close, st=st, hold=hold, days=S.days, bv=bv, bn=bn, hv=hv, hn=hn)
    return rows, pick, show


def line(g): return pd.Series({"days": g.days.sum(), "open->close bps a day": g.move.sum() / g.days.sum() * 100, "buys $/trade": g.bv.sum() / g.bn.sum(), "shorts $/trade": g.hv.sum() / g.hn.sum()})


def main():
    pd.set_option("display.width", 220, "display.max_rows", 200); T = list(dict.fromkeys([b[0] for b in BOOK.values()] + list(pd.read_csv(PICKS, index_col=0).index)))
    with ProcessPoolExecutor(8) as p: res = list(p.map(study, T))
    R, P = (pd.DataFrame([x for r in res for x in r[k]]) for k in (0, 1)); s = next(r[2] for r in res if r[2]); c = s["close"]
    print(f"=== {SHOW}'s 20% swings since 2025:"); piv = [x for x in s["piv"] if x[0] >= pd.Timestamp("2024-10-01")]; print("  " + " -> ".join(f"{'top' if k > 0 else 'bottom'} {d.date()} {p:.0f}" for d, p, k in piv) + f" -> {c.index[-1].date()} {c.iloc[-1]:.0f}")
    ends = [x[0] for x in piv if x[0] >= pd.Timestamp("2024-12-01")]; ends = [pd.Timestamp("2024-12-31")] + ends + [c.index[-1]]; D = s["days"]
    for a, b in zip(ends, ends[1:]): k = (D > a) & (D <= b); r = c.asof(b) / c.asof(a) - 1; print(f"  {a.date()} .. {b.date()}: stock {r:+5.0%}, of it open->close {s['hold'][k].sum():+4.0f}% (summed), buys {s['bv'][k].sum() / s['bn'][k].sum():+4.0f}, shorts {s['hv'][k].sum() / s['hn'][k].sum():+4.0f} $ a trade, {k.sum()} days")
    x = R[(R.ticker == SHOW) & (R.year >= 2025)]; print(f"\n=== {SHOW} 2025-26 by state"); print(x.groupby(["state", "dir"], sort=False).apply(line).round(1).to_string())
    print("\n=== 29 tickers 2020-26 by state"); print(R.groupby(["state", "dir"], sort=False).apply(line).round(1).to_string())
    rng = np.random.default_rng(4); print("\nright side for the state (buys when up, shorts when down) less the wrong side, $ a trade, 5-95% (quarters drawn together); quarters above zero"); qs = sorted(R.q.unique())
    for n, g in R.groupby("state", sort=False):
        u, d = (g[g["dir"] == k].groupby("q")[["bv", "bn", "hv", "hn"]].sum().reindex(qs).fillna(0) for k in ("up", "down")); a = np.c_[u.bv + d.hv, u.bn + d.hn, u.hv + d.bv, u.hn + d.bn]; e = a.sum(0); i = rng.integers(0, len(a), (3000, len(a))); z = a[i].sum(1); z = z[:, 0] / z[:, 1] - z[:, 2] / z[:, 3]; o = a[:, 0] / a[:, 1] - a[:, 2] / a[:, 3]; print(f"  {n:28s} right {e[0] / e[1]:+4.0f}, wrong {e[2] / e[3]:+4.0f}, difference {e[0] / e[1] - e[2] / e[3]:+4.0f}  ({np.percentile(z, 5):+.0f} to {np.percentile(z, 95):+.0f}), {np.nansum(o > 0)}/{len(o)}")
    P["year"] = P["asof"].dt.year; print("\n=== choosing with the chart, next month's $ a trade"); f = lambda g: g.v.sum() / g.n.sum(); t = P.groupby(["way", "year"], sort=False).apply(f).unstack(); t["all"] = P.groupby("way", sort=False).apply(f); t["total $"] = P.groupby("way", sort=False).v.sum(); t[SHOW + " 25-26"] = P[(P.ticker == SHOW) & (P.year >= 2025)].groupby("way", sort=False).apply(f); print(t.round(0).to_string())


if __name__ == "__main__":
    main()
