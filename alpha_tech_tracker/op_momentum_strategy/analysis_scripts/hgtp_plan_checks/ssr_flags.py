"""Do Alpaca's asset flags show a short-sale restriction? Lists the stocks that traded 10%+ below their prior close in the
last finished session (restricted that day and the next) with their flags. Only reads data: ALPACA_API_KEY, ALPACA_SECRET_KEY."""
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import requests
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame

key, secret = os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"]
host = "https://paper-api.alpaca.markets" if key.startswith("PK") else "https://api.alpaca.markets"
# not through alpaca-py: its get_all_assets fails on exchange codes it doesn't know (TXSE, December 2026)
answer = requests.get(f"{host}/v2/assets", params={"status": "active", "asset_class": "us_equity"}, timeout=60,
                      headers={"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret})
answer.raise_for_status()
assets = {a["symbol"]: a for a in answer.json() if a["tradable"] and a["exchange"] != "OTC" and a["symbol"].isalpha()}
client, now = StockHistoricalDataClient(key, secret), datetime.utcnow()


def daily(symbols):
    return client.get_stock_bars(StockBarsRequest(symbol_or_symbols=symbols, timeframe=TimeFrame.Day, feed="sip",
                                                  start=now - timedelta(days=7), end=now - timedelta(minutes=16))).data


names = sorted(assets)
with ThreadPoolExecutor(4) as pool:
    bars = {s: b for part in pool.map(daily, [names[i:i + 500] for i in range(0, len(names), 500)]) for s, b in part.items()}
last = max(b[-1].timestamp for b in bars.values())
fell = {s: b[-1].low / b[-2].close - 1 for s, b in bars.items() if len(b) > 1 and b[-1].timestamp == last
        and b[-1].low <= 0.9 * b[-2].close and b[-1].close >= 10 and b[-1].close * b[-1].volume > 20e6}
flags = {s: (assets[s]["shortable"], assets[s]["easy_to_borrow"]) for s in fell}
print(f"{last.date()}: {len(fell)} traded 10%+ lower (price $10+, over $20M traded); (shortable, easy to borrow): {Counter(flags.values())}")
for s in sorted(fell, key=fell.get):
    print(f"{s:6s} {fell[s]:7.1%}  shortable {flags[s][0]!s:5}  easy to borrow {flags[s][1]!s:5}  {assets[s]['name'][:60]}")
