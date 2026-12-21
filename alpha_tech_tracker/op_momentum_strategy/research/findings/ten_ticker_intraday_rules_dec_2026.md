# Ten fixed tickers: intraday rules per ticker, Dec 2026

Started 2026-12-20. A fixed list of 10 tickers with big intraday moves, studied one at a time: which intraday patterns
work on the ticker in 2026, whether switching between them catches more of its move, and whether the rules hold on the
ticker's own earlier years. Rules are treated as specific to each ticker: they are chosen on that ticker's 2026 sessions
and tested on its own earlier years, not on other tickers.

Scripts: `analysis_scripts/ten_ticker_intraday_dec_2026/` (README there). Outputs: `logs/stock_pattern_20261212/switch10/`.

## Summary

- **No ticker's own 2026 patterns have carried to its earlier years** (QBTS, RGTI, ASTS). The top 3 picked on each
  ticker's 2026 by a procedure fixed in advance lost in most earlier years, and the yearly walk-forward of that procedure
  lost or broke even on every ticker. Switching between patterns did worse still on QBTS.
- **The one lead is the 10:00 gap + trend agree rule** (gap over 0.16 ADR, the 09:30–10:00 move and the prior close vs
  its 20-day average all the same way; 0.3 ADR stop). It was shaped on QBTS; on stocks above $10 it made money on RGTI in
  2025–26 (+$4.7k, +$3.8k) and on ASTS in 2024–26 (+$3.2k, +$1.8k, +$2.0k), but lost on ASTS in 2021–22 (−$1.6k, −$0.5k).
  About +$50–280 a trade, 12–45 trades a ticker a year.
- **Stages and monthly re-finding don't fix it (ASTS, section 5).** Classifying each day as trending up, consolidating or
  trending down (from prior closes) and re-picking patterns monthly per stage, or when the stage changes, made money in only
  one of six versions (+$15.5k, MA stage, monthly per stage), and time-shifted stage labels did as well 10% of the time;
  a pattern's results in a stage did not repeat from the first half of ASTS's history to the second. Plain monthly
  re-picking (last 3 / 6 / 12 months) was about flat. The agree rule made its money on MA-up days (+$184 a trade).
- **The MA-stage scheme failed on QBTS and RGTI (section 6).** Run unchanged, it made +$1.1k on QBTS and −$16.6k on
  RGTI, about $0 across the three tickers; each ticker had a different best scheme. The stage and monthly re-picking
  schemes are dropped. The agree rule was positive on all three (+$4.9k / +$7.7k / +$9.3k) and best per trade on MA-up
  days, but QBTS and RGTI also made money on MA-down days, so it stays on all days.
- **From ASTS on, sessions with a prior close below $10 are skipped** (section 4). QBTS and RGTI traded near $1 in
  2023–24, where a one-cent spread costs about 100 bps; with the filter their test years shrink to 2025 (sections 1–2
  keep the unfiltered runs for the record).
- **Rules picked for a high $ a trade don't keep it (section 7).** Picked at +$100–250 a trade, they made about −$55 to
  +$70 a trade in later years. A watch list (ledger per ticker) follows them; repeats so far: the agree rule on MA-up
  days and the 09:35 gap go on MA-up days (QBTS, RGTI).
- **BE (section 8): the frozen momentum rules all lost** (agree −$1.5k, breakouts −$25k / −$31k). BE's own lead is the
  opposite: fade a gap over 0.5 ADR at 09:35, to the close: +$17.1k, 271 trades, 6 of 7 years positive; the fixed
  walk-forward picked it every year from 2022 (+$16.1k since).
- **BE follow-up (8.4–8.8):** gap fade caught 0.8% of BE's 2026 move; BE's early move doesn't predict its close. The
  steadiest rules beat the year's top ones out of sample (−$2.6k vs −$25.8k) but did not make money. Switching on the
  stock's recent character failed on all four tickers: it doesn't carry month to month, while the long-run character
  (gap fill vs gap run) does. BE rule card: gap fade alone, +$17.2k 2020–26, about +$2–6k a year, worst drawdown −$3.5k.
- **Top-2 ticker book over QBTS, RGTI, ASTS, BE (section 9).** Re-picking each month the 2 tickers with the best
  recent rule lost with every score (−$5.6k / −$18.1k / −$6.2k, 2020–26). Each ticker's own study rule (agree; gap fade on
  BE), top 2 by the last 12 months, made +$23.2k (+116% on $20k, 6 of 7 years, drawdown −$4.4k, about 1 trade a week),
  partly hindsight.
- **ALAB (section 10): the standard run lost** (2026 top 3 −$3.5k / −$2.9k in 2024–25, walk-forward −$18.0k, frozen
  rules lost). Default rule: fade yesterday's big move (> 0.8 ADR) at 09:35 on MA-down days, to the close: +$10.8k,
  46 trades, +$235 a trade, all 3 years positive, drawdown −$1.2k; unchanged it was positive on QBTS, RGTI, BE and ASTS
  too (+$2.0k to +$6.6k), mostly in 2026.
  Long search (10.4–10.5): buying a weak prior close (bottom 20% of its range) was positive on all five tickers. ALAB's
  default is now the prior-big-day fade plus the weak-close buy on MA-down days, each its own $10k trade: +$19.6k,
  103 trades, every year positive, drawdown −$1.7k; one trade a day (+$13.5k) when capital is limited.
- **Next:** SNDK, OKLO or the rest (check $10+ history first; CIFR has only ~76 sessions at $10+ before 2026). Run
  `ticker_wf`, `stage_wf`, `per_trade_watch` and `frozen_rules` for each.

## The ten tickers

Chosen on data known at 2025-12-31, so 2026 results played no part: the largest average |open → close| move over
Oct–Dec 2025 among stocks trading at least $500M a day.

QBTS, RGTI, ASTS, CIFR, SMR, SNDK, APLD, IREN, OKLO, BE.

Several share a theme (quantum, AI power, crypto miners, nuclear), so their days often move together.

## Common settings

- SIP 5-min bars, split-adjusted. Entry at the decision bar's close; exit on a 5-min close past the stop or at the
  15:55 bar's close.
- **Fixed $10k a trade**, P&L in $ (trade % added up × $100), not compounded.
- **Price filter (from section 3 on):** skip a session when the prior close, unadjusted for splits, is below $10.
- **Cost:** a round trip costs the larger of 15 bps and one $0.01 tick + 5 bps (a 1-cent spread on a $1 stock is 100 bps).
  The QBTS tables in 1.1–1.4 used a flat 15 bps, which overstates 2023–24 (QBTS traded near $1.15); section 1.5 re-runs
  QBTS with the tick floor.
- **Fixed selection procedure** (from RGTI on, and QBTS in 1.5), applied mechanically to any fit period: candidates =
  pattern variants with 20+ trades and a positive total in both halves of the fit period; one variant per entry (the better
  exit); trade the top 3 by fit total at $10k each. All candidates are reported out of sample, not only the survivors.
  Walk-forward: the procedure re-run each year on the previous year only, and on all earlier years.
- ADR = 20-day average of the daily high − low, known before the open. Gap = (open − prior close) / ADR.
- "Stop" exits = a 5-min close 0.3 ADR against the entry (the drive and breakouts use their own level); "close" = hold to
  the close.
- Pattern library (80 variants): 09:35 drive and first-bar break, 30-min break, gap go / fade at 09:35, gap follow at
  10:00, follow and fade the move so far at 10:00–15:00, QQQ's direction, VWAP side, position in the day's range,
  10:30 reversal of the opening move, midday momentum, 20-day trend follow, long / short every day.
- Switching tested two ways: a **handover chain** (a later signal takes over the position; picked greedily, each added
  leg must help every third of the fit days) and a **10:00 day state** (gap up / down / flat × 30-min move × opening
  volume; per state the best later pattern on the fit days).

## 1. QBTS

### 1.1 How it moves

