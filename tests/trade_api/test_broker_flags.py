"""What a client can say or do beyond the common part: a stock's flags at the broker, extended-hours orders."""
from types import SimpleNamespace

import pytest
from alpaca.trading.enums import AssetStatus

from alpha_tech_tracker.trade_api.alpaca_client.client import AlpacaAPIClient, APIInvalidArgumentError
from alpha_tech_tracker.trade_api.etrade.client import EtradeAPIClient
from alpha_tech_tracker.trade_api.tradestation.client import TradeStationAPIClient


@pytest.fixture
def alpaca(mocker):
    client = AlpacaAPIClient(api_key="k", secret_key="s")
    client._trading_client = mocker.Mock()
    return client


@pytest.mark.parametrize("asset,expected", [
    ((True, AssetStatus.ACTIVE, True, True), (True, True, True)),
    ((True, AssetStatus.INACTIVE, True, False), (False, True, False)),
    ((False, AssetStatus.ACTIVE, False, False), (False, False, False))])
def test_alpaca_asset_flags(alpaca, asset, expected):
    names = ("tradable", "status", "shortable", "easy_to_borrow")
    alpaca._trading_client.get_asset.return_value = SimpleNamespace(**dict(zip(names, asset)))
    assert alpaca.asset_flags("BE") == dict(zip(("tradable", "shortable", "easy_to_borrow"), expected))
    alpaca._trading_client.get_asset.assert_called_once_with("BE")


def test_a_failed_request_is_not_an_answer(alpaca):
    alpaca._trading_client.get_asset.side_effect = ConnectionError
    with pytest.raises(ConnectionError):
        alpaca.asset_flags("BE")


@pytest.mark.parametrize("client", [TradeStationAPIClient, EtradeAPIClient])
def test_other_brokers_know_no_flags_and_no_extended_hours(client):
    broker = client.__new__(client)
    assert broker.asset_flags("BE") == {"tradable": None, "shortable": None, "easy_to_borrow": None}
    assert not broker.supports_extended_hours
    with pytest.raises(TypeError, match="extended_hours"):
        broker.place_stock_order("BE", 1, side="SELL", order_type="LIMIT", limit_price=1.0, extended_hours=True)


def _sent(alpaca, **options):
    try:
        alpaca.place_stock_order("BE", 5, **options)
    except TypeError:
        pass  # the stand-in's answer is no order
    return alpaca._trading_client.submit_order.call_args[1]["order_data"].to_request_fields()


def test_an_extended_hours_order(alpaca):
    fields = _sent(alpaca, side="SELL", order_type="LIMIT", limit_price=9.5, extended_hours=True)
    assert fields["extended_hours"] is True and alpaca.supports_extended_hours


@pytest.mark.parametrize("options", [dict(order_type="LIMIT", limit_price=9.5), dict(order_type="MARKET")])
def test_other_orders_don_t_mention_it(alpaca, options):
    assert "extended_hours" not in _sent(alpaca, side="SELL", **options)


@pytest.mark.parametrize("options", [
    dict(order_type="MARKET"), dict(order_type="LIMIT", limit_price=9.5, time_in_force="CLS")])
def test_only_a_limit_order_for_the_day_can_be_one(alpaca, options):
    with pytest.raises(APIInvalidArgumentError, match="extended_hours"):
        alpaca.place_stock_order("BE", 5, side="SELL", extended_hours=True, **options)
    alpaca._trading_client.submit_order.assert_not_called()
