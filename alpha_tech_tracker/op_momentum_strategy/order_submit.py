"""Sending a stock order without ever sending it twice: each order gets an ID made before it is sent, and after an error
that leaves its fate open the broker is asked for that ID before anything else goes out."""
import logging
import secrets
import time

from alpha_tech_tracker.trade_api.execution_client import ExecutionClient, InsufficientFundsError

from .config import _notify

logger = logging.getLogger(__name__)

ASK_SECONDS = 2  # between two requests while the broker's answer is missing
ENTRY_ASKS = 45  # an entry must be over before the engine stops waiting for it (150 s)
EXIT_ASKS = 15  # short: the close is retried, and other positions wait for their own
_MIN_ASKS = 2  # one request that hangs until its timeout must not use up all the asking
_ALERT_AFTER_ASKS = 5
_NOT_FOUND_LOOKS = 3  # an order can take a moment to show in the broker's list
_ENDED_STATUSES = frozenset({"canceled", "cancelled", "expired", "rejected"})


class OrderUnresolvedError(Exception):
    """The broker may or may not have the order: neither the answer nor a lookup came through. client_order_id is what
    to look for before another order for the same shares."""

    def __init__(self, message: str, client_order_id: str):
        super().__init__(message)
        self.client_order_id = client_order_id


def new_client_order_id() -> str:
    return secrets.token_hex(11)  # 22 characters, TradeStation's limit


def is_refusal(exc: Exception) -> bool:
    """The broker answered and did not take the order (a 4xx status); a timeout, a lost connection or a server error
    says nothing about the order."""
    if isinstance(exc, InsufficientFundsError):
        return True
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    try:
        status = int(status)
    except (TypeError, ValueError):
        return False
    return 400 <= status < 500 and status != 408


def _is_repeated_id(exc: Exception) -> bool:
    message = str(exc).lower().replace(" ", "").replace("_", "")
    return "clientorderid" in message or "orderconfirmid" in message or "duplicate" in message


def ask_until_answered(request, label: str, asks: int):
    """request() until it answers: at most `asks` times or as many times ASK_SECONDS, but at least _MIN_ASKS times.
    Alerts once when the broker stays silent; raises the last error at the end."""
    deadline = time.monotonic() + asks * ASK_SECONDS
    for ask in range(1, asks + 1):
        try:
            return request()
        except (NotImplementedError, AttributeError):  # a client without that request
            raise
        except Exception as exc:
            logger.warning("%s: no answer from the broker (%d of %d): %s", label, ask, asks, exc)
            if ask == _ALERT_AFTER_ASKS:
                _notify(f"{label}: the broker doesn't answer, still asking")
            if ask == asks or (ask >= _MIN_ASKS and time.monotonic() >= deadline):
                raise
        time.sleep(ASK_SECONDS)


def is_market_order(order: dict) -> bool:
    """False also when the broker's answer doesn't tell the type."""
    return str(order.get("order_type") or order.get("type") or "").upper() == "MARKET"


class OrderSender:
    """Sends one position's orders, one after the other. client_order_id: an earlier order for the same shares that was
    left unresolved; it is looked up before anything is sent. adopted: the last order returned was found at the broker,
    so it can be an earlier one of another type or size, and can have ended already."""

    def __init__(self, client: ExecutionClient, ticker: str, order_action: str, asks: int, client_order_id: str = None,
                 note_id=None):
        """note_id(client_order_id) is called before each order goes out; when it raises, the order isn't sent."""
        self._note_id = note_id
        self._client = client
        self._label = f"{order_action} {ticker}"
        self._asks = asks
        self._id = client_order_id or new_client_order_id()
        self._in_doubt = client_order_id is not None
        self.adopted = False

    def send(self, **order) -> dict:
        """The order as the broker has it. Raises the placement's error when the broker has no order, and
        OrderUnresolvedError when that can't be found out. A placement error that is no refusal carries the order's
        client_order_id: the order can still show up later."""
        self.adopted = False
        if self._in_doubt:
            found = self._look_up(None)
            if found is not None and not (found.get("status") in _ENDED_STATUSES and not found.get("filled_qty")):
                return self._carry_on(found)
            if found is not None:
                self._next_id()
        if self._note_id is not None:
            self._note_id(self._id)
        try:
            placed = self._client.place_stock_order(client_order_id=self._id, **order)
        except Exception as exc:
            refused, repeated = is_refusal(exc), _is_repeated_id(exc)
            if not refused or repeated or self._in_doubt:
                self._in_doubt = True
                logger.warning("ORDER %s id=%s: %s: %s — looking for the order at the broker", self._label, self._id,
                               type(exc).__name__, exc)
                found = self._look_up(exc, must_exist=repeated)
                if found is not None:
                    return self._carry_on(found)
            if refused:
                self._next_id()
            else:
                exc.client_order_id = self._id
            raise
        self._next_id()
        return placed

    def _next_id(self):
        self._id, self._in_doubt = new_client_order_id(), False

    def _carry_on(self, found: dict) -> dict:
        logger.warning("ORDER %s id=%s: the broker has it as order %s — carrying on with that one", self._label,
                       self._id, found.get("order_id"))
        self._next_id()
        self.adopted = True
        return found

    def _look_up(self, cause, must_exist: bool = False):
        """The order, or None when the broker says _NOT_FOUND_LOOKS times that it has none. must_exist: the broker
        refused the ID as used already, so "none" is no answer either."""
        try:
            for look in range(1, _NOT_FOUND_LOOKS + 1):
                found = ask_until_answered(lambda: self._client.find_order(self._id), f"ORDER {self._label} lookup",
                                           self._asks)
                if isinstance(found, dict):
                    return found
                if look < _NOT_FOUND_LOOKS:
                    time.sleep(1)
        except Exception as exc:
            raise self._unresolved() from (cause or exc)
        if must_exist:
            raise self._unresolved() from cause
        return None

    def _unresolved(self) -> OrderUnresolvedError:
        message = f"ORDER UNRESOLVED {self._label}: it may be at the broker, no new order sent — check the broker"
        logger.error("%s (id=%s)", message, self._id)
        _notify(message)
        return OrderUnresolvedError(message, self._id)
