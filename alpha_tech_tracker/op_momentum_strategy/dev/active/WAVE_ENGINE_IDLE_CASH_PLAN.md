# Idle Cash in the Wave Strategy Engine — Plan

Written 2026-12-06. Follows `WAVE_ENGINE_OVERNIGHT_PLAN.md`. Builds the ticker-tuning doc's recommendations 43 and
44 (Findings 49 and 50) into the wave strategy engine (`op_momentum_trade_engine --strategy wave-setups`).

**Status (2026-12-09):** the gate (`--drive-long-gate`) and the overnight QQQ sleeve (`--qqq-sleeve overnight`) are in
the engine and the replay harness, off by default; the `hold` sleeve (D4) is paused. Paper (D7): the gate is on the
paper engine since 2026-12-07; the sleeve waits for QQQ to recover its 200-day MA.

## Goal

The plan has only ~$9–11k of $20k at work on an average day. Put the idle part to work in two ways:

1. **Gated 2-slot drive long (Finding 49):** on days when this month's picks' drive long made money over the last 21
   sessions, each drive long takes 2 slots instead of 1.
2. **QQQ sleeve (Finding 50):** hold QQQ with idle cash while QQQ trends up.

Research on 2018–2026 ($20k, $2k slots, 5 bps):

| Plan | P&L | Worst drawdown | P&L / worst DD |
|---|---|---|---|
| Current plan | +$35,350 | −$3,127 | 11.3 |
| Picks-21 gated 2× drive long | +$42,710 | −$3,727 | 11.5 |
| Gate + QQQ $8k held, sell-down | +$49,408 | −$3,702 | 13.3 |
| Gate + QQQ overnight | +$50,475 | −$4,112 | 12.3 |

The gate's lookback and the QQQ filter were both chosen on these years: expect less (the doc: about +$5–7k from the
gate, the QQQ part likely below +$7k). It adds size, not edge: return per dollar at work stays ~43–45% a year.

## Decisions (user, 2026-12-06)

1. **Both features go in the engine**, behind flags, off by default, so a deploy changes nothing in prod.
2. **The drive long's slot count is configurable, default 2** (`--drive-long-slots`), used on the days the gate is on.
3. **The QQQ sleeve assumes a margin account** run at about 1×: a plan entry can fill before the sleeve is trimmed
   (intraday buying power covers the overlap), and same-day reuse of sale proceeds raises no cash-account settlement
   (good-faith) violations. Not for a cash account.

## Design

### Part 1 — Gated drive long slots

