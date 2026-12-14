"""The history-file import (fuels-eia-history-file-0.1), on the committed SYNTHETIC workbook and synthetic books in
temporary folders. No network, no key, never the real data/ folder."""
import copy
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import re
import tempfile
import unittest
from pathlib import Path

from second_order import fuels_weekly_file, fuels_weekly_snapshots, fuels_weekly_sources
from second_order.fred import ImportRefused
import fuels_history_fakes
from fuels_history_fakes import HISTORY_LAST_MODIFIED, HISTORY_RETRIEVED, HISTORY_ROWS, synthetic_book

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "tests" / "fixtures" / "fuels-history" / "WDISTUS1w-synthetic.xls"
SOURCES, SOURCES_SHA = fuels_weekly_sources.load_weekly_sources()


def record_of(series_id: str) -> dict:
    return next(entry for entry in SOURCES["series"] if entry["series_id"] == series_id)


def fetched(data: bytes | None = None, last_modified: str | None = HISTORY_LAST_MODIFIED) -> dict:
    return {"data": FIXTURE.read_bytes() if data is None else data, "content_type": fuels_weekly_file.EXCEL_TYPE,
            "last_modified": last_modified}


def payload(book: dict | None = None, series_id: str = "WDISTUS1", expect=None, **options) -> dict:
    book = fuels_weekly_file.read_book(FIXTURE.read_bytes(), series_id) if book is None else book
    return fuels_weekly_file.history_payload(book, fetched(**options), record_of(series_id), SOURCES_SHA,
                                             HISTORY_RETRIEVED, expect)


def window_start() -> date:
    start = HISTORY_RETRIEVED.date() - timedelta(days=2192)
    return start + timedelta(days=(4 - start.weekday()) % 7)  # the first Friday on or after it


class ReadBook(unittest.TestCase):
    def test_the_synthetic_file_reads_as_the_synthetic_book(self):
        self.assertEqual(fuels_weekly_file.read_book(FIXTURE.read_bytes(), "WDISTUS1"),
                         fuels_history_fakes.synthetic_book())

    def test_bytes_that_are_not_a_workbook_are_refused(self):
        with self.assertRaises(ImportRefused) as raised:
            fuels_weekly_file.read_book(b"SYNTHETIC not a workbook", "WDISTUS1")
        self.assertEqual(str(raised.exception), "WDISTUS1's history file is not an Excel workbook that can be read")

    def test_the_dependency_is_pinned(self):
        lines = [line.strip() for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()]
        self.assertIn("xlrd==2.0.2", lines)
        self.assertFalse([line for line in lines if "xlwt" in line])


