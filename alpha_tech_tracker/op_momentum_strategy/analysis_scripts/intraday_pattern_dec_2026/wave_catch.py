"""Can a rule catch SNDK's long intraday up / down waves (Dec 4, 8, 9, 10 2026 screenshots)?

Hindsight waves: zigzag on 5-min closes, reversal 0.4 ADR; a "long wave" moves >= 0.8 ADR over >= 30 minutes.
Rules (both directions unless named long, one position at a time, entries at a 5-min close, flat at 16:00):
  drive-eod     first bar's direction at 09:35, stop on a close past the first bar's extreme, else the close
  drive-ma20    same, also exit on a close back across the 5-min MA20 (armed after one close on the right side)
  drive-ma50    same with the 5-min MA50
  drive-trail   same stop, give back 35% of the best close once ahead 0.3 ADR
  or30-ma20     direction of the 10:00 close vs the open when it is >= 0.25 ADR away, exit as drive-ma20
  cross-ma20    5-min MA8 crosses MA20 with the close on the same side of VWAP (09:45-15:00), exit on a close back
                across MA20; re-enters on the next cross
  stack-ma20    the close enters a full stack (close > MA8 > MA20 > MA50, or the mirror), exit on a close across MA20
  drive+cross   drive-ma20, then cross-ma20 after it exits
Capture: share of each long wave's move earned while holding in its direction. Cost COST_RT bps round trip.
usage: wave_catch.py [TICKER]
"""
import os
import sys

import numpy as np
import pandas as pd

import sndk_patterns as sp

COST_RT = float(os.environ.get("COST_RT", "2"))
ZZ = 0.4
BIG = float(os.environ.get("BIG", "0.8"))
EXAMPLES = ["2026-12-04", "2026-12-08", "2026-12-09", "2026-12-10"]


def zigzag(c, thr):
    """Return legs (start, end, dir) of a close-to-close zigzag with reversal threshold thr (price units)."""
    legs, d, hi, lo, piv, ext = [], 0, 0, 0, 0, 0
    for b in range(1, len(c)):
        if d == 0:
            hi = b if c[b] > c[hi] else hi
            lo = b if c[b] < c[lo] else lo
            if c[b] - c[lo] >= thr:
                d, piv, ext = 1, lo, b
            elif c[hi] - c[b] >= thr:
                d, piv, ext = -1, hi, b
        elif d * (c[b] - c[ext]) > 0:
            ext = b
        elif d * (c[ext] - c[b]) >= thr:
            legs.append((piv, ext, d))
            d, piv, ext = -d, ext, b
    if d != 0:
        legs.append((piv, ext, d))
    return legs


def run_rider(c, entry_sig, exit_fn, start_pos=None):
    """entry_sig[b] in {-1,0,1}; exit_fn(b, d, state) -> bool. Returns trades [(b_in, b_out, d)] and pos per bar."""
    trades, pos = [], np.zeros(len(c))
    b, n = 0, len(c)
    cur = start_pos
    while b < n - 1:
        if cur is None:
            if entry_sig[b] != 0:
                cur = (b, int(entry_sig[b]), {"armed": False, "best": 0.0})
            b += 1
            continue
        b_in, d, st = cur
        if exit_fn(b, d, st, b_in) or b == n - 1:
            trades.append((b_in, b, d))
            pos[b_in:b] = d
            cur = None
            continue  # may re-enter on this bar's signal
        b += 1
    if cur is not None:
        trades.append((cur[0], n - 1, cur[1]))
        pos[cur[0]:n - 1] = cur[1]
    return trades, pos


