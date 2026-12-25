"""Named broker accounts, for engines that trade an account of their own (`--account NAME`). An engine without the flag keeps
the keys in config.json.

`accounts.json` next to this file, never in git:
    {"hgtp_paper": {"broker": "alpaca", "live": false, "account_number": "...", "api_key": "...", "secret_key": "..."},
     "wave_sim": {"broker": "tradestation", "live": false, "account_number": "..."}}

A TradeStation account has no keys of its own: the login in config.json (tradestation_auth.py) reaches the simulator and
all live accounts, `live` picks which. config.json's `tradestation` environment and account_key don't count here. An
account that config.json names too is refused, as the engines there trade it, unless its section says "shared": true.

Nothing here falls back to other keys: orders in the wrong account are worse than an engine that doesn't start."""

import hashlib
import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

ACCOUNTS_FILE = Path(__file__).with_name("accounts.json")
BROKERS = ("alpaca", "tradestation")
TRIES, WAIT_SECONDS = 6, 10  # at a broker that can't be reached for a moment
_TEXTS = {"alpaca": ("broker", "account_number", "api_key", "secret_key"), "tradestation": ("broker", "account_number")}


class AccountError(Exception):
    """The account can't be used; the message says why, without keys."""


class AccountUnreachable(AccountError):
    """The broker gave no answer, or none that says anything about the account."""


@dataclass(frozen=True)
class Account:
    name: str
    broker: str
    live: bool
    account_number: str = field(repr=False)
    api_key: str = field(default="", repr=False)
    secret_key: str = field(default="", repr=False)
    shared: bool = False  # config.json names it too, and that is meant (TradeStation)


def load_account(name: str, path=None) -> Account:
    path = Path(path or ACCOUNTS_FILE)
    try:
        sections = json.loads(path.read_text(), object_pairs_hook=_no_key_twice)
    except FileNotFoundError:
        raise AccountError(f"account {name}: there is no {path}") from None
    except ValueError as exc:  # its text can't show a key: a position, or the name written twice
        raise AccountError(f"{path}: {exc}") from None
    section = sections.get(name) if isinstance(sections, dict) else None
    if not isinstance(section, dict):
        known = ", ".join(sorted(sections)) if isinstance(sections, dict) else ""
        raise AccountError(f"no account {name} in {path} (there: {known or 'none'})")
    at_tradestation = section.get("broker") == "tradestation"
    texts = _TEXTS["tradestation" if at_tradestation else "alpaca"]
    wrong = sorted((set(section) - ({"shared"} if at_tradestation else set())) ^ {*texts, "live"})
    if wrong:
        raise AccountError(f"account {name}: missing or unknown: {', '.join(wrong)}")
    empty = [key for key in texts if not isinstance(section[key], str) or not section[key].strip(". ")]
    if empty:
        raise AccountError(f"account {name}: not filled in, or not a text: {', '.join(empty)}")
    spaced = [key for key in texts if section[key].split() != [section[key]]]
    if spaced:  # such a key would come back in the text of the error that sending it raises
        raise AccountError(f"account {name}: a space or line break in: {', '.join(spaced)}")
    if type(section["live"]) is not bool:
        raise AccountError(f"account {name}: live has to be true or false")
    if type(section.get("shared", False)) is not bool:
        raise AccountError(f"account {name}: shared has to be true or false")
    if section["broker"] not in BROKERS:
        raise AccountError(f"account {name}: only {', '.join(BROKERS)} accounts can be used by name, not {section['broker']}")
    return Account(name=name, **section)


def check_flags(account: Account, live_flag: bool, broker_flag=None):
    """The command line has to say the same as the account's section."""
    if broker_flag is not None and broker_flag != account.broker:
        raise AccountError(f"account {account.name} is at {account.broker}, --execution-broker says {broker_flag}")
    if account.live and not live_flag:
        raise AccountError(f"account {account.name} is a live account and --live is missing")
    if live_flag and not account.live:
        raise AccountError(f"account {account.name} is a paper account, --live is for live ones")


