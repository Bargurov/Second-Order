"""Behavioral tests of the fuels adapter; every value is SYNTHETIC and every store is a temporary folder."""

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
from second_order.balance_vintages import SELECTION_VERSION

FROZEN = Path(__file__).resolve().parent / "fixtures" / "release-note-0.1-0ab4a1af" / "weekly"
SOURCES = fuels_weekly_sources.load_weekly_sources()[0]
DEFINITION = load_definition("us-distillate-weekly")[0]
IDENTITY = identity_series(DEFINITION)
RELEASE = "11/11/2026"
RELEASED = date(2026, 11, 11)


def read(folder, period=fakes.LATEST, definition=DEFINITION, sources=SOURCES):
    return week_balance(definition, sources, fuels_weekly_snapshots.load_weekly(Path(folder)), period)


def rate(entry, role):
    return next(term["rate"] for term in entry["balance"]["terms"] if term["role"] == role)


def latest_value(role):
    return Fraction(dict(fakes.weekly_datasets()[IDENTITY[role]])[fakes.LATEST])


def record_with(series, **changes):
    """A copy of the weekly source record with one series entry changed."""
    record = copy.deepcopy(SOURCES)
    next(entry for entry in record["series"] if entry["series_id"] == series).update(changes)
    return record


class FuelsAdapterTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.folder = Path(self._tmp.name)

    def history(self, role, release=RELEASE, hours=0, value=None, week=fakes.LATEST):
        """One history file of the role's synthetic rows; `value` replaces the week's row, fakes.DROP removes it."""
        series = IDENTITY[role]
        rows = dict(fakes.weekly_datasets()[series])
        if value is fakes.DROP:
            del rows[week]
        elif value is not None:
            rows[week] = value
        return fakes.write_history_snapshot(self.folder, fakes.RETRIEVED + timedelta(hours=hours), rows.items(),
                                            series, release=release)

    def history_set(self):
        """One history file per identity role, an hour apart in the definition's order; their ids by role."""
        return {role: self.history(role, hours=number) for number, role in enumerate(IDENTITY)}

    def test_identity_series_maps_roles(self):
        self.assertEqual(IDENTITY["stocks"], "WDISTUS1")
        self.assertEqual(set(IDENTITY), {"stocks", "production", "imports", "exports", "supplied"})

    def test_full_snapshot_balance(self):
        snapshot = fakes.write_weekly_snapshot(self.folder)
        result = read(self.folder)
        self.assertEqual(result["adapter_version"], balance_fuels.ADAPTER_VERSION)
        self.assertEqual(result["state"], "selected")
        self.assertEqual(result["first_held"]["vintage"], snapshot)
        self.assertEqual(result["later"]["vintage"], snapshot)
        self.assertEqual(result["later"]["sources"], {role: snapshot for role in IDENTITY})
        balance = result["later"]["balance"]
        self.assertIsNotNone(balance["closure_residual"])
        self.assertLessEqual(abs(balance["closure_residual"]), balance["bound"])

    def test_revision_between_two_full_snapshots(self):
        flow = fakes.SERIES["distillate_supplied"]
        old = dict(fakes.weekly_datasets()[flow])[fakes.LATEST]
        first = fakes.write_weekly_snapshot(self.folder)
        second = fakes.write_weekly_snapshot(self.folder, retrieved=fakes.RETRIEVED + timedelta(days=3),
                                             bends={"distillate_supplied": {fakes.LATEST: str(int(old) + 40)}})
        result = read(self.folder)
        self.assertEqual((result["first_held"]["vintage"], result["later"]["vintage"]), (first, second))
        self.assertEqual(len(result["revisions"]), 1)
        revision = result["revisions"][0]
        self.assertEqual((revision["role"], revision["first"], revision["later"]), ("supplied", old, str(int(old) + 40)))

    def test_frozen_store_lacks_the_flows(self):
        result = read(FROZEN, period=self.newest_frozen_week())
        self.assertEqual(result["state"], "withheld")
        missing = {p["role"] for p in result["problems"] if p["code"] == "not_held"}
        self.assertEqual(missing, {"production", "imports", "exports", "supplied"})
        self.assertFalse(any(s["role"] in missing for s in result["skipped"]))  # no request for those roles

    def newest_frozen_week(self):
        loaded = fuels_weekly_snapshots.load_weekly(FROZEN)
        entry = loaded["snapshots"][-1]["series"]["WDISTUS1"]
        return date.fromisoformat(entry["observations"][-1][0])

    def test_history_set_of_one_release_date(self):
        ids = self.history_set()
        result = read(self.folder)
        self.assertEqual(result["state"], "selected")
        vintage = f"release-2026-11-11-{ids['supplied']}"
        self.assertEqual((result["first_held"]["vintage"], result["later"]["vintage"]), (vintage, vintage))
        self.assertEqual(result["later"]["release_date"], RELEASED)
        self.assertEqual(result["later"]["retrieved_at"], fakes.RETRIEVED + timedelta(hours=4))
        self.assertEqual(result["later"]["sources"], ids)

    def test_history_reread_keeps_first_held(self):
        ids = self.history_set()
        before = read(self.folder)["first_held"]
        old = latest_value("supplied")
        reread = self.history("supplied", hours=5, value=str(old + 25))
        result = read(self.folder)
        self.assertEqual(result["state"], "selected")
        first, later = result["first_held"], result["later"]
        self.assertEqual(first, before)
        self.assertEqual(first["vintage"], f"release-2026-11-11-{ids['supplied']}")
        self.assertEqual(first["retrieved_at"], fakes.RETRIEVED + timedelta(hours=4))
        self.assertEqual(first["sources"], ids)
        self.assertEqual(rate(first, "supplied"), old)
        self.assertEqual(later["vintage"], f"release-2026-11-11-{reread}")
        self.assertEqual(later["retrieved_at"], fakes.RETRIEVED + timedelta(hours=5))
        self.assertEqual(later["release_date"], RELEASED)
        self.assertEqual(later["sources"], {**ids, "supplied": reread})
        self.assertEqual(rate(later, "supplied"), old + 25)
        self.assertEqual([revision["role"] for revision in result["revisions"]], ["supplied"])
        revision = result["revisions"][0]
        self.assertEqual((Fraction(revision["first"]), Fraction(revision["later"])), (old, old + 25))

    def test_identical_history_reread_keeps_first_held(self):
        ids = self.history_set()
        api = fakes.write_weekly_snapshot(self.folder, retrieved=fakes.RETRIEVED + timedelta(hours=5))
        before = read(self.folder)
        self.assertEqual(before["first_held"]["vintage"], f"release-2026-11-11-{ids['supplied']}")
        self.assertEqual(before["later"]["vintage"], api)
        again = self.history("supplied", hours=6)
        result = read(self.folder)
        self.assertEqual(result["first_held"], before["first_held"])
        self.assertEqual(result["first_held"]["retrieved_at"], fakes.RETRIEVED + timedelta(hours=4))
        self.assertEqual(result["later"]["vintage"], f"release-2026-11-11-{again}")
        self.assertEqual(result["later"]["retrieved_at"], fakes.RETRIEVED + timedelta(hours=6))
        self.assertEqual(rate(result["later"], "supplied"), latest_value("supplied"))
        self.assertEqual(result["revisions"], [])

    def test_history_set_ending_on_different_weeks_refused(self):
        ids = {role: self.history(role, hours=number) for number, role in enumerate(IDENTITY) if role != "supplied"}
        ids["supplied"] = self.history("supplied", hours=4, value=fakes.DROP)
        period = fakes.LATEST - timedelta(days=7)
        result = read(self.folder, period=period)
        self.assertEqual(result["state"], "withheld")
        weeks = {role: fakes.LATEST.isoformat() for role in IDENTITY}
        weeks["supplied"] = period.isoformat()
        vintage = f"release-2026-11-11-{ids['supplied']}"
        self.assertEqual(result["problems"], [{"code": "mixed_vintage", "vintage": vintage, "latest_weeks": weeks}])

    def test_history_dates_differ_refused(self):
        self.history("stocks")
        for role in ("production", "imports", "exports", "supplied"):
            self.history(role, "11/18/2026")
        result = read(self.folder)
        self.assertEqual(result["state"], "withheld")
        problem = result["problems"][0]
        self.assertEqual(problem["code"], "mixed_vintage")
        self.assertEqual(problem["release_dates"], [RELEASED, date(2026, 11, 18)])

    def test_api_retrieval_across_a_release_refused(self):
        fakes.write_weekly_snapshot(self.folder, bends={"distillate_production": {fakes.LATER_WEEK: "4900"}})
        result = read(self.folder)
        self.assertEqual(result["state"], "withheld")
        problem = result["problems"][0]
        self.assertEqual(problem["code"], "mixed_vintage")
        self.assertEqual(problem["latest_weeks"]["production"], fakes.LATER_WEEK.isoformat())

    def test_single_series_file_does_not_spoil(self):
        full, _ = fakes.write_mixed_store(self.folder)
        result = read(self.folder)
        self.assertEqual(result["state"], "selected")
        self.assertEqual(result["later"]["vintage"], full)

    def test_flow_stored_under_other_record_terms_withheld(self):
        other = record_with(IDENTITY["supplied"], label="SYNTHETIC earlier label")
        sha = fuels_weekly_sources.load_weekly_sources()[1]
        with mock.patch.object(fuels_weekly_sources, "load_weekly_sources", lambda *args, **kwargs: (other, sha)):
            snapshot = fakes.write_weekly_snapshot(self.folder)
        result = read(self.folder)
        self.assertEqual(result["state"], "withheld")
        self.assertEqual([(s["snapshot_id"], s["role"], s["state"]) for s in result["skipped"]],
                         [(snapshot, "supplied", "terms_changed")])
        self.assertEqual(result["problems"], [{"code": "not_held", "role": "supplied"}])

    def test_refused_flow_withheld(self):
        refused = {IDENTITY["supplied"]: {"units": "SYNTHETIC-DIFFERENT"}}
        snapshot = fakes.write_weekly_snapshot(self.folder, rows=refused)
        result = read(self.folder)
        self.assertEqual(result["state"], "withheld")
        self.assertEqual([(s["snapshot_id"], s["role"], s["state"]) for s in result["skipped"]],
                         [(snapshot, "supplied", "refused")])
        self.assertEqual(result["problems"], [{"code": "not_held", "role": "supplied"}])

    def test_snapshot_of_another_provider_skipped(self):
        fakes.write_weekly_snapshot(self.folder)
        loaded = copy.deepcopy(fuels_weekly_snapshots.load_weekly(self.folder))
        loaded["snapshots"][0]["provider"] = "SYNTHETIC-OTHER"
        result = vintages_from_weekly(DEFINITION, SOURCES, loaded)
        self.assertEqual(result["vintages"], [])
        self.assertEqual([(s["role"], s["state"]) for s in result["skipped"]],
                         [(role, "terms_changed") for role in IDENTITY])

    def test_changed_store_withheld(self):
        fakes.write_weekly_snapshot(self.folder)
        shape = set(read(self.folder))
        path = next(self.folder.glob("*.json"))
        data = bytearray(path.read_bytes())
        data[-3] ^= 1
        path.write_bytes(bytes(data))
        result = read(self.folder)
        self.assertEqual(set(result), shape)
        self.assertEqual(result["selection_version"], SELECTION_VERSION)
        self.assertEqual(result["store"]["state"], "changed")
        self.assertEqual(result["state"], "withheld")
        self.assertEqual(result["problems"][0]["code"], "store")
        self.assertIsNone(result["later"])
        self.assertEqual(vintages_from_weekly(DEFINITION, SOURCES,
                                              fuels_weekly_snapshots.load_weekly(self.folder))["vintages"], [])

    def test_naive_snapshot_time_is_skipped(self):
        fakes.write_weekly_snapshot(self.folder)
        loaded = copy.deepcopy(fuels_weekly_snapshots.load_weekly(self.folder))
        loaded["snapshots"][0]["retrieved_at"] = "2026-11-16T15:00:00"
        result = vintages_from_weekly(DEFINITION, SOURCES, loaded)
        self.assertEqual(result["vintages"], [])
        self.assertEqual(result["skipped"][0]["reason"], "no usable retrieval time")

    def test_unknown_series_refused(self):
        other = copy.deepcopy(DEFINITION)
        other["stock"]["series"] = "NOT-IN-THE-RECORD"
        fakes.write_weekly_snapshot(self.folder)
        with self.assertRaises(BalanceRefused) as caught:
            read(self.folder, definition=other)
        self.assertEqual(caught.exception.status, 500)

    def test_record_unit_other_than_the_definition_refused(self):
        fakes.write_weekly_snapshot(self.folder)
        for role, unit, expected in (("supplied", "kb", "kb_per_day"), ("stocks", "kb_per_day", "kb")):
            with self.subTest(role=role):
                with self.assertRaises(BalanceRefused) as caught:
                    read(self.folder, sources=record_with(IDENTITY[role], unit=unit))
                self.assertEqual(caught.exception.status, 500)
                self.assertEqual(str(caught.exception), f"{role}: expected the unit {expected} of the definition")


if __name__ == "__main__":
    unittest.main()
