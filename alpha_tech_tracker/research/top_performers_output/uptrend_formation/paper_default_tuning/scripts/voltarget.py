"""Vol targeting on the paper default, post-processing the saved daily series (trail25 book, 15 and 12 names)."""
import sys

import numpy as np
import pandas as pd
import yfinance as yf

COST = 1e-3   # 10 bps per unit of exposure traded
SWITCH_COST = 1e-3
src, periods = sys.argv[1], sys.argv[2:]
df = pd.read_pickle(src)
irx = yf.download("^IRX", start="2004-01-01", end="2026-12-06", progress=False, auto_adjust=False)["Close"]
irx = irx.squeeze() if hasattr(irx, "squeeze") else irx
irx.index = pd.to_datetime(irx.index).tz_localize(None)
tbill = irx.reindex(df.index).ffill().bfill() / 100 / 252
w, off = df["w_book"], df["in_cash"].astype(bool)
flips = off.astype(int).diff().abs().fillna(0) * SWITCH_COST
first_of_cp = w.index  # placeholder


def stats(r):
    eq = (1 + r).cumprod(); n = len(r) / 252
    return eq.iloc[-1] ** (1 / n) - 1, (eq / eq.cummax() - 1).min()


def exposure(r, target, lookback, cap, band):
    vol = r.rolling(lookback, min_periods=lookback // 2).std() * np.sqrt(252)
    raw = (target / vol).clip(upper=cap).shift(1).fillna(cap)
    e = raw.copy()
    cur = e.iloc[0]
    out = []
    for x in raw.values:
        if abs(x - cur) > band:
            cur = x
        out.append(cur)
    return pd.Series(out, index=r.index)


def account(book, top7, e_book=None, e_all=None):
    eb = 1.0 if e_book is None else e_book
    book_leg = eb * book + (1 - eb) * tbill - (0 if e_book is None else e_book.diff().abs().fillna(0) * COST)
    base = w * book_leg + (1 - w) * top7 - w.diff().abs().fillna(0) * SWITCH_COST
    r = base.where(~off, tbill) - flips
    if e_all is not None:
        r = e_all * r + (1 - e_all) * tbill - e_all.diff().abs().fillna(0) * COST
    return r


rows = []
for top in (15, 12):
    book = df[f"book_trail25_{top}"]
    base = account(book, df["top7"])
    def add(label, r, e=None):
        row = {"top": top, "variant": label, "avg_exposure": np.nan if e is None else round(e.mean(), 2)}
        for p in periods:
            c, dd = stats(r.loc[slice(*p.split(":"))])
            row[f"{p} CAGR%"] = round(100 * c, 1); row[f"{p} DD%"] = round(100 * dd, 1)
        yr = (1 + r).groupby(r.index.year).prod() - 1
        byr = (1 + base).groupby(base.index.year).prod() - 1
        row["yrs>base"] = int((yr > byr + 1e-4).sum()); row["yrs<base"] = int((yr < byr - 1e-4).sum())
        row["worst yr%"] = round(100 * yr.min(), 1)
        rows.append(row)
        return yr
    add("current", base)
    print(f"book realized vol (60d median) top {top}:", round(float((book.rolling(60).std() * np.sqrt(252)).median()), 3))
    for target in (0.15, 0.20, 0.25, 0.30, 0.35):
        for lb in (20, 60):
            e = exposure(book, target, lb, 1.0, 0.10)
            add(f"book t{int(target*100)} lb{lb}", account(book, df["top7"], e_book=e), e)
    cur = base
    for k in (0.70, 0.84, 0.91):
        e = pd.Series(k, index=base.index)
        add(f"static acct {int(k*100)}%", account(book, df["top7"], e_all=e), e)
    for target in (0.15, 0.20, 0.25):
        for lb in (20, 60):
            e = exposure(cur, target, lb, 1.0, 0.10)
            add(f"acct t{int(target*100)} lb{lb}", account(book, df["top7"], e_all=e), e)
out = pd.DataFrame(rows)
pd.set_option("display.width", 250)
print(out.to_string(index=False))
out.to_csv(src.replace(".pkl", "_voltarget.csv"), index=False)
