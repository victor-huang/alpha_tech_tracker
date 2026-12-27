# Can we pick the intraday rules that will work? Hindsight in the high-growth book, Dec 2026

Run 2026-12-26. Data: SIP 5-min bars, 2020-01-02 to 2026-12-24. $ at $10k a trade, after costs, not compounded. Scripts:
`analysis_scripts/ten_ticker_intraday_dec_2026/` (README there); outputs in `logs/stock_pattern_20261212/*_out.txt` (untracked).

## Summary

- **Nothing in past prices reliably told which rule would work next.** Rules picked for a good last 1–12 months made $122–207 a trade when chosen and −$8 to +$1 in
  the next three months.
- **The process run blind made almost nothing:** tickers and rules chosen on data to 2025-12-31 made +$571 in 2026 on five tickers, +$4,678 on all 20 (7 bps).
- **It is luck, not decay.** On the days of the same months that were not used to choose them, chosen rules already make nothing.
- **There is a small real signal,** about $13 a trade over the average rule: the size of the trading costs.
- **The book's 13 rules:** on 2020–26 they show +$60 a trade, about +$5 after an allowance for luck. ALAB's two rules, SNDK and QBTS hold up best; CRWV and ASTS fail.
- **The daily and weekly charts don't help** to choose between buy and short rules before the open.
- **So:** no live money on the book from its backtest; the rules stay frozen and the mock run is the test. Suggested, not decided: CRWV and ASTS watch-only in the mock.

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

## Next steps

- [ ] Keep the 13 rules frozen; fix beforehand what the mock and paper runs must show (for example a clear profit after real spreads over about 300 trades).
- [ ] Decide whether CRWV and ASTS go watch-only in the mock.
- [ ] Take the stock's own move out of the 13 rules: do they beat buying or shorting it at the same times?
- [ ] Optional: the blind test for each December 2021–24.
- [ ] A new rule needs a reason to work, many tickers, and the half-the-days check before it gets into the book.
