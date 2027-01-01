"""Stop-and-reverse on the chosen picks: first break as before; if stopped at the other side of the opening range, reverse
there (entry = that stop fill) with the stop back at the first breakout level; out at 15:55.  Gross bps of the 2nd leg."""
import os, sys
import numpy as np, pandas as pd
import lib
sys.path.insert(0, ".."); os.environ.setdefault("BARS_DIR", "../bars_v2"); os.environ["AUTO_SPLITS"] = "1"
import sndk_patterns as sp
from sim_orb2 import run_trade
def legs(x, last=65):
    o, h, l, c = x[0], x[1], x[2], x[3]
    hi, lo = h[0], l[0]
    for b in range(1, last + 1):
        up, dn = h[b] > hi, l[b] < lo
        if up and dn: return None
        if up or dn:
            d = 1 if up else -1; j = b; break
    else:
        return None
    E = max(o[j], hi) if d > 0 else min(o[j], lo); S = lo if d > 0 else hi
    for b in range(j, len(c)):
        if (d > 0 and l[b] <= S) or (d < 0 and h[b] >= S):
            if b >= last: return None
            E2 = S if b == j else (min(o[b], S) if d > 0 else max(o[b], S))
            S2 = hi if d > 0 else lo  # back at the first breakout level
            # second leg from bar b+1 on (pessimistic: no stop check inside bar b)
            X = run_trade(o, h, l, c, b + 1, E2, -d, S2) if b + 1 < len(c) else c[-1]
            return -d * (X / E2 - 1) * 1e4, abs(E2 - S2) / E2 * 1e4
    return None
def one(args):
    t, days = args
    dd, bars = sp.load(t); idx = {v: i for i, v in enumerate(dd.astype("datetime64[D]"))}
    out = []
    for day in days:
        i = idx.get(np.datetime64(day, "D"))
        r = legs(bars[i]) if i is not None else None
        if r: out.append((t, day, r[0], r[1]))
    return out
if __name__ == "__main__":
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    d = pd.read_pickle("system_N10_all_flat10.pkl")
    jobs = [(t, list(g.day.values)) for t, g in d.groupby("ticker")]
    with ProcessPoolExecutor(12, mp_context=mp.get_context("fork")) as ex:
        r = pd.DataFrame([z for part in ex.map(one, jobs) for z in part], columns=["ticker", "day", "leg2", "risk2"])
    r["year"] = pd.to_datetime(r.day).dt.year
    r["c"] = lib.quote_cost(d.set_index(["ticker", "day"]).adr_pct.reindex(pd.MultiIndex.from_frame(r[["ticker", "day"]])).values, r.leg2 <= -0.98 * r.risk2)
    print("second (reverse) leg: n, gross bps, net $ per $10k by year")
    print(r.groupby("year").agg(n=("leg2", "size"), gross=("leg2", "mean"), net=("leg2", lambda z: (z - r.loc[z.index, "c"]).mean())).round(1).T.to_string())
