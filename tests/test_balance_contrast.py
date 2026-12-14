"""Pair tests in the synthetic Stage 4 distillate example, never a live run."""
import unittest
from dataclasses import FrozenInstanceError
from datetime import date
from fractions import Fraction
from itertools import product

from second_order.balance_contrast import _index, freeze_opening, compare, outcome_table
from tests.balance_season_fakes import flat_table
from tests.test_balance_readings import PERIOD, REFERENCES, WEEKS, synthetic_schedule, vintage

D, E, T, S = "domestic-offtake", "export-pull", "timing", "secondary-stocking"


def find(reply, pair):
    return next(row for row in reply["pairs"] if row["pair"] == pair)


class ContrastTests(unittest.TestCase):
    def setUp(self):
        self.schedule = synthetic_schedule()
        self.first = vintage(0)
        self.opening = freeze_opening(self.first, PERIOD, REFERENCES, self.schedule)

    def test_four_possible_worlds_and_a_shared_weekly_prediction(self):
        rows = outcome_table("sum_later", (D, E))
        self.assertEqual(len(rows), 4)
        self.assertEqual({tuple(row["weakened"]) for row in rows}, {(), (D,), (E,), (D, E)})
        self.assertEqual(len(outcome_table("sum_later", (D, S))), 2)
        self.assertEqual([r["weakened"] for r in outcome_table("sum_later", (T, S))], [(), (T, S)])
        for x, y in product((False, True), repeat=2):
            row = next(r for r in rows if r["outcomes"] == {"supplied": x, "exports": y})
            self.assertEqual(row["separates"], x != y)

    def test_opening_exposes_coverage_and_distinct_clocks(self):
        report = compare(self.opening, self.first)
        self.assertEqual(len(report["pairs"]), 15)
        self.assertEqual(len(report["coverage"]), 10)
        self.assertEqual(report["next"][0]["test"], "sum_later")
        self.assertEqual(len(report["next"][0]["pairs"]), 5)
        self.assertEqual(report["next"][0]["next_release"], self.schedule[WEEKS[1]])
        self.assertEqual(report["next"][0]["ready_after"], self.schedule[WEEKS[3]])
        tests = find(report, (D, E))["tests"]
        self.assertEqual(tests["sum_later"]["state"], "waiting")
        self.assertEqual(tests["monthly"]["state"], "cannot_check")
        self.assertEqual(tests["monthly"]["reasons"], ("monthly_not_held",))
        self.assertEqual(find(report, (T, S))["state"], "indistinguishable")
        self.assertEqual(find(report, ("import-shortfall", S))["state"], "no_joint_test")
        self.assertEqual(len(report["checks"]), 21)
        self.assertEqual(len(report["observations"]), 20)

    def test_no_repeated_votes_and_no_forced_conclusions(self):
        report = compare(self.opening, vintage())
        self.assertEqual(report["next"], [])
        self.assertEqual(len(report["separated"]), len(set(report["separated"])))
        self.assertNotIn((T, S), report["separated"])
        self.assertEqual(find(report, (T, S))["state"], "indistinguishable")
        self.assertIn("tank", find(report, (T, S))["outside"][1])
        self.assertEqual(find(report, (E, T))["tests"]["sum_later"]["weakened"], ())
        tests = find(report, (D, E))["tests"]
        self.assertEqual(tests["share"]["state"], "same_response")
        self.assertEqual(tests["sum_later"]["weakened"], (D,))
        self.assertEqual(tests["sum_later"]["values"], {"supplied": Fraction("-585.4"), "exports": Fraction("811.6")})
        self.assertEqual(report["observations"]["sum_later:supplied"]["used_by"], (D, S))
        self.assertEqual(report["opening_sha256"], self.opening.sha256)
        for word in ("score", "winner", "probability", "verdict", "rank"):
            self.assertNotIn("'" + word + "':", repr(report))

    def test_immutable_plan_and_repeatable_evaluation(self):
        before = compare(self.opening, self.first)
        self.schedule.clear()
        self.assertEqual(compare(self.opening, self.first), before)
        with self.assertRaises(FrozenInstanceError):
            self.opening.payload = "changed"
        self.first["table"]["production"][PERIOD.isoformat()] = "9999"
        with self.assertRaisesRegex(ValueError, "changed"):
            compare(self.opening, self.first)
        self.assertEqual(compare(self.opening, vintage(0)), before)
        with self.assertRaises(ValueError):
            freeze_opening(vintage(1), PERIOD, REFERENCES, synthetic_schedule())

    def test_unknown_schedule_is_not_pending_even_with_premature_rows(self):
        del self.schedule[WEEKS[3]]
        opening = freeze_opening(self.first, PERIOD, REFERENCES, self.schedule)
        for held in (self.first, vintage()):
            report = compare(opening, held)
            self.assertFalse(report["next"])
            self.assertEqual(find(report, (D, E))["tests"]["sum_later"]["reasons"], ("schedule_unknown",))

    def test_midpoint_missing_and_failed_closure(self):
        self.assertEqual(compare(self.opening, vintage(1))["next"][0]["next_release"], self.schedule[WEEKS[2]])
        for value, reason in ((None, "period_withheld"), ("0", "does_not_close")):
            held = vintage()
            held["table"]["exports"][WEEKS[-1].isoformat()] = value
            report = compare(self.opening, held)
            self.assertEqual(find(report, (D, E))["tests"]["sum_later"]["reasons"], (reason,))
            self.assertFalse(report["next"])
        held = vintage(0)
        held["retrieved_at"] = self.schedule[WEEKS[1]]
        report = compare(self.opening, held)
        self.assertEqual(find(report, (D, E))["tests"]["sum_later"]["reasons"], ("not_held",))

    def test_unreleased_data_cannot_affect_opening_or_followup(self):
        leaked = dict(vintage(), retrieved_at=self.first["retrieved_at"])
        report = compare(self.opening, leaked)
        self.assertEqual(find(report, (D, E))["tests"]["sum_later"]["state"], "waiting")
        with self.assertRaises(ValueError):
            freeze_opening(leaked, PERIOD, REFERENCES, self.schedule)
        with self.assertRaises(ValueError):
            compare(self.opening, dict(vintage(), mixed={"exports": "2041-12-13"}))

    def test_zero_is_nonpositive_and_opposite_predictions_share_one_measure(self):
        held = vintage()
        table = held["table"] = flat_table(date(2036, 11, 7), WEEKS[-1])
        table["supplied"][WEEKS[0].isoformat()] = "4139"
        table["supplied"][WEEKS[1].isoformat()] = "4059"
        table["stocks"][WEEKS[0].isoformat()] = str(int(table["stocks"][WEEKS[0].isoformat()]) - 280)
        early = {role: {d: v for d, v in rows.items() if d <= PERIOD.isoformat()} for role, rows in table.items()}
        opening = freeze_opening(dict(self.first, table=early), PERIOD, REFERENCES, self.schedule)
        report = compare(opening, held)
        test = find(report, (D, E))["tests"]["sum_later"]
        self.assertEqual(test["values"], {"supplied": 0, "exports": 0})
        self.assertEqual(test["weakened"], (D, E))
        self.assertEqual(test["state"], "same_response")
        self.assertEqual(find(report, (D, S))["tests"]["sum_later"]["weakened"], (D,))

    def test_exact_duplicate_collapses_conflict_refused(self):
        check = {"role": "exports", "kind": "sum_later", "value": 1, "state": "does_not_weaken"}
        reply = {"readings": [{"id": E, "checks": [check, dict(check)]}]}
        observations, checks = _index(reply)
        self.assertEqual(len(checks), 1)
        self.assertEqual(observations["sum_later:exports"]["used_by"], (E,))
        reply["readings"][0]["checks"][1]["value"] = 2
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _index(reply)
