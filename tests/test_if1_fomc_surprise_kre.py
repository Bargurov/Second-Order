"""Tests for the FOMC surprise / KRE follow-up assembly (synthetic inputs only)."""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import if1_fomc_surprise_kre as k  # noqa: E402
from tests import test_if1_render as tr  # noqa: E402
from tests import test_if1_surprise_source as ts  # noqa: E402


class PublishedParserTests(unittest.TestCase):
    def test_published_parser_has_65_rows(self):
        rows = k.parse_published_fomc_1d_raw()
        self.assertEqual(len(rows), 65)
        years = {}
        for r in rows:
            years[r["decision_date"][:4]] = years.get(r["decision_date"][:4], 0) + 1
        self.assertEqual([years[str(y)] for y in range(2018, 2026)],
                         [8, 8, 9, 8, 8, 8, 8, 8])
        moved = [r["decision_date"] for r in rows
                 if r["anchor_session"] != r["decision_date"]]
        self.assertEqual(moved, ["2020-03-15"])
        self.assertEqual(
            [r["anchor_session"] for r in rows if r["decision_date"] == "2020-03-15"],
            ["2020-03-13"])
        self.assertEqual(rows[0]["response"], "0.014767")


class WindowTests(unittest.TestCase):
    FRAME = ["2020-03-12", "2020-03-13", "2020-03-16"]

    def test_primary_items_previous_session_and_p1(self):
        decisions = [
            {"identity": "fomc-policy-decision-2020-03-13", "decision_date": "2020-03-13"},
            {"identity": "fomc-policy-decision-2020-03-15", "decision_date": "2020-03-15"},
        ]
        items, p1 = k.primary_items(decisions, self.FRAME)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].identity, "fomc-policy-decision-2020-03-13")
        self.assertEqual(items[0].anchor_session, "2020-03-12")
        self.assertEqual(items[0].source_date, "2020-03-12")
        self.assertEqual(items[0].horizons, (1,))
        self.assertEqual(p1, {"fomc-policy-decision-2020-03-15": "P1"})

    def test_ending_session(self):
        self.assertEqual(k.ending_session(self.FRAME, "2020-03-13"), "2020-03-16")
        with self.assertRaises(ValueError):
            k.ending_session(self.FRAME, "2020-03-16")
        with self.assertRaises(ValueError):
            k.ending_session(self.FRAME, "2020-03-14")

    def test_weekday_matched_pct(self):
        ref = [("2024-01-03", 0.01), ("2024-01-04", 0.02), ("2024-01-10", 0.03)]
        # 2024-01-17 is a Wednesday: matches 01-03 and 01-10; |0.02| ranks above 0.01, below 0.03
        self.assertEqual(k.weekday_matched_pct(0.02, ref, "2024-01-17"), 50.0)
        with self.assertRaises(ValueError):
            k.weekday_matched_pct(0.02, ref, "2024-01-19")


class CompareTests(unittest.TestCase):
    PUB = [{"identity": "a", "response": "0.014767", "abs_pct": "0.663546",
            "signed_pct": "0.821586"}]

    def test_compare_published_flags_single_digit(self):
        same = {"a": {"response": 0.014767, "abs_pct": 0.663546, "signed_pct": 0.821586}}
        self.assertEqual(k.compare_published(same, self.PUB), [])
        off = {"a": {"response": 0.014767, "abs_pct": 0.663546, "signed_pct": 0.821587}}
        self.assertEqual(len(k.compare_published(off, self.PUB)), 1)

    def test_compare_published_flags_missing_event(self):
        self.assertEqual(len(k.compare_published({}, self.PUB)), 1)


class CliTests(unittest.TestCase):
    def _run(self, argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = k.main(argv)
        return rc, buf.getvalue()

    def _xlsx(self, tmp):
        path = Path(tmp) / "s.xlsx"
        ts._make_xlsx(path, ts.GOOD_ROWS())
        return str(path)

    def test_describe_has_no_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            rc, out = self._run(["--describe", self._xlsx(tmp)])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["sheets"][0]["name"], "Data")
        for v in ("1.5", "-0.25", "2.5", "-3.0"):
            self.assertNotIn(v, out)

    def test_coverage_prints_dates_and_counts_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            rc, out = self._run(["--coverage", self._xlsx(tmp), "--sheet", "Data",
                                 "--date-header", "Date", "--raw-header", "Raw surprise",
                                 "--orth-header", "Orth surprise"])
        self.assertEqual(rc, 0)
        rep = json.loads(out)
        self.assertEqual(rep["rows"], 3)
        self.assertEqual(rep["skipped_rows"], 1)
        self.assertEqual(rep["first_date"], "2018-01-31")
        self.assertEqual(rep["last_date"], "2018-03-21")
        self.assertEqual(rep["rows_per_year"]["2018"], 3)
        self.assertEqual(rep["years_missing"], [str(y) for y in range(2019, 2026)])
        # only 2018-01-31 and 2018-03-21 are among the 65 decision dates
        self.assertEqual(rep["raw"]["present_nonempty"], 2)
        self.assertEqual(rep["orth"]["present_nonempty"], 1)
        self.assertEqual(rep["orth"]["S2"], ["2018-03-21"])
        self.assertEqual(len(rep["raw"]["S1"]), 63)
        for v in ("1.5", "-0.25", "2.5", "-3.0"):
            self.assertNotIn(v, out)


