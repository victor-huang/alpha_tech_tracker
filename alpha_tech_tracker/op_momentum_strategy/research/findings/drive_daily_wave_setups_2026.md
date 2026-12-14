# Opening drive with the daily wave model: Nasdaq-100 screen, FTNT, and 19 tickers in 2026

Asked 2026-12-12/13. Which Nasdaq-100 names worked with drive long / drive short in the last 3 months, does the daily wave
model help the drive on them (FTNT in detail), and which ticker × setup returned the most in 2026. Follows the SNDK / MU
daily-wave test in [`sndk_5min_patterns_2025_2026.md`](sndk_5min_patterns_2025_2026.md).

Scripts:

- `analysis_scripts/drive_daily_wave_check.py` (reusable, tested in
  `tests/op_momentum_trade_engine/test_drive_daily_wave_check.py`) runs the whole check for any tickers.
- `logs/stock_pattern_20261212/ndx_drive.py` runs the 3-month screen.
- `logs/stock_pattern_20261212/top_drive_setups.py` produces the 19-ticker table.

Outputs in the same folder: `ndx_drive_out.txt`, `ndx_drive_both_out.txt`, `ndx_open_close_out.txt`,
`daily_wave_*FTNT*_out.txt`, `ftnt_intraday_out.txt`, `top_drive_setups_out.txt`, `top_drive_setups.csv`.

## Summary

- **A 3-month drive screen is mostly noise, and its list rotates.** In the latest Nasdaq-100, about half the names made money on
  each side, and only one (IDXX long) has a t-stat above 2. The full ranking doesn't persist (rank correlation −0.27 to +0.19).
  Run in January 2026, the screen shares only 2 of 10 longs and 3 of 10 shorts with today's lists. The exception is the long
  top 10 re-picked monthly: it made +35 bps a trade over the next month against +10 for all names (7 of 12 months), carried
  by repeat names like SNDK and MRNA. The short side doesn't carry forward.
- **FTNT: its gain is intraday, and the daily wave model hurts it.** From 2020 to 2026 buy and hold made +711%. Of that,
  overnight contributed −4% and open to close +746%. Open to close averaged +15 bps a session (t 2.7, up in 6 of 7 years),
  second among 94 members. Drive long was positive in all 8 periods (+276%, −23% drawdown). Drive both ways lost in
  2022–2025. The daily wave filter cut drive long to +121%.
- **2026 on the 19 screened names:** SNDK with the daily wave (length 3) is the top setup (+385%, −11% drawdown). Across the 19
  names, the median of drive long only is +20%, drive both +18%, drive long in daily up waves +17% with a −10% drawdown (15
  of 19 positive), and buy and hold +17% with a −34% drawdown. The daily wave filter helps on SNDK and SNPS and trails plain
  drive long on most others (median +14%).
- **Where the drive beats buy and hold:** on names that went sideways or down in 2026 (NBIS, ALAB, TER, KLAC, SNPS). It trails
  where the gain came overnight (MRNA) or from a steady intraday drift (FTNT).

## Setups

| Setup | Rule |
| --- | --- |
| Drive | First 5-min bar green → long at its 09:35 close, red → short; stop on a 5-min close past the first bar's low / high, filled at that close; else out at 16:00 |
| Daily wave trend | Daily bars replayed through `wave.Wave` (length / bounce / minimum move, e.g. 3 / 23.6% / 10%); trend for a session = sign of the previous close vs the last completed wave's high or low |
| With the daily wave | Drive only when its direction matches the trend |
| 10-session return | Drive only in the direction of the previous 10 sessions' return (the momentum baseline) |
| Long in daily up waves | Drive long only, on sessions whose daily trend is up |
| Open → close | Buy every session at the open, sell at the close |

All books use full capital per trade, compounded, at 2 bps round trip unless noted.

## 1. Nasdaq-100 3-month drive screen (Sep 15 – Dec 11 2026)

The Nasdaq-100 list is the latest in `research/index_membership.py`, whose source ends 2026-10-09. 99 of the 101 members
have data; FER and HONA are missing. Nov 7 – Dec 11 bars were fetched for 34 members.

| Drive long, top 10 | Trades | Win % | Sum % | t | Previous 3 months |
| --- | --- | --- | --- | --- | --- |
| IDXX | 28 | 61 | +19.6 | 2.5 | −12.1 |
| MPWR | 23 | 44 | +17.9 | 1.0 | −25.2 |
| TER | 21 | 48 | +17.5 | 1.3 | −17.6 |
| ALAB | 22 | 45 | +16.5 | 0.9 | −27.8 |
| ADI | 24 | 46 | +16.1 | 1.2 | −14.7 |
| KLAC | 24 | 54 | +15.2 | 1.5 | −13.8 |
| MRNA | 35 | 40 | +15.0 | 0.6 | +75.4 |
| CSCO | 28 | 43 | +14.4 | 1.7 | −2.9 |
| NBIS | 22 | 50 | +13.8 | 0.9 | +20.5 |
| SNPS | 26 | 46 | +13.4 | 1.3 | +1.4 |

| Drive short, top 10 | Trades | Win % | Sum % | t | Previous 3 months |
| --- | --- | --- | --- | --- | --- |
| TXN | 36 | 44 | +18.9 | 1.3 | +5.7 |
| SNDK | 34 | 50 | +16.1 | 0.7 | +17.6 |
| MSTR | 33 | 39 | +15.0 | 0.8 | +0.1 |
| ROST | 31 | 48 | +15.0 | 1.6 | +0.6 |
| FTNT | 29 | 41 | +13.7 | 1.0 | +7.0 |
| GOOG | 30 | 50 | +13.6 | 1.4 | −0.2 |
| VRTX | 29 | 55 | +12.7 | 1.6 | −6.2 |
| GOOGL | 30 | 47 | +12.6 | 1.3 | +3.4 |
| LITE | 38 | 42 | +12.6 | 0.5 | −6.9 |
| NBIS | 41 | 49 | +11.5 | 0.5 | +14.5 |

