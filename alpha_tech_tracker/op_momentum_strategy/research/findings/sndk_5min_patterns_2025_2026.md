# SNDK 5-min chart patterns, 2025–2026

Asked 2026-12-12: study SNDK's 2026 5-min chart and find patterns that make moderate to large gains, using the 5-min and
daily MA8 / 20 / 50 / 200. Scripts and outputs: `logs/stock_pattern_20261212/` (`sndk_patterns.py`, `sndk_regime.py`,
`sndk_book.py`, `sndk_out.txt`, `sndk_regime_out.txt`, `sndk_book_out.txt`, `sndk_rules.pkl`, `sndk_regime_trades.csv`).

## Summary

- **Mined patterns don't carry forward.** 17,928 rules (one or two conditions from about 30 chart features, including every 5-min
  and daily MA) were chosen on Jan–Jun 2026. The 50 best made +127 to +163 bps a trade there and lost −19 to −93 bps on
  Jul–Dec 2026 and −14 to −38 bps on 2025, worse than an average rule. One rule of 17,928 cleared +20 bps in both tests, as
  chance would predict.
- **SNDK changed character mid-2026.** Buying at 09:35 every day made +60 bps in H1 and −17 in H2; shorting at 09:45 lost −50
  in H1 and made +29 in H2. A rule fitted to one half fits a regime, not SNDK.
- **What holds in all three periods: the opening drive both ways.** Follow the first 5-min bar's direction at 09:35, stop
  0.3 ADR, hold to the close: +18 / +67 / +46 bps a trade (2025 / 2026 H1 / 2026 H2), +34% / +82% / +53% summed. Neither
  side works alone every period (longs +5 bps in 2025, shorts −26 bps in 2026 H1); together they do. This is the
  monitor's existing `--opening-drive both`, now confirmed through the Oct–Dec 2026 decline and the 8-for-1 split.
- **A smaller second leg: the VWAP pullback in the daily trend's direction.** On days after SNDK closed above a rising daily
  MA20, buy the first 10:00–14:00 bar that dips to VWAP and closes back above it, with the day up; short the mirror in a
  daily downtrend. Give-back exit: +19 / +36 / +43 bps a trade, 54–59% won, +16% / +20% / +19% summed. Chosen from 4
  preset patterns, not mined; 44–87 trades a period.
- **The daily MA gate does not help the drive.** In 2026 H2 drive longs on daily-uptrend days lost −52 bps while drive longs
  on all days made +45. The 5-min MA20 pullback and the break of the 10:30 high lost in most periods.

## Data and method

| Item | Setting |
| --- | --- |
| Bars | SIP 5-min, regular sessions; 2025-02-24 to 2026-12-11 (431 sessions after warm-up) |
| Split | 8-for-1 on 2026-11-20 (Alpaca split-adjusted close 94.40 vs raw 755.16): earlier prices ÷ 8, volume × 8 |
| Periods | Discovery 2026-01-02..06-30 (123 sessions); tests 2026-07-01..12-11 (115) and 2025-03..12 (193) |
| Entry | A bar's close, 09:35–15:00, first trigger of the day |
| Stop | 0.3 × ADR adverse (≈ 2% on SNDK), checked on 5-min closes, filled at that close |
| Exits | `eod`: stop or 16:00. `trail`: give back 35% of the best profit once ahead 0.3 ADR, else stop / 16:00 |
| Cost | 10 bps round trip |
| ADR | Mean regular-session high − low of the prior 20 sessions |

