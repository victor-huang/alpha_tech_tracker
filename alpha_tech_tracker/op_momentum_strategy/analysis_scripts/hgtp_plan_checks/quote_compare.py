"""How far apart are Alpaca's IEX quotes and TradeStation's consolidated ones, on the live stock engine's own log lines?"""
import collections
import glob
import re
import statistics as st

BOOK = set("BE PLTR CRWD ALAB APP QBTS RGTI ASTS SNDK CRWV MRNA".split())
LINE = re.compile(r"^(\d{4}-\d\d-\d\d) (\d\d):(\d\d):\d\d .*QUOTE COMPARE ([A-Z.]+): Alpaca IEX bid=([\d.]+) ask=([\d.]+) \| "
                  r"TradeStation bid=([\d.]+) ask=([\d.]+)")
files = sorted(glob.glob("logs/ec2_stock_live_2026/op_momentum_2026-*.log"))
rows, entries, book_entries = [], 0, collections.Counter()
for f in files:
    for line in open(f, errors="ignore"):
        m = LINE.match(line)
        if m:
            day, h, mi = m.group(1), int(m.group(2)), int(m.group(3))
            ib, ia, tb, ta = map(float, m.groups()[4:])
            if min(ib, ia, tb, ta) > 0:
                mid = (tb + ta) / 2
                rows.append((day, h * 60 + mi, m.group(4), (ia - ib) / mid * 1e4, (ta - tb) / mid * 1e4,
                             abs((ib + ia) / 2 - mid) / mid * 1e4))
        e = re.search(r"STOCK FILL_ESC step1 attempt=1 (BUY_OPEN|SELL_OPEN) ([A-Z.]+):", line)
        if e:
            entries += 1
            book_entries[e.group(2)] += e.group(2) in BOOK
print("logs", files[0][-14:-4], "..", files[-1][-14:-4], "| quote comparisons", len(rows), "| days", len({r[0] for r in rows}),
      rows[0][0] if rows else "", rows[-1][0] if rows else "")
print("entries", entries, "in book tickers", {k: v for k, v in book_entries.items() if v})
# log times are UTC; regular hours 13:30-20:00 (EDT) / 14:30-21:00 (EST)
reg = [r for r in rows if (13 * 60 + 30 if r[0] < "2026-11-01" else 14 * 60 + 30) <= r[1] < (20 * 60 if r[0] < "2026-11-01" else 21 * 60)
       and r[0] != "2026-11-27"]
early = [r for r in reg if r[1] < (13 * 60 + 60 if r[0] < "2026-11-01" else 14 * 60 + 60)]
for name, rs in (("regular hours", reg), ("first 30 minutes", early)):
    if rs:
        q = lambda i, p: sorted(r[i] for r in rs)[int(p * (len(rs) - 1))]
        print(f"{name}: n={len(rs)} median spread IEX {q(3, .5):.0f} bps vs TradeStation {q(4, .5):.0f} bps | "
              f"90th pct {q(3, .9):.0f} vs {q(4, .9):.0f} | mids apart: median {q(5, .5):.0f}, 90th pct {q(5, .9):.0f} bps")