- 49 of 100 names (QQQ included) were positive long and 55 short; the median name was about 0%. On QQQ itself (1.6% range) the drive
  is flat both ways.
- **Persistence:** the previous 3 months' top 10 longs averaged +0.2 bps a trade over the last 3 months, against +4.1 for
  all names. Within the window, the first-half top 10 made −27 bps (long) and −13 bps (short) a trade in the second half.
- The worst were WDAY (−27%), INTU (−25%) and AXON (−17%) on the long side, and MRNA (−27%), ALAB (−20%) and PLTR (−18%) on the short side.

### Would the screen have found these names earlier? (`ndx_drive_overlap.py`, `ndx_drive_overlap_out.txt`)

The same 3-month screen was rerun at every month-end from Dec 31 2025, on today's members.

- **Run in January 2026 (window Oct–Dec 2025), it shares only 2 of 10 longs (ADI, MRNA) and 3 of 10 shorts (LITE, MSTR,
  SNDK) with the latest lists.** Chance alone gives about 1. Month-end screens from Jan to Oct share 0–4. The overlap only
  rises at Nov 30 (7 of 10) because that window shares 2 of its 3 months with the latest one.
- **The January long list still did well in 2026 because two of its names went on to lead the year.** SNDK and MRNA were
  #1 and #2 of 99 for 2026 drive long, so the 10 picks' median was +13.6% against +4.0% for all names. Across all 99 names
  the January score and the 2026 result are unrelated (rank correlation +0.02). The January short list's median was −2.3%
  against +0.3% (STX, WDC and MELI were among the worst 4).
- **Re-screening monthly and trading the next 21 sessions** (bps a trade, top 10 vs all names):

| Side | Top 10 average | All names average | Months the top 10 beat all names |
| --- | --- | --- | --- |
| Drive long | +34.8 | +10.1 | 7 of 12 |
| Drive short | −4.5 | −2.1 | 5 of 12 |

  The long side carries some momentum at the top of the list: names like SNDK, MRNA, ALAB and NBIS keep reappearing. It is
  lumpy: +92 to +130 bps in Mar, Apr, Jul and Dec 2025, and −27 to −48 bps in Sep–Nov 2026. The short side doesn't carry
  forward. This corrects the single-window persistence check above. The full rank doesn't persist, but the long top 10
  re-picked monthly beat the average in 2026. Test it as a monthly book with costs before using it.

### Monthly re-picked top-10 drive book, 2020 – Dec 11 2026 (`ndx_drive_monthly_book.py`, `ndx_drive_monthly_book_out.txt`)

> **Superseded for held books (2026-12-13):** the 5-min cache is not split-adjusted, and this section ran before the split
> fix. Every held-for-the-month number below counts a split as a 50–95% one-day loss whenever a split name was held. For
> example, top-5 held 2020–26 is really +3,852%, not +1,415%, and 2026 is +182%, not +137%. Drive results barely change,
> because they are intraday. Use the corrected 2017–2026 rerun in
> [section 1b](#1b-monthly-top-n-books-2017--dec-11-2026-split-corrected).

At each month's last session the book ranks today's members by the summed drive return over 63 sessions (names with 40+
sessions of data; 62 names in 2020, 99 in 2026) and takes the top 10. It then trades that side's drive on them all next
month. There are 10 equal slots, a slot is idle when that name's drive is the other side, and returns are compounded daily.

| Book (compounded %) | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total | CAGR | Max DD | Months up |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Top-10 drive long, 2 bps** | −4 | +10 | +5 | +10 | +24 | +9 | +50 | **+146** | **14.0** | **−12** | 50/84 |
| Top-10 drive long, 10 bps | −13 | −1 | −6 | +1 | +13 | −1 | +36 | +25 | 3.3 | −24 | 45/84 |
| Top-10 drive short, 2 bps | −16 | −8 | +1 | +3 | +1 | +1 | −3 | −21 | −3.3 | −29 | 40/84 |
| Top-10 long + top-10 short, 2 bps | −10 | +1 | +4 | +7 | +12 | +5 | +21 | +44 | 5.4 | −13 | 46/84 |
| Drive long on every name, 2 bps | −1 | +2 | 0 | +4 | +3 | +5 | +10 | +24 | 3.2 | −9 | 46/84 |
| Drive long on every name, 10 bps | −10 | −7 | −9 | −6 | −7 | −5 | 0 | −37 | −6.6 | −39 | 30/84 |
| Top-10 long names bought and held for the month | +60 | +35 | −50 | +65 | +68 | +92 | +96 | +1,024 | 42.1 | −59 | 50/84 |
| QQQ buy and hold | +48 | +27 | −33 | +54 | +25 | +20 | +4 | +201 | 17.4 | −36 | 51/84 |

- **Picking the top 10 adds about 10 points a year** over drive long on every name (+146% vs +24% at 2 bps). The book was
  positive 6 of 7 years, with 2026 the best (+50%). Its −12% max drawdown is a third of QQQ's.
- **It is cost-sensitive.** At 10 bps a trade it falls to +25% over 7 years (3.3% a year), and drive long on every name
  loses. The edge is about 5–10 bps a trade, so fills must be close to the 09:35 close.
- **The short side loses** at any cost, ranked or not.
- **The same picks bought and held made far more**, but most of that is likely bias (see below).

#### Top-10 drive names bought and held monthly vs QQQ buy and hold

Buy the 10 names in equal weight at the month-end close, hold to the next month-end, re-pick. No stop, no cost (monthly
turnover).

| | Top-10 names held for the month | QQQ buy and hold |
| --- | --- | --- |
| 2020 | +60% | +48% |
| 2021 | +35% | +27% |
| 2022 | −50% | −33% |
| 2023 | +65% | +54% |
| 2024 | +68% | +25% |
| 2025 | +92% | +20% |
| 2026 (to Dec 11) | +96% | +4% |
| **Total compounded** | **+1,024%** ($10k → ~$112k) | **+201%** ($10k → ~$30k) |
| CAGR | 42.1% | 17.4% |
| Max drawdown | −59% | −36% |
| Months up | 50 of 84 | 51 of 84 |

- **Read the +1,024% as an upper bound.**
  - Survivorship: the universe is today's Nasdaq-100. It drops names that fell out and counts later joiners (APP, PLTR, MSTR,
    ARM, CRWV) back to when they were small. A ranking that favours recent strength gains the most from that.
  - Only 62 names have data in 2020.
  - It lost 50% in 2022 and its drawdown is about 1.6× QQQ's.
