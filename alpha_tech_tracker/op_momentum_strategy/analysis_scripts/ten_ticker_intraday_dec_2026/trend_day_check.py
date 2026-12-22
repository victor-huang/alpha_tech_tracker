"""Can big trend days be seen coming? Daily-chart / indicator features known before the open (and a few known by 10:00)
vs (a) whether the session is a big trend day and (b) its direction.
Trend day = |open -> close| >= 1 ADR and |open -> close| / range >= 0.6 (closes near one end). Non-gap = |gap| <= 0.5 ADR.
Daily bars are built from the full 78-bar sessions; every daily feature uses sessions before the day only (shift 1).
usage: trend_day_check.py TICKER   -> writes trend_feat_<T>.csv and prints the PLTR-style report"""
import os
import sys

os.environ.setdefault("LAB_START", "2020-01-01")
T = sys.argv[1].upper()
sys.argv = [sys.argv[0], T]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker/alpha_tech_tracker/op_momentum_strategy/analysis_scripts")
f, C, var = lab.build()
R = lab.RAW

# daily bars from every full session (before the price filter), for multi-day indicators
g, q = lab.load(T), lab.load("QQQ")
days = [d for d in sorted(g) if d in q]
D = pd.DataFrame({"o": [g[d].Open.values[0] for d in days], "h": [g[d].High.max() for d in days],
                  "l": [g[d].Low.min() for d in days], "c": [g[d].Close.values[-1] for d in days],
                  "v": [g[d].Volume.sum() for d in days], "qc": [q[d].Close.values[-1] for d in days],
                  "qo": [q[d].Open.values[0] for d in days]}, index=pd.to_datetime(days))
c, h, l, o = D.c, D.h, D.l, D.o
rng = h - l
adr = rng.rolling(20).mean()
tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(1)
dlt = c.diff(); up = dlt.clip(lower=0).ewm(alpha=1 / 14).mean(); dn = (-dlt.clip(upper=0)).ewm(alpha=1 / 14).mean()
ma20, ma50, ma200 = c.rolling(20).mean(), c.rolling(50).mean(), c.rolling(200).mean()
bbw = (4 * c.rolling(20).std()) / ma20
F = pd.DataFrame({
    "nr7": (rng <= rng.rolling(7).min()).astype(int),                     # yesterday the narrowest range of 7
    "inside": ((h < h.shift()) & (l > l.shift())).astype(int),            # yesterday an inside day
    "rng_adr": rng / adr,                                                 # yesterday's range vs ADR
    "adr5_20": rng.rolling(5).mean() / adr,                               # 5-day vs 20-day range (compression)
    "atr_pct": tr.rolling(14).mean() / c * 100,
    "bbw_pctl": bbw.rolling(120).rank(pct=True),                          # Bollinger width percentile (squeeze)
    "rsi14": 100 - 100 / (1 + up / dn),
    "ret5": (c / c.shift(5) - 1) * 100, "ret20": (c / c.shift(20) - 1) * 100,
    "d_ma20": (c - ma20) / adr, "d_ma50": (c - ma50) / adr, "above200": (c > ma200).astype(int),
    "prev_o2c": (c - o) / adr, "prev_pos": (c - l) / rng.replace(0, np.nan),
    "vol_r": D.v / D.v.rolling(20).mean(),
    "up_streak": np.sign(dlt).groupby((np.sign(dlt) != np.sign(dlt).shift()).cumsum()).cumcount() + 1,
    "q_ret1": (D.qc / D.qc.shift() - 1) * 100, "q_d_ma20": (D.qc / D.qc.rolling(20).mean() - 1) * 100,
    "q_rng5": ((D.qc / D.qo - 1).abs() * 100).rolling(5).mean(),
}).shift(1)                                                               # known before the open
F["up_streak"] = F["up_streak"] * np.sign(dlt.shift(1))                   # + = up days in a row, - = down days

# earnings reaction sessions (dates known in advance)
try:
    import earnings_calendar as ec
    react = ec.reaction_sessions(ec.load_releases(T), [d.date() for d in D.index])
except Exception as e:  # no calendar -> no flag
    print("earnings calendar unavailable:", e); react = set()

O, H, L, adr_s = R["O"], R["H"], R["L"], R["adr"]
o0 = O[:, 0]
day = pd.to_datetime(f.day.values)
X = F.reindex(day).reset_index(drop=True)
X["day"] = day
X["earn"] = [int(d.date() in react) for d in day]
X["gap"] = f.gap.values
X["absgap"] = np.abs(f.gap.values)
# known by 10:00
X["rv30"] = f.v30r.values if "v30r" in f else np.nan                     # 09:30-10:00 volume vs its 20-day average
X["or30_adr"] = (H[:, :6].max(1) - L[:, :6].min(1)) / adr_s
X["m10"] = (C[:, 5] - o0) / adr_s                                        # move to 10:00 in ADR
X["q10"] = (R["QC"][:, 5] / R["QO"] - 1) * 100
X["b1"] = (C[:, 0] - o0) / adr_s
# targets
o2c = (C[:, 77] - o0) / adr_s
day_rng = (H.max(1) - L.min(1)) / adr_s
X["o2c"] = o2c
X["eff"] = np.abs(o2c) / np.maximum(day_rng, 1e-9)
X["trend"] = ((np.abs(o2c) >= 1) & (X.eff >= 0.6)).astype(int)
X["dir"] = np.sign(o2c)
X["r1000"] = (C[:, 77] / C[:, 5] - 1) * 100                              # 10:00 -> close %
X["r0935"] = (C[:, 77] / C[:, 0] - 1) * 100
X["cost"] = f.cost.values if "cost" in f else 0.15
X["ticker"] = T
X.to_csv(f"trend_feat_{T}.csv", index=False)
print(f"{T}: {len(X)} sessions, trend days {X.trend.sum()} ({X.trend.mean():.0%}), non-gap trend days "
      f"{(X.trend & (X.absgap <= 0.5)).sum()}, earnings days {X.earn.sum()}")
