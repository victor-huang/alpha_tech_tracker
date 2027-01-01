"""Rules that buy or short every half hour from 12:00 to 14:30 ET (9:00-11:30 Pacific), which rule_pool.py (entries to 10:30 ET) doesn't have.  Signals: the move since the open, the last hour, the place in the
day's range, breaks of the day's high / low, VWAP, QQQ, gap, 20-day trend, the day before; exits at 15:00, the close or a 0.3 ADR stop; buys, shorts, both; by moving-average stage.
1. LABU, MP and GS: the best rules of each one's own stretch against the days before and after it, and the coin-flip check.
2. All tickers: one fixed rule on every ticker, chosen on 2020-24 and tested on 2025 and 2026; the stretch from --recent to 2026-10-31 tested on Nov-Dec.  Errors count all tickers' trades of a day as one.
$ a trade at $10k after a midday round trip (half the spread in, half out): COST.  Days with a 5-min bar without a trade are filled.  Run from the repo root.  usage: midday_rules.py"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

os.environ["LAB_FILL"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rule_pool  # noqa: E402,F401  (LAB_START)

LAST, ENTRY = date(2026, 12, 30), {"12:00": 29, "12:30": 35, "13:00": 41, "13:30": 47, "14:00": 53, "14:30": 59}
COST = {"LABU": 20, "MP": 6, "GS": 5, "DELL": 7}  # bps, others 10
OWN = {"LABU": ("2026-03-01", "2026-10-31"), "MP": ("2025-07-01", "2026-03-31"), "GS": ("2026-05-01", "2026-10-31")}
TICKERS = list(OWN) + "BE QBTS RGTI ASTS ALAB DELL PLTR SNDK CRWV APP MRNA CRWD".split()
FEWEST, FLIPS = 12, 300


def rules(ticker):
    """(days, keys, X): % after cost of every rule on every session, 0 without a trade, and the trade mask."""
    argv, sys.argv = sys.argv, ["ticker_switch_lab.py", ticker, "--end", LAST.isoformat()]
    try:
        import ticker_switch_lab as lab
    finally:
        sys.argv = argv
    lab.TICKER, lab.END = ticker, LAST; f, C, _ = lab.build(); r = lab.RAW; O, adr, pc, n = r["O"][:, 0], r["adr"], r["pc"], len(f); ix = np.arange(n); cost = COST.get(ticker, 10) / 100
    gap, big, share = (O - pc) / adr, (r["pC"] - r["pO"]) / r["pA"], (r["pC"] - r["pL"]) / np.maximum(r["pH"] - r["pL"], 1e-9); gs, trend, stage = np.sign(gap), np.sign(pc - r["ma20"]), f.st_ma.values; keys, cols, masks = [], [], []
    for entry, b in ENTRY.items():
        P = C[:, b]; move, hour = (P - O) / adr, (P - C[:, b - 12]) / adr; m, h = np.sign(move), np.sign(hour); hi, lo = r["H"][:, :b].max(1), r["L"][:, :b].min(1); am_hi, am_lo = r["H"][:, :min(b, 30)].max(1), r["L"][:, :min(b, 30)].min(1); place = (P - lo) / np.maximum(hi - lo, 1e-9); q, qh = np.sign(r["QC"][:, b] - r["QO"]), np.sign(r["QC"][:, b] - r["QC"][:, b - 12]); vw = (P - r["vw"][:, b]) / adr; one = np.ones(n)
        S = {"always buy": one, "always short": -one, "follow move": m, "fade move": -m, "follow move > .5": m * (abs(move) > .5), "fade move > .5": -m * (abs(move) > .5), "follow last hour": h, "fade last hour": -h, "follow last hour > .2": h * (abs(hour) > .2), "fade last hour > .2": -h * (abs(hour) > .2),
             "pullback (day one way, hour the other)": m * (m == -h), "run (day and hour same way)": m * (m == h), "new day high / low, follow": 1. * (P > hi) - (P < lo), "new day high / low, fade": 1. * (P < lo) - (P > hi), "outside morning range, follow": 1. * (P > am_hi) - (P < am_lo), "outside morning range, fade": 1. * (P < am_lo) - (P > am_hi),
             "top / bottom fifth, follow": 1. * (place > .8) - (place < .2), "top / bottom fifth, fade": 1. * (place < .2) - (place > .8), "VWAP side, follow": np.sign(vw), "VWAP side, fade": -np.sign(vw), "far from VWAP, fade": -np.sign(vw) * (abs(vw) > .3), "far from VWAP, follow": np.sign(vw) * (abs(vw) > .3),
             "with QQQ's day": q, "QQQ's last hour": qh, "same way as QQQ": q * (m == q), "catch up with QQQ": q * (m == -q), "against QQQ's day, keep own way": m * (m == -q), "gap held": gs * (abs(gap) > .25) * (m == gs), "gap failed, follow": -gs * (abs(gap) > .25) * (m == -gs), "gap fade": -gs * (abs(gap) > .5), "gap go": gs * (abs(gap) > .5),
             "with 20-day trend": trend * (m == trend), "dip in 20-day trend": trend * (m == -trend), "fade yesterday's big day": -np.sign(big) * (abs(big) > .8), "follow yesterday's big day": np.sign(big) * (abs(big) > .8), "after weak close": 1. * (share < .2), "after strong close, short": -1. * (share > .8)}
        for sig, s in S.items():
            s = np.nan_to_num(s); hit = s[:, None] * (C[:, b + 1:] - (P - s * .3 * adr)[:, None]) < 0
            for ex, e in (("15:00", np.full(n, 65)), ("close", np.full(n, 77)), ("stop", np.where(hit.any(1), b + 1 + hit.argmax(1), 77))):
                x = s * (C[ix, e] / P - 1) * 100 - cost
                for side, on in (("both", s != 0), ("buy", s > 0), ("short", s < 0)):
                    if side != "both" and sig.startswith(("always", "after")): continue
                    for st, k in (("all", on), ("up", on & (stage == 1)), ("down", on & (stage == -1))): keys.append((sig, entry, ex, side, st)); cols.append(np.where(k, x, 0)); masks.append(k)
    return pd.DatetimeIndex(f.day), keys, np.column_stack(cols).astype(np.float32), np.column_stack(masks)


def stat(X, on, w):
    n, s, q = on[w].sum(0), X[w].sum(0), (X[w] ** 2).sum(0); return n, s, s / np.sqrt(np.maximum(n * q - s ** 2, 1e-9) / np.maximum(n - 1, 1))


def show(X, on, w, i): x = X[w, i][on[w, i]] * 100; return f"{x.mean():+.0f} ({len(x)}, {(x > 0).mean():.0%})" if len(x) else "-"


def pick(t, z, size=6, limit=.7):
    """The best by t that are not near copies of a better one."""
    z = z - z.mean(0); z = z / np.maximum(np.sqrt((z ** 2).sum(0)), 1e-9); kept = []
    for i in np.argsort(-t)[:300]:
        if t[i] <= 0 or len(kept) == size: break
        if not kept or (z[:, kept].T @ z[:, i]).max() < limit: kept.append(i)
    return kept


def own(ticker):
    d, keys, X, on = rules(ticker); out = [f"\n=== {ticker}: "]
    if ticker in OWN:
        a, b = map(pd.Timestamp, OWN[ticker]); w = {"stretch": (d >= a) & (d <= b), "before": d < a, "after": d > b}; w = {k: np.asarray(v) for k, v in w.items()}; n, s, t = stat(X, on, w["stretch"]); ok = n >= FEWEST; t = np.where(ok, t, -9); top = pick(t, X[w["stretch"]]); c = COST.get(ticker, 10) / 100
        gross = (X + c * on)[w["stretch"]][:, ok]; m = on[w["stretch"]][:, ok].astype(np.float32); N = m.sum(0); rng = np.random.default_rng(3); e = rng.choice([-1, 1], (FLIPS, len(m))).astype(np.float32); T = e @ gross - c * N; Q = (gross ** 2).sum(0) - 2 * c * (e @ gross) + c * c * N; best = (T / np.sqrt(np.maximum(N * Q - T ** 2, 1e-9) / (N - 1))).max(1)
        h = ok & (t >= np.quantile(t[ok], .95)); part = lambda k: X[w[k]][:, h].sum() / max(on[w[k]][:, h].sum(), 1) * 100; every = lambda k: X[w[k]][:, ok].sum() / on[w[k]][:, ok].sum() * 100
        out[0] += f"stretch {a.date()} to {b.date()}, {ok.sum()} rules; best t {t.max():.1f}, as good by luck in {(best >= t.max()).mean():.0%}; top 5% of rules {part('stretch'):+.0f} in the stretch, {part('before'):+.0f} before, {part('after'):+.0f} after (all rules {every('stretch'):+.0f}, {every('before'):+.0f}, {every('after'):+.0f})"
        out.append(pd.DataFrame([dict(rule=" / ".join(keys[i]), t=round(float(t[i]), 1), **{k: show(X, on, v, i) for k, v in w.items()}) for i in top]).to_string(index=False))
        n0, _, t0 = stat(X, on, w["before"]); both = np.where(ok & (n0 >= 40), np.minimum(t, t0), -9); out.append("good in the stretch and before it (after not used):\n" + pd.DataFrame([dict(rule=" / ".join(keys[i]), t=round(float(both[i]), 1), **{k: show(X, on, v, i) for k, v in w.items()}) for i in pick(both, X, 5)]).to_string(index=False))
    return ticker, d, keys, X, on, "\n".join(out)


def main():
    pd.set_option("display.width", 230, "display.max_columns", 40, "display.max_colwidth", 80)
    with ProcessPoolExecutor(5) as p: R = list(p.map(own, TICKERS))
    for r in R:
        if r[0] in OWN: print(r[5])
    days = pd.DatetimeIndex(sorted(set().union(*[r[1] for r in R]))); keys = R[0][2]; S, N = np.zeros((len(days), len(keys)), np.float32), np.zeros((len(days), len(keys)), np.float32); by = {}
    for t, d, _, X, on, _ in R: k = days.get_indexer(d); S[k] += X; N[k] += on; by[t] = (d, X, on)
    W = {"2020-24": days < "2025", "2025": (days >= "2025") & (days < "2026"), "2026": days >= "2026", "Mar-Oct 26": (days >= "2026-03-01") & (days <= "2026-10-31"), "Nov-Dec 26": days > "2026-10-31"}

    def pooled(w):  # mean a trade and its t, a day's trades taken as one block
        s, n = S[w], N[w]; m = s.sum(0) / np.maximum(n.sum(0), 1); e = np.sqrt(((s - m * n) ** 2).sum(0)) / np.maximum(n.sum(0), 1); return n.sum(0), m * 100, m / np.maximum(e, 1e-9)
    Q = {k: pooled(np.asarray(v)) for k, v in W.items()}

    def up(i, w): return sum((X[np.asarray(w(d))][:, i].sum() > 0) for d, X, _ in by.values())
    line = lambda i: dict(rule=" / ".join(keys[i]), **{k: f"{v[1][i]:+.0f} ({int(v[0][i])}, t {v[2][i]:.1f})" for k, v in Q.items()}, tickers_up=f"{up(i, lambda d: d >= '2025')} of {len(by)} since 2025")
    for name, ref in (("2020-24", "2020-24"), ("Mar-Oct 26", "Mar-Oct 26")):
        t = np.where(Q[ref][0] >= 300, Q[ref][2], -9); top = pick(t, S[np.asarray(W[ref])], 8); print(f"\n=== all {len(by)} tickers, one rule for all, best on {name} of {(t > -9).sum()} rules"); print(pd.DataFrame([line(i) for i in top]).to_string(index=False)); h = t >= np.quantile(t[t > -9], .95); print("top 5%:", {k: round(float((v[1] * v[0])[h].sum() / v[0][h].sum())) for k, v in Q.items()}, "all rules:", {k: round(float((v[1] * v[0]).sum() / v[0].sum())) for k, v in Q.items()})
    first = np.array([k[1] for k in keys]); print("\n=== chosen on 2020-24 at each entry time: the best 10 different rules, then 2025 and 2026, $ a trade")
    for e in ENTRY: c = pick(np.where((Q["2020-24"][0] >= 300) & (first == e), Q["2020-24"][2], -9), S[np.asarray(W["2020-24"])], 10); print(e, {k: round(float((v[1] * v[0])[c].sum() / v[0][c].sum())) for k, v in Q.items()}, "rules up in 2025-26:", sum((v := Q["2025"][1][i] * Q["2025"][0][i] + Q["2026"][1][i] * Q["2026"][0][i]) > 0 for i in c), "of", len(c))
    low = np.min([Q[k][2] for k in ("2020-24", "2025", "2026")], 0); low = np.where(Q["2020-24"][0] >= 300, low, -9); print("\n=== best in all three periods (the weakest t; hindsight)"); print(pd.DataFrame([line(i) for i in pick(low, S, 8)]).to_string(index=False))
    print("\n=== the plain signals, both sides, to the close, 12:00 / 13:00, all tickers"); print(pd.DataFrame([line(i) for i, k in enumerate(keys) if k[1] in ("12:00", "13:00") and k[2:] == ("close", "both", "all")]).to_string(index=False))


if __name__ == "__main__":
    main()
