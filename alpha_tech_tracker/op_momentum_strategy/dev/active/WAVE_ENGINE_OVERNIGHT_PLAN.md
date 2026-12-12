# Overnight Holds in the Wave Strategy Engine — Plan

Written 2026-12-05. Follows `WAVE_STRATEGY_TRADE_ENGINE_PLAN.md` (A0–B3 done; the engine trades the intraday setups on
Alpaca paper since 2026-12-02).

## Goal

Let the wave strategy engine (`op_momentum_trade_engine --strategy wave-setups`) trade the monitor's **overnight
setups**: buy at the close, hold overnight, sell at the next open. Until now the engine traded intraday only and ended
every session flat. The monitor's alerts, the strategy's decisions and the research backtests stay the reference: an
overnight trade in the engine matches the monitor's `BUY ... at the close` / `SELL ... at the open` pair one to one.

## Decisions (user, 2026-12-05)

1. **Limit orders, not auction orders.** Buy and sell with a few limit orders (`--overnight-limit-attempts`, default
   2, configurable later) instead of market-on-close / market-on-open orders. This drops the NYSE 15:50 MOC cutoff
   problem (the close decision fires ~15:50:17) and works with any broker.
2. **Paper test on Monday 2026-12-07** (C0) before any crontab change.
3. Defaults chosen in the build (change if wanted): an unfilled **buy** is not held (no market order); an unfilled
   **sell** ends with a market order (an exit must complete); same slot size as the intraday trades; opt-in flag
   `--overnight-holds`, off by default, so the code deploys with prod unchanged.

## What the strategy already did (unchanged)

`wave_strategy/strategy.py`, shared with the monitor: `_overnight_entry` at the close decision (earnings skip,
overnight MA filter, `--trend-filters overnight`, no holds on early-close days), entry price = the 15:55 bar's close,
`restore()` carries open / pending overnight trades to the next session, `_pre_open_alerts` (09:25) and the exit at
the first bar's open. The engine only had to stop turning this off (`intraday_only`) and trade it.

## Design (built)

| Piece | Where | Behaviour |
|---|---|---|
| Limit-only orders | `order_executor.place_stock_order(limit_attempts=, market_fallback=)` | N limit orders: the first at the mid, the rest at the ask / bid; `market_fallback=False` ends there (`total_filled_qty` says what filled) |
| Close options | `PositionMonitor._close_position / _close_stock_position(order_options=)` | passes those options to the escalated close; OR engine unchanged |
| Buy | `WaveStrategyRunner._enter` | `MOC` intents of overnight trades with `--overnight-holds`; limit orders, no market order; CSV order `close_limit` |
| Hold | `finish()`, `_load_state` | the hold stays open at the session end; the next session restores it (others from an earlier session are still alerted) |
| Sell | `tick` → `_sell_overnight_holds` (live), `_exit` with a priced `MOO` intent (mock) | from the first tick after 09:30, every hold bought on an earlier session: limit orders then a market order; CSV `SOLD` / `COVERED`, order `open_limit`; mock at the first bar's open |
| Splits | `_sync_overnight_shares` | the broker's share count wins (`SHARES CHANGED overnight`), entry price scaled |
| Broker check | `_check_broker_flat` | open holds are expected, only other holdings alert |
| Ticker carry over | `cli/wave.wave_setups`, replay `build_runner` | tickers with a hold in the state file are streamed even if the new config dropped them |
| Overnight short gate | `--overnight-short-gate` → runner → strategy | same gate options as the monitor |
| Parity | `wave_monitor_replay run --engine --overnight-holds`, `parity --overnight` | overnight entries compared with their price, exits as SOLD / COVERED without one (the monitor's 09:25 alert has none, a live sale has its fill) |

Verified 2026-12-05: suite 3,898 passed; replay on the 2026-11-02..11 baseline: prod flags intraday 140 / 140 (no
change); prod flags without the trend filter (so the holds fire) with `--overnight-holds` 222 / 222 rows, 44 holds
bought, 38 sold, 6 held after the last session; all options on (overnight shorts, two restarts) 44 shorts / 38 covers
matched, the only differences the 10 known monitor-restart exits.

## Steps

| # | Step | Status |
|---|---|---|
| C0 | Paper test: 1-share limit buy at ~15:50 (a NYSE and a Nasdaq ticker), limit sells at 09:30:0x the next morning; fill times / prices vs the mid, the 15:55 close and the 09:30 open | done on paper 2026-12-10 / 11 (`analysis_scripts/overnight_fill_test.py`, TradeStation SIP quotes as the engine): the 15:50 buys filled on the first limit (ORCL 97.04 in 5.5 s, AMD 414.21 in 16.8 s); at the 09:30 open every order routed 10-21 s late, both limit sells were cancelled unfilled and the market sells filled ~2 min later (AMD 404.45, ORCL 97.86). User decision 2026-12-11: accept this on paper; repeat C0 on the real account to test routing and the waits at the open. A market exit still working is now settled from the broker on the next bars (`LATE_FILL` row) |
| C1 | Limit-only option in `place_stock_order` + tests | done (1d1d0fc) |
| C2 | Runner: buy, hold, carry over, sell from the open, split sync, broker check, CLI flags, ticker carry over + tests | done (1d1d0fc) |
| C3 | Harness: `run --engine --overnight-holds`, `parity --overnight` + tests; replays above | done (1d1d0fc) |
| C4 | Docs: engine guide "Overnight holds", this plan | done (1d1d0fc) |
| C5 | Rollout (crontab, each with the user's OK) | after C0; holds would be skipped anyway while QQQ is below its 200-day MA (`--trend-filters overnight`) |
| C6 | Mock sale order: from 09:30 a carried hold stops counting against the slots / balance, as live sells every hold before any entry; replay 222 / 222 unchanged | done (2026-12-09) |

## Rollout

1. Deploy the code (push): no behaviour change without the flag.
2. After C0: add `--overnight-holds` to the paper engine's 04:00 cron line. The paper account then holds overnight;
   check each evening that the buys filled (CSV `close_limit` rows, broker positions = the holds) and each morning
   that the sells filled (`open_limit` rows, flat by 09:31), and the slippage against the monitor's prices.
3. Live after the intraday engine is live and the overnight paper run is clean.

## Risks and open points

- **Gap risk:** no stop overnight; earnings nights are skipped. A cap on the slots holds may use
  (`--max-overnight-slots`) is not built; add it if the paper run shows too much overnight exposure.
- **Fill price vs research:** the buy fills around 15:50, not at the close the backtests use; the sell around
  09:30:0x, after the opening auction. C0 and the paper run measure both.
- **Unfilled buys** after 2 limit orders mean fewer holds than the monitor alerts (parity shows them as "only in the
  monitor").
- **Process gaps:** the engine is down 16:05 → 04:00; a crash after a buy but before the state save would lose the
  hold from the state, and the 04:00 `BROKER NOT FLAT` check alerts it.
- **Overnight short:** traded when `overnight` is in `--short-setups` (prod runs `drive` only): borrow, hard-to-borrow
  rejections and overnight borrow fees are not handled beyond a failed entry.
- **Shared live account later:** the broker check and share sync see the other engine's shares; a dedicated account
  avoids it.

## References

- `WAVE_STRATEGY_TRADE_ENGINE_PLAN.md`, `guides/WAVE_STRATEGY_ENGINE_GUIDE.md` ("Overnight holds"),
  `guides/WAVE_SETUP_MONITOR_GUIDE.md` (alert timing, overnight alerts)
- Ticker-tuning doc Findings 13 (overnight hold), 40 (overnight trend filter), 43 (monthly process with overnight)
