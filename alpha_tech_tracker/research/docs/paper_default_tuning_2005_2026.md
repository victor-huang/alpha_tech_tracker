# Paper default: 2026 result, six tuning tests and four leverage tests (2005–2026)

**Question:** the paper default is the Large top-15 book, the doubler switch and the market cash rule. How did it do in 2026, and can it make more by changing the book's rules? Tested December 2026:

1. Drop the breakout slots.
2. Hold fewer or more names.
3. Change the exit (trailing-stop width, or a moving-average exit).
4. Size by volatility.
5. Use a stopped-out name's money (cash, T-bills, QQQ or the best 3 held names).

Then two ways to add leverage on the `large_top3` list (top 3 Large names by the 180-day score alone, 25% trailing stop):

6. Hold it intraday only, on day-trading margin (no interest).
7. Hold 10% in-the-money calls on it as 10–20% of the account, modeled for 2017–2026 and checked against real option prints for 2024–2026.

And two ways to lever the whole paper default:

8. Hold every position as deep in-the-money calls on the nearest monthly expiry, sized to 2× or 3× the stock exposure (2024–2026, real option prints).
9. Lever it to 2× or 3× from the open to the close on day-trading margin, held at 1× overnight (2017–2026).

And one more book change:

10. Give the top 3 names (by 180-day score) 30–60% of the book instead of equal weights, at 15 and 10 names (2005–2026).

**Answer:** no change to the book adds meaningful return, and none of the four leverage tests is worth adding: the book earns most of its return overnight, and option spreads or daily round trips eat the rest.

| Change | Return effect | Verdict |
|---|---|---|
| Breakout slots | Removing them loses 4 points a year at 15 names | Keep |
| Book size | 10–12 names ≈ +1 point a year over 15 | Marginal, not changed |
| Trailing stop | 25%, wider or none: identical | Keep 25% |
| Moving-average exits | Cost 1–9 points a year | Skip |
| Volatility sizing | 0.2–0.7 points a year lost, worst drop 2–4 points smaller | Drawdown tool only |
| Stopped-name money | T-bills ≈ cash; QQQ and top 3 lose | Hold T-bills |
| Top 3 intraday on day margin | The top 3's edge is overnight; intraday −3% a year gross, −14% at 5 bps | Reject |
| Top-3 call sleeve (10%) | ≈ +4–8 points a year, worst drop −23% → −38%, better in half the years | Reject |
| Whole book as monthly deep ITM calls (3×) | 122%/yr at zero cost, 75% at 0.5% half-spread, 37% at 1%, loses at 2%; ~800 option trades a year | Reject at real spreads |
| Top 3 names at 30–60% of the book | 2017–26: +3 to +11 points a year, worst drop −23% → −34%; 2005–16: +0.2 to +0.7 points, drop −23% → −28% | Keep equal weights |
| Whole book at 3× open → close, 1× overnight | 38.4%/yr at zero cost but worst drop −23% → −62%; 16.6% at 2 bps a side, loses at 5 bps | Reject |

The book's own rules look close to their best. More return is more likely to come from data cleanup (the bad market caps that set the size tiers) or from strategies run beside it.

Scripts and outputs: `research/top_performers_output/uptrend_formation/paper_default_tuning/` (`scripts/`, `*_yearly.csv`, `*_summary.csv`, `voltarget_*.csv`, `top3_intraday_*.csv`, `top3_calls_*.csv`, `default_calls*.csv`, `default_intraday.csv`, `top3_weight.csv`).

## Setup

- **Paper default**, as tracked by `paper_lists` / `exit_watch` (see [top_n_by_year_2017_2026.md](top_n_by_year_2017_2026.md) and `qqq_gap_before_2018.md` on the historical branch):
  - **Book:** the recommended Large rule (`recommended_rules.RECOMMENDED["Large"]`). Names are ranked by 180-day return / vol^0.5, with 3 gap-up and 2 new-high breakout slots in the first 5 places. The book holds the top 15 at equal weight, rebalances at every checkpoint (every 10 trading days), and sells a name on a close 25% below its peak since entry. A stopped name's money waits for the next checkpoint.
  - **Doubler switch:** at each checkpoint, the share of the Large tier up 100%+ over 250 days is measured. At 1.5% or more the account holds the book; otherwise it holds that year's top 7 NASDAQ companies at equal weight. The book keeps running in the background.
  - **Market cash rule** (`research/cash_rule.py`): the whole account moves to 13-week T-bills on its exit signal.
- **Timing and costs:**
  - The switch and cash-rule signals are taken at the close and acted on the next session.
  - Trades cost 10 bps per unit traded, at checkpoints and on stop sales.
  - Each switch costs 0.1%.
  - Cash earns the 13-week T-bill rate (`^IRX`).
- **Data:**
  - **Main data:** Alpaca bars and panels from the main repo, 2017 to 2026-12-04, run as one continuous book.
  - **Historical data:** 2005 to 2020-06 on the free historical data (branch `historical-data-2005-2019`, run through `research/historical/run_top_n.py`).
  - **Overlap:** 2017–2019 is in both and serves as a cross-check.
  - **2005–2016** is the part never used to tune the book's rules (the switch and cash rule were tuned on 2005–2026).
  - The top-7 lists are point-in-time NASDAQ caps (`qqq_gap/topn_caps_members.csv`), with FB mapped to META.
