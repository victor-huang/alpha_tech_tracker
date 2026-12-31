"""Bar-level simulator for daily-selected names (5-min bars, split-adjusted).
For each (ticker, day) with direction d = sign(first bar close - open):
  orb:   stop-entry at the first 5-min bar's high (long) / low (short) on bars 1..LAST; fill = max(open, level) (gap through)
  drive: enter at the 09:35 close
Stops (fraction of ADR20 from entry, intrabar on highs/lows, filled at the stop or the bar open if gapped past):
  0.1, 0.2, 0.35, 'bar0' (first bar's opposite extreme); exit at the 15:55 bar close. Entry bar: pessimistic, the stop
  counts if that bar's low (long) reaches it.  Returns gross bps per variant (NaN = no entry)."""
import os
import sys
import numpy as np
import pandas as pd
HERE = os.environ.get("LEADERS_DIR", "/Users/victorhuang/work/alpha_tech_tracker/logs/stock_pattern_20261212/leaders_dt")
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("BARS_DIR", os.path.join(os.path.dirname(HERE), "bars_v2"))
os.environ["AUTO_SPLITS"] = "1"
import sndk_patterns as sp  # noqa

STOPS = {"t10": 0.1, "t20": 0.2, "t35": 0.35, "b0": "bar0", "eod": None}
LAST_ENTRY = 65


def _trade(o, h, l, c, j, E, d, S):
    """from bar j (entry inside/at bar j) to close; S stop price or None. returns exit price."""
    if S is not None:
        if (d > 0 and l[j] <= S) or (d < 0 and h[j] >= S):
            return S
        for b in range(j + 1, len(c)):
            if d > 0 and l[b] <= S:
                return min(o[b], S)
            if d < 0 and h[b] >= S:
                return max(o[b], S)
    return c[-1]


def sim_day(x, adr):
    o, h, l, c = x[0], x[1], x[2], x[3]
    d = int(np.sign(c[0] - o[0]))
    out = {}
    if d == 0 or not adr > 0:
        return out
    lvl = h[0] if d > 0 else l[0]
    for mode in ("orb", "drive"):
        if mode == "orb":
            j = None
            for b in range(1, LAST_ENTRY + 1):
                if (d > 0 and h[b] > lvl) or (d < 0 and l[b] < lvl):
                    j = b; break
            if j is None:
                continue
            E = max(o[j], lvl) if d > 0 else min(o[j], lvl)
            first_check = j
        else:
            j, E = 0, c[0]
            first_check = 1
        for sn, sv in STOPS.items():
            if sv is None:
                S = None
            elif sv == "bar0":
                S = l[0] if d > 0 else h[0]
            else:
                S = E - d * sv * adr
            if mode == "drive" and S is not None and d * (c[0] - S) <= 0:
                S = None if sv != "bar0" else S
            X = _trade(o, h, l, c, first_check, E, d, S) if not (mode == "drive" and first_check == 1) else _trade_from(o, h, l, c, 1, d, S)
            out[f"{mode}_{sn}"] = d * (X / E - 1) * 1e4
    out["dir"] = d
    return out


def _trade_from(o, h, l, c, j, d, S):
    if S is not None:
        for b in range(j, len(c)):
            if d > 0 and l[b] <= S:
                return min(o[b], S)
            if d < 0 and h[b] >= S:
                return max(o[b], S)
    return c[-1]


def sim_ticker(args):
    t, days_adr = args
    try:
        days, bars = sp.load(t)
    except Exception:
        return []
    idx = {np.datetime64(d, "D"): i for i, d in enumerate(days.astype("datetime64[D]"))}
    res = []
    for day, adr_pct in days_adr:
        i = idx.get(np.datetime64(day, "D"))
        if i is None or i == 0:
            continue
        pc = bars[i - 1, 3, -1]
        r = sim_day(bars[i], adr_pct * pc)
        if r:
            r.update(ticker=t, day=day, price=bars[i, 0, 0])
            res.append(r)
    return res


def run(picks, workers=12):
    """picks: DataFrame with ticker, day, adr_pct"""
    from concurrent.futures import ProcessPoolExecutor
    jobs = [(t, list(zip(g.day.values, g.adr_pct.values))) for t, g in picks.groupby("ticker")]
    import multiprocessing as mp
    with ProcessPoolExecutor(workers, mp_context=mp.get_context("fork")) as ex:
        out = [r for part in ex.map(sim_ticker, jobs, chunksize=4) for r in part]
    return pd.DataFrame(out)
