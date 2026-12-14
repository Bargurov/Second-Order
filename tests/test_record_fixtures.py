"""The call record replies the frontend reader is tested against (frontend/tests/fixtures/record-*.json): captured from
record_view.view on SYNTHETIC worlds, never hand-written. SECOND_ORDER_WRITE_FRONTEND_FIXTURES=1 writes them;
otherwise each is compared by parsed JSON. The pilot is a byte copy of the approved definition, read with no research
store; every owner value is a marked test value. No temporary path may appear in a fixture."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import test_record_notes as notes  # noqa: E402
from market_fakes import Clock  # noqa: E402
from round_world import (CLOCK_FILE, STANDING_FILE, TRIAL_FILE, write_browser_world,  # noqa: E402
                         write_record_world)
from second_order import record_view  # noqa: E402
from second_order.fuels_round_view import RoundFolders  # noqa: E402
from second_order.fuels_weekly_sources import CONTENT_DIR  # noqa: E402
from second_order.record_view import RecordFolders  # noqa: E402

UTC = timezone.utc
ROOT = HERE.parent
COMMITTED_PILOT = ROOT / "content" / "pilot" / "fomc-pilot.json"
FIXTURES = ROOT / "frontend" / "tests" / "fixtures"
WRITE_FIXTURES = "SECOND_ORDER_WRITE_FRONTEND_FIXTURES"
RECORD_NOW = datetime(2026, 11, 26, 12, tzinfo=UTC)
UNCONFIGURED_NOW = datetime(2026, 12, 12, 12, tzinfo=UTC)


class Fixtures(notes.Notes):
    """The notes world (DeskReads' inbox, copper and follow-ups, a minute apart on a test clock) with the call record's
    round worlds beside it."""

    def setUp(self):
        super().setUp()
        self.pilot = self.root / "fomc-pilot.json"
        shutil.copyfile(COMMITTED_PILOT, self.pilot)  # a byte copy; the committed file is only read

    def record_folders(self, rounds: RoundFolders | None, **own) -> RecordFolders:
        """The notes world's own folders (no note saved unless a test saves one), with the pilot's copy and no store."""
        return RecordFolders(**{"rounds": rounds, "follow_ups": self.follow, "inbox": self.inbox, "copper": self.folders,
                                "copper_notes": self.notes, "event_follow": self.event_follow, "pilot": self.pilot,
                                "store": None} | own)

    def check_fixture(self, name: str, reply: dict) -> None:
        text = json.dumps(reply, ensure_ascii=False)
        for path in (str(self.root), tempfile.gettempdir()):
            self.assertNotIn(path, text, name)
            self.assertNotIn(json.dumps(path)[1:-1], text, name)
        path = FIXTURES / name
        if os.environ.get(WRITE_FIXTURES) == "1":
            path.write_bytes((json.dumps(reply, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        else:
            self.assertEqual(reply, json.loads(path.read_text(encoding="utf-8")),
                             f"{name} is stale; regenerate it with {WRITE_FIXTURES}=1 python -m unittest "
                             "discover -s tests -p test_record_fixtures.py")

    def test_the_record_world(self):
        rounds, now = write_record_world(self.root / "record", self.root / "record" / "release-rounds")
        self.assertEqual(now, RECORD_NOW)
        shown = record_view.view(self.record_folders(rounds), Clock(now))
        self.assertEqual(shown["counts"]["state"], "known")
        self.assertEqual(shown["showcase"]["state"], "ready")
        self.check_fixture("record-world.json", shown)

    def test_the_empty_history(self):
        world = self.root / "empty"
        world.mkdir()
        write_browser_world(world, "standing", world / "release-rounds")
        rounds = RoundFolders(trial=world / TRIAL_FILE, ledger=world / "release-rounds", weekly=world / "fuels-weekly",
                              content=CONTENT_DIR, standing=world / STANDING_FILE)
        now = datetime.fromisoformat((world / CLOCK_FILE).read_text(encoding="ascii"))
        self.assertEqual(now, datetime(2026, 11, 12, 12, tzinfo=UTC))
        shown = record_view.view(self.record_folders(rounds), Clock(now))
        self.assertEqual([item["stage"] for item in shown["rounds"]["items"]], ["open", "missed", "missed"])
        self.check_fixture("record-empty.json", shown)

    def test_an_unreadable_world(self):
        rounds, now = write_record_world(self.root / "broken", self.root / "broken" / "release-rounds")
        path = rounds.ledger / "000002.json"
        record = json.loads(path.read_bytes())
        record["text"] = "TEST VALUE, not the owner's view: the closing's words edited by hand."
        path.write_bytes(json.dumps(record, indent=1).encode("utf-8"))
        unreadable_notes = self.root / "copper-notes-unreadable"  # a folder that holds a file no note is named so
        unreadable_notes.mkdir()
        (unreadable_notes / "stray.txt").write_text("not a note", encoding="utf-8")
        pilot = self.root / "broken-pilot.json"
        pilot.write_bytes(b"{not json")
        shown = record_view.view(self.record_folders(rounds, copper_notes=unreadable_notes, pilot=pilot), Clock(now))
        self.assertEqual((shown["rounds"]["state"], shown["counts"]["state"], shown["showcase"]["state"]),
                         ("unreadable", "not_known", "unreadable"))
        self.assertEqual([(source["source"], source["state"]) for source in shown["notes"]["sources"]],
                         [("follow_ups", "ready"), ("copper", "unreadable"), ("event_follow_ups", "ready")])
        self.check_fixture("record-unreadable.json", shown)

    def test_a_call_from_each_note_source(self):
        rounds, now = write_record_world(self.root / "record", self.root / "record" / "release-rounds")
        self.events_on()
        first = self.entry_note(expectation=notes.FIRST, check_by="2026-11-20")
        self.close(first["note_id"])  # a closing saved after the note: one call carries its closing
        copper = self.copper_note(expectation=notes.copper.EXPECTATION)
        self.close(copper["note_id"], {"kind": "comparison", "id": notes.copper.COMPARISON})
        self.event_note(expectation=notes.LATER, check_by=None, request_id="0" * 32)  # no check-by day; not random: a fixed fixture
        shown = record_view.view(self.record_folders(rounds, event_follow=self.event_follow), Clock(now))
        self.assertEqual(sorted(item["source"] for item in shown["notes"]["items"]),
                         ["copper", "event_follow_ups", "follow_ups"])
        self.assertTrue(any(item["closing"] is not None for item in shown["notes"]["items"]))
        self.assertIsNone(next(item for item in shown["notes"]["items"] if item["source"] == "event_follow_ups")["check_by"])
        self.check_fixture("record-notes.json", shown)

    def test_no_round_source(self):
        shown = record_view.view(self.record_folders(None), Clock(UNCONFIGURED_NOW))
        self.assertEqual((shown["rounds"]["state"], shown["counts"]["state"]), ("not_configured", "not_known"))
        self.assertEqual(shown["counts"]["problem"],
                         record_view.COUNTS_UNKNOWN.format(reason=record_view.ROUNDS_NOT_CONFIGURED))
        self.assertEqual(shown["showcase"]["pilot"]["statements"][0]["state"], "missed")
        self.check_fixture("record-unconfigured.json", shown)


for _name in vars(notes.Notes):  # the notes world's own tests run in test_record_notes, not again here
    if _name.startswith("test_"):
        setattr(Fixtures, _name, None)
