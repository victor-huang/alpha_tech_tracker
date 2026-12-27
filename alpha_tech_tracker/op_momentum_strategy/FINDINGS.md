# Backtest Findings

> Side studies live under `research/`. See
> [`research/experiments/OR_WINRATE_STRATEGY_STUDY.md`](research/experiments/OR_WINRATE_STRATEGY_STUDY.md)
> for the 2019–2026 OR-direction + trailing-win-rate stock study (marginal after costs;
> the QQQ prior-close regime gate on longs is the finding most likely to transfer here).
>
> **The three intraday engines compared (2026-12-25),** average a year on deployed capital, 2020–2026, 8 bps a round trip:
> high-growth patterns +97% (flattered by hindsight; 2020–23 +48%), wave intraday +17% (2020–25 only +6%), win-rate −0.5%.
> The win-rate selector's June returns had no costs and no stop.
> [`ten_ticker_intraday_rules_dec_2026.md`](research/findings/ten_ticker_intraday_rules_dec_2026.md), section 24.
>
> See [`research/findings/WAVE_RISK_REWARD_FINDINGS.md`](research/findings/WAVE_RISK_REWARD_FINDINGS.md)
> for the wave-count / consolidation-box signal study behind `analysis_scripts/wave_risk_reward.py`
> (no reliable edge yet; box breakouts don't predict direction, wide-box fades are
> regime-dependent, the 5-min MA-stack regime switch helps, stop-and-reverse and the
> opening-range bias hurt), and
> [`research/findings/wave_risk_reward_strategy_ticker_params_tunning.md`](research/findings/wave_risk_reward_strategy_ticker_params_tunning.md)
> for its full-year 2026 SNDK vs META results and META parameter tuning (ticker-specific;
> 3-month tuning does not hold out of sample).
>
> See [`research/findings/op_engine_search_2020_2026.md`](research/findings/op_engine_search_2020_2026.md)
> for the 2020–2026 search over the OR engine's configurations (~1,900 backtests, 5 bps): the stock
> strategy loses after cost; the only strong result, 29 leveraged ETFs at 09:30 / 6 bars with the
> QQQ MA8 regime filter (+$74k on $15k), comes almost entirely from shorting inverse ETFs that
> Alpaca can't short (≈ +$2k without them). Root cause: BULLISH and BEARISH entry rules are not mirror images.
>
> See [`research/findings/single_stock_pattern_following_2020_2026.md`](research/findings/single_stock_pattern_following_2020_2026.md)
> for the per-stock pattern refit study (12 intraday wave / OR patterns, 177 stocks, weekly walk-forward): a stock's
> recent results on a pattern do not predict its next 1–120 sessions (rank correlation ≈ 0), the fitted strategy loses
> −5 to −14 bps a trade after cost, so there is no "trade X days until the edge dies" window. One lead: trend-continuation
> longs on high-volatility days, mostly drift in a survivorship-biased list.
>
> See [`research/findings/ten_ticker_intraday_rules_dec_2026.md`](research/findings/ten_ticker_intraday_rules_dec_2026.md)
> for the per-ticker intraday rule study on 10 fixed big movers (picked on Oct–Dec 2025 moves; one ticker at a time, rules
> chosen on the ticker's 2026 by a fixed procedure and tested on its own earlier years, $10k a trade, cost ≥ one tick + 5 bps).
> QBTS, RGTI, ASTS: each ticker's own 2026 picks and the yearly walk-forward lose or break even; the 10:00 gap + trend agree
> rule shaped on QBTS made money on RGTI 2025–26 and ASTS 2024–26 (lost ASTS 2021–22). Sessions below $10 are skipped.
> Stage and monthly re-picking schemes (section 5–6): the ASTS-best MA-stage scheme made ≈ $0 across ASTS, QBTS, RGTI;
> dropped. The agree rule was positive on all three (+$4.9k / +$7.7k / +$9.3k).
> BE (section 8): the frozen momentum rules lost; BE's rule is gap fade at 09:35 (+$17.2k 2020–26, 6 of 7 years);
> buys only since 2026-12-26 (section 25: buys +$15.5k, shorts −$1.1k).
> Top-2 ticker book (section 9): monthly re-picking of the best recent rules lost (−$5.6k to −$18.1k); each ticker's own
> rule, top 2 by last 12 months, +$23.2k 2020–26 (partly hindsight).
> ALAB (section 10): standard run lost; default = prior-big-day fade on MA-down days (+$10.8k / 46 trades 2024–26,
> positive unchanged on the other four tickers, mostly 2026); with the weak-close buy added (each its own $10k trade)
> +$19.6k / 103 trades. Buying a weak prior close was positive on all five tickers.
> CRWD (section 11): standard run lost; default = buy a gap down whose first bar closes up (+$6.3k / 66 trades 2020–26,
> 6 of 7 years); a 200-day trend filter did not help the long rules.
> No switching method worked: rules' recent P&L, stages, steadiness or the stock's recent character.
> Top-3 book over the seven rules (section 12): +$64.2k fixed $10k 2020–26; audit found no look-ahead, a stale prior
> close after half-days and wide 09:35 ALAB spreads (corrected ≈ +$61k); mostly hindsight; per-rule pause thresholds.
> SPOT (section 13): no edge, left out. PLTR (section 14): default = gap-down buy (+$9.7k / 89 trades, 6 of 7 years); the
> book with it is 8 rules, +$73.8k fixed, drawdown −$4.2k. Trend days (section 15): not predictable before the open from
> the daily chart or indicators; a wide, heavy first 30 minutes flags size, not a tradeable direction.
> 2026 S&P / Nasdaq-100 top performers (section 16): 41 more tickers, no per-ticker rule held out of sample; the cross-ticker
> gap-down buy failed on a point-in-time universe (+$5 a trade, −$121k drawdown, P&L = a few market-wide days), so the
> book's gap-down buys carry market-crash risk.
> SNDK, CRWV, MRNA, APP (section 17): SNDK / CRWV 10:00 gap follow and APP 09:45 QQQ agree long rebuilt from the
> pattern-discovery doc; APP's rule fails on 50 other tickers (kept as APP-specific); MRNA default = 10:30 QQQ catch-up on
> MA-up days (+$64 a trade, 6 of 7 years). 12-rule book (section 18): +$107.3k fixed $10k 2020–26, drawdown −$3.6k,
> 57/84 months positive, every rule positive; mostly hindsight (2025–26 = 63%).
> Rule review (section 19): no look-ahead, all tradable; fixed in the lab (prior session from a real daily series,
> sessions cut at the real close: half-days had been traded on after-hours bars) and ALAB's double trade → book
> +$102.4k, drawdown −$3.4k. Vs the wave strategy (section 20): daily correlation +0.10; both on $50k +$133k, drawdown
> −8.6%, Sharpe 2.45.
> Leverage (section 21): 3× (whole account a trade, intraday only) $10k → $64.5M, −36.6% drawdown, worst day −28.6%;
> 2× −24.1%; not tradable at the compounded sizes.
>
> See [`research/findings/adr_leader_orb_day_trading_dec_2026.md`](research/findings/adr_leader_orb_day_trading_dec_2026.md)
> for the Dec 2026 no-hindsight day-trading search on leaders: top performers / momentum leaders have no intraday edge;
> the edge is the stock's daily range. Monthly top-15 by ADR% (point-in-time universe), trade only a narrow first 5-min bar
> (≤ 0.2 ADR) breaking out on its colour side, stop at the other side, MOC exit: +$79k at $10k a trade 2017–2026 after real
> quoted-spread costs, 9/10 years positive, 2025 +$9.2k, 2026 +$7.2k; walk-forward 7/8 years positive.
>
> See [`research/findings/intra_day_stock_pattern_discovery_dec_2026.md`](research/findings/intra_day_stock_pattern_discovery_dec_2026.md)
> for the Dec 2026 follow-ups: `ticker_lifecycle.py` phases don't predict win-rate engine P&L (and its top 8 matches the
> engine's picks only 62%); win-rate ≥ 70%, low-win-rate shorts and open-to-close longs on the 19-ticker pool don't hold
> after cost; on SNDK / MRNA / SPOT / CRWV / AMD most big intraday waves start in the first 30 min and only the 09:35 drive
> catches them (SNDK and CRWV: +$20.2k in 2026, +$5.7k in 2025 on $10k each); failed-drive fallbacks lose; skipping days
> within 0.85 ADR of the daily MA20 helps MRNA / SPOT / AMD but not SNDK / CRWV; switching filters by recent results doesn't work.
> About 60% of sessions are range days where opening trades lose; following the 09:30–10:00 direction at 10:00 only when
> 30-min volume is above its 20-session average and the gap is the same way made +$71 / +$89 / +$34 a trade (26H1 / 26H2 / 2025),
> positive in all three periods on SNDK, CRWV and AMD. Follow-ups (sections 10–13): the rules fail on META / APP / LLY / PLTR /
> COIN and in 2020–2024 (drive −$63k), re-tuning by time or daily regime loses 2020–2026, the SNDK / CRWV 09:35 drive went flat
> Oct–Dec 2026, but the 10:00 gap follow on SNDK + CRWV made +$18.2k since 2025 (19 of 22 months), best when the first 30 min
> move > 0.4 ADR on heavy volume with the stock and QQQ on the trade's side of MA50 (section 13 playbook).
> Combined (section 14): one slot that drives at 09:35 and hands over to the 10:00 signal made +$31.4k vs drive +$25.0k
> and gap follow +$18.2k, better every period (mostly SNDK); both as separate $10k trades +$43.2k.
> Edge check 12-18: no decay; 2026 Q4 drive −$3 a day, gap follow +$155 (best quarter); no change significant (|t| < 1.5).
> Chart of the plans' positive / flat / negative periods on SNDK and CRWV daily candles:
> [charts/sndk_crwv_pnl_periods_2025_2026.html](../../charts/sndk_crwv_pnl_periods_2025_2026.html).
> Vs buy and hold: SNDK holding +$131.5k (+1,315%, −67% from peak) beats the plans (+$21–30k); CRWV holding +$2.3k loses to
> every plan (two trades +$13.2k); in 26H2 holding lost on both while the handover made +$11.1k.
> MRNA 2026 (section 15): no intraday pattern before / after its +84% gap (2026-08-19) or in 2-week blocks (walk-forward
> −$2.9k vs hindsight +$11.3k); buy the open, sell the close made +81% after the gap (all by Oct 30) but lost in 2020 / 2023 /
> 2024 / 2025; entries, stops and earlier exits don't improve it; gap-up days only held up on MRNA (6 of 8 periods) but
> not on SNDK / CRWV, so MRNA-specific. LLY has no intraday edge.
> APP (section 16): its own patterns, the 15-min opening range, the M1 rule and a walk-forward model (AUC 0.506) have no
> edge; trading APP at 10:00 the way QQQ moved since the open made +131% (2022–2026, long side +140%, shorts −8%), and
> "09:45 APP and QQQ agree, else 10:00 QQQ's way" made +103% in 2026 (APP −33%), picked after seeing results.
> Both legs lose on 50+ other tickers, so APP-only; the 09:45 long is kept in the ten-ticker book.
> SPCX (section 17, listed 2026-06-12): default = red day + gap up, buy 09:35, sell 12:00: +$3.2k on 32 trades (+$100 a trade after
> 15 bps, both halves positive), paper only: none of ~3,500 rules beat luck and it loses −$12 a trade on 52 other tickers.
> Quiet-day and small-candle QQQ fades are logged; the 5-min MA200 adds nothing.
> In the 12-rule ten-ticker book it would have lifted Jun 23 – Dec 23 from +52.0% to +63.7% on $30k, drawdown no deeper; hindsight, so not added.
> ANT (section 18, listed 2026-11-19): default = buy 09:35, sell the close, every session: +$5.7k on 20 trades (80% won, 15 bps), paper only:
> five weeks of a rising stock; stops and filters make it worse, and it loses −$11 a trade on 53 other tickers and −$706 a month on 18 other listings.
> In the ten-ticker book it would have added +$4.3k in those 20 sessions (hindsight) but takes a slot every day; no live money until ANT has consolidated.
> VLO (section 19): +124.5% in 2026 (open to close +62%, overnight +39%, ADR 3.55%) but no intraday rule: recent rules lose earlier in the year,
> switching at the daily MA20 / MA50 does no better than random dates, and the best fifth of January – June rules averaged −$12 a trade after.
> MPC (section 20): +125.2% in 2026, moves with VLO (correlation 0.89), and picking or switching rules fails the same way. One rule for paper: yesterday closed
> below its MA8 and today gaps down, buy 09:35, sell 14:00: +$49 a trade in 2026, +$22 over 2020–25 after 5 bps, luck not excluded. Measured cost 5–8 bps, not 15.
> FTNT (section 21): +154.7% in 2026, almost all of it open to close (+134.6%). Default, on paper: opens over 0.25 ADR below yesterday's close, buy 09:35,
> sell the close: +$77 a trade in 2026 after 8 bps, +$26 over 2020–25, +$14 over 2016–19, 8 of 11 years up; cutoffs from 0.15 to 0.5 all work; FTNT-only.
> In the ten-ticker book FTNT and MPC push out better 10:00 trades (FTNT −$183, MPC +$683 in 2026 sharing 3 slots; +$3,549 / +$2,040 on a 4th slot). FTNT bought
> after 10:30 below its MA20 fits in free slots (+$1,703 in 2026, up every year 2020–26, down over 2016–19): second paper rule.
> One extra slot shared by SPCX, FTNT and MPC (section 22): +$7,221 on 105 trades in 2026, +$11,152 over 2020–25 (FTNT and MPC), up every year, book drawdown
> no deeper in 2026; paper as one unit, decide after Feb 9 2027.
> Idle slot and doubling with that fourth slot (ten-ticker doc, 22.4): 18 plans, none improves the return for the risk; the rules stay on the book's own trades.
> Three book trades with a trade in the shared slot too earned twice as much per added dollar (+$175 against +$80 per $10k, 74 and 55 days): track it on paper, not a rule.
> DELL (section 23): +193.4% in 2026. Gap over 0.25 ADR either way + first bar up, buy 09:35, sell 14:00: +$125 a trade in 2026 but +$4 over 2020–25; and a 10:00 short
> after a strong close (+$80 / +$12). Adopted 2026-12-26 in place of CRWD in the ten-ticker book, CRWD to the fourth slot (SPCX > CRWD > FTNT > MPC): four slots without
> additions +$48,366 in 2026 against +$40,314, +$80,244 against +$76,661 over 2020–25; with idle money and doubling +$78,573 against +$64,358, worst day −$2,598.
>
> See [`research/findings/drive_daily_wave_setups_2026.md`](research/findings/drive_daily_wave_setups_2026.md) for the
> opening drive × daily wave model on the Nasdaq-100: a 3-month drive screen's list rotates (a January run shares 2–3 of 10 names with December's) and only the long top 10 re-picked monthly beat the average (+35 vs +10 bps a trade, 7 of 12 months),
> FTNT's gain is intraday (open → close +15 bps a session, t 2.7) and the daily wave filter hurts it; on the 19 screened
> names in 2026, SNDK with the daily wave leads (+385%), and drive long in daily up waves is the steadiest setup (median
> +17%, −10% drawdown). Monthly re-picked top-10 drive long book 2020–2026: +146% (−12% DD) at 2 bps, +25% at 10 bps;
> the same names held for the month +1,024% vs QQQ +201% (−59% vs −36% DD), survivorship-biased (today's members); top 3 instead of 10: drive book +283% (positive 7/7 years, +77% at Top 5 in 2026: held +137% (+33% overnight, +80% intraday), drive +43%, QQQ +4%. Shorting a basket (bottom of the drive-long rank, top of the drive-short rank, 3-month losers) loses −88% to −95%; the one short that helps is flipping the held names short on their own red-drive days (+2,102% vs +1,415%, drawdown −52% vs −71%, 2022 −27% vs −62%) at the cost of strong up years (2026 +93% vs +137%). **Split-corrected 2017–2026 rerun (section 1b; the held numbers above were understated by unadjusted splits):** top-5 held +9,567% (59% CAGR, −57% DD) vs QQQ +440%; the drive books are flat before 2021; the flip-short overlay makes +16,729% (68% CAGR, −43% DD) and is positive every year. On $10k compounded with 40% tax, the overlay ends at $324k (42%/yr) vs $225k for top-5 held and $36k for QQQ held untaxed until the end.
> 10 bps), held +4,409% with a −70% drawdown. Reusable check: `analysis_scripts/drive_daily_wave_check.py`.
>
> See [`research/findings/drive_top_n_point_in_time_2017_2026.md`](research/findings/drive_top_n_point_in_time_2017_2026.md)
> for the same monthly drive top-N book without hindsight (2026-12-13): on the Nasdaq-100 as it stood at each month-end,
> top 5 held makes +224% (12.6%/yr, −71% DD) vs +10,250% on today's list and QQQ +440%. Exact bar-level costs: flip breaks
> even with held at ~2 bps a side; go flat is the overlay to use (~1,300 orders a year at top 5). Adding the top 20 mid caps
> by 12-month return ÷ volatility (trend_q, chosen on 2017–21) gives 16.1%/yr go flat in 2022–26 vs QQQ 10.2% and −1.1%
> for the point-in-time list alone; a young-leader watchlist (names listed 3–12 months, catches SNDK) adds ~2 pts/yr; news-gap
> watchlists hurt; adding joiners at the announcement changes nothing. 2017–26 it makes 28.1%/yr (−47% DD) vs 33.6%
> (−23%) for the top-15 paper default, so the paper default stays the main strategy.
> Follow-ups (same doc, sections 6–8): at real costs go flat fails (17%/yr at 5 bps, 2% at 10) and held + the market cash
> rule is the practical version (26.9%/yr, −54% DD at 5 bps); it doesn't help as a sleeve beside the paper default
> (daily correlation 0.68, every blend lowers return and deepens drawdown); softer trend_q scores only win after 2021;
> and the IBD 50 (quarterly lists from FFTY's SEC filings, 2020–2026, now in `alpha_tech_tracker/research/ibd50_lists.py`)
> lags QQQ on its own and adds nothing as a candidate pool.
>
> See [`research/findings/sndk_5min_patterns_2025_2026.md`](research/findings/sndk_5min_patterns_2025_2026.md) for the SNDK
> 5-min pattern scan (~30 chart features incl. 5-min and daily MA8/20/50/200, chosen on 2026 H1, tested on 2026 H2 and 2025):
> mined rules don't carry forward; the opening drive traded both ways holds in all three periods (+18 / +67 / +46 bps a
> trade), and a VWAP pullback in the daily-MA20 trend direction is a smaller positive second leg. Later sections: SNDK's long
> intraday waves mostly start at the open, so the drive held to the close catches them best (MA exits cut them short); the
> daily wave model as a direction filter keeps the drive's return on half the trades and halves its drawdown (+642% / −31%
> vs +453% / −57%), but the 10-session return does about as well; buy and hold made +1,338% (−75% drawdown), 58% of it
> overnight, which no intraday setup reaches. The same analysis on META
> ([`research/findings/meta_5min_patterns_2023_2026.md`](research/findings/meta_5min_patterns_2023_2026.md)) finds nothing:
> no rule holds in any of four test periods and both SNDK patterns lose (META's daily range is ~2.5% vs SNDK's 6–7%);
> conditioning on 43 daily chart patterns / daily MA states (2019–22 → 2023–26) doesn't help either.
> [`research/findings/short_window_pattern_rotation_2026.md`](research/findings/short_window_pattern_rotation_2026.md):
> finding the pattern on the last 2 weeks and trading it the next 2 (2026, 2 bps cost) — no pattern persists; on SNDK the
> picks just follow the 2–4-week trend (reversed worst picks earn the same) and lag the opening drive; META loses.
> [`research/findings/dip_in_trend_2026.md`](research/findings/dip_in_trend_2026.md): buying dips in the 2-week trend
> direction (9 tickers, 2026) is no better than buying any dip or the open; selling rips in downtrends loses; the only part
> that helps is the exit (hold longs until a daily close below the MA20).
> [`research/findings/intraday_dip_buy_2026.md`](research/findings/intraday_dip_buy_2026.md): intraday dip-buy grid (2026,
> 9 + 20 new tickers): best entry is a resting limit 0.25 ADR below the high on an up day, held to close (+35–45 bps on the 9,
> beats its control on 23–24 of 29 tickers) but fill-sensitive and negative in H2 on the new tickers; MA20-touch was a fill artifact.
>
> **Read older findings with care.** Its section "Why older findings look better" reruns Finding 10: 2025 M1 drops
> from +122.84% to +17.84% with the bar-close stop fill (default since 2026-05-17), −7% with 5 bps cost, and −45% on a
> ticker list picked at the start of 2025 instead of V2. Results here dated before 2026-05-17 that rely on stops are
> overstated, results before 2026-12-11 have no cost, and V2-pool results carry hindsight.
>
> **What makes a stock list work.** Its section "Follow-through selector": the only stock trait linked to OR P&L is how
> often the opening move carries to the close. A 120-day follow-through rate persists for months (a 20-day streak
> reverses); a monthly top-17 list beats random by $25–30k over 2021–2026 but still loses $9.4k after 5 bps cost.

