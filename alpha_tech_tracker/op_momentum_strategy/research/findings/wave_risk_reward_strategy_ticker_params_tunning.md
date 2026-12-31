# Wave Risk/Reward — Ticker and Parameter Tuning

Does the `wave_risk_reward.py` setup work beyond the QQQ + SNDK window it was developed on, and
can its box settings be tuned per ticker? Studies run 2026-10-04 with
`analysis_scripts/wave_risk_reward_backtest.py` on cached Alpaca SIP 5-min bars. Background and
earlier findings: [`WAVE_RISK_REWARD_FINDINGS.md`](WAVE_RISK_REWARD_FINDINGS.md); usage:
[`guides/WAVE_RISK_REWARD_GUIDE.md`](../../guides/WAVE_RISK_REWARD_GUIDE.md).

## Summary

- **The setup is ticker-specific.** Over Jan 2 – Oct 2 2026 the best configuration (box signals
  + long-only opening drive, held to the close) made **+156.66% on SNDK but −8.74% on META**,
  after 5 bps costs.
- **On SNDK most of the total is the stock's rally** (+604% buy and hold). A buy-every-morning
  baseline made +137.90%; the edge is that a green first bar **doubles the return per trade**
  (+1.379% vs +0.734%) with half the trades.
- **On META nothing works, even before costs.** Every configuration loses after costs, the
  opening drive is about flat before them, and the green-first-bar filter is no better than
  buying every day.
- **Tuning META's box settings on 3 months does not survive out of sample.** Of 864 setting/exit
  pairs, 23 were profitable on Jul–Oct and only 6 of those also on Jan–Jun. The best tuned
  setting (+4.45%) lost 2.55% on the earlier 6 months; the 15 best had a median of −2.33% there.
- **Ticker selection looks more promising than per-ticker tuning:** the box and opening-drive
  setup only works clearly on strongly trending, high-volatility names.
- **AMD (Finding 4):** box signals have no directional edge (−10.73% before costs over 3 months);
  more fades only reach breakeven; the **wave pullback long** — added for AMD's impulse-wave
  style — made +4.36% (Jul–Oct) and +5.55% on the unseen Jan–Jun 2026.
- **But the pullback edge did not last into 2025 (Findings 5–8).** Tuning AMD's pullback settings
  overfit (best Jan–Jun setting +46.49%, then −11.14% on Jul–Oct); monthly re-tuning on 4 weeks
  lost in 2025 (−2.68%); the default lost 7.50% on AMD 2025. Only coarser waves (C1,
  `--min-wave-bar-ranges 3`) stayed positive on AMD in both years. The run-up and volatility
  triggers did not hold across years.
- **Deep bounce (Finding 9):** buying the first green bar after a deep down wave (≥ 2 × the median
  wave) made +6.09% over AMD's last 3 months (80% win) and +14.72% to +19.69% over 2026, but lost
  in every variant on 2025 (−5% to −20%).
- **Best AMD 2026 combination (Finding 10):** deep bounce + pullback long, +29.59% over Jan–Oct
  2026 with `target-trail` (110 trades, at most 2 open at once) — but −18.81% on 2025. The
  setups that work on AMD in 2026 are the same dip-buying idea and share the same bad year.
- **AMD 2025 works the other way (Finding 11):** shorting the top of a big up wave
  (`--deep-bounce short`) made +9.11% on 2025 and lost 14–31% in 2026. In 2025 almost all of
  AMD's +77% came overnight (in-session only +6%), so intraday rallies faded; in 2026 the session
  itself rose 86%, so dips recovered. Trailing in-session drift is a candidate regime switch.
- **No indicator picks the setup in advance (Finding 12):** daily-trend rules, 12 intraday
  indicators (~2,500 rules) and rotating by the setups' own recent results were chosen on 2025 and
  failed on 2026, or only worked in a narrow pocket. Rotating among the five wave setups with a
  slow rule was positive in both years, but no better than C1 alone in 2025.
- **The overnight hold is the biggest find (Finding 13):** buy the 15:55 close, sell the next
  open (`--overnight-hold`). On AMD with the daily-MA200 filter: +63.73% in 2025 and +43.73% in
  2026, and it sat out most of 2022 (+1.34%). Across 24 tickers it was positive on 19 of 24 in
  2025 and 18 of 23 in 2026 (median +23.5% / +10.7%, every day, 5 bps).
- **Which tickers to hold overnight (Finding 14):** rank monthly by 120-session total return
  (momentum) and hold the top 3–5. Chosen on 2025 (+60.52% vs +26.45% for all 24 tickers) and it
  held on 2026 (+67.86% vs +16.99%). A ticker's own overnight history does not predict its next
  overnight returns (correlation +0.01).
- **A per-ticker setup scan (Finding 15):** `wave_risk_reward_scan.py` backtests every setup on
  a ticker, picks exits on the first half of the period, checks them on the second, and recommends
  the setups that made money in both. AMAT's recommendation changed with its regime (overnight
  hold when its gains came overnight, intraday longs when they came in-session).
- **Back to 2020 (Findings 21–24, split-adjusted bars):** the weekly top-3 rotation that worked in
  2025–26 made only +3.3% over 2020–24 (all types) and about +12% (R1) on the allocated capital.
  Every short, box and bounce setup lost money in almost every year; only overnight holds and drive
  long made money, and both are long exposure. A choppy-ticker filter, a 10-session track-record
  filter and an MA50 gate did not help (Findings 20–21).
- **What does carry forward (Findings 22–24, chosen on 2020–22, checked on 2023–26):** overnight
  MA200 on the 2 strongest tickers (furthest above their 200-day MA and up most today), only when
  QQQ is above its 200-day MA, plus drive long on the 2 most volatile tickers that trigger. Up in 6
  of 7 years on four $10k slots (2022 −7%, 2021/2023/2025 +12–18%, 2024 +41%, 2020 +81%,
  2026 YTD +93%, +69% without MRNA), worst drawdown −$9.9k. **But see Finding 30: these numbers
  are on a ticker list chosen with hindsight.**
- **Without hindsight in the ticker list the edge mostly disappears (Finding 30):** on the actual
  Nasdaq-100's top 8 by the previous month's return, the same strategy made +70% compounded Jan 2020 –
  Oct 2026 (QQQ +253%, SPY +142%), vs +586% on the research list. Its advantage is defensive (2022
  −2.5% vs QQQ −33%); no setup earns in a bear market, so stepping aside is the defense (Finding 29).
- **The intraday clock is the same every year since 2020 (Finding 26):** the opening run tops at
  10:00, the morning low lands at 10:35–10:45 and its rebound tops at 11:35–11:45; 72–76% of the
  day's strongest up waves start before 11:30. Drive long's 65% failure rate in 2026 is normal, and
  a bad week does not predict the next (Finding 25).
- **But the clock can't be traded from a confirmed turn (Finding 27):** the morning-dip "second wave"
  entry (`--second-wave long`) lost in every form tried, and selling drive long earlier than the close
  always did worse.
- **Drive long's stop (Finding 28):** re-entering after the stop-out doesn't pay; the first bar's low is
  the right stop on the 2 most volatile tickers, while a 2% stop suits drive long on every signal
  (+28% profit in 2023–26 at about the same drawdown). Trading it only while the ticker is above its
  daily MA20 cut drawdowns on 22 of 28 tickers but total profit from +474% to +178%.
- **Share of the daily range caught (Findings 31–34, SNDK, SPOT, CRWD 2025–26):** the best setup, drive long held to
  the close, catches about 0.10 of SNDK's average daily range per session (7% of its up waves). Re-picking setups
  every 2 weeks on 20 sessions (+10%) did far worse than always drive long (+143%), and SNDK / QQQ MA crosses and
  QQQ trend changes did not predict drive long's bad days. Riding several waves can't catch more: a confirmed wave
  turn or reversal candle comes about 0.2 ADR after the low, while legs are only 0.3–0.4 ADR. A trailing stop helps
  a little in strong uptrends and a 10:30 day-type switch in choppy stretches; limit entries at VWAP / MA20 / the dip
  all lost. Drive long keeps about half of a trending stock's intraday move after the first bar.
- **Down-market shorts (Finding 37, nine down windows 2020–2026, gate: QQQ below its 50-day MA):** only the overnight
  short (7 of 9 windows, +1,114 summed, big in gap-driven crashes, −211 in up-market 2026) and the drive short with one
  re-entry below the stop level (7 of 9, +318) held up. The rally-high retest short looked best until a same-bar
  look-ahead was fixed; then it lost (5 of 9, −229).
- **$10k four-ticker portfolios in 2026 (Finding 38, 16 tickers):** drive long + the gated drive short was the best or
  near-best plan in three of four groups (+$7,189 summed); the gated overnight short lost in all four (−$4,559) and the
  overnight long paid only on overnight-type stocks (+$2,744 on LRCX AMAT AVGO PLTR). The drive-trail and re-entry
  options netted about even.
- **Up vs down markets in 2026 on the prod tickers (Finding 39, four windows):** the overnight hold and pullback long
  switch with the market (overnight always +0.86% / +0.25% per trade in the up windows, −0.29% / −0.81% in the down
  windows, every ticker the same way); drive long led the up windows but was flat in Jan – Mar; the short setups paid
  only from Oct 12, and the QQQ < MA50 gate switched about a week late at both 2026 turns.
- **Daily trend filters (Finding 40, 2020–2026):** the overnight hold kept its sign in all six 2025–26 up / down
  windows. Over four full years (2020, 2022, 2025, 2026) holding overnight only while QQQ is above its 200-day MA and
  up over 10 sessions summed +667% of trade return vs +181% every night (2022: −56 vs −579). The pullback and
  drive-short filters picked on the six windows did not hold over the full years. In the monitor as opt-in
  `--trend-filters overnight` (pullback kept as an option, drive-short removed).
- **Down-market setups (Finding 41, five 2025–26 down legs, 12 tickers):** only the drive short + re-entry (5 of 5
  legs, +373%) and the overnight short (4 of 5, +388%) paid; every other setup / exit was flat or negative. Behind a
  gate known at the time they roughly break even over 2020–2026 (best: drive short with QQQ < MA50 and down over 10
  sessions +23, overnight short with QQQ < MA200 +139, both mostly 2022). Shorts pay in a slow bear year, not in a
  quick drop and rebound; keeping the overnight long out saved more.
- **Picking tickers (Finding 42, 2020–2026):** most liquid stocks lose with the core setups; the ones that work trade
  heavily and move a lot. Each month take the top 150 stocks by dollar volume with a 4%+ daily range and hold the top
  5 by their last 63 sessions of core results: +$11,542 on $10k over 2020, 2022, 2023, 2025 and 2026, positive every
  year (2022 +$114 while QQQ fell 33%). Ranking without the screen failed. `ticker_screen.py` runs it.
- **The whole monthly process (Finding 43, eight years 2018–2026, hindsight removed):** screen top 5 each month,
  fixed setups (drive long, pullback long, overnight always) and the gated drive short made +$29,153, positive every
  year: +36% a year on the ~$9.7k of capital in use on an average day (+35% in years nothing was tuned on), about
  +18% a year on a $20k account. The overnight short and the monthly setup refresh both cost money over eight years.
  With 5 bps of extra slippage the result roughly halves and calm years lose.
  Top 3 earns more per dollar in use (+39% a year) but less in total; as one $12k account it returned +171% at fixed
  size and +404% compounding (worst drawdown −20% / −25%, never more than 3% below the start).
- **Options instead of stock (Finding 45, 2026 prints):** 10%-in-the-money options carry about 7× effective leverage
  and beat stock only at a round-trip spread of about 2% or less (+$41.8k vs +$7.1k at 1%); at the engine's live 5–12%
  spreads every setup loses. 5% ITM on all setups ran a $20k account down to $4,645; 10% ITM never ran short of cash.
  Only the drive long is worth a paper trial; keep the overnight in stock.
- **The prod monthly process over nine years, QQQ not traded (Finding 46):** +$34,829 over 2018–2026 (2023 included,
  2026 to Nov 6), every year positive: 38.9% a year on the ~$9.5k of capital in use on an average day (36.4% out of
  sample), 19.4% a year on $20k. Calm years make 4–10% on $20k, years with many volatile large stocks 24–42%. Taking
  QQQ out of the trade was neutral (−$258 over eight years). The overnight long made +$15,220 of the nine years'
  +$34,509 (2026 rerun to Nov 11): without it 11% a year on $20k instead of 19%, and 2019–2020 lose. Time-weighted
  over market hours only ~$4.3k of the $20k is open on average, but every year from 2020 reaches the $20k peak.
- **2026 against QQQ, margin leverage and live fill cost (Finding 47):** 2026 to Nov 20 +$6,513 (+32.6% on $20k)
  against QQQ held −0.95%, the drive short hedging July and November. 3× intraday / 2× overnight (the stock-margin
  limits) makes +$87.9k over 2018–2026 (49.5% a year on $20k, 24.6% at +5 bps); no start blows the account out, but
  the worst (Aug 28, 2020) bottoms at $10,871 (−46%) nine months later, and at +5 bps 2019–2021 lose. The live stock
  engine's limit fills cost ~4.5 bps a round trip, supporting 5 bps; the wave plan's 09:35 entries and stop-outs should
  cost more.
- **Re-entries in the prod plan (Finding 48):** over 2018–2026 dropping the drive short's re-entry makes +$1,097 more
  at 1× (+$35,350 vs +$34,253; +$3.3k at 3×/2×) with a smaller drawdown in 6 of 9 years; a drive long re-entry after a
  stop-out nets −$76 with the monitor's `--drive-reentry` stop (worse drawdown in 7 of 9, 2021 negative) and −$2,679
  without a stop. Re-entries don't pay on either side.
- **Filling the free slots with the opening drives (Finding 49):** doubling every opening drive makes +$50.4k over
  2018–2026 against +$35.4k, but it is leverage on the drive leg (2019–2021 below the current plan, worst drawdown
  −$5.3k). Doubling only the drive long while this month's picks' drive long made money over the last 21 sessions
  makes +$42.7k (24% a year on $20k against 20%), every year positive, 2020–2021 above the current plan, worst
  drawdown −$3.7k; lookbacks of 15–42 all beat the current plan. It adds size, not edge: 43% a year on the capital
  at work against 45%.
- **Idle cash in QQQ (Finding 50):** a trend-filtered QQQ sleeve (held while QQQ is above its 200-day MA and up over
  10 sessions) adds about +$7–8k over 2018–2026, held at $8k or overnight with free cash, at almost no extra
  drawdown, and pays most in 2019–2021 when the drives lost. Stacked on the picks-21 gated 2× drive long, with the
  sleeve sold down whenever the plan needs the cash: +$49.4k against +$35.4k, every year positive, worst drawdown
  −$3.7k, never past $20k. Intraday dip-buys of QQQ don't pay. On margin, 2× intraday / 2× overnight with a $16k
  sleeve makes +$96.5k (worst drawdown −$7.7k). Compounded at 1× it is +743% (27.1% a year) against QQQ held
  +307% (17.1%) and the Mag 7 held +988% (30.7%, with a −57% drawdown and hindsight in the pick).
- **A rotation fallback for the QQQ sleeve doesn't pay (Finding 51):** on the days QQQ's filter is off, holding the
  top trending ETF of 13 (SPY, QQQ, sectors, GLD, TLT) adds +$3.6k over nine years but only ~$300 a year beyond
  T-bills, wins 5 of 9 years and deepens the worst drawdown (−$4.2k against −$3.7k). The account uses ~45% of its
  cash on an average minute (peak ~73%, overnight ~46%).
- **Switching between 3× and 2× intraday doesn't beat 2× (Finding 52):** on margin, 3× only while the plan made money
  over the last 21 sessions makes +$112.5k (worst drawdown −47%), a 20% drawdown brake +$114.7k (−49%), against
  +$96.5k (−38%) at 2× and +$124.0k (−53%) at 3×; both earn less per $ of drawdown than 2×. 3×'s bad years (2020,
  2021) were up years for QQQ. Compounded with 40% tax on each year's gain, $20k becomes $77k at 1×, $228k at 2×/2×.
- **A ticker's intraday vs overnight split doesn't pick its setup (Finding 36):** within a window it always matches the
  better family, but measured on the previous 63 or 126 sessions it chose next month's winner 52–53% of the time
  (16 tickers, Jul 2025 – Oct 2026). Overnight holds won in H2 2025 and drive long in 2026 across the board; running
  both was the steadiest. Drive-trail beat drive long on 8 of 11 single-ticker checks, re-entry on 4 of 11.
- **Re-entering drive long above the stop-out level (Finding 35)** added +54 points over 11 ticker-periods of 2025–26
  (better in 6), mainly where drive long struggled; not yet checked on 2020–24.

## Method

- **Trades:** one per signal, entry at the signal bar's close, exit by `--exit` (`target`,
  `giveback` = out after giving back 32% of the best open profit once up 0.25 × risk, or `eod`),
  at the session close at the latest. A bar touching both stop and target counts as the stop; a
  gap through the stop fills at the open.
- **Costs:** 5 bps round trip unless noted.
- **Totals** are per-trade returns added together with a full position on every trade — not
  compounded, so not directly comparable with buy and hold.
- **Baselines** (one-off script, same trade rules): *buy 09:35 every day* — long at the first
  bar's close with the stop at its low; *green first bar* — the same, only when the first bar
  closes above its open.

---

## Finding 1 — SNDK, full year 2026

Jan 2 – Oct 2 2026, 188 sessions.

| Configuration | Trades | Win | Avg / trade | Total |
|---|---|---|---|---|
| box signals, `--exit target`, no costs | 143 | 41% | +0.003% | +0.45% |
| box signals, `--exit giveback` | 143 | 50% | +0.078% | +11.13% |
| box signals, `--exit eod` | 143 | 38% | +0.141% | +20.12% |
| box + `--opening-drive both`, `--exit giveback` | 332 | 50% | +0.236% | +78.33% |
| box + `--opening-drive both`, `--exit eod` | 332 | 38% | +0.454% | +150.75% |
| box + `--opening-drive long`, `--exit giveback` | 242 | 52% | +0.332% | +80.44% |
| **box + `--opening-drive long`, `--exit eod`** | 242 | 40% | **+0.647%** | **+156.66%** |

Against SNDK's own move:

| Reference | Trades | Avg / trade | Total |
|---|---|---|---|
| buy and hold (244.35 → 1719.35) | — | — | **+604%** |
| buy 09:35 every day, held to close | 188 | +0.734% | +137.90% |
| **green first bar only**, held to close | 99 | **+1.379%** | +136.54% |
| buy 09:35 every day, give-back exit | 188 | +0.373% | +70.16% |
| **green first bar only**, give-back exit | 99 | **+0.700%** | +69.32% |

- The opening drive is almost all of the profit: +130.62% of the +150.75% (189 trades, held to
  the close).
- The short drive is a small drag on SNDK this year (about −6% held to the close, −2% with the
  give-back exit), so long-only is better here.
- Box signals add +11% to +20%; with the give-back exit they lost in January, February, April
  and May and were mostly positive from June (July flat at −0.04%).
- By month (opening drive both, held to the close): Jan +24.6, Feb −11.0, Mar +21.4, Apr +5.3,
  May +26.8, Jun +15.6, Jul +23.6, Aug +26.5, Sep +20.1 (%). July made money even though SNDK
  fell 42% that month.

## Finding 2 — META, full year 2026

Jan 2 – Oct 2 2026, 189 sessions.

| Configuration | Trades | Win | Avg / trade | Total |
|---|---|---|---|---|
| box signals, `--exit target`, no costs | 146 | 35% | −0.013% | −1.88% |
| box signals, `--exit giveback` | 146 | 36% | −0.099% | −14.42% |
| box signals, `--exit eod` | 146 | 33% | −0.039% | −5.72% |
| box + `--opening-drive both`, `--exit giveback` | 334 | 43% | −0.069% | −23.05% |
| box + `--opening-drive both`, `--exit eod` | 334 | 30% | −0.045% | −15.10% |
| box + `--opening-drive long`, `--exit eod` (best) | 230 | 31% | −0.038% | −8.74% |
| box + `--opening-drive short`, `--exit eod` | 250 | 31% | −0.048% | −12.07% |

Against META's own move:

| Reference | Trades | Avg / trade | Total |
|---|---|---|---|
| buy and hold (663.04 → 728.07) | — | — | +10% |
| buy 09:35 every day, held to close | 189 | −0.013% | −2.37% |
| green first bar only, held to close | 84 | −0.036% | −3.03% |
| green first bar only, give-back exit | 84 | −0.095% | −7.99% |

- **No edge before costs either:** 5 bps takes about 17% off 334 trades, so the opening drive
  held to the close is roughly +1.6% before costs.
- By signal type (opening drive both, held to the close): opening drive −9.38% (188 trades),
  gap −3.96%, narrow-box breaks −1.15%, fades −0.03%.
- Only March (+6.5%) and August (+6.3%) were positive; April was worst (−12.7%). META chopped
  all year: four down months of 8–11%, then +30% in September.

### SNDK vs META

| | SNDK | META |
|---|---|---|
| Buy and hold, 2026 | +604% | +10% |
| Opening drive long + box, held to close | **+156.66%** | **−8.74%** |
| Green first bar, avg per trade (held to close) | +1.379% | −0.036% |
| Buy every day, avg per trade (held to close) | +0.734% | −0.013% |

Consistent with the earlier 20-ticker test (green first bar +0.14% per trade before costs): the
opening-drive edge is thin in general and only large on strongly trending, high-volatility names.

## Finding 3 — Tuning META's box settings (tune Jul–Oct, validate Jan–Jun)

**Question:** can the box settings be tuned so META works over the last 3 months — and does
that hold on a period the settings were not chosen on?

**Grid (432 settings × 3 exits, 5 bps):**

| Setting | Values |
|---|---|
| `--min-wave-bar-ranges` | 1.5, 2, 3 |
| `--min-box-waves` | 2, 3 |
| `--small-wave-ratio` | 1.0, 1.5 |
| `--max-box-height-ratio` | 1.5, 2, 3 |
| `--box-stop-ratio` | 0.2, 0.5, 1.0 |
| `--reversion-box-bars` | 6 (fades on), 999 (fades off) |
| `--regime-switch` | `ma-stack`, `off` |

Box signals only (no opening drive). Each setting runs once over Jan 2 – Oct 2 2026 and its
trades are split by entry date: **tune window Jul 2 – Oct 2**, **validation window Jan 2 –
Jul 1**. Settings with fewer than 20 tune-window trades were excluded from ranking.

| | Tune window (Jul–Oct) | Validation (Jan–Jun) |
|---|---|---|
| defaults, best exit (`eod`) | 48 trades, −4.19% | 98 trades, −1.52% |
| **best tuned:** wave 3, regime off, `eod` | 86 trades, **+4.45%** (+0.052% / trade) | 205 trades, **−2.55%** |
| 15 best tuned | all +0.4% to +4.5% | 5 of 15 profitable, median **−2.33%** |

- Only **23 of 864** setting/exit pairs were profitable in the tune window; **6** of those were
  also profitable in validation.
- **Correlation of tune vs validation totals: +0.26** — picking the best recent setting mostly
  picks noise.
- Even the best is about +0.05% per trade — the size of the 5 bps cost.

Settings profitable in both windows:

| Settings | Exit | Tune | Validation |
|---|---|---|---|
| defaults + `--regime-switch off` | eod | 110 trades, +0.80% | 234 trades, +4.36% |
| wave 2, box waves 3, small 1.0, height 1.5, stop 1.0, no fades, regime off | giveback | 22 trades, +1.93% (55% win) | 39 trades, +1.41% (69% win) |
| wave 3, box waves 2, small 1.5, height 3, stop 0.2, fades, regime off | eod | 81 trades, +1.33% | 207 trades, +1.47% |
| wave 2, box waves 3, small 1.0, height 1.5, stop 0.2, no fades, regime off | giveback | 22 trades, +1.25% | 39 trades, +1.17% |
| wave 2, box waves 3, small 1.0, height 2, stop 1.0, no fades, regime off | giveback | 24 trades, +1.02% | 43 trades, +0.85% |

Patterns:
- **The MA-stack regime switch hurts META:** all 15 best tuned settings and all 6 that held up
  have it off — the opposite of QQQ + SNDK (Findings 8 and 10 of the main doc).
- **Strict boxes with the give-back exit win often but rarely trade:** at least 3 box waves,
  small waves, a low height cap and a stop at the far side of the box give 54–69% win rates, but
  only about 7 trades a month at +0.02–0.09% each.

**Conclusion:** don't trade box signals on META. The most stable choice — defaults with
`--regime-switch off --exit eod` — is about breakeven after costs (+0.007% / +0.019% per trade).

---

## Finding 4 — AMD: why box signals fail, and the wave pullback

### Box signals, Jul 2 – Oct 2 2026 (65 sessions)

| Configuration (5 bps unless noted) | Trades | Win | Total |
|---|---|---|---|
| box signals, `--exit target`, no costs | 47 | 26% | −10.73% |
| box signals, `--exit giveback` | 47 | 36% | −8.64% |
| box signals, `--exit eod` | 47 | 21% | −20.39% |
| box, `--regime-switch off`, `--exit eod` | 106 | 21% | −38.19% |
| box + `--opening-drive long`, `--exit giveback` | 82 | 45% | −2.23% (the drive alone +6.41%, 35 trades) |

AMD buy and hold +17.7% (Jul −12%, Aug +2%, Sep +33%); green first bar with the give-back exit
+0.183% per trade vs +0.032% for buying every morning.

### Why the box signals fail

| AMD narrow-box breaks | Value |
|---|---|
| Moved the signal's way after 15 / 60 min | 44% / 48% (median ≈ −0.02%) |
| Box height | 0.34 × ADR |
| Stop distance (20% of the box) | ≈ 1 average 5-min bar range |
| Stopped out / target reached first | 67% / 4% |
| Median best open profit | 1.26R against a ≈ 3.5R target |

- **No direction:** a break of a small intraday box is a coin flip on AMD; the MA-stack regime
  adds nothing (the signals it blocked did the same as the ones it allowed).
- **Geometry:** a stop within one bar range and a 3.5R target need a clean trend. Widening the
  stop (`--box-stop-ratio` 0.5 / 1.0) raised the win rate (36% → 51%) but not the total
  (−8.6% to −9.8%) — the missing piece is direction, not room.
- **Gap signals chase:** entered 0.85 box heights past the edge, then reversed (30% / 40% the
  signal's way at 15 / 60 min); −8.12% of the −8.64% total.
- **Context matters** (narrow-box breaks pooled over AMD, SNDK and META, 178 breaks, 60-minute
  move): breaks that were also a new session high/low averaged +0.362% (46) vs −0.185% for the
  rest (132); with breakout-bar volume ≥ 1.5× average as well, 64% win and +1.09% mean — but only
  22 breaks.

### More fades and stop-and-reverse

Varying `--reversion-box-bars` (6 / 5 / 4 / 3), the regime switch and stop-and-reverse (target
exit, 5 bps): the best was **fade threshold 4, `ma-stack`, stop-and-reverse off: −3.22% over 64
trades, +2.35% without gap signals** (fades 37 trades, +3.40%). Allowing fades in trends made
them lose; stop-and-reverse lost in 23 of 24 settings; gap signals were the largest loss in
every setting. Not validated out of sample.

### Wave pullback

AMD has few tight boxes and moves in impulse waves, so `--wave-pullback` was added (main doc,
Finding 15). Pullback longs, threshold 2, `--exit target-trail`, 5 bps:

| | Trades | Win | Total | Avg / trade |
|---|---|---|---|---|
| Jul 2 – Oct 2 | 18 | 61% | **+4.36%** | +0.242% |
| Jan 2 – Jul 1 (unseen) | 27 | 56% | **+5.55%** | +0.205% |

The only AMD setup positive in both windows; pullback shorts lost (−3.34% / −12.48%, `target`).

## Finding 5 — Tuning AMD's pullback settings (Jan–Jun tune, Jul–Oct 2026 check)

New options made the pullback levels tunable (`--pullback-touch-fib`, `--pullback-floor-fib`,
`--pullback-stop-fib`, `--pullback-target-ext`). Grid: wave size 1.5 / 2 / 3, impulse threshold
1.5 / 1.75 / 2 / 2.5 / 3, touch 23.6 / 38.2 / 50%, entry floor 50 / 61.8 / 78.6%, stop 78.6 /
88.6 / 100 / 115%, target extension 1.0 / 1.272 / 1.618, five exits — 7,425 setting/exit pairs,
pullback longs only, 5 bps. A fast replay (impulses recorded once per wave size, pullback logic
replayed) reproduced the real script exactly (default: 27 trades +5.55%, 18 trades +4.36%).

| | Tune: Jan 2 – Jul 1 | Check: Jul 2 – Oct 2 |
|---|---|---|
| best tuned (wave 1.5, threshold 1.5, touch 23.6%, held to close) | +46.49% (82 trades) | **−11.14%** |
| 20 best tuned | median +44.90% | **0 of 20 positive**, median −12.40% |
| default | +5.55% | +4.36% |

- AMD rose **147%** Jan–Jun (vs +17.7% Jul–Oct); 99% of settings made money there, so tuning
  rewarded the loosest dip-buying. **Correlation of tune vs check: −0.48.**
- Reverse direction (tune on the choppier Jul–Oct, check Jan–Jun): the 20 best were all positive
  on Jan–Jun (median +8.82%) — settings that survive chop also survive a trend.
- Families that held on Jul–Oct across all their combinations: wave size 3 (99% positive vs 34%
  for 1.5), threshold 3 (97%), touch 50% (77%).

Candidates in the real backtest (pullback longs, 5 bps):

| Setting | AMD Jan–Jun | AMD Jul–Oct | SNDK Jan–Jun | SNDK Jul–Oct | META Jan–Jun | META Jul–Oct |
|---|---|---|---|---|---|---|
| default | +5.55% | +4.36% | +10.96% | +5.16% | +1.62% | +1.35% |
| C1: wave size 3 | +3.62% | +4.29% | +9.53% | +4.21% | +2.38% | +3.67% |
| C2: wave 3, threshold 1.75, touch 23.6%, trail 25% | +16.22% | +12.52% | +9.07% | −0.94% | −0.36% | +3.71% |
| C3: wave 3, threshold 1.5, touch/floor 50%, trail 25% | +8.08% | +9.56% | −3.32% | −1.83% | −0.86% | −3.70% |
| C4: wave 2, threshold 1.75, touch/floor 50%, trail 25% | +9.61% | +8.95% | −4.09% | −2.74% | +0.12% | −3.91% |

C2 was chosen on AMD's Jul–Oct (in-sample there); C3 and C4 are clearly fitted to AMD.

## Finding 6 — Rolling walk-forward: tune on 4 weeks, trade the next month

Each month, the best setting over the previous 20 sessions (≥ 3 trades) is traded the following
month. Fixed settings and the hindsight-best per month for comparison (AMD, pullback longs, 5 bps):

| | 2026 Feb–Sep | months > 0 | 2025 Feb–Dec | months > 0 |
|---|---|---|---|---|
| default (fixed) | +10.37% | 4/8 | −7.86% | 3/11 |
| C1 (fixed) | +7.87% | 4/8 | **+5.36%** | **7/11** |
| C2 (fixed) | **+29.25%** | **8/8** | −1.16% | 5/11 |
| re-tuned monthly | +24.74% | 7/8 | −2.68% | 4/11 |
| re-tuned, strict family (wave ≥ 2, threshold ≥ 1.75, target exits) | +20.29% | 6/8 | −1.59% | 3/11 |
| hindsight best each month (ceiling) | +80.97% | 8/8 | +71.65% | 11/11 |

- **Re-tuning chases the last regime.** In 2026 it moved to the loosest settings after the
  April–June run (AMD +74% / +46% / +13%) and lost **14.65% in July** when AMD fell 18%; strict
  settings came through almost unhurt (C2 +1.83%, default −3.31%). The pick changed every month.
- The hindsight ceiling shows the opportunity exists, but a 4-week lookback cannot find it.

**Triggers** (conditions over the trailing 20 sessions vs the default's next 20 sessions; rolling
daily, overlapping samples):

| Condition | 2026 next-20 mean (% > 0) | 2025 next-20 mean (% > 0) |
|---|---|---|
| strategy made money / lost money | +1.29% (64%) / +1.26% (54%) | −1.06% (28%) / −0.54% (36%) |
| AMD up > 10% / not | +0.85% (52%) / +1.54% (63%) | −1.18% (26%) / −0.37% (38%) |
| daily range above / at or below median | −0.27% (42%) / **+2.82% (76%)** | −0.57% (40%) / −0.89% (26%) |

- The strategy's own recent result predicts nothing.
- **Volatility reversed between years** (calm was good in 2026, slightly worse in 2025); as a
  gate it also removed good trades (C2 2026: +29.25% → +13–21%).
- Only the run-up pattern pointed the same way in both years — tested in Finding 8.

## Finding 7 — AMD, full year 2025 (nothing tuned on it)

AMD 2025: +75.1% buy and hold (122.29 → 214.18), mostly calm (daily range 3–4%; April 6.2%,
Oct–Nov 5–5.6%). 5 bps costs:

| Configuration | Trades | Win | Total | Same in 2026 |
|---|---|---|---|---|
| pullback long, default, target-trail | 62 | 44% | **−7.50%** (3/11 months up) | positive |
| **pullback long, C1** | 23 | 61% | **+5.36%** (7/11) | positive |
| pullback long, C2 | 52 | 54% | −1.16% (5/11) | positive |
| pullback short, default | 49 | 59% | +4.01% | lost |
| box signals, target exit | 169 | 36% | −3.03% | lost |
| long opening drive, held to close | 135 | 32% | +12.05% | lost |
| long opening drive, give-back exit | 135 | 44% | −10.58% | +6.41% (3 months) |
| buy 09:35 every day, held to close | 250 | 23% | +8.24% | — |

The default pullback lost even in AMD's strongest months (June +28%: −2.72%; July +27%:
−0.27%). The direction that works flips by year: pullback shorts and the long drive held to the
close made money in 2025 and lost in 2026.

## Finding 8 — Run-up filter (negative) and pullback longs across years

**Filter:** skip a pullback long when the ticker's return over the previous 20 sessions (close 21
sessions back to yesterday's close) exceeds a threshold. Tested at 5 / 10 / 15 / 20% on AMD, SNDK
and META, 2025 and Jan–Oct 2026, for the default, C1 and C2: at every threshold it improved only
**1–2 of 6** ticker/year cells and lowered the combined total in almost every case. It helps in
losing years (SNDK 2025 default −10.68% → up to +2.88%) but removes the best trades in winning
years (AMD 2026 default +9.91% → about +0.5%). Not useful.

Pullback longs without the filter (target-trail, 5 bps):

| Setting | AMD 2025 | AMD 2026 | SNDK 2025 | SNDK 2026 | META 2025 | META 2026 | Positive |
|---|---|---|---|---|---|---|---|
| default | −7.50% | +9.91% | −10.68% | +16.12% | −2.64% | +2.97% | 3/6 |
| **C1** (`--min-wave-bar-ranges 3`) | **+5.36%** | **+7.91%** | −12.75% | **+13.74%** | −2.34% | **+6.05%** | **4/6** |
| C2 (AMD-tuned) | −1.16% | +28.73% | −5.08% | +8.13% | −7.14% | +3.35% | 3/6 |

All three lost on SNDK and META in 2025. C1 is the most consistent, and the only one positive on
AMD in both years.

## Finding 9 — Deep bounce: buy the first green bar after a deep down wave

`--deep-bounce` (off by default): when a down wave at least `--deep-wave-ratio` (2) × the median
lookback wave size finishes — the Wave module ends it once price bounces 23.6% off the low — the
first green bar fires `bounce long` while price is still below the target. Stop at the wave low −
`--deep-bounce-stop-buffer` (0.1) × wave size; target `--deep-bounce-target-fib` of the wave back
up (0.5 = half way, 1.0 = its start). Mirror for shorts after a big up wave.

AMD deep-bounce longs, box signals off, 5 bps (depth 1.5 / 2 / 3 × target 0.5 / 1.0 × four
exits × with/without a price-above-MA200 filter were tested). Depth 2, target half way:

| Exit | Jul 2 – Oct 2 2026 | Jan 2 – Oct 2 2026 | 2025 |
|---|---|---|---|
| `target` | 20 trades, **80%** win, **+6.09%** | 65, 71%, +14.72% | 78, 58%, **−10.71%** |
| `target-trail` | 20, 80%, +4.26% | 65, 65%, **+19.69%** | 78, 56%, −11.31% |
| `giveback` | 20, 70%, +0.87% | 65, 58%, +5.80% | 78, 62%, −5.16% |
| `eod` | 20, 45%, −3.15% | 65, 51%, +21.37% | 78, 40%, −14.57% |