| Year | Sessions | ADR | Avg \|open → close\| | Avg day range | Trend days | Sum of \|open → close\| |
| --- | --- | --- | --- | --- | --- | --- |
| 2023 | 161 | 17.7% | 8.1% | 16.8% | 33% | 1,301% |
| 2024 | 240 | 10.3% | 5.8% | 12.8% | 28% | 1,389% |
| 2025 | 247 | 11.4% | 5.4% | 11.3% | 33% | 1,338% |
| 2026 | 242 | 8.0% | 3.9% | 8.0% | 31% | 947% |

Trend day = |open → close| at least 60% of the day's range. QBTS's bars before 2023 are too sparse for full sessions.
Picking the best of the 80 patterns each day with hindsight would catch more than 100% of the open → close move; no
method below gets near that.

### 1.2 Choosing on 2026 only (flat 15 bps)

Everything below was chosen on QBTS's 2026 sessions only, then run unchanged on 2023–2025.

| Chosen on 2026 | 2026 (fit) | 2023 | 2024 | 2025 |
| --- | --- | --- | --- | --- |
| Best pattern: trade the gap's way at 09:35, to the close | +$13.0k | −$23.0k | −$14.7k | −$0.4k |
| Top-5 basket | +$8.2k | −$5.3k | −$4.9k | +$1.8k |
| 10:00 state switch | +$21.7k | −$6.5k | −$5.3k | −$6.5k |
| Handover chain (gap go, then short) | +$15.3k | −$23.3k | −$29.8k | −$6.7k |
| 09:35 drive, then the state switch | +$16.3k | −$1.8k | +$1.2k | −$14.4k |

- The state switch fits 2026 best (+$110 a trade) and loses every earlier year.
- Rank correlation of all 80 pattern totals, 2026 vs each earlier year: −0.10 to +0.08.
- Fitting on 2026 H1 and testing on 2026 H2, or fitting on 2025 and testing on 2026, the switches kept about 0–8% of
  the open → close move. In a half-year walk-forward (fit on all earlier days) the state switch was positive in 3 of
  5 halves and about −$2k in total.

### 1.3 The rules that held (flat 15 bps)

21 of the 80 variants made money in 2026; 17 were positive in both 2026 halves. Three of those were also positive in
2023, 2024 and 2025:

| Rule (one trade a day, entry at 10:00) | 2023 | 2024 | 2025 | 2026 (fit) | 2023–25 | $/trade 2023–25 |
| --- | --- | --- | --- | --- | --- | --- |
| **Gap follow**, 0.3 ADR stop | +$1,020 (25 trades) | +$520 (52) | +$4,430 (62) | +$5,500 (91) | +$5,970 | +$43 |
| **Trend follow**, to the close | +$2,690 (95) | +$9,840 (124) | +$2,740 (112) | +$4,610 (126) | +$15,270 | +$46 |
| Trend follow, 0.3 ADR stop | +$5,700 (95) | +$6,880 (124) | +$420 (112) | +$4,190 (126) | +$13,000 | +$39 |

- **Gap follow:** the gap was over 0.16 ADR and the 09:30–10:00 move went the same way; trade that way at 10:00.
  It came from the earlier SNDK / CRWV work (`intra_day_stock_pattern_discovery_dec_2026.md`, section 13), so QBTS was an
  outside check for it. Win rate 38–52%.
- **Trend follow:** trade the 09:30–10:00 direction when the prior close is on that side of its 20-day average.
  Win rate 42–57%. The two trend-follow rows are one entry with two exits.
- About 2 of 17 would pass all three years by chance, so this is a weak lead.

### 1.4 Combining the two rules (flat 15 bps)

Both rules trade the 09:30–10:00 direction at 10:00; they differ only in the filter. Gap follow fired on 232 days,
trend follow on 459, both on 131.

| QBTS, 10:00 entry | 2023 | 2024 | 2025 | 2026 | 2023–25 | Trades 2023–25 | $/trade |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Both agree**, 0.3 ADR stop | +$1.6k | +$2.3k | +$7.1k | +$4.3k | +$11.0k | 81 | **+$135** |
| Trend follow only (no gap signal), to the close | +$1.9k | +$7.9k | −$4.0k | −$0.3k | +$5.8k | 250 | +$23 |
| **Gap follow only** (gap against the 20-day trend), stop | −$0.6k | −$1.7k | −$2.6k | +$1.2k | −$5.0k | 58 | **−$86** |
| Trend follow alone, to the close | +$2.7k | +$9.8k | +$2.7k | +$4.6k | +$15.3k | 331 | +$46 |
| Either fires, gap days stop, trend-only days close | +$3.0k | +$8.4k | +$0.4k | +$5.2k | +$11.8k | 389 | +$30 |
| Switch to the rule better over its last 40 trades | +$2.7k | +$6.9k | −$0.4k | +$5.7k | +$9.2k | 269 | +$34 |
| Switch to the rule better over its last 20 trades | −$0.5k | +$2.7k | −$0.4k | +$6.9k | +$1.8k | 252 | +$7 |
| Two $10k slots: run both ($20k on agree days) | +$3.7k | +$10.4k | +$7.2k | +$10.1k | +$21.3k | 389 | +$55 |

The 10:00 decision for QBTS:
1. **Gap and 20-day trend agree:** trade with the 0.3 ADR stop (about 27 trades a year).
2. **Trend only, no gap signal:** optional, to the close at $10k; weaker and lost in 2025 and 2026.
3. **Gap against the 20-day trend:** skip.

Switching by recent results did worse than trend follow alone.

### 1.5 Re-run with the tick-floor cost and the fixed procedure

| QBTS | Median price | Round-trip cost | 2026-picked top 3 | Gap + trend agree, stop | Gap follow, stop | Trend follow, close |
| --- | --- | --- | --- | --- | --- | --- |
| 2023 | $1.15 | 0.92% | −$35.6k | +$0.5k (14) | −$0.9k (25) | −$5.4k (95) |
| 2024 | $1.21 | 0.88% | −$26.7k | +$0.0k (32) | −$3.0k (52) | +$1.2k (124) |
| 2025 | $15.95 | 0.15% | +$6.3k | +$7.0k (35) | +$4.3k (62) | +$2.6k (112) |
| 2026 (fit) | $18.32 | 0.15% | +$24.1k | +$4.3k (49) | +$5.5k (91) | +$4.6k (126) |

- The 2026-picked top 3 were gap go at 09:35, gap follow and trend follow at 10:00 (all to the close); across all 16 candidates,
  being one did not make a pattern more likely to make money in 2023 (6% vs 31% of the rest) or 2025 (38% vs 31%).
  Rank correlation of the 80 variant totals, 2026 vs earlier years: +0.02 to +0.23.
- Walk-forward (fit on the previous year → test the next): 2024 −$43.2k, 2025 +$3.7k, 2026 −$11.1k; fit on all
  earlier years: −$43.2k, no picks, −$0.1k.
- With realistic costs on QBTS's $1 years, the agree tier is about break-even in 2023–24; its gains are 2025–26.

### 1.6 Caveats

- These two rules were found partly by looking at 2023–2025, so the combinations above are not out-of-sample. The clean
  test is new data (paper trading from January 2027).
- The agree tier is 81 trades over three years, and most of its money is 2025.
- Cost is a flat 15 bps; QBTS's spread was likely wider in 2023 when it was smaller.
- A cross-ticker run of the same two rules on all ten tickers (`rules_by_year.py`) was positive in 2023–2026 and near
  zero in 2021–2022, but the ten were chosen with hindsight of their 2024–2025 runs; this study tests each ticker's
  rules on its own years instead.

## 2. RGTI

RGTI has traded under its own ticker since 2022-03-10 (it listed through a SPAC), so its test years are 2022–2025.
Run: `ticker_wf.py RGTI` (output `wf_RGTI_out.txt`).

### 2.1 How it moves

| Year | Sessions | Median price | Round-trip cost | Avg \|open → close\| | Avg day range |
| --- | --- | --- | --- | --- | --- |
| 2022 | 131 | $3.82 | 0.31% | 5.9% | 11.5% |
| 2023 | 203 | $1.12 | 0.94% | 6.7% | 14.5% |
| 2024 | 244 | $1.16 | 0.91% | 5.8% | 12.5% |
| 2025 | 248 | $13.99 | 0.15% | 5.6% | 11.1% |
| 2026 | 242 | $16.26 | 0.15% | 4.0% | 8.0% |

