"""One ticker: how much it moves intraday, which time-stamped patterns catch it, and whether switching between patterns
(a later signal takes over the position, or a day state known at 10:00 picks the pattern) catches more of the move.
Everything is chosen on one period and checked on a later one; the hindsight ceiling (best pattern each day) is shown
only as a yardstick.

SIP 5-min bars, split-adjusted, entry at the decision bar's close, exits on a 5-min close (stop) or the 15:55 bar's close.
P&L is % of the position, added up (not compounded), net of COST bps per round trip (default 15), but at least one $0.01 tick + 5 bps
(cheap shares: a 1-cent spread on a $1 stock is 100 bps); --flat-cost turns the tick floor off.
Sessions whose prior close (unadjusted) is below LAB_MIN_PX (default $10) are skipped.
Periods: 2022, 2023, 2024, 2025H1, 2025H2, 2026H1, 2026H2 (to END).
usage: ticker_switch_lab.py TICKER [--cost 15] [--end 2026-12-18]"""
import os
import sys
from datetime import date, time

import numpy as np
import pandas as pd

REPO = "/Users/victorhuang/work/alpha_tech_tracker"
sys.path.insert(0, REPO)
sys.path.insert(0, REPO + "/alpha_tech_tracker/op_momentum_strategy/analysis_scripts/intraday_pattern_dec_2026")
from alpaca.data.enums import DataFeed  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars  # noqa: E402
import sndk_patterns as sp  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import session_close  # noqa: E402

args = sys.argv[1:]
TICKER = args[0].upper()
COST = (float(args[args.index("--cost") + 1]) if "--cost" in args else 15.0) / 100
TICK_FLOOR = "--flat-cost" not in args
COSTV = None  # per-session round-trip cost in %, set by build()
END = date.fromisoformat(args[args.index("--end") + 1]) if "--end" in args else date(2026, 12, 18)
START = os.environ.get("LAB_START", "2022-01-01")
MIN_PX = float(os.environ.get("LAB_MIN_PX", "10"))  # skip sessions whose prior close (unadjusted) is below this
PER = ["2022", "2023", "2024", "2025H1", "2025H2", "2026H1", "2026H2"]
TB = {"10:00": 5, "10:30": 11, "11:00": 17, "12:00": 29, "13:00": 41, "14:00": 53, "15:00": 65}


def load(t, full_only=True):
    parts = [fetch_bars([t], date(2019, 10, 1), date(2024, 12, 31), source="alpaca", feed=DataFeed.SIP),
             fetch_bars([t], date(2024, 11, 1), END, source="alpaca", feed=DataFeed.SIP)]
    df = pd.concat([p[t] for p in parts if t in p and p[t] is not None and len(p[t])])
    df = df[~df.index.duplicated()].sort_index()
    df = df[(df.index.time >= time(9, 30)) & (df.index.time < time(16, 0))].copy()
    # cut each session at its real close: on NYSE half-days (13:00) the bars after it are after-hours trades, and
    # with them a half-day could reach 78 bars and be traded as a full day with after-hours prices
    closes = {d: session_close(d) for d in set(df.index.date)}
    df = df[[t < closes[d] for d, t in zip(df.index.date, df.index.time)]]
    for day_, ratio in sp.SPLITS.get(t, []):
        pre = df.index.date < date.fromisoformat(day_)
        df.loc[pre, ["Open", "High", "Low", "Close"]] /= ratio
        df.loc[pre, "Volume"] *= ratio
    if full_only:
        return {pd.Timestamp(d): x for d, x in df.groupby(df.index.date) if len(x) == 78}
    return {pd.Timestamp(d): x for d, x in df.groupby(df.index.date)}  # every session (half-days, short ones too)


def daily(sessions):
    """Real-session daily bars (every session with bars, half-days included) -> DataFrame open/high/low/close by day.
    A session with under 90% of its expected bars (a data gap, e.g. 1 bar) is kept as a row of NaN, so the next
    session gets no prior close (and is skipped) instead of a wrong one."""
    def expected(d):
        return 42 if session_close(d.date()) < time(16, 0) else 78
    rows = {d: (x.Open.values[0], x.High.max(), x.Low.min(), x.Close.values[-1]) if len(x) >= 0.9 * expected(d)
            else (np.nan,) * 4 for d, x in sessions.items()}
    return pd.DataFrame.from_dict(rows, orient="index", columns=["open", "high", "low", "close"]).sort_index()


