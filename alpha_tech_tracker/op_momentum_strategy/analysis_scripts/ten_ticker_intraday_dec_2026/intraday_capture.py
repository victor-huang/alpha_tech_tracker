"""How much of a ticker's move is overnight and how much intraday, when in the day it happens, and whether a rule catches it.

  1 split   overnight (close -> open) and intraday (open -> close) by year and by month of 2026, real sessions
  2 clock   2026 by half hour, against QQQ and by what is known at 10:00
  3 grid    entries at 8 times (follow / fade the move since the open, size, QQQ, gap, MA stage, volume) x 10 exits (close,
            stops, trails, targets, time), picked on 2026 H1 -> H2, on 2026 -> earlier years, on earlier years -> 2026;
            the best t of the grid with each day's result given a random sign shows what luck alone finds
$10k a trade, cost max(15 bps, 1 cent + 5 bps), entries and exits on 5-min closes, prior close >= $10.
Run from the repo root. usage: intraday_capture.py TICKER [--end 2026-12-23]"""
import os
import sys

os.environ.setdefault("LAB_START", "2020-01-01")
if "--end" not in sys.argv:
    sys.argv += ["--end", "2026-12-23"]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

TIMES = {"09:35": 0, "09:45": 2, "10:00": 5, "10:30": 11, "11:00": 17, "12:00": 29, "13:00": 41, "14:00": 53}
LAST = 77
MIN_TRADES = 15


def split():
    daily = lab.daily(lab.load(lab.TICKER, full_only=False))
    r = pd.DataFrame({"overnight": np.log(daily.open / daily.close.shift(1)), "intraday": np.log(daily.close / daily.open),
                      "range": daily.high / daily.low - 1}).loc["2021":].dropna() * 100

    def rows(x):
        return pd.Series({"days": len(x), "overnight": x.overnight.sum(), "intraday": x.intraday.sum(),
                          "total": x.overnight.sum() + x.intraday.sum(), "nights up %": (x.overnight > 0).mean() * 100,
                          "days up %": (x.intraday > 0).mean() * 100, "avg |night|": x.overnight.abs().mean(),
                          "avg |day|": x.intraday.abs().mean(), "avg range": x.range.mean()})
    print("== 1 split: sum of log returns, %\n" + r.groupby(r.index.year).apply(rows).round(1).to_string())
    y = r[r.index.year == 2026]
    print(y.groupby(y.index.month).apply(rows).round(1).to_string())
    for name in ("overnight", "intraday"):
        s = y[name].sort_values()
        print(f"  2026 {name}: best 10 {s.tail(10).sum():+.0f}, worst 10 {s.head(10).sum():+.0f}, buying every one after 15 bps "
              f"${((np.exp(y[name] / 100) - 1) * 1e4 - 15).sum():+,.0f}")


def clock(f, O, C, QO, QC, now):
    path = np.column_stack([O[:, 0], C[:, 5::6]])  # 10:00, 10:30 ... 16:00
    q = np.column_stack([QO, QC[:, 5::6]])
    step, qstep = np.diff(np.log(path), axis=1) * 100, np.diff(np.log(q), axis=1) * 100
    names = ["open-10:00"] + [f"{9 + (30 + 30 * k) // 60}:{(30 + 30 * k) % 60:02d}" for k in range(1, step.shape[1])]
    h2 = now & (f.day.dt.month.values > 6)
    t = pd.DataFrame({"2026": step[now].sum(0), "H1": step[now & ~h2].sum(0), "H2": step[h2].sum(0),
                      "up %": (step[now] > 0).mean(0) * 100, "avg |move|": np.abs(step[now]).mean(0),
                      "corr QQQ": [np.corrcoef(step[now, k], qstep[now, k])[0, 1] for k in range(step.shape[1])],
                      "corr last": [np.nan] + [np.corrcoef(step[now, k - 1], step[now, k])[0, 1] for k in range(1, step.shape[1])],
                      "before 2026": step[~now].sum(0)}, index=names)
    print("\n== 2 clock: sum of log returns by half hour starting at, %\n" + t.round(2).to_string())
    rest = np.log(C[:, LAST] / C[:, 5]) * 100
    own, qqq = np.sign(C[:, 5] - O[:, 0]), np.sign(QC[:, 5] - QO)
    for name, m in (("both up at 10:00", (own > 0) & (qqq > 0)), ("both down", (own < 0) & (qqq < 0)),
                    ("IONQ up, QQQ down", (own > 0) & (qqq < 0)), ("IONQ down, QQQ up", (own < 0) & (qqq > 0))):
        name = name.replace("IONQ", lab.TICKER)
        print(f"  10:00 -> close, {name:22s} 2026 {rest[m & now].sum():+6.1f} ({(m & now).sum()} days, up "
              f"{(rest[m & now] > 0).mean():.0%})   before {rest[m & ~now].sum():+6.1f} ({(m & ~now).sum()})")


