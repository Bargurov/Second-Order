"""Bank of Israel representative-rate retrieval records (boi_fx), on SYNTHETIC answers only: no request leaves the
machine (every test injects a fake fetch, or gives real_fetch an httpx MockTransport) and no test reads or writes the
default folder data/boi.

Covers the record and the body one retrieval writes; versions derived on read (an identical answer, a value written with
another trailing zero, a changed rate); CSV as servers send it (a BOM, CRLF, quoted fields holding commas, extra or
reordered columns) read by column name; a wholly blank line skipped, and nothing else relaxed; two records frozen as the
module wrote them before that (tests/fixtures/boi-fx-0.1) replaying as written; failed retrievals with their fixed
details that keep every version (an HTML page with HTTP 200, another series' row, a status other than YP, a day later
than the retrieval, no rate, HTTP and network errors, an answer over 1 MB, columns not as documented); where each held
day stands against the newest ok answer; records or bodies changed after writing; the scope and the unresolved
permission on every view; one refresh per folder and one series per folder; reads that write nothing; and the one GET
real_fetch sends.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import unittest

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from boi_fakes import CSV_TYPE, HEADER, Network, answer, clock, rate, weekdays  # noqa: E402
from second_order import attempt_locks, boi_fx  # noqa: E402
from second_order.boi_fx import MAX_BODY, BoiRefused, refresh, request_url, view  # noqa: E402
from second_order.cbs_cpi import Answer  # noqa: E402

USD, EUR = "RER_USD_ILS", "RER_EUR_ILS"
OCT30 = ("2026-10-30T14:00:05+00:00", "2026-10-30T14:00:07+00:00")
NOV02 = ("2026-11-02T14:00:05+00:00", "2026-11-02T14:00:07+00:00")
NOV03 = ("2026-11-03T14:00:05+00:00", "2026-11-03T14:00:07+00:00")
URL30 = ("https://edge.boi.gov.il/FusionEdgeServer/sdmx/v2/data/dataflow/BOI.STATISTICS/EXR/1.0/RER_USD_ILS"
         "?format=csv&labels=both&locale=en&lastNObservations=30")
NOT_CSV = "The answer is not CSV with the documented columns: "
NO_RATE = "The answer holds no rate."
UNREADABLE = ("A Bank of Israel retrieval record or its answer's bytes do not verify, so no rate is read from the "
              "records.")
PERMISSION = ("The Bank of Israel's terms require its prior written consent to copy or publish its content. Consent "
              "has not been sought or given. These rates are stored and shown for the owner's personal research use "
              "only, by the owner's decision; this is not the Bank of Israel's authorization.")
NOT_AUTHORIZATION = "this is not the Bank of Israel's authorization"


def to_friday(friday: str = "3.9150", series: str = USD, **options) -> bytes:
    """Wednesday 28 to Friday 30 October 2026 (SYNTHETIC rates), with Friday's value given."""
    return answer(rate("2026-10-28", "3.9120", series), rate("2026-10-29", "3.9135", series),
                  rate("2026-10-30", friday, series), **options)


def of_days(days: list[str], series: str = USD) -> bytes:
    """One SYNTHETIC rate for each day, made from its month and date (28 October gives 3.91028), so a day keeps its
    value from answer to answer."""
    return answer(*(rate(day, f"3.9{day[5:7]}{day[8:10]}", series) for day in days))


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def files(base: Path) -> list[str]:
    return sorted(path.relative_to(base).as_posix() for path in base.rglob("*") if path.is_file())


def snapshot(base: Path) -> dict:
    return {path.relative_to(base).as_posix(): (path.read_bytes() if path.is_file() else None)
            for path in base.rglob("*")}


def record(folder: Path, number: int) -> dict:
    return json.loads((folder / "retrievals" / f"{number:06d}.json").read_bytes())


def found(shown: dict, day: str) -> dict:
    """One held day of a view: its observation (period, versions, latest)."""
    [observation] = [item for item in shown["observations"] if item["period"] == day]
    return observation


