"""Which quote source prices the limit orders, by how the caller and the client are set up? Stubs only."""
import logging
from types import SimpleNamespace
from unittest.mock import patch

from alpaca.data.enums import DataFeed

from alpha_tech_tracker.op_momentum_strategy import order_executor
from alpha_tech_tracker.op_momentum_strategy.cli.args import parse_args
from alpha_tech_tracker.op_momentum_strategy.cli.clients import _build_sip_quote_client
from alpha_tech_tracker.trade_api.alpaca_client.client import AlpacaAPIClient

logging.disable(logging.CRITICAL)


def q(bid, ask):
    return {"QuoteResponse": {"QuoteData": [{"All": {"bid": bid, "ask": ask}}]}}


def client(with_ts):
    from concurrent.futures import ThreadPoolExecutor
    c = AlpacaAPIClient.__new__(AlpacaAPIClient)
    c._quote_executor = ThreadPoolExecutor(max_workers=2)
    c.feeds, c.limits = [], []
    c._fetch_alpaca_quote = lambda symbols, feed: (c.feeds.append(feed.value), {symbols[0]: q(196.0, 201.0) if feed == DataFeed.IEX else q(199.9, 200.1)})[1]
    c._sip_quote_client = SimpleNamespace(get_stock_quote=lambda s: q(199.9, 200.1)) if with_ts else None
    c.place_stock_order = lambda **kw: (c.limits.append(kw.get("limit_price")), {"order_id": "1", "submitted_at": "t"})[1]
    c.order_status = lambda oid: {"status": "filled", "filled_qty": 10, "filled_avg_price": 200.0, "submitted_at": "t"}
    return c


for label, ts, kw in (("wave runner's call, --feed iex (TradeStation quotes on)", True, {}),
                      ("wave runner's call, --feed left at its default (sip)", False, {}),
                      ("opening-range engine's call, --feed sip", False, {"feed": DataFeed.SIP})):
    c = client(ts)
    with patch.object(order_executor.time, "sleep"):
        order_executor.place_stock_order(c, "ALAB", 10, "BUY_OPEN", signal_price=200.0, **kw)
    print(f"{label:58s} Alpaca feed asked: {c.feeds[0]:4s} first limit {c.limits[0]}")
print("TradeStation quote client built without --feed iex:", _build_sip_quote_client(parse_args(["run", "--strategy", "wave-setups"])))
