# Momentum Top-N Engine — Plan

**Status:** Draft 2, 2027-01-02, with the user's decisions, ready to hand off. The signals exist as
research scripts; **nothing of the engine is built.**
Ask the user before starting. What is decided and what is still open is under "Decisions".
**Name:** momentum-top-n engine. Package `alpha_tech_tracker/momentum_top_n/`, order-ID prefix `mtn`.
**What it does:** holds the 15 strongest large US stocks, re-picked every 10 trading days, and moves to the largest NASDAQ
companies or to cash when its two market rules say so. It decides once a day after the close and trades after the next open.
**Research:** the docs under "References"; checks made for this plan are in
`research/top_performers_output/uptrend_formation/momentum_top_n_engine_checks/` (README there).

Paths without a prefix start at `alpha_tech_tracker/`. `UF` stands for `research/top_performers_output/uptrend_formation`.

## Start here (for whoever builds this)

1. **Read** this plan, then `research/docs/paper_default_tuning_2005_2026.md` (the strategy and its tests), then the code in
   "Where each rule lives". Skip the intraday engines except for the shared parts listed under "What to reuse".
2. **Order of work:** M0 to M8 ("Steps"). One commit a step, tests first.
3. **Ask the user first, every time,** before anything on the trading node or in its crontab, any order on a real account, or
   a change to shared order code. The user does the pushing.
4. **The GitHub repo is public.** No keys, account numbers, account sizes or live engine settings in code, docs or commits.
5. **`config.json` on this machine holds live keys.** Start with the simulated broker. The account and its
   keys come from the user (see "Account"). Never fall back to other keys or to another account.
6. **Baseline before the first change:** `PYTHONPATH=$PWD python -m pytest tests/unit -q` gave 827 passed in 2 seconds on
   2027-01-02 (commit e5c0885). Write down your own number first.
7. **Work in the user's checkout:** the bar cache, share counts and yearly panels are not in git, and this disk has the only
   copy. Leave the user's uncommitted files alone: stage by name; no `git add -A`, `stash`, `checkout` or `clean`.
8. Python 3.8.18: `source ~/.pyenv/versions/alpha_tech_tracker/bin/activate`. No parenthesized multi-context `with`. Run from
   the repo root with `PYTHONPATH` set to it.

## Goal and principles

Trade the **paper default** (Large top-15 book + doubler switch + market cash rule) automatically: first on a simulated
broker, then a paper account, and with real money only if the user decides so after the paper stage.

- **One implementation of each rule.** The engine imports the research functions or moves them to a shared module that the
  research then imports. Backtest, replay and live run the same code, so parity is checked by running it.
- **Decisions are pure functions** of daily bars and saved state. No network, clock or file access inside them.
- **Two separate jobs:** `decide` after the close writes a plan; `trade` in the next session carries it out. Either can be run
  again without a second order.
- **When in doubt, don't trade.** Missing data, an unknown position or an unclear order stops the job and alerts.
- **No tuning in this project.** Ideas that change the rules go to research, not into the engine.

## The strategy, exactly

### Rules

| Part | Rule |
|---|---|
| **Universe** | US-listed operating companies (no ETFs or funds) at $10B+ market cap, price $2+ and median dollar volume $2M+ over 60 sessions, all measured on the **last session before the year**. Fixed for the year. 2026: 877 names |
| **Checkpoints** | Every 10 trading days from the **first trading day of the year**. The count restarts each January |
| **Trend filter** | Close > MA50 > MA200, and MA200 above its value 20 sessions earlier |
| **Score** | 180-session return / sqrt(60-session volatility) |
| **Breakout slots** | Places 1–3: the strongest heavy-volume up-jumps of the last 10 sessions (return × volume ratio). Places 4–5: new 52-week highs of the last 10 sessions, longest base first. Both need a close above the 20/50/200-day averages on the day of the event, and skip the trend filter. All other places go by score; a slot without a candidate is filled by score too |
| **Book** | Top 15, equal weight, fully rebalanced at each checkpoint. No buffer: a name ranked 16th is sold |
| **Trailing stop** | Sell on a close 25% or more below the highest close since entry. The money waits in cash until the next checkpoint |
| **Doubler switch** | At each checkpoint, the share of the Large tier up 100%+ over 250 sessions. At 1.5% or more hold the book, below it hold the **top 7**: the 7 largest US NASDAQ companies on the last close before the year, equal weight |
| **Market cash rule** | Checked every day on QQQ, overrides both. Exit, re-entry, re-exit, 10-session minimum stay and disarm are in `research/cash_rule.py` |

