"""APP's 09:45 QQQ-agree long on every tested ticker (extra_<T>.pkl from extra_rules.py)."""
import pandas as pd
G = {"book (8)": "QBTS RGTI ASTS BE ALAB CRWD PLTR SPOT".split()[:8],
     "SNDK CRWV MRNA SPOT": "SNDK CRWV MRNA SPOT".split(),
     "S&P / Nasdaq top performers (39)": ("MU DELL PANW FTNT MPC VLO AMD PSX STX HPE WDC TGT BIIB APA CRL HUM TXN AZN MRVL CSCO MPWR "
                                          "AMGN INTC ARM ABNB GILD MAR REGN CSX FAST CCEP ADI COST AAPL SBUX ADP ASML MDLZ DDOG").split()}
G["book (8)"] = "QBTS RGTI ASTS BE ALAB CRWD PLTR".split() + ["APP"]
G["book (8)"] = [t for t in G["book (8)"] if t != "APP"]
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 100)
D = {t: pd.read_pickle(f"extra_{t}.pkl") for g in G.values() for t in g}
D["APP"] = pd.read_pickle("extra_APP.pkl")
rows = []
for t, S in D.items():
    s = S["qqqA"] * 100; y = s.groupby(s.index.year).sum(); eq = s.cumsum()
    rows.append(dict(ticker=t, n=len(s), usd=s.sum(), per=s.mean(), win=(s > 0).mean(), yrs=f"{(y > 0).sum()}/{len(y)}",
                     dd=(eq - eq.cummax()).min(), y2026=y.get(2026, 0), pre2025=s[s.index.year < 2025].mean(),
                     y2025_26=s[s.index.year >= 2025].mean(),
                     both=S["qqqA_both"].mean() * 100, s3=S["qqqA_s3"].mean() * 100,
                     b_every=S["long0945"].mean() * 100, b_up=S["up0945"].mean() * 100, b_qqq=S["qqqup0945"].mean() * 100))
R = pd.DataFrame(rows).set_index("ticker")
print("=== 09:45: stock and QQQ both up since the open -> buy, hold to the close ($10k, cost max(15 bps, tick + 5))")
print("    per = $/trade; both = with the mirror short; s3 = 0.3 ADR stop; b_* = baselines $/trade: every day / stock up / QQQ up")
print(R.sort_values("per", ascending=False).round(1).to_string())
print("\n=== pooled by group ($/trade; trades)")
for g, tk in list(G.items()) + [("all except APP", [t for t in D if t != "APP"])]:
    def pool(k):
        s = pd.concat([D[t][k] for t in tk]) * 100
        return s
    s = pool("qqqA"); y = s.groupby(s.index.year).mean()
    print(f"  {g:34s} rule {s.mean():+6.1f} ({len(s)})  tickers+ {sum((D[t]['qqqA'].sum() > 0) for t in tk)}/{len(tk)}"
          f"  | every day {pool('long0945').mean():+6.1f}  stock up {pool('up0945').mean():+6.1f}  QQQ up {pool('qqqup0945').mean():+6.1f}"
          f"  both ways {pool('qqqA_both').mean():+6.1f}  stop {pool('qqqA_s3').mean():+6.1f}")
    print("      by year $/trade: " + " ".join(f"{a % 100}:{v:+.0f}" for a, v in y.items()))
