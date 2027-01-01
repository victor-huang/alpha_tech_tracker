import logging
import re
import time
from decimal import ROUND_HALF_UP, Decimal
from typing import Callable, Optional, Tuple

from alpha_tech_tracker.trade_api.execution_client import (
    ExecutionClient,
    InsufficientFundsError,
    OrderRefusedError,
)

from .config import _notify
from .models import _D, _stock_bid_ask
from .option_price_monitor import _quantize_option_price, ticker_is_penny_pilot
from .order_submit import (
    ENTRY_ASKS, EXIT_ASKS, OrderSender, OrderUnresolvedError, ask_until_answered, is_market_order,
)

logger = logging.getLogger(__name__)


def _parse_tick_from_reject_reason(message: str) -> Optional[Decimal]:
    """Extract the required tick from a broker order-rejection message.

    Confirmed TradeStation format (from production RejectReason, 2026-04-17):
      "Price = 41.65000000 not rounded to a valid price increment [ 0.1 ]"

    Returns a Decimal tick if found, else None.
    """
    m = re.search(r"price increment\s*\[\s*([\d.]+)\s*\]", message, re.IGNORECASE)
    if m:
        try:
            return Decimal(m.group(1))
        except Exception:
            pass
    return None


# Order actions that open new exposure (as opposed to SELL_CLOSE/BUY_COVER,
# which reduce it) — these are the only actions where a margin/buying-power
# shortfall can be resolved by simply requesting fewer shares.
_ENTRY_ORDER_ACTIONS = frozenset({"SELL_SHORT", "BUY_OPEN"})
# statuses of an order that can still fill or still holds its shares; a cancel request returns before the order leaves
# them, so the next order waits. "open" is TradeStation's, "unknown" an order missing from its list
_UNROUTED_STATUSES = frozenset({"new", "accepted", "pending_new", "partially_filled", "pending_cancel",
                                "pending_replace", "accepted_for_bidding", "held", "unknown"})
_WORKING_STATUSES = _UNROUTED_STATUSES | {"open"}
_ENDED_UNFILLED_STATUSES = frozenset({"canceled", "cancelled", "expired", "rejected"})
_CANCEL_SETTLE_POLLS = 60
_CANCEL_SETTLE_SECONDS = 0.5
_CANCEL_SETTLE_MIN_READS = 2  # status requests that hang don't stretch the wait beyond this many
_CANCEL_RETRY_POLLS = 4  # a cancel request that failed is sent again after this many
# Alpaca (paper at least) can hold an order 2-20 s before routing it at the open and around the close; a step's fill
# wait starts once it is routed
_ROUTE_WAIT_POLLS = 60
_ROUTE_WAIT_SECONDS = 0.5
# 2 s checks of an entry's market order before it is cancelled (an exit's stays working)
_ENTRY_MARKET_FILL_POLLS = 15
_EXIT_MARKET_FILL_POLLS = 3
_WAIT_POLL_SECONDS = 2  # between two looks at an order whose wait is long or can be given up


def _shrink_shares_for_insufficient_buying_power(
    message: str, current_shares: int
) -> Optional[int]:
    """Parse Alpaca's insufficient-buying-power error and compute a reduced share
    count that should fit within the reported buying power.

    Confirmed Alpaca format (production rejections, 2026-07-31 SELL_SHORT and
    2026-08-04 BUY_OPEN):
      {"buying_power":"7727.51","code":40310000,"cost_basis":"12161.98",
       "message":"insufficient buying power"}

    For SELL_SHORT, Reg-T short-sale margin requires ~150% of a short's
    market value, so cost_basis already reflects that multiplier. For
    BUY_OPEN, cost_basis is just the notional cost — the account's real-time
    buying power (per Alpaca's Intraday Margin Framework, which replaced the
    PDT-based day-trading buying power calc in June 2026) can still fall
    short of the account-snapshot `buying_power` field on either side of the
    book. Either way, buying_power/cost_basis is the fraction of the
    attempted order that actually fits. A 5% safety margin is applied so the
    retry doesn't bump the same limit again from price movement or rounding
    between attempts.

    Returns a reduced share count (>=1 and < current_shares), or None if the
    message can't be parsed or no safe reduction is possible.
    """
    bp_match = re.search(r'"buying_power"\s*:\s*"?([\d.]+)"?', message)
    cost_match = re.search(r'"cost_basis"\s*:\s*"?([\d.]+)"?', message)
    if not bp_match or not cost_match:
        return None
    try:
        buying_power = float(bp_match.group(1))
        cost_basis = float(cost_match.group(1))
    except ValueError:
        return None
    if buying_power <= 0 or cost_basis <= 0:
        return None
    safe_ratio = (buying_power / cost_basis) * 0.95
    new_shares = int(current_shares * safe_ratio)
    if new_shares < 1 or new_shares >= current_shares:
        return None
    return new_shares


