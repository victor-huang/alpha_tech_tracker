# Ten-ticker intraday rules, Dec 2026: scripts

Scripts behind `research/findings/ten_ticker_intraday_rules_dec_2026.md`. They were written in
`logs/stock_pattern_20261212/switch10/` (untracked; it holds the outputs) and run from there.

## Running

```bash
source ~/.pyenv/versions/alpha_tech_tracker/bin/activate
S=/Users/victorhuang/work/alpha_tech_tracker/alpha_tech_tracker/op_momentum_strategy/analysis_scripts/ten_ticker_intraday_dec_2026
cd /Users/victorhuang/work/alpha_tech_tracker/logs/stock_pattern_20261212/switch10
cp $S/*.py .                                   # the scripts import each other by module name
python -W ignore ticker_switch_lab.py QBTS     # move profile, 80 pattern variants, switching (fit 26H1 / 2025), writes switch_lab_QBTS.pkl
python -W ignore ticker_oos.py QBTS            # choose on 2026 only, test on earlier years, writes oos_QBTS.pkl
python -W ignore combine_rules.py QBTS         # gap follow + trend follow combinations, reads oos_QBTS.pkl
python -W ignore ticker_wf.py RGTI             # the standard per-ticker run: fixed procedure, 2026 -> earlier years, walk-forward, QBTS rule
python -W ignore stage_wf.py ASTS              # stages + monthly walk-forward; then stage_placebo.py ASTS
python -W ignore per_trade_watch.py ASTS       # high $/trade rules (rare ones included) + ledger CSV
python -W ignore frozen_rules.py ASTS          # rules carried from earlier tickers, run unchanged
python -W ignore move_capture.py BE 2026       # share of the year's intraday move a rule catches
python -W ignore pattern_persistence.py BE     # steady rules (520-rule pool), chosen on 2020-23 -> 2024-26
python -W ignore character_switch.py BE        # switch on the last 60 sessions' behaviour
python -W ignore top2_book.py                  # monthly top-2 ticker book over the tested tickers (needs persistence_{T}.pkl)
python -W ignore qqq_candidates.py             # next-ticker candidates from the Nasdaq-100 (2026 range, $10+ history)
python -W ignore prevbig_check.py ALAB         # prior-big-day fade: thresholds, MA stage, long / short, gap fade overlap
PP_LONG=1 python -W ignore pattern_persistence.py ALAB   # long-only pool + buy patterns -> persistence_ALAB_long.pkl
python -W ignore alab_combo.py ALAB            # ALAB default: prior-big-day fade + weak-close buy (needs both pickles)
```

Bars: SIP 5-min from `fetch_bars` (cached), split-adjusted with `sndk_patterns.SPLITS`
(`analysis_scripts/intraday_pattern_dec_2026/sndk_patterns.py`). Patterns enter at the decision bar's close and exit
on a 5-min close past the stop or at the 15:55 bar's close. Cost per round trip = max(15 bps, one $0.01 tick + 5 bps);
`--flat-cost` drops the tick floor (the QBTS tables in sections 1.2–1.4 of the doc were run that way). Sessions whose
prior close (unadjusted for splits) is below `LAB_MIN_PX` (default $10) are skipped; `LAB_MIN_PX=0` keeps them (sections
1–2 of the doc were run without the filter).

| Script | What it does |
| --- | --- |
| `ticker_switch_lab.py TICKER` | How the ticker moves; the pattern library (09:35 drive, first-bar and 30-min breaks, gap go / fade / follow, follow and fade at 10:00–15:00, QQQ direction, VWAP, position in range, 10:30 reversal, 20-day trend), each to the close or with a stop; switching by handover chains and by a 10:00 day state; the hindsight ceiling. `LAB_START` sets the first session. |
| `ticker_oos.py TICKER` | Picks patterns, baskets and switches on the ticker's 2026 sessions only and runs them unchanged on its earlier years. |
| `combine_rules.py TICKER` | The gap-follow and trend-follow rules combined: agree / either / one only, exits, recent-results switching, two slots. |
| `ticker_wf.py TICKER` | **The standard per-ticker run.** A selection procedure fixed in advance (candidates positive in both halves of the fit period, top 3 entries at $10k each), chosen on 2026 and run on every earlier year with all candidates shown; a yearly walk-forward (previous year / all earlier years); the QBTS gap + trend agree rule unchanged. Data from 2020 where the ticker has it. Writes `wf_<TICKER>.pkl`. |
| `stage_wf.py TICKER` | Stage before the open (MA stage, efficiency stage) by year; whether a pattern's result in a stage repeats; monthly walk-forward schemes (last 3/6/12 months, per stage, re-find on stage change, textbook stage map, the agree rule by stage); a hindsight yardstick. Writes `stage_wf_<TICKER>.pkl`. |
| `stage_placebo.py TICKER` | Checks `stage_wf`'s per-stage monthly scheme against random picks and against time-shifted stage labels. |
| `per_trade_watch.py TICKER` | Rules with a high $ a trade (6+ trades) incl. MA-stage subsets, chosen on 2026 and walk-forward; writes the ledger `per_trade_watch_{T}.csv`. |
| `frozen_rules.py TICKER` | Rules from earlier tickers run unchanged: agree, agree on MA-up days, 30-min and first-bar breaks with stops, gap go on MA-up days. |
| `move_capture.py TICKER [YEAR]` | The day's range, best single trade and open → close vs what gap fade, the in-sample top 3 and the hindsight oracle caught. |
| `pattern_persistence.py TICKER` | 520 rules plus the agree rule; `PP_LONG=1` runs it long only with 11 extra buy patterns (adds mean-reversion, calendar, prior-day patterns); rules positive most years with rank per year; steadiness picks on 2020-23 tested on 2024-26; walk-forward. |
| `character_switch.py TICKER [LOOK]` | Does the stock's recent continuation / gap-fill rate persist, and does switching on it pay. |
| `top2_book.py` | Each month, the 2 tested tickers with the best-scoring rule (last 12 / 3 months, t-stat, or each ticker's study rule), traded at $10k; monthly and yearly P&L, `top2_book_months.csv`. |
| `qqq_candidates.py` | Ranks current Nasdaq-100 members by 2026 daily range and counts sessions at or above $10 since 2020; `qqq_candidates.csv`. |
| `prevbig_check.py TICKER` | Fade yesterday's big open → close at 09:35: thresholds 0.6–1.2 ADR, by MA stage, buy vs short side, overlap with gap fade, last 3 months. |
| `alab_combo.py [TICKER]` | ALAB's default: prior-big-day fade + weak-close buy on MA-down days; both trade ($20k on overlap days), one trade a day, buys only; by year and month. |
| `rules_by_year.py [TICKER ...]` | The QBTS rules run on all ten tickers by year (a cross-ticker check; the study itself tests each ticker's rules on its own years). |
