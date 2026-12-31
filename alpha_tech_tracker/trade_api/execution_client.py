from abc import ABC, abstractmethod
from typing import Optional


class InsufficientFundsError(Exception):
    """Raised by ExecutionClient implementations when the broker rejects an order
    due to insufficient buying power, account balance, or position-level quantity
    constraints (e.g. short-sale locate limits).

    order_executor catches this to abort fill escalation immediately — retrying
    the same order will never resolve an account-level funding constraint.
    """


class OrderRefusedError(InsufficientFundsError):
    """Refused for good, but not for funds: shares held by another order or not in the account, no shares to borrow.
    Aborts the escalation the same way."""


class ExecutionClient(ABC):
    """
    Abstract interface for broker execution: account management, quotes, and order
    placement. Strategies depend only on this type. Alpaca, ETrade, and IBKR each
    provide a concrete subclass.

    Option symbols are always OCC format (e.g. "TSLA250420C00240000") at this
    interface boundary. Each concrete adapter converts to broker-native format
    internally.
    """

    supports_extended_hours = False  # whether place_stock_order takes extended_hours

    @abstractmethod
    def get_accounts(self) -> dict:
        """
        Return account state.
        Required keys: buying_power (float), portfolio_value (float),
                       cash (float), account_id (str).
        """

    @abstractmethod
    def get_stock_quote(self, symbols) -> dict:
        """
        Return latest bid/ask for one or more stock symbols.
        Single symbol: returns nested dict:
          {"QuoteResponse": {"QuoteData": [{"All": {"bid": ..., "ask": ...}}]}}
        Multiple symbols: dict keyed by symbol, same inner shape.
        """

    @abstractmethod
    def get_option_quote_by_occ(self, occ_symbol: str) -> dict:
        """
        Return latest bid/ask for a single option by its OCC symbol.
        Returns: {"bid": float, "ask": float, "mid": float}
        Raises on error (caller decides fallback).
        """

    @abstractmethod
    def get_option_quotes_by_occ_batch(self, occ_symbols: list) -> dict:
        """
        Return latest bid/ask for multiple options in one call.
        Returns: {occ_symbol: {"bid": float, "ask": float, "mid": float}}
        Missing symbols are omitted from the result.
        """

    @abstractmethod
    def get_option_latest_trade_by_occ(self, occ_symbol: str) -> Optional[dict]:
        """
        Return the most recent trade for a single option by its OCC symbol.
        Returns: {"price": float, "timestamp": datetime} or None if unavailable.
        Raises on network/API error (caller decides fallback).
        """

    @abstractmethod
    def get_options_contracts(
        self,
        underlying_symbol: str,
        expiration_date=None,
        expiration_date_gte=None,
        expiration_date_lte=None,
        option_type=None,
        strike_price_gte=None,
        strike_price_lte=None,
        limit: int = 100,
    ) -> list:
        """
        Return available option contracts matching the filters.
        Each item: {symbol, underlying_symbol, expiration_date, strike_price,
                    option_type, contract_size}
        """

    @abstractmethod
    def place_option_order(
        self,
        symbol,
        option_key=None,
        price=None,
        order_id=None,
        preview_order=None,
        price_type="LIMIT",
        option_type="CALL",
        order_action="BUY_OPEN",
        quantity=1,
        _option_symbol_override=None,
    ) -> dict:
        """
        Place an option order.
        _option_symbol_override: pre-built OCC symbol; when provided, symbol/option_key
                                 are ignored.
        order_action: "BUY_OPEN" | "BUY_CLOSE" | "SELL_OPEN" | "SELL_CLOSE"
        price_type:   "LIMIT" | "MARKET"
        Returns: {order_id, status, filled_qty, filled_avg_price, limit_price, ...}
        """

    @abstractmethod
    def place_stock_order(
        self,
        symbol: str,
        quantity: int,
        side: str,
        order_type: str,
        limit_price: float = None,
        time_in_force: str = "DAY",
        trade_action: str = None,
        client_order_id: str = None,
    ) -> dict:
        """
        Place a stock order.
        client_order_id: the caller's own ID for the order (at most 22 characters),
                         which find_order() finds it by.
        side: "BUY" | "SELL"
        order_type: "LIMIT" | "MARKET"
        Clients with supports_extended_hours also take extended_hours=True: a LIMIT
        order that can fill before the open and after the close too. The others raise
        on it.
        Returns: {order_id, status, filled_qty, filled_avg_price, ...}
        """

    def asset_flags(self, ticker: str) -> dict:
        """
        What the broker says about trading a stock now:
        {"tradable", "shortable", "easy_to_borrow"}, each True, False, or None when the
        broker or its client can't tell. Raises when the request fails.
        """
        return {"tradable": None, "shortable": None, "easy_to_borrow": None}

    def find_order(self, client_order_id: str) -> Optional[dict]:
        """
        The order sent with client_order_id, in order_status()'s format, or None
        when the broker has none. Raises when the lookup itself failed.
        """
        raise NotImplementedError(f"{type(self).__name__} cannot look up orders by client order ID")

    def get_todays_orders(self, symbol: str) -> list:
        """
        The day's orders for symbol, in any state, in order_status()'s format with
        order_id, side, quantity and submitted_at. Raises when the request fails.
        """
        raise NotImplementedError(f"{type(self).__name__} cannot list the day's orders")

    @abstractmethod
    def order_status(self, order_id: str) -> dict:
        """
        Return current order state.
        Required keys: order_id, status, filled_qty, filled_avg_price.
        status values: "filled" | "partially_filled" | "open" | "canceled" | "expired" |
                       "unknown" (the broker's list doesn't have the order)
        """

    @abstractmethod
    def cancel_order(self, order_id: str) -> dict:
        """
        Cancel a pending order.
        Returns: {order_id, status: "cancelled", message}
        """

    @abstractmethod
    def get_open_positions(self) -> dict:
        """
        Return all currently open positions keyed by symbol.
        Options use OCC format (e.g. "NVDA260418C00120000").
        Stocks use the ticker symbol (e.g. "MU").
        Each value: {"qty": float}
        Raises when the request fails: the engine reads a missing symbol as a
        position closed by hand, so an empty dict must mean no open positions.
        """

    @abstractmethod
    def get_filled_orders(self, symbol: str, limit: int = 5) -> list:
        """
        Return recent filled orders for symbol, newest first.
        Options use OCC format; stocks use the ticker.
        Each item: {"order_id": str, "filled_avg_price": float,
                    "filled_qty": float, "side": str, "filled_at": datetime}
        Returns [] on error.
        """
