"""Named broker accounts, for engines that trade an account of their own (`--account NAME`). An engine without the flag keeps
the keys in config.json.

`accounts.json` next to this file, never in git:
    {"hgtp_paper": {"broker": "alpaca", "live": false, "account_number": "...", "api_key": "...", "secret_key": "..."}}

Nothing here falls back to other keys: orders in the wrong account are worse than an engine that doesn't start."""

import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

ACCOUNTS_FILE = Path(__file__).with_name("accounts.json")
BROKERS = ("alpaca",)
TRIES, WAIT_SECONDS = 6, 10  # at a broker that can't be reached for a moment
_TEXTS = ("broker", "account_number", "api_key", "secret_key")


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
    api_key: str = field(repr=False)
    secret_key: str = field(repr=False)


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
    wrong = sorted(set(section) ^ {*_TEXTS, "live"})
    if wrong:
        raise AccountError(f"account {name}: missing or unknown: {', '.join(wrong)}")
    empty = [key for key in _TEXTS if not isinstance(section[key], str) or not section[key].strip(". ")]
    if empty:
        raise AccountError(f"account {name}: not filled in, or not a text: {', '.join(empty)}")
    spaced = [key for key in _TEXTS if section[key].split() != [section[key]]]
    if spaced:  # such a key would come back in the text of the error that sending it raises
        raise AccountError(f"account {name}: a space or line break in: {', '.join(spaced)}")
    if type(section["live"]) is not bool:
        raise AccountError(f"account {name}: live has to be true or false")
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


def account_client(account: Account, sip_quote_client=None):
    """The account's client, once the broker has confirmed that the keys belong to it."""
    from alpha_tech_tracker.trade_api.alpaca_client.client import AlpacaAPIClient
    client = AlpacaAPIClient(api_key=account.api_key, secret_key=account.secret_key, is_paper_trading=not account.live,
                             sip_quote_client=sip_quote_client)
    try:
        number = client.get_accounts()["account_id"]
    except Exception as exc:  # without its text and without the exception itself: they can hold the request's headers
        status = _status_code(exc)
        kind = AccountUnreachable if status is None or status == 429 or status >= 500 else AccountError
        raise kind(f"account {account.name}: the broker did not say which account it is "
                   f"({type(exc).__name__}{'' if status is None else f' {status}'})") from None
    if str(number) != account.account_number:
        raise AccountError(f"account {account.name}: its keys belong to another account than its account_number")
    return client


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
    try:
        return int(exc.status_code)
    except Exception:
        return None


def _no_key_twice(pairs):
    keys = [key for key, _ in pairs]
    twice = sorted({key for key in keys if keys.count(key) > 1})
    if twice:
        raise ValueError(f"written twice: {', '.join(twice)}")
    return dict(pairs)
