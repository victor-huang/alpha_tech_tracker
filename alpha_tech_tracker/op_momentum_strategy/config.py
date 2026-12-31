import fcntl
import json
import logging
import os
import re
import tempfile
import threading
from datetime import datetime

import requests

from alpha_tech_tracker.op_momentum_strategy.op_momentum_selector import DEFAULT_TICKERS

from .models import _D

logger = logging.getLogger(__name__)

_config_write_lock = threading.Lock()

TICKERS = DEFAULT_TICKERS
EXECUTION_BROKER = "alpaca"   # "alpaca" | "etrade" | "tradestation"
MARKET_DATA_SOURCE = "alpaca"  # "alpaca" | "tradestation" | "local_ts_broadcast"
TS_BROADCAST_SOCKET_PATH = "/tmp/ts_bar_feed.sock"
ETRADE_ACCOUNT_ID = None
ETRADE_SANDBOX = False
_ETRADE_SESSION_TOKENS: dict = {}
TRADESTATION_ACCOUNT_KEY = None
TRADESTATION_ENVIRONMENT = "live"   # "live" | "sim"
_TRADESTATION_SESSION_TOKENS: dict = {}
_ALPACA_PAPER_KEYS: dict = {}
ACCOUNT_BUDGET = 25_000
MAX_ACTIVE_SYMBOLS = 2
OPENING_BARS = 3
OPENING_START_TIME = "09:30"
STOP_PCT = _D("0.15")
STRIKE_CALL_OFFSET = _D("0.90")
STRIKE_PUT_OFFSET = _D("1.10")
MAX_CAPITAL_PERCENTAGE_PER_SYMBOL_IN_WINDOW = _D("0.45")
EOD_EXIT_TIME = "15:55"
SESSION_END_TIME = "16:05"
# Alpaca extended-hours bar feed: pre-market starts 4 AM ET, after-hours ends 8 PM ET.
# The WebSocket watchdog only fires inside this window — bars are not expected outside it.
WS_BARS_START_ET = "04:00"
WS_BARS_END_ET = "20:00"
# TradeStation only emits regular-hours bars (9:30–16:00 ET).
# Use this as the watchdog start when TS is the market data source to suppress
# the 33 spurious pre-market reconnects that fire every 10 min before open.
TS_WS_BARS_START_ET = "09:30"
# Alpaca IEX feed only emits regular-hours bars (9:30–16:00 ET).
# Same pre-market reconnect problem as TS — IEX has no pre-market data.
# Use this when the engine runs with feed=IEX (the live default).
# WS_BARS_START_ET ("04:00") is kept for SIP which does have extended-hours bars.
ALPACA_IEX_WS_BARS_START_ET = "09:25"
MA_WARMUP_DAYS = 7
ROLLING_LOOKBACK_DAYS = 30
BEARISH_MA200 = False
SIGNAL_BUFFER_SECONDS = 10
BAR_AGG_GRACE_SECONDS = 90
TRAILING_MA = "ma20"
TRAILING_MA_SWITCH = "none"
TRAILING_MA_SWITCH_FACTOR = 1.0
TRAILING_MA_SWITCH_PERIOD = 8
MAX_LOSS_PCT = None
DAILY_MAX_LOSS_USD = 5000
WS_RECONNECT_TIMEOUT_SECONDS = 68
ARMED_MA20_EXIT = False
REGIME_FILTER = False
REGIME_MA = 5
RANK_WEIGHTED_SIZING = False
RANK_WEIGHTS = [0.50, 0.30, 0.20]

_clicksend_cfg: dict = {}

_CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")


def _alpaca_paper_keys(cfg: dict) -> dict:
    """The paper account's keys. A section named in ALPACA_PAPER_SECTION must have them: orders never fall back to the
    account of another engine."""
    section = os.environ.get("ALPACA_PAPER_SECTION")
    if not section:
        return cfg.get("alpaca_paper", {})
    keys = cfg.get(section) or {}
    if not (keys.get("api_key") and keys.get("secret_key")):
        raise ValueError(f"ALPACA_PAPER_SECTION={section}: config.json has no api_key and secret_key in that section")
    return keys


