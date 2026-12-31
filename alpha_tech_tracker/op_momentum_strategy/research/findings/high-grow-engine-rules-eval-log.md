# High-growth engine: rules evaluation log

One place to judge the 13 rules of the high-growth engine over time. **The rules have been frozen since 2026-12-28** (first mock session with this book), except BE's, which changed on 2026-12-31 (see the log). They were chosen in late December 2026 with
everything before that in view, so **the baseline flatters them and only the trades from 2026-12-28 on are a test.** Add an entry at the end of every month; don't rewrite old ones.

## How to update

1. `python -W ignore alpha_tech_tracker/op_momentum_strategy/analysis_scripts/ten_ticker_intraday_dec_2026/recent_review.py --md --end <last session>` (a few seconds) prints the "since 2026-12-28"
   table: paste it into a new entry. Needs the `ALPACA_*` keys; run from the repo root with the virtualenv active.
2. The same script with `--start <first day> --end <last day>` gives one stretch in full: quarters, wins and losses, each ticker's daily move, the book by month.
3. `rule_health_book.py --end <last session>` (same folder, seconds): compare its section 6 with the steadiness table below.
4. Add the mock engine's own result, what changed in the engine or the rules, and whether a checkpoint below was reached.

**How to read it.** $ a trade at $10k, after the study's cost (15 bps, DELL 7), every signal counted, exits at 16:00. The mock exits at 15:55, has 3 slots and adds money to some trades, and its own P&L has
no cost, so the two never match exactly. "Earlier runs no better" = the share of the rule's earlier runs of as many trades that did as badly or worse: 50% is normal, under 5% is unusual. With 13 rules,
one of them under 5% is no surprise.

## The rules

| Rule | Entry | What it does | Exit |
| --- | --- | --- | --- |
| BE gap-down buy after a down day (from 12-31) | 09:35 | Closed below its open yesterday, opens more than 0.5 ADR below that close: buy | close |
| BE downtrend short (from 12-31) | 09:45 | Downtrend, closed above its open yesterday, opens below that close: short | close |
| BE gap-down buy (only logged from 12-31) | 09:35 | Opens more than 0.5 ADR below the prior close: buy | close |
| PLTR gap-down buy | 09:35 | The same | close |
| ALAB big-day fade | 09:35 | Yesterday moved more than 0.8 ADR open to close, downtrend: trade against it | close |
| ALAB weak-close buy | 09:35 | Yesterday closed in the bottom 20% of its range, downtrend: buy | close |
| DELL gap + bar up | 09:35 | Gap over 0.25 ADR either way and the first bar is up: buy | 14:00 |
| APP with QQQ | 09:45 | APP and QQQ both up since the open: buy | close |
| DELL strong-close short | 10:00 | Yesterday closed in the top 30% of its range, DELL down since the open: short | close |
| QBTS, RGTI, ASTS gap + trend | 10:00 | Gap over 0.16 ADR, still going its way, prior close on the same side of the 20-day average: follow it | 0.3 ADR stop or close |
| SNDK, CRWV gap follow | 10:00 | Gap over 0.16 ADR, still going its way: follow it | 0.3 ADR stop or close |
| MRNA QQQ catch-up | 10:30 | QQQ up and MRNA down since the open, uptrend: buy | close |

ADR = average daily range of the 20 sessions before. A ticker that closed under $10 is not traded the next day. Up / downtrend = close and MA20 above / below MA50, MA50 rising / falling.

## Baseline, to 2026-12-24

$ a trade (trades):

