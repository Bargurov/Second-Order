"""The Data Hub's H.15 and FRED readers, on SYNTHETIC kept packages and a temporary store (data_hub_world)."""
import hashlib
import json
import dataclasses
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_hub_world as world
import market_fakes
from second_order import outcome_retrieval
from second_order import data_hub_catalog, data_hub_rates, data_hub_series, market_retrieval, market_store
from second_order.data_hub_sources import read_series

CATALOG = data_hub_catalog.load_catalog()


def no_closure(period):
    return None


def files(root: Path) -> dict:
    """Relative path -> (SHA-256, size, modification time) of every file below a folder (test_package_snapshots)."""
    return {path.relative_to(root).as_posix(): (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_size,
                                                path.stat().st_mtime_ns)
            for path in sorted(root.rglob("*")) if path.is_file()}


class RatesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.root = Path(folder.name)
        cls.world = world.write_rates_world(cls.root)
        cls.folders = cls.world["folders"]
        cls.h15 = data_hub_rates.h15_series(cls.folders, world.TWO)

    def test_package_is_a_vintage_and_store_snapshot_is_not(self):
        ids = self.world["package_ids"]
        self.assertEqual(self.h15["state"], "ok")
        self.assertEqual([v["vintage_id"] for v in self.h15["vintages"]], [ids["first"], ids["second"]])
        self.assertEqual({v["kind"] for v in self.h15["vintages"]}, {"package"})
        snapshots = self.h15["extras"]["store_snapshots"]
        self.assertEqual(snapshots, [{"snapshot_id": self.world["snapshot_ids"]["board"],
                                      "retrieved_at": snapshots[0]["retrieved_at"],
                                      "imported_from_package": ids["second"]}])
        self.assertNotIn(snapshots[0]["snapshot_id"], [v["vintage_id"] for v in self.h15["vintages"]])
        self.assertFalse(self.h15["extras"]["desk_family_empty"])

    def test_h15_last_modified_is_server_metadata(self):
        first, second = self.h15["vintages"]
        for vintage, key in ((first, "first"), (second, "second")):
            self.assertIsNone(vintage["published"])
            self.assertIsNone(vintage["published_basis"])
            self.assertIsNone(vintage["source"])
            self.assertEqual(vintage["server_last_modified"], world.LAST_MODIFIED[key])
            self.assertEqual(vintage["provider_prepared"], world.PREPARED[key])
            self.assertIn("T", vintage["retrieved_at"])
            self.assertNotEqual(vintage["retrieved_at"], vintage["server_last_modified"])
        self.assertEqual(first["window"], [world.RATES_START.isoformat(), "2026-10-08"])
        self.assertEqual(second["window"], [world.RATES_START.isoformat(), "2026-10-15"])
        self.assertEqual(first["state"], "stored")

    def test_two_packages_compare_as_receipts(self):
        got = data_hub_series.conditions(self.h15["vintages"], [self.world["revised_day"]], no_closure)
        self.assertEqual(got[self.world["revised_day"]]["condition"], "revised")
        history = got[self.world["revised_day"]]["detail"]["history"]
        self.assertEqual([row[0] for row in history], [v["vintage_id"] for v in self.h15["vintages"]])
        self.assertEqual(history[1][2], world.REVISED_TEXT)

    def test_h15_nd_then_value_through_the_reader(self):
        day = self.world["nd_then_value"]
        first, second = self.h15["vintages"]
        self.assertIn([day, None], first["observations"])  # ND is the provider's null: kept, never 0, never dropped
        self.assertNotIn("ND", json.dumps(first["observations"]))
        self.assertTrue(any(period == day and value is not None for period, value in second["observations"]))
        got = data_hub_series.conditions(self.h15["vintages"], [day], no_closure)[day]
        self.assertEqual(got["condition"], "null_to_value")
        self.assertEqual([row[0] for row in got["detail"]["history"]], [v["vintage_id"] for v in self.h15["vintages"]])
        self.assertIsNone(got["detail"]["history"][0][2])

    def test_dispatch_reaches_every_reader_by_the_catalog(self):
        for hub_id, key in (("h15:RIFLGFCY02_N.B", "vintages"), ("fred:DGS2", "vintages")):
            series = CATALOG["series"][hub_id]
            family = next(f for f in CATALOG["families"] if f["id"] == series["family"])
            got = read_series(family, series, self.folders)
            self.assertEqual(got["state"], "ok")
            self.assertTrue(got[key])

    def test_fred_coverage_only_no_values(self):
        got = data_hub_rates.fred_series(self.folders, "DGS2")
        self.assertEqual(got["state"], "ok")
        self.assertEqual([v["observations"] for v in got["vintages"]], [[]])
        snapshot = got["extras"]["snapshots"]
        self.assertEqual(len(snapshot), 1)
        self.assertEqual(snapshot[0]["snapshot_id"], self.world["snapshot_ids"]["fred"])
        self.assertEqual(snapshot[0]["vintage_date"], "2026-10-15")
        self.assertEqual((snapshot[0]["first"], snapshot[0]["last"]), ("2026-09-01", "2026-10-14"))
        self.assertGreater(snapshot[0]["count"], 20)
        self.assertNotIn(world.FRED_SENTINEL, json.dumps(got))
        self.assertEqual(got["vintages"][0]["window"], ["2026-09-01", "2026-10-14"])
        self.assertEqual(data_hub_rates.fred_series(self.folders, "DGS10")["state"], "ok")

    def test_store_untouched(self):
        before = files(self.root)
        data_hub_rates.h15_series(self.folders, world.TWO)
        data_hub_rates.h15_series(self.folders, world.TEN)
        data_hub_rates.fred_series(self.folders, "DGS2")
        self.assertEqual(files(self.root), before)
        self.assertFalse(any(path.name.endswith(("-wal", "-shm", "-journal")) for path in self.root.rglob("*")))


