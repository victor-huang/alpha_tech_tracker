import sys
import pandas as pd
df = pd.read_pickle(sys.argv[1])
tops = [8, 10, 12, 15, 20]
cols = ["QQQ", "top7"] + [f"default_slots_{t}_top7" for t in tops] + [f"default_slots_{t}_QQQ" for t in tops] + [f"book_slots_{t}" for t in tops]
yr = (1 + df[cols]).groupby(df.index.year).prod() - 1
pd.set_option("display.width", 250)
print((yr.T * 100).round(1).to_string())
def stats(r):
    eq = (1 + r).cumprod(); n = len(r) / 252
    return pd.Series({"CAGR%": 100 * (eq.iloc[-1] ** (1 / n) - 1), "x": eq.iloc[-1], "maxDD%": 100 * (eq / eq.cummax() - 1).min()})
for lab, sl in [(p, slice(*p.split(":"))) for p in sys.argv[2:]]:
    print(lab); print(pd.DataFrame({c: stats(df.loc[sl, c]) for c in cols}).T.round(1).to_string())
base = yr["default_slots_15_top7"]
for t in (8, 10, 12, 20):
    print(t, "beats 15 in", int((yr[f"default_slots_{t}_top7"] > base).sum()), "of", len(yr))
