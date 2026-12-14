# Single-stock pattern following, 2020–2026

Asked 2026-12-12: can we study a stock's recent chart patterns and opening-range (OR) momentum, build a strategy that
fits that stock, trade it for the next X days until the edge is gone, and do it intraday on waves that run longer than 15
minutes? Scripts and outputs: `logs/stock_pattern_20261212/` (`build_bars.py`, `sim.py`, `study.py`, `regime.py`,
`study_out.txt`, `regime_out.txt`).

## Summary

**No.** A stock's recent results on an intraday pattern do not predict its next days, so there is no edge to ride and
no X to find.

- **No persistence per stock.** Rank correlation between a stock's trailing result on a pattern (20–250 sessions) and
  its result over the next 1–120 sessions is about 0.00 (−0.006 to +0.023). It is slightly negative in the first 1–10 days, the same
  short-term reversal the follow-through study found.
- **The fitted strategy loses.** Each week, each stock's best pattern (trailing t ≥ 1.5–3) loses −5 to −14 bps per trade
  after 10 bps round-trip cost in every forward window and every year 2020–2026. It beats the same patterns on all
  stocks by only +1 to +3 bps.
- **No decay curve.** The small stock-specific edge does not start high and fade: it grows slightly with horizon, as a slow
  trait would (like the 120-day follow-through rate). The "trade X days until the edge dies" model does not describe these
  stocks.
- **Market-wide pattern regimes don't persist either.** Trading the patterns that worked best across all stocks over the last
  5–120 sessions loses every year (correlation −0.016 to +0.015).
- **One lead, not a strategy.** On the most volatile fifth of stock-days (20-day ADR ≥ 4.5%), trend-continuation longs gross +8 to
  +16 bps and are positive in all 7 years. Most of that is long drift in a list picked today. The patterns' own edge, with drift
  removed, is +2 to +8 bps, under cost.

## Setup

