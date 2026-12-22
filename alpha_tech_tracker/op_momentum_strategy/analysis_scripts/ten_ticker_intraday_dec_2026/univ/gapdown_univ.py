"""Validate the cross-ticker rule on a point-in-time universe, 2017-01 .. 2026-12-11 (no ticker picked by its returns).

Rule (fixed before this test, from the 49-ticker scan): the stock gaps down more than 0.5 ADR (open vs prior close) on an
MA-down day (prior close < MA50, MA20 < MA50, MA50 falling over 10 sessions, all from prior closes) and its 09:30-10:00
move is up; buy at the 10:00 bar's close and hold to the 16:00 close. Candidate band: trailing 20-day ADR 4-7%.
Universe each month = leaders_dt/universe.pkl (S&P 500 + Nasdaq-100 members that day + 500 most liquid others + 300 mid
caps, decided at the prior month-end; delisted names included). Raw prior close >= $10, 20-day dollar volume >= $20M.
$10k a trade. Cost per round trip: (a) the study's max(15 bps, $0.01 tick + 5 bps); (b) real-quote cost by ADR from the
leader study (half the entry-minute NBBO spread + 3 bps slip, exit half spread + 3 bps), the larger of (a) and (b) used.
Also: which ADR band wins out of sample (yearly walk-forward), neighbours of every parameter, a placebo, the 49 tickers
already looked at removed, concentration, and capped books (max N trades a day)."""
import sys

import numpy as np
import pandas as pd

L = "/Users/victorhuang/work/alpha_tech_tracker/logs/stock_pattern_20261212/leaders_dt"
sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker/alpha_tech_tracker/op_momentum_strategy/analysis_scripts/adr_leader_orb_dec_2026")
import lib  # noqa: E402

pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
COLS = ["ticker", "day", "adr_pct", "gap", "m30", "m0", "dv20", "v30r", "e0935_L_ns", "e1000_L_ns", "e1000_L_s3",
        "e1000_L_s5", "e1030_L_ns", "e0945_L_ns"]
s = pd.read_pickle(f"{L}/sessions.pkl")[COLS]
st = pd.read_pickle("stage_px.pkl")
s = s.merge(st, on=["ticker", "day"], how="left")
u = pd.read_pickle(f"{L}/universe.pkl").drop_duplicates(["month", "ticker"])[["month", "ticker"]]
s["month"] = s.day.dt.strftime("%Y-%m"); s["year"] = s.day.dt.year
s = s.merge(u, on=["month", "ticker"], how="inner")
s = s[(s.day >= "2017-01-01") & (s.raw_pc >= 10) & (s.dv20 >= 20e6)].copy()
print(f"universe sessions {len(s):,}, tickers {s.ticker.nunique()}, {s.day.min().date()}..{s.day.max().date()}")

SEEN = set("QBTS RGTI ASTS BE ALAB CRWD PLTR SPOT MRNA SNDK MU DELL PANW FTNT MPC VLO AMD PSX STX HPE WDC TGT BIIB APA "
           "CRL HUM TXN AZN MRVL CSCO MPWR AMGN INTC ARM ABNB GILD MAR REGN CSX FAST CCEP ADI COST AAPL SBUX ADP ASML "
           "MDLZ DDOG".split())
cost_a = np.maximum(15.0, 100.0 / s.raw_pc + 5)               # $0.01 tick in bps of the raw price, + 5 bps
cost_b = lib.quote_cost(s.adr_pct.values, np.zeros(len(s), bool), moc=False)
s["cost"] = np.maximum(cost_a, cost_b)
s["cost_a"] = cost_a


def usd(bps, cost):
    return (bps - cost) / 1e4 * 10_000