### Details that are easy to get wrong

- **The book always runs, even when it isn't held.** In top 7 or cash mode it keeps ranking, rebalancing and stopping in the
  background (the "shadow book"). When the account returns to the book between checkpoints, it buys the shadow book's
  **current** weights, including its cash share, not 15 fresh equal parts.
- **Order within one close:** update peaks and fire stops, then rebalance if it is a checkpoint, then the switch, then the
  cash rule. A name stopped on a checkpoint day can be bought back the same day; that is no trade, but its peak starts again.
- **Peaks:** a name held through a checkpoint keeps its peak. A new or bought-back name starts at that day's close.
- **New-high slots need about 500 sessions of history** (250 for the high, 250 for the base length, which is capped there).
  With one year less, 5 of the first 7 checkpoints of 2026 gave other names, without any error.
- **Ties are common in those slots** (many bases sit at the cap) and go to the first row, so the panel must be sorted by
  checkpoint, tier, symbol. In effect ties are alphabetical. Keep it: changing it is a research question.
- **Recent listings** have no 250-session return. They still count in the doubler share's denominator.
- **Two checkpoints can fall close together at New Year:** 2026-12-31 and 2027-01-04 are consecutive sessions.
- **Prices are adjusted** for splits and dividends (`Adjustment.ALL`), and history is rewritten after each one. Recompute the
  peak from the entry date with today's bars; don't store a peak price and compare it with a later basis.
- **`paper_lists` shows membership, not the book.** It uses `run_portfolio`, which has no stop; `exit_watch` adds it.

### Where each rule lives

| Rule | Code |
|---|---|
| Large rule and exit | `research/recommended_rules.py`: `RECOMMENDED["Large"]`, `prepare_recommended_panel` |
| Ranking and slots | `research/selection_filters.py`: `rank_variant`, `_apply_boost_groups`, `SPLIT_FRESH`, `_trend_ok` |
| Jumps and new highs | `research/price_factors.py`: `jump_days`, `breakout_events`, `factor_frames` |
| Checkpoints, features, yearly universe | `research/uptrend_formation.py`: `checkpoint_days`, `compute_feature_frames`, `start_of_year_universe` |
| Listed stocks, bars, share counts, tiers | `research/top_performers.py`: `AlpacaData`, `SharesCache`, `TIERS` |
| Stop and daily book | `research/ranking_exits.py`: `run_daily_book`, `_exit_fires`, `EXIT_RULES["trail25"]` |
| Doubler switch, top 7 | `research/paper_lists.py`: `doubler_share`, `DOUBLER_SHARE_MIN`, `TOP7_BY_YEAR` |
| Cash rule | `research/cash_rule.py` |
| Today's stop check | `research/exit_watch.py`: `trail_status`, `completed_days` |
| The whole default, day by day | `UF/paper_default_tuning/scripts/topn_test.py` (column `default_slots_15_top7`) |

## What the backtests say

Returns with profits reinvested, 10 bps per unit traded, 0.1% per switch:

| | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026* | Per year | Worst drop |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **Paper default** | 21.4 | 7.3 | 23.7 | 85.6 | 13.0 | −8.4 | 76.7 | 65.8 | 41.1 | 37.6 | **33.6%** | **−22.7%** |
| Book alone | 14.5 | 0.7 | 26.5 | 106.7 | 11.7 | −9.6 | −0.3 | 55.5 | 29.1 | 46.8 | 24.8% | −34.1% |
| QQQ | 32.6 | −0.1 | 39.0 | 48.6 | 27.4 | −32.5 | 54.9 | 25.6 | 20.8 | 6.9 | 19.7% | −35.0% |

