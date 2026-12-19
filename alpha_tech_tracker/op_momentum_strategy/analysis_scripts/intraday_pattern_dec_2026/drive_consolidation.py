"""Does the 09:35 drive work worse when the DAILY chart is consolidating?  What to do on those days instead?
Daily bars = regular session built from the 5-min bars (split-adjusted). Every measure uses sessions before today only.
Consolidation = the measure's 'sideways' third, cut points from 26H1 pooled over all tickers (measures are scale-free).
On consolidation days: skip / fade the first bar / only trade an intraday break of the 10-day box (hold to close).
$10k per trade, 10 bps RT. Periods: 26H1 find, 26H2 check, 2025.
usage: drive_consolidation.py [TICKERS...]
"""
import sys

import numpy as np
import pandas as pd

import sndk_patterns as sp
from drive_fallback import COST, TRAIL, ride

TICKERS = sys.argv[1:] or ["SNDK", "CRWV", "MRNA", "SPOT", "AMD"]
P = ["26H1 find", "26H2 check", "2025"]
# measure -> True if HIGH values mean consolidation
MEASURES = {"eff_ratio10": False, "chop14": True, "box10_adr": False, "adr5_20": False, "dist_ma20_adr": False,
            "ma20_slope_adr": False, "std20_adr": False}


def daily_measures(O, H, L, C):
    d = pd.DataFrame({"o": O[:, 0], "h": H.max(1), "l": L.min(1), "c": C[:, -1]})
    tr = pd.concat([d.h - d.l, (d.h - d.c.shift()).abs(), (d.l - d.c.shift()).abs()], axis=1).max(1)
    adr20 = (d.h - d.l).rolling(20).mean()
    m = pd.DataFrame(index=d.index)
    m["eff_ratio10"] = (d.c - d.c.shift(10)).abs() / d.c.diff().abs().rolling(10).sum()
    m["chop14"] = 100 * np.log10(tr.rolling(14).sum() / (d.h.rolling(14).max() - d.l.rolling(14).min())) / np.log10(14)
    m["box10_adr"] = (d.h.rolling(10).max() - d.l.rolling(10).min()) / adr20
    m["adr5_20"] = (d.h - d.l).rolling(5).mean() / adr20
    ma20 = d.c.rolling(20).mean()
    m["dist_ma20_adr"] = (d.c - ma20).abs() / adr20
    m["ma20_slope_adr"] = (ma20 - ma20.shift(5)).abs() / adr20
    m["std20_adr"] = d.c.rolling(20).std() / adr20
    rng = d.h - d.l
    m["nr7"] = (rng == rng.rolling(7).min()).astype(float)
    m["inside"] = ((d.h <= d.h.shift()) & (d.l >= d.l.shift())).astype(float)
    box_hi, box_lo = d.h.rolling(10).max(), d.l.rolling(10).min()
    m = m.shift(1)  # known before today's open
    m["box_hi"], m["box_lo"] = box_hi.shift(1), box_lo.shift(1)
    return m


