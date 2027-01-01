"""DELL's rules (intraday_pattern_dec_2026/dell_rules.py) added to the 12-rule book: in its 3 slots, in the shared 4th slot, in a slot of their own.
gap: opens over 0.25 ADR away + first bar up, buy 09:35, sell 14:00.  short: strong close yesterday + below today's open at 10:00, short to the close.
red: red day yesterday + below today's open at 09:45, buy to the close.  One DELL trade a day, the earliest signal.
$10k a trade, not compounded, DELL pays COST bps.  Run from the repo root.  usage: dell_book.py [--cost 7] [--end 2026-12-24]"""
import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_ticker_book import rule_trades  # noqa: E402  (sets the bar history first)
import hgtp_replay as h  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from fourth_slot import share  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.strategies.checks import short_sale_restricted  # noqa: E402
from spcx_book import FIRST, fall, refill, spcx_trades  # noqa: E402

RULES = {"gap": (0, 53, 1), "short": (5, 77, -1), "red": (2, 77, 1)}  # entry bar, exit bar, side
SETS = [("gap",), ("short",), ("red",), ("gap", "short"), ("red", "short"), ("gap", "red", "short")]
NOT_JUDGED = pd.Timestamp("2021-10-25"), pd.Timestamp("2021-11-23")  # a session with a data gap, then VMware left (no real gap): the engine skips them too


def restricted(sessions, days, i, bar):
    """The short-sale restriction at this bar's close, as far as our own bars tell. days: the sorted keys of sessions."""
    if i < 2: return False
    prior, before = sessions[days[i - 1]], sessions[days[i - 2]]
    return short_sale_restricted(sessions[days[i]].Low.values[:bar + 1].min(), prior.Close.values[-1], prior.Low.min(), before.Close.values[-1])


def refillable(ledger, end):
    """The signals that can have a slot when one gets free: the taken ones, and those left out only for lack of a slot. run_book never looks at
    the short-sale restriction of the latter, so it is done here."""
    full = ledger[ledger.taken | ledger.outcome.str.contains("slot", na=False)]; keep, data = [], {}
    for x in full.itertuples():
        if x.taken or x.side > 0: keep.append(True); continue
        if x.ticker not in data:
            s = {pd.Timestamp(d): b for d, b in h._lab(end).load(x.ticker, full_only=False).items()}; data[x.ticker] = s, sorted(s)
        s, days = data[x.ticker]; keep.append(not restricted(s, days, days.index(x.day), x.entry_bar))
    return full[keep].copy()


