"""A small test of the wave engine's orders at the TradeStation SIMULATOR, before the engine runs there: one share long and
one share short, entered together by the real `WaveStrategyRunner`, then a restart from its state file, then the exits.

  check   reads only: the account, its margin and shares, the quotes. Works any time
  run     places the orders, 09:45 to 15:30 ET on a trading day

The account is a section of accounts.json (`--account`); a live one is refused. Tickers no other engine of the account
trades: the test stops when it holds them already. Whatever the test leaves open is closed at the end. Files go to
logs/tradestation_order_test/.

  python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.tradestation_order_test check --account wave_sim
"""

import argparse
import json
import logging
import sys
import time
from datetime import datetime
from datetime import time as clock_time
from functools import partial
from pathlib import Path
from unittest import mock

import pandas as pd

from alpha_tech_tracker.op_momentum_strategy import config
from alpha_tech_tracker.op_momentum_strategy.accounts import account_client, account_id, load_account
from alpha_tech_tracker.op_momentum_strategy.models import _stock_bid_ask
from alpha_tech_tracker.op_momentum_strategy.order_executor import place_stock_order
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.intents import BAR_CLOSE, ENTER, EXIT, Intent
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import ET, is_trading_day
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.specs import build_setup_spec
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.trades import LiveTrade
from alpha_tech_tracker.op_momentum_strategy.wave_strategy_runner import WaveStrategyRunner

logger = logging.getLogger(__name__)
OUT_DIR = Path("logs/tradestation_order_test")
FIRST, LAST = clock_time(9, 45), clock_time(15, 30)
SHARES = 1
POSITIONS_SECONDS = 20


def _now():
    return datetime.now(ET)


def quote(client, ticker):
    return _stock_bid_ask(client.get_stock_quote(ticker))


def shares_held(client, tickers):
    held = client.get_open_positions()
    return {t: float(held.get(t, {}).get("qty") or 0) for t in tickers}


def wait_for_shares(client, expected):
    """The positions list can lag a fill: asked until it says what is expected."""
    deadline = time.monotonic() + POSITIONS_SECONDS
    while True:
        held = shares_held(client, expected)
        if held == expected or time.monotonic() > deadline:
            return held
        time.sleep(2)


def build_engine(client, account, tickers, prices, folder, notify=print):
    now = _now()
    runner = WaveStrategyRunner(
        {t: [build_setup_spec("drive long")] for t in tickers}, mock.Mock(), execution_client=client, mock=False,
        state_file=folder / "state.json", trades_dir=folder, notify=notify, now=_now, releases_loader=lambda t: [],
        daily_closes_loader=lambda t, s: {}, trend_daily_loader=lambda t, s: {}, short_setups=[], parallel_orders=True,
        file_prefix="tradestation_order_test", account=account_id(account))
    runner.sizer.compute_stock = lambda ticker, price, **_: (SHARES, price)
    first_bar = pd.DatetimeIndex([ET.localize(datetime.combine(now.date(), clock_time(9, 30)))])
    runner.strategy.start_session(now.date(), {
        t: pd.DataFrame({c: [prices[t]] for c in ("open", "high", "low", "close")}, index=first_bar) for t in tickers})
    runner._load_state()
    return runner


def trade_of(ticker, side, price):
    entry_time = ET.localize(datetime.combine(_now().date(), clock_time(9, 30)))
    return LiveTrade(ticker=ticker, setup="drive long" if side == 1 else "short drive", exit_mode="eod",
                     entry_time=entry_time, side=side, entry=price, stop=price * (1 - side * 0.05), risk=price * 0.05)


def send(engine, kind, trades, client):
    """All at once, as the engine does after a bar; returns when the order threads are done."""
    words = {(ENTER, 1): "BUY", (ENTER, -1): "SHORT", (EXIT, 1): "SELL", (EXIT, -1): "COVER"}
    for trade in trades:
        price, action = sum(quote(client, trade.ticker)) / 2, words[kind, trade.side]
        engine._on_intent(Intent(kind, f"{action} {trade.ticker}", action, trade, trade.ticker, trade.setup, price, BAR_CLOSE))
    started = time.monotonic()
    engine.drain_orders()
    return time.monotonic() - started


def close_left_over(client, tickers):
    """At most what the test can have bought or shorted, never more."""
    for ticker, qty in shares_held(client, tickers).items():
        if qty and abs(qty) <= SHARES:
            print(f"closing {ticker} {qty:+g} left by the test")
            place_stock_order(client, ticker, int(abs(qty)), "SELL_CLOSE" if qty > 0 else "BUY_COVER",
                              signal_price=sum(quote(client, ticker)) / 2)
        elif qty:
            print(f"NOT CLOSED: {ticker} {qty:+g} is more than the test traded, look at the account")


