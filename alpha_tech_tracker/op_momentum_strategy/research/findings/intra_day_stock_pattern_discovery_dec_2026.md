# Intraday stock pattern discovery, Dec 2026

Asked 2026-12-17 / 18: is the ticker lifecycle data useful for P&L; do win-rate filters, low-win-rate shorts or open-to-close
longs work; can we catch the intraday up / down waves of SNDK, MRNA, SPOT, CRWV and AMD near their start; what to do
when the first bar fails; does daily consolidation matter; can we tell when to switch filters.
Follow-ups 2026-12-18: do the rules hold on another ticker set and back to 2020; does re-tuning (by time or by daily regime)
help; are the SNDK / CRWV patterns still working; when does the 10:00 gap follow make money (sections 10–13); can the
09:35 drive and the 10:00 gap follow be combined (section 14).
Follow-ups 2026-12-19: does the method find patterns on MRNA (before / after its 2026-08-19 gap) and LLY; can the
open-to-close long on MRNA be improved (section 15).
Follow-up 2026-12-19: APP's intraday moves, a direction model, the opening range, and QQQ's direction as a lead (section 16).
Follow-up 2026-12-25: SPCX's daily and intraday patterns since its 2026-06-12 listing (section 17); ANT since its 2026-11-19
listing (section 18). Follow-up 2026-12-26: VLO in 2026 (section 19); MPC in 2026 (section 20); FTNT (section 21); a fourth slot shared by SPCX, FTNT and MPC
(section 22); DELL, and its swap with CRWD in the book (section 23).
Follow-up 2026-12-31: MP, GS and LABU (sections 24–26); midday entries and the dip in an uptrend (section 27).

Scripts: [`analysis_scripts/intraday_pattern_dec_2026/`](../../analysis_scripts/intraday_pattern_dec_2026/README.md) (wave and
drive studies) and its `winrate_followups/` (lifecycle and win-rate studies); run them from the data folder
`logs/stock_pattern_20261212/` (untracked), which holds the bars and the `*_out.txt` outputs. Each section names its script.

## Summary

- **Ticker lifecycle phases don't predict P&L.** Against the EC2-config win-rate engine replay, no phase or feature separates
  winners from losers (|t| < 1.7), and rules that help in Sep–Dec 2026 reverse in Jan–Sep. The script's top 8 also matches the
  engine's real picks only 62% of the time.
- **Win-rate filters and open-to-close trades on the 19-ticker win-rate pool don't hold up.** Win rate ≥ 70% leaves no trades
  after August; shorting low-win-rate names, buying all 19 or the top 3 at 09:35 all lose after 10 bps round trip in at least
  two of three periods. Before costs, the pool's longs make money, but most of it is 2025 – mid 2026 drift.
- **Intraday waves mostly start in the first 30 minutes** (55–75% of big waves), last about 3.5 hours and are about 1 ADR.
  Entries that wait for a wave to show itself (zigzag reversal, opening-range break, VWAP cross, new high / low, pullback)
  come in 24–65% late and lose in every period.
- **The 09:35 drive (go with the first 5-min bar) is the one entry that works, on SNDK and CRWV.** Chosen on 2026 H1, it stayed
  positive on 2026 H2 and 2025: $10k a ticker made +$20.2k in 2026 (+$9.7k in the unseen Jul–Dec half) and +$5.7k in 2025
  (about 9 months, mostly November), 10 bps round trip.
- **Rescuing a failed drive doesn't work.** Reversing, re-entering, the next breakout, waiting for confirmation, gap filters and a
  recent-results switch all make less. Only skipping tiny first bars (< 0.05 ADR) helps, +$2.5k over three periods, mostly SNDK.
- **Daily consolidation matters for the smaller-range names only.** SNDK / CRWV drives work in consolidation too. For MRNA /
  SPOT / AMD, skipping days when the prior close is within 0.85 ADR of the daily MA20 helps in all three periods; it turns
  MRNA positive in each (+$1.0k / +$7.1k / +$0.8k), AMD to about break-even, SPOT mixed.
- **Picking the filter from recent results doesn't work.** A filter's value-add in one block doesn't predict the next block
  (rank correlation +0.02 to +0.03); walk-forward switching adds about $0 against no filter and trails a fixed per-ticker rule
  by $8k+ in 2026.
- **The money depends on the day type, and its signature is known by 10:00.** About 60% of 2026 sessions are range days;
  the drive makes +$100–360 a trade on trend days and loses on range and reversal days. The day's best trade starts before
  11:00 about 90% of the time but goes the first bar's way only about half the time. Heavy opening volume plus a gap the
  same way marks trend days: following the 09:30–10:00 direction at 10:00 only when both hold made +$71 / +$89 / +$34 a
  trade (26H1 / 26H2 / 2025) against −$18 / −$2 / −$7 every day, and was positive in all three periods on SNDK, CRWV and AMD.
- **The rules don't carry to other stocks or earlier years.** On META / APP / LLY / PLTR / COIN the 10:00 volume + gap follow made
  +$29 / +$4 / −$28 a trade (only COIN positive in all periods). On the 8 tickers with history, the 09:35 drive lost every year
  2020–2024 (−$63k), the 10:00 rule about −$6.7k, and the MRNA MA20 filter failed before 2025. AMD's 10:00 rule is the exception
  (positive 6 of 7 years). 2025–2026 was a favourable period for opening-move trades.
- **Re-tuning doesn't help, by time or by regime.** Each ticker's best rule on its own 26H1 made +$28.9k there, +$0.6k on 26H2 and
  −$10.4k on 2025. Re-tuning by daily regime (same-regime history, pooled, after each regime change, yearly), with fast or slow
  regimes, lost over 2020–2026; a rule's rank doesn't persist year to year within a regime (≈ 0).
- **SNDK / CRWV: the 09:35 drive went flat in the last two months** (Oct 17 – Dec 17: SNDK −$1.3k, CRWV +$0.0k), **but the
  10:00 gap follow kept working**: trade the 09:30–10:00 direction at 10:00 when the gap was > 0.16 ADR the same way. Since
  2025 it made +$18.2k on 279 trades, positive in 19 of 22 months, including the last 3 months (SNDK +$3.6k, CRWV +$2.5k).
  It is better when the first 30 minutes moved > 0.4 ADR the gap's way, on heavy 30-min volume, with the stock and QQQ on the
  trade's side of their MA50 (section 13).
- **The drive and the gap follow combine well on SNDK and CRWV** (section 14). Most 10:00 signals confirm a drive that is still
  open; on the 68 signal days the drive had already been stopped out, it lost −$18.8k and the 10:00 trade made +$5.9k (positive
  in all three periods). One $10k slot that drives at 09:35 and hands over to the 10:00 signal made +$31.4k (drive alone
  +$25.0k, gap follow alone +$18.2k), with every period better and the same largest drop; running both as separate $10k trades
  made +$43.2k. The gain is mostly SNDK (+$21.5k vs +$16.3k); CRWV adds +$1.2k. No sign the edge is fading: in 2026 Q4 the
  drive fell to −$3 a day but the gap follow had its best quarter (+$155 a day, 66% won); no change vs earlier is significant.
  Against buy and hold: SNDK's +1,315% run made holding far better (+$131.5k vs handover +$21.5k, at a −67% drop from the peak);
  on CRWV every plan beat holding, and in 26H2 holding lost on both while every plan made money.
- **MRNA 2026 (section 15): no intraday pattern before or after its +84% gap on 2026-08-19**, and none in 2-week blocks
  (the previous block's best rule lost −$2.9k; hindsight best +$11.3k). What made money was being long during the session
  while the stock trended: buy the open, sell the close made +81% (added-up % of the position) from Aug 21 to Dec 17, all of it
  by Oct 30. It lost in 2020, 2023, 2024 and 2025. Green-first-bar entries, stops, trails and earlier exits didn't improve it;
  buying only gap-up days held up across MRNA's years (positive in 6 of 8 periods vs 4 of 8) but not on SNDK or CRWV
  (it hurt SNDK's 26H2), so it is MRNA-specific. LLY has no intraday edge (2.9%
  daily range; costs dominate); its gains come from holding.
- **APP (section 16): its own patterns don't hold, QQQ's first 30 minutes does.** The 111 rules, the 15- and 30-min opening
  range (all 16 versions lost), the project's M1 rule (−3% from 2021), trend-day, VWAP and relative-strength rules, and a
  walk-forward logistic model (AUC 0.506) found nothing. Trading APP at 10:00 the way QQQ moved since the open made +131%
  (added-up %, 2022 – Dec 2026, positive in 5 of 7 periods), all from the long side (+140%; shorts −8%). At 09:45, trading
  APP's move when QQQ moved the same way made +173% (positive 6 of 7; long only +156%, 7 of 7). Taking that, else the 10:00
  QQQ trade, made +103% in 2026 while APP fell 33% (11 of 12 months up). That combination was picked after seeing the
  results. Both legs lose on other tickers (09:45 long −$5.5 a trade on 50, 10:00 −$16 on 52), so this is APP-only; the 09:45
  long is the version kept, in the ten-ticker book.
- **SPCX since its June 2026 listing (section 17): one paper candidate, red day + gap up.** After a red candle, when the stock opens
  above yesterday's close, buying at 09:35 and selling at 12:00 made +$3.2k on 32 trades (+$100 a trade after 15 bps, 66% won,
  both halves positive) and survived changes of exit, gap size and cost. None of about 3,500 rules beat luck, and this one lost
  −$12 a trade on 52 other tickers, so it is SPCX-only and stays on paper until the Feb 9 2027 report. The small-candle QQQ
  fade (+$4.3k / 39) and the quiet-day fade (+$4.2k / 36, fading) are logged, not traded.

**Recommended (revised 2026-12-18):** paper-trade the drive + 10:00 handover on SNDK and CRWV (sections 13–14), one $10k slot
each, small size, with a stop on the paper book (about −$2k per ticker); a second $10k on days the 10:00 signal agrees with an
open drive is optional. Over Oct–Dec 2026 only the 10:00 leg made money, so if the drive keeps losing, fall back to the gap
follow alone. Drop MRNA; AMD's 10:00 volume + gap follow can run alongside at small size. Measure real 09:35 / 10:00 fills and
short availability before sizing.
- **ANT: buy 09:35, sell the close is the default, on paper** (section 18). +$5.7k on 20 trades since its November listing, positive on both
  the recent and the earlier sessions, because it recovers from its dips. No refinement helps; it loses on 53 other tickers and most other new listings.
  No live money until it has been through a consolidation.
- **VLO: no intraday rule** (section 19). The last three months' rules lost earlier in 2026, switching at the MA20 / MA50 fails, and the best fifth of
  January – June did not last. Not in the book; a small gap down, buy 09:35, is the only one to watch on paper.
- **SPCX, FTNT and MPC share one extra slot, on paper** (section 22): +$7,221 in 2026 on $10k, up every year 2020–26, book drawdown no deeper; better than
  giving that slot to the book's own missed signals (+$1,326). Decide after Feb 9 2027.
- **FTNT: buy a gap down of over 0.25 ADR at 09:35, sell the close, is the default, on paper** (section 21). +$77 a trade in 2026 after 8 bps,
  +$26 over 2020–25, +$14 over 2016–19. It rides FTNT's intraday drift and does not carry over to other stocks.
  Sharing the book's three slots costs money (−$183 in 2026); a buy after 10:30 below the MA20 fits in free slots (+$1,703) but lost in 2016–19.
  Watched on paper beside it: first bar up within 40 sessions of a 200-day retake (21.8).
- **MPC: one dip rule for paper** (section 20). It moves with VLO (correlation 0.89) and picking recent rules fails the same way. Buying a gap down
  at 09:35 after a close below the MA8 and selling 14:00 made +$49 a trade in 2026 and +$22 over 2020–25 after 5 bps; luck not excluded. Its real
  cost is about 5–8 bps, not 15.

## Common settings

| Item | Setting |
| --- | --- |
| Bars | SIP 5-min, regular session, split-adjusted (`sndk_patterns.load`, SNDK 8-for-1 on 2026-11-20) |
| ADR | mean (high − low) of the prior 20 sessions |
| Fills | at 5-min bar closes; stops on a 5-min close past the level, filled at that close |
| Cost | 10 bps round trip (5 a side) unless stated |
| Size | $10k a trade, not compounded, unless stated |
| Periods | find = 2026 Jan–Jun; check = 2026 Jul 1 – Dec 11; holdout = 2025 (sections 1–3 use Sep 11 – Dec 11 as "last 3 months") |

## 1. Ticker lifecycle data vs win-rate engine P&L

Script: `winrate_followups/lifecycle_test.py` (builds `rows_bps5.csv`), `lifecycle_analyze.py`.
P&L source: the EC2-config win-rate engine replay at 5 bps (`logs/winrate_ec2_20261212_211541/bps5`), per ticker per day.
Each selection gets the phase `ticker_lifecycle.py` would have shown before that session.

Last 3 months (Sep 11 – Dec 11, 65 sessions, 520 selections, −$4,961):

| Phase | Selections | P&L | Per selection |
| --- | --- | --- | --- |
| ACTIVE | 27 | +$1,119 | +$41 |
| RE-ACTIVATING | 58 | +$95 | +$2 |
| MATURE CYCLE | 10 | −$61 | −$6 |
| CLIFF EDGE | 8 | −$295 | −$37 |
| QUALITY FADE | 151 | −$2,154 | −$14 |
| HIBERNATING | 266 | −$3,665 | −$14 |

Rules that look good in the last 3 months reverse earlier in 2026:

| Rule | Last 3 months | 2026 Jan 2 – Sep 10 |
| --- | --- | --- |
| Skip QUALITY FADE + CLIFF EDGE | +$2,449 | −$1,366 |
| Keep only ACTIVE | +$6,080 | −$12,151 |
| Skip negative prior-10-session P&L per selection | +$1,871 | −$2,773 |
| Skip engine streak 20+ | +$842 | −$7,109 |

Skipping CLIFF EDGE helps in both (+$295, +$1,735), but −$2,045 of the CLIFF EDGE losses fell in June.

**The script drifts from the engine's selection (62% top-8 overlap):** on SHORT-regime days `WinRateTickerSelector` takes
the bottom 8, the script always the top 8; the engine fetches `lookback + 5` = 25 calendar days (~17 sessions), the script
uses 20 sessions. Half of the engine's picks show as HIBERNATING.

## 2. Win-rate threshold (trade only when win rate ≥ 70%)

Script: `winrate_followups/winrate_threshold.py`.

No pick reached 70% after August (monthly max 60 / 65 / 65 / 55% for Sep–Dec), so the rule means no trades in the last
3 months ($0 vs −$4,961). For the year it removes most of the profit:

| Rule | 2026 P&L (engine replay, 5 bps) |
| --- | --- |
| All picks | +$7,194 |
| Pick's 20-day win rate ≥ 70% | +$2,886 (147 selections, nearly all from May) |
| Same on the engine's ~17-day window | +$947 |
| Trade the day only if some pick is ≥ 70% | +$798 |

Win rate on fired trades stays 28–29%; thresholds don't line up (≥ 60% −$3.1k, ≥ 65% +$3.7k, ≥ 75% +$0.3k). High win
rates occur in broad up-trends (Mar–Jun), so the filter works as a crude bull switch at best.

## 3. Open-to-close trades on the 19-ticker win-rate pool

Scripts: `winrate_followups/open_to_close_by_winrate.py` (writes `short_rows.csv`), `open_to_close_long_variants.py`.
Enter at 09:35 (first bar close), exit at the close; ranking by 20-day EOD win rate on prior sessions.

| $10k a trade, 5 bps a side | 2025 | 2026 Jan–Sep 10 | Sep 11 – Dec 11 |
| --- | --- | --- | --- |
| Short all 19 | −$91,275 | −$53,823 | −$1,294 |
| Short bottom 5 by win rate | −$12,559 | −$4,148 | +$4,220 |
| Long all 19 | −$2,705 | −$11,917 | −$23,406 |
| Long top 3 by win rate | −$4,612 | +$2,346 | −$2,381 |
| Long top 8 by win rate | +$11,477 | +$6,155 | −$10,739 |
| Long top 3, first bar green | +$6,181 | +$3,480 | +$626 |
| Long all 19, first bar green | +$32,214 | +$16,718 | −$19,111 |
| Long bottom 3, first bar green | −$5,222 | −$4,254 | −$3,027 |

Without costs, long all 19 is +$54k over the three periods and top 3 +$10k; break-even cost is about 3 bps a side
(all 19, top 3), 6 (top 8), 12 (top 3 first bar green). Low win rate does mark relative weakness (bottom 5 underperform a
random 5 in 16 of 24 months, about +$26k over two years), but a pool-hedged version pays that back in costs.
"Top 3, first bar green" is the best of ~40 variants and its neighbours (top 2, top 5) lose in the last 3 months.

## 4. Intraday range and waves: SNDK, MRNA, SPOT, CRWV, AMD

Script: `wave_swing.py` (output `wave_swing_out.txt`, `wave_swing_rules.csv`). Waves: zigzag on 5-min closes,
reversal 0.4 ADR; big wave ≥ 0.8 ADR and ≥ 30 min.

2026:

| | Daily range | Big waves / day | Avg big wave | Start 09:30–10:00 | 10:00–11:00 | 11:00–13:00 |
| --- | --- | --- | --- | --- | --- | --- |
| SNDK | 8.0% | 0.53 | +7.9%, 3.5 h | 62% | 22% | 13% |
| CRWV | 7.6% | 0.46 | +8.0%, 3.4 h | 71% | 18% | 8% |
| MRNA | 7.4% | 0.54 | +7.5%, 3.1 h | 55% | 16% | 20% |
| AMD | 5.1% | 0.54 | +5.3%, 3.6 h | 67% | 19% | 12% |
| SPOT | 3.8% | 0.43 | +4.0%, 3.8 h | 75% | 17% | 5% |

Median big wave 1.03 ADR (25th–90th percentile 0.9–1.64). Total zigzag movement is only 1.2–1.65 ADR a day: a typical day
is one move from the open plus noise.

79 rules (10 entries × 8 exits, both directions), pooled across the 5 tickers, P&L per session in bps:

| Entry | How far into the wave | 26H1 find | 26H2 check | 2025 |
| --- | --- | --- | --- | --- |
| 09:35 drive, stop 0.3 ADR, exit at close | 0% | +4 | +20 | +7 |
| Zigzag reversal 0.3 ADR | 34% | −12 | −16 | −17 |
| Opening range (15 min) break | 45% | −9 | +1 | −10 |
| Pullback in the day's trend | 47% | −12 | −5 | −9 |
| New day high / low after 10:30 | 64% | −19 | −10 | −12 |
| VWAP cross | 33% | −53 | −9 | −36 |

Confirmation costs a slice at entry and the exit gives a similar slice back; with ~1 ADR waves nothing is left. Rank
correlation of the 79 rules between find and check is 0.28.

Best rule per ticker on 26H1 and what it did later (bps per session):

| Ticker | Best on 26H1 | Find | Check | 2025 | Check rank / 79 |
| --- | --- | --- | --- | --- | --- |
| SNDK | drive, exit at close | +67 | +46 | +17 | 2 |
| CRWV | drive, 0.4 ADR trail | +18 | +38 | +14 | 4 |
| MRNA | zigzag 0.2, 0.25 trail | +26 | −85 | −55 | 75 |
| SPOT | pullback, stop and reverse | +1 | −1 | −6 | 10 |
| AMD | 30-min range break, 0.4 trail | +10 | −6 | −15 | 23 |

This repeats the 2026-12-12 SNDK finding (`sndk_5min_patterns_2025_2026.md`); CRWV is new and rests on ~1.7 years.

## 5. SNDK + CRWV drive book P&L

Script: `drive_book_pnl.py` (output `drive_book_pnl_out.txt`). SNDK: drive, stop 0.3 ADR, exit at close.
CRWV: drive, stop 0.3 ADR, 0.4 ADR trailing exit. $10k each.

| Month | 2026 SNDK | 2026 CRWV | 2026 both | 2025 both |
| --- | --- | --- | --- | --- |
| Jan | +$2,010 | −$641 | +$1,369 | — |
| Feb | −$368 | +$336 | −$32 | — |
| Mar | +$2,406 | −$487 | +$1,919 | +$806 |
| Apr | +$637 | +$1,380 | +$2,017 | −$2,002 |
| May | +$4,010 | −$73 | +$3,937 | +$107 |
| Jun | −$485 | +$1,722 | +$1,237 | −$2,246 |
| Jul | +$3,131 | +$2,710 | +$5,841 | +$1,467 |
| Aug | +$1,455 | +$939 | +$2,394 | +$162 |
| Sep | +$742 | +$196 | +$938 | −$1,347 |
| Oct | −$307 | −$652 | −$959 | +$986 |
| Nov | +$971 | −$26 | +$945 | +$5,770 |
| Dec | −$658 | +$1,225 | +$567 | +$2,029 |
| **Total** | **+$13,545** | **+$6,628** | **+$20,173** | **+$5,731** |

| | 2026 | 2025 (SNDK from Mar 24, CRWV from Apr 29) |
| --- | --- | --- |
| Jan–Jun / Jul–Dec | +$10,448 / +$9,726 | — |
| Largest drop from peak (both) | −$4,154 | −$7,162 |
| Win rate SNDK / CRWV | 45% / 43% | 39% / 40% |
| $10k compounded SNDK / CRWV | $31.5k / $16.9k | $12.4k / $11.2k |
| At 0 bps SNDK / CRWV | +$15.9k / +$9.0k | +$5.3k / +$4.1k |
| At 20 bps SNDK / CRWV | +$11.2k / +$4.3k | +$1.4k / +$0.7k |

