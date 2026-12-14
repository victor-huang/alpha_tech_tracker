# Buy the dip in the 2-week trend's direction, cut on a trend shift (2026, 9 tickers)

Asked 2026-12-12: if the last two weeks point up, buying the dip should make money eventually, with a stop that cuts the
loss when the trend shifts. Shorts mirror it (sell the rip in a downtrend). Scripts `logs/stock_pattern_20261212/dip_trend.py`,
`dip_book.py`; outputs `dip_trend_out.txt`, `dip_book_out.txt` (tight stops) and `dip_trend_wide_out.txt`,
`dip_book_wide_out.txt` (`WIDE=1`).

## Summary

- **The 2-week direction does not tell you which way a dip resolves.** On the 9 tickers in 2026, buying dips only in a
  2-week uptrend did no better than buying dips every day, and no better than buying the open. Selling rips in a 2-week
  downtrend lost money: in 2026 those downtrends mostly snapped back.
- **"Eventually" is a few big winners.** Swing win rates are 15–30%, and medians are negative in every variant. The
  positive averages come from a handful of runs (SNDK, MRNA's +84% news gap, AMD, MU).
- **The tight structure stop (close below the dip low) stops most trades out** and turns the idea negative after
  trimming. With only the trend-shift exit (daily close below the MA20), uptrend dip buys average +150 to +290 bps (5%
  trimmed). Dip buys with no trend filter make +30 to +76 bps, so the filter adds per trade but not in a realistic book.
- **What helped is the exit, not the entry.** One position at a time, holding a long until a daily close below the MA20
  made a median +54% per ticker in 2026 against +4% buy-and-hold, entering at the open on any day. Adding the
  2-week-uptrend filter lowered that to +35% (strong filter +2%), and buying a dip instead of the open lowered it to +20%.
  That's daily trend-following on the MA20, which belongs with the daily-book research, not an intraday pattern.

## Setup

| Item | Setting |
| --- | --- |
| Tickers | SNDK (8-for-1 split back-adjusted), META, MRNA, APP, AMD, CRWV, SNPS, MU, PLTR; MRNA's 2026-08-19 +84% gap is a real news gap (20× volume) |
| Period | 2026-01-02 to 2026-12-11, 5-min SIP bars |
| Direction, known at the open | `none` (every day, the control); `r10` = sign of the 10-session return; `strong` = 10-session return beyond 1 ADR and yesterday's close on the same side of the daily MA20 |
| Entries (long; shorts mirror) | `open` 09:35 close; `vwap` first 10:00–14:00 bar that trades to VWAP and closes back above it; `dip25` / `dip50` fall 0.25 / 0.5 ADR from the day's high, then the first green bar closing above the previous bar's high; `limit` 0.3 ADR below the open |
| Exits | `day`: stop on a 5-min close below dip low − 0.1 ADR, else the close. `swing`: same-day stop, then exit at a daily close below the dip low or the daily MA20, or after 10 sessions. `WIDE=1`: no dip-low stops, exit only at a daily close below the MA20 or after 10 sessions |
| Cost | 2 bps round trip |

## Results

### Per trade, all 9 tickers (bps; mean / median / 5%-trimmed mean)

Tight stops:

| Direction | Side | Entry | Trades | Day exit | Swing exit |
| --- | --- | --- | --- | --- | --- |
| none | long | open | 2,138 | +18.0 / −76.8 / −6.7 | +107.7 / −113.1 / −49.8 |
| none | long | dip50 | 1,512 | +11.3 / −19.6 / −2.3 | +96.6 / −120.6 / −50.8 |
| r10 up | long | open | 1,090 | +9.4 / −84.1 / −18.0 | +163.3 / −139.4 / −43.6 |
| r10 up | long | dip50 | 860 | +5.5 / −28.4 / −9.0 | +146.8 / −161.7 / −42.7 |
| strong up | long | dip50 | 626 | +10.4 / −25.3 / −4.2 | +209.1 / −171.8 / −4.9 |
| r10 down | short | dip50 (rip) | 719 | −18.2 / −45.8 / −28.7 | −125.9 / −160.7 / −167.5 |
| strong down | short | dip50 (rip) | 437 | −10.0 / −37.6 / −22.7 | −147.0 / −176.6 / −193.7 |

Wide (trend-shift exit only), swing:

| Direction | Side | Entry | Mean / median / trimmed |
| --- | --- | --- | --- |
| none | long | open | +200.2 / −54.6 / +50.1 |
| none | long | dip50 | +218.3 / −37.1 / +76.4 |
| r10 up | long | open | +333.3 / −129.0 / +152.6 |
| r10 up | long | dip50 | +360.5 / −94.8 / +197.2 |
| strong up | long | dip50 | +474.1 / −77.1 / +292.8 |
| r10 down | short | dip50 (rip) | −131.2 / −200.1 / −150.9 |
| strong down | short | dip50 (rip) | −148.1 / −283.4 / −163.0 |

The other entries (dip25, vwap, limit) fall in the same ranges; full tables in the output files.

### One position at a time per ticker, compounded 2026 return (%)

| Book | AMD | APP | CRWV | META | MRNA | MU | PLTR | SNDK | SNPS | Median | Tickers > 0 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Buy and hold | +92 | −34 | −45 | +4 | +689 | +156 | −1 | +180 | −9 | +4 | 5 |
| *Tight stops* | | | | | | | | | | | |
| Every day, open, long, swing | +97 | +30 | +4 | −11 | +348 | +80 | −2 | +623 | −17 | +30 | 6 |
| Every day, dip50, long, swing | +151 | −25 | −39 | +31 | +163 | +173 | +12 | +276 | 0 | +31 | 6 |
| Every day, dip50, long, day | +101 | +12 | −28 | +18 | +11 | +18 | +46 | +11 | −11 | +12 | 7 |
| r10 up, dip50, long, swing | +82 | −33 | −51 | +13 | +142 | +127 | +7 | +269 | +15 | +15 | 7 |
| r10, dip50, long + short, swing | −15 | −22 | −68 | −20 | +27 | +61 | −17 | +209 | +26 | −15 | 4 |
| strong up, dip50, long, swing | +84 | −16 | −29 | +7 | +120 | +77 | +6 | +65 | +26 | +26 | 7 |
| *Trend-shift exit only (WIDE)* | | | | | | | | | | | |
| Every day, open, long | +75 | +54 | −18 | +5 | +621 | +132 | −15 | +270 | −9 | **+54** | 6 |
| Every day, dip50, long | +139 | −26 | −41 | +20 | +219 | +83 | +16 | +289 | −2 | +20 | 6 |
| r10 up, open, long | +53 | +35 | −55 | −7 | +303 | +41 | +2 | +394 | +2 | +35 | 7 |
| r10 up, dip50, long | +87 | −1 | −43 | −4 | +130 | +46 | +6 | +317 | +8 | +8 | 6 |
| strong up, open, long | +49 | −16 | −35 | +1 | +203 | +121 | −15 | +280 | +2 | +2 | 6 |
| r10, open, long + short | +28 | +6 | −68 | −18 | +65 | +11 | −33 | +460 | −21 | +6 | 5 |

## What this means

- The 2-week trend direction isn't a usable chart pattern for intraday dips. Up-trend dips win about as often as any dip,
  and the selling-the-rip side loses.
- A stop tight enough to cut losses intraday stops out most trades before the trend pays; a stop wide enough to let it
  pay turns the trade into holding the stock while it is above its daily MA20.
- If the goal is to keep this idea, the part with evidence is the daily MA20 exit on a long hold. Test it as a daily
  trend rule on a point-in-time universe with the daily-book tools (`research/`), not as an intraday pattern.

## Caveats

- 2026 only; the 9 tickers are today's monitor / watch names, several of which rose a lot in 2026 (survivorship and
  hindsight favour every long rule here).
- 2 bps round trip is optimistic; the wide books hold for days, so the cost matters less there than intraday.
- Each book holds one position per ticker; equal capital per ticker, not a portfolio with a cash limit.
