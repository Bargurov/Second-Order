"""Stored analogue reports (plan Task 6): written once, on an explicit local request, from the report the server
computes; listed beside the live report as "current" or "earlier", and never overwritten. SYNTHETIC long histories and
a frozen TEST method in temporary folders, on a test-built FastAPI app with the project's own write checks
(api.check_local_write and api.limited_body, imported, not registered). No real data, no network.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import itertools
import json
import os
from pathlib import Path
import stat
import threading
import unittest
from unittest import mock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from second_order import analogues_api, analogues_records as AR, analogues_view as V, fuels_weekly_long, store
from second_order.api import check_local_write, limited_body
from tests.test_analogues_api import HISTORY, LAST, ROOT, SERIES, WEEK, World, write_long, write_method

BASE = "http://127.0.0.1"
HEADERS = {"origin": BASE, "x-second-order-analogues": "1", "content-type": "application/json"}
ROUTE = "/api/analogues/WDISTUS1/reports"


class Clock:
    """The server's clock: a new second at each call."""
    def __init__(self):
        self.ticks = itertools.count()

    def __call__(self) -> datetime:
        return datetime(2026, 12, 13, 12, tzinfo=timezone.utc) + timedelta(seconds=next(self.ticks))


def body(week=LAST) -> bytes:
    return json.dumps({"store_report": True, "week": week.isoformat()}).encode("utf-8")


class Records(World):
    def setUp(self):
        super().setUp()
        write_long(self.weekly, HISTORY)
        self.clock = Clock()

    def client(self, folders=None, base_url=BASE) -> TestClient:
        app = FastAPI()
        analogues_api.add_routes(app, folders or self.folders, check_local_write, limited_body, self.clock)
        return TestClient(app, base_url=base_url)

    def post(self, content=None, headers=None, client=None, series="WDISTUS1"):
        return (client or self.client()).post(f"/api/analogues/{series}/reports",
                                              content=body() if content is None else content,
                                              headers=HEADERS if headers is None else headers)

    def files(self) -> list[str]:
        folder = self.folders.records
        return sorted(path.name for path in folder.iterdir()) if folder.exists() else []

    def path(self, record_id: str) -> Path:
        return self.folders.records / f"{record_id}.json"


