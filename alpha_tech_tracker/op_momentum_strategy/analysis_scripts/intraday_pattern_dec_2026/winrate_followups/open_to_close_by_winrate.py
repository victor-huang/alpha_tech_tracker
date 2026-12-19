"""Short the lowest 20d-EOD-win-rate tickers at 09:35 (first 5-min bar close), cover at EOD (or earlier).
$10k per short, 5 bps a side. WR = screener definition (09:40 anchor -> EOD, prior 20 sessions, point in time)."""
import os, sys
from datetime import date, time
import numpy as np, pandas as pd
ROOT = "/Users/victorhuang/work/alpha_tech_tracker"; sys.path.insert(0, ROOT)
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
from alpha_tech_tracker.op_momentum_strategy.ma_open_range_momentum_screener import _precompute_or_anchor_returns
T = "SNDK META SNOW PLTR MU LLY LUNR CRWD QCOM OKLO TSLA AVGO ARM AMD DDOG RDDT IONQ HOOD RKLB".split()
bars = fetch_bars(T, date(2024, 11, 1), date(2026, 12, 11), source="alpaca", feed=DataFeed.SIP)
groups = {t: {d: x[x.index.date == d] for d in set(x.index.date)} for t, x in bars.items() if not x.empty}
anc = _precompute_or_anchor_returns(groups, "09:30", 3)
COST = 0.0005
EXITS = {"10:30": time(10, 30), "12:00": time(12, 0), "EOD": None}
rows = []
for t, g in groups.items():
    a = anc.get(t, {}); hist = sorted(a)
    for i, d in enumerate(hist):
        if d < date(2025, 1, 2) or i < 20: continue
        past = [a[k][None] for k in hist[i - 20:i] if a[k].get(None) is not None]
        if len(past) < 15: continue
        x = g[d]; x = x[(x.index.time >= time(9, 30)) & (x.index.time < time(16, 0))]
        if len(x) < 10 or x.index[0].time() != time(9, 30): continue
        first = x.iloc[0]; entry = first.Close
        r = dict(day=d, ticker=t, wr=100 * np.mean(np.array(past) > 0), red=first.Close < first.Open,
                 first_ret=first.Close / first.Open - 1)
        for k, et in EXITS.items():
            ex = x.Close.iloc[-1] if et is None else x[x.index.time < et].Close.iloc[-1]  # close of bar ending at et
            r["short_" + k] = -(ex / entry - 1) - 2 * COST
        rows.append(r)
df = pd.DataFrame(rows); df["day"] = pd.to_datetime(df.day)
df["rank_low"] = df.groupby("day").wr.rank(method="first")  # 1 = lowest WR
df.to_csv(os.getcwd() + "/short_rows.csv", index=False)
P = {"2025": (df.day.dt.year == 2025), "2026 Jan-Sep10": (df.day >= "2026-01-01") & (df.day < "2026-09-11"),
     "last 3m": df.day >= "2026-09-11"}
def line(name, m):
    out = f"{name:<34}"
    for pn, pm in P.items():
        k = df[m & pm]
        out += f" | {len(k):>5} {10000*k.short_EOD.sum():>9,.0f} {100*(k.short_EOD>0).mean():>4.0f}%"
    print(out)
print(f"{'EOD exit; $ on $10k/short':<34}" + "".join(f" | {p:^21}" for p in P))
print(f"{'':<34}" + " |   n       P&L  win%" * 3)
line("short ALL 19 (baseline)", df.wr >= 0)
for n in [1, 3, 5, 8]: line(f"short bottom-{n} WR", df.rank_low <= n)
for th in [25, 30, 35, 40]: line(f"short WR <= {th}", df.wr <= th)
line("short WR >= 60 (control)", df.wr >= 60)
for n in [3, 5]: line(f"bottom-{n} + first bar red", (df.rank_low <= n) & df.red)
line("WR <= 35 + first bar red", (df.wr <= 35) & df.red)
line("all 19 + first bar red", df.red)
line("bottom-5 + first bar green", (df.rank_low <= 5) & ~df.red)
print("\nexit time, bottom-5 WR ($ P&L):")
for k in EXITS:
    print(f"  {k:<6}" + "".join(f"  {pn}: ${10000*df[(df.rank_low<=5)&pm]['short_'+k].sum():>8,.0f}" for pn, pm in P.items()))
b = df[df.rank_low <= 5].copy(); b["m"] = b.day.dt.strftime("%Y-%m")
a = df.copy(); a["m"] = a.day.dt.strftime("%Y-%m")
mt = pd.DataFrame({"bottom5": 10000 * b.groupby("m").short_EOD.sum(), "all19_per5": 10000 * a.groupby("m").short_EOD.mean() * 5 * a.groupby("m").day.nunique()})
mt["edge"] = mt.bottom5 - mt.all19_per5
print("\nbottom-5 short by month vs shorting 5 random names (all-19 avg x5):\n", mt.round(0).T.to_string())
print("months bottom-5 > 0:", int((mt.bottom5 > 0).sum()), "/", len(mt), "; months beating all-19:", int((mt.edge > 0).sum()))
