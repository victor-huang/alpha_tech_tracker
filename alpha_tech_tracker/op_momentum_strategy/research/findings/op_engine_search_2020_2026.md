# OP engine strategy search, 2020–2026

Run overnight on 2026-12-12 (01:03–04:10 PT), about 1,900 backtests. Raw outputs, scripts and every round's
tables: `logs/op_search_20261212/` (RESULTS.md).

## Summary

No configuration of the OP engine makes reliable money from 2020 to 2026 on a broker that can't short inverse
leveraged ETFs. All figures are on $15k at 5 bps cost per side.

- **Stock strategy (what EC2 runs):** loses after cost. The average trade earns +0.03% before cost against 0.10% cost per round trip.
- **Leveraged ETFs, both directions, QQQ regime filter MA8:** +$74k on 29 ETFs (+494% of $15k, not compounded), every year
  positive. Choosing settings each year from earlier years only: about +$45k over 2021–2026, roughly +50% a year.
- **The catch:** nearly all of that profit is shorting inverse ETFs (FNGD, SOXS, LABD, SQQQ…), which Alpaca marks not
  shortable. Allowed only Alpaca-shortable shorts, the same strategy makes about +$2k.

- **Why older findings look much better:** they used a stop fill the backtest dropped on 2026-05-17, no trading cost,
  and ticker lists picked with hindsight. Finding 10's +122.8% for 2025 M1 is +17.8% under today's stop fill and −7% after
  cost (see [Why older findings look better](#why-older-findings-look-better)).
- **What makes a stock list work: opening-range follow-through.** Stocks whose opening move tends to carry to the close
  make the stock strategy work; nothing else we measured does. A monthly list of the top 17 by 120-day follow-through
  rate beats random lists by $25–30k over 2021–2026 but still loses $9.4k after cost (+0.08% gross per trade vs 0.10%
  cost); see [Follow-through selector](#follow-through-selector).

Open question: can TradeStation borrow those inverse ETFs for intraday shorts, and at what fee?

## Setup

Every result comes from the selector backtest, which the engine replay matches to within $25 on 61–63 of 63 test days.

| Item | Setting |
| --- | --- |
| Period | 2020-01-01 to 2026-12-11, SIP 5-min bars |
| Capital | $15,000, reset each day (yearly % = $ ÷ $15k, not compounded) |
| Cost | 5 bps per side (live fills Apr–Jun 2026 cost about 4.5 bps); ETFs also checked with half-cent spread + 1 bp |
| Train / test | Choose on 2020–2023, confirm on 2024–2026; a config counts only if both are positive |
| Robustness | Neighbouring settings, random picks from the same list, P&L without the 10 best trades, walk-forward choice |
| Engine parity | Replays of Mar–May 2025 and Sep–Nov 2026 vs the backtest for the same days |

Rule variants were tested on an in-memory copy of the signal code (`logs/op_search_20261212/exp/run_patched.py`);
no engine code was changed.

## Stock strategy results

The stock strategy has no edge after cost; stock lists that look good do so only with hindsight.

| Test | Result (2020–2026, 5 bps) |
| --- | --- |
| EC2 config (M1 menu) | −$59k; average trade +0.03% before cost vs 0.10% cost |
| One change at a time (top-N, sizing, regime, EV/score/volume gates, exits) | No lever makes both train and test reliably positive |
| Time of day (15 start times × OR bars × stop × trailing, 180 runs) | Only the 09:30 open shows gross edge |
| Today's hand-picked list, 09:30 / 6 bars, stop 0.9, OR ≥ 4% | +$39–54k |
| Same list, random picks instead of the selector | About as good: the gain is the list, not the rule |
| Point-in-time lists (top 20 / 60 by volume and range, rebuilt yearly) | +$11k at best, t < 1; quarterly lists mostly lose |
| Gap-and-go filter (gap ≥ 6% in trade direction) | +$6–21k, 5–6 of 7 years; needs an engine change |
| Symmetric bull rule on point-in-time lists | +$4–8k more, all from 2022; test period turns negative |

## Leveraged ETF results

The best result is 29 leveraged ETFs traded both ways: 09:30 opening range of 6 bars, stop 0.9, no trailing exit, and
long signals skipped after QQQ closes below its 8-day average (`--regime-filter --regime-ma 8`). It made +$74.1k
(+$79.0k with half-cent + 1 bp cost), and it runs with the engine's existing flags.

Yearly gain, % of $15k (not compounded; 2026 runs to Dec 11):

| Year | All shorts allowed | Alpaca-shortable names only |
| --- | --- | --- |
| 2020 | +70% | −39% |
| 2021 | +38% | −23% |
| 2022 | +83% | −31% |
| 2023 | +43% | +2% |
| 2024 | +106% | +43% |
| 2025 | +145% | +68% |
| 2026 | +10% | −5% |
| **Total** | **+494%** (+$74.1k) | **+14%** (+$2.2k) |

### How the ticker lists were picked

The lists were chosen by name before testing, never trimmed to the winners.

1. **7 bull ETFs:** TQQQ, SOXL, TNA, UPRO, TECL, LABU, FNGU, the most-traded 3× bull funds on the main indexes and
   sectors. Index ETFs (QQQ, SPY, IWM, SMH, XLK) tested alongside had no edge.
2. **14 ETFs:** the same 7 plus their inverse twins SQQQ, SOXS, TZA, SPXU, TECS, LABD, FNGD.
3. **29 ETFs:** plus an unseen second set as an out-of-sample check: FAS/FAZ, ERX/ERY, NUGT/DUST, YINN/YANG, TMF/TMV,
   UDOW/SDOW, CURE, NAIL, DPST. Alone it was weak (+$15.5k, negative without its 10 best trades); merged with the 14 it
   lifted the total from +$54.8k to +$74.1k.

Hindsight remains: leveraged ETFs were tried after stocks failed, all 29 funds still trade today, and FNGU has cached
data only from 2025.

### Robustness

| Check | Result |
| --- | --- |
| 14 ETFs, same rule | +$54.8k, 6 of 7 years positive |
| Regime MA 3 / 5 / 10 / 13 (29 ETFs) | +$65.8k / +$83.5k / +$65.0k / +$47.5k |
| OR bars 5 or 7 instead of 6 (29 ETFs) | +$2–37k: 6 bars is a narrow peak on this list |
| Random picks, 6 seeds (29 ETFs) | +$7.7k to +$34.1k |
| Without the 10 best trades | +$39.8k |
| Walk-forward (each year uses the best settings of earlier years) | +$45.3k over 2021–2026, about +$7.5k a year |
| Engine replay vs backtest, Mar–May 2025 | +$12,471 vs +$12,538, 63 of 63 days within $25 |
| Worst drawdown | −$11.2k (75% of $15k) |

## Why the edge only works short

Short trades made +$74.2k; long trades made −$0.1k. The regime filter only removes losing longs.

### Alpaca can't short the names that make the money

Alpaca's asset check on 2026-12-12 marks 20 of the 29 ETFs `shortable=False`, including every big earner: FNGD
(+$19.0k), SOXS (+$13.2k), DPST (+$8.6k), LABD (+$8.2k), NUGT (+$7.1k) and YANG (+$5.9k). Only TQQQ, UPRO, FNGU, FAS,
YINN, TMF, CURE, NAIL and UDOW are shortable. With short signals removed on the other 20, the config makes about +$2k;
variants range from −$27k to +$28k, none positive without their 10 best trades.

### The short-sale rule hits the best trades

78 of 1,162 short trades (7%) enter after the ETF already fell 10% from the prior close, when shorts are allowed only at
or above the offer. Those 78 carry $27.2k, 37% of the short profit.

### Substitutes don't hold the edge

| Substitute | Result |
| --- | --- |
| Buy the bull twin instead (e.g. long SOXL for short SOXS), same entry and exit times | Keeps 59–82% of each pair's profit; LABD→LABU turns negative; whole book about +$39k at best, approximate |
| Long-only book on all 29 ETFs | +$1–50k depending on bars and stop; a narrow peak, mostly 2020 |
| ITM puts on the inverse ETFs | Spread costs 3–28% of notional per round trip vs a 0.4% average edge; FNGD has no options |

### Root cause: the long and short entry rules differ

In `op_momentum_backtest.py` (and the live engine), a long needs the 10:00 close above the opening range midpoint and
above the 5-min MA20 and MA200. A short needs a close in the bottom 20% of the range and below the MA20, with no MA200
test. Shorting SQQQ therefore behaves like buying TQQQ on a strong close even below its MA200, which catches V-rebounds
such as March–April 2020. Making the long rule match the short rule added nothing on the ETF lists or the stock lists.

## Why older findings look better

Older docs in FINDINGS.md report far bigger stock returns than this search. Finding 10 (2026-04-03), for example, has M1
09:30 / 3 bars, top 3 on the V2 list at +122.84% for 2025. Rerunning that exact config on 2025 (SIP, $10k, V2 list without
ANAB, which the data API could not fetch), removing one difference at a time:

| Run | 2025 return |
| --- | --- |
| Finding 10 as documented (April 2026, likely IEX, with ANAB) | +122.84% |
| Current code, old defaults, no cost, stop exits at the stop price (`--no-exit-at-bar-close`) | +65.91% |
| Same, stop exits at the bar close (default since 914e723, 2026-05-17) | +17.84% |
| Code from just before the December fixes (e03ba70) | +17.84% (identical) |
| Current defaults, no cost | +16.10% |
| Current defaults, 5 bps a side | −7.04% |
| Random picks from the V2 list, 5 bps (seeds 1, 2) | −14.85%, −21.67% |
| Start-of-2025 list (top 12 by 90-session range), 5 bps | −44.95% |

Where the gap comes from, largest first:

1. **Stop fill, about 48 points.** Until 2026-05-17 the backtest filled a stop at the stop price. The engine checks stops
   when a 5-min bar closes, so the real fill is that bar's close, often well past the stop on these names. The bar-close
   fill matches the engine.
2. **Hindsight list, about 40 points.** V2 was picked knowing which names moved in 2025; the list you could have built on
   Jan 1 loses 45%, worse than random picks from V2.
3. **Cost, about 23 points.** Old backtests had no cost; 5 bps a side (≈ live fills) wipes out the +0.11% average gross per trade.
4. **Unexplained, about 57 points** (+65.9% vs +122.8%): probably the IEX feed and ANAB. The IEX rerun could not be done
   because the data API was unreachable. Finding 10's own table is also inconsistent: M1 averages +0.022% a trade yet
   reports +61% for a year, and 2021 A1 averages −0.008% a trade yet reports +36.6%.

The December fixes (midpoint floor 5f7f568, defaults and stop fills 5695d78, cost c1429d8) move this config by less
than 2 points before cost. Nothing in the current backtest is broken: the old numbers were measured more optimistically.

Rule of thumb for older docs: a result dated before 2026-05-17 that relies on stops is overstated; any result before
2026-12-11 has no cost; any result on V2 or another hand-picked list has hindsight in it.

Start-of-year lists confirm this. Top 12 by 90-session range from S&P 500 + Nasdaq-100 members at the start of each year,
M1 long + short, top 3 (50/30/20), re-entries on, stop 0.9, 42 settings (start 09:30–11:00 × 1 / 3 / 6 bars × MA20 or no trailing), 5 bps, $15k:

| Year | List | Settings positive | Best |
| --- | --- | --- | --- |
| 2024 | ENPH VFC MRNA FSLR PODD ALB TSLA NCLH ETSY DXCM MDB CCL | 0 of 42 | 09:30 / 3, MA20: −5.3% |
| 2025 | MSTR SMCI APP VST MRNA ENPH PLTR ARM TSLA FSLR MPWR ALB | 3 of 42 | 09:45 / 1, MA20: +6.1% |
| 2026 | SNDK MSTR WDC MRNA HOOD APP STX CVNA COIN ALB SMCI MU | 8 of 42 | 09:30 / 3, no trailing: +98.7% |

No setting is positive in all three years at 5 bps, and a setting's rank in one year does not predict the next
(correlations −0.10 to 0.24). Before cost, only 09:30 / 3 with MA20 (+17.8 / +13.3 / +78.7%) and 09:45 / 3 with no trailing
(+16.2 / +28.5 / +28.4%) are positive every year; cost is about 24 points a year at ~530 legs. Dropping re-entries or
adding an OR-range filter does not fix it: no variant is positive all three years after cost.

## Follow-through selector

Asked on 2026-12-12 after the EC2 stock engine made money from June. Outputs: `logs/op_search_20261212/` (R29,
folders `ec2_bt/`, `pertick/`, `follow/`).

**EC2 live check.** Live Alpaca, Jun 1–Dec 11 2026, shares-based from each day's DAILY TRADE SUMMARY: +$3,424 on
$15k slots (+$4,872 normalised to $15k). The backtest with the EC2 flags (`--top 1`, M1 09:30/3, A1 10:30/3, A2 13:15/8,
reversal + re-entries, stop 0.9) on the live list makes +$4,544 at 5 bps; daily correlation 0.78. The live result is
reproducible, so the question is why that list worked.

**Why that list worked.** Each of 163 stocks traded alone, Jun–Dec: 36 positive, median −$1.2k; the 17 EC2 names alone
sum to −$8.1k. Random picks from the same 17 make +$0.1k / −$2.8k / −$0.6k against the selector's +$4.5k, and random
17-stock lists with the selector make −$6.8k to +$6.3k. The only stock trait linked to P&L is the opening-range
follow-through rate (rank correlation +0.27 in Jun–Dec, +0.24 measured on Mar–May before the period).

Follow-through: OR = 09:30–09:45; direction = sign(09:45 close − OR midpoint); the day follows through if the
16:00 close is past the 09:45 close in that direction.

**How long the trait lasts** (305k stock-days, 2016–2026, `follow/decay.py`):

- Market-wide it is a coin flip: 49–51% of days follow through every year, mean −6 to +4 bps after 09:45.
- A 20-day streak reverses: the most-following names of the last 20 days do worse over the next 1–4 weeks (IC −0.025, t −2.5).
  Don't chase names that just worked.
- A 120-day record persists weakly for 1–12 months (IC +0.02 to +0.04, t 2–4.7) with no clear half-life inside a year.
  The top fifth beats the average stock by about 1–2 bps a day.

**How long a working trade keeps working, intraday** (2024–2026, 123k stock-days, `follow/intraday_path.py`): neither
fade nor continuation on average. A position ahead 100+ bps at 10:30 is +206 bps then and +208 bps at the close, ends
above its 10:30 level on 50% of days, and gives back a median 116 bps from its later peak. Exit timing cannot add edge;
it only reshapes the distribution.

**Selector backtest.** Each month, top 17 by follow-through rate over the 120 sessions before the month (no lookahead),
EC2 config, $15k, 5 bps, 2021-01 to 2026-12 (`follow/out`, `follow/summ_month.py`):

| Pool | 2021–2026 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Jun–Dec 2026 | Gross / net per trade | Months positive |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Follow-rate top 17 | −$9.4k | −8.0k | −7.5k | −6.8k | +3.7k | −5.2k | +14.2k | +7.8k | +0.080% / −0.020% | 30 / 72 |
| Follow-size (bps) top 17 | −$26.3k | −14.6k | −6.5k | +0.9k | −4.4k | −10.9k | +9.2k | −0.2k | +0.044% / −0.056% | 29 / 72 |
| Follow-rate bottom 17 | −$30.5k | −5.6k | +0.6k | −9.8k | −4.7k | −5.7k | −5.2k | −2.9k | +0.036% / −0.064% | 27 / 72 |
| Random 17 (3 seeds) | −$31k to −$42k | | | | | | | +0.4k / −4.8k / −4.7k | +0.01–0.03% / −0.07–0.09% | 25–27 / 72 |

Before cost, as % of $15k (sum of per-trade returns, not compounded; about 3,100–3,200 trades per pool, so cost is
about 310–320 points over the six years):

| Pool | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | 2021–2026 | Jun–Dec 2026 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Follow-rate top 17 | −0.5% | +0.9% | +8.2% | +76.4% | +18.5% | +144.2% | +247.6% | +79.3% |
| Follow-size (bps) top 17 | −44.4% | +9.4% | +60.3% | +23.2% | −18.7% | +110.3% | +140.1% | +26.3% |
| Follow-rate bottom 17 | +16.2% | +57.1% | −11.0% | +21.3% | +16.6% | +14.3% | +114.5% | +9.7% |
| Random 17, seeds 1 / 2 / 3 | +2.8 / +35.0 / −35.8% | −6.5 / −3.8 / +12.5% | −38.6 / +9.5 / −8.2% | −27.1 / +5.7 / +18.0% | +26.6 / +4.5 / +19.9% | +78.6 / +51.7 / +55.6% | +35.8 / +102.7 / +62.1% | +30.6 / −4.2 / −3.0% |

What it says:

- **The trait is real.** Top beats random and bottom by $20–30k with 2.5–4× the gross edge per trade, in the expected order.
- **It is not enough alone.** +0.08% gross per trade is under the 0.10% round-trip cost; positive only in 2024 and 2026.
- **It would have beaten the hand-picked EC2 list from June** (+$7.8k vs +$4.5k) without hindsight, but 2021–2023
  show this half-year is a favourable stretch, not the norm.
- **Rank by rate, not size:** the bps version is driven by a few outlier days.

Caveats: the universe is today's 177 tickers with cached 5-min bars (survivorship); coverage before 2019 is thin.

## Caveats and next steps

The ETF result is worth pursuing only if a broker can locate the inverse ETFs intraday; otherwise nothing here is worth running.

Caveats:

- Settings were picked using all seven years; walk-forward choice gives about +$7.5k a year on $15k, not +$10k.
- 2026 to date is flat: +$1.5k (+10%) on 29 ETFs, −$2.2k on 14.
- Shortability was checked once, on Alpaca's paper account; borrow availability changes day to day.
- Inverse ETFs trade at $4–50, so a one-cent spread costs 3–12 bps a side; the half-cent model still gives +$79k.
- Survivorship: only funds that still trade were tested.

Next steps:

- [ ] Ask TradeStation whether FNGD, SOXS, LABD, SQQQ, DPST and NUGT can be borrowed for same-day shorts, and the fee
- [ ] If yes, paper-trade the 29-ETF MA8 config before any live money
- [ ] If no, decide whether the gap-and-go stock filter (+$6–21k, needs an engine change) is worth building
- [ ] Follow-through selector: test quarterly rebalance, and use it as a pre-filter for the selector's own ranking;
      it clears cost only below ~4 bps a side or with fewer, higher-edge trades
