"""CBS CPI retrieval records (cbs_cpi), on SYNTHETIC answers only: no request leaves the machine (every test injects a
fake fetch, or gives real_fetch an httpx MockTransport) and no test reads or writes the default folder data/cbs.

Covers the record and the body one retrieval writes; versions derived on read (an identical answer, 0 and 0.0 as one
content, a changed value, a return to an earlier value, a month on another base); failed retrievals that keep every
version; records or bodies changed after writing; one refresh per folder; retrievals in one second; reads that write
nothing, a folder never refreshed; and the one GET real_fetch sends (no redirect followed, nothing read past 1 MB).
Series 140690 and 110045 beside 120010: a record written by the 0.5.88 module still verifying, a folder of their own
under each series' code and name, and a folder that holds one series only.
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
from unittest import mock

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cbs_fakes import JSON_TYPE, PAGE, Network, Number, answer, clock, month, of_series  # noqa: E402
from second_order import attempt_locks, cbs_cpi  # noqa: E402
from second_order.cbs_cpi import MAX_BODY, Answer, CbsRefused, refresh, request_url, view  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "cbs-legacy-120010"  # written by the 0.5.88 module; frozen
FUEL = 140690
MAY = ("2031-05-16T06:02:09+00:00", "2031-05-16T06:02:11+00:00")
JUN = ("2031-06-15T06:00:05+00:00", "2031-06-15T06:00:07+00:00")
JUL = ("2031-07-15T06:00:04+00:00", "2031-07-15T06:00:06+00:00")
SHAPE = "The answer is not shaped as documented: "
NO_MONTH = "The answer holds no index month."
UNREADABLE = "A CBS retrieval record or its answer's bytes do not verify, so no value is read from the records."


def to_april(april: str = "117.4", **changes) -> bytes:
    """February to April 2031 (SYNTHETIC), with April's value and changes given."""
    return answer(month(2031, 2, "116.9", percent="0.2", percent_year="2.4"),
                  month(2031, 3, "117.1", percent="0.2", percent_year="2.5"), month(2031, 4, april, **changes))


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def files(base: Path) -> list[str]:
    return sorted(path.relative_to(base).as_posix() for path in base.rglob("*") if path.is_file())


def snapshot(base: Path) -> dict:
    return {path.relative_to(base).as_posix(): (path.read_bytes() if path.is_file() else None)
            for path in base.rglob("*")}


def record(folder: Path, number: int) -> dict:
    return json.loads((folder / "retrievals" / f"{number:06d}.json").read_bytes())