def account_id(account: Account) -> str:
    """For an engine's state file: the name, and the account it stands for in a form that isn't its number."""
    return f"{account.name}/{hashlib.sha256(account.account_number.encode()).hexdigest()[:8]}"


def account_client(account: Account, sip_quote_client=None):
    """The account's client, once the broker has confirmed that the keys belong to it."""
    if account.broker == "tradestation":
        return _tradestation_client(account)
    from alpha_tech_tracker.trade_api.alpaca_client.client import AlpacaAPIClient
    client = AlpacaAPIClient(api_key=account.api_key, secret_key=account.secret_key, is_paper_trading=not account.live,
                             sip_quote_client=sip_quote_client)
    number = _ask(account, client.get_accounts)["account_id"]
    if str(number) != account.account_number:
        raise AccountError(f"account {account.name}: its keys belong to another account than its account_number")
    return client


def _tradestation_client(account: Account):
    from alpha_tech_tracker.trade_api.tradestation.client import TradeStationAPIClient
    from . import config
    if not config._TRADESTATION_SESSION_TOKENS.get("access_token"):
        raise AccountError(f"account {account.name}: no TradeStation login in config.json, run tradestation_auth.py")
    client = TradeStationAPIClient(selected_account_key=account.account_number,
                                   environment="live" if account.live else "sim")
    client.restore_session(config._TRADESTATION_SESSION_TOKENS)
    listed = _ask(account, client.list_accounts)
    if account.account_number == _config_account(listed, account.live) and not account.shared:
        raise AccountError(f"account {account.name}: the engines without --account trade the same one (config.json); use "
                           f'another, or say "shared": true')
    found = [a for a in listed if str(a.get("AccountID")) == account.account_number]
    if not found:
        raise AccountError(f"account {account.name}: the TradeStation login has no such account_number "
                           f"{'among its live accounts' if account.live else 'at the simulator'}")
    kind, status = found[0].get("AccountType"), found[0].get("Status")
    if kind != "Margin" or status != "Active":  # a cash account can't short, and its sales settle a day later
        raise AccountError(f"account {account.name}: needs an active margin account, this one is {kind}, {status}")
    return client


def _config_account(listed, live):
    """The number of the account an engine without --account trades: config.json's, else the one its client picks."""
    from . import config
    from alpha_tech_tracker.trade_api.tradestation.client import first_active_account
    if config.TRADESTATION_ACCOUNT_KEY is not None:
        return str(config.TRADESTATION_ACCOUNT_KEY)
    if live != (config.TRADESTATION_ENVIRONMENT != "sim") or not listed:
        return None
    return first_active_account(listed)


def _ask(account: Account, request):
    try:
        return request()
    except Exception as exc:  # without its text and without the exception itself: they can hold the request's headers
        status = _status_code(exc)
        kind = AccountUnreachable if status is None or status == 429 or status >= 500 else AccountError
        raise kind(f"account {account.name}: the broker did not say which account it is "
                   f"({type(exc).__name__}{'' if status is None else f' {status}'})") from None


def reach_account(account: Account, sip_quote_client=None, tries=TRIES, sleep=time.sleep):
    """account_client, asked again when the broker can't be reached. Wrong keys or another account are refused at once."""
    for left in reversed(range(tries)):
        try:
            return account_client(account, sip_quote_client)
        except AccountUnreachable as exc:
            if not left:
                raise
            logger.warning("%s; asking again in %d s", exc, WAIT_SECONDS)
            sleep(WAIT_SECONDS)


def _status_code(exc):
    for name in ("status_code", "code"):  # Alpaca's errors, TradeStation's
        try:
            return int(getattr(exc, name))
        except Exception:
            continue
    return None


def _no_key_twice(pairs):
    keys = [key for key, _ in pairs]
    twice = sorted({key for key in keys if keys.count(key) > 1})
    if twice:
        raise ValueError(f"written twice: {', '.join(twice)}")
    return dict(pairs)