### 2.2 Patterns chosen on 2026, run on 2022–2025

16 of the 80 variants had 20+ trades and made money in both halves of 2026. The top 3 (one variant per entry) were gap go
at 09:35 (to the close), gap follow at 10:00 (to the close) and VWAP side at 10:30 (to the close).

| Chosen on 2026 | 2022 | 2023 | 2024 | 2025 | 2026 (fit) |
| --- | --- | --- | --- | --- | --- |
| Top-3 basket, $10k each | −$1.4k | −$21.0k | −$23.0k | +$29.3k | +$21.2k |
| All 16 candidates, $10k each | +$40.8k | −$171.6k | −$186.1k | +$66.8k | +$71.0k |

Only gap follow at 10:00 made money in all four earlier years (to the close: +$3.7k, +$2.5k, +$1.2k, +$13.1k). Unlike
QBTS, RGTI's 2026 candidates did make money in earlier years more often than the other variants (2022: 75% vs 42%,
2025: 81% vs 44%; rank correlation of the 80 totals +0.40 to +0.60), but in 2023–24 almost every variant lost to the
~0.9% cost of trading a $1 stock (12% of candidates positive).

### 2.3 Walk-forward

| Test year | Fit on the previous year: picks | $ (trades) | Fit on all earlier years: picks | $ (trades) |
| --- | --- | --- | --- | --- |
| 2023 | 30-min break, first-bar break, 10:00 follow (stop) | −$62.8k (569) | same | −$62.8k (569) |
| 2024 | none | $0 | heavy volume + gap, gap follow (stop), gap fade | −$7.6k (124) |
| 2025 | gap follow (close) | +$13.1k (58) | heavy volume + gap, gap follow (close) | +$22.5k (71) |
| 2026 | first-bar break, 10:00 follow, gap follow | +$10.4k (567) | gap follow, heavy volume + gap | +$6.0k (109) |

Totals −$39.3k and −$41.9k, 2 of 4 years positive. Once RGTI's price rose (2025–26), the walk-forward kept choosing gap
follow and made money; the 2023 loss is frequent breakout trades on a $1 stock.

### 2.4 The QBTS rule, run unchanged

| RGTI, 10:00 entry | 2022 | 2023 | 2024 | 2025 | 2026 |
| --- | --- | --- | --- | --- | --- |
| **Gap + trend agree**, 0.3 ADR stop | +$4.2k (13) | +$3.2k (18) | +$2.7k (29) | +$7.2k (24) | +$4.0k (42) |
| Gap follow, stop | +$3.0k (25) | +$3.8k (32) | −$0.9k (56) | +$10.5k (58) | +$5.4k (89) |
| Trend follow, close | +$7.0k (81) | −$9.7k (106) | +$0.5k (118) | +$8.8k (114) | +$4.9k (114) |
| Gap against trend (QBTS: skip) | −$1.2k (12) | +$0.6k (14) | −$3.6k (27) | +$3.2k (34) | +$1.4k (47) |

No RGTI data went into this rule, so every RGTI year is out of sample for it. The agree tier made money in all five
years, $93–$323 a trade, even at $1 prices. The skip tier was mixed on RGTI (+$0.4k over five years) rather than a loser.

### 2.5 Caveats

- RGTI and QBTS are both quantum names and often move on the same days, so RGTI is a weak second sample for the QBTS rule.
- The agree tier trades 13–42 times a year; each year's total rests on a few dozen trades.
- The tick-floor cost assumes a one-cent spread; RGTI's real spread near $1 was probably one or two cents, and stop exits
  in fast moves would cost more.

## 3. ASTS

Bars from 2021-01; with the $10 filter the test years are 2021 (158 sessions), 2022 (34), 2024 (134) and 2025 (247);
2023 traded below $10 throughout. Run: `ticker_wf.py ASTS` (output `wf_ASTS_px10_out.txt`).

### 3.1 How it moves

| Year | Sessions ≥ $10 | Median price | Avg \|open → close\| | Avg day range |
| --- | --- | --- | --- | --- |
| 2021 | 158 | $11.90 | 3.7% | 9.0% |
| 2022 | 34 | $11.32 | 4.8% | 9.7% |
| 2024 | 134 | $23.94 | 4.9% | 11.0% |
| 2025 | 247 | $41.93 | 4.4% | 8.8% |
| 2026 | 242 | $72.33 | 4.6% | 9.2% |

Cost is 15 bps a round trip in every year (all sessions above $10).

### 3.2 Patterns chosen on 2026, run on earlier years

20 variants had 20+ trades and made money in both halves of 2026. ASTS's 2026 was an opening-move year: the top 3 were
the 09:35 drive to the close (+$14.2k), the first-bar break with its stop (+$12.6k) and the 30-min break.

| Chosen on 2026 | 2021 | 2022 | 2024 | 2025 | 2026 (fit) |
| --- | --- | --- | --- | --- | --- |
| Top-3 basket, $10k each | −$19.8k | +$0.9k | −$6.5k | −$8.6k | +$41.0k |
| All 20 candidates, $10k each | −$103.4k | −$15.2k | −$0.6k | −$8.7k | +$133.8k |
| 09:35 drive, to the close | −$6.8k | +$1.9k | −$3.9k | −$6.5k | +$14.2k |

No candidate made money in all four earlier years. Rank correlation of the 80 totals, 2026 vs earlier years: −0.23 to +0.29.

### 3.3 Walk-forward

| Test year | Fit on the previous year | Fit on all earlier years |
| --- | --- | --- |
| 2022 | −$3.4k (trend follow, 12:00 fade, 14:00 range fade) | same |
| 2024 | (previous year too short) | −$10.1k (short at 09:35, 12:00 range fade) |
| 2025 | +$3.9k (10:30 VWAP, gap follow, gap go) | −$3.8k (gap fade, 11:00 fade) |
| 2026 | −$0.0k (10:30 VWAP, 10:30 follow, 12:00 VWAP) | −$5.4k (gap fade, 10:30 reversal, 12:00 QQQ) |

Totals +$0.5k (1 of 3 years) and −$22.7k (0 of 4).

### 3.4 The QBTS rule, run unchanged

| ASTS, 10:00 entry | 2021 | 2022 | 2024 | 2025 | 2026 |
| --- | --- | --- | --- | --- | --- |
| **Gap + trend agree**, 0.3 ADR stop | −$1.6k (12) | −$0.5k (6) | +$3.2k (14) | +$1.8k (35) | +$2.0k (30) |
| Gap follow, stop | −$0.6k (30) | −$0.7k (9) | +$5.0k (29) | +$0.3k (69) | +$0.8k (76) |
| Trend follow, close | +$2.5k (75) | −$1.1k (20) | −$3.1k (75) | +$0.2k (128) | −$0.3k (111) |
| Gap against trend (QBTS: skip) | +$1.0k (18) | −$0.2k (3) | +$1.8k (15) | −$1.5k (34) | −$1.2k (46) |

The agree tier made +$4.9k over 97 trades (+$50 a trade): positive 2024–26, negative in 2021–22, when ASTS was a quieter
$11 stock. Trend follow alone, the QBTS winner, is about flat on ASTS.

## 4. QBTS and RGTI with the $10 filter

With sessions below $10 skipped, QBTS keeps 2025 (166 sessions) and 2026; RGTI keeps 2025 (196) and 2026 (and 6 sessions
of late 2024). Output: `wf_QBTS_px10_out.txt`, `wf_RGTI_px10_out.txt`.

| ≥ $10 only | QBTS 2025 | QBTS 2026 (fit) | RGTI 2025 | RGTI 2026 (fit) |
| --- | --- | --- | --- | --- |
| Top 3 chosen on 2026 | −$4.0k | +$25.0k | +$10.1k | +$19.5k |
| Walk-forward (fit 2025 → 2026) | — | −$11.9k | — | +$3.6k |
| **Gap + trend agree**, stop | +$4.0k (24) | +$3.7k (44) | +$4.7k (17) | +$3.8k (41) |
| Gap follow, stop | +$1.1k (43) | +$3.9k (81) | +$5.2k (40) | +$4.6k (83) |
| Trend follow, close | +$2.7k (80) | +$3.7k (111) | +$5.1k (94) | +$3.6k (109) |