def check(client, tickers):
    """The reasons not to run; prints what it reads."""
    money = client.get_accounts()
    print(f"buying power read: {float(money.get('buying_power') or 0) > 1000}")
    problems = [] if float(money.get("buying_power") or 0) > 1000 else ["less than $1,000 of buying power"]
    for ticker in tickers:
        bid, ask = quote(client, ticker)
        print(f"{ticker}: {bid} / {ask}")
        if not 0 < bid <= ask or ask > bid * 1.01:
            problems.append(f"{ticker}: no usable quote")
    problems += [f"the account already holds {t} {q:+g}" for t, q in shares_held(client, tickers).items() if q]
    return problems


def run(client, account, long_ticker, short_ticker, folder):
    """The steps, each {name: passed}."""
    tickers = (long_ticker, short_ticker)
    prices = {t: float(sum(quote(client, t)) / 2) for t in tickers}
    trades = [trade_of(long_ticker, 1, prices[long_ticker]), trade_of(short_ticker, -1, prices[short_ticker])]
    steps = {}
    try:
        engine = build_engine(client, account, tickers, prices, folder)
        print(f"entries took {send(engine, ENTER, trades, client):.1f} s")
        expected = {long_ticker: float(SHARES), short_ticker: -float(SHARES)}
        steps["both entries filled and in the engine's books"] = len(engine.open_positions()) == 2
        steps["the broker shows one share long, one short"] = wait_for_shares(client, expected) == expected
        engine.finish(session_over=False)
        again = build_engine(client, account, tickers, prices, folder)
        steps["a restart takes both positions over"] = len(again.open_positions()) == 2
        again._check_broker_flat("after the restart")
        steps["the restarted engine agrees with the broker"] = again.not_ours == {}
        print(f"exits took {send(again, EXIT, trades, client):.1f} s")
        again._settle_pending_exits()
        closed = list(again.positions.values())
        steps["both exits filled with a price"] = len(closed) == 2 and all(
            p.is_closed and not p.close_order_failed and p.exit_fill_price for p in closed)
        flat = dict.fromkeys(tickers, 0.0)
        steps["the broker is flat"] = wait_for_shares(client, flat) == flat
        for pos in closed:
            print(f"{pos.ticker} x{pos.shares}: in {pos.entry_fill_price}, out {pos.exit_fill_price}, P&L {again._pnl(pos, pos.exit_fill_price)}")
            fills = client.get_filled_orders(pos.ticker, limit=2)
            steps[f"{pos.ticker}: the broker lists both fills"] = {f["side"].lower() for f in fills} == {"buy", "sell"}
    finally:
        close_left_over(client, tickers)
        (folder / "orders.json").write_text(json.dumps(
            [o for o in client.fetch_orders("orders").get("Orders", [])
             if any(leg.get("Symbol") in tickers for leg in o.get("Legs", []))], indent=1))
    return steps


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("check", "run"))
    parser.add_argument("--account", required=True)
    parser.add_argument("--accounts-file")
    parser.add_argument("--config", default=config._CONFIG_FILE, help="config.json with the TradeStation login")
    parser.add_argument("--long", default="KO")
    parser.add_argument("--short", default="PFE")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    account = load_account(args.account, args.accounts_file)
    if account.broker != "tradestation" or account.live:
        sys.exit(f"{args.account}: this test only runs at the TradeStation simulator")
    now = _now()
    if args.step == "run" and not (is_trading_day(now.date()) and FIRST <= now.time() <= LAST):
        sys.exit(f"run it from {FIRST:%H:%M} to {LAST:%H:%M} ET on a trading day")
    config._load_config(args.config)
    # a refreshed token goes back to the file it came from
    config._save_tradestation_session_tokens = partial(config._save_tradestation_session_tokens, config_file=args.config)
    client = account_client(account)
    problems = check(client, (args.long, args.short))
    if problems or args.step == "check":
        print("\n".join(problems) or "ready")
        return 1 if problems else 0
    folder = OUT_DIR / f"{now:%Y%m%d_%H%M%S}"
    folder.mkdir(parents=True)
    steps = run(client, account, args.long, args.short, folder)
    for name, passed in steps.items():
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
    return 0 if len(steps) == 8 and all(steps.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
