"""FTNT in its two 2026 up waves (May 7 - Oct 16, Nov 26 - Dec 30): buy 09:35 after a first 5-min bar up, sell the close, on days without the default rule's gap down (over 0.25 ADR).
1. The plain rules and the dips by period.  2. Conditions that say an up wave has started, all known by 09:35: a big gap up, a retake of the 200-day average (a close back above it after 5+ of the 20 closes
before were below), the 20 / 50 / 200-day averages.  3. Each one's error, steadiness, and total with the default rule.  4. How often the best of them comes up by luck (the conditions shifted in time).
5. The same conditions on 14 other tickers.  The waves were picked with hindsight.  $ a trade at $10k: FTNT 8 bps, DELL 7, PANW and CSCO 10, the others 15.  Run from the repo root.  usage: ftnt_up_waves.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import midday_rules as M  # noqa: E402  (sets LAB_FILL)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

PERIODS = {"2020-25": ("2020", "2025-12-31"), "Jan 1-May 6": ("2026-01-01", "2026-05-06"), "wave 1": ("2026-05-07", "2026-10-16"), "between": ("2026-10-17", "2026-11-25"), "wave 2": ("2026-11-26", "2026-12-30")}
OTHERS = "BE QBTS RGTI ASTS ALAB DELL PLTR SNDK CRWV APP MRNA CRWD PANW CSCO".split()
COST, FEWEST, SHIFTS = {"FTNT": 8, "DELL": 7, "PANW": 10, "CSCO": 10}, 30, 1000


def show(x): return f"{x.mean():+.0f} ({len(x)}) ${x.sum():+,.0f}" if len(x) else "-"


def within(s, n): return s.astype(float).rolling(n, min_periods=1).max() > 0


def retakes(c, average): return (c > average) & ~((c > average).shift(fill_value=False)) & ((c < average).rolling(20).sum().shift() >= 5) & average.notna()


def study(ticker):
    """(conditions by day, $ from 09:35 to the close, first bar up without the gap down, the gap down, the lab's arrays, daily closes)."""
    sys.argv = ["ticker_switch_lab.py", ticker, "--end", M.LAST.isoformat()]
    import ticker_switch_lab as lab
    lab.TICKER, lab.END = ticker, M.LAST; f, C, _ = lab.build(); r = lab.RAW; d = pd.DatetimeIndex(f.day)
    day = pd.DataFrame({k: [v.Open.iloc[0], v.High.max(), v.Low.min(), v.Close.iloc[-1]] for k, v in lab.load(ticker, full_only=False).items()}, index=list("ohlc")).T.sort_index()
    c = day.c; m20, m50, m200 = (c.rolling(n).mean() for n in (20, 50, 200)); gap = (day.o - c.shift()) / (day.h - day.l).rolling(20).mean().shift()
    above = (c > m200) & m200.notna(); three = above & (c > m20) & (c > m50); retake = retakes(c, m200); known = lambda s: s.shift(1).fillna(False).astype(bool)  # at yesterday's close
    on, keep = False, []
    for k in c.index:  # from a retake until a close under the 200-day average, or after 20 sessions under the 50-day one
        on = bool(retake[k]) or (on and not c[k] < m200[k] and not (c[k] < m50[k] and not within(retake, 20)[k])); keep.append(on)
    F = {"no condition": c > 0, "gap up > 1 ADR, today or last 5": within(gap > 1, 6), "gap up > 1 ADR, last 20": within(gap > 1, 21), "gap up > 0.25 ADR today": gap > .25, "above MA200": known(above),
         "retake, last 20": known(within(retake, 20) & above), "retake, last 40": known(within(retake, 40) & above), "retake or gap up > 1, last 20": known(within(retake, 20) & above) | within(gap > 1, 21),
         "retake until under MA50": known(pd.Series(keep, c.index)), "above 20/50/200": known(three), "retake, last 20, above 20/50/200": known(within(retake, 20) & three), "retake, last 40, above 20/50/200": known(within(retake, 40) & three),
         "retake, last 60, above 20/50/200": known(within(retake, 60) & three), "60-day high, last 5": known(within(c >= c.rolling(60).max(), 5)), "retook MA50, last 20": known(within(retakes(c, m50), 20) & (c > m50))}
    F = pd.DataFrame(F).reindex(d).fillna(False).astype(bool); O = r["O"][:, 0]; g = (O - r["pc"]) / r["adr"]
    return F, pd.Series((C[:, 77] / C[:, 0] - 1) * 1e4 - COST.get(ticker, 15), d), (C[:, 0] > O) & (g >= -.25), g < -.25, r, C, f.st_ma.values == 1


def other(ticker): F, x, up, *_ = study(ticker); return pd.concat({n: x[up & F[n].values] for n in F}, names=["rule", "day"]).rename("x").reset_index().assign(ticker=ticker)


def main():
    from rule_health_book import steadiness
    pd.set_option("display.width", 230, "display.max_columns", 40); F, x, up, down, r, C, trend = study("FTNT"); d = x.index; O = r["O"][:, 0]; per = lambda y: {n: show(y[a:b]) for n, (a, b) in PERIODS.items()}
    at = lambda b: pd.Series((C[:, 77] / C[:, b] - 1) * 1e4 - 8, d); first = C[:, 0] > O; a20 = r["pc"] > r["ma20"]
    R = {"buy every day": x, "default: gap down": x[down], "first bar up": x[first], "both": x[first & down], "gap down, first bar not up": x[down & ~first], "either": x[first | down]}
    for e, b in (("10:00", 5), ("11:00", 17), ("12:30", 35), ("13:30", 47)): R[f"dip {e}: under yesterday's close, above MA20"] = at(b)[(C[:, b] < r["pc"]) & a20]; R[f"dip {e}: > 0.3 ADR under VWAP, uptrend"] = at(b)[(C[:, b] < r["vw"][:, b] - .3 * r["adr"]) & trend]
    print("=== 1 plain rules, $ a trade (trades) total"); print(pd.DataFrame({n: per(y) for n, y in R.items()}).T.to_string())
    print("\n=== 2 first bar up, no gap down, and ..."); print(pd.DataFrame({n: per(x[up & F[n].values]) for n in F}).T.to_string()); rows = []
    for n in F:
        k = up & F[n].values; y, z = x[k], x[k | down]; s = steadiness(y); rows.append(dict(rule=n, all=show(y), error=round(y.std() / len(y) ** .5), no_best_tenth=round(s["without_best"]), since_2025=round(s["without_best_2025on"]), half_years_up=s["half_years_up"], with_default_to_2025=show(z[:"2025"]), with_default_2026=show(z["2026":]), no_best_tenth_both=round(steadiness(z)["without_best"])))
    print("\n=== 3 all years; with the default rule"); print(pd.DataFrame(rows).to_string(index=False)); print("the default alone", show(x[down][:"2025"]), show(x[down]["2026":]), steadiness(x[down]))
    K, v = F.iloc[:, 1:].values, x.values; t = lambda K: np.array([(lambda z: z.mean() / (z.std(ddof=1) / len(z) ** .5) if len(z) >= FEWEST else -9)(v[up & K[:, j]]) for j in range(K.shape[1])])
    real = t(K); luck = np.array([t(np.roll(K, s, 0)) for s in np.random.default_rng(3).integers(60, len(v) - 60, SHIFTS)]); i = real.argmax(); print(f"\n=== 4 best t {real[i]:.1f} ({F.columns[i + 1]}); the best of these {K.shape[1]} is as good by luck in {(luck.max(1) >= real[i]).mean():.0%} (not counting conditions tried and left out)")
    with ProcessPoolExecutor(5) as p: E = pd.concat(p.map(other, OTHERS))
    E["p"] = np.where(E.day < "2025", "2020-24", np.where(E.day < "2026", "2025", "2026")); q = E.groupby(["rule", "p"]).x.agg(["mean", "size"]).round().astype(int).unstack(); q["all"] = E.groupby("rule").x.mean().round(1); print("\n=== 5 on 14 other tickers"); print(q.reindex(F.columns).to_string())


if __name__ == "__main__":
    main()
