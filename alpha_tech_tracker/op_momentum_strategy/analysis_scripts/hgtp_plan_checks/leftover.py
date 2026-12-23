"""An intraday position still open in yesterday's state file (the plan's unfilled closing order): does the runner sell it next morning?"""
import sys, logging, tempfile
from pathlib import Path
from datetime import datetime, date, time
from unittest.mock import Mock
sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker"); logging.disable(logging.CRITICAL)
import pandas as pd
from alpha_tech_tracker.op_momentum_strategy.wave_strategy_runner import WaveStrategyRunner
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.intents import Intent, ENTER, BAR_CLOSE
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.trades import LiveTrade
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import ET
tmp = Path(tempfile.mkdtemp(dir=".")); notes = []
def mk(day, hm):
    r = WaveStrategyRunner({"BE": []}, Mock(), state_file=tmp / "s.json", trades_dir=tmp, notify=notes.append, now=lambda: ET.localize(datetime.combine(day, hm)),
                           releases_loader=lambda t: [], daily_closes_loader=lambda t, s: {}, trend_daily_loader=lambda t, s: {}, short_setups=[], balance=30000, slots=3)
    e = pd.DataFrame(columns=["open", "high", "low", "close"], index=pd.DatetimeIndex([], tz=ET)); r.strategy.start_session(day, {"BE": e}); return r
a = mk(date(2026, 12, 17), time(9, 35))
t = LiveTrade(ticker="BE", setup="gapfade", exit_mode="eod", entry_time=ET.localize(datetime(2026, 12, 17, 9, 30)), side=1, entry=200.0, stop=None); a.strategy.trades.append(t)
a._on_intent(Intent(ENTER, "e", "BUY", t, "BE", "gapfade", 200.0, BAR_CLOSE)); a._save_state()
b = mk(date(2026, 12, 18), time(9, 0)); n = len(notes); b._load_state()
print("positions carried into the next session:", len(b.positions), "| alert:", notes[n:])
