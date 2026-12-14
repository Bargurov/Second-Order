"""Behavioural tests of the stored analogue reports: write-once, id verified on read, earlier against current.

Every folder is a temporary directory; nothing is written to data/. Reports are real `analyse` output on small
SYNTHETIC tables.
"""
import copy
from datetime import date
import json
from pathlib import Path
import tempfile
import time
import unittest

from second_order.analogue_core_contract import CoreRefused
from second_order.analogue_core_report import analyse
from second_order.analogue_records import store, stored_for
from test_analogue_core_report import TARGET, TICK_METHOD, TICKS, tick_world

PERSONAL = frozenset({"open", "personal_research_use"})


def report_for(series=None, **kwargs) -> dict:
    states, outcomes = tick_world(series=series)
    return analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET, **kwargs)


class Stored(unittest.TestCase):
    def folder(self) -> Path:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return Path(directory.name)

    def test_storing_twice_reuses_the_record(self):
        folder, report = self.folder(), report_for()
        first = store(report, folder)
        self.assertEqual(first, {"created": True, "report_id": report["report_id"]})
        path = folder / (report["report_id"] + ".json")
        before, stamp = path.read_bytes(), path.stat().st_mtime_ns
        time.sleep(0.05)
        second = store(copy.deepcopy(report), folder)
        self.assertEqual(second, {"created": False, "report_id": report["report_id"]})
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(path.stat().st_mtime_ns, stamp)
        self.assertEqual([p.name for p in folder.iterdir()], [path.name])  # no temporary file is left behind
        self.assertEqual(json.loads(before), report)

    def test_a_stored_file_is_utf8_with_lf_endings(self):
        folder, report = self.folder(), report_for()
        store(report, folder)
        raw = (folder / (report["report_id"] + ".json")).read_bytes()
        self.assertEqual(raw.count(b"\r"), 0)
        self.assertTrue(raw.endswith(b"\n"))
        raw.decode("utf-8")

    def test_the_folder_is_created_and_a_tampered_report_is_not_stored(self):
        folder, report = self.folder() / "nested" / "reports", report_for()
        self.assertTrue(store(report, folder)["created"])
        forged = copy.deepcopy(report)
        forged["lines"] = ["changed"]
        with self.assertRaises(CoreRefused):
            store(forged, folder)
        self.assertEqual(len(list(folder.iterdir())), 1)

    def test_a_file_whose_name_is_not_its_id_is_refused(self):
        folder, report = self.folder(), report_for()
        store(report, folder)
        good = folder / (report["report_id"] + ".json")
        renamed = folder / ("b" * 64 + ".json")
        good.rename(renamed)
        with self.assertRaises(CoreRefused) as caught:
            stored_for(report["method"]["method_id"], TARGET, folder, report)
        self.assertIn(renamed.name, str(caught.exception))

    def test_a_file_whose_content_does_not_hash_to_its_id_is_refused(self):
        folder, report = self.folder(), report_for()
        store(report, folder)
        path = folder / (report["report_id"] + ".json")
        edited = json.loads(path.read_text(encoding="utf-8"))
        edited["lines"] = ["edited after the fact"]
        path.write_bytes(json.dumps(edited).encode("utf-8"))
        with self.assertRaises(CoreRefused) as caught:
            stored_for(report["method"]["method_id"], TARGET, folder, report)
        self.assertIn(path.name, str(caught.exception))

    def test_an_earlier_input_digest_is_labelled_earlier_and_kept(self):
        folder = self.folder()
        old = report_for()
        new = report_for(series=lambda k: k / 1000)
        self.assertNotEqual(old["inputs"]["outcomes"]["digest"], new["inputs"]["outcomes"]["digest"])
        self.assertNotEqual(old["report_id"], new["report_id"])
        store(old, folder)
        store(new, folder)
        found = stored_for(new["method"]["method_id"], TARGET, folder, new)
        standing = {item["report_id"]: item["standing"] for item in found}
        self.assertEqual(standing, {old["report_id"]: "earlier", new["report_id"]: "current"})
        kept = {item["report_id"]: item["report"] for item in found}
        self.assertEqual(kept[old["report_id"]], old)

    def test_method_hash_engine_and_domain_digests_each_make_a_report_earlier(self):
        folder, base = self.folder(), report_for()

        def reseal(report):
            from second_order.analogue_core_method import canonical_sha256
            report = copy.deepcopy(report)
            report.pop("report_id")
            report["report_id"] = canonical_sha256(report)
            return report
        variants = {}
        for name in ("method", "engine", "meta", "missing"):
            variant = copy.deepcopy(base)
            if name == "method":
                variant["method"]["sha256"] = "0" * 64
            elif name == "engine":
                variant["engine"] = "analogue-core-0.9"
            elif name == "meta":
                variant["inputs"]["series"] = {"digest": "1" * 64}
            else:
                variant["inputs"]["states"].pop("digest")
            variant = reseal(variant)
            variants[variant["report_id"]] = name
            store(variant, folder)
        store(base, folder)
        current = copy.deepcopy(base)
        current["inputs"]["series"] = {"digest": "2" * 64}
        found = {item["report_id"]: item["standing"] for item in stored_for(base["method"]["method_id"], TARGET,
                                                                            folder, current)}
        self.assertEqual(found[base["report_id"]], "earlier")  # current has a digest the stored one lacks
        for report_id in variants:
            self.assertEqual(found[report_id], "earlier")
        again = {item["report_id"]: item["standing"] for item in stored_for(base["method"]["method_id"], TARGET,
                                                                           folder, base)}
        self.assertEqual(again[base["report_id"]], "current")

    def test_only_the_method_and_the_target_asked_for_are_returned(self):
        folder, report = self.folder(), report_for()
        store(report, folder)
        method_id = report["method"]["method_id"]
        self.assertEqual(len(stored_for(method_id, TARGET, folder, report)), 1)
        self.assertEqual(stored_for("another-method", TARGET, folder, report), [])
        self.assertEqual(stored_for(method_id, date(2000, 1, 1), folder, report), [])
        self.assertEqual(stored_for(method_id, TARGET, folder / "none", report), [])

    def test_a_withheld_report_has_no_target_and_is_stored_but_not_matched(self):
        folder = self.folder()
        withheld = report_for(audience="public", use_scope=PERSONAL)
        self.assertNotIn("target", withheld)
        self.assertTrue(store(withheld, folder)["created"])
        self.assertFalse(store(withheld, folder)["created"])
        self.assertEqual(stored_for(withheld["method"]["method_id"], TARGET, folder, withheld), [])

    def test_stored_reports_keep_their_use_scope_and_audience(self):
        folder = self.folder()
        owner = report_for(use_scope=PERSONAL)
        public = report_for(audience="public", use_scope=PERSONAL)
        for report in (owner, public):
            store(report, folder)
        self.assertEqual(public["result"]["verdict"], "data_restricted")
        for report in (owner, public):
            on_disk = json.loads((folder / (report["report_id"] + ".json")).read_text(encoding="utf-8"))
            self.assertEqual((on_disk["use_scope"], on_disk["result"]["audience"]),
                             (report["use_scope"], report["result"]["audience"]))
        found = stored_for(owner["method"]["method_id"], TARGET, folder, owner)
        self.assertEqual([item["report_id"] for item in found], [owner["report_id"]])
        self.assertEqual((found[0]["report"]["use_scope"], found[0]["report"]["result"]["audience"]),
                         (["open", "personal_research_use"], "owner"))
        self.assertEqual(set(public), {"engine", "tier", "synthetic", "method", "use_scope", "result", "lines",
                                       "report_id"})


if __name__ == "__main__":
    unittest.main()
