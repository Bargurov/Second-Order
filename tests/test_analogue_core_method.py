"""Behavioural tests of the core method file reader (analogue-method-1.0)."""
import copy
from datetime import date
from fractions import Fraction
import json
from pathlib import Path
import tempfile
import unittest

from second_order import analogue_core_method as am
from second_order.analogue_core_contract import CoreRefused

HEX = "a" * 64


def draft() -> dict:
    """A SYNTHETIC draft in the shape of the Israel example, with forward changes followed over (c, c+12]."""
    return {
        "schema": "analogue-method-1.0", "method_id": "synthetic-israel-monthly", "method_version": "1.0",
        "status": "draft", "frozen_on": None, "tier": "descriptive", "engine": "analogue-core-1",
        "domain": "israel", "title": "SYNTHETIC Israeli inflation and the shekel", "synthetic": True,
        "state_definition": {"id": "synthetic-israel-state", "version": "1.0", "sha256": HEX},
        "breaks_file": None,
        "features": [
            {"id": "I", "words": "12-month inflation", "unit": "pp", "band_step": "0.05"},
            {"id": "I3", "words": "3-month change in 12-month inflation", "unit": "pp", "band_step": "0.05"},
            {"id": "F", "words": "12-month change in shekels per dollar", "unit": "pp", "band_step": "0.25"},
        ],
        "primary": "I",
        "match": {"season_window": None, "eligibility": "available", "run_gap": 2, "separation": 12,
                  "pool_minimum": 10, "set_minimum": 5, "set_pool_minimum": 10, "coverage_scope": "target",
                  "sensitivity": ["0.75", "1.25"], "pool_from": "0033-01-01", "regimes": ["0033-01-01"],
                  "cross_check": {"distance_cap": "0.75", "distance_k": 8, "path_feature": "I", "path_periods": 6,
                                  "path_cap": "1.00"}},
        "followed": {"horizons": [3, 6, 12], "features": ["I", "F"], "series": [], "path_before": 6,
                     "path_after": 12, "outcome_window": {"first": 1, "last": 12}, "summarised_horizons": [12],
                     "season_benchmark": True},
        "bands": None, "calibration": None,
        "not_compared": ["the policy rate", "wages"], "words": {"unit": "pp"},
    }


SD = {"I": "4.541733765537", "I3": "2.418262697051", "F": "10.240888404290"}


def frozen() -> dict:
    raw = draft()
    raw.update(status="frozen", frozen_on="0055-12-01", bands={"I": "2.25", "I3": "1.20", "F": "5.00"},
               calibration={"rule": "half_population_sd", "method_id": raw["method_id"],
                            "data_id": "synthetic-israel-seed-5", "through": "0055-11-01", "states": 273,
                            "sd": dict(SD)})
    return raw


def refused(test, raw, words):
    with test.assertRaises(am.MethodRefused) as caught:
        am.check(raw)
    test.assertIn(words, str(caught.exception))
    return caught.exception


