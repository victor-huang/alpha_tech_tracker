# Run 1: the idle slot on two-trade days, live settings

**+$113.1k against +$96.1k for the plain book (+$17.1k, +18%), drawdown −12.0% from −10.1%, better in every year.**
The gain is a little larger than at the study's settings (+$15.0k), so it holds.

Period 2020-01-02 .. 2026-12-22, 1,502 trades on 965 days. Fixed $10k a slot on $30k, not compounded, after the study's cost
(15 bps a round trip, or 1 cent + 5 bps when more), before tax. Live settings: the config's ranks, restricted shorts skipped
(also for added money), no stop check after 15:45, days with missing bars kept.

**Sizing:** on a day with two trades, the unused $10k is split over the trades still open once no other rule can fire: at
10:00 when MRNA is not in its MA-up stage, else at 10:30. Never more than $30k in use.

| | Book | With idle slot |
| --- | --- | --- |
| Total | +$96,059 | **+$113,125** |
| In whole shares | +$95,147 | +$111,813 |
| Max drawdown (of $30k) | −10.1% | −12.0% |
| Worst day (2020-07-15) | −$2,858 | −$3,184 |
| Daily Sharpe (days with a trade) | 2.84 | 2.93 |
| Months up | 59 of 84 | 59 of 84 |

## By year

| Year | Book | With idle slot | Change | Return on $30k |
| --- | --- | --- | --- | --- |
| 2020 | +$4,169 | +$5,612 | +$1,443 | +18.7% |
| 2021 | +$8,534 | +$9,902 | +$1,368 | +33.0% |
| 2022 | +$6,399 | +$7,066 | +$667 | +23.6% |
| 2023 | +$2,163 | +$3,278 | +$1,115 | +10.9% |
| 2024 | +$15,423 | +$20,869 | +$5,446 | +69.6% |
| 2025 | +$29,534 | +$31,955 | +$2,421 | +106.5% |
| 2026 (to 12-22) | +$29,837 | +$34,444 | +$4,607 | +114.8% |
| **Total** | +$96,059 | +$113,126 | +$17,066 | +377.1% |

## 2026 by month

| Month | Book | With idle slot |
| --- | --- | --- |
| Jan | +$3,256 | +$4,359 |
| Feb | +$3,229 | +$3,940 |
| Mar | +$4,074 | +$3,068 |
| Apr | +$2,743 | +$3,532 |
| May | +$1,089 | +$997 |
| Jun | +$2,241 | +$2,047 |
| Jul | +$2,582 | +$3,450 |
| Aug | +$1,525 | +$1,858 |
| Sep | +$22 | +$209 |
| Oct | +$3,592 | +$4,725 |
| Nov | +$4,148 | +$4,650 |
| Dec (to 12-22) | +$1,336 | +$1,610 |

## What the added money did

- 243 two-trade days: +$70 a day (std err $17), 56% of them up, best +$1,563, worst −$508.
- Added at 10:00 on 111 days (+$7.4k) and at 10:30 on 132 days (+$9.7k): both work.
- 2025–26 make 41% of the gain, so it is spread over the years; the best 10 days still make 49%.

## Cautions

- More money at work rather than a better edge: the Sharpe hardly moves and the drawdown grows with the P&L.
- A backtest on 5-min closes, not fills; the rules and tickers were chosen on data that includes 2025–26.
- The engine can't add to an open trade yet.

**Verdict: worth building.** It stays within the $30k and held up at the live settings.

## Rebuild

```bash
python -W ignore alpha_tech_tracker/op_momentum_strategy/analysis_scripts/ten_ticker_intraday_dec_2026/sizing_live.py
```

15 seconds, from the repo root. `--lab-settings` runs the study's looser settings instead. Findings doc: section 22.
