# High-growth ticker patterns: crash pause (R1) and puts for restricted shorts (R3)

2026-12-23. Two research steps of `dev/active/HIGH_GROWTH_TICKER_PATTERNS_PLAN.md`. Both ideas fail their tests, whose
rules were written down before the first run. Nothing is built from them.

## 1. Crash pause (R1): none of the mechanisms helps

`analysis_scripts/hgtp_crash_pause.py` (15 seconds). The book of the live settings ($30k, 3 slots), simulated again bar by
bar and equal to the frozen ledger trade for trade, 2020-01-02 .. 2026-12-18. Crash = the P&L on QQQ's 20 worst days of
the period.

| Mechanism | 2020–23: P&L | crash | worst day | max drawdown | 2024–26: P&L | crash | worst day | max drawdown |
|---|---|---|---|---|---|---|---|---|
| **none** | **$20.1k** | −$3.0k | −$2.9k | −$3.0k | **$73.9k** | −$1.4k | −$1.2k | −$3.0k |
| C1 emergency stop 0.75 ADR | 15.8 | −2.8 | −1.0 | −3.4 | 70.2 | −4.7 | −1.7 | −3.0 |
| C1 1.0 ADR | 19.7 | −3.6 | −1.4 | −3.0 | 69.3 | −3.9 | −1.5 | −3.4 |
| C1 1.5 ADR | 21.8 | −3.0 | −1.6 | −2.8 | 72.7 | −1.4 | −1.2 | −2.9 |
| C2 no new entries at −3 / −5 / −7% | 20.6 | −3.0 | −2.4 | −3.0 | 73.9 | −1.4 | −1.2 | −3.0 |
| C2 close all at −3% | 20.2 | −2.7 | −1.2 | −3.8 | 64.2 | −2.6 | −1.1 | −4.0 |
| C2 close all at −5% | 20.2 | −3.9 | −1.8 | −3.1 | 66.3 | −2.9 | −1.6 | −3.0 |
| C2 close all at −7% | 20.2 | −3.0 | −2.2 | −3.5 | 72.4 | −3.0 | −2.3 | −3.0 |
| C3 no dip-buys while QQQ −1.5% | 16.0 | −2.0 | −2.9 | −3.0 | 63.1 | +0.5 | −1.2 | −3.0 |
| C3 QQQ −2% | 18.7 | −2.9 | −2.9 | −3.0 | 67.8 | −0.2 | −1.2 | −3.0 |
| C3 QQQ −3% | 20.1 | −3.0 | −2.9 | −3.0 | 69.3 | −1.4 | −1.2 | −3.0 |
| C4 at most 1 dip-buy a day | 10.7 | −2.1 | −2.9 | −4.5 | 67.6 | +1.1 | −1.1 | −3.0 |
| C4 at most 2 | 17.8 | −3.0 | −2.9 | −3.0 | 71.7 | −0.8 | −1.2 | −3.0 |

- **No setting passes 2020–23**, where the settings had to be chosen. The user's rule (max drawdown cut by a quarter for at
  most 10% of the P&L) isn't near either: over all years the best cut is 3.5% (C1 at 1.5 ADR).
- **Emergency stops and closing everything sell near the low.** They cut the single worst day (−$2.9k to between −$1.2k and −$2.3k),
  but lose more on other bad days, because the trades often recover by the close. On QQQ's worst days they usually made
  the loss larger, and any slippage of such an exit comes on top (not in the table; 25 bps more changes no verdict).
- **"No new entries" does almost nothing:** it stopped one trade in seven years, a losing one ($440). It misses the rule
  only because it leaves the 20 worst QQQ days as they are. The trades are open before the loss is there.
- **The worst losses aren't market crashes.** The worst day (2020-07-15) is mostly BE, up 24% against a fade. The other
  drawdown, June–July 2025, is 22 trading days of smaller losses, which no one-day rule reaches.
- **On the point-in-time gap-down universe** (tickers nobody picked; at most 3 a day at $10k) buying fewer dips a day helps
  most: at most 1 a day turns −$3.2k into +$3.8k and the max drawdown from −$19.1k into −$7.2k. But that trade has no edge
  there, so less of it is better. In the book, C4 at 1 costs 17% of the P&L and deepens the drawdown.

**So the book goes without an automatic crash pause,** as decided for this case: the pause by hand (C5) stays, and the
capital controls the risk. Not tested: hedges, smaller positions in a volatile market, and a crash like 2020 with all ten
tickers listed.

## 2. Puts instead of restricted shorts (R3): they don't pay

`analysis_scripts/hgtp_puts.py` (45 seconds the first time; reads Alpaca's option trades, no orders). The 48 shorts since
2024-02-05 that the short-sale restriction forbids made +$7.0k as shorts at $10k each. Alpaca has option trades but no
quote history, so prints stand for the mid and the spread is assumed.

- 10 of the 48 don't fit: one contract stands for more than 1.5 slots. 3 have no print to enter on. **35 puts** remain;
  as shorts they made +$5.8k.
- Only 17 of the 35 have a print at the exit. The others are valued twice: at what the put is worth exercised (too low) and
  by a model at the volatility of the entry (an estimate: the exits with a print are 0.99 of it on average).

| Spread | At exercise value | without the 2 best | By the model | without the 2 best |
|---|---|---|---|---|
| 0% | +$1.7k | −$0.8k | +$7.1k | +$4.5k |
| 5% | −$1.6k | −$3.8k | +$3.7k | +$1.4k |
| 7.5% | −$3.2k | −$5.4k | +$2.0k | −$0.2k |
| **10% (the test)** | **−$4.9k** | **−$6.9k** | **+$0.3k** | **−$1.8k** |

**It fails with both values.** By the model it isn't far off: exits 10% higher would pass. **At a 5% spread it is
undecided**, and the live engine has seen spreads of 5–12%. So this isn't proof that puts never work; it says the case for
building them isn't there. Better evidence would need recorded option quotes on such days. The model's price was added
after the first run, when so many exits turned out to have no print.

**Alpaca's asset flags don't show the restriction** (`hgtp_plan_checks/ssr_flags.py`, which reads today's flags, so its
list changes daily). Of the 34 liquid stocks and funds that traded 10%+ lower on
2026-12-22, and so were restricted on the 23rd, 19 were marked shortable and easy to borrow (RGTI and ALAB among
them); the other 15 were leveraged or inverse funds, never shortable there. The check on our own bars is needed.

## 3. Recommendation for the book (2026-12-24)

- **Run it as checked in:** 12 rules, 3 slots, no crash pause, no puts, restricted shorts skipped. Without either idea the
  only brakes are the size of the capital and the stop rule (25% of the capital below the peak, or below zero after 250
  trades).
- **Expect about +0.4% a trade,** the 2020–23 average, not 2026's. The tickers were chosen knowing 2025 and 2026.
- **Mock, then paper, then 1 share an order, then $10,000.** Real costs decide: the backtest charges 15 bps a round trip,
  and 10 bps more would take a quarter of the expected edge.
- **Doubling on three-trade days stays off the live account at first.** It doubles every position opened together with the
  third trade, sometimes all three. It made +$42k of extra backtest P&L, but only +$9k of that
  before 2025, and three positions falling 20% on one day would cost 40% of the capital instead of 20%.

How to run it: `guides/HGTP_ENGINE_GUIDE.md`.
