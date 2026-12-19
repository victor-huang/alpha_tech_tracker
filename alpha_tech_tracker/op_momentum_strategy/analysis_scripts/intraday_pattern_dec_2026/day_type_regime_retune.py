"""Re-tune by daily regime instead of by time.  Same 63 candidate rules as day_type_retune.py.
Daily regime from the prior close (REGIME env):
  fast (default): up = close > MA50, MA20 > MA50, MA20 rising over 5 sessions; down = mirror;
                  consolidation = 20-session efficiency ratio < 0.2; else transition; a change counts after 3 sessions.
  slow:           up = close > MA200, MA50 > MA200, MA50 rising over 10 sessions; down = mirror;
                  consolidation = 60-session efficiency ratio < 0.15; else transition; a change counts after 5 sessions.
Rule conditions use fixed cut points: terciles of 26H1 pooled over the tickers (features are scale-free).
Schemes (each session decided from earlier sessions only):
  drive      09:35 drive every day
  time125    best rule on the ticker's last 125 sessions, re-picked monthly
  A regime   best rule on the ticker's past sessions in today's regime
  B pooled   best rule on all tickers' past sessions in today's regime
  C event    best rule on the ticker's sessions since its last confirmed regime change (>= 20 sessions, else no trade)
  E yearly   best rule per regime pooled over tickers on all years before this one, fixed for the year
  D fixed    best rule per regime pooled on 26H1, applied to every year (out of sample except 26H1)
A pick needs >= MIN_N trades and a positive sum, else no trade.  $10k a trade, 10 bps RT.
usage: [PKL=day_type_discovery_2020.pkl] [REGIME=fast|slow] [WF_START=2020-07-01] day_type_regime_retune.py
"""
import os

import numpy as np
import pandas as pd

import sndk_patterns as sp

REGIME = os.environ.get("REGIME", "fast")
PKLS = os.environ.get("PKL", "day_type_discovery.pkl,day_type_discovery_set2.pkl").split(",")
WF_START = pd.Timestamp(os.environ.get("WF_START", "2025-07-01"))
MIN_N = 12
FEATS = {"drive": ["gap_with_drive", "prev_with_drive", "ma20_with_drive", "ret10_with_drive", "bar1_adr", "bar1_vol"],
         "follow30": ["m30_adr", "r30_adr", "vol30", "loc30_with_30", "gap_with_30", "ma20_with_30", "ret10_with_30"],
         "fade30": ["m30_adr", "r30_adr", "vol30", "loc30_with_30", "gap_with_30", "ma20_with_30", "ret10_with_30"]}
pd.set_option("display.width", 250)

df = pd.concat([pd.read_pickle(p) for p in PKLS]).drop_duplicates(["ticker", "day"])
df["year"] = df.day.dt.year
df["seg"] = np.where(df.year < 2026, df.year.astype(str), np.where(df.day.dt.month <= 6, "26H1", "26H2"))


def regimes(t):
    days, bars = sp.load(t)
    c = pd.Series(bars[:, 3, -1], index=pd.to_datetime(days))
    if REGIME == "slow":
        f, s, slope, er_n, er_t, hold = 50, 200, 10, 60, 0.15, 5
    else:
        f, s, slope, er_n, er_t, hold = 20, 50, 5, 20, 0.2, 3
    mf, ms = c.rolling(f).mean(), c.rolling(s).mean()
    er = (c - c.shift(er_n)).abs() / c.diff().abs().rolling(er_n).sum()
    st = np.where(er < er_t, "consolidation",
                  np.where((c > ms) & (mf > ms) & (mf > mf.shift(slope)), "up",
                           np.where((c < ms) & (mf < ms) & (mf < mf.shift(slope)), "down", "transition")))
    st = pd.Series(st, index=c.index).where(ms.notna())
    conf, cur, run, prev = [], None, 0, None
    for x in st:
        run = run + 1 if x == prev else 1
        prev = x
        if isinstance(x, str) and (cur is None or (x != cur and run >= hold)):
            cur = x
        conf.append(cur)
    r = pd.DataFrame({"regime": pd.Series(conf, index=c.index).shift(1)})
    r["ticker"] = t
    return r.rename_axis("day").reset_index()


df = df.merge(pd.concat([regimes(t) for t in df.ticker.unique()]), on=["ticker", "day"], how="left")
df = df.dropna(subset=["regime"]).sort_values(["day", "ticker"]).reset_index(drop=True)

find = df[df.seg == "26H1"]
cols = {}
for tr, fs in FEATS.items():
    cols[f"{tr} every day"] = df[tr]
    for f in fs:
        q1, q2 = find[f].quantile([1 / 3, 2 / 3])
        for lab, lo, hi in [("low", -np.inf, q1), ("mid", q1, q2), ("high", q2, np.inf)]:
            cols[f"{tr} {f} {lab}"] = df[tr].where((df[f] > lo) & (df[f] <= hi))
R = pd.DataFrame(cols)
RULES = list(R.columns)
V, N = R.fillna(0).values, R.notna().values.astype(int)
NR = len(RULES)
SEGS = sorted(df.seg.unique())

print(f"regime = {REGIME}; sessions by year: " + str(df.groupby("year").size().to_dict()))
print("regime share of sessions:", df.regime.value_counts(normalize=True).round(2).to_dict())
spells = df.groupby("ticker").regime.apply(lambda s: s.ne(s.shift()).cumsum().value_counts().median())
print("median regime spell (sessions) by ticker:", spells.round(0).astype(int).to_dict())


