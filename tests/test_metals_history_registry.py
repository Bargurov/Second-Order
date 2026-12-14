"""Tests for the write-once metals-history registry. SYNTHETIC bytes in temporary folders only."""
import ast
import base64
import copy
import hashlib
import json
import tempfile
import unittest
from unittest import mock
from datetime import date, datetime, timezone
from pathlib import Path

from second_order import metals_history_registry as registry
from second_order.metals_history_content import canonical_sha256, check_checklist
from second_order.metals_history_registry import RegistryRefused, check_route, document_grade, match_inbox, retain
from tests.metals_history_fakes import fake_checklist

PDF_A = b"%PDF-1.4 synthetic a"
XLSX_B = b"PK\x03\x04 synthetic b"
XLS_C = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1 synthetic c"
HTML_L = b"<!DOCTYPE html><HTML><body>synthetic listing</body></HTML>"
XLSX_D = b"PK\x03\x04 synthetic d"
PDF_E = b"%PDF-1.4 synthetic e"
ERROR_PAGE = b"<html><head><title>Access Denied</title></head></html>"
NOW = datetime(2026, 1, 5, 10, 11, 12, tzinfo=timezone.utc)
DAY = date(2026, 1, 4)


def b32(data):
    return base64.b32encode(hashlib.sha1(data).digest()).decode()


def md5(data):
    return hashlib.md5(data).hexdigest()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def make_checklist():
    """P1 pdf/sha1_ia, P2 xlsx/md5_s3, P3 xls/cross+ia, P4 xlsx/md5_s3 + ia fallback, P5 pdf/bytes_listing, L1 html."""
    cl = fake_checklist()
    items = {i["n"]: i for i in cl["items"]}
    items["P1"]["routes"][0]["check"]["value"] = b32(PDF_A)
    check = items["P2"]["routes"][0]["check"]
    check.update(value=md5(XLSX_B), bytes=len(XLSX_B))
    check["observed"]["etag"] = md5(XLSX_B)
    for route in items["P3"]["routes"]:
        route["check"]["value"] = b32(XLS_C)
    p4 = copy.deepcopy(items["P2"])
    p4.update(n="P4", file_name="synthetic-d.xlsx", issue_id="2025-02")
    p4["original_url"] = p4["original_url"].replace("synthetic-b", "synthetic-d")
    p4["routes"][0]["url"] = p4["original_url"]
    p4["routes"][0]["check"].update(value=md5(XLSX_D), bytes=len(XLSX_D))
    p4["routes"][0]["check"]["observed"]["etag"] = md5(XLSX_D)
    p4["routes"].append({"route": "fallback", "host": "web-archive",
                         "url": "https://web.archive.org/web/20000102030405id_/http://old.example.invalid/synthetic-d.xlsx",
                         "check": {"kind": "sha1_ia", "value": b32(XLSX_D), "bytes": None,
                                   "observed": {"capture": "20000102030405", "status": 200, "mimetype": None,
                                                "read_on": "2026-01-02"}}})
    p5 = copy.deepcopy(items["P1"])
    p5.update(n="P5", file_name="synthetic-e.pdf", issue_id="2000-02")
    p5["routes"] = [{"route": "primary", "url": "https://www.sciencebase.gov/e.pdf", "host": "sciencebase",
                     "check": {"kind": "bytes_listing", "value": None, "bytes": len(PDF_E),
                               "observed": {"read_on": "2026-01-02"}}}]
    l1 = items["L1"]
    cl["items"] = [items["P1"], items["P2"], items["P3"], p4, p5, l1]
    for index, item in enumerate(cl["items"]):
        item["priority"] = index + 1
    return check_checklist(cl)


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.inbox = Path(self._tmp.name) / "inbox"
        self.root = Path(self._tmp.name) / "registry"
        self.inbox.mkdir()
        self.cl = make_checklist()
        self.item = {i["n"]: i for i in self.cl["items"]}

    def put(self, name, data):
        (self.inbox / name).write_bytes(data)

    def run_retain(self, routes=None, dates=None, now=NOW, cl=None):
        return retain(self.inbox, self.root, cl or self.cl, routes or {}, dates or {}, DAY, now)

    def records(self, data):
        return registry.retrievals_of(self.root, sha(data))

    def tree(self):
        return sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*") if p.is_file())


