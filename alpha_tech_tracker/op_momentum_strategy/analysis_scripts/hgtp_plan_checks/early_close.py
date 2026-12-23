"""When does the live engine's monitor loop close positions on an early-close day (2026-12-24, 13:00)? Fake clock, no orders."""
import logging
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pytz

from alpha_tech_tracker.op_momentum_strategy import trade_engine
from alpha_tech_tracker.op_momentum_strategy.contract_selector import _is_nyse_holiday
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import session_close

logging.disable(logging.CRITICAL)
ET = pytz.timezone("America/New_York")
clock = [ET.localize(datetime(2026, 12, 24, 9, 46))]
engine = trade_engine.OpMomentumTradeEngine.__new__(trade_engine.OpMomentumTradeEngine)
engine._monitor = MagicMock()
engine._monitor._positions = []
engine._check_ws_health = lambda now: None
bars, closes = [], []
engine._monitor.on_bar = lambda t: bars.append(clock[0])
engine._monitor.close_all = lambda reason: closes.append((clock[0], reason))
with patch.object(trade_engine, "_now_et", lambda: clock[0]), \
     patch.object(trade_engine.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + timedelta(seconds=s))):
    engine._monitor_loop(["AMD"], clock[0].date())
day = clock[0].date()
print("market closes:", session_close(day), "| engine treats the day as a holiday:", _is_nyse_holiday(day))
print("engine force-closes at:", closes[0][0].strftime("%H:%M:%S"), closes[0][1], "| stop checks still running after 13:00:",
      sum(1 for b in bars if b.hour >= 13), "| loop ends", clock[0].strftime("%H:%M"))