def best(s, n):
    s = np.where(n >= MIN_N, s, -np.inf)
    k = int(np.argmax(s))
    return k if s[k] > 0 else None


# ---- necessary condition: rule-rank persistence between consecutive years, within each regime (pooled over tickers)
print("\n=== rank correlation of the 63 rules' totals, one year vs the next (pooled over tickers; rules with >= 20 trades in both)")
yrs = sorted(df.year.unique())
rows = []
for rg in ["all", "up", "down", "consolidation", "transition"]:
    m = np.ones(len(df), bool) if rg == "all" else (df.regime == rg).values
    out = {}
    for a, b in zip(yrs[:-1], yrs[1:]):
        ma, mb = m & (df.year == a).values, m & (df.year == b).values
        ok = (N[ma].sum(0) >= 20) & (N[mb].sum(0) >= 20)
        if ok.sum() >= 10:
            out[f"{a}->{b}"] = pd.Series(V[ma].sum(0)[ok]).rank().corr(pd.Series(V[mb].sum(0)[ok]).rank())
    out["mean"] = np.mean(list(out.values()))
    rows.append(pd.Series(out, name=rg))
print(pd.DataFrame(rows).round(2).to_string())

# ---- walk-forward
names = ["drive", "time125", "A regime", "B pooled", "C event", "E yearly", "D fixed"]
res = {k: np.full(len(df), np.nan) for k in names}
day, tick, regime, year = df.day.values, df.ticker.values, df.regime.values, df.year.values
month = df.day.dt.to_period("M").astype(str).values
sum_tr, n_tr = {}, {}      # (ticker, regime)
sum_r, n_r = {}, {}        # regime pooled
sum_ev, n_ev, len_ev = {}, {}, {}  # ticker since last change
last_reg = {}
hist_t = {}                # ticker -> list of row idx (past)
time_pick = {}
year_pick = {}
dfix = {}
for rg in df.regime.unique():
    m = (df.regime == rg).values & (df.seg == "26H1").values
    dfix[rg] = best(V[m].sum(0), N[m].sum(0))
zero = np.zeros(NR)
for d in np.unique(day):
    rows_d = np.flatnonzero(day == d)
    y = pd.Timestamp(d).year
    for i in rows_d:
        t, rg = tick[i], regime[i]
        if last_reg.get(t) != rg:
            sum_ev[t], n_ev[t], len_ev[t] = zero.copy(), zero.copy(), 0
            last_reg[t] = rg
        if pd.Timestamp(d) < WF_START:
            continue
        val = lambda k: 0.0 if k is None or np.isnan(R.iat[i, k]) else R.iat[i, k]
        res["drive"][i] = 0.0 if np.isnan(df.drive.iat[i]) else df.drive.iat[i]
        key = (t, month[i])
        if key not in time_pick:
            h = hist_t.get(t, [])[-125:]
            time_pick[key] = best(V[h].sum(0), N[h].sum(0)) if h else None
        res["time125"][i] = val(time_pick[key])
        res["A regime"][i] = val(best(sum_tr.get((t, rg), zero), n_tr.get((t, rg), zero)))
        res["B pooled"][i] = val(best(sum_r.get(rg, zero), n_r.get(rg, zero)))
        res["C event"][i] = val(best(sum_ev[t], n_ev[t]) if len_ev[t] >= 20 else None)
        if (y, rg) not in year_pick:
            m = (year < y) & (regime == rg)
            year_pick[(y, rg)] = best(V[m].sum(0), N[m].sum(0)) if m.any() else None
        res["E yearly"][i] = val(year_pick[(y, rg)])
        res["D fixed"][i] = val(dfix.get(rg))
    for i in rows_d:  # update after the session
        t, rg = tick[i], regime[i]
        for dct, ndct, k in [(sum_tr, n_tr, (t, rg)), (sum_r, n_r, rg)]:
            dct[k] = dct.get(k, zero) + V[i]; ndct[k] = ndct.get(k, zero) + N[i]
        sum_ev[t] = sum_ev[t] + V[i]; n_ev[t] = n_ev[t] + N[i]; len_ev[t] += 1
        hist_t.setdefault(t, []).append(i)

W = pd.DataFrame(res); W["ticker"] = tick; W["seg"] = df.seg.values; W["day"] = df.day.values
w = W[W.day >= WF_START]
print(f"\n=== walk-forward from {WF_START.date()}, $ total (10 tickers where listed; $10k a trade)")
s = w.groupby("seg")[names].sum().T
s["total"] = s.sum(1)
print(s.round(0).to_string())
print("D fixed is in sample on 26H1 only; E yearly first has a full prior year from 2021.")
mm = w.groupby(pd.to_datetime(w.day).dt.to_period("M"))[names].sum()
print("months positive:", {k: f"{(mm[k] > 0).sum()}/{len(mm)}" for k in names})
yy = w.groupby(pd.to_datetime(w.day).dt.year)[names].sum()
print("years positive:", {k: f"{(yy[k] > 0).sum()}/{len(yy)}" for k in names})
print("\nby ticker, total:\n", w.groupby("ticker")[names].sum().round(0).to_string())
print("\nD fixed picks:", {k: (RULES[v] if v is not None else "no trade") for k, v in dfix.items()})
print("E yearly picks:", {f"{y} {rg}": (RULES[v] if v is not None else "-") for (y, rg), v in sorted(year_pick.items())})
