"""The top-3 book (8 rules) with the SNDK / CRWV / MRNA / APP rules of intra_day_stock_pattern_discovery_dec_2026.md
(extra_<T>.pkl from extra_rules.py). Same book as top3_book.py: each day the signals in entry-time order (09:30 open,
09:35, 09:45, 10:00), within a time ranked by the rule's mean % a trade so far (5+ trades, else 0), at most MAXPOS trades.
usage: top3_ext.py [MAXPOS]"""
import sys

import numpy as np
import pandas as pd

MAXPOS = int(sys.argv[1]) if len(sys.argv) > 1 else 3
START = 10_000.0
pd.set_option("display.width", 250)


def col(t, k, long=False):
    d = pd.read_pickle(f"persistence_{t}{'_long' if long else ''}.pkl")
    return pd.Series(d["X"][:, d["names"].index(k)] / 100, index=pd.to_datetime(d["day"]))


def ext(t, k):
    return pd.read_pickle(f"extra_{t}.pkl")[k]


g, dr = col("CRWD", "gapfade@09:35/c|all", True), col("CRWD", "drive@09:35/c|all", True)
BASE = {"QBTS:agree": (col("QBTS", "agree@10:00/s|all"), 3), "RGTI:agree": (col("RGTI", "agree@10:00/s|all"), 3),
        "ASTS:agree": (col("ASTS", "agree@10:00/s|all"), 3), "BE:gapfade": (col("BE", "gapfade@09:35/c|all"), 1),
        "ALAB:prevbig-fade": (col("ALAB", "prevbig-fade@09:35/c|ma-down"), 1),
        "ALAB:weak-close": (col("ALAB", "prevweak-buy@09:35/c|ma-down", True), 1),
        "CRWD:bounce": (g.where(g.notna() & dr.notna()), 1),
        "PLTR:gapdown-buy": (col("PLTR", "gapfade@09:35/c|all", True), 1)}
NEW = {"SNDK:handover": (ext("SNDK", "handover"), 1), "CRWV:handover": (ext("CRWV", "handover"), 1),
       "SNDK:gap10": (ext("SNDK", "gap"), 3), "CRWV:gap10": (ext("CRWV", "gap"), 3),
       "MRNA:gapup-o2c": (ext("MRNA", "gapup"), 0), "APP:qqq-agree-long": (ext("APP", "qqqA"), 2)}
VERSIONS = {
    "base (8 rules)": [],
    "+ all four, doc's rules (SNDK/CRWV handover, MRNA, APP)": ["SNDK:handover", "CRWV:handover", "MRNA:gapup-o2c", "APP:qqq-agree-long"],
    "+ SNDK/CRWV 10:00 gap follow only, MRNA, APP": ["SNDK:gap10", "CRWV:gap10", "MRNA:gapup-o2c", "APP:qqq-agree-long"],
    "+ SNDK/CRWV gap follow, APP (no MRNA)": ["SNDK:gap10", "CRWV:gap10", "APP:qqq-agree-long"],
    "+ SNDK/CRWV handover, APP (no MRNA)": ["SNDK:handover", "CRWV:handover", "APP:qqq-agree-long"],
    "+ APP only": ["APP:qqq-agree-long"], "+ MRNA only": ["MRNA:gapup-o2c"],
    "+ SNDK/CRWV handover only": ["SNDK:handover", "CRWV:handover"], "+ SNDK/CRWV gap follow only": ["SNDK:gap10", "CRWV:gap10"],
}


def book(rules):
    R = pd.DataFrame({k: s for k, (s, _) in rules.items()}).sort_index()
    R = R[R.index >= "2020-01-01"]
    slot = {k: w for k, (_, w) in rules.items()}
    names = list(R.columns); hist = {k: [] for k in names}
    eq3 = START; rows, taken = [], []
    for day, r in R.iterrows():
        fired = [k for k in names if not np.isnan(r[k])]
        score = {k: (np.mean(hist[k]) if len(hist[k]) >= 5 else 0.0) for k in fired}
        take = []
        for s_ in sorted(set(slot.values())):
            take += sorted([k for k in fired if slot[k] == s_], key=lambda k: -score[k])[:max(0, MAXPOS - len(take))]
        fixed = sum(r[k] * 100 for k in take)
        eq3 += sum(eq3 / MAXPOS * r[k] / 100 for k in take)
        rows.append(dict(day=day, n=len(take), fired=len(fired), fixed=fixed, eq3=eq3))
        taken += [dict(day=day, rule=k, usd=r[k] * 100) for k in take]
        for k in fired:
            hist[k].append(r[k])
    return pd.DataFrame(rows).set_index("day"), pd.DataFrame(taken)


res, yrs, per_rule = [], {}, {}
for nm, add in VERSIONS.items():
    rules = dict(BASE); rules.update({k: NEW[k] for k in add})
    d, P = book(rules)
    eq = d.fixed.cumsum(); m = d.fixed.resample("M").sum(); y = d.fixed.groupby(d.index.year).sum()
    res.append(dict(version=nm, usd=d.fixed.sum(), trades=int(d.n.sum()), capped=int((d.fired > MAXPOS).sum()),
                    dd=(eq - eq.cummax()).min(), worst_m=m.min(), m_pos=f"{(m > 0).sum()}/{(m != 0).sum()}",
                    y2025=y.get(2025, 0), y2026=y.get(2026, 0), sharpe=d.fixed.mean() / d.fixed.std() * np.sqrt(252),
                    end3=d.eq3.iloc[-1], dd3=(d.eq3 / d.eq3.cummax() - 1).min() * 100))
    yrs[nm] = y
    per_rule[nm] = P.groupby("rule").usd.agg(["size", "sum", "mean"])
D = pd.DataFrame(res).set_index("version")
D["d_usd"] = D.usd - D.usd.iloc[0]
print(f"=== top-{MAXPOS} book 2020-01-02..2026-12-18, fixed $10k a trade (1/3 of equity compounded from $10k in end3/dd3)")
print(D[["usd", "d_usd", "trades", "capped", "dd", "worst_m", "m_pos", "y2025", "y2026", "sharpe", "end3", "dd3"]].round(1).to_string())
print("\n-- $ by year ($k)")
print((pd.DataFrame(yrs) / 1e3).round(1).T.to_string())
for nm in list(VERSIONS)[1:3]:
    print(f"\n-- trades and $ by rule inside: {nm}")
    print(per_rule[nm].sort_values("sum", ascending=False).round(0).to_string())
