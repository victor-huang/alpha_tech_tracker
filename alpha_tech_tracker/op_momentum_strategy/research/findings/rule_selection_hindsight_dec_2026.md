# Can we pick the intraday rules that will work? Hindsight in the high-growth book, Dec 2026

Run 2026-12-26 and 27 (sections 9 to 16). Data: SIP 5-min bars, 2020-01-02 to 2026-12-24. $ at $10k a trade, after costs, not compounded. Scripts:
`analysis_scripts/ten_ticker_intraday_dec_2026/` (README there); outputs in `logs/stock_pattern_20261212/*_out.txt` (untracked).

## Summary

- **Nothing in past prices reliably told which rule would work next.** Rules picked for a good last 1–12 months made $122–207 a trade when chosen and −$8 to +$1 in
  the next three months.
- **The process run blind made almost nothing:** tickers and rules chosen on data to 2025-12-31 made +$571 in 2026 on five tickers, +$4,678 on all 20 (7 bps).
- **It is luck, not decay.** On the days of the same months that were not used to choose them, chosen rules already make nothing.
- **There is a small real signal,** about $13 a trade over the average rule: the size of the trading costs.
- **The book's 13 rules:** on 2020–26 they show +$60 a trade, about +$5 after an allowance for luck. ALAB's two rules, SNDK and QBTS hold up best; CRWV and ASTS fail.
- **The daily and weekly charts don't help** to choose between buy and short rules before the open.
- **One rule picked on 2025 alone held up elsewhere:** APP's red-day bounce made +60% on its other five years (section 9). It is within about one error of zero, was singled out
  afterwards, and is weaker than the APP rule already in the book.
- **More tries on the 20 best Nasdaq-100 stocks of 2024 came out the same** (sections 10–15): other picking dates, middle-ranked rules, five years of history, 11 classic setups, groups of
  rules, the daily chart, each ticker's own rules by stage. What was picked made between about −$5 and +$8 a trade the next year, within the noise.
- **Rules belong to the year more than to the ticker:** a rule's own past on a ticker says almost nothing (rank correlation 0.04), its results on the other tickers in the same year do (0.23).
- **Rule of thumb:** intraday trades against QQQ's direction since the open did $7 a trade worse (range 3 to 11).
- **BE has a new short on paper** (section 17): downtrend, yesterday up, opens lower, short 09:45 to the close; +$79 a trade before the stretch it was found on, 15 trades a year.
- **BE's gap-down buy is better after a down day** (section 18): +$232 a trade against +$32 after an up day, and the same way round on all 11 other tickers. Tracked, not yet in the book.
- **Rule cycles can be measured, but there are hardly any** (section 19): 19 health metrics known at the time are worth −$1 to +$7 a trade over the next three months; a made-up $60 on / off cycle
  would show as +$17. A dead rule is noticed after about 20 to 60 trades.
- **So:** no live money on the book from its backtest; the rules stay frozen and the mock run is the test. CRWV and ASTS stay in it (decided 12-26).

## 1. The search space (`rule_pool.py`)

About 5,600 rules a ticker: every signal (gap fade / go / follow / with trend / with the first bar, prior day's move and close in its range, QQQ agree / catch-up / fade,
move so far, trend) x cutoff x entry (09:35, 09:45, 10:00, 10:30) x exit (close, 12:00, 14:00, 0.3 ADR stop) x side x moving-average stage. The book's 13 rules are in it
and give the engine ledger's trades. "Shortlist" = the 15 best rules by t-stat with a correlation of daily P&L under 0.7; "found" = the rule or a near twin is on it.

## 2. Would we have found the 13 rules with less of 2026? (`rule_hindsight.py`)

| Data seen | Found, of 13 | Average chance, top 15 | Top 3 |
| --- | --- | --- | --- |
| 2020–25 only | 5 | 25% | 7% |
| + January 2026 | 5 | 19% | 5% |
| + 3 months | 4 | 29% | 10% |
| + 6 months | 6 | 34% | 13% |
| + the full year | 7 | 41% | 16% |

Chance = over 400 resamples of the days seen; a random rule has about 4%. The rows with 2026 rank on the months of 2026 and want a profit before 2026 as well.

**What the search's three best rules a ticker made afterwards, to Dec 24:**

| Chosen on | $ a trade when chosen | Afterwards | The book's rules, same time |
| --- | --- | --- | --- |
| 2020–25 only | +$98 | +$13 | +$86 |
| + 1 month | +$246 | −$3 | +$84 |
| + 3 months | +$193 | +$1 | +$82 |
| + 6 months | +$183 | −$18 | +$85 |

The book's column is hindsight: its rules were chosen with 2026 seen. The same search at every month start 2023–26 made −$8 to +$1 a trade in the next three months (the average
rule: −$12). The search on 2020–25 alone finds ALAB big-day, APP, MRNA, BE and PLTR; the other eight rules made 78% of the 13 rules' 2026 profit.