class WriteOnce(Records):
    def test_storing_twice_reuses_the_record(self):
        first = self.post()
        self.assertEqual(first.status_code, 201, first.text)
        made = first.json()
        self.assertEqual(set(made), {"created", "record_id", "computed_at"})
        self.assertTrue(made["created"])
        self.assertEqual(made["computed_at"], "2026-12-13T12:00:00+00:00")
        data = self.path(made["record_id"]).read_bytes()
        second = self.post()
        self.assertEqual(second.status_code, 200, second.text)
        self.assertEqual(second.json(), {**made, "created": False})  # the original time, not this call's
        self.assertEqual(self.path(made["record_id"]).read_bytes(), data)
        self.assertEqual(self.files(), [f"{made['record_id']}.json"])
        self.assertFalse(os.stat(self.path(made["record_id"])).st_mode & stat.S_IWRITE)  # read-only once written

    def test_the_record_holds_the_servers_own_report_keyed_by_its_inputs(self):
        made = self.post().json()
        data = self.path(made["record_id"]).read_bytes()
        record = json.loads(data)
        self.assertEqual(data, store.canonical(record).encode("utf-8"))
        self.assertEqual(set(record), {"record_version", "record_id", "computed_at", "method_sha256", "long_id",
                                       "series_id", "week", "report"})
        self.assertEqual(record["record_version"], "analogues-record-0.1")
        method_sha = hashlib.sha256(self.folders.method.read_bytes()).hexdigest()
        long_id = fuels_weekly_long.load_long(self.weekly, SERIES)["long_id"]
        report = V.view(SERIES, LAST, self.folders)["report"]
        self.assertEqual((record["method_sha256"], record["long_id"], record["series_id"], record["week"]),
                         (method_sha, long_id, SERIES, LAST.isoformat()))
        self.assertEqual(record["report"], report)
        identity = {"method_sha256": method_sha, "long_id": long_id, "series_id": SERIES, "week": LAST.isoformat(),
                    "report": report}
        self.assertEqual(record["record_id"], hashlib.sha256(store.canonical(identity).encode("utf-8")).hexdigest())

    def test_the_view_lists_the_stored_report_as_current(self):
        self.assertEqual(V.view(SERIES, LAST, self.folders)["stored"], [])
        made = self.post().json()
        view = V.view(SERIES, LAST, self.folders)
        self.assertEqual(view["stored"], [{"record_id": made["record_id"], "computed_at": made["computed_at"],
                                           "standing": "current", "differs": [], "report": view["report"]}])
        past = LAST - 52 * WEEK
        self.assertEqual(V.view(SERIES, past, self.folders)["stored"], [])  # only this series and week
        other = self.post(body(past)).json()
        self.assertEqual([item["record_id"] for item in V.view(SERIES, past, self.folders)["stored"]],
                         [other["record_id"]])
        reply = self.client().get("/api/analogues/WDISTUS1")
        self.assertEqual(reply.json()["stored"][0]["record_id"], made["record_id"])

    def test_a_get_never_writes_beside_stored_reports(self):
        self.post()
        before = self.listing()
        client = self.client()
        for week in (None, LAST.isoformat(), (LAST - 52 * WEEK).isoformat()):
            client.get("/api/analogues/WDISTUS1", params={} if week is None else {"week": week})
        self.assertEqual(self.listing(), before)


