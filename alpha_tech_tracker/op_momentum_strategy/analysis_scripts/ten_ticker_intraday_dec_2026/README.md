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
python -W ignore qqq_bigcap.py                 # Nasdaq-100 big caps by 2026 return and range (needs qqq_candidates.csv)
python -W ignore intraday_gain.py CRWD 2026    # overnight vs intraday gain, by time of day / month / stage, long windows
python -W ignore long_filters.py CRWD          # conditional buy rules by year
python -W ignore strength_long.py CRWD         # buy early strength at 10:00 / 10:30, alone and vs QQQ
python -W ignore ma200_long.py CRWD            # buy rules above / below the 200-day average
python -W ignore crwd_combo.py CRWD            # first-bar-up buy + gap-down buy; CRWD default = their overlap
for t in SNDK CRWV MRNA APP; do python -W ignore extra_rules.py $t; done   # extra_T.pkl: rules rebuilt from the pattern-discovery doc
python -W ignore top3_book.py                  # the default 12-rule book (fixed lab, 19.4), max 3 a day (needs the pickles + extra_*.pkl)
python -W ignore top3_ext.py 3                 # book variants with SNDK / CRWV / MRNA / APP rules (3 or 5 slots)
python -W ignore mrna_addon.py 3               # MRNA candidates added to the 11-rule book
python -W ignore appq_report.py                # APP's QQQ agree rule on every other ticker (needs extra_T.pkl for each)
python -W ignore audit_book.py                 # independent rebuild of the seven rules vs the pickles; 5-min vs daily bars
python -W ignore audit_costs.py                # NBBO quoted spreads at entry / exit for book trades; early-close days
python -W ignore top3_addon.py PLTR            # each PLTR candidate added to the 7-rule book (needs PLTR pickles + trend_feat_PLTR.csv)
python -W ignore trend_day_check.py PLTR       # trend-day features per ticker -> trend_feat_PLTR.csv (run per ticker)
python -W ignore trend_day_report.py PLTR      # which features flag trend days / their direction, pooled over trend_feat_*.csv
python -W ignore spx_scan.py MU PANW ...        # summary over many tickers' persistence pickles (frozen rules, OOS picks, cross-ticker)
cd univ && python -W ignore stage_px.py && python -W ignore gapdown_univ.py   # the cross-ticker rule on the point-in-time universe
```

Bars: SIP 5-min from `fetch_bars` (cached), split-adjusted with `sndk_patterns.SPLITS`
(`analysis_scripts/intraday_pattern_dec_2026/sndk_patterns.py`). Patterns enter at the decision bar's close and exit
on a 5-min close past the stop or at the 15:55 bar's close. Cost per round trip = max(15 bps, one $0.01 tick + 5 bps);
`--flat-cost` drops the tick floor (the QBTS tables in sections 1.2–1.4 of the doc were run that way). Sessions whose
prior close (unadjusted for splits) is below `LAB_MIN_PX` (default $10) are skipped; `LAB_MIN_PX=0` keeps them (sections
1–2 of the doc were run without the filter).

| Script | What it does |
| --- | --- |
| `ticker_switch_lab.py TICKER` | How the ticker moves; the pattern library (09:35 drive, first-bar and 30-min breaks, gap go / fade / follow, follow and fade at 10:00–15:00, QQQ direction, VWAP, position in range, 10:30 reversal, 20-day trend), each to the close or with a stop; switching by handover chains and by a 10:00 day state; the hindsight ceiling. Sessions are cut at the real close (13:00 on half-days); the prior close, ADR, MAs and prior-day features come from a real-session daily series (from 2026-12-22, section 19.4). `LAB_START` sets the first session. |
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
| `qqq_bigcap.py` | Nasdaq-100 members with market cap (cached shares × last close), 2026 return and range; `qqq_bigcap.csv`. |
| `intraday_gain.py TICKER [YEAR]` | Where the year's gain came from: overnight vs intraday, by time of day, month, MA stage, gap, first bar, QQQ; long windows by year. |
| `long_filters.py TICKER` | Conditional buy rules (gap, MA stage, first bar, QQQ at 10:00, late-day strength) by year. |
| `strength_long.py TICKER` | Buy early strength at 10:00 / 10:30 (move in ADR, alone or vs QQQ), to the close or with a stop. |
| `ma200_long.py TICKER` | Buy rules split by the prior close above / below its 200-session average. |
| `crwd_combo.py [TICKER]` | First-bar-up buy + gap-down buy: one trade a day, both trade, and their parts; CRWD's default is the overlap. |
| `top3_book.py` | The default book: each day up to 3 of the 12 ticker rules' signals, earlier entry slots first (09:35, 09:45, 10:00, 10:30), within a slot ranked by mean % a trade so far; fixed $10k / 1/3 of equity / full equity; `top3_book_out.txt`, `top3_book_days.csv`. |
| `extra_rules.py TICKER` | Rules rebuilt from the pattern-discovery doc on this lab's sessions: SNDK / CRWV 09:35 drive, 10:00 gap follow, handover; MRNA gap-up open → close; 09:45 QQQ agree long (+ mirror, stop, baselines) for any ticker → `extra_TICKER.pkl`. |
| `top3_ext.py [MAXPOS]` | The 8-rule book with combinations of the SNDK / CRWV / MRNA / APP rules (section 18.1). |
| `mrna_addon.py [MAXPOS]` | MRNA candidates (gap-up, QQQ catch-up 10:30, 12:00 QQQ direction, 10:30 fade) each added to the 11-rule book (section 17.3). |
| `appq_report.py` | APP's 09:45 QQQ agree long unchanged on 50 other tickers, by ticker and by group (section 17.2). |
| `review_facts.py TICKER` | Per-session facts for the rule review (gap, 09:35 / 10:00 direction, prior-day move, short-sale-restriction state) → `facts_TICKER.csv` (section 19). |
| `rule_review.py` | The book's trades checked for shorts, shorts under the short-sale restriction, stale prior sessions and same-ticker doubles (section 19.2–19.3). |
| `book_fixes.py` | The book with ALAB's double trades merged and stale-prior-session signals dropped (section 19.3; a first estimate, superseded by the lab fix of 19.4). |
| `check_pc.py T1 T2 ...` | The lab's prior close vs the official previous close (Alpaca daily bars) on every traded session (section 19.4). |
| `corr/wave_daily.py` | The wave prod plan (Finding 46) rebuilt per year 2020–26 → `wave_trades_<year>.csv` (run in `corr/`). |
| `corr/corr_check.py` | Daily / weekly / monthly correlation of the book and the wave plan, worst days, and both together on $50k (section 20). |
| `sizing_live.py [--config FILE] [--lab-settings] [--out CSV]` | The book's days by number of trades; the idle slot, the three-trade doubling and other ways to add money at the planned live settings (section 22); `--lab-settings` runs the study's looser settings. Reports in `backtest_result/hgtp_sizing/`. Run from the repo root. |
| `ionq_rules.py scan\|rules\|book` | IONQ (section 23): the 2026-first scan of its rule pool, the book's rules and its two leads, the first lead on the book's tickers, IONQ in the book, slot conflicts, QBTS below $10. `ionq_book.json` = the book's config plus IONQ's rule (study only). Run from the repo root. |
| `intraday_capture.py TICKER` | Overnight vs intraday by year and month, the 2026 move by half hour, and a grid of about 20,000 entry x exit rules picked on one period and tested on another, against random day signs (section 23.5). Run from the repo root. |
| `against_qqq.py [TICKER ...] [--luck N]` | IONQ's second rule (10:00 move against QQQ, followed for two hours): neighbours, sides, months, other tickers; `--luck 40` counts how often random day signs give a rule as steady (section 23.5–23.6). Run from the repo root. |
| `audit_book.py` | Rebuilds the seven rules from raw bars with its own code and compares trade by trade; 5-min open / close vs the daily bar; trades after a dropped session. |
| `audit_costs.py` | NBBO quoted spread (Alpaca SIP) the minute after entry and the last minute for book trades; trades on / after early-close days; `audit_costs.csv`. |
| `top3_addon.py TICKER [MAXPOS]` | The top-3 book's 7 base rules with each candidate rule of a new ticker added: P&L, drawdown, capped days, base trades pushed out, correlation. |
| `trend_day_check.py TICKER` | Per session: daily-chart features known before the open (NR7, inside day, range ratios, squeeze, RSI, MA distance, returns, volume, QQQ, earnings), 10:00 features and trend-day targets; `trend_feat_<T>.csv`. |
| `trend_day_report.py [TICKER]` | From the `trend_feat_*.csv` files: rank correlation of each feature with the day's size and direction (2020–24 / 2025–26), trend-day rates by quintile, the ticker's trend days, and following the 10:00 move by flag. |
| `spx_scan.py T1 T2 ...` | Over many tickers' `pattern_persistence` pickles (both pools): earlier tickers' rules unchanged, high-$/trade picks per ticker on 2020–25 → 2026 and on 2026 → 2020–25, cross-ticker rules picked on half the tickers and shown on the other half. |
| `univ/stage_px.py` | From the ADR-leader study's `bars_v2`: raw and adjusted prior close and the lab's MA stage per ticker-session; `stage_px.pkl`. |
| `univ/gapdown_univ.py` | The confirmed gap-down buy on the point-in-time universe (`leaders_dt/sessions.pkl`, `universe.pkl`): the rule, ADR bands, walk-forward of the band, neighbours, placebo, concentration, capped books. |
| `spcx_book.py [--end DATE]` | SPCX's red day + gap up added to the 12-rule book: P&L, drawdown, months, trades pushed out, correlation, idle-slot and doubled sizing (section 17 of `intra_day_stock_pattern_discovery_dec_2026.md`). |
| `ant_book.py [--end DATE]` | ANT's buy the session added to the 12-rule book: in the 3 slots, at 10:30 on days with free slots or no trades, on a 4th slot; trades pushed out and what a daily slot costs (section 18 of `intra_day_stock_pattern_discovery_dec_2026.md`). |
| `add_ticker_book.py NAME [--end DATE] [--cost BPS]` | MPC's or FTNT's paper rule added to the 12-rule book: in the 3 slots, on a 4th slot, trades pushed out, correlation (sections 20.7, 21.5, 21.6 of `intra_day_stock_pattern_discovery_dec_2026.md`). |
| `fourth_slot.py [--end DATE]` | One extra slot shared by SPCX, FTNT and MPC next to the book, every priority order, with fillers (section 22 of the same doc). |
| `sizing_four_slots.py [--end DATE]` | Idle-slot and doubling plans with the fourth slot: what added money earns by situation, three against four signals, 18 plans by P&L, drawdown, Sharpe and cash (section 22.4). |
| `dell_book.py [--cost BPS] [--end DATE]` | DELL's rules next to the 12-rule book: in the 3 slots, in the shared fourth slot, in a slot of their own (section 23 of the same doc). |
| `dell_swap.py [--rules gap short]` | DELL in the 3 slots in place of each of the 11 tickers, and of two. |
| `dell_crwd_swap.py` | DELL for CRWD, with CRWD at each place in the fourth slot, against the other plans. |
| `dell_sizing.py` | The same plans with the idle-slot and doubling rules; what added money earns on days with and without DELL (section 23.4). |
| `doubling_method.py [--end DATE]` | Three-trade days: money added to all three trades, only to those just opened (the mock engine), or to those open before, at several sizes (section 23.5). |
| `book_by_year.py [--end DATE]` | The current book by year: P&L, average deployed capital and the return on it, with the mock's doubling, the idle split only, and flat $10k (section 27 of the rules doc). |
| `rule_pool.py` | The search space: about 5,600 rules a ticker with their % a trade by day; the book's 13 are in it. Used by the scripts below, all for `research/findings/rule_selection_hindsight_dec_2026.md`. |
| `rule_hindsight.py` | Would the 13 rules be found with 0, 1, 3, 6 or 12 months of 2026, what the search's picks made afterwards, a stability score per rule (section 2). |
| `blind_pick.py`, `intraday_share.py` | Tickers as of 2025-12-31: top 20% of the Nasdaq-100 with five drawn, and the open-to-close share of the 2025 gain. Need the `ALPACA_*` keys; run before the next one. |
| `blind_2025.py [--bps 7] [--intraday .6]` | Rules chosen on data to 2025-12-31, traded through 2026 (section 3). |
| `rule_decay.py` | Luck or decay: rules chosen on every other day; warning signs (section 4). |
| `half_days.py` | The 13 rules on random halves of the days (section 5). |
| `rule_turns.py [TICKER]`, `rule_turns_chart.py [TICKER]` | A ticker's whole rule universe month by month, 2025–26, and its chart (section 6). |
| `chart_regime.py [--show DELL]` | Daily and weekly trend as a way to choose rules (section 7). |
| `why_rules_fade.py [TICKER] [YEAR]` | A ticker's best rules of one year taken apart: days right, best days, quarters, coin-flip check (section 9). |
| `app_red_day_bounce.py` | APP's red-day bounce by year, next to the book's APP rule (section 9). |
| `monthly_best.py [YEAR]`, `pick_month.py`, `percentile_bands.py` | Best rules of each month, picks at every month end, and middle-ranked rules, with what they made next (section 10). The first needs the `ALPACA_*` keys, the last the outputs of `blind_pick.py` and `intraday_share.py`. |
| `rules_to_2024.py`, `top_rules_2024_vs_2025.py` | Rules chosen on 2020–24 in 2025 and 2026; the top 20% of 2024 against that of 2025 (section 11). |
| `intraday_by_year.py`, `daily_trend_direction.py` | Intraday and overnight gain by year; 30 daily and weekly chart readings as the day's direction (section 12). |
| `setup_families.py` | Eleven classic setups with fixed definitions, buy and short, with or against QQQ (section 13). |
| `rule_groups.py`, `group_agreement.py` | The rule pool grouped by idea and likeness; trading when the groups agree (section 14). |
| `own_rule_and_stage.py` | APP's red-day bounce on the other tickers; each ticker's own rules by stage; what tells a rule's next year (section 15). |
| `new_rule.py [TICKER] [START] [END] [--bps N]`, `gap_follow_size.py` | A ticker's best rules of a stretch against the days before and after; gap follow by gap size on 30 tickers (sections 16, CRWV, and 17, BE; MP, GS and LABU: sections 24–26 of the discovery doc). `LAB_FILL=1` keeps the days of thinly traded tickers with a 5-min bar without a trade. |
| `steady_rule.py [TICKER] [START] [END] [LAST] [--bps N]` | Rules good in a stretch and in most half-years before it, whether that way of picking works, and the best one in detail (section 17: BE's downtrend short, on paper). |
| `midday_rules.py` | Rules that enter every half hour from 12:00 to 14:30 ET, for LABU, MP and GS and for all 15 tickers (section 27 of `intra_day_stock_pattern_discovery_dec_2026.md`). |
| `midday_dip.py` | The one that held up, the dip under VWAP in an uptrend: by entry time and ticker, the steadiness check, next to the book and in the fourth slot (section 27). |
| `midday_shorts.py` | Shorts entered every 15 minutes from 13:00 to 14:45 ET: nothing worth trading (section 27.4). |
| `ftnt_up_waves.py` | FTNT in its two 2026 up waves: first bar up, dips, and conditions that an up wave has started (big gap up, 200-day retake, above the 20 / 50 / 200-day averages); luck check, 14 other tickers (section 21.8). |
| `ftnt_retake_book.py` | FTNT's default plus the 200-day retake rule in the fourth slot and in the 3 slots (section 21.8). |
| `gap_down_prior_day.py [LAST]` | The gap-down buy after a down day against after an up day, on BE and the 11 other book tickers, and its last trades with their tag (section 18). |
| `rule_health.py [--plant 60]` | Can a rule's health or a cycle be seen with the data of the time: 19 metrics, states, how long a dead rule goes unnoticed (section 19). |
| `rule_health_book.py [--end D]` | The same for the engine's current 14 rules: states, pausing a rule, cycles, alarms, today (section 19), and the steadiness table of the monthly log (section 20). |
| `rule_bounce.py [--plant 60]` | Which rules come back after a slump: nine signs known at the time (section 20). |
| `recent_review.py [--start D] [--end D] [--md]` | Are the 13 rules fading: a stretch against each rule's own record, and the tables of `research/findings/high-grow-engine-rules-eval-log.md`. |
| `be_check.py [--end DATE]` | BE's gap fade by side, year and month, its last trades against earlier runs, pause limits per side, and the book with BE both ways, buying only, shorting only or left out (section 25). Counts BE's shorts although the config only buys. Run from the repo root. |
| `rules_by_year.py [TICKER ...]` | The QBTS rules run on all ten tickers by year (a cross-ticker check; the study itself tests each ticker's rules on its own years). |