def found(shown: dict, period: str, base: str = "Average 2030") -> list[dict]:
    """The versions of one identity (index month, base) in a view."""
    [observation] = [item for item in shown["observations"] if (item["period"], item["base_desc"]) == (period, base)]
    return observation["versions"]


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.folder = self.root / "cbs"

    def refresh(self, reply, moments, folder: Path | None = None) -> dict:
        return refresh(folder or self.folder, Network(reply), clock(*moments))

    def test_a_retrieval_writes_one_record_and_its_body(self):
        body = to_april()
        network = Network(body)
        result = refresh(self.folder, network, clock(*MAY))
        counts = {"new": 3, "unchanged": 0, "changed": 0}
        self.assertEqual(result, {"retrieval": 1, "outcome": "ok", "detail": None, "counts": counts})
        self.assertEqual(network.requests, [request_url(3)])
        self.assertEqual(files(self.folder),
                         ["locks/cbs-refresh.lock", "retrievals/000001.body", "retrievals/000001.json"])
        self.assertEqual((self.folder / "retrievals" / "000001.body").read_bytes(), body)
        self.assertEqual(record(self.folder, 1), {
            "retrieval_version": "cbs-retrieval-0.1", "number": 1, "series": 120010,
            "request_url": "https://api.cbs.gov.il/index/data/price?id=120010&format=json&download=false&lang=en"
                           "&coef=false&last=3",
            "started_at": "2031-05-16T06:02:09+00:00", "finished_at": "2031-05-16T06:02:11+00:00", "outcome": "ok",
            "http_status": 200, "content_type": "application/json; charset=utf-8", "detail": None,
            "body_sha256": sha(body), "body_bytes": len(body),
            "records": [
                {"period": "2031-02", "base_desc": "Average 2030", "value": "116.9", "percent": "0.2",
                 "percent_year": "2.4"},
                {"period": "2031-03", "base_desc": "Average 2030", "value": "117.1", "percent": "0.2",
                 "percent_year": "2.5"},
                {"period": "2031-04", "base_desc": "Average 2030", "value": "117.4", "percent": "0.3",
                 "percent_year": "2.6"}]})
        for name in ("000001.json", "000001.body"):
            self.assertFalse(os.stat(self.folder / "retrievals" / name).st_mode & stat.S_IWRITE, name)

        shown = view(self.folder)
        attempt = {"retrieval": 1, "started_at": MAY[0], "finished_at": MAY[1], "outcome": "ok", "detail": None,
                   "counts": counts}
        self.assertEqual({key: shown[key] for key in ("view_version", "state", "problem", "last_attempt",
                                                      "last_success")},
                         {"view_version": "cbs-view-0.1", "state": "ok", "problem": None, "last_attempt": attempt,
                          "last_success": attempt})
        self.assertEqual([(item["period"], item["base_desc"], [version["version"] for version in item["versions"]])
                          for item in shown["observations"]],
                         [("2031-02", "Average 2030", [1]), ("2031-03", "Average 2030", [1]),
                          ("2031-04", "Average 2030", [1])])
        self.assertEqual(found(shown, "2031-04"), [{
            "version": 1, "value": "117.4", "percent": "0.3", "percent_year": "2.6",
            "content_sha256": sha(b'{"percent":0.3,"percent_year":2.6,"value":117.4}'),
            "retrieved_at": MAY[1], "retrieval": 1, "request_url": request_url(3), "body_sha256": sha(body),
            "last_held_at": MAY[1]}])

    def test_an_identical_retrieval_adds_no_version(self):
        self.refresh(to_april(), MAY)
        result = self.refresh(to_april(), JUN)
        counts = {"new": 0, "unchanged": 3, "changed": 0}
        self.assertEqual(result, {"retrieval": 2, "outcome": "ok", "detail": None, "counts": counts})
        shown = view(self.folder)
        self.assertEqual(shown["state"], "ok")
        self.assertEqual(len(shown["observations"]), 3)
        for item in shown["observations"]:
            [version] = item["versions"]
            self.assertEqual((version["version"], version["retrieval"], version["retrieved_at"],
                              version["last_held_at"]), (1, 1, MAY[1], JUN[1]), item["period"])
        self.assertEqual(shown["last_attempt"], {"retrieval": 2, "started_at": JUN[0], "finished_at": JUN[1],
                                                 "outcome": "ok", "detail": None, "counts": counts})

    def test_zero_and_zero_point_zero_are_one_content(self):
        self.refresh(to_april(percent="0.0"), MAY)
        result = self.refresh(to_april(percent="0"), JUN)
        self.assertEqual(result["counts"], {"new": 0, "unchanged": 3, "changed": 0})
        [version] = found(view(self.folder), "2031-04")
        self.assertEqual((version["version"], version["percent"], version["last_held_at"]), (1, "0.0", JUN[1]))
        self.assertEqual(version["content_sha256"], sha(b'{"percent":0,"percent_year":2.6,"value":117.4}'))

    def test_a_changed_value_is_version_two_beside_version_one(self):
        self.refresh(to_april("117.4"), MAY)
        first = snapshot(self.folder / "retrievals")
        result = self.refresh(to_april("117.5"), JUN)
        self.assertEqual(result["counts"], {"new": 0, "unchanged": 2, "changed": 1})
        one, two = found(view(self.folder), "2031-04")
        self.assertEqual((one["version"], one["value"], one["retrieval"], one["retrieved_at"], one["last_held_at"]),
                         (1, "117.4", 1, MAY[1], MAY[1]))
        self.assertEqual((two["version"], two["value"], two["retrieval"], two["retrieved_at"], two["last_held_at"]),
                         (2, "117.5", 2, JUN[1], JUN[1]))
        self.assertNotEqual(one["content_sha256"], two["content_sha256"])
        after = snapshot(self.folder / "retrievals")
        self.assertEqual({name: after[name] for name in first}, first)
        [march] = found(view(self.folder), "2031-03")
        self.assertEqual(march["last_held_at"], JUN[1])

    def test_a_return_to_an_earlier_value_is_version_three(self):
        self.refresh(to_april("117.4"), MAY)
        self.refresh(to_april("117.5"), JUN)
        result = self.refresh(to_april("117.4"), JUL)
        self.assertEqual(result["counts"], {"new": 0, "unchanged": 2, "changed": 1})
        versions = found(view(self.folder), "2031-04")
        self.assertEqual([(item["version"], item["value"], item["retrieval"], item["retrieved_at"])
                          for item in versions],
                         [(1, "117.4", 1, MAY[1]), (2, "117.5", 2, JUN[1]), (3, "117.4", 3, JUL[1])])
        self.assertEqual(versions[2]["content_sha256"], versions[0]["content_sha256"])
        self.assertEqual(versions[0]["last_held_at"], MAY[1])

    def test_a_month_on_another_base_is_a_second_identity(self):
        self.refresh(answer(month(2031, 4, "117.4")), MAY)
        result = self.refresh(answer(month(2031, 4, "100.2", base="Average 2032")), JUN)
        self.assertEqual(result["counts"], {"new": 1, "unchanged": 0, "changed": 0})
        shown = view(self.folder)
        self.assertEqual([(item["period"], item["base_desc"], [(version["version"], version["value"])
                                                               for version in item["versions"]])
                          for item in shown["observations"]],
                         [("2031-04", "Average 2030", [(1, "117.4")]), ("2031-04", "Average 2032", [(1, "100.2")])])

    def test_failures_write_a_failed_record_and_keep_every_version(self):
        extra = month(2031, 4, "117.4")
        extra["note"] = "SYNTHETIC"
        as_text = month(2031, 4, "117.4")
        as_text["currBase"]["value"] = "117.4"
        cases = [
            ("HTTP 503", Answer(503, "text/html", b"<html>SYNTHETIC busy page</html>"), "HTTP 503 from CBS."),
            ("not JSON", Answer(200, JSON_TYPE, b"<html>SYNTHETIC</html>"), "The answer is not readable JSON."),
            ("an extra key", answer(month(2031, 3, "117.1"), extra),
             SHAPE + "month[0].date[1]: keys other than the documented ones."),
            ("code 120011", answer(month(2031, 4, "117.4"), code="120011"), SHAPE + "month[0].code: not 120010."),
            ("another name (the series' Hebrew name)", answer(month(2031, 4, "117.4"), name="מדד המחירים לצרכן - כללי"),
             SHAPE + "month[0].name: not Consumer Price Index - General."),
            ("prevBase not null", answer(month(2031, 4, "117.4"),
                                         prev_base={"baseDesc": "Average 2028", "value": Number("110.2")}),
             SHAPE + "month[0].date[0].prevBase: not null."),
            ("a repeated month", answer(month(2031, 3, "117.1"), month(2031, 4, "117.4"), month(2031, 3, "117.1")),
             SHAPE + "month[0].date[2]: a month given twice."),
            ("a month after the retrieval's month", answer(month(2031, 6, "117.9"), month(2031, 7, "118.0")),
             SHAPE + "month[0].date[1]: a month later than the retrieval."),
            ("next_url set", answer(month(2031, 4, "117.4"), next_url=PAGE.replace("page=1", "page=2")),
             SHAPE + "paging.next_url: not null."),
            ("value 0", answer(month(2031, 4, "0")), SHAPE + "month[0].date[0].currBase.value: not a positive number."),
            ("value as a JSON string", answer(as_text),
             SHAPE + "month[0].date[0].currBase.value: not a positive number."),
            ("no answer", httpx.ConnectError("SYNTHETIC: connection refused"), "No answer from CBS (ConnectError)."),
            ("HTTP 200 with no index month", answer(), NO_MONTH),
        ]
        for index, (name, reply, detail) in enumerate(cases):
            with self.subTest(name):
                folder = self.root / f"case-{index}"
                self.refresh(to_april(), MAY, folder)
                before = view(folder)
                result = self.refresh(reply, JUN, folder)
                self.assertEqual(result, {"retrieval": 2, "outcome": "failed", "detail": detail, "counts": None})
                written = record(folder, 2)
                self.assertEqual((written["outcome"], written["detail"], written["records"]), ("failed", detail, []))
                body = folder / "retrievals" / "000002.body"
                if isinstance(reply, Exception):
                    self.assertFalse(body.exists())
                    self.assertEqual([written[key] for key in ("http_status", "content_type", "body_sha256",
                                                               "body_bytes")], [None, None, None, None])
                else:
                    data = reply.body if isinstance(reply, Answer) else reply
                    self.assertEqual(body.read_bytes(), data)
                    self.assertEqual((written["http_status"], written["body_sha256"], written["body_bytes"]),
                                     (reply.status if isinstance(reply, Answer) else 200, sha(data), len(data)))
                shown = view(folder)
                self.assertEqual((shown["state"], shown["problem"]), ("failed", None))
                self.assertEqual(shown["observations"], before["observations"])
                self.assertEqual(shown["last_attempt"], {"retrieval": 2, "started_at": JUN[0], "finished_at": JUN[1],
                                                         "outcome": "failed", "detail": detail, "counts": None})
                self.assertEqual(shown["last_success"], before["last_attempt"])

    def test_a_first_retrieval_that_fails_holds_no_month(self):
        self.refresh(Answer(503, "text/html", b""), MAY)
        shown = view(self.folder)
        self.assertEqual((shown["state"], shown["last_success"], shown["observations"]), ("failed", None, []))
        self.assertEqual(shown["last_attempt"]["detail"], "HTTP 503 from CBS.")

    def test_an_empty_answer_fails_where_an_answer_of_months_all_held_succeeds(self):
        """HTTP 200 with no index month is a failed retrieval: every month and the last success stay as they were. An
        answer whose months are all held already is a success: it adds no version, and confirms them (their last
        held retrieval and the last success move to it)."""
        self.refresh(to_april(), MAY)
        before = view(self.folder)
        empty = self.refresh(answer(), JUN)
        self.assertEqual(empty, {"retrieval": 2, "outcome": "failed", "detail": NO_MONTH, "counts": None})
        after_empty = view(self.folder)
        self.assertEqual((after_empty["state"], after_empty["problem"]), ("failed", None))
        self.assertEqual(after_empty["observations"], before["observations"])
        self.assertEqual(after_empty["last_success"], before["last_success"])
        self.assertEqual(after_empty["last_success"]["finished_at"], MAY[1])
        held = self.refresh(to_april(), JUL)
        self.assertEqual(held, {"retrieval": 3, "outcome": "ok", "detail": None,
                                "counts": {"new": 0, "unchanged": 3, "changed": 0}})
        after_held = view(self.folder)
        self.assertEqual((after_held["state"], after_held["last_success"]["retrieval"],
                          after_held["last_success"]["finished_at"]), ("ok", 3, JUL[1]))
        for item in after_held["observations"]:
            [version] = item["versions"]
            self.assertEqual((version["retrieval"], version["last_held_at"]), (1, JUL[1]), item["period"])

    def test_a_first_answer_with_no_index_month_holds_no_month_and_no_success(self):
        result = self.refresh(answer(), MAY)
        self.assertEqual(result, {"retrieval": 1, "outcome": "failed", "detail": NO_MONTH, "counts": None})
        shown = view(self.folder)
        self.assertEqual((shown["state"], shown["last_success"], shown["observations"]), ("failed", None, []))

    def test_a_changed_record_makes_the_view_unreadable(self):
        def value(data: bytes) -> bytes:
            changed = json.loads(data)
            changed["records"][2]["value"] = "117.9"
            return json.dumps(changed, indent=2).encode("utf-8")

        def number(data: bytes) -> bytes:
            return json.dumps(dict(json.loads(data), number=3), indent=2).encode("utf-8")

        cases = [("a record's value", "000001.json", value), ("a record's number", "000002.json", number),
                 ("a body byte", "000001.body", lambda data: data.replace(b"117.4", b"117.9", 1)),
                 ("a body byte that parses the same", "000002.body", lambda data: data.replace(b"{", b" {", 1))]
        for index, (name, file, change) in enumerate(cases):
            with self.subTest(name):
                folder = self.root / f"case-{index}"
                self.refresh(to_april("117.4"), MAY, folder)
                self.refresh(to_april("117.5"), JUN, folder)
                path = folder / "retrievals" / file
                os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
                data = path.read_bytes()
                self.assertNotEqual(change(data), data)
                path.write_bytes(change(data))
                self.assertEqual(view(folder), {"view_version": "cbs-view-0.1", "state": "unreadable",
                                                "problem": UNREADABLE, "last_attempt": None, "last_success": None,
                                                "observations": []})

    def test_a_clock_stepped_back_during_the_request_still_gives_a_readable_view(self):
        result = self.refresh(to_april(), ("2031-05-16T06:02:11+00:00", "2031-05-16T06:02:10+00:00"))
        self.assertEqual(result["counts"], {"new": 3, "unchanged": 0, "changed": 0})
        written = record(self.folder, 1)
        self.assertEqual((written["started_at"], written["finished_at"]),
                         ("2031-05-16T06:02:11+00:00", "2031-05-16T06:02:11+00:00"))
        shown = view(self.folder)
        self.assertEqual((shown["state"], len(shown["observations"])), ("ok", 3))
        self.assertEqual(found(shown, "2031-04")[0]["retrieved_at"], "2031-05-16T06:02:11+00:00")
        later = self.refresh(to_april(), JUN)
        self.assertEqual(later["counts"], {"new": 0, "unchanged": 3, "changed": 0})
        self.assertEqual(view(self.folder)["state"], "ok")

    def test_a_rule_relaxed_after_a_failed_retrieval_leaves_its_record_readable(self):
        refused = answer(month(2031, 4, "117.5"), prev_base={"baseDesc": "Average 2028", "value": Number("110.2")})
        detail = SHAPE + "month[0].date[0].prevBase: not null."
        self.refresh(to_april(), MAY)
        self.assertEqual(self.refresh(refused, JUN)["detail"], detail)
        before = view(self.folder)
        strict = cbs_cpi._row

        def relaxed(place, row):  # a later rule: prevBase is no longer required to be null
            return strict(place, dict(row, prevBase=None) if isinstance(row, dict) else row)

        with mock.patch.object(cbs_cpi, "_row", relaxed):
            self.assertEqual(cbs_cpi.parse(refused, "2031-06")[0]["value"], "117.5")  # the stored body would be ok
            shown = view(self.folder)
            self.assertEqual(shown, before)
            self.assertEqual((shown["state"], shown["last_attempt"]["detail"]), ("failed", detail))
            result = self.refresh(refused, JUL)
            self.assertEqual(result, {"retrieval": 3, "outcome": "ok", "detail": None,
                                      "counts": {"new": 0, "unchanged": 0, "changed": 1}})
            shown = view(self.folder)
            self.assertEqual(shown["state"], "ok")
            self.assertEqual([(item["version"], item["value"], item["retrieval"])
                              for item in found(shown, "2031-04")], [(1, "117.4", 1), (2, "117.5", 3)])

    def test_a_refresh_while_the_lock_is_held_is_refused_and_requests_nothing(self):
        network = Network(to_april())
        with attempt_locks.hold(self.folder / "locks", "cbs-refresh"):
            with self.assertRaises(CbsRefused) as refused:
                refresh(self.folder, network, clock(*MAY))
        self.assertIsInstance(refused.exception, ValueError)
        self.assertEqual(refused.exception.code, "refresh_in_progress")
        self.assertEqual(str(refused.exception),
                         "A CBS refresh is already running on this folder. Nothing was requested.")
        self.assertEqual(network.requests, [])
        self.assertEqual(files(self.folder), ["locks/cbs-refresh.lock"])
        self.assertEqual(view(self.folder)["state"], "never_refreshed")

    def test_retrievals_in_the_same_second_are_ordered_by_number(self):
        second = ("2031-05-16T06:02:09+00:00", "2031-05-16T06:02:09+00:00")
        for value in ("117.4", "117.5", "117.6"):
            self.refresh(to_april(value), second)
        shown = view(self.folder)
        self.assertEqual([(item["version"], item["value"], item["retrieval"]) for item in found(shown, "2031-04")],
                         [(1, "117.4", 1), (2, "117.5", 2), (3, "117.6", 3)])
        self.assertEqual(shown["last_attempt"]["retrieval"], 3)

    def test_view_writes_nothing(self):
        self.refresh(to_april("117.4"), MAY)
        self.refresh(Answer(503, "text/html", b"SYNTHETIC"), JUN)
        before = snapshot(self.root)
        view(self.folder)
        view(self.folder)
        self.assertEqual(snapshot(self.root), before)
        self.assertFalse(attempt_locks.active(self.folder / "locks", "cbs-refresh"))

    def test_a_missing_folder_reads_as_never_refreshed_and_creates_nothing(self):
        never = {"view_version": "cbs-view-0.1", "state": "never_refreshed", "problem": None, "last_attempt": None,
                 "last_success": None, "observations": []}
        self.assertEqual(view(self.folder), never)
        self.assertFalse(self.folder.exists())
        self.assertEqual(list(self.root.iterdir()), [])
        self.folder.mkdir()
        self.assertEqual(view(self.folder), never)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_a_count_outside_one_to_twenty_four_is_refused_before_any_request(self):
        for last in (0, 25):
            with self.subTest(last):
                network = Network(to_april())
                with self.assertRaises(ValueError):
                    refresh(self.folder, network, clock(*MAY), last=last)
                self.assertEqual(network.requests, [])
                self.assertFalse(self.folder.exists())