| Piece | Where | Behaviour |
|---|---|---|
| Flags | `cli/args.py`, `cli/wave.py` | `--drive-long-gate off\|always\|picks` (default `off`), `--drive-long-gate-sessions` (default 21), `--drive-long-slots` (default 2) |
| Gate | new `wave_strategy/drive_gate.py`, called in `WaveStrategyRunner.prepare()` | `picks`: sum the drive long net % of the config's tickers (the monthly picks; not the short tickers or tickers only carried over for an overnight hold) over the last N completed sessions, with `signal_stats.drive_long_results` (the setup report's drive long, exit at the close, as in the research); on when > 0. `always`: on every day. Decided once before the open |
| History | gate | ~35 calendar days of 5-min bars to the previous close (the warm-up's 20 days is ~14 sessions, short of 21); fetched through the feed's `history` |
| Alert | runner | one line before the open: `drive long 2 slots: ON (picks MSTR HPE MPC VLO KLAC, 21 sessions +4.3%)` / `OFF (...)` |
| Failure | gate | history missing for a ticker → computed on the others, named in the alert; nothing loaded → off (1 slot), alerted |
| Restart | `_save_state` / `_load_state` | the day's gate decision is saved and reused, so a restart keeps it |
| Sizing | `_enter` | a `drive long` entry on a gate-on day asks for `--drive-long-slots` slots; it takes the free slots up to that (skip below 1, as in the research), budget = per-slot × slots taken, the free-balance check and `--wave-max-overfill` on that budget. Every other setup (drive short, pullback, overnight, the drive long re-entry) stays at 1 slot |
| Slot count | runner | slots in use = the sum of the open positions' slot weights, not their count; the weight is saved with each position in the state |
| CSV / log | `_record` | a `slots` column; the entry log says `2 slots` |
| Parity | harness | entries / exits unchanged, so parity still holds; a mock replay checks the share counts and the gate decisions |

### Part 2 — QQQ sleeve

Common to both modes:

| Piece | Behaviour |
|---|---|
| Flags | `--qqq-sleeve off\|hold\|overnight` (default `off`), `--qqq-sleeve-size` (fraction of the balance for `hold`, default 0.4 = $8k of $20k); the sleeve uses `--overnight-limit-attempts` |
| Filter | at the close decision (~15:50, after the 15:45 bar): QQQ's latest price above the 200-day MA of the 199 previous daily closes plus that price, and above the close 10 sessions back (Finding 50's 15:55 rule, ~5 minutes earlier so the limit orders have time) |
| Data | QQQ streamed as a non-traded ticker (bars only, no setups run on it); daily closes from the trend-filter loader |
| Cash | the sleeve is outside the slots; the plan's free-balance check ignores it (it is sold down for a plan entry) |
| Orders | limit orders like the overnight holds; sells end with a market order, buys do not |
| State | the sleeve position (shares, average cost) is saved and restored across sessions; `BROKER NOT FLAT` expects its QQQ shares |
| CSV / summary | setup `qqq sleeve`, actions `BUY` / `TRIM` / `SELL`; the close summary splits plan and sleeve P&L |
| Mock | fills at the QQQ bar's close (decision) / first bar's open (overnight sell) |

