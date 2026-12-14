"""Point-in-time IBD 50 lists, from the quarterly holdings of FFTY, the ETF that tracks the IBD 50 Index.

IBD keeps no archive of past IBD 50 lists. FFTY holds the index and rebalances weekly, so its quarterly SEC holdings
reports give the list on each report date (fiscal quarters end Jan / Apr / Jul / Oct).

Data: research/data/ibd50_lists.csv, one row per holding:
    report_date  the holdings date (the list that week)
    filed        SEC filing date (the report was public then; the list itself was published by IBD that week)
    source       NPORT-P (Innovator ETFs Trust, series S000047761, Apr 2020 - Jan 2026),
                 N-CSRS (Capital-Force ETF Trust semiannual report, Apr 30 2026: names mapped to tickers by hand,
                 no weights), NPORT-P CapForce (Capital-Force ETF Trust, CIK 2104659, from Jul 2026)
    ticker, name, cusip, pct (percent of net assets; empty for the N-CSRS list)
The fund moved from Innovator to Capital-Force (CapForce IBD 50 ETF, same ticker) after the close on Apr 24 2026.
Only quarter-end holdings are public; N-PORT starts with the Apr 2020 report (2015-2019 would need older N-Q / N-CSR
filings, not parsed).

Refresh (SEC asks every client to identify itself: SEC_USER_AGENT="Name email", never stored):
    SEC_USER_AGENT="..." python -m alpha_tech_tracker.research.ibd50_lists refresh
Query:
    python -m alpha_tech_tracker.research.ibd50_lists as-of 2025-06-15
    python -m alpha_tech_tracker.research.ibd50_lists history SNDK
Findings: op_momentum_strategy/research/findings/drive_top_n_point_in_time_2017_2026.md (section 8).
"""
import argparse
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import date
from typing import List, Optional, Set, Tuple

import pandas as pd
import requests

DATA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ibd50_lists.csv")
COLUMNS = ["report_date", "filed", "source", "ticker", "name", "cusip", "pct"]
NS = {"n": "http://www.sec.gov/edgar/nport"}
# (EDGAR id to list NPORT-P filings for, source label); the Capital-Force trust also files other funds
FILERS = [("S000047761", "NPORT-P"), ("0002104659", "NPORT-P CapForce")]
MAX_AGE_DAYS = 100
EDGAR_LIST = ("https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={id}&type=NPORT-P&dateb=&owner=include"
              "&start={start}&count=100&output=atom")


def parse_nport(xml: bytes) -> Tuple[str, str, List[dict]]:
    """(series name, report date, stock holdings as dicts of ticker, name, cusip, pct) of one N-PORT primary_doc.xml."""
    root = ET.fromstring(xml)
    series = root.findtext(".//n:genInfo/n:seriesName", default="", namespaces=NS)
    report = root.findtext(".//n:genInfo/n:repPdDate", default="", namespaces=NS)
    rows = []
    for inv in root.iterfind(".//n:invstOrSec", NS):
        if inv.findtext("n:assetCat", default="EC", namespaces=NS) != "EC":
            continue
        tick = inv.find("n:identifiers/n:ticker", NS)
        rows.append({"ticker": normalize(tick.get("value", "") if tick is not None else ""),
                     "name": inv.findtext("n:name", default="", namespaces=NS),
                     "cusip": inv.findtext("n:cusip", default="", namespaces=NS),
                     "pct": float(inv.findtext("n:pctVal", default="nan", namespaces=NS))})
    return series, report, rows


def normalize(ticker: str) -> str:
    return ticker.strip().upper().replace("/", ".").replace(" ", "")