def per(d):
    return f"{d.year}{'H1' if d.month <= 6 else 'H2'}" if d.year >= 2025 else str(d.year)


def build():
    allg = load(TICKER, full_only=False)
    g = {d: x for d, x in allg.items() if len(x) == 78}
    q = load("QQQ")
    days = [d for d in sorted(g) if d in q]
    # prior-session values from the real daily series (half-days and short sessions included), so the prior close,
    # ADR, moving averages and prior-day features never skip a session the lab does not trade
    dly = daily(allg)
    drng = dly.high - dly.low
    dadr = drng.rolling(20).mean().shift(1)                 # known before the session's open
    dpc = dly.close.shift(1)
    dma20 = dly.close.rolling(20).mean().shift(1)
    dma50 = dly.close.rolling(50).mean().shift(1)
    dma50s = dma50 - dma50.shift(10)
    der20 = (dly.close.shift(1) - dly.close.shift(21)) / dly.close.diff().abs().rolling(20).sum().shift(1)
    prev = dly.shift(1)                                     # the previous real session's open / high / low / close
    padr = dadr.shift(1)                                    # the ADR as known on that previous session
    O = np.array([g[d].Open.values for d in days]); H = np.array([g[d].High.values for d in days])
    L = np.array([g[d].Low.values for d in days]); C = np.array([g[d].Close.values for d in days])
    V = np.array([g[d].Volume.values for d in days])
    QO = np.array([q[d].Open.values[0] for d in days]); QC = np.array([q[d].Close.values for d in days])
    D = pd.DatetimeIndex(days)
    adr = dadr.reindex(D).values
    pc = dpc.reindex(D).values
    v30 = V[:, :6].sum(1); v30r = v30 / pd.Series(v30).rolling(20).mean().shift(1).values
    ma20 = dma20.reindex(D).values
    keep = ~np.isnan(adr) & ~np.isnan(v30r) & ~np.isnan(pc) & ~np.isnan(ma20)
    # stock stage before the open, from daily closes up to the prior session (all sessions, before the price filter)
    ma50 = dma50.reindex(D).values
    ma50s = dma50s.reindex(D).values
    with np.errstate(invalid="ignore"):
        st_ma = np.where((pc > ma50) & (ma20 > ma50) & (ma50s > 0), 1, np.where((pc < ma50) & (ma20 < ma50) & (ma50s < 0), -1, 0))
        er20 = der20.reindex(D).values
        st_er = np.where(er20 >= 0.35, 1, np.where(er20 <= -0.35, -1, 0))
    pO, pH, pL, pC = (prev[c].reindex(D).values for c in ("open", "high", "low", "close"))
    pA = padr.reindex(D).values
    keep &= np.array([d >= pd.Timestamp(START) for d in days])
    raw = np.ones(len(days))  # undo split adjustment: prices before a split were divided by its ratio
    for day_, ratio in sp.SPLITS.get(TICKER, []):
        raw[np.array([d < pd.Timestamp(day_) for d in days])] *= ratio
    with np.errstate(invalid="ignore"):
        keep &= ~(pc * raw < MIN_PX)
    ix = np.nonzero(keep)[0]
    days = [days[i] for i in ix]
    O, H, L, C, V, QO, QC = O[ix], H[ix], L[ix], C[ix], V[ix], QO[ix], QC[ix]
    adr, pc, v30r, ma20 = adr[ix], pc[ix], v30r[ix], ma20[ix]
    pO, pH, pL, pC, pA = pO[ix], pH[ix], pL[ix], pC[ix], pA[ix]
    st_ma, st_er, er20 = st_ma[ix], st_er[ix], er20[ix]
    n = len(days)
    o0 = O[:, 0]
    tp = (H + L + C) / 3
    vw = np.cumsum(tp * V, 1) / np.maximum(np.cumsum(V, 1), 1)
    gap = (o0 - pc) / adr
    f = pd.DataFrame({"day": days, "per": [per(d) for d in days], "adr_pct": adr / pc * 100, "gap": gap,
                      "m30": (C[:, 5] - o0) / adr, "v30r": v30r, "q30": np.sign(QC[:, 5] / QO - 1),
                      "trend20": np.sign(pc - ma20), "o2c": (C[:, 77] / o0 - 1) * 100,
                      "rng": (H.max(1) / L.min(1) - 1) * 100})
    runmin, runmax = np.minimum.accumulate(L, 1), np.maximum.accumulate(H, 1)
    f["leg"] = np.maximum((H / runmin - 1).max(1), (1 - L / runmax).max(1)) * 100
    f["px"] = o0
    f["st_ma"], f["st_er"], f["er20"] = st_ma, st_er, er20
    global COSTV
    COSTV = np.maximum(COST, 1.0 / o0 + 0.05) if TICK_FLOOR else np.full(n, COST)
    f["cost"] = COSTV

    pats = {}  # name -> (B, S, stop_px or None)

    def put(name, B, S, stop=None):
        pats[name] = (np.asarray(B, int), np.where(np.isnan(S), 0, S).astype(int), stop)

    full = np.arange(n)
    s0 = np.sign(C[:, 0] - O[:, 0])
    put("drive@09:35", np.zeros(n), s0, np.where(s0 > 0, L[:, 0], H[:, 0]))
    big0 = (H[:, 0] - L[:, 0]) / adr >= 0.05
    put("drive>0.05@09:35", np.zeros(n), s0 * big0, np.where(s0 > 0, L[:, 0], H[:, 0]))
    # first 5-min close beyond the first bar, until 14:00, stop at the other side
    Bo, So = np.zeros(n, int), np.zeros(n)
    for i in range(n):
        for b in range(1, 54):
            if C[i, b] > H[i, 0]:
                Bo[i], So[i] = b, 1; break
            if C[i, b] < L[i, 0]:
                Bo[i], So[i] = b, -1; break
    put("orb5", Bo, So, np.where(So > 0, L[:, 0], H[:, 0]))
    hi6, lo6 = H[:, :6].max(1), L[:, :6].min(1)
    Bt, St = np.zeros(n, int), np.zeros(n)
    for i in range(n):
        for b in range(6, 54):
            if C[i, b] > hi6[i]:
                Bt[i], St[i] = b, 1; break
            if C[i, b] < lo6[i]:
                Bt[i], St[i] = b, -1; break
    put("or30", Bt, St, (hi6 + lo6) / 2)
    gs = np.sign(gap)
    put("gapgo@09:35", np.zeros(n), gs * (np.abs(gap) > 0.16))
    put("gapfade@09:35", np.zeros(n), -gs * (np.abs(gap) > 0.5))
    s5 = np.sign(C[:, 5] - o0)
    put("gapfollow@10:00", np.full(n, 5), gs * (np.abs(gap) > 0.16) * (s5 == gs))
    put("heavy+gap@10:00", np.full(n, 5), gs * (np.abs(gap) > 0.16) * (s5 == gs) * (v30r > 1.3))
    put("mom30big@10:00", np.full(n, 5), s5 * (np.abs(f.m30.values) > 0.4))
    for lab, b in TB.items():
        sm = np.sign(C[:, b] - o0)
        put(f"mom@{lab}", np.full(n, b), sm)
        put(f"fade@{lab}", np.full(n, b), -sm)
        if lab in ("10:00", "12:00", "13:00"):
            put(f"qqq@{lab}", np.full(n, b), np.sign(QC[:, b] / QO - 1))
        if lab in ("10:30", "12:00", "13:00"):
            va = np.sign(C[:, b] - vw[:, b]); put(f"vwap@{lab}", np.full(n, b), va * (va == sm))
        if lab in ("10:30", "12:00", "14:00"):
            lo_, hi_ = L[:, :b + 1].min(1), H[:, :b + 1].max(1)
            pos = (C[:, b] - lo_) / np.maximum(hi_ - lo_, 1e-9)
            ps = np.where(pos > 0.8, 1, np.where(pos < 0.2, -1, 0))
            put(f"pos@{lab}", np.full(n, b), ps); put(f"posfade@{lab}", np.full(n, b), -ps)
    # 10:30 reversal of the opening move: the first hour's extreme set by 10:00 and price 0.5 ADR back from it
    hi12, lo12 = H[:, :6].max(1), L[:, :6].min(1)
    rv = np.where(C[:, 11] < hi12 - 0.5 * adr, -1, 0) * (s5 > 0) + np.where(C[:, 11] > lo12 + 0.5 * adr, 1, 0) * (s5 < 0)
    put("reversal@10:30", np.full(n, 11), rv)
    put("midday@13:00", np.full(n, 41), np.sign(C[:, 41] - C[:, 29]))
    put("trend20@10:00", np.full(n, 5), np.where(np.sign(pc - ma20) == s5, s5, 0))
    put("long@09:35", np.zeros(n), np.ones(n)); put("short@09:35", np.zeros(n), -np.ones(n))

    # variants: c = hold to the close, s = stop (the pattern's own level, else 0.3 ADR against the entry)
    var = {}
    for name, (B, S, stop) in pats.items():
        ent = C[full, B]
        st = stop if stop is not None else ent - S * 0.3 * adr
        E = np.full(n, 77)
        for i in np.nonzero(S)[0]:
            hit = np.nonzero(S[i] * (C[i, B[i] + 1:] - st[i]) < 0)[0]
            if len(hit):
                E[i] = B[i] + 1 + hit[0]
        var[name + "/c"] = (B, S, np.full(n, 77))
        var[name + "/s"] = (B, S, E)
    global RAW  # the session arrays, for scripts that add their own patterns
    RAW = dict(O=O, H=H, L=L, V=V, vw=vw, adr=adr, pc=pc, ma20=ma20, QO=QO, QC=QC,
               pO=pO, pH=pH, pL=pL, pC=pC, pA=pA)  # previous real session's OHLC and its ADR
    return f, C, var


