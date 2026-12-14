# Intraday buy-the-dip, same-day exits (2026, 9 + 20 tickers)

Asked 2026-12-12: find an actionable intraday buy-the-dip, no multi-day holding. Scripts in `logs/stock_pattern_20261212/`:
`dip_intraday.py` (grid), `dip_intraday_report.py`, `dip_verify.py` (matched controls), `dip_final.py` (fill strictness ×
ticker sets); outputs `dip_intraday_out.txt`, `dip_verify_out.txt`, `dip_neighbors_out.txt`, `dip_final_out.txt`,
`dip_b_gates_out.txt`, `dip_final.csv`.

## Summary

- **Best dip buy found:** on a day the stock trades above its open, rest a buy limit 0.25 ADR below the day's high
  (09:45–14:30). If it fills above the open, hold to the close (a 0.5 ADR stop changes little).
  - Original 9 tickers, low must trade 5 bps through the limit: **+45 / +35 bps a trade** (2026 H1 / H2), 26–29 bps better
    than buying any bar above the open, 9 of 9 tickers beating that control, 11 of 12 months positive.
  - 20 new high-range tickers (picked on 2025-H2 range, never used to choose the rule): still beats the control (+13 /
    +10 bps, 14–15 of 20 tickers), **but loses in H2 in absolute terms (−26 bps)**, when those names fell and every long
    entry lost.
- **It depends on limit fills.** On the new tickers its edge over the control is +25 / +28 bps if a touch fills, +12 / +14 with
  a 5 bps trade-through, +4 with 10 bps. The real fill rate at the level is the main unknown.
- **Everything else failed out of sample or on fills:** the rising 5-min MA20 touch with a 60-minute exit (looked like
  +12 bps on 9 of 9 tickers) was a fill artifact. The old code filled at the previous bar's MA20 even when the low never
  reached it; corrected it's +5 bps, no better than its control, and negative with any trade-through. The VWAP and MA20 touches on up days,
  0.5 ADR dips, dips from the open, gap-fill to yesterday's close, buying the dip bar's close ("knife"), and waiting for a
  green confirmation bar all failed on the new tickers.
- **No context filter fixes the down months.** QQQ up at entry helps on the 9 tickers, not the 20. The 2-week trend and daily
  MA20 filters flip sign between the two sets. The 5-min MA20 > MA50 filter helped in H2 on both sets but not in H1.

## Grid

All long, 2026-01-02 to 2026-12-11, first occurrence 09:45–14:30, cost 2 bps round trip, calibrate H1, validate H2.

| Part | Variants |
| --- | --- |
| Dip | low 0.25 / 0.5 / 0.75 ADR below the day's high so far; 0.25 / 0.5 ADR below the open; touch of VWAP after a close above it; touch of the rising 5-min MA20 after a close above it; touch of yesterday's close on a gap-up day |
| Entry | `knife` dip bar's close; `limit` resting at the dip level (filled at the level, or the bar's open if it opened below; `TT_BPS` = required trade-through); `green` first green bar closing above the previous bar's high within 12 bars |
| Stop | 0.3 / 0.5 ADR below entry; dip low − 0.1 ADR (green only); none. Checked on 5-min closes, filled at the close |
| Exit | 16:00 close; give-back trail (35% once ahead 0.3 ADR); +0.5 ADR limit target; 60 minutes |
| Flags | 10-session return > 0; yesterday above the daily MA20; 5-min MA20 > MA50; QQQ above its open; entry by 11:00; entry above the day's open |
| Controls | Same-bar: a long from the same bar with the same stop / exit, averaged over every session of that ticker and half. Matched: the same, only on bars meeting the condition (above the open; above a rising MA20) |

Across all 2,000+ ungated configs, 69% were positive in H1 and 8% in H2 (H1 was a strong tape); rank correlation H1 vs H2
+0.28 (+0.42 on excess over the same-bar control).

## Results for the candidates (5 bps trade-through)

