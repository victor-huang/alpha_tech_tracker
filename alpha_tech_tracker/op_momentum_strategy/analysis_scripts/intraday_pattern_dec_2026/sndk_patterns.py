"""SNDK 5-min chart pattern scan: discover on 2026 H1, test on 2026 H2 and 2025.

Every bar close 09:35-15:00 is a candidate entry described by ~30 features known at that close (5-min and daily
MA8/20/50/200 stack / distance / slope, VWAP, opening range, day range position, pullback depth, momentum,
compression, breakouts, candle shape, relative volume, gap, prior day, QQQ). A rule = one or two feature bins
(tercile cut points from the discovery period); a trade = the first bar of the day meeting the rule.
Exit: stop 0.3 ADR adverse on a 5-min close (filled at that close); `trail` gives back 35% of the best profit once
ahead 0.3 ADR, `eod` holds to 16:00. Cost 10 bps round trip. SNDK's 8-for-1 split on 2026-11-20 is back-adjusted.
usage: [TICKER=META] sndk_patterns.py
"""
import itertools
import os

import numpy as np
import pandas as pd

BARS = os.environ.get("BARS_DIR", "/Users/victorhuang/work/alpha_tech_tracker/logs/stock_pattern_20261212/bars")
# splits the 5-min cache is not adjusted for: ticker -> [(first post-split session, ratio)]
# Splits (and a special dividend / spin-off, neutralized at the observed gap) in the unadjusted 5-min cache, 2016-2026.
SPLITS = {
    "LABU": [("2023-12-04", 1 / 20)],
    "SNDK": [("2026-11-20", 8.0)], "FTNT": [("2022-06-23", 5.0)], "AAPL": [("2020-08-31", 4.0)],
    "AMZN": [("2022-06-06", 20.0)], "AVGO": [("2024-07-15", 10.0)], "BKNG": [("2026-04-06", 25.0)],
    "CMCSA": [("2017-02-21", 2.0)], "CPRT": [("2017-04-11", 2.0), ("2022-11-04", 2.0), ("2023-08-22", 2.0)],
    "CRWD": [("2026-07-02", 4.0)], "CSX": [("2021-06-29", 3.0)], "CTAS": [("2024-09-12", 4.0)],
    "DXCM": [("2022-06-13", 4.0)], "EXC": [("2022-02-02", 57.83 / 41.10)],
    "FAST": [("2019-05-23", 2.0), ("2025-05-22", 2.0)], "GOOG": [("2022-07-18", 20.0)], "GOOGL": [("2022-07-18", 20.0)],
    "ISRG": [("2017-10-06", 3.0), ("2021-10-05", 3.0)], "KDP": [("2018-07-10", 123.72 / 20.46)],
    "KLAC": [("2026-06-12", 10.0)], "LRCX": [("2024-10-03", 10.0)], "MCHP": [("2021-10-13", 2.0)],
    "MNST": [("2016-11-10", 3.0), ("2023-03-28", 2.0), ("2026-08-11", 2.0)], "MSTR": [("2024-08-08", 10.0)],
    "NFLX": [("2025-11-17", 10.0)], "NVDA": [("2021-07-20", 4.0), ("2024-06-10", 10.0)],
    "ODFL": [("2020-03-25", 1.5), ("2024-03-28", 2.0)], "ORLY": [("2025-06-10", 15.0)],
    "PANW": [("2022-09-14", 3.0), ("2024-12-16", 2.0)], "PCAR": [("2023-02-08", 1.5)], "SHOP": [("2022-06-29", 10.0)],
    "TSLA": [("2020-08-31", 5.0), ("2022-08-25", 3.0)], "WMT": [("2024-02-26", 3.0)],
    # former Nasdaq-100 members
    "CSGP": [("2021-06-28", 10.0)], "HSIC": [("2017-09-15", 2.0)], "NTES": [("2020-10-02", 5.0)],
    "SIRI": [("2024-09-10", 0.1)], "SMCI": [("2024-10-01", 10.0)], "TSCO": [("2024-12-20", 5.0)],
    "TTD": [("2021-06-17", 10.0)], "LCID": [("2025-09-02", 0.1)], "AZN": [("2026-02-02", 0.5)],
    "LBTYA": [("2024-11-13", 1 / 0.53)], "LBTYK": [("2024-11-13", 1 / 0.533)], "FI": [("2018-03-20", 2.0)],
    "NLOK": [("2020-02-03", 1 / 0.588)], "QRTEA": [("2020-09-15", 1 / 0.608)],
}
COST = 10.0
STOP_ADR, ARM_ADR, GIVEBACK = 0.3, 0.3, 0.35
LAST_ENTRY = 65  # bar closing 15:00
TICKER = os.environ.get("TICKER", "SNDK")
PERIODS = {"disc 26H1": ("2026-01-01", "2026-06-30"), "test 26H2": ("2026-07-01", "2026-12-31"),
           "test 2025": ("2025-01-01", "2025-12-31")}