def single(C, v):
    B, S, E = v
    i = np.arange(len(B))
    return np.where(S != 0, S * (C[i, E] / C[i, B] - 1) * 100 - COSTV, np.nan)


def chain(C, legs):
    """Run legs in order; a later leg that fires takes over (closes and reverses an open position, keeps a same-side one
    with the later leg's exit, or re-enters after a stop). Returns per-day P&L (nan = no trade) and trades per day."""
    n = C.shape[0]; i = np.arange(n)
    side = np.zeros(n, int); eb = np.full(n, -1); xb = np.full(n, -1)
    pnl = np.zeros(n); trades = np.zeros(n, int)
    for B, S, E in legs:
        fire = (S != 0) & (B > eb)
        active = (side != 0) & (B < xb)
        done = fire & (side != 0) & ~active  # previous position already stopped: book it
        pnl[done] += side[done] * (C[i, xb][done] / C[i, eb][done] - 1) * 100 - COSTV[done]
        rev = fire & active & (S != side)
        pnl[rev] += side[rev] * (C[i, B][rev] / C[i, eb][rev] - 1) * 100 - COSTV[rev]
        same = fire & active & (S == side)
        xb[same] = np.maximum(E[same], B[same])
        new = fire & ~same
        side[new], eb[new], xb[new] = S[new], B[new], E[new]
        trades[new] += 1
    o = side != 0
    pnl[o] += side[o] * (C[i, xb][o] / C[i, eb][o] - 1) * 100 - COSTV[o]
    pnl[trades == 0] = np.nan
    return pnl, trades