def session(o, h, l, c, v, m8, m20, m50, a):
    vwap = np.cumsum((h + l + c) / 3 * v) / np.cumsum(v)
    n = len(c)
    d0 = int(np.sign(c[0] - o[0]))
    ext0 = l[0] if d0 > 0 else h[0]
    rules = {}

    def stop_hit(b, d):
        return d * (c[b] - ext0) < 0

    def ma_exit(ma):
        def f(b, d, st, b_in):
            if d * (c[b] - ma[b]) > 0:
                st["armed"] = True
            return stop_hit(b, d) or (st["armed"] and b > b_in and d * (c[b] - ma[b]) < 0)
        return f

    def trail_exit(b, d, st, b_in):
        gain = d * (c[b] - c[b_in])
        st["best"] = max(st["best"], gain)
        return stop_hit(b, d) or (st["best"] >= 0.3 * a and gain <= 0.65 * st["best"])

    drive = np.zeros(n)
    drive[0] = d0
    rules["drive-eod"] = run_rider(c, drive, lambda b, d, st, b_in: stop_hit(b, d))
    rules["drive-ma20"] = run_rider(c, drive, ma_exit(m20))
    rules["drive-ma50"] = run_rider(c, drive, ma_exit(m50))
    rules["drive-trail"] = run_rider(c, drive, trail_exit)
    drive_long = np.where(drive > 0, 1, 0)
    rules["drive-ma20 long"] = run_rider(c, drive_long, ma_exit(m20))

    or30 = np.zeros(n)
    mv = c[5] - o[0]
    if abs(mv) >= 0.25 * a:
        or30[5] = np.sign(mv)

    def ma20_only(b, d, st, b_in):
        return b > b_in and d * (c[b] - m20[b]) < 0
    rules["or30-ma20"] = run_rider(c, or30, ma20_only)

    diff = m8 - m20
    cross = np.zeros(n)
    for b in range(3, 66):
        s = np.sign(diff[b])
        if s != 0 and np.sign(diff[b - 1]) != s and np.sign(c[b] - vwap[b]) == s:
            cross[b] = s
    rules["cross-ma20"] = run_rider(c, cross, ma20_only)
    rules["cross-ma20 long"] = run_rider(c, np.where(cross > 0, 1, 0), ma20_only)

    up = (c > m8) & (m8 > m20) & (m20 > m50)
    dn = (c < m8) & (m8 < m20) & (m20 < m50)
    stack = np.zeros(n)
    for b in range(3, 66):
        if up[b] and not up[b - 1]:
            stack[b] = 1
        elif dn[b] and not dn[b - 1]:
            stack[b] = -1
    rules["stack-ma20"] = run_rider(c, stack, ma20_only)

    tr_e, pos_e = rules["drive-eod"]
    for name, exit_kind in [("drive-sar", "eod"), ("drive-sar-ma20", "ma20")]:
        tr_s, pos_s = list(tr_e), pos_e.copy()
        if tr_e and tr_e[0][1] < n - 1 and tr_e[0][1] <= 53:
            bs = tr_e[0][1]
            rev = np.zeros(n)
            rev[bs] = -d0
            ext_far = h[:bs + 1].max() if d0 > 0 else l[:bs + 1].min()

            def rev_exit(b, d, st, b_in, ext_far=ext_far):
                if d * (c[b] - m20[b]) > 0:
                    st["armed"] = True
                if d * (c[b] - ext_far) < 0:
                    return True
                return exit_kind == "ma20" and st["armed"] and d * (c[b] - m20[b]) < 0
            tr_r, pos_r = run_rider(c, rev, rev_exit)
            tr_s, pos_s = tr_s + tr_r, pos_s + pos_r
        rules[name] = (tr_s, pos_s)

    tr_d, pos_d = rules["drive-ma20"]
    last = tr_d[0][1] if tr_d else 0
    later = cross.copy()
    later[:last + 1] = 0
    tr_c, pos_c = run_rider(c, later, ma20_only)
    rules["drive+cross"] = (tr_d + tr_c, pos_d + pos_c)
    return rules


