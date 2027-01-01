"""Eleven popular intraday setups with one fixed definition each, buy and short, instead of thousands of rules.  The 20 best Nasdaq-100 members of 2024, 2020-26, $10k a trade, 7 bps.
One trade a day per setup, in at the close of the 5-min bar that completes it, out at the session close or at the close of the first bar past the stop.  The middle setting is the
one that was fixed beforehand; the other two show whether the result hangs on it.  ADR = the 20 sessions before.  Ranges = 5-95% of 2,000 resamples of the months.
Then: does a setup's past year tell its next (per ticker, and all tickers together).  Run from the repo root.  usage: setup_families.py"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("LAB_START", "2020-01-01")
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = sys.argv[:1]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from rules_to_2024 import TICKERS, fill_gaps  # noqa: E402

COST = 7
PERIODS = {"2020-24": (2020, 2024), "2025": (2025, 2025), "2026": (2026, 2026)}
# bar i closes at 09:35 + 5i minutes: 5 = 10:00, 11 = 10:30, 17 = 11:00, 29 = 12:00, 41 = 13:00, 47 = 13:30, 53 = 14:00, 59 = 14:30, 71 = 15:30


class Day:
    def __init__(s, x, adr, pc, ph, pl): s.o, s.h, s.l, s.c = (x[k].values for k in ("Open", "High", "Low", "Close")); s.v, s.adr, s.pc, s.ph, s.pl = x.Volume.values, adr, pc, ph, pl; s.gap = (s.o[0] - pc) / adr


def first(cond, a): i = np.flatnonzero(cond); return a + i[0] if len(i) else None


def break_of(d, hi, lo, a, b):
    """First bar a..b that closes outside lo..hi -> (bar, side)."""
    c = d.c[a:b + 1]; i = first((c > hi) | (c < lo), a); return None if i is None else (i, 1 if d.c[i] > hi else -1)


def opening_range(d, k):
    hi, lo = d.h[:k].max(), d.l[:k].min(); r = break_of(d, hi, lo, k, 17); return r and (*r, lo if r[1] > 0 else hi)


def failed_opening_range(d, k):
    hi, lo = d.h[:k].max(), d.l[:k].min(); r = break_of(d, hi, lo, k, 17)
    if not r: return None
    b, s = r; i = first(s * (d.c[b + 1:42] - (hi + lo) / 2) < 0, b + 1); return i and (i, -s, d.h[:i + 1].max() if s > 0 else d.l[:i + 1].min())


def gap(d, g, way):
    s, mv = np.sign(d.gap), np.sign(d.c[5] - d.o[0])
    if abs(d.gap) < g or mv != s * way: return None
    return 5, int(mv), d.l[:6].min() if mv > 0 else d.h[:6].max()


def gap_and_go(d, g): return gap(d, g, 1)
def gap_fade(d, g): return gap(d, g, -1)


def morning_move_dip(d, x):
    m = d.c[11] - d.o[0]; s = int(np.sign(m))
    if abs(m) < x * d.adr: return None
    peak, dipped = (s * d.c[:12]).max(), False
    for i in range(12, 42):
        p = s * d.c[i]; back = (peak - p) / (peak - s * d.o[0])
        if back > .7: return None
        if dipped and p > s * d.o[i] and p > s * d.c[i - 1]: return i, s, d.o[0]
        dipped |= back >= .3; peak = max(peak, p)
        if peak == p: dipped = False
    return None


def midday_breakout(d, x):
    hi, lo = d.h[24:48].max(), d.l[24:48].min()
    if hi - lo > x * d.adr: return None
    r = break_of(d, hi, lo, 48, 65); return r and (*r, lo if r[1] > 0 else hi)


def late_day_breakout(d, a):
    for i in range(a, 72):
        s = 1 if d.c[i] > d.h[:i].max() else -1 if d.c[i] < d.l[:i].min() else 0
        if s: return i, s, d.c[i] - s * .2 * d.adr
    return None


def last_half_hour(d, x):
    m = d.c[5] - d.pc; return None if abs(m) < x * d.adr or m == 0 else (71, int(np.sign(m)), None)


def vwap_turn(d, n):
    w = np.cumsum((d.h + d.l + d.c) / 3 * d.v) / np.maximum(np.cumsum(d.v), 1); e = np.sign(d.c - w); k = e[12 - n:12]
    if not (abs(k.sum()) == n): return None
    s = -int(k[0]); i = first(e[12:54] == s, 12); return i and (i, s, d.l[:i + 1].min() if s > 0 else d.h[:i + 1].max())


def big_move_fade(d, x):
    far = 0
    for i in range(6, 54):
        m = (d.c[i] - d.o[0]) / d.adr
        if abs(m) >= x: far = int(np.sign(m))
        if far and far * (d.c[i] - d.c[i - 1]) < 0: return i, -far, d.h[:i + 1].max() if far > 0 else d.l[:i + 1].min()
    return None


def prior_day_break(d, b):
    if not d.pl <= d.o[0] <= d.ph: return None
    r = break_of(d, d.ph, d.pl, 2, b); return r and (*r, d.c[r[0]] - r[1] * .3 * d.adr)


SETUPS = {"opening range breakout": (opening_range, (1, 3, 6)), "failed opening range": (failed_opening_range, (1, 3, 6)), "gap and go": (gap_and_go, (.16, .25, .5)), "gap fade": (gap_fade, (.16, .25, .5)), "morning move, buy the dip": (morning_move_dip, (.2, .3, .5)),
          "midday range breakout": (midday_breakout, (.25, .35, .5)), "late day breakout": (late_day_breakout, (54, 60, 66)), "last half hour": (last_half_hour, (0, .25, .5)), "VWAP turn": (vwap_turn, (3, 6, 12)), "big move fade": (big_move_fade, (.6, .8, 1.)), "prior day high / low": (prior_day_break, (17, 29, 53))}


def study(t):
    fill_gaps(t); import ticker_switch_lab as lab
    g = lab.load(t, full_only=False); q = lab.load("QQQ"); k = pd.DataFrame({d: (x.High.max(), x.Low.min(), x.Close.iloc[-1]) for d, x in g.items()}, index=["h", "l", "c"]).T.sort_index(); adr = (k.h - k.l).rolling(20).mean().shift(1); p = k.shift(1); rows = []
    for day, x in g.items():
        if len(x) != 78 or day < pd.Timestamp("2020-01-01") or not adr[day] > 0: continue
        d = Day(x, adr[day], p.c[day], p.h[day], p.l[day]); mk = q.get(day)
        for nm, (f, par) in SETUPS.items():
            for j, v in enumerate(par):
                r = f(d, v)
                if not r: continue
                b, s, stop = r; e = None if stop is None else first(s * (d.c[b + 1:] - stop) < 0, b + 1); e = 77 if e is None else e
                rows.append((t, day, nm, j, s, b, e, s * (d.c[e] / d.c[b] - 1) * 1e4 - COST, s * np.sign(mk.Close.values[b] / mk.Open.values[0] - 1) if mk is not None else 0))
    return pd.DataFrame(rows, columns="ticker day setup set side bar out pnl qqq".split())


def rng_of(k, rng):
    m = k.groupby(k.day.dt.to_period("M")).pnl.agg(["sum", "size"]).values; u = m[rng.integers(0, len(m), (2000, len(m)))].sum(1); u = u[:, 0] / u[:, 1]; return f"{np.percentile(u, 5):+.0f} to {np.percentile(u, 95):+.0f}"


def main():
    pd.set_option("display.width", 230, "display.max_rows", 300, "display.max_columns", 40); rng = np.random.default_rng(2)
    with ProcessPoolExecutor(5) as p: X = pd.concat(list(p.map(study, TICKERS)), ignore_index=True)
    X["y"] = X.day.dt.year; A = X[X.set == 1].copy(); A["way"] = np.where(A.side > 0, "buy", "short")
    def tab(Z, by):
        out = []
        for key, g in Z.groupby(by, sort=False):
            r = dict(zip(by, key if isinstance(key, tuple) else (key,)))
            for n, (a, b) in PERIODS.items(): k = g[(g.y >= a) & (g.y <= b)]; r.update({f"n {n}": len(k), f"$ {n}": k.pnl.mean(), f"range {n}": rng_of(k, rng), f"tickers up {n}": (k.groupby("ticker").pnl.sum() > 0).sum()})
            r["years up"] = (g.groupby("y").pnl.sum() > 0).sum(); out.append(r)
        return pd.DataFrame(out).round(1)
    print("=== setups, buy and short together: $ a trade after 7 bps"); print(tab(A, ["setup"]).to_string(index=False)); print("\n=== buy and short"); B = tab(A, ["setup", "way"]); print(B.to_string(index=False))
    print("\n=== by year, $ a trade"); print(A.groupby(["setup", "way", "y"]).pnl.mean().unstack().round(0).to_string())
    print("\n=== does the setting matter: $ a trade, 2020-24 / 2025 / 2026 for the three settings"); X["p"] = np.where(X.y <= 2024, "2020-24", X.y.astype(str)); print(X.groupby(["setup", "p", "set"]).pnl.mean().unstack([1, 2]).round(1).to_string())
    print("\n=== with QQQ the same way since the open at the entry, or against it"); print(A[A.qqq != 0].groupby(["setup", "qqq", "p" if "p" in A else "y"]).pnl.mean().unstack().round(0).to_string() if "p" in A else A.assign(p=np.where(A.y <= 2024, "2020-24", A.y.astype(str)), qqq=np.where(A.qqq > 0, "with", "against")).groupby(["setup", "qqq", "p"]).pnl.agg("mean").unstack().round(1).to_string())
    Q = A[A.qqq != 0]; w = Q.qqq > 0; g = pd.DataFrame(dict(a=Q.pnl.where(w, 0), na=w, b=Q.pnl.where(~w, 0), nb=~w)).groupby(Q.day.dt.to_period("M")).sum().values.astype(float); u = g[rng.integers(0, len(g), (3000, len(g)))].sum(1); d = u[:, 0] / u[:, 1] - u[:, 2] / u[:, 3]; dif = lambda k: k[k.qqq > 0].pnl.mean() - k[k.qqq < 0].pnl.mean()
    print("all setups together, $ a trade by year:"); print(Q.assign(w=np.where(w, "with", "against")).groupby(["w", "y"]).pnl.mean().unstack().round(1).to_string()); print(f"with less against {dif(Q):+.1f}, range {np.percentile(d, 5):+.0f} to {np.percentile(d, 95):+.0f}, tickers where with is better {(Q.groupby('ticker').apply(dif) > 0).sum()}")
    # picking setups by their past
    print("\n=== picked by the past: $ a trade the next year"); G = A.groupby(["ticker", "setup", "way", "y"]).pnl.agg(["sum", "size", "std"]).reset_index(); G["t"] = G["sum"] / G["size"] / (G["std"] / np.sqrt(G["size"])); rows = []
    for y in range(2020, 2026):
        a, b = G[(G.y == y) & (G["size"] >= 10)], G[G.y == y + 1]; key = ["ticker", "setup", "way"]; top = a.sort_values("t", ascending=False).groupby("ticker").head(3); n1 = top[key].merge(b, on=key); n0 = a[key].merge(b, on=key)
        T = A[A.y <= y].groupby(["setup", "way"]).pnl.agg(["mean", "std", "size"]); T["t"] = T["mean"] / T["std"] * np.sqrt(T["size"]); best = T.t.nlargest(3).index; nx = A[A.y == y + 1].set_index(["setup", "way"]).pnl; m = a.merge(b, on=key)
        rows.append(dict(picked=y, own_3_before=top["sum"].sum() / top["size"].sum(), own_3_next=n1["sum"].sum() / n1["size"].sum(), all_next=n0["sum"].sum() / n0["size"].sum(), rank_corr=m.t_x.rank().corr(m.t_y.rank()), shared_3_next=nx[nx.index.isin(best)].mean(), shared=" + ".join(f"{s} {w}" for s, w in best)))
    print(pd.DataFrame(rows).round(2).to_string(index=False)); S = A.groupby(["setup", "way", "y"]).pnl.mean().unstack(); print("rank correlation of the 22 setups, year to next:", {int(y): round(S[y].rank().corr(S[y + 1].rank()), 2) for y in range(2020, 2026)}, "2020-24 against 2025-26:", round(A[A.y <= 2024].groupby(["setup", "way"]).pnl.mean().rank().corr(A[A.y > 2024].groupby(["setup", "way"]).pnl.mean().rank()), 2))
    X.to_csv("logs/stock_pattern_20261212/setup_families.csv", index=False); print("\nexamples to check by hand:"); print(A[(A.ticker == "NVDA") & (A.day == "2026-11-18")].to_string(index=False))


if __name__ == "__main__":
    main()