def by_per(x, f):
    return pd.Series(x).groupby(f.per.values).sum().reindex(PER)


def greedy(C, var, mask, max_legs=3):
    """Pick a chain on the mask's days: best single leg, then add the leg that most improves the total, but only if it
    improves each third of the fit days (a guard against one lucky stretch)."""
    names = list(var)
    thirds = np.array_split(np.nonzero(mask)[0], 3)

    def score(legs):
        p, _ = chain(C, legs); p = np.nan_to_num(p)
        return p[mask].sum(), [p[t].sum() for t in thirds]

    sc = {k: score([var[k]]) for k in names}
    best = max(names, key=lambda k: sc[k][0])
    cur, cur_s = [best], sc[best]
    while len(cur) < max_legs:
        cand = []
        for k in names:
            if k in cur:
                continue
            legs = sorted(cur + [k], key=lambda x: np.median(var[x][0]))
            s = score([var[x] for x in legs])
            if s[0] > cur_s[0] and all(a > b for a, b in zip(s[1], cur_s[1])):
                cand.append((s[0], legs, s))
        if not cand:
            break
        _, cur, cur_s = max(cand, key=lambda x: x[0])
    return cur


def state_of(f):
    g = np.where(f.gap > 0.16, "G+", np.where(f.gap < -0.16, "G-", "G0"))
    m = np.where(f.m30 > 0, "M+", "M-")
    h = np.where(f.v30r > 1.2, "H", "L")
    return pd.Series([a + b + c for a, b, c in zip(g, m, h)], index=f.index)


