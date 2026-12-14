# Short-window pattern rotation: find on 2 weeks, trade the next 2 weeks (SNDK, META, 2026)

Asked 2026-12-12: patterns change every 3–6 months or faster, so find the 5-min chart pattern in the last 2 weeks and
trade it for the next 2 weeks; 1 bp cost; focus on 2026. Scripts `logs/stock_pattern_20261212/wf_short.py`,
`wf_check.py`; outputs `wf_SNDK_out.txt`, `wf_META_out.txt`, `wf_check_SNDK_out.txt`, `wf_check_META_out.txt`.

## Summary

- **No pattern persists from one 2-week block to the next.** The rule chosen changes almost every block, and the
  in-sample winners (+150 to +400 bps a trade on SNDK, +40 to +140 on META) average about 0 on the next block once a
  random eligible rule is subtracted.
- **SNDK: the rotation makes money, but only because it follows SNDK's 2–4-week trend.** Top 5 rules from the last 20
  sessions: +29 bps a trade (t 1.6 over 24 blocks). Taking the *worst* 5 rules and trading them the other way makes
  about the same (+27 to +31). Simply trading the direction of the last 20 sessions at 09:35 makes +35. The picks were
  long in the up stretch (Jan–Jun) and short in the down legs (late Jul, Nov). The opening drive both ways made +65 bps a
  trade over the same sessions with no selection at all.
- **META: every variant loses in 2026** (−3 to −28 bps a trade), and the short-window rank correlation is negative
  (−0.10 at 10 sessions): META's last-2-weeks winners tend to lose the next 2 weeks. Trading them the other way loses too
  (−11 bps).
- **The shorter window is slightly better on SNDK** (rank correlation +0.04 / +0.09 / +0.02 / +0.04 / +0.05 at 10 / 20 /
  40 / 60 / 120 sessions), in line with patterns that last weeks rather than months. But it's small, and on SNDK it is the
  trend again.
- **A bigger rule menu makes it worse.** With 2 weeks of history (≤ 10 trades per rule), the best of ~22k one- and
  two-condition rules is luck: −4 to −36 bps a trade for the top 1–5.

## Method

| Item | Setting |
| --- | --- |
| Tickers | SNDK (8-for-1 split back-adjusted), META |
| Test | 2026-01-02 to 2026-12-11, 24 blocks of 10 sessions; lookbacks may reach into 2025 |
| Rules | The SNDK study's features (5-min and daily MA8/20/50/200, VWAP, opening range, range position, momentum, compression, candle, volume, gap, prior day, QQQ). 106 single-condition bins, 5,446 two-condition pairs, × long / short × trail / hold-to-close exit |
| Causal bins | Each day's tercile cut points come from the previous 120 sessions |
| Trade | The rule's first trigger of the day; stop 0.3 ADR on 5-min closes; cost 2 bps round trip (1 bp a side) |
| Selection | Every 10 sessions: rules with ≥ 4 / 6 / 10 / 12 / 20 trades in the last 10 / 20 / 40 / 60 / 120 sessions, ranked by mean; top K (1, 5, 20) with a positive mean, traded the next 10 sessions, each trade one equal slot |
| Control | All eligible rules' forward mean (picking a rule at random) |

## Results

### Single-condition menu, 2026, forward bps a trade (2 bps cost)

| Lookback | SNDK top 1 | SNDK top 5 | SNDK top 20 | SNDK control | META top 1 | META top 5 | META top 20 | META control |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 10 sessions | +40.5 | +27.1 | +5.2 | −2.6 | −6.2 | −8.6 | −10.2 | −3.0 |
| 20 | +33.3 | +29.1 | +17.8 | −2.7 | −6.8 | −3.1 | −12.3 | −3.1 |
| 40 | +16.5 | +6.0 | +5.2 | −2.5 | −8.7 | −13.4 | −14.8 | −3.0 |
| 60 | −1.5 | −8.1 | −1.1 | −2.6 | −20.6 | −12.9 | −8.2 | −3.0 |
| 120 | −48.0 | +19.2 | +15.7 | −2.9 | −14.6 | −6.0 | −2.6 | −2.9 |

Single + pair menu (~22k rules), top 5: SNDK −13.2 / −23.6 / −18.1 / +1.8 / +41.2, META −3.6 / −4.2 / −9.4 / −27.7 /
−7.3 bps (10 / 20 / 40 / 60 / 120 sessions). Full tables in `wf_SNDK_out.txt` and `wf_META_out.txt`.

### What the SNDK result is made of (`wf_check.py`)

Forward bps a trade, 2026 (t-stat over the 24 per-block means):

| Lookback | Top 5 | Worst 5 traded the other way | Last-L-sessions trend direction at 09:35, hold | Opening drive both ways (reference) |
| --- | --- | --- | --- | --- |
| 10 | +27.1 (t 0.9) | +30.7 (t 1.3) | +27.1 (t 1.1) | +64.9 |
| 20 | +29.1 (t 1.6) | +27.3 (t 0.8) | +35.4 (t 1.4) | +64.9 |
| 40 | +6.0 (t 0.1) | −2.6 (t 0.5) | +27.8 (t 1.0) | +64.9 |

The top picks' long share tracked the trend: 80–100% long in the Jan–Jun blocks with a rising 20-session trend, 0% long in
the late-Jul, Aug and Nov–Dec down legs. The rule names (gap low, prior close location, MA distance, prior range…) change
every block; what repeats is the direction. The block-by-block picks are listed in `wf_check_SNDK_out.txt`.

META, same check: top 5 −3.1 (t −0.2), worst 5 reversed −10.6 (t −1.8), trend direction −16.3 (t −2.1) at 20 sessions.

## What this means

- Over 2–4 weeks, what persists on SNDK is the direction of the trend, not a chart pattern. Any rule that trades that
  direction looks like a "pattern that works", which is why both the best rules and the reversed worst rules make money.
- Selecting patterns doesn't beat the plain opening drive (+65 bps, no selection), so it isn't worth building as an
  engine for SNDK; META has nothing to select.
- If patterns do change every few weeks, 10 sessions is too little data to see which one is current: each rule has at most
  10 trades, and with 106–22k candidates the best in-sample record is mostly noise.

## Caveats

- One year, two tickers, 24 blocks; t-stats ≤ 1.6.
- 2 bps round trip is optimistic for SNDK (5 bps a side ≈ live fills); at 10 bps every number above drops by 8 bps.
- Each trade is one equal slot; trades from different picks can overlap in time.
