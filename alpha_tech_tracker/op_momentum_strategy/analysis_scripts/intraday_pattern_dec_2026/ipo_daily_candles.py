"""Daily-candle rules for a newly listed stock (bars after the listing only).  Signals are known at a session's close.
Regular-session candles from SIP 5-min bars, half-days cut at their real close.  ADR = mean range of up to 20 sessions.
$10k a trade, one position per rule at a time, not compounded, net of COST bps round trip.
Entries  signal at the close of day t.  Exits:
  day     buy / short at the next 09:35 close, out at that session's close (never held overnight)
  1d 3d 5d  enter at the signal's close, out 1 / 3 / 5 closes later
  bar     enter at the close, out at the first close beyond the previous day's low (long) / high (short)
  ma8     enter at the close, out at the first close on the wrong side of the 8-day average (checked from the next day)
Break rules (intraday): the first 5-min close beyond yesterday's high / low, with a daily setup, to the session's close.
Halves are split at the middle session.  Luck check: every calendar week gets a random sign for all rules together.
usage: ipo_daily_candles.py TICKER LISTING_DATE [--end YYYY-MM-DD] [--cost 15]"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import session_close

a_ = sys.argv[1:]
T, IPO = a_[0].upper(), date.fromisoformat(a_[1])
END = date.fromisoformat(a_[a_.index("--end") + 1]) if "--end" in a_ else date(2026, 12, 24)
COST = float(a_[a_.index("--cost") + 1]) if "--cost" in a_ else 15.0
x = fetch_bars([T, "QQQ"], date(2026, 1, 2), END, source="alpaca", feed=DataFeed.SIP)[T]
x = x[(x.index.time >= time(9, 30)) & (x.index.time < time(16, 0))]
g = {d: y[y.index.time < session_close(d)] for d, y in x.groupby(x.index.date) if d >= IPO}
days = sorted(g); n = len(days)
o, h, l, c, v, c935 = (np.array(z, float) for z in zip(*[(y.Open.iloc[0], y.High.max(), y.Low.min(), y.Close.iloc[-1], y.Volume.sum(), y.Close.iloc[0]) for y in (g[d] for d in days)]))
full = np.array([len(g[d]) == 78 for d in days])
S = pd.Series; sh = lambda a, k=1: S(a).shift(k).values
rng = h - l; adr = S(rng).rolling(20, min_periods=5).mean().values           # through day t (known at its close)
ma8, ma20 = S(c).rolling(8, min_periods=5).mean().values, S(c).rolling(20, min_periods=10).mean().values
hi10, lo10 = S(h).rolling(10, min_periods=5).max().values, S(l).rolling(10, min_periods=5).min().values
body, pos = (c - o) / adr, (c - l) / rng; ab = np.abs(body)
upw, dnw = (h - np.maximum(o, c)) / rng, (np.minimum(o, c) - l) / rng
po, ph, pl, pc = sh(o), sh(h), sh(l), sh(c); rvol = v / S(v).rolling(20, min_periods=5).mean().values
newlo = (l <= lo10) | (pl <= sh(lo10)); newhi = (h >= hi10) | (ph >= sh(hi10))        # a 10-day extreme today or yesterday
side8 = np.sign(c - ma8); slope8 = np.sign(ma8 - sh(ma8, 3)); run5 = (c - sh(c, 5)) / adr
sgn = np.sign(c - o); nr = rng <= S(rng).rolling(5).min().values; inside = (h <= ph) & (l >= pl)
pick = lambda lo_, sh_: np.where(lo_, 1, np.where(sh_, -1, 0))
sig = {
    "MA8 side (follow the leg)": side8,
    "MA8 side + MA8 sloping the same way": np.where(side8 == slope8, side8, 0),
    "MA8 cross today": np.where(side8 == -sh(side8), side8, 0),
    "MA8 + MA20 same side": np.where(side8 == np.sign(c - ma20), side8, 0),
    "pullback in the leg: MA8 trend, candle against it": np.where((side8 == slope8) & (sgn == -side8), side8, 0),
    "turn candle: big body from a 10-day extreme": pick((body > .5) & (pos > .7) & newlo, (body < -.5) & (pos < .3) & newhi),
    "tired candle: small body / long wick at 10-day extreme": pick((h < 1e9) & (l <= lo10) & ((ab < .2) | (dnw > .5)), (h >= hi10) & ((ab < .2) | (upw > .5))),
    "hammer / shooting star (any place)": pick((dnw > .5) & (ab < .4) & (upw < .2), (upw > .5) & (ab < .4) & (dnw < .2)),
    "engulfing": pick((c > po) & (o <= pc) & (sgn > 0) & (sh(sgn) < 0), (c < po) & (o >= pc) & (sgn < 0) & (sh(sgn) > 0)),
    "big candle go (body > 0.7 ADR)": np.where(ab > .7, sgn, 0),
    "big candle fade (body > 0.7 ADR)": np.where(ab > .7, -sgn, 0),
    "big candle + volume > 1.3x go": np.where((ab > .5) & (rvol > 1.3), sgn, 0),
    "strong / weak close go (top / bottom 20%)": pick(pos > .8, pos < .2),
    "strong / weak close fade": pick(pos < .2, pos > .8),
    "3 same-color candles go": np.where((sgn == sh(sgn)) & (sgn == sh(sgn, 2)), sgn, 0),
    "3 same-color candles fade": np.where((sgn == sh(sgn)) & (sgn == sh(sgn, 2)), -sgn, 0),
    "close beyond yesterday's high / low go": pick(c > ph, c < pl),
    "10-day closing high / low go": pick(c >= S(c).rolling(10, min_periods=5).max().values, c <= S(c).rolling(10, min_periods=5).min().values),
    "stretched > 1.5 ADR from MA8 fade": np.where(np.abs(c - ma8) > 1.5 * adr, -side8, 0),
    "5-day move > 2 ADR fade": np.where(np.abs(run5) > 2, -np.sign(run5), 0),
    "doji (body < 0.15 ADR): against the 5-day move": np.where(ab < .15, -np.sign(run5), 0),
    "narrow / inside day: MA8 side": np.where(nr | inside, side8, 0),
    "outside day go": np.where((h > ph) & (l < pl), sgn, 0),
}
W0 = 7  # first signal day: 8 sessions of candles
trades = {}


def add(name, rows):
    if len(rows) >= 6:
        trades[name] = rows


for nm, s in sig.items():
    s = np.nan_to_num(np.asarray(s, float))
    for sd, w in (("both", s), ("long", np.where(s > 0, 1, 0)), ("short", np.where(s < 0, -1, 0))):
        add(f"{nm} | {sd} | day", [(t + 1, w[t] * (c[t + 1] / c935[t + 1] - 1) * 1e4 - COST, 1) for t in range(W0, n - 1) if w[t] and full[t + 1]])
        for lab, k in (("1d", 1), ("3d", 3), ("5d", 5), ("bar", 0), ("ma8", 0)):
            rows, free = [], 0
            for t in range(W0, n - 1):
                if not w[t] or t < free:
                    continue
                if k:
                    e = t + k
                    if e >= n:
                        break
                else:
                    e = t + 1
                    while e < n - 1 and not (w[t] * (c[e] - (pl[e] if w[t] > 0 else ph[e])) < 0 if lab == "bar" else w[t] * (c[e] - ma8[e]) < 0):
                        e += 1
                rows.append((t, w[t] * (c[e] / c[t] - 1) * 1e4 - COST, e - t)); free = e
            add(f"{nm} | {sd} | {lab}", rows)
# intraday breaks of yesterday's range
first = {}
for t in range(W0 + 1, n):
    if full[t]:
        C = g[days[t]].Close.values
        for b in range(0, 66):
            if C[b] > h[t - 1] or C[b] < l[t - 1]:
                first[t] = (b, 1 if C[b] > h[t - 1] else -1, C); break
setups = {"any day": lambda t, s: True, "with MA8": lambda t, s: side8[t - 1] == s, "against MA8": lambda t, s: side8[t - 1] == -s,
          "after narrow / inside day": lambda t, s: nr[t - 1] or inside[t - 1], "after a big candle": lambda t, s: ab[t - 1] > .7,
          "opened inside": lambda t, s: l[t - 1] <= o[t] <= h[t - 1], "yesterday's candle the same way": lambda t, s: sgn[t - 1] == s}
for nm, fn in setups.items():
    for act, m in (("go", 1), ("fade", -1)):
        r = [(t, m * s * (C[-1] / C[b] - 1) * 1e4 - COST, 1, m * s) for t, (b, s, C) in first.items() if fn(t, s)]
        add(f"break of yesterday's range, {nm}: {act} | both | day", [z[:3] for z in r])
        add(f"break of yesterday's range, {nm}: {act} | long | day", [z[:3] for z in r if z[3] > 0])
        add(f"break of yesterday's range, {nm}: {act} | short | day", [z[:3] for z in r if z[3] < 0])

mid = (W0 + n) // 2; names = list(trades); R = len(names)
print(f"{T} daily candles {days[0]}..{days[-1]}, {n} sessions; signals from {days[W0]}; halves split at {days[mid]}; cost {COST:.0f} bps; {R} rules")
M1, M2 = np.zeros((n, R)), np.zeros((n, R)); N = np.array([len(trades[k]) for k in names]); fe = np.zeros((2, R)); ss = np.zeros(R)
for j, k in enumerate(names):
    for t, p, _ in trades[k]:
        (M1 if t < mid else M2)[t, j] += p + COST; fe[0 if t < mid else 1, j] += COST; ss[j] += (p + COST) ** 2
A, B = M1.sum(0) - fe[0], M2.sum(0) - fe[1]; Tt = A + B
tstat = lambda tot: tot / N / np.sqrt(np.maximum((ss - 2 * COST * (tot + COST * N) + COST ** 2 * N) / N - (tot / N) ** 2, 1e-9) / (N - 1))
tv = tstat(Tt); big = N >= 10
wk = np.array([d.isocalendar()[0] * 100 + d.isocalendar()[1] for d in days]); uw, wi = np.unique(wk, return_inverse=True)
W1 = np.array([M1[wi == i].sum(0) for i in range(len(uw))]); W2 = np.array([M2[wi == i].sum(0) for i in range(len(uw))])
r_ = np.random.default_rng(3); mt, mx, bp = [], [], []
for _ in range(5000):
    z = r_.choice([-1, 1], len(uw)); a, b = z @ W1 - fe[0], z @ W2 - fe[1]; q = a + b
    mt.append(tstat(q)[big].max()); mx.append(q.max()); bp.append(((a > 0) & (b > 0) & big).sum())


def show(j):
    p = np.array([z[1] for z in trades[names[j]]]); hold = np.mean([z[2] for z in trades[names[j]]]); k1 = sum(z[0] < mid for z in trades[names[j]])
    cu = np.r_[0, np.cumsum(p)]; dd = (cu - np.maximum.accumulate(cu)).min()
    return (f"  {names[j]:76s} {A[j]:+6.0f}/{k1:<3d}{B[j]:+6.0f}/{len(p) - k1:<3d}| {Tt[j]:+6.0f}/{len(p):<3d} {p.mean():+5.0f}/tr win {np.mean(p > 0):3.0%} hold {hold:4.1f}d "
            f"t {tv[j]:+.1f} dd {dd:+6.0f} w/o best 2 {np.sort(p)[:-2].sum():+6.0f}")


rk = lambda a, b: S(a).rank().corr(S(b).rank())
print("\nA. every signal, both sides, each exit: total $ (trades)")
ex = ["day", "1d", "3d", "5d", "bar", "ma8"]; print(f"  {'':56s}" + "".join(f"{e:>14s}" for e in ex))
for nm in sig:
    print(f"  {nm:56s}" + "".join(f"{Tt[names.index(f'{nm} | both | {e}')]:+8.0f} ({N[names.index(f'{nm} | both | {e}')]:3d})" if f"{nm} | both | {e}" in names else f"{'-':>14s}" for e in ex))
print("\nB. top 12 on the first half ($ / trades: first half, second half | all)")
top = [j for j in np.argsort(-A) if big[j]][:12]; [print(show(j)) for j in top]
print(f"   the 12: first half {A[top].mean():+.0f} a rule, second {B[top].mean():+.0f}; all rules second {B[big].mean():+.0f}; rank correlation between halves {rk(A[big], B[big]):+.2f}")
print("\nC. positive in both halves, by t (hindsight)")
[print(show(j)) for j in [j for j in np.argsort(-tv) if big[j] and A[j] > 0 and B[j] > 0][:22]]
print(f"\n   positive in both halves {((A > 0) & (B > 0) & big).sum()} of {big.sum()}; random signs {np.mean(bp):.0f} on average, 95th pct {np.percentile(bp, 95):.0f}")
print(f"   best t {tv[big].max():.1f}: luck gives one as good {np.mean(np.array(mt) >= tv[big].max()):.0%} of the time; best total {Tt.max():+.0f}: {np.mean(np.array(mx) >= Tt.max()):.0%}")
print("\nD. break rules"); [print(show(j)) for j, k in enumerate(names) if k.startswith("break") and "both" in k]
bh = (c[-1] / c[W0] - 1) * 1e4; print(f"\n   buy and hold from {days[W0]}: {bh:+.0f}")
pd.to_pickle(dict(days=days, trades=trades), f"ipo_daily_candles_{T}.pkl")
