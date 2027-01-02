"""FTNT's default rule plus "first bar up within 40 sessions of a 200-day retake, above the 20 / 50 / 200-day averages" (ftnt_up_waves.py) in the book of DELL for CRWD: as FTNT's rule in the shared fourth
slot, behind MPC in it, and in the 3 main slots.  The midday dip, which needs the slot free at 12:30, is counted apart.  BE still has its old rule here, in every version.
Flat $10k a trade, and with the mock engine's added money; not compounded.  Run from the repo root.  usage: ftnt_retake_book.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

END = date(2026, 12, 30)


def dipx(t):
    import midday_dip as md
    x = md.dips(t); return x[x["at"] == "12:30"]


def main():
    with ProcessPoolExecutor(3) as p: dip = pd.concat(p.map(dipx, ["ALAB", "APP", "BE"]))
    import add_ticker_book as ab, hgtp_replay as h, doubling_method as dm, sizing_four_slots as sf, sizing_live as sz
    from dell_book import dell_trades, refillable
    from fourth_slot import share
    from spcx_book import FIRST, fall, refill, spcx_trades
    s = {pd.Timestamp(d): x for d, x in h._lab(END).load("FTNT", full_only=False).items()}
    c = pd.Series({d: x.Close.iloc[-1] for d, x in s.items()}).sort_index(); m2, m5, mm = (c.rolling(n).mean() for n in (20, 50, 200))
    above = (c > mm) & mm.notna(); cross = above & ~above.shift(fill_value=False) & ((c < mm).rolling(20).sum().shift() >= 5); all3 = above & (c > m2) & (c > m5)
    on = ((cross.astype(float).rolling(40, min_periods=1).max() > 0) & all3).shift(1).fillna(False).astype(bool)
    new = lambda f: (not (f.o - f.pc) / f.adr < -.25) and f.c0 > f.o and bool(on.get(f.Index, False))
    ab.RULES["FTNT-retake"] = ("FTNT", 0, 77, new); G = ab.rule_trades("FTNT-biggap", END, 8); N = ab.rule_trades("FTNT-retake", END, 8)
    print("check gap", len(G), round(G.pct.sum() * 100), "retake", len(N), round(N.pct.sum() * 100))
    cfg = h.load_config(h.CONFIG); led = h.run_book(cfg, date(2020, 1, 1), END); led["day"] = pd.to_datetime(led.day); full = refillable(led, END)
    dell = dell_trades(END, 7); dell = dell[dell.rule.isin(["gap", "short"])].sort_values(["day", "entry_bar"]).groupby("day").head(1)
    F = pd.concat([full[full.ticker != "CRWD"], dell], ignore_index=True); book = refill(F); print("book rules", sorted(set(zip(book.ticker, book.rule))))
    base = {"SPCX": spcx_trades(END), "CRWD": full[full.ticker == "CRWD"], "FTNT": G, "MPC": ab.rule_trades("MPC", END, 7)}
    prices = sz.Prices([*cfg.tickers, "SPCX", "FTNT", "MPC", "DELL"], END); prices.restricted_shorts_skipped = True; M = sf.Money(prices); stage = prices.context["MRNA"].stage == 1
    days = pd.DatetimeIndex([d for d in map(pd.Timestamp, sorted(h._lab(END).load("QQQ", full_only=False))) if d >= pd.Timestamp("2020-01-01")])
    rows = lambda x: {d: list(g.sort_values(["entry_bar", "score"], ascending=[True, False], kind="stable").itertuples()) for d, g in x.groupby("day")}
    both = pd.concat([G, N], ignore_index=True); own = both.pct.mean(); O = ["SPCX", "CRWD", "FTNT", "MPC"]; rest = {k: v for k, v in base.items() if k != "FTNT"}; O3 = list(rest)
    three = lambda score: refill(pd.concat([F, both.assign(score=score)], ignore_index=True))
    V = {"now": (book, share(base, O)), "4th slot: FTNT both rules": (book, share({**base, "FTNT": both}, O)), "4th slot: retake after MPC": (book, share({**base, "RET": N}, O + ["RET"])),
         "3 slots: both, first": (three(9), share(rest, O3)), "3 slots: both, own average": (three(own), share(rest, O3)), "3 slots: both, last": (three(-9), share(rest, O3))}
    per = {"2020-25": days < "2026", "2026": days >= "2026", "all": days >= "2020", "Jun23+": days >= FIRST}; mock = dm.three("new"); R = {}
    dip["rank"] = dip.ticker.map(["ALAB", "APP", "BE"].index); dip = dip.sort_values(["day", "rank"])
    day = lambda t: t.groupby("day").pct.sum().mul(100).reindex(days).fillna(0); B = day(book)
    for n, (b, sl) in V.items():
        rb, rs = rows(b), rows(sl); D = [sf.Day(d, rb.get(d, []), rs.get(d, []), bool(stage.get(d, False))) for d in days]
        flat = pd.Series([sum(t.pct for t in d.book + d.slot) * 100 for d in D], days); dbl = flat + [sum(M.added(t, k) * u / 1e4 for t, k, u in mock(M, d) if u) for d in D]; dp = pd.Series(0., days)
        for d, g in dip.groupby("day"):
            if d not in dp.index or any(t.exit_bar > 35 for t in rs.get(d, [])): continue
            g = g[[not any(t.ticker == q and t.exit_bar > 35 for t in rb.get(d, [])) for q in g.ticker]]
            if len(g): dp[d] = g.usd.iloc[0]
        R[n] = (flat, dbl, dp, sl, b)
    show = lambda p, N0: " | ".join(f"{k} {p[w].sum():+8,.0f} ({p[w].sum() - N0[w].sum():+6,.0f}) dd {fall(p[w]):+6,.0f} worst {p[w].min():+6,.0f} sh {p[w].mean() / p[w].std() * 252 ** .5:.2f}" for k, w in per.items())
    print("book alone", show(B, B))
    for i, name in enumerate(("FLAT", "WITH MOCK ADDED MONEY")):
        print("\n" + name); [print(f"{n:30s}" + show(v[i], R["now"][i])) for n, v in R.items()]
    print("\ndip"); [print(n, {k: f"{v[2][w].sum():+,.0f}/{(v[2][w] != 0).sum()}" for k, w in per.items()}) for n, v in R.items()]
    for n, v in R.items():
        print(n, "SLOT", {k: {t: f"{g.pct.sum() * 100:+,.0f}/{len(g)}" for t, g in v[3][v[3].day.isin(days[w])].groupby(["ticker", "rule"])} for k, w in per.items() if k in ("2020-25", "2026")})
    for n in list(R)[3:]: b = R[n][4]; f = b[b.ticker == "FTNT"]; print(n, "FTNT taken in book", {k: f"{f[f.day.isin(days[w])].pct.sum() * 100:+,.0f}/{int(f.day.isin(days[w]).sum())}" for k, w in per.items()})
    d = R["4th slot: FTNT both rules"][0] - R["now"][0]; print("diff by year", d.groupby(d.index.year).sum().round().to_dict()); z = d.values; w = z[np.random.default_rng(1).integers(0, len(z), (3000, len(z)))].sum(1)
    print("range", np.percentile(w, [5, 95]).round(), (w < 0).mean(), "2026 months", d["2026"].resample("M").sum().round().tolist(), "best changes", d.nlargest(3).round().to_dict())
    nd = N.set_index("day").pct * 100; bb = B.reindex(nd.index); print("retake on book losing days", round(nd[bb < 0].sum()), int((bb < 0).sum()), "corr", round(nd.corr(bb), 2))


if __name__ == "__main__":
    main()