| Rule | 2020–24 | 2025 | Q1 2026 | Q2 2026 | Q3 2026 | Q4 2026 |
| --- | --- | --- | --- | --- | --- | --- |
| MRNA QQQ catch-up | +$74 (126) | −$65 (10) | +$155 (14) | −$111 (5) | −$35 (13) | +$177 (14) |
| DELL gap + bar up | +$3 (297) | +$8 (75) | +$92 (14) | +$277 (15) | +$15 (17) | +$126 (24) |
| DELL strong-close short | +$10 (193) | +$46 (39) | +$50 (9) | +$22 (11) | +$211 (8) | +$87 (7) |
| BE gap-down buy | +$130 (69) | +$288 (21) | +$227 (3) | −$44 (4) | +$18 (4) | +$61 (15) |
| PLTR gap-down buy | +$87 (49) | +$158 (22) | −$56 (1) | −$97 (4) | +$286 (4) | +$161 (5) |
| ASTS gap + trend | +$6 (31) | +$52 (35) | +$104 (9) | +$43 (6) | +$59 (8) | +$10 (8) |
| APP with QQQ | +$32 (301) | +$59 (81) | +$64 (16) | +$2 (15) | −$60 (22) | +$160 (16) |
| ALAB big-day fade | +$105 (14) | +$490 (14) | +$335 (4) | +$214 (2) | −$73 (5) | +$222 (5) |
| ALAB weak-close buy | +$30 (15) | +$191 (20) | +$263 (6) | +$1,255 (1) | +$10 (5) | +$187 (11) |
| RGTI gap + trend | −$453 (2) | +$335 (15) | +$59 (9) | +$75 (7) | +$191 (12) | +$35 (13) |
| SNDK gap follow | – | +$21 (53) | +$129 (24) | +$121 (24) | +$119 (22) | +$134 (21) |
| CRWV gap follow | – | +$30 (53) | −$9 (23) | +$16 (20) | −$20 (23) | +$144 (18) |
| QBTS gap + trend | – | +$187 (23) | +$119 (15) | +$33 (9) | +$35 (12) | +$152 (8) |
| All | +$33 (1097) | +$88 (461) | +$99 (147) | +$75 (123) | +$41 (155) | +$125 (165) |

January 2025 to 2026-12-24, the baseline each new entry is compared with:

| Rule | Trades | A trade | Error | Days right | Average win | Average loss |
| --- | --- | --- | --- | --- | --- | --- |
| MRNA QQQ catch-up | 56 | +$53 | ±$37 | 57% | +$231 | −$184 |
| DELL gap + bar up | 145 | +$64 | ±$23 | 59% | +$233 | −$181 |
| DELL strong-close short | 74 | +$65 | ±$25 | 59% | +$198 | −$131 |
| BE gap-down buy | 47 | +$160 | ±$72 | 60% | +$470 | −$296 |
| PLTR gap-down buy | 36 | +$139 | ±$65 | 64% | +$351 | −$237 |
| ASTS gap + trend | 66 | +$54 | ±$42 | 48% | +$354 | −$229 |
| APP with QQQ | 150 | +$47 | ±$25 | 59% | +$231 | −$214 |
| ALAB big-day fade | 30 | +$312 | ±$107 | 73% | +$529 | −$283 |
| ALAB weak-close buy | 43 | +$204 | ±$76 | 70% | +$427 | −$312 |
| RGTI gap + trend | 56 | +$158 | ±$57 | 61% | +$421 | −$249 |
| SNDK gap follow | 144 | +$87 | ±$30 | 49% | +$382 | −$200 |
| CRWV gap follow | 137 | +$28 | ±$31 | 44% | +$363 | −$233 |
| QBTS gap + trend | 67 | +$120 | ±$49 | 52% | +$436 | −$226 |
| All | 1051 | +$87 | ±$11 | 56% | +$328 | −$215 |

SNDK, CRWV and QBTS start in 2025, RGTI in late 2024 (listing dates or the $10 floor); ASTS and ALAB have gaps before 2025.

**The book as traded in the backtest** (3 slots):

| Quarter | Flat $10k | With the mock's added money | Trades |
| --- | --- | --- | --- |
| Q1 2026 | +$11,472 | +$13,522 | 127 |
| Q2 2026 | +$9,734 | +$14,870 | 107 |
| Q3 2026 | +$5,116 | +$10,293 | 121 |
| Q4 2026, to Dec 30 | +$14,353 | +$24,989 | 130 |

