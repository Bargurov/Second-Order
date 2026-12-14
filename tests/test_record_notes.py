"""The call record's notes (record_notes): each saved note that holds an expectation is one call of its own, newest
saved first, with its check-by date, the version it was saved on, the existing readers' own "since saved" lines and its
closing's words; each ledger is read apart, and the notes never change the EIA round counts. The inbox and copper
worlds are test_desk_api.DeskReads'; the manual event is the event follow-up world's (event_follow_world). Every world
is SYNTHETIC, in a temporary folder; every text of the owner's is a marked test value."""
import hashlib
import inspect
import json
from pathlib import Path
import sys
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import event_chain_fakes as fakes  # noqa: E402
import event_follow_world as event_world  # noqa: E402
import manual_event_fakes  # noqa: E402
import test_copper_research_api as copper  # noqa: E402
import test_desk_api as desk  # noqa: E402
import test_follow_ups as ledger  # noqa: E402
from market_fakes import Clock, fill_inbox  # noqa: E402
from round_world import write_record_world  # noqa: E402
from second_order import (copper_research_view, desk_news, follow_ups, inbox_archive, manual_event_view,  # noqa: E402
                          publication_comparison as pc, record_notes, research_notes)
from second_order.event_chain_schema import ChainRefused  # noqa: E402
from second_order.event_follow_ups import EVENTS  # noqa: E402
from second_order.event_follow_view import EventFollowFolders  # noqa: E402
from second_order.record_notes import (ENTRY_CHANGED, EVENT_NEWER, SOURCE_NOT_READ, VERSION_NOT_HELD,  # noqa: E402
                                       closing_after, notes_section)
from second_order.record_view import RecordFolders, view  # noqa: E402
from test_event_chain_view import fcx_file  # noqa: E402

ACCOUNT = {"user_id": "u1", "username": "owner"}
FIRST = ledger.EXPECTATION
SECOND = "TEST VALUE, not the owner's view: margins widen again after the release."
LATER = "TEST VALUE, not the owner's view: the storage gap closes before the winter."
REVISED = "Synthetic refinery margins article, revised"
READY = {"state": "ready", "problem": None}
NAMES = ["follow_ups", "copper", "event_follow_ups"]


def ready_sources() -> list[dict]:
    return [{"source": name, **READY} for name in NAMES]


def by_id(section: dict) -> dict[str, dict]:
    return {item["note_id"]: item for item in section["items"]}


def closed_as(record: dict) -> dict:
    """A closing record as a call carries it."""
    return {"note_id": record["note_id"], "saved_at": record["saved_at"], "text": record["text"]}


