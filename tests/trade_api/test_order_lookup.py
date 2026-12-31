"""Client order IDs, find_order, refusal wording and request timeouts of the Alpaca and TradeStation clients."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from alpaca.common.exceptions import APIError as AlpacaError

from alpha_tech_tracker.op_momentum_strategy.order_submit import is_refusal
from alpha_tech_tracker.trade_api.alpaca_client.client import AlpacaAPIClient
from alpha_tech_tracker.trade_api.execution_client import InsufficientFundsError, OrderRefusedError
from alpha_tech_tracker.trade_api.tradestation.client import APIError, TradeStationAPIClient


def _alpaca():
    client = AlpacaAPIClient.__new__(AlpacaAPIClient)
    client._trading_client = MagicMock()
    return client


def _alpaca_error(status, message="x"):
    return AlpacaError(f'{{"code":{status}10000,"message":"{message}"}}',
                       SimpleNamespace(response=SimpleNamespace(status_code=status)))


@pytest.mark.parametrize("order_type,extra", [("MARKET", {}), ("LIMIT", {"limit_price": 10.0})])
def test_alpaca_sends_the_client_order_id(order_type, extra):
    client = _alpaca()
    client.place_stock_order("BE", 5, "BUY", order_type, client_order_id="abc", **extra)
    assert client._trading_client.submit_order.call_args[1]["order_data"].client_order_id == "abc"


def test_alpaca_find_order():
    client = _alpaca()
    found = client._trading_client.get_order_by_client_id.return_value
    found.qty, found.filled_qty, found.filled_avg_price, found.limit_price, found.stop_price = "5", "5", "9", None, None
    order = client.find_order("abc")
    client._trading_client.get_order_by_client_id.assert_called_once_with("abc")
    assert order["order_id"] == str(found.id) and order["filled_qty"] == 5 and order["quantity"] == 5


def test_alpaca_find_order_none_only_when_the_broker_says_so():
    client = _alpaca()
    client._trading_client.get_order_by_client_id.side_effect = _alpaca_error(404)
    assert client.find_order("abc") is None
    for error in (_alpaca_error(500), ConnectionError("x")):
        client._trading_client.get_order_by_client_id.side_effect = error
        with pytest.raises(type(error)):
            client.find_order("abc")


@pytest.mark.parametrize("message,other", [
    ("insufficient buying power", False),
    ("insufficient qty available for order (requested: 60, available: 0)", True),
    ("asset BE cannot be sold short: no locates for account", True),
])
def test_alpaca_refusal_wording(message, other):
    client = _alpaca()
    client._trading_client.submit_order.side_effect = Exception(f'{{"code":40310000,"message":"{message}"}}')
    with pytest.raises(InsufficientFundsError) as error:
        client.place_stock_order("BE", 5)
    assert isinstance(error.value, OrderRefusedError) is other


def test_alpaca_todays_orders_asks_for_every_state_of_the_symbol():
    client = _alpaca()
    order = SimpleNamespace(
        id="7", client_order_id="abc", symbol="BE", qty="5", filled_qty="2", side=SimpleNamespace(value="sell"),
        type=SimpleNamespace(value="limit"), status=SimpleNamespace(value="new"), limit_price="10", stop_price=None,
        filled_avg_price="10", submitted_at=datetime.now(timezone.utc), filled_at=None, canceled_at=None, expired_at=None)
    by_amount = SimpleNamespace(**dict(vars(order), qty=None))  # has no share count; the engine never sends one
    client._trading_client.get_orders.return_value = [by_amount, order]
    found, = client.get_todays_orders("BE")
    request = client._trading_client.get_orders.call_args[0][0]
    assert request.symbols == ["BE"] and request.status.value == "all" and request.after.hour in (4, 5, 0)
    assert (found["order_id"], found["side"], found["quantity"], found["filled_qty"]) == ("7", "sell", 5, 2)


# --- TradeStation --------------------------------------------------------


def _response(data, status=200):
    return SimpleNamespace(status_code=status, json=lambda: data)


def _tradestation():
    client = TradeStationAPIClient("id", "secret", selected_account_key="SIM1", environment="sim")
    client._session = MagicMock()
    return client


def _ts_order(order_id="7", side="Buy", quantity="5", symbol="BE", opened=None, **extra):
    opened = opened or datetime.now(timezone.utc)
    return dict({"OrderID": order_id, "Status": "FLL", "OpenedDateTime": opened.strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "OrderType": "Limit", "LimitPrice": "10", "FilledPrice": "10",
                 "Legs": [{"Symbol": symbol, "BuyOrSell": side, "QuantityOrdered": quantity,
                           "ExecQuantity": quantity}]}, **extra)


def _lose_answer(client, **order):
    client._session.post.side_effect = ConnectionError("lost")
    with pytest.raises(ConnectionError):
        client.place_stock_order("BE", 5, "BUY", "LIMIT", limit_price=10.0, trade_action="BUY_OPEN",
                                 client_order_id="abc", **order)


def test_tradestation_sends_the_order_confirm_id():
    client = _tradestation()
    client._session.post.return_value = _response({"Orders": [{"OrderID": "7"}]})
    client.place_stock_order("BE", 5, client_order_id="abc")
    assert client._session.post.call_args[1]["json"]["OrderConfirmID"] == "abc"
    client.place_stock_order("BE", 5)
    assert "OrderConfirmID" not in client._session.post.call_args[1]["json"]


def test_tradestation_find_order_by_what_was_sent():
    client = _tradestation()
    _lose_answer(client)
    client._session.get.return_value = _response({"Orders": [
        _ts_order("1", symbol="SNDK"), _ts_order("2", side="Sell"), _ts_order("3", quantity="6"),
        _ts_order("4", opened=datetime.now(timezone.utc) - timedelta(minutes=10)),
        _ts_order("5", LimitPrice="11"), _ts_order("6", OrderType="Market"), _ts_order("7")]})
    order = client.find_order("abc")
    assert order["order_id"] == "7" and order["filled_qty"] == 5 and order["status"] == "filled"


def test_tradestation_find_order_skips_orders_it_already_knows():
    client = _tradestation()
    client._session.post.return_value = _response({"Orders": [{"OrderID": "7"}]})
    client.place_stock_order("BE", 5, "BUY", "LIMIT", limit_price=10.0, trade_action="BUY_OPEN",
                             client_order_id="earlier")
    _lose_answer(client)
    client._session.get.return_value = _response({"Orders": [_ts_order("7")]})
    assert client.find_order("abc") is None
    client._session.get.return_value = _response({"Orders": [_ts_order("7"), _ts_order("8")]})
    assert client.find_order("abc")["order_id"] == "8"
    assert client.find_order("earlier")["order_id"] == "7"


def test_tradestation_find_order_raises_when_the_lookup_failed():
    client = _tradestation()
    _lose_answer(client)
    client._session.get.return_value = _response({"Message": "busy"}, 503)
    with pytest.raises(APIError):
        client.find_order("abc")
    client._session.get.return_value = _response({"Orders": [], "Errors": [{"AccountID": "SIM1", "Error": "x"}]})
    with pytest.raises(APIError):
        client.find_order("abc")
    with pytest.raises(LookupError):
        client.find_order("sent by another process")


def test_tradestation_todays_orders_of_a_symbol():
    client = _tradestation()
    client._session.get.return_value = _response({"Orders": [
        _ts_order("1", symbol="SNDK"), _ts_order("2", side="Sell"), _ts_order("3", symbol="BE 270115C20", Status="OPN")]})
    assert [(o["order_id"], o["side"]) for o in client.get_todays_orders("BE")] == [("2", "Sell")]
    assert [o["status"] for o in client.get_todays_orders("BE270115C00020000")] == ["open"]
    client._session.get.return_value = _response({"Orders": [], "Errors": [{"Error": "x"}]})
    with pytest.raises(APIError):
        client.get_todays_orders("BE")


def test_tradestation_answer_without_an_order_id_is_an_error():
    client = _tradestation()
    client._session.post.return_value = _response({"Orders": [{"Error": "FAILED", "Message": "not accepted"}]})
    with pytest.raises(APIError, match="not accepted"):
        client.place_stock_order("BE", 5)


def test_tradestation_requests_time_out():
    client = TradeStationAPIClient("id", "secret", selected_account_key="SIM1", environment="sim")
    with patch("requests_oauthlib.OAuth2Session.request") as request:
        client._build_session({"access_token": "x"})
        client._session.get("https://x")
        client._session.post("https://x", json={}, timeout=None)
        client._session.get("https://x", timeout=(10, 90))
    timeouts = [call[1]["timeout"] for call in request.call_args_list]
    assert timeouts == [(10, 30), (10, 30), (10, 90)]


@pytest.mark.parametrize("code,status", [("FLP", "canceled"), ("OUT", "canceled"), ("UCN", "open"), ("FLL", "filled")])
def test_tradestation_ended_and_working_orders(code, status):
    client = _tradestation()
    client._session.get.return_value = _response({"Orders": [_ts_order("7", Status=code)]})
    order = client.order_status("7")
    assert order["status"] == status and order["order_type"] == "Limit"


@pytest.mark.parametrize("answer", [{"Orders": []}, {"Orders": [], "Errors": [{"Error": "x"}]}])
def test_tradestation_order_missing_from_the_list_is_unknown(answer):
    client = _tradestation()
    client._session.get.return_value = _response(answer)
    assert client.order_status("7")["status"] == "unknown"


REPEATED = {"Orders": [{"Error": "FAILED", "OrderID": "9",  # as the simulator answers, with status 200
                        "Message": "Order failed. OrderConfirmID must be unique and no longer than 22 characters."}]}


def test_tradestation_refused_order_is_not_a_placed_one():
    client = _tradestation()
    client._session.post.return_value = _response(REPEATED)
    with pytest.raises(APIError, match="must be unique") as error:
        client.place_stock_order("BE", 5, client_order_id="abc")
    assert is_refusal(error.value)
    client._session.post.return_value = _response(
        {"Orders": [{"Error": "FAILED", "OrderID": "9", "Message": "Order failed. Not enough buying power."}]})
    with pytest.raises(APIError):
        client.place_stock_order("BE", 5)


@pytest.mark.parametrize("status,filled", [("DON", "0"), ("FLL", "5"), ("FLP", "2"), ("OUT", "0")])
def test_tradestation_repeated_id_finds_the_first_order(status, filled):
    client = _tradestation()
    _lose_answer(client)
    first, refused = _ts_order("7", Status=status), _ts_order("9", Status="REJ")
    first["Legs"][0]["ExecQuantity"], refused["Legs"][0]["ExecQuantity"] = filled, "0"
    client._session.get.return_value = _response({"Orders": [refused, first]})
    found = client.find_order("abc")  # the refusal's answer lost too
    assert found["order_id"] == "7" or (status == "OUT" and not found["filled_qty"])
    client._session.post.side_effect = None
    client._session.post.return_value = _response(REPEATED)
    with pytest.raises(APIError):
        client.place_stock_order("BE", 5, "BUY", "LIMIT", limit_price=10.0, trade_action="BUY_OPEN", client_order_id="abc")
    assert client.find_order("abc")["order_id"] == "7"


def _option_order(client):
    return client.place_option_order("BE", price=2.5, quantity=2, _option_symbol_override="BE260116C00100000")


@pytest.mark.parametrize("message,error", [
    ("Order failed. Not enough buying power.", APIError),
    ("Order failed. Insufficient buying power.", InsufficientFundsError),
])
def test_tradestation_refused_option_order_is_not_a_placed_one(message, error):
    client = _tradestation()
    client._session.post.return_value = _response({"Orders": [{"Error": "FAILED", "OrderID": "9", "Message": message}]})
    with pytest.raises(error, match="Order failed"):
        _option_order(client)


@pytest.mark.parametrize("answer", [{"Orders": []}, {"Orders": [{"Error": "FAILED", "Message": "x"}]}, {}])
def test_tradestation_option_order_without_an_id_is_not_a_placed_one(answer):
    client = _tradestation()
    client._session.post.return_value = _response(answer)
    with pytest.raises(APIError):
        _option_order(client)


@pytest.mark.parametrize("extra", [{}, {"Error": "OK"}, {"Error": None}])
def test_tradestation_accepted_option_order(extra):
    client = _tradestation()
    client._session.post.return_value = _response({"Orders": [dict(OrderID="9", Message="Sent order", **extra)]})
    assert _option_order(client)["order_id"] == "9"
