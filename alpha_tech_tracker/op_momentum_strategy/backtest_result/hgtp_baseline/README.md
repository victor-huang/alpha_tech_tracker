# High-growth ticker patterns: frozen ledgers

The book the engine's own code has to reproduce (`dev/active/HIGH_GROWTH_TICKER_PATTERNS_PLAN.md`, steps H1 and H3).

- **`lab_signals.csv`** (H1): the study's settings, 2020-01-02 .. 2026-12-18. Every signal of the 12 rules; `taken` marks the
  book's 1,530 trades, +$102,377 at $10k a trade. Made and checked by `analysis_scripts/hgtp_plan_checks/` (part 2 of the
  commands in its README); columns are explained in `baseline_ledger.py`.
- **`live_signals.csv`** (H3): the live settings (the config's ranks, restricted shorts skipped, no stop check after 15:45, no
  filter for incomplete days). 1,503 trades: +$94,984 at $10k a trade, +$94,079 in whole shares at $30k capital, +$30,763 at
  $10k. Differences from the plan's one-off script: it still stopped two trades after 15:45 (CRWV 2026-02-25, SNDK
  2026-09-08, $26 together), and it missed three trades in March 2020 (CRWD and MRNA on 2020-03-09, CRWD on 2020-03-18,
  -$1,029 together) because QQQ's sessions with a market-wide halt were dropped as incomplete.

- **`live_additions.csv`** (H3b): what the config's additions to open positions do on those trades, one row per position
  enlarged, in whole shares at $30k capital: the idle slot +$16,133, the third trade +$42,233, and in shadow the third trade
  into all open positions +$51,185. `usd` is with fractional shares.

- **`live_signals_2026-12-28.csv`**: the live settings with the book of `monitor_configs/2026-12-28_hgtp.json` (DELL's two rules in place of CRWD's,
  BE buys only), to 2026-12-18. The daily report's pause limits come from it, and from `live_signals.csv` for a rule it doesn't have. Made with
  `hgtp_replay.py book --config <that file> --out ...`. DELL is charged 15 bps like the others; it costs about 7.

- **`live_signals_2026-12-31.csv`**: the same with `monitor_configs/2026-12-31_hgtp.json`: BE has two rules, a buy on a gap down after a down day and
  a short in a downtrend when it opens below an up day's close; the old gap-down buy is a shadow rule and not in the file. The report reads it first.

- **`fourth_slot_signals.csv`**: the signals of the fourth slot's seven rules with `monitor_configs/2027-01-04_hgtp.json`, to 2026-12-18: 692 trades, +$23,147 at
  15 bps a round trip (the study charged FTNT 8, MPC 7 and the midday dip 10). `hgtp_replay.py book --config <that file> --out ...` writes them
  together with the book's rows, which are those of `live_signals_2026-12-31.csv` and are left out here.

Check the strategy's code against both (5 seconds each; no output from `cmp` = unchanged):

```bash
B=alpha_tech_tracker/op_momentum_strategy/backtest_result/hgtp_baseline
python -W ignore alpha_tech_tracker/op_momentum_strategy/analysis_scripts/hgtp_replay.py book --out /tmp/live.csv \
    --additions --additions-out /tmp/additions.csv
cmp /tmp/live.csv $B/live_signals.csv
cmp /tmp/additions.csv $B/live_additions.csv
python -W ignore alpha_tech_tracker/op_momentum_strategy/analysis_scripts/hgtp_replay.py book --lab-settings --out /tmp/lab.csv
```

The live strategy itself, through the shared runner, against the live ledger (20 seconds; `--restart 10:00:04 12:02` kills and
restarts the engine at those times):

```bash
python -W ignore alpha_tech_tracker/op_momentum_strategy/analysis_scripts/hgtp_replay.py run --start 2026-10-01
```

`lab.csv` has one more column (`outcome`), and its scores can differ in the 16th digit.

Tickers and rules were chosen on data that includes 2025-26, so these are not forward results.
