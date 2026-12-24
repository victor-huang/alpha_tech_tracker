"""What the broker knows about the engine's orders and positions."""

import logging
import threading
import time

from alpha_tech_tracker.op_momentum_strategy.order_submit import ask_until_answered
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import ET

logger = logging.getLogger(__name__)

ENDED = frozenset({"filled", "canceled", "cancelled", "expired", "rejected", "done_for_day", "replaced"})
ASKS = 3
CANCEL_LOOKS, CANCEL_LOOK_SECONDS = 20, 0.5


class StillUnknown(Exception):
    """The broker didn't answer, or an order would not end."""


def what_became(client, order_ids, label):
    """(shares, average price or None, the last order's broker ID) filled by the orders sent under these IDs. An order that
    still works is cancelled first, so nothing more can fill. An ID the broker doesn't have was never an order."""
    shares, paid, last = 0, 0.0, None
    try:
        for client_order_id in order_ids:
            order = _find(client, client_order_id, label)
            if order is None:
                continue
            if order.get("status") not in ENDED:
                order = _cancel(client, client_order_id, order, label)
            filled = int(float(order.get("filled_qty") or 0))
            if filled:
                shares, paid, last = shares + filled, paid + filled * float(order["filled_avg_price"]), order["order_id"]
    except StillUnknown:
        raise
    except Exception as exc:
        raise StillUnknown(f"{label}: {type(exc).__name__}: {exc}") from exc
    return shares, (paid / shares if shares else None), last


def _find(client, client_order_id, label):
    return ask_until_answered(lambda: client.find_order(client_order_id), f"{label} lookup", ASKS)


def _cancel(client, client_order_id, order, label):
    for look in range(CANCEL_LOOKS):
        if look % 5 == 0:
            try:
                client.cancel_order(order["order_id"])
            except Exception as exc:
                logger.warning("%s: could not cancel order %s: %s", label, order["order_id"], exc)
        time.sleep(CANCEL_LOOK_SECONDS)
        order = _find(client, client_order_id, label) or order
        if order.get("status") in ENDED:
            return order
    raise StillUnknown(f"{label}: order {order['order_id']} doesn't end")


def average_fill(orders, side, after, skip, shares):
    """The average price of `shares` shares among the filled orders of that side ("buy" / "sell") since `after`, oldest first,
    without the first `skip` shares, which were counted before. None when the orders don't have that many."""
    paid, need = 0.0, shares
    fills = [(_in_new_york(o["filled_at"]), o) for o in orders if o["side"] == side and o.get("filled_at") is not None]
    for _, order in sorted((f for f in fills if f[0] > after), key=lambda f: f[0]):
        filled = int(order["filled_qty"])
        skipped = min(skip, filled)
        skip -= skipped
        taken = min(filled - skipped, need)
        paid, need = paid + taken * float(order["filled_avg_price"]), need - taken
    return paid / shares if shares and not need else None


def _in_new_york(stamp):
    return ET.localize(stamp) if stamp.tzinfo is None else stamp


def within(seconds, request):
    """request(), or TimeoutError after so many seconds; the request is then left to itself."""
    answer = {}

    def ask():
        try:
            answer["value"] = request()
        except Exception as exc:
            answer["error"] = exc

    thread = threading.Thread(target=ask, daemon=True)
    thread.start()
    thread.join(seconds)
    if "error" in answer:
        raise answer["error"]
    if "value" not in answer:
        raise TimeoutError(f"no answer within {seconds} s")
    return answer["value"]