class MethodRules(unittest.TestCase):
    def test_a_draft_and_a_frozen_method_read(self):
        method = am.check(draft())
        self.assertEqual(method["status"], "draft")
        self.assertIsNone(method["bands"])
        self.assertEqual(method["matched"], ["I", "I3", "F"])
        self.assertEqual(method["features"]["F"]["band_step"], Fraction("0.25"))
        self.assertEqual(method["match"]["pool_from"], date(33, 1, 1))
        self.assertEqual(method["match"]["regimes"], [date(33, 1, 1)])
        self.assertEqual(method["match"]["sensitivity"], [Fraction("0.75"), Fraction("1.25")])
        self.assertIsNone(method["match"]["season_window"])
        self.assertEqual(method["followed"]["summarised_horizons"], [12])
        self.assertIs(method["followed"]["season_benchmark"], True)
        self.assertEqual(method["sha256"], am.canonical_sha256(draft()))
        self.assertEqual(len(method["sha256"]), 64)
        fro = am.check(frozen())
        self.assertEqual(fro["frozen_on"], date(55, 12, 1))
        self.assertEqual(fro["bands"], {"I": Fraction("2.25"), "I3": Fraction("1.20"), "F": Fraction("5.00")})
        self.assertEqual(fro["calibration"]["sd"]["I"], Fraction("4.541733765537"))
        self.assertEqual(fro["calibration"]["through"], date(55, 11, 1))

    def test_the_reader_leaves_the_raw_file_unchanged_and_the_identity_is_stable(self):
        raw = frozen()
        before = copy.deepcopy(raw)
        first = am.check(raw)
        self.assertEqual(raw, before)
        reordered = dict(reversed(list(raw.items())))
        self.assertEqual(am.check(reordered)["sha256"], first["sha256"])
        edited = frozen()
        edited["title"] = "another title"
        self.assertNotEqual(am.check(edited)["sha256"], first["sha256"])

    def test_a_refusal_is_a_core_refusal_with_status_500(self):
        raw = draft()
        raw["tier"] = "formal"
        error = refused(self, raw, "tier")
        self.assertIsInstance(error, CoreRefused)
        self.assertEqual(error.status, 500)

    def test_subsequent_windows_must_not_overlap(self):
        raw = draft()
        raw["match"]["separation"] = 6
        refused(self, raw, "outcome windows of kept representatives would overlap")

    def test_separation_must_cover_the_outcome_window(self):
        raw = draft()
        raw["followed"]["outcome_window"] = {"first": -11, "last": 12}  # 12-month rates followed from c
        raw["match"]["separation"] = 12  # enough for the longest horizon, not for the window
        refused(self, raw, "outcome windows of kept representatives would overlap")
        raw["followed"]["outcome_window"] = {"first": 1, "last": 12}  # forward changes over (c, c+h]
        self.assertEqual(am.check(raw)["match"]["separation"], 12)

    def test_the_outcome_window_must_cover_every_horizon(self):
        raw = draft()
        raw["followed"]["outcome_window"] = {"first": 1, "last": 6}
        refused(self, raw, "followed.outcome_window")
        raw["followed"]["outcome_window"] = {"first": 2, "last": 12}
        refused(self, raw, "followed.outcome_window")

    def test_pool_from_must_be_a_declared_regime(self):
        raw = draft()
        raw["match"]["pool_from"] = "0040-01-01"
        refused(self, raw, "match.pool_from")
        raw["match"]["regimes"].append("0040-01-01")
        self.assertEqual(am.check(raw)["match"]["pool_from"], date(40, 1, 1))
        raw["match"]["pool_from"] = None
        self.assertIsNone(am.check(raw)["match"]["pool_from"])

    def test_frozen_bands_follow_the_rule_and_their_own_calibration(self):
        edited = frozen()
        edited["bands"]["F"] = "9.00"
        refused(self, edited, "do not follow the band rule")
        borrowed = frozen()
        borrowed["calibration"]["method_id"] = "synthetic-us-distillate-weekly"
        refused(self, borrowed, "never reused")

    def test_draft_and_frozen_carry_their_own_fields(self):
        raw = draft()
        raw["bands"] = {"I": "2.25", "I3": "1.20", "F": "5.00"}
        refused(self, raw, "bands")
        no_cal = frozen()
        no_cal["calibration"] = None
        refused(self, no_cal, "calibration")
        no_date = frozen()
        no_date["frozen_on"] = None
        refused(self, no_date, "frozen_on")
        short_sd = frozen()
        short_sd["calibration"]["sd"]["I"] = "4.54"
        refused(self, short_sd, "calibration.sd.I")

    def test_another_engine_major_is_refused(self):
        raw = draft()
        raw["engine"] = "analogue-core-2"
        error = refused(self, raw, "engine")
        self.assertIn(am.ENGINE_MAJOR, str(error))
        self.assertEqual(error.status, 500)

    def test_every_season_needs_a_season_window(self):
        raw = draft()
        raw["match"]["coverage_scope"] = "every_season"
        refused(self, raw, "every_season needs a season window")
        raw["match"]["season_window"] = 1  # the calendar's season-offset unit; the core carries no unit
        self.assertEqual(am.check(raw)["match"]["coverage_scope"], "every_season")
        raw["match"]["season_window"] = {"unit": "months", "size": 1}
        refused(self, raw, "match.season_window")

    def test_set_pool_minimum_is_at_least_the_pool_minimum(self):
        raw = draft()
        raw["match"]["set_pool_minimum"] = 9
        refused(self, raw, "match.set_pool_minimum")
        raw["match"]["set_pool_minimum"] = 10
        am.check(raw)

    def test_set_minimum_is_at_least_one_and_the_pool_minimum_covers_it(self):
        raw = draft()
        raw["match"]["set_minimum"] = 0
        refused(self, raw, "match.set_minimum")
        raw["match"]["set_minimum"] = 11
        refused(self, raw, "match.pool_minimum")

    def test_summarised_horizons_are_a_subset_of_the_horizons(self):
        raw = draft()
        raw["followed"]["summarised_horizons"] = [12, 24]
        refused(self, raw, "followed.summarised_horizons")
        raw["followed"]["summarised_horizons"] = []
        refused(self, raw, "followed.summarised_horizons")
        raw["followed"]["summarised_horizons"] = [3, 6, 12]
        self.assertEqual(am.check(raw)["followed"]["summarised_horizons"], [3, 6, 12])

    def test_season_benchmark_is_a_bool(self):
        raw = draft()
        raw["followed"]["season_benchmark"] = "yes"
        refused(self, raw, "followed.season_benchmark")
        raw["followed"]["season_benchmark"] = False
        self.assertIs(am.check(raw)["followed"]["season_benchmark"], False)

    def test_unknown_or_missing_fields_are_named(self):
        raw = draft()
        raw["extra"] = 1
        refused(self, raw, "unknown extra")
        raw = draft()
        del raw["engine"]
        refused(self, raw, "missing engine")
        raw = draft()
        del raw["followed"]["summarised_horizons"]
        refused(self, raw, "missing summarised_horizons")
        raw = draft()
        del raw["followed"]["season_benchmark"]
        refused(self, raw, "missing season_benchmark")
        raw = draft()
        raw["match"]["season_unit"] = "months"
        refused(self, raw, "unknown season_unit")
        raw = draft()
        raw["features"][0]["op"] = "value"  # operators belong to the state definition, not here
        refused(self, raw, "unknown op")
        raw = draft()
        raw["series"] = []
        refused(self, raw, "unknown series")

    def test_the_other_top_level_rules(self):
        for field, value, name in (("schema", "analogue-method-0.9", "schema"), ("method_id", "Bad Id", "method_id"),
                                   ("status", "retired", "status"), ("synthetic", "yes", "synthetic"),
                                   ("tier", "formal", "tier"), ("words", [], "words")):
            raw = draft()
            raw[field] = value
            refused(self, raw, name)
        raw = draft()
        raw["state_definition"]["sha256"] = "A" * 64
        refused(self, raw, "state_definition.sha256")
        raw = draft()
        raw["breaks_file"] = {"path": "breaks.json", "sha256": "short"}
        refused(self, raw, "breaks_file.sha256")
        raw["breaks_file"] = {"path": "breaks.json", "sha256": HEX}
        self.assertEqual(am.check(raw)["breaks_file"], {"path": "breaks.json", "sha256": HEX})
        raw = draft()
        raw["features"][0]["band_step"] = "0.00"
        refused(self, raw, "features[0].band_step")
        raw["features"][0]["band_step"] = "0.5"
        refused(self, raw, "features[0].band_step")
        raw = draft()
        raw["primary"] = "Z"
        refused(self, raw, "primary")
        raw = draft()
        raw["match"]["cross_check"]["path_feature"] = "Z"
        refused(self, raw, "match.cross_check.path_feature")
        raw = draft()
        raw["match"]["regimes"] = ["0033-13-01"]
        refused(self, raw, "match.regimes")

    def test_load_reads_a_file_and_refuses_one_that_is_not_json(self):
        with tempfile.TemporaryDirectory() as folder:
            good = Path(folder) / "method.json"
            good.write_text(json.dumps(draft()), encoding="utf-8")
            self.assertEqual(am.load(good)["method_id"], "synthetic-israel-monthly")
            bad = Path(folder) / "bad.json"
            bad.write_text("{not json", encoding="utf-8")
            with self.assertRaises(am.MethodRefused):
                am.load(bad)
            with self.assertRaises(am.MethodRefused):
                am.load(Path(folder) / "missing.json")

    def test_band_of_rounds_half_even_once(self):
        self.assertEqual(am.band_of(Fraction("4.253396122247"), Fraction("0.25")), Fraction("2.25"))
        self.assertEqual(am.band_of(Fraction("4.5417"), Fraction("0.05")), Fraction("2.25"))
        self.assertEqual(am.band_of(0, Fraction("0.25")), Fraction("0.25"))


if __name__ == "__main__":
    unittest.main()
