# Wave Strategy Engine Guide

The wave strategy engine trades the wave setup monitor's signals with stock orders. It is the trade engine run with
`--strategy wave-setups`: the same strategy code as the monitor (`wave_strategy/strategy.py`, `WaveSetupStrategy`)
decides every entry and exit, and `wave_strategy_runner.py` (`WaveStrategyRunner`) turns those decisions into
positions and orders. **Intraday by default:** overnight setups in the config are traded only with
`--overnight-holds` (see "Overnight holds"); otherwise they are logged and never traded.

The monitor keeps running on its own (own process, state and alert CSV); the engine reads the same config and takes
the same flags, so a mock day of the engine matches the monitor's alert CSV one to one.

How it was built and verified: `dev/active/WAVE_STRATEGY_TRADE_ENGINE_PLAN.md` (steps A0–B3). The setups, alerts,
shorts and trend filters themselves are described in `guides/WAVE_SETUP_MONITOR_GUIDE.md`.

## Quick start

```bash
source ~/.pyenv/versions/alpha_tech_tracker/bin/activate
export PYTHONPATH=/Users/victorhuang/work/alpha_tech_tracker
E="python -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine"

# Mock (no orders, no broker client), the prod monitor's flags, foreground
$E run --strategy wave-setups --mock-trade-execution --market-data-source tradestation \
  --short-setups drive --short-gate qqq-ma50-down10 --trend-filters overnight

# Same as a daemon; status / stop / restart take --strategy wave-setups too (its own PID file)
$E start --strategy wave-setups --mock-trade-execution --market-data-source tradestation \
  --short-setups drive --short-gate qqq-ma50-down10 --trend-filters overnight
$E status --strategy wave-setups
$E stop --strategy wave-setups
```

Without `--strategy` (or with `--strategy or`) the trade engine runs the opening-range options/stock strategy exactly
as before; the two can run side by side.

## Modes

| Mode | Flags | Orders | Fills recorded |
|---|---|---|---|
| Mock | `--mock-trade-execution` | none; no broker client is built | the strategy's own prices (signal bar close, stop, target, last close), so they match the monitor's alerts |
| Paper | no `--live`; `--execution-broker alpaca` | `order_executor.place_stock_order` through `--execution-broker`, as the OR engine | broker fill on the position; the strategy keeps its reference prices for its decisions |
| Live | `--live` | as paper, live account | as paper |

A paper Alpaca client uses the `alpaca_paper` keys of `config.json` (the `alpaca` keys belong to the live account;
without an `alpaca_paper` section it falls back to `ALPACA_API_KEY` / `ALPACA_SECRET_KEY`):

```json
"alpaca_paper": {"api_key": "PK...", "secret_key": "..."}
```

Add `--feed iex` with Alpaca: order quotes come from Alpaca's IEX feed, checked against TradeStation's SIP quote.

Roll out in that order: mock beside the monitor for about a week (compare daily, below), then Alpaca paper, then live.

## Options

The engine takes the monitor's flag names and defaults (except `--workers`):

