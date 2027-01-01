# Day-trading leaders without hindsight: the ADR-leader narrow-range ORB (2017 – Dec 11 2026)

Asked 2026-12-19: start from the top performers of QQQ / SPY / Russell 1000, find day-trading rules with a reasonable
2026 gain that also hold in earlier years, about 10 tickers, as little hindsight as possible.

Scripts: `analysis_scripts/adr_leader_orb_dec_2026/` (README there). Data and outputs: `logs/stock_pattern_20261212/leaders_dt/`
(untracked).

## Summary

- **Top performers are the wrong candidate list for day trading.** Each year's own top-20 winners (pure hindsight) make
  ≈ 0 from 09:35 to the close; 20 intraday rules (drive, 10:00 follow, QQQ agreement, gap fade, dip, VWAP) lose on
  point-in-time momentum leaders in almost every year 2017–2026 at 10 bps (section 2). Leaders make their gains overnight.
  The 2026 top-performer list (39 names) loses on the final rule too (−$11 to −$28 a trade almost every year).
- **What matters is the stock's daily range (ADR%), not its return.** The 5-min opening-range breakout earns more gross
  the more volatile the stock: +1.5 bps a trade in the calmest tenth of the universe, +18 bps in the most volatile,
  positive in almost every year and decile (section 3).
- **The rule that survives realistic costs:** a monthly watch list of the 15 highest-ADR liquid names (point-in-time),
  and each day trade only names whose first 5-min bar is narrow (≤ 0.2 × ADR), breaking out in that bar's direction,
  stop at the other side of the bar, out at the close (section 4).
- **Results at $10k a trade, costs from real quoted spreads (≈ 20–29 bps round trip):** 2017–2026 +$79k, Sharpe 1.24,
  9 of 10 years positive (2020 −$0.3k), max drawdown −$8.7k; **2025 +$9.2k, 2026 +$7.2k** (to Dec 11, 158 trades,
  +46 bps net a trade). The 10-name version (the 2017–24 in-sample choice) is positive 8 of 10 years, 2025 +$3.6k, 2026 +$4.7k.
- **Parameter choice holds out of sample:** a yearly walk-forward that picks list size, range cutoff and side filter
  from prior years only is positive in 7 of 8 years 2019–2026 (+$61k); since 2025 it picks the final settings.
- **Costs decide it.** Gross edge is 26–71 bps a trade; real quoted spreads at the entry minute run 15–31 bps (median by
  year). At +5 bps more cost the 15-name book still makes +$66k over 10 years but 2020 turns negative.
- **One working period, the open.** The same narrow-bar breakout anchored at 10:00, 11:45, 13:15 or 15:15 earns
  0–10 bps gross, below cost (section 6). No market regime needs a different rule (section 5).

## 1. Method (no-hindsight protocol)

- **Universe, point-in-time by month:** S&P 500 and Nasdaq-100 members on the prior month-end
  (`research/index_membership.py`) plus that month-end's 500 most liquid non-members (`pool_universe.csv`, delisted
  names included) and 300 liquid mid caps (`midcap_universe.csv`): ~820 names a month, 86–97% with 5-min bars.
  This is a Russell 1000 proxy plus liquid small caps.
- **Data:** SIP 5-min bars (`bars_v2`, split-adjusted via `auto_splits`), Jun 2016 – Dec 11 2026, 1.62M ticker-sessions.
- **Selection** uses only data through the prior month-end; **day filters** use only the 09:30–09:35 bar.
- **Rule choice on 2017–2024, 2025–2026 kept out of sample;** plus a yearly expanding walk-forward (section 4c).
- **Costs:** real Alpaca SIP NBBO quotes on 300 random trades of the system (30 a year): half the quoted spread at the
  entry 5-min + 3 bps slippage; exit at the close via MOC (1 bp) or, when stopped, half the midday spread + 3 bps;
  plus 4 bps because a 1-min re-simulation (17 tickers, 22k sessions) came out 3–4 bps lower than the 5-min one.

| year | entry spread (median bps) | midday | 15:55 |
|---|---|---|---|
| 2017 | 14.9 | 8.6 | 5.3 |
| 2020 | 24.9 | 15.7 | 8.2 |
| 2022 | 31.3 | 14.7 | 6.7 |
| 2026 | 19.5 | 13.6 | 7.1 |

The 5-min Abdi–Ranaldo spread estimate is far too low at the open (median 7 bps vs 17 bps quoted) — don't use it for
opening entries.

## 2. Top performers and momentum leaders: no intraday edge (`study1.py`)

