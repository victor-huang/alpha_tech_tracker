"""The ticker rules of intra_day_stock_pattern_discovery_dec_2026.md, rebuilt in this session's lab (same bars, $10 filter,
cost max(15 bps, tick + 5 bps), from 2020), as one % a trade series per rule for the top-3 book.
  SNDK, CRWV  drive  : first 5-min bar's direction at the 09:35 close; SNDK stop 0.3 ADR (5-min close) else the close,
                       CRWV 0.4 ADR trail from the best close
              gap    : 10:00 gap follow: gap > 0.16 ADR and the 09:30-10:00 move the same way, enter at the 10:00 close,
                       stop 0.3 ADR, else the close
              handover: one slot: the drive; at 10:00 on a gap signal keep it if same way, flip if the other way (second
                       round trip charged), take the gap trade if the drive is already out
  MRNA        gapup  : gap-up day (open > prior close): buy the open, sell the close (long only)
  APP         qqqA   : at 09:45, APP and QQQ both up since the open: buy, hold to the close (long only)
usage: extra_rules.py TICKER  -> extra_<T>.pkl  {rule: pd.Series(% a trade, index=day)}"""
import os
import sys

os.environ.setdefault("LAB_START", "2020-01-01")
T = sys.argv[1].upper()
sys.argv = [sys.argv[0], T]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

f, C, var = lab.build()
R = lab.RAW
O, H, L, adr, pc, QO, QC = R["O"], R["H"], R["L"], R["adr"], R["pc"], R["QO"], R["QC"]
cost = lab.COSTV                       # % a round trip
o0 = O[:, 0]; n = len(f); day = pd.to_datetime(f.day.values)


def run(i, side, b, stop=None, trail=None, until=77):
    """Exit bar and exit price for a trade entered at bar b's close: stop / trail on 5-min closes, else bar `until`."""
    ent = C[i, b]; best = ent
    for k in range(b + 1, until + 1):
        c = C[i, k]
        if stop is not None and side * (c - (ent - side * stop)) < 0:
            return k, c
        if trail is not None:
            best = max(best, c) if side > 0 else min(best, c)
            if side * (c - (best - side * trail)) < 0:
                return k, c
    return until, C[i, until]


out = {}
if T in ("SNDK", "CRWV"):
    drv, gp, hov = np.full(n, np.nan), np.full(n, np.nan), np.full(n, np.nan)
    for i in range(n):
        a = adr[i]; s0 = np.sign(C[i, 0] - o0[i])
        kw = dict(stop=0.3 * a) if T == "SNDK" else dict(trail=0.4 * a)
        g = f.gap.values[i]; s5 = np.sign(C[i, 5] - o0[i])
        sig = np.sign(g) if (abs(g) > 0.16 and s5 == np.sign(g)) else 0
        if sig:
            k, px = run(i, sig, 5, stop=0.3 * a)
            gp[i] = sig * (px / C[i, 5] - 1) * 100 - cost[i]
        if s0:
            k, px = run(i, s0, 0, **kw)
            drv[i] = s0 * (px / C[i, 0] - 1) * 100 - cost[i]
            # handover
            open_at10 = k > 5
            if not sig:
                hov[i] = drv[i]
            elif open_at10 and s0 == sig:
                hov[i] = drv[i]
            elif open_at10:                        # flip at 10:00: close the drive, take the gap trade
                hov[i] = s0 * (C[i, 5] / C[i, 0] - 1) * 100 - cost[i] + gp[i]
            else:                                  # drive already out: its result + the gap trade
                hov[i] = drv[i] + gp[i]
        elif sig:
            hov[i] = gp[i]
    out = {"drive": drv, "gap": gp, "handover": hov}
elif T == "MRNA":
    m = o0 > pc
    out = {"gapup": np.where(m, (C[:, 77] / o0 - 1) * 100 - cost, np.nan)}
# APP's rule, computed for every ticker: at 09:45, the stock and QQQ both up since the open -> buy, hold to the close;
# qqqA_both also shorts when both are down; qqqA_s3 adds a 0.3 ADR stop
up = (C[:, 2] > o0) & (QC[:, 2] > QO); dn = (C[:, 2] < o0) & (QC[:, 2] < QO)
r = (C[:, 77] / C[:, 2] - 1) * 100
out["qqqA"] = np.where(up, r - cost, np.nan)
out["qqqA_both"] = np.where(up, r - cost, np.where(dn, -r - cost, np.nan))
s3 = np.full(n, np.nan)
for i in np.nonzero(up)[0]:
    k, px = run(i, 1, 2, stop=0.3 * adr[i])
    s3[i] = (px / C[i, 2] - 1) * 100 - cost[i]
out["qqqA_s3"] = s3
out["long0945"] = r - cost                                   # baseline: buy at 09:45 every day
out["up0945"] = np.where(C[:, 2] > o0, r - cost, np.nan)    # baseline: stock up since the open, QQQ ignored
out["qqqup0945"] = np.where(QC[:, 2] > QO, r - cost, np.nan)  # baseline: QQQ up, the stock ignored
S = {k: pd.Series(v, index=day).dropna() for k, v in out.items()}
pd.to_pickle(S, f"extra_{T}.pkl")
print(f"=== {T}: {n} sessions {day[0].date()}..{day[-1].date()}, $10k a trade, cost max(15 bps, tick + 5)")
for k, s in S.items():
    usd = s * 100
    y = usd.groupby(usd.index.year).agg(["size", "sum"])
    eq = usd.cumsum()
    print(f"  {k:9s} {usd.sum():+9,.0f} / {len(usd)} ({usd.mean():+.0f}) win {(usd > 0).mean():.0%} dd {(eq - eq.cummax()).min():+,.0f} | "
          + " ".join(f"{a % 100}:{r['sum'] / 1e3:+.1f}k/{int(r['size'])}" for a, r in y.iterrows()))