class HistoryPayload(unittest.TestCase):
    """Every check runs on the book before anything is kept; a refusal names the series and the rule, never a value."""

    def refused(self, book: dict, series_id: str = "WDISTUS1", expect=None) -> str:
        with self.assertRaises(ImportRefused) as raised:
            payload(book, series_id, expect)
        return str(raised.exception)

    def test_a_good_book_gives_a_one_series_payload(self):
        data = FIXTURE.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        made = payload()
        self.assertEqual(made["snapshot_version"], "fuels-weekly-snapshot-0.3")
        self.assertEqual(made["adapter_version"], "fuels-eia-history-file-0.1")
        self.assertEqual((made["provider"], made["series_requested"]), ("eia", ["WDISTUS1"]))
        self.assertEqual(made["source_file"], {
            "url": "https://www.eia.gov/dnav/pet/hist_xls/WDISTUS1w.xls", "content_type": "application/vnd.ms-excel",
            "bytes": len(data), "sha256": sha, "last_modified": "Wed, 02 Dec 2026 15:39:05 GMT",
            "release_date": "2026-12-02", "copy": f"weekly-files/{sha}.xls"})
        self.assertEqual(made["source_file"]["url"], fuels_weekly_snapshots.history_file_url("WDISTUS1"))
        self.assertEqual((made["retrieved_at"], made["retrieved_on"]), (HISTORY_RETRIEVED.isoformat(), "2026-12-03"))
        self.assertEqual(made["observation_end"], "2026-12-03")
        self.assertEqual(made["sources_sha256"], SOURCES_SHA)
        self.assertEqual(set(made["semantics"]),
                         {"week_ending", "eia_publication_date", "retrieved_at", "last_modified", "history"})
        self.assertEqual(set(made["series"]), {"WDISTUS1"})
        entry = made["series"]["WDISTUS1"]
        self.assertEqual((entry["state"], entry["problem"], entry["release"], entry["release_dates"]),
                         ("stored", None, None, []))
        self.assertEqual(entry["terms"], record_of("WDISTUS1"))
        self.assertEqual(entry["responses_sha256"], [sha])
        self.assertEqual(set(entry["metadata"]), {"source", "series", "title", "description", "units", "frequency",
                                                  "latest_data_for", "file_source"})
        self.assertEqual((entry["metadata"]["source"], entry["metadata"]["series"], entry["metadata"]["frequency"]),
                         ("history_file", "WDISTUS1", "weekly"))
        self.assertEqual(entry["metadata"]["title"], fuels_history_fakes.TITLE)
        self.assertEqual(entry["metadata"]["latest_data_for"], "2026-11-27")
        self.assertTrue(entry["metadata"]["file_source"].startswith("SYNTHETIC"))
        observations = entry["observations"]
        self.assertEqual(observations[0][0], window_start().isoformat())
        self.assertEqual(observations[-1], ["2026-11-27", str(HISTORY_ROWS[-1][1])])
        self.assertIn(["2023-06-02", None], observations)
        held = dict(HISTORY_ROWS)
        self.assertTrue(all(value == (None if held[date.fromisoformat(week)] is None
                                      else str(held[date.fromisoformat(week)])) for week, value in observations))

    def test_whole_numbers_are_kept_as_integer_text(self):
        values = [value for _, value in payload()["series"]["WDISTUS1"]["observations"] if value is not None]
        self.assertTrue(all(re.fullmatch(r"[0-9]+", value) for value in values))
        rows = HISTORY_ROWS[:-1] + [(HISTORY_ROWS[-1][0], 1234.5)]
        self.assertEqual(payload(synthetic_book(rows=rows))["series"]["WDISTUS1"]["observations"][-1],
                         ["2026-11-27", "1234.5"])

    def test_without_last_modified_or_release_date_both_are_null(self):
        made = payload(synthetic_book(release=None), last_modified=None)
        self.assertEqual((made["source_file"]["last_modified"], made["source_file"]["release_date"]), (None, None))

    def test_whitespace_runs_in_the_title_are_one_space(self):
        title = "Weekly   U.S. Ending Stocks of Distillate Fuel Oil   (Thousand Barrels)"
        self.assertEqual(payload(synthetic_book(title=title))["series"]["WDISTUS1"]["metadata"]["title"], title)

    def test_each_failed_check_is_refused(self):
        def changed(edit) -> dict:
            book = copy.deepcopy(synthetic_book())
            edit(book["sheets"])
            return book

        def cell(sheet: str, row: int, column: int, value):
            return lambda sheets: sheets[sheet][row].__setitem__(column, value)

        last = len(HISTORY_ROWS) + 2  # the index of the last data row in Data 1 (three header rows first)
        gasoline = "Weekly U.S. Ending Stocks of Total Gasoline (Thousand Barrels)"
        early = [(week, value) for week, value in HISTORY_ROWS if week < date(2020, 11, 1)]
        cases = {
            "a missing sheet": (changed(lambda sheets: sheets.pop("Contents")),
                                "WDISTUS1's history file does not have EIA's sheets Contents and Data 1"),
            "three columns": (changed(lambda sheets: [row.append(("empty", None)) for row in sheets["Data 1"]]),
                              "WDISTUS1's history file does not have two columns in Data 1"),
            "another series key": (changed(cell("Data 1", 1, 1, ("text", "WGTSTUS1"))),
                                   "the history file names its series 'WGTSTUS1', not WDISTUS1"),
            "a padded series key": (changed(cell("Data 1", 1, 1, ("text", " WDISTUS1"))),
                                    "the history file names its series ' WDISTUS1', not WDISTUS1"),
            "another title": (synthetic_book(title=gasoline),
                              f"the history file describes WDISTUS1 as {gasoline!r}; the record says "
                              "'Weekly U.S. Ending Stocks of Distillate Fuel Oil (Thousand Barrels)'"),
            "other units": (synthetic_book(title="Weekly U.S. Ending Stocks of Distillate Fuel Oil (Thousand Barrels "
                                                 "per Day)"),
                            "the history file gives WDISTUS1 in 'Thousand Barrels per Day'; the record's units are "
                            "'MBBL'"),
            "a Thursday": (changed(cell("Data 1", last, 0, ("date", datetime(2026, 11, 26)))),
                           "the history file has a week for WDISTUS1 that does not end on a Friday"),
            "a repeated week": (changed(lambda sheets: sheets["Data 1"].append(list(sheets["Data 1"][-1]))),
                                "the history file's weeks for WDISTUS1 do not strictly increase"),
            "a text value": (changed(cell("Data 1", last, 1, ("text", "NA"))),
                             f"the history file's row {last + 1} for WDISTUS1 is not a week's date and a value"),
            "a date with a time": (changed(cell("Data 1", last, 0, ("date", datetime(2026, 11, 27, 12)))),
                                   f"the history file's row {last + 1} for WDISTUS1 is not a week's date and a value"),
            "a latest week given as a date cell": (changed(cell("Contents", 6, 5, ("date", datetime(2026, 11, 27)))),
                                                   "the history file's stated latest week for WDISTUS1 is not its "
                                                   "last row"),
            "another latest week": (synthetic_book(latest="11/20/2026"),
                                    "the history file's stated latest week for WDISTUS1 is not its last row"),
            "a release date that is not a day": (synthetic_book(release="soon"),
                                                 "the history file's release date for WDISTUS1 is not a date"),
            "a week after the retrieval": (synthetic_book(rows=HISTORY_ROWS + [(date(2026, 12, 4), 5)]),
                                           "the history file has a week for WDISTUS1 after the retrieval date"),
            "no week in the window": (synthetic_book(rows=early),
                                      "the history file holds no week of WDISTUS1 in the window"),
        }
        for name, (book, message) in cases.items():
            with self.subTest(name):
                self.assertEqual(self.refused(book), message)

    def test_units_with_no_words_here_are_refused(self):
        book = synthetic_book("WPULEUS3", title="Weekly U.S. Percent Utilization of Refinery Operable Capacity")
        self.assertEqual(self.refused(book, "WPULEUS3"), "the units of WPULEUS3 cannot be checked in its history file")

    def test_a_series_in_thousand_barrels_per_day_is_read(self):
        record = record_of("WGIRIUS2")
        book = synthetic_book("WGIRIUS2", title="Weekly " + record["eia_description"])
        self.assertEqual(payload(book, "WGIRIUS2")["series_requested"], ["WGIRIUS2"])

    def test_expect(self):
        last_week, last_value = HISTORY_ROWS[-1]
        self.assertEqual(payload(expect=(last_week, str(last_value)))["series_requested"], ["WDISTUS1"])
        sentence = "the history file does not hold the expected value for WDISTUS1 in the week ending {}"
        for name, expect in {"another value": (last_week, str(last_value + 1)),
                             "a week it does not hold": (date(2026, 11, 26), str(last_value)),
                             "the null week": (fuels_history_fakes.NULL_WEEK, "0")}.items():
            with self.subTest(name):
                message = self.refused(synthetic_book(), expect=expect)
                self.assertEqual(message, sentence.format(expect[0].isoformat()))
                self.assertNotIn(str(last_value), message)

    def test_store_writes_the_copy_then_the_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            weekly, data = Path(tmp) / "weekly", FIXTURE.read_bytes()
            made = payload()
            snapshot_id, created = fuels_weekly_file.store(weekly, data, made)
            sha = hashlib.sha256(data).hexdigest()
            self.assertTrue(created)
            self.assertEqual(fuels_weekly_snapshots.files_folder(weekly), Path(tmp) / "weekly-files")
            self.assertEqual((Path(tmp) / "weekly-files" / f"{sha}.xls").read_bytes(), data)
            self.assertEqual(json.loads((weekly / f"{snapshot_id}.json").read_bytes())["source_file"]["sha256"], sha)
            self.assertEqual(fuels_weekly_file.store(weekly, data, made), (snapshot_id, False))
            self.assertEqual(sorted(path.name for path in (Path(tmp) / "weekly-files").iterdir()), [f"{sha}.xls"])