def unreadable() -> dict:
    return {"view_version": "boi-fx-view-0.1", "state": "unreadable", "problem": UNREADABLE, "last_attempt": None,
            "last_success": None, "observations": [], "scope": "personal_research_use", "permission": PERMISSION}


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "fx"
        self.folder = boi_fx.series_folder(self.root, USD)

    def refresh(self, reply, moments, folder: Path | None = None, series: str = USD, last: int = 30) -> dict:
        return refresh(folder or self.folder, Network(reply), clock(*moments), last, series=series)

    def test_a_retrieval_writes_one_record_and_its_body(self):
        body = to_friday()
        network = Network(body)
        result = refresh(self.folder, network, clock(*OCT30), series=USD)
        counts = {"new": 3, "unchanged": 0, "changed": 0}
        self.assertEqual(result, {"retrieval": 1, "outcome": "ok", "detail": None, "counts": counts})
        self.assertEqual(network.requests, [URL30])
        self.assertEqual(request_url(USD, 30), URL30)
        self.assertEqual(self.folder, self.root / "RER_USD_ILS")
        self.assertEqual(files(self.root), ["RER_USD_ILS/locks/boi-refresh.lock", "RER_USD_ILS/retrievals/000001.body",
                                            "RER_USD_ILS/retrievals/000001.json"])
        self.assertEqual((self.folder / "retrievals" / "000001.body").read_bytes(), body)
        self.assertEqual(record(self.folder, 1), {
            "retrieval_version": "boi-fx-retrieval-0.1", "number": 1, "series": "RER_USD_ILS", "request_url": URL30,
            "started_at": OCT30[0], "finished_at": OCT30[1], "outcome": "ok", "http_status": 200,
            "content_type": "text/csv;charset=UTF-8", "detail": None, "body_sha256": sha(body),
            "body_bytes": len(body),
            "records": [{"day": "2026-10-28", "value": "3.9120", "release_status": "YP"},
                        {"day": "2026-10-29", "value": "3.9135", "release_status": "YP"},
                        {"day": "2026-10-30", "value": "3.9150", "release_status": "YP"}]})
        for name in ("000001.json", "000001.body"):
            self.assertFalse(os.stat(self.folder / "retrievals" / name).st_mode & stat.S_IWRITE, name)

        shown = view(self.folder)
        attempt = {"retrieval": 1, "started_at": OCT30[0], "finished_at": OCT30[1], "outcome": "ok", "detail": None,
                   "counts": counts}

        def held(day: str, value: str) -> dict:
            return {"period": day, "latest": "held", "versions": [{
                "version": 1, "value": value, "release_status": "YP", "retrieved_at": OCT30[1], "retrieval": 1,
                "request_url": URL30, "body_sha256": sha(body), "last_held_at": OCT30[1]}]}

        self.assertEqual(list(shown), ["view_version", "state", "problem", "last_attempt", "last_success",
                                       "observations", "scope", "permission"])
        self.assertEqual(shown, {
            "view_version": "boi-fx-view-0.1", "state": "ok", "problem": None, "last_attempt": attempt,
            "last_success": attempt,
            "observations": [held("2026-10-28", "3.9120"), held("2026-10-29", "3.9135"),
                             held("2026-10-30", "3.9150")],
            "scope": "personal_research_use", "permission": PERMISSION})

    def test_an_identical_retrieval_adds_no_version(self):
        self.refresh(to_friday(), OCT30)
        result = self.refresh(to_friday(), NOV02)
        counts = {"new": 0, "unchanged": 3, "changed": 0}
        self.assertEqual(result, {"retrieval": 2, "outcome": "ok", "detail": None, "counts": counts})
        shown = view(self.folder)
        self.assertEqual(shown["state"], "ok")
        self.assertEqual(len(shown["observations"]), 3)
        for item in shown["observations"]:
            [version] = item["versions"]
            self.assertEqual((version["version"], version["retrieval"], version["retrieved_at"],
                              version["last_held_at"], item["latest"]), (1, 1, OCT30[1], NOV02[1], "held"))
        self.assertEqual(shown["last_attempt"], {"retrieval": 2, "started_at": NOV02[0], "finished_at": NOV02[1],
                                                 "outcome": "ok", "detail": None, "counts": counts})
        # The same rate written with another trailing zero is the same rate: no version, the first text kept.
        self.assertEqual(self.refresh(to_friday("3.915"), NOV03)["counts"], counts)
        [version] = found(view(self.folder), "2026-10-30")["versions"]
        self.assertEqual((version["version"], version["value"], version["last_held_at"]), (1, "3.9150", NOV03[1]))

    def test_a_changed_rate_is_version_two_beside_version_one(self):
        self.refresh(to_friday("3.9150"), OCT30)
        first = snapshot(self.folder / "retrievals")
        result = self.refresh(to_friday("3.9162"), NOV02)
        self.assertEqual(result["counts"], {"new": 0, "unchanged": 2, "changed": 1})
        friday = found(view(self.folder), "2026-10-30")
        one, two = friday["versions"]
        self.assertEqual((one["version"], one["value"], one["retrieval"], one["retrieved_at"], one["last_held_at"]),
                         (1, "3.9150", 1, OCT30[1], OCT30[1]))
        self.assertEqual((two["version"], two["value"], two["retrieval"], two["retrieved_at"], two["last_held_at"]),
                         (2, "3.9162", 2, NOV02[1], NOV02[1]))
        self.assertEqual(friday["latest"], "held")
        after = snapshot(self.folder / "retrievals")
        self.assertEqual({name: after[name] for name in first}, first)
        [thursday] = found(view(self.folder), "2026-10-29")["versions"]
        self.assertEqual(thursday["last_held_at"], NOV02[1])

    def test_real_world_csv_forms_parse_by_column_name(self):
        recorded = ("SERIES_CODE", "Series name", "FREQ", "Frequency", "BASE_CURRENCY", "COUNTER_CURRENCY",
                    "UNIT_MEASURE", "Unit of Measure", "DATA_TYPE", "DATA_SOURCE", "Data source", "TIME_COLLECT",
                    "Time period collection", "CONF_STATUS", "Confidentiality status", "PUB_WEBSITE",
                    "Published on the website", "UNIT_MULT", "Unit multiplier", "COMMENTS", "TIME_PERIOD",
                    "OBS_VALUE", "RELEASE_STATUS", "RELEASE STATUS")
        rows = [{"day": "2026-10-28", "value": "3.9120", "release_status": "YP"},
                {"day": "2026-10-29", "value": "3.9135", "release_status": "YP"},
                {"day": "2026-10-30", "value": "3.9150", "release_status": "YP"}]
        forms = {
            "the recorded order": to_friday(header=recorded),
            "reordered columns": to_friday(),
            "a UTF-8 BOM": to_friday(bom=True),
            "CRLF line ends": to_friday(crlf=True),
            "quoted fields holding commas": to_friday(quoted=True),
            "a BOM, CRLF and quoted fields": to_friday(bom=True, crlf=True, quoted=True),
            "extra columns": to_friday(header=HEADER[:6] + ("SYNTHETIC_EXTRA",) + HEADER[6:] + ("OBS_COMMENT",)),
            "the four read columns only": to_friday(header=("OBS_VALUE", "RELEASE_STATUS", "TIME_PERIOD",
                                                            "SERIES_CODE")),
        }
        self.assertNotEqual(HEADER, recorded)
        self.assertTrue(forms["a UTF-8 BOM"].startswith(b"\xef\xbb\xbfTIME_PERIOD,"))
        self.assertIn(b"\r\n", forms["CRLF line ends"])
        self.assertIn(b'"SYNTHETIC representative rate, US dollar/New Israeli shekel"',
                      forms["quoted fields holding commas"])
        self.assertIn(b'"2026-10-30","SYNTHETIC', forms["quoted fields holding commas"])
        for index, (name, body) in enumerate(forms.items()):
            with self.subTest(name):
                self.assertEqual(boi_fx.parse(body, USD, "2026-10-30"), rows)
                folder = self.root / f"case-{index}" / USD
                self.assertEqual(self.refresh(body, OCT30, folder)["outcome"], "ok")
                shown = view(folder)  # the stored body is parsed again when read
                self.assertEqual((shown["state"], [item["versions"][0]["value"] for item in shown["observations"]]),
                                 ("ok", ["3.9120", "3.9135", "3.9150"]))

    def test_an_html_page_with_status_200_is_a_failed_retrieval(self):
        page = (b'<!DOCTYPE html>\n<html lang="en"><head><title>SYNTHETIC check</title></head>\n'
                b"<body><p>SYNTHETIC: please confirm you are a person, then reload.</p></body></html>\n")
        self.refresh(to_friday(), OCT30)
        before = view(self.folder)
        result = self.refresh(Answer(200, "text/html; charset=utf-8", page), NOV02)
        detail = NOT_CSV + "header: no SERIES_CODE."
        self.assertEqual(result, {"retrieval": 2, "outcome": "failed", "detail": detail, "counts": None})
        written = record(self.folder, 2)
        self.assertEqual((written["outcome"], written["http_status"], written["content_type"], written["detail"],
                          written["records"], written["body_sha256"]),
                         ("failed", 200, "text/html; charset=utf-8", detail, [], sha(page)))
        self.assertEqual((self.folder / "retrievals" / "000002.body").read_bytes(), page)
        shown = view(self.folder)
        self.assertEqual((shown["state"], shown["problem"], shown["last_attempt"]["detail"]), ("failed", None, detail))
        self.assertEqual(shown["last_success"], before["last_success"])
        self.assertEqual(shown["observations"], before["observations"])

    def test_a_row_of_another_series_or_a_status_other_than_YP_fails(self):
        cases = [
            ("a row of RER_EUR_ILS", USD, answer(rate("2026-10-29", "3.9135"), rate("2026-10-30", "4.4410", EUR)),
             "row 3, SERIES_CODE: not RER_USD_ILS."),
            ("RER_USD_ILS rows in the euro folder", EUR, to_friday(), "row 2, SERIES_CODE: not RER_EUR_ILS."),
            ("release status PR", USD, answer(rate("2026-10-30", "3.9150", status="PR")),
             "row 2, RELEASE_STATUS: not YP."),
            ("an empty release status", USD, answer(rate("2026-10-29", "3.9135"), rate("2026-10-30", "3.9150",
                                                                                         status="")),
             "row 3, RELEASE_STATUS: not YP."),
        ]
        for index, (name, series, reply, place) in enumerate(cases):
            with self.subTest(name):
                folder = self.root / f"case-{index}" / series
                self.refresh(to_friday(series=series), OCT30, folder, series)
                before = view(folder)
                result = self.refresh(reply, NOV02, folder, series)
                self.assertEqual(result, {"retrieval": 2, "outcome": "failed", "detail": NOT_CSV + place,
                                          "counts": None})
                self.assertEqual(record(folder, 2)["records"], [])
                shown = view(folder)
                self.assertEqual((shown["state"], shown["observations"], shown["last_success"]),
                                 ("failed", before["observations"], before["last_success"]))

    def test_a_day_later_than_the_retrieval_fails(self):
        later = answer(rate("2026-10-29", "3.9135"), rate("2026-10-30", "3.9150"), rate("2026-11-02", "3.9170"))
        result = self.refresh(later, OCT30)
        detail = NOT_CSV + "row 4, TIME_PERIOD: a day later than the retrieval."
        self.assertEqual(result, {"retrieval": 1, "outcome": "failed", "detail": detail, "counts": None})
        shown = view(self.folder)
        self.assertEqual((shown["state"], shown["last_success"], shown["observations"]), ("failed", None, []))
        # The retrieval's day is its UTC day: 23:30 UTC on Sunday 1 November is Monday in Israel, and still too early.
        late_sunday = ("2026-11-01T23:30:00+00:00", "2026-11-01T23:30:02+00:00")
        self.assertEqual(self.refresh(later, late_sunday)["detail"], detail)
        self.assertEqual(self.refresh(later, NOV02)["outcome"], "ok")  # the day itself is no later than the retrieval

    def test_an_answer_with_no_rate_fails_and_keeps_the_last_success(self):
        header_only = answer()
        self.assertEqual(self.refresh(header_only, OCT30, self.root / "first" / USD),
                         {"retrieval": 1, "outcome": "failed", "detail": NO_RATE, "counts": None})
        self.assertEqual(view(self.root / "first" / USD)["last_success"], None)

        self.refresh(to_friday(), OCT30)
        before = view(self.folder)
        result = self.refresh(header_only, NOV02)
        self.assertEqual(result, {"retrieval": 2, "outcome": "failed", "detail": NO_RATE, "counts": None})
        shown = view(self.folder)
        self.assertEqual((shown["state"], shown["problem"]), ("failed", None))
        self.assertEqual(shown["observations"], before["observations"])
        self.assertEqual(shown["last_success"], before["last_success"])
        self.assertEqual(shown["last_success"]["finished_at"], OCT30[1])

    def test_a_wholly_blank_line_is_skipped_and_changes_no_row(self):
        clean = to_friday(crlf=True)
        header, monday, tuesday, wednesday, end = clean.split(b"\r\n")
        self.assertEqual(end, b"")
        rows = boi_fx.parse(clean, USD, "2026-10-30")
        self.assertEqual([row["day"] for row in rows], ["2026-10-28", "2026-10-29", "2026-10-30"])
        forms = {
            "a blank line before the header": b"\r\n" + clean,
            "a blank line between rows": b"\r\n".join([header, monday, b"", tuesday, wednesday, b""]),
            "a blank line at the end": clean + b"\r\n",
            "blank lines before, between and at the end": b"\r\n".join([b"", header, monday, b"", tuesday, b"",
                                                                             wednesday, b"", b""]),
            "several blank lines in a row": b"\r\n".join([header, monday, b"", b"", tuesday, wednesday, b"", b"", b""]),
            "LF blank lines": b"\n" + to_friday() + b"\n\n",
            "a BOM, then a blank line before the header": b"\xef\xbb\xbf\r\n" + clean,
        }
        self.assertTrue(forms["a blank line at the end"].endswith(wednesday + b"\r\n\r\n"))
        for index, (name, body) in enumerate(forms.items()):
            with self.subTest(name):
                self.assertEqual(boi_fx.parse(body, USD, "2026-10-30"), rows)
                folder = self.root / f"case-{index}" / USD
                result = self.refresh(body, OCT30, folder)
                self.assertEqual(result, {"retrieval": 1, "outcome": "ok", "detail": None,
                                          "counts": {"new": 3, "unchanged": 0, "changed": 0}})
                self.assertEqual(record(folder, 1)["records"], rows)
                shown = view(folder)  # the stored body is parsed again when read
                self.assertEqual((shown["state"], [(item["period"], item["versions"][0]["value"])
                                                   for item in shown["observations"]]),
                                 ("ok", [(row["day"], row["value"]) for row in rows]))

    def test_only_a_wholly_blank_line_is_skipped_and_rows_keep_their_numbers(self):
        clean = to_friday(crlf=True)
        header, monday, tuesday, wednesday, _ = clean.split(b"\r\n")
        short = b"RER_USD_ILS,2026-10-30"
        cases = [
            ("a line holding one space between rows", b"\r\n".join([header, monday, b" ", tuesday, wednesday, b""]),
             NOT_CSV + "row 3: not as many fields as the header."),
            ("a line holding one space at the end", clean + b" \r\n",
             NOT_CSV + "row 5: not as many fields as the header."),
            ("a line holding one space before the header", b" \r\n" + clean, NOT_CSV + "header: no SERIES_CODE."),
            ("a line holding an empty quoted field", b"\r\n".join([header, monday, b'""', tuesday, b""]),
             NOT_CSV + "row 3: not as many fields as the header."),
            ("a short row after a blank line", clean + b"\r\n" + short + b"\r\n",
             NOT_CSV + "row 6: not as many fields as the header."),
            ("a short row after a blank line before the header", b"\r\n" + clean + short + b"\r\n",
             NOT_CSV + "row 6: not as many fields as the header."),
            ("a header followed only by blank lines", answer(crlf=True) + b"\r\n\r\n", NO_RATE),
            ("only blank lines", b"\r\n\r\n\r\n", NOT_CSV + "answer: no header row."),
            ("a day given twice across a blank line", b"\r\n".join([header, wednesday, b"", wednesday, b""]),
             NOT_CSV + "row 4, TIME_PERIOD: a day given twice."),
        ]
        for index, (name, reply, detail) in enumerate(cases):
            with self.subTest(name):
                folder = self.root / f"case-{index}" / USD
                self.refresh(to_friday(), OCT30, folder)
                before = view(folder)
                result = self.refresh(reply, NOV02, folder)
                self.assertEqual(result, {"retrieval": 2, "outcome": "failed", "detail": detail, "counts": None})
                self.assertEqual(record(folder, 2)["records"], [])
                shown = view(folder)
                self.assertEqual((shown["state"], shown["problem"], shown["last_attempt"]["detail"]),
                                 ("failed", None, detail))
                self.assertEqual((shown["observations"], shown["last_success"]),
                                 (before["observations"], before["last_success"]))

    def test_a_shorter_later_answer_marks_days_outside_it_not_missing(self):
        ten = weekdays("2026-10-19", "2026-10-30")
        self.assertEqual(len(ten), 10)
        self.refresh(of_days(ten), OCT30, last=10)
        result = self.refresh(of_days(["2026-10-29", "2026-10-30", "2026-11-02"]), NOV02, last=3)
        self.assertEqual(result["counts"], {"new": 1, "unchanged": 2, "changed": 0})
        shown = view(self.folder)
        self.assertEqual([(item["period"], item["latest"]) for item in shown["observations"]],
                         [(day, "outside_latest_answer") for day in ten[:8]]
                         + [("2026-10-29", "held"), ("2026-10-30", "held"), ("2026-11-02", "held")])
        for day in ten[:8]:  # kept as they were: one version, last held by the first answer
            [version] = found(shown, day)["versions"]
            self.assertEqual((version["retrieval"], version["last_held_at"]), (1, OCT30[1]), day)

    def test_a_day_inside_the_latest_span_but_absent_is_missing_not_deleted(self):
        week = weekdays("2026-10-26", "2026-10-30")
        self.refresh(of_days(week), OCT30, last=5)
        result = self.refresh(of_days([day for day in week if day != "2026-10-28"]), NOV02, last=5)
        self.assertEqual(result["counts"], {"new": 0, "unchanged": 4, "changed": 0})
        shown = view(self.folder)
        self.assertEqual([(item["period"], item["latest"]) for item in shown["observations"]],
                         [("2026-10-26", "held"), ("2026-10-27", "held"),
                          ("2026-10-28", "missing_from_latest_answer"), ("2026-10-29", "held"),
                          ("2026-10-30", "held")])
        [kept] = found(shown, "2026-10-28")["versions"]
        self.assertEqual((kept["version"], kept["retrieval"], kept["last_held_at"]), (1, 1, OCT30[1]))
        # An answer of the newest N days that ends before a held day no longer gives that day: it is missing, not
        # outside; a day before the answer's first day is outside it.
        self.refresh(of_days(["2026-10-27", "2026-10-28", "2026-10-29"]), NOV03, last=3)
        self.assertEqual([(item["period"], item["latest"]) for item in view(self.folder)["observations"]],
                         [("2026-10-26", "outside_latest_answer"), ("2026-10-27", "held"), ("2026-10-28", "held"),
                          ("2026-10-29", "held"), ("2026-10-30", "missing_from_latest_answer")])

    def test_failures_write_fixed_details(self):
        oversized = to_friday() + b"\n" * MAX_BODY
        cases = [
            ("HTTP 503", Answer(503, "text/html", b"<html>SYNTHETIC busy page</html>"),
             "HTTP 503 from the Bank of Israel."),
            ("a timeout", httpx.ReadTimeout("SYNTHETIC: timed out"), "No answer from the Bank of Israel (ReadTimeout)."),
            ("no connection", httpx.ConnectError("SYNTHETIC: refused"),
             "No answer from the Bank of Israel (ConnectError)."),
            ("over 1 MB", oversized, "The answer is larger than 1 MB."),
            ("not UTF-8", b"\xff\xfeS\x00Y\x00N\x00", NOT_CSV + "answer: not UTF-8 text."),
            ("JSON, not CSV", b'{"SYNTHETIC": true}', NOT_CSV + "header: no SERIES_CODE."),
            ("an empty answer", b"", NOT_CSV + "answer: no header row."),
            ("no OBS_VALUE column", to_friday(header=tuple(name for name in HEADER if name != "OBS_VALUE")),
             NOT_CSV + "header: no OBS_VALUE."),
            ("TIME_PERIOD twice", to_friday(header=HEADER + ("TIME_PERIOD",)),
             NOT_CSV + "header: TIME_PERIOD more than once."),
            ("a row shorter than the header", to_friday() + b"RER_USD_ILS,2026-10-30\n",
             NOT_CSV + "row 5: not as many fields as the header."),
            ("not readable as CSV", b'SERIES_CODE,TIME_PERIOD,OBS_VALUE,RELEASE_STATUS\n"RER_USD_ILS"x,2026-10-30,'
                                    b"3.9150,YP\n", NOT_CSV + "row 2: not readable as CSV."),
            ("a day that is no date", answer(rate("2026-10-32", "3.9150")), NOT_CSV + "row 2, TIME_PERIOD: not a day."),
            ("a day in another form", answer(rate("30/10/2026", "3.9150")), NOT_CSV + "row 2, TIME_PERIOD: not a day."),
            ("a day given twice", answer(rate("2026-10-30", "3.9150"), rate("2026-10-30", "3.9150")),
             NOT_CSV + "row 3, TIME_PERIOD: a day given twice."),
            ("value 0", answer(rate("2026-10-30", "0")), NOT_CSV + "row 2, OBS_VALUE: not a positive number."),
            ("a negative value", answer(rate("2026-10-30", "-3.9150")),
             NOT_CSV + "row 2, OBS_VALUE: not a positive number."),
            ("a decimal comma", answer(rate("2026-10-30", "3,9150")),
             NOT_CSV + "row 2, OBS_VALUE: not a positive number."),
            ("an exponent", answer(rate("2026-10-30", "3.915e0")),
             NOT_CSV + "row 2, OBS_VALUE: not a positive number."),
            ("no value", answer(rate("2026-10-30", "")), NOT_CSV + "row 2, OBS_VALUE: not a positive number."),
        ]
        for index, (name, reply, detail) in enumerate(cases):
            with self.subTest(name):
                folder = self.root / f"case-{index}" / USD
                self.refresh(to_friday(), OCT30, folder)
                before = view(folder)
                result = self.refresh(reply, NOV02, folder)
                self.assertEqual(result, {"retrieval": 2, "outcome": "failed", "detail": detail, "counts": None})
                written = record(folder, 2)
                self.assertEqual((written["outcome"], written["detail"], written["records"]), ("failed", detail, []))
                body = folder / "retrievals" / "000002.body"
                if isinstance(reply, Exception):
                    self.assertFalse(body.exists())
                    self.assertEqual([written[key] for key in ("http_status", "content_type", "body_sha256",
                                                               "body_bytes")], [None, None, None, None])
                else:
                    data = (reply.body if isinstance(reply, Answer) else reply)[:MAX_BODY + 1]
                    self.assertEqual(body.read_bytes(), data)
                    self.assertEqual((written["http_status"], written["body_sha256"], written["body_bytes"]),
                                     (reply.status if isinstance(reply, Answer) else 200, sha(data), len(data)))
                shown = view(folder)
                self.assertEqual((shown["state"], shown["problem"]), ("failed", None))
                self.assertEqual(shown["observations"], before["observations"])
                self.assertEqual(shown["last_attempt"], {"retrieval": 2, "started_at": NOV02[0],
                                                         "finished_at": NOV02[1], "outcome": "failed",
                                                         "detail": detail, "counts": None})
                self.assertEqual(shown["last_success"], before["last_attempt"])
        self.assertEqual(len((self.root / "case-3" / USD / "retrievals" / "000002.body").read_bytes()),
                         MAX_BODY + 1)

    def test_a_changed_record_makes_the_view_unreadable(self):
        def value(data: bytes) -> bytes:
            changed = json.loads(data)
            changed["records"][2]["value"] = "3.9199"
            return json.dumps(changed, indent=2).encode("utf-8")

        def number(data: bytes) -> bytes:
            return json.dumps(dict(json.loads(data), number=3), indent=2).encode("utf-8")

        def status(data: bytes) -> bytes:
            changed = json.loads(data)
            changed["records"][0]["release_status"] = "PR"
            return json.dumps(changed, indent=2).encode("utf-8")

        cases = [("a record's value", "000001.json", value), ("a record's number", "000002.json", number),
                 ("a record's release status", "000001.json", status),
                 ("a body byte", "000001.body", lambda data: data.replace(b"3.9150", b"3.9159", 1)),
                 ("a body byte that parses the same", "000002.body", lambda data: data.replace(b"\n", b"\r\n", 1))]
        for index, (name, file, change) in enumerate(cases):
            with self.subTest(name):
                folder = self.root / f"case-{index}" / USD
                self.refresh(to_friday("3.9150"), OCT30, folder)
                self.refresh(to_friday("3.9162"), NOV02, folder)
                path = folder / "retrievals" / file
                os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
                data = path.read_bytes()
                self.assertNotEqual(change(data), data)
                path.write_bytes(change(data))
                self.assertEqual(view(folder), unreadable())

    def test_view_carries_scope_and_the_unresolved_permission(self):
        self.assertEqual((boi_fx.SCOPE, boi_fx.PERMISSION), ("personal_research_use", PERMISSION))
        never = view(self.folder)
        self.refresh(to_friday(), OCT30)
        ok = view(self.folder)
        self.refresh(Answer(503, "text/html", b"SYNTHETIC"), NOV02)
        failed = view(self.folder)
        path = self.folder / "retrievals" / "000001.body"
        os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
        path.write_bytes(path.read_bytes() + b"\n")
        for state, shown in (("never_refreshed", never), ("ok", ok), ("failed", failed),
                             ("unreadable", view(self.folder))):
            with self.subTest(state):
                self.assertEqual((shown["state"], shown["scope"], shown["permission"]),
                                 (state, "personal_research_use", PERMISSION))
                text = json.dumps(shown, ensure_ascii=False)
                self.assertEqual(text.count(NOT_AUTHORIZATION), 1)
                self.assertNotIn("authoriz", text.replace(NOT_AUTHORIZATION, "").lower())

    def test_a_refresh_while_the_lock_is_held_is_refused_and_requests_nothing(self):
        network = Network(to_friday())
        with attempt_locks.hold(self.folder / "locks", "boi-refresh"):
            with self.assertRaises(BoiRefused) as refused:
                refresh(self.folder, network, clock(*OCT30), series=USD)
        self.assertIsInstance(refused.exception, ValueError)
        self.assertEqual(refused.exception.code, "refresh_in_progress")
        self.assertEqual(str(refused.exception),
                         "A Bank of Israel refresh is already running on this folder. Nothing was requested.")
        self.assertEqual(network.requests, [])
        self.assertEqual(files(self.folder), ["locks/boi-refresh.lock"])
        self.assertEqual(view(self.folder)["state"], "never_refreshed")

    def test_a_refresh_of_another_series_into_a_held_folder_is_refused(self):
        self.refresh(to_friday(), OCT30)
        before = snapshot(self.folder / "retrievals")
        network = Network(to_friday(series=EUR))
        with self.assertRaises(BoiRefused) as refused:
            refresh(self.folder, network, clock(*NOV02), series=EUR)
        self.assertIsInstance(refused.exception, ValueError)
        self.assertEqual(refused.exception.code, "other_series")
        self.assertEqual(str(refused.exception),
                         "This folder holds another Bank of Israel series. Nothing was requested.")
        self.assertEqual(network.requests, [])
        self.assertEqual(snapshot(self.folder / "retrievals"), before)
        self.assertEqual(view(self.folder)["state"], "ok")

    def test_a_folder_whose_records_name_two_series_is_unreadable(self):
        dollar, euro, alone = self.root / "dollar", self.root / "euro", self.root / "alone"
        self.refresh(to_friday(), OCT30, dollar)
        self.refresh(to_friday(series=EUR), OCT30, euro, EUR)
        self.refresh(to_friday("4.4410", series=EUR), NOV02, euro, EUR)
        (alone / "retrievals").mkdir(parents=True)
        for target in (alone, dollar):  # the euro's second record and its answer, copied as they are
            for name in ("000002.json", "000002.body"):
                shutil.copy2(euro / "retrievals" / name, target / "retrievals" / name)
        self.assertEqual(view(alone)["state"], "ok")  # the record verifies by itself
        self.assertEqual(view(dollar), unreadable())

    def test_an_unknown_series_or_a_count_outside_one_to_750_is_refused_before_any_request(self):
        self.assertEqual([boi_fx.series_folder(self.root, series) for series in boi_fx.SERIES],
                         [self.root / "RER_USD_ILS", self.root / "RER_EUR_ILS"])
        for series in ("RER_GBP_ILS", "rer_usd_ils", None):
            with self.subTest(series), self.assertRaises(ValueError):
                boi_fx.series_folder(self.root, series)
        cases = [("RER_GBP_ILS", 30), ("rer_usd_ils", 30), (USD, 0), (USD, 751), (USD, True)]
        for series, last in cases:
            with self.subTest((series, last)):
                network = Network(to_friday())
                with self.assertRaises(ValueError):
                    refresh(self.folder, network, clock(*OCT30), last, series=series)
                self.assertEqual(network.requests, [])
        with self.assertRaises(TypeError):  # the series is required: there is no default series
            refresh(self.folder, Network(to_friday()), clock(*OCT30))
        self.assertFalse(self.root.exists())

    def test_view_writes_nothing(self):
        self.refresh(to_friday(), OCT30)
        self.refresh(Answer(503, "text/html", b"SYNTHETIC"), NOV02)
        before = snapshot(self.root)
        view(self.folder)
        view(self.folder)
        self.assertEqual(snapshot(self.root), before)
        self.assertFalse(attempt_locks.active(self.folder / "locks", "boi-refresh"))

    def test_a_missing_folder_reads_as_never_refreshed_and_creates_nothing(self):
        never = {"view_version": "boi-fx-view-0.1", "state": "never_refreshed", "problem": None,
                 "last_attempt": None, "last_success": None, "observations": [], "scope": "personal_research_use",
                 "permission": PERMISSION}
        self.assertEqual(view(self.folder), never)
        self.assertFalse(self.folder.exists())
        self.assertFalse(self.root.exists())
        self.folder.mkdir(parents=True)
        self.assertEqual(view(self.folder), never)
        self.assertEqual(list(self.folder.iterdir()), [])