**A stability score** (chance of being found with six months, share of profitable half-years, similar settings profitable, share of the 2026 $ a trade there before, luck check) puts
ALAB big-day (72) and APP (68) first and DELL's short (39), CRWV (38) and ASTS (32) last. A version of it known at the time hardly predicted the next three months (−$5 a trade in
the top third, −$14 in the bottom), so it is no way to pick rules.

## 3. The recipe run blind on 2025-12-31 (`blind_pick.py`, `blind_2025.py`)

Nasdaq-100 members that day, top 20% by 2025 return, five drawn with a fixed seed: APP, AMD, FER, ASML, SHOP. The best rule a ticker by 2025's t-stat, profitable before 2025. 7 bps.

| 2026 | P&L / trades | $ a trade | Tickers up |
| --- | --- | --- | --- |
| The five drawn (+$102 a trade when chosen) | +$571 / 163 | +$4 | 3 of 5 |
| All 20 | +$4,678 / 796 | +$6 | 12 of 20 |
| All 20, chosen on 2020–25 as one period | +$13,353 / 612 | +$22 | 15 of 20 |
| All 20, the average rule | −$8,317 | −$7 | 0 of 20 |
| All 20, the best rule of 2026 (hindsight) | +$53,807 / 503 | +$107 | 20 of 20 |

- At 15 bps the five lose $1,588 and the 20 lose $8,429; choosing on 2020–25 falls to +$3 a trade. It was one of four ways tried: a lead, not a result.
- **Best of 2026 in hindsight finds a winner on every ticker,** at about what the book shows for 2026.

**Only tickers whose open-to-close moves made 60%+ of the 2025 gain** (`intraday_share.py`): eight pass (INSM, LRCX, PLTR, KLAC, ALNY, AMAT, FER, SHOP). Five drawn made −$2,416,
all eight −$4,215 (−$17 a trade), the other 12 +$8,893. A year's open-to-close gain doesn't carry to the next: rank correlation −0.44 to +0.12 in five year pairs, 100 names.

## 4. Decay, or never there? (`rule_decay.py`)

