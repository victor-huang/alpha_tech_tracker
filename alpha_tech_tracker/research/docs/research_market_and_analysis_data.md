# Research market data and analysis data (inventory as of 2026-12-16)

**Purpose:** what market data and analysis output the backtests use, where it lives, what reads it, and what can be cleaned up. Sizes are on-disk, measured 2026-12-16.

**Totals:** about 56 GB in this repo, plus 0.3 GB in the historical worktree (`../alpha_tech_tracker_hist`):
- `market_data/`: 46 GB
- `logs/`: 9.4 GB
- results inside `alpha_tech_tracker/`: 0.9 GB

**Not in git.** `logs/`, `market_data/cache`, `market_data/historical` and `market_data/top_performers/` are in `.gitignore` (since 2026-12-26), and this disk holds the only copy: `git clean -x` would delete them. The disk was 83% full (159 GB free).

## 1. Raw price bars: `market_data/cache/` (41 GB)

Every Alpaca or TradeStation fetch is cached as one JSON file per ticker and date range: `{source}_{timeframe}_{TICKER}_{start}_{end}.json`. `op_momentum_backtest._cache_path()` writes these files, and `_stitch_cache()` assembles longer ranges from them.

| Source and bar size | Files | Size | Tickers | Dates | Used by |
|---|---|---|---|---|---|
| `alpaca_sip_5min` | 42,395 | 35.9 GB | 1,701 | 2015-10-09 → 2026-12-15 | Setup reports, `ticker_screen*`, `monthly_process_walk_forward`, `wave_risk_reward*`, the opening-range backtests with `--feed sip`; source for `bars_v2` (section 4) |
| `alpaca_sip_1day-adj` | 16,920 | 0.5 GB | 1,935 | 2013-11-07 → 2026-12-15 | Daily gates and trend filters (QQQ MA, ticker trend), split adjustment |
| `alpaca_sip_1min` | 149 | 0.9 GB | 17 | 2018-01 → 2026-05 | `verify_1min_fills.py`, `analyze_short_trade_*` |
| `tradestation_5min` | 19,528 | 3.1 GB | 39 | 2022-10 → 2026-05 | Opening-range engine replays with `--market-data-source tradestation` |
| `alpaca_iex_5min` | 1,454 | 0.6 GB | 39 | 2019-01 → 2026-11 | Opening-range backtests with `--feed iex` |
| `alpaca_5min`, `sip_5min` (old names) | 154 | 0.3 GB | ~31 | 2017-10 → 2026-05 | Legacy opening-range cache |

**Subfolders:**

| Folder | Contents | Size | Written / read by |
|---|---|---|---|
| `market_daily/` | Whole-market daily bars, 26 `daily_raw_*` and 27 `daily_split_*` snapshots (`.pkl.gz`), each covering a different date range | 725 MB | `ticker_screen.py` |
| `wave_monitor_replay/` | Recorded sessions and the evaluation cache (16,665 files) | 65 MB | `wave_monitor_replay.py` |
| `drive_daily_wave/` | 21 tickers, split-adjusted 5-min bars (`.pkl`) | 23 MB | `drive_daily_wave_check.py` |
| `earnings/` | Yahoo earnings dates for 890 tickers, refreshed every 7 days | 3.5 MB | `earnings_calendar.py`; the `--earnings` options of the `wave_risk_reward*` scripts |

**Rules for adding to the cache:**
- **Split-adjusted vs raw bars:** the 5-min SIP cache is not split-adjusted. Use `sndk_patterns.SPLITS`, or build with `AUTO_SPLITS=1`, before comparing prices across a split.
- **Fetch rate limits:** Alpaca REST fetches handle about 400 requests a minute (`RATE=400`, 24 threads). At 1,500 a minute they fail with "too many retries".

## 2. Top-N book data, 2016–2026: `market_data/top_performers/` (1.9 GB)

Read by `research/top_performers.py`, `uptrend_formation.py`, `selection_filters.py`, `exit_watch.py` and `winner_factors.py`. These are the inputs to the paper default and every `paper_default_tuning` test.

