"""Grid: selection set x ORB variant x sizing; spread-based cost = spr20 + 5 bps RT (min 5). Rank on 2017-24, check 25-26."""
import numpy as np, pandas as pd
import lib
s = lib.sessions()
o = pd.read_pickle("orb2_all.pkl")
spr = pd.read_pickle("spread.pkl")[["ticker", "day", "spr20"]]
feat = s[["ticker", "day", "month", "year", "v0r", "adr_pct", "gap", "m0", "pma50", "r63", "r126", "dv20", "q_pma50", "or0"]]
x = o.merge(feat, on=["ticker", "day"]).merge(spr, on=["ticker", "day"], how="left")
x["cost"] = np.maximum(5, x.spr20.fillna(10) + 5)
x.to_pickle("orb2_x.pkl")
mf = lib.month_features(s)
u = pd.read_pickle("universe.pkl").drop_duplicates(["month", "ticker"])
mf = mf.merge(u[["month", "ticker"]].rename(columns={"month": "next_month"}), on=["next_month", "ticker"])
mf = mf[mf.dv20 > 50e6]
def monthly(score, N=10, filt=None):
    m = mf if filt is None else mf[filt(mf)]
    return m.dropna(subset=[score]).sort_values(score, ascending=False).groupby("next_month").head(N)[["next_month", "ticker"]].rename(columns={"next_month": "month"})
mf["adr_mom"] = mf.adr_pct.rank(pct=True) + mf.r126c.rank(pct=True)
SEL = {
    "adr10": ("m", monthly("adr_pct")), "adr5": ("m", monthly("adr_pct", 5)), "adr20": ("m", monthly("adr_pct", 20)),
    "mom126_10": ("m", monthly("r126c")), "mom63_10": ("m", monthly("r63c")),
    "adrmom10": ("m", monthly("adr_mom")),
    "adr10_up": ("m", monthly("adr_pct", filt=lambda m: m.r126c > 0)),
    "inplay5": ("d", 5), "inplay10": ("d", 10), "inplay20": ("d", 20),
}
def picks(kind, v):
    if kind == "m":
        return x.merge(v, on=["month", "ticker"])
    y = x[(x.v0r >= 1) & (x.dv20 > 50e6)]
    return y.sort_values("v0r", ascending=False).groupby("day").head(v)
VAR = [f"or{K}{m}_{e}" for K in (1, 3, 6) for m in ("dir", "any") for e in ("eod", "t2", "t4", "be")]
rows = []
for sn, (kind, v) in SEL.items():
    d = picks(kind, v)
    for var in VAR:
        p = var.rsplit("_", 1)[0]
        z = d.dropna(subset=[var])
        for sz in ("fixed", "risk"):
            if sz == "fixed":
                w = np.ones(len(z))
            else:
                w = np.clip(100.0 / z[p + "_risk"].clip(lower=1), 0.25, 4.0)  # $10k at 100 bps risk
            net = (z[var] - z.cost) / 1e4 * 1e4 * w  # $ per trade at $10k base
            t = pd.Series(net.values, index=z.year.values).groupby(level=0).sum().reindex(range(2017, 2027)).fillna(0) / 1000
            rows.append(dict(sel=sn, var=var, size=sz, n_yr=len(z) / 10, gross=z[var].mean(), cost=z.cost.mean(),
                             avg_w=w.mean(), k17_24=t.loc[2017:2024].sum(), pos17_24=(t.loc[2017:2024] > 0).sum(),
                             worst17_24=t.loc[2017:2024].min(), k2025=t[2025], k2026=t[2026],
                             **{f"y{y}": t[y] for y in range(2017, 2027)}))
R = pd.DataFrame(rows)
R.to_pickle("grid.pkl")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
cols = ["sel", "var", "size", "n_yr", "gross", "cost", "avg_w", "k17_24", "pos17_24", "worst17_24", "k2025", "k2026"]
R["score"] = R.k17_24 / R.avg_w  # per unit of average size
print("top 40 by 2017-24 net $k (per avg size), with 25/26 out of sample:")
print(R.sort_values("score", ascending=False)[cols].head(40).round(1).to_string(index=False))
print("\nconfigs positive in >= 7 of 8 years 2017-24:", (R.pos17_24 >= 7).sum(), "of", len(R))
q = R[R.pos17_24 >= 7]
print("their 2025 >0:", (q.k2025 > 0).mean().round(2), " 2026 >0:", (q.k2026 > 0).mean().round(2))
print("all configs 2025>0:", (R.k2025 > 0).mean().round(2), " 2026>0:", (R.k2026 > 0).mean().round(2))
print("rank corr score(17-24) vs 2025+2026:", R.score.corr(R.k2025 + R.k2026, method="spearman").round(2))
