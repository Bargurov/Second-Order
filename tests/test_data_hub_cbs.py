"""The Data Hub's CBS reader and the CBS row and reply, on SYNTHETIC folders written through cbs_cpi.refresh with
cbs_fakes."""
import dataclasses
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cbs_fakes
import data_hub_world as world
from second_order import cbs_cpi, data_hub_catalog, data_hub_cbs, data_hub_series, data_hub_view, desk_collect
from second_order import desk_freshness, israel_sources
from second_order.data_hub_sources import Folders, read_series

CATALOG = data_hub_catalog.load_catalog()
HUB_ID = "cbs:120010"


def no_closure(period):
    return None


class CbsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_catalog_and_commands_cover_the_three_monitor_series(self):
        family = next(f for f in CATALOG["families"] if f["reader"] == "cbs-cpi")
        self.assertEqual({int(s["source_id"]) for s in family["series"]}, set(cbs_cpi.SERIES_TABLE))
        for code in (*cbs_cpi.SERIES_TABLE, "all"):
            self.assertTrue(any(f"refresh --series {code}" in row["command"] for row in family["refresh"]))
        for module in Path(data_hub_cbs.__file__).parent.glob("data_hub_*.py"):
            self.assertNotRegex(module.read_text(encoding="utf-8"), r"\bday\s*(?:==|=)\s*15\b")

    def test_components_are_separate_and_a_wrong_series_in_the_folder_is_withheld(self):
        for code, pct in ((140690, "4.5"), (110045, "0.8")):
            folder = self.root / "series" / str(code)
            month = cbs_fakes.month(2026, 10, "101.1", percent_year=pct)
            cbs_cpi.refresh(folder, cbs_fakes.Network(cbs_fakes.of_series(code, month)),
                            cbs_fakes.clock("2026-11-20T09:00:00+00:00", "2026-11-20T09:00:01+00:00"), 1, series=code)
            got = data_hub_cbs.cbs_series(self.root, code)
            self.assertEqual(got["extras"]["months"][0]["percent_year"], pct)
        wrong = self.root / "wrong" / "series" / "140690"
        wrong.parent.mkdir(parents=True)
        (self.root / "series" / "110045").rename(wrong)
        self.assertEqual(data_hub_cbs.cbs_series(self.root / "wrong", 140690)["state"], "unverifiable")

    def test_plan_uses_the_shared_calendar_including_early_release_and_expires(self):
        calendar = israel_sources.load_cbs_calendar()
        for at in (world.VIEW_NOW, world.VIEW_NOW.replace(year=2027, month=1), world.VIEW_NOW.replace(year=2028)):
            expect = israel_sources.next_cbs_release(calendar, at)
            got = data_hub_cbs.cbs_series(None, 120010, now=at)
            self.assertEqual(got["extras"]["next_release"], expect)
            folders, uses = world.empty_view_machine(self.root)
            page = data_hub_view.series_view("cbs:140690", data_hub_catalog.CONTENT_DIR, folders, uses, at)
            self.assertEqual(page["next_release"], expect)
            commands = [item["command"] for item in page["refresh"]]
            self.assertEqual(commands[0], "python -m second_order cbs refresh --series 140690")
            self.assertIn("python -m second_order cbs refresh --series all", commands)
            self.assertNotIn("python -m second_order cbs refresh", commands)

    def test_cbs_versions_are_revisions(self):
        got = data_hub_cbs.cbs_series(world.write_cbs_world(self.root), cbs_cpi.SERIES)
        self.assertEqual(got["state"], "ok")
        self.assertEqual({v["kind"] for v in got["vintages"]}, {"cbs_version"})
        by_month = {}
        for vintage in got["vintages"]:
            by_month.setdefault(vintage["observations"][0][0], []).append(vintage)
        self.assertEqual({k: len(v) for k, v in by_month.items()}, {"2031-01": 1, "2031-02": 2, "2031-03": 1})
        february = by_month["2031-02"]
        self.assertEqual([v["observations"][0][1] for v in february], ["2.1", "2.3"])  # the charted figure
        self.assertEqual([v["retrieved_at"] for v in february], ["2031-03-05T09:00:01+00:00", "2031-04-05T09:00:01+00:00"])
        self.assertTrue(all(v["published"] is None and v["server_last_modified"] is None for v in got["vintages"]))
        self.assertEqual(data_hub_series.conditions(got["vintages"], ["2031-02"], no_closure)["2031-02"]["condition"],
                         "revised")
        months = {(m["period"], m["version"]): m for m in got["extras"]["months"]}
        self.assertEqual((months["2031-02", 2]["value"], months["2031-02", 2]["percent"],
                          months["2031-02", 2]["base_desc"]), ("100.7", "0.7", "Average 2030"))

    def test_cbs_two_bases_never_compared(self):
        refreshes = (
            ((cbs_fakes.month(2031, 1, "100.0", "0.1", "2.0"), cbs_fakes.month(2031, 2, "100.5", "0.5", "2.1")),
             "2031-03-05T09:00:00+00:00", "2031-03-05T09:00:01+00:00"),
            ((cbs_fakes.month(2031, 2, "50.0", "0.5", "9.9", base="Average 2035"),),
             "2031-04-05T09:00:00+00:00", "2031-04-05T09:00:01+00:00"))
        got = data_hub_cbs.cbs_series(world.write_cbs_world(self.root, refreshes), cbs_cpi.SERIES)
        stored = [v["observations"][0][0] for v in got["vintages"] if v["state"] == "stored"]
        self.assertEqual(stored, ["2031-01"])  # a month under two bases is not charted, so never compared
        self.assertEqual(got["extras"]["base_conflicts"], ["2031-02"])
        both = [m for m in got["extras"]["months"] if m["period"] == "2031-02"]
        self.assertEqual({m["base_desc"] for m in both}, {"Average 2030", "Average 2035"})
        self.assertEqual({m["percent_year"] for m in both}, {"2.1", "9.9"})  # both kept, as stored
        # both versions are held, unverifiable as one identity, with a sentence naming both bases and no value
        conflict = [v for v in got["vintages"] if v["state"] == "unverifiable"]
        self.assertEqual([(v["window"], v["observations"]) for v in conflict], [(["2031-02", "2031-02"], [])] * 2)
        for vintage in conflict:
            self.assertIn("Average 2030", vintage["problem"])
            self.assertIn("Average 2035", vintage["problem"])
        found = data_hub_series.conditions(got["vintages"], ["2031-02"], no_closure)["2031-02"]
        self.assertEqual(found["condition"], "unverifiable")  # never "outside_window" (not requested)
        self.assertEqual(found["detail"]["problem"], conflict[-1]["problem"])

    def test_cbs_failed_refreshes_only(self):
        refreshes = ((None, "2031-03-05T09:00:00+00:00", "2031-03-05T09:00:01+00:00"),)
        got = data_hub_cbs.cbs_series(world.write_cbs_world(self.root, refreshes), cbs_cpi.SERIES)
        self.assertEqual((got["state"], got["vintages"]), ("not_held", []))
        self.assertEqual(got["extras"]["source_state"], "last_request_failed")
        self.assertEqual(got["problem"], "No answer from CBS (OSError).")  # the failed attempt's own detail
        self.assertEqual(got["extras"]["requests"], {"count": 1, "newest_at": "2031-03-05T09:00:01+00:00",
                                                     "newest_failed": True, "stored_at": None})

    def test_cbs_every_month_under_two_bases(self):
        refreshes = (((cbs_fakes.month(2031, 1, "100.0", "0.1", "2.0"),),
                      "2031-03-05T09:00:00+00:00", "2031-03-05T09:00:01+00:00"),
                     ((cbs_fakes.month(2031, 1, "50.0", "0.1", "9.0", base="Average 2035"),),
                      "2031-04-05T09:00:00+00:00", "2031-04-05T09:00:01+00:00"))
        got = data_hub_cbs.cbs_series(world.write_cbs_world(self.root, refreshes), cbs_cpi.SERIES)
        self.assertEqual(got["state"], "not_held")
        self.assertEqual(got["extras"]["source_state"], "held_not_charted")
        self.assertEqual({v["state"] for v in got["vintages"]}, {"unverifiable"})
        self.assertIn("more than one base", got["problem"])

    def test_cbs_requests_come_from_the_view_not_the_versions(self):
        got = data_hub_cbs.cbs_series(world.write_cbs_world(self.root), cbs_cpi.SERIES)
        self.assertEqual(got["extras"]["requests"], {"count": 2, "newest_at": "2031-04-05T09:00:01+00:00",
                                                     "newest_failed": False, "stored_at": "2031-04-05T09:00:01+00:00"})

    def test_cbs_never_refreshed_and_unreadable(self):
        empty = data_hub_cbs.cbs_series(self.root / "none", cbs_cpi.SERIES)
        self.assertEqual((empty["state"], empty["vintages"]), ("not_held", []))
        self.assertIn("never requested", empty["problem"])
        self.assertEqual(data_hub_cbs.cbs_series(None, cbs_cpi.SERIES)["state"], "not_held")
        folder = world.write_cbs_world(self.root)
        body = next((folder / "retrievals").glob("*.body"))
        body.chmod(0o600)
        body.write_bytes(body.read_bytes() + b" ")
        bad = data_hub_cbs.cbs_series(folder, cbs_cpi.SERIES)
        self.assertEqual((bad["state"], bad["vintages"]), ("unverifiable", []))
        self.assertEqual(bad["problem"], cbs_cpi.UNREADABLE)

    def test_only_the_cpi_code_and_dispatch(self):
        with self.assertRaises(ValueError):
            data_hub_cbs.cbs_series(self.root, 999999)
        series = CATALOG["series"]["cbs:120010"]
        family = next(f for f in CATALOG["families"] if f["id"] == series["family"])
        folders = Folders(fuels_content=self.root, fuels_snapshots=None, fuels_weekly=None, market=self.root,
                          store=None, cbs=world.write_cbs_world(self.root))
        self.assertEqual(read_series(family, series, folders)["state"], "ok")

    def test_cbs_folder_untouched(self):
        folder = world.write_cbs_world(self.root)
        before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in folder.rglob("*") if p.is_file()}
        data_hub_cbs.cbs_series(folder, cbs_cpi.SERIES)
        self.assertEqual(before, {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in folder.rglob("*") if p.is_file()})


