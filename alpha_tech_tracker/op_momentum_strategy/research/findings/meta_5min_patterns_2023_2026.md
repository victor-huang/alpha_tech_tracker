# META 5-min chart patterns, 2023–2026

Asked 2026-12-12, after the SNDK study ([`sndk_5min_patterns_2025_2026.md`](sndk_5min_patterns_2025_2026.md)): the same
analysis on META. Same scripts with `TICKER=META` (`logs/stock_pattern_20261212/sndk_patterns.py`, `sndk_regime.py`,
`sndk_book.py`); outputs `meta_out.txt`, `meta_regime_out.txt`, `meta_book_out.txt`, `meta_rules.pkl`,
`meta_regime_trades.csv`.

## Summary

**META has no intraday 5-min pattern worth trading at 5 bps a side.** Nothing found on Jan–Jun 2026 held in any of four test
periods, and the two patterns that worked on SNDK lose on META in nearly every period.

- **Scan:** 18,032 rules from the same ~30 features (5-min and daily MA8 / 20 / 50 / 200 included). In sample nothing reached
  t ≥ 3 (SNDK had 3), the best 50 averaged only +32 bps, and none was positive in all four tests (2026 H2, 2025, 2024, 2023).
  Only 11–22% of all rules were positive in a test period (SNDK 31–33%).
- **Every fixed-time entry loses after cost** in every period, long or short, at 09:35, 09:45, 10:30, 12:30 and 14:30
  (−2 to −28 bps a trade).
- **The opening drive both ways loses** in 4 of 5 periods: −22% / −38% / −12% / −28% / +7% summed (2023 / 2024 / 2025 /
  2026 H1 / 2026 H2), 37–46% won. On SNDK it was positive in all three periods.
- **The VWAP pullback in the daily MA20 trend's direction loses** in all 5 periods (−2 to −20 bps a trade).
- Together: −129 points from 2023 to Dec 2026, worst drawdown −134.

## Does META's daily chart help? (`daily_context.py`)

Asked next: condition the intraday trades on META's daily chart patterns and daily MA8 / 20 / 50 / 200. 43 daily
conditions fixed in advance and known at the open: above / below each daily MA, full MA stack up / down, MA20 rising and
above it, pullback to the MA20 or MA50 in an uptrend, extended > 2 ADR from the MA20 or > 1 ADR from the MA8, MA20 / MA50
reclaimed or lost, MA8 × MA20 crosses, 20- and 55-day closing highs / lows, inside day, NR7, wide-range day, big up / down
day, 3 up / down closes, close in the top / bottom 20% of the range, outside days, hammer, shooting star, 5-day return
beyond ±2 ADR, today's gap. Twelve intraday trades on the next session (long / short at 09:35, 10:00 or 10:30 held to
close, drive both ways hold / trail, drive long or short only, VWAP pullback long / short). Chosen on 2019-08 – 2022
(852 sessions), tested on 2023 – 2026-12-11 (982). Outputs `logs/stock_pattern_20261212/meta_daily_out.txt`,
`meta_daily_context.csv`.

**It doesn't help.**

- Every trade loses unconditionally (−4 to −19 bps), so a filter would have to flip the sign.
- Of 484 condition × trade cells with ≥ 20 trades in each period, 20% are positive in discovery and 18% in the test;
  rank correlation between the two periods +0.10. No cell reaches t ≥ 2 in discovery; the 4 cells at t ≥ 1.5 average
  +0.6 bps in the test.
- The well-known setups looked good on 2019–2022 and lost on 2023–2026: gap up > 0.5 ADR → buy 09:35 (+39 → +1 bps),
  5-day selloff > 2 ADR → buy 09:35 (+19 → −25), at the MA20 in an uptrend → drive long (+19 → −19), lost MA50 → short at
  10:00 (+38 → −26), gap down → drive short (+37 → −41).

**One cell held:** the session after META closes back below its daily MA20, the opening drive both ways with the trail
exit made +32.6 bps (49 trades) on 2019–2022 and +24.2 bps (51) on 2023–2026, positive in all seven years 2020–2026.
It does not generalise: on all 177 stocks the same event gives −11.1 bps a trade (14,496 trades), worse than ordinary
sessions (−8.7), and only 20% of tickers are positive (`ma_cross_drive.py`, `ma_cross_drive_out.txt`). Picked from 484
cells and unique to META, it is most likely chance: about 14 trades a year, not a strategy.

The daily chart doesn't turn META into an intraday ticker. Its daily range (~2.5%) is the limit.

## Why META differs from SNDK

| | META | SNDK |
| --- | --- | --- |
| Median daily range (high − low / open) | 2.2–2.7% (2023–2026) | 6.0% (2025), 7.4% (2026) |
| Average open-to-close move | +29 bps (2023), +3 (2024), −6 (2025), −6 (2026) | +49 bps (2025), +31 (2026) |
| Drive trades gaining ≥ 2% | 5–10% | 22–34% |
| Drive trades gaining ≥ 5% | 0–1% | 8–17% |

