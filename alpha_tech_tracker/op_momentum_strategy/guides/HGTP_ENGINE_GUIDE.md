# High-Growth Ticker Patterns Engine Guide

`--strategy high-growth-ticker-patterns` trades 13 intraday rules on 11 volatile stocks: at most 3 trades a day, each held
to the close (DELL's buy to 14:00) or stopped out. It runs in the shared `StrategyRunner`, on an Alpaca account of its own.

A **fourth slot** with rules and money of its own can be switched on next to them (below).

Why it is built this way, the backtest and the steps to live: `dev/active/HIGH_GROWTH_TICKER_PATTERNS_PLAN.md`. Where the
rules come from: `research/findings/ten_ticker_intraday_rules_dec_2026.md`.

**State (2026-12-24):** complete in replays, with mock fills and with a simulated broker. It has never traded a paper or
live account. The closing-auction exit isn't built (Alpaca has to allow those orders first); it closes with the timed exit.

## A day

| Time (ET) | What happens |
|---|---|
| Start | Checks (below), then ~70 sessions of split-adjusted 5-min bars from Alpaca. A ticker whose prior close is more than 1% off the official one is not traded today |
| 09:35, 09:45, 10:00, 10:30 | The rules of that time are decided once each ticker's bar is in (a missing bar is waited for up to 30 s, more than another minute later is too late). More signals than free slots: the best rank goes first |
| after each entry time | Additions: idle or backup money goes into open positions when the config's condition is met |
| 14:00 | A rule with an `exit` time closes its position once the bar that ends then is in, 30 s later without it, with an ordinary exit order |
| until 15:45 | A stop is a 5-min **close** beyond the stop price, then an exit order. No stop rests at the broker |
| 15:55 to 15:57:30 | Each position is closed once its bar that ends at 15:55 is in, at most 30 s later without it. Timed exit: a limit at the mid, from 15:56 at the bid (ask), from 15:57:30 a market order |
| 15:58:30 | Whatever is still open gets another market order |
| until 16:15 | Whatever the close left over: extended-hours limit orders, and an alert |

**No trades on half-days.** The engine runs and still sells what an earlier session left open.

**Skipped, with an alert or a line in the log:** a short under the short-sale restriction (down 10% from the prior close
today or yesterday), a prior close below $10, an open more than 45% away from the prior close (a split?), a stock that is
halted, not tradable, not shortable or not easy to borrow, a ticker in which the broker holds shares the engine didn't buy,
and everything while the pause file exists.

**A split** that Alpaca's history doesn't show yet: only the 45% rule catches it, because the official close it is compared
with is unadjusted too. A 5-for-4 split is a 20% gap and would pass. Look at the splits of the 11 tickers from time to time; on
such a day set the ticker's rules to `off`.

## Set up

1. **The book:** copy `monitor_configs/2027-01-04_hgtp.json` (the book of 2026-12-31 and the fourth slot, switched on; DELL is in the book and CRWD is not since 2026-12-26, BE has two new rules since 2026-12-30) to `logs/hgtp_engine_config.json` and edit it there. It isn't in
   git, so a `git pull` never collides with it. A wrong or unknown setting stops the start.
2. **The account** (not for mock): a section in `accounts.json` next to `config.json`, with the name the config has under
   `account`. Never in git.

   ```json
   {"hgtp_paper": {"broker": "alpaca", "live": false, "account_number": "...", "api_key": "...", "secret_key": "..."}}
   ```

3. **Data:** Alpaca's data keys (`config.json` or `ALPACA_API_KEY` / `ALPACA_SECRET_KEY`) for the history, and
   `--market-data-source` for today's bars. Orders also need a TradeStation session, for quotes of all exchanges.
4. With `local_ts_broadcast` the broadcaster's `--tickers` must have the 11 tickers and QQQ, with the fourth slot also SPCX, CRWD, FTNT and MPC. A ticker that is new to the book has to be
   added there, and the engine's own config replaced: neither comes with a `git pull`.

## Run it

```bash
source ~/.pyenv/versions/alpha_tech_tracker/bin/activate
export PYTHONPATH=/path/to/alpha_tech_tracker
E="python -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine"
H="--strategy high-growth-ticker-patterns"

$E run $H --mock-trade-execution --market-data-source tradestation --no-notify   # mock fills, foreground
$E start $H --market-data-source local_ts_broadcast                               # the config's account
$E status $H        # add --mock-trade-execution for the mock engine, here and for stop / restart
$E stop $H          # waits up to 4 minutes for a working order; open positions stay open
```

| Mode | How | Orders |
|---|---|---|
| Mock | `--mock-trade-execution` | none, no broker is asked; fills at the bar's close |
| Paper | the config's `account` is a paper account | Alpaca paper |
| Live | the account has `"live": true` **and** the command has `--live` | real money. Either without the other is refused |

| Flag | Meaning |
|---|---|
| `--hgtp-config FILE` | default `logs/hgtp_engine_config.json` |
| `--hgtp-capital`, `--hgtp-slots` | instead of the config's |
| `--account NAME` | instead of the config's account |
| `--no-notify` | no Telegram / SMS |

Every flag the engine doesn't use is refused.

**Checks before the start,** which also come before a `restart` stops the running engine: config, account number and paper / live
as the broker says, market data client, quotes, buying power (the capital less what is already invested; up to 10%
may be lacking). The broker is asked 6 times in a minute. A refusal is alerted.

**With positions still open in the state file** the engine starts even when quotes or buying power are lacking, only closes
them, and buys nothing.

**Restart** any time: positions, orders on their way and decisions are in the state file and are looked up at the broker.
Positions of an earlier session are sold at the open. An entry time that passed while the engine was down is not made up for.

**Sell by hand** any time: the engine notices, books the price when the broker has it, and doesn't sell again. Don't trade the
11 tickers in this account otherwise.

## The config

| Setting | Meaning |
|---|---|
| `account`, `capital`, `slots` | $ a trade = capital / slots, whole shares |
| `rules` | `ticker`, `rule`, `entry`, `side`, `stage` (the moving-average stage it needs: `up`, `down` or `all`), `params`, `stop_adr` (stop in average daily ranges; null = none), `exit` (a time like `14:00`; without it, the close), `rank`, `mode` |
| `mode` | `live`, `shadow` (logged, never traded) or `off`; for additions too |
| `additions` | `source` `idle` (slots nobody used today) or `backup` (`backup_capital` on top of the capital); `when`; `share` or `multiple`; `into` `all_open` or `just_opened` |
| `max_position` | the most one position may hold, in slots |
| `fourth_slot` | `mode` and `rules`, see below. Without it there is no fourth slot |
| `exit.mode` | `timed`; `moc` (closing auction) is refused until it is built |

As checked in: on two-trade days the third slot's money is split over the two; when the third trade
comes by 10:00, **every position opened at that same entry time is doubled** from backup money. That can be one, two or all
three: then $60,000 is in the market on $30,000 of capital, and a 20% fall in all three costs 40% of the capital. **For the live account set both `third_trade` additions to `shadow`** until you have decided
otherwise. The changes take effect at the next start.

## The fourth slot

One more trade at a time, next to the book's three slots, with as much money as each of them ($10,000 on top of the $30,000). Study: sections 18, 20–23 and 27 of
`research/findings/intra_day_stock_pattern_discovery_dec_2026.md` on the live branch.

**Switch it on or off** with `fourth_slot.mode` in the engine's config; it counts from the next start:

| `mode` | What happens |
|---|---|
| `live` | it trades (with mock fills in the mock engine) |
| `shadow` | its signals are logged, nothing is traded |
| `off` | nothing; its tickers aren't even read. The same as a config without `fourth_slot` |

The order of the rules in the config is their priority (they have no `rank`); each rule has a `mode` of its own too:

| | Rule | Entry | Sold |
|---|---|---|---|
| 1 | SPCX: closed below its open yesterday, opens above that close | 09:35 | 12:00 |
| 2 | CRWD: opens more than 0.5 ADR down, first bar up | 09:35 | close |
| 3 | FTNT: opens more than 0.25 ADR down | 09:35 | close |
| 4 | MPC: closed below its 8-day average, opens below that close | 09:35 | 14:00 |
| 5 | ALAB, APP, BE: uptrend, more than 0.3 ADR below the day's VWAP | 12:30 | close |

- **The book does the same with or without it.** The slot never holds up the book's entries, and the idle-money and doubling rules neither count its trades nor add to them.
- **One trade a ticker and day:** ALAB, APP or BE is not bought at 12:30 when the book has traded it that day.
- **When its trade is closed the slot is free again** for a rule with a later entry time (after SPCX's sale at 12:00, the 12:30 rules).
- **It can't be switched off or a rule taken out while it holds shares:** the start is refused until they are sold. A running engine goes on.
- The money checked at the start is $40,000 instead of $30,000 with the slot `live`. The stop rule counts its trades with the book's, still against 25% of $30,000.
- The report shows its P&L and rules apart. Replayed 2020 to 2026-12-18 at 15 bps: 692 trades, +$23,147, of it the 12:30 rules 91 trades, +$5,011.
- The 12:30 rules need the bars' volume. With `--feed iex` that is one small exchange's; use TradeStation or the broadcaster.

## Pause and review

- **Pause by hand:** `echo "why" > logs/hgtp_engine_pause`. No entries and no additions from then on; exits go on as usual.
  Delete the file to go on.
- **The stop rule** pauses the engine when the P&L falls 25% of the capital below its peak, or is below zero after 250 trades.
  The report works it out, and only with `--enforce` writes the pause file. The engine itself never does, so the report has
  to run every day.
- **After you have looked at it:** `hgtp_report.py --reviewed "what you decided"` removes the pause and starts the count again:
  only what is sold after that moment counts. **Also run it when you go from paper to live,** or paper results count for the live account.

## Every day

```bash
R="python alpha_tech_tracker/op_momentum_strategy/analysis_scripts/hgtp_report.py"      # --mock: the mock engine's files
$R --enforce --notify                                  # after the close
$R --recompute 2026-12-28 --broker                     # from 16:30 ET: Alpaca's bars and the broker's fills
$R --character                                         # once a month: do the tickers still move, do their gaps still fill
```

- **Rules:** $ per $10,000 put in, next to the backtest. `PAUSE <rule>?` when its last 30 trades (60 for BE, APP, CRWV,
  ASTS) are below what 95% of such samples of the backtest made, or its drawdown is twice the backtest's. It is your
  decision: nothing switches a rule off by itself, and one bad month says little.
- **Additions** stand apart, each by name. Shadow ones are valued at the exit of the position they would have joined.
- **Fills:** against the price the signal had. The backtest charges 15 bps a round trip.
- **Recompute:** which decisions were different on Alpaca's bars, and by how much the engine's bars missed the cutoff.
- A shadow **rule** has no P&L here (the engine has no exit for it); `hgtp_evaluate.py` shows it on the cached bars.

**Heartbeat,** from cron, says something only when the engine isn't running, hasn't prepared the day, or bars are missing:
`python -m alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.heartbeat [--mock]`.
It knows the engine by its PID file, which only `start` and `restart` write: one started with `run` counts as not running.

## Files

In `logs/`; the mock engine's start with `hgtp_engine_mock` instead of `hgtp_engine`:

| File | Contents |
|---|---|
| `hgtp_engine_config.json` | the book (one file, both engines) |
| `hgtp_engine_<date>.log` | log |
| `hgtp_engine_trades_<date>.csv` | a row for each fill; `order` = `add:<name>` for an addition, `by_hand`, `LATE_FILL`, `FAILED` |
| `hgtp_engine_decisions_<date>.csv` | a row for each rule at its entry time, also when it didn't fire: outcome, inputs, distance to the cutoff (negative = not reached), config ID, commit |
| `hgtp_engine_state.json`, `.pid` | state for restarts; the running engine |
| `hgtp_engine_pause` | the pause and its reason |
| `hgtp_engine_reviews.jsonl` | your reviews |

## Alerts that need you

| Alert | What to do |
|---|---|
| `CLOSE FAILED`, `STILL OPEN`, `BROKER NOT FLAT` | look at the account; close by hand what is still there after 16:15 |
| `ENTRY UNCONFIRMED` | the broker didn't say what became of an order; the engine keeps asking |
| `CLOSED BY HAND ... price unknown` | the report's P&L is short of that sale |
| `ENGINE ERROR` | the session goes on; read the log |
| `STOP RULE`, `PAUSED` | "Pause and review" above |

## Cron on EC2 (proposal; nothing is installed)

Times in ET, after the 03:30 pull and the broadcaster's restart. Mock first:

```
0 4 * * 1-5       cd $REPO && PYTHONPATH=$REPO $PY -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine restart --strategy high-growth-ticker-patterns --mock-trade-execution --market-data-source local_ts_broadcast --no-notify
20 9 * * 1-5      cd $REPO && PYTHONPATH=$REPO $PY -m alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.heartbeat --mock
41 9 * * 1-5      (the same)
15 10 * * 1-5     (the same)
30 16 * * 1-5     cd $REPO && PYTHONPATH=$REPO $PY alpha_tech_tracker/op_momentum_strategy/analysis_scripts/hgtp_report.py --mock --enforce --notify --recompute $(date +\%F)
```

For paper: without `--mock-trade-execution` and `--mock`, **without `--no-notify`** (it silences every alert, `CLOSE FAILED`
too), and `--broker` in the last line. Give each line a log file (`>> ... 2>&1`).

## Stages

1. Mock on EC2, about two weeks: every difference from the recompute explained.
2. Paper, $30,000, 4–6 weeks: engine and broker P&L agree, nothing left behind, and a short, a skip, a sale by hand, a late
   fill and a restart have each worked once.
3. Live with 1 share an order (`"max_shares": 1`), about two weeks.
4. Live with $10,000, then $30,000 once some 60 trades cost no more than the 15 bps of the backtest.

## Replay and evaluation

```bash
P=alpha_tech_tracker/op_momentum_strategy/analysis_scripts
python $P/hgtp_replay.py book --additions                                  # the backtest with the live settings
python $P/hgtp_replay.py run --broker sim --restart 09:35:03 10:00:04      # the engine day by day, compared with it
python $P/hgtp_replay.py run --logs-out /tmp/hgtp                          # also writes the engine's files ...
python $P/hgtp_report.py --mock --logs /tmp/hgtp --config logs/hgtp_engine_config.json --day 2026-12-18     # ... to try the report on
python $P/hgtp_evaluate.py --slots 5 --write-config new.json               # each rule again, a config with new ranks
```

They read the study's cached bars, which end on 2026-12-18.

## Code map

| File | Role |
|---|---|
| `high_growth_patterns/` | `strategy.py`, `rules.py`, `book.py` (slots, ranks), `trades.py` (stops), `config.py`, `journal.py` (decision log), `heartbeat.py` |
| `strategies/` | shared by strategies: `runner.py`, `base.py`, `additions.py`, `slots.py`, `daily_context.py` (values known before the open), `checks.py`, `exits.py`, `broker_side.py` (what the broker holds and did), `history.py` (Alpaca history), `sim_broker.py` (for replays and tests) |
| `cli/hgtp.py`, `cli/strategies.py`, `accounts.py` | start-up checks, files, accounts |

The fourth slot is in `strategy.py` (`_Part`) and `config.py`; its tests are in `test_hgtp_fourth_slot.py`.

Tests, in `tests/op_momentum_trade_engine/`: `test_hgtp_*.py`, `test_high_growth_patterns.py`, `test_strategy_runner*.py`,
`test_engine_history.py`, `test_daily_context.py`.