class ChecksTest(Base):
    def test_md5_s3_match_grades_s3_etag(self):
        self.put("synthetic-b.xlsx", XLSX_B)
        result = self.run_retain()
        self.assertEqual(result["refused"], [])
        (_, record), = self.records(XLSX_B)
        self.assertEqual(record["grade"], "s3_etag")
        self.assertTrue(record["check"]["match"])

    def test_md5_s3_mismatch_refuses_and_writes_nothing(self):
        self.put("synthetic-b.xlsx", XLSX_B + b"x")
        result = self.run_retain()
        self.assertEqual(len(result["refused"]), 1)
        self.assertEqual(self.tree(), [str(p.relative_to(self.root)) for p in sorted(self.root.rglob("retain-*.json"))])
        self.assertFalse((self.root / "documents").exists())
        self.assertFalse((self.root / "retrievals").exists())

    def test_md5_s3_a_different_length_is_a_mismatch_too(self):
        self.item["P2"]["routes"][0]["check"]["bytes"] = len(XLSX_B) + 1
        with self.assertRaises(RegistryRefused):
            check_route(self.item["P2"], self.item["P2"]["routes"][0], XLSX_B)

    def test_each_check_records_its_digest_source_and_scope(self):
        for name, data in (("synthetic-a.pdf", PDF_A), ("synthetic-b.xlsx", XLSX_B), ("synthetic-c.xls", XLS_C),
                           ("synthetic-e.pdf", PDF_E), ("synthetic-page.html", HTML_L)):
            self.put(name, data)
        self.run_retain()
        _, a = self.records(PDF_A)[0]
        self.assertEqual((a["check"]["kind"], a["check"]["digest"], a["check"]["reference_source"]),
                         ("sha1_ia", "sha1-base32", "the Internet Archive's capture index"))
        self.assertIn("20000102030405", a["check"]["scope"])
        self.assertIn("http://old.example.invalid/dir/synthetic-a.pdf", a["check"]["scope"])
        _, b = self.records(XLSX_B)[0]
        self.assertEqual((b["check"]["digest"], b["check"]["reference_source"]),
                         ("md5-hex", "the USGS S3 host's ETag, read by HEAD"))
        for text in ("single-part S3 object", self.item["P2"]["routes"][0]["url"], "2026-01-02", "2025-09-12", "AES256"):
            self.assertIn(text, b["check"]["scope"])
        self.assertEqual((b["host"], b["route"], b["retrieved_from"]),
                         ("usgs-s3", "primary", self.item["P2"]["routes"][0]["url"]))
        _, c = self.records(XLS_C)[0]
        self.assertEqual((c["check"]["kind"], c["host"]), ("sha1_ia_cross", "usgs-apps-archive"))
        _, e = self.records(PDF_E)[0]
        self.assertEqual((e["check"]["digest"], e["check"]["reference_source"]),
                         ("byte-count", "the archive listing the owner saved"))
        self.assertIn("synthetic-e.pdf", e["check"]["scope"])
        self.assertEqual(e["sha256"], sha(PDF_E))
        _, listing = self.records(HTML_L)[0]
        self.assertIsNone(listing["check"])
        self.assertEqual((listing["grade"], listing["issue_id"]), ("owner_only", None))

    def test_the_s3_etag_is_never_called_a_published_checksum(self):
        self.assertIn("not a checksum USGS publishes", registry.GRADE_TEXT["s3_etag"])
        for grade in registry.GRADES:
            self.assertNotIn("published_hash", grade)
            self.assertNotIn("published_hash", registry.GRADE_TEXT[grade])

    def test_sha1_ia_match_grades_archive_capture(self):
        self.put("synthetic-a.pdf", PDF_A)
        self.run_retain()
        (_, record), = self.records(PDF_A)
        self.assertEqual(record["grade"], "archive_capture")
        self.assertEqual(record["check"]["actual"], b32(PDF_A))

    def test_sha1_ia_mismatch_refuses(self):
        self.put("synthetic-a.pdf", PDF_A + b"x")
        self.assertEqual(len(self.run_retain()["refused"]), 1)
        self.assertFalse((self.root / "documents").exists())

    def test_sha1_ia_cross_mismatch_keeps_the_file_as_owner_only_with_the_check_false(self):
        self.item["P3"]["routes"][0]["check"]["value"] = b32(b"other")
        self.put("synthetic-c.xls", XLS_C)
        result = self.run_retain()
        self.assertEqual(result["refused"], [])
        (_, record), = self.records(XLS_C)
        self.assertEqual(record["grade"], "owner_only")
        self.assertIs(record["check"]["match"], False)
        self.assertTrue((self.root / "documents" / f"{sha(XLS_C)}.xls").exists())

    def test_a_mismatch_is_disclosed_and_never_upgraded(self):
        self.item["P3"]["routes"][0]["check"]["value"] = b32(b"other")
        self.put("synthetic-c.xls", XLS_C)
        self.run_retain()
        pairs = self.records(XLS_C)
        grade = document_grade(pairs)
        self.assertEqual((grade["grade"], grade["mismatches"]), ("owner_only", 1))
        self.assertEqual(grade["from"], [pairs[0][0]])
        self.assertEqual(pairs[0][1]["grade"], "owner_only")

    def test_bytes_listing_match_and_mismatch(self):
        self.put("synthetic-e.pdf", PDF_E)
        self.run_retain()
        (_, record), = self.records(PDF_E)
        self.assertEqual((record["grade"], record["check"]["expected"], record["check"]["actual"]),
                         ("listing_size", len(PDF_E), len(PDF_E)))
        with self.assertRaises(RegistryRefused):
            check_route(self.item["P5"], self.item["P5"]["routes"][0], PDF_E + b"x")

    def test_owner_only_says_not_independently_authenticated(self):
        self.assertEqual(registry.GRADE_TEXT["owner_only"],
                         "retained on the owner's download alone; not independently authenticated")
        for grade, text in registry.GRADE_TEXT.items():
            if grade != "owner_only":
                self.assertNotIn("authenticated", text)

    def test_grade_texts_are_verbatim(self):
        self.assertEqual(registry.GRADES, ("s3_etag", "archive_capture", "twin", "listing_size", "owner_only"))
        self.assertEqual(registry.GRADE_TEXT["listing_size"],
                         "the size matches the archive listing the owner saved; no hash was available")
        self.assertEqual(registry.GRADE_TEXT["archive_capture"],
                         "identical to the Internet Archive's capture of the original USGS address; a match to the "
                         "archive's copy")


