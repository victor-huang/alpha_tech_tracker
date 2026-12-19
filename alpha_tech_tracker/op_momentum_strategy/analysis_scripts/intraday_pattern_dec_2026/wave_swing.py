"""Intraday range + up/down waves for a few tickers, and causal rules that try to enter near a wave's start and
exit near its end.  Find rules on 2026 H1, check on 2026 H2 (Jul 1 - Dec 11) and 2025.

Waves (hindsight): zigzag on 5-min closes with reversal ZZ x ADR; "big wave" >= 0.8 ADR and >= 30 min.
ADR = mean (high - low) of the prior 20 sessions (split-adjusted via sndk_patterns.load).
Rules: entry signal at a 5-min close (filled at that close), one position, an opposite signal reverses,
no entry after 15:00, flat at 16:00.  Cost COST_RT bps round trip (default 10).
usage: wave_swing.py [TICKERS...]
"""
import os
import sys

import numpy as np
import pandas as pd

import sndk_patterns as sp
from wave_catch import zigzag

COST_RT = float(os.environ.get("COST_RT", "10"))
ZZ, BIG = 0.4, 0.8
LAST_ENTRY = 65
TICKERS = sys.argv[1:] or ["SNDK", "MRNA", "SPOT", "CRWV", "AMD"]


def period(day):
    if day.year == 2025:
        return "2025"
    return "26H1 find" if day.month <= 6 else "26H2 check"


# ---------------------------------------------------------------- signals (known at the bar's close)
def signals(o, h, l, c, v, a):
    n = len(c)
    vwap = np.cumsum((h + l + c) / 3 * v) / np.maximum(np.cumsum(v), 1)
    out = {}
    s = np.zeros(n); s[0] = np.sign(c[0] - o[0]); out["drive"] = s
    for k, lab in [(3, "orb15"), (6, "orb30")]:
        s = np.zeros(n); hi, lo = h[:k].max(), l[:k].min(); up = dn = False
        for b in range(k, LAST_ENTRY + 1):
            if not up and c[b] > hi:
                s[b], up = 1, True
            elif not dn and c[b] < lo:
                s[b], dn = -1, True
        out[lab] = s
    for r in (0.2, 0.3, 0.4, 0.5):  # causal zigzag: a reversal of r ADR from the running extreme starts a wave
        s = np.zeros(n); d, ext, thr = 0, o[0], r * a; hi = lo = o[0]
        for b in range(n):
            if d == 0:
                hi, lo = max(hi, c[b]), min(lo, c[b])
                if c[b] - lo >= thr:
                    d, ext = 1, c[b]; s[b] = 1
                elif hi - c[b] >= thr:
                    d, ext = -1, c[b]; s[b] = -1
            elif d * (c[b] - ext) > 0:
                ext = c[b]
            elif d * (ext - c[b]) >= thr:
                d, ext = -d, c[b]; s[b] = d
        s[LAST_ENTRY + 1:] = 0
        out[f"zz{r}"] = s
    s = np.zeros(n)  # VWAP cross with 2-bar momentum, from 10:00
    for b in range(6, LAST_ENTRY + 1):
        x = np.sign(c[b] - vwap[b])
        if x != 0 and np.sign(c[b - 1] - vwap[b - 1]) != x and np.sign(c[b] - c[b - 2]) == x:
            s[b] = x
    out["vwap"] = s
    s = np.zeros(n); up = dn = False  # first new day high / low after 10:30
    for b in range(12, LAST_ENTRY + 1):
        if not up and c[b] > h[:b].max():
            s[b], up = 1, True
        elif not dn and c[b] < l[:b].min():
            s[b], dn = -1, True
    out["newhl"] = s
    s = np.zeros(n)  # pullback in the day's trend: day >= 0.5 ADR from open, pulled back >= 0.25 ADR, resumes
    for b in range(6, LAST_ENTRY + 1):
        for d in (1, -1):
            ext = h[:b].max() if d > 0 else l[:b].min()
            if d * (ext - o[0]) >= 0.5 * a and d * (ext - c[b - 1]) >= 0.25 * a and d * (c[b] - vwap[b]) > 0 \
                    and d * (c[b] - (h[b - 1] if d > 0 else l[b - 1])) > 0:
                s[b] = d
    out["pullback"] = s
    return out


