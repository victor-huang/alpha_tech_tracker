# Intraday pattern discovery, Dec 2026: scripts

Scripts behind `research/findings/intra_day_stock_pattern_discovery_dec_2026.md`. They were written in
`logs/stock_pattern_20261212/` (untracked; it holds the data and outputs) and copied here with their data paths
changed from the script's folder to the working directory.

## Running

Run from the data folder, so the scripts find their bars, `.pkl` inputs and write outputs there:

```bash
source ~/.pyenv/versions/alpha_tech_tracker/bin/activate
export PYTHONPATH=/Users/victorhuang/work/alpha_tech_tracker
S=/Users/victorhuang/work/alpha_tech_tracker/alpha_tech_tracker/op_momentum_strategy/analysis_scripts/intraday_pattern_dec_2026
cd /Users/victorhuang/work/alpha_tech_tracker/logs/stock_pattern_20261212
python $S/drive_gap_combo.py 2026-12-17          # writes drive_gap_combo.pkl
python $S/edge_decay_check.py
python $S/buy_hold_compare.py
python $S/pnl_period_chart.py                    # writes <repo>/charts/sndk_crwv_pnl_periods_2025_2026.html
cd winrate_followups && python $S/winrate_followups/winrate_threshold.py
```

- Packed split-adjusted 5-min bars: `sndk_patterns.py` reads `$BARS_DIR` (default `logs/stock_pattern_20261212/bars`,
  ending 2026-12-11). Scripts that take an END date fetch fresh SIP bars with `fetch_bars` (cached) and adjust splits with
  `sndk_patterns.SPLITS`.
- Scripts import each other by module name (`sndk_patterns`, `drive_fallback`, `wave_catch`, `wave_swing`,
  `pnl_period_chart`); Python finds them because they sit next to each other.

## Scripts and doc sections

