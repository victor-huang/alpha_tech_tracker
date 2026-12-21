"""Patterns that keep working year after year, not the year's top ones. $10k a trade, after costs, $10 filter.

Pool = the lab's 80 variants + mean-reversion / calendar / prior-day patterns added here, each also on MA-up / cons /
down days. Persistence measures by rule: years positive, worst year, t-stat of the trade P&L, rank in each year.

Hindsight-free tests (rules fixed below, applied mechanically):
  P1  chosen on 2020-23: >= 30 trades, positive in >= 3 of the 4 years, ranked by t-stat; top K -> 2024, 2025, 2026;
      compared with the top K by 2020-23 total (the "top ones") and with the whole pool
  P2  expanding walk-forward from 2023: each year, rules positive in >= 75% of the earlier years (3+ years), t >= 1.5,
      30+ trades; top K by t-stat traded the next year
Descriptive (hindsight): rules positive in 6+ of 7 years, with their rank among all rules each year.
usage: pattern_persistence.py TICKER"""
import os
import sys

os.environ.setdefault("LAB_START", "2020-01-01")
T = sys.argv[1].upper()
sys.argv = [sys.argv[0], T]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

K = 5
f, C, var = lab.build()
R_ = lab.RAW
O, H, L, vw, adr, pc = R_["O"], R_["H"], R_["L"], R_["vw"], R_["adr"], R_["pc"]
QO, QC = R_["QO"], R_["QC"]
n = len(f)
o0 = O[:, 0]
full = np.arange(n)
yr = f.day.dt.year.values
years = sorted(set(yr))

# ---- extra patterns (B = entry bar, S = side, stop = own level or None -> 0.3 ADR)
pats = {}


def put(name, B, S, stop=None):
    pats[name] = (np.asarray(B, int), np.nan_to_num(np.asarray(S, float)).astype(int), stop)


for lab_, b in (("10:30", 11), ("12:00", 29), ("14:00", 53)):
    mv = (C[:, b] - o0) / adr
    put(f"stretchfade@{lab_}", np.full(n, b), -np.sign(mv) * (np.abs(mv) > 0.6))
    dv = (C[:, b] - vw[:, b]) / adr
    put(f"vwapfade@{lab_}", np.full(n, b), -np.sign(dv) * (np.abs(dv) > 0.4))
# failed 30-min breakout: broke the 09:30-10:00 range, then a close back inside by 14:00 -> trade the other way
hi6, lo6 = H[:, :6].max(1), L[:, :6].min(1)
Bf, Sf, stf = np.zeros(n, int), np.zeros(n), np.full(n, np.nan)
for i in range(n):
    side, ext = 0, np.nan
    for b in range(6, 54):
        if side == 0:
            if C[i, b] > hi6[i]:
                side, ext = 1, H[i, b]
            elif C[i, b] < lo6[i]:
                side, ext = -1, L[i, b]
        else:
            ext = max(ext, H[i, b]) if side > 0 else min(ext, L[i, b])
            if (side > 0 and C[i, b] < hi6[i]) or (side < 0 and C[i, b] > lo6[i]):
                Bf[i], Sf[i], stf[i] = b, -side, ext
                break
put("failbreak", Bf, Sf, stf)
gap = f.gap.values
s5 = np.sign(C[:, 5] - o0)
gs = np.sign(gap)
put("gapfade-conf@10:00", np.full(n, 5), -gs * (np.abs(gap) > 0.5) * (s5 == -gs))
put("gapfade-mid@09:35", np.zeros(n), -gs * (np.abs(gap) > 0.25) * (np.abs(gap) <= 0.5))
b0 = (H[:, 0] - L[:, 0]) / adr
d0 = np.sign(C[:, 0] - O[:, 0])
put("bigbar-fade@09:35", np.zeros(n), -d0 * (b0 > 0.25))
# prior day (previous row; sessions are consecutive except at the $10 filter edges)
po2c = np.r_[np.nan, ((C[:-1, 77] - O[:-1, 0]) / adr[:-1])]
prng = np.r_[np.nan, (H[:-1].max(1) - L[:-1].min(1)) / adr[:-1]]
put("prevbig-fade@09:35", np.zeros(n), -np.sign(po2c) * (np.abs(po2c) > 0.8))
put("prevbig-follow@09:35", np.zeros(n), np.sign(po2c) * (np.abs(po2c) > 0.8))
narrow = prng < 0.7
put("narrowprev-drive@09:35", np.zeros(n), d0 * narrow, np.where(d0 > 0, L[:, 0], H[:, 0]))
q30 = np.sign(QC[:, 11] / QO - 1); s30 = np.sign(C[:, 11] - o0)
put("qqq-catchup@10:30", np.full(n, 11), q30 * (s30 == -q30))
dow = f.day.dt.dayofweek.values
for d_, nm in enumerate(["mon", "tue", "wed", "thu", "fri"]):
    put(f"long-{nm}@09:35", np.zeros(n), (dow == d_).astype(int))
    put(f"short-{nm}@09:35", np.zeros(n), -(dow == d_).astype(int))
