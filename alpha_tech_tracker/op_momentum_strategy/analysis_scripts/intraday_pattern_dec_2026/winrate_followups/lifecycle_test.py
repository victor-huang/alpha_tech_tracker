"""Does ticker_lifecycle.py's phase (point-in-time, pre-session) predict the win-rate engine's per-ticker P&L?
P&L source: EC2-config engine replay logs (bps5) in logs/winrate_ec2_20261212_211541.
Writes rows.csv: one row per (day, selected ticker) with lifecycle features + that day's P&L."""
import contextlib
import glob
import io
import os
import re
import sys
from collections import defaultdict
from datetime import date

import pandas as pd

ROOT = "/Users/victorhuang/work/alpha_tech_tracker"
sys.path.insert(0, ROOT)
sys.path.insert(0, ROOT + "/alpha_tech_tracker/op_momentum_strategy/analysis_scripts")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
from alpha_tech_tracker.op_momentum_strategy.ma_open_range_momentum_screener import (
    _precompute_or_anchor_returns, _rank_tickers_by_eod_win_rate)
import ticker_lifecycle as tl

LOGDIR = ROOT + "/logs/winrate_ec2_20261212_211541/" + (sys.argv[1] if len(sys.argv) > 1 else "bps5")
OUT = os.getcwd() + "/rows_%s.csv" % os.path.basename(LOGDIR)
TICKERS = "SNDK META SNOW PLTR MU LLY LUNR CRWD QCOM OKLO TSLA AVGO ARM AMD DDOG RDDT IONQ HOOD RKLB".split()
TOP, LOOKBACK, WR_LB = 8, 60, 20

sel_re = re.compile(r"WinRateTickerSelector.*?top-\d+: \[([^\]]*)\]")
row_re = re.compile(r"^\s+(\w+)\s+\[[^\]]+\]\s+\w+ \[stock\].*?([+-]?)\$([+-]?[\d.,]+)\s+[+-]?[\d.]+%")

logs = {}
for p in sorted(glob.glob(LOGDIR + "/*.log")):
    d = date.fromisoformat(os.path.basename(p)[:-4])
    txt = open(p).read()
    m = sel_re.search(txt)
    picks = [t.strip().strip("'") for t in m.group(1).split(",")] if m and m.group(1) else []
    pnl, ntr = defaultdict(float), defaultdict(int)
    if "DAILY TRADE SUMMARY" in txt:
        body = txt.rsplit("DAILY TRADE SUMMARY", 1)[1].split("Daily P&L")[0]
        for line in body.splitlines():
            r = row_re.match(line)
            if r:
                v = float(r.group(3).replace(",", "")) * (-1 if r.group(2) == "-" else 1)
                pnl[r.group(1)] += v
                ntr[r.group(1)] += 1
    logs[d] = dict(picks=picks, pnl=pnl, ntr=ntr)
days = sorted(logs)
print(f"{len(days)} log days {days[0]}..{days[-1]}")

bars = fetch_bars(TICKERS, date(2025, 9, 1), days[-1], source="alpaca", feed=DataFeed.SIP)
groups = {t: {d: df[df.index.date == d] for d in set(df.index.date)} for t, df in bars.items() if not df.empty}
anchor = _precompute_or_anchor_returns(groups, "09:30", 3)
all_td = sorted({d for g in groups.values() for d in g})
rank_days = [d for d in all_td if d >= date(2025, 11, 1)]
daily_rank = {d: [t for t, _ in _rank_tickers_by_eod_win_rate(bars, d, "09:30", 3, WR_LB, ticker_anchor_returns=anchor)]
              for d in rank_days}

match = [len(set(daily_rank[d][:TOP]) & set(logs[d]["picks"])) / max(1, len(logs[d]["picks"]))
         for d in days if d in daily_rank and logs[d]["picks"]]
print(f"recomputed top-8 vs engine log top-8 overlap: {sum(match)/len(match):.1%} over {len(match)} days")

rows = []
for i, d in enumerate(days):
    if d not in daily_rank:
        continue
    idx = rank_days.index(d)
    window = rank_days[max(0, idx - LOOKBACK + 1): idx + 1]
    with contextlib.redirect_stdout(io.StringIO()):
        states, _ = tl.compute_lifecycle(bars, window, TOP, "09:30", 3, WR_LB,
                                         cached_daily_rank={k: daily_rank[k] for k in window},
                                         ticker_anchor_returns=anchor)
    prior = days[max(0, i - 10):i]  # fire rate from the 10 sessions before d (known pre-session)
    for t in logs[d]["picks"]:
        s = states.get(t)
        if s is None:
            continue
        sel = sum(1 for pd_ in prior if t in logs[pd_]["picks"])
        trd = sum(logs[pd_]["ntr"].get(t, 0) > 0 for pd_ in prior if t in logs[pd_]["picks"])
        ppnl = sum(logs[pd_]["pnl"].get(t, 0.0) for pd_ in prior if t in logs[pd_]["picks"])
        fire = trd / sel if sel else None
        phase, _ = tl._classify_phase(s["streak"], s["absence_gap"], s["wr_eod"], s["wr_trend"], fire)
        phase_nofire, _ = tl._classify_phase(s["streak"], s["absence_gap"], s["wr_eod"], s["wr_trend"], None)
        rows.append(dict(day=d, ticker=t, phase=phase, phase_nofire=phase_nofire, streak=s["streak"],
                         absence_gap=s["absence_gap"], wr_eod=s["wr_eod"], wr_15m=s["wr_15m"],
                         med_eod=s["med_eod"], wr_trend=s["wr_trend"], pool_rank=s["pool_rank"],
                         fire=fire, prior_pnl_per_sel=ppnl / sel if sel else None,
                         traded=logs[d]["ntr"].get(t, 0) > 0, trades=logs[d]["ntr"].get(t, 0),
                         pnl=logs[d]["pnl"].get(t, 0.0)))
df = pd.DataFrame(rows)
df.to_csv(OUT, index=False)
print("wrote", OUT, len(df))