### What the baseline shows

- **No steady decline in 2026:** +$99, +$75, +$41, +$125 a trade. Q3 looked like decay at the time (range +4 to +79; about 1 in 5 earlier stretches since 2025 were as weak), then Q4 was the best quarter.
  Expect another quarter like Q3; on its own it is no reason to drop a rule.
- **Q3 was narrow:** SNDK, RGTI and DELL's short made $6,600 of its $6,427. APP, CRWV, MRNA and ALAB's fade lost, and all four made money in Q4. RGTI went the other way.
- **All 13 rules were up in Q4,** which is partly our own selection.
- **SNDK is the steadiest:** +$119 to +$134 a trade in every quarter of 2026.

## Watch list (opened 2026-12-30)

| Rule | Why |
| --- | --- |
| BE gap-down buy | +$288 a trade in 2025, about +$57 in 2026 (26 trades), below its 2025 average in every quarter; 40% of days right in Q4 |
| RGTI gap + trend | +$335 in 2025 (15 trades), about +$93 in 2026; +$35 in Q4 |
| CRWV gap follow | +$28 a trade, about one error from zero; 35 of its 38 points come from three days |
| MRNA QQQ catch-up | Its 2026 gain is Q1 and Q4; lost in Q2 and Q3 |
| ASTS gap + trend | +$54 ±42; negative without its best three days; failed the half-the-days check |

## Steadiness check (added 2026-12-30)

**Does a rule still make money without its best tenth of trades?** Of nine signs tested, this one told best which slumped rules came back ([rule_selection_hindsight_dec_2026.md](rule_selection_hindsight_dec_2026.md), section 20).
At each monthly update run `rule_health_book.py --end <last session>`, compare its section 6 with this table and note big changes.

| Rule, to 2026-12-30 | Trades | $ a trade | Without the best tenth | The same since 2025 | Half-years in profit |
| --- | --- | --- | --- | --- | --- |
| BE gap-down after down day | 64 | +$232 | +$130 | +$242 | 9 of 11 |
| ALAB big-day fade | 44 | +$246 | +$109 | +$161 | 5 of 5 |
| ALAB weak-close buy | 58 | +$159 | +$64 | +$93 | 6 of 6 |
| BE downtrend short | 89 | +$118 | +$64 | +$152 | 8 of 9 |
| RGTI gap + trend | 58 | +$137 | +$51 | +$70 | 3 of 4 |
| QBTS gap + trend | 67 | +$120 | +$42 | +$42 | 3 of 4 |
| PLTR gap-down buy | 85 | +$109 | +$19 | +$71 | 7 of 11 |
| MRNA QQQ catch-up | 183 | +$68 | +$7 | −$7 | 8 of 10 |
| SNDK gap follow | 145 | +$85 | +$2 | +$2 | 3 of 4 |
| DELL strong-close short | 268 | +$26 | −$10 | +$23 | 10 of 14 |
| DELL gap + bar up | 442 | +$23 | −$23 | +$6 | 8 of 14 |
| APP with QQQ | 452 | +$36 | −$28 | −$16 | 10 of 12 |
| CRWV gap follow | 138 | +$26 | −$59 | −$59 | 3 of 4 |
| ASTS gap + trend | 97 | +$39 | −$74 | −$14 | 4 of 8 |

