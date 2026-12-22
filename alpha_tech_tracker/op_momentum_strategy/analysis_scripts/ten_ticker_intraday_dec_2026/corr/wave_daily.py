"""Daily P&L of the wave prod plan (Finding 46: switched ranking, fixed setups + gated drive short, $2k a trade,
10 slots, 5 bps) for 2020-26 -> wave_trades.csv (one row per trade, dollars)."""
import sys
import pandas as pd
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts import monthly_process_walk_forward as m

def main():
    args = m.parse_args(["--year", "2020", "--rank-shorts", "switched"])
    import os
    out = []
    for year in range(2020, 2027):
        f = f"wave_trades_{year}.csv"
        if os.path.exists(f):
            out.append(pd.read_csv(f)); continue
        picks, data = m.load_data(year, args)
        trades, _ = m.run_plan("fixed", True, False, picks, data, args)
        t = m.variants(trades, args)["capped + costs"]
        t.to_csv(f, index=False)
        print(year, len(t), round(t.dollars.sum()), flush=True)
        out.append(t)
    pd.concat(out).to_csv(sys.argv[1] if len(sys.argv) > 1 else "wave_trades.csv", index=False)


if __name__ == '__main__':
    main()
