"""Last-half-hour momentum (Gao-Han-Li-Zhou): at 15:30 (bar 71 close) go in the direction of the open->15:30 move (or the
first 30 min / the 15:00-15:30 move), exit at 15:55 close.  On the ADR top-10 picks and on all universe names by ADR decile."""
import os, sys
import numpy as np, pandas as pd
import lib
sys.path.insert(0, ".."); os.environ.setdefault("BARS_DIR", "../bars_v2"); os.environ["AUTO_SPLITS"] = "1"
import sndk_patterns as sp
def one(args):
    t, days = args
    try:
        dd, bars = sp.load(t)
    except Exception:
        return []
    idx = {v: i for i, v in enumerate(dd.astype("datetime64[D]"))}
    out = []
    for day in days:
        i = idx.get(np.datetime64(day, "D"))
        if i is None: continue
        o, c = bars[i, 0], bars[i, 3]
        last = (c[-1] / c[71] - 1) * 1e4
        out.append((t, day, np.sign(c[71] - o[0]), np.sign(c[5] - o[0]), np.sign(c[71] - c[65]), last, (c[71] / o[0] - 1) * 1e4))
    return out
if __name__ == "__main__":
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    s = lib.sessions()
    u = pd.read_pickle("universe.pkl").drop_duplicates(["month", "ticker"])
    x = s.merge(u[["month", "ticker"]], on=["month", "ticker"]); x = x[(x.dv20 > 50e6) & (x.year >= 2017)]
    jobs = [(t, list(g.day.values)) for t, g in x.groupby("ticker")]
    with ProcessPoolExecutor(12, mp_context=mp.get_context("fork")) as ex:
        r = pd.DataFrame([z for part in ex.map(one, jobs, chunksize=4) for z in part], columns=["ticker", "day", "d_day", "d_30", "d_lasthalf", "last", "move"])
    r = r.merge(x[["ticker", "day", "year", "adr_pct", "month"]], on=["ticker", "day"])
    r.to_pickle("lasthalf.pkl")
    r["adrq"] = r.groupby("day").adr_pct.rank(pct=True).mul(10).clip(upper=9.99).astype(int)
    for k in ("d_day", "d_30", "d_lasthalf"):
        r["g_" + k] = r[k] * r["last"]
    print("gross bps of last 30 min in the signal's direction, by universe ADR decile (all years):")
    print(r.groupby("adrq")[["g_d_day", "g_d_30", "g_d_lasthalf"]].mean().round(1).T.to_string())
    print("\ntop ADR decile by year:"); print(r[r.adrq == 9].groupby("year")[["g_d_day", "g_d_30", "g_d_lasthalf"]].mean().round(1).T.to_string())
    big = r[(r.adrq == 9) & (r.move.abs() > 2 * 1e4 * r.adr_pct * 0.5)]
    print("\ntop decile, |open->15:30| > 0.5 ADR, by year:"); print(big.groupby("year").g_d_day.agg(["mean", "size"]).round(1).T.to_string())