- **All 24 setting/exit combinations lost on 2025**, even at 56–62% win rates: the stop sits
  well below the entry while the half-way target is close, so losers outweigh winners.
- The **MA200 trend filter** cut the 2025 loss (best −1.01%) but removed most of the 2026 gain
  (4 trades in the last 3 months).
- Depth 1.5 is too loose (more trades, worse results); depth 3 too rare (8 trades in 3 months).

## Finding 10 — Combining the setups that worked for AMD in 2026

Box signals off, 5 bps, each signal traded independently (overlapping positions allowed; "max
open" is the most trades open at once). Wave size 3 is shared by every setup in the run.

| Setup | Exit | Jul–Oct 2026 | Jan–Oct 2026 | 2025 | Max open (2026) |
|---|---|---|---|---|---|
| deep bounce | target-trail | +4.26% | +19.69% | −11.31% | 1 |
| pullback long | target-trail | +4.36% | +9.91% | −7.50% | 1 |
| pullback long, wave 3 (C1) | target | +4.55% | +10.66% | **+5.54%** | 1 |
| long opening drive | target-trail | +0.89% | **−8.30%** | −11.17% | 1 |
| **deep bounce + pullback** | **target-trail** | **+8.62%** | **+29.59%** (110 trades, 62% win) | −18.81% | 2 |
| deep bounce + pullback | target | +10.26% | +23.99% | −17.99% | 2 |
| deep bounce + pullback, wave 3 | target | +7.96% | +19.78% | −9.39% | 2 |
| bounce + pullback + drive | target-trail | +9.51% | +21.29% | −29.98% | 3 |
| bounce + pullback + drive, wave 3 | target | +13.03% | +6.53% | −12.63% | 2 |

- **Deep bounce + pullback long is the best AMD 2026 combination.** The two rarely overlap (10
  of 110 trades), so the total is close to the sum of its parts (+19.69% + +9.91%).
- **The long opening drive lost over 2026** (−13.52% with `target`, −8.30% with `target-trail`)
  and drags every combination it joins — its 3-month gain was not representative.
- **Every 2026 winner loses on 2025.** Combining doubles the 2026 gain and roughly doubles the
  2025 loss: the setups are all dip-buying, so they share the same good and bad years.
- The only AMD setting positive in both years is still **C1 alone** (`target` exit: +10.66% in
  2026, +5.54% in 2025).

Run the best 2026 combination:

```bash
python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.wave_risk_reward_backtest \
  --tickers AMD --start 2026-01-02 --end 2026-10-02 --no-box-signals \
  --deep-bounce long --wave-pullback long --exit target-trail --cost-bps 5
```

## Finding 11 — Shorting the top of a big up wave, and why AMD's years are opposites

`--deep-bounce short`: after an up wave at least `--deep-wave-ratio` × the median lookback wave
size finishes, short the first red bar; stop at the wave high + 0.1 × wave size, target
`--deep-bounce-target-fib` of the wave back down. Same grid as Finding 9 (depth 1.5 / 2 / 3 ×
target 0.5 / 1.0 × four exits × with/without a price-below-MA200 filter), box signals off, 5 bps.
Depth 2, target half way:

| Exit | **2025** | Jan 2 – Oct 2 2026 | Jul 2 – Oct 2 2026 |
|---|---|---|---|
| `target` | 81 trades, 70% win, **+3.99%** | −13.88% | −0.53% |
| `target-trail` | 81, 68%, **+9.11%** | −20.90% | −4.06% |
| `giveback` | 81, 70%, **+7.08%** | −20.61% | −4.87% |
| `eod` | 81, 53%, **+4.34%** | −27.12% | −4.83% |

- All 8 depth-2 setting/exit combinations were positive on 2025 (target 1.0: +3.14% to +6.28%);
  depth 3 smaller (+1.2% to +3.6%); depth 1.5 lost.
- It is the mirror of the deep-bounce long: heavy losses in 2026 (−14% to −31% over Jan–Oct).
- Requiring a downtrend (price below the 5-min MA200) made it worse: the rallies worth fading in
  2025 happened while AMD trended up.

### Overnight vs in-session returns

| AMD | Total | Overnight (prior close → open) | In-session (open → close) | Dips ≥ 2% that recovered over half | Rallies ≥ 2% that gave back over half |
|---|---|---|---|---|---|
| 2025 | +77% | **+68%** | **+6%** | 32% of 98 | 39% of 98 |
| Jan–Oct 2026 | +196% | +59% | **+86%** | 46% of 76 | 35% of 98 |

In 2025 almost all of AMD's gain came **overnight**; within the session price went roughly
nowhere, so intraday rallies faded and dips kept falling. In 2026 buyers lifted the stock
**during** the session, so dips recovered. Every setup here trades only within the session, which
is why dip-buying and rally-fading swap places between the two years.

### Working AMD setups by year type (5 bps)

| Year type | Setup | Result |
|---|---|---|
| **2025-style** (gains overnight, flat in-session) | deep-bounce short, depth 2, `target-trail` | **+9.11%** (2025) |
| | long opening drive, held to the close | +12.05% (2025) |
| | pullback short, default | +4.01% (2025) |
| **2026-style** (strong in-session drift) | deep bounce long + pullback long, `target-trail` | **+29.59%** (Jan–Oct 2026) |
| **Both years** | pullback long C1 (`--min-wave-bar-ranges 3`) | +5.36% (2025), +7.91% (2026) |

**Candidate regime switch (untested):** in-session drift is measurable in real time — e.g. the sum
of open-to-close returns, or the dip-recovery rate, over the trailing 20 sessions. Trade the long
dip-buying setups when it is positive and short the tops of big up waves when it is flat or
negative. Unlike the triggers rejected in Findings 6 and 8, it has a mechanism behind it; it still
needs a point-in-time backtest across both years.

Run the 2025-style setup:

```bash
python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.wave_risk_reward_backtest \
  --tickers AMD --start 2025-01-02 --end 2025-12-31 --no-box-signals \
  --deep-bounce short --exit target-trail --cost-bps 5
```

## Finding 12 — Picking the setup in advance: indicators and rotation (negative)

The question: can something known each morning tell a 2026-style day (dips recover → long
setups) from a 2025-style day (rallies fade → short big-wave tops)? Long side = deep bounce long +
pullback long; short side = `--deep-bounce short`; target-trail, 5 bps. Rules were chosen on 2025
and tested unchanged on Jan–Oct 2026; each indicator uses data up to the previous close.

**Daily trend** (above daily MA20 / 50 / 200, MA20 and MA50 slope, MA20 > MA50, full stack, 20-day
return, 20-day in-session drift; singles and AND/OR pairs, 243 rules):

| | 2025 | 2026 |
|---|---|---|
| short Jan–May, long Jun–Dec (switch on the daily trend) | **−15.26%** | — |
| "above daily MA200 → long, else short" | −13.69% | +29.59% |
| 20 best rules on 2025 | +3.3% to +6.9% | **1 of 20 positive**, median −11.74% |
| MA20 > MA50 > MA200 and 20-day return up → long, else short | +3.27% | +11.40% |

In 2025 the long setups lost every month after AMD turned up (Jun–Dec −14.66%) while the short
made +9.70% in that uptrend — the daily trend shows which way AMD moves across days, not whether
intraday dips recover.

**Intraday indicators** (trailing 20 sessions: dip-recovery rate, rally-fade rate, in-session vs
overnight return, close location, 5-min autocorrelation, closes above VWAP, gap-fill rate, ADR,
relative strength vs QQQ, QQQ above MA50, QQQ in-session drift, setup momentum; ~2,500 rules):
the 20 best on 2025 were **all negative on 2026** (median −16.02%). The one survivor, "5-min
autocorrelation > 0 → long, else short" (+8.31% / +16.63%), was fragile: neighbouring
cutoffs/lookbacks often lost in one year, the 10-session lookback lost in 2025 at every cutoff,
SNDK lost in 2025 at every setting and META in most.

**Rotation by the setups' own recent results** (shadow-trade every setup; trade those with
traction, using only trades closed before the day; every variant reported, none chosen):

| Universe | 2025 | 2026 |
|---|---|---|
| all 10 setups (box, drive, pullback, bounce, both sides) | 11 of 12 rules negative | mixed |
| five wave setups (bounce long/short, pullback long/short, C1) | 3 of 12 positive | **12 of 12 positive** (+7.23% to +28.84%) |
| best slow rules, five wave setups | top 2 by trailing 40 sessions +2.04%; top 1 by 60 sessions +2.62%; last 10 trades +1.53% | +12.33%; +9.36%; +7.23% |

Rotation catches a strong edge (2026's deep-bounce long) but not a small, steady one (2025's
short): normal losing streaks switch it off. Each setup's edge persisted for several quarters,
then flipped around the turn of the year — a trailing rule sees the flip about a quarter late.

## Finding 13 — Overnight hold: buy the close, sell the next open

`--overnight-hold always|ma200|ma20-ma200|ma50-rising`: buy the session's 15:55 bar close
(market-on-close), sell the next session's first bar open (market-on-open), no stop or target.
Filters use daily moving averages of session closes including today's.

**Why:** every other setup here is flat by the close, and AMD's return often comes overnight:

| AMD | Buy and hold | Overnight part | In-session part |
|---|---|---|---|
| 2022 | −55% | −22% | −42% |
| 2023 | +124% | +21% | **+89%** |
| 2024 | −10% | **+64%** | −46% |
| 2025 | +77% | **+68%** | +6% |
| Jan–Oct 2026 | +196% | +59% | **+86%** |

**AMD, 5 bps:**

| Filter | 2022 | 2023 | 2024 | 2025 | Jan–Oct 2026 | Total |
|---|---|---|---|---|---|---|
| every day | **−31.87%** | +5.02% | +44.23% | +51.28% | +43.73% | +112.39% |
| **close above daily MA200** | **+1.34%** (45 trades) | −3.89% | +13.41% | **+63.73%** | **+43.73%** | **+118.32%** |
| close above MA20 and MA200 | −14.17% | +0.48% | +17.67% | +60.93% | +35.23% | +100.14% |
| daily MA50 rising | −23.82% | +13.49% | +9.38% | +69.24% | +37.80% | +106.09% |

The MA200 filter sat out most of the 2022 bear market at the cost of a smaller 2024 (AMD spent
much of 2024 below its MA200 while still gaining overnight). Worst single nights: −6% to −11%.

**24 tickers, 5 bps** (AMD APP ARM AVGO COIN CRWD DDOG HOOD IONQ JPM LLY LUNR META MU NVDA OKLO
PLTR QCOM QQQ RDDT RKLB SNDK SNOW TSLA):

| Filter | 2025: positive / median | Jan–Oct 2026*: positive / median / worst ticker |
|---|---|---|
| every day | **19 / 24**, **+23.51%** | **18 / 23**, **+10.70%**, APP −62.42% |
| close above daily MA200 | 18 / 24, +22.55% | 16 / 23, +3.69%, TSLA −17.31% |
| daily MA50 rising | 20 / 24, +22.64% | 13 / 23, +1.00%, RDDT −24.91% |

\* CRWD excluded in 2026: a 4-for-1 split on 2026-07-02 (772.45 close → 191.44 open) shows as a
−75% night because the cached 5-min bars are not split-adjusted.

- **Every day was positive in both years on 14 tickers** (AMD, AVGO, DDOG, HOOD, IONQ, META, MU,
  NVDA, OKLO, PLTR, QQQ, RKLB, SNDK, SNOW); with the MA200 filter on 12. Biggest: SNDK (+92% /
  +106%), MU (+73% / +97%), AVGO, APP 2025, OKLO, AMD.
- **The filter trades upside for protection.** In 2026 MA200 cut big losers (APP −62% → −8%,
  COIN −29% → +7%, TSLA −26% → −17%) but also skipped winners still gaining overnight while below
  their MA200 (OKLO, IONQ, RKLB, SNOW), so its median fell to +3.69%.
- **Consistent losers** are tickers whose gains come in-session: CRWD and LLY 2025, QCOM and ARM
  2025, JPM — the in-session / overnight split decides it, as on AMD.

**Caveats:** overnight gap risk (single nights −10% to −36%, e.g. LUNR −35.8%, IONQ/OKLO −22%),
earnings nights (no earnings calendar here), market-on-close / market-on-open fills may cost more
than 5 bps, unadjusted data breaks around splits, and the long-only overnight effect is a known
anomaly that can fade. It has also only been tested in 2022–2026.

```bash
python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.wave_risk_reward_backtest \
  --tickers AMD --start 2025-01-02 --end 2025-12-31 --no-box-signals --overnight-hold ma200 --cost-bps 5
```

## Finding 14 — Which tickers to hold overnight: momentum

Monthly walk-forward on the 24 cached tickers, Jan 2025 – Sep 2026: at each month start, rank
tickers using only data up to the previous session, hold the picks overnight every night of the
month (15:55 close → next open, 5 bps per night), equal weight. Nights with |log gap| > 0.5 are
treated as splits (flat). Totals are the average per ticker held, summed over the months.
Baseline — all 24 tickers every night: **+26.45% (2025), +16.99% (Jan–Sep 2026)**.

| Ranked by (trailing) | Picks | 2025 | 2026 | Beats all 24 in both |
|---|---|---|---|---|
| **total return, 120 sessions (momentum)** | **top 3** | **+60.52%** | **+67.86%** | **yes** |
| total return, 120 sessions | top 5 | +33.09% | +51.98% | yes |
| total return, 60 sessions | top 5 | +40.62% | +38.29% | yes |
| total return, 60 sessions | top 10 | +35.07% | +33.63% | yes |
| overnight return, 60 sessions | top 3 | +41.01% | +25.88% | yes |
| overnight return, 120 sessions | top 3 | +7.18% | +68.20% | no |
| overnight minus in-session, 60 / 120 sessions | top 3–10 | +9.6% to +22.9% | +3.9% to +51.1% | mostly no |
| close above daily MA200 | all that qualify | +23.27% | +28.30% | no |

- **Every momentum variant beat holding all tickers in both years**, and the bottom-ranked
  tickers did much worse (120-session top 3 vs bottom 3: +60.52% vs +11.50% in 2025, +67.86% vs
  +4.27% in 2026). The best rule on 2025 was also the best on 2026.
- **A ticker's own overnight history does not select:** overnight returns in consecutive
  60-session blocks are uncorrelated (+0.01), and "gains come overnight" picked worse tickers than
  its bottom ranks.
- **Top-3 picks:** 2025 mostly OKLO, HOOD, RKLB, PLTR; 2026 mostly SNDK (11 of 21 months) and MU
  (10). 14 of 21 months positive; worst month −10.4% (Feb 2026), best +29.9% (Oct 2025). Top 5:
  also 14 of 21, worst −12.4% (LUNR −49.5% in March 2025).
- **Caveat — biased universe:** the 24 tickers were cached because they were hot names in
  2025–26, so momentum is picking from a list already full of winners. The real test is a broad
  universe (e.g. the Nasdaq-100), not yet cached.

## Finding 15 — Finding the setups for a new ticker: `wave_risk_reward_scan.py`

The scan backtests every setup on its own over a period split in two halves by session count:
box breaks, box fades, gap signals, drive long/short, pullback long/short, pullback long C1, deep
bounce long/short, overnight always / ma200. Each intraday setup's exit is chosen on the first
half and checked on the second. Recommended = positive in both halves with ≥ 5 trades in each
(one per overlapping family, by first half); the combination's result is the sum, since the setups
trade independently. 5 bps.

| Ticker, period | Overnight / in-session (1st half, 2nd half) | Recommended (exit) | Combined 1st / 2nd half |
|---|---|---|---|
| AMD, 2025 | +2% / +12%, +65% / −6% | pullback long C1 (target), bounce short (target-trail), overnight ma200 | +14.35% / +64.03% |
| AMAT, Oct 2025 – Oct 2026 | +28% / +25%, +60% / −3% | drive short (eod), pullback long C1 (target), overnight always | +27.12% / +54.61% |
| AMAT, 2025 | −1% / +19%, −2% / +37% | box break (giveback), drive long (giveback), pullback long (eod), overnight ma200 | +14.70% / +14.60% |
| SNDK, Oct 2025 – Oct 2026 | +134% / +148%, +84% / +33% | drive long (eod), overnight always, bounce long (eod), drive short (target), box break, box fade, box gap, pullback long C1 (giveback) | +228.09% / +169.05% |
| SNPS, Oct 2025 – Oct 2026 | −9% / −11%, +25% / −1% | bounce long (target-trail), box gap (eod), pullback long C1 (eod) | +15.93% / +5.79% |
| MSFT, Oct 2025 – Oct 2026 | −11% / −19%, +12% / +23% | box fade (eod), box gap (target), pullback long C1 (target) | +4.42% / +10.91% |
| META, Oct 2025 – Oct 2026 | −5% / −16%, +16% / +10% | **none** | — |
| LLY, Oct 2025 – Oct 2026 | +3% / +10%, +40% / −13% | **none** (overnight −1.32% / +28.70%) | — |

- On AMD the scan independently recovers the setups found by hand in Findings 7–13.
- **AMAT's recommendation changed with its regime:** in the last 12 months its gains came
  overnight (+60% in the second half vs −3% in-session) and the overnight hold led; in 2025 its
  gains came in-session (+19% / +37%) and the intraday long setups led. Re-run the scan as the
  regime changes; the overnight / in-session line in the report shows which way a ticker leans.
- **Pullback long C1 was recommended for 5 of the 7 tickers** (AMD, AMAT, SNPS, MSFT, SNDK) — the
  most portable intraday setup, though it trades rarely and earns modest amounts.
- **The overnight hold qualified only where gains came overnight in both halves** (SNDK, AMAT, AMD
  2025). MSFT, SNPS, META and LLY had negative overnight returns in Q4 2025 – Q1 2026, consistent
  with Finding 14: they would not have ranked near the top on momentum then.
- **SNDK's +228% / +169% adds eight setups that are all long the same rally** — not diversified;
  the core is the long opening drive held to the close (+88.06% / +74.76%) and the overnight hold
  (+81.53% / +64.24%).
- **META and LLY have no setup that made money in both halves** — a valid answer: don't trade them
  for now; re-scan as they change (LLY's overnight hold turned strongly positive in the second half).
- Limits: one split per run (two halves), results add up only if each setup gets its own capital,
  and the setups themselves were developed on AMD/SNDK/META data.

```bash
python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.wave_risk_reward_scan \
  --tickers AMAT --start 2025-10-01 --end 2026-10-02
```

## Finding 16 — Earnings calendar: skip the night into the release

`--earnings skip` (see the guide's Earnings calendar section) drops trades that carry an earnings
reaction: the overnight hold entered the session before the release gap, and intraday signals on
the reacting session. Run on the 8-ticker setup report, 2026-07-02 .. 2026-10-02, 5 bps
(`backtest_result/wave_setups/2026-07-02_2026-10-02{,_earnings-skip}/`). One release per ticker
in the window:

| Ticker | Reaction session (close vs prior close) | Overnight into it | Overnight always: all → skip |
|---|---|---|---|
| AMD | 2026-08-05 −8.42% | −7.94% | +7.43% → **+15.37%** |
| MRNA | 2026-07-31 −5.43% | −0.10% | +45.58% → +45.68% |
| META | 2026-07-30 −8.17% | −10.51% | +7.65% → **+18.16%** |
| SNPS | 2026-08-27 +13.37% | +2.27% | +19.70% → +17.43% |
| MSFT | 2026-07-30 +15.06% | **+11.77%** | +5.78% → −5.99% |
| MDB | 2026-09-02 −13.78% | −13.20% | −47.00% → −33.79% |
| SPOT | 2026-08-04 −1.74% | −4.10% | −15.74% → −11.65% |
| SPCX | 2026-08-05 −14.02% | −10.83% | −20.33% → −9.50% |

- **The night into earnings is a coin flip with a fat tail:** 6 of 8 lost (−0.1% to −13.2%),
  2 won (MSFT +11.8%, SNPS +2.3%). Net across the 8: −32.6% on 8 nights, versus the ordinary nights
  that carry the overnight edge on AMD, META and MRNA.
- **Skipping helped 6 of 8 tickers.** It is a risk filter, not an edge: one night decides the
  outcome either way (MSFT turns from +5.8% to −6.0% by skipping its one good night).
- **It does not fix MDB.** MDB's −24.1% gap on Sep 28 was not an earnings release; the overnight
  hold still loses −33.8% with earnings skipped. Ticker selection (Finding 14) is still the main
  guard.
- **Intraday setups barely change:** one trade per ticker per setup at most moves (e.g. AMD drive
  long −1.26% → +1.56%, MDB C1 +2.24% → +3.98%).
- Sample: one quarter, 8 releases. Before relying on it, rerun over a year
  (`--earnings only` shows the earnings trades alone).
- **Made the default for the overnight hold** (2026-10-05): it skips the night into a release
  unless `--overnight-include-earnings` is given. Intraday setups are unchanged unless
  `--earnings skip`. Overnight results in Findings 13–15 were run before this default and
  include the earnings nights.

## Finding 17 — Rotating setups forward: how often to re-pick (walk-forward, no hindsight)

`analysis_scripts/wave_setup_walk_forward.py`. Each ticker trades the top 3 setups of a trailing
look-back (fixed exits, one per family, money-makers only), re-picked every block; $10k per ticker
in three $3,333 sleeves, fixed size, 5 bps. Picks only use trades entered before the block. A
setting is only trusted when it was chosen on an earlier calibration period.

**2-week rotation, SNDK MDB GOOGL APP, Jul 6 – Oct 6 2026:** +$1,293 (+3.2% of $40k), against
+$4,847 for the hindsight top 3 and −$5,495 buy & hold. SNDK alone +$2,035; MDB and APP negative.
A setup's last 2 weeks barely predicted its next 2.

**Look-back x hold sweep (same window, 12 settings):** −$783 to +$1,293, and every setting lost
money in the second half (after Aug 20). Choosing the best one afterwards is hindsight: picked on
Feb 17 – Jul 2 instead (24 settings), the winner (10-session look-back, 20-session hold) made
+$1,214 in the test, 14th of 24 (median +$1,374).

**Keep a setup until it loses over 2 weeks** (2-month look-back, user-defined in advance):
+$1,777 on Feb 17 – Jul 2 and +$1,805 on Jul 6 – Oct 6 (+4.5% of $40k), vs re-picking every 2 weeks
on the same look-back (+$2,573 / +$1,496). The order of the rules flips between periods — noise.

**3-month look-back, how often to update** (calibration Sep 2 2025 – Jul 2 2026; test Jul 6 – Oct 6):

| Update | Calibration | Test |
|---|---|---|
| every week (chosen on calibration) | +$12,157 | +$1,081 |
| every 2 weeks | +$11,129 | +$956 |
| every 4 weeks | +$11,929 | +$804 |
| keep until a 2-week loss | +$10,691 | +$1,096 |
| keep until a 4-week loss | +$10,023 | +$1,068 |
| every 8 weeks | +$9,605 | +$350 |
| every 3 months | +$10,388 | −$261 |
| every 6 months | +$7,751 | −$85 |

**Decay of a pick** (average $ per ticker per 2 weeks after the pick): calibration +$132, +$113,
+$121, +$95, +$98, +$101 over 12 weeks; test +$60, +$86, +$43, then −$69, −$56, −$144. Picks went
stale after 4–6 weeks in the test, so update every 1–2 weeks (it costs little when nothing changes).

## Finding 18 — What picks setups that keep working (selection research, no hindsight)

`analysis_scripts/wave_setup_selection_research.py`. Every week, for each ticker x setup: track-record
measures and ticker / QQQ conditions known before the week, and the setup's next-week result.
Calibration Sep 2 2025 – Jul 2 2026 (42 weeks), test Jul 6 – Oct 6 2026 (13 weeks); every result
also with trades capped at ±10% (AMD's Oct 2025 and MRNA's Aug 2026 news gaps). Three baskets:
10 tickers with SNDK, 10 without SNDK (TSLA instead), and 20 tickers (MDB GOOGL APP AMD META MSFT
AMAT SPOT MRNA TSLA QQQ SNPS LLY COIN SHOP CRWV CRM NVDA PLTR AVGO; SNDK excluded as an outlier,
SPCX dropped because the symbol changed from an ETF to a new stock in 2026, CRWD for its split).

**Ranking measure:** the plain 3-month total beat recency-weighted, consistency, risk-adjusted
(t-stat), win rate, profit factor and "positive on both 1 and 3 months" — in both periods, raw and
capped, in all three baskets.

**Setup types:** short and box setups lost money the following week on average, in both periods,
even with a positive 3-month record (e.g. 10 tickers with SNDK: −0.25% / −0.10% per setup-week for
shorts, −0.13% / −0.16% for box). Dropping them (R1) beat keeping them (R0) everywhere:

| Basket ($10k per ticker, weekly) | R0 calibration / test | R1 calibration / test | R1 test capped |
|---|---|---|---|
| 10 with SNDK | +$13,316 / +$7,269 | +$17,635 / +$7,875 | +$4,630 |
| 10 without SNDK | +$4,861 / +$5,647 | +$8,386 / +$5,701 | +$2,625 |
| 20 tickers | +$10,681 / +$8,294 | +$13,178 / +$9,127 | +$5,622 |

On 20 tickers R1 was up in all 3 test months and on 14 of 20 tickers in each period.

**Conditions (switch signals):**
- A setup's own 3-month record is the most consistent: overnight holds with a positive record
  +0.67% vs +0.11% the next week (calibration) and +0.34% vs −0.32% (test, without SNDK).
- Long setups' edge came mostly from SNDK; without it they were flat in calibration.
- Ticker or QQQ trend flips sign for overnight holds between periods (good on strong tickers in
  calibration, bad in the test) — not a usable switch.
- Rejected rules: long setups only above MA50 (R2) — better in calibration, worse in the test, in
  all three baskets; pausing a setup type after a losing month across tickers (R3) — worst rule
  every time, because overnight losing streaks reverse quickly (−147 in March then +135 in April,
  −104 in July then +214 in August, summed 1-month results).

**Ticker momentum on top of R1** (keep the top 3 / 5 tickers by 20/60/120-session return, $10k per
kept ticker): always about doubles the calibration return on capital used, but the test does not
agree — on 10 tickers the calibration pick beat "all tickers" (11.1% vs 5.7% raw), on 20 tickers it
lost (2.4% vs 4.6% raw), and the best look-back changes between periods. It also leaves most of
the capital idle (+$720 vs +$9,127 on 20 tickers in the test). Not adopted.

**Overnight short** (short the 15:55 close, cover at the next open, mirror of the overnight hold):
lost on 11 of 11 tickers in calibration (−628% summed) and 8 of 11 in the test (−133%); only
shorting when the long overnight hold lost over 3 months still lost (−100% / −10%). Not added.

**Recipe (R1):** every week, rank each ticker's long setups (drive long, pullback long, C1, bounce
long) and overnight holds by their last-3-month total, trade the top 3 that are positive with at
least 3 trades (one per family). About +0.7% a month on the full capital in calibration and
+0.9–1.5% a month in the test on 20 tickers; most of the return comes from whichever tickers trend.

## Finding 19 — Betting against losing setups: reversals and the drive fade (negative)

**Reversing setups that lost money.** A reversed setup takes the opposite side at the same entry and
exits at the same moment (net % = −original − 0.10% for costs on both sides). Added to the weekly
ranking (20 tickers, Finding 18 data) as a candidate whenever a setup's 3-month total was ≤ −X%,
the reversed picks lost money at every threshold, in both periods, raw and capped:

| Ranking | Reverse below | Calibration | Test | Reversed picks (calibration / test) |
|---|---|---|---|---|
| all setups | — | +$10,449 | +$8,294 | — |
| | −10% | +$4,290 | +$4,805 | −$5,281 / −$2,919 |
| R1 | — | +$12,962 | +$9,072 | — |
| | −10% | +$6,370 | +$5,676 | −$5,236 / −$2,862 |

Setups down >10% over 3 months earned about +0.4% the next week on average (they bounced), so the
reversal lost about 0.5% per pick-week. FN's opening drive long (−23.4% Jul 10 – Oct 7 2026)
illustrates both problems: most of the loss came in July, before a −10% rule could see it
(reversing from the first eligible week, Aug 10, made +3.7%, not the hindsight +20.2%), and the plain
mirror of a drive trade has no stop — it caps the win at the original's stop and takes the full
move on trend days (Oct 6: −10.5% in one week).

**The drive fade** (`--drive-fade`, the opening drive reversed with its own stop: short after a green
first bar, stop above its high + 0.1 × its range, target its low; mirror for red bars). On 21 tickers
(the Finding 18 pool + FN), Jun 2025 – Oct 2026, target exit: drive fade short −299.8% over 3,441
trades and drive fade long −207.4% over 3,668, each positive on 3 of 21 tickers. A positive 3-month
record did not help (next week −0.25% calibration, −0.23% test). Added to the ranking it lowered
every result (R0 test +$9,272 → +$7,484; R1 +$10,005 → +$9,316).

**Drive fade variants** (`analysis_scripts/wave_drive_fade_variants.py`, 68,340 simulated trades:
4 exits × 3 stop cushions × 18 filters known at 9:35, calibration Sep 2 2025 – Jul 2 2026, test
Jul 6 – Oct 6 2026). Every exit and stop lost in both periods without a filter (best: −224.9% /
−147.6%); a wider stop or holding to the close was worse. Of 168 variants with ≥ 150 calibration
trades, 3 were positive in calibration and none in the test (best: fading gaps ≥ 0.5 ADR, +36% →
−75%). Filters tried: stretch from the 5-min MA200 (5/10/20 bar ranges), correction (below MA50,
above MA200), downtrend, with / against the daily trend, 20-day return, big first bars, gaps.
Correction + MA200 stretch ≥ 10 was the only one positive in both periods (+22.1% on 104 trades,
+4.6% on 41) — too few trades to trade; worth re-checking on a later window. "With the daily trend
+ stretch" lost in calibration and won in the test: regime-dependent, like the overnight hold.

**Conclusion:** the opening move tends to continue, and a setup's losing streak tends to end
rather than continue — betting against either did not work out of sample. The drive fade stays in
the code but is opt-in (`OPT_IN_SETUPS`): the setup report, scan and `config --refresh` skip it
unless named with `--setups`, so a lucky 3 months cannot put it into the monitor's top 3.

## Finding 20 — Drive long vs drive short as a trend read, and the choppy-ticker filter (negative)

Studies run 2026-10-09/10 on the 21 tickers of the two setup tapes (the EC2 seven, the 13-ticker set
and LLY), drive long and drive short held to the close, 5 bps.

**Live week check (Oct 5–9 2026).** The EC2 monitor's drive alerts for Oct 7–9 summed to +20.7%
against +21.2% in the backtest of the same days; the gap is the 15:45 reference price used for the
MOC sell alert. Over the week the 13 tickers whose top 3 included a drive setup made +31.3% (52
trades, 42% winners) vs +29.9% for every drive trade on all 21 (105 trades).

**Long minus short P&L reads the in-session trend.** Over Sep 21 – Oct 9 2026 (15 sessions), a
ticker's drive-long minus drive-short total correlated +0.84 with its summed open-to-close move,
+0.66 with its close-to-close return and −0.53 with its overnight gaps — by construction, since both
trades run from 09:35 to the close. Tickers that rose mostly overnight (SNPS +33%, gaps +20%) or
gapped up and sold off in session (CRWV) read the other way. Both sides losing marked a choppy
ticker (DDOG +27% on the period, drive long −8.8%, short −7.1%).

**Choppy filter: skip a ticker's drive trades when both sides lost over the last N sessions.**
Weekly decisions, 27 tickers. Next-week result of the drive setups a 3-month ranking would trade,
average per setup-week, choppy vs not:

| Period | 10 sessions | 15 sessions | 20 sessions |
|---|---|---|---|
| Jan–Aug 2025 (new data) | −0.06% vs −0.28% | +0.16% vs −0.33% | +0.24% vs −0.35% |
| Sep–Dec 2025 | −0.21% vs −0.05% | −0.44% vs −0.00% | −0.39% vs −0.02% |
| Sep 2025 – Jul 2026 | −0.07% vs +0.17% | +0.12% vs +0.11% | +0.22% vs +0.09% |
| Jul – Oct 2026 | −0.22% vs +0.63% | −0.26% vs +0.57% | +0.20% vs +0.49% |

The sign flips between periods and between look-backs (the 15-session filter would have cost 27
points in Sep 2025 – Jul 2026). Not adopted: a short losing streak on both sides doesn't predict the
next week. Side result: in Jan–Aug 2025 the drive setups a 3-month ranking would pick lost money
(−175% summed over 785 setup-weeks) — the first sign that the 2025–26 results were regime-specific.

## Finding 21 — The monitor's approach back to 2020 (split-adjusted)

Setup reports for 2020–2024, one per year (each starting the previous Sep 15 for the look-back),
on split-adjusted Alpaca bars (`Adjustment.SPLIT`, cached separately from the unadjusted cache, so
CRWD can be included). Tickers per year are those listed by the previous October: 21 in 2020 (AMAT
AMD AVGO CHTR CLS CRM CRWD DDOG FN GOOGL LLY MDB META MRNA MSFT NVDA QQQ SHOP SNPS SPOT TSLA), + PLTR
SNOW in 2021, + APP COIN in 2022–23, + ARM in 2024. Yahoo has no earnings history this far back for
some tickers, so their overnight holds include earnings nights.

**Weekly top-3 rotation** (63-session look-back, re-picked every 5 sessions, $10k per ticker in 3
sleeves; return on the allocated capital):

| Year | Tickers | R0 (all types, the monitor) | R1 (long + overnight) | Ticker buy & hold (avg) | QQQ |
|---|---|---|---|---|---|
| 2020 | 21 | +3.4% | +6.6% | +131% | +46% |
| 2021 | 23 | +2.3% | +2.9% | +43% | +26% |
| 2022 | 25 | −4.2% | −3.8% | −44% | −33% |
| 2023 | 25 | −2.3% | +0.3% | +110% | +52% |
| 2024 | 26 | +4.5% | +6.4% | +79% | +26% |

All of the profit came from overnight holds (+8.6, +4.5, −2.1, −0.3, +6.3 points under R0); long
intraday, short intraday and box setups were flat to negative every year. Picking a ticker's best
recent setup did not carry forward the way it did in Sep 2025 – Oct 2026 (Findings 17–18).

**Every setup, every signal** (fixed exits, $k at $10k per trade):

| Setup | 2020 | 2021 | 2022 | 2023 | 2024 | Sep 2025 – Oct 2026 |
|---|---|---|---|---|---|---|
| overnight ma200 | +57.9 | +13.6 | −26.2 | −10.6 | +57.7 | +59.5 |
| overnight always | +55.3 | +27.6 | −112.5 | −6.8 | +73.9 | +78.1 |
| drive long | −0.2 | +5.0 | −11.9 | +5.8 | +7.0 | +36.2 |
| pullback long C1 | −2.8 | +3.7 | −1.0 | +6.4 | −2.6 | 0.0 |
| pullback long | −7.4 | +1.0 | −1.1 | +3.7 | −6.2 | −2.3 |
| drive short | −33.7 | −13.8 | +14.6 | −32.6 | −17.7 | +0.8 |
| bounce long / short, box break / fade / gap, pullback short | negative in every period except pullback short 2021 (+1.0) | | | | | |

**Drive long and pullback long with filters** ($10k per trade, return on the money deployed): every
signal, drive long made +$5.7k over 14,927 trades in 2020–24 (+0.004% per trade) and pullback long
−$10.0k. Trading a setup only when it made money on that ticker over the previous 10 sessions made
both worse (−$10.5k / −$8.6k). Only taking signals with the ticker above its 50-day MA improved drive
long to +$14.9k over 9,146 trades (+0.016%), all from 2020; it lost more in 2022 (−0.12% per trade vs
−0.04%) and didn't help pullback long (−$6.4k). Sep 2025 – Oct 2026 was the exception for drive long
(+0.12% per trade every signal, +0.17% above MA50).

## Finding 22 — Mixing setups and tickers (chosen on 2020–22, tested on 2023–26)

All choices made on 2020–2022 only; 2023, 2024 and Sep 2025 – Oct 2026 are out of sample.

- **Setups:** only overnight ma200 was positive over 2020–22 (+$45.3k); on the test it made +$106.6k,
  up in 2 of 3 periods (2023 −$10.6k).
- **Ticker x setup pairs** that made money in all 3 calibration years (13 pairs, e.g. AMD/drive long,
  TSLA/box break, MRNA/pullback long C1) lost $6.0k in the test, 0 of 3 periods up. A ticker's fit
  with a setup doesn't persist.
- **Rolling ranking with longer memory** (each ticker's top 3 by the last 63/126/252 sessions,
  re-picked monthly): +$33k to +$100k in the test, no better than trading the long setups everywhere.
- **Ticker volatility** (20-day stdev of daily returns, ranked across tickers each day, known before
  the day) was the one selection that held: the more volatile half beat the calmer half for both
  setups in calibration and test — drive long +$41.3k vs +$7.8k in the test, overnight ma200
  +$62.1k vs +$44.4k.

Drive long + overnight ma200 on the more volatile half: +50%, +10%, −18%, 0%, +31% on peak capital
in use for 2020–24 and +53% for Sep 2025 – Oct 2026 (QQQ +46, +26, −33, +52, +26%). It behaves like
part-time long exposure, losing less than QQQ in 2022 and missing 2023.

## Finding 23 — Picking the top 2 tickers from daily candles and moving averages

Daily candles rebuilt from the backtest bars. About 25 features known at the signal: the previous
days' candle (body and wicks in ATR units, close location in the range, inside day, NR7, up/down
streak), distance from the 10/20/50/200-day MAs and the slopes of the 20/50-day MAs, 1/5/20-day
returns, ATR%, distance from the 20-day high and low, today's opening gap (drive setups, entry
09:35), and today's candle through the 15:45 bar (overnight, entry at the close). Each day the top 2
tickers with a signal are traded; features chosen on 2020–22.

