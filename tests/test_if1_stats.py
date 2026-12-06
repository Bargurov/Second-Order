"""Tests for the FOMC surprise / KRE follow-up statistics (pure functions)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import if1_stats as s  # noqa: E402


def _full(n=64, gap=12.0, rho=0.2, median_bottom=45.0):
    return {"n": n, "n_bottom": n // 3, "n_top": n // 3,
            "median_bottom": median_bottom, "median_top": median_bottom + gap,
            "gap": gap, "rho": rho}


def _lo(gap, rho):
    return {"n": 60, "n_bottom": 20, "n_top": 20, "median_bottom": 45.0,
            "median_top": 45.0 + gap, "gap": gap, "rho": rho}


class TercileTests(unittest.TestCase):
    def test_terciles_keep_boundary_ties(self):
        vals = dict(zip(["d1", "d2", "d3", "d4", "d5", "d6"], [0, 0, 0, 1, 2, 3]))
        bottom, top = s.tercile_groups(vals)
        self.assertEqual(bottom, ["d1", "d2", "d3"])
        self.assertEqual(top, ["d5", "d6"])

    def test_terciles_overlap_returns_none(self):
        self.assertIsNone(s.tercile_groups({"d1": 1.0, "d2": 1.0, "d3": 1.0}))

    def test_terciles_k_zero_returns_none(self):
        self.assertIsNone(s.tercile_groups({"d1": 1.0, "d2": 2.0}))


class StatTests(unittest.TestCase):
    def test_median_gap(self):
        pct = dict(a=10, b=30, c=50, d=70, e=90, f=95)
        self.assertEqual(s.median_gap(pct, ["a", "b"], ["e", "f"]), (20.0, 92.5, 72.5))

    def test_spearman_ties(self):
        self.assertAlmostEqual(s.spearman([1, 1, 2, 3], [1, 2, 3, 4]), 0.948683, places=6)

    def test_spearman_monotone(self):
        self.assertAlmostEqual(s.spearman([1, 2, 3, 4], [5, 7, 9, 20]), 1.0)
        self.assertAlmostEqual(s.spearman([1, 2, 3, 4], [20, 9, 7, 5]), -1.0)

    def test_spearman_zero_variance(self):
        with self.assertRaises(ValueError):
            s.spearman([1, 1, 1], [1, 2, 3])


def _synthetic():
    abs_s, pct = {}, {}
    i = 0
    for year in range(2018, 2026):
        for j in range(6):
            key = f"{year}-{j + 1:02d}-15"
            abs_s[key] = float(i)
            pct[key] = float((i * 7) % 100)
            i += 1
    return abs_s, pct


class SubsetTests(unittest.TestCase):
    def test_cell_stats_keys(self):
        abs_s, pct = _synthetic()
        out = s.cell_stats(abs_s, pct)
        self.assertEqual(set(out), {"n", "n_bottom", "n_top", "median_bottom",
                                    "median_top", "gap", "rho",
                                    "terciles_overlap"})
        self.assertEqual(out["n"], 48)
        self.assertEqual(out["n_bottom"], 16)

    def test_loyo_runs_once_per_year(self):
        abs_s, pct = _synthetic()
        runs = s.leave_one_year_out(abs_s, pct)
        self.assertEqual(len(runs), 8)
        self.assertEqual([r["dropped"] for r in runs], list(range(2018, 2026)))
        self.assertTrue(all(r["n"] == 42 for r in runs))

    def test_cell_stats_overlap_marks_gap_unavailable_keeps_spearman(self):
        keys = [f"2018-01-0{i}" for i in range(1, 7)]
        abs_s = {k: 1.0 for k in keys[:5]}
        abs_s[keys[5]] = 2.0
        pct = dict(zip(keys, [10, 20, 30, 40, 50, 60]))
        out = s.cell_stats(abs_s, pct)
        self.assertTrue(out["terciles_overlap"])
        for name in ("n_bottom", "n_top", "median_bottom", "median_top", "gap"):
            self.assertIsNone(out[name])
        self.assertAlmostEqual(out["rho"], 0.654654, places=6)

    def test_cell_stats_spearman_undefined_is_none(self):
        keys = [f"2018-01-0{i}" for i in range(1, 7)]
        abs_s = dict(zip(keys, [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]))
        out = s.cell_stats(abs_s, {k: 50.0 for k in keys})
        self.assertIsNone(out["rho"])
        self.assertEqual(out["gap"], 0.0)
        self.assertFalse(out["terciles_overlap"])

    def test_permutation_none_when_gap_unavailable(self):
        abs_s, pct = _synthetic()
        self.assertIsNone(s.permutation_count(abs_s, pct, None, n_perm=5))

    def test_leave_one_decision_out(self):
        abs_s, pct = _synthetic()
        runs = s.leave_one_decision_out(abs_s, pct)
        self.assertEqual(len(runs), 48)
        self.assertEqual(runs[0]["dropped"], "2018-01-15")
        self.assertTrue(all(r["n"] == 47 for r in runs))

    def test_permutation_deterministic_and_bounded(self):
        abs_s, pct = _synthetic()
        a = s.permutation_count(abs_s, pct, 10.0, n_perm=50)
        b = s.permutation_count(abs_s, pct, 10.0, n_perm=50)
        self.assertEqual(a, b)
        self.assertEqual(s.permutation_count(abs_s, pct, float("-inf"), n_perm=50), 50)
        self.assertEqual(s.permutation_count(abs_s, pct, float("inf"), n_perm=50), 0)


class ClassifyTests(unittest.TestCase):
    YEARS = set(s.YEARS)

    def test_classify_support_contradict_inconclusive_and_coverage(self):
        out = s.classify(_full(), [_lo(5, 0.1), _lo(8, 0.3)], years_present=self.YEARS)
        self.assertEqual(out, {"coverage_ok": True, "h_a": "support",
                               "h_b": "inside", "combined": "support"})
        out = s.classify(_full(), [_lo(5, 0.1), _lo(0, 0.3)], years_present=self.YEARS)
        self.assertEqual(out["h_a"], "inconclusive")
        self.assertEqual(out["combined"], "inconclusive")
        out = s.classify(_full(gap=-12.0, rho=-0.2), [_lo(-5, -0.1), _lo(-8, -0.3)],
                         years_present=self.YEARS)
        self.assertEqual(out["h_a"], "contradict")
        self.assertEqual(out["combined"], "contradict")
        short = _full(n=s.MIN_USABLE - 1)
        gapped = self.YEARS - {max(s.YEARS)}
        for full, years in ((short, self.YEARS), (_full(), gapped)):
            out = s.classify(full, [_lo(5, 0.1)], years_present=years)
            self.assertFalse(out["coverage_ok"])
            self.assertEqual((out["h_a"], out["h_b"], out["combined"]),
                             ("not_classified",) * 3)

    def test_constants_pin_coverage_amendment(self):
        self.assertEqual(s.MIN_USABLE, 46)
        self.assertEqual(s.YEARS, (2018, 2019, 2020, 2021, 2022, 2023))

    def test_classify_coverage_boundary(self):
        lo = [_lo(5, 0.1)]
        years = set(range(2018, 2024))
        self.assertTrue(s.classify(_full(n=46), lo, years_present=years)["coverage_ok"])
        self.assertEqual(s.classify(_full(n=45), lo, years_present=years)["h_a"],
                         "not_classified")
        self.assertEqual(s.classify(_full(n=46), lo,
                                    years_present=set(range(2018, 2023)))["h_a"],
                         "not_classified")
        self.assertTrue(s.classify(_full(n=46), lo,
                                   years_present=set(range(2018, 2026)))["coverage_ok"])

    def test_classify_overlap_is_inconclusive(self):
        full = _full(rho=0.3)
        full.update(gap=None, median_bottom=None, median_top=None)
        out = s.classify(full, [_lo(5, 0.1)], years_present=self.YEARS)
        self.assertEqual((out["h_a"], out["h_b"], out["combined"]),
                         ("inconclusive",) * 3)

    def test_classify_leave_out_without_gap_blocks_support(self):
        bad = _lo(5, 0.1)
        bad["gap"] = None
        out = s.classify(_full(), [_lo(5, 0.1), bad], years_present=self.YEARS)
        self.assertEqual(out["h_a"], "inconclusive")
        self.assertEqual(out["combined"], "inconclusive")

    def test_classify_coverage_precedes_overlap(self):
        full = _full(n=s.MIN_USABLE - 1)
        full.update(gap=None, median_bottom=None, median_top=None)
        out = s.classify(full, [], years_present=self.YEARS)
        self.assertEqual((out["h_a"], out["h_b"], out["combined"]),
                         ("not_classified",) * 3)

    def test_support_with_median_outside_band_is_inconclusive(self):
        out = s.classify(_full(median_bottom=30.0), [_lo(5, 0.1)], years_present=self.YEARS)
        self.assertEqual(out["h_a"], "support")
        self.assertEqual(out["h_b"], "outside")
        self.assertEqual(out["combined"], "inconclusive")


if __name__ == "__main__":
    unittest.main()
