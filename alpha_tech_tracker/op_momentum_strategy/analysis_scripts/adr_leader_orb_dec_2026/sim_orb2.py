"""ORB v2: opening range of K bars (1=5-min, 3=15-min, 6=30-min). direction = sign(OR close - open) ('dirK'), or both sides
('any': whichever side breaks first). Stop-entry at the OR high/low (fill max(open, level)); stop = other side of the OR
(intrabar, entry-bar pessimistic). Exits: eod; target 2R/4R (R = entry-stop distance, filled at the level, stop checked
first in a bar); trail: after +1R, stop moves to breakeven.  Records entry bar j and risk bps.  Gross bps."""
import os, sys
import numpy as np, pandas as pd
HERE = os.environ.get("LEADERS_DIR", "/Users/victorhuang/work/alpha_tech_tracker/logs/stock_pattern_20261212/leaders_dt"); sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("BARS_DIR", os.path.join(os.path.dirname(HERE), "bars_v2")); os.environ["AUTO_SPLITS"] = "1"
import sndk_patterns as sp  # noqa
LAST = 65


def run_trade(o, h, l, c, j, E, d, S, tgt=None, be=False):
    R = abs(E - S)
    stop = S
    moved = False
    for b in range(j, len(c)):
        # stop first (pessimistic), entry bar included
        if (d > 0 and l[b] <= stop) or (d < 0 and h[b] >= stop):
            px = stop if b == j else (min(o[b], stop) if d > 0 else max(o[b], stop))
            return px
        if tgt is not None:
            T = E + d * tgt * R
            if b > j and ((d > 0 and h[b] >= T) or (d < 0 and l[b] <= T)):
                return max(o[b], T) if d > 0 else min(o[b], T)
        if be and not moved and d * (c[b] - E) >= R:
            stop = E; moved = True
    return c[-1]


def sim_day(x):
    o, h, l, c = x[0], x[1], x[2], x[3]
    out = {}
    for K in (1, 3, 6):
        hi, lo = h[:K].max(), l[:K].min()
        dK = int(np.sign(c[K - 1] - o[0]))
        for mode in ("dir", "any"):
            if mode == "dir" and dK == 0:
                continue
            j = None
            for b in range(K, LAST + 1):
                up, dn = h[b] > hi, l[b] < lo
                if mode == "dir":
                    if (dK > 0 and up) or (dK < 0 and dn):
                        j, d = b, dK; break
                else:
                    if up and not dn:
                        j, d = b, 1; break
                    if dn and not up:
                        j, d = b, -1; break
                    if up and dn:
                        break  # ambiguous bar: skip the day
            if j is None:
                continue
            lvl = hi if d > 0 else lo
            E = max(o[j], lvl) if d > 0 else min(o[j], lvl)
            S = lo if d > 0 else hi
            p = f"or{K}{mode}"
            out[p + "_j"] = j; out[p + "_d"] = d; out[p + "_risk"] = abs(E - S) / E * 1e4
            for en, kw in (("eod", {}), ("t2", {"tgt": 2}), ("t4", {"tgt": 4}), ("be", {"be": True})):
                X = run_trade(o, h, l, c, j, E, d, S, **kw)
                out[f"{p}_{en}"] = d * (X / E - 1) * 1e4
    return out


def sim_ticker(args):
    t, days = args
    try:
        dd, bars = sp.load(t)
    except Exception:
        return []
    idx = {v: i for i, v in enumerate(dd.astype("datetime64[D]"))}
    res = []
    for day in days:
        i = idx.get(np.datetime64(day, "D"))
        if i is None:
            continue
        r = sim_day(bars[i]); r.update(ticker=t, day=day); res.append(r)
    return res


def run(picks, workers=12):
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    jobs = [(t, list(g.day.values)) for t, g in picks.groupby("ticker")]
    with ProcessPoolExecutor(workers, mp_context=mp.get_context("fork")) as ex:
        out = [r for part in ex.map(sim_ticker, jobs, chunksize=4) for r in part]
    df = pd.DataFrame(out)
    for c in df.columns:
        if df[c].dtype == np.float64:
            df[c] = df[c].astype(np.float32)
    return df


if __name__ == "__main__":
    import lib
    s = lib.sessions()
    u = pd.read_pickle(f"{HERE}/universe.pkl").drop_duplicates(["month", "ticker"])
    x = s.merge(u[["month", "ticker"]], on=["month", "ticker"])
    x = x[(x.dv20 > 20e6) & (x.year >= 2017)]
    r = run(x[["ticker", "day"]])
    r["day"] = pd.to_datetime(r["day"])
    r.to_pickle(f"{HERE}/orb2_all.pkl"); print(r.shape)
