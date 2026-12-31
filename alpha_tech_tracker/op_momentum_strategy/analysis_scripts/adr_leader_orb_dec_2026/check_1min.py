"""Re-simulate or1any_eod with 1-min bars (OR = first 5 one-minute bars; entry/stop on 1-min highs/lows, entry-minute
pessimistic) for the 17 tickers with 1-min cache; compare with the 5-min result for the same sessions."""
import glob
import numpy as np, pandas as pd
CACHE = "/Users/victorhuang/work/alpha_tech_tracker/market_data/cache"
o5 = pd.read_pickle("orb2_x.pkl")[["ticker", "day", "or1any_eod", "or1any_d", "adr_pct"]]
rows = []
for t in sorted(set(f.split("_")[3] for f in map(lambda p: p.split("/")[-1], glob.glob(f"{CACHE}/alpaca_sip_1min_*.json")))):
    df = pd.concat([pd.read_json(f, orient="split") for f in glob.glob(f"{CACHE}/alpaca_sip_1min_{t}_*.json")])
    df.index = pd.to_datetime(df.index, utc=True).tz_convert("America/New_York")
    df = df[~df.index.duplicated()].sort_index()
    df = df.between_time("09:30", "15:59")
    for day, g in df.groupby(df.index.date):
        if len(g) < 300 or g.index[0].time().strftime("%H:%M") != "09:30":
            continue
        o, h, l, c = g.Open.values, g.High.values, g.Low.values, g.Close.values
        mins = (g.index.hour * 60 + g.index.minute - 570).values
        orm = mins < 5
        hi, lo = h[orm].max(), l[orm].min()
        k0 = np.flatnonzero(~orm)[0]
        j = None
        for b in range(k0, len(c)):
            if mins[b] > 330: break
            up, dn = h[b] > hi, l[b] < lo
            if up and dn: break
            if up or dn:
                j, d = b, (1 if up else -1); break
        if j is None: continue
        E = max(o[j], hi) if d > 0 else min(o[j], lo); S = lo if d > 0 else hi; X = c[-1]
        for b in range(j, len(c)):
            if (d > 0 and l[b] <= S) or (d < 0 and h[b] >= S):
                X = S if b == j else (min(o[b], S) if d > 0 else max(o[b], S)); break
        rows.append((t, pd.Timestamp(day), d, d * (X / E - 1) * 1e4))
r = pd.DataFrame(rows, columns=["ticker", "day", "d1", "g1"]).merge(o5, on=["ticker", "day"])
r["year"] = r.day.dt.year
print("n", len(r), " same side:", (r.d1 == r.or1any_d).mean().round(3))
print(r.groupby("year")[["g1", "or1any_eod"]].mean().round(1).T.to_string())
print("by ticker:"); print(r.groupby("ticker")[["g1", "or1any_eod", "adr_pct"]].mean().round(2).T.to_string())