## Finding 1 — Opening Window Start Time & Width (2026-03-01 → 2026-03-28)

**Question**: Does shifting the evaluation window start time and/or width improve P&L over the default 9:30 / 3-bar (15 min) setup?

**Params**: `--regime-filter --regime-ma 8 --weights 50 30 20 --top 3`, pool = V2 (16 tickers), capital = $10,000

### Axis 1 — Entry time sweep (fixed 3-bar / 15-min window)

| Opening start | Entry time | Final portfolio | vs baseline |
|---|---|---|---|
| 09:30 | 9:45 | $10,905 | baseline |
| 09:45 | 10:00 | $10,138 | -$767 |
| 10:00 | 10:15 | $10,473 | -$432 |
| 10:15 | 10:30 | $10,402 | -$503 |
| 10:30 | 10:45 | $10,258 | -$647 |
| 11:15 | 11:30 | $10,386 | -$519 |
| 13:00 | 13:15 | $10,208 | -$697 |
| 13:30 | 13:45 | $10,096 | -$809 |

### Axis 2 — Window width sweep (top entry time candidates)

| Opening start | Bars | Window | Entry time | Final portfolio |
|---|---|---|---|---|
| 10:00 | 1 | 5 min | 10:05 | $10,392 |
| 10:00 | 2 | 10 min | 10:10 | $10,074 |
| 10:00 | 3 | 15 min | 10:15 | $10,473 |
| 10:00 | 4 | 20 min | 10:20 | $10,398 |
| 10:00 | 6 | 30 min | 10:30 | $10,313 |
| 10:15 | 1 | 5 min | 10:20 | $10,473 |
| 10:15 | 2 | 10 min | 10:25 | $10,508 |
| 10:15 | 4 | 20 min | 10:35 | $10,365 |
| 10:15 | 6 | 30 min | 10:45 | $9,754 |
| 11:15 | 1 | 5 min | 11:20 | $10,256 |
| 11:15 | 2 | 10 min | 11:25 | $10,399 |
| 11:15 | 4 | 20 min | 11:35 | $10,410 |
| 11:15 | 6 | 30 min | 11:45 | $10,622 |

