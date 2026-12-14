"""The event ledger (event_follow_ups): notes and closings about a manual fuels event, each bound to the latest version
on screen, with a request id, in a ledger of their own. SYNTHETIC events in temporary folders; every text of the
owner's is a marked test value."""
from datetime import datetime, timedelta, timezone
import inspect
import json
from pathlib import Path
import tempfile
import threading
import unittest

from second_order import event_follow_ups, follow_ups, manual_event_view, manual_events
from second_order.event_chain_records import RecordRefused

import manual_event_fakes
import test_follow_ups_rollback
from event_follow_world import (ACCOUNT, CLOSING, EVENT_ID, EXPECTATION, NOTE, QUESTION, close, commit_version,
                                latest_origin, note, write_world)
from market_fakes import Clock

EVENTS = event_follow_ups.EVENTS
NOW = datetime(2026, 11, 20, 9, 0, tzinfo=timezone.utc)
TODAY = "2026-11-20"


def sha_of(folders: manual_events.Folders, version: int) -> str:
    events, _ = manual_events.load_events(folders.events)
    return next(event for event in events if event["id"] == EVENT_ID)["versions"][version - 1]["sha256"]


class Saves(unittest.TestCase):
    def setUp(self, versions: int = 2):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folders = write_world(self.root, versions=versions)
        self.ledger, self.clock = self.root / "event-follow-ups", Clock(NOW)

    def note(self, **fields) -> dict:
        return note(self.ledger, self.folders, self.clock, **fields)

    def close(self, **fields) -> dict:
        return close(self.ledger, self.folders, self.clock, **fields)

    def refused(self, call, *args, **fields) -> tuple[int, str, str | None]:
        with self.assertRaises(RecordRefused) as caught:
            call(*args, **fields)
        error = caught.exception
        return error.status, error.message, error.latest

    def records(self) -> list[dict]:
        return follow_ups.history(self.ledger, EVENTS)

    def no_file(self) -> None:
        self.assertEqual(self.records(), [])
        self.assertTrue(not self.ledger.exists() or not any(self.ledger.iterdir()))


