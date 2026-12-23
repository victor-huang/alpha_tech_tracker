"""Can R3 get what it needs? Minute bars of expired puts on a few of the restricted-short days (read-only data requests)."""
import os
from datetime import date, datetime, time, timedelta
import pandas as pd
from alpaca.data.historical import OptionHistoricalDataClient
from alpaca.data.requests import OptionBarsRequest
from alpaca.data.timeframe import TimeFrame
R = pd.read_pickle("restricted.pkl"); R = R[R.day >= "2024-02-05"]
c = OptionHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])
print("restricted shorts since Feb 2024:", len(R))
for x in R.iloc[[0, 5, 12, 20, 30, 40, 47]].itertuples():
    d = x.day.date(); px = x.entry_raw
    fridays = [d + timedelta(k) for k in range(2, 45) if (d + timedelta(k)).weekday() == 4][:6]
    step = 0.5 if px < 25 else 1 if px < 100 else 2.5 if px < 200 else 5
    strikes = sorted({round(px * (1 + k / 100) / step) * step for k in range(2, 13)})
    syms = [f"{x.ticker}{f:%y%m%d}P{int(round(s * 1000)):08d}" for f in fridays[:3] for s in strikes]
    try:
        r = c.get_option_bars(OptionBarsRequest(symbol_or_symbols=syms, timeframe=TimeFrame.Minute, start=datetime.combine(d, time(14, 0)), end=datetime.combine(d, time(21, 5)))).data
        n = {s: len(b) for s, b in r.items()}; best = max(n, key=n.get) if n else None
        print(d, x.ticker, f"price {px:.2f}: {len(n)} of {len(syms)} in-the-money puts have minute bars; busiest {best} with {n.get(best, 0)} minutes")
    except Exception as e:
        print(d, x.ticker, "failed:", type(e).__name__, str(e)[:150])
