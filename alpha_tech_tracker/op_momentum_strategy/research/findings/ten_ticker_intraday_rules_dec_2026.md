# Ten fixed tickers: intraday rules per ticker, Dec 2026

Started 2026-12-20. A fixed list of 10 tickers with big intraday moves, studied one at a time: which intraday patterns
work on the ticker in 2026, whether switching between them catches more of its move, and whether the rules hold on the
ticker's own earlier years. Rules are treated as specific to each ticker: they are chosen on that ticker's 2026 sessions
and tested on its own earlier years, not on other tickers.

Scripts: `analysis_scripts/ten_ticker_intraday_dec_2026/` (README there). Outputs: `logs/stock_pattern_20261212/switch10/`.

## Summary

- **Read first (2026-12-26): most of the book's profit is hindsight** (section 28). The same process run blind on 2025 data made about $4 a trade in 2026.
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
- **CRWD (section 11): the standard run lost.** Its +118% 2026 was +59% intraday (summed) but up and down days nearly
  cancel, and a fixed $10k a trade captures a few thousand dollars of it; the 200-day filter does not help. Default:
  buy a gap down (> 0.5 ADR) whose first 5-min bar closes up, 09:35 to the close: +$6.3k, 66 trades, +$95 a trade,
  6 of 7 years; positive unchanged on BE, ALAB and ASTS.
- **Top-3 book over the seven rules, and an audit (section 12).** +$64.2k fixed $10k a trade 2020–26 (660 trades,
  drawdown −$5.0k); 1/3 of equity a trade $10k → $75.6k. Audit: no look-ahead, the math is right and an independent
  rebuild matches 6 of 7 rules exactly; a stale prior close after half-days adds ~3 false RGTI trades, and 09:35 spreads
  on ALAB exceed 15 bps: corrected ≈ +$61k. The main inflation is hindsight (rules and tickers chosen on this data;
  2020–23 made +$6.9k). Per-rule pause thresholds in 12.6.
- **SPOT (section 13): no edge.** Nothing passed the 2026 pick, walk-forward −$22.8k; BE's gap fade unchanged made only
  +$20 a trade. Left out of the book.
