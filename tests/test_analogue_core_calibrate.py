"""Behavioural tests of feature-only calibration (bands from the spread of the matched features, never outcomes)."""
import copy
from datetime import date
from fractions import Fraction
import inspect
from pathlib import Path
import subprocess
import sys
import unittest

from second_order import analogue_core_calibrate as cal
from second_order import analogue_core_method as am
from second_order.analogue_core_contract import CoreRefused

ROOT = Path(__file__).resolve().parent.parent
HEX = "b" * 64


def draft(pool_from=None) -> dict:
    """A SYNTHETIC draft with three features (steps 0.05, 0.05, 0.25)."""
    return {
        "schema": "analogue-method-1.0", "method_id": "synthetic-calibration", "method_version": "1.0",
        "status": "draft", "frozen_on": None, "tier": "descriptive", "engine": "analogue-core-1",
        "domain": "synthetic", "title": "SYNTHETIC calibration", "synthetic": True,
        "state_definition": {"id": "synthetic-state", "version": "1.0", "sha256": HEX}, "breaks_file": None,
        "features": [
            {"id": "I", "words": "level", "unit": "pp", "band_step": "0.05"},
            {"id": "I3", "words": "change", "unit": "pp", "band_step": "0.05"},
            {"id": "F", "words": "rate", "unit": "pp", "band_step": "0.25"},
        ],
        "primary": "I",
        "match": {"season_window": None, "eligibility": "available", "run_gap": 2, "separation": 12,
                  "pool_minimum": 10, "set_minimum": 5, "set_pool_minimum": 10, "coverage_scope": "target",
                  "sensitivity": ["0.75"], "pool_from": pool_from,
                  "regimes": [] if pool_from is None else [pool_from],
                  "cross_check": {"distance_cap": "0.75", "distance_k": 8, "path_feature": "I", "path_periods": 6,
                                  "path_cap": "1.00"}},
        "followed": {"horizons": [3, 12], "features": ["I"], "series": [], "path_before": 6, "path_after": 12,
                     "outcome_window": {"first": 1, "last": 12}, "summarised_horizons": [12],
                     "season_benchmark": False},
        "bands": None, "calibration": None, "not_compared": [], "words": {},
    }


def state(i, i3, f, problem=None) -> dict:
    return {"values": {"I": Fraction(i), "I3": Fraction(i3), "F": Fraction(f)}, "problem": problem,
            "cause": None if problem is None else "gap", "inputs": frozenset(),
            "available": {"precision": "day", "at": date(1, 1, 1)}}


def table(rows: dict) -> dict:
    return {date(55, month, 1): row for month, row in rows.items()}


# I: 1,2,3,4 (sd sqrt(1.25)); I3: constant; F: 0,4,0,4 (sd 2)
CLEAN = {1: state(1, 0, 0), 2: state(2, 0, 4), 3: state(3, 0, 0), 4: state(4, 0, 4)}


