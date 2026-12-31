import functools
import logging
import os
import random
import string
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, date, timedelta

from alpaca.trading.client import TradingClient
from alpaca.data.historical import StockHistoricalDataClient, OptionHistoricalDataClient
from alpaca.trading.requests import (
    MarketOrderRequest,
    LimitOrderRequest,
    GetOptionContractsRequest,
)
from alpaca.trading.enums import AssetStatus, OrderSide, TimeInForce
from alpaca.data.enums import DataFeed
from alpaca.data.requests import (
    OptionBarsRequest,
    OptionLatestQuoteRequest,
    OptionLatestTradeRequest,
    StockLatestQuoteRequest,
)
from alpaca.data.timeframe import TimeFrame

from alpha_tech_tracker.trade_api.execution_client import (
    ExecutionClient,
    InsufficientFundsError,
    OrderRefusedError,
)

logger = logging.getLogger("trade_api.alpaca")

OCC_SUFFIX_LENGTH = 15  # YYMMDD + C/P + 8-digit strike


def is_standard_contract(contract, underlying_symbol):
    """False for adjusted contracts left behind by a corporate action, e.g.
    `1COIN261218C00201000`: their root is not the ticker, their deliverable is not
    100 shares, and Alpaca's bar endpoints reject the symbol.
    """
    return contract["symbol"][:-OCC_SUFFIX_LENGTH] == underlying_symbol


def main_monthly_expiry(reference_date=None):
    """Return the standard monthly option expiry (3rd Friday) at or after reference_date.

    Rolls into the following month once the current month's 3rd Friday has passed.
    """
    reference_date = reference_date or date.today()

    def third_friday(year, month):
        first = date(year, month, 1)
        return next(
            first.replace(day=day)
            for day in range(15, 22)
            if first.replace(day=day).weekday() == 4
        )

    expiry = third_friday(reference_date.year, reference_date.month)
    if expiry < reference_date:
        year = reference_date.year + (1 if reference_date.month == 12 else 0)
        month = reference_date.month % 12 + 1
        expiry = third_friday(year, month)

    return expiry


class APIError(Exception):
    def __init__(self, code, message):
        self.code = code
        self.message = message
        super().__init__(message)


class APIInvalidArgumentError(APIError):
    pass


class ClientError(Exception):
    pass