- **Seven rules pass:** both BE rules, both ALAB rules, RGTI, QBTS and, narrowly, PLTR (+$71 since 2025). MRNA and SNDK are near zero. DELL's two rules, APP, CRWV and ASTS need their big days.
- **It is a warning light, not a switch.** The sign was worth about $13 a trade between the best and worst fifth of a large rule pool (range +4 to +22). Pausing one of our rules after a weak stretch cost money (section 19).
- **A fail is not proof against a rule.** SNDK, CRWV, QBTS, RGTI and ASTS cut losses at 0.3 ADR and let gains run, so they lean on few big days by design.
- **The numbers flatter:** the rules were chosen on these same trades, and the ALAB, BE short, RGTI, QBTS, SNDK and CRWV rows have few trades or few years.
- **Decided 2026-12-30, new rules:** a new rule must make money without its best tenth of trades and be in profit in most half-years before it joins the book.
- **Decided 2026-12-30, current rules:** all of them keep trading for at least a few weeks, whatever this check says. Starting live with only the seven that pass was turned down for now; look again with the new trades.

## Checkpoints

| Checkpoint | Status |
| --- | --- |
| CRWV: after about 30 more trades with a gap of 0.16–0.5 ADR, move the cutoff to 0.5 if they still lose (agreed 12-27) | 1 trade, −2.3% |
| BE's downtrend short (in the mock from 12-31): review after 15 new trades, about a year (**proposed**); expect about +$79 a trade | 0 trades since 12-28 |
| PLTR's gap-down buy (BE's has the condition since 12-31): add "only after a down day" if BE's and PLTR's up-day trades are still behind after about 15 new trades of the two together (**proposed**, about 5 months) | 0 trades since 12-28 |
| Midday dip buy (paper only, last in the fourth slot, not in the engine): review after 30 trades; expect about +$20 a trade | not started |
| Whole book: a clear profit after costs over about 300 new trades (**proposed**, about 7 to 8 months) | 5 trades |
| Any rule under 5% on "earlier runs no better" with 15+ new trades: look at it closely (**proposed**) | none has 15 |

### BE's downtrend short (added 2026-12-30, in the mock from 12-31)

BE's prior close and MA20 are below MA50 and MA50 is falling; BE closed above its open yesterday and opens below that close today. **Short at 09:45, cover at the close.** 89 trades since 2021, +$118 a
trade; +$79 before the stretch it was found on. Details and doubts: [rule_selection_hindsight_dec_2026.md](rule_selection_hindsight_dec_2026.md), section 17.

**The mock trades it from 2026-12-31.** At each monthly update run `steady_rule.py BE 2026-04-26 2026-10-31 <last session>` and read its last trades. Borrow fees are not in its numbers: note the fee when it trades.

### Refined rule: gap-down buy only after a down day (added 2026-12-30)

BE closed below its open yesterday and opens more than 0.5 ADR below that close today. **Buy at 09:35, sell at the close.** The book's rule plus one condition, so the mock's trades of the old rule include it; from 2026-12-31 the mock trades only this one, for BE. Tag each
gap-down buy by the day before. Details: [rule_selection_hindsight_dec_2026.md](rule_selection_hindsight_dec_2026.md), section 18.

| $ a trade, 2020 to 2026-12-30 | After a down day | After an up day |
| --- | --- | --- |
| BE | +$232 (64) | +$32 (52) |
| PLTR | +$176 (41) | +$47 (44) |
| The 11 tickers without BE | +$78 (427) | −$20 (391) |

At each monthly update run `gap_down_prior_day.py <last session>`: it lists the last BE and PLTR trades with their tag.

### Midday dip buy (added 2026-12-31, paper only)

ALAB, APP or BE (the first in that order) is in an uptrend and more than 0.3 ADR below the day's VWAP at 12:30 ET, and the shared fourth slot is free. **Buy at 12:30, sell at the close.** 89 trades since 2020,
+$66 a trade, +$14 without the best tenth, 10 of 12 half-years in profit. The tickers were picked on the same trades and the profit is mostly from 2025–26. Details:
[intra_day_stock_pattern_discovery_dec_2026.md](intra_day_stock_pattern_discovery_dec_2026.md), section 27. The paper log's `report` counts it apart from the slot's other four rules.

## Log

### 2026-12-30: first three sessions (12-28 to 12-30)

