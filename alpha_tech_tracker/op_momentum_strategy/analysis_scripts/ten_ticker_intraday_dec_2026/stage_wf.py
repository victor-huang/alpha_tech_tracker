"""Stock stage (trending down / consolidation / trending up) and monthly walk-forward pattern re-finding for one ticker.
$10k a trade, P&L in $, cost = max(15 bps, 1 tick + 5 bps), sessions with a prior close below $10 skipped.

Stage, known before the open (prior daily closes only), two definitions fixed in advance:
  ma: up = prior close > MA50, MA20 > MA50, MA50 up over 10 sessions; down = the mirror; else consolidation
  er: 20-session efficiency ratio (net move / sum of |daily moves|) >= +0.35 up, <= -0.35 down, else consolidation
Selection procedure (fixed): candidates = pattern variants with MIN trades and a positive total in both halves of the fit
window (by date); one variant per entry (better exit); top K by fit total.
Walk-forward schemes, every one decided only from data before the day it trades:
  M-N      each month, top 3 from the previous N months (N = 3, 6, 12), traded all month
  S-ma/er  each month, per stage, top 2 from the previous 12 months' sessions in that stage; each day trades its stage's picks
  T-ma/er  re-find on transition: when the stage changes, top 2 from the latest 120 sessions of the new stage
           (all history before today); kept until the next change
  book     a textbook stage map, no fitting: up = 10:00 follow, longs only; down = 10:00 follow, shorts only;
           consolidation = 12:00 range fade (stops 0.3 ADR)
  agree    the QBTS 10:00 gap + trend agree rule (fixed)
usage: stage_wf.py TICKER"""
import os
import sys

os.environ.setdefault("LAB_START", "2020-01-01")
T = sys.argv[1].upper()
sys.argv = [sys.argv[0], T]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

f, C, var = lab.build()
n = len(f)
P = {k: lab.single(C, v) for k, v in var.items()}
SIDE = {k: v[1] for k, v in var.items()}
keys = list(P)
M = np.column_stack([P[k] for k in keys])  # sessions x variants, nan = no trade
yr = f.day.dt.year.values
mon = f.day.dt.to_period("M").values
months = sorted(set(mon))
STAGES = {"ma": f.st_ma.values, "er": f.st_er.values}
NAME = {1: "up", 0: "cons", -1: "down"}


