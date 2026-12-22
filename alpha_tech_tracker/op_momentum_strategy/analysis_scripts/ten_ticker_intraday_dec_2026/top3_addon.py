"""Which new rule fits the top-3 book best? Runs top3_book's book (same ranking and slots) on the 7 base rules, then
with each candidate added, and reports the change: P&L, drawdown, capped days, trades pushed out, correlation, overlap.
usage: top3_addon.py TICKER [MAXPOS]   (candidates are built for PLTR; edit CANDS for another ticker)"""
import sys

import numpy as np
import pandas as pd

T = sys.argv[1].upper() if len(sys.argv) > 1 else "PLTR"
MAXPOS = int(sys.argv[2]) if len(sys.argv) > 2 else 3
START = 10_000.0


def col(t, k, long=False):
    d = pd.read_pickle(f"persistence_{t}{'_long' if long else ''}.pkl")
    return pd.Series(d["X"][:, d["names"].index(k)] / 100, index=pd.to_datetime(d["day"]))  # % a trade


BASE = {("QBTS", "agree"): (col("QBTS", "agree@10:00/s|all"), 1), ("RGTI", "agree"): (col("RGTI", "agree@10:00/s|all"), 1),
        ("ASTS", "agree"): (col("ASTS", "agree@10:00/s|all"), 1), ("BE", "gapfade"): (col("BE", "gapfade@09:35/c|all"), 0),
        ("ALAB", "prevbig-fade"): (col("ALAB", "prevbig-fade@09:35/c|ma-down"), 0),
        ("ALAB", "weak-close"): (col("ALAB", "prevweak-buy@09:35/c|ma-down", True), 0)}
g, dr = col("CRWD", "gapfade@09:35/c|all", True), col("CRWD", "drive@09:35/c|all", True)
BASE[("CRWD", "bounce")] = (g.where(g.notna() & dr.notna()), 0)

gl, dl = col(T, "gapfade@09:35/c|all", True), col(T, "drive@09:35/c|all", True)
tf = pd.read_csv(f"trend_feat_{T}.csv", parse_dates=["day"]).set_index("day")
big = tf[tf.m10.abs() >= 0.5]
follow = ((np.sign(big.m10) * big.r1000 - big.cost)).reindex(gl.index)            # % a trade, 10:00 -> close
CANDS = {  # name: list of (rule key, series, slot); slot 0 = 09:35, 1 = 10:00, 2 = 10:30
    "gap-down buy": [((T, "gapdown-buy"), gl, 0)],
    "bounce": [((T, "bounce"), gl.where(gl.notna() & dl.notna()), 0)],
    "gap fade both sides": [((T, "gapfade"), col(T, "gapfade@09:35/c|all"), 0)],
    "confirmed gap-down buy @10:00": [((T, "conf-buy"), col(T, "gapfade-conf@10:00/c|all", True), 1)],
    "up-buy @10:30 [search]": [((T, "upbuy"), col(T, "upbuy@10:30/c|all", True), 2)],
    "follow >=0.5 ADR @10:00 [search]": [((T, "follow10"), follow, 1)],
    "gap-down buy + up-buy @10:30": [((T, "gapdown-buy"), gl, 0), ((T, "upbuy"), col(T, "upbuy@10:30/c|all", True), 2)],
}


def book(rules):
    R = pd.DataFrame({f"{t}:{r}": s for (t, r), (s, _) in rules.items()}).sort_index()
    R = R[R.index >= "2020-01-01"]
    slot = {f"{t}:{r}": w for (t, r), (_, w) in rules.items()}
    names = list(R.columns); hist = {k: [] for k in names}
    eq3 = START; rows, taken, bumped = [], [], []
    for day, r in R.iterrows():
        fired = [k for k in names if not np.isnan(r[k])]
        score = {k: (np.mean(hist[k]) if len(hist[k]) >= 5 else 0.0) for k in fired}
        take = []
        for s_ in (0, 1, 2):                          # earlier entries first, best record first within a slot
            take += sorted([k for k in fired if slot[k] == s_], key=lambda k: -score[k])[:MAXPOS - len(take)]
        fixed = sum(r[k] * 100 for k in take)
        third = sum(eq3 / MAXPOS * r[k] / 100 for k in take); eq3 += third
        rows.append(dict(day=day, n=len(take), fired=len(fired), fixed=fixed, eq3=eq3))
        taken += [dict(day=day, rule=k, usd=r[k] * 100) for k in take]
        bumped += [dict(day=day, rule=k, usd=r[k] * 100) for k in fired if k not in take]
        for k in fired:
            hist[k].append(r[k])
    return pd.DataFrame(rows).set_index("day"), pd.DataFrame(taken), pd.DataFrame(bumped, columns=["day", "rule", "usd"])


