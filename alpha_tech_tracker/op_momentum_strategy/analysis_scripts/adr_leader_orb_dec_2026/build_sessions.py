"""Session table for the leader day-trading study (2026-12-19).
One row per ticker-session (bars_v2 5-min, split-adjusted with AUTO_SPLITS), all features known before / at the entry
time, and outcomes for long/short entries at fixed times (bar closes 09:35=0, 09:45=2, 10:00=5, 10:30=11), each held to
the close with no stop / 0.3 ADR / 0.5 ADR stop on a 5-min close.  Gross bps (cost applied later).
out: sessions.pkl"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

HERE = os.environ.get("LEADERS_DIR", "/Users/victorhuang/work/alpha_tech_tracker/logs/stock_pattern_20261212/leaders_dt")
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("BARS_DIR", os.path.join(os.path.dirname(HERE), "bars_v2"))
os.environ["AUTO_SPLITS"] = "1"
import sndk_patterns as sp  # noqa

ENTRIES = {"e0935": 0, "e0945": 2, "e1000": 5, "e1030": 11}
STOPS = {"ns": None, "s3": 0.3, "s5": 0.5}


def outcome(C, k, d, a, stop):
    P = C[:, k]
    path = d * (C[:, k + 1:] - P[:, None])
    out = d * (C[:, -1] / P - 1) * 1e4
    if stop is None:
        return out
    hit = path <= -stop * a[:, None]
    any_hit = hit.any(1)
    j = hit.argmax(1) + k + 1
    ex = C[np.arange(len(C)), j]
    return np.where(any_hit, d * (ex / P - 1) * 1e4, out)


def roll_mean(x, n, minp=None):
    return pd.Series(x).rolling(n, min_periods=minp or n).mean().values


def one(t):
    try:
        z = np.load(f"{os.environ['BARS_DIR']}/{t}.npz")
        first, nb = z["first"], z["nbars"]
        days, bars = sp.load(t)
    except Exception as e:
        return None
    if len(days) < 30:
        return None
    O, H, L, C, V = (bars[:, i] for i in range(5))
    dO, dH, dL, dC = O[:, 0], H.max(1), L.min(1), C[:, -1]
    dV = V.sum(1)
    pc = np.r_[np.nan, dC[:-1]]
    dgap = np.r_[99, np.diff(days).astype("timedelta64[D]").astype(int)]
    pc[dgap > 6] = np.nan  # data hole
    rng = (dH - dL) / dC
    adr_pct = np.r_[np.nan, roll_mean(rng, 20)[:-1]]
    adr = adr_pct * pc
    lc = np.log(dC)
    def ret(n):
        r = np.full(len(dC), np.nan)
        r[n + 1:] = lc[n:-1] - lc[:-n - 1]
        return r
    ma = {n: np.r_[np.nan, roll_mean(dC, n, int(n * 0.8))[:-1]] for n in (20, 50, 200)}
    dv20 = np.r_[np.nan, roll_mean(dC * dV, 20, 10)[:-1]]
    v30 = V[:, :6].sum(1)
    v30a = np.r_[np.nan, roll_mean(v30, 20, 10)[:-1]]
    v0a = np.r_[np.nan, roll_mean(V[:, 0], 20, 10)[:-1]]
    f = dict(day=days, adr_pct=adr_pct, gap=(dO - pc) / adr, gap_pct=(dO / pc - 1) * 100,
             m0=(C[:, 0] - dO) / adr, m15=(C[:, 2] - dO) / adr, m30=(C[:, 5] - dO) / adr, m60=(C[:, 11] - dO) / adr,
             r0=(C[:, 0] - L[:, 0]) / np.maximum(H[:, 0] - L[:, 0], 1e-9), or0=(H[:, 0] - L[:, 0]) / adr,
             v30r=v30 / v30a, v0r=V[:, 0] / v0a, dv20=dv20,
             pma20=pc / ma[20] - 1, pma50=pc / ma[50] - 1, pma200=pc / ma[200] - 1,
             r1=ret(1), r5=ret(5), r21=ret(21), r63=ret(63), r126=ret(126), r252=ret(252),
             o2c=(dC / dO - 1) * 1e4, c2c=(dC / pc - 1) * 1e4, rng=rng,
             valid=first & (nb >= 60) & ~np.isnan(adr) & (dgap <= 6))
    # high of day so far / vwap at 10:00
    tp = (H + L + C) / 3
    cv = np.cumsum(V, 1)
    vw = np.cumsum(tp * V, 1) / np.maximum(cv, 1)
    f["vw10"] = (C[:, 5] - vw[:, 5]) / adr
    f["pos10"] = (C[:, 5] - L[:, :6].min(1)) / np.maximum(H[:, :6].max(1) - L[:, :6].min(1), 1e-9)
    a = adr
    for en, k in ENTRIES.items():
        for d, dn in ((1, "L"), (-1, "S")):
            for sn, s in STOPS.items():
                f[f"{en}_{dn}_{sn}"] = outcome(C, k, d, a, s).astype(np.float32)
    df = pd.DataFrame(f)
    df.insert(0, "ticker", t)
    df = df[df.valid].drop(columns="valid")
    for c in df.columns:
        if df[c].dtype == np.float64:
            df[c] = df[c].astype(np.float32)
    return df


if __name__ == "__main__":
    tick = sorted(x[:-4] for x in os.listdir(os.environ["BARS_DIR"]) if x.endswith(".npz"))
    with ProcessPoolExecutor(12) as ex:
        parts = [p for p in ex.map(one, tick, chunksize=8) if p is not None]
    df = pd.concat(parts, ignore_index=True)
    df["day"] = pd.to_datetime(df["day"])
    df.to_pickle(os.path.join(HERE, "sessions.pkl"))
    print(df.shape, df.ticker.nunique(), df.day.min(), df.day.max())