class RequestChecks(Records):
    def assert_nothing_written(self):
        self.assertFalse(self.folders.records.exists(), "a refused request created the records folder")

    def test_a_post_without_the_header_is_403(self):
        without = {key: value for key, value in HEADERS.items() if key != "x-second-order-analogues"}
        for headers, status, words in (
                (without, 403, "header is missing"),
                ({**HEADERS, "x-second-order-analogues": "0"}, 403, "header is missing"),
                ({**HEADERS, "origin": "http://evil.example"}, 403, "this server's own page"),
                ({key: value for key, value in HEADERS.items() if key != "origin"}, 403, "this server's own page"),
                ({**HEADERS, "sec-fetch-site": "cross-site"}, 403, "this server's own page"),
                ({**HEADERS, "content-type": "text/plain"}, 415, "application/json")):
            reply = self.post(headers=headers)
            self.assertEqual(reply.status_code, status, (headers, reply.text))
            self.assertIn(words, reply.json()["detail"])
        foreign = self.client(base_url="http://testserver")
        reply = self.post(headers={**HEADERS, "origin": "http://testserver"}, client=foreign)
        self.assertEqual(reply.status_code, 403)
        self.assertIn("local address", reply.json()["detail"])
        self.assertEqual(self.post(content=b'{"store_report": true, "week": "' + b"0" * 100 + b'"}').status_code, 413)
        self.assert_nothing_written()

    def test_a_body_with_other_keys_is_refused(self):
        report = V.view(SERIES, LAST, self.folders)["report"]
        week = LAST.isoformat()
        for content in (json.dumps({"store_report": True, "week": week, "report": {"verdict": "x"}}),
                        json.dumps({"store_report": True, "week": week, "extra": 1}),
                        json.dumps({"store_report": True}), json.dumps({"week": week}),
                        json.dumps({"store_report": 1, "week": week}),
                        json.dumps({"store_report": "true", "week": week}),
                        json.dumps({"store_report": False, "week": week}),
                        json.dumps([week]), json.dumps("store"), "{", "",
                        '{"store_report": true, "store_report": true, "week": "%s"}' % week,
                        '{"store_report": true, "week": NaN}'):
            reply = self.post(content=content.encode("utf-8"))
            self.assertIn(reply.status_code, (413, 422), content)
            self.assertTrue(reply.json()["detail"], content)
        small = self.post(content=json.dumps({"store_report": True, "week": week, "report": {"verdict": "x"}}).encode())
        self.assertEqual(small.status_code, 422)
        self.assertIn("exactly", small.json()["detail"])
        whole = self.post(content=json.dumps({"store_report": True, "week": week, "report": report}).encode())
        self.assertEqual(whole.status_code, 413)  # a client's report never reaches the store
        self.assert_nothing_written()

    def test_the_week_is_checked_before_writing(self):
        for week, status, words in (("55-11-26", 422, "YYYY-MM-DD"), ("0055-13-01", 422, "not a calendar date"),
                                    ("0055-11-25", 422, "not a Friday"),
                                    ("0055-12-03", 404, "holds no week ending 3 Dec 55"), (20, 422, "YYYY-MM-DD")):
            reply = self.post(content=json.dumps({"store_report": True, "week": week}).encode("utf-8"))
            self.assertEqual(reply.status_code, status, (week, reply.text))
            self.assertIn(words, reply.json()["detail"])
        reply = self.post(series="WCESTUS1")
        self.assertEqual(reply.status_code, 404)
        self.assert_nothing_written()

    def test_no_report_is_stored_when_none_can_run(self):
        draft = V.AnaloguesFolders(self.weekly, write_method(self.root / "draft.json", "draft"), self.folders.records)
        reply = self.post(client=self.client(draft))
        self.assertEqual(reply.status_code, 409)
        self.assertIn("not frozen", reply.json()["detail"])
        missing = V.AnaloguesFolders(self.root / "nowhere" / "weekly", self.folders.method, self.folders.records)
        reply = self.post(client=self.client(missing))
        self.assertEqual(reply.status_code, 409)
        self.assertIn("python -m second_order fuels long-history --series WDISTUS1", reply.json()["detail"])
        self.assert_nothing_written()

    def test_a_method_file_that_changes_while_the_report_is_made_stores_nothing(self):
        real = AR.method_sha256
        calls = itertools.count()
        with mock.patch.object(AR, "method_sha256", lambda path: real(path) + str(next(calls))):
            reply = self.post()
        self.assertEqual(reply.status_code, 409)
        self.assertIn("changed while the report was made", reply.json()["detail"])
        self.assert_nothing_written()

    def test_a_method_file_the_view_refuses_is_refused_alike_by_the_post(self):
        gone = V.AnaloguesFolders(self.weekly, self.root / "no-method.json", self.folders.records)
        self.assertEqual(self.client(gone).get("/api/analogues/WDISTUS1").status_code, 503)
        reply = self.post(client=self.client(gone))
        self.assertEqual(reply.status_code, 503, reply.text)
        self.assertIn("not on this machine", reply.json()["detail"])
        folder = self.root / "method-folder.json"
        folder.mkdir()
        odd = V.AnaloguesFolders(self.weekly, folder, self.folders.records)
        self.assertEqual(self.client(odd).get("/api/analogues/WDISTUS1").status_code, 409)
        self.assertEqual(self.post(client=self.client(odd)).status_code, 409)
        self.assert_nothing_written()

    def test_a_clock_without_a_time_zone_stores_nothing(self):
        with self.assertRaises(AR.AnaloguesRefused) as caught:
            AR.store(SERIES, body(), self.folders, lambda: datetime(2026, 12, 13, 12))
        self.assertEqual(caught.exception.status, 500)
        self.assert_nothing_written()


