"""Behavioural tests of the robustness runs and the cross-checks that can be unavailable.

Hand-made state tables on the tick calendar: the core knows no frequency. Matching never sees an outcome (R5), so no
test here builds one.
"""
from fractions import Fraction
import math
from pathlib import Path
import unittest

from analogue_core_world import TICK_START, TickCalendar
from second_order import analogue_core_method as am
from second_order import analogue_core_robust as robust
from second_order.analogue_core_contract import CoreRefused

HEX = "a" * 64
TICKS = TickCalendar()


def tick(k: int):
    return TICKS.shift(TICK_START, k)


def method(regimes=(), pool_from=None, bands=("1.00", "1.00"), sensitivity=("0.75", "1.25"), eligibility="periods"):
    """A checked SYNTHETIC draft method (periods eligibility unless given, separation 2) with bands set by hand."""
    m = am.check({
        "schema": "analogue-method-1.0", "method_id": "synthetic-robust", "method_version": "1.0", "status": "draft",
        "frozen_on": None, "tier": "descriptive", "engine": "analogue-core-1", "domain": "test", "title": "SYNTHETIC",
        "synthetic": True, "state_definition": {"id": "s", "version": "1.0", "sha256": HEX}, "breaks_file": None,
        "features": [{"id": "A", "words": "first", "unit": "pp", "band_step": "0.05"},
                     {"id": "B", "words": "second", "unit": "pp", "band_step": "0.05"}],
        "primary": "A",
        "match": {"season_window": None, "eligibility": eligibility, "run_gap": 1, "separation": 2,
                  "pool_minimum": 1, "set_minimum": 1, "set_pool_minimum": 1, "coverage_scope": "target",
                  "sensitivity": list(sensitivity), "pool_from": pool_from, "regimes": list(regimes),
                  "cross_check": {"distance_cap": "1.00", "distance_k": 2, "path_feature": "A", "path_periods": 3,
                                  "path_cap": "1.00"}},
        "followed": {"horizons": [1, 2], "features": ["A"], "series": [], "path_before": 1, "path_after": 1,
                     "outcome_window": {"first": 1, "last": 2}, "summarised_horizons": [2],
                     "season_benchmark": False},
        "bands": None, "calibration": None, "not_compared": [], "words": {}})
    m["bands"] = {"A": Fraction(bands[0]), "B": Fraction(bands[1])}
    return m


def full(k: int, a, b=0) -> dict:
    return {"values": {"A": Fraction(a), "B": Fraction(b)}, "problem": None, "cause": None, "inputs": frozenset(),
            "available": {"precision": "day", "at": tick(k)}}


def broken(k: int, values: dict, problem="a gap") -> dict:
    return {"values": values, "problem": problem, "cause": "gap", "inputs": frozenset(),
            "available": {"precision": "day", "at": tick(k)}}


def cand(k: int, a=0, b=0) -> dict:
    return {"period": tick(k), "values": {"A": Fraction(a), "B": Fraction(b)}, "offset": 0, "season_year": None}


TARGET = {"A": Fraction(0), "B": Fraction(0)}


class Spreads(unittest.TestCase):
    def test_zero_spread_is_named_and_divides_nothing(self):
        computed = [{"period": tick(k), "values": {"A": Fraction(2), "B": Fraction(2)}} for k in range(5)]
        sigma = robust.spreads(computed, ["A", "B"])
        self.assertEqual(sigma, {"A": 0.0, "B": 0.0})
        self.assertEqual(robust.zero_spread(sigma), ["A", "B"])
        with self.assertRaises(CoreRefused):
            robust.distance_rule([cand(0, 1)], TARGET, sigma, method(), TICKS)

    def test_only_the_flat_feature_is_named(self):
        computed = [{"period": tick(k), "values": {"A": Fraction(k), "B": Fraction(7)}} for k in range(4)]
        sigma = robust.spreads(computed, ["A", "B"])
        self.assertAlmostEqual(sigma["A"], math.sqrt(1.25))
        self.assertEqual(robust.zero_spread(sigma), ["B"])


