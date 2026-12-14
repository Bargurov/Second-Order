"""Stage 4 preview. All observations and release dates here are SYNTHETIC."""
import copy
import json
import tempfile
import unittest
from datetime import date, datetime, timedelta
from fractions import Fraction
from pathlib import Path

from second_order import balance_readings as br, fuels_standing, store
from second_order.balance_definition import BalanceRefused, load_definition
from tests.balance_season_fakes import (PERIOD, example_context, example_table, flat_table, fuels_references, strings,
                                        widget_world)

DEFINITION, DEFINITION_SHA = load_definition("us-distillate-weekly")
ROOT = Path(__file__).resolve().parents[1]
DRAFT = ROOT / "docs/superpowers/specs/2026-12-14-physical-balance-build-draft.json"  # private draft
WEEKS = [PERIOD + timedelta(weeks=i) for i in range(4)]
REFERENCES = fuels_references([PERIOD + timedelta(weeks=i) for i in range(-3, 4)])


def synthetic_schedule():
    record = {
        "standing_version": "standing-round-0.1", "status": "approved", "series_id": "WDISTUS1",
        "first_round": 1, "from_week": "2041-12-06", "until_week": "2041-12-27",
        "rule": {"weekday": "Wednesday", "days_after_week": 5, "time": "10:30", "zone": "America/New_York"},
        "schedule_source": {"title": "Synthetic", "url": "https://example.invalid", "read_on": "2041-11-01"},
        "exceptions": [{"week_ending": week, "scheduled": when + "T12:00:00-05:00", "reason": "Synthetic",
                        "recorded_on": "2041-11-01"}
                       for week, when in [("2041-12-20", "2041-12-26"), ("2041-12-27", "2042-01-02")]],
        "moves": [], "not_held": [],
    }
    fuels_standing.check_standing(record)
    return {day: datetime.fromisoformat(fuels_standing.round_of(record, day)["scheduled"]) for day in WEEKS}


def vintage(through=3):
    table = example_table()
    for rows in table.values():
        for day in WEEKS[through + 1:]:
            del rows[day.isoformat()]
    return {"id": f"synthetic-{through}", "mixed": None, "table": table,
            "retrieved_at": synthetic_schedule()[WEEKS[through]] + timedelta(minutes=5),
            "context": example_context(), "context_states": {"utilization": "verified"}}


def items(reply):
    return {r["id"]: r["checks"] for r in reply["readings"]}


def states(reply):
    return {name: [c["state"] for c in checks] for name, checks in items(reply).items()}


