"""How a position is closed at the end of the day, as options for `order_executor.place_stock_order`.

  escalate  like any other exit: a limit at the mid, limits at the bid / ask, a market order, all within a minute
  timed     a limit at the mid from 5 minutes before the close, at the bid / ask from 4, a market order at 2:30 before it

Closing-auction orders (`moc`) are not built: Alpaca has to allow them on the account first."""

from datetime import datetime, timedelta

ESCALATE, TIMED = "escalate", "timed"
EXIT_MODES = (ESCALATE, TIMED)

TOUCH_LEAD = timedelta(minutes=4)  # before the close: from here at the bid (ask)
MARKET_LEAD = timedelta(minutes=2, seconds=30)  # and from here a market order
LAST_LOOK_LEAD = timedelta(minutes=1, seconds=30)  # what is still open then gets a market order of its own
TOUCH_ORDERS = 3  # each at the price of its moment
MIN_WAIT = 2.0  # seconds
MID_SPREAD_LIMIT = 0.01  # a buy starts at the ask when the spread is wider than this part of the price
AFTER_HOURS_WAIT = 30  # seconds an after-hours limit order is given before it follows the price


def timed_exit(now: datetime, close: datetime) -> dict:
    """The options for an exit sent at `now`; one that comes late starts at the step of its time."""
    touch_from, market_from = close - TOUCH_LEAD, close - MARKET_LEAD
    if now >= market_from:
        return {"market_only": True}
    touch = (market_from - max(now, touch_from)).total_seconds() / TOUCH_ORDERS
    return {"limit_attempts": 1 + TOUCH_ORDERS, "mid_seconds": max((touch_from - now).total_seconds(), MIN_WAIT),
            "touch_seconds": max(touch, MIN_WAIT), "mid_spread_limit": MID_SPREAD_LIMIT}


def after_hours_exit(now: datetime, until: datetime, clock) -> dict:
    """The options for what the close left over: limit orders at the bid (ask) until `until`, never a market order."""
    attempts = int(max((until - now).total_seconds(), 0) // AFTER_HOURS_WAIT) + 1
    return {"limit_attempts": 1 + attempts, "mid_seconds": MIN_WAIT, "touch_seconds": AFTER_HOURS_WAIT,
            "market_fallback": False, "extended_hours": True, "give_up": lambda: clock() >= until}
