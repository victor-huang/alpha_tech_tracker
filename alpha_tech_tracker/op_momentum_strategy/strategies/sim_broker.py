"""A broker for replays and tests: it takes the calls the order code makes, fills from the replayed prices and keeps its own
positions, so that a replay can compare them with the engine's. It can be told to misbehave.

Orders fill as at Alpaca: a market order at the bid or ask, a limit order when it reaches them, both only in the regular
session unless the order says extended_hours. An order given after the close waits for the next session."""

import json
from collections import defaultdict, deque
from contextlib import contextmanager
from datetime import datetime, time, timedelta

from alpha_tech_tracker.op_momentum_strategy import order_executor, order_submit, position_monitor
from alpha_tech_tracker.op_momentum_strategy.strategies import broker_side
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import MARKET_OPEN, is_trading_day, session_close
from alpha_tech_tracker.trade_api.execution_client import ExecutionClient, InsufficientFundsError, OrderRefusedError

LOSE = "lose"  # the request reaches the broker, its answer doesn't arrive
DROP = "drop"  # the request never arrives
REFUSE = "refuse"
WORKING = ("new", "partially_filled")
EXTENDED_FROM, EXTENDED_TO = time(4), time(20)


class Refusal(Exception):
    def __init__(self, status_code, message):
        super().__init__(message)
        self.status_code = status_code


class SimClock:
    """The time of a replay. Sleeping moves it on, and so does the order code while `simulated` is in force."""

    def __init__(self, now: datetime):
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def sleep(self, seconds: float):
        self.now += timedelta(seconds=max(seconds, 0))

    def monotonic(self) -> float:
        return self.now.timestamp()


@contextmanager
def simulated(clock: SimClock, notify=lambda message: None):
    """The order code on the replay's clock, with its messages going to `notify` and to nobody else."""
    changes = [(module, "time", clock) for module in (order_executor, order_submit, position_monitor, broker_side)]
    changes += [(module, "_notify", notify) for module in (order_executor, order_submit, position_monitor)]
    changes.append((position_monitor, "_now_et", clock))
    before = [(module, name, getattr(module, name)) for module, name, _ in changes]
    try:
        for module, name, value in changes:
            setattr(module, name, value)
        yield
    finally:
        for module, name, value in before:
            setattr(module, name, value)