class EarlierAndCurrent(Records):
    def test_a_stored_report_under_an_earlier_history_is_kept_and_labelled(self):
        first = self.post().json()
        data = self.path(first["record_id"]).read_bytes()
        revised = {**HISTORY, LAST - 300 * WEEK: HISTORY[LAST - 300 * WEEK] + 900}
        write_long(self.weekly, revised, retrieved_on="0055-12-08")
        view = V.view(SERIES, LAST, self.folders)
        (earlier,) = view["stored"]
        self.assertEqual((earlier["record_id"], earlier["standing"]), (first["record_id"], "earlier"))
        self.assertEqual(earlier["differs"], ["long_history", "report"])
        self.assertEqual(earlier["report"], json.loads(data)["report"])  # its own report, never recomputed
        self.assertNotEqual(earlier["report"], view["report"])
        second = self.post()
        self.assertEqual(second.status_code, 201)
        stored = V.view(SERIES, LAST, self.folders)["stored"]
        self.assertEqual([(item["record_id"], item["standing"]) for item in stored],
                         [(first["record_id"], "earlier"), (second.json()["record_id"], "current")])
        self.assertEqual(self.path(first["record_id"]).read_bytes(), data)

    def test_a_changed_method_labels_the_record_earlier(self):
        first = self.post().json()
        data = self.path(first["record_id"]).read_bytes()
        raw = json.loads((ROOT / "content" / "analogues" / "method-wdistus1-0.1.json").read_text(encoding="utf-8"))
        calibration = {**raw["calibration"], "sd_pp": {"A": "6.000000000000", "C4": "4.000000000000",
                                                       "C13": "6.000000000000"}}
        os.chmod(self.folders.method, stat.S_IREAD | stat.S_IWRITE)
        write_method(self.folders.method, bands_pp={"A": "3.00", "C4": "2.00", "C13": "3.00"}, calibration=calibration)
        (earlier,) = V.view(SERIES, LAST, self.folders)["stored"]
        self.assertEqual(earlier["standing"], "earlier")
        self.assertIn("method", earlier["differs"])
        self.assertNotIn("long_history", earlier["differs"])
        self.assertEqual(self.post().status_code, 201)
        self.assertEqual(self.path(first["record_id"]).read_bytes(), data)