def select(idx, k=3, min_n=20):
    """Fixed procedure on the sessions idx (sorted)."""
    if len(idx) < 20:
        return []
    h1, h2 = idx[: len(idx) // 2], idx[len(idx) // 2:]
    cnt = np.sum(~np.isnan(M[idx]), 0)
    s1, s2, tot = np.nansum(M[h1], 0), np.nansum(M[h2], 0), np.nansum(M[idx], 0)
    ok = (cnt >= min_n) & (s1 > 0) & (s2 > 0)
    best = {}
    for j in np.nonzero(ok)[0]:
        base = keys[j].rsplit("/", 1)[0]
        if base not in best or tot[j] > tot[best[base]]:
            best[base] = j
    return sorted(best.values(), key=lambda j: -tot[j])[:k]


def day_pnl(i, cols):
    return np.nansum(M[i, cols]) if cols else 0.0, int(np.sum(~np.isnan(M[i, cols]))) if cols else 0


def report(name, pnl, ntr, picks_log=None):
    pnl, ntr = np.asarray(pnl) * 100, np.asarray(ntr)
    tr = pnl != 0
    out = {"scheme": name}
    for y in sorted(set(yr)):
        out[y] = round(pnl[yr == y].sum())
    act = pd.Series(pnl).groupby(mon).sum()
    out["total"] = round(pnl.sum()); out["trades"] = int(ntr.sum())
    out["$/trade"] = round(pnl.sum() / max(ntr.sum(), 1))
    out["months +"] = f"{(act > 0).sum()}/{(act != 0).sum()}"
    return out


pd.set_option("display.width", 260); pd.set_option("display.max_rows", 200); pd.set_option("display.max_columns", 30)
print(f"=== {T}: {n} sessions (prior close >= $10) {f.day.min():%Y-%m-%d}..{f.day.max():%Y-%m-%d}; $10k a trade")

# 1. stages
for s, st in STAGES.items():
    t = pd.crosstab(yr, pd.Series(st).map(NAME).values)
    runs = (pd.Series(st) != pd.Series(st).shift()).cumsum()
    print(f"\n-- stage '{s}': sessions by year; average run {pd.Series(st).groupby(runs.values).size().mean():.1f} sessions, "
          f"{int((np.diff(st) != 0).sum())} changes")
    print(t.to_string())
    print("   avg open->close % by stage (signed): " + "  ".join(
        f"{NAME[v]} {f.o2c[st == v].mean():+.2f} (|{f.o2c[st == v].abs().mean():.2f}|)" for v in (1, 0, -1)))

# 2. does a pattern's stage performance repeat? first half of the sessions vs second half
half = n // 2
print("\n-- per stage: pattern $/trade, first half of sessions vs second half (variants with 10+ trades in both)")
for s, st in STAGES.items():
    for v in (1, 0, -1):
        a = np.nonzero((st == v) & (np.arange(n) < half))[0]; b = np.nonzero((st == v) & (np.arange(n) >= half))[0]
        if len(a) < 20 or len(b) < 20:
            print(f"   {s} {NAME[v]:<5} too few sessions ({len(a)} / {len(b)})"); continue
        ca, cb = np.sum(~np.isnan(M[a]), 0), np.sum(~np.isnan(M[b]), 0)
        ok = (ca >= 10) & (cb >= 10)
        ma_, mb_ = np.nanmean(M[a], 0)[ok], np.nanmean(M[b], 0)[ok]
        rc = pd.Series(ma_).rank().corr(pd.Series(mb_).rank())
        top = select(a, 3, 10)
        tb = sum(np.nansum(M[b, j]) for j in top) * 100
        print(f"   {s} {NAME[v]:<5} sessions {len(a):3d}/{len(b):3d}  rank corr {rc:+.2f}  "
              f"top 3 of the first half -> second half {tb:+8.0f} $  ({', '.join(keys[j] for j in top) or 'none'})")

# 3. walk-forward schemes
res = []
mi = {m: np.nonzero(mon == m)[0] for m in months}
for N in (3, 6, 12):
    pnl, ntr = np.zeros(n), np.zeros(n, int)
    for j, m in enumerate(months):
        fit = np.nonzero((mon < m) & (mon >= m - N))[0]
        cols = select(fit, 3, 10 if N == 3 else 20)
        for i in mi[m]:
            pnl[i], ntr[i] = day_pnl(i, cols)
    res.append(report(f"M-{N}: monthly top 3 from previous {N} months", pnl, ntr))
for s, st in STAGES.items():
    pnl, ntr = np.zeros(n), np.zeros(n, int)
    for m in months:
        picks = {v: select(np.nonzero((mon < m) & (mon >= m - 12) & (st == v))[0], 2, 10) for v in (1, 0, -1)}
        for i in mi[m]:
            pnl[i], ntr[i] = day_pnl(i, picks[st[i]])
    res.append(report(f"S-{s}: monthly per-stage top 2 (12 months)", pnl, ntr))
    pnl, ntr = np.zeros(n), np.zeros(n, int)
    cur, cols = None, []
    for i in range(n):
        if st[i] != cur:
            cur = st[i]
            hist = np.nonzero((np.arange(n) < i) & (st == cur))[0][-120:]
            cols = select(hist, 2, 10) if len(hist) >= 40 else []
        pnl[i], ntr[i] = day_pnl(i, cols)
    res.append(report(f"T-{s}: re-find on stage change (last 120 same-stage)", pnl, ntr))
# textbook map
fol, fade = P["mom@10:00/s"], P["posfade@12:00/s"]
sf = SIDE["mom@10:00/s"]
for s, st in STAGES.items():
    x = np.where(st == 1, np.where(sf > 0, fol, np.nan), np.where(st == -1, np.where(sf < 0, fol, np.nan), fade))
    res.append(report(f"book-{s}: textbook stage map (no fitting)", np.nan_to_num(x), (~np.isnan(x)).astype(int)))
g_ = ~np.isnan(P["gapfollow@10:00/s"]); t_ = ~np.isnan(P["trend20@10:00/c"])
ag = np.where(g_ & t_, P["mom@10:00/s"], np.nan)
res.append(report("agree: QBTS gap + trend agree rule", np.nan_to_num(ag), (~np.isnan(ag)).astype(int)))
for s, st in STAGES.items():
    for v in (1, 0, -1):
        x = np.where(st == v, ag, np.nan)
        res.append(report(f"   agree rule on '{s}' {NAME[v]} days", np.nan_to_num(x), (~np.isnan(x)).astype(int)))
print("\n-- monthly walk-forward, $ by year")
print(pd.DataFrame(res).set_index("scheme").to_string())

# hindsight yardstick: best single variant per stage per year, picked on that same year
print("\n-- hindsight yardstick (not tradable): best variant per stage per year, chosen on that year")
for s, st in STAGES.items():
    row = []
    for y in sorted(set(yr)):
        tot = 0
        for v in (1, 0, -1):
            idx = (yr == y) & (st == v)
            if idx.sum():
                tot += max(0, np.nanmax(np.nansum(M[idx], 0)))
        row.append(f"{y}: {tot * 100 / 1000:+.1f}k")
    print(f"   {s}: " + "  ".join(row))
pd.to_pickle({"f": f, "res": pd.DataFrame(res)}, f"stage_wf_{T}.pkl")