def rule(df, gap=-0.5, m30=0.0, stage=-1, entry="e1000_L_ns", lo=0.04, hi=0.07):
    m = (df.gap < gap) & (df.adr_pct >= lo) & (df.adr_pct < hi)
    if m30 is not None:
        m &= df.m30 > m30
    if stage is not None:
        m &= df.st_ma == stage
    return df[m].assign(usd=lambda x: usd(x[entry], x.cost))


def summ(t, label):
    if not len(t):
        return dict(version=label, n=0)
    y = t.groupby("year").usd.sum(); eq = t.sort_values("day").usd.cumsum()
    return dict(version=label, n=len(t), usd=t.usd.sum(), per=t.usd.mean(), win=(t.usd > 0).mean(),
                yrs=f"{(y > 0).sum()}/{len(y)}", t=t.usd.mean() / t.usd.std() * np.sqrt(len(t)),
                dd=(eq - eq.cummax()).min(), per_yr=len(t) / s.year.nunique(), tickers=t.ticker.nunique(),
                y2017_19=t[t.year <= 2019].usd.mean(), y2020_23=t[(t.year >= 2020) & (t.year <= 2023)].usd.mean(),
                y2024_26=t[t.year >= 2024].usd.mean())


def show(rows, title):
    print(f"\n=== {title}")
    print(pd.DataFrame(rows).set_index("version").round(2).to_string())


base = rule(s)
show([summ(base, "RULE: ADR 4-7%"), summ(base[~base.ticker.isin(SEEN)], "  … without the 49 tickers already studied"),
      summ(base.assign(usd=lambda x: usd(x.e1000_L_ns, x.cost_a)), "  … study cost only (max 15 bps, tick+5)"),
      summ(base.assign(usd=lambda x: usd(x.e1000_L_ns, x.cost + 10)), "  … +10 bps extra cost")],
     "the rule on the point-in-time universe ($10k a trade, after cost)")
y = base.groupby("year").usd.agg(["size", "sum", "mean"]); y["win"] = base.groupby("year").usd.apply(lambda v: (v > 0).mean())
print("by year:\n" + y.round(2).T.to_string())

# ADR bands
rows = []
for lo, hi in [(0, 0.02), (0.02, 0.03), (0.03, 0.04), (0.04, 0.05), (0.05, 0.06), (0.06, 0.07), (0.07, 0.09), (0.09, 1),
               (0, 1), (0.03, 0.07), (0.04, 0.07), (0.04, 1), (0.05, 1)]:
    rows.append(summ(rule(s, lo=lo, hi=hi), f"ADR {lo * 100:.0f}-{hi * 100:.0f}%"))
show(rows, "by trailing 20-day ADR band (same rule)")

# walk-forward of the band: each year choose the band with the best $/trade over all earlier years (30+ trades)
BANDS = [(0.02, 0.03), (0.03, 0.04), (0.04, 0.05), (0.05, 0.06), (0.06, 0.07), (0.07, 0.09), (0.09, 1),
         (0.03, 0.07), (0.04, 0.07), (0.04, 1), (0, 1)]
allb = {b: rule(s, lo=b[0], hi=b[1]) for b in BANDS}
wf = []
for yr in range(2019, 2027):
    sc = {b: t[t.year < yr].usd.mean() for b, t in allb.items() if (t.year < yr).sum() >= 30}
    b = max(sc, key=sc.get); t = allb[b]; t = t[t.year == yr]
    wf.append(dict(year=yr, band=f"{b[0] * 100:.0f}-{b[1] * 100:.0f}%", fit_per=sc[b], n=len(t), usd=t.usd.sum(), per=t.usd.mean()))
W = pd.DataFrame(wf).set_index("year")
print("\n=== walk-forward of the ADR band (chosen on all earlier years, best $/trade with 30+ trades)")
print(W.round(1).to_string()); print(f"   total {W.usd.sum():+,.0f} on {W.n.sum()} trades ({W.usd.sum() / W.n.sum():+.1f} a trade)")

