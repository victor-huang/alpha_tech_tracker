# Win-Rate Selector — Trade Engine Backtest Results

Full-year replay of `op_momentum_trade_engine` using `--selector win-rate` with win-rate-signal
mode enabled. Results cover 2018–2026 (YTD). Run date: 2026-06-04.

---

> **Update 2026-12-25: the returns below have no trading costs and no stop.** With costs and the engine's current stop the
> strategy about breaks even at 8 bps a round trip and loses at 10: see
> [Costs, the current stop, and return on deployed capital](#costs-the-current-stop-and-return-on-deployed-capital-2026-12-25).

## Configuration

```bash
python -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine run \
  --tickers SNDK APP META SNOW SNPS SPOT MU LLY MRVL CRWD QCOM PLTR CHTR TSLA AVGO ARM AMD DDOG RDDT \
  --selector win-rate \
  --enable-regime-engine \
  --window M1 09:30 3 \
  --morning-split 100 \
  --bearish-reentry --bullish-reentry --reversal \
  --trailing-ma none --stop-pct 0 \
  --doubledown --doubledown-start 10 \
  --top 8 --capital 10000 \
  --mock-trade-execution \
  --feed sip \
  --replay-date YYYY-MM-DD
```

| Parameter | Value | Reason |
|---|---|---|
| `--selector win-rate` | win-rate | Activates win-rate pre-session ranking + win-rate-signal mode |
| `--window M1 09:30 3` | M1 only | 15-min opening range; collection window 9:40–9:50 |
| `--top 8` | 8 | Covers all signal-firing tickers on any given day (max observed: 7) |
| `--trailing-ma none` | none | Win-rate signals have hold-and-recover character; trailing MA cuts winners |
| `--stop-pct 0` | 0 | No hard stop; positions held to EOD |
| `--enable-regime-engine` | on | Blocks bearish signals in LONG regime and vice versa |
| Capital | $10,000 | Equal sizing across all entered positions |

Replay script: `run_replay_stock_m1_winrate.sh --year YYYY --no-stop`

---

## Why no stop-loss?

The win-rate signal fires when the close bar of the opening range crosses the OR midpoint with
above-average volume and at least one MA overlapping the OR range. These setups frequently dip
1–4% intraday before recovering to close positive. A stop-loss exits before the recovery.

**Stop-loss impact on May 2026:**

| Config | P&L | Return |
|---|---|---|
| top-2, default stops | −$61 | −0.6% |
| top-8, default stops | +$361 | +3.6% |
| top-8, no stop | +$1,658 | +16.6% |

Examples (May 2026): SNDK May 1 negative mid-day → **+6.97% EOD** · DDOG May 8 −0.95% at +15m → **+6.22% EOD** · APP May 7 −1.04% at +15m → **+6.37% EOD** · QCOM May 5 → **+10.36% EOD**

---

## Annual Summary

| Year | P&L | Return | Sharpe | QQQ | Alpha | Avg Trades/Wk | Days |
|---|---|---|---|---|---|---|---|
| 2018 | +$5,642 | +56.4% | 4.25 | −2.7% | +59.1% | 16.4 | 210 |
| 2019 | +$6,327 | +63.3% | 5.49 | +37.3% | +26.0% | 15.3 | 207 |
| 2020 | +$3,300 | +33.0% | 2.70 | +45.1% | −12.1% | 15.9 | 208 |
| 2021 | +$3,396 | +34.0% | 3.31 | +28.6% | +5.3% | 18.7 | 220 |
| 2022 | +$5,716 | +57.2% | 3.61 | −33.7% | +90.9% | 19.3 | 212 |
| 2023 | +$5,187 | +51.9% | 4.42 | +54.8% | −3.0% | 17.0 | 217 |
| 2024 | +$7,640 | +76.4% | 4.49 | +27.0% | +49.4% | 16.5 | 219 |
| 2025 | +$7,161 | +71.6% | 4.10 | +20.4% | +51.2% | 17.5 | 216 |
| 2026 YTD | +$3,337 | +33.4% | 4.07 | +21.4% | +12.0% | 19.0 | 98 |
| **Total** | **+$47,705** | **+477.1%** | — | — | — | 17.2 avg | 1,807 |

**9/9 winning years. Worst year: 2020 (+33.0%). Best year: 2024 (+76.4%).**

2020 was the only year where QQQ outperformed (+45.1% vs +33.0%) — COVID momentum favored broad
index recovery over intraday OR setups. 2022 was the strongest alpha year (+90.9%) — bear market
regime correctly blocked BULLISH signals while capturing short-side setups.

### Sharpe Ratio interpretation

Sharpe = `(mean daily return / std daily return) × √252`. It measures how much return is earned
per unit of daily volatility — higher is better.

| Range | Grade | Typical context |
|---|---|---|
| < 1 | Poor | Most buy-and-hold passive funds |
| 1 – 2 | Acceptable | Diversified equity portfolios |
| 2 – 3 | Good | Top-performing mutual funds |
| > 3 | Excellent | Professional hedge fund threshold |
| > 4 | Exceptional | Rare; quant strategies with tight risk control |

All nine years score **above 2.70**, with six of nine **above 4.0**. A Sharpe of 4–5 means the
strategy earns roughly 4–5× its own daily volatility as annualized return — indicating consistent,
low-drawdown gains rather than a handful of outsized wins. The 2020 dip to 2.70 reflects COVID
whipsaw (wider daily swings, lower mean return); 2019's 5.49 is the peak because returns were
steady with very few losing weeks.

---

## Daily & Weekly Drawdown / Gain by Year

| Year | Max Day Gain | Max Day Loss | Max Week Gain | Max Week Loss |
|---|---|---|---|---|
| 2018 | +$896 | −$153 | +$979 | −$118 |
| 2019 | +$488 | −$122 | +$615 | −$113 |
| 2020 | +$516 | −$193 | +$1,017 | −$296 |
| 2021 | +$458 | −$138 | +$480 | −$159 |
| 2022 | +$1,044 | −$184 | +$1,103 | −$298 |
| 2023 | +$670 | −$102 | +$676 | −$137 |
| 2024 | +$829 | −$333 | +$1,767 | −$322 |
| 2025 | +$952 | −$250 | +$960 | −$240 |
| 2026 YTD | +$973 | −$122 | +$847 | −$138 |

Notable days: 2025-04-09 +$1,214 (tariff pause) · 2024-11-04 week +$1,767 (post-election) · 2022-11-07 week +$1,103 (CPI reversal) · 2020 Jul 20 week +$1,017 (tech earnings surge)

---

## Monthly P&L by Year

All values in USD on $10,000 capital. `—` = no trading days.

| Month | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|-------|------|------|------|------|------|------|------|------|------|
| Jan | +$264 | +$1,044 | +$148 | +$578 | −$362 | +$713 | +$442 | +$489 | +$27 |
| Feb | −$116 | +$147 | +$239 | −$388 | +$238 | +$365 | +$260 | +$792 | +$628 |
| Mar | +$759 | +$462 | −$532 | +$869 | +$872 | +$296 | −$203 | +$65 | +$344 |
| Apr | +$1,248 | +$188 | +$73 | +$590 | +$632 | +$570 | +$709 | +$1,286 | +$675 |
| May | −$58 | +$125 | +$44 | +$108 | +$596 | +$436 | +$40 | −$41 | +$1,658 |
| Jun | +$718 | +$1,123 | +$1,110 | +$11 | +$163 | +$342 | +$413 | +$824 | +$5 |
| Jul | +$832 | +$328 | +$1,136 | +$276 | +$850 | +$290 | +$1,515 | +$789 | — |
| Aug | +$487 | +$280 | +$619 | +$101 | +$551 | +$25 | +$391 | +$571 | — |
| Sep | +$285 | +$1,044 | +$3 | −$32 | −$61 | +$458 | +$692 | +$593 | — |
| Oct | +$240 | +$506 | +$476 | +$449 | +$428 | +$672 | +$700 | +$894 | — |
| Nov | +$741 | +$843 | −$287 | +$393 | +$1,052 | +$854 | +$1,884 | +$334 | — |
| Dec | +$242 | +$235 | +$270 | +$441 | +$757 | +$168 | +$797 | +$567 | — |
| **Total** | **+$5,642** | **+$6,327** | **+$3,300** | **+$3,396** | **+$5,716** | **+$5,187** | **+$7,640** | **+$7,161** | **+$3,337** |
| **Ret%** | **+56.4%** | **+63.3%** | **+33.0%** | **+34.0%** | **+57.2%** | **+51.9%** | **+76.4%** | **+71.6%** | **+33.4%** |

---

## Weekly P&L Detail

### 2018
| Week of | P&L | Trades |
|---------|-----|--------|
| 2018-01-01 | +$63 | 17 |
| 2018-01-08 | +$168 | 12 |
| 2018-01-15 | −$15 | 12 |
| 2018-01-22 | +$55 | 15 |
| 2018-01-29 | −$63 | 19 |
| 2018-02-05 | +$40 | 28 |
| 2018-02-12 | −$7 | 19 |
| 2018-02-19 | −$98 | 11 |
| 2018-02-26 | −$23 | 21 |
| 2018-03-05 | +$280 | 24 |
| 2018-03-12 | +$364 | 18 |
| 2018-03-19 | +$180 | 19 |
| 2018-03-26 | −$37 | 23 |
| 2018-04-02 | **+$979** | 19 |
| 2018-04-09 | +$230 | 12 |
| 2018-04-16 | +$119 | 22 |
| 2018-04-23 | −$74 | 27 |
| 2018-04-30 | −$73 | 5 |
| 2018-05-07 | +$35 | 14 |
| 2018-05-14 | −$9 | 6 |
| 2018-05-21 | −$77 | 4 |
| 2018-05-28 | +$53 | 13 |
| 2018-06-04 | **−$118** | 19 |
| 2018-06-11 | +$265 | 29 |
| 2018-06-18 | +$625 | 25 |
| 2018-06-25 | −$47 | 23 |
| 2018-07-02 | +$366 | 14 |
| 2018-07-09 | +$156 | 10 |
| 2018-07-16 | +$150 | 29 |
| 2018-07-23 | +$93 | 20 |
| 2018-07-30 | +$76 | 22 |
| 2018-08-06 | +$72 | 17 |
| 2018-08-13 | +$342 | 19 |
| 2018-08-20 | +$66 | 20 |
| 2018-08-27 | −$2 | 21 |
| 2018-09-03 | −$19 | 10 |
| 2018-09-10 | +$32 | 7 |
| 2018-09-17 | +$197 | 9 |
| 2018-09-24 | +$74 | 14 |
| 2018-10-01 | −$9 | 5 |
| 2018-10-08 | +$72 | 13 |
| 2018-10-15 | −$50 | 9 |
| 2018-10-22 | +$216 | 10 |
| 2018-10-29 | +$121 | 16 |
| 2018-11-05 | +$12 | 22 |
| 2018-11-12 | +$11 | 16 |
| 2018-11-19 | +$610 | 17 |
| 2018-11-26 | −$1 | 30 |
| 2018-12-03 | +$90 | 6 |
| 2018-12-10 | +$120 | 13 |
| 2018-12-17 | +$48 | 19 |
| 2018-12-24 | −$16 | 10 |

### 2019
| Week of | P&L | Trades |
|---------|-----|--------|
| 2018-12-31 | +$481 | 7 |
| 2019-01-07 | +$312 | 11 |
| 2019-01-14 | +$48 | 13 |
| 2019-01-21 | +$64 | 12 |
| 2019-01-28 | +$121 | 14 |
| 2019-02-04 | −$57 | 16 |
| 2019-02-11 | +$73 | 22 |
| 2019-02-18 | +$88 | 15 |
| 2019-02-25 | +$139 | 21 |
| 2019-03-04 | −$29 | 19 |
| 2019-03-11 | +$165 | 17 |
| 2019-03-18 | +$10 | 16 |
| 2019-03-25 | +$237 | 14 |
| 2019-04-01 | +$77 | 16 |
| 2019-04-08 | +$83 | 20 |
| 2019-04-15 | +$27 | 11 |
| 2019-04-22 | +$3 | 31 |
| 2019-04-29 | +$43 | 19 |
| 2019-05-06 | −$42 | 13 |
| 2019-05-13 | +$183 | 7 |
| 2019-05-20 | −$4 | 5 |
| 2019-05-27 | −$56 | 7 |
| 2019-06-03 | **+$615** | 13 |
| 2019-06-10 | +$37 | 11 |
| 2019-06-17 | +$133 | 16 |
| 2019-06-24 | +$338 | 16 |
| 2019-07-01 | +$32 | 16 |
| 2019-07-08 | +$11 | 10 |
| 2019-07-15 | −$95 | 21 |
| 2019-07-22 | +$413 | 26 |
| 2019-07-29 | −$76 | 28 |
| 2019-08-05 | +$0 | 16 |
| 2019-08-12 | +$114 | 18 |
| 2019-08-19 | +$153 | 10 |
| 2019-08-26 | +$56 | 15 |
| 2019-09-02 | +$108 | 4 |
| 2019-09-09 | +$451 | 15 |
| 2019-09-16 | +$73 | 11 |
| 2019-09-23 | +$455 | 33 |
| 2019-09-30 | **−$113** | 13 |
| 2019-10-07 | −$38 | 6 |
| 2019-10-14 | +$138 | 6 |
| 2019-10-21 | +$516 | 20 |
| 2019-10-28 | +$105 | 18 |
| 2019-11-04 | +$514 | 24 |
| 2019-11-11 | −$89 | 17 |
| 2019-11-18 | +$310 | 28 |
| 2019-11-25 | −$36 | 17 |
| 2019-12-02 | +$89 | 14 |
| 2019-12-09 | +$77 | 12 |
| 2019-12-16 | +$34 | 9 |
| 2019-12-23 | +$36 | 13 |
| 2019-12-30 | −$1 | 9 |

### 2020
| Week of | P&L | Trades |
|---------|-----|--------|
| 2019-12-30 | +$87 | 4 |
| 2020-01-06 | +$91 | 28 |
| 2020-01-13 | −$114 | 24 |
| 2020-01-20 | +$116 | 8 |
| 2020-01-27 | −$31 | 9 |
| 2020-02-03 | +$360 | 12 |
| 2020-02-10 | +$82 | 18 |
| 2020-02-17 | −$52 | 15 |
| 2020-02-24 | −$151 | 19 |
| 2020-03-02 | −$45 | 14 |
| 2020-03-09 | **−$296** | 20 |
| 2020-03-16 | +$20 | 16 |
| 2020-03-23 | −$278 | 26 |
| 2020-03-30 | +$92 | 19 |
| 2020-04-06 | +$50 | 5 |
| 2020-04-13 | −$25 | 20 |
| 2020-04-20 | +$17 | 22 |
| 2020-04-27 | +$66 | 18 |
| 2020-05-04 | −$56 | 2 |
| 2020-05-11 | +$85 | 10 |
| 2020-05-18 | −$39 | 20 |
| 2020-05-25 | −$7 | 15 |
| 2020-06-01 | +$243 | 23 |
| 2020-06-08 | −$19 | 19 |
| 2020-06-15 | +$264 | 24 |
| 2020-06-22 | +$473 | 26 |
| 2020-06-29 | +$121 | 16 |
| 2020-07-06 | +$36 | 19 |
| 2020-07-13 | +$89 | 18 |
| 2020-07-20 | **+$1,017** | 18 |
| 2020-07-27 | +$22 | 26 |
| 2020-08-03 | +$579 | 14 |
| 2020-08-10 | +$6 | 34 |
| 2020-08-17 | −$20 | 15 |
| 2020-08-24 | +$29 | 24 |
| 2020-08-31 | +$15 | 11 |
| 2020-09-07 | −$9 | 10 |
| 2020-09-14 | +$30 | 8 |
| 2020-09-21 | −$29 | 20 |
| 2020-09-28 | +$19 | 6 |
| 2020-10-05 | +$17 | 1 |
| 2020-10-12 | +$62 | 5 |
| 2020-10-19 | +$107 | 6 |
| 2020-10-26 | +$292 | 11 |
| 2020-11-02 | +$13 | 9 |
| 2020-11-09 | +$42 | 18 |
| 2020-11-16 | −$112 | 25 |
| 2020-11-23 | −$191 | 18 |
| 2020-11-30 | +$19 | 12 |
| 2020-12-07 | −$11 | 14 |
| 2020-12-14 | +$10 | 15 |
| 2020-12-21 | −$68 | 19 |
| 2020-12-28 | +$280 | 15 |

### 2021
| Week of | P&L | Trades |
|---------|-----|--------|
| 2021-01-04 | +$89 | 17 |
| 2021-01-11 | +$226 | 6 |
| 2021-01-18 | +$295 | 8 |
| 2021-01-25 | −$31 | 7 |
| 2021-02-01 | −$153 | 18 |
| 2021-02-08 | +$7 | 23 |
| 2021-02-15 | −$116 | 14 |
| 2021-02-22 | −$126 | 24 |
| 2021-03-01 | +$47 | 18 |
| 2021-03-08 | −$26 | 33 |
| 2021-03-15 | +$203 | 23 |
| 2021-03-22 | **+$480** | 27 |
| 2021-03-29 | +$162 | 16 |
| 2021-04-05 | −$64 | 16 |
| 2021-04-12 | +$171 | 30 |
| 2021-04-19 | +$12 | 23 |
| 2021-04-26 | +$474 | 18 |
| 2021-05-03 | +$129 | 4 |
| 2021-05-10 | +$25 | 8 |
| 2021-05-17 | +$112 | 11 |
| 2021-05-24 | **−$159** | 16 |
| 2021-05-31 | −$29 | 27 |
| 2021-06-07 | +$104 | 22 |
| 2021-06-14 | −$43 | 27 |
| 2021-06-21 | −$76 | 20 |
| 2021-06-28 | +$88 | 19 |
| 2021-07-05 | +$331 | 17 |
| 2021-07-12 | −$9 | 28 |
| 2021-07-19 | +$3 | 16 |
| 2021-07-26 | −$84 | 30 |
| 2021-08-02 | +$156 | 28 |
| 2021-08-09 | −$55 | 33 |
| 2021-08-16 | +$24 | 27 |
| 2021-08-23 | +$5 | 19 |
| 2021-08-30 | −$12 | 23 |
| 2021-09-06 | +$48 | 14 |
| 2021-09-13 | −$38 | 22 |
| 2021-09-20 | +$33 | 8 |
| 2021-09-27 | −$110 | 17 |
| 2021-10-04 | +$52 | 9 |
| 2021-10-11 | +$386 | 10 |
| 2021-10-18 | −$7 | 23 |
| 2021-10-25 | +$35 | 20 |
| 2021-11-01 | +$155 | 23 |
| 2021-11-08 | +$115 | 10 |
| 2021-11-15 | −$36 | 26 |
| 2021-11-22 | +$89 | 18 |
| 2021-11-29 | +$374 | 21 |
| 2021-12-06 | +$27 | 9 |
| 2021-12-13 | +$60 | 20 |
| 2021-12-20 | −$12 | 7 |
| 2021-12-27 | +$60 | 21 |

### 2022
| Week of | P&L | Trades |
|---------|-----|--------|
| 2022-01-03 | −$176 | 18 |
| 2022-01-10 | −$26 | 15 |
| 2022-01-17 | −$127 | 14 |
| 2022-01-24 | −$40 | 12 |
| 2022-01-31 | +$43 | 19 |
| 2022-02-07 | +$234 | 31 |
| 2022-02-14 | −$137 | 27 |
| 2022-02-21 | +$136 | 22 |
| 2022-02-28 | +$91 | 24 |
| 2022-03-07 | +$362 | 25 |
| 2022-03-14 | +$596 | 19 |
| 2022-03-21 | −$121 | 32 |
| 2022-03-28 | −$76 | 23 |
| 2022-04-04 | +$321 | 35 |
| 2022-04-11 | +$362 | 15 |
| 2022-04-18 | +$120 | 25 |
| 2022-04-25 | −$183 | 30 |
| 2022-05-02 | +$33 | 10 |
| 2022-05-09 | +$408 | 17 |
| 2022-05-16 | −$193 | 12 |
| 2022-05-23 | +$348 | 17 |
| 2022-05-30 | −$10 | 8 |
| 2022-06-06 | +$25 | 13 |
| 2022-06-13 | +$99 | 13 |
| 2022-06-20 | +$78 | 22 |
| 2022-06-27 | −$4 | 24 |
| 2022-07-04 | +$483 | 22 |
| 2022-07-11 | +$386 | 29 |
| 2022-07-18 | −$61 | 20 |
| 2022-07-25 | +$17 | 23 |
| 2022-08-01 | +$171 | 25 |
| 2022-08-08 | +$138 | 17 |
| 2022-08-15 | +$145 | 28 |
| 2022-08-22 | −$46 | 26 |
| 2022-08-29 | +$78 | 23 |
| 2022-09-05 | +$24 | 16 |
| 2022-09-12 | −$43 | 7 |
| 2022-09-19 | +$70 | 17 |
| 2022-09-26 | −$46 | 10 |
| 2022-10-03 | +$57 | 13 |
| 2022-10-10 | −$12 | 12 |
| 2022-10-17 | +$294 | 12 |
| 2022-10-24 | +$273 | 17 |
| 2022-10-31 | **−$298** | 9 |
| 2022-11-07 | **+$1,103** | 21 |
| 2022-11-14 | +$247 | 15 |
| 2022-11-21 | −$122 | 17 |
| 2022-11-28 | −$47 | 17 |
| 2022-12-05 | +$637 | 31 |
| 2022-12-12 | +$58 | 6 |
| 2022-12-19 | +$68 | 32 |
| 2022-12-26 | −$19 | 17 |

### 2023
| Week of | P&L | Trades |
|---------|-----|--------|
| 2023-01-02 | −$10 | 4 |
| 2023-01-09 | +$14 | 12 |
| 2023-01-16 | +$188 | 12 |
| 2023-01-23 | +$487 | 10 |
| 2023-01-30 | +$65 | 15 |
| 2023-02-06 | −$48 | 19 |
| 2023-02-13 | +$144 | 20 |
| 2023-02-20 | +$90 | 16 |
| 2023-02-27 | +$135 | 21 |
| 2023-03-06 | +$53 | 24 |
| 2023-03-13 | +$233 | 25 |
| 2023-03-20 | −$50 | 21 |
| 2023-03-27 | +$73 | 18 |
| 2023-04-03 | +$427 | 12 |
| 2023-04-10 | +$1 | 20 |
| 2023-04-17 | −$26 | 22 |
| 2023-04-24 | +$168 | 18 |
| 2023-05-01 | +$217 | 14 |
| 2023-05-08 | −$20 | 8 |
| 2023-05-15 | +$139 | 21 |
| 2023-05-22 | +$203 | 12 |
| 2023-05-29 | **−$137** | 16 |
| 2023-06-05 | +$160 | 32 |
| 2023-06-12 | +$30 | 15 |
| 2023-06-19 | +$213 | 25 |
| 2023-06-26 | −$27 | 19 |
| 2023-07-03 | +$1 | 15 |
| 2023-07-10 | −$34 | 19 |
| 2023-07-17 | +$140 | 23 |
| 2023-07-24 | +$124 | 18 |
| 2023-07-31 | +$127 | 25 |
| 2023-08-07 | −$34 | 24 |
| 2023-08-14 | +$12 | 15 |
| 2023-08-21 | −$41 | 19 |
| 2023-08-28 | +$36 | 11 |
| 2023-09-04 | +$8 | 14 |
| 2023-09-11 | +$237 | 13 |
| 2023-09-18 | +$150 | 22 |
| 2023-09-25 | +$47 | 11 |
| 2023-10-02 | **+$676** | 14 |
| 2023-10-09 | +$29 | 10 |
| 2023-10-16 | −$25 | 10 |
| 2023-10-23 | −$14 | 12 |
| 2023-10-30 | +$297 | 17 |
| 2023-11-06 | +$274 | 23 |
| 2023-11-13 | +$95 | 18 |
| 2023-11-20 | +$33 | 23 |
| 2023-11-27 | +$152 | 18 |
| 2023-12-04 | +$13 | 12 |
| 2023-12-11 | +$2 | 12 |
| 2023-12-18 | −$2 | 14 |
| 2023-12-25 | +$164 | 20 |

### 2024
| Week of | P&L | Trades |
|---------|-----|--------|
| 2024-01-01 | −$13 | 6 |
| 2024-01-08 | +$451 | 13 |
| 2024-01-15 | +$15 | 7 |
| 2024-01-22 | −$3 | 5 |
| 2024-01-29 | +$428 | 16 |
| 2024-02-05 | +$139 | 14 |
| 2024-02-12 | **−$322** | 18 |
| 2024-02-19 | −$66 | 10 |
| 2024-02-26 | +$74 | 16 |
| 2024-03-04 | −$1 | 13 |
| 2024-03-11 | −$136 | 36 |
| 2024-03-18 | −$63 | 19 |
| 2024-03-25 | −$2 | 23 |
| 2024-04-01 | +$88 | 16 |
| 2024-04-08 | +$134 | 26 |
| 2024-04-15 | +$356 | 28 |
| 2024-04-22 | +$151 | 11 |
| 2024-04-29 | −$3 | 12 |
| 2024-05-06 | −$2 | 9 |
| 2024-05-13 | +$13 | 10 |
| 2024-05-20 | +$67 | 17 |
| 2024-05-27 | −$57 | 5 |
| 2024-06-03 | +$157 | 23 |
| 2024-06-10 | −$37 | 20 |
| 2024-06-17 | +$40 | 15 |
| 2024-06-24 | +$253 | 17 |
| 2024-07-01 | +$352 | 12 |
| 2024-07-08 | +$239 | 33 |
| 2024-07-15 | −$74 | 27 |
| 2024-07-22 | +$229 | 23 |
| 2024-07-29 | +$764 | 30 |
| 2024-08-05 | +$201 | 24 |
| 2024-08-12 | +$178 | 17 |
| 2024-08-19 | +$73 | 19 |
| 2024-08-26 | −$56 | 25 |
| 2024-09-02 | +$599 | 10 |
| 2024-09-09 | −$60 | 9 |
| 2024-09-16 | −$44 | 14 |
| 2024-09-23 | +$175 | 10 |
| 2024-09-30 | −$0 | 14 |
| 2024-10-07 | +$294 | 13 |
| 2024-10-14 | +$5 | 14 |
| 2024-10-21 | +$60 | 8 |
| 2024-10-28 | +$351 | 18 |
| 2024-11-04 | **+$1,767** | 19 |
| 2024-11-11 | +$223 | 23 |
| 2024-11-18 | −$35 | 29 |
| 2024-11-25 | −$58 | 16 |
| 2024-12-02 | +$206 | 13 |
| 2024-12-09 | +$415 | 13 |
| 2024-12-16 | +$96 | 12 |
| 2024-12-23 | +$59 | 15 |
| 2024-12-30 | +$21 | 11 |

### 2025
| Week of | P&L | Trades |
|---------|-----|--------|
| 2024-12-30 | +$103 | 8 |
| 2025-01-06 | **−$240** | 11 |
| 2025-01-13 | +$164 | 5 |
| 2025-01-20 | −$129 | 18 |
| 2025-01-27 | +$590 | 14 |
| 2025-02-03 | +$552 | 22 |
| 2025-02-10 | +$104 | 25 |
| 2025-02-17 | +$56 | 25 |
| 2025-02-24 | +$81 | 25 |
| 2025-03-03 | −$196 | 34 |
| 2025-03-10 | −$57 | 22 |
| 2025-03-17 | −$30 | 16 |
| 2025-03-24 | +$348 | 18 |
| 2025-03-31 | −$156 | 11 |
| 2025-04-07 | **+$960** | 20 |
| 2025-04-14 | +$73 | 11 |
| 2025-04-21 | +$378 | 5 |
| 2025-04-28 | −$137 | 15 |
| 2025-05-05 | −$61 | 8 |
| 2025-05-12 | +$100 | 11 |
| 2025-05-19 | +$73 | 5 |
| 2025-05-26 | +$15 | 6 |
| 2025-06-02 | +$292 | 15 |
| 2025-06-09 | +$177 | 20 |
| 2025-06-16 | +$67 | 17 |
| 2025-06-23 | +$283 | 19 |
| 2025-06-30 | +$118 | 26 |
| 2025-07-07 | +$228 | 21 |
| 2025-07-14 | +$138 | 28 |
| 2025-07-21 | −$8 | 26 |
| 2025-07-28 | +$299 | 13 |
| 2025-08-04 | +$455 | 14 |
| 2025-08-11 | −$104 | 21 |
| 2025-08-18 | +$85 | 23 |
| 2025-08-25 | +$153 | 30 |
| 2025-09-01 | +$85 | 13 |
| 2025-09-08 | +$136 | 12 |
| 2025-09-15 | +$61 | 12 |
| 2025-09-22 | +$342 | 29 |
| 2025-09-29 | +$328 | 13 |
| 2025-10-06 | +$38 | 13 |
| 2025-10-13 | +$123 | 6 |
| 2025-10-20 | +$333 | 8 |
| 2025-10-27 | +$42 | 13 |
| 2025-11-03 | −$73 | 23 |
| 2025-11-10 | +$118 | 29 |
| 2025-11-17 | −$154 | 26 |
| 2025-11-24 | +$443 | 12 |
| 2025-12-01 | −$23 | 20 |
| 2025-12-08 | +$171 | 31 |
| 2025-12-15 | +$399 | 30 |
| 2025-12-22 | +$25 | 17 |
| 2025-12-29 | −$5 | 13 |

### 2026 (YTD through Jun 3)
| Week of | P&L | Trades |
|---------|-----|--------|
| 2025-12-29 | +$17 | 2 |
| 2026-01-05 | −$22 | 18 |
| 2026-01-12 | −$105 | 20 |
| 2026-01-19 | +$247 | 13 |
| 2026-01-26 | −$110 | 19 |
| 2026-02-02 | +$40 | 32 |
| 2026-02-09 | +$160 | 25 |
| 2026-02-16 | +$278 | 24 |
| 2026-02-23 | +$150 | 24 |
| 2026-03-02 | −$46 | 28 |
| 2026-03-09 | +$350 | 20 |
| 2026-03-16 | +$59 | 22 |
| 2026-03-23 | +$43 | 22 |
| 2026-03-30 | +$199 | 22 |
| 2026-04-06 | +$106 | 16 |
| 2026-04-13 | +$406 | 17 |
| 2026-04-20 | −$81 | 22 |
| 2026-04-27 | **−$138** | 26 |
| 2026-05-04 | **+$847** | 13 |
| 2026-05-11 | +$378 | 8 |
| 2026-05-18 | +$436 | 14 |
| 2026-05-25 | +$120 | 13 |
| 2026-06-01 | +$5 | 16 |

---

## Screener vs Engine Return Explained

The `ma_open_range_momentum_screener` reports `Position Weighted Return%` — the true portfolio
return ceiling assuming equal capital per signal per day (average return within each day, then sum
across days).

**May 2026 waterfall:**

| Level | Return | Explanation |
|---|---|---|
| Screener raw Sum Ret% (deprecated) | +59.7% | Sum of all 64 signal %s — not a portfolio metric |
| Screener Position Weighted Return% | +18.4% | Equal capital per signal per day — true ceiling |
| Engine top-20, no-stop | +8.1% | All signals entered; includes low-quality setups that dilute returns |
| Engine top-8, no-stop | +12.3% | Win-rate filter concentrates capital — exceeds ceiling by removing losers |
| Engine top-8, default stops | +3.6% | Stop-loss exits before intraday recoveries |

The win-rate pre-selection **beats the theoretical ceiling** because it filters out the worst
setups (e.g. TSLA/ARM May 12: −2.69%/−3.17% EOD), concentrating capital in higher-quality picks.

---

## `--regime-hold` Comparison

When `--regime-hold` is active, the regime engine's monthly `hold_window` drives a **timed exit**
for each position (`entry_time + hold_window_minutes`) instead of holding to EOD. Hold windows are
set per month in the regime config: `+2h`, `+3h`, `+5h`, or `EOD`.

In bull/trending years where the regime assigns `EOD` for most months, the flag has no effect.
In volatile or bear years where shorter windows (`+2h`, `+3h`) dominate, it acts as a
profit-protection cut — closing before late-day reversals.

All runs below use the same baseline config (no-stop, original 19-ticker pool, top-8, $10k).

| Year | Baseline (no-stop) | With `--regime-hold` | Delta | Note |
|---|---|---|---|---|
| 2018 | +$5,642 (+56.4%) | +$5,247 (+52.5%) | −$395 (−3.9pp) | Bull year; `EOD` dominant — shorter windows cut winners early |
| 2019 | +$6,327 (+63.3%) | +$5,645 (+56.4%) | −$682 (−6.9pp) | Bull year; steady trend — regime hold windows cost more than they protect |
| 2020 | +$3,300 (+33.0%) | **+$4,049 (+40.5%)** | **+$749 (+7.5pp)** | COVID whipsaw; `+2h`/`+3h` windows protect against afternoon reversals |
| 2021 | +$3,396 (+34.0%) | **+$3,962 (+39.6%)** | **+$566 (+5.6pp)** | Choppy recovery year; shorter windows avoided late-day mean reversion |
| 2022 | +$5,716 (+57.2%) | **+$6,092 (+60.9%)** | **+$376 (+3.7pp)** | Bear market; short hold windows cut losers before late-day reversals |
| 2023 | +$5,187 (+51.9%) | **+$5,831 (+58.3%)** | **+$644 (+6.4pp)** | Banking crisis + Fed cycle; `+2h`/`+3h` in volatile months paid off |
| 2024 | +$7,640 (+76.4%) | **+$7,929 (+79.3%)** | **+$289 (+2.9pp)** | Mostly bullish; Aug yen-carry unwind + Oct chop gave hold windows some edge |
| 2025 | +$7,161 (+71.6%) | +$7,158 (+71.6%) | −$3 (~0) | Bull year; regime assigns `EOD` for most months — flag is a no-op |
| 2026 YTD | +$3,337 (+33.4%) | +$3,285 (+32.9%) | −$52 (−0.5pp) | Bull year; `EOD` dominant — marginal cost from occasional early exit |

### Monthly detail — 2018 with `--regime-hold`

| Month | P&L | Return |
|---|---|---|
| Jan | +$264 | +2.6% |
| Feb | −$116 | −1.2% |
| Mar | +$341 | +3.4% |
| Apr | +$1,248 | +12.5% |
| May | −$58 | −0.6% |
| Jun | +$718 | +7.2% |
| Jul | +$832 | +8.3% |
| Aug | +$363 | +3.6% |
| Sep | +$431 | +4.3% |
| Oct | +$240 | +2.4% |
| Nov | +$741 | +7.4% |
| Dec | +$242 | +2.4% |
| **Total** | **+$5,247** | **+52.5%** |

### Monthly detail — 2019 with `--regime-hold`

| Month | P&L | Return |
|---|---|---|
| Jan | +$1,044 | +10.4% |
| Feb | +$147 | +1.5% |
| Mar | +$437 | +4.4% |
| Apr | +$188 | +1.9% |
| May | +$125 | +1.3% |
| Jun | +$1,123 | +11.2% |
| Jul | +$328 | +3.3% |
| Aug | +$169 | +1.7% |
| Sep | +$480 | +4.8% |
| Oct | +$525 | +5.2% |
| Nov | +$843 | +8.4% |
| Dec | +$235 | +2.4% |
| **Total** | **+$5,645** | **+56.4%** |

### Monthly detail — 2020 with `--regime-hold`

| Month | P&L | Return |
|---|---|---|
| Jan | +$148 | +1.5% |
| Feb | +$239 | +2.4% |
| Mar | +$133 | +1.3% |
| Apr | +$73 | +0.7% |
| May | +$44 | +0.4% |
| Jun | +$1,110 | +11.1% |
| Jul | +$1,136 | +11.4% |
| Aug | +$541 | +5.4% |
| Sep | +$166 | +1.7% |
| Oct | +$476 | +4.8% |
| Nov | −$287 | −2.9% |
| Dec | +$270 | +2.7% |
| **Total** | **+$4,049** | **+40.5%** |

### Monthly detail — 2024 with `--regime-hold`

| Month | P&L | Return |
|---|---|---|
| Jan | +$442 | +4.4% |
| Feb | +$260 | +2.6% |
| Mar | +$249 | +2.5% |
| Apr | +$709 | +7.1% |
| May | +$40 | +0.4% |
| Jun | +$413 | +4.1% |
| Jul | +$1,515 | +15.2% |
| Aug | +$654 | +6.5% |
| Sep | +$266 | +2.7% |
| Oct | +$700 | +7.0% |
| Nov | +$1,884 | +18.8% |
| Dec | +$797 | +8.0% |
| **Total** | **+$7,929** | **+79.3%** |

### Monthly detail — 2023 with `--regime-hold`

| Month | P&L | Return |
|---|---|---|
| Jan | +$713 | +7.1% |
| Feb | +$365 | +3.6% |
| Mar | +$385 | +3.8% |
| Apr | +$570 | +5.7% |
| May | +$436 | +4.4% |
| Jun | +$342 | +3.4% |
| Jul | +$290 | +2.9% |
| Aug | +$280 | +2.8% |
| Sep | +$759 | +7.6% |
| Oct | +$672 | +6.7% |
| Nov | +$854 | +8.5% |
| Dec | +$168 | +1.7% |
| **Total** | **+$5,831** | **+58.3%** |

### Monthly detail — 2021 with `--regime-hold`

| Month | P&L | Return |
|---|---|---|
| Jan | +$578 | +5.8% |
| Feb | −$388 | −3.9% |
| Mar | +$707 | +7.1% |
| Apr | +$590 | +5.9% |
| May | +$108 | +1.1% |
| Jun | +$11 | +0.1% |
| Jul | +$276 | +2.8% |
| Aug | +$350 | +3.5% |
| Sep | +$568 | +5.7% |
| Oct | +$449 | +4.5% |
| Nov | +$271 | +2.7% |
| Dec | +$441 | +4.4% |
| **Total** | **+$3,962** | **+39.6%** |

### Monthly detail — 2022 with `--regime-hold`

| Month | P&L | Return |
|---|---|---|
| Jan | −$362 | −3.6% |
| Feb | +$238 | +2.4% |
| Mar | +$748 | +7.5% |
| Apr | +$632 | +6.3% |
| May | +$596 | +6.0% |
| Jun | +$163 | +1.6% |
| Jul | +$850 | +8.5% |
| Aug | +$543 | +5.4% |
| Sep | +$445 | +4.5% |
| Oct | +$428 | +4.3% |
| Nov | +$1,052 | +10.5% |
| Dec | +$757 | +7.6% |
| **Total** | **+$6,092** | **+60.9%** |

**Pattern across all 9 years:** `--regime-hold` is adaptive — it only changes behavior when the
regime engine assigns shorter windows (`+2h`/`+3h`). In pure bull/trending years (2018, 2019,
2025, 2026) where `EOD` dominates, it costs −0.5pp to −6.9pp by cutting winners. In volatile,
choppy, or bear years (2020, 2021, 2022, 2023, 2024) it gains +2.9pp to +7.5pp by protecting
against late-day reversals. Net 9-year impact: **+$1,503** across all years combined.

**When to use `--regime-hold`:** Recommended for live trading when the regime engine assigns
mixed/short windows (i.e., the current month is CAUTION or NO_POSITION with `+2h`/`+3h`). In
sustained bull regimes with `EOD` across all months it is a marginal cost, but the downside is
small (≤−6.9pp in the worst case). Enable it by default and monitor regime assignments.

Replay script: `run_replay_stock_m1_winrate.sh --year YYYY --regime-hold`

---

## Costs, the current stop, and return on deployed capital (2026-12-25)

A replay of every session from 2020-01-02 to 2026-12-24 (1,755) with the engine's current setup: the 19-ticker list picked in
June 2026, the current stop, a fixed amount per signal, SIP bars, simulated fills. Not compounded.
**Return on deployed** = the year's P&L ÷ the most money open at once on a trading day, averaged over the days with trades.

| Year | 10 bps a round trip | 8 bps | 5 bps | Trades |
|---|---|---|---|---|
| 2020 | −50.4% | −44.8% | −36.4% | 637 |
| 2021 | −17.6% | −11.1% | −1.5% | 802 |
| 2022 | −25.2% | −19.3% | −10.4% | 804 |
| 2023 | +5.7% | +11.8% | +20.9% | 717 |
| 2024 | +1.8% | +7.9% | +17.1% | 700 |
| 2025 | +13.5% | +19.2% | +27.9% | 734 |
| 2026 to 12-24 | +26.6% | +31.9% | +40.2% | 704 |
| **Total** | **−45.0%** | **−3.8%** | **+58.4%** | 5,098 |
| **Average a year** | **−6.4%** | **−0.5%** | **+8.3%** | |
| Worst drop, % of deployed | −121% | −95% | −69% | |

- **The edge is about 8 bps per dollar traded before costs,** so break-even is a round-trip cost of about 7.8 bps.
- **The earlier +33% to +76% a year does not describe the current engine.** It had no costs, no stop, another ticker list and
  the whole capital split over each day's signals. Without costs, the current setup still falls far short of it. How much the
  stop, the list and the sizing each explain has not been measured.
- **The recent years are flattered:** the ticker list was picked in June 2026. July to December 2026 lost at all three costs.
- **Several tickers were not listed in the early years,** so those years trade a shorter list.
- **Next test:** the same replay without the stop, costs included.

Method: `op_momentum_trade_engine run --replay-date` for each session, `--slippage-bps` 5, 4 and 2.5 a side, bars held in
memory. At 5 a side, 238 of 238 days of 2026 match an earlier replay to the cent. One-off scripts, not in the repo.
Daily P&L and deployed capital at each cost:
[`backtest_result/win_rate_selector_costs/`](../../backtest_result/win_rate_selector_costs/README.md).
Comparison with the wave engine and the high-growth patterns:
[`ten_ticker_intraday_rules_dec_2026.md`, section 24](../findings/ten_ticker_intraday_rules_dec_2026.md).

---

## Log Directories

| Config | Log path |
|---|---|
| top-8, no-stop (primary) | `logs/replay_YYYY_stock_m1_winrate_nostop/` |
| top-8, no-stop + regime-hold | `logs/replay_YYYY_stock_m1_winrate_regimehold/` |
| top-8, default stops | `logs/replay_YYYY_stock_m1_winrate/` |

Replay script: `run_replay_stock_m1_winrate.sh --year YYYY [--no-stop] [--regime-hold]`
