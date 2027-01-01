"""The search space behind the high-growth book's rules, for one ticker: every combination of a signal, its cutoff, an entry time, an exit, a side and a
moving-average stage, each with its % a trade on every session since 2020.  The book's 13 rules are members (BOOK).  Used by rule_hindsight.py.
Entry at the decision bar's close, exit at the close, 12:00, 14:00 or a 0.3 ADR stop; cost as in the study (DELL 7 bps)."""
import os
import sys
from datetime import date
from pathlib import Path

os.environ.setdefault("LAB_START", "2020-01-01")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402

END = date(2026, 12, 24)
ENTRY = {"09:35": 0, "09:45": 2, "10:00": 5, "10:30": 11}
EXITS = ("close", "12:00", "14:00", "stop")
# name -> (ticker, signal, cutoff, entry, exit, side, stage)
BOOK = {"QBTS gap + trend": ("QBTS", "gap_trend", .16, "10:00", "stop", "both", "all"), "RGTI gap + trend": ("RGTI", "gap_trend", .16, "10:00", "stop", "both", "all"),
        "ASTS gap + trend": ("ASTS", "gap_trend", .16, "10:00", "stop", "both", "all"), "BE gap-down buy": ("BE", "gap_fade", .5, "09:35", "close", "long", "all"),
        "ALAB big-day fade": ("ALAB", "prior_big_fade", .8, "09:35", "close", "both", "down"), "ALAB weak-close buy": ("ALAB", "prior_weak_buy", .2, "09:35", "close", "long", "down"),
        "DELL gap + bar up": ("DELL", "gap_bar_up", .25, "09:35", "14:00", "long", "all"), "DELL strong-close short": ("DELL", "prior_strong_below", .3, "10:00", "close", "short", "all"),
        "PLTR gap-down buy": ("PLTR", "gap_fade", .5, "09:35", "close", "long", "all"), "SNDK gap follow": ("SNDK", "gap_follow", .16, "10:00", "stop", "both", "all"),
        "CRWV gap follow": ("CRWV", "gap_follow", .16, "10:00", "stop", "both", "all"), "APP with QQQ": ("APP", "qqq_agree", 0, "09:45", "close", "long", "all"),
        "MRNA QQQ catch-up": ("MRNA", "qqq_catchup", 0, "10:30", "close", "long", "up")}


def pool(ticker, bps=None):
    """(days, [key, ...], X): X[day, rule] = % after cost, nan without a trade.  bps: this cost for every trade instead of the study's.  key = (signal, cutoff, entry, exit, side, stage)."""
    argv, sys.argv = sys.argv, ["ticker_switch_lab.py", ticker, "--end", END.isoformat()]
    try:
        import ticker_switch_lab as lab
    finally:
        sys.argv = argv
    lab.TICKER, lab.END = ticker, END; f, C, _ = lab.build(); r = lab.RAW; O, adr, pc = r["O"][:, 0], r["adr"], r["pc"]; n = len(f); ix = np.arange(n)
    cost = np.full(n, bps / 100) if bps else np.full(n, .07) if ticker == "DELL" else lab.COSTV
    gap = (O - pc) / adr; gs = np.sign(gap); big = (r["pC"] - r["pO"]) / r["pA"]; share = (r["pC"] - r["pL"]) / np.maximum(r["pH"] - r["pL"], 1e-9); bar = np.sign(C[:, 0] - O); up, dn = (bar > 0), (bar < 0)
    stage = f.st_ma.values; trend = np.sign(pc - r["ma20"]); keys, cols, seen = [], [], set()
    for entry, b in ENTRY.items():
        mv, q = np.sign(C[:, b] - O), np.sign(r["QC"][:, b] - r["QO"]); S = {("long", 0): np.ones(n), ("short", 0): -np.ones(n), ("move", 0): mv, ("fade", 0): -mv, ("qqq", 0): q, ("qqq_agree", 0): q * (mv == q), ("qqq_catchup", 0): q * (mv == -q),
             ("qqq_leader_fade", 0): mv * (mv == -q), ("trend_agree", 0): trend * (mv == trend), ("trend_pullback", 0): trend * (mv == -trend), ("prior_dir", 0): np.sign(big), ("prior_dir_fade", 0): -np.sign(big),
             ("prior_dir_confirm", 0): np.sign(big) * (mv == np.sign(big)), ("prior_fade_confirm", 0): -np.sign(big) * (mv == -np.sign(big)), ("red_gap_up", 0): (big < 0) & (gap > 0), ("green_gap_down", 0): -1. * ((big > 0) & (gap < 0))}
        for g in (.16, .25, .5):
            far = abs(gap) > g
            S.update({("gap_fade", g): -gs * far, ("gap_go", g): gs * far, ("gap_follow", g): gs * far * (mv == gs), ("gap_fade_confirm", g): -gs * far * (mv == -gs), ("gap_trend", g): gs * far * (mv == gs) * (trend == gs), ("gap_bar_up", g): 1. * far * up, ("gap_bar_down", g): -1. * far * dn})
        for m in (.5, .8): S.update({("prior_big_fade", m): -np.sign(big) * (abs(big) > m), ("prior_big_follow", m): np.sign(big) * (abs(big) > m)})
        for s in (.2, .3):
            lo, hi = share < s, share > 1 - s
            S.update({("prior_weak_buy", s): 1. * lo, ("prior_weak_short", s): -1. * lo, ("prior_strong_short", s): -1. * hi, ("prior_strong_buy", s): 1. * hi, ("prior_strong_below", s): -1. * hi * (mv < 0), ("prior_strong_above", s): 1. * hi * (mv > 0), ("prior_weak_above", s): 1. * lo * (mv > 0), ("prior_weak_below", s): -1. * lo * (mv < 0)})
        later = C[:, b + 1:]
        for (sig, cut), side in S.items():
            side = np.nan_to_num(side); hit = side[:, None] * (later - (C[:, b] - side * .3 * adr)[:, None]) < 0; ends = {"close": np.full(n, 77), "12:00": np.full(n, 29), "14:00": np.full(n, 53), "stop": np.where(hit.any(1), b + 1 + hit.argmax(1), 77)}
            for ex in EXITS:
                pnl = side * (C[ix, ends[ex]] / C[:, b] - 1) * 100 - cost
                for sd, on in (("both", side != 0), ("long", side > 0), ("short", side < 0)):
                    if not on.any() or (sd == "both" and not ((side > 0).any() and (side < 0).any())): continue
                    for st, m in (("all", on), ("up", on & (stage == 1)), ("down", on & (stage == -1))):
                        x = np.where(m, pnl, np.nan); h = x.tobytes()
                        if m.sum() < 5 or h in seen: continue
                        seen.add(h); keys.append((sig, cut, entry, ex, sd, st)); cols.append(x)
    days = f.day.values.astype("datetime64[D]"); X = np.column_stack(cols)
    if ticker == "DELL": k = ~((days >= np.datetime64("2021-10-25")) & (days <= np.datetime64("2021-11-23"))); days, X = days[k], X[k]
    return days, keys, X
