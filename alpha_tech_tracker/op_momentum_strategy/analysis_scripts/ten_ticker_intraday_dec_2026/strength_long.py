"""Long on early strength: the stock's move from the open by the entry bar, in ADR, alone and relative to QQQ; buy at the
entry bar's close, hold to the close or with a stop at the day's low so far (or 0.3 ADR). $10k a trade, after cost.
usage: strength_long.py TICKER"""
import os
import sys

os.environ.setdefault("LAB_START", "2020-01-01")
T = sys.argv[1].upper(); sys.argv = [sys.argv[0], T]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

f, C, var = lab.build()
R = lab.RAW; O, L, QO, QC, adr = R["O"], R["L"], R["QO"], R["QC"], R["adr"]
o0 = O[:, 0]; yr = f.day.dt.year.values; years = sorted(set(yr)); n = len(f); cost = f.cost.values
up = f.st_ma.values == 1
qadr = None
rows = []


def trade(b, m, stop):
    ent = C[:, b]; ex = C[:, 77].copy()
    if stop is not None:
        for i in np.nonzero(m)[0]:
            hit = np.nonzero(C[i, b + 1:] < stop[i])[0]
            if len(hit):
                ex[i] = C[i, b + 1 + hit[0]]
    return np.where(m, ((ex / ent - 1) * 100 - cost) * 100, np.nan)


for b, tag in ((5, "10:00"), (11, "10:30")):
    s = (C[:, b] - o0) / adr                                    # stock move in ADR
    q = (QC[:, b] / QO - 1) * 100                               # QQQ move %
    rel = (C[:, b] / o0 - 1) * 100 - 1.5 * q                    # stock % minus 1.5 x QQQ %
    rel_adr = rel / (adr / o0 * 100)
    lo = L[:, :b + 1].min(1)
    for nm, m in [(f"move > {k} ADR", s > k) for k in (0.25, 0.5, 0.75, 1.0)] + \
                 [(f"rel QQQ > {k} ADR", rel_adr > k) for k in (0.25, 0.5, 0.75)] + \
                 [("move > 0.5 & MA-up", (s > 0.5) & up), ("rel > 0.5 & MA-up", (rel_adr > 0.5) & up),
                  ("move > 0.5 & QQQ <= 0", (s > 0.5) & (q <= 0))]:
        for ex, st in (("close", None), ("low stop", lo), ("0.3 ADR stop", C[:, b] - 0.3 * adr)):
            x = trade(b, m, st)
            r = {"rule": f"{tag} {nm}", "exit": ex}
            for y in years:
                r[y] = np.nansum(x[yr == y]) / 1e3
            t = x[~np.isnan(x)]
            r["pre"] = sum(r[y] for y in years if y != 2026); r["yrs+"] = sum(r[y] > 0 for y in years if y != 2026)
            r["n26"] = int(((yr == 2026) & m).sum()); r["$/tr26"] = r[2026] * 1e3 / max(r["n26"], 1)
            r["$/tr all"] = t.mean() if len(t) else 0
            rows.append(r)
d = pd.DataFrame(rows).sort_values(2026, ascending=False)
print(f"=== {T}: long on early strength, $k by year; pre = 2020-25 total, yrs+ of 6 earlier years")
print(d.head(25).round(1).to_string(index=False))