2025 was flat through October (−$0.1k) and made its year in Nov–Dec. About half the trades are shorts.

## 6. When the first bar fails: fallbacks and entry variants

Script: `drive_fallback.py` (output `drive_fallback_out.txt`). SNDK + CRWV combined:

| Change | 26H1 find | 26H2 check | 2025 | Total | vs base |
| --- | --- | --- | --- | --- | --- |
| Base (09:35 drive) | +$10,448 | +$9,726 | +$5,731 | +$25,904 | — |
| After the stop: reverse | +$6,496 | +$11,429 | +$1,207 | +$19,133 | −$6.8k |
| After the stop: re-enter on a new extreme | +$9,004 | +$9,112 | +$4,848 | +$22,965 | −$2.9k |
| After the stop: next breakout either side | +$5,589 | +$10,173 | +$4,582 | +$20,344 | −$5.6k |
| 2-bar confirm, enter 09:40 | +$3,108 | +$5,083 | +$6,214 | +$14,404 | −$11.5k |
| 2nd bar decides, 09:40 | +$6,986 | +$5,821 | −$133 | +$12,675 | −$13.2k |
| 15-min direction, 09:45 | +$6,390 | +$2,694 | +$2,913 | +$11,997 | −$13.9k |
| First bar agrees with gap | +$5,179 | +$5,227 | −$521 | +$9,884 | −$16.0k |
| First bar against gap | +$5,269 | +$4,498 | +$6,574 | +$16,342 | −$9.6k |
| **Skip first bar < 0.05 ADR** | **+$10,490** | **+$11,509** | **+$6,426** | **+$28,426** | **+$2.5k** |
| Skip first bar < 0.10 ADR | +$12,576 | +$9,061 | +$377 | +$22,014 | −$3.9k |
| Last 20 sessions losing: skip | +$7,878 | +$4,310 | +$7,592 | +$19,779 | −$6.1k |
| Last 20 sessions losing: reverse | +$3,664 | +$2,412 | +$516 | +$6,592 | −$19.3k |

A failed drive mostly means a two-sided day; a second trade loses too. The < 0.05 ADR skip helps SNDK in all three
periods (+$0.5k / +$1.7k / +$1.4k), CRWV not (−$0.4k / +$0.1k / −$0.7k). None of the variants makes MRNA, SPOT or AMD
reliably positive.

## 7. Daily consolidation

Script: `drive_consolidation.py` (output `drive_consolidation_out.txt`). Ten measures on daily bars, each known before
the open; "consolidation" = the sideways third, cut points from 26H1 pooled over the five tickers:
efficiency ratio (10d) ≤ 0.20, choppiness (14d) ≥ 50.3, 10-day box ≤ 3.31 ADR, ADR5/ADR20 ≤ 0.94,
|close − MA20| ≤ 0.85 ADR, |MA20 5-day slope| ≤ 0.37 ADR, std20 ≤ 1.08 ADR, NR7, inside day, and a 2-of-3 vote
(efficiency, choppiness, box).

**SNDK + CRWV:** no measure marks worse drive days in all three periods. Skipping consolidation days costs $2.5k–16k
over the three periods, fading the first bar on them $8k–31k, trading only a 10-day box break +$0.6k (worse in 2 of 3).
The drive pays even close to the MA ($ a trade within 0.5 ADR of MA20: +17 / +26 / +14).

**MRNA + SPOT + AMD:** consolidation hurts. Drive $ a trade by prior close's distance from the daily MA20:

| Distance (ADR) | 26H1 find | 26H2 check | 2025 |
| --- | --- | --- | --- |
| 0–0.5 | −59 | −42 | −19 |
| 0.5–0.85 | −41 | −46 | −41 |
| 0.85–1.5 | +21 | +31 | +16 |
| 1.5–2.5 | −6 | +35 | +24 |

Skipping days within 0.85 ADR (best of 20 measure × action combinations on 26H1) is better in all three periods
(+$6.2k / +$5.2k / +$7.6k pooled); efficiency ratio, box width, Bollinger width, ADR contraction and the vote point the
same way, weaker. By ticker, trading only far from MA20:

| | 26H1 find | 26H2 check | 2025 | Days traded |
| --- | --- | --- | --- | --- |
| MRNA all → far only | −$1,448 → +$1,036 | +$3,191 → +$7,069 | −$3,887 → +$752 | 59% |
| AMD all → far only | −$3,077 → −$479 | −$1,803 → +$299 | −$1,106 → +$447 | 69% |
| SPOT all → far only | −$1,050 → +$319 | −$983 → −$1,732 | +$3,652 → +$5,043 | 62% |

Reading: a stock sitting on its MA20 is balanced and its first-bar move tends to reverse intraday; SNDK and CRWV (7–8%
daily range) produce rideable moves even on quiet days, the 4–7% names need a stretched daily chart.

## 8. Switching filters over time

Script: `drive_filter_switch.py` (output `drive_filter_switch_out.txt`). Per ticker, every R sessions pick the best of
11 choices (no filter, or skip one consolidation measure) by trailing L-session P&L; score it on the next R sessions.
All 5 tickers, 2026:

| Lookback L | Re-pick every 5 | Re-pick every 20 |
| --- | --- | --- |
| 20 | +$11.6k | +$13.0k |
| 40 | +$10.9k | +$15.3k |
| 60 | +$15.6k | +$18.3k |
| 120 | +$16.8k | +$15.1k |
| No filter | +$15.0k | |
| Fixed per-ticker rule (none for SNDK / CRWV, MA20 distance for the rest) | +$26.5k | |

The fixed rule's cut point came from 26H1; on Jul–Dec alone it is +$15.4k vs +$10.1k for no filter.
A filter's value-add in one block doesn't predict the next: rank correlation +0.03 / +0.02 / +0.02 for 20 / 40 / 60-session
blocks, sign repeats 48–54%. The 60-session switcher changed its pick almost every month. Same result as
`single_stock_pattern_following_2020_2026.md` and `short_window_pattern_rotation_2026.md`: per-ticker recent performance
doesn't persist.

Proposed instead: choose the rule by the stock's character (daily range) and keep it; use a wide sleeve drawdown limit
as the only pause. Whether daily range decides which rule fits needs a test on the broad 5-min cache (177 stocks), not 5 names.

## 9. Day types and early trend-day signs

Scripts: `day_type_discovery.py` (output `day_type_discovery_out.txt`, data `day_type_discovery.pkl`), `day_type_score.py`
(output `day_type_score_out.txt`). Same five tickers; trades held to the close with a 0.3 ADR stop, 10 bps round trip,
$10k a trade (CRWV exits at the close here, not the trail, so its drive totals differ from sections 5–8).

**Day types (hindsight).** Trend up / down: |close − open| ≥ 0.5 × the day's range and the close in the outer 25% of the range
on that side. Reversal: the first hour moved ≥ 0.4 ADR one way and the close is on the other side of the open. Range: the rest.

2026:

| | Range | Trend up | Trend down | Reversal | Drive $ a trade: trend up / down | Range | Reversal |
| --- | --- | --- | --- | --- | --- | --- | --- |
| SNDK | 60% | 22% | 16% | 3% | +$342 / +$210 | −$76 | −$254 |
| CRWV | 62% | 14% | 21% | 3% | +$239 / +$252 | −$89 | −$215 |
| MRNA | 64% | 18% | 15% | 4% | +$360 / +$162 | −$116 | −$174 |
| AMD | 57% | 22% | 18% | 3% | +$48 / +$47 | −$58 | −$194 |
| SPOT | 63% | 18% | 17% | 2% | +$104 / +$105 | −$68 | −$110 |

**The day's best single trade (hindsight, one entry and one exit on 5-min closes), 2026:**

| | Median size | Starts in the first 30 min | Starts before 11:00 | Same way as the first bar | Same way as 09:30–10:00 |
| --- | --- | --- | --- | --- | --- |
| SNDK | 0.75 ADR, 6.0% | 71% | 93% | 56% | 66% |
| CRWV | 0.74 ADR, 5.5% | 70% | 91% | 54% | 62% |
| MRNA | 0.75 ADR, 4.7% | 69% | 86% | 47% | 57% |
| AMD | 0.77 ADR, 3.6% | 71% | 91% | 51% | 58% |
| SPOT | 0.73 ADR, 2.7% | 69% | 91% | 54% | 62% |

Timing is not the problem; direction and day type are. An opening trade wins on trend days and pays back on range days.

**Early features.** 20 features, each split into terciles cut on 26H1 pooled over the tickers (60 buckets over three trades:
09:35 drive, 10:00 follow the 09:30–10:00 move, 10:00 fade it). Direction-aligned features are measured in the trade's
direction (positive = with the trade). Buckets positive in all three periods with ≥ 25 trades each:

| Trade | Feature (cut from 26H1) | $ a trade 26H1 / 26H2 / 2025 | Trade every day |
| --- | --- | --- | --- |
| 09:35 drive | first-bar volume > 1.04 × 20-session average | +38 / +59 / +18 | +4 / +21 / +6 |
| 09:35 drive | gap with the first bar > 0.18 ADR | +23 / +56 / +15 | |
| 09:35 drive | prior close > 0.76 ADR from daily MA20, first bar's side | +24 / +48 / +24 | |
| 09:35 drive | 10-day return with the first bar > 0.97 ADR | +4 / +36 / +26 | |
| 10:00 follow | 09:30–10:00 volume > 1.02 × 20-session average | +16 / +16 / +15 | −18 / −2 / −7 |
| 10:00 follow | gap with the 30-min direction > 0.16 ADR | +16 / +75 / +1 | |

Fading the 09:30–10:00 move loses in nearly every bucket. First-bar size, the 30-min range and where the 10:00 close sits in
it don't sort results consistently.

**Combined scores (fixed in advance from the buckets above, no further tuning):**

| Score | Days kept | Trend day the trade's way | $ a trade 26H1 / 26H2 / 2025 | Total 26H1 / 26H2 / 2025 |
| --- | --- | --- | --- | --- |
| 10:00 follow, every day | all | | −$18 / −$2 / −$7 | −$11.1k / −$1.1k / −$7.9k |
| 10:00 follow, neither volume nor gap | ~50% | 26% / 31% / 26% | −$39 / −$34 / −$13 | |
| **10:00 follow, volume and gap both** | ~15% | 36% / 40% / 34% | **+$71 / +$89 / +$34** | **+$6.1k / +$8.7k / +$5.5k** |
| 09:35 drive, every day | all | | | +$2.4k / +$11.8k / +$6.3k |
| 09:35 drive, ≥ 2 of 3 (gap, MA20 stretch, first-bar volume) | ~35% | | | +$7.1k / +$10.2k / +$7.2k |
| 09:35 drive, all 3 | ~8% | 35% / 26% / 38% | +$150 / +$200 / +$59 | 46 / 35 / 71 trades |

10:00 volume + gap follow by ticker:

| | 26H1 find | 26H2 check | 2025 |
| --- | --- | --- | --- |
| SNDK | +$3,591 | +$4,403 | +$1,620 |
| CRWV | +$497 | +$1,282 | +$4,140 |
| AMD | +$1,336 | +$692 | +$2,265 |
| SPOT | +$373 | −$95 | +$600 |
| MRNA | +$317 | +$2,460 | −$3,089 |

How clean the selection is: for the 10:00 follow, volume and gap were the top two of seven features ranked on 26H1 alone, so
its 26H2 and 2025 results are an honest check. The 09:35 drive score used all three periods to see which buckets held, so
it is weaker evidence; on 26H1 alone the top picks would have been first-bar volume, an against-the-trade prior day and the
gap / MA20 stretch.

Reading: about 60% of days give an opening trade nothing; the edge is in trading only the days that look like trend days:
heavy volume, a gap the same way, the daily chart already stretched that way. Trend-day share only rises from about 26–31% to
34–40% on the filtered days, so part of the gain is bigger moves on high-volume days. The filter gives AMD its first rule
positive in all three periods; MRNA fails it in 2025 and stays on the MA20-distance filter (section 7).

## 10. Second ticker set: META, APP, LLY, PLTR, COIN

Same scripts with `TAG=_set2` (outputs `day_type_discovery_set2_out.txt`, `day_type_score_set2_out.txt`); section 9's cut points
unchanged, so this is out of sample.

The day-type picture repeats: 57–67% range days, the drive makes +$37 to +$232 a trade on trend days and loses −$46 to −$82 on
range days, the day's best trade starts before 11:00 86–94% of the time and goes the first bar's way 47–50%.

| $ a trade (new set) | 26H1 | 26H2 | 2025 |
| --- | --- | --- | --- |
| 10:00 follow, every day | +$7 | −$73 | −$39 |
| 10:00 follow, volume + gap | +$29 | +$4 | −$28 |
| 09:35 drive every day (total) | −$2.0k | −$5.3k | −$5.5k |
| 09:35 drive, ≥ 2 trend-day signs (total) | +$0.7k | +$1.1k | +$5.8k (COIN +$5.9k) |

Only COIN's 10:00 volume + gap follow was positive in all three periods (+$1.3k / +$1.2k / +$1.5k). Daily range: APP / COIN 5.8%,
PLTR 4.4%, LLY / META 2.9%, against 4–8% for the first set.

## 11. Re-tuning: per ticker, by time and by daily regime

Scripts: `day_type_retune.py` (output `day_type_retune_out.txt`), `day_type_regime_retune.py` (`PKL`, `REGIME=fast|slow`,
`WF_START`; outputs `day_type_regime_retune_out.txt`, `day_type_regime_retune_2020_{fast,slow}_out.txt`). 63 candidate rules
per ticker (3 trades × every day + 20 features × 3 terciles).

**One-time per-ticker re-tune** (10 tickers): best rule on the ticker's own 26H1 → +$28,932 there, +$638 on 26H2, −$10,374 on
2025, against the plain drive's +$472 / +$6,459 / +$768. The pick's 26H2 rank was 2–3 for SNDK / PLTR and 20–63 of 63 for the
rest; rank correlation 26H1 → 26H2 averaged +0.13 (SNDK +0.64, CRWV +0.37, the rest ≈ 0). Monthly rolling re-tunes on the last
60 / 125 sessions made −$2.1k / +$5.9k over 2025-07 – 2026-12 against +$13.1k for the drive; the pick changed in 61% of months.

**Regime-based re-tune.** Daily regime from the prior close. Fast: up = close > MA50, MA20 > MA50, MA20 rising; down = mirror;
consolidation = 20-session efficiency ratio < 0.2; else transition; change confirmed after 3 sessions (median spell 9–11
sessions). Slow: MA50 / MA200 and a 60-session efficiency ratio < 0.15, confirmed after 5 sessions (median spell 23–49).
Walk-forward Jul 2020 – Dec 2026, 10 tickers where listed:

| Scheme | Fast regime | Slow regime |
| --- | --- | --- |
| 09:35 drive every day | −$59.5k | −$54.2k |
| Best rule on the last 125 sessions, monthly | −$26.0k | −$20.9k |
| A. Ticker's past sessions in today's regime | −$73.4k | −$38.1k |
| B. All tickers' past sessions in today's regime | −$48.8k | −$13.8k |
| C. Ticker's sessions since its last regime change | −$9.0k | −$21.9k |
| E. Per regime, pooled over all prior years, re-picked yearly | −$47.2k | −$26.8k |
| D. Per regime, picked on 26H1 (in sample there) | −$5.9k | +$0.3k |

No scheme was positive in more than 3 of 7 years. Rank correlation of the 63 rules from one year to the next, pooled over
tickers: +0.18 (all days), and within a regime +0.12 / −0.01 / −0.01 / +0.03 (fast up / down / consolidation / transition),
+0.08 / +0.14 / +0.07 / +0.21 (slow). The yearly per-regime pick flips between drive, follow and fade almost every year.
Over 2025-07 – 2026-12 only, the regime-aware schemes B and C lost less than the time-only re-tune (+$2.1k / +$2.5k vs −$4.5k)
but trailed the plain drive (+$11.8k), and mostly by trading less.

## 12. The rules back to 2020

Data: `day_type_discovery_2020.pkl` (`START=2020-01-01`); table in `day_type_rules_by_year_out.txt`. SNDK and CRWV start in 2025;
APP / COIN mid-2021, PLTR late 2020. $ total, 10 tickers where listed:

| | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 09:35 drive every day | −$6.1k | −$10.0k | −$5.6k | −$18.7k | −$22.8k | +$0.8k | +$6.9k |
| 10:00 follow, volume + gap | +$1.6k | −$2.4k | −$5.9k | +$2.7k | −$2.7k | +$0.0k | +$18.4k |
| 09:35 drive, ≥ 2 trend-day signs | −$0.2k | +$0.7k | +$3.0k | −$5.6k | −$3.7k | +$13.1k | +$19.1k |
| MRNA / SPOT / AMD drive far from MA20 | −$6.0k | −$5.5k | −$9.9k | −$2.7k | −$5.2k | +$6.2k | +$6.5k |

AMD's 10:00 volume + gap follow: −$1.3k, +$1.1k, +$1.4k, +$0.7k, +$1.0k, +$2.3k, +$2.0k (2020–2026, +$7.2k). Everything else that
looked good on 2025–2026 loses in most earlier years.

## 13. SNDK and CRWV playbook

Scripts: `drive_recent_check.py` (fresh SIP bars to a given end date, output `drive_recent_check_out.txt`, trades
`drive_recent_check.csv`), `recent_patterns.py` (108 rules over the last 3 months, `recent_patterns_out.txt`),
`gap_follow_when.py` (`gap_follow_when_out.txt`, `gap_follow_when_2020_check_out.txt`). Fresh bars through 2026-12-17 match the
packed bars exactly where they overlap; SNDK's 8-for-1 split on 2026-11-20 is back-adjusted.

### The 09:35 drive has gone flat

Oct 17 – Dec 17 (43 sessions each):

| | SNDK drive, exit at close | CRWV drive, 0.4 ADR trail |
| --- | --- | --- |
| P&L | −$1,274 | +$20 |
| Won / stopped out | 35% / 56% (Jan–Sep 45% won) | 47% / 28% |
| Avg win / loss | +$465 / −$295 | +$290 / −$251 |
| Largest drop from peak | −$2,631 | −$2,217 |
| Avg daily range | 9.2% | 10.4% |
| Jan–Sep pace | +$1.5k a month | +$0.7k a month |

About 1.6 standard deviations below the 2026 pace: unusual but within bad luck, like 2025's Apr–Sep flat patch (−$5k). The
stocks got more volatile but choppier; the first-bar move fails on more days and longs and shorts lose about equally.

### Searching the last 3 months doesn't find new patterns

108 rules per ticker (section 4's 79, opening-move filters, time-of-day entries at 10:30 / 12:00 / 14:00 / 15:00 with or against
the day, gap-fill fade). Find = Sep 17 – Oct 31, check = Nov 1 – Dec 17, pre = Jun 1 – Sep 16:

| | SNDK | CRWV |
| --- | --- | --- |
| Top 10 rules by the find half → check-half total | −$2,564 | −$7,579 |
| Rank correlation find → check | 0.00 | −0.18 |
| Rules positive in all three periods | 9 of 108 | 12 of 108 (≈ chance) |

The best recent rules (VWAP crosses on SNDK, zigzag entries on CRWV) lost over 2025–2026 as a whole.

### The pattern that kept working: 10:00 gap follow

**Rule.** Gap = (open − prior close) ÷ ADR. At the 10:00 bar close, if the 09:30–10:00 move goes the gap's way and the gap is
> 0.16 ADR, enter in that direction. Stop 0.3 ADR on a 5-min close, otherwise exit at the close. About one session in three.
This rule was set in section 9 (26H1, first ticker set) before the windows below.

| $10k a trade, 10 bps RT | Jun 1 – Sep 16 | Sep 17 – Oct 31 | Nov 1 – Dec 17 | Last 3 months |
| --- | --- | --- | --- | --- |
| SNDK | +$3,228 | +$841 | +$2,765 | +$3,606 (24 trades, 58% won; +$2,579 without the best trade) |
| CRWV | −$129 | +$580 | +$1,906 | +$2,486 (20 trades, 65% won; +$1,714 without the best) |
| Both, also 30-min volume above average | +$2,798 | +$1,003 | +$1,687 | +$2,690 |

**Since 2025** (SNDK from 2025-03-24, CRWV from 2025-04-29, to 2026-12-17): SNDK +$1,536 (52 trades) in 2025 and +$12,168 (90) in
2026; CRWV +$1,829 (53) and +$2,670 (84). Both together, by month:

| | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2025 | | | +$450 | +$1,318 | +$1,697 | +$671 | −$1,655 | +$1,734 | +$79 | −$995 | −$589 | +$655 |
| 2026 | +$1,998 | +$242 | +$879 | +$2,127 | +$401 | +$912 | +$1,671 | +$165 | +$553 | +$1,218 | +$4,004 | +$668 |
| QQQ 2026 | +1% | −3% | −5% | +14% | +10% | −1% | −5% | +2% | +4% | −7% | −3% | 0% |