class RecordTests(unittest.TestCase):
    def setUp(self):
        self.record, self.digest = br.load_readings(DEFINITION)[0]

    def test_checked_content_in_order_without_build_drafts(self):
        self.assertEqual(self.digest, store.digest(self.record))
        self.assertEqual(self.record["review"], "unreviewed")
        self.assertEqual(self.record["number"], 1)
        self.assertEqual([r["applies_when"] for r in self.record["readings"]], ["draw"] * 4 + ["either"] * 2)

    def test_rejects_prose_without_echo(self):
        for text in ("If usage is 2", "When 3-2-1", "If caused by", "When this week", "When prices rose",
                     "When prices will rise", "If a share is probable", "If due   to", "A statement of fact"):
            bad = copy.deepcopy(self.record)
            bad["readings"][0]["logic"] = text
            with self.subTest(text=text), self.assertRaisesRegex(BalanceRefused, "logic") as caught:
                br.check_readings(DEFINITION, bad, 1)
            self.assertNotIn(text, str(caught.exception))

    def test_refuses_unknown_fields_roles_and_parameters(self):
        for change in ({"kind": "score"}, {"kind": []}, {"threshold": "1/2"}, {"threshold": "2/3"},
                       {"role": "utilization"}, {"role": "stocks"}, {"role": "unknown"}, {"rank": 2}):
            bad = copy.deepcopy(self.record)
            bad["readings"][0]["checks"][1].update(change)
            with self.subTest(change=change), self.assertRaises(BalanceRefused):
                br.check_readings(DEFINITION, bad, 1)

    def test_gap_duplicate_json_keys_and_append(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / DEFINITION["id"]
            folder.mkdir()
            with self.assertRaises(BalanceRefused) as caught:
                br.load_readings(DEFINITION, Path(root))
            self.assertEqual(caught.exception.status, 503)
            first = folder / "readings-0001.json"
            first.write_text(json.dumps(self.record), encoding="utf-8")
            gap = folder / "readings-0003.json"
            gap.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(BalanceRefused, "number"):
                br.load_readings(DEFINITION, Path(root))
            second = gap.rename(folder / "readings-0002.json")
            second.write_text('{"number":2,' + json.dumps(self.record)[1:], encoding="utf-8")
            with self.assertRaises(BalanceRefused):
                br.load_readings(DEFINITION, Path(root))
            second.write_text(json.dumps(dict(self.record, number=2)), encoding="utf-8")
            loaded = br.load_readings(DEFINITION, Path(root))
            self.assertEqual(loaded[0], (self.record, self.digest))
            self.assertEqual(loaded[1][0]["number"], 2)


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.record, self.digest = br.load_readings(DEFINITION)[0]
        self.schedule = synthetic_schedule()

    def run_checks(self, held):
        return br.evaluate_readings(DEFINITION, self.record, held, PERIOD, REFERENCES, self.schedule)

    def test_all_example_states_before_and_after(self):
        w, n, wait, missing = "weakens", "does_not_weaken", "waiting", "cannot_check"
        expected = {"domestic-offtake": [w, n, w, wait, missing], "export-pull": [n, n, n, wait, missing],
                    "refinery-shortfall": [w, w, w, w], "import-shortfall": [w, w, n],
                    "timing": [wait, wait], "secondary-stocking": [n, wait]}
        first = vintage(0)
        reply = self.run_checks(first)
        self.assertEqual(states(reply), expected)
        checks = items(reply)
        self.assertEqual([d["scheduled"].date().isoformat() for d in checks["domestic-offtake"][3]["needs"]],
                         ["2041-12-18", "2041-12-26", "2042-01-02"])
        self.assertEqual(checks["timing"][0]["needs"], [{"period": WEEKS[1], "scheduled": self.schedule[WEEKS[1]]}])
        self.assertEqual(checks["export-pull"][4]["reason"], "monthly_not_held")
        self.assertIn("Census", checks["export-pull"][4]["series"])
        expected["domestic-offtake"][3] = w
        expected["export-pull"][3] = n
        expected["timing"] = [n, n]
        expected["secondary-stocking"][1] = n
        later = self.run_checks(vintage())
        self.assertEqual(states(later), expected)
        self.assertEqual(items(later)["domestic-offtake"][3]["value"], Fraction("-585.4"))
        self.assertEqual(items(later)["export-pull"][3]["value"], Fraction("811.6"))
        self.assertEqual(items(later)["timing"][1]["value"], Fraction(21542, 38672))
        self.assertEqual(self.run_checks(first), reply)

    def test_next_sign_does_not_wait_for_three_releases(self):
        reply = self.run_checks(vintage(1))
        self.assertEqual(states(reply)["timing"], ["does_not_weaken", "waiting"])
        self.assertEqual([x["period"] for x in items(reply)["timing"][1]["needs"]], WEEKS[2:])

    def test_provenance_and_no_aggregate(self):
        reply = self.run_checks(vintage())
        self.assertEqual(reply["definition_sha256"], DEFINITION_SHA)
        self.assertEqual(reply["readings_sha256"], self.digest)
        self.assertEqual(reply["review"], "unreviewed")
        self.assertEqual(reply["author"], self.record["author"])
        self.assertEqual(reply["engine_version"], "balance-engine-0.1")
        self.assertEqual(reply["vintage"], "synthetic-3")
        self.assertEqual(reply["mode"], "prospective")
        self.assertFalse(set(strings(reply)) & {"count", "score", "rank", "verdict", "probability", "total"})
        self.record["prepared_on"] = "2041-12-12"
        self.assertEqual(self.run_checks(vintage())["mode"], "replay")
        self.schedule.clear()
        unknown = self.run_checks(vintage(0))
        self.assertIsNone(unknown["mode"])
        self.assertEqual(items(unknown)["timing"][0]["reason"], "schedule_unknown")

    def test_unverified_context_and_offsets(self):
        held = vintage()
        held["context_states"]["utilization"] = "refused"
        held["table"]["production"]["2041-12-06"] = "4962"
        held["table"]["supplied"]["2041-12-06"] = "4356"
        shortfall = items(self.run_checks(held))["refinery-shortfall"]
        self.assertEqual(shortfall[1]["state"], "weakens")
        self.assertEqual(shortfall[1]["standing"], "offsetting")
        self.assertIsNone(shortfall[1]["value"])
        self.assertEqual(shortfall[2]["reason"], "not_verified")
        held["context_states"].clear()
        self.assertEqual(items(self.run_checks(held))["refinery-shortfall"][2]["reason"], "not_in_vintage")

    def test_missing_zero_and_broken_closure_are_distinct(self):
        for value, reason in ((None, "period_withheld"), ("0", "does_not_close"), ("4900", "does_not_close")):
            held = vintage()
            held["table"]["production"]["2041-12-06"] = value
            reply = self.run_checks(held)
            self.assertEqual(reply["reason"], reason)
            self.assertFalse(any(items(reply).values()))
        held = vintage()
        held["table"]["production"]["2041-12-27"] = "0"
        checks = items(self.run_checks(held))
        self.assertEqual(checks["export-pull"][3]["reason"], "does_not_close")
        self.assertEqual(checks["timing"][0]["state"], "does_not_weaken")
        del held["table"]["production"]["2041-12-27"]
        self.assertEqual(states(self.run_checks(held))["export-pull"][3], "cannot_check")

    def test_mixed_vintage_cannot_run(self):
        held = vintage()
        held["mixed"] = {"production": "2041-12-13"}
        self.assertEqual(self.run_checks(held)["reason"], "mixed_vintage")

    def test_other_commodity_and_a_zero_rate_deviation(self):
        definition, table, period, refs = widget_world()
        held = dict(vintage(), table=table, context={}, context_states={})
        record = dict(self.record, definition_id=definition["id"], readings=[{
            "id": "synthetic", "title": "Synthetic", "applies_when": "build",
            "logic": "If plants run longer they may ship more widgets.",
            "signature": "High output.", "outside": "Production logs.", "cannot_tell": "Storage delays.",
            "checks": [{"kind": "share", "role": "output", "threshold": "1/3"},
                       {"kind": "sign_next", "role": "shipments"}]}])
        result = br.evaluate_readings(definition, record, held, period, refs, {})
        share, sign = items(result)["synthetic"]
        self.assertEqual(share["value"], Fraction(1))
        self.assertEqual(sign["reason"], "zero_start")

    def test_observations_beyond_retrieval_do_not_leak_through_scheduled_cutoff(self):
        # A full synthetic table presented with an early retrieval is inconsistent. Ignore later rows here.
        held = vintage()
        held["retrieved_at"] = vintage(0)["retrieved_at"]
        self.assertEqual(states(self.run_checks(held))["timing"], ["waiting", "waiting"])

    def test_only_the_shared_lags_enter_the_next_sign_and_retention(self):
        held = vintage()
        del held["table"]["production"]["2038-12-24"]
        reply = self.run_checks(held)
        self.assertEqual(len(reply["years"]), 5)
        self.assertEqual(len(reply["windows"]["later"]["years"]), 4)
        self.assertEqual(reply["windows"]["later"]["excluded"][0]["year"], 2038)
        sign, retained = items(reply)["timing"]
        self.assertEqual(sign["initial"], 4256 - Fraction(3912 + 4301 + 3868 + 4127, 4))
        # Changes in the four remaining years, independently from the worked example's stock levels.
        changes = [(1395, -722, 978, 1302), (-3356, 1147, 1524, 2674),
                   (320, 1708, 2873, -781), (-960, 318, 816, 668)]
        initial = 114166 - 118412 - Fraction(sum(c[0] for c in changes), 4)
        cumulative = 118932 - 118412 - Fraction(sum(map(sum, changes)), 4)
        self.assertEqual(retained["value"], cumulative / initial)
        del held["table"]["production"]["2037-12-25"]
        reply = self.run_checks(held)
        self.assertEqual([c["reason"] for c in items(reply)["timing"]], ["too_few_years"] * 2)
        self.assertEqual(states(reply)["domestic-offtake"][0], "weakens")

    def test_exact_share_and_signed_retention_boundaries(self):
        held = vintage()
        table = held["table"] = flat_table(date(2036, 11, 7), WEEKS[-1])
        table["production"]["2041-12-06"] = "4980"
        table["supplied"]["2041-12-06"] = "4109"
        for recovery in (10, 11, 60):
            table["supplied"]["2041-12-13"] = str(4099 - recovery)
            level = int(table["stocks"]["2041-11-29"])
            for week, delta in zip(WEEKS, (-30, recovery, 0, 0)):
                level += 7 * (1 + delta)
                table["stocks"][week.isoformat()] = str(level)
            checks = items(self.run_checks(held))
            self.assertEqual(checks["domestic-offtake"][1]["value"], Fraction(1, 3))
            self.assertEqual(checks["domestic-offtake"][1]["state"], "does_not_weaken")
            self.assertEqual(checks["timing"][1]["value"], Fraction(30 - recovery, 30))
            self.assertEqual(checks["timing"][1]["state"], "weakens" if recovery == 10 else "does_not_weaken")
            self.assertEqual(checks["import-shortfall"][1]["value"], 0)
            self.assertEqual(checks["import-shortfall"][1]["state"], "weakens")

    def test_zero_and_rounding_suppress_every_reading_including_either(self):
        for delta, reason in ((0, "equals_norm"), (4, "within_rounding")):
            held = vintage()
            table = held["table"] = flat_table(date(2036, 11, 7), WEEKS[-1])
            table["production"][PERIOD.isoformat()] = str(5000 + delta)
            table["stocks"][PERIOD.isoformat()] = str(int(table["stocks"][PERIOD.isoformat()]) + 7 * delta)
            reply = self.run_checks(held)
            self.assertEqual(reply["reason"], reason)
            self.assertEqual(len(reply["readings"]), 6)
            self.assertTrue(all(r["state"] == "not_applicable" and not r["checks"] for r in reply["readings"]))

    def test_future_schedule_cannot_mask_missing_historical_inputs(self):
        held = vintage(0)
        held["retrieved_at"] = self.schedule[WEEKS[1]]
        self.assertEqual(items(self.run_checks(held))["timing"][0]["reason"], "not_held")
        held = vintage()
        held["table"]["production"]["2041-11-29"] = None
        self.assertEqual(items(self.run_checks(held))["export-pull"][2]["reason"], "period_withheld")
        del held["table"]["production"]["2041-11-29"]
        self.assertEqual(items(self.run_checks(held))["export-pull"][2]["reason"], "not_held")

    def test_build_drafts_only_by_explicit_injection(self):
        # Exercise the same direction change in a checkout without the private draft.
        sample = copy.deepcopy(self.record["readings"][:4])
        for i, item in enumerate(sample):
            item.update(id=f"synthetic-build-{i}", applies_when="build")
        self.check_injected_build(sample)
        if DRAFT.exists():
            drafts = json.loads(DRAFT.read_text(encoding="utf-8"))
            self.assertEqual(len(drafts["readings"]), 4)
            build = self.check_injected_build(drafts["readings"])
            self.assertEqual(states(build)["refinery-surge"][:2], ["does_not_weaken"] * 2)

    def check_injected_build(self, readings):
        self.record["readings"].extend(readings)
        draw = self.run_checks(vintage())
        self.assertTrue(all(r["state"] == "not_applicable" and not r["checks"] for r in draw["readings"][-4:]))
        held = vintage()
        held["table"]["production"]["2041-12-06"] = "5862"
        for week in WEEKS:
            levels = held["table"]["stocks"]
            levels[week.isoformat()] = str(int(levels[week.isoformat()]) + 7000)
        build = self.run_checks(held)
        self.assertEqual(build["direction"], "build")
        self.assertTrue(all(r["state"] == "not_applicable" and not r["checks"] for r in build["readings"][:4]))
        self.assertTrue(all(r["checks"] for r in build["readings"][-4:]))
        del self.record["readings"][-4:]
        return build
