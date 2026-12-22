"""Executability review of the 12-rule book's trades: sides, shorts under SSR, stale prior close after half-days /
gaps in the lab's sessions, same-ticker doubles, price and cost."""
import io, contextlib, sys
from datetime import date
import numpy as np, pandas as pd
sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.setup_portfolio_check import daily_frames
ns = {}
sys.argv = ["top3_book.py"]
with contextlib.redirect_stdout(io.StringIO()):
    exec(open("top3_book.py").read(), ns)
P = ns["P"].copy(); P = P[P.day >= "2020-01-01"]
P["ticker"] = P.rule.str.split(":").str[0]
F = {t: pd.read_csv(f"facts_{t}.csv", parse_dates=["day"]).set_index("day") for t in P.ticker.unique()}
real = sorted(pd.Timestamp(d) for d in daily_frames(["QQQ"], date(2019, 6, 1), date(2026, 12, 18))["QQQ"].index)
prev_real = dict(zip(real[1:], real[:-1]))
rows = []
for r in P.itertuples():
    x = F[r.ticker].loc[r.day]
    rule = r.rule.split(":")[1]
    if rule == "agree": side = x.s5
    elif rule == "gapfade": side = -np.sign(x.gap)
    elif rule == "prevbig-fade": side = -np.sign(x.po2c)
    elif rule == "gap10": side = np.sign(x.gap)
    else: side = 1
    ent_pc = x.c5_pc if rule in ("agree", "gap10") else x.c0_pc
    # lab's prior session (previous row of the ticker) vs the real previous trading day
    fi = F[r.ticker].index; k = fi.get_loc(r.day)
    lab_prev = fi[k - 1] if k > 0 else None
    rows.append(dict(day=r.day, rule=r.rule, side=side, usd=r.pct * 100, px=x.px,
                     ssr=bool(x.ssr_carry) or ent_pc <= 0.9,
                     stale=lab_prev != prev_real.get(r.day), uses_prev=True))
D = pd.DataFrame(rows)
pd.set_option("display.width", 200)
print("=== book trades by rule: shorts, SSR, stale prior session")
g = D.groupby("rule").agg(trades=("usd", "size"), usd=("usd", "sum"), shorts=("side", lambda s: int((s < 0).sum())),
                          short_usd=("usd", lambda s: s[D.loc[s.index, "side"] < 0].sum()),
                          short_ssr=("ssr", lambda s: int((s & (D.loc[s.index, "side"] < 0)).sum())),
                          stale=("stale", "sum"), stale_usd=("usd", lambda s: s[D.loc[s.index, "stale"]].sum()),
                          min_px=("px", "min"), med_px=("px", "median"))
print(g.round(0).to_string())
print(f"\n  all: {len(D)} trades, shorts {int((D.side < 0).sum())} (${D.usd[D.side < 0].sum():+,.0f}), "
      f"shorts under SSR {int(((D.side < 0) & D.ssr).sum())} (${D.usd[(D.side < 0) & D.ssr].sum():+,.0f}), "
      f"stale prior session {int(D.stale.sum())} (${D.usd[D.stale].sum():+,.0f})")
print("\n-- stale-prior trades (lab's previous row is not the real previous session)")
print(D[D.stale][["day", "rule", "side", "usd"]].round(0).to_string(index=False))
# same ticker twice on one day
dup = D.assign(t=D.rule.str.split(":").str[0]).groupby(["day", "t"]).filter(lambda x: len(x) > 1)
print(f"\n-- same ticker twice on a day: {dup.groupby(['day']).ngroups} days")
print(dup[["day", "rule", "side", "usd"]].round(0).to_string(index=False))
D.to_csv("rule_review_trades.csv", index=False)
