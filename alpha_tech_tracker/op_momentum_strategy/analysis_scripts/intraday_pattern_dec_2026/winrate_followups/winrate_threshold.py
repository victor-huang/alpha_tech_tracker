"""Only trade selections whose EOD win rate >= threshold. WR on 20 trading days (script) and on the engine's
25-calendar-day window (~17 trading days, what the selector actually ranks on)."""
import glob, os, re, sys
from datetime import date, timedelta
import pandas as pd
ROOT = "/Users/victorhuang/work/alpha_tech_tracker"; sys.path.insert(0, ROOT)
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
from alpha_tech_tracker.op_momentum_strategy.ma_open_range_momentum_screener import _precompute_or_anchor_returns
S = os.getcwd() + "/"
df = pd.read_csv(S + "rows_bps5.csv", parse_dates=["day"])
T = sorted(df.ticker.unique())
bars = fetch_bars(T, date(2025, 9, 1), date(2026, 12, 11), source="alpaca", feed=DataFeed.SIP)
groups = {t: {d: x[x.index.date == d] for d in set(x.index.date)} for t, x in bars.items() if not x.empty}
anc = _precompute_or_anchor_returns(groups, "09:30", 3)
def wr(t, d, cal):
    a = anc[t]; past = [k for k in a if d - timedelta(days=cal) <= k < d and a[k].get(None) is not None]
    return 100 * sum(a[k][None] > 0 for k in past) / len(past) if past else None, len(past)
df["wr_eng"], df["n_eng"] = zip(*[wr(t, d.date(), 25) for t, d in zip(df.ticker, df.day)])
# direction the engine used that day
dirre = re.compile(r"WinRateTickerSelector \[([A-Z]+)")
dirs = {}
for p in glob.glob(ROOT + "/logs/winrate_ec2_20261212_211541/bps5/*.log"):
    m = dirre.search(open(p).read()); dirs[pd.Timestamp(os.path.basename(p)[:-4])] = m.group(1) if m else "?"
df["dir"] = df.day.map(dirs)
df.to_csv(S + "rows_wr.csv", index=False)
print("median engine-window days:", df.n_eng.median())
def rep(g, label):
    print(f"\n=== {label}: {g.day.nunique()} sessions, all picks P&L ${g.pnl.sum():,.0f} ({len(g)} sel, {int((g.trades>0).sum())} traded) ===")
    print(f"{'filter':<22}{'sel':>5}{'traded':>7}{'days':>6}{'P&L':>10}{'$/sel':>8}{'win%':>6}")
    for col in ["wr_eod", "wr_eng"]:
        for th in [50, 60, 65, 70, 75, 80]:
            k = g[g[col] >= th]; tr = k[k.trades > 0]
            print(f"{col+' >= '+str(th):<22}{len(k):>5}{len(tr):>7}{k[k.trades>0].day.nunique():>6}{k.pnl.sum():>10,.0f}"
                  f"{(k.pnl.mean() if len(k) else 0):>8.1f}{(100*(tr.pnl>0).mean() if len(tr) else 0):>6.0f}")
    k = g[g.wr_eng < 70]; print(f"{'wr_eng < 70 (rest)':<22}{len(k):>5}{int((k.trades>0).sum()):>7}{'':>6}{k.pnl.sum():>10,.0f}{k.pnl.mean():>8.1f}")
rep(df[df.day >= "2026-09-11"], "LAST 3 MONTHS")
rep(df[df.day < "2026-09-11"], "JAN 2 - SEP 10")
rep(df, "ALL 2026")
g = df.copy(); g["m"] = g.day.dt.strftime("%m")
for col in ["wr_eod", "wr_eng"]:
    k = g[g[col] >= 70]
    print(f"\n{col} >= 70 by month:\n", pd.DataFrame({"base": g.groupby("m").pnl.sum(), "sel": k.groupby("m").size(),
          "traded": k[k.trades > 0].groupby("m").size(), "pnl": k.groupby("m").pnl.sum()}).fillna(0).round(0).T.to_string())
k = g[g.wr_eng >= 70]
print("\nwr_eng >= 70 by engine direction:\n", k.groupby("dir").pnl.agg(["size", "sum"]).round(0).to_string())
print("\nwr_eng >= 70 by ticker:\n", k.groupby("ticker").pnl.agg(["size", "sum"]).sort_values("sum").round(0).T.to_string())