# neighbours
rows = []
for g in (-0.3, -0.5, -0.7, -1.0):
    rows.append(summ(rule(s, gap=g), f"gap < {g} ADR"))
for m in (None, -99, 0.0, 0.1, 0.25):
    rows.append(summ(rule(s, m30=m), f"09:30-10:00 move > {m}" if m not in (None, -99) else "no 10:00 confirmation"))
for stg, nm in ((-1, "MA-down"), (0, "MA-consolidation"), (1, "MA-up"), (None, "any stage")):
    rows.append(summ(rule(s, stage=stg), f"stage: {nm}"))
for e, nm in (("e1000_L_s3", "10:00, 0.3 ADR stop"), ("e1000_L_s5", "10:00, 0.5 ADR stop"), ("e1030_L_ns", "enter 10:30"),
              ("e0945_L_ns", "enter 09:45")):
    rows.append(summ(rule(s, entry=e), f"exit/entry: {nm}"))
show(rows, "neighbours (one setting changed at a time; ADR 4-7%)")

# placebo: same gap-down MA-down days, 09:30-10:00 move DOWN (no confirmation) and random 10:00 longs in the band
pl = s[(s.gap < -0.5) & (s.st_ma == -1) & (s.adr_pct >= 0.04) & (s.adr_pct < 0.07) & (s.m30 <= 0)].assign(usd=lambda x: usd(x.e1000_L_ns, x.cost))
band = s[(s.adr_pct >= 0.04) & (s.adr_pct < 0.07)].assign(usd=lambda x: usd(x.e1000_L_ns, x.cost))
rng = np.random.default_rng(0)
rnd = [band.sample(len(base), random_state=int(rng.integers(1e9))).usd.mean() for _ in range(500)]
print(f"\n=== placebo: gap-down MA-down days with the 09:30-10:00 move down: {pl.usd.mean():+.1f} a trade ({len(pl)});"
      f" random 10:00 longs in the band: mean {np.mean(rnd):+.1f}, 99th pct {np.percentile(rnd, 99):+.1f}; rule {base.usd.mean():+.1f}")

# concentration and clustering
tk = base.groupby("ticker").usd.sum().sort_values(ascending=False)
print(f"\n=== concentration: {len(tk)} tickers; top 10 tickers {tk.head(10).sum():+,.0f} of {tk.sum():+,.0f};"
      f" without the best 10 tickers {tk.iloc[10:].sum():+,.0f}; tickers positive {(tk > 0).mean():.0%}")
dd = base.groupby("day").usd.agg(["size", "sum"])
print(f"   signal days {len(dd)}, trades a day: median {dd['size'].median():.0f}, mean {dd['size'].mean():.1f}, max {dd['size'].max()};"
      f" days with 5+ trades {(dd['size'] >= 5).sum()} carry {dd[dd['size'] >= 5]['sum'].sum():+,.0f}")
best_days = dd["sum"].sort_values(ascending=False)
print(f"   best 10 days {best_days.head(10).sum():+,.0f}; without them {best_days.iloc[10:].sum():+,.0f}")

# capped books: at most N trades a day, deepest gap first (fixed rule), $10k a trade
print("\n=== capped books: at most N trades a day (deepest gap first), $10k a trade")
rows = []
for N in (1, 2, 3, 5, 99):
    t = base.sort_values(["day", "gap"]).groupby("day").head(N)
    r = summ(t, f"max {N} a day" if N < 99 else "all signals")
    m = t.groupby(t.day.dt.to_period("M")).usd.sum()
    r["months+"] = f"{(m > 0).sum()}/{len(m)}"; r["worst_month"] = m.min()
    rows.append(r)
show(rows, "books")
yb = base.sort_values(["day", "gap"]).groupby("day").head(3).groupby("year").usd.agg(["size", "sum"])
print("max 3 a day, by year ($):\n" + yb.round(0).T.to_string())
base.to_csv("gapdown_univ_trades.csv", index=False)