\* To 2026-12-04. Source: `UF/paper_default_tuning/topn_test_yearly.csv` and `topn_test_summary.csv`.

**How much to trust it**

- **Plan on less than 33.6%.** The book's rules were chosen on 2020–2026. On 2005–2016, before any of that tuning, the same
  default made 16.2% a year. The switch and the cash rule were tuned on all of 2005–2026. 2027 is the first unseen year.
- **Survivorship:** the 2017–2026 universe holds only stocks that are still listed, which flatters a momentum book.
- **A few names and years carry it:** 2020, 2023 and 2024. Without large stocks that double, the book trails QQQ
  (`qqq_gap_before_2018.md`).
- **It is long only.** The cash rule softens slow declines; an overnight crash hits in full.

**Tested and rejected; don't add these:** dropping the breakout slots, tighter stops or moving-average exits, volatility
sizing, buying QQQ with stopped names' money, overweighting the top 3, intraday leverage, option versions. 10–12 names earn
about 1 point a year more than 15, which is too close to call. Details: `paper_default_tuning_2005_2026.md`.

## New checks for this plan (2027-01-02)

### 1. Trading at the next open costs nothing measurable

The backtest decides on a close and **trades at that same close**. That includes the switch and the cash rule: the docs say
they act the next session, but the code gives them that session's whole return, overnight move included. An engine can't do
that, and most of the strategy's return is overnight (25.6% a year against 8.0% intraday). So the same decisions were run with
later fills (`execution_timing.py`, 2017–2026):

| Fill | Per year | Worst drop | 2022 | 2025 | 2026 |
|---|---|---|---|---|---|
| Same close (the backtest) | 33.5% | −22.7% | −8.4 | 41.1 | 37.6 |
| **Next open** | **33.7%** | **−22.8%** | −6.7 | 37.4 | 33.7 |
| Next close | 32.6% | −27.0% | −20.1 | 29.7 | 38.3 |

**So the engine trades soon after the next open, and doesn't wait for the close:** a day's delay hurts in sell-offs. These are
official opening prices plus the backtest's costs (33.5% instead of 33.6% because the first day is left out); a fill a few
minutes later wasn't tested, and real opening spreads are measured in the paper stage.

### 2. A light pipeline gives the same picks

The full pipeline loads every tier, SEC filings and industry data, which the Large rule doesn't use. `light_picks.py` needs only
the Large tier's daily bars:

| | Full pipeline | Light pipeline |
|---|---|---|
| Peak memory (two years) | 1.4–1.8 GB | **about 0.6 GB** |
| Time | 14 s from cached bars | 22 s, downloading all bars |
| SEC download, yfinance | yes | no |

Names, order and doubler count were **identical at all 23 shared checkpoints of 2026** and at 24 of 25 in 2025; the other one
has the same 15 names with two near-equal scores swapped. The trading node has under 2 GB of memory in all, so the full
pipeline must not run there.

### 3. How much it trades

About 25 days a year with trades, a median of 18 orders on such a day (most: 26), and about 22 times the account bought plus
sold in a year. Each extra 5 bps of cost therefore takes about 1.1 points off the yearly return.

## State on 2026-12-31 (run the scripts again before relying on it)

- **Cash rule: invested** since the re-entry on 2026-12-21, with the re-exit armed. QQQ (662.52) is below its 50-day average
  (668.10), so the rule goes back to cash on 2027-01-06, when the 10-session minimum stay ends, if QQQ is still below it then.