### Observations

- **Baseline `09:30 / 3 bars` wins this period** at $10,905 — early momentum capture dominates in a down-trending month
- **Best alternative: `11:15 / 6 bars` ($10,622)** — late-morning 30-min OR with 11:45 entry shows a stabilization effect worth investigating
- **`10:15 / 2 bars` ($10,508)** is the best mid-morning candidate
- Returns degrade consistently past 10:30 entry across all bar widths
- `10:15 / 6 bars` is notably bad ($9,754) — wide OR window in mid-morning appears to widen the OR range too much, diluting the signal

### Validation — 2025-01-01 → 2026-03-27 (~15 months)

| Opening start | Bars | Entry time | Final portfolio | Total return | Win rate (selected) |
|---|---|---|---|---|---|
| **09:30** | **3** | **9:45** | **$22,301** | **+123%** | **37%** |
| 10:15 | 2 | 10:25 | $15,670 | +57% | 32% |
| 11:15 | 6 | 11:45 | $13,686 | +37% | 29% |

**Conclusion**: Baseline `09:30 / 3 bars` dominates convincingly over 15 months. The March 2026 alternatives were noise from a small 20-day sample. **Default parameters confirmed — no change.**

### Full sweep — 2025-01-01 → 2026-03-27

Full results in `alpha_tech_tracker/op_momentum_strategy/backtest_result/second_best_time_window/`

**Axis 1** (3 bars fixed):

| Opening start | Entry time | Final portfolio | Total return |
|---|---|---|---|
| **09:30** | **9:45** | **$22,299** | **+123%** |
| 10:00 | 10:15 | $16,716 | +67% |
| 10:15 | 10:30 | $15,642 | +56% |
| 09:45 | 10:00 | $15,578 | +56% |
| 11:15 | 11:30 | $14,006 | +40% |
| 10:30 | 10:45 | $13,373 | +34% |
| 13:00 | 13:15 | $13,009 | +30% |
| 13:30 | 13:45 | $12,055 | +21% |

**Axis 2** (top 3 start times, varying bars):

| Config | Entry time | Final portfolio | Total return | Win rate |
|---|---|---|---|---|
| **09:30 / 1 bar** | **9:35** | **$23,926** | **+139%** | **32%** |
| 09:30 / 3 bars | 9:45 | $22,299 | +123% | 37% |
| 09:30 / 4 bars | 9:50 | $20,256 | +103% | 35% |
| 09:30 / 2 bars | 9:40 | $19,870 | +99% | 31% |
| 09:30 / 6 bars | 10:00 | $17,340 | +73% | 37% |
| 10:15 / 1 bar | 10:20 | $17,532 | +75% | 26% |
| 10:00 / 1 bar | 10:05 | $17,352 | +74% | 27% |
| 10:00 / 3 bars | 10:15 | $16,716 | +67% | — |

**Overall winner: `09:30 / 1 bar` (+139%)** but with lower win rate (32% vs 37%) and noisier execution — fires at 9:35 before a real OR forms. `09:30 / 3 bars` remains the recommended default for live trading (higher win rate, more stable signal).

- [ ] Test whether alternative windows complement the baseline on specific regime types (e.g. high-volatility days)

---

## Finding 2 — `09:30 / 1 bar` as a Parallel Strategy (2025-01-01 → 2026-03-27)

**Question**: How much do the `09:30 / 3 bars` (baseline) and `09:30 / 1 bar` (alt) strategies overlap in ticker selection? Can the alt run as an independent parallel strategy?

**Detail**: `alpha_tech_tracker/op_momentum_strategy/backtest_result/second_best_time_window/OVERLAP_ANALYSIS.md`

### Overlap Statistics (284 days with picks in both)

| Metric | Value |
|---|---|
| Days with ≥ 1 shared ticker | 205 (72%) |
| Days with ZERO overlap | 79 (28%) |
| Days with FULL overlap (all 3 match) | 20 (7%) |
| Rank-1 ticker agrees | 72 (25%) |
| Avg shared tickers per day | 1.03 of ~2.76 baseline picks |

### Overlap Distribution

| Shared tickers | Days | % |
|---|---|---|
| 0 — fully independent | 79 | 28% |
| 1 | 126 | 44% |
| 2 | 71 | 25% |
| 3 — fully identical | 8 | 3% |

### Observations

- The two strategies are **largely complementary** — they react to different information (raw open direction vs settled 15-min OR)
- **Rank-1 agrees only 25% of the time** — the highest-conviction picks are usually different
- On **28% of days** there is zero overlap → full additive diversification with no capital concentration
- On **72% of days** there is at least 1 difference → mostly additive with some shared exposure
- Only **3% of days** are fully identical → running both adds no value those days
- The strategies are good candidates for a parallel dual-window approach

### Next Steps

- [ ] Simulate running both simultaneously with split capital (e.g. $5k each) and compare combined P&L vs $10k baseline alone
- [ ] Check if zero-overlap days skew positive or negative for the alt strategy in isolation
- [ ] Evaluate capital concentration risk on the 25% of days with 2+ shared tickers

---

## Finding 3 — Afternoon Trading Window Sweep (2025-01-01 → 2026-03-27)

**Question**: Is there an optimal afternoon entry time that can serve as a third parallel strategy alongside the two morning strategies?

**Baseline**: `13:30 / 3 bars` (entry 1:45 PM) — $12,055 (+21%)
**Detail**: `alpha_tech_tracker/op_momentum_strategy/backtest_result/afternoon_time_window/`

### Axis 1 — Start time sweep (fixed 3 bars)

| Opening start | Entry time | Final portfolio | Total return | Win rate |
|---|---|---|---|---|
| **15:00** | **3:15 PM** | **$13,212** | **+32%** | **29%** |
| 13:00 | 1:15 PM | $13,009 | +30% | 30% |
| 13:15 | 1:30 PM | $12,834 | +28% | 27% |
| 14:15 | 2:30 PM | $12,489 | +25% | 27% |
| 13:45 | 2:00 PM | $12,290 | +23% | 27% |
| 14:30 | 2:45 PM | $12,217 | +22% | 30% |
| 14:00 | 2:15 PM | $12,073 | +21% | 27% |
| 13:30 (baseline) | 1:45 PM | $12,055 | +21% | 29% |

### Axis 2 — Bar width sweep (top 3 start times)

| Config | Entry time | Final portfolio | Total return | Win rate |
|---|---|---|---|---|
| **13:15 / 1 bar** | **1:20 PM** | **$15,582** | **+56%** | **24%** |
| 13:15 / 2 bars | 1:25 PM | $14,275 | +43% | 25% |
| 15:00 / 1 bar | 3:05 PM | $13,995 | +40% | 26% |
| 15:00 / 4 bars | 3:20 PM | $13,699 | +37% | 35% |
| 15:00 / 2 bars | 3:10 PM | $13,640 | +36% | 28% |
| 13:00 / 1 bar | 1:05 PM | $13,602 | +36% | 19% |
| 15:00 / 3 bars | 3:15 PM | $13,212 | +32% | 29% |

### Observations

- **Best afternoon config: `13:15 / 1 bar` (entry 1:20 PM) → +56%** — nearly 2× the afternoon baseline
- `13:15` is uniquely bar-width sensitive: 1 bar = +56%, 4 bars = +10% — the 5-min post-lunch breakout dissipates quickly
- `15:00 / 1 bar` (+40%) is more stable across bar widths — power hour entry is more predictable
- Afternoon win rates (19–35%) are lower than morning (32–37%) — larger wins compensate
- **All afternoon results trail morning strategies significantly** — afternoon is a complement, not a replacement

### Full Strategy Comparison

| Strategy | Entry time | Final portfolio | Total return | Win rate |
|---|---|---|---|---|
| 09:30 / 1 bar (morning) | 9:35 AM | $23,926 | +139% | 32% |
| 09:30 / 3 bars (morning baseline) | 9:45 AM | $22,299 | +123% | 37% |
| **13:15 / 1 bar (afternoon best)** | **1:20 PM** | **$15,582** | **+56%** | **24%** |
| 15:00 / 1 bar | 3:05 PM | $13,995 | +40% | 26% |
| 13:30 / 3 bars (afternoon baseline) | 1:45 PM | $12,055 | +21% | 29% |

### Next Steps

- [ ] Simulate combined morning + afternoon capital allocation
- [ ] Investigate the 1:20 PM edge — likely a post-lunch directional continuation move