def parse_filing_list(atom: str) -> List[Tuple[str, str]]:
    """(filing folder URL, filed date) of each NPORT-P entry in an EDGAR company atom feed."""
    out = []
    for entry in re.findall(r"<entry>(.*?)</entry>", atom, re.S):
        href = re.search(r"<filing-href>(.*?)</filing-href>", entry)
        filed = re.search(r"<filing-date>(.*?)</filing-date>", entry)
        form = re.search(r"<filing-type>(.*?)</filing-type>", entry)
        if href and filed and form and form.group(1) == "NPORT-P":
            out.append((href.group(1).rsplit("/", 1)[0], filed.group(1)))
    return out


def _session() -> requests.Session:
    agent = os.environ.get("SEC_USER_AGENT")
    if not agent:
        raise SystemExit("set SEC_USER_AGENT (e.g. 'Name email@example.com') for SEC requests")
    s = requests.Session()
    s.headers.update({"User-Agent": agent, "Accept-Encoding": "gzip, deflate"})
    return s


def _get(s: requests.Session, url: str) -> requests.Response:
    for attempt in range(5):
        time.sleep(0.15)
        r = s.get(url, timeout=60)
        if r.status_code == 200:
            return r
        time.sleep(2 * (attempt + 1))
    r.raise_for_status()
    return r


def is_ibd50(series_name: str) -> bool:
    name = series_name.upper()
    return "IBD" in name and "50" in name and "BREAKOUT" not in name


def refresh(path: str = DATA_PATH) -> pd.DataFrame:
    """Adds every IBD 50 N-PORT report not yet in the file (rows from other sources are kept) and saves it."""
    s = _session()
    lists = load(path) if os.path.exists(path) else pd.DataFrame(columns=COLUMNS)
    have = set(lists.report_date.astype(str))
    new = []
    for edgar_id, source in FILERS:
        start = 0
        while True:
            found = parse_filing_list(_get(s, EDGAR_LIST.format(id=edgar_id, start=start)).text)
            for folder, filed in found:
                series, report, rows = parse_nport(_get(s, folder + "/primary_doc.xml").content)
                if is_ibd50(series) and report not in have:
                    new += [{"report_date": report, "filed": filed, "source": source, **r} for r in rows]
                    have.add(report)
            if len(found) < 100:
                break
            start += 100
    out = pd.concat([lists, pd.DataFrame(new, columns=COLUMNS)]).sort_values(["report_date", "ticker"])
    out.to_csv(path, index=False)
    print(f"added {len({r['report_date'] for r in new})} lists; {out.report_date.nunique()} in {path}")
    return out


def load(path: str = DATA_PATH) -> pd.DataFrame:
    return pd.read_csv(path, dtype={"report_date": str, "filed": str, "ticker": str})


def list_as_of(day, lists: Optional[pd.DataFrame] = None, max_age_days: int = MAX_AGE_DAYS) -> Set[str]:
    """Tickers on the latest list dated on or before day, or an empty set if that list is older than max_age_days."""
    lists = load() if lists is None else lists
    day = pd.Timestamp(day)
    dates = pd.to_datetime(lists.report_date.unique())
    past = dates[dates <= day]
    if not len(past) or (day - past.max()).days > max_age_days:
        return set()
    latest = past.max().strftime("%Y-%m-%d")
    return set(lists.loc[lists.report_date == latest, "ticker"].dropna())


def history(ticker: str, lists: Optional[pd.DataFrame] = None) -> List[str]:
    """Report dates whose list includes ticker."""
    lists = load() if lists is None else lists
    return sorted(lists.loc[lists.ticker == normalize(ticker), "report_date"].unique())


def _main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("refresh")
    p = sub.add_parser("as-of")
    p.add_argument("day", nargs="?", default=date.today().isoformat())
    h = sub.add_parser("history")
    h.add_argument("ticker")
    args = parser.parse_args(argv)
    if args.cmd == "refresh":
        refresh()
    elif args.cmd == "as-of":
        names = sorted(list_as_of(args.day))
        print(f"{len(names)} names: {' '.join(names)}")
    else:
        print(" ".join(history(args.ticker)) or "never on a list")


if __name__ == "__main__":
    _main()