- **Doubler switch: book.** 20 of 875 large names = 2.3%, against the 1.5% threshold.
- **`TOP7_BY_YEAR` has no 2027 entry and there is no 2027 universe yet.** Both are step M1.
- **The saved paper list is from 2026-11-03.** `picks_2026.csv` in the checks folder has every 2026 checkpoint.
- **Next checkpoints:** 2027-01-04, 01-19, 02-02, 02-17, 03-03, 03-17, 04-01.

## Design

```
yearly (by hand)   build_universe   -> universe/2027.json (Large tier, top 7, base day)
after the close    decide           bars -> signals -> shadow book -> mode -> target weights -> plan file
next session       trade            plan + broker positions -> sells, then buys -> fills
then               reconcile        broker vs plan, equity, slippage -> report and alerts
any time           status, replay
```

### Modules (`alpha_tech_tracker/momentum_top_n/`)

| Module | Job |
|---|---|
| `config.py`, `configs/*.json` | Rule parameters and order settings; unknown keys are refused. No account data |
| `universe.py` | Builds and loads the year's file. Refuses a file for another year |
| `signals.py` | From bars: is it a checkpoint, ranked top 15, doubler share, cash-rule state. Starts from `light_picks.py` |
| `book.py` | The shadow book, one `on_close(day, closes, picks)` per session. Returns the new state and its events |
| `allocation.py` | Mode (`book`, `top7`, `cash`) and target weights |
| `planner.py` | Target weights, broker positions, equity and prices -> orders in whole shares |
| `state.py` | Shadow book, mode and journal on disk. Atomic writes, a backup per session |
| `execution.py` | Carries out a plan through an `ExecutionClient` |
| `replay.py` | The same decisions over past bars, with a simulated broker and a choice of fill price |
| `report.py` | Daily summary, parity, slippage, alerts |
| `cli.py` | `build-universe`, `decide`, `trade`, `reconcile`, `status`, `replay` |

It is a package of its own, not a strategy of the intraday trade engine: that one is built around 5-minute bars and positions
closed the same day.

### `decide` (after the close)

1. Run at 18:00 ET on trading days. The free SIP feed holds back the last 16 minutes, and the day's bar must be final
   (`exit_watch.completed_days`). Retry every 15 minutes until 21:00, then alert.
2. Load bars for the universe, held names, the top 7 and QQQ, from October 1 three years before the current year.
3. **Data gate:** QQQ and every held name have today's bar, and at least 98% of the names that had one yesterday. Otherwise no
   decision: keep the old state and alert.
4. `book.on_close`, then the switch on a checkpoint, then the cash rule. If sessions were missed, process them one by one.
5. **Write a plan only when something happened:** checkpoint, stop, mode change or an unfinished plan. Drift alone never
   trades. A stop outside book mode changes only the shadow book.
6. The plan holds its day, the reason, mode, target weights, decision prices and the hashes of config and universe file.

### `trade` (next session)

1. Start at 09:31 ET. Refuse a plan that isn't from the previous session, or one that is already done.
2. Read positions, open orders and equity from the broker. A position the engine doesn't know stops the job.
3. Size from current equity, less a small cash buffer (default 0.5%): whole shares, no margin, no shorts. Skip a **resize** under
   0.2% of equity; never skip a full exit or a new name. A name too expensive for one share is reported.
4. **Sells first, then buys,** the buys sized so that they never exceed the cash. After a stop there is only the sell.
5. Orders go through the existing escalation (limit, then market) with a lost answer looked up, never sent twice.
6. **A restart must be safe.** IDs are deterministic, `mtn<yymmdd of the plan><symbol><B or S><n>`, such as
   `mtn270119GOOGLB1`: TradeStation allows 22 characters at most. The whole order is journaled before sending, the broker's own
   order ID after. On a restart, settle every journaled order before anything else goes out.
7. Halted, refused or unfilled: alert and retry until 15:30 ET. Then mark the plan unfinished; the next `decide` picks it up.

**Check first:** whether `place_stock_order` can carry these IDs through its several orders. It makes random ones and takes
`client_order_id` only for an earlier order in doubt. If not, add an optional ID maker, with tests that the intraday engines
behave as before.