class SimBroker(ExecutionClient):
    """now(): the replay's clock. quote(ticker) -> (bid, ask), as of now.

    Misbehaving: `faults[request]` lists what happens to the next requests of that kind (place, find, status, cancel,
    positions, quote, flags, accounts): None = answered, LOSE, DROP or REFUSE; `always[request]` is for all of them.
    `limits_fill` = False: limit orders rest whatever their price. `fill_at_most[ticker]`: no order fills more shares than that. `route_seconds`: orders work only after that long.
    `flags[ticker]`: asset flags other than True."""

    supports_extended_hours = True

    def __init__(self, now, quote, buying_power=1e9, account_id="SIM"):
        self.now = now
        self.quote = quote
        self.buying_power = buying_power
        self.account_id = account_id
        self.orders = {}
        self.positions = defaultdict(int)
        self.cash = 0.0
        self.faults = defaultdict(deque)
        self.always = {}
        self.limits_fill = True
        self.fill_at_most = {}
        self.route_seconds = 0
        self.flags = defaultdict(dict)
        self.requests = []

    # --- what the engine calls --------------------------------------------------------

    def get_accounts(self):
        return self._answer("accounts", lambda: {"account_id": self.account_id, "buying_power": self.buying_power,
                                                 "cash": self.cash, "portfolio_value": self.buying_power})

    def get_stock_quote(self, symbols, feed=None):
        def answer():
            bid, ask = self.quote(symbols)
            return {"QuoteResponse": {"QuoteData": [{"All": {"bid": bid, "ask": ask}}]}}
        return self._answer("quote", answer)

    def asset_flags(self, ticker):
        return self._answer("flags", lambda: {"tradable": True, "shortable": True, "easy_to_borrow": True,
                                              **self.flags[ticker]})

    def place_stock_order(self, symbol, quantity, side, order_type, limit_price=None, time_in_force="DAY",
                          trade_action=None, client_order_id=None, extended_hours=False):
        if extended_hours and order_type != "LIMIT":
            raise Refusal(422, "extended_hours needs a limit order")
        return self._answer("place", lambda: self._place(symbol, int(quantity), side, order_type, limit_price,
                                                         client_order_id, extended_hours))

    def find_order(self, client_order_id):
        return self._answer("find", lambda: next(
            (self._as_answer(o) for o in self.orders.values() if o["client_order_id"] == client_order_id), None))

    def order_status(self, order_id):
        return self._answer("status", lambda: self._as_answer(self.orders[order_id]))

    def cancel_order(self, order_id):
        def cancel():
            if self.orders[order_id]["status"] in WORKING:
                self.orders[order_id]["status"] = "canceled"
            return {"order_id": order_id, "status": "cancelled"}
        return self._answer("cancel", cancel)

    def get_open_positions(self):
        return self._answer("positions", lambda: {t: {"qty": float(q)} for t, q in self.positions.items() if q})

    def get_filled_orders(self, symbol, limit=5):
        self._work_all()
        filled = [o for o in self.orders.values() if o["symbol"] == symbol and o["filled_qty"]
                  and o["filled_at"].date() == self.now().date()]
        return [{"order_id": o["order_id"], "filled_avg_price": o["filled_avg_price"], "filled_qty": float(o["filled_qty"]),
                 "side": o["side"].lower(), "filled_at": o["filled_at"]} for o in reversed(filled)]

    def _no_options(self, *args, **kwargs):
        raise NotImplementedError("the simulated broker trades stocks only")

    get_option_quote_by_occ = get_option_quotes_by_occ_batch = get_option_latest_trade_by_occ = _no_options
    get_options_contracts = place_option_order = _no_options

    # --- what a test does -----------------------------------------------------------------

    def trade_by_hand(self, ticker, shares, price):
        """The user buys (shares > 0) or sells at the broker's own site."""
        order = self._new_order(ticker, abs(shares), "BUY" if shares > 0 else "SELL", "MARKET", None, None, False)
        self._fill(order, abs(shares), price)

    def held(self):
        """What the broker holds, by ticker."""
        self._work_all()
        return {t: q for t, q in self.positions.items() if q}

    def working(self):
        self._work_all()
        return [o for o in self.orders.values() if o["status"] in WORKING]

    # --- inside ----------------------------------------------------------------------------

    def _answer(self, kind, act):
        self.requests.append(kind)
        fault = self.faults[kind].popleft() if self.faults[kind] else self.always.get(kind)
        if fault == DROP:
            raise ConnectionError(f"{kind} never arrived")
        if fault == REFUSE:
            raise Refusal(403, f"{kind} refused")
        self._work_all()
        answer = act()
        if fault == LOSE:
            raise ConnectionError(f"the answer to {kind} was lost")
        return answer

    def _place(self, ticker, shares, side, order_type, limit_price, client_order_id, extended_hours):
        if client_order_id is not None and any(o["client_order_id"] == client_order_id for o in self.orders.values()):
            raise Refusal(422, "client_order_id must be unique")
        held, sign = self.positions[ticker], 1 if side == "BUY" else -1
        if held * sign < 0:  # closing: only shares that are there, and that no other order holds
            out = sum(o["quantity"] - o["filled_qty"] for o in self.working() if o["symbol"] == ticker and o["side"] == side)
            if shares > abs(held) - out:
                raise OrderRefusedError(f"insufficient qty available for order (requested: {shares}, available: "
                                        f"{abs(held) - out})")
        else:
            flags = self.flags[ticker]
            if flags.get("tradable") is False or (side == "SELL" and flags.get("shortable") is False):
                raise OrderRefusedError(f"{ticker} cannot be traded that way")
            cost = shares * self.quote(ticker)[1]
            if cost > self.buying_power:
                raise InsufficientFundsError(json.dumps({"buying_power": f"{self.buying_power:.2f}", "code": 40310000,
                                                         "cost_basis": f"{cost:.2f}", "message": "insufficient buying power"}))
        order = self._new_order(ticker, shares, side, order_type, limit_price, client_order_id, extended_hours)
        placed = self._as_answer(order)
        self._work(order)
        return placed

    def _new_order(self, ticker, shares, side, order_type, limit_price, client_order_id, extended_hours):
        now, order_id = self.now(), f"sim-{len(self.orders) + 1}"
        order = {"order_id": order_id, "client_order_id": client_order_id, "symbol": ticker, "quantity": shares, "side": side,
                 "type": order_type.lower(), "status": "new", "limit_price": limit_price, "filled_qty": 0,
                 "filled_avg_price": None, "filled_at": None, "placed_at": now, "extended_hours": extended_hours,
                 "day": self._day_of(now, extended_hours)}
        self.orders[order_id] = order
        return order

    @staticmethod
    def _day_of(now, extended_hours):
        """The session a DAY order is good for."""
        day = now.date()
        while not is_trading_day(day) or (day == now.date()
                                          and now.time() >= (EXTENDED_TO if extended_hours else session_close(day))):
            day += timedelta(days=1)
        return day

    def _as_answer(self, order):
        routed = order["status"] not in WORKING or self.now() >= order["placed_at"] + timedelta(seconds=self.route_seconds)
        return {**{k: order[k] for k in ("order_id", "client_order_id", "symbol", "side", "type", "status", "limit_price",
                                         "filled_avg_price", "filled_at")},
                "quantity": float(order["quantity"]), "filled_qty": float(order["filled_qty"]),
                "submitted_at": order["placed_at"] if routed else None}

    def _work_all(self):
        for order in list(self.orders.values()):
            self._work(order)

    def _work(self, order):
        if order["status"] not in WORKING:
            return
        now, extended = self.now(), order["extended_hours"]
        opens, closes = (EXTENDED_FROM, EXTENDED_TO) if extended else (MARKET_OPEN, session_close(order["day"]))
        if now.date() > order["day"] or (now.date() == order["day"] and now.time() >= closes):
            order["status"] = "expired"
            return
        if now.date() < order["day"] or now.time() < opens or now < order["placed_at"] + timedelta(seconds=self.route_seconds):
            return
        bid, ask = self.quote(order["symbol"])
        price = ask if order["side"] == "BUY" else bid
        if order["type"] == "limit" and not (self.limits_fill and (
                order["limit_price"] >= price if order["side"] == "BUY" else order["limit_price"] <= price)):
            return
        shares = min(order["quantity"], self.fill_at_most.get(order["symbol"], order["quantity"])) - order["filled_qty"]
        if shares > 0:
            self._fill(order, shares, price)

    def _fill(self, order, shares, price):
        before = order["filled_qty"]
        order["filled_avg_price"] = (before * (order["filled_avg_price"] or 0) + shares * price) / (before + shares)
        order["filled_qty"] = before + shares
        order["filled_at"] = self.now()
        order["status"] = "filled" if order["filled_qty"] == order["quantity"] else "partially_filled"
        sign = 1 if order["side"] == "BUY" else -1
        self.positions[order["symbol"]] += sign * shares
        self.cash -= sign * shares * price
