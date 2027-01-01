"""Today's sizing rules (sizing_four_slots.today: two trades in the 3 slots = the idle $10k split over them, three = $10k more in each) with
DELL (gap + short, dell_book.py) in the 3 slots in place of CRWD and CRWD in the shared 4th slot, whose trade stays at $10k.
"DELL flat": DELL fills a slot and counts, but gets no added money.  "DELL not counted": its days are sized by the other trades, a full third slot
leaves no idle money.  Added money pays the cost again.  Not compounded.  Run from the repo root.  usage: dell_sizing.py [--end 2026-12-24]"""
import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_ticker_book import rule_trades  # noqa: E402  (sets the bar history first)
import hgtp_replay as h  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import sizing_four_slots as sf  # noqa: E402
import sizing_live as sz  # noqa: E402
from dell_book import dell_trades, refillable  # noqa: E402
from fourth_slot import share  # noqa: E402
from spcx_book import FIRST, fall, refill, spcx_trades  # noqa: E402

sf.COST["DELL"] = .07
P_NOW = "today's plan + idle + double"
is_dell = lambda t: t.ticker == "DELL"


def dell_flat(m, d):
    others = [t for t in d.book if not is_dell(t)]
    if len(d.book) == 2: return sf.split(m, others, sf.decide(d), 10_000)
    if len(d.book) == 3: return sf.each(m, others, sf.third(d.book), 10_000)
    return []


def not_counted(m, d):
    return [] if any(map(is_dell, d.book)) else sf.today(m, d)


