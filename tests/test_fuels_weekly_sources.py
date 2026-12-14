import copy
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from second_order.fuels_weekly_sources import (BALANCE_ROLES, KINDS, PAGE_ROLES, PAGES, RANGE_ROLES, ROLES, ROUTES,
                                               SERIES, UNITS, VISIBLE, WEEKLY_CREDIT, WEEKLY_SOURCES_VERSION,
                                               FuelsRefused, check_weekly_sources, load_weekly_sources,
                                               weekly_attribution)

ROOT = Path(__file__).resolve().parent.parent
FROZEN = ROOT / "tests" / "fixtures" / "release-note-0.1-0ab4a1af" / "weekly"


class FuelsWeeklySourcesTests(unittest.TestCase):
    def test_the_committed_record_loads(self):
        record, digest = load_weekly_sources()
        self.assertEqual([s["role"] for s in record["series"]], list(ROLES))
        self.assertEqual([s["series_id"] for s in record["series"]], [SERIES[r] for r in ROLES])
        self.assertEqual([(s["eia_route"], s["url"]) for s in record["series"]],
                         [(ROUTES[r], PAGES[r]) for r in ROLES])
        self.assertEqual(record["credit"], WEEKLY_CREDIT)
        self.assertEqual([s["role"] for s in record["series"] if s["range"]], list(RANGE_ROLES))
        self.assertEqual(VISIBLE, ("utilization", "gross_inputs", "gasoline_stocks", "distillate_stocks"))
        self.assertTrue(all(s["cadence"] == "weekly" and s["public"] == "not_assessed" for s in record["series"]))
        self.assertRegex(digest, "^[0-9a-f]{64}$")

    def test_the_terms_ids_are_the_eight_listed(self):
        record, _ = load_weekly_sources()
        self.assertEqual([t["id"] for t in record["terms"]],
                         ["eia-reuse", "eia-api-terms", "eia-wpsr-notes", "eia-weekly-stocks-notes",
                          "eia-weekly-inputs-notes", "eia-weekly-production-notes", "eia-weekly-trade-notes",
                          "eia-weekly-supplied-notes"])
        self.assertEqual([t["read_on"] for t in record["terms"]], ["2026-11-16"] * 5 + ["2026-12-13"] * 3)

    def test_version_0_2(self):
        record, _ = load_weekly_sources()
        self.assertEqual(WEEKLY_SOURCES_VERSION, "fuels-weekly-sources-0.2")
        self.assertEqual(record["sources_version"], "fuels-weekly-sources-0.2")
        self.assertEqual(record["prepared_on"], "2026-12-13")

    def test_version_0_1_refused(self):
        self.assertIn("sources_version", self._refused(lambda r: r.update(sources_version="fuels-weekly-sources-0.1")))

    def test_roles_append_after_page_roles(self):
        self.assertEqual(len(PAGE_ROLES), 11)
        self.assertEqual(ROLES, PAGE_ROLES + BALANCE_ROLES)
        self.assertEqual(BALANCE_ROLES, ("distillate_production", "distillate_imports", "distillate_exports",
                                         "distillate_supplied"))
        self.assertEqual([SERIES[r] for r in BALANCE_ROLES], ["WDIRPUS2", "WDIIMUS2", "WDIEXUS2", "WDIUPUS2"])
        self.assertEqual(VISIBLE, ("utilization", "gross_inputs", "gasoline_stocks", "distillate_stocks"))

    def test_export_description_matches_the_eia_series(self):
        record, _ = load_weekly_sources()
        by_id = {entry["series_id"]: entry for entry in record["series"]}
        self.assertEqual(by_id["WDIEXUS2"]["eia_description"],
                         "U.S. Exports of Total Distillate (Thousand Barrels per Day)")

    def test_balance_entries(self):
        record, _ = load_weekly_sources()
        routes = ["petroleum/pnp/wprodrb", "petroleum/move/wkly", "petroleum/move/wkly", "petroleum/cons/wpsup"]
        notes = ["eia-weekly-production-notes", "eia-weekly-trade-notes", "eia-weekly-trade-notes",
                 "eia-weekly-supplied-notes"]
        for entry, role, route, note in zip(record["series"][11:], BALANCE_ROLES, routes, notes):
            self.assertEqual((entry["role"], entry["eia_route"], ROUTES[role]), (role, route, route))
            self.assertEqual((entry["kind"], KINDS[role], entry["unit"], UNITS[role]),
                             ("rate", "rate", "kb_per_day", "kb_per_day"))
            self.assertEqual(entry["eia_units"], "MBBL/D")
            self.assertEqual(entry["terms"], ["eia-reuse", "eia-api-terms", "eia-wpsr-notes", note])
            self.assertIs(entry["range"], False)

    def test_page_entries_unchanged(self):
        record, _ = load_weekly_sources()
        stored = {}
        for path in sorted(FROZEN.glob("*.json")):
            for series_id, entry in json.loads(path.read_text(encoding="utf-8"))["series"].items():
                stored[series_id] = entry["terms"]
        self.assertEqual(len(stored), 11)
        for entry in record["series"][:11]:
            self.assertEqual(entry, stored[entry["series_id"]])

    def _refused(self, change):
        record, _ = load_weekly_sources()
        change(record)
        with self.assertRaises(FuelsRefused) as caught:
            check_weekly_sources(record)
        self.assertEqual(caught.exception.status, 500)
        return str(caught.exception)

    def test_roles_out_of_order_are_refused(self):
        self._refused(lambda r: r["series"].reverse())

    def test_a_series_id_other_than_its_roles_is_refused(self):
        self._refused(lambda r: r["series"][0].update(series_id="WGIRIUS2"))

    def test_a_route_other_than_its_roles_is_refused(self):
        self._refused(lambda r: r["series"][0].update(eia_route="petroleum/stoc/wstk"))

    def test_range_true_outside_the_range_roles_is_refused(self):
        self._refused(lambda r: r["series"][0].update(range=True))

    def test_a_label_with_diesel_but_without_fuel_oils_is_refused(self):
        self.assertIn("label", self._refused(lambda r: r["series"][7].update(label="Diesel stocks")))

    def test_a_missing_file_is_503(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(FuelsRefused) as caught:
                load_weekly_sources(Path(folder))
        self.assertEqual(caught.exception.status, 503)

    def test_a_file_that_is_not_strict_json_is_500(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "weekly-sources.json").write_text("{not json", encoding="utf-8")
            with self.assertRaises(FuelsRefused) as caught:
                load_weekly_sources(Path(folder))
        self.assertEqual(caught.exception.status, 500)

    def test_attribution_names_eia_the_title_the_series_and_the_retrieval_date(self):
        record, _ = load_weekly_sources()
        entry = record["series"][0]
        self.assertEqual(weekly_attribution(entry, date(2026, 11, 16)),
                         "Source: U.S. Energy Information Administration, U.S. Percent Utilization of Refinery "
                         "Operable Capacity [WPULEUS3], retrieved November 16, 2026; " + PAGES["utilization"] + ".")
        self.assertNotIn("retrieved", weekly_attribution(entry, None))


if __name__ == "__main__":
    unittest.main()