---

## Finding 4 — 4-Strategy Pairwise Overlap Analysis (2025-01-01 → 2026-03-27)

**Question**: How much do the 4 candidate strategies overlap in ticker selection? Can all 4 run as parallel strategies?

**Detail**: `alpha_tech_tracker/op_momentum_strategy/backtest_result/afternoon_time_window/OVERLAP_ANALYSIS.md`

### Strategies

| Label | Config | Entry | Return | Win rate |
|---|---|---|---|---|
| M1 | 09:30 / 3 bars | 9:45 AM | +123% | 37% |
| M2 | 09:30 / 1 bar | 9:35 AM | +139% | 32% |
| A1 | 13:15 / 1 bar | 1:20 PM | +56% | 24% |
| A2 | 15:00 / 1 bar | 3:05 PM | +40% | 26% |

### Pairwise Zero Overlap (most independent pairs first)

| Pair | Zero overlap | Rank-1 match | Avg shared/day |
|---|---|---|---|
| M1 vs A2 | **49%** | 9% | 0.64 |
| M2 vs A2 | **47%** | 10% | 0.62 |
| M1 vs A1 | 43% | 12% | 0.71 |
| M2 vs A1 | 42% | 12% | 0.72 |
| A1 vs A2 | 36% | 11% | 0.77 |
| M1 vs M2 | 28% | 25% | 1.03 |

### Unique Picks per Strategy (not picked by any other, 4-way)

| Strategy | Avg unique picks/day |
|---|---|
| A2: 15:00 / 1 bar | **1.39** — most independent |
| A1: 13:15 / 1 bar | 1.25 |
| M2: 09:30 / 1 bar | 1.17 |
| M1: 09:30 / 3 bars | 1.07 |

### Observations

- **Morning vs afternoon pairs are highly independent** — 42-49% zero overlap, 9-12% rank-1 agreement; they're reacting to different market conditions at different times of day
- **A2 (15:00/1bar) is the strongest diversifier** — 1.39 unique picks/day, lowest overlap with every other strategy
- **The two morning strategies share the most overlap** (28% zero, 25% rank-1) — expected, same start time
- Running all 4 produces ~**4-6 unique ticker exposures per day** out of 12 total picks
- On 68% of days, 3+ tickers appear in multiple strategies — concentration risk exists but is manageable

### Next Steps

- [x] Simulate combined capital across all 4 strategies — see Finding 5
- [ ] Evaluate deduplication rule — skip a pick if the ticker is already held from an earlier strategy that day

---

## Finding 5 — Multi-Window Capital Simulation (2025-01-01 → 2026-03-27)

**Question**: How does combining multiple trading windows (M1, M2, A1, A2) compare to M1 alone, using realistic sequential capital recycling?

**Capital flow model**:
- First group windows deploy simultaneously, splitting the portfolio by `--morning-split`
- Sequential windows inherit all returned capital from the prior window (no idle capital)
- Two evaluation modes: **no-compound** (reset $10k each day — measures per-day edge) and **compound** (portfolio carries over — measures real account growth)

**Params**: `--regime-filter --regime-ma 8 --weights 50 30 20`, pool = V2 (16 tickers), capital = $10,000

### Strategy Definitions

| Label | Config | Entry | EV/trade | Win rate |
|---|---|---|---|---|
| M1 | 09:30 / 3 bars | 9:45 AM | +0.443% | 37% |
| M2 | 09:30 / 1 bar | 9:35 AM | +0.468% | 32% |
| A1 | 13:15 / 1 bar | 1:20 PM | +0.194% | 24% |
| A2 | 15:00 / 1 bar | 3:05 PM | +0.135% | 26% |

### Results — No-compound (daily reset to $10k)

| Strategy | Morning split | Total return | Final portfolio |
|---|---|---|---|
| M1 alone | 100% | +123% | $22,299 |
| M1 + A1 | 100% → sequential | +179% | $27,899 |
| M1 + A1 + A2 | 100% → sequential | +219% | $31,931 |
| M2 + A1 + A2 | 100% → sequential | +236% | $33,580 |
| M1+M2+A1+A2 | 60% / 40% → sequential | +226% | $32,591 |

### Results — Compound (portfolio carries over daily)

| Strategy | Morning split | Total return | Final portfolio |
|---|---|---|---|
| M1 alone | 100% | +235% | $33,520 |
| M1 + A1 | 100% → sequential | +480% | $58,017 |
| M1 + A1 + A2 | 100% → sequential | +763% | $86,296 |
| **M2 + A1 + A2** | **100% → sequential** | **+914%** | **$101,362** |
| M1+M2+A1+A2 | 60% / 40% → sequential | +825% | $92,503 |

### Per-Window Breakdown (compound, best 3 combos)

| Strategy | Window | Cap P&L | Return on $10k |
|---|---|---|---|
| M1+A1+A2 | M1 | +$47,219 | +472% |
| M1+A1+A2 | A1 | +$16,165 | +162% |
| M1+A1+A2 | A2 | +$12,912 | +129% |
| M2+A1+A2 | M2 | +$56,993 | +570% |
| M2+A1+A2 | A1 | +$18,984 | +190% |
| M2+A1+A2 | A2 | +$15,385 | +154% |
| M1+M2+A1+A2 | M1 (60%) | +$30,978 | +310% |
| M1+M2+A1+A2 | M2 (40%) | +$20,362 | +204% |
| M1+M2+A1+A2 | A1 | +$17,280 | +173% |
| M1+M2+A1+A2 | A2 | +$13,883 | +139% |

### Observations

- **Each additional sequential window adds cleanly** — afternoon windows are non-overlapping and their P&L is fully additive on top of morning
- **Sequential capital recycling amplifies compounding** — a window with positive EV trading the full returned pot each day compounds exponentially over months
- **M2+A1+A2 is the top performer** (+914% compound, +236% no-compound) — M2's higher EV/trade (+0.468% vs M1's +0.443%) compounds more aggressively when given the full $10k
- **M1+A1+A2 is the conservative alternative** (+763% compound) — M1's higher win rate (37% vs 32%) makes it more stable for live trading
- **4-window 60/40 split underperforms M2+A1+A2** — splitting M1/M2 prevents either morning window from compounding at full strength; the combined M1+M2 morning contribution (+$51,340) is less than M2-alone (+$56,993)
- **No-compound mode**: differences between combos are moderate (+123% to +236%) — good for strategy edge comparison
- **Compound mode**: differences are dramatic (+235% to +914%) — sequential recycling turns small EV differences into large outcome differences over 15 months

### Key Insight: Non-Overlapping Windows Are Fully Additive

M1's cap P&L is identical whether run alone ($12,299 no-compound) or paired with afternoon windows ($12,299 in M1+A1 and M1+A1+A2). The windows trade at non-overlapping times of day, so adding afternoon windows never dilutes morning performance — it only adds.

### Recommended Configs

| Use case | Config | Rationale |
|---|---|---|
| Live trading (conservative) | M1 + A1 + A2, `--morning-split 100` | Highest win rate, fully additive afternoons |
| Live trading (aggressive) | M2 + A1 + A2, `--morning-split 100` | Best total return, slightly noisier M2 entry |
| Strategy comparison/research | Any combo, no `--compound` flag | Clean per-day edge measurement |
| Account growth projection | Any combo, `--compound` flag | Realistic compounding view |

### CLI Commands

```bash
# M1 + A1 + A2 (conservative)
python op_momentum_selector_backtest.py \
  --start 2025-01-01 --end 2026-03-27 --regime-filter --regime-ma 8 --weights 50 30 20 \
  --window M1 09:30 3 --window A1 13:15 1 --window A2 15:00 1 \
  --morning-split 100

# M2 + A1 + A2 (aggressive)
python op_momentum_selector_backtest.py \
  --start 2025-01-01 --end 2026-03-27 --regime-filter --regime-ma 8 --weights 50 30 20 \
  --window M2 09:30 1 --window A1 13:15 1 --window A2 15:00 1 \
  --morning-split 100
```

### Next Steps

- [ ] Monthly breakdown comparison across all combos to identify which months each config wins/loses
- [x] Test M1+A1+A2 and M2+A1+A2 over 2021–2026 with continuous compounding — see Finding 6
- [ ] Evaluate deduplication rule for windows that pick the same ticker on the same day

---

## Finding 6 — Continuous 5-Year Compound Growth (2021-01-01 → 2026-03-28)

**Question**: What does the full compounding trajectory look like when each strategy runs as a single uninterrupted 5-year run (no annual resets)?

**Params**: `--regime-filter --regime-ma 8 --weights 50 30 20 --compound`, pool = V2 (16 tickers), capital = $10,000

**Note**: Cache stitching was added to `fetch_bars()` (`_stitch_cache()`) so long-range runs build from existing per-year cache files without re-fetching from Alpaca.

### Year-End Portfolio Values ($10,000 start)

| Year | M1 | M1+A1 | M1+A1+A2 | M2+A1+A2 | M1+M2+A1+A2 |
|---|---|---|---|---|---|
| 2021 | $18,042 | $26,046 | $34,957 | **$42,475** | $37,905 |
| 2022 | $50,702 | $121,153 | $228,192 | **$251,468** | $239,462 |
| 2023 | $110,328 | $424,604 | $1.08M | **$1.19M** | $1.14M |
| 2024 | $146,756 | $732,459 | $2.46M | **$4.41M** | $3.16M |
| 2025 | $317,921 | $2.49M | $11.28M | **$25.97M** | $16.07M |
| 2026 Q1 | $490,985 | $4.24M | $21.18M | **$44.74M** | $29.20M |

### 5-Year Total Returns

| Strategy | Total return | Final portfolio |
|---|---|---|
| M1 alone | +4,810% | $490,985 |
| M1 + A1 | +42,304% | $4,240,429 |
| M1 + A1 + A2 | +211,734% | $21,183,408 |
| **M2 + A1 + A2** | **+447,292%** | **$44,739,211** |
| M1+M2+A1+A2 (60/40) | +291,939% | $29,203,904 |

### Observations

- **M2+A1+A2 leads every single year** under continuous compounding — it never falls behind
- **Each additional window multiplies the final outcome**: M1→M1+A1 is ~9×, M1+A1→M1+A1+A2 is ~5×, M1+A1+A2→M2+A1+A2 is ~2× — driven entirely by compounding, not strategy change
- **The snowball accelerates in 2025–2026**: M2+A1+A2 earns ~$8.2M in January 2026 alone (on a $26M base), showing how compounding magnifies even moderate monthly returns
- **M1+M2+A1+A2 (60/40) trails M2+A1+A2 every year** — splitting morning capital between M1 and M2 dilutes both; giving 100% to M2 and running M1 sequentially would be better
- **The per-year no-compound comparison** (Finding 5 / SUMMARY.md) is the right tool for evaluating *strategy edge* — the 5-year compound run shows *capital growth potential* assuming consistent future performance
- Log files: `backtest_result/multiple_trading_windows/*_compound_5yr.txt`