**`hold` (recommended, Finding 50's best drawdown):**

- At the close decision: filter on → buy (or top up) to `size × balance`, less the plan's overnight holds bought that
  evening; filter off → sell the whole sleeve.
- Held through the open (not sold with the overnight holds).
- **Sell-down:** when a plan entry fills and plan + sleeve would pass the balance, sell just enough QQQ right after
  (whole shares, rounded up), limit then market. The entry goes first (margin account), so the sell-down never
  delays it. Needs a **partial sell** of a position (new: `place_stock_order` with the trim's shares, the position's
  shares and realized P&L updated).
- Buys back to the target at the next close decision if the filter is still on.

**`overnight` (simpler, deeper drawdown):**

- At the close decision, after the overnight holds: filter on → buy QQQ with all cash free then (balance less plan
  positions held overnight).
- Sold from 09:30 with the overnight holds (`_sell_overnight_holds` path).

## Steps

| # | Step | Status |
|---|---|---|
| D1 | Gate + drive long slots: `drive_gate.py`, slot weights, sizing, state, flags, alert + tests | done (e1d3864) |
| D2 | Gate check: mock replay on the 2026-11-02..11 baseline with `--drive-long-gate picks`; gate values against a one-off recompute from the setup report | done (e1d3864): sums equal the setup report's drive long `eod` net % to the cent (baseline tickers 11-02..11, December picks 11-24..12-07, all on; the 5 bps cost had to be added); replay 18 two-slot drive longs, +$1,047 vs +$580, parity differs only on 11-03 where the five 2-slot drives filled the 10 slots (SNPS short, MRNA pullback skipped); harness `run --drive-long-gate` | 
| D3 | QQQ sleeve `overnight`: QQQ stream, filter, buy at the close decision, sell from the open, state, broker check, CSV + tests | done (f03106c, review fixes 5ab6848): `wave_strategy/qqq_sleeve.py`, `--qqq-sleeve off\|overnight`; the sleeve is a position keyed `QQQ\|qqq sleeve\|...` outside the slots; it reuses `--overnight-limit-attempts` (no separate flag); early-close days buy nothing; a config or short ticker QQQ is refused; filter off every session 10-30..12-04 on daily closes |
| D4 | QQQ sleeve `hold`: target buy / top-up, filter-off sale, partial sells, sell-down after plan entries + tests | paused (user, 2026-12-06): not needed for now |
| D5 | Harness: QQQ bars in the replay bundle (fetch if missing), `run --engine` with the new flags, a sleeve P&L line; replays | done (7d7a5d4): `run --engine --qqq-sleeve overnight`, an `engine P&L: plan / qqq sleeve` line, `parity` leaves the sleeve out; a bundle without QQQ is refused (re-fetch; `fetch` adds QQQ by default) rather than fetched. Replay 2026-10-06..16: 6 sleeve buys / sales equal a recompute from the bars to the cent, sleeve −$445.93, plan +$756.74, parity 78 / 78 with and without the sleeve |
| D6 | Docs: engine guide (options, sizing, the sleeve), this plan, recommendations 43 / 44 marked "in the engine" | done (3afb204) |
| D7 | Paper (each crontab change with the user's OK): gate first, then the sleeve | gate on paper from 2026-12-07 (step 2, below); sleeve not yet (step 3) |

## Rollout

1. Deploy (push): nothing changes without the flags.
2. Paper: add `--drive-long-gate picks` to the 04:00 paper line; check the daily alert and the 2-slot entries against
   the research rule for a week or two. **Done 2026-12-06** (backup `~/crontab_backup_2026-12-06_drive_long_gate.txt`).
   - 12-07: gate ON (+17.06%), but the three 2-slot drive longs (HPE, MPC, VLO) were never bought: Alpaca paper
     routed the 09:35 orders 7-14 s after they were placed, and the 5 s cancel settle gave up. Fixed in `f556b2a`
     (30 s settle, 30 s for an entry's market order); parity 2 / 8 rows (the 6 drive long rows missing).
   - 12-08: gate ON (+13.74%); MSTR 31 and HPE 44 shares (2 slots each) bought; parity 6 / 6; engine +$49.74, the
     paper equity +$49.66; flat after the close. The routing wait of `f556b2a` never triggers (Alpaca's placement
     response already carries `submitted_at`); the longer settle carries the fills.
3. Paper: add `--qqq-sleeve overnight` (`hold` once D4 is built); check the evening buys, the morning sales and the
   broker holdings each day. The filter has been off since 2026-10-30 (QQQ below its 200-day MA), so expect alerts
   only until QQQ recovers.
4. Live after the intraday engine is live and both paper runs are clean.

## Risks and open points

- **In-sample choices:** the 21-session lookback (best of 13 gates) and the QQQ filter were picked on the tested
  years.
- **Bigger drive long losses:** a 2-slot drive long that stops out costs twice; the gate is what keeps 2019–2021
  close to the current plan.
- **Sleeve whipsaw:** 2022 had 6 filter-on days, each before a fall (−$1.1k at $8k); there is no intraday stop on the
  sleeve.
- **Sell-down slippage:** the research sold at the entry bar's close; live it sells right after the entry fills.
- **Margin overlap:** between a plan entry's fill and the trim, plan + sleeve can pass the balance for a few
  seconds; fine on margin, and nothing is held over the balance overnight (no interest at 1×).
- **Paper size:** on the $10k paper account a 2-slot drive long is $2,000 and the sleeve $4,000.
- **Shared live account later:** the sleeve's QQQ shares and the broker check need a dedicated account, or the OR
  engine must never trade QQQ.
- **Margin version (not planned):** Finding 50's 2× intraday / 2× overnight with a $16k sleeve (+$96.5k, worst
  drawdown −$7.7k) would need leverage settings on top of this.

## References

- Ticker-tuning doc (`research/findings/wave_risk_reward_strategy_ticker_params_tunning.md`): Findings 49, 50;
  recommendations 43, 44
- `WAVE_ENGINE_OVERNIGHT_PLAN.md` (limit orders, holds, state carry-over), `guides/WAVE_STRATEGY_ENGINE_GUIDE.md`
- `signal_stats.py` (`drive_long_results`), `trend_filters.py` (`market_trend`)