| Item | Setting |
| --- | --- |
| Universe | The 177 tickers with cached SIP 5-min bars (the follow-through study's list; survivorship-biased) |
| Period | Selection from 2020-01; trailing data from 2018-10; to 2026-12-11; full sessions only (284,651 stock-days) |
| Entry | Signal bar close. One trade per pattern per stock per day |
| Stop | Pattern-specific level, checked on 5-min closes and filled at that close (as the live engine does) |
| Exits | `trail`: give back 35% of the best profit once ahead ≥ 0.3 × ADR, else stop, else 16:00. `eod`: stop or 16:00 |
| Cost | 10 bps round trip (5 bps a side, ≈ live fills) |
| ADR | Mean (high − low) / open of the prior 20 sessions |

The menu was fixed before any result was looked at: 12 patterns × long / short × 2 exits = 48 strategies.

| Pattern | Rule (decided at a bar's close) | Median hold |
| --- | --- | --- |
| ORF / ORX | 09:45: with / against the close vs the 09:30–09:45 range midpoint | 105–160 min |
| DRIVE | 09:35: direction of the first bar | 50 min |
| ORB | First close outside the 09:30–10:00 range, by 11:30 | 155–170 min |
| ORBFAIL | That breakout closes back inside by 12:00: trade the other way | 90–100 min |
| VWAPPB | Trend at 10:30 (beyond VWAP and the OR), first pullback to VWAP that holds, 10:35–14:00 | 205–210 min |
| MIDBRK | First close outside the 09:30–12:00 range, 12:05–14:30 | 160–170 min |
| GAPGO / GAPFADE | Gap ≥ 0.5 ADR, 09:45: with / against the gap, by first 15 min direction | 75–90 min |
| PWR | 15:00: with the day's direction when beyond VWAP | 60 min |
| PULLBACK | Impulse ≥ 0.6 ADR from the day's extreme, 38–79% retrace, first bar resuming, 10:15–14:00 | 175–180 min |
| EXHAUST | ≥ 1 ADR from the open, then 0.3 ADR off the extreme, before 13:00: fade | 115–120 min |

Every pattern holds well past 15 minutes. Across all stocks, every pattern grosses −14 to +8 bps per trade (most within
±3 bps); none clears 10 bps of cost on average.

## Test

Every 5 sessions from 2020-01 (349 dates), for every (stock, strategy) pair with enough trades in the trailing window
(6 / 12 / 20 / 35 trades for 20 / 60 / 120 / 250 sessions):

1. **Correlation:** rank correlation between the trailing t-stat and the forward mean net bps, in six forward windows. Shown
   raw, *within strategy* (the stock-specific part: does this stock do better than other stocks at this pattern?) and
   *within stock and direction* (the pattern-specific part: does this stock's favourite pattern keep beating its other ones?).
2. **Selection:** for each stock, keep its best strategy if the trailing t-stat clears a threshold. Forward net bps per trade,
   compared with the same strategies on all stocks over the same days.

## Results

### Trailing record vs forward record

Mean rank correlation, within strategy (stock-specific part):

| Trailing window | Next 1–5 | 6–10 | 11–20 | 21–40 | 41–60 | 61–120 sessions |
| --- | --- | --- | --- | --- | --- | --- |
| 20 sessions | +0.000 | +0.002 | +0.001 | +0.003 | +0.008 | +0.012 |
| 60 | +0.001 | +0.002 | +0.004 | +0.008 | +0.009 | +0.016 |
| 120 | +0.001 | +0.002 | +0.005 | +0.010 | +0.009 | +0.018 |
| 250 | −0.001 | −0.001 | +0.004 | +0.011 | +0.011 | +0.023 |

The raw correlation is −0.006 to −0.001 for the next 1–10 sessions and the within-stock version is +0.000 to +0.010
everywhere (`study_out.txt`). For scale, the 120-day follow-through rate scored +0.02 to +0.04, and that alone was not
enough to clear cost.

### Trading each stock's best pattern

Forward net bps per trade (10 bps cost), selection every 5 sessions:

| Trailing window | Threshold | Next 1–5 | 6–10 | 11–20 | 21–40 | 41–60 | 61–120 | Excess over all stocks, 1–20 | Trades a week |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 20 | t ≥ 2 | −13.0 | −10.8 | −9.0 | −9.9 | −8.6 | −9.0 | −2.5 to +1.9 | 72 |
| 60 | t ≥ 2 | −14.0 | −7.6 | −7.6 | −9.0 | −8.0 | −8.4 | −2.0 to +3.5 | 36 |
| 120 | t ≥ 2 | −7.4 | −5.4 | −8.4 | −10.8 | −11.5 | −8.3 | +2.4 to +5.0 | 24 |
| 250 | t ≥ 2 | −8.6 | −8.2 | −6.6 | −8.8 | −5.6 | −8.1 | +0.7 to +2.3 | 13 |

The selection is negative in every year 2020–2026 for every row above. The only positive cell (250 sessions, t ≥ 3:
+7 to +18 bps) has about 2 trades a week and turns negative at 61–120 sessions. Picking the best of 48 strategies makes a t of 2 to 2.5
the expected maximum by chance, which is why raising the threshold does not help.

### Market-wide pattern regimes

Every 5 sessions, trade the top 1 / 3 / 6 strategies of the last 5 / 20 / 60 / 120 sessions on every stock for the next 5:
−6 to −15 bps per trade net, against −9.7 for trading all 48. Rank correlation −0.016 to +0.015. Every year is negative
for every lookback (`regime_out.txt`).

### Volatility: the one lead

Gross bps per trade, hold-to-close exit, by the stock's 20-day ADR quintile (cutoffs 189 / 241 / 309 / 452 bps), 2020–2026:

| Pattern | Low | 2 | 3 | 4 | High | High-quintile trades |
| --- | --- | --- | --- | --- | --- | --- |
| DRIVE long / short | +0.2 / −0.0 | +0.2 / −0.9 | +1.9 / −1.5 | +5.3 / +0.5 | **+13.2 / +3.0** | 24.6k / 25.8k |
| VWAPPB long / short | +0.9 / −1.6 | −2.0 / −0.7 | +0.1 / −0.3 | +2.5 / −0.2 | **+15.9 / +0.4** | 10.2k / 10.8k |
| PULLBACK long / short | −0.2 / −0.0 | −1.5 / +1.0 | +2.0 / −1.7 | +7.4 / −4.8 | **+12.3 / −2.6** | 14.2k / 15.0k |
| ORB long / short | +0.8 / −0.2 | −1.2 / −0.6 | −0.7 / −1.8 | +1.1 / −0.3 | +10.3 / −4.7 | 18.4k / 18.9k |
| ORF long / short | +0.1 / −0.7 | +0.4 / −1.4 | +1.7 / −2.5 | +6.4 / −1.4 | +8.5 / −5.3 | 24.8k / 25.7k |
| MIDBRK long / short | −0.9 / −0.7 | −1.8 / +0.9 | +1.1 / −0.7 | +3.6 / −0.4 | +10.3 / −6.3 | 12.2k / 11.8k |

In the high quintile, DRIVE, VWAPPB, PULLBACK and ORB longs are positive in all 7 years (+2 to +39 bps). But:

- **It is mostly drift.** Averaging a pattern's long and short versions cancels drift. What remains is the pattern's own
  edge: DRIVE +8.1, VWAPPB +8.2, PULLBACK +4.9, ORB +2.8, MIDBRK +2.0, ORF +1.6 bps, all under the 10 bps cost.
- **The drift is suspect.** The list is the tickers cached today, many added because they rallied. High-volatility longs are
  exactly where that bias concentrates.
- It matches earlier results: the opening drive (wave risk/reward Finding 12) and wave pullback longs (Finding 15) were
  the best rules there too, and both failed in 2025 on single tickers.

## What this means

- Don't build a "refit per stock every few weeks" engine. The pattern a stock showed lately is noise around a market-wide
  coin flip, and choosing among many patterns turns that noise into a convincing-looking but false in-sample t-stat.
- The traits that do persist are slow (120–250 sessions) and small (+1 to +5 bps). They can rank a list, not carry a
  strategy at 5 bps a side.
- The only thing worth testing further is the high-volatility trend-continuation long (DRIVE / VWAPPB / PULLBACK on
  ADR ≥ 4.5% days) on a survivorship-free universe. If the drift goes away there, it's over.

## Next steps

- [ ] Rerun `sim.py` on point-in-time S&P 500 + Nasdaq-100 members (`research/index_membership.py`), top ADR quintile only,
      2020–2026; needs 5-min bars for names not in the cache
- [ ] If it holds: the opening drive (09:35) and VWAP pullback longs, with the QQQ prior-close regime gate, as a
      paper test with a per-day cap on trades