class InboxTest(Base):
    def test_an_html_page_saved_as_a_spreadsheet_is_refused(self):
        self.put("synthetic-b.xlsx", ERROR_PAGE)
        before = (self.inbox / "synthetic-b.xlsx").read_bytes()
        result = self.run_retain()
        self.assertEqual(len(result["refused"]), 1)
        self.assertIn("not a xlsx", result["refused"][0]["why"])
        self.assertFalse((self.root / "documents").exists())
        self.assertEqual((self.inbox / "synthetic-b.xlsx").read_bytes(), before)

    def test_two_files_for_one_item_are_both_left(self):
        self.put("synthetic-b.xlsx", XLSX_B)
        self.put("synthetic-b (1).xlsx", XLSX_B)
        result = self.run_retain()
        self.assertEqual(sorted(r["file"] for r in result["refused"]), ["synthetic-b (1).xlsx", "synthetic-b.xlsx"])
        self.assertFalse((self.root / "documents").exists())
        self.assertNotIn("P2", result["missing"])
        self.assertEqual(sorted(p.name for p in self.inbox.iterdir()), ["synthetic-b (1).xlsx", "synthetic-b.xlsx"])

    def test_browser_suffixes_and_case_are_matched(self):
        items = [{"n": "P1", "file_name": "x.xlsx"}]
        for name in ("X (1).XLSX", "x(2).xlsx"):
            self.assertEqual(match_inbox([name], items), ({"P1": name}, [], []))
        self.assertEqual(match_inbox(["y.xlsx"], items), ({}, [], ["y.xlsx"]))

    def test_the_inbox_is_never_modified(self):
        self.put("synthetic-a.pdf", PDF_A)
        self.put("stray.txt", b"stray")
        self.put("synthetic-b.xlsx", ERROR_PAGE)
        snapshot = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.inbox.iterdir()}
        result = self.run_retain()
        self.assertEqual(result["unmatched"], ["stray.txt"])
        self.assertEqual({p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.inbox.iterdir()}, snapshot)

    def test_missing_items_are_reported(self):
        self.put("synthetic-a.pdf", PDF_A)
        self.assertEqual(self.run_retain()["missing"], ["P2", "P3", "P4", "P5", "L1"])


