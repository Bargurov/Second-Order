"""Where a Data Hub series is used: static uses and citations. SYNTHETIC worlds only, except the committed manual
event, which is content, not data/."""
import json
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_hub_world as world
import round_world
from second_order import data_hub_catalog as catalog
from second_order import data_hub_uses as uses
from second_order import manual_events

ROOT = Path(__file__).resolve().parent.parent
EVENT = "refinery-runs-and-distillate"
ID_KEYS = {"kind", "record", "version", "vintage_id", "note"}


def folders(**given) -> uses.UseFolders:
    empty = Path(tempfile.gettempdir()) / "data-hub-uses-absent"
    base = dict(events=manual_events.EVENTS_DIR, trial=empty / "t.json", standing=empty / "s.json",
                round_notes=empty / "notes", store=None)
    return uses.UseFolders(**{**base, **given})


def source_of(hub_id: str) -> str:
    return catalog.load_catalog()["series"][hub_id]["source_id"]


class UsesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_static_uses_are_the_catalogs_lists(self):
        series = catalog.load_catalog()["series"][next(iter(catalog.load_catalog()["series"]))]
        self.assertEqual(uses.static_uses(series), {"used_by": series["used_by"], "plumbing": series["plumbing"]})

    def test_mentions_returns_repo_relative_paths(self):
        found = uses.mentions([ROOT / "second_order"], "def static_uses")
        self.assertEqual(found, ["second_order/data_hub_uses.py"])
        self.assertEqual(uses.mentions([ROOT / "second_order"], "no file holds this SYNTHETIC token ☃ xyzzy" + "!"
                                       ), [])

    def test_manual_event_measured_and_not_measured(self):
        distillate = {(c["version"]): c for c in uses.citations(source_of("eia:WDISTUS1"), folders())
                      if c["kind"] == "manual_event" and c["record"] == EVENT}
        self.assertTrue(distillate[2]["vintage_id"].startswith("e24d4deb"))
        self.assertTrue(distillate[3]["vintage_id"].startswith("220229c9"))
        self.assertEqual(set(distillate[2]), ID_KEYS)
        utilization = [c for c in uses.citations(source_of("eia:WPULEUS3"), folders())
                       if c["kind"] == "manual_event" and c["record"] == EVENT]
        self.assertEqual([c["version"] for c in utilization], [1, 2, 3])
        for cite in utilization:
            self.assertIsNone(cite["vintage_id"])
            self.assertEqual(cite["note"], "listed as not measured")

    def test_no_standing_file_gives_no_standing_citations(self):
        ledger = self.root / "release-rounds"
        round_folders, _now = round_world.write_record_world(self.root / "w", ledger)
        mine = folders(trial=round_folders.trial, standing=None, round_notes=ledger)
        cites = uses.citations(source_of("eia:WDISTUS1"), mine)
        rounds = [c for c in cites if c["kind"] == "round"]
        self.assertTrue(rounds)
        self.assertTrue(all(c["note"] == f"named in {round_folders.trial.name}" for c in rounds))
        self.assertFalse([c for c in cites if "standing" in c["note"] or "standing" in c["record"]])

    def test_rounds_cite_their_series(self):
        ledger = self.root / "release-rounds"
        round_folders, _now = round_world.write_record_world(self.root / "w", ledger)
        mine = folders(trial=round_folders.trial, standing=round_folders.standing, round_notes=ledger)
        cites = uses.citations(source_of("eia:WDISTUS1"), mine)
        rounds = {c["note"].split()[-1]: c for c in cites if c["kind"] == "round"}
        self.assertIn(round_world.ROUND_1, rounds[round_folders.trial.name]["record"])
        self.assertIn("2026-11-13", rounds[round_folders.standing.name]["record"])
        for cite in rounds.values():
            self.assertIsNone(cite["vintage_id"])
        notes = [c for c in cites if c["kind"] == "round_note"]
        self.assertGreaterEqual(len(notes), 4)
        self.assertTrue(all(round_world.SERIES_ID in c["note"] for c in notes))
        self.assertEqual([], [c for c in uses.citations(source_of("eia:WPULEUS3"), mine) if c["kind"] != "manual_event"])

    def test_an_absent_folder_gives_no_citation_and_no_error(self):
        absent = folders(events=self.root / "none")
        self.assertEqual(uses.citations(source_of("eia:WDISTUS1"), absent), [])

    def test_freeze_binding_and_evaluation_named_not_judged(self):
        built = world.write_rates_world(self.root / "rates")
        board, fred = built["snapshot_ids"]["board"], built["snapshot_ids"]["fred"]
        store = built["folders"].store
        added = world.write_use_rows(store, board, fred)
        mine = folders(events=self.root / "none", store=store)
        cites = uses.citations(source_of("h15:RIFLGFCY02_N.B"), mine)
        bindings = [c for c in cites if c["kind"] == "freeze_binding"]
        self.assertEqual([(c["record"], c["vintage_id"]) for c in bindings], [(added["hypothesis"], board)])
        evaluations = {c["record"]: c for c in cites if c["kind"] == "evaluation"}
        self.assertEqual(set(evaluations), set(added["evaluations"]))
        for cite in evaluations.values():
            self.assertEqual(set(cite), ID_KEYS)
            self.assertEqual(cite["version"], world.USE_RULES_VERSION)
            self.assertNotIn(world.USE_LEG_SECRET, json.dumps(cite))
        self.assertEqual(evaluations["synthetic-evaluation-1"]["note"], "stored verdict: supported")
        self.assertEqual(evaluations["synthetic-evaluation-2"]["note"], "stored verdict: contradicted")
        # the FRED series: only the assessment that named its snapshot as the outcome used it; no value anywhere
        fred_cites = uses.citations(source_of("fred:DGS2"), mine)
        self.assertEqual([c["record"] for c in fred_cites if c["kind"] == "evaluation"], ["synthetic-evaluation-1"])
        self.assertEqual([c for c in fred_cites if c["kind"] == "freeze_binding"], [])
        self.assertNotIn(world.FRED_SENTINEL, json.dumps(fred_cites))

    def test_the_store_is_opened_read_only(self):
        built = world.write_rates_world(self.root / "rates")
        store = built["folders"].store
        before = store.read_bytes()
        uses.citations(source_of("h15:RIFLGFCY02_N.B"), folders(store=store))
        self.assertEqual(store.read_bytes(), before)
        self.assertEqual(uses.citations(source_of("h15:RIFLGFCY02_N.B"), folders(store=self.root / "absent.db")), [])

    # ---- an unreadable source is one "unreadable" citation, never a silent gap and never a crash -------------------

    def unreadable(self, cites):
        return [c for c in cites if c["kind"] == "unreadable"]

    def test_a_corrupt_trial_file_is_surfaced(self):
        ledger = self.root / "release-rounds"
        good, _now = round_world.write_record_world(self.root / "w", ledger)
        bad = self.root / "bad-trial.json"
        bad.write_bytes(b"not json")
        cites = uses.citations(source_of("eia:WDISTUS1"), folders(trial=bad, standing=good.standing,
                                                                 round_notes=ledger))
        (one,) = self.unreadable(cites)
        self.assertTrue(one["record"].endswith("bad-trial.json"))
        self.assertEqual((one["version"], one["vintage_id"]), (None, None))
        self.assertEqual(one["note"], "trial: the file is not strict JSON")
        self.assertTrue([c for c in cites if c["kind"] == "round_note"])  # the rest is still returned

    def test_a_corrupt_standing_file_is_surfaced(self):
        good, _now = round_world.write_record_world(self.root / "w", self.root / "release-rounds")
        bad = self.root / "bad-standing.json"
        bad.write_bytes(b"not json")
        cites = uses.citations(source_of("eia:WDISTUS1"), folders(trial=good.trial, standing=bad))
        (one,) = self.unreadable(cites)
        self.assertTrue(one["record"].endswith("bad-standing.json"))
        self.assertEqual(one["note"], "standing: the file is not strict JSON")
        self.assertTrue([c for c in cites if c["kind"] == "round"])

    def test_a_corrupt_round_notes_ledger_is_surfaced(self):
        ledger = self.root / "release-rounds"
        round_world.write_record_world(self.root / "w", ledger)
        (ledger / "000001.json").write_bytes(b"not json")
        cites = uses.citations(source_of("eia:WDISTUS1"), folders(round_notes=ledger))
        (one,) = self.unreadable(cites)
        self.assertTrue(one["record"].endswith("release-rounds"))
        self.assertIn("000001.json is not strict JSON", one["note"])
        self.assertTrue([c for c in cites if c["kind"] == "manual_event"])

    def test_a_refused_manual_event_is_surfaced(self):
        events = self.root / "events"
        shutil.copytree(manual_events.EVENTS_DIR, events)
        (events / EVENT / "v2.json").write_bytes(b"{}")
        refused = manual_events.load_events(events)[1]
        self.assertIn(EVENT, refused)
        cites = uses.citations(source_of("eia:WDISTUS1"), folders(events=events))
        (one,) = self.unreadable(cites)
        self.assertTrue(one["record"].endswith(EVENT))
        self.assertEqual(one["note"], refused[EVENT])

    def test_a_foreign_store_file_is_surfaced(self):
        foreign = self.root / "foreign.db"
        connection = sqlite3.connect(foreign)
        connection.execute("CREATE TABLE other (x)")
        connection.close()
        cites = uses.citations(source_of("eia:WDISTUS1"), folders(events=self.root / "none", store=foreign))
        (one,) = self.unreadable(cites)
        self.assertTrue(one["record"].endswith("foreign.db"))
        self.assertEqual(one["note"], "Not a v2 database; refusing to read a foreign schema")
        junk = self.root / "junk.db"
        junk.write_bytes(b"this is not a database at all" * 20)
        (two,) = self.unreadable(uses.citations(source_of("eia:WDISTUS1"), folders(events=self.root / "none",
                                                                                   store=junk)))
        self.assertTrue(two["record"].endswith("junk.db"))

    def test_a_malformed_row_is_surfaced_and_the_rest_returned(self):
        built = world.write_rates_world(self.root / "rates")
        board, fred = built["snapshot_ids"]["board"], built["snapshot_ids"]["fred"]
        store = built["folders"].store
        world.write_use_rows(store, board, fred)
        connection = world.open_store(str(store))
        with connection:
            connection.execute("INSERT INTO assessment_actions VALUES (?,?,?,?,?)",
                               ("synthetic-action-bad", "synthetic-hypothesis-1", "synthetic-evaluation-2",
                                "2026-10-16T00:00:00+00:00", "not json"))
        connection.close()
        cites = uses.citations(source_of("h15:RIFLGFCY02_N.B"), folders(events=self.root / "none", store=store))
        (one,) = self.unreadable(cites)
        self.assertIn("store.db", one["record"])
        self.assertIn("synthetic-action-bad", one["note"])
        self.assertEqual(len([c for c in cites if c["kind"] == "evaluation"]), 2)
        self.assertEqual(len([c for c in cites if c["kind"] == "freeze_binding"]), 1)

    def test_a_malformed_evaluation_row_is_surfaced(self):
        built = world.write_rates_world(self.root / "rates")
        board, fred = built["snapshot_ids"]["board"], built["snapshot_ids"]["fred"]
        store = built["folders"].store
        world.write_use_rows(store, board, fred)
        connection = world.open_store(str(store))
        with connection:
            connection.execute("DROP TRIGGER evaluations_no_update")
            connection.execute("UPDATE evaluations SET payload=? WHERE id=?", ("{}", "synthetic-evaluation-2"))
        connection.close()
        cites = uses.citations(source_of("h15:RIFLGFCY02_N.B"), folders(events=self.root / "none", store=store))
        (one,) = self.unreadable(cites)
        self.assertIn("synthetic-evaluation-2", one["note"])
        self.assertEqual([c["record"] for c in cites if c["kind"] == "evaluation"], ["synthetic-evaluation-1"])


if __name__ == "__main__":
    unittest.main()
