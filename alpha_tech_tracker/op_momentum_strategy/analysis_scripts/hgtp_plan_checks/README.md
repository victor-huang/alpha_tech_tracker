# Checks behind HIGH_GROWTH_TICKER_PATTERNS_PLAN.md

One-off scripts that gave or checked the plan's numbers (2026-12-22). They place no orders and need no broker login. They
read the cached bars (`market_data/cache/`), the study's outputs (`../switch10/`) and local copies of live logs, and write
into the folder they are started in, so start them in an empty one. `live_replay.sh`, which the plan also names, stays in
`logs/stock_pattern_20261212/plan_checks/`, out of git: it holds the live engines' settings, and the GitHub repo is public.

## Run them

```bash
source ~/.pyenv/versions/alpha_tech_tracker/bin/activate
R=/Users/victorhuang/work/alpha_tech_tracker; export PYTHONPATH=$R
C=$R/alpha_tech_tracker/op_momentum_strategy/analysis_scripts/hgtp_plan_checks
S=$R/alpha_tech_tracker/op_momentum_strategy/analysis_scripts/ten_ticker_intraday_dec_2026
W=$(mktemp -d); mkdir $W/book $W/h2

# 1. the book, rebuilt from the bars (10 seconds); order matters
cd $W/book; cp $C/slots.py .                       # slip.py and reasons.py read slots.py from the folder they run in
for t in QBTS RGTI ASTS BE ALAB CRWD PLTR SNDK CRWV APP MRNA; do python $C/rebuild.py $t & done; wait    # -> <T>.pkl
python $C/check1.py                                # -> ledger_all.pkl; each rule compared with the study's pickle
python $C/slots.py & python $C/live_settings.py & wait       # -> picks.pkl; live_picks.pkl, restr_all.pkl
for s in rule_stats stats capital check2 gaps late_stops near reasons slip ssr stoprule stoprule2; do
  python $C/$s.py > $s.txt & done; wait; tail -n 30 rule_stats.txt

# 2. the study's own book, and the tables "Idle cash" and "Crash pause" (needs the study's pickles and facts_<T>.csv)
cp -cR $R/logs/stock_pattern_20261212/switch10 $W/sw; cd $W/sw; cp $S/*.py .          # -c: a clone, takes no disk space
python -W ignore top3_book.py | head -14
# the frozen ledger of the lab settings (step H1): the study's signals and the rebuild's must agree; no output = unchanged
python $C/baseline_ledger.py top3_book_trades.csv $W/book/ledger_all.pkl $W/lab_signals.csv
cmp $W/lab_signals.csv $R/alpha_tech_tracker/op_momentum_strategy/backtest_result/hgtp_baseline/lab_signals.csv
PYTHONPATH=$W/sw:$R python -W ignore $C/draft3_study.py | grep -v cache

# 3. step H2: the 12 rule pickles, made again from the bars, must be byte-identical (5 seconds)
cd $W/h2; cp $S/*.py .
for t in QBTS RGTI ASTS BE ALAB; do python -W ignore pattern_persistence.py $t > /dev/null & done
for t in ALAB CRWD PLTR MRNA; do PP_LONG=1 python -W ignore pattern_persistence.py $t > /dev/null & done
for t in SNDK CRWV APP; do python -W ignore extra_rules.py $t > /dev/null & done; wait
for f in *.pkl; do cmp $f $R/logs/stock_pattern_20261212/switch10/$f && echo "$f same"; done

# 4. from the repo root (reads logs/ec2_stock_live_2026/)
cd $R; python $C/quote_compare.py

# 5. research step R3: minute bars of puts on seven of the 48 days (downloads from Alpaca, read-only)
cd $W/book; python $C/option_bars.py
```

## What gives which number

| Script | In the plan |
|---|---|
| `rebuild.py`, `check1.py` | the rule table, written again from its text: 1,530 trades, equal to the study's trade for trade |
| `baseline_ledger.py` | `backtest_result/hgtp_baseline/lab_signals.csv` |
| `live_settings.py` | "Backtest, with the lab's and the live settings", the fixed ranks, ±$384 a trade (580 trades to tell the edge from zero: the formula in `stats.py` with this script's 2020–23 mean and sd) |
| `rule_stats.py` | the per-rule table under "Monitoring" |
| `stats.py` | per-trade figures by period, what an extra 10 bps costs |
| `capital.py` | "Capital and slots": what whole shares cost, idle money in a slot |
| `slots.py`, `reasons.py`, `slip.py` | the shared balance drops 72 of 163 third trades; rounding down alone still drops 14 / 42 |
| `check2.py` | the 13 signals the lab's filters hide; data-gap days |
| `gaps.py` | the largest real gap (36.5%), entry prices |
| `late_stops.py` | no stop checks after 15:45: 2 trades, −$26; sessions blocked by a data gap |
| `near.py` | 20 of 640 gap signals within 0.01 ADR of their cutoff |
| `ssr.py` | restricted shorts (50 in the recount, 48 since Feb 2024), how many a put fits |
| `ssr_flags.py` | Alpaca's shortable / easy-to-borrow flags of stocks under a short-sale restriction (R3; reads today's flags) |
| `option_bars.py` | option minute bars exist for the 48 days (R3) |
| `stoprule.py`, `stoprule2.py` | how often the whole-book stop rule fires |
| `draft3_study.py` | exits at 16:00 / 15:55 / 15:50, 51 restricted shorts, "Idle cash", "Crash pause", QQQ's 20 worst days |
| `quote_compare.py` | IEX against consolidated quotes: 7,167 pairs, 236 against 8 bps |
| `flags_and_manual.py` | flags the wave strategy ignores; 96 of 430 exits made by hand |
| `held_at_1300.py` | positions the live engines held at 13:00 (for the early-close fix) |

Real code with stub brokers, no data needed:

| Script | Shows |
|---|---|
| `which_account.py` | without `--live`, an engine started on this machine trades the live TradeStation account |
| `broker_portability.py`, `quote_feed.py` | which broker clients the shared order code works with; which quotes price an order |
| `positions_error.py`, `leftover.py` | a failed positions request (fixed, G45); a position left open overnight |
| `early_close.py`, `early_close_run.py DATE` | the opening-range engine on an early-close day (fixed, G44) |

Lost order answers (step H0) are covered by `tests/op_momentum_trade_engine/test_order_safety.py`.

Tools: `live_replay.sh` (not in git) replays past days with both live engines' flags, to compare before and after a change
of shared code. `check_doc.py PLAN` checks the plan's tables, file names and line references.