- **PLTR (section 14):** standard run lost; 79% of its 2026 intraday move is on non-gap days no rule catches. Default =
  gap-down buy (gap down > 0.5 ADR, 09:35 → close; BE's gap fade buy side): +$9.7k, 89 trades, +$109 a trade, 6 of 7 years.
  Added to the book, now 8 rules: +$73.8k fixed 2020–26, drawdown −$4.2k (from +$64.2k / −$5.0k). Watch: up-buy @10:30.
- **Trend days (section 15):** no daily-chart or indicator feature known before the open predicts a big trend day's
  direction, and size only weakly (earnings days, yesterday's range / volume); NR7, inside days and squeezes don't help.
  By 10:00 a wide, heavy first 30 minutes flags bigger days, but following it from 10:00 is ≈ $0 pooled.
- **S&P 500 / Nasdaq-100 2026 top performers (section 16).** 41 more tickers: no per-ticker high-$/trade rule held out of
  sample. The one cross-ticker survivor (gap-down buy at 10:00, confirmed, MA-down days; +$34 a trade on 49 tickers) failed
  on a point-in-time universe: +$5 a trade, drawdown −$121k, its P&L set by a few market-wide days (Feb–Apr 2020 −$107k,
  best 10 days +$181k), ≈ $0 capped at 1–3 a day. The book's gap-down buys share this market-crash risk.
- **SNDK, CRWV, MRNA, APP added (section 17).** Rebuilt from the earlier pattern-discovery doc: SNDK / CRWV 10:00 gap
  follow (+$87 / +$29 a trade, 2 years each), APP 09:45 QQQ agree long (+$37 a trade, 6 of 6 years). APP's rule lost on
  the other 50 tickers (−$5.5 a trade, 12/50 positive), kept as APP-specific. MRNA's gap-up rule doubled the book's
  drawdown; MRNA default = 10:30 QQQ catch-up on MA-up days (QQQ up, MRNA down → buy to close; +$64 a trade, 6 of 7 years).
- **12-rule book (section 18):** +$107.3k fixed $10k 2020–26, 1,565 trades, max drawdown −$3.6k, 57 of 84 months positive,
  every rule positive; 1/3 of equity from $10k → $296.7k (−12.4%). 5 slots ≈ +$121k at the same drawdown. Mostly
  hindsight: 2025–26 make 63%.
- **Review of the 12 rules (section 19):** no look-ahead, all tradable (shorts easy to borrow at Alpaca; ~44 shorts
  under the short-sale restriction). Two backtest problems: ALAB's two rules were the same trade on 21 days, and 31
  trades used a stale prior session (half-day bug); half-days were also traded with after-hours bars. Fixed in the lab
  and the book (19.4): +$102.4k, 1,530 trades, drawdown −$3.4k, every rule positive. After a 40% yearly tax,
  1/3 of equity from $10k → $103k (≈ +40% a year; section 18.4).
- **Against the wave strategy (section 20):** daily P&L correlation +0.10 (monthly +0.14); both on $50k: +$133k, drawdown
  −8.6% (book alone −11.3%, wave −16.4%), daily Sharpe 2.45; both lose on the market's worst days.
- **Leverage (section 21):** flat every night, so intraday buying power is enough. Compounded from $10k: 3× (whole
  account a trade) $64.5M, −36.6% drawdown, worst day −28.6%; 2× $4.7M, −24.1%; after a 40% yearly tax 3× ≈ $10.2M.
  Sizes past ~$1M a trade are not tradable in these names; suggested 2× or a capped 3×.
- **Sizing by trades in the day (section 22), at the planned live settings** (book +$96.1k, drawdown −10.1%): one-trade days
  barely pay (+$10 a trade, against +$84 and +$113 on two- and three-trade days). Splitting the unused slot over the open
  trades on two-trade days: +$113.1k, −12.0%, better in all 7 years, worth building. Doubling three-trade days (up to $60k
  in use): +$146.7k, −12.4%, but 83% of the gain is 2025–26, so paper first. Both: +$163.8k.
- **IONQ (section 23): not a replacement for QBTS.** QBTS's rule makes +$28 a trade on IONQ (QBTS +$124) and the swap lowers the
  book to +$91.4k, drawdown −15.7%. No rule stands out in IONQ's 2026. One lead for paper: buy at 09:35 after a drop of over
  0.8 ADR on MA-down days, 0.3 ADR stop: 30 trades, +$246 a trade; in the book +$2.2k, few slot conflicts, nothing on top of
  the idle slot, +$9.1k with the three-trade doubling (three days make all of it). IONQ lost its 2026 ground intraday (−45%,
  overnight +8%); a second paper rule follows its 10:00 move against QQQ for two hours: 127 trades, +$68 a trade, 6 of 6
  years, but luck finds a rule as steady about half the time.
- **BE buys only since 2026-12-26 (section 25).** Over 2020–26 its gap-down buys made +$15.5k (115 trades), its gap-up shorts −$1.1k (136). Book at
  live settings +$95.3k → +$98.6k, all of it from 2026; drawdown −10.1% → −11.7%. Sections 1–24 have BE both ways.
- **BE's downtrend short (12-30, paper only):** see section 17 of [rule_selection_hindsight_dec_2026.md](rule_selection_hindsight_dec_2026.md). The book's BE rule is unchanged; it does better after a down day (section 18 there).
- **Next:** test a market-crash pause for the book's buy-the-dip rules (CRWD, PLTR, ALAB weak-close, BE long, MRNA).
  New tickers are added one at a time only when a ticker-specific rule improves the book (as with MRNA); rules that carry
  across tickers are a bonus.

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

**Since 2026-12-26 BE only buys (gap down): section 25.** The card below is the two-sided rule.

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

## 11. CRWD

### 11.1 How CRWD was picked

From the Nasdaq-100 big caps (`qqq_bigcap.py`, `qqq_bigcap.csv`: market cap ≥ $50B from the cached share count × last
close, 2026 return ≥ +25%, ranked by 2026 range), the top 5 were LITE (8.2%), WDC (6.6%), STX (6.4%), MRVL (6.1%) and
MU (5.9%); MRNA (studied before) and ARM (3 years) were set aside. CRWD was the user's pick: $261B, +118% in 2026, a
4.9% daily range (about 60% of ALAB's), 1,734 sessions from 2020, all above $10.

### 11.2 The standard run lost

| Test | Result |
| --- | --- |
| 2026 picks (3 rules qualified; buy at 09:35 to the close) | lost in 4 of 6 earlier years |
| Walk-forward (previous year / all earlier years) | −$30.7k / −$9.2k |
| Agree rule (frozen) | −$9.3k, 1 of 7 years positive |
| 30-min break / first-bar break / gap go MA-up (frozen) | −$30.4k / −$17.1k / −$18.4k |
| Monthly re-picking and stage schemes (10) | all lost, −$9k to −$48k |
| 10:00 follow / fade, character switch | lost every year |
| ALAB default (prior-big-day fade + weak-close buy, MA-down) | −$1.0k (both trade) |
| Rules positive in 6 of 7 years (persistence) | 2, against about 33 by chance |

### 11.3 Where CRWD's 2026 gain came from (`intraday_gain.py`)

| | Sum of daily log returns |
| --- | --- |
| Year (+118% compounded) | +78% |
| Overnight (prior close → open) | +18% |
| Intraday (open → close) | +59% |
| … 09:35–10:00 | +41% |
| … 15:30–16:00 | +22% |
| … the rest of the day | about −4% |

- At a fixed $10k a trade the whole intraday gain is worth about $5.9k before cost; buying every day at 09:35 pays about
  $3.6k of cost (242 × 15 bps) and nets +$3.4k.
- The +59% is the net of up days +338% and down days −278% (the 20 best days +129%, the 20 worst −122%). The best days
  were 2–6% up by 10:00 with QQQ flat, the worst the mirror image, but buying early strength at 10:00 or 10:30 (in ADR,
  alone or relative to QQQ, to the close or with a stop) made at most +$1.8k in 2026 and lost in most earlier years
  (`strength_long.py`).
- The two strong windows can't be traded alone at 15 bps: 09:35–10:00 averages +0.17% a day, 15:30–16:00 +0.09%.

2026 buy rules, 09:35 → close unless noted (`long_filters.py`):

| Rule | 2026 | Trades | $/trade | 2020–25 | Earlier years + |
| --- | --- | --- | --- | --- | --- |
| \|gap\| > 0.25 ADR | +$5.8k | 100 | +$58 | −$6.6k | 3 of 6 |
| MA-up & \|gap\| > 0.25 ADR | +$5.7k | 45 | +$126 | −$6.5k | 1 of 6 |
| MA-up days | +$5.1k | 126 | +$41 | −$5.0k | 3 of 6 |
| First bar up | +$4.3k | 113 | +$38 | +$2.9k | 4 of 6 |
| Buy every day | +$3.4k | 242 | +$14 | −$6.0k | 3 of 6 |
| Gap down < −0.25 ADR | +$1.9k | 45 | +$43 | +$3.9k | 3 of 6 |
| Buy at 10:00 if QQQ up | −$0.8k | 131 | −$6 | −$4.7k | 1 of 6 |
| Buy at 15:00 / 15:30 if the day is up | −$1.3k / −$0.8k | ~130 | | −$15.8k / −$14.3k | 0 of 6 |

CRWD's 2026 gain was mostly a buy-and-hold result; intraday rules at a fixed $10k capture a few thousand dollars of it.

### 11.4 The 200-day average filter (`ma200_long.py`)

Long rules split by the prior close vs its 200-session average (prior closes; the first 200 sessions untraded):

| Ticker | First bar up: above / below | Gap-down buy: above / below | Buy every day: above / below |
| --- | --- | --- | --- |
| CRWD | +$2.7k / +$5.0k | +$3.3k / +$3.8k | −$1.2k / −$5.2k |
| ALAB (2025–26) | +$2.5k / +$7.9k | −$1.8k / +$5.1k | −$2.8k / +$7.7k |
| BE | −$21.2k / −$7.1k | +$7.4k / +$6.2k | −$11.4k / −$11.3k |
| ASTS | +$9.3k / −$1.1k | +$3.3k / −$1.8k | +$7.1k / −$6.0k |

Only ASTS gains from the filter; on ALAB the buys worked below the 200-day, and on CRWD and BE the gap-down buy works on
both sides. The rules that work are mostly buying after weakness, which a trend filter removes. Not adopted.

### 11.5 First-bar-up buy + gap-down buy, and the CRWD default (`crwd_combo.py`)

Both enter at the 09:35 bar's close and hold to the close; gap down = open more than 0.5 ADR below the prior close.

| Version / part | Total | Trades | $/trade | Years + | Max drawdown |
| --- | --- | --- | --- | --- | --- |
| First-bar-up buy | +$7.2k | 834 | +$9 | 5 of 7 | −$7.9k |
| Gap-down buy | +$9.9k | 126 | +$78 | 6 of 7 | −$1.1k |
| Combined, one trade a day | +$10.8k | 894 | +$12 | 5 of 7 | −$6.4k |
| Combined, both trade ($20k on overlap) | +$17.1k | 960 | +$18 | 5 of 7 | −$5.6k |
| … first bar up, no gap down | +$0.9k | 768 | +$1 | | −$9.2k |
| … gap down, first bar down | +$3.6k | 60 | +$59 | | −$1.3k |
| … **gap down, first bar up** | **+$6.3k** | **66** | **+$95** | **6 of 7** | **−$0.9k** |
| Gap-down buy, $20k on bounce days | +$16.2k | 192 | +$84 | 6 of 7 | −$1.5k |

**CRWD default: bounce-day buy.** If CRWD opens more than 0.5 ADR below the prior close and its first 5-min bar closes
up, buy at the 09:35 bar's close and hold to the close, no stop. $10k a trade.

| Year | Trades | P&L | $/trade | Win % |
| --- | --- | --- | --- | --- |
| 2020 | 10 | +$1.8k | +$182 | 60% |
| 2021 | 5 | +$0.8k | +$169 | 60% |
| 2022 | 10 | +$1.4k | +$136 | 50% |
| 2023 | 8 | −$0.5k | −$67 | 38% |
| 2024 | 11 | +$1.1k | +$102 | 64% |
| 2025 | 11 | +$1.1k | +$97 | 73% |
| 2026 | 11 | +$0.6k | +$56 | 55% |
| **Total** | **66** | **+$6.3k** | **+$95** | **58%** |

The same rule unchanged: BE +$5.5k / 61 (6 of 7 years), ALAB +$3.4k / 35 (3 of 3), ASTS +$3.2k / 28 (3 of 5), QBTS
−$0.4k / 16, RGTI −$2.0k / 14 (the quantum names' gaps keep running). Caveats: the bounce split was found by looking at
these results; about 10 trades a year; the edge per trade fell from +$136–182 (2020–22) to +$56–102 (2024–26). The
first-bar-up buy alone is noise outside the gap-down days and is not used.

## 12. A top-3 book over the seven ticker rules, and an audit

### 12.1 The book (`top3_book.py`)

The seven default rules from sections 1–11: agree on QBTS, RGTI and ASTS (10:00), gap fade on BE, prior-big-day fade
and weak-close buy on ALAB, bounce-day buy on CRWD (all 09:35, to the close). Each day the 09:35 signals are ranked by
the rule's mean % a trade so far (5+ trades, else 0) and the top 3 taken; the 10:00 agree signals fill any slots left.
A rule's record is updated after the day. Start $10k, 2020-01-02 to 2026-12-18; 491 signal days, 660 trades, only 5 days
had more than 3 signals, so the ranking barely matters.

| Year | Trades | Fixed $10k a trade | 1/3 of equity a trade: end | Year % | Full equity a trade: end | Year % |
| --- | --- | --- | --- | --- | --- | --- |
| 2020 | 31 | −$0.2k | $9.8k | −1.6% | $8.9k | −10.5% |
| 2021 | 52 | +$2.2k | $10.5k | +7.1% | $10.6k | +18.8% |
| 2022 | 46 | +$3.2k | $11.6k | +10.1% | $13.4k | +26.5% |
| 2023 | 43 | +$1.6k | $12.2k | +5.4% | $15.5k | +15.1% |
| 2024 | 95 | +$11.1k | $17.4k | +42.0% | $39.4k | +154.8% |
| 2025 | 164 | +$27.4k | $41.5k | +139.0% | $433k | +998% |
| 2026 | 229 | +$18.8k | $75.6k | +82.1% | $2.26M | +422% |
| **Total** | **660** | **+$64.2k** | **$75.6k** | **+656%** | **$2.26M** | |
| Max drawdown | | −$5.0k | | −15.9% | | −43.3% |

Full equity a trade means up to 3× the account intraday. 52 of 79 months positive. By rule (fixed $10k): BE gap fade
+$16.1k / 270, ALAB prior-big fade +$10.8k / 46, RGTI agree +$9.3k / 61, ALAB weak-close +$8.8k / 57, QBTS agree
+$8.0k / 67, CRWD bounce +$6.3k / 66, ASTS agree +$4.9k / 93.

### 12.2 Audit: look-ahead (code review of `ticker_switch_lab.build` / `single`)

No signal or trade uses data it could not have had:

- ADR, MA20, MA50 and its 10-day slope, the volume ratio and the efficiency ratio are all shifted one session; the MA
  stage uses the prior close. The prior close is the previous row.
- Every signal uses only bars up to its entry bar (09:35 rules: the first bar and prior days; agree: bars to 10:00 and
  the prior close vs MA20). The fill is the signal bar's close (slightly optimistic: a real order fills just after).
- The $10 filter uses the raw (unadjusted) prior close. The split table rescales old prices only; returns are unchanged.
- The book ranks rules on trades closed before the day.

### 12.3 Audit: gain and cost math, and an independent rebuild (`audit_book.py`)

P&L = side × (exit / entry − 1) × $10k − cost; the short sign is right; cost max(15 bps, $0.01 tick + 5 bps) is charged
once per round trip; stops exit on a later 5-min close past the stop. The fixed-$10k total equals the sum of the rules.
CRWD's 4:1 split (2026-07-02) is applied.

The seven rules rebuilt from raw bars with separate code, trade by trade:

| Rule | Lab | Rebuild | Note |
| --- | --- | --- | --- |
| BE gap fade, ALAB both rules, CRWD bounce | | | identical trades and P&L |
| ASTS agree | 97 | 97 | 1 trade differs by 0.36% (ADR at the edge) |
| QBTS agree | 68 | 67 | 2025-12-30 only in the lab (gap 0.165 vs the 0.16 cutoff) |
| RGTI agree | 61, +$9.3k | 58, +$7.9k | 3 extra trades in the lab |

**Bug found: stale prior close after half-days.** The lab keeps only sessions with all 78 bars (and QQQ present), so
half-days (Jul 3, Black Friday, Dec 24) are dropped and the next session takes its prior close from two sessions back.
On RGTI 2025-12-26 the gap read −0.35 ADR instead of −0.08, a trade that should not exist. Book trades on the session
after an early close: RGTI 3 (+$2.6k), ASTS 2 (+$1.2k), BE 3 (−$1.3k), ALAB 1 (+$0.1k); none on the half-days
themselves. About −$1.5k to the book. Fix (not yet applied): take the prior close and daily stats from the true previous
session, half-days included.

5-min bars vs the official daily bar (2024–26): open median 0 bps; 16:00-bar close median 2–8 bps, p95 6–25 bps except
QBTS 117 and RGTI 86. Noise, not bias, but a real market-on-close order fills at the official close.

### 12.4 Audit: real spreads vs the 15 bps cost (`audit_costs.py`)

NBBO quotes (Alpaca SIP) in the minute after entry and the last minute, 15 book trades per rule from 2024; round trip =
half spread in + half spread out:

| Rule | Entry spread median | Round trip median | p90 | Max | vs 15 bps |
| --- | --- | --- | --- | --- | --- |
| QBTS agree (10:00) | 5.8 | 5.9 | 8.0 | 8.3 | cheaper |
| RGTI agree (10:00) | 6.8 | 6.8 | 8.4 | 8.9 | cheaper |
| ASTS agree (10:00) | 11.4 | 7.1 | 9.8 | 12.3 | cheaper |
| CRWD bounce (09:35) | 18.1 | 11.5 | 15.3 | 24.9 | about right |
| BE gap fade (09:35) | 23.2 | 13.8 | 19.4 | 24.9 | about right |
| ALAB prior-big fade (09:35) | 30.5 | 17.9 | 42.5 | 85.8 | too low |
| ALAB weak-close (09:35) | 42.9 | 25.0 | 35.1 | 40.4 | too low |

With spread plus about 5 bps slippage, BE and ALAB cost about $2.3k more and the agree rules about $0.7k less.
Not modelled: short borrow / locates, and the market-on-close auction.

**Corrected book: about +$61k fixed $10k a trade (from +$64.2k).** No major calculation error.

### 12.5 What inflates it: hindsight, not code

- Rules chosen on the same data they are scored on (QBTS agree on 2026, both ALAB rules with their MA-down subsets, the
  CRWD bounce split): about $35k.
- Roughly out of sample: agree on RGTI and ASTS (frozen from QBTS) and BE gap fade from 2022 (the fixed walk-forward's
  pick): about $29k.
- The tickers were picked for their big 2025–26 moves (survivorship). 2020–23 made +$6.9k, about +$1.7k a year per
  $10k slot; that is the fairer forward rate, not the +$11–27k a year of 2024–26.

### 12.6 Monitoring: when to pause or retune

Per rule, from the backtest (fixed $10k). "30-trade mean p5" = the 5th percentile of the mean of 30 trades drawn from the
rule's own trades (bootstrap); "P(< 0)" = how often such a 30-trade mean is negative.

| Rule | Trades a year | $/trade | sd | Win | Max drawdown | Worst 10 trades | 30-trade mean p5 | P(< 0) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ALAB prior-big fade | 18 | +$235 | $576 | 67% | −$1.2k | −$0.5k | +$70 | 1% |
| RGTI agree | 31 | +$152 | $481 | 59% | −$2.1k | −$0.8k | +$14 | 3% |
| ALAB weak-close | 23 | +$155 | $478 | 63% | −$1.1k | −$0.9k | +$13 | 4% |
| QBTS agree | 46 | +$113 | $396 | 51% | −$0.9k | −$0.5k | −$1 | 5% |
| CRWD bounce | 10 | +$95 | $353 | 58% | −$0.9k | −$0.7k | −$5 | 6% |
| BE gap fade | 40 | +$63 | $502 | 56% | −$3.5k | −$2.9k | −$90 | 24% |
| ASTS agree | 17 | +$50 | $502 | 43% | −$4.1k | −$3.5k | −$86 | 31% |

Trades vary $350–580 around means of $50–235, so decay can't be seen in a few weeks. Rules written down before going live:

1. **Pause a rule** when its last 30 live trades average below its p5, or its drawdown passes 2× its backtest max
   drawdown. BE and ASTS run negative over 30 trades 24–31% of the time: judge them on 60+.
2. **Fill parity, daily:** live fill vs the 09:35 / 10:00 bar close, exit vs the 16:00 bar close, spread paid vs
   15 bps. Use limits or a slightly later entry on ALAB (09:35 spread 30–40 bps).
3. **The stock's character:** 180-day gap-fill rate on the fade names (BE, CRWD, ALAB; at risk below about 50%), the
   one trait that persisted in 8.6; 20-day ADR % (the edge needs range; below about 5–6% cost eats it); signal frequency
   (a jump or drop, e.g. in ALAB's MA-down days, means the conditions changed).
4. **The market:** QQQ trend and volatility (2022-style bears and high VIX changed results; ASTS agree lost in
   2021–22). QBTS and RGTI move together: two quantum agree trades the same way are one bet.
5. **Ticker still qualifies:** price ≥ $10, 09:35 liquidity, new splits added to `SPLITS` (a missing split is a fake
   gap and a false trade). Tag earnings-gap days and review them separately.
6. **Data integrity:** missing bars, halts, half-days (12.3's stale prior close).
7. **Retuning:** not after a short drawdown (month-to-month correlation ≈ 0; every switch-to-what-works method lost);
   once a year with the fixed procedure and a holdout; a new rule must hold on 2+ tickers it wasn't found on; never
   promote by recent P&L rank.
8. **Capacity if compounding:** past about $100k a trade the 15 bps no longer holds on ALAB or BE.
9. **Watch item (not traded):** CRWD "MA-up & |gap| > 0.25 ADR" (+$126 a trade in 2026, −$6.5k 2020–25), frozen and
   tracked from Jan 2027; after 30 new trades promote it at ≥ +$50 a trade, drop it if negative.

## 13. SPOT: no edge

Checked 2026-12-21 on data to 2026-12-18. SPOT's 2026: +3% (overnight −13.9%, intraday +17.1%), median price $509,
average range 3.9% (BE, ALAB and CRWD run 5–8%). The intraday gain was in the morning (open → 11:30 +61%) and lost
after (11:30 → 15:30 −48%); most of the morning was the first 5-min bar (+25%), which can't be traded. Holding from
09:35 to 11:30 / 12:30 / 13:30 lost after cost in most years.

| Test | Result |
| --- | --- |
| Picked on 2026 (fixed procedure) | No rule positive in both 2026 halves: nothing to pick |
| Yearly walk-forward | −$22.8k (previous year) / −$18.6k (all earlier years) |
| Agree rule; breakouts (frozen) | −$6.6k (1 of 7 years); −$25k / −$34k |
| Persistence (picked on 2020–23, tested on 2024–26) | negative in every test year, full and long-only pools |

Other tickers' rules unchanged:

| Rule (from) | Total | Trades | $/trade | Years + |
| --- | --- | --- | --- | --- |
| Gap fade (BE) | +$5.1k | 252 | +$20 | 5 of 7 (2022 −$3.5k, 2026 +$0.3k) |
| Bounce-day buy (CRWD) | +$2.0k | 71 | +$29 | 6 of 7 |
| Weak-close buy, MA-down (ALAB) | −$2.9k | 134 | −$22 | 3 of 6 |
| Prior-big fade, MA-down (ALAB) | −$8.0k | 78 | −$103 | 0 of 6 |

Gap fade's money is the short side (+$4.1k / 129) and only $20 a trade, close to the cost. Prior-big-day follow on
MA-down days (+$5.7k / 78) is half 2022 and is not used. **SPOT is left out of the book.**

## 14. PLTR

### 14.1 How it moves, and the standard run

PLTR from its Oct 2020 listing; the $10 filter thins 2022–23 (99 and 155 sessions). 2026: +14% (overnight +17%, intraday
−3%), median price $155, range 4.6%. Gap-up days were +25% intraday and gap-down days −25%, but from 09:35 to the close
gap-down days averaged −0.05%: the drop is in the first bar.

| Test | Result |
| --- | --- |
| Picked on 2026 (fixed procedure) | gap fade with stop + heavy+gap@10:00; basket 2020–25: +2.4k, +0.4k, −0.3k, −2.0k, +0.3k, +0.1k |
| Yearly walk-forward | −$7.0k / −$14.7k |
| Agree rule; breakouts (frozen) | −$0.8k; −$17.6k / −$11.0k |

### 14.2 PLTR's 2026 intraday move and what catches it (`move_capture.py`)

At $10k a day, perfect direction open → close was worth $54.5k in 2026 and the best leg each day $108.6k. The 40 big-gap
days (|gap| > 0.5 ADR) held 21% of the best-leg move (gap fade +$1.8k); the other 203 days held 79%, and no rule caught
them (08-04 +12% was an earnings gap; 02-04 −10%, 10-16 −8%, 05-28 +8% were not gap days). The top 2026 rules that were
not gap rules (gap go on consolidation days, fade at 14:00 on MA-down days, weekday longs) lost before 2026.

### 14.3 PLTR rules over 2020–26 ($k, fixed $10k a trade)

| Rule | '20 | '21 | '22 | '23 | '24 | '25 | '26 | Total | Trades | $/trade | Max drawdown | Years + |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Gap-down buy, 09:35 → close** | +0.3 | +2.9 | +0.8 | −0.4 | +1.0 | +3.5 | +1.6 | **+$9.7k** | 89 | **+$109** | −$1.8k | **6/7** |
| Bounce (CRWD's rule) | | +3.2 | +1.6 | −0.5 | +0.4 | +2.9 | +0.7 | +$8.4k | 51 | +$165 | −$1.7k | 5/6 |
| Confirmed gap-down buy @10:00 | −0.2 | +0.4 | +0.7 | −0.4 | +1.9 | +2.3 | +0.9 | +$5.5k | 54 | +$101 | −$0.9k | 5/7 |
| Gap fade, both sides (BE's rule) | −0.5 | +3.5 | +1.5 | −1.9 | +0.8 | +4.6 | +1.8 | +$9.8k | 202 | +$48 | −$3.5k | 5/7 |
| … gap-up short side | | | | | | | | +$0.0k | 113 | $0 | −$3.1k | 4/7 |
| Gap fade 0.25–0.5 ADR | | | | | | | −5.9 | −$10.7k | 329 | −$33 | | 3/7 |
| *Up-buy @10:30 (up > 0.5 ADR)* | +2.8 | +2.3 | +1.0 | −1.4 | +3.1 | +1.4 | +0.8 | +$9.9k | 187 | +$53 | −$2.1k | 6/7 |
| *Big first 30 min @10:00, consolidation days* | +5.4 | −0.7 | +0.5 | +0.3 | +1.0 | +0.7 | +0.5 | +$7.9k | 119 | +$67 | −$1.2k | 6/7 |
| *Follow a 10:00 move ≥ 0.5 ADR* | +5.2 | +1.6 | +0.2 | −1.1 | 0.0 | −0.1 | +3.2 | +$9.0k | 256 | +$35 | −$3.4k | 5/7 |

Italics = found by searching PLTR's own data (865 rules with 60+ trades; the best t-stat, 2.4, is about what the top of that
many random rules reaches). The gap-down buy and bounce come from BE and CRWD unchanged (the buy-side split was chosen
after seeing PLTR). Only big gaps work, and holding to the close beats a 0.3 ADR stop (+$109 vs +$68 a trade).

### 14.4 Which PLTR rule fits the book (`top3_addon.py`)

The 7-rule top-3 book of section 12 with one PLTR candidate added (fixed $10k; 1/3 of equity compounded from $10k):

| Version | Total | Change | Capped days | Max drawdown | 1/3 equity: end / drawdown | Base trades pushed out | Correlation with the book |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Base (7 rules) | +$64.2k | | 5 | −$5.0k | $75.6k / −15.9% | | |
| **+ gap-down buy** | **+$73.8k** | **+$9.6k** | 11 | **−$4.2k** | **$101.7k / −13.5%** | 14 (+$42) | 0.53 |
| + bounce | +$72.5k | +$8.3k | 8 | −$4.6k | $98.2k / −15.0% | 9 (+$800) | 0.53 |
| + confirmed buy @10:00 | +$68.4k | +$4.2k | 8 | −$4.1k | $86.1k / −13.5% | 6 (+$755) | 0.50 |
| + gap fade both sides | +$71.6k | +$7.4k | 13 | −$6.0k | $93.7k / −18.5% | 12 (+$1.4k) | 0.36 |
| + *up-buy @10:30* | +$73.5k | +$9.3k | 8 | −$3.5k | $101.1k / −11.7% | 6 (+$755) | 0.24 |
| + *follow @10:00* | +$71.8k | +$7.6k | 12 | −$7.7k | $95.1k / −23.2% | 7 (+$1.6k) | 0.20 |
| + gap-down buy + *up-buy* | +$81.3k | +$17.2k | 22 | −$3.3k | $129.1k / −10.7% | 14 (+$42) | 0.35 |

The gap-down buy adds the most of the frozen rules, lowers the drawdown and pushes out almost nothing, but it buys the
same sell-off mornings as CRWD bounce, BE gap fade and ALAB weak-close (fires with a base signal on 52 of its 88 days).
The up-buy diversifies best but is search-found.

**PLTR default: gap-down buy.** If PLTR opens more than 0.5 ADR below the prior close, buy at the 09:35 bar's close and
hold to the close, no stop. $10k a trade, about 13 trades a year. Watch item (not traded): the up-buy @10:30, promote after
30 new trades at ≥ +$50 a trade, drop if negative.

**The book is now 8 rules** (`top3_book.py`): +$73.8k fixed 2020–26, 740 trades, max drawdown −$4.2k, 54 of 81 months
positive; by year +0.1k, +5.2k, +4.0k, +1.3k, +11.2k, +31.5k, +20.4k; 1/3 of equity $10k → $101.7k (−13.5%). Before the
section 12 corrections (about −$3k) and with the same hindsight caveats.

## 15. Can big trend days be seen coming? (`trend_day_check.py`, `trend_day_report.py`)

Trend day = |open → close| ≥ 1 ADR, closing in the outer 40% of the range: 11% of sessions (144 on PLTR, 972 over 8
tickers: PLTR, QBTS, RGTI, ASTS, BE, ALAB, CRWD, SPOT). 22 daily features known before the open (each from earlier
sessions) and 5 known by 10:00, each checked on 2020–24 and 2025–26.

**Before the open, size:** rank correlations with |open → close| are 0.10–0.15 at best. Top fifth of days, pooled:
earnings reaction day 28% trend days (base 11%); yesterday's volume, the 5- vs 20-day range, yesterday's range, |gap|
16–17%; RSI, MA distance, 5- and 20-day return 15–16%. NR7, inside days and a Bollinger squeeze: 8–12%, no better than
any day.

**Before the open, direction:** nothing. Every feature's correlation with the day's direction is between −0.06 and +0.09
in both periods (RSI, MA distance, 200-day, recent returns, prior day's move and close, QQQ's prior day, gap). PLTR's 2026
non-gap trend days looked like any other day (10-16 −2.5 ADR at RSI 63; 05-28 +2.1 ADR at RSI 41; 06-03 −1.2 ADR after
+11% in 5 days); none was an earnings day.

**By 10:00:** the first 30-min range (correlation 0.33–0.37) and volume vs its 20-day average (0.21–0.27) flag bigger
days (28–31% trend days in the top fifth). The 09:30–10:00 direction matched the close on 90% of PLTR's 2026 trend days,
mostly because those 30 minutes are part of the move. Following it from 10:00 to the close ($10k after cost):

| Follow the 09:30–10:00 move, 10:00 → close | PLTR | 8 tickers pooled |
| --- | --- | --- |
| Every day | −$7.4k / 1,285 | −$103.9k |
| First 30-min volume ≥ 2× | +$2.1k / 91 | −$3.9k |
| Move to 10:00 ≥ 0.5 ADR | +$9.0k / 256 (+$35), 5 of 7 | +$0.5k (≈ $0) |
| Volume ≥ 1.5× and move ≥ 0.5 ADR | +$3.1k / 90 | +$5.4k / 590 (+$9), 5 of 7 |
| Move and QQQ agree at 10:00 | −$1.0k | −$19.9k |
| After an NR7 / inside day | +$3.2k | −$25.4k |

Big trend days on a single stock act like news / flow days: their direction can't be read from the daily chart or the
usual indicators before the open. No rule is built on them. A wide or heavy first 30 minutes says a bigger day is more
likely (useful for stop width or skipping a fade; not tested).

## 16. 2026 top performers in the S&P 500 and Nasdaq-100, and a test of the one cross-ticker rule

### 16.1 The scans (`spx_scan.py`)

Top 20 S&P 500 and top 30 Nasdaq-100 members by 2026 return (members at 2025-12-31, returns to 12-11, the price panel's
last day), 41 new tickers: MRNA SNDK MU DELL PANW FTNT MPC VLO AMD PSX STX HPE WDC TGT BIIB APA CRL HUM TXN, AZN MRVL CSCO
MPWR AMGN INTC ARM ABNB GILD MAR REGN CSX FAST CCEP ADI COST AAPL SBUX ADP ASML MDLZ DDOG (CRWD already done; EA, WBD not in
the panel). `ticker_wf` and both `pattern_persistence` pools on each, 2020–26. Splits checked (SNDK, FTNT, PANW in the
table); DELL's 2021 VMware spin-off shows as a −49% gap (one false signal); other big gaps were news.

Earlier tickers' rules unchanged:

| Rule (from) | S&P top 19: $/trade, tickers + | Nasdaq top 30: $/trade, tickers + |
| --- | --- | --- |
| Agree @10:00 (QBTS) | −$14, 1/19 | −$17, 3/30 |
| Gap fade both sides (BE) | −$10, 9/19 | −$10, 11/30 |
| Gap-down buy, all days (PLTR) | −$6, 10/19 | −$1, 13/30 |
| Prior-big fade, MA-down (ALAB) | +$14, 11/19 | +$17, 24/30 |
| Weak-close buy, MA-down (ALAB) | +$12, 13/19 | +$9, 21/30 |

High-$/trade rules per ticker, out of sample:

- **Picked on 2020–25** (20+ trades, positive in ≥ 70% of years, ≥ +$60 a trade), run on 2026: most tickers had none;
  of the rest only SNDK (listed Feb 2025, +188% in 2026: every buy worked), MRNA (+$75, 59 trades) and MPWR (+$33) made
  money; AMD, STX, ARM, DDOG, MU, HUM and others lost.
- **Picked on 2026** (≥ +$100 a trade), run on 2020–25: nearly all lost (MRNA −$157k, MU −$36k, INTC −$28k, STX −$22k,
  PANW −$18k, WDC / DDOG −$18k, MRVL −$16k, MPWR −$14k); only ARM, FTNT, CRWD, HPE slightly positive.

**Cross-ticker (pick on half the tickers, test on the other half; pooled over all 49 tickers tested)** — one family held
in both halves: buy a gap down > 0.5 ADR on MA-down days.

| Version (49 tickers) | Total | Trades | $/trade | Tickers + | By year $/trade 2020–26 |
| --- | --- | --- | --- | --- | --- |
| 10:00 confirmed (09:30–10:00 up), buy 10:00 → close | +$28.8k | 859 | +$34 | 34/47 | +16 +39 +68 +3 +20 +44 +25 |
| Buy 09:35 → close | +$39.6k | 1,768 | +$22 | 35/47 | +53 +37 +25 +20 +19 +1 +3 |
| Buy after a big down day (prior-big fade) | +$59.3k | 1,986 | +$30 | 34/47 | 2025 alone +$58.3k |
| Gap-down buy, all days | −$2.9k | 6,512 | $0 | 23/47 | mixed |

The confirmed version paid more on higher-range stocks (+$17 a trade under 3% ADR, +$41 / +$62 / +$79 at 3–4 / 4–5 / 5–7%),
which suggested trading it on stocks with a trailing ADR of 4–7% picked without hindsight. The all-days gap-down buy (PLTR's
default) does not carry across tickers: the MA-down filter matters in general, and PLTR's all-days result may be PLTR's own.

### 16.2 Validation on a point-in-time universe: the rule fails (`univ/gapdown_univ.py`)

Universe: the ADR-leader study's monthly point-in-time list (S&P 500 + Nasdaq-100 members that month + 500 most liquid
others + 300 mid caps; delisted names in), 2017-01 to 2026-12-11, raw price ≥ $10, 20-day dollar volume ≥ $20M: 1.37M
ticker-sessions, 1,335 tickers (`leaders_dt/sessions.pkl`; exact MA stage and raw prior close from `univ/stage_px.py`).
Rule fixed before the test: gap down > 0.5 ADR, MA-down, 09:30–10:00 up, buy 10:00 → close, trailing ADR 4–7%. Cost = the
larger of max(15 bps, tick + 5) and a quote-based cost by ADR (median 18 bps). $10k a trade.

| Version | Trades | Total | $/trade | t | Years + | Max drawdown |
| --- | --- | --- | --- | --- | --- | --- |
| **The rule, ADR 4–7%** | 3,174 | +$15.7k | **+$5** | 0.75 | 7/10 | **−$121k** |
| … without the 49 tickers studied | 2,906 | +$20.2k | +$7 | 1.0 | 8/10 | −$105k |
| … study cost only | 3,174 | +$25.5k | +$8 | 1.2 | | |
| … +10 bps cost | 3,174 | −$16.0k | −$5 | | | |
| Capped 1 / 2 / 3 a day (deepest gap first) | 656 / 985 / 1,204 | +$0.9k / −$0.1k / −$2.8k | ≈ $0 | | 5/10 | −$7k to −$19k |

$/trade by year 2017–26: +4, +125, −5, −173, +14, +87, +81, +30, +70, −3.

- **It is a market bet.** Feb–Apr 2020 lost $107k; the best 10 days made +$181k and without them the rule is −$165k. On a
  sell-off morning dozens of stocks fire together (up to 176 a day); capped to a realistic 1–3 positions it makes nothing.
- **The parts point the right way but don't clear cost:** no 10:00 confirmation −$14 a trade; confirmation down (placebo)
  −$34; random 10:00 longs in the band −$16 (99th percentile −$4); MA-consolidation −$9, MA-up −$14; a 0.3 / 0.5 ADR stop
  −$15 / −$7; gap thresholds 0.3 / 0.7 / 1.0 ADR −$9 / −$12 / −$68.
- **The ADR band chosen each year on earlier years** made +$12 a trade; its 2023–26 picks (ADR ≥ 9%) had 4–54 trades a year.
- **ADR ≥ 7% (not in the plan):** +$49 a trade on 864, but 2020 −$40.7k, 2022 +$39.6k, −$60k without the best 10 days,
  −$2.3k capped at 1 a day.
- Sanity check: entering at 09:45 with the 10:00 confirmation (15 minutes of look-ahead) shows +$90 a trade, t = 12 —
  the size a look-ahead error produces.

**Consequence for the book.** CRWD bounce, PLTR gap-down buy, ALAB weak-close and BE gap fade's long side are this same
trade on single tickers, so they carry market-crash risk that ~10–13 trades a ticker a year hides: in a fast crash
(Feb–Apr 2020) they would lose together, and the top-3 book would hold three of them. The cross-ticker rule is not added;
a market-crash pause for the gap-down rules (QQQ drawdown / volatility, fixed in advance) is the next thing to test. Adding
2026 top performers one ticker at a time is stopped: across 49 tickers their own high-$/trade rules did not hold.

## 17. SNDK, CRWV, MRNA and APP from the earlier pattern-discovery doc

The ticker-specific rules for these four in `intra_day_stock_pattern_discovery_dec_2026.md` (sections 13–15 there) were
rebuilt in this study's lab (`extra_rules.py`: same 78-bar sessions, $10 filter, cost max(15 bps, tick + 5), $10k a trade,
exits checked on 5-min closes), then added to the book. These four were picked on 2026 by that earlier work, so their
2026 numbers are in-sample; SNDK (listed Feb 2025) and CRWV (Mar 2025) have under two years of data.

### 17.1 The rules alone, 2020–26 ($10k a trade)

| Rule | Trades | Total | $/trade | Years + | Max drawdown | By year ($k) |
| --- | --- | --- | --- | --- | --- | --- |
| SNDK 09:35 drive (0.3 ADR stop) | 434 | +$12.7k | +$29 | 2/2 | −$9.3k | 2025 +1.3, 2026 +11.4 |
| **SNDK 10:00 gap follow** (gap > 0.16 ADR, 09:30–10:00 same way, 0.3 ADR stop) | 143 | +$12.4k | **+$87** | 2/2 | −$2.7k | 2025 +1.0, 2026 +11.4 |
| SNDK drive → 10:00 handover | 434 | +$17.2k | +$40 | 2/2 | −$8.9k | 2025 +2.3, 2026 +15.0 |
| CRWV 09:35 drive (0.4 ADR trail) | 412 | +$6.6k | +$16 | 2/2 | −$4.4k | 2025 +1.5, 2026 +5.2 |
| **CRWV 10:00 gap follow** | 138 | +$4.0k | +$29 | 2/2 | −$3.3k | 2025 +1.7, 2026 +2.3 |
| CRWV drive → 10:00 handover | 412 | +$7.8k | +$19 | 2/2 | −$5.0k | 2025 +2.3, 2026 +5.5 |
| MRNA gap-up open → close | 846 | +$20.4k | +$24 | 4/7 | −$6.8k | −5.9 +4.2 +5.8 −1.1 +1.6 −0.5 +16.4 |
| **APP 09:45 QQQ agree long** (APP and QQQ both up since the open → buy, hold to close) | 451 | +$16.6k | +$37 | 6/6 | −$3.1k | +3.4 +1.7 +0.9 +3.6 +4.8 +2.3 (2021–26) |

APP variants: with the mirror short +$16 a trade (5/6 years); with a 0.3 ADR stop +$16 (4/6); baselines at 09:45 — every
day −$4, APP up +$14, QQQ up +$18. Requiring both is what lifts it.

### 17.2 The APP rule on the other 50 tickers (`appq_report.py`)

Unchanged on every other ticker studied (the 8 book tickers, SNDK / CRWV / MRNA / SPOT, the 39 S&P / Nasdaq top performers):
**−$5.5 a trade on 22,178 trades, positive on 12 of 50.** Only SNDK (+$75, 2 years), MRNA (+$17) and MPWR (+$10) made
anything; the book's own tickers −$12 a trade (QBTS −$95, RGTI −$50, ASTS −$39, BE −$17). It is APP's rule, not a
general one. Kept in the book as an APP-specific rule (the study prefers ticker-specific rules; a rule that carries to
other tickers is a bonus, not a requirement).

### 17.3 A better MRNA rule for the book (`mrna_addon.py`)

MRNA's gap-up rule adds money but doubles the book's drawdown and is mostly 2026. MRNA's two `pattern_persistence` pools
(612 rules) were searched for rules positive in most years, then each candidate was added to the 11-rule book (8 + SNDK /
CRWV gap follow + APP; max 3 a day):

| MRNA rule | Alone: total / trades ($/trade) | Years + | Book total | Change | Book max drawdown | Months + |
| --- | --- | --- | --- | --- | --- | --- |
| Book without MRNA (11 rules) | | | +$97.3k | | −$3.6k | 54/82 |
| **10:30 QQQ catch-up, MA-up days** | +$11.6k / 183 (**+$64**) | **6/7** | **+$107.3k** | **+$10.0k** | **−$3.6k** | **57/84** |
| 10:30 QQQ catch-up, all days | +$12.6k / 436 (+$29) | 5/7 | +$106.0k | +$8.7k | −$3.9k | 60/84 |
| 12:00 QQQ direction long, MA-up | +$9.3k / 388 (+$24) | 6/7 | +$106.2k | +$8.9k | −$3.6k | 53/84 |
| 10:30 fade the move, MA-consolidation, stop | +$9.6k / 403 (+$24) | 6/7 | +$105.5k | +$8.2k | −$4.3k | 55/82 |
| Gap-up open → close (earlier doc) | +$20.4k / 846 (+$24) | 4/7 | +$107.9k | +$10.6k | −$6.3k | 53/84 |

- **MRNA default = 10:30 QQQ catch-up on MA-up days:** at 10:30, QQQ up since the open and MRNA down → buy MRNA, hold to
  the close. By year 2020–26: +4.6k, +1.7k, +1.4k, +0.3k, +1.0k, −0.7k, +3.3k. MRNA was kept on the list because of its
  2026 strength and fundamentals; this rule earns its place by adding to the book without adding drawdown.
- **MRNA-specific:** unchanged on the other 48 tickers −$12 a trade, positive on 7.
- **Found by search:** 1 of 612 rules; by chance ~38 would reach 6 of 7 positive years. Trades only on MA-up days, so it
  goes quiet in an MRNA downtrend.

## 18. The 12-rule book

### 18.1 Building it (`top3_ext.py`, max 3 a day, fixed $10k a trade, 2020–26)

| Version | Total | Change | Trades | Capped days | Max drawdown | Months + |
| --- | --- | --- | --- | --- | --- | --- |
| Base: 8 rules (section 14.4) | +$73.8k | | 740 | 11 | −$4.2k | 54/81 |
| + SNDK / CRWV handover, MRNA gap-up, APP (earlier doc's rules) | +$96.1k | +$22.4k | 2,513 | 245 | −$6.3k | 52/84 |
| + SNDK / CRWV gap follow, MRNA gap-up, APP | +$107.9k | +$34.1k | 2,179 | 101 | −$6.3k | 53/84 |
| **+ SNDK / CRWV gap follow, APP (no MRNA)** | +$97.3k | +$23.5k | 1,398 | 59 | **−$3.6k** | 54/82 |
| + SNDK / CRWV gap follow only | +$86.8k | +$13.0k | 979 | 35 | −$4.2k | 54/81 |
| + APP only | +$84.6k | +$10.9k | 1,173 | 25 | −$3.4k | 54/82 |
| + SNDK / CRWV handover only | +$82.3k | +$8.5k | 1,451 | 104 | −$7.5k | 53/81 |

The handover / drive rules fire nearly every day and crowd the 3 slots (245 capped days); the 10:00 gap follow fires on
~1 day in 4 and adds more. With 5 slots the "all four" version is +$132k, but the gap-follow + APP version is still the
best ratio of P&L to drawdown (+$109k, −$3.6k).

### 18.2 The default book: 12 rules, max 3 a day (`top3_book.py`)

(BE only buys since 2026-12-26: section 25. The numbers here have it both ways.)

Rules and entry slots: 09:35 — BE gap fade, ALAB prior-big fade, ALAB weak-close buy, CRWD bounce, PLTR gap-down buy;
09:45 — APP QQQ agree long; 10:00 — QBTS / RGTI / ASTS agree, SNDK / CRWV gap follow; 10:30 — MRNA QQQ catch-up. Earlier
slots fill first; within a slot rules rank by their trailing $/trade.

| | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Fixed $10k ($k) | +4.8 | +10.6 | +6.5 | +2.5 | +14.9 | +32.9 | +35.2 | **+107.3** |
| Trades | 84 | 140 | 155 | 158 | 203 | 360 | 465 | 1,565 |

- Max drawdown −$3.6k at fixed $10k; 57 of 84 months positive; 70 days had more than 3 signals.
- 1/3 of equity a trade from $10k: $296.7k, max drawdown −12.4%. Full equity a trade: −38.2% drawdown (not usable).
- By rule ($k / trades): BE +16.4 / 268, APP +12.0 / 437, ALAB prior-big +10.8 / 46, MRNA +10.0 / 167, SNDK +9.7 / 126,
  RGTI +9.5 / 60, PLTR +8.9 / 88, ALAB weak-close +8.8 / 57, QBTS +7.4 / 62, CRWD +6.0 / 65, CRWV +4.0 / 105,
  ASTS +3.7 / 84. Every rule positive inside the book.
- **5 slots instead of 3:** ≈ +$121k at the same −$3.6k drawdown (only a few days use more than 3); the 3-slot book is the
  default because it needs less capital.

### 18.3 Caveats

- **Hindsight.** Every ticker and rule was chosen on data that includes 2026; 2025–26 make 63% of the total. 2020–23
  (+$24.4k) is the closest thing to out-of-sample, and even there the tickers were picked for being 2025–26 movers.
- **Overlap with the market-crash risk of section 16.2:** CRWD bounce, PLTR gap-down buy, ALAB weak-close, BE's long side
  and now MRNA catch-up are all buy-the-dip trades that would lose together in a fast sell-off.
- The half-day stale-prior-close bug (12.3) and the 09:35 spread shortfall on ALAB (12.4) are not fixed in these numbers.
- SNDK / CRWV rules have under 2 years of history; pause rules per 12.6 apply (promote / drop after 30 new trades).

### 18.4 The book in % of the account, and after a 40% tax

Fixed $10k a trade needs $30k (3 trades open at once). Compounded: each trade 1/3 or all of the account, from $10k.
After tax: 40% of each year's profit paid from the account at year end (every year was positive), so each year's
after-tax return is 60% of its pre-tax return. Numbers are the as-reported book (+$107.3k; the review in section 19
cuts it to +$100.4k).

| Year | Fixed: % of $30k | 1/3 acct | 1/3 acct after tax | Full acct | Full acct after tax |
| --- | --- | --- | --- | --- | --- |
| 2020 | +15.9% | +15.2% | +9.1% | +36.7% | +22.0% |
| 2021 | +35.2% | +40.1% | +24.1% | +153.7% | +92.2% |
| 2022 | +21.8% | +21.6% | +13.0% | +59.5% | +35.7% |
| 2023 | +8.4% | +7.9% | +4.7% | +19.9% | +11.9% |
| 2024 | +49.5% | +59.9% | +35.9% | +253.8% | +152.3% |
| 2025 | +109.7% | +183.0% | +109.8% | +1,566% | +940% |
| 2026 | +117.2% | +209.7% | +125.8% | +2,246% | +1,348% |
| $10k → | +358% simple | $296.7k | **$103.2k** | $91.7M | ~$13.5M |
| Per year | ≈ +51% | ≈ +62% | **≈ +40%** | | |
| Max drawdown | −12.1% | −12.4% | ≈ −12.4% | −38.2% | ≈ −38% |

The full-account column is not realistic (fills at that size, −38% drawdown). 2020–23 after tax at 1/3 of the account:
+4.7% to +24.1% a year.

## 19. Review of the 12 rules: logic and execution (`review_facts.py`, `rule_review.py`, `book_fixes.py`)

### 19.1 What each rule knows at entry

| Rule | Entry | Needs at entry | Side | Exit |
| --- | --- | --- | --- | --- |
| BE gap fade | 09:35 | gap > 0.5 ADR vs the prior close | both | close |
| PLTR gap-down buy | 09:35 | gap down > 0.5 ADR | long | close |
| CRWD bounce | 09:35 | gap down > 0.5 ADR, first bar closed up | long | close |
| ALAB prior-big fade | 09:35 | prior day open → close > 0.8 ADR; MA-down | both | close |
| ALAB weak-close buy | 09:35 | prior close in the bottom 20% of its range; MA-down | long | close |
| APP QQQ agree | 09:45 | APP and QQQ both up since the open | long | close |
| QBTS / RGTI / ASTS agree | 10:00 | gap follow (gap > 0.16 ADR, 09:30–10:00 same way) and the 20-day trend agree | both | 0.3 ADR stop on a 5-min close, else close |
| SNDK / CRWV gap follow | 10:00 | gap > 0.16 ADR, 09:30–10:00 the same way | both | 0.3 ADR stop, else close |
| MRNA catch-up | 10:30 | QQQ up since the open, MRNA down; MA-up | long | close |

No look-ahead: ADR, moving averages and the MA stage use prior days only; entry is the decision bar's close; stops are
checked on 5-min closes after entry; the book fills 09:35 first, then 09:45, 10:00, 10:30, ranking only on earlier
trades. The ideas are standard ones (gap fade, prior-day reversal, gap follow / momentum agree, buy weakness); APP's and
MRNA's rules are the weakest (each works only on its own ticker; MRNA's was 1 of 612 tried), SNDK / CRWV have < 2 years.

### 19.2 Execution

- **Shorts:** 368 of 1,565 book trades (+$15.5k). Alpaca (checked 2026-12-21) lists all 11 tickers shortable and easy
  to borrow. ~44 shorts (+$8.3k) are entered with the short-sale restriction on (price already ≥ 10% below the prior
  close, or the restriction carried from the day before): placeable, but only above the bid, so slower, worse fills.
- **Size:** $10k is small in all 12; the book needs $30k of buying power (margin for the shorts).
- **Exits at the close:** market-on-close (deadlines 15:50 NYSE / 15:55 Nasdaq); the backtest uses the last 5-min bar's
  close, which can differ slightly from the official close. Stops are 5-min-close stops, not resting stop orders.
- **Costs:** ALAB's 09:35 spreads exceed the 15 bps charged (12.4).

### 19.3 Two backtest problems, and the corrected book

1. **ALAB's two rules are often the same trade.** On 21 days both fire as a 09:35 long held to the close (after a big
   down day the close is usually weak too): the book held $20k of ALAB in 2 of its 3 slots. Merged into one trade.
2. **Stale prior session (the half-day bug of 12.3).** The lab drops half-days and sessions with missing bars, so on 31
   book trades (+$4.1k) the "prior day" is not the real previous session (wrong gap / prior-day move). APP's rule doesn't
   use the prior close (its flags are harmless). Signals on those days dropped for the other rules.

| Book | Total | Trades | Max drawdown | Months + | 1/3 acct from $10k |
| --- | --- | --- | --- | --- | --- |
| As reported | +$107.3k | 1,565 | −$3.6k | 57/84 | $296.7k |
| ALAB doubles merged | +$104.9k | 1,552 | −$3.6k | 57/84 | $275.7k |
| Stale signals dropped | +$102.8k | 1,545 | −$3.4k | 56/84 | $257.6k |
| **Both (corrected)** | **+$100.4k** | 1,532 | **−$3.4k** | 56/84 | $239.4k |

Corrected by year ($k): 2020 +3.3, 2021 +10.8, 2022 +6.5, 2023 +1.8, 2024 +13.9, 2025 +30.0, 2026 +34.2.
(`book_fixes.py`: a first estimate that drops the signals; 19.4 fixes the cause.)

### 19.4 The fix, in the lab and the book (2026-12-22)

Changes in `ticker_switch_lab.py` (the lab every rule is built on) and `pattern_persistence.py`:

- **Every session is cut at its real close** (`wave_strategy.session.session_close`: 13:00 on NYSE half-days). A third
  bug turned up here: on half-days the bars after 13:00 are after-hours trades, and some half-days reached 78 bars and
  were traded as full days with after-hours prices (QQQ 5, RGTI 4, MRNA 3, BE 1). Half-days now have ≤ 42 bars and are
  never traded.
- **Prior-session values come from a real-session daily series** (every session with bars, half-days included): prior
  close, ADR, MA20 / MA50 / MA stage, the 20-day efficiency ratio, and the prior-day open / high / low / close used by
  the prior-big fade and weak-close buy (with the ADR as known on that prior day). Trades still use only full 78-bar
  sessions.
- **Incomplete sessions** (under 90% of their bars, a data gap such as BE 2021-10-25 with 1 bar) stay in the daily
  series as blanks, so the next session has no prior close and is skipped rather than given a wrong one.
- **ALAB:** in `top3_book.py`, when the prior-big fade and the weak-close buy are the same trade (same 09:35 long to the
  close), the book holds it once.

Check (`check_pc.py`): the lab's prior close against the official previous close (Alpaca daily bars) on every traded
session of the 11 tickers: median difference 2–6 bps; the remaining > 0.5% cases (0–3 a ticker, ASTS 11 in thin 2021)
are the last 5-min trade vs the closing auction.

Each rule alone, 2020–26, before → after ($10k a trade): QBTS agree +7.7k → +8.0k, RGTI +9.3k → +7.9k, ASTS +4.9k →
+4.0k, BE gap fade +17.2k → +17.4k, ALAB prior-big fade +10.8k → +10.8k, ALAB weak-close +8.8k → +9.2k, CRWD bounce +6.3k
→ +5.3k, PLTR gap-down buy +9.7k → +9.3k, MRNA catch-up +11.6k → +12.1k, SNDK gap +12.4k → +12.5k, CRWV gap +4.0k → +3.8k,
APP +16.6k → +16.6k. All still positive.

**The fixed default book (`top3_book.py`, 12 rules, max 3 a day):**

| | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Fixed $10k ($k) | +3.8 | +9.9 | +6.9 | +2.2 | +13.2 | +31.7 | +34.7 | **+102.4** |
| Trades | 81 | 131 | 155 | 159 | 190 | 352 | 462 | 1,530 |

Max drawdown −$3.4k; 58 of 84 months positive; 65 capped days; no ticker held twice on a day. 1/3 of equity from $10k:
$255.9k (−11.8%); full equity −36.6%. By rule ($k / trades): BE +16.6 / 259, APP +14.3 / 439, ALAB prior-big +10.8 / 44,
MRNA +10.8 / 166, SNDK +10.0 / 129, PLTR +8.4 / 84, QBTS +8.2 / 62, RGTI +7.6 / 56, CRWD +5.3 / 66, CRWV +5.1 / 106,
ALAB weak-close +3.1 / 37, ASTS +2.2 / 82. Sections 12–18 show the book before this fix. The other 40 tickers' scan
pickles (section 16) were built before the fix and were not rerun.

## 20. The book against the wave strategy, and their daily correlation (`corr/wave_daily.py`, `corr/corr_check.py`)

Wave strategy = the prod monthly process of Finding 46 in `wave_risk_reward_strategy_ticker_params_tunning.md`
(switched ranking, top 5, fixed setups + gated drive short, overnight holds, $2k a trade, 10 slots = $20k, 5 bps),
rebuilt with `monthly_process_walk_forward` (2020–25 match Finding 46 to the dollar; 2026 to 12-18). Book = the
fixed book of 19.4 ($30k). Overnight wave trades are dated to the session they close in.

### 20.1 Returns side by side (fixed size, not compounded, before tax)

| Year | Wave: % of $20k (Finding 49, gated) | Book: % of $30k (as reported) |
| --- | --- | --- |
| 2020 | +7.3% | +15.9% |
| 2021 | +9.2% | +35.2% |
| 2022 | +36.2% | +21.8% |
| 2023 | +18.5% | +8.4% |
| 2024 | +44.8% | +49.5% |
| 2025 | +24.5% | +109.7% |
| 2026 | +56.3% | +117.2% |

The book's lead is mostly hindsight (its tickers and rules were picked on 2025–26); the wave plan re-picks tickers
monthly on a point-in-time universe and is out of sample in 2018, 2019, 2021 and 2024. In 2020–23 the two are about even.

### 20.2 Correlation

| | Daily | Days both traded | Weekly | Monthly |
| --- | --- | --- | --- | --- |
| Book vs wave | **+0.10** | +0.13 | +0.05 | +0.14 |
| Book vs wave intraday trades | +0.16 | +0.20 | | |
| Book vs wave overnight trades | −0.04 | −0.04 | | |
| Book vs QQQ day % | +0.18 | | | |
| Wave vs QQQ day % | +0.21 | | | |

By year −0.14 (2020) to +0.33 (2022) (first run, on the 19.3 estimate). On the wave's 20 worst days the book made
+$2.6k; on the book's 20 worst the wave made $0; on QQQ's 20 worst days both lost (book −$2.4k, wave −$2.9k) — the
shared market-crash risk.

### 20.3 Both together ($50k = book $30k + wave $20k, fixed size)

| | Total | Per year | Max drawdown | Daily Sharpe | Months + |
| --- | --- | --- | --- | --- | --- |
| Book ($30k) | +$102.4k | 49.6% | −$3.4k (−11.3%) | 2.22 | 58/84 |
| Wave ($20k, 1×, no gate) | +$31.1k | 22.6% | −$3.3k (−16.4%) | 1.26 | 49/84 |
| **Both ($50k)** | **+$133.5k** | **38.8%** | **−$4.3k (−8.6%)** | **2.45** | **62/84** |

The two hardly move together, so running both lowers the drawdown below either alone and adds positive months; the
return per dollar sits between the two. They share the market-crash days.

## 21. Leverage on the fixed book

The book holds nothing overnight, so leverage needs only intraday buying power (a margin account gives up to 4× intraday;
no overnight margin, no margin interest). "3×" = each trade the whole account: on the 163 days with 3 signals, 3× the
account is in the market 09:35 → close. Fixed book of 19.4, compounded from $10k, 2020-01-02 .. 2026-12-18.

| Sizing | End | Per year | Max drawdown | Worst day | After 40% tax: end | After tax: max drawdown* |
| --- | --- | --- | --- | --- | --- | --- |
| 1× (1/3 of the account a trade) | $256k | +59% | −11.8% | ≈ −10% | $93k | −28.7% |
| 2× (2/3 a trade) | $4.7M | +141% | −24.1% | ≈ −19% | $1.0M | −38.6% |
| 3× (whole account a trade) | $64.5M | +250% | −36.6% | −28.6% | $10.2M | −45.7% |

\*The after-tax drawdown counts each year-end tax payment as a fall in the account.

3× by year: 2020 +26%, 2021 +145%, 2022 +65%, 2023 +16%, 2024 +209%, 2025 +1,443%, 2026 +2,203%. Not compounded
(fixed $10k trades on a $10k account, 3× on 3-trade days): +1,024% (+$102.4k), max drawdown −21% of the peak (−17.7% in
2020).

- **One day can take over a quarter of the account at 3×:** 2020-07-15, both trades lost (−28.6%; the BE short alone −24.2%); next worst −15.8%.
- **The compounded figures are not reachable:** by 2025 a 3× trade is over $1M, more than ALAB, QBTS or RGTI take at
  09:35 at a 15 bps cost; results flatten once trades are large.
- **Hindsight is multiplied too.** A fast sell-off like Feb–Apr 2020 hits the buy-the-dip rules together.
- **Suggested:** 2× (−24% drawdown), or 3× with a cap on each trade's size (e.g. $50k–100k).

## 22. Sizing by the number of trades in the day, at the planned live settings (`sizing_live.py`)

The book as the engine would trade it: the config's fixed ranks, restricted shorts skipped, no stop check after 15:45, days
with missing bars kept. 1,502 trades on 965 days, 2020-01-02 .. 2026-12-22, $10k a slot on $30k, not compounded, after cost:
**+$96,059, max drawdown −10.1%** (+$102.4k at the study's looser settings of 19.4). Reports with 2026 by month:
`backtest_result/hgtp_sizing/1_idle_slot_live.md` and `2_three_trade_doubling_live.md`.

### 22.1 One-trade days barely pay

| Trades that day | Days | Trades | Win rate | $ a trade | Total |
| --- | --- | --- | --- | --- | --- |
| 1 | 575 | 575 | 51.7% | +$10 | +$5.7k |
| 2 | 243 | 486 | 54.7% | +$84 | +$40.7k |
| 3 | 147 | 441 | 58.3% | +$113 | +$49.6k |

One-trade days are 60% of the days and 6% of the P&L. APP is 265 of them at +$2 a trade; MRNA (85, +$54) and BE (95, +$44)
do better, ASTS alone lost (30, −$136). Not a filter: how many rules will fire is not known at entry.

### 22.2 The two ways to add money, and what they make

- **Idle slot (two-trade days):** the unused $10k is split over the trades still open once no other rule can fire: at 10:00
  when MRNA (the only rule after 10:00) is not in its MA-up stage, else at 10:30. Never over $30k in use.
- **Doubling (three-trade days):** when the third trade fires, $10k more in each trade still open. Up to $60k in use: 2×
  intraday margin on $30k, or $60k of capital.

Added money goes in at that bar's close, pays the same cost, leaves with the trade, and is not added to a restricted short.

| Version | Total | Change | Max drawdown (of $30k) | Worst day | Daily Sharpe* |
| --- | --- | --- | --- | --- | --- |
| Book | +$96.1k | | −10.1% | −$2.9k | 2.84 |
| **Idle slot** | **+$113.1k** | **+$17.1k** | −12.0% | −$3.2k | 2.93 |
| **Doubling** | **+$146.7k** | **+$50.7k** | −12.4% | −$2.9k | 2.92 |
| **Both** | **+$163.8k** | **+$67.7k** | −12.4% | −$3.2k | 3.05 |
| Second trade $20k, third still taken (up to $40k) | +$128.2k | +$32.1k | −16.0% | −$3.3k | 2.82 |
| Second trade $20k, third skipped (max $30k) | +$109.9k | +$13.9k | −16.4% | −$3.3k | 2.66 |
| Every trade doubled | +$192.1k | +$96.1k | −20.3% | −$5.7k | 2.84 |

\*Over days with a trade only, so higher than section 20's; compare within this table. Whole shares cost about 1% of each total.

| | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Book | +$4.2k | +$8.5k | +$6.4k | +$2.2k | +$15.4k | +$29.5k | +$29.8k |
| Idle slot | +$5.6k | +$9.9k | +$7.1k | +$3.3k | +$20.9k | +$32.0k | +$34.4k |
| Doubling | +$4.2k | +$9.8k | +$12.2k | +$0.5k | +$18.8k | +$53.1k | +$48.1k |
| Both | +$5.6k | +$11.2k | +$12.9k | +$1.6k | +$24.2k | +$55.6k | +$52.7k |
| Three-trade days | 0 | 5 | 4 | 4 | 11 | 45 | 78 |

### 22.3 What to do with them

- **Idle slot: worth building.** Better in all 7 years, +$70 a two-trade day (std err $17), at 10:00 and at 10:30 alike; 41% of
  the gain is from 2025–26. It is more money at work, not a better edge: the Sharpe hardly moves.
- **Doubling: paper trade it first.** +$345 a three-trade day (std err $71), but 83% of the gain is from 2025–26, the best 10
  days make 53% of it, and it hurt 2023. Its small drawdown may not last: the book's worst day (2020-07-15) had two trades.
- **A third trade at 10:30 is not worth doubling** (−$0.8k over 22 days); the gain comes from 09:35 (+$17.5k, 19 days), 09:45
  (+$6.2k, 13) and 10:00 (+$27.7k, 93).
- **Doubling the second trade is worse for its risk:** a deeper drawdown than the idle slot and, kept within $30k, less money.
- The engine can't add to an open trade yet. The rules were chosen on this data, so all of it carries the book's hindsight.

### 22.4 With a fourth slot (2026-12-26): the rules stay as they are

Asked: how do the idle slot and the doubling change with the fourth slot shared by SPCX, FTNT and MPC (section 22 of
[intra_day_stock_pattern_discovery_dec_2026.md](intra_day_stock_pattern_discovery_dec_2026.md)), and is there a better use of the free slot and the backup
cash? `sizing_four_slots.py`, 18 plans, to 2026-12-24, BE buys only, output `logs/stock_pattern_20261212/sizing_four_slots_out.txt`.

**Decision: don't change the idle-slot and doubling rules.** They count and add to the book's own trades only; the fourth slot's trade stays at $10k. No plan
improves the return for the risk: they move profit, drawdown and cash together.

| Plan | Peak cash | 2026 | Drawdown | Sharpe* | 2020–25 | Drawdown | Sharpe* |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Book, nothing added | $30k | +$33,094 | −$1,977 | 4.42 | +$65,509 | −$3,513 | 1.77 |
| Book, idle + doubling | $60k | +$57,137 | −$3,103 | 4.69 | +$107,560 | −$4,375 | 1.80 |
| 4 slots, nothing added | $40k | +$40,314 | −$1,692 | 4.97 | +$76,661 | −$3,829 | 1.83 |
| **4 slots, idle + doubling on the book's trades (kept)** | $70k | +$64,358 | −$2,941 | 5.07 | +$118,711 | −$4,667 | 1.84 |
| All trades count: 2 = idle $20k split, 3+ = doubled | $80k | +$71,093 | −$3,932 | 4.94 | +$144,252 | −$5,265 | 1.88 |
| Book's trades doubled on days with two or more | $70k | +$68,945 | −$3,932 | 5.04 | +$128,654 | −$4,667 | 1.86 |
| 2.5× on two-trade days, 2× on three | $70k | +$73,532 | −$4,924 | 4.96 | +$138,597 | −$5,258 | 1.86 |
| 3× on three-trade days | $100k | +$83,815 | −$3,759 | 4.92 | +$150,818 | −$6,390 | 1.76 |
| Every trade doubled | $80k | +$80,628 | −$3,385 | 4.97 | +$153,322 | −$7,658 | 1.83 |

\*Over all days, so lower than in 22.2.

What $10k added earned, by where it went:

| Added to | 2020–25 | 2026 |
| --- | --- | --- |
| Book trades, three book trades that day (slot empty / used) | +$114 / +$214 | +$60 / +$130 |
| Book trades, two book trades that day (slot empty / used) | +$81 / +$47 | +$39 / +$91 |
| The slot's trade, two book trades that day | +$19 | −$9 |
| One book trade and the slot's trade (book / slot) | +$13 / +$21 | +$28 / +$5 |

- **More signals mean more profit a trade but also more risk:** money added on days with two or three book trades earns more than a usual trade, yet the Sharpe
  does not move, so the count of signals is a reason to size up, not an edge of its own.
- **The fourth slot's trade is not a signal for the others** and should not count: counting it adds money on the weak one-plus-one days.
- Adding only to trades that are ahead: no consistent difference.
- With $70k of own cash, $17.5k a slot and no additions comes to about the same (+$70.5k in 2026, drawdown about −$3.0k; 2020–25 about −$6.7k). Additions
  only make sense if the backup is margin or cash used elsewhere.
- If the rules are ever changed, the candidate is doubling the book's trades on days with two or more. The 18 plans were compared on the years the rules
  were found on, and the engine still can't add to an open trade.

**Tested, not adopted: doubling on two or more trades** (four slots, against today's rule)

| | Today's rule | 2+ book trades | 2+ trades, the slot's counted and doubled too |
| --- | --- | --- | --- |
| 2026 | +$64,358 | +$68,945 | +$71,093 |
| Drawdown / worst day / Sharpe, 2026 | −$2,941 / −$1,510 / 5.07 | −$3,932 / −$1,662 / 5.04 | −$3,932 / −$1,662 / 4.94 |
| 2020–25 | +$118,711 | +$128,654 | +$144,252 |
| Drawdown / worst day / Sharpe, 2020–25 | −$4,667 / −$2,194 / 1.84 | −$4,667 / −$2,979 / 1.86 | −$5,265 / −$2,979 / 1.88 |
| Peak cash | $70k | $70k | $80k |

- It differs from today's rule only on days with two book trades: $10k more in each instead of the idle $10k split. Better in all 7 years, for a third more drawdown in
  2026; the money added beyond today's rule earned +$62–68 per $10k, against +$86–131 for today's additions.

**Tested, not adopted: doubling only on a fourth signal** (three book trades and a trade in the shared slot, which is known from 09:35)

| $10k added to each book trade earned | With a fourth signal | Slot empty | Gap as large by chance |
| --- | --- | --- | --- |
| 2020–25 | +$214 (40 days) | +$114 (19 days) | 19% |
| 2026 | +$130 (34 days) | +$62 (36 days) | 7% |
| All | +$175 (74 days) | +$80 (55 days) | 3% |

- As a rule it gives up +$6.2k in 2026 and +$6.5k over 2020–25: +$58,147 (Sharpe 5.11, drawdown −$2,325) and +$112,241 (1.79). Three-signal days pay too.
- Not proven: one of many comparisons on the same years, and on two-trade days a slot trade went with worse results in 2020–25 (+$47 against +$81) and better in
  2026 (+$91 against +$39). By the slot's ticker: FTNT +$181 (49 days), MPC +$216 (18), SPCX +$31 (7).
- Track three- and four-signal days apart in paper trading. If the gap holds, add more on four-signal days rather than nothing on the others.

## 23. IONQ: in place of QBTS, and rules of its own (`ionq_rules.py`, `intraday_capture.py`, `against_qqq.py`)

Asked because QBTS has closed under $10 since mid-November 2026, where the book skips it. Planned live settings of section 22,
$10k a trade, to 2026-12-23 (book +$96,359, drawdown −10.1%). IONQ was above $10 on parts of 2021–24 and all of 2025–26; its
daily returns since 2025 correlate 0.75 with QBTS and 0.80 with RGTI.

### 23.1 The book's rules unchanged on IONQ

| Rule | Trades | $ a trade | Total | 2026 |
| --- | --- | --- | --- | --- |
| **QBTS on its own rule** (gap + trend agree) | 62 | +$124 | +$7.7k | +$3.4k |
| The same rule on IONQ | 91 | +$28 | +$2.6k | +$1.1k |
| ALAB prior-big-day fade | 53 | +$90 | +$4.8k | +$1.4k |
| ALAB weak-close buy | 81 | +$38 | +$3.1k | +$0.8k |
| APP QQQ agree | 281 | +$27 | +$7.5k | −$6.0k |
| SNDK / CRWV gap follow | 196 | +$26 | +$5.1k | +$2.4k |
| BE gap fade | 106 | −$24 | −$2.6k | −$5.6k |
| MRNA catch-up | 61 | −$50 | −$3.1k | +$1.6k |
| CRWD bounce | 31 | −$56 | −$1.7k | −$1.7k |
| PLTR gap-down buy | 50 | −$76 | −$3.8k | −$3.5k |

IONQ for QBTS: book +$91.4k, drawdown −15.7%. Both on the same rule: +$96.1k, −15.4%. Neither: +$89.2k, −10.6%.
**QBTS stays.**

### 23.2 Looking for IONQ's own rule, 2026 first

- **2026 has no strong pattern.** Of 432 rules with 15+ trades, 48 were positive in both halves and none reached t = 2 (best 1.84).
  The 20 best made −$17 a trade before 2026 (all rules −$10): being good in 2026 said nothing about earlier years.
- **Its character changed:** following the 10:00 move made +$7.8k in 2025 and −$9.8k in 2026. The standard run's 2026 top 3 lost
  in every earlier year, and the walk-forward lost $6k–16k in 2026.
- **Lead 1, buy after a big down day:** prior open → close below −0.8 ADR, MA-down, buy 09:35, 0.3 ADR stop, else the close.

| | Trades | Win rate | $ a trade | Total |
| --- | --- | --- | --- | --- |
| 2026 | 16 | 50% | +$155 | +$2.5k |
| 2021–25 | 14 | 50% | +$351 | +$4.9k |

  Positive in all four years it traded (2022, 2024, 2025, 2026), with every cutoff from 0.5 to 1.0 ADR and every stop tried
  in both periods. The short side lost $2.5k before 2026 and is left out.
- **Lead 2, follow a gap up at 10:00 to the close:** +$81 a trade in 2026 (38), +$65 before (70), but losing 2021 and 2023, and
  it lowers the book to +$94.3k with a −14.8% drawdown. Dropped.

### 23.3 Lead 1 in the book

+$98.5k (+$2.2k), drawdown unchanged; 2025 −$0.9k, 2026 +$2.7k. **Slot conflicts are rare:** 7 of 30 signals fell on days that
already had three trades. IONQ pushed out 4 later trades (+$1.6k, IONQ +$1.7k on those days) and was skipped 3 times (+$3.6k
missed). A 0.6 ADR cutoff conflicts on 14 of 56 days.

| Sizing of section 22 | Without IONQ | With IONQ | Change |
| --- | --- | --- | --- |
| Plain book | +$96.4k | +$98.5k | +$2.2k |
| Idle slot on two-trade days | +$113.4k | +$113.3k | −$0.1k |
| Three-trade days doubled | +$147.0k | +$156.1k | +$9.1k |
| Both | +$164.1k | +$170.9k | +$6.8k |

On 11 of its 27 trading days IONQ turns a two-trade day into a three-trade day: it takes the money the idle slot would have
used, and gives the doubling more days (147 → 158). Three days (2026-02-06, 04-02, 11-06) make all of the doubling's gain.

**Status: paper only,** for 15–20 signals (about a year). 30 trades, picked after seeing both periods, are too few; with the
idle slot alone it adds nothing.

### 23.4 QBTS below $10

| QBTS's rule | Trades | Win rate | $ a trade | Total |
| --- | --- | --- | --- | --- |
| Last 6 months, prior close $10+ | 17 | 71% | +$153 | +$2.6k |
| Last 6 months, under $10 | 4 | 75% | +$251 | +$1.0k |
| 2023–26, under $10 | 35 | 51% | +$47 | +$1.7k |

It still made money, but on four trades. Allowing QBTS from $5 leaves the book at +$96.3k with a −12.4% drawdown. **The $10 limit
stays;** follow QBTS's $5–10 signals on paper (the price limit is one number for all tickers, so that needs a small change).

### 23.5 Overnight, intraday, and catching the intraday moves

Sums of daily log returns, before costs, every session (2026 to 12-23; compounded: overnight +9%, intraday −36%, total −30%):

| | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
| --- | --- | --- | --- | --- | --- | --- |
| Overnight | +125% | +9% | +40% | +55% | +43% | +8% |
| Intraday | −82% | −167% | +87% | +67% | −35% | −45% |

- **2026's fall was all intraday,** but not one-way: 45% of days up, 3.9% average open → close move, months from +55% (May) to
  −39% (July). After costs, buying every open lost $5.1k and holding every night lost $1.7k.
- **By the clock:** 09:30–10:00 moves 2.5% on average, every later half hour under 1.4%. 12:30–13:30 was the weakest (−33%), less
  than the ≈ 37% it costs to short it every day. One half hour does not predict the next (correlations −0.18 to +0.11).
- **A grid of 20,700 rules** (8 entry times, follow / fade, move size, QQQ, gap, MA stage, volume; 10 exits) finds nothing that
  carries: the top 20 of 2026 H1 fell from +$100 to +$1 a trade in H2; the top 20 of 2026 made −$31 before. The best t in 2026
  (3.62) is what random day signs give (median 3.69).
- **The most steady one:** at 10:00 IONQ is over 0.25 ADR from its open and QQQ is on the other side of its own open → follow IONQ
  for two hours, no stop. 66 rules of the grid were this steady (both halves of 2026, 4+ of 5 earlier years); random day signs
  give 56, and one as good as the best in 48% of runs.
- Its neighbours mostly hold (entry 09:45–10:15, size 0–0.35 ADR, 90–180 minutes), but held to the close it lost $0.7k in 2026, and
  from 10:30 it made nothing before 2026.

### 23.6 The two paper rules side by side

| | A. Buy after a big down day (23.2) | B. Follow IONQ against QQQ (23.5) |
| --- | --- | --- |
| Entry | 09:35, prior open → close below −0.8 ADR, MA-down | 10:00, moved over 0.25 ADR, QQQ the other way, both sides |
| Exit | 0.3 ADR stop, else the close | 12:00, no stop |
| 2026 | 16 trades, +$2.5k | 37 trades, +$2.7k |
| 2021–25 | 14 trades, +$4.9k | 90 trades, +$6.0k |
| $ a trade, win rate | +$246, 50% | +$68, 57% |
| Average win / loss | +$763 / −$270 | +$277 / −$214 |
| Worst trade, max drawdown | −$479, −$1.5k | −$744, −$1.7k |
| Best 3 trades' share of the profit | 72% | 29% |
| Years positive | 4 of the 4 it traded | 6 of 6 |
| The book's 11 other tickers, 2026 | +$106 a trade (101) | −$3 (433) |
| The same, before 2026 | −$5 (204) | −$7 (1,277) |

They shared 3 days. A is the better lead: more a trade, and in 2026 it also paid on QBTS, RGTI, ASTS, ALAB and CRWV, though not on
the others or before 2026, so it may belong to this year's market. B builds a sample faster. The luck test was run on B only.
**Both are paper only;** neither is in the book or its config. Buying IONQ on A's days is rare (16 in 2026), so judge each after
15–20 signals. B's book effect was not tested, and the engine has no rule type or timed exit for it yet.

## 24. The book against the wave and win-rate engines on deployed capital (2026-12-25)

Three backtests on one measure: 2020-01-02 to 2026-12-24 (the book to 12-18), fixed size, not compounded. **Return on
deployed** = P&L ÷ the most money open at once on a trading day, averaged over the days with trades. Book = the frozen
live-settings ledger (`backtest_result/hgtp_baseline/live_signals.csv`, 1,503 trades, $10k a trade, 3 slots). Wave = the
monthly plan's intraday trades, no overnight holds. Win-rate = the engine's current setup.

### 24.1 All three at 8 bps a round trip

| Year | Win-rate | Wave intraday | Book |
| --- | --- | --- | --- |
| 2020 | −44.8% | −29.4% | +32.3% |
| 2021 | −11.1% | +5.0% | +72.3% |
| 2022 | −19.3% | +14.3% | +62.1% |
| 2023 | +11.8% | +30.1% | +26.6% |
| 2024 | +7.9% | +4.1% | +117.5% |
| 2025 | +19.2% | +7.9% | +179.4% |
| 2026 | +31.9% | +74.1% | +156.4% |
| **Average a year** | **−0.5%** | **+17.3%** | **+97.1%** |
| Average of 2020–23 | −15.9% | +5.0% | +48.3% |
| Worst drop, % of deployed | −95% | −50% | −18% |
| Trades | 5,098 | 7,356 | 1,503 |
| Profit per dollar traded, before costs | 8 bps | 14 bps | 78 bps |

### 24.2 Average a year on deployed, by cost

| Round-trip cost | Win-rate | Wave intraday | Book |
| --- | --- | --- | --- |
| 5 bps | +8.3% | +25.6% | +101.2% |
| 8 bps | −0.5% | +17.3% | +97.1% |
| 10 bps | −6.4% | +11.7% | +94.3% |
| 15 bps (the book's own assumption) | not run | −2.2% | +87.4% |

The book at 15 bps: +$95.0k, $15,523 deployed on an average trading day, 965 days with trades. Win-rate was replayed at each
cost; for the other two the cost was changed on the same trades.

### 24.3 Reading it

- **Costs hardly matter to the book,** which makes few trades with a lot of profit in each. They decide the other two.
- **Its lead is flattered by hindsight, so don't expect +97% a year.** Tickers and rules were picked on data that includes
  2025–26, while wave re-picks its tickers each month from past data. QBTS, RGTI, ALAB, SNDK and CRWV have no trades in
  2020–23 and made 236 of 2026's 438 trades and $25.3k of its $29.8k (at 15 bps).
- **2020–23 is the more careful guide:** still ahead of the other two, but the hindsight applies there too.
- **Not proven live:** the first mock session is 2026-12-28. Telling the edge from luck takes about 580 trades, so the mock
  run checks that the engine works, not that it makes money.
- **Order of priority:** book, wave, win-rate.

Details: wave in [`wave_risk_reward_strategy_ticker_params_tunning.md`](wave_risk_reward_strategy_ticker_params_tunning.md),
Finding 53; win-rate in [`WIN_RATE_SELECTOR_BACKTEST.md`](../ticker_selection/WIN_RATE_SELECTOR_BACKTEST.md), section "Costs,
the current stop, and return on deployed capital". One-off scripts, not in the repo.

## 25. BE buys only (`be_check.py`, 2026-12-26)

**BE's default is now the buy side of its gap fade:** gap down > 0.5 ADR, buy the 09:35 close, sell the close. User's decision; `side`
is `long` in `monitor_configs/2026-12-22_hgtp.json`, rank unchanged at 0.67. Asked because BE lost $1,731 on 25 trades in the 13
weeks from Sep 28, the worst ticker in 7 of them. Live settings, $10k a trade, 15 bps, to 2026-12-23 (output
`logs/stock_pattern_20261212/be_check_out.txt`). **Sections 1–24 and the SPCX and ANT studies used BE both ways.**

### 25.1 Fading, or a losing stretch?

Unusually bad, but inside the rule's past range, so not proof that it broke:

- 1.5% of earlier runs of 25 trades were this bad (worst −$2,340); 25 drawn at random do it 8% of the time.
- The drop from the peak is −$2,656 (deepest before: −$3,026). The last 30 trades average −$33, above the old pause level (−$94).
- Big gaps still fill as often as in early 2026 (23% against 27%). But all of 2026 is weak: −$941 on 60 trades, 2025 made +$5,567.

### 25.2 The two sides

| | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total | $ a trade |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Buys (gap down) | +1,742 / 12 | +2,518 / 12 | +2,821 / 16 | −114 / 15 | +2,008 / 14 | +6,048 / 21 | +432 / 25 | **+$15,455 / 115** | +$134 |
| Shorts (gap up) | −3,163 / 6 | −58 / 20 | −441 / 15 | +1,923 / 21 | +2,488 / 17 | −481 / 22 | −1,373 / 35 | **−$1,105 / 136** | −$8 |

- The buys made money in 6 of 7 years, the shorts in 2. Six shorts in 2020 lost $3,163; without them the shorts made about +$2,100.
- The last 13 weeks: buys −$145 / 14 (36% won, 60% in 2020–25), shorts −$1,586 / 11. **The buys are not strong now either.**
- The gap-down buy also carried to other tickers (PLTR's rule, sections 14 and 16); the gap-up short did not (PLTR $0 on 113 trades, section 14.3).

### 25.3 The book

| Book, freed slots go to the next signal | 2020–25 | 2026 | 2020–26 | Max drawdown | Last 13 weeks |
| --- | --- | --- | --- | --- | --- |
| BE both ways (old) | +$65,193 | +$30,137 | +$95,330 (1,506) | −$3,042 (−10.1%) | +$8,859 |
| **BE buys only (new default)** | **+$65,509** | **+$33,094** | **+$98,603 (1,385)** | **−$3,513 (−11.7%)** | **+$11,758** |
| No BE | +$52,380 | +$34,099 | +$86,478 (1,295) | −$3,755 (−12.5%) | +$12,986 |

- **The gain is all 2026** (+$2,957); before that it is level. The drawdown is $471 deeper. The sides were split after seeing BE's losses, so
  read this as "the shorts add nothing", not as +$3,000 a year. Fewer trades and no BE borrow or short-sale limits are the sure part.
- Dropping BE looks best only lately; it would have cost $12,800 over 2020–25.
- With the sizings of section 22: idle slot +$111.6k → +$113.1k (drawdown −12.0% → −12.2%); three-trade days doubled +$146.0k →
  +$150.2k, but −12.4% → −16.0%.
- A rank of 1.34 (the buys' own average) would add $758, all in 2026: not used.
- **SPCX and ANT on the new book** barely change: SPCX +$2,664 since Jun 23 (was +$3,512: the trades it pushes out now made money), ANT +$4,535
  since Nov 24 (was +$4,259). Outputs `spcx_book_be_long_out.txt`, `ant_book_be_long_out.txt`.

### 25.4 Watching it

- **Pause BE** when its last 30 buys average below −$12 (the 5% level of section 12.6's method for the buys alone; now +$75) or the drawdown passes
  2× −$1,874. This replaces −$94, which was for both sides. BE now buys about 20 times a year, so 30 trades take over a year.
- **IONQ's study file** `ionq_book.json` keeps BE both ways, so section 23 can be rerun as written.
- **Shorts:** `be_check.py` keeps counting them on past bars. No engine logs them: a config takes one gap rule per ticker.
- **The mock engine reads its own config,** changed to buys only on 2026-12-26, before its first session. When `hgtp-additions` is merged, its copy of
  the config, `hgtp_report.py`'s limits for BE (made for both sides) and the tests that expect them need the same change.

## 26. DELL for CRWD (2026-12-26)

**The book is now 11 tickers and 13 rules: DELL's two rules replace CRWD's, and CRWD's rule moves to the shared fourth slot,** second in line behind SPCX. The idle-slot and
doubling rules (22.4) don't change. The study, by year and by plan: section 23 of
[intra_day_stock_pattern_discovery_dec_2026.md](intra_day_stock_pattern_discovery_dec_2026.md).

| 3 slots, fourth slot, idle and doubling | 2020–25 | 2026 | Drawdown 2026 | Worst day 2026 |
| --- | --- | --- | --- | --- |
| 12 rules with CRWD; SPCX > FTNT > MPC | +$118,711 | +$64,358 | −$2,941 | −$1,510 |
| **13 rules with DELL; SPCX > CRWD > FTNT > MPC** | **+$126,565** | **+$78,573** | −$3,084 | −$2,598 |

- **A bet on 2026:** DELL's gap buy made +$125 a trade in 2026 and +$4 over 2020–25. More profit comes with more money in the market, not a better return for the risk.
- **The mock engine keeps doubling only the trades that opened with the third one** (+$71,490 in 2026, worst day −$2,119); the table above doubles all three. At about equal risk
  the two make the same: section 23.5 of that doc.
- Config: `monitor_configs/2026-12-28_hgtp.json` on the branch `hgtp-additions`. The studies above keep the 12-rule book of `2026-12-22_hgtp.json`.

## 27. The current book by year, against the wave engine, with and without doubling (`book_by_year.py`, 2026-12-26)

**The book makes more per dollar at work than wave in every year except 2022, and doubling isn't where that comes from.** The book of section 26 with its fourth slot, $10k a
trade, after each ticker's cost, 2020-01-02 to 2026-12-24, not compounded. **Deployed** = the most money open at once on a day, averaged over the days with a trade, for both.
Wave = the monthly plan with overnight holds and the gated 2× drive long (Finding 49 of
[wave_risk_reward_strategy_ticker_params_tunning.md](wave_risk_reward_strategy_ticker_params_tunning.md)): $2k a slot, $20k, 5 bps, 2026 to Nov 25.

### 27.1 By year

| Year | Book, the mock's doubling | Deployed | Return | Wave | Deployed | Return |
| --- | --- | --- | --- | --- | --- | --- |
| 2020 | +$8,299 | $16,886 | +49.1% | +$1,452 | $10,838 | +13.4% |
| 2021 | +$11,212 | $18,743 | +59.8% | +$1,830 | $11,421 | +16.0% |
| 2022 | +$7,179 | $18,817 | +38.1% | +$7,237 | $12,783 | +56.6% |
| 2023 | +$7,233 | $20,000 | +36.2% | +$3,700 | $11,847 | +31.2% |
| 2024 | +$23,001 | $20,881 | +110.2% | +$8,959 | $11,696 | +76.6% |
| 2025 | +$54,197 | $31,028 | +174.7% | +$4,907 | $11,920 | +41.2% |
| 2026 | +$71,490 | $34,569 | +206.8% | +$11,259 | $13,195 | +85.3% |
| **Average a year** | **+$26,087** | **$22,989** | **+96.4%** | **+$5,621** | **$11,957** | **+45.8%** |

### 27.2 With and without doubling

| 2020–26 | The mock's doubling | Idle split only | Flat $10k a trade | Wave |
| --- | --- | --- | --- | --- |
| Total | +$182,611 | +$135,838 | +$128,610 | +$39,344 |
| Average a year | +$26,087 | +$19,405 | +$18,373 | +$5,621 |
| Return on deployed, a year | +96% | +84% | +89% | +46% |
| The same, 2020–24 | +59% | +54% | +55% | +39% |
| Most cash needed | $70k | $40k | $40k | $20k |
| Return on that cash, a year | +37% | +49% | +46% | +28% |
| Largest drawdown | −$4,681 | −$4,160 | −$3,885 | −$3,727 |
| Worst day | −$2,119 | −$1,672 | −$1,583 | not checked |
| Sharpe | 2.44 | 2.38 | 2.47 | not compared |

### 27.3 Reading it

- **Doubling adds size, not edge:** the Sharpe is the same without it. 86% of its extra $46,774 is from 2025–26, and it needs $30k more cash that is rarely used. The idle split
  adds about $7,200 in seven years.
- **2025–26 make 69% of the book's profit,** and its tickers and rules were picked with those years in view. Wave re-picks its tickers each month from past data. 2020–24 is the
  better guide (59% against 39%), though not free of hindsight either.
- **The measure matters:** on the most cash needed, wave leads the book with doubling over 2020–24 (23% a year against 16%), because the book rarely uses its $70k.
- **Costs differ:** wave pays 5 bps a round trip, the book mostly more. The drawdowns differ too: wave's is the largest within a year, the book's over the whole period.
- The +0.10 daily correlation with wave (section 20) is from the book before DELL and the fourth slot; not rerun.
- **Suggested, not decided:** run both, and start live money at a flat $10k a trade ($40k), with doubling only after live three-trade days have made money. The mock keeps doubling.

## 28. How much of this is hindsight? (2026-12-26)

**Most of it, as far as past data can tell.** The full study: [rule_selection_hindsight_dec_2026.md](rule_selection_hindsight_dec_2026.md).

- With six months of 2026 and the earlier years the search finds 6 of the 13 rules, and the rules it would have picked lost $18 a trade afterwards.
- Tickers and rules chosen blind on 2025-12-31 made +$571 in 2026 on five tickers, +$4,678 on 20.
- After an allowance for luck the 13 rules keep about $5 of their $60 a trade. ALAB's two rules, SNDK and QBTS hold up best; CRWV and ASTS fail.
- **No live money on the strength of these backtests.** This replaces the suggestion of section 27.3 to start live at a flat $10k a trade: first the frozen rules have to earn
  money in the mock and paper runs.
