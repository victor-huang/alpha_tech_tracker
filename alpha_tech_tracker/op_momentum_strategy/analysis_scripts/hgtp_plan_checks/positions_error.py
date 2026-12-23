"""One failed positions request at the broker: what does the 2-minute quantity sync do with an open position? Stubs only."""
import logging
from datetime import timedelta
from decimal import Decimal as D
from unittest.mock import MagicMock, patch

from alpha_tech_tracker.op_momentum_strategy import position_monitor
from alpha_tech_tracker.op_momentum_strategy.models import ActivePosition
from alpha_tech_tracker.op_momentum_strategy.position_monitor import PositionMonitor
from alpha_tech_tracker.op_momentum_strategy.replay import _now_et
from alpha_tech_tracker.trade_api.alpaca_client.client import AlpacaAPIClient
from alpha_tech_tracker.trade_api.etrade.client import EtradeAPIClient
from alpha_tech_tracker.trade_api.tradestation.client import TradeStationAPIClient

logging.disable(logging.CRITICAL)


def position():
    return ActivePosition(ticker="AMD", signal="BULLISH", option_symbol="", entry_order_id="1", contracts=0,
                          entry_stock_price=D("400"), or_high=D("401"), or_low=D("399"), or_range=D("2"),
                          hard_stop_price=D("399"), fallback_price=D("399"), trade_type="stock", shares=25,
                          entry_time=_now_et() - timedelta(minutes=30), slot_capital=D("10000"), window_label="M1")


def response(status, body):
    r = MagicMock(status_code=status)
    r.json.return_value = body
    return r


def tradestation(status, body):
    c = TradeStationAPIClient(client_id="x", client_secret="y", selected_account_key="A1")
    c._session = MagicMock()
    c._session.get = lambda url, **kw: (response(status, body) if url.endswith("/positions")
                                        else response(200, {"Orders": []}))
    return c


def etrade_error():
    c = EtradeAPIClient.__new__(EtradeAPIClient)
    c._selected_account_id, c._session, c._base_url = "x", MagicMock(), lambda: ""
    c._parse_response = MagicMock(side_effect=RuntimeError("HTTP 503"))
    return c


def alpaca_error():
    c = AlpacaAPIClient.__new__(AlpacaAPIClient)
    c._trading_client = MagicMock()
    c._trading_client.get_all_positions.side_effect = RuntimeError("HTTP 503")
    return c


held = {"Positions": [{"Symbol": "AMD", "Quantity": "25"}]}
cases = [("TradeStation, request fine", tradestation(200, held)),
         ("TradeStation, one HTTP 503 with a JSON body", tradestation(503, {"Message": "Service unavailable"})),
         ("TradeStation, one HTTP 429 (rate limit)", tradestation(429, {"Message": "Quota exceeded"})),
         ("E*TRADE, request failed", etrade_error()),
         ("Alpaca, request failed", alpaca_error())]
for name, client in cases:
    closed = []
    m = PositionMonitor(client, MagicMock(), close_callback=closed.append)
    pos = position()
    m.add_position(pos)
    notes = []
    with patch.object(position_monitor, "_notify", notes.append), patch.object(position_monitor.time, "sleep"):
        m._sync_open_position_qtys()
    print(f"{name:46s} still tracked: {str(pos in m.get_all_positions()):5s} shares: {pos.shares:3d}  alert: {notes[:1] or '-'}")
