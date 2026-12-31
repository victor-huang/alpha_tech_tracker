"""`--strategy high-growth-ticker-patterns`: the checks before a start, and one session of the book in the shared runner.

It trades the account its config names (accounts.json), never the one in config.json, and never beside a second engine on
the same files. The checks run before a restart stops the running engine, and again in the engine itself."""

import argparse
import fcntl
import hashlib
import json
import logging
import signal
from contextlib import contextmanager
from pathlib import Path

from ..accounts import AccountError, reach_account
from ..config import _notify
from ..high_growth_patterns.config import ConfigError, load_config
from ..strategies.exits import EXIT_MODES
from ..strategies.runner import StrategyRunner, money_in_state, open_in_state, open_setups
from ..wave_strategy.session import _now_et
from .clients import _build_sip_quote_client
from .daemon import _LOG_DIR
from .strategies import HGTP_STRATEGY, STRATEGIES, StartRefused, hgtp_prefix

logger = logging.getLogger(__name__)

MAX_SHORT = 0.1  # of the capital may be lacking, as after a few losses: only the last slot then gets no full trade
AFTER_CLOSE_MINUTES = 15  # for what the close left open
NAME = STRATEGIES[HGTP_STRATEGY].alerts


class HighGrowthRunner(StrategyRunner):
    label = NAME
    log_label = "HGTP"
    window_label = "HGTP"


def book_config(args):
    try:
        config = load_config(args.hgtp_config, capital=args.hgtp_capital, slots=args.hgtp_slots)
    except FileNotFoundError:
        raise StartRefused(f"there is no {args.hgtp_config}") from None
    except (ConfigError, OSError, ValueError) as exc:
        raise StartRefused(str(exc)) from None
    if config.exit_mode not in EXIT_MODES:
        raise StartRefused(f"exit mode {config.exit_mode} is not built yet")
    return config


def name_the_account(args):
    """Before the account is looked up: the config says which one it is."""
    account = book_config(args).account
    if args.account not in (None, account):
        raise StartRefused(f"--account says {args.account}, the config {account}")
    if not args.mock_trade_execution:
        args.account = account


def account_id(account) -> str:
    """For the state file: the name, and the account it stands for in a form that isn't its number."""
    return f"{account.name}/{hashlib.sha256(account.account_number.encode()).hexdigest()[:8]}"


def market_data(args):
    """History from Alpaca, today's bars from --market-data-source."""
    from ..strategies.history import HistoryClient
    from ..wave_setup_monitor import build_market_data_client
    try:
        return HistoryClient(build_market_data_client(args))
    except Exception as exc:  # without its text: it could have a key in it
        raise StartRefused(f"no market data client ({type(exc).__name__}): keys or session missing or expired") from None


def state_file(args) -> Path:
    return Path(_LOG_DIR) / f"{hgtp_prefix(args)}_state.json"


def pause_file(args) -> Path:
    """While it exists no entry is sent; its text is the reason."""
    return Path(_LOG_DIR) / f"{hgtp_prefix(args)}_pause"


def quote_client():
    """TradeStation, for quotes of all exchanges; Alpaca's free ones are of one small exchange. None when it can't be used."""
    return _build_sip_quote_client(argparse.Namespace(feed="iex"))


def check_start(args, client, quotes):
    """Raises StartRefused. With shares or orders still open from before, it returns the reason instead: the engine then
    starts to close them, and buys nothing. client: the account's; not for mock runs."""
    config, state = book_config(args), _state(state_file(args))
    still_open = open_in_state(state)
    if still_open and state.get("account") != account_id(args.broker_account):
        raise StartRefused(f"{state_file(args)} is of account {state.get('account')}, with {', '.join(still_open)} open")
    why = _obstacle(config, client, quotes, money_in_state(state))
    if why is not None and not still_open:
        raise StartRefused(why)
    return why


def check_open_rules(args):
    """A position's rule has to stay in the config until it is closed: without the ticker's bars the strategy can't look after
    it, and without the rule a trade of the fourth slot would count as one of the book."""
    state, config = _state(state_file(args)), book_config(args)
    if args.mock_trade_execution and state.get("session") != _now_et().date().isoformat():
        return
    lost = sorted({":".join(setup) for setup in open_setups(state)} - {r.key for r in config.active_rules})
    if lost:
        raise StartRefused(f"{', '.join(lost)} still open, but not in the config any more (a rule or the fourth slot switched "
                           f"off?): put it back until the position is closed")


def _obstacle(config, client, quotes, invested):
    """invested: what the open positions cost; the buying power is already without it."""
    if quotes is None:
        return "no quotes of all exchanges: the TradeStation session is missing or expired (tradestation_auth.py)"
    try:
        money = float(client.get_accounts()["buying_power"])
    except Exception as exc:
        return f"the buying power could not be read ({type(exc).__name__})"
    needed = config.total_capital - invested
    if money < needed * (1 - MAX_SHORT):
        return f"the account's buying power is well below the capital of ${config.total_capital:,.0f}"
    if money < needed:
        logger.warning("The buying power is a little below the capital: the last trade of a full day may be refused")
    return None


def _state(path) -> dict:
    try:
        state = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return state if isinstance(state, dict) else {}


def build_hgtp_runner(args, client=None, blocked=None):
    from ..high_growth_patterns.journal import DecisionLog
    from ..high_growth_patterns.strategy import HighGrowthTickerPatternsStrategy

    config, mock = book_config(args), args.mock_trade_execution
    bars = market_data(args)
    journal = DecisionLog(_LOG_DIR, hgtp_prefix(args), config, _now_et)
    runner = HighGrowthRunner(
        HighGrowthTickerPatternsStrategy(config, bars.official_closes, journal), bars, execution_client=client, mock=mock,
        capital=config.total_capital, slots=config.total_slots, state_file=state_file(args), exit_mode=config.exit_mode,
        parallel_orders=True, after_close_minutes=AFTER_CLOSE_MINUTES, pause_file=pause_file(args), max_shares=config.max_shares,
        blocked=blocked, account="mock" if mock else account_id(args.broker_account))
    runner.file_prefix = hgtp_prefix(args)
    return runner


@contextmanager
def _only_engine(path):
    """Two engines on one state file would send every order twice."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path.with_suffix(".lock"), "w") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise StartRefused("another high-growth engine is running") from None
        yield


def run_hgtp_engine(args):
    """One session. SIGTERM (stop, restart) ends it like Ctrl-C: open positions stay in the state file for the next start on
    the same day. Any other end before the session's is alerted."""
    def _stop(signum, frame):
        raise KeyboardInterrupt

    previous = signal.signal(signal.SIGTERM, _stop)
    try:
        with _only_engine(state_file(args)):
            client = blocked = None
            check_open_rules(args)
            if not args.mock_trade_execution:
                quotes = quote_client()
                client = reach_account(args.broker_account, sip_quote_client=quotes)
                blocked = check_start(args, client, quotes)
                if blocked is not None:
                    _notify(f"{NAME}: no entries today, it only closes what is open | {blocked}")
            build_hgtp_runner(args, client, blocked).run()
    except KeyboardInterrupt:
        logger.info("Stopped")
    except Exception as exc:
        said = f": {exc}" if isinstance(exc, (StartRefused, AccountError)) else f" ({type(exc).__name__}, see the log)"
        _notify(f"{NAME} STOPPED{said}")
        raise
    finally:
        signal.signal(signal.SIGTERM, previous)
