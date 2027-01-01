"""Is the TradeStation account ready for an engine? Reads only: login, accounts, balance, positions and working orders.

    python -m alpha_tech_tracker.op_momentum_strategy.check_tradestation_account --account-ending 123 --capital 1000

Account numbers are shown by their last three characters. Without --account-ending it checks the config.json account.
Ends with READY (exit code 0) or NOT READY (1) and what is missing."""
import argparse
import sys

from . import config
from ..trade_api.tradestation.client import TradeStationAPIClient

SPARE = 0.03  # above the capital, so that a limit order a little over the quote isn't refused
MIN_MARGIN_EQUITY = 2000  # below it a margin account may not sell short
_ENDED = ("filled", "canceled", "cancelled", "expired", "rejected", "replaced")


def _masked(number) -> str:
    return "..." + str(number)[-3:]


def list_accounts(client) -> list:
    data = client._parse(client._session.get(client._v3_base_url + "/brokerage/accounts"))
    return data if isinstance(data, list) else data["Accounts"]


def find_account(accounts: list, ending: str) -> dict:
    found = [a for a in accounts if ending and str(a["AccountID"]).endswith(ending)]
    if len(found) != 1:
        raise LookupError(f"{len(found)} accounts end with {ending!r}; there are "
                          + ", ".join(f"{_masked(a['AccountID'])} ({a.get('AccountType')})" for a in accounts))
    return found[0]


def problems(client, account: dict, capital: float) -> list:
    """What keeps an engine with this capital from trading the account. client: set to that account."""
    found = []
    if account.get("Status") != "Active":
        found.append(f"the account is {account.get('Status')}")
    if account.get("AccountType") != "Margin":
        found.append(f"it is a {account.get('AccountType')} account; shorts need a margin account")
    balance = client.get_accounts()
    if balance["equity"] < max(capital * (1 + SPARE), MIN_MARGIN_EQUITY):
        found.append(f"its equity doesn't cover ${capital:,.0f} plus {SPARE:.0%}")
    if balance["buying_power"] < capital * (1 + SPARE):
        found.append(f"its buying power doesn't cover ${capital:,.0f} plus {SPARE:.0%}")
    held = client.get_open_positions()
    if held:
        found.append(f"it holds {', '.join(sorted(held))}")
    working = {client._normalize_order(raw)["symbol"] for raw in client._todays_order_list()
               if client._normalize_order(raw)["status"] not in _ENDED}
    if working:
        found.append(f"it has working orders in {', '.join(sorted(working))}")
    return found


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--account-ending", help="last characters of the account number")
    parser.add_argument("--capital", type=float, required=True, help="what the engine will trade")
    args = parser.parse_args(argv)
    config._load_config()
    client = TradeStationAPIClient(environment=config.TRADESTATION_ENVIRONMENT)
    client.restore_session(config._TRADESTATION_SESSION_TOKENS)
    if not client.verify_session():
        print("NOT READY: the TradeStation login is missing or expired (tradestation_auth.py)")
        return 1
    try:
        account = find_account(list_accounts(client), args.account_ending or config.TRADESTATION_ACCOUNT_KEY or "")
    except LookupError as exc:
        print(f"NOT READY: {exc}")
        return 1
    client._account_key = str(account["AccountID"])
    print(f"environment {config.TRADESTATION_ENVIRONMENT}, account {_masked(client._account_key)}, "
          f"{account.get('AccountType')}")
    found = problems(client, account, args.capital)
    print("\n".join(f"NOT READY: {problem}" for problem in found) or "READY")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