class Calibration(unittest.TestCase):
    def test_the_spread_is_the_population_deviation_of_full_states(self):
        states = table({**CLEAN, 5: state(100, 100, 100, problem="gap")})
        found = cal.spread(states, am.check(draft()))
        self.assertEqual(found["states"], 4)
        self.assertEqual(found["through"], date(55, 4, 1))
        self.assertAlmostEqual(found["sd"]["I"], 1.118033988749895, places=14)  # population, not sample
        self.assertEqual(found["sd"]["I3"], 0.0)
        self.assertEqual(found["sd"]["F"], 2.0)

    def test_pool_from_scopes_the_spread(self):
        wild = {1: state(50, 9, 80), 2: state(-50, -9, -80)}
        states = {date(54, 12, 1): wild[1], date(54, 11, 1): wild[2],
                  **{p: s for p, s in table(CLEAN).items()}}
        everything = cal.spread(states, am.check(draft()))
        scoped = cal.spread(states, am.check(draft(pool_from="0055-01-01")))
        self.assertEqual(everything["states"], 6)
        self.assertGreater(everything["sd"]["I"], 10)
        self.assertEqual(scoped["states"], 4)
        self.assertEqual(scoped["through"], date(55, 4, 1))
        self.assertAlmostEqual(scoped["sd"]["I"], 1.118033988749895, places=14)
        self.assertEqual(scoped["sd"]["F"], 2.0)

    def test_fewer_than_two_states_is_refused(self):
        method = am.check(draft())
        for states in ({}, table({1: CLEAN[1]}), table({1: CLEAN[1], 2: state(1, 1, 1, problem="gap")})):
            with self.assertRaises(CoreRefused) as caught:
                cal.spread(states, method)
            self.assertIn("fewer than two", str(caught.exception))
        # a regime that holds one full state only is also too short
        with self.assertRaises(CoreRefused):
            cal.spread(table(CLEAN) | {date(56, 1, 1): state(1, 1, 1)}, am.check(draft(pool_from="0056-01-01")))

    def test_the_states_meet_the_contract_before_any_spread(self):
        """3f: calibration checks the states as the report does, so a malformed table is refused with its reason
        rather than calibrated: a look-ahead input, a float, a missing matched feature or a missing key."""
        method = am.check(draft())
        late = {**CLEAN[1], "inputs": frozenset({("x", "value", date(55, 2, 1))})}  # read after its own period
        floats = {**CLEAN[2], "values": {"I": 2.0, "I3": Fraction(0), "F": Fraction(4)}}
        lacking = {**CLEAN[3], "values": {"I": Fraction(3), "I3": Fraction(0)}}
        no_cause = {key: value for key, value in CLEAN[4].items() if key != "cause"}
        for month, bad, words in ((1, late, "after its own period"), (2, floats, "Fraction"), (3, lacking, "F"),
                                  (4, no_cause, "cause")):
            with self.assertRaises(CoreRefused) as caught:
                cal.spread(table({**CLEAN, month: bad}), method)
            self.assertEqual(caught.exception.status, 422)
            self.assertIn(words, str(caught.exception))
            self.assertIn(date(55, month, 1).isoformat(), str(caught.exception))

    def test_the_frozen_file_reads_back(self):
        raw = draft()
        method = am.check(raw)
        found = cal.spread(table(CLEAN), method)
        out = cal.frozen(raw, method, found, "synthetic-seed-1", date(2026, 12, 13))
        self.assertEqual(raw, draft())  # the draft is copied, never edited
        self.assertEqual(out["status"], "frozen")
        self.assertEqual(out["frozen_on"], "2026-12-13")
        self.assertEqual(out["bands"], {"I": "0.55", "I3": "0.05", "F": "1.00"})
        self.assertEqual(out["calibration"], {
            "rule": "half_population_sd", "method_id": "synthetic-calibration", "data_id": "synthetic-seed-1",
            "through": "0055-04-01", "states": 4,
            "sd": {"I": "1.118033988750", "I3": "0.000000000000", "F": "2.000000000000"}})
        read = am.check(out)
        self.assertEqual(read["status"], "frozen")
        self.assertEqual(read["bands"]["I"], Fraction("0.55"))
        self.assertEqual(read["calibration"]["method_id"], read["method_id"])

    def test_a_band_boundary_inside_the_recorded_precision_is_refused(self):
        raw = draft()
        method = am.check(raw)
        # The float 1.05 lies a hair above the tie 10.5 steps, the text 1.050000000000 on it: two different bands.
        found = {"states": 4, "through": date(55, 4, 1), "sd": {"I": 1.05, "I3": 0.0, "F": 2.0}}
        with self.assertRaises(CoreRefused) as caught:
            cal.frozen(raw, method, found, "synthetic-seed-1", date(2026, 12, 13))
        self.assertIn("I", str(caught.exception))
        self.assertIn("band boundary", str(caught.exception))
        found["sd"]["I"] = 1.0501
        self.assertEqual(cal.frozen(raw, method, found, "x", date(2026, 12, 13))["bands"]["I"], "0.55")

    def test_calibration_is_blind_to_outcomes(self):
        for function in (cal.spread, cal.frozen):
            for name in inspect.signature(function).parameters:
                self.assertNotIn("outcome", name)
        raw = draft()
        method = am.check(raw)
        states = table(CLEAN)
        outcomes_a = {p: {3: {"I": Fraction(1)}} for p in states}
        outcomes_b = {p: {3: {"I": Fraction(-900)}} for p in states}
        self.assertNotEqual(outcomes_a, outcomes_b)
        results = []
        for outcomes in (outcomes_a, outcomes_b):  # the outcome tables sit beside the states and are never passed in
            found = cal.spread(copy.deepcopy(states), method)
            results.append((found, cal.frozen(raw, method, found, "d", date(2026, 12, 13))))
        self.assertEqual(results[0], results[1])

    def test_calibration_never_imports_matching_robustness_or_reports(self):
        code = ("import sys; import second_order.analogue_core_calibrate; "
                "banned = ['second_order.analogue_core_match', 'second_order.analogue_core_robust', "
                "'second_order.analogue_core_report', 'second_order.analogue_core_words']; "
                "bad = [m for m in banned if m in sys.modules]; "
                "sys.exit('imported: ' + ', '.join(bad) if bad else 0)")
        done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)


if __name__ == "__main__":
    unittest.main()