- **The fair test** reruns it on each month's point-in-time members (`research/index_membership.py`), including the names that later
  left. That needs bars for the former members, and daily bars are enough for a monthly hold.

#### Top 3 / 5 / 8 / 10 (`ndx_drive_top_n.py`, `ndx_drive_top_n_out.txt`)

Same ranking and monthly re-pick, holding fewer names.

| Held for the month | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total | CAGR | Max DD |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Top 3 | +124% | +96% | −61% | +35% | +137% | +154% | +221% | +4,409% | 73.9% | −70% |
| Top 5 | +64% | +28% | −62% | +45% | +160% | +111% | +137% | +1,415% | 48.4% | −71% |
| Top 8 | +60% | +34% | −54% | +60% | +102% | +106% | +145% | +1,519% | 49.9% | −62% |
| Top 10 | +60% | +35% | −50% | +65% | +68% | +92% | +96% | +1,024% | 42.1% | −59% |
| QQQ buy and hold | +48% | +27% | −33% | +54% | +25% | +20% | +4% | +201% | 17.4% | −36% |

| Drive long book, 2 bps | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total | CAGR | Max DD | Total at 10 bps |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Top 3** | +4% | +17% | +12% | +22% | +5% | +32% | +65% | **+283%** | **21.6%** | −20% | **+77%** |
| Top 5 | −2% | +15% | 0% | +16% | +18% | +10% | +43% | +140% | 13.6% | −17% | +36% |
| Top 8 | −6% | +9% | +7% | +10% | +26% | +8% | +62% | +166% | 15.3% | −14% | +27% |
| Top 10 | −4% | +10% | +5% | +10% | +24% | +9% | +50% | +146% | 14.0% | −12% | +25% |

- **Held for the month:** fewer names return more and fall further. The top 3 has the highest return and a −70% drawdown,
  about twice QQQ's, and every version lost 50–62% in 2022. Top 5 and top 8 end about level, because a few names decide
  each result. The top 3 is also the most exposed to survivorship (a handful of later index joiners), so its +4,409% is the
  least trustworthy number here.
- **Drive long book:** the top 3 is the only version positive in all 7 years at 2 bps. It makes +283% against +146% for the top
  10, for a −20% drawdown, and is the one that holds up at 10 bps (+77%, 8.7% a year). Top 5 / 8 / 10 are close to each
  other.
- The point-in-time rerun is what would show whether the top 3's lead holds without survivorship.

#### Top 5 by month in 2026 (`ndx_drive_top5_monthly.py`, `ndx_drive_top5_monthly_out.txt`)

Picks are made at the previous month-end. The output file has every month from 2020.

| 2026 | Held | Drive long | QQQ | Held YTD | Drive YTD | QQQ YTD | Picks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Jan | +31.0% | +16.6% | +1.2% | +31% | +17% | +1% | SNDK LITE MRNA AMAT APP |
| Feb | +9.2% | −5.3% | −2.3% | +43% | +10% | −1% | SNDK MRNA WDC STX INTC |
| Mar | −2.7% | +3.8% | −5.0% | +39% | +15% | −6% | SNDK ODFL WDC ALAB INTC |
| Apr | +52.9% | +11.9% | +15.7% | +113% | +28% | +9% | SNDK TER WDC NBIS ALAB |
| May | +43.0% | +11.5% | +10.6% | +204% | +43% | +20% | NBIS ALAB TER INTC APP |
| Jun | +30.8% | −0.1% | −0.3% | +298% | +43% | +20% | ALAB SNDK TER NBIS INTC |
| Jul | −34.2% | −2.1% | −6.5% | +162% | +40% | +12% | SNDK ALAB PANW CRWD APP |
| Aug | +17.8% | +7.2% | +4.2% | +209% | +50% | +17% | SNDK PANW CRWD FTNT NBIS |
| Sep | +4.9% | +9.6% | +3.2% | +224% | +64% | +21% | MRNA SNDK AXON PLTR PANW |
| Oct | −9.0% | −3.5% | −6.7% | +195% | +59% | +12% | MRNA SNDK MSTR PANW PLTR |
| Nov | −16.9% | −7.5% | −4.7% | +145% | +47% | +7% | MRNA SNDK MSTR CRWD SNPS |
| Dec (to 11th) | −3.1% | −2.8% | −2.7% | +137% | +43% | +4% | ADI ALAB TER APP KLAC |