def exits(C, adr, b, cost):
    """{(side, exit): % after cost} for a trade entered at bar b's close on every day."""
    n = len(C)
    ent, later, out = C[:, b], C[:, b + 1:], {}
    for side in (1, -1):
        gain = side * (later - ent[:, None])  # $ a share, by bar
        best = np.maximum(np.maximum.accumulate(gain, 1), 0)

        def leave(hit):
            k = np.where(hit.any(1), hit.argmax(1), later.shape[1] - 1)
            return gain[np.arange(n), k] / ent * 100 - cost
        never = np.zeros_like(gain, bool)
        a = adr[:, None]
        out[side, "close"] = leave(never)
        for s in (0.3, 0.5):
            out[side, f"stop {s}"] = leave(gain < -s * a)
            out[side, f"trail {s}"] = leave(gain < best - s * a)
        out[side, "trail 0.8"] = leave(gain < best - 0.8 * a)
        for goal in (0.5, 1.0):
            out[side, f"target {goal}, stop 0.3"] = leave((gain >= goal * a) | (gain < -0.3 * a))
        for bars in (12, 24):
            timed = never.copy()
            if bars - 1 < later.shape[1]:
                timed[:, bars - 1] = True
            out[side, f"{bars // 12}h"] = leave(timed)
    return out


