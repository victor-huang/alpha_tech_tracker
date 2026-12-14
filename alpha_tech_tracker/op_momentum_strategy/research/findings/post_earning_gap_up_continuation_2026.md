# Post-Earning Gap-Up Continuation (2026 Q1–Q3)

Do stocks that pop on earnings keep running over the following weeks, and can price, volume, or SEC
fundamentals tell the runners from the faders?

**Short answer:** not reliably. Over the whole set there is no drift after the earnings-day move. The only trait
that clearly marks the big movers is how volatile the stock already was, and that cuts both ways. The fundamental
filter that looked good in Q2/Q3 came out reversed in Q1. What does help is how you exit: a +20% profit target
beats holding to week 8. A stop at the earnings-day low does not.

---

## Data and method

| Item | Detail |
|---|---|
| Releases | 2026-01-01 to 2026-09-30, from the Yahoo earnings calendar (`analysis_scripts/earnings_calendar.py`, cache `market_data/cache/earnings/`) |
| Prices | Alpaca SIP daily bars, split-adjusted (`fetch_daily_bars`, cache `market_data/cache/alpaca_sip_1day-adj_*`), through 2026-11-06 |
| Fundamentals | SEC XBRL company facts via `alpha_tech_tracker/research/sec_fundamentals.py` (cache `market_data/top_performers/sec/`) |
| Universe | Every ticker with a cached earnings calendar and daily bars (~790 tickers), plus a 53-ticker watchlist (below) |
| Reaction session | Release day for a pre-market report; the next session for an after-close or unknown-time report |
| Base price | **Close of the reaction session**, so the earnings-day move itself is excluded |
| Week N return | Close 5×N sessions after the base / base − 1 |
| Gap-up | Reaction-day move (previous close → reaction close) ≥ +10% |
| Runner / fader | Week-8 return ≥ +10% / ≤ −10% |

Watchlist (names that reported a good quarter and popped on day 1): CRCT GDYN INOD IBTA BE DUOT BGS STRL AXTI FROG
FLSY ENPH FEIM ATRO SMTC AGYS BBCP PL GKOS ICHR PUBM SMCI PRCH KFRC NXPI LSCC HYLN PACS EROC WEST HWKN RHI SWBI TXN
AUNA ETON AXON STLN MPWR DELL IDN CORT PLOW VECO LIFE INTC FF SPCX ESTC AIR AEIS HEI CLAR.
Missing: FLSY (no Alpaca daily bars) and FF (no release on Yahoo in the last six months). AUNA files 20-F, so it has
no quarterly SEC data.

Sample sizes: Q2/Q3 had 1,569 releases (788 tickers), of which 196 were gap-ups (44 from the watchlist). Q1 had
770 releases, of which 71 were gap-ups (17 from the watchlist).

---

## 1. No drift after the earnings day (Q2/Q3, all releases)

| Week | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|
| Median % | −0.2 | −0.7 | −1.3 | −1.1 | −0.6 | −0.8 | −1.0 | −0.7 | +0.2 |
| % up | 49 | 47 | 45 | 46 | 47 | 47 | 47 | 48 | 50 |

Big movers such as QMCO (+85% at week 8 after its 06-25 report) and BLZE (+106% after 05-04) are outliers, not a
pattern. Each also had a second report that went the other way: QMCO fell to −14% by week 12 after 08-10, and BLZE
fell −29% by week 8 after 08-03.

The only trait known on the reaction day that separates the big movers is **prior volatility** (ATR20 = average
daily true range over the 20 sessions before the release, as % of price). It predicts the size of the move, not
the direction:

| ATR20 quintile | 0.4–2.4% | 2.4–2.9% | 2.9–3.7% | 3.7–4.9% | 4.9%+ |
|---|---|---|---|---|---|
| Week 8 ≥ +20% | 1% | 2% | 7% | 15% | 21% |
| Week 8 ≤ −20% | 2% | 3% | 6% | 8% | 16% |

A strong first week shows up among the winners, but it comes too late to trade on. Buying at the week-1 close after
a +5% week returns a median −2.8% from there to week 8.

---

## 2. Gap-ups: price and volume traits (Q2/Q3, 196 gap-ups)

Base rates: 30% runners, 23% faders.

| Trait known by the reaction-day close | Run | Fade |
|---|---|---|
| Blow-off: reaction day ≥ +30%, or ≥ +10% more after the open | 16–25% | 32–38% |
| ATR20 ≥ 6% | 20% | **45%** |
| Median dollar volume < $50M a day | 26% | 37% |
| Reaction-day volume ≥ 6× normal | 26% | 33% |
| Gain mostly in the gap (intraday after the open < +3%) | 35% | 20% |

Whether the stock holds its reaction-day low over the next two weeks is the strongest separator after the fact
(the median column is the week-8 return):

| Over the next 2 weeks | Q2/Q3 run / fade | Q1 run / fade | Median, Q2/Q3 |
|---|---|---|---|
| Holds the reaction-day low | 36% / 12% | 31% / 36% | +5.1% |
| Breaks the reaction-day low | 24% / 34% | 23% / 46% | −0.9% |

This is **not an entry signal**: buying at the week-2 close once the low has held returns only about +1% to week 8.
It is also **not a usable stop**; see section 4.

---

## 3. SEC fundamentals: did not hold out of sample

For each gap-up, the quarter it reported was matched from SEC XBRL data (177 of 196 covered in Q2/Q3, 63 of 71 in
Q1). On Q2/Q3, three red flags appeared to mark the faders:

