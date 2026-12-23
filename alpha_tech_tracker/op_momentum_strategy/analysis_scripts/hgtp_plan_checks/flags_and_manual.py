import glob, re, sys
from collections import Counter
sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpha_tech_tracker.op_momentum_strategy.cli.args import parse_args

print("--- opening-range flags given with the wave strategy: accepted?")
for extra in (["--daily-max-loss", "500"], ["--capital", "30000"], ["--top", "3"], ["--stop-pct", "0.3"], ["--trade-type", "stock"], ["--max-loss-pct", "0.02"]):
    a = parse_args(["run", "--strategy", "wave-setups"] + extra)
    print("  ", " ".join(extra), "-> accepted")
d = parse_args(["run"])
print("default --daily-max-loss:", d.daily_max_loss, "| --feed:", d.feed, "| --capital:", d.capital)
src = open("/Users/victorhuang/work/alpha_tech_tracker/alpha_tech_tracker/op_momentum_strategy/cli/wave.py").read()
print("read by cli/wave.py:", sorted(set(re.findall(r"args\.(\w+)", src))))

ROOT = "/Users/victorhuang/work/alpha_tech_tracker/logs"
row = re.compile(r"^\s{2}(\S+)\s+\[([^\]]+)\]\s+(\S+ \[stock\])\s+(\d+)sh\s+(\d\d:\d\d)\s+(\d\d:\d\d)\s+.*?(\w+)\s*$")
def count(lines_by_day, name):
    reasons, days = Counter(), set()
    for day, lines in lines_by_day.items():
        seen = set()
        for l in lines:
            m = row.match(l)
            if not m: continue
            k = (m.group(1), m.group(2), m.group(4), m.group(5), m.group(6), m.group(7))
            if k in seen: continue
            seen.add(k); reasons[m.group(7)] += 1
            if m.group(7) == "manual_close": days.add(day)
    print(name, dict(reasons.most_common()), "| days with a manual close:", len(days), sorted(days)[-6:])
stock = {f[-14:-4]: [l.rstrip("\n") for l in open(f, errors="replace") if "[stock]" in l] for f in glob.glob(f"{ROOT}/ec2_stock_live_2026/op_momentum_*.log")}
print("--- exits on the live engines"); count(stock, "stock engine:")
win, day = {}, None
for line in open(f"{ROOT}/winrate_ec2_20261212_211541/live/daily_summaries.txt", errors="replace"):
    m = re.match(r"### op_momentum_(\d{4}-\d\d-\d\d)", line)
    if m: day = m.group(1); win.setdefault(day, [])
    elif day: win[day].append(line.rstrip("\n"))
count({d: v for d, v in win.items() if d >= "2026-07-28"}, "win-rate engine since 07-28:")