- **Tests:** each test runs the whole paper default with one rule changed, at 15 names (the paper list) and usually at 12 as well.
- **Parallel runs:** tests ran as one process per variant (`exits_job.sh`, `stopcash_job.sh`; about 3.6 GB each, 12 at a time on 16 cores).

## 2026 result (paper default, Jan 2 – Dec 4)

The account starts in cash on Jan 2 with $80,000 (`scripts/paper_default_2026.py`):

| | Return | Worst drop |
|---|---|---|
| **Paper default** | **+$26,543 (+33.2%)** | −21.2% |
| Large book alone (no switch, no cash rule) | +$33,669 (+42.1%) | −26.1% |
| QQQ held | +7.1% | −19.9% |
| Top 7 held | +1.9% | −18.8% |

| Month | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec 1–4 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Default | +5.5% | +2.1% | −2.8% | +15.4% | +21.9% | +6.3% | −15.9% | +10.0% | +7.0% | −10.0% | −4.6% | +0.1% |
| Book alone | +5.5% | +2.1% | −4.3% | +27.8% | +21.9% | +6.3% | −15.9% | +10.0% | +7.0% | −10.0% | −8.1% | +1.6% |
| QQQ | +1.4% | −2.3% | −4.8% | +15.7% | +10.6% | −0.1% | −6.6% | +4.2% | +3.3% | −6.7% | −4.7% | −0.6% |

- **Doubler switch:** the share stayed at 1.5% or above at every checkpoint, so the account held the book all year. The share fell from 12.9% (April) to 2.4% (Nov 3) and 1.71% (Nov 17).
- **Cash rule:** it went to cash on Mar 20, came back Apr 8, and went to cash again on Nov 5. It was still in cash on Dec 4.
  - It missed most of April's rebound.
  - It sat out the Nov 16 week, when the book fell −9.3%.
  - Net for 2026: about −9 points against the book alone, for a worst drop about 5 points smaller.
- **Peak:** the account peaked at $127,271 in mid-June. All of the year's gain came by June.
- **Win-rate open-momentum engine, same year, for reference:** +$31,053 on a fixed $80k. Its settings were chosen on Jan–Jun 2026 data: $193 a day in those months, $84 a day after.

The tests below carry the book over from 2025, so their 2026 figures differ from this table (37.6% with January at +8.9%).

## 1. Breakout slots

The no-slots version ranks on the 180-day score alone (`walk_forward_tuning.Setting(slots=False)`). That also drops the names that are only eligible through a breakout.

| Book size | Slots | 2017–26 | Worst drop | 2017–19 | 2020–26 |
|---|---|---|---|---|---|
| 15 | **yes (current)** | **33.6%** | **−23%** | 17.2% | 41.4% |
| 15 | no | 29.6% | −34% | 17.9% | 35.0% |
| 10 | yes | 36.1% | −24% | 17.0% | 45.3% |
| 10 | no | 38.2% | −29% | 18.2% | 47.9% |

- **At 15 names:** removing the slots was worse in 7 of 10 years, worst in 2020, 2021 and 2026 (2026: 22.3% vs 37.6%).
- **At 10 names:** no slots is ahead by 2 points, almost all from 2025 (+55% vs +37%), and it wins only 5 of 10 years.
- **2017–2019:** no slots is 0.6–1.2 points ahead in every version. This matches the earlier pre-2018 finding (`variants_all.csv`, top-10 book alone, 2005–2016: no slots ahead in 8 of 12 years). But the gain is small next to what the slots add from 2020 on.
- **Keep the slots.**

## 2. Book size

All runs use the slots. The table shows compound annual return (worst drop).

| Names | 2005–2016 (historical) | 2017–2026 (main) | 2005–2026 chained | Years ahead of 15 (main) |
|---|---|---|---|---|
| 8 | 14.8% (−25%) | 38.3% (−27%) | 24.7% | 5 of 10 |
| 10 | 16.1% (−23%) | 36.1% (−24%) | 24.6% | 4 of 10 |
| 12 | **16.7%** (−24%) | 35.0% (−25%) | 24.5% | **7 of 10** |
| **15 (current)** | 16.2% (**−23%**) | 33.6% (**−23%**) | 23.7% | — |
| 20 | 15.7% (−22%) | 28.4% (−27%) | ~22% | 1 of 10 |

- **Smaller books lead in 2017–2026,** mostly from 2020 (8 names +128% vs +86% at 15), 2024 and 2026. That is the period the rules were tuned on.
- **In 2005–2016, sizes 10–15 all land at 16.1–16.7%.** The switch held the book only about 35% of the time then, against about 60% since 2017.
- **12 is the most consistent:** best in 2005–2016, ahead of 15 in 7 of 10 recent years. But it lost 2026 (28.1% vs 37.6%), and its worst drop is about 2 points deeper.
- **8 is too concentrated:** deepest drop, and worst in 2017–2019.
- **20 is clearly worse.**
- **Not changed:** the paper list stays at 15. 12 is the candidate to reconsider before rules are frozen for 2027.

## 3. Exits

`exits_*.py`. "Trail X%" sells on a close X% below the peak since entry. "Below N-day average" sells on a close below the N-day moving average. Every exit waits for the next checkpoint to re-enter.

**15 names**