- gross margin < 35%
- negative operating cash flow over the last 12 months
- year-over-year revenue growth ≥ 40%

The hottest numbers faded most: the top fifth by revenue growth (> 39%) or by acceleration (> 11 points) faded
38–44% of the time, against about 15% for the rest. The same thresholds, applied unchanged to Q1, gave the reverse
result:

| | Q2/Q3 all | Q1 all | Q2/Q3 watchlist | Q1 watchlist |
|---|---|---|---|---|
| No red flag: run / fade | 32% / 14% | 29% / **47%** | 33% / 17% | 38% / **50%** |
| Any red flag: run / fade | 25% / 37% | 28% / **24%** | 16% / 53% | **50% / 12%** |

In Q1, low-margin hardware names ran: AXTI +165%, DELL +46%, ICHR +22%, AAOI +73%. Meanwhile, unflagged high-margin
names faded: ENPH, RHI, AXON, PRCH, META, BILL, DECK. The flags mostly tracked which sectors the market favored in
each period (the AI hardware cycle), not a lasting trait. Treat fundamentals as context, not as a filter.

The Q1 market was weaker overall: the median gap-up was −4.9% at week 8 in Q1, against +2.3% in Q2/Q3.

---

## 4. The path to week 8 and exit rules (Q1–Q3, 267 gap-ups, 61 from the watchlist)

Entry is at the reaction-day close. Week-by-week returns are flat across the board; about half of the stocks are up
in any given week:

| Week | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| All: median % | −0.6 | 0.0 | −0.2 | −0.2 | −1.1 | −0.3 | −0.3 | +0.5 |
| Watchlist: median % | −2.7 | −0.9 | −1.4 | −1.0 | 0.0 | +0.3 | +1.9 | −1.7 |
| Watchlist: % up ≥ 10% | 11 | 18 | 23 | 31 | 25 | 30 | 31 | 30 |

**Many faders gave a window to profit first.** Of the watchlist releases that were down 10% or more at week 8,
52% had closed at least 10% up at some point before then (median peak +11%, around day 6). Examples:

| Ticker (report) | Peak before week 8 | Week 8 |
|---|---|---|
| AXTI (Apr) | +47% (week 3) | −25% |
| IDN | +62% (week 5) | −23% |
| SMCI (May) | +45% (week 4) | −22% |
| INOD | +43% (week 4) | −19% |
| SMTC | +40% (week 6) | −11% |
| VECO | +34% (week 6) | −12% |

Peaks cluster at the two ends. Either the stock peaks in week 1 and only falls after that, or it is still climbing at
week 8.

**Exit rules on the watchlist:**

| Rule | Average | Median | Win rate |
|---|---|---|---|
| Hold to week 8 | +3.7% | −1.7% | 46% |
| Take profit at +10% | +1.8% | +10.0% | 74% |
| Take profit at +15% | +2.8% | +15.0% | 67% |
| **Take profit at +20%** | **+4.5%** | +7.0% | 64% |
| Take profit at +30% | +4.7% | +3.5% | 56% |
| Stop at the reaction-day low | +0.4% | −6.1% | 18% |
| +20% target with a stop at the reaction-day low | −0.4% | −4.5% | 28% |

The full 267 show the same ordering, but the average barely moves: holding returns +2.6%, and the targets +1.8% to
+2.7%. Targets mainly turn a coin flip into roughly two wins out of three.

- **A +20% profit target is the best balance.** It catches the spikes that later faded (AXTI Apr, INOD, SMCI,
  SMTC). The cost is capping the big runners; AXTI's Feb +165% becomes +20%.
- **A stop at the reaction-day low is too tight.** Many runners dipped below it before running: AXON (−9% in week
  1, then +50% at week 8), FROG, IBTA, AGYS, LIFE (Aug). Any stop needs to be looser (−15% to −20%) or based on
  time.

Fill model: a target fills at the target price, or at the open when the day gaps above it. A stop fills at the stop,
or at the open when the day gaps below it. A target and stop in the same bar are resolved stop-first.

---

## Caveats

- **Short sample:** three quarters of one year. The Q2/Q3 thresholds were fitted to that data; Q1 is the only
  out-of-sample check.
- **Raw returns:** nothing is adjusted for the market (QQQ).
- **Missing weeks:** releases from late August and September lack weeks 10–12, because the daily bars end
  2026-11-06.
- **Universe bias:** the universe is limited to tickers with a cached earnings calendar, so it leans toward liquid
  names.
- **No estimates data:** analyst estimates, guidance, revisions and short interest are not in the data. These are
  the most likely missing separators.

## Next steps

- Sweep looser stops (−10%, −15%, −20%, a trailing stop after +15%) together with profit targets.
- Re-run on 2025 releases for a second out-of-sample year (the SEC cache and daily bars cover it).
- Pull estimate-surprise and revision data for runners against volatile faders.
- Related idea doc: [`params/ranking_feature_candidates.md`](../params/ranking_feature_candidates.md) #15
  (post-earnings drift). This study does not support its "highly predictive" claim for 2026.

## Scripts

The analysis ran from session scratch scripts, which have since been cleared: `post_earnings_drift.py`,
`drift_features.py`, `gap_up_compare.py`, `gap_up_fundamentals.py`, and `gap_up_paths.py`. They need to be restored
into `analysis_scripts/` before these numbers can be reproduced.