### Next Steps

- [ ] Monthly breakdown comparison across all combos
- [ ] Evaluate deduplication rule for windows that pick the same ticker on the same day

---

## Finding 7 — Reversal Trade Signal (2021-01-01 → 2026-04-03)

**Question**: Does adding a reversal trade after a quick BEARISH stop-out improve overall P&L?

**Params**: `--regime-filter --regime-ma 8 --weights 50 30 20 --top 3`, pool = V2 (16 tickers), capital = $10,000 (no-compound)

### Signal Logic

When a BEARISH primary trade stops out within `bars_held ≤ 3` (i.e. ≤ 4 bars exposure) via `hard_stop` or `fallback_20pct`, scan subsequent bars for the first close above `or_high`. If found, enter a BULLISH reversal trade with:

- **Entry**: first bar closing above `or_high`
- **Hard stop**: OR range midpoint `(or_high + or_low) / 2` — armed immediately (entry > or_high > midpoint)
- **Trailing stop**: MA20 (or MA50/both per `--trailing-ma`), but **only armed once price has moved up ≥ 1 OR range** from entry (prevents premature exits before the trade has room to breathe)
- **EOD exit**: 3:55 PM ET if no stop hit

Enabled via `--reversal` flag. Threshold configurable via `--reversal-max-bars` (default 3).

Reversal rows are excluded from the 60-day rolling stats used for ticker scoring, keeping the selection algo pure. Each row (primary and reversal) reports its own P&L independently in the daily table with a `[REV]` sub-row.

### Year-by-Year Results — Single Window (M1: `09:30 / 3 bars`)

| Year | No Reversal | With Reversal | Delta |
|---|---|---|---|
| 2025 | +91.96% | +121.41% | **+29.45pp** |
| 2026 YTD | +51.45% | +53.82% | **+2.37pp** |

### Year-by-Year Results — Multi-Window (`M1 09:30/3 + A1 13:15/1 + A2 15:00/1`)

Reversal applies to **all windows** (not just M1).

| Year | No Reversal | With Reversal | Delta |
|---|---|---|---|
| 2021 | +114.82% | +130.65% | **+15.83pp** |
| 2022 | +185.60% | +182.26% | -3.34pp |
| 2023 | +166.15% | +213.44% | **+47.29pp** |
| 2024 | +89.11% | +99.38% | **+10.27pp** |
| 2025 | +166.65% | +214.24% | **+47.59pp** |
| 2026 YTD | +70.33% | +88.39% | **+18.06pp** |

### Trade Count & Win Rate Breakdown — Multi-Window (`M1 + A1 + A2`)

Primary and reversal trades are independently accounted. Primary win rate is unaffected by reversal outcomes.

**2025**

| | Trades | W/L | Win rate |
|---|---|---|---|
| Primary | 1,952 | 557W / 1395L | 29% |
| Reversals | +672 (+34%) | 287W / 385L | **43%** |

**2026 YTD**

| | Trades | W/L | Win rate |
|---|---|---|---|
| Primary | 476 | 134W / 342L | 28% |
| Reversals | +175 (+37%) | 77W / 98L | **44%** |

### Observations

- Reversal wins **5 out of 6 years** in the multi-window config
- **2022 is the exception** (-3.34pp): sustained bear market with persistent downtrends; BEARISH stops did not resolve into V-bounces through OR_high — slow grinds rather than sharp reversals
- **2023 and 2025 are the biggest beneficiaries** (+47pp each): high-volatility, mean-reverting regimes produce sharp V-bounces through OR_high after quick BEARISH fakeouts
- **Reversal win rate (43–44%) is consistently higher than primary win rate (28–29%)** — reversals are higher-quality trades: they only trigger when price has already proven direction by crossing OR_high
- **Reversals add 34–37% more trades** with no dilution to primary stats — the layers are fully independent
- **Primary win rate is unchanged** with or without reversal enabled — each row accounts for its own P&L only
- **Trailing stop arming threshold** (≥1 OR range gain) is critical: without it, MA20 exits prematurely on normal post-entry noise, cutting winners short. COIN Apr 2 example: +$0.41 → +$1.49 after arming fix
- **Midpoint hard stop** gives enough room vs the prior `or_high - 15% × OR_range` — allows the reversal to survive early volatility while still protecting against a full reversal back into the OR
- Log files: `backtest_result/with_reversal_trade/`

### Conclusion

`--reversal` is additive in volatile/mean-reverting markets and roughly neutral in trend-following markets. Recommended to enable for live trading. Default `--reversal-max-bars 3` (≤4 bars exposure) is the right threshold — wider (≤6 bars) yields nearly identical results with marginally lower quality trades.

---

## Finding 8 — OR Range Filter Window Scope (2025-01-01 → 2025-12-31)

**Question**: Does applying `--min-or-range 1.5` to afternoon windows (A1, A2) reduce noise or destroy value? And which scope (M1 only, A1+A2 only, all windows) performs best?

**Params**: `--top 2 --weights 50 30 --regime-filter --regime-ma 8 --window M1 09:30 3 --window A1 13:15 1 --window A2 15:00 1 --morning-split 100 --reversal`

Full sweep details and 2026 axis results: `reduce_small_trade_noise.md`

### 4-Way Comparison — 2025 Full Year

| Config | Primary | Reversals | WR | EV/trade | Return |
|---|---|---|---|---|---|
| No filter | 1360 (381W/979L) | 485 (207W/278L) | 28% | +0.049% | **+234.86%** |
| M1 only (`--min-or-range-windows M1`) | 1304 (375W/929L) | 454 (196W/258L) | 29% | +0.053% | **+221.09%** |
| A1+A2 only (`--min-or-range-windows A1 A2`) | 451 (155W/296L) | 93 (47W/46L) | 34% | +0.214% | **+151.73%** |
| All windows | 395 (149W/246L) | 62 (36W/26L) | 38% | +0.251% | **+138.01%** |

### Per-Window Breakdown — A1+A2 Filter Run

| Window | Trades | W/L | WR | EV/trade | Cap Return |
|---|---|---|---|---|---|
| M1 | 446 | 152W/294L | 34% | +0.155% | +136.23% |
| A1 | 2 | 2W/0L | 100% | +13.25% | +15.30% |
| A2 | 3 | 1W/2L | 33% | +0.206% | +0.20% |

### Key Finding: 1.5% OR Threshold Eliminates Afternoon Trading

Applying `--min-or-range 1.5` to A1 or A2 reduces those windows to **essentially zero trades** (only 2 A1 + 3 A2 pass all year). This is structural, not coincidental:

- Afternoon windows reuse the **morning OR**, which closes at 9:45 AM (M1) or 9:35 AM (M2)
- By 1:20 PM (A1) or 3:05 PM (A2), the OR range cannot expand — it is fixed from the morning
- Morning ORs with range < 1.5% are the majority of afternoon setups, since tight ORs are common
- The 2 A1 trades that survive are outliers (both happened to be taken on days with wide ORs), not a signal

The drop in return when filtering afternoons (-83pp vs no filter) is almost entirely due to **removing the A1/A2 contribution**, not improving signal quality.

### Observations

- **No filter is the best raw backtest config (+234.86%)** — all four afternoon trades add cumulative value despite noise; removing them costs return
- **M1-only filter (-13.77pp)** removes some low-OR morning setups but costs more than it gains in 2025 — the 56 filtered M1 trades were not uniformly losers
- **A1+A2 filter and All-windows filter are both dominated** — they effectively disable afternoon windows, not just filter noise
- **The `--min-or-range-windows` flag exists to prevent accidental afternoon filtering** — always specify `--min-or-range-windows M1` (or `M2`) if using `--min-or-range`, never apply to A1/A2
- **The 2026 noise analysis** (reduce_small_trade_noise.md) motivated this filter based on 115 zero/small trades; but in 2025 the filter nets negative in all configurations

### Conclusion

`--min-or-range` should **not be applied to afternoon windows** under any threshold. The morning OR is too narrow by afternoon to use as a quality gate.

For M1 filtering in live options: the 2026 analysis (reduce_small_trade_noise.md) shows `--min-or-range 1.5` converts a 29% WR into 50% WR and doubles EV/trade by removing unexecutable option setups. The 2025 result shows raw backtest return drops (-13.77pp). The trade-off is justified for live options (execution costs dominate) but not for pure backtest comparison.

**Recommended configs**:
- Live options trading: `--min-or-range 1.5 --min-or-range-windows M1` (or M2)
- Pure strategy research / backtest comparison: no filter

---

## Finding 10 — Per-Year Backtest Sweep (2021–2026 YTD) with V2 Pool + Current Best Config

