import sys
import pandas as pd
df = pd.read_pickle(sys.argv[1])
ex = ["none", "trail15", "trail20", "trail25", "trail30", "trail35", "ma10", "ma20", "ma50"]
pd.set_option("display.width", 250)
def stats(r):
    eq = (1 + r).cumprod(); n = len(r) / 252
    return pd.Series({"CAGR%": 100 * (eq.iloc[-1] ** (1 / n) - 1), "maxDD%": 100 * (eq / eq.cummax() - 1).min()})
for top in (15, 12):
    cols = [f"default_{e}_{top}" for e in ex]
    yr = (1 + df[cols]).groupby(df.index.year).prod() - 1
    print(f"== top {top} default, yearly %"); print((yr.T * 100).round(1).to_string())
    rows = {}
    for e in ex:
        c = f"default_{e}_{top}"
        row = {"exits/yr": df.attrs["exits_per_year"][f"{e}_{top}"]}
        for p in sys.argv[2:]:
            st = stats(df.loc[slice(*p.split(":")), c])
            row[f"{p} CAGR"] = st["CAGR%"]; row[f"{p} DD"] = st["maxDD%"]
        bk = stats(df[f"book_{e}_{top}"]); row["book CAGR"] = bk["CAGR%"]; row["book DD"] = bk["maxDD%"]
        row["yrs beat trail25"] = int((yr[c] > yr[f"default_trail25_{top}"] + 1e-9).sum())
        rows[e] = row
    print(pd.DataFrame(rows).T.round(1).to_string())