class RouteAndDateTest(Base):
    def test_the_fallback_route_is_recorded_when_named(self):
        self.put("synthetic-d.xlsx", XLSX_D)
        self.run_retain(routes={"P4": "fallback"})
        (_, record), = self.records(XLSX_D)
        self.assertEqual((record["route"], record["host"]), ("fallback", "web-archive"))
        self.assertEqual(record["retrieved_from"], self.item["P4"]["routes"][1]["url"])
        self.assertEqual(record["grade"], "archive_capture")

    def test_a_route_the_item_lacks_is_refused(self):
        self.put("synthetic-a.pdf", PDF_A)
        self.assertEqual(len(self.run_retain(routes={"P1": "fallback"})["refused"]), 1)

    def test_per_item_dates(self):
        self.put("synthetic-a.pdf", PDF_A)
        self.put("synthetic-b.xlsx", XLSX_B)
        self.run_retain(dates={"P2": date(2026, 1, 3)})
        self.assertEqual(self.records(PDF_A)[0][1]["downloaded_on"], "2026-01-04")
        self.assertEqual(self.records(XLSX_B)[0][1]["downloaded_on"], "2026-01-03")


class DuplicateTest(Base):
    def test_an_incomplete_saved_check_cannot_be_replaced_by_the_new_check(self):
        self.put("synthetic-a.pdf", PDF_A)
        first = self.run_retain()["retained"][0]
        path = self.root / first["record"]
        damaged = json.loads(path.read_bytes())
        del damaged["check"]["match"]
        path.write_bytes((json.dumps(damaged) + "\n").encode())
        result = self.run_retain(now=datetime(2026, 1, 6, tzinfo=timezone.utc))
        self.assertEqual([r["item"] for r in result["refused"]], ["P1"])
        self.assertEqual(result["already_recorded"], [])
        self.assertEqual(json.loads(path.read_bytes()), damaged)
        self.assertTrue(result["report_path"].is_file())

    def test_a_rerun_using_fallback_reports_the_stored_primary_and_its_mismatch(self):
        self.item["P3"]["routes"][0]["check"]["value"] = b32(b"different capture")
        self.put("synthetic-c.xls", XLS_C)
        first = self.run_retain()["retained"][0]
        path = self.root / first["record"]
        original = path.read_bytes()
        result = self.run_retain(routes={"P3": "fallback"}, now=datetime(2026, 1, 6, tzinfo=timezone.utc))
        expected = dict(first, record_written=False)
        self.assertEqual(expected["check"], {"kind": "sha1_ia_cross", "match": False})
        self.assertEqual(expected["grade"], "owner_only")
        self.assertEqual(result["already_recorded"], [expected])
        self.assertEqual(json.loads(result["report_path"].read_bytes())["already_recorded"], [expected])
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(len(self.records(XLS_C)), 1)

    def test_a_rerun_cannot_upgrade_a_recorded_fallback_to_s3(self):
        self.put("synthetic-d.xlsx", XLSX_D)
        first = self.run_retain(routes={"P4": "fallback"})["retained"][0]
        result = self.run_retain(now=datetime(2026, 1, 6, tzinfo=timezone.utc))
        self.assertEqual(result["already_recorded"], [dict(first, record_written=False)])
        self.assertEqual(document_grade(self.records(XLSX_D))["grade"], "archive_capture")

    def test_a_rerun_writes_nothing_for_a_record_that_exists(self):
        self.put("synthetic-b.xlsx", XLSX_B)
        first = self.run_retain()
        before = [p for p in self.tree() if "retain-" not in p]
        second = self.run_retain(now=datetime(2026, 1, 6, tzinfo=timezone.utc))
        self.assertEqual((len(first["retained"]), len(first["already_recorded"])), (1, 0))
        self.assertEqual((len(second["retained"]), len(second["already_recorded"])), (0, 1))
        self.assertEqual(second["already_recorded"][0]["record_written"], False)
        self.assertEqual([p for p in self.tree() if "retain-" not in p], before)
        self.assertEqual(len(list((self.root / "documents").iterdir())), 1)
        self.assertEqual([n for n, _ in self.records(XLSX_B)], ["synthetic-pilot-01-P2.json"])
        self.assertEqual(document_grade(self.records(XLSX_B))["grade"], "s3_etag")

    def test_the_same_bytes_under_another_approval_add_a_second_record_and_no_second_document(self):
        self.put("synthetic-b.xlsx", XLSX_B)
        self.run_retain()
        other = copy.deepcopy(self.cl)
        other["approval_id"] = "synthetic-pilot-02"
        result = self.run_retain(now=datetime(2026, 1, 6, tzinfo=timezone.utc), cl=other)
        self.assertEqual(len(result["already_recorded"]), 1)
        self.assertTrue(result["already_recorded"][0]["record_written"])
        self.assertEqual(len(list((self.root / "documents").iterdir())), 1)
        self.assertEqual([n for n, _ in self.records(XLSX_B)],
                         ["synthetic-pilot-01-P2.json", "synthetic-pilot-02-P2.json"])

    def test_two_routes_with_the_same_bytes_make_a_twin(self):
        self.item["P4"]["routes"][0]["check"] = None
        self.item["P4"]["routes"][1]["check"] = None
        self.put("synthetic-d.xlsx", XLSX_D)
        self.run_retain()
        other = copy.deepcopy(self.cl)
        other["approval_id"] = "synthetic-pilot-02"
        self.run_retain(routes={"P4": "fallback"}, now=datetime(2026, 1, 6, tzinfo=timezone.utc), cl=other)
        grade = document_grade(self.records(XLSX_D))
        self.assertEqual(grade["grade"], "twin")
        self.assertIn("not independent sources", grade["grade_text"])
        self.assertEqual(len(grade["from"]), 2)

    def test_same_address_and_two_web_archive_records_are_never_a_twin(self):
        def rec(url, host):
            return {"approval_id": "a", "checklist_item": "P", "route": "primary", "retrieved_from": url,
                    "host": host, "grade": "owner_only", "check": None}
        self.assertEqual(document_grade([rec("u", "usgs-s3"), rec("u", "usgs-s3")])["grade"], "owner_only")
        self.assertEqual(document_grade([rec("u", "web-archive"), rec("v", "web-archive")])["grade"], "owner_only")
        self.assertEqual(document_grade([rec("u", "web-archive"), rec("v", "usgs-page")])["grade"], "twin")

    def test_the_same_bytes_under_another_issue_are_refused(self):
        self.put("synthetic-b.xlsx", XLSX_B)
        self.run_retain()
        self.item["P4"]["routes"][0]["check"]["value"] = md5(XLSX_B)
        self.item["P4"]["routes"][0]["check"]["observed"]["etag"] = md5(XLSX_B)
        self.item["P4"]["routes"][0]["check"]["bytes"] = len(XLSX_B)
        (self.inbox / "synthetic-b.xlsx").unlink()
        self.put("synthetic-d.xlsx", XLSX_B)
        result = self.run_retain(now=datetime(2026, 1, 6, tzinfo=timezone.utc))
        self.assertEqual(len(result["refused"]), 1)
        self.assertIn("already retained under issue 2025-01", result["refused"][0]["why"])
        self.assertEqual(len(self.records(XLSX_B)), 1)


