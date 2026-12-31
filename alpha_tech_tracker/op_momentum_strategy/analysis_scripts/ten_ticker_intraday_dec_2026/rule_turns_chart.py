"""Chart of rule_turns.py's output: which side made money by month, and the best rules of a quarter before and after it.  usage: rule_turns_chart.py [TICKER]"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

BLUE, ORANGE, INK, SOFT, GRID = "#257de0", sys.argv[2] if len(sys.argv) > 2 else "#eb6834", "#191919", "#666666", "#e7e7e7"


def main():
    t = sys.argv[1].upper() if len(sys.argv) > 1 else "DELL"; r = pd.read_pickle(f"logs/stock_pattern_20261212/rule_turns_{t}.pkl"); T = r["T"]; names = [m.strftime("%b") + (f"\n{m.year}" if m.month == 1 else "") for m in r["months"]]
    plt.rcParams.update({"font.family": "Helvetica Neue", "font.size": 11, "axes.edgecolor": GRID, "xtick.color": SOFT, "ytick.color": SOFT, "text.color": INK})
    fig, ax = plt.subplots(3, 1, figsize=(11, 11.5), gridspec_kw=dict(height_ratios=[1, 1.5, 1.2], hspace=.55)); x = range(len(T))
    ax[0].bar(x, T.iloc[:, 0], width=.6, color="#9a9a9a"); ax[0].set_title(f"{t}: open-to-close move, summed by month (%)", loc="left", fontsize=12, fontweight="bold")
    for c, col, n in ((3, BLUE, "Buy rules"), (4, ORANGE, "Short rules")): ax[1].plot(x, T.iloc[:, c], color=col, lw=2, marker="o", ms=6, mec="white", mew=1.2, label=n)
    ax[1].axhline(50, color=SOFT, lw=.8, ls=(0, (4, 4))); ax[1].set_ylim(0, 100); ax[1].set_title("Share of rules making money that month (%): the sides swap with the stock's direction", loc="left", fontsize=12, fontweight="bold"); ax[1].legend(frameon=False, loc="upper left", ncol=2, bbox_to_anchor=(0, 1.02))
    for a in ax[:2]: a.set_xticks(list(x)); a.set_xticklabels(names, fontsize=9.5)
    p = r["path"]; inside = [0 <= o <= 2 for o in p.index]; ax[2].bar(range(len(p)), p.values, width=.6, color=[BLUE if i else "#a9c9f2" for i in inside])
    for i, v in enumerate(p.values): ax[2].text(i, v + 4, f"{v:+.0f}", ha="center", fontsize=10.5)
    ax[2].set_xticks(range(len(p))); ax[2].set_xticklabels([f"{-o} before" if o < 0 else f"month {o + 1} of\nthe quarter" if o < 3 else f"{o - 2} after" for o in p.index]); ax[2].set_ylim(0, max(p) * 1.18); ax[2].set_title("The best 5% of rules of each quarter: $ a trade in the months before, during and after it", loc="left", fontsize=12, fontweight="bold")
    for a in ax:
        a.grid(axis="y", color=GRID, lw=.8); a.set_axisbelow(True); a.tick_params(length=0); [a.spines[s].set_visible(False) for s in ("top", "right", "left")]
    ax[0].axhline(0, color=SOFT, lw=.8); fig.text(.125, .035, "$10k a trade after costs. Months before and after a quarter are pooled over the eight quarters of 2025-26.", fontsize=9.5, color=SOFT)
    out = f"logs/stock_pattern_20261212/rule_turns_{t}.png"; fig.savefig(out, dpi=130, bbox_inches="tight", facecolor="white"); print(out)


if __name__ == "__main__":
    main()
