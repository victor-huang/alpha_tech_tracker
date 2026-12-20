"""Patterns before and after an event (e.g. MRNA's +84% gap on 2026-08-19).  Splits 2026 at the event: 'before' = Jan 2 ..
the day before, 'after' = from SKIP sessions after the event .. END.  Each regime is cut in half (find / check).
Part 1: intraday movement in each regime (ADR units, as block_patterns.py).
Part 2: the 111 rules (from ticker_pattern_search_<...>.pkl): top 10 by the find half -> check half, rules positive in both
halves vs shuffled chance, rank correlations within and across regimes, the best both-halves rules also checked on 2025,
named rules in % a trade.  $10k a trade, 10 bps RT.
usage: regime_patterns.py TICKER EVENT_DATE [--pkl FILE] [--skip 2]"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
import sndk_patterns as sp

args = sys.argv[1:]
TICKER = args[0].upper() if args else "MRNA"
EVENT = pd.Timestamp(args[1] if len(args) > 1 else "2026-08-19")
PKL = args[args.index("--pkl") + 1] if "--pkl" in args else "ticker_pattern_search_LLY_MRNA.pkl"
SKIP = int(args[args.index("--skip") + 1]) if "--skip" in args else 2
NAMED = ["drive/eod", "drive/trail.4", "10:00 gap follow", "10:00 gap follow, 30-min > 0.4 ADR", "drive -> 10:00 handover"]

bars = fetch_bars([TICKER], date(2024, 11, 1), date(2026, 12, 17), source="alpaca", feed=DataFeed.SIP)
df = bars[TICKER]
df = df[(df.index.time >= time(9, 30)) & (df.index.time < time(16, 0))].copy()
for day_, ratio in sp.SPLITS.get(TICKER, []):
    pre = df.index.date < date.fromisoformat(day_)
    df.loc[pre, ["Open", "High", "Low", "Close"]] /= ratio
g = {pd.Timestamp(d): x for d, x in df.groupby(df.index.date) if len(x) == 78}
days = sorted(g)
cl = pd.Series({d: g[d].Close.values[-1] for d in days})
adr = pd.Series({d: g[d].High.max() - g[d].Low.min() for d in days}).rolling(20).mean().shift(1)
ev = days.index(EVENT)
reg = {}
for d in days:
    if d.year == 2026 and d < EVENT:
        reg[d] = "before"
    elif d >= days[ev + SKIP] if ev + SKIP < len(days) else False:
        reg[d] = "after"
REGS = ["before", "after"]
halves = {}
for rname in REGS:
    ds = [d for d in days if reg.get(d) == rname]
    for d in ds[:len(ds) // 2]:
        halves[d] = f"{rname} find"
    for d in ds[len(ds) // 2:]:
        halves[d] = f"{rname} check"
    print(f"{rname}: {ds[0].date()} .. {ds[-1].date()}, {len(ds)} sessions (find {ds[0].date()} .., check {ds[len(ds) // 2].date()} ..)")

rows = []
for k, d in enumerate(days):
    if d not in reg or np.isnan(adr[d]):
        continue
    x = g[d]; o, h, l, c = (x[col].values for col in ["Open", "High", "Low", "Close"]); a = adr[d]; pc = cl[days[k - 1]]
    rd = h.max() - l.min(); oc = c[-1] - o[0]; hb, lb = int(h.argmax()), int(l.argmin())
    r30 = np.diff(np.r_[o[0], c[5::6]])
    trend = abs(oc) >= 0.5 * rd and ((oc > 0 and c[-1] >= h.max() - 0.25 * rd) or (oc < 0 and c[-1] <= l.min() + 0.25 * rd))
    gap = o[0] - pc
    rows.append(dict(day=d, regime=reg[d], adr_pct=a / pc * 100, gap=gap / a, abs_gap=abs(gap) / a, m30=abs(c[5] - o[0]) / a,
                     follow30=np.sign(c[5] - o[0]) * np.sign(c[-1] - c[5]) > 0, pm_am=np.sign(c[29] - o[0]) * np.sign(c[-1] - c[29]) > 0,
                     drive_ok=np.sign(c[0] - o[0]) * np.sign(c[-1] - c[0]) > 0,
                     gap_fill=((gap > 0 and l.min() <= pc) or (gap < 0 and h.max() >= pc)) if abs(gap) > 0.1 * a else np.nan,
                     trend=trend, extreme_1st_hr=hb < 12 or lb < 12, ac30=pd.Series(r30).autocorr(),
                     overnight_pct=(o[0] / pc - 1) * 100, intraday_pct=(c[-1] / o[0] - 1) * 100))
s = pd.DataFrame(rows)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
m = s.groupby("regime").agg(sessions=("day", "size"), ADR_pct=("adr_pct", "mean"), abs_gap_adr=("abs_gap", "mean"),
                            m30_adr=("m30", "mean"), first_bar_holds_pct=("drive_ok", "mean"), follow30_pct=("follow30", "mean"),
                            pm_follows_am_pct=("pm_am", "mean"), gap_fill_pct=("gap_fill", "mean"), trend_day_pct=("trend", "mean"),
                            extreme_in_first_hr_pct=("extreme_1st_hr", "mean"), ac30=("ac30", "mean"),
                            overnight_sum_pct=("overnight_pct", "sum"), intraday_sum_pct=("intraday_pct", "sum")).loc[REGS].T
for k_ in m.index:
    if k_.endswith("_pct") and not k_.startswith(("ADR", "overnight", "intraday")):
        m.loc[k_] = m.loc[k_] * 100
print(f"\n=== {TICKER} intraday movement before / after {EVENT.date()} (moves in ADR units; % = share of sessions; sums = % moves added up)")
print(m.round(2).to_string())

r = pd.read_pickle(PKL)
r = r[r.ticker == TICKER].copy()
r["day"] = pd.to_datetime(r.day)
r["half"] = r.day.map(halves)
h25 = r[r.day.dt.year == 2025].pivot_table(index="rule", values="pnl", aggfunc="sum").pnl
piv = r.dropna(subset=["half"]).pivot_table(index="rule", columns="half", values="pnl", aggfunc="sum")
ntr = r.dropna(subset=["half"]).pivot_table(index="rule", columns="half", values="n", aggfunc="sum")
rng_ = np.random.default_rng(0)
for rname in REGS:
    f, c_ = f"{rname} find", f"{rname} check"
    x = piv[[f, c_]].copy(); x["2025"] = h25
    top = x.sort_values(f, ascending=False).head(10)
    both = x[(x[f] > 0) & (x[c_] > 0)]
    sims = [((rng_.permutation(x[f].values) > 0) & (x[c_].values > 0)).sum() for _ in range(500)]
    print(f"\n=== {rname}: {len(x)} rules ($ total, $10k a trade, 10 bps)")
    print("top 10 by the find half:\n", top.round(0).to_string())
    print(f"top 10 by find -> check total ${top[c_].sum():,.0f} (all-rule average x10 ${x[c_].mean() * 10:,.0f}); "
          f"rank corr find -> check {x[f].rank().corr(x[c_].rank()):+.2f}")
    print(f"positive in both halves: {len(both)} (shuffled chance {np.mean(sims):.1f}, 95th pct {np.percentile(sims, 95):.0f})")
    print(both.assign(both=both[f] + both[c_]).sort_values("both", ascending=False).head(12).round(0).to_string())
reg_tot = pd.DataFrame({rn: piv[[f"{rn} find", f"{rn} check"]].sum(1) for rn in REGS})
print(f"\nrank corr before -> after (whole regimes): {reg_tot['before'].rank().corr(reg_tot['after'].rank()):+.2f}; "
      f"rules positive in both regimes: {((reg_tot > 0).all(1)).sum()} / {len(reg_tot)}")
best_before = reg_tot.sort_values("before", ascending=False).head(10)
print("top 10 rules before the event, and after:\n", best_before.assign(**{"2025": h25.reindex(best_before.index)}).round(0).to_string())
named = pd.DataFrame({rn: piv[[f"{rn} find", f"{rn} check"]].sum(1) / ntr[[f"{rn} find", f"{rn} check"]].sum(1) / 100 for rn in REGS})
named["2025"] = (r[r.day.dt.year == 2025].groupby("rule").pnl.sum() / r[r.day.dt.year == 2025].groupby("rule").n.sum() / 100)
print("\nnamed rules, % a trade:\n", named.loc[NAMED].round(2).to_string())
both_reg = reg_tot[(reg_tot > 0).all(1)].copy()
both_reg["2025"] = h25.reindex(both_reg.index)
both_reg["% a trade before"] = named["before"].reindex(both_reg.index); both_reg["% a trade after"] = named["after"].reindex(both_reg.index)
print("\nrules positive in both regimes:\n", both_reg.sort_values("after", ascending=False).round(2).to_string())
