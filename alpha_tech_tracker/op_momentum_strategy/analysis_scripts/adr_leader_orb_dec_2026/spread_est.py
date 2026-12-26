"""Abdi-Ranaldo (2017) effective spread estimate per ticker-session from 5-min bars (bps), for every row of orb_x.pkl.
s^2 = 4 E[(c_t - eta_t)(c_t - eta_t+1)], eta = log mid-range of the bar.  out: spread.pkl (ticker, day, spr_bps, spr20)"""
import os, sys
import numpy as np, pandas as pd
HERE = os.environ.get("LEADERS_DIR", "/Users/victorhuang/work/alpha_tech_tracker/logs/stock_pattern_20261212/leaders_dt"); sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("BARS_DIR", os.path.join(os.path.dirname(HERE), "bars_v2")); os.environ["AUTO_SPLITS"] = "1"
import sndk_patterns as sp
def one(t):
    try:
        days, bars = sp.load(t)
    except Exception:
        return None
    h, l, c = np.log(bars[:, 1]), np.log(bars[:, 2]), np.log(bars[:, 3])
    eta = (h + l) / 2
    v = bars[:, 4] > 0
    prod = (c[:, :-1] - eta[:, :-1]) * (c[:, :-1] - eta[:, 1:])
    ok = v[:, :-1] & v[:, 1:]
    m = np.where(ok, prod, np.nan)
    e = np.nanmean(m, 1)
    spr = np.sqrt(np.maximum(4 * e, 0)) * 1e4
    s = pd.Series(spr)
    prior = s.rolling(20, min_periods=10).median().shift(1)  # known before the session
    return pd.DataFrame({"ticker": t, "day": pd.to_datetime(days), "spr": spr, "spr20": prior.values})
if __name__ == "__main__":
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    x = pd.read_pickle("orb_x.pkl")
    tick = sorted(x.ticker.unique())
    with ProcessPoolExecutor(12, mp_context=mp.get_context("fork")) as ex:
        parts = [p for p in ex.map(one, tick, chunksize=8) if p is not None]
    d = pd.concat(parts); d.to_pickle("spread.pkl")
    y = x.merge(d, on=["ticker", "day"])
    y["adrb"] = pd.cut(y.adr_pct * 100, [0, 2, 3, 4, 6, 8, 100])
    print(y.groupby("adrb").spr20.describe().round(1))
    print(y.groupby("year").spr20.median().round(1))
