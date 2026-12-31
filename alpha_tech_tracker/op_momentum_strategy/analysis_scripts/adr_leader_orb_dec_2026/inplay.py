"""Stocks in play (Zarattini/Barbon/Aziz 2024 style): each day, from the point-in-time universe, names with dv20 > $20M,
ranked by the first 5-min bar's volume vs its 20-session average (v0r >= 1); top N. Then ORB / drive variants.
usage: inplay.py N [min_adr_pct]"""
import sys
import numpy as np, pandas as pd
import lib, sim_orb
N = int(sys.argv[1]) if len(sys.argv) > 1 else 20
MINADR = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
s = lib.sessions()
u = pd.read_pickle("universe.pkl").drop_duplicates(["month", "ticker"])
x = s.merge(u[["month", "ticker"]], on=["month", "ticker"])
x = x[(x.dv20 > 20e6) & (x.v0r >= 1) & (x.adr_pct >= MINADR) & (x.m0 != 0) & (x.year >= 2017)]
picks = x.sort_values("v0r", ascending=False).groupby("day").head(N)
r = sim_orb.run(picks[["ticker", "day", "adr_pct"]])
r = r.merge(picks[["ticker", "day", "v0r", "adr_pct", "gap", "m0", "pma50", "q_m0", "q_pma50"]], on=["ticker", "day"])
r = r[r.price >= 5]
r.to_pickle(f"inplay_N{N}_a{MINADR}.pkl")
r["year"] = pd.to_datetime(r.day).dt.year
cols = [c for c in r.columns if c.startswith(("orb_", "drive_"))]
pd.set_option("display.width", 250)
for cost in (5, 10):
    t = r.groupby("year")[cols].apply(lambda g: ((g - cost) / 1e4 * 1e4).sum() / 1000).round(1)
    t.loc["17-24"] = t.loc[2017:2024].sum(); t.loc["pos17-24"] = (t.loc[2017:2024] > 0).sum()
    print(f"\n=== in play top {N}, min ADR {MINADR}: $k at $10k/trade, cost {cost} bps RT; trades/yr ~{len(r)/10:.0f}")
    print(t.to_string())
print("\nmean gross bps:", r[cols].mean().round(1).to_dict())