def _load_config(config_file: str = _CONFIG_FILE):
    """
    Load credentials and broker settings from config.json.

    Environment variables always take precedence over the config file.

    Config file format (alpha_tech_tracker/op_momentum_strategy/config.json):
        {
          "execution_broker": "alpaca",   // "alpaca" (default) | "etrade"
          "alpaca": {
            "api_key": "YOUR_KEY",
            "secret_key": "YOUR_SECRET"
          },
          "alpaca_paper": {                // optional — used by Alpaca clients without --live; an engine with a
                                           // paper account of its own names its section in ALPACA_PAPER_SECTION
            "api_key": "YOUR_PAPER_KEY",
            "secret_key": "YOUR_PAPER_SECRET"
          },
          "etrade": {
            "account_id": "712793764",
            "sandbox": false
          },
          "etrade_credentials": {
            "api_key_id": "YOUR_ETRADE_KEY",     // optional — prefer env vars
            "api_secret_key": "YOUR_ETRADE_SECRET"
          }
        }
    """
    global EXECUTION_BROKER, MARKET_DATA_SOURCE, TS_BROADCAST_SOCKET_PATH, \
        ETRADE_ACCOUNT_ID, ETRADE_SANDBOX, \
        TRADESTATION_ACCOUNT_KEY, TRADESTATION_ENVIRONMENT

    if not os.path.exists(config_file):
        return

    with open(config_file) as f:
        cfg = json.load(f)

    # Broker selection
    if cfg.get("execution_broker"):
        EXECUTION_BROKER = cfg["execution_broker"]
    if cfg.get("market_data_source"):
        MARKET_DATA_SOURCE = cfg["market_data_source"]
    if cfg.get("ts_broadcast_socket_path"):
        TS_BROADCAST_SOCKET_PATH = cfg["ts_broadcast_socket_path"]

    # Alpaca credentials → env vars
    alpaca = cfg.get("alpaca", {})
    for cfg_key, env_key in (
        ("api_key", "ALPACA_API_KEY"),
        ("secret_key", "ALPACA_SECRET_KEY"),
    ):
        if alpaca.get(cfg_key) and not os.environ.get(env_key):
            os.environ[env_key] = alpaca[cfg_key]

    _ALPACA_PAPER_KEYS.clear()
    _ALPACA_PAPER_KEYS.update(_alpaca_paper_keys(cfg))

    # ETrade account config
    etrade = cfg.get("etrade", {})
    if etrade.get("account_id"):
        ETRADE_ACCOUNT_ID = str(etrade["account_id"])
    if "sandbox" in etrade:
        ETRADE_SANDBOX = bool(etrade["sandbox"])

    # ETrade stored session tokens
    _ETRADE_SESSION_TOKENS.clear()
    _ETRADE_SESSION_TOKENS.update(cfg.get("etrade_session", {}))

    # ETrade credentials → env vars (prefer env vars set externally)
    etrade_creds = cfg.get("etrade_credentials", {})
    for cfg_key, env_key in (
        ("api_key_id", "ETRADE_API_KEY_ID"),
        ("api_secret_key", "ETRADE_API_SECRET_KEY"),
    ):
        if etrade_creds.get(cfg_key) and not os.environ.get(env_key):
            os.environ[env_key] = etrade_creds[cfg_key]

    # TradeStation account config
    ts = cfg.get("tradestation", {})
    if ts.get("account_key"):
        TRADESTATION_ACCOUNT_KEY = str(ts["account_key"])
    if ts.get("environment"):
        TRADESTATION_ENVIRONMENT = ts["environment"]

    # TradeStation stored session tokens
    _TRADESTATION_SESSION_TOKENS.clear()
    _TRADESTATION_SESSION_TOKENS.update(cfg.get("tradestation_session", {}))

    # TradeStation credentials → env vars
    ts_creds = cfg.get("tradestation_credentials", {})
    for cfg_key, env_key in (
        ("client_id", "TS_CLIENT_ID"),
        ("client_secret", "TS_CLIENT_SECRET"),
    ):
        if ts_creds.get(cfg_key) and not os.environ.get(env_key):
            os.environ[env_key] = ts_creds[cfg_key]

    _clicksend_cfg.clear()
    _clicksend_cfg.update(cfg.get("clicksend", {}))

    telegram = cfg.get("telegram", {})
    if telegram.get("bot_token"):
        _clicksend_cfg["telegram_bot_token"] = telegram["bot_token"]
    if telegram.get("chat_id"):
        _clicksend_cfg["telegram_chat_id"] = telegram["chat_id"]