class Import(unittest.TestCase):
    """The one request and the whole import, against httpx.MockTransport serving the SYNTHETIC workbook."""
    URL = "https://www.eia.gov/dnav/pet/hist_xls/WDISTUS1w.xls"

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.weekly = Path(self._tmp.name) / "weekly"
        self.files = Path(self._tmp.name) / "weekly-files"
        self.requests, self.now = [], {"at": HISTORY_RETRIEVED - timedelta(hours=1)}

    def client(self, status=200, body=None, headers=None, raises=None):
        import httpx

        def handler(request):
            self.requests.append(request)
            if raises is not None:
                raise raises
            self.now["at"] = HISTORY_RETRIEVED  # the clock moves on while the reply arrives
            sent = {"Content-Type": fuels_weekly_file.EXCEL_TYPE, "Last-Modified": HISTORY_LAST_MODIFIED}
            return httpx.Response(status, headers=sent if headers is None else headers,
                                  content=FIXTURE.read_bytes() if body is None else body)
        return httpx.Client(transport=httpx.MockTransport(handler))

    def run_import(self, client, expect=None) -> dict:
        return fuels_weekly_file.import_history_file(self.weekly, fuels_weekly_sources.CONTENT_DIR, "WDISTUS1", client,
                                                     lambda: self.now["at"], expect)

    def test_the_one_request_goes_to_the_official_address_without_a_key(self):
        self.run_import(self.client())
        self.assertEqual(len(self.requests), 1)
        request = self.requests[0]
        self.assertEqual((request.method, str(request.url)), ("GET", self.URL))
        self.assertEqual(request.url.query, b"")

    def test_import_writes_the_copy_and_the_snapshot(self):
        report = self.run_import(self.client())
        data = FIXTURE.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        self.assertEqual(report["source_file"], {"url": self.URL, "content_type": fuels_weekly_file.EXCEL_TYPE,
                                                 "bytes": len(data), "sha256": sha,
                                                 "last_modified": HISTORY_LAST_MODIFIED,
                                                 "release_date": "2026-12-02", "copy": f"weekly-files/{sha}.xls"})
        self.assertEqual((report["retrieved_at"], report["retrieved_on"]),
                         (HISTORY_RETRIEVED.isoformat(), "2026-12-03"))
        self.assertEqual(report["series_requested"], ["WDISTUS1"])
        self.assertEqual(report["series"]["WDISTUS1"]["state"], "stored")
        self.assertEqual(report["series"]["WDISTUS1"]["last_week"], "2026-11-27")
        self.assertEqual(hashlib.sha256((self.files / f"{sha}.xls").read_bytes()).hexdigest(), sha)
        loaded = fuels_weekly_snapshots.load_weekly(self.weekly)
        self.assertEqual(loaded["state"], "verified", loaded["problem"])
        self.assertEqual([s["snapshot_id"] for s in loaded["snapshots"]], [report["snapshot_id"]])
        values = {str(value) for _, value in HISTORY_ROWS if value is not None}
        self.assertFalse(values & set(re.findall(r"[0-9]+", json.dumps(report))))  # no value in the report

    def test_refusals_write_nothing(self):
        import httpx
        sentence = "EIA's history file for WDISTUS1 "
        last_week, last_value = HISTORY_ROWS[-1]
        cases = {
            "HTTP 503": ({"status": 503}, None, sentence + "answered HTTP 503"),
            "HTTP 404": ({"status": 404}, None, sentence + "answered HTTP 404"),
            "a redirect": ({"status": 302, "headers": {"Location": "https://example.invalid/WDISTUS1w.xls"}}, None,
                           sentence + "answered HTTP 302"),
            "an HTML page": ({"headers": {"Content-Type": "text/html"}}, None,
                             sentence + "is not an Excel file (Content-Type 'text/html')"),
            "a long Last-Modified": ({"headers": {"Content-Type": fuels_weekly_file.EXCEL_TYPE,
                                                  "Last-Modified": "x" * 101}}, None,
                                     sentence + "sent a Last-Modified header longer than 100 characters"),
            "no connection": ({"raises": httpx.ConnectError("SYNTHETIC")}, None,
                              sentence + "could not be fetched (ConnectError)"),
            "not a workbook": ({"body": b"SYNTHETIC not a workbook"}, None,
                               "WDISTUS1's history file is not an Excel workbook that can be read"),
            "another expected value": ({}, (last_week, str(last_value + 1)),
                                       "the history file does not hold the expected value for WDISTUS1 in the week "
                                       "ending 2026-11-27"),
        }
        for name, (options, expect, message) in cases.items():
            with self.subTest(name):
                with self.assertRaises(ImportRefused) as raised:
                    self.run_import(self.client(**options), expect)
                self.assertEqual(str(raised.exception), message)
                self.assertFalse(self.weekly.exists())
                self.assertFalse(self.files.exists())

    def test_a_body_larger_than_the_cap_is_refused(self):
        from unittest import mock
        with mock.patch.object(fuels_weekly_file, "MAX_BYTES", 1000):
            with self.assertRaises(ImportRefused) as raised:
                self.run_import(self.client())
        self.assertEqual(str(raised.exception), "EIA's history file for WDISTUS1 is larger than 1,000 bytes")
        self.assertFalse(self.weekly.exists() or self.files.exists())

    def test_importing_the_same_file_twice_shares_the_copy(self):
        first = self.run_import(self.client())
        self.now["at"] = HISTORY_RETRIEVED + timedelta(hours=2)
        second = fuels_weekly_file.import_history_file(self.weekly, fuels_weekly_sources.CONTENT_DIR, "WDISTUS1",
                                                       self.client(headers={"Content-Type": "application/vnd.ms-excel",
                                                                            "Last-Modified": HISTORY_LAST_MODIFIED}),
                                                       lambda: HISTORY_RETRIEVED + timedelta(hours=2))
        self.assertNotEqual(first["snapshot_id"], second["snapshot_id"])
        self.assertEqual(len(list(self.weekly.iterdir())), 2)
        self.assertEqual(len(list(self.files.iterdir())), 1)

    def test_a_missing_last_modified_is_stored_null(self):
        for name, headers in {"absent": {"Content-Type": fuels_weekly_file.EXCEL_TYPE},
                              "empty": {"Content-Type": fuels_weekly_file.EXCEL_TYPE, "Last-Modified": ""}}.items():
            with self.subTest(name):
                self.assertIsNone(self.run_import(self.client(headers=headers))["source_file"]["last_modified"])

    def test_a_series_the_record_does_not_list_is_refused_before_any_request(self):
        with self.assertRaises(ImportRefused) as raised:
            fuels_weekly_file.import_history_file(self.weekly, fuels_weekly_sources.CONTENT_DIR, "WXXXXX",
                                                  self.client(), lambda: HISTORY_RETRIEVED)
        self.assertEqual(str(raised.exception), "WXXXXX is not a weekly series of the record")
        self.assertEqual(self.requests, [])


if __name__ == "__main__":
    unittest.main()