| Exit | Exits / year (2017–26) | 2017–26 | Worst drop | 2005–16 | Worst drop |
|---|---|---|---|---|---|
| No stop | 0 | 33.6% | −22.2% | 16.5% | −22.2% |
| Trail 15% | 37 | 30.8% | −22.8% | 15.8% | −21.7% |
| Trail 20% | 18 | 32.2% | −22.8% | 15.9% | −22.6% |
| **Trail 25% (current)** | 8 | **33.6%** | −22.7% | 16.2% | −22.8% |
| Trail 30% | 4 | 33.4% | −23.0% | 16.5% | −22.2% |
| Trail 35% | 2 | 33.5% | −22.0% | 16.5% | −22.2% |
| Below 10-day average | 310 | 24.6% | −18.8% | 12.9% | −20.4% |
| Below 20-day average | 208 | 28.2% | −20.6% | 15.0% | −18.6% |
| Below 50-day average | 92 | 32.7% | −22.1% | 15.5% | −22.0% |

**12 names:** the same pattern. Trail 25% scores 35.0% / 16.7%. The 50-day exit roughly ties on 2017–26 (34.8%) but with a −29% worst drop.

- **Trail 25% and wider are identical to no stop.** The stop fires about 8 times a year. It is protection against one name collapsing, not a source of return.
- **Tighter trails sell leaders on normal pullbacks.** Trail 15% cost 2020 (68% vs 86%) and 2026 (23% vs 38%), with no smaller worst drop.
- **Moving-average exits trade return for a smaller drop, at a steep price.**
  - **10-day:** −9 points a year since 2017 and −3.6 before, for a drop about 4 points smaller. It costs most in strong years (2020: +28% vs +86%).
  - **20-day:** −5 / −1.5 points for a drop 2–4 points smaller.
  - **Real costs would be higher:** both trade 200–300 times a year, and real fills would cost more than the 10 bps assumed.
- **Why the exits barely move the worst drop:** the cash rule already takes the whole account out in broad declines. Even without the switch and cash rule, the book's worst drop is −34.8% with no stop vs −34.1% with the 25% trail.
- **History of the 25% stop:** it came from the 2020–2026 exit studies, where it was the only exit that cost no return:
  - [ranking_exits_2020_2026.md](ranking_exits_2020_2026.md) compared no exit, 15%, 25%, the 50-day average and down-jump exits.
  - [recommended_rules_2020_2026.md](recommended_rules_2020_2026.md) reran those on the 180-day rule: no exit 30.6% / −28%; 25% trail 30.6% / −27%; 15% trail 25.8%; 50-day exit 26.9%.

## 4. Volatility sizing

`scripts/voltarget.py`. This post-processes the trail-25% series from test 3.

- **Exposure:** target vol ÷ realized vol, with realized vol taken from daily returns through the day before.
- **Cap:** 100%, no margin. The rest of the money sits in T-bills.
- **Rebalancing:** exposure changes only when the target moves more than 10 points, at 10 bps per unit traded.
- **Variants:** targets of 15–35%, look-backs of 20 and 60 days, applied to the book side only or to the whole account.
- **Baseline:** a fixed exposure at the same average level, for a fair comparison.

**15 names**

| Version | Average exposure | 2017–26 | Worst drop | 2005–16 | Worst drop |
|---|---|---|---|---|---|
| **Current** | 100% | **33.6%** | −22.7% | **16.2%** | −22.8% |
| Whole account, 25% target, 20-day | 91% | 32.9% | −20.5% | 16.0% | −18.9% |
| Whole account, 20% target, 20-day | 84% | 29.6% | −18.3% | 15.8% | −16.0% |
| Whole account, 15% target, 20-day | 72% | 24.3% | −15.1% | 14.4% | −13.0% |
| Fixed 91% | 91% | 30.8% | −20.9% | 14.9% | −20.8% |
| Fixed 84% | 84% | 28.6% | −19.4% | 13.9% | −19.2% |
| Book side only, 30% target, 20-day | 93% | 33.0% | −22.7% | 16.0% | −21.2% |

- **No version earns more than the current setup.** It works as a drawdown tool: at the same average exposure it beats a fixed exposure by 1–2 points a year.
  - **Best balance:** whole account, 25% target, 20-day look-back. It gives up 0.2–0.7 points a year for a worst drop 2–4 points smaller.
- **Weaker variants:** scaling only the book side is inconsistent across the two periods, and the 60-day look-back reacts too late.
- **2026:** it halved July (−7.7% vs −15.9%) because June's volatility had already cut exposure to about 50%. It missed October entirely (vol was low going in, exposure 100%), and cost part of May (+16.6% vs +21.9%).
- **2020:** +65% vs +86%. Exposure stayed near 80% into the rebound.
- **Not adopted.**

## 5. Where a stopped name's money goes

`stopcash_*.py`, 25% trail. The money stays in one place until the next checkpoint:
- **Cash (current):** earns nothing.
- **T-bills:** earns the T-bill rate.
- **QQQ:** 10 bps to buy and to sell.
- **Top 3:** split equally across the 3 held names with the best return since entry (fewer if fewer remain), 10 bps.

| Money goes to | 2017–26 (15) | Worst drop | 2005–16 (15) | 2017–26 (12) | Worst drop (12) | 2005–16 (12) |
|---|---|---|---|---|---|---|
| Cash | 33.6% | −22.7% | 16.2% | 35.0% | −24.9% | 16.7% |
| **T-bills** | **33.6%** | −22.7% | 16.2% | **35.0%** | −24.8% | 16.7% |
| QQQ | 33.1% | −23.2% | 16.3% | 34.4% | −25.5% | 16.7% |
| Top 3 | 33.0% | −26.3% | 16.4% | 34.4% | −25.2% | 16.9% |