def _place_with_fill_escalation(
    client: ExecutionClient,
    ticker: str,
    option_symbol: str,
    option_type: str,
    contracts: int,
    order_action: str,
    entry_fill_price: Optional[float] = None,
    get_fair_price_fn=None,
    feed=None,
    penny_pilot: bool = True,
    fills_by_order: Optional[dict] = None,
) -> Tuple[dict, int]:
    """
    Place a limit order and escalate if unfilled.

    Escalation ladder:
      Step 0   (20s, quick-exit only): limit at entry_fill_price — protects against
        selling at a loss when the position was just opened.
      Steps 1-N (adaptive wait, escalating loop): refreshes option quote and calls
        get_fair_price_fn at the start of each iteration. Wait scales 3–10s:
        more patience at conservative prices (near mid), less near the limit (ask/floor).
        BUY: starts at min(fair_price, mid); increments by 0.25×half_spread while
          below mid, then 0.10×half_spread once above mid; caps at ask. Loop exits
          when ask is reached unfilled.
        SELL: starts at max(fair_price, mid); decrements by 0.25×half_spread while
          above mid, then 0.10×half_spread once below mid; floors at
          max(bid, fair_price). Loop exits when floor is reached unfilled.
        Falls through to step 3 if the option quote fetch fails.
      Step 3   (30s buy / 60s sell, final fallback): limit at ask [buy] or
        max(bid, fair_price) [sell]. If unfilled after the timeout, cancels and
        logs FILL_ESC MISS — no market order fallback. Manual intervention
        required for both buys and sells.

    get_fair_price_fn: optional zero-argument callable that returns a Decimal
      fair price for the option. Called fresh at each loop iteration; internally
      fetches a fresh stock quote and calls OptionPriceMonitor.get_fair_price().
    fills_by_order: receives what each order filled (order ID -> contracts), the last one or earlier ones.
    """
    is_buy = order_action == "BUY_OPEN"

    def _fetch_mid_bid_ask():
        q = client.get_option_quote_by_occ(option_symbol)
        bid = _D(str(q["bid"]))
        ask = _D(str(q["ask"]))
        mid = _D(str(q["mid"]))
        _last_known_quote[0] = bid
        _last_known_quote[1] = ask
        return bid, ask, mid

    def _place_limit(price) -> dict:
        rounded = _quantize_option_price(price, penny_pilot=penny_pilot)
        try:
            return _send_limit(rounded)
        except Exception as exc:
            tick = _parse_tick_from_reject_reason(str(exc))
            if tick is None:
                raise
            logger.warning(
                "FILL_ESC %s %s: price %s refused (tick %s), sending it again at the tick",
                order_action, option_symbol, rounded, tick,
            )
            return _send_limit((_D(str(price)) / tick).to_integral_value(rounding=ROUND_HALF_UP) * tick)

    def _send_limit(price) -> dict:
        return client.place_option_order(
            symbol=ticker,
            option_key=None,
            price=float(price),
            price_type="LIMIT",
            option_type=option_type,
            order_action=order_action,
            quantity=_contracts_remaining[0],
            _option_symbol_override=option_symbol,
        )

    def _check_fill(order_id: str) -> Tuple[Optional[bool], Optional[str], int]:
        """Return (is_filled, reject_reason, filled_qty).

        is_filled=None means status is unknown.
        filled_qty is the number of contracts confirmed filled so far (0 if unknown or unfilled).
        """
        try:
            status = client.order_status(order_id)
        except Exception:
            logger.warning(
                "order_status call failed for %s — fill status unknown, not cancelling",
                order_id,
            )
            return None, None, 0
        try:
            filled_qty = int(status.get("filled_qty") or 0)
        except (TypeError, ValueError):
            filled_qty = 0
        if status.get("status") == "filled":
            return True, None, filled_qty
        return False, status.get("reject_reason"), filled_qty

    def _cancel_safely(order_id: str):
        try:
            client.cancel_order(order_id)
        except Exception:
            logger.warning(
                "Could not cancel order %s (may already be filled)", order_id
            )

    def _get_fair_price():
        if get_fair_price_fn is None:
            return None
        try:
            return get_fair_price_fn()
        except Exception:
            logger.warning("get_fair_price_fn failed for %s", option_symbol)
            return None

    def _adaptive_wait(price: Decimal, bid: Decimal, ask: Decimal, spread: Decimal) -> int:
        """
        Return a wait time (seconds) that scales with how far price is from the limit.

        BUY:  distance = ask - price  (large when price is near mid, small near ask)
        SELL: distance = price - bid  (large when price is near mid, small near floor)

        Range: 3s (at the limit/floor) → 10s (at mid, best-value price).
        """
        if spread <= _D("0"):
            return 5
        if is_buy:
            ratio = (ask - price) / spread
        else:
            ratio = (price - bid) / spread
        ratio = float(max(_D("0"), min(_D("1"), ratio)))
        return max(3, round(3 + 7 * ratio))

    _last_known_quote = [None, None]   # [bid, ask] — updated after each successful fetch
    _anchor_half_spread = [None]       # set on first successful quote; used as minimum increment size
    _last_placed_price = [None]        # last quantized limit price placed in the loop
    _our_price_streak = [0]            # consecutive iterations where the quote side we drive
                                       # (bid for BUY, ask for SELL) ≈ last placed price;
                                       # streak >= 2 → use anchor half_spread, not compressed current
    _contracts_remaining = [contracts] # decremented on each confirmed partial fill
    _confirmed_filled = [0]            # running total of contracts confirmed filled; returned to caller
    _partly_filled = [{}]              # the last order with a partial fill; returned when a later one can't be placed

    def _count_fill(filled_order: dict, qty: int):
        _confirmed_filled[0] += qty
        order_id = filled_order.get("order_id")
        if fills_by_order is not None and order_id:
            fills_by_order[order_id] = fills_by_order.get(order_id, 0) + qty

    # --- Step 0: quick-exit entry-price protection ---
    if entry_fill_price is not None:
        step0_price = _D(str(entry_fill_price))
        logger.info(
            "FILL_ESC step0 %s %s: quick-exit, trying entry_fill_price=%s",
            order_action, option_symbol,
            step0_price.quantize(_D("0.01"), rounding=ROUND_HALF_UP),
        )
        try:
            order = _place_limit(step0_price)
        except Exception:
            logger.warning(
                "FILL_ESC step0 %s %s: placement failed, escalating",
                order_action, option_symbol, exc_info=True,
            )
        else:
            order_id = order.get("order_id")
            logger.info("FILL_ESC step0 order placed: id=%s", order_id)
            time.sleep(20)
            fill_status, _, filled_qty = _check_fill(order_id)
            if fill_status:
                logger.info("FILL_ESC step0 filled at entry price: %s", order_id)
                _count_fill(order, _contracts_remaining[0])
                return order, _confirmed_filled[0]
            if fill_status is None:
                logger.warning(
                    "FILL_ESC step0 %s %s: fill status unknown — not cancelling, returning order",
                    order_action, option_symbol,
                )
                _count_fill(order, _contracts_remaining[0])
                return order, _confirmed_filled[0]
            _cancel_safely(order_id)
            if filled_qty > 0:
                partial = min(filled_qty, _contracts_remaining[0])
                _count_fill(order, partial)
                _partly_filled[0] = order
                _contracts_remaining[0] -= partial
                logger.info(
                    "FILL_ESC step0 %s %s: partial fill %d contracts, %d remaining, escalating",
                    order_action, option_symbol, partial, _contracts_remaining[0],
                )
                if _contracts_remaining[0] == 0:
                    return order, _confirmed_filled[0]
            else:
                logger.info("FILL_ESC step0 unfilled, escalating: %s", option_symbol)

    # --- Steps 1-N: escalating limit loop ---
    # Each iteration refreshes the option quote and calls get_fair_price_fn
    # (which internally fetches a fresh stock price).
    # BUY:  start=min(fair,mid), escalate toward ask.
    # SELL: start=max(fair,mid), descend toward max(bid,fair) floor.
    current_price = None
    step_num = 0

    while True:
        step_num += 1

        try:
            bid, ask, mid = _fetch_mid_bid_ask()
            current_half_spread = (ask - bid) / _D("2")
            if current_half_spread <= _D("0"):
                logger.warning(
                    "FILL_ESC loop step%d %s %s: crossed quote bid=%s ask=%s,"
                    " waiting up to 15s for normalization",
                    step_num, order_action, option_symbol, bid, ask,
                )
                normalized = False
                for _retry in range(3):
                    time.sleep(5)
                    try:
                        bid, ask, mid = _fetch_mid_bid_ask()
                        current_half_spread = (ask - bid) / _D("2")
                        if current_half_spread > _D("0"):
                            normalized = True
                            break
                    except Exception:
                        pass
                if not normalized:
                    logger.warning(
                        "FILL_ESC loop step%d %s %s: quote still crossed after 15s,"
                        " falling to step3",
                        step_num, order_action, option_symbol,
                    )
                    break
            if _anchor_half_spread[0] is None:
                _anchor_half_spread[0] = current_half_spread
            if _last_placed_price[0] is not None:
                driven_side = bid if is_buy else ask
                if abs(driven_side - _last_placed_price[0]) <= _D("0.05"):
                    _our_price_streak[0] += 1
                else:
                    _our_price_streak[0] = 0
            half_spread = _anchor_half_spread[0] if _our_price_streak[0] >= 2 \
                else max(_anchor_half_spread[0], current_half_spread)
        except Exception:
            logger.warning(
                "FILL_ESC loop step%d %s %s: quote fetch failed, falling to step3",
                step_num, order_action, option_symbol, exc_info=True,
            )
            break

        fair = _get_fair_price()
        if fair is not None and fair <= _D("0"):
            fair = None

        if current_price is None:
            current_price = min(fair, mid) if (is_buy and fair is not None) \
                else (max(fair, mid) if (not is_buy and fair is not None) else mid)
        else:
            if is_buy:
                # Re-anchor upward if fair/mid has risen above current_price (rising market).
                # Mirrors the SELL floor: max(bid, fair) used every iteration on the sell side.
                anchor = min(fair, mid) if fair is not None else mid
                current_price = max(current_price, anchor)
                increment = _D("0.25") * half_spread if current_price < mid \
                    else _D("0.10") * half_spread
                current_price = min(current_price + increment, ask)
            else:
                sell_floor = max(bid, fair) if fair is not None else bid
                # Re-anchor downward if fair/mid has fallen below current_price (falling market).
                # Mirrors the BUY re-anchor: max(current_price, min(fair, mid)) for rising market.
                anchor = max(fair, mid) if fair is not None else mid
                current_price = min(current_price, anchor)
                decrement = _D("0.25") * half_spread if current_price > mid \
                    else _D("0.10") * half_spread
                current_price = max(current_price - decrement, sell_floor)

        logger.info(
            "FILL_ESC loop step%d %s %s: bid=%s ask=%s mid=%s fair=%s → limit at %s",
            step_num, order_action, option_symbol,
            bid.quantize(_D("0.01"), rounding=ROUND_HALF_UP),
            ask.quantize(_D("0.01"), rounding=ROUND_HALF_UP),
            mid.quantize(_D("0.01"), rounding=ROUND_HALF_UP),
            fair.quantize(_D("0.01"), rounding=ROUND_HALF_UP) if fair is not None else "n/a",
            current_price.quantize(_D("0.01"), rounding=ROUND_HALF_UP),
        )

        try:
            _last_placed_price[0] = _quantize_option_price(current_price, penny_pilot=penny_pilot)
            order = _place_limit(current_price)
        except Exception as exc:
            if isinstance(exc, InsufficientFundsError):
                logger.warning(
                    "FILL_ESC loop step%d %s %s: insufficient options buying power"
                    " — aborting escalation",
                    step_num, order_action, option_symbol,
                )
                return _partly_filled[0], _confirmed_filled[0]
            logger.warning(
                "FILL_ESC loop step%d %s %s: placement failed, escalating",
                step_num, order_action, option_symbol, exc_info=True,
            )
        else:
            order_id = order.get("order_id")
            wait = _adaptive_wait(current_price, bid, ask, half_spread)
            logger.info(
                "FILL_ESC loop step%d order placed: id=%s (wait=%ds)", step_num, order_id, wait
            )
            time.sleep(wait)
            fill_status, reject_reason, filled_qty = _check_fill(order_id)
            if fill_status:
                logger.info("FILL_ESC loop step%d filled: %s", step_num, order_id)
                _count_fill(order, _contracts_remaining[0])
                return order, _confirmed_filled[0]
            if fill_status is None:
                logger.warning(
                    "FILL_ESC loop step%d %s %s: fill status unknown — not cancelling, returning order",
                    step_num, order_action, option_symbol,
                )
                _count_fill(order, _contracts_remaining[0])
                return order, _confirmed_filled[0]
            if filled_qty > 0:
                partial = min(filled_qty, _contracts_remaining[0])
                _count_fill(order, partial)
                _partly_filled[0] = order
                _contracts_remaining[0] -= partial
                logger.info(
                    "FILL_ESC loop step%d %s %s: partial fill %d contracts, %d remaining",
                    step_num, order_action, option_symbol, partial, _contracts_remaining[0],
                )
                _cancel_safely(order_id)
                if _contracts_remaining[0] == 0:
                    return order, _confirmed_filled[0]
                current_price = None
                continue
            tick = _parse_tick_from_reject_reason(reject_reason) \
                if isinstance(reject_reason, str) else None
            if tick is not None:
                adjusted = (current_price / tick).to_integral_value(rounding=ROUND_HALF_UP) * tick
                logger.warning(
                    "FILL_ESC loop step%d %s %s: tick rejection (required=%s),"
                    " adjusting %s → %s, retrying",
                    step_num, order_action, option_symbol, tick,
                    current_price.quantize(_D("0.01"), rounding=ROUND_HALF_UP),
                    adjusted.quantize(_D("0.01"), rounding=ROUND_HALF_UP),
                )
                current_price = adjusted
                try:
                    _last_placed_price[0] = _quantize_option_price(current_price, penny_pilot=penny_pilot)
                    order = _place_limit(current_price)
                except Exception as exc:
                    if isinstance(exc, InsufficientFundsError):
                        logger.warning(
                            "FILL_ESC loop step%d %s %s: insufficient options buying power"
                            " — aborting escalation",
                            step_num, order_action, option_symbol,
                        )
                        return _partly_filled[0], _confirmed_filled[0]
                    logger.warning(
                        "FILL_ESC loop step%d %s %s: tick-retry placement failed",
                        step_num, order_action, option_symbol, exc_info=True,
                    )
                else:
                    order_id = order.get("order_id")
                    wait = _adaptive_wait(current_price, bid, ask, half_spread)
                    logger.info(
                        "FILL_ESC loop step%d tick-retry order placed: id=%s (wait=%ds)",
                        step_num, order_id, wait,
                    )
                    time.sleep(wait)
                    fill_status, _, filled_qty = _check_fill(order_id)
                    if fill_status:
                        logger.info(
                            "FILL_ESC loop step%d tick-retry filled: %s", step_num, order_id
                        )
                        _count_fill(order, _contracts_remaining[0])
                        return order, _confirmed_filled[0]
                    if fill_status is None:
                        logger.warning(
                            "FILL_ESC loop step%d %s %s: tick-retry fill status unknown"
                            " — not cancelling, returning order",
                            step_num, order_action, option_symbol,
                        )
                        _count_fill(order, _contracts_remaining[0])
                        return order, _confirmed_filled[0]
                    if filled_qty > 0:
                        partial = min(filled_qty, _contracts_remaining[0])
                        _count_fill(order, partial)
                        _partly_filled[0] = order
                        _contracts_remaining[0] -= partial
                        logger.info(
                            "FILL_ESC loop step%d tick-retry %s %s: partial fill %d contracts,"
                            " %d remaining",
                            step_num, order_action, option_symbol,
                            partial, _contracts_remaining[0],
                        )
                        _cancel_safely(order_id)
                        if _contracts_remaining[0] == 0:
                            return order, _confirmed_filled[0]
                        current_price = None
                        continue
                    _cancel_safely(order_id)
            else:
                _cancel_safely(order_id)

        if is_buy and current_price >= ask:
            logger.warning(
                "FILL_ESC loop %s %s: reached ask price after step%d, escalating to step3",
                order_action, option_symbol, step_num,
            )
            break
        if not is_buy:
            sell_floor = max(bid, fair) if fair is not None else bid
            if current_price <= sell_floor:
                logger.warning(
                    "FILL_ESC loop %s %s: reached floor after step%d, escalating to step3",
                    order_action, option_symbol, step_num,
                )
                break

    # --- Step 3 (final): limit at ask (buy) or max(bid, fair_price) (sell) ---
    try:
        bid, ask, _ = _fetch_mid_bid_ask()
        step3_price = ask if is_buy else bid
    except Exception:
        logger.warning(
            "Could not fetch quote for %s at step3, using last known ask/bid",
            option_symbol, exc_info=True,
        )
        last_bid, last_ask = _last_known_quote
        step3_price = last_ask if is_buy else last_bid

    if not is_buy and step3_price is not None:
        fair = _get_fair_price()
        if fair is not None and fair > _D("0") and fair > step3_price:
            logger.warning(
                "FILL_ESC step3 %s %s: bid=%s is below fair_price=%s — flooring at fair_price",
                order_action, option_symbol,
                step3_price.quantize(_D("0.01"), rounding=ROUND_HALF_UP),
                fair.quantize(_D("0.01"), rounding=ROUND_HALF_UP),
            )
            step3_price = fair

    if step3_price is None:
        logger.warning(
            "FILL_ESC step3 %s %s: no quote price available, placing market order",
            order_action, option_symbol,
        )
        try:
            order = client.place_option_order(
                symbol=ticker,
                option_key=None,
                price=None,
                price_type="MARKET",
                option_type=option_type,
                order_action=order_action,
                quantity=_contracts_remaining[0],
                _option_symbol_override=option_symbol,
            )
        except Exception:
            logger.warning(
                "FILL_ESC %s %s: market order failed — manual intervention required",
                order_action, option_symbol, exc_info=True,
            )
            return _partly_filled[0], _confirmed_filled[0]
        order_id = order.get("order_id")
        logger.info("FILL_ESC market fallback order placed: id=%s", order_id)
        _count_fill(order, _contracts_remaining[0])
        return order, _confirmed_filled[0]

    logger.info(
        "FILL_ESC step3 %s %s: final limit at %s",
        order_action, option_symbol,
        step3_price.quantize(_D("0.01"), rounding=ROUND_HALF_UP),
    )
    try:
        order = _place_limit(step3_price)
    except Exception as exc:
        if isinstance(exc, InsufficientFundsError):
            logger.warning(
                "FILL_ESC step3 %s %s: insufficient options buying power — aborting",
                order_action, option_symbol,
            )
            return _partly_filled[0], _confirmed_filled[0]
        logger.warning(
            "FILL_ESC step3 %s %s: limit placement failed",
            order_action, option_symbol, exc_info=True,
        )
        logger.warning(
            "FILL_ESC MISS %s %s: all steps exhausted — manual intervention required",
            order_action, option_symbol,
        )
        return _partly_filled[0], _confirmed_filled[0]
    order_id = order.get("order_id")
    logger.info("FILL_ESC step3 order placed: id=%s", order_id)
    time.sleep(60 if not is_buy else 30)
    fill_status, reject_reason, filled_qty = _check_fill(order_id)
    if fill_status:
        logger.info("FILL_ESC step3 filled: %s", order_id)
        _count_fill(order, _contracts_remaining[0])
        return order, _confirmed_filled[0]
    if fill_status is None:
        logger.warning(
            "FILL_ESC step3 %s %s: fill status unknown — not cancelling, returning order",
            order_action, option_symbol,
        )
        _count_fill(order, _contracts_remaining[0])
        return order, _confirmed_filled[0]
    if filled_qty > 0:
        partial = min(filled_qty, _contracts_remaining[0])
        _count_fill(order, partial)
        _partly_filled[0] = order
        _contracts_remaining[0] -= partial
        logger.warning(
            "FILL_ESC step3 %s %s: partial fill %d contracts, %d still open"
            " — manual close required",
            order_action, option_symbol, partial, _contracts_remaining[0],
        )
        _cancel_safely(order_id)
        if _contracts_remaining[0] == 0:
            return order, _confirmed_filled[0]
        logger.warning(
            "FILL_ESC MISS %s %s: %d contracts still open after partial fill"
            " — manual intervention required",
            order_action, option_symbol, _contracts_remaining[0],
        )
        return order, _confirmed_filled[0]
    _cancel_safely(order_id)
    tick = _parse_tick_from_reject_reason(reject_reason) \
        if isinstance(reject_reason, str) else None
    if tick is not None:
        adjusted = (step3_price / tick).to_integral_value(rounding=ROUND_HALF_UP) * tick
        logger.warning(
            "FILL_ESC step3 %s %s: tick rejection (required=%s),"
            " adjusting %s → %s, retrying",
            order_action, option_symbol, tick,
            step3_price.quantize(_D("0.01"), rounding=ROUND_HALF_UP),
            adjusted.quantize(_D("0.01"), rounding=ROUND_HALF_UP),
        )
        try:
            order = _place_limit(adjusted)
        except Exception:
            logger.warning(
                "FILL_ESC step3 %s %s: tick-retry placement failed",
                order_action, option_symbol, exc_info=True,
            )
        else:
            order_id = order.get("order_id")
            logger.info("FILL_ESC step3 tick-retry order placed: id=%s", order_id)
            time.sleep(60 if not is_buy else 30)
            fill_status, _, filled_qty = _check_fill(order_id)
            if fill_status:
                logger.info("FILL_ESC step3 tick-retry filled: %s", order_id)
                _count_fill(order, _contracts_remaining[0])
                return order, _confirmed_filled[0]
            if fill_status is None:
                logger.warning(
                    "FILL_ESC step3 %s %s: tick-retry fill status unknown"
                    " — not cancelling, returning order",
                    order_action, option_symbol,
                )
                _count_fill(order, _contracts_remaining[0])
                return order, _confirmed_filled[0]
            if filled_qty > 0:
                partial = min(filled_qty, _contracts_remaining[0])
                _count_fill(order, partial)
                _partly_filled[0] = order
                _contracts_remaining[0] -= partial
                logger.warning(
                    "FILL_ESC step3 tick-retry %s %s: partial fill %d contracts,"
                    " %d still open — manual close required",
                    order_action, option_symbol, partial, _contracts_remaining[0],
                )
                _cancel_safely(order_id)
                if _contracts_remaining[0] == 0:
                    return order, _confirmed_filled[0]
            else:
                _cancel_safely(order_id)
    logger.warning(
        "FILL_ESC MISS %s %s: all steps exhausted, order %s cancelled — manual intervention required",
        order_action, option_symbol, order_id,
    )
    return _partly_filled[0] or order, _confirmed_filled[0]


