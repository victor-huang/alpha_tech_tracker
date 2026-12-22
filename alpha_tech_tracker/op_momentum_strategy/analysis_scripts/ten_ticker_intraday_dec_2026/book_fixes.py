"""The 12-rule book with the review's fixes: (a) ALAB's two 09:35 longs merged into one trade on days both fire,
(b) signals dropped where the lab's prior session is not the real previous trading day (rules that use the prior close
or prior day: all but APP), (c) both."""
import io, contextlib, sys
from datetime import date
import pandas as pd
sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.setup_portfolio_check import daily_frames
src = open("top3_book.py").read()
hook = "R = pd.DataFrame({f\"{t}:{r}\": s for (t, r), (s, _) in rules.items()}).sort_index()\n"
assert hook in src
real = sorted(pd.Timestamp(d) for d in daily_frames(["QQQ"], date(2019, 6, 1), date(2026, 12, 18))["QQQ"].index)
prev_real = dict(zip(real[1:], real[:-1]))
stale = {}
for t in ["QBTS", "RGTI", "ASTS", "BE", "ALAB", "CRWD", "PLTR", "SNDK", "CRWV", "MRNA"]:
    ix = pd.read_csv(f"facts_{t}.csv", parse_dates=["day"]).day
    stale[t] = {d for p, d in zip(ix[:-1], ix[1:]) if prev_real.get(d) != p and d >= pd.Timestamp("2020-01-03")}
def run(merge, drop):
    patch = hook
    if merge:
        patch += "R.loc[R['ALAB:prevbig-fade'].notna() & (R['ALAB:prevbig-fade'] > -1e9) & R['ALAB:weak-close'].notna() & (R['ALAB:prevbig-fade'] == R['ALAB:weak-close']), 'ALAB:weak-close'] = np.nan\n"
    if drop:
        patch += "for c in R.columns:\n    t = c.split(':')[0]\n    if t in STALE: R.loc[R.index.isin(list(STALE[t])), c] = np.nan\n"
    ns = {"STALE": stale}; sys.argv = ["top3_book.py"]
    with contextlib.redirect_stdout(io.StringIO()):
        exec(src.replace(hook, patch), ns)
    d = ns["d"]; eq = d.fixed.cumsum()
    y = d.fixed.groupby(d.index.year).sum() / 1000
    m = d.fixed.resample("M").sum()
    return dict(total=round(d.fixed.sum()), trades=int(d.n.sum()), dd=round((eq - eq.cummax()).min()),
                m_pos=f"{(m > 0).sum()}/{(m != 0).sum()}", end3=round(d.eq_third.iloc[-1]),
                **{str(k): round(v, 1) for k, v in y.items()})
rows = {"as is": run(False, False), "(a) ALAB merged": run(True, False), "(b) stale dropped": run(False, True),
        "(a)+(b)": run(True, True)}
pd.set_option("display.width", 200)
print(pd.DataFrame(rows).T.to_string())
