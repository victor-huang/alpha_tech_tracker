"""09:35 drive: what to do when the first bar's direction fails, and entry variants.
Base: first 5-min bar's direction at its close; stop 0.3 ADR (close basis); exit per ticker (SNDK eod, CRWV trail 0.4 ADR).
A. after the stop: none / reverse / re-enter original side on a break of the day's extreme / either-side breakout
B. entry variants: min first-bar size, 2-bar confirm (09:40), 15-min direction (09:45), gap agree / disagree
C. recent-results switch: trailing 20-session drive P&L < 0 -> skip / reverse
$10k per trade, 10 bps RT. Periods: 26H1 find, 26H2 check, 2025.
usage: drive_fallback.py [TICKERS...]
"""
import sys

import numpy as np
import pandas as pd

import sndk_patterns as sp

COST = 10.0
TICKERS = sys.argv[1:] or ["SNDK", "CRWV", "MRNA", "SPOT", "AMD"]
TRAIL = {"SNDK": None, "CRWV": 0.4}
LAST = 65


def ride(c, b0, d, a, trail, stop=0.3):
    """Hold from close b0 in direction d. Returns (exit bar, bps gross, stopped?)."""
    best = 0.0
    for b in range(b0 + 1, len(c)):
        g = d * (c[b] - c[b0]); best = max(best, g)
        if g <= -stop * a:
            return b, d * (c[b] / c[b0] - 1) * 1e4, True
        if trail is not None and best > 0 and g <= best - trail * a:
            return b, d * (c[b] / c[b0] - 1) * 1e4, False
    return len(c) - 1, d * (c[-1] / c[b0] - 1) * 1e4, False


def day_rules(o, h, l, c, a, prev_close, trail):
    out = {}
    d0 = int(np.sign(c[0] - o[0]))
    if d0 == 0:
        return out
    bs, p, stopped = ride(c, 0, d0, a, trail)
    base = [p - COST]
    out["base"] = base
    out["_rev"] = [ride(c, 0, -d0, a, trail)[1] - COST]
    # A. fallbacks after the stop
    for name in ["A:reverse", "A:re-enter same side", "A:next breakout"]:
        tr = list(base)
        if stopped and bs <= LAST:
            if name == "A:reverse":
                _, p2, _ = ride(c, bs, -d0, a, trail); tr.append(p2 - COST)
            else:
                for b in range(bs + 1, LAST + 1):
                    hi, lo = h[:b].max(), l[:b].min()
                    if name == "A:re-enter same side":
                        sig = d0 if d0 * (c[b] - (hi if d0 > 0 else lo)) > 0 else 0
                    else:
                        sig = 1 if c[b] > hi else (-1 if c[b] < lo else 0)
                    if sig:
                        _, p2, _ = ride(c, b, sig, a, trail); tr.append(p2 - COST)
                        break
        out[name] = tr
    # B. entry variants
    fb = abs(c[0] - o[0]) / a
    for k in (0.05, 0.1, 0.15):
        out[f"B:first bar >= {k} ADR"] = base if fb >= k else []
    out["B:first bar < 0.1 ADR only"] = base if fb < 0.1 else []
    d1 = int(np.sign(c[1] - o[1]))
    out["B:2-bar confirm 09:40"] = [ride(c, 1, d0, a, trail)[1] - COST] if d1 == d0 else []
    out["B:2nd bar decides 09:40"] = [ride(c, 1, int(np.sign(c[1] - o[0])), a, trail)[1] - COST] if c[1] != o[0] else []
    d15 = int(np.sign(c[2] - o[0]))
    out["B:15-min direction 09:45"] = [ride(c, 2, d15, a, trail)[1] - COST] if d15 else []
    if prev_close is not None:
        gap = int(np.sign(o[0] - prev_close))
        out["B:first bar agrees with gap"] = base if gap == d0 else []
        out["B:first bar against gap"] = base if gap == -d0 else []
    return out


def main():
    rows = []
    for t in TICKERS:
        days, bars = sp.load(t)
        O, H, L, C = (bars[:, k] for k in range(4))
        adr = pd.Series(H.max(1) - L.min(1)).rolling(20).mean().shift(1).values
        trail = TRAIL.get(t)
        base_hist = []
        for i in np.flatnonzero((days >= np.datetime64("2025-01-01")) & ~np.isnan(adr)):
            if np.isnan(C[i]).any():
                continue
            day = pd.Timestamp(days[i])
            r = day_rules(O[i], H[i], L[i], C[i], adr[i], C[i - 1, -1] if i > 0 else None, trail)
            b = sum(r.get("base", []))
            recent = sum(base_hist[-20:]) if len(base_hist) >= 20 else None
            r["C:skip when last 20 < 0"] = r.get("base", []) if recent is None or recent >= 0 else []
            r["C:reverse when last 20 < 0"] = r.get("base", []) if recent is None or recent >= 0 else r.get("_rev", [])
            r.pop("_rev", None)
            base_hist.append(b)
            p = "2025" if day.year == 2025 else ("26H1 find" if day.month <= 6 else "26H2 check")
            for k, v in r.items():
                rows.append((t, day, p, k, sum(v), len(v)))
    df = pd.DataFrame(rows, columns=["ticker", "day", "period", "rule", "bps", "n"])
    df["usd"] = df.bps  # $10k per trade: 1 bps = $1
    pd.set_option("display.width", 250)
    P = ["26H1 find", "26H2 check", "2025"]
    tab = df.pivot_table(index="rule", columns=["ticker", "period"], values="usd", aggfunc="sum").fillna(0)
    order = ["base"] + sorted(i for i in tab.index if i != "base")
    for t in TICKERS:
        x = tab[t].reindex(columns=P).loc[order]
        x["trades"] = df[df.ticker == t].groupby("rule").n.sum().reindex(order)
        x["vs base find"] = x["26H1 find"] - x.loc["base", "26H1 find"]
        x["vs base check"] = x["26H2 check"] - x.loc["base", "26H2 check"]
        x["vs base 2025"] = x["2025"] - x.loc["base", "2025"]
        print(f"\n=== {t} ($ on $10k a trade, after {COST:g} bps RT; exit {'trail ' + str(TRAIL[t]) + ' ADR' if TRAIL.get(t) else 'close'}, stop 0.3 ADR)")
        print(x.round(0).to_string())
    both = tab[["SNDK", "CRWV"]].T.groupby(level="period").sum().T.reindex(columns=P).loc[order] if "CRWV" in TICKERS else None
    if both is not None:
        both["total"] = both.sum(1)
        for c_ in P:
            both[c_ + " Δ"] = both[c_] - both.loc["base", c_]
        print("\n=== SNDK + CRWV combined\n", both.round(0).to_string())
    df.to_pickle("drive_fallback.pkl")


if __name__ == "__main__":
    main()