FROZEN = Path(__file__).resolve().parent / "fixtures" / "boi-fx-0.1" / USD
FRIDAY = ("2026-10-30T14:00:05+00:00", "2026-10-30T14:00:07+00:00")
MONDAY = ("2026-11-02T14:00:05+00:00", "2026-11-02T14:00:07+00:00")
URL5 = URL30.replace("lastNObservations=30", "lastNObservations=5")
FROZEN_OK_BODY = "8b4f6da631704f308a556b386e5cef309744e1f3da5e604af0041457680c6e35"
FROZEN_REFUSED = NOT_CSV + "row 7: not as many fields as the header."


class FrozenRecordTests(unittest.TestCase):
    """tests/fixtures/boi-fx-0.1 (SYNTHETIC rates): two records written by boi_fx before a wholly blank line was
    skipped (tests/make_boi_frozen_fixture.py), kept byte for byte (`-text` in .gitattributes)."""

    def test_the_frozen_records_replay_identically(self):
        retrievals = FROZEN / "retrievals"
        self.assertEqual(files(FROZEN), ["retrievals/000001.body", "retrievals/000001.json", "retrievals/000002.body",
                                         "retrievals/000002.json"])
        ok_body, failed_body = (retrievals / "000001.body").read_bytes(), (retrievals / "000002.body").read_bytes()
        self.assertEqual(ok_body.count(b"\r\n"), 6)
        self.assertNotIn(b"\r\n\r\n", ok_body)
        self.assertTrue(failed_body.endswith(b"YP,RER_USD_ILS,\r\n\r\n"))
        ok, failed = record(FROZEN, 1), record(FROZEN, 2)
        self.assertEqual((ok["outcome"], ok["body_sha256"], ok["started_at"], ok["request_url"]),
                         ("ok", FROZEN_OK_BODY, FRIDAY[0], URL5))
        self.assertEqual(ok["records"], boi_fx.parse(ok_body, USD, ok["started_at"][:10]))
        self.assertEqual((failed["outcome"], failed["detail"], failed["records"], failed["body_sha256"]),
                         ("failed", FROZEN_REFUSED, [], sha(failed_body)))
        # The failed answer parses under today's rule, and its record still reads as written: failed, not unreadable.
        self.assertEqual([row["day"] for row in boi_fx.parse(failed_body, USD, "2026-11-02")],
                         ["2026-10-27", "2026-10-28", "2026-10-29", "2026-10-30", "2026-11-02"])

        before = snapshot(FROZEN)
        shown = view(FROZEN)
        self.assertEqual(snapshot(FROZEN), before)  # read only: no lock, no folder, no byte changed
        success = {"retrieval": 1, "started_at": FRIDAY[0], "finished_at": FRIDAY[1], "outcome": "ok", "detail": None,
                   "counts": {"new": 5, "unchanged": 0, "changed": 0}}

        def held(day: str) -> dict:
            return {"period": day, "latest": "held", "versions": [{
                "version": 1, "value": f"3.910{day[8:10]}", "release_status": "YP", "retrieved_at": FRIDAY[1],
                "retrieval": 1, "request_url": URL5, "body_sha256": FROZEN_OK_BODY, "last_held_at": FRIDAY[1]}]}

        self.assertEqual(shown, {
            "view_version": "boi-fx-view-0.1", "state": "failed", "problem": None,
            "last_attempt": {"retrieval": 2, "started_at": MONDAY[0], "finished_at": MONDAY[1], "outcome": "failed",
                             "detail": FROZEN_REFUSED, "counts": None},
            "last_success": success,
            "observations": [held(day) for day in weekdays("2026-10-26", "2026-10-30")],
            "scope": "personal_research_use", "permission": PERMISSION})


class RealFetchTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name) / "fx" / USD
        self.seen: list[httpx.Request] = []

    def transport(self, respond) -> httpx.MockTransport:
        def handle(request: httpx.Request) -> httpx.Response:
            self.seen.append(request)
            return respond()

        return httpx.MockTransport(handle)

    def test_the_real_fetch_sends_one_get_with_the_project_user_agent_and_follows_no_redirect(self):
        body = to_friday()
        transport = self.transport(lambda: httpx.Response(200, headers={"Content-Type": CSV_TYPE}, content=body))
        self.assertEqual(boi_fx.real_fetch(URL30, transport=transport), Answer(200, CSV_TYPE, body))
        [request] = self.seen
        self.assertEqual((request.method, str(request.url)), ("GET", URL30))
        self.assertEqual(request.headers["User-Agent"], "second-order/0.1")
        for header in ("Authorization", "Proxy-Authorization", "Cookie", "X-Api-Key"):
            self.assertNotIn(header, request.headers)
        self.assertEqual(request.content, b"")
        self.assertEqual(request.extensions["timeout"], {"connect": 30.0, "read": 30.0, "write": 30.0, "pool": 30.0})

        self.seen.clear()
        moved = self.transport(lambda: httpx.Response(302, headers={"Location": "https://www.boi.org.il/"}))
        self.assertEqual(boi_fx.real_fetch(URL30, transport=moved).status, 302)
        self.assertEqual(len(self.seen), 1)
        result = refresh(self.folder, lambda url: boi_fx.real_fetch(url, transport=moved), clock(*OCT30), series=USD)
        self.assertEqual((result["outcome"], result["detail"]), ("failed", "HTTP 302 from the Bank of Israel."))
        self.assertEqual([str(request.url) for request in self.seen], [URL30, URL30])
        self.assertEqual(record(self.folder, 1)["http_status"], 302)

    def test_the_real_fetch_reads_nothing_past_one_megabyte(self):
        chunk, pulled = 65_536, []

        def three_megabytes():
            for _ in range(3_000_000 // chunk + 1):
                pulled.append(chunk)
                yield b"x" * chunk

        transport = self.transport(lambda: httpx.Response(200, headers={"Content-Type": CSV_TYPE},
                                                          content=three_megabytes()))
        got = boi_fx.real_fetch(URL30, transport=transport)
        self.assertEqual(len(got.body), MAX_BODY + 1)
        self.assertLessEqual(sum(pulled), MAX_BODY + 2 * chunk)

    def test_only_the_documented_address_can_be_requested(self):
        allowed = [request_url(series, last) for series in (USD, EUR) for last in (1, 30, 750)]
        self.assertTrue(all(boi_fx.allowed(url) for url in allowed))
        self.assertEqual(request_url(EUR, 750), "https://edge.boi.gov.il/FusionEdgeServer/sdmx/v2/data/dataflow/"
                                                "BOI.STATISTICS/EXR/1.0/RER_EUR_ILS?format=csv&labels=both&locale=en"
                                                "&lastNObservations=750")
        refused = [request_url("RER_GBP_ILS", 30), request_url(USD, 0), request_url(USD, 751),
                   request_url("RER_USD_ILS,RER_EUR_ILS", 30), URL30.replace("edge.boi.gov.il", "edge.boi.org.il"),
                   URL30.replace("https://", "http://"), URL30 + "&startPeriod=2026-01-01",
                   URL30.replace("locale=en", "locale=he"), "https://boi.org.il/PublicApi/GetExchangeRates",
                   "https://www.boi.org.il/currency.xml"]
        transport = self.transport(lambda: httpx.Response(200, headers={"Content-Type": CSV_TYPE}, content=b""))
        for url in refused:
            with self.subTest(url):
                self.assertFalse(boi_fx.allowed(url))
                with self.assertRaises(ValueError):
                    boi_fx.real_fetch(url, transport=transport)
        self.assertEqual(self.seen, [])
        for url in allowed:
            self.assertEqual(boi_fx.real_fetch(url, transport=transport).status, 200)
        self.assertEqual([str(request.url) for request in self.seen], allowed)


if __name__ == "__main__":
    unittest.main()