| Script | Doc section | Reads | Writes |
| --- | --- | --- | --- |
| `winrate_followups/lifecycle_test.py`, `lifecycle_analyze.py` | 1 | win-rate replay logs | `rows_<logdir>.csv` |
| `winrate_followups/winrate_threshold.py` | 2 | `rows_wr.csv` | stdout |
| `winrate_followups/open_to_close_by_winrate.py`, `open_to_close_long_variants.py` | 3 | `rows_*.csv` | `short_rows.csv`, stdout |
| `wave_swing.py` (+ `wave_catch.py`) | 4–5 | packed bars | `wave_swing_*.pkl`, `wave_swing_rules.csv` |
| `drive_fallback.py` | 6 | packed bars | stdout |
| `drive_consolidation.py` | 7 | packed bars | `drive_consolidation.pkl` |
| `drive_filter_switch.py`, `drive_book_pnl.py` | 5, 8 | earlier `.pkl` | stdout |
| `day_type_discovery.py` (`TAG`, `START`), `day_type_score.py`, `day_type_retune.py` | 9–11 | packed bars | `day_type_discovery*.pkl` |
| `day_type_regime_retune.py` (`PKL`, `REGIME`, `WF_START`) | 11 | `day_type_discovery*.pkl` | stdout |
| `drive_recent_check.py [START END]`, `recent_patterns.py [END]`, `gap_follow_when.py [END]` | 13 | fresh SIP bars | `.csv` / `.pkl` |
| `drive_gap_combo.py [END]` | 14 | fresh SIP bars | `drive_gap_combo.pkl` |
| `edge_decay_check.py`, `buy_hold_compare.py`, `pnl_period_chart.py` | 14 | `drive_gap_combo.pkl` | stdout, chart |
| `ticker_pattern_search.py TICKER ... [--end]` | 15 | fresh SIP bars | `ticker_pattern_search_<TICKERS>.pkl` |
| `regime_patterns.py TICKER EVENT_DATE` | 15 | the search `.pkl`, fresh bars | stdout |
| `biweekly_best_rules.py TICKER START END [--block]` | 15 | the search `.pkl`, fresh bars | stdout |
| `open_close_variants.py TICKER [--focus START END]` | 15 | fresh SIP bars (2020 on) | stdout |
| `block_patterns.py TICKER [--block]`, `dip_check.py TICKER TT_BPS` | 15 (LLY), 16 (APP) | the search `.pkl`, fresh bars | stdout |
| `intraday_direction_model.py [TICKER] [--train] [--lam]` | 16 | fresh SIP bars + QQQ | stdout |
| `or_m1_check.py [TICKER]`, `qqq_direction_split.py [TICKER]` | 16 | fresh SIP bars (+ QQQ) | stdout |
| `intraday_move_profile.py [TICKER] [--from]` | 16 | fresh SIP bars + QQQ | `intraday_move_profile_<TICKER>.pkl` |
| `intraday_rule_lab.py [TICKER] [--cost] [--top]` | 16 | fresh SIP bars + QQQ | `intraday_rule_lab_<TICKER>.pkl` |
| `rule_lab_combo.py [TICKER]` | 16 | `intraday_rule_lab_<TICKER>.pkl` | stdout |
| `ipo_patterns.py TICKER LISTING_DATE [--end] [--cost]` | 17 | fresh SIP bars + QQQ | `ipo_patterns_<TICKER>.pkl` |
| `ipo_daily_candles.py TICKER LISTING_DATE [--end] [--cost]` | 17 | fresh SIP bars | `ipo_daily_candles_<TICKER>.pkl` |
| `ipo_recent_first.py TICKER LISTING_DATE REPORT_DATE [--split]` | 17 | the two `.pkl` above, fresh bars + QQQ | `ipo_recent_first_<TICKER>.pkl` |
| `red_day_gap_up.py TICKER START SPLIT [--others]`, `quiet_day_fade.py TICKER START [--others]`, `small_candle_qqq_fade.py TICKER START REPORT_DATE [--others]` | 17 | fresh SIP bars (+ QQQ) | stdout |
| `red_day_gap_up_tickers.py`, `small_candle_qqq_fade_tickers.py` `run OUT.pkl TICKER ...` / `report IN.pkl ...` | 17 | fresh SIP bars (+ QQQ) | the named `.pkl`, stdout |
| `ma200_5min.py TICKER LISTING_DATE SPLIT REPORT_DATE` | 17 | fresh SIP bars + QQQ | stdout |
| `ipo_weeks.py TICKER LISTING_DATE SPLIT [--min] [--cost]` | 18 | fresh SIP bars + QQQ | `ipo_weeks_<TICKER>.pkl` |
| `ipo_buy_the_session.py` | 18 | fresh SIP bars | stdout |
| `buy_the_session_tickers.py` `run OUT.pkl TICKER ...` / `report IN.pkl ...` | 18 | fresh SIP bars + QQQ | the named `.pkl` |
| `buy_the_session_refine.py TICKER ...` | 18 | fresh SIP bars + QQQ | stdout |
| `ticker_character.py TICKER [--split] [--end]` (from the repo root) | 19 | the ten-ticker lab's bars + QQQ | stdout |
| `ma_switch.py TICKER [--split] [--end]` (from the repo root) | 19 | the ten-ticker lab's bars + QQQ, 2019-06 on | stdout |
| `top_fifth_rules.py TICKER [COST]` (from the repo root) | 19 | fresh SIP bars + QQQ, 2019-11 on; the rules of `ipo_weeks.py` | stdout |
| `best_rules_by_cost.py TICKER [COST]` (from the repo root) | 20 | the same; runs `top_fifth_rules.py` first | stdout |
| `gap_down_buy.py [COST]` (from the repo root) | 20 | the ten-ticker lab's bars, 8 tickers | stdout |
| `spread_check.py TICKER ... [--times] [--start] [--end]` | 20, 21 | Alpaca SIP quotes and trades | stdout |
| `drift_rules.py TICKER [--cost] [--others T ...]` (from the repo root) | 21 | the ten-ticker lab's bars, 2019-09 on | stdout |
| `drift_rules_2016.py TICKER ... [--cost]` | 21 | fresh SIP bars, 2016-01 – 2019-09 | stdout |
| `dip_buy.py TICKER [--cost]` (from the repo root) | 21 | the lab's bars + fresh SIP bars for 2016-01 – 2019-09 | stdout, `m5_2016_<TICKER>.pkl` |
| `gap_size.py TICKER [--cost]` (from the repo root) | 21 | as `dip_buy.py` | stdout |
| `dell_rules.py [--ticker] [--cost] [--others T ...]` (from the repo root) | 23 | the ten-ticker lab's bars + fresh SIP bars for 2019-01 – 2019-09 | stdout |

Outputs (`*_out.txt`) live in `logs/stock_pattern_20261212/`.