19 of 22 months positive. It made money in falling markets (Oct 2026, QQQ −7%: +$1.2k; Nov, −3%: +$4.0k). SNDK made money every
month of 2026; CRWV in about half.

### When it works best

Conditions known at 10:00. A condition is listed if it beat the average in 2025 and in 2026, on SNDK + CRWV and on the 10-ticker
pool. $ a trade:

| Condition | SNDK + CRWV 2025 / 2026 | 10 tickers 2025 / 2026 |
| --- | --- | --- |
| All gap-agree days | +$32 / +$85 | −$11 / +$28 |
| First 30 min moved > 0.4 ADR the gap's way | +$137 / +$151 | +$15 / +$55 |
| First 30 min moved < 0.2 ADR | −$39 / +$26 | −$33 / +$5 |
| 30-min volume > 1.5 × 20-session average | +$175 / +$132 | +$5 / +$69 |
| 30-min volume below average | −$51 / +$62 | −$22 / +$9 |
| Stock on the trade's side of its MA50 | +$45 / +$106 | −$9 / +$29 |
| QQQ on the trade's side of its MA50 (long above, short below) | +$81 / +$124 | −$2 / +$39 |
| Gap 0.16–0.4 ADR | −$95 / +$55 | −$21 / +$25 |
| Gap 0.4–0.8 ADR | +$133 / +$106 | +$10 / +$17 |

No help from: QQQ gapping or moving the same way that morning, high vs low volatility, the prior day's direction, long vs short
(both work), or the rule's own last 5 trades (no momentum to time it with). Friday also passed the test, but with five weekdays
tried that is likely chance.

**Out of sample, 2020–2024, 8 older tickers:** all gap-agree days −$12,773; first 30 min > 0.4 ADR +$385 (break-even); 30-min
volume > 1.5× −$3,482; both −$1,466. The conditions cut losses but don't make the rule profitable on ordinary stocks in
ordinary years. Best older names under the 30-min filter: AMD +$5,243, COIN +$2,591.

### How to trade it

1. **Only on SNDK and CRWV**, only on gap days (gap > 0.16 ADR), only in the gap's direction once 09:30–10:00 confirms it.
2. **Main go signal:** the first 30 minutes moved > 0.4 ADR the gap's way. Extra confirmation: 30-min volume > 1.5× its average,
   and the stock and QQQ on the trade's side of their 50-day MAs.
3. **Skip** small gaps (0.16–0.4 ADR) with a weak (< 0.2 ADR) or quiet (below-average volume) first 30 minutes.
4. Enter at the 10:00 close; stop 0.3 ADR on a 5-min close; otherwise exit at the close. No re-entry, no reversal (section 6).
5. **Watch the stock, not the calendar:** the edge comes from SNDK and CRWV being very volatile, strongly trending names (daily
   range 8–10%). If their range shrinks toward ordinary levels (< 5%), expect the rule to fade as it does on the older tickers.
6. Paper-trade first; stop the test if a ticker's paper book falls about $2k.
7. **Run it with the 09:35 drive as a handover** (section 14): drive at 09:35; at 10:00 on a signal keep a drive going the same
   way, flip one going the other way, or take the 10:00 trade if the drive was already stopped out.

Reading: the gap follow works when the gap has real follow-through behind it: the first half hour keeps pushing the gap's way
on heavy volume, with the stock and the market already trending that way. Waiting to 10:00 skips the choppy first half hour
that has been stopping out the 09:35 drive. The evidence is under two years on two stocks, with 20–24 trades per ticker per
3 months.

## 14. Combining the 09:35 drive and the 10:00 gap follow (SNDK, CRWV)

Script: `drive_gap_combo.py [END]` (outputs `drive_gap_combo_out.txt`, `drive_gap_combo_10am_out.txt`,
`drive_gap_combo_monthly_out.txt`, trades `drive_gap_combo.pkl`). Fresh SIP 5-min bars, 2025-03-24 (CRWV 2025-04-29) to
2026-12-17, SNDK split-adjusted; $10k a trade, 10 bps round trip per trade, not compounded. Both rules unchanged: drive = first
bar's direction at the 09:35 close, stop 0.3 ADR, SNDK exit at the close, CRWV 0.4 ADR trail; gap follow = section 13. Alone they
reproduce the earlier totals (drive +$25.0k, gap follow +$18.2k).

**Where the 10:00 signal lands against the drive** (both tickers):

| Drive at 10:00 | Days | Drive held | Drive closed at 10:00 | 10:00 gap trade |
| --- | --- | --- | --- | --- |
| Already out (stopped / trailed) | 68 | −$18.8k | — | **+$5.9k** (2025 +2.2k, 26H1 +1.9k, 26H2 +1.8k) |
| Open, same way as the signal | 187 | +$39.4k | +$25.4k | +$12.6k |
| Open, the other way | 24 | −$4.3k | −$3.5k | −$0.3k |
| No signal | 569 | +$8.8k | — | — |

The rules rarely disagree. Most signal days confirm a drive that is working, and on the days the drive was stopped out the
10:00 signal often catches the real move.

**Plans, both tickers:**

| Plan | Trades | Total | 2025 | 26H1 | 26H2 | Last 3 months | Months up | Largest drop |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Drive alone | 845 | +$25.0k | +5.7k | +10.4k | +8.8k | −$0.1k | 16/22 | −$7.2k |
| Gap follow alone | 279 | +$18.2k | +3.4k | +6.6k | +8.3k | +$6.1k | 19/22 | −$3.3k |
| Gap follow, 30-min move > 0.4 ADR only | 95 | +$13.9k | +4.7k | +4.9k | +4.4k | +$2.8k | 18/22 | −$1.2k |
| **Two $10k trades** (drive, and the gap trade even with the drive open) | 1,124 | **+$43.2k** | +9.1k | +17.0k | +17.1k | +$6.0k | 17/22 | −$6.9k |
| **Handover**: one $10k slot; drive at 09:35, at 10:00 on a signal keep the drive if it goes the same way, flip if it goes the other way, take the gap trade if the drive is out | 937 | **+$31.4k** | +8.1k | +12.2k | +11.1k | +$1.4k | 17/22 | −$7.1k |
| Handover, gap leg only when the 30-min move > 0.4 ADR | 861 | +$27.0k | +7.5k | +10.7k | +8.8k | −$0.1k | 15/22 | −$7.2k |
| Handover, and close the drive at 10:00 when the 30-min move is against it | 937 | +$30.1k | +6.3k | +11.9k | +11.9k | +$2.2k | 16/22 | −$6.7k |
| Drive to 10:00, kept only if the signal agrees (else closed at 10:00), then handover | — | +$33.6k | +8.5k | +11.8k | +13.2k | +$4.7k | 17/22 | −$4.4k |
| Skip the drive on gap days (> 0.16 ADR), gap trade at 10:00 | 526 | +$16.4k | +1.4k | +6.2k | +8.8k | +$6.1k | 17/22 | −$6.1k |
| Drive only when the first bar goes the gap's way or the gap is small, else wait for 10:00 | 610 | +$17.3k | +1.9k | +7.8k | +7.7k | +$2.6k | 15/22 | −$7.0k |

- **The handover is a safe upgrade for one slot:** +$6.4k over the drive, better in every period, with the same largest drop.
- **Two trades makes the most** and held up in the recent slump, but it needs up to $20k a ticker on agreeing days.
- **The 10:00-cut plan was chosen after seeing the table.** On days with no signal, closing an open drive at 10:00 against
  holding it flips sign by period: SNDK +$1.3k / +$0.1k / −$1.2k, CRWV −$0.8k / −$0.5k / +$3.3k for 2025 / 26H1 / 26H2. Treat
  its extra gain as luck.
- **Skipping the drive on gap days loses:** those are its best days, when the first bar already goes the gap's way.

**Per ticker:**

| | Drive | Gap follow | Handover | Two trades | Handover months up | Two trades months up |
| --- | --- | --- | --- | --- | --- | --- |
| SNDK | +$16,297 (dd −$7.8k) | +$13,704 (dd −$2.4k) | +$21,451 (dd −$7.7k) | +$30,003 (dd −$9.9k) | 15/22 | 16/22 |
| CRWV | +$8,709 (dd −$4.1k) | +$4,500 (dd −$3.2k) | +$9,949 (dd −$4.3k) | +$13,207 (dd −$6.4k) | 10/21 | 14/21 |

**By month ($):**

| Month | SNDK drive | SNDK gap | SNDK handover | SNDK two trades | CRWV drive | CRWV gap | CRWV handover | CRWV two trades |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2025-03 | +806 | +450 | +806 | +1,255 | | | | |
| 2025-04 | −1,215 | +1,653 | −1,541 | +437 | −787 | −335 | −787 | −1,122 |
| 2025-05 | −2,282 | −269 | −2,053 | −2,551 | +2,389 | +1,967 | +2,125 | +4,355 |
| 2025-06 | −1,605 | +27 | −1,389 | −1,578 | −641 | +644 | −469 | +3 |
| 2025-07 | −137 | −873 | −137 | −1,010 | +1,604 | −782 | +1,889 | +822 |
| 2025-08 | +1,161 | +447 | +1,270 | +1,609 | −999 | +1,287 | −370 | +288 |
| 2025-09 | −857 | +582 | −132 | −275 | −490 | −503 | −687 | −993 |
| 2025-10 | +2,768 | +601 | +2,871 | +3,368 | −1,782 | −1,596 | −2,142 | −3,378 |
| 2025-11 | +2,698 | −715 | +2,276 | +1,984 | +3,071 | +125 | +3,071 | +3,197 |
| 2025-12 | +2,023 | −366 | +2,475 | +1,657 | +6 | +1,021 | +974 | +1,028 |
| 2026-01 | +2,010 | +1,842 | +2,468 | +3,852 | −641 | +156 | −118 | −485 |
| 2026-02 | −368 | +453 | +304 | +86 | +336 | −211 | −269 | +125 |
| 2026-03 | +2,406 | +913 | +3,294 | +3,320 | −487 | −34 | −185 | −521 |
| 2026-04 | +637 | +1,423 | +657 | +2,060 | +1,380 | +704 | +1,308 | +2,084 |
| 2026-05 | +4,010 | +702 | +3,475 | +4,713 | −73 | −301 | −217 | −374 |
| 2026-06 | −485 | +891 | −235 | +406 | +1,722 | +21 | +1,722 | +1,743 |
| 2026-07 | +3,131 | +1,896 | +4,867 | +5,027 | +2,710 | −225 | +2,173 | +2,485 |
| 2026-08 | +1,455 | +188 | +1,574 | +1,643 | +939 | −23 | +939 | +916 |
| 2026-09 | +742 | +642 | +557 | +1,384 | +196 | −89 | −545 | +106 |
| 2026-10 | −307 | +452 | +242 | +145 | −652 | +767 | −496 | +114 |
| 2026-11 | +971 | +2,175 | +1,067 | +3,146 | −26 | +1,829 | +1,099 | +1,802 |
| 2026-12 (to 17th) | −1,265 | +590 | −1,265 | −675 | +934 | +78 | +934 | +1,012 |

- **SNDK:** the gap follow is the steady leg: 18 of 22 months positive, every month of 2026, worst month −$873. The drive
  swings +$4.0k to −$2.3k a month. The combinations beat the drive most months, most when the drive is stopped out and the
  10:00 trade catches the move (Mar 2026 +$0.9k, Jul 2026 +$1.7k over the drive).
- **CRWV:** weaker and noisier; its total comes from a few months (May 2025, Nov 2025, Jun–Jul 2026), and Oct 2025 lost under
  every plan. The handover adds only +$1.2k because the 0.4 ADR trail often exits before 10:00.
- **Oct–Dec 2026:** the drive was flat or negative on both; the 10:00 leg carried them (SNDK +$3.2k, CRWV +$2.7k).

Caveats: under two years on two stocks; the plans were compared on the same data they are reported on (no rule was re-tuned,
but the plan choice is in sample); a flip at 10:00 costs a second round trip, which is charged.

### Is the edge fading? (checked 2026-12-18)

Script: `edge_decay_check.py` (reads `drive_gap_combo.pkl`; output `edge_decay_check_out.txt`).
$ a day the plan traded, both tickers:

| Quarter | Drive | Gap follow | Gap, 30-min move > 0.4 ADR | Handover | Two trades |
| --- | --- | --- | --- | --- | --- |
| 2025 Q2 | −40 | +147 | +393 | −40 | −4 |
| 2025 Q3 | +2 | +4 | −15 | +15 | +3 |
| 2025 Q4 | +70 | −23 | +131 | +76 | +62 |
| 2026 Q1 | +27 | +66 | +182 | +45 | +52 |
| 2026 Q2 | +58 | +78 | +102 | +54 | +86 |
| 2026 Q3 | +72 | +53 | +164 | +75 | +90 |
| 2026 Q4 (to Dec 17) | −3 | +155 | +185 | +15 | +51 |

The gap follow won 66% of its trades in 2026 Q4, its best quarter. The drive went flat, which pulled the handover down.

Last 3 months (from 2026-09-18) against before, $ a day traded, with the t-stat of the change:

| | Before | Last 3 months | t |
| --- | --- | --- | --- |
| SNDK drive | +43 | +8 | −0.66 |
| SNDK gap follow | +85 | +157 | +0.91 |
| SNDK handover | +56 | +15 | −0.77 |
| SNDK two trades | +70 | +64 | −0.08 |
| CRWV drive | +26 | −8 | −0.81 |
| CRWV gap follow | +17 | +131 | +1.42 |
| CRWV handover | +27 | +10 | −0.40 |
| CRWV two trades | +32 | +32 | 0.00 |

- **No sign of decay.** No change is significant (all |t| < 1.5) and the monthly averages have no downward trend. The drive
  weakened and the gap follow strengthened.
- **Three months can't tell decay from a bad patch.** These plans make about $15–150 a day against daily swings of several
  hundred dollars; confirming that the drive's edge had halved would take about three years of data. The drive had a flat
  stretch before (2025 Q2–Q3: −$40 / +$2 a day) and came back (+$70 in Q4); the gap follow had one in 2025 Q4 (−$23) and then
  three good quarters. So the playbook relies on the paper-book loss stop (about −$2k per ticker), not on spotting decay.
- **What to watch:** if SNDK's drive keeps losing into 2027 Q1, switch that ticker to the gap follow alone. A fall in either
  stock's daily range toward 5% (now about 9–10%) is a better warning than any 3-month P&L.

### Chart: positive, flat and negative periods on the daily candles

[charts/sndk_crwv_pnl_periods_2025_2026.html](../../../../charts/sndk_crwv_pnl_periods_2025_2026.html) (interactive; plotly.js
loads from its CDN). Script: `pnl_period_chart.py` (reads `drive_gap_combo.pkl`; period list in
`pnl_period_chart_out.txt`).

For SNDK and CRWV: split-adjusted daily candles on a log scale with the MA50, shaded blue / gray / red where the selected plan
was positive / flat / negative (a dropdown switches between handover, gap follow, drive and two trades; periods of 15+ sessions
carry their P&L); the four plans' cumulative P&L; the 20-session average daily range with the 5% watch level; and tables of
the handover and gap follow periods with the stock's move. Periods start from a centered 21-session sum of the plan's daily
P&L (±$500) and are then labelled by their own P&L: beyond ± max($300, $24 a session) positive / negative, else flat; runs
under 5 sessions join the one before. Hindsight labels, not a signal.

Handover periods:

| SNDK | P&L | | CRWV | P&L |
| --- | --- | --- | --- | --- |
| 2025-04-09 – 08-04 (quiet base, range ≤ 5%) | **−$6.5k** | | 2025-04-29 – 06-05 | +$2.3k |
| 2025-08-05 – 09-05 | +$1.8k | | 2025-09-16 – 10-28 (swing inside a range) | **−$3.1k** |
| 2025-09-24 – 2026-02-06 (uptrend, range 7–13%) | **+$11.4k** | | 2025-10-29 – 2026-01-06 | +$3.3k (+$2.3k, −$0.8k, +$1.8k) |
| 2026-03-05 – 05-27 (uptrend) | +$8.2k | | 2026-02-17 – 03-13 | −$2.3k |
| 2026-05-28 – 07-10 | −$1.3k | | 2026-03-23 – 05-15 | +$3.2k |
| 2026-07-13 – 09-22 (top and first drop) | +$7.8k | | 2026-07-16 – 09-15 | **+$4.9k** |
| 2026-09-23 – 11-27 | flat (+$1.2k) | | 2026-09-16 – 10-05 | −$1.7k |
| 2026-11-30 – 12-17 | −$1.7k | | 2026-10-06 – 11-12 (range ≈ 5%) | flat |
| | | | 2026-11-13 – 12-17 | +$1.8k |

- **SNDK** loses in sideways or quiet tape (the 2025 base, the Feb and Jun 2026 pauses) and makes its money in the trend. The
  gap follow alone held up through the recent drop: +$3.3k from 2026-10-22 to 12-17 while SNDK fell 44%.
- **CRWV** turns between positive and negative about monthly; its losing stretches came while it swung inside a range.
- The 5% daily range level lines up with SNDK's worst stretch (summer 2025) and CRWV's flat Oct 2026. Seen on two stocks, not
  tested as a filter.

### Against buy and hold (same sessions)

