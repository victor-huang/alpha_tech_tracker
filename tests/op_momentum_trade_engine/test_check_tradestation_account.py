import pytest

from alpha_tech_tracker.op_momentum_strategy import check_tradestation_account as check
from alpha_tech_tracker.trade_api.tradestation.client import TradeStationAPIClient

MARGIN = {"AccountID": "1111669", "AccountType": "Margin", "Status": "Active"}
FUTURES = {"AccountID": "210V15", "AccountType": "Futures", "Status": "Active"}


@pytest.fixture
def client(mocker):
    client = TradeStationAPIClient(selected_account_key="1111669")
    mocker.patch.object(client, "get_accounts", return_value={"equity": 1100.0 * 10, "buying_power": 20000.0})
    mocker.patch.object(client, "get_open_positions", return_value={})
    mocker.patch.object(client, "_todays_order_list", return_value=[])
    return client


def test_ready(client):
    assert check.problems(client, MARGIN, 10000) == []


@pytest.mark.parametrize("change, said", [
    (lambda c, a: c.get_accounts.return_value.update(equity=10200.0), "equity"),
    (lambda c, a: c.get_accounts.return_value.update(buying_power=10200.0), "buying power"),
    (lambda c, a: a.update(AccountType="Cash"), "margin account"),
    (lambda c, a: a.update(Status="Closed"), "Closed"),
    (lambda c, a: setattr(c.get_open_positions, "return_value", {"BE": {"qty": 1.0}}), "holds BE"),
    (lambda c, a: setattr(c._todays_order_list, "return_value", [
        {"OrderID": "1", "Status": "OPN", "Legs": [{"Symbol": "APP", "QuantityOrdered": "1"}]}]), "working orders in APP"),
])
def test_each_problem_is_named(client, change, said):
    account = dict(MARGIN)
    change(client, account)
    found = check.problems(client, account, 10000)
    assert len(found) == 1 and said in found[0]


def test_an_ended_order_is_no_problem(client):
    client._todays_order_list.return_value = [{"OrderID": "1", "Status": "FLL", "Legs": [{"Symbol": "APP"}]}]
    assert check.problems(client, MARGIN, 10000) == []


def test_a_small_margin_account_cannot_short(client):
    client.get_accounts.return_value.update(equity=1500.0)
    assert "equity" in check.problems(client, MARGIN, 1000)[0]


def test_the_account_is_found_by_its_ending():
    assert check.find_account([FUTURES, MARGIN], "669") is MARGIN
    for ending in ("", "999", "1"):
        with pytest.raises(LookupError) as error:
            check.find_account([FUTURES, MARGIN], ending)
        assert "1111669" not in str(error.value)