- **T-bills are a free gain of up to 0.1 point.** Most brokers' cash sweep already pays this.
- **QQQ loses since 2017.** Stops cluster in market sell-offs, so the money buys QQQ as it falls (2025: 36.9% vs 41.1%).
- **The top 3 concentrate the book.** That helps in strong trends (2020, 2024, 2026) and hurts in sell-offs (2025: 31.2% vs 41.1%, worst drop −26% vs −23%).
- **Hold T-bills.**

## 6. `large_top3` intraday only, on day-trading margin

**Idea:** buy the `large_top3` holdings at the open and sell before the close every day, with intraday margin that carries no interest, as an extra 1× layer on top of the paper default.

**Method** (`scripts/top3_intraday.py`, `scripts/top3_intraday_report.py`, 2017–2026):
- The `large_top3` book is rebuilt day by day.
- Each day's return is split into overnight (prior close → open) and intraday (open → close), using Alpaca's adjusted daily opens and closes for the names held at the prior close. The two parts multiply back to the book's daily return (correlation 0.999).
- The official open and close stand in for a 09:35 entry and a 15:50 exit.
- The historical data has no opens, so this test is 2017–2026 only.

| | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Per year | Worst drop |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Held normally | −12% | −6% | +10% | +200% | +49% | −1% | −10% | +134% | +106% | +44% | 38.4% | −51% |
| Overnight only | +32% | +28% | +19% | +169% | +57% | +8% | +5% | +99% | +27% | +80% | 46.4% | −29% |
| Intraday only | −32% | −24% | −5% | +14% | −2% | −7% | −12% | +21% | +65% | −19% | −3.1% | −66% |
| Intraday, 5 bps a round trip | −40% | −33% | −16% | +1% | −13% | −18% | −22% | +7% | +46% | −27% | −14.4% | −87% |

- **The edge is overnight:** +16.5 bps a day close → open against +1.3 bps open → close. The intraday side rises on 52% of days and is positive in 3 of 10 years.
  - **By market trend:** +0.5 bps a day with QQQ above its 200-day average, +5.4 bps below it (425 days). Neither covers costs.
  - **Literature:** this matches the finding that momentum returns accrue overnight and partly reverse intraday (Lou, Polk & Skouras, "A Tug of War", 2019).
- **As a 1× day-margin overlay on the paper default** (33.6% a year, −22.7% worst drop):
  - **Every day:** 8.9% a year at 5 bps, worst drop −64%.
  - **Only on days the default holds the book:** 23.5%, −61%.
  - **Only with QQQ above its 200-day average:** 9.9%, −63%.
  - **Even at zero cost:** 23.3%, −62%.
- **The reverse, overnight only** (buy at the close, sell at the open): 36% / 29% / 14% a year at 3 / 5 / 10 bps a round trip, with worst drops of −29% / −30% / −46%. It doesn't beat holding normally unless auction fills cost under about 3 bps.
- **Margin interest:** brokers charge it on the debit left at the end of each day, at about rate ÷ 360 per calendar day, so a Friday-to-Monday hold costs 3 days. An overnight-only hold therefore pays full interest every day, the same as holding normally. Only borrowing repaid before the close is free, and that is the part of the day with no edge.
- **Rejected.**

## 7. 10% in-the-money calls on `large_top3` beside the paper default

**Idea:** hold 10% in-the-money calls on the top 3 as 10–20% of the account. The rest stays in the paper default.

**How the option behaves:**
- **Equivalence:** a deep in-the-money call is the stock, financed at about the T-bill rate, plus a put at the strike.
- **Leverage:** about 4.6× for a $100 stock with a $90 strike, 2 months out and 60% implied volatility.
- **Cost:** the built-in put costs about 29% a year of the exposure at that volatility.
- **Downside:** the loss is capped at the premium, with no margin calls.

**Sleeve rules** (both versions):
- Each held name gets a call about 2 months out, struck 10% below the price.
- A call is rolled when 21 days remain or the name leaves the list, and sold the day the name hits its stop.
- The sleeve is reset to its target share of the account at each 10-day checkpoint, so losses are refilled from the main book.
- Spreads are charged as a round-trip percentage of the premium.

### 7a. Modeled, 2017–2026 (`scripts/top3_calls.py`, `top3_calls_model.csv`)

The calls are priced with Black-Scholes, using implied volatility = 60-day realized volatility × a markup of 1.0, 1.15 or 1.3, with no skew, no dividends and fractional contracts.

| Setup | Per year | Worst drop |
|---|---|---|
| Paper default only | 33.6% | −22.7% |
| + 20% top 3 in plain stock (no leverage) | 35.7% | −26.5% |
| + 10% calls, 2% spread, markup 1.15 | 41.9% | −38.1% |
| + 10% calls, 2% spread, markup 1.3 | 37.1% | −37.6% |
| + 10% calls, 4% spread, markup 1.3 | 32.9% | −38.5% |
| + 15% calls, 2% spread, markup 1.15 | 44.6% | −46.0% |
| + 20% calls, 2% spread, markup 1.15 | 46.3% | −53.1% |

- **When it helps:** the gain comes from 2020, 2021, 2024 and 2025. With 10% calls at 2% spread and markup 1.15, it is ahead in 5 of 10 years and behind in 2017, 2018, 2019, 2023 and 2026 (28% vs 38%).
- **The calls alone go to −99.9%:** they lose 77–91% in five of the years (2017, 2018, 2022, 2023, 2026). The account gains only because each checkpoint refills the sleeve.
- **Sizing:** each extra 5% of sleeve adds about 3–5 points a year and 7–8 points of worst drop.
- **Cash-rule gate:** turning the sleeve off while the cash rule is out changes little.

