"""Book over the tested tickers' default rules, at most 3 trades a day, $10k starting capital.

Prior close, ADR, MAs and prior-day features come from the lab's real-session daily series (half-days included).
Rules (each ticker's default from the findings doc; all chosen after seeing data, so this is a hindsight book):
  QBTS, RGTI, ASTS  agree@10:00/s (enter 10:00)          BE    gap fade@09:35/c (both sides)
  ALAB  prior-big-day fade|MA-down + weak-close buy|MA-down (09:35, two rules; one trade when both are the same long)
  CRWD  bounce-day buy: gap down > 0.5 ADR and first bar up (09:35)
  PLTR  gap-down buy: gap down > 0.5 ADR, buy at 09:35, hold to the close (BE's gap fade, buy side only)
  SNDK, CRWV  10:00 gap follow: gap > 0.16 ADR and 09:30-10:00 the same way, enter 10:00, stop 0.3 ADR (extra_rules.py)
  APP   09:45 QQQ-agree long: APP and QQQ both up since the open, buy at 09:45, hold to the close (extra_rules.py)
  MRNA  10:30 QQQ catch-up long, MA-up days: QQQ up since the open and MRNA down at 10:30 -> buy, hold to the close
Entry times are taken in order (09:35, 09:45, 10:00, 10:30); within a time the best record first.
Each day: signals ranked by the rule's average % a trade over earlier trades (5+ trades, else 0), earliest entry first. Sizing, from $10k:
  fixed    $10k a trade, not compounded (the study's standard; needs up to $30k buying power)
  third    each trade 1/3 of the account (no leverage), compounded
  full     each trade = the whole account (up to 3x intraday buying power on 3-trade days), compounded
Writes top3_book_days.csv and top3_book_trades.csv (every fired signal: its % a trade, its score that day, taken or not).
usage: top3_book.py [MAXPOS]"""
import sys
import numpy as np
import pandas as pd

MAXPOS = int(sys.argv[1]) if len(sys.argv) > 1 else 3
START = 10_000.0


def col(t, k, long=False):
    d = pd.read_pickle(f"persistence_{t}{'_long' if long else ''}.pkl")
    return pd.Series(d["X"][:, d["names"].index(k)] / 100, index=pd.to_datetime(d["day"]))  # % a trade


rules = {("QBTS", "agree"): (col("QBTS", "agree@10:00/s|all"), 1), ("RGTI", "agree"): (col("RGTI", "agree@10:00/s|all"), 1),
         ("ASTS", "agree"): (col("ASTS", "agree@10:00/s|all"), 1), ("BE", "gapfade"): (col("BE", "gapfade@09:35/c|all"), 0),
         ("ALAB", "prevbig-fade"): (col("ALAB", "prevbig-fade@09:35/c|ma-down"), 0),
         ("ALAB", "weak-close"): (col("ALAB", "prevweak-buy@09:35/c|ma-down", True), 0)}
g, dr = col("CRWD", "gapfade@09:35/c|all", True), col("CRWD", "drive@09:35/c|all", True)
rules[("CRWD", "bounce")] = (g.where(g.notna() & dr.notna()), 0)
rules[("PLTR", "gapdown-buy")] = (col("PLTR", "gapfade@09:35/c|all", True), 0)
ext = lambda t, k: pd.read_pickle(f"extra_{t}.pkl")[k]                      # extra_rules.py stores % a trade
rules[("SNDK", "gap10")] = (ext("SNDK", "gap"), 1)
rules[("CRWV", "gap10")] = (ext("CRWV", "gap"), 1)
rules[("APP", "qqq-agree-long")] = (ext("APP", "qqqA"), 0.5)
rules[("MRNA", "qqq-catchup")] = (col("MRNA", "qqq-catchup@10:30/c|ma-up", True), 1.5)
R = pd.DataFrame({f"{t}:{r}": s for (t, r), (s, _) in rules.items()}).sort_index()
# one position per trade: after a big down day ALAB's prior-big fade (long) and weak-close buy are the same 09:35 long
# held to the close (same P&L); hold it once
both = R["ALAB:prevbig-fade"].notna() & np.isclose(R["ALAB:prevbig-fade"], R["ALAB:weak-close"])
R.loc[both, "ALAB:weak-close"] = np.nan
slot = {f"{t}:{r}": w for (t, r), (_, w) in rules.items()}           # 0 = 09:35, 1 = 10:00
names = list(R.columns)
hist = {k: [] for k in names}
eq_third = eq_full = START
rows, picks, signals = [], [], []
for day, r in R.iterrows():
    fired = [k for k in names if not np.isnan(r[k])]
    score = {k: (np.mean(hist[k]) if len(hist[k]) >= 5 else 0.0) for k in fired}
    take = []
    for s_ in sorted(set(slot.values())):                              # 0 = 09:35, 0.5 = 09:45, 1 = 10:00, 1.5 = 10:30
        take += sorted([k for k in fired if slot[k] == s_], key=lambda k: -score[k])[:max(0, MAXPOS - len(take))]
    pct = [r[k] for k in take]
    fixed = sum(p * 100 for p in pct)                                  # $ at $10k a trade
    third = sum(eq_third / 3 * p / 100 for p in pct)
    full = sum(eq_full * p / 100 for p in pct)
    eq_third += third; eq_full += full
    rows.append(dict(day=day, n=len(take), fired=len(fired), fixed=fixed, third=third, full=full, eq_third=eq_third, eq_full=eq_full))
    for k in take:
        picks.append(dict(day=day, rule=k, pct=r[k]))
    signals += [dict(day=day, rule=k, pct=r[k], score=score[k], taken=k in take) for k in fired]
    for k in fired:                                                    # every fired signal updates its record
        hist[k].append(r[k])
