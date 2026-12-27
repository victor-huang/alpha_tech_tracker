"""drift_rules.py's rules on 2016-01 .. 2019-09, years not used to find them: fresh split-adjusted SIP 5-min bars from Alpaca.
$10k a trade.  Needs the ALPACA_* keys.  usage: drift_rules_2016.py [--cost 8] TICKER ..."""
import argparse
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import pandas as pd
from alpaca.data.enums import Adjustment, DataFeed
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

ap = argparse.ArgumentParser(); ap.add_argument("tickers", nargs="+"); ap.add_argument("--cost", type=float, default=8); a = ap.parse_args()
cli = StockHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])


def bars(job):
    t, y = job
    x = cli.get_stock_bars(StockBarsRequest(symbol_or_symbols=t, start=datetime(y, 1, 1), end=datetime(y, 12, 31) if y < 2019 else datetime(2019, 9, 25),
                                            timeframe=TimeFrame(5, TimeFrameUnit.Minute), feed=DataFeed.SIP, adjustment=Adjustment.SPLIT)).df
    x = x.reset_index(); x.index = pd.DatetimeIndex(x.timestamp).tz_convert("America/New_York"); return t, x.between_time("09:30", "15:59")


with ThreadPoolExecutor(4) as ex: got = list(ex.map(bars, [(t, y) for t in a.tickers for y in range(2016, 2020)]))
for t in a.tickers:
    x = pd.concat([z for u, z in got if u == t]).sort_index(); rows, pc, hl = [], None, []
    for d, z in x.groupby(x.index.date):
        c = z.close.values
        if pc and len(z) >= 76 and z.index[0].strftime("%H:%M") == "09:30": rows.append((pd.Timestamp(d), z.open.iloc[0], pc, c[0], sum(hl[-20:]) / 20 if len(hl) >= 20 else float('nan'), z.between_time("09:30", "13:59").close.iloc[-1], c[-1]))
        pc = c[-1]; hl.append(z.high.max() - z.low.min())
    f = pd.DataFrame(rows, columns=["d", "o", "pc", "c0", "adr", "c14", "c"]).set_index("d"); up, dn = f.c0 > f.o, f.o < f.pc
    cl, two = (f.c / f.c0 - 1) * 1e4 - a.cost, (f.c14 / f.c0 - 1) * 1e4 - a.cost
    print(f"\n{t} {len(f)} sessions {f.index[0].date()}..{f.index[-1].date()}; open -> close before costs {((f.c / f.o - 1) * 1e4).groupby(f.index.year).sum().round(0).astype(int).to_dict()}")
    for n, r in {"every day": cl, "first bar up": cl[up], "gap down": cl[dn], "gap down + first bar up": cl[dn & up], "gap down or first bar up": cl[dn | up], "gap down over 0.25 ADR": cl[(f.o - f.pc) / f.adr < -.25], "gap down up to 0.25 ADR": cl[dn & ((f.o - f.pc) / f.adr >= -.25)], "gap down, sell 14:00": two[dn], "neither": cl[~dn & ~up]}.items():
        print(f"  {n:26s} {r.sum():+7,.0f}/{len(r):<4d} {r.mean():+4.0f} won {(r > 0).mean():.0%} t {r.mean() / r.std() * len(r) ** .5:+.1f}  {r.groupby(r.index.year).sum().round(0).astype(int).to_dict()}")