class DistanceCrossCheck(unittest.TestCase):
    def test_the_nearest_k_within_the_cap_in_date_order(self):
        sigma = {"A": 1.0, "B": 1.0}
        eligible = [cand(0, "0.6"), cand(3, "0.3", "0.4"), cand(6, 2), cand(9, "0.9")]
        found = robust.distance_rule(eligible, TARGET, sigma, method(), TICKS)
        self.assertEqual([item["period"] for item in found], [tick(0), tick(3)])
        self.assertAlmostEqual(found[0]["key"], 0.6)
        self.assertAlmostEqual(found[1]["key"], 0.5)


class PathCrossCheck(unittest.TestCase):
    def table(self, ticks_a: dict) -> dict:
        return {tick(k): full(k, a) for k, a in ticks_a.items()}

    def test_a_gap_in_the_target_path_is_named(self):
        states = self.table({18: 0, 20: 0})
        gap = robust.target_path_gap(states, TICKS, tick(20), method())
        self.assertEqual(gap[0], tick(19))
        self.assertIn("no state", gap[1])
        states[tick(19)] = broken(19, {"B": Fraction(1)}, problem="input missing")
        gap = robust.target_path_gap(states, TICKS, tick(20), method())
        self.assertEqual(gap[0], tick(19))
        self.assertIn("input missing", gap[1])

    def test_partial_values_complete_a_path(self):
        states = self.table({18: 0, 20: 0})
        states[tick(19)] = broken(19, {"A": Fraction(0)})
        self.assertIsNone(robust.target_path_gap(states, TICKS, tick(20), method()))

    def test_candidates_with_a_path_gap_are_counted_never_filled(self):
        states = self.table({3: 0, 4: 0, 5: "0.5", 7: 0, 9: 0, 11: 3, 12: 3, 13: 3, 18: 0, 19: 0, 20: 0})
        eligible = [cand(5, 0), cand(9, 0), cand(13, 0)]  # tick 8 has no state: tick 9's path has a gap
        episodes, skipped = robust.path_rule(eligible, states, TICKS, tick(20), method())
        self.assertEqual([e["period"] for e in episodes], [tick(5)])
        self.assertAlmostEqual(episodes[0]["key"], math.sqrt(0.25 / 3))
        self.assertEqual(skipped, 1)  # tick 13 is far (rms 3 > cap) but not skipped; tick 9 is skipped, not filled

    def test_a_state_not_known_by_the_target_is_a_gap(self):
        """Under `available` eligibility a state known after the target's own availability is a gap in any path, the
        target's or a candidate's, and is never read. The legacy `periods` rule reads it as before."""
        states = self.table({3: 0, 4: 0, 5: 0, 18: 0, 19: 0, 20: 0})
        states[tick(19)]["available"]["at"] = tick(30)  # printed after the target (tick 20)
        available = method(eligibility="available")
        self.assertEqual(robust.target_path_gap(states, TICKS, tick(20), available),
                         (tick(19), "not known by the target"))
        self.assertIsNone(robust.target_path_gap(states, TICKS, tick(20), method()))
        states[tick(19)]["available"]["at"] = tick(19)
        states[tick(4)]["available"]["at"] = tick(30)
        found, skipped = robust.path_rule([cand(5, 0)], states, TICKS, tick(20), available)
        self.assertEqual((found, skipped), ([], 1))  # tick 5's path reads tick 4: left out, never filled
        legacy, skipped = robust.path_rule([cand(5, 0)], states, TICKS, tick(20), method())
        self.assertEqual(([item["period"] for item in legacy], skipped), ([tick(5)], 0))