- **The held book is long day and night.** It buys at a month's last close and holds to the next month's last close. The
  equal weights are reset daily, and it pays no costs.
- **The first half made almost all of it.** The held book was +298% at the end of June, then gave back about 40% from
  July on. The drive book peaked at +64% after September. SNDK was a pick in 10 of 12 months.
- **The 2026 held return was mostly intraday, not overnight.** It was +33% overnight (prior close → open) and +80%
  intraday (open → close), compounding to +137%. That is the reverse of SNDK alone, where 58% of buy and hold was
  overnight.

  | 2026 | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec | Year |
  | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
  | Overnight | +18.1% | +0.4% | −6.9% | +18.7% | +17.2% | +18.5% | −13.4% | +4.3% | −4.8% | −13.9% | +6.5% | −7.2% | +33% |
  | Intraday | +10.7% | +8.7% | +4.6% | +28.5% | +22.0% | +10.3% | −23.1% | +12.7% | +10.1% | +5.9% | −21.9% | +4.5% | +80% |

#### Adding a short to the top-5 held book (`ndx_top5_short_overlay.py`, `ndx_bottom_rank_short.py`)

2020 – Dec 11 2026, 2 bps per drive trade, no borrow cost. Outputs `ndx_top5_short_overlay_out.txt` and
`ndx_bottom_rank_short_out.txt`.

| Book | 2022 | 2024 | 2026 | Total | CAGR | Max DD | Months up |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Top-5 long held (baseline) | −62% | +160% | +137% | +1,415% | 48.4% | −71% | 51/84 |
| Held, go flat on drive-short days | −46% | +111% | +119% | +1,914% | 54.7% | −58% | 55/84 |
| **Held, flip short on drive-short days** | **−27%** | +68% | +93% | **+2,102%** | **56.7%** | **−52%** | 54/84 |
| Top-5 by drive-short rank, held short | +73% | −35% | −50% | −95% | −34.6% | −97% | 28/84 |
| 50/50 top-5 long / top-5 drive-short rank short | −5% | +40% | +25% | +70% | 8.0% | −36% | 44/84 |
| Bottom-5 drive-long rank, held short | +27% | +22% | −13% | −88% | −26.5% | −91% | 34/84 |
| Bottom-5 drive-long rank, drive short only | +4% | +5% | −12% | −8% | −1.1% | −23% | 39/84 |
| Bottom-5 by 3-month price return, held short | +75% | −35% | −42% | −90% | −28.1% | −94% | 32/84 |
| 50/50 top-5 long / bottom-5 drive-long rank short | −20% | +88% | +61% | +132% | 13.0% | −46% | 43/84 |
| 130/30 top-5 long / bottom-5 drive-long rank short | −67% | +265% | +193% | +1,906% | 54.6% | −79% | 52/84 |
| Top-5 held + bottom-5 drive short | −59% | +178% | +116% | +1,514% | 49.8% | −71% | 54/84 |
| Long top 5, short QQQ | −41% | +113% | +141% | +492% | 29.5% | −62% | 50/84 |
| QQQ buy and hold | −33% | +25% | +4% | +201% | 17.4% | −36% | 51/84 |

- **The only short that helps is the overlay on the held names themselves.** On a held name's red-drive day, it sells to
  flat or flips short at the 09:35 close. It covers at the drive stop or the close, then goes back long, so overnight it
  is always long.
  - The flip version is the best book here. It raises the total from +1,415% to +2,102% and cuts the drawdown from −71% to
    −52%.
  - It halves the 2022 loss (−62% → −27%) and cuts July 2026 from −34% to −11%.
  - Its cost is strong up-trend years, where red opens get bought: 2024 +68% vs +160%, 2026 +93% vs +137%.
  - Going flat instead of flipping sits between the two.
- **A separate short basket loses, whichever way it is ranked.**
  - The top of the drive-short ranking and the bottom of the drive-long ranking are both mostly volatile momentum names,
    not weak stocks. The 2026 bottom-5 lists held MSTR, NBIS, ARM, RKLB, LITE, ALAB, WDC, MRVL, APP and CRWV, several of
    which were top-5 long picks in nearby months. The drive score measures how big a name's daily moves are more than
    its direction.
  - Held short, these baskets made money only in 2022 (−88% to −95% overall).
  - The 3-month price-return losers bounce (−90%).
  - On today's members the short side is also shorting the survivors.
- **Pairing a short basket with the long book doesn't fix it.**
  - A 50/50 long/short cuts the drawdown to −36% to −46%, but at an 8–13% CAGR, below QQQ.
  - The 130/30 version only adds risk.
  - A QQQ hedge keeps the 2026 return but still falls 62% and makes +492% in total.
- **Caveats.**
  - The overlay's daily return is approximated as the close-to-close return plus 1× (flat) or 2× (flip) the drive-short
    return.
  - Fills are idealized: the 09:35 close, and the stop at the 5-min close.
  - The flip version needs the names to be shortable intraday.
  - The long side carries the same survivorship bias as above.

- The universe is today's members only, with fewer names before 2021 (cache coverage), so earlier years carry more
  survivorship.

## 1b. Monthly top-N books, 2017 – Dec 11 2026, split-corrected