def grid(f, O, C, QO, QC, adr, cost):
    o0, n = O[:, 0], len(f)
    gap, stage, heavy = f.gap.values, f.st_ma.values, f.v30r.values > 1.5
    names, cols = [], []
    for when, b in TIMES.items():
        move, qqq = (C[:, b] - o0) / adr, np.sign(QC[:, b] - QO)
        result = exits(C, adr, b, cost)
        for way in (1, -1):
            side = way * np.sign(move)
            by_exit = {e: np.where(side > 0, result[1, e], np.where(side < 0, result[-1, e], np.nan))
                       for _, e in list(result)[:len(result) // 2]}
            for size, m1 in (("", np.ones(n, bool)), (">0.25", np.abs(move) > 0.25), (">0.5", np.abs(move) > 0.5)):
                for qn, m2 in (("", True), ("QQQ with", qqq == side), ("QQQ against", qqq == -side)):
                    for gn, m3 in (("", True), ("gap with", side * gap > 0.16), ("gap against", side * gap < -0.16)):
                        for sn, m4 in (("", True), ("up", stage == 1), ("flat", stage == 0), ("down", stage == -1)):
                            for vn, m5 in (("", True), ("heavy", heavy)) if b >= 5 else (("", True),):
                                m = m1 & m2 & m3 & m4 & m5
                                if m.sum() < MIN_TRADES:
                                    continue
                                label = " ".join(x for x in (when, "follow" if way > 0 else "fade", size, qn, gn, sn, vn) if x)
                                for e, r in by_exit.items():
                                    names.append(f"{label} | {e}")
                                    cols.append(np.where(m, r, np.nan))
    return np.array(names), np.column_stack(cols)


def stats(X):
    k = (~np.isnan(X)).sum(0)
    with np.errstate(all="ignore"):
        mean = np.nansum(X, 0) / k
        t = mean / (np.sqrt((np.nansum(X ** 2, 0) - k * mean ** 2) / (k - 1)) / np.sqrt(k))
    return k, mean * 100, np.where(k >= MIN_TRADES, t, np.nan)


def main():
    f, C, _ = lab.build()
    raw = lab.RAW
    O, adr, QO, QC = raw["O"], raw["adr"], raw["QO"], raw["QC"]
    year, month = f.day.dt.year.values, f.day.dt.month.values
    now = year == 2026
    split()
    clock(f, O, C, QO, QC, now)
    names, X = grid(f, O, C, QO, QC, adr, lab.COSTV)
    h1, h2, before = now & (month <= 6), now & (month > 6), ~now
    S = {k: stats(X[m]) for k, m in (("2026", now), ("H1", h1), ("H2", h2), ("before", before), ("2025", year == 2025))}
    print(f"\n== 3 grid: {len(names):,} rules; positive in 2026: {(S['2026'][1] > 0).mean():.0%}, before: {(S['before'][1] > 0).mean():.0%}")
    for fit, test in (("H1", "H2"), ("2026", "before"), ("before", "2026"), ("2025", "2026")):
        ok = ~np.isnan(S[fit][2]) & (S[test][0] >= 5)
        idx = np.nonzero(ok)[0]
        rank = np.corrcoef(pd.Series(S[fit][1][ok]).rank(), pd.Series(S[test][1][ok]).rank())[0, 1]
        text = []
        for top in (20, 200):
            best = idx[np.argsort(-S[fit][2][idx])[:top]]
            total = (S[test][0][best] * S[test][1][best]).sum() / S[test][0][best].sum()
            text.append(f"top {top}: {S[fit][1][best].mean():+.0f} -> {total:+.0f} $ a trade, {(S[test][1][best] > 0).mean():.0%} positive")
        print(f"  picked on {fit:6s} -> {test:6s} rank corr {rank:+.2f} | " + " | ".join(text))
    rng = np.random.default_rng(1)
    Y = X[now] + np.where(np.isnan(X[now]), np.nan, lab.COSTV[now][:, None])  # before cost, so a random sign is fair
    luck = [np.nanmax(stats(Y * rng.choice([-1, 1], now.sum())[:, None] - lab.COSTV[now][:, None])[2]) for _ in range(40)]
    print(f"  best t in 2026 {np.nanmax(S['2026'][2]):.2f}; with random day signs the grid's best t is {np.median(luck):.2f} (median), "
          f"{np.quantile(luck, 0.9):.2f} (top 10%)")
    t = pd.DataFrame({"n26": S["2026"][0], "$26": S["2026"][1], "t26": S["2026"][2], "$H1": S["H1"][1], "$H2": S["H2"][1],
                      "n<26": S["before"][0], "$<26": S["before"][1], "t<26": S["before"][2]}, index=names)
    for y in range(2021, 2026):
        t[str(y)] = np.nansum(X[year == y], 0) * 100
    t["entry"] = [x.split(" | ")[0] for x in names]
    print("\nbest in 2026 (both halves positive), one exit per entry\n" + t[(t["$H1"] > 0) & (t["$H2"] > 0)].sort_values(
        "t26", ascending=False).drop_duplicates("entry").drop(columns="entry").head(15).round(1).to_string())
    steady = t[(t["$H1"] > 0) & (t["$H2"] > 0) & (t["$<26"] > 0) & (t["n<26"] >= 30) & (t.n26 >= 25)
               & ((t[[str(y) for y in range(2021, 2026)]] > 0).sum(axis=1) >= 4)]
    steady = steady.assign(low=steady[["t26", "t<26"]].min(axis=1)).sort_values("low", ascending=False)
    print(f"\npositive in both halves of 2026 and in 4+ of 5 earlier years ({len(steady)} rules), one exit per entry\n"
          + steady.drop_duplicates("entry").drop(columns=["entry", "low"]).head(15).round(1).to_string())


if __name__ == "__main__":
    main()