if TICKER != "SNDK":
    PERIODS.update({"test 2024": ("2024-01-01", "2024-12-31"), "test 2023": ("2023-01-01", "2023-12-31")})
TESTS = [k for k in PERIODS if k.startswith("test")]


def load(t):
    z = np.load(f"{BARS}/{t}.npz")
    days, bars = z["days"], z["bars"].copy()
    events = SPLITS.get(t, [])
    if os.environ.get("AUTO_SPLITS") == "1" and t not in ("FI", "AZN", "NLOK", "QRTEA"):
        from auto_splits import splits_for
        events = splits_for(t, days, bars[:, 3, -1])
    for day, ratio in events:
        pre = days < np.datetime64(day)
        bars[pre, :4] /= ratio
        bars[pre, 4] *= ratio
    return days, bars


def sma(x, n):
    c = np.cumsum(np.insert(x, 0, 0.0))
    out = np.full(len(x), np.nan)
    out[n - 1:] = (c[n:] - c[:-n]) / n
    return out


def features(days, bars, qdays, qbars):
    nd = len(days)
    O, H, L, C, V = (bars[:, k] for k in range(5))
    flatC = C.reshape(-1)
    m5 = {n: sma(flatC, n).reshape(nd, 78) for n in (8, 20, 50, 200)}
    dc = C[:, -1]
    dma = {n: np.concatenate([[np.nan], sma(dc, n)[:-1]]) for n in (8, 20, 50, 200)}  # through yesterday
    dma_prev5 = {n: np.concatenate([[np.nan] * 6, sma(dc, n)[:-6]]) for n in (20, 50)}
    rng = H.max(1) - L.min(1)
    adr = pd.Series(rng).rolling(20).mean().shift(1).values
    pc = np.concatenate([[np.nan], dc[:-1]])
    ppc = np.concatenate([[np.nan, np.nan], dc[:-2]])
    p_rng = np.concatenate([[np.nan], rng[:-1]])
    p_loc = np.concatenate([[np.nan], ((dc - L.min(1)) / np.maximum(rng, 1e-9))[:-1]])
    vol_b = pd.DataFrame(V).rolling(20).mean().shift(1).values
    tp = (H + L + C) / 3
    vwap = np.cumsum(tp * V, 1) / np.maximum(np.cumsum(V, 1), 1)
    hmax, lmin = np.maximum.accumulate(H, 1), np.minimum.accumulate(L, 1)
    A = adr[:, None]
    orh = np.maximum.accumulate(H[:, :3], 1)[:, -1][:, None]
    orl = np.minimum.accumulate(L[:, :3], 1)[:, -1][:, None]
    bidx = np.arange(78)[None, :]

    def shift(x, k):
        y = np.full_like(x, np.nan)
        y[:, k:] = x[:, :-k]
        return y

    def roll_ext(x, k, f):
        return pd.DataFrame(x.reshape(-1)).rolling(k).agg(f).values.reshape(nd, 78)

    # QQQ aligned by day
    qi = {d: i for i, d in enumerate(qdays)}
    qmove = np.full((nd, 78), np.nan)
    q_above20 = np.full(nd, np.nan)
    qdc = qbars[:, 3, -1]
    q20 = np.concatenate([[np.nan], sma(qdc, 20)[:-1]])
    qadr = pd.Series(qbars[:, 1].max(1) - qbars[:, 2].min(1)).rolling(20).mean().shift(1).values
    for i, d in enumerate(days):
        j = qi.get(d)
        if j is not None and j > 0:
            qmove[i] = (qbars[j, 3] - qbars[j, 0, 0]) / qadr[j]
            q_above20[i] = float(qdc[j - 1] > q20[j])

    stack5 = sum((a > b).astype(float) for a, b in [(C, m5[8]), (m5[8], m5[20]), (m5[20], m5[50]), (m5[50], m5[200])])
    dstack = sum((a > b).astype(float) for a, b in [(pc, dma[8]), (dma[8], dma[20]), (dma[20], dma[50]), (dma[50], dma[200])])
    F = {
        "tod": np.broadcast_to(np.digitize(bidx, [1, 6, 18, 42]), (nd, 78)).astype(float),  # 0=09:35,1=-10:00,2=-11:00,3=-13:00,4=after
        "ma5_stack": stack5,
        "ma5_d8": (C - m5[8]) / A, "ma5_d20": (C - m5[20]) / A, "ma5_d50": (C - m5[50]) / A, "ma5_d200": (C - m5[200]) / A,
        "ma5_20slope": (m5[20] - shift(m5[20], 6)) / A,
        "ma5_8x20": np.sign(m5[8] - m5[20]),
        "dma_stack": np.broadcast_to(dstack[:, None], (nd, 78)),
        "dma_d8": (C - dma[8][:, None]) / A, "dma_d20": (C - dma[20][:, None]) / A,
        "dma_d50": (C - dma[50][:, None]) / A, "dma_d200": (C - dma[200][:, None]) / A,
        "dma20_slope": np.broadcast_to(((dma[20] - dma_prev5[20]) / adr)[:, None], (nd, 78)),
        "dma50_slope": np.broadcast_to(((dma[50] - dma_prev5[50]) / adr)[:, None], (nd, 78)),
        "vwap_d": (C - vwap) / A,
        "day_move": (C - O[:, :1]) / A,
        "range_pos": (C - lmin) / np.maximum(hmax - lmin, 1e-9),
        "off_high": (hmax - C) / A, "off_low": (C - lmin) / A,
        "or_pos": np.where(bidx < 2, np.nan, np.where(C > orh, 1.0, np.where(C < orl, -1.0, 0.0))),
        "mom3": (C - shift(C, 3)) / A, "mom12": (C - shift(C, 12)) / A,
        "compress6": (roll_ext(H, 6, "max") - roll_ext(L, 6, "min")) / A,
        "brk12": np.where(C > shift(roll_ext(H, 12, "max"), 1), 1.0, np.where(C < shift(roll_ext(L, 12, "min"), 1), -1.0, 0.0)),
        "body": (C - O) / np.maximum(H - L, 1e-9),
        "low_wick": (np.minimum(O, C) - L) / np.maximum(H - L, 1e-9),
        "relvol": V / vol_b,
        "gap": np.broadcast_to(((O[:, 0] - pc) / adr)[:, None], (nd, 78)),
        "prev_ret": np.broadcast_to(((pc - ppc) / adr)[:, None], (nd, 78)),
        "prev_loc": np.broadcast_to(p_loc[:, None], (nd, 78)),
        "prev_rng": np.broadcast_to((p_rng / adr)[:, None], (nd, 78)),
        "qqq_move": qmove,
        "qqq_ma20": np.broadcast_to(q_above20[:, None], (nd, 78)),
    }
    return F, adr


