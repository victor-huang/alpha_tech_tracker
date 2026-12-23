"""Feed the book's real picks (raw prices) to the real runner as the plan configures it: balance = 3 x $10k, 3 slots."""
import sys, logging, tempfile, shutil
from datetime import datetime, timedelta, time
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
import numpy as np, pandas as pd
logging.disable(logging.CRITICAL)
from alpha_tech_tracker.op_momentum_strategy.wave_strategy_runner import WaveStrategyRunner
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.intents import Intent, ENTER, EXIT, BAR_CLOSE, STOP
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.trades import LiveTrade
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import ET

L = pd.read_pickle("ledger_all.pkl"); L = L[L.warm].copy()
order = ["QBTS:agree","RGTI:agree","ASTS:agree","BE:gapfade","ALAB:prevbig-fade","ALAB:weak-close","CRWD:bounce","PLTR:gapdown-buy",
         "SNDK:gap10","CRWV:gap10","APP:qqq-agree-long","MRNA:qqq-catchup"]
L["key"] = L.ticker + ":" + L.rule
# the study's selection: rolling mean rank, ALAB merge, earliest entry first
hist = {k: [] for k in order}; picks = []; ties = 0; tie_days = 0; capped = 0
for day, g in L.groupby("day", sort=True):
    g = g.set_index("key")
    if {"ALAB:prevbig-fade", "ALAB:weak-close"} <= set(g.index) and np.isclose(g.pct["ALAB:prevbig-fade"], g.pct["ALAB:weak-close"]):
        g = g.drop("ALAB:weak-close")
    fired = [k for k in order if k in g.index]
    score = {k: (np.mean(hist[k]) if len(hist[k]) >= 5 else 0.0) for k in fired}
    take = []
    for b in sorted(set(g.b)):
        c = sorted([k for k in fired if g.b[k] == b], key=lambda k: -score[k]); room = max(0, 3 - len(take))
        if room and len(c) > room and score[c[room - 1]] == score[c[room]]: ties += 1
        take += c[:room]
    capped += len(fired) > 3
    for k in take: picks.append(g.loc[k].to_dict() | {"key": k} if sys.version_info >= (3, 9) else {**g.loc[k].to_dict(), "key": k})
    for k in fired: hist[k].append(g.pct[k])
P = pd.DataFrame(picks); P = P[P.day >= "2020-01-01"]
print(f"book rebuilt: {len(P)} trades, ${P.pct.sum()*100:,.0f}, capped days {capped}; cap decided by a tied score on {ties} days")
P.to_pickle("picks.pkl")

class Clock:
    v = None
    def __call__(self): return self.v
def run(balance, slots, overfill, days):
    skipped = []; cost_max = 0; costs = []
    for day, g in days:
        tmp = Path(tempfile.mkdtemp(dir=".")); clk = Clock(); clk.v = ET.localize(datetime.combine(day.date(), time(9, 35)))
        r = WaveStrategyRunner({t: [] for t in g.ticker}, Mock(), state_file=tmp / "s.json", trades_dir=tmp, notify=lambda m: None, now=clk,
                               releases_loader=lambda t: [], daily_closes_loader=lambda t, s: {}, trend_daily_loader=lambda t, s: {},
                               short_setups=[], balance=balance, slots=slots, max_overfill=overfill)
        e = pd.DataFrame(columns=["open", "high", "low", "close"], index=pd.DatetimeIndex([], tz=ET))
        r.strategy.start_session(day.date(), {t: e for t in g.ticker})
        live = []
        for _, x in g.sort_values("b", kind="stable").iterrows():
            for y, tr in [z for z in live if z[0].e <= x.b]:
                r._on_intent(Intent(EXIT, "x", "SELL", tr, tr.ticker, tr.setup, y.exit_raw, STOP))
            live = [z for z in live if z[0].e > x.b]
            at = ET.localize(datetime.combine(day.date(), time(9, 30))) + timedelta(minutes=5 * int(x.b)); clk.v = at + timedelta(minutes=5)
            tr = LiveTrade(ticker=x.ticker, setup=x.rule, exit_mode="eod", entry_time=at, side=int(x.side), entry=float(x.entry_raw), stop=None)
            n = len(r.positions); r._on_intent(Intent(ENTER, "e", "BUY", tr, tr.ticker, tr.setup, tr.entry, BAR_CLOSE))
            if len(r.positions) == n: skipped.append((day.date(), x.key, round(x.entry_raw, 2), round(x.pct, 2)))
            else: live.append((x, tr))
        costs.append(float(sum(p.entry_stock_price * p.shares for p in r.open_positions())))
        shutil.rmtree(tmp)
    return skipped, costs
days = [(d, g) for d, g in P.groupby("day") if len(g) >= 2]
n3 = sum(len(g) == 3 for _, g in days)
for bal, sl, of in ((30000, 3, 0.15), (30000, 3, 0), (34500, 3, 0.15)):
    s, c = run(bal, sl, of, days)
    sk = pd.DataFrame(s, columns=["day", "rule", "px", "pct"])
    print(f"balance ${bal:,} slots {sl} overfill {of}: 3-trade days {n3}, trades skipped {len(sk)} (P&L missed ${sk.pct.sum()*100 if len(sk) else 0:+,.0f}), "
          f"by year {sk.day.map(lambda d: d.year).value_counts().sort_index().to_dict() if len(sk) else {}}; max open cost ${max(c):,.0f}")
    if of and bal == 30000: print(sk.tail(8).to_string(index=False))
