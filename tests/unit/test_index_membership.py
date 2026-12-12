import io
import json

import pandas as pd

from alpha_tech_tracker.research import index_membership as im

SNAPSHOTS = pd.DataFrame({
    "date": ["2020-01-02", "2020-06-01", "2021-01-04"],
    "tickers": ["AAA,BBB", "AAA,CCC", "AAA,BBB,CCC"],
})


def _spans():
    return im.snapshots_to_spans(SNAPSHOTS, "SP500")


class TestSnapshotsToSpans:
    def test_continuous_member_has_one_open_span(self):
        aaa = _spans().query("ticker == 'AAA'")

        assert len(aaa) == 1
        assert aaa.iloc[0].start == pd.Timestamp("2020-01-02")
        assert pd.isna(aaa.iloc[0].end)

    def test_removed_then_readded_member_has_two_spans(self):
        bbb = _spans().query("ticker == 'BBB'")

        assert list(bbb.start) == [pd.Timestamp("2020-01-02"), pd.Timestamp("2021-01-04")]
        assert bbb.iloc[0].end == pd.Timestamp("2020-06-01")
        assert pd.isna(bbb.iloc[1].end)

    def test_spans_carry_the_index_name(self):
        assert set(im.snapshots_to_spans(SNAPSHOTS, "NDX100")["index"]) == {"NDX100"}


class TestMembersAsOf:
    def test_member_on_its_start_date(self):
        assert "CCC" in im.members_as_of("2020-06-01", spans=_spans())

    def test_not_member_on_its_end_date(self):
        assert "BBB" not in im.members_as_of("2020-06-01", spans=_spans())

    def test_member_the_day_before_its_end_date(self):
        assert "BBB" in im.members_as_of("2020-05-29", spans=_spans())

    def test_nothing_before_the_first_snapshot(self):
        assert im.members_as_of("2019-12-31", spans=_spans()) == set()

    def test_unions_the_requested_indexes(self):
        spans = pd.concat([_spans(), im.snapshots_to_spans(pd.DataFrame({"date": ["2020-01-02"], "tickers": ["NNN"]}), "NDX100")])

        assert im.members_as_of("2020-02-03", spans=spans) == {"AAA", "BBB", "NNN"}
        assert im.members_as_of("2020-02-03", ["NDX100"], spans=spans) == {"NNN"}


class TestWasMember:
    def test_true_inside_a_span(self):
        assert im.was_member("BBB", "2021-02-01", spans=_spans())

    def test_false_between_spans(self):
        assert not im.was_member("BBB", "2020-09-01", spans=_spans())


class TestHistory:
    def test_lists_every_span_of_the_ticker_in_order(self):
        assert list(im.history("BBB", spans=_spans()).start) == [pd.Timestamp("2020-01-02"), pd.Timestamp("2021-01-04")]


class TestSaveAndLoad:
    def test_round_trip_keeps_open_spans_open(self, tmp_path, mocker):
        mocker.patch.object(im, "DATA_DIR", str(tmp_path))
        mocker.patch.object(im, "SPANS_PATH", str(tmp_path / "spans.csv"))
        mocker.patch.object(im, "META_PATH", str(tmp_path / "meta.json"))

        im.save(_spans(), {"SP500": {"last_date": "2021-01-04"}})
        loaded = im.load(str(tmp_path / "spans.csv"))

        pd.testing.assert_frame_equal(loaded, _spans())
        assert json.load(open(tmp_path / "meta.json"))["SP500"]["last_date"] == "2021-01-04"


class TestRefresh:
    def test_downloads_each_source_and_records_its_date_range(self, mocker):
        body = SNAPSHOTS.to_csv(index=False).encode()
        urlopen = mocker.patch.object(im.urllib.request, "urlopen")
        urlopen.return_value.__enter__.return_value = io.BytesIO(body)
        save = mocker.patch.object(im, "save")

        spans = im.refresh({"SP500": "https://example.test/sp500.csv"})

        meta = save.call_args.args[1]
        assert meta["SP500"]["first_date"] == "2020-01-02"
        assert meta["SP500"]["last_date"] == "2021-01-04"
        assert set(spans.ticker) == {"AAA", "BBB", "CCC"}
