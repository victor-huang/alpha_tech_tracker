"""A paper rule of one more ticker added to the 12-rule book: what it adds, what it pushes out of the 3 slots, a 4th slot of its own.
MPC: close below its MA8, then a lower open, 09:35-14:00.  FTNT: open below yesterday's close, 09:35 to the close (-biggap: over 0.25 ADR;
-firstup: first bar up; -1000 / -1030: entered later, after the book's own entries;
-dip / -dip-gapdown: a dip after 10:30).
The book is hgtp_replay.run_book (config ranks, 3 slots, $10k a trade, not compounded, its own costs); the new ticker pays COST bps.
Slots are filled by entry time, then rank, so a 09:35 trade also goes ahead of the 10:00 rules.  Run from the repo root.
usage: add_ticker_book.py NAME [--end 2026-12-24] [--cost 8]"""
import argparse
import os
import sys
from datetime import date
from pathlib import Path

os.environ.setdefault("LAB_START", "2019-11-01")
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hgtp_replay as h  # noqa: E402
from spcx_book import fall, refill  # noqa: E402


RULES = {  # name: (ticker, entry bar, exit bar, condition on the day's facts)
    "MPC": ("MPC", 0, 53, lambda f: f.pc < f.ma8 and f.o < f.pc),
    "FTNT": ("FTNT", 0, 77, lambda f: f.o < f.pc),
    "FTNT-biggap": ("FTNT", 0, 77, lambda f: (f.o - f.pc) / f.adr < -.25),
    "FTNT-firstup": ("FTNT", 0, 77, lambda f: f.o < f.pc and f.c0 > f.o),
    "FTNT-1000": ("FTNT", 5, 77, lambda f: f.o < f.pc),
    "FTNT-1030": ("FTNT", 11, 77, lambda f: f.o < f.pc)}
DIPS = {  # FTNT bought on a dip after 10:30 (rules of intraday_pattern_dec_2026/dip_buy.py), to the close
    "FTNT-dip": "0.3 ADR below the high, at once | below MA20", "FTNT-dip-gapdown": "0.1 ADR below yesterday's close, at once | gap down"}


def dip_trades(name, cost):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "intraday_pattern_dec_2026"))
    import dip_buy
    f, H, L, C = dip_buy.days_table("FTNT"); b = dip_buy.signals(f, H, L, C)[DIPS[name]]
    return pd.DataFrame([dict(day=d, ticker="FTNT", rule=name, side=1, entry=c[k], entry_bar=int(k), exit_bar=77, score=0., pct=(c[77] / c[k] - 1) * 100 - cost / 100, taken=False, outcome="")
                         for d, c, k in zip(f.index, C, b) if k >= 0 and d >= pd.Timestamp("2020-01-01")])