def stats(d, P):
    eq = d.fixed.cumsum(); m = d.fixed.resample("M").sum(); y = d.fixed.groupby(d.index.year).sum()
    return dict(usd=d.fixed.sum(), trades=int(d.n.sum()), capped=int((d.fired > MAXPOS).sum()),
                dd=(eq - eq.cummax()).min(), worst_m=m.min(), m_pos=f"{(m > 0).sum()}/{(m != 0).sum()}",
                y2020_23=y[y.index <= 2023].sum(), y2024_26=y[y.index >= 2024].sum(),
                end3=d.eq3.iloc[-1], dd3=(d.eq3 / d.eq3.cummax() - 1).min() * 100,
                sharpe=d.fixed.mean() / d.fixed.std() * np.sqrt(252))


bd, bP, bB = book(BASE)
base = stats(bd, bP)
rows = [dict(version="base (7 rules)", **base)]
detail = []
for nm, add in CANDS.items():
    rules = dict(BASE); rules.update({k: (s, w) for k, s, w in add})
    d, P, B = book(rules)
    st = stats(d, P)
    keys = [f"{k[0]}:{k[1]}" for k, _, _ in add]
    own = P[P.rule.isin(keys)]
    new_days = set(pd.concat([s.dropna() for _, s, _ in add]).index)
    base_sig = set(bd.index[bd.fired > 0])
    pushed = B[~B.rule.isin(keys)]                      # base trades pushed out by the new rule
    lost = pushed.usd.sum() - bB[bB.day.isin(pushed.day)].usd.sum() if len(pushed) else 0.0
    cand_daily = own.groupby("day").usd.sum().reindex(bd.index).fillna(0)
    corr_days = cand_daily != 0
    st.update(own_usd=own.usd.sum(), own_n=len(own), overlap=len(new_days & base_sig), pushed_n=len(pushed),
              pushed_usd=pushed.usd.sum(), corr=np.corrcoef(cand_daily[corr_days], bd.fixed[corr_days])[0, 1] if corr_days.sum() > 10 else np.nan,
              both_lose=int(((cand_daily < 0) & (bd.fixed < 0) & corr_days).sum()))
    rows.append(dict(version="+ " + nm, **st))
    detail.append((nm, d))
D = pd.DataFrame(rows).set_index("version")
D["d_usd"] = D.usd - base["usd"]; D["d_dd"] = D.dd - base["dd"]
pd.set_option("display.width", 250)
print(f"=== top-{MAXPOS} book, base 7 rules + one {T} candidate; fixed $10k a trade, 2020-01-02..; 1/3-of-account compounded from $10k")
cols = ["usd", "d_usd", "trades", "capped", "dd", "d_dd", "worst_m", "m_pos", "sharpe", "y2020_23", "y2024_26", "end3", "dd3"]
print(D[cols].round(1).to_string())
print(f"\n-- the candidate inside the book: its own trades and $, days it fires with a base signal, base trades it pushes out "
      f"(their $), daily-P&L correlation with the base book on its days, days both lost")
print(D.loc[D.index != "base (7 rules)", ["own_n", "own_usd", "overlap", "pushed_n", "pushed_usd", "corr", "both_lose"]].round(2).to_string())
print("\n-- $ by year, fixed $10k")
Y = pd.DataFrame({"base": bd.fixed.groupby(bd.index.year).sum(), **{nm: d.fixed.groupby(d.index.year).sum() for nm, d in detail}})
print((Y / 1e3).round(1).T.to_string())
