"""Per-ticker re-tuning of the day-type rules (day_type_discovery*.pkl, both ticker sets).
Candidates per ticker: 3 trades (09:35 drive, 10:00 follow, 10:00 fade) x (every day + 20 features x 3 terciles).
1. One-time: cut points and pick from the ticker's own 26H1; apply unchanged to 26H2 and 2025.
2. Rolling: on each month's first session, cut points + pick from the trailing LB sessions; trade the pick that month.
   Needs >= MIN_N trades in the lookback; otherwise no trade that month.
Also: rank correlation of candidate results between 26H1 and 26H2 per ticker (does the ranking persist?).
$10k a trade, 10 bps RT already in the pkl.
"""
import numpy as np
import pandas as pd

FEATS = {"drive": ["gap_with_drive", "prev_with_drive", "ma20_with_drive", "ret10_with_drive", "bar1_adr", "bar1_vol"],
         "follow30": ["m30_adr", "r30_adr", "vol30", "loc30_with_30", "gap_with_30", "ma20_with_30", "ret10_with_30"],
         "fade30": ["m30_adr", "r30_adr", "vol30", "loc30_with_30", "gap_with_30", "ma20_with_30", "ret10_with_30"]}
P = ["26H1 find", "26H2 check", "2025"]
MIN_N = 15
df = pd.concat([pd.read_pickle("day_type_discovery.pkl"), pd.read_pickle("day_type_discovery_set2.pkl")]).sort_values(["ticker", "day"])
pd.set_option("display.width", 250)


def candidates(train):
    """[(name, trade, feature, lo, hi)] with cut points from `train`."""
    out = [(f"{t} every day", t, None, -np.inf, np.inf) for t in FEATS]
    for t, fs in FEATS.items():
        for f in fs:
            q1, q2 = train[f].quantile([1 / 3, 2 / 3])
            for lab, lo, hi in [("low", -np.inf, q1), ("mid", q1, q2), ("high", q2, np.inf)]:
                out.append((f"{t} {f} {lab}", t, f, lo, hi))
    return out


def apply(c, x):
    _, t, f, lo, hi = c
    m = x[t].notna() if f is None else (x[f] > lo) & (x[f] <= hi) & x[t].notna()
    return x.loc[m, t]


# ---- 1. one-time re-tune on 26H1
rows, ics = [], []
for tk, g in df.groupby("ticker"):
    tr = g[g.period == "26H1 find"]
    cs = candidates(tr)
    res = []
    for c in cs:
        r = {p: apply(c, g[g.period == p]) for p in P}
        res.append((c[0], *[r[p].sum() for p in P], len(r["26H1 find"])))
    res = pd.DataFrame(res, columns=["rule"] + P + ["n_find"])
    ok = res[res.n_find >= MIN_N]
    best = ok.sort_values("26H1 find", ascending=False).iloc[0]
    drive = res[res.rule == "drive every day"].iloc[0]
    ics.append(ok["26H1 find"].rank().corr(ok["26H2 check"].rank()))
    rows.append(dict(ticker=tk, pick=best.rule, **{f"pick {p}": best[p] for p in P},
                     **{f"drive {p}": drive[p] for p in P},
                     **{f"avg rule {p}": ok[p].mean() for p in ["26H2 check", "2025"]},
                     pick_rank_check=int(ok["26H2 check"].rank(ascending=False)[best.name]), n_rules=len(ok)))
r1 = pd.DataFrame(rows).set_index("ticker")
print("=== 1. one-time re-tune: each ticker's best rule on its own 26H1, then unchanged ($ total, $10k a trade)")
print(r1.round(0).to_string())
tot = r1.sum(numeric_only=True)
print("\ntotals: pick", {p: round(tot[f'pick {p}']) for p in P}, "| drive every day", {p: round(tot[f'drive {p}']) for p in P},
      "| average rule", {p: round(tot[f'avg rule {p}']) for p in ['26H2 check', '2025']})
print(f"rank correlation of all rules 26H1 vs 26H2, per ticker: mean {np.mean(ics):+.2f}  "
      + " ".join(f"{t}:{v:+.2f}" for t, v in zip(r1.index, ics)))

# ---- 2. rolling monthly re-tune
print("\n=== 2. rolling monthly re-tune (pick on the trailing LB sessions, trade the next month), 2025-07 .. 2026-12")
out = []
for LB in (60, 125):
    for tk, g in df.groupby("ticker"):
        g = g.reset_index(drop=True)
        months = g.day.dt.to_period("M")
        for mth in sorted(months.unique()):
            first = g.index[months == mth][0]
            if first < LB or mth < pd.Period("2025-07"):
                continue
            tr = g.iloc[first - LB:first]
            best, bv = None, -np.inf
            for c in candidates(tr):
                s = apply(c, tr)
                if len(s) >= MIN_N * LB // 125 and s.sum() > bv:
                    best, bv = c, s.sum()
            nxt = g[months == mth]
            pk = apply(best, nxt).sum() if best is not None and bv > 0 else 0.0
            out.append(dict(LB=LB, ticker=tk, month=str(mth), pick=best[0] if best else "", retuned=pk,
                            drive=nxt.drive.sum(), follow_volgap=nxt[(nxt.vol30 > 1.02) & (nxt.gap_with_30 > 0.16)].follow30.sum()))
o = pd.DataFrame(out)
o["half"] = np.where(o.month < "2026-01", "2025 H2", np.where(o.month < "2026-07", "26H1", "26H2"))
s = o.groupby(["LB", "half"])[["retuned", "drive", "follow_volgap"]].sum().unstack("half")
print(s.round(0).to_string())
m = o.groupby(["LB", "month"]).retuned.sum().unstack(0)
print("\nmonths the re-tuned book made money:", {lb: f"{(m[lb] > 0).sum()}/{m[lb].notna().sum()}" for lb in m.columns})
print("\nby ticker (LB 125), total 2025-07..2026-12:\n",
      o[o.LB == 125].groupby("ticker")[["retuned", "drive", "follow_volgap"]].sum().round(0).to_string())
print("\nhow often the pick changed month to month (LB 125):",
      round(o[o.LB == 125].groupby("ticker").pick.apply(lambda s: (s != s.shift()).mean()).mean(), 2))