> **Hindsight warning (2026-12-13):** these books pick from today's Nasdaq-100 list. On the list as it stood at each
> month-end, top 5 held makes +224% (12.6%/yr) instead of +10,250%, below QQQ. See
> [`drive_top_n_point_in_time_2017_2026.md`](drive_top_n_point_in_time_2017_2026.md) for the exact cost model, the
> point-in-time results, the mid-cap expansion (trend_q: 16.1%/yr out of sample vs QQQ 10.2%) and watchlists.

Asked 2026-12-13. This reruns the top 3 / 5 / 8 / 10, top-5 by-month and short-overlay tests from January 2017, after
fixing the data. It also gives $10k views: a fresh $10k each year, and $10k compounded after a 40% tax.

Scripts and outputs are in `logs/stock_pattern_20261212/`:

- The same scripts are run with `BARS_DIR=bars_2016` and `BOOK_START=2016-12-01` (or `2019-12-01` for the 2020 rerun).
- Outputs are in `runs_2017/` (`*_from2017_out.txt`, `*_from2020_out.txt`).
- `ndx_dollar_books.py` produces the dollar tables (`runs_2017/ndx_dollar_books_out.txt`).

### Data fixes

- **5-min SIP bars for Aug 2016 – 2021** were filled with `fetch_2016_2021.py` and `fetch_retry.py`. The first pass lost
  2018–21 to connection errors; refetching one ticker-year per call in 8 processes took 8 minutes. Alpaca's header says
  200 requests a minute, but 16 threads ran at over 5,000 a minute with no errors.
- **Bars are rebuilt into `bars_2016/`** from June 2016 (`BARS_START` / `BARS_OUT` in `build_bars.py`). 71–86 of the 99
  names have full data in each year from 2017; the rest listed later.
- **Splits.** `detect_splits.py` lists overnight jumps that match a split ratio. 37 splits are now in
  `sndk_patterns.SPLITS`, from AAPL / TSLA 2020, AMZN / GOOG / SHOP 2022 and NVDA / AVGO / LRCX 2024 through CRWD (4:1)
  and KLAC / BKNG in 2026.
  - KDP's 2018 special dividend and EXC's 2022 CEG spin-off are neutralized at the observed gap.
  - Real gaps are kept: ALNY 2016 and 2022, DXCM 2017 and 2024, FANG Mar 2020, NFLX Apr 2022, NBIS Sep 2025, SNPS Sep
    2025 and MRNA Aug 19 2026.
- **Data holes.** A close-to-close return across a gap of more than 5 calendar days is dropped. These are LITE's missing
  2022, NBIS's 2022–24 suspension, and SPCX's earlier listing.
