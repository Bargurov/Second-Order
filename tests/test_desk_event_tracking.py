"""My tracking's group of event follow-ups in the Desk read (desk-view-0.8, follow_ups.events): the empty group, "Updated
after you closed it" and "Basis changed" through GET /api/desk (captured as frontend fixtures), the group that cannot be
read leaving the follow-up groups and the rounds listed, the follow-ups ledger that cannot be read leaving the event
group listed, and no folders listing nothing. SYNTHETIC worlds in temporary folders; every owner text is a marked test
value. test_desk_api.py is at its size limit, so these tests live here."""
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
from fastapi.testclient import TestClient  # noqa: E402
import event_follow_world as world  # noqa: E402
import test_desk_api as desk_tests  # noqa: E402
import test_follow_ups_rollback as rollback  # noqa: E402
from market_fakes import Clock  # noqa: E402
from second_order import desk_view, event_follow_view, fuels_weekly_sources  # noqa: E402
from second_order.api import create_app  # noqa: E402
from test_event_chain_api import BASE  # noqa: E402
from round_world import write_proposed_trial  # noqa: E402

SAVED = datetime(2026, 11, 20, 9, 0, tzinfo=timezone.utc)
DESK_NOW = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
EMPTY = {"state": "ready", "problem": None, "ledger": {"state": "valid", "problem": None, "latest": None},
         "threads": [], "closings": []}


