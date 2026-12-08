# Paper default: 2026 result and five tuning tests (2005–2026)

**Question:** the paper default is the Large top-15 book, the doubler switch and the market cash rule. How did it do in 2026, and can it make more by changing the book's rules? Tested December 2026:

1. Drop the breakout slots.
2. Hold fewer or more names.
3. Change the exit (trailing-stop width, or a moving-average exit).
4. Size by volatility.
5. Use a stopped-out name's money (cash, T-bills, QQQ or the best 3 held names).

**Answer:** no change adds meaningful return.

| Change | Return effect | Verdict |
|---|---|---|
| Breakout slots | Removing them loses 4 points a year at 15 names | Keep |
| Book size | 10–12 names ≈ +1 point a year over 15 | Marginal, not changed |
| Trailing stop | 25%, wider or none: identical | Keep 25% |
| Moving-average exits | Cost 1–9 points a year | Skip |
| Volatility sizing | 0.2–0.7 points a year lost, worst drop 2–4 points smaller | Drawdown tool only |
| Stopped-name money | T-bills ≈ cash; QQQ and top 3 lose | Hold T-bills |

The book's own rules look close to their best. More return is more likely to come from data cleanup (the bad market caps that set the size tiers) or from strategies run beside it.

Scripts and outputs: `research/top_performers_output/uptrend_formation/paper_default_tuning/` (`scripts/`, `*_yearly.csv`, `*_summary.csv`, `voltarget_*.csv`).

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

## Caveats

- **Tuning:** 2020–2026 is the period the book's rules were chosen on. 2005–2016 is clean for the book, but the switch and cash rule were tuned on all of 2005–2026, so no row here is fully out of sample. 2027 will be the first unseen year.
- **Historical data:** before 2014 it is an upper bound (survivorship), and the Large tier was half to a third the size of today's. 2017–2019 agree across the two data sets: 15-name default 14.5% (historical) vs 17.2% (main).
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
```

Notes on the scripts:
- **Self-contained:** they reimplement `ranking_exits.run_daily_book` day by day, and patch `FundamentalsCache.load` to read the cached SEC quarters.
- **Historical versions** (`*_hist.py`) load `cash_rule.py` from the main checkout, because the historical branch doesn't have it.
- **Dates:** `slots_test.py`, `topn_test.py` and the `*_test.py` scripts end their data at 2026-12-04. Change `--today` to extend them.