class InterruptionTest(Base):
    def test_a_document_without_its_record_is_completed_after_verification(self):
        self.put("synthetic-a.pdf", PDF_A)
        (self.root / "documents").mkdir(parents=True)
        (self.root / "documents" / f"{sha(PDF_A)}.pdf").write_bytes(PDF_A)
        result = self.run_retain()
        self.assertEqual(result["refused"], [])
        self.assertEqual(len(self.records(PDF_A)), 1)

    def test_a_document_that_does_not_hold_its_named_bytes_is_refused(self):
        self.put("synthetic-a.pdf", PDF_A)
        (self.root / "documents").mkdir(parents=True)
        (self.root / "documents" / f"{sha(PDF_A)}.pdf").write_bytes(b"%PDF-1.4 damaged")
        self.assertEqual(len(self.run_retain()["refused"]), 1)
        self.assertEqual(self.records(PDF_A), [])

    def test_a_record_without_its_document_is_refused(self):
        self.put("synthetic-a.pdf", PDF_A)
        self.run_retain()
        (self.root / "documents" / f"{sha(PDF_A)}.pdf").unlink()
        result = self.run_retain(now=datetime(2026, 1, 6, tzinfo=timezone.utc))
        self.assertEqual(len(result["refused"]), 1)
        self.assertEqual(len(self.records(PDF_A)), 1)
        self.assertFalse((self.root / "documents" / f"{sha(PDF_A)}.pdf").exists())


