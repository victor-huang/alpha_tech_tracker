"""C0 of the overnight plan (dev/active/WAVE_ENGINE_OVERNIGHT_PLAN.md): a small test of the engine's overnight
orders before `--overnight-holds` goes on the paper cron.

  buy     ~15:50 ET: buy --shares of each ticker with the engine's overnight entry (limit orders, no market order)
  sell    the next morning: wait for 09:30:00 ET, then sell what the test bought with the engine's overnight exit
          (limit orders, then a market order)
  report  each order at the broker (created / routed / filled times, limit, fill) and each fill against the quote at
          placement, the 15:59 1-min close (buy) and the 09:30 1-min open (sell), from SIP bars

Rows go to logs/overnight_fill_test/fills.csv. The sell never sells more than the test bought and the broker holds.
Runs on the Alpaca paper account; `--live` places REAL orders on the live account and keeps its rows apart in
fills_live.csv, so neither account's sell touches what the other bought.

  python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.overnight_fill_test buy --tickers ORCL AMD
  python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.overnight_fill_test sell
  python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.overnight_fill_test report
  python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.overnight_fill_test buy --live --tickers TSLA --shares 2
"""

import argparse
import csv
import logging
import time
from datetime import datetime, timedelta
from pathlib import Path

from alpaca.data.enums import DataFeed
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.trading.enums import QueryOrderStatus
from alpaca.trading.requests import GetOrdersRequest

from alpha_tech_tracker.op_momentum_strategy.cli.clients import _build_sip_quote_client
from alpha_tech_tracker.op_momentum_strategy.config import _load_config, build_execution_client
from alpha_tech_tracker.op_momentum_strategy.models import _stock_bid_ask
from alpha_tech_tracker.op_momentum_strategy.order_executor import place_stock_order
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import ET, MARKET_OPEN

logger = logging.getLogger(__name__)

DEFAULT_TICKERS = ("ORCL", "AMD")  # a NYSE and a Nasdaq ticker the paper engine does not trade
LIMIT_ATTEMPTS = 2  # the engine's --overnight-limit-attempts default
OUT_DIR = Path("logs/overnight_fill_test")
FILLS_CSV = OUT_DIR / "fills.csv"
LIVE_FILLS_CSV = OUT_DIR / "fills_live.csv"
COLUMNS = ["time", "ticker", "action", "shares", "bid", "ask", "mid", "filled_qty", "avg_fill_price", "order_id",
           "still_working", "seconds"]


def _now():
    return datetime.now(ET)


def _quote(client, ticker):
    """(bid, ask, last): TradeStation's SIP quote when the client has it (as the engine runs), else Alpaca IEX's,
    which has no last trade."""
    try:
        raw = client.get_stock_quote(ticker)
        bid, ask = _stock_bid_ask(raw)
        last = raw["QuoteResponse"]["QuoteData"][0]["All"].get("last")
        return bid, ask, float(last) if last else None
    except Exception:
        logger.warning("quote failed for %s", ticker, exc_info=True)
        return None, None, None


