"""Placebo for stage_wf's per-stage monthly scheme: each month pick 2 random variants per stage (instead of the fit's top 2)
and trade them the same way; where does the fitted scheme's total fall in that distribution?  usage: stage_placebo.py TICKER"""
import contextlib
import io
import numpy as np
with contextlib.redirect_stdout(io.StringIO()):
    import stage_wf as s
rng = np.random.default_rng(0)
for nm, st in s.STAGES.items():
    fitted = int(s.pd.DataFrame(s.res).set_index("scheme").loc[f"S-{nm}: monthly per-stage top 2 (12 months)", "total"])
    tots = []
    for _ in range(300):
        pnl = np.zeros(s.n)
        for m in s.months:
            picks = {v: list(rng.choice(len(s.keys), 2, replace=False)) for v in (1, 0, -1)}
            for i in s.mi[m]:
                pnl[i] = np.nansum(s.M[i, picks[st[i]]])
        tots.append(pnl.sum() * 100)
    tots = np.array(tots)
    print(f"{s.T} S-{nm}: fitted {fitted:+,} $; random picks: median {np.median(tots):+,.0f}, 5-95% "
          f"[{np.percentile(tots, 5):+,.0f}, {np.percentile(tots, 95):+,.0f}], share of random >= fitted {np.mean(tots >= fitted) * 100:.0f}%")


def per_stage(st):
    pnl = np.zeros(s.n)
    for m in s.months:
        picks = {v: s.select(np.nonzero((s.mon < m) & (s.mon >= m - 12) & (st == v))[0], 2, 10) for v in (1, 0, -1)}
        for i in s.mi[m]:
            pnl[i] = np.nansum(s.M[i, picks[st[i]]]) if picks[st[i]] else 0.0
    return pnl.sum() * 100


for nm, st in s.STAGES.items():
    fitted = per_stage(st)
    sh = np.array([per_stage(np.roll(st, int(k))) for k in rng.integers(40, s.n - 40, 200)])
    print(f"{s.T} S-{nm} with time-shifted stage labels (same procedure): fitted {fitted:+,.0f} $; shifted median "
          f"{np.median(sh):+,.0f}, 5-95% [{np.percentile(sh, 5):+,.0f}, {np.percentile(sh, 95):+,.0f}], share >= fitted {np.mean(sh >= fitted) * 100:.0f}%")