class AlpacaAPIClient(ExecutionClient):
    supports_extended_hours = True

    def __init__(
        self,
        api_key=None,
        secret_key=None,
        is_paper_trading=True,
        selected_account_id=None,
        sip_quote_client=None,
    ):
        self._api_key = api_key or os.environ.get("ALPACA_API_KEY")
        self._secret_key = secret_key or os.environ.get("ALPACA_SECRET_KEY")
        self._is_paper_trading = is_paper_trading
        self._selected_account_id = selected_account_id
        self._sip_quote_client = sip_quote_client

        self._trading_client = TradingClient(
            self._api_key, self._secret_key, paper=is_paper_trading
        )
        self._stock_data_client = StockHistoricalDataClient(
            self._api_key, self._secret_key
        )
        self._option_data_client = OptionHistoricalDataClient(
            self._api_key, self._secret_key
        )
        self._apply_request_timeout(timeout=30)
        self._quote_executor = ThreadPoolExecutor(max_workers=2)

    def _apply_request_timeout(self, timeout: int):
        """Patch every SDK client's requests.Session to enforce a hard timeout.

        alpaca-py passes no timeout to requests, so a hung API server will block
        a thread forever. This wraps Session.request on each internal client so
        that every HTTP call raises requests.exceptions.Timeout after `timeout`
        seconds rather than hanging indefinitely.
        """
        for sdk_client in (
            self._trading_client,
            self._stock_data_client,
            self._option_data_client,
        ):
            session = getattr(sdk_client, "_session", None)
            if session is None:
                continue
            original_request = session.request
            session.request = functools.partial(
                lambda orig, *a, **kw: orig(*a, **{**kw, "timeout": kw.get("timeout", timeout)}),
                original_request,
            )

    def _generate_order_id(self, length=8):
        chars = string.ascii_letters + string.digits
        return "".join(random.choice(chars) for _ in range(length))

    def _parse_option_key(self, option_key):
        expiry_year, expiry_month, remaining = option_key.split("-")
        expiry_day, strike_price = remaining.split()
        strike_price = strike_price[1:]

        return [expiry_year, expiry_month, expiry_day, strike_price]

    def _build_option_symbol(self, symbol, option_key, option_type="CALL"):
        expiry_year, expiry_month, expiry_day, strike_price = self._parse_option_key(
            option_key
        )

        option_type_code = "C" if option_type == "CALL" else "P"
        strike_price_formatted = f"{float(strike_price):09.3f}".replace(".", "")

        option_symbol = (
            f"{symbol}{expiry_year[2:]}{expiry_month}{expiry_day}"
            f"{option_type_code}{strike_price_formatted}"
        )

        return option_symbol

    def round_nearest(self, x, smallest_unit):
        return round(x / smallest_unit) * smallest_unit

    def get_accounts(self):
        account = self._trading_client.get_account()
        return {
            "account_id": account.account_number,
            "account_type": account.account_blocked,
            "cash": float(account.cash),
            "buying_power": float(account.buying_power),
            "portfolio_value": float(account.portfolio_value),
            "equity": float(account.equity),
            "raw_response": account,
        }

    def _fetch_alpaca_quote(self, symbols: list, feed: DataFeed) -> dict:
        request_params = StockLatestQuoteRequest(symbol_or_symbols=symbols, feed=feed)
        quotes = self._stock_data_client.get_stock_latest_quote(request_params)
        formatted = {}
        for symbol, quote_data in quotes.items():
            formatted[symbol] = {
                "QuoteResponse": {
                    "QuoteData": [
                        {
                            "All": {
                                "bid": float(quote_data.bid_price),
                                "ask": float(quote_data.ask_price),
                                "bid_size": quote_data.bid_size,
                                "ask_size": quote_data.ask_size,
                                "last": None,
                            }
                        }
                    ]
                }
            }
        return formatted

    def _extract_bid_ask(self, quote_by_symbol: dict, symbol: str):
        all_data = (
            quote_by_symbol.get(symbol, {})
            .get("QuoteResponse", {})
            .get("QuoteData", [{}])[0]
            .get("All", {})
        )
        return all_data.get("bid"), all_data.get("ask")

    def get_stock_quote(self, symbols, feed: DataFeed = DataFeed.IEX):
        if isinstance(symbols, str):
            symbols = [symbols]

        if feed == DataFeed.IEX and self._sip_quote_client is not None:
            sym_arg = symbols[0] if len(symbols) == 1 else symbols
            alpaca_future = self._quote_executor.submit(self._fetch_alpaca_quote, symbols, feed)
            ts_future = self._quote_executor.submit(self._sip_quote_client.get_stock_quote, sym_arg)

            alpaca_by_sym, ts_by_sym = {}, {}
            try:
                alpaca_by_sym = alpaca_future.result()
            except Exception as exc:
                logger.warning("Alpaca IEX quote fetch failed: %s", exc)
            try:
                ts_raw = ts_future.result()
                ts_by_sym = {symbols[0]: ts_raw} if len(symbols) == 1 else ts_raw
            except Exception as exc:
                logger.warning("TradeStation quote fetch failed: %s — falling back to Alpaca IEX", exc)
                if not alpaca_by_sym:
                    raise RuntimeError("Both quote sources failed for %s" % symbols) from exc
                result = alpaca_by_sym
                return result[symbols[0]] if len(symbols) == 1 else result

            for sym in symbols:
                a_bid, a_ask = self._extract_bid_ask(alpaca_by_sym, sym)
                t_bid, t_ask = self._extract_bid_ask(ts_by_sym, sym)
                logger.info(
                    "QUOTE COMPARE %s: Alpaca IEX bid=%s ask=%s | TradeStation bid=%s ask=%s"
                    " | bid_diff=%s ask_diff=%s",
                    sym,
                    f"{a_bid:.2f}" if a_bid is not None else "N/A",
                    f"{a_ask:.2f}" if a_ask is not None else "N/A",
                    f"{t_bid:.2f}" if t_bid is not None else "N/A",
                    f"{t_ask:.2f}" if t_ask is not None else "N/A",
                    f"{t_bid - a_bid:+.4f}" if t_bid is not None and a_bid is not None else "N/A",
                    f"{t_ask - a_ask:+.4f}" if t_ask is not None and a_ask is not None else "N/A",
                )

            return ts_by_sym[symbols[0]] if len(symbols) == 1 else ts_by_sym

        logger.debug("get_stock_quote %s: feed=%s via Alpaca", symbols, feed)
        result = self._fetch_alpaca_quote(symbols, feed)
        return result[symbols[0]] if len(symbols) == 1 else result

    def get_option_quote(self, symbol, option_key, option_type="CALL"):
        option_symbol = self._build_option_symbol(symbol, option_key, option_type)

        request_params = OptionLatestQuoteRequest(symbol_or_symbols=[option_symbol])
        quotes = self._option_data_client.get_option_latest_quote(request_params)

        quote_data = quotes[option_symbol]
        formatted_quote = {
            "QuoteResponse": {
                "QuoteData": [
                    {
                        "All": {
                            "bid": float(quote_data.bid_price),
                            "ask": float(quote_data.ask_price),
                            "bid_size": quote_data.bid_size,
                            "ask_size": quote_data.ask_size,
                        }
                    }
                ]
            }
        }

        return formatted_quote

    def get_option_quote_by_occ(self, occ_symbol: str) -> dict:
        request_params = OptionLatestQuoteRequest(symbol_or_symbols=[occ_symbol])
        quotes = self._option_data_client.get_option_latest_quote(request_params)
        q = quotes[occ_symbol]
        bid = float(q.bid_price)
        ask = float(q.ask_price)
        mid = (bid + ask) / 2
        return {"bid": bid, "ask": ask, "mid": mid}

    def get_option_latest_trade_by_occ(self, occ_symbol: str):
        request_params = OptionLatestTradeRequest(symbol_or_symbols=[occ_symbol])
        trades = self._option_data_client.get_option_latest_trade(request_params)
        t = trades.get(occ_symbol)
        if t is None:
            return None
        return {"price": float(t.price), "timestamp": t.timestamp}

    def get_option_quotes_by_occ_batch(self, occ_symbols: list) -> dict:
        request_params = OptionLatestQuoteRequest(symbol_or_symbols=occ_symbols)
        quotes = self._option_data_client.get_option_latest_quote(request_params)
        result = {}
        for sym, q in quotes.items():
            bid = float(q.bid_price)
            ask = float(q.ask_price)
            mid = (bid + ask) / 2
            result[sym] = {"bid": bid, "ask": ask, "mid": mid}
        return result

    def get_price_from_quote(
        self, quote, percentage_deviate_from_mid_point=-0.1, smallest_unit=0.05
    ):
        decimal_place = 2
        bid = quote["QuoteResponse"]["QuoteData"][0]["All"]["bid"]
        ask = quote["QuoteResponse"]["QuoteData"][0]["All"]["ask"]
        mid_price_diff = (ask - bid) / 2
        mid_price = bid + mid_price_diff

        selected_price = self.round_nearest(
            bid + mid_price_diff * (1 + percentage_deviate_from_mid_point),
            smallest_unit,
        )
        selected_price = round(selected_price, decimal_place)

        print(
            f"Price, Bid: {bid}, Ask: {ask}, Mid: {mid_price}, SMid: {selected_price}"
        )

        return {
            "bid": bid,
            "ask": ask,
            "mid": mid_price,
            "s-mid": selected_price,
        }

    def get_options_contracts(
        self,
        underlying_symbol,
        expiration_date=None,
        expiration_date_gte=None,
        expiration_date_lte=None,
        option_type=None,
        strike_price_gte=None,
        strike_price_lte=None,
        limit=100,
        fetch_all_pages=False,
        status=None,
    ):
        contracts = []
        page_token = None

        while True:
            request = GetOptionContractsRequest(
                underlying_symbols=[underlying_symbol],
                expiration_date=expiration_date,
                expiration_date_gte=expiration_date_gte,
                expiration_date_lte=expiration_date_lte,
                type=option_type,
                strike_price_gte=strike_price_gte,
                strike_price_lte=strike_price_lte,
                limit=limit,
                page_token=page_token,
                status=status,
            )
            response = self._trading_client.get_option_contracts(request)
            contracts.extend(
                response.option_contracts
                if hasattr(response, "option_contracts")
                else response
            )

            page_token = getattr(response, "next_page_token", None)
            if not fetch_all_pages or not page_token:
                break

        return [
            {
                "symbol": contract.symbol,
                "underlying_symbol": contract.underlying_symbol,
                "expiration_date": str(contract.expiration_date),
                "strike_price": float(contract.strike_price),
                "option_type": contract.type,
                "contract_size": contract.size,
                "open_interest": (
                    int(contract.open_interest)
                    if contract.open_interest is not None
                    else None
                ),
                "open_interest_date": (
                    str(contract.open_interest_date)
                    if contract.open_interest_date is not None
                    else None
                ),
            }
            for contract in contracts
        ]

    def get_option_contracts_in_window(
        self, underlying_symbol, expiration_date_gte, expiration_date_lte
    ):
        """Every contract expiring in the window, including ones already expired,
        so a past session's volume is not undercounted by weeklies that have
        since expired.
        """
        contracts = []
        for status in (AssetStatus.ACTIVE, AssetStatus.INACTIVE):
            contracts.extend(
                self.get_options_contracts(
                    underlying_symbol,
                    expiration_date_gte=expiration_date_gte,
                    expiration_date_lte=expiration_date_lte,
                    limit=10000,
                    fetch_all_pages=True,
                    status=status,
                )
            )
        return contracts

    def get_option_daily_volumes(self, option_symbols, start_date, end_date, chunk_size=100):
        """{occ_symbol: {session_date: volume}} from daily option bars."""
        volumes = {}
        for i in range(0, len(option_symbols), chunk_size):
            request = OptionBarsRequest(
                symbol_or_symbols=option_symbols[i : i + chunk_size],
                timeframe=TimeFrame.Day,
                start=datetime.combine(start_date, datetime.min.time()),
                end=datetime.combine(end_date + timedelta(days=1), datetime.min.time()),
            )
            bars = self._option_data_client.get_option_bars(request)
            for symbol, rows in bars.data.items():
                volumes[symbol] = {bar.timestamp.date(): int(bar.volume) for bar in rows}
        return volumes

    def _open_interest_chain(self, underlying_symbol, expiration_date):
        active, inactive = (
            self.get_options_contracts(
                underlying_symbol,
                expiration_date=expiration_date,
                limit=500,
                fetch_all_pages=True,
                status=status,
            )
            for status in (None, AssetStatus.INACTIVE)
        )
        oi_dates = [c["open_interest_date"] for c in active + inactive if c["open_interest_date"]]
        latest_oi_date = max(oi_dates) if oi_dates else None
        chain, seen = [], set()
        for contract in active + [c for c in inactive if c["open_interest_date"] == latest_oi_date]:
            if contract["symbol"] in seen or not is_standard_contract(contract, underlying_symbol):
                continue
            seen.add(contract["symbol"])
            chain.append(contract)
        return chain

    def get_options_open_interest(
        self,
        underlying_symbol,
        expiration_date=None,
        strikes_around_atm=10,
        reference_price=None,
        feed: DataFeed = DataFeed.IEX,
    ):
        """Aggregate call/put open interest around the money for one expiry.

        expiration_date   — defaults to the main monthly expiry (3rd Friday).
        strikes_around_atm — strikes to include on each side of the ATM strike,
                             so the default spans 21 strikes. None includes the
                             whole chain.
        reference_price   — ATM anchor; defaults to the live quote mid.

        Open interest is the prior session's OCC figure (see open_interest_date),
        not an intraday value.

        Inactive contracts carrying the latest OI date are included: around a split
        Alpaca marks the pre-split strikes inactive while they still trade, and an
        active-only chain then has no strikes near the money. Adjusted contracts
        (see is_standard_contract) are left out.
        """
        if expiration_date is None:
            expiration_date = main_monthly_expiry()

        contracts = self._open_interest_chain(underlying_symbol, expiration_date)
        if not contracts:
            raise ClientError(
                f"No option contracts found for {underlying_symbol} {expiration_date}"
            )

        if reference_price is None:
            quote = self.get_stock_quote(underlying_symbol, feed=feed)
            bid, ask = self._extract_bid_ask({underlying_symbol: quote}, underlying_symbol)
            if not bid or not ask:
                raise ClientError(f"No usable quote for {underlying_symbol}")
            reference_price = (bid + ask) / 2

        strikes = sorted({c["strike_price"] for c in contracts})
        atm_strike = min(strikes, key=lambda strike: abs(strike - reference_price))

        if strikes_around_atm is None:
            selected_strikes = set(strikes)
        else:
            atm_index = strikes.index(atm_strike)
            low = max(0, atm_index - strikes_around_atm)
            selected_strikes = set(strikes[low : atm_index + strikes_around_atm + 1])

        by_strike = {}
        open_interest_dates = set()
        for contract in contracts:
            strike = contract["strike_price"]
            if strike not in selected_strikes:
                continue

            bucket = by_strike.setdefault(
                strike, {"strike_price": strike, "call_open_interest": 0, "put_open_interest": 0}
            )
            side = (
                "call_open_interest"
                if str(contract["option_type"]).lower().endswith("call")
                else "put_open_interest"
            )
            bucket[side] += contract["open_interest"] or 0
            if contract["open_interest_date"]:
                open_interest_dates.add(contract["open_interest_date"])

        call_oi = sum(b["call_open_interest"] for b in by_strike.values())
        put_oi = sum(b["put_open_interest"] for b in by_strike.values())

        return {
            "underlying_symbol": underlying_symbol,
            "expiration_date": str(expiration_date),
            "reference_price": reference_price,
            "atm_strike": atm_strike,
            "strikes_around_atm": strikes_around_atm,
            "strike_count": len(by_strike),
            "open_interest_date": max(open_interest_dates) if open_interest_dates else None,
            "call_open_interest": call_oi,
            "put_open_interest": put_oi,
            "total_open_interest": call_oi + put_oi,
            "put_call_ratio": round(put_oi / call_oi, 4) if call_oi else None,
            "call_put_ratio": round(call_oi / put_oi, 4) if put_oi else None,
            "by_strike": [by_strike[strike] for strike in sorted(by_strike)],
        }

    def place_stock_order(
        self,
        symbol,
        quantity,
        side="BUY",
        order_type="MARKET",
        limit_price=None,
        time_in_force="DAY",
        trade_action=None,
        client_order_id=None,
        extended_hours=False,
    ):
        order_side = OrderSide.BUY if side.upper() == "BUY" else OrderSide.SELL
        tif = getattr(TimeInForce, time_in_force.upper())
        if extended_hours and (order_type.upper() != "LIMIT" or tif != TimeInForce.DAY):
            raise APIInvalidArgumentError(
                code="INVALID_EXTENDED_HOURS",
                message="extended_hours needs a LIMIT order for the DAY",
            )

        if order_type.upper() == "MARKET":
            order_data = MarketOrderRequest(
                symbol=symbol,
                qty=quantity,
                side=order_side,
                time_in_force=tif,
                client_order_id=client_order_id,
            )
        elif order_type.upper() == "LIMIT":
            if limit_price is None:
                raise APIInvalidArgumentError(
                    code="MISSING_LIMIT_PRICE",
                    message="limit_price is required for LIMIT orders",
                )
            order_data = LimitOrderRequest(
                symbol=symbol,
                qty=quantity,
                side=order_side,
                time_in_force=tif,
                client_order_id=client_order_id,
                limit_price=limit_price,
                extended_hours=True if extended_hours else None,
            )
        else:
            raise APIInvalidArgumentError(
                code="INVALID_ORDER_TYPE",
                message=f"Unsupported order type: {order_type}",
            )

        try:
            order = self._trading_client.submit_order(order_data=order_data)
        except Exception as exc:
            if "40310000" in str(exc):
                for_funds = "buying power" in str(exc).lower()
                raise (InsufficientFundsError if for_funds else OrderRefusedError)(str(exc)) from exc
            raise

        return {
            "order_id": str(order.id),
            "client_order_id": order.client_order_id,
            "symbol": order.symbol,
            "quantity": float(order.qty),
            "filled_qty": float(order.filled_qty) if order.filled_qty else 0,
            "side": order.side.value,
            "type": order.type.value,
            "status": order.status.value,
            "limit_price": float(order.limit_price) if order.limit_price else None,
            "filled_avg_price": (
                float(order.filled_avg_price) if order.filled_avg_price else None
            ),
            "submitted_at": order.submitted_at,
            "raw_response": order,
        }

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
    ):
        if _option_symbol_override:
            option_symbol = _option_symbol_override
        else:
            option_symbol = self._build_option_symbol(symbol, option_key, option_type)

        side_mapping = {
            "BUY_OPEN": "BUY",
            "BUY_CLOSE": "BUY",
            "SELL_OPEN": "SELL",
            "SELL_CLOSE": "SELL",
        }
        side = side_mapping.get(order_action, "BUY")

        if price_type.upper() == "SMART_MARKET":
            quote = self.get_option_quote(symbol, option_key, option_type=option_type)
            price_info = self.get_price_from_quote(quote)
            price = price_info["s-mid"]
            price_type = "LIMIT"

        order_side = OrderSide.BUY if side == "BUY" else OrderSide.SELL

        if price_type.upper() == "MARKET":
            order_data = MarketOrderRequest(
                symbol=option_symbol,
                qty=quantity,
                side=order_side,
                time_in_force=TimeInForce.DAY,
            )
        elif price_type.upper() == "LIMIT":
            if price is None:
                raise APIInvalidArgumentError(
                    code="MISSING_LIMIT_PRICE",
                    message="price is required for LIMIT orders",
                )
            order_data = LimitOrderRequest(
                symbol=option_symbol,
                qty=quantity,
                side=order_side,
                time_in_force=TimeInForce.DAY,
                limit_price=price,
            )
        else:
            raise APIInvalidArgumentError(
                code="INVALID_PRICE_TYPE",
                message=f"Unsupported price type: {price_type}",
            )

        try:
            order = self._trading_client.submit_order(order_data=order_data)
        except Exception as exc:
            if "40310000" in str(exc):
                raise InsufficientFundsError(str(exc)) from exc
            raise

        return {
            "order_id": str(order.id),
            "client_order_id": order.client_order_id,
            "symbol": order.symbol,
            "quantity": float(order.qty),
            "filled_qty": float(order.filled_qty) if order.filled_qty else 0,
            "side": order.side.value,
            "type": order.type.value,
            "status": order.status.value,
            "limit_price": float(order.limit_price) if order.limit_price else None,
            "filled_avg_price": (
                float(order.filled_avg_price) if order.filled_avg_price else None
            ),
            "submitted_at": order.submitted_at,
            "raw_response": order,
        }

    def asset_flags(self, ticker) -> dict:
        asset = self._trading_client.get_asset(ticker)
        return {
            "tradable": bool(asset.tradable and asset.status == AssetStatus.ACTIVE),
            "shortable": asset.shortable,
            "easy_to_borrow": asset.easy_to_borrow,
        }

    def get_open_positions(self) -> dict:
        positions = self._trading_client.get_all_positions()
        return {p.symbol: {"qty": float(p.qty or 0)} for p in positions}

    def get_filled_orders(self, symbol: str, limit: int = 5) -> list:
        import pytz
        from alpaca.trading.requests import GetOrdersRequest
        from alpaca.trading.enums import QueryOrderStatus
        ET = pytz.timezone("America/New_York")
        today_start = ET.localize(datetime.combine(date.today(), datetime.min.time()))
        request = GetOrdersRequest(
            symbols=[symbol],
            status=QueryOrderStatus.CLOSED,
            after=today_start,
            limit=500,
        )
        orders = self._trading_client.get_orders(request)
        result = []
        for o in orders:
            if o.filled_avg_price is None:
                continue
            result.append({
                "order_id": str(o.id),
                "filled_avg_price": float(o.filled_avg_price),
                "filled_qty": float(o.filled_qty) if o.filled_qty else 0.0,
                "side": o.side.value,
                "filled_at": o.filled_at,
            })
        return result

    def get_todays_orders(self, symbol: str) -> list:
        import pytz
        from alpaca.trading.requests import GetOrdersRequest
        from alpaca.trading.enums import QueryOrderStatus
        now = datetime.now(pytz.timezone("America/New_York"))
        request = GetOrdersRequest(symbols=[symbol], status=QueryOrderStatus.ALL, limit=500,
                                   after=now.replace(hour=0, minute=0, second=0, microsecond=0))
        # an order placed by dollar amount has no quantity
        return [self._order_dict(order) for order in self._trading_client.get_orders(request) if order.qty]

    def cancel_order(self, order_id):
        try:
            self._trading_client.cancel_order_by_id(order_id)
            return {
                "order_id": order_id,
                "status": "cancelled",
                "message": "Order cancelled successfully",
            }
        except Exception as e:
            logger.error(f"Failed to cancel order {order_id}: {e}")
            raise APIError(code="CANCEL_FAILED", message=str(e))

    def order_status(self, order_id):
        return self._order_dict(self._trading_client.get_order_by_id(order_id))

    def find_order(self, client_order_id):
        try:
            order = self._trading_client.get_order_by_client_id(client_order_id)
        except Exception as exc:
            if getattr(exc, "status_code", None) == 404:
                return None
            raise
        return self._order_dict(order)

    @staticmethod
    def _order_dict(order):
        return {
            "order_id": str(order.id),
            "client_order_id": order.client_order_id,
            "symbol": order.symbol,
            "quantity": float(order.qty),
            "filled_qty": float(order.filled_qty) if order.filled_qty else 0,
            "side": order.side.value,
            "type": order.type.value,
            "status": order.status.value,
            "limit_price": float(order.limit_price) if order.limit_price else None,
            "stop_price": float(order.stop_price) if order.stop_price else None,
            "filled_avg_price": (
                float(order.filled_avg_price) if order.filled_avg_price else None
            ),
            "submitted_at": order.submitted_at,
            "filled_at": order.filled_at,
            "canceled_at": order.canceled_at,
            "expired_at": order.expired_at,
            "raw_response": order,
        }