### 7b. Real option prints, 2024-03 to 2026-12 (`scripts/top3_calls_real.py`, `top3_calls_real*.csv`)

**Method:**
- **Contracts:** each purchase takes the listed standard call with expiry nearest 60 days (40–85) and strike nearest 0.9 × the raw close.
- **Positions:** 105 in all, 114 contracts.
- **Splits:** a position is closed the day before a split.
- **Pricing:** Alpaca keeps no historical quotes, and our exact contract traded on only about 22% of days. So each day's implied volatility comes from the prints of all same-expiry calls within ±20% of our strike, weighted by volume and closeness. That covers 63% of days, 81 of 105 sales and 33 of 105 purchases.
  - That volatility prices our contract with Black-Scholes at the raw close.
  - On days without prints, the last value carries forward; before the first print, realized × 1.15.
- **Comparison:** the same positions are also priced with the model at each markup.

**Calibration:**
- **Implied ÷ 60-day realized volatility:** median 1.07 (quartiles 0.91–1.29), 1.12 on purchase days. By year: 1.04 in 2024, 1.09 in 2025, 1.08 in 2026.
- **Time value:** about 31% of the premium.

| Setup (2% spread) | Per year | Worst drop | 2024 (from Mar) | 2025 | 2026 |
|---|---|---|---|---|---|
| Paper default only | 41.2% | −21.2% | 31.9% | 41.2% | 37.6% |
| + 10% calls, real prints | 54.9% | −39.7% | 69.5% | 57.3% | 23.6% |
| + 10% calls, model ×1.15 | 58.1% | −37.9% | 64.9% | 64.9% | 28.2% |
| + 10% calls, model ×1.3 | 51.9% | −37.5% | 59.6% | 57.0% | 24.7% |
| + 20% calls, real prints | 62.4% | −55.6% | 104.4% | 70.4% | 7.7% |

- **The model fits:** real prices land between the 1.15 and 1.3 markups, costing more in 2025 when implied volatility spiked around the April sell-off. So the 2017–2026 estimate for a 10% sleeve is about 37–42% a year against 33.6%, at a −38% worst drop.
- **The window flatters the idea:** 2024–2025 were the top 3's blowout years, and the sleeve still roughly doubled the worst drop. In 2026 it cost 14 points at 10% and 30 points at 20%.
- **Real spreads are unknown:** the contracts are illiquid (our exact strike traded on a fifth of days), and with no quote history the real spread can't be measured. At 4% with options priced at 1.3×, the gain disappears.
- **Rejected.** The return per unit of worst drop is below the current setup, the gains depend on a few blowout years, and fills are uncertain.
- **Alternative:** a plain-stock top-3 satellite (20% → 35.7%, −26.5%) is the lower-risk way to lean on the top 3.

## 8. The whole paper default as deep in-the-money monthly calls (`scripts/default_calls.py`, `default_calls*.csv`)

**Question:** can the paper default be held at about 3× through deep in-the-money calls on the nearest monthly expiry?

**Setup**, March 2024 – Dec 8 2026 (Alpaca option prints start in February 2024):
- **Holdings:** the paper default's own daily positions, rebuilt as in `topn_test.py` (Large 15 with breakout slots, 25% trailing stop, two-week checkpoints, the switch to the top 7 caps, the cash rule). 326 different names were held in the window.
- **Contracts:** for each name, calls on the nearest standard monthly expiry at least 7 days out, at the strike nearest S × (1 − 1/L), so the premium is about S / L. Units are L × the name's book weight × the account ÷ S.
- **Trading:** resized at each checkpoint, rolled when expiry is 3 days away, sold on an exit, on a cash-rule switch, or the day before a split. Idle money earns T-bills.
- **Pricing and costs:** Black-Scholes at 60-day realized volatility × 1.1. Each trade pays a half-spread, a percent of the option's value.
- **Real-print check:** model values compared with daily VWAP prints of the exact 3× contracts.

**Result.** CAGR / worst drop; the plain paper default over the same window is 45.2% / −21% at 10 bps.

| Leverage | Half-spread 0% | 0.5% | 1% | 2% | 3% |
|---|---|---|---|---|---|
| 1× | 46.2% / −21% | 24.2% / −24% | 5.4% / −29% | −24.6% / −57% | −46.4% / −83% |
| 2× | | 50.3% / −43% | 19.0% / −49% | −26.4% / −62% | −55.2% / −90% |
| 3× | 122.3% / −53% | 75.1% / −58% | 37.4% / −62% | −16.5% / −70% | −50.2% / −88% |

- **The simulation is right.** At 1× and zero cost it matches the stock book (46.2% vs 45.2%, both −21%).
- **Trading costs decide it.** The book makes about 800 option trades a year: about 15 monthly rolls plus the two-week rotation. Each 0.5% of half-spread costs about 20 points a year at 1×, and more at 3×. 3× beats the plain book only below about a 1% half-spread.
- **The model prices the options correctly, but they barely trade.**
  - The exact contracts printed on only 29% of held days (2,850 of 9,782), with a median of 6 contracts a day.
  - Prints sit at the model value: median gap +0.1%, quartiles −1.6% / +1.7%.
  - Deep in-the-money single-stock monthlies this thin usually quote 1–2% half-spreads, where 3× gives 37% a year with a −62% drawdown (worse than plain) or loses money.
