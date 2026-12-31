# CLAUDE.md — op_momentum_strategy

Context guide for Claude when working in this directory.

---

## What This Module Does

Intraday opening-range momentum strategy for options trading. Each morning it:
1. Scores all tickers in a 16-ticker pool using a rolling 60-day backtest
2. Picks the top 3 by composite score
3. Fires a BULLISH or BEARISH signal after the opening range closes
4. Buys a weekly ITM option (CALL or PUT) and manages exits until EOD

The same signal logic drives both **live trading** (`trade_engine.py`) and **backtesting** (`op_momentum_selector_backtest.py`). Multiple non-overlapping intraday windows (morning + afternoon) are supported with sequential capital recycling.

---

## File Map

### Core Strategy

| File | Purpose |
|---|---|
| `op_momentum_backtest.py` | Core backtest engine: `run_backtest()`, `fetch_bars()`, `build_bearish_regime_dates()`, `_stitch_cache()` |
| `op_momentum_selector.py` | Live top-N picker: `select_top_n()`, `score_ticker()`, `compute_ticker_stats()`, CLI |
| `op_momentum_selector_backtest.py` | Multi-day selector simulation: `run_selector_backtest()`, `_apply_capital_flow()`, CLI |

### Live Trading

| File | Purpose |
|---|---|
| `op_momentum_trade_engine.py` | CLI entrypoint + daemon (run/start/stop/status/restart), log rotation; `--strategy wave-setups` runs the wave strategy engine instead of the OR engine (`cli/wave.py`) |
| `trade_engine.py` | `OpMomentumTradeEngine` orchestrator + `TickerSelector` (top-N ranking) |
| `signal_engine.py` | `LiveSignalEngine`: 5-min bar aggregation, opening-range signal detection; bar source injected via `MarketDataClient` |
| `position_monitor.py` | `PositionMonitor`: intraday stop/exit loop (hard stop, trailing MA, EOD) |
| `order_executor.py` | Order placement with limit→ask/bid escalation and market fallback |
| `accounts.py` | Named broker accounts for engines with an account of their own (`--account NAME`, also in `fetch_broker_pnl.py`): reads `accounts.json` (never in git), checks `--live` and the broker's account number, no fallback to other keys |
| `order_submit.py` | Sends a stock order without ever sending it twice: an ID before sending, a broker lookup after a lost answer, `OrderUnresolvedError` when that fails too |
| `wave_strategy_runner.py` | `WaveStrategyRunner`: the wave strategy engine (`--strategy wave-setups`). Trades the wave setup monitor's intraday signals with stock orders: $balance / slots a trade, skips when slots or balance are used, closes on the strategy's exit intents through `PositionMonitor._close_position`, mock fills at the strategy's prices; own log, state, PID and trades CSV (`logs/wave_strategy_engine*`). See `guides/WAVE_STRATEGY_ENGINE_GUIDE.md` |
| `cli/wave.py` | Builds and runs the `WaveStrategyRunner` from the engine's arguments (config + short tickers, SIGTERM = stop with the state kept) |
| `wave_strategy/` | The wave setup strategy shared by the monitor and the engine: `strategy.py` (`WaveSetupStrategy`, decisions as intents, `state()` / `restore()`), `feed.py` (`BarFeed`: warm-up, 5-min bars, refetch, backfill, watchdog), `intents.py`, `trades.py` (`evaluate_setup`), `specs.py` (config), `session.py`, `bars.py`, `drive_gate.py` (the engine's `--drive-long-gate`: 2-slot drive long on days the picks' drive long made money, Finding 49), `qqq_sleeve.py` (the engine's `--qqq-sleeve`: idle cash in QQQ while it trends up, Finding 50) |
| `high_growth_patterns/` | The high-growth ticker patterns strategy (`--strategy high-growth-ticker-patterns`; never run on a paper or live account yet): `strategy.py` (entry times, orders, stops, close), `rules.py`, `book.py`, `config.py`, `trades.py`, `ranks.py`, `journal.py` (decision log), `heartbeat.py` (cron check that the engine runs and its bars come in). See `guides/HGTP_ENGINE_GUIDE.md` |
| `cli/strategies.py`, `cli/hgtp.py` | What the command line knows of each strategy (files, flags it uses, stop wait); the high-growth engine's start-up checks and runner |
| `accounts.py` | Named broker accounts (`accounts.json`, `--account`): the account number and paper / live are checked with the broker, no fallback to other keys |
| `strategies/runner.py` | `StrategyRunner`: runs any strategy that follows `strategies/base.py` (session loop, bars, even slots, orders, closes and retries, broker checks, state, trades CSV, reports back to the strategy); `WaveStrategyRunner` is a subclass |
| `strategies/base.py` | The `Strategy` protocol a strategy follows, with `Universe`, `SessionContext` and `Report` |
| `strategies/` (the rest) | `slots.py` ($ a trade), `additions.py` (idle or backup money into open positions), `daily_context.py` (values known before the session opens), `checks.py` (short-sale restriction, possible split, pause file, the broker's flags), `exits.py` (timed exit, after-hours exit), `broker_side.py` (what the broker holds and what became of an order), `history.py` (split-adjusted Alpaca history, cached per day), `sim_broker.py` (simulated broker that can misbehave, for replays and tests) |

### Support Modules

| File | Purpose |
|---|---|
| `config.py` | Constants, Alpaca credentials loader, Telegram/SMS `_notify()` helper |
| `models.py` | Shared dataclasses: `ActivePosition`, `SignalEvent`, `_FiveMinBar`, `WindowConfig`; `_D()`, `_stock_bid_ask()` |
| `contract_selector.py` | `TimePremiumContractSelector` (live default), `ITMOptionContractSelector` (legacy), `_fetch_contracts_with_expiry_fallback()` |
| `option_price_monitor.py` | Background bid/ask/intrinsic/time-value snapshots + `get_fair_price()` pricing advisor |
| `option_fair_price_tester.py` | Live paper-account shadow-test for `get_fair_price()` — buys, places limit sell, escalates, records fills to CSV |
| `position_sizer.py` | `PositionSizer`: `compute()` for options, `compute_stock()` for stock sizing |
| `reversal_watch.py` | `ReversalWatch`: one ticker's bar-by-bar wave replay (as `analyze_bars` builds it) that flags candidate wave lows/highs and the piercing / dark cloud, push and confirmed long tail candles on them, the three patterns that marked real wave extremes best in `research/ticker_characteristic/`; feeds the wave setup monitor's reversal alerts |
| `short_setups.py` | Down-market shorts for the wave setup monitor: `gate_status` (QQQ previous close below its 50-day MA by default; opt-in `qqq-ma50-down10` and `qqq-ma200`, Finding 41), `RallyTracker` (bar-by-bar wave replay reporting confirmed rally highs), `RetestShort` (sell limit at the retest of the last rally high, trailing stop; opt-in), setting constants for the drive short + re-entry and overnight short the monitor runs. Ticker-tuning doc, Finding 37 |
| `signal_stats.py` | Start-up alert text for the wave setup monitor: drive long and overnight (ma200) win rate / average over the last 10 sessions pooled over the 21 setup-tape tickers, and day by day for the last 3 sessions over the monitored tickers; same trades as `wave_risk_reward_backtest` |
| `bar_recorder.py` | `BarRecorder`: records live 1-min and 5-min bars to CSV during trading sessions |
| `trend_filters.py` | Opt-in daily trend filters for the wave setup monitor and scripts: `market_trend` (QQQ above its 200-day MA and up over 10 sessions: the overnight filter, best over 2020 / 2022 / 2025 / 2026), `ticker_trend` (10-session high above the 10 before: the pullback filter, mixed), the `overnight_rule` / `pullback_rule` decisions with their reasons, and `session_flags` (each session from the close before it). Off by default. Ticker-tuning doc, Finding 40 |
| `wave_setup_monitor.py` | Alerts-only daemon (`config`/`run`/`start`/`stop`/`status`/`restart`) for each ticker's top wave_risk_reward setups from a setup report: streams 1-min bars through the trade engine's `--market-data-source` switch, builds 5-min bars, re-runs `analyze_bars` per setup in a process pool, and sends BUY/SHORT, SELL/COVER (backtest exit rules), close (MOC) and overnight next-open alerts via `_notify` + `logs/wave_setup_alerts_<date>.csv`, plus information-only `LOW?`/`HIGH?` reversal-candle alerts (`--reversal-patterns`, `--no-reversal-alerts`), a start-up drive long / overnight win-rate alert (`signal_stats.py`, `--stats-tickers`, `--no-signal-stats`), and down-market SHORT alerts on sessions the gate allows (`short_setups.py`: drive short + re-entry and overnight short by default, retest opt-in; `--short-gate qqq-ma50|qqq-ma50-down10|qqq-ma200`, `--overnight-short-gate`, `--short-setups`, `--short-tickers`, `--no-short-setups`), opt-in drive long options (`--drive-trail` RAISE STOP to each new dip low, `--drive-reentry` one BUY back above the stop-out level), and opt-in daily trend filters (`trend_filters.py`, `--trend-filters overnight pullback`, decided at start-up, one alert listing what is off). State in `logs/wave_setup_monitor_state.json`. `config --refresh --types long overnight --min-trades 3` rebuilds the config weekly from the trailing 3 months (the recommended recipe). See `guides/WAVE_SETUP_MONITOR_GUIDE.md` |

### Documentation Structure

Docs are organized into six folders. `FINDINGS.md` and `README.md` stay at the top level as primary entry points.

```
op_momentum_strategy/
├── FINDINGS.md          ← master backtest findings index (primary research log)
├── README.md            ← live trade engine setup and daily timeline
│
├── guides/              ← how to use scripts, engines, and helpers
├── dev/
│   ├── active/          ← in-progress dev plans and design notes
│   └── done/            ← completed implementations
├── research/
│   ├── findings/        ← narrative research docs and sweep results
│   ├── params/          ← parameter tuning and walkforward studies
│   ├── ticker_selection/← win-rate backtest and ticker pool research
│   ├── ticker_characteristic/ ← one page per ticker: candle patterns at wave lows/highs, ticker-specific results (AMD, APP, CRWV, MDB, MRNA, SNDK, SNPS; README compares them)
│   ├── windows/         ← trading window experiments (M1/M2/A1/A2 sweeps)
│   ├── regime_analysis/ ← year-by-year screener analyses (2016–2026)
│   └── experiments/     ← specific experiment results (reentry, noise, replay)
├── bugs/                ← active bugs (BUGS.md) and known live engine gaps
├── pnl_history/         ← P&L reference and live trade performance records
├── retrospects/         ← monthly retrospectives
└── backtest_result/     ← raw .log output files from backtest runs (data, not docs)
```

**Key docs by category:**

| Path | Purpose |
|---|---|
| `guides/STRATEGY_GUIDE.md` | Strategy methodology, signal rules, exit rules |
| `guides/TRADE_ENGINE_DESIGN.md` | Architecture and design of the live trade engine |
| `guides/WIN_RATE_SELECTOR_MODE.md` | All params and examples for `--selector win-rate` mode |
| `guides/NEW_WINDOW_GUIDE.md` | 8-step process for evaluating and adding a new intraday window |
| `guides/PNL_AUDIT_GUIDE.md` | How to run and interpret the P&L audit scripts |
| `guides/LIVE_PNL_CALCULATION_GUIDE.md` | How to compute daily/weekly/monthly broker-truth P&L via `fetch_broker_pnl.py`, bypassing engine log gaps |
| `guides/REPLAY_VALIDATION.md` | Replay vs backtest validation process |
| `guides/TICKER_SELECTION.md` | Ticker pool selection criteria and history |
| `guides/INTRADAY_LEG_ANALYSIS_GUIDE.md` | How to run `daily_longest_leg.py` (daily routine, top up/down legs for a day) and `intraday_leg_timing.py`; flags, output columns, caveats |
| `guides/WAVE_SETUP_MONITOR_GUIDE.md` | How to configure and run `wave_setup_monitor.py`: config from a setup report, alerts and their timing (MOC cutoffs), data sources, state/restarts, differences from the backtest |
| `guides/WAVE_STRATEGY_ENGINE_GUIDE.md` | How to run the wave strategy engine (`op_momentum_trade_engine --strategy wave-setups`): mock / paper / live, flags, sizing and exits, files, restarts, the EC2 mock cron and daily parity check, differences from the monitor |
| `guides/HGTP_ENGINE_GUIDE.md` | How to run the high-growth ticker patterns engine (`--strategy high-growth-ticker-patterns`): set-up, mock / paper / live, config, pause and stop rule, daily report, files, alerts, proposed cron |
| `guides/WAVE_RISK_REWARD_GUIDE.md` | How to run `wave_risk_reward.py`: waves, consolidation boxes, breakout/fade signals, R/R and regime switch; every option, chart and console output. Findings in `research/findings/WAVE_RISK_REWARD_FINDINGS.md` |
| `guides/NEW_NODE_SETUP_GUIDE.md` | How to set up a server that runs the engines from cron: move a running node or build a fresh one, tests that cannot trade, the switch, first session, going back, private backup |
| `guides/BACKTEST_VS_LIVE.md` | Structural differences between backtest and live engine |
| `research/params/overview.md` | When/how to re-tune params & scoring: 5-step protocol, validation gates |
| `research/ticker_selection/WIN_RATE_SELECTOR_BACKTEST.md` | Full 2018–2026 backtest results for win-rate selector |
| `research/regime_analysis/MASTER_REGIME_SUMMARY.md` | Aggregated regime summary across all years |
| `research/experiments/OR_WINRATE_STRATEGY_STUDY.md` | 8-year stock study of OR-direction + trailing-win-rate entries: best configs, cost sensitivity, 7 robust findings, negative results (put/call untestable, MA confirm hurts, adaptive trailing loses), and 5 harness defects found and fixed |
| `pnl_history/PNL_HISTORICAL_REFERENCE.md` | Historical P&L reference across live trading sessions |
| `bugs/BUGS.md` | Active and pending bugs |

### Analysis Scripts (`analysis_scripts/`)

**Before writing a new analysis script, check this folder first.** Many ad-hoc questions about backtest behaviour, fill models, selector picks, and per-trade decomposition already have a script — reuse or extend rather than duplicate.

| Script | What it answers |
|---|---|
| `analysis_scripts/verify_1min_fills.py` | "Would 1-min bar detection recover the optimistic-fill P&L?" — re-fills `hard_stop` / `fallback_20pct` exits using 1-min closes within the same 5-min exit bar. Saves per-trade JSON to `logs/verify_1min_fills_<start>_<end>.json`. |
| `analysis_scripts/analyze_big_winners.py` | "Which big-gain (≥0.8%) trades are real vs fill-artifact?" — buckets trades by whether the ≥0.8% gain holds under default 5-min, 1-min realistic, and optimistic fills. Reads the JSON produced by verify_1min_fills. |
| `analysis_scripts/compare_picks_big_winners.py` | "Do optimistic-mode selector picks produce more genuine winners?" — runs default + optimistic backtests, counts genuine ≥0.5% winners by exit reason (primary + REV/BR/BRU legs). |
| `analysis_scripts/analyze_clean_optimistic_pnl.py` | "After removing noise, what's the actual P&L impact?" — runs the optimistic-mode selector but executes its picks with realistic 5-min bar-close fills. Decomposes Raw Optimistic into Selection benefit + Fill artifact. Supports `--min-hold-bars 0/1`. **Use this for honest "money on the table" estimates.** |
| `analysis_scripts/chart_trades.py` | **Standard chart template.** Reads a `--csv-out` trade CSV from `op_momentum_selector_backtest.py` and produces a single PDF (one page per trade) with 5-min candlesticks, OR high/low/midpoint lines + OR window shading, entry/exit markers, SMA 20/50/200, and volume overlaid on the price chart (twin y-axis, bottom 25%). Edit the CSV path and date filter in `main()` and run from the project root. Output goes to `charts/<name>.pdf`. |
| `analysis_scripts/ticker_lifecycle.py` | **Ticker lifecycle dashboard.** Shows where each ticker in a pool sits in its win-rate selection cycle: streak length, 20-day EOD win rate, WR trend (vs 10 days ago), +15m WR, and lifecycle phase (HIBERNATING / RE-ACTIVATING / ACTIVE / MATURE CYCLE / QUALITY FADE / CLIFF EDGE). Optionally parses replay logs for P&L-per-selection density. Supports `--timeline` for an ASCII █/· per-day selection grid. See `WIN_RATE_TICKER_SELECTION_AND_LIFE_CYCLE.md §9` for full usage. |
| `analysis_scripts/ticker_stats_report.py` | "For each ticker, what happens after the OR closes above/below its midpoint?" — splits sessions into bull/bear by the opening-window close, then reports follow-through rate, avg/best max favourable excursion, and 15:50 win rate with avg/best/worst return (signed with the setup). Also prints monthly option OI call/put ratios at several strike bands, opening-window volume vs its own 20-session baseline, and 20-session range%/drift% stats with an optional histogram PDF. Defaults to `--feed sip`, clamped to the last completed session. |
| `analysis_scripts/or_winrate_pc_backtest.py` | "Does an OR-direction entry on high-win-rate tickers make money as stock?" — selects top-N by trailing 10-session 15:50 win rate, enters long/short on the OR-midpoint break at 09:45, exits on a percent hard stop, an MA trailing stop on 5-min closes (optionally switched by daily-MA-stack regime), or a configurable time exit. Gates: prior-close benchmark regime, rolling-ADR distance from the daily MA20, OR volume vs its own 20-session baseline, OR range. `--cost-bps` charges round-trip friction. See `research/experiments/OR_WINRATE_STRATEGY_STUDY.md` before changing defaults. |
| `analysis_scripts/daily_longest_leg.py` | "When does each day's biggest clean move happen?" — hindsight scan that finds each session's largest up and down leg with ≤32% give-back (5-min closes by default), then reports start/end zone shares, median start/end/duration, move × ADR per ticker, and the day's top-N up/down legs with start/end time, % and $ move vs each ticker's prior-5-session average (`--date`, `--top`, `--avg-sessions`). See `guides/INTRADAY_LEG_ANALYSIS_GUIDE.md`. |
| `analysis_scripts/intraday_leg_timing.py` | "Which time of day pays for entering fast moves?" — finds every leg reaching ≥0.25× ADR within 15 min, runs it to a 20% give-back, and scores a confirmation entry by 15-min start bucket and zone (`capt/sess`). Use `--retrace-basis close`. See `guides/INTRADAY_LEG_ANALYSIS_GUIDE.md`. |
| `analysis_scripts/best_entry_window.py` | "For these tickers over the past N sessions, what time of day is best to buy or short, and which move with or against QQQ?" — enters long and short at every 5-min bar (target 0.5x ADR, stop 0.25x ADR), reports run, success rate and P&L by 30-min window vs the all-day average, correlation / beta / up-day and down-day moves vs `--benchmark`, and a walk-forward check (`--check-sessions`) of whether the best window persists (it does not: +0.00x ADR a trade). See `guides/INTRADAY_LEG_ANALYSIS_GUIDE.md`. |
| `analysis_scripts/wave_risk_reward.py` | "Where are the consolidations, breakouts and risk/reward right now?" — replays regular-hours 5-min bars bar-by-bar through `wave.Wave` (waves end at each session close, stats carry across sessions), adds MA 8/20/50/200, finds consolidation boxes from trailing runs of small waves, flags breakout (long) / breakdown (short) closes (gap-labelled on the session open; same-session repeats near the fired edge suppressed via `--repeat-overlap-bars`), and computes long/short R/R per bar (stop = `--box-stop-ratio` x box height back inside the box from the breakout edge, default 0.2, or the last swing without a box; target = max(box height, median wave size)). Boxes ≥ `--reversion-box-bars` (default 6) average in-box bar lengths tall trade as a range: fade the edge zone toward the opposite edge (stop 1 bar length outside), and a close past that stop fires a stop-and-reverse breakout/breakdown with its stop back at the box edge (only with `--stop-and-reverse`, off by default). `--regime-switch ma-stack` (default) gates signals by the 5-min MA stack: trend up (MA8>MA20>MA50>MA200) fires only breakouts, trend down only breakdowns, range only fades. `--opening-drive both|long|short` (off by default) adds a first-bar signal: green bar → drive long, red → drive short, stop at the bar's extreme. `--wave-pullback both|long|short` (off by default) buys the bounce after a strong wave (≥ `--strong-wave-ratio` × median) pulls back into its 38.2–61.8% retracement, stop 78.6%, target the impulse extreme — the most consistent signal so far (longs). `--deep-bounce both|long|short` (off by default) buys the first green bar after a deep down wave (≥ `--deep-wave-ratio` × median), stop below the low, target half way back. `--second-wave long` (off by default) buys the wave module's turn up from a morning dip whose low came 10:15–11:15 — tested negative in every form (ticker-tuning doc, Finding 27). `--overnight-hold always|ma200|ma20-ma200|ma50-rising` (off by default) buys the 15:55 close and exits at the next open — the biggest result so far (AMD ma200: +63.73% 2025, +43.73% 2026; see the ticker-tuning doc, Finding 13). `--no-box-signals` / `--no-gap-signals` turn box or gap signals off. `--regime-switch opening-range` adds a session bias: below the opening range (`--opening-range-bars`, default 3) and within `--max-ma200-distance-bars` of MA200 only shorts box tops, the mirror only buys box bottoms, otherwise ma-stack (tested negative on QQQ/SNDK Jun–Oct 2026, so not the default). Wave minimum size scales with the trailing average 5-min bar range (`--min-wave-bar-ranges`, default 2). Writes an interactive plotly HTML per ticker to `charts/wave_rr/` and prints the latest snapshot (`--tickers`, `--days`, `--lookback-waves`/`--lookback-bars`). See `guides/WAVE_RISK_REWARD_GUIDE.md` and `research/findings/WAVE_RISK_REWARD_FINDINGS.md` (no reliable edge yet). |
| `analysis_scripts/wave_risk_reward_backtest.py` | "Do the wave_risk_reward signals make money?" — one trade per signal (entry at the signal bar's close) with the same signal options as `wave_risk_reward.py`; exits `target`, `target-trail` (stop until the target, then the give-back trail), `giveback` (out after giving back 32% of the best open profit once up 0.25 × risk) or `eod`, or `time` (stop, else sell at `--exit-time`), `--compare-exits`, `--cost-bps`, results by signal type / ticker / month, `--legs` hindsight leg-catch report, `--csv-out`. See `guides/WAVE_RISK_REWARD_GUIDE.md`. |
| `analysis_scripts/wave_risk_reward_scan.py` | "Which setups work for this ticker?" — backtests every wave_risk_reward setup on its own (box breaks/fades/gaps, opening drive, pullback, C1, deep bounce, overnight hold), picks exits on the first half of `--start..--end`, checks them on the second half, and recommends the setups positive in both with their combined result; shows the ticker's overnight vs in-session split. See the ticker-tuning doc, Finding 15. |
| `analysis_scripts/wave_risk_reward_setup_report.py` | "How did every setup do on these tickers, week by week and month by month?" — runs every wave_risk_reward setup with all exits and writes `report.md` (summary, per-ticker overview, setup × exit totals, monthly and weekly tables with fixed exits), `trades.csv` and `summary.csv` to `backtest_result/wave_setups/<start>_<end>/`. |
| `analysis_scripts/wave_setup_walk_forward.py` | "Does re-picking each ticker's top setups from the recent past work going forward?" — from a setup report's `trades.csv`, every `--hold-sessions` it ranks each ticker's setups on the previous `--lookback-sessions` (fixed exits, one per family, money-makers only), trades the top `--top` for the next block with `--capital` per ticker in equal fixed sleeves, and reports $ / % by ticker, month and week vs the hindsight top setups and buy & hold, plus each block's picks. `--keep-until-loss` keeps a setup until it loses over a block, `--types long overnight` limits the setup types, `--min-lookback-pct/-trades` raise the bar. Writes to `backtest_result/wave_setups/walk_forward_<start>_<end>_<lookback>-<hold>/`. See the ticker-tuning doc, Finding 17. |
| `analysis_scripts/wave_setup_selection_research.py` | "Which measures pick setups that keep working, and which conditions should switch them?" — from setup reports' trades.csv builds a weekly ticker x setup dataset (track-record measures, ticker/QQQ conditions known before the week, next-week result) and reports, on a calibration period then a test period: ranking measures, conditions by setup type, rules R0–R3 (R1 = long + overnight only, the recommended recipe) and momentum ticker filters; `--exclude`, `--clip`. See the ticker-tuning doc, Finding 18. |
| `analysis_scripts/wave_drive_fade_variants.py` | "Does fading the opening drive work under some condition?" — simulates every first-bar drive fade (short after green, long after red) for each exit and stop cushion, tags it with conditions known at 9:35 (5-min MA200 stretch, daily MA50/MA200 trend, 20-day return, first-bar size, gap), ranks filter variants on a calibration period and prints their test result. Finding 19: none held up. |
| `analysis_scripts/wave_setup_vs_buy_hold.py` | "How would drive long + overnight hold have done on this ticker vs just holding it?" — for one ticker and one or more `--period START:END`, fetches split-adjusted SIP 5-min bars and reports P&L, return and max drawdown of buy and hold against drive long (first-bar-low stop and a wider `--avg-bar-stop` x average 5-min bar stop), the overnight hold (above MA200, every night, every night including earnings nights) and every combination; `--size` per trade (not compounded), `--cost-bps`, `--csv-out`. Single-ticker checks, not a selection rule — see the ticker-tuning doc, Finding 30, on hindsight in ticker lists. |
| `analysis_scripts/wave_capture.py` | "How much of the ticker's daily range does each setup catch, and does re-picking setups every 2 weeks (with SNDK/QQQ MA-cross and QQQ-trend events) work?" — from a setup report's trades.csv, scores every intraday setup x exit by net $ / the ADR known before the open (0 on quiet sessions) and the share of the day's waves caught, then walks forward: every `--hold-sessions` the best by `--lookback-sessions`, with variants that re-pick or step aside on events. Writes `backtest_result/wave_capture/<ticker>_<start>_<end>/`. Ticker-tuning doc, Finding 31. |
| `analysis_scripts/wave_rider.py` | "Can a setup ride more of the day's waves?" — long-only riders on a bar-by-bar wave replay with looser settings (min length 3/5/7, retrace 23.6/38.2%, min size 1.5/2/3 avg bars): drive, turn, higher-low, drive-ride, trail, drive-trail; reversal-candle entries from `ReversalWatch` (close / trail / HIGH? exits, drive + reversal legs); a 10:30 day-type switch (net move, efficiency); limit entries at VWAP / 5-min MA20 / the dip; drive long re-entry above the stop-out level or the entry. Scores ADR capture, chooses settings on `--calibration`, reports `--test`; rescales 5-min sessions that aren't split-adjusted. Findings 32–35. |
| `analysis_scripts/ticker_setup_check.py` | "Where does this ticker's move come from, and how did drive long / drive-trail / re-entry / the overnight hold do on it?" — per ticker over `--start`..`--end` (split-adjusted, 5 bps): intraday vs overnight gain, up-session and up-gap rates, average move and worst gap for the window and the last 20/60 sessions; each setup's trades, win rate, total and drawdown; where drive long's open-to-close moves went (skipped days, first bar, after the stop-out, kept); a one-row-per-ticker summary. Descriptive: the past split did not predict next month's better family (Finding 36). |
| `analysis_scripts/setup_portfolio_check.py` | "How would $10k split across these tickers have done with the monitor's legs?" — per ticker (capital / tickers per trade, one position at a time, not compounded, 5 bps): drive long, drive-trail, drive + re-entry, both, the gated drive short + re-entry and overnight short (QQQ below its 50-day MA), the overnight long (`--overnight-mode ma200|always`) on the other sessions — a generic mix where every ticker runs every leg, not the configured monitor; plans combining them (monitor rules per drive variant, each variant alone and with the gated drive short, overnight long alone, drive + overnight long) with trades, win rate, P&L, return and drawdown, buy and hold, and $ by ticker and leg. `--short-gate` / `--overnight-short-gate` take the monitor's gates; `--trend-filters overnight` applies the monitor's overnight trend filter to the overnight long. Ticker-tuning doc, Finding 38. |
| `analysis_scripts/wave_monitor_replay.py` | "Does the monitor / engine still alert and trade the same?" — replays recorded sessions (`fetch` a bundle, `warm` the evaluation cache) through the wave setup monitor on a fake clock, or with `run --engine` through the `WaveStrategyRunner` (mock fills), with optional `--restart-at` restarts; `compare` byte-compares two runs, `parity` checks the engine traded every intraday entry / exit the monitor alerted. Baseline in `backtest_result/wave_strategy_refactor_baseline/`. See `guides/WAVE_STRATEGY_ENGINE_GUIDE.md` |
| `analysis_scripts/hgtp_replay.py` | "What did the high-growth ticker patterns book make, and does the engine trade the same?" — `book`: the backtest over the study's cached bars (2020 to 2026-12-18), with the lab's or the live settings, additions; `run`: the engine day by day with mock fills or `--broker sim`, optional `--restart`s, compared with `book`; `--logs-out` writes the engine's files. See `guides/HGTP_ENGINE_GUIDE.md` |
| `analysis_scripts/hgtp_report.py` | "How is the high-growth engine doing?" — from its trades CSVs and decision logs: rules against their backtest, additions apart, fills, the stop rule (`--enforce` writes the pause file, `--reviewed` clears it), `--recompute DAY` on Alpaca's bars, `--broker`, `--character` |
| `analysis_scripts/hgtp_evaluate.py` | "Would each rule get the same rank today?" — every rule again on the cached bars, by year, with other slot counts, and `--write-config` for a new config with new ranks |
| `analysis_scripts/hgtp_crash_pause.py`, `hgtp_puts.py` | The studies of a crash pause and of puts for restricted shorts, both rejected: `research/findings/hgtp_crash_pause_and_puts_dec_2026.md` |
| `monitor_configs/` | Dated copies of the wave setup monitor configs that ran in prod on EC2 (and proposed ones), with a README history of tickers, setups, how each was picked, the cron flags and backtest results. Add a file whenever prod changes. |
| `replay_simulater/build_replay_simulater.py` | Builds the replay simulater page (`replay_simulater_template.html`): past sessions replayed bar by bar with the wave setup monitor's alerts (setup report trades at the fixed exits for a config's or `--tickers`' setups, plus the drive short on `--short-gate` days), 5-min candles with the previous session, VWAP and the 9 / 20 / 50 / 200-bar MAs; the player buys, shorts, closes or holds each bar and the page scores them against the system at the close. `--sessions sample|all`, `--report-dir` to reuse a setup report. See `replay_simulater/README.md`. |
| `analysis_scripts/drive_daily_wave_check.py` | "Does the opening drive work on this ticker, and does the daily wave model help it?" — per ticker (split-adjusted SIP 5-min, fetched and cached in `market_data/cache/drive_daily_wave/`): drive both ways held to the close (stop on a close past the first bar's extreme), the daily bars replayed through `wave.Wave` (`--wave-settings LEN:BOUNCE:MIN_CHG`, trend = previous close vs the last completed wave's end), compounded books with / without the daily wave or the 10-session return as a direction filter, long only, open → close and buy and hold, drive bps with vs against each direction, and the overnight / intraday split of buy and hold; `--periods year|half`, `--cost-bps` (default 2), `--csv-out`; a summary row per ticker. Results: `research/findings/sndk_5min_patterns_2025_2026.md`. |
| `analysis_scripts/ticker_screen.py` | "Which tickers should the monitor watch this month?" — active NYSE / Nasdaq stocks (no funds, price ≥ $10), the top `--top-volume` (150) by 126-session median dollar volume with a 60-session average daily range ≥ `--min-range` (4%), ranked by their last `--lookback` (63) sessions of drive long + overnight long behind the overnight trend filter; prints the passers (with the drive short + re-entry every day and on its gated days as information; `--rank-shorts gated|all|switched` adds it to the score; `switched` only while QQQ is below its 200-day MA, Finding 44) and the top `--picks` (5), `--write-config` writes a monitor config (`drive long` + `overnight always`). Monthly, it made money in 2020, 2022, 2023, 2025 and 2026 (Finding 42). |
| `analysis_scripts/ticker_screen_walk_forward.py` | "How would the monthly ticker screen have done in a past year?" — replays `ticker_screen` at each month's first session on the bars before it (screen, 63-session ranking, top 5 held for the month, $10k split five ways), with per-ticker trades cached under `backtest_result/ticker_screen_walk_forward/`; prints each month's picks and P&L and a per-year summary (`--years`, plus the screen's options). Universe = today's listed stocks (survivorship for early years). Finding 42. |
| `analysis_scripts/monthly_process_walk_forward.py` | "How would the whole monthly process have done?" — each month `ticker_screen`'s top 5 (via `ticker_screen_walk_forward`), each pick's setups from the monitor's config refresh (top 3 long / overnight over 63 sessions), traded with the monitor's rules (overnight trend filter, drive short behind `--short-gate`, overnight short behind `--overnight-short-gate`, `off` to drop one); compares six plans (fixed vs refreshed setups × both shorts / drive short / none) as traded, capped at `--max-positions` (default 10, $20k) and with `--extra-cost-bps` / `--borrow-bps` (off by default), with the capital in use (average and peak) and the return on it; hindsight removed (delisted stocks in the universe, raw-price $10 floor, split-night trades dropped, in-sample years marked). Setup report and short trades cached under `backtest_result/monthly_process/<year>/`. Finding 43. |
| `analysis_scripts/monthly_picks_charts.py` | "What did the monthly process pick, and how did each pick trade?" — for one `--year` of `monthly_process_walk_forward` (fixed setups + gated drive short, switched ranking, capped), a PDF page per monthly checkpoint with the picks on daily candles (MA 8/20/50/200, held month shaded, stock % and strategy $ per pick), plus the monthly P&L and capital in use. Finding 46. |
| `analysis_scripts/trend_filter_check.py` | "Would the monitor's trend filters have helped here?" — for setup report trades.csv files (one per window), the filtered setups' trades at the fixed exits (pullback long / C1, overnight always / ma200) split into kept / dropped by the filter at the previous daily close: trades, % per trade and sum, per window and pooled (Finding 40). |
| `analysis_scripts/earnings_calendar.py` | "When does this ticker report, and which sessions react?" — Yahoo earnings release times (BeautifulSoup through yfinance's session; yfinance's own `get_earnings_dates` needs lxml), cached 7 days in `market_data/cache/earnings/`; reaction sessions (before open → same session, after close → next) and their eves. Backs `--earnings off|skip|only` in `wave_risk_reward.py`, its backtest, scan and setup report; the overnight hold skips the night into a release by default (`--overnight-include-earnings` to hold through). |
| `analysis_scripts/dt_watch_list_log.py` | **Daily watch-list driver.** Writes `dt_stock_watch_list_log/<as_of>/` containing ticker_stats.txt, watchlist.md (gate state + mechanical long/short candidates), option_open_interest.json and a range% histogram. Follow `dt_stock_watch_list_log/SKILL.md` — the ranking is mechanical and needs a review pass. Pass `--skip-options` with a past `--end`, since Alpaca serves open interest live-only. |
| `analysis_scripts/sweep_*.py` (23 scripts) | Parameter sweeps that shell out to `op_momentum_selector_backtest.py` in parallel via `subprocess` + `ProcessPoolExecutor`. Each script targets one parameter dimension (window timing, stop-pct, stale-cut, regime filter, reversal max bars, etc.) for a specific date range. Invoke from project root so the embedded relative path `alpha_tech_tracker/op_momentum_strategy/op_momentum_selector_backtest.py` resolves. |
| `analysis_scripts/analyze_*.py` (14 scripts) | Ad-hoc trade-log post-processing: weekly P&L distributions, entry slippage, stop-quality analysis, breakeven-hold simulations, short-trade re-entry studies, oracle characteristics, etc. Mostly read live fill logs / cache files and emit summary tables. Some need `config.json` (resolved one level up at `op_momentum_strategy/config.json`) for Alpaca client credentials. |

**Guidelines for new analyses:**

1. **Look here first** — search `analysis_scripts/` for relevant patterns (re-filling exits, comparing selectors, decomposing P&L) before writing new code.
2. **Reuse existing scripts** — if a script almost answers your question, add a CLI flag to it rather than copy-pasting.
3. **Temporary / one-shot scripts** go in `/tmp/` so they don't clutter the repo. If a script proves useful for a second analysis, **then** promote it to `analysis_scripts/`.
4. **Caveat patterns**: see the comments at the top of each script for how it computes timestamps, looks up bars, and handles sub-trade legs (REV/BR/BRU). Alpaca's 5-min bar index is the bar OPEN time; the trade log's `exit_time` is the bar's CLOSE time (= next bar's open).
5. **Findings live alongside scripts**, e.g. `EXIT_FILL_MODEL_1MIN_VERIFICATION.md` summarizes everything those four scripts produced.

---

## Strategy: Signal Logic

**Opening Range (OR)**: first N 5-min bars after market open.
- `OR High`, `OR Low`, `midpoint = (High + Low) / 2`

**BULLISH** — all true after OR closes:
- Close > midpoint (price in top 50% of OR)
- Close > MA20
- Close > MA200 (always required)

**BEARISH** — all true:
- Close ≤ OR Low + 20% × OR range (bottom 20% of OR)
- Close < MA20
- Close < MA200 (only with the `--bearish-ma200` flag; off by default)

The two rules are not mirror images: a long takes a weaker close (top 50%) but must be above MA200; a short
needs a strong close (bottom 20%) and no MA200 test. On bull / inverse ETF pairs this is why shorting the
inverse made far more than buying the bull twin (`research/findings/op_engine_search_2020_2026.md`).
`--close-top-pct` makes the close test symmetric but also moves the hard stop to the far end of the OR.
MAs are on 5-min bars (`op_momentum_backtest.py` `compute_signals_with_backtest`, `signal_engine.py`).

**Exit rules**:
- Hard stop: `--stop-pct` (default 0.15) as fraction of OR range from the breakout side; arms after one bar confirms
- Trailing stop: price crosses MA20 (default) or MA50 (`--trailing-ma`)
- EOD: force-close at 3:55 PM ET

---

## Ticker Pools

Two named pools are available via `--ticker-set`. The active pool is set in `op_momentum_selector.py`.

### V3 — Default pool (17 tickers, `DEFAULT_TICKERS`)

```python
DEFAULT_TICKERS = [
    "SNDK", "APP", "SHOP", "CVNA", "AMD", "META",
    "EXPE", "RH", "FN", "MU", "CRDO",
    "PLTR", "COIN", "CLS", "MSTR", "CRWV", "MRVL",
]
```

V3 replaced V2 in April 2026: removed FANG (structurally weak), NVDA (fading), TSLA (peaked); added CLS, MSTR, CRWV, MRVL. Wins 4 of 6 years and 5-yr total by +8.6pp over V2.

### AT — Actively-trade pool (16 tickers, `ACTIVELY_TRADE_TICKERS`)

```python
ACTIVELY_TRADE_TICKERS = [
    "SNDK", "APP", "SHOP", "CVNA", "AMD", "META",
    "MU", "PLTR", "COIN", "NVDA", "TSLA",
    "RKLB", "ASTS", "HOOD", "MSTR", "NFLX",
]
```

Higher-momentum / higher-volatility set. Includes NVDA and TSLA (excluded from V3). Shared tickers with V3: SNDK, APP, SHOP, CVNA, AMD, META, MU, PLTR, COIN, MSTR.

### Switching pools

```bash
# All three entry points accept --ticker-set {V3|AT}
# --tickers <explicit list> takes precedence over --ticker-set

python op_momentum_selector.py --ticker-set AT
python op_momentum_selector_backtest.py --ticker-set AT --start 2025-01-01 --end 2025-12-31
python -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine run --ticker-set AT ...
```

---

## Confirmed Best Parameters

These are validated across 5+ years and should not be changed without re-running multi-year backtests:

| Parameter | Value | Flag |
|---|---|---|
| Trailing MA | ma20 | `--trailing-ma ma20` (default) |
| Hard stop | 15% of OR range | `--stop-pct 0.15` (default) |
| Opening bars | 3 (15-min OR) | `--opening-bars 3` |
| Regime filter | QQQ MA8 | `--regime-filter --regime-ma 8` |
| Position weights | 50/30/20% by rank | `--weights 50 30 20` |
| Top-N selection | 3 tickers/day | `--top 3` (default) |
| Lookback window | 60 days rolling | `--lookback 60` (default in selector) |

Parameters that are **opt-in only** (off by default, situational):
- `--armed-ma20-exit` — hurts in choppy markets
- `--max-loss-pct` — cap per-trade losses at a % of entry
- `--time-premium-pct-cap` — override default 1% time premium cap (see contract selection below)
- `--trailing-ma-switch` — upgrade trailing stop from MA20 to a faster MA after a profit threshold (regime-sensitive — see Trailing-MA Switch below)

---

## Trailing-MA Switch (fast MA profit-taking)

Tightens the trailing stop from MA20 to a configurable fast MA once the trade reaches a profit threshold. Locks in more of a winner at the cost of stopping out earlier on normal pullbacks.

**Flags** (live engine + backtest, identical semantics):

| Flag | Default | Meaning |
|---|---|---|
| `--trailing-ma-switch {none,after-arm,after-target}` | `none` | When to upgrade. `after-arm`: when favorable move ≥ 1× OR range. `after-target`: when move ≥ `factor × OR range`. `none`: disabled (no behavior change) |
| `--trailing-ma-switch-period N` | `8` | Period of the fast MA (e.g. 5, 8, 10, 13). Replaces MA20; never interacts with MA50 |
| `--trailing-ma-switch-factor F` | `1.0` | OR-range multiplier for `after-target` mode |

**State (per position):** `use_ma_fast` (latched once threshold met — never un-latches) and `max_favorable_move`. Both are persisted in `ActivePosition.to_dict` so behavior survives engine restarts.

**Move reference:** primary positions measure favorable move from OR midpoint; re-entries (reversal/BRE/BRU) measure from entry price. Matches the backtest exactly.

**Exit reason string:** `trailing_stop_ma{period}` (e.g. `trailing_stop_ma8`). Logs and exit-reason CSVs reflect the configured period.

**Regime sensitivity (2025 vs 2026 YTD on Top-2/M1+A1+A2/60-40 weights):**

| Year | Δ Return (after-arm, MA8) | Δ Win rate |
|---|---|---|
| 2025 (full year) | **+30.28 pp** | +4.7 pp |
| 2026 YTD (Jan–May) | **−3.25 pp** | +1.4 pp |

In strong-trend years (2025) MA8 protects winners that would otherwise round-trip; in chop (2026 YTD) it stops out trades the looser MA20 would have ridden back to profit. Do not enable as a default — backtest the year/regime first.

**Example — live engine with MA8 after-arm:**

```bash
python -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine run \
  --window M1 09:30 3 --window A1 13:15 1 --window A2 15:00 1 --morning-split 100 \
  --reversal --bearish-reentry --bullish-reentry \
  --doubledown --doubledown-start 5 \
  --top 2 --rank-weighted-sizing 60 40 \
  --trailing-ma-switch after-arm \
  --trailing-ma-switch-period 8
```

**Example — selector backtest (sweep periods):**

```bash
for P in 5 8 10 13; do
  python alpha_tech_tracker/op_momentum_strategy/op_momentum_selector_backtest.py \
    --start 2025-01-01 --end 2025-12-31 \
    --window M1 09:30 3 --window A1 13:15 1 --window A2 15:00 1 --morning-split 100 \
    --reversal --bearish-reentry --bullish-reentry --doubledown --doubledown-start 5 \
    --top 2 --weights 60 40 \
    --trailing-ma-switch after-arm --trailing-ma-switch-period $P
done
```

---

## Contract Selection: TimePremiumContractSelector

The live engine uses `TimePremiumContractSelector` (in `contract_selector.py`), which selects the shallowest ITM strike where the option's time premium falls at or below a DTE-adjusted threshold:

```
target_premium = (time_premium_pct_cap / reference_dte) * dte * stock_price
```

Defaults: `time_premium_pct_cap=0.01` (1%), `reference_dte=5`.

| DTE | Target premium (stock=$300, cap=1%) |
|---|---|
| 5 (weekly) | $3.00 |
| 4 (Mon entry) | $2.40 |
| 25 (monthly fallback) | $15.00 |

- Scans ITM strikes near-ATM → deeper, batch-fetching all quotes in one API call
- Falls back to deepest ITM when no strike meets the target or quote fetch fails
- Shared weekly → monthly expiry fallback via `_fetch_contracts_with_expiry_fallback()`
- Exposed via `--time-premium-pct-cap` CLI flag

The legacy `ITMOptionContractSelector` (fixed offset) is still available for backtesting or custom use.

---

## OptionPriceMonitor

Two-role module at `option_price_monitor.py`:

**Role 1 — Background collector** (`--collect-option-prices`):
- Snapshots bid/ask/intrinsic/time value every N seconds for all tickers
- Writes `market_data/options_price_data/YYYY-MM-DD/{ticker}_{call|put}.csv`
- Uses `TradeEngineStrikeSelector` (wraps `TimePremiumContractSelector`) to pick the same contracts the engine would trade

**Role 2 — Pricing advisor**:
- `get_fair_price(ticker, symbol, option_type, stock_price)` returns a limit price within bid/ask
- Algorithm: liquid spread (≤15%) + bid ≥ intrinsic → use mid; stale bid or wide spread → `intrinsic + median_time_value_from_cache`; no cache → 20% of spread; always clamp to [bid, ask]

**Tick size — `_quantize_option_price()` (Penny Pilot Program)**:
Most pool tickers are on the CBOE Penny Pilot Program, but not all. Non-pilot tickers require $0.10 ticks at ≥$3 — placing $0.05-increment orders causes exchange rejections and escalation latency.

| Price | Penny Pilot | Standard non-pilot |
|---|---|---|
| < $3.00 | $0.01 | $0.05 |
| ≥ $3.00 | $0.05 | $0.10 |

`ticker_is_penny_pilot(ticker)` resolves the flag; non-pilot tickers are listed in `_NON_PENNY_PILOT_TICKERS` in `option_price_monitor.py`.

**Confirmed non-Penny-Pilot** (source: CBOE Penny Tick Type Report 2026-04-22 + live evidence):
- `CRDO` — absent from CBOE list; confirmed 2026-04-20 (4 live rejections, `required=0.1`)
- `RH` — absent from CBOE list; confirmed 2026-04-21 (6 live rejections)
- `FN` — absent from CBOE list; confirmed 2026-04-21 (2 live rejections)
- `CLS` — absent from CBOE list; Celestica has liquid options but is not enrolled
- `APP` — confirmed 2026-04-28 (6 live rejections across put and call orders, `required=0.1`)

All other V3 pool tickers (`SNDK`, `SHOP`, `CVNA`, `AMD`, `META`, `EXPE`, `MU`, `PLTR`, `COIN`, `MSTR`, `CRWV`, `MRVL`) are confirmed Penny Pilot per CBOE 2026-04-22 report.

When adding a new pool ticker, verify its Penny Pilot status before the first live session. If live fills show `required=0.1` tick rejections, add the ticker to `_NON_PENNY_PILOT_TICKERS`.

**Penny Pilot Audit script (`penny_pilot_audit.py`)**:
Probes each ticker's actual tick schedule against TradeStation's live order placement API. Selects next week's ITM call (same strike logic as `ITMOptionContractSelector`), places a LIMIT order at `floor(mid) + $0.07` — invalid for both the $0.05 Penny Pilot tick and $0.10 Non-Pilot tick — and reads the `RejectReason` to extract the required increment.

**Must be run during market hours (9:30 AM – 4:00 PM ET).** TradeStation queues after-hours DAY orders without tick validation, so the rejection never fires and results are unreliable outside those hours.

```bash
source ~/.pyenv/versions/alpha_tech_tracker/bin/activate
export PYTHONPATH=/Users/victorhuang/work/alpha_tech_tracker

# All DEFAULT_TICKERS + ACTIVELY_TRADE_TICKERS (23 unique):
python alpha_tech_tracker/op_momentum_strategy/penny_pilot_audit.py \
  --tickers AMD APP ASTS CLS COIN CRDO CRWV CVNA EXPE FN HOOD META MRVL MSTR MU NFLX NVDA PLTR RH RKLB SHOP SNDK TSLA

# DEFAULT_TICKERS only (17 tickers, default):
python alpha_tech_tracker/op_momentum_strategy/penny_pilot_audit.py

# Specific tickers:
python alpha_tech_tracker/op_momentum_strategy/penny_pilot_audit.py --tickers APP CLS CRDO FN RH

# Dry-run (contract selection + quote fetch, no orders placed — works any time):
python alpha_tech_tracker/op_momentum_strategy/penny_pilot_audit.py --dry-run \
  --tickers AMD APP ASTS CLS COIN CRDO CRWV CVNA EXPE FN HOOD META MRVL MSTR MU NFLX NVDA PLTR RH RKLB SHOP SNDK TSLA
```

If mismatches are found, the script prints the exact `frozenset` line to paste into `option_price_monitor.py`:
```
  Suggested update to option_price_monitor.py:
    _NON_PENNY_PILOT_TICKERS: frozenset = frozenset({'APP', 'CLS', 'CRDO', 'FN', 'RH'})
```

---

## FairPriceTester (`option_fair_price_tester.py`)

Live shadow-test that validates `get_fair_price()` against a real Alpaca account (paper or live). Useful for measuring whether the fair-price limit achieves fills above the market bid in practice.

**One test cycle:**
1. Select contract — manual `--strike` or via `TimePremiumContractSelector`
2. Buy 1 contract via limit escalation toward ask — re-fetches quote each step:
   - Step 1: limit at mid
   - Step 2: limit at mid + 20% of spread
   - Step 3: limit at mid + 40% of spread
   - … capped at ask; falls back to market only after the ask-level limit also fails
3. Re-fetch stock price after fill to compute an up-to-date intrinsic value
4. Compute `fair_price` via `get_fair_price()` logic — intrinsic is the hard floor
5. If `--floor-at-entry`: raise `fair_price` to at least the entry fill price
6. Place limit SELL at `fair_price`, poll bid/ask every 5s for 15s
7. If unfilled → cancel, market SELL to close; confirm fill within 10s
8. Log `UNCLOSED POSITION` error if sell phase raises an exception (e.g. PDT block)
9. Write `quotes_*.csv` (per-5s bid/ask log) and `summary_*.csv` to `output_dir`

**Pricing safeguards:**
- `fair_price` ≥ intrinsic — never place a sell below exercise value
- `fair_price` ≥ entry fill price when `--floor-at-entry` is set — prevents selling at a loss
- `BELOW INTRINSIC` warning logged + `below_intrinsic=True` in CSV if market fill comes in below intrinsic
- `UNCLOSED POSITION` error logged if the sell phase fails (e.g. PDT rejection) so the user knows to close manually before EOD

**Output files** (written to `market_data/fair_price_test/YYYY-MM-DD/`):
- `quotes_{ticker}_{type}_{ts}.csv` — per-5s quote snapshots + order status + fill fields
- `summary_{ticker}_{type}_{ts}.csv` — one row with entry price, fair_price, fill_method, fill_price, intrinsic_value, improvement_vs_mid, below_intrinsic

**Usage:**

```bash
export PYTHONPATH=/Users/victorhuang/work/alpha_tech_tracker

# --- Paper account (safe for testing) ---
ALPACA_API_KEY=<PK...> ALPACA_SECRET_KEY=<secret> \
python -m alpha_tech_tracker.op_momentum_strategy.option_fair_price_tester \
    --ticker TSLA --option-type call

# Manual strike, floor sell at entry price
ALPACA_API_KEY=<PK...> ALPACA_SECRET_KEY=<secret> \
python -m alpha_tech_tracker.op_momentum_strategy.option_fair_price_tester \
    --ticker RH --option-type call --strike 115 --floor-at-entry

# Run for 2 minutes (multiple cycles back-to-back)
ALPACA_API_KEY=<PK...> ALPACA_SECRET_KEY=<secret> \
python -m alpha_tech_tracker.op_momentum_strategy.option_fair_price_tester \
    --ticker SPOT --option-type call --strike 460 --duration 2

# --- Live account (real money — use with care) ---
source ~/.bash_profile   # loads live ALPACA_API_KEY / ALPACA_SECRET_KEY
python -m alpha_tech_tracker.op_momentum_strategy.option_fair_price_tester \
    --ticker RH --option-type call --strike 115 --floor-at-entry --live
```

**CLI flags:**

| Flag | Default | Description |
|---|---|---|
| `--ticker` | required | Ticker symbol |
| `--option-type` | `call` | `call` or `put` |
| `--strike` | None | Manual strike price; omit to use `TimePremiumContractSelector` |
| `--expiry` | next Friday | Expiry as `YYYY-MM-DD` |
| `--floor-at-entry` | off | Floor the sell limit at entry fill price — never sell at a loss |
| `--live` | off | Use live trading account; omit to use paper account |
| `--duration` | None | Run for N minutes with back-to-back cycles; omit for one cycle |
| `--output-dir` | `market_data/fair_price_test` | CSV output directory |
| `--log-level` | `INFO` | `DEBUG`/`INFO`/`WARNING`/`ERROR` |

**Notes:**
- Paper account keys have a `PK...` prefix; live keys have `AK...`. They are separate accounts with separate endpoints — do not mix them.
- Paper fill simulator only honors market orders — limit fills always time out in paper. The escalation logic is correct for live trading; paper runs are useful for validating flow and CSV output.
- The `no_cache` fair_price branch fires when no historical time-value data exists for the contract (first run of the day). Subsequent cycles on the same contract benefit from the collected cache.
- **PDT risk on live account**: each buy+sell cycle counts as a day trade. Exceeding 3 day trades in 5 days on a margin account under $25k triggers PDT protection and will block the sell order, leaving an open position. Use `--floor-at-entry` so the sell limit is at least at cost basis if you must trade live.

---

## Multi-Window System

The selector backtest supports running multiple non-overlapping intraday windows per day, with capital recycled sequentially between them.

### Current Window Labels

| Label | Config | Entry | EV/trade | Win rate |
|---|---|---|---|---|
| M1 | 09:30 / 3 bars | 9:45 AM | +0.443% | 37% |
| M2 | 09:30 / 1 bar | 9:35 AM | +0.468% | 32% |
| A1 | 13:15 / 1 bar | 1:20 PM | +0.194% | 24% |
| A2 | 15:00 / 1 bar | 3:05 PM | +0.135% | 26% |

### Capital Flow Model

- **First group** (`--morning-split`): simultaneous windows that each deploy `portfolio × split[i]` at the same time
- **Sequential windows**: each inherits all returned capital (principal + P&L) from the prior window via `initial_capital + daily_realized_pnl - total_open_position_cost`
- **Non-overlapping additivity**: M1's cap P&L is identical whether M1 runs alone or combined with afternoon windows — adding windows only adds P&L, never dilutes morning performance

#### Capital return rules per position type (`_rebuild_window_returned`)

| Position type | Identifier | `_window_returned` receives |
|---|---|---|
| Primary | `trailing_arm_price=None`, `is_doubledown_addon=False` | `slot_capital + cap_pnl` |
| Re-entry (reversal / BRE / BRU) | `trailing_arm_price` set | `cap_pnl` only — slot was already counted when primary closed |
| DD add-on | `is_doubledown_addon=True` | `slot_capital + cap_pnl` — full return, because DD pre-deducted its freed slot from `_window_returned` at fire time |

Re-entry watchers are only created for **primary** positions (`trailing_arm_price=None` and `is_doubledown_addon=False`). DD add-ons and re-entry positions cannot spawn further watchers (one level of re-entry per primary trade, matching the backtest).

#### DD add-on watcher cancellation

When DD fires, it cancels all pending re-entry watchers for the stopped-out tickers. This prevents a watcher from claiming the same freed slot capital that DD is about to redeploy. Conversely, if a re-entry watcher fires before the DD check time, that rank's slot is excluded from `open_reentry_ranks` in DD's eligibility scan, so DD doesn't double-count it.

### Recommended Live Configs

| Use case | Config | CLI |
|---|---|---|
| Conservative | M1 + A1 + A2 | `--window M1 09:30 3 --window A1 13:15 1 --window A2 15:00 1 --morning-split 100` |
| Aggressive | M2 + A1 + A2 | `--window M2 09:30 1 --window A1 13:15 1 --window A2 15:00 1 --morning-split 100` |

### Key Backtest Modes

- `--compound` off (default): resets portfolio to $10k each day — use for **strategy edge comparison**
- `--compound` on: carries portfolio over — use for **growth projection**

---

## Scoring Formula (op_momentum_selector.py)

```python
score = entry_vs_mid_pct * 0.50 + avg_win_pct * 0.30 + or_range_pct * 0.20 + or_vol_ratio * 0.00
```

Weights are parameterizable via `--score-entry-weight` and `--score-vol-ratio-weight`; `avg_win_pct` is fixed at 0.30 and `or_range_pct` absorbs the remainder.

Default weights validated by 2026 YTD sweep (entry=0.50/vol=0.00 peaks at +$13,604; each 0.05 shift toward vol_ratio costs ~$300–700):
- `entry_vs_mid_pct`: 0.50 (strongest signal — price position within OR is the best discriminator)
- `avg_win_pct`: 0.30 (historical win rate)
- `or_range_pct`: 0.20 (OR range as % of price)
- `or_vol_ratio`: 0.00 (stored in trade rows for analysis; not used in default scoring)

Tickers with `ev_trade <= 0` are excluded before scoring (negative EV gate).

---

## Cache System (op_momentum_backtest.py)

5-min bar data is cached per ticker at:
```
market_data/cache/{source}_5min_{ticker}_{start}_{end}.json
```

`_stitch_cache()` automatically assembles long date ranges from existing per-year cache files, avoiding redundant Alpaca API calls. Run any single-year backtest first to warm the cache; subsequent multi-year runs stitch automatically.

---

## Log Rotation

Live trade engine logs are written to `logs/op_momentum_YYYY-MM-DD.log` (date stamped at engine startup). A `TimedRotatingFileHandler` rotates at midnight and keeps 30 days. In foreground `run` mode, logs also print to the terminal.

```bash
tail -f logs/op_momentum_$(date +%Y-%m-%d).log
```

---

## Tests

All tests are in `tests/op_momentum_trade_engine/`. Run with:

```bash
PYTHONPATH=/Users/victorhuang/work/alpha_tech_tracker \
  python -m pytest tests/op_momentum_trade_engine/ -v
```

### Test File Map

| File | What it covers |
|---|---|
| `conftest.py` | Shared helpers: `_make_alpaca_client()`, `_make_active_position()`, `_make_signal_engine_with_history()`, `_build_history_df()` |
| `test_config.py` | `_notify()`, `_send_telegram()`, `_load_config()` — credential loading, exception swallowing |
| `test_signal_engine.py` | `LiveSignalEngine` — BULLISH/BEARISH conditions, OR computation, regime filter |
| `test_contract_selector.py` | `TimePremiumContractSelector` (DTE-adjusted threshold, fallback), `ITMOptionContractSelector`, helper functions (`_next_friday`, `_strike_increment`, etc.) |
| `test_position_sizer.py` | `PositionSizer.compute()` and `compute_stock()` — sizing from buying power, window budget override |
| `test_position_monitor.py` | `PositionMonitor` — hard stop arming/exit, trailing MA exit, EOD exit, stock positions; `TestReentryWatcher` — `bars_held` tracking, watcher creation/suppression, reversal priority, trigger firing, EOD cleanup, `trailing_arm_price` gate |
| `test_bar_recorder.py` | `BarRecorder` — CSV creation, header, ET timestamp, per-ticker file separation |
| `test_option_price_monitor.py` | `OptionPriceMonitor`, `TradeEngineStrikeSelector`, `_parse_occ_symbol()`, `get_fair_price()` algorithm |
| `test_trade_engine.py` | `TickerSelector`, `OpMomentumTradeEngine._enter_position()`, signal buffer, rank-weighted sizing, multi-window state; `TestEnterReentry` — `_enter_reentry()` signal direction, hard stop override, trailing arm, rank/window passthrough |
| `test_parse_windows.py` | `_parse_windows()` — CLI window args → `WindowConfig` objects, morning-split fractions; `--ticker-set` resolution logic and arg parsing |
| `test_wave_strategy.py`, `test_wave_strategy_feed.py`, `test_wave_strategy_intents.py` | The shared wave setup strategy, `BarFeed` and intents |
| `test_accounts.py`, `../trade_api/test_broker_flags.py` | Named accounts and their start-up checks; Alpaca's asset flags and extended-hours orders |
| `test_hgtp_strategy.py`, `test_high_growth_patterns.py`, `test_hgtp_additions.py`, `test_daily_context.py` | The high-growth ticker patterns strategy, its rules, book, config and additions, and the prior-session values |
| `test_hgtp_cli.py`, `test_engine_history.py`, `test_hgtp_reports.py` | The high-growth engine's start-up checks and command line; its history client; decision log, report, stop rule, evaluation and heartbeat |
| `test_strategy_runner_orders.py` | `StrategyRunner` against the simulated broker: exits, additions, lost answers, sales by hand, restarts, positions of an earlier session |
| `test_strategy_runner.py` | `StrategyRunner` with a tiny second strategy: reports, refusals, slots, restart catch-up, half days |
| `test_wave_strategy_runner.py`, `test_wave_strategy_cli.py` | `WaveStrategyRunner` (slots, balance, sizing, orders, end of day, restart restore) and `--strategy wave-setups` |
| `test_full_day_simulation.py` | End-to-end fixture-driven simulation: 5-min bar → signal → entry → monitoring bars → exit → P&L |

### Key Test Patterns

- **Mock Alpaca client**: `_make_alpaca_client()` returns a `MagicMock` with `._option_data_client` attached — set `.get_option_latest_quote.return_value` or `.side_effect` for quote sequences
- **Stock quote format**: `_stock_bid_ask()` expects nested Alpaca format — mock as:
  ```python
  client.get_stock_quote.return_value = {
      "QuoteResponse": {"QuoteData": [{"All": {"bid": 99.0, "ask": 101.0, ...}}]}
  }
  ```
- **Date patching**: patch `alpha_tech_tracker.op_momentum_strategy.contract_selector._today` for expiry-sensitive tests
- **Full-day fixtures**: JSON files in `tests/op_momentum_trade_engine/fixtures/` — each fixture has `opening_bars`, `monitoring_bars`, `mock_api`, and `expected` keys

---

## Key Backtest Results Summary

See `FINDINGS.md` for full detail. Major findings:

| Finding | Result |
|---|---|
| **Best opening window** | `09:30 / 3 bars` (+123% over 15 months, 37% WR) — recommended for live |
| **Highest return window** | `09:30 / 1 bar` (+139%, 32% WR) — noisier, fires before OR forms |
| **Regime filter** | MA8 improves EV every year, +16pp net over 5 years (~70 fewer trades/year) |
| **Position weights** | 50/30/20 beats equal weighting every year (+204pp over 5 years) |
| **Top-3 vs Top-5** | Top-3 wins by +56pp over 5 years |
| **Best multi-window combo** | M2+A1+A2: wins 4/6 years no-compound, leads every year compound |
| **5-year compound growth** | $10k → $44.7M (M2+A1+A2) vs $491k (M1 alone) |

---

## Common CLI Commands

```bash
# Always set PYTHONPATH first
export PYTHONPATH=/Users/victorhuang/work/alpha_tech_tracker

# Live selector (run after 9:45 AM ET)
python alpha_tech_tracker/op_momentum_strategy/op_momentum_selector.py \
  --regime-filter --regime-ma 8

# Live selector — AT ticker pool
python alpha_tech_tracker/op_momentum_strategy/op_momentum_selector.py \
  --ticker-set AT --regime-filter --regime-ma 8

# Selector backtest — single year, no-compound (strategy edge)
python alpha_tech_tracker/op_momentum_strategy/op_momentum_selector_backtest.py \
  --start 2025-01-01 --end 2025-12-31 \
  --regime-filter --regime-ma 8 --weights 50 30 20

# Selector backtest — AT ticker pool
python alpha_tech_tracker/op_momentum_strategy/op_momentum_selector_backtest.py \
  --ticker-set AT --start 2025-01-01 --end 2025-12-31 \
  --regime-filter --regime-ma 8 --weights 50 30 20

# Multi-window backtest (M2+A1+A2, aggressive)
python alpha_tech_tracker/op_momentum_strategy/op_momentum_selector_backtest.py \
  --start 2025-01-01 --end 2025-12-31 \
  --regime-filter --regime-ma 8 --weights 50 30 20 \
  --window M2 09:30 1 --window A1 13:15 1 --window A2 15:00 1 \
  --morning-split 100

# 5-year continuous compound run
python alpha_tech_tracker/op_momentum_strategy/op_momentum_selector_backtest.py \
  --start 2021-01-01 --end 2026-03-28 \
  --regime-filter --regime-ma 8 --weights 50 30 20 \
  --window M2 09:30 1 --window A1 13:15 1 --window A2 15:00 1 \
  --morning-split 100 --compound

# Live engine — foreground, paper, mock fills (Alpaca market data, default)
python -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine run \
  --mock-trade-execution \
  --regime-filter --regime-ma 8 \
  --window M1 09:30 3 --morning-split 100

# Live engine — AT ticker pool
python -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine run \
  --ticker-set AT --mock-trade-execution \
  --window M1 09:30 3 --morning-split 100

# Live engine — TradeStation market data feed (run tradestation_auth.py first)
python -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine run \
  --market-data-source tradestation \
  --mock-trade-execution \
  --window M1 09:30 3 --window A1 13:15 1 --window A2 15:00 1 --morning-split 100

# Live engine — with option price monitor
python -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine run \
  --mock-trade-execution \
  --regime-filter --regime-ma 8 \
  --window M1 09:30 3 --morning-split 100 \
  --collect-option-prices --option-price-interval 120

# Live engine — daemon
python -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine start \
  --regime-filter --regime-ma 8 \
  --window M1 09:30 3 --morning-split 100

python -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine status
python -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine stop

# Historical date replay (live selector for a past date)
python alpha_tech_tracker/op_momentum_strategy/op_momentum_selector.py \
  --date 2026-03-17 --regime-filter --regime-ma 8

# ── Replay engine: market data source variants ──────────────────────────────

# 1. Alpaca cache (default) — fetches historical 5-min bars from Alpaca IEX cache
#    Warmup + intraday bars both come from Alpaca. Fast; no live recording needed.
python -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine run \
  --replay-date 2026-04-17 \
  --window M1 09:30 3 --morning-split 100 \
  --feed iex --full-day

# 2. TradeStation API — fetches historical bars from TS REST API for both warmup and intraday.
#    Requires a valid TS session (run tradestation_auth.py first).
#    Produces identical signals to Alpaca cache; warmup bar count differs (~4,758 vs ~5,148)
#    because TS returns market-hours-only bars.
python -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine run \
  --replay-date 2026-04-17 \
  --market-data-source tradestation \
  --window M1 09:30 3 --morning-split 100 \
  --full-day

# 3. Alpaca recorded live CSV — replays bars captured by the live bar recorder (iex feed).
#    Files expected at: live_trade_market_data/{YYYY-MM-DD}/iex_{TICKER}_5min.csv
#    Warmup still comes from Alpaca cache; only intraday bars come from CSV.
#    Results match Alpaca cache when the recording covers the full session.
python -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine run \
  --replay-date 2026-04-17 \
  --live-data-dir alpha_tech_tracker/op_momentum_strategy/live_trade_market_data \
  --live-data-feed iex \
  --window M1 09:30 3 --morning-split 100 \
  --feed iex --full-day

# 4. TradeStation recorded live CSV — replays bars captured from the TS feed.
#    Files expected at: live_trade_market_data/{YYYY-MM-DD}/tradestation_{TICKER}_5min.csv
#    WARNING: TS live recordings before _backfill_session() was added may be missing
#    the opening bars (9:30–~10:00), causing the OR window to shift and wrong picks.
#    Verify bar counts look complete (should be ~66 bars for a full day) before trusting results.
python -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine run \
  --replay-date 2026-04-17 \
  --live-data-dir alpha_tech_tracker/op_momentum_strategy/live_trade_market_data \
  --live-data-feed tradestation \
  --window M1 09:30 3 --morning-split 100 \
  --full-day

# ── Replay data source comparison findings (2026-04-17) ─────────────────────
# Source                 | Bars  | Picks        | P&L
# Alpaca cache           | 1,273 | RH, MSTR     | +$797,480  ← ground truth
# Alpaca live CSV        | 1,160 | RH, MSTR     | +$797,480  ← matches (full recording)
# TradeStation API       | 1,273 | RH, MSTR     | +$797,480  ← matches (complete REST data)
# TradeStation live CSV  | 1,121 | SNDK, APP    | -$24,045   ← wrong (recording missed 9:30 open)

# Run tests
PYTHONPATH=/Users/victorhuang/work/alpha_tech_tracker \
  python -m pytest tests/op_momentum_trade_engine/ -v
```

---

## Pre-Implementation Checklist

Before writing code for any new feature — signal filter, re-entry type, exit rule,
cache change, or data source parameter — work through this list. Each item maps to a
real bug found in this codebase (see `retrospects/RETRO_APRIL_2026.md` for full detail).

### Temporal alignment (data lookahead)
- Does every filter or gating signal use only data that is **known at signal time (~9:45 AM ET)**?
- Daily closes, rolling MAs on daily bars, and external index values (QQQ, VIX) are
  settled after market close — they must be shifted **+1 business day** before gating
  intraday signals.
- Sanity check: run the filter with shift=0 vs shift=1 and compare P&L. A large
  difference means you had a lookahead.

### Backtest / live engine parity
- Does the new logic behave identically in the backtest (batch scan) and live engine
  (bar-by-bar loop)?
- If two signals can both fire on the same day, is the **tie-breaking rule identical**
  in both? "First bar wins" and "exhaustive scan" only agree when at most one fires.
- Write a test where Signal A fires on bar 3 and Signal B fires on bar 5 — verify both
  environments pick A. Then swap: B on bar 3, A on bar 5 — verify both pick B.

### State that should latch
- Is the new condition meant to be **"ever crossed"** or **"currently above"**?
- Threshold-crossing conditions that should be permanent once met (arm flags, trailing
  stop activation) must be stored as a latched boolean — not recomputed from current price.
- Check: does price retreating below the threshold after first crossing change behavior?
  If not, use a persistent flag.

### Scope of cleanup / cancellation
- When a watcher, callback, or competing entry is cancelled, is the **cleanup scoped
  correctly**? Keying cleanup on `ticker` alone is almost always too broad when multiple
  windows can trade the same ticker simultaneously.
- The correct key is typically `(ticker, primary_exit_bar_time)` or equivalent.

### Derived fields after adding a new P&L component
- When a new P&L source (reversal, re-entry, rebate) is added to a trade row, audit
  **every derived flag and stat** computed from P&L: `success`, `win_rate`,
  `avg_win_pct`, `avg_loss_pct`, `ev_trade`.
- The `success` flag must match the `pnl_pct` field stored in the same row.

### Cache key completeness
- Does the new parameter **change the data returned**? If yes, it must be encoded in
  the cache key/filename.
- Test: fetch with param=A → confirm cache file created. Fetch with param=B → confirm
  a *different* cache file is created.

### Cache correctness under parallel access
- If the cache can be written by multiple processes simultaneously (e.g., sweep scripts):
  - Writes must be **atomic** (write to `.tmp`, then `Path.replace()`).
  - Reads and deletes must tolerate `FileNotFoundError` — another process may have
    evicted the file between your directory scan and your open/unlink.

### Degenerate input guards
- What happens when `or_range == 0`? `entry_price == 0`? `close == NaN`?
- Any percent-based condition relative to a range or price must guard against zero
  denominator. A condition like `close <= low + pct × range` is trivially true when
  `range == 0`.
- For sparse tickers: does the signal engine handle silent 5-min periods where no bars
  arrive? Missing bars must be synthesized as flat bars to keep MA series continuous.

### External constants
- Option tick sizes differ by program — most pool tickers use **Penny Pilot** ($0.01/<$3,
  $0.05/≥$3), but `CRDO`, `RH`, `FN`, and `CLS` are confirmed non-pilot ($0.05/$0.10).
  Add non-pilot tickers to `_NON_PENNY_PILOT_TICKERS` in `option_price_monitor.py`.
- When adding a new ticker: verify against the CBOE Penny Tick Type Report before live
  trading. Live fills showing `required=0.1` tick rejections also confirm non-pilot status.

---

## Pitfalls to Avoid

1. **Never compare no-compound results to compound results** — they are not comparable. Rerun the baseline with the same flags before comparing.
2. **Non-overlapping windows are additive** — if M1's cap P&L changes when you add A1, there is a bug or flag mismatch.
3. **`python` uses Python 2.7** in this project — always use `pyenv activate alpha_tech_tracker` or the full pyenv path before running scripts.
4. **Long date range cache misses** — if running a multi-year range for the first time, `_stitch_cache()` will assemble from per-year files automatically. If those don't exist, run per-year first to warm the cache.
5. **`--morning-split` expects percentages** (e.g., `100` not `1.0`), summing ≤ 100.
6. **Stock quote mock format** — `_stock_bid_ask()` reads the nested Alpaca structure `QuoteResponse.QuoteData[0].All`; flat dicts like `{"bid_price": ...}` will raise `KeyError`.
7. **TimePremiumContractSelector threshold scales with DTE** — the 1% cap applies to a 5-day weekly; monthly fallback contracts will have a proportionally larger absolute target, which is intentional.
