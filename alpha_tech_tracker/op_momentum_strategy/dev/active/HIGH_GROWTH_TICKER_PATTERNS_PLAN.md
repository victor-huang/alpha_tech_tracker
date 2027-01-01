# High-Growth Ticker Patterns Strategy in the Trade Engine — Plan

**Status:** Draft 7, 2026-12-22, ready to hand off. Nothing of the strategy is built, and **building starts only when the
user says so.** New in this draft: the plan was tried out the way a new agent would use it, running every script and check
from clean folders. What was missing or wrong is fixed here: "Start here", "Order safety" and the thresholds under
"Monitoring". What only the user can settle is at the end.
**Scope:** `alpha_tech_tracker/op_momentum_strategy/`: a new strategy package, a small strategy interface with a runner
split out of the wave strategy runner, safer orders, broker accounts chosen by name, a CLI entry, a replay / parity
harness with a simulated broker, and a monitoring report.
**Research:** `research/findings/ten_ticker_intraday_rules_dec_2026.md` (sections 12, 17–21), scripts in
`analysis_scripts/ten_ticker_intraday_dec_2026/` (README there).
**Engine it runs on:** the trade engine (`op_momentum_trade_engine`, the program both live engines run), starting from its
`--strategy wave-setups` path (`wave_strategy_runner.py`, `guides/WAVE_STRATEGY_ENGINE_GUIDE.md`, built by
`WAVE_STRATEGY_TRADE_ENGINE_PLAN.md`; on Alpaca paper since 2026-12-02).

## Start here (for whoever builds this)

1. **Read** this plan, `guides/WAVE_STRATEGY_ENGINE_GUIDE.md`, sections 12 and 17–21 of the findings doc, and "Working
   rules for this repo" in `WAVE_STRATEGY_TRADE_ENGINE_PLAN.md` (the two known test failures it lists are fixed). Skip
   `multi_account_trade_engine.md` in this folder: another design for accounts, from April, never built.
2. **Order of work:** H0 (order safety), H1–H3 (ledger, daily context, rules and book), the research R1 and R3, then H4
   to H10. One commit a step, tests first ("Steps").
   **Status (2026-12-24):** H0 to H3 are built and committed, nothing is deployed. R1 and R3 are done and both ideas
   failed: no automatic crash pause, no puts (`research/findings/hgtp_crash_pause_and_puts_dec_2026.md`). H3b
   (additions to open positions: sizing, config, replay), H4 (interface and shared runner), H5 (the strategy), H6a
   (named accounts, asset flags, extended-hours orders), H6b (orders, exits, checks), H7 (command line, start-up checks)
   and H8 (reports, stop rule, heartbeat) are built on the branch `hgtp-additions`, with the guide
   (H10, `guides/HGTP_ENGINE_GUIDE.md`). Next: "Rollout", step c.
   Closing-auction orders are postponed: Alpaca has to approve them first. Until then the timed exit is the way out in
   paper and live.
3. **Ask the user first, every time,** before a deploy, anything on the EC2 node or in its crontab, an order on a real
   account, or turning on an option. The user does the pushing, **to a public GitHub repo:** no keys, account numbers or
   live engine settings in code, docs or commit messages.
4. **Never start an engine on this machine without `--mock-trade-execution`.** The `config.json` here holds live keys for
   both brokers, and TradeStation is its default broker. The engine now refuses to start on a live account without
   `--live` (`missing_live_flag_error`), but `--live` trades real money, and scripts that build a client themselves
   have no such check.
   Replays are always mock. Paper keys and a TradeStation simulator account come from the user.
5. **Baseline before the first change:** `python -m pytest tests/op_momentum_trade_engine tests/trade_api -q` from the
   repo root: about 3,200 passed, 23 skipped, none failed, in about 30 seconds. Write down your own number first, because
   other work goes on in the same checkout: it went from 3,204 to 3,208 during one evening (2026-12-22). From the commits
   alone it is 3,159.
6. **Work in the user's own checkout.** The cached bars (`market_data/cache/`), the lab's pickles
   (`logs/stock_pattern_20261212/switch10/`) and the scripts behind this plan's numbers
   (`logs/stock_pattern_20261212/plan_checks/`) weren't in git; H1 checked them in as
   `analysis_scripts/hgtp_plan_checks/`, all but `live_replay.sh`, which holds the live engines' settings and stays where
   it is. **Leave the user's own changes alone:** over 20
   modified files and about 200 new ones, and more can appear while you work. Stage your files by name; no `git add -A`,
   `stash`, `checkout` or `clean`.
7. Line numbers refer to commit c81995e. **hgtp** in file and flag names stands for high-growth ticker patterns.

### How to run the checks

All of these were run on 2026-12-22 (the replays over three days) and gave the results in this plan.

| Step | Check | How |
|---|---|---|
| H1, H3 | This plan's numbers and the book | the commands in `plan_checks/README.md` (30 seconds); it also says which script gives which number |
| H2 | The 12 rule pickles | part 3 of the same commands: made again from the bars, compared byte by byte |
| H4, H6b | The wave harness | commands: "Replay and parity" in `guides/WAVE_STRATEGY_ENGINE_GUIDE.md`; flags of `prod` and `all_on`: "How to verify a monitor step (A1–A4)" in `WAVE_STRATEGY_TRADE_ENGINE_PLAN.md`. The overnight run leaves out `--trend-filters`. All six runs together: 30 seconds |
| H0, H4, H6a, H6b, H7 | Both live opening-range engines unchanged | `plan_checks/live_replay.sh`, before and after the change, over 2–3 months: their own flags, mock fills, about 2 seconds a replay. Run it once first to fill the bar cache |
| R1 | Crash pause | `plan_checks/draft3_study.py` made the tables under "Crash pause" and "Idle cash". The point-in-time gap-down universe is `univ/gapdown_univ.py` in the study's folder; it also needs `leaders_dt/` (next to `switch10/`) and `adr_leader_orb_dec_2026/lib.py`, which aren't in git |
| R3 | Puts | `plan_checks/ssr.py` finds the 48 shorts, `plan_checks/option_bars.py` fetches minute bars of puts for their days. All 7 days sampled have them, but thin: the busiest put traded in 21 to 169 minutes of the day |

## Goal

Trade the ten-ticker study's **12-rule book** live as a strategy named **`high_growth_ticker_patterns`**, run by the
trade engine with `--strategy high-growth-ticker-patterns`. With the study's settings and the same bars, the engine's
decisions must match the research backtest (`top3_book.py`, the fixed book of section 19.4) trade for trade. The live
settings differ on purpose in five places: the exit orders, restricted shorts (skipped), fixed ranks, whole shares, and
no filter for days that end with missing bars.

Principles:

- **The strategy decides, the runner executes.** The strategy sends `Intent`s (`wave_strategy/intents.py`); the runner
  turns them into positions and orders. The strategy does no network or file I/O.
- **One rule implementation.** The live rules and an offline replay of the backtest use the same code, so parity is
  checked by running it, not by reading it.
- **The rule book is config, not code.** Tickers, rules and their parameters come from a JSON file, so a rule can be
  paused, or a new ticker-rule added after it passes the study's add-to-book test, without a code change.
- **Anything another strategy could use is shared code**, outside the strategy package.
- **Research before building.** The 12 rules are researched; every optional part has to pass its own test first.

## Decisions (user, 2026-12-22)

1. **Accounts:** its own paper account, chosen by configuration. Live: **Alpaca**, on an account for this strategy only,
   which the user provides when it is ready ("Accounts"). The broker may be switched later ("Switching the broker").
2. **Exit:** market-on-close orders, tested on the real account first ("Exit at the close"). Postponed until Alpaca
   approves them (2026-12-23); the timed exit until then.