put("lasthour-fade@15:00", np.full(n, 65), -np.sign(C[:, 65] - o0) * (np.abs(C[:, 65] - o0) / adr > 0.5))
LONG = os.environ.get("PP_LONG") == "1"
SUF = "_long" if LONG else ""  # long-only run: shorts dropped, extra buy patterns, files *_long
if LONG:
    one = np.ones(n, int)
    for b_, tag in ((11, "10:30"), (29, "12:00"), (41, "13:00")):
        put(f"dipbuy@{tag}", np.full(n, b_), one * ((o0 - C[:, b_]) / adr > 0.5))
        put(f"upbuy@{tag}", np.full(n, b_), one * ((C[:, b_] - o0) / adr > 0.5))
    put("earlylow-buy@12:00", np.full(n, 29), one * (L[:, :12].min(1) <= L[:, :30].min(1)) * (C[:, 29] > o0))
    put("strong-close@15:00", np.full(n, 65), one * ((C[:, 65] - o0) / adr > 0.5))
    pclose_pos = np.r_[np.nan, (C[:-1, 77] - L[:-1].min(1)) / np.maximum(H[:-1].max(1) - L[:-1].min(1), 1e-9)]
    put("prevweak-buy@09:35", np.zeros(n), one * (pclose_pos < 0.2))
    put("prevstrong-buy@09:35", np.zeros(n), one * (pclose_pos > 0.8))
    vwB = vw[:, 11] if vw.ndim == 2 else None
    if vwB is not None:
        put("vwap-reclaim@11:00", np.full(n, 17), one * (C[:, 11] < vw[:, 11]) * (C[:, 17] > vw[:, 17]))

for name, (B, S, stop) in pats.items():
    ent = C[full, B]
    st = np.where(np.isnan(stop), ent - S * 0.3 * adr, stop) if stop is not None else ent - S * 0.3 * adr
    E = np.full(n, 77)
    for i in np.nonzero(S)[0]:
        hit = np.nonzero(S[i] * (C[i, B[i] + 1:] - st[i]) < 0)[0]
        if len(hit):
            E[i] = B[i] + 1 + hit[0]
    var[name + "/c"] = (B, S, np.full(n, 77))
    var[name + "/s"] = (B, S, E)

st_ma = f.st_ma.values
if LONG:
    var = {k: (B, np.where(np.asarray(S) > 0, S, 0), E) for k, (B, S, E) in var.items()}
base = {k: lab.single(C, v) * 100 for k, v in var.items()}  # $ at $10k
g_ = ~np.isnan(base["gapfollow@10:00/s"]); t_ = ~np.isnan(base["trend20@10:00/c"])
base["agree@10:00/s"] = np.where(g_ & t_, base["mom@10:00/s"], np.nan)  # the QBTS gap + trend agree rule
R = {}
for k, x in base.items():
    R[k + "|all"] = x
    for s, nm in ((1, "up"), (0, "cons"), (-1, "down")):
        R[f"{k}|ma-{nm}"] = np.where(st_ma == s, x, np.nan)
names = list(R)
X = np.column_stack([R[k] for k in names])
Y = np.array([np.nansum(X[yr == y], 0) for y in years])            # $ by year x rule
N = np.array([np.sum(~np.isnan(X[yr == y]), 0) for y in years])     # trades


