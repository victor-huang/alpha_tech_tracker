"""Which intraday rule worked best in each 2-week block (10 sessions), and is there a pattern in the winners?
Reads the 111 rules' daily P&L from ticker_pattern_search_<...>.pkl ($10k a trade, 10 bps RT) and daily bars for the stock's
move.  Rules are grouped in families: long-only (X long -> close), short-only, fade (against the day / 10:00 fade / gap fill)
and momentum (drive, 10:00 follow, with the day, ORB, new high/low, pullback, VWAP, zigzag, handover).
Per block: the stock's move and open->close sum, the best rule and its family, the top 5, each family's average rule.
Then: does the block's best rule / best family / rule ranking carry to the next block (walk-forward)?
usage: biweekly_best_rules.py TICKER START END [--block 10] [--pkl FILE]"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
import sndk_patterns as sp

args = sys.argv[1:]
TICKER, START, END = args[0].upper(), pd.Timestamp(args[1]), pd.Timestamp(args[2])
BLOCK = int(args[args.index("--block") + 1]) if "--block" in args else 10
PKL = args[args.index("--pkl") + 1] if "--pkl" in args else "ticker_pattern_search_LLY_MRNA.pkl"


def family(rule):
    if " long ->" in rule:
        return "long-only"
    if " short ->" in rule:
        return "short-only"
    if "against" in rule or "fade" in rule:
        return "fade"
    return "momentum"


bars = fetch_bars([TICKER], date(2024, 11, 1), date(2026, 12, 17), source="alpaca", feed=DataFeed.SIP)
df = bars[TICKER]
df = df[(df.index.time >= time(9, 30)) & (df.index.time < time(16, 0))].copy()
for day_, ratio in sp.SPLITS.get(TICKER, []):
    pre = df.index.date < date.fromisoformat(day_)
    df.loc[pre, ["Open", "High", "Low", "Close"]] /= ratio
d = df.groupby(df.index.date).agg(o=("Open", "first"), c=("Close", "last"), n=("Close", "size"))
d.index = pd.to_datetime(d.index)
d = d[(d.n == 78) & (d.index >= START) & (d.index <= END)]
d["block"] = np.arange(len(d)) // BLOCK
d["oc"] = (d.c / d.o - 1) * 100

r = pd.read_pickle(PKL)
r = r[r.ticker == TICKER].copy()
r["day"] = pd.to_datetime(r.day)
r = r[r.day.isin(d.index)]
r["block"] = r.day.map(d.block)
piv = r.pivot_table(index="block", columns="rule", values="pnl", aggfunc="sum")
fam = pd.Series({k: family(k) for k in piv.columns})
FAMS = ["momentum", "fade", "long-only", "short-only"]

pd.set_option("display.width", 260); pd.set_option("display.max_colwidth", 60)
rows = []
for b, x in d.groupby("block"):
    p = piv.loc[b].sort_values(ascending=False)
    fa = p.groupby(fam).mean()
    rows.append({"block": b, "from": x.index[0].strftime("%m-%d"), "to": x.index[-1].strftime("%m-%d"), "n": len(x),
                 "stock %": (x.c.iloc[-1] / x.o.iloc[0] - 1) * 100, "o->c sum %": x.oc.sum(), "up days": int((x.oc > 0).sum()),
                 "best rule": p.index[0], "best $": p.iloc[0], "best family": fam[p.index[0]],
                 "rules +": int((p > 0).sum()), **{f"avg {f_}": fa.get(f_, np.nan) for f_ in FAMS},
                 "top 5": "; ".join(f"{k} {v:+.0f}" for k, v in p.head(5).items())})
t = pd.DataFrame(rows).set_index("block")
print(f"=== {TICKER} {d.index[0].date()} .. {d.index[-1].date()}, {BLOCK}-session blocks, 111 rules ($ net, $10k a trade, 10 bps)")
print(t.drop(columns=["top 5"]).round(1).to_string())
print("\ntop 5 rules per block:")
for b, row in t.iterrows():
    print(f"  {row['from']}..{row['to']}: {row['top 5']}")

print("\n=== walk-forward: pick from the previous block, trade this block")
wf = []
for b in t.index[1:]:
    prev = piv.loc[b - 1]; cur = piv.loc[b]
    best = prev.idxmax(); top5 = prev.nlargest(5).index
    fprev = prev.groupby(fam).mean().idxmax()
    wf.append(dict(block=b, picked=best, picked_this=cur[best], top5_avg=cur[top5].mean(), best_family_prev=fprev,
                   family_avg_this=cur[fam[fam == fprev].index].mean(), all_avg=cur.mean(),
                   rank_corr=prev.rank().corr(cur.rank()), best_rule_rank_this=int(cur.rank(ascending=False)[best])))
w = pd.DataFrame(wf).set_index("block")
print(w.round(2).to_string())
print(f"\nbest rule of the previous block: total ${w.picked_this.sum():,.0f}, positive {(w.picked_this > 0).sum()}/{len(w)}, "
      f"median rank this block {w.best_rule_rank_this.median():.0f} of {piv.shape[1]}")
print(f"top 5 of the previous block (average rule): total ${w.top5_avg.sum():,.0f}; all-rule average ${w.all_avg.sum():,.0f}")
print(f"best family of the previous block (average rule): total ${w.family_avg_this.sum():,.0f}; "
      f"same family best again {sum(t['best family'].iloc[i] == t['best family'].iloc[i - 1] for i in range(1, len(t)))}/{len(t) - 1}")
print(f"mean rank corr block -> next {w.rank_corr.mean():+.2f}")
print("\nfamily average $ per block vs the block's open->close sum (does the trend pick the family?):")
print(t[["o->c sum %"] + [f"avg {f_}" for f_ in FAMS]].corr().iloc[0].round(2).to_string())
