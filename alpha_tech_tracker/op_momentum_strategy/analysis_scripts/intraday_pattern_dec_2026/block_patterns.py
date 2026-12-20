"""How does a ticker move intraday, 4 weeks (20 sessions) at a time, and does a block's pattern carry into the next block?
Fresh SIP 5-min bars (fetch_bars), split-adjusted.  Needs ticker_pattern_search_<TICKER...>.pkl (ticker_pattern_search.py)
for the 111 rules' daily P&L.

Part 1, movement by block (2026): gap, first-30-min move, 10:00 -> close, morning / afternoon, last hour, day range, all in
ADR units; how often the rest of the day follows the first 30 min, the afternoon follows the morning, the gap fills; day
types; when the high / low print; 30-min return autocorrelation (+ = momentum, - = mean reversion).
Part 2, do block traits persist: correlation of each trait between consecutive blocks (2025-2026).
Part 3, walk-forward rule picking: every block, take the best rule (and the top 5) of the block before, trade it this block;
net of 10 bps and gross.
usage: block_patterns.py TICKER [--pkl FILE] [--block 20]"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
import sndk_patterns as sp

args = sys.argv[1:]
TICKER = args[0].upper() if args else "LLY"
PKL = args[args.index("--pkl") + 1] if "--pkl" in args else "ticker_pattern_search_LLY_MRNA.pkl"
BLOCK = int(args[args.index("--block") + 1]) if "--block" in args else 20
COST = 10.0

bars = fetch_bars([TICKER], date(2024, 11, 1), date(2026, 12, 17), source="alpaca", feed=DataFeed.SIP)
df = bars[TICKER]
df = df[(df.index.time >= time(9, 30)) & (df.index.time < time(16, 0))].copy()
for day_, ratio in sp.SPLITS.get(TICKER, []):
    pre = df.index.date < date.fromisoformat(day_)
    df.loc[pre, ["Open", "High", "Low", "Close"]] /= ratio
g = {d: x for d, x in df.groupby(df.index.date) if len(x) == 78}
days = sorted(g)
rng = pd.Series({d: g[d].High.max() - g[d].Low.min() for d in days})
cl = pd.Series({d: g[d].Close.values[-1] for d in days})
adr = rng.rolling(20).mean().shift(1)

rows = []
for k, d in enumerate(days):
    if d < date(2025, 1, 1) or np.isnan(adr[d]):
        continue
    x = g[d]; o, h, l, c = (x[col].values for col in ["Open", "High", "Low", "Close"]); a = adr[d]; pc = cl[days[k - 1]]
    rng_d = h.max() - l.min()
    oc = c[-1] - o[0]
    hb, lb = int(h.argmax()), int(l.argmin())
    half = c[5::6] if len(c[5::6]) else c  # 30-min closes
    r30 = np.diff(np.r_[o[0], c[5::6]])
    ac = pd.Series(r30).autocorr() if len(r30) > 3 else np.nan
    first_hr = abs(c[11] - o[0]) >= 0.4 * a
    if abs(oc) >= 0.5 * rng_d and ((oc > 0 and c[-1] >= h.max() - 0.25 * rng_d) or (oc < 0 and c[-1] <= l.min() + 0.25 * rng_d)):
        typ = "trend"
    elif first_hr and np.sign(c[11] - o[0]) != np.sign(oc) and oc != 0:
        typ = "reversal"
    else:
        typ = "range"
    gap = (o[0] - pc)
    rows.append(dict(day=pd.Timestamp(d), gap=gap / a, m30=(c[5] - o[0]) / a, rest=(c[-1] - c[5]) / a,
                     morning=(c[29] - o[0]) / a, afternoon=(c[-1] - c[29]) / a, last_hr=(c[-1] - c[65]) / a,
                     range_adr=rng_d / a, adr_pct=a / pc * 100, oc=oc / a,
                     follow30=np.sign(c[5] - o[0]) * np.sign(c[-1] - c[5]) > 0,
                     pm_follows_am=np.sign(c[29] - o[0]) * np.sign(c[-1] - c[29]) > 0,
                     gap_filled=(abs(gap) > 0.1 * a) and ((gap > 0 and l.min() <= pc) or (gap < 0 and h.max() >= pc)),
                     big_gap=abs(gap) > 0.1 * a, typ=typ,
                     high_first_hr=hb < 12, low_first_hr=lb < 12, high_last_hr=hb >= 66, low_last_hr=lb >= 66, ac30=ac))
s = pd.DataFrame(rows).set_index("day")
s["block"] = np.arange(len(s)) // BLOCK
blk_start = s.reset_index().groupby("block").day.agg(["min", "max"])


def block_table(x):
    gb = x.groupby("block")
    t = pd.DataFrame({
        "from": blk_start["min"].dt.strftime("%m-%d"), "to": blk_start["max"].dt.strftime("%m-%d"),
        "ADR%": gb.adr_pct.mean(), "move %": gb.oc.sum() * 0 + [((cl[pd.Timestamp(b).date()] / g[pd.Timestamp(a_).date()].Open.values[0] - 1) * 100)
                                                             for a_, b in zip(blk_start["min"].loc[gb.size().index], blk_start["max"].loc[gb.size().index])],
        "gap": gb.gap.apply(lambda v: v.abs().mean()), "m30": gb.m30.apply(lambda v: v.abs().mean()),
        "follow30 %": gb.follow30.mean() * 100, "pm=am %": gb.pm_follows_am.mean() * 100,
        "gap fill %": gb.apply(lambda v: v[v.big_gap].gap_filled.mean() * 100),
        "trend %": gb.typ.apply(lambda v: (v == "trend").mean() * 100), "rev %": gb.typ.apply(lambda v: (v == "reversal").mean() * 100),
        "hi/lo 1st hr %": gb.apply(lambda v: (v.high_first_hr | v.low_first_hr).mean() * 100),
        "hi/lo last hr %": gb.apply(lambda v: (v.high_last_hr | v.low_last_hr).mean() * 100),
        "ac30": gb.ac30.mean(), "rest sum": gb.rest.sum(), "am sum": gb.morning.sum(), "pm sum": gb.afternoon.sum(),
        "last hr sum": gb.last_hr.sum()})
    return t.loc[gb.size().index]


pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
s26 = s[s.index >= "2026-01-01"].copy()
s26["block"] = np.arange(len(s26)) // BLOCK
blk_start = s26.reset_index().groupby("block").day.agg(["min", "max"])
print(f"=== {TICKER} 2026, {BLOCK}-session blocks. Moves in ADR units; follow30 = 10:00 -> close goes the first 30 min's way; "
      "pm=am = 12:00 -> close goes the morning's way; gap fill = gaps > 0.1 ADR that touch the prior close; "
      "ac30 = 30-min return autocorrelation; sums = net ADRs moved by that part of the day over the block")
print(block_table(s26).round(2).to_string())
whole = s26
print("\n2026 overall:", {"ADR%": round(whole.adr_pct.mean(), 2), "follow30 %": round(whole.follow30.mean() * 100),
                          "pm=am %": round(whole.pm_follows_am.mean() * 100), "gap fill %": round(whole[whole.big_gap].gap_filled.mean() * 100),
                          "trend %": round((whole.typ == "trend").mean() * 100), "reversal %": round((whole.typ == "reversal").mean() * 100),
                          "hi/lo first hr %": round((whole.high_first_hr | whole.low_first_hr).mean() * 100),
                          "hi/lo last hr %": round((whole.high_last_hr | whole.low_last_hr).mean() * 100),
                          "ac30": round(whole.ac30.mean(), 3), "overnight gap sum (ADR)": round(whole.gap.sum(), 1),
                          "open->close sum (ADR)": round(whole.oc.sum(), 1)})

# Part 2: do block traits persist?  2025-2026 blocks
s["block"] = np.arange(len(s)) // BLOCK
blk_start = s.reset_index().groupby("block").day.agg(["min", "max"])
bt = block_table(s).drop(columns=["from", "to"])
print(f"\n=== do traits carry to the next block? correlation between consecutive {BLOCK}-session blocks, 2025-2026 ({len(bt)} blocks)")
print(pd.Series({c: bt[c].corr(bt[c].shift(-1)) for c in bt.columns}).round(2).to_string())

# Part 3: walk-forward rule picking
r = pd.read_pickle(PKL)
r = r[r.ticker == TICKER].copy()
r["gross"] = r.pnl + COST * r.n
day_block = pd.Series(s.block.values, index=s.index)
r["block"] = r.day.map(day_block)
r = r.dropna(subset=["block"])
for col in ["pnl", "gross"]:
    piv = r.pivot_table(index="block", columns="rule", values=col, aggfunc="sum")
    best1, top5, persist = [], [], []
    for b in piv.index[1:]:
        prev = piv.loc[b - 1]
        pick = prev.idxmax(); best1.append((b, pick, prev.max(), piv.loc[b, pick]))
        top5.append(piv.loc[b, prev.nlargest(5).index].mean())
        persist.append(prev.rank().corr(piv.loc[b].rank()))
    w = pd.DataFrame(best1, columns=["block", "picked rule", "$ last block", "$ this block"])
    w["from"] = w.block.map(blk_start["min"]).dt.strftime("%Y-%m-%d")
    print(f"\n=== walk-forward, {'net of 10 bps' if col == 'pnl' else 'gross (no cost)'}: best rule of the previous block, traded this block")
    if col == "pnl":
        print(w[["from", "picked rule", "$ last block", "$ this block"]].round(0).to_string(index=False))
    print(f"best-1 total ${w['$ this block'].sum():,.0f} ({(w['$ this block'] > 0).sum()}/{len(w)} blocks positive); "
          f"top-5 average total ${sum(top5):,.0f}; all-rule average per block ${piv.iloc[1:].mean(1).sum():,.0f}; "
          f"mean rank corr block -> next {np.nanmean(persist):+.2f}")