| Candidate | Set | n H1 / H2 | bps H1 / H2 | vs matched control H1 / H2 | Tickers beating control |
| --- | --- | --- | --- | --- | --- |
| Up day, limit 0.25 ADR below high, close | 9 | 472 / 414 | +56.1 / +30.4 | +27.5 / +27.9 | 9/9 |
| same, 0.5 ADR stop | 9 | 472 / 414 | +45.0 / +34.8 | +25.6 / +28.7 | 9/9 |
| Up day, limit 0.25 ADR below high, close | 20 new | 988 / 931 | +56.8 / −31.7 | +11.9 / +13.8 | 14/20 |
| same, 0.5 ADR stop | 20 new | 988 / 931 | +48.1 / −26.0 | +12.8 / +9.5 | 15/20 |
| Up day, limit 0.5 ADR below high, close | 20 new | 437 / 352 | +42.3 / −39.3 | +0.4 / −10.4 | 10/20 |
| Up day, VWAP touch limit, close | 20 new | 1,000 / 978 | +35.5 / −42.7 | −8.8 / +1.6 | 8/20 |
| Up day, MA20 touch limit, close | 20 new | 1,039 / 919 | +28.3 / −45.7 | −5.0 / −22.6 | 5/20 |
| MA20 touch limit, 60 minutes (no gate) | 9 | 933 / 836 | −0.1 / +0.2 | −1.2 / −4.5 | 5/9 |
| MA20 touch limit, 60 minutes (no gate) | 20 new | 2,018 / 1,844 | +0.6 / −3.0 | −6.8 / −4.5 | 8/20 |
| Up day, 0.25 ADR below high, knife, close | 20 new | 1,095 / 976 | +42.0 / −36.3 | −0.5 / +9.7 | 11/20 |
| Up day, 0.25 ADR below high, green bar, close | 20 new | 1,056 / 970 | +61.4 / −34.8 | +16.6 / +5.3 | 14/20 |

Fill strictness for the main candidate (0.5 ADR stop), edge over the matched control H1 / H2:

| Trade-through | 9 tickers | 20 new |
| --- | --- | --- |
| 0 bps (touch fills) | +38.2 / +36.7 | +25.9 / +23.2 |
| 5 bps | +25.6 / +28.7 | +12.8 / +9.5 |
| 10 bps | +19.6 / +17.5 | +4.7 / +0.4 |

New tickers: ONDS IREN QBTS RGTI AAOI OKLO APLD BE ASTS RKLB IONQ CRCL NBIS ALAB CRDO MP HIMS RDDT CLS LITE (top 20 by median
2025-H2 daily range, excluding the 9 and any with a 2026 split jump).

### Second filters on the main candidate (0.5 ADR stop, 5 bps trade-through), bps H1 / H2

| Filter | 9 tickers | 20 new |
| --- | --- | --- |
| none | +45.0 / +34.8 | +48.1 / −26.0 |
| QQQ above its open at entry | +64.9 / +51.8 | +45.5 / −20.2 |
| QQQ below its open | +15.7 / +7.9 | +52.8 / −34.4 |
| 10-session return > 0 | +35.2 / +35.9 | +44.6 / −75.7 |
| 10-session return ≤ 0 | +57.8 / +33.8 | +52.1 / +3.4 |
| yesterday above daily MA20 | +50.4 / +51.0 | +37.2 / −73.3 |
| 5-min MA20 > MA50 at entry | +41.5 / +54.1 | +45.5 / −1.7 |
| 5-min MA20 ≤ MA50 | +53.1 / +1.8 | +54.0 / −60.8 |

## What this means

- Within an up day, a resting limit at a shallow pullback (0.25 ADR off the high) is a better long entry than buying
  at other times, on 23–24 of 29 tickers. It's an entry method, not a direction call: in a falling tape for the stock it
  still loses.
- The edge is in the fill price. Before building anything, paper-trade the resting limit (0.25 ADR below the running high once
  the stock is above its open) to measure how often it really fills at the level and what the trade-through looks like.
- Deeper dips, MA / VWAP touches, and confirmation bars don't add anything; trend filters from the daily chart don't
  pick the good months.

## Caveats

- 2026 only; H1 was a strong tape for these names and H2 a weak one for the 20 new tickers.
- The 9 tickers are hindsight picks; the 20 new ones are picked on 2025-H2 range (still today's listed names).
- 2 bps cost; with 10 bps the 9-ticker result is still about +25–35 bps but the new-ticker edge over the control is near 0.
- The main candidate came from about 1,800 gated configs; the new-ticker check is the real test, and it passed only relative to
  the control.
