"""Live fills are a little worse than the signal price: does the runner's free-balance check still drop trades with round-down sizing?"""
import io, contextlib, re, collections
src = open("slots.py").read().split("for bal, sl, of in (")[0]
src = src.replace("n = len(r.positions); r._on_intent(Intent(ENTER, \"e\", \"BUY\", tr, tr.ticker, tr.setup, tr.entry, BAR_CLOSE))",
  "n = len(r.positions); r._on_intent(Intent(ENTER, \"e\", \"BUY\", tr, tr.ticker, tr.setup, tr.entry, BAR_CLOSE))\n            for p_ in list(r.positions.values())[n:]: p_.entry_stock_price = p_.entry_stock_price * D(str(1 + SLIP / 1e4))")
from decimal import Decimal as D
SLIP = 0
with contextlib.redirect_stdout(io.StringIO()): exec(src)
for cap in (10000, 30000):
    for SLIP in (0, 5, 10, 20):
        s, c = run(cap, 3, 0, days); print(f"capital ${cap:,}, round down, fills {SLIP} bps worse than the signal: {len(s)} of {n3} three-trade days lose a trade")