QBTS's 2026 top 3 (gap go, gap follow, 12:00 range fade) lost in 2025; RGTI's (gap go, gap follow, 10:30 VWAP) made money.

## 5. ASTS: stages and monthly walk-forward

Question: a stock moves through stages (trending down, consolidating, trending up), and different rules may suit each.
Can we tell the stage before the open, re-find the rules each month or when the stage changes, and do better than one
fixed rule? Run: `stage_wf.py ASTS`, `stage_placebo.py ASTS` (outputs `stage_wf_ASTS_out.txt`,
`stage_placebo_ASTS_out.txt`). Same sessions as section 3 (prior close ≥ $10), $10k a trade.

### 5.1 Stage definitions (fixed before the run, prior daily closes only)

- **MA stage:** up = prior close above the 50-day average, 20-day above 50-day, 50-day higher than 10 sessions ago;
  down = the mirror; anything else = consolidation.
- **Efficiency stage:** 20-session net move / sum of daily moves ≥ +0.35 = up, ≤ −0.35 = down, else consolidation.

| ASTS sessions | MA up | MA consolidation | MA down | Efficiency up | Efficiency consolidation | Efficiency down |
| --- | --- | --- | --- | --- | --- | --- |
| 2021 | 34 | 107 | 17 | 18 | 131 | 9 |
| 2022 | 33 | 1 | 0 | 19 | 14 | 1 |
| 2024 | 71 | 32 | 31 | 29 | 104 | 1 |
| 2025 | 105 | 103 | 39 | 36 | 189 | 22 |
| 2026 | 33 | 67 | 142 | 7 | 205 | 30 |

A stage lasts about 13 sessions (MA) or 9 (efficiency) on average; 63 and 87 changes over 815 sessions. The stage says
little about the day's direction: average open → close was −0.28% on MA-up days and +0.10% on MA-down days.

### 5.2 Does a pattern's result in a stage repeat?

Split ASTS's sessions into a first and second half (by date); within each stage, compare every pattern's $ a trade.

| Stage | Sessions (1st / 2nd half) | Rank correlation of pattern $/trade | Top 3 of the 1st half, in the 2nd half |
| --- | --- | --- | --- |
| MA up | 166 / 110 | +0.03 | +$0.3k |
| MA consolidation | 166 / 144 | −0.61 | −$13.4k |
| MA down | 75 / 154 | −0.03 | −$6.7k |
| Efficiency up | 66 / 43 | −0.01 | −$2.2k |
| Efficiency consolidation | 326 / 317 | −0.24 | −$21.5k |

No stage keeps its best patterns; in MA consolidation the ranking reversed.

### 5.3 Monthly walk-forward

Every scheme uses only data before the day it trades. Patterns are picked by the section 2 procedure (positive in both
halves of the fit window, one exit per entry).

| Scheme | 2021 | 2022 | 2024 | 2025 | 2026 | Total | Trades | $/trade | Months + |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Monthly top 3 from the last 3 months | −$7.7k | $0 | +$4.5k | −$14.3k | +$14.4k | −$3.1k | 1,915 | −$2 | 17/36 |
| Monthly top 3 from the last 6 months | +$0.7k | +$2.9k | −$2.5k | −$17.2k | +$22.0k | +$6.0k | 1,907 | +$3 | 20/40 |
| Monthly top 3 from the last 12 months | −$5.5k | −$2.4k | −$2.5k | −$5.0k | +$14.7k | −$0.6k | 1,840 | $0 | 18/41 |
| **MA stage: monthly top 2 per stage (12 months)** | −$4.7k | +$6.6k | +$5.2k | −$3.5k | +$11.9k | **+$15.5k** | 1,140 | +$14 | 22/39 |
| MA stage: re-find on each stage change | −$2.1k | −$5.6k | −$11.3k | −$11.3k | +$16.1k | −$14.1k | 1,145 | −$12 | 15/38 |
| Efficiency stage: monthly top 2 per stage | −$6.7k | −$1.7k | −$9.9k | −$2.1k | −$4.4k | −$24.8k | 1,178 | −$21 | 13/40 |
| Efficiency stage: re-find on each stage change | −$5.4k | −$0.9k | −$6.9k | −$5.3k | +$8.4k | −$10.1k | 1,151 | −$9 | 19/40 |
| Textbook map, MA stage (no fitting) | +$3.2k | −$3.3k | −$0.9k | −$5.3k | −$0.1k | −$6.4k | 369 | −$17 | 16/45 |
| Textbook map, efficiency stage | +$2.0k | −$2.5k | +$1.6k | −$3.3k | −$1.7k | −$3.9k | 350 | −$11 | 19/45 |
| Agree rule (fixed) | −$1.6k | −$0.5k | +$3.2k | +$1.8k | +$2.0k | +$4.9k | 97 | +$50 | 16/37 |

- Re-find on stage change uses the latest 120 sessions of the new stage and keeps the picks until the next change.
- Textbook map: up = follow the 09:30–10:00 move at 10:00, longs only; down = the same, shorts only; consolidation = fade
  a close in the top / bottom 20% of the day's range at 12:00 (0.3 ADR stops).
- **Is the MA-stage +$15.5k real?** Against random picks (2 random patterns per stage per month) it beats 99% of runs,
  but random patterns include many that lose on costs. With the same procedure and the stage labels shifted in time
  (same run lengths, no link to the price), 10% of 200 runs did at least as well: not significant. The efficiency
  stage did worse than all 200 shifted runs. One of six adaptive versions working is about what chance gives.
- Hindsight yardstick: the best pattern per stage, picked on the same year, would have made +$6.5k to +$21.1k a year.

### 5.4 The agree rule by stage

| ASTS agree rule | 2021 | 2022 | 2024 | 2025 | 2026 | Total | Trades | $/trade |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MA-up days | +$0.3k | −$0.5k | +$5.0k | +$0.2k | +$1.0k | +$6.1k | 33 | +$184 |
| MA-consolidation days | −$1.5k | $0 | −$1.2k | +$2.3k | +$0.5k | −$0.0k | 39 | $0 |
| MA-down days | −$0.4k | $0 | −$0.6k | −$0.7k | +$0.5k | −$1.2k | 25 | −$48 |
| Efficiency-consolidation days | −$1.0k | +$0.0k | +$2.3k | +$1.9k | +$1.9k | +$5.2k | 74 | +$70 |

The agree rule earned its money in MA uptrends and lost in MA downtrends. That fits a trend-following entry, but it is
33 trades and was found after looking; it is a question to check on the next tickers (keep the agree rule only on
MA-up days), not a rule yet.

## 6. The MA-stage scheme and the agree rule on QBTS and RGTI

The ASTS stage run (section 5) was repeated unchanged on QBTS and RGTI (`stage_wf.py QBTS` / `RGTI`, $10 filter,
tick-floor cost). Above $10, QBTS and RGTI have about two years each (2025–26), and the 12-month look-back uses part of
that, so these are short tests.

### 6.1 MA stage, monthly top 2 per stage

| MA stage, monthly top 2 per stage | 2025 | 2026 | Total | Trades | $/trade | Months up |
| --- | --- | --- | --- | --- | --- | --- |
| ASTS (2021–26, section 5.3) | −$3.5k | +$11.9k | +$15.5k | 1,140 | +$14 | 22/39 |
| QBTS | +$4.4k | −$3.3k | +$1.1k | 527 | +$2 | 10/18 |
| RGTI | −$10.9k | −$5.7k | −$16.6k | 635 | −$26 | 6/20 |
| **All three** | | | **≈ $0** | 2,302 | **≈ $0** | |

- Its ASTS result did not carry: about flat on QBTS, −$16.6k on RGTI.
- The best scheme differs by ticker: ASTS the MA stage (+$15.5k), QBTS the efficiency stage monthly (+$10.1k; on ASTS
  the worst, −$24.8k), RGTI monthly top 3 from the last 6 months (+$12.6k). A different winner on each ticker is what
  noise looks like.