def main():
    rows = []
    for t in TICKERS:
        days, bars = sp.load(t)
        O, H, L, C = (bars[:, k] for k in range(4))
        adr = pd.Series(H.max(1) - L.min(1)).rolling(20).mean().shift(1).values
        ms = daily_measures(O, H, L, C)
        trail = TRAIL.get(t)
        for i in np.flatnonzero((days >= np.datetime64("2025-01-01")) & ~np.isnan(adr)):
            o, h, l, c, a = O[i], H[i], L[i], C[i], adr[i]
            if np.isnan(c).any():
                continue
            d0 = int(np.sign(c[0] - o[0]))
            day = pd.Timestamp(days[i])
            base = ride(c, 0, d0, a, trail)[1] - COST if d0 else 0.0
            fade = ride(c, 0, -d0, a, trail)[1] - COST if d0 else 0.0
            brk = 0.0  # first close outside the 10-day box (from 09:35 to 15:00), hold to close, stop 0.3 ADR
            bh, bl = ms.box_hi[i], ms.box_lo[i]
            if not np.isnan(bh):
                for b in range(0, 66):
                    sig = 1 if c[b] > bh else (-1 if c[b] < bl else 0)
                    if sig:
                        brk = ride(c, b, sig, a, None)[1] - COST
                        break
            r = dict(ticker=t, day=day, period="2025" if day.year == 2025 else ("26H1 find" if day.month <= 6 else "26H2 check"),
                     base=base, fade=fade, brk=brk)
            r.update({k: ms[k].iloc[i] for k in list(MEASURES) + ["nr7", "inside"]})
            rows.append(r)
    df = pd.DataFrame(rows).dropna(subset=list(MEASURES))
    pd.set_option("display.width", 250)
    find = df[df.period == "26H1 find"]
    print("cut points (pooled 26H1, all tickers): consolidation third =",
          {k: (f">= {find[k].quantile(2 / 3):.2f}" if hi else f"<= {find[k].quantile(1 / 3):.2f}") for k, hi in MEASURES.items()})
    for k, hi in MEASURES.items():
        q = find[k].quantile(2 / 3) if hi else find[k].quantile(1 / 3)
        df["cons_" + k] = df[k] >= q if hi else df[k] <= q
    df["cons_nr7"] = df.nr7 == 1
    df["cons_inside"] = df.inside == 1
    df["cons_votes3"] = df[["cons_eff_ratio10", "cons_chop14", "cons_box10_adr"]].sum(1) >= 2
    flags = [c for c in df.columns if c.startswith("cons_")]

    print("\n=== 1. drive P&L per trade ($ on $10k) on consolidation days vs the rest, by ticker and period")
    for t in TICKERS:
        g = df[df.ticker == t]
        out = []
        for f in flags:
            row = {"measure": f[5:]}
            for p in P:
                x = g[g.period == p]
                row[p + " cons"] = x[x[f]].base.mean(); row[p + " rest"] = x[~x[f]].base.mean()
            row["share_cons"] = g[f].mean()
            row["worse in all 3"] = all(row[p + " cons"] < row[p + " rest"] for p in P)
            out.append(row)
        print(f"\n-- {t} (all days: " + ", ".join(f"{p} {g[g.period == p].base.mean():+.1f}" for p in P) + ")")
        print(pd.DataFrame(out).set_index("measure").round(1).to_string())

    print("\n=== 2. SNDK + CRWV total $ by period: what to do on consolidation days")
    sc = df[df.ticker.isin(["SNDK", "CRWV"])]
    res = []
    for f in flags:
        for act in ["skip", "fade", "box break"]:
            alt = {"skip": 0.0, "fade": sc.fade, "box break": sc.brk}[act]
            pnl = np.where(sc[f], alt, sc.base)
            s = pd.Series(pnl, index=sc.index).groupby(sc.period).sum().reindex(P)
            res.append(dict(measure=f[5:], on_cons=act, **s.to_dict()))
    r = pd.DataFrame(res)
    base = sc.groupby("period").base.sum().reindex(P)
    print("base (trade every day):", base.round(0).to_dict(), "total", round(base.sum()))
    for p in P:
        r[p + " Δ"] = r[p] - base[p]
    r["total Δ"] = r[[p + " Δ" for p in P]].sum(1)
    r["better in all 3"] = (r[[p + " Δ" for p in P]] > 0).all(1)
    print(r.sort_values("26H1 find Δ", ascending=False).round(0).to_string(index=False))

    print("\n=== 3. same, MRNA + SPOT + AMD (does skipping consolidation rescue the drive there?)")
    ot = df[df.ticker.isin(["MRNA", "SPOT", "AMD"])]
    base_o = ot.groupby("period").base.sum().reindex(P)
    print("base:", base_o.round(0).to_dict())
    res = []
    for f in flags:
        for act in ["skip", "box break"]:
            alt = 0.0 if act == "skip" else ot.brk
            s = pd.Series(np.where(ot[f], alt, ot.base), index=ot.index).groupby(ot.period).sum().reindex(P)
            res.append(dict(measure=f[5:], on_cons=act, **{p + " Δ": s[p] - base_o[p] for p in P}))
    r2 = pd.DataFrame(res); r2["better in all 3"] = (r2[[p + " Δ" for p in P]] > 0).all(1)
    print(r2.round(0).to_string(index=False))
    df.to_pickle("drive_consolidation.pkl")


if __name__ == "__main__":
    main()