**On TradeStation a restart can't look an order up by our ID.** It doesn't return that ID, and `find_order` only knows what the
same client object has sent; after a restart it raises `LookupError`. So use the journaled broker order ID. If there is none (lost
answer, then a crash), search the day's orders for the same symbol, side and shares since the journaled time. The account is the
engine's own, so a match is ours. If that stays unclear, stop and alert; never send again on a guess.

### `reconcile`

- Broker positions against the plan: every name, whole shares.
- Fill prices against the day's official open, in bps, buys and sells apart.
- **Shadow parity:** replay from the start of the previous year and compare with the saved book. A difference usually means
  rewritten price history; the saved decisions stay, and the report names the day and symbol.

### Cases to handle

| Case | What to do |
|---|---|
| Split or dividend between decision and order | Size from a fresh quote; compare it with the decision price and stop that name if they differ by more than 25% |
| Ticker change | A map in the universe file; until it is there, a missing bar for a held name blocks the decision and alerts |
| Takeover or delisting | Shares that turn into cash at the broker: record as closed, money waits for the next checkpoint |
| Name no longer tradable | Alert; the user decides |
| Half day | Nothing special: trades are done by mid-morning, and the bar is final by 18:00 |
| New year without a universe file | `decide` refuses, and warns from December 15 on |
| Name leaves the Large tier in January | Not ranked, so sold at the first checkpoint |

### Account

- **Its own separate account, at Alpaca or TradeStation** (decided; which of the two is open). The engine treats every position
  as its own, so it can't share with the other engines.
- **Build for both:** everything goes through `ExecutionClient`, and the broker is a setting. M0 to M6 don't depend on the choice.
- **Market data stays on Alpaca** with either broker. Data keys and trading keys are separate settings: `AlpacaData` reads
  `ALPACA_API_KEY` / `ALPACA_SECRET_KEY`.
- **The start must name the account,** check that the login can reach it, and refuse a live one without `--live`.

| | Alpaca | TradeStation |
|---|---|---|
| Test account | Paper account with its own keys | Simulator: `environment` is `sim`. The client treats **any other value as live** |
| Naming the account | `op_momentum_strategy/accounts.py` on branch `hgtp-additions` (not merged as of 2027-01-02) | `accounts.py` supports only Alpaca: extend it, or pass the account key. Without one the client takes the **first active account** |
| Settings | Per named account | `config.json` holds one `environment` and one `account_key`, which the stock engine uses. This engine needs its own two settings; never edit the shared ones |
| Login | Keys | OAuth tokens in `config.json`, shared with the other engines and saved under a lock. Use the code in `op_momentum_strategy/config.py`; a second copy of the token logic can log the others out |
| Live guard | `accounts.py` | `missing_live_flag_error` and `missing_account_error` in `op_momentum_strategy/cli/windows.py`. A client built directly has **no guard**, so the new CLI must call them |
| Refused orders | Error status | Can be status 200 with an error inside; the client turns it into an exception |
| Order lookup after a restart | By our ID | See "`trade`" |
| Live | One live account per person, and the high-growth engine is meant to use it | Needs an account besides the stock engine's |

### What to reuse

| Need | Code |
|---|---|
| Broker interface and clients | `trade_api/execution_client.py`, `trade_api/alpaca_client/client.py`, `trade_api/tradestation/client.py` |
| Orders with escalation | `op_momentum_strategy/order_executor.py`: `place_stock_order` |
| Never send twice | `op_momentum_strategy/order_submit.py`: `OrderSender`, `find_order` |
| Trading days, session close | `op_momentum_strategy/market_calendar.py`, `wave_strategy/session.py` |
| Alerts | `op_momentum_strategy/config.py`: `_notify` |
| A heartbeat, as an example | `op_momentum_strategy/high_growth_patterns/heartbeat.py` on `hgtp-additions` |

## Steps (one commit each, tests first)

