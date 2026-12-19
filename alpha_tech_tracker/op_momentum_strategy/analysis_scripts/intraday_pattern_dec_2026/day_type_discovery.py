"""Where the day-trade money is in 2026 for SNDK MRNA SPOT CRWV AMD, and what is known early that tells the day type.

A. Hindsight day types (regular session): trend up / trend down (|close-open| >= 0.5 day range, close in the outer 25%
   of the range on that side), reversal (first hour moved >= 0.4 ADR one way, close on the other side of the open),
   range (the rest). Best single long and short trade of the day (max run-up / run-down between two 5-min closes).
B. Early features (scale-free, known at the decision bar): gap, prior-day return, daily MA20 distance (signed), 10-day
   return, first-bar size / volume, first-30-min net move / range / volume / close location.
   Trades: at 09:35 follow the first bar (drive); at 10:00 follow or fade the 09:30-10:00 move. Stop 0.3 ADR (close
   basis), else exit at the close. 10 bps RT, $10k a trade.
   One feature at a time, terciles cut on 26H1 pooled over the tickers; a bucket counts only if positive in 26H1, 26H2
   and 2025 with >= 25 trades each.
usage: [TAG=_set2] [START=2020-01-01] day_type_discovery.py [TICKERS...]  (TAG suffixes the .pkl)
"""
import os
import sys

import numpy as np
import pandas as pd

import sndk_patterns as sp
from drive_fallback import ride

TICKERS = sys.argv[1:] or ["SNDK", "MRNA", "SPOT", "CRWV", "AMD"]
COST = 10.0
P = ["26H1 find", "26H2 check", "2025"]


START = os.environ.get("START", "2025-01-01")


def period(day):
    if day.year < 2026:
        return str(day.year)
    return "26H1 find" if day.month <= 6 else "26H2 check"


def best_trades(c):
    run_min, run_max, best_l, best_s, bl, bs = c[0], c[0], 0.0, 0.0, (0, 0), (0, 0)
    imin = imax = 0
    for b in range(1, len(c)):
        if c[b] - run_min > best_l:
            best_l, bl = c[b] - run_min, (imin, b)
        if run_max - c[b] > best_s:
            best_s, bs = run_max - c[b], (imax, b)
        if c[b] < run_min:
            run_min, imin = c[b], b
        if c[b] > run_max:
            run_max, imax = c[b], b
    return best_l, bl, best_s, bs


rows = []
for t in TICKERS:
    days, bars = sp.load(t)
    O, H, L, C, V = (bars[:, k] for k in range(5))
    dh, dl, dc, do = H.max(1), L.min(1), C[:, -1], O[:, 0]
    adr = pd.Series(dh - dl).rolling(20).mean().shift(1).values
    ma20 = pd.Series(dc).rolling(20).mean().shift(1).values
    v30 = V[:, :6].sum(1); v1 = V[:, 0]
    v30_avg = pd.Series(v30).rolling(20).mean().shift(1).values
    v1_avg = pd.Series(v1).rolling(20).mean().shift(1).values
    for i in np.flatnonzero((days >= np.datetime64(START)) & ~np.isnan(adr) & ~np.isnan(ma20)):
        o, h, l, c, a = O[i], H[i], L[i], C[i], adr[i]
        if np.isnan(c).any() or a <= 0 or i < 11:
            continue
        day = pd.Timestamp(days[i]); rng = h.max() - l.min()
        oc = c[-1] - o[0]
        loc = (c[-1] - l.min()) / rng if rng > 0 else 0.5
        h1 = c[11] - o[0]
        if abs(oc) >= 0.5 * rng and ((oc > 0 and loc >= 0.75) or (oc < 0 and loc <= 0.25)):
            dtype = "trend up" if oc > 0 else "trend down"
        elif abs(h1) >= 0.4 * a and np.sign(oc) == -np.sign(h1):
            dtype = "reversal"
        else:
            dtype = "range"
        bl_, (ls, le), bs_, (ss, se) = best_trades(c)
        d0 = int(np.sign(c[0] - o[0])); d30 = int(np.sign(c[5] - o[0]))
        r = dict(ticker=t, day=day, period=period(day), dtype=dtype, adr_pct=a / o[0] * 100,
                 best_long_adr=bl_ / a, best_short_adr=bs_ / a, best_long_start=ls, best_short_start=ss,
                 best_adr=max(bl_, bs_) / a, best_start=ls if bl_ >= bs_ else ss, best_dir=1 if bl_ >= bs_ else -1,
                 oc_adr=oc / a, drive_dir=d0, dir30=d30,
                 drive=(ride(c, 0, d0, a, None)[1] - COST) if d0 else np.nan,
                 follow30=(ride(c, 5, d30, a, None)[1] - COST) if d30 else np.nan,
                 fade30=(ride(c, 5, -d30, a, None)[1] - COST) if d30 else np.nan,
                 # features
                 gap_adr=(o[0] - dc[i - 1]) / a, prev_ret_adr=(dc[i - 1] - dc[i - 2]) / a,
                 ma20_dist_adr=(dc[i - 1] - ma20[i]) / a, ret10_adr=(dc[i - 1] - dc[i - 11]) / a,
                 bar1_adr=abs(c[0] - o[0]) / a, bar1_vol=v1[i] / v1_avg[i] if v1_avg[i] > 0 else np.nan,
                 m30_adr=abs(c[5] - o[0]) / a, r30_adr=(h[:6].max() - l[:6].min()) / a,
                 vol30=v30[i] / v30_avg[i] if v30_avg[i] > 0 else np.nan,
                 loc30=(c[5] - l[:6].min()) / (h[:6].max() - l[:6].min()) if h[:6].max() > l[:6].min() else 0.5)
        # direction-aligned versions: gap / prior day / daily trend measured in the trade's direction
        r["gap_with_drive"] = r["gap_adr"] * d0
        r["prev_with_drive"] = r["prev_ret_adr"] * d0
        r["ma20_with_drive"] = r["ma20_dist_adr"] * d0
        r["ret10_with_drive"] = r["ret10_adr"] * d0
        r["gap_with_30"] = r["gap_adr"] * d30
        r["ma20_with_30"] = r["ma20_dist_adr"] * d30
        r["ret10_with_30"] = r["ret10_adr"] * d30
        r["loc30_with_30"] = r["loc30"] if d30 > 0 else 1 - r["loc30"]
        rows.append(r)