**Features for the scan** (all known at the bar's close): 5-min MA stack (C > MA8 > MA20 > MA50 > MA200 count), distance
from the 5-min MA8 / 20 / 50 / 200 in ADR, 5-min MA20 slope, MA8 vs MA20; daily MA stack and distance from the daily
MA8 / 20 / 50 / 200 (through yesterday), daily MA20 / MA50 slope; VWAP distance, move from the open, position in the
day's range, distance from the day's high and low, opening-range position, 3- and 12-bar momentum, 6-bar compression,
12-bar breakout, candle body and lower wick, relative volume (same bar, 20 sessions), gap, prior day's return / close
location / range, QQQ's move so far and QQQ vs its daily MA20, time of day. Continuous features are split into thirds
with cut points from the discovery period only.

## Results

### Scan (`sndk_patterns.py`)

| Rule set | Combos | Discovery bps | 2026 H2 bps (positive) | 2025 bps (positive) | Positive in both tests |
| --- | --- | --- | --- | --- | --- |
| All | 17,928 | −10.3 | −13.4 (33%) | −10.7 (31%) | 9% |
| Top 50 by discovery t-stat | 50 | +127.2 | −19.5 (30%) | −14.3 (30%) | 6% |
| Top 50 by discovery mean (t ≥ 2) | 50 | +163.3 | −93.4 (20%) | −37.6 (34%) | 8% |
| Discovery t ≥ 2.5, > +20 bps in both tests | 1 | +201.7 | +27.5 | +21.9 | — |

The lone survivor (price within 0–0.73 ADR above the 5-min MA200, prior day closed in the lower 39% of its range: long,
hold to close) is what 17,928 tries produce by chance; it won 31–38% of the time in the tests.

Every day at a fixed time, hold to close / trail (net bps):

| Entry | 2026 H1 long / short | 2026 H2 long / short | 2025 long / short |
| --- | --- | --- | --- |
| 09:35 | +60 / −67 | −17 / +28 | −8 / −18 |
| 09:45 | +31 / −50 | −47 / +29 | −6 / −3 |
| 10:30 | +24 / −28 | −17 / −27 | +6 / −14 |
| 12:30 | +8 / −31 | −45 / +18 | +17 / −29 |

### Preset patterns switched by the daily MA20 trend (`sndk_regime.py`)

Daily regime from yesterday's close: up = close above the daily MA20 and the MA20 higher than 5 sessions ago; down = the
mirror. Sessions up / down / neutral: 2025 114 / 38 / 41, 2026 H1 112 / 4 / 7, 2026 H2 31 / 63 / 21.

Net bps a trade (trades), hold to close unless noted:

| Pattern | Side | Gate | 2025 | 2026 H1 | 2026 H2 |
| --- | --- | --- | --- | --- | --- |
| Drive (09:35, first bar's direction) | long | any day | +4.6 (99) | +144.4 (67) | +45.2 (54) |
| | short | any day | +31.5 (92) | −26.1 (56) | +47.5 (61) |
| | long | daily up | +4.9 (62) | +131.1 (59) | −51.8 (15) |
| | short | daily down | +15.0 (19) | — | +71.1 (33) |
| VWAP pullback, trail | long | daily up | +9.4 (67) | +35.9 (56) | −40.5 (14) |
| | short | daily down | +49.2 (20) | — | +81.7 (30) |
| 5-min MA20 pullback (MA8 > 20 > 50) | long | daily up | −14.0 (65) | −15.6 (71) | −35.2 (17) |
| | short | daily down | −22.2 (20) | +580 (1) | +17.8 (36) |
| Break of the 09:30–10:30 high / low (MA20 > MA50) | long | daily up | −38.2 (43) | +43.2 (35) | −81.4 (10) |
| | short | daily down | +22.7 (17) | — | −66.5 (23) |

The full table with both exits and the against-trend rows is in `sndk_regime_out.txt`.

### The book: drive both ways + trend VWAP pullback (`sndk_book.py`)

| Period | Leg | Trades | bps / trade | Won | ≥ +2% | ≥ +5% | ≤ −2% | Sum % |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2025 (Mar–Dec) | drive | 191 | +17.6 | 39% | 22% | 8% | 27% | +33.6 |
| | VWAP trend | 87 | +18.6 | 54% | 17% | 1% | 11% | +16.2 |
| 2026 H1 | drive | 123 | +66.8 | 44% | 29% | 17% | 41% | +82.1 |
| | VWAP trend | 56 | +35.9 | 59% | 18% | 5% | 29% | +20.1 |
| 2026 H2 | drive | 115 | +46.4 | 46% | 34% | 14% | 41% | +53.3 |
| | VWAP trend | 44 | +42.8 | 59% | 27% | 2% | 18% | +18.8 |

By month (sum of trade %, each trade a full slot):

| Month | Drive | VWAP trend | Total | | Month | Drive | VWAP trend | Total |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2025-03 | +8.1 | 0.0 | +8.1 | | 2026-01 | +20.1 | +0.4 | +20.5 |
| 2025-04 | −12.2 | +1.8 | −10.4 | | 2026-02 | −3.7 | −3.2 | −6.8 |
| 2025-05 | −22.8 | −3.1 | −25.9 | | 2026-03 | +24.1 | +9.5 | +33.5 |
| 2025-06 | −16.1 | +0.3 | −15.7 | | 2026-04 | +6.4 | −2.1 | +4.3 |
| 2025-07 | −1.4 | +0.4 | −1.0 | | 2026-05 | +40.1 | +15.4 | +55.5 |
| 2025-08 | +11.6 | −1.5 | +10.1 | | 2026-06 | −4.9 | +0.1 | −4.8 |
| 2025-09 | −8.6 | +3.0 | −5.5 | | 2026-07 | +31.3 | +3.9 | +35.2 |
| 2025-10 | +27.7 | −0.6 | +27.1 | | 2026-08 | +14.6 | −1.0 | +13.6 |
| 2025-11 | +27.0 | +7.5 | +34.5 | | 2026-09 | +7.4 | −2.1 | +5.3 |
| 2025-12 | +20.2 | +8.4 | +28.7 | | 2026-10 | −3.1 | +0.3 | −2.7 |
| | | | | | 2026-11 | +9.7 | +26.9 | +36.6 |
| | | | | | 2026-12 (to 11th) | −6.6 | −9.1 | −15.7 |

13 of 22 months positive; total +224 points; worst drawdown −85 points (Apr–Jun 2025, the months after the listing).

## What this means

- On SNDK the edge is at the open: the first 5-min bar's direction, held through the day. It is a large-move pattern (22–34%
  of trades gain 2% or more, 8–17% gain 5% or more) with a 39–46% win rate and frequent 2% losses. Trading it both ways is
  what makes it hold up when the trend turns; long-only depends on the year.
- Patterns read off the chart after the open (MA pullbacks, breakouts, candle shapes, MA distances) do not repeat from one half-year to the
  next on SNDK; the scan's in-sample winners are the clearest example. The VWAP trend pullback is the one modest exception
  and needs more data before it is trusted.
- The daily MAs help as a direction switch for the pullback, not as a filter on the drive.

## Catching the long up / down waves (asked 2026-12-12, Dec 4 / 8 / 9 / 10 screenshots)

Script `logs/stock_pattern_20261212/wave_catch.py` (outputs `wave_catch_SNDK_out.txt`, `wave_catch_SNDK_big05_out.txt`),
2025-01 to 2026-12-11, both directions, one position at a time, flat at the close, 2 bps round trip.

- **Most long waves start at the open.** Waves of ≥ 0.8 ADR lasting ≥ 30 minutes (close-to-close zigzag, 0.4 ADR reversal):
  0.6 / 0.75 / 0.3 a session (2025 / 26H1 / 26H2), median length over 3 hours, 58–74% start in the first 30 minutes,
  11–19% after 11:00. At ≥ 0.5 ADR: 1.0–1.6 a session, 46–67% start in the first 30 minutes.
- **The opening drive held to the close is the best catcher.** Bps per session:

| Rule | 2025 | 2026 H1 | 2026 H2 |
| --- | --- | --- | --- |
| Drive (first bar's direction, stop past its extreme, hold to the close) | +18.9 | +66.8 | +75.2 |
| Drive, exit on a close back across the 5-min MA20 | +22.8 | +28.6 | +49.7 |
| Drive, exit across the MA50 | +25.5 | +71.1 | +48.9 |
| Drive, give-back trail | +25.7 | +34.8 | +43.4 |
| Drive + reverse when stopped, hold the reversal to the close | +10.7 | +40.5 | +81.7 |
| Drive + reverse, reversal exits across the MA20 | +3.6 | +50.0 | +73.9 |
| 10:00 direction (≥ 0.25 ADR from the open), MA20 exit | +5.9 | −0.4 | +23.3 |
| MA8 × MA20 cross on the VWAP side, MA20 exit (re-entries) | −26.8 | −32.7 | −28.0 |
| Close enters a full MA8 / 20 / 50 stack, MA20 exit | −12.2 | −7.7 | +18.1 |

- **MA exits cut the waves short.** The first pullback in a 3-hour wave usually closes through the 5-min MA20 (Dec 4: out
  at 10:05 for +0.2% of a +3.7% day; Dec 9: out at 09:50). MA cross / stack entries come after the move has started and
  whipsaw in between.
- **Reversing after a stopped drive catches Dec 10 (+5.9%) but loses on average** outside 2026 H2 (the reversal leg alone:
  −8 / −26 / +7 bps a session), the same answer as the drive-fade tests (ticker-tuning Finding 19).
- Screenshot days, drive held to the close: Dec 4 +3.7%, Dec 9 +4.2% (both caught); Dec 8 −1.8% and Dec 10 −2.1% (green
  first bar, then the down wave; missed, and the MA20-cross short only caught +1.1% / +1.8% of them).
- The charts' MAs include pre-market bars; these tests use regular-session bars only.

## Daily wave model as context for the drive (asked 2026-12-12)

Script `logs/stock_pattern_20261212/daily_wave.py` (output `daily_wave_SNDK_out.txt`). SNDK daily bars (regular session,
split back-adjusted) replayed day by day through `alpha_tech_tracker.wave.Wave`, using only what is known at yesterday's
close. Settings: minimum length 3 / 5 / 7 days, bounce 23.6% / 38.2%, minimum move 10% / 15%. Trend = yesterday's close vs
the last completed wave's end (its high or low). Setup tested: the drive both ways held to the close, Apr 2025 – Dec 11 2026,
2 bps.

- **The daily waves are swings, not regimes:** 15–59 waves in 22 months, median 4–9 sessions and 17–28% a wave. A turn is
  confirmed a median 2–5 sessions and 8–13% after the actual high or low.
- **Drive in the daily wave's direction beats drive against it in all 5 settings × 3 periods.** Bps per trade:

| Split | 2025 with / against | 26H1 with / against | 26H2 with / against |
| --- | --- | --- | --- |
| Daily wave, len 3, bounce 23.6%, 10% | +53.9 / −18.5 | +144.3 / −9.4 | +130.7 / +10.4 |
| Daily wave, len 5, bounce 23.6%, 10% | +52.0 / −16.5 | +118.5 / +12.5 | +113.1 / +24.2 |
| Sign of the 10-session return (no wave model) | +52.7 / −27.8 | +117.3 / +21.8 | +116.7 / +31.6 |
| Sign of the 5-session return | +49.8 / −23.9 | +137.8 / +3.5 | +64.9 / +86.5 |

  With − against: +110 bps (t 2.9) for len 3, +87 (t 2.3) for len 5. The wave model is about as good as the 10-session
  return and steadier than the 5-session one; it does not add much beyond "which way has it moved for two weeks".
- **As a filter it saves trades, not P&L.** The against-wave drives roughly break even, so dropping them leaves the per-session
  result about the same (len 3: +27 / +72 / +71 vs +18 / +67 / +75 for every drive) on half the trades. At 10 bps cost
  it helps a little (+23 / +68 / +66 vs +10 / +59 / +67).
- **Trend beginning / end:** with-wave drives are best 0–2 sessions after a confirmed daily turn (+129 bps, 74 trades) and
  fade 11–20 sessions in (+3); against-wave drives lose 3–5 sessions in (−48). The drive both ways does not stop working
  around turns (+89 bps a trade in the 5 sessions after a confirmation vs +46–64 before); it flips with the trend.
- **Daily levels don't help intraday.** As the drive's target (limit at the nearest completed-wave high / low) they are reached
  on only 0–13% of trades and change the result by ±5 bps. When the price touches a daily level, the rest of the day doesn't
  reverse more than at placebo levels 0.5 ADR away (20–35 touches per cell, mixed signs).

### P&L in % with and without the daily wave, vs buy and hold (Apr 1 2025 – Dec 11 2026)

The drive held to the close, full capital per trade, 2 bps; "sum" adds the trade returns, "compounded" reinvests them.

| Book | Trades | 2025 Apr–Dec | 2026 Jan–Jun | 2026 Jul–Dec | Total sum | Total compounded | Max drawdown | Win rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Drive both ways, every day (no daily data) | 423 | +34% | +82% | +87% | +203% | +453% | −57% | 41% |
| Drive only with the daily wave (len 3) | 217 | +51% | +88% | +81% | +220% | +642% | −31% | 47% |
| Drive only with the daily wave (len 5) | 223 | +49% | +75% | +75% | +198% | +496% | −30% | 45% |
| Drive only with the 10-session return | 223 | +56% | +68% | +69% | +193% | +467% | −31% | 46% |
| Drive long only, every day | 218 | +33% | +102% | +46% | +181% | +416% | −29% | 45% |
| Drive long only in daily up waves (len 3) | 134 | +38% | +90% | +39% | +167% | +371% | −16% | 48% |
| **Buy and hold** ($5.95 → $85.53, split-adjusted) | | +399% | +858% | −70% | | **+1,338%** | **−75%** (peak $291.88 on 2026-06-25) | |

- The daily wave filter keeps about the same summed return on half the trades and roughly halves the drawdown (−57% → −31%).
  The higher compounded figure (+642%) comes mostly from 2025 and the len 3 setting; len 5 and the 10-session return land
  near the unfiltered book.
- Every drive book trails buy and hold by 2–3.5×, because the drive is intraday only and SNDK's run was largely overnight.

### Where SNDK's buy-and-hold gain came from: overnight vs intraday

Overnight = previous 16:00 close to the 09:30 open; intraday = open to close (regular session, split-adjusted).

| Period | Buy and hold | Overnight only | Intraday only | Overnight share of the log gain |
| --- | --- | --- | --- | --- |
| 2025 Apr–Dec | +399% | +136% | +111% | 54% |
| 2026 Jan–Jun | +858% | +191% | +230% | 47% |
| 2026 Jul–Dec | −70% | −31% | −57% | (both lost) |
| **All** | **+1,338%** | **+375%** | **+203%** | **58%** |

- 239 gap-ups (average +3.0%) vs 185 gap-downs (average −2.8%); the 38 gaps above +5% alone compound to about +1,900%,
  so a handful of big gaps carry the overnight leg. Largest: +24.3% (2026-11-23, the session after the split, checked
  not to be a data error), +20.2% (2026-01-30), +16.6% (2026-06-25); −13.2% (2026-08-06), −11.7% (2026-06-23).
- In the crash both legs lost, the intraday leg more (−57% vs −31%).
- Within the day the drive both ways (+453%) beat holding long open to close (+203%) by shorting down days. The overnight
  leg (+375%) is untouched by any intraday setup; the overnight hold (ticker-tuning Finding 13) is the setup aimed at it.
  Next: test it on SNDK with the daily wave as its trend gate.

**Reusable script:** `analysis_scripts/drive_daily_wave_check.py TICKER ... --start --end --periods half` runs this whole
test (books, with / against, overnight split) for any ticker; it fetches split-adjusted bars itself. On SNDK 2025-04 – 2026-12
it reproduces the tables above within a few points (buy and hold +1,338%; drive with the daily wave +653% vs +642% here; the
difference is Alpaca's split-adjusted bars and half-day sessions).

### Same test on MU (asked 2026-12-12)

`TICKER=MU daily_wave.py` (2025-04 on) and `START=2020-01-01` (2020 on), `daily_wave_pnl.py MU <pickle>`; outputs
`daily_wave_MU_out.txt`, `daily_wave_MU_2020_out.txt`, `daily_wave_pnl_MU_out.txt`, `daily_wave_pnl_MU_2020_out.txt`.

| Book, compounded % | 2025 Apr–Dec | 2026 Jan–Jun | 2026 Jul–Dec | Apr 2025 – Dec 2026 | Max DD | 2020 – Dec 2026 | Max DD |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Drive both ways, every day | +9% | −15% | +17% | +9% | −37% | −72% | −83% |
| Only with the daily wave (len 3) | +4% | +26% | +14% | +50% | −22% | −36% | −63% |
| Only with the daily wave (len 5) | +3% | +16% | +24% | +47% | −23% | −35% | −63% |
| Only with the 10-session return | +26% | 0% | −16% | +6% | −26% | −57% | −63% |
| Drive long only, every day | +2% | +11% | +7% | +21% | −17% | −46% | −63% |
| Long only in daily up waves (len 3) | +3% | +19% | +4% | +27% | −13% | −17% | −45% |
| Buy and hold | +229% | +303% | −34% | +771% | −51% | +1,307% | −58% |

- **MU's drive has no edge of its own** (it lost every year 2020–2024; +9% over 2025–26), so there is little for a filter to
  keep. MU's daily range was ~3% before 2025, below the ~4.5% the META test pointed to.
- **2025–26: the daily wave helps more than on SNDK.** +50% vs +9% and a −22% vs −37% drawdown; with-wave drives beat
  against-wave ones in all 5 settings in 26H1 and 4 of 5 in 26H2, but only 2 of 5 in 2025. The 10-session return does not
  do this on MU (+6%).
- **2020–2024: with vs against is a coin flip** (with-wave better in 2 of 5 years for len 3). The filter loses less only because
  it trades half as often.
- **Overnight dominates MU even more:** 2020–2026 buy and hold +1,307% = overnight +988% × intraday +29% (90% of the log
  gain overnight); 2025–26 overnight +342%, intraday +97% (69%).

## Caveats

- One ticker, 22 months, one bull run and one crash; the drive's 2025 result is weak (+18 bps) and Apr–Jun 2025 lost 52 points.
- "Sum %" adds trade returns for one full slot per trade; drive and VWAP trades on the same day overlap in time.
- Shorting SNDK assumes it is borrowable; the stop fills at the 5-min close, which on SNDK is often well past the stop.
- The VWAP trend leg came from 4 preset patterns × 3 gates; its three positive periods are 44–87 trades each.

## Next steps

- [ ] Compare the drive-both result with the monitor's current SNDK legs (drive long + QQQ-gated drive short) over 2025–2026
- [ ] Test the VWAP trend pullback on the other monitor tickers (MRNA, APP, AMD, MDB, CRWV, SNPS) before adding it anywhere
