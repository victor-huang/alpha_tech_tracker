"""How often did the live opening-range engines still hold a position at 13:00 ET? Reads local copies of their logs only."""
import glob
import re
import sys
from collections import defaultdict

ROOT = "/Users/victorhuang/work/alpha_tech_tracker/logs"
ROW = re.compile(r"^\s{2}(\S+)\s+\[([^\]]+)\]\s+(.+?)\s+(\d+)(sh|ct|x)?\s+(\d\d:\d\d)\s+(\d\d:\d\d|-+|—)\s+(.*)$")


def rows(text_by_day):
    out = defaultdict(dict)
    for day, lines in text_by_day.items():
        for line in lines:
            m = ROW.match(line)
            if not m or "[stock]" not in m.group(3):
                continue
            tick, sig, _, qty, _, entry, exit_, rest = m.groups()
            px = re.search(r"\$([\d.]+)", rest)
            reason = rest.split()[-1]
            # the summary is printed again on a restart: key on ticker + entry time + signal
            out[day][(tick, sig, entry)] = (int(qty), float(px.group(1)) if px else 0.0, entry, exit_, reason)
    return out


def report(name, data, days):
    held = {}
    for day, trades in data.items():
        cost = sum(q * p for q, p, e, x, _ in trades.values() if e < "13:00" and (not x[0].isdigit() or x >= "13:00"))
        n = sum(1 for q, p, e, x, _ in trades.values() if e < "13:00" and (not x[0].isdigit() or x >= "13:00"))
        if n:
            held[day] = (n, cost)
    traded = len([d for d in data if data[d]])
    print(f"{name}: {len(days)} sessions with a log, {traded} with trades; still holding at 13:00 on {len(held)}")
    if held:
        costs = sorted(c for _, c in held.values())
        print(f"   positions held: mean {sum(n for n, _ in held.values()) / len(held):.1f}; $ held: median {costs[len(costs)//2]:,.0f}, max {costs[-1]:,.0f}")
        print("   last 8 such days:", ", ".join(f"{d} ({n}, ${c:,.0f})" for d, (n, c) in sorted(held.items())[-8:]))


stock = {}
for f in sorted(glob.glob(f"{ROOT}/ec2_stock_live_2026/op_momentum_*.log")):
    day = f[-14:-4]
    with open(f, errors="replace") as h:
        stock[day] = [l.rstrip("\n") for l in h if l.startswith("  ") and "[stock]" in l]
sess = [d for d in stock if __import__("datetime").date.fromisoformat(d).weekday() < 5]
report("stock engine (Alpaca live)", rows(stock), sess)

win, day = defaultdict(list), None
for line in open(f"{ROOT}/winrate_ec2_20261212_211541/live/daily_summaries.txt", errors="replace"):
    m = re.match(r"### op_momentum_(\d{4}-\d\d-\d\d)", line)
    if m:
        day = m.group(1)
        win[day]
    elif day:
        win[day].append(line.rstrip("\n"))
win = {d: v for d, v in win.items() if d >= "2026-07-28"}
sess = [d for d in win if __import__("datetime").date.fromisoformat(d).weekday() < 5]
report("win-rate engine (TradeStation live, stock since 07-28)", rows(win), sess)