**Measure features by the top 2's average result, not by daily rank correlation.** Rank correlation
said to avoid volatile tickers for drive long: with a 30% win rate, volatile names lose a little
more on most days but win far more on the few trend days that make the money. Scoring each feature
by the average net % of the top 2 it picks matches P&L.

**Overnight ma200 — the strongest names carry overnight.** The top 2 by a composite of distance
above the 200-day MA (yesterday and at 15:45) and today's return so far, average net % per trade:

| Period | Top 2 | All signals | Random 2 | Bottom 2 | Return on two $10k slots |
|---|---|---|---|---|---|
| 2022 (calibration) | −0.15% | −0.22% | −0.19% | −0.16% | −34% |
| 2023 | +0.03% | −0.02% | −0.00% | +0.00% | +7% |
| 2024 | +0.22% | +0.12% | +0.17% | +0.07% | +54% |
| 2025 | +0.05% | +0.08% | +0.14% | +0.01% | +13% |
| 2026 (Jan 1 – Oct 6) | +0.47% | +0.10% | +0.05% | +0.09% | +90% |

Distance above the 200-day MA alone beat the average in all 3 calibration and all 3 earlier test
periods. 2025 is the one test year where the top 2 did worse than random. The profit is spread
across tickers (without the best ticker: 2024 +$7.3k, 2026 +$7.4k); 2026 includes one +84% MRNA
night (Aug 18). Worst nights −14%.

**Drive long:** no candle or MA composite (nor a ridge fit on all features) beat taking every
signal on the test years; only higher ATR% did, in every test period. **Drive short:** nothing
worked; every selection lost in 2023 and 2024 (shorting after an up-streak only reached about
break-even). Drop drive short.

## Finding 24 — When not to trade

Market-level rules on top of Finding 23's picks (overnight top 2 by strength, drive long top 2 by
ATR%), each known before the trade, chosen on 2020–22. P&L $k at $10k per trade:

| Overnight top 2, trade only when… | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|
| always | +33.2 | +1.3 | −6.7 | +1.0 | +10.3 | +3.6 | +15.2 |
| QQQ above its 200-day MA | +28.8 | +1.3 | −0.7 | +0.1 | +10.3 | +5.5 | +14.6 |
| ≥ 40% of tickers above their 200-day MA (chosen on 2020–22) | +30.8 | +1.3 | −1.6 | +0.4 | +10.3 | +4.4 | +13.7 |
| QQQ above its 20-day MA | +25.1 | +1.3 | −3.1 | −1.0 | +7.9 | −1.6 | +9.3 |

| Drive long top 2, trade only when… | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|
| always | +3.6 | +5.8 | −2.2 | +4.7 | +6.1 | +0.2 | +22.4 |
| QQQ above its 20-day MA (chosen on 2020–22) | +8.8 | +6.7 | +7.0 | +3.4 | +0.5 | −1.3 | +12.2 |
| QQQ above its 200-day MA | +5.7 | +5.8 | −4.4 | +4.7 | +6.1 | −4.5 | +22.4 |

The rules work like insurance: each cuts the 2022 loss and costs profit in rising years. QQQ above
its 200-day MA is the cheap one for overnight holds: it saved $6.0k in 2022 and $1.9k in 2025 (the
Mar–May tariff selloff), and cost $4.4k in 2020 (the V-shaped COVID rebound) and $1.5k across 2023
and 2026. Short-term rules (QQQ 20-day) and the strategy's own last
20 sessions cost far more than they saved. Drive long is better without a rule.

**Combined:** overnight top 2 only when QQQ closed above its 200-day MA, drive long top 2 always
(four $10k slots, return on $40k):

| Year | P&L | Return | Capped ±10% | Max drawdown | Months up |
|---|---|---|---|---|---|
| 2020 | +$32.3k | +81% | +64% | −$6.8k | 10/12 |
| 2021 | +$7.1k | +18% | +11% | −$5.7k | 8/12 |
| 2022 | −$2.9k | −7% | −12% | −$9.9k | 5/12 |
| 2023 | +$4.9k | +12% | +8% | −$3.5k | 8/12 |
| 2024 | +$16.4k | +41% | +39% | −$4.7k | 7/12 |
| 2025 | +$5.7k | +14% | +12% | −$6.6k | 6/12 |
| 2026 (to Oct 6) | +$37.0k | +93% | +68% | −$6.0k | 9/10 |

2026 without MRNA (excluded from the pool, so other tickers fill its slots): +$27.4k, +69% (+63% capped),
same drawdown. MRNA added 103 trades for +$9.8k: drive long +$6.4k; overnight +$3.4k, of which the +84%
night on Aug 18 was +$8.4k and its other 61 nights lost about $5k.

Without the QQQ rule: 2022 −22%, 2025 +10% with a −$10.7k drawdown. Results swing with whether
volatile growth stocks trend that year. Caveats: one bear market in the data; 2 positions per setup
is concentrated; 2025 is split-adjusted on 26 tickers, 2026 comes from the unadjusted 2025–26
reports (22 tickers, including SNDK and CRWV, without CRWD, CLS, SNOW, DDOG, ARM and CHTR).

## Finding 25 — Drive long failure weeks in 2026, and what follows them

Every drive long signal in 2026 (Jan 2 – Oct 7, 2,065 signals on 22 tickers, held to the close with the
first bar's low as the stop): 65.4% failed (net ≤ 0). That is the setup's normal state — a few
all-day trends pay for many early stop-outs; 77% of the failed trades were stopped by 10:30 and 89%
by noon.

**Weeks with more than 70% failing** (13 of 41): Jan 26–30 (85%, −42.8% summed), Mar 9–27 (81%, 77%,
76%; the only month above 70% and the only losing month, −42.9%), Apr 6–10 (80%, while QQQ rose
4.5%), May 18–22, Jun 8–19, Jul 13–24, Sep 8–18 and Sep 28 – Oct 2 (88%, −34.0%, the worst). Only the
March sell-off and July lined up with a falling QQQ; April and June were up weeks where the open
faded.

**A bad week doesn't predict the next one.** In 2026, 9 of the 13 bad weeks were followed by a
profitable week (next week +0.25% per trade vs +0.10% after other weeks; e.g. Jan 26–30 −42.8 then
+32.8, May 18–22 then +37.3). Across 2020–2026 the link disappears: correlation of a week's failure
rate with the next week's result +0.05 over 354 weeks, negative in 2020–21 (−0.30, −0.15) and
positive from 2022. After the worst weeks (> 74% failing) the next week averaged +0.00% per trade,
the same as any week. One small, fairly consistent effect: the day after a day with > 80% failing
was better than other days in 6 of 7 years (about +0.09% per trade; 2026 the exception).

So don't pause drive long after a bad week or cut size after a bad day — consistent with the
negative equity-curve rules in Findings 20 and 24.

## Finding 26 — When the strongest up wave happens (2020–2026, wave module)

Each session split into waves by `analyze_bars` (default wave settings, as the setups use); 2020–25
on the split-adjusted bars with each year's tickers (Finding 21), 2026 on the 21 non-QQQ tickers of
the 2025–26 reports; about 39,000 ticker-days and 254,000 waves. Picking the day's strongest wave
uses the whole day, so this describes the intraday rhythm; it is not a signal by itself.

**The day's strongest up wave** (largest % up wave per ticker-day):

| Year | Median start | Median top | Typical gain | Starts 9:30–10:00 | 10:00–11:30 | 11:30–13:30 | After 13:30 |
|---|---|---|---|---|---|---|---|
| 2020 | 10:20 | 11:35 | 1.73% | 42% | 30% | 16% | 12% |
| 2021 | 10:15 | 11:25 | 1.48% | 43% | 30% | 16% | 11% |
| 2022 | 10:20 | 11:35 | 2.14% | 41% | 29% | 17% | 12% |
| 2023 | 10:15 | 11:35 | 1.52% | 43% | 30% | 18% | 9% |
| 2024 | 10:15 | 11:25 | 1.54% | 45% | 29% | 18% | 9% |
| 2025 | 10:20 | 11:35 | 1.64% | 43% | 29% | 18% | 10% |
| 2026 | 10:10 | 11:20 | 1.98% | 46% | 30% | 15% | 8% |

Median duration 50 minutes every year; 72–76% start before 11:30.

**Buying at the open:** on 46–50% of ticker-days the first wave is up from the open. It tops at a
median of **10:00 in every year** (middle half 9:45–10:25), gains 1.4–2.0%, and is the day's strongest
up wave 59–65% of the time (65% in 2026).

**Morning sell-off and the second wave** (largest down wave starting before 11:30, then the up wave
right after it): the sell-off starts at 09:50–09:55, the **morning low lands at 10:35–10:45 every
year**, and the rebound tops at 11:35–11:45 after recovering 70–76% of the drop (median drop −1.3%
to −1.9%, rebound +1.0% to +1.4%). The rebound is the day's strongest up wave 40–45% of the time.

Within 2026 the timing barely moved by month; March–April ran 10–20 minutes later (March sell-off
start 10:00 and low 10:45; April's strongest wave 10:20–12:00, the year's longest) and moves shrank
from September (to about 1.0–1.5%). 2026 differs from earlier years only in degree: bigger moves, a
slightly earlier and more decisive open, fewer afternoon waves. The 2022 bear market had the same
clock with bigger moves.

**For the setups:** drive long buys at 09:35, just before the opening run usually tops (10:00); on
about half the days the stock then sells off to around 10:40, where the first-bar-low stop is hit.
Most of the day's up move is done by about 11:45 while drive long holds to the close.

## Finding 27 — Buying the morning dip ("second wave") and selling drive long early (negative)

Both ideas from Finding 26, tested 2020–2026 on every signal (2020–25 split-adjusted with each year's
tickers, 2026 on the 22 tickers of the 2025–26 reports), 5 bps, chosen on 2020–22 and checked on
2023–26.

**The setup:** `--second-wave long` in `wave_risk_reward.py`, the morning dip "second wave" long entry.
When the wave module turns up (price takes back 23.6% of the down wave, after at least 7 bars) from a
down wave whose low came inside `--second-wave-window` (default 10:15–11:15) and that is at least
`--second-wave-ratio` (1.0) x the median lookback wave, buy that bar's close; stop below the dip's
lowest low minus 0.1 x the dip, target 61.8% of the dip back; one per session, none after
`--second-wave-latest-entry` (12:00 — a turn can be confirmed hours after the low). Opt-in like the
drive fade (`OPT_IN_SETUPS`). The backtest also gained `--exit time` (stop, else the close of the bar
ending at `--exit-time`), and `analyze_bars` now records each wave's `confirmed_at` bar.

**Drive long exits** (average net % per trade, every signal):

| Exit | 2020–22 | 2023–26 | Later years up |
|---|---|---|---|
| Hold to close (current) | −0.008% | +0.046% | 4 of 4 |
| 14:00 | −0.019% | +0.046% | 4 of 4 |
| 13:00 / 12:00 | −0.019% / −0.015% | +0.026% / +0.019% | 2 of 4 |
| 11:30 / 11:00 / 10:30 | −0.029% / −0.033% / −0.023% | +0.008% / −0.004% / −0.009% | 1 of 4 |
| End of the first up wave (wave turn) | −0.038% | −0.003% | 1 of 4 |
| Giveback / target | −0.048% / −0.051% | +0.002% / −0.021% | 1 of 4 |

The earlier the exit, the worse: 58–68% of drive long trades are stopped every year, and the setup
lives on the third of days that trend into the close. Keep holding to the close.

**The second wave, as designed:** lost in every year (−0.01% to −0.11% per trade at the defaults). Of 672
variants (low window 10:00–11:30 / 10:15–11:15 / 10:30–11:00, dip 0.5–2 x median, targets 50–100%,
two stops, seven exits), 6 were positive on 2020–22 — all on 2020 alone — and none on 2023–26. The
"recovers 73% of the drop" in Finding 26 is measured from the low, known only afterwards; by the
time the wave module confirms the turn about a quarter of the rebound is gone, and many confirmed
turns are pauses before a lower low.

**Variants tried after that** (all negative or too thin to trade):
- *Shallow dips above the 5-min MA200* (dip 0.5–1 x median, dip low or entry above MA200; 39% of
  dips qualify): with the target exit −0.05% / −0.05% per trade (2020–22 / 2023–26), 0 of 7 years
  up. Shallow dips beat deep ones in both periods (averaged over every window, target and exit:
  −0.040% vs −0.056% and −0.020% vs −0.053%) — the one consistent pattern; the MA200 filter added
  nothing (slightly better in calibration, worse later).
- *Hold the rebound to the close:* the best exit for the rebound too (average over variants
  −0.020% / +0.016% vs −0.059% / −0.040% for the target), but still about break-even. The
  calibration pick (shallow, dip low ≥ 0.5% above MA200, low 10:30–11:00) went +0.076% → −0.010%.
  The steadiest version — any dip, entry above MA200, low 10:30–11:00, held to close — was up in 6
  of 7 years but lost on 2020–22 overall (−0.023% / +0.051%); on the seven EC2 tickers in 2026 it
  made +0.04% per trade (175 trades, +7.7% summed), winning on AMD, MDB, SNPS, APP and SNDK and
  losing on CRWV (−13.8%) and MRNA, the names that trend from the open (drive long on the same
  tickers: +0.48% per trade, +323% summed).
- *Buy after the first large down wave of the morning* (window 09:30–12:00, first dip ≥ 1/1.5/2/3 x
  median, low by 10:30/11:00/12:00, with and without the MA200 filter; candidates generated against
  a 100% target so strong rebounds are not dropped): 0 of 320 variants positive on 2020–22, and the
  bigger the dip the worse (held to close, low by 11:00: −0.041% / −0.020% at 1x, −0.070% / −0.046%
  at 2x). A large first dip is more often the start of a down day. Only 2026 paid for buying big dips
  above MA200 (+0.13% to +0.68% per trade) — a dips-get-bought year; the 2020–22 pick still lost 4.5%
  on the EC2 tickers in 2026.

**Conclusion:** buying morning weakness has no lasting edge on these tickers; shallower dips are less
bad than deep ones, and any long that buys strength should be held to the close. The second wave
stays in the code, opt-in.

## Finding 28 — Drive long risk controls: re-entry, wider stops, a daily MA switch, and drawdown

Drive long re-simulated straight from the 5-min bars (green first bar, buy its close, hold to the
close; the baseline matches the backtest exactly), 20,246 drive long days 2020–2026 (2020–25
split-adjusted with each year's tickers, 2026 on the 22 tickers of the 2025–26 reports), 5 bps,
chosen on 2020–22 and checked on 2023–26. Drawdown = largest peak-to-trough fall of daily P&L at $10k
per trade.

**Re-entering after the stop-out.** About two-thirds of drive long trades are stopped (58% in 2026), at
a median 09:45; 56% of those close back above the entry later (median 10:25). Buying again once on
that close and holding to the close:

| Re-entry rule | 2020–22 | 2023–26 | Years up | Added per drive long day (2023–26) |
|---|---|---|---|---|
| Any time, stop at the low since the stop-out | −0.054% | +0.009% | 3 of 7 | +0.003% |
| Any time, original stop | −0.055% | +0.008% | 3 of 7 | +0.003% |
| Any time, no stop | −0.038% | +0.038% | 4 of 7 | +0.013% |
| By 14:00, no stop | −0.037% | +0.049% | 5 of 7 | +0.015% |
| By 11:00, low since the stop-out | −0.064% | +0.013% | 3 of 7 | +0.003% |

Every version lost on 2020–22; re-entries won 36–50% (retaking the entry often tops out again). On the
seven EC2 tickers in 2026 the 197 re-entries summed −15.8% (CRWV −16.0%, MDB −10.3%, MRNA −9.6%; SNPS
+10.8%, SNDK +9.2%, AMD +2.7%) against +323% for drive long itself. Not adopted.

**Wider stops** (15 rules known at entry: the first bar's low minus 0–3 x its range or 2/4/8 x the
average 5-min bar, 1/2/3% below entry, 0.5/1 x the 20-day average daily range below entry, the
previous day's low, no stop):

*Every drive long signal* (about 11–12 trades a day):

| Stop | Avg 2020–22 | Avg 2023–26 | P&L 2023–26 | Max DD 2020–22 | Max DD 2023–26 | Worst day |
|---|---|---|---|---|---|---|
| First bar's low (current) | −0.008% | +0.046% | +$54.5k | −$35.9k | −$19.4k | −$2.6k |
| 2% below entry | −0.006% | +0.059% | +$69.8k | −$37.7k | −$20.3k | −$3.9k |
| 0.5 x daily range below entry | +0.005% | +0.059% | +$69.4k | −$43.8k | −$20.1k | −$4.1k |
| 4 x avg 5-min bar below the low | +0.004% | +0.077% | +$90.7k | −$51.7k | −$23.3k | −$10.3k |
| 2 x first bar's range below the low | −0.007% | +0.080% | +$94.4k | −$57.9k | −$23.4k | −$7.5k |
| Previous day's low | +0.007% | +0.059% | +$63.1k | −$52.1k | −$28.3k | −$11.1k |
| No stop | +0.009% | +0.081% | +$94.7k | −$67.6k | −$27.2k | −$13.9k |

2020–22 can't separate the stops (all within ±0.02% per trade of zero); later, wider stops add
+0.01% to +0.04% per trade, paid for with deeper drawdowns and worse single days. A 2% stop (or 0.5 x
the daily range) is the best trade-off: +28% more profit in 2023–26 at nearly the same drawdown.

*Top 2 most volatile per day* (20-day average daily range; the strategy's drive long leg, two $10k
slots):

| Stop | Avg 2020–22 | Avg 2023–26 | P&L 2023–26 | Max DD 2020–22 | Max DD 2023–26 | Worst day | Return / DD 2023–26 |
|---|---|---|---|---|---|---|---|
| First bar's low (current) | +0.006% | +0.225% | +$42.6k | −$14.7k | −$6.4k | −$1.0k | 6.6 |
| 1% below entry | −0.029% | +0.189% | +$35.7k | −$13.8k | −$6.3k | −$0.4k | 5.7 |
| 3% below entry | −0.051% | +0.249% | +$47.1k | −$20.9k | −$8.7k | −$0.6k | 5.4 |
| 4 x avg 5-min bar below the low | −0.054% | +0.225% | +$42.5k | −$22.6k | −$8.1k | −$1.8k | 5.2 |
| No stop | +0.036% | +0.219% | +$41.4k | −$18.2k | −$10.0k | −$2.2k | 4.2 |

On volatile tickers the first bar is already wide (median risk 1.26% of price), so a wider stop adds no
return later and raises the drawdown 30–60%; it also made 2022 much worse (−0.24% to −0.37% per trade
vs −0.12%). This selection uses the daily range rather than Finding 23–24's ATR% (gaps included), so
its 2022 differs slightly from those findings.

**Conclusion:** keep the first-bar-low stop on the strategy's drive long leg (best return per unit of
drawdown, smallest worst day, best 2022). For drive long on every signal or a broad list, a 2% stop
below entry (or 0.5 x the daily range) adds about +0.013% per trade at nearly the same drawdown. No
stop and re-entry after the stop-out are not worth it.

**A per-ticker daily MA switch** (take drive long only while the stock is above its daily MA: on once a
daily close breaks above it, off once one breaks below; yesterday's close vs its MA, known pre-open).
58% of drive long days come while the stock is above its 20-day MA.

| All tickers, $10k per trade | Avg 2020–22 | Avg 2023–26 | P&L 2020–22 | Max DD 2020–22 | P&L 2023–26 | Max DD 2023–26 |
|---|---|---|---|---|---|---|
| Pure drive long | −0.008% | +0.046% | −$7.1k | −$35.9k | +$54.5k | −$19.4k |
| Only above daily MA20 | +0.010% | +0.019% | +$4.6k | −$14.0k | +$13.2k | −$21.0k |
| Only above daily MA50 | +0.003% | +0.044% | +$1.7k | −$20.3k | +$31.7k | −$10.5k |
| Only above daily MA10 | +0.002% | +0.030% | +$1.0k | −$17.2k | +$20.3k | −$11.1k |
| Only below daily MA20 | −0.031% | +0.087% | −$11.7k | −$31.2k | +$41.3k | −$15.2k |

The switch helped in 2020–22 (2022 above all) and backfired in 2023–26, where signals below the 20-day MA
were the best (+0.087% per trade): a stock that has pulled back below its MA20 and opens green often
starts a strong rebound day. Per ticker (28 tickers, summed net % per trade over the years each has
data):

| | Pure | Above MA20 | Above MA50 |
|---|---|---|---|
| Summed over tickers, 2020–2026 | +474% | +178% | +333% |
| 2020–22 / 2023–26 | −71% / +545% | +46% / +132% | +17% / +317% |
| Tickers with a better total | — | 13 of 28 | 12 of 28 |
| Tickers with a smaller drawdown | — | 22 of 28 | 21 of 28 |
| Median return / drawdown per ticker | 0.40 | 0.02 | 0.27 |

It splits by ticker type: of the 13 tickers where drive long lost money, the MA20 switch improved 11 (CRM
−61.9% → +3.4%, SNPS −10.0% → +36.9%, DDOG −53.6% → −10.8%); of the 15 where it made money it improved
only SHOP and LLY and gutted the trenders (TSLA +84.2% → +9.0%, APP +82.7% → +10.5%, CLS +54.4% → +2.4%,
AMD +37.0% → −15.9%). Which group a ticker belongs to isn't known in advance (Finding 22), and the
strategy's top-2-by-volatility pick favours the trenders, where the switch hurts most. On the seven EC2
tickers in 2026 it raised the average trade (+0.59% vs +0.48%) but cut the total from +323% to +215% on
45% fewer trades, without a smaller combined drawdown (−37.8% vs −32.9% summed); it helped MDB (−1.3% →
+12.2%) and MRNA's drawdown (−44% → −28%) and erased CRWV (+49.9% → +1.0%).

Not adopted: the switch lowers drawdown on most tickers but costs more return than it saves. The QQQ
200-day rule (overnight only, Finding 24) and the volatility pick are the cheaper risk controls.

## Finding 29 — Offense plus defense: no setup earns in a bear market; step aside instead

The offense is Finding 23–24's pair: overnight ma200 on the 2 strongest tickers and drive long on the 2
most volatile, $10k per trade, four slots ($40k). The search was for a defensive leg for the bear regime
(QQQ's previous close below its 200-day MA: 21 sessions in 2020, 234 in 2022, 19 in 2023, 46 in 2025, 12
in 2026), on the same ticker list as Findings 21–24.

**Every setup in the bear regime** (every signal, fixed exits): over 2020–22 all lost except box gap
(+$0.6k). Drive short made +0.03% per trade in the 2022 bear regime but −0.84% in the March 2020 crash —
bear-market rebounds stop shorts out; shorts only paid in January 2022, before QQQ crossed below its
MA200. Drive long lost −$16.0k in 2020–22 bear days and made +$16.3k in 2023–26 ones (the April 2025
rebound); overnight ma200 lost −$14.9k / −$1.2k.

**Combinations** (return on $40k; the 2023–26 drawdown in brackets):

| Combination | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Max DD 2020–22 |
|---|---|---|---|---|---|---|---|---|
| A offense always on | +92.0 | +17.7 | −22.3 | +14.3 | +40.9 | +9.6 | +94.0 | −37.9% (−26.8%) |
| B overnight off in bear (Finding 24) | +80.9 | +17.7 | −7.2 | +12.1 | +40.9 | +14.2 | +92.5 | −29.3% (−16.7%) |
| C everything off in bear | +86.1 | +17.7 | −12.9 | +11.9 | +40.9 | +2.6 | +92.3 | −16.6% (−22.6%) |
| C + drive short (top 2 by ATR%) in bear | +77.3 | +17.7 | −13.7 | +7.0 | +40.9 | −9.0 | +100.3 | −29.2% (−34.1%) |
| C + drive short (top 2 by up-streak) in bear | +79.2 | +17.7 | −9.2 | +7.3 | +40.9 | +1.1 | +99.9 | −18.1% (−24.1%) |
| C + pullback long C1 in bear | +82.3 | +17.7 | −11.5 | +20.9 | +40.9 | +2.6 | +96.8 | −24.8% (−22.6%) |
| C + drive short when QQQ < its MA50 | +77.4 | +20.6 | −19.3 | +11.5 | +30.1 | +2.2 | +98.8 | −22.4% (−26.2%) |
| Drive long / drive short switched by QQQ's MA50, no overnight | +13.1 | +12.1 | −5.2 | +0.7 | −0.7 | −5.4 | +46.1 | −23.5% (−24.8%) |

A $10k short QQQ held while QQQ is below its MA200 made +11.7% in 2022 but lost in every other bear stretch
(2020 −13.4%, 2023 −11.6%, 2025 −7.0%, 2026 −4.3%). Most of 2022's loss in B and C is the MA200's lag
(January 2022, before the switch turned). B had the best 2022, 2025 and 2023–26 drawdown; C the smallest
2020–22 and overall drawdown (−22.6% vs −29.3%).

On this ticker list, Jan 2020 – Oct 9 2026: B +251% simple ($10k per trade), +586% compounded yearly; C
+239% / +494%; B capped at ±10% per trade about +190% / +352%. Buy and hold over the same period (daily
SIP bars, first 2020 open to the Oct 9 2026 close): QQQ +250% (+266% with dividends), max drawdown −35.6%;
SPY +141% (+165%), −34.2%. **Finding 30 shows these strategy numbers depend on the ticker list.**

## Finding 30 — Ticker selection without hindsight: the edge was mostly the ticker list

Findings 21–29 chose their rules without hindsight but ran on a ticker list assembled in 2026 from names
already known to be strong. Here the same strategy (same setups, top-2 selection, B and C rules, 5 bps,
split-adjusted bars fetched directly) runs on universes that could have been picked at the time.

**Yearly: the top 8 Nasdaq-100 members by the previous calendar year's return.** Membership was
reconstructed from memory at first (spot checks against the change log below agree: ENPH, TTD and ZM were
not members at the end of 2019); the yearly picks were not re-run on the verified membership.

| (return on $40k) | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Compounded | Max DD |
|---|---|---|---|---|---|---|---|---|---|
| A always on | +8.0 | −6.4 | −28.4 | −20.8 | +33.7 | −11.4 | +48.5 | +0.8% | −75% |
| B | +5.4 | −6.4 | −20.5 | −24.1 | +33.7 | −9.8 | +47.8 | +6.0% | −69% |
| C | +16.0 | −6.4 | −9.4 | −27.1 | +33.7 | −17.4 | +46.3 | +15.9% | −60% |

Drive long lost in 6 of 7 years. A year's winners often reverse (2021's list was 2020's pandemic winners
PTON, ZM, DOCU, PDD, MRNA) or are low-volatility (2023's was 2022's defensive winners VRTX, TMUS, ORLY,
GILD, BKR — the worst year, −24%).

**Monthly: the top 8 by the previous calendar month's return, on actual membership.** Membership on any
date is rebuilt from Wikipedia's current constituents table with every dated change after that date undone
(228 changes since 2007; 101–103 members at each year-end, GOOG and GOOGL counted separately; only GOOGL
traded). Monthly returns come from Alpaca daily closes (compounding weekly returns gives the same number);
all 169 tickers that were members at some month-end Nov 2019 – Sep 2026 had data, delisted ones included.
82 months picked 140 different tickers, most often TSLA (24 months), AMD (19), NVDA (18).

| (return on $40k) | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Compounded | Capped ±10% | Max DD |
|---|---|---|---|---|---|---|---|---|---|---|
| A always on | +42.9 | −3.8 | −27.7 | −16.1 | +26.6 | −12.3 | +33.3 | +23.4% | +10.4% | −58% |
| **B overnight off in bear** | +38.6 | −3.8 | −2.5 | −16.1 | +26.6 | −7.7 | +33.7 | **+70.3%** | +51.4% | −33% |
| C all off in bear | +36.2 | −3.8 | −4.9 | −16.9 | +26.6 | −9.3 | +35.1 | +60.5% | +55.1% | −36% |
| QQQ buy & hold | +47.6 | +26.8 | −33.1 | +53.8 | +24.8 | +20.2 | +22.3 | +253% | | −36% |
| SPY buy & hold | +16.3 | +26.9 | −19.5 | +24.3 | +23.3 | +16.4 | +14.2 | +142% | | −34% |

B's legs ($k): drive long +7.9, −1.3, +0.4, −0.1, +4.9, −3.4, +6.1; overnight +7.6, −0.2, −1.4, −6.3, +5.8,
+0.3, +7.4. Its profit came from the months the picks held that year's leaders (2020 TSLA +$7.4k, FI,
ZM, PDD; 2024 NVDA, AMD, CEG, TSLA; 2026 SNDK +$8.8k, MU +$5.3k).

**All 8 tickers instead of the top 2** (every signal, eight $10k slots, return on $80k): A +4.5%, B +38.4%
(max DD −36%), C +58.5% (−25%) compounded; average trade +0.008% / +0.019% / +0.028%. By leg: overnight
ma200 with the QQQ rule alone +49.3% (max DD −20%, +0.037% per trade, down only in 2022 −4.0% and 2023
−9.7%); drive long on every signal −6.4% (−0.006% per trade, 4 of 7 years down). The top-2 selection adds
value (B +70% vs +38%); drive long needs it to have any edge.

**Why the original list did so much better:**

| | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|
| Original list: average stock's return that year | +137% | +44% | −44% | +116% | +79% | +42% | +72% |
| Monthly top 8: return in the months held, compounded | +110% | +28% | −24% | +44% | +7% | +33% | +39% |
| Original list / top 8: average daily move | 2.5 / 2.5% | 2.0 / 1.8% | 3.0 / 2.2% | 2.0 / 1.7% | 2.2 / 1.8% | 2.3 / 2.0% | 2.9 / 3.0% |
| Overnight ma200 per trade, original / top 8 | +0.13 / +0.09% | +0.03 / +0.03% | −0.21 / −0.20% | −0.02 / −0.05% | +0.12 / +0.04% | +0.08 / +0.05% | +0.11 / +0.07% |
| Drive long per trade, original / top 8 | 0.00 / −0.04% | +0.02 / +0.01% | −0.04 / −0.10% | +0.02 / −0.01% | +0.02 / +0.04% | +0.03 / −0.01% | +0.17 / +0.10% |

- The original list is mostly stocks now known to have had exceptional years: its average stock beat QQQ
  in 5 of 7 years, often 2–3x. Nine of its tickers were never in the Nasdaq-100 (SNDK, CRWV, COIN, FN, CLS,
  SPOT, LLY, CRM, SNOW), so no index rule could have found them.
- Both setups earn from stocks that keep trending (overnight drift in a steady uptrend; days that run
  open to close), so per-trade results were 1.5–3x higher on the original list in up years.
- It is trend persistence, not volatility: both universes move about the same each day; last month's
  winners stall (2024: +7% in the months held vs +79% for the original list).
- A few big winners carry the original list (2026: median stock +9%, average +72%).

**Conclusion:** on a universe chosen without hindsight the strategy makes about 8% a year (B, monthly top
8) against about 20% for QQQ, with a similar drawdown; its one clear advantage is the bear market (2022
−2.5% vs −33%). The +586% on the original list is mostly the ticker list. The setups help with timing; the
edge comes from holding stocks that keep trending, and last month's return doesn't find them reliably. The
overnight leg with the QQQ rule is the most robust piece (+49% alone on all eight monthly tickers, −20%
drawdown).

## Finding 31 — Scoring setups by the share of the daily range they catch, and a 2-week picker with trend events (SNDK 2026)

`analysis_scripts/wave_capture.py`. A ticker moves its average daily range (ADR: mean regular-hours high − low of
the previous 20 sessions, known before the open) through one or a few strong waves. A setup's **ADR capture** on a
session is its net dollars per share (5 bps) divided by that session's ADR, 0 on sessions without a trade. SNDK
2026 (Jan 2 – Oct 23, 204 sessions): median ADR $84.79 (6.7% of price); the finished up waves add up to a median
1.09 ADR per session, the largest single up wave 0.52 ADR.

| Setup / exit (whole test, hindsight) | ADR captured per session | Share of the day's up waves | Total |
|---|---|---|---|
| drive long / hold to the close | **0.100** | 7% | +142.8% |
| drive long / giveback | 0.056 | 3% | +75.4% |
| drive long / target-trail | 0.052 | 3% | +73.5% |
| pullback long / target-trail | 0.016 | 2% | +21.3% |
| box break / hold to the close | 0.013 | 1% | +14.2% |
| every other setup | ≤ 0.014 | | |

**A 2-week picker** (each block trades the setup x exit with the best ADR capture over the previous 20 sessions,
positive, ≥ 3 trades; $10k per trade). Events known at the previous close could end a block early: SNDK or QQQ
crossing their daily MA20/50/200, or QQQ's trend state changing (up = close > MA20 and MA20 above its level 5
sessions back, down = the mirror).

| Variant | Return | Max drawdown | Sessions in drive long |
|---|---|---|---|
| Re-pick every 2 weeks only | +9.8% | −$1.5k | 59% |
| + re-pick on any event | +47.1% | −$1.6k | 66% |
| + re-pick on QQQ MA crosses only | +58.8% | −$1.6k | 63% |
| + re-pick on QQQ trend changes only | +56.0% | −$1.1k | 63% |
| + re-pick on SNDK MA crosses only | +45.7% | −$1.6k | |
| Step aside after a downward event, re-pick on an upward one | +42.4% | −$1.1k | 42% (74 sessions aside) |
| Step aside while QQQ's trend is down | +22.5% | −$1.6k | |
| *Always drive long, hold to the close* | *+142.8%* | | *100%* |

Drive long wins 43% of the time, so a normal losing patch moved the 20-session ranking to bounce long, bounce short,
box break, drive short or box gap, which lost in total. The event variants did better mostly because the extra
re-picks returned to drive long sooner. The events did not predict trouble: drive long on the session after a
downward event (17 trades) won 47% and averaged +2.09%, after an upward one (20) +2.53%, with no event (69) +0.82%,
against +1.35% overall.

## Finding 32 — Wave riders: the confirmation lag eats the wave (SNDK, chosen on 2025, tested on 2026)

