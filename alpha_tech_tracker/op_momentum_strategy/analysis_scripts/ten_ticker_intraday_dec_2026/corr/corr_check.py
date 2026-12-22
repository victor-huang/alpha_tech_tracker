"""Daily correlation: 12-rule book (fixed $10k, 3 slots, $30k) vs the wave prod plan ($2k a trade, 10 slots, $20k)."""
import glob
from datetime import date
import numpy as np, pandas as pd
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.setup_portfolio_check import daily_frames

book = pd.read_csv("book_days_fixed.csv", parse_dates=["day"]).set_index("day").fixed
w = pd.concat(pd.read_csv(f, parse_dates=["day", "entry", "exit"]) for f in sorted(glob.glob("wave_trades_*.csv")))
w["kind"] = np.where(w.exit.dt.date > w.entry.dt.date, "overnight", "intraday")
sessions = book.index
# overnight trades: their P&L lands at the next open -> next session's date
nxt = pd.Series(sessions[1:], index=sessions[:-1])
w["pday"] = [nxt.get(d, d) if k == "overnight" else d for d, k in zip(w.day, w.kind)]
end = min(w.day.max(), book.index.max())
idx = sessions[(sessions >= "2020-01-02") & (sessions <= end)]
wave = w.groupby("pday").dollars.sum().reindex(idx, fill_value=0.0)
wave_i = w[w.kind == "intraday"].groupby("pday").dollars.sum().reindex(idx, fill_value=0.0)
wave_o = w[w.kind == "overnight"].groupby("pday").dollars.sum().reindex(idx, fill_value=0.0)
b = book.reindex(idx, fill_value=0.0)
q = daily_frames(["QQQ"], date(2019, 12, 1), end.date())["QQQ"]
q.index = pd.to_datetime(q.index)
qret = q.close.pct_change().reindex(idx) * 100

def dd(s): c = s.cumsum(); return (c - c.cummax()).min()
print(f"=== {idx[0].date()}..{idx[-1].date()}, {len(idx)} sessions")
print(f"book  total ${b.sum():,.0f}  active days {(b != 0).sum()}  max DD ${dd(b):,.0f} (of $30k)")
print(f"wave  total ${wave.sum():,.0f}  active days {(wave != 0).sum()}  max DD ${dd(wave):,.0f} (of $20k)")
both = (b != 0) & (wave != 0)
print("\n-- daily correlation (Pearson / Spearman)")
for name, x in [("wave all", wave), ("wave intraday", wave_i), ("wave overnight", wave_o), ("QQQ day %", qret)]:
    print(f"  book vs {name:15} all days {b.corr(x):+.2f} / {b.rank().corr(x.rank()):+.2f}"
          f"   days both trade {b[both].corr(x[both]):+.2f}  (n={both.sum()})")
print(f"  wave vs QQQ day %         {wave.corr(qret):+.2f}")
wk = lambda s: s.groupby(s.index.to_period('W')).sum()
mo = lambda s: s.groupby(s.index.to_period('M')).sum()
print(f"\n-- weekly corr {wk(b).corr(wk(wave)):+.2f}   monthly corr {mo(b).corr(mo(wave)):+.2f}")
bm, wm = mo(b), mo(wave)
print(f"   months: both + {((bm>0)&(wm>0)).sum()}, both − {((bm<0)&(wm<0)).sum()}, one +/one − {((bm>0)!=(wm>0)).sum()} of {len(bm)}")
print("\n-- by year: corr, book $, wave $")
for y in sorted(set(idx.year)):
    m = idx.year == y
    print(f"  {y}  {b[m].corr(wave[m]):+.2f}  {b[m].sum():>9,.0f} {wave[m].sum():>9,.0f}")
print("\n-- QQQ's worst 20 days: book $ / wave $")
worst = qret.nsmallest(20).index
print(f"  book {b[worst].sum():+,.0f}  wave {wave[worst].sum():+,.0f}   (book + on {(b[worst]>0).sum()}, wave + on {(wave[worst]>0).sum()})")
print("-- book's worst 20 days: wave $ on them", f"{wave[b.nsmallest(20).index].sum():+,.0f}",
      " | wave's worst 20 days: book $", f"{b[wave.nsmallest(20).index].sum():+,.0f}")
print("\n-- combined ($50k: book $30k + wave $20k)")
c = b + wave
for name, s, cap in [("book", b, 30e3), ("wave", wave, 20e3), ("both", c, 50e3)]:
    sh = s.mean() / s.std() * np.sqrt(252)
    print(f"  {name}: ${s.sum():,.0f} = {s.sum()/cap*100/ (len(idx)/252):.1f}%/yr of ${cap/1e3:.0f}k, max DD ${dd(s):,.0f} "
          f"({dd(s)/cap*100:.1f}%), daily Sharpe {sh:.2f}, months + {(mo(s)>0).sum()}/{len(mo(s))}")
pd.DataFrame({"book": b, "wave": wave, "wave_intraday": wave_i, "wave_overnight": wave_o, "qqq_pct": qret}).to_csv("daily_pnl.csv")