def _update_config(key: str, value, config_file: str = _CONFIG_FILE):
    """Set one top-level key in config.json.

    Several processes (engines, the monitor) refresh tokens into the same file: an
    flock on a sidecar lock file serializes the read-modify-write across processes,
    and each writer uses its own temp file so a slower writer cannot leave its tail
    in another's output.
    """
    with _config_write_lock, open(config_file + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        cfg = {}
        if os.path.exists(config_file):
            with open(config_file) as f:
                cfg = json.load(f)
        cfg[key] = value
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(config_file)),
                                   prefix=".config.", suffix=".tmp")
        try:
            with os.fdopen(fd, "w") as f:
                json.dump(cfg, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, config_file)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise


def _save_etrade_session_tokens(
    oauth_token: str,
    oauth_token_secret: str,
    config_file: str = _CONFIG_FILE,
):
    """Persist ETrade OAuth tokens to config.json so the engine can reuse them."""
    _update_config(
        "etrade_session",
        {"oauth_token": oauth_token, "oauth_token_secret": oauth_token_secret},
        config_file,
    )
    logger.info("ETrade session tokens saved to %s", config_file)


def _save_tradestation_session_tokens(
    token: dict,
    config_file: str = _CONFIG_FILE,
):
    """Persist TradeStation OAuth 2.0 token dict to config.json."""
    _update_config("tradestation_session", token, config_file)
    logger.info("TradeStation session tokens saved to %s", config_file)


def build_execution_client(is_paper: bool = True, broker: str = None, sip_quote_client=None, account=None):
    """
    Construct and return an ExecutionClient based on EXECUTION_BROKER.

    "alpaca": returns AlpacaAPIClient; is_paper controls paper vs live account. A paper client uses the
              config's "alpaca_paper" keys when present (the "alpaca" keys belong to the live account).
    "etrade": returns EtradeAPIClient and calls authorize_session() to complete
              the OAuth flow (interactive — opens browser and prompts for token).

    broker: optional override; if provided takes precedence over EXECUTION_BROKER.
    account: an accounts.Account; it decides broker, keys and paper or live by itself, and is_paper has to agree.
    Call _load_config() before this function so EXECUTION_BROKER and ETrade
    account settings are populated.
    """
    if account is not None:
        from .accounts import account_client, check_flags
        check_flags(account, live_flag=not is_paper, broker_flag=broker)
        return account_client(account, sip_quote_client)
    effective_broker = broker if broker is not None else EXECUTION_BROKER
    if effective_broker == "etrade":
        from alpha_tech_tracker.trade_api.etrade.client import EtradeAPIClient
        client = EtradeAPIClient(
            selected_account_id=ETRADE_ACCOUNT_ID,
            is_sandbox_enabled=ETRADE_SANDBOX,
        )
        if _ETRADE_SESSION_TOKENS.get("oauth_token"):
            client.restore_session(
                _ETRADE_SESSION_TOKENS["oauth_token"],
                _ETRADE_SESSION_TOKENS["oauth_token_secret"],
            )
            if client.verify_session():
                logger.info("ETrade session restored from stored tokens")
                return client
            logger.warning(
                "Stored ETrade session is expired — run etrade_auth.py to renew"
            )
        client.authorize_session()
        return client

    if effective_broker == "tradestation":
        from alpha_tech_tracker.trade_api.tradestation.client import TradeStationAPIClient
        client = TradeStationAPIClient(
            selected_account_key=TRADESTATION_ACCOUNT_KEY,
            environment=TRADESTATION_ENVIRONMENT,
        )
        if _TRADESTATION_SESSION_TOKENS.get("access_token"):
            client.restore_session(_TRADESTATION_SESSION_TOKENS)
            if client.verify_session():
                logger.info("TradeStation session restored from stored tokens")
                return client
            logger.warning(
                "Stored TradeStation session expired — run tradestation_auth.py to renew"
            )
        client.authorize_session()
        return client

    from alpha_tech_tracker.trade_api.alpaca_client.client import AlpacaAPIClient
    paper_keys = _ALPACA_PAPER_KEYS if is_paper else {}
    return AlpacaAPIClient(api_key=paper_keys.get("api_key"), secret_key=paper_keys.get("secret_key"),
                           is_paper_trading=is_paper, sip_quote_client=sip_quote_client)