class Stability(unittest.TestCase):
    ELIGIBLE = [cand(0, "0.5"), cand(3, "0.9"), cand(6, "1.1"), cand(9, "1.8")]

    def test_core_is_what_survives_every_band_below_one(self):
        m = method()
        base, _, _ = robust.band_rule(self.ELIGIBLE, TARGET, m["bands"], m, TICKS)
        self.assertEqual([e["period"] for e in base], [tick(0), tick(3)])
        out = robust.stability(self.ELIGIBLE, TARGET, base, m, TICKS)
        self.assertEqual(list(out), ["base", "x0.75", "x1.25", "core"])
        self.assertEqual(out["base"], [tick(0), tick(3)])
        self.assertEqual(out["x0.75"]["units"], [tick(0)])
        self.assertEqual(out["x0.75"]["left"], [tick(3)])
        self.assertEqual(out["x0.75"]["entered"], [])
        self.assertEqual(out["x1.25"]["units"], [tick(0), tick(3), tick(6)])
        self.assertEqual(out["x1.25"]["entered"], [tick(6)])
        self.assertEqual(out["x1.25"]["entered_periods"], ["tick 6"])
        self.assertEqual(out["core"], [tick(0)])

    def test_unit_of_maps_a_neighbour_to_the_base_run(self):
        base = [{"period": tick(4), "run": {"first": tick(3), "last": tick(5), "periods": 3}, "season_year": None}]
        inside = {"period": tick(5), "season_year": None}
        outside = {"period": tick(9), "season_year": None}
        self.assertEqual(robust.unit_of(inside, base), tick(4))
        self.assertEqual(robust.unit_of(outside, base), tick(9))
        self.assertEqual(robust.unit_of({"period": tick(9), "season_year": 7}, base), 7)

    def test_no_factor_below_one_leaves_the_base_as_core(self):
        m = method(sensitivity=("1.25",))
        base, _, _ = robust.band_rule(self.ELIGIBLE, TARGET, m["bands"], m, TICKS)
        out = robust.stability(self.ELIGIBLE, TARGET, base, m, TICKS)
        self.assertEqual(out["core"], out["base"])


class LeaveOneOut(unittest.TestCase):
    def test_leave_one_out_never_drops_the_primary(self):
        eligible = [cand(0, 0, 0), cand(3, 0, 5), cand(6, 5, 0)]
        m = method()
        base, _, _ = robust.band_rule(eligible, TARGET, m["bands"], m, TICKS)
        self.assertEqual([e["period"] for e in base], [tick(0)])
        out = robust.leave_one_out(eligible, TARGET, base, m, TICKS)
        self.assertEqual(list(out), ["B"])  # the primary A is never left out
        self.assertEqual(out["B"], {"episodes": 2, "entered": [tick(3)]})


class RegimeSplit(unittest.TestCase):
    ELIGIBLE = [cand(0), cand(3), cand(6), cand(9)]

    def test_regime_split_counts_each_side(self):
        m = method(regimes=[tick(6).isoformat()])
        base, _, _ = robust.band_rule(self.ELIGIBLE, TARGET, m["bands"], m, TICKS)
        out = robust.regime_split(self.ELIGIBLE, TARGET, base, m, TICKS)
        self.assertEqual(out["from"], tick(6).isoformat())
        self.assertEqual(out["label"], "tick 6")
        self.assertEqual((len(out["before"]), len(out["after"])), (2, 2))
        self.assertEqual(out["before"], ["tick 0", "tick 3"])
        self.assertEqual(out["after"], ["tick 6", "tick 9"])
        self.assertEqual((out["later_pool"], out["later_verdict"]), (2, "analogue_set"))
        self.assertEqual(out["later_episodes"], ["tick 6", "tick 9"])

    def test_no_regime_after_pool_from_gives_none(self):
        base = []
        self.assertIsNone(robust.regime_split(self.ELIGIBLE, TARGET, base, method(), TICKS))
        m = method(regimes=[tick(6).isoformat()], pool_from=tick(6).isoformat())
        self.assertIsNone(robust.regime_split(self.ELIGIBLE, TARGET, base, m, TICKS))


class Imports(unittest.TestCase):
    def test_the_module_imports_no_calendar_fuels_or_outcome_code(self):
        source = Path(robust.__file__).read_text(encoding="utf-8")
        for word in ("analogue_calendars", "fuels", "outcome", "httpx"):
            self.assertNotIn("import " + word, source)
            self.assertNotIn("from second_order." + word, source)


if __name__ == "__main__":
    unittest.main()
