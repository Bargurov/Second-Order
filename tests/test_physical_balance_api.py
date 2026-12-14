"""Read route and display contract, using SYNTHETIC observations only."""
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fuels_weekly_fakes as fakes
from balance_season_fakes import flat_table
from second_order import balance_fuels, physical_balance_api as api
from second_order.balance_definition import load_definition
from second_order.fuels_sources import CONTENT_DIR


class PhysicalBalanceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "weekly"
        self.folder.mkdir()
        app = FastAPI()
        api.add_routes(app, fuels_content=CONTENT_DIR, fuels_weekly=self.folder)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def get(self, week=None):
        result = self.client.get("/api/fuels/balance", params={} if week is None else {"week": week})
        self.assertEqual(result.status_code, 200)
        data = result.json()
        self.assertFalse(data["provider_called"])
        return data

    def test_no_store_and_invalid_or_unheld_date(self):
        self.assertEqual(self.get()["state"], "withheld")
        for bad in ("2026-12-03", "2026-12-32", "", "20261204", "0001-01-05"):
            response = self.client.get("/api/fuels/balance", params={"week": bad})
            self.assertEqual(response.status_code, 422)
        fakes.write_weekly_snapshot(self.folder)
        self.assertEqual(self.get("2041-12-06")["state"], "withheld")

    def test_complete_week_only_named_exclusion_and_exact_reconciliation(self):
        full, _ = fakes.write_mixed_store(self.folder)
        page = self.get()
        self.assertTrue(page["synthetic"])
        self.assertEqual(page["week"], fakes.LATEST.isoformat())
        self.assertEqual(page["later"]["vintage"], full)
        self.assertEqual(page["later"], page["first_held"])
        balance = page["later"]["balance"]
        self.assertTrue(balance["closes"])
        self.assertEqual(sum(t["contribution"] for t in balance["terms"]) + balance["closure_residual"],
                         balance["stock"]["change"])
        self.assertEqual(balance["terms"][-1]["class"], "residual")
        season = page["later"]["season"]
        self.assertEqual(season["week"]["years"], [2025, 2024, 2023, 2022])
        self.assertEqual(season["week"]["excluded"][0]["year"], 2021)
        self.assertIn("undercount", season["week"]["excluded"][0]["reason"])
        self.assertEqual(len(season["stock_level_range"]["weeks"]), 5)
        self.assertIsNone(page["later"]["checks"]["mode"])
        self.assertEqual(page["later"]["checks"]["review"], "unreviewed")
        self.assertIsNone(page["later"]["published"])
        self.assertIn("WDIUPUS2", page["later"]["attribution"]["supplied"])
        self.assertEqual(page, self.get(page["week"]))

    def test_history_release_belongs_only_to_latest_week(self):
        datasets = fakes.weekly_datasets()
        for n, series in enumerate(("WDISTUS1", "WDIRPUS2", "WDIIMUS2", "WDIEXUS2", "WDIUPUS2")):
            fakes.write_history_snapshot(self.folder, fakes.RETRIEVED + timedelta(hours=n), datasets[series], series)
        latest = self.get()["later"]
        self.assertEqual(latest["published"], "2026-11-11")
        self.assertEqual(len(set(latest["sources"].values())), 5)
        old = self.get("2026-10-30")["later"]
        self.assertIsNone(old["published"])
        self.assertEqual(old["release_date"], "2026-11-11")

    def test_approved_holiday_exception_without_extrapolation(self):
        schedule = api._schedule(CONTENT_DIR, date(2027, 2, 12))
        self.assertEqual(schedule[date(2027, 2, 12)].isoformat(), "2027-02-18T12:00:00-05:00")
        self.assertNotIn(date(2027, 5, 14), api._schedule(CONTENT_DIR, date(2027, 5, 14)))

    def test_snapshot_tampering_hides_values(self):
        name = fakes.write_weekly_snapshot(self.folder)
        (self.folder / (name + ".json")).write_bytes(b"{}")
        page = self.get()
        self.assertIn("verification", page["problem"])
        self.assertIsNone(page["later"])

    def test_single_vintage_per_reading_and_revision_breaks_closure(self):
        first = fakes.write_weekly_snapshot(self.folder)
        old = self.get()["first_held"]
        second = fakes.write_weekly_snapshot(self.folder, retrieved=fakes.RETRIEVED + timedelta(days=1),
                                            bends={"distillate_supplied": {fakes.LATEST: "30"}})
        page = self.get()
        self.assertEqual(page["first_held"], old)
        self.assertEqual(page["first_held"]["vintage"], first)
        self.assertEqual(page["later"]["vintage"], second)
        self.assertEqual(page["revisions"][0]["role"], "supplied")
        self.assertFalse(page["later"]["balance"]["closes"])
        self.assertEqual(page["later"]["checks"]["reason"], "does_not_close")
        self.assertFalse(page["later"]["checks"]["readings"])

    def test_withheld_inside_window_or_too_few_comparisons(self):
        fakes.write_weekly_snapshot(self.folder)
        for day in ("2021-10-29", "2022-03-04"):
            page = self.get(day)
            self.assertIsNone(page["later"]["balance"]["stock"]["change"])
            self.assertIn("undercount", page["later"]["balance"]["problem"])
        week = self.get("2023-04-07")["later"]["season"]["week"]
        self.assertIsNone(week["stock_change"])
        self.assertIn("four", week["problem"])
        self.assertEqual(len(week["years"]) + len(week["excluded"]), 5)

    def test_refused_series_visible_but_raw_provider_error_omitted(self):
        fakes.write_weekly_snapshot(self.folder, rows={"WDIUPUS2": {"units": "SYNTHETIC-PRIVATE"}})
        page = self.get()
        self.assertEqual(page["state"], "withheld")
        self.assertIn("Product supplied", page["problem"])
        self.assertEqual(page["skipped"][0]["state"], "refused")
        self.assertNotIn("SYNTHETIC-PRIVATE", str(page))

    def test_mixed_retrieval_withheld(self):
        fakes.write_weekly_snapshot(self.folder, bends={"distillate_production": {fakes.LATER_WEEK: "4900"}})
        page = self.get()
        self.assertEqual(page["state"], "withheld")
        self.assertIn("mixed", page["problem"])

    def test_repeated_and_skipped_weeks_are_named_on_both_windows(self):
        definition = load_definition("us-distillate-weekly")[0]
        for end, flag in ((date(2016, 3, 4), "repeated_week"), (date(2027, 3, 5), "skipped_week")):
            table = flat_table(end - timedelta(weeks=270), end)
            for kind, week in (("four_week", end), ("later", end - timedelta(weeks=3))):
                rows = getattr(balance_fuels, kind + "_comparison")(
                    definition, table, week, balance_fuels.reference_map(
                        [week + timedelta(weeks=i) for i in range(-3, 4)]))
                self.assertEqual(api.window(rows)["calendar_flags"][0]["code"], flag)


if __name__ == "__main__":
    unittest.main()