| Step | Build | Done when |
|---|---|---|
| **M0** | `signals.py` from `light_picks.py`, `config.py` | Reproduces `picks_2026.csv` at every checkpoint (a later dividend or split can swap near-equal names: explain each one). Tests for the 500-session need, tie order, recent listings, missing bars |
| **M1** | `universe.py`: 2027 Large tier and top 7 | The 2026 rebuild is compared with the 2026 panel and every difference explained (share counts get revised); its top 7 equals `TOP7_BY_YEAR[2026]`. User confirms the 2027 top 7. `paper_lists` gets the 2027 entry |
| **M2** | `book.py`, `allocation.py` | Unit tests for every point under "Details that are easy to get wrong" |
| **M3** | `replay.py` with same-close and next-open fills | Same-close matches the `default` column of `UF/paper_default_tuning/default_intraday.pkl`: each year within 0.1 points, daily correlation above 0.9999. Next-open is within 0.5 points a year of `execution_timing.csv`. Explain anything larger |
| **M4** | `planner.py`, `state.py` | Replay with whole shares, the cash buffer and the 0.2% limit loses under 0.5 points a year against M3 at the chosen capital |
| **M5** | `execution.py` with a simulated broker | Partial fill, refusal, halt, lost answer, and a kill after every single step: after a restart, no double order and the right positions. All of it also with a broker that can't look up our IDs (TradeStation), and a test that no ID is longer than 22 characters |
| **M6** | `cli.py`, `reconcile`, `report.py`, alerts, a short guide | A full dry run over the last 3 months day by day gives the same book as one replay |
| **M7** | Paper account or simulator, at the broker the user names | See "Rollout" |
| **M8** | Live | Only on the user's decision |

Two things M3 should settle, because the backtest simplifies them:

- **The top 7 is rebalanced daily and free in the backtest.** The engine buys equal weights on the switch and resets them at
  checkpoints. Measure the difference.
- **Switching between book and top 7 costs a flat 0.1%** there. Use the real trades of a full change instead.

The ten-year replay needs the yearly panels (`UF/<year>/panel.pkl`) and the bar cache (`market_data/top_performers/`), which
exist only on this machine, as does `default_intraday.pkl` (`topn_test.py` and `default_intraday.py` make it again). Cash
earns the T-bill rate there (`^IRX` from yfinance). Run the replay here, never on the node.

## Monitoring

**Alert at once:** no decision by 21:00 ET, a plan not finished by 15:30, an unknown position, a mode change, a stop, positions
that differ from the plan, parity broken.
**Daily report:** mode, holdings with distance to their stop, equity, return since the start against QQQ and the replay, next
checkpoint, doubler share, cash-rule state.

**Stop and review with the user** (limits agreed 2027-01-02). The engine alerts and sends no new orders until the user says so:

- The account is 25% below its peak; the worst drop in the backtest was 23%.
- The account trails its own next-open replay by more than 1 point over two checkpoints in a row.
- Average fills are more than 15 bps worse than the official open over 50 orders.

## Rollout (each step confirmed with the user)

1. **Dry run:** `decide` daily, no broker, until one checkpoint has passed.
2. **Paper:** start at a checkpoint, so the book begins at equal weights. At least 4 checkpoints (two months), one stop or mode
   change, no manual repair, parity clean. Paper fills don't show real spreads and the paper broker passes orders on slowly at
   the open, so **judge correctness here, not profit.**
3. **Live, small:** only after the user's go-ahead; real slippage over two checkpoints before any more.
4. **Where it runs:** the trading node, with cron at 18:00 and 09:31 ET. Before that, run `decide` there while the other engines
   are up and watch the memory; 0.6 GB was measured on the Mac. The 09:31 job overlaps the intraday engines' busiest minutes, so
   if it slows them, start at 09:45 and check the cost in the replay.

## Risks

- **Silent data trouble** is the most likely failure: a short history, a split not adjusted yet or a missing feed gives plausible
  but wrong names. Hence the data gate, the golden file and the daily parity check.
