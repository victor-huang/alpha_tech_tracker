"""Even slots from a set capital: whole shares rounded down, on the book's real trades and raw prices."""
import numpy as np, pandas as pd
P = pd.read_pickle("picks.pkl"); P["y"] = P.day.dt.year
def stats(x):
    d = x.groupby(P.day).sum(); eq = d.cumsum(); m = d.resample("M").sum()
    return x.sum(), (eq - eq.cummax()).min(), d.min(), f"{(m > 0).sum()}/{(m != 0).sum()}"
for cap in (10000, 30000):
    slot = cap / 3
    sh = np.floor(slot / P.entry_raw); used = sh * P.entry_raw
    ideal, real = slot * P.pct / 100, used * P.pct / 100
    for nm, x in (("no rounding", ideal), ("whole shares", real)):
        t, dd, wd, mp = stats(x); print(f"capital ${cap:,} slot ${slot:,.0f} {nm:12s}: P&L ${t:,.0f}, max DD ${dd:,.0f} ({dd/cap:.1%}), worst day ${wd:,.0f} ({wd/cap:.1%}), months+ {mp}, "
                                     f"2020-23 ${x[P.y<=2023].sum():,.0f} = ${x[P.y<=2023].mean():.1f}/trade, 2026 ${x[P.y==2026].sum():,.0f}")
    idle = 1 - used / slot
    print(f"   cannot buy one share: {int((sh == 0).sum())} trades; idle part of a slot: mean {idle.mean():.1%}, 2026 {idle[P.y==2026].mean():.1%}, worst {idle.max():.1%} ({P.key[idle.idxmax()]} at ${P.entry_raw[idle.idxmax()]:,.0f})")
    print("   mean idle by rule, 2026:", (idle[P.y == 2026].groupby(P.key).mean() * 100).round(1).to_dict())