def state_pick(C, var, f, mask, min_n=8):
    """For each 10:00 state, the pattern (decided at 10:00 or later) with the best total on the fit days, if positive."""
    st = state_of(f)
    late = [k for k in var if np.median(var[k][0]) >= 5]
    P = {k: single(C, var[k]) for k in late}
    pick = {}
    for s in sorted(st.unique()):
        m = mask & (st.values == s)
        best, bv = None, 0.0
        for k in late:
            x = P[k][m]
            if np.sum(~np.isnan(x)) >= min_n and np.nansum(x) > bv:
                best, bv = k, np.nansum(x)
        pick[s] = best
    return pick, st


def apply_state(var, pick, st, n):
    B, S, E = np.full(n, 77), np.zeros(n, int), np.full(n, 77)
    for s, k in pick.items():
        if k is None:
            continue
        m = st.values == s
        B[m], S[m], E[m] = var[k][0][m], var[k][1][m], var[k][2][m]
    return B, S, E


def main():
    pd.set_option("display.width", 260); pd.set_option("display.max_rows", 200); pd.set_option("display.max_columns", 30)
    f, C, var = build()
    n = len(f)
    pers = [p for p in PER if (f.per == p).any()]
    print(f"=== {TICKER}: {n} sessions {f.day.min():%Y-%m-%d}..{f.day.max():%Y-%m-%d}, {len(var)} pattern variants, "
          f"net {COST * 100:.0f} bps a round trip; % of position added up")

    prof = f.groupby("per").agg(days=("day", "size"), adr=("adr_pct", "mean"), oc=("o2c", lambda x: x.abs().mean()),
                                rng=("rng", "mean"), leg=("leg", "mean"),
                                trend=("o2c", lambda x: 0)).reindex(pers)
    tr = (np.abs(f.o2c) / f.rng >= 0.6).groupby(f.per).mean().reindex(pers)
    prof["trend"] = (tr * 100).round(0)
    prof["sum|o2c|"] = f.o2c.abs().groupby(f.per).sum().reindex(pers)
    prof["sum leg"] = f.leg.groupby(f.per).sum().reindex(pers)
    print("\n-- How it moves (averages, %; trend = |open->close| >= 60% of the day's range)")
    print(prof.round(2).to_string())

    P = {k: single(C, v) for k, v in var.items()}
    tab = pd.DataFrame({k: by_per(np.nan_to_num(v), f) for k, v in P.items()}).T[pers]
    tab["trades"] = [np.sum(~np.isnan(v)) for v in P.values()]
    tab["total"] = tab[pers].sum(1); tab["%/trade"] = tab.total / tab.trades
    tab["pos"] = (tab[pers] > 0).sum(1)
    tab["2026"] = tab[[p for p in ("2026H1", "2026H2") if p in pers]].sum(1)
    print("\n-- Patterns: top 15 by 2026H1 (the fit half), with 2026H2 and the older periods unseen")
    print(tab.sort_values("2026H1", ascending=False).head(15).round(1).to_string())
    rc = tab["2026H1"].rank().corr(tab["2026H2"].rank())
    rc2 = tab["2025H2"].rank().corr(tab["2026H1"].rank()) if "2025H2" in pers else np.nan
    print(f"rank corr of pattern totals: 26H1 -> 26H2 {rc:+.2f}, 25H2 -> 26H1 {rc2:+.2f}")
    print("\n-- Patterns positive in both 2026 halves, by 2026 total")
    print(tab[(tab["2026H1"] > 0) & (tab["2026H2"] > 0)].sort_values("2026", ascending=False).head(15).round(1).to_string())
    print("\n-- Patterns positive in all but at most one period, by total")
    print(tab[tab.pos >= len(pers) - 1].sort_values("total", ascending=False).head(15).round(1).to_string())

    allp = np.column_stack([np.nan_to_num(v, nan=-np.inf) for v in P.values()])
    oracle = np.maximum(allp.max(1), 0)
    yard = pd.DataFrame({"sum|o2c|": f.o2c.abs().groupby(f.per).sum(), "sum leg": f.leg.groupby(f.per).sum(),
                         "oracle (best pattern each day)": pd.Series(oracle).groupby(f.per.values).sum()}).reindex(pers)

    res = {}
    schemes = [("fit 26H1 -> 26H2", f.per == "2026H1", f.per == "2026H2"),
               ("fit 2025 -> 2026", f.day.dt.year == 2025, f.day.dt.year == 2026)]
    for lab, fit, test in schemes:
        fit, test = fit.values, test.values
        if fit.sum() < 60 or test.sum() < 20:
            continue
        legs = greedy(C, var, fit)
        p, t = chain(C, [var[k] for k in legs])
        best1 = max(var, key=lambda k: np.nansum(P[k][fit]))
        pick, st = state_pick(C, var, f, fit)
        ps = single(C, apply_state(var, pick, st, n))
        drive = max(["drive@09:35/c", "drive@09:35/s", "drive>0.05@09:35/c", "drive>0.05@09:35/s"],
                    key=lambda k: np.nansum(P[k][fit]))
        ph, _ = chain(C, [var[drive], apply_state(var, pick, st, n)])
        rows = {f"best single: {best1}": P[best1], f"chain: {' > '.join(legs)}": p,
                "10:00 state picks": ps, f"{drive} then 10:00 state picks": ph}
        print(f"\n-- {lab}: picked on the fit days, % added up on fit / test days")
        print("   state picks: " + ", ".join(f"{s}={k}" for s, k in pick.items()))
        for k, x in rows.items():
            x0 = np.nan_to_num(x)
            print(f"   {k:<75} fit {x0[fit].sum():+7.1f}  test {x0[test].sum():+7.1f}  "
                  f"test trades {np.sum(~np.isnan(x[test])):4d}  test win {np.mean(x[test][~np.isnan(x[test])] > 0) * 100:3.0f}%  "
                  f"capture of sum|o2c| {x0[test].sum() / f.o2c.abs()[test].sum() * 100:+5.1f}%")
            res[(lab, k)] = x0
        print(f"   {'hindsight: best pattern each day':<75} test {oracle[test].sum():+7.1f}  "
              f"capture {oracle[test].sum() / f.o2c.abs()[test].sum() * 100:+5.1f}%")

    # walk-forward by half year: fit on everything before, test the half
    wf = {}
    for p in pers:
        if p < "2023":
            continue
        fit = np.array([x < p for x in f.per]); test = (f.per == p).values
        if fit.sum() < 120:
            continue
        legs = greedy(C, var, fit)
        pc_, _ = chain(C, [var[k] for k in legs])
        pick, st = state_pick(C, var, f, fit)
        ps = np.nan_to_num(single(C, apply_state(var, pick, st, n)))
        best1 = max(var, key=lambda k: np.nansum(P[k][fit]))
        wf[p] = {"best single": np.nansum(P[best1][test]), "chain": np.nansum(pc_[test]), "state": ps[test].sum(),
                 "drive/c": np.nansum(P["drive@09:35/c"][test]), "sum|o2c|": f.o2c.abs()[test].sum(),
                 "single pick": best1, "chain pick": " > ".join(legs)}
    w = pd.DataFrame(wf).T
    print("\n-- Walk-forward by half year (fit on all earlier days, test the half)")
    print(w.to_string())
    print("\n-- Yardsticks per period (the most any rule could have made)")
    print(yard.round(1).to_string())
    pd.to_pickle({"f": f, "P": P, "tab": tab, "wf": w}, f"switch_lab_{TICKER}.pkl")


if __name__ == "__main__":
    main()