class EventTracking(desk_tests.DeskReads):
    def setUp(self):
        super().setUp()
        self.events = world.write_world(self.root / "event-world", versions=1)
        # A weekly source record, so the rounds group reads ready and the fixtures show a Desk that can read it all.
        shutil.copyfile(fuels_weekly_sources.CONTENT_DIR / fuels_weekly_sources.WEEKLY_FILE,
                        self.events.fuels_content / fuels_weekly_sources.WEEKLY_FILE)
        self.ledger = self.root / "event-follow-ups"
        self.clock = Clock(SAVED)
        self.requests = 0

    def options(self):
        f = self.events
        return super().options() | {
            "fuels_content": f.fuels_content, "fuels_snapshots": f.fuels_snapshots, "fuels_weekly": f.fuels_weekly,
            "manual_events_dir": f.events, "event_follow_ups_dir": self.ledger, "desk_clock": lambda: DESK_NOW}

    def app(self) -> TestClient:
        """The Desk's app over the event world: the world's own inbox, which its members verify against."""
        r = self.root
        return TestClient(create_app(r / "prepared", None, r / "drafts", r / "reviews", r / "intake", r / "attempts",
                                     inbox=self.events.inbox, triage=r / "triage", links=r / "links",
                                     market=r / "market", related_records=r / "related",
                                     enrichment_sources=r / "es", snapshot_sources=r / "snap",
                                     snapshot_index=r / "index",
                                     round_notes_dir=r / "release-rounds",
                                     round_trial=write_proposed_trial(r / "proposed-trial.json"), **self.options()),
                          base_url=BASE)

    def request_id(self) -> str:
        self.requests += 1
        return f"{self.requests:032x}"

    def note(self, **fields) -> dict:
        return world.note(self.ledger, self.events, self.clock, request_id=self.request_id(), **fields)

    def close(self, **fields) -> dict:
        return world.close(self.ledger, self.events, self.clock, request_id=self.request_id(), **fields)

    def area(self) -> dict:
        with self.app() as client:
            return self.desk(client)["follow_ups"]

    def corrupt(self, folder: Path) -> None:
        first = sorted(folder.glob("0*.json"))[0]
        first.write_bytes(first.read_bytes().replace(b"TEST VALUE", b"TEST VALUF", 1))

    def test_the_area_carries_the_event_group(self):
        with self.app() as client:
            shown = self.desk(client)
        self.assertEqual(shown["view_version"], "desk-view-0.9")
        self.assertEqual(shown["follow_ups"]["events"], EMPTY)

    def test_updated_after_closing_reaches_the_desk(self):
        self.note()
        closing = self.close()
        before = self.area()
        self.assertEqual(before["events"]["threads"][0]["line"], None)
        world.commit_version(self.events, 2)
        with self.app() as client:
            shown = self.desk(client)
        events = shown["follow_ups"]["events"]
        self.assertEqual((events["state"], events["problem"]), ("ready", None))
        self.assertEqual(events["ledger"], {"state": "valid", "problem": None, "latest": closing["note_id"]})
        [line] = events["threads"]
        self.assertEqual((line["state"], line["line"], line["marks"]), ("closed", "updated_after_closing", []))
        self.assertEqual(line["update"]["reason"], "new_observation")
        self.assertEqual([row["note_id"] for row in events["closings"]], [closing["note_id"]])
        self.assertEqual(shown["follow_ups"]["threads"]["items"], [])  # the follow-up ledger holds no thread
        self.assertEqual({key: value for key, value in shown["follow_ups"].items() if key != "events"},
                         {key: value for key, value in self.without_the_event_ledger().items() if key != "events"})
        self.check_fixture("desk-event-updated.json", shown)

    def without_the_event_ledger(self) -> dict:
        """The follow-ups area as it reads with an event ledger that holds nothing."""
        self.ledger = self.root / "no-event-follow-ups"
        return self.area()

    def test_an_open_event_thread_due_and_basis_changed(self):
        self.note(question=world.QUESTION, expectation=world.EXPECTATION, check_by="2026-11-25")
        world.commit_version(self.events, 2)
        with self.app() as client:
            shown = self.desk(client)
        [line] = shown["follow_ups"]["events"]["threads"]
        self.assertEqual((line["state"], line["due"], line["line"], line["check_by"]),
                         ("open", "due", "basis_changed", "2026-11-25"))
        self.assertEqual(line["basis"]["version"], 1)
        self.assertEqual(line["event"]["version"], 2)
        self.assertEqual(line["marks"], [event_follow_view.UPDATED_MARK, event_follow_view.EARLIER_MARK])
        self.assertEqual(shown["follow_ups"]["events"]["closings"], [])
        self.check_fixture("desk-event-open.json", shown)

    def test_an_invalid_event_ledger_leaves_the_follow_ups_listed(self):
        self.note()
        self.corrupt(self.ledger)
        self.follow = rollback.follow_up_folder(self.root / "beside")
        area = self.area()
        events = area["events"]
        self.assertEqual((events["state"], events["ledger"]["state"], events["threads"], events["closings"]),
                         ("unreadable", "invalid", [], []))
        self.assertEqual(events["problem"], events["ledger"]["problem"])
        self.assertEqual((area["ledger"]["state"], len(area["closed"]["items"])), ("valid", 1))
        self.assertEqual(area["rounds"], self.without_the_event_ledger()["rounds"])

    def test_an_invalid_follow_ups_ledger_leaves_the_event_group_listed(self):
        self.note()
        beside = rollback.follow_up_folder(self.root / "beside")
        self.corrupt(beside)
        self.follow = beside
        area = self.area()
        self.assertEqual((area["ledger"]["state"], area["threads"]["state"], area["closed"]["items"]),
                         ("invalid", "unreadable", []))
        self.assertEqual((area["events"]["state"], len(area["events"]["threads"])), ("ready", 1))

    def test_a_group_that_cannot_be_read_is_one_sentence_and_the_rest_stays(self):
        self.follow = rollback.follow_up_folder(self.root / "beside")
        with mock.patch.object(event_follow_view, "tracking_group", side_effect=RuntimeError("C:\\secret path")):
            area = self.area()
        sentence = "The event follow-ups could not be read on this machine (RuntimeError)."
        self.assertEqual(desk_view.EVENTS_NOT_READ.format(error="RuntimeError"), sentence)
        self.assertEqual(area["events"], {"state": "unreadable", "problem": sentence,
                                          "ledger": {"state": "invalid", "problem": sentence, "latest": None},
                                          "threads": [], "closings": []})
        self.assertNotIn("secret", json.dumps(area["events"]))
        self.assertEqual((area["ledger"]["state"], len(area["closed"]["items"])), ("valid", 1))
        self.assertEqual(area["rounds"], self.without_the_event_ledger()["rounds"])

    def test_no_event_folders_list_nothing(self):
        self.assertEqual(desk_view._events(SimpleNamespace(event_follow=None), DESK_NOW), EMPTY)
        self.assertIsNone(desk_view.DeskFolders.__dataclass_fields__["event_follow"].default)


if __name__ == "__main__":
    unittest.main()