def _write_row(row, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    is_new = not path.exists()
    with path.open("a", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, extrasaction="ignore")
        if is_new:
            writer.writeheader()
        writer.writerow(row)


def read_rows(path):
    if not path.exists():
        return []
    with path.open() as handle:
        return list(csv.DictReader(handle))


def trade(client, ticker, shares, action, path, now=_now):
    """One order sequence the way the engine's overnight entry (BUY_OPEN, no market order) or exit (SELL_CLOSE,
    market order last) sends it; the row is written whatever filled. The SIP last trade stands in for the engine's
    signal price (the latest 5-min bar close from the TradeStation stream)."""
    bid, ask, last = _quote(client, ticker)
    mid = (bid + ask) / 2 if bid and ask else None
    signal_price = last or mid
    started = now()
    market_fallback = action == "SELL_CLOSE"
    try:
        result = place_stock_order(client, ticker, shares, action, signal_price=signal_price,
                                   limit_attempts=LIMIT_ATTEMPTS, market_fallback=market_fallback)
    except Exception:
        logger.exception("%s %s failed", action, ticker)
        result = {}
    row = {"time": started.isoformat(timespec="seconds"), "ticker": ticker, "action": action, "shares": shares,
           "bid": bid, "ask": ask, "mid": mid, "signal_price": signal_price,
           "filled_qty": int(result.get("total_filled_qty") or 0),
           "avg_fill_price": result.get("avg_fill_price"), "order_id": result.get("order_id"),
           "still_working": bool(result.get("still_working")),
           "seconds": round((now() - started).total_seconds(), 1)}
    _write_row(row, path)
    logger.info("C0 %s", row)
    return row


def bought_shares(rows):
    """Shares bought and not yet sold by the test, by ticker."""
    held = {}
    for row in rows:
        qty = int(row["filled_qty"] or 0)
        held[row["ticker"]] = held.get(row["ticker"], 0) + (qty if row["action"] == "BUY_OPEN" else -qty)
    return {ticker: qty for ticker, qty in held.items() if qty > 0}


def run_buy(client, tickers, shares, path):
    held = client.get_open_positions()
    for ticker in tickers:
        if float(held.get(ticker, {}).get("qty") or 0):
            logger.error("C0 buy skipped for %s: the account already holds it", ticker)
            continue
        trade(client, ticker, shares, "BUY_OPEN", path)


def wait_for_open(now=_now, sleep=time.sleep):
    opening = ET.localize(datetime.combine(now().date(), MARKET_OPEN))
    wait = (opening - now()).total_seconds()
    if wait > 0:
        logger.info("C0 waiting %.0f s for the open", wait)
        sleep(wait)


def run_sell(client, path):
    to_sell = bought_shares(read_rows(path))
    if not to_sell:
        logger.info("C0 nothing to sell")
        return
    wait_for_open()
    held = client.get_open_positions()
    for ticker, qty in sorted(to_sell.items()):
        shares = min(qty, int(float(held.get(ticker, {}).get("qty") or 0)))
        if shares < 1:
            logger.error("C0 sell skipped for %s: the broker holds none", ticker)
            continue
        trade(client, ticker, shares, "SELL_CLOSE", path)


def _one_minute_bar(client, ticker, at):
    request = StockBarsRequest(symbol_or_symbols=ticker, timeframe=TimeFrame.Minute, start=at,
                               end=at + timedelta(minutes=1), feed=DataFeed.SIP)
    bars = client._stock_data_client.get_stock_bars(request).data.get(ticker, [])
    return bars[0] if bars else None


def _orders(client, ticker, start, end):
    request = GetOrdersRequest(status=QueryOrderStatus.ALL, symbols=[ticker], after=start, until=end, limit=100)
    return sorted(client._trading_client.get_orders(request), key=lambda order: order.created_at)


def _seconds(later, earlier):
    return f"{(later - earlier).total_seconds():.1f}s" if later and earlier else "-"


def _fmt(value):
    return f"{float(value):.2f}" if value not in (None, "") else "-"


def run_report(client, path):
    for row in read_rows(path):
        started = datetime.fromisoformat(row["time"])
        buy = row["action"] == "BUY_OPEN"
        reference_time = (started.replace(hour=15, minute=59, second=0) if buy
                          else ET.localize(datetime.combine(started.date(), MARKET_OPEN)))
        bar = _one_minute_bar(client, row["ticker"], reference_time)
        reference = (bar.close if buy else bar.open) if bar else None
        fill = float(row["avg_fill_price"]) if row["avg_fill_price"] else None
        side = 1 if buy else -1
        print(f"\n{row['time']} {row['action']} {row['ticker']} x{row['shares']}: filled {row['filled_qty']} @ "
              f"{_fmt(fill)} in {row['seconds']} s; bid {_fmt(row['bid'])} ask {_fmt(row['ask'])} "
              f"mid {_fmt(row['mid'])}" + (" | STILL WORKING" if row["still_working"] == "True" else ""))
        if fill is not None:
            label = "15:59 close" if buy else "09:30 open"
            vs_mid = f"{side * (fill - float(row['mid'])):+.3f}" if row["mid"] else "-"
            vs_ref = f"{side * (fill - reference):+.3f}" if reference is not None else "-"
            print(f"  cost per share (+ = paid more / got less): vs mid {vs_mid}, vs the {label} "
                  f"{_fmt(reference)} {vs_ref}")
        for order in _orders(client, row["ticker"], started - timedelta(seconds=5), started + timedelta(minutes=5)):
            print(f"  {order.created_at.astimezone(ET):%H:%M:%S} {order.side.value} {order.type.value} "
                  f"limit {_fmt(order.limit_price)} {order.status.value}: routed +"
                  f"{_seconds(order.submitted_at, order.created_at)}, filled +"
                  f"{_seconds(order.filled_at, order.created_at)}, {order.filled_qty or 0} @ "
                  f"{_fmt(order.filled_avg_price)}")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    buy = sub.add_parser("buy")
    buy.add_argument("--tickers", nargs="+", default=list(DEFAULT_TICKERS))
    buy.add_argument("--shares", type=int, default=1)
    for command in (buy, sub.add_parser("sell"), sub.add_parser("report")):
        command.add_argument("--live", action="store_true", help="the live Alpaca account: REAL orders")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s — %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(OUT_DIR / "overnight_fill_test.log")])
    _load_config()
    sip_quote_client = _build_sip_quote_client(argparse.Namespace(feed="iex"))
    if sip_quote_client is None:
        logger.warning("C0: no TradeStation SIP quote client; quotes come from Alpaca IEX")
    path = LIVE_FILLS_CSV if args.live else FILLS_CSV
    logger.info("C0 %s on the %s account", args.command, "LIVE" if args.live else "paper")
    client = build_execution_client(is_paper=not args.live, broker="alpaca", sip_quote_client=sip_quote_client)
    if args.command == "buy":
        run_buy(client, args.tickers, args.shares, path)
    elif args.command == "sell":
        run_sell(client, path)
    else:
        run_report(client, path)


if __name__ == "__main__":
    main()
