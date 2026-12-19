import sys

import numpy as np
import pandas as pd

S = __import__("os").getcwd() + "/"
df = pd.read_csv(S + "rows_%s.csv" % (sys.argv[1] if len(sys.argv) > 1 else "bps5"), parse_dates=["day"])
df = df.sort_values(["day", "ticker"])

# streak / gap on the ENGINE's actual picks (logged), as of the session (incl. today)
days = sorted(df.day.unique())
picks = {d: set(df[df.day == d].ticker) for d in days}
eng = {}
for t in df.ticker.unique():
    run, gap, last_gap = 0, 0, 0
    for d in days:
        if t in picks[d]:
            if run == 0:
                last_gap = gap
            run += 1
            gap = 0
            eng[(d, t)] = (run, last_gap)
        else:
            run = 0
            gap += 1
df["eng_streak"] = [eng[(d, t)][0] for d, t in zip(df.day, df.ticker)]
df["eng_gap"] = [eng[(d, t)][1] for d, t in zip(df.day, df.ticker)]


def eng_phase(r):
    if r.eng_streak <= 4:
        return "RE-ACT(gap>=15)" if r.eng_gap >= 15 else "RE-ACT"
    return "ACTIVE" if r.eng_streak <= 19 else "MATURE"


df["eng_phase"] = df.apply(eng_phase, axis=1)


def tab(g, col):
    out = g.groupby(col, observed=True).agg(
        n=("pnl", "size"), traded=("traded", "mean"), pnl=("pnl", "sum"), per_sel=("pnl", "mean"),
        win=("pnl", lambda s: (s[s != 0] > 0).mean() if (s != 0).any() else np.nan),
        days=("day", "nunique"))
    # t-stat of mean pnl per selection vs the rest
    ts = []
    for k in out.index:
        a, b = g[g[col] == k].pnl, g[g[col] != k].pnl
        ts.append((a.mean() - b.mean()) / np.sqrt(a.var() / len(a) + b.var() / len(b)) if len(a) > 2 else np.nan)
    out["t_vs_rest"] = ts
    out["traded"] = (out.traded * 100).round(0)
    out["win"] = (out.win * 100).round(0)
    return out.round(1)


def report(g, label):
    print(f"\n==================== {label}: {g.day.min().date()}..{g.day.max().date()}  "
          f"{g.day.nunique()} sessions, {len(g)} selections, P&L ${g.pnl.sum():,.0f} ====================")
    print("\n-- script phase (with fire rate from prior 10 sessions) --\n", tab(g, "phase").to_string())
    print("\n-- script phase (no fire rate) --\n", tab(g, "phase_nofire").to_string())
    print("\n-- phase on engine's real picks --\n", tab(g, "eng_phase").to_string())
    g = g.copy()
    g["wr_trend_b"] = pd.cut(g.wr_trend, [-200, -15, -5, 5, 15, 200], labels=["<=-15", "-15..-5", "flat", "5..15", ">=15"])
    g["wr_eod_b"] = pd.cut(g.wr_eod, [-1, 40, 50, 60, 70, 101], labels=["<40", "40-50", "50-60", "60-70", ">=70"])
    g["streak_b"] = pd.cut(g.streak, [-999, 0, 4, 19, 999], labels=["out(script)", "1-4", "5-19", "20+"])
    g["prior_pnl_b"] = pd.cut(g.prior_pnl_per_sel, [-1e9, -50, 0, 50, 1e9], labels=["<-50", "-50..0", "0..50", ">50"])
    g["prior_pnl_b"] = g.prior_pnl_b.cat.add_categories("none").fillna("none")
    for c in ["wr_trend_b", "wr_eod_b", "streak_b", "prior_pnl_b"]:
        print(f"\n-- {c} --\n", tab(g, c).to_string())
    print("\n-- filters: P&L if these selections were skipped (slot left in cash) --")
    base = g.pnl.sum()
    rules = {
        "skip CLIFF EDGE": g.phase == "CLIFF EDGE",
        "skip QUALITY FADE": g.phase == "QUALITY FADE",
        "skip CLIFF+FADE (doc 'exit mentally')": g.phase.isin(["CLIFF EDGE", "QUALITY FADE"]),
        "skip MATURE CYCLE": g.phase == "MATURE CYCLE",
        "skip HIBERNATING (script says not top-8)": g.phase == "HIBERNATING",
        "keep only ACTIVE (doc 'highest quality')": g.phase != "ACTIVE",
        "skip engine streak 1-4": g.eng_streak <= 4,
        "skip engine streak 20+": g.eng_streak >= 20,
        "skip wr_trend <= -15": g.wr_trend <= -15,
        "skip prior pnl/sel < 0": g.prior_pnl_per_sel < 0,
    }
    for k, m in rules.items():
        print(f"  {k:<44} skips {m.sum():>4}  P&L ${base - g[m].pnl.sum():>9,.0f}  (Δ ${-g[m].pnl.sum():>+8,.0f})")


report(df[df.day >= "2026-09-11"], "LAST 3 MONTHS")
report(df[df.day < "2026-09-11"], "EARLIER 2026 (check)")

# monthly stability of the main candidate rules (Δ P&L by month)
g = df.copy()
g["m"] = g.day.dt.strftime("%Y-%m")
cand = {"CLIFF+FADE": g.phase.isin(["CLIFF EDGE", "QUALITY FADE"]), "MATURE": g.phase == "MATURE CYCLE",
        "HIBERN": g.phase == "HIBERNATING", "eng1-4": g.eng_streak <= 4, "trend<=-15": g.wr_trend <= -15,
        "priorpnl<0": g.prior_pnl_per_sel < 0}
mt = pd.DataFrame({k: -g[m].groupby(g.m).pnl.sum() for k, m in cand.items()}).fillna(0)
mt.insert(0, "base", g.groupby("m").pnl.sum())
print("\n-- Δ P&L by month if skipped (positive = skipping helps) --\n", mt.round(0).to_string())
print("months where skipping helps:", (mt.drop(columns="base") > 0).sum().to_dict())
