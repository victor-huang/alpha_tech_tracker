# ADR-leader narrow-range ORB, Dec 2026: scripts

Scripts behind `research/findings/adr_leader_orb_day_trading_dec_2026.md`. Written in
`logs/stock_pattern_20261212/leaders_dt/` (untracked; holds the data and outputs) and copied here; data paths point to
that folder (`LEADERS_DIR` overrides it). Run from it:

```bash
source ~/.pyenv/versions/alpha_tech_tracker/bin/activate
export PYTHONPATH=/Users/victorhuang/work/alpha_tech_tracker
S=/Users/victorhuang/work/alpha_tech_tracker/alpha_tech_tracker/op_momentum_strategy/analysis_scripts/adr_leader_orb_dec_2026
cd /Users/victorhuang/work/alpha_tech_tracker/logs/stock_pattern_20261212/leaders_dt
python -W ignore $S/build_sessions.py      # sessions.pkl: features + fixed-time outcomes, 1.6M ticker-sessions (~5 s)
python -W ignore $S/universe.py            # universe.pkl: point-in-time monthly universe
python -W ignore $S/sim_orb2.py            # orb2_all.pkl: ORB variants on every universe session (~1 min)
python -W ignore $S/grid.py                # orb2_x.pkl (features + costs) and the selection x variant grid
python -W ignore $S/final_system.py 15 0.2 # the final rule: N names, OR cap K x ADR [extra cost bps]
python -W ignore $S/walk_forward.py        # yearly walk-forward of the parameters
```

Order matters (`grid.py` writes `orb2_x.pkl`, which the later scripts read). `quote_sys.py` needs ALPACA_API_KEY / ALPACA_SECRET_KEY (SIP quotes).

| script | what |
|---|---|
| `lib.py` | sessions loader (+QQQ), month features, P&L helpers, `final_cost` (quote-based) |
| `study1.py`, `rules.py` | 20 intraday rules x leader sets x year (section 2) |
| `hindsight_2026.py` | 2026 top-20 performers in NDX / SP500 / R1000 proxy (reference only) |
| `sim_orb.py`, `inplay.py`, `inplay_filters.py`, `sim_all.py`, `study2.py`, `study3.py` | first ORB sims, stocks in play |
| `spread_est.py`, `quote_check.py`, `quote_fit.py`, `quote_sys.py` | spread estimates and real NBBO quote samples |
| `sim_orb2.py`, `grid.py`, `orb_buckets.py`, `tune.py`, `tune2.py`, `orsz_curve.py` | ORB v2 and the parameter search |
| `system.py`, `final_system.py`, `walk_forward.py` | portfolio view, final rule, walk-forward |
| `regime.py`, `candidate_sets.py`, `check_1min.py` | robustness |
| `sar.py`, `lasthalf.py`, `windows.py` | rejected ideas |
