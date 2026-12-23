"""Does the shared stock order function work with each broker client's own signatures? No network: sessions are mocks."""
import logging
from unittest.mock import MagicMock, patch

from alpaca.data.enums import DataFeed

from alpha_tech_tracker.op_momentum_strategy import order_executor
from alpha_tech_tracker.trade_api.etrade.client import EtradeAPIClient
from alpha_tech_tracker.trade_api.tradestation.client import TradeStationAPIClient

logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
logging.getLogger().handlers[0].setLevel(logging.CRITICAL)


def run(name, client, **kw):
    with patch.object(order_executor.time, "sleep"):
        try:
            out = order_executor.place_stock_order(client, "ALAB", 10, kw.pop("action", "BUY_OPEN"), signal_price=200.0, **kw)
            print(f"{name:55s} -> returned total_filled_qty={out.get('total_filled_qty')} order_id={out.get('order_id')}")
        except Exception as exc:
            print(f"{name:55s} -> raised {type(exc).__name__}: {exc}")


def etrade():
    client = EtradeAPIClient.__new__(EtradeAPIClient)
    client._session = MagicMock()
    client._selected_account_id = "x"
    client._is_sandbox_enabled = False
    client._base_url = lambda: "https://example.invalid"
    quote = {"QuoteResponse": {"QuoteData": [{"All": {"bid": 199.9, "ask": 200.1}}]}}
    client._parse_response = lambda r: quote
    return client


run("etrade, no feed argument (as the wave runner calls it)", etrade())
run("etrade, feed argument (as the opening-range engine)", etrade(), feed=DataFeed.IEX)
run("etrade, short entry", etrade(), action="SELL_SHORT")

ts = TradeStationAPIClient(client_id="x", client_secret="y", selected_account_key="A1")
ts._session = MagicMock()
sent = []


def fake_post(url, json):
    sent.append(json)
    r = MagicMock(status_code=200)
    r.json.return_value = {"Orders": [{"OrderID": str(len(sent)), "Message": "ok"}]}
    return r


def fake_get(url, params=None):
    r = MagicMock(status_code=200)
    if "/data/quote/" in url:
        r.json.return_value = {"Quotes": [{"Symbol": "ALAB", "Bid": 199.9, "Ask": 200.1}]}
    else:
        r.json.return_value = {"Orders": [{"OrderID": str(len(sent)), "Status": "FLL", "OpenedDateTime": "t",
                                           "FilledPrice": "200", "Legs": [{"ExecQuantity": "10", "QuantityOrdered": "10",
                                                                           "Symbol": "ALAB"}]}]}
    return r


ts._session.post = fake_post
ts._session.get = fake_get
run("tradestation, feed argument", ts, feed=DataFeed.IEX)
print("   sent:", sent[-1])
ts.place_stock_order("ALAB", 10, side="SELL", order_type="MARKET", time_in_force="CLS", trade_action="SELL_CLOSE")
print("   closing-auction order as the plan writes it (time_in_force=CLS):", sent[-1]["TimeInForce"])
