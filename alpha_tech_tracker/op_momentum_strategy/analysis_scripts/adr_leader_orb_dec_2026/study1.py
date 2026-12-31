"""Rule family x selection set x year. Selection sets: hindsight (each year's top 20 by full-year return in the universe)
and point-in-time monthly sets (top 20 by a trailing score at the prior month-end). $10k a trade, 10 bps RT."""
import sys
import numpy as np, pandas as pd
import lib, rules
STOP = sys.argv[1] if len(sys.argv) > 1 else "s3"
s = lib.sessions()
u = pd.read_pickle("universe.pkl").drop_duplicates(["month", "ticker"])
mf = lib.month_features(s)
mf = mf.merge(u[["month", "ticker"]].rename(columns={"month": "next_month"}), on=["next_month", "ticker"])
mf = mf[(mf.dv20 > 20e6) & (mf.adr_pct > 0)]
mf["tq"] = (mf.r252c - mf.r21c) / (mf.adr_pct * np.sqrt(252))
sel = {}
def topn(score, n=20, filt=None):
    x = mf if filt is None else mf[filt(mf)]
    x = x.dropna(subset=[score])
    return x.sort_values(score, ascending=False).groupby("next_month").head(n)[["next_month", "ticker"]]
sel["mom63"] = topn("r63c")
sel["mom126"] = topn("r126c")
sel["adr"] = topn("adr_pct")
sel["mom63_up200"] = topn("r63c", filt=lambda x: x.pma200 > 0)
sel["tq_up200"] = topn("tq", filt=lambda x: x.pma200 > 0)
sel["adr_up50"] = topn("adr_pct", filt=lambda x: (x.pma50 > 0) & (x.r63c > 0))
# hindsight: year's top 20 by calendar-year return among the January universe
yr = s.groupby(["ticker", "year"]).c2c.apply(lambda x: np.expm1(np.log1p(x / 1e4).sum())).rename("yret").reset_index()
jan = u[u.month.str.endswith("-01")].assign(year=lambda x: x.month.str[:4].astype(int))
yr = yr.merge(jan[["year", "ticker"]], on=["year", "ticker"])
hs = yr.sort_values("yret", ascending=False).groupby("year").head(20)
months = pd.DataFrame({"next_month": sorted(s.month.unique())}); months["year"] = months.next_month.str[:4].astype(int)
sel["HINDSIGHT"] = hs.merge(months, on="year")[["next_month", "ticker"]]
pd.to_pickle(sel, "sel_study1.pkl")
pd.set_option("display.width", 250)
allp = []
for sn, sl in sel.items():
    x = s.merge(sl.rename(columns={"next_month": "month"}), on=["month", "ticker"])
    x = x[x.year >= 2017]
    R = rules.R(x)
    rows = {}
    for rn, (d, en) in R.items():
        p = lib.pnl(d, x, en, STOP)
        p[d == 0] = np.nan
        t = pd.DataFrame({"p": p, "y": x.year}).dropna().groupby("y").p.sum() / 1000
        rows[rn] = t
        allp.append(pd.DataFrame({"sel": sn, "rule": rn, "y": x.year.values, "p": p.values, "ticker": x.ticker.values, "day": x.day.values}).dropna())
    t = pd.DataFrame(rows).T.round(1)
    t["17-24"] = t.loc[:, 2017:2024].sum(1); t["pos17-24"] = (t.loc[:, 2017:2024] > 0).sum(1)
    print(f"\n=== {sn}  ({len(x)} sessions)  $k by year, stop={STOP}")
    print(t.to_string())
pd.concat(allp).to_pickle(f"study1_trades_{STOP}.pkl")