> **Superseded (2026-12-12).** Rerun on current code, 2025 M1 is +17.84% before cost and −7.04% at 5 bps, not
> +122.84%: this run used the old stop-at-stop-price fill, no cost and the hindsight V2 pool. See
> [`research/findings/op_engine_search_2020_2026.md`](research/findings/op_engine_search_2020_2026.md#why-older-findings-look-better).

**Date**: 2026-04-03

**Params**: `--top 3 --weights 50 30 20 --regime-filter --regime-ma 8 --window M1 09:30 3 --window A1 13:15 1 --window A2 15:00 1 --morning-split 100 --reversal --min-or-range 0.5 --min-or-range-windows M1`

**Pool**: V2 (16 tickers: SNDK, APP, SHOP, CVNA, AMD, META, EXPE, FANG, RH, FN, MU, ANAB, PLTR, COIN, NVDA, TSLA)

**Capital model**: $10,000/day no-compound (daily reset — strategy edge comparison)

### Summary

| Year | Trades | Wins | Win% | Return% |
|---|---|---|---|---|
| 2021 | 1995 | 514 | 26% | **+129.95%** |
| 2022 | 1838 | 507 | 28% | **+182.42%** |
| 2023 | 1967 | 539 | 27% | **+211.76%** |
| 2024 | 1949 | 483 | 25% | **+98.69%** |
| 2025 | 1943 | 556 | 29% | **+215.70%** |
| 2026 YTD (Jan–Apr 3) | 475 | 134 | 28% | **+88.72%** |

### Per-Window Breakdown

| Year | Window | Trades | Wins | Win% | Avg P&L% | Return% |
|---|---|---|---|---|---|---|
| 2021 | M1 | 666 | 205 | 31% | +0.022% | +61.13% |
| 2021 | A1 | 680 | 146 | 21% | -0.008% | +36.60% |
| 2021 | A2 | 649 | 163 | 25% | +0.035% | +32.22% |
| 2022 | M1 | 603 | 216 | 36% | +0.213% | +87.31% |
| 2022 | A1 | 645 | 149 | 23% | -0.098% | +58.02% |
| 2022 | A2 | 590 | 142 | 24% | -0.001% | +37.08% |
| 2023 | M1 | 661 | 211 | 32% | +0.082% | +118.20% |
| 2023 | A1 | 667 | 151 | 23% | -0.010% | +61.44% |
| 2023 | A2 | 639 | 177 | 28% | +0.031% | +32.12% |
| 2024 | M1 | 628 | 199 | 32% | +0.052% | +43.90% |
| 2024 | A1 | 658 | 141 | 21% | -0.054% | +21.96% |
| 2024 | A2 | 663 | 143 | 22% | -0.014% | +32.83% |
| 2025 | M1 | 629 | 226 | 36% | +0.146% | +122.84% |
| 2025 | A1 | 657 | 164 | 25% | +0.032% | +57.68% |
| 2025 | A2 | 657 | 166 | 25% | -0.017% | +35.18% |
| 2026 YTD | M1 | 147 | 65 | 44% | +0.655% | +54.15% |
| 2026 YTD | A1 | 165 | 36 | 22% | -0.110% | +20.23% |
| 2026 YTD | A2 | 163 | 33 | 20% | -0.026% | +14.33% |

### Observations

- **Win rate is stable at 25–29% across all full years** — confirms consistent positive-EV structure
- **2024 is the weakest year (+98.69%)** — all three windows underperformed; consistent with the choppy/low-volatility regime that year
- **2026 YTD is the strongest pace** — +88.72% in ~3 months (Jan–Apr 3), driven by exceptionally strong M1 (44% WR, +0.655% avg, +54.15%)
- **M1 is the primary return driver every year** — contributes 43–59% of total return depending on year
- **A1 and A2 add incremental return in all years** — even in weak years (2024), A1 +21.96% and A2 +32.83% still contribute meaningfully on top of M1
- **A1/A2 win rates are structurally lower (20–25%)** — consistent with the afternoon noise analysis; positive EV comes from asymmetric win size, not frequency

---

## Finding 11 — A1/A2 Window Time & Bar Width Sweep

**Date**: 2026-04-03

**Base config**: `--top 3 --weights 50 30 20 --regime-filter --regime-ma 8 --window M1 09:30 3 --window A1 13:15 1 --window A2 15:00 1 --morning-split 100 --reversal --min-or-range 0.5 --min-or-range-windows M1`

**Base case 2025 return**: +215.70%

### A1 Start Time Sweep (2025, A2 fixed at 15:00/1-bar)

| A1 time | Total Return | A1 trades | A1 WR | A1 avg P&L% | A1 Return |
|---|---|---|---|---|---|
| **11:30** | **+218.36%** | 626 | 23% | -0.083% | +60.40% |
| 12:30 | +215.08% | 640 | 26% | +0.091% | +57.15% |
| **13:15 (base)** | **+215.70%** | 657 | 25% | +0.032% | +57.68% |
| 13:00 | +196.92% | 626 | 19% | -0.067% | +38.95% |
| 14:30 | +188.28% | 618 | 24% | -0.006% | +30.24% |
| 12:00 | +186.68% | 628 | 19% | -0.088% | +28.75% |
| 13:30 | +183.23% | 630 | 21% | -0.083% | +25.20% |
| 14:00 | +178.78% | 607 | 24% | -0.042% | +20.79% |

### A2 Start Time Sweep (2025, A1 fixed at 13:15/1-bar)

| A2 time | Total Return | A2 WR | A2 avg P&L% | A2 Return |
|---|---|---|---|---|
| **15:00 (base)** | **+215.70%** | 25% | -0.017% | +35.18% |
| 15:30 | +215.28% | 29% | +0.070% | +34.75% |
| 14:30 | +210.85% | 24% | -0.006% | +30.32% |
| 14:00 | +201.10% | 24% | -0.042% | +20.57% |

### Bar Width Sweep (2025)

| Config | Total Return | Trades | WR | Avg P&L% |
|---|---|---|---|---|
| A1 1-bar (base) | +215.70% | 657 | 25% | +0.032% |
| A1 2-bar | +200.78% | 605 | 23% | +0.009% |
| A1 3-bar | +187.52% | 595 | 28% | -0.025% |
| A2 1-bar (base) | +215.70% | 657 | 25% | -0.017% |
| A2 2-bar | +213.59% | 608 | 29% | +0.068% |
| A2 3-bar | +207.93% | 605 | 30% | +0.055% |

### Window Combo (2025)

| Config | Return | Notes |
|---|---|---|
| M1 + A1 + A2 (base) | +215.70% | |
| M1 + A1 only | +180.53% | A2 contributes +35pp |
| M1 + A2 only | +157.93% | A1 contributes +58pp |

### A1 11:30 — 5-Year Validation

Candidate from 2025 sweep: A1 shifted to 11:30 (mid-morning after M1 exits). Validated across all years:

| Year | Base (A1 13:15) | A1 11:30 | Δ |
|---|---|---|---|
| 2021 | +129.95% | +133.96% | **+4.01pp** |
| 2022 | +182.42% | +180.10% | -2.32pp |
| 2023 | +211.76% | +212.48% | **+0.72pp** |
| 2024 | +98.69% | +144.30% | **+45.61pp** |
| 2025 | +215.70% | +218.36% | **+2.66pp** |
| 2026 YTD | +88.72% | +76.95% | -11.77pp |
| **Score** | 2 wins | **4 wins** | |

### Conclusions

- **A2 at 15:00 is confirmed optimal** — 15:30 is essentially tied; everything earlier degrades meaningfully. No change needed.
- **1-bar is best for both A1 and A2** — wider bars improve WR slightly but reduce trade volume and total return every time.
- **Both A1 and A2 are necessary** — removing A1 costs ~-35pp, removing A2 costs ~-58pp in 2025.
- **A1 at 11:30 wins 4/6 years** and has a large +45.61pp advantage in 2024, but loses badly in 2026 YTD (-11.77pp). The 11:30 window captures a mid-morning continuation move that works well in trending/volatile years but underperforms in the current 2026 choppy regime where the post-lunch 13:15 signal is stronger.
- **Decision**: Keep A1 at 13:15 for now given 2026 market conditions. Revisit 11:30 if regime shifts back to sustained trending.

## Finding 12 — Options Replay Example: 2-Week Live Trade Simulation (2026-03-23 → 2026-04-02)

**Purpose**: Demonstrate options replay mode using MockContractSelector + mock_option_pricer.
Validates that the live trade engine produces meaningful P&L when run against real historical bars
with simulated fills (no live API calls).

**Params**: `--regime-filter --regime-ma 8 --window M1 09:30 3 --window A1 13:15 1 --window A2 15:00 1 --morning-split 100 --trade-type options --bearish-reentry --bullish-reentry --reversal --mock-trade-execution --top 2 --capital 10000`

**Note**: Apr 3 (Good Friday) excluded — market closed.

### Daily Results

| Date | Pre-market Picks | Cap P&L | Cap % | Best Trade | Exit Reason |
|---|---|---:|---:|---|---|
| Mon 2026-03-23 | SHOP, PLTR | +$1,680 | +16.80% | SNDK reversal +$910 | end_of_day |
| Tue 2026-03-24 | COIN, PLTR | +$2,340 | +23.40% | COIN bearish +$1,760 (+60.9% on option) | trailing_stop_ma20 |
| Wed 2026-03-25 | COIN, PLTR | −$250 | −2.50% | Choppy — reversals failed | — |
| Thu 2026-03-26 | EXPE, AMD | +$1,140 | +11.40% | AMD bearish +$860 | trailing_stop_ma20 |
| Fri 2026-03-27 | COIN, SHOP | +$460 | +4.60% | COIN/SHOP morning, afternoon flat | — |
| Mon 2026-03-30 | FN, CVNA | +$3,020 | +30.20% | CVNA bearish +$1,690 (+39.95%) | trailing_stop_ma20 |
| Tue 2026-03-31 | SHOP, FANG | +$550 | +5.50% | FN reversal +$1,380 end-of-day | end_of_day |
| Wed 2026-04-01 | CVNA, COIN | −$800 | −8.00% | Broad sell-off — all stops hit | — |
| Thu 2026-04-02 | COIN, SHOP | +$2,000 | +20.00% | SHOP reversal +$760, AMD hold +$900 | end_of_day |

### Weekly & Total Summary

| Period | P&L | Cap % | Running Portfolio |
|---|---:|---:|---:|
| Week 1 (3/23–3/27) | +$5,370 | +53.7% | $15,370 |
| Week 2 (3/30–4/2) | +$4,770 | +47.7% | $20,140 |
| **2-Week Total** | **+$10,140** | **+101.4%** | **$20,140** |

Starting $10,000 → **$20,140** in 9 trading days.
Note: daily cap % figures use a fixed $10,000 base (no daily compounding).

### Replay Command

```bash
PYTHONPATH=/Users/victorhuang/work/alpha_tech_tracker \
  python -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine run \
  --regime-filter --regime-ma 8 \
  --window M1 09:30 3 --window A1 13:15 1 --window A2 15:00 1 --morning-split 100 \
  --trade-type options --bearish-reentry --bullish-reentry --reversal \
  --mock-trade-execution --top 2 --capital 10000 \
  --replay-date 2026-03-24   # replace date for each day
```

### Observations

- Morning window (M1) was responsible for the largest single-day gains (3/24 COIN, 3/30 FN+CVNA).
- Reversal trades added meaningful P&L on 3/23 (SNDK +$910), 3/31 (FN +$1,380), 4/2 (SHOP +$760).
- The two losing days (3/25, 4/1) were choppy/sell-off sessions where reversals and continuations both failed — consistent with the regime filter's purpose.
- Options amplify gains vs stocks on big moves (COIN 3/24: 60.9% on the option vs ~10% stock move) but quantization ($0.10 tick) absorbs small moves as $0 P&L.

## Finding 13 — Signal Combination Matrix: R / B / U / D Interaction (2025–2026)

**Question**: Do `--reversal` (R), `--bearish-reentry` (B), `--bullish-reentry` (U), and `--doubledown` (D) compete with each other, or are they additive? What is the optimal combination?

**Params**: `--weights 60 40 --window M1 09:30 3 --window A1 13:15 1 --window A2 15:00 1 --morning-split 100 --top 2 --feed iex --doubledown-start 5`

### Full 16-Combo Matrix (2025 and 2026)

All 2^4 = 16 flag combinations tested. Key results sorted by return:

**2025:**

| Combo | Return | vs none |
|-------|--------|---------|
| **BD** | **+229.74%** | **+88.5pp** |
| RBD | +229.47% | +88.2pp |
| RD | +225.70% | +84.5pp |
| D | +201.72% | +60.5pp |
| BUD | +200.77% | +59.5pp |
| RBUD | +199.22% | +58.0pp |
| RUD | +196.43% | +55.2pp |
| none | +141.23% | — |
| U (alone) | +135.71% | -5.5pp |

**2026 (through Apr 10):**

| Combo | Return | vs none |
|-------|--------|---------|
| **RUD** | **+114.43%** | **+44.4pp** |
| RBUD | +108.79% | +38.7pp |
| RD | +105.14% | +35.1pp |
| UD | +101.94% | +31.9pp |
| BUD | +100.40% | +30.4pp |
| RBD | +100.35% | +30.3pp |
| none | +70.05% | — |
| BD | +91.57% | +21.5pp |

### Per-Signal Contribution Analysis

| Signal | 2025 effect | 2026 effect | Verdict |
|--------|-------------|-------------|---------|
| **R (reversal)** | +36pp alone; +24pp added on D | +15pp alone; +13pp added on D | Always positive |
| **D (doubledown)** | +60pp alone | +22pp alone | Always positive |
| **B (bearish-reentry)** | +28pp added on D (BD wins 2025) | -0.5pp on D, -4.8pp on RD | Trending years only |
| **U (bullish-reentry)** | -29pp on RD (worst conflict) | +9pp on RD | Volatile/reversal years only |

### 6-Year Consistency Check (RBUD vs RD vs BD vs RUD)

| Year | RBUD | RD | BD | RUD | Winner |
|------|------|-----|-----|-----|--------|
| 2021 | +144.25% | +134.07% | **+146.00%** | +134.78% | BD |
| 2022 | +232.10% | +229.34% | **+255.91%** | +218.80% | BD |
| 2023 | +291.34% | +227.81% | +204.26% | **+300.42%** | RUD |
| 2024 | **+137.81%** | +107.95% | +133.82% | +120.18% | RBUD |
| 2025 | +199.22% | +225.70% | **+229.74%** | +196.43% | BD |
| 2026 | +108.79% | +105.14% | +91.57% | **+114.43%** | RUD |

Delta vs RBUD (positive = RBUD is better, negative = RBUD is worse):

| Year | RD vs RBUD | BD vs RBUD | RUD vs RBUD |
|------|-----------|-----------|------------|
| 2021 | -10.2pp | +1.8pp | -9.5pp |
| 2022 | -2.8pp | **+23.8pp** | -13.3pp |
| 2023 | **-63.5pp** | **-87.1pp** | +9.1pp |
| 2024 | **-29.9pp** | -4.0pp | -17.6pp |
| 2025 | +26.5pp | **+30.5pp** | -2.8pp |
| 2026 | -3.7pp | -17.2pp | +5.6pp |

### Conclusions

- **B and U are regime-dependent and competing signals** — B (bearish-reentry) dominates in trending/bull years; U (bullish-reentry) dominates in volatile/reversal years. Running both together dampens the regime-specific gain but prevents regime-specific blowups.
- **BD dominates in trending years** (2021, 2022, 2025 — 3 wins) but collapses in 2023 (-87pp vs RBUD).
- **RUD dominates in volatile/reversal years** (2023, 2026 — 2 wins) but underperforms in trending years (2022: -13pp vs RBUD).
- **RD is never the best** and has the worst miss (2023: -63pp vs RBUD, 2024: -30pp). Not recommended as a standalone config.
- **RBUD (all signals on) is the most robust choice** — it acts as an ensemble hedge across B and U, captures the dominant signal each year, and never loses more than ~13pp vs the year's best combo. It wins outright in 2024 and is always competitive.
- **Enabling more than 2 signals is justified**: the B/U competition is intentional diversification, not waste. The all-on config smooths regime variance more reliably than any 2-flag subset.
- **Current default `--reversal --bearish-reentry --bullish-reentry --doubledown` is confirmed optimal** for an all-weather setup.

## Finding 14 — OR Range Filter Sweep: flat-OR guard vs min_or_range% threshold (2021–2026)

**Date:** 2026-04-18
**Config:** M1(09:30/3bar) + A1(13:15/1bar) + A2(15:00/1bar), top-2, weights 60/40, R+BRE+BUE+DD(start=10), feed=IEX, no-compound

### Background

The 0-min and 5-min hold-duration buckets show persistent losses, particularly in A1/A2 windows where a 1-bar opening range can be very narrow. The hypothesis was that a narrow OR range causes the fallback threshold to collapse to near-entry price, triggering instant exit on any bar noise — BUG-002. Two filters were evaluated:

1. **Flat-OR guard** (`or_range == 0`): skip any day where the entire opening window is a single price (guaranteed instant exit)
2. **`min_or_range` % threshold**: skip any day where OR range as % of price falls below a threshold (0.05%–0.20%)

### Flat-OR guard results

The flat-OR guard (`or_range == 0`) is already in the live signal engine (`signal_engine.py:206`). Adding it to `compute_signals_with_backtest` aligns the backtest with live behavior.

| Year | Baseline trades | After flat-OR | Removed | Delta P&L |
|------|----------------|---------------|---------|-----------|
| 2021 | varies | — | ~flat | small positive |
| 2025 | 1417→419* | — | 5 | +$215 |
| 2026 | 424 | 419 | 5 | +$215 |

*2026 data. Flat-OR removes ~5 trades/year, all guaranteed instant exits. Net effect: small positive P&L improvement, always correct to apply.

**Conclusion:** Flat-OR guard is unconditionally correct and is now the permanent default (`filter_flat_or=True`).

### min_or_range % sweep results

Tested thresholds 0.05%, 0.08%, 0.10%, 0.12% across 6 full years. All runs used flat-OR guard as the base.

**Delta P&L vs flat-OR base (+ = improvement, − = worse):**

| Threshold | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | **6yr total** |
|-----------|------|------|------|------|------|------|---------------|
| ≥0.05% | −$879 | −$348 | −$318 | −$344 | −$15 | +$13 | **−$1,891** |
| ≥0.08% | −$774 | −$485 | −$210 | −$351 | −$36 | +$110 | **−$1,746** |
| ≥0.10% | −$1,231 | −$601 | −$967 | −$1,205 | −$74 | −$7 | **−$4,085** |
| ≥0.12% | −$1,840 | −$928 | −$1,320 | −$1,101 | −$222 | −$804 | **−$6,215** |

**Win rate effect** (threshold ≥0.08%):

| Year | Base WR | ≥0.08% WR | Delta |
|------|---------|-----------|-------|
| 2021 | 45.2% | 45.3% | +0.1pp |
| 2022 | 43.3% | 42.9% | −0.4pp |
| 2023 | 43.6% | 43.6% | flat |
| 2024 | 43.7% | 44.3% | +0.6pp |
| 2025 | 44.4% | 44.6% | +0.2pp |
| 2026 | 53.0% | 53.9% | +0.9pp |

### Conclusions

- **`min_or_range` filtering is net-negative in every single year at every threshold tested.** The only exception is ≥0.08% and ≥0.05% in 2026 (small positives), which are isolated to one year.
- The 6-year total is negative at all thresholds: −$1,746 (best case at 0.08%) to −$6,215 (at 0.12%).
- Win rate improves slightly (+0.1–0.9pp at 0.08%) because the filter removes *both* winners and losers — but it removes winners faster than losers in aggregate.
- The narrow-OR trades that appear to be "guaranteed losers" are a mixed population: they generate real wins via the `or_bar_lookback` effective range correction and via random favorable bar moves. Removing them by OR% consistently destroys more value than it saves.
- **Do not add `min_or_range` as a live parameter or backtest default.** The only valid OR-range filter is the flat-OR=0 guard already in place.
- **Root cause of 0-min/5-min losses is BUG-002** (tiny OR range with A1/A2 1-bar window), but it cannot be cleanly addressed by a % threshold. The real fix would require a structural change to the fallback exit logic for narrow-range windows.

---

## Finding 15 — Minimum Hold Time: does forcing a 1-bar hold improve 0-min exits? (2025–2026)

**Date:** 2026-04-18
**Config:** M1(09:30/3bar) + A1(13:15/1bar) + A2(15:00/1bar), top-2, weights 60/40, R+BRE+BUE+DD(start=10), feed=IEX, no-compound, flat-OR filter on

### Question

The 0-min bucket (exits on bar_idx=0, the first post-OR bar) shows near-zero P&L (+$12.68 for 147 trades in 2026) with only 37% win rate. Would those trades improve if forced to hold one more 5-min bar before the stop or fallback is allowed to fire?

### Method

Added `min_hold_bars=1` parameter to `compute_signals_with_backtest`: when `bar_idx < min_hold_bars`, the exit evaluation is skipped entirely (arming still runs) and the trade is forced to continue. Compared baseline (`min_hold_bars=0`) vs `min_hold_bars=1` for 2025 and 2026.

### Results

| Year | Config | Trades | WR | Total P&L | Delta | 0-min P&L | 5-min P&L |
|------|--------|--------|----|-----------|-------|-----------|-----------|
| 2025 | base (min_hold=0) | 1391 | 43.0% | +$16,001 | — | -$4,104 (555 trades) | -$3,153 (225 trades) |
| 2025 | min_hold=1bar | 1374 | 43.3% | +$13,853 | **-$2,148** | $0 (0 trades) | -$10,372 (623 trades) |
| 2026 | base (min_hold=0) | 415 | 50.6% | +$11,385 | — | +$13 (147 trades) | -$57 (64 trades) |
| 2026 | min_hold=1bar | 411 | 47.0% | +$9,329 | **-$2,056** | $0 (0 trades) | -$1,595 (176 trades) |

**2025 bucket shift (min_hold=1bar):**

| Bucket | Base | min_hold=1 | Change |
|--------|------|------------|--------|
| 0 min | 555 trades, -$4,104 | 0 | all forced forward |
| 5 min | 225 trades, avg -$14.01, -$3,153 | 623 trades, avg -$16.65, -$10,372 | worse |
| 10 min | 116 trades, +$443 | 156 trades, -$547 | flips negative |

**2026 bucket shift (min_hold=1bar):**

| Bucket | Base | min_hold=1 | Change |
|--------|------|------------|--------|
| 0 min | 147 trades, +$13 | 0 | all forced forward |
| 5 min | 64 trades, avg -$0.88, -$57 | 176 trades, avg -$9.06, -$1,595 | 28x worse |
| 10 min | 35 trades, +$1,027 | 51 trades, +$849 | diluted |

### Conclusions

- **Forcing a 1-bar minimum hold hurts by ~$2,100/year in both 2025 and 2026.** This is consistent and not a noise effect.
- The 555 (2025) / 147 (2026) trades that fire a stop or fallback on bar_idx=0 are making the **correct** decision. The signal that triggered the exit (price moving immediately against the position) is real information — overriding it does not give the trade time to recover, it just lets the loss grow.
- When those 0-min trades are forced to hold one more bar, they arrive in the 5-min bucket with a much worse average loss (2025: -$14 → -$16.65 avg per trade; 2026: -$0.88 → -$9.06 avg). Win rate also drops: 2026 5-min WR falls from 38% → 34%, 2025 5-min from 31% → 28%.
- The 10-min bucket also degrades as some former 0-min trades extend into it without recovering.
- **Do not add `min_hold_bars` as a live or backtest parameter.** The 0-min exit is the right risk management response to an immediately adverse move. The `min_hold_bars` feature was removed after this analysis.

---

## Finding 16 — Consecutive Losing Day/Week Analysis: Intraday Conditions That Cause Drawdowns (2025–2026)

**Date:** 2026-04-23
**Config analyzed:** M1(09:30/3bar), top-1, weights 100%, R+BRE+BUE+DD(start=5), feed=IEX, no-compound
**Trigger:** 2026-W17 (Apr 20–23) went 0W/4L (−$533, −5.33%)

Full analysis moved to [`engine_configuration_weakness_hunt.md`](engine_configuration_weakness_hunt.md) — Weakness 1.

**Summary:** Three intraday QQQ failure modes drive all-loss weeks: (A) macro-micro contradiction — QQQ's 9:45 bar opposes the individual stock signal direction; (B) morning mean-reversion trap — OR closes at an extreme but QQQ reverses within 1–2 bars; (C) low-volume flat OR — OR range collapses below 0.30% with no directional information. BRU amplifies both Type A and Type B by re-entering into the same reversal that caused the primary hard stop. When QQQ macro-micro contradiction rate hits 40–50% in a week, losses are near-certain.

---

## Finding 17 — Double-Down Stop Mechanism and Gate Sweep (2021–2026)

**Date:** 2026-04-25
**Config:** M1(09:30/3bar) + A1(13:15/1bar) + A2(15:00/1bar), top-2, weights 60/40, R+BRE+BUE+DD(start=+5min), feed=IEX, no-compound, 17-ticker V3 pool

### Background

The double-down (DD) add-on leg previously used a **break-even stop** — `pnl_pct = max(0, raw_pct)`. This clamped all adverse exits to exactly 0%, which had two side-effects:

1. DDs that went against the position showed as 0% P&L and were invisible in the trade log (`dd_cap_pnl == 0` filtered them from display).
2. It masked the true DD win rate — in reality roughly half of all DDs exit adversely.

The actual count of DD opportunities per year (2021–2025) with the break-even stop ranged from 13 (2026 YTD) to 68 (2021 full year).

### Change 1 — Replace Break-Even Stop with 80% Bar-Range Stop

**New rule:** at DD check time (OR close + 5 min), the hard stop is set at:
- BULLISH: `stop = addon_entry − 0.80 × (addon_bar.High − addon_bar.Low)`
- BEARISH: `stop = addon_entry + 0.80 × (addon_bar.High − addon_bar.Low)`

The effective exit is `max(actual_exit, stop)` for BULLISH and `min(actual_exit, stop)` for BEARISH. The P&L is now signed (can be negative), and all DD legs are shown in the trade log with WIN/LOSS labels.

**Impact (2026 YTD, baseline 0.0 no gates):**

| Metric | Break-even stop | 80% bar-range stop |
|--------|----------------|--------------------|
| DDs shown | 13 (13W / 0L hidden) | 28 (13W / 15L) |
| Total cap P&L | +$12,402.90 | +$12,137.73 |
| Delta | — | −$265 |

The 15 previously-hidden DDs now surface as small losses averaging ~$17 each. The 13 winners are identical. The −$265 reduction is the true cost of losing DDs that break-even was masking.

**5-Year impact (baseline, no gates):**

| Year | Break-even P&L | Bar-range P&L | Delta | DD (W/L) |
|------|---------------|---------------|-------|----------|
| 2021 | — | +$12,879 | — | 68 (34W/34L) |
| 2022 | — | +$17,345 | — | 40 (20W/20L) |
| 2023 | — | +$23,457 | — | 64 (20W/44L) |
| 2024 | — | +$11,350 | — | 59 (23W/36L) |
| 2025 | — | +$17,311 | — | 63 (32W/31L) |

Key insight: **DD win rate is roughly 50/50 in normal years, and badly negative in 2023 (20W/44L) and 2024 (23W/36L).** The break-even stop was masking this — in those years many DDs were losing money and being silently reported as break-even.

### Change 2 — Momentum Gate (`--dd-min-progress`) and Viability Check (`--dd-viability-check`) — TRIED AND REMOVED

Two optional gates were implemented and swept across 2021–2026:

**Momentum gate:** require survivor's close at check bar to have moved ≥ `N × or_range` in signal direction from entry. Values swept: 0.10, 0.20, 0.30, 0.50.

**Viability check:** skip DD if survivor's close has crossed the wrong side of MA20 at check bar.

**Momentum gate sweep results (bar-range stop baseline, 2026 YTD):**

| progress | DDs fired | Total P&L | Delta vs 0.0 |
|----------|-----------|-----------|--------------|
| 0.0 | 28 (13W/15L) | +$12,138 | — |
| 0.10 | 20 | +$11,834 | −$304 |
| 0.20 | 17 | +$11,863 | −$275 |
| 0.30 | 14 | +$11,602 | −$535 |
| 0.50 | 8 | +$11,468 | −$670 |

**Momentum gate sweep — 5-year summary:**

| Year | p=0.0 | p=0.10 | p=0.20 | p=0.30 | p=0.50 |
|------|-------|--------|--------|--------|--------|
| 2021 | +$12,879 | −$292 | −$486 | −$556 | −$846 |
| 2022 | +$17,345 | −$169 | −$197 | −$414 | −$545 |
| 2023 | +$23,457 | −$208 | −$227 | **+$188** | **+$64** |
| 2024 | +$11,350 | −$172 | −$310 | −$545 | −$728 |
| 2025 | +$17,311 | −$466 | −$728 | −$970 | −$956 |

**Viability check:** zero effect in 2026 and minimal effect across all years. The check fires at the 9:50 check bar, too early for MA trailing stop pressure to have built up.

**Decision:** both gates **removed**. The momentum gate hurts P&L in 4 of 5 years (only marginally additive in 2023 at +$188 on a +$23k year). The viability check never fires in practice at the check time. Neither improves the strategy. The bar-range stop is retained as the sole DD hard stop.

### Conclusions

- **Break-even stop was masking the true DD win rate.** Replaced with 80%-bar-range stop — more realistic, reveals ~50% DD win rate in most years, ~33% in bad years.
- **The −$265 cost of the new stop in 2026 is acceptable** — it reflects real risk that existed but was hidden.
- **No filtering gate improves multi-year DD P&L.** The bar-range stop ensures DDs can never lose more than 80% of a single 5-min bar range, which is a natural and proportionate stop without needing additional entry gates.
- **DD is net-positive overall** even with real losses exposed: the break-even mechanic has been replaced by a tight proportionate stop that still allows the strategy to capture the upside when the survivor continues moving.


## Findings 19–21 — Bull Regime Parameter Fine-Tuning (May 2026)

**Date**: 2026-05-30  
**Moved to**: [`bull_case_param_fine_tune_05_2026.md`](bull_case_param_fine_tune_05_2026.md)

Three sessions of oracle gap analysis, OR bar count sweep, and stop-pct sweep for the May 2026 bull regime. Key outcomes:
- Remove CHTR from pool when QQQ > MA50 (+5.12pp May)
- Change `--stop-pct 0.40` → `--stop-pct 0.45` (+3.26pp May, neutral Apr+May)
- Keep 3 OR bars and top=1 (robust defaults confirmed)

Tuned config: May 2026 **+12.26%** vs +3.28% original and +9.52% QQQ B&H.

---

## Finding 18 — BRU MA50 Guard: Does Requiring Close > MA50 Improve Bullish Re-entry? (2025–2026)

**Question**: After a BULLISH position stops out, should the BRU (bullish re-entry) watcher require `close > MA50` in addition to `close > or_high` before re-entering a CALL — mirroring the BRE MA20 guard?

**Hypothesis**: If a stock breaks above OR high but is still below MA50, the broader trend is not confirmed and re-entering may be fighting the tape.

**Config**: `--regime-filter --regime-ma 8 --weights 50 30 20 --window M1 09:30 3 --window A1 13:15 1 --window A2 15:00 1 --morning-split 100 --reversal --bearish-reentry --bullish-reentry`, pool = V3 (17 tickers)

### Results

| Year | BRU (no guard) | BRU (MA50 guard) | Δ Return | Δ P&L | Picks |
|---|---|---|---|---|---|
| 2025 | +130.77% ($23,077) | +130.31% ($23,031) | −0.46 pp | −$46 | 1,674 (both) |
| 2026 YTD | +82.89% ($18,289) | +82.81% ($18,281) | −0.08 pp | −$8 | 590 (both) |

### Observations

- The MA50 guard has **essentially zero P&L impact** — less than $50 difference over a full year.
- Pick count is **identical** between guarded and unguarded runs — meaning the guard almost never blocks a BRU trade in practice.
- This makes sense: the original BULLISH entry signal already requires `close > MA20`. By the time price has recovered above OR high after a stop, it is almost always also above MA50 (a slower, lower barrier).
- The guard does filter edge cases in theory but they do not occur with meaningful frequency in the V3 ticker pool over 2025–2026.

### Decision

**Guard not applied.** The code was reverted to the simpler `close > or_high` condition for BRU. Adding a guard that never fires adds complexity without benefit.

### Open Question — BRU Fire Rate

BRU trades appear to fire very infrequently in live trading. The condition (`close > or_high` after a BULLISH hard stop within `bullish_reentry_max_bars=5`) requires a fast and large recovery move. The OR high breakout after a hard stop is a rare sequence. **Need to measure actual BRU fire rate across 2025–2026 and assess whether the condition parameters (max_bars, trigger threshold) should be loosened or the feature reconsidered.**