d = pd.DataFrame(rows).set_index("day")
d = d[d.index >= "2020-01-01"]
P = pd.DataFrame(picks)
d.to_csv("top3_book_days.csv")
pd.DataFrame(signals).to_csv("top3_book_trades.csv", index=False)
print(f"=== book over {len(names)} ticker-rules, max {MAXPOS} trades a day, start ${START:,.0f}; {d.index[0].date()}..{d.index[-1].date()}")
print(f"   days with a signal {int((d.fired > 0).sum())}, trades {int(d.n.sum())}, days capped (more than {MAXPOS} fired) {int((d.fired > MAXPOS).sum())}")


def dd(eq):
    return (eq / eq.cummax() - 1).min() * 100


fx_eq = START + d.fixed.cumsum()
print("\n-- by year")
print(f"  {'year':5s} {'trades':>6s} | {'fixed $10k: $':>14s} {'% of $10k':>9s} | {'1/3 acct: end $':>15s} {'yr %':>6s} | {'full acct: end $':>16s} {'yr %':>6s}")
prev_t = prev_f = START
for y, g_ in d.groupby(d.index.year):
    et, ef = g_.eq_third.iloc[-1], g_.eq_full.iloc[-1]
    print(f"  {y:5d} {int(g_.n.sum()):6d} | {g_.fixed.sum():+14,.0f} {g_.fixed.sum() / 100:+8.1f}% | {et:15,.0f} {(et / prev_t - 1) * 100:+5.1f}% |"
          f" {ef:16,.0f} {(ef / prev_f - 1) * 100:+5.1f}%")
    prev_t, prev_f = et, ef
print(f"  total {int(d.n.sum()):5d} | {d.fixed.sum():+14,.0f} {d.fixed.sum() / 100:+8.1f}% | {d.eq_third.iloc[-1]:15,.0f} {(d.eq_third.iloc[-1] / START - 1) * 100:+5.0f}% |"
      f" {d.eq_full.iloc[-1]:16,.0f} {(d.eq_full.iloc[-1] / START - 1) * 100:+5.0f}%")
print(f"  max drawdown: fixed ${(fx_eq - fx_eq.cummax()).min():+,.0f}; 1/3 acct {dd(d.eq_third):+.1f}%; full acct {dd(d.eq_full):+.1f}%")
print("\n-- trades and P&L by rule (fixed $10k a trade)")
P["usd"] = P.pct * 100
s = P.groupby("rule").agg(trades=("usd", "size"), usd=("usd", "sum"), per=("usd", "mean"), win=("usd", lambda x: (x > 0).mean()))
print(s.sort_values("usd", ascending=False).round(0).to_string())
for nm, c in (("fixed $10k a trade ($)", "fixed"), ("full account (% of start-of-month equity)", "full")):
    if c == "fixed":
        m = d.fixed.resample("M").sum()
    else:
        e = d.eq_full.resample("M").last(); m = (e / e.shift(1).fillna(START) - 1) * 100
    g_ = pd.DataFrame({"y": m.index.year, "m": m.index.month, "v": m.values}).pivot(index="y", columns="m", values="v")
    g_["Year"] = g_.sum(1) if c == "fixed" else (np.prod(1 + g_.fillna(0) / 100, 1) - 1) * 100
    print(f"\n-- by month, {nm}; months positive {(m > 0).sum()}/{(m != 0).sum()}")
    print((g_ / (1000 if c == "fixed" else 1)).round(1).to_string() if c == "fixed" else g_.round(1).to_string())
    if c == "fixed":
        print("   ($k)")