- **Better ways to lever, untested:** 2× margin on the stocks (spreads of 2–5 bps, cost = the broker rate); calls only on the liquid mega-caps or QQQ; or 3–6 month expiries to cut the rolls (but these trade even less).
- **Spreads are a guess.** Alpaca has no historical option quotes, so the real bid-ask spread is assumed, not measured. A few small live orders would pin it down.

## 9. The whole paper default levered open → close on day-trading margin (`scripts/default_intraday.py`, `default_intraday.csv`)

**Question:** hold the paper default at 1× overnight as usual, and buy 1× or 2× more of the same holdings at the open, selling them before the close (2× or 3× during the day). Day-trading margin carries no interest. What happens to return and drawdown?

**Setup**, 2017–2026:
- **Holdings:** the paper default's positions at each close, rebuilt as in `topn_test.py` (Large 15 with slots, the top 7 caps while the switch is off, nothing on cash-rule days).
- **Split:** each day's return is cut into overnight (prior close → open) and intraday (open → close) from Alpaca's adjusted daily bars. The parts multiply back to the default's daily return (correlation 0.999). DOW has no Alpaca bars and counts as zero on its held days.
- **Overlay:** default return + (L − 1) × the holdings' intraday return − (L − 1) × 2 × cost, on invested days. Official open and close stand in for real fills.

**Where the default's return comes from:** 25.6% a year overnight against 8.0% intraday (11.2 vs 4.5 bps a day; the intraday side rises on 55% of invested days).

| Version | Cost a side | Per year | Worst drop | Worst day | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Plain default | – | 33.6% | −22.7% | −7.5% | +21% | +7% | +24% | +86% | +13% | −8% | +77% | +66% | +41% | +38% |
| Intraday part only | – | 8.0% | −29.3% | −7.4% | −3% | 0% | +7% | +6% | −11% | −5% | +52% | +20% | +12% | +13% |
| Overnight part only | – | 25.6% | −18.2% | −8.8% | +28% | +9% | +16% | +79% | +32% | −4% | +17% | +43% | +28% | +22% |
| 2× intraday | 0 bps | 38.8% | −43.7% | −13.1% | +16% | +5% | +30% | +85% | −5% | −15% | +159% | +91% | +51% | +45% |
| 2× intraday | 2 bps | 27.4% | −48.8% | −13.2% | +5% | −3% | +19% | +69% | −14% | −18% | +136% | +73% | +39% | +34% |
| 2× intraday | 5 bps | 12.0% | −55.7% | −13.2% | −10% | −14% | +3% | +48% | −26% | −21% | +105% | +49% | +23% | +19% |
| 3× intraday | 0 bps | 38.4% | −62.4% | −20.6% | +10% | 0% | +35% | +73% | −24% | −22% | +264% | +110% | +53% | +42% |
| 3× intraday | 2 bps | 16.6% | −69.2% | −20.7% | −10% | −15% | +12% | +45% | −38% | −27% | +203% | +72% | +30% | +22% |
| 3× intraday | 5 bps | −9.8% | −87.8% | −20.8% | −34% | −33% | −15% | +10% | −54% | −34% | +129% | +27% | +1% | −4% |
| 3× intraday | 10 bps | −41.3% | −99.5% | −21.0% | −60% | −55% | −47% | −30% | −72% | −44% | +44% | −23% | −33% | −35% |

- **Leverage lands on the weak part of the day.** At zero cost 3× adds 5 points a year and nearly triples the worst drop (−23% → −62%); the worst day goes from −7.5% to −20.6%. 3× earns no more than 2×: the extra daily swings cost as much as the extra 4.5 bps a day.
- **Costs decide it.** Moving 2× the book in and out daily at 2 bps a side is about 8 bps a day, roughly 20 points a year. 3× falls behind the plain default at 2 bps and loses money at 5 bps.
- **A few years carry it.** 2023 (+264% vs +77%) and 2024 pay; 2021 (−24% vs +13%) and 2022 (−22% vs −8%) lose.
- **QQQ above its 200-day average only:** worse in every case (3× at 0 bps 30.0% / −63%). The intraday side averaged +2.9 bps a day on those 2,031 days against +34 bps on the 105 invested days below it, so the gate drops the best days.
- **Same answer as test 6:** the book's edge is overnight. Leverage, if any, belongs on the overnight hold (2× margin at the broker rate, untested).
- **Rejected.**

## 10. Overweight the top 3 names (`scripts/top3_weight_test.py`, `scripts/top3_weight_hist.py`, `top3_weight.csv`)

**Question:** give the book's 3 best names a bigger share (30–60% instead of 20%) and split the rest equally. Does it pay, at 15 names and at 10?

**Setup:**
- **Top 3:** the 3 held names with the best 180-day score at each two-week checkpoint. The rest of the book splits the remaining share equally.
- **Rebalancing:** back to these weights at every checkpoint, at 10 bps per unit traded.
- **Everything else as the paper default:** stops, the switch to the top 7 caps and the cash rule. The weighting only matters on days the 15-name book is held: 59% of days in 2017–2026, 35% in 2005–2019.
- **Not ranks 1–3:** with breakout slots on, the book's ranks 1–3 are the big-jump slot names, not the best scores. Overweighting those loses (2017–26: 30.0% at 40%, 28.2% at 50%, against 33.6%).

**Result.** Per year / worst drop; the current default is 15 names at 20%.