def rule_trades(name, end, cost):
    ticker, b, e, wanted = RULES[name]
    s = {pd.Timestamp(d): x for d, x in h._lab(end).load(ticker, full_only=False).items()}; days = sorted(s)
    f = pd.DataFrame(dict(o=[s[d].Open.values[0] for d in days], c0=[s[d].Close.values[0] for d in days], c=[s[d].Close.values[-1] for d in days],
                          r=[s[d].High.max() - s[d].Low.min() for d in days]), index=days)
    f["pc"], f["ma8"], f["adr"] = f.c.shift(), f.c.rolling(8).mean().shift(), f.r.rolling(20).mean().shift(); rows = []
    for x in f[f.index >= "2020-01-01"].itertuples():
        c = s[x.Index].Close.values
        if len(c) == 78 and wanted(x):
            rows.append(dict(day=x.Index, ticker=ticker, rule=name, side=1, entry=c[b], entry_bar=b, exit_bar=e, score=0., pct=(c[e] / c[b] - 1) * 100 - cost / 100, taken=False, outcome=""))
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("name", choices=[*RULES, *DIPS]); ap.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 24))
    ap.add_argument("--cost", type=float, default=8); a = ap.parse_args()
    led = h.run_book(h.load_config(h.CONFIG), date(2020, 1, 1), a.end); led["day"] = pd.to_datetime(led.day)
    full = led[led.taken | led.outcome.str.contains("slot", na=False)].copy(); base = led[led.taken]
    assert set(refill(full).index) == set(base.index), "the refill does not match run_book"
    mp = dip_trades(a.name, a.cost) if a.name in DIPS else rule_trades(a.name, a.end, a.cost); own_rank = mp.pct.mean(); s = h._lab(a.end).load("QQQ", full_only=False)
    days = pd.DatetimeIndex([d for d in map(pd.Timestamp, sorted(s)) if d >= pd.Timestamp("2020-01-01")])
    day = lambda t: t.groupby("day").pct.sum().mul(100).reindex(days).fillna(0)
    B, own = day(base), day(mp); per = {"2020-25": days < "2026", "2026": days >= "2026", "H2 2026": days >= "2026-07-01"}
    inp = lambda t, k: t[t.day.isin(days[per[k]])]
    print(f"{a.name}, cost {a.cost:.0f} bps; average $ a trade")
    for k in per:
        x, y = inp(base, k), inp(mp, k); print(f"  {k:8s} book {x.pct.mean() * 100:+5.0f} ({len(x)})   new {y.pct.mean() * 100:+5.0f} ({len(y)})")

    def row(nm, D):
        print(f"{nm:34s}" + " | ".join(f"{k} {D[m].sum():+8,.0f} ({D[m].sum() - B[m].sum():+6,.0f}) dd {fall(D[m]):+7,.0f} worst {D[m].min():+6,.0f}" for k, m in per.items()))
    row("book", B); T = {}
    for nm, r in ((f"+ {a.name}, first", 9), (f"+ {a.name}, own average", own_rank), (f"+ {a.name}, last", -9)):
        t = refill(pd.concat([full, mp.assign(score=r)], ignore_index=True)); T[nm] = day(t); row(nm, T[nm])
        key = lambda z: set(zip(z.day, z.ticker, z.rule)); got, kb = t[t.rule == a.name], key(t)
        lost = base[[u not in kb for u in zip(base.day, base.ticker, base.rule)]]
        for k in per:
            g, l = inp(got, k), inp(lost, k); print(f"      {k}: taken {len(g)} of {len(inp(mp, k))} ({g.pct.sum() * 100:+,.0f}); pushed out {len(l)} ({l.pct.sum() * 100:+,.0f}): {l.ticker.value_counts().to_dict()}")
    F = B + own; row(f"+ {a.name} on a 4th slot", F)
    n = base.groupby("day").size().reindex(days).fillna(0).astype(int)
    for k, m in per.items():
        t = own.index.isin(mp.day) & m; loss = m & (B < 0).values
        print(f"\n{k}: correlation all days {B[m].corr(own[m]):+.2f}, on its days {B[t].corr(own[t]):+.2f} | book trades on its days {n[t].value_counts().sort_index().to_dict()} | days with no book trade {(n[m] == 0).mean():.0%}"
              f"\n   on book losing days {own[loss].sum():+,.0f}/{(loss & t).sum()}, winning {own[m & (B > 0).values].sum():+,.0f}/{(t & (B > 0).values).sum()}, idle {own[m & (n == 0).values].sum():+,.0f}/{(t & (n == 0).values).sum()}")
    y = pd.DataFrame({"book": B, "alone": own, "3 slots": T[f"+ {a.name}, own average"], "4th slot": F}).resample("Y").sum().round(0); y.index = y.index.year; print("\n" + y.T.to_string())
    m = pd.DataFrame({"book": B, "alone": own, "3 slots": T[f"+ {a.name}, own average"]})[per["2026"]].resample("M").sum().round(0); m.index = m.index.strftime("%b"); print("\n" + m.T.to_string())
    rng = np.random.default_rng(1); y0, y1 = per["2020-25"], per["2026"]
    for nm, D in (("3 slots", T[f"+ {a.name}, own average"]), ("4th slot", F)):
        d = (D - B).values; w = d.reshape(-1, 1)[rng.integers(0, len(d), (2000, len(d)))].sum((1, 2)); print(f"{nm}: added 2020-26 {d.sum():+,.0f}, resampled 5-95% {np.percentile(w, 5):+,.0f} to {np.percentile(w, 95):+,.0f}, below zero {(w < 0).mean():.0%}")


if __name__ == "__main__":
    main()