- **Share counts come from yfinance** and set the size tiers. Some are wrong (`EXCLUDED_SYMBOLS`). Review the yearly file by eye,
  above all names that are new or near $10B.
- **Concentration:** names often share a theme and gap together. The stop works on closes, so a bad night can lose far more
  than 25% on one name.
- **The user may also hold these names elsewhere,** as the intraday engines trade several of them. Total exposure is not
  controlled by this engine.
- **Taxes:** nearly all gains are short-term, and a name sold at a loss can be bought back within 30 days (wash sale). None of
  this is in the backtests.

## Decisions

**Decided by the user, 2027-01-02**

| Question | Decision |
|---|---|
| Account | A separate one for this engine, at Alpaca or TradeStation |
| Doubler switch off: top 7 or QQQ? | **Top 7.** It made 4 points a year more than QQQ in 2017–2026 (33.6% against 29.2%), about the same in 2005–2016 (16.2% against 15.9%), and is more concentrated. It needs the yearly list (M1) |
| Stop-and-review limits | As listed under "Monitoring" |

**Still open.** None of them blocks M0 to M3

| Question | Recommendation | Needed by |
|---|---|---|
| Capital | The amount planned for live, also on paper, so that whole-share rounding is realistic | M4 |
| Alpaca or TradeStation? | Whichever account can also be the live one, so that paper tests the same broker code | M7 |
| 15 names, or 10–12? | 15: the tested default and the one tracked so far | M4 |
| Start at once or at a checkpoint? | At a checkpoint | M7 |
| Idle cash: leave it, or a T-bill ETF? | Leave it on paper; decide before live. The backtest earns the T-bill rate | M8 |

## Not part of this plan

Mid and Small books, `large_top3`, the short hedge, leverage, options, and any new rule or parameter. They have their own
research docs and would need their own plan.

## References

**Strategy and backtests** (`research/docs/`)

| Doc | What it holds |
|---|---|
| `paper_default_tuning_2005_2026.md` | **Main reference:** the default, its 2026 result, ten tests, commands to reproduce them |
| `recommended_rules_2020_2026.md` | The Large rule, its exit, daily and biweekly commands |
| `top_n_by_year_2017_2026.md` | Top 3, 5 and 10 books, year by year |
| `walk_forward_tuning_2020_2026.md` | How the 180-session score was chosen, and out of sample |
| `selection_filters_2020_2026.md`, `uptrend_formation_2020_2026.md` | Filters, features and caveats (survivorship) |
| `ranking_exits_2020_2026.md`, `rebalance_interval_2020_2026.md`, `concentration_2020_2026.md` | Stops, the two-week cycle, number of names |
| `qqq_gap_before_2018.md` (branch `historical-data-2005-2019`, worktree `../alpha_tech_tracker_hist`) | Doubler switch, top 7, market cash rule, 2005–2026 |
| `research_market_and_analysis_data.md` | Where the data is, and what isn't in git |

**Results and scripts** (`UF/`)

| Path | What it holds |
|---|---|
| `paper_default_tuning/` | Yearly tables, `default_intraday.pkl` (daily series of the default), `scripts/topn_test.py` |
| `momentum_top_n_engine_checks/` | This plan's checks: `light_picks.py`, `execution_timing.py`, `picks_2026.csv` (golden file) |
| `uptrend_formation_historical/qqq_gap/` next to `UF/`, same branch as the doc | Switch and cash-rule sweeps, `scripts/topn_caps.py`, `topn_caps_members.csv` (top 7 of every year) |

**Tests to extend:** `tests/unit/test_paper_lists.py`, `test_exit_watch.py`, `test_cash_rule.py`, `test_recommended_rules.py`,
`test_ranking_exits.py`, `test_selection_filters.py`.
**Engine patterns:** `HIGH_GROWTH_TICKER_PATTERNS_PLAN.md` in this folder, for order safety, accounts and rollout.