class SeriesTests(unittest.TestCase):
    """Series 140690 and 110045 beside 120010: each in a folder of its own, under its own code and name."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "cbs"

    def fuel(self, folder: Path, moments, *months: dict) -> dict:
        return refresh(folder, Network(of_series(FUEL, *months)), clock(*moments), series=FUEL)

    def test_a_record_written_by_the_0_5_88_module_still_verifies(self):
        shutil.copytree(FIXTURE, self.root)
        shown = view(self.root)
        self.assertEqual((shown["state"], shown["problem"]), ("ok", None))
        self.assertEqual(found(shown, "2031-04")[0]["value"], "117.4")
        self.assertEqual(found(shown, "2031-04")[0]["retrieved_at"], MAY[1])
        # A later refresh appends to the old folder: the same months, held again, under the next number.
        result = refresh(self.root, Network(to_april()), clock(*JUN))
        self.assertEqual(result, {"retrieval": 2, "outcome": "ok", "detail": None,
                                  "counts": {"new": 0, "unchanged": 3, "changed": 0}})
        self.assertEqual(view(self.root)["state"], "ok")

    def test_the_series_table_names_each_series_as_cbs_writes_it(self):
        table = cbs_cpi.SERIES_TABLE
        self.assertEqual(list(table), [120010, 140690, 110045])
        self.assertEqual([(item.code, item.name, item.name_he) for item in table.values()], [
            (120010, "Consumer Price Index - General", "מדד המחירים לצרכן - כללי"),
            (140690, "Fuel, chagingand and oils for vehicles", "דלק, הטענה ושמנים לכלי רכב"),
            (110045, "The index, excluding energy", "המדד ללא אנרגיה")])
        self.assertEqual((cbs_cpi.SERIES, cbs_cpi.SERIES_NAME, cbs_cpi.SERIES_NAME_HE),
                         (120010, table[120010].name, table[120010].name_he))

    def test_a_component_retrieval_writes_its_own_records(self):
        folder = cbs_cpi.series_folder(self.root, FUEL)
        network = Network(answer(month(2031, 3, "131.2"), month(2031, 4, "133.0", percent="1.4"), code="140690",
                                 name=cbs_cpi.SERIES_TABLE[FUEL].name))
        result = refresh(folder, network, clock(*MAY), series=FUEL)
        self.assertEqual(result, {"retrieval": 1, "outcome": "ok", "detail": None,
                                  "counts": {"new": 2, "unchanged": 0, "changed": 0}})
        self.assertEqual(network.requests, [request_url(3, FUEL)])
        self.assertEqual(files(self.root), ["series/140690/locks/cbs-refresh.lock",
                                            "series/140690/retrievals/000001.body",
                                            "series/140690/retrievals/000001.json"])
        written = record(folder, 1)
        self.assertEqual(written["series"], 140690)
        self.assertIn("id=140690", written["request_url"])
        self.assertEqual(written["request_url"], "https://api.cbs.gov.il/index/data/price?id=140690&format=json"
                                                 "&download=false&lang=en&coef=false&last=3")
        self.assertEqual(written["retrieval_version"], "cbs-retrieval-0.1")
        shown = view(folder)
        self.assertEqual(list(shown), ["view_version", "state", "problem", "last_attempt", "last_success",
                                       "observations"])
        self.assertEqual((shown["view_version"], shown["state"]), ("cbs-view-0.1", "ok"))
        [april] = found(shown, "2031-04")
        self.assertEqual((april["value"], april["percent"], april["request_url"]),
                         ("133.0", "1.4", request_url(3, FUEL)))
        self.assertEqual(view(self.root)["state"], "never_refreshed")  # 120010's folder holds nothing of it

    def test_a_component_answer_under_another_name_fails_with_the_named_rule(self):
        """If CBS fixes the typo in 140690's name, that retrieval fails with the named rule; the last success stays."""
        folder = cbs_cpi.series_folder(self.root, FUEL)
        self.fuel(folder, MAY, month(2031, 4, "133.0"))
        before = view(folder)
        fixed = answer(month(2031, 5, "133.9"), code="140690", name="Fuel, charging and oils for vehicles")
        result = refresh(folder, Network(fixed), clock(*JUN), series=FUEL)
        detail = "The answer is not shaped as documented: month[0].name: not Fuel, chagingand and oils for vehicles."
        self.assertEqual(result, {"retrieval": 2, "outcome": "failed", "detail": detail, "counts": None})
        shown = view(folder)
        self.assertEqual((shown["state"], shown["problem"], shown["last_attempt"]["detail"]), ("failed", None, detail))
        self.assertEqual(shown["last_success"], before["last_success"])
        self.assertEqual(shown["last_success"]["finished_at"], MAY[1])
        self.assertEqual(shown["observations"], before["observations"])

    def test_a_component_answer_under_another_code_fails_naming_its_code(self):
        folder = cbs_cpi.series_folder(self.root, FUEL)
        result = refresh(folder, Network(to_april()), clock(*MAY), series=FUEL)  # 120010's answer
        self.assertEqual(result["detail"], SHAPE + "month[0].code: not 140690.")
        self.assertEqual(view(folder)["state"], "failed")

    def test_a_refresh_of_another_series_into_a_held_folder_is_refused(self):
        refresh(self.root, Network(to_april()), clock(*MAY))
        before = snapshot(self.root / "retrievals")
        network = Network(of_series(FUEL, month(2031, 5, "133.9")))
        with self.assertRaises(CbsRefused) as refused:
            refresh(self.root, network, clock(*JUN), series=FUEL)
        self.assertIsInstance(refused.exception, ValueError)
        self.assertEqual(refused.exception.code, "other_series")
        self.assertEqual(str(refused.exception), "This folder holds another CBS series. Nothing was requested.")
        self.assertEqual(network.requests, [])
        self.assertEqual(snapshot(self.root / "retrievals"), before)
        self.assertEqual(view(self.root)["state"], "ok")

        folder = cbs_cpi.series_folder(self.root, FUEL)  # and 120010 into a folder that holds 140690
        self.fuel(folder, MAY, month(2031, 4, "133.0"))
        network = Network(to_april())
        with self.assertRaises(CbsRefused) as refused:
            refresh(folder, network, clock(*JUN))
        self.assertEqual(refused.exception.code, "other_series")
        self.assertEqual(network.requests, [])
        self.assertEqual(view(folder)["last_attempt"]["retrieval"], 1)

    def test_a_folder_whose_records_name_two_series_is_unreadable(self):
        general, fuel, alone = self.root / "general", self.root / "fuel", self.root / "alone"
        refresh(general, Network(to_april()), clock(*MAY))
        self.fuel(fuel, MAY, month(2031, 4, "133.0"))
        self.fuel(fuel, JUN, month(2031, 5, "133.9"))
        (alone / "retrievals").mkdir(parents=True)
        for target in (alone, general):  # 140690's second record and its answer, copied as they are
            for name in ("000002.json", "000002.body"):
                shutil.copy2(fuel / "retrievals" / name, target / "retrievals" / name)
        self.assertEqual(view(alone)["state"], "ok")  # the record verifies by itself
        self.assertEqual(view(general), {"view_version": "cbs-view-0.1", "state": "unreadable", "problem": UNREADABLE,
                                         "last_attempt": None, "last_success": None, "observations": []})

    def test_a_record_naming_another_series_or_its_address_is_unreadable(self):
        """A record verifies under its own series only: its address must be that series' and its answer must parse
        under that series' code and name."""
        cases = [("120010's address", {"request_url": request_url(3)}),
                 ("relabelled 110045", {"series": 110045, "request_url": request_url(3, 110045)}),
                 ("a series outside the table", {"series": 120011, "request_url": request_url(3, 120011)})]
        for index, (name, changes) in enumerate(cases):
            with self.subTest(name):
                folder = self.root / f"case-{index}"
                self.fuel(folder, MAY, month(2031, 4, "133.0"))
                path = folder / "retrievals" / "000001.json"
                os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
                path.write_bytes(json.dumps(dict(json.loads(path.read_bytes()), **changes), indent=2).encode())
                self.assertEqual((view(folder)["state"], view(folder)["problem"]), ("unreadable", UNREADABLE))

    def test_a_request_is_named_by_its_own_series_only(self):
        for code in cbs_cpi.SERIES_TABLE:
            for last in (1, 24):
                with self.subTest((code, last)):
                    self.assertTrue(cbs_cpi.is_series_request(request_url(last, code), code))
                    others = [other for other in cbs_cpi.SERIES_TABLE if other != code]
                    self.assertEqual([cbs_cpi.is_series_request(request_url(last, code), other) for other in others],
                                     [False, False])
        for url, code in ((request_url(25, 140690), 140690), (request_url(0, 140690), 140690),
                          (request_url(3, 140690) + "&page=1", 140690), (request_url(3, 120011), 120011),
                          (request_url(3), "120010"), (None, 120010), (["a list"], 120010), ("https://example.invalid/", 120010)):
            with self.subTest(url=url, code=code):
                self.assertFalse(cbs_cpi.is_series_request(url, code))

    def test_series_folder_maps_each_code_and_refuses_others(self):
        self.assertEqual([cbs_cpi.series_folder(self.root, code) for code in cbs_cpi.SERIES_TABLE],
                         [self.root, self.root / "series" / "140690", self.root / "series" / "110045"])
        for code in (120011, 0, "140690", None):
            with self.subTest(code), self.assertRaises(ValueError):
                cbs_cpi.series_folder(self.root, code)

    def test_a_series_outside_the_table_is_refused_before_any_request(self):
        for series in (120011, "140690"):
            with self.subTest(series):
                network = Network(to_april())
                with self.assertRaises(ValueError):
                    refresh(self.root, network, clock(*MAY), series=series)
                self.assertEqual(network.requests, [])
                self.assertFalse(self.root.exists())


class RealFetchTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name) / "cbs"
        self.seen: list[httpx.Request] = []

    def transport(self, respond) -> httpx.MockTransport:
        def handle(request: httpx.Request) -> httpx.Response:
            self.seen.append(request)
            return respond()

        return httpx.MockTransport(handle)

    def test_the_real_fetch_sends_one_get_to_the_documented_address(self):
        body = to_april()
        transport = self.transport(lambda: httpx.Response(200, headers={"Content-Type": JSON_TYPE}, content=body))
        got = cbs_cpi.real_fetch(request_url(3), transport=transport)
        self.assertEqual(got, Answer(200, JSON_TYPE, body))
        [request] = self.seen
        self.assertEqual(request.method, "GET")
        self.assertEqual(str(request.url), request_url(3))
        self.assertEqual(str(request.url), "https://api.cbs.gov.il/index/data/price?id=120010&format=json"
                                           "&download=false&lang=en&coef=false&last=3")
        self.assertEqual(request.headers["User-Agent"], "second-order/0.1")
        for header in ("Authorization", "Proxy-Authorization", "Cookie", "X-Api-Key"):
            self.assertNotIn(header, request.headers)
        self.assertEqual(request.content, b"")
        self.assertEqual(request.extensions["timeout"], {"connect": 30.0, "read": 30.0, "write": 30.0, "pool": 30.0})

    def test_the_real_fetch_requests_only_the_documented_address(self):
        transport = self.transport(lambda: httpx.Response(200, content=b"{}"))
        for url in ("https://api.cbs.gov.il/index/data/price?id=120011&format=json&download=false&lang=en"
                    "&coef=false&last=3", request_url(0), request_url(25), "https://www.cbs.gov.il/"):
            with self.subTest(url):
                with self.assertRaises(ValueError):
                    cbs_cpi.real_fetch(url, transport=transport)
        self.assertEqual(self.seen, [])

    def test_real_fetch_allows_each_series_and_no_other(self):
        transport = self.transport(lambda: httpx.Response(200, headers={"Content-Type": JSON_TYPE}, content=b"{}"))
        allowed = [request_url(last, code) for code in (120010, 140690, 110045) for last in (1, 24)]
        for url in allowed:
            self.assertEqual(cbs_cpi.real_fetch(url, transport=transport), Answer(200, JSON_TYPE, b"{}"))
        self.assertEqual([str(request.url) for request in self.seen], allowed)
        self.assertEqual(allowed[2], "https://api.cbs.gov.il/index/data/price?id=140690&format=json&download=false"
                                     "&lang=en&coef=false&last=1")
        for url in (request_url(3, 120011), request_url(0, 140690), request_url(25, 110045)):
            with self.subTest(url), self.assertRaises(ValueError):
                cbs_cpi.real_fetch(url, transport=transport)
        self.assertEqual(len(self.seen), len(allowed))
        self.assertEqual(len(cbs_cpi.ALLOWED_URLS), 3 * 24)

    def test_a_redirect_is_not_followed(self):
        transport = self.transport(lambda: httpx.Response(302, headers={"Location": "https://www.cbs.gov.il/"},
                                                          content=b""))
        got = cbs_cpi.real_fetch(request_url(3), transport=transport)
        self.assertEqual(got.status, 302)
        self.assertEqual(len(self.seen), 1)
        result = refresh(self.folder, lambda url: cbs_cpi.real_fetch(url, transport=transport), clock(*MAY))
        self.assertEqual((result["outcome"], result["detail"]), ("failed", "HTTP 302 from CBS."))
        self.assertEqual(len(self.seen), 2)
        written = record(self.folder, 1)
        self.assertEqual((written["outcome"], written["detail"], written["http_status"]),
                         ("failed", "HTTP 302 from CBS.", 302))

    def test_an_answer_over_one_megabyte_is_not_read_past_it(self):
        chunk, pulled = 65_536, []

        def three_megabytes():
            for _ in range(3_000_000 // chunk + 1):
                pulled.append(chunk)
                yield b"x" * chunk

        transport = self.transport(lambda: httpx.Response(200, headers={"Content-Type": JSON_TYPE},
                                                          content=three_megabytes()))
        got = cbs_cpi.real_fetch(request_url(3), transport=transport)
        self.assertEqual(len(got.body), MAX_BODY + 1)
        self.assertLessEqual(sum(pulled), MAX_BODY + 2 * chunk)
        result = refresh(self.folder, lambda url: cbs_cpi.real_fetch(url, transport=transport), clock(*MAY))
        self.assertEqual((result["outcome"], result["detail"]), ("failed", "The answer is larger than 1 MB."))
        body = (self.folder / "retrievals" / "000001.body").read_bytes()
        self.assertLessEqual(len(body), MAX_BODY + 1)
        self.assertEqual(record(self.folder, 1)["body_bytes"], len(body))

        other = self.folder.parent / "injected"
        result = refresh(other, Network(Answer(200, JSON_TYPE, b"x" * 3_000_000)), clock(*MAY))
        self.assertEqual(result["detail"], "The answer is larger than 1 MB.")
        self.assertEqual(len((other / "retrievals" / "000001.body").read_bytes()), MAX_BODY + 1)
        self.assertEqual(view(other)["state"], "failed")


if __name__ == "__main__":
    unittest.main()