class RatesVariantTests(unittest.TestCase):
    def build(self, **options) -> dict:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return world.write_rates_world(Path(folder.name), **options)

    def test_desk_family_empty_without_board_snapshot(self):
        built = self.build(board_snapshot=False)
        got = data_hub_rates.h15_series(built["folders"], world.TWO)
        self.assertEqual(got["state"], "ok")  # the packages are held whatever the store holds
        self.assertEqual(got["extras"]["store_snapshots"], [])
        self.assertTrue(got["extras"]["desk_family_empty"])
        self.assertEqual(data_hub_rates.fred_series(built["folders"], "DGS2")["state"], "ok")

    def test_no_store_and_no_packages_is_not_held(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        market = root / "market"
        market.mkdir()
        folders = world.Folders(fuels_content=root, fuels_snapshots=None, fuels_weekly=None, market=market, store=None,
                                cbs=None)
        got = data_hub_rates.h15_series(folders, world.TWO)
        self.assertEqual((got["state"], got["vintages"]), ("not_held", []))
        self.assertTrue(got["extras"]["desk_family_empty"])
        self.assertEqual(data_hub_rates.fred_series(folders, "DGS2")["state"], "not_held")

    def test_a_package_that_does_not_verify_makes_the_series_unverifiable(self):
        built = self.build()
        package = built["folders"].market / "packages" / built["package_ids"]["first"] / "package.zip"
        package.chmod(0o600)
        package.write_bytes(package.read_bytes() + b"x")
        got = data_hub_rates.h15_series(built["folders"], world.TWO)
        self.assertEqual(got["state"], "unverifiable")
        self.assertEqual(got["vintages"], [])
        self.assertTrue(got["problem"])

    def test_an_unvalidated_package_is_listed_never_used(self):
        built = self.build()
        validation = next((built["folders"].market / "packages" / built["package_ids"]["second"]).glob("validation-*"))
        validation.chmod(0o600)
        validation.unlink()
        got = data_hub_rates.h15_series(built["folders"], world.TWO)
        self.assertEqual([v["vintage_id"] for v in got["vintages"]], [built["package_ids"]["first"]])
        self.assertEqual([item["package_id"] for item in got["extras"]["packages_not_used"]],
                         [built["package_ids"]["second"]])


class SourceStateTests(unittest.TestCase):
    """The H.15 source state: what is retained or recorded here, never a claim that a request never happened."""

    def build(self, **options) -> dict:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return world.write_rates_world(Path(folder.name), **options)

    def empty_market(self, built: dict):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return dataclasses.replace(built["folders"], market=Path(folder.name))

    def bare(self, store=None):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        market = root / "market"
        market.mkdir()
        return world.Folders(fuels_content=root, fuels_snapshots=None, fuels_weekly=None, market=market, store=store,
                             cbs=None), market

    def read(self, folders):
        got = data_hub_rates.h15_series(folders, world.TWO)
        self.assertNotIn("never requested", (got["problem"] or "").lower())
        return got

    def evidence(self, got, kind):
        return [item for item in got["extras"]["evidence"] if item["kind"] == kind]

    def test_an_imported_snapshot_whose_package_is_absent(self):
        built = self.build()
        folders = self.empty_market(built)
        got = self.read(folders)
        self.assertEqual((got["state"], got["vintages"]), ("not_held", []))
        self.assertEqual(got["extras"]["source_state"], "snapshot_without_package")
        self.assertEqual([item["snapshot_id"] for item in got["extras"]["store_snapshots"]],
                         [built["snapshot_ids"]["board"]])
        self.assertEqual([(item["id"], item["state"]) for item in self.evidence(got, "snapshot")],
                         [(built["snapshot_ids"]["board"], "verified_package_absent")])
        self.assertIn(built["package_ids"]["second"], got["problem"])
        self.assertIn("no vintage", got["problem"])

    def test_nothing_at_all(self):
        folders, _ = self.bare()
        got = self.read(folders)
        self.assertEqual((got["state"], got["extras"]["source_state"]), ("not_held", "no_evidence"))
        self.assertEqual(got["extras"]["evidence"], [])
        self.assertTrue("recorded" in got["problem"] or "retained" in got["problem"])

    def test_an_attempt_record_alone(self):
        folders, market = self.bare()
        plan = "a" * 64
        market_store.write_exclusive(market / "attempts" / plan / "1.started.json", {
            "attempt_version": market_store.ATTEMPT_VERSION, "plan_sha256": plan, "number": 1,
            "started_at": "2026-10-09T22:00:00+00:00"})
        got = self.read(folders)
        self.assertEqual((got["state"], got["extras"]["source_state"]), ("not_held", "request_recorded"))
        self.assertEqual(got["extras"]["evidence"], [{"kind": "attempts", "id": None, "state": "recorded",
                                                      "note": "1 download attempt(s) recorded"}])
        self.assertIn("download attempt", got["problem"])

    def test_an_unvalidated_package_alone(self):
        built = self.build(board_snapshot=False, fred_snapshot=False, second=False)
        validation = next((built["folders"].market / "packages" / built["package_ids"]["first"]).glob("validation-*"))
        validation.chmod(0o600)
        validation.unlink()
        got = self.read(built["folders"])
        self.assertEqual((got["state"], got["extras"]["source_state"]), ("not_held", "package_unvalidated"))
        self.assertEqual(got["extras"]["evidence"], [{"kind": "package", "id": built["package_ids"]["first"],
                                                      "state": "unvalidated", "note": None}])
        self.assertIn("not been validated", got["problem"])

    def test_a_refused_validation_alone(self):
        folders, market = self.bare()
        data = market_fakes.release_data(world.RATES_START, world.date(2026, 10, 8)).replace(
            b"?>\r\n", b"?>\r\n<!DOCTYPE m>\r\n", 1)
        package_id = world.keep_package_with_header(market, market_fakes.release_zip(data), world.PACKAGE_FIRST,
                                                    world.LAST_MODIFIED["first"])
        market_retrieval.validate_packages(market, lambda: world.PACKAGE_FIRST + timedelta(minutes=5))
        got = self.read(folders)
        self.assertEqual((got["state"], got["extras"]["source_state"]), ("not_held", "package_refused"))
        item = got["extras"]["evidence"][0]
        self.assertEqual((item["kind"], item["id"], item["state"]), ("package", package_id, "refused"))
        self.assertIn("DOCTYPE", item["note"])
        self.assertIn(item["note"], got["problem"])

    def test_a_package_that_does_not_verify_names_the_source_state(self):
        built = self.build()
        package = built["folders"].market / "packages" / built["package_ids"]["first"] / "package.zip"
        package.chmod(0o600)
        package.write_bytes(package.read_bytes() + b"x")
        got = self.read(built["folders"])
        self.assertEqual((got["state"], got["extras"]["source_state"]), ("unverifiable", "package_does_not_verify"))
        bad = [item for item in self.evidence(got, "package") if item["state"] == "does_not_verify"]
        self.assertEqual([item["id"] for item in bad], [built["package_ids"]["first"]])
        self.assertEqual(bad[0]["note"], got["problem"])

    def test_a_valid_package_not_imported_and_one_imported(self):
        built = self.build(board_snapshot=False)
        got = self.read(built["folders"])
        self.assertEqual((got["state"], got["extras"]["source_state"]), ("ok", "packages_usable"))
        self.assertEqual([(item["id"], item["state"]) for item in self.evidence(got, "package")],
                         [(built["package_ids"]["first"], "accepted_not_imported"),
                          (built["package_ids"]["second"], "accepted_not_imported")])
        imported = self.build()
        got = self.read(imported["folders"])
        self.assertEqual([(item["id"], item["state"]) for item in self.evidence(got, "package")],
                         [(imported["package_ids"]["first"], "accepted_not_imported"),
                          (imported["package_ids"]["second"], "accepted_imported")])
        self.assertEqual([(item["id"], item["state"]) for item in self.evidence(got, "snapshot")],
                         [(imported["snapshot_ids"]["board"], "verified_package_kept")])
        self.assertEqual(got["state"], "ok")

    def test_a_snapshot_that_does_not_verify_with_no_package(self):
        built = self.build()
        folders = self.empty_market(built)
        connection = sqlite3.connect(str(built["folders"].store))
        try:
            with connection:
                for (name,) in connection.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND "
                                                  "tbl_name='market_observations'").fetchall():
                    connection.execute(f"DROP TRIGGER {name}")  # the test's own temporary store only
                connection.execute("UPDATE market_observations SET raw_value='9.99' WHERE series_id=? AND value IS NOT NULL",
                                   (world.TWO,))
        finally:
            connection.close()
        got = self.read(folders)
        self.assertEqual((got["state"], got["extras"]["source_state"]), ("unverifiable", "snapshot_does_not_verify"))
        item = self.evidence(got, "snapshot")[0]
        self.assertEqual(item["state"], "does_not_verify")
        self.assertEqual(item["note"], got["problem"])
        self.assertEqual(len(got["extras"]["store_snapshots"]), 1)

    # ---- fix round 1: lifecycle attempts, an unreadable store, precedence, a broad catch -------------------------

    def attempt(self, market: Path, folder: str, version: str):
        plan = "b" * 64
        market_store.write_exclusive(market / folder / plan / "1.started.json", {
            "attempt_version": version, "plan_sha256": plan, "number": 1, "started_at": "2026-10-09T22:00:00+00:00"})

    def corrupt_store(self, built: dict):
        connection = sqlite3.connect(str(built["folders"].store))
        try:
            with connection:
                for (name,) in connection.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND "
                                                  "tbl_name='market_observations'").fetchall():
                    connection.execute(f"DROP TRIGGER {name}")
                connection.execute("UPDATE market_observations SET raw_value='9.99' WHERE series_id=? AND value IS NOT NULL",
                                   (world.TWO,))
        finally:
            connection.close()

    def keep(self, market: Path, when, validate: bool, doctype: bool = False) -> str:
        data = market_fakes.release_data(world.RATES_START, world.date(2026, 10, 8))
        if doctype:
            data = data.replace(b"?>\r\n", b"?>\r\n<!DOCTYPE m>\r\n", 1)
        package_id = world.keep_package_with_header(market, market_fakes.release_zip(data), when,
                                                    world.LAST_MODIFIED["first"])
        if validate:
            market_retrieval.validate_packages(market, lambda: when + timedelta(minutes=5))
        return package_id

    def test_a_lifecycle_attempt_alone(self):
        folders, market = self.bare()
        self.attempt(market, market_store.LIFECYCLE_ATTEMPTS, market_store.LIFECYCLE_ATTEMPT_VERSION)
        got = self.read(folders)
        self.assertEqual((got["state"], got["extras"]["source_state"]), ("not_held", "request_recorded"))
        self.assertEqual(got["extras"]["evidence"][0]["note"], "1 download attempt(s) recorded")

    def test_a_store_file_of_non_database_bytes_fails_closed(self):
        folders, market = self.bare()
        store_path = market.parent / "not-a-database.db"
        store_path.write_bytes(b"not a database" * 50)
        folders = dataclasses.replace(folders, store=store_path)
        got = self.read(folders)
        self.assertEqual((got["state"], got["extras"]["source_state"]), ("unverifiable", "store_unreadable"))
        self.assertIn("DatabaseError", got["extras"]["store_problem"])
        self.assertIn(got["extras"]["store_problem"], got["problem"])
        self.assertIsNone(got["extras"]["desk_family_empty"])  # unknown: the store could not be read
        fred = data_hub_rates.fred_series(folders, "DGS2")
        self.assertEqual((fred["state"], fred["vintages"]), ("unverifiable", []))
        self.assertIn("DatabaseError", fred["problem"])
        self.assertEqual(store_path.read_bytes(), b"not a database" * 50)

    def test_the_lifecycle_attempt_version_is_one_constant(self):
        self.assertEqual(outcome_retrieval.ATTEMPT_VERSION, market_store.LIFECYCLE_ATTEMPT_VERSION)

    def test_an_unreadable_store_is_not_an_absent_snapshot(self):
        folders, market = self.bare()
        store_path = market.parent / "foreign.db"
        sqlite3.connect(str(store_path)).close()  # a database of no v2 schema
        folders = dataclasses.replace(folders, store=store_path)
        got = self.read(folders)
        self.assertEqual((got["state"], got["extras"]["source_state"]), ("unverifiable", "store_unreadable"))
        self.assertIn(got["extras"]["store_problem"], got["problem"])
        self.attempt(market, "attempts", market_store.ATTEMPT_VERSION)
        self.assertEqual(self.read(folders)["extras"]["source_state"], "store_unreadable")

    def test_precedence_with_combined_evidence(self):
        cases = {}
        built = self.build()  # a snapshot of the second package
        folders = self.empty_market(built)
        market = folders.market
        self.keep(market, world.PACKAGE_FIRST, validate=True, doctype=True)  # refused
        cases["snapshot_without_package over package_refused"] = (folders, "snapshot_without_package")
        built = self.build()
        folders = self.empty_market(built)
        self.keep(folders.market, world.PACKAGE_FIRST, validate=True, doctype=True)
        self.keep(folders.market, world.PACKAGE_SECOND, validate=False)
        cases["snapshot_without_package over refused and unvalidated"] = (folders, "snapshot_without_package")
        both, market = self.bare()
        self.keep(market, world.PACKAGE_FIRST, validate=True, doctype=True)
        self.keep(market, world.PACKAGE_SECOND, validate=False)
        cases["package_refused over package_unvalidated"] = (both, "package_refused")
        built = self.build()
        folders = self.empty_market(built)
        self.keep(folders.market, world.PACKAGE_FIRST, validate=False)
        self.corrupt_store(built)
        cases["package_unvalidated over snapshot_does_not_verify"] = (folders, "package_unvalidated")
        built = self.build()
        folders = self.empty_market(built)
        self.attempt(folders.market, "attempts", market_store.ATTEMPT_VERSION)
        self.corrupt_store(built)
        cases["snapshot_does_not_verify over request_recorded"] = (folders, "snapshot_does_not_verify")
        for name, (given, expected) in cases.items():
            with self.subTest(name):
                self.assertEqual(self.read(given)["extras"]["source_state"], expected)

    def test_any_failure_while_verifying_a_snapshot_stays_that_snapshots_evidence(self):
        built = self.build()
        folders = self.empty_market(built)
        for failure in (TypeError("a null date"), IndexError("list index out of range")):
            with self.subTest(type(failure).__name__), mock.patch.object(
                    data_hub_rates.snapshots, "verify_snapshot", side_effect=failure):
                got = self.read(folders)
                item = self.evidence(got, "snapshot")[0]
                self.assertEqual(item["state"], "does_not_verify")
                self.assertIn(type(failure).__name__, item["note"])
                self.assertIn(str(failure), item["note"])
                self.assertEqual((got["state"], got["extras"]["source_state"]),
                                 ("unverifiable", "snapshot_does_not_verify"))


if __name__ == "__main__":
    unittest.main()
