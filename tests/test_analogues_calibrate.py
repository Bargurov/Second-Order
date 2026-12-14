"""Behavioural tests of the band calibration (SYNTHETIC series only; never the committed method file)."""
from datetime import date
from fractions import Fraction
import json
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from second_order import analogues_calibrate as C
from second_order import analogues_cli
from second_order import analogues_method as M
from second_order import analogues_state as S
from tests.test_analogues_state import synthetic_series

ROOT = Path(__file__).resolve().parent.parent


def draft_method() -> dict:
    """The committed file as a draft (it is frozen now): status draft, no frozen_on, no calibration."""
    record = json.loads(M.METHOD_FILE.read_text(encoding="utf-8"))
    record.update(status="draft", frozen_on=None, calibration=None)
    return record


def write_draft(path: Path) -> None:
    path.write_text(json.dumps(draft_method(), indent=2) + "\n", encoding="utf-8")


class CalibrationTests(unittest.TestCase):
    def test_band_of_rounds_half_even_to_a_quarter_point(self):
        self.assertEqual(C.band_of(5.6), Fraction("2.75"))
        self.assertEqual(C.band_of(0.2), Fraction("0.25"))
        self.assertEqual(C.band_of(6.25), Fraction("3.00"))

    def test_the_committed_method_is_frozen_with_the_real_bands(self):
        method = M.load_method(M.METHOD_FILE)
        self.assertEqual(method["status"], "frozen")
        self.assertEqual(method["bands_pp"], {"A": Fraction("6.25"), "C4": Fraction("2.25"), "C13": Fraction("4.00")})
        texts = {"A": "12.261087673083", "C4": "4.253396122247", "C13": "8.036277163351"}
        self.assertEqual(method["calibration"]["sd_pp"], {name: Fraction(text) for name, text in texts.items()})
        for name in M.FEATURES:
            self.assertEqual(C.band_of(Fraction(texts[name])), method["bands_pp"][name])

    def test_spread_uses_feature_values_only(self):
        series = synthetic_series()
        method = M.check_method(draft_method())
        found = C.spread(series, method)
        table = S.gap_table(series)
        states = [S.state_at(table, week) for week in sorted(table)]
        full = [state for state in states if state["problem"] is None]
        self.assertEqual(found["weeks_with_state"], len(full))
        self.assertEqual(found["through_week"], max(series))
        for name in M.FEATURES:
            self.assertAlmostEqual(found["sd_pp"][name], statistics.pstdev(float(s[name]) for s in full), places=9)
        # a horizon is nothing the spread reads: changing weeks after the last full state changes no deviation
        later = dict(series)
        later[max(series) + S.WEEK] = None
        self.assertEqual(C.spread(later, method)["sd_pp"], found["sd_pp"])

    def test_spread_excludes_states_that_span_a_break(self):
        series = synthetic_series()
        method = M.check_method(draft_method())
        plain = C.spread(series, method)
        method["breaks"] = [{"date": date(20, 6, 1), "source": "synthetic", "note": "synthetic"}]
        cut = C.spread(series, method)
        self.assertLess(cut["weeks_with_state"], plain["weeks_with_state"])

    def test_calibration_imports_no_report_or_match_module(self):
        code = ("import sys, second_order.analogues_calibrate, second_order.analogues_cli;"
                "bad=[m for m in ('second_order.analogues_report','second_order.analogues_match') if m in sys.modules];"
                "sys.exit(1 if bad else 0)")
        done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)

    def _report(self, path, write):
        series = synthetic_series()
        long = {"state": "verified", "problem": None, "long_id": "a" * 64, "values": series}
        with mock.patch.object(analogues_cli, "load_long", return_value=long):
            return analogues_cli.calibrate_report("WDISTUS1", Path("unused"), path, write, date(2026, 12, 14))

    def test_write_freezes_a_draft_once_and_refuses_a_frozen_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "method.json"
            write_draft(path)
            before = M.METHOD_FILE.read_bytes()
            self.assertFalse(self._report(path, False)["written"])
            self.assertEqual(M.load_method(path)["status"], "draft")
            self.assertTrue(self._report(path, True)["written"])
            raw = path.read_bytes()
            self.assertEqual(raw.count(b"\r\n"), 0)
            self.assertTrue(raw.endswith(b"}\n") and not raw.endswith(b"\n\n"))
            self.assertEqual(M.load_method(path)["status"], "frozen")
            with self.assertRaises(M.AnaloguesRefused) as caught:
                self._report(path, True)
            self.assertIn("a frozen method is never rewritten; a new version is a new file", str(caught.exception))
            self.assertEqual(path.read_bytes(), raw)
            self.assertEqual(M.METHOD_FILE.read_bytes(), before)

    def test_the_frozen_file_reads_back_under_the_band_rule(self):
        series = synthetic_series()
        draft = draft_method()
        found = C.spread(series, M.check_method(draft))
        record = C.frozen(draft, "b" * 64, found, date(2026, 12, 14))
        self.assertEqual(list(record), list(draft))
        self.assertEqual(record["frozen_on"], "2026-12-14")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "method.json"
            C.write_method(path, record)
            method = M.load_method(path)
        for name in M.FEATURES:
            self.assertEqual(method["bands_pp"][name], C.band_of(method["calibration"]["sd_pp"][name]))
        for key in draft:
            if key not in ("status", "frozen_on", "bands_pp", "calibration"):
                self.assertEqual(record[key], draft[key])

    def test_the_owners_figures_give_twelve_places_and_bands_from_the_unrounded_deviation(self):
        found = {"weeks_with_state": 2025, "through_week": date(2026, 12, 11),
                 "sd_pp": {"A": 12.261087673082736, "C4": 4.253396122246521, "C13": 8.036277163350503}}
        written = C.bands_of(found)
        self.assertEqual(written["sd_pp"], {"A": "12.261087673083", "C4": "4.253396122247", "C13": "8.036277163351"})
        self.assertEqual(written["bands_pp"], {"A": "6.25", "C4": "2.25", "C13": "4.00"})
        record = C.frozen(draft_method(), "c" * 64, found, date(2026, 12, 14))
        self.assertEqual(record["bands_pp"], written["bands_pp"])
        self.assertEqual(record["calibration"]["sd_pp"], written["sd_pp"])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "method.json"
            C.write_method(path, record)
            self.assertEqual(M.load_method(path)["bands_pp"]["C4"], Fraction("2.25"))

    def test_the_trap_of_rounding_the_deviation_first_is_documented(self):
        self.assertEqual(C.band_of(Fraction("4.25")), Fraction("2.00"))
        self.assertEqual(C.band_of(Fraction(4.253396122246521)), Fraction("2.25"))

    def test_a_deviation_so_near_a_boundary_that_its_text_crosses_it_is_refused(self):
        found = {"through_week": date(2026, 12, 11), "weeks_with_state": 9,
                 "sd_pp": {"A": 4.25 + 1e-13, "C4": 1.0, "C13": 1.0}}
        with self.assertRaises(M.AnaloguesRefused) as caught:
            C.bands_of(found)
        self.assertIn("A lies within the recorded precision of a band boundary", str(caught.exception))

    def test_a_frozen_file_whose_bands_disagree_with_its_deviation_text_is_refused(self):
        found = {"through_week": date(2026, 12, 11), "weeks_with_state": 9,
                 "sd_pp": {"A": 12.261087673082736, "C4": 4.253396122246521, "C13": 8.036277163350503}}
        record = C.frozen(draft_method(), "c" * 64, found, date(2026, 12, 14))
        record["bands_pp"]["C4"] = "2.00"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "method.json"
            path.write_text(json.dumps(record), encoding="utf-8")
            with self.assertRaises(M.AnaloguesRefused):
                M.load_method(path)

    def test_the_dry_run_prints_the_bands_the_write_freezes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "method.json"
            write_draft(path)
            preview = self._report(path, False)
            done = self._report(path, True)
            self.assertEqual(preview["bands_pp"], done["bands_pp"])
            self.assertEqual(preview["sd_pp"], done["sd_pp"])
            self.assertEqual(preview["bands_pp"], json.loads(path.read_text(encoding="utf-8"))["bands_pp"])


if __name__ == "__main__":
    unittest.main()