- **Effect on the earlier 2020–26 results:**
  - Top-5 held: +1,415% → **+3,852%**.
  - Top-10 held: +1,024% → +2,020%.
  - 2026 top-5 held: +137% → **+182%**, and July 2026 −34% → −22% (CRWD's split).
  - 2022: −62% → −47%.
  - Drive books move only slightly, from the added data, e.g. top-3 drive +283% → +247% and top-10 +146% → +156%.

### Top 3 / 5 / 8 / 10, 2017 – 2026

| Book | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total | CAGR | Max DD |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Top 3 held | +42% | −13% | +35% | +34% | +84% | −45% | +35% | +238% | +154% | +221% | +8,331% | 57.0% | −59% |
| **Top 5 held** | +59% | −1% | +55% | +52% | +79% | −47% | +45% | +217% | +111% | +182% | **+9,567%** | **59.2%** | −57% |
| Top 8 held | +55% | +8% | +56% | +55% | +37% | −41% | +60% | +156% | +106% | +172% | +7,366% | 55.1% | −51% |
| Top 10 held | +55% | +4% | +56% | +52% | +38% | −39% | +65% | +123% | +92% | +135% | +5,236% | 49.8% | −50% |
| QQQ buy and hold | +31% | −1% | +38% | +48% | +27% | −33% | +54% | +25% | +20% | +4% | +440% | 18.7% | −36% |
| Top 3 drive long, 2 bps | +1% | −3% | −3% | −8% | +20% | +12% | +22% | +5% | +32% | +65% | +232% | 13.0% | −21% |
| Top 5 drive long, 2 bps | +5% | +1% | +5% | −7% | +24% | 0% | +16% | +18% | +10% | +43% | +173% | 10.7% | −23% |
| Top 8 drive long, 2 bps | +4% | 0% | +2% | −3% | +13% | +6% | +10% | +26% | +8% | +62% | +199% | 11.8% | −19% |
| Top 10 drive long, 2 bps | +2% | −2% | +1% | 0% | +11% | +4% | +10% | +24% | +9% | +50% | +157% | 10.1% | −15% |

At 10 bps the drive books make +27% (top 3), +20% (top 5), +4% (top 8) and −0.5% (top 10) over the ten years.

- **The held books keep their edge before 2020.** They beat QQQ in 2017 and 2019 and roughly match it in 2018. Top 5 is
  now the best size, ahead of top 3, and every size beats QQQ by a wide margin. All of them still lose 39–47% in 2022.
- **The drive book does not hold up before 2021.** It is about flat in 2017–2020 at 2 bps and loses at 10 bps. The top
  3's "positive every year" was true only from 2021: it lost in 2018, 2019 and 2020. Nearly all of the drive books'
  return comes from 2021 on, mostly 2024–26.
- **Top 5 by month (`ndx_drive_top5_monthly_from2017_out.txt`).**
  - The 2017–19 picks are a different set of names: AMD, NVDA, TSLA, SHOP, REGN, MELI and Yandex (now NBIS).
  - Held made money in 23 of 36 months then. Its worst months were Mar, Oct and Dec 2018 (−9% to −14%).
  - Over the ten years, held made money in 79 of 120 months (QQQ 77) and beat QQQ in 68.
  - The best month was Nov 2024 (+62%), and the worst is now Jul 2026 (−22%).

### Short overlay on the top-5 held book, 2017 – 2026

| Book | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total | CAGR | Max DD |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Top-5 held | +59% | −1% | +55% | +52% | +79% | −47% | +45% | +217% | +111% | +182% | +9,567% | 59.2% | −57% |
| Held, flat on drive-short days | +50% | +20% | +55% | +33% | +96% | −25% | +50% | +157% | +158% | +162% | +14,126% | 65.6% | **−40%** |
| **Held, flip short on drive-short days** | +41% | **+44%** | +54% | +15% | +110% | **+2%** | +54% | +104% | +204% | +131% | **+16,729%** | **68.4%** | −43% |
| Top-5 drive-short rank, held short | −34% | −30% | −25% | −27% | −34% | +47% | −50% | −45% | −60% | −50% | −99% | −35.3% | −99% |
| 50/50 long top 5 / short top 5 | +4% | −13% | +11% | +13% | +15% | +1% | −12% | +41% | +2% | +35% | +125% | 8.6% | −20% |
| Long top 5, short QQQ | +21% | 0% | +13% | +3% | +42% | −18% | −5% | +159% | +80% | +185% | +1,997% | 36.3% | −35% |
| QQQ buy and hold | +31% | −1% | +38% | +48% | +27% | −33% | +54% | +25% | +20% | +4% | +440% | 18.7% | −36% |

- **The overlay result holds from 2017.** Both versions beat plain holding and cut the drawdown from −57% to about −40%.
  The flip version is positive in every year, including 2018 (+44% vs −1%) and 2022 (+2% vs −47%).
- **The cost is strong up years.** The flip version trails in 2020 (+15% vs +52%), 2024 (+104% vs +217%) and 2026 (+131%
  vs +182%).
- **A separate short basket still loses nearly everything.**

### In dollars: $10k a year, and $10k compounded after tax (`ndx_dollar_books.py`)

**$10k fresh each year, profit taken out at year-end.** Returns compound only within the year.

| Book | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total profit | Losing years |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Top 3 held | 4,154 | −1,301 | 3,510 | 3,360 | 8,434 | −4,467 | 3,507 | 23,832 | 15,372 | 22,073 | $78,476 | 2 |
| Top 5 held | 5,862 | −79 | 5,544 | 5,209 | 7,898 | −4,687 | 4,514 | 21,686 | 11,082 | 18,183 | $75,212 | 2 |
| Top 10 held | 5,539 | 356 | 5,640 | 5,161 | 3,773 | −3,901 | 6,541 | 12,349 | 9,153 | 13,511 | $58,122 | 1 |
| **Top 5 held, flip short on drive-short days** | 4,078 | 4,377 | 5,418 | 1,455 | 11,040 | 160 | 5,350 | 10,409 | 20,389 | 13,130 | **$75,808** | **0** |
| Top 5 held, flat on drive-short days | 4,996 | 2,027 | 5,528 | 3,321 | 9,589 | −2,520 | 4,998 | 15,702 | 15,791 | 16,175 | $75,608 | 1 |
| Top 3 drive long, 2 bps | 141 | −299 | −258 | −757 | 2,010 | 1,187 | 2,183 | 519 | 3,209 | 6,496 | $14,431 | 3 |
| Top 5 drive long, 2 bps | 457 | 73 | 469 | −660 | 2,426 | −5 | 1,581 | 1,755 | 984 | 4,264 | $11,342 | 2 |
| Top 5 drive long, 10 bps | −345 | −750 | −447 | −1,457 | 781 | −948 | 741 | 1,301 | 726 | 3,010 | $2,612 | 5 |
| Top 10 drive long, 2 bps | 186 | −229 | 90 | −7 | 1,050 | 449 | 997 | 2,359 | 858 | 5,044 | $10,797 | 2 |
| QQQ buy and hold | 3,143 | −96 | 3,781 | 4,752 | 2,678 | −3,301 | 5,375 | 2,485 | 2,016 | 425 | $21,258 | 2 |

**$10k compounded, 40% tax on each year's net gain.** Losses carry forward, and 2026 is taxed through Dec 11. The table
shows the account value at each year-end.

| Book | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Tax paid | CAGR after tax | End with no tax |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Top 5 held, flip short on drive-short days** | 12.4k | 15.7k | 20.8k | 22.6k | 37.6k | 38.0k | 50.2k | 81.6k | 181k | **324k** | $209k | **42%** | $1.68M |
| Top 5 held, flat on drive-short days | 13.0k | 14.6k | 19.4k | 23.3k | 36.7k | 27.4k | 39.4k | 76.4k | 149k | 293k | $189k | 40% | $1.42M |
| Top 5 held | 13.5k | 13.4k | 17.9k | 23.5k | 34.7k | 18.4k | 26.7k | 64.7k | 108k | 225k | $143k | 37% | $967k |
| Top 3 held | 12.5k | 10.9k | 13.8k | 16.6k | 25.0k | 13.8k | 18.7k | 47.9k | 92.1k | 214k | $136k | 36% | $843k |
| Top 10 held | 13.3k | 13.6k | 18.2k | 23.9k | 29.3k | 17.8k | 29.4k | 51.2k | 79.3k | 144k | $89k | 31% | $534k |
| Top 3 drive long, 2 bps | 10.1k | 9.8k | 9.5k | 8.8k | 10.4k | 11.1k | 12.6k | 13.0k | 15.5k | 21.5k | $7.7k | 8% | $33k |
| Top 5 drive long, 2 bps | 10.3k | 10.3k | 10.6k | 9.9k | 11.6k | 11.6k | 12.7k | 14.1k | 14.9k | 18.7k | $5.8k | 7% | $27k |
| QQQ, taxed every year | 11.9k | 11.8k | 14.5k | 18.6k | 21.6k | 14.5k | 22.0k | 25.3k | 28.3k | 29.1k | $12.7k | 11% | $54k |

- **Without compounding, the held books end close together.**
  - Top 3 and top 5 make $75–78k on $10k a year, against $21k for QQQ.
  - The flip-short overlay makes as much ($75.8k) with no losing year. Its worst year is +$160 in 2022, against −$4,687
    for top-5 held.
- **With compounding, tax takes about 80% of the end value.**
  - Top-5 held goes from $967k to $225k, and the overlay from $1.68M to $324k, a 42% CAGR after tax.
  - Each year's tax payment leaves the account and stops compounding.
  - The overlay never had a down year, so it never had to rebuild after a 2022-style drop.
- **QQQ held without selling is taxed once at the end.** That leaves $36.4k, not $29.1k. The re-pick books realize
  short-term gains every year, so for them the yearly tax is the realistic case.
- **The drive-only books end at $19–22k after tax,** below QQQ.

### Caveats for this section

- **The universe is today's Nasdaq-100**, and the survivorship bias grows the further back the test goes: 2017 is scored
  on stocks that survived to 2026. The held books, and the top 3 most of all, are upper bounds.
- **The overlay's daily return is approximated** as the close-to-close return plus 1× or 2× the drive-short return, with
  idealized 09:35 fills, no borrow cost, and the names assumed shortable intraday.
- **The held books pay no trading costs** in these tables.
- **The tax model is simple:** a flat 40% on the net yearly gain, with no wash-sale or state detail.

## 2. FTNT, 2020 – Dec 11 2026

FTNT had a 5-for-1 split on 2022-06-23; the study's loader back-adjusts it, and the new script fetches split-adjusted bars.

| Book (compounded %) | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 26H1 | 26H2 | Total | Max DD |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Drive both ways | +52 | +33 | −4 | −9 | −9 | −24 | +8 | +67 | +120 | −52 |
| Drive long only | +14 | +59 | +6 | +13 | +4 | +7 | +23 | +28 | **+276** | **−23** |
| Drive long in daily up waves | +10 | +22 | −1 | +6 | +7 | −3 | +18 | +27 | +121 | −20 |
| Drive both, with the daily wave | −1 | +20 | −11 | −15 | −4 | −7 | +19 | +29 | +24 | −41 |
| Buy and hold | +39 | +142 | −32 | +20 | +61 | −16 | +94 | +13 | +711 | −39 |

| Open → close every session | 2 bps | 10 bps |
| --- | --- | --- |
| Buy at the open | +499% | +50% |
| Buy at the 09:35 close | +578% | +70% |

- **Buy and hold split:** −4% overnight and +746% intraday. The intraday part was up in every year except 2022, and the
  overnight part lost in 2022, 2023 and 2025.
- **Open → close:**
  - Averages +15.0 bps a session (t 2.7) against QQQ's +2.7.
  - Mondays are strongest (+34 bps); Wednesdays are slightly negative (−5 bps).
  - Of 94 Nasdaq-100 members with 500+ sessions since 2020, 6 have an open-to-close t above 2 (AAPL, FTNT, LIN, WMT, GOOG,
    MRNA) and none below −2.
- **Daily wave:** with-wave drives beat against-wave drives in only 5 of 8 periods, and the filter lowers every FTNT book.
- **Long intraday waves:** 59–80% start in the first 30 minutes, as on SNDK.
- **2026 alone:**
  - Buy and hold made +118% (−39% drawdown) and open to close every day +110% (−23%).
  - Drive both ways made +77%, drive long +58%, and with the daily wave +53%.

## 3. Every setup in 2026 on the 19 screened names

Top 10 drive long + top 10 drive short (NBIS on both lists), Jan 2 – Dec 11 2026.

### Top 10 ticker × setup

| # | Ticker | Setup | 26H1 | 26H2 | 2026 | Max DD |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | SNDK | With the daily wave (len 3, 23.6%, 10%) | +130% | +111% | **+385%** | −11% |
| 2 | SNDK | With the daily wave (len 5, 38.2%, 10%) | +156% | +72% | +341% | −14% |
| 3 | SNDK | Drive both ways | +104% | +116% | +340% | −22% |
| 4 | SNDK | With the daily wave (len 5, 23.6%, 10%) | +102% | +97% | +297% | −16% |
| 5 | SNDK | With the daily wave (len 3, 38.2%, 15%) | +156% | +54% | +295% | −14% |
| 6 | SNDK | Drive long only | +156% | +52% | +289% | −12% |
| 7 | SNDK | With the 10-session return | +85% | +87% | +245% | −17% |
| 8 | SNDK | Long in daily up waves | +136% | +45% | +241% | −7% |
| 9 | NBIS | Drive both ways | +94% | +57% | +204% | −26% |
| 10 | SNDK | With the daily wave (len 7, 23.6%, 15%) | +98% | +31% | +159% | −22% |

### Best setup per ticker vs buy and hold

| Ticker | Best setup | 2026 | Max DD | Buy and hold | B&H DD | Open → close |
| --- | --- | --- | --- | --- | --- | --- |
| SNDK | With the daily wave (len 3) | +385% | −11% | +188% | −75% | +37% |
| NBIS | Drive both ways | +204% | −26% | +1% | −72% | −39% |
| MRNA | Drive long only | +132% | −38% | +698% | −34% | +495% |
| ALAB | Drive long only | +95% | −32% | +13% | −63% | −3% |
| TER | Drive both ways | +86% | −16% | +17% | −58% | −13% |
| FTNT | Drive both ways | +77% | −16% | +118% | −39% | +110% |
| KLAC | Drive both ways | +55% | −29% | +17% | −58% | −14% |
| CSCO | Drive both ways | +46% | −19% | +53% | −30% | +21% |
| SNPS | With the daily wave (len 7) | +40% | −13% | −7% | −31% | −17% |
| TXN | Drive both ways | +40% | −15% | +59% | −24% | −6% |
| GOOG | Drive both ways | +20% | −23% | −16% | −34% | −9% |
| IDXX | Drive long only | +20% | −13% | +5% | −30% | +2% |
| MPWR | With the daily wave (len 5, 38.2%) | +17% | −18% | +50% | −33% | +2% |
| MSTR | With the daily wave (len 7) | +16% | −22% | −60% | −69% | −39% |
| ROST | With the daily wave (len 3, 38.2%) | +15% | −3% | +6% | −26% | −28% |
| GOOGL | Drive both ways | +13% | −23% | −14% | −34% | −11% |
| VRTX | Long in daily up waves | +4% | −4% | +15% | −15% | −6% |
| ADI | Drive both ways | −6% | −30% | +25% | −30% | −10% |
| LITE | With the daily wave (len 5, 38.2%) | −12% | −32% | +56% | −59% | −31% |

### Each setup, median over the 19 names

| Setup | 26H1 | 26H2 | 2026 | Max DD | Names > 0 |
| --- | --- | --- | --- | --- | --- |
| Drive long only | +15% | +7% | **+20%** | −15% | 13 |
| Drive both ways | +4% | +15% | +18% | −23% | 14 |
| Long in daily up waves (len 3) | +6% | +5% | +17% | **−10%** | 15 |
| Buy and hold | +52% | −15% | +17% | −34% | 15 |
| With the daily wave (len 3, 23.6%) | +2% | +9% | +14% | −15% | 14 |
| With the daily wave (len 5, 23.6%) | +2% | +9% | +13% | −16% | 14 |
| With the daily wave (len 5, 38.2%) | +2% | +6% | +12% | −17% | 13 |
| With the daily wave (len 7, 23.6%, 15%) | +3% | +5% | +10% | −19% | 15 |
| With the daily wave (len 3, 38.2%, 15%) | +2% | +2% | +6% | −16% | 11 |
| With the 10-session return | +1% | +4% | +5% | −20% | 12 |
| Open → close every session | +26% | −27% | −9% | −40% | 6 |

## What this means

- **Don't pick drive tickers from the last 3 months of drive results.** They don't carry forward. Daily range and a longer
  record (the drive needs roughly a 4.5% daily range, per the SNDK / META / MU tests) are the better starting points; whether
  either predicts the next month is untested.
- **The daily wave filter is a ticker-specific tool, not a default.**
  - It held up on SNDK, as it did in 2025–26.
  - On FTNT and most of the 19 names, plain drive long or drive both did better.
  - Run `drive_daily_wave_check.py` on a name before using the filter, and compare it against the 10-session return.
- **Drive long in daily up waves is the steadiest single setup across names in 2026:** about buy and hold's median return
  with a third of its drawdown.
- **Check where a ticker makes its money before choosing the setup.**
  - Overnight-driven names (SNDK, MU, MRNA) need the overnight hold.
  - Intraday-drift names (FTNT, AAPL) suit open → close holding.
  - The drive is for names that trend inside the day both ways (SNDK, NBIS).

## Caveats

- **Selection is in sample for 26H2.** The 19 names were picked on Sep 15 – Dec 11 drive results. 26H1 is the clean
  period: there drive long's median was +15% and drive both's +4%.
- **"Best setup per ticker" is chosen after the fact** from 11 books. Earlier tests found a setup that wins one period usually
  doesn't win the next.
- **2 bps round trip is optimistic.** At 10 bps each drive book loses about 0.08% a trade, roughly 10 points over 2026's
  ~120 trades. Shorts assume the stock can be borrowed, and stops fill at the 5-min close.
- **The member list is today's Nasdaq-100,** so it is survivorship-biased toward names that rose.

## Next steps

- [x] Top-3 / 10 drive names held monthly and the top-3 drive long book vs QQQ on point-in-time Nasdaq-100 members (daily bars for former members): see `drive_top_n_point_in_time_2017_2026.md`
- [x] Monthly top-10 drive long book on point-in-time members (needs bars for former members) and with real fill costs: see `drive_top_n_point_in_time_2017_2026.md`
- [ ] Test whether daily range or a 6–12 month drive record predicts next month's drive result across the Nasdaq-100
- [ ] FTNT open → close drift: check it with MOO / MOC fills and 2018–2019 data before trading it
- [ ] Overnight hold with the daily wave as its trend gate on SNDK / MU / MRNA
- [x] (done in `drive_top_n_point_in_time_2017_2026.md`: on point-in-time members the edge is gone; go flat beats flip after costs) Top-5 held + red-drive flip-short overlay on point-in-time members, with real 09:35 fills and short availability (the 2017–2026 rerun on today's members holds up: +16,729% vs +9,567% held, positive every year)