| Top 3 share | 2017–26, 15 names | 2017–26, 10 names | 2005–16, 15 names | 2005–16, 10 names |
|---|---|---|---|---|
| 20% | **33.6% / −22.7%** | – | **16.2% / −22.8%** | – |
| 30% | 36.6% / −23.5% | 36.1% / −24.3% (equal) | 16.4% / −23.6% | 16.1% / −23.4% (equal) |
| 40% | 39.5% / −27.0% | 39.1% / −27.0% | 16.6% / −24.7% | 16.3% / −24.3% |
| 50% | 42.4% / −30.3% | 42.0% / −30.3% | 16.7% / −26.2% | 16.5% / −25.2% |
| 60% | 45.2% / −33.6% | 44.8% / −33.6% | 16.9% / −27.8% | 16.7% / −26.8% |

By year, 2017–2026, 15 names:

| Top 3 share | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|
| 20% | +21% | +7% | +24% | +86% | +13% | −8% | +77% | +66% | +41% | +38% |
| 30% | +20% | +8% | +24% | +98% | +19% | −10% | +77% | +75% | +49% | +39% |
| 40% | +19% | +9% | +24% | +111% | +25% | −11% | +77% | +85% | +57% | +40% |
| 50% | +18% | +10% | +24% | +125% | +31% | −13% | +78% | +95% | +66% | +40% |
| 60% | +16% | +10% | +24% | +139% | +37% | −14% | +78% | +105% | +74% | +41% |

By year, 2005–2019, historical data (15 names at 20–60%; 10 names at 30% = equal weights). Book held = share of days the 15-name book was held rather than the top 7 caps or cash; the weighting changes nothing on the other days.

| Year | 15 names 20% | 30% | 40% | 50% | 60% | 10 names 30% | 40% | 50% | 60% | Book held |
|---|---|---|---|---|---|---|---|---|---|---|
| 2005 | +47.9% | +49.9% | +51.9% | +53.9% | +55.8% | +40.8% | +44.0% | +47.2% | +50.4% | 96% |
| 2006 | +37.6% | +37.0% | +36.4% | +35.8% | +35.2% | +35.3% | +35.0% | +34.6% | +34.2% | 52% |
| 2007 | +31.6% | +30.1% | +28.5% | +26.9% | +25.3% | +25.2% | +24.5% | +23.7% | +22.8% | 60% |
| 2008 | −4.3% | −4.7% | −5.2% | −5.6% | −6.1% | −4.2% | −4.7% | −5.2% | −5.8% | 52% |
| 2009 | +38.8% | +37.7% | +36.5% | +35.3% | +34.2% | +40.7% | +39.0% | +37.4% | +35.8% | 20% |
| 2010 | +6.5% | +7.9% | +9.4% | +10.8% | +12.3% | +8.8% | +10.1% | +11.5% | +12.8% | 52% |
| 2011 | −7.8% | −8.7% | −9.6% | −10.6% | −11.5% | −9.0% | −9.9% | −10.8% | −11.7% | 16% |
| 2012 | +9.8% | +9.8% | +9.8% | +9.8% | +9.8% | +9.8% | +9.8% | +9.8% | +9.8% | 0% |
| 2013 | +27.8% | +27.0% | +26.1% | +25.3% | +24.5% | +32.0% | +30.4% | +28.9% | +27.3% | 36% |
| 2014 | +7.8% | +11.7% | +15.7% | +19.8% | +24.1% | +11.9% | +15.9% | +20.0% | +24.3% | 60% |
| 2015 | +9.1% | +9.3% | +9.6% | +9.8% | +10.1% | +10.3% | +10.4% | +10.5% | +10.6% | 4% |
| 2016 | +5.2% | +5.2% | +5.2% | +5.2% | +5.2% | +5.2% | +5.2% | +5.2% | +5.2% | 0% |
| 2017 | +16.5% | +15.6% | +14.6% | +13.7% | +12.7% | +17.0% | +15.9% | +14.7% | +13.6% | 44% |
| 2018 | +4.1% | +3.6% | +3.2% | +2.7% | +2.2% | +5.2% | +4.5% | +3.8% | +3.0% | 44% |
| 2019 | +23.7% | +23.7% | +23.7% | +23.7% | +23.7% | +23.7% | +23.7% | +23.7% | +23.7% | 0% |

- **2017–2026 is a leverage trade.** Each 10 points of top-3 share adds about 3 points a year and about 3 points of worst drop. Return per unit of drop stays at 1.35–1.56. Most of the gain is 2020, 2024 and 2025, when the top-scoring names ran far ahead of the rest. 2017 and 2022 get worse.
- **2005–2016 gets almost nothing.** +0.2 to +0.7 points a year for 1–5 points more drop; return per unit of drop falls from 0.71 to 0.61. Most of the gain is in 2005 and 2014. 2007, 2008, 2009, 2011 and 2013 lose 1–7 points.
- **2017–2019 disagree:** on the historical data the overweight hurts in 2017 and 2018 (15 names: 14.5% a year equal, 13.1% at 50%); on the main data 2017 falls but 2018 gains (+7.3% → +9.7% at 50%). The two data sets rank slightly different names, so the top 3 are not always the same.
- **Before 2020 only 2005 and 2014 pay** (plus a little in 2010 and 2015), when one or two top names ran far ahead, as in 2020 and 2024–2025. 2006–2009, 2011, 2013, 2017 and 2018 lose 1–7 points; 2012, 2016 and 2019 never hold the book.
- **The share of the top 3 decides it, not the book size.** 10 names with the top 3 at X% and 15 names at X% land within half a point. 15 names at 30% edges out 10 names at equal weights (also 30%): 36.6% / −23.5% against 36.1% / −24.3%.
- **Verdict:** keep equal weights. 30% is the most to consider: about 1 point more drop for +0.2 points a year before 2017.