META's whole day is about a third of SNDK's range, so 10 bps of cost takes a far larger share of each move, and its first
bar does not set the day's direction (drive longs won 37–46%, with winners rarely past 2%). This matches the 177-stock
study ([`single_stock_pattern_following_2020_2026.md`](single_stock_pattern_following_2020_2026.md)): the opening-drive and
pullback edge only appears in the most volatile fifth of stock-days (20-day range ≥ 4.5%), and META sits in the lower
middle. It also matches the wave studies: META −8.74% on the best 2026 wave configuration, and tuning its box settings
did not hold out of sample (ticker-tuning doc, Findings 2–3).

## Results

### Scan (`TICKER=META sndk_patterns.py`)

Sessions: discovery 2026 H1 123; tests 2026 H2 114, 2025 248, 2024 249, 2023 248.

| Rule set | Combos | Discovery bps | 2026 H2 | 2025 | 2024 | 2023 | Positive in every test |
| --- | --- | --- | --- | --- | --- | --- | --- |
| All | 18,032 | −10.6 | −11.5 (22% +) | −11.1 (15% +) | −10.9 (11% +) | −11.1 (19% +) | 0% |
| Top 50 by discovery t-stat | 50 | +32.5 | +1.2 (48% +) | −6.0 (30% +) | +30.6 (40% +) | −30.8 (18% +) | 6% |
| Top by discovery mean (t ≥ 2) | 5 | +45.1 | −1.0 | +2.1 | +1.7 | −66.9 | 0% |
| t ≥ 2.5 and > +20 bps in every test | 0 | | | | | | |

### Preset patterns with the daily MA20 trend gate (`TICKER=META sndk_regime.py`)

Sessions in a daily up / down / neutral regime: 2023 184 / 18 / 46, 2024 143 / 40 / 66, 2025 105 / 77 / 66,
2026 H1 26 / 63 / 34, 2026 H2 48 / 45 / 21.

Net bps a trade, hold to close unless noted (trades):

| Pattern | Side | Gate | 2023 | 2024 | 2025 | 2026 H1 | 2026 H2 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Drive | long | any day | −1.2 (145) | −4.7 (117) | −11.5 (108) | −19.3 (55) | +22.6 (49) |
| | short | any day | −19.8 (102) | −24.9 (132) | +0.2 (140) | −26.2 (67) | −6.8 (65) |
| VWAP pullback, trail | long | daily up | −3.7 (122) | −14.6 (77) | −18.6 (61) | −4.5 (8) | −39.7 (24) |
| | short | daily down | −7.0 (11) | −20.6 (15) | +21.0 (45) | −14.8 (36) | +9.6 (17) |
| 5-min MA20 pullback | long | daily up | +2.7 (120) | −28.1 (93) | −26.8 (66) | +4.4 (9) | −27.5 (34) |
| | short | daily down | +29.5 (10) | −28.5 (13) | +1.7 (42) | −12.5 (35) | +20.5 (24) |
| Break of the 10:30 high / low | long | daily up | −5.9 (81) | −14.2 (46) | −28.1 (37) | −23.2 (7) | +0.7 (14) |
| | short | daily down | −6.8 (7) | −5.0 (9) | −9.4 (38) | +8.6 (20) | −15.5 (18) |

Some "against the daily trend" cells are positive (for example drive long in a daily downtrend, 2023 +107 bps on 7 trades,
2024 +24 on 21), but they flip sign from year to year and rest on 7–33 trades; full table in `meta_regime_out.txt`.

### Drive both ways + trend VWAP pullback (`TICKER=META sndk_book.py`)

| Period | Leg | Trades | bps / trade | Won | ≥ +2% | Sum % |
| --- | --- | --- | --- | --- | --- | --- |
| 2023 | drive | 247 | −8.9 | 39% | 9% | −21.9 |
| | VWAP trend | 133 | −4.0 | 52% | 2% | −5.3 |
| 2024 | drive | 249 | −15.4 | 37% | 5% | −38.3 |
| | VWAP trend | 92 | −15.6 | 47% | 1% | −14.3 |
| 2025 | drive | 248 | −4.9 | 38% | 7% | −12.2 |
| | VWAP trend | 106 | −1.8 | 53% | 5% | −1.9 |
| 2026 H1 | drive | 122 | −23.1 | 32% | 7% | −28.2 |
| | VWAP trend | 44 | −12.9 | 43% | 2% | −5.7 |
| 2026 H2 | drive | 114 | +5.8 | 46% | 10% | +6.6 |
| | VWAP trend | 41 | −19.3 | 46% | 0% | −7.9 |

## What this means

- Don't trade META intraday with these rules; for META the money in earlier studies was overnight (ticker-tuning doc,
  Finding 13), not in-session.
- What SNDK has and META lacks is range: a ticker needs a daily range of roughly 4.5% or more before the opening-drive and pullback
  patterns clear cost. Screen for that first and pattern-hunt second.

## Caveats

- Same method, stop (0.3 ADR, ≈ 0.7% on META) and cost as the SNDK study; a wider stop was not tried.
- META's spread is tighter than SNDK's, so 5 bps a side may overstate its cost, but that doesn't rescue it: before cost
  the drive both ways averages about 0 bps a trade over 2023–2025 (−9 / −15 / −5 net).