Script: `buy_hold_compare.py` (output `buy_hold_compare_out.txt`). From each stock's first tested
session (SNDK 2025-03-24, CRWV 2025-04-29) to 2026-12-17, split-adjusted: SNDK $6.83 → $96.58 (+1,315%; peak $291.88 on
2026-06-25, now −67% from it); CRWV $42.05 → $51.61 (+23%; peak $183.84 on 2025-06-20, now −72%). Buy and hold two ways:
$10k bought at the first open and held (compounds), and $10k held long, reset to $10k each day (the plans' size). Last 3
months = from 2026-09-18.

| | Total | 2025 | 26H1 | 26H2 | Last 3 months | Largest drop |
| --- | --- | --- | --- | --- | --- | --- |
| SNDK buy & hold $10k | **+$131.5k** | +33.5k | +372.7k | −274.7k | −154.1k | −$319.8k |
| SNDK held long, $10k a day | +$36.4k | +18.2k | +25.7k | −7.5k | −5.7k | −$10.8k |
| SNDK handover | +$21.5k | +4.4k | +10.0k | +7.0k | +1.0k | −$7.7k |
| SNDK two trades | +$30.0k | +4.9k | +14.4k | +10.7k | +4.1k | −$9.9k |
| SNDK gap follow | +$13.7k | +1.5k | +6.2k | +5.9k | +3.6k | −$2.4k |
| CRWV buy & hold $10k | +$2.3k | +7.0k | +6.6k | −11.4k | −6.7k | −$34.3k |
| CRWV held long, $10k a day | +$11.4k | +9.5k | +5.3k | −3.5k | −2.5k | −$9.6k |
| CRWV handover | +$9.9k | +3.6k | +2.2k | +4.1k | +0.6k | −$4.3k |
| CRWV two trades | **+$13.2k** | +4.2k | +2.6k | +6.4k | +2.0k | −$6.4k |
| CRWV gap follow | +$4.5k | +1.8k | +0.3k | +2.3k | +2.5k | −$3.2k |
| Both, buy & hold $10k each | +$133.8k | +40.5k | +379.3k | −286.1k | −160.9k | −$333.2k |
| Both, held long $10k a day | +$47.8k | +27.7k | +31.1k | −11.0k | −8.3k | −$17.7k |
| Both, handover | +$31.4k | +8.1k | +12.2k | +11.1k | +1.6k | −$7.1k |
| Both, two trades | +$43.2k | +9.1k | +17.0k | +17.1k | +6.1k | −$6.9k |

- **SNDK: buy and hold made far more** (+$131.5k against +$21–30k), but SNDK was studied because it rose 14-fold (hindsight),
  and holding meant a $320k (67%) drop from the peak. At the plans' size, holding (+$36.4k) still beat the handover; two trades
  (+$30.0k) came close with a similar largest drop.
- **CRWV: every plan beat holding** (+$2.3k after a 72% round trip; handover +$9.9k, two trades +$13.2k against +$11.4k held at
  a fixed $10k).
- **In 26H2 holding lost on both** (−$286k from the day-one $10k each, −$11.0k at a fixed $10k) **while every plan made money**
  (handover +$11.1k, two trades +$17.1k): the plans go long and short and are flat overnight, so they don't depend on direction.
- **Drops:** the plans' largest drop was $2–10k per $10k slot; holding fell 67–72% from the peak.

The plans are not a way to beat holding a stock that rises 14-fold; their value is making money both ways with small drops,
as on CRWV and through SNDK's fall.

## 15. MRNA (and LLY) in 2026

Scripts in `analysis_scripts/intraday_pattern_dec_2026/`: `ticker_pattern_search.py TICKER ...` (the 111 rules of sections 4–14
on any ticker, picked on 26H1, checked on 26H2 and 2025; writes `ticker_pattern_search_<TICKERS>.pkl`), `regime_patterns.py
TICKER EVENT_DATE` (before / after an event), `biweekly_best_rules.py TICKER START END` (best rule per block and walk-forward),
`open_close_variants.py TICKER --focus START END` (entry / exit variants of the open-to-close long), `block_patterns.py TICKER`
and `dip_check.py TICKER TT_BPS` (LLY). Outputs in `logs/stock_pattern_20261212/`: `ticker_pattern_search_LLY_MRNA_out.txt`,
`regime_patterns_MRNA_out.txt`, `biweekly_best_rules_MRNA_out.txt`, `biweekly_hindsight_MRNA_out.txt`,
`mrna_open_close_weekly_out.txt`, `mrna_open_close_short_out.txt`, `open_close_variants_MRNA_out.txt`, `block_patterns_LLY_out.txt`,
`lly_overnight_intraday_out.txt`, `dip_check_LLY_out.txt`. $10k a trade, 10 bps round trip; % figures are daily returns
added up as % of the position (not compounded).

### MRNA: the 111 rules on 2026

MRNA rose 135% in 26H1 and 246% in 26H2 (daily range 6–7.5%) after falling 30% in 2025. The top 10 rules by 26H1 lost
$37.8k on 26H2 and $79k on 2025 (rank correlation −0.31 / −0.42); 1 of 111 rules was positive in all three periods (chance
1.8): fading the day's move at 10:30, held to the close (+$4.5k / +$1.0k / +$0.3k), which went +$3.7k / −$4.1k / +$4.1k /
−$3.4k / −$0.2k in 2020–2024. The SNDK / CRWV 10:00 gap follow made −$0.6k / +$4.6k / −$5.2k.

### Before and after the 2026-08-19 gap

MRNA opened +84% on 2026-08-19 and closed the day +51%. Before = Jan 2 – Aug 18 (157 sessions); after = Aug 21 – Dec 17
(82 sessions; the gap day and the next left out); each cut in half to pick and check.

| | Before | After |
| --- | --- | --- |
| Average daily range | 6.3% | 7.8% |
| Rest of day follows the first 30 min | 41% | 52% |
| Afternoon follows the morning | 42% | 51% |
| Gap fills | 60% | 63% |
| Overnight moves, added up | +21% | −15.5% |
| Open → close moves, added up | +71% | +90% |
| Top 10 rules from the first half → second half | −$0.3k (average rule +$0.5k) | −$41.5k |
| Rank correlation, first half → second half | +0.10 | −0.41 |
| Rules positive in both halves (shuffled chance) | 17 (17) | 6 (12) |

Before the gap the both-halves winners were zigzag rules that lost $10–14k in 2025 and $3–10k after the gap (long the
rally). After the gap the first-half leaders reversed (the drive +$2.2k Aug 21 – Oct 19, then −$5.0k). Rank correlation
before → after −0.34; 5 of 111 rules positive in both.

### Every two weeks after the gap

| Block | Stock | Open → close, added up | Best rule | Best $ | Family | Rules positive |
| --- | --- | --- | --- | --- | --- | --- |
| Aug 21 – Sep 3 | +12% | +31% | zigzag 0.5, trail 0.25 | +$1.5k | momentum | 42 |
| Sep 4 – Sep 18 | 0% | −5% | 10:30 against the day | +$0.5k | fade | 12 |
| Sep 21 – Oct 2 | +18% | +33% | drive, target 0.5 | +$1.9k | momentum | 36 |
| Oct 5 – Oct 16 | +14% | +21% | zigzag 0.4, trail 0.25 | +$2.2k | momentum | 95 |
| Oct 19 – Oct 30 | +2% | +22% | 30-min opening-range breakout, trail 0.6 | +$2.3k | momentum | 58 |
| Nov 2 – Nov 13 | 0% | +2% | 12:00 short | +$1.6k | short-only | 27 |
| Nov 16 – Dec 1 | +10% | −2% | 14:00 against the day | +$0.5k | fade | 16 |
| Dec 2 – Dec 15 | −9% | −5% | 10:00 fade on heavy volume | +$0.7k | fade | 16 |

Two phases in hindsight: while MRNA rose during the session (through Oct 30) momentum rules won; from November fades and
shorts won small amounts. A block's family tracks its own open → close total (correlation: long-only +0.75, short-only −0.87),
which is known only afterwards.

| Plan, Aug 21 – Dec 15 | Total | % a trade |
| --- | --- | --- |
| Hindsight: best rule in each block | +$11.3k | +1.46% |
| Hindsight: block direction known, open → close that way | +$11.4k | +1.42% |
| Hindsight: one best rule per phase | +$5.7k | +0.72% |
| Hindsight: best family each block, its average rule | +$4.1k | +0.52% |
| Previous block's best rule (walk-forward) | −$2.9k | — |
| Previous block's top 5 / best family | −$1.5k / −$1.5k | — |
| Buy the open, sell the close every day (no picking) | +$8.8k | +1.10% |

The previous block's best rule ranked a median 42nd of 111 the next block; rank correlation block to block +0.06.

### Buy the open, sell the close after the gap

| Week ending | Return | MRNA that week | Running total |
| --- | --- | --- | --- |
| Aug 21 (1 day) | +9.2% | +9.3% | +9.2% |
| Aug 28 | +4.3% | −3.3% | +13.5% |
| Sep 4 | +10.8% | +8.5% | +24.3% |
| Sep 11 | −1.3% | −1.2% | +23.0% |
| Sep 18 | +0.4% | +6.3% | +23.4% |
| Sep 25 | +24.1% | +23.5% | +47.5% |
| Oct 2 | +8.0% | −2.7% | +55.5% |
| Oct 9 | +19.2% | +17.5% | +74.8% |
| Oct 16 | +0.6% | −3.0% | +75.4% |
| Oct 23 | −1.3% | −7.9% | +74.0% |
| Oct 30 | +22.6% | +18.6% | +96.6% |
| Nov 6 | +7.8% | +13.6% | +104.4% (peak) |
| Nov 13 | −6.7% | −13.2% | +97.8% |
| Nov 20 | −12.2% | −10.0% | +85.6% |
| Nov 27 | +8.7% | +7.4% | +94.3% |
| Dec 4 | +8.0% | +6.0% | +102.3% |
| Dec 11 | −5.8% | −5.3% | +96.5% |
| Dec 18 (to Dec 17) | −15.2% | +3.9% | +81.3% |

+81.3% over 82 days (+0.99% a day, 12 of 18 weeks positive): +96.6% through Oct 30, −15.3% from Nov 2; largest drop from the
peak −27.6 points; worst day −15.7%. MRNA rose about 82% over the same stretch, so the intraday-only long matched holding
while out of the stock every night (overnight moves added up to −15.5%). Three weeks (Sep 25, Oct 9, Oct 30) made +66%.

**It is the trend, not a pattern:** buy the open, sell the close went −11.9% / +154.7% / +11.7% / −48.8% / −57.8% / −18.3% in
2020–2025 (MRNA +434% / +137% / −27% / −45% / −58% / −30%). Daily trend gates (prior close above the 50- or 200-day MA, 20-day
return > 0) left it positive in only 5 of 8 periods.

**The reverse (short the open, cover the close)** lost −97.7% after the gap (−115.4% through Nov 6, then +17.7%) and lost in 7
of 8 periods since 2020. Switching long / short by hindsight (long to Nov 6, short after) would have made +122%; a 5-day switch
known in advance (long when the last 5 days' open → close sum is positive, else short) made +94.9% after the gap but
+45 / +71 / −96 / −30 / +60 / −92 / +23 in 2020–2025 and 2026 before the gap.

### Improving the open-to-close long (entries and exits)

8 entries × 10 exits on MRNA (`open_close_variants.py`), long only, stops / trails / targets in ADR on 5-min closes.

| Variant | After gap | 2026 rest | 2025 | 2024 | 2023 | 2022 | 2021 | 2020 | Beats baseline |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Baseline: open → close | +81.3 | +55.6 | −18.3 | −57.8 | −48.8 | +11.7 | +154.7 | −49.1 | — |
| Open → 12:00 | +82.7 | +46.7 | +17.1 | −40.1 | −58.3 | +36.7 | +77.3 | −123.0 | 4 of 8 |
| 09:35 any day, target 1 ADR, stop 0.5 | +84.1 | +53.9 | +22.8 | +8.4 | −54.4 | −43.0 | +57.8 | −50.1 | 3 of 8 |
| Open → close, 0.5 ADR stop | +60.3 | +44.8 | −1.7 | −61.3 | −67.8 | +4.4 | +127.4 | −115.9 | 1 of 8 |
| Open, 0.6 ADR trail | +65.1 | +54.2 | −39.1 | −63.7 | −49.2 | +13.0 | +127.3 | −69.3 | 1 of 8 |
| 09:35 only if the first bar is green, close | +31.6 | +28.2 | −34.9 | −0.1 | −13.3 | −50.8 | +60.9 | +12.1 | 3 of 8 |
| Green at 09:35, else 10:00 if up, close | +39.0 | +7.9 | −1.9 | −12.3 | −11.2 | −43.0 | +83.0 | +31.6 | 4 of 8 |
| **Open → close, gap-up days only** | +48.3 | +71.6 | +1.7 | +21.5 | −6.0 | +62.6 | +47.5 | −40.6 | **6 of 8** |
| Open → close, gap-down days only | +33.0 | −28.6 | −20.7 | −75.6 | −41.2 | −61.1 | +107.2 | −10.5 | 2 of 8 |

- **Waiting for a green first bar halves the result** after the gap (+31.6%): it skips days that opened red and still rose.
- **Stops and trails get shaken out** by MRNA's 7–8% daily swings; earlier fixed exits are no better than the close.
- **Gap-up days only is the one change that holds across years:** +1.31% a trade after the gap (vs +0.99%), positive in 6 of 8
  periods (vs 4 of 8), and +158% outside the after-gap stretch (vs +48%). It trades about half the days, so after the gap it
  made less in total (+48% vs +81%). The gap-down days are where the baseline loses in most years.
- **Caveat:** 80 variants were tried, so the best one after the gap is likely luck.

### The gap-up filter on SNDK and CRWV: it doesn't carry over

Output `gap_up_filter_check_out.txt` (plus `open_close_variants_SNDK_out.txt`, `open_close_variants_CRWV_out.txt`). Open → close
long by the open's side of the prior close, 2025-01-02 (or listing) to 2026-12-17; MRNA without the two gap days.

| | Period | All days | Gap-up only | Gap-down only | % a trade, all | % a trade, gap-up | Filter's change |
| --- | --- | --- | --- | --- | --- | --- | --- |
| SNDK | 2025 | +90.0 | +44.1 | +45.9 | +0.42 | +0.38 | −0.04 |
| | 26H1 | +126.5 | +100.8 | +25.7 | +1.03 | +1.31 | +0.28 |
| | 26H2 | −76.2 | −61.4 | −14.8 | −0.64 | −1.02 | **−0.38** |
| CRWV | 2025 | −50.2 | −29.8 | −20.4 | −0.26 | −0.27 | 0.00 |
| | 26H1 | +0.5 | +19.5 | −19.1 | 0.00 | +0.29 | +0.28 |
| | 26H2 | −40.9 | −25.1 | −15.8 | −0.34 | −0.43 | −0.08 |
| MRNA | 2025 | −18.3 | +1.7 | −19.9 | −0.07 | +0.01 | +0.09 |
| | 26H1 | +65.7 | +67.8 | −2.1 | +0.53 | +1.01 | +0.48 |
| | 26H2 | +71.2 | +52.1 | +19.2 | +0.61 | +0.95 | +0.33 |

By gap size (2025–2026 pooled, % a trade): SNDK did best after small gap-downs (−1% to 0%: +1.37), CRWV only after gap-ups
over 3% (+0.70; 0% to +1%: −0.91), MRNA after gap-ups of 1–3% (+0.94). No common shape.

- **The filter helped SNDK and CRWV only in 26H1**; in SNDK's 26H2 selloff gap-up days lost −1.02% a trade intraday (gap-down
  days −0.25%). CRWV's open → close long loses in most periods either way.
- **MRNA is the only stock where it helped in every period**, and it was found on MRNA among 80 variants: treat it as
  MRNA-specific (possibly luck), not a rule. Drop it unless it holds on the broad 5-min cache.

### LLY

No intraday edge. Daily range 2.9% (2.5–3.3% in every 4-week block of 2026); all 111 rules were net negative over 26H1 +
26H2 + 2025 combined (best −$0.4k), and costs take the gross. In 2026 the day's high or low printed in the first hour on
96% of days, moves faded (the rest of the day followed the first 30 min 47% of the time) and gaps filled 60%, but no 4-week
block's traits carried to the next (correlations ≈ 0) and re-picking the best rule each 4 weeks lost −$1.1k net (10 of 24
blocks). The 2026 split (overnight +17 ADR, intraday −8 ADR; short 10:00 → close +$3.2k) reversed in 2025 and the short lost
every year 2020–2025. Intraday dip buys (limit 0.25 / 0.5 ADR below the day's high, VWAP, 0.5 ADR below the open) lost
−0.09% to −0.14% a trade 2020–2026, like the control. Buying the close after a day down ≥ 1 ADR and holding 10 days made
+2.37% a trade vs +1.47% for any day (t 1.4, lost in 2023 and 26H2): mild, unproven. LLY's gains come from holding it.

## 16. APP: intraday moves and QQQ's direction

Asked 2026-12-19: are there intraday patterns on APP, including shorts; how big are its intraday moves next to its overnight
moves; can a multi-feature model call its direction; does the 15-min opening range work on it; can a rule catch more of 2026.
Scripts in `analysis_scripts/intraday_pattern_dec_2026/`:
- `ticker_pattern_search.py APP` and `block_patterns.py APP`: the 111 rules and the 20-session blocks (section 15).
- `dip_check.py APP 5`: intraday and daily dip buys.
- `intraday_direction_model.py [TICKER] [--train 250] [--lam 3]`: the walk-forward direction model.
- `or_m1_check.py [TICKER]`: the project's M1 opening-range rule as stock trades.
- `qqq_direction_split.py [TICKER]`: the QQQ-direction rule by side.
- `intraday_move_profile.py [TICKER]`: how the day moves.
- `intraday_rule_lab.py [TICKER]`: 349 rules, writes `intraday_rule_lab_<TICKER>.pkl`.
- `rule_lab_combo.py [TICKER]`: the combinations, reads the lab's `.pkl`.

Outputs in `logs/stock_pattern_20261212/`: `ticker_pattern_search_APP_out.txt`, `block_patterns_APP_out.txt`,
`app_drive_history_out.txt`, `dip_check_APP_out.txt`, `app_intraday_overnight_out.txt`,
`intraday_direction_model_APP_out.txt`, `intraday_direction_qqq_check_APP_out.txt`, `app_or_m1_out.txt`,
`qqq_dir_long_short_APP_out.txt`, `intraday_move_profile_APP_out.txt`, `intraday_rule_lab_APP_out.txt`, `app_rule_combo_out.txt`.
% figures are daily returns added up as % of the position (not compounded), net of 10 bps round trip; $ figures are at
$10k a trade. Every rule below trades both ways (long and short) unless it says long or short only.

### The 111 rules, the drive and dips

- **The 111 rules:** the 09:35 drive led 26H1 (drive to the close +$5.2k) and then lost on 26H2 (−$1.0k) and 2025 (−$4.0k).
  The top 10 by 26H1 lost −$10.5k on 26H2 and −$36.7k on 2025.
  - One rule was positive in all three periods (chance 0.6): **drive only when the gap was > 0.16 ADR the same way**,
    +$3.4k / +$0.4k / +$0.9k.
  - Back to 2021 that rule was positive in 8 of 12 half-years, including the last 6 in a row (about +$4k in total,
    roughly 0.1% a trade). That is a weak lead; the plain drive was positive in 7 of 12 half-years.
- **Shorts:** the short-only time entries (10:30 / 12:00 / 14:00 / 15:00 to the close) lost in every period.
- **20-session blocks, 2025–2026:** no trait carried from one block to the next (correlations −0.37 to +0.32). Re-picking the
  previous block's best rule lost −$8.8k from 2025 (10 of 24 blocks positive).
- **Dips:** on an up day, a limit buy 0.5 ADR below the day's high, held to the close, made +$29 a trade (+0.29%) over
  262 trades. That beat buying at the same time every day in 6 of 7 periods, but it lost in 2022 and 26H2.

### Where APP's move happens

| | 2025 | 2026 |
| --- | --- | --- |
| Stock | +107.8% | −33.1% |
| Overnight, compounded | +139.0% | −14.7% |
| Intraday, compounded | −13.1% | −21.7% |
| \|open → close\| added up | 725% | 735% |
| Average day range | 6.3% | 6.0% |
| Average best one-way leg | 6.1% | 5.7% |

2025's gain was all overnight. Inside the session, APP moves about 3% a day either way, so there is plenty of movement
to catch. The question is the direction.

How the day moves (`intraday_move_profile.py`):

| | 2025 H1 | 2025 H2 | 2026 H1 | 2026 H2 |
| --- | --- | --- | --- | --- |
| Average \|move\| 09:30–10:00 | 1.97% | 1.71% | 2.44% | 1.80% |
| Average \|move\| per later hour | 0.9–1.5% | 0.5–1.3% | 0.7–1.4% | 0.6–1.2% |
| Day's high prints 09:30–10:30 | 50% | 45% | 54% | 63% |
| Day's low prints 09:30–10:30 | 52% | 54% | 55% | 57% |
| Trend days (close in the top / bottom 20% of the range) | 42% | 35% | 51% | 49% |
| 10:00 move has the close's sign | 70% | 74% | 80% | 79% |
| Rank corr, APP's move so far → rest of day (10:00) | +0.03 | −0.01 | +0.06 | −0.01 |
| 5-min beta to QQQ | 2.23 | 2.03 | 1.55 | 1.01 |
| R² of open → close on QQQ's | 0.44 | 0.20 | 0.16 | 0.13 |

The first 30 minutes is the biggest segment, and more than half of days print an extreme in the first hour. The 10:00 sign
matches the close 80% of the time only because the opening move is large: APP's move so far says nothing about the rest of
its day. APP has followed QQQ less over 2026. The midday QQQ direction is the one input linked to APP's rest of day
(rank correlation +0.22 at 12:00 and +0.11 at 13:00 in 26H2).

### A direction model: no edge

`intraday_direction_model.py` is an L2 logistic regression refit each month on the previous 250 sessions.
- **Inputs (19–23 features):** gap, first-bar and 30-min move, range and position in it, volume vs its 20-day average,
  VWAP distance, the move net of QQQ, QQQ's gap / move so far / trend / prior day, prior-day moves, 5-day return,
  daily MA20 / MA50 distance, ADR change, the last 10 sessions' follow-through, Monday / Friday.
- **Target:** the sign of the rest of the day.
- **Test:** Apr 2022 – Dec 17 2026, 1,173 sessions.

| Decide at | AUC | Hit rate | Total | 2025–26 |
| --- | --- | --- | --- | --- |
| 09:35, every day | 0.506 | 50.8% | −22% | −48% |
| 09:35, confident days (\|p − 0.5\| ≥ 0.10) | | 49.8% | +7% | −5% |
| 10:00, every day | 0.506 | 50.2% | −118% | −68% |
| 10:00, confident days | | 50.7% | −69% | −34% |

The hit rate swung from 58–62% in 25H1 to 37–43% in 26H2, and most coefficients changed sign from month to month. Two
features kept their sign at 10:00: QQQ's 09:30–10:00 move (positive in 98% of monthly fits) and APP's 30-min range (95%).

### The 15-min opening range doesn't work on APP

- **Range breakouts** (in the 111 rules; first 5-min close beyond the 09:30–09:45 or 09:30–10:00 high / low, each way once
  a day): all 16 versions lost money. The best, stop and reverse on the 15-min range, made +$0.6k / −$0.4k / −$4.1k
  (26H1 / 26H2 / 2025) and ranked 34th of 111. The 30-min range lost −$10k to −$15k.
- **The project's M1 rule as stock trades** (`or_m1_check.py`; approximated: close-basis stop 0.15 × the range, MA20 trail
  on 5-min closes, no QQQ regime filter):
  - **Entry:** at 09:45, long above the range midpoint and the 5-min MA20 / MA200; short in the bottom 20% of the range
    and below MA20.
  - As traded, −3% over 659 trades from 2021 (30% won).
  - Held to the close, +7%.
  - Positive in both 2026 halves (+16.8 / +19.2), but it lost 39% over 2023–2024.
  - Its longs lost −20%, its shorts made +17%.
  - Above / below the midpoint held to the close made +26% (+0.02% a trade).

### QQQ's first 30 minutes: the lead

At 10:00 trade APP the way QQQ moved since the open, hold to the close (`qqq_direction_split.py`):

| % added up, net 10 bps | 2022 | 2023 | 2024 | 25H1 | 25H2 | 26H1 | 26H2 | Total | Trades | % a trade |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Both sides | +48.7 | +13.9 | −23.6 | +25.9 | −5.8 | +57.3 | +14.6 | +131% | 1,170 | +0.11% |
| Long side (QQQ up at 10:00) | +3.0 | +28.5 | +36.6 | +22.9 | +2.5 | +52.6 | −6.5 | +140% | 627 | +0.22% |
| Short side (QQQ down at 10:00) | +45.7 | −14.6 | −60.2 | +2.9 | −8.2 | +4.7 | +21.1 | −8% | 543 | −0.02% |
| Long on QQQ-down days (check) | −62.5 | −6.2 | +33.8 | −13.3 | −4.2 | −15.5 | −32.1 | −100% | 543 | −0.18% |
| Long every day (check) | −59.6 | +22.3 | +70.4 | +9.6 | −1.7 | +37.0 | −38.6 | +40% | 1,170 | +0.03% |

