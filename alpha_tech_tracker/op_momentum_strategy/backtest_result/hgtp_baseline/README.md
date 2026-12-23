# High-growth ticker patterns: frozen ledgers

The book the engine's own code has to reproduce (`dev/active/HIGH_GROWTH_TICKER_PATTERNS_PLAN.md`, steps H1 and H3).

- **`lab_signals.csv`** (H1): the study's settings, 2020-01-02 .. 2026-12-18. Every signal of the 12 rules; `taken` marks the
  book's 1,530 trades, +$102,377 at $10k a trade. Made and checked by `analysis_scripts/hgtp_plan_checks/` (part 2 of the
  commands in its README); columns are explained in `baseline_ledger.py`.
- **`live_signals.csv`** (H3): the live settings (the config's ranks, restricted shorts skipped, no stop check after 15:45, no
  filter for incomplete days). 1,500 trades: +$96,013 at $10k a trade, +$95,105 in whole shares at $30k capital, +$31,104 at
  $10k. That is $26 less than the plan's one-off script, which still stopped two trades after 15:45 (CRWV 2026-02-25, SNDK
  2026-09-08); every other trade is the same.

Check the strategy's code against both (5 seconds each; no output from `cmp` = unchanged):

```bash
B=alpha_tech_tracker/op_momentum_strategy/backtest_result/hgtp_baseline
python -W ignore alpha_tech_tracker/op_momentum_strategy/analysis_scripts/hgtp_replay.py book --out /tmp/live.csv
cmp /tmp/live.csv $B/live_signals.csv
python -W ignore alpha_tech_tracker/op_momentum_strategy/analysis_scripts/hgtp_replay.py book --lab-settings --out /tmp/lab.csv
```

`lab.csv` has one more column (`outcome`), and its scores can differ in the 16th digit.

Tickers and rules were chosen on data that includes 2025-26, so these are not forward results.
