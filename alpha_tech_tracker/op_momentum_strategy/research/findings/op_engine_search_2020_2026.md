# OP engine strategy search, 2020–2026

Run overnight on 2026-12-12 (01:03–04:10 PT), about 1,900 backtests. Raw outputs, scripts and every round's
tables: `logs/op_search_20261212/` (RESULTS.md).

## Summary

No configuration of the OP engine makes reliable money from 2020 to 2026 on a broker that can't short inverse
leveraged ETFs. All figures are on $15k at 5 bps cost per side.

- **Stock strategy (what EC2 runs):** loses after cost. The average trade earns +0.03% before cost against 0.10% cost per round trip.
- **Leveraged ETFs, both directions, QQQ regime filter MA8:** +$74k on 29 ETFs (+494% of $15k, not compounded), every year
  positive. Choosing settings each year from earlier years only: about +$45k over 2021–2026, roughly +50% a year.
- **The catch:** nearly all of that profit is shorting inverse ETFs (FNGD, SOXS, LABD, SQQQ…), which Alpaca marks not
  shortable. Allowed only Alpaca-shortable shorts, the same strategy makes about +$2k.

Open question: can TradeStation borrow those inverse ETFs for intraday shorts, and at what fee?

## Setup

Every result comes from the selector backtest, which the engine replay matches to within $25 on 61–63 of 63 test days.

| Item | Setting |
| --- | --- |
| Period | 2020-01-01 to 2026-12-11, SIP 5-min bars |
| Capital | $15,000, reset each day (yearly % = $ ÷ $15k, not compounded) |
| Cost | 5 bps per side (live fills Apr–Jun 2026 cost about 4.5 bps); ETFs also checked with half-cent spread + 1 bp |
| Train / test | Choose on 2020–2023, confirm on 2024–2026; a config counts only if both are positive |
| Robustness | Neighbouring settings, random picks from the same list, P&L without the 10 best trades, walk-forward choice |
| Engine parity | Replays of Mar–May 2025 and Sep–Nov 2026 vs the backtest for the same days |

Rule variants were tested on an in-memory copy of the signal code (`logs/op_search_20261212/exp/run_patched.py`);
no engine code was changed.

## Stock strategy results

The stock strategy has no edge after cost; stock lists that look good do so only with hindsight.

| Test | Result (2020–2026, 5 bps) |
| --- | --- |
| EC2 config (M1 menu) | −$59k; average trade +0.03% before cost vs 0.10% cost |
| One change at a time (top-N, sizing, regime, EV/score/volume gates, exits) | No lever makes both train and test reliably positive |
| Time of day (15 start times × OR bars × stop × trailing, 180 runs) | Only the 09:30 open shows gross edge |
| Today's hand-picked list, 09:30 / 6 bars, stop 0.9, OR ≥ 4% | +$39–54k |
| Same list, random picks instead of the selector | About as good: the gain is the list, not the rule |
| Point-in-time lists (top 20 / 60 by volume and range, rebuilt yearly) | +$11k at best, t < 1; quarterly lists mostly lose |
| Gap-and-go filter (gap ≥ 6% in trade direction) | +$6–21k, 5–6 of 7 years; needs an engine change |
| Symmetric bull rule on point-in-time lists | +$4–8k more, all from 2022; test period turns negative |

## Leveraged ETF results

The best result is 29 leveraged ETFs traded both ways: 09:30 opening range of 6 bars, stop 0.9, no trailing exit, and
long signals skipped after QQQ closes below its 8-day average (`--regime-filter --regime-ma 8`). It made +$74.1k
(+$79.0k with half-cent + 1 bp cost), and it runs with the engine's existing flags.

Yearly gain, % of $15k (not compounded; 2026 runs to Dec 11):

| Year | All shorts allowed | Alpaca-shortable names only |
| --- | --- | --- |
| 2020 | +70% | −39% |
| 2021 | +38% | −23% |
| 2022 | +83% | −31% |
| 2023 | +43% | +2% |
| 2024 | +106% | +43% |
| 2025 | +145% | +68% |
| 2026 | +10% | −5% |
| **Total** | **+494%** (+$74.1k) | **+14%** (+$2.2k) |

### How the ticker lists were picked

The lists were chosen by name before testing, never trimmed to the winners.

1. **7 bull ETFs:** TQQQ, SOXL, TNA, UPRO, TECL, LABU, FNGU, the most-traded 3× bull funds on the main indexes and
   sectors. Index ETFs (QQQ, SPY, IWM, SMH, XLK) tested alongside had no edge.