`analysis_scripts/wave_rider.py`. Long-only riders on the wave model replayed bar by bar with looser settings (a
turn needs the wave `min_length` 3/5/7 bars long, `min_ranges` 1.5/2/3 average bars, and a `bounce` retrace of
23.6/38.2%; the model's default is 7 bars, 2, 23.6%), flat at the close, 5 bps. Settings chosen on Feb 14 –
Dec 31 2025 (201 sessions), tested on Jan 2 – Oct 23 2026 (204). The drive baseline reproduces the setup report
(+142.8% in 2026).

| Rider (best 2025 setting) | 2025 | 2025 ADR capture | 2026 | 2026 ADR capture |
|---|---|---|---|---|
| drive (green first bar, stop its low, hold to the close) | +2.0% | 0.009 | **+142.8%** | **0.100** |
| drive-trail (stop raised to each new dip low) | +5.9% | 0.008 | +145.5% | 0.103 |
| trail (drive or any turn up, trailing stop, re-enter on turns up) | **+34.5%** | **0.023** | +103.5% | 0.078 |
| drive-ride (sell at the first turn down, then higher-low entries) | +22.9% | 0.016 | +100.9% | 0.067 |
| turn (buy each turn up, sell each turn down) | +30.7% | 0.021 | −25.9% | −0.022 |
| higher-low (as turn, only on higher lows) | +22.5% | 0.012 | −15.7% | −0.016 |

Trail was the steadiest (every setting up in both years, about +30% / +80–118%); selling at each turn down lost in
the trending year. **Why riding more waves does not catch more** — SNDK up legs from the dip's low, in ADR:

| Wave setting | Up legs per session | Leg size (mean) | Lost waiting to enter | Given back waiting to exit | Kept |
|---|---|---|---|---|---|
| default (7 bars, 23.6%, 2) | 2.7 | 0.38 | 0.20 | 0.17 | ≈ 0.00 |
| 5 bars, 38.2%, 1.5 | 2.1 | 0.43 | 0.24 | 0.19 | ≈ 0.01 |
| 3 bars, 23.6%, 1.5 | 3.9 | 0.33 | 0.17 | 0.16 | ≈ 0.00 |

A confirmed turn comes after about half the leg; exiting on the next confirmed turn gives back most of the rest.
Drive long works because it enters at 09:35 without a confirmation and holds through pullbacks.

**Reversal-candle entries** (the monitor's `ReversalWatch` LOW?/HIGH? signals; same periods): reversal-close
(buy LOW?, hold) +25.7% / +1.4%; reversal-trail +27.3% / +4.9%; reversal-high (sell the first HIGH?) +14.4% /
−1.5%. The entry is 0.20–0.21 ADR above the dip's low (the long tail needs a confirming bar and the wave's low is
often 2+ bars back), the median best move after entry only 0.24–0.28 ADR, 53–59% are stopped and the low holds for
the rest of the day 41–47% of the time — about breakeven. As a second leg next to drive long ("drive +
reversal-trail", two positions at most): +29.3% / +147.7% (ADR capture 0.104), the best over both years.

## Finding 33 — Day type at 10:30 and limit entries (SNDK, test May 15 – Oct 16 2026)

Settings chosen on Feb 14 2025 – May 14 2026 (293 sessions), tested on May 15 – Oct 16 2026 (107 sessions).

- **Day type:** from the first 12 bars, net move = (10:25 close − open) / ADR, efficiency = |net move| / the path
  travelled. A trend-up day has net move ≥ N and efficiency ≥ E. `daytype-cut` sells the drive at 10:30 unless it is
  a trend-up day; `daytype-switch` also trades reversal-trail entries after 10:30 on other days; `daytype-trend`
  also buys the 10:25 close on trend-up days.
- **Limit entries:** a buy limit at a level known one bar ahead (session VWAP; the 5-min MA20 while rising; the last
  dip low + 0.05 ADR), filled when the bar trades down to it (only if the previous close was above), 10:00–15:00,
  at most 2 a day, stop 0.05/0.1/0.2 ADR below, a bar reaching both counted as stopped, trailing stop.

| Rider (best calibration setting) | Calibration | Calibration ADR capture | Test | Test ADR capture |
|---|---|---|---|---|
| drive | +71.6% | 0.044 | +72.2% | 0.086 |
| drive-trail | +83.0% | 0.046 | **+73.6%** | **0.089** |
| drive-trail + reversal-trail (2 legs) | +101.1% | 0.051 | +71.6% | 0.091 |
| daytype-switch E0.25 N0.2 (#1 on calibration) | **+108.0%** | **0.060** | +69.9% | 0.082 |
| daytype-cut E0.25 N0.2 | +76.9% | 0.047 | +69.8% | 0.084 |
| daytype-trend E0.25 N0.2 | +100.7% | 0.053 | +60.2% | 0.070 |
| limit at the dip retest, 0.1 buffer | +47.3% | 0.028 | −3.5% | −0.017 |
| limit at VWAP, 0.1 buffer | +18.0% | 0.004 | −6.8% | −0.015 |
| limit at the 5-min MA20, 0.1 buffer | +8.0% | 0.001 | −19.3% | −0.026 |

Every limit entry lost on the test (10–13% won at the 0.05 buffer). (The dip-retest numbers carry a same-bar
look-ahead fixed later, see Finding 37; they lost anyway.) The 10:30 measures barely predict the rest of
the day (rank correlation with "long from the 10:25 close to the close", calibration / test): net move +0.05 /
+0.08, efficiency +0.05 / +0.26, first pullback depth −0.04 / −0.15, wave turns −0.04 / −0.04, morning range +0.09 /
+0.18. Nothing predicted when reversal trading after 10:30 pays (about 0 in every quintile, both periods).

## Finding 34 — The SNDK riders on SPOT and CRWD; where the return comes from; what drive long keeps

SNDK's chosen settings applied unchanged (`wave_rider.py` now rescales 5-min sessions that are not split-adjusted
against the daily closes, e.g. CRWD's 4-for-1 on 2026-07-02):

| Period | Buy and hold | Drive | Drive-trail | Drive-trail + reversal-trail | Day-type switch |
|---|---|---|---|---|---|
| SNDK May 15 – Oct 16 2026 | −1.6% | +72.2% | **+73.6%** | +71.6% | +69.9% |
| CRWD May 1 – Oct 23 2026 | +126.6% | +40.8% | **+44.0%** | +36.7% | +31.8% |
| SPOT 2026 | −0.3% | **+8.1%** | +3.2% | +3.6% | −4.9% |
| CRWD May 2025 – Apr 2026 | +3.3% | −7.1% | −11.0% | −18.3% | **+9.4%** |
| SPOT 2025 | | +17.6% | | | **+29.2%** |

In strong intraday uptrends the trailing stop adds 1.5–3 points; in flat or choppy stretches it loses, and the
day-type switch is the reverse. The ticker's trend sets most of the result. The best of the whole grid on CRWD's test
caught 0.105 ADR per session, about SNDK's ceiling.

**Intraday vs overnight** (daily split-adjusted bars, log-split): CRWD May–Oct 2026 made +133.6% open-to-close and
−3.0% from the overnight gaps (60% of sessions closed above their open; gaps 51% up). The year before: +1.0% / +2.3%.
SNDK May–Oct 2026: −3.8% / +2.3%; SPOT 2026: +2.8% / −3.0%.

**What drive long keeps** (CRWD May–Oct 2026, summed daily open-to-close moves +93.4%): drive long caught +44.6%
before costs (48%; +41.7% after). The first 5-min bar of the days it traded was worth +79.9% (bought at its close,
and partly selection: a green bar is up by definition); the 24 stopped days recovered +16.2% after the stop-out; the
64 red-first-bar days it skipped lost −47.3% (44% up, average −0.74%; traded days averaged +2.43%).

## Finding 35 — Re-entering drive long above the stop-out level

Re-buy the first close back above the stop-out level (the first bar's low), until 15:00, held to the close — a lower
and earlier trigger than Finding 28's "back above the entry". Change vs drive long (summed %, 5 bps):

| Ticker / period | Drive | Above the stop level, once (stop: low since the stop-out) | Once, no stop | Unlimited | Above the entry (Finding 28) |
|---|---|---|---|---|---|
| CRWD May–Oct 2026 | +40.8% | +4.0 | +8.5 | +4.8 | +4.6 |
| CRWD May 2025 – Apr 2026 | +2.9% | +16.2 | +28.5 | +22.5 | +9.2 |
| SNDK May–Oct 2026 | +72.2% | −4.5 | −27.4 | −6.7 | −8.9 |
| SNDK Feb 2025 – May 2026 | +70.3% | +25.0 | +39.3 | +19.5 | +18.2 |
| SPOT 2026 | +8.1% | −5.8 | −8.7 | −9.5 | −1.8 |
| AMD 2026 | −18.2% | +29.5 | +27.6 | +15.6 | +0.7 |
| SNPS 2026 | −8.6% | +17.5 | +19.2 | +13.5 | +9.0 |
| MRNA 2026 | +123.7% | 0.0 | +13.8 | +9.9 | −1.7 |
| APP 2026 | +33.9% | +4.7 | +1.4 | +4.3 | −3.2 |
| MDB 2026 | +5.3% | −7.8 | −10.8 | −16.2 | −12.4 |
| CRWV 2026 | +48.4% | −25.2 | −24.4 | −33.6 | −16.6 |
| **Sum / better in** | | **+53.6 / 6 of 11** | **+67.0 / 7 of 11** | +24.1 / 7 of 11 | −2.9 / 5 of 11 |

Re-entries won 31–49% (54–63% without a stop) but buy back lower. It helped where drive long struggled (AMD −18% →
+11% with the drawdown −$3.4k → −$1.3k; SNPS; CRWD's and SNDK's choppy stretches) and hurt in one-way runs (CRWV,
SNDK May–Oct, MDB, SPOT). No stop made the most but doubled SNDK's May–Oct drawdown (−$0.9k → −$2.1k). Only 2025–26
tested; Finding 28's re-entries all lost on 2020–22.

## Finding 36 — Ticker checks, and whether the intraday vs overnight split picks the setup (no)

`analysis_scripts/ticker_setup_check.py` (split-adjusted bars, 5 bps, $10k per trade). **Single-ticker checks**
(drive-trail and re-entry as in Findings 32 and 35; overnight = MA200 filter, earnings nights skipped):

| Ticker / period | Buy and hold | Intraday / overnight (same window) | Drive | Drive-trail | Re-entry | Overnight |
|---|---|---|---|---|---|---|
| 7 EC2 tickers, 2026 | | | +327% | **+355%** | +348% | |
| CRWD May 1 – Oct 23 | +126.6% | +133.6 / −3.0 | +40.8 | +44.0 | **+44.8** | |
| PLTR Jun 25 – Oct 23 | +76.6% | +57.3 / +12.3 | +11.2 | +15.6 | **+20.6** | |
| SPCX Jul 28 – Oct 23 | +34.9% | | +21.8 | **+24.0** | +14.0 | |
| DDOG May 7 – Oct 23 | +43.4% | +99.0 / −27.9 | +7.7 | **+10.0** | +5.9 | |
| SNOW Jun 29 – Oct 23 | +29.7% | +28.3 / +1.1 | +9.2 | **+9.6** | +2.8 | −23.0 (+0.2 with the +23% earnings night) |
| LLY May 1 – Oct 23 | +34.2% | −4.5 / +40.5 | +2.2 | +5.2 | −4.4 | **+20.1** |
| CRM Aug 28 – Oct 23 | −0.8% | −6.4 / +6.1 | −8.0 | −7.6 | −10.6 | **+3.6** |
| MU May 1 – Oct 23 | +71.5% | +3.5 / +65.7 | +18.7 | +17.7 | +15.5 | **+42.6** (+58.8 with earnings) |
| FIX Aug 10 – Oct 23 | −32.0% | −27.8 / −5.8 | **+7.8** | +6.2 | +5.6 | +3.0 (always: −1.8) |
| FIX Apr 8 – Oct 23 | −23.1% | −32.8 / +14.5 | −14.2 | −17.8 | −13.8 | **+21.1** (always: +16.3) |

- Drive-trail beat drive long on 8 of 11 checks (small margins), lost on MU and both FIX windows.
- Re-entry beat drive long on 4 of 11 (the 7 EC2 tickers, CRWD, PLTR, FIX Apr) — where stop-outs recovered (PLTR's 26 stopped days
  later gained +21.3%; DDOG's, SNOW's, MU's kept falling).
- The green-first-bar filter keeps drive long out of weak stocks' worst days (FIX Aug–Oct +7.8% while the stock fell
  32%: its 32 red-first-bar days lost −44.4%). Most green days' gain is in the first 5-min bar, before the 09:35 entry
  (DDOG +89.7% vs +10.7% kept after it; PLTR, SNOW and LLY alike).
- The MA200 filter mattered only on falling FIX (+3.0% vs −1.8%, +21.1% vs +16.3%).

**The split picked the winner only in hindsight.** Within each window the split matched the better family, but the
same window decided both. Walk-forward on 16 tickers (SNDK MRNA APP AMD MDB CRWV SNPS CRWD PLTR DDOG SNOW LLY CRM MU
FIX SPOT), Jul 2025 – Oct 2026, 256 ticker-months: each month trade drive long if the previous 63 / 126 sessions'
intraday return beat the overnight return, else the overnight hold (always when under 200 daily closes):

| Rule (summed %) | 2025 H2 | 2026 | Total | Ticker-months up |
|---|---|---|---|---|
| Always drive long | +27.9 | **+397.5** | +425 | 53% |
| Always overnight | **+415.2** | +149.4 | +565 | 43% |
| Split, previous 63 sessions | +315.1 | +253.1 | +568 | 50% |
| Split, previous 126 sessions | +210.9 | +295.0 | +506 | 47% |
| Split, aside when the better side was negative (63 / 126) | | | +549 / +482 | 46% / 42% |
| Both families (two positions) | +443.1 | +546.9 | **+990** | 56% |
| *Hindsight: the better family each month* | *+596.9* | *+926.9* | *+1,524* | *73%* |

The split chose next month's better family 53% (63 sessions) and 52% (126) of the time; the rank correlation
between the past split (overnight − intraday) and next month's (overnight − drive) result was +0.00 / −0.01. The
swing was market-wide — overnight holds won in H2 2025, drive long in 2026 — and a ticker's own split did not track
it. It helped only where one family was consistently bad (MDB +27.5 vs overnight −30.9; CRM, LLY) and cost elsewhere
(AMD +8.7 vs overnight +94.3; FIX −0.4 vs +53.7).

The split is still useful descriptively: where a ticker has been earning, its up-session and up-gap rates, and how
much overnight risk it carries (MU's last 20 sessions to Oct 23: −14.5% overnight, 42% of gaps up, worst −5.6%,
against +65.7% over May–Oct). `ticker_setup_check.py` prints it for the whole window and the last 20 / 60 sessions.

## Finding 37 — Short setups for down markets (2020–2026), and a look-ahead in the dip / rally-high limit

Every long rider of `wave_rider.py` was run on price-flipped bars (`flip_bars`: price → k / price, so rallies become
drops and highs become lows; `short_pct` maps a trade back to the real short — a drive long on flipped bars equals a
drive short exactly), plus an overnight short (short the 15:55 close, cover at the next open), 8 wave settings, 5 bps,
no borrow cost. Tickers: the 16 of Finding 36 plus QQQ, and for 2020–25 also AAPL MSFT NVDA GOOGL AMZN META TSLA AVGO
(25; tickers not yet listed skipped, splits rescaled). Down windows, by QQQ:

| Window | QQQ | Intraday / overnight |
|---|---|---|
| 2020 Covid crash (Feb 20 – Mar 23) | −27.9% | −3.9 / −25.0% |
| 2021 Feb 16 – Mar 8 | −11.1% | −8.0 / −3.3% |
| 2022 full bear year | −33.3% | −14.8 / −21.7% |
| 2023 Jul 20 – Oct 26 | −10.2% | −10.0 / −0.2% |
| 2024 Jul 11 – Aug 7 | −13.6% | −12.2 / −1.5% |
| 2025 tariff drop (Feb 19 – Apr 8) | −22.7% | −13.4 / −10.8% |
| 2026 Jan 29 – Mar 31 | −8.8% | −2.4 / −6.5% |
| 2026 Jun 1 – Jul 30 | −7.3% | −10.1 / +3.2% |
| 2026 Oct 6 – 23 | −7.4% | −3.0 / −4.5% |

**A look-ahead, found while writing the monitor version.** The limit at the last confirmed dip (shorts: rally high)
used the level on the bar whose close confirmed it, so it could fill before the level was known. Fixed in
`ride_limit` (the level counts from the next bar; test added). The rally-high retest short had looked like the one
short that worked everywhere (2026: all 24 variants up in Jan–Mar, 19 in Jun–Jul); fixed, 6 of 24 in Jun–Jul, and the
chosen setting (0.2 buffer, 3 / 23.6% / 3.0) went from +68.5 / +52.3 / +11.9% to +44.3 / +4.0 / −0.8% on the three
2026 windows. Finding 33's long `limit-dip` numbers carry the same flaw (they already lost out of sample).

**With the gate on (QQQ's previous close below its 50-day MA)**, summed % at $10k per trade:

| Short setup | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 Jan–Mar | 2026 Jun–Jul | 2026 Oct | Down windows up | Sum | 2026 elsewhere |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **Overnight short** | +478.6 | −71.5 | +251.9 | +20.8 | +57.3 | +383.2 | +32.8 | −72.0 | +32.8 | **7/9** | **+1,114** | −211.0 |
| **Drive short + one re-entry below the stop level (no stop on it)** | −114.6 | +95.1 | +89.9 | +110.6 | +33.6 | +70.4 | +25.9 | +13.0 | −5.9 | **7/9** | **+318** | −17.5 |
| Drive short + re-entry (stop: high since the stop-out) | −180.5 | +91.3 | +95.4 | +96.4 | −5.7 | +82.3 | +15.8 | −0.9 | −7.9 | 5/9 | +186 | +6.2 |
| Drive short (red first bar, stop its high) | −120.3 | +51.9 | +68.7 | +95.0 | −51.0 | +67.1 | +12.0 | +3.1 | −4.3 | 6/9 | +122 | +10.9 |
| 10:30 trend-down day (daytype-trend) | −68.6 | +18.9 | +133.4 | +53.8 | −13.5 | −14.7 | +44.9 | +10.5 | −13.7 | 5/9 | +151 | −1.5 |
| Retest of the last rally high (fixed) | +49.8 | +30.1 | −322.7 | +3.0 | −1.1 | −26.9 | +58.8 | −21.7 | +2.1 | 5/9 | −229 | −48.0 |

- Without the gate the overnight short made +1,590 in the down windows but −698 in the rest of 2026; the drive short +
  re-entry (no stop) +689 / −240. The gate costs the overnight short some crash nights and keeps most of the up-market
  losses away. Per trade the edges are thin: +0.15% (overnight), +0.06% (drive + re-entry).
- The overnight short pays in declines driven by gaps (2020, 2022, 2025) and loses in session-driven ones (2021, Jun–Jul
  2026); the drive short is the reverse in 2020 (overnight crash) and strong in 2023 and 2025.
- Shorting rallies into VWAP or the 5-min MA20, confirmed wave turns down and reversal HIGH? entries lost in most windows.
- The gate was chosen on 2026 (it beat QQQ below its MA20, MA20 below MA50 and QQQ's trend state); it is a placeholder for
  a better market indicator.

The wave setup monitor alerts the two reliable shorts on gated sessions (`short_setups.py`; retest opt-in) and, when
the overnight short is on, skips its long overnight holds on those sessions, so it never buys and shorts the same close.

## Finding 38 — $10k portfolios of four tickers in 2026: which of the monitor's legs earned

`analysis_scripts/setup_portfolio_check.py`. Four groups of four tickers, Jan 2 – Oct 23 2026, $10k split $2,500 per
ticker per trade (one position per ticker at a time, not compounded), 5 bps, no borrow cost. Legs as the monitor runs
them: drive long and its options (`--drive-trail`, `--drive-reentry`), the gated drive short + re-entry and overnight
short (QQQ's previous close below its 50-day MA, 80 sessions), the overnight long (MA200, earnings nights skipped) on
the other sessions. Nothing was tuned on these runs; the per-ticker best leg afterwards is only a ceiling.

| Plan (return on $10k) | SNDK APP SPOT MDB | MPC FTNT QLYS SN | TSLA GOOGL AAPL META | LRCX AMAT AVGO PLTR | Sum $ |
|---|---|---|---|---|---|
| Buy and hold, equal weight | +83.0% | +111.1% | +1.7% | +17.5% | |
| Monitor rules (defaults: drive long, gated shorts, overnight long / short) | +34.0% | +10.7% | −5.6% | −12.1% | +2,701 |
| **Drive long + gated drive short** | **+51.2%** | +21.1% | **+7.4%** | −7.8% | **+7,189** |
| Drive long only | +47.5% (−$427 DD) | +20.4% | +4.6% | −8.9% | +6,366 |
| Drive-trail only | +46.3% (−$346 DD) | +18.8% | +3.4% | −11.0% | +5,747 |
| Drive + re-entry only | +45.9% | +19.9% | +3.2% | −6.1% | +6,289 |
| Drive-trail + re-entry only | +44.6% | **+22.8%** | +0.4% | −7.1% | +6,077 |
| Overnight long on every allowed night | +2.7% | −2.2% | −9.8% | **+27.4%** | +1,813 |

**$ by leg inside the monitor rules:**

| Leg | Group 1 | Group 2 | Group 3 | Group 4 | Total |
|---|---|---|---|---|---|
| Drive long | +4,753 | +2,040 | +461 | −888 | +6,366 |
| Gated drive short + re-entry | +364 | +70 | +276 | +113 | **+823 (up in all 4)** |
| Overnight long (ungated sessions) | −469 | −307 | −594 | +1,440 | +70 |
| **Overnight short (gated sessions)** | −1,244 | −735 | −706 | −1,874 | **−4,559 (down in all 4)** |

- **The overnight short lost in every group** (−$4,559 on 16 tickers): the 2026 down weeks were shallow and many stocks
  kept rising overnight while QQQ was below its 50-day MA (SNDK −$819, LRCX −$596, AVGO −$656). Its long-history
  edge (Finding 37) came from gap-driven crashes (2020, 2022, 2025).
- **The gated drive short was small but positive in all four groups.**
- **Drive long earned on volatile intraday movers** (SNDK +$3,570, QLYS +$1,128, APP +$848 while APP fell 62%) and lost
  on the overnight-type semis (LRCX AMAT AVGO PLTR: −22.6 / −8.8 / −30.2 / −5.0% intraday, +67.2 / +54.9 / +30.6 /
  +14.2% overnight), where the overnight long made +$2,744, more than buy and hold.
- **Low-volatility names give the intraday setups little** (TSLA GOOGL AAPL META: 2.2–3.5% daily range, drive long
  +$461) and steady climbers are better held (MPC FTNT QLYS SN: +111% buy and hold vs +21%).
- **The drive options net out about even:** each helped some tickers and hurt others (drive-trail best on SNDK and MPC,
  re-entry on APP, QLYS, FTNT, LRCX, PLTR; both worst on SPOT, MDB, SN, META). Drive-trail lowered the drawdown on the
  first group (−$346 vs −$427).

**Two more groups, and the monitor with `--short-setups drive`.** P MU DDOG SNOW (buy and hold +105.5%) and FANG BABA
OKLO PANW (+10.8%) repeated the pattern: the gated overnight short lost again (−$1,432, −$785; 0 of 6 groups, −$6,776 on
24 tickers), drive long earned (+$1,124, +$1,296). The monitor used to skip the long overnight hold on every gated
session; those skipped nights would have made +$2,953 across the six groups. It now skips them only when the overnight
short is on, so `--short-setups drive` keeps them:

| Group | Monitor defaults | Monitor with `--short-setups drive` |
|---|---|---|
| SNDK APP SPOT MDB | +$3,405 (+34.0%) | **+$5,389 (+53.9%)** |
| MPC FTNT QLYS SN | +$1,068 (+10.7%) | **+$1,890 (+18.9%)** |
| TSLA GOOGL AAPL META | −$563 (−5.6%) | **−$246 (−2.5%)** |
| LRCX AMAT AVGO PLTR | −$1,209 (−12.1%) | **+$1,969 (+19.7%)** |
| P MU DDOG SNOW | +$83 (+0.8%) | **+$2,387 (+23.9%)** |
| FANG BABA OKLO PANW | +$184 (+1.8%) | **+$1,305 (+13.1%)** |
| **Total** | **+$2,968** | **+$12,694** |

Better in all six groups, with a smaller drawdown in four. The script models a generic mix (every ticker runs every leg, the overnight long
with the MA200 filter); the monitor runs only each ticker's configured setups, and EC2 holds `overnight always` on MRNA
SNDK AMD SNPS. On those four, `--overnight-mode always` changed the totals by +$233 (defaults: +$6,999 → +$7,231) and
+$371 (`--short-setups drive`: +$8,887 → +$9,258), so the comparison holds. The case for the overnight short rests on crashes (2020,
2022, 2025, Finding 37), which 2026 did not have; the default keeps it so a crash is covered.

## Finding 39 — Which setups hold up in 2026's up and down markets (the prod tickers, four windows)

The seven tickers the EC2 monitor watches (MRNA SNDK APP AMD MDB CRWV SNPS), every setup in four 2026 windows: two down
(Jan 28 – Mar 30, Oct 12 – Nov 6) and two up (Mar 31 – Apr 17, Jul 27 – Oct 9). Setup report trades at the fixed exits
(`REPORT_EXITS`), plus the monitor's drive options and the drive short + re-entry from `setup_portfolio_check`
(`ticker_legs`); 5 bps; earnings nights skipped by the overnight setups. % per trade is the mean net return per trade
across the seven tickers (number of trades in brackets).

| Setup | Up Mar 31 – Apr 17 | Up Jul 27 – Oct 9 | Down Jan 28 – Mar 30 | Down Oct 12 – Nov 6 | Same direction in both pairs? |
|---|---|---|---|---|---|
| overnight always | **+0.86%** (91) | +0.25% (371) | **−0.29%** (294) | **−0.81%** (129) | yes |
| overnight ma200 | +0.84% (44) | +0.28% (221) | −0.25% (153) | −1.04% (78) | yes |
| pullback long | +0.79% (22) | +0.55% (107) | −0.23% (74) | −0.08% (36) | yes |
| pullback long C1 | +0.90% (15) | +0.83% (61) | −0.20% (33) | −0.13% (18) | yes |
| bounce long | +0.19% (27) | +0.06% (130) | −0.04% (106) | −0.06% (50) | yes, small |
| drive long | +0.39% (51) | +0.84% (180) | **−0.05%** (160) | +0.60% (55) | no: flat in Jan – Mar |
| drive-trail | +0.34% (51) | +0.87% (180) | +0.02% (160) | +0.48% (55) | no: flat in Jan – Mar |
| drive long + re-entry | +0.28% (86) | +0.55% (256) | −0.14% (241) | +0.62% (73) | no |
| drive short + re-entry, every day | −0.50% (57) | −0.09% (295) | +0.09% (215) | +0.26% (123) | yes, weak in Jan – Mar |
| drive short + re-entry, gated (QQQ < MA50) | **−0.71%** (26) | −0.11% (98) | −0.12% (180) | +0.21% (88) | no |
| drive short (close exit) | +0.08% (40) | −0.17% (198) | −0.06% (141) | +0.32% (84) | no |
| pullback short | −0.22% (25) | −0.36% (88) | −0.27% (72) | +0.39% (35) | no |
| box break | −0.25% (32) | +0.03% (156) | −0.17% (132) | +0.28% (59) | no |
| box gap | −0.15% (18) | −0.49% (66) | −0.43% (56) | −0.02% (35) | negative in all four |

**Overnight always per trade by ticker:**

| Ticker | Up Mar 31 – Apr 17 | Up Jul 27 – Oct 9 | Down Jan 28 – Mar 30 | Down Oct 12 – Nov 6 |
|---|---|---|---|---|
| MRNA | +0.28% | +1.07% | −0.37% | −0.98% |
| SNDK | +1.32% | +0.40% | −0.03% | −0.52% |
| APP | +1.11% | −0.10% | −0.52% | −0.25% |
| AMD | +0.69% | +0.27% | −0.27% | −0.85% |
| MDB | +0.64% | −0.52% | −0.29% | −0.71% |
| CRWV | +1.38% | +0.18% | −0.25% | −1.92% |
| SNPS | +0.60% | +0.44% | −0.30% | −0.43% |

- **The overnight hold follows the market.** All seven tickers lost overnight in both down windows (earnings nights
  already skipped; the worst were ordinary gap-downs such as AMD −10.2% on 10/29) and all seven made money from
  Mar 31 to Apr 17. Since Oct 12 it cost −15.0% on $10k ($1,429 a trade), more than any setup made.
- **Pullback long (and C1) only work in uptrends:** +0.55% to +0.90% per trade in both up windows, negative in both down
  windows.
- **Drive long is not market-proof.** It led both up windows and held +0.60% from Oct 12, but was flat in Jan – Mar
  (−0.05%, 29% won; MRNA, AMD and MDB lost while APP, SNDK and CRWV made +0.56% to +0.78%). Re-entry lowers the
  per-trade return in uptrends (+0.55% vs +0.84%) and was worse in Jan – Mar (−0.14%).
- **The short setups are not a dependable down-market replacement.** They paid from Oct 12 (drive short +0.32%,
  pullback short +0.39%) but not across Jan – Mar, where only the every-day drive short + re-entry stayed positive
  (+0.09%) and the gated one lost (−0.12%).
- **The QQQ < MA50 gate is slow at turns.** It switched on Feb 4, a week into the Jan 28 decline, and stayed on through
  Apr 8, the first six sessions of the rally; the gated drive short lost −0.71% per trade there. In the Jul 27 – Oct 9
  uptrend it was on for 19 of 54 sessions (late Jul – early Aug, late Aug, mid Sep).
- **The prod config (picked Oct 7 on Jul 9 – Oct 6) is an uptrend config:** MRNA's drive long (+4.28% per trade from
  Jul 27), overnight always and pullback long, SNDK's drive long. From Oct 12 only 3 of the 21 per-ticker top-3 picks
  were in it. Replaying the config for Nov 2–6 (its setups at the fixed exits, plus the gated drive short + re-entry
  where the config has no drive short): +$452 on $10k (+4.5%, 65 trades, 46% won), vs +$799 for the generic
  `--short-setups drive` mix of Finding 38.

## Finding 40 — 2025 up / down windows, the ticker's own trend, and daily trend filters (2020–2026)

**Two 2025 windows added to Finding 39** (same seven tickers and method; SNDK from its Feb 24 2025 listing, CRWV from
its Mar 28 IPO): down Feb 25 – Apr 7 2025 (QQQ below its MA50 all 30 sessions) and up Apr 8 – May 21 2025 (the
gate stayed on for the first 17 of 31 sessions).

| Setup, % per trade | Up Apr 8 – May 21 '25 | Down Feb 25 – Apr 7 '25 |
|---|---|---|
| overnight always | +0.34% (212) | **−0.69%** (185, all 7 tickers negative) |
| drive long | +0.54% (110; CRWV's 15 trades +56% of the +60%) | −0.27% (87) |
| pullback long / C1 | **−0.16% / −0.35%** | −0.21% / −0.03% |
| drive short / + re-entry / gated | −0.27% / −0.36% / −0.28% | +0.03% / −0.10% / −0.10% |
| pullback short, box break | +0.06%, −0.22% | +0.10%, +0.11% |

The overnight hold kept its sign in all six windows (negative in 3 of 3 down, positive in 3 of 3 up). Pullback long
failed the 2025 rebound (a V-shaped recovery from a crash, not a steady climb), drive long was negative in two of
three down windows, and the shorts were thin again (Oct – Nov 2026 is still the only down window where they clearly
paid).

**The ticker's own trend.** Six of the 42 ticker-windows moved against the market (APP +41% in Oct – Nov 2026 and
−29% in Jul – Oct 2026, MRNA +6% / +13% and SNDK +19% in 2026 down windows, CRWV +25% after its IPO). Labelled by the
ticker's window return (hindsight), the shorts improve: drive short + re-entry on falling tickers made +0.07%, +0.27%,
+0.36% in the three down windows (−0.10%, +0.09%, +0.26% for all tickers), the plain drive short +0.13%, +0.14%,
+0.48%. Rising tickers still lost overnight in down markets (−0.20%, −0.61%, −1.45%): the overnight hold follows the
market, not the ticker. The trend known at the time, close vs its 20-day MA and the MA's slope, separated almost
nothing (overnight −0.13% up vs −0.05% down).

**15 daily trend measures, ticker and QQQ, at the previous close** (close vs MA20 / MA50 / MA200 / EMA10, MA crosses
and slopes, 5 / 10 / 20-session returns, higher 10-session highs / lows), scored per setup on the six windows pooled
(% per trade kept / dropped, windows where the filter raised the per-trade return):

| Setup (all trades) | Best measure | Kept / dropped | Sum of trade % | Windows |
|---|---|---|---|---|
| pullback long (+0.11%, 335) | ticker's 10-session high above the 10 before | **+0.58% / −0.21%** (137 kept) | +38 → +79 | 6 of 6 |
| pullback long C1 (+0.27%, 175) | same | **+1.01% / −0.25%** (72) | +47 → +73 | 5 of 6 |
| overnight always (−0.06%, 1,282) | QQQ above its MA50 **and** up over 10 sessions | **+0.21% / −0.18%** (403) | −75 → +83 | 4 of 6 |
| drive short (−0.06%, 666) | QQQ below its 10-day EMA **and** the ticker down over 20 sessions | +0.21% / −0.20% (227) | −38 → +48 | 4 of 6 |
| drive short + re-entry (−0.08%, 1,014) | the ticker down over 20 sessions | +0.01% (574) | −84 → +7 | 5 of 6 |
| drive long (+0.36%, 643) | QQQ above its MA50 | +0.81% / +0.11% | +233 → +186 | 4 of 6 |

- **Pullback long on higher highs worked in the down windows too** (C1: +0.37%, +0.34%, +1.30% kept), because it keeps
  the tickers still rising; it did not fix the 2025 rebound (−0.54%).
- **The overnight hold's QQQ rule** beats the MA50 gate alone (+0.03% a trade, sum +12), mostly by cutting weak nights
  in the Jul – Oct 2026 uptrend (+0.20% → +0.48%). Neither catches the first days of a decline while QQQ is still above
  its MA50: those nights lost −1.03% and −2.83% a trade (Jan 28 and Oct 12 2026 starts). From Oct 12 to Nov 6 2026 the
  filtered overnight long still lost −$850 on $10k (21 trades), against −$1,497 for every night.
- **Drive long should not be filtered:** the trades a filter drops still make +0.11%; QQQ above its MA50 is a sizing
  signal, not a switch.
- **No measure tracks the hindsight trend well** (57–75% agreement), so the turns stay the weak spot.

**Full years: the six-window winners mostly did not hold.** The filters were then run on whole years with the
setup report (2025 and 2026 to Nov 6 on the prod tickers; 2020 and 2022 on MRNA AMD MDB SNPS, APP in 2022, plus META
MSFT NFLX CRM ADBE MU, none split in those years; earnings nights skipped). % per trade, kept / dropped:

| Filter | 2020 | 2022 | 2025 | 2026 outside the six windows |
|---|---|---|---|---|
| pullback long (higher 10-session high) | +0.03% / −0.17% | −0.03% / −0.07% | −0.09% / −0.07% | −0.10% / +0.04% |
| pullback long C1 (same) | +0.08% / −0.22% | +0.03% / −0.12% | −0.05% / −0.01% | −0.23% / +0.15% |
| drive short (QQQ < EMA10, ticker down 20 sessions) | **−0.64% / 0.00%** | −0.10% / +0.11% | −0.01% / +0.02% | −0.15% / −0.13% |

**Overnight always by QQQ condition** (sum of trade %, trades in brackets):

| QQQ condition | 2020 (COVID) | 2022 (bear) | 2025 | 2026 to Nov 6 | Four years |
|---|---|---|---|---|---|
| every night | +303 (2,480) | −579 (2,707) | +365 (1,628) | +92 (1,466) | +181 |
| above its MA50 | +385 | −258 (772) | +322 | +45 | +495 |
| up over 10 sessions | +329 | −370 (1,031) | +446 | +104 | +508 |
| above its MA50 and up over 10 sessions | +287 | −264 (611) | +417 | +76 | +515 |
| above its MA200 | +275 | −101 (186) | +401 | +62 | +637 |
| **above its MA200 and up over 10 sessions** | +282 (1,844) | **−56 (77)** | +384 (924) | +57 (762) | **+667** |

- **Every gate skipped the March 2020 crash** (−163 for every night); the MA50 got back in fastest in April.
- **Only the MA200 handled 2022:** the MA50 and 10-session rules still let in 600–1,000 bear-market-rally nights, which
  lost more per trade (−0.33% to −0.43%) than holding every night (−0.21%). Above the MA200 and up over 10 sessions
  held 77 nights all year.
- **The cost is a little in steady years** (2026: +57 vs +92); a drop that starts while QQQ is still up over 10
  sessions is not caught.
- **Drive-short failed in all four years** and was removed; **pullback** helped only in 2020 and 2022, and its kept
  trades made +0.03 to +0.08% each.

**Implemented, off by default** (`trend_filters.py`): the monitor's `--trend-filters overnight pullback` (decided at
start-up from the daily bars before the session, one alert listing what is off; a blocked overnight hold gets a SKIP
at the close, a blocked pullback is not evaluated) with `overnight` = QQQ above its 200-day MA and up over 10
sessions; `setup_portfolio_check --trend-filters overnight` (and `--short-gate always`); and
`analysis_scripts/trend_filter_check.py`, which applies them to any setup report's trades (it reproduces +181 → +667).

## Finding 41 — Down-market setups: what pays in the 2025–26 down legs, and which gate keeps it (2020–2026)

**Sample:** QQQ's five down legs of 7% or more in 2025–26, peak to trough: Feb 20 – Apr 8 2025 (−22.9%), Oct 30 –
Nov 20 2025 (−7.9%), Jan 29 – Mar 30 2026 (−11.8%), Jun 3 – Jul 29 2026 (−7.0% and −11.1% with a 5-day bounce),
Oct 7 – Nov 6 2026 (−13.6%, ongoing). Twelve tickers: the prod seven (MRNA SNDK APP AMD MDB CRWV SNPS) plus META MSFT
CRM ADBE MU (NFLX left out for its Nov 2025 split). Every setup report setup with every exit (13 setups, 26 setup /
exit pairs with 40+ trades) plus the monitor's drive short + re-entry and overnight short (`ticker_legs`), 5 bps.

| Leg (sum of trade %) | Feb–Apr '25 | Nov '25 | Feb–Mar '26 | Jun–Jul '26 | Oct–Nov '26 | Total | Per trade | Legs + | $ on $10k |
|---|---|---|---|---|---|---|---|---|---|
| **overnight short** | +155.3 | −2.9 | +116.7 | +12.5 | +106.6 | **+388.2** | +0.22% | 4 of 5 | +$3,235 |
| **drive short + re-entry** | +80.3 | +122.1 | +46.8 | +54.5 | +69.1 | **+372.9** | +0.26% | **5 of 5** | +$3,108 |
| drive short (eod) | +77.9 | +76.7 | +10.9 | −33.1 | +51.4 | +183.8 | +0.19% | 4 of 5 | |
| drive long (giveback) | −30.3 | +8.7 | +34.7 | +21.8 | +11.3 | +46.2 | +0.05% | 4 of 5 | |
| box gap (giveback) | −3.2 | −9.3 | +12.7 | +19.5 | +12.2 | +31.9 | +0.10% | 3 of 5 | |
| drive long (eod) | −63.1 | −0.5 | −27.5 | +19.8 | +39.8 | −31.5 | −0.04% | 2 of 5 | |
| overnight long | −191.8 | −14.6 | −164.9 | −57.9 | −132.4 | −561.6 | −0.32% | 0 of 5 | −$4,680 |

($ on $10k: $833 a trade, 1/12 per ticker, not compounded.) Every bounce, pullback, box break / fade and drive fade
pair was flat or negative; the two monitor shorts were positive on 11 of 12 tickers.

**Behind a gate known at the time** (previous close; full years, 2020 and 2022 out of sample: MRNA AMD MDB SNPS META
MSFT CRM ADBE MU, APP in 2022), sum of trade %:

| Drive short + re-entry, gate | 2020 | 2022 | 2025 | 2026 | 4 years | Per trade |
|---|---|---|---|---|---|---|
| **QQQ < MA50 and down over 10 sessions** | −106 | +85 | +51 | −7 | **+23** | +0.01% |
| QQQ < MA50 (current) | −105 | +73 | +20 | +31 | +19 | +0.01% |
| QQQ < MA200 | −68 | +33 | −44 | +40 | −39 | −0.02% |
| every day | −92 | +107 | −47 | −7 | −39 | 0.00% |

| Overnight short, gate | 2020 | 2022 | 2025 | 2026 | 4 years | Per trade |
|---|---|---|---|---|---|---|
| **QQQ < MA200** | −40 | **+235** | +1 | −57 | **+139** | +0.04% |
| QQQ < MA50 and down over 10 sessions | +89 | +88 | −52 | −89 | +36 | +0.01% |
| QQQ < MA50 (current) | +34 | +143 | −117 | −139 | −79 | −0.02% |
| every day | −512 | +313 | −674 | −333 | −1,206 | −0.12% |

(Also tried: QQQ down over 10 sessions, below its EMA10, below both MAs, MA50 falling; all worse.)

- **The peak-to-trough edge mostly disappears behind a real gate.** The gate turns on after a drop has started and
  stays on into the rebound: in 2020 (a five-week crash, then a V) every gate lost on the drive short (−68 to −106).
  2025 and 2026 had the same shape on a smaller scale.
- **Shorts pay in a slow bear year:** in 2022 every gate made money (overnight short +235 behind the MA200, drive short
  +73 to +107).
- **Defense beats offense:** keeping the overnight long out (QQQ above its MA200 and up over 10 sessions, Finding 40)
  added +486 over the same four years; the best short gates added +139 and +23.
- **Portfolio check, 2022, MRNA APP AMD MDB SNPS:** the monitor's defaults (drive long, drive short + re-entry,
  overnight short, overnight long on the other nights) made +$2,382 on $10k with the current gate and +$3,175 with
  `--short-gate qqq-ma50-down10 --overnight-short-gate qqq-ma200`; `--short-setups drive` lost in 2022 (−$262).

**Implemented, off by default:** `--short-gate qqq-ma50-down10 | qqq-ma200` (short_setups.GATES) and
`--overnight-short-gate` in the monitor (the overnight short and the long holds it skips follow it; the start-up alert
shows both gates) and in `setup_portfolio_check`.

## Finding 42 — Finding tickers for the core setups: a monthly volume + range screen (2020–2026)

**Core setups** throughout: drive long (green first bar, stop its low, held to the close) plus the overnight long
(15:55 close to the next open, earnings nights skipped) on the nights the overnight trend filter allows (QQQ above its
200-day MA and up over 10 sessions, Finding 40); 5 bps a trade, split-adjusted bars (`ticker_legs`).

**Universe:** active NYSE / Nasdaq stocks from Alpaca's asset list, funds removed by name, price ≥ $10 and median
daily dollar volume ≥ $100M over the six months before the year (2026: 782 stocks, 98 in QQQ, 383 in SPY, 301 others
standing in for the Russell 2000, whose holdings file could not be downloaded). Index labels use today's members, and
the asset list holds today's listed stocks only (survivorship: names delisted since are missing, more so in early
years).

**2026 across the universe (Jan 2 – Nov 6):** most stocks lost with the core setups (QQQ members +0.5% a ticker, 35%
positive; SPY −13.9%, 19% positive; others −17.6%, 20% positive). Of 13 prior traits (momentum, MAs, range, gaps,
trend smoothness, dollar volume) only dollar volume predicted the result on its own (rank correlation +0.17 core,
+0.18 drive long). Volume and range together sorted it (mean core sum % per ticker, tickers in brackets):

| $ volume \ 60-day range | < 2.5% | 2.5–4% | 4–6% | 6%+ |
|---|---|---|---|---|
| $100–300M | −15.2 (202) | −15.8 (171) | −17.7 (63) | −25.2 (18) |
| $300M–1B | −12.8 (123) | −13.3 (84) | −19.3 (23) | −3.4 (19) |
| $1B+ | −5.0 (31) | −4.2 (24) | **+4.9 (15)** | **+15.5 (9)** |

Drive long per trade: +0.23% in the $1B+ / 6%+ cell, +0.09% at 4–6%, negative everywhere else; a wide range on a
thinly traded stock was the worst cell. The 24 stocks with $1B+ and a 4%+ range at the start of 2026 made +212.7% in
total (drive long +0.13% a trade on 18 of 24 positive; overnight −0.04%); the crypto-linked names (COIN, BMNR, HOOD,
MSTR, CRCL, SOFI) were 6 of the bottom 9. **2025 (618 stocks, traits at the end of 2024)** pointed the same way: a 4%+
range was positive on 78–100% of tickers (universe 35%), the $1B+ / 2.5%+ cells +27.6 to +34.8% a ticker, and
stocks under a 2.5% range lost in both years.

**Monthly re-pick without hindsight.** At each month's first session, rank the screen passers by their last 63
sessions of core results and hold the top N for the month ($10k split N ways). A one-off quarterly version (Q2 → Q3
2026, top 5) made +$1,280 (+0.23% a trade vs −0.04% for the universe), almost all from SNDK. Ranking alone (no
screen) failed: the 1-month lookback lost in every year (2026 top 5 −$4,222; last month's winners reversed), the
3-month lookback was mixed (2023 −$1,436, 2025 +$1,029, 2026 +$2,383). The screen is what made it work; a fixed $1B
cut left 2023 nearly empty (1.7 passers a month), so the cut is relative:

| $10k, monthly, 3-month lookback | 2020 | 2022 | 2023 | 2025 | 2026* | Five years | Years + | Worst DD |
|---|---|---|---|---|---|---|---|---|
| **Top 150 by $ volume, range 4%+, top 5** | +2,670 | **+114** | +3,196 | +3,154 | +2,408 | **+11,542** | **5** | −2,499 |
| $1B+, range 4%+, top 5 | +3,499 | −121 | +873 | +3,800 | +3,400 | +11,451 | 4 | −2,165 |
| Top 100 by $ volume, range 4%+, top 5 | +2,922 | −331 | +1,793 | +3,879 | +3,176 | +11,439 | 4 | −2,646 |
| Top 150 by $ volume, range 4%+, top 10 | +3,233 | −287 | +2,009 | +2,431 | +1,875 | +9,261 | 4 | −2,468 |
| Top 50 by $ volume, range 4%+, top 5 | +1,955 | −209 | +5 | +3,416 | +3,107 | +8,274 | 4 | −2,046 |
| QQQ buy and hold | +47.6% | −33.1% | +53.8% | +20.2% | +6.8% | | | |

(*2026 to Nov 6.) Passers a month (top 150, 4%+): 44.5, 47.6, 12.8, 23.8, 51.5. The combinations were chosen on 2023,
2025 and 2026 (24 tried, all positive over the three years) and tested on 2020 and 2022. A 4% range beat 3% in
nearly every pairing; top 5 beat top 10 and holding every passer.

- **2020 suited it** (+$1,955 to +$3,499): the crash widened the ranges of the liquid leaders, the trend filter kept the
  overnight longs out in March, and the 3-month lookback moved into the rebound leaders.
- **2022 broke even with long-only setups while QQQ fell 33%** (drawdowns like any other year, −$2,000 to −$2,600):
  the overnight filter kept the holds out and drive long only trades green opens. The gated shorts (Finding 41) are
  what would add in such a year.
- **Losing months are market-wide drops** (Feb–Mar and Oct 2026, Jan 2025): every version and the universe lost then.
- **Concentration:** a few names carry a year (SNDK picked 10 of 11 months in 2026; TSLA, NVDA, AMD in 2023).

**Implemented:** `analysis_scripts/ticker_screen.py` runs the procedure as of a date (default the last completed
session): universe, top 150 by dollar volume, 4%+ range, 63-session core results, top 5; `--write-config` writes a
wave setup monitor config (`drive long` + `overnight always` per pick) for `--trend-filters overnight`.
`analysis_scripts/ticker_screen_walk_forward.py --years <year ...>` replays it month by month; on 2026 it made
+$2,927 (the study's +$2,408, same −$2,337 drawdown: its universe is every stock listed today, not the liquid list at
the start of the year, so a few picks differ). As of Nov 6 2026 the screen picked MRNA, MSTR, SNDK, CRCL, COIN.

## Finding 43 — The whole monthly process, walked forward over 2018–2026

`analysis_scripts/monthly_process_walk_forward.py`. Each month's first session, with nothing from after it: the
`ticker_screen` top 5 (Finding 42, no manual swaps); each pick's setups from the monitor's config refresh
(`top_setups_by_ticker`: top 3 long / overnight setups over the last 63 sessions, 3+ trades, positive); then the month
traded with the monitor's rules: setups at their fixed exits, overnight longs only on nights the overnight trend filter
allows (Finding 40), the drive short + re-entry behind `qqq-ma50-down10` and the overnight short behind `qqq-ma200`
(Finding 41) on the picks plus QQQ. $10k, $2,000 a trade, 5 bps; Jan 2 – Nov 6 2026. (Findings 43–45 include
QQQ's drive short; from Nov 11 2026 QQQ is only the gate and trend benchmark and is not traded. Its drive short made
about −$200 over the eight years, uncapped: 2018 +182, 2019 −231, 2020 −168, 2021 +7, 2022 −4, 2024 −26, 2025 +18,
2026 +7 (+$80 capped). The past runs were redone without QQQ in Finding 46: −$258 over the eight years.)

| Plan | Trades | Won | Per trade | P&L | Max DD | Months + |
|---|---|---|---|---|---|---|
| Screen + setup refresh + shorts (the monitor as deployed) | 1,610 | 46.5% | +0.13% | +$4,055 | −$2,426 | 8 / 11 |
| **Same, without the overnight short** (`--overnight-short-gate off`) | 1,538 | 46.5% | +0.16% | **+$4,973** | −$2,426 | 8 / 11 |
| Screen + fixed setups (drive long, pullback long, overnight always) + shorts | 1,713 | 45.2% | +0.10% | +$3,373 | −$2,577 | 7 / 11 |
| Screen + setup refresh, no shorts | 1,220 | 48.5% | +0.18% | +$4,347 | −$2,392 | 7 / 11 |
| Screen + fixed setups, no shorts | 1,323 | 46.8% | +0.14% | +$3,665 | −$2,543 | 6 / 11 |
| Screen, drive long + filtered overnight long only (Finding 42) | 1,059 | 44.7% | +0.14% | +$2,927 | −$2,337 | 7 / 11 |

Months (first plan): Jan +1,797, Feb −595, Mar +103, Apr +1,425, May +1,809, Jun −1,792, Jul +869, Aug +360,
Sep +729, Oct −1,496, Nov 2–6 +846. By setup: drive long +$4,349 (478 trades, +0.45% each), bounce long +$682 (70%
won), drive short + re-entry +$626, pullback long +$377, pullback long C1 +$275, overnight ma200 +$57, **overnight short
−$918** (72 trades, −0.64% each, mostly the April rebound), **overnight always −$1,393** (437 trades, −0.16%).

- **Refreshing the setups monthly adds about $700** over fixed setups, mostly bounce long (picked for 20 of 55
  ticker-months). The refresh picked drive long for 51 of 55.
- **Drive long makes all of the profit**; the other setups net about −$300 together.
- **The overnight short lost again** (as in Finding 38); dropping it gives the best plan, +$4,973. The overnight long
  also lost: the refresh keeps it because the last three months earned, and the next month gapped against it.
- **June and October lost in every plan** (AI and semiconductor names falling together, then the current decline):
  monthly re-picking does not avoid market-wide drops.

**2025 (Jan 2 – Dec 31, same process, nothing cached from 2026):**

| Plan | Trades | Won | Per trade | P&L | Max DD | Months + |
|---|---|---|---|---|---|---|
| Screen + setup refresh + shorts | 1,736 | 44.7% | +0.13% | +$4,541 | −$2,484 | 5 / 12 |
| Screen + fixed setups + shorts | 2,032 | 43.8% | +0.13% | **+$5,166** | −$2,128 | 6 / 12 |
| Screen + setup refresh, no shorts | 1,266 | 45.7% | +0.10% | +$2,510 | −$1,492 | 6 / 12 |
| Screen + fixed setups, no shorts | 1,562 | 44.4% | +0.10% | +$3,135 | −$1,765 | 6 / 12 |
| Setup refresh + shorts, no overnight short | 1,466 | 43.7% | +0.12% | +$3,527 | −$1,997 | 6 / 12 |
| Fixed setups + shorts, no overnight short | 1,762 | 42.8% | +0.12% | +$4,152 | −$2,236 | 7 / 12 |

Months (refresh + shorts): Jan −861, Feb −108, Mar −56, **Apr +2,792** (the tariff crash and rebound: shorts +$1,997,
the overnight short +$1,451), May −614, Jun −938, Jul +934, Aug −348, **Sep +1,637, Oct +1,781** (CRCL, CRWV, IONQ,
OKLO), Nov −58, Dec +381.

**By setup, refresh + shorts:**

| Setup | 2025 | 2026 | Two years |
|---|---|---|---|
| drive long | +$937 (+0.09% a trade) | +$4,349 (+0.45%) | **+$5,286** |
| overnight always | **+$2,851** (+0.31%) | −$1,393 (−0.16%) | +$1,458 |
| drive short + re-entry | +$1,017 | +$626 | **+$1,643** |
| overnight short | **+$1,014** | −$918 | +$96 |
| bounce long | −$602 | +$682 | +$80 |
| pullback long + C1 | −$772 | +$652 | −$120 |
| overnight ma200 | +$97 | +$57 | +$154 |

**Both years:**

| Plan | 2025 | 2026 | Two years |
|---|---|---|---|
| **Setup refresh + shorts (the monitor's rules)** | +$4,541 | +$4,055 | **+$8,596** |
| Fixed setups + shorts | +$5,166 | +$3,373 | +$8,539 |
| Setup refresh, no overnight short | +$3,527 | +$4,973 | +$8,500 |
| Fixed setups, no overnight short | +$4,152 | +$4,291 | +$8,443 |
| Setup refresh, no shorts | +$2,510 | +$4,347 | +$6,857 |
| Fixed setups, no shorts | +$3,135 | +$3,665 | +$6,800 |

- **Keep the overnight short.** It made +$1,014 in 2025 (the April crash) and lost −$918 in 2026 (quick dips): about
  even over two years, and it is what paid in the crash. The 2026-only reading (drop it) does not hold.
- **The gated shorts together add about +$1,700 over the two years**; the drive short + re-entry was positive in both.
- **Refreshed vs fixed setups is a toss-up** (+$682 to the refresh in 2026, −$625 in 2025). In 2025 the refresh's
  extra pullback and bounce picks lost $1,374 while the overnight hold and drive long carried the fixed set.
- **The engine moves with the market:** drive long in 2026's quick dips (+$4,349), the overnight long in 2025's
  overnight-gap trends (+$2,851, BMNR, CRWV, NBIS, IREN, where drive long made +$937). Keep both.
- **Most months can lose** (6–7 of 12 in 2025): the year comes from a few big months.

**How the fixed set was picked** (drive long, pullback long, overnight always; C1 for SNDK and APP in prod). By
hand in November 2026, not by a rule: drive long and the overnight long are the setups the screen ranks on (Findings
38, 42); pullback long was the only other long setup positive on all five candidates in both halves of a Sep 8 – Nov 6
2026 setup report (+23%, 65% won); overnight always stayed despite losing there, on its longer record (Findings 13,
40) and because the trend filter switches it off in down markets. The 2026 fixed-set result is partly in-sample (the
choice used Sep – Nov 2026); 2025 is out of sample for it. A rule for this (each quarter, keep the setups positive in
both halves of the last six months, pooled over the current tickers) is untested.

**Eight years (2018–2022, 2024–2026; 2023 not run), after a hindsight review.** The review checked every step for data
from after the decision:

| Step | Finding | Fix | Effect |
|---|---|---|---|
| Universe | today's listed stocks only (survivorship) | `--include-delisted` / default in `monthly_process_walk_forward`: Alpaca's inactive NYSE / Nasdaq stocks added (7,607 vs ~6,355) | small: of 26 known collapses (BBBY, NKLA, SIVB, SPCE, …) only NKLA passed the screen (Oct 2020 – Feb 2021) and it ranked 13th or lower; the delisted passers were takeovers (XLNX, RTN, WORK) |
| $10 price floor | used today's split-adjusted close (NVDA looked like $3 before 2021) | raw close of the time | small (0–9 borderline names a year), but it shut out some later winners |
| Ranking and setup refresh | saw the overnight hold entered on the last session before the month, which exits after the pick | left out | negligible |
| Setup report bars | 5-min bars not split-adjusted: an overnight hold across a 10-for-1 split read −90% | trades held across a split are dropped (split days from raw vs adjusted daily closes, a >10% jump in their ratio) | 1–7 trades a year; NVDA's June 2024 "−$1,837" was one |
| Rules picked on the test years | screen on 2023 / 2025 / 2026, gates on 2020 / 2022 / 2025 / 2026, fixed set on Sep – Nov 2026 | cannot be undone; years tuned on are marked in-sample (`TUNED_ON`) | out-of-sample years: 2018, 2019, 2021, 2024 |
| Capital | every signal taken: up to 8–14 positions open at once | `--max-positions` (default 10, $20k) and returns on capital in use | the cap rarely binds at 10 |

Gates and the overnight trend filter use the previous close; the ranking, screen and refresh use only bars before the
month. With all fixes (and the split-rescaling fix of Finding 44, which changed 2021 only), plans capped at 10 open,
no extra costs ($2,000 a trade, 5 bps):

| Plan | 2018 | 2019 | 2020 | 2021 | 2022 | 2024 | 2025 | 2026 | 8 years | Avg capital in use | Return on it / yr | Out of sample | On $20k / yr |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **Fixed setups + drive short** | +2,268 | +929 | +514 | +1,582 | +4,586 | +8,255 | +5,069 | +5,950 | **+$29,153** | $9,688 | **+35.9%** | **+34.9%** | +18.2% |
| Fixed setups + both shorts (prod Nov 9) | +1,662 | +68 | −541 | +1,582 | +5,605 | +8,255 | +6,083 | +5,032 | +$27,746 | $10,216 | +31.8% | +29.4% | +17.3% |
| Setup refresh + drive short | +2,278 | +1,083 | −398 | −626 | +4,038 | +7,555 | +4,191 | +6,555 | +$24,676 | $8,733 | +33.4% | +31.3% | +15.4% |
| Setup refresh + both shorts | +1,671 | +222 | −1,454 | −626 | +5,057 | +7,555 | +5,205 | +5,637 | +$23,267 | $9,356 | +28.5% | +24.8% | +14.5% |
| Fixed setups, no shorts | −312 | +695 | +1,688 | +1,392 | +1,214 | +9,424 | +3,884 | +4,737 | +$22,722 | $7,863 | +32.5% | +30.8% | +14.2% |
| Setup refresh, no shorts | −171 | +849 | +814 | −915 | +922 | +8,744 | +3,072 | +5,446 | +$18,761 | $6,896 | +30.1% | +25.6% | +11.7% |

(Capital in use: each trading day's most money open at once, overnight holds included, averaged over the days traded.
Fixed setups + drive short: $7.2k–$11.4k a year on average, $20k peaks in 7 of 8 years; worst drawdown −$3,192 in
2020, a third of the average capital in use.)

- **Fixed setups + the drive short is best on every measure** and positive in all eight years (+5% to +80% on the
  capital in use; calm 2019–2021 +5% to +16%).
- **Drop the overnight short:** over eight years it is −$1,407 (paid in 2022 and 2025, lost in the 2018, 2019, 2020
  and 2026 rebounds); the four-year reading (2022–2026) favoured it, the longer one does not.
- **Fixed setups beat the monthly refresh** in 5 of 8 years (+$4,477 with the drive short).
- **The drive short adds about +$6,400** over no shorts (paid most in the 2018 Q4 and 2022 declines).
- **The leading setup changes by year:** the overnight long led 2019, 2020, 2024 and 2025, drive long 2022 and 2026,
  the drive short 2018. Keep the mix.
- **Costs decide the level.** With 5 bps of extra slippage and 2 bps a day of borrow on shorts (`--extra-cost-bps 5
  --borrow-bps 2`; off by default, real fills may land on either side of the bar close) the best plan fell to
  +$14,373 over eight years with 3 losing years (2019–2021); trades earn only about 0.1–0.3% each, so execution
  matters more than further rule tuning.
- **Money use:** each trade is $2,000; an account needs about $20k for busy mornings, but only about half is working
  on an average day.

**Top 3 instead of top 5** (`--picks 3 --capital 6000`: the same $2,000 trades, capped at 6 open, $12k; fixed setups
+ drive short, no extra costs):

| | 2018 | 2019 | 2020 | 2021 | 2022 | 2024 | 2025 | 2026 | 8 years | Avg capital in use | Return on it / yr | Out of sample | Worst DD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Top 5 | +2,268 | +929 | +514 | +1,582 | +4,586 | +8,255 | +5,069 | +5,950 | **+$29,153** | $9,688 | +35.9% | +34.9% | −$3,192 |
| Top 3 | +1,866 | +994 | −463 | +1,527 | +3,758 | +5,174 | +2,956 | +4,671 | +$20,483 | $6,400 | **+39.1%** | **+38.9%** | −$3,450 |

The top 3 earn more per dollar in use (6 of 8 years) but put less to work, so they make less; one weak pick weighs
more (2020 negative, worst drawdown half of the capital in use vs a third).

**Top 3 as one account, 2018–2026** (a one-off replay of the capped trades in entry order, realized P&L booked at
each exit; 2023 not run, the account sits flat through it):

| | Fixed $2,000 trades | Compounding (each trade 1/6 of the balance) |
|---|---|---|
| Start → end | $12,000 → $32,483 | $12,000 → $60,503 |
| Total return | **+171%** (~13.4% a year compounded, +22% simple) | **+404%** (~23% a year) |
| Lowest balance | $11,618 (Feb 2018) | $11,616 (Feb 2018) |
| Worst drawdown | −$3,481, −19.6% of the peak (Aug 12 – Dec 31 2020, recovered Mar 7 2022: 19 months) | −25.0% (same 2020 stretch); −$8,900 / −13.8% Jun – Aug 2026 |
| Losing months | 36 of 95; longest streak 4 (−$3,359) | 35 of 95; longest streak 4 (−$6,069) |
| Worst rolling 3 / 6 / 12 months | −$2,855 / −$2,253 / −$1,868 | −$3,875 / −$3,228 / −$2,974 |

Fixed-size year ends: 2018 $13,866, 2019 $14,779, 2020 $14,307, 2021 $15,878, 2022 $19,717, 2024 $24,856, 2025
$27,610, 2026 $32,483. Other drawdowns: Feb – Apr 2020 −12.7% (back by June), Jan – Apr 2025 −8.5%, Jun – Jul 2026
−4.7%. Skipping trades when the free cash is short changed nothing at fixed size: the balance never fell far enough.

- **No stretch came near ruin:** the account never fell more than 3% below its start, and the worst back-to-back run
  (the COVID crash, then Aug – Dec 2020 when the meme and vaccine picks fell together and the drive short caught the
  rebounds) was absorbed by 2018 – 2019 gains, though it took 19 months to make new highs.
- **Compounding earned about $28,000 more** (2.4x the profit), mostly in 2024 – 2026 when trades had grown to $5k –
  $11k; the price is larger dollar drawdowns and slightly deeper % ones (trades are largest after a winning run).
- **What could break it** is outside this test: an overnight gap across all three picks at once, extra slippage
  (5 bps roughly halves the eight-year result and turns calm years negative), a long bear market unlike 2018 – 2026,
  or larger trades (twice the size, twice every drawdown). Keep trades near 1/6 of the account and stop new entries
  after a fall of about 25% from the peak, beyond anything seen here.



## Finding 44 — The drive short in the ticker ranking (2018–2026), and a split-rescaling bug in the overnight legs

**Question.** `ticker_screen` ranks the passers by drive long + the filtered overnight long. Prod also runs the gated
drive short + re-entry on every pick (+$6,400 over eight years in Finding 43), and in a weak market the overnight long is
mostly filtered out, so the score is nearly all drive long. Should the drive short count too? Two variants of the
monthly process walk-forward (`--rank-shorts`): `gated` adds each stock's drive short on the days the
`qqq-ma50-down10` gate was on in the 63-session window; `all` adds it every day (the stock's shortability as a trait,
not the gate's timing).

**Bug found on the way.** `load_rider_bars` rescales the 5-min SIP bars (not split-adjusted) by comparing each
session's last bar with the split-adjusted daily close and dividing by the whole ratio it finds. A session whose last
bar sat more than 2% off the daily close (a halt, a thin or partial session: SHOP had a one-bar Mar 8 2022) found no
ratio and stayed unscaled, so an overnight leg across it read as a 10-for-1 jump: SHOP +886% (Mar 7 2022 and Apr 16
2021), GE ±700% six times in Feb–Mar 2020, AMC +808%, GME +344%, CVNA +386%, NOW +364%/+393%, NEE +278%, HON +111%.
Only stocks that later split were affected (the ratio is 1 otherwise). These fakes fed the screen's ranking (SHOP and
AMC were picked for months in 2021 on them) and `ticker_legs`' shorts; the setup report was not affected (raw prices,
and Finding 43 drops its split-night holds). Fix: `split_factors` carries the previous session's divisor across a
session it cannot match (the divisor only changes on the split day); the 39 affected tickers' caches were rebuilt and
all eight years rerun. **Only 2021 changed** in Finding 43's baseline: fixed setups + drive short +1,079 → +1,582, the
eight-year total +$28,650 → +$29,153 (tables there corrected).

**Result** (fixed setups + drive short, capped at 10 open, $2,000 a trade, 5 bps; capped P&L $):

| Ranking | 2018 | 2019 | 2020 | 2021 | 2022 | 2024 | 2025 | 2026 | 8 years | Return on capital in use / yr | Out of sample (2018, 19, 21, 24) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Long-only (current) | +2,268 | +929 | +514 | +1,582 | +4,586 | +8,255 | +5,069 | +5,950 | **+$29,153** | +35.9% | +$13,034 (+34.9%/yr) |
| + drive short, gated days | +2,244 | +1,126 | +1,945 | +693 | +6,500 | +7,801 | +4,922 | +6,401 | +$31,632 | +38.8% | +$11,864 (+32.1%/yr) |
| + drive short, every day | +2,492 | +1,358 | +2,402 | +1,784 | +6,718 | +7,880 | +4,855 | +4,955 | +$32,444 | +40.1% | +$13,514 (+36.7%/yr) |

The other plans move the same way (both shorts: +27,746 / +31,913 / +32,716; no shorts: +22,722 / +23,690 / +25,243).

- **The gated variant's gain is all in-sample:** +$1,431 in 2020 and +$1,914 in 2022, the years the gate was tuned on;
  the four out-of-sample years lose $1,170, and 2024–2026 are all lower. It ranks on when the gate happened to be on
  in the last quarter, which does not repeat.
- **The every-day variant is better in the five older years and worse in the three most recent** (2024 −$375, 2025
  −$214, 2026 −$995): +$480 out of sample (+4%), within one month's noise. Counting a stock's short side picks names
  that fall well, which in an up year are weaker longs (2026's picks lost −$1,630 on the long setups vs the long-only
  ranking's).
- **The every-day variant has the best total (+$3,291, +11%), but the gain sits in the bear years.** All three
  rankings trade the same setups; only the monthly picks differ. Every-day ranking minus long-only, by year:

  | 2018 Q4 selloff | 2019 up | 2020 crash / rebound | 2021 up, choppy | 2022 bear | 2024 strong up | 2025 down, then up | 2026 up, late selloff | Total |
  |---|---|---|---|---|---|---|---|---|
  | +224 | +429 | +1,888 | +202 | +2,132 | −375 | −214 | −995 | **+3,291** |

  2020 and 2022 give +$4,020; the other six years net −$729. Drawdowns are a little deeper in most years (2025
  −$2,913 vs −$2,106, 2024 −$1,575 vs −$1,237). Those two years are in-sample for the gates, which all three rankings
  share, not for this ranking (nothing in it was tuned), so the gain is a real down-market effect: counting the short
  side helps when the market is weak and costs when it is strong.
- **Decision (Nov 11 2026): keep the current setup for now.** The ranking stays long-only (`--rank-shorts none`), and
  the drive short + re-entry keeps trading only on its `qqq-ma50-down10` gate days, as in prod. `ticker_screen` prints
  each passer's drive short (`short_*` every day, `gated_short_*` on gate days) as information. The screen's eight-year
  record is for the long-only ranking; neither variant has an out-of-sample edge large enough to change it, and the
  three most recent years go the other way.
- **Market-switched ranking (`--rank-shorts switched`, tested Nov 11 2026).** At each month's pick, if QQQ's previous
  close was below its 200-day MA the ranking counts the drive short every day; otherwise it is long-only. It switched on
  in 20 of 95 months: 2018 Nov–Dec, 2019 Jan, Feb, Jun, 2020 Apr, 2022 Feb–Dec, 2025 Apr–May, 2026 Apr; never in 2021
  or 2024. Fixed setups + drive short, capped at 10 open:

  | Ranking | 2018 | 2019 | 2020 | 2021 | 2022 | 2024 | 2025 | 2026 | 8 years | Out of sample | Return on capital in use / yr | Worst DD |
  |---|---|---|---|---|---|---|---|---|---|---|---|---|
  | Long-only | +2,268 | +929 | +514 | +1,582 | +4,586 | +8,255 | +5,069 | +5,950 | +$29,153 | +$13,034 | +35.9% | −$3,192 |
  | Every day | +2,492 | +1,358 | +2,402 | +1,784 | +6,718 | +7,880 | +4,855 | +4,955 | +$32,444 | +$13,514 | +40.1% | −$3,162 |
  | **Switched** | +2,244 | +1,170 | +730 | +1,582 | +7,330 | +8,255 | +4,929 | +7,090 | **+$33,330** | +$13,251 | **+40.4%** | −$3,192 |

  Both shorts: +27,746 / +32,716 / +33,963; no shorts: +22,722 / +25,243 / +25,826 (long-only / every day /
  switched).
  - **Best total, and it cannot cost anything in up markets:** when QQQ is above its 200-day MA the picks are the
    long-only ones, so 2021 and 2024 are identical and the 2024–2026 loss of the every-day ranking is gone. Yearly
    drawdowns match long-only except 2022 (−$2,186 vs −$1,752).
  - **The gain (+$4,177) rests on a few months:** 2022 +$2,744 over 11 months and Apr 2026 +$1,140 (CRDO and DELL
    picked in place of ASTS and KLAC) make 93% of it. Of the 20 switched months 11 were better, 6 worse, 3 the same.
    Out of sample (2018, 2019, 2021, 2024) only +$217, because the switch was rarely on in those years.
  - **Mild hindsight in the rule:** it was designed after seeing the every-day ranking win in the bear years, and the
    200-day MA line is the overnight short's gate chosen on 2022 and 2025. Its next real test is the next time QQQ is
    below its 200-day MA. On Nov 10 2026 QQQ closed 674.76, below its 200-day MA (681.42), so the switch would be on
    for the December pick.

  **Year by year, long-only vs switched** (fixed setups + drive short, capped at 10 open, $2,000 a trade, 5 bps, no
  extra slippage; return on capital in use = the year's P&L over the average of each trading day's most money open at
  once, overnight holds included; return on $20k = the account the 10-position cap can need on a busy day):

  | Year | Market | Long-only P&L | Switched P&L | Avg capital in use (L / S) | Return on capital in use (L / S) | Return on $20k (L / S) | Worst drawdown (L / S) |
  |---|---|---|---|---|---|---|---|
  | 2018 | Q4 selloff | +$2,268 | +$2,244 | $7,192 / $7,189 | 31.5% / 31.2% | 11.3% / 11.2% | −$1,316 / −$1,316 |
  | 2019 | up | +$929 | +$1,170 | $7,265 / $7,205 | 12.8% / 16.2% | 4.6% / 5.8% | −$964 / −$938 |
  | 2020 | crash, rebound | +$514 | +$730 | $9,510 / $9,478 | 5.4% / 7.7% | 2.6% / 3.6% | −$3,192 / −$3,192 |
  | 2021 | up, choppy | +$1,582 | +$1,582 | $10,206 / $10,206 | 15.5% / 15.5% | 7.9% / 7.9% | −$2,659 / −$2,659 |
  | 2022 | bear | +$4,586 | +$7,330 | $11,407 / $11,742 | 40.2% / 62.4% | 22.9% / 36.6% | −$1,752 / −$2,186 |
  | 2024 | strong up | +$8,255 | +$8,255 | $10,368 / $10,368 | 79.6% / 79.6% | 41.3% / 41.3% | −$1,237 / −$1,237 |
  | 2025 | down, then up | +$5,069 | +$4,929 | $10,201 / $10,193 | 49.7% / 48.4% | 25.3% / 24.6% | −$2,106 / −$2,166 |
  | 2026 (to Nov 6) | up, late selloff | +$5,950 | +$7,090 | $11,352 / $11,390 | 52.4% / 62.2% | 29.8% / 35.5% | −$2,543 / −$2,543 |
  | **Average / total** | | **+$29,153** | **+$33,330** | $9,688 / $9,721 | **35.9% / 40.4%** | **18.2% / 20.8%** | |

  Peak capital in use reached the full $20k in every year but 2019 ($16k). Both rankings put the same money to work;
  the switched one earns more from better bear-market picks, not larger positions.

  **Total and annualized** (eight years traded, 2023 not run; trades stay $2,000, profits not reinvested):

  | | Long-only | Switched |
  |---|---|---|
  | Total P&L | +$29,153 | **+$33,330** |
  | Total return on a $20k account | +146% ($20k → $49,153) | **+167%** ($20k → $53,330) |
  | Annualized, compounded on $20k | ~11.9% a year | **~13.0% a year** |
  | Average yearly return on $20k (simple) | 18.2% | 20.8% |
  | Average yearly return on capital in use | 35.9% | 40.4% |

  The compounded rate is the one to compare with other investments; it sits below the simple average because a fixed
  yearly profit is a shrinking share of a growing balance. Counting 2023 as a flat year (2018 – Nov 2026) the switched
  rate falls to about 11.7% a year. Growing the trade size with the balance would raise it (the top-3 replay went from
  +171% to +404%; not run for the switched top 5), and 5 bps of extra slippage a trade roughly halves the result.

## Finding 45 — Trading the 2026 signals with deep in-the-money options: P&L, spread cost, leverage and account risk

**Question.** Would buying in-the-money calls (puts for the drive short) in place of the stock improve the 2026 result
of the monthly process (switched ranking, fixed setups + gated drive short, capped at 10 open, $2,000 a trade:
+$7,090 in stock)? Each trade became one option position of **$2,000 of premium**, same entry and exit times, on the
listed strike nearest **5% (then 10%) in the money** with the nearest Friday expiry 7–13 days out.

**Method.** Alpaca sells no historical option quotes (only 1-min bars and trades, and the latest quote), so bid/ask
could not be replayed. The option at each fill was priced as **intrinsic at the stock's actual raw price + time value
read from the contract's real prints**: the median of (print VWAP − intrinsic at that minute's stock VWAP) over prints
within 30 minutes of the fill (widened to 90, then 240). This carries the real implied volatility, the post-open IV
drop and real decay. Fill times: drive long 09:35 → 16:00 or the stop bar; pullback at its signal bar's close;
overnight 16:00 → next 09:30; drive short 09:35 → 16:00 (its re-entry legs approximate). Spread is charged on top as a
round-trip % of the premium: prints are not mids, so "at prints" is the no-spread case.
- **Coverage:** 1,266 of 1,641 trades (5% ITM) and 973 (10% ITM) had prints near both fills. The unpriced trades were
  mostly the big trend days and held **+$7,077 of the +$7,090** stock profit, so they were filled in, not dropped:
  entry time value from the ticker's median (time value / stock price), exit time value from how it changed on priced
  trades of the same setup and stock-move bucket (e.g. drive long kept 0.89× on 0–2% gains, 0.60× on 5%+ gains).
- A first Black-Scholes pass (IV = 21-day realized × 1.1) was close on drive long but **overstated overnight decay**
  (−$41k vs +$4k from prints); the print-based numbers below replace it.

**What the contracts look like.** These stocks run ~100% implied volatility, so "5% ITM" is not deep:

| | 5% ITM | 10% ITM |
|---|---|---|
| Time value, share of the premium | 43% | **19%** |
| Stock controlled per $ of premium | 11.4× | 8.1× (middle half 7.6–9.0×) |
| **Effective leverage** (option % move ÷ stock % move, moves > 1%) | 9.0× | **7.2×** (≈ same up and down) |

Effective leverage at 10% ITM ran ~5–7× on the most volatile names (TER, NBIS, IREN, CRDO, RKLB, CRWV, SNDK) and
~8–10× on MSTR, INTC, AMD, SOFI, SHOP, RDDT. $2,000 of premium behaves like ~$14,000 of stock; ten open positions on
a $20k account are ~$140k of stock-equivalent exposure (~$80k on an average day).

**P&L by setup, 2026 (to Nov 6), $2,000 of premium a trade.** "Live" = the options engine's observed spreads
([`option_strategy_optimization.md`](option_strategy_optimization.md)): 5% on AMD, MSTR, CRWV, SHOP, COIN, APP, CVNA;
12% on SNDK, CRDO, FN, RH; 8% on the rest.

| Setup | Trades | Stock | 5% ITM at prints | 5% ITM at 1% | 10% ITM at prints | 10% ITM at 1% | 10% ITM at 2% | 10% ITM at 4% | 10% ITM live |
|---|---|---|---|---|---|---|---|---|---|
| Drive long | 524 | +5,484 | +52,494 | +42,014 | +41,125 | **+30,645** | +20,165 | −795 | −51,375 |
| Drive short + re-entry | 311 | +1,275 | +12,931 | +6,711 | +18,802 | +12,582 | +6,362 | −6,078 | −34,458 |
| Pullback long | 261 | +929 | +13,365 | +8,145 | +8,897 | +3,677 | −1,543 | −11,983 | −36,623 |
| Overnight always | 545 | −598 | +4,051 | −6,849 | +5,768 | −5,132 | −16,032 | −37,832 | −89,512 |
| **Total** | 1,641 | **+7,090** | +82,842 | +50,021 | +74,593 | **+41,773** | +8,953 | −56,688 | **−211,968** |

**Breakeven round-trip spread** (mean option return per trade at prints): 5% ITM — drive long 5.0%, pullback 2.6%,
drive short 2.1%, overnight 0.4%, all 2.5%; 10% ITM — drive long 3.9%, drive short 3.0%, pullback 1.7%, overnight
0.5%, all 2.3%. By liquidity group the drive long's breakeven was 9.9% / 7.8% (5% / 10% ITM) on SNDK and CRDO — whose
live spreads are 8–16% — and about 0 on the liquid names (45 trades, which lost even at prints). At 5% ITM and a 4%
spread the total is −$48,439; at the live spreads −$203,719.

**Month by month at a 1% spread:**

| Month | Stock | 5% ITM | 10% ITM |
|---|---|---|---|
| Jan | +1,785 | +10,944 | +11,507 |
| Feb | −732 | **−16,085** | −2,214 |
| Mar | +495 | +6,394 | +3,073 |
| Apr | +2,989 | +27,345 | +18,631 |
| May | +2,210 | +20,315 | +12,191 |
| Jun | −1,309 | −6,926 | −9,015 |
| Jul | +1,445 | +9,534 | +10,481 |
| Aug | +447 | +4,165 | +4,119 |
| Sep | +549 | +2,664 | +1,851 |
| Oct | −1,621 | −17,453 | −14,100 |
| Nov (to the 6th) | +833 | +9,124 | +5,248 |

**As a $20k account** (trades in entry order, each booked at its exit; an entry is skipped when its premium exceeds
the cash not tied up in open positions; fixed $2k or premium = balance ÷ 10):

| Plan | Spread | 5% ITM: P&L / lowest balance / worst drawdown / skipped | 10% ITM: P&L / lowest / worst DD / skipped |
|---|---|---|---|
| All setups, fixed $2k | 1% | +$41,488 / **$4,645** (Mar 19) / −$32,651 / **70** | **+$41,772 / $19,474 / −$17,919 / 0** |
| All setups, balance ÷ 10 | 1% | +$35,355 / $6,221 / −$90,683 / 3 | +$48,744 / $16,542 / −$86,366 / 7 |
| Drive long only, fixed $2k | 1% | +$42,014 / $19,820 / −$6,746 / 0 | +$30,645 / $19,892 / **−$5,309** / 0 |
| Drive long only, balance ÷ 10 | 1% | +$84,418 / $19,820 / −$30,829 / 0 | +$50,647 / $19,892 / −$17,352 / 0 |
| All setups, fixed $2k | 2% | −$18,204 / $1,796 / −$33,701 / 1,295 | +$7,059 / $11,172 / −$24,833 / 11 |
| Drive long only, fixed $2k | 2% | +$31,534 / $19,800 / −$7,566 / 0 | +$20,165 / $19,872 / −$6,169 / 0 |
| All setups, fixed $2k | 4% | −$18,003 / $1,997 / −$29,900 / 1,386 | −$18,415 / $1,585 / −$26,680 / 917 |
| Drive long only, fixed $2k | 4% | +$10,574 / $19,164 / −$12,828 / 0 | −$795 / $17,580 / −$14,178 / 0 |

For comparison the stock version's worst drawdown was −$2,543.

**Takeaways.**
- **The spread decides it.** The signals' edge is ~0.3% of the stock price per trade; ×7–9 leverage that is only
  ~2.3–2.5% of the premium, while the engine's live round trips cost 5–12%. At live spreads every setup loses, at
  either strike.
- **At a tight spread (1–2%) options multiply the result** (+$42–50k vs +$7k at 1%), but the risk scales the same way:
  worst drawdowns of $5–33k on a $20k account against $2.5k in stock, and monthly swings of −$17k to +$27k.
- **5% ITM ran out of money.** All setups at fixed $2k fell from ~$37k to $4,645 by Mar 19 2026 and skipped 70 trades
  for lack of cash; a bad January instead of a good one could have emptied it. **10% ITM never did** (lowest $19,474):
  less than half the time value means losers lose less (Feb −$2.2k vs −$16.1k) for ~30% less leverage. The same
  dollar spread is also a smaller share of the larger premium, but deeper strikes print less, so their dollar spread
  may be wider.
- **The overnight should stay in stock**: it loses in options from about a 0.5% spread. The pullback and drive short
  need 1.7–3.0%. **The drive long is the only candidate**, and at 10% ITM it needs about 2% round trip or less
  (+$20k at 2%, −$0.8k at 4%).
- **Limits:** prints are not quotes; 23% (5% ITM) / 41% (10% ITM) of trades used the time-value fill-in, including
  most of the big winners; drive short timing is approximate; the chosen strikes trade thinly (median ~10–30
  contracts a day on SNDK, CRDO, LITE, VRT). One year (2026) only; Alpaca's option history starts Feb 2024.

## Finding 46 — The prod monthly process over 2018–2026 with QQQ out of the trade: monthly P&L, picks and capital in use

**What was run.** The plan prod trades: each month `ticker_screen`'s top 5 with the **switched** ranking (drive short
counted only while QQQ is below its 200-day MA, Finding 44), **fixed setups** (drive long, pullback long, overnight
always behind the overnight trend filter) plus the **drive short + re-entry behind `qqq-ma50-down10`**, no overnight
short, **QQQ not traded** (gate and trend benchmark only). $2,000 a trade, capped at 10 open, 5 bps, no extra
slippage. Each year Jan – Dec; 2026 to Nov 6 (the setup report cache ended there; rerun to Nov 11 in the note below). 2023, never
run in Findings 43–44, is included.

**Year by year.** Return on capital in use = the year's P&L over the average of each trading day's most money open
at once (overnight holds included); return on $20k = the account the 10-position cap can need on a busy day.

| Year | Market | P&L | Months + / − | Avg capital in use | Peak | Return on capital in use | Return on $20k | Status |
|---|---|---|---|---|---|---|---|---|
| 2018 | Q4 selloff | +$1,988 | 7 / 5 | $6,836 | $18,000 | 29.1% | 9.9% | out of sample |
| 2019 | up | +$1,271 | 8 / 3 (May: no picks) | $7,130 | $14,000 | 17.8% | 6.4% | out of sample |
| 2020 | crash, rebound | +$800 | 7 / 5 | $9,289 | $20,000 | 8.6% | 4.0% | in sample (gates) |
| 2021 | up, choppy | +$1,642 | 6 / 6 | $10,063 | $20,000 | 16.3% | 8.2% | out of sample |
| 2022 | bear | +$7,200 | 7 / 5 | $10,917 | $20,000 | 66.0% | 36.0% | in sample (gates) |
| 2023 | up | +$1,757 | 7 / 5 | $10,065 | $20,000 | 17.5% | 8.8% | in sample (screen) |
| 2024 | strong up | +$8,322 | 10 / 2 | $10,128 | $20,000 | 82.2% | 41.6% | out of sample |
| 2025 | down, then up | +$4,870 | 7 / 5 | $9,936 | $20,000 | 49.0% | 24.4% | in sample (screen, gates) |
| 2026 (to Nov 6) | up, late selloff | +$6,979 | 8 / 3 | $10,995 | $20,000 | 63.5% | 34.9% | in sample (all) |
| **Nine years** | | **+$34,829** | 67 / 39 | **$9,484** | | **38.9% / yr** | **19.4% / yr** | |

Every year made money. Out of sample (2018, 2019, 2021, 2024): 36.4% a year on capital in use, 16.5% on $20k.
The years split in two: **4–10% on $20k** when few large stocks moved 4%+ a day (2018–2021, 2023; only 16 and 25
stocks passed the screen in any month of 2018 and 2019, so months often had 1–4 picks and capital sat idle), and
**24–42%** when many did (2022, 2024–2026). From 2020 on every year reached the $20k peak at least once, so the
full account must be available although about half of it is idle on an average day.

**Month by month ($, capped + costs).**

| Year | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2018 | −94 | +63 | +142 | +644 | +302 | −111 | +68 | −209 | −2 | +1,190 | +291 | −296 |
| 2019 | +548 | −262 | +313 | +456 | 0 | +127 | +103 | −151 | −396 | +24 | +60 | +451 |
| 2020 | +722 | −46 | −1,643 | +845 | +678 | +1,100 | +328 | +1,669 | **−2,060** | +326 | −610 | −508 |
| 2021 | +1,596 | −577 | −251 | −636 | +1,131 | +334 | −79 | +206 | +219 | +320 | −215 | −407 |
| 2022 | +198 | +1,640 | +1,969 | −493 | +1,739 | +2,048 | +1,524 | −802 | −565 | −8 | +116 | −165 |
| 2023 | −70 | −512 | +185 | +22 | +262 | +1,196 | −273 | −119 | −1,047 | +438 | +761 | +913 |
| 2024 | −219 | +2,795 | +1,084 | −756 | +874 | +153 | +96 | +564 | +129 | +715 | +1,692 | +1,196 |
| 2025 | −860 | +42 | −494 | +1,653 | +439 | −313 | +848 | −154 | +1,329 | +2,105 | −119 | +397 |
| 2026 | +1,807 | −719 | +456 | **+2,989** | +2,210 | −1,310 | +1,498 | +479 | +566 | −1,621 | +622 (to 6th) | |

(Month cells are rounded per ticker and can differ from the yearly P&L by a few dollars.)

- **Losing months cluster in sharp selloffs and in chop after a run:** Mar and Sep 2020 (−$3,703 together), Feb–Apr
  2021 (−$1,464 after the January meme run), Aug–Oct 2022 (bear-market rallies), Sep 2023, Jun and Oct 2026.
- **The year is made by a few months:** Feb 2024 (crypto: MARA, ARM, SMCI, COIN), Feb–Jul 2022 (the gated drive
  short while most picks fell 10–40%; in Jun 2022 every pick but one fell 18–39% and all five made money), Sep–Oct
  2025 (CRWV, CRCL, QBTS, IONQ), Apr–May 2026 (INTC, CRDO, ALAB, NBIS).
- **The stock's move over the month does not tell the strategy's result:** Jun 2026 every pick rose 13–47% and four
  lost; Jul 2026 SNDK −42% and NBIS −21% made +$475 and +$965; Dec 2024 MSTR −26% made +$706; Jun 2025 HOOD +42%
  lost $55.
- **The picks follow the market's theme of the moment:** crypto (2021 Q2, 2024, early 2025), vaccine names
  2020–21 (MRNA, BNTX, NVAX), 2022 beaten-down growth (SHOP in 11 of 12 months, ~+$3,000), power and AI hardware
  2024–25 (CEG, VST, GEV, VRT), quantum and new listings late 2025, memory and optics 2026 (SNDK, CRDO, ALAB, LITE).

**Taking QQQ out of the trade changed each year by −$256 to +$101.** With QQQ's drive short put back, today's code
reproduces Finding 44's switched row exactly (2020 +730, 2021 +1,582, 2022 +7,330, 2024 +8,255, 2025 +4,929). The
change is more than QQQ's own trades: under the 10-position cap a QQQ short took a slot a pick's trade would otherwise
get, and dropping it let 17–96 more pick trades in a year.

| Year | Finding 44 (QQQ traded) | QQQ not traded | Change | QQQ's own drive short (capped) |
|---|---|---|---|---|
| 2018 | +2,244 | +1,988 | −256 | |
| 2019 | +1,170 | +1,271 | +101 | |
| 2020 | +730 | +800 | +70 | 26 trades, −$103 |
| 2021 | +1,582 | +1,642 | +60 | 24 trades, +$7 |
| 2022 | +7,330 | +7,200 | −130 | 126 trades, −$165 |
| 2024 | +8,255 | +8,322 | +67 | 33 trades, −$28 |
| 2025 | +4,929 | +4,870 | −59 | 39 trades, −$40 |
| 2026 | +7,090 | +6,979 | −111 | |
| Eight years | +$33,330 | +$33,072 | −$258 | |

So the decision to stop trading QQQ is neutral (−0.8% over eight years); it removes a trade that never earned its
slot.

**Charts.** `analysis_scripts/monthly_picks_charts.py` writes one PDF a year (`charts/top5_picks_<year>.pdf`, not
committed): a page per monthly checkpoint, the five picks as daily candles with MA 8/20/50/200, 90 sessions before
and 10 after, the held month shaded, each title with the stock's % move over the month and the strategy's $ on it.

**Cache note.** Until commit f5bfcb3, `monthly_process_walk_forward`'s setup report and short-leg caches were keyed by
ticker only, so moving `--end` later reused trades that stopped at the first run's end: the 2026 figures above stop at
Nov 6 although run to Nov 11. The caches are now kept per window (`<year>/<setup_report|short_legs>/<start>_<end>/`).
Rerun to Nov 11 with the fixed cache, **2026 is +$6,659** (Nov 9–11 lost ~$320; November +$302); the sections below
use that figure, nine years +$34,509.

### Without the overnight long

The same plan with `--fixed-setups "drive long" "pullback long"`. Overnight holds exit at the 09:30 bar and intraday
trades enter at 09:30 or later and exit by the 15:55 bar, so under the 10-position cap the two never compete for a slot:
dropping the overnight long removes exactly its own P&L.

| Year | With overnight | Overnight long alone | Without | Return on $20k (with → without) |
|---|---|---|---|---|
| 2018 | +$1,988 | −$143 | +$2,131 | 9.9% → 10.7% |
| 2019 | +$1,271 | **+$1,455** | **−$184** | 6.4% → −0.9% |
| 2020 | +$800 | **+$3,265** | **−$2,465** | 4.0% → −12.3% |
| 2021 | +$1,642 | +$519 | +$1,123 | 8.2% → 5.6% |
| 2022 | +$7,200 | −$268 | +$7,468 | 36.0% → 37.3% |
| 2023 | +$1,757 | −$824 | +$2,580 | 8.8% → 12.9% |
| 2024 | +$8,322 | **+$7,670** | +$652 | 41.6% → 3.3% |
| 2025 | +$4,870 | **+$4,144** | +$727 | 24.4% → 3.6% |
| 2026 (to Nov 11) | +$6,659 | −$598 | +$7,257 | 33.3% → 36.3% |
| **Nine years** | **+$34,509** | **+$15,220** | **+$19,289** | 19.2% → 10.7% a year |

- **The overnight long is the up-market engine:** 92% of 2024's profit and 85% of 2025's; without it those years make
  about 3%. It also keeps the calm years positive (2019 and 2020 lose without it).
- **Its losing years are small:** −$1,833 over 2018, 2022, 2023 and 2026 against +$17,053 in the other five; the trend
  filter kept it out of most of 2022.
- **The intraday setups carry the volatile years:** the drive short 2018 and 2022, drive long 2026. Keep the overnight
  long; dropping it gives up ~$15k over nine years to avoid ~$1.8k of losses.

### Three ways to measure the capital in use

The "capital in use" above (A) is each trading day's busiest moment (most trades open at once × $2,000, overnight holds
counted on the afternoon bought and the morning sold), averaged over the days with a trade open. Two alternatives:
**B** the same daily figure averaged over every session of the year (idle days as 0), and **C** time-weighted: the
money open averaged over every minute of regular hours (09:30–16:00), overnight holds counting only their market
minutes. The P&L in each return is the capped + costs P&L (trades taken under the 10-position cap, 5 bps).

| Year | P&L | A | B | C | Return on A | on B | on C | on $20k |
|---|---|---|---|---|---|---|---|---|
| 2018 | +$1,988 | $6,836 | $6,645 | $3,326 | 29.1% | 29.9% | 59.8% | 9.9% |
| 2019 | +$1,271 | $7,130 | $6,476 | $2,434 | 17.8% | 19.6% | 52.2% | 6.4% |
| 2020 | +$800 | $9,289 | $9,249 | $3,527 | 8.6% | 8.7% | 22.7% | 4.0% |
| 2021 | +$1,642 | $10,063 | $10,024 | $4,025 | 16.3% | 16.4% | 40.8% | 8.2% |
| 2022 | +$7,200 | $10,917 | $10,438 | $7,014 | 66.0% | 69.0% | 102.7% | 36.0% |
| 2023 | +$1,757 | $10,065 | $9,944 | $4,223 | 17.5% | 17.7% | 41.6% | 8.8% |
| 2024 | +$8,322 | $10,128 | $10,048 | $4,048 | 82.2% | 82.8% | 205.6% | 41.6% |
| 2025 | +$4,870 | $9,936 | $9,856 | $4,054 | 49.0% | 49.4% | 120.1% | 24.4% |
| 2026 (to Nov 11) | +$6,659 | $11,046 | $10,995 | $5,954 | 60.3% | 60.6% | 111.8% | 33.3% |
| **Average** | +$3,834 / yr | **$9,490** | **$9,297** | **$4,289** | **40.4%** | **41.2%** | **89.4%** | **19.2%** |

Without the overnight long: A $7,399, B $7,002, C $4,227; returns 29.0% / 30.6% / 50.7% / 10.7% on $20k.

- **Idle days barely matter:** 230–253 of ~251 sessions had a trade open (only 2018–2019 had a few idle days), so B is
  within 1–10% of A.
- **The busiest moment overstates the money at work about 2×:** time-weighted, about $4.3k (a fifth of the account) is
  open during market hours; pullbacks and stopped-out drive longs are short, and the day's peak is brief.
- **C makes the overnight long look free** (its money is open outside market hours), while A charges it its afternoon
  peak; neither shows the cash committed overnight.
- **The account still needs $20k:** every year from 2020 reached the $20k peak. C suggests room for a larger size or more
  slots on the same money, but busy days would run short of cash; that needs the cap replayed at the larger size first.
  For planning, use the return on $20k: **19% a year with the overnight long, 11% without**.

## Finding 47 — 2026 to Nov 20 against QQQ, margin leverage (3× intraday / 2× overnight) over 2018–2026 from every start date, and the live fill cost

**Question.** How has the prod plan of Finding 46 done in 2026 day by day and against QQQ, what would stock-margin
leverage do to its P&L and drawdown (including starting right before the worst losing streak), and does the live
stock engine's fill cost support the backtest's 5 bps?

**What was run.** The prod plan as in Finding 46 (switched ranking, top 5, fixed setups drive long + pullback long +
overnight always behind the trend filter, drive short + re-entry behind `qqq-ma50-down10`, $2,000 a trade, capped at
10 open, 5 bps), 2018–2025 to Dec 31 and 2026 to Nov 20, one row per session. QQQ = $20,000 bought at the previous
year's last close and held. Capital in use = each day's most trades open at once × trade size, an overnight hold
counted on the day bought (slightly below Finding 46's A, which also counts it the morning sold).

### 2026 to Nov 20 against QQQ

| Month | Picks | P&L | Cumulative | QQQ |
|---|---|---|---|---|
| Jan | QBTS, SNDK, IREN, AMD, ASTS | +$1,807 | +$1,807 | +1.2% |
| Feb | SNDK, INTC, LITE, IREN, BE | −$718 | +$1,089 | −2.3% |
| Mar | INTC, LITE, ASTS, SNDK, QBTS | +$457 | +$1,546 | −5.0% |
| Apr | INTC, SNDK, CRDO, DELL, ALAB | +$2,989 | +$4,535 | +15.7% |
| May | CRDO, NBIS, ALAB, TER, OKLO | +$2,210 | +$6,745 | +10.6% |
| Jun | NBIS, CRDO, ALAB, SNDK, RKLB | −$1,309 | +$5,436 | −0.3% |
| Jul | SNDK, ALAB, MRVL, NBIS, CRDO | +$1,498 | +$6,934 | −6.6% |
| Aug | MRVL, MU, SNDK, NOW, NBIS | +$478 | +$7,412 | +4.2% |
| Sep | SNDK, INTU, PANW, MRVL, SHOP | +$566 | +$7,978 | +3.2% |
| Oct | SNDK, MSTR, CRWV, SOFI, VRT | −$1,621 | +$6,357 | −6.7% |
| Nov (to 20th) | MSTR, SNDK, CRCL, RDDT, SPCX | +$156 | **+$6,513** | −11.9% |

- **+$6,513 (+32.6% on $20k) against QQQ held −$191 (−0.95%)**; 1,675 trades, 8 of 11 months up, 27 of 47 weeks and
  117 of 223 traded days up, best / worst day +$808 / −$918. Average capital in use $11,139 (+58.5% on it).
- Worst drawdown −$2,529, bottoming Mar 18 (Feb–Mar). The year's high was +$8,296 on Oct 5; October and November
  gave back ~$1,800.
- **The shorts hedge the falls:** July +$1,498 against QQQ −6.6% (drive short +$889), November +$156 against −11.9%
  (drive short +$974, drive long −$442, pullback −$376); on QQQ's −6.5% and −5.7% days (Nov 5, Nov 20) the plan made
  +$717 and +$88 while $20k of QQQ lost $1,301 and $1,059.
- **The losing months are overnight gap-downs before the trend filter turns off:** June (overnight −$1,394) and
  October (−$1,257, all of it Oct 1–14; the filter waits for QQQ to be down over 10 sessions). No overnight long ran
  in November.

### Margin leverage: 3× intraday, 2× overnight

Each day's intraday P&L × 3 ($6,000 a trade) plus its overnight P&L × 2 ($4,000 a trade), on a $20,000 account, not
compounded (2× is the Reg T overnight limit; 4× is the day-trading limit). The +5 bps column charges 5 bps more per
trade at $6,000 (slightly overstated for overnight trades).

| Year | 1× P&L | **3×/2× P&L** | Worst drawdown | Worst start | Lowest equity from it | P&L from it to year end | Starts ending the year down | 3×/2× at +5 bps |
|---|---|---|---|---|---|---|---|---|
| 2018 | +$1,988 | +$6,108 | −$3,738 | Oct 31 | $16,262 | −$298 | 23 / 251 | +$2,658 |
| 2019 | +$1,271 | +$2,358 | −$2,723 | Jul 10 | $17,277 | −$670 | 61 / 252 | −$1,338 |
| 2020 | +$800 | **−$864** | **−$8,443** | **Aug 28** | **$11,557** | −$7,928 | 195 / 253 | **−$6,279** |
| 2021 | +$1,642 | +$4,406 | −$6,958 | Feb 11 | $13,042 | −$1,351 | 94 / 252 | −$1,369 |
| 2022 | +$7,200 | +$21,867 | −$6,483 | Aug 4 | $13,517 | −$5,847 | 110 / 251 | +$17,394 |
| 2023 | +$1,756 | +$6,093 | −$4,692 | Jul 19 | $15,308 | +$1,517 | 3 / 250 | +$495 |
| 2024 | +$8,322 | +$17,295 | −$3,217 | Mar 13 | $16,783 | +$8,391 | 3 / 252 | +$11,604 |
| 2025 | +$4,870 | +$10,467 | −$5,605 | Jan 6 | $14,395 | +$8,805 | 7 / 250 | +$5,289 |
| 2026 (to Nov 20) | +$6,513 | +$20,136 | −$5,590 | Feb 3 | $14,410 | +$14,080 | 64 / 224 | +$15,111 |
| **2018–2026** | **+$34,362** | **+$87,867** | **−$9,129** | **Aug 28, 2020** | **$10,871** (May 10, 2021) | +$72,337 to now | | **+$43,566** |

- **Overall:** 8.87 years, 14,767 trades. 1×: 19.4% a year on $20k, **41.7% a year on the $9,294 of average capital
  in use**, net edge **11.6 bps a trade** after the 5 bps. 3×/2×: **49.5% a year on $20k** (24.6% at +5 bps), about
  35.5% on the ~$27.9k of stock it puts to work: leverage raises the return on the account, not on the money at work
  (the overnight long, the best per dollar, is levered only 2×). The overnight long made $15,219 of the 1× $34,362.
- **Continuous from each January to Nov 20, 2026:** from 2018 +$87.9k (lowest equity $19,306), 2019 +$81.8k, 2020
  +$79.4k (lowest $16,023), 2021 +$80.3k, 2022 +$75.9k, 2023 +$54.0k, 2024 +$47.9k, 2025 +$30.6k (lowest $16,057).
- **The account never blows out, but the worst start is deep:** from Aug 28, 2020 it falls to **$10,871 (−46%) on May
  10, 2021** and recovers to +$72k; at +5 bps the same start reaches **$6,842 (−66%)**. At ~$10.9k ten intraday slots
  are $60k (5.5×), past the 4× day-trading limit, so a broker would refuse trades there; the real path would lose less
  and recover more slowly.
- **2020 is the weak year at this leverage:** at 1× it was carried by the overnight long (+$3,265), which is levered
  only 2× while the losing intraday setups are levered 3×. **Cost decides it:** at +5 bps, 2019, 2020 and 2021 lose,
  and each 5 bps costs ~$4,800 a year at this size.
- **2026 by start month** (P&L to Nov 20): Jan +$20,136, Feb +$15,300, Mar +$17,024, Apr +$14,416, May +$6,657, Jun
  +$911, Jul +$3,444, Aug −$700, Sep −$1,616, Oct −$3,140 (Oct 5, the high: −$3,730), Nov +$467; lowest equity of any
  2026 start $14,410 (Feb 3), worst drawdown −$4,500 to −$5,600 from any start.
- **Linear leverage (5× everything)** for comparison, 2026: +$32,563 but a −$12,645 (−63%) drawdown; the account
  stayed above $19.1k only because January's gains came first; started on Feb 2 the same drawdown leaves ~$7,400.
  5× is not available on stock margin (2× overnight, 4× intraday); for options see Finding 45.
- **Account rules:** brokers set 30–100% maintenance on names like MSTR, small caps and crypto-linked stocks, which
  cuts the buying power below 4× / 2×, and the drive short needs shares to borrow.

### The live stock engine's fill cost (Nov 16–25, 2026)

Alpaca FILL activities of the OR momentum stock engine's account (54 fills over 8 sessions), matched by order id to
the bid / ask the engine logged when placing each order (`STOCK FILL_ESC`); about $15k an order. Cost = fill against
the quote mid (buys above it, sells below it are costs), dollar-weighted.

| | Orders | Cost vs mid | Half the spread at placement |
|---|---|---|---|
| Entries | 18 | 0.3 bps | 9.1 bps |
| Exits | 13 | 4.2 bps | 6.3 bps |
| Limit at the mid, filled (step 1) | 24 | 0.2 bps | 8.0 bps |
| Crossed the spread (step 2) | 7 | 8.8 bps | 9.2 bps |
| **Round trip** | | **≈ 4.5 bps** (+ ~0.3 bps fees on sells) | |

- **Supports 5 bps as the base case** for limit fills on liquid stocks at $15k or less: 24 of 31 orders filled at the
  mid. Fill vs the signal bar's close ranged −88 to +158 bps (median +3): the price path in the second or so before
  the order, not a cost.
- **A lower bound for the wave plan:** these entries came at 09:46 or later and the exits were mostly calm limit
  closes. The wave plan enters on the 09:35 close (widest spreads; CLS's half spread was 25–36 bps even at 09:46) and
  its drive long / drive short stop-outs fill near market in fast moves; unfilled mid orders (often the winners) are not
  in the sample, and 23 manual covers could not be priced. Treat **+5 bps as the realistic stress case** for the
  leveraged plan until the wave strategy engine trades real fills (it runs mock fills).

**Takeaway.** Unlevered the plan beat QQQ by ~$6.7k in 2026 with the shorts hedging its falls. 3× intraday / 2×
overnight is the most stock margin allows and roughly 2.5× the nine-year P&L, but its worst start leaves the account
46% down for nine months and 5 bps of extra cost turns three of nine years negative. Measure the wave plan's own
fills first, and keep 1–2× until they confirm ~5 bps.

## Finding 48 — Re-entries in the prod plan (2018–2026): dropping the drive short's re-entry, adding one to drive long

**Question.** The drive short + re-entry took a big loss on Nov 25, 2026 (the re-entry has no stop). Over the nine
years, does the prod plan do better without the drive short's re-entry, and would a re-entry after a drive long
stop-out (the monitor's opt-in `--drive-reentry`, off in prod) help?

**What was run.** The prod plan as in Findings 46–47 (switched ranking, top 5, fixed setups, gated drive short,
$2,000 a trade, capped at 10 open, 5 bps), 2018–2025 to Dec 31 and 2026 to Nov 25. The same picks and days in every
variant; only the re-entry trades change, before the cap (so they also take or free slots for other trades).

- **No short re-entry:** keep each ticker-day's first drive short (the 09:35 close, stop at the first bar's high) and
  drop the re-entry (the first close back below that high before 15:00, no stop, held to the close).
- **Long re-entry:** after a drive long stop-out, one $2,000 re-buy on the first 5-min close back above the stop
  level (the first bar's low) before 15:00, held to the close; **monitor rule** = stop at the low since the stop-out
  (`reenter-stoplevel`, what `--drive-reentry` does), **no stop** = `reenter-stoplevel-nostop`. Added only on the
  ticker-days the plan's drive long was stopped out (all 2,704 matched the setup report's stop-outs).

3×/2× = intraday P&L × 3 plus overnight P&L × 2 on a $20,000 account, not compounded (Finding 47). Drawdown = the
largest peak-to-trough fall of the year's cumulative daily P&L.

### Dropping the drive short's re-entry

| Year | 1× with re-entry | 1× without | Change | Drawdown with → without | 3×/2× with → without | 3×/2× drawdown with → without |
|---|---|---|---|---|---|---|
| 2018 | +$1,988 | +$1,926 | −$62 | −$1,316 → −$1,001 | +$6,108 → +$5,920 | −$3,738 → −$2,795 |
| 2019 | +$1,271 | +$1,323 | +$52 | −$854 → −$832 | +$2,358 → +$2,513 | −$2,723 → −$2,612 |
| 2020 | +$800 | +$1,003 | +$203 | −$3,144 → −$2,807 | −$864 → −$257 | −$8,443 → −$7,433 |
| 2021 | +$1,642 | +$1,568 | −$74 | −$2,654 → −$3,127 | +$4,406 → +$4,186 | −$6,958 → −$8,376 |
| 2022 | +$7,200 | +$6,913 | −$287 | −$2,161 → −$2,126 | +$21,867 → +$21,006 | −$6,483 → −$6,378 |
| 2023 | +$1,757 | +$2,477 | +$720 | −$1,949 → −$1,566 | +$6,093 → +$8,254 | −$4,692 → −$3,883 |
| 2024 | +$8,322 | +$8,237 | −$85 | −$1,251 → −$1,890 | +$17,295 → +$17,041 | −$3,217 → −$5,051 |
| 2025 | +$4,870 | +$5,220 | +$350 | −$2,123 → −$1,446 | +$10,467 → +$11,517 | −$5,605 → −$3,672 |
| 2026 (to Nov 25) | +$6,403 | +$6,683 | +$280 | −$2,529 → −$2,690 | +$19,806 → +$20,646 | −$5,590 → −$6,056 |
| **2018–2026** | **+$34,253** | **+$35,350** | **+$1,097** | | **+$87,536 → +$90,826** | |

- **The 605 short re-entries lost about $1,100 net** (the drive short legs made +$7,314 with them, +$8,272 without;
  the rest is slots freed for other trades), about −$1.80 a trade. Without them the plan made more in 5 of 9 years,
  and the 1× drawdown was smaller in 6 of 9 (2023 and 2025 most: at 3×/2× −$4,692 → −$3,883 and −$5,605 → −$3,672).
- **2022 is the year the re-entry paid** (−$287 without it): in a falling market the second short often caught the
  rest of the drop. 2023 lost the most to it (+$720 without).
- **This reverses Finding 37's choice** (re-entry with no stop, 7 of 9 windows, +318 vs +186 with a stop), which used
  fixed down-market tickers and the `qqq-ma50` gate. On the monthly top-5 picks behind `qqq-ma50-down10` the re-entry
  does not pay; the gain from dropping it is small (about $120 a year at 1×), so it is mainly a risk cut: no
  stopless second short on whipsaw days like Nov 25, 2026.

### Adding a drive long re-entry

| Year | Current plan 1× | Monitor rule | No stop | Drawdown current / monitor rule / no stop | 3×/2× current → monitor rule (no stop) |
|---|---|---|---|---|---|
| 2018 | +$1,988 | +$2,369 | +$1,962 | −$1,316 / −$1,056 / −$974 | +$6,108 → +$7,249 (+$6,031) |
| 2019 | +$1,271 | +$1,394 | +$1,442 | −$854 / −$950 / −$891 | +$2,358 → +$2,727 (+$2,870) |
| 2020 | +$800 | +$1,886 | +$1,630 | −$3,144 / −$2,919 / −$2,850 | −$864 → +$2,391 (+$1,626) |
| 2021 | +$1,642 | **−$69** | **−$775** | −$2,654 / −$3,749 / −$4,821 | +$4,406 → −$724 (−$2,843) |
| 2022 | +$7,200 | +$6,792 | +$6,830 | −$2,161 / −$2,841 / −$2,621 | +$21,867 → +$20,643 (+$20,759) |
| 2023 | +$1,757 | +$593 | +$265 | −$1,949 / −$2,733 / −$3,114 | +$6,093 → +$2,601 (+$1,619) |
| 2024 | +$8,322 | +$10,200 | +$8,700 | −$1,251 / −$1,449 / −$2,061 | +$17,295 → +$22,931 (+$18,429) |
| 2025 | +$4,870 | +$5,649 | +$6,348 | −$2,123 / −$2,518 / −$2,075 | +$10,467 → +$12,802 (+$14,901) |
| 2026 (to Nov 25) | +$6,403 | +$5,363 | +$5,172 | −$2,529 / −$3,243 / −$2,930 | +$19,806 → +$16,689 (+$16,114) |
| **2018–2026** | **+$34,253** | **+$34,177 (−$76)** | **+$31,574 (−$2,679)** | | **+$87,536 → +$87,309 (+$79,506)** |

- **2,704 long re-entries netted −$34 with the monitor's stop and −$2,636 without one.** The monitor rule helped in 5
  years and hurt in 4, with large swings (2021 −$1,701, 2024 +$1,879); it deepened the 1× drawdown in 7 of 9 years
  and turned 2021 negative (3×/2× drawdown −$6,958 → −$10,909).
- Consistent with Finding 28 (every re-entry rule lost on 2020–22; not adopted) and the mixed single-ticker results
  of Findings 35–36: retaking the stop level often tops out again.

**Takeaway.** Re-entries after a stop-out don't pay in the prod plan on either side. Drop the drive short's re-entry
(+$1.1k over nine years, smaller drawdown in 6 of 9, no stopless second short) and keep `--drive-reentry` off.

## Finding 49 — Filling the free slots with the opening drives (2018–2026): 2× drive long behind a picks-21 gate

**Question.** On most mornings fewer than 10 trades are open, so part of the $20k sits idle. Does putting the free
slots into that morning's opening drives raise the P&L, and can a gate known before the open keep the extra size
out of the years the drives lose (2019–2021)?

**What was run.** The prod plan without the drive short's re-entry (Finding 48, recommendation 42): switched ranking,
top 5, fixed setups, gated drive short, $2,000 a slot, 10 slots, 5 bps, 2018–2025 to Dec 31 and 2026 to Nov 25, the
same picks and trades in every variant. A sized-up trade holds 2 or 3 slots and its dollars (and its 5 bps) scale
with them; trades enter in entry-time order with whatever slots are free up to their size and are skipped below one
slot (with every trade at one slot this keeps exactly the plan's own cap). Drawdown = the year's largest
peak-to-trough fall of cumulative daily P&L; 3×/2× as in Finding 47; % = of $20,000, not compounded.

### Every opening drive into the free slots

The drive long and the gated drive short at the open split the free slots, at most 2× / 3× each or with no limit:

| 1× | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | **Total** | Worst drawdown |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Current plan | +1,926 | +1,323 | +1,003 | +1,568 | +6,913 | +2,477 | +8,237 | +5,220 | +6,683 | **+35,350** | −3,127 |
| Up to 2× | +3,928 | +1,131 | −331 | +370 | +11,887 | +4,955 | +8,949 | +6,951 | +12,532 | **+50,372** | −5,335 |
| Up to 3× | +4,555 | +483 | −800 | +110 | +10,799 | +5,611 | +8,605 | +6,431 | +14,434 | +50,228 | −6,429 |
| No limit | +5,164 | −1,913 | −2,861 | −3,901 | +11,058 | +6,768 | +8,591 | +841 | +15,148 | +38,895 | −10,064 |

- **"Up to 2×" is simply every drive at 2×:** there are never more than 5 opening drives, so the slots always fit
  them (average size exactly 2.00). The drives' P&L doubles (+$17.2k → about +$34.4k) and the gain is that less the
  later trades they crowd out. It is leverage on the drive leg: the drives lost in 2019, 2020 and 2021, so those
  years fall below the current plan (2020 negative), and P&L per $ of worst drawdown drops from 11.3 to 9.4.
- 3× adds nothing over 2× and no limit loses four years: one or two names take the whole account.
- A first run with the short re-entry still in overstated the gain (+$57.0k): `short_times` stamps the re-entry at
  09:30 too, so it was counted as an opening drive and sized up.

### Only the drive long, and only behind a gate

The drive short stays at one slot; a drive long takes 2 slots on day d only when its gate is on (all counts over
the sessions before d):

| Gate | Doubles the drive long when… |
|---|---|
| picks N | this month's 5 picks' drive long net % (setup report trades, exit at the close) summed over the last N sessions > 0 |
| ticker N | the ticker's own drive long net % over the last N sessions > 0 |
| plan N | the plan's realized opening-drive dollars (1×) over the last N sessions > 0 |
| qqq trend | the overnight trend filter's flag (QQQ above its 200-day MA and up over 10 sessions) |

| 1× | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | **Total** | Worst drawdown | P&L / worst DD | Years below current |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Current plan | +1,926 | +1,323 | +1,003 | +1,568 | +6,913 | +2,477 | +8,237 | +5,220 | +6,683 | **+35,350** | −3,127 | 11.3 | – |
| 2× drive long, always | +2,156 | +765 | +570 | +304 | +7,608 | +4,401 | +10,024 | +5,711 | +11,462 | +43,001 | −5,088 | 8.5 | 3 |
| picks 5 | +1,293 | +936 | +1,603 | +1,308 | +7,392 | +2,872 | +7,272 | +3,669 | +8,613 | +34,958 | −3,774 | 9.3 | 5 |
| picks 10 | +1,424 | +638 | +1,087 | +812 | +5,949 | +3,467 | +7,885 | +4,218 | +8,438 | +33,918 | −3,742 | 9.1 | 6 |
| picks 15 | +1,536 | +591 | +1,390 | +1,090 | +7,694 | +3,965 | +8,537 | +4,511 | +10,733 | +40,047 | −3,625 | 11.0 | 4 |
| **picks 21** | +2,716 | +650 | **+1,452** | **+1,830** | +7,237 | +3,700 | +8,959 | +4,907 | +11,259 | **+42,710** | **−3,727** | **11.5** | **2** |
| picks 30 | +2,334 | +1,048 | +1,879 | −18 | +6,632 | +3,747 | +9,173 | +4,133 | +11,485 | +40,413 | −4,205 | 9.6 | 4 |
| picks 42 | +2,219 | +562 | +1,356 | +383 | +6,721 | +3,727 | +9,132 | +4,312 | +11,864 | +40,276 | −4,486 | 9.0 | 4 |
| picks 63 | +1,592 | +1,038 | +932 | +362 | +7,034 | +3,730 | +10,024 | +4,679 | +11,462 | +40,853 | −5,030 | 8.1 | 5 |
| ticker 21 | +1,789 | +985 | +686 | +61 | +7,647 | +3,035 | +8,848 | +4,673 | +10,073 | +37,797 | −4,007 | 9.4 | 5 |
| ticker 63 | +2,096 | +990 | +833 | +645 | +7,324 | +4,062 | +9,989 | +5,528 | +11,231 | +42,698 | −4,660 | 9.2 | 3 |
| plan 21 | +2,166 | +1,169 | +1,790 | +1,789 | +7,354 | +3,411 | +7,683 | +3,953 | +9,439 | +38,754 | −3,745 | 10.3 | 3 |
| plan 63 | +2,231 | +980 | +1,350 | +549 | +8,128 | +3,978 | +9,016 | +4,808 | +11,527 | +42,567 | −4,195 | 10.1 | 3 |
| qqq trend | +1,363 | +1,166 | +1,887 | −19 | +6,414 | +4,951 | +9,170 | +6,441 | +9,190 | +40,563 | −3,884 | 10.4 | 4 |

- **Doubling only the drive long is safer than doubling every drive** (2026: +$11,462 with a −$2,570 drawdown, less
  than the current plan's −$2,690, against −$3,228 with the shorts doubled too), but ungated it still loses to the
  current plan in 2019–2021 (worst drawdown −$5,088).
- **The picks-21 gate keeps almost all of the doubling and takes out most of its risk:** +$42,710 against +$43,001
  ungated, but the worst drawdown is −$3,727 instead of −$5,088, and 2020 and 2021 come out above the current plan
  (+$1,452 and +$1,830). It doubled 47–58% of the drive longs in the weak years (2018, 2019, 2021) and 68–92% in the
  good ones. Below the current plan only in 2019 (−$673) and 2025 (−$313).
- **Lookback check:** 15–42 sessions all beat the current plan (+$4.7k to +$7.4k); 21 is the top of a ridge, 15
  nearly as good (worst drawdown −$3,625). 5–10 switch too often and lose to the current plan; 30–63 react too slowly
  and stayed on through the 2021 slump. Because 21 was picked as the best of 13 gates on these same years, expect
  about +$5–7k over nine years, not +$7.4k.
- Market-level gates (qqq trend, plan N) protect 2020 best (+$1.8–1.9k) but give back too much in 2024–2026, and
  qqq trend was almost always off in 2022, the drives' second-best year.

### The picks-21 gate, year by year

| Year | Current plan 1× | **Picks 21, 1×** | % of $20k | 1× drawdown | Avg deployed (current → picks 21) | Return on deployed (current → picks 21) | 3×/2× current → picks 21 | 3×/2× drawdown |
|---|---|---|---|---|---|---|---|---|
| 2018 | +$1,926 | +$2,716 | +13.6% | −$1,210 | $6,247 → $7,885 | 30.8% → 34.4% | +$5,920 → +$8,290 | −$3,421 |
| 2019 | +$1,323 | +$650 | +3.3% | −$1,265 | $6,847 → $8,061 | 19.3% → 8.1% | +$2,513 → +$494 | −$3,898 |
| 2020 | +$1,003 | +$1,452 | +7.3% | −$3,727 | $8,838 → $10,838 | 11.3% → 13.4% | −$257 → +$1,091 | −$10,186 |
| 2021 | +$1,568 | +$1,830 | +9.2% | −$3,632 | $9,492 → $11,421 | 16.5% → 16.0% | +$4,186 → +$4,972 | −$10,646 |
| 2022 | +$6,913 | +$7,237 | +36.2% | −$2,902 | $9,558 → $12,783 | 72.3% → 56.6% | +$21,006 → +$21,980 | −$8,705 |
| 2023 | +$2,477 | +$3,700 | +18.5% | −$2,066 | $9,540 → $11,847 | 26.0% → 31.2% | +$8,254 → +$11,923 | −$5,259 |
| 2024 | +$8,237 | +$8,959 | +44.8% | −$1,937 | $9,512 → $11,696 | 86.6% → 76.6% | +$17,041 → +$19,207 | −$5,341 |
| 2025 | +$5,220 | +$4,907 | +24.5% | −$2,048 | $9,373 → $11,920 | 55.7% → 41.2% | +$11,517 → +$10,579 | −$6,170 |
| 2026 (to Nov 25) | +$6,683 | +$11,259 | +56.3% | −$2,389 | $10,133 → $13,195 | 66.0% → 85.3% | +$20,646 → +$34,375 | −$6,071 |
| **2018–2026** | **+$35,350 (19.9%/yr)** | **+$42,710 (24.0%/yr)** | **+213.6%** | worst −$3,727 | **$8,848 → $11,080** | **400% → 386% (44.9 → 43.3%/yr)** | **+$90,826 → +$112,911** | worst −$10,646 |

- **Every year positive at 1×,** +3.3% to +56.3% of $20k; worst drawdown −18.6% of the account (2020) against −15.6%
  for the current plan (2021). 2026 carries $4,576 of the $7,360 gain; 2018–2025 add +$2.8k.
- **It adds size, not edge:** the return on deployed capital is about the same (43% a year against 45%), up in 4
  years and down in 5. The gain comes from ~$2.2k more of the account at work on an average day (still only ~$11k of
  the $20k). Sizing every trade 1.19× gives about the same P&L and drawdown.
- **Not with full margin:** at 3×/2× the worst years fall 51–53% of the account (2020, 2021).

**Checks.** The current-plan rows equal the plan's own `variants(...)["capped + costs"]`; the sizing with every trade
at one slot keeps exactly `cap_positions`' trades. An independent recompute of 2020 (own sizing and gate code)
matched to the dollar: current plan +$1,003, picks 21 +$1,452, 465 of 542 drive longs doubled. The gate sums only
sessions before d over QQQ's session calendar; the setup report starts in late September before each year (2017-09-25
for 2018), enough for N ≤ 63; each drive long is checked against its own month's picks; pullbacks (10:10 or later)
and overnights (15:55) are never doubled; `first_short_only` keeps the original short (replays write it before the
re-entry). Not modelled: margin interest, extra slippage on the $4,000 drives (still 5 bps), and ties at the open go
to tickers in alphabetical order (as in the plan's cap).

**Takeaway.** Free slots are worth filling only with the drive long, at 2×, and only while this month's picks'
drive long has made money over the last 15–21 sessions: about +20% P&L from cash that sits idle today, with no
margin, every year positive, but no better return per dollar at work. If the account is on margin anyway, sizing up
the whole plan is simpler and does as well.

## Finding 50 — Idle cash in QQQ beside the plan (2018–2026): a trend-filtered sleeve, stacking it on the gated 2× drive long, on margin, and against holding QQQ or the Mag 7

**Question.** The plan uses ~$9–11k of the $20k on an average day (Finding 49). Can the idle cash earn more in QQQ:
overnight, held while the trend is up, or bought on intraday dips; and does that stack with Finding 49's
picks-21 gated 2× drive long, with margin, and against simply holding QQQ or the Mag 7?

**What was run.** The prod plan without the drive short's re-entry (Finding 48), 2018–2025 to Dec 31 and 2026 to
Nov 25, plus QQQ trades from its 5-min SIP bars and daily closes. Free cash at a moment = $20,000 less $2,000 per
plan slot open then (entry ≤ t < exit). QQQ costs 1 bp a round trip. QQQ P&L is booked on the entry day (like the
plan's overnight long); drawdown = the year's largest fall of cumulative daily plan + QQQ P&L. For reference, cash in
T-bills at ~2% (2018–19), ~0% (2020–21) and ~4–5% (2023–26) on ~$9–11k idle earns roughly $2–2.5k over the nine
years.

### Three ways to use the idle cash (filter at the previous close)

| Idea | Rule |
|---|---|
| overnight | buy the 15:55 bar's close with all cash free then, sell the next 09:30 open |
| hold $8k | $8,000 held close to close (day and night) while the filter is on |
| dip x% | trend filter on, first 5-min close 09:40–14:00 at least x% below the 09:30 open: buy with free cash (up to $10,000), sell at the 15:55 close or the next open |

Filters: **trend** = the overnight trend filter (QQQ above its 200-day MA and up over 10 sessions), **ma50** = QQQ
above its 50-day MA, **always** = no filter.

| QQQ idea | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | **QQQ total** | Plan + QQQ | Worst combined DD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| *Plan alone* | | | | | | | | | | – | **+$35,350** | **−$3,127** |
| hold $8k, trend | +248 | +1,666 | +2,624 | +924 | −1,048 | +2,148 | +248 | +548 | +225 | **+7,583** | +42,933 | −3,373 |
| hold $8k, ma50 | +597 | +999 | +2,264 | +665 | −820 | +2,543 | +1,131 | +1,358 | +208 | +8,945 | +44,295 | −4,036 |
| hold $8k, always | +131 | +2,672 | +3,627 | +2,033 | −2,800 | +3,572 | +1,904 | +1,686 | +461 | +13,286 | +48,636 | −4,323 |
| overnight, trend | +63 | +1,540 | +1,743 | +599 | −222 | +513 | +1,819 | +1,356 | −459 | **+6,952** | +42,302 | −3,717 |
| overnight, ma50 | −230 | +262 | +3,997 | −40 | −1,472 | −143 | +2,154 | +1,077 | +500 | +6,105 | +41,455 | −3,897 |
| overnight, always | +2,636 | +1,882 | +2,086 | +2,034 | **−5,082** | +872 | +3,461 | +1,045 | +2,530 | +11,464 | +46,814 | **−7,788** |
| dip 1.5%, to close | −14 | +120 | +283 | +308 | −22 | −237 | −34 | +71 | +247 | +722 | +36,072 | −3,093 |
| dip 0.5% / 1%, either exit | | | | | | | | | | −234 to −1,709 | | |

- **The trend filter makes QQQ a good use of idle cash:** held at $8k it adds +$7.6k (positive in 8 of 9 years,
  ~10.6% a year on the $8k against ~2–3% in T-bills) at almost no extra drawdown, and it pays in 2019–2021, the
  years the drives lost (Finding 49). The fixed $8k pushed plan + QQQ past $20k on 19 days.
- **Overnight QQQ with the trend filter** adds nearly as much (+$7.0k) and never overlaps the plan: it uses only
  cash free at 15:55, ~$11.2k on average. Unfiltered it lost −$5.1k in 2022 (combined drawdown −$7.8k).
- **Unfiltered holding** makes the most (+$13.3k) but deepens the drawdown and goes past $20k on 90 days.
- **Intraday dip-buys have no edge:** only the 1.5% dip to the close is barely positive (68 trades, +$722); the
  rest lose. Index dips inside a trend didn't revert by the close or the next open often enough.

### Combined with the picks-21 gated 2× drive long

The filter now decides at 15:55 from the 15:55 price (above the 200-day MA of the 199 previous closes plus that
price, and above the close 10 sessions earlier), removing the previous-close look-ahead of the hold test; QQQ trades
at 15:55 or intraday 5-min closes, 0.5 bp a side. **Sell-down:** when a plan entry would lift plan + QQQ above
$20,000, sell just enough QQQ at that bar's close; buy back to $8,000 at 15:55 if the filter is still on. "Gate" =
Finding 49's picks-21 gate (a drive long at 2 slots when this month's picks' drive long made money over the last 21
sessions).

| Variant | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | **Total** | QQQ part | Worst DD | P&L / worst DD | Days past $20k |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Current plan | 1,926 | 1,323 | 1,003 | 1,568 | 6,913 | 2,477 | 8,237 | 5,220 | 6,683 | **35,350** | – | −3,127 | 11.3 | 0 |
| Gate | 2,716 | 650 | 1,452 | 1,830 | 7,237 | 3,700 | 8,959 | 4,907 | 11,259 | 42,710 | – | −3,727 | 11.5 | 0 |
| Plan + hold $8k | 2,177 | 3,059 | 3,487 | 2,596 | 5,786 | 4,605 | 8,561 | 5,776 | 6,941 | 42,988 | +7,641 | −3,374 | 12.7 | 19 |
| Plan + hold $8k, sell-down | 2,177 | 3,059 | 3,579 | 2,610 | 5,786 | 4,614 | 8,592 | 5,768 | 6,934 | 43,119 | +7,773 | −3,343 | 12.9 | 0 |
| Gate + hold $8k | 2,967 | 2,387 | 3,937 | 2,858 | 6,111 | 5,828 | 9,283 | 5,463 | 11,517 | **50,351** | +7,641 | −3,732 | **13.5** | 234 |
| **Gate + hold $8k, sell-down** | 2,957 | 2,279 | 3,892 | 2,950 | 6,165 | 5,616 | 9,094 | 5,276 | 11,179 | **49,408** | +6,696 | **−3,702** | **13.3** | **0** |
| Plan + overnight | 2,229 | 4,095 | 4,532 | 2,267 | 5,752 | 2,309 | 9,258 | 6,344 | 6,327 | 43,113 | +7,765 | −3,686 | 11.7 | 0 |
| Gate + overnight | 3,019 | 3,422 | 4,981 | 2,529 | 6,077 | 3,532 | 9,980 | 6,032 | 10,903 | **50,475** | +7,765 | −4,112 | 12.3 | 0 |

The filter was on 52%, 62%, 74%, 68%, 2%, 64%, 65%, 56% and 48% of the sessions of 2018–2026.

- **The two stack almost fully:** the gate adds +$7.4k and the QQQ sleeve +$6.7–7.8k. They pay at different times,
  the gate in good drive years (2023, 2026), QQQ in the drives' weak years: with both, 2019 +$2.3k (current plan
  +$1.3k), 2020 +$3.9k (+$1.0k), 2021 +$3.0k (+$1.6k).
- **Gate + hold $8k with sell-down:** +$49,408 (about 28% a year on $20k, against 20%), every year positive (lowest
  2019 +$2,279), worst drawdown −$3,702 (−18.5%), never past $20k: on the 234 days a plan entry needed the room it
  sold part of the sleeve, costing ~$940 over nine years against the fixed sleeve (which needs margin those days).
  P&L per $ of worst drawdown 13.3 against 11.3, the best of every variant tested so far.
- **Gate + overnight QQQ** makes about the same (+$50,475) with the simplest mechanics (one buy at 15:55, one sell
  at the open, never overlapping the plan) but a deeper worst drawdown (−$4,112, 2021).
- **2022 is QQQ's only losing year (−$1.1k):** the filter was on 6 days, each a bounce just before the next leg
  down (Jan 3–4, Feb 2, Feb 9, Mar 29, Apr 4, next days −1.1% to −4.1%); recomputed from daily closes, −$1,121.

### With margin, and a Mag 7 sleeve in place of QQQ

Margin as in Finding 47: the plan's intraday trades at 3× (or 2×) their 1× dollars, the overnight long at 2×; the
sleeve doubled to $16,000 with no sell-down (2× its 1× P&L); 7% a year interest on overnight exposure (overnight
long + sleeve) above $20,000, charged per night (intraday margin costs nothing). The **Mag 7 sleeve** holds AAPL,
MSFT, GOOGL, AMZN, NVDA, META and TSLA equal-weight (rebalanced daily, 1 bp a side) on the same QQQ trend flag;
QQQ rows here are the fixed sleeve (no sell-down). Dollars on a $20,000 account reset each January.

| Variant | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | **Total** | Interest | Worst DD | P&L / worst DD | Lowest equity |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| *Gate + hold $8k, sell-down, 1×* | 2,957 | 2,279 | 3,892 | 2,950 | 6,165 | 5,616 | 9,094 | 5,276 | 11,179 | *49,408* | 0 | −3,702 | 13.3 | – |
| Gate + Mag 7 $8k, 1× | 2,964 | 3,707 | 6,116 | 3,809 | 5,707 | 6,918 | 10,292 | 5,744 | 11,129 | 56,386 | 0 | −4,133 | 13.6 | 18,217 |
| Current plan 3×/2× | 5,920 | 2,513 | −257 | 4,186 | 21,006 | 8,254 | 17,041 | 11,517 | 20,646 | 90,826 | 0 | −8,376 | 10.8 | 15,620 |
| Gate 3×/2× | 8,290 | 494 | 1,091 | 4,972 | 21,980 | 11,923 | 19,207 | 10,579 | 34,375 | 112,911 | 0 | −10,646 | 10.6 | 15,661 |
| Plan + QQQ $16k 3×/2× | 6,202 | 5,583 | 4,028 | 5,574 | 18,745 | 11,871 | 17,074 | 12,067 | 20,761 | 101,905 | 4,203 | −8,743 | 11.7 | 15,126 |
| Gate + QQQ $16k 3×/2× | 8,572 | 3,564 | 5,377 | 6,360 | 19,718 | 15,540 | 19,239 | 11,129 | 34,489 | 123,988 | 4,203 | −10,556 | 11.7 | 15,167 |
| **Gate + QQQ $16k 2×/2×** | 5,713 | 4,370 | 7,190 | 5,048 | 12,213 | 11,016 | 17,950 | 10,365 | 22,632 | **96,497** | 4,203 | **−7,684** | **12.6** | 16,873 |
| Gate + Mag 7 $16k 2×/2× | 5,708 | 7,011 | 11,549 | 6,950 | 11,406 | 13,197 | 19,968 | 10,927 | 21,856 | 108,572 | 4,203 | −8,420 | 12.9 | 16,425 |
| Gate + Mag 7 $16k 3×/2× | 8,566 | 6,205 | 9,735 | 8,262 | 18,911 | 17,720 | 21,257 | 11,690 | 33,714 | 136,060 | 4,203 | −11,155 | 12.2 | 15,917 |

- **The combination works on margin, best at 2× intraday:** gate + QQQ at 3×/2× makes the most of the QQQ rows
  (+$124k) but its worst drawdown (−$10.6k, 2021) is over half the account. At 2×/2× it makes +$96.5k (more than the
  current plan at full 3×/2×, +$90.8k) with a −$7.7k worst drawdown and the best P&L per $ of drawdown on margin.
- **Every year positive with the sleeve:** the plan alone at 3×/2× lost −$257 in 2020; with QQQ it made +$4.0k.
  2022 is the exception for the sleeve (−$2.3k at $16k) but the plan's 2022 carries it.
- **The interest is small:** $4,203 over nine years, charged only on the nights the sleeve and the overnight long
  together pass $20,000.
- **The Mag 7 sleeve adds +$6–12k over QQQ** (most in 2019–2020) at a slightly deeper drawdown, but the basket was
  picked with hindsight: these 7 were not the obvious top 7 in 2018 (TSLA and NVDA were much smaller). Keep QQQ.

### Against holding QQQ or the Mag 7 (no leverage)

QQQ and the Mag 7 held: $20,000 bought at the 2017-12-29 close (the Mag 7 equal-weight then, not rebalanced) and
held to 2026-11-25, split-adjusted, no dividends. The yearly rows below are calendar-year returns. The plans' yearly
rows are each year's P&L on $20,000; **compounded** multiplies them, (1 + r₂₀₁₈) × … × (1 + r₂₀₂₆) − 1, as if the
whole balance were reinvested each January with slots of balance ÷ 10 (e.g. the current plan: 1.096 × 1.066 ×
1.050 × 1.078 × 1.346 × 1.124 × 1.412 × 1.261 × 1.334 = 4.75, $20k → $95.0k); a year's annual rate is
total^(1 / 8.9) − 1 over the 8.9 years. Sum of years = the same yearly returns with the account reset to $20k and
the profit withdrawn each January.

| Year | Current plan | **Gate + QQQ sleeve, sell-down** | Gate + Mag 7 sleeve | QQQ held | Mag 7 held |
|---|---|---|---|---|---|
| 2018 | +9.6% | **+14.8%** | +14.8% | −1.0% | −1.5% |
| 2019 | +6.6% | **+11.4%** | +18.5% | +37.8% | +50.1% |
| 2020 | +5.0% | **+19.5%** | +30.6% | +47.6% | +161.1% |
| 2021 | +7.8% | **+14.8%** | +19.0% | +26.8% | +50.1% |
| 2022 | +34.6% | **+30.8%** | +28.5% | −33.1% | −46.3% |
| 2023 | +12.4% | **+28.1%** | +34.6% | +53.8% | +111.3% |
| 2024 | +41.2% | **+45.5%** | +51.5% | +24.8% | +60.2% |
| 2025 | +26.1% | **+26.4%** | +28.7% | +20.2% | +22.4% |
| 2026 (to Nov 25) | +33.4% | **+55.9%** | +55.6% | +3.2% | −2.5% |
| Sum of years | +177% | **+247%** | +282% | +180% | +405% |
| Compounded | +375% (19.1%/yr) | **+743% (27.1%/yr)** | +1,009% (31.0%/yr) | +307% (17.1%/yr) | +988% (30.7%/yr) |
| Worst year | +5.0% | **+11.4%** | +14.8% | −33.1% | −46.3% |
| Worst drawdown | −15.6% | **−18.5%** | −20.7% | −35.6% | −57.4% |
| Years beating QQQ | 4 of 9 | **5 of 9** | 5 of 9 | – | – |

Held on 2× margin (7% on the borrowed $20k, compounding): QQQ +527% (worst drawdown −50.1%), the Mag 7 +1,888%
(−65.4%). Reset to $20k each January at 2×, both hit a 25% maintenance margin call in 2022 (QQQ in June, the Mag 7 in May);
QQQ reset each January makes +$36.0k at 1× and +$59.1k at 2× (ignoring that call).

- **The plans beat QQQ without its drawdowns:** even the current plan compounds a little faster (19.1% a year
  against 17.1%) at under half the worst drawdown; gate + QQQ sleeve 27.1% a year, every year positive.
- **They make their money when the index doesn't:** they lag in strong up years (2019, 2020, 2023) and gain most
  when QQQ is flat or down (2022 +31% against −33%, 2026 +56% against +3%), so they combine well with an index
  holding.
- **The Mag 7 held compounds about as fast as gate + QQQ (30.7% against 27.1% a year)** but fell 57% in 2022 and
  depends on knowing the 7 winners in 2018.
- The plans' compounded rows assume the edge holds at larger slots (~$7–15k by 2026 against the $2k tested) and
  their drawdowns are within a year on $20k, not from a grown peak, so they are not strictly comparable with the
  buy-and-hold drawdowns.

**Checks.** The current-plan and gate rows equal Finding 49 (+$35,350, +$42,710). The 2022 sleeve loss matches an
independent recompute from QQQ's daily closes. The overnight sleeve is the same with and without the gate because
the doubled drive longs close at 15:55. Two choices were made on these same years (the gate's lookback, the QQQ
filter), so the true gain is likely below the +$14k shown. The 1× gate + QQQ $8k row of the margin script
equals the combined table's fixed-sleeve row (+$50,351), and its plan 3×/2× row is Finding 47's leverage on
this plan. Not modelled: margin interest at 1× (not needed with sell-down), dividends on QQQ (~0.6% a year,
which would add ~$400) and on the buy-and-hold rows, and taxes.

**Takeaway.** Put the idle cash in QQQ only while it trends up, and stack it on the gated 2× drive long: about +40%
P&L over the nine years (+$49k against +$35k), every year positive, the down-market years 2019–2021 lifted most, at
a drawdown close to the current plan's and with no margin. Dip-buying QQQ intraday doesn't pay. On margin, run it
at 2× intraday / 2× overnight with a $16k sleeve (+$96.5k, worst drawdown −$7.7k) rather than 3×/2×. Unlevered
it compounds at ~27% a year against QQQ's 17%, every year positive, at about half QQQ's worst drawdown; a Mag 7
sleeve or holding the Mag 7 looks better only with hindsight.

## Finding 51 — A rotation fallback for the QQQ sleeve (2018–2026): other ETFs when QQQ's filter is off (negative)

**Question.** Finding 50's QQQ sleeve sits in cash whenever QQQ's trend filter is off: about 45% of sessions, and
nearly all of 2022 (on 6 days) and late 2026. The account has about 55% of its cash idle on an average minute (plan
~26% and sleeve ~20% in use; daily peak ~73%, overnight ~46%). Does holding another trending ETF on those days
earn more than T-bills?

**What was run.** Finding 50's combined test (the prod plan without the drive short's re-entry, the picks-21 gated
2× drive long, the $8,000 sleeve with sell-down, 0.5 bp a side, $20,000, 2018–2025 to Dec 31 and 2026 to Nov 25),
with the sleeve's holding chosen at each 15:55 from 13 ETFs: SPY, QQQ, XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY,
GLD and TLT. An ETF is eligible when its 15:55 price is above its 200-day MA (the 199 previous closes plus that price)
and above its close 126 sessions earlier; the highest 126-session return wins, none eligible = cash. The rules were
fixed before the run. Sell-down as in Finding 50, at the held ETF's 5-min close; a switch sells the whole sleeve and
buys $8,000 of the new ETF at 15:55.

| Variant | Holds |
|---|---|
| QQQ sleeve | Finding 50: QQQ while its trend filter is on, else cash |
| QQQ first, daily | QQQ while its filter is on, else the top eligible ETF, re-chosen every session |
| QQQ first, monthly | the same, the fallback ETF chosen on the month's first session |
| Rotation, daily | the top eligible ETF every session, QQQ ranked like the others |

| Variant ($) | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | **Total** | Sleeve | Worst DD | P&L / worst DD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Gate, no sleeve | 2,716 | 650 | 1,452 | 1,830 | 7,237 | 3,700 | 8,959 | 4,907 | 11,259 | 42,710 | – | −3,727 | 11.5 |
| **QQQ sleeve** | 2,957 | 2,279 | 3,892 | 2,950 | 6,165 | 5,616 | 9,094 | 5,276 | 11,179 | **49,408** | +6,696 | **−3,702** | **13.3** |
| QQQ first, daily | 1,448 | 1,911 | 3,984 | 4,945 | 7,675 | 5,957 | 8,898 | 7,251 | 10,927 | **52,996** | +10,287 | −4,157 | 12.7 |
| QQQ first, monthly | 2,647 | 1,729 | 3,085 | 5,294 | 6,375 | 6,465 | 8,382 | 6,819 | 11,469 | 52,265 | +9,554 | −4,935 | 10.6 |
| Rotation, daily | 850 | 328 | 1,282 | 3,872 | 8,370 | 5,504 | 9,329 | 6,948 | 10,510 | 46,993 | +4,285 | −4,157 | 11.3 |

Fallback holdings (QQQ first, daily; sessions): 2018 XLY 44, XLV 20, XLP 19; 2019 GLD 40, TLT 34, XLK 18; 2021 XLE
41, XLK 25; 2022 XLE 199, XLU 21; 2025 GLD 84; 2026 XLK 40, XLV 27, GLD 26. 28–49 switches a year.

- **The fallback adds +$3.6k over nine years (QQQ first, daily), but it isn't a better strategy:** it beats the QQQ
  sleeve in 5 of 9 years, deepens the worst drawdown (−$4,157 against −$3,702, 2022) and lowers P&L per $ of
  drawdown (12.7 against 13.3).
- **It pays only when one asset trends for months:** XLE through 2022 (+$1.5k), XLE and XLK in 2021 (+$2.0k), GLD
  in 2025 (+$2.0k), about +$5.5k together. In choppy years it buys the latest leader as it turns: 2018 rotated
  through XLY, XLV and XLP (−$1.5k), 2019 GLD and TLT (−$0.4k), 2024 and 2026 small losses.
- **Against T-bills:** the fallback was invested on ~900 sessions the QQQ sleeve sat in cash; $8,000 in T-bills on
  those days earns roughly $0.7–1k with no drawdown, so the rotation's edge over cash is ~$2.6–2.9k over nine years,
  about $300 a year, before allowing for three variants tried on the same years.
- **A monthly pick is no better** (+$52.3k, worst drawdown −$4.9k, 2020), and **pure rotation is worse than the QQQ
  sleeve** (+$47.0k): QQQ's own 200-day + 10-session filter beats ranking QQQ by 6-month momentum among the ETFs.

**Checks.** The QQQ sleeve row equals Finding 50's "gate + hold $8k, sell-down" in every year (+$49,408) and the gate
row equals Finding 49's picks-21 (+$42,710). The utilization figures above are the 5-min bar average of plan +
sleeve exposure over 09:30–15:55 (a sell-down triggered at exactly 15:55 is counted from the next session).

**Takeaway.** Keep the QQQ sleeve as it is and hold T-bills when its filter is off. A momentum rotation into other
ETFs adds ~$300 a year over T-bills with a deeper drawdown and 30–50 switches a year; not worth running.

## Finding 52 — Switching between 3× and 2× intraday on margin (2018–2026): year by year, a trailing-P&L rule and a drawdown brake (negative)

**Question.** Finding 50's gate + QQQ sleeve makes the most at 3× intraday / 2× overnight (+$124k over nine years)
but falls 52–53% of the $20,000 in 2020 and 2021. Can it run 3× only in the good years and 2× in the bad ones,
without knowing in advance which is which?

**What was run.** Finding 50's margin model unchanged: the gate + QQQ test (prod plan without the drive short's
re-entry, picks-21 gated 2× drive long), its intraday trades at 2× or 3× of their 1× dollars, the overnight long at
2×, a fixed $16,000 QQQ sleeve (2× of $8,000, no sell-down), 7% a year interest per night on overnight long + sleeve
above $20,000; $20,000 reset each January, 2026 to Nov 25. The intraday multiple is chosen each morning from data up
to the previous close. Both rules were fixed before the run:

| Rule | Intraday multiple |
|---|---|
| 2× / 3× always | Finding 50's rows |
| Trailing 21 | 3× when the 1× plan (gate + overnight long, sleeve excluded) made money over the previous 21 sessions, else 2× |
| Brake 20% | 2× while the previous close is more than 20% below the account's high for the year, 3× again at a new high |

The 15% and 25% brakes are a sensitivity check only.

| Year ($) | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | **Total** | Worst DD | P&L / worst DD | Days at 3× | Compounded after 40% tax |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **2× always** | 5,713 | 4,370 | 7,190 | 5,048 | 12,213 | 11,016 | 17,950 | 10,365 | 22,632 | **96,497** | **−7,684 (−38%)** | **12.6** | 0% | $228k |
| 3× always | 8,572 | 3,564 | 5,377 | 6,360 | 19,718 | 15,540 | 19,239 | 11,129 | 34,489 | 123,988 | −10,556 (−53%) | 11.7 | 100% | $384k |
| Trailing 21 | 7,012 | 3,564 | 8,397 | 6,102 | 17,797 | 12,446 | 17,640 | 7,571 | 31,955 | 112,484 | −9,405 (−47%) | 12.0 | 59% | $307k |
| Brake 20% | 8,572 | 3,564 | 7,232 | 716 | 19,366 | 15,540 | 19,239 | 7,984 | 32,526 | 114,738 | −9,862 (−49%) | 11.6 | 88% | $310k |
| Brake 15% | | | | | | | | | | 109,099 | −9,111 (−46%) | 12.0 | 75% | $281k |
| Brake 25% | | | | | | | | | | 124,436 | −10,342 (−52%) | 12.0 | 96% | $389k |

Worst drawdown each year ($, peak to trough within the year):

| Version | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|
| 2× always | −2,785 | −2,415 | −7,684 | −7,503 | −5,803 | −5,430 | −5,020 | −4,155 | −6,092 |
| 3× always | −3,786 | −3,288 | −10,401 | −10,556 | −8,705 | −6,350 | −6,339 | −6,230 | −6,837 |
| 3× always, lowest balance | 19,945 | 18,289 | 15,167 | 18,460 | 16,449 | 19,289 | 18,544 | 17,080 | 21,744 |
| Trailing 21 | −3,786 | −3,042 | −9,405 | −8,310 | −7,750 | −7,168 | −5,653 | −5,507 | −7,172 |
| Brake 20% | −3,786 | −3,288 | −9,862 | −9,315 | −8,705 | −6,350 | −6,338 | −6,261 | −7,230 |

- **Neither rule beats 2× always.** Both land between 2× and 3× on P&L and on drawdown, and both earn less per $ of
  drawdown than 2× (12.0 and 11.6 against 12.6). The worst drawdown only improves from −53% to −46–49%.
- **The drawdowns build in weeks.** By the time the trailing P&L turns negative or the account is 20% off its high,
  most of the loss has happened. The brake then runs 2× through the rebound: 2021 made +$716 against +$6,360 at 3×.
  The trailing rule also cuts good stretches (2× on 41% of days, −$3.6k against 3× in 2025).
- **The bad years were not down years.** QQQ's trend filter was on for 188 sessions in 2020 and 172 in 2021; the 3×
  drawdowns came in rallies (Sep–Dec 2020, Jan–May 2021), from runs of failed opening drives at about $12,000 a
  doubled drive long. A market-trend switch would have kept 3× in both and cut it in 2022 (filter on 6 sessions),
  where 3× made +$7.5k over 2× (only 2026 added more).
- **Hindsight is worth little:** 2× in 2020 and 2021 and 3× in the rest makes +$124.5k (worst drawdown −$8.7k,
  −44%, in 2022); 2× in the years 3× lost to 2× (2019, 2020) +$126.6k, but 2021's −$10.6k drawdown stays. 3× was a risk, not a loss, in its bad years.
- **Compounded and taxed:** each year's % on $20k applied to the account at the start of the year, 40% of each
  year's gain paid from the account at year end (every year positive). 1× ends at $77k (+285%, 16.4% a year), 2×/2×
  at $228k (+1,042%, 31.5% a year), 3×/2× at $384k (+1,822%, 39.4% a year); pre-tax $168k, $818k and $1.65M. A
  2020–2021-size drawdown (about half the year's starting balance) at 3×/2× would be about −$95k on the after-tax
  $189k account of Jan 2026, and at that size each slot is about $100k at the open.

**Checks.** The 2× and 3× rows equal Finding 50's to the dollar in every year (2026 3×: +$1), from daily rows saved by
the combined test (1× intraday, overnight long, fixed-sleeve P&L, overnight slots, QQQ flag). The 1× totals equal
Finding 50's (+$49,408).

**Takeaway.** Keep 2× intraday / 2× overnight as the margin version. Switching to 3× by recent P&L or a drawdown
brake adds return only by taking a deeper drawdown, at a worse ratio than 2×; there is no evidence that the bad 3×
years can be seen coming.

## Finding 53 — Intraday trades alone on deployed capital, at 5 to 15 bps (2020–2026): most of the profit is 2026

Run 2026-12-25, 2020-01-02 to 2026-12-24. The monthly plan with the picks-21 gated 2× drive long (Finding 49), no drive short
re-entry (Finding 48) and tickers ranked with `--rank-shorts none`; $2k slots, $20k, not compounded. **Overnight holds are
left out,** as in the paper run. Deployed = each trading day's most money open at once, averaged over the year.

| Year | P&L at 5 bps | Avg deployed | 5 bps | 8 bps | 10 bps | 15 bps |
|---|---|---|---|---|---|---|
| 2020 | −$1,983 | $9,492 | −20.9% | −29.4% | −35.0% | −49.2% |
| 2021 | +$1,311 | $9,587 | +13.7% | +5.0% | −0.9% | −15.4% |
| 2022 | +$2,852 | $12,658 | +22.5% | +14.3% | +8.9% | −4.8% |
| 2023 | +$4,125 | $10,770 | +38.3% | +30.1% | +24.6% | +11.0% |
| 2024 | +$1,289 | $10,148 | +12.7% | +4.1% | −1.7% | −16.1% |
| 2025 | +$1,695 | $10,611 | +16.0% | +7.9% | +2.5% | −11.0% |
| 2026 to 12-24 | +$10,071 | $12,238 | +82.3% | +74.1% | +68.6% | +54.9% |
| **Total** | **+$19,362** | **$10,787** | **+179.5%** | **+121.1%** | **+82.1%** | **−15.3%** |
| **Average a year** | | | **+25.6%** | **+17.3%** | **+11.7%** | **−2.2%** |
| Average a year, 2020–25 | | | +14.7% | +6.3% | +0.7% | −13.2% |
| Worst drop, % of deployed | | | −40% | −50% | −56% | −94% |

- **Costs decide it.** The trades make about 14 bps per dollar traded before costs. Going from 5 to 10 bps a round trip takes
  more than half the profit, and at 10 bps 2020–2025 together made about $460.
- **2026 carries the result:** half of the P&L at 5 bps, 95% at 10 bps. July to December 2026 made only +$912 at 5 bps.
- **By setup at 5 bps:** drive long +$14,980, drive short +$3,394, pullback long +$988.
- **With overnight holds** the plan made +$32,687 at 5 bps, of which overnight +$13,325.
- **What to measure before real money:** the real cost per trade. Simulated fills can't show it, a small live test can.

The 8, 10 and 15 bps columns take the extra cost off the same trades; they are not new runs. The other two engines on the same
measure: [`ten_ticker_intraday_rules_dec_2026.md`](ten_ticker_intraday_rules_dec_2026.md), section 24. One-off scripts over
`load_data` and `run_plan("fixed", True, False, ...)`, sized as in Finding 49; not in the repo.

## Recommendations

1. **Choose tickers before tuning settings.** The same configuration ranges from +156.66% (SNDK)
   to −8.74% (META). Next: run the 2026 backtest across the cached tickers and check whether the
   results line up with average daily range or trend (for example distance above the daily MA)
   — a candidate ticker-selection rule.
2. **Treat per-ticker settings with suspicion.** On META, 3-month tuning barely predicted the
   previous 6 months (correlation +0.26). Any per-ticker setting needs an out-of-sample check.
3. **The regime switch may need to be per ticker** — it helped QQQ + SNDK and hurt META.
4. **AMD in a 2026-style year (sharp drops that recover):** deep bounce + pullback long,
   `--no-box-signals --deep-bounce long --wave-pullback long --exit target-trail` (+29.59% over
   Jan–Oct 2026). It is year-dependent (−18.81% on 2025) — size it accordingly and drop the long
   opening drive.
5. **For AMD-like names (impulse waves, few tight boxes)** the wave pullback long is the best
   option tested, but use **C1** (`--no-box-signals --wave-pullback long
   --min-wave-bar-ranges 3 --exit target-trail`) — the only setting positive on AMD in both 2025
   and 2026. Expect a small edge with few trades.
6. **Don't re-tune monthly, and don't loosen settings after a run-up** (Finding 6). Fixed strict
   settings beat 4-week re-tuning in both years.
7. **Triggers tested and rejected:** the strategy's own recent result, a volatility gate, and the
   run-up filter (Findings 6 and 8).
8. **AMD in a 2025-style year (gains overnight, flat sessions):** short the tops of big up waves,
   `--no-box-signals --deep-bounce short --exit target-trail` (+9.11% on 2025; Finding 11).
9. **Overnight hold as a core setup (Finding 13):** `--overnight-hold ma200` for protection or
   `always` for upside, on tickers whose returns come overnight; check a ticker's overnight vs
   in-session split before using it, and skip earnings nights if possible.
10. **Don't rely on a regime indicator to switch setups** (Finding 12); if rotating, use only the
    wave setups and a slow rule (top 2 by trailing 40 sessions).
11. **For a new ticker, run the scan** (Finding 15) on the last 12 months, trade the recommended
    setups, and re-run it periodically; for the overnight hold, prefer tickers in the top 3–5 by
    120-session momentum (Finding 14).
12. **Still untested:** a bear-market year for SNDK-like names, costs other than 5 bps, and a
   one-position-at-a-time rule for combined setups.
13. **Pick setups with R1 (Finding 18):** long setups and overnight holds only, ranked by their
    3-month total, top 3 positive with ≥ 3 trades. Skip short and box setups. Back to 2020 it made
    only about +2.4% a year (Finding 21) — treat its 2025–26 results as regime-specific.
14. **Update the picks every week or two (Finding 17);** picks held 8+ weeks lost money in the
    2026 test. The monitor does this with `config --refresh --types long overnight --min-trades 3`.
15. **Prefer a broad pool (20+ liquid tickers) over filtering it** — momentum ticker filters, MA50
    gates and pausing setup types after a bad month all failed out of sample (Finding 18).
16. **Don't bet against losing setups** — neither reversing them nor fading the opening drive held
    up out of sample (Finding 19).
17. **Trade only drive long and overnight ma200** (Findings 21–22). Every short, box and bounce
    setup lost money in almost every year 2020–2026, and no ticker selection rescued drive short
    (Finding 23).
18. **Select tickers across the pool, not setups per ticker** (Findings 22–23): overnight ma200 on
    the 2 tickers furthest above their 200-day MA and up most at 15:45; drive long on the 2 most
    volatile tickers (20-day ATR%) that trigger. A ticker's fit with a setup, its recent setup
    results (10 sessions or a choppy streak) and candle shapes did not carry forward (Findings 20–23).
19. **Skip overnight holds when QQQ closed below its 200-day MA** (Finding 24) — cheap insurance
    against a 2022-style bear market. Don't gate drive long, and avoid short-term market rules
    (QQQ 20-day MA) and equity-curve rules.
20. **Size for long exposure:** the combined strategy made money in 6 of 7 years but swings from
    +12% to +93% with the growth-stock trend, lost 7% in 2022, and 2 positions per setup is
    concentrated (worst nights −14%). Before trading it, re-run 2026 on the same 26 tickers plus
    SNDK/CRWV with split-adjusted bars, and check costs above 5 bps.
21. **Keep trading drive long through bad weeks** (Finding 25): a > 70% failure week says nothing
    about the next one across 2020–2026.
22. **Hold drive long to the close and don't buy the morning dip (Finding 27):** every earlier exit
    (10:30–14:00, the end of the first up wave, giveback, target) did worse, and the second-wave
    entry lost in every form tried (as designed, shallow + MA200, held to close, first large dip).
    If a dip entry is ever revisited, prefer shallow dips and hold to the close; "any dip, entry
    above MA200, low 10:30–11:00, held to close" is the one version worth re-checking on new data.
23. **Drive long stops (Finding 28):** keep the first bar's low as the stop on the 2 most volatile
    tickers (the strategy's leg); for drive long on every signal or a broad list use 2% below entry
    (or 0.5 x the 20-day average daily range). Don't re-enter after the stop-out, and don't drop the
    stop — no stop roughly doubles the drawdown. Don't gate drive long by the ticker's own daily
    MA20/MA50: it rescues choppy names but guts the trending ones, which the volatility pick favours.
24. **Treat results on a hand-picked ticker list as an upper bound (Finding 30).** The same strategy made
    +586% on the research list and +70% on the actual Nasdaq-100's monthly top 8 (QQQ +253%). Any new
    result should be checked on a universe chosen without hindsight (the monthly-membership pipeline).
25. **If trading the strategy:** re-pick the tickers each month from actual Nasdaq-100 members by the
    previous month's return, keep the top-2 selection, and keep the QQQ 200-day rule; the overnight leg
    is the most robust part. The EC2 monitor's hand-picked list carries the hindsight risk of Finding 30.
26. **No setup earns in a bear market (Finding 29).** Step aside (B or C) instead of adding shorts or a
    short-QQQ hedge, both of which lost in the 2020, 2023 and 2025 bear stretches.
27. **Next research:** ticker selection that finds stocks which keep trending (2–6-month lookbacks, new
    52-week highs, smoothness or share of up days, relative strength vs QQQ), tested on the monthly
    membership; and a QQQ core with the overnight leg as an overlay.

28. **Score setups by the share of the daily range they catch (Finding 31),** not by total return, and don't
    re-pick a 43%-win setup on 20 sessions: the picker kept leaving drive long after normal losing patches. Daily MA
    crosses and QQQ trend changes did not predict drive long's bad days; don't step aside on them.
29. **Don't enter on confirmed wave turns or reversal candles (Findings 32–33).** The confirmation costs about
    0.2 ADR on legs of 0.3–0.4 ADR. Drive long held to the close stays the default intraday setup; a trailing stop
    under each dip and a 10:30 day-type switch only help in one kind of market each (uptrend / chop), and limit
    entries at VWAP, the 5-min MA20 or the dip lost out of sample.
30. **Use a ticker's intraday vs overnight split as information, not a rule (Findings 34, 36):** it shows where the
    ticker has been earning and its overnight risk, but the past split chose next month's better family only 52–53% of
    the time. Running both drive long and the overnight hold was the steadiest; skip overnight holds by judgement in a
    market down wave (`ticker_setup_check.py` shows the last 20 / 60 sessions' gaps).
31. **Re-entry above the stop-out level (Finding 35)** is the one drive long add-on that held up on 2025–26 (once,
    stop at the low since the stop-out). Run it through 2020–24 (Finding 28's harness) before adding it to the
    monitor.

32. **Shorts only in down markets (Finding 37):** the overnight short and the drive short with one re-entry, switched on
    by QQQ closing below its 50-day MA (or a better market indicator once tested); the wave setup monitor alerts them.
    Expect thin edges (+0.06–0.15% per trade) and size the overnight short for gap risk. Don't short rallies into VWAP /
    MA20, confirmed turns down or the retest of the last rally high.

33. **Run the monitor's shorts as `--short-setups drive` until a better gate is tested (Finding 38):** the overnight
    short lost on all 16 tickers tested in 2026's shallow down weeks; keep the gated drive short. Keep the overnight
    long for tickers that earn overnight, and expect drive long to work only on volatile intraday movers; the drive
    options are ticker-dependent and stay opt-in.

34. **Turn the overnight hold and the long pullbacks off in down markets (Finding 39):** both 2026 down windows lost on
    every ticker overnight. Don't count on the short setups to replace them, and don't treat drive long as safe in every
    market. Test a faster market switch than QQQ < MA50 on the Jan 28 and Mar 31 turns, and refresh the monitor config
    when the market turns; the Oct 7 config was picked in an uptrend.

35. **Gate the overnight hold on QQQ above its 200-day MA and up over 10 sessions (Finding 40):** `--trend-filters
    overnight` was the best rule across 2020, 2022, 2025 and 2026 and is the one to turn on first; expect fewer, better
    holds and a small give-up in steady years. Leave `pullback` off (mixed across years) and drive long unfiltered.

36. **For a down market, defend first, then short with the slower gates (Finding 41):** `--trend-filters overnight`
    first. If the decline looks like a 2022-style grind, add `--short-gate qqq-ma50-down10` for the drive short and
    `--overnight-short-gate qqq-ma200` for the overnight short (keep `overnight` in `--short-setups`); expect little
    from them in a quick drop and V-shaped rebound.

37. **Pick the monitor's tickers monthly with `ticker_screen.py` (Finding 42):** top 150 by dollar volume, 4%+ daily
    range, top 5 by the last 63 sessions of drive long + filtered overnight long; write the config with
    `--write-config` and run the monitor with `--trend-filters overnight`. Don't rank on one month of results, and
    don't drop the screen.

38. **Run the monitor with fixed setups and the drive short only (Finding 43):** over eight years the overnight short
    cost $1,407 and the monthly setup refresh $4,477; switch EC2 to `--short-setups drive`, keep `--trend-filters
    overnight` and the `qqq-ma50-down10` gate. Size $2,000 a trade with about $20k on hand, and judge the edge on live
    fills: a few basis points of slippage a trade change the yearly result a lot.

39. **Rank the screen on the long setups only (Finding 44, decided Nov 11 2026):** adding the gated drive short to the
    ranking helped only the years the gate was tuned on. Adding it every day made the most (+$3,291 over eight years)
    but all of it in the 2020 and 2022 bear years, and it lost in 2024–2026. Keep `--rank-shorts none`, keep the drive
    short trading behind its gate, and read the `short_*` / `gated_short_*` columns as a check on a pick, not as a
    score. The market-switched ranking (`--rank-shorts switched`: the short counts only when QQQ is below its 200-day
    MA at the pick) made the most, +$33,330 vs +$29,153, without changing a single up-market pick, but its gain rests
    on 2022 and Apr 2026; it is the candidate to adopt if the user chooses (as of Nov 10 2026 it would be on).

40. **Keep the monthly process in stock; options only as a drive long paper trial (Finding 45):** with real 2026
    option prints, 10%-ITM calls/puts beat stock only when the round trip costs about 2% of the premium or less; at
    the options engine's live spreads (5–12%) every setup loses (−$212k on 2026's trades). If tried, use **drive long
    only, 10% in the money, a fixed $2,000 of premium** (+$30.6k at 1% / +$20.2k at 2% in 2026, worst drawdown
    −$5–6k, never short of cash), limit orders at mid, and measure the real round-trip cost for a few weeks first.
    Never 5% ITM on all setups (fell to $4,645 of $20k), and keep the overnight in stock. Sizing for stock-level risk
    is about $2,000 ÷ 7 ≈ $285 of premium a trade.

41. **Trade the signals with the wave strategy engine, mock first (Nov 19 2026):** `op_momentum_trade_engine
    --strategy wave-setups` runs the monitor's own strategy code and trades its intraday signals in stock, $20k in 10
    slots of $2,000 (the sizing of recommendation 38), overnight setups not traded. Replays of 2026-11-02..11 traded
    every entry and exit the monitor alerted. It runs in mock mode beside the monitor on EC2 from Nov 20 2026; compare
    it with the monitor's alerts daily for about a week, then Alpaca paper, then live, and judge the edge on the paper
    fills (recommendation 38). See `guides/WAVE_STRATEGY_ENGINE_GUIDE.md`.

42. **No re-entries (Finding 48, Nov 26 2026):** run the drive short without its re-entry (the first short at the
    09:35 close, stop at the first bar's high, nothing after a stop-out): +$1.1k over nine years, smaller drawdowns in
    6 of 9, and no stopless second short. Keep `--drive-reentry` off for drive long. Needs a monitor / engine change
    on EC2; not applied yet.

43. **Fill idle slots only with a gated 2× drive long (Finding 49, Nov 26 2026):** in a cash account, size the opening
    drive long at $4,000 (two slots) when this month's picks' drive long net % over the last 21 sessions (15 is about
    as good) is above zero; keep the drive short and every other trade at $2,000. Expect about +$5–7k over nine years
    at a slightly deeper drawdown, not a better return per dollar at work; don't stack it on full 3×/2× margin. In the
    wave strategy engine since Dec 6 2026 (`--drive-long-gate picks`, `--drive-long-slots 2`, off by default; the gate
    equals the setup report's drive long net % to the cent); not on paper or live yet. See
    `guides/WAVE_STRATEGY_ENGINE_GUIDE.md` and `dev/active/WAVE_ENGINE_IDLE_CASH_PLAN.md`.

44. **Hold idle cash in QQQ while it trends up (Finding 50, Nov 26 2026):** beside recommendation 43, keep an $8,000
    QQQ sleeve from 15:55 to 15:55 while the 15:55 price is above QQQ's 200-day MA and above the close 10 sessions
    back; when a plan entry needs the cash, sell just enough QQQ at that bar and buy back at 15:55. Simpler
    alternative: QQQ from 15:55 to the next open with the cash free at 15:55, same filter. The rest of the idle cash
    in T-bills. With margin, 2× intraday / 2× overnight and a $16,000 sleeve; not the full 3×. Keep QQQ rather
    than a Mag 7 basket. The simpler alternative is in the wave strategy engine since Dec 6 2026 (`--qqq-sleeve
    overnight`, off by default, margin account assumed; decided at the close decision, ~15:50, from the 15:45 bar);
    the $8,000 sleeve with the sell-down is planned but paused. Not on paper or live yet.

45. **Leave the sleeve's idle days in T-bills, not a rotation (Finding 51, Dec 9 2026):** when QQQ's trend filter is
    off, keep the $8,000 in T-bills (or a money-market sweep); a momentum rotation into other ETFs added ~$300 a year
    over cash with a deeper drawdown. Nothing to change in the engine.

46. **On margin, stay at 2× intraday; no 3× switch (Finding 52, Dec 13 2026):** neither 3× while the trailing 21-session
    plan P&L is positive nor a drawdown brake (2× when 20% below the year's high) beats a flat 2× intraday / 2×
    overnight on P&L per $ of drawdown; both deepen the worst drawdown to −46–49%. Nothing to change in the engine.

## Reproduction

```bash
cd /Users/victorhuang/work/alpha_tech_tracker
source ~/.pyenv/versions/alpha_tech_tracker/bin/activate
export PYTHONPATH=$PWD

# Findings 1 and 2 (swap SNDK for META; add --opening-drive long|both and --exit giveback|eod)
python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.wave_risk_reward_backtest \
  --tickers SNDK --start 2026-01-02 --end 2026-10-02 \
  --opening-drive long --exit eod --cost-bps 5

python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.wave_risk_reward_backtest \
  --tickers META --start 2026-01-02 --end 2026-10-02 \
  --opening-drive long --exit eod --cost-bps 5

# Finding 3: one grid point, e.g. the defaults with the regime switch off, per window
python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.wave_risk_reward_backtest \
  --tickers META --start 2026-07-02 --end 2026-10-02 --regime-switch off --exit eod --cost-bps 5
```

The full 432-setting grid and the buy-every-morning / green-first-bar baselines came from
one-off scripts that were not committed; the grid and split above are enough to rebuild them on
top of `TradeSimulator` and `apply_costs` in the backtest module. Running a window on its own
(as in the last command) loads its own warm-up; that command reproduces the split-run numbers
exactly (110 trades, +0.80%), but other settings may differ slightly.

**Findings 20–30** came from one-off scripts that were not committed. To rebuild them:
1. Split-adjusted bars: point `op_momentum_backtest._CACHE_DIR` at a separate folder and wrap
   `StockBarsRequest` with `adjustment=Adjustment.SPLIT` (both set in a `sitecustomize.py` on
   `PYTHONPATH`, so process-pool workers get them too) — never mix adjusted bars into
   `market_data/cache/`.
2. One setup report per year: `wave_risk_reward_setup_report --tickers <year's tickers>
   --start <year-1>-09-15 --end <year>-12-31` (2025: `--setups "drive long" "drive short"
   "overnight ma200"`), keeping each year's trades with the fixed exits (`load_trades`).
3. Weekly rotation: `walk_forward(trades, tickers, sessions, start, 63, 5, 3, 10000, 0.0, 1, False,
   types)` from `wave_setup_walk_forward.py` per year.
4. Daily candles from the same bars (full session and through the 15:45 bar); features use only
   prior days, plus today's open (drive) or today's candle to 15:45 (overnight). Top 2 per day by
   feature rank; features and rules chosen on 2020–22 only.
5. Finding 26: `analyze_bars(_load_bars(ticker, <year-1>-09-15, <year>-12-31, DataFeed.SIP))["waves"]`
   per ticker-year (same range as the yearly reports, so the split-adjusted cache hits); per wave
   take `w.df.index[0]` as the start, `wave_end_time(w)` as the top or bottom, and
   `wave_end_price(w) / wave_start_price(w) − 1` as the move.
6. Finding 27: one `analyze_bars` pass per ticker-year with `opening_drive="long"`, `second_wave="long"`,
   a wide `second_wave_window`, `second_wave_ratio=0.5` and `second_wave_once_per_session=False` (every
   candidate, filtered afterwards; take the first passing candidate per session), then
   `TradeSimulator.run(signal, exit, exit_at=...)` per exit; the "wave turn" exit sells at the
   `confirmed_at` bar of the first wave after the entry whose previous wave was up.
7. Finding 28: per ticker-year from the same bars — green first bar, entry its close; stop hit when a
   later bar's low reaches it (fill at the lower of that bar's open and the stop), else the session's
   last close; average 5-min bar = mean high-low of the previous 78 bars, daily range = 20-session mean
   (high − low) / close of earlier sessions. Re-entry: the first bar from the stop bar on whose close
   is above the original entry. Drawdown from daily P&L summed at $10k per trade. MA switch: daily
   closes from the same bars, `close > close.rolling(n).mean()` shifted one session. (2026 bars: load with
   an end date whose +7-day fetch window matches the cached file, or the loader asks Alpaca for recent
   SIP data the subscription refuses.)
8. Findings 29–30: QQQ regime = previous close vs its 200-day (or 50-day) MA from daily closes.
   Nasdaq-100 membership from the raw wikitext of Wikipedia's "List of NASDAQ-100 companies" (current
   table) and "Historical components of the Nasdaq-100" (dated changes), fetched 2026-10-11 with
   `index.php?title=...&action=raw`; undo every change after the date. Daily closes and 5-min bars come
   straight from Alpaca (`StockBarsRequest`, `Adjustment.SPLIT`, SIP, ending at the last completed
   session), not through the cache loader. Signals from `analyze_bars(bars, WaveRiskRewardParams(
   box_signals=False, opening_drive="long", overnight_hold="ma200"), ticker_earnings_windows(...))` per
   ticker-year with 13 months of warm-up; selection features from the same bars (prior-day ATR20%,
   distance above the daily MA200 yesterday and at 15:45, return to 15:45).
9. Findings 31–35 (committed scripts):
   ```bash
   # Finding 31: setup report covering the look-back, then the capture score and the 2-week picker
   python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.wave_risk_reward_setup_report \
     --tickers SNDK --start 2025-11-03 --end 2026-10-23 --cost-bps 5 --out-dir <dir>
   python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.wave_capture --ticker SNDK \
     --trades <dir>/trades.csv --start 2026-01-02 --end 2026-10-23
   # Findings 32-35: every rider x wave setting, chosen on --calibration, reported on --test
   python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.wave_rider --ticker SNDK \
     --calibration 2025-02-14:2025-12-31 --test 2026-01-02:2026-10-23
   python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.wave_rider --ticker SNDK \
     --calibration 2025-02-14:2026-05-14 --test 2026-05-15:2026-10-16
   ```
   Finding 36: `python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.ticker_setup_check MU LLY
   --start 2026-05-01` per ticker and window; the walk-forward split test was a one-off script on the same helpers
   (`load_rider_bars`, `ride("drive")`, `overnight_results` with the MA200 filter and earnings windows, daily
   split-adjusted bars for the split), one row per ticker-month.
   Finding 37: per ticker and window, `bars, _ = load_rider_bars(...)` (45-day warm-up), `flipped, k = flip_bars(bars)`,
   `wave_events(flipped, *setting, reversals=reversal_signals(flipped))`, every rider through `ride`, each trade through
   `short_pct(k, entry, exit, 5)`; the overnight short from the real bars' 15:55 close and next open; the gate from QQQ's
   daily closes shifted one session.
   Finding 38: `python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.setup_portfolio_check SNDK APP SPOT
   MDB --start 2026-01-02 --end 2026-10-23` (and the other three groups).
   Finding 39: `wave_risk_reward_setup_report --tickers MRNA SNDK APP AMD MDB CRWV SNPS --start <window start> --end
   <window end>` per window, trades at `REPORT_EXITS`; the drive options and drive short + re-entry from `ticker_legs`
   (`setup_portfolio_check`, overnight mode always), gated by `gated_sessions`; % per trade = mean `net_pct`.
   Finding 40: the 2025 windows the same way; the measures from `fetch_daily_bars` (one-off script, previous-close
   values). Full years: `wave_risk_reward_setup_report --setups "pullback long" "pullback long C1" "overnight always"
   "overnight ma200" "drive short"` per year, then `python -m
   alpha_tech_tracker.op_momentum_strategy.analysis_scripts.trend_filter_check <the yearly trades.csv>`; the other
   QQQ conditions from `market_trend` columns (one-off).
   Finding 41: `wave_risk_reward_setup_report --tickers <12> --start <leg start> --end <leg end> --setups <all
   SETUP_RUNS>` per down leg, every exit from trades.csv; the monitor legs and the full-year gate tables from
   `ticker_legs` per ticker-year and `short_setups.gate_status` at each previous close (one-off scripts);
   `setup_portfolio_check MRNA APP AMD MDB SNPS --start 2022-01-03 --end 2022-12-30 --short-gate qqq-ma50-down10
   --overnight-short-gate qqq-ma200`.
   Finding 42: universe and traits from Alpaca's asset list and split-adjusted daily SIP bars; per-ticker legs with
   `ticker_legs` (one-off scripts, resumable per ticker); the monthly walk-forward re-implements `ticker_screen`'s
   screen and ranking at each month start; `ticker_screen_walk_forward --years <year>` is the committed version.
   Live: `python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.ticker_screen --as-of <date>`.
   Finding 43: `python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.monthly_process_walk_forward
   --year <year> --end <year>-12-31` per year (2026: `--end 2026-11-07`); all six plans in one run, capped at 10 open;
   add `--extra-cost-bps 5 --borrow-bps 2` for the cost check. Top 3: `--picks 3 --capital 6000`. The account replay (fixed vs
   compounding, drawdown episodes, losing streaks) was a one-off script over the capped trades from `run_plan` and
   `cap_positions`.
   Finding 44: `monthly_process_walk_forward --year <year> --rank-shorts gated|all|switched` (the caches gain a `_short`
   file per ticker); the fake overnight legs were found by scanning the cached legs for |pct| > 30 and traced with
   `load_rider_bars` / `split_factors` on SHOP around Mar 8 2022.
   Finding 45: one-off scripts over the 2026 switched-ranking trades (`run_plan("fixed", True, False, ...)` with
   `--rank-shorts switched --end 2026-11-07`, then `variants(...)["capped + costs"]`). Per trade: contracts from
   `TradingClient.get_option_contracts` (`status` inactive and active, the Friday expiry 7–13 days out, the strike
   nearest 5% / 10% in the money), 1-min option bars from `OptionHistoricalDataClient.get_option_bars`, raw 1-min SIP
   stock bars; time value = median(print VWAP − intrinsic at the stock's minute VWAP) within 30 / 90 / 240 minutes of
   the fill; the stock price at exit = entry × (1 + the trade's pct + 5 bps). The account replay books each trade at
   its exit and skips an entry when free cash is short.
   Finding 46: `analysis_scripts/monthly_picks_charts.py --year <year> --end <year>-12-31 --out
   charts/top5_picks_<year>.pdf` for each year (P&L, monthly table, capital in use, the PDF); the QQQ comparison
   added QQQ's cached `short_legs/QQQ.csv` back into `month_trades` for the same plan. Without the overnight long:
   the same plan with `args.fixed_setups = ["drive long", "pullback long"]`. Capital measures B and C: one-off script
   over `variants(...)["capped"]` (daily busiest moment over all sessions; position-minutes inside 09:30–16:00 over
   sessions × 390 minutes).
   Finding 47: one-off scripts over the same plan (`run_plan("fixed", True, False, ...)`, `variants(...)["capped +
   costs"]`) writing one row per session (P&L, trades, wins, busiest moment, P&L by setup, QQQ close) for 2018–2025
   (`--end <year>-12-31`) and 2026 (`--end 2026-11-20`); leverage = 3 × (day P&L − overnight long P&L) + 2 × overnight
   long P&L, every session tried as a start. Fill cost: Alpaca `/v2/account/activities/FILL` of the stock engine's
   account (via `fetch_broker_pnl._fetch_alpaca_activities`, run on EC2), matched by order id to the `STOCK FILL_ESC`
   quote lines in `logs/op_momentum_<date>.log`.
   Finding 48: one-off scripts over the same plan (`load_data`, `run_plan("fixed", True, False, ...)`,
   `variants(...)["capped + costs"]`), 2018–2025 to Dec 31 and 2026 to Nov 25. No short re-entry: keep the first
   `drive short + re-entry` row per ticker-day of `data["short_legs"]`. Long re-entry: `ride("reenter-stoplevel" |
   "reenter-stoplevel-nostop", ...)` on `_event_bars(load_rider_bars(ticker, ...))` for the setup report's stopped
   drive long rows, the second trade added to `data["fixed_exit"]` as a drive long (entry stamped at the bar's close,
   −5 bps).
   Finding 49: one-off scripts over the same plan with `first_short_only` applied to `data["short_legs"]`: the
   plan's trades re-capped in entry order with a per-trade slot count (a trade takes min(size, free slots), skipped
   below one; dollars = pct × $2,000 × slots), the opening drives = `drive long` / `drive short + re-entry` rows
   entered at 09:30; gates from `data["trades"]` drive long rows with exit `eod` (net % per ticker-day, summed over
   the N sessions of `data["sessions"]` before the day), the 1× plan's opening-drive dollars, and `data["gates"][2]`.
   Deployed capital = each trading day's most slots open × $2,000, averaged over the year.
   Finding 50: one-off scripts over the same plan (no short re-entry), QQQ from `load_rider_bars("QQQ", ...)` 5-min
   SIP bars and `daily_frames(["QQQ"], ...)` closes; free cash = $20,000 − $2,000 × the slots of plan trades open at
   the moment (entry ≤ t < exit). First table: filters from `data["gates"][2]` (previous close) and the previous
   close vs its 50-day MA. Combined table: the filter from the 15:55 bar's close, the gate as in Finding 49, the
   sell-down at the close of each plan entry bar that would lift plan + QQQ above $20,000. Margin table: plan
   dollars × 3 (or 2) intraday and × 2 for the overnight long, the fixed sleeve × 2, interest 7% / 252 per night
   on overnight long + sleeve above $20,000; Mag 7 = the mean daily close-to-close return of the 7 from
   `daily_frames`. Buy-and-hold: `daily_frames` closes from 2017-12-29 to 2026-11-25, debt × 1.07^(days / 365).
   Finding 51: a one-off script over Finding 50's combined test, the 13 ETFs from `load_rider_bars(..., DataFeed.SIP,
   20)` 5-min bars (15:55 close and sell-down prices) and `daily_frames` closes (200-day MA, 126-session return);
   utilization from plan + sleeve exposure on each 5-min bar 09:30–15:55. Fetching 13 ETFs for nine years in parallel
   hits Alpaca's rate limit ("too many requests"); run the years that fail one at a time.
   Finding 52: Finding 50's combined test saving daily rows (1× gate P&L, overnight long P&L and slots, fixed $8k
   sleeve P&L, QQQ flag), then the margin model per day (intraday × 2 or 3, overnight × 2, sleeve × 2, interest on
   overnight long × 2 + $16k above $20k at 7% / 252), the multiple chosen from the previous close; the 2× and 3×
   rows reproduce Finding 50's. Compounded = each year's % on $20k applied to the start-of-year balance.
   The confirmation-lag table, the reversal-entry diagnostics, the drive long decomposition and the 11-case
   re-entry table were one-off scripts on `wave_events` / `ride` / `load_rider_bars` from `wave_rider.py`;
   intraday vs overnight from `fetch_daily_bars` (log open / previous close vs close / open).
