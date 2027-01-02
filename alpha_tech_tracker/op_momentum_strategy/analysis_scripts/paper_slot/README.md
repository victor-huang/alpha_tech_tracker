# Paper log of the shared fourth slot

`paper_log.py` logs the paper trades of the extra slot shared by SPCX, CRWD, FTNT, MPC and, from 12:30 ET, the midday dip in ALAB, APP or BE, and the rules that are only
watched (DELL's two rules, which belong in the book's 3 slots, ANT every session, FTNT after 10:30, FTNT after a 200-day retake). Rules, backtests and the plan: sections 18, 20–23 and 27 of
[`intra_day_stock_pattern_discovery_dec_2026.md`](../../research/findings/intra_day_stock_pattern_discovery_dec_2026.md).
It reads market data only and places no orders.

From the repo root, with the virtualenv and the `ALPACA_*` keys set:

| When | Command | What it does |
| --- | --- | --- |
| After the close (16:20 ET or any later day) | `python alpha_tech_tracker/op_momentum_strategy/analysis_scripts/paper_slot/paper_log.py log` | Adds every finished session since 2026-12-28 that is missing |
| Any time | `… paper_log.py report` | Totals for the slot and each rule |
| Optional, from 09:35 ET | `… paper_log.py signal` | Today's slot trade |
| Alerts | `… signal --notify`, `… log --notify` | Telegram / SMS: the slot's trade once, a correction when a later run finds another, and its result |
| Optional | `… paper_log.py fill 2026-12-28 FTNT 201.50 203.10` | Notes your own fills, compared in the report |

**Scheduled on the trading node** since 2026-12-28: cron runs `~/paper_slot.sh log` at 16:45 ET on weekdays (output in `~/paper_slot_cron.log`). The wrapper takes the data keys
from the node's `config.json` and passes every command on, e.g. `ssh trade-node '~/paper_slot.sh report'`. The node's ledger is the one to use: note `fill`s there too.

**Alerts are off** since 2026-12-31: the paper engine trades the fourth slot itself and alerts the same trades. The cron lines still run on the node (New York time), without `--notify`: `signal` at `36 9`, `52 9` and `31 12`, `log` at `45 16`.
Add `--notify` to turn them back on. The first run uses IEX's early prices, the second the
full market's. A day without a slot trade sends nothing. What was sent is in `logs/paper_slot/alerted.json`.

**The midday dip** is the slot's fifth and last user:

- **Rule:** ALAB, APP or BE (the first in that order) is in an uptrend and more than 0.3 ADR below the day's VWAP at 12:30 ET: buy, sell at the close. 10 bps.
- **Only when the slot is free at 12:30:** nothing traded that day, or SPCX was sold at 12:00. Otherwise the row says "lost the slot".
- **Its total is apart** (`THE MIDDAY DIP` in the report and in the alerts), so the February decision on the other four rules is not mixed up with it. Review it after 30 trades.
- **It doesn't know the book's positions.** The study skips a dip in a ticker the book still holds; check the engine's log before trading both.
- **Checked** against `midday_dip.py` from 2025-01-01 to 2026-12-30: the same 42 trades, each to the cent, and 5 more (−$612) in a ticker the book held. A 12:31 run would have decided the same
  on 1,478 of 1,482 ticker days.
- Sessions already in the ledger are not filled in for it: it starts with the first session logged after the update.
- **Signal:** cron runs `signal` at 12:31 ET too (`31 12`), on full-market bars to 12:15 and IEX's for the last three. The 16:45 run logs the trade.

**FTNT after a 200-day retake** (section 21.8) is only watched: it never takes the slot and sends no alert.

- **Rule:** back above the 200-day average within 40 sessions, yesterday's close above the 20, 50 and 200-day averages, no gap down over 0.25 ADR, first bar up: buy 09:35, sell the close. 8 bps.
- **Two lines in the report:** `FTNT retook MA200, 1-20` and `21-40`, the sessions since the retake. Together they are the 40-session rule.
- **Checked** against `ftnt_up_waves.py` from October 2020 to 2026-12-30: the same 97 trades, each to the cent. It needs 261 sessions, so FTNT alone is loaded 420 days back.
- It starts with the first session logged after the update, like the midday dip.

- Ledger: `logs/paper_slot/ledger.csv` (untracked), one row per rule and session, signals that lost the slot included.
- `net` = bar closes less the study's cost; `quotes` = bought at the ask at the entry time, sold at the bid at the exit (a short the other way round), no other cost.
- Rows marked `NO DATA` and trades without quotes are tried again on every run.
- DELL's short is left out after a DELL buy the same day and under the short-sale restriction, like in the book.
- When FTNT has two trades on a day, give `fill` the rule's name: `fill 2026-12-28 "FTNT gap down" 201.50 203.10`.
- The data plan serves full-market bars 15 minutes late, so `signal` uses IEX prices until 09:51. On 128 sessions since 2026-06-23 they gave the
  same slot trade on 121 days; the ledger always uses the full market.
- Checked against `dell_crwd_swap.py` from 2026-06-23 to 2026-12-24: the same 65 slot trades and 55 DELL trades, each to the cent.
- Tests: `tests/op_momentum_trade_engine/test_paper_log.py`.
