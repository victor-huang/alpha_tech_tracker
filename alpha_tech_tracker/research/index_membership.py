"""Point-in-time S&P 500 and Nasdaq-100 membership, for studies that must avoid survivorship bias.

Data: research/data/index_membership.csv, one row per membership span:
    index   SP500 | NDX100
    ticker  the source's symbol. The sources differ on renames: SP500 uses the symbol of the time (FB until
            2022-06-09, then META), NDX100 uses today's symbol for its whole history (META from 2012, FI not FISV).
            Class shares keep a dot (BRK.B). Map symbols before joining to price data.
    start   first date the ticker is in the index (inclusive)
    end     first date it is no longer in it (exclusive); empty = still a member at the source's last update
research/data/index_membership_meta.json holds each index's sources and the last date the source covers:
membership after that date is the last known list, not confirmed.

Sources (public snapshot tables of the full list on every change date):
    SP500   https://github.com/fja05680/sp500 (from 1996)
    NDX100  https://github.com/floyds1995/Auto-Index-Constituents-Tracker (from 2007, scraped from Wikipedia)

Refresh: python -m alpha_tech_tracker.research.index_membership refresh
Query:   python -m alpha_tech_tracker.research.index_membership as-of 2024-01-02 [--index SP500 NDX100]
         python -m alpha_tech_tracker.research.index_membership history TSLA
"""
import argparse
import io
import json
import os
import urllib.request
from datetime import date
from typing import Dict, Iterable, List, Optional, Set

import pandas as pd

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
SPANS_PATH = os.path.join(DATA_DIR, "index_membership.csv")
META_PATH = os.path.join(DATA_DIR, "index_membership_meta.json")
INDEXES = ("SP500", "NDX100")
SOURCES = {
    "SP500": "https://raw.githubusercontent.com/fja05680/sp500/master/"
             "S%26P%20500%20Historical%20Components%20%26%20Changes%20(Updated).csv",
    "NDX100": "https://raw.githubusercontent.com/floyds1995/Auto-Index-Constituents-Tracker/main/NDX100/"
              "Nasdaq%20100%20Historical%20Components%20%26%20Changes.csv",
}


def snapshots_to_spans(snapshots: pd.DataFrame, index: str) -> pd.DataFrame:
    """Turn a (date, tickers) table of full member lists into one row per continuous membership span."""
    snaps = snapshots.assign(date=pd.to_datetime(snapshots["date"])).sort_values("date")
    dates = list(snaps["date"])
    lists = [{t.strip() for t in str(s).split(",") if t.strip()} for s in snaps["tickers"]]
    spans, open_since = [], {}
    for day, members in zip(dates, lists):
        for ticker in members - set(open_since):
            open_since[ticker] = day
        for ticker in set(open_since) - members:
            spans.append((index, ticker, open_since.pop(ticker), day))
    spans += [(index, ticker, start, pd.NaT) for ticker, start in open_since.items()]
    out = pd.DataFrame(spans, columns=["index", "ticker", "start", "end"])
    return out.sort_values(["ticker", "start"]).reset_index(drop=True)


def refresh(sources: Optional[Dict[str, str]] = None) -> pd.DataFrame:
    """Download both sources and rewrite the spans CSV and the meta JSON."""
    sources = sources or SOURCES
    frames, meta = [], {}
    for index, url in sources.items():
        with urllib.request.urlopen(url, timeout=60) as resp:
            snaps = pd.read_csv(io.StringIO(resp.read().decode("utf-8")))
        frames.append(snapshots_to_spans(snaps, index))
        meta[index] = {"source": url, "first_date": str(pd.to_datetime(snaps["date"]).min().date()),
                       "last_date": str(pd.to_datetime(snaps["date"]).max().date()),
                       "refreshed": str(date.today())}
    spans = pd.concat(frames, ignore_index=True)
    save(spans, meta)
    return spans


def save(spans: pd.DataFrame, meta: dict) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    out = spans.copy()
    for col in ("start", "end"):
        out[col] = pd.to_datetime(out[col]).dt.strftime("%Y-%m-%d")
    out.to_csv(SPANS_PATH, index=False)
    with open(META_PATH, "w") as fh:
        json.dump(meta, fh, indent=1)


def load(path: str = SPANS_PATH) -> pd.DataFrame:
    spans = pd.read_csv(path, dtype={"index": str, "ticker": str})
    spans["start"] = pd.to_datetime(spans["start"])
    spans["end"] = pd.to_datetime(spans["end"])
    return spans


def members_as_of(day, indexes: Iterable[str] = INDEXES, spans: Optional[pd.DataFrame] = None) -> Set[str]:
    """Tickers in any of `indexes` on `day` (start <= day < end)."""
    spans = load() if spans is None else spans
    day = pd.Timestamp(day)
    live = spans[spans["index"].isin(list(indexes)) & (spans["start"] <= day) & (spans["end"].isna() | (spans["end"] > day))]
    return set(live["ticker"])


def was_member(ticker: str, day, indexes: Iterable[str] = INDEXES, spans: Optional[pd.DataFrame] = None) -> bool:
    return ticker in members_as_of(day, indexes, spans)


def history(ticker: str, spans: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    """Every membership span of one ticker, both indexes."""
    spans = load() if spans is None else spans
    return spans[spans["ticker"] == ticker].sort_values("start").reset_index(drop=True)


def _main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("refresh")
    p = sub.add_parser("as-of")
    p.add_argument("day")
    p.add_argument("--index", nargs="+", default=list(INDEXES), choices=INDEXES)
    h = sub.add_parser("history")
    h.add_argument("ticker")
    args = parser.parse_args(argv)
    if args.cmd == "refresh":
        spans = refresh()
        print(f"wrote {len(spans)} spans to {SPANS_PATH}")
        print(json.dumps(json.load(open(META_PATH)), indent=1))
    elif args.cmd == "as-of":
        names = sorted(members_as_of(args.day, args.index))
        print(f"{len(names)} members of {'+'.join(args.index)} on {args.day}:\n" + " ".join(names))
    else:
        print(history(args.ticker).to_string(index=False))


if __name__ == "__main__":
    _main()