29 tickers (the book's 11 and the 20 above), 10 bps. Rules chosen on every other day of six months:

| $ a trade | Chosen 2022–25 | Chosen 2026 |
| --- | --- | --- |
| Days used to choose | +$114 | +$146 |
| **Other days, same months** | **−$5** | **−$3** |
| Months 1–3 after | −$5 | −$3 |
| Months 4–6 after | −$4 | −$11 |

- **No slow fade to catch:** the edge is missing before any time has passed.
- **Small signs when choosing** (difference in the next three months' $ a trade, 5–95%): last two months weaker than the four before −$8 (−14 to −1), last two months lost money
  −$9 (−14 to −2), daily moves shrinking −$8 (−15 to 0), very high $ a trade +$14 (+6 to +22). Nine things were tried, so one may be chance.
- **No help:** how the first 10 trades went. The stock's drift afterwards is worth $44 a trade, but its drift before doesn't predict it.

## 5. The 13 rules on half the days (`half_days.py`)

300 random splits of 2020–26, the whole search on one half. "Left" pulls each rule towards the ticker's average rule by how little the ranking of its rules repeats between halves.

| Rule | $ a trade (trades) | Profitable in both halves | Found | Other half, when found | Left |
| --- | --- | --- | --- | --- | --- |
| ALAB big-day fade | +$246 (44) | 100% | 54% | +$101 | +$57 |
| SNDK gap follow | +$87 (144) | 100% | 70% | +$132 | +$41 |
| ALAB weak-close buy | +$159 (58) | 99% | 37% | +$73 | +$35 |
| QBTS gap + trend | +$120 (67) | 97% | 33% | +$73 | +$30 |
| BE gap-down buy | +$142 (116) | 99% | 46% | +$85 | +$9 |
| DELL strong-close short | +$26 (267) | 98% | 34% | +$8 | +$4 |
| DELL gap + bar up | +$23 (442) | 99% | 24% | +$5 | +$3 |
| APP with QQQ | +$37 (451) | 99% | 37% | +$21 | −$1 |
| RGTI gap + trend | +$137 (58) | 99% | 44% | +$45 | −$2 |
| PLTR gap-down buy | +$109 (85) | 97% | 63% | +$59 | −$3 |
| MRNA QQQ catch-up | +$68 (182) | 100% | 73% | +$48 | −$4 |
| CRWV gap follow | +$28 (137) | 60% | 5% | −$26 | −$12 |
| ASTS gap + trend | +$39 (97) | 51% | 13% | −$7 | −$16 |

Everything the search listed: +$99 on the half used, −$4 on the other. The rules were chosen with all these days seen, so passing is weak evidence and failing is not. "Left" is a
rough estimate for the ticker as a whole and can be too harsh on one good rule. **Sections 2 and 5 disagree on most rules** (APP, MRNA, BE, PLTR), which shows how thin the evidence is.

## 6. DELL's 4,880 rules month by month, 2025–26 (`rule_turns.py`)

![DELL's rules by month](rule_turns_DELL_2025_2026.png)

- **They flip, they don't fade.** Short rules making money: 86% in November 2026, 11% in December. The share follows DELL's open-to-close move that month (correlation +0.75 for
  buys, −0.74 for shorts), and that move says nothing about the next month's (+0.04).
- **A quarter's best 5% of rules:** +$6 a trade the month before it, +$153 / +$183 / +$115 in it, +$47 / +$20 / +$20 after.
- **Same as shuffled days:** a winning month is followed by another 48% of the time either way; average streak 1.9 months.
- DELL's gap rule made $3,713 of its $8,723 of 2026 in May and June.

## 7. The daily and weekly charts (`chart_regime.py`)

Buys when the trend is up and shorts when it is down, less the reverse, $ a trade, 29 tickers 2020–26:

| Trend | Difference (5–95%) |
| --- | --- |
| Above MA20 | +$2 (−5 to +8) |
| Above MA50 | −$1 (−8 to +6) |
| MA20 over MA50 | −$4 (−10 to +3) |
| 20% swing, once confirmed | $0 (−6 to +6) |
| Above the 10-week average | $0 (−6 to +6) |
| 10-week average rising | −$1 (−9 to +7) |
| The same 20% swings with their true turning points (hindsight) | +$67 (+58 to +75) |

- Choosing each month's rules on past days with the same trend made −$4 to −$6 a trade in the next month, against −$2 without the chart.
- On DELL in 2025–26 alone buys made about +$11 in uptrends and −$10 in downtrends; it doesn't repeat on the others.
- **More than half of DELL's two big up waves came overnight** (April–October 2025: +130%, +39% open to close, and buy rules still lost $2 a trade).

## 8. What this doesn't cover

- The 11 tickers were picked with 2025–26 in view, so the book's hindsight is larger than measured here.
- The search is mechanical, by t-stat; ours used judgment. Only price, gap, prior-day, QQQ and trend rules were tested: no news, earnings, order flow or options data.
- The blind test is one year; FER has usable bars only from September 2025.

## 9. A rule picked on one year that held up on the others: APP's red-day bounce (`why_rules_fade.py`, `app_red_day_bounce.py`)

**The rule:** yesterday closed below its open and APP is above today's open at 09:45: buy, sell the close. It ranked second of APP's five best different rules on **2025 alone** (4,320 rules
with 10+ trades), so 2021–24 and 2026 are years the ranking did not see. $10k a trade, 7 bps, gains added up.

| Year | Trades | Gain | A trade | Days right | Book's APP rule | Buy every open |
| --- | --- | --- | --- | --- | --- | --- |
| 2021 (from mid-May) | 37 | +17.5% | +0.47% | 59% | +32.7% | +65.9% |
| 2022 | 64 | −7.7% | −0.12% | 42% | +23.8% | −131.0% |
| 2023 | 65 | +21.7% | +0.33% | 48% | +17.2% | +26.7% |
| 2024 | 58 | −0.1% | 0.00% | 55% | +41.6% | +105.9% |
| *2025, used to pick it* | *55* | *+68.7%* | *+1.25%* | *69%* | *+54.0%* | *−10.6%* |
| 2026 to Dec 23 | 63 | +28.7% | +0.46% | 56% | +28.4% | −14.8% |
| **Without 2025** | **287** | **+60.2%** | **+0.21% (error ±0.19)** | **51%** | **+143.7%** | **+52.7%** |

- **What it shows:** a rule found on one year alone went on to make money over the five years the ranking didn't see: up in 2021, 2023 and 2026, flat in 2024, down in 2022.
- **What it doesn't show:** that such a rule can be told apart beforehand. It was singled out of the five *after* seeing 2026; the other four made −$11 to +$17 a trade that year, and all five
  lost in 2022. Over 20 tickers the best five rules of 2025 made +$67 a trade in 2025, +$2 in 2024 and +$1 in 2026. +0.21% is about one standard error from zero.
- **2025 was special:** April 7 and 9 alone gave 28 of its 69 points. With APP's direction a coin flip each day, the best of the 4,320 rules scores as well as the real best in 94% of draws.
- **The part that works is mostly the book's rule** (APP and QQQ both up at 09:45). 68% of the trades are the same:

| Days | Trades | Gain | A trade | Without 2025 |
| --- | --- | --- | --- | --- |
| Both rules | 233 | +154.5% | +0.66% | +0.54% |
| Book's rule only (yesterday not red) | 226 | +43.2% | +0.19% | +0.21% |
| Red-day bounce only (QQQ not up) | 109 | −25.6% | −0.24% | −0.47% |
| Either | 568 | +172.1% | +0.30% | +0.21% |

- **So the book keeps its rule** (+197.7%, up in 6 of 6 years, though it was chosen with all of them in view). The bounce without QQQ loses, and trading either makes less than the book's rule alone.
- **Lead to watch:** the book's rule after a red day. Not stable: in 2024 those days made nothing and the others +42%.
- **The rule unchanged on the other 19 tickers:** +$4 a trade, 10 of 19 up (section 15).

## 10. Rules picked month by month, and the picking date (`monthly_best.py`, `pick_month.py`, `percentile_bands.py`)

Sections 10 to 15 use the 20 best Nasdaq-100 members of 2024 (chosen with 2024 in view, which flatters the years to 2024), 7 bps, $10k a trade. AXON often misses a 5-min bar; sessions with
60+ bars are kept with the last price carried forward. BKNG has only 34 usable days in 2025, ARM starts in late 2023.

- **Each month's five best rules in 2025** on five tickers drawn at random (AXON, ARM, TTD, ISRG, META): they caught 40–45% of the month's open-to-close moves, +$94 a trade, and made
  −$10 the next month. A rule or a twin came back in 8% of cases (shuffled days: 4–10%). The picks follow the month's direction (correlation 0.75), known only afterwards.
- **The date of the pick doesn't matter.** Best five rules on the 12 months before, 2020–26, the next 12 months: June −$3 (−8 to +3), December +$2 (−1 to +6); all twelve months −$3 to +$3.
  Over all month ends +$1 against −$6 for the average rule: choosing adds about $6, the size of the costs.
- **Middle-ranked rules are no better.** Rules of 2025 in 2026: the top 5% −$6, the 65–75% band −$6, the bottom 20% −$7. With a profit in every year before: −$1 / −$1 / −$4.

## 11. Rules of 2020–24 in 2025 and 2026, and 2024's against 2025's (`rules_to_2024.py`, `top_rules_2024_vs_2025.py`)

| Chosen on 2020–24 | Before | 2025 | 2026 |
| --- | --- | --- | --- |
| Best rule per ticker | +$55 | +$1 | −$2 |
| Best five per ticker | +$46 | +$6 (−16 to +33) | −$3 (−13 to +6) |
| Best five, up every year | +$43 | +$8 (−11 to +36) | −$1 (−9 to +6) |
| All rules | −$6 | −$6 | −$5 |

TSLA made $17.7k of the $20k of 2025. 25 of the 100 rules were up in both years, 23 expected by luck.

| Top 20% of each ticker's rules | 2024 | 2025 | 2026 |
| --- | --- | --- | --- |
| Of 2024 | *+$26* | −$2 | −$4 |
| Of 2025 | −$3 | *+$30* | −$4 |
| In both sets | *+$27* | *+$34* | −$2 (−9 to +5) |

- **Italic = the year used to choose.** The sets share 24% of their rules (luck 20%). A rule trades about 50 times a year.
- **They describe the year:** buy-only rules 57% of 2024's set and 35% of 2025's; going with a gap 16% and 7%; fading a gap or a big day 11% and 25%. Entry times and exits don't differ.
- PLTR's best rule was the same in both years (+$4,831, +$4,032) and lost $375 in 2026.

## 12. Did the stocks stop moving? (`intraday_by_year.py`, `daily_trend_direction.py`)

| Average of the 20 tickers | 2024 | 2025 | 2026 |
| --- | --- | --- | --- |
| Open to close, summed | +22% | +4% | −6% |
| Overnight, summed | +64% | +17% | +16% |
| Average size of a day's open-to-close move | 1.7% | 1.8% | 2.0% |

- **The moves stayed, the upward lean went.** A ticker's move size carries over (rank correlation about 0.9), its intraday gain less (0.3–0.5).
- **The daily and weekly chart doesn't give the day's direction.** 30 readings (MA8/20/50/200, crossovers, slopes, 1- to 60-day returns, highs, pullbacks, 10-week average, QQQ): right on about 50% of
  days, all below zero after costs on 2020–24. Together in one model: +$7 on the fitted years, $0 in 2025, −$10 in 2026.
- **What $ a trade means:** the average move from 10:00 to the close is about 1.5%, so 50% of days right is −$7 a trade, 55% +$8, 60% +$24. Sizing by each ticker's range changes nothing.

## 13. Eleven classic setups with one fixed definition (`setup_families.py`)

| Setup, buy and short | 2020–24 | 2025 | 2026 |
| --- | --- | --- | --- |
| Gap and go | +$2 | −$14 | +$10 |
| Gap fade | −$3 | +$8 | −$4 |
| Late day breakout | −$2 | −$16 | −$12 |
| Prior day high / low | −$3 | −$5 | −$4 |
| Failed opening range | −$3 | −$11 | −$7 |
| Morning move, buy the dip | −$3 | −$8 | −$3 |
| Midday range breakout | −$4 | −$13 | −$9 |
| Opening range breakout | −$5 | −$5 | −$4 |
| VWAP turn | −$7 | −$4 | −$8 |
| Last half hour follows the morning | −$7 | −$9 | −$11 |
| Big move fade | −$9 | −$25 | −$14 |

- Tighter or looser settings don't rescue any. A ticker's best three setups of a year lost money the next in 5 of 6 years.
- **With or against QQQ since the open, all setups:** −$2 / −$3 / −$3 with it, −$8 / −$16 / −$10 against it. With is better in 6 of 7 years and on 18 of 20 tickers; the difference is $7 (3 to 11).
  It is about $4 a trade before the $7 cost, so no edge of its own.

## 14. The rule pool in groups (`rule_groups.py`, `group_agreement.py`)

- About 3,900 one-sided rules a ticker are about 900 different ones and 75 main patterns.
- **No group of rules (by idea, buy or short) made money in all three periods.** Each ticker's best group of 2020–24: +$34, then $0 and −$3.
- **Trading only when the groups agree strongly:** fitted on the years before, −$26 / −$7 / $0 / +$32 / −$5 in 2022–26, −$1 in all. In 2025 98% of its trades were buys and buying anyway made +$26.
- **A trap:** averaging a group over its entry times looks ahead (a losing 09:35 trade is watered down by the later entries that fire only because it is losing). It made "fade the early move"
  +$17 a trade in every period; with each entry time a trade of its own it is −$5.

## 15. Each ticker its own rules, by stage (`own_rule_and_stage.py`)

- **APP's red-day bounce on the other 19 tickers:** +$4 a trade (−7 to +15), 7,295 trades, 10 of 19 up; +$33 in 2025, −$24 in 2022, −$17 in 2026. PLTR (+$45) and TSLA (+$32) are up in 6 of 7 years,
  the best two of 19.
- **Picked on the years before, traded the next year, 2022–26:**

| $ a trade | 2022 | 2023 | 2024 | 2025 | 2026 | All |
| --- | --- | --- | --- | --- | --- | --- |
| Each ticker's own five rules | −11 | −3 | +5 | +6 | −1 | −1 (−5 to +4) |
| Its own five for each stage (uptrend, downtrend, neither) | −7 | −11 | +1 | +1 | −4 | −4 (−8 to 0) |
| The same five for all tickers | −12 | −5 | +9 | +20 | −16 | −1 |

- **What tells a rule's next year** (rank correlation): its past on the ticker 0.04, on the ticker in that stage 0.01, on the other tickers 0.06; its results on the other tickers *in the same
  year* 0.23. Rules work or fail on many tickers at once.

## 16. CRWV: its rule, and the search for a new one (`new_rule.py`, `gap_follow_size.py`)

CRWV listed on 2025-03-28, so there is nothing before. % of a fixed $10k a trade, the study's 15 bps, every signal counted (the book misses some when its slots are full).

**The book's rule** (gap over 0.16 ADR, still going its way at 10:00, 0.3 ADR stop, else the close): 137 trades, +38.1%, +0.28% a trade (error ±0.31); 2025 +15.6%, 2026 +22.5%. Its best
three days are 35 of the 38 points; buys +34.4%, shorts +3.8%. The same rule elsewhere, all history since 2020:

| Ticker | Trades | Gain | A trade (error) | Without the best 3 days |
| --- | --- | --- | --- | --- |
| SNDK (in the book) | 144 | +125% | +0.87% (±0.30) | +91% |
| RGTI | 128 | +79% | +0.62% (±0.37) | +38% |
| QBTS | 122 | +61% | +0.50% (±0.35) | +26% |
| CRWV (in the book) | 137 | +38% | +0.28% (±0.31) | +3% |
| ASTS | 211 | +35% | +0.16% (±0.30) | −24% |

DELL, MRNA, PLTR, APP, ALAB, BE and CRWD lose with it (−12% to −125%). RGTI, QBTS and ASTS trade a stricter form in the book (the 20-day trend must agree).
Of the 20 Nasdaq-100 stocks MSTR (+103%, 431 trades, +0.24% ±0.17) and TSLA (+101%, 564 trades, +0.18% ±0.10) do best: many small gains, both under two errors from zero.

**A new rule picked on July–December 2026**, checked on April 2025–June 2026, which the search did not see:

| Rule | Jul–Dec 2026 | Trades | Before | Trades |
| --- | --- | --- | --- | --- |
| 10:30, CRWV up and QQQ down: short, stop | +1.43% | 22 | −0.08% | 73 |
| Weak close yesterday, down at 09:45, downtrend: short, stop | +1.63% | 14 | −0.53% | 11 |
| Gap follow at 09:35 | +1.32% | 39 | +0.06% | 102 |
| **Gap follow at 10:00, gap over 0.5 ADR** | **+1.59%** | **14** | **+0.91%** | **28** |
| Yesterday up, opens lower: short 09:45 to 14:00 | +1.33% | 21 | −0.59% | 60 |

- The top 5% of rules made +0.80% a trade in the stretch and −0.10% before it; the best rule is matched by coin flips in 79% of draws. None of the eleven classic setups is good in both.
- **By gap size, the book's rule on CRWV:** 0.16–0.5 ADR 95 trades, −9.5%; over 0.5 ADR 42 trades, +47.7%, +1.13% a trade (±0.55), 57% right, +22% without the best three days.
- **Other tickers don't agree:** bigger gaps are better on 12 of 29; on the nine other growth names they make −0.22% a trade and 0.25–0.5 ADR is the best band (+0.17%).
- **Decision:** the mock's rule stays as it is. **Checkpoint:** sort CRWV's trades from 2026-12-28 on by gap size; if gaps of 0.16–0.5 ADR are still losing after about 30 more of them, move the cutoff to 0.5.

## 17. BE: a new short rule (`new_rule.py`, `steady_rule.py`, 2026-12-30)

BE's gap-down buy has been weak in 2026, so the rule pool was searched for BE on **2026-04-26 to 10-31**. Everything before and after was kept out of that first search. $ a trade at $10k, after 15 bps,
without borrow fees. **Not in the book: watched on paper** (checkpoint in [high-grow-engine-rules-eval-log.md](high-grow-engine-rules-eval-log.md)).

**The rule: BE is in a downtrend, closed above its open yesterday and opens below that close today. Short at 09:45, cover at the close, no stop.**
Downtrend = prior close and MA20 below MA50, MA50 falling. In the rule pool: `green_gap_down/0/09:45/close/short/down`.

**How it was found.** The best of 3,608 rules on the stretch was the same setup in any trend, entered at 10:00. It had made nothing before, so a second search asked for rules that were also up in at
least 70% of the half-years to 10-31 (60+ trades, $20+ a trade): the downtrend version came first of 133.

| Period | New rule (downtrend, 09:45) | First version (any trend, 10:00) | Book's gap-down buy |
| --- | --- | --- | --- |
| 2020–24 | **+$86** (65 trades, 60% right) | +$4 (210) | +$130 (69) |
| 2025 | **+$17** (7, 57%) | −$33 (54) | +$288 (21) |
| Jan 1 – Apr 25, 2026 | no trades | +$27 (21) | +$308 (4) |
| Apr 26 – Oct 31, 2026 (searched) | **+$305** (11, 91%) | +$217 (32) | −$25 (13) |
| Nov 1 – Dec 30, 2026 (unseen) | **+$241** (6, 83%) | +$80 (10) | +$64 (9) |
| All | **+$118 ±30** (89, 65%) | +$22 (327) | +$142 (116) |

| Year | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total |
| --- | --- | --- | --- | --- | --- | --- | --- |
| New rule, $ | +4,035 | +598 | +1,221 | −261 | +118 | +4,800 | **+10,512** |
| Trades | 18 | 13 | 19 | 15 | 7 | 17 | 89 |

**For it**

- **Expect about $79 a trade, not $305:** its average before the stretch (72 trades, ±31).
- Average win $276, average loss $177, worst trade −$576, deepest fall $804. Without the best three days: +$8,049.
- **Timing hardly matters:** all 16 entry and exit combinations (09:35 to 10:30; close, 12:00, 14:00, 0.3 ADR stop) made money in 2020–24, in the stretch and overall.
- More than BE falling: a short at 09:45 on every downtrend day made +$52 a trade in the stretch and +$1 in 2020–24.

**Against it**

- **2021 and 2026 are 84% of the profit;** 2024–25 was flat. About 15 trades a year, none while BE's trend is up.
- **It could still be search luck:** coin flips give a steady rule this good in 5% of draws.
- **Picking for steadiness helps little:** at eight past dates, rules picked this way made +$1 a trade over the next six months against −$18 for all rules, and the top three of each date −$2.
- **Weak elsewhere:** +$13 a trade on the other 11 tickers (736 trades). Best QBTS (+$85, 43) and RGTI (+$61, 44); PLTR and CRWD lose.
- The first version's good stretch did not carry either way: the top 5% of rules there made +$113 a trade in it, −$13 before and −$37 after.

**It clashes with the book's rule** on gaps down over 0.5 ADR after an up day: 16 of the 89 days, where the short made +$98 a trade and the buy −$58. Decide which one goes first before both could trade.

**The book's own rule can be refined instead:** section 18.

## 18. BE's gap-down buy, only after a down day (`gap_down_prior_day.py`, 2026-12-30)

**The refined rule: BE closed below its open yesterday and opens more than 0.5 ADR below that close today. Buy at 09:35, sell at the close, no stop.** It is the book's rule with one condition added.
**The book and the mock are unchanged:** the refined trades are part of the current ones, so the mock run tests both when each trade is tagged by the day before.

Asked for: a BE buy better than the current one. None of the 1,688 long rules in the pool with 60+ trades beats it over 2020–26 (by t), so refining it did better than replacing it.
$ a trade at $10k, after 15 bps:

| | Book's rule | **After a down day (refined)** | After an up day (dropped) | Runner-up: weak close |
| --- | --- | --- | --- | --- |
| 2020–24 | +$130 (69) | **+$175** (42) | +$60 (27) | +$72 (89) |
| 2025 | +$288 (21) | **+$729** (9) | −$43 (12) | +$390 (20) |
| 2026 | +$57 (26) | **+$72** (13) | +$43 (13) | +$184 (15) |
| All (error) | +$142 (±46) | **+$232 (±68)** | +$32 (±57) | +$137 (±42) |
| Trades, days right | 116, 58% | 64, 61% | 52, 54% | 124, 57% |
| Total | +$16,516 | +$14,856 | +$1,660 | +$17,005 |
| Without the best 3 | +$11,961 | +$10,357 | −$1,356 | +$12,506 |
| Deepest fall | $1,874 | $1,874 | $1,800 | $3,582 |

| Year, $ | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Book's rule | +1,742 | +2,518 | +2,821 | −114 | +2,008 | +6,048 | +1,493 |
| Refined | +1,447 | +2,973 | +3,085 | −507 | +360 | +6,561 | +938 |

**For it**

- **The split was seen on BE and then run unchanged on the other 11 tickers: better after a down day on every one.** Together +$78 a trade after a down day (427 trades) against −$20 after an up day
  (391); the difference is $99 (range $36 to $160). By period: 2020–24 $93 (21 to 168), 2025 $9 (−137 to 153), 2026 $168 (42 to 300).
- 90% of the profit with 55% of the trades, and the same deepest fall.
- Nearby cutoffs agree: 16 combinations of gap (0.4–0.7 ADR) and prior move all made money overall, +$118 to +$312 a trade.
- **No clash with the new short** (section 17): that one needs an up day before, this one a down day.

**Against it**

- **It barely helps in 2026:** +$72 against +$57 a trade, and 6 of the 16 combinations lose in 2026.
- **2025 is 44% of the profit** (nine trades, nine wins); 2023–24 was flat (−$8 a trade).
- About 9 trades a year. On BE itself the difference between the two kinds of day ($200) is about two errors, and it was noticed after seeing all of BE's data.
- The other 11 are the book's own tickers, not a fresh sample. SNDK and RGTI lose after both kinds of day.

**PLTR has the same rule and the same split:** +$176 after a down day (41 trades), +$47 after an up day (44).

**Runner-up:** weak close yesterday (bottom 30% of the day's range) and a gap down over 0.25 ADR. As much money on more trades and better in 2026, but nearly twice the fall, flat in 2023–24 and only
+$30 a trade on the other 11.

## 19. Rule health: cycles, fading and strong rules, with the data of the time (`rule_health.py`, 2026-12-30)

1,408 one-sided rules without a stage on 29 tickers (the book's 11 and the 20 of section 10), 10 bps, every month end July 2021 to September 2026. Each rule is scored on its trades until then; the outcome is its
$ a trade in the next three months. Same test with a made-up cycle, a $60 edge switched on and off for six months on average, to see what a real one would look like.

| Best less worst fifth, $ a trade next 3 months | Real (5–95%) | Made-up $60 cycle |
| --- | --- | --- |
| Last 3 months | +3 (0 to +5) | +17 |
| Last 20 trades | +1 (−1 to +3) | +16 |
| Decay: last 3 months against the 24 before | +1 (−2 to +3) | +17 |
| t of the last 24 months | +4 (+1 to +8) | +9 |
| How far below its best | +6 (+2 to +9) | +17 |
| Same rule on the other tickers, last month | 0 (−4 to +3) | not in it |
| Same rule on the other tickers, last 12 months | +7 (0 to +15) | not in it |

| State at a month end | Last 3 months | Next 3 months (5–95%) | With the made-up cycle |
| --- | --- | --- | --- |
| Healthy: good 24 months, good last 3 | +$48 | −$2 (−6 to +3) | +$27 |
| Fading: good 24 months, losing last 3 | −$47 | −$6 (−10 to 0) | +$14 |
| Emerging: nothing before, strong last 3 | +$92 | −$8 (−11 to −6) | +$28 |
| Dead: losing before and now | −$35 | −$10 (−11 to −9) | +$12 |
| All rules | −$9 | −$9 (−9 to −8) | +$21 |

- **No cycle of 1–12 months:** a rule's month and its later months are related no more than with shuffled months. Averaged over all rules, so a few rules with a cycle of their own could hide.
- **A small slow signal:** a long good record near its best is worth about $5–7 a trade, less than the 10 bps cost; the best fifth still loses. 19 metrics were tried.
- **Hot rules are no buy:** "emerging" ones do no better than the average.
- **Noticing a dead rule** (running total of shortfalls; a working rule gives a false alarm within 100 trades half the time; the book's spread of $357 a trade):

| Real edge while working | Trades until half of the dead ones are noticed | At 3.4 trades a month |
| --- | --- | --- |
| $114 (the book since 2025, hindsight) | 20 | 6 months |
| $60 | 37 | 11 months |
| $30 | 57 | 17 months |

- With 13 rules such an alarm goes off by mistake about once every three months. All rules together make about 44 trades a month, so a fade of the whole book shows much sooner than one of a single rule.

**The engine's current 14 rules** (`rule_health_book.py`; BE's two rules of 12-31 in place of its old buy; the study's costs; 2,190 trades 2020–26). They were chosen with all of this in view, so the levels flatter
and only the differences are a test.

| State at a month end | Last 3 months | Next 3 months |
| --- | --- | --- |
| Healthy | +$115 | +$45 |
| Fading | −$49 | +$48 |
| Unproven, winning | +$104 | +$50 |
| Unproven, losing | −$57 | +$53 |

- **Health didn't tell what came next, and pausing cost money** with all six pause signals, since 2020 and since 2025. Pausing a rule whose last 20 trades lost: $77,588 instead of $89,572 since 2025.
- **One hint:** since 2025, trades taken while a rule was more than three usual trades below its best made +$35 against +$111, still a profit; over all years the difference is not clear. One of 12 tries.
- **Cycles:** months 2–12 later inside what shuffled months give; the next month slightly above (0.06, limit 0.04).
- **Alarm for all rules together:** at the level of a single rule it rang nine times since 2023, and the three months after made +$87 a trade (usual +$69). It needs a much higher level.

## 20. Which rules bounce back? (`rule_bounce.py`, 2026-12-30)

The pool of section 19. Rules with a good record (t over 1.5 in 24 months, +$69 a trade) that then lost for three months (−$58): 26,672 cases, July 2021 to June 2026. The next six months: −$4 a trade, 46% made money
(all rules: −$8). Signs known at the time, best less worst fifth; nine signs, fixed beforehand. "Made-up" = a fifth of the ideas given a lasting $60 edge.

| Sign | Best fifth | Worst fifth | Difference (5–95%) | 2021–23 / 2024–25 / 2026 | Made-up |
| --- | --- | --- | --- | --- | --- |
| $ a trade without its best tenth of trades | +5 | −8 | +13 (+4 to +22) | +11 / +6 / +28 | +44 |
| t of its whole past | +3 | −6 | +8 (+1 to +17) | +4 / +6 / +28 | +52 |
| Share of half-years in profit | +1 | −7 | +8 (+3 to +12) | +5 / +7 / +19 | +44 |
| Same rule on the other tickers | 0 | −7 | +8 (−2 to +20) | −7 / +27 / −3 | – |
| Odd and even trades both good | +2 | −5 | +7 (−1 to +14) | +2 / +6 / +22 | +43 |
| Similar settings, $ a trade | −3 | −6 | +3 (−7 to +11) | −10 / +6 / +22 | +45 |
| Earlier slumps it came back from | −5 | 0 | −5 (−8 to −1) | −2 / −4 / −6 | +5 |
| All nine together | +2 | −7 | +8 (0 to +15) | 0 / +12 / +19 | +50 |

- **Rules with a lasting edge would be easy to find:** in the made-up data the best fifth by record is 98% real ones and makes +$52. The real best fifth makes +$5: few such rules are in this pool.
- **The most useful sign is profit without the best tenth of trades.** It held in all three periods, but it is worth about the trading cost, and one sign of nine can look good by chance.
- It works about the same while a rule is still winning (+11, 0 to +22).
- **The engine's 14 rules by this sign** (`rule_health_book.py`, section 6): both BE rules, both ALAB rules, RGTI, QBTS and PLTR make money without their best tenth (+$19 to +$130 a trade); MRNA and SNDK are near zero; DELL's two rules, APP, CRWV and ASTS lose (−$10 to −$74). Table in the [evaluation log](high-grow-engine-rules-eval-log.md).

## Next steps

- [x] Run APP's red-day bounce unchanged on the other 19 tickers (section 15).
- [ ] CRWV: after about 30 more trades with a gap of 0.16–0.5 ADR, decide on a 0.5 cutoff (section 16).
- [ ] BE's downtrend short: review after 15 paper trades (section 17).
- [ ] Tag BE's and PLTR's gap-down buys by the day before, then decide on the down-day condition (section 18).
- [ ] Do the 13 rules do worse against QQQ's direction since the open (section 13)?
- [x] Rules working on many tickers at once: do they keep working for the next weeks (section 15)? No (section 19).
- [x] Rule health in the monthly log: only the steadiness check (section 20) was added; the other metrics did not help (section 19).
- [x] Decided 2026-12-30: a new rule must make money without its best tenth of trades and be in profit in most half-years. All current rules keep trading for at least a few weeks; no start with only the seven that pass.
- [ ] Earnings and news days with one rule fixed beforehand; lower costs on the most liquid names.
- New trades are judged in [high-grow-engine-rules-eval-log.md](high-grow-engine-rules-eval-log.md).
- [ ] Keep the 13 rules frozen; fix beforehand what the mock and paper runs must show (for example a clear profit after real spreads over about 300 trades).
- [ ] Take the stock's own move out of the 13 rules: do they beat buying or shorting it at the same times?
- [ ] Optional: the blind test for each December 2021–24.
- [ ] A new rule needs a reason to work, many tickers, the half-the-days check and the steadiness check (section 20) before it gets into the book.
