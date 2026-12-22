"""MRNA candidates added to the 11-rule top-3 book (top3_book.py's rules): change in P&L, drawdown, crowding.
Candidates: the doc's gap-up open->close long, and the MRNA rules positive in 6 of 7 years in both pattern pools."""
import sys
import numpy as np
import pandas as pd
sys.argv = ["x", sys.argv[1] if len(sys.argv) > 1 else "3"]
exec(open("top3_ext.py").read().split("res, yrs, per_rule")[0])     # BASE, NEW, book(), col(), ext(), MAXPOS
B11 = dict(BASE); B11.update({k: NEW[k] for k in ["SNDK:gap10", "CRWV:gap10", "APP:qqq-agree-long"]})
C = {"gap-up open->close (doc)": (ext("MRNA", "gapup"), 0),
     "QQQ catch-up 10:30 long, MA-up": (col("MRNA", "qqq-catchup@10:30/c|ma-up", True), 4),
     "QQQ catch-up 10:30 long, all, stop": (col("MRNA", "qqq-catchup@10:30/s|all", True), 4),
     "QQQ catch-up 10:30 long, all": (col("MRNA", "qqq-catchup@10:30/c|all", True), 4),
     "fade the move 10:30, MA-cons, stop": (col("MRNA", "fade@10:30/s|ma-cons"), 4),
     "QQQ direction 12:00 long, MA-up": (col("MRNA", "qqq@12:00/c|ma-up", True), 5)}
rows, yrs = [], {}
for nm, add in [("book (11 rules)", None)] + list(C.items()):
    rules = dict(B11)
    if add is not None:
        rules["MRNA:x"] = add
    d, P = book(rules)
    eq = d.fixed.cumsum(); y = d.fixed.groupby(d.index.year).sum(); m = d.fixed.resample("M").sum()
    own = P[P.rule == "MRNA:x"].usd
    s = add[0].dropna() * 100 if add is not None else pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    ys = s.groupby(s.index.year).sum()
    rows.append(dict(version=nm, alone=s.sum(), alone_n=len(s), alone_per=s.mean() if len(s) else np.nan,
                     alone_yrs=f"{(ys > 0).sum()}/{len(ys)}" if len(s) else "", in_book=own.sum(), in_n=len(own),
                     usd=d.fixed.sum(), dd=(eq - eq.cummax()).min(), m_pos=f"{(m > 0).sum()}/{(m != 0).sum()}",
                     capped=int((d.fired > MAXPOS).sum()), sharpe=d.fixed.mean() / d.fixed.std() * np.sqrt(252),
                     end3=d.eq3.iloc[-1], dd3=(d.eq3 / d.eq3.cummax() - 1).min() * 100))
    yrs[nm] = (ys / 1e3).round(1) if len(s) else None
D = pd.DataFrame(rows).set_index("version"); D["d_usd"] = D.usd - D.usd.iloc[0]; D["d_dd"] = D.dd - D.dd.iloc[0]
pd.set_option("display.width", 250)
print(f"=== MRNA candidates in the 11-rule book, max {MAXPOS} a day, fixed $10k (end3/dd3: 1/3 of equity from $10k)")
print(D[["alone", "alone_n", "alone_per", "alone_yrs", "in_book", "in_n", "usd", "d_usd", "dd", "d_dd", "m_pos", "capped", "sharpe", "end3", "dd3"]].round(1).to_string())
print("\n-- each candidate alone by year ($k)")
print(pd.DataFrame({k: v for k, v in yrs.items() if v is not None}).T.to_string())