def refresh(months, day):
    """One SYNTHETIC refresh of 2026 (None: CBS gave no answer), started at 09:00 on `day` and finished a second later."""
    return months, f"{day}T09:00:00+00:00", f"{day}T09:00:01+00:00"


JULY, AUGUST = cbs_fakes.month(2026, 7, "100.0", "0.1", "2.0"), cbs_fakes.month(2026, 8, "100.5", "0.5", "2.1")
AUGUST_REVISED = cbs_fakes.month(2026, 8, "100.7", "0.7", "2.3")
AUGUST_OTHER_BASE = cbs_fakes.month(2026, 8, "50.0", "0.5", "9.9", base="Average 2035")


class CbsViewTests(unittest.TestCase):
    """The CBS series as the overview row and the series reply state it, on the view's fixed clock (14 Dec 2026)."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.folders, self.uses = world.empty_view_machine(self.root)

    def read(self, *refreshes):
        """Add the refreshes to the one CBS folder of this test; (overview row, series reply)."""
        folders = dataclasses.replace(self.folders, cbs=world.write_cbs_world(self.root, refreshes))
        overview = data_hub_view.overview(data_hub_catalog.CONTENT_DIR, folders, self.uses, world.VIEW_NOW)
        row = next(r for f in overview["families"] for r in f["series"] if r["hub_id"] == HUB_ID)
        return row, data_hub_view.series_view(HUB_ID, data_hub_catalog.CONTENT_DIR, folders, self.uses, world.VIEW_NOW)

    def test_month_versions_are_not_retrievals(self):
        row, view = self.read(refresh((JULY, AUGUST), "2026-10-16"), refresh((JULY, AUGUST_REVISED), "2026-11-20"))
        self.assertEqual((view["header"]["requests"], view["header"]["vintages"]), (2, 3))
        for stated in (row, view["header"]):
            self.assertEqual(stated["newest_retrieved_at"], "2026-11-20T09:00:01+00:00")
            self.assertEqual(stated["state"], "no_newer_data")
            self.assertTrue(stated["sentence"].startswith("Requested 2026-11-20;"), stated["sentence"])
        self.assertEqual((view["revisions"]["older"], view["revisions"]["newer"]),
                         ("2026-08:Average 2030:v1", "2026-08:Average 2030:v2"))
        self.assertEqual(view["revisions"]["changed"], [["2026-08", "2.1", "2.3"]])
        self.assertEqual({entry["kind"] for entry in view["timeline"]}, {"cbs_version"})
        # a refresh that brings no new month and no new version is still the last request
        row, view = self.read(refresh((JULY, AUGUST_REVISED), "2026-12-10"))
        self.assertEqual((view["header"]["requests"], view["header"]["vintages"]), (3, 3))
        for stated in (row, view["header"]):
            self.assertEqual(stated["newest_retrieved_at"], "2026-12-10T09:00:01+00:00")
            self.assertTrue(stated["sentence"].startswith("Requested 2026-12-10;"), stated["sentence"])

    def test_a_failed_request_after_a_success(self):
        row, view = self.read(refresh((JULY, AUGUST), "2026-10-16"), refresh(None, "2026-11-20"))
        for stated in (row, view["header"]):
            self.assertEqual((stated["state"], stated["sentence"]),
                             ("last_request_failed", "The last request failed; values shown are from 2026-10-16."))
            self.assertEqual(stated["newest_retrieved_at"], "2026-11-20T09:00:01+00:00")
        self.assertEqual((view["header"]["problem"], view["header"]["requests"]), ("No answer from CBS (OSError).", 2))
        self.assertEqual([o["period"] for o in view["observations"]], ["2026-07", "2026-08"])  # still charted

    def test_failed_requests_only(self):
        row, view = self.read(refresh(None, "2026-11-20"))
        desk = desk_freshness.member_status(desk_collect.not_held(HUB_ID, "x", "last_request_failed"), {},
                                            world.VIEW_NOW.date())["sentence"]
        for stated in (row, view["header"]):
            self.assertEqual((stated["state"], stated["sentence"]), ("last_request_failed", desk))
            self.assertEqual(stated["newest_retrieved_at"], "2026-11-20T09:00:01+00:00")
        self.assertEqual(view["header"]["problem"], "No answer from CBS (OSError).")
        self.assertNotIn("never requested", json.dumps(view).lower())

    def test_every_month_under_two_bases(self):
        row, view = self.read(refresh((JULY,), "2026-10-16"),
                              refresh((cbs_fakes.month(2026, 7, "50.0", "0.1", "9.0", base="Average 2035"),),
                                      "2026-11-20"))
        for stated in (row, view["header"]):
            self.assertEqual(stated["state"], "held_not_charted")
            self.assertIn("more than one base", stated["sentence"])
        self.assertEqual(view["observations"], [])
        self.assertEqual({i["period"]: i["condition"] for i in view["periods"]["items"]}["2026-07"], "unverifiable")

    def test_a_month_under_two_bases_reads_unverifiable_never_not_requested(self):
        _, view = self.read(refresh((JULY, AUGUST), "2026-10-16"), refresh((AUGUST_OTHER_BASE,), "2026-11-20"))
        august = next(item for item in view["periods"]["items"] if item["period"] == "2026-08")
        self.assertEqual(august["condition"], "unverifiable")
        self.assertIn("Average 2030", august["detail"]["problem"])
        self.assertIn("Average 2035", august["detail"]["problem"])
        self.assertEqual([o["period"] for o in view["observations"]], ["2026-07"])


if __name__ == "__main__":
    unittest.main()