def dell_trades(end, cost):
    s = {pd.Timestamp(d): x for d, x in h._lab(end).load("DELL", full_only=False).items()}; days = sorted(s)
    f = pd.DataFrame([dict(o=s[d].Open.values[0], h=s[d].High.max(), l=s[d].Low.min(), c=s[d].Close.values[-1]) for d in days], index=days)
    f["adr"] = (f.h - f.l).rolling(20).mean().shift(); p = f[["o", "h", "l", "c"]].shift(); rows = []
    for i, d in enumerate(days):
        c, x, y = s[d].Close.values, f.loc[d], p.loc[d]
        if d < pd.Timestamp("2020-01-01") or NOT_JUDGED[0] <= d <= NOT_JUDGED[1] or len(c) != 78:
            continue
        on = {"gap": abs(x.o - y.c) > .25 * x.adr and c[0] > x.o, "short": (y.c - y.l) > .7 * (y.h - y.l) and c[5] < x.o, "red": y.c < y.o and c[2] < x.o}
        for n, (b, e, side) in RULES.items():
            if on[n] and not (side < 0 and restricted(s, days, i, b)):
                rows.append(dict(day=d, ticker="DELL", rule=n, side=side, entry=c[b], entry_bar=b, exit_bar=e, pct=side * (c[e] / c[b] - 1) * 100 - cost / 100, taken=False, outcome=""))
    t = pd.DataFrame(rows); t["score"] = t.groupby("rule").pct.transform("mean"); return t


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--cost", type=float, default=7); ap.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 24)); a = ap.parse_args()
    led = h.run_book(h.load_config(h.CONFIG), date(2020, 1, 1), a.end); led["day"] = pd.to_datetime(led.day); base = led[led.taken]
    full = refillable(led, a.end); assert set(refill(full).index) == set(base.index), "the refill does not match run_book"
    dell = dell_trades(a.end, a.cost); s = h._lab(a.end).load("QQQ", full_only=False)
    days = pd.DatetimeIndex([d for d in map(pd.Timestamp, sorted(s)) if d >= pd.Timestamp("2020-01-01")])
    day = lambda t: t.groupby("day").pct.sum().mul(100).reindex(days).fillna(0)
    per = {"2020-25": days < "2026", "2026": days >= "2026", "since Jun 23": days >= FIRST}; cut = lambda t, k: t[t.day.isin(days[per[k]])]
    one = lambda rules: dell[dell.rule.isin(rules)].sort_values(["day", "entry_bar"]).groupby("day").head(1)
    sharpe = lambda x: x.mean() / x.std() * 252 ** .5

    def row(nm, D, was):
        print(f"  {nm:40s}" + " | ".join(f"{k} {D[m].sum():+8,.0f} ({D[m].sum() - was[m].sum():+6,.0f}) dd {fall(D[m]):+7,.0f} worst {D[m].min():+6,.0f} sharpe {sharpe(D[m]):.2f}" for k, m in per.items()))
    B = day(base); others = {"SPCX": spcx_trades(a.end), "FTNT": rule_trades("FTNT-biggap", a.end, 8), "MPC": rule_trades("MPC", a.end, 7)}
    old = share(others, list(others)); F = B + day(old); keep = {}
    print(f"DELL at {a.cost:.0f} bps, one trade a day, alone"); n = base.groupby("day").size().reindex(days).fillna(0).astype(int)
    for r in SETS:
        t = one(r); d = day(t); print(f"  {' + '.join(r):18s}" + " | ".join(f"{k} {cut(t, k).pct.sum() * 100:+7,.0f}/{len(cut(t, k)):<3d} ({cut(t, k).pct.mean() * 100:+4.0f}) corr book {B[m].corr(d[m]):+.2f}, on book losing days {d[m & (B < 0).values].sum():+6,.0f}" for k, m in per.items()))
    print("same day: " + ", ".join(f"{x}+{y} {len(set(dell[dell.rule == x].day) & set(dell[dell.rule == y].day))}" for x, y in (("gap", "short"), ("gap", "red"), ("red", "short"))) + " (2020-26)")
    print("\nthe 3 slots (change against the book)"); row("book", B, B)
    for r in SETS:
        for nm, rank in (("own average", None), ("last", -9)):
            x = one(r); t = refill(pd.concat([full, x if rank is None else x.assign(score=rank)], ignore_index=True)); row(f"+ {' + '.join(r)}, ranked {nm}", day(t), B)
            key = set(zip(t.day, t.ticker, t.rule)); lost = base[[u not in key for u in zip(base.day, base.ticker, base.rule)]]; got = t[t.ticker == "DELL"]
            if rank is None: print("      " + "; ".join(f"{k}: DELL taken {len(cut(got, k))} of {len(cut(x, k))} ({cut(got, k).pct.sum() * 100:+,.0f}), pushed out {len(cut(lost, k))} ({cut(lost, k).pct.sum() * 100:+,.0f})" for k in per))
    print("\nthe book + the shared 4th slot (change against SPCX > FTNT > MPC)"); row("SPCX > FTNT > MPC", F, F)
    for r in SETS:
        g = one(r); spots = {"after MPC": ["SPCX", "FTNT", "MPC", "DELL"], "after SPCX": ["SPCX", "DELL", "FTNT", "MPC"], "first": ["DELL", "SPCX", "FTNT", "MPC"]}
        for nm, o in spots.items():
            if nm != "after MPC" and "gap" not in r: continue
            t = pd.concat([dell[dell.rule.isin(r)].assign(src="DELL"), *[others[k].assign(src=k) for k in others]], ignore_index=True); t["prio"] = t.src.map(o.index)
            t = t.sort_values(["day", "entry_bar", "prio"], kind="stable").groupby("day").head(1); D = B + day(t); keep[r, nm] = D, t; row(f"{' + '.join(r)}, {nm}", D, F)
            print("      from " + "; ".join(f"{k}: " + ", ".join(f"{u} {v.pct.sum() * 100:+,.0f}/{len(v)}" for u, v in cut(t, k).groupby("src")) for k in per))
    print("\nthe book + the shared 4th slot + DELL in a 5th slot of its own"); [row(" + ".join(r), F + day(one(r)), F) for r in SETS]
    print("\nchange against the present plan by year, and resampled 5-95% of 2020-26"); rng = np.random.default_rng(4)
    for (r, nm), (D, _) in keep.items():
        d = D - F; w = d.values[rng.integers(0, len(d), (2000, len(d)))].sum(1); m = d["2026"].resample("M").sum().round(0).astype(int).tolist()
        print(f"  {' + '.join(r) + ', ' + nm:36s}{d.groupby(d.index.year).sum().round(0).astype(int).to_dict()}  {np.percentile(w, 5):+,.0f} to {np.percentile(w, 95):+,.0f}, below zero {(w < 0).mean():.0%}; 2026 by month {m}")
    for k, m in per.items(): print(f"book trades on DELL gap days, {k}: {n[days.isin(dell[dell.rule == 'gap'].day) & m].value_counts().sort_index().to_dict()}; short days {n[days.isin(dell[dell.rule == 'short'].day) & m].value_counts().sort_index().to_dict()}")


if __name__ == "__main__":
    main()
