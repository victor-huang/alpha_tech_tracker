"""ORB / drive sim on every universe session with dv20 > $20M, 2017+. out: orb_all.pkl"""
import pandas as pd, lib, sim_orb
if __name__ == "__main__":
    s = lib.sessions()
    u = pd.read_pickle("universe.pkl").drop_duplicates(["month", "ticker"])
    x = s.merge(u[["month", "ticker"]], on=["month", "ticker"])
    x = x[(x.dv20 > 20e6) & (x.m0 != 0) & (x.year >= 2017)]
    print(len(x))
    r = sim_orb.run(x[["ticker", "day", "adr_pct"]])
    r.to_pickle("orb_all.pkl"); print(r.shape)
