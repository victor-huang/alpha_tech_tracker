"""Narrow-bar breakout at other windows of the day.  Anchor = the 5-min bar starting at the window time (09:30, 10:00,
11:45, 13:15, 15:15) or the 15-min block from it.  Stop-entry at its high (green) / low (red) for the next 6 bars (30 min),
stop at the other side, exit at the close.  Anchor size in ADR units recorded for the filter.  Gross bps.
Run on the ADR top-20 watch list sessions."""
import os, sys
import numpy as np, pandas as pd
import lib
sys.path.insert(0, ".."); os.environ.setdefault("BARS_DIR", "../bars_v2"); os.environ["AUTO_SPLITS"] = "1"
import sndk_patterns as sp
WIN = {"0930": 0, "1000": 6, "1145": 27, "1315": 45, "1515": 69}
def trade(o, h, l, c, a0, a1, valid):
    hi, lo = h[a0:a1].max(), l[a0:a1].min(); d = int(np.sign(c[a1 - 1] - o[a0]))
    if d == 0: return None
    lvl = hi if d > 0 else lo
    for b in range(a1, min(a1 + valid, len(c) - 1)):
        if (d > 0 and h[b] > lvl) or (d < 0 and l[b] < lvl):
            E = max(o[b], lvl) if d > 0 else min(o[b], lvl); S = lo if d > 0 else hi; X = c[-1]
            for k in range(b, len(c)):
                if (d > 0 and l[k] <= S) or (d < 0 and h[k] >= S):
                    X = S if k == b else (min(o[k], S) if d > 0 else max(o[k], S)); break
            return d * (X / E - 1) * 1e4, (hi - lo), b
    return None
def one(args):
    t, rows = args
    try: dd, bars = sp.load(t)
    except Exception: return []
    idx = {v: i for i, v in enumerate(dd.astype("datetime64[D]"))}
    out = []
    for day, adr_pct in rows:
        i = idx.get(np.datetime64(day, "D"))
        if i is None or i == 0: continue
        o, h, l, c = bars[i, 0], bars[i, 1], bars[i, 2], bars[i, 3]
        adr = adr_pct * bars[i - 1, 3, -1]
        for w, a0 in WIN.items():
            for span in (1, 3):
                r = trade(o, h, l, c, a0, a0 + span, 6 if w != "0930" else 66)
                if r: out.append((t, day, w, span, r[0], r[1] / adr, r[2]))
    return out
if __name__ == "__main__":
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    wl = pd.read_pickle("final_watchlist_N20.pkl")
    s = lib.sessions()
    x = s.merge(wl[["month", "ticker"]], on=["month", "ticker"])
    jobs = [(t, list(zip(g.day.values, g.adr_pct.values))) for t, g in x.groupby("ticker")]
    with ProcessPoolExecutor(12, mp_context=mp.get_context("fork")) as ex:
        r = pd.DataFrame([z for p in ex.map(one, jobs, chunksize=2) for z in p], columns=["ticker", "day", "win", "span", "g", "sz", "j"])
    r["year"] = pd.to_datetime(r.day).dt.year
    r.to_pickle("windows.pkl")
    pd.set_option("display.width", 250)
    for span in (1, 3):
        z = r[r.span == span].copy()
        z["szq"] = z.groupby("win").sz.transform(lambda v: pd.qcut(v, 4, labels=["q1 narrow", "q2", "q3", "q4 wide"]))
        t = z.pivot_table(index=["win", "szq"], columns="year", values="g", aggfunc="mean", observed=True).round(0)
        t["17-24"] = z[z.year <= 2024].groupby(["win", "szq"], observed=True).g.mean().round(1)
        t["25-26"] = z[z.year >= 2025].groupby(["win", "szq"], observed=True).g.mean().round(1)
        t["sz med"] = z.groupby(["win", "szq"], observed=True).sz.median().round(3)
        print(f"\n=== anchor span {span} bar(s): gross bps by anchor-size quartile"); print(t.to_string())