class SafetyTest(Base):
    def test_a_failed_write_removes_only_its_own_partial_document(self):
        self.put("synthetic-a.pdf", PDF_A)
        self.put("synthetic-b.xlsx", XLSX_B)
        stale = self.stale_temporary(XLSX_B)
        real_open = open

        def fail_after_one_byte(path, mode):
            handle = real_open(path, mode)
            if not path.name.startswith(f".tmp-{sha(PDF_A)}-"):
                return handle
            original_write = handle.write

            def partial_write(data):
                original_write(data[:1])
                raise OSError("synthetic write failure")

            handle.write = partial_write
            return handle

        with mock.patch.object(registry, "open", fail_after_one_byte, create=True):
            result = self.run_retain()
        report = json.loads(result["report_path"].read_bytes())
        self.assertEqual([r["item"] for r in report["refused"]], ["P1"])
        self.assertIn("synthetic write failure", report["refused"][0]["why"])
        self.assertEqual([r["item"] for r in report["retained"]], ["P2"])
        self.assertEqual(self.records(PDF_A), [])
        self.assertEqual(list((self.root / "documents").glob(".tmp-*")), [stale])
        self.assertEqual(stale.read_bytes(), b"left from an earlier run")

    def stale_temporary(self, data):
        directory = self.root / "documents"
        directory.mkdir(parents=True)
        path = directory / f".tmp-{sha(data)}-4242-777"
        path.write_bytes(b"left from an earlier run")
        return path

    def test_a_stale_temporary_file_survives_a_run_and_is_reported(self):
        self.put("synthetic-a.pdf", PDF_A)
        self.put("synthetic-b.xlsx", XLSX_B)
        stale = self.stale_temporary(PDF_A)
        with mock.patch.object(registry.os, "getpid", return_value=4242), \
                mock.patch.object(registry.time, "time_ns", return_value=777):
            result = self.run_retain()
        self.assertEqual(stale.read_bytes(), b"left from an earlier run")
        self.assertEqual([r["item"] for r in result["refused"]], ["P1"])
        why = result["refused"][0]["why"]
        for text in ("earlier interrupted run", "left in place", "by hand"):
            self.assertIn(text, why)
        self.assertEqual(self.records(PDF_A), [])
        self.assertEqual(len(self.records(XLSX_B)), 1)  # the other item is still retained
        self.assertTrue(result["report_path"].is_file())
        self.assertEqual(len(json.loads(result["report_path"].read_bytes())["refused"]), 1)

    def test_the_temporary_name_is_unique_to_the_call(self):
        self.put("synthetic-a.pdf", PDF_A)
        seen = []
        real = open

        def spy(path, mode):
            seen.append(path.name)
            return real(path, mode)
        with mock.patch.object(registry, "open", spy, create=True):
            self.run_retain()
        temporary = [n for n in seen if n.startswith(".tmp-")]
        self.assertEqual(len(temporary), 1)
        self.assertRegex(temporary[0], r"^\.tmp-[0-9a-f]{64}-[0-9]+-[0-9]+$")

    def test_an_unreadable_inbox_file_refuses_that_item_only_and_the_report_is_written(self):
        self.put("synthetic-a.pdf", PDF_A)
        self.put("synthetic-b.xlsx", XLSX_B)
        real = Path.read_bytes

        def read_bytes(path):
            if path.name == "synthetic-a.pdf":
                raise PermissionError("denied (synthetic)")
            return real(path)
        with mock.patch.object(Path, "read_bytes", read_bytes):
            result = self.run_retain()
        self.assertEqual([r["item"] for r in result["refused"]], ["P1"])
        self.assertIn("denied (synthetic)", result["refused"][0]["why"])
        self.assertEqual(len(self.records(XLSX_B)), 1)
        report = json.loads(result["report_path"].read_bytes())
        self.assertEqual(len(report["refused"]), 1)
        self.assertEqual(len(report["retained"]), 1)

    def test_a_root_that_is_the_inbox_or_inside_it_is_refused(self):
        self.put("synthetic-a.pdf", PDF_A)
        before = sorted(p.name for p in self.inbox.iterdir())
        for root in (self.inbox, self.inbox / "registry"):
            with self.assertRaises(RegistryRefused):
                retain(self.inbox, root, self.cl, {}, {}, DAY, NOW)
        self.assertEqual(sorted(p.name for p in self.inbox.iterdir()), before)

    def test_the_report_and_the_entries_disclose_each_check(self):
        self.item["P3"]["routes"][0]["check"]["value"] = b32(b"other")
        self.put("synthetic-c.xls", XLS_C)
        self.put("synthetic-b.xlsx", XLSX_B)
        self.put("synthetic-page.html", HTML_L)
        result = self.run_retain()
        report = json.loads(result["report_path"].read_bytes())
        entries = {e["item"]: e for e in report["retained"]}
        self.assertEqual(entries["P3"]["check"], {"kind": "sha1_ia_cross", "match": False})
        self.assertEqual(entries["P3"]["grade"], "owner_only")
        self.assertEqual(entries["P2"]["check"], {"kind": "md5_s3", "match": True})
        self.assertIsNone(entries["L1"]["check"])
        again = self.run_retain(now=datetime(2026, 1, 6, tzinfo=timezone.utc))
        self.assertEqual({e["item"]: e["check"] for e in again["already_recorded"]}["P3"],
                         {"kind": "sha1_ia_cross", "match": False})