- A stage's top 3 from the first half of the sessions again did not repeat in the second half: rank correlation −0.08
  to +0.31 on QBTS, −0.11 to +0.11 on RGTI.

Conclusion: drop the stage and monthly re-picking schemes.

### 6.2 The agree rule by MA stage

| Agree rule | Total | Trades | $/trade | MA-up days | MA-consolidation days | MA-down days |
| --- | --- | --- | --- | --- | --- | --- |
| ASTS | +$4.9k | 97 | +$50 | +$6.1k (33, +$184) | −$0.0k (39, $0) | −$1.2k (25, −$48) |
| QBTS | +$7.7k | 68 | +$113 | +$3.9k (19, +$208) | +$1.6k (15, +$108) | +$2.1k (34, +$63) |
| RGTI | +$9.3k | 61 | +$152 | +$5.1k (19, +$268) | +$0.9k (13, +$68) | +$3.3k (29, +$114) |

- The agree rule is the one thing positive on all three tickers.
- MA-up days are the best per trade on all three, but QBTS and RGTI also made money on MA-down days. So the rule stays
  on all days; an MA-up-only filter is not adopted.
- The rule was found on QBTS 2026, so QBTS is not out of sample, and RGTI 2026 overlaps the year it was found in.

Plan for the remaining tickers: carry only the agree rule, unchanged, on all days.

## 7. Per-trade watch list: rules that make a lot per trade but fire rarely

`per_trade_watch.py TICKER` keeps track of rules with a high $ a trade even when they trade only a few times. Rule pool,
fixed in advance: the 80 variants, each also on MA-up, MA-consolidation and MA-down days only, plus the agree rule and its
three MA subsets (324 rules). A rule qualifies on a fit period with 6+ trades, +$100 a trade or more, and a positive total
in both halves; one per entry + stage, the top 8 by $ a trade. Each ticker's picks go to `per_trade_watch_{T}.csv` (the
ledger), and later runs follow them on new data.

### 7.1 Results (cells: $ total / trades, $ a trade)

| Chosen on → tested on | ASTS | QBTS | RGTI |
| --- | --- | --- | --- |
| 2026 → earlier years, top 8 | −$0.1k / 849 ($0) | −$0.4k / 65 (−$5) | +$6.5k / 93 (+$70) |
| All earlier years → next year (walk-forward), top 8 | −$13.5k / 244 (−$55), 1 of 4 years + | −$8.3k / 221 (−$37) in 2026 | +$5.9k / 301 (+$20) in 2026 |
| Whole pool, same years (yardstick) | about −$5 to −$30 a trade | −$8 to −$13 | −$6 to −$10 |

- Picks made +$100–250 a trade on the fit years and about −$55 to +$70 a trade afterwards. A high $ a trade on a few
  dozen trades is mostly noise; the RGTI earlier-years gain is +$4.3k on 5 trades in 2024.
- Names that came up more than once and stay on the watch list:
  - **Agree rule on MA-up days:** a walk-forward pick for 2026 on all three tickers (see 6.2).
  - **Gap go at 09:35 to the close on MA-up days:** top of 2026 on QBTS (+$172 a trade) and RGTI (+$166); earlier
    years −$8 a trade on QBTS (60 trades) and +$66 on RGTI (87 trades).
  - **ASTS 09:35 drive / first-bar break on MA-consolidation days:** +$141–154 a trade in 2026, +$72–87 in 2025, lost
    in 2021.

## 8. BE

Picked ahead of CIFR, which traded below $10 until late 2025 (76 sessions at $10+ in 2025). BE was at $10+ on 1,585
sessions from 2020 (median price $12–25 in 2020–25, $214 in 2026). Runs: `ticker_wf.py`, `stage_wf.py`,
`per_trade_watch.py` and `frozen_rules.py BE` ($10 filter, tick-floor cost).

### 8.1 BE's own picks and walk-forward

| BE | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Top 3 picked on 2026 (fade at 10:30 / 13:00, late fade) | −$9.9k | −$13.4k | −$6.9k | −$5.6k | +$1.1k | +$2.0k | +$13.8k |
| Walk-forward, all earlier years | | −$8.4k | −$30.6k | +$1.5k | +$4.0k | +$3.2k | −$4.8k |
| Walk-forward, previous year | | −$8.4k | −$0.5k | −$1.4k | +$5.5k | −$8.9k | −$7.7k |

- The walk-forward lost $35.1k (all earlier years, 3 of 6 years positive) and $21.4k (previous year, 1 of 6).
- Stage and monthly re-picking all lost too: −$4.6k to −$53.9k (the MA-stage scheme −$28.8k).
- Per-trade watch walk-forward: +$3.6k over 2021–26 (most of it 1 rule, below).

### 8.2 The frozen rules from QBTS / RGTI / ASTS all lost on BE

| BE, rule run unchanged | Total | Trades | $/trade | Years + |
| --- | --- | --- | --- | --- |
| Agree rule | −$1.5k | 251 | −$6 | 3/7 |
| Agree rule, MA-up days | −$2.1k | 92 | −$23 | 3/7 |
| 30-min range break, stop | −$25.1k | 1,384 | −$18 | 1/7 |
| First-bar break, stop | −$31.2k | 1,563 | −$20 | 1/7 |
| Gap go 09:35, MA-up days | −$15.3k | 366 | −$42 | 1/7 |

The momentum rules that worked on the quantum names and ASTS don't work on BE. That fits the study's starting point:
patterns are ticker-specific.

### 8.3 BE's own lead: fade a big gap at 09:35

**Gap fade:** the gap is over 0.5 ADR; at 09:35 trade against it, held to the close.

| Gap fade, close | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BE | −$2.0k / 21 | +$3.0k / 35 | +$2.3k / 30 | +$2.2k / 35 | +$4.0k / 37 | +$5.9k / 45 | +$1.7k / 68 | +$17.1k / 271 (+$63) |

- Positive 6 of 7 years. The fixed walk-forward procedure (all earlier years) picked it every year from 2022, before
  each test year, so 2022–26 (+$16.1k, 215 trades) is not hindsight; the walk-forward baskets lost because the other
  picks lost.
- The stop version is weaker (+$19 a trade).
- 2026 is the weakest year per trade (+$25, 68 trades), after BE went from about $25 to $214.
- On the other tickers it is mixed (information only): ASTS +$73 a trade but −$1.5k in 2026; QBTS −$71; RGTI −$130.

### 8.4 How much of BE's 2026 move the rules catch

`move_capture.py BE 2026`. BE's average 2026 day: range 9.1%, |open → close| 4.2%, best single trade with perfect
timing 8.6%. Added up over the year at $10k a trade, the best single trades come to about $209k.

| BE 2026 | P&L | Share of the best single trades |
| --- | --- | --- |
| Hindsight: best of the 80 patterns each day | +$112k | 54% |
| Hindsight: right direction at 09:35, held to the close | +$84k | 40% |
| Top 3 picked on 2026 (in-sample) | +$13.8k | 6.6% |
| Gap fade at 09:35 | +$1.7k | 0.8% |

- Gap fade only trades on big-gap days: 68 of 243, holding 28% of the year's move. Most of the biggest days had no big gap.
- In 2026 the move went against a big gap 46% of the time; gap fade won 49%.
- Nothing early in BE's day predicts the rest of it: the direction up to 09:35, 10:00, 10:30 or 12:00 continued to the
  close 43–53% of the time in 2024–26.

### 8.5 Rules that keep working, not the year's top ones

`pattern_persistence.py BE`. Pool: 520 rules (the 80 variants plus 50 mean-reversion, calendar and prior-day variants,
each also on MA-up / consolidation / down days only). Added patterns: fade a move stretched 0.6 ADR from the open, fade
0.4 ADR from VWAP, failed 30-min breakout, gap fade after the first 30 minutes confirm, mid-size gap fade, fade a big
first bar, fade or follow a big prior day, first-bar break after a narrow prior day, QQQ catch-up, weekday long/short,
last-hour fade.