def outcomes(C, adr):
    """R[dir][exit]: (days, 78) net bps for an entry at each bar close."""
    nd = len(C)
    R = {d: {"trail": np.full((nd, 78), np.nan), "eod": np.full((nd, 78), np.nan)} for d in (1, -1)}
    for i in range(nd):
        if np.isnan(adr[i]):
            continue
        a = adr[i]
        for b in range(LAST_ENTRY + 1):
            p = C[i, b]
            for d in (1, -1):
                path = d * (C[i, b + 1:] - p)
                hit = np.flatnonzero(path <= -STOP_ADR * a)
                i_stop = hit[0] if len(hit) else len(path)
                peak = np.maximum.accumulate(path)
                gb = np.flatnonzero((peak >= ARM_ADR * a) & (path <= peak * (1 - GIVEBACK)))
                i_gb = gb[0] if len(gb) else len(path)
                e = min(i_stop, len(path) - 1)
                t = min(i_stop, i_gb, len(path) - 1)
                R[d]["eod"][i, b] = path[e] / p * 1e4 - COST
                R[d]["trail"][i, b] = path[t] / p * 1e4 - COST
    return R


def atoms(F, disc_mask):
    """(name, bool matrix) per feature tercile / category."""
    out = []
    for k, x in F.items():
        vals = x[disc_mask][:, :LAST_ENTRY + 1]
        vals = vals[~np.isnan(vals)]
        u = np.unique(vals)
        if len(u) <= 6:
            for v in u:
                out.append((k, f"{k}={v:g}", x == v))
            continue
        q1, q2 = np.quantile(vals, [1 / 3, 2 / 3])
        out += [(k, f"{k}<{q1:.2f}", x < q1), (k, f"{k}[{q1:.2f},{q2:.2f})", (x >= q1) & (x < q2)), (k, f"{k}>={q2:.2f}", x >= q2)]
    return out


def first_trigger(mask):
    m = mask[:, :LAST_ENTRY + 1]
    has = m.any(1)
    return np.where(has, m.argmax(1), -1)


