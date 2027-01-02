# Checks behind the momentum-top-n engine plan (2027-01-02)

Plan: `op_momentum_strategy/dev/active/MOMENTUM_TOP_N_ENGINE_PLAN.md`. Run from the repo root with the virtualenv active,
`PYTHONPATH=$PWD` and the Alpaca keys set; `C` is this folder.

| File | What it is |
|---|---|
| `light_picks.py` | The top-15 list and doubler share from the Large tier's bars alone (about 0.6 GB, 20 s), the full pipeline, and a comparison |
| `picks_2026.csv` | Its output for every 2026 checkpoint: the golden file for step M0 |
| `execution_timing.py`, `execution_timing.csv` | The paper default with fills at the same close, next open and next close, 2017–2026 (under 2 minutes) |

```bash
python $C/light_picks.py 2026 2026-12-31 /tmp/light.csv
python $C/light_picks.py 2026 2026-12-04 /tmp/full.csv --full   # needs the SEC cache and the yearly panels
python $C/light_picks.py --compare /tmp/light.csv /tmp/full.csv # 23 shared checkpoints, 23 identical
python $C/execution_timing.py /tmp/timing.csv
```

`execution_timing.py` runs the first part of `../paper_default_tuning/scripts/default_intraday.py` for the daily weights, so
pyflakes reports undefined names there. It also needs `default_intraday.pkl` from that folder. That file, the
yearly panels and `market_data/top_performers/` are not in git.