class Integrity(Records):
    def corrupt(self, record_id: str, change) -> bytes:
        path = self.path(record_id)
        os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
        path.write_bytes(change(path.read_bytes()))
        os.chmod(path, stat.S_IREAD)
        return path.read_bytes()

    def assert_withheld(self, words: str) -> None:
        """The live report stands; the stored list is withheld with the reason, and no new record is written."""
        for week in (LAST, LAST - 52 * WEEK):
            view = V.view(SERIES, week, self.folders)
            self.assertEqual((view["state"], view["stored"]), ("ready", None))
            self.assertIsNotNone(view["report"])
            self.assertIn(words, view["stored_problem"])
            self.assertIn("kept and not overwritten", view["stored_problem"])
        reply = self.client().get("/api/analogues/WDISTUS1")
        self.assertEqual((reply.status_code, reply.json()["stored"]), (200, None))
        before = self.listing()
        reply = self.post()
        self.assertEqual(reply.status_code, 409, reply.text)
        self.assertIn(words, reply.json()["detail"])
        self.assertEqual(self.listing(), before)  # never overwritten, nothing added

    def test_a_stored_file_that_does_not_verify_is_409(self):
        made = self.post().json()
        for change in (lambda data: data.replace(b'"verdict":"', b'"verdict":"x', 1),
                       lambda data: data[: len(data) // 2]):
            bad = self.corrupt(made["record_id"], change)
            self.assert_withheld(made["record_id"][:12])
            self.assertEqual(self.path(made["record_id"]).read_bytes(), bad)
            self.path(made["record_id"]).chmod(stat.S_IREAD | stat.S_IWRITE)
            self.path(made["record_id"]).unlink()
            self.assertEqual(self.post().status_code, 201)
            made = {**made, "record_id": self.files()[0][:-len(".json")]}

    def test_a_record_that_disagrees_with_its_report_its_time_or_its_form_is_409(self):
        made = self.post().json()
        good = json.loads(self.path(made["record_id"]).read_bytes())
        self.path(made["record_id"]).chmod(stat.S_IREAD | stat.S_IWRITE)
        self.path(made["record_id"]).unlink()

        def forged(**changes) -> dict:
            record = {**good, **changes}
            record["record_id"] = AR.record_id({key: record[key] for key in AR.IDENTITY_KEYS})
            return record
        for record, form, words in (
                (forged(week=(LAST - 52 * WEEK).isoformat()), store.canonical, "does not agree"),
                (forged(series_id="WCESTUS1"), store.canonical, "does not agree"),
                (forged(long_id="f" * 64), store.canonical, "does not agree"),
                (forged(computed_at="2026-12-13T12:00:00"), store.canonical, "does not agree"),
                (good, lambda item: json.dumps(item, indent=2, sort_keys=True), "not in the form")):
            path = self.path(record["record_id"])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(form(record), encoding="utf-8")
            self.assert_withheld(words)
            path.unlink()
        self.assertEqual(self.post().status_code, 201)

    def test_a_file_that_is_not_a_record_is_409_and_a_hidden_temporary_file_is_skipped(self):
        self.folders.records.mkdir(parents=True)
        (self.folders.records / ".abc.json-x.tmp").write_bytes(b"{")  # a write cut off before its rename
        view = V.view(SERIES, LAST, self.folders)
        self.assertEqual((view["state"], view["stored"], view["stored_problem"]), ("ready", [], None))
        (self.folders.records / "notes.json").write_text("{}", encoding="utf-8")
        self.assert_withheld("notes.json")

    def test_a_temporary_file_that_cannot_be_removed_does_not_fail_a_made_record(self):
        with mock.patch.object(AR.os, "remove", side_effect=OSError("held by a scanner")):
            reply = self.post()
        self.assertEqual(reply.status_code, 201, reply.text)
        made = reply.json()
        self.assertFalse(os.stat(self.path(made["record_id"])).st_mode & stat.S_IWRITE)
        self.assertTrue(any(name.startswith(".") for name in self.files()))  # left behind, skipped by readers
        (item,) = V.view(SERIES, LAST, self.folders)["stored"]
        self.assertEqual((item["record_id"], item["standing"]), (made["record_id"], "current"))

    def test_a_failed_write_leaves_no_partial_report(self):
        for target in ("link", "fsync"):
            with mock.patch.object(AR.os, target, side_effect=OSError("the disk is full")):
                reply = self.post()
            self.assertEqual(reply.status_code, 500, target)
            self.assertIn("OSError", reply.json()["detail"])
            self.assertEqual(self.files(), [], target)  # no record and no temporary file
        self.assertEqual(self.post().status_code, 201)

    def test_two_concurrent_identical_writes_make_one_record(self):
        gate, results, errors = threading.Barrier(2), [], []

        def write():
            try:
                gate.wait()
                results.append(AR.store(SERIES, body(), self.folders, self.clock))
            except Exception as exc:  # noqa: BLE001 - reported below
                errors.append(exc)
        threads = [threading.Thread(target=write) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)
        self.assertEqual(errors, [])
        self.assertEqual(sorted(item["created"] for item in results), [False, True])
        self.assertEqual(len({item["record_id"] for item in results}), 1)
        record = json.loads(self.path(results[0]["record_id"]).read_bytes())
        self.assertEqual({item["computed_at"] for item in results}, {record["computed_at"]})
        self.assertEqual(self.files(), [f"{results[0]['record_id']}.json"])

    def test_writing_once_never_replaces_an_existing_file(self):
        path = self.folders.records / ("e" * 64 + ".json")
        self.assertTrue(AR.write_once(path, b"first"))
        self.assertFalse(AR.write_once(path, b"second"))
        self.assertEqual(path.read_bytes(), b"first")
        self.assertEqual(self.files(), [path.name])


if __name__ == "__main__":
    unittest.main()
