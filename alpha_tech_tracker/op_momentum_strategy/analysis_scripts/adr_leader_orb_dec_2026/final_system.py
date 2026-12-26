"""Final candidate: ADR-leader narrow-range ORB.
Watch list: each month-end, top N names by ADR% (20-day mean high-low range / close) in the point-in-time universe
(S&P 500 + Nasdaq-100 members on that date + liquid pool / mid caps), 20-day $ volume > $50M, ADR% between AMIN and 15%.
Daily rule per name: first 5-min bar (09:30-09:35) sets the opening range (OR).  Trade only if OR range <= K x ADR (known at
09:35).  Stop-entry only on the side of the first bar's colour (green -> buy stop at OR high; red -> sell stop at OR low),
valid until 15:00.  Stop at the other side of the OR.  Exit at the close (MOC).
Costs: real quoted spreads on the system's trades (lib.final_cost) + EXTRA bps.
Sizing: fixed $10k notional, or risk: $RISK per trade / stop distance, capped at CAPX x $10k.
usage: final_system.py N K [EXTRA] [AMIN]"""
import sys
import numpy as np, pandas as pd
import lib
N = int(sys.argv[1]); K = float(sys.argv[2]); EXTRA = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
AMIN = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
V = "or1any_eod"
x = pd.read_pickle("orb2_x.pkl").dropna(subset=[V])
x["stopped"] = x[V] <= -0.98 * x.or1any_risk
x["c"] = lib.final_cost(x.year.values, x.stopped.values) + EXTRA
x["net"] = x[V] - x.c
s = lib.sessions(); mf = lib.month_features(s)
u = pd.read_pickle("universe.pkl").drop_duplicates(["month", "ticker"])
mf = mf.merge(u[["month", "ticker"]].rename(columns={"month": "next_month"}), on=["next_month", "ticker"])
m = mf[(mf.dv20 > 50e6) & (mf.adr_pct < 0.15) & (mf.adr_pct >= AMIN)]
wl = m.sort_values("adr_pct", ascending=False).groupby("next_month").head(N)[["next_month", "ticker", "adr_pct"]].rename(columns={"next_month": "month", "adr_pct": "wl_adr"})
d = x.merge(wl[["month", "ticker"]], on=["month", "ticker"])
d = d[(np.sign(d.m0) * d.or1any_d > 0) & (d.or0 <= K)]
# sizing
RISK, CAPX = 100.0, 5.0  # $100 risk at the stop (= 1% of $10k), notional capped at 5 x $10k
stop_frac = (d.or0 * d.adr_pct).clip(lower=1e-4)
d["w_risk"] = np.minimum(RISK / (stop_frac * 10_000), CAPX)
d["pnl_fixed"] = d.net  # $ at $10k
d["pnl_risk"] = d.net * d.w_risk
days = pd.DatetimeIndex(sorted(s[(s.ticker == "QQQ") & (s.year >= 2017)].day.unique()))
pd.set_option("display.width", 250)
out = {}
for col in ("pnl_fixed", "pnl_risk"):
    daily = d.groupby("day")[col].sum().reindex(days).fillna(0)
    eq = daily.cumsum()
    yr = daily.groupby(daily.index.year).sum()
    mo = daily.groupby(daily.index.strftime("%Y-%m")).sum()
    out[col] = dict(daily=daily, yr=yr, dd=(eq - eq.cummax()).min(), sharpe=daily.mean() / daily.std() * np.sqrt(252),
                    mpos=(mo > 0).mean(), mpos2526=(mo[mo.index >= "2025"] > 0).mean())
T = pd.DataFrame({"trades": d.groupby("year").size(), "win%": d.groupby("year").net.apply(lambda z: (z > 0).mean() * 100).round(0),
                  "gross bps": d.groupby("year")[V].mean().round(1), "cost bps": d.groupby("year").c.mean().round(1),
                  "net bps": d.groupby("year").net.mean().round(1),
                  "fixed $k": (out["pnl_fixed"]["yr"] / 1000).round(1), "risk-sized $k": (out["pnl_risk"]["yr"] / 1000).round(1),
                  "avg notional (risk) $k": (d.groupby("year").w_risk.mean() * 10).round(1)})
print(f"N={N} K={K} extra={EXTRA} amin={AMIN}: {len(d)} trades, {d.ticker.nunique()} tickers")
print(T.to_string())
for col in out:
    o = out[col]
    print(f"{col}: total ${o['daily'].sum():,.0f}  maxDD ${o['dd']:,.0f}  sharpe {o['sharpe']:.2f}  months+ {o['mpos']:.0%}  (2025-26 {o['mpos2526']:.0%})")
d.to_pickle(f"final_N{N}_K{K}_x{EXTRA}_a{AMIN}.pkl")
wl.to_pickle(f"final_watchlist_N{N}.pkl")
