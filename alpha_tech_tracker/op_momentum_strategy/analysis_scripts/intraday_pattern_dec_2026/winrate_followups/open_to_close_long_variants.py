"""Long side of open_to_close_by_winrate.py: buy at 09:35 (first 5-min bar close), sell at the close (or 10:30 / 12:00),
19-ticker win-rate pool, $10k a trade. Prints net (5 bps a side) and gross P&L for all 19, top-N by 20d EOD win rate,
first-bar-green filters, and the bottom-5 short, by period (2025 / 2026 Jan-Sep 10 / Sep 11-Dec 11).
Reads short_rows.csv (written by open_to_close_by_winrate.py; short_* columns already carry 2 x 5 bps)."""
import os

import pandas as pd

S = os.getcwd() + "/"
df = pd.read_csv(S + "short_rows.csv", parse_dates=["day"])
C = 0.0005
for k in ["10:30", "12:00", "EOD"]:
    df["gross_" + k] = -df["short_" + k] - 2 * C   # raw long return
    df["long_" + k] = df["gross_" + k] - 2 * C
df["rh"] = df.groupby("day").wr.rank(method="first", ascending=False)
df["rl"] = df.groupby("day").wr.rank(method="first")
P = {"2025": df.day.dt.year == 2025, "2026 Jan-Sep10": (df.day >= "2026-01-01") & (df.day < "2026-09-11"),
     "last 3m": df.day >= "2026-09-11"}


def line(name, m, col):
    print(f"{name:<36}" + "".join(f" | {10000 * df[m & pm][col].sum():>9,.0f}" for pm in P.values())
          + f" | {10000 * df[m][col].sum():>9,.0f}")


for kind in ["long", "gross"]:
    print(f"\n=== {'net of 5 bps a side' if kind == 'long' else 'no cost'}  ($10k a trade)")
    print(f"{'':<36}" + "".join(f" | {p:>9}" for p in P) + " |     total")
    line("long all 19 -> close", df.wr >= 0, kind + "_EOD")
    for n in [1, 3, 5, 8]:
        line(f"long top-{n} WR -> close", df.rh <= n, kind + "_EOD")
    line("long top-3 WR -> 12:00", df.rh <= 3, kind + "_12:00")
    line("long top-3 WR -> 10:30", df.rh <= 3, kind + "_10:30")
    line("long top-3 WR, first bar green", (df.rh <= 3) & ~df.red, kind + "_EOD")
    line("long top-3 WR, first bar red", (df.rh <= 3) & df.red, kind + "_EOD")
    line("long all 19, first bar green", ~df.red, kind + "_EOD")
    line("long bottom-3 WR, first bar green", (df.rl <= 3) & ~df.red, kind + "_EOD")
    df["neg_" + kind] = -df[kind + "_EOD"] - (4 * C if kind == "long" else 0)
    line("short bottom-5 WR", df.rl <= 5, "neg_" + kind)
