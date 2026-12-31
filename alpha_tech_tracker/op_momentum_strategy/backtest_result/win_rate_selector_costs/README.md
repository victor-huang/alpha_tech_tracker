# Win-rate selector: daily results at three trading costs, 2020–2026

`daily_2020_2026.csv`: one row per session and cost, 2020-01-02 to 2026-12-24 (1,755 sessions, run 2026-12-25). Results and what
they mean: [`WIN_RATE_SELECTOR_BACKTEST.md`](../../research/ticker_selection/WIN_RATE_SELECTOR_BACKTEST.md), section "Costs, the
current stop, and return on deployed capital".

| Column | Meaning |
|---|---|
| `cost_bps` | Round-trip cost: 5, 8 or 10 bps, each a replay of its own |
| `day` | Session |
| `trades` | Trades that day, 0 = none |
| `pnl` | The day's P&L after costs, in $ |
| `deployed` | The most money open at once that day, in $ |
| `entries` | Sum of all entries that day, in $ |

**Dollars are scaled to $1,000 per signal;** percentages don't depend on the scale.
Return on deployed = sum of `pnl` ÷ mean `deployed` over the days with `trades` > 0. Not compounded.