def place_option_order_in_tranches(
    client: ExecutionClient,
    ticker: str,
    option_symbol: str,
    option_type: str,
    contracts: int,
    order_action: str,
    tranche_size: int = 2,
    entry_fill_price: Optional[float] = None,
    get_fair_price_fn=None,
    feed=None,
    fills_by_order: Optional[dict] = None,
) -> Tuple[dict, int]:
    """
    Fill `contracts` option contracts by sending sequential tranches of at most
    `tranche_size` through the standard limit-escalation policy.

    Each tranche starts fresh from the current market mid so later tranches adapt
    to price movements between fills.  Stops on the first MISS; contracts filled
    in prior tranches remain open at the broker.

    entry_fill_price (quick-exit protection) is forwarded to the first tranche only.
    fills_by_order: receives what each order filled (order ID -> contracts).

    Returns:
        (last_order, filled_so_far)
        last_order    — order dict from the last tranche that filled contracts; when none did, from the
                        attempted one ({} when no order could be placed)
        filled_so_far — total contracts confirmed filled across all tranches
    """
    penny_pilot = ticker_is_penny_pilot(ticker)
    if contracts <= tranche_size:
        order, confirmed_filled = _place_with_fill_escalation(
            client=client,
            ticker=ticker,
            option_symbol=option_symbol,
            option_type=option_type,
            contracts=contracts,
            order_action=order_action,
            entry_fill_price=entry_fill_price,
            get_fair_price_fn=get_fair_price_fn,
            feed=feed,
            penny_pilot=penny_pilot,
            fills_by_order=fills_by_order,
        )
        return order, confirmed_filled

    total_tranches = -(-contracts // tranche_size)   # ceiling division
    remaining = contracts
    filled_so_far = 0
    last_order: dict = {}
    tranche_num = 0
    total_cost = _D("0")
    total_weighted_filled = 0

    while remaining > 0:
        tranche_num += 1
        batch = min(remaining, tranche_size)
        logger.info(
            "TRANCHE %d/%d %s %s: placing %d contracts (%d of %d remaining)",
            tranche_num, total_tranches, order_action, option_symbol,
            batch, remaining, contracts,
        )
        order, confirmed_filled = _place_with_fill_escalation(
            client=client,
            ticker=ticker,
            option_symbol=option_symbol,
            option_type=option_type,
            contracts=batch,
            order_action=order_action,
            entry_fill_price=entry_fill_price if tranche_num == 1 else None,
            get_fair_price_fn=get_fair_price_fn,
            feed=feed,
            penny_pilot=penny_pilot,
            fills_by_order=fills_by_order,
        )
        if confirmed_filled > 0 or not filled_so_far:
            last_order = order  # a later tranche that fills nothing must not hide the order that did
        if confirmed_filled == 0:
            logger.warning(
                "TRANCHE %d/%d %s %s: MISS — stopping, %d/%d contracts filled",
                tranche_num, total_tranches, order_action, option_symbol,
                filled_so_far, contracts,
            )
            break
        filled_so_far += confirmed_filled
        remaining -= confirmed_filled

        tranche_order_id = order.get("order_id")
        if tranche_order_id:
            try:
                status = client.order_status(tranche_order_id)
                price_raw = status.get("filled_avg_price")
                if price_raw is not None:
                    total_cost += _D(str(price_raw)) * confirmed_filled
                    total_weighted_filled += confirmed_filled
            except Exception:
                logger.warning(
                    "TRANCHE %d/%d: could not poll fill price for order %s",
                    tranche_num, total_tranches, tranche_order_id,
                )

    if last_order and total_weighted_filled > 0:
        last_order["avg_fill_price"] = total_cost / total_weighted_filled

    return last_order, filled_so_far


def place_stock_market_order(
    client: ExecutionClient, ticker: str, shares: int, order_action: str, client_order_id: Optional[str] = None,
    note_id: Optional[Callable[[str], None]] = None,
) -> dict:
    """The end-of-day close: place_stock_order's market order without the limit orders before it, sent once more when
    the broker ends it short of the shares. An earlier limit order found under client_order_id is cancelled first."""
    return place_stock_order(client, ticker, shares, order_action, client_order_id=client_order_id, note_id=note_id,
                             market_only=True)


def place_stock_order(
    client: ExecutionClient,
    ticker: str,
    shares: int,
    order_action: str,
    mock: bool = False,
    signal_price: Optional[float] = None,
    feed=None,
    limit_attempts: Optional[int] = None,
    market_fallback: bool = True,
    client_order_id: Optional[str] = None,
    note_id: Optional[Callable[[str], None]] = None,
    market_only: bool = False,
    mid_seconds: float = 2,
    touch_seconds: float = 10,
    mid_spread_limit: Optional[float] = None,
    extended_hours: bool = False,
    give_up: Optional[Callable[[], bool]] = None,
) -> dict:
    """
    Place a stock buy or sell order with 3-step fill escalation:
      Step 1: limit at mid — 1 attempt for exits, up to 3 for entries.
              Buy orders with spread > $0.50 skip step1 (mid-limit won't fill on IEX).
              Poll interval: 2s per attempt.
      Step 2: cancel unfilled -> re-fetch quote -> limit at ask (buy) or bid (sell).
              Up to 3 attempts, 10s each.
      Step 3: cancel unfilled -> market order.
    Each step's wait starts once the broker has routed the order (Alpaca holds some for seconds at the open), and a
    cancelled order is waited on until the broker has finished it.
    order_action: "BUY_OPEN", "SELL_CLOSE", "SELL_SHORT", or "BUY_COVER"
      BUY_OPEN   — buy to open a long position
      SELL_CLOSE — sell to close a long position
      SELL_SHORT — sell short to open a short position
      BUY_COVER  — buy to cover a short position
    signal_price: the stock price at signal time (from streaming bars); used as fallback
      mid when the broker quote has a spread > 3% (stale IEX snapshot).
    limit_attempts: limit orders in all (one at mid, the rest at ask / bid) instead of the default steps 1-2.
    market_fallback: False ends after the limit orders without step 3 (and without a market order when a quote
      fails); total_filled_qty says what filled.
    client_order_id: of an earlier order for these shares that was left unresolved; it is looked up first, and carried
      on with when the broker has it.
    note_id: told each order's client_order_id before the order goes out, so that it can be saved first; when it raises,
      that order isn't sent.
    market_only: step 3 alone, see place_stock_market_order.
    mid_seconds, touch_seconds: how long each limit order at mid, and at ask / bid, is given to fill.
    mid_spread_limit: a buy skips step 1 when the spread is more than this part of the mid (0.01 = 1%), instead of $0.50.
    extended_hours: limit orders that also fill outside the regular session; only with market_fallback=False. A wide spread
      is normal then: the orders follow the bid (ask) all the same, up to 5% away from signal_price.
    give_up: asked before every order and while a limit order waits; True cancels it, waits until it has ended and
      returns what has filled, without another order. It doesn't stop a market order that is out.
    A lost answer never leads to a second order: the broker is asked for the order first (order_submit). Raises
    OrderUnresolvedError when that fails too. An order whose status can't be read is cancelled, and the next one waits
    until the broker says it has ended.
    Returns: {order_id, status, filled_qty, filled_avg_price} plus total_filled_qty, avg_fill_price (the
      share-weighted price over all its orders when each fill's price is known) and still_working (an order may
      still fill: a cancel that did not settle, or an exit's market order not yet filled). For following an order still
      working: earlier_filled_qty and earlier_fill_price are the fills of the orders before the last one, and
      unresolved_client_order_id is set when the last one is known by that ID only. order_ids: all its orders.
    """
    if extended_hours and (market_fallback or market_only):
        raise ValueError("market orders don't work outside the regular session: extended_hours needs market_fallback=False")
    is_buy = order_action in ("BUY_OPEN", "BUY_COVER")
    is_exit = order_action in ("BUY_COVER", "SELL_CLOSE")

    side = "BUY" if is_buy else "SELL"
    asks = EXIT_ASKS if is_exit else ENTRY_ASKS
    sender = OrderSender(client, ticker, order_action, asks, client_order_id, note_id)

    _STALE_SPREAD_THRESHOLD = _D("0.03")

    def _fetch_mid_bid_ask():
        kwargs = {"feed": feed} if feed is not None else {}
        raw_quote = client.get_stock_quote(ticker, **kwargs)
        bid_f, ask_f = _stock_bid_ask(raw_quote)
        bid = _D(str(bid_f))
        ask = _D(str(ask_f))
        if ask == _D("0"):
            raise ValueError(f"ask=0 for {ticker} — stale quote, cannot compute mid price")
        if not is_buy and bid == _D("0"):
            raise ValueError(f"bid=0 for {ticker} — cannot compute limit price for sell")
        mid = (bid + ask) / _D("2")
        spread_pct = (ask - bid) / mid
        if spread_pct > _STALE_SPREAD_THRESHOLD and extended_hours:
            if signal_price is not None:
                anchor = _D(str(signal_price))
                bid, ask = max(bid, anchor * _D("0.95")), min(ask, anchor * _D("1.05"))
            return bid, ask, mid
        if spread_pct > _STALE_SPREAD_THRESHOLD:
            if signal_price is None:
                raise ValueError(
                    f"stale quote for {ticker}: spread={float(spread_pct):.1%}"
                    " and no signal_price fallback — cannot compute limit price"
                )
            logger.warning(
                "Stale quote for %s: bid=%.2f ask=%.2f spread=%.1f%% "
                "— using signal_price=%.2f as mid",
                ticker, float(bid), float(ask), float(spread_pct * 100), signal_price,
            )
            anchor = _D(str(signal_price))
            return anchor - _D("0.05"), anchor + _D("0.05"), anchor
        return bid, ask, mid

    _shares_remaining = [shares]
    _total_filled = [0]
    _still_working = [False]
    _fills = {}
    _last_status = [None]
    _unresolved_id = [None]
    _order_ids = []

    def _note_fill(order_id, status: dict):
        try:
            qty = int(status.get("filled_qty") or 0)
            price = status.get("filled_avg_price")
            price = _D(str(price)) if price not in (None, "", 0) else None
        except (TypeError, ValueError, ArithmeticError):
            return
        if qty > 0:
            _fills[order_id] = (qty, price)

    def _seen(order_id) -> int:
        return _fills.get(order_id, (0, None))[0]

    def _average(fills: dict):
        qty = sum(q for q, _ in fills.values())
        if not qty or any(price is None or price <= 0 for _, price in fills.values()):
            return None
        return sum(q * price for q, price in fills.values()) / _D(qty)

    def _avg_fill_price():
        return _average(_fills) if sum(q for q, _ in _fills.values()) == _total_filled[0] else None

    def _enrich_result(order: dict) -> dict:
        result = dict(order)
        result["total_filled_qty"] = _total_filled[0]
        result["avg_fill_price"] = _avg_fill_price()
        result["still_working"] = _still_working[0]
        last_id = None if _unresolved_id[0] else order.get("order_id")
        earlier = {k: v for k, v in _fills.items() if k != last_id}
        result["earlier_filled_qty"] = max(_total_filled[0] - _seen(last_id), 0)
        result["earlier_fill_price"] = _average(earlier)
        result["unresolved_client_order_id"] = _unresolved_id[0]
        result["order_ids"] = list(_order_ids)
        return result

    def _quote_failed(step: str, attempt: int) -> dict:
        if not market_fallback:
            logger.warning(
                "Could not fetch stock quote for %s attempt=%d %s, no market fallback — %d of %d shares filled",
                step, attempt, ticker, _total_filled[0], shares, exc_info=True,
            )
            return _enrich_result(order)
        logger.warning(
            "Could not fetch stock quote for %s attempt=%d %s, falling back to market",
            step, attempt, ticker, exc_info=True,
        )
        return _market_step()

    def _send(**order_fields) -> dict:
        sent = sender.send(
            symbol=ticker,
            quantity=_shares_remaining[0],
            side=side,
            trade_action=order_action,
            **order_fields,
        )
        if sent.get("order_id") and sent["order_id"] not in _order_ids:
            _order_ids.append(sent["order_id"])
        # an order found after a lost answer can be an earlier, larger one: an entry's shares were cut for buying power
        # since; an exit's were cut by what it sold, so it never stands for more than the shares left plus its fills
        quantity = sent.get("quantity")
        if isinstance(quantity, (int, float)) and quantity > _shares_remaining[0]:
            already = int(sent.get("filled_qty") or 0) if sender.adopted else 0
            _shares_remaining[0] = min(int(quantity), _shares_remaining[0] + already) if is_exit else int(quantity)
        return sent

    def _place_limit(price) -> dict:
        rounded = float(price.quantize(_D("0.01"), rounding=ROUND_HALF_UP))
        return _send(order_type="LIMIT", limit_price=rounded, **({"extended_hours": True} if extended_hours else {}))

    def _place_market() -> dict:
        return _send(order_type="MARKET")

    def _placement_ended(exc: Exception) -> dict:
        """No further order after exc: raised, unless earlier orders filled shares the caller has to know of. An exit
        left unresolved is always raised: its retry reads the broker's shares first."""
        unresolved = getattr(exc, "client_order_id", None) is not None
        if not _total_filled[0] or (unresolved and is_exit):
            exc.order_ids = list(_order_ids)
            raise exc
        logger.error(
            "STOCK FILL_ESC %s %s: stopped with %d of %d shares filled: %s",
            order_action, ticker, _total_filled[0], shares, exc,
        )
        _still_working[0] = unresolved
        _unresolved_id[0] = getattr(exc, "client_order_id", None)
        return _enrich_result(order)

    def _read_status(order_id: str) -> dict:
        status = client.order_status(order_id)
        if status.get("status") == "unknown":
            raise LookupError(f"order {order_id} is not in the broker's list")
        _note_fill(order_id, status)
        _last_status[0] = status.get("status")
        return status

    def _check_fill_status(order_id: str):
        """Return (is_filled, filled_qty). is_filled=None means the status stayed unreadable for all the asking;
        filled_qty is then what was seen before."""
        _last_status[0] = None
        try:
            status = ask_until_answered(
                lambda: _read_status(order_id), f"ORDER {order_action} {ticker} status", asks
            )
            return status.get("status") == "filled", int(status.get("filled_qty") or 0)
        except Exception:
            logger.warning("order_status call failed for %s — fill status unknown", order_id)
            return None, _seen(order_id)

    def _given_up() -> bool:
        return give_up is not None and give_up()

    def _wait_for_fill(order_id: str, seconds: float):
        """_check_fill_status after the wait; a long one, or one that can be given up, ends as soon as there is an answer."""
        if give_up is None and seconds <= 10:
            time.sleep(seconds)
            return _check_fill_status(order_id)
        end = time.monotonic() + seconds
        while True:
            time.sleep(max(min(_WAIT_POLL_SECONDS, end - time.monotonic()), 0))
            fill_status, filled_qty = _check_fill_status(order_id)
            if (fill_status is not False or _last_status[0] in _ENDED_UNFILLED_STATUSES or time.monotonic() >= end
                    or _given_up()):
                return fill_status, filled_qty

    def _wide_spread(bid, ask, mid) -> bool:
        limit = _D("0.50") if mid_spread_limit is None else mid * _D(str(mid_spread_limit))
        return ask - bid > limit

    def _cancel_safely(order_id: str) -> bool:
        try:
            client.cancel_order(order_id)
            return True
        except Exception:
            logger.warning(
                "Could not cancel order %s (may already be filled)", order_id
            )
            return False

    def _absorb_partial(order_id: str, step: str, attempt: int, filled_qty: int):
        """Record a partial fill from a cancelled order and reduce _shares_remaining."""
        partial = min(filled_qty, _shares_remaining[0])
        if partial > 0:
            _shares_remaining[0] -= partial
            _total_filled[0] += partial
            logger.warning(
                "STOCK FILL_ESC %s attempt=%d %s %s: partial fill %d shares on cancel "
                "— %d remaining (order=%s)",
                step, attempt, order_action, ticker,
                partial, _shares_remaining[0], order_id,
            )

    def _wait_until_routed(placed_order: dict):
        """A placement response with submitted_at None (Alpaca) is waited on until the broker has routed the order."""
        if "submitted_at" not in placed_order or placed_order.get("submitted_at") is not None:
            return
        order_id = placed_order.get("order_id")
        for poll in range(_ROUTE_WAIT_POLLS):
            try:
                status = client.order_status(order_id)
            except Exception:
                return
            if status.get("submitted_at") is not None or status.get("status") not in _UNROUTED_STATUSES:
                if poll:
                    logger.info("STOCK FILL_ESC %s %s: order %s routed after %.1fs", order_action, ticker, order_id,
                                poll * _ROUTE_WAIT_SECONDS)
                return
            time.sleep(_ROUTE_WAIT_SECONDS)
        logger.warning("STOCK FILL_ESC %s %s: order %s not routed after %ds", order_action, ticker, order_id,
                       _ROUTE_WAIT_POLLS * _ROUTE_WAIT_SECONDS)

    def _cancel_and_settle(order_id: str, step: str, attempt: int, filled_seen: int) -> bool:
        """Cancel the order and wait until the broker has finished it, absorbing fills that landed meanwhile. False
        when it is still working, or may be: another order could then double the position or find the shares held."""
        cancelled = _cancel_safely(order_id)
        deadline = time.monotonic() + _CANCEL_SETTLE_POLLS * _CANCEL_SETTLE_SECONDS
        readable = False
        for poll in range(1, _CANCEL_SETTLE_POLLS + 1):
            if poll > _CANCEL_SETTLE_MIN_READS and time.monotonic() >= deadline:
                break
            time.sleep(_CANCEL_SETTLE_SECONDS)
            if not cancelled and poll % _CANCEL_RETRY_POLLS == 0:
                cancelled = _cancel_safely(order_id)
            try:
                status = _read_status(order_id)
            except Exception:
                readable = False
                continue
            readable = True
            filled = int(status.get("filled_qty") or 0)
            if filled > filled_seen:
                _absorb_partial(order_id, f"{step}-post-cancel", attempt, filled - filled_seen)
                filled_seen = filled
            if status.get("status") not in _WORKING_STATUSES:
                return True
        logger.error(
            "STOCK FILL_ESC %s attempt=%d %s %s: order %s still working after cancel — stopping escalation "
            "with %d of %d shares filled",
            step, attempt, order_action, ticker, order_id, _total_filled[0], shares,
        )
        _still_working[0] = True
        if not readable:
            _alert_status_unknown(order_id)
        return False

    def _alert_status_unknown(order_id):
        _notify(
            f"ORDER STATUS UNKNOWN {order_action} {ticker}: order {order_id} may be open or filled at the "
            f"broker, {_total_filled[0]} of {shares} shares confirmed — check the broker"
        )

    def _market_step() -> dict:
        """Step 3 (and a failed quote with the market fallback): a market order, credited with what really fills. The
        broker's answer to the placement has no fills yet, so they are read from its status (2026-08-17 META: a
        cancelled market order was once taken for a full fill). market_only sends the rest once more when the broker
        ends the order short: no later close would."""
        nonlocal order
        tries = 2 if market_only else 1
        while True:
            try:
                order = _place_market()
            except Exception as exc:
                return _placement_ended(exc)
            order_id = order.get("order_id")
            logger.info("STOCK FILL_ESC step3 market order placed: id=%s", order_id)
            _wait_until_routed(order)
            if sender.adopted and not is_market_order(order):
                # an earlier limit order that turned up only now: it won't close the shares by itself
                if not _cancel_and_settle(order_id, "step3-earlier", 1, 0) or _shares_remaining[0] <= 0:
                    return _enrich_result(order)
                continue
            tries -= 1
            fill_status, filled_qty = False, 0
            for _ in range(_EXIT_MARKET_FILL_POLLS if is_exit else _ENTRY_MARKET_FILL_POLLS):
                time.sleep(2)
                fill_status, filled_qty = _check_fill_status(order_id)
                if fill_status is not False or _last_status[0] in _ENDED_UNFILLED_STATUSES:
                    break
            if fill_status:
                _total_filled[0] += _shares_remaining[0]
                return _enrich_result(order)
            logger.error(
                "STOCK FILL_ESC step3 %s %s: market order %s (filled_qty=%d of %d), order=%s", order_action, ticker,
                "status unknown" if fill_status is None else f"not filled after retries, status {_last_status[0]}",
                filled_qty, _shares_remaining[0], order_id,
            )
            _absorb_partial(order_id, "step3", 1, filled_qty)
            if fill_status is False and _last_status[0] in _ENDED_UNFILLED_STATUSES:
                if tries and _shares_remaining[0] > 0:
                    continue
            elif is_exit:
                # an exit's market order stays working: cancelling it would leave the shares held
                _still_working[0] = True
                if fill_status is None:
                    _alert_status_unknown(order_id)
            else:
                _cancel_and_settle(order_id, "step3", 1, filled_qty)
            return _enrich_result(order)

    order = {"order_id": None}
    if market_only:
        return _market_step()
    placed = [0]
    step1_tries = 1 if limit_attempts is not None else (1 if is_exit else 3)
    for attempt in range(1, step1_tries + 1):
        if _given_up():
            return _enrich_result(order)
        try:
            bid, ask, mid = _fetch_mid_bid_ask()
            logger.info(
                "STOCK FILL_ESC step1 attempt=%d %s %s: bid=%s ask=%s mid=%s",
                attempt,
                order_action,
                ticker,
                bid,
                ask,
                mid.quantize(_D("0.01"), rounding=ROUND_HALF_UP),
            )
        except Exception:
            return _quote_failed("step1", attempt)

        if is_buy and _wide_spread(bid, ask, mid):
            logger.info(
                "STOCK FILL_ESC step1 attempt=%d %s %s: wide spread $%.2f > %s, skipping to step2",
                attempt, order_action, ticker, float(ask - bid),
                "$0.50" if mid_spread_limit is None else f"{mid_spread_limit:.1%}",
            )
            break

        try:
            order = _place_limit(mid)
        except Exception as exc:
            if isinstance(exc, InsufficientFundsError):
                if order_action in _ENTRY_ORDER_ACTIONS:
                    new_shares = _shrink_shares_for_insufficient_buying_power(
                        str(exc), _shares_remaining[0]
                    )
                    if new_shares is not None:
                        logger.warning(
                            "STOCK FILL_ESC step1 attempt=%d %s %s: insufficient buying power for "
                            "%d shares — reducing to %d shares and retrying",
                            attempt, order_action, ticker, _shares_remaining[0], new_shares,
                        )
                        _shares_remaining[0] = new_shares
                        continue
                logger.warning(
                    "STOCK FILL_ESC step1 attempt=%d %s %s: %s — aborting",
                    attempt, order_action, ticker,
                    f"refused by the broker ({exc})" if isinstance(exc, OrderRefusedError) else "insufficient funds",
                )
                return _placement_ended(exc)
            if isinstance(exc, OrderUnresolvedError):
                return _placement_ended(exc)
            logger.warning(
                "STOCK FILL_ESC step1 attempt=%d %s %s: placement failed, escalating",
                attempt, order_action, ticker, exc_info=True,
            )
            continue

        order_id = order.get("order_id")
        placed[0] += 1
        logger.info("STOCK FILL_ESC step1 attempt=%d order placed: id=%s", attempt, order_id)
        _wait_until_routed(order)

        fill_status, filled_qty = _wait_for_fill(order_id, mid_seconds)
        if fill_status:
            logger.info("STOCK FILL_ESC step1 attempt=%d filled: %s", attempt, order_id)
            _total_filled[0] += _shares_remaining[0]
            return _enrich_result(order)
        _absorb_partial(order_id, "step1", attempt, filled_qty)
        settled = _cancel_and_settle(order_id, "step1", attempt, filled_qty)
        if _shares_remaining[0] <= 0 or not settled:
            return _enrich_result(order)
    step2_tries = 3 if limit_attempts is None else max(limit_attempts - placed[0], 0)
    for attempt in range(1, step2_tries + 1):
        if _given_up():
            return _enrich_result(order)
        try:
            bid, ask, mid = _fetch_mid_bid_ask()
            aggressive_price = ask if is_buy else bid
            logger.info(
                "STOCK FILL_ESC step2 attempt=%d %s %s: bid=%s ask=%s aggressive_price=%s",
                attempt,
                order_action,
                ticker,
                bid,
                ask,
                aggressive_price.quantize(_D("0.01"), rounding=ROUND_HALF_UP),
            )
        except Exception:
            return _quote_failed("step2", attempt)

        try:
            order = _place_limit(aggressive_price)
        except Exception as exc:
            if isinstance(exc, InsufficientFundsError):
                if order_action in _ENTRY_ORDER_ACTIONS:
                    new_shares = _shrink_shares_for_insufficient_buying_power(
                        str(exc), _shares_remaining[0]
                    )
                    if new_shares is not None:
                        logger.warning(
                            "STOCK FILL_ESC step2 attempt=%d %s %s: insufficient buying power for "
                            "%d shares — reducing to %d shares and retrying",
                            attempt, order_action, ticker, _shares_remaining[0], new_shares,
                        )
                        _shares_remaining[0] = new_shares
                        continue
                logger.warning(
                    "STOCK FILL_ESC step2 attempt=%d %s %s: %s — aborting",
                    attempt, order_action, ticker,
                    f"refused by the broker ({exc})" if isinstance(exc, OrderRefusedError) else "insufficient funds",
                )
                return _placement_ended(exc)
            if isinstance(exc, OrderUnresolvedError):
                return _placement_ended(exc)
            logger.warning(
                "STOCK FILL_ESC step2 attempt=%d %s %s: placement failed, escalating",
                attempt, order_action, ticker, exc_info=True,
            )
            continue

        order_id = order.get("order_id")
        logger.info("STOCK FILL_ESC step2 attempt=%d order placed: id=%s", attempt, order_id)
        _wait_until_routed(order)

        fill_status, filled_qty = _wait_for_fill(order_id, touch_seconds)
        if fill_status:
            logger.info("STOCK FILL_ESC step2 attempt=%d filled: %s", attempt, order_id)
            _total_filled[0] += _shares_remaining[0]
            return _enrich_result(order)
        _absorb_partial(order_id, "step2", attempt, filled_qty)
        settled = _cancel_and_settle(order_id, "step2", attempt, filled_qty)
        if _shares_remaining[0] <= 0 or not settled:
            return _enrich_result(order)

    if _given_up():
        return _enrich_result(order)
    if not market_fallback:
        logger.warning(
            "STOCK FILL_ESC %s %s: limit orders done, no market order — %d of %d shares filled",
            order_action, ticker, _total_filled[0], shares,
        )
        return _enrich_result(order)
    logger.info("STOCK FILL_ESC step3 %s %s: placing market order", order_action, ticker)
    return _market_step()
