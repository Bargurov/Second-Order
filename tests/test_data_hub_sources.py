"""The Data Hub's EIA readers, on SYNTHETIC folders written by the existing fakes in a temporary root, and what the
replies make of a committed source record that cannot be read."""
import dataclasses
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_hub_world
import fuels_fakes
import round_world
from second_order import fuels_view, data_hub_catalog, data_hub_series, fuels_round_held, fuels_weekly_snapshots
from second_order import data_hub_view, fuels_sources, fuels_weekly_sources
from second_order.data_hub_sources import Folders, read_series

CATALOG = data_hub_catalog.load_catalog()
WEEKLY_ID, OTHER_WEEKLY_ID = "WDISTUS1", "WGTSTUS1"


def hub_id(family_id: str, source_id: str) -> str:
    return next(i for i, s in CATALOG["series"].items() if s["family"] == family_id and s["source_id"] == source_id)


def family_of(series: dict) -> dict:
    return next(f for f in CATALOG["families"] if f["id"] == series["family"])


def read(source_id: str, folders: Folders, family_id: str = "eia-weekly") -> dict:
    series = CATALOG["series"][hub_id(family_id, source_id)]
    return read_series(family_of(series), series, folders)


def no_closure(period):
    return None


class HubSourcesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.world = data_hub_world.write_hub_world(Path(cls.tmp.name) / "world")
        cls.folders = cls.world["folders"]
        cls.ids = cls.world["ids"]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def prices(self, source_id="RBRTE"):
        return read(source_id, self.folders, "eia-prices")

    def test_prices_two_windows(self):
        got = self.prices()
        self.assertEqual(got["state"], "ok")
        self.assertEqual([v["vintage_id"] for v in got["vintages"]], [self.ids["prices_older"], self.ids["prices_newer"]])
        older, newer = got["vintages"]
        self.assertEqual(older["window"], self.world["price_older_window"])
        self.assertEqual(newer["window"], self.world["price_newer_window"])
        for vintage in got["vintages"]:
            self.assertEqual((vintage["kind"], vintage["source"], vintage["published"]), ("snapshot", None, None))
            self.assertIsNone(vintage["server_last_modified"])
        early = "2026-10-05"  # a weekday only the older snapshot covers
        self.assertIn(early, [p for p, _ in older["observations"]])
        self.assertNotIn(early, [p for p, _ in newer["observations"]])
        self.assertEqual(data_hub_series.conditions(got["vintages"], [early], no_closure)[early]["condition"], "held")
        self.assertEqual(got["first_held"][early], older["retrieved_at"])

    def test_every_price_series_reads(self):
        for source_id in [s["source_id"] for s in CATALOG["series"].values() if s["family"] == "eia-prices"]:
            self.assertEqual(self.prices(source_id)["state"], "ok", source_id)

    def test_weekly_one_series_file_speaks_only_for_its_series(self):
        ours = read(WEEKLY_ID, self.folders)
        ids = [v["vintage_id"] for v in ours["vintages"]]
        self.assertIn(self.ids["weekly_full"], ids)
        self.assertIn(self.ids["weekly_one"], ids)
        other = read(OTHER_WEEKLY_ID, self.folders)
        self.assertEqual([v["vintage_id"] for v in other["vintages"]], [self.ids["weekly_full"]])
        for vintage in ours["vintages"]:
            self.assertEqual(vintage["state"], "stored")
            self.assertEqual(vintage["source"], "history_file" if vintage["kind"] == "history_file" else "api")

    def test_history_file_published_and_basis(self):
        history = next(v for v in read(WEEKLY_ID, self.folders)["vintages"] if v["kind"] == "history_file")
        self.assertEqual(history["vintage_id"], self.ids["weekly_history"])
        self.assertEqual(history["published"], "2026-11-25")
        self.assertEqual(history["published_basis"], "the release date EIA's history file states for its newest week")
        self.assertEqual(history["server_last_modified"], self.world["history_last_modified"])
        self.assertNotEqual(history["published"], history["server_last_modified"])
        self.assertIsNone(history["provider_prepared"])
        self.assertEqual(history["retrieved_at"], data_hub_world.HISTORY_RETRIEVED.isoformat())
        self.assertEqual(history["observations"], [[w, v] for w, v in data_hub_world.HISTORY_WEEKS.items()])
        api = next(v for v in read(WEEKLY_ID, self.folders)["vintages"] if v["kind"] == "snapshot")
        self.assertEqual((api["source"], api["published"], api["published_basis"], api["server_last_modified"]),
                         ("api", None, None, None))

    def test_refused_record_changed(self):
        got = read(self.world["refused_series"], self.folders)
        refused = next(v for v in got["vintages"] if v["vintage_id"] == self.ids["weekly_refused"])
        self.assertEqual((refused["state"], refused["observations"], refused["record_changed"]), ("refused", [], False))
        self.assertTrue(refused["problem"])
        with tempfile.TemporaryDirectory() as tmp:
            world = data_hub_world.write_hub_world(Path(tmp) / "w")
            changed = round_world.write_changed_terms(Path(tmp) / "changed")
            record = changed / "weekly-sources.json"
            text = record.read_text(encoding="utf-8")
            self.assertIn("WCRRIUS2", text)
            doc = json.loads(text)
            entry = next(e for e in doc["series"] if e["series_id"] == self.world["refused_series"])
            entry["eia_description"] = "SYNTHETIC: a description EIA no longer gives."
            record.write_bytes(json.dumps(doc).encode("utf-8"))
            moved = dataclasses.replace(world["folders"], fuels_content=changed)
            got = read(self.world["refused_series"], moved)
            refused = next(v for v in got["vintages"] if v["state"] == "refused")
            self.assertTrue(refused["record_changed"])

    def test_weekly_first_held_matches_the_round_reader(self):
        loaded = fuels_weekly_snapshots.load_weekly(self.folders.fuels_weekly)
        got = read(WEEKLY_ID, self.folders)
        expected = fuels_round_held.first_loaded(loaded, WEEKLY_ID)
        self.assertTrue(expected)
        self.assertEqual(got["first_held"], expected)
        self.assertEqual(got["first_held"], data_hub_series.first_held(got["vintages"]))

    def test_changed_weekly_file_withholds_every_weekly_series(self):
        with tempfile.TemporaryDirectory() as tmp:
            world = data_hub_world.write_hub_world(Path(tmp) / "w")
            folders = world["folders"]
            victim = folders.fuels_weekly / f"{world['ids']['weekly_full']}.json"
            victim.write_bytes(victim.read_bytes() + b" ")
            problem = fuels_weekly_snapshots.load_weekly(folders.fuels_weekly)["problem"]
            for series in [s for s in CATALOG["series"].values() if s["family"] == "eia-weekly"]:
                got = read_series(family_of(series), series, folders)
                self.assertEqual(got, {"state": "unverifiable", "problem": problem, "vintages": [], "first_held": {},
                                       "extras": {}}, series["source_id"])
            self.assertEqual(read("RBRTE", folders, "eia-prices")["state"], "ok")

    def test_no_folders_reads_not_held(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = Folders(self.folders.fuels_content, None, None, Path(tmp) / "market", None, None)
            missing = Folders(self.folders.fuels_content, Path(tmp) / "none", Path(tmp) / "none-weekly",
                              Path(tmp) / "market", None, None)
            for folders in (empty, missing):
                for family_id, source_id in (("eia-prices", "RBRTE"), ("eia-weekly", WEEKLY_ID)):
                    got = read(source_id, folders, family_id)
                    self.assertEqual((got["state"], got["vintages"], got["first_held"]), ("not_held", [], {}))
                    self.assertTrue(got["problem"])

    def test_weekly_null_then_value_and_back_through_the_reader(self):
        week = "2026-11-06"
        times = [datetime(2026, 11, 9 + 7 * i, 15, tzinfo=timezone.utc) for i in range(3)]
        with tempfile.TemporaryDirectory() as tmp:
            weekly = Path(tmp) / "weekly"
            content = self.folders.fuels_content
            folders = Folders(content, None, weekly, Path(tmp) / "market", None, None)
            round_world.write_weekly(weekly, times[0], {week: None})
            round_world.write_weekly(weekly, times[1], {week: "1234"})
            vintages = read(WEEKLY_ID, folders)["vintages"]
            got = data_hub_series.conditions(vintages, [week], no_closure)[week]
            self.assertEqual(got["condition"], "null_to_value")
            self.assertEqual([v for _, _, v in got["detail"]["history"]], [None, "1234"])
            round_world.write_weekly(weekly, times[2], {week: None})
            vintages = read(WEEKLY_ID, folders)["vintages"]
            got = data_hub_series.conditions(vintages, [week], no_closure)[week]
            self.assertEqual(got["condition"], "value_to_null")
            self.assertEqual([v for _, _, v in got["detail"]["history"]], [None, "1234", None])
            self.assertEqual([dict(o).get(week, "absent") for o in (v["observations"] for v in vintages)],
                             [None, "1234", None])

    def _moved_record(self, tmp, edit):
        """A copy of the world's content folder whose weekly-sources.json `edit` rewrites (a doc, or None for bytes)."""
        content = Path(tmp) / "content"
        content.mkdir()
        for path in self.folders.fuels_content.iterdir():
            (content / path.name).write_bytes(path.read_bytes())
        record = content / "weekly-sources.json"
        result = edit(json.loads(record.read_text(encoding="utf-8")))
        record.write_bytes(result if isinstance(result, bytes) else json.dumps(result).encode("utf-8"))
        return dataclasses.replace(self.folders, fuels_content=content)

    def test_a_changed_record_flags_the_stored_vintages_it_no_longer_matches(self):
        self.assertFalse(any(v["terms_changed"] for source_id in ("RBRTE", "RWTC")
                             for v in self.prices(source_id)["vintages"]))
        self.assertFalse(any(v["terms_changed"] for v in read(WEEKLY_ID, self.folders)["vintages"]))
        with tempfile.TemporaryDirectory() as tmp:
            content = Path(tmp) / "content"
            content.mkdir()
            for path in self.folders.fuels_content.iterdir():
                (content / path.name).write_bytes(path.read_bytes())
            for name, series_id in (("sources.json", "RBRTE"), ("weekly-sources.json", WEEKLY_ID)):
                doc = json.loads((content / name).read_text(encoding="utf-8"))
                next(e for e in doc["series"] if e["series_id"] == series_id)["eia_units"] = "SYNTHETIC"
                (content / name).write_bytes(json.dumps(doc).encode("utf-8"))
            moved = dataclasses.replace(self.folders, fuels_content=content)
            for source_id, family_id in (("RBRTE", "eia-prices"), (WEEKLY_ID, "eia-weekly")):
                got = read(source_id, moved, family_id)
                before = read(source_id, self.folders, family_id)
                stored = [v for v in got["vintages"] if v["state"] == "stored"]
                self.assertTrue(stored and all(v["terms_changed"] for v in stored), source_id)
                self.assertEqual([v["observations"] for v in got["vintages"]],
                                 [v["observations"] for v in before["vintages"]], source_id)  # values as held
            self.assertFalse(any(v["terms_changed"] for v in read("RWTC", moved, "eia-prices")["vintages"]))
            self.assertFalse(any(v["terms_changed"] for v in read(OTHER_WEEKLY_ID, moved)["vintages"]))
            refused = read(self.world["refused_series"], moved)["vintages"]
            self.assertFalse(any(v["terms_changed"] for v in refused if v["state"] == "refused"))

    def test_series_left_the_record_reads_record_changed(self):
        """The loader refuses a record missing a series, so a record that no longer lists one is simulated by the
        loader's own return value (a checked record without that entry)."""
        from unittest import mock
        from second_order import fuels_weekly_sources
        series_id = self.world["refused_series"]
        record, digest = fuels_weekly_sources.load_weekly_sources(self.folders.fuels_content)
        without = {**record, "series": [e for e in record["series"] if e["series_id"] != series_id]}
        with mock.patch.object(fuels_weekly_sources, "load_weekly_sources", return_value=(without, digest)):
            got = read(series_id, self.folders)
        self.assertNotIn("record_problem", got["extras"])
        refused = next(v for v in got["vintages"] if v["state"] == "refused")
        self.assertTrue(refused["record_changed"])

    def test_unreadable_record_is_carried_not_swallowed(self):
        from second_order import fuels_weekly_sources
        with tempfile.TemporaryDirectory() as tmp:
            moved = self._moved_record(tmp, lambda doc: b"{ not json")
            try:
                fuels_weekly_sources.load_weekly_sources(moved.fuels_content)
            except fuels_weekly_sources.FuelsRefused as refusal:
                sentence = str(refusal)
            for source_id in (WEEKLY_ID, self.world["refused_series"]):
                got = read(source_id, moved)
                self.assertEqual(got["state"], "ok")
                self.assertEqual(got["extras"]["record_problem"], sentence)
            self.assertNotIn("record_problem", read("RBRTE", moved, "eia-prices")["extras"])

    def test_other_provider_files_are_listed_not_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            alone = Path(tmp) / "fred-only"
            fred_id = fuels_fakes.write_fred_snapshot(alone)
            folders = Folders(self.folders.fuels_content, alone, None, Path(tmp) / "m", None, None)
            got = read("RBRTE", folders, "eia-prices")
            self.assertEqual((got["state"], got["vintages"]), ("not_held", []))
            # Fuels' own state and words for these files (fuels_view._state_of), never "never requested"
            self.assertEqual((got["problem"], got["extras"]["source_state"]), (fuels_view.OLD_PROVIDER, "terms_changed"))
            self.assertEqual(got["extras"]["not_read"],
                             [{"snapshot_id": fred_id, "provider": "fred", "reason": fuels_view.OLD_PROVIDER}])
            both = Path(tmp) / "both"
            for path in self.folders.fuels_snapshots.iterdir():
                (both / path.name).parent.mkdir(exist_ok=True)
                (both / path.name).write_bytes(path.read_bytes())
            fuels_fakes.write_fred_snapshot(both)
            got = read("RBRTE", dataclasses.replace(folders, fuels_snapshots=both), "eia-prices")
            self.assertEqual(got["state"], "ok")
            self.assertEqual(len(got["vintages"]), 2)
            self.assertEqual([n["snapshot_id"] for n in got["extras"]["not_read"]], [fred_id])


class UnreadableRecordTests(unittest.TestCase):
    """The committed record of a family cannot be read (its loader refuses it): every stored vintage of every series in
    that family is withheld as unverifiable, naming the record file and quoting the loader's sentence, and no value
    reaches a reply. A readable record that differs keeps today's treatment: values shown, flagged. Two SYNTHETIC files
    of the view world hold RECORD_SENTINEL (one price, one weekly)."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.w = data_hub_world.write_view_world(self.root)
        self.folders, self.uses, self.now = self.w["folders"], self.w["uses"], self.w["now"]
        self.sentinels = data_hub_world.write_sentinels(self.folders)

    def edited(self, folder, name, series_id, **fields):
        return dataclasses.replace(self.folders, fuels_content=data_hub_world.edited_record(
            self.folders.fuels_content, self.root / folder, name, series_id, **fields))

    def series(self, hub_id, folders):
        return data_hub_view.series_view(hub_id, data_hub_catalog.CONTENT_DIR, folders, self.uses, self.now)

    def rows(self, folders):
        view = data_hub_view.overview(data_hub_catalog.CONTENT_DIR, folders, self.uses, self.now)
        self.assertFalse(data_hub_world.RECORD_SENTINEL in json.dumps(view), "the overview shows the sentinel")
        return {row["hub_id"]: row for family in view["families"] for row in family["series"]}

    def withheld(self, name, series_id, family_id, loader):
        """Every reply of the family under a record whose `series_id` has over-long units; returns them by hub id."""
        malformed = self.edited("malformed", name, series_id, eia_units=data_hub_world.LONG_UNITS)
        with self.assertRaises(fuels_sources.FuelsRefused) as refused:
            loader(malformed.fuels_content)
        self.assertIn("expected a short units text", str(refused.exception))
        problem = (f"The committed source record content/fuels/{name} cannot be read, so the held values cannot be "
                   f"checked against it and are not shown: {refused.exception}")
        rows, replies = self.rows(malformed), {}
        for hub_id in [h for h, s in CATALOG["series"].items() if s["family"] == family_id]:
            view = replies[hub_id] = self.series(hub_id, malformed)
            text = json.dumps(view)
            self.assertFalse(data_hub_world.RECORD_SENTINEL in text, f"{hub_id} shows the sentinel")
            self.assertFalse(str(self.root) in text, f"{hub_id} names a temporary path")
            self.assertEqual((view["observations"], view["compared_observations"], view["first_held"]), ([], [], {}))
            self.assertFalse(any("history" in (item["detail"] or {}) for item in view["periods"]["items"]), hub_id)
            for item in view["vintages"] + view["timeline"]:
                self.assertNotEqual(item["state"], "stored", hub_id)
                self.assertEqual((item["terms_changed"], item["record_changed"]), (False, False), hub_id)
                if item["state"] == "unverifiable":
                    self.assertEqual(item["problem"], problem, hub_id)
            if any(v["state"] == "unverifiable" for v in view["vintages"]):
                self.assertIsNone(view["revisions"], hub_id)
                for stated in (view["header"], rows[hub_id]):
                    self.assertEqual(stated["state"], "unverifiable", hub_id)
                    self.assertIn(problem, stated["sentence"], hub_id)
        return replies

    def test_an_unreadable_price_record_withholds_every_held_price_value(self):
        before = self.series("eia:RBRTE", self.folders)  # today: the sentinel is charted under an ordinary state
        self.assertIn(data_hub_world.RECORD_SENTINEL, json.dumps(before["observations"]))
        replies = self.withheld(data_hub_world.PRICES_FILE, "RBRTE", "eia-prices", fuels_sources.load_sources)
        self.assertEqual(len(replies), 5)
        self.assertTrue(all(len(view["vintages"]) == 3 for view in replies.values()))

    def test_an_unreadable_weekly_record_withholds_every_held_weekly_value(self):
        hub_id = f"eia:{round_world.SERIES_ID}"
        self.assertIn(data_hub_world.RECORD_SENTINEL, json.dumps(self.series(hub_id, self.folders)["observations"]))
        replies = self.withheld(data_hub_world.WEEKLY_FILE, round_world.SERIES_ID, "eia-weekly",
                                fuels_weekly_sources.load_weekly_sources)
        refused = {v["vintage_id"]: v["problem"] for v in self.series(
            f"eia:{data_hub_world.VIEW_STORED_THEN_REFUSED}", self.folders)["vintages"] if v["state"] == "refused"}
        # a stored file then a refusal: held but unverifiable, never "never stored"; the refusal keeps its own problem
        both = replies[f"eia:{data_hub_world.VIEW_STORED_THEN_REFUSED}"]
        self.assertEqual(both["header"]["state"], "unverifiable")
        self.assertEqual({e["vintage_id"]: e["problem"] for e in both["timeline"] if e["state"] == "refused"}, refused)
        self.assertEqual(replies[f"eia:{data_hub_world.VIEW_REFUSED_THEN_STORED}"]["header"]["state"], "unverifiable")
        only_refused = replies[f"eia:{data_hub_world.VIEW_REFUSED}"]  # nothing stored, so nothing to withhold
        self.assertEqual(only_refused["header"]["state"], "never_stored")
        self.assertFalse(only_refused["header"]["refusal"]["record_changed"])

    def test_a_readable_record_that_differs_is_flagged_beside_an_unreadable_one_withheld(self):
        differs = self.edited("differs", data_hub_world.PRICES_FILE, "RBRTE", basis="SYNTHETIC: edited since.")
        malformed = self.edited("malformed", data_hub_world.PRICES_FILE, "RBRTE", eia_units=data_hub_world.LONG_UNITS)
        shown, hidden = self.series("eia:RBRTE", differs), self.series("eia:RBRTE", malformed)
        self.assertEqual((shown["header"]["state"], hidden["header"]["state"]), ("terms_changed", "unverifiable"))
        self.assertTrue(all(v["state"] == "stored" and v["terms_changed"] for v in shown["vintages"]))
        self.assertIn(data_hub_world.RECORD_SENTINEL, json.dumps(shown["observations"]))
        self.assertTrue(all(v["state"] == "unverifiable" and not v["terms_changed"] for v in hidden["vintages"]))
        self.assertFalse(data_hub_world.RECORD_SENTINEL in json.dumps(hidden), "the withheld reply shows the sentinel")

    def test_a_malformed_price_record_leaves_every_other_family_as_it_was(self):
        malformed = self.edited("malformed", data_hub_world.PRICES_FILE, "RBRTE", eia_units=data_hub_world.LONG_UNITS)
        before, after = self.rows(self.folders), self.rows(malformed)
        others = [h for h, s in CATALOG["series"].items() if s["family"] != "eia-prices"]
        self.assertEqual({h: after[h] for h in others}, {h: before[h] for h in others})
        for hub_id in ("fred:DGS2", "fred:DGS10", f"h15:{data_hub_world.TWO}", "cbs:120010",
                       f"eia:{round_world.SERIES_ID}"):
            self.assertEqual(self.series(hub_id, malformed), self.series(hub_id, self.folders), hub_id)
        self.assertFalse(data_hub_world.FRED_SENTINEL in json.dumps(self.series("fred:DGS2", malformed)))


if __name__ == "__main__":
    unittest.main()
