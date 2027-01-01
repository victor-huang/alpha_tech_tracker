"""Combine the rule lab's QQQ-direction rules into one trade a day: A = at 09:45 trade the ticker's move so far when QQQ moved
the same way; B = at 10:00 trade QQQ's direction; 'A, else B' takes A when it fires, else B.  Reads intraday_rule_lab_<TICKER>.pkl.
By period and by month of 2026, % of the position added up, net of the lab's cost.
usage: rule_lab_combo.py [TICKER]"""
import sys

import pandas as pd

TICKER = sys.argv[1].upper() if len(sys.argv) > 1 else "APP"
PER = ["2022", "2023", "2024", "2025H1", "2025H2", "2026H1", "2026H2"]


def main():
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
    r = pd.read_pickle(f"intraday_rule_lab_{TICKER}.pkl")
    c = {}
    c["A 09:45 APP+QQQ agree (both ways)"] = r["early@09:45 qqq/close"]
    c["B 10:00 QQQ way (both ways)"] = r["qqq@10:00/close"]
    c["A, else B (one trade a day)"] = r["early@09:45 qqq/close"].fillna(r["qqq@10:00/close"])
    c["A long only"] = r["early@09:45 qqq long/close"]
    c["A long, else B long"] = r["early@09:45 qqq long/close"].fillna(r["qqq@10:00 long/close"])
    c["A, else B long only"] = r["early@09:45 qqq/close"].fillna(r["qqq@10:00 long/close"])
    c["long every day 10:00"] = r["long every day 10:00/close"]
    if TICKER != "APP":
        c = {k.replace("APP", TICKER): v for k, v in c.items()}
    t = pd.DataFrame({k: v.groupby(r.per).sum() for k, v in c.items()}).T.reindex(columns=PER)
    t["total"] = t.sum(1); t["trades"] = [v.count() for v in c.values()]; t["%/trade"] = t.total / t.trades
    t["pos periods"] = (t[PER] > 0).sum(1); t["2026 sum"] = t[["2026H1", "2026H2"]].sum(1)
    print(f"{TICKER} combinations, % added up, net of cost"); print(t.round(2))
    m = pd.DataFrame({k: v[r.day.dt.year == 2026].groupby(r.day.dt.to_period("M")).sum() for k, v in c.items()}).round(1)
    print("\n2026 by month"); print(m)


if __name__ == "__main__":
    main()
