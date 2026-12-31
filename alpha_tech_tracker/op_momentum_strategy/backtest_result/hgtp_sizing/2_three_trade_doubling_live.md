# Run 2: doubling three-trade days, live settings

**Doubling alone: +$146.7k against +$96.1k for the plain book (+$50.7k, +53%), drawdown −12.4% from −10.1%. With the idle
slot of run 1 as well: +$163.8k (+$67.7k).** The gain is smaller than at the study's settings (+$56.7k) but holds. 83% of it
is from 2025–26.

Period 2020-01-02 .. 2026-12-22, 1,502 trades on 965 days. Fixed $10k a slot on $30k, not compounded, after the study's cost
(15 bps a round trip, or 1 cent + 5 bps when more), before tax. Live settings: the config's ranks, restricted shorts skipped
(also for added money), no stop check after 15:45, days with missing bars kept.

**Sizing:** when the third trade fires, $10k more goes into each trade still open (the third is $20k from its entry). Up to
$60k in use: 2× intraday margin on $30k, or $60k of capital.

| | Book | Doubling | Idle slot + doubling | Every trade doubled |
| --- | --- | --- | --- | --- |
| Total | +$96,059 | **+$146,723** | **+$163,789** | +$192,118 |
| In whole shares | +$95,147 | +$145,570 | +$162,235 | +$190,295 |
| Max drawdown (of $30k) | −10.1% | −12.4% | −12.4% | −20.3% |
| Worst day (2020-07-15) | −$2,858 | −$2,858 | −$3,184 | −$5,716 |
| Daily Sharpe (days with a trade) | 2.84 | 2.92 | 3.05 | 2.84 |
| Months up | 59 of 84 | 58 of 84 | 58 of 84 | 59 of 84 |

## By year

Change and return are for idle slot + doubling; on $60k of capital the return halves.

| Year | Book | Doubling | Idle slot + doubling | Change | Return on $30k |
| --- | --- | --- | --- | --- | --- |
| 2020 | +$4,169 | +$4,169 | +$5,612 | +$1,443 | +18.7% |
| 2021 | +$8,534 | +$9,837 | +$11,205 | +$2,671 | +37.3% |
| 2022 | +$6,399 | +$12,184 | +$12,851 | +$6,451 | +42.8% |
| 2023 | +$2,163 | +$518 | +$1,633 | −$529 | +5.4% |
| 2024 | +$15,423 | +$18,783 | +$24,229 | +$8,806 | +80.8% |
| 2025 | +$29,534 | +$53,147 | +$55,568 | +$26,034 | +185.2% |
| 2026 (to 12-22) | +$29,837 | +$48,085 | +$52,692 | +$22,855 | +175.6% |
| **Total** | +$96,059 | +$146,723 | +$163,789 | +$67,730 | +546.0% |

## 2026 by month

| Month | Book | Doubling | Idle slot + doubling |
| --- | --- | --- | --- |
| Jan | +$3,256 | +$4,818 | +$5,921 |
| Feb | +$3,229 | +$3,046 | +$3,757 |
| Mar | +$4,074 | +$7,114 | +$6,108 |
| Apr | +$2,743 | +$2,383 | +$3,171 |
| May | +$1,089 | +$1,600 | +$1,507 |
| Jun | +$2,241 | +$3,267 | +$3,073 |
| Jul | +$2,582 | +$3,744 | +$4,612 |
| Aug | +$1,525 | +$4,169 | +$4,502 |
| Sep | +$22 | +$1,064 | +$1,251 |
| Oct | +$3,592 | +$6,364 | +$7,497 |
| Nov | +$4,148 | +$7,960 | +$8,462 |
| Dec (to 12-22) | +$1,336 | +$2,556 | +$2,830 |

## What the added money did

- 147 three-trade days (163 at the study's settings, before restricted shorts were skipped): +$345 a day (std err $71), 63%
  of them up, best +$5,005, worst −$1,201.

| Third trade at | Days | Added a day | Added in total |
| --- | --- | --- | --- |
| 09:35 | 19 | +$921 | +$17.5k |
| 09:45 | 13 | +$479 | +$6.2k |
| 10:00 | 93 | +$298 | +$27.7k |
| 10:30 | 22 | −$35 | −$0.8k |

| | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Three-trade days | 0 | 5 | 4 | 4 | 11 | 45 | 78 |
| Change from doubling | $0 | +$1.3k | +$5.8k | −$1.6k | +$3.4k | +$23.6k | +$18.2k |

Leaving out the 10:30 additions changes little: +$164.6k instead of +$163.8k, same drawdown.

## Cautions

- **83% of the gain is from 2025–26,** and the best 10 days make 53% of it. Only 24 three-trade days before 2025.
- **The small drawdown may not last:** the worst day had two trades, so the doubling missed it. The worst three-trade day
  was −$2,176 (2024-06-26).
- A backtest on 5-min closes, not fills; the rules and tickers were chosen on data that includes 2025–26.
- The engine can't add to an open trade yet.

**Verdict: paper trade it first.** The gain holds at the live settings, but it needs $60k or 2× margin and rests on two years.

## Rebuild

```bash
python -W ignore alpha_tech_tracker/op_momentum_strategy/analysis_scripts/ten_ticker_intraday_dec_2026/sizing_live.py
```

15 seconds, from the repo root. `--lab-settings` runs the study's looser settings instead. Findings doc: section 22.
