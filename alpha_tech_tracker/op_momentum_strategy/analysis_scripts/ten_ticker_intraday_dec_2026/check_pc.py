"""Fix check: the lab's prior close vs the official previous-session close (Alpaca daily bars, split-adjusted).
usage: check_pc.py T1 T2 ..."""
import os, sys, io, contextlib, importlib
from datetime import date
os.environ.setdefault("LAB_START", "2020-01-01")
import numpy as np, pandas as pd
sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.setup_portfolio_check import daily_frames
for T in sys.argv[1:]:
    sys.argv = ["x", T]
    import ticker_switch_lab as lab
    lab = importlib.reload(lab)
    with contextlib.redirect_stdout(io.StringIO()):
        f, C, var = lab.build()
    d = daily_frames([T], date(2019, 6, 1), date(2026, 12, 18))[T]
    d.index = pd.to_datetime(d.index)
    prev_close = d.close.shift(1).reindex(pd.to_datetime(f.day.values)).values
    pc = lab.RAW["pc"]
    err = np.abs(pc / prev_close - 1)
    bad = err > 0.005
    print(f"{T:5} sessions {len(pc)}  prior close off by > 0.5%: {int(np.nansum(bad))}  "
          f"median diff {np.nanmedian(err) * 1e4:.1f} bps  max {np.nanmax(err) * 100:.1f}%"
          + (f"  worst days {[str(x.date()) for x in pd.to_datetime(f.day.values)[np.argsort(-np.nan_to_num(err))[:3]]]}" if np.nansum(bad) else ""))
