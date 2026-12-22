"""Per-session facts for the rule review: side inputs, prior-session continuity, SSR state, stop overshoot. -> facts_T.csv"""
import os, sys
os.environ.setdefault("LAB_START", "2020-01-01")
T = sys.argv[1].upper(); sys.argv = [sys.argv[0], T]
import numpy as np, pandas as pd
import ticker_switch_lab as lab
f, C, var = lab.build()
R = lab.RAW; O, H, L, adr, pc = R["O"], R["H"], R["L"], R["adr"], R["pc"]
o0 = O[:, 0]
q = lab.load("QQQ"); qdays = sorted(q)
day = pd.to_datetime(f.day.values)
pos = {d: i for i, d in enumerate(qdays)}
prev_q = [qdays[pos[d] - 1] if pos.get(d, 0) > 0 else None for d in day]
prev_row = [None] + list(day[:-1])
po2c = np.r_[np.nan, (C[:-1, 77] - O[:-1, 0]) / adr[:-1]]
lowpc = L.min(1) / pc   # today's low vs prior close (SSR triggers at -10%)
out = pd.DataFrame({"day": day, "gap": f.gap.values, "s5": np.sign(C[:, 5] - o0), "s0": np.sign(C[:, 0] - o0),
                    "po2c": po2c, "st_ma": f.st_ma.values,
                    "c0_pc": C[:, 0] / pc, "c5_pc": C[:, 5] / pc, "low_pc": lowpc,
                    "prev_is_prior_session": [p == r for p, r in zip(prev_q, prev_row)],
                    "px": o0})
# SSR carry-over: yesterday's low <= 90% of the day-before close -> SSR all of today
out["ssr_carry"] = np.r_[False, (lowpc[:-1] <= 0.9)]
out.to_csv(f"facts_{T}.csv", index=False)
print(T, len(out), "sessions; prior row != prior session on", int((~out.prev_is_prior_session).sum()))