3. **Restricted shorts:** skipped. Buying a put instead is built only if the research shows it pays ("Restricted
   tickers").
4. **Money:** a set capital, $10k or $30k, split evenly over 3 slots by default. A weighted split may come later; even
   for now ("Capital and slots").
5. **Idle cash** can go into QQQ overnight: an option, not enabled ("Idle cash").
6. **Crash pause:** test the simple mechanisms; if none works, take the hit on those days and go live without one
   ("Crash pause").
7. **Fixed rule ranks** from the evaluated backtest, with a tool to re-evaluate them when wanted ("Rule ranks").
8. **Defaults accepted,** once checked against the live engine ("Fit with the live trade engine"): $30k on paper and $10k
   for the first live stage, the whole-book stop rule (25% / 250 trades), QQQ overnight as its own strategy built last,
   keys in `accounts.json`.
9. **Adding to open positions** (2026-12-23): a general mechanism with two sources, idle slot money and backup money, set in
   the config. First uses: the idle slot on two-trade days, and doubling (or another multiple) on the third trade ("Adding
   to open positions").

The numbers under "Idle cash" and "Crash pause" come from a one-off study of the fixed book on 2026-12-22. The other new
numbers come from checks of the same day on a rebuild of the book from the cached bars, written from the rule table below
without the study's rule code; it matches the study's 1,530 trades exactly. H3 reproduces the live-settings backtest with
the engine's own code.

## What the strategy trades (from section 19.1 / 19.4)

| Entry | Ticker | Rule (type) | Condition at entry | Side | Exit |
|---|---|---|---|---|---|
| 09:35 | BE | `gap_fade`, long only since 2026-12-26 | gap < −0.5 ADR | long | close |
| 09:35 | PLTR | `gap_fade`, long only | gap < −0.5 ADR | long | close |
| 09:35 | CRWD | `gap_down_bounce` | gap < −0.5 ADR and the 09:30 bar closed up | long | close |
| 09:35 | ALAB | `prior_big_fade`, MA-down | \|prior open → close\| > 0.8 × prior ADR | against it (both) | close |
| 09:35 | ALAB | `prior_weak_close_buy`, MA-down | prior close in the bottom 20% of the prior range | long | close |
| 09:45 | APP | `qqq_agree_long` | APP and QQQ both above their open at the 09:40 bar's close | long | close |
| 10:00 | QBTS, RGTI, ASTS | `gap_trend_agree` | \|gap\| > 0.16 ADR; gap, 09:30–10:00 move and prior close vs MA20 all the same way | that way | 0.3 ADR stop, else close |
| 10:00 | SNDK, CRWV | `gap_follow` | \|gap\| > 0.16 ADR and the 09:30–10:00 move the same way | that way | 0.3 ADR stop, else close |
| 10:30 | MRNA | `qqq_catchup_long`, MA-up | QQQ above its open and MRNA below its open at the 10:25 bar's close | long | close |

"Close" is the 15:55 bar's close in the backtest and the closing auction live.

Definitions (all from `ticker_switch_lab.build`, prior sessions only):

- **Prior-session values** come from a real-session daily series (every session with bars, half-days included): prior
  close, ADR = 20-session mean of high − low, MA20, MA50 and its 10-session slope, prior OHLC and the ADR as known on
  the prior session.
- **MA stage:** up = prior close > MA50, MA20 > MA50 and MA50 rising over 10 sessions; down = all three the other way;
  else consolidation.
- **Gap** = (09:30 bar open − prior close) / ADR. Entry = the decision bar's close (09:30 bar for 09:35, 09:40 for
  09:45, 09:55 for 10:00, 10:25 for 10:30). Bar times are period starts, as in `wave_strategy/bars.py`.
- **Stop** = entry ∓ 0.3 ADR, checked on **5-min closes** after entry; the exit is that bar's close. This differs
  from `LiveTrade.on_bar` (intra-bar touch, filled at the stop level), so the strategy gets its own trade class.
- **Skips:** half-days are never traded; prior close (unadjusted for splits) below $10; missing prior data.
- **Book (`top3_book.py`):** at most 3 trades a day (a cap on trades, not on open positions: a stopped trade does not
  free a slot); entry times fill in order (09:35, 09:45, 10:00, 10:30); within a time, rules rank by score, in the
  study their mean % a trade over all earlier fired signals (5+ signals, else 0); ALAB's two rules on the same 09:35
  long count once; one position per ticker per day.

Data rules the engine has to respect:

- **A data gap costs more than one day.** A session under 90% of its bars is blank in the daily series. That blocks the
  ticker for the next 21 sessions (its ADR, MA20 and the prior day's ADR include the blank day), and 60 for the MA-stage rules (ALAB, MRNA).
  Since 2024 it happened to BE (2024-11-14) and QBTS (2025-03-12). The engine alerts it with the date the ticker comes
  back. Filling the blank day from the official daily bar would avoid it, but that changes the shared function: a
  separate commit with a new baseline.
- **Splits.** `fetch_bars`, which the study uses, returns raw prices; the lab corrects them with a table kept by hand
  (`sndk_patterns.SPLITS`). The engine fetches split-adjusted history every morning, as `drive_daily_wave_check.py` does,
  and never enters when the open is more than 45% away from the prior close. The largest real gap the book traded was
  36.5%; an uncorrected 2-for-1 split looks like −50%.
- **No look-ahead filter.** The lab only trades days that ended with all 78 bars, which nobody knows at 09:35. That and
  its volume warm-up hide 16 signals (−$2.3k together: 12 in 2021–22, 1 in 2025, 3 on days with a market-wide halt in March 2020). The live settings trade them; only the
  lab settings drop them.

### Backtest, with the lab's and the live settings (2020-01-02 .. 2026-12-18)

| Settings | Trades | P&L | Max drawdown | Worst day | Months + | 2020–23, a trade | 2026 |
|---|---|---|---|---|---|---|---|
| Lab, $10k a trade (section 19.4) | 1,530 | +$102.4k | −11.3% | −9.5% | 58 / 84 | +$43 | +$34.7k |
| **Live, $30k capital** ($10,000 a slot) | 1,503 | **+$94.1k** | −10.1% | −9.5% | 57 / 84 | +$37 | +$29.2k |
| **Live, $10k capital** ($3,333 a slot) | 1,503 | **+$30.8k** | −9.9% | −9.5% | 57 / 84 | +$12 | +$9.3k |

These rows have BE both ways. With BE buying only (2026-12-26, findings section 25) the live settings give 1,382 trades: +$97.3k at $30k
(max drawdown −11.7%), +$31.9k at $10k (−11.4%).

Drawdown and worst day are in % of the capital. "Live" = fixed ranks, restricted shorts skipped, no stop checks after
15:45, no 78-bar filter, whole shares. Cost as in the study (15 bps a round trip).

**What to expect: about +0.4% a trade**, the 2020–23 average, because the tickers and rules were chosen on data that
includes 2025–26 (sections 12.5, 18.3).

- **Judge it per trade, not per year.** 2020–23 had 134 trades a year, 2026 had 438.
- **For half of today's trades even that is untested.** QBTS, RGTI, ALAB (both rules), SNDK and CRWV have no 2020–23
  trades and made 236 of 2026's 438.
- **It takes patience.** Single trades vary by about ±$384 on $10k, so telling this edge from zero takes about 580 trades,
  1.3 years at 2026's pace.

## Capital and slots (decision 4)

- **`capital`:** a fixed amount from the config, not the account's equity, and never compounded. $30,000 on paper (= the
  study's $10k a trade), $10,000 for the first live stage. A change takes effect at the next start.
- **`slots`:** 3, which is also the most trades a day: a slot is used once a day, and a stopped trade does not give it
  back.
- **Slot money** = capital ÷ slots: $10,000 or $3,333. Shares = slot money ÷ price, **rounded down to whole shares**.
  Fractional shares would leave nothing idle, but Alpaca doesn't take them for closing-auction orders or for shorts.
- **Rounding costs little:** about 1% of the P&L at $30k and 3% at $10k. In 2026 it left 1.7% and 5.0% of a slot idle on
  average; SNDK, with shares above $2,000 before its split, 5.6% and 16%.
- **A share that costs more than a slot** is skipped with an alert and leaves the slot free. It never happened in the
  backtest (highest price: $2,167).
- **Each slot owns its money.** The runner today compares one shared balance with the size of a trade
  (`wave_strategy_runner.py:390`). With its default 15% round-up, this book loses its third trade on 72 of 163 three-trade
  days (−$7.7k). Rounding down alone doesn't fix it: at $30k, fills 10 bps worse than the signal price still drop 14 of
  them, 20 bps 42. So the new engine counts free slots and doesn't look at a balance. The wave engine keeps its own logic.
- **Start-up check:** the account's buying power must cover the capital (plus `backup_capital` when a live
  addition uses it) plus 3% (Alpaca values a new short at 3% over the
  ask), or the engine alerts and doesn't start. QQQ shares held overnight ("Idle cash") count as available money: they
  are sold at the open, before the first entry.
- **Weighted slots, later:** `allocation: even` is the only mode built. The money for a slot comes from one small class
  (`EvenSlots`), so another split can be added without touching the runner or the strategy. It can't simply follow the
  day's ranks: the 09:35 orders go out before the 10:00 signals exist. The weights have to go by order of use (first,
  second, third trade) or by rule. Tested first (R5).

## Adding to open positions (user, 2026-12-23)

Two sources of money can enlarge a position that is already open. When, how much and into which positions is set in the
config, so another case needs a new entry there, not new code. The study: section 22 of the findings doc.

| Source | What it is | First use |
|---|---|---|
| `idle` | the part of `capital` that no slot has used today | two trades and no more to come: the third slot's money is split over them |
| `backup` | extra money or margin on top of `capital`, set by `backup_capital` (default 0: none) | three trades: each position grows by a multiple of its size |

```json
"backup_capital": 30000,
"max_position": 2.0,
"additions": [
  {"name": "idle_slot", "source": "idle", "when": {"trades": 2, "no_more_entries": true},
   "share": 1.0, "into": "all_open", "mode": "live"},
  {"name": "third_trade", "source": "backup", "when": {"trades": 3, "latest": "10:00"},
   "multiple": 1.0, "into": "just_opened", "mode": "live"},
  {"name": "third_trade_all", "source": "backup", "when": {"trades": 3, "latest": "10:00"},
   "multiple": 1.0, "into": "all_open", "mode": "shadow"}
]
```

- **`when`:** `trades` = entries **filled** today, stopped ones included (exact number); `no_more_entries` = no live rule can
  still fire (entry time past, wrong MA stage, ticker not tradable or already traded, or no slot left): 10:00 or, when MRNA
  is in play, 10:30 (in the first years also earlier, before the 10:00 tickers were listed); `latest` = the last entry time that can trigger it. Checked each time all orders
  of an entry time have ended.
- **Refused by the config:** an `idle` rule without `no_more_entries` (a later trade would want the same money), and
  `just_opened` with `no_more_entries` (it would miss the trades opened before the last entry time).
- **How much:** `idle` takes a `share` of the idle money and splits it evenly. `backup` takes a `multiple`: the money
  **added**, as a multiple of what the position cost at its entry, earlier additions not counted. 0.5 = 1.5 times the size,
  **1.0 = doubled**, 1.5 = 2.5 times, 3.0 = 4 times. Whole shares, rounded down.
- **`into`:** `all_open`, or `just_opened` = the positions of the entry time that met the condition.
- **`mode`:** `live | shadow | off`, as for the rules. A shadow addition is logged with its P&L and uses no money.
- **Limits:** a source is never overdrawn. When the money is short, every position gets the same smaller part.
  `max_position` caps one position, in slots, all additions together. Buying power is read from the broker before the
  orders. A config with a `backup` addition and no `backup_capital`, or a multiple `max_position` can't hold, is refused.
- **An unfilled part of a slot is not idle money,** and a stopped trade doesn't return its slot: both stay used for the day.

**In the engine**

- **One function,** `strategies/additions.py`: open positions, trades so far, money left → list of (ticker, money). Used by the
  replay and by the engine. It knows nothing of rules, brokers or orders.
- **One new intent,** `ADD`: same ticker, same side. The runner checks it like an entry (short restriction, pause, fresh
  quote, buying power) and raises the shares and average price of the **same** position. The stop price stays; every exit
  sells all the broker holds. Positions known to refuse money (a restricted
  short) are left out before the money is split; when the broker refuses an addition, its money is not passed on.
