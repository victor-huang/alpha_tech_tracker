# Monthly drive top-N book without hindsight: costs, point-in-time Nasdaq-100, mid-cap expansion and watchlists (2017 – Dec 11 2026)

Asked 2026-12-13. Follows section 1b of [`drive_daily_wave_setups_2026.md`](drive_daily_wave_setups_2026.md), whose
2017–2026 books picked from **today's** Nasdaq-100 list. This doc rebuilds the book with an exact bar-level simulator and
real costs, removes the hindsight from the universe, and tests ways to get the future joiners back in without hindsight.

The book: at each month-end, rank the universe by the summed drive long return (first 5-min bar green → long at the 09:35
close, out on a 5-min close below that bar's low or at the close, net 2 bps) over the last 63 QQQ sessions (≥ 40 sessions
needed), ranked through the day before the buy. Buy the top N at the month-end close, equal weight, hold to the next
month-end. Overlays on red-drive days: **flip** (go net short from the next bar's open to the stop or the close) or
**go flat** (sell at the next bar's open, buy back at the stop or the close).

Scripts and outputs are in `logs/stock_pattern_20261212/` (not committed; 1 GB+ of bars):

| Script | What it does |
|---|---|
| `top5_flip_sim.py` | The exact simulator. Env: `UNIVERSE` (`today`, `pit`, `exp:FILTER:K`, any of them `+watch`), `TOP`, `OVERLAY` (0 held, 1 flip, 2 go flat), `FILL` (`next` bar open / `signal` bar close), `COST_BPS` per side, `MOC_BPS` at the re-pick, `RANK_LAG`, `WEIGHTS`, `BOOK_START`, `WATCHLIST`, `OUT` |
| `build_bars_v2.py` | 5-min npz bars that keep partial sessions (`bars_v2/`) |
| `auto_splits.py` | Split detection from raw 5-min vs Alpaca adjusted daily closes (`AUTO_SPLITS=1` in `sndk_patterns.load`) |
| `build_pool.py` | The liquid pool: 500 most liquid non-members each month-end, delisted names included |
| `build_expansion.py`, `build_expansion_v2.py` | Expansion filters (`expansion_candidates.csv`) |
| `eval_expansion.py` | Filters chosen on 2017–21, tested on 2022–26 (`runs_exp/eval_top10.csv`) |
| `hindsight_attrib_2026.py` | Which names made the hindsight book's 2026 gain |
| `build_watch_rules.py`, `eval_watch.py` | Rule-based watchlists and their evaluation (`runs_watch_eval/eval_top10.csv`) |
| `watchlist.csv` | The user's own watchlist (ticker, added, removed, reason) |
| `fetch_fast.py` | Direct REST 5-min fetcher (RATE requests/min, default 190; 400 worked, 1,500 hit retries; a failed job is logged and skipped) |
| `attrib.py` | Per-name contribution to a book's return in one year |
| `build_expansion_v3.py` | trend_q score variants (section 6) |
| `drive_cash_cost.py` | Costs and the market cash rule (section 7) |
| `ibd50_nport.py`, `build_ibd50_watch.py`, `eval_ibd50.py` | IBD 50 lists from FFTY's SEC filings and their backtests (section 8) |

## Summary

- **The 2017–2026 drive books in section 1b are mostly hindsight.** Picking only from the Nasdaq-100 as it stood at each
  month-end, top 5 held drops from +10,250% to +224% (12.6%/yr, −71% drawdown) against QQQ +440%. The edge came from
  future joiners picked during the run that got them added.
- **The P&L math checks out and there's no look-ahead in the pick.** Monthly held returns match Alpaca's adjusted daily
  closes (median difference 0.03–0.04% over 115–120 months); ranking through the day before and filling at the next bar
  doesn't lower the results.
- **Costs matter more than expected.** The flip overlay trades about 52 name-days a month at top 5 (≈ 40× equity a
  month), about 1,300 orders a year. It breaks even with plain held at about 2 bps a side. **Go flat** holds up better and
  is the overlay to use.
- **Adding mid caps outside the index recovers part of the edge without hindsight.** The best filter on 2017–21,
  **trend_q** (top 20 by 12-month return ÷ volatility, above the 200-day average), made 16.1%/yr in 2022–26 go-flat vs
  10.2% for QQQ and −1.1% for the point-in-time list alone.
- **Watchlists:** an automatic "young leader" rule (best names listed 3–12 months) helps the point-in-time list and adds
  ~2 pts/yr to trend_q after 2021; news-gap rules mostly hurt. Adding names when Nasdaq announces them (~10 days early)
  changes nothing.
- **It doesn't beat the top-15 paper default.** 2017–26 the best drive book made 28.1%/yr with a −47% drawdown vs 33.6%/yr
  and −23% for the paper default ([`paper_default_tuning_2005_2026.md`](../../../research/docs/paper_default_tuning_2005_2026.md)).
- **Real costs rule out go flat; held + the market cash rule is the practical version** (sections 6–7): 2017–26 held at
  5 bps makes 25.4%/yr (−71% DD), 26.9%/yr (−54%) with the cash rule; go flat falls to 17.2% at 5 bps and 2.1% at 10.
- **Softening trend_q's score doesn't hold up** (section 6): capping returns (tq_cap) drops the volatile names the drive
  ranking earns on; log / Sharpe / $5B-cap scores do better after 2021 (2025 top-5 held +18% → ~+70%) but lose 2017–21.
- **It doesn't complement the paper default either** (section 7): daily correlation 0.68; every blend lowers its return
  and deepens its drawdown (20% drive: 32.6% / −25.5% vs 33.6% / −22.7%).
- **The IBD 50 doesn't help** (section 8): quarterly lists from FFTY's SEC filings (Apr 2020 – Jul 2026, saved in
  `alpha_tech_tracker/research/data/ibd50_lists.csv`). FFTY lost money 2021–26; the list as a drive universe made 7–14%/yr,
  below QQQ's 19%; as trend_q's watchlist it trades 2021 for 2024 (34.5% vs 36.8%/yr held + cash rule).

## 1. Cost model and P&L check (today's members, top 5, 2017–2026)

`top5_flip_sim.py` moves each name bar by bar at real prices: overnight gap, then the session; flips fill at the next
bar's open (`FILL=next`), stops at the bar after the stop close. Costs are charged on every traded notional (a flip trades
2× the position each way) plus `MOC_BPS` on the month-end turnover. Weights drift from equal at the month start.

| Book, 2017 – Dec 11 2026 | Total | Note |
|---|---|---|
| Flip, 0 bps | +28,423% | |
| Flip, 2 bps | +9,921% | ≈ held: 2 bps is the break-even |
| Flip, 5 bps | +2,068% | |
| Flip, 10 bps | +69% | |
| **Go flat, 2 bps** | **+11,542%** (61.5%/yr, −39% DD) | |
| Held, 2 bps | +10,250% | |

- **Trades:** go flat at top 5 needs about 1,300 orders a year (about 5 a day): about 628 flat name-days a year, 57% of them
  stopped out before the close. Top 10 doubles that.
- **Checks:**
  - Monthly held returns vs Alpaca adjusted daily closes: median difference 0.03–0.04%.
  - Rank lag 0 → 1 and signal-bar → next-bar fills don't lower the results, so the pick has no look-ahead benefit.
- **Data fixes behind these numbers:**
  - Splits: the 5-min SIP cache isn't split-adjusted. `auto_splits.py` finds the steps in log(raw / adjusted close) that
    persist over 10 sessions; a manual table covers FI, AZN, NLOK and QRTEA.
  - Partial sessions: the old bars dropped any session with a missing 5-min slot, about 15,000 name-days. `bars_v2` keeps
    them (forward-filled, with a flag for whether the 09:30 bar traded).
  - Gaps: the overnight move is set to 0 across a data gap longer than 5 days.

## 2. Point-in-time Nasdaq-100 (`UNIVERSE=pit`)

`alpha_tech_tracker/research/index_membership.py` gives the Nasdaq-100 members on each month-end (data to 2026-10-09;
refresh with `python -m alpha_tech_tracker.research.index_membership refresh`). 5-min bars were fetched for the 95 former
members.

| 2017–2026, top 5 | Total | CAGR | Max DD |
|---|---|---|---|
| Today's list, held | +10,250% | | |
| **Point-in-time, held** | **+224%** | 12.6% | −71% |
| Point-in-time, go flat 2 bps | +157% | 10.0% | |
| QQQ | +440% | 18.7% | |

**Who joined:** 94 additions since 2017 (89 companies). Of the 79 first-time joiners, 54 had been listed more than 3 years,
15 were recent IPOs and 10 spin-offs or new listings. They had gained a median +35% over 6 months and +80% over 12 months
before joining, and 63 of 79 were already in the liquid mid-cap pool.

**2026 joiners:** WMT (Jan 20), SNDK (Apr 20), LITE (May 18), ALAB / CRWV / NBIS / RKLB / TER (Jun 22), HONA (Jun 29),
SPCX (Jul 7), MRNA (Oct 9, re-added after leaving in Dec 2024). Removed: AZN, TEAM, CSGP, CHTR, CTSH, INSM, VRSK, ZS, EA,
KHC, WBD.

### Where the 2026 hindsight gain came from (`hindsight_attrib_2026.py`)

The hindsight book (today's list, top 10, go flat) made +133% in 2026. Picks that weren't members yet contributed about
+156 points; the members already in the index lost about 23 between them.

| Name | Joined | Points of the +133% | Months picked before joining |
|---|---|---|---|
| MRNA | Oct | +53 | 6 of 8 (Aug +149% on the Aug 19 news gap) |
| SNDK | Apr | +27 | 4 of 11 (Jan +123%) |
| ALAB | Jun | +20 | 4 of 6 |
| NBIS | Jun | +15 | 3 of 5 |
| TER | Jun | +10 | 4 of 6 |
| LITE | May | +8 | 3 of 3 |
| CRWV / RKLB / SPCX | Jun / Jun / Jul | −8 / −5 / −1 | |

Most of these runs (ALAB +76% and NBIS +48% in April, SNDK in January) came months before the announcement.

### Hindsight gain by year (`runs_hind/`, today's list minus the month-end list, points)

| Book | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|
| Top 5 go flat | +3 | +34 | +9 | −11 | +24 | +26 | +48 | +165 | +170 | +134 |
| Top 10 go flat | +19 | +12 | +5 | −4 | +32 | +10 | +42 | +96 | +104 | +126 |
| Top 5 held | +11 | +15 | +12 | −18 | +31 | +13 | +37 | +224 | +100 | +194 |
| Top 10 held | +26 | +5 | +11 | −5 | +26 | +6 | +43 | +124 | +72 | +122 |

Small to 2022, then 100–200 points a year: the nearer the year, the more of today's list is recent joiners.

### 2025, top 5 held (`attrib.py RUN.csv 2025`)

Hindsight +121% vs month-end list +21%. Non-members at the time contributed about +123 points: LITE +33, SNDK +31, STX
+19, RKLB +18, NBIS +16, WDC +11 (the late-2025 memory / storage run: SNDK, STX, WDC, LITE in October–November). Adding
trend_q + young5 makes +32%: its candidates were mostly quantum / nuclear names (RGTI +13, QUBT −13, IONQ −7, OKLO) plus
GEV +15 (young5) and RKLB +14 (trend_q); STX, LITE and SNDK (until December, via young5) were never candidates.

## 3. Expanding the list with mid caps (`UNIVERSE=exp:FILTER:K`)

Each month-end, the point-in-time list plus the top K of a filter applied to the **liquid pool**: the 500 most liquid
stocks (63-session median dollar volume) priced ≥ $5 that aren't in the Nasdaq-100 that day, including delisted names
(Alpaca inactive assets, historical securities list). Filters use only daily data up to the month-end (one consistent
Alpaca `Adjustment.ALL` panel).

| Filter | Rule |
|---|---|
| r6 / r12_1 | 6-month return / 12-month return skipping the last month |
| dvsurge | 63-session / 252-session median dollar volume |
| high_r6 | within 5% of the 252-session high, by 6-month return |
| ndx_next | Nasdaq-listed, top 100 non-members by market cap, by r12_1 |
| ndx_next_cap | the same 100, by market cap |
| cap5 | market cap ≥ $5B, by r12_1 |
| volcap | daily volatility ≤ 5%, by r12_1 |
| **trend_q** | above the 200-session average, by **r12_1 ÷ 63-session daily volatility**; needs 253 sessions of history |
| combo | cap5 + volcap + above the 200-session average |

The final top 10 is still chosen by the drive ranking, so a filter only decides who is eligible.

### Choose on 2017–21, test on 2022–26 (`eval_expansion.py`, top 10, 2 bps a side + 2 bps re-pick)

| Universe | Book | 2017–21 CAGR | 2017–21 DD | 2022–26 CAGR | 2022–26 DD |
|---|---|---|---|---|---|
| QQQ | buy and hold | 27.4% | −28% | 10.2% | −35% |
| **pit + trend_q 20** | go flat | **41.0%** | −37% | **16.1%** | −40% |
| pit + r6 20 | go flat | 39.5% | −36% | 12.2% | −44% |
| pit + dvsurge 20 | go flat | 38.8% | −40% | −0.8% | −52% |
| pit + r12_1 20 | go flat | 38.1% | −45% | 18.9% | −42% |
| pit + combo 20 | go flat | 34.4% | −41% | 21.5% | −39% |
| pit + volcap 20 | go flat | 33.4% | −45% | 22.6% | −41% |
| pit + ndx_next 20 | go flat | 29.6% | −39% | 20.8% | −43% |
| pit alone | go flat | 17.6% | −36% | −1.1% | −42% |
| **pit + trend_q 20** | held | 39.7% | −35% | 13.3% | −51% |
| pit alone | held | 20.2% | −32% | −0.2% | −48% |

- trend_q was first in both books on 2017–21 and beats QQQ by 6 pts/yr out of sample at a slightly deeper drawdown.
- 13 of 14 variants beat the point-in-time list alone in 2022–26, so adding mid caps works in general, not just one
  lucky filter.
- In-sample rankings don't hold: dvsurge was third and lost money after; the best 2022–26 filters (volcap, combo,
  ndx_next) were mid-pack before. Switching to them now would be hindsight.
- Go flat beats held out of sample (+2.8 pts/yr, −40% vs −51% drawdown).

### How many trend_q names to add

| pit + trend_q top K, go flat | 2017–21 CAGR | 2022–26 CAGR | 2022–26 DD | 2026 |
|---|---|---|---|---|
| K = 5 | 27.3% | 3.1% | −44% | +10.2% |
| K = 10 | 31.4% | 14.0% | −41% | +22.6% |
| **K = 20** | **41.0%** | **16.1%** | −40% | +18.7% |

More candidates help: the drive ranking needs a wide pool to choose from. K above 20 is untested (needs more 5-min data).

### trend_q weakness

Dividing by volatility lets in stocks pinned by a pending cash takeover: on 2026-11-30, TECH ranked first with +13% and
0.12% daily volatility. It rarely reaches the final 10 (its drive score is near zero) but wastes a candidate slot. A
volatility floor (e.g. max(vol, 1%)) or a minimum r12_1 would fix it; untested.

## 4. Watchlists: adding names before the index does (`+watch`)

`top5_flip_sim.py` takes a watchlist file (`ticker, added, removed, reason`); a name is eligible on ranking days from
`added` up to `removed`, and still has to rank in the top N.

### The user's watchlist (2026 only)

`watchlist.csv`: SNDK from 2025-12-31 (strong 2025 trend after the spin-off), MRNA from 2026-08-20 (after the Aug 19
+178% news gap).

| 2026, top 10 | Held | Go flat | Go flat DD |
|---|---|---|---|
| pit alone | +7% | +6% | −35% |
| **pit + watchlist** | **+31%** | **+29%** | −35% |
| pit + trend_q | +12% | +19% | −39% |
| pit + trend_q + watchlist | +37% | +36% | −35% |

SNDK picked from January instead of May is almost all of it (January +24.4% vs +11.8%, April +28.8% vs +21.2%). MRNA added
after its gap adds about 1 point: the move was the gap. Both names were chosen knowing the outcome, so this is an upper
bound; keep adding names with the date of the decision so the file can be tested fairly later.

### Adding joiners when Nasdaq announces them (`watch_announce10.csv`)

Joiners eligible 10 days before their join date. The pick happens only at month-ends, so only 7 of 98 joins since 2017
had a month-end in between (CEG, GEHC, JBHT, MRNA, NXPI, SPCX, VSNT). 2017–2026 only two months changed (Nov 2018 NXPI
+0.3 pt, Oct 2026 MRNA −0.2 pt). No effect.

### Rule-based watchlists (`build_watch_rules.py`, `eval_watch.py`)

From the same liquid pool, daily data up to the scan day; a name is added the session after the signal and kept 6 months.

| Rule | Signal | Names 2016–26 |
|---|---|---|
| gap20 / gap35 / gap50 | daily return ≥ 20 / 35 / 50% on ≥ 3× the 63-session median dollar volume | 292 / 82 / 19 |
| young5 / young10 | each month-end, names listed 63–252 sessions, above their 50-session average, top 5 / 10 by return since listing ÷ volatility | 138 / 167 |

young catches SNDK from 2025-11-03 (+454% since listing); trend_q can't see it (needs 253 sessions). gap20 catches SNDK
on 2026-01-07; all gap rules catch MRNA on 2026-08-20. 407 missing 5-min windows (166 names) were fetched for these.

| Go flat, top 10 | 2017–21 CAGR | 2022–26 CAGR | 2022–26 DD | 2026 |
|---|---|---|---|---|
| pit alone | 17.6% | −1.1% | −42% | +6.3% |
| pit + young5 | 19.8% | 5.0% | −43% | +19.3% |
| pit + gap50 | 15.7% | −0.2% | −42% | +10.6% |
| pit + gap20 | 6.1% | 5.1% | −50% | +20.1% |
| **pit + trend_q 20** | **41.0%** | 16.1% | −40% | +18.7% |
| pit + trend_q + young5 | 36.8% | 18.5% | −42% | +19.8% |
| pit + trend_q + gap50 | 36.1% | 17.1% | −41% | +27.2% |
| pit + trend_q + gap35 | 31.1% | 12.6% | −53% | +26.4% |
| pit + trend_q + gap20 | 18.2% | 5.8% | −51% | −0.4% |

- On the point-in-time list alone, young5 is best on 2017–21 and holds out of sample.
- On trend_q, chosen strictly on 2017–21, no watchlist is added (every rule lowered 2017–21). After 2021 young5 adds
  2.4 pts/yr, within noise.
- Gap rules catch one-off news jumps that mostly fade; gap50 fires too rarely to judge (19 names).

## 5. Against the top-15 paper default

Paper default = top-15 Large book with breakout slots, the doubler switch to the start-of-year top 7 caps, and the market
cash rule, 10 bps (`research/docs/paper_default_tuning_2005_2026.md`).

| 2017–2026 | CAGR | Worst drawdown | Worst year |
|---|---|---|---|
| **Top-15 paper default** | **33.6%** | **−23%** | −8% (2022) |
| Top-10 paper default | 36.1% | −24% | −11% (2022) |
| Drive: pit + trend_q 20, go flat | 28.1% | −47% | −33% (2022) |
| Drive: pit + trend_q 20 + young5, go flat | 27.4% | −55% | −35% (2022) |
| Drive: pit alone, go flat | 7.9% | −49% | −34% (2022) |
| QQQ (price only) | 18.5% | −36% | −34% (2022) |

| % | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|
| Top-15 default | 21 | 7 | 24 | 86 | 13 | −8 | 77 | 66 | 41 | 38 |
| Drive + trend_q | 20 | 21 | 62 | 48 | 61 | −33 | 26 | 53 | 36 | 19 |
| QQQ | 30 | −3 | 37 | 45 | 29 | −34 | 55 | 27 | 20 | 5 |

- Top-N wins 7 of 10 years, every year since 2022. The drive book wins 2018, 2019 and 2021.
- Most of the drawdown gap is 2022: the paper default's cash rule moved it to T-bills; the drive book has no market filter.
- The comparison favors the drive book: it is costed at 2 bps a side (the paper default at 10 bps) while trading ~2,600
  orders a year at top 10, and its filter was chosen on 2017–21.
- A 50/50 yearly mix: 31.3%/yr, worst year −21%; no better than the paper default alone.

## 6. Fixing trend_q's score (`build_expansion_v3.py`, `runs_watch_eval/eval_tqv_top*.csv`)

trend_q divides the 12-month return by volatility, but return grows faster than volatility, so the most extreme names
(RGTI, QBTS, IONQ, QUBT, OKLO) fill the candidate slots. Variants (all floor volatility at 1%, keep the 200-day test):
tq_log = log(1 + r12_1) / vol, tq_cap = min(r12_1, 150%) / vol, tq_sharpe = mean / std of 252 daily returns,
tq_cap5b = trend_q among market cap ≥ $5B. 2 bps a side + 2 bps re-pick.

| Top 10, go flat | 2017–21 | 2022–26 | 2022–26 DD | 2025 | 2026 |
|---|---|---|---|---|---|
| **trend_q** | **41.0%** | 16.1% | −40% | +36% | +19% |
| trend_q + young5 | 36.8% | 18.5% | −42% | +40% | +20% |
| tq_sharpe | 36.5% | 16.0% | −45% | +60% | +20% |
| tq_sharpe + young5 | 33.2% | 20.0% | −43% | +60% | +17% |
| tq_cap5b | 25.0% | 19.9% | −41% | +55% | +28% |
| tq_cap5b + young5 | 26.3% | 22.0% | −42% | +49% | +33% |
| tq_log | 26.4% | 12.5% | −40% | +56% | +18% |
| tq_cap | 25.7% | 8.2% | −40% | +23% | +13% |

2025, top 5 held: trend_q +18% (+ young5 +32%), tq_log +69% (+77%), tq_sharpe +70% (+59%), tq_cap5b +48%, tq_cap +29%.

- Capping returns backfires: tq_cap swaps the volatile names for steady large trends (NET, BNY, GE, HWM) and is the
  weakest out of sample. The drive ranking earns on high-volatility names.
- Every variant lowers 2017–21, so by the selection rule trend_q stays. The better 2022–26 variants would be chosen with
  hindsight (the same pattern as dvsurge / volcap in section 3).
- Top 5 is unstable: young5 moves 2017–21 by 10–17 points for every score; 2026 ranges from +7% to +89%. Use top 10.
- None of them surfaced STX or LITE in late 2025.

## 7. Costs, the market cash rule and blending with the paper default (`drive_cash_cost.py`, `runs_cash_cost/`)

The chosen book (month-end list + trend_q 20 + young5, top 10) at 2 / 5 / 10 bps a side (also on the re-pick), with
and without the market cash rule (`research/cash_rule.py`: state on each QQQ close, acted on the next session; T-bills
while out; a switch pays the cost on the whole book). 2017 – Dec 11 2026.

| Book | Cost | CAGR / max DD | + cash rule |
|---|---|---|---|
| Go flat | 2 bps | 27.4% / −55% | 28.5% / −45% |
| Go flat | 5 bps | 17.2% / −60% | 19.5% / −48% |
| Go flat | 10 bps | 2.1% / −68% | 5.9% / −54% |
| Held | 2 bps | 26.4% / −70% | 27.9% / −53% |
| **Held** | **5 bps** | 25.4% / −71% | **26.9% / −54%** |
| Held | 10 bps | 23.7% / −71% | 25.1% / −55% |
| trend_q alone, go flat | 2 bps | 28.1% / −47% | 29.7% / −33% |

Held + cash rule at 5 bps by year: 2017 +21, 2018 +4, 2019 +22, 2020 +104, 2021 +6, 2022 −19 (−50 without), 2023 +27,
2024 +85, 2025 +38, 2026 +24.

- Go flat trades ~2,600 orders a year at top 10: each basis point costs ~3.4 points a year. Its picks (volatile mid caps)
  likely cost 5–15 bps at 09:35, so held is the practical version.
- The cash rule fired 21 times since 2017 (363 of 2,500 days out). It adds 1.5–4 points a year and cuts the worst drop by
  10–17 points, almost all from 2022; a two-week exit in June 2019 cost ~20 points that year. It has been in cash since
  2026-11-05.

**Blend with the top-15 paper default** (daily series regenerated with `paper_default_tuning/scripts/topn_test.py`;
monthly rebalanced; paper default alone 33.6% / −22.7%, 2017 – Dec 8 2026):

| Drive share | Held + cash, 5 bps | Held + cash, 10 bps | Go flat + cash, 2 bps |
|---|---|---|---|
| 10% | 33.1% / −23.5% | 32.9% / −23.6% | 33.3% / −22.2% |
| 20% | 32.6% / −25.5% | 32.2% / −25.7% | 32.9% / −23.0% |
| 30% | 32.0% / −28.1% | 31.5% / −28.4% | 32.5% / −24.0% |
| 50% | 30.8% / −34.3% | 29.9% / −35.0% | 31.6% / −27.7% |

Daily correlation 0.68 (monthly 0.80): both are momentum books. At the paper default's worst point (April 2020) the
drive book was down 19%; in 2022 it fell further (−19% vs −8%). No blend helps.

## 8. The IBD 50 as a universe (`eval_ibd50.py`, `runs_ibd50/summary.csv`)

**Data:** IBD keeps no archive, but FFTY (Innovator, now CapForce IBD 50 ETF) holds the IBD 50 and its quarterly SEC
holdings reports give the list on each report date. 26 lists, Apr 2020 – Jul 2026 (quarter ends Jan / Apr / Jul / Oct),
635 names, saved with a loader in `alpha_tech_tracker/research/ibd50_lists.py` (data `research/data/ibd50_lists.csv`,
tests `tests/unit/test_ibd50_lists.py`; refresh needs `SEC_USER_AGENT`). The fund moved to the Capital-Force ETF Trust
(CIK 2104659) after Apr 24 2026; the Apr 30 2026 list comes from its semiannual report (names mapped by hand, no weights).
Each list is eligible from its report date to the next (`build_ibd50_watch.py` → `watch_ibd50.csv`).

May 2020 – Oct 2026; held 5 bps a side, go flat 2 bps:

| Book | Version | CAGR | Max DD |
|---|---|---|---|
| Top-15 paper default (same window) | 10 bps | **45.3%** | **−22%** |
| pit + trend_q + young5 | held + cash rule | 36.8% | −54% |
| pit + trend_q + IBD 50 | held + cash rule | 34.5% | −46% |
| pit + trend_q + IBD 50 | go flat + cash rule | 33.5% | −40% |
| QQQ | buy and hold | 19.4% | −36% |
| pit + IBD 50 | held + cash rule | 17.8% | −48% |
| IBD 50 alone, drive top 10 | go flat | 14.2% | −59% |
| IBD 50 alone, drive top 10 | held | 7.4% | −69% |
| IBD 50, all names equal weight | held | 6.2% | −50% |
| FFTY (2021 – Oct 2026) | buy and hold | −3.7% | −61% |

| Held + cash rule, % | 2020* | 2021 | 2022 | 2023 | 2024 | 2025 | 2026* |
|---|---|---|---|---|---|---|---|
| pit + trend_q + young5 | 101 | 6 | −19 | 27 | 85 | 38 | 38 |
| pit + trend_q + IBD 50 | 75 | 60 | −22 | 19 | 49 | 25 | 42 |
| pit + IBD 50 | 45 | 18 | −27 | 23 | 31 | 22 | 17 |
| IBD 50 alone, top 10 | 62 | 19 | −40 | −5 | 47 | 3 | −2 |
| QQQ | 43 | 27 | −33 | 54 | 25 | 20 | 12 |

\* 2020 from May; 2026 to Oct 30.

- The list on its own lags the market: names are often late in their run when listed, and a quarterly snapshot is up to
  3 months stale. FFTY itself lost money while QQQ rose ~70%.
- As trend_q's watchlist instead of young5 it is a wash: big 2021 (+60% vs +6%), weaker 2024–25, shallower drawdown.
- Limits: quarterly snapshots of a weekly list (weekly updates untested); FFTY's 2020 bars didn't download; SNDK was never
  on a quarter-end list.

## What this means

- **Keep the top-15 paper default as the main strategy.** The drive book doesn't replace it or add to it as tested.
- **Never trust a backtest whose universe is today's index list.** For the drive book, that list was worth about
  +10,000 points over 10 years.
- **If the drive book is run at all:** point-in-time Nasdaq-100 + trend_q top 20 (+ young5), top 10, **held + cash
  rule** (go flat needs ~2 bps costs); keep `watchlist.csv` with dated entries. It does not improve the paper default as
  a sleeve, so there is no case for running it beside it.
- **To diversify the paper default, look for a book that is not momentum** (one that makes money in rotating, mega-cap-led
  years like 2017 and 2023); a second momentum book adds drawdown, not return.

## Caveats

- **Costs:** 2 bps a side is a guess; real spreads weren't measured (Alpaca has no historical quotes on this plan).
- **Filter choice:** trend_q is the best of 14 variants on 2017–21, so its 2017–21 numbers are inflated; only 2022–26 is
  out of sample.
- **Data:** about 6% of the business days in watchlist windows have no 5-min bars (holidays and pre-listing dates mostly);
  9 expansion windows were empty (CA, CBS, DNKN, ABMD, DVMT, HRC, RICE, VAL). Membership data ends 2026-10-09.
- **Shorting isn't needed for go flat**, but the flip numbers assume shares can be borrowed intraday.
- **Benchmark fix:** `eval_expansion.py` and `eval_watch.py` first loaded QQQ from `bars/` (starts Oct 2018); fixed to
  `bars_v2/`. QQQ 2017–21 is 27.4%/yr, not 26.7%; no conclusion changed.

## Next steps

- [x] Add the market cash rule to the drive book (section 7: +1.5–4 pts/yr, −10–17 pts drawdown)
- [x] Rerun the chosen book at 5 and 10 bps a side (section 7: go flat fails, held holds)
- [x] trend_q score variants with a volatility floor (section 6: none chosen)
- [ ] trend_q with K = 30 / 50
- [ ] IBD 50 lists before 2020 (FFTY's N-Q / N-CSR filings, 2015–2019) and weekly snapshots if a source turns up
- [ ] Refresh the Nasdaq-100 membership data past 2026-10-09
