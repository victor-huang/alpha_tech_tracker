"""Monthly $ P&L of the 09:35 drive book: SNDK drive/eod + CRWV drive/trail.4, $10k a trade, 10 bps RT, from
wave_swing_trades.pkl (run wave_swing.py first). Prints 2026 and 2025: months, halves, drawdown, compounded, cost sensitivity."""
import numpy as np
import pandas as pd

PICK = {"SNDK": "drive/eod", "CRWV": "drive/trail.4"}
all_tr = pd.read_pickle("wave_swing_trades.pkl")
for year in (2026, 2025):
    tr = all_tr[all_tr.day.dt.year == year]
    x = pd.concat([tr[(tr.ticker == t) & (tr.rule == r)] for t, r in PICK.items()])
    d = x.pivot_table(index="day", columns="ticker", values="bps", aggfunc="sum").fillna(0)[list(PICK)]  # 1 bps = $1 on $10k
    d["both"] = d.sum(1)
    mon = d.groupby(d.index.strftime("%m")).sum()
    if year == 2026:
        mon.loc["H1"] = d[d.index < "2026-07-01"].sum(); mon.loc["H2"] = d[d.index >= "2026-07-01"].sum()
    mon.loc["total"] = d.sum()
    print(f"\n=== {year}\n", mon.round(0).to_string())
    for c in d.columns:
        cum = d[c].cumsum()
        print(f"{c}: max drawdown ${(cum - cum.cummax()).min():,.0f}, worst day ${d[c].min():,.0f}, best day ${d[c].max():,.0f}")
    for t in PICK:
        r = x[x.ticker == t].groupby("day").bps.sum() / 1e4
        print(f"{t}: trades {len(x[x.ticker == t])}, win {100 * (x[x.ticker == t].bps > 0).mean():.0f}%, "
              f"$10k compounded -> ${10000 * np.prod(1 + r):,.0f}, at 0 bps ${x[x.ticker == t].bps.sum() + 10 * len(x[x.ticker == t]):,.0f}, "
              f"at 20 bps ${x[x.ticker == t].bps.sum() - 10 * len(x[x.ticker == t]):,.0f}")