EXITS = {  # (stop ADR, trail giveback ADR or None, target ADR or None)
    "eod": (0.3, None, None), "eod-wide": (0.6, None, None),
    "trail.25": (0.3, 0.25, None), "trail.4": (0.3, 0.4, None), "trail.6": (0.4, 0.6, None),
    "tgt.5": (0.3, None, 0.5), "tgt1": (0.4, None, 1.0), "sar": (None, None, None),
}


def simulate(c, sig, a, ex):
    stop, trail, tgt = EXITS[ex]
    trades, pos = [], np.zeros(len(c))
    cur = None
    n = len(c)
    for b in range(n):
        if cur is not None:
            b_in, d, best = cur
            g = d * (c[b] - c[b_in]); best = max(best, g); cur = (b_in, d, best)
            out = b == n - 1
            out |= stop is not None and g <= -stop * a
            out |= trail is not None and best > 0 and g <= best - trail * a
            out |= tgt is not None and g >= tgt * a
            rev = sig[b] == -d
            if out or rev:
                trades.append((b_in, b, d)); pos[b_in:b] = d; cur = None
                if rev and b <= LAST_ENTRY:
                    cur = (b, -d, 0.0)
                continue
        elif sig[b] != 0 and b <= LAST_ENTRY:
            cur = (b, int(sig[b]), 0.0)
    return trades, pos


def main():
    stats, trades, waves = [], [], []
    for t in TICKERS:
        days, bars = sp.load(t)
        O, H, L, C, V = (bars[:, k] for k in range(5))
        rng = H.max(1) - L.min(1)
        adr = pd.Series(rng).rolling(20).mean().shift(1).values
        for i in np.flatnonzero((days >= np.datetime64("2025-01-01")) & ~np.isnan(adr)):
            day = pd.Timestamp(days[i]); p = period(day); a = adr[i]
            o, h, l, c, v = O[i], H[i], L[i], C[i], V[i]
            if np.isnan(c).any() or a <= 0:
                continue
            allw = zigzag(c, ZZ * a)
            big = [(s, e, d) for s, e, d in allw if abs(c[e] - c[s]) >= BIG * a and e - s >= 6]
            stats.append(dict(ticker=t, day=day, period=p, range_pct=rng[i] / o[0] * 100, adr_pct=a / o[0] * 100,
                              oc_pct=(c[-1] / o[0] - 1) * 100, n_waves=len(allw), n_big=len(big),
                              wave_sum_adr=sum(abs(c[e] - c[s]) for s, e, _ in allw) / a,
                              biggest_adr=max([abs(c[e] - c[s]) for s, e, _ in allw], default=0) / a))
            for s, e, d in big:
                waves.append(dict(ticker=t, day=day, period=p, s=s, e=e, dir=d, size_adr=abs(c[e] - c[s]) / a,
                                  pct=d * (c[e] / c[s] - 1) * 100, mins=(e - s) * 5))
            dc = np.diff(c)
            for sname, sig in signals(o, h, l, c, v, a).items():
                for ex in EXITS:
                    if sname == "drive" and ex == "sar":
                        continue
                    tr, pos = simulate(c, sig, a, ex)
                    rule = f"{sname}/{ex}"
                    for b_in, b_out, d in tr:
                        trades.append((t, day, p, rule, b_in, b_out, d, d * (c[b_out] / c[b_in] - 1) * 1e4 - COST_RT))
                    for s, e, d in big:
                        cap = (pos[s:e] * d * dc[s:e]).sum() / abs(c[e] - c[s])
                        ins = [b for b in range(s, e) if pos[b] == d]
                        waves.append(dict(ticker=t, day=day, period=p, rule=rule, s=s, e=e, dir=d, capture=cap,
                                          entry_frac=(d * (c[ins[0]] - c[s]) / abs(c[e] - c[s])) if ins else np.nan))
    st = pd.DataFrame(stats)
    tr = pd.DataFrame(trades, columns=["ticker", "day", "period", "rule", "b_in", "b_out", "dir", "bps"])
    wv = pd.DataFrame(waves)
    out = os.getcwd()
    st.to_pickle(f"{out}/wave_swing_stats.pkl"); tr.to_pickle(f"{out}/wave_swing_trades.pkl"); wv.to_pickle(f"{out}/wave_swing_waves.pkl")
    report(st, tr, wv)


def hm(b):
    m = 9 * 60 + 35 + 5 * b
    return f"{m // 60:02d}:{m % 60:02d}"