## Caveats

- **Tuning:** 2020–2026 is the period the book's rules were chosen on. 2005–2016 is clean for the book, but the switch and cash rule were tuned on all of 2005–2026, so no row here is fully out of sample. 2027 will be the first unseen year.
- **Historical data:** before 2014 it is an upper bound (survivorship), and the Large tier was half to a third the size of today's. 2017–2019 agree across the two data sets: 15-name default 14.5% (historical) vs 17.2% (main).
- **Tests 6–9:** use the main data only (2017–2026; 2024–2026 for real option prints) with 10 bps costs on the book's own trades; tests 6–7 use the `large_top3` book. Option results assume fills at the model or print-implied price plus the stated spread.
- **Execution:** stops and exits fill at the close that triggers them. Real fills on breakdown days, and the moving-average exits' heavy trading, would cost more.
- **SEC fundamentals:** the cache was reused without the 30-day refresh. The Large rule doesn't use them.
- **Nov 3 2026 list:** the panel was rebuilt on Nov 21, so the backtest's Nov 3 list has NTRA where the paper list had ROKU.

## Reproduction

```bash
cd /Users/victorhuang/work/alpha_tech_tracker
source ~/.pyenv/versions/alpha_tech_tracker/bin/activate
O=alpha_tech_tracker/research/top_performers_output/uptrend_formation/paper_default_tuning
S=$O/scripts

# 2026 paper default (daily series to a pickle; prints the doubler share, cash-rule events and November holdings)
PYTHONPATH=$PWD python $S/paper_default_2026.py /tmp/paper_default_2026.pkl 2026-12-04

# Tests 1-2 on the main data (2017-2026); test 2 on the historical data (2005-2019), from the historical worktree
PYTHONPATH=$PWD python $S/slots_test.py /tmp/slots_test.pkl
PYTHONPATH=$PWD python $S/topn_test.py /tmp/topn_test.pkl
(cd ../alpha_tech_tracker_hist && PYTHONPATH=$PWD python -m alpha_tech_tracker.research.historical.run_top_n \
    $OLDPWD/$S/topn_hist.py /tmp/topn_hist.pkl)
python $S/topn_summary.py /tmp/topn_test.pkl 2017:2026 2017:2019 2020:2026

# Tests 3 and 5: one job per variant, in parallel, then merge into $O/exits_{main,hist}.pkl
mkdir -p $O/exits_parts
for e in none trail15 trail20 trail25 trail30 trail35 ma10 ma20 ma50; do echo "main $e"; echo "hist $e"; done \
  | xargs -P 12 -L 1 $S/exits_job.sh
python $S/exits_merge.py $O && python $S/exits_summary.py $O/exits_main.pkl 2017:2026 2020:2026
# (stopcash_job.sh / stopcash_merge.py / stopcash_summary.py the same way, with variants cash qqq tbill top3)

# Test 4 on the merged exit series
python $S/voltarget.py $O/exits_main.pkl 2017:2026 2020:2026

# Tests 6-7: the argument is a folder holding stopcash_main.pkl (the merged test-5 output); they write their outputs there
PYTHONPATH=$PWD python $S/top3_intraday.py $O/top3_intraday.pkl && python $S/top3_intraday_report.py $O
PYTHONPATH=$PWD python $S/top3_calls.py $O
PYTHONPATH=$PWD python $S/top3_calls_real.py $O   # needs ALPACA_API_KEY / ALPACA_SECRET_KEY for option contracts and bars

# Test 8: writes default_calls.csv and default_calls_print_check.csv to the folder given (needs Alpaca keys)
PYTHONPATH=$PWD python $S/default_calls.py $O              # env LEVERAGES=1,2,3 HALF_SPREADS=0.005,0.01,0.02,0.03

# Test 10: main data (env TOP=15|10, TOP3_SHARES=0.2,0.3,..., TOP3_BY=score|rank), then the historical data from the historical worktree
PYTHONPATH=$PWD python $S/top3_weight_test.py /tmp/top3w_15.pkl
TOP=10 TOP3_SHARES=0.3,0.4,0.5,0.6 PYTHONPATH=$PWD python $S/top3_weight_test.py /tmp/top3w_10.pkl
(cd ../alpha_tech_tracker_hist && PYTHONPATH=$PWD python -m alpha_tech_tracker.research.historical.run_top_n \
    $OLDPWD/$S/top3_weight_hist.py /tmp/top3w_hist15.pkl)

# Test 9: the first argument is topn_test.py's pickle (default_slots_15_top7 = the plain default); writes default_intraday.{csv,pkl} (needs Alpaca keys)
PYTHONPATH=$PWD python $S/default_intraday.py /tmp/topn_test.pkl $O
```

Notes on the scripts:
- **Self-contained:** they reimplement `ranking_exits.run_daily_book` day by day, and patch `FundamentalsCache.load` to read the cached SEC quarters.
- **Historical versions** (`*_hist.py`) load `cash_rule.py` from the main checkout, because the historical branch doesn't have it.
- **Dates:** `slots_test.py`, `topn_test.py` and the `*_test.py` scripts end their data at 2026-12-04. Change `--today` to extend them.
