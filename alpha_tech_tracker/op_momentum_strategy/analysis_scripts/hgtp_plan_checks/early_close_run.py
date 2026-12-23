"""The real run() of the opening-range engine through one session (argument: the date) on a fast clock, with three
example windows and a fake broker that fills at once. No network, no notifications, no files."""
import logging
import sys
import threading
import time
from datetime import datetime, timedelta
from decimal import Decimal as D
from unittest.mock import MagicMock, patch

import pandas as pd
import pytz

from alpha_tech_tracker.op_momentum_strategy import config, order_executor, position_monitor, trade_engine
from alpha_tech_tracker.op_momentum_strategy.models import SignalEvent, WindowConfig

ET = pytz.timezone("America/New_York")
SPEED = 1200
day = datetime.strptime(sys.argv[1], "%Y-%m-%d").date()


def at(hhmm):
    return ET.localize(datetime.combine(day, datetime.strptime(hhmm, "%H:%M").time()))


started, t0, real_sleep = at("09:40"), time.monotonic(), time.sleep


def now():
    return started + timedelta(seconds=(time.monotonic() - t0) * SPEED)


class FakeBroker:
    def __init__(self):
        self.orders, self.held, self.by_id, self.lock = [], {}, {}, threading.Lock()

    def get_accounts(self):
        return {"buying_power": 10000.0, "cash": 10000.0}

    def get_stock_quote(self, symbol, **_):
        return {"QuoteResponse": {"QuoteData": [{"All": {"bid": 99.99, "ask": 100.01}}]}}

    def place_stock_order(self, symbol, quantity, side, order_type, limit_price=None, trade_action=None, **_):
        with self.lock:
            order_id = str(len(self.orders) + 1)
            self.held[symbol] = self.held.get(symbol, 0) + (quantity if side == "BUY" else -quantity)
            self.orders.append((now(), trade_action, symbol, quantity, order_type))
            self.by_id[order_id] = {"order_id": order_id, "status": "filled", "filled_qty": quantity,
                                    "filled_avg_price": limit_price or 100.0}
            return dict(self.by_id[order_id])

    def order_status(self, order_id):
        return dict(self.by_id[order_id])

    def cancel_order(self, order_id):
        return {"order_id": order_id, "status": "canceled"}

    def get_open_positions(self):
        return {s: {"qty": float(q)} for s, q in self.held.items() if q}

    def get_filled_orders(self, symbol, limit=5):
        return []


SIDES = {"AMD": "BULLISH", "NVDA": "BEARISH", "MU": "BULLISH"}
SIGNALS = [("M1", "AMD", "09:44"), ("A1", "NVDA", "11:14"), ("A2", "MU", "13:59")]


def latest_bar(ticker):
    t = now().replace(second=0, microsecond=0)
    ma = 95.0 if SIDES[ticker] == "BULLISH" else 105.0
    return pd.Series({"Open": 100.0, "High": 100.1, "Low": 99.9, "Close": 100.0, "Volume": 1000, "MA20": ma, "MA50": ma,
                      "MA200": ma}, name=t - timedelta(minutes=t.minute % 5 + 5))


def event(ticker):
    low, high = (D("95"), D("99")) if SIDES[ticker] == "BULLISH" else (D("101"), D("105"))
    return SignalEvent(ticker=ticker, signal=SIDES[ticker], entry_price=D("100"), stock_price=D("100"), or_high=high,
                       or_low=low, or_range=high - low, ma50_at_signal=D("100"))


lines = []


class Keep(logging.Handler):
    def emit(self, record):
        text = record.getMessage()
        if any(k in text for k in ("closes early", "EOD", "Session end", "Entry refused", "closed: ranking")):
            lines.append((now(), text))


root = logging.getLogger("alpha_tech_tracker.op_momentum_strategy")
root.setLevel(logging.INFO)
root.propagate = False
root.addHandler(Keep())

broker = FakeBroker()
engine = trade_engine.OpMomentumTradeEngine(
    alpaca_client=broker, market_data_client=MagicMock(), trade_type="stock", mock_trade_execution=False,
    windows=[WindowConfig(label=l, opening_start=s, opening_bars=n, capital_fraction=0.3, is_sequential=False)
             for l, s, n in (("M1", "09:30", 3), ("A1", "11:00", 3), ("A2", "13:30", 6))])
stats = {t: {"ev_trade": 1.0, "avg_win_pct": 1.0, "avg_loss_pct": -0.5, "win_rate": 0.5} for t in SIDES}


def select(_tickers):
    engine._rolling_stats_by_window = {w: stats for w in ("M1", "A1", "A2")}
    return []


def send_signals():
    for window, ticker, when in SIGNALS:
        while now() < at(when):
            time.sleep(5)
        engine._on_signal_for_window(window, event(ticker))


signal_engine = MagicMock()
signal_engine.get_latest_bar.side_effect = latest_bar
config.disable_notifications()
patches = [patch.object(m, "_notify", lambda *_a, **_k: None) for m in (trade_engine, position_monitor, order_executor)
           if hasattr(m, "_notify")]
patches += [patch.object(m, "_now_et", now) for m in (trade_engine, position_monitor)]
patches += [patch.object(trade_engine, "LiveSignalEngine", return_value=signal_engine),
            patch.object(trade_engine, "BarRecorder", MagicMock()),
            patch.object(trade_engine, "_save_session", lambda *_a, **_k: None),
            patch.object(trade_engine, "_load_session", lambda _d: []),
            patch.object(trade_engine, "_load_session_metadata", lambda _d: None),
            patch.object(engine, "_run_window_selectors", select),
            patch.object(engine, "_check_ws_health", lambda _n: None),
            patch("time.sleep", lambda s: real_sleep(s / SPEED))]
for p in patches:
    p.start()
threading.Thread(target=send_signals, daemon=True).start()
engine.run(tickers_override=list(SIDES))
ended = now()

print(f"{day:%a %Y-%m-%d}  engine started {started:%H:%M}, run() returned {ended:%H:%M:%S}")
for t, text in lines:
    print(f"  {t:%H:%M:%S}  {text[:125]}")
print("orders at the broker:")
for t, action, symbol, qty, kind in broker.orders:
    print(f"  {t:%H:%M:%S}  {action:10s} {symbol:5s} {qty:4d}  {kind}")
print("held at the broker afterwards:", broker.get_open_positions() or "nothing")
