"""The QQQ sleeve of the wave strategy engine (ticker-tuning doc, Finding 50, recommendation 44): the plan's idle cash
in QQQ while QQQ trends up. Assumes a margin account (dev/active/WAVE_ENGINE_IDLE_CASH_PLAN.md).

  off        never
  overnight  at the close decision, with the filter on, buy QQQ with the cash free after the overnight holds; sold
             from the next open with the holds

Filter (Finding 50's 15:55 rule, taken at the close decision): QQQ's latest price above the 200-day MA of the 199
previous daily closes plus that price, and above the close 10 sessions back.
"""

import json
from pathlib import Path

import pandas as pd

from alpha_tech_tracker.op_momentum_strategy.trend_filters import MARKET_TICKER, market_trend, overnight_rule

OFF, OVERNIGHT = "off", "overnight"
QQQ_SLEEVE_MODES = (OFF, OVERNIGHT)
SLEEVE_TICKER = MARKET_TICKER
SLEEVE_SETUP = "qqq sleeve"


def sleeve_rule(closes, price):
    """(on, reason) from the daily closes before today and today's latest price."""
    daily = pd.DataFrame({"close": [float(c) for c in closes] + [float(price)]})
    return overnight_rule(market_trend(daily).iloc[-1])


def is_sleeve_key(key):
    parts = key.split("|")
    return len(parts) > 1 and parts[1] == SLEEVE_SETUP


def sleeve_held(state_file):
    """True when the state file has a sleeve position still open or whose sale failed (QQQ is streamed and checked
    at the broker for it)."""
    try:
        state = json.loads(Path(state_file).read_text())
    except (OSError, ValueError):
        return False
    failed = state.get("failed_closes", {})
    return any(is_sleeve_key(key) and (not pos.get("is_closed", False) or key in failed)
               for key, pos in state.get("positions", {}).items())