2. **14 ETFs:** the same 7 plus their inverse twins SQQQ, SOXS, TZA, SPXU, TECS, LABD, FNGD.
3. **29 ETFs:** plus an unseen second set as an out-of-sample check: FAS/FAZ, ERX/ERY, NUGT/DUST, YINN/YANG, TMF/TMV,
   UDOW/SDOW, CURE, NAIL, DPST. Alone it was weak (+$15.5k, negative without its 10 best trades); merged with the 14 it
   lifted the total from +$54.8k to +$74.1k.

Hindsight remains: leveraged ETFs were tried after stocks failed, all 29 funds still trade today, and FNGU has cached
data only from 2025.

### Robustness

| Check | Result |
| --- | --- |
| 14 ETFs, same rule | +$54.8k, 6 of 7 years positive |
| Regime MA 3 / 5 / 10 / 13 (29 ETFs) | +$65.8k / +$83.5k / +$65.0k / +$47.5k |
| OR bars 5 or 7 instead of 6 (29 ETFs) | +$2–37k: 6 bars is a narrow peak on this list |
| Random picks, 6 seeds (29 ETFs) | +$7.7k to +$34.1k |
| Without the 10 best trades | +$39.8k |
| Walk-forward (each year uses the best settings of earlier years) | +$45.3k over 2021–2026, about +$7.5k a year |
| Engine replay vs backtest, Mar–May 2025 | +$12,471 vs +$12,538, 63 of 63 days within $25 |
| Worst drawdown | −$11.2k (75% of $15k) |

## Why the edge only works short

Short trades made +$74.2k; long trades made −$0.1k. The regime filter only removes losing longs.

### Alpaca can't short the names that make the money

Alpaca's asset check on 2026-12-12 marks 20 of the 29 ETFs `shortable=False`, including every big earner: FNGD
(+$19.0k), SOXS (+$13.2k), DPST (+$8.6k), LABD (+$8.2k), NUGT (+$7.1k) and YANG (+$5.9k). Only TQQQ, UPRO, FNGU, FAS,
YINN, TMF, CURE, NAIL and UDOW are shortable. With short signals removed on the other 20, the config makes about +$2k;
variants range from −$27k to +$28k, none positive without their 10 best trades.

### The short-sale rule hits the best trades

78 of 1,162 short trades (7%) enter after the ETF already fell 10% from the prior close, when shorts are allowed only at
or above the offer. Those 78 carry $27.2k, 37% of the short profit.

### Substitutes don't hold the edge

| Substitute | Result |
| --- | --- |
| Buy the bull twin instead (e.g. long SOXL for short SOXS), same entry and exit times | Keeps 59–82% of each pair's profit; LABD→LABU turns negative; whole book about +$39k at best, approximate |
| Long-only book on all 29 ETFs | +$1–50k depending on bars and stop; a narrow peak, mostly 2020 |
| ITM puts on the inverse ETFs | Spread costs 3–28% of notional per round trip vs a 0.4% average edge; FNGD has no options |

### Root cause: the long and short entry rules differ

In `op_momentum_backtest.py` (and the live engine), a long needs the 10:00 close above the opening range midpoint and
above the 5-min MA20 and MA200. A short needs a close in the bottom 20% of the range and below the MA20, with no MA200
test. Shorting SQQQ therefore behaves like buying TQQQ on a strong close even below its MA200, which catches V-rebounds
such as March–April 2020. Making the long rule match the short rule added nothing on the ETF lists or the stock lists.

## Caveats and next steps

The ETF result is worth pursuing only if a broker can locate the inverse ETFs intraday; otherwise nothing here is worth running.

Caveats:

- Settings were picked using all seven years; walk-forward choice gives about +$7.5k a year on $15k, not +$10k.
- 2026 to date is flat: +$1.5k (+10%) on 29 ETFs, −$2.2k on 14.
- Shortability was checked once, on Alpaca's paper account; borrow availability changes day to day.
- Inverse ETFs trade at $4–50, so a one-cent spread costs 3–12 bps a side; the half-cent model still gives +$79k.
- Survivorship: only funds that still trade were tested.

Next steps:

- [ ] Ask TradeStation whether FNGD, SOXS, LABD, SQQQ, DPST and NUGT can be borrowed for same-day shorts, and the fee
- [ ] If yes, paper-trade the 29-ETF MA8 config before any live money
- [ ] If no, decide whether the gap-and-go stock filter (+$6–21k, needs an engine change) is worth building
