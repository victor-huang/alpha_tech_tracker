"""The Large top-15 list and the doubler share at every checkpoint of a year from the Large tier's own daily bars alone: no
SEC filings, no industry data, no other tiers. Compares them with the full research pipeline when that output is given.

Two details decide whether the lists match:
  * history: the 2 new-high slots rank by the days since the last 52-week high (capped at 250), which needs about 500
    sessions before the first checkpoint. The bars therefore start on October 1 three years before; two years gives other
    names at 5 of the first 7 checkpoints of 2026.
  * order: the panel is sorted by checkpoint, tier and symbol, because rank_variant breaks ties by row order.

usage (repo root, Alpaca keys set):
  PYTHONPATH=. python .../light_picks.py YEAR END OUT.csv          the light pipeline
  PYTHONPATH=. python .../light_picks.py YEAR END OUT.csv --full   the full one (needs the SEC cache, 1.6 GB of memory)
  PYTHONPATH=. python .../light_picks.py --compare A.csv B.csv"""
import resource
import sys
import time
from datetime import date

import pandas as pd

from alpha_tech_tracker.research.paper_lists import TOP, doubler_share
from alpha_tech_tracker.research.price_factors import attach_factors, factor_frames
from alpha_tech_tracker.research.recommended_rules import RECOMMENDED, prepare_recommended_panel
from alpha_tech_tracker.research.sec_fundamentals import FundamentalsCache
from alpha_tech_tracker.research.selection_filters import (
    PANEL_DIR,
    drop_funds,
    list_streak,
    parse_args,
    prepare_inputs,
    rank_variant,
)
from alpha_tech_tracker.research.top_performers import AlpacaData, pivot_bars
from alpha_tech_tracker.research.uptrend_formation import checkpoint_days, checkpoint_panel, compute_feature_frames


def light_panel(year, end):
    alpaca = AlpacaData()
    old = pd.read_pickle(f"{PANEL_DIR}/{year}/panel.pkl")
    universe = old[old["tier"] == "Large"].drop_duplicates("symbol").set_index("symbol")["tier"]
    bars = alpaca.daily_bars(list(universe.index) + ["SPY", "QQQ"], date(year - 3, 10, 1), end)
    close, dollar_volume = pivot_bars(bars)
    days = checkpoint_days(close.index, year, 10)
    panel = checkpoint_panel(compute_feature_frames(close, dollar_volume), days, universe, 60)
    panel = drop_funds(panel, alpaca.listed_stocks()["name"])
    panel = panel.sort_values(["checkpoint", "tier", "symbol"], ignore_index=True)
    panel["streak"] = list_streak(panel, "early_momentum")
    symbols = sorted(panel["symbol"].unique())
    panel = attach_factors(panel, factor_frames(close[symbols], dollar_volume[symbols]))
    return prepare_recommended_panel(panel, close), days


def full_panel(year, end):
    FundamentalsCache.load = lambda self, symbols, today: pd.read_pickle(self.path)["quarters"]  # as cached
    inputs = prepare_inputs(parse_args(["--years", str(year - 1), str(year), "--today", end.isoformat()]))
    return (prepare_recommended_panel(inputs.panel, inputs.close),
            [cp for cp in inputs.checkpoints if cp.year == year])


def picks(panel, days):
    ranked = rank_variant(panel, RECOMMENDED["Large"][1], TOP)
    ranked = ranked[(ranked["tier"] == "Large") & (ranked["rank"] <= TOP)]
    rows = []
    for day in days:
        share, count, size = doubler_share(panel, day)
        names = ranked[ranked["checkpoint"] == day].sort_values("rank")
        rows += [{"checkpoint": day.date(), "rank": int(r.rank), "symbol": r.symbol, "doublers": count, "large_names": size}
                 for r in names[["rank", "symbol"]].itertuples(index=False)]
    return pd.DataFrame(rows)


def compare(path_a, path_b):
    a, b = (pd.read_csv(p).groupby("checkpoint") for p in (path_a, path_b))
    shared = sorted(set(a.groups) & set(b.groups))
    bad = [cp for cp in shared if a.get_group(cp).values.tolist() != b.get_group(cp).values.tolist()]
    print(f"{len(shared)} shared checkpoints, {len(shared) - len(bad)} identical (names, order, doublers); different: {bad}")


if __name__ == "__main__":
    if sys.argv[1] == "--compare":
        compare(*sys.argv[2:4])
    else:
        began = time.time()
        make = full_panel if "--full" in sys.argv else light_panel
        picks(*make(int(sys.argv[1]), date.fromisoformat(sys.argv[2]))).to_csv(sys.argv[3], index=False)
        used = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1e6 if sys.platform == "darwin" else 1e3)
        print(f"{make.__name__}: {time.time() - began:.0f} s, peak memory {used:.0f} MB")
