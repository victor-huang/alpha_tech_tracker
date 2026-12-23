"""Scratch check (not part of the repo): rebuild the 12-rule book from cached SIP bars, read-only.
usage: rebuild.py TICKER -> <T>.pkl with full-session signals, partial-session signals and the daily series."""
import os, sys
os.environ["LAB_START"] = "2020-01-01"
T = sys.argv[1].upper()
REPO = "/Users/victorhuang/work/alpha_tech_tracker"
LABDIR = REPO + "/alpha_tech_tracker/op_momentum_strategy/analysis_scripts/ten_ticker_intraday_dec_2026"
sys.path[:0] = [REPO, LABDIR]
sys.argv = [sys.argv[0], T]
import numpy as np, pandas as pd
from datetime import date, time
import alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest as bt

def ro_fetch(tickers, start, end, source="alpaca", feed=None, **kw):
    out = {}
    for t in tickers:
        p = bt._cache_path(t, start, end, bt._cache_source(source, feed), "5min")
        if not p.exists():
            assert t in ("SNDK", "CRWV") and end.year == 2024, f"not cached: {p.name}"
            continue
        out[t] = bt._load_cache(p, "5min")
    return out

import ticker_switch_lab as lab
lab.fetch_bars = ro_fetch
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import session_close

ALL = lab.load(T, full_only=False)
QALL = lab.load("QQQ", full_only=False)
dly = lab.daily(ALL)
grid = [time(9 + (30 + 5 * k) // 60, (30 + 5 * k) % 60) for k in range(78)]
sp = lab.sp.SPLITS.get(T, [])

def frame(sessions, d):
    x = sessions[d]
    x = x.copy(); x.index = [i.time() for i in x.index]
    return x.reindex(grid)

def ctx(dly, minp=None):
    rng = dly.high - dly.low
    kw = {} if minp is None else {"min_periods": minp}
    adr = rng.rolling(20, **kw).mean().shift(1)
    ma20 = dly.close.rolling(20, **kw).mean().shift(1)
    ma50 = dly.close.rolling(50, **({} if minp is None else {"min_periods": 40})).mean().shift(1)
    s50 = ma50 - ma50.shift(10)
    pc = dly.close.shift(1); prev = dly.shift(1)
    with np.errstate(invalid="ignore"):
        st = np.where((pc > ma50) & (ma20 > ma50) & (s50 > 0), 1, np.where((pc < ma50) & (ma20 < ma50) & (s50 < 0), -1, 0))
    return pd.DataFrame({"adr": adr, "pc": pc, "ma20": ma20, "ma50": ma50, "st": st, "pO": prev.open, "pH": prev.high,
                         "pL": prev.low, "pC": prev.close, "pA": adr.shift(1)}, index=dly.index)

def rawmult(d):
    m = 1.0
    for day_, r in sp:
        if d < pd.Timestamp(day_): m *= r
    return m

def rules(T, c, O, C, QO, QC):
    """-> list of (rule, entry bar, side, stop?)"""
    o0 = O[0]; gap = (o0 - c.pc) / c.adr; out = []
    sg = np.sign(gap)
    if T == "BE" and abs(gap) > 0.5: out.append(("gapfade", 0, -sg, False))
    if T == "PLTR" and gap < -0.5: out.append(("gapdown-buy", 0, 1, False))
    if T == "CRWD" and gap < -0.5 and C[0] > o0: out.append(("bounce", 0, 1, False))
    if T == "ALAB" and c.st == -1:
        po2c = (c.pC - c.pO) / c.pA
        if abs(po2c) > 0.8: out.append(("prevbig-fade", 0, -np.sign(po2c), False))
        if (c.pC - c.pL) / max(c.pH - c.pL, 1e-9) < 0.2: out.append(("weak-close", 0, 1, False))
    if T == "APP" and C[2] > o0 and QC[2] > QO[0]: out.append(("qqq-agree-long", 2, 1, False))
    if T in ("QBTS", "RGTI", "ASTS", "SNDK", "CRWV"):
        s5 = np.sign(C[5] - o0)
        if abs(gap) > 0.16 and s5 == sg and s5 != 0:
            if T in ("SNDK", "CRWV"): out.append(("gap10", 5, s5, True))
            elif np.sign(c.pc - c.ma20) == s5: out.append(("agree", 5, s5, True))
    if T == "MRNA" and c.st == 1 and QC[11] > QO[0] and C[11] < o0: out.append(("qqq-catchup", 11, 1, False))
    return out

NEED = {"BE": [0], "PLTR": [0], "CRWD": [0], "ALAB": [0], "APP": [0, 2], "QBTS": [0, 5], "RGTI": [0, 5], "ASTS": [0, 5],
        "SNDK": [0, 5], "CRWV": [0, 5], "MRNA": [0, 11]}[T]
Cx = ctx(dly)
v30 = {d: x.Volume.values[:6].sum() for d, x in ALL.items() if len(x) == 78 and d in QALL and len(QALL[d]) == 78}
v30r = pd.Series(v30).sort_index(); v30r = v30r / v30r.rolling(20).mean().shift(1)
rows, blocked = [], []
for d in sorted(ALL):
    if d < pd.Timestamp("2020-01-01") or session_close(d.date()) < time(16, 0): continue
    c = Cx.loc[d]; nb = len(ALL[d]); m = rawmult(d)
    q = QALL.get(d)
    if q is None or len(q) != 78: continue
    if np.isnan([c.adr, c.pc, c.ma20]).any():
        blocked.append((d, nb)); continue
    if c.pc * m < 10: continue
    x = frame(ALL, d); qx = frame(QALL, d)
    O, C = x.Open.values, x.Close.values
    if np.isnan(C[NEED]).any() or np.isnan(O[0]): continue
    full = nb == 78
    for name, b, s, stop in rules(T, c, O, C, qx.Open.values, qx.Close.values):
        ent = C[b]; E = np.nonzero(~np.isnan(C))[0][-1]; stopped = False
        if stop:
            lvl = ent - s * 0.3 * c.adr
            for k in range(b + 1, 78):
                if not np.isnan(C[k]) and s * (C[k] - lvl) < 0: E = k; stopped = True; break
        cost = max(0.15, 1.0 / O[0] + 0.05)
        rows.append(dict(day=d, ticker=T, rule=name, side=int(s), b=b, e=int(E), stopped=stopped, bars=nb, full=full,
                         warm=bool(full and not np.isnan(v30r.get(d, np.nan))),
                         entry_raw=ent * m, exit_raw=C[E] * m, adr_pct=c.adr / c.pc * 100,
                         pct=s * (C[E] / ent - 1) * 100 - cost))
L = pd.DataFrame(rows)
bars = pd.Series({d: len(x) for d, x in ALL.items()}).sort_index()
pd.to_pickle({"ledger": L, "bars": bars, "dly": dly, "blocked": blocked, "ctx": Cx}, f"{T}.pkl")
print(T, "signals", len(L), "on full sessions", int(L.full.sum()) if len(L) else 0, "| partial", int((~L.full).sum()) if len(L) else 0,
      "| NaN daily rows", int(dly.close.isna().sum()), "| sessions blocked by NaN context", len(blocked))