20 pre-specified rules × 6 point-in-time leader sets (top 20 by 63 / 126-day return, ADR, trend quality, ...) plus a
hindsight set (each year's own top 20 by full-year return), stop 0.3 ADR, 10 bps. Nearly every cell loses in most years.
Buy at 09:35, hold to close: mom63 top 20 loses every year (−$20k to −$110k a year at $10k a trade); on the hindsight
winners it is ≈ 0 over 2017–24. The only small repeat: fading gaps > 0.3 ADR on high-ADR names (6 of 8 years), too
thin to trade.

## 3. The opening-range breakout scales with the stock's range (`sim_orb.py`, `sim_orb2.py`)

Stocks-in-play ORB (Zarattini, Barbon & Aziz 2024: top names by opening 5-min relative volume, breakout of the first bar):
+10 bps gross a trade, positive 7 of 8 years at 5 bps but ≈ breakeven at 10 bps (`inplay.py`). Their tight 10%-of-ATR
stop loses here (pessimistic entry-bar handling on 5-min bars). Entering at the 09:35 close instead of on the breakout is
much weaker.

Across the whole universe, breakout of the first 5-min bar (either side, stop at the other side, out at the close),
gross bps by the day's ADR decile, all years:

| ADR decile | 0 | 2 | 4 | 6 | 8 | 9 |
|---|---|---|---|---|---|---|
| median ADR% | 1.4 | 1.9 | 2.3 | 2.9 | 4.1 | 6.1 |
| gross bps | 1.5 | 2.2 | 3.3 | 4.5 | 9.7 | 17.6 |

Positive in almost every year and decile. Quoted spreads plateau (~16–20 bps for anything above 2% ADR) while the
gross edge keeps rising, so only the highest-range names clear the cost.

## 4. The final rule (`final_system.py`)

**Watch list** (each month-end): top 15 names by ADR% (20-day mean of (high − low) / close) in the point-in-time
universe, 20-day dollar volume > $50M, ADR% < 15%.

**Daily rule, per watch-list name:**
1. The 09:30–09:35 bar is the opening range (OR). Skip the day unless OR high − OR low ≤ 0.2 × ADR (in $).
2. Green first bar: buy stop 1 tick above the OR high. Red first bar: sell-short stop below the OR low. Order good until
   15:00. (Doji: no trade.)
3. Stop loss at the other side of the OR.
4. Exit at the close (MOC order).

About 2 trades on a day with a trade (70% of days), 95th percentile 5, max 9 — at $10k a trade at most $90k of intraday
buying power.

### 4a. Year by year, $10k a trade

| year | trades | win % | gross bps | cost bps | net bps | net $k (15 names) | net $k (10 names) |
|---|---|---|---|---|---|---|---|
| 2017 | 463 | 34 | 43.6 | 19.4 | 24.2 | 11.2 | 6.2 |
| 2018 | 492 | 32 | 30.4 | 22.3 | 8.1 | 4.0 | 3.0 |
| 2019 | 485 | 38 | 60.6 | 20.1 | 40.6 | 19.7 | 15.1 |
| 2020 | 428 | 34 | 25.9 | 26.7 | −0.8 | −0.3 | −0.0 |
| 2021 | 432 | 36 | 46.7 | 25.3 | 21.3 | 9.2 | 8.5 |
| 2022 | 269 | 35 | 71.0 | 29.3 | 41.7 | 11.2 | 4.1 |
| 2023 | 351 | 34 | 39.8 | 21.1 | 18.8 | 6.6 | 8.5 |
| 2024 | 348 | 32 | 25.6 | 21.1 | 4.5 | 1.6 | −1.8 |
| 2025 | 310 | 35 | 51.2 | 21.6 | 29.6 | 9.2 | 3.6 |
| 2026* | 158 | 35 | 68.9 | 23.2 | 45.7 | 7.2 | 4.7 |

*to Dec 11. 15 names: total +$79.5k, Sharpe 1.24, max drawdown −$8.7k, 66% of months positive. 20 names: +$90.0k,
Sharpe 1.24, positive all 10 years (2020 +$0.2k). Risk-based sizing ($100 at the stop, notional ≤ $50k) gives a similar
Sharpe (1.26) with a smaller drawdown.

2026 by month ($): Jan +312, Feb −925, Mar +3,078, Apr +705, May −521, Jun −648, Jul +1,065, Aug +1,793, Sep +1,258,
Oct −415, Nov +360, Dec (to 11th) +1,152. 50 tickers traded; biggest APLD +$1.8k, AEHR +$1.4k, SNDK +$1.2k; worst BE −$0.7k.

### 4b. Why these settings (chosen on 2017–24)

- **Opening-range size** is the key filter, and the curve is smooth: net $ a trade (top 10, first-bar side) is +$4 with no
  cap, +$7 at ≤ 0.3 ADR, +$13 at ≤ 0.25, +$16 at ≤ 0.2 in 2017–24; out of sample +$17 / +$32 at ≤ 0.2 in 2025 / 2026.
  Narrow first bar → tight stop and a cleaner trend day.
- **First-bar direction** (take only the break on the bar's colour side): +$8.6 vs +$6.7 median across all settings
  in 2017–24, also better in 2025 / 2026.
- **Opening relative volume ≥ 1.5**: best filter in 2017–24 and 2025 but negative in 2026 — not used.
- **List size:** 5–10 best per trade in 2017–24; 15–20 more trades and a smoother curve.
- **Breadth:** 320 tickers traded over 10 years; without the 10 biggest contributors the book is still positive 9 of 10
  years. Raising the liquidity floor to $200M a day keeps every year positive (+$14.9 a trade).

### 4c. Walk-forward of the parameters (`walk_forward.py`)

Each year, pick (list size 5/10/15/20/30, OR cap 0.15–0.4 or none, side filter) by daily-P&L Sharpe over 2017..Y−1:

| year | pick (N, cap, first-bar side) | out-of-sample $k |
|---|---|---|
| 2019 | 5, none, no | +31.6 |
| 2020 | 20, 0.2, yes | +0.2 |
| 2021 | 5, none, no | +2.6 |
| 2022 | 15, 0.3, yes | +6.7 |
| 2023 | 5, 0.2, yes | +7.0 |
| 2024 | 5, 0.2, yes | −3.1 |
| 2025 | 15, 0.2, yes | +9.2 |
| 2026 | 15, 0.2, yes | +7.2 |

7 of 8 years positive, +$61k.

### 4d. Watch list as of Dec 11 2026 (for the next month)

CIFR 11.6%, AXTI 10.7, NBIS 10.6, IREN 10.5, ASST 10.2, CRWV 10.1, USAR 10.0, APLD 9.9, AEHR 9.9, ASTS 9.9, HUT 9.8,
QBTS 9.8, AAOI 9.7, WULF 9.7, IONQ 9.7 (ADR%). Rebuild it at each month-end; the list turns over most months.

## 5. Regimes and the candidate list (`regime.py`, `candidate_sets.py`)

- By QQQ above / below its MA50, QQQ's 1-month return, QQQ volatility quartile, the list's median ADR and long vs short:
  every bucket is positive overall and flips sign from year to year. No regime gate or regime-specific rule.
- Same rule on other lists (net $ a trade): S&P 500 + Nasdaq-100 members only (median ADR 4.7%) −$1.5; momentum top 20
  −$14 to +$33 by year; hindsight winners mostly negative; the 2026 top-performer list −$11 to −$28 in 9 of 10 years;
  whole universe −$8 to −$18 every year. The ADR list is the edge.

## 6. Tried and rejected

| idea | result |
|---|---|
| 20 drive / 10:00 follow / QQQ-agreement / gap / dip / VWAP rules on leaders | lose most years (section 2) |
| Stocks-in-play ORB with 10%-ATR stop | loses every year |
| Stop-and-reverse after the first break fails | reverse leg net negative 9 of 10 years (`sar.py`) |
| Last-half-hour momentum (15:30 → close) | ≈ 0 bps on single stocks (`lasthalf.py`) |
| Same breakout at 10:00 / 11:45 / 13:15 / 15:15 windows | 0–10 bps gross (`windows.py`) |
| 15-min / 30-min opening range | lower than the 5-min one (`grid.py`) |
| Profit targets 2R / 4R, breakeven stop | ≤ hold to close |
| Opening relative volume filter | fails in 2026 |

## 7. Caveats

- 5-min bars: fills at the breakout level and stops at the OR edge are approximations; the 1-min check costs 3–4 bps and
  is in the cost. Stop-market slippage in fast names may be larger than 3 bps — a paper test should measure it.
- Costs use median quoted spreads by year; wide-spread days cost more. +5 bps on every trade cuts the 15-name total from
  $79k to $66k and makes 2020 negative.
- Universe coverage 86–97% of names by year (missing are mostly renamed symbols); delisted names are in the pool.
- The watch list is dominated by small, volatile names (crypto miners, quantum, small-cap tech). Borrow for shorts is
  not modelled, and **the shorts carry two thirds of the P&L**: 15 names, longs +$26.5k (6 of 10 years positive; 2018
  −$5.4k, 2021 −$3.4k), shorts +$53.0k (9 of 10). 2025: longs +$0.6k, shorts +$8.5k; 2026: +$4.4k / +$2.8k.
  Long-only is a weaker but still positive book; a short that can't be located is a skipped trade.
- 2026 runs to Dec 11 (last bar in `bars_v2`).

## 8. Next step

Paper-trade the 15-name rule on Alpaca: OCO isn't available for entries, so place the one stop order on the first bar's
side at 09:35 with an attached stop-loss, cancel at 15:00 if unfilled, MOC exit. Measure stop-entry slippage and the
real share of shorts that can be borrowed.