- **The long side makes the money.** The short side breaks even: +46% in 2022 and +21% in 26H2, −60% in 2024.
- **The down-morning signal still matters:** buying on QQQ-down mornings lost 100%.
- **APP's own direction doesn't help.** Following APP's first 30 minutes lost −72%. Requiring APP to agree with QQQ made
  +68%, requiring it to disagree +63% (+0.15% a trade).
- This matches the "market intraday momentum" effect (the market's first half hour predicts the rest of its day).

### More rules for 2026 (`intraday_rule_lab.py`, 349 rules)

Families, each both ways and long or short only, held to the close or with a 0.3 ADR stop:
- QQQ's direction at 10:00 … 15:00.
- APP's move net of beta × QQQ (follow and fade).
- Close in the top / bottom 20% of the range so far (follow and fade).
- APP and QQQ on the same side of VWAP; QQQ's direction with APP on that side of its VWAP.
- 30-min and 60-min range breakouts with a midpoint stop, and the 60-min one only in QQQ's direction.
- 09:40 / 09:45 / 09:50 entries with APP's move so far, alone or only when QQQ moved the same way.

| Family | Best 2026 | Median 2026 | Median 2022–26 |
| --- | --- | --- | --- |
| QQQ direction at 10:00 … 15:00 | +85% | +10% | −23% |
| 09:40–09:50 entries (APP's move, or APP and QQQ agree) | +74% | +16% | **+58%** |
| QQQ direction + APP's VWAP side | +36% | +8% | −30% |
| 60-min range break in QQQ's direction | +27% | +17% | −78% |
| Relative strength vs QQQ (follow / fade) | +25% / +8% | −3% / −28% | −72% / −83% |
| APP and QQQ on the same VWAP side | +22% | −2% | −42% |
| Position in the range (follow / fade) | +12% / +6% | −8% / −5% | −45% / −30% |
| 60-min / 30-min range breakouts | +1% / −5% | −6% / −29% | −98% / −132% |

- **Picking on 26H1 barely beats chance:** 77 of 349 rules were positive in both 2026 halves, against 71 on average with
  shuffled results (95th percentile 79). The rank correlation from 26H1 to 26H2 was +0.04.
- **The 09:45 "APP and QQQ agree" entry holds across all periods:**

| % added up, net 10 bps | 2022 | 2023 | 2024 | 25H1 | 25H2 | 26H1 | 26H2 | Total | Trades | % a trade | 2026 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A: 09:45, APP and QQQ both up / both down since the open | +76.8 | +15.8 | −15.9 | +33.6 | +22.4 | +24.7 | +16.1 | +173% | 800 | +0.22% | +41% |
| A, long side only | +28.0 | +15.3 | +39.6 | +24.6 | +27.0 | +12.0 | +9.6 | +156% | 410 | +0.38% | +22% |
| B: 10:00, QQQ's direction | +51.5 | +13.9 | −23.6 | +25.9 | −5.8 | +57.3 | +14.6 | +134% | 1,232 | +0.11% | +72% |
| **A, else B (one trade a day)** | +88.3 | +19.8 | −17.9 | +28.5 | −4.5 | +72.9 | +29.6 | **+217%** | 1,233 | +0.18% | **+103%** |
| A long, else B long | −9.2 | +27.2 | +51.5 | +9.6 | +14.8 | +65.1 | +6.8 | +166% | 722 | +0.23% | +72% |
| Long every day from 10:00 | −100.9 | +22.3 | +70.4 | +9.6 | −1.7 | +34.7 | −38.6 | −4% | 1,235 | 0.00% | −4% |

- **"A, else B" made +103% in 2026** while APP fell 33%, with 11 of 12 months positive. Only August lost (−6%);
  January (+24%), May (+18%) and February (+17%) were the best months. It lost in 2024 and 25H2.
- **"A long only" is the steadiest,** positive in all 7 periods, but it trades about 80 days a year.

**Caveats.**
- The QQQ-direction rule was picked after seeing the model's coefficients, and "A, else B" after seeing both rules. Both
  come from one idea found on APP.
- At 20 bps the 2026 figure drops from +103% to about +79%.
- Even +103% is a small share of APP's 735% of daily open-to-close movement.

### Other tickers: the rule is APP-only (added 2026-12-25)

Both legs were later run unchanged on other tickers, at 15 bps:

| Leg | APP | Other tickers | Others positive |
| --- | --- | --- | --- |
| A long: 09:45, stock and QQQ both up, to the close | +$37 a trade, 451 trades, 6 of 6 years (2021–26) | −$5.5 a trade, 22,178 trades | 12 of 50 |
| B: 10:00, QQQ's direction, both sides, to the close (Nov 2024 – Dec 23 2026) | +$18 a trade, 528 trades | −$16 a trade, 25,464 trades | 4 of 52 |

- Leg A comes from the ten-ticker study ([`ten_ticker_intraday_rules_dec_2026.md`](ten_ticker_intraday_rules_dec_2026.md),
  sections 17.1–17.2); leg B from the trades of `small_candle_qqq_fade_tickers.py` (section 17), taken on every day in QQQ's direction.
- The "A, else B" combination itself was not run on other tickers, but neither of its legs works there.
- **Status:** A long only is kept as an APP-specific rule and is in the ten-ticker book (its section 17). "A, else B" stays a
  hindsight combination: don't trade it.
- **Still open:** a short side gated by QQQ's trend (e.g. below its 50-day MA).

## 17. SPCX since its listing: red day + gap up

Asked 2026-12-25: which daily or intraday patterns catch SPCX's moves since its IPO. SPCX (SpaceX) listed on 2026-06-12; bars
under that symbol before then (about $21, 2025) belong to an old ETF and are left out. Data to 2026-12-24: 136 sessions, about
128 tradable once the daily range has a few days of history. $10k a trade, not compounded, net of **15 bps** round trip
(sections 13–16 used 10). Half-days are cut at their 13:00 close and not traded. ADR = mean daily range of up to 20 prior sessions.

**Default (user's choice): red day + gap up, on paper only.**
- **Setup:** yesterday's regular-session candle closed below its open, and today opens above yesterday's regular-session close
  (13:00 on a half-day, not the after-hours price).
- **Trade:** buy at the 09:35 close, sell at 12:00. Long only, never overnight.
- **Result:** +$3,206 on 32 trades, +$100 a trade, 66% won, t 2.2, largest drop −$520.
- **Status:** not proven. It is the most robust of about 3,500 rules tried on six months of one stock, and it fails on 52 others.

Scripts (in `analysis_scripts/intraday_pattern_dec_2026/`) and outputs (`logs/stock_pattern_20261212/`):

| Script | What it does | Output |
| --- | --- | --- |
| `ipo_patterns.py SPCX 2026-06-12` | profile, rules fixed on other tickers, 502-rule search | `ipo_patterns_SPCX_out.txt` |
| `ipo_daily_candles.py SPCX 2026-06-12` | 411 daily-candle rules | `ipo_daily_candles_SPCX_out.txt` |
| `ipo_recent_first.py SPCX 2026-06-12 2026-10-21 [--split]` | pick on the later sessions, test on the earlier ones | `ipo_recent_first_SPCX*_out.txt` |
| `red_day_gap_up.py`, `red_day_gap_up_tickers.py` | the default: stress test, 52 tickers | `red_day_gap_up_*out.txt` |
| `small_candle_qqq_fade.py`, `small_candle_qqq_fade_tickers.py` | runner-up: stress test, 52 tickers | `small_candle_qqq_fade_*out.txt` |
| `quiet_day_fade.py` | runner-up: stress test, 15 tickers | `quiet_day_fade_SPCX_out.txt` |
| `ma200_5min.py` | price against the 5-min 200-bar average | `ma200_5min_SPCX_out.txt` |

### How it moves

| 2026 | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Stock | +14% | −37% | +33% | +5% | −11% | +2% | +12% |
| Open → close, added up | +9% | −45% | +48% | +7% | −8% | +5% | +13% |
| Overnight, added up | +7% | +1% | −16% | −1% | −2% | 0% | −1% |
| Average day range | 10.8% | 6.1% | 6.5% | 4.1% | 4.4% | 5.8% | 4.3% |

(June is measured from the first open. December's stock and range figures include Dec 24.)

- The large moves happened during the session. The first 30 minutes is the biggest segment (1.7% on average), and on 88% of days
  the high or the low printed in the first hour.
- The direction doesn't carry: the first 30 minutes, the gap and the previous session have about zero rank correlation with the
  rest of the day.

### What the searches found

| Search | Rules | Best result | Chance that luck does as well |
| --- | --- | --- | --- |
| Intraday entries and exits | 502 | +$3.1k total | 87% |
| Daily candles | 411 | t 3.0 (quiet-day fade) | 39% |
| Picked on Sep 22 – Dec 24, tested on Jun 23 – Sep 21 | 2,513, including most of the above | t 2.3 in the picked half | 97% |
| 5-min 200-bar average | 112 | t 2.4 | 26% |

- **Picks didn't carry over, in either direction.** The top 12 intraday rules of the first half went from +$2.1k to −$0.2k each.
  The top 25 of the second half made +$75 a trade there and −$19 a trade in the first half.
- **Rules fixed on other tickers** (unchanged): SNDK's drive −$2.1k, the 10:00 gap follow $0, QQQ's way at 10:00 −$6.6k. APP's
  09:45 long (stock and QQQ both up) made +$2.4k on 42 trades, but +$0.1k without its best three days (Aug 3, 4, 7) and −$66
  since the October report.
- **Following the 8-day average failed** (−$4.9k next session), although the daily legs look clean on the chart.
- The later half was used to pick because it better reflects the earnings reports (Aug 4 and Oct 20, after the close; next Feb 9
  2027). The first half was not a blind test: its results had been seen in the earlier searches.

### The three rules kept for tracking

| Rule | Before the Oct 20 report | Since | Total | Trades | $ a trade | Won | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Red day + gap up**, 09:35 → 12:00 | +$2,420 / 23 | +$786 / 9 | **+$3,206** | 32 | +$100 | 66% | **Default, paper** |
| Small-candle QQQ fade: yesterday's body < 0.25 ADR, at 10:00 trade against QQQ's move since its open, to the close | +$2,605 / 26 | +$1,686 / 13 | +$4,290 | 39 | +$110 | 64% | Log only |
| Quiet-day fade: yesterday the narrowest of 5 sessions or an inside day, fade the first 5-min close beyond its high / low (by 15:00), to the close | +$4,109 / 22 | +$120 / 14 | +$4,229 | 36 | +$117 | 69% | Log only |

$ a trade by month (trades):

| Rule | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Red day + gap up | – | −36 (9) | +261 (4) | +213 (6) | +120 (5) | +38 (5) | +140 (3) |
| Small-candle QQQ fade | +150 (4) | +317 (7) | −44 (4) | +44 (7) | +69 (9) | +72 (4) | +110 (4) |
| Quiet-day fade | +147 (1) | +205 (5) | +229 (6) | +141 (7) | +74 (6) | +63 (5) | −10 (6) |

The quiet-day fade is the one that is fading: +$186 a trade in Jun–Sep, +$41 in Oct–Dec.

### Why red day + gap up is the default

It earns the least of the three in total, but it is the only one that a small change doesn't break.

- **Both halves are positive:** +$1,873 / 17 before Sep 22, +$1,334 / 15 after.
- **Both conditions matter:**

| Yesterday | Today | Total | Trades | $ a trade |
| --- | --- | --- | --- | --- |
| **Red** | **Gap up** | **+$3,206** | 32 | **+$100** |
| Red | Gap down | −$213 | 31 | −$7 |
| Green | Gap up | −$1,163 | 28 | −$42 |
| Green | Gap down | −$18 | 37 | $0 |
| Every day | | +$1,812 | 128 | +$14 |

- **Settings:** selling at 10:00, 10:30, 11:00, 13:00 or the close made +$2.2k to +$2.8k; minimum gaps of 0.05–0.2 ADR
  +$2.1k to +$2.6k; 40 bps of cost +$2.4k; without its best three trades +$1.6k.
- **It needs an early fill:** buying at 09:40 made +$2,692, at 09:45 +$1,734, at 10:00 +$439.
- **The 5-min 200-bar average doesn't improve it:** +$108 a trade above it, +$95 below. On its own the side says nothing (+19 vs
  +18 bps from 09:35 to the close), and breaks through it and bounces off it have no edge.

The small-candle fade is log only because its result since the report depends on reading QQQ at exactly 10:00: deciding at 09:50,
09:55, 10:10 or 10:15 lost −$0.5k to −$1.3k on the same 13 days.

### Other tickers: neither rule carries over

52 other tickers, Nov 2024 – Dec 23 2026, rules unchanged:

| | SPCX | 52 others | Same trade on every day | Others positive | Positive in 2024–25 and 2026 | t > 2 |
| --- | --- | --- | --- | --- | --- | --- |
| Red day + gap up | +$100 a trade | −$12 (6,945 trades) | −$13 | 15 | 7 | 0 |
| Small-candle QQQ fade | +$110 a trade | −$17 (8,462 trades) | −$15 | 12 | 3 | 0 |

- Red day + gap up was positive in both periods on PLTR (+$32 a trade, t 1.8), HOOD, CRCL, NET, CRWD, TSLA and SNOW. A ticker's
  2024–25 result did not predict its 2026 result (rank correlation +0.05), and the widest-range stocks did worst (−$21 a trade).
- The small-candle fade was positive in both periods on CIFR, QBTS and BE.
- The quiet-day fade lost −$15.6k over 1,896 trades on 15 other tickers.

So the default is specific to SPCX: a habit of this stock, or luck. New trades are the only clean test left.

### Added to the ten-ticker book

(Book with BE both ways. With BE buying only, the default since 2026-12-26: SPCX adds +$2,664; section 25 of the ten-ticker doc.)

Asked 2026-12-25: what adding SPCX does to the P&L of the 12-rule ten-ticker book
([ten_ticker_intraday_rules_dec_2026.md](ten_ticker_intraday_rules_dec_2026.md)). Same settings as the book: at most 3 trades a day,
$10k each, not compounded, 15 bps (or 1 cent + 5 bps when more), slots filled by entry time, then rank. SPCX's rank is 1.0.
2026-06-23 (SPCX's first tradable session) to 2026-12-23. Percentages are simple returns on $30k (3 slots), not annualized.

**It would have added $3,512 (+11.7 points) with no deeper drawdown. That is hindsight: the rule was picked on the same months.**

| Sizing | Book | With SPCX | Change | Max drawdown |
| --- | --- | --- | --- | --- |
| Plain | +$15,612 (+52.0%) | +$19,124 (+63.7%) | **+$3,512 (+11.7 pts)** | −$1,758 (−5.9%) → −$1,201 (−4.0%) |
| Idle slot on two-trade days | +$19,187 (+64.0%) | +$21,287 (+71.0%) | +$2,100 (+7.0 pts) | −$1,631 (−5.4%) → −$1,312 (−4.4%) |
| Three-trade days doubled* | +$29,062 (+96.9%) | +$36,605 (+122.0%) | +$7,543 (+25.1 pts) | −$1,802 (−6.0%) → −$1,330 (−4.4%) |
| Both* | +$32,637 (+108.8%) | +$38,768 (+129.2%) | +$6,130 (+20.4 pts) | −$2,016 (−6.7%) → −$1,431 (−4.8%) |

*Doubling uses up to $60k on three-trade days; on $60k these returns halve (+48.4% → +61.0%, +54.4% → +64.6%).

By month, plain sizing:

| | Jun (from 23rd) | Jul | Aug | Sep | Oct | Nov | Dec (to 23rd) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Book | +$2,107 (+7.0%) | +$2,582 (+8.6%) | +$1,525 (+5.1%) | +$22 (+0.1%) | +$3,592 (+12.0%) | +$4,148 (+13.8%) | +$1,636 (+5.5%) |
| With SPCX | +$2,107 (+7.0%) | +$2,113 (+7.0%) | +$2,477 (+8.3%) | +$1,793 (+6.0%) | +$4,267 (+14.2%) | +$4,290 (+14.3%) | +$2,077 (+6.9%) |

- **Where the gain comes from:** SPCX's own 32 trades made +$3,206 (+1.0% a trade). The other $306 is luck: the 9 trades it pushed
  out happened to lose money. On a fourth slot of its own SPCX adds just the $3,206. Ranked 0.5 or last it adds $3,470.
- **Fit:** its daily results don't move with the book's (correlation −0.03).
- **Doubling:** the larger gain comes from 11 more three-trade days (44 → 55), so it leans harder on the rule holding up.
- **A year ahead, plain sizing:** about −$1,000 (−3.4 pts) if the rule has no edge, +$3,500 (+11.5) at half its past average,
  +$6,900 (+23.0) at all of it. No edge is realistic: the rule averaged −0.12% a trade on 52 other tickers.
- **Open:** this run's 2020–2026 book total is $95,330, about $1,000 below the sizing report's. The gap is all in 2020 and not
  explained; 2021–2026 agree, so the comparison here isn't affected.

**Decision: not in the live book. Paper first, decide after the Feb 9 2027 report.** The live config is unchanged.
Script: `analysis_scripts/ten_ticker_intraday_dec_2026/spcx_book.py`, output `logs/stock_pattern_20261212/spcx_book_out.txt`.

### Paper plan

- Trade the default unchanged at $10k until the Feb 9 2027 report. At the recent pace that is about 7–8 trades: an early check,
  not proof. Record the 09:35 fill against the bar's close.
- Log the small-candle fade, with the size of QQQ's move, and the quiet-day fade. Drop the quiet-day fade if its next 10 trades
  lose money overall.
- No engine trades this rule yet.

## 18. ANT since its listing: buy the session

Asked 2026-12-25: find the pattern that works on ANT (Anthropic, listed 2026-11-19), picked on the recent weeks and tested on the
earlier ones. Data to 2026-12-24: 25 sessions, 20 tradable (from Nov 24, once the daily range has three days of history; the
half-days Nov 27 and Dec 24 are not traded). $10k a trade, not compounded, net of 15 bps. ADR = mean daily range of up to 20 prior sessions.
(The study was run by Claude, which Anthropic makes.)

**Default (user's choice): buy 09:35, sell the close, on paper only.**
- **Trade:** every full session, buy at the 09:35 close and sell at the close. Long only, no stop, never overnight.
- **Result:** +$5,654 on 20 trades, +$283 a trade, 80% won, t 2.9, worst day −$571.
- **Status:** not proven. Five weeks of a rising stock, and it loses on other tickers and other new listings.

Scripts (in `analysis_scripts/intraday_pattern_dec_2026/`) and outputs (`logs/stock_pattern_20261212/`):

| Script | What it does | Output |
| --- | --- | --- |
| `ipo_weeks.py ANT 2026-11-19 2026-12-14` | profile, rules of other tickers, 740-rule search picked on the recent sessions | `ipo_weeks_ANT*_out.txt` |
| `ipo_buy_the_session.py` | stress test, the first weeks of 18 other listings | `ipo_buy_the_session_out.txt` |
| `buy_the_session_tickers.py` | 53 other tickers, hot streaks | `buy_the_session_tickers_out.txt` |
| `buy_the_session_refine.py` | up / flat / down days, 21 refinements | `buy_the_session_refine_out.txt` |

### How ANT moves

- First open $111.50, low near $74 on Nov 25, last close $157.05. Session moves add up to +47%, overnight gaps to −7%.
- Nearly all of the session gain comes after 10:00 (+48%; the first 30 minutes −1%). The daily range is mostly 6–14%.
- The first bar says nothing about the rest of the day (rank correlation 0.00 earlier, +0.02 recent).

### Picked on the recent sessions, tested on the earlier ones

| Rule | Recent (Dec 14–23) | Earlier (Nov 24 – Dec 11) | All |
| --- | --- | --- | --- |
| **Buy 09:35, sell the close** | +$2,043 / 8 | +$3,611 / 12 | **+$5,654 / 20** |
| The same, only if QQQ is up at 09:35 | +$1,077 / 5 | +$1,758 / 8 | +$2,835 / 13 |
| Gap's way, 09:35 to the close | +$1,569 / 8 | −$2,332 / 12 | −$764 / 20 |
| QQQ's way, 09:45 to the close | +$1,823 / 8 | −$1,781 / 12 | +$42 / 20 |
| SPCX's default (section 17) | +$563 / 2 | +$34 / 1 | +$596 / 3 |

- The 15 best recent rules made +$1,676 each there and +$160 on the earlier sessions. Picked on the last week only (Dec 17–23), the
  15 best lost $386 each earlier; buying the session held up either way.
- **Luck:** with each day's direction made random, the best of the 740 rules does as well 5% of the time. Borderline.

### Stress test

- **Robust to details:** +$4,439 without Dec 18 (its biggest day), +$2,700 without the best three, +$5,154 at 40 bps. Buying at 09:45
  made +$5,421, at 10:00 +$4,674, at 12:00 +$3,577.
- **Buy and hold made more** over the same span: about +$8,900 on $10k.

### Up, flat and down days

Flat = the close within 0.25 ADR of the 09:35 fill. Averages from the fill, before costs; $ net.

| Day | Days | $ a trade | Total | 10:30 | 12:00 | Close | Worst point |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Up | 12 | +$521 | +$6,248 | +2.5% | +3.1% | +5.4% | −0.9% |
| Flat | 6 | +$77 | +$464 | −0.8% | −1.6% | +0.9% | −3.8% |
| Down (Dec 10, 22) | 2 | −$529 | −$1,058 | −1.4% | −3.3% | −5.1% | −6.1% |

- **The edge is that ANT recovers from its dips.** Below the fill at 10:30 it closed below it on 3 of 9 days, at 12:00 on 4 of 8. On the
  53 other tickers it is 74% and 81%. Above the fill at 12:00 ANT never closed below it (12 days).
- Selling at noon when below still cost money: from there to the close it gained $194 on average.
- Two down days are too few to learn from, and the rule has not been through a real decline.

### Refinements: none beats the plain rule

| Change | ANT | Worst day | 53 others, $ a session against the plain rule |
| --- | --- | --- | --- |
| **Plain rule** | **+$5,654** | −$571 | |
| Take profit at 0.5 ADR | +$5,601 | −$571 | −$5 |
| Out at 12:00 if down > 0.25 ADR | +$5,105 | −$555 | +$1 |
| Stop at the entry once up 0.3 ADR | +$5,018 | −$571 | −$1 |
| Stop 0.5 ADR | +$4,020 | −$769 | $0 |
| Out at 10:30 if below the entry | +$3,107 | −$625 | $0 |
| Skip if QQQ is down at 09:35 | +$2,835 | −$487 | +$8 |
| Stop at the first bar's low | +$2,224 | −$414 | +$2 |
| Skip if the first bar is red | +$2,180 | −$571 | +$12 (−$11 → +$2 a trade, t 2.1) |

Stops sell the dips ANT recovers from, so risk is set by size: the worst dip was −8.6% on a 5-min close (Dec 4, closed +2.7%).

### Other tickers: it doesn't carry over

53 others (the 52 of section 17 and SPCX), Nov 2024 – Dec 23 2026, and 18 other listings:

| | ANT | 53 others | Others positive | Both periods | t > 2 |
| --- | --- | --- | --- | --- | --- |
| Every day | +$283 a trade | −$11 (26,236 trades) | 10 | 4 (CRWD, SNDK, ALAB, APP) | 0 |
| Only if QQQ is up at 09:35 | +$218 a trade | −$5 (12,673 trades) | 21 | 9 | 0 |

- Nearest to a lead with QQQ up: CRDO +$53 a trade (t 1.9), SNDK +$50, ALAB +$40. A few this good are expected by luck in 53 tickers.
- **Hot streaks don't last:** after 20 sessions like ANT's (above +$4,000, 70%+ won) the next one made +$25 (135 trades, 48% won, t 0.3;
  −$8 in 2026).
- **Other listings:** sessions 4–25 lost $706 on average, 4 of 18 were positive and none matched ANT. The two above +$1,500 (CRCL,
  CAVA) both lost over their next 20 sessions.

### In the ten-ticker book

(Book with BE both ways. With BE buying only, the default since 2026-12-26: ANT adds +$4,535; section 25 of the ten-ticker doc.)

`ten_ticker_intraday_dec_2026/ant_book.py` (output `ant_book_out.txt`): the current 12 rules, 20 sessions Nov 24 – Dec 23, 3 slots of
$10k, % of $30k. These are the sessions the rule was found on, so the gains are hindsight.

| | ANT trades | P&L | Return | Change | Max drawdown | Worst day |
| --- | --- | --- | --- | --- | --- | --- |
| Book | | +$4,696 | +15.7% | | −$1,169 | −$657 |
| 10:30, no book trade that day | 1 | +$4,690 | +15.6% | −$5 | −$1,169 | −$657 |
| 10:30, 0 or 1 book trades | 9 | +$5,841 | +19.5% | +$1,146 | −$1,509 | −$657 |
| 10:30, any free slot | 14 | +$6,204 | +20.7% | +$1,509 | −$1,740 | −$998 |
| 09:35 every day, in the 3 slots | 20 | +$8,955 | +29.9% | +$4,259 | −$754 | −$694 |
| 09:35 every day, own 4th slot | 20 | +$10,349 | +25.9% of $40k | +$5,654 | −$694 | −$694 |

- **Fits on paper:** correlation with the book +0.21; the book made +$381 on ANT's 4 losing days.
- **A slot every day is expensive:** ANT enters before the 10:00 rules and pushed out 6 book trades worth +$1,395. The book on 2 slots
  made +$23,255 in 2026 against +$30,137 on 3. With no edge, ANT in the 3 slots would cost about $11,000 a year; it needs about $43 a
  trade before costs to pay for its slot.
- **Only on days without a trade does almost nothing:** that is known at 10:30, when the last rule can fire, and happened on 36 of 246
  sessions in 2026. Waiting until 10:30 every day cuts ANT's own total from +$5,654 to +$3,471.
- If it proves out, give it a 4th slot rather than a share of the three.

### Decision (2026-12-25): paper first, wait for a consolidation

User's call: ANT has run hard, so no live money until it has consolidated; paper trade it meanwhile.
- **Why it matters:** the Dec 24 close ($157.05) is the highest yet, 92% above the Nov 24 one, so the rule has only been seen in a rise.
- **Longest pause so far:** 6 sessions without a new closing high (Dec 7–14). The rule made +$683 there, +$114 a trade against +$355 on
  the other 14: still positive, but weaker, and far too short to settle it.
- **Suggested test for "has consolidated"** (judgment, not tested): 10 sessions in a row without a new closing high, with the paper
  trades in that stretch adding up to a gain. If they lose, the profit was the uptrend, not the rule.

### Paper plan

- Trade the default unchanged at $10k from Mon Dec 28; record the 09:35 and closing fills against the bars.
- **Stop** if 10 new trades add up to a loss, or if ANT closes below the entry on 4 of the next 5 days it is below it at noon (the
  recovery habit is gone). These limits are judgment, not tested.
- Rerun `ipo_weeks.py` and `ant_book.py` in mid January, with about 35 sessions. Paper only, outside the book's slots; no engine trades it yet.

## 19. VLO in 2026: no intraday rule

Asked 2026-12-26: VLO's intraday and overnight gains and range; do the patterns of the last three months hold earlier in 2026; does
switching rules at the daily MA20 / MA50 work; do the best rules of January – June last. SIP 5-min bars to 2026-12-24, half-days not
traded, $10k a trade, 15 bps, dividends left out. Its real cost is nearer 6–10 bps (section 20.4); not rerun at that cost.

**Nothing holds: VLO stays out of the book.** One rule to watch on paper: a small gap down, buy 09:35, sell the close.

| Script (`analysis_scripts/intraday_pattern_dec_2026/`) | What it does | Output (`logs/stock_pattern_20261212/`) |
| --- | --- | --- |
| `ticker_character.py VLO` | overnight / intraday / range by month, the session since Sep 25 against earlier | `ticker_character_VLO_out.txt` |
| `ipo_weeks.py VLO 2025-12-29 2026-09-25 --min 10 [--cost 5]` | 4,664 rules picked on the recent sessions, tested on the earlier ones | `ipo_weeks_VLO_out.txt`, `ipo_weeks_VLO_5bps_out.txt` |
| `ma_switch.py VLO` | a rule for each side of the MA20 / MA50 | `ma_switch_VLO_out.txt` |
| `top_fifth_rules.py VLO` | the best fifth of January – June, later and in 2020–25 | `top_fifth_rules_VLO_out.txt` |

### 19.1 How VLO moves

| 2026 | VLO | QQQ |
| --- | --- | --- |
| Total | +124.5% ($162.79 → $365.53) | +10.8% |
| Open → close, compounded | +62.0% (54% of days up) | −3.2% |
| Close → open, compounded | +38.6% (58% up; January alone +29.2%) | +14.5% |
| ADR, year / last 20 sessions | 3.55% / 2.90% | 1.56% / 1.88% |

- The intraday gain was positive in 9 of 12 months, February to September in a row. It is not strong statistically (t 1.6): buying every
  open and selling every close made about +$5,400 before costs, +$1,700 after.
- The range is small next to the book's names (BE about 8%), which leaves little after costs.

### 19.2 The last three months against earlier in 2026

- Since Sep 25 (62 sessions) the intraday gain stopped (+0.5% summed, +53.5% before) at about the same range (3.75% against 3.50%).
- **VLO began to move with QQQ in October:** daily correlation −0.15 before, +0.35 since.

| | Recent (Sep 25 – Dec 23) | Earlier (Jan 2 – Sep 24) |
| --- | --- | --- |
| QQQ's first-bar direction, 09:35 to the close (best recent rule) | +$2,969 / 62 | −$7,855 / 182 |
| 15 best recent rules, average | +$2,150 | −$3,116, 1 of 15 positive |
| 15 best earlier rules, average | −$920, 1 of 15 positive | +$3,314 |

- Following QQQ lost in 8 of the first 9 months and made about $1,000 in each of October, November and December.
- Rank correlation of the rules between the two periods +0.05; 7% of rules made money in both, luck gives 6%. At 5 bps the same.

### 19.3 Switching at the daily MA20 / MA50 fails

Side = yesterday's close against the average; 14 rules and "no trade" on each side, picked on one period and traded on the next.

| Picked on → traded on | MA20 | MA50 | Best single rule, no switch |
| --- | --- | --- | --- |
| Jan 2 – Sep 24 → recent | −$3,598 | −$95 | −$95 |
| 2020–25 → 2026 | −$1,903 | −$2,489 | $0 (no trade) |
| Re-picked every year, 2021–26 | −$15,470 | −$15,058 | −$11,751 |

- The same labels moved to random dates did as well or better in most runs. Monthly re-picking lost $16–31k; MA20 against MA50 −$13,157.
- **The averages missed the change:** VLO broke its MA20 on Oct 26 and its MA50 on Oct 28, weeks after it began to follow QQQ. It crosses the
  MA20 about 26 times a year and the MA50 15 times.
- Buying below the MA20 made +$2,955 on 36 trades to Sep 24, then −$530 recently and −$7,585 over 2020–25.

### 19.4 The best fifth of January – June does not last

4,760 rules with 15+ trades in each half; the best fifth by $ a trade = 952 rules, +$23 a trade in January – June.

| Those 952 rules | Jul–Sep | Oct–Dec | Jul–Dec | Luck, Jul–Dec (5–95%) |
| --- | --- | --- | --- | --- |
| Still in the best fifth | 39% | 20% | 30% | 24% (14–36%) |
| Made money | 48% | 28% | 34% | 25% (14–42%) |
| $ a trade (all rules −$15) | −$2 | −$22 | −$12 | |

- 90 rules were in the best fifth in all three periods (luck: about 55; 90 or more in 13% of draws). Only 3% of them made money over 2020–25.
- **The one to watch: gap down of at most 0.25 ADR, buy 09:35, sell the close.** +$69 / +$51 / +$40 a trade in the three periods, +$3,190 on 57
  trades in 2026; 2020–25 +$912 on 369 trades (+$2 a trade, 2 of 6 years positive), so about breakeven outside 2026's rally.
- Buying after a strong close on an up day also lasted (+$2,907 / 87) but lost $12,672 over 2020–25: dropped.

## 20. MPC in 2026: moves like VLO, one dip rule for paper

Asked 2026-12-26: the VLO analysis (section 19) on MPC; which rules made money in 2026; what does MPC really cost to trade. SIP 5-min bars to
2026-12-24, half-days not traded, $10k a trade, dividends left out. Sections 20.2–20.3 use 15 bps, the later ones the measured cost.

**Picking rules by recent results fails, as on VLO. One rule goes to paper, not the book: yesterday closed below its MA8 and today opens lower,
buy 09:35, sell 14:00.** +$49 a trade in 2026 and +$22 over 2020–25 after 5 bps, but luck can't be ruled out.

| Script (`analysis_scripts/intraday_pattern_dec_2026/`) | What it does | Output (`logs/stock_pattern_20261212/`) |
| --- | --- | --- |
| `ticker_character.py`, `ipo_weeks.py`, `ma_switch.py`, `top_fifth_rules.py` | as in section 19 | `<script>_MPC_out.txt`, `ipo_weeks_MPC_5bps_out.txt` |
| `best_rules_by_cost.py MPC 3\|5\|7` | rules that made money in 2026 and in 2020–25 at each cost, against luck | `best_rules_MPC_<cost>bps_out.txt` |
| `spread_check.py MPC VLO XOM AAPL` | quoted spread and the spread trades paid | `spread_check_MPC_out.txt` |
| `gap_down_buy.py 5` | buy every gap down, 09:35–14:00, on 8 tickers | `gap_down_buy_out.txt` |

### 20.1 How MPC moves

| 2026 | MPC | VLO |
| --- | --- | --- |
| Total | +125.2% ($162.62 → $366.17) | +124.5% |
| Open → close, compounded | +69.7% (56% of days up, 10 of 12 months) | +62.0% |
| Close → open, compounded | +32.7% (58% up) | +38.6% |
| ADR, year / last 20 sessions | 3.41% / 2.95% | 3.55% / 2.90% |

- **It is VLO's trade:** daily correlation 0.89 in 2026, 0.88 over 2020–25. Holding both is close to one bet.
- **The whole intraday gain is in the first 30 minutes** (+76.8%; 10:00 to the close −4.0%). Buying the open and selling 10:00 is not tradable:
  2026 +$4,423 after 5 bps, 2020–25 −$131 (−$15,001 after 15 bps), and the open has the widest spread of the day.

### 20.2 Recent against earlier, and MA20 / MA50 switching: both fail

- The 15 best rules since Sep 25 averaged −$3,029 on the earlier sessions (none positive); the 15 best earlier rules −$905 recently (1 positive).
  At 5 bps −$1,840 (3 positive) and −$735 (2). MPC began to follow QQQ: correlation −0.08 before, +0.34 since.
- Re-picked every year over 2021–26: no switch −$4,811, MA50 −$10,207, MA20 −$18,951.

### 20.3 The best fifth of January – June does not last

- 29% of those 954 rules stayed in the best fifth in July – December (luck 23%, 14–35%): +$17 a trade, then −$12 (all rules −$15).
- At 5 bps they averaged −$2 a trade after June (all rules −$5): the lower cost lifts every rule, not the picking.

### 20.4 What MPC costs to trade

Median of up to 14 random days, July – December 2026, first 20 seconds after each time.

| | Quoted 09:35 | Paid 09:35 | Quoted 14:00 | Paid 14:00 |
| --- | --- | --- | --- | --- |
| MPC | 31 bps ($1.25) | 7–12 bps | 10 bps ($0.35) | 3–4 bps |
| VLO | 30 bps ($1.01) | 10–15 bps | 9 bps ($0.31) | 3–5 bps |
| XOM | 7.5 bps | 2–3 bps | 1.9 bps | 0.6–0.9 bps |
| AAPL | 2.4 bps | 1–2 bps | 1.0 bps | 0.3–0.6 bps |

- **Round trip 09:35 → 14:00 on MPC: about 5–8 bps** (half of each spread), about 21 bps if both orders cross the full quote. So 15 bps was too
  strict and 1–5 bps slightly low; use limit orders near the middle. "Paid" = 2 × |trade − mid|, median to size-weighted; small sample.
- Section 19 used 15 bps for VLO, whose cost is about the same as MPC's. It has not been rerun.

### 20.5 Rules that made money

- After 5 bps 1,641 of 4,770 rules (34%) made money in 2026; random day directions give 35%, and a best rule at least as good as the real one
  ($4,530) in 63% of draws. 361 also made money over 2020–25.
- The ones that make sense together buy a gap down at 09:35 and sell 14:00 (after 5 bps):

| Buy the gap down when | 2026 | Won | Since Sep 25 | 2020–25 | Years up | $ a trade, all years, 3 / 5 / 7 bps |
| --- | --- | --- | --- | --- | --- | --- |
| Always | +$3,308 / 103 | 61% | −$172 | +$6,097 / 674 | 4/6 | +$14 / +$12 / +$10 |
| Yesterday's body was over half its ADR | +$2,562 / 40 | 72% | −$166 | +$4,536 / 253 | 4/6 | +$26 / +$24 / +$22 |
| The gap is over 0.25 ADR | +$2,307 / 47 | 70% | −$9 | +$6,015 / 290 | 3/6 | +$27 / +$25 / +$23 |
| **Yesterday closed below its MA8** | +$2,126 / 43 | 70% | +$211 | +$6,401 / 296 (57% won) | 4/6 | +$27 / +$25 / +$23 |

- They share trades: don't add them up.
- **Below MA8 by year, 5 bps:** 2020 +$3,206, 2021 −$485, 2022 −$1,464, 2023 +$1,922, 2024 +$747, 2025 +$2,476, 2026 +$2,126. Half of the 2020–25
  gain is 2020.
- **Luck not excluded:** over 2020–26 random directions give a best rule as strong as the real best in about 1 of 4 to 1 of 3 draws, and
  the rule was picked after seeing all the years.
- **Other tickers, every gap down, 5 bps:** the refiners agree (VLO +$4,963 in 2026 and +$3,382 over 2020–25, PSX +$2,841 and +$1,997); XOM, CVX,
  COP, SLB and QQQ lost over 2020–25. MPC and VLO are one bet, so the refiners are weak confirmation.
- VLO's paper rule (gap down of at most 0.25 ADR, 09:35 to the close) made +$639 on MPC in 2026 but lost in every year 2020–24 (15 bps).

### 20.6 Decision (2026-12-26): paper only

- **Signal:** yesterday's close below the average of the last 8 closes (yesterday's included), and today's open below yesterday's close.
- **Trade:** buy $10k at 09:35 with a limit near the middle of the quote, sell 14:00. No stop or target was tested. Buys only, about 4 trades a month.
- Log the fills against the 09:35 and 14:00 bar closes: the cost decides whether it is worth a slot. Not in the ten-ticker book.

### 20.7 In the ten-ticker book: a fourth slot or nothing

Added to the 12-rule book (BE buys only, 3 slots, $10k a trade, not compounded; MPC pays 7 bps). A 09:35 trade takes its slot before the 10:00
rules, whatever its rank. `analysis_scripts/ten_ticker_intraday_dec_2026/add_ticker_book.py MPC --cost 7`, output `add_MPC_book_out.txt`.

| | 2026 | Change | 2020–25 | Change |
| --- | --- | --- | --- | --- |
| Book | +$33,094 | | +$65,509 | |
| MPC shares the 3 slots | +$33,777 | +$683 (H2 +$119) | +$66,683 | +$1,173 |
| MPC on a 4th slot | +$35,134 | +$2,040 | +$71,044 | +$5,535 |

- In 2026 it pushed out 13 trades worth +$1,906 (CRWV, QBTS, MRNA, SNDK, APP); it earns $47 a trade, the book $79.
- It moves on its own (daily correlation +0.06 in 2026, +0.13 over 2020–25). The gain from sharing is below zero in 33% of resamples.

## 21. FTNT: buy the gap down, sell the close

Asked 2026-12-26: FTNT's intraday move in 2026, and rules that capture most of it and are stable in earlier years. SIP 5-min bars to
2026-12-24, half-days not traded, $10k a trade, not compounded.

**Default (2026-12-26, paper): FTNT opens more than 0.25 ADR below yesterday's close: buy 09:35, sell the close.** ADR = mean high − low of the last
20 sessions. No other condition, no stop or target, buys only. After 8 bps +$3,549 on 46 trades in 2026 (+$77 a trade, 39% of the open-to-close
gain), +$26 a trade over 2020–25, +$14 over 2016–19, up in 8 of 11 years. The first version took any gap down (21.2); the cutoff is in 21.7.

| Script (`analysis_scripts/intraday_pattern_dec_2026/`) | What it does | Output (`logs/stock_pattern_20261212/`) |
| --- | --- | --- |
| `ticker_character.py`, `ma_switch.py` | as in section 19 | `<script>_FTNT_out.txt` |
| `best_rules_by_cost.py FTNT 3\|5\|8` | 4,732 rules in 2026 and 2020–25, against luck | `best_rules_FTNT_<cost>bps_out.txt` |
| `drift_rules.py FTNT [--cost] --others ...` | the buy rules by year, share captured, random days, 16 other tickers | `drift_rules_FTNT_out.txt` (8 bps) |
| `drift_rules_2016.py FTNT PANW CSCO [--cost]` | the same rules on 2016-01 – 2019-09, not used to find them | `drift_rules_2016_out.txt` (8 bps) |
| `gap_size.py FTNT` | the gap down buy by smallest gap traded | `gap_size_FTNT_out.txt` |
| `spread_check.py FTNT CRWD [--times] [--start] [--end]` | trading cost | `spread_check_FTNT_out.txt`, `spread_check_FTNT_2022_26_out.txt`, `spread_check_FTNT_close_out.txt` |

### 21.1 How FTNT moved in 2026

- Total +154.7%: open → close +134.6% (57% of days up, t 2.2; May alone +48.4%), overnight +8.6%. ADR 3.97%, last 20 sessions 5.2%.
- **Cost:** 5–8 bps a round trip in the second half of 2026 (trades at 09:35 paid a 9–15 bps spread, at the close about 1), 2–3 bps from mid 2022 to
  mid 2026; 14 days each. 2016–21 not measured. Plan with 8 bps.

### 21.2 The buy rules, 09:35 to the close

$ a trade; 2026 after 8 bps, earlier years after 3 bps.

| Buy when | 2026 | Share of the 2026 open → close gain | 2020–25 | 2016–19 | Years up |
| --- | --- | --- | --- | --- | --- |
| Every day | +$5,638 / 245 (+$23) | 62% | +$10 | −$1 | 8/11 |
| First 5-min bar up | +$5,300 / 127 (+$42) | 58% | +$16 | +$1 | 9/11 |
| Open below yesterday's close (first default) | +$4,398 / 128 (+$34) | 48% | +$19 | +$7 | 10/11 |
| Both conditions | +$4,231 / 74 (+$57) | 46% | +$30 | +$1 | 9/11 |

The gap down rule by cost, the same in every year:

| Cost | 2026 | 2020–25 (648 trades) | 2016–19 (427) | Years up |
| --- | --- | --- | --- | --- |
| 3 bps | +$5,038 (+$39) | +$12,102 (+$19) | +$3,013 (+$7) | 10/11 (2018 down) |
| 8 bps | +$4,398 (+$34) | +$8,862 (+$14) | +$878 (+$2) | 8/11 (2017, 2018, 2022 down) |

- **Gap size** (5 bps): over 0.25 ADR +$80 a trade in 2026 (46) and +$27 over 2020–25 (259, 6 of 6 years); smaller gaps +$13 (82) and +$10 (390).
  On 2016-01 – 2019-09 (8 bps) gaps over 0.25 ADR made +$14 a trade (+$1,732 / 128, 2017 −$1,001), smaller ones −$8: the larger gaps are the
  only version with a real profit there.

### 21.3 How much to trust it

These checks were made on the first version, any gap down; 21.7 has the default's own numbers. The default was not checked on other tickers.

- **Better than luck so far:** the best rule's t over 2020–26 is matched in about 8% of random draws (MPC about 1 in 4 to 1 in 3).
- **Weaker on unseen years:** 2016-01 – 2019-09 gave +$6 a trade at 3 bps, +$1 at 8 bps. Expect $7–20 a trade, not $34.
- **Mostly FTNT's own drift:** as many random days did as well in 22% of draws in 2026 and 7% over 2020–25. If the drift stops, so does the rule.
- **Not a general rule:** about zero on average on 15 other stocks and QQQ.
- **Slower lately, and a few days carry it:** +$276 on 31 trades since Sep 25; 2026 without its 5 best days +$1,872.
- Worst fall since late 2019 −$3,355, in 2026 −$1,354 (8 bps).
- Picking rules by January – June or by the last months, and switching at the MA20 / MA50, fail as on VLO and MPC.

### 21.4 Decision (2026-12-26): default rule, on paper

- Trades about 45 times a year. Not in the ten-ticker book and not in the live config; sharing the book's three slots costs money (21.5).
- Log for each trade: the 09:35 fill against the bar close, the gap in ADR, and whether the first bar was up. Track the 10:35 rule of 21.6 next to it.

### 21.5 In the ten-ticker book: not in the three slots

Same setup as 20.7, FTNT at 8 bps. `add_ticker_book.py FTNT` (`-biggap`, `-firstup`, `-1030`), outputs `add_FTNT*_book_out.txt`.

| FTNT version | 2026, sharing 3 slots | 2026, 4th slot | 2020–25, sharing | 2020–25, 4th slot | $ a trade, 2026 |
| --- | --- | --- | --- | --- | --- |
| Any gap down | −$482 | +$4,398 | +$5,403 | +$8,862 | +$34 |
| **Default, gap over 0.25 ADR** | −$183 | +$3,549 | +$3,034 | +$6,768 | +$77 |
| First bar up too | −$921 | +$4,231 | +$6,076 | +$8,509 | +$57 |
| Gap down, bought 10:30 if a slot is free | +$749 | – | +$4,373 | – | +$9 (trades taken) |

- The default pushed out 16 trades in 2026 worth +$3,240 and made +$3,058 on the 43 it took. On its own slot: +$36,643 (+91.6% on $40k), drawdown
  unchanged at −$1,977.
- Any gap down pushed out 40 trades in 2026 worth +$4,389 ($110 each: CRWV 12, MRNA 8, SNDK 7, QBTS 6, ASTS 6, RGTI 1) and made +$3,907 on the 125
  it took. All three slots were already used on 43 of its 128 signal days.
- With its own slot, any gap down: 2026 becomes +$37,492 (+93.7% on $40k, against +110.3% on $30k), drawdown −$1,977 → −$2,492. Correlation +0.17; on the book's
  losing days FTNT lost too (−$1,570 / 40).

### 21.6 Buying later, after the book's own entries

Asked: buy a dip instead, to stay out of the 09:35 – 10:30 overlap. `intraday_pattern_dec_2026/dip_buy.py FTNT`: 120 rules, bought 10:35 – 14:30, sold at the
close, 5 bps; dips below the day's high, the open or yesterday's close, at once or on the turn, by context. Output `dip_buy_FTNT_out.txt`.

**Dips in general fail; one rule fits the book and goes on the paper list:** yesterday's close below the average of the last 20 closes (MA20), and after
10:30 the price is at least 0.3 ADR below the day's high: buy, sell the close.

| | Trades | Alone | $ a trade | Added to the book, free slots only |
| --- | --- | --- | --- | --- |
| 2026 | 70 | +$1,587 | +$23 | +$1,703 (48 fit, none pushed out) |
| 2020–25 | 524 | +$9,797 | +$19 | +$7,865 (498 fit) |
| 2016-01 – 2019-09 | 283 | −$1,647 | −$6 | not tested |

- Up in every year 2020–26, in 2 of the 4 before.
- **Hardly a dip:** it fires on most days below the MA20, usually at 10:35. Asking for 0.5 ADR lost $434 in 2026, 0.75 ADR made $16.
- The 15 best rules of 2020–25 averaged −$8 a trade in 2026 and −$11 in 2016–19; 7 of 113 rules were positive in all three periods (luck 1%, 0–14%),
  none with more than +$12 a trade in any of them.
- Waiting costs part of the move: buying every day in 2026 made +$26 a trade from 09:35, +$14 from 10:35, +$4 from 11:30.
- Book test: `add_ticker_book.py FTNT-dip --cost 5` (`FTNT-dip-gapdown`: 0.1 ADR below yesterday's close on a gap down, −$395 in 2026).

### 21.7 Why gaps over 0.25 ADR

Buy 09:35, sell the close, after 8 bps:

| Smallest gap | 2016–19 | 2020–25 | 2026 | Years up |
| --- | --- | --- | --- | --- |
| Any | +$1 / 409 | +$14 / 648 | +$34 / 128 | 8/11 |
| 0.10 ADR | +$1 / 272 | +$17 / 467 | +$50 / 92 | 9/11 |
| 0.15 | +$13 / 225 | +$18 / 391 | +$73 / 73 | 10/11 |
| 0.20 | +$21 / 178 | +$25 / 313 | +$87 / 61 | 9/11 |
| **0.25** | +$14 / 132 | +$26 / 262 | +$77 / 46 | 8/11 |
| 0.30 | +$9 / 107 | +$21 / 224 | +$89 / 35 | 9/11 |
| 0.35 | +$14 / 78 | +$23 / 182 | +$93 / 30 | 9/11 |
| 0.50 | +$14 / 50 | +$45 / 105 | +$130 / 16 | 9/11 |

- **Not a lucky number:** every cutoff from 0.15 to 0.5 made money in all three periods. 0.20 did a little better than 0.25; the difference is noise, so
  the default stays at the cutoff chosen before this check.
- Smaller gaps are about breakeven: +$10 a trade in 2026 (−$571 in its second half), +$5 over 2020–25, −$8 over 2016-01 – 2019-09.
- The default by year: 2016 +$1,607, 2017 −$1,001, 2018 +$1,091, 2019 +$180, 2020 −$51, 2021 +$1,715, 2022 +$1,365, 2023 +$1,903, 2024 −$45,
  2025 +$1,881, 2026 +$3,549. Won 65% in 2026, 59% over 2020–25; since Sep 25 +$1,148 / 12; 2026 without its 5 best days +$1,310.
- On an idle slot of its own the any-gap version makes more in total (+$4,398 against +$3,549 in 2026).

### 21.8 The up waves: first bar up after a 200-day retake

Asked 2027-01-01: a better intraday or dip rule for FTNT's two up waves, May 7 – Oct 16 (+88%) and Nov 26 – Dec 30 2026 (+59%). `ten_ticker_intraday_dec_2026/ftnt_up_waves.py` (output
`logs/stock_pattern_20261212/ftnt_up_waves_out.txt`), $ a trade at $10k after 8 bps, trades in brackets. The waves were picked with hindsight.

**Decision: the gap down stays the default. "First bar up within 40 sessions of a 200-day retake" is logged on paper beside it, outside the fourth slot.**

The watched rule: FTNT closed back above its 200-day average in the last 40 sessions (after 5+ of the 20 closes before were below it), yesterday's close is above the 20, 50 and 200-day averages, no gap down
over 0.25 ADR, the first 5-min bar is up: buy 09:35, sell the close.

| Rule | 2020–25 | Jan 1 – May 6 | Wave 1 | Between | Wave 2 |
| --- | --- | --- | --- | --- | --- |
| Buy every day | +$4 (1,495) | −$7 (86) | +$46 (113) | +$14 (28) | +$50 (21) |
| Default: gap down over 0.25 ADR | +$21 (265) | +$16 (16) | +$82 (23) | +$268 (5) | +$31 (2) |
| First bar up | +$11 (756) | −$18 (52) | +$86 (50) | +$72 (15) | +$89 (12) |
| First bar up, no gap down | +$4 (618) | −$17 (43) | +$93 (31) | −$23 (11) | +$89 (12) |
| … retake in the last 20 sessions | +$54 (54) | +$109 (3) | +$217 (4) | −$442 (1) | +$83 (10) |
| … retake in the last 20, above all three averages | +$60 (46) | +$109 (3) | +$217 (4) | none | +$79 (8) |
| **… retake in the last 40, above all three averages** | +$30 (74) | +$109 (3) | +$175 (10) | none | +$88 (10) |
| … above all three averages, no retake | +$3 (242) | +$109 (3) | +$73 (26) | none | +$88 (10) |
| … gap up over 1 ADR, today or in the last 5 sessions | +$60 (46) | −$129 (5) | +$243 (5) | none | +$280 (4) |
| … retake or gap up over 1 ADR, last 20 | +$29 (163) | −$7 (17) | +$215 (12) | −$442 (1) | +$89 (12) |

| All years | Trades | Total | A trade | Without the best tenth | With the default: total | 2026 |
| --- | --- | --- | --- | --- | --- | --- |
| Default alone | 311 | +$9,156 | +$29 | −$18 (since 2025 +$20) | +$9,156 | +$3,549 |
| First bar up, no gap down | 715 | +$5,476 | +$8 | −$33 | +$14,631 | +$6,527 |
| Retake 20, above all three | 61 | +$4,574 | +$75 ± 25 | +$31 | +$13,730 | +$5,378 |
| **Retake 40, above all three** | 97 | +$5,180 | +$53 ± 21 | +$14 | +$14,336 | +$6,498 |
| Gap up over 1 ADR, last 5 | 60 | +$4,430 | +$74 ± 37 | +$7 | +$13,586 | +$5,239 |
| Retake or gap up, last 20 | 205 | +$7,797 | +$38 ± 16 | −$11 | +$16,953 | +$6,626 |

- **Dips don't work:** 10:00 to 13:30, under yesterday's close or 0.3 ADR under VWAP, are about zero or lose over 2020–25. The best in wave 1, 0.3 ADR under VWAP at 12:30 in an uptrend, made +$103 there (11 trades) and −$18 over 2020–25.
- **Over half of wave 2 came overnight** (+$2,583, against +$2,234 during the day), out of reach of any intraday rule.
- **The gap down rule earned its 2020–25 profit on days when the first bar was up too** (+$42, 138 trades; −$1 on the other 127), but in 2026 the other 14 days made +$985. Not added as a filter.
- **Luck is not excluded.** The best of these conditions comes up by chance in about 2% of time shifts, but some 35 were tried over three rounds on the same data; for the conditions of the first round it was 14%.
- **Only FTNT so far.** On 14 other tickers the retake rules made −$2 (20 sessions) and +$8 (40). The big gap up did better there: +$58 a trade (722), positive in 2020–24, 2025 and 2026, though most of it from 2026.

**In the book** (`ftnt_retake_book.py`, flat $10k, to Dec 30, without the midday dip; BE with its old rule in both lines):

| 3 slots + fourth slot | 2020–25 | 2026 | Total | Deepest drop 2020–25 | 2026 |
| --- | --- | --- | --- | --- | --- |
| Now | +$80,244 | +$47,904 | +$128,148 | −$3,885 | −$1,723 |
| FTNT with both rules in the fourth slot | +$81,538 | +$49,466 | +$131,004 | −$4,683 | −$1,723 |

- **+$2,856 in 7 years**, −$480 to +$6,100 when the days are resampled; about +$2,150 after the midday dips it blocks. Its 2026 gain came in May and June; −$245 since Jun 23, when SPCX joined the slot.
- In the 3 main slots: +$115 to +$828 in 2026 and −$1,888 to +$342 over 2020–25 by priority, with a deeper drop. Not worth it.
- **Next:** the logger has it as two watched lines, sessions 1–20 and 21–40 after the retake, so both windows are tested. Look at it with the fourth slot after Feb 9 2027. The window of the Nov 24 retake runs to about Jan 25.

## 22. One shared fourth slot for SPCX, FTNT and MPC

Asked 2026-12-26. Each of the three paper rules costs or adds little inside the ten-ticker book's three slots (sections 17, 20.7, 21.5) and would leave a slot of
its own idle most days. Here they share one extra $10k slot, one trade a day, next to the unchanged book (12 rules, BE buys only, not
compounded). Costs: FTNT 8 bps, MPC 7, FTNT after 10:30 5, SPCX and the book 15. SPCX has trades only since 2026-06-23.
Script: `analysis_scripts/ten_ticker_intraday_dec_2026/fourth_slot.py`, output `logs/stock_pattern_20261212/fourth_slot_out.txt`.

**Changed the same day: CRWD joined as second in line, behind SPCX, when DELL took its place in the book (section 23).**

**It works better than any of them alone: +$7,221 in 2026 with a smaller drawdown for the whole book. Paper trade it as one unit.**

| Fourth slot used by | 2026 | Trades | $ a trade | Days used | 2020–25 | Drawdown 2026, whole book |
| --- | --- | --- | --- | --- | --- | --- |
| Nobody | | | | | | −$1,977 |
| FTNT (gap down over 0.25 ADR) | +$3,549 | 46 | +$77 | 19% | +$6,768 | −$1,977 |
| FTNT, MPC | +$5,046 | 83 | +$61 | 34% | +$11,152 | −$1,692 |
| SPCX, FTNT | +$5,861 | 72 | +$81 | 29% | +$6,768 | −$1,977 |
| **SPCX, FTNT, MPC** | **+$7,221** | 105 | +$69 | 43% | +$11,152 | −$1,692 |
| … and FTNT after 10:30 when free | +$8,136 | 145 | +$56 | 59% | +$17,638 | −$1,692 |
| Only the book's own signals that found no slot | +$1,326 | 29 | +$46 | 12% | +$3,567 | −$2,338 |

- **They rarely clash:** more than one of the three signalled on 15 days of 2026. The priority order hardly matters: +$7,160 to +$7,930 in 2026 over all six.
- **By year:** 2020 +$1,573, 2021 +$1,419, 2022 +$152, 2023 +$3,636, 2024 +$520, 2025 +$3,852, 2026 +$7,221 (9 of 12 months up).
- **Beside the book:** correlation +0.11 in 2026 (+0.27 over 2020–25); −$27 on the book's losing days, +$2,147 on days it did not trade.
- **Return:** 72% on the slot's $10k in 2026, about 19% a year over 2020–25. Book and slot together +$40,315 = 100.8% on $40k, the book alone 110.3%
  on $30k.
- **Not independent evidence:** all three rules were found on these years, and SPCX gives $3,206 of 2026 from 32 trades. Without the 5 best days 2026 is +$4,419.
- **Sizing:** the book's idle-slot and doubling rules don't change and don't count this slot's trade, which stays at $10k (section 22.4 of the ten-ticker doc).
- **FTNT after 10:30 stays out for now:** −$79 since Jun 23 as a filler, and it lost over 2016–19 (21.6).

### Paper plan

- One trade a day at 09:35: SPCX's red day + gap up (sell 12:00), else CRWD's gap down over 0.5 ADR with the first bar up (sell the close; section 23), else FTNT's gap down over 0.25 ADR (sell the close), else MPC's gap down below its MA8
  (sell 14:00). Log every signal, also the ones that lose the slot, and the fills against the bar closes.
- The log: `analysis_scripts/paper_slot/paper_log.py log` after the close (it catches up on missed days), `report` for the totals; it also follows ANT
  (section 18) and FTNT after 10:30 (21.6). See its [README](../../analysis_scripts/paper_slot/README.md).
- Decide after SPCX's Feb 9 2027 report: real money only if the slot is profitable by then and the 09:35 fills are close to the assumed costs.

## 23. DELL: big gap + first bar up, and a 10:00 short

Asked 2026-12-26: DELL's intraday move in 2026, a pattern that catches most of it, and its place next to the ten-ticker book. SIP 5-min bars to 2026-12-24,
half-days not traded, $10k a trade, not compounded, DELL at 7 bps a round trip. DELL is listed under this symbol since 2018-12-28.

**Decision (2026-12-26): DELL takes CRWD's place in the book's 3 slots, CRWD moves to the shared fourth slot (SPCX > CRWD > FTNT > MPC), the sizing rules stay.**

| DELL's rules, one trade a day, the earliest | Entry | Exit |
| --- | --- | --- |
| Opens more than 0.25 ADR away from yesterday's close, up or down, and the first 5-min bar closes above its open | buy 09:35 | 14:00 |
| Closed in the top 30% of yesterday's range and is below today's open at 10:00 | short 10:00 | the close |

| Script | What it does | Output (`logs/stock_pattern_20261212/`) |
| --- | --- | --- |
| `ticker_character.py`, `ma_switch.py`, `best_rules_by_cost.py`, `spread_check.py` with `DELL` | as in sections 19–21 | `*_DELL*_out.txt` |
| `intraday_pattern_dec_2026/dell_rules.py --others ...` | the best rules by year, on Jan–Sep 2019, nearby settings, 14 other tickers | `dell_rules_out.txt` |
| `ten_ticker_intraday_dec_2026/dell_book.py` | next to the book: 3 slots, fourth slot, own slot | `dell_book_out.txt` |
| `… dell_swap.py --rules gap short` | DELL in place of each of the 11 tickers | `dell_swap_*_out.txt` |
| `… dell_crwd_swap.py` | DELL for CRWD, CRWD in the fourth slot | `dell_crwd_swap_out.txt` |
| `… dell_sizing.py` | the same with idle money and doubling | `dell_sizing_out.txt` |

### 23.1 How DELL moved in 2026

- Total +193.4%: open → close +102.6% (52% of days up), overnight +44.8%. The first 30 minutes made +81.7%, 10:00 to the close +11.5%. ADR 5.7%.
- Follows QQQ more since Sep 25: correlation of the open → close moves 0.73, before 0.42.
- **Cost:** 5–7 bps a round trip in the second half of 2026 (09:35 trades paid 7–11 bps, the close about 2), 3–4 bps from 2022 to mid 2026.

### 23.2 The rules

The short is counted only when the short-sale restriction allows it. That and the days around the 2021 VMware spin-off are why it is lower here than in `dell_rules_out.txt`.

| Rule | 2026 | 2020–25 | Jan–Sep 2019 (not used in the search) |
| --- | --- | --- | --- |
| **Gap + first bar up, 09:35–14:00** | +$8,723 / 70 (+$125, 67% won) | +$1,636 / 372 (+$4) | −$822 / 29 |
| **Strong close, short 10:00 – close** | +$2,628 / 33 (+$80) | +$2,815 / 226 (+$12) | +$11 / 27 |
| Both | +$10,874 / 98 | +$5,740 / 570 | |
| Red day + below the open at 09:45, buy to the close | +$3,059 / 59 | +$9,175 / 311 | −$618 / 41 |
| Buy every day, 09:35 – close | +$3,786 / 245 | −$7,216 | −$252 |
| First bar's way, 09:35 – close | +$8,417 / 244 | −$2,678 | −$928 |

- The gap buy made 107% of the 2026 open → close gain on 29% of the days; without its 5 best days +$4,993, drawdown −$899.
- **Mostly a 2026 rule:** it lost in 2020–22 and made $600–1,500 a year in 2023–25. 4,780 rules were tried; luck alone finds a 2026 winner this strong about 1 time in 7.
- **The short** is less touchy: 09:45, 10:15 and 10:30 also worked in both periods. On other tickers it loses.
- **The red-day buy is out:** it needs exactly 09:45 (+$28 a trade in 2020–25, +$4 at 09:35, +$5 at 10:00), and lost $115 / 9 since Oct 26.
- **Oct 26 – Dec 24**, with DELL down 19%: gap buy +$2,788 / 14 (11 won), short +$168 / 4.
- FTNT's gap down buy loses on DELL over 2020–25; MA20 / MA50 switching and the best fifth of January – June fail as on the other tickers.

### 23.3 Next to the book

Four slots, book rules and costs as in section 22, nothing added.

| Plan | 2026 | 2020–25 | Drawdown 2026 | Worst day 2026 |
| --- | --- | --- | --- | --- |
| Before: 12-rule book + SPCX > FTNT > MPC | +$40,314 | +$76,661 | −$1,692 | −$1,093 |
| DELL last in the fourth slot | +$43,955 | +$80,350 | −$1,500 | −$1,288 |
| DELL added to the book, nobody out | +$46,715 | +$79,476 | −$1,723 | −$1,288 |
| DELL for CRWD, CRWD gone | +$48,492 | +$76,867 | −$1,723 | −$1,288 |
| **DELL for CRWD, fourth slot SPCX > CRWD > FTNT > MPC (chosen)** | **+$48,366** | **+$80,244** | −$1,723 | −$1,288 |

- Against before, by year: 2020 −$780, 2021 +$560, 2022 +$220, 2023 +$1,932, 2024 +$1,448, 2025 +$203, 2026 +$8,052. Since Jun 23 +$4,147, since Oct 26 +$1,630.
- **CRWD fits the fourth slot:** 11 signals in 2026 and 57 before, all of them still traded; it displaces 10 FTNT trades in 2026.
- **Against "DELL last" it is a bet on 2026:** the same over 2020–25, +$4,411 in 2026. For a near copy (CRWD last) the lead over both periods is below zero in 31% of resamples.
- Swapping out another ticker is worse: PLTR +$7,360 in 2026 but −$1,504 over 2020–25, BE +$6,794 / −$9,224, SNDK −$4,261 in 2026.

### 23.4 With idle money and doubling

The rules of 22.4 of the ten-ticker doc, unchanged: they count and add to the trades in the 3 slots, DELL's included; the fourth slot's trade stays at $10k.

| Plan | 2026 | 2020–25 | Drawdown 2026 | Worst day 2026 | Sharpe 2026 | Average cash 2026 |
| --- | --- | --- | --- | --- | --- | --- |
| Before | +$64,358 | +$118,711 | −$2,941 | −$1,510 | 5.07 | $32.4k |
| DELL last in the fourth slot | +$67,998 | +$122,400 | −$2,819 | −$1,704 | 5.30 | $34.8k |
| **Chosen** | **+$78,573** | **+$126,565** | −$3,084 | **−$2,598** | 5.02 | $38.2k |
| Chosen, nothing added to DELL's own trade | +$73,206 | +$126,284 | −$3,307 | −$2,119 | 4.87 | $35.8k |

- More profit mainly because more money is used: three-trade days 70 → 100 in 2026. The return for the risk doesn't improve.
- $10k added on three-trade days earned +$113 without DELL and +$86 (the others) / +$74 (DELL's trade) with it; idle money on DELL days earned about nothing.
- **Worst day, Nov 19:** DELL, SNDK and CRWV lost together, doubled. DELL trades the same gap mornings as the 10:00 rules.
- **The mock engine doubles less than this table:** only the trades that opened with the third one, not all three (`third_trade`, plan section "Adding to open positions"). 23.5 compares the two.

### 23.5 Which doubling method: all three trades, or only those just opened

`doubling_method.py`, on the chosen book. The study adds $10k to all three trades when the third fires. The mock engine adds only to the trades that opened together with the
third one, and nothing after 10:00. **Decision (2026-12-26): the mock keeps its method.** No method clearly makes more at the same risk.

| On three-trade days | 2026 | 2020–25 | Drawdown 2026 | Worst day 2026 | Worst 5% of days 2026 | Sharpe 2026 | Peak cash |
| --- | --- | --- | --- | --- | --- | --- | --- |
| No doubling (idle money only) | +$50,249 | +$85,589 | −$1,706 | −$1,672 | −$941 | 5.11 | $40k |
| All three, $10k each (the study) | +$78,573 | +$126,565 | −$3,084 | −$2,598 | −$1,511 | 5.02 | $70k |
| All three, $7.5k each | +$71,492 | +$116,321 | −$2,707 | −$2,270 | −$1,344 | 5.07 | $62k |
| **Just opened, until 10:00 (the mock)** | **+$71,490** | **+$111,121** | −$2,928 | −$2,119 | −$1,380 | 4.89 | $70k |
| Just opened, also at 10:30 | +$74,871 | +$112,071 | −$2,928 | −$2,119 | −$1,380 | 5.05 | $70k |
| Only those open before | +$53,951 | +$100,083 | −$2,687 | −$1,767 | −$1,130 | 4.82 | $60k |

- **All three at $10k makes the most because it puts in more money:** +$7,082 over the mock's method in 2026 (5–95%: +$1,177 to +$12,935) and +$15,444 in 2020–25, with a worst
  day about $480 worse.
- **At about equal risk they tie:** all three at $7.5k makes the same in 2026. Its lead in 2020–25 comes from 2020–22; in 2023–25 it is slightly behind.
- **Each extra $10k earned more in the trades just opened:** +$130 in 2026, against +$95 over all three and +$31 in the trades already open.
- **Adding at 10:30 too** is the only version ahead of the mock's at practically the same risk, but +$3,381 of it is 2026, on 15 days, and it was picked from ten versions on the
  same data. Worth following before changing anything.
- Sharpe is about 5 for all of them, no doubling included: doubling adds size, not edge.

### 23.6 Where it runs

- **Engine** (branch `hgtp-additions`): two rule types, `gap_first_bar_up_long` and `prior_strong_close_short`, an `exit` time per rule, and the book
  `monitor_configs/2026-12-28_hgtp.json`. Its replay takes the same trades as `dell_crwd_swap.py`. DELL has to be added to the bar broadcaster's tickers.
- **Paper log:** CRWD in the fourth slot; DELL's two rules are watched, with quotes. DELL's 55 trades since Jun 23 match the study to the cent.
- **The shorts need the restriction check:** two SNDK shorts of April 2025 (+$2,358) that a freed slot seemed to allow were restricted. `dell_book.refillable` leaves such
  signals out; `add_ticker_book.py` and `fourth_slot.py` don't check it.
- Review after SPCX's Feb 9 2027 report, with the fourth slot. If the gap buy is not making money by then, take DELL out of the 3 slots first.

## 24. MP: the gains came overnight

Studied 2025-07-01 to 2026-03-31, with the days before and after as tests, at 15 bps (`new_rule.py MP 2025-07-01 2026-03-31`, `steady_rule.py`).

**No rule for the book.** MP rose overnight and fell during the day: +245% overnight in the stretch (about +116% without the 60% gap of 2025-07-10), −58% open to close, down in 7 of 9
months. The split held outside it too: before / after, nights +0.32% / +0.23% a day, days −0.13% / −0.21%. Daily range 6.7%.

| Best rules of the stretch, $ a trade (trades) | Stretch | Before | After |
| --- | --- | --- | --- |
| Gap over 0.5 ADR, fade it 10:30–14:00 | +$140 (19) | −$4 (167) | −$67 (30) |
| Closed in the bottom 20% yesterday, buy 09:35 to the close | +$124 (42) | −$5 (265) | −$14 (44) |
| Downtrend, MP and QQQ the same way at 09:45, follow | +$170 (24) | +$40 (232) | −$33 (49) |
| All rules in the top 5% of the stretch | +$91 | −$2 | −$21 |

Random data gave a best rule as good in 88% of runs.

**One lead, not adopted:** in an uptrend, after a close in the top 20% of yesterday's range, short 09:35–14:00. +$72 (78) before, +$127 (16) in the stretch, +$178 (3) after; all +$85 ±$29 (97 trades,
66% right), 6 of 7 years up. But it ranked only 171st of 3,608 rules in the stretch, was picked with every period in view, and loses $24 a trade on the 12 book tickers. The simple test still open: holding
MP overnight.

## 25. GS: too small a move

Studied 2026-05-01 to 2026-10-31 at 5 bps (`new_rule.py GS 2026-05-01 2026-10-31 --bps 5`).

**No rule.** The price went $924 to $894: +38% overnight, −30% open to close, with every month from June to October down during the day. The daily range is only 2.6%, a third of the book tickers'.

| $ a trade (trades) | 2020–24 | 2025 | Jan–Apr 2026 | Stretch | Nov–Dec 2026 |
| --- | --- | --- | --- | --- | --- |
| Best of the stretch: downtrend, closed in the top 30% yesterday, short 09:35–12:00 | −$17 (82) | −$25 (15) | +$1 (6) | +$45 (13) | +$64 (9) |

- Nov 5 made $620; the other eight trades of Nov–Dec lost about $5 each. Luck alone does as well in 11%.
- The steadiest rule, fading the 09:45 move in a downtrend until 14:00, made +$17 a trade (389); JPM, MS and BAC +$18, +$6 and +$4.
- **5 bps is too low for early entries.** Quoted spreads: 17 bps at 09:35, 15 at 09:45, 12 at 10:00, 9 at 10:30, 6 at 14:00, 3 at the close. A round trip from 09:35–09:45 costs about 10–12 bps, which leaves
  little of a $17 edge.

## 26. LABU: one lead, wide spreads

Studied 2026-03-01 to 2026-10-31 at 30 bps (spread 46 bps at 09:35, 15 at the close; `LAB_FILL=1 new_rule.py LABU 2026-03-01 2026-10-31 --bps 30`).

**No rule.** $172 to $247: +26% open to close, +14% overnight, daily range 7.9%.

| Best rules of the stretch, $ a trade (trades) | Stretch | Before | After |
| --- | --- | --- | --- |
| Strong close, down at 09:45, short to 12:00 | +$183 (19) | −$54 (175) | −$212 (4) |
| Uptrend, fade yesterday's big day 09:45–12:00 | +$161 (18) | −$47 (112) | no trades |
| Fade yesterday's big day 09:45 to the close | +$124 (42) | +$10 (244) | −$149 (5) |
| All rules in the top 5% of the stretch | +$79 | −$21 | −$97 |

Random data gave a best rule as good in 87% of runs.

**The lead, found in hindsight:** buy 09:35 to the close after an open-to-close fall over 0.8 ADR: +$62 ±$50 (154 trades), but 91% of it came in 2025–26 (2020–24 +$8), the worst trade lost $1,673 and the
deepest fall was $4,875. It made money on 10 of the 12 book tickers, about +$29 a trade: "buy weakness after a down day", as one fixed rule for many tickers, is the test worth doing (compare BE, section
18 of the [hindsight doc](rule_selection_hindsight_dec_2026.md)).

**Two data fixes.** LABU's 1-for-20 reverse split of 2023-12-04 was missing from the split list. And 75 of the stretch's 170 days were dropped because a 5-min bar had no trade; `LAB_FILL=1` carries the last
price through such bars. It is off by default, so no other study changes.

## 27. Midday entries: only the dip in an uptrend

Entries every half hour from 12:00 to 14:30 ET (9:00–11:30 Pacific), about 40 signals, on LABU, MP, GS and the 12 book tickers, sold at 15:00, the close or a 0.3 ADR stop. Costs: 10 bps, LABU 20, DELL 7, MP
6, GS 5. Scripts `midday_rules.py` (the search) and `midday_dip.py` (the dip rule).

**No general midday edge.** The best rules of LABU, MP and GS in their own stretches look like luck (25–52%), and at each entry time the ten best rules of 2020–24 averaged about zero in 2025–26.

**One rule stands out: buy the dip in an uptrend.** Close and MA20 above a rising MA50, and the price more than 0.3 ADR below the day's VWAP: buy, sell at the close.

| Entry, ET (Pacific) | All, $ a trade | 2020–24 | 2025 | 2026 |
| --- | --- | --- | --- | --- |
| 12:00 (9:00) | +$20 (727) | +$4 | +$31 | +$58 |
| **12:30 (9:30)** | **+$32 (798)** | +$11 | +$44 | +$74 |
| 13:00 (10:00) | +$21 (780) | $0 | +$11 | +$89 |
| 13:30 (10:30) | +$19 (806) | +$7 | +$19 | +$54 |
| 14:00 (11:00) | +$20 (829) | +$10 | +$1 | +$72 |
| 14:30 (11:30) | −$3 (873) | −$6 | −$13 | +$23 |

- **Expect about $20 a trade,** not $32: 12:30 is the best of six similar times.
- **It is recent:** 2020–24 made little at any time. The best 5 days are 44% of the profit; June 9, 2026 alone made $3,928 on ten tickers.
- Buying any uptrend ticker at 12:30, dip or not, loses $5 a trade, so the dip matters.

### 27.1 By ticker, 12:30

| Ticker | $ a trade (trades) | Total | | Ticker | $ a trade (trades) | Total |
| --- | --- | --- | --- | --- | --- | --- |
| ALAB | +$153 (25) | +$3,834 | | CRWV | +$91 (13) | +$1,177 |
| DELL | +$39 (84) | +$3,286 | | QBTS | +$50 (22) | +$1,104 |
| BE | +$46 (71) | +$3,250 | | MP | +$16 (66) | +$1,078 |
| RGTI | +$121 (23) | +$2,789 | | LABU | +$15 (68) | +$1,034 |
| APP | +$41 (62) | +$2,570 | | PLTR | +$9 (53) | +$483 |
| ASTS | +$55 (35) | +$1,923 | | MRNA | +$4 (63) | +$262 |
| CRWD | +$19 (94) | +$1,784 | | GS | −$5 (89) | −$479 |
| SNDK | +$46 (30) | +$1,385 | | | | |

**The ranking is weak evidence.** Differences this large come up by chance in 29% of shuffles, and a ticker's rank in 2020–24 said nothing about its rank since.

### 27.2 With the book and the fourth slot

ALAB, APP and BE fit best: DELL dips on 43 of its 84 days while the book already holds or shorts it, and RGTI adds little. The first of ALAB, APP, BE that dips is bought, one a day, unless it is still held.
Flat $10k a trade, 2020 to 2026-12-30:

| | Total | Deepest fall | Sharpe | Dip trades (2026) | Dip profit | 5–95% range |
| --- | --- | --- | --- | --- | --- | --- |
| Book | +$106,391 | −$3,248 | 2.30 | | | |
| Book + dip in an unused book slot | +$112,734 | −$3,405 | 2.40 | 106 (13) | +$6,343 | +$1,756 to +$11,257 |
| Book + fourth slot | +$128,148 | −$3,885 | 2.46 | | | |
| **… + dip when the fourth slot is free** | +$134,009 | −$3,935 | 2.54 | 89 (16) | +$5,861 | +$1,590 to +$10,422 |
| … + dip in a slot of its own | +$135,950 | −$3,935 | 2.55 | 124 (24) | +$7,802 | +$3,050 to +$12,558 |

- **It fits the fourth slot because it comes later.** The other four enter at 09:35, so it can't take their place. The slot is free at 12:30 on 67% of days, also after SPCX's 12:00 exit.
- **It trades seldom and in bursts:** 7, 5, 11, 10, 14, 26 and 16 trades a year from 2020 to 2026. Of the $5,861, $4,611 came in 2025–26.
- **The three tickers were picked on these same trades,** so the +$66 a trade is flattering.
- **Steadiness check for new rules: passes, narrowly.** Without its best tenth of trades +$14 a trade (+$47 since 2025), 10 of 12 half-years in profit. On all 15 tickers it fails: −$14.

### 27.3 Decision (2026-12-31): paper, fifth and last user of the fourth slot

- The slot's order is SPCX, CRWD, FTNT, MPC, then the dip (ALAB, APP, BE) at 12:30 if the slot is free.
- **Its results are counted apart,** so the February decision on the first four rules (section 22) is not mixed up with a new rule.
- Review after 30 trades. In the fourth slot that is about two years at 2026's pace, so don't expect an early answer.

### 27.4 Shorts from 13:00 to 14:45 ET: nothing (2026-12-31)

About 2,500 short rules, entered every 15 minutes from 13:00 to 14:45 ET (10:00–11:45 Pacific), on the same 15 tickers, 2020 to 2026-12-30, without shorts under the short-sale restriction. Same costs, no borrow
fee. Script `midday_shorts.py`.

**No short here is worth trading.** Before costs, shorting at these hours makes about zero; the best rule of the search is matched by random data in 44% of runs.

| $ a trade | 2020–24 | 2025 | 2026 |
| --- | --- | --- | --- |
| Short every day at 13:00, to the close | −$8 | −$15 | −$17 |
| All short rules | −$10 | −$10 | −$11 |
| Top 5% of rules, picked on 2020–24 | +$2 | $0 | −$12 |
| Each ticker's five best rules to 2025 | | | −$9 |
| Downtrend, ticker and QQQ both down on the day, 13:45 to the close | +$6 | +$28 | +$2 |
| Downtrend, over 0.3 ADR below VWAP, 13:45 to the close | −$14 | +$92 | +$22 |

- **The dip buy has no mirror:** shorting a downtrend ticker over 0.3 ADR above VWAP lost $3 to $21 a trade at every entry time.
- The last two rows, shorting weakness in a downtrend, come closest: both +$8 a trade over all years (1,381 and 407 trades), 1.3 and 0.7 errors from zero.
- **Don't short an uptrend ticker far below VWAP:** −$78 a trade at 13:00 in 2026. That is the setup the dip rule buys.

## Caveats

- Fills at exact 5-min closes. Market orders at 09:35 and stops on SNDK / CRWV / MRNA will slip; the 20 bps rows are the
  safer planning numbers.
- About half the drive trades are shorts; borrow at 09:35 is assumed.
- Many variants were tried on the same two years (79 wave rules, 14 fallbacks, 20 consolidation combinations, ~40
  win-rate variants, 60 early-feature buckets). Only results that were chosen on 26H1 and held on 26H2 and 2025 are treated
  as findings.
- The 10:00 volume + gap follow trades 86–161 times a period across the five tickers: enough to take seriously, not to size up.
- SNDK and CRWV listed in 2025; their history is under two years and can't be checked against 2020–2024. The 19-ticker
  win-rate list was picked in June 2026.
- Consolidation cut points come from 26H1, so section 8's 2025 numbers are not fully out of sample.
- Section 13's conditions were chosen using both 2025 and 2026; their only out-of-sample test is 2020–2024 on other tickers,
  where they cut losses but don't make money.

## Next steps

- [ ] Paper-trade the drive + 10:00 handover on SNDK and CRWV (sections 13–14), small size, stop at about −$2k per ticker; log the 10:00
      fill vs the bar close and short availability; track the daily range of both names.
- [ ] Optionally run AMD's 10:00 volume + gap follow alongside at small size (positive 6 of 7 years, section 12).
- [ ] Rerun `drive_recent_check.py` / `recent_patterns.py` monthly with the new end date to see whether the gap follow holds.
- [ ] Check the 10:00 gap follow on the broad 5-min cache, by daily range, before adding more tickers.
- [ ] Test "daily range decides the rule" on the 177-stock cache with point-in-time ranges.
- [x] Does APP's QQQ rule hold on tickers it wasn't found on (section 16)? No, neither leg: APP-only.
- [ ] Test a short side of APP's rule gated by QQQ's trend (section 16).
- [ ] Paper-trade SPCX's red day + gap up (section 17) unchanged until the Feb 9 2027 report; log the 09:35 fill, the small-candle
      QQQ fade (with QQQ's move size) and the quiet-day fade.
- [ ] After that report, decide whether SPCX joins the ten-ticker book (section 17).
- [ ] Paper-trade ANT's default (buy 09:35, sell the close; section 18) from Dec 28 with its stop limits, outside the ten-ticker book; rerun `ipo_weeks.py` mid January.
- [ ] Go live with ANT only after a consolidation with positive paper trades (section 18), then on a 4th slot.
- [ ] Optional: does a daily trend rule (hold VLO above its MA50) keep most of its 2026 gain with a smaller drop (section 19)?
- [ ] Paper-trade MPC's gap down below the MA8 (09:35–14:00, section 20) and log fills against the bar closes.
- [ ] Paper-trade FTNT's default (gap down over 0.25 ADR, 09:35 to the close; section 21) and, next to it, the 10:35 buy below the MA20 (21.6).
- [ ] Paper-log FTNT's first bar up after a 200-day retake beside the fourth slot (sessions 1–20 and 21–40 apart); decide with the slot after Feb 9 2027 (section 21.8).
- [x] One shared 4th slot for FTNT, MPC and SPCX: better than any alone (section 22).
- [ ] Paper-trade that slot as one unit and decide after SPCX's Feb 9 2027 report (section 22).
- [x] DELL in the book: takes CRWD's place, CRWD goes to the fourth slot (section 23).
- [ ] Put the new book on the mock engine: `hgtp-additions` pushed, its config on the node, DELL in the broadcaster's tickers (section 23.6).
- [ ] Review DELL's gap buy with the fourth slot after Feb 9 2027; out of the 3 slots first if it isn't making money (section 23.6).
- [x] Doubling all three trades or only those just opened: about even at equal risk, the mock keeps the second (section 23.5).
- [ ] Compare adding at 10:30 too with the mock's method on its three-trade days, before any change (section 23.5).
- [ ] Rerun VLO at 5–10 bps, including the gap down buy to 14:00 (section 20.5).
- [ ] If `ticker_lifecycle.py` stays in use as a dashboard: match the engine's selection (bottom 8 on SHORT days, ~17-session window).
- [ ] Paper-trade the midday dip (ALAB, APP, BE at 12:30 ET) as the last user of the fourth slot, totals apart; review after 30 trades (section 27).
- [ ] Optional: hold MP and GS overnight only (sections 24–25); "buy weakness after a down day" as one rule on many tickers (section 26).
