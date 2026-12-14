"""Behavioral tests of the fuels adapter's seasons; every value is SYNTHETIC and every store is a temporary folder."""

import copy
import sys
import tempfile
import unittest
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fuels_weekly_fakes as fakes
from second_order import balance_fuels, fuels_weekly_snapshots, fuels_weekly_sources
from second_order.balance_definition import BalanceRefused, load_definition
from second_order.balance_fuels import identity_series, vintages_from_weekly, week_balance
from second_order.balance_season import SEASON_VERSION
from second_order.fuels_weekly_range import five_year_range, reference_weeks
from tests.balance_season_fakes import with_window

SOURCES = fuels_weekly_sources.load_weekly_sources()[0]
DEFINITION = load_definition("us-distillate-weekly")[0]
IDENTITY = identity_series(DEFINITION)
RELEASE = "11/11/2026"
LATEST = fakes.LATEST
LATER = fakes.RETRIEVED + timedelta(days=3)
WINDOW = "export-processing-error-2021"
NO_SEASON = {"first_held": None, "later": None}


def loaded(folder):
    return fuels_weekly_snapshots.load_weekly(Path(folder))


def season(folder, period=LATEST, definition=DEFINITION, sources=SOURCES):
    return balance_fuels.week_season(definition, sources, loaded(folder), period)


def vintages(folder):
    return vintages_from_weekly(DEFINITION, SOURCES, loaded(folder))


def record_with(series, **changes):
    """A copy of the weekly source record with one series entry changed."""
    record = copy.deepcopy(SOURCES)
    next(entry for entry in record["series"] if entry["series_id"] == series).update(changes)
    return record


def context_range(result, role):
    return next(item for item in result["context"]["ranges"] if item["role"] == role)


def rate(comparison, role):
    return next(term["rate"] for term in comparison["terms"] if term["role"] == role)


def windowed(day):
    """The committed window's problems for one week: exports and supplied are not comparable."""
    return [{"code": "not_comparable", "role": role, "period": day, "window": WINDOW}
            for role in ("exports", "supplied")]


class FuelsSeasonTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.folder = Path(self._tmp.name)

    def only_season(self, period=LATEST):
        """The season of the store's only vintage, as the store stands now."""
        [vintage] = vintages(self.folder)["vintages"]
        return balance_fuels.vintage_season(DEFINITION, vintage, period)

    def history_set(self):
        """One history file per identity role, an hour apart in the definition's order; their ids by role."""
        ids = {}
        for number, role in enumerate(IDENTITY):
            rows = dict(fakes.weekly_datasets()[IDENTITY[role]])
            ids[role] = fakes.write_history_snapshot(self.folder, fakes.RETRIEVED + timedelta(hours=number),
                                                     rows.items(), IDENTITY[role], release=RELEASE)
        return ids

    def test_reference_map_is_the_range_matching(self):
        weeks = [LATEST + timedelta(days=7 * step) for step in range(-3, 4)]
        found = balance_fuels.reference_map(weeks)
        self.assertEqual(list(found), weeks)
        for week in weeks:
            with self.subTest(week=week):
                self.assertEqual(found[week], reference_weeks(week))

    def test_vintages_carry_context_outside_the_identity(self):
        self.assertEqual(balance_fuels.context_series(DEFINITION), {"utilization": "WPULEUS3", "capacity": "WOCLEUS2"})
        snapshot = fakes.write_weekly_snapshot(self.folder)
        found = vintages(self.folder)
        [vintage] = found["vintages"]
        self.assertEqual(set(vintage["context"]), {"utilization", "capacity"})
        self.assertEqual(set(vintage["table"]), {"stocks", "production", "imports", "exports", "supplied"})
        self.assertIsNone(vintage["mixed"])
        self.assertEqual(vintage["sources"], {role: snapshot for role in IDENTITY})
        self.assertEqual(vintage["context_sources"], {"utilization": snapshot, "capacity": snapshot})
        self.assertEqual(vintage["context_states"], {"utilization": "verified", "capacity": "verified"})
        self.assertEqual((found["skipped"], found["context_skipped"]), ([], []))

    def test_context_ending_early_is_not_mixed(self):
        fakes.write_weekly_snapshot(self.folder, variant="utilization_late")
        [vintage] = vintages(self.folder)["vintages"]
        self.assertIsNone(vintage["mixed"])
        self.assertEqual(max(vintage["context"]["utilization"]), fakes.UTILIZATION_LATE.isoformat())
        result = season(self.folder)
        self.assertEqual(result["state"], "selected")
        first = result["seasons"]["first_held"]
        self.assertEqual(first["week"]["state"], "computed")
        utilization = context_range(first, "utilization")
        self.assertEqual(utilization["state"], "withheld")
        self.assertIn({"code": "not_held", "role": "utilization", "period": LATEST}, utilization["problems"])
        self.assertEqual(context_range(first, "capacity")["state"], "computed")

    def test_history_sets_carry_no_context(self):
        ids = self.history_set()
        found = vintages(self.folder)["vintages"]
        self.assertIn(f"release-2026-11-11-{ids['supplied']}", [vintage["id"] for vintage in found])
        for vintage in found:
            with self.subTest(vintage=vintage["id"]):
                self.assertEqual(vintage["context"], {})
                self.assertEqual(vintage["context_sources"], {})
                self.assertEqual(vintage["context_states"], {})
        result = season(self.folder)
        self.assertEqual(result["context_skipped"], [])
        self.assertEqual(result["seasons"]["first_held"]["context"]["sources"], {})
        not_in_vintage = [[{"code": "not_in_vintage", "role": role}] for role in ("utilization", "capacity")]
        history = next(vintage for vintage in found if vintage["id"] == f"release-2026-11-11-{ids['supplied']}")
        ranges = balance_fuels.vintage_season(DEFINITION, history, LATEST)["context"]["ranges"]
        self.assertEqual([item["role"] for item in ranges], ["utilization", "capacity"])
        self.assertEqual([item["state"] for item in ranges], ["withheld", "withheld"])
        self.assertEqual([item["problems"] for item in ranges], not_in_vintage)
        self.assertEqual([item["problems"] for item in result["seasons"]["first_held"]["context"]["ranges"]],
                         not_in_vintage)

    def test_context_unit_other_than_the_definition_refused(self):
        fakes.write_weekly_snapshot(self.folder)
        with self.assertRaises(BalanceRefused) as caught:
            season(self.folder, sources=record_with("WPULEUS3", unit="kb"))
        self.assertEqual(caught.exception.status, 500)
        self.assertEqual(str(caught.exception), "utilization: expected the unit percent of the definition")

    def test_context_series_missing_from_the_record_refused(self):
        other = copy.deepcopy(DEFINITION)
        other["context"][0]["series"] = "NOT-IN-THE-RECORD"
        fakes.write_weekly_snapshot(self.folder)
        with self.assertRaises(BalanceRefused) as caught:
            season(self.folder, definition=other)
        self.assertEqual(caught.exception.status, 500)
        self.assertEqual(str(caught.exception), "utilization: expected a series of the weekly source record")

    def test_committed_window_names_four_years(self):
        fakes.write_weekly_snapshot(self.folder)
        week = season(self.folder)["seasons"]["first_held"]["week"]
        self.assertEqual(week["state"], "computed")
        self.assertEqual([year["year"] for year in week["years"]], [2025, 2024, 2023, 2022])
        day = date(2021, 11, 5)
        self.assertEqual(week["excluded"], [{"year": 2021, "lag": 5, "weeks": [day], "problems": windowed(day)}])
        self.assertTrue(week["deviation_check"]["equals_difference"])
        self.assertEqual(week["deviation_check"]["sum_of_parts"], week["stock_change"]["deviation"])

    def test_stock_level_range_keeps_five_years(self):
        fakes.write_weekly_snapshot(self.folder)
        [vintage] = vintages(self.folder)["vintages"]
        rows = {date.fromisoformat(day): None if text is None else Fraction(text)
                for day, text in vintage["table"]["stocks"].items()}
        direct = five_year_range(rows, LATEST, rows[LATEST])
        found = balance_fuels.stock_level_range(DEFINITION, vintage, LATEST)
        self.assertEqual(found, direct)
        self.assertEqual(found["state"], "computed")
        self.assertEqual([item["week"] for item in found["weeks"]],
                         ["2025-11-07", "2024-11-08", "2023-11-03", "2022-11-04", "2021-11-05"])
        self.assertEqual(balance_fuels.vintage_season(DEFINITION, vintage, LATEST)["stock_level_range"], direct)
        roles = ["stocks", "production", "imports", "exports", "supplied"]
        everything = with_window(DEFINITION, "synthetic-all", roles, date(2021, 11, 5), date(2025, 11, 7))
        result = balance_fuels.vintage_season(everything, vintage, LATEST)
        self.assertEqual(result["week"]["state"], "withheld")
        self.assertEqual(result["week"]["problems"], [{"code": "too_few_years", "years_left": 0, "needed": 4}])
        self.assertEqual(result["stock_level_range"], direct)

    def test_stock_level_range_needs_the_level_at_the_period(self):
        fakes.write_weekly_snapshot(self.folder)
        [vintage] = vintages(self.folder)["vintages"]
        self.assertIsNone(balance_fuels.stock_level_range(DEFINITION, vintage, LATEST + timedelta(days=7)))
        nulled = copy.deepcopy(vintage)
        nulled["table"]["stocks"][LATEST.isoformat()] = None
        self.assertIsNone(balance_fuels.stock_level_range(DEFINITION, nulled, LATEST))

    def test_gap_leaves_three_years_withheld(self):
        fakes.write_weekly_snapshot(self.folder, variant="gap_2023")
        first = season(self.folder)["seasons"]["first_held"]
        week = first["week"]
        self.assertEqual(week["state"], "withheld")
        self.assertEqual(week["problems"], [{"code": "too_few_years", "years_left": 3, "needed": 4}])
        self.assertEqual([year["year"] for year in week["years"]], [2025, 2024, 2022])
        gap, day = date(2023, 11, 3), date(2021, 11, 5)
        self.assertEqual(week["excluded"], [
            {"year": 2023, "lag": 3, "weeks": [gap],
             "problems": [{"code": "not_held", "role": "stocks", "period": gap, "window": None}]},
            {"year": 2021, "lag": 5, "weeks": [day], "problems": windowed(day)}])
        level = first["stock_level_range"]
        self.assertEqual(level["state"], "unavailable")
        self.assertEqual(level["problem"], "No figure is held for the week ending 3 November 2023, the week used for "
                                           "2023; no neighbouring week is used.")

    def test_first_held_season_unchanged_by_a_later_refresh(self):
        old = dict(fakes.weekly_datasets()[fakes.SERIES["distillate_supplied"]])[LATEST]
        first = fakes.write_weekly_snapshot(self.folder)
        alone = self.only_season()
        second = fakes.write_weekly_snapshot(self.folder, retrieved=LATER,
                                             bends={"distillate_supplied": {LATEST: str(int(old) + 40)}})
        result = season(self.folder)
        self.assertEqual((result["first_held"]["vintage"], result["later"]["vintage"]), (first, second))
        held, later = result["seasons"]["first_held"], result["seasons"]["later"]
        self.assertEqual(held, alone)
        self.assertEqual((held["vintage"], later["vintage"]), (first, second))
        self.assertEqual(rate(held["week"], "supplied"), Fraction(old))
        self.assertEqual(rate(later["week"], "supplied"), Fraction(old) + 40)

    def test_later_comparison_waits_on_the_first_held_vintage(self):
        fakes.write_weekly_snapshot(self.folder)
        later = season(self.folder)["seasons"]["first_held"]["later"]
        self.assertEqual(later["state"], "withheld")
        self.assertEqual([problem["code"] for problem in later["problems"]], ["period_withheld"] * 3)
        self.assertEqual([problem["period"] for problem in later["problems"]],
                         [date(2026, 11, 13), date(2026, 11, 20), date(2026, 11, 27)])

    def test_later_comparison_on_held_weeks(self):
        fakes.write_weekly_snapshot(self.folder)
        first = season(self.folder, period=date(2026, 10, 16))["seasons"]["first_held"]
        later = first["later"]
        self.assertEqual(later["state"], "computed")
        self.assertEqual([year["year"] for year in later["years"]], [2025, 2024, 2023, 2022])
        [excluded] = later["excluded"]
        self.assertEqual(excluded["year"], 2021)
        self.assertEqual(excluded["weeks"], [date(2021, 10, 15), date(2021, 10, 22), date(2021, 10, 29),
                                             date(2021, 11, 5)])
        self.assertEqual(excluded["problems"], windowed(date(2021, 10, 29)) + windowed(date(2021, 11, 5)))
        self.assertEqual([year["year"] for year in first["week"]["years"]], [2025, 2024, 2023, 2022, 2021])

    def test_mixed_vintage_has_no_season(self):
        fakes.write_weekly_snapshot(self.folder, bends={"distillate_production": {fakes.LATER_WEEK: "4900"}})
        result = season(self.folder)
        self.assertEqual(result["state"], "withheld")
        self.assertEqual(result["problems"][0]["code"], "mixed_vintage")
        self.assertEqual(result["seasons"], NO_SEASON)

    def test_week_season_extends_week_balance(self):
        fakes.write_weekly_snapshot(self.folder)
        store = loaded(self.folder)
        balance = week_balance(DEFINITION, SOURCES, store, LATEST)
        result = balance_fuels.week_season(DEFINITION, SOURCES, store, LATEST)
        for key, value in balance.items():
            with self.subTest(key=key):
                self.assertEqual(result[key], value)
        self.assertEqual(set(result) - set(balance), {"season_version", "context_skipped", "seasons"})
        self.assertEqual(result["season_version"], SEASON_VERSION)
        path = next(self.folder.glob("*.json"))
        data = bytearray(path.read_bytes())
        data[-3] ^= 1
        path.write_bytes(bytes(data))
        changed = loaded(self.folder)
        withheld = balance_fuels.week_season(DEFINITION, SOURCES, changed, LATEST)
        self.assertEqual(set(withheld), set(result))
        self.assertEqual(withheld["store"]["state"], "changed")
        for key, value in week_balance(DEFINITION, SOURCES, changed, LATEST).items():
            with self.subTest(withheld=key):
                self.assertEqual(withheld[key], value)
        self.assertEqual((withheld["context_skipped"], withheld["seasons"]), ([], NO_SEASON))

    def test_later_context_never_known_at_first_held(self):
        first = fakes.write_weekly_snapshot(self.folder, variant="utilization_late")
        alone = self.only_season()
        second = fakes.write_weekly_snapshot(self.folder, retrieved=LATER)
        result = season(self.folder)
        held, later = result["seasons"]["first_held"], result["seasons"]["later"]
        self.assertEqual((held["vintage"], later["vintage"]), (first, second))
        utilization = context_range(held, "utilization")
        self.assertEqual(utilization["state"], "withheld")
        self.assertIn({"code": "not_held", "role": "utilization", "period": LATEST}, utilization["problems"])
        self.assertEqual(held["context"]["vintage"], first)
        self.assertEqual(held["context"]["sources"], {"utilization": first, "capacity": first})
        self.assertEqual(held["context"]["states"], {"utilization": "verified", "capacity": "verified"})
        self.assertEqual(held["context"]["retrieved_at"], fakes.RETRIEVED)
        self.assertEqual(context_range(later, "utilization")["state"], "computed")
        self.assertEqual(later["context"]["sources"], {"utilization": second, "capacity": second})
        self.assertEqual(later["context"]["retrieved_at"], LATER)
        self.assertEqual(held, alone)
        for key in ("week", "four_week", "later"):
            with self.subTest(comparison=key):
                self.assertEqual(held[key], later[key])

    def test_context_gap_not_filled_by_a_later_refresh(self):
        gap = date(2023, 11, 3)
        self.assertEqual(reference_weeks(LATEST)[2]["week"], gap.isoformat())
        first = fakes.write_weekly_snapshot(self.folder, bends={"utilization": {gap: fakes.DROP}})
        second = fakes.write_weekly_snapshot(self.folder, retrieved=LATER)
        result = season(self.folder)
        held, later = result["seasons"]["first_held"], result["seasons"]["later"]
        self.assertEqual((held["vintage"], later["vintage"]), (first, second))
        utilization = context_range(held, "utilization")
        self.assertEqual(utilization["state"], "withheld")
        self.assertEqual(utilization["problems"], [{"code": "not_held", "role": "utilization", "period": gap}])
        self.assertEqual(context_range(later, "utilization")["state"], "computed")
        self.assertEqual(held["week"]["state"], "computed")
        self.assertEqual([year["year"] for year in held["week"]["years"]], [2025, 2024, 2023, 2022])

    def test_context_state_kept_when_not_verified(self):
        other = record_with("WPULEUS3", label="SYNTHETIC earlier label")
        sha = fuels_weekly_sources.load_weekly_sources()[1]
        with mock.patch.object(fuels_weekly_sources, "load_weekly_sources", lambda *args, **kwargs: (other, sha)):
            snapshot = fakes.write_weekly_snapshot(self.folder)
        result = season(self.folder)
        self.assertEqual([(s["snapshot_id"], s["role"], s["state"]) for s in result["context_skipped"]],
                         [(snapshot, "utilization", "terms_changed")])
        self.assertEqual(result["skipped"], [])
        self.assertEqual(result["state"], "selected")
        self.assertEqual(result["first_held"]["balance"]["state"], "computed")
        held = result["seasons"]["first_held"]
        self.assertEqual(held["context"]["states"], {"utilization": "terms_changed", "capacity": "verified"})
        self.assertEqual(held["context"]["sources"], {"utilization": snapshot, "capacity": snapshot})
        self.assertEqual(context_range(held, "utilization")["state"], "withheld")
        self.assertEqual(context_range(held, "utilization")["problems"],
                         [{"code": "not_verified", "role": "utilization", "state": "terms_changed"}])
        self.assertEqual(context_range(held, "capacity")["state"], "computed")
        self.assertEqual(held["week"]["state"], "computed")

    def test_full_snapshot_without_a_context_entry(self):
        other = copy.deepcopy(SOURCES)
        other["series"] = [entry for entry in other["series"] if entry["series_id"] != "WPULEUS3"]
        sha = fuels_weekly_sources.load_weekly_sources()[1]
        with mock.patch.object(fuels_weekly_sources, "load_weekly_sources", lambda *args, **kwargs: (other, sha)):
            snapshot = fakes.write_weekly_snapshot(self.folder)
        self.assertIsNone(fuels_weekly_snapshots.requested(loaded(self.folder)["snapshots"][0]))
        self.assertNotIn("WPULEUS3", loaded(self.folder)["snapshots"][0]["series"])
        result = season(self.folder)
        self.assertEqual([(s["snapshot_id"], s["role"], s["state"]) for s in result["context_skipped"]],
                         [(snapshot, "utilization", "missing")])
        self.assertEqual((result["skipped"], result["state"]), ([], "selected"))
        self.assertEqual(result["first_held"]["balance"]["state"], "computed")
        held = result["seasons"]["first_held"]
        self.assertEqual(held["context"]["states"], {"utilization": "missing", "capacity": "verified"})
        utilization = context_range(held, "utilization")
        self.assertEqual(utilization["state"], "withheld")
        self.assertEqual(utilization["problems"], [{"code": "not_verified", "role": "utilization", "state": "missing"}])
        self.assertEqual(context_range(held, "capacity")["state"], "computed")
        self.assertEqual(held["week"]["state"], "computed")


if __name__ == "__main__":
    unittest.main()
