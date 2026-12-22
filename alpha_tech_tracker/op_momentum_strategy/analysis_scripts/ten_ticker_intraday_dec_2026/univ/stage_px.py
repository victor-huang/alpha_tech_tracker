"""Per ticker-session from the leader study's bars_v2 (same loader as build_sessions.py): prior close (split-adjusted and
raw), and the lab's MA stage from prior closes (up: pc > MA50, MA20 > MA50, MA50 up over 10 sessions; down: the mirror).
out: stage_px.pkl"""
import os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd
P = "/Users/victorhuang/work/alpha_tech_tracker/logs/stock_pattern_20261212"
sys.path.insert(0, P)
os.environ.setdefault("BARS_DIR", os.path.join(P, "bars_v2"))
os.environ["AUTO_SPLITS"] = "1"
import sndk_patterns as sp  # noqa


def one(t):
    try:
        days, bars = sp.load(t)
    except Exception:
        return None
    if len(days) < 60:
        return None
    c = pd.Series(bars[:, 3, -1])
    ma20 = c.rolling(20).mean().shift(1); ma50 = c.rolling(50).mean().shift(1)
    s50 = ma50 - ma50.shift(10); pc = c.shift(1)
    st = np.where((pc > ma50) & (ma20 > ma50) & (s50 > 0), 1, np.where((pc < ma50) & (ma20 < ma50) & (s50 < 0), -1, 0))
    # raw (unadjusted) prior close, straight from the npz (before split adjustment), for the $10 filter
    z = np.load(f"{os.environ['BARS_DIR']}/{t}.npz")
    raw_pc = pd.Series(z["bars"][:, 3, -1]).shift(1)
    return pd.DataFrame({"ticker": t, "day": pd.to_datetime(days), "pc": pc.values.astype(np.float32),
                         "raw_pc": raw_pc.values.astype(np.float32), "st_ma": st.astype(np.int8)})


if __name__ == "__main__":
    tick = sorted(x[:-4] for x in os.listdir(os.environ["BARS_DIR"]) if x.endswith(".npz"))
    with ProcessPoolExecutor(12) as ex:
        parts = [p for p in ex.map(one, tick, chunksize=8) if p is not None]
    df = pd.concat(parts, ignore_index=True)
    df.to_pickle(os.path.join(os.path.dirname(os.path.abspath(__file__)), "stage_px.pkl"))
    print(df.shape, df.ticker.nunique())
