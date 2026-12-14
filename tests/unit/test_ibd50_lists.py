import pandas as pd
import pytest

from alpha_tech_tracker.research import ibd50_lists as ibd

NPORT_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<edgarSubmission xmlns="http://www.sec.gov/edgar/nport">
  <formData>
    <genInfo>
      <seriesName>CapForce IBD 50 ETF</seriesName>
      <repPdDate>2026-07-31</repPdDate>
    </genInfo>
    <invstOrSecs>
      <invstOrSec>
        <name>Micron Technology Inc</name>
        <cusip>595112103</cusip>
        <identifiers><ticker value="MU"/></identifiers>
        <pctVal>3.05</pctVal>
        <assetCat>EC</assetCat>
      </invstOrSec>
      <invstOrSec>
        <name>Brown-Forman Corp</name>
        <cusip>115637209</cusip>
        <identifiers><ticker value="bf/b"/></identifiers>
        <pctVal>1.0</pctVal>
        <assetCat>EC</assetCat>
      </invstOrSec>
      <invstOrSec>
        <name>First American Treasury Obligations Fund</name>
        <cusip>31846V328</cusip>
        <identifiers><ticker value="FXFXX"/></identifiers>
        <pctVal>0.16</pctVal>
        <assetCat>STIV</assetCat>
      </invstOrSec>
    </invstOrSecs>
  </formData>
</edgarSubmission>"""

ATOM = """<feed>
<entry><content><filing-date>2026-09-21</filing-date>
<filing-href>https://www.sec.gov/Archives/edgar/data/2104659/000089418926025340/0000894189-26-025340-index.htm</filing-href>
<filing-type>NPORT-P</filing-type></content></entry>
<entry><content><filing-date>2026-09-01</filing-date>
<filing-href>https://www.sec.gov/Archives/edgar/data/2104659/000000000026000001/x-index.htm</filing-href>
<filing-type>N-CSRS</filing-type></content></entry>
</feed>"""


def _lists():
    return pd.DataFrame({
        "report_date": ["2026-01-31", "2026-01-31", "2026-04-30"],
        "filed": ["2026-03-30", "2026-03-30", "2026-06-25"],
        "source": ["NPORT-P", "NPORT-P", "N-CSRS"],
        "ticker": ["MU", "ANAB", "SNDK"],
        "name": ["", "", ""], "cusip": ["", "", ""], "pct": [3.0, 4.0, float("nan")],
    })


class TestParseNport:
    def test_reads_series_name_and_report_date(self):
        series, report, _ = ibd.parse_nport(NPORT_XML)

        assert (series, report) == ("CapForce IBD 50 ETF", "2026-07-31")

    def test_keeps_stocks_and_drops_the_cash_fund(self):
        _, _, rows = ibd.parse_nport(NPORT_XML)

        assert [r["ticker"] for r in rows] == ["MU", "BF.B"]

    def test_reads_weight_and_cusip(self):
        _, _, rows = ibd.parse_nport(NPORT_XML)

        assert rows[0]["pct"] == pytest.approx(3.05)
        assert rows[0]["cusip"] == "595112103"


class TestParseFilingList:
    def test_returns_nport_folders_with_filing_dates(self):
        assert ibd.parse_filing_list(ATOM) == [
            ("https://www.sec.gov/Archives/edgar/data/2104659/000089418926025340", "2026-09-21")]


class TestIsIbd50:
    def test_accepts_the_ibd_50_fund(self):
        assert ibd.is_ibd50("Innovator IBD 50 ETF")

    def test_rejects_the_breakout_fund(self):
        assert not ibd.is_ibd50("CapForce IBD Breakout Opportunities ETF")


class TestListAsOf:
    def test_uses_the_latest_list_on_or_before_the_day(self):
        assert ibd.list_as_of("2026-03-15", lists=_lists()) == {"MU", "ANAB"}

    def test_switches_on_the_report_date(self):
        assert ibd.list_as_of("2026-04-30", lists=_lists()) == {"SNDK"}

    def test_empty_before_the_first_list(self):
        assert ibd.list_as_of("2025-12-31", lists=_lists()) == set()

    def test_empty_when_the_latest_list_is_too_old(self):
        assert ibd.list_as_of("2026-12-31", lists=_lists()) == set()


class TestHistory:
    def test_lists_report_dates_for_a_ticker(self):
        assert ibd.history("mu", lists=_lists()) == ["2026-01-31"]


class TestRefresh:
    def test_requires_a_user_agent(self, mocker, tmp_path):
        mocker.patch.dict("os.environ", {}, clear=True)

        with pytest.raises(SystemExit):
            ibd.refresh(path=str(tmp_path / "lists.csv"))

    def test_adds_only_new_ibd50_reports(self, mocker, tmp_path):
        path = tmp_path / "lists.csv"
        _lists().to_csv(path, index=False)
        mocker.patch.dict("os.environ", {"SEC_USER_AGENT": "test agent"})
        mocker.patch.object(ibd, "FILERS", [("0002104659", "NPORT-P CapForce")])
        responses = {"atom": mocker.Mock(text=ATOM), "xml": mocker.Mock(content=NPORT_XML)}
        mocker.patch.object(ibd, "_get", side_effect=lambda s, url: responses["xml" if url.endswith(".xml") else "atom"])

        out = ibd.refresh(path=str(path))

        assert sorted(out.report_date.unique()) == ["2026-01-31", "2026-04-30", "2026-07-31"]
        assert set(out.loc[out.report_date == "2026-07-31", "source"]) == {"NPORT-P CapForce"}