df = pd.DataFrame(rows)
df.to_pickle(f"day_type_discovery{os.environ.get('TAG', '')}.pkl")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)

y = df[df.day.dt.year == 2026]
print("=== A. 2026 day types (share of sessions) and the drive's $ a trade on each")
print(pd.crosstab(y.ticker, y.dtype, normalize="index").round(2).join(
    y.pivot_table(index="ticker", columns="dtype", values="drive", aggfunc="mean").add_prefix("drive $ ").round(0)).to_string())
y = y.assign(best_pct=y.best_adr * y.adr_pct)
print("\nbest single trade of the day, 2026 (hindsight): size and when it started")
g = y.groupby("ticker").agg(best_adr=("best_adr", "median"), best_pct=("best_pct", "median"),
                            long_share=("best_dir", lambda s: (s > 0).mean()),
                            start_first30=("best_start", lambda s: (s < 6).mean()),
                            start_before11=("best_start", lambda s: (s < 18).mean()),
                            same_dir_as_drive=("best_dir", lambda s: (s == y.loc[s.index, "drive_dir"]).mean()),
                            same_dir_as_30=("best_dir", lambda s: (s == y.loc[s.index, "dir30"]).mean()))
print(g.round(2).to_string())

print("\n=== B. what is known early -> trade result by tercile ($ a trade on $10k)")
FEATS = {"drive": ["gap_with_drive", "prev_with_drive", "ma20_with_drive", "ret10_with_drive", "bar1_adr", "bar1_vol"],
         "follow30": ["m30_adr", "r30_adr", "vol30", "loc30_with_30", "gap_with_30", "ma20_with_30", "ret10_with_30"],
         "fade30": ["m30_adr", "r30_adr", "vol30", "loc30_with_30", "gap_with_30", "ma20_with_30", "ret10_with_30"]}
find = df[df.period == "26H1 find"]
keep = []
for trade, feats in FEATS.items():
    base = df.groupby("period")[trade].mean().reindex(P)
    print(f"\n-- {trade}: all days " + "  ".join(f"{p} {base[p]:+.1f}" for p in P))
    for f in feats:
        q1, q2 = find[f].quantile([1 / 3, 2 / 3])
        b = pd.cut(df[f], [-np.inf, q1, q2, np.inf], labels=[f"low <{q1:.2f}", "mid", f"high >{q2:.2f}"])
        tab = df.assign(b=b).pivot_table(index="b", columns="period", values=trade, aggfunc=["mean", "count"])
        m = tab["mean"].reindex(columns=P); n = tab["count"].reindex(columns=P)
        line = "  ".join(f"{k}: " + "/".join(f"{m.loc[k, p]:+.0f}" for p in P) for k in m.index)
        print(f"   {f:<18} {line}")
        for k in m.index:
            if (m.loc[k] > 0).all() and (n.loc[k] >= 25).all():
                keep.append((trade, f, k, *m.loc[k].round(1).tolist(), *n.loc[k].tolist()))
print("\nbuckets positive in all three periods (>= 25 trades each), pooled over the tickers:")
k = pd.DataFrame(keep, columns=["trade", "feature", "bucket"] + P + ["n " + p for p in P])
print(k.to_string(index=False) if len(k) else "  none")

print("\n=== C. those buckets by ticker ($ total, find / check / 2025)")
for _, r in k.iterrows():
    q1, q2 = find[r.feature].quantile([1 / 3, 2 / 3])
    b = pd.cut(df[r.feature], [-np.inf, q1, q2, np.inf], labels=[f"low <{q1:.2f}", "mid", f"high >{q2:.2f}"])
    s = df[b == r.bucket].pivot_table(index="ticker", columns="period", values=r.trade, aggfunc="sum").reindex(columns=P).round(0)
    a_ = df.pivot_table(index="ticker", columns="period", values=r.trade, aggfunc="sum").reindex(columns=P).round(0)
    print(f"\n{r.trade} | {r.feature} {r.bucket}\n" + s.add_suffix(" bucket").join(a_.add_suffix(" all")).to_string())
