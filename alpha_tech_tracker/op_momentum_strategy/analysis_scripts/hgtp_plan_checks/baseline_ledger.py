"""The frozen ledger of the book with the lab's settings: every signal of top3_book_trades.csv (the study's code) with the
side and bars of ledger_all.pkl (rebuild.py: the rules written again from their text). Fails when the two differ.
ALAB's weak-close buy on days it is the same trade as the prior-big fade has no score: it isn't a signal of its own.
Bars count from 0 = the 09:30 bar; entry and exit are at their closes. Prices are as traded, not split-adjusted.
usage: baseline_ledger.py TOP3_BOOK_TRADES_CSV LEDGER_ALL_PKL OUT_CSV"""
import sys

import numpy as np
import pandas as pd

RULES = {"agree": "gap_trend_agree", "gap10": "gap_follow", "gapfade": "gap_fade", "gapdown-buy": "gap_fade",
         "bounce": "gap_down_bounce", "prevbig-fade": "prior_big_fade", "weak-close": "prior_weak_close_buy",
         "qqq-agree-long": "qqq_agree_long", "qqq-catchup": "qqq_catchup_long"}

study = pd.read_csv(sys.argv[1], parse_dates=["day"])
rebuilt = pd.read_pickle(sys.argv[2])
rebuilt = rebuilt[rebuilt.warm].assign(rule=lambda x: x.ticker + ":" + x.rule)
both = rebuilt.merge(study, on=["day", "rule"], how="outer", suffixes=("", "_study"), indicator=True)
unscored = both[both._merge != "both"]
assert set(unscored._merge) <= {"left_only"} and set(unscored.rule) <= {"ALAB:weak-close"}, unscored
scored = both[both._merge == "both"]
assert np.abs(scored.pct - scored.pct_study).max() < 1e-9
taken = both[both.taken == True]  # noqa: E712
assert len(taken) == 1530 and round(taken.pct.sum() * 100) == 102377, (len(taken), taken.pct.sum() * 100)
both["taken"] = both.taken.fillna(False).astype(bool)
both["rule"] = both.rule.str.split(":").str[1].map(RULES)
out = both.rename(columns={"b": "entry_bar", "e": "exit_bar", "entry_raw": "entry", "exit_raw": "exit"})
out = out.sort_values(["day", "entry_bar", "ticker", "rule"], kind="stable")
out[["day", "ticker", "rule", "side", "entry_bar", "exit_bar", "stopped", "entry", "exit", "pct", "score", "taken"]].to_csv(
    sys.argv[3], index=False)
print(f"{len(out)} signals, {len(taken)} taken, ${taken.pct.sum() * 100:+,.0f} at $10k a trade")