def tstat(cols, m):
    x = X[m][:, cols]
    mu = np.nanmean(x, 0); sd = np.nanstd(x, 0, ddof=1); k = np.sum(~np.isnan(x), 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return mu / (sd / np.sqrt(k))


def dedupe(idx, score):
    """one rule per pattern base + stage (drop the other exit and the drive>0.05 twin)"""
    seen, out = set(), []
    for i in sorted(idx, key=lambda i: -score[i]):
        b, s = names[i].split("|")
        key = b.rsplit("/", 1)[0].replace("drive>0.05", "drive") + "|" + s
        if key not in seen:
            seen.add(key); out.append(i)
    return out


def cell(cols, y):
    m = yr == y
    x = X[m][:, cols]; v = np.nansum(x); k = int(np.sum(~np.isnan(x)))
    return f"{v / 1000:+.1f}k/{k}" + (f" ({v / k:+.0f})" if k else "")


pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
ny = len(years)
print(f"=== {T}: {n} sessions {f.day.min():%Y-%m-%d}..{f.day.max():%Y-%m-%d}; pool {len(names)} rules "
      f"({len(var)} variants x all / MA-up / cons / down); $ at $10k a trade after costs")

# ---- descriptive: persistent rules over all years (hindsight)
pos = (Y > 0) & (N >= 3)
npos = pos.sum(0)
tot = Y.sum(0); trades = N.sum(0)
tall = tstat(np.arange(len(names)), np.ones(n, bool))
rank = (-Y).argsort(1).argsort(1) + 1  # rank among all rules each year (1 = best)
pd.to_pickle({"names": names, "Y": Y, "N": N, "years": years, "X": X, "day": f.day.values, "st_ma": st_ma}, f"persistence_{T}{SUF}.pkl")
need = ny - 1
idx = [i for i in range(len(names)) if npos[i] >= need and trades[i] >= 40 and tot[i] > 0]
idx = dedupe(idx, tall)
print(f"\n-- descriptive (hindsight): rules positive in {need}+ of {ny} years, 40+ trades; rank = place among all "
      f"{len(names)} rules that year")
print(f"   by chance with 50/50 years about {len(names) * (ny + 1) / 2 ** ny:.0f} rules would do this; found "
      f"{int(np.sum((npos >= need) & (trades >= 40) & (tot > 0)))} before de-duplication, {len(idx)} after")
rows = []
for i in idx[:30]:
    r = {"rule": names[i], "yrs+": f"{npos[i]}/{ny}", "total": f"{tot[i] / 1000:+.1f}k", "trades": trades[i],
         "$/tr": round(tot[i] / trades[i]), "t": round(tall[i], 1)}
    for j, y in enumerate(years):
        r[str(y)] = f"{Y[j, i] / 1000:+.1f}k #{rank[j, i]}"
    rows.append(r)
if rows:
    print(pd.DataFrame(rows).set_index("rule").to_string())


def report(label, cols, test_years):
    return f"   {label:<34}" + "  ".join(f"{y}: {cell(cols, y)}" for y in test_years)


# ---- P1: choose on 2020-23 by persistence, test 2024-26
fit_y = [y for y in years if y <= 2023]; test_y = [y for y in years if y >= 2024]
if not fit_y:
    sys.exit(0)
fm = np.isin(yr, fit_y)
jf = [years.index(y) for y in fit_y]
Yf, Nf = Y[jf], N[jf]
tf = tstat(np.arange(len(names)), fm)
ok = (Nf.sum(0) >= 30) & (((Yf > 0) & (Nf >= 3)).sum(0) >= len(fit_y) - 1) & (Yf.sum(0) > 0)
pers = dedupe(np.nonzero(ok)[0], np.nan_to_num(tf))[:K]
topt = dedupe(np.nonzero(Nf.sum(0) >= 30)[0], Yf.sum(0))[:K]
print(f"\n-- P1: chosen on {fit_y[0]}-{fit_y[-1]}, tested on {test_y[0]}-{test_y[-1]} "
      f"({int(ok.sum())} rules pass the persistence screen)")
print(report(f"persistent top {K} (by t-stat)", pers, test_y))
print(report(f"top {K} by {fit_y[0]}-{fit_y[-1]} total", topt, test_y))
print(report(f"all {int(ok.sum())} persistent rules", list(np.nonzero(ok)[0]), test_y))
print(report("whole pool", list(range(len(names))), test_y))
for i in pers:
    print(f"   persistent: {names[i]:<34} fit yrs+ {int(((Yf[:, i] > 0) & (Nf[:, i] >= 3)).sum())}/{len(fit_y)} "
          f"t {tf[i]:+.1f}  fit $/tr {Yf[:, i].sum() / Nf[:, i].sum():+.0f}  ->  " +
          "  ".join(f"{y}: {cell([i], y)}" for y in test_y))
for i in topt:
    print(f"   top total : {names[i]:<34} fit {Yf[:, i].sum() / 1000:+.1f}k  ->  " +
          "  ".join(f"{y}: {cell([i], y)}" for y in test_y))

# ---- P2: expanding walk-forward
print(f"\n-- P2: expanding walk-forward, each year: positive in >= 75% of earlier years (3+), t >= 1.5, 30+ trades; "
      f"top {K} by t")
tot_p2 = 0
for y in years:
    prior = [p for p in years if p < y]
    if len(prior) < 3:
        continue
    jp = [years.index(p) for p in prior]
    m = np.isin(yr, prior)
    tp = tstat(np.arange(len(names)), m)
    okp = (N[jp].sum(0) >= 30) & (((Y[jp] > 0) & (N[jp] >= 3)).sum(0) >= np.ceil(0.75 * len(prior))) & (tp >= 1.5)
    pick = dedupe(np.nonzero(okp)[0], np.nan_to_num(tp))[:K]
    v = np.nansum(X[yr == y][:, pick]) if pick else 0.0
    k = int(np.sum(~np.isnan(X[yr == y][:, pick]))) if pick else 0
    tot_p2 += v
    print(f"   {y}: {v / 1000:+.1f}k/{k}" + (f" ({v / k:+.0f})" if k else "") + f"  [{int(okp.sum())} pass]  " +
          ", ".join(names[i] for i in pick))
print(f"   total {tot_p2 / 1000:+.1f}k")
pd.to_pickle({"names": names, "Y": Y, "N": N, "years": years, "X": X, "day": f.day.values, "st_ma": st_ma}, f"persistence_{T}{SUF}.pkl")