| Rule | Trades | Total | A trade | Baseline | Earlier runs no better |
| --- | --- | --- | --- | --- | --- |
| MRNA QQQ catch-up | 1 | +$48 | +$48 | +$53 | 46% |
| DELL gap + bar up | 0 | – | – | +$64 | – |
| DELL strong-close short | 1 | +$13 | +$13 | +$65 | 48% |
| BE gap-down buy | 0 | – | – | +$160 | – |
| PLTR gap-down buy | 0 | – | – | +$139 | – |
| ASTS gap + trend | 0 | – | – | +$54 | – |
| APP with QQQ | 1 | −$184 | −$184 | +$47 | 20% |
| ALAB big-day fade | 0 | – | – | +$312 | – |
| ALAB weak-close buy | 0 | – | – | +$204 | – |
| RGTI gap + trend | 0 | – | – | +$158 | – |
| SNDK gap follow | 1 | −$240 | −$240 | +$87 | 19% |
| CRWV gap follow | 1 | −$233 | −$233 | +$28 | 31% |
| QBTS gap + trend | 0 | – | – | +$120 | – |
| All | 5 | −$596 | −$119 | +$87 | 10% |

- **Mock engine:** −$443 in 5 trades without costs (DELL +$119, MRNA +$185, CRWV −$223, SNDK −$225, APP −$299, the last with the idle slot's money in it); about −$545 at 15 bps.
- **Engine check:** it took the same five trades as the rules on Alpaca's bars, none missed or extra, 78 bars a day on all 12 feeds, no errors.
- **15:55 against 16:00:** on 12-28 DELL and MRNA gave back about $194 in the last five minutes, so the mock did better than the table that day.
- **Engine change:** exits now wait for the 15:55 bar (`793ebe9`, from 12-29). QBTS closed under $10 and was not traded.
- **Verdict:** far too few trades to say anything. No rule changed.

### 2026-12-31: BE's rules changed (decided 2026-12-30)

- **From the session of 12-31 the mock trades two new BE rules:** the gap-down buy only after a down day, and the downtrend short. The old buy after any day is a shadow rule: logged, not traded.
- **BE's test starts again on 12-31.** Nothing is lost: the old rule had no trade from 12-28 to 12-30. The other 12 rules are unchanged.
- **Why both:** in the whole book (3 slots, $10k a trade, after costs, 2020 to 12-30) the refined buy alone makes less than the old one, the short makes the gain:

| BE's rules | Book total | Against the old rule |
| --- | --- | --- |
| Old buy | +$100,354 | – |
| Refined buy only | +$98,198 | −$2,156 |
| Old buy + short | +$109,305 | +$8,951 |
| **Refined buy + short (chosen)** | **+$109,251** | **+$8,897** |

- **Doubts stay:** 2021 and 2026 make 84% of the short's profit, part of 2026 is the stretch it was found on, and borrow fees are not in the numbers. Expect about +$79 a trade, not +$118.
- **For the next update:** `recent_review.py` still knows only BE's old buy. Take the new rules from the mock's daily report, `gap_down_prior_day.py` and `steady_rule.py`.
- Engine: `e6317f7` on `hgtp-additions`, config `monitor_configs/2026-12-31_hgtp.json`.

### 2026-12-30: can a rule's decay or cycle be seen in time? (study, no rule changed)

- **No usable cycle or health metric:** for the 14 rules the next three months were about the same after good and bad stretches (+$45 healthy, +$48 fading, +$53 unproven and losing). Pausing a rule on any of six signals cost money.
- **A dead rule takes long to notice:** 20, 37 or 57 trades for an edge of $114, $60 or $30 a trade.
- **What changed here:** the steadiness check above, run at each monthly update. All 14 rules stay in the mock.
- Details: [rule_selection_hindsight_dec_2026.md](rule_selection_hindsight_dec_2026.md), sections 19 and 20.