class FilesTest(Base):
    def test_the_retrieval_record_has_exactly_its_keys_and_is_lf(self):
        self.put("synthetic-b.xlsx", XLSX_B)
        self.run_retain()
        path = next((self.root / "retrievals" / sha(XLSX_B)).iterdir())
        raw = path.read_bytes()
        self.assertNotIn(b"\r", raw)
        self.assertTrue(raw.endswith(b"}\n"))
        record = json.loads(raw)
        self.assertEqual(set(record), set(registry._RECORD_KEYS))
        self.assertEqual(record["version"], "metals-history-retrieval-0.1")
        self.assertEqual(record["doc_id"], record["sha256"])
        self.assertEqual(record["retained_at"], "2026-01-05T10:11:12Z")
        self.assertEqual(record["checklist_sha256"], canonical_sha256(self.cl))
        self.assertEqual(record["md5"], md5(XLSX_B))
        self.assertEqual(record["sha1_base32"], b32(XLSX_B))
        self.assertEqual(record["grade_text"], registry.GRADE_TEXT["s3_etag"])

    def test_each_run_writes_one_acquisition_report(self):
        self.put("synthetic-a.pdf", PDF_A)
        self.put("stray.txt", b"x")
        result = self.run_retain()
        self.run_retain(now=datetime(2026, 1, 6, 1, 2, 3, tzinfo=timezone.utc))
        reports = sorted((self.root / "acquisitions" / "synthetic-pilot-01").iterdir())
        self.assertEqual([p.name for p in reports], ["retain-20260105T101112Z.json", "retain-20260106T010203Z.json"])
        self.assertEqual(result["report_path"], reports[0])
        report = json.loads(reports[0].read_bytes())
        self.assertEqual(report["version"], "metals-history-acquisition-0.1")
        self.assertEqual(report["checklist_sha256"], canonical_sha256(self.cl))
        self.assertEqual(report["unmatched"], ["stray.txt"])
        self.assertEqual(report["missing"], ["P2", "P3", "P4", "P5", "L1"])
        self.assertEqual(len(report["retained"]), 1)

    def test_a_second_run_in_the_same_second_changes_nothing(self):
        self.put("synthetic-a.pdf", PDF_A)
        self.run_retain()
        before = self.tree()
        with self.assertRaises(RegistryRefused):
            self.run_retain()
        self.assertEqual(self.tree(), before)

    def test_the_module_imports_no_network_library(self):
        tree = ast.parse(Path(registry.__file__).read_text(encoding="utf-8"))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                names.add(node.module)
        self.assertFalse(names & {"httpx", "urllib.request", "http.client", "socket", "ssl"})


if __name__ == "__main__":
    unittest.main()