- **Limit orders only,** given up after 5 minutes: 5 minutes' delay cost the idle slot nothing and doubling 12% of its gain.
- **An exit always wins:** a stop or the close first cancels a working addition and waits for its final state.
- **Each addition runs once a day.** `state()` and the list `decide()` returned are saved together, with the session's date,
  before the first order goes out (`state()` alone doesn't hold the list); after a restart its orders are looked up at the
  broker and it is not sent again.
- **`decide()` gets the scheduled entry time,** not the clock, or `just_opened` finds nothing. It refuses a position given
  twice or without a cost. An addition can come out at 0 shares: no order.
- **Reports** show the added money's P&L apart, by addition, so each can be judged and switched off on its own.

**Results** of the engine's own code (`hgtp_replay.py book --additions`; whole shares, $30k capital, 2020-01-02 .. 2026-12-18,
book +$94.1k, max drawdown −10.1%; the P&L grows in step with the multiple, the drawdown doesn't):

| Addition | Money on top of the slots | Added P&L | before 2025 | Max drawdown |
|---|---|---|---|---|
| Idle, 2-trade days | $0 (inside $30k) | +$16.1k | +$9.4k | −11.9% |
| Idle, 1-trade days ($20k more in one stock; needs `max_position` 3) | $0 (inside $30k) | +$11.3k | +$4.9k | **−34.5%** |
| Third trade, `just_opened`, 0.5 / **1.0** / 1.5 / 3.0 | $15k / **$30k** / $45k / $90k | +$21k / **+$42k** / +$63k / +$127k | +$4k / **+$9k** / +$13k / +$26k | −10.1% / **−10.1%** / −11.6% / −18.3% |
| Third trade, `all_open`, 0.5 / 1.0 / 1.5 / 3.0 | $15k / $30k / $45k / $90k | +$25k / +$51k / +$77k / +$154k | +$4k / +$9k / +$13k / +$27k | −10.1% / −12.4% / −15.3% / −23.9% |

Both third-trade rows are with `latest` 10:00, as configured. **`latest` makes little difference:** the 22 days whose third
trade came at 10:30 would add $0.8k to `just_opened` and take $0.7k from `all_open`. It is kept because it puts less money at
risk, not because it earns more.

- **Defaults:** idle money on two-trade days only; the third trade at 1.0. One-trade days stay as they are: the drawdown more than
  triples.
- **The backtest understates the risk of `backup`.** Its worst day had two trades. Three positions falling 20% on one day cost
  20% of the capital at slot size, 40% at 1.0, 50% at 1.5, 80% at 3.0. At 3.0, $120k is in use on $30k, 4x.
- **No condition on the open profit:** adding only to positions that were ahead made less in both cases.
- `just_opened` was found on the same data as the rest: paper has to confirm them, hence the shadow entry.
- **Order of going live:** `idle` with the strategy; `backup` on paper first, then with its own go-ahead (this is the
  leverage question R4), 1.0 before anything larger.

## Fit with the live trade engine (checked against its code, 2026-12-22)

One program, `op_momentum_trade_engine`, already runs as several processes, each with its own account:

| Engine | `--strategy` | Account | Money |
|---|---|---|---|
| Win-rate engine (`~/alpha_tech_tracker` on the node) | `or`, the opening-range engine | TradeStation, live | $80k, 8 slots |
| Stock engine (`~/alpha_tech_tracker_stock_engine`) | `or` | Alpaca, live | $15k |
| Wave engine (`~/alpha_tech_tracker`) | `wave-setups` | Alpaca, paper | $10k |
| **This one** | `high-growth-ticker-patterns` | Alpaca: paper first, then live | $30k on paper, $10k live, 3 slots |

**The two live command lines** are in `plan_checks/live_replay.sh`, as read on the node on 2026-12-14 (win-rate engine) and
2026-12-13 (stock engine). Ask the user whether they have changed since. That file stays out of git, because the GitHub repo
is public. The `trade_engines.sh` in this checkout is from May and has other flags.

**It plugs in beside the opening-range engine, not inside it.** `OpMomentumTradeEngine` (`trade_engine.py`) is built
around opening-range windows: a 30-second loop, an exit fixed 5 minutes before the close, one state file per checkout and
day. The new strategy uses the layer below it, as the wave engine does: command line and daemon, broker clients,
`order_executor`, `PositionSizer`, `PositionMonitor`, the bar broadcaster, Telegram, `fetch_broker_pnl.py`.

**The accepted defaults fit:**

| Default | In the live engine today | Fit |
|---|---|---|
| Set capital, 3 even slots | `--capital 80000 --top 8 --fixed-signal-alloc`: a fixed $10k a slot, whole shares, no shared balance | yes, the same idea |
| Stop rule for the whole book | keeps no P&L across days; its daily breaker counts only that day's realized losses | yes, but it needs a home: the nightly report works it out and sets the pause flag the engine reads |
| QQQ overnight as its own strategy | one process per strategy, each with its own PID, log and state | yes; the book's buying-power check has to count the QQQ shares |
| Keys in `accounts.json` | one `alpaca` and one `alpaca_paper` section in each checkout's `config.json` | yes, as `--account NAME` for every engine; without the flag nothing changes |

**What else the check found:**

| Found | So the new engine | Step |
|---|---|---|
| `--strategy wave-setups` accepts `--capital`, `--top`, `--stop-pct` and `--daily-max-loss`, and ignores them (tested) | refuses every flag it doesn't use | H7 |
| The live engine's daily loss breaker is on at $5,000 unless set, though its help text says "disabled" (`config.py:64`). That is half of a $10k capital | doesn't inherit it. A daily limit, if R1 finds one that helps, is in % of the capital | H9 |
| With the default `--feed sip`, the wave runner prices its orders on Alpaca's IEX quotes; with `--feed iex`, on TradeStation's consolidated ones (tested). In 7,167 quote pairs in the live log since June the median IEX spread was 236 bps, the consolidated one 8 | passes the feed itself, and doesn't start without a consolidated quote source | H7 |
| 96 of the live stock engine's 430 exits (22%) were made by hand, some in parts | runs the live engine's 2-minute sync with the broker (`position_monitor.py:1181`; the wave runner doesn't), writes a row for a part closed by hand, and reads the broker's shares before a closing order | H6b |
| `stop` waits 10 seconds, then kills the process (`cli/daemon.py`); one entry on 2026-12-21 took 2 min 10 s | saves every order before sending it, waits longer, and looks its orders up at the broker after a restart | H6b, H7 |
| The node runs `git pull` in both checkouts before it starts anything. A tracked file edited there can make the pull fail, and then neither live engine starts | keeps the config the user edits outside git | H7 |
| The opening-range engine's holiday calendar misses three holidays (MLK Day, Presidents' Day, Juneteenth) | uses `wave_strategy/session.py`, which has them and the early closes | H4 |
| `--live` doesn't protect a TradeStation account. That client takes its environment from `config.json`, so without `--live` it still traded live there. **Fixed 2026-12-22** for the trade engine: it refuses to start (`missing_live_flag_error` in `cli/windows.py`) | needs `--live` for a live account at any broker, and so do all the other engines. Both live command lines have it | H6a (keep the check for `--account`) |
| The runner's session ends 5 minutes after the close | makes that a setting: this engine needs about 15, for the 16:01 check and the extended-hours sale | H6b |

**Two bugs in the live engines,** found on the way, were fixed on 2026-12-22, apart from this plan (`bugs/BUGS.md`, G44 and
G45). The user deploys them; nothing is left to build here:

- **Early closes** (commit c81995e). The opening-range engine held positions until 15:55 also when the market closes at
  13:00. It now closes them at 12:55 and ends at 13:05. Its batch backtest still runs half-days to 15:55.
- **Failed positions requests** (commit ddb4848). TradeStation's and E*TRADE's clients answered "no positions" when the
  request failed, and the 2-minute sync then dropped the open positions as closed by hand. Every client's
  `get_open_positions` now raises, so an empty answer really means no positions. The new engine relies on that: when it
  can't read the shares, it changes nothing it tracks.

## Current architecture (the wave runner)

*As it was before H4, which did the rows on the interface, reports, clock, history and file names; line numbers are from
then.*

**Reused.** `WaveStrategyRunner` (`wave_strategy_runner.py`, 897 lines) already has the session loop and holidays,
`BarFeed` (warm-up, stream, 5-min aggregation, refetch, backfill, watchdog), intents → sized positions and orders
(`PositionSizer`, `order_executor.place_stock_order` with fill escalation, per-ticker order threads), closes through
`PositionMonitor._close_position`, failed-close retries, late-fill settlement, `BROKER NOT FLAT` checks, state file and
restarts, trades CSV, Telegram. `BarFeed`'s bars have no volume; the book needs none.

**In the way of a second strategy:**

| Today | Where | Needed |
|---|---|---|
| The runner builds `WaveSetupStrategy` itself and reads 29 of its members: 7 session times, 5 bar storage, 7 wave-only, 10 real strategy. The protocol in `strategies/base.py` lists 14 and nothing imports it | `wave_strategy_runner.py` | a small interface; the runner owns the clock and the bars |
| A skipped or failed entry is logged or alerted; the strategy never hears of it and would count the trade as taken | `:803`, `:419` | reports back to the strategy |
| Between the open and the close the strategy is only called when a bar arrives, so one halted ticker would hold up the 09:35 entries | `:191` | a call on the clock |
| Mock mode returns before the order code, so no replay or mock run ever tests an order | `:412` | a simulated broker |
| A position left open is alerted, then dropped at the next session | `:851` | kept, and sold at the next open |
| A lost broker response is read as "not placed" and another order goes out | `order_executor.py:1051`, `:1117` | order IDs and a lookup |
| Before a close, the broker's net shares for the ticker are read; two engines trading one ticker in one account break that | `position_monitor.py:709` | one engine per ticker in an account |
| Warm-up is 20 calendar days; this book needs about 70 sessions | `wave_strategy/feed.py:25` | history declared by the strategy |
| File names and messages are hard-coded for the wave engine | `:809`, `:845` | a file prefix and a label |

## Target design

```
 bars, clock ──► runner ── on_bar / on_time / on_report ──► strategy (rules, book, ranks)
                   ▲                                            │
                   └──────────── Intent (enter / exit) ─────────┘
 runner: checks → slot money → order or exit policy → broker (real, paper or simulated)
```

### Shared parts: `op_momentum_strategy/strategies/`

| Module | Contents | Wave engine |
|---|---|---|
| `base.py` | The interface below | through a thin adapter |
| `runner.py` | `StrategyRunner`: everything listed under "Reused", split out of `wave_strategy_runner.py` | its runner becomes a subclass |
| `slots.py` | `EvenSlots`: capital and slots | keeps its shared balance |
| `exits.py` | How a position is closed, chosen by name: `escalate` (today's limit → market), `timed`, `moc` | keeps `escalate` |
| `checks.py` | Checks before an entry order (table under "Restricted tickers"), manual pause | can use it later: its shorts meet the same restrictions |
| `daily_context.py` | `DayContext` per ticker and session: prior close, raw prior close, ADR, MA20, MA50 and slope, MA stage, prior OHLC, prior ADR, `tradable` + skip reason. **Shared with the lab:** `ticker_switch_lab.build` is changed to call it, so research and live compute prior values with one function | can use it later |
| `sim_broker.py` | The simulated broker | for its replays |

- `WaveStrategyRunner` keeps its file, import path and constructor. It becomes a subclass of `StrategyRunner` with what
  only the wave plan uses: drive gate, QQQ sleeve, overnight holds, shared balance, and the adapter.
- `WaveSetupStrategy` is not touched: the wave monitor uses it directly. It keeps its own bars and session times; the
  adapter hands them to the runner.
- `intents.py`, `session.py`, `bars.py` and `feed.py` stay in `wave_strategy/` and are imported from there.
- Nothing in `strategies/` or the strategy package names a broker; that stays in `trade_api/` ("Switching the broker").

### The strategy interface

```python
class Strategy(Protocol):
    def universe(self): ...               # tickers to trade, tickers only read (QQQ), history needed
    def start_session(self, ctx): ...     # clock (with the closing-order time), bars, prior-session values
    def on_bar(self, ticker, bar): ...    # every finished 5-min bar
    def on_time(self, now): ...           # once a second: entry deadlines, closing orders
    def on_report(self, report): ...      # what became of its orders
    def state(self) -> dict: ...
    def restore(self, state) -> None: ... # only the same session's state: the runner checks the date
```

- **Universe:** orders and the "broker is flat" check cover only the tickers to trade, never QQQ.
- **Intents carry their own facts** (`side`, `stop`, `entry_time`, `overnight`; new optional fields), so the runner stops
  reading the strategy's trade object. The monitor's alerts don't change.
- **A refused entry comes back at once,** as the return value of the call that sent it (a check failed, no slot, share too
  expensive, paused). The book then offers the next-ranked signal of the same entry time. The wave strategy ignores the
  value.
- **What happens to a sent order comes back through `on_report`:** filled, partly filled (the slot stays used), failed,
  closed. A failed entry frees its slot for later entry times only; the next-ranked signal isn't entered late. Orders run
  on per-ticker threads, so reports arrive one at a time under the strategy's lock.
- **For H5:** the contract is in `strategies/base.py`. Note an entry before giving it to `sink` (`state()` is called inside
  it), and take a report that comes twice as one: after a crash, the bar and the report being handled come again.
  `ALREADY_SENT` is not a refusal to pass on to the next-ranked signal. A `MOVE_STOP` before `FILLED` is dropped. An entry (ticker, setup, entry time) is sent once a session, only from the open to the
  close. `CLOSED` comes when the exit has filled; until then its slot is taken. An entry that was out at a crash comes back
  as failed and `unconfirmed`: don't use its slot.
- **For H6b, a close that was out at a crash:** with one order at a time the state still shows the position open, so look
  its order up before sending another. With order threads the state can show it closed: no report comes, and only the
  "broker is flat" check finds it if it didn't fill.
- **Entry deadline:** an entry time is decided once every ticker with a rule at that time (and QQQ if a rule needs it) has
  its bar, or 30 seconds after the bar's end. The feed closes a quiet ticker's bar after 20 seconds. A ticker still
  without a bar is skipped and logged, also if the bar arrives later.
- **Restart:** the runner replays the bars since the saved state. An entry whose deadline has passed is logged as missed,
  not traded (also in a running engine that gets to it more than a minute after the deadline); a stop hit in the meantime is sold at once.
- **The proof that it's pluggable:** the tests run a tiny second strategy (buy at 10:00, sell at the close) through the
  same runner. If that needs a runner change, the interface is wrong.

### The strategy: `op_momentum_strategy/high_growth_patterns/`

| Module | Contents |
|---|---|
| `rules.py` | One pure function per rule type (table above), registered by name: `evaluate(rule, ctx, bars) -> Signal(side, entry_bar, entry_price, stop) or None`. `bars` holds any ticker's bars so far, so a rule can look at QQQ or another stock. No state. |
| `book.py` | The daily selection: entry-time order, slots used today, ranking, ALAB same-trade merge, one position per ticker. |
| `ranks.py` | The score per rule: `fixed` (from the config, live default) or `rolling` (the backtest's trailing mean, only for parity with the lab). |
| `trades.py` | `PatternTrade`: the 5-min-close stop, `close_at`, `to_dict` / `from_dict`. |
| `config.py` | Loads and checks the config file ("CLI and files"). Command-line flags override it. |
| `strategy.py` | `HighGrowthTickerPatternsStrategy`: the seven methods around the modules above. It doesn't order additions yet (`ADD`, H6b), and it gives the closing orders at the runner's `close_orders_at` (the exit policies, H6b). |

```json
{"account": "hgtp_paper", "capital": 30000, "slots": 3, "allocation": "even",
 "exit": {"mode": "timed"}, "restrictions": {"short_action": "skip"}, "reference_tickers": ["QQQ"],
 "rules": [
   {"ticker": "QBTS", "rule": "gap_trend_agree", "entry": "10:00", "side": "both", "stage": "all",
    "params": {"gap_adr": 0.16}, "stop_adr": 0.3, "rank": 1.20, "mode": "live"}
 ]}
```

- **`mode: live | shadow | off`** replaces `enabled`. A shadow rule is evaluated and logged like a live one but sends no
  order and takes no slot. First use: the study's CRWD watch item (buy at 09:35 on MA-up days with |gap| > 0.25 ADR,
  section 12.6 item 9), tracked from January 2027.
- Intents: `ENTER` with `order=BAR_CLOSE`, action `BUY` / `SHORT`; `EXIT` with `order=STOP` or `MOC`, action `SELL` /
  `COVER`; `SKIP` / `INFO` for capped signals and skipped tickers, so the daily report can show what the cap dropped.

### CLI and files

- **A table of strategies** (`cli/strategies.py`): name → its arguments, how to run it, its log and PID file, how long
  `stop` waits. It replaces the wave strategy's special cases in `op_momentum_trade_engine.py` (`:90`, `:169`, `:201`)
  and `cli/args.py` (`:746`), so the next strategy is one more entry. `or` keeps its path.
- **Flags:** `--strategy high-growth-ticker-patterns` (built in `cli/hgtp.py`), `--hgtp-config`, `--hgtp-capital` (30000),
  `--hgtp-slots` (3), and `--account`, which every engine can use. A flag this strategy doesn't use is refused if it was
  typed; defaults don't count. The wave strategy keeps accepting everything its crontab line passes today.
- **Config:** the running one is `logs/hgtp_engine_config.json`, outside git like the wave monitor's. Its first version
  and a dated copy of every change go to `monitor_configs/`.
- **Own files:** `logs/hgtp_engine.pid`, `logs/hgtp_engine_<date>.log`, `logs/hgtp_engine_state.json`,
  `logs/hgtp_engine_trades_<date>.csv`, `logs/hgtp_engine_decisions_<date>.csv`. Runs beside the opening-range engines,
  the wave engine and the monitor.
- **Start-up checks,** each with an alert. The engine doesn't start unless the account matches ("Accounts"), the buying
  power covers the capital, the broker supports the configured exit, and there is a consolidated quote source. A position
  the state file doesn't know, in one of the book's tickers, blocks that ticker for the day.
- **Warm-up:** about 70 sessions of 5-min history per ticker (MA50 + 10-session slope + 20-day ADR) plus QQQ, from Alpaca
  SIP, split-adjusted, cached per day so a restart does not refetch. Live bars come from TradeStation; the live engine
  mixes the two the same way (`--score-feed sip`).
- **Pre-open data checks** (section 12.6 items 5–6): the computed prior close against the official previous close
  (Alpaca daily bar, `check_pc.py` logic); more than 1% apart → skip that ticker today and alert. Earnings days are
  traded but tagged in the decision log (H8), so that the trades CSV keeps the format all engines share.
- **As built (H7):** the checks run before a restart stops the running engine, and again in the engine. With positions or
  orders still open in the state file, missing quotes or too little buying power don't stop the start: the engine then
  only closes and buys nothing. The broker is asked 6 times in a minute when it can't be reached; wrong keys are refused at
  once. Mock runs have files of their own (`logs/hgtp_engine_mock*`), and a lock keeps a second engine off the same state
  file. The history is checked against the study's bars: all values of all 11 tickers equal on 2026-12-10 and 12-18.

### Accounts (decision 1)

- **Paper:** the user creates a paper account in Alpaca's dashboard (3 per user) and sets its starting cash to $30k.
- **Live: Alpaca, on an account for this strategy only.** The catch: **Alpaca gives each person one live account**
  ([account page](https://alpaca.markets/learn/live-trading-account-us-resident)), or one per type (individual, IRA)
  according to [its staff](https://forum.alpaca.markets/t/feature-request-more-paper-trading-accounts/18125), and the
  user's is the stock engine's. **Decided 2026-12-31 (user): the stock engine moves to TradeStation, and this strategy gets the
  Alpaca account** ("The live account" under "Rollout"). The ways around it that were looked at:
  - a **sub-account** with its own keys and buying power. In beta and not generally available in October 2026: ask Alpaca;
  - the **existing account,** if the stock engine stops or moves;
  - the **existing account, shared** with the stock engine. Engines read the broker's net shares per ticker, so no ticker
    may be in both. Today APP, CRWV and PLTR are: 77 of the stock engine's 411 entries since June. The buying power also
    has to cover both engines;
  - a **company account** (a manual application), or **another broker** (next section).

  An IRA can't sell short, so it can't run this book.
- **What the account needs:** margin with short selling enabled, at least the capital, no manual trades in the book's 11
  tickers, and **closing-auction orders allowed.** Alpaca's order page marks those "contact the sales team"
  (`docs.alpaca.markets/docs/orders-at-alpaca`), and nothing in this repo has ever sent one. Worth asking before funding.
- **Wash trades:** Alpaca applies that rule across all of a person's accounts, so an order can be refused while another
  engine has the opposite one working in the same ticker.
- **Keys** go into a new `accounts.json` (added to `.gitignore` first), one named section per account. Not into
  `config.json`: every TradeStation token refresh rewrites that file, and it was corrupted on 2026-12-14.
  `build_execution_client` and `fetch_broker_pnl.py` get an optional `account` argument; without it every engine keeps
  today's keys. The section names the broker, and an `--execution-broker` that says otherwise is an error.

```json
{"hgtp_paper": {"broker": "alpaca", "live": false, "account_number": "...", "api_key": "...", "secret_key": "..."},
 "hgtp_live": {"broker": "alpaca", "live": true, "account_number": "...", "api_key": "...", "secret_key": "..."}}
```

- **No fallback:** a missing section stops the engine at start-up. Today's paper client falls back to `ALPACA_API_KEY`,
  which could put this book's orders in another engine's account.
- **Start-up check:** the broker's account number must match the section's, or the engine stops. A live account needs
  `--live`, and `--live` needs a live account.
- **Built in H6a** (`accounts.py`). `restart` checks the account before it stops the running engine. `--account` is
  refused in replays. Still to do in H7: try again when the broker can't be reached for a moment (today the engine just
  doesn't start), and send an alert when the check stops the start.

### Switching the broker

Bars and rules don't depend on the broker: live bars come from TradeStation through the broadcaster, history from Alpaca's
data API with today's data keys. A switch only touches orders, positions and account data. Where our three clients stand
(H0 and H6a are the steps that build the missing part):

| | Alpaca | TradeStation | E*TRADE |
|---|---|---|---|
| Stock orders through the shared code | work, live today | work, live today | **fail:** every order raises `TypeError` on `trade_action`, and shorts aren't mapped (tested) |
| Own order ID, to find an order again | `client_order_id`, can be looked up (H0) | `OrderConfirmId`, 22 characters, not returned: search the day's orders (H0) | `clientOrderId`, random today |
| Closing auction | `cls`, until 15:50; our client can send it | `CLO` in its spec, cutoff not found; our client would send `CLS` as it is (tested) | not in our client |
| Extended-hours order | built (H6a): limit orders for the day only; not tried on an account yet | not checked | not in our client |
| Shortable / easy to borrow / tradable | built (H6a) | not in our client | not in our client |
| Quotes | IEX only without a data subscription, so TradeStation's are used | own, consolidated | own |
| A failed positions request | raises | raises | raises (tested with a stub only) |

**Kept neutral** by additions to the shared interface (`trade_api/execution_client.py`). They have defaults, so no other
engine or client changes. All are built except `closing_auction_cutoff` and `closing_auction`, which wait for Alpaca's
approval:

```python
class ExecutionClient(ABC):                    # existing class; only the new members are shown
    closing_auction_cutoff = None              # "15:50" at Alpaca; None = not supported, timed exit only (postponed)
    supports_extended_hours = False            # True at Alpaca
    def find_order(self, client_order_id): ... # the order, or None; raises if the lookup itself failed
    def asset_flags(self, ticker): ...         # tradable, shortable, easy_to_borrow; None = unknown
```

- `place_stock_order` gains `client_order_id`, `closing_auction` and `extended_hours`, all optional. A client that can't
  do what it is asked raises; it never sends something else instead.
- The engine asks before the open, not at 15:48: `exit.mode: moc` at a broker without closing auctions stops the start.
- Unknown flags: only the checks on our own bars apply (SSR, split-sized gap), and a refused short counts as skipped.
- **Built now: Alpaca's side,** and TradeStation's order IDs, because the live win-rate engine needs those (H0).

**To switch:** be flat and stop the engine; build and test what the table says is missing; add a section to
`accounts.json` and change `account` in the config; run the 1-share stage again (R2); start. The state file carries the
account number, so the engine doesn't start with open positions from another account.

### Order safety (step H0)

**Built 2026-12-22, not deployed** (`order_submit.py`, `bugs/BUGS.md` G47). Pushing the branch deploys it to both live
engines at the node's next pull. Repeated order IDs still have to be tried on paper and on the TradeStation simulator.

`place_stock_order` treats every error on submit, except "insufficient funds", as "not placed" and goes on to the next
price. If the order did reach the broker and only the answer was lost, a second one goes out. In a test with the real
function the broker held 100 shares and the engine recorded 50, on entries and on exits. **Both live engines** and the wave
engine (paper) use the same function, so this is its own commit, before anything else.

The same kind of mistake sits in three more places, and H0 covers them too (the first two tested with the real function):

- **The market order,** the last step, has no error handling. When its answer is lost the function raises, the engine
  notes a failed entry, and the broker holds the shares.
- **A failed status request** counts the whole order as filled: the engine recorded 100 shares while the broker had filled
  none and the order was still open. It has to keep asking.
- **The end-of-day close** sends its market order past this function (`position_monitor.py:822`).

None of this shows in the 159 stock engine logs on this machine: its five failed entries were real refusals. The win-rate
engine's full logs are only on the node. Option orders stay as they are: both live engines trade stock.

What to build:

- **Every order carries an ID made before it is sent,** at most 22 characters so that it fits TradeStation's
  `OrderConfirmId` (meant to prevent duplicates; check its v3 name on the simulator) as well as Alpaca's `client_order_id`.
  Both clients take it as an optional argument. The new engine also saves each order to its state file before sending it
  (H6b), so a restart can ask the broker what became of it.
- **After an error or timeout, look before sending again.** Alpaca finds an order by its ID. TradeStation doesn't return
  the ID, so there the day's orders are searched by ticker, side, shares and time. Found → carry on with that order. Not
  found → send again with the same ID. Lookup failed too → no new order, alert, keep looking.
- **A timeout on TradeStation requests,** which have none today, so a hung connection can't block an order thread.
- **"Insufficient funds" has to mean that.** Our Alpaca client reads every refusal with code 40310000 that way. On
  2026-08-19 a live CVNA buy was refused because the account held 60 shares the engine didn't know of; the log says
  "insufficient funds".
- How each broker answers a repeated ID isn't documented: try it once on paper and on the TradeStation simulator, with
  accounts from the user ("Still open").

### Exit at the close, stops and entries (decision 2)

**`exit.mode: moc` (the live design, postponed until Alpaca approves closing-auction orders).** Each open position gets a market-on-close order (`time_in_force=CLS`) and
fills in the closing auction, the price the backtest uses (+$102.4k; 15:55 would make +$98.3k, 15:50 +$92.6k).

- **Sent at 15:48.** Alpaca refuses `cls` orders from 15:50 ET for every stock
  (`docs.alpaca.markets/us/reference/postorder`), and after that they can't be cancelled either.
- **For the shares the broker really holds,** read right before sending. If the user has sold some by hand, a full-size
  closing order would open a short overnight. Shares can't be read → the timed exit below.
- **The last stop check is the 15:40 bar's close (15:45).** Stops that would fire later are ignored: the position is
  already on its way out. That affected 2 trades in seven years, −$26 in total.
- **A refused order** (or one not accepted by 15:49:30) falls back to the timed exit below for that position.
- **Not filled after the auction:** the engine checks every order from 16:01. Anything unfilled or part-filled is
  alerted at once, and the rest is sold with an extended-hours limit order (`extended_hours`, new in the Alpaca
  client). Still open after that: kept in the state file, alerted, and sold from 09:30 the next session, before any
  entry. This has to be built; the wave engine keeps its alert-only behaviour.
- **The exit policy owns the position's working order.** While a `cls` order is working, nothing else may sell that
  position: not the failed-close retries, not the end-of-session close.

**`exit.mode: timed` (paper, and the fallback).** Limit at the mid at 15:55, at the bid / ask from ~15:56, a market
order at 15:57:30, a last check at 15:58:30. Paper uses this mode, because one developer reports most closing-auction
orders expiring unfilled on Alpaca paper (7 of 37 filled). If the live account or a later broker doesn't take `cls`
orders, this is the live exit too, for about $3 less a trade at $10k. The runner's fixed 3-minute final retry becomes a
setting; the wave engine keeps 3 minutes.

**Stops** use `escalate` in both modes.

**Entries** use today's escalation (mid, then ask / bid, then market) with one change. A buy skips the mid-price step when
the spread is over $0.50 (`order_executor.py:1022`). On a $200 share that is 25 bps, less than ALAB's usual 09:35 spread
(30–43 bps, section 12.4), so most ALAB buys would pay the full ask. For this engine the limit becomes a % of the price.

**Real-account test before going live (R2):** the engine itself runs on the new account with at most 1 share an order
(`max_shares: 1`), so the code that will trade is the code that gets tested. Needs the user's OK.

### Restricted tickers and other checks (decision 3)

Checked at the entry time, before the order.

| Check | Applies to | How it is known | Action |
|---|---|---|---|
| Short-sale restriction (SSR) | shorts | our bars: the prior session traded 10% or more below its own prior close, or today has by the entry time | skip |
| Not shortable / not easy to borrow | shorts | the broker's flags, read before the open and again at entry | skip |
| Not tradable or halted | both sides | the broker's `tradable` flag; no fresh bar or quote at the entry time | skip |
| Open more than 45% away from the prior close | both sides | our bars | skip, alert as a possible split |
| Order worth more than its slot, or than its addition | both sides | shares × price | refuse, alert (guards against a bug) |
| Pause: by hand (C5) or by the whole-book stop rule ("Monitoring") | new entries | config or a flag file, no restart needed | skip |

A skipped signal is logged as `SKIP` with its reason, alerted, and does not use a slot.

**Skipping restricted shorts costs little:** 51 shorts that made +$6.7k in 2020–26 (a recount finds 50 and +$7.0k), and
the max drawdown improves from −$3.4k to −$3.0k.

**Puts instead of restricted shorts: not built, R3 failed** (2026-12-23: at a 10% spread 35 puts lose $4.9k, or make $0.3k
and lose $1.8k without the best two, depending on how exits without a print are valued; undecided at a 5% spread). The idea
was: buying a put is not a short sale, so neither short restriction applies. The design that was tested:

- **Contract:** in the money, delta about 0.7, nearest weekly expiry at least 2 days out (monthly if none), through
  `TimePremiumContractSelector`.
- **Size:** contracts = slot money ÷ (100 × price × delta), rounded, at least 1; skipped when one contract stands for
  more than 1.5 slots of stock.
- **How many fit:** at $30k capital 40 of the 50 trades (at unadjusted prices: SNDK traded far higher before its split).
  At $10k only 23 fit, the cheap stocks, which made just $18 a trade as shorts at that size. So puts are only worth a look
  at $30k.
- **Entry:** limit orders with the engine's price escalation, no market order; not filled → skipped. A spread wider
  than `max_spread_pct` → skipped.
- **Exit:** the rule's own exit, decided on the **stock's** bars (0.3 ADR stop on 5-min closes, else the close).
  Options have no closing auction, so puts always use the timed exit. Always sold the same day, never exercised.
- **Code:** `PositionMonitor` and `place_option_order_in_tranches` already handle options; the runner only opens stock,
  so it would need an option entry path and option positions in its state, CSV and broker check.
- **The doubt is cost.** The 40 trades made about $169 each on $10k of stock. A matching put costs very roughly
  $1.2–1.4k, and the engine's live option spreads have been 5–12% of the premium (Finding 45): about $60–170 a trade,
  so it could eat most or all of the gain.

### Idle cash (decision 5): QQQ overnight, optional, off

How idle the book is: no trade on 769 of 1,734 sessions (44%; 71% in 2020, 13% in 2026), and it holds nothing
overnight on any day. What the free cash would have made on $30k, 2020–26, 2 bps a round trip:

| Use of the free cash | P&L | Max drawdown | Comment |
|---|---|---|---|
| QQQ 10:35 → 15:55, days with no trade | −$11.1k | −$12.6k | loses |
| same, only while QQQ trends up | −$2.0k | −$3.4k | loses |
| QQQ overnight, every night | +$14.9k | −$11.1k | 2022 −$8.5k |
| **QQQ overnight, only while QQQ trends up** | **+$7.1k** | −$4.2k | 2026 −$1.7k; 850 nights |
| T-bill ETF held all the time | about +$1.2k a year at a 4% yield | ≈ 0 | an estimate, not backtested |

"Trends up" is the wave engine's sleeve filter (above the 200-day average and up over 10 sessions), so early 2020 has
no 200-day history and counts as off.

- **Not "no trade by 10:30, so buy QQQ until the close".** That is the version that loses. The money is overnight.
- **Built last, as its own small strategy** on the same interface instead of more special cases in the runner: buy
  near the close while the filter is on, sell from the next open before the 09:35 entries. It can share the account
  because the book never trades QQQ. It has its own on / off switch and a cap on the cash it may use.
- With market-on-close exits the book's cash is only free after 16:00, so on trade days the QQQ buy overlaps the open
  positions for a few minutes. That needs a margin account. If a closing order fails to fill, the account holds both
  overnight; the engine alerts it.
- The book's trades come first: QQQ never uses a slot or blocks an entry.
- T-bills stay a possible later mode; not planned now.

### Crash pause (decision 6)

**The obvious version hurts.** Pausing on QQQ's state at the previous close was checked first, on the book's 491
buy-the-dip longs (BE, PLTR, CRWD, ALAB, MRNA; +$50.5k):

| Pause the dip-buys when QQQ (at the prior close) | Trades paused | P&L given up | Book max drawdown (−$3.4k without) |
|---|---|---|---|
| closed below its prior 20-day low | 51 | $21.0k | −$4.8k |
| fell 5%+ in 5 days | 29 | $15.5k | −$3.4k |
| fell 7%+ in 10 days | 25 | $16.3k | −$4.8k |
| is 8%+ under its 20-day high | 63 | $19.6k | −$4.8k |
| 10-day volatility 35%+ | 44 | $10.5k | −$3.4k |
| fell 3%+ yesterday | 25 | $4.3k | −$3.1k |

Every one gave up money, in both 2020–23 and 2024–26: the dip-buys earn most just after a sell-off. **But that is
flattered by hindsight:** these tickers are known survivors. The same kind of trade on a point-in-time universe lost
$107k in Feb–Apr 2020 (section 16.2). And the risk is real on the day itself: on QQQ's 20 worst days the dip-buys lost
$4.6k and the book $2.7k.

**Result (R1, 2026-12-23): none of C1–C4 passes, so the book goes live without an automatic pause;** C5 stays
(`research/findings/hgtp_crash_pause_and_puts_dec_2026.md`). What follows is the test as it was planned.

So if anything helps, it acts on **what happens during the day**, not on yesterday's market. To test in R1:

| # | Mechanism | Setting to test |
|---|---|---|
| C1 | **Emergency stop** on trades held to the close, which have none today | 5-min close 0.75 / 1.0 / 1.5 ADR against the entry |
| C2 | **Daily loss limit:** no new entries, and optionally close everything | day's open + closed P&L below −3% / −5% / −7% of the capital (worst backtest day: −9.5%) |
| C3 | **Falling market at entry:** skip dip-buys while QQQ is down hard today | QQQ −1.5% / −2% / −3% from its prior close and below its open |
| C4 | **Cap on dip-buys in one day** | at most 1 / 2 |
| C5 | **Manual pause** by config or a flag file, no restart needed | none; always built (H6b) |

**One round, rules fixed before the run:** settings chosen on 2020–23, checked unchanged on 2024–26, on the book and on
the point-in-time gap-down universe. A mechanism is used only if it reduces the loss on QQQ's 20 worst days and the
worst day, does not deepen the max drawdown, and costs at most 10% of the P&L in each period.

C1, C3 and C4 would live in the strategy package. C2 and C5 belong in the shared checks: the opening-range engine has a
daily loss breaker (`trade_engine.py:1349`), the wave runner has none.

**If none passes, the book goes live without one** (user, 2026-12-22): take the bad day, keep C5, and control the risk
with the capital. What that means:

- Worst backtest day −9.5% of the capital (2020-07-15); the next four −4% to −5%.
- The backtest understates a real crash: only 81 trades in 2020, and most of these tickers weren't listed yet. All
  three trades falling 20% on one day would be −20% of the capital; 2× leverage doubles both.
- So R4 (leverage) is decided with that −20% day in mind.

### Rule ranks (decision 7)

- Each rule's `rank` score in the config is fixed: its mean % a trade over the evaluated backtest. Today's scores: ALAB
  prior-big fade 2.46, ALAB weak-close 1.59, RGTI 1.37, QBTS 1.20, PLTR 1.09, SNDK 0.87, CRWD 0.80, MRNA 0.67, BE 0.67,
  ASTS 0.42, APP 0.37, CRWV 0.28.
- Ranks only decide who trades when more signals fire than slots are left, about 60 days in seven years. Going from
  rolling to fixed ranks changed nothing in 2020–23 or in 2026. Every signal is still recorded.
- `analysis_scripts/hgtp_evaluate.py`, built from the study's own scripts (`top3_book.py`, the per-rule table of
  section 12.6), re-evaluates on demand:
  - `hgtp_evaluate.py --start --end`: per rule trades, $ a trade, win rate, drawdown, by year, last 30 / 60 trades, live
    trades next to the backtest, and the proposed rank beside the current one.
  - `--slots 3 5`: compares book sizes. `--write-config FILE`: writes a **new dated config** for review; the live
    config is never changed by the tool.
- Suggested rhythm: once a year, or when a rule is added or paused. Not after a short drawdown: the study found recent
  results don't predict the next ones.

### Replay, parity and the simulated broker

`analysis_scripts/hgtp_replay.py`, on the harness of `wave_monitor_replay.py` (fake clock, replay client, session replay):

- `book --start --end`: runs `daily_context` + `rules` + `book` over cached SIP 5-min bars and writes the book's
  ledger (every fired signal with its % a trade, taken flag, cap drops). Used for the backtest parity, the
  re-evaluation and the daily check. `--lab-settings` = 16:00 exit, rolling ranks, restricted shorts traded, $10k a trade
  without rounding, only days with all 78 bars, the lab's volume warm-up.
- `run` (built in H5): the strategy through the shared runner on 5-min bars, mock fills, `--restart` to kill the engine at
  given times, compared with `book`.
- `run --broker sim` (built in H7): the same through the real order code and the simulated broker, with the timed exit; after
  each day the broker has to be flat and its cash equal to the P&L in the trades CSV. 2026-10-01..12-18: every signal, trade
  and addition as in the ledger, fills within a cent, also with three restarts a day.
- `parity <ledger> <engine run>`: every taken signal traded at the same entry / exit price and reason.

**The simulated broker** answers the calls the order code makes (quote, place, status, cancel, positions, account), fills
from the replayed bars, and keeps its own positions. It can be told to misbehave: refuse an order, fill part of it, lose a
response, route late, refuse `cls` after 15:50, leave a closing order unfilled. After every replayed day its positions
must equal the engine's. Without it, market-on-close would run for the first time with real money: mock never reaches the
order code, and paper uses timed exits. Two traps:

- The order code sleeps for real (2 to 30 seconds a step), so the replay replaces `time.sleep` with the fake clock and
  runs orders one at a time.
- Don't set the opening-range engine's replay clock (`replay.py`): with it `PositionMonitor` skips the check of the
  broker's shares, one of the things to test.

## Research before building

| # | Question | Decides | When | It passes if |
|---|---|---|---|---|
| R1 ✗ | Does a crash pause during the day help? **No** | C1–C4 | after H3 | a mechanism meets the rules in "Crash pause", which are fixed before the run |
| R2 | Do closing-auction orders work on the live account? | live `moc` | when the account is ready | accepted at 15:48, filled at the official close, reported by 16:05; long and short, a NYSE and a Nasdaq stock |
| R3 ✗ | Do puts pay for restricted shorts? **No** | any put code | after H3 | the 48 restricted shorts since Feb 2024, on Alpaca's historical option prices, still make money at a 10% spread, also without the two best trades. Only matters at $30k capital |
| R4 | More money than the account holds (leverage)? | capital above the account's equity | after paper and the first live months | the user decides. Section 21 suggests 2× or a capped 3×; past ~$100k a trade the 15 bps no longer holds on ALAB / BE |
| R5 | Weighted slots instead of even? | a second allocation mode | any time after H3 | better P&L per $ of max drawdown in 2020–23 and in 2024–26, by order of use or by rule |

R3 also checked what Alpaca's asset flags show for a stock under SSR: nothing, it stays shortable and easy to borrow. R1, R3 and R5 only need the ledger and the replay
(H1–H3), so they can run while the engine is being built. Only their own code waits for them.

## Steps (one commit each; tests first; full suite each step)

| # | Commit | Prod impact | Verify |
|---|---|---|---|
| H0 | **Order safety:** order IDs, lookup before a resend (also for the market order and the end-of-day close), no fill assumed from a failed status request, a timeout on TradeStation requests, "insufficient funds" only when it is that | 🚀 both live engines and the wave engine (paper) | tests with a broker that loses the first response, the second, the market order's, a status answer, or the lookup: broker shares = engine shares, entries and exits, both brokers; a refusal for held shares isn't logged as missing funds; all other order tests unchanged; `plan_checks/live_replay.sh` the same before and after |
| H1 | **Ledger:** `top3_book.py` writes the picks (`top3_book_trades.csv`: day, rule, side, entry / exit bar, %, taken) and every fired signal; the studies behind this plan's numbers checked in; frozen as `backtest_result/hgtp_baseline/` | none | the ledger sums to the 19.4 table (+$102.4k, 1,530 trades) |
| H2 | **Daily context:** `strategies/daily_context.py`; `ticker_switch_lab.build` switched to it | none (research code) | the lab's 12 rule pickles unchanged (byte-identical `persistence_*.pkl` / `extra_*.pkl`) |
| H3 | **Rules and book:** `rules.py`, `trades.py`, `book.py`, `ranks.py`, `config.py`, `slots.py`, `hgtp_replay.py book` + unit tests (each rule type both sides, stop on close vs touch, cap, entry-time order, fixed and rolling ranks, ALAB merge, one per ticker, half-day / $10 / missing-prior skips, even slots) | none | `--lab-settings` = the H1 ledger trade for trade; the live settings recorded as the second baseline (1,503 trades, +$94.1k at $30k, +$30.8k at $10k); every rule gives the same signal when the bars after its decision bar are cut off |
| R1, R3 | Research, on H1–H3 | none | above |
| H3b | **Additions:** `strategies/additions.py`, its config keys, `hgtp_replay.py book --additions` + unit tests (conditions, share and multiple, short money, `max_position`, shadow) ("Adding to open positions") | none | the replay gives the result table of that section; with `additions` empty the live-settings ledger is unchanged; a third baseline is recorded |
| H4 | **Interface and runner:** `strategies/base.py`, `strategies/runner.py`, the wave subclass and adapter, `on_time`, `on_report`, slots, file prefix and label | 🚀 wave engine (Alpaca paper) | wave harness byte-identical: `prod` and `all_on` monitor baselines, engine parity 140 / 140 and 142 / 142, overnight 222 / 222; the tiny test strategy runs without a runner change. **Done 12-23**, and with a scripted broker (partial fills, refusals, lost answers, failed and late closes, restarts) old and new runner give the same orders, logs and files, serial and parallel; reviewed, findings fixed |
| H5 | **Strategy:** `strategy.py` + tests (lifecycle, waiting for QQQ, deadline with a halted ticker, refused and failed entries, stops, close decision, `state()` / `restore()` round trip, restart mid-trade) | none | strategy-only replay of 2026-10-01..12-18 (2–3 months, the usual replay window) = H3's live-settings ledger. **Done 12-23** through the shared runner (`hgtp_replay.py run`): 147 signals, 112 trades, all the same, also with up to 5 restarts a day; the same for 2020-02-20..04-10 and January–February 2022 |
| H6a | ✅ **Built 2026-12-23, without the closing-auction part.** **Broker side:** `accounts.json` and `--account` (engines and `fetch_broker_pnl.py`), the additions to `ExecutionClient` with Alpaca's side of them | 🚀 shared code; nothing changes without `--account` | each addition by unit test; a client without it raises; missing section, wrong account number and paper / live mix-up (TradeStation without `--live` too) stop the start; existing client tests unchanged |
| H6b | ✅ **Built 2026-12-23, without the closing-auction part.** **Orders:** the `ADD` intent, exit policies, checks, pause, leftover positions, hand-closes, orders saved before sending, session end as a setting, spread limit in %, simulated broker | 🚀 shared code; the wave engine's behaviour unchanged | wave harness byte-identical; each check by a unit test (SSR today and carried over, no fresh bar, split-sized gap, ...); the simulated broker's misbehaviours one by one, a hand-close (full and part, before and after the closing order) and a kill during an order: engine and broker positions equal after each |
| H7 | ✅ **Built 2026-12-24.** **CLI:** `cli/strategies.py`, `cli/hgtp.py`, `--strategy high-growth-ticker-patterns`, refused flags, start-up checks, own files and `stop` wait | 🚀 trade engine CLI | opening-range engines (`plan_checks/live_replay.sh`) and wave engine unchanged with the flags they run with today; `run --engine` on 2026-10-01..12-18 with `moc` exits = H3's live-settings ledger, in mock and with the simulated broker |
| H8 | ✅ **Built 2026-12-24.** **Reports:** the P&L of each addition apart, `hgtp_report.py` with the whole-book stop rule, `hgtp_evaluate.py`, decision log, heartbeat check, Telegram summary | none | report on H3's live-settings ledger gives the thresholds under "Monitoring"; a made-up losing record sets the pause flag |
| H9 | ~~**Crash pause:** only the mechanisms that passed R1~~ none passed, nothing to build | none until enabled | replay with it off = unchanged |
| H10 | ✅ **Built 2026-12-24.** **Docs:** `guides/HGTP_ENGINE_GUIDE.md`, rows in `op_momentum_strategy/CLAUDE.md`, a recommendation in the findings doc | none | — |

**Later, each after its research and with its own go-ahead:** puts (R3), the QQQ overnight strategy, weighted slots (R5),
leverage (R4).

H0, H4, H6a, H6b and H7 change code that running engines load, and both live engines pull the same branch: a push reaches
them at the next 03:30 ET pull. Deploy after the close and before that pull, one step at a time, and tag it
(`deploy-H0`, ...).

## Monitoring (section 12.6, built in H8)

`hgtp_report.py`, after each close and weekly:

- **Per rule:** live trades, $ a trade, last-30 mean vs the rule's bootstrap p5, drawdown vs 2× the backtest max (table
  below). APP, CRWV and ASTS are judged on 60+ trades. A rule past a threshold is flagged **for the user to pause**
  (`mode: off` in the config); no automatic pausing or promotion, since the study found month-to-month results
  uncorrelated and every switch-to-what-works method lost.
- **The whole book:** no new entries until the user has reviewed it when the live P&L falls **25% of the capital below its
  peak**, or is **below zero after 250 trades**. The report works it out from the trades CSVs, because no engine keeps P&L
  across days, sets the pause flag and alerts; only the user clears the flag. Resampling 2024–26 days: this fires within a
  year in about 1 case in 10 when the edge is real (+$43 a trade), and in about 7 in 10 when there is none.
- **Engine vs broker, every day:** the engine's P&L equals the broker's fills (`fetch_broker_pnl.py --account ...`), as in
  the wave engine's paper weeks, or the difference is explained.
- **Fill parity:** entry fill vs the decision bar's close, exit vs the 16:00 close, spread paid vs 15 bps (ALAB's
  09:35 spread is 30–40 bps). An extra 10 bps a round trip costs a quarter of the expected edge.
- **Ticker character:** 180-session gap-fill rate on the fade names (BE, CRWD, ALAB; at risk below ~50%), 20-day ADR %
  (the edge needs ~5–6%+), signal frequency vs the backtest, price ≥ $10, splits.
- **Same-bet warning:** QBTS and RGTI agree trades the same way on the same day are one bet; the report counts them.
- **Engine vs recompute:** the engine's trades vs the nightly `hgtp_replay.py book` on that day's SIP bars;
  differences are feed (TradeStation vs SIP) or execution, logged with the cause.

**Thresholds per rule,** from the live-settings backtest at $10k a slot (`plan_checks/rule_stats.py`); the dollars scale
with the slot money. "p5" is the 5th percentile of the mean of 30 (60) trades drawn from the rule's own trades, so it moves
by a few dollars from run to run. The table in section 12.6 can't be used: it has seven of the twelve rules and dates from
before the fix of section 19.4.

| Rule | Trades (2026) | $ a trade | sd | Win | Max drawdown | p5 of 30 | Mean of 30 below zero | p5 of 60 |
|---|---|---|---|---|---|---|---|---|
| ALAB prior-big fade | 41 (16) | +$270 | $583 | 68% | −$1.2k | +$105 | under 1% | +$153 |
| RGTI | 51 (36) | +$136 | $438 | 59% | −$1.4k | +$8 | 4% | +$45 |
| QBTS | 59 (38) | +$131 | $391 | 54% | −$1.1k | +$17 | 3% | +$50 |
| PLTR | 86 (14) | +$103 | $412 | 57% | −$2.0k | −$15 | 8% | +$18 |
| SNDK | 123 (79) | +$84 | $335 | 52% | −$2.0k | −$13 | 8% | +$15 |
| ALAB weak-close | 37 (15) | +$84 | $416 | 62% | −$1.1k | −$39 | 13% | −$2 |
| CRWD | 68 (11) | +$80 | $329 | 57% | −$0.9k | −$15 | 9% | +$12 |
| MRNA | 168 (33) | +$59 | $313 | 62% | −$2.2k | −$37 | 15% | −$8 |
| BE, buys only (to 12-23) | 115 (25) | +$134 | $493 | 57% | −$1.9k | −$12 | 7% | +$31 |
| APP | 446 (65) | +$31 | $306 | 54% | −$3.2k | −$61 | 29% | −$33 |
| CRWV | 93 (52) | +$23 | $372 | 41% | −$5.3k | −$84 | 38% | −$53 |
| ASTS | 81 (20) | +$23 | $528 | 38% | −$3.6k | −$119 | 44% | −$81 |

"Mean of 30 below zero" is how often that happens with nothing wrong: often enough for the last three to need 60 trades. CRWV
leans on its restricted shorts: with them it made $48 a trade.

**As built (H8):**

- `hgtp_report.py` works the thresholds out from the frozen ledger each time; the table above is for reading. It never
  switches a rule off. With `--enforce` it writes the pause file when the stop rule has fired; `--reviewed "TEXT"` removes
  it, notes the reason in `<prefix>_reviews.jsonl`, and the stop rule counts what is sold after that moment. **Also use `--reviewed` on
  the move from paper to live:** otherwise paper results count towards the live stop.
- The pause file, state, trades and decision log carry the engine's prefix (`hgtp_engine` or `hgtp_engine_mock`), so a mock
  record can't pause the paper or live engine.
- An addition's P&L is its shares at the position's average exit; the rest is the rule's own, and only that is compared
  with the backtest. A shadow rule's own P&L is only in `hgtp_evaluate.py`: the engine has no exit for it.
- `hgtp_replay.py run --logs-out FOLDER` writes the files the engine would have written, to try the report on. From
  2026-10-01 to 12-18 they are the same with and without three restarts a day.
- `--recompute DAY` runs the strategy again on Alpaca's bars (it replaces the nightly `book` run named above) and lists
  other decisions with their distance to the cutoff.

**Decision log:** one row per rule per session, also when it didn't fire: inputs, distance to the cutoff, rank, what was
done and why, the config's hash and the code's commit. About 3% of the gap signals since 2025 (20 of 640) cleared their
cutoff by less than 0.01 ADR, around 7 bps of price, so a feed difference will flip one now and then; the log shows which.

**Heartbeat:** a separate cron script checks shortly before and after the open that the engine is running and its bars
are fresh, and alerts if not. On 2026-12-15 the wave monitor never started, and no alert inside it could have said so.

## Rollout (crontab / account changes each confirmed with the user)

**Status (2026-12-24):** the code is done except the closing-auction exit. The order fixes (H0 and the branch `hgtp-next`) are
merged into `open_market_momentum_stategy` and pushed on 12-24. The strategy itself is on `hgtp-additions`.

| Step | Who | When |
|---|---|---|
| a. ✅ Push the order fixes | user | done 2026-12-24 |
| b. Check that session, the first live one on the new order code: all three engines, from the logs | agent | Mon 2026-12-28, after the open and after the close |
| c. Stage 1 below, mock on EC2, from a checkout of its own (next paragraph) | the user pushes the branch `hgtp-additions` and OKs the changes on the node; the agent sets it up | installed 2026-12-24; first session Mon 2026-12-28, about 2 weeks |
| d. ✅ Merge the live branch into `hgtp-additions` and run all checks again | agent | done 2026-12-31. The other way round, into the live branch, later: until then the other engines never load this code |
| e. Stage 2, paper, with the fourth slot; the mock goes on beside it for the first week, without alerts | the user gave the paper account; the agent sets it up after the push | from Mon 2027-01-04 (a week earlier than planned: paper tests the orders, the mock can't), 4–6 weeks |
| f. Stages 3 and 4, live | the user decides at each one | after paper |

**The mock engine runs from its own checkout,** `~/alpha_tech_tracker_hgtp` on the branch `hgtp-additions`, so the live
engines never load the new code. Shared with them: the machine and the broadcaster, which needs six more tickers (QBTS, RGTI,
ASTS, BE, ALAB, CRWD).

**Installed 2026-12-24:** the checkout, the six tickers and the cron lines (New York time): start 04:05, heartbeat 09:20, 09:41
and 10:15, report 16:30. All go through `~/hgtp_mock.sh start|stop|status|heartbeat|report`; `start` pulls the branch first.
Tried with the market closed: the start as cron does it (it ends by itself when there is no broadcaster), history load (21 s,
193 MB), report, heartbeat, TradeStation's bars for the six tickers. Not yet seen: a session with the live feed.

**Memory:** the machine was upgraded on 2026-12-24 from 905 MB to 1.9 GB (about 1.4 GB available with no engine running).
Watch it on the first days all the same.

Before step d the user's own uncommitted change to `op_momentum_strategy/CLAUDE.md` has to be committed: the branch edits that
file too, and git refuses the merge otherwise.

**BE's rules changed on 2026-12-30 (user):** `monitor_configs/2026-12-31_hgtp.json`. BE buys at 09:35 when it opens over 0.5 ADR below a *down*
day's close, and is shorted at 09:45 when, in a downtrend, it opens below an *up* day's close. The old buy after any day stays as a shadow rule. Study:
sections 17 and 18 of `research/findings/rule_selection_hindsight_dec_2026.md`. In the book, 2020 to 2026-12-30 at $10k a trade: +$109.3k against +$100.4k; the
short makes the difference, the narrower buy alone would cost $2.2k. The engine's own config on the node has to be replaced by hand.

**Nothing to fix before paper.** This plan said until 2026-12-28 that an order request to Alpaca has no time limit. It has one,
30 seconds without an answer, on every request since 2026-04-13 (`AlpacaAPIClient._apply_request_timeout`). Checked against a
local server that never answers: placing, status, cancel and lookup each give up after 30 s. The engine then looks for the order
by its ID before it sends anything else (H0). With Alpaca silent all the time it gives up on an exit order after about 90 s, alerts, and tries the close again later.

**The live account (decided 2026-12-31).** The opening-range stock engine moves to the user's TradeStation margin account; this
strategy takes over the Alpaca live account when it gets there (step f). The order matters:

1. The user funds TradeStation. `check_tradestation_account.py --account-ending ... --capital ...` (live branch) says READY.
2. The stock engine's `--execution-broker` and `tradestation.account_key` change after a close, with nothing open at Alpaca. A live
   TradeStation start without a named account is refused. The first session is checked against the broker's own records.
3. Alpaca then has no engine on it. This strategy still goes through paper first (step e).
4. `accounts.json` gets a section `hgtp_live` (`"live": true`) with the Alpaca live account's number and its **existing** keys. Don't
   make new ones: Alpaca then drops the old pair, which every engine uses for its market data.
5. A live config of its own, outside git: `"account": "hgtp_live"`, `"max_shares": 1`, both `third_trade` additions in `shadow`.
   The start needs `--live` and checks the account number and the buying power.

Sharing one account by tags in `client_order_id` was looked at and isn't needed now. Tags tell orders apart, not shares: Alpaca
nets a ticker's shares. Both engines held the same ticker on 22 of 152 sessions from May 11 to Dec 18, five times on opposite
sides.

**Known gaps, accepted for mock and paper:**

- No order of this engine has ever gone to a real broker; stage 2 is the first test.
- A small split that Alpaca's history doesn't show yet passes the checks (only an open more than 45% away is refused). On such a
  day set the ticker's rules to `off` (guide, "A day").
- The forced close at 12:55 ET on a half-day hasn't yet had an open position to close in the live opening-range engines (on
  2026-12-24 both were flat by then). This strategy doesn't trade on half-days.

**Stages:**

1. **Mock on EC2** for about two weeks: crontab 04:00 ET after the broadcaster restart, from `~/alpha_tech_tracker`, with
   `start --strategy high-growth-ticker-patterns --mock-trade-execution --market-data-source local_ts_broadcast
   --feed iex --no-notify`; the broadcaster's `--tickers` gains the 11 tickers + QQQ. Daily check: engine trades vs the
   nightly recompute.
2. **Alpaca paper** on its own paper account, $30k capital, timed exit, for 4–6 weeks. This tests the plumbing, not the
   edge and not the costs: paper fills are simulated, and December's paper orders took up to 21 seconds to route at the
   open. It passes when every difference from the recompute is explained, engine and broker P&L agree, no position is left
   behind, and shorts, skips, a hand-close, a late fill and a restart during the session have each worked at least once.
3. **New live account, 1 share an order,** about two weeks: the closing-order test (R2) and the first real fills.
4. **Live at $10k capital,** `moc` exits if R2 passed, once R1 has been run (whatever it finds). Then $30k, when the
   measured cost of about 60 trades (roughly seven weeks) is at or under the 15 bps the backtest charges.
   Idle-slot additions run in every stage from the mock on. Additions from backup money run in mock and on paper; on the
   live account they stay in `shadow` until the user turns them on.
5. Options to turn on later, one at a time: backup additions, QQQ overnight, weighted slots, leverage.

## Risks

- **Hindsight:** the book is mostly in-sample (2025–26 make 63% of it). Mitigation: expectations set on 2020–23, the
  pause rules written down before going live, no retuning on recent P&L (12.6 item 7).
- **Regression in the wave engine:** splitting its runner is a big change; a smaller one would leave the next strategy as
  much work as this one. Mitigation: byte-identical harness runs and a deploy window.
- **H0 changes the order code of both live engines.** Mitigation: its own commit and deploy, tests for both brokers.
- **Closing-auction orders not allowed on the live account:** the timed exit becomes the live exit.
- **No separate live account at Alpaca:** the ways around it are under "Accounts"; mock and paper don't depend on it.
- **Feed differences:** live bars come from TradeStation via the broadcaster, the backtest used Alpaca SIP. Mitigation:
  daily recompute, decision log and a logged cause for every difference.
- **Shared buy-the-dip risk** with the wave strategy on QQQ's worst days (section 20.2: both lost).
- **Orders in the wrong account:** named account sections with no fallback, and the account number checked at start-up.
- **A switch of broker** brings untested order code: the 1-share stage is repeated each time.
- **A position left overnight by an unfilled closing order:** the 16:01 check, the extended-hours limit order, an alert,
  and the sale at the next open.
- **No crash protection** if R1 finds nothing: accepted by the user, controlled by the capital.

## Still open (for the user)

1. **Push the branch `hgtp-additions`** and OK the changes on the node (step c): the checkout, the crontab lines proposed in
   `guides/HGTP_ENGINE_GUIDE.md`, the broadcaster's six tickers.
2. **A larger machine** for the node, before or soon after that.
3. **The paper account** (step e).
4. **A question to Alpaca's support,** needed before the live stages, not for mock or paper: are closing-auction orders
   allowed on the live account? (A sub-account isn't needed any more, see "The live account".) If they are, that exit gets built; until then the timed exit starts 5 minutes before the close.
5. **Later, each with its own go-ahead:** the 1-share live test, backup additions on the live account (they double every
   position opened with the third trade, sometimes all three), QQQ overnight, weighted slots, leverage.

## Working rules

Same as `WAVE_STRATEGY_TRADE_ENGINE_PLAN.md` ("Working rules for this repo"): Python 3.8 (no parenthesized `with`), run
from the repo root with `PYTHONPATH` set to it (inside `op_momentum_strategy/`, `selectors.py` hides the standard
library's module), pytest + `mocker`, `autoflake` before committing, the user pushes, never touch the EC2 node without
explicit confirmation, keep the wave monitor's / engine's flags, alerts and state formats unchanged.