Positive in 6 of 7 years (hindsight; # = rank among the 520 rules that year):

| Rule | Total | Trades | $/trade | t | Rank 2020 → 2026 |
| --- | --- | --- | --- | --- | --- |
| Gap fade 09:35, to close | +$17.2k | 271 | +$63 | 2.1 | #416 #16 #27 #27 #5 #7 #53 |
| Fade a big prior day, MA-up days | +$8.3k | 139 | +$59 | 1.4 | #132 #150 #92 #43 #196 #32 #25 |
| Short Thursday open, MA-up days | +$6.4k | 122 | +$52 | 1.2 | #72 #92 #59 #39 #55 #268 #172 |
| Fade at 12:00 near the day's extreme, MA-up days | +$4.8k | 263 | +$18 | 1.1 | #120 #28 #140 #58 #47 #83 #351 |
| Fade a stretched move at 12:00, MA-up days | +$4.1k | 189 | +$22 | 1.0 | #417 #135 #134 #138 #64 #35 #43 |

- These rarely top a year but keep making money, and almost all are fades.
- Luck produces about 32 such rules from 520 coin flips; only 10 were found, and only gap fade is clearly above chance.
- Chosen on 2020–23 and tested on 2024–26: the 5 steadiest rules (positive 3 of 4 years, ranked by t-stat) made −$2.6k;
  the top 5 by 2020–23 total made −$25.8k. Picking for steadiness lost far less, but did not make money.
- Expanding walk-forward on steadiness (positive in 75% of earlier years, t ≥ 1.5): −$7.5k over 2023–26.

### 8.6 Switching on the stock's recent character (BE, ASTS, QBTS, RGTI)

`character_switch.py TICKER`. Instead of switching on rules' recent P&L, switch on the last 60 sessions' behaviour:
follow the 30-min move at 10:00 if it recently continued more than 52% of the time, fade it below 48%; fade big gaps
if they recently filled more than half the time, else go with them.

| | BE | ASTS | QBTS | RGTI |
| --- | --- | --- | --- | --- |
| Month-to-month correlation, early move continues | −0.03 | +0.13 | −0.46 | −0.24 |
| Month-to-month correlation, gap fills | −0.04 | +0.05 | +0.01 | −0.19 |
| 10:00 switch on recent continuation | −$22.1k | −$8.7k | −$10.4k | −$7.7k |
| Gap switch on recent fill rate | +$1.9k | −$0.1k | −$2.1k | −$0.1k |
| Fixed gap rule, never switched | fade +$17.2k | fade +$7.4k | go +$2.2k | go +$5.8k |

The stock's character does not carry from one month to the next, so no switch on it works. Each ticker's long-run
character does carry: gaps fill on BE and ASTS and run on QBTS and RGTI, and a fixed rule beat every switch. This, with
sections 5–7, covers every switching method tried: recent P&L, yearly re-picks, stages, the 10:00 day state, the
handover chain, steadiness and recent character. None worked.

### 8.7 BE's best rules in 2026, and the last 3 months

| Rule | 2026 | 2020–25 | Years + 2020–25 | Last 3 months (09-19 → 12-18) |
| --- | --- | --- | --- | --- |
| Fade at 10:30 near the day's extreme (top / bottom 20% of the range so far) | +$7.6k (110, +$69) | −$16.4k | 1/6 | +$1.6k / 30 (+$52) |
| Failed 30-min breakout, trade the other way | +$4.9k (154, +$32) | −$17.1k | 0/6 | +$2.6k / 37 (+$69) |
| Fade a big prior day | +$4.0k (47, +$84) | +$5.5k | 2/6 | +$0.0k / 10 |
| Fade at 13:00, MA-up days | +$3.2k (108, +$30) | +$5.1k | 4/6 | +$0.2k / 15 |
| Gap fade | +$1.7k (68, +$25) | +$15.5k | 5/6 | −$0.1k / 29 (38% wins) |

- 2026's best rules are mostly earlier years' losers; 160 of 488 rules with 10+ trades made money in 2026.
- All of them are fades: BE's reversal habit holds, but the time and trigger that pay change.
- The last 3 months were mostly MA-down days (31 of 64; 15 MA-up), so the MA-up rules barely traded. Gap fade has been
  flat for 3 months, as in Aug–Oct before; 4–37 trades a rule can't tell a break from a flat spell.

### 8.8 BE rule card and P&L by year

**Gap fade:** if the open is more than 0.5 ADR (20-day average high − low) from the prior close, enter at the 09:35
bar's close against the gap (gap up → short, gap down → buy) and hold to the close, no stop. $10k a trade.

| Year | Gap fade: trades | Win % | P&L | $/trade | Max drawdown | + prior-day fade + 13:00 fade (MA-up) | + 10:30 fade |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2020 | 21 | 52% | −$2.0k | −$95 | −$3.4k | −$3.7k | −$9.7k |
| 2021 | 35 | 57% | +$3.0k | +$86 | −$1.0k | +$9.8k | −$2.4k |
| 2022 | 30 | 60% | +$2.3k | +$77 | −$2.7k | +$0.2k | +$1.3k |
| 2023 | 35 | 57% | +$2.2k | +$62 | −$1.1k | +$1.1k | −$2.0k |
| 2024 | 37 | 68% | +$4.0k | +$108 | −$2.4k | +$6.0k | +$3.7k |
| 2025 | 45 | 58% | +$5.9k | +$132 | −$2.7k | +$12.8k | +$8.1k |
| 2026 | 68 | 49% | +$1.7k | +$25 | −$2.3k | +$8.9k | +$9.3k |
| **Total** | **271** | **56%** | **+$17.2k** | **+$63** | **−$3.5k** | **+$35.0k (1,187 trades, +$29; drawdown −$6.4k)** | **+$8.4k (1,023, +$8; drawdown −$14.5k)** |

- Max drawdown is the worst drop from a running peak within the year (the whole period for the total).
- Trade gap fade alone. The two extra fades in the middle column were chosen after seeing 2020–26, so its gain over
  gap fade alone is likely overstated. Adding 2026's best rule (the 10:30 fade) lost in 2020, 2021 and 2023 and cut
  the 7-year total in half.
- Gap fade's 2026 edge (+$25 a trade, 49% wins) is the smallest of its six positive years; it is one rule of 520 at
  t = 2.1, a small edge.

## 9. A top-2 ticker book over the four tested tickers

Can a monthly pick of "the 2 tickers whose rule is working best" trade the tested set (QBTS, RGTI, ASTS, BE) from 2020?
Script `top2_book.py` (reads each ticker's `persistence_{T}.pkl`, the 520-rule pool plus the agree rule).

**Method.** At each month start, using only earlier sessions: score every rule of every ticker, keep each ticker's best
rule, and trade the 2 tickers with the best positive scores, each with its own rule, for the whole month. $10k a trade,
after costs, $10 filter, so at most $20k is in use at once. Scores:

- **R12:** total $ over the last 12 months (10+ trades).
- **R3:** total $ over the last 3 months (5+ trades).
- **ST:** t-stat of all earlier trades (30+ trades, t ≥ 1.5).
- **FIX (benchmark, uses hindsight):** each ticker's rule from this study (agree on QBTS / RGTI / ASTS, gap fade on BE);
  top 2 tickers by that rule's last 12 months. The rules were found on these tickers' data, so this is an upper bound;
  parts are out of sample (agree was frozen before it ran on RGTI and ASTS; BE's walk-forward picked gap fade from 2022).

Ticker availability with the $10 filter: BE from 2020, ASTS from 2021, RGTI from Dec 2024, QBTS mostly from 2025. In
2020 only BE trades (one $10k slot); until 2024 the choice is between BE and ASTS.

### 9.1 P&L by year ($, and % of $20k capital, simple, not compounded)

| Year | R12 | R3 | ST | **FIX (benchmark)** |
| --- | --- | --- | --- | --- |
| 2020 | +$5.6k (+28%) | +$2.2k (+11%) | −$0.6k (−3%) | −$2.5k (−13%) |
| 2021 | −$7.3k (−37%) | +$3.1k (+16%) | −$3.5k (−17%) | +$1.4k (+7%) |
| 2022 | −$3.9k (−20%) | −$0.4k (−2%) | +$4.9k (+24%) | +$1.8k (+9%) |
| 2023 | +$3.4k (+17%) | +$2.6k (+13%) | −$0.4k (−2%) | +$2.2k (+11%) |
| 2024 | −$1.5k (−7%) | −$1.7k (−9%) | −$4.9k (−25%) | +$7.2k (+36%) |
| 2025 | −$7.9k (−39%) | −$16.2k (−81%) | −$1.8k (−9%) | +$7.8k (+39%) |
| 2026 | +$6.0k (+30%) | −$7.8k (−39%) | +$0.1k (+1%) | +$5.4k (+27%) |
| **Total** | **−$5.6k (−28%)** | **−$18.1k (−90%)** | **−$6.2k (−31%)** | **+$23.2k (+116%)** |
| Trades | 1,380 | 1,706 | 593 | 361 |
| Avg a trade | −$4 (−0.04%) | −$11 (−0.11%) | −$10 (−0.10%) | +$64 (+0.64%) |
| Trades a week | 4.0 | 5.0 | 1.7 | 1.1 |
| Months positive | 37/75 | 35/73 | 31/59 | 49/76 |
| Max drawdown | −$17.8k | −$28.8k | −$9.2k | −$4.4k |

In 2020 only one $10k slot was used: against $10k, FIX's 2020 is −25% and R12's +56%.

FIX trades per week by year: 0.3, 0.9, 0.7, 0.7, 1.0, 1.5, 1.9 (2020 → 2026); it rises as RGTI and QBTS become eligible.

### 9.2 FIX by month ($k)

| Year | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec | Year |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2020 | | | 0.0 | | | −0.8 | −1.4 | −0.5 | +0.7 | −0.6 | −0.2 | +0.2 | −2.5 |
| 2021 | −0.9 | +1.0 | −0.0 | +0.3 | +0.2 | −0.5 | +0.1 | +0.8 | −0.1 | −0.9 | +0.7 | +0.6 | +1.4 |
| 2022 | +0.7 | +2.1 | −0.2 | 0.0 | −0.6 | −0.4 | −0.1 | −1.5 | +0.5 | +0.3 | +0.7 | +0.4 | +1.8 |
| 2023 | +0.2 | +0.1 | +0.5 | +0.5 | +0.3 | 0.0 | −0.3 | −0.2 | +0.2 | −0.0 | +0.6 | +0.4 | +2.2 |
| 2024 | +1.0 | +0.3 | 0.0 | +0.2 | +1.4 | +0.3 | +4.3 | +4.0 | −2.1 | −0.4 | −1.2 | −0.6 | +7.2 |
| 2025 | +0.3 | −0.5 | +1.3 | +3.3 | +0.3 | −1.2 | −2.0 | +0.3 | +0.9 | +3.2 | +0.7 | +1.0 | +7.8 |
| 2026 | +0.1 | +1.0 | −0.5 | +0.1 | +0.1 | +0.6 | +0.6 | +1.5 | −0.5 | +0.9 | +1.1 | +0.4 | +5.4 |

### 9.3 R12 by month ($k; the best of the pickers without hindsight)

| Year | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec | Year |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2020 | | | −1.3 | | | +0.6 | +1.5 | −0.7 | +2.0 | −1.3 | +3.0 | +1.8 | +5.6 |
| 2021 | −2.6 | −3.8 | −0.5 | +0.3 | −1.0 | +0.3 | −0.9 | +0.2 | +0.4 | −0.2 | +0.2 | +0.3 | −7.3 |
| 2022 | −1.0 | −1.3 | +0.8 | +3.1 | −1.2 | −0.5 | −2.7 | −1.9 | +0.9 | 0.0 | +0.5 | −0.6 | −3.9 |
| 2023 | +0.5 | +0.3 | 0.0 | −1.1 | −1.2 | +2.3 | +0.3 | +1.1 | +0.8 | 0.0 | +0.1 | +0.2 | +3.4 |
| 2024 | −0.1 | −0.1 | −0.3 | 0.0 | −0.0 | +0.1 | −1.0 | +2.6 | −1.4 | +0.2 | −1.2 | −0.1 | −1.5 |
| 2025 | +1.1 | −1.2 | −0.9 | 0.0 | 0.0 | +1.3 | −5.1 | −1.1 | +5.8 | −0.1 | −2.4 | −5.2 | −7.9 |
| 2026 | −0.7 | +2.6 | −0.2 | +2.2 | −0.7 | +2.8 | 0.0 | +1.2 | −0.9 | −1.3 | +0.7 | +0.4 | +6.0 |

Every month's picks for all four schemes are in `top2_book_months.csv`.

### 9.4 What it shows

- **Picking each month's best rules from the full pool loses with every score** (R12, R3, ST: −$5.6k to −$18.1k). It
  matches sections 5–8: a rule's recent P&L does not predict its next month.
- **Only FIX made money:** +$23.2k, 6 of 7 years positive, worst drawdown −$4.4k, about 1 trade a week. The profit
  comes from each ticker's own long-standing rule, not from the ranking; it is partly hindsight.
- In 2026 FIX traded mostly RGTI and QBTS with the agree rule, and BE gap fade in four months: +$5.4k on 98 trades,
  10 of 12 months positive.
- **Next test:** freeze FIX as it is (each ticker's rule found by the fixed procedure, top 2 by the last 12 months) and
  run it on the next tickers before they are studied.

## 10. ALAB

### 10.1 How ALAB was picked

Candidates came from the current Nasdaq-100 (101 members), ranked by 2026 average daily range (high − low over the prior
close) with sessions at or above $10 since 2020 counted (`qqq_candidates.py`, `qqq_candidates.csv`). Top of the list,
excluding the tested four: NBIS 8.5% (real history only from Oct 2024; Yandex before, flat bars Mar 2022–Oct 2024),
LITE 8.2% (7 years), SNDK 8.0%, ALAB 7.9%, CRWV 7.6%, MRNA 7.6%, RKLB 7.4%, then WDC, STX, ARM, MSTR, MRVL (6–6.6%,
most with 7 years). LITE was the suggestion (longest history); ALAB was picked. ALAB has 663 sessions, Apr 2024 – Dec
2026, all above $10; its range grew from 7.0% (2024) to 8.3% (2026). Only 2024 (partial) and 2025 are earlier years.

### 10.2 The standard run lost

| Test | 2024 | 2025 | 2026 | Total |
| --- | --- | --- | --- | --- |
| 2026 top 3 (09:35 drive ×2, 09:35 gap go) | −$3.5k | −$2.9k | +$21.1k (in sample) | |
| Walk-forward, all earlier years | | −$18.0k | (no picks) | −$18.0k |
| Agree rule (frozen) | +$0.3k | −$1.9k | −$1.2k | −$2.7k |
| 30-min break, stop (frozen) | −$1.5k | −$7.0k | −$1.3k | −$9.8k |
| First-bar break, stop (frozen) | −$4.7k | −$9.9k | −$4.1k | −$18.7k |
| Gap go, MA-up days (frozen) | +$0.7k | −$1.7k | +$8.4k | +$7.4k |
| Gap fade at 09:35 (BE's rule, frozen) | +$1.0k | +$5.4k | −$0.4k | +$6.0k |

- Per-trade watch: 2026's high-$-a-trade picks made −$34 a trade in 2024–25.
- Character switch: month-to-month correlation about 0 (continuation −0.01, gap fill −0.15); switches lost.
- Stage and monthly re-picking: 9 of 10 schemes lost; T-er (re-pick on efficiency-stage change) made +$15.8k, the one
  winner of ten, the same pattern as S-ma on ASTS, which then failed on QBTS and RGTI.
- Persistence: with 3 years, about 262 of 524 rules would be positive in 2 of 3 years by chance; 80 were (40+ trades).

### 10.3 Default rule: prior-big-day fade on MA-down days

**Rule:** if yesterday's open → close was more than 0.8 ADR, at the 09:35 bar's close trade against it (big down day →
buy, big up day → short), hold to the close, no stop; only on MA-down days (prior close below MA50, MA20 below MA50,
MA50 falling over 10 days). $10k a trade. The 0.8 threshold was set in `pattern_persistence.py` before ALAB was run;
the MA-down subset and the rule were picked after seeing ALAB (#1 of 524 rules there).

ALAB, MA-down days, by threshold (`prevbig_check.py`):

| Threshold | 2024 | 2025 | 2026 | Total | Trades | $/trade | Win % | t | Max drawdown |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.6 ADR | +$2.1k | +$6.4k | +$3.2k | +$11.7k | 70 | +$168 | 63% | 2.6 | −$2.2k |
| **0.8 ADR (default)** | **+$1.5k** | **+$6.9k** | **+$2.4k** | **+$10.8k** | **46** | **+$235** | **67%** | **2.8** | **−$1.2k** |
| 1.0 ADR | +$0.6k | +$3.7k | +$1.7k | +$6.0k | 27 | +$224 | 70% | 2.0 | −$0.9k |
| 1.2 ADR | −$1.0k | +$1.9k | +$0.7k | +$1.6k | 17 | +$96 | 71% | 0.8 | −$1.0k |

- The same fade on MA-up and consolidation days lost in every year at 0.8 ADR (−$2.5k each): the MA-down condition
  carries it.
- Buy side (fade a big down day): +$7.5k / 26 trades (+$288); short side: +$3.3k / 20 (+$166).
- Last 3 months: +$0.7k / 7 trades. About 17 trades a year; MA-down days are 36–38% of sessions each year.
- Alternatives: adding gap fade on all days made +$12.8k / 175 trades (+$73 a trade, 2024 +$0.3k, drawdown −$3.7k);
  gap fade on MA-down days alone +$8.9k / 48 (t 2.2), overlapping 14 trades. Neither is better per trade or per risk.

The same rule, unchanged, on the other tested tickers (MA-down days, 0.8 ADR):

| Ticker | Total | Trades | $/trade | Win % | Years positive | Note |
| --- | --- | --- | --- | --- | --- | --- |
| QBTS | +$6.4k | 30 | +$214 | 80% | 2 of 2 | +$6.3k of it in 2026 |
| RGTI | +$6.6k | 28 | +$235 | 75% | 2 of 2 | +$6.2k of it in 2026 |
| BE | +$4.9k | 80 | +$62 | 45% | 4 of 6 | |
| ASTS | +$2.0k | 33 | +$61 | 58% | 2 of 4 | +$3.2k in 2026 |

Positive on all four, the second rule after the agree rule to hold across tickers, but most of it is 2026, and on BE
it is weak. On ALAB alone, t = 2.8 is about what the best of 524 random rules reaches; the support is the other
tickers. Track it forward unchanged.

### 10.4 Long patterns on ALAB

ALAB's 2026 intraday move is large (average range 8.3%, best single trade 7.9% a day), but there is no free intraday
drift: buying every day at 09:35 and holding to the close made +$4.7k / 663 trades (+$7 a trade) over 2024–26. The pool
was re-run long only (`PP_LONG=1 pattern_persistence.py`: short trades dropped, 11 buy patterns added with thresholds
set beforehand: dip buy / up buy at 10:30, 12:00, 13:00 (0.5 ADR from the open), early-low buy at 12:00, strong close
at 15:00, VWAP reclaim at 11:00, buy after a weak or strong prior close).

| Long rule (to the close) | 2024 | 2025 | 2026 | Total | Trades | $/trade | Win % |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Buy every day at 09:35 (baseline) | +$1.4k | −$0.3k | +$3.6k | +$4.7k | 663 | +$7 | 51% |
| **Weak-close buy, MA-down days** | +$0.5k | +$3.4k | +$4.9k | **+$8.8k** | 57 | +$155 | 63% |
| Weak-close buy, all days | +$1.7k | −$0.2k | +$7.5k | +$9.0k | 137 | +$66 | 58% |
| Prior-big-day fade, buy side, MA-down | +$1.7k | +$3.6k | +$2.2k | +$7.5k | 26 | +$288 | 65% |
| 09:35 drive, buy side | +$1.4k | +$3.8k | +$7.5k | +$12.6k | 308 | +$41 | 53% |
| Dip buys (10:30 / 12:00 / 13:00) | | | | +$2.1k / −$4.1k / −$2.8k | 92–117 | | |

**Weak-close buy:** yesterday closed in the bottom 20% of its day's range → buy at the 09:35 bar's close, hold to the close.

The same long rules, unchanged, on the other tickers:

| Rule | BE | ASTS | QBTS | RGTI |
| --- | --- | --- | --- | --- |
| Weak-close buy, all days | +$11.0k (4 of 7 yrs) | +$6.0k (3 of 5) | +$9.9k (2 of 2) | +$8.6k (2 of 2) |
| Weak-close buy, MA-down days | −$1.3k | +$0.3k | +$4.1k | +$4.7k |
| 09:35 drive, buy side | −$24.8k | −$0.5k | +$4.6k | +$1.2k |

Weak-close buy on all days is positive on all five tickers (+$26–115 a trade), the broadest result after the agree
rule; the drive's buy side is ALAB-only.

### 10.5 ALAB default: prior-big-day fade + weak-close buy, MA-down days

Both rules enter at the 09:35 bar's close and hold to the close, on MA-down days only. They fired together on 21 days,
always both long; they never pointed opposite ways (`alab_combo.py`).

| Version | 2024 | 2025 | 2026 | Total | Trades | $/trade | Win % | Max drawdown | Last 3 months |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Prior-big-day fade alone | +$1.5k | +$6.9k | +$2.4k | +$10.8k | 46 | +$235 | 67% | −$1.2k | +$0.7k / 7 |
| Weak-close buy alone | +$0.5k | +$3.4k | +$4.9k | +$8.8k | 57 | +$155 | 63% | −$1.1k | +$2.1k / 11 |
| **Default: both trade ($10k each, $20k on overlap days)** | **+$2.0k** | **+$10.3k** | **+$7.3k** | **+$19.6k** | **103** | **+$190** | **65%** | **−$1.7k** | **+$2.7k / 18** |
| **Limited capital: one trade a day ($10k)** | +$1.6k | +$6.7k | +$5.1k | +$13.5k | 82 | +$164 | 65% | −$1.2k | +$1.5k / 14 |
| Buys only | +$1.8k | +$3.4k | +$4.9k | +$10.2k | 62 | +$164 | 63% | −$1.1k | +$2.1k / 11 |

- **Default:** each rule takes its own $10k trade, so overlap days carry $20k. The extra +$6.1k over one trade a day
  comes from the 21 overlap days (about +$290 a trade). Overlap days were better on all five tickers (both trade vs
  one trade a day): ALAB +$19.6k vs +$13.5k, QBTS +$10.6k vs +$5.9k, RGTI +$11.2k vs +$7.4k, ASTS +$2.3k vs +$0.2k,
  BE +$3.6k vs +$2.0k. A big down day that also closed near its low, in a downtrend, is a stronger oversold signal.
- **Limited capital:** one trade a day (on an overlap day take the prior-big-day buy) needs only $10k: +135% on $10k vs
  +98% on $20k for the default, which leaves the second $10k idle most days.

One trade a day by month ($k; blank = no MA-down signal; 11 of 16 months with trades positive):

| Year | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec | Year |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2024 | | | | | | +0.1 | −0.4 | +2.3 | −0.4 | | | | +1.6 |
| 2025 | | +0.2 | −0.2 | +3.8 | | | | | | +0.2 | +0.7 | +2.0 | +6.7 |
| 2026 | | | +1.9 | +1.7 | | | | −0.1 | −0.2 | | +1.1 | +0.7 | +5.1 |

On the other tickers the combination (one trade a day) made QBTS +$5.9k, RGTI +$7.4k (both nearly all 2026), ASTS
+$0.2k, BE +$2.0k; on BE and ASTS adding weak-close buy did worse than the fade alone, so the combination is ALAB's.
Caveats: both MA-down subsets were chosen after seeing ALAB; 103 trades over 2.7 years; about 1 trade in 4 is an
overlap, so the two rules are less independent than they look. Track forward unchanged.