| Flag | Default | Meaning |
|---|---|---|
| `--strategy wave-setups` | `or` | Run the wave strategy instead of the OR engine |
| `--wave-config` | `logs/wave_setup_monitor_config.json` | Tickers and setups (the monitor's config file) |
| `--wave-balance` | 20000 | Capital the engine trades with |
| `--wave-slots` | 10 | Most positions open at once; each trade gets balance / slots ($2,000) |
| `--drive-long-gate` | off | `always`: every opening drive long takes `--drive-long-slots` slots; `picks`: only on days the config's tickers' drive long made money over the last `--drive-long-gate-sessions` sessions (Finding 49) |
| `--drive-long-gate-sessions` | 21 | Sessions the `picks` gate sums |
| `--drive-long-slots` | 2 | Slots a drive long takes on a gate-on day |
| `--qqq-sleeve` | off | `overnight`: buy QQQ with the cash free at the close decision while QQQ trends up, sell from the next open (Finding 50; margin account) |
| `--wave-max-overfill` | 0.15 | Round a trade to the nearest whole share when that costs at most this much over its slot (0 = always round down) |
| `--wave-serial-orders` | off | Live orders one at a time in the bar's thread (the behaviour before 2026-12-19) instead of one order thread per ticker |
| `--wave-state-file` | `logs/wave_strategy_engine_state.json` | State for restarts and the overnight holds |
| `--workers` | 0 | Setup evaluations inline (0) or in a process pool of N |
| `--close-decision-bar` | 15:45 | Bar after which open trades get the close decision |
| `--short-setups`, `--no-short-setups`, `--short-gate`, `--short-tickers` | monitor's | Down-market shorts (the overnight short only with `--overnight-holds`) |
| `--overnight-short-gate` | `--short-gate` | Gate for the overnight short (monitor's flag) |
| `--no-drive-short-reentry` | off | No re-entry after a drive short's stop-out (Finding 48; prod since 2026-12-02) |
| `--drive-trail`, `--drive-reentry` | off | Drive long options |
| `--trend-filters` | none | Daily trend filters (`overnight` applies with `--overnight-holds`) |
| `--overnight-holds` | off | Trade the overnight setups (buy at the close decision, sell from the next open) |
| `--overnight-limit-attempts` | 2 | Limit orders per overnight buy / sell: the first at the mid, the rest at the ask / bid |
| `--market-data-source` | as the OR engine | `tradestation`, `local_ts_broadcast` (needs the bar broadcaster), ... |
| `--no-notify` | off | No Telegram / SMS |

`--replay-*` flags are refused with `--strategy wave-setups`; replay with `wave_monitor_replay.py run --engine`
(below).

## How it trades

- **Entries:** each BUY / SHORT intent of an intraday setup. Shares = $balance / slots ÷ price
  (`PositionSizer.compute_stock`), rounded to the nearest whole share when that costs at most `--wave-max-overfill`
  (15%) over the slot, else rounded down: a $1,000 slot buys 3 × $378 ($1,134) instead of 2 ($756), and 1 × $1,075
  instead of skipping it; a $1,200 stock is still skipped. Over-filling needs a free balance of a slot + 15%, so the
  open positions never cost more than the balance; with most slots full an over-filled trade can leave the last slot
  short of the balance (peak use was 8 of 10 slots in the replays). Skipped (logged `WAVE skipped (...)`) when every slot is taken, when the balance
  less the open positions' cost is below one slot, or when the broker's buying power is short.
- **Exits:** the strategy's SELL / COVER intents (stop, target, give-back, close decision) close the position through
  `PositionMonitor._close_position`; the OR engine's own exit rules (hard stop arming, trailing MA, re-entry watchers)
  never run on these positions. `RAISE STOP` intents (`--drive-trail`) move the position's stop.
- **End of session:** anything still open is closed at its last close (`end_of_day`).
- **Failed close orders** are retried on the ticker's next 3 bars, then a system alert asks for a manual close; 3
  minutes before the close a last market order is tried whatever the count. Nothing is sent after that (an order sent
  after the close fills at the next open, unseen): a close still failed is alerted for a manual close. A close that
  sold only part of the shares counts as failed (the retry sells what the broker still holds), unless an order is
  still working (`PARTIAL CLOSE ... still working`). An exit's market order is never cancelled: the ticker's next
  bars (and the end of the session) check it at the broker; once filled, a `LATE_FILL` row records the exit price over
  all the exit's fills (`LATE FILL` notice), one that ended short of the shares becomes a failed close, and one still
  working after the session is alerted (`EXIT STILL WORKING`).
- **Fills:** an entry tracks the shares the broker filled and its average fill price over the escalation's orders.
  A cancelled step of the fill escalation is waited on (up to 30 s) until Alpaca has finished it (it can still fill,
  and it holds its shares), so the next step never doubles the position. At the open and around the close Alpaca
  paper routes orders 2-20 s after they are placed (2026-12-07: every 09:35 drive long was lost to it), so each
  step's fill wait starts once the order is routed, and an entry's market order has 30 s to fill. A limit-only order (the overnight buy, the sleeve) never
  falls back to a market order, not even when the quote fails. Before the open and after the close the engine checks the broker holds none of
  its tickers beyond the closes it knows failed, and alerts `BROKER NOT FLAT` otherwise.
- **Order threads (live):** each ticker's entry and exit orders go out on that ticker's own order thread, so one
  ticker's fill escalation (10 s to 2.5 min on paper) does not hold up the other tickers' entries or exits (until
  2026-12-19 the 09:35 entries went out one after another, the last up to 4 min late). A ticker's orders stay in
  order, so an exit waits for its entry. An entry's slots and cost are reserved when it is decided and released when
  its order returns, so parallel entries never take more slots or balance than there are. The end of the session (and
  a stop) waits for the working orders first. Failed-close retries, the overnight holds' sale and the sleeve still go
  out in the bar's / tick's thread. Mock runs everything in the bar's thread (replay parity unchanged);
  `--wave-serial-orders` turns the order threads off.
- **Errors:** live, an unexpected error in a bar or a tick is logged and alerted once per place (`ENGINE ERROR in
  ...`) and the session goes on, so the open positions are still managed and closed; mock raises it.
- **Notifications** start with `[wave engine]`; mock order messages with `[SIMULATE]`. One summary at the close
  (trades closed, $ total).

## Files

All under `logs/` of the checkout it runs from (`cli/daemon._LOG_DIR`):

| File | Contents |
|---|---|
| `wave_strategy_engine_<date>.log` | Log: 5-min bars, `WAVE ...` decisions and skips, `SYSTEM ...` messages, errors |
| `wave_strategy_engine_trades_<date>.csv` | One row per order: time, ticker, setup, action, price (the fill; the strategy's price in mock), shares, order, pnl, signal_price (the strategy's price, which the monitor alerts) |
| `wave_strategy_engine_state.json` | Strategy state, open positions, failed closes (same session only) |
| `wave_strategy_engine.pid` | PID of the daemon (unless `--pid-file` is given) |

Follow the day with `tail -f logs/wave_strategy_engine_$(date +%F).log | grep -E "WAVE|SYSTEM|ERROR"`.

## Restarts

`stop` / `restart` / SIGTERM / a crash during the session only save the state: open positions stay open, and a restart
the same session restores them and keeps managing their exits. Positions left open by an earlier session are not
restored; the engine alerts them ("check the broker"), except the overnight holds with `--overnight-holds`. A market holiday logs "Market closed today" and exits.

## EC2

The engine ran in mock mode beside the monitor from 2026-11-20 to 2026-12-02 (every session checked matched the
monitor). Since 2026-12-02 it trades the Alpaca paper account with $10,000 (10 slots of $1,000; $80,000 for the first minutes of 12-02), from the crontab at
04:00 ET weekdays, after the 03:30 ET `trade_engines.sh restart` pulls the code and restarts the bar broadcaster:

```
0 4 * * 1-5 cd /home/ec2-user/alpha_tech_tracker && PYTHONPATH=/home/ec2-user/alpha_tech_tracker \
  /home/ec2-user/.pyenv/versions/alpha_tech_tracker/bin/python -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine \
  restart --strategy wave-setups --execution-broker alpaca --feed iex --wave-balance 10000 --no-notify \
  --market-data-source local_ts_broadcast --workers 0 \
  --short-setups drive --short-gate qqq-ma50-down10 --no-drive-short-reentry --trend-filters overnight >> /home/ec2-user/wave_strategy_engine_cron.log 2>&1
```

The mock line had `--mock-trade-execution` in place of `--execution-broker alpaca --feed iex --wave-balance 10000`.
No other engine uses the paper account (the stock engine trades the live Alpaca account).

It reads bars from the local broadcaster (no extra TradeStation streams); the broadcast client reconnects by itself
when the broadcaster restarts. Keep its flags in step with the monitor's crontab line.

**Daily check** (on the node, after the close): the engine should have traded every intraday entry / exit the monitor
alerted, at the same prices, except entries it skipped for slots or balance (see `WAVE skipped` in its log). On paper
parity matches on `signal_price`; `price` minus `signal_price` is the fill slippage. Retry rows (`order` RETRY) are
skipped; the FAILED row before them stands for the exit. `LATE_FILL` rows are skipped too: the exit row before them
stands for the exit, the `LATE_FILL` row has its real price.

```bash
cd ~/alpha_tech_tracker && D=$(mktemp -d) && day=$(date +%F)
cp logs/wave_setup_alerts_$day.csv logs/wave_strategy_engine_trades_$day.csv $D/
PYTHONPATH=$PWD ~/.pyenv/versions/alpha_tech_tracker/bin/python -m \
  alpha_tech_tracker.op_momentum_strategy.analysis_scripts.wave_monitor_replay parity $D $D
```

## Replay and parity

`analysis_scripts/wave_monitor_replay.py` replays recorded sessions through the monitor or, with `--engine`, through
the runner (mock fills), and `parity` checks the engine traded every intraday entry / exit the monitor alerted
(`run --engine --overnight-holds` and `parity --overnight` add the overnight holds):

```bash
B=alpha_tech_tracker/op_momentum_strategy/backtest_result/wave_strategy_refactor_baseline
M="python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.wave_monitor_replay"
OUT=$(mktemp -d)
$M run --bundle $B/bundle --out $OUT/prod -- --short-setups drive --short-gate qqq-ma50-down10 --trend-filters overnight
$M run --engine --bundle $B/bundle --out $OUT/engine -- --short-setups drive --short-gate qqq-ma50-down10 \
  --trend-filters overnight
$M parity $OUT/prod $OUT/engine
```

A new bundle (`$M fetch --config ... --start ... --end ... --bundle DIR`) has no cached evaluations: run
`$M warm --bundle DIR --workers 14` first (parallel; ~8 min per session single-process otherwise). An engine run
prints `engine P&L: plan $..., qqq sleeve $...`; `run --engine --qqq-sleeve overnight` needs QQQ's 5-min and daily
bars in the bundle (`fetch` adds QQQ by default), and `parity` leaves the sleeve's rows out.

On the 2026-11-02..11 baseline every monitor entry / exit was traded (prod flags 140 / 140 rows; all options on,
with two mid-session restarts, 142 / 142 since the monitor's restart fix of 2026-12-09). With overnight holds
(2026-12-05, again 2026-12-09): without the trend filter (so the holds fire) 222 / 222 rows, 44 holds bought and 38
sold (6 still held after the last session).

## Differences from the monitor

- **Overnight orders:** the monitor alerts MOC / MOO; the engine (`--overnight-holds`) uses limit orders at the close
  decision (~15:50) and from 09:30. Without the flag overnight setups are logged `WAVE not traded (overnight)`.
- **Capital limits:** the monitor alerts every signal; the engine skips entries when the slots or the balance are used.
- **Restarts:** a mid-session stop of either only saves the state; the restart restores the open trades (positions)
  and alerts (trades) their exits.
- **Live fills:** in paper / live the broker's fill goes on the position and the trades CSV, while the strategy keeps
  deciding on its reference prices, so P&L differs from the monitor's by the slippage.

## Drive long slots (`--drive-long-gate`)

Finding 49 / recommendation 43: on gate-on days each opening drive long (the `drive long` setup's 09:35 entry, not
its re-entry) takes `--drive-long-slots` slots (default 2), so $4,000 on $20k / 10 slots; every other trade keeps
one slot.

- **Gate `picks`:** before the open, the config's tickers (the monthly picks; not the short tickers or tickers only
  carried for a hold) sum their drive long net % over the last 21 completed sessions: the setup report's drive long
  (first green bar, stop at its low, held to the close, 5 bps cost), from 45 calendar days of 5-min history (more for a longer lookback). Above
  zero = on. Alert: `drive long 2 slots: ON (picks MSTR HPE MPC VLO KLAC, 21 sessions +17.54%)`. No history → off.
  A restart in the session reuses the saved decision.
- **Slots:** a 2-slot position counts as 2 of `--wave-slots`; a drive long takes the free slots up to its size as
  far as the free balance covers them (one if only one is free) and is skipped below one. The trades CSV has a
  `slots` column on entries.
- **Check (2026-12-06):** the gate's sums equal a setup report's drive long `eod` net % to the cent on 2026-11-02..11
  (the baseline tickers) and 2026-11-24..12-07 (the December picks), all on. Mock replay of the baseline with
  `--drive-long-gate picks`: 18 drive longs at 2 slots, +$1,047 against +$580; on 11-03 the five drive longs filled
  the 10 slots and the SNPS drive short and an MRNA pullback were skipped (the 6 parity differences), the other
  sessions match the monitor.

## Overnight holds

With `--overnight-holds` the engine trades the config's overnight setups (and the overnight short when it is in
`--short-setups`), as the monitor alerts them:

- **Buy** at the close decision (~15:50, after the 15:45 bar): `--overnight-limit-attempts` limit orders (default 2),
  the first at the mid, the rest at the ask. No market order: an unfilled buy is not held (`ENTRY FAILED ...
  nothing filled`). Slots and balance as for the intraday trades. CSV order `close_limit`.
- **Hold:** `finish()` keeps it open; the state file carries it to the next session, and the next process restores
  it. Tickers with a hold are streamed even when the new month's config dropped them.
- **Sell** from the first tick after 09:30 (the 09:25 alert only logs): the same limit orders, then a market order,
  for any hold bought on an earlier session (a restart during the morning still sells). The broker's share count
  wins over the position's (`SHARES CHANGED overnight`, e.g. a split). CSV `SOLD` / `COVERED`, order `open_limit`.
  Mock sells at the first bar's open, the monitor's price; from 09:30 a carried hold no longer counts against the
  slots or the balance, as live sold it before any entry.
- **Broker check:** `BROKER NOT FLAT` expects the open holds.
- Early-close days skip the holds and earnings nights skip them (strategy rules); a Friday hold is sold Monday.

## QQQ sleeve (`--qqq-sleeve`)

Finding 50 / recommendation 44: the plan's idle cash in QQQ while QQQ trends up. Assumes a margin account
(`dev/active/WAVE_ENGINE_IDLE_CASH_PLAN.md`). `overnight` is built; the `hold` mode (an $8,000 sleeve held through
the day, sold down for plan entries) is paused:

- **Filter** at the close decision (~15:50, after the 15:45 bar): QQQ's latest price above the 200-day MA of the 199
  previous daily closes plus that price, and above the close 10 sessions back (Finding 50's 15:55 rule, ~5 minutes
  earlier). Off: `qqq sleeve off: QQQ 654.41, below its 200-day MA 685.23, +1.5% over 10 sessions`.
- **Buy** after the overnight holds, with all the cash free then (balance less the plan's open positions), whole
  shares, the `--overnight-limit-attempts` limit orders and no market order. Early-close days buy nothing. CSV
  `QQQ`, setup `qqq sleeve`, `BUY`, order `close_limit`; alert `BUY QQQ x16 @ 690.12 | qqq sleeve, $11,300 free |
  QQQ 690.12, above ...`.
  A QQQ bar older than the decision bar (a lagging feed) buys nothing and is alerted.
- **Sell** from the next open with the holds: limit orders, then a market order (CSV `SELL`, `open_limit`); mock at
  QQQ's first bar's open. The alert carries the P&L. It sells the shares the engine bought, not the broker's QQQ
  count (no split adjustment), so other QQQ in the account is left alone. A sale that still failed is alerted at the
  next start (`still open in the state file`) and QQQ stays in the broker check.
- **Outside the plan:** the sleeve takes no slot and the plan's free-balance check ignores it. QQQ is streamed as a
  ticker without setups and never shorted; the engine refuses a config (or `--short-tickers`) with QQQ in it. A held
  sleeve carries over in the state file (QQQ is streamed for it even with the sleeve turned off), `BROKER NOT FLAT`
  expects its shares, and the close summary adds `| qqq sleeve $+...`.
- **Check (2026-12-06):** on QQQ's daily closes the filter has been off every session since 10-30 (QQQ below its
  200-day MA, ~685, or down over 10 sessions). Mock replay of 2026-10-06..16 (the baseline tickers, prod flags):
  filter on 10-06..13, off from 10-14; 6 buys of 26 shares at the 15:45 close with $20,000 free, each sold at the
  next 09:30 open, sleeve −$445.93 (a falling week) beside the plan's +$756.74; every buy, sale and P&L equals a
  recompute from the bundle's bars, and parity with the monitor still matches (78 / 78 rows).

## Trading at TradeStation

The engine trades a TradeStation account only by name. `accounts.json` (never in git, next to `accounts.py`):

```json
{"wave_sim": {"broker": "tradestation", "live": false, "account_number": "SIM..."}}
```

```bash
$E restart --strategy wave-setups --account wave_sim --market-data-source local_ts_broadcast --wave-balance 10000 ...
```

- **Simulator or live** comes from the section's `live`, not from `tradestation.environment` in `config.json`, which the
  opening-range engine uses. A live section needs `--live` as well, and `--live` with a simulator section is refused.
- **The login** is the one in `config.json` (`tradestation_auth.py`); it reaches the simulator and all live accounts.
- **An account of its own:** an account that `config.json` names too is refused, because two engines in one account share
  its buying power, and a ticker both trade is one position. `"shared": true` in the section allows it, for a test on
  the only simulator account: check first that the engines have no ticker in common.
- **Margin accounts only:** a cash account can't short, and money from its sales settles a day later.
- **Files:** PID, log, state and trades CSV have the name in them (`wave_strategy_engine_wave_sim_trades_<date>.csv`), so
  it can run beside the Alpaca engine. For the parity check, copy one engine's trades CSV at a time.
- **Requests:** TradeStation allows 320 order and account requests in 5 minutes for all engines of the login. The order
  threads share their status requests; `429` in the log means that wasn't enough (`--wave-serial-orders` sends fewer).
- **Day's P&L:** `fetch_broker_pnl.py --account wave_sim --start D --end D`. In a shared account it counts the other
  engine's trades too.
- **Not tested with real orders yet:** the simulator's fills and its supply of shares to borrow say little about a live
  account.

Not built yet: protective stop orders at the broker.

## Code map

| File | Role |
|---|---|
| `cli/args.py` | `--strategy` and the wave flags; refuses `--replay-*`; picks the wave PID file |
| `cli/wave.py` | `wave_setups` (config + short tickers), `build_wave_runner`, `run_wave_strategy` (SIGTERM = stop) |
| `op_momentum_trade_engine.py` | Branches `run` / `start` to the wave runner; mock builds no broker client |
| `strategies/runner.py` | `StrategyRunner`, shared with other strategies: session loop, intents → positions / orders, state, trades CSV |
| `wave_strategy_runner.py` | `WaveStrategyRunner`, its subclass: shared balance, drive gate, overnight holds, QQQ sleeve |
| `strategies/base.py` | The `Strategy` protocol for new strategies (the wave strategy keeps its own bars and clock) |
| `wave_strategy/` | The strategy shared with the monitor: `strategy.py`, `feed.py` (`BarFeed`), `intents.py`, `trades.py`, `specs.py`, `session.py`, `bars.py`, `drive_gate.py`, `qqq_sleeve.py` |

Tests: `tests/op_momentum_trade_engine/test_wave_strategy_runner.py`, `test_wave_strategy_cli.py`,
`test_wave_strategy.py`, `test_wave_strategy_feed.py`, `test_wave_strategy_intents.py`, `test_drive_gate.py`,
`test_qqq_sleeve.py`.