class AssembleTests(unittest.TestCase):
    def test_assemble_cells_and_membership(self):
        res = tr.synthetic_results()
        keys = [(c["window"], c["measure"], c["role"]) for c in res["cells"]]
        self.assertEqual(keys, [("primary", "raw", "headline"), ("primary", "orth", "sub-check"),
                                ("inherited", "raw", "sub-check"),
                                ("inherited", "orth", "sub-check")])
        by = {(c["window"], c["measure"]): c for c in res["cells"]}
        self.assertEqual(by[("primary", "raw")]["n"], 48)
        self.assertEqual(by[("inherited", "raw")]["n"], 49)
        for c in res["cells"]:
            self.assertFalse([d for d in c["rank"] if d[:4] in ("2024", "2025")])
        self.assertNotIn("2020-03-15", by[("primary", "raw")]["rank"])
        self.assertIn("2020-03-15", by[("inherited", "raw")]["rank"])
        for dd in ("2020-03-03", "2020-04-29"):
            self.assertNotIn(dd, by[("primary", "orth")]["rank"])
            self.assertNotIn(dd, by[("inherited", "orth")]["rank"])
        self.assertEqual(by[("primary", "orth")]["n"], 41)
        for c in res["cells"]:
            self.assertIsInstance(c["perm_count"], int)
            self.assertTrue(0 <= c["perm_count"] <= 2000)
        self.assertEqual(by[("primary", "orth")]["labels"]["combined"], "not_classified")
        self.assertEqual(by[("primary", "raw")]["labels"]["coverage_ok"], True)
        mt = res["matching"]["primary"]["raw"]
        self.assertEqual((mt["row_present"], mt["usable"]), (49, 48))
        self.assertIn(("2020-03-15", "P1"), mt["missing"])
        self.assertIn(("2024-11-07", "S1"), mt["missing"])
        self.assertEqual(len(mt["outside_study_period"]), 16)
        dow = res["day_of_week"]["primary"]
        self.assertEqual(dow["all"]["n"], 64)
        self.assertEqual(dow["study"]["n"], 48)
        self.assertEqual(dow["common_weekday"], "Wednesday")
        self.assertEqual(sum(dow["reference_counts"].values()), 72)
        self.assertEqual([x["decision_date"] for x in res["non_wednesday"]],
                         tr.NON_WEDNESDAYS)

    def test_no_surprise_value_in_results_dict(self):
        text = json.dumps(tr.synthetic_results(), default=str)
        self.assertNotIn("1007.65", text)

    def test_snap_fraction(self):
        grid = 100 * 1234 / 3632
        self.assertAlmostEqual(k.snap_fraction(1234 / 3632), grid, places=9)
        self.assertAlmostEqual(k.snap_fraction(float(f"{1234 / 3632:.6f}")), grid, places=9)
        self.assertAlmostEqual(k.snap_fraction("0.500000"), 50.0, places=9)

    def test_ranks_average_ties(self):
        self.assertEqual(k._average_rank_map({"a": 1.0, "b": 1.0, "c": 2.0, "d": 0.5}),
                         {"d": 1.0, "a": 2.5, "b": 2.5, "c": 4.0})


class EmitTests(unittest.TestCase):
    def test_emit_refuses_wrong_sha(self):
        with tempfile.TemporaryDirectory() as tmp:
            wrong = Path(tmp) / "x.xlsx"
            wrong.write_bytes(b"not the workbook")
            out_dir = Path(tmp) / "out"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = k.main(["--emit", "--surprises", str(wrong),
                             "--db", str(Path(tmp) / "missing.db"),
                             "--out-dir", str(out_dir)])
            self.assertEqual(rc, 1)
            self.assertIn("MISMATCH", buf.getvalue())
            self.assertNotIn("cache_sha256", buf.getvalue())
            self.assertFalse(out_dir.exists())

    def test_emit_refuses_failed_gate(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "x.xlsx"
            f.write_bytes(b"stand-in workbook")
            out_dir = Path(tmp) / "out"
            failed = {"passed": False, "checks": [("cache_sha256", False, "x")],
                      "events": {}, "reference": []}
            buf = io.StringIO()
            with mock.patch.object(k.src, "EXPECTED_SHA256", k.src.sha256_file(f)), \
                    mock.patch.object(k, "run_gate", return_value=failed), \
                    contextlib.redirect_stdout(buf):
                rc = k.main(["--emit", "--surprises", str(f), "--db", str(Path(tmp) / "m.db"),
                             "--out-dir", str(out_dir)])
            self.assertEqual(rc, 3)
            self.assertIn("gate FAILED at emit time", buf.getvalue())
            self.assertFalse(out_dir.exists())


@unittest.skipUnless(os.environ.get("IF1_LIVE") == "1",
                     "live gate runs only after the protocol freeze")
class TestLive(unittest.TestCase):
    def test_live_gate(self):
        from scripts import i1_candidate_universe as i1
        self.assertIs(k.run_gate(i1.default_db_path())["passed"], True)


if __name__ == "__main__":
    unittest.main()