def main():
    t = sys.argv[1] if len(sys.argv) > 1 else "SNDK"
    days, bars = sp.load(t)
    O, H, L, C, V = (bars[:, k] for k in range(5))
    flat = C.reshape(-1)
    m = {k: sp.sma(flat, k).reshape(C.shape) for k in (8, 20, 50)}
    adr = pd.Series(H.max(1) - L.min(1)).rolling(20).mean().shift(1).values
    trades, legs_out, examples, examples_adr = [], [], {}, {}
    for i in np.flatnonzero((days >= np.datetime64("2025-01-01")) & ~np.isnan(adr)):
        a, c = adr[i], C[i]
        rules = session(O[i], H[i], L[i], c, V[i], m[8][i], m[20][i], m[50][i], a)
        day = pd.Timestamp(days[i])
        big = [(s, e, d) for s, e, d in zigzag(c, ZZ * a) if abs(c[e] - c[s]) >= BIG * a and e - s >= 6]
        dc = np.diff(c)
        for name, (tr, pos) in rules.items():
            for b_in, b_out, d in tr:
                trades.append((t, day, name, b_in, b_out, d, d * (c[b_out] / c[b_in] - 1) * 1e4 - COST_RT))
            for s, e, d in big:
                cap = (pos[s:e] * d * dc[s:e]).sum() / abs(c[e] - c[s])
                legs_out.append((day, name, s, e, d, abs(c[e] - c[s]) / a, cap))
        if str(days[i]) in EXAMPLES:
            examples[str(days[i])] = (c, rules, big)
            examples_adr[str(days[i])] = a
    tr = pd.DataFrame(trades, columns=["ticker", "day", "rule", "b_in", "b_out", "dir", "bps"])
    lg = pd.DataFrame(legs_out, columns=["day", "rule", "s", "e", "dir", "size", "capture"])
    tr["period"] = np.where(tr.day.dt.year == 2025, "2025", np.where(tr.day.dt.month <= 6, "26H1", "26H2"))
    lg["period"] = np.where(lg.day.dt.year == 2025, "2025", np.where(lg.day.dt.month <= 6, "26H1", "26H2"))
    ndays = tr.groupby("period").day.nunique()

    pd.set_option("display.width", 250)
    one = lg[lg.rule == "drive-eod"]
    print(f"=== {t}: long waves (zigzag {ZZ} ADR, move >= {BIG} ADR, >= 30 min), regular session")
    for p, g in one.groupby("period"):
        st = g.s * 5
        print(f"  {p}: {len(g) / ndays[p]:.2f} a session, size {g['size'].mean():.2f} ADR, duration {(g.e - g.s).mean() * 5:.0f} min, "
              f"up {(g.dir > 0).mean():.0%}, start in the first 15 min {(st < 15).mean():.0%}, first 30 min {(st < 30).mean():.0%}, "
              f"after 11:00 {(st >= 90).mean():.0%}")

    rows = []
    for (rule, p), g in tr.groupby(["rule", "period"]):
        daily = g.groupby("day").bps.sum().reindex(tr[tr.period == p].day.unique(), fill_value=0)
        months = g.groupby(g.day.dt.month).bps.sum()
        cap = lg[(lg.rule == rule) & (lg.period == p)].capture
        rows.append(dict(rule=rule, period=p, trades=len(g), per_day=len(g) / ndays[p], bps=g.bps.mean(),
                         bps_day=daily.mean(), t=daily.mean() / daily.std() * np.sqrt(len(daily)),
                         win=(g.bps > 0).mean(), months_up=f"{(months > 0).sum()}/{len(months)}",
                         wave_capture=cap.mean(), waves_caught=(cap >= 0.3).mean(), waves_wrong=(cap < 0).mean()))
    res = pd.DataFrame(rows)
    for col in ["bps", "bps_day", "t", "wave_capture"]:
        res[col] = res[col].round(2 if col == "wave_capture" else 1)
    for col in ["per_day", "win", "waves_caught", "waves_wrong"]:
        res[col] = res[col].round(2)
    print(f"\n=== rules, cost {COST_RT:g} bps RT (bps_day = sum of trades per session; capture = share of each long wave earned)")
    order = ["drive-eod", "drive-sar", "drive-sar-ma20", "drive-ma20", "drive-ma50", "drive-trail", "drive-ma20 long", "or30-ma20", "cross-ma20",
             "cross-ma20 long", "stack-ma20", "drive+cross"]
    res["o"] = res.rule.map({r: k for k, r in enumerate(order)})
    print(res.sort_values(["o", "period"]).drop(columns="o").to_string(index=False))

    print("\n=== screenshot days (bar 0 = 09:30-09:35 ET; times ET = chart PT + 3h)")
    for day, (c, rules, big) in sorted(examples.items()):
        def hm(b):
            mins = 9 * 60 + 35 + 5 * b
            return f"{mins // 60:02d}:{mins % 60:02d}"
        waves = ", ".join(f"{'up' if d > 0 else 'down'} {hm(s)}-{hm(e)} {(c[e] / c[s] - 1) * 100:+.1f}%" for s, e, d in big)
        print(f"\n{day}: ADR {examples_adr[day]:.2f} ({examples_adr[day] / c[0] * 100:.1f}%), open-to-close {(c[-1] / c[0] - 1) * 100:+.1f}% (from the 09:35 close); long waves: {waves or 'none'}")
        for name in ["drive-eod", "drive-sar", "drive-sar-ma20", "drive-ma20", "drive-trail", "or30-ma20", "cross-ma20", "stack-ma20", "drive+cross"]:
            tr_, _ = rules[name]
            desc = "; ".join(f"{'L' if d > 0 else 'S'} {hm(bi)}->{hm(bo)} {d * (c[bo] / c[bi] - 1) * 100:+.1f}%"
                             for bi, bo, d in tr_)
            tot = sum(d * (c[bo] / c[bi] - 1) * 100 for bi, bo, d in tr_)
            print(f"  {name:13s} {tot:+5.1f}%  {desc}")
    tr.to_pickle(f"wave_catch_{t}.pkl")


if __name__ == "__main__":
    main()