| File | Contents | Size |
|---|---|---|
| `daily_bars/YYYY-MM.pkl` | 132 monthly files, daily bars for the stock universe, 2016-01 → 2026-12 | 578 MB |
| `sec/companyfacts.zip` | SEC XBRL bulk download (all companies' financial facts) | 1.3 GB |
| `sec/sec_quarters.pkl` | Quarters extracted from it (`sec_fundamentals.FundamentalsCache`; the tuning scripts read it without the 30-day refresh) | 27 MB |
| `shares.json` | Shares outstanding (market caps for the size tiers) | 46 MB |
| `industries.csv` | Industry per ticker | 0.3 MB |

## 3. Historical data, 2003–2020: `market_data/historical/` (3.0 GB)

Built and read by `alpha_tech_tracker/research/historical/` on branch `historical-data-2005-2019`. The worktree `../alpha_tech_tracker_hist` reaches the folder through its symlink `market_data/historical`. Its own `market_data/historical_cache/` (321 MB) holds the bar cache and panels for `historical.run_top_n`.

| Path | Contents | Size |
|---|---|---|
| `daily/2003.pkl` … `2020.pkl` | 18 yearly daily-bar files, delisted names included | 993 MB |
| `prices/alpaca`, `prices/yfinance` | Downloaded price batches (`fill_prices.py`) | 341 + 172 MB |
| `raw/wiki`, `raw/sec`, `raw/alphavantage`, `raw/tiingo`, `raw/alpaca` | Untouched source downloads (`download.py`): index-change history, SEC listings, gap fills | 442 + 39 + 5 + 1 + 2 MB |
| `securities.csv`, `listings.pkl`, `shares.json`, `wiki_runs.pkl` | Security master (CIKs for dead and reused tickers), listings, shares | 15 MB |
| `before_dup_fix/` | Copy of `daily/`, `securities.csv` and `aliases.csv` from before the duplicate fix | 1.0 GB |

**Data limits:** before 2014 the books are an upper bound because of survivorship bias, and the Large tier is smaller than today's.

## 4. Opening-drive and pattern research: `logs/stock_pattern_20261212/` (2.6 GB)

Scripts and data for `research/findings/drive_top_n_point_in_time_2017_2026.md`, the SNDK and META 5-minute pattern study, and the single-stock pattern study. To run them:
- Start in this folder, with `PYTHONPATH` set to the repo root.
- Set `BARS_DIR=bars_v2` and `AUTO_SPLITS=1`.

| Path | Contents | Size |
|---|---|---|
| `bars_v2/*.npz` | 1,572 tickers, 2016-06-01 → 2026-12-11. Each file holds days × (O,H,L,C,V) × 78 five-minute slots, plus `first`, which marks sessions whose 09:30 bar traded. Built from the SIP 5-min cache by `build_bars_v2.py`. The drive books use this set. | 1.5 GB |
| `bars/*.npz` | 212 tickers, 2018-10 → 2026-12-11 (older format; `bars/QQQ.npz` starts in Oct 2018, so use `bars_v2`) | 332 MB |
| `bars_2016/*.npz` | 100 tickers, 2016-06 → 2026-12-11 | 218 MB |
| `trades.pkl`, `sel.pkl`, `dipnew_tt*.pkl` | Pattern-study trade and selection results | 0.4 GB |
| `watchlist.csv`, `watch_*.csv`, `ibd50_nport.csv`, `expansion_candidates.csv` | Watchlists (the user's SNDK / MRNA entries, gap / young / announcement / IBD 50 rules) and the trend_q candidate pool | small |
| `runs_*/` | Simulator outputs (`top5_flip_sim.py`) | small |

## 5. Small reference data in git: `alpha_tech_tracker/research/data/`

| File | Contents | Loader |
|---|---|---|
| `index_membership.csv`, `index_membership_meta.json` | Point-in-time S&P 500 and Nasdaq-100 membership | `research/index_membership.py` |
| `ibd50_lists.csv` | 26 quarterly IBD 50 lists from FFTY's SEC N-PORT filings, May 2020 onward | `research/ibd50_lists.py`. To refresh, run `refresh` with the user's `SEC_USER_AGENT` in the environment (never stored). |

## 6. Analysis output (results, not inputs)

| Path | Contents | Size |
|---|---|---|
| `alpha_tech_tracker/op_momentum_strategy/backtest_result/` | Setup reports, walk-forward, monthly process, ticker-screen runs (`wave_setups/`, `monthly_process/`, `ticker_screen_walk_forward/`, raw `.log` runs) | 408 MB |
| `alpha_tech_tracker/op_momentum_strategy/research/` | Findings docs and their CSVs | 183 MB |
| `alpha_tech_tracker/research/top_performers_output/` | Uptrend-formation panels, top-N-by-year, `paper_default_tuning/` CSVs and scripts | 255 MB |
| `alpha_tech_tracker/op_momentum_strategy/live_trade_market_data/` | 28 recorded live sessions (bar recorder CSVs), 2026-03-31 → 05-08 | 28 MB |
| `alpha_tech_tracker/op_momentum_strategy/dt_stock_watch_list_log/` | Daily watch-list runs | 11 MB |
| `logs/op_search_20261212/` | Opening-range engine search: `feat` 1.4 GB, `out` 1.0 GB, `pit` 140 MB, `follow` 126 MB, `idx` 41 MB | 2.8 GB |
| `logs/*.log` | 233 engine logs (`op_momentum_*`) | 2.0 GB |
| `logs/replay_*` | Engine replay outputs | ~0.1 GB each |

## 7. Cleanup candidates (not done)

| Candidate | Size | Why it's safe to remove |
|---|---|---|
| `tradestation_5min_*` cache | 3.1 GB | 19,528 files for 39 tickers. Many cover overlapping date ranges, fetched one day apart. Keep the widest file per ticker, or drop the set: TradeStation REST can refetch it. |
| `market_daily/` older snapshots | ~0.65 GB | Keep the latest `daily_raw_*` and `daily_split_*`; the rest cover older date ranges. |
| `historical/before_dup_fix/` | 1.0 GB | Backup from before the duplicate fix. Confirm the fixed `daily/` reproduces the committed 2005–2019 books first. |
| `logs/op_search_20261212/feat`, `out` | 2.4 GB | Intermediate features and outputs of a finished search. The findings are in `memory/op-search-overnight-20261212`. |
| Old `logs/op_momentum_*.log` | up to 2.0 GB | Engine logs older than the replay-validation window. Keep the days referenced by bug reports or P&L audits. |

**Total:** about 5–9 GB. Check the target before deleting, and keep anything a doc's reproduction steps depend on: `bars_v2`, the SIP 5-min cache, `top_performers/`, `historical/daily`.

## Refreshing this inventory

```bash
cd /Users/victorhuang/work/alpha_tech_tracker
du -sh market_data/* logs/* | sort -h
# cache by source / timeframe / tickers / date span
cd market_data/cache && python3 -c "
import os, re, collections
pat = re.compile(r'^(alpaca_sip|alpaca_iex|alpaca|sip|tradestation)_(1day-adj|1min|5min)_(.+?)_(\d{4}-\d\d-\d\d)_(\d{4}-\d\d-\d\d)\.json')
rows = collections.defaultdict(lambda: [0, 0, set(), '9999', '0000'])
for e in os.scandir('.'):
    m = e.is_file() and pat.match(e.name)
    if m:
        r = rows[m[1], m[2]]; r[0] += 1; r[1] += e.stat().st_size / 2**20; r[2].add(m[3]); r[3] = min(r[3], m[4]); r[4] = max(r[4], m[5])
for k, r in sorted(rows.items(), key=lambda x: -x[1][1]):
    print(*k, r[0], f'{r[1]:.0f} MB', len(r[2]), r[3], r[4])"
```
