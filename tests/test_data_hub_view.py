"""The Data Hub's overview and series views, on SYNTHETIC worlds only (tests/data_hub_world.py). Reads write nothing."""
import dataclasses
import hashlib
from datetime import timedelta
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_hub_world as world
import fuels_fakes
from second_order import data_hub_catalog as catalog
from second_order import data_hub_rates, data_hub_series, data_hub_sources, data_hub_view, fuels_round_held, fuels_weekly_snapshots
from second_order import data_hub_rows, desk_freshness, fuels_view

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "frontend" / "tests" / "fixtures"
WRITE_FIXTURES = "SECOND_ORDER_WRITE_FRONTEND_FIXTURES"
TWO = f"h15:{world.TWO}"
FRED_TWO = f"fred:{world.FRED_TWO}"
CBS = "cbs:120010"
TIMES = ("published", "published_basis", "server_last_modified", "provider_prepared", "retrieved_at")


def tree(*roots: Path) -> dict:
    """Every file under the roots, by path, with its bytes' digest: the world as it is."""
    found = {}
    for root in roots:
        for path in sorted(Path(root).rglob("*")):
            if path.is_file():
                found[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    return found


class ViewCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.w = world.write_view_world(self.root)
        self.folders, self.uses, self.now = self.w["folders"], self.w["uses"], self.w["now"]

    def overview(self, **given):
        return data_hub_view.overview(catalog.CONTENT_DIR, given.get("folders", self.folders),
                                      given.get("uses", self.uses), self.now)

    def series(self, hub_id, **given):
        return data_hub_view.series_view(hub_id, catalog.CONTENT_DIR, self.folders, self.uses, self.now, **given)

    def rows(self, view=None):
        return {row["hub_id"]: row for family in (view or self.overview())["families"] for row in family["series"]}


class OverviewTests(ViewCase):
    def test_overview_on_the_world(self):
        view = self.overview()
        self.assertEqual(view["view_version"], "data-hub-view-0.1")
        self.assertEqual(view["problems"], [])
        self.assertEqual(view["catalog"]["version"], catalog.CATALOG_VERSION)
        self.assertEqual([family["id"] for family in view["families"]],
                         [family["id"] for family in catalog.load_catalog()["families"]])
        rows = self.rows(view)
        refused = rows[f"eia:{self.w['hub']['refused_series']}"]
        self.assertEqual(refused["state"], "never_stored")
        self.assertIn("never stored", refused["sentence"].lower())
        self.assertEqual(rows[FRED_TWO]["state"], "not_offered")
        self.assertEqual(rows[FRED_TWO]["vintages"], 1)
        self.assertEqual(rows["eia:RBRTE"]["vintages"], 2)
        self.assertIn(rows["eia:RBRTE"]["state"], ("refresh_due", "no_newer_data", "current"))
        self.assertEqual(rows[TWO]["vintages"], 2)
        self.assertEqual(rows[CBS]["last"], "2026-10")
        h15 = next(family for family in view["families"] if family["id"] == "h15")
        self.assertIs(h15["desk_family_empty"], False)  # this world imported a package into the store
        self.assertIsNone(view["families"][0]["desk_family_empty"])

    def test_h15_desk_family_empty_when_no_package_is_imported(self):
        with tempfile.TemporaryDirectory() as temp:
            bare = world.write_view_world(Path(temp))
            rates = world.write_rates_world(Path(temp) / "no-board", board_snapshot=False)
            import dataclasses
            folders = dataclasses.replace(bare["folders"], market=rates["folders"].market, store=rates["folders"].store)
            view = self.overview(folders=folders)
        h15 = next(family for family in view["families"] if family["id"] == "h15")
        self.assertIs(h15["desk_family_empty"], True)
        self.assertIn("no member until a package is imported", h15["desk_family_note"])

    def test_empty_machine(self):
        folders, uses = world.empty_view_machine(self.root)
        view = self.overview(folders=folders, uses=uses)
        text = json.dumps(view)
        self.assertNotIn("Traceback", text)
        rows = self.rows(view)
        self.assertEqual(len(rows), len(catalog.load_catalog()["series"]))
        for hub_id, row in rows.items():
            expected = ("not_offered" if hub_id.startswith("fred:") else
                        "no_evidence" if hub_id.startswith("h15:") else "never_requested")
            self.assertEqual(row["state"], expected, hub_id)
        self.assertTrue(all(row["vintages"] == 0 for row in rows.values()))

    def test_broken_catalog_withholds_rows(self):
        broken = self.root / "broken"
        shutil.copytree(catalog.CONTENT_DIR, broken)
        (broken / catalog.CATALOG_FILE).write_text("{not json", encoding="utf-8")
        view = data_hub_view.overview(broken, self.folders, self.uses, self.now)
        self.assertEqual(view["families"], [])
        self.assertEqual(len(view["problems"]), 1)
        self.assertIn("catalog.json", view["problems"][0])
        with self.assertRaises(catalog.CatalogRefused):
            data_hub_view.series_view("eia:RBRTE", broken, self.folders, self.uses, self.now)

    def test_a_repeated_period_makes_that_series_unverifiable_only(self):
        real = data_hub_sources.read_series

        def spoiled(family, series, folders, **options):
            got = real(family, series, folders, **options)
            if series["hub_id"] == "eia:RBRTE":
                first = got["vintages"][0]
                first["observations"] = first["observations"] + first["observations"][:1]
            return got

        with mock.patch.object(data_hub_sources, "read_series", spoiled):
            rows = self.rows()
            one = self.series("eia:RBRTE")
        self.assertEqual(rows["eia:RBRTE"]["state"], "unverifiable")
        self.assertIn("more than once", rows["eia:RBRTE"]["sentence"])
        self.assertNotEqual(rows["eia:RWTC"]["state"], "unverifiable")
        self.assertEqual(one["observations"], [])
        self.assertIsNone(one["revisions"])
        self.assertEqual(one["periods"]["items"][0]["condition"], "unverifiable")
        # the counts agree with the items: one whole-series item counts once
        self.assertEqual(one["periods"]["counts"]["unverifiable"], 1)
        self.assertEqual(sum(one["periods"]["counts"].values()), len(one["periods"]["items"]))


class SeriesTests(ViewCase):
    def test_series_view_weekly(self):
        hub_id = f"eia:{self.w['hub']['history_series']}"
        view = self.series(hub_id)
        self.assertEqual(set(view), {"view_version", "hub_id", "header", "about", "use_classes", "restriction",
                                     "vintages", "selected", "observations", "observations_basis",
                                     "compared_observations", "first_held", "timeline", "revisions", "periods", "refresh", "uses", "plumbing", "citations"})
        ids = self.w["hub"]["ids"]
        self.assertEqual([entry["vintage_id"] for entry in view["timeline"]],
                         [ids["weekly_one"], ids["weekly_history"]])
        loaded = fuels_weekly_snapshots.load_weekly(self.folders.fuels_weekly)
        self.assertEqual(view["first_held"], fuels_round_held.first_loaded(loaded, self.w["hub"]["history_series"]))
        self.assertEqual(view["selected"]["vintage_id"], view["vintages"][-1]["vintage_id"])
        pair = data_hub_series.default_pair(data_hub_sources.read_series(
            *self._family_series(hub_id), self.folders)["vintages"])
        self.assertEqual((view["revisions"]["newer"], view["revisions"]["older"]), pair)
        self.assertTrue(view["refresh"])
        history = next(v for v in view["timeline"] if v["vintage_id"] == ids["weekly_history"])
        self.assertEqual(history["published"], "2026-11-25")
        self.assertEqual(history["server_last_modified"], self.w["hub"]["history_last_modified"])
        self.assertEqual(sum(view["periods"]["counts"].values()),
                         len(data_hub_series.expected_periods(
                             "weekly", min(view["first_held"]), "2026-12-14")))
        self.assertEqual(list(view["periods"]["counts"]), list(data_hub_series.CONDITIONS))

    def _family_series(self, hub_id):
        found = catalog.load_catalog()
        series = found["series"][hub_id]
        return next(f for f in found["families"] if f["id"] == series["family"]), series

    def test_refused_series_view(self):
        view = self.series(f"eia:{self.w['hub']['refused_series']}")
        self.assertEqual(view["header"]["state"], "never_stored")
        self.assertIsNotNone(view["header"]["refusal"]["problem"])
        self.assertEqual(view["observations"], [])
        self.assertIsNone(view["revisions"])
        self.assertTrue(view["vintages"] and view["vintages"][0]["state"] == "refused")

    def test_h15_timeline_labels_server_metadata(self):
        view = self.series(TWO)
        self.assertEqual(len(view["timeline"]), 2)
        for entry, key in zip(view["timeline"], ("first", "second")):
            self.assertIsNone(entry["published"])
            self.assertIsNone(entry["published_basis"])
            self.assertEqual(entry["server_last_modified"], self.w["rates"]["last_modified"][key])
            self.assertEqual(entry["provider_prepared"], self.w["rates"]["prepared"][key])
            self.assertEqual(entry["server_last_modified_note"], "server metadata, not a verified publication time")
            self.assertEqual(entry["provider_prepared_note"], "the package's preparation stamp, as printed")
            self.assertTrue(entry["label"].startswith("package received "))
            self.assertNotIn("publi", json.dumps({k: v for k, v in entry.items() if k not in
                                                  ("published", "published_basis", "server_last_modified_note")}).lower())
        reader = data_hub_sources.read_series(*self._family_series(TWO), self.folders)
        self.assertEqual(view["first_held"], reader["first_held"])
        self.assertEqual(set(TIMES) <= set(view["selected"]), True)
        for vintage in view["vintages"]:
            self.assertTrue(set(TIMES) <= set(vintage))

    def test_h15_periods_keep_the_conditions_apart(self):
        view = self.series(TWO)
        items = {item["period"]: item for item in view["periods"]["items"]}
        self.assertEqual(items[self.w["rates"]["nd_then_value"]]["condition"], "null_to_value")
        self.assertEqual(items[self.w["rates"]["revised_day"]]["condition"], "revised")
        self.assertNotIn("held", {item["condition"] for item in view["periods"]["items"]})
        self.assertEqual(sum(view["periods"]["counts"].values()), len(data_hub_series.expected_periods(
            "daily", min(view["first_held"]), "2026-12-14")))
        self.assertEqual(view["revisions"]["changed"][0][0], self.w["rates"]["revised_day"])
        self.assertEqual(view["uses"], catalog.load_catalog()["series"][TWO]["used_by"])
        self.assertEqual(view["plumbing"], catalog.load_catalog()["series"][TWO]["plumbing"])
        self.assertEqual({c["kind"] for c in view["citations"]} - {"freeze_binding", "evaluation"}, set())

    def test_a_closure_is_named_beside_an_unlisted_day(self):
        view = self.series("eia:RWTC")
        named = {item["period"]: item for item in view["periods"]["items"] if item["detail"].get("closure")}
        self.assertEqual(named["2026-11-11"]["condition"], "not_listed")
        self.assertEqual(named["2026-11-11"]["detail"]["closure"], "SIFMA: Veterans Day")

    def test_a_closure_is_named_beside_a_provider_null(self):
        with mock.patch.object(
                catalog, "closures_between",
                lambda calendars, ids, start, end: {start + timedelta(days=n): "SYNTHETIC closure"
                                                    for n in range((end - start).days + 1)}):
            view = self.series(TWO)
        nulls = [item for item in view["periods"]["items"] if item["condition"] == "provider_null"]
        self.assertTrue(nulls)
        self.assertTrue(all(item["detail"]["closure"] == "SYNTHETIC closure" for item in nulls))
        self.assertTrue(all("history" in item["detail"] for item in nulls))

    def test_fred_never_leaks(self):
        view = self.series(FRED_TWO)
        self.assertEqual(view["observations"], [])
        self.assertIsNone(view["revisions"])
        self.assertEqual(view["refresh"], [])
        self.assertEqual(view["header"]["state"], "not_offered")
        self.assertTrue(view["restriction"])
        self.assertEqual(len(view["vintages"]), 1)
        for text in (json.dumps(view), json.dumps(self.overview()), json.dumps(self.series("fred:DGS10"))):
            self.assertNotIn(world.FRED_SENTINEL, text)

    def test_cbs_view(self):
        view = self.series(CBS)
        self.assertEqual([row["period"] for row in view["observations"]], ["2026-08", "2026-09", "2026-10"])
        self.assertEqual({row["period"]: row["value"] for row in view["observations"]}["2026-09"], "2.3")
        self.assertEqual(view["header"]["last"], "2026-10")
        self.assertEqual(view["header"]["state"], self.rows()[CBS]["state"])
        items = {item["period"]: item["condition"] for item in view["periods"]["items"]}
        self.assertEqual(items["2026-09"], "revised")
        self.assertEqual(items["2026-12"], "outside_window")
        self.assertEqual(sum(view["periods"]["counts"].values()), 5)  # 2026-08 .. 2026-12
        # the default comparison is the revised month's two versions; the header counts requests, not versions
        self.assertEqual((view["revisions"]["older"], view["revisions"]["newer"]),
                         ("2026-09:Average 2030:v1", "2026-09:Average 2030:v2"))
        self.assertEqual(view["revisions"]["changed"], [["2026-09", "2.1", "2.3"]])
        self.assertEqual((view["header"]["requests"], view["header"]["vintages"]), (2, 4))

    def test_vintage_and_against_parameters(self):
        hub_id = "eia:RBRTE"
        newer, older = self.w["hub"]["ids"]["prices_newer"], self.w["hub"]["ids"]["prices_older"]
        default = self.series(hub_id)
        self.assertEqual(default["selected"]["vintage_id"], newer)
        chosen = self.series(hub_id, vintage=older, against=newer)
        self.assertEqual(chosen["selected"]["vintage_id"], older)
        self.assertEqual((chosen["revisions"]["older"], chosen["revisions"]["newer"]), (older, newer))
        with self.assertRaises(data_hub_view.VintageUnknown) as raised:
            self.series(hub_id, vintage="nope")
        self.assertEqual(str(raised.exception), f"No vintage nope for {hub_id}.")
        with self.assertRaises(data_hub_view.VintageUnknown):
            self.series(hub_id, against="nope")
        with self.assertRaises(data_hub_view.SeriesUnknown) as raised:
            self.series("eia:NOPE")
        self.assertEqual(str(raised.exception), "No series eia:NOPE in the Data Hub catalog.")

    def test_selected_observations_are_that_vintages(self):
        hub_id = "eia:RBRTE"
        older = self.w["hub"]["ids"]["prices_older"]
        read = data_hub_sources.read_series(*self._family_series(hub_id), self.folders)
        stored = next(v for v in read["vintages"] if v["vintage_id"] == older)
        view = self.series(hub_id, vintage=older)
        self.assertEqual([[row["period"], row["value"]] for row in view["observations"]], stored["observations"])

    def test_compared_observations_are_the_against_vintages_own(self):
        hub_id = "eia:RBRTE"
        newer, older = self.w["hub"]["ids"]["prices_newer"], self.w["hub"]["ids"]["prices_older"]
        read = data_hub_sources.read_series(*self._family_series(hub_id), self.folders)
        held = {v["vintage_id"]: [{"period": p, "value": x} for p, x in v["observations"]] for v in read["vintages"]}
        chosen = self.series(hub_id, vintage=older, against=newer)
        self.assertEqual(chosen["compared_observations"], held[newer])
        default = self.series(hub_id)  # the compared vintage is the other one of the default pair
        self.assertEqual(default["compared_observations"], held[older])
        self.assertEqual(default["observations_basis"], "selected_vintage")

    def test_a_period_only_the_newer_vintage_lists_is_not_in_the_compared_observations(self):
        view = self.series(f"eia:{self.w['hub']['history_series']}")
        compared = {row["period"] for row in view["compared_observations"]}
        only_newer = {row["period"] for row in view["observations"]} - compared
        self.assertTrue(only_newer)
        self.assertEqual(only_newer, set(view["revisions"]["only_newer"]))

    def test_compared_observations_are_empty_without_a_comparison_or_when_restricted(self):
        self.assertEqual(self.series(FRED_TWO)["compared_observations"], [])
        self.assertEqual(self.series(CBS)["compared_observations"], [])  # the composite has no single comparison
        self.assertEqual(self.series(f"eia:{self.w['hub']['refused_series']}")["compared_observations"], [])

    def test_the_cbs_default_names_its_basis(self):
        self.assertEqual(self.series(CBS)["observations_basis"], "newest_version_per_period")
        one = self.series(CBS, vintage=self.series(CBS)["vintages"][0]["vintage_id"])
        self.assertEqual(one["observations_basis"], "selected_vintage")

    def test_reads_write_nothing(self):
        before = tree(self.root)
        self.overview()
        for hub_id in catalog.load_catalog()["series"]:
            self.series(hub_id)
        self.assertEqual(before, tree(self.root))


class MalformedTests(ViewCase):
    """One series whose stored times do not parse never takes the overview, or another series, down."""

    def spoil(self, hub_id, change):
        real = data_hub_sources.read_series

        def spoiled(family, series, folders, **options):
            got = real(family, series, folders, **options)
            if series["hub_id"] == hub_id:
                change(got["vintages"])
            return got
        return mock.patch.object(data_hub_sources, "read_series", spoiled)

    def check(self, change, hub_id="eia:RBRTE"):
        with self.spoil(hub_id, change):
            rows = self.rows()
            one = self.series(hub_id)
            other = self.series("eia:RWTC")
        self.assertEqual(rows[hub_id]["state"], "unverifiable")
        self.assertEqual({h for h, r in rows.items() if r["state"] == "unverifiable"}, {hub_id})
        self.assertEqual(one["header"]["state"], "unverifiable")
        self.assertEqual((one["observations"], one["revisions"], one["first_held"]), ([], None, {}))
        self.assertEqual(one["periods"]["items"][0]["condition"], "unverifiable")
        self.assertNotEqual(other["header"]["state"], "unverifiable")
        self.assertNotIn("Traceback", json.dumps(one))
        return rows[hub_id], one

    def test_a_malformed_period(self):
        def change(vintages):
            vintages[0]["observations"][0][0] = "2026-02-30"
        row, _ = self.check(change)
        self.assertIn("day", row["sentence"])

    def test_a_malformed_retrieved_at(self):
        def change(vintages):
            vintages[0]["retrieved_at"] = "last tuesday"
        self.check(change)

    def test_a_malformed_period_and_cbs_month(self):
        def change(vintages):
            vintages[0]["observations"][0][0] = "2026-13"
        self.check(change, CBS)

    def test_a_malformed_window(self):
        def change(vintages):
            vintages[0]["window"] = ["soon", "later"]
        self.check(change)

    def test_the_route_answers_200(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from second_order import data_hub_api
        app = FastAPI()
        data_hub_api.add_routes(app, self.folders, self.uses, catalog.CONTENT_DIR, lambda: self.now)
        with self.spoil("eia:RBRTE", lambda v: v[0].__setitem__("retrieved_at", "bad")):
            client = TestClient(app)
            self.assertEqual(client.get("/api/data").status_code, 200)
            one = client.get("/api/data/series/eia%3ARBRTE")
        self.assertEqual(one.status_code, 200)
        self.assertEqual(one.json()["header"]["state"], "unverifiable")


class ClosureCostTests(ViewCase):
    def test_closure_is_looked_up_once_per_item(self):
        calls = []
        real = catalog.closures_between

        def counted(*args):
            calls.append(args)
            return real(*args)
        with mock.patch.object(catalog, "closure", side_effect=AssertionError("per-day closure called")), \
                mock.patch.object(catalog, "closures_between", counted):
            view = self.series(TWO)
        self.assertEqual(len(calls), 1)
        self.assertTrue(view["periods"]["items"])

    def test_a_long_h15_span_is_fast(self):
        import time
        real = data_hub_sources.read_series

        def long_span(family, series, folders, **options):
            got = real(family, series, folders, **options)
            if series["hub_id"] == TWO:
                got["vintages"][0]["window"] = ["1962-01-02", got["vintages"][0]["window"][1]]
                got["vintages"][0]["observations"].insert(0, ["1962-01-02", None])
            return got
        started = time.monotonic()
        with mock.patch.object(data_hub_sources, "read_series", long_span):
            view = self.series(TWO)
        self.assertLess(time.monotonic() - started, 8)
        self.assertEqual(sum(view["periods"]["counts"].values()), len(data_hub_series.expected_periods(
            "daily", "1962-01-02", "2026-12-14")))


class H15SourceStateTests(ViewCase):
    """The owner's repro: the imported snapshot is kept, the package folder is gone."""

    def setUp(self):
        super().setUp()
        empty = self.root / "empty-market"
        empty.mkdir()
        self.repro = dataclasses.replace(self.folders, market=empty)

    def test_the_overview_row_says_what_is_retained(self):
        view = self.overview(folders=self.repro)
        rows = self.rows(view)
        for hub_id in (TWO, f"h15:{world.TEN}"):
            row = rows[hub_id]
            self.assertEqual(row["state"], "snapshot_without_package", hub_id)
            self.assertEqual(row["vintages"], 0)
            self.assertEqual(row["sentence"], data_hub_rates.h15_series(
                self.repro, hub_id.split(":", 1)[1])["problem"])
        for hub_id, row in rows.items():
            if hub_id.startswith("h15:"):
                self.assertNotIn("never requested", row["sentence"].lower())

    def test_the_series_reply_never_says_never_requested(self):
        for hub_id in (TWO, f"h15:{world.TEN}"):
            reply = data_hub_view.series_view(hub_id, catalog.CONTENT_DIR, self.repro, self.uses, self.now)
            self.assertNotIn("never requested", json.dumps(reply).lower(), hub_id)
            self.assertEqual(reply["header"]["state"], "snapshot_without_package", hub_id)
            self.assertEqual(reply["header"]["sentence"], reply["header"]["problem"], hub_id)

    def test_a_package_that_does_not_verify_is_its_own_state(self):
        package = next((self.folders.market / "packages").glob("*/package.zip"))
        package.chmod(0o600)
        package.write_bytes(package.read_bytes() + b"x")
        row = self.rows()[TWO]
        self.assertEqual(row["state"], "package_does_not_verify")
        self.assertEqual(row["sentence"], data_hub_rates.h15_series(self.folders, world.TWO)["problem"])
        self.assertEqual(self.series(TWO)["header"]["state"], "package_does_not_verify")

    def test_the_unverifiable_branch_trusts_only_the_two_does_not_verify_states(self):
        from second_order import data_hub_rows
        family = next(f for f in catalog.load_catalog()["families"] if f["id"] == "h15")
        series = catalog.load_catalog()["series"][TWO]
        base = {"state": "unverifiable", "problem": "an engine refusal", "vintages": [], "first_held": {}}
        for source_state, expected in (("package_unvalidated", "unverifiable"), ("store_unreadable", "store_unreadable"),
                                       ("package_does_not_verify", "package_does_not_verify"),
                                       ("snapshot_does_not_verify", "snapshot_does_not_verify")):
            got = {**base, "extras": {"source_state": source_state}}
            row = data_hub_rows.summary(family, series, got, {}, self.now)
            self.assertEqual(row["state"], expected, source_state)

    def test_other_families_keep_their_states(self):
        before = self.rows()
        after = self.rows(self.overview(folders=self.repro))
        for hub_id, row in after.items():
            if not hub_id.startswith("h15:"):
                self.assertEqual(row["state"], before[hub_id]["state"], hub_id)


class HeldStateTests(ViewCase):
    """Each row and reply says what is held: "Never stored" only when nothing is stored, "never requested" only when
    nothing at all is recorded."""

    def stated(self, hub_id, **given):
        view = self.series(hub_id, **given)
        return self.rows()[hub_id], view

    def test_a_refusal_then_a_stored_file_is_a_timeline_fact_only(self):
        ids = self.w["hub"]["ids"]
        row, view = self.stated(f"eia:{world.VIEW_REFUSED_THEN_STORED}")
        for stated in (row, view["header"]):
            self.assertEqual((stated["state"], stated["sentence"]),
                             ("refresh_due", "Refresh due: last requested 2026-12-04, 10 days ago."))
            self.assertEqual(stated["newest_retrieved_at"], world.LATER_WEEKLY.isoformat())
        self.assertIsNone(view["header"]["refusal"])
        self.assertNotIn("never stored", json.dumps(view).lower())
        self.assertEqual([(e["vintage_id"], e["state"]) for e in view["timeline"]],
                         [(ids["refused_first"], "refused"), (ids["stored_after"], "stored")])
        self.assertEqual({o["period"]: o["value"] for o in view["observations"]}, world.STORED_AFTER)

    def test_a_stored_file_then_a_refusal_reads_last_request_failed(self):
        ids = self.w["hub"]["ids"]
        row, view = self.stated(f"eia:{world.VIEW_STORED_THEN_REFUSED}")
        refused = next(v for v in view["vintages"] if v["vintage_id"] == ids["refused_after"])
        for stated in (row, view["header"]):
            self.assertEqual((stated["state"], stated["sentence"]),
                             ("last_request_failed", "The last request failed; values shown are from 2026-11-20."))
            self.assertEqual(stated["newest_retrieved_at"], world.LATER_WEEKLY.isoformat())
        self.assertIsNone(view["header"]["refusal"])
        self.assertEqual(view["header"]["problem"], refused["problem"])
        self.assertEqual(view["selected"]["vintage_id"], ids["stored_first"])  # the stored values stay charted
        self.assertEqual({o["period"]: o["value"] for o in view["observations"]}, world.STORED_FIRST)
        chosen = self.series(f"eia:{world.VIEW_STORED_THEN_REFUSED}", vintage=ids["refused_after"])
        self.assertEqual((chosen["observations"], chosen["compared_observations"]), ([], []))

    def test_never_stored_names_the_refusal_and_its_day(self):
        row, view = self.stated(f"eia:{world.VIEW_REFUSED}")
        problem = view["header"]["refusal"]["problem"]
        for stated in (row, view["header"]):
            self.assertEqual((stated["state"], stated["sentence"]),
                             ("never_stored", f"Never stored: the newest request, on 2026-11-23, was refused: {problem}"))
            self.assertEqual(stated["newest_retrieved_at"], world.HISTORY_RETRIEVED.isoformat())

    def test_only_unverifiable_vintages_read_unverifiable(self):
        family = next(f for f in catalog.load_catalog()["families"] if f["id"] == "eia-weekly")
        series = catalog.load_catalog()["series"][f"eia:{world.VIEW_REFUSED}"]
        problem = "SYNTHETIC: this file does not verify"
        vintage = {"vintage_id": "v1", "kind": "snapshot", "source": "api", "retrieved_at": "2026-11-23T15:00:00+00:00",
                   "published": None, "published_basis": None, "server_last_modified": None,
                   "provider_prepared": None, "window": ["2026-11-01", "2026-11-23"], "state": "unverifiable",
                   "problem": problem, "record_changed": False, "observations": []}
        got = {"state": "ok", "problem": None, "vintages": [vintage], "first_held": {}, "extras": {}}
        row = data_hub_rows.summary(family, series, got, desk_freshness.load_rules(), self.now)
        self.assertEqual((row["state"], row["problem"], row["newest_retrieved_at"]),
                         ("unverifiable", problem, vintage["retrieved_at"]))
        self.assertIn(problem, row["sentence"])

    def test_old_provider_price_files_alone_read_terms_changed(self):
        alone = self.root / "fred-only"
        fuels_fakes.write_fred_snapshot(alone)
        rows = self.rows(self.overview(folders=dataclasses.replace(self.folders, fuels_snapshots=alone)))
        prices = [hub_id for hub_id, s in catalog.load_catalog()["series"].items() if s["family"] == "eia-prices"]
        for hub_id in prices:
            self.assertEqual((rows[hub_id]["state"], rows[hub_id]["sentence"]),
                             ("terms_changed", fuels_view.OLD_PROVIDER), hub_id)

    def test_an_unreadable_store_leaves_the_desk_family_unknown(self):
        bad = self.root / "not-a-database.db"
        bad.write_bytes(b"not a database" * 50)
        view = self.overview(folders=dataclasses.replace(self.folders, store=bad))
        h15 = next(family for family in view["families"] if family["id"] == "h15")
        self.assertEqual((h15["desk_family_empty"], h15["desk_family_note"]), (None, None))


class TermsChangedTests(ViewCase):
    """A committed record edited after the files were taken: the files' terms differ from it (fuels_view's check)."""

    def setUp(self):
        super().setUp()
        content = self.root / "edited-record"
        shutil.copytree(self.folders.fuels_content, content)
        for name, series_id in (("sources.json", "RBRTE"), ("weekly-sources.json", "WDISTUS1")):
            doc = json.loads((content / name).read_text(encoding="utf-8"))
            next(e for e in doc["series"] if e["series_id"] == series_id)["eia_units"] = "SYNTHETIC"
            (content / name).write_bytes(json.dumps(doc).encode("utf-8"))
        self.folders = dataclasses.replace(self.folders, fuels_content=content)

    def test_the_vintages_are_flagged_and_the_series_reads_terms_changed(self):
        rows = self.rows()
        for hub_id in ("eia:RBRTE", "eia:WDISTUS1"):
            view = self.series(hub_id)
            for stated in (rows[hub_id], view["header"]):
                self.assertEqual((stated["state"], stated["sentence"]), ("terms_changed", fuels_view.TERMS_CHANGED))
            self.assertTrue(view["vintages"] and all(v["terms_changed"] for v in view["vintages"]), hub_id)
            self.assertTrue(all(entry["terms_changed"] for entry in view["timeline"]), hub_id)
            self.assertTrue(view["observations"], hub_id)  # flagged, not withheld: the Hub shows what was held
        for hub_id in ("eia:RWTC", f"eia:{world.VIEW_REFUSED_THEN_STORED}"):
            view = self.series(hub_id)
            self.assertNotEqual(rows[hub_id]["state"], "terms_changed", hub_id)
            self.assertFalse(any(v["terms_changed"] for v in view["vintages"]), hub_id)


class TermsMarksTests(ViewCase):
    """The sides of a revisions pair are the reply's revisions.older and .newer; whether each was held under an earlier
    source-terms record is that vintage's own terms_changed. RNGWHHD's older price file was taken under an earlier
    record (data_hub_world); a committed record edited back to it, or to a third text, moves the flag."""

    def sides(self, hub_id, content=None):
        folders = self.folders if content is None else dataclasses.replace(self.folders, fuels_content=content)
        view = data_hub_view.series_view(hub_id, catalog.CONTENT_DIR, folders, self.uses, self.now)
        flagged = {v["vintage_id"]: v["terms_changed"] for v in view["vintages"]}
        self.assertEqual(flagged, {e["vintage_id"]: e["terms_changed"] for e in view["timeline"]}, hub_id)
        return view, (flagged[view["revisions"]["older"]], flagged[view["revisions"]["newer"]])

    def record(self, folder, basis):
        return world.edited_record(self.folders.fuels_content, self.root / folder, world.PRICES_FILE,
                                   world.TERMS_SERIES, basis=basis)

    def test_older_only_newer_only_both_and_neither(self):
        hub_id, ids = f"eia:{world.TERMS_SERIES}", self.w["hub"]["ids"]
        older, older_sides = self.sides(hub_id)
        newer, newer_sides = self.sides(hub_id, self.record("as-before", world.EARLIER_BASIS))
        both, both_sides = self.sides(hub_id, self.record("third", "SYNTHETIC: a third basis."))
        neither, neither_sides = self.sides("eia:RBRTE")
        self.assertEqual([older_sides, newer_sides, both_sides, neither_sides],
                         [(True, False), (False, True), (True, True), (False, False)])
        self.assertEqual((older["revisions"]["older"], older["revisions"]["newer"]),
                         (ids["prices_older"], ids["prices_newer"]))
        for view in (newer, both):  # numbers compared as held, counts unchanged, nothing withheld
            for key in ("revisions", "observations", "compared_observations"):
                self.assertEqual(view[key], older[key], key)
        self.assertTrue(older["observations"] and older["compared_observations"])
        # the flagged older file is the compared one; the newest is not flagged, so the state stays ordinary
        self.assertEqual((older["selected"]["vintage_id"], older["selected"]["terms_changed"]), (ids["prices_newer"], False))
        self.assertNotIn(older["header"]["state"], ("terms_changed", "unverifiable"))
        self.assertEqual(self.rows()[hub_id]["state"], older["header"]["state"])
        self.assertEqual(newer["header"]["state"], "terms_changed")
        self.assertFalse(any(v["terms_changed"] for v in neither["vintages"] + neither["timeline"]))


class TimelineProblemTests(ViewCase):
    """A refused or unverifiable vintage's timeline entry carries its own stored problem, verbatim; a stored one, and
    every restricted (FRED) one, carries none."""

    def test_a_refused_row_carries_its_own_problem_and_a_stored_row_none(self):
        refused = self.series(f"eia:{world.VIEW_REFUSED}")
        (entry,) = refused["timeline"]
        self.assertEqual((entry["state"], entry["problem"]), ("refused", refused["vintages"][0]["problem"]))
        self.assertEqual(entry["problem"], refused["header"]["refusal"]["problem"])
        self.assertTrue(entry["problem"])
        mixed = self.series(f"eia:{world.VIEW_STORED_THEN_REFUSED}")
        problems = {v["vintage_id"]: v["problem"] for v in mixed["vintages"]}
        self.assertEqual([(e["state"], e["problem"]) for e in mixed["timeline"]],
                         [("stored", None), ("refused", problems[self.w["hub"]["ids"]["refused_after"]])])
        self.assertTrue(all(e["problem"] is None for e in self.series(TWO)["timeline"]))

    def test_a_restricted_timeline_never_carries_a_problem(self):
        for hub_id in (FRED_TWO, "fred:DGS10"):
            view = self.series(hub_id)
            for item in view["timeline"] + view["vintages"]:
                self.assertEqual((item["problem"], item["terms_changed"]), (None, False), hub_id)
        self.assertTrue(self.series(FRED_TWO)["timeline"])
        real = data_hub_sources.read_series

        def spoiled(family, series, folders, **options):  # a FRED vintage given a stored problem: still never in the timeline
            got = real(family, series, folders, **options)
            if series["hub_id"] == FRED_TWO:
                got["vintages"][0].update(state="refused", problem="SYNTHETIC: a stored problem", terms_changed=True)
            return got
        with mock.patch.object(data_hub_sources, "read_series", spoiled):
            view = self.series(FRED_TWO)
        self.assertTrue(view["vintages"] and view["timeline"])
        for item in view["timeline"] + view["vintages"]:
            self.assertEqual((item["problem"], item["terms_changed"]), (None, False))


class FixtureTests(ViewCase):
    def setUp(self):
        from second_order import market_package

        # The H.15 snapshot ID hashes the parser's library label. Keep the label
        # used to generate the fixture while running the host's actual parser.
        self.enterContext(mock.patch.dict(market_package.PARSER, library="expat expat_2.6.4"))
        super().setUp()

    def test_frontend_fixtures(self):
        served = {
            "data-hub-overview.json": self.overview(),
            "data-hub-series-weekly.json": self.series(f"eia:{self.w['hub']['history_series']}"),
            "data-hub-series-refused.json": self.series(f"eia:{self.w['hub']['refused_series']}"),
            "data-hub-series-h15.json": self.series(TWO),
            "data-hub-series-fred.json": self.series(FRED_TWO),
            "data-hub-series-cbs.json": self.series(CBS),
        }
        for name, body in served.items():
            text = json.dumps(body)
            self.assertNotIn(str(self.root), text, name)
            self.assertNotIn(self.root.name, text, name)
            path = FIXTURES / name
            if os.environ.get(WRITE_FIXTURES):
                path.write_bytes((json.dumps(body, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8"))
            else:
                self.assertEqual(body, json.loads(path.read_text(encoding="utf-8")),
                                 f"{name} is stale; regenerate it with {WRITE_FIXTURES}=1 python -m unittest "
                                 "tests.test_data_hub_view")


class ImportTests(unittest.TestCase):
    FORBIDDEN = {"httpx", "fuels_eia", "fuels_weekly_eia", "fuels_weekly_file", "fred", "market_retrieval",
                 "h15_research", "evaluation", "assessment"}

    def test_no_network_module_imported(self):
        import ast
        files = sorted((ROOT / "second_order").glob("data_hub_*.py"))
        self.assertIn("data_hub_view.py", [f.name for f in files])
        self.assertIn("data_hub_api.py", [f.name for f in files])
        for path in files:
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name.split(".")[-1] for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [(node.module or "").split(".")[-1]] + [alias.name for alias in node.names]
                self.assertFalse(self.FORBIDDEN & set(names), f"{path.name} imports {self.FORBIDDEN & set(names)}")


if __name__ == "__main__":
    unittest.main()