class Notes(Saves):
    def test_first_note_opens_the_thread_on_the_latest_version(self):
        saved = self.note()
        records = self.records()
        self.assertEqual(records, [saved])
        self.assertEqual(saved["record_kind"], "event_follow_note")
        self.assertEqual(saved["record_version"], "event-follow-up-0.1")
        self.assertEqual(saved["about"], {"kind": "manual_event", "id": EVENT_ID})
        self.assertEqual(saved["basis"], {"event": {"id": EVENT_ID, "version": 2, "sha256": sha_of(self.folders, 2)}})
        self.assertEqual(saved["saved_at"], NOW.isoformat())
        self.assertEqual(saved["account"], ACCOUNT)
        self.assertEqual(set(saved), follow_ups.RECORD_FIELDS["event_note"] | {"request_id"})
        thread = follow_ups.threads(records, [], TODAY, ledger=EVENTS)[0]
        self.assertEqual((thread["state"], thread["ledger"]), ("open", "event-follow-ups"))

    def test_an_older_version_is_refused_with_409(self):
        self.assertEqual(self.refused(self.note, version=1), (409, event_follow_ups.CHANGED, None))
        self.no_file()

    def test_a_sha_not_the_files_is_refused_with_409(self):
        origin = {**latest_origin(self.folders), "sha256": "0" * 64}
        self.assertEqual(self.refused(self.note, origin=origin), (409, event_follow_ups.CHANGED, None))
        self.no_file()

    def test_the_origin_must_match_all_three(self):
        latest = latest_origin(self.folders)
        mixed = [{**latest, "sha256": sha_of(self.folders, 1)},  # the latest number, another version's SHA-256
                 {**latest, "version": 1}]  # an older number, the latest's SHA-256
        for origin in mixed:
            self.assertEqual(self.refused(self.note, origin=origin), (409, event_follow_ups.CHANGED, None))
        self.assertEqual(self.refused(self.note, origin={**latest, "id": "another-event"}),
                         (422, event_follow_ups.ORIGIN, None))
        self.no_file()
        self.assertEqual(self.note(origin=dict(latest))["basis"]["event"], latest)

    def test_an_origin_for_another_event_is_422(self):
        for origin in ({**latest_origin(self.folders), "id": "another-event"},
                       {"id": EVENT_ID, "version": 2},
                       {**latest_origin(self.folders), "version": "2"},
                       {**latest_origin(self.folders), "version": True},
                       {**latest_origin(self.folders), "sha256": "A" * 64}, "origin"):
            self.assertEqual(self.refused(self.note, origin=origin)[:2], (422, event_follow_ups.ORIGIN))
        self.no_file()

    def test_unknown_event_404_and_unreadable_event_409(self):
        origin = latest_origin(self.folders)
        self.assertEqual(self.refused(self.note, event_id="no-such-event", origin={**origin, "id": "no-such-event"}),
                         (404, manual_event_view.NO_EVENT, None))
        self.no_file()
        path = self.folders.events / EVENT_ID / "v1.json"
        record = json.loads(path.read_bytes())
        record["prepared_by"] = "Claude (AI-drafted, edited)"  # the index SHA-256 no longer matches
        path.write_bytes((json.dumps(record, indent=1) + "\n").encode("utf-8"))
        self.assertEqual(self.refused(self.note, origin=origin), (409, event_follow_ups.NOT_READABLE, None))
        self.no_file()

    def test_a_stale_parent_is_409_with_the_latest(self):
        first = self.note()
        self.assertEqual(self.refused(self.note, parent_note_id=None),
                         (409, follow_ups.STALE, first["note_id"]))
        self.assertEqual(self.refused(self.note, parent_note_id="f" * 64),
                         (409, follow_ups.STALE, first["note_id"]))
        self.assertEqual(len(self.records()), 1)

    def test_the_request_id_is_stored_once(self):
        first = self.note(request_id="a" * 32)
        self.assertEqual(first["request_id"], "a" * 32)
        closing = self.close(request_id="b" * 32)
        self.assertEqual(closing["request_id"], "b" * 32)
        fields = {"parent_note_id": closing["note_id"], "origin": latest_origin(self.folders), "follows": None,
                  "text": NOTE, "question": None, "expectation": None, "check_by": None}
        for wrong in ({}, {"request_id": "a" * 31}, {"request_id": "A" * 32}, {"request_id": 5},
                      {"request_id": "g" * 32}, {"request_id": "a" * 33}):
            with self.assertRaises(RecordRefused) as caught:
                event_follow_ups.parse_note(json.dumps({**fields, **wrong}).encode("utf-8"))
            self.assertEqual((caught.exception.status, caught.exception.message), (422, event_follow_ups.REQUEST_ID))
        closing_body = {"parent_note_id": fields["parent_note_id"], "origin": fields["origin"], "closes": "c" * 64,
                        "text": CLOSING}
        for call, body in ((event_follow_ups.parse_note, fields), (event_follow_ups.parse_closing, closing_body)):
            with self.assertRaises(RecordRefused) as caught:
                call(json.dumps(body).encode("utf-8"))
            self.assertEqual((caught.exception.status, caught.exception.message), (422, event_follow_ups.REQUEST_ID))
        # any other body fault keeps the sentence that names every field, request_id among them
        without_text = {k: v for k, v in fields.items() if k != "text"}
        closing_without_text = {k: v for k, v in closing_body.items() if k != "text"}
        for call, names, bodies in (
                (event_follow_ups.parse_note, event_follow_ups.NOTE_FIELDS,
                 ({**fields, "request_id": "a" * 32, "extra": 1}, {**without_text, "request_id": "a" * 32},
                  without_text)),
                (event_follow_ups.parse_closing, event_follow_ups.CLOSING_FIELDS,
                 ({**closing_body, "request_id": "a" * 32, "extra": 1},
                  {**closing_without_text, "request_id": "a" * 32}, closing_without_text))):
            label = "note" if call is event_follow_ups.parse_note else "closing"
            for body in bodies:
                with self.assertRaises(RecordRefused) as caught:
                    call(json.dumps(body).encode("utf-8"))
                self.assertEqual((caught.exception.status, caught.exception.message),
                                 (422, f"The {label} must contain exactly {', '.join(names)}"))
        self.assertEqual(self.refused(self.note, request_id="a" * 32),
                         (409, event_follow_ups.REPEATED, closing["note_id"]))
        self.assertEqual(len(self.records()), 2)
        for broken in ({k: v for k, v in first.items() if k != "request_id"}, {**first, "request_id": "A" * 32},
                       {**first, "request_id": None}, {**first, "request_id": 7}):
            self.assertFalse(event_follow_ups.shaped(broken))
        self.assertTrue(event_follow_ups.shaped(first))

    def test_shaped_never_raises_on_any_json_value(self):
        for value in (None, 1, "x", [], {}, {"record_kind": []}, {"record_kind": "closing"},
                      {"record_kind": event_follow_ups.NOTE_KIND, "about": 3}):
            self.assertFalse(event_follow_ups.shaped(value))

    def test_two_competing_saves_one_wins(self):
        def race(first, second) -> list:
            barrier, outcomes = threading.Barrier(2), []

            def run(call):
                barrier.wait()
                try:
                    outcomes.append(("saved", call()))
                except RecordRefused as error:
                    outcomes.append(("refused", error))

            threads = [threading.Thread(target=run, args=(call,)) for call in (first, second)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            return outcomes

        def check(outcomes: list, before: int) -> None:
            self.assertEqual(sorted(kind for kind, _ in outcomes), ["refused", "saved"])
            winner = next(result for kind, result in outcomes if kind == "saved")
            loser = next(result for kind, result in outcomes if kind == "refused")
            self.assertEqual(loser.status, 409)
            self.assertEqual(loser.latest, winner["note_id"])
            self.assertEqual(len(self.records()), before + 1)
            self.assertEqual(follow_ups.ledger_of(self.ledger, ledger=EVENTS)[1]["state"], "valid")

        check(race(lambda: self.note(parent_note_id=None), lambda: self.note(parent_note_id=None)), 0)
        parent = self.records()[0]["note_id"]
        check(race(lambda: self.note(parent_note_id=parent, request_id="1" * 32),
                   lambda: self.close(parent_note_id=parent, closes=parent, request_id="2" * 32)), 1)

    def test_six_words_of_a_member_are_refused(self):
        words = manual_event_fakes.CORE_EXCERPT.split()
        six = " ".join(words[3:9])
        self.assertEqual(self.refused(self.note, text=f"TEST VALUE: {six}")[0], 422)
        self.assertEqual(self.refused(self.note, text=NOTE, question=f"TEST VALUE: {six}")[0], 422)
        self.assertEqual(self.refused(self.note, text=NOTE, expectation=f"TEST VALUE: {six}")[0], 422)
        self.no_file()
        self.assertEqual(self.note(text="TEST VALUE: " + " ".join(words[3:7]))["record_kind"], "event_follow_note")

    def test_check_by_before_today_and_a_foreign_follows_are_422(self):
        yesterday = (NOW - timedelta(days=1)).date().isoformat()
        self.assertEqual(self.refused(self.note, check_by=yesterday)[0], 422)
        self.assertEqual(self.refused(self.note, check_by="not a day")[0], 422)
        self.assertEqual(self.refused(self.note, follows="a" * 64)[0], 422)
        self.no_file()
        first = self.note(question=QUESTION, expectation=EXPECTATION, check_by=TODAY)
        self.assertEqual(self.refused(self.note, follows="a" * 64)[0], 422)
        second = self.note(follows=first["note_id"])
        self.assertEqual(second["follows"], first["note_id"])

    def test_a_hand_edited_record_makes_the_ledger_unverifiable(self):
        first = self.note()
        path = self.ledger / "000001.json"
        record = json.loads(path.read_bytes())
        record["text"] = "TEST VALUE: edited by hand."
        path.write_bytes(json.dumps(record).encode("utf-8"))
        records, state = follow_ups.ledger_of(self.ledger, ledger=EVENTS)
        self.assertEqual((records, state["state"]), ([], "invalid"))
        self.assertTrue(state["problem"].startswith("The saved event follow-ups"))
        self.assertEqual(self.refused(self.note, parent_note_id=first["note_id"])[0], 500)
        self.assertEqual(self.refused(self.close, parent_note_id=first["note_id"], closes=first["note_id"])[0], 500)


class Closings(Saves):
    def test_a_closing_binds_the_version_and_names_the_latest_note(self):
        first = self.note()
        closing = self.close()
        self.assertEqual(set(closing), follow_ups.RECORD_FIELDS["closing"] | {"basis", "request_id"})
        self.assertEqual(closing["closes"], {"ledger": "event-follow-ups", "note_id": first["note_id"]})
        self.assertEqual(closing["basis"], {"event": {"id": EVENT_ID, "version": 2, "sha256": sha_of(self.folders, 2)}})
        self.assertEqual(closing["about"], {"kind": "manual_event", "id": EVENT_ID})
        self.assertEqual(closing["text"], CLOSING)
        records = self.records()
        self.assertEqual(records, [first, closing])
        self.assertEqual(follow_ups.threads(records, [], TODAY, ledger=EVENTS)[0]["state"], "closed")


class OnOlderVersion(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folders = write_world(self.root, versions=1)
        self.ledger, self.clock = self.root / "event-follow-ups", Clock(NOW)

    def test_a_closing_on_an_older_version_is_409(self):
        first = note(self.ledger, self.folders, self.clock)
        self.assertEqual(first["basis"]["event"]["version"], 1)
        commit_version(self.folders, 2)
        with self.assertRaises(RecordRefused) as caught:
            close(self.ledger, self.folders, self.clock, version=1)
        self.assertEqual((caught.exception.status, caught.exception.message, caught.exception.latest),
                         (409, event_follow_ups.CHANGED, first["note_id"]))
        with self.assertRaises(RecordRefused) as caught:  # a note on the old version is refused alike
            note(self.ledger, self.folders, self.clock, version=1)
        self.assertEqual(caught.exception.status, 409)
        closing = close(self.ledger, self.folders, self.clock)
        self.assertEqual(closing["basis"]["event"]["version"], 2)
        self.assertEqual(len(follow_ups.history(self.ledger, EVENTS)), 2)


class MoreClosings(Saves):
    def test_a_note_after_a_closing_reopens(self):
        self.note()
        self.close()
        again = self.note()
        threads = follow_ups.threads(self.records(), [], TODAY, ledger=EVENTS)
        self.assertEqual((len(threads), threads[0]["state"], threads[0]["notes"], threads[0]["latest_note_id"]),
                         (1, "open", 2, again["note_id"]))
        self.assertEqual(len(follow_ups.closings(self.records(), [], ledger=EVENTS)), 1)

    def test_closing_with_no_open_thread_404_and_not_the_latest_note_409(self):
        self.assertEqual(self.refused(self.close, closes="a" * 64), (404, follow_ups.NO_THREAD, None))
        first = self.note()
        second = self.note()
        self.assertEqual(self.refused(self.close, closes=first["note_id"]), (409, follow_ups.NEWER, second["note_id"]))
        self.close()
        self.assertEqual(self.refused(self.close, closes=second["note_id"])[:2], (404, follow_ups.NO_THREAD))
        self.assertEqual(len(self.records()), 3)

    def test_a_closing_checks_the_request_id_the_origin_and_the_words(self):
        first = self.note(request_id="a" * 32)
        self.assertEqual(self.refused(self.close, request_id="a" * 32), (409, event_follow_ups.REPEATED,
                                                                          first["note_id"]))
        self.assertEqual(self.refused(self.close, origin={**latest_origin(self.folders), "id": "other"})[:2],
                         (422, event_follow_ups.ORIGIN))
        six = " ".join(manual_event_fakes.CORE_EXCERPT.split()[3:9])
        self.assertEqual(self.refused(self.close, text=f"TEST VALUE: {six}")[0], 422)
        self.assertEqual(len(self.records()), 1)


class FollowUpLedgerUnchanged(unittest.TestCase):
    def test_the_follow_up_ledger_still_refuses_a_closing_with_a_basis(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = test_follow_ups_rollback.follow_up_folder(Path(tmp))
            records, state = follow_ups.ledger_of(folder)
            self.assertEqual(state["state"], "valid")
            closing = next(record for record in records if record["record_kind"] == "closing")
            self.assertEqual(set(closing), follow_ups.RECORD_FIELDS["closing"])
            self.assertTrue(follow_ups.shaped(closing))
            basis = {"event": {"id": EVENT_ID, "version": 2, "sha256": "0" * 64}}
            self.assertFalse(follow_ups.shaped({**closing, "basis": basis}))
            self.assertFalse(follow_ups.shaped({**closing, "request_id": "a" * 32}))
        self.assertIsNone(inspect.signature(follow_ups.save_closing).parameters["extra"].default)


if __name__ == "__main__":
    unittest.main()