def no_idle_with_dell(m, d):
    return [] if len(d.book) == 2 and any(map(is_dell, d.book)) else sf.today(m, d)


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 24)); end = ap.parse_args().end
    cfg = h.load_config(h.CONFIG); led = h.run_book(cfg, date(2020, 1, 1), end); led["day"] = pd.to_datetime(led.day); base = led[led.taken]
    full = refillable(led, end); assert set(refill(full).index) == set(base.index), "the refill does not match run_book"
    dell = dell_trades(end, 7); dell = dell[dell.rule.isin(["gap", "short"])].sort_values(["day", "entry_bar"]).groupby("day").head(1)
    pool = {"SPCX": spcx_trades(end), "FTNT": rule_trades("FTNT-biggap", end, 8), "MPC": rule_trades("MPC", end, 7), "DELL": dell, "CRWD": full[full.ticker == "CRWD"]}
    prices = sz.Prices([*cfg.tickers, "SPCX", "FTNT", "MPC", "DELL"], end); prices.restricted_shorts_skipped = True; m = sf.Money(prices); stage = prices.context["MRNA"].stage == 1
    rows = lambda x: {d: list(g.sort_values(["entry_bar", "score"], ascending=[True, False], kind="stable").itertuples()) for d, g in x.groupby("day")}
    days = pd.DatetimeIndex([d for d in map(pd.Timestamp, sorted(h._lab(end).load("QQQ", full_only=False))) if d >= pd.Timestamp("2020-01-01")])
    per = {"2020-25": days < "2026", "2026": days >= "2026", "since Jun 23": days >= FIRST}
    old = ["SPCX", "FTNT", "MPC"]; swap = refill(pd.concat([full[full.ticker != "CRWD"], dell], ignore_index=True)); new = ["SPCX", "CRWD", "FTNT", "MPC"]
    books = {"now": (base, old), "last": (base, old + ["DELL"]), "both": (refill(pd.concat([full, dell], ignore_index=True)), old), "swap": (swap, new)}; D = {}
    for k, (b, o) in books.items():
        b, s = rows(b), rows(share(pool, o)); D[k] = [sf.Day(d, b.get(d, []), s.get(d, []), bool(stage.get(d, False))) for d in days]
    P = {"today's plan, no additions": ("now", None), "today's plan + idle + double": ("now", sf.today), "DELL last in the 4th slot, no additions": ("last", None), "DELL last in the 4th slot + idle + double": ("last", sf.today),
         "DELL added, nobody out + idle + double": ("both", sf.today), "swap, no additions": ("swap", None), "swap + idle only": ("swap", lambda m, d: sf.today(m, d, dbl=0)), "swap + double only": ("swap", lambda m, d: sf.today(m, d, idle=0)),
         "swap + idle + double": ("swap", sf.today), "swap + idle + double, DELL flat": ("swap", dell_flat), "swap + idle + double, DELL not counted": ("swap", not_counted), "swap + double, idle on days without DELL": ("swap", no_idle_with_dell)}
    print("days by trades in the 3 slots (0-3): " + "; ".join(f"{k} " + ", ".join(f"{p} {np.bincount([len(d.book) for d, x in zip(D[k], w) if x], minlength=4).tolist()}" for p, w in per.items()) for k in ("now", "swap")))
    base_p, keep = None, {}
    for n, (k, plan) in P.items():
        pnl, used, add, usd = [], [], [], []
        for d in D[k]:
            flat = d.book + d.slot; x = [y for y in (plan(m, d) if plan else []) if y[2]]; a = sum(m.added(t, b) * u / 10_000 for t, b, u in x); q = sum(u for *_, u in x)
            pnl.append(sum(t.pct for t in flat) * 100 + a); add.append(a); usd.append(q); used.append(len(flat) * 10_000 + q)
        p, a, q, u = pd.Series(pnl, days), np.array(add), np.array(usd), np.array(used); keep[n] = p
        print(f"{n:42s} peak ${u.max() / 1000:.0f}k | " + " | ".join(f"{j} {p[w].sum():+8,.0f} dd {fall(p[w]):+7,.0f} worst {p[w].min():+6,.0f} sh {p[w].mean() / p[w].std() * 252 ** .5:.2f} avg ${u[w].mean() / 1000:4.1f}k" + (f" added {a[w].sum():+7,.0f} ({a[w].sum() / q[w].sum() * 1e4:+4.0f}/$10k)" if q[w].sum() else "") for j, w in per.items()))
    print("\nwhat $10k added earns in the swap plan, by day kind (mean $ per addition, additions, t by day)"); E = []
    for d in D["swap"]:
        if len(d.book) < 2: continue
        bar = sf.third(d.book) if len(d.book) == 3 else sf.decide(d); has = any(map(is_dell, d.book))
        for t in d.book:
            x = m.added(t, bar)
            if x is not None: E.append(dict(day=d.day, n=len(d.book), kind="DELL day" if has else "no DELL", to=f"DELL {t.rule}" if is_dell(t) else "other", usd=x))
    E = pd.DataFrame(E)
    for key, x in E.groupby(["n", "kind", "to"]):
        def cell(y):
            g = y.groupby("day").usd.mean(); return f"{y.usd.mean():+5.0f} ({len(y)}, t {g.mean() / g.std() * len(g) ** .5 if len(g) > 2 else 0:+.1f}, total {y.usd.sum():+,.0f})"
        print(f"  {str(key):36s}" + " | ".join(f"{j} {cell(y)}" for j, y in ((j, x[x.day.isin(days[w])]) for j, w in per.items()) if len(y)))
    T = pd.DataFrame(keep); print("\nby year"); print(T.groupby(T.index.year).sum().round(0).astype(int).T.to_string()); print("\n2026 by month"); x = T.loc["2026"]; print(x.groupby(x.index.month).sum().round(0).astype(int).T.to_string())
    for n, k in (("swap + idle + double", "swap"), ("today's plan + idle + double", "now")):
        print(f"worst days of 2026, {n}:")
        for w in T[n].loc["2026"].nsmallest(3).index:
            d = D[k][days.get_loc(w)]; print(f"  {w.date()} {T[n][w]:+,.0f} (today's plan {T[P_NOW][w]:+,.0f}): " + ", ".join(f"{t.ticker} {t.rule} {t.pct * 100:+.0f}" for t in d.book) + " | slot " + ", ".join(f"{t.ticker} {t.pct * 100:+.0f}" for t in d.slot))
    rng = np.random.default_rng(7); x = T["swap + idle + double"]
    for n in ("today's plan + idle + double", "DELL last in the 4th slot + idle + double", "swap + idle + double, DELL flat", "swap + double, idle on days without DELL"):
        d = (x - T[n]).values; w = d[rng.integers(0, len(d), (2000, len(d)))].sum(1); print(f"swap + idle + double minus {n}: {d.sum():+,.0f}, 5-95% {np.percentile(w, 5):+,.0f} to {np.percentile(w, 95):+,.0f}, below zero {(w < 0).mean():.0%}")


if __name__ == "__main__":
    main()