def report(st, tr, wv):
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
    P = ["26H1 find", "26H2 check", "2025"]
    print("=== 1. intraday range and waves, 2026 (zigzag 0.4 ADR; big wave >= 0.8 ADR & >= 30 min)")
    s26 = st[st.day.dt.year == 2026]
    g = s26.groupby("ticker").agg(sessions=("day", "size"), range_pct=("range_pct", "mean"), adr_pct=("adr_pct", "mean"),
                                  abs_oc_pct=("oc_pct", lambda x: x.abs().mean()), waves_day=("n_waves", "mean"),
                                  big_day=("n_big", "mean"), wave_sum_adr=("wave_sum_adr", "mean"), biggest_adr=("biggest_adr", "mean"))
    print(g.round(2).to_string())
    w = wv[wv.rule.isna() & (wv.day.dt.year == 2026)].copy()
    w["start"] = pd.cut(w.s * 5, [-1, 29, 89, 209, 400], labels=["09:30-10:00", "10:00-11:00", "11:00-13:00", "13:00-16:00"])
    print("\nbig waves 2026: size, duration, where they start (share of big waves)")
    a = w.groupby("ticker").agg(n=("s", "size"), size_adr=("size_adr", "mean"), pct=("pct", "mean"), mins=("mins", "mean"),
                                up=("dir", lambda x: (x > 0).mean()))
    b = pd.crosstab(w.ticker, w.start, normalize="index")
    print(a.join(b).round(2).to_string())

    print(f"\n=== 2. rules (cost {COST_RT:g} bps RT). bps_day = P&L per session in bps of a 1x position; t over sessions")
    nd = tr.groupby(["ticker", "period"]).day.nunique()
    rows = []
    for (rule, tk, p), g in tr.groupby(["rule", "ticker", "period"]):
        rows.append(dict(rule=rule, ticker=tk, period=p, bps_day=g.bps.sum() / nd[(tk, p)], n=len(g)))
    r = pd.DataFrame(rows)
    pv = r.pivot_table(index=["rule", "ticker"], columns="period", values="bps_day").reindex(columns=P).fillna(0)
    # pooled across the 5 tickers (equal weight)
    pool = pv.groupby(level="rule").mean()
    cap = wv[wv.rule.notna()].groupby(["rule", "period"]).agg(capture=("capture", "mean"), entry=("entry_frac", "median")).unstack()
    pool = pool.join(cap[("capture", "26H1 find")].rename("cap_find")).join(cap[("capture", "26H2 check")].rename("cap_check")) \
        .join(cap[("entry", "26H1 find")].rename("entry_frac_find"))
    pool["tickers_up_find"] = (pv["26H1 find"] > 0).groupby(level="rule").sum()
    pool["tickers_up_check"] = (pv["26H2 check"] > 0).groupby(level="rule").sum()
    pool = pool.sort_values("26H1 find", ascending=False)
    print("\npooled (avg of 5 tickers), sorted by the 26H1 find period; cap = share of big waves captured; "
          "entry_frac = how far into the wave the entry came (median)")
    print(pool.round(2).to_string())
    top = pool.index[:8]
    print("\ntop 8 by find period -> check period rank among", len(pool), "rules:",
          {k: int(pool["26H2 check"].rank(ascending=False)[k]) for k in top})
    print("rank corr find vs check: %.2f ; find vs 2025: %.2f" % (pool["26H1 find"].rank().corr(pool["26H2 check"].rank()),
                                                                pool["26H1 find"].rank().corr(pool["2025"].rank())))
    print("\nper ticker: best rule in the find period and what it did later")
    for tk in TICKERS:
        x = pv.xs(tk, level="ticker").sort_values("26H1 find", ascending=False)
        best = x.index[0]
        print(f"  {tk:5s} best {best:18s} find {x.iloc[0]['26H1 find']:+7.1f}  check {x.iloc[0]['26H2 check']:+7.1f}  2025 {x.iloc[0]['2025']:+7.1f}"
              f"  | its check rank {int(x['26H2 check'].rank(ascending=False)[best])}/{len(x)}"
              f"  | drive/eod: {x.loc['drive/eod'].round(1).tolist()}")
    pv.to_csv(os.path.join(os.getcwd(), "wave_swing_rules.csv"))


if __name__ == "__main__":
    main()
