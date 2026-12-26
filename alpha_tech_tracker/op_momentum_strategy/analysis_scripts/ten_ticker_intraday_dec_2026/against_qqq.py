"""One rule: at 10:00 the ticker has moved over 0.25 ADR since the open while QQQ is on the other side of its own open ->
follow the ticker for two hours. Found on IONQ by intraday_capture.py; here its neighbours, sides, months of 2026, the same
rule unchanged on the book's tickers, and how many rules of the grid look this steady by luck (random day signs).
$10k a trade, cost max(15 bps, 1 cent + 5 bps). Run from the repo root. usage: against_qqq.py [TICKER ...] [--luck N]"""
import sys

BOOK = ["QBTS", "RGTI", "ASTS", "BE", "ALAB", "CRWD", "PLTR", "SNDK", "CRWV", "APP", "MRNA"]
TICKERS = [a.upper() for a in sys.argv[1:] if a.isalpha()] or ["IONQ", *BOOK]
LUCK = int(sys.argv[sys.argv.index("--luck") + 1]) if "--luck" in sys.argv else 0
sys.argv = [sys.argv[0], TICKERS[0]]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import intraday_capture as ic  # noqa: E402

lab = ic.lab


class Ticker:
    def __init__(self, name):
        lab.TICKER = name
        self.f, self.C, _ = lab.build()
        r = lab.RAW
        self.O, self.adr, self.QO, self.QC, self.cost = r["O"], r["adr"], r["QO"], r["QC"], lab.COSTV
        self.day = pd.DatetimeIndex(self.f.day)

    def rule(self, bar=5, size=0.25, hold=24, qqq=-1, sides=(1, -1), stop=None):
        """% after cost by day. qqq: -1 against, 1 with, 0 either."""
        move = (self.C[:, bar] - self.O[:, 0]) / self.adr
        side, q = np.sign(move), np.sign(self.QC[:, bar] - self.QO)
        m = (np.abs(move) > size) & np.isin(side, sides) & ((q == qqq * side) if qqq else True)
        gain = side[:, None] * (self.C[:, bar + 1:min(bar + hold, 77) + 1] - self.C[:, [bar]])
        hit = gain < -(stop or 99) * self.adr[:, None]
        k = np.where(hit.any(1), hit.argmax(1), gain.shape[1] - 1)
        pct = gain[np.arange(len(gain)), k] / self.C[:, bar] * 100 - self.cost
        return pd.Series(pct[m], index=self.day[m])


def line(p):
    if len(p) < 3:
        return f"{len(p):3d} trades" + " " * 28
    return f"{len(p):3d} {p.sum() * 100:+7,.0f} avg {p.mean() * 100:+5.0f} t {p.mean() / (p.std() / len(p) ** 0.5):+.1f} win {(p > 0).mean():.0%}"


def show(name, p):
    print(f"{name:26s} 2026 {line(p[p.index.year == 2026])} | before {line(p[p.index.year < 2026])} | "
          + " ".join(f"{y % 100}:{v.sum() * 100:+.0f}" for y, v in p.groupby(p.index.year)))


def main():
    x = Ticker(TICKERS[0])
    show("the rule", x.rule())
    for bar, t in ((2, "09:45"), (3, "09:50"), (4, "09:55"), (6, "10:05"), (7, "10:10"), (8, "10:15"), (11, "10:30"), (17, "11:00")):
        show(f"at {t}", x.rule(bar=bar))
    for size in (0, 0.1, 0.15, 0.2, 0.3, 0.35, 0.4, 0.5):
        show(f"size > {size}", x.rule(size=size))
    for hold in (6, 12, 18, 30, 36, 48, 99):
        show(f"hold {hold * 5} min" if hold < 99 else "hold to the close", x.rule(hold=hold))
    for stop in (0.2, 0.3, 0.5):
        show(f"stop {stop} ADR", x.rule(stop=stop))
    show("buys (IONQ up, QQQ down)", x.rule(sides=(1,)))
    show("shorts (down, QQQ up)", x.rule(sides=(-1,)))
    show("QQQ the same way", x.rule(qqq=1))
    p = x.rule()
    p = p[p.index.year == 2026]
    print("2026 by month:", " ".join(f"{m}:{v.sum() * 100:+.0f}/{len(v)}" for m, v in p.groupby(p.index.month)))
    if LUCK:
        names, X = ic.grid(x.f, x.O, x.C, x.QO, x.QC, x.adr, x.cost)
        year, late = x.day.year.values, x.day.month.values > 6
        cost = x.cost[:, None]

        def steady(Y):
            now = year == 2026
            n, avg, t = ic.stats(Y[now])
            k, before, u = ic.stats(Y[~now])
            years = sum((np.nansum(Y[year == y], 0) > 0).astype(int) for y in range(2021, 2026))
            m = (np.nansum(Y[now & ~late], 0) > 0) & (np.nansum(Y[now & late], 0) > 0) & (before > 0) & (k >= 30) & (n >= 25)
            low = np.where(m & (years >= 4), np.fmin(t, u), np.nan)
            return int((m & (years >= 4)).sum()), np.nanmax(low) if np.isfinite(low).any() else 0.0
        rng = np.random.default_rng(2)
        gross = X + cost
        got = [steady(gross * rng.choice([-1, 1], len(year))[:, None] - cost) for _ in range(LUCK)]
        real = steady(X)
        print(f"steady rules in the grid: {real[0]}, best lower-of-two t {real[1]:.2f}; with random day signs: median "
              f"{np.median([g[0] for g in got]):.0f} rules, best t {np.median([g[1] for g in got]):.2f}; as good or better in "
              f"{np.mean([g[1] >= real[1] for g in got]):.0%} of {LUCK} runs")
    pooled = []
    for t in TICKERS[1:]:
        p = Ticker(t).rule()
        show(t, p)
        pooled.append(p)
    if pooled:
        show("the other tickers", pd.concat(pooled).sort_index())


if __name__ == "__main__":
    main()