def _send_telegram(message: str):
    token = _clicksend_cfg.get("telegram_bot_token")
    chat_id = _clicksend_cfg.get("telegram_chat_id")
    if not token or not chat_id:
        logger.debug("Telegram skipped — bot_token or chat_id missing")
        return
    try:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        requests.post(url, json={"chat_id": chat_id, "text": message}, timeout=10)
        logger.info("Telegram sent: %s", message)
    except Exception:
        logger.warning("Telegram failed", exc_info=True)


def _send_sms(message: str):
    if not _clicksend_cfg.get("enabled"):
        return
    username = _clicksend_cfg.get("username")
    api_key = _clicksend_cfg.get("api_key")
    to_num = _clicksend_cfg.get("to_number")
    if not all([username, api_key, to_num]):
        logger.debug("SMS skipped — clicksend config incomplete")
        return
    try:
        import clicksend_client

        configuration = clicksend_client.Configuration()
        configuration.username = username
        configuration.password = api_key
        api = clicksend_client.SMSApi(clicksend_client.ApiClient(configuration))
        sms = clicksend_client.SmsMessageCollection(
            messages=[clicksend_client.SmsMessage(to=to_num, body=message)]
        )
        api.sms_send_post(sms)
        logger.info("SMS sent: %s", message)
    except Exception:
        logger.warning("SMS failed", exc_info=True)


def _fmt_option(symbol: str) -> str:
    """Format an OSI option symbol into a human-readable string.

    e.g. 'NVDA260404C00170000' → 'NVDA Apr 04 Call @ $170'
    """
    m = re.match(r"^([A-Z]+)(\d{2})(\d{2})(\d{2})([CP])(\d{8})$", symbol)
    if not m:
        return symbol
    ticker, yy, mm, dd, cp, strike_raw = m.groups()
    expiry = datetime.strptime(f"20{yy}-{mm}-{dd}", "%Y-%m-%d")
    option_type = "Call" if cp == "C" else "Put"
    strike = int(strike_raw) / 1000
    strike_str = f"${strike:.0f}" if strike == int(strike) else f"${strike:.2f}"
    return f"{ticker} {expiry.strftime('%b %d')} {option_type} (k={strike_str})"


_notifications_enabled = True


def disable_notifications():
    global _notifications_enabled
    _notifications_enabled = False


def enable_notifications():
    global _notifications_enabled
    _notifications_enabled = True


def _notify(message: str):
    if not _notifications_enabled:
        logger.debug("Notifications disabled — skipping: %s", message)
        return
    _send_sms(message)
    _send_telegram(message)