def main():
    days, bars = load(TICKER)
    qdays, qbars = load("QQQ")
    F, adr = features(days, bars, qdays, qbars)
    R = outcomes(bars[:, 3], adr)
    per = {k: (days >= np.datetime64(a)) & (days <= np.datetime64(b)) & ~np.isnan(adr) for k, (a, b) in PERIODS.items()}
    disc = per["disc 26H1"]
    A = atoms(F, disc)
    print(f"{TICKER} sessions: " + ", ".join(f"{k} {v.sum()}" for k, v in per.items()) + f"; {len(A)} atoms")

    rows_idx = np.arange(len(days))
    # unconditional per-bar mean in discovery = time-of-day drift control
    base = {(d, e): np.nanmean(R[d][e][disc], axis=0) for d in (1, -1) for e in ("trail", "eod")}

    def evaluate(mask):
        fb = first_trigger(mask)
        res = {}
        for (d, e) in base:
            for pk, pm in per.items():
                sel = pm & (fb >= 0)
                r = R[d][e][rows_idx[sel], fb[sel]]
                res[(d, e, pk)] = (len(r), np.nanmean(r) if len(r) else np.nan, np.nanstd(r) if len(r) else np.nan,
                                   np.nanmean(base[(d, e)][fb[sel]]) if len(r) else np.nan, np.nanmean(r > 0) if len(r) else np.nan)
        return res

    rules = [(n, m) for _, n, m in A]
    rules += [(f"{n1} & {n2}", m1 & m2) for (k1, n1, m1), (k2, n2, m2) in itertools.combinations(A, 2) if k1 != k2]
    print(f"{len(rules)} rules x 2 directions x 2 exits")
    out = []
    for name, mask in rules:
        res = evaluate(mask)
        for (d, e) in base:
            n, mu, sd, ctrl, win = res[(d, e, "disc 26H1")]
            if n < 25:
                continue
            row = dict(rule=name, dir="long" if d > 0 else "short", exit=e, n_disc=n, disc=mu, t_disc=mu / sd * np.sqrt(n) if sd > 0 else 0,
                       win_disc=win, ctrl_disc=ctrl)
            for pk in TESTS:
                n2, mu2, _, ctrl2, win2 = res[(d, e, pk)]
                row.update({f"n_{pk}": n2, pk: mu2, f"win_{pk}": win2})
            out.append(row)
    df = pd.DataFrame(out)
    df.to_pickle(f"{TICKER.lower()}_rules.pkl")
    print(f"{len(df)} rule x direction x exit combos with >= 25 discovery trades")

    # baselines
    print("\nBaselines (net bps per trade): every day at a fixed time")
    for b, lab in [(0, "09:35"), (2, "09:45"), (11, "10:30"), (35, "12:30"), (59, "14:30")]:
        line = []
        for pk, pm in per.items():
            for d in (1, -1):
                line.append(f"{pk} {'L' if d > 0 else 'S'} {np.nanmean(R[d]['eod'][pm, b]):+.0f}/{np.nanmean(R[d]['trail'][pm, b]):+.0f}")
        print(f"  {lab} (eod/trail): " + "  ".join(line))

    # how many top discovery rules survive, vs all rules
    for lab, d0 in [("all", df), ("t_disc >= 3", df[df.t_disc >= 3]), ("top 50 by t_disc", df.nlargest(50, "t_disc")),
                    ("top 50 by disc mean (t >= 2)", df[df.t_disc >= 2].nlargest(50, "disc"))]:
        parts = [f"{pk} {d0[pk].mean():+.1f} ({np.mean(d0[pk] > 0):.0%} +)" for pk in TESTS]
        allpos = np.mean(np.all([d0[pk] > 0 for pk in TESTS], axis=0))
        print(f"\n{lab}: {len(d0)} combos; disc {d0.disc.mean():+.1f}; " + "; ".join(parts) + f"; positive in every test {allpos:.0%}")
    cond = (df.t_disc >= 2.5)
    for pk in TESTS:
        cond &= (df[pk] > 20) & (df[f"n_{pk}"] >= 15)
    keep = df[cond]
    keep = keep.assign(min_all=keep[["disc"] + TESTS].min(axis=1)).sort_values("min_all", ascending=False)
    pd.set_option("display.width", 300)
    cols = ["rule", "dir", "exit", "n_disc", "disc", "t_disc", "win_disc"] + [c for pk in TESTS for c in (f"n_{pk}", pk, f"win_{pk}")]
    print(f"\nRules with t_disc >= 2.5 and > +20 bps in every test: {len(keep)}")
    print(keep[cols].head(40).round(2).to_string(index=False))


if __name__ == "__main__":
    main()