"""
Example client init
"""
#  client = AlpacaAPIClient(is_paper_trading=True)


"""
Get account information
"""
#  account_info = client.get_accounts()
#  print(account_info)


"""
Get stock quote
"""
#  quote = client.get_stock_quote("TSLA")
#  print(quote)


"""
Place stock order
"""
#  order = client.place_stock_order(
#      symbol="TSLA",
#      quantity=1,
#      side="BUY",
#      order_type="LIMIT",
#      limit_price=250.00
#  )
#  print(order)


"""
Get option contracts
"""
#  contracts = client.get_options_contracts(
#      underlying_symbol="TSLA",
#      option_type="call",
#      limit=10
#  )
#  print(contracts)


"""
Get option quote
"""
#  quote = client.get_option_quote(
#      symbol="TSLA",
#      option_key="2024-10-20 s240",
#      option_type="CALL"
#  )
#  print(quote)


"""
Place option order
"""
#  order = client.place_option_order(
#      symbol="TSLA",
#      option_key="2024-10-20 s240",
#      price=1.50,
#      option_type="CALL",
#      order_action="BUY_OPEN",
#      quantity=1
#  )
#  print(order)


"""
Check order status
"""
#  status = client.order_status(order_id="<order_id>")
#  print(status)


"""
Cancel order
"""
#  result = client.cancel_order(order_id="<order_id>")
#  print(result)
