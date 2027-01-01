"""Shared helpers for the leader day-trading study."""
import os
import numpy as np
import pandas as pd

HERE = os.environ.get("LEADERS_DIR", "/Users/victorhuang/work/alpha_tech_tracker/logs/stock_pattern_20261212/leaders_dt")
COST = 10.0  # bps round trip
NOTIONAL = 10_000
_S = None


def sessions():
    global _S
    if _S is None:
        s = pd.read_pickle(f"{HERE}/sessions.pkl")
        q = s[s.ticker == "QQQ"].set_index("day")
        qf = pd.DataFrame({"q_gap": q.gap_pct, "q_m0": q.m0 * q.adr_pct * 100, "q_m15": q.m15 * q.adr_pct * 100,
                           "q_m30": q.m30 * q.adr_pct * 100, "q_pma50": q.pma50, "q_pma20": q.pma20, "q_r21": q.r21,
                           "q_o2c": q.o2c})
        s = s.join(qf, on="day")
        s["month"] = s.day.dt.strftime("%Y-%m")
        s["year"] = s.day.dt.year
        _S = s
    return _S


def month_features(s):
    """Per ticker, the last session of each month: trailing features that become the next month's selection inputs."""
    last = s.sort_values("day").groupby(["ticker", "month"]).tail(1).copy()
    # features as of that day's close: shift r* by one session isn't needed for selection at month end — use the close
    # of the last session: r63 at that row is through the prior close, so add that day's c2c.
    for n in ("r21", "r63", "r126", "r252"):
        last[n + "c"] = last[n] + np.log1p(last.c2c / 1e4)
    last["next_month"] = (pd.to_datetime(last.month) + pd.offsets.MonthBegin(1)).dt.strftime("%Y-%m")
    return last


def pnl(dirn, s, entry, stop):
    """$ P&L a trade at NOTIONAL, cost COST; dirn +1/-1/0."""
    L = s[f"{entry}_L_{stop}"].values; S = s[f"{entry}_S_{stop}"].values
    bps = np.where(dirn > 0, L, np.where(dirn < 0, S, np.nan))
    return pd.Series((bps - COST) / 1e4 * NOTIONAL, index=s.index)


def by_year(p, s, years=range(2017, 2027)):
    g = pd.DataFrame({"p": p, "y": s.year}).dropna()
    t = g.groupby("y").p.agg(["size", "sum", "mean"])
    return t.reindex(years)


def quote_cost(adr_pct, stopped, moc=True, slip=3.0, path="quote_fit.csv"):
    """RT cost bps from real quotes: half the entry-minute quoted spread (by ADR, interpolated from quote_fit.csv medians)
    + slip; exit: stopped -> half the 15:55-type spread + slip, else MOC 1 bp (or half spread + slip if moc=False)."""
    q = pd.read_csv(f"{HERE}/{path}").dropna()
    q["a"] = q.adr * 100
    b = q.groupby(pd.cut(q.a, [0, 2, 3, 4, 6, 8, 12, 100]), observed=True).agg(a=("a", "median"), e=("spr_entry", "median"), x=("spr_exit", "median"))
    a = np.asarray(adr_pct) * 100
    ent = np.interp(a, b.a.values, b.e.values) / 2 + slip
    ex_stop = np.interp(a, b.a.values, b.x.values) / 2 + slip
    ex_eod = 1.0 if moc else ex_stop
    return ent + np.where(stopped, ex_stop, ex_eod)


def final_cost(year, stopped, slip=3.0, haircut=4.0, moc=1.0):
    """RT bps from real quotes on the system's own trades (quote_sys.csv, medians by year): half entry spread + slip;
    stopped -> half the midday spread + slip, else MOC; + haircut for 5-min bar resolution (1-min check: -3..4 bps)."""
    q = pd.read_csv(f"{HERE}/quote_sys.csv").groupby("year")[["spr_entry", "spr_mid"]].median()
    e = q.spr_entry.reindex(np.asarray(year)).values / 2 + slip
    m = q.spr_mid.reindex(np.asarray(year)).values / 2 + slip
    return e + np.where(stopped, m, moc) + haircut
