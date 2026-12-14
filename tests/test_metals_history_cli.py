"""Tests for the metals-history command line. SYNTHETIC inventories, checklists and bytes in temporary folders only."""
import base64
import contextlib
import hashlib
import io
import json
import socket
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from second_order import metals_history_cli as cli
from tests.metals_history_fakes import coverage_inventory, coverage_issue, fake_checklist, fake_inventory, record_bytes

PDF_A = b"%PDF-1.4 synthetic a"
XLSX_B = b"PK\x03\x04 synthetic b"
XLS_C = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1 synthetic c"
HTML_L = b"<!DOCTYPE html><html><body>synthetic listing</body></html>"
BASE = datetime(2026, 1, 5, 10, 0, 0, tzinfo=timezone.utc)
ROOT = Path(__file__).resolve().parent.parent


def b32(data):
    return base64.b32encode(hashlib.sha1(data).digest()).decode()


def md5(data):
    return hashlib.md5(data).hexdigest()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def make_checklist(cross_value=None):
    cl = fake_checklist()
    items = {i["n"]: i for i in cl["items"]}
    items["P1"]["routes"][0]["check"]["value"] = b32(PDF_A)
    check = items["P2"]["routes"][0]["check"]
    check.update(value=md5(XLSX_B), bytes=len(XLSX_B))
    check["observed"]["etag"] = md5(XLSX_B)
    items["P3"]["routes"][0]["check"]["value"] = cross_value or b32(XLS_C)
    items["P3"]["routes"][1]["check"]["value"] = b32(XLS_C)
    return cl


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.inbox = self.tmp / "inbox"
        self.root = self.tmp / "registry"
        self.inbox.mkdir()
        self.checklists = self.tmp / "checklists"
        self.checklists.mkdir()
        self.enterContext(mock.patch.object(cli, "CHECKLISTS", self.checklists))
        self.clock = 0

    def write(self, name, obj):
        path = self.tmp / name
        path.write_bytes(record_bytes(obj))
        return path

    def now(self):
        self.clock += 1
        return BASE + timedelta(seconds=self.clock)

    def run_cli(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = cli.main(list(argv), now=self.now())
        return code, out.getvalue()

    def run_cli_err(self, *argv):
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = cli.main(list(argv), now=self.now())
        return code, err.getvalue()

    def retain_args(self, checklist, *extra):
        path = self.write("checklists/checklist.json", checklist)
        return ["retain", "--checklist", str(path), "--inbox", str(self.inbox), "--root", str(self.root),
                "--downloaded-on", "2026-01-04", *extra]

    def put_all(self):
        for name, data in (("synthetic-a.pdf", PDF_A), ("synthetic-b.xlsx", XLSX_B), ("synthetic-c.xls", XLS_C),
                           ("synthetic-page.html", HTML_L)):
            (self.inbox / name).write_bytes(data)

    def tree(self):
        if not self.root.exists():
            return []
        return sorted((str(p.relative_to(self.root)), p.read_bytes()) for p in self.root.rglob("*") if p.is_file())


class RetainTest(Base):
    def test_rerun_prints_the_original_route_and_disclosed_mismatch(self):
        self.put_all()
        args = self.retain_args(make_checklist(cross_value="C" * 32))
        self.assertEqual(self.run_cli(*args)[0], 0)
        code, out = self.run_cli(*args, "--route", "P3=fallback")
        self.assertEqual(code, 0, out)
        self.assertIn("primary  owner_only (sha1_ia_cross did not match; record already existed)", out)

    def test_retain_exit_codes(self):
        self.put_all()
        code, out = self.run_cli(*self.retain_args(make_checklist()))
        self.assertEqual(code, 0, out)
        self.assertIn("retained", out)
        self.assertIn("acquisitions", out)
        # a second run records nothing new and is still clean
        code, out = self.run_cli(*self.retain_args(make_checklist()))
        self.assertEqual(code, 0, out)
        self.assertIn("already recorded", out)

    def test_retain_exit_code_one_for_missing_or_refused(self):
        (self.inbox / "synthetic-a.pdf").write_bytes(PDF_A)
        code, out = self.run_cli(*self.retain_args(make_checklist()))
        self.assertEqual(code, 1)
        self.assertIn("missing", out)
        self.assertIn("P2", out)
        (self.inbox / "synthetic-b.xlsx").write_bytes(XLSX_B + b"x")  # wrong MD5: refused
        (self.inbox / "synthetic-c.xls").write_bytes(XLS_C)
        (self.inbox / "synthetic-page.html").write_bytes(HTML_L)
        code, out = self.run_cli(*self.retain_args(make_checklist()))
        self.assertEqual(code, 1)
        self.assertIn("refused", out)
        self.assertIn("synthetic-b.xlsx", out)

    def test_retain_prints_what_each_check_said(self):
        self.put_all()
        code, out = self.run_cli(*self.retain_args(make_checklist(cross_value="C" * 32)))
        self.assertEqual(code, 0, out)
        self.assertIn("owner_only (sha1_ia_cross did not match; recorded)", out)
        self.assertIn("s3_etag (md5_s3 matched; recorded)", out)
        self.assertIn("owner_only (no check was available; recorded)", out)
        code, out = self.run_cli(*self.retain_args(make_checklist(cross_value="C" * 32)))
        self.assertIn("owner_only (sha1_ia_cross did not match; record already existed)", out)

    def test_retain_refuses_a_root_inside_the_inbox(self):
        self.put_all()
        args = self.retain_args(make_checklist())
        args[args.index("--root") + 1] = str(self.inbox / "registry")
        code, out = self.run_cli(*args)
        self.assertEqual(code, 1)
        self.assertIn("refused", out)
        self.assertFalse((self.inbox / "registry").exists())

    def test_a_refused_checklist_prints_refused_and_exits_two(self):
        bad = make_checklist()
        bad["approval_id"] = "../x"
        code, err = self.run_cli_err(*self.retain_args(bad))
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("refused: "), err)
        self.assertNotIn("usage error", err)

    def test_retain_exit_code_two_for_usage_errors(self):
        self.assertEqual(self.run_cli("retain")[0], 2)
        self.assertEqual(self.run_cli()[0], 2)
        self.assertEqual(self.run_cli("frobnicate")[0], 2)
        args = self.retain_args(make_checklist())
        self.assertEqual(self.run_cli(*args, "--route", "P1")[0], 2)
        self.assertEqual(self.run_cli(*args, "--route", "P1=secondary")[0], 2)
        self.assertEqual(self.run_cli(*args, "--route", "P9=primary")[0], 2)
        self.assertEqual(self.run_cli(*args, "--downloaded", "P1=2026-13-40")[0], 2)
        self.assertEqual(self.run_cli(*args, "--downloaded", "P9=2026-01-01")[0], 2)
        bad = list(args)
        bad[bad.index("--downloaded-on") + 1] = "yesterday"
        self.assertEqual(self.run_cli(*bad)[0], 2)
        self.assertEqual(self.tree(), [])

    def test_root_has_no_default(self):
        args = self.retain_args(make_checklist())
        i = args.index("--root")
        self.assertEqual(self.run_cli(*(args[:i] + args[i + 2:]))[0], 2)
        self.assertEqual(self.run_cli("status")[0], 2)

    def test_route_and_date_options(self):
        self.put_all()
        code, out = self.run_cli(*self.retain_args(
            make_checklist(), "--route", "P3=fallback", "--downloaded", "P3=2026-01-02"))
        self.assertEqual(code, 0, out)
        records = {}
        for path in (self.root / "retrievals").glob("*/*.json"):
            record = json.loads(path.read_text(encoding="utf-8"))
            records[record["checklist_item"]] = record
        self.assertEqual(records["P3"]["route"], "fallback")
        self.assertEqual(records["P3"]["downloaded_on"], "2026-01-02")
        self.assertEqual(records["P1"]["route"], "primary")
        self.assertEqual(records["P1"]["downloaded_on"], "2026-01-04")

    def test_retain_makes_no_network_call(self):
        self.put_all()

        def boom(*args, **kwargs):
            raise AssertionError("a socket was opened")

        with mock.patch.object(socket, "socket", boom):
            code, out = self.run_cli(*self.retain_args(make_checklist()))
        self.assertEqual(code, 0, out)

    def test_importing_the_cli_loads_no_network_module(self):
        code = ("import sys\nimport second_order.metals_history_cli\n"
                "names = ['httpx', 'urllib.request', 'http.client', 'socket', 'ssl', 'xlrd']\n"
                "print([n for n in names if n in sys.modules])\n")
        # -S: this machine's site-packages (.pth files) preload some of these modules before any import of ours
        result = subprocess.run([sys.executable, "-S", "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout.strip(), "[]")


class StatusTest(Base):
    def test_status_counts_by_derived_grade(self):
        self.put_all()
        self.assertEqual(self.run_cli(*self.retain_args(make_checklist()))[0], 0)
        before = self.tree()
        code, out = self.run_cli("status", "--root", str(self.root))
        self.assertEqual(code, 0, out)
        self.assertIn("documents: 4", out)
        self.assertIn("grade s3_etag: 1", out)
        self.assertIn("grade archive_capture: 2", out)
        self.assertIn("grade owner_only: 1", out)
        self.assertIn("host usgs-s3: 1", out)
        self.assertIn("host web-archive: 1", out)
        self.assertIn("approval synthetic-pilot-01: 4", out)
        self.assertIn("synthetic-b.xlsx  " + sha(XLSX_B)[:12] + "  s3_etag", out)
        self.assertEqual(self.tree(), before)  # status writes nothing

    def test_status_shows_the_basis_and_mismatches(self):
        self.put_all()
        wrong = "C" * 32
        self.assertEqual(self.run_cli(*self.retain_args(make_checklist(cross_value=wrong)))[0], 0)
        code, out = self.run_cli("status", "--root", str(self.root))
        self.assertEqual(code, 0, out)
        line = next(l for l in out.splitlines() if "synthetic-c.xls" in l)
        self.assertIn(sha(XLS_C)[:12], line)
        self.assertIn("owner_only", line)
        self.assertIn("from ", line)
        self.assertIn("retrievals", line)
        self.assertIn("mismatches 1", line)
        clean = next(l for l in out.splitlines() if "synthetic-b.xlsx" in l)
        self.assertIn("from ", clean)
        self.assertNotIn("mismatch", clean)
        self.assertNotIn("published_hash", out)
        for text in out.splitlines():
            if "authenticated" in text:
                self.assertIn("not independently", text)

    def test_status_lists_what_needs_attention_and_changes_nothing(self):
        self.put_all()
        self.assertEqual(self.run_cli(*self.retain_args(make_checklist()))[0], 0)
        code, out = self.run_cli("status", "--root", str(self.root))
        self.assertNotIn("needs attention", out)
        documents = self.root / "documents"
        (documents / f"{sha(PDF_A)}.pdf").unlink()  # records without their document
        (documents / f"{'d' * 64}.pdf").write_bytes(b"%PDF-1.4 orphan")  # a document without a record
        (documents / f".tmp-{sha(XLSX_B)}-1-2").write_bytes(b"left")  # a leftover temporary file
        before = self.tree()
        code, out = self.run_cli("status", "--root", str(self.root))
        self.assertEqual(code, 0, out)
        self.assertIn("needs attention: 3", out)
        self.assertIn(f"retrieval records without their document: {sha(PDF_A)[:12]}", out)
        self.assertIn(f"document without a retrieval record: {'d' * 12}", out)
        self.assertIn(f"leftover temporary file: documents/.tmp-{sha(XLSX_B)}-1-2", out)
        self.assertEqual(self.tree(), before)

    def test_status_of_an_empty_registry(self):
        code, out = self.run_cli("status", "--root", str(self.root))
        self.assertEqual(code, 0, out)
        self.assertIn("documents: 0", out)
        self.assertFalse(self.root.exists())


def monthly_inventory(first_year, first_month, last_year, last_month, evidence="V-head", host="usgs-s3"):
    issues = []
    year, month = first_year, first_month
    s3 = "https://d9-wret.s3.us-west-2.amazonaws.com/assets/x/"
    while (year, month) <= (last_year, last_month):
        issue = coverage_issue("%04d-%02d" % (year, month), fmt="pdf")
        name = issue["files"][0]["file_name"]
        issue["files"][0]["original_url"] = s3 + name
        issue["files"][0]["hosts"] = [{"host": host, "evidence": evidence, "capture": None}]
        issues.append(issue)
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return coverage_inventory(issues)


class CoverageTest(Base):
    def test_coverage_never_counts_a_missing_or_replaced_document(self):
        self.put_all()
        self.assertEqual(self.run_cli(*self.retain_args(make_checklist()))[0], 0)
        document = self.root / "documents" / (sha(PDF_A) + ".pdf")
        inventory = monthly_inventory(2000, 1, 2000, 1)
        for data in (b"%PDF-1.4 tampered", None):
            if data:
                document.write_bytes(data)
            else:
                document.unlink()
            before = self.tree()
            self.assertEqual(self.coverage(inventory, "--root", str(self.root))[0], 2)
            self.assertEqual(self.tree(), before)

    def test_status_coverage_and_reruns_refuse_tampered_provenance(self):
        self.put_all()
        args = self.retain_args(make_checklist())
        self.assertEqual(self.run_cli(*args)[0], 0)
        path = next((self.root / "retrievals" / sha(PDF_A)).glob("*.json"))
        original = json.loads(path.read_bytes())
        for field, value in (("grade", "s3_etag"), ("issue_id", "2000-02"), ("bytes", True),
                             ("checklist_sha256", "a" * 64), ("unknown", False), ("check", None),
                             ("retrieved_from", "https://www.usgs.gov/fake"), ("downloaded_on", "2026-02-30"),
                             ("retained_at", "yesterday"), ("checklist_item", [])):
            with self.subTest(field=field):
                path.write_bytes(record_bytes({**original, field: value}))
                before = self.tree()
                self.assertEqual(self.run_cli("status", "--root", str(self.root))[0], 1)
                self.assertEqual(self.coverage(monthly_inventory(2000, 1, 2000, 2), "--root", str(self.root))[0], 2)
                self.assertEqual(self.tree(), before)
                self.assertEqual(self.run_cli(*args)[0], 1)

    def test_inventory_counts_are_by_issue_and_pins_cannot_be_substituted(self):
        content = ROOT / "content" / "metals-history"
        inventory = json.loads((content / "inventory" / "usgs-mis-copper.json").read_bytes())
        code, out = self.coverage(inventory)
        self.assertEqual(code, 0)
        self.assertIn("303 issues, 262 with route evidence, 41 unresolved", out)
        self.assertIn("29 unestablished months, 3 not posted", out)
        self.assertIn("no monthly observations verified", out)
        inventory["read_on"] = "2026-12-12"
        self.assertEqual(self.coverage(inventory)[0], 2)
        checklist = json.loads((content / "checklists" / "copper-mis-pilot-01.json").read_bytes())
        checklist["items"][2]["routes"][0]["check"] = None
        self.assertEqual(self.run_cli(*self.retain_args(checklist))[0], 2)
        self.assertFalse(self.root.exists())

    def test_committed_listing_is_held_separately_from_issues(self):
        directory = ROOT / "content" / "metals-history" / "checklists"
        path = directory / "copper-mis-pilot-01.json"
        listing = json.loads(path.read_bytes())["items"][0]
        (self.inbox / listing["file_name"]).write_bytes(HTML_L)
        with mock.patch.object(cli, "CHECKLISTS", directory):
            code, out = self.run_cli("retain", "--checklist", str(path), "--inbox", str(self.inbox),
                                     "--root", str(self.root), "--downloaded-on", "2026-01-04")
            self.assertEqual(code, 1)  # ten missing items
            self.assertIn("retained: 1", out)
            self.assertIn("documents: 1", self.run_cli("status", "--root", str(self.root))[1])
            inventory = directory.parent / "inventory" / "usgs-mis-copper.json"
            code, out = self.run_cli("coverage", "--inventory", str(inventory), "--root", str(self.root))
            self.assertEqual(code, 0)
            self.assertIn("retained issues: 0", out)

    def test_owner_only_mismatches_are_held_but_disclosed_separately(self):
        self.put_all()
        self.assertEqual(self.run_cli(*self.retain_args(make_checklist(cross_value="C" * 32)))[0], 0)
        issue = coverage_issue("2009-01/2009-06")
        issue["files"][0]["hosts"] = [{"host": "web-archive", "evidence": "V-cap", "capture": None}]
        inv = coverage_inventory([issue])
        code, out = self.coverage(inv, "--root", str(self.root))
        self.assertEqual(code, 0, out)
        self.assertIn("retained issues: 1", out)
        self.assertIn("owner_only: 2009-01/2009-06", out)
        self.assertIn("disclosed mismatches: 1", out)

    def coverage(self, inventory, *extra):
        path = self.write("inventory.json", inventory)
        return self.run_cli("coverage", "--inventory", str(path), *extra)

    def test_coverage_prints_the_latest_lane_verdict(self):
        code, out = self.coverage(monthly_inventory(2005, 1, 2025, 9))
        self.assertEqual(code, 0, out)
        self.assertIn("isolated_parallels_only", out)
        self.assertIn("[14,15,15,15,15,15,15,15,15,14,14,14]", out)
        self.assertIn("not a go/no-go decision", out)
        code, out = self.coverage(monthly_inventory(2004, 1, 2025, 9))
        self.assertEqual(code, 0, out)
        self.assertIn("verdict: full", out)
        self.assertNotIn("isolated_parallels_only", out)

    def test_coverage_labels_the_lanes(self):
        code, out = self.coverage(monthly_inventory(2005, 1, 2025, 9))
        lines = out.splitlines()
        self.assertTrue(any("latest" in l and "reference" in l for l in lines))
        self.assertTrue(any("first_published" in l and "separate; never matched on" in l for l in lines))
        self.assertTrue(any("January-reprint" in l and "feasibility only: not an engine lane; "
                                                        "no parity with latest assumed" in l for l in lines))
        order = [out.index(k) for k in ("latest lane", "eligible years", "first_published lane", "January-reprint",
                                        "unknown windows", "rule-2019")]
        self.assertEqual(order, sorted(order))

    def test_coverage_retrievable_rules(self):
        # evidence L is never a verified route: nothing is held, the months are not established
        code, out = self.coverage(monthly_inventory(2005, 1, 2025, 9, evidence="L"))
        self.assertEqual(code, 0, out)
        self.assertIn("stocks: held 0", out)
        self.assertNotIn("verdict: full", out)
        # V-cap counts on web-archive only
        code, out = self.coverage(monthly_inventory(2004, 1, 2025, 9, evidence="V-cap", host="web-archive"))
        self.assertIn("verdict: full", out)
        code, out = self.coverage(monthly_inventory(2004, 1, 2025, 9, evidence="V-cap", host="usgs-s3"))
        self.assertIn("stocks: held 0", out)

    def test_coverage_with_root_counts_held_documents(self):
        # P1 (issue 2000-01) and P2 (issue 2025-01) are retained; issue 2000-02 has a verified route but no document
        self.put_all()
        self.assertEqual(self.run_cli(*self.retain_args(make_checklist()))[0], 0)
        inventory = monthly_inventory(2000, 1, 2000, 2)
        inventory["issues"].extend(monthly_inventory(2025, 1, 2025, 1)["issues"])
        before = self.tree()
        code, out = self.coverage(inventory, "--root", str(self.root))
        self.assertEqual(code, 0, out)
        self.assertIn("retrievable: a retrieval record under the root", out)
        latest = out.split("first_published lane")[0]
        # 2000-02 is not held, and it is the latest printer of 1999-02..2000-02 (stocks) and 1999-03..2000-02 (use)
        self.assertIn("  stocks: held 14, not established 13 (1999-02..2000-02)", latest)
        self.assertIn("  use: held 15, not established 12 (1999-03..2000-02)", latest)
        # without the root every issue has a verified route, so nothing is missing
        code, plain = self.coverage(inventory)
        self.assertIn("retrievable: a verified route", plain)
        plain_latest = plain.split("first_published lane")[0]
        self.assertIn("  stocks: held 27, not established 0 (none)", plain_latest)
        self.assertIn("  use: held 27, not established 0 (none)", plain_latest)
        self.assertEqual(self.tree(), before)  # coverage writes nothing

    def test_coverage_refuses_a_missing_root_and_a_refused_inventory(self):
        path = self.write("inventory.json", monthly_inventory(2005, 1, 2025, 9))
        code, err = self.run_cli_err("coverage", "--inventory", str(path), "--root", str(self.tmp / "nowhere"))
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("refused: "), err)
        self.assertIn("nowhere", err)
        bad = monthly_inventory(2005, 1, 2005, 2)
        bad["issues"][0]["printed"] = {}
        path = self.write("bad.json", bad)
        code, err = self.run_cli_err("coverage", "--inventory", str(path))
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("refused: "), err)

    def test_coverage_options_name_their_assumptions(self):
        inventory = monthly_inventory(2005, 1, 2025, 9)
        code, out = self.coverage(inventory, "--last", "2025-06", "--break", "2015-03", "--break", "2010-01")
        self.assertEqual(code, 0, out)
        self.assertIn("last month 2025-06", out)
        self.assertIn("breaks 2010-01, 2015-03", out)
        code, out = self.coverage(inventory, "--assume-combined", "months")
        self.assertIn("assuming combined issues print months", out)
        self.assertEqual(self.coverage(inventory, "--last", "June")[0], 2)
        self.assertEqual(self.coverage(inventory, "--break", "2015-13")[0], 2)
        self.assertEqual(self.coverage(inventory, "--assume-combined", "all")[0], 2)

    def test_coverage_texts_never_overclaim(self):
        code, out = self.coverage(monthly_inventory(2005, 1, 2025, 9))
        self.assertNotIn("published_hash", out)
        for text in out.splitlines():
            if "authenticated" in text:
                self.assertIn("not independently", text)
