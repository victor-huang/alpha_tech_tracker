import sys
import pandas as pd
D = sys.argv[1]
r = pd.read_pickle(f"{D}/top3_intraday.pkl")
pd.set_option("display.width", 250)
g = lambda x: (1 + x).groupby(x.index.year).prod() - 1
def cagr(x):
    eq = (1 + x).cumprod(); return eq.iloc[-1] ** (252 / len(x)) - 1
def dd(x):
    eq = (1 + x).cumprod(); return (eq / eq.cummax() - 1).min()
print("== large_top3 split, yearly %")
t = pd.DataFrame({"book (close-close)": g(r["book"]), "overnight": g(r["overnight"]), "intraday": g(r["intraday"]),
                  "intraday 3bps": g(r["intraday"] - 3e-4 * r["exposure"]), "intraday 5bps": g(r["intraday"] - 5e-4 * r["exposure"]),
                  "intraday 10bps": g(r["intraday"] - 1e-3 * r["exposure"]),
                  "QQQ intraday": g(r["qqq_intraday"]), "QQQ overnight": g(r["qqq_overnight"])})
print((t.T * 100).round(1).to_string())
print("\n== whole period CAGR / worst drop")
for k in ["book", "overnight", "intraday", "qqq_intraday", "qqq_overnight"]:
    print(f"{k:15s} {cagr(r[k])*100:6.1f}%  {dd(r[k])*100:6.1f}%")
for b in (3, 5, 10):
    x = r["intraday"] - b * 1e-4 * r["exposure"]
    print(f"intraday {b:2d}bps   {cagr(x)*100:6.1f}%  {dd(x)*100:6.1f}%")
print("\n== mean daily intraday bps by condition (gross)")
up = r["qqq_above_200"].astype(bool)
big = r["max_gap"] > 0.05
for lab, m in (("all", slice(None)), ("QQQ above 200d", up), ("QQQ below 200d", ~up), ("a held name gapped >5%", big), ("no big gap", ~big)):
    x = r.loc[m, "intraday"]; y = r.loc[m, "overnight"]
    print(f"{lab:24s} days {len(x):5d}  intraday {x.mean()*1e4:6.1f}  overnight {y.mean()*1e4:6.1f}  intraday hit {100*(x>0).mean():.0f}%")
# overlay on paper default (15 names, T-bill stop cash)
df = pd.read_pickle(f"{D}/stopcash_main.pkl")
base = df["default_tbill_15"].reindex(r.index).fillna(0.0)
inbook = (df["w_book"].reindex(r.index).fillna(1) == 1) & ~df["in_cash"].reindex(r.index).fillna(False).astype(bool)
print("\n== paper default + 1x day-margin top3 intraday overlay, 2017-2026")
rows = []
for gate_name, gate in (("none", None), ("always", pd.Series(True, index=r.index)), ("when default holds book", inbook), ("QQQ above 200d", up)):
    for b in (0, 3, 5, 10):
        if gate is None and b:
            continue
        x = base if gate is None else base + gate.astype(float) * (r["intraday"] - b * 1e-4 * r["exposure"])
        yr = g(x)
        rows.append({"overlay": gate_name, "bps": b, "CAGR%": round(cagr(x) * 100, 1), "worst drop%": round(dd(x) * 100, 1),
                     **{str(y): round(v * 100, 1) for y, v in yr.items()}})
print(pd.DataFrame(rows).to_string(index=False))
