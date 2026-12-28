"""APP's "red day, then up by 09:45" buy (picked on 2025 alone by why_rules_fade.py) by year, next to the book's APP rule (APP and QQQ both up at 09:45): gains in % of a fixed $10k a trade,
where the two overlap, and the share of the open -> close moves caught.  7 bps, not compounded.  Run from the repo root.  usage: app_red_day_bounce.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = sys.argv[:1]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from rule_hindsight import Search  # noqa: E402
from rules_to_2024 import fill_gaps  # noqa: E402

RED, BOOK = ("prior_fade_confirm", 0, "09:45", "close", "long", "all"), ("qqq_agree", 0, "09:45", "close", "long", "all")


def main():
    pd.set_option("display.width", 200); fill_gaps("APP"); g = sys.modules["ticker_switch_lab"].load("APP", full_only=False); S = Search("APP", 7); y = np.asarray(S.days.year); a, b = S.at[BOOK], S.at[RED]; A, B = S.on[:, a] > 0, S.on[:, b] > 0; x = np.where(A, S.x[:, a], S.x[:, b]); o = np.array([(g[d].Close.iloc[-1] / g[d].Open.iloc[0] - 1) * 100 for d in S.days])
    when = {**{k: y == k for k in sorted(set(y))}, "all": y > 0, "without 2025": y != 2025}
    for nm, m in {"red day, up by 09:45": B, "book: APP and QQQ up": A, "both": A & B, "book only": A & ~B, "red day only": B & ~A, "either": A | B}.items():
        rows = []
        for k, w in when.items(): z = x[m & w]; rows.append(dict(year=k, trades=len(z), gain=z.sum(), per=z.mean(), error=z.std(ddof=1) / np.sqrt(len(z)), right=(z > 0).mean() * 100, caught=z.sum() / np.abs(o[w]).sum() * 100))
        c = np.r_[0, x[m].cumsum()]; print(f"\n=== {nm}: worst drop {(np.maximum.accumulate(c) - c).max():.1f}%"); print(pd.DataFrame(rows).round(2).to_string(index=False))
    print("\nbuy every open, sell every close:", {str(k): round((o[w] - .07).sum(), 1) for k, w in when.items()})


if __name__ == "__main__":
    main()