class Notes(desk.DeskReads):
    """DeskReads' Event Inbox entries and copper comparison, saved on through their own ledgers at the test's clock (a
    minute later each time), and on demand the manual event of event_follow_world, version 2 staged."""

    def setUp(self):
        super().setUp()
        self.clock = Clock(desk.NOW)
        self.event_follow = None

    # ------------------------------------------------------------------ helpers

    def events_on(self) -> None:
        self.events = event_world.write_world(self.root / "event-world", versions=1)
        self.event_follow = EventFollowFolders(ledger=self.root / "event-follow-ups", events=self.events)

    def section(self) -> dict:
        return notes_section(self.follow, self.inbox, self.folders, self.notes, self.event_follow, self.clock())

    def entry_note(self, ident: str | None = None, **fields) -> dict:
        self.clock.advance(minutes=1)
        ident = ident or self.item_id
        past = follow_ups.history(self.follow)
        body = {"parent_note_id": past[-1]["note_id"] if past else None,
                "origin": {"item_id": ident, "content_sha256": self.entry(ident)["content_sha256"]}, "follows": None,
                "text": ledger.NOTE, "question": None, "expectation": None, "check_by": None, **fields}
        return follow_ups.save_event_note(self.follow, self.inbox, ident,
                                          follow_ups.parse_note(json.dumps(body).encode("utf-8")), ACCOUNT, self.clock)

    def close(self, closes: str, about: dict | None = None) -> dict:
        """A closing in the follow-ups ledger, with the quotes the route passes: the entry's, or the copper
        subject's."""
        self.clock.advance(minutes=1)
        about = about or {"kind": "event", "id": self.item_id}
        quotes = (follow_ups.entry_quotes(self.inbox, about["id"]) if about["kind"] == "event"
                  else copper_research_view.subject(self.folders, about["kind"], about["id"])["quotes"])
        past = follow_ups.history(self.follow)
        body = {"parent_note_id": past[-1]["note_id"] if past else None, "about": about, "closes": closes,
                "text": ledger.CLOSING}
        return follow_ups.save_closing(self.follow, research_notes.history(self.notes),
                                       follow_ups.parse_closing(json.dumps(body).encode("utf-8")), ACCOUNT, self.clock,
                                       quotes)

    def copper_note(self, **fields) -> dict:
        self.clock.advance(minutes=1)
        subject = copper_research_view.subject(self.folders, "comparison", copper.COMPARISON)
        past = research_notes.history(self.notes)
        body = {"parent_note_id": past[-1]["note_id"] if past else None,
                "about": {"kind": "comparison", "id": copper.COMPARISON}, "subject_sha256": subject["sha256"],
                "follows": None, "text": copper.NOTE, "expectation": None, "question": None, **fields}
        return research_notes.save(self.notes, subject, research_notes.parse(json.dumps(body).encode("utf-8")),
                                   ACCOUNT, self.clock)

    def event_note(self, **fields) -> dict:
        self.clock.advance(minutes=1)
        return event_world.note(self.event_follow.ledger, self.events, self.clock, **fields)

    def copper_view_notes(self) -> list[dict]:
        return copper_research_view.view(self.folders, self.notes, self.clock)["notes"]["items"]

    def second_comparison_version(self) -> None:
        first = dict(fakes.world_comparison(None), evidence=pc.pin(fakes.world_comparison(None), self.folders))
        second = dict(first, version=2, previous_version=1, change={"note": "The wording of one label was revised"})
        fakes.write_comparison(self.folders.theses, copper.COMPARISON, [first, second], ["2026-11-10"] * 2)

    # ------------------------------------------------------------------ tests

    def test_each_note_with_an_expectation_is_its_own_call(self):
        first = self.entry_note(expectation=FIRST, check_by="2026-11-20")
        self.entry_note()  # a note with no expectation is no call
        third = self.entry_note(expectation=SECOND, check_by="2026-11-27", follows=first["note_id"])
        shown = self.section()
        self.assertEqual((shown["state"], shown["problem"], shown["sources"]), ("ready", None, ready_sources()))
        self.assertEqual([item["note_id"] for item in shown["items"]], [third["note_id"], first["note_id"]])
        newer, older = shown["items"]
        subject = {"kind": "event", "id": self.item_id, "title": ledger.TITLE,
                   "path": desk_news.event_path(self.item_id)}
        self.assertTrue(subject["path"].startswith("/events/inbox/"))
        for item, record, words, day in ((older, first, FIRST, "2026-11-20"), (newer, third, SECOND, "2026-11-27")):
            with self.subTest(note=record["sequence"]):
                bound = record["basis"]["event"]
                self.assertEqual(item, {
                    "source": "follow_ups", "note_id": record["note_id"], "saved_at": record["saved_at"],
                    "expectation": words, "check_by": day, "subject": subject,
                    "saved_on": {"version": bound["version"], "versions": bound["versions"]}, "since": [],
                    "masked": False, "closing": None})
        self.assertEqual(older["saved_on"], {"version": 1, "versions": 1})
        self.assertGreater(newer["saved_at"], older["saved_at"])

    def test_a_note_without_an_expectation_is_not_listed(self):
        """As on the real data: two copper notes on the comparison, the second following the first, neither with an
        expectation, saved on version 1 of a comparison that has a version 2."""
        first = self.copper_note()
        self.copper_note(follows=first["note_id"], text="TEST VALUE: a later note on the same comparison.")
        self.second_comparison_version()
        held = self.copper_view_notes()
        self.assertEqual([(item["state"], item["expectation"]) for item in held],
                         [("earlier_basis", None), ("earlier_basis", None)])
        shown = self.section()
        self.assertEqual((shown["items"], shown["sources"]), ([], ready_sources()))

    def test_since_lines_are_the_existing_readers(self):
        with self.subTest(source="follow_ups"):
            note = self.entry_note(expectation=FIRST)
            self.inbox_clock.advance(hours=1)
            fill_inbox(self.inbox, ledger.feeds(REVISED), self.inbox_clock)
            (item,) = self.section()["items"]
            self.assertEqual(item["since"], ["The entry changed since you saved: its title"])
            self.assertEqual(item["since"], [ENTRY_CHANGED.format(fields="title")])
            self.assertEqual((item["subject"]["title"], item["saved_on"]), (REVISED, {"version": 1, "versions": 1}))
            inbox_archive.archive_path(self.inbox, "eia-todayinenergy").unlink()  # the version saved on is not held
            shown = follow_ups.entry_view(self.follow, self.inbox, self.item_id, "2026-11-11")["records"][0]
            self.assertEqual((shown["differs"], shown["basis_held"]), (["title"], False))
            (item,) = self.section()["items"]
            self.assertEqual(item["since"], [ENTRY_CHANGED.format(fields="title"), VERSION_NOT_HELD])
            self.assertEqual(VERSION_NOT_HELD, "The version you saved on is no longer held here")
            self.assertEqual(item["note_id"], note["note_id"])
            (self.follow / "000001.json").rename(self.root / "follow-ups-set-aside.json")  # the others' notes below
            self.assertEqual(self.section()["items"], [])
        with self.subTest(source="copper"):
            note = self.copper_note(expectation=copper.EXPECTATION)
            self.second_comparison_version()
            (held,) = self.copper_view_notes()
            (item,) = self.section()["items"]
            self.assertIsNotNone(held["hindsight"])
            self.assertEqual(held["differs"], ["The comparison has a newer version (2) than version 1, which this note "
                                               "was saved on"])
            self.assertEqual(item["since"], [*held["differs"], held["hindsight"]])
            self.assertEqual((item["source"], item["note_id"], item["expectation"], item["check_by"], item["masked"]),
                             ("copper", note["note_id"], copper.EXPECTATION["text"], "2027-02-28", False))
            self.assertEqual(item["subject"], {"kind": "comparison", "id": copper.COMPARISON,
                                               "title": held["subject_title"],
                                               "path": f"/copper/comparisons/{copper.COMPARISON}"})
            self.assertEqual(item["saved_on"], {"version": 1, "versions": None})
            self.notes.rename(self.root / "copper-notes-set-aside")
        with self.subTest(source="event_follow_ups"):
            self.events_on()
            first = self.event_note(expectation=event_world.EXPECTATION, check_by="2026-11-30")
            (item,) = self.section()["items"]
            title = manual_event_view.history_of(self.events, event_world.EVENT_ID)["title"]
            self.assertEqual(item, {
                "source": "event_follow_ups", "note_id": first["note_id"], "saved_at": first["saved_at"],
                "expectation": event_world.EXPECTATION, "check_by": "2026-11-30",
                "subject": {"kind": "manual_event", "id": event_world.EVENT_ID, "title": title,
                            "path": f"/events/event/{event_world.EVENT_ID}"},
                "saved_on": {"version": 1, "versions": None}, "since": [], "masked": False, "closing": None})
            event_world.commit_version(self.events, 2)
            (item,) = self.section()["items"]
            self.assertEqual(item["since"], ["Saved on version 1; the event's latest version is 2"])
            self.assertEqual(item["since"], [EVENT_NEWER.format(saved=1, latest=2)])
            second = self.event_note(expectation=event_world.EXPECTATION)  # on version 2, then version 2 rewritten
            record = json.loads((self.events.events / event_world.EVENT_ID / "v2.json").read_bytes())
            record["title"] = "SYNTHETIC: the event's title rewritten under the note"
            manual_event_fakes.write_event_version(self.events, event_world.EVENT_ID, 2, record)
            newer, older = self.section()["items"]
            self.assertEqual((newer["note_id"], older["note_id"]), (second["note_id"], first["note_id"]))
            self.assertEqual(newer["since"], ["Version 2 is not as it was when your record named it"])
            self.assertEqual(older["since"], [EVENT_NEWER.format(saved=1, latest=2)])
            with mock.patch.object(manual_event_view, "history_of", side_effect=OSError(str(self.root))):
                shown = self.section()
            self.assertEqual([(item["subject"]["title"], item["since"]) for item in shown["items"]],
                             [(None, ["This event cannot be read on this machine (OSError)."])] * 2)
            self.assertNotIn(str(self.root), json.dumps(shown))

    def test_the_first_closing_after_the_note_is_its_closing(self):
        closings = [{"note_id": "c1", "saved_at": "2026-11-11T15:02:00+00:00", "text": "TEST VALUE: one.",
                     "closes": {"ledger": "follow-ups", "note_id": "a"}},
                    {"note_id": "c2", "saved_at": "2026-11-11T15:04:00+00:00", "text": "TEST VALUE: two.",
                     "closes": {"ledger": "follow-ups", "note_id": "b"}}]
        self.assertEqual(closing_after("a", ["a", "b"], closings), closed_as(closings[0]))
        self.assertEqual(closing_after("b", ["a", "b"], closings), closed_as(closings[1]))
        self.assertEqual(closing_after("a", ["a", "b"], closings[1:]), closed_as(closings[1]))  # closed at a later note
        self.assertIsNone(closing_after("c", ["a", "b", "c"], closings))
        a = self.entry_note(expectation=FIRST)
        c1 = self.close(a["note_id"])
        b = self.entry_note(expectation=SECOND)
        c2 = self.close(b["note_id"])
        d = self.entry_note(self.other_id, expectation=LATER)  # open
        e = self.copper_note(expectation=copper.EXPECTATION)
        c3 = self.close(e["note_id"], {"kind": "comparison", "id": copper.COMPARISON})
        self.assertEqual(c3["closes"], {"ledger": "copper", "note_id": e["note_id"]})
        shown = self.section()
        self.assertEqual([item["note_id"] for item in shown["items"]],
                         [e["note_id"], d["note_id"], b["note_id"], a["note_id"]])
        self.assertEqual({key: item["closing"] for key, item in by_id(shown).items()},
                         {a["note_id"]: closed_as(c1), b["note_id"]: closed_as(c2), d["note_id"]: None,
                          e["note_id"]: closed_as(c3)})
        self.assertEqual(closed_as(c1)["text"], ledger.CLOSING)

    def test_a_masked_copper_expectation_stays_masked(self):
        self.copper_note(expectation=copper.EXPECTATION)
        fcx_file(self.folders, "10q-2026q3").unlink()  # a pinned document removed
        (held,) = self.copper_view_notes()
        self.assertTrue(held["masked"])
        (item,) = self.section()["items"]
        self.assertEqual((item["masked"], item["expectation"]), (True, held["expectation"]["text"]))
        self.assertEqual(item["expectation"], copper.EXPECTATION["text"].replace("5%", "[figure withheld]"))
        self.assertIn(held["mask_reason"], item["since"])
        self.assertEqual(item["since"], [*held["differs"], held["hindsight"], held["mask_reason"]])
        self.assertNotIn("5%", json.dumps(item))

    def test_one_source_that_cannot_be_read_leaves_the_others(self):
        self.events_on()
        self.entry_note(expectation=FIRST)
        self.copper_note(expectation=copper.EXPECTATION)
        self.event_note(expectation=event_world.EXPECTATION)
        self.assertEqual([item["source"] for item in self.section()["items"]], list(reversed(NAMES)))
        path = self.follow / "000001.json"
        original = path.read_bytes()
        record = json.loads(original)
        record["text"] = "TEST VALUE, not the owner's view: the note edited by hand."
        path.write_bytes(json.dumps(record, indent=1).encode("utf-8"))
        problem = follow_ups.ledger_of(self.follow)[1]["problem"]
        self.assertTrue(problem.startswith("The saved follow-ups"), problem)
        shown = self.section()
        self.assertEqual(shown["sources"], [{"source": "follow_ups", "state": "unreadable", "problem": problem},
                                            {"source": "copper", **READY}, {"source": "event_follow_ups", **READY}])
        self.assertEqual([item["source"] for item in shown["items"]], ["event_follow_ups", "copper"])
        self.assertEqual((shown["state"], shown["problem"]), ("ready", None))
        path.write_bytes(original)
        with mock.patch.object(copper_research_view, "view",
                               side_effect=ChainRefused(503, f"SYNTHETIC: a refusal naming {self.root}")):
            refused = self.section()
        sentence = "The copper notes could not be read on this machine (ChainRefused)."
        self.assertEqual(SOURCE_NOT_READ.format(words="copper notes", error="ChainRefused"), sentence)
        self.assertEqual(refused["sources"][1], {"source": "copper", "state": "unreadable", "problem": sentence})
        self.assertEqual([item["source"] for item in refused["items"]], ["event_follow_ups", "follow_ups"])
        self.assertNotIn(str(self.root), json.dumps(refused))
        with self.subTest(ledger="copper notes that do not verify"):
            path = self.notes / "000001.json"
            record = json.loads(path.read_bytes())
            record["text"] = "TEST VALUE: edited after it was saved."
            path.write_bytes(json.dumps(record, indent=1).encode("utf-8"))
            problem = copper_research_view.view(self.folders, self.notes, self.clock)["notes"]["problem"]
            self.assertIn("inconsistent", problem)
            shown = self.section()
            self.assertEqual(shown["sources"][1], {"source": "copper", "state": "unreadable", "problem": problem})
            self.assertEqual([item["source"] for item in shown["items"]], ["event_follow_ups", "follow_ups"])
        with self.subTest(ledger="event follow-ups that do not verify"):
            (self.event_follow.ledger / "000002.json").write_bytes(b"{}")
            problem = follow_ups.ledger_of(self.event_follow.ledger, ledger=EVENTS)[1]["problem"]
            shown = self.section()
            self.assertEqual(shown["sources"][2], {"source": "event_follow_ups", "state": "unreadable",
                                                   "problem": problem})
            self.assertEqual([item["source"] for item in shown["items"]], ["follow_ups"])

    def test_notes_never_change_the_counts(self):
        rounds, now = write_record_world(self.root / "record", self.root / "record" / "release-rounds")
        self.events_on()
        folders = RecordFolders(rounds=rounds, follow_ups=self.follow, inbox=self.inbox, copper=self.folders,
                                copper_notes=self.notes, event_follow=self.event_follow,
                                pilot=self.root / "fomc-pilot.json", store=None)
        before = view(folders, Clock(now))
        self.assertEqual((before["notes"]["items"], before["notes"]["sources"]), ([], ready_sources()))
        self.entry_note(expectation=FIRST)
        self.copper_note(expectation=copper.EXPECTATION)
        self.event_note(expectation=event_world.EXPECTATION)

        def hashes() -> dict:
            return {path.relative_to(self.root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                    for path in self.root.rglob("*") if path.is_file()}

        written = hashes()
        with mock.patch("socket.socket", side_effect=AssertionError("a read opened a socket")):
            after = view(folders, Clock(now))
        self.assertEqual(hashes(), written)
        self.assertEqual(len(after["notes"]["items"]), 3)
        self.assertEqual(after["notes"], notes_section(self.follow, self.inbox, self.folders, self.notes,
                                                       self.event_follow, now))
        self.assertEqual(after["counts"], before["counts"])
        self.assertEqual(after["counts"], {"state": "known", "problem": None, "with_verdict": 1,
                                           "waiting_for_verdict": 1, "waiting_for_figure": 1, "open": 1, "missed": 1})
        self.assertEqual(after["rounds"], before["rounds"])
        source = inspect.getsource(record_notes)
        for name in ("httpx", "socket", "fuels_eia", "urllib.request"):
            with self.subTest(name=name):
                self.assertNotIn(name, source)


if __name__ == "__main__":
    unittest.main()
