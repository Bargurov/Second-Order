"""One line per event follow-up thread (event-follow-up-view-0.1): "Updated after you closed it" once a version after
the one the closing named carries a verified update, "Basis changed" for an open thread saved on an earlier version,
and nothing for a refresh that brings the same data again, or a newer snapshot of a series the event does not cite.
SYNTHETIC events in temporary folders (event_follow_world); every text of the owner's is a marked test value."""
from datetime import datetime, timedelta, timezone
import inspect
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

from second_order import (event_follow_view, follow_ups, fuels_snapshots, fuels_sources, fuels_weekly_snapshots,
                          manual_event_view, manual_events)
from second_order.event_follow_ups import EVENTS
from second_order.event_follow_view import (BASIS_CHANGED, EARLIER_MARK, NOT_AS_SAVED, NOT_READ, NOT_READABLE, UPDATED, UPDATED_MARK,
                                            VIEW_VERSION, EventFollowFolders, event_follow_up, tracking_group)

import manual_event_fakes
from event_follow_world import (EVENT_ID, close, commit_version, identical_refresh, newer_snapshot, note,
                                write_same_values_version, write_world)
from market_fakes import Clock

NOW = datetime(2026, 11, 20, 9, 0, tzinfo=timezone.utc)
REFRESHED = datetime(2026, 11, 20, 6, 0, tzinfo=timezone.utc)  # an identical refresh, two days after v2's prices
LATER = timedelta(days=2)  # a newer snapshot, retrieved two days after the one it is written from
BRENT, WTI, HENRY_HUB = (fuels_sources.SERIES[role] for role in ("brent", "wti", "henry_hub"))
DIESEL, GASOLINE = manual_event_fakes.DIESEL, manual_event_fakes.GASOLINE
CRUDE_INPUT = "WCRRIUS2"  # a weekly series the world's event does not cite
NEW_PRICES = "Newer data is held: new prices through 12 Nov 2026 since this version was pinned."
PATH = "/events/event/refinery-runs-and-distillate"
LINE_KEYS = {"id", "title", "path", "state", "latest_note_id", "notes", "question", "expectation", "check_by", "due",
             "opening_words", "last_saved_at", "closed", "basis", "basis_verifies", "event", "event_problem", "since",
             "update", "line", "marks"}
READ_KEYS = {"view_version", "provider_called", "id", "ledger", "event", "event_problem", "records", "thread"}
CLOSING_KEYS = {"note_id", "parent_note_id", "about", "closes", "text", "saved_at", "account", "reopened", "title",
                "path", "named"}


def tree(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


class Lines(unittest.TestCase):
    def world(self, versions: int = 2) -> None:
        """A fresh world in its own temporary folder: the event with ``versions`` versions in place."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folders = write_world(self.root, versions=versions)
        self.follow = EventFollowFolders(ledger=self.root / "event-follow-ups", events=self.folders)
        self.clock = Clock(NOW)

    def note(self, **fields) -> dict:
        return note(self.follow.ledger, self.folders, self.clock, **fields)

    def close(self, **fields) -> dict:
        return close(self.follow.ledger, self.folders, self.clock, **fields)

    def record(self, number: int) -> dict:
        return json.loads((self.folders.events / EVENT_ID / f"v{number}.json").read_bytes().decode("utf-8"))

    def write(self, number: int, record: dict) -> None:
        manual_event_fakes.write_event_version(self.folders, EVENT_ID, number, record)

    def next_version(self, number: int, edit) -> None:
        """Version ``number``: the version before, renumbered, edited by ``edit`` and written with its index entry."""
        record = self.record(number - 1)
        record["version"], record["previous_version"] = number, number - 1
        edit(record)
        self.write(number, record)

    def sha_of(self, version: int) -> str:
        events, _ = manual_events.load_events(self.folders.events)
        return next(event for event in events if event["id"] == EVENT_ID)["versions"][version - 1]["sha256"]

    def line(self, now: datetime = NOW) -> dict:
        """The event's one line in My tracking's group, which the page's read carries too."""
        group = tracking_group(self.follow, now)
        self.assertEqual((group["state"], group["problem"]), ("ready", None))
        self.assertEqual(len(group["threads"]), 1)
        read = event_follow_up(self.follow, EVENT_ID, now)
        self.assertEqual(read["thread"], group["threads"][0])
        return group["threads"][0]

    def test_a_closing_then_a_significant_version_lists_updated_after_closing(self):
        self.world(versions=1)
        first = self.note()
        closing = self.close()
        line = self.line()
        self.assertEqual(LINE_KEYS, set(line))
        self.assertEqual((line["state"], line["line"], line["since"], line["update"], line["marks"]),
                         ("closed", None, [], None, []))
        self.assertEqual((line["basis"], line["basis_verifies"], line["event"]),
                         ({"version": 1, "sha256": self.sha_of(1)}, True, {"version": 1, "sha256": self.sha_of(1)}))
        commit_version(self.folders, 2)
        line = self.line()
        self.assertEqual((line["state"], line["line"], line["marks"]), ("closed", UPDATED, []))
        self.assertEqual(line["since"][0]["version"], 2)
        self.assertEqual({"version", "reason", "on", "what"}, set(line["since"][0]))
        self.assertEqual(line["update"]["reason"], "new_observation")
        self.assertEqual(line["update"]["on"], manual_event_fakes.NEWER_RETRIEVED.isoformat())
        self.assertEqual(line["update"], manual_event_view.view(self.folders, EVENT_ID)["update"])
        self.assertEqual((line["basis"], line["event"], line["event_problem"]),
                         ({"version": 1, "sha256": self.sha_of(1)}, {"version": 2, "sha256": self.sha_of(2)}, None))
        self.assertEqual((line["id"], line["title"], line["path"]), (EVENT_ID, self.record(2)["title"], PATH))
        self.assertEqual((line["latest_note_id"], line["notes"], line["closed"]),
                         (first["note_id"], 1, {"note_id": closing["note_id"], "saved_at": closing["saved_at"]}))
        read = event_follow_up(self.follow, EVENT_ID, NOW)
        self.assertEqual(READ_KEYS, set(read))
        self.assertEqual((read["view_version"], read["provider_called"], read["id"], read["event_problem"]),
                         (VIEW_VERSION, False, EVENT_ID, None))
        self.assertEqual(read["event"], {"version": 2, "sha256": self.sha_of(2), "title": self.record(2)["title"],
                                         "latest": 2})
        self.assertEqual(read["ledger"], {"state": "valid", "problem": None, "latest": closing["note_id"]})
        self.assertEqual([record["note_id"] for record in read["records"]], [first["note_id"], closing["note_id"]])
        for record in read["records"]:
            self.assertEqual((record["named"], record["on_latest"]), ({"version": 1, "sha256": self.sha_of(1)}, False))
        group = tracking_group(self.follow, NOW)
        self.assertEqual(len(group["closings"]), 1)
        self.assertEqual(CLOSING_KEYS, set(group["closings"][0]))
        self.assertEqual((group["closings"][0]["title"], group["closings"][0]["path"], group["closings"][0]["named"],
                          group["closings"][0]["reopened"]),
                         (self.record(2)["title"], PATH, {"version": 1, "sha256": self.sha_of(1)}, False))
        self.assertEqual(group["ledger"], read["ledger"])

    def test_a_note_reopens_and_removes_the_line(self):
        self.world(versions=1)
        self.note()
        self.close()
        commit_version(self.folders, 2)
        self.assertEqual(self.line()["line"], UPDATED)
        again = self.note()
        self.assertEqual(again["basis"]["event"]["version"], 2)
        line = self.line()
        self.assertEqual((line["state"], line["line"], line["marks"], line["since"], line["update"]),
                         ("open", None, [], [], None))
        self.assertEqual((line["basis"], line["notes"], line["closed"]),
                         ({"version": 2, "sha256": self.sha_of(2)}, 2, None))
        self.assertTrue(tracking_group(self.follow, NOW)["closings"][0]["reopened"])
        self.assertTrue(event_follow_up(self.follow, EVENT_ID, NOW)["records"][-1]["on_latest"])

    def test_the_line_stays_on_later_reads(self):
        self.world(versions=1)
        self.note()
        self.close()
        commit_version(self.folders, 2)
        for now in (NOW, NOW + timedelta(days=30), NOW):  # neither time nor being read takes it away
            with self.subTest(now=now):
                line = self.line(now)
                self.assertEqual((line["state"], line["line"]), ("closed", UPDATED))
                self.assertEqual(line["update"]["on"], manual_event_fakes.NEWER_RETRIEVED.isoformat())

    def test_an_identical_refresh_lists_nothing(self):
        self.world()
        self.note()
        self.close()
        before = manual_event_view.summaries(self.folders)["events"][0]
        cited = {entry["snapshot"] for entry in self.record(2)["measured"]}
        found = identical_refresh(self.folders, REFRESHED)
        self.assertTrue(cited.isdisjoint(found.values()))  # new snapshot ids, both held and verified
        prices = fuels_snapshots.load_all(self.folders.fuels_snapshots)
        weekly = fuels_weekly_snapshots.load_weekly(self.folders.fuels_weekly)
        self.assertEqual((prices["state"], weekly["state"]), ("verified", "verified"))
        self.assertIn(found["price"], [item["snapshot_id"] for item in prices["snapshots"]])
        self.assertIn(found["weekly"], [item["snapshot_id"] for item in weekly["snapshots"]])
        line = self.line()
        self.assertEqual((line["line"], line["state"], line["since"], line["marks"], line["event"]["version"]),
                         (None, "closed", [], [], 2))
        after = manual_event_view.summaries(self.folders)["events"][0]
        self.assertEqual((before["placed_at"], before["update"]), (after["placed_at"], after["update"]))
        self.assertEqual(manual_event_view.view(self.folders, EVENT_ID)["newer_held"], [])

    def test_a_version_citing_identical_snapshots_lists_nothing(self):
        self.world()
        self.note()
        self.close()
        found = identical_refresh(self.folders, REFRESHED)
        write_same_values_version(self.folders, 3, found["price"], found["weekly"])
        shown = manual_event_view.view(self.folders, EVENT_ID, 3)
        self.assertEqual({entry["snapshot"] for entry in shown["measured"]}, set(found.values()))
        self.assertEqual({entry["state"] for entry in shown["measured"]}, {"verified"})  # read, and the same values
        self.assertEqual([entry["value"] for entry in shown["measured"]],
                         [entry["value"] for entry in manual_event_view.view(self.folders, EVENT_ID, 2)["measured"]])
        history = manual_event_view.history_of(self.folders, EVENT_ID)
        self.assertEqual(history["versions"][2]["changes"], [])
        self.assertEqual((history["id"], history["latest"], [entry["version"] for entry in history["versions"]]),
                         (EVENT_ID, 3, [1, 2, 3]))
        line = self.line()
        self.assertEqual((line["line"], line["state"], line["since"], line["event"]["version"]),
                         (None, "closed", [], 3))

    def alerts(self) -> dict:
        """Every alert an update could raise (plan Task 10): the thread's line in My tracking with its marks, what came
        since and its update; the feed row's place and update; the event page's "Newer data is held" lines; and each
        version's changes as history_of gives them."""
        line = self.line()
        row = manual_event_view.summaries(self.folders)["events"][0]
        return {"line": line["line"], "marks": line["marks"], "since": line["since"], "update": line["update"],
                "row": (row["placed_at"], row["placed_basis"], row["update"]),
                "newer_held": manual_event_view.view(self.folders, EVENT_ID)["newer_held"],
                "history": manual_event_view.history_of(self.folders, EVENT_ID)["versions"]}

    def newer(self, kind: str, extend: tuple[str, ...], later: timedelta = LATER, cited: str | None = None) -> str:
        """A snapshot of ``kind`` written again from ``cited`` (default: the one the latest version cites), retrieved
        ``later`` after it, each series of ``extend`` with one observation more. Returns its id."""
        latest = manual_event_view.history_of(self.folders, EVENT_ID)["latest"]
        cited = cited or next(entry["snapshot"] for entry in self.record(latest)["measured"] if entry["kind"] == kind)
        return newer_snapshot(self.folders, kind, cited, later, extend)

    def test_a_later_day_of_an_uncited_price_alerts_nothing(self):
        self.world()
        self.note()  # an open thread on version 2, which cites diesel and gasoline
        quiet = self.alerts()
        self.assertEqual((quiet["line"], quiet["marks"], quiet["since"], quiet["newer_held"]), (None, [], [], []))
        wti = self.newer("price", (WTI,))  # WTI a day later, then Henry Hub too: the newest price snapshot each time
        self.assertEqual(self.alerts(), quiet)
        self.newer("price", (HENRY_HUB,), timedelta(days=1), cited=wti)
        self.assertEqual(self.alerts(), quiet)
        self.close()
        self.assertEqual(self.alerts(), quiet)
        self.newer("price", (DIESEL,), timedelta(days=4))  # the positive control: a series the version cites
        self.assertEqual(self.alerts(), {**quiet, "newer_held": [NEW_PRICES]})

    def test_a_later_week_of_an_uncited_weekly_series_alerts_nothing(self):
        self.world()
        self.note()
        quiet = self.alerts()
        self.newer("weekly", (CRUDE_INPUT,))  # crude oil input a week later; version 2 cites three other series
        self.assertEqual(self.alerts(), quiet)
        self.close()
        self.assertEqual(self.alerts(), quiet)
        self.newer("weekly", (manual_event_fakes.DISTILLATE,), timedelta(days=3))  # the positive control: a cited one
        self.assertEqual(self.alerts(), {**quiet, "newer_held": [
            "Newer data is held: new weekly figures through the week ending 13 Nov 2026, retrieved on 19 Nov 2026, "
            "since this version was pinned."]})

    def test_a_version_citing_only_diesel_alerts_nothing_for_brent_or_gasoline(self):
        self.world()
        self.next_version(3, lambda record: record.update(measured=[
            entry for entry in record["measured"] if entry["series"] != GASOLINE]))
        self.assertEqual([entry["series"] for entry in self.record(3)["measured"] if entry["kind"] == "price"], [DIESEL])
        self.assertEqual(manual_event_view.history_of(self.folders, EVENT_ID)["versions"][2]["changes"], [])
        self.note()  # an open thread on version 3, which cites one price, diesel
        quiet = self.alerts()
        self.assertEqual((quiet["line"], quiet["marks"], quiet["newer_held"]), (None, [], []))
        products = self.newer("price", (BRENT, GASOLINE))  # Brent and gasoline a day later, diesel as it was
        self.assertEqual(self.alerts(), quiet)
        self.close()
        self.assertEqual(self.alerts(), quiet)
        # The positive control: diesel a day later, Brent once more. The line gives diesel's day, never Brent's.
        self.newer("price", (DIESEL, BRENT), timedelta(days=1), cited=products)
        self.assertEqual(self.alerts(), {**quiet, "newer_held": [NEW_PRICES]})

    def test_a_member_repinned_with_the_same_quotes_lists_nothing(self):
        self.world()
        self.note()
        self.close()
        core = self.record(2)["members"][0]["ref"]
        sha = manual_event_fakes.repin_member(self.folders, core.removeprefix("inbox:"),
                                              excerpt=manual_event_fakes.CORE_EXCERPT.replace(": ", ":  "))
        self.next_version(3, lambda record: record["members"][0].update(content_sha256=sha))
        shown = manual_event_view.view(self.folders, EVENT_ID, 3)
        self.assertEqual((shown["members"][0]["state"], shown["members"][0]["version"]), ("verified", 2))
        self.assertEqual({entry["state"] for entry in shown["reported"]}, {"verified"})
        self.assertEqual(manual_event_view.history_of(self.folders, EVENT_ID)["versions"][2]["changes"], [])
        line = self.line()
        self.assertEqual((line["line"], line["state"], line["since"], line["event"]["version"]),
                         (None, "closed", [], 3))

    def test_a_closing_on_the_updated_version_lists_nothing(self):
        self.world(versions=1)
        self.note()
        commit_version(self.folders, 2)
        self.close()  # on version 2, which carries the update: the owner saw it before closing (R2)
        line = self.line()
        self.assertEqual((line["state"], line["line"], line["since"], line["update"], line["basis"]["version"]),
                         ("closed", None, [], None, 2))
        self.next_version(3, lambda record: record["reported"].append(  # a second significant version: a new source
            {"member": record["members"][0]["ref"], "quote": "distillate output was strong",
             "period": manual_event_fakes.PERIOD}))
        line = self.line()
        self.assertEqual((line["state"], line["line"]), ("closed", UPDATED))
        self.assertEqual([(entry["version"], entry["reason"]) for entry in line["since"]], [(3, "new_source")])
        self.assertEqual((line["update"]["reason"], line["update"]["on"]),
                         ("new_source", manual_event_fakes.SEEN.isoformat()))

    def test_an_open_thread_on_an_earlier_version_is_basis_changed(self):
        self.world(versions=1)
        self.note()
        self.assertEqual((self.line()["line"], self.line()["marks"]), (None, []))
        commit_version(self.folders, 2)
        line = self.line()
        self.assertEqual((line["state"], line["line"], line["marks"]),
                         ("open", BASIS_CHANGED, [UPDATED_MARK, EARLIER_MARK]))
        self.assertEqual((line["basis"]["version"], line["event"]["version"], line["update"]["reason"]),
                         (1, 2, "new_observation"))
        self.note()  # on version 2
        self.assertEqual((self.line()["line"], self.line()["marks"]), (None, []))
        self.next_version(3, lambda record: record["explanations"][0].update(
            text="Middle distillate output may reflect refiners favouring diesel yields"))  # wording only (R3)
        line = self.line()
        self.assertEqual((line["state"], line["line"], line["marks"], line["since"], line["update"]),
                         ("open", BASIS_CHANGED, [EARLIER_MARK], [], None))
        self.assertEqual((line["basis"]["version"], line["event"]["version"]), (2, 3))

    def test_an_update_that_stops_verifying_takes_its_line(self):
        self.world(versions=1)
        self.note()
        self.close()
        commit_version(self.folders, 2)
        self.assertEqual(self.line()["line"], UPDATED)
        aside = self.root / "aside"
        aside.mkdir()
        places = {"price": self.folders.fuels_snapshots, "weekly": self.folders.fuels_weekly}
        moved = sorted({(entry["kind"], entry["snapshot"]) for entry in self.record(2)["measured"]})
        for kind, snapshot in moved:  # version 2's snapshots moved out: its update cannot be verified (R4)
            shutil.move(places[kind] / f"{snapshot}.json", aside / f"{snapshot}.json")
        line = self.line()
        self.assertEqual((line["state"], line["line"], line["since"], line["update"], line["basis_verifies"]),
                         ("closed", None, [], None, True))
        for kind, snapshot in moved:  # moved back: the same update verifies again, and the line is back
            shutil.move(aside / f"{snapshot}.json", places[kind] / f"{snapshot}.json")
        line = self.line()
        self.assertEqual((line["state"], line["line"], line["update"]["reason"]),
                         ("closed", UPDATED, "new_observation"))

    def test_a_refused_event_keeps_its_thread_listed(self):
        self.world()
        first = self.note()
        path = self.folders.events / EVENT_ID / "v2.json"
        original = path.read_bytes()
        record = json.loads(original.decode("utf-8"))
        record["prepared_by"] = "Claude (AI-drafted, edited)"  # the SHA-256 its index records no longer matches
        edited = (json.dumps(record, indent=1) + "\n").encode("utf-8")

        def refused(state: str, problem: str) -> None:
            line = self.line()
            self.assertEqual((line["state"], line["event"], line["event_problem"], line["title"], line["path"]),
                             (state, None, problem, None, PATH))
            self.assertEqual((line["line"], line["marks"], line["since"], line["update"], line["basis_verifies"]),
                             (None, [], [], None, False))
            self.assertEqual(line["basis"], {"version": 2, "sha256": first["basis"]["event"]["sha256"]})
            read = event_follow_up(self.follow, EVENT_ID, NOW)
            self.assertEqual((read["event"], read["event_problem"]), (None, problem))
            self.assertEqual({record["on_latest"] for record in read["records"]}, {False})

        path.write_bytes(edited)
        refused("open", manual_event_view.summaries(self.folders)["refused"][0]["problem"])
        self.assertIn("does not match the SHA-256 its index records", self.line()["event_problem"])
        path.write_bytes(original)
        self.close()
        path.write_bytes(edited)
        refused("closed", manual_event_view.summaries(self.folders)["refused"][0]["problem"])
        closing = tracking_group(self.follow, NOW)["closings"][0]
        self.assertEqual((closing["title"], closing["path"], closing["named"]["version"]), (None, PATH, 2))
        shutil.rmtree(self.folders.events / EVENT_ID)  # the event's folder is gone: still listed, with the sentence
        refused("closed", manual_event_view.NO_EVENT)

    def test_an_inconsistent_ledger_is_one_sentence(self):
        self.world()
        self.note()
        path = self.follow.ledger / "000001.json"
        original = path.read_bytes()
        record = json.loads(original)
        record["text"] = "TEST VALUE: edited by hand."
        path.write_bytes(json.dumps(record).encode("utf-8"))
        _, ledger = follow_ups.ledger_of(self.follow.ledger, ledger=EVENTS)
        self.assertEqual(ledger["state"], "invalid")
        self.assertTrue(ledger["problem"].startswith("The saved event follow-ups"))
        self.assertEqual(tracking_group(self.follow, NOW), {"state": "unreadable", "problem": ledger["problem"],
                                                            "ledger": ledger, "threads": [], "closings": []})
        read = event_follow_up(self.follow, EVENT_ID, NOW)  # reported, never repaired; the event itself still reads
        self.assertEqual((read["ledger"], read["records"], read["thread"], read["event"]["version"]),
                         (ledger, [], None, 2))
        self.assertEqual(path.read_bytes(), json.dumps(record).encode("utf-8"))
        path.write_bytes(original)
        with mock.patch.object(manual_event_view, "history_of", side_effect=RuntimeError("SECRET-PATH")):
            group = tracking_group(self.follow, NOW)  # anything else: one sentence naming the class, never raised
        sentence = NOT_READ.format(error="RuntimeError")
        self.assertEqual(group, {"state": "unreadable", "problem": sentence,
                                 "ledger": {"state": "invalid", "problem": sentence, "latest": None},
                                 "threads": [], "closings": []})
        self.assertNotIn("SECRET", json.dumps(group))

    def test_an_unreadable_events_folder_keeps_every_thread_listed(self):
        self.world()
        self.note()
        sentence = NOT_READABLE.format(error="PermissionError")
        with mock.patch.object(manual_events, "load_events", side_effect=PermissionError("SECRET-PATH")):
            group = tracking_group(self.follow, NOW)
        self.assertEqual([(line["state"], line["event"], line["event_problem"]) for line in group["threads"]],
                         [("open", None, sentence)])
        self.close()
        with mock.patch.object(manual_events, "load_events", side_effect=PermissionError("SECRET-PATH")):
            group = tracking_group(self.follow, NOW)
            read = event_follow_up(self.follow, EVENT_ID, NOW)
        self.assertEqual((group["state"], group["problem"], group["ledger"]["state"]), ("ready", None, "valid"))
        self.assertEqual(len(group["closings"]), 1)
        self.assertEqual((group["closings"][0]["title"], group["closings"][0]["path"]), (None, PATH))
        self.assertEqual((read["event"], read["event_problem"], read["ledger"]["state"]), (None, sentence, "valid"))
        self.assertEqual(len(read["records"]), 2)  # the note and its closing
        self.assertEqual(read["thread"]["state"], "closed")
        self.assertEqual((read["thread"]["event"], read["thread"]["event_problem"]), (None, sentence))
        self.assertNotIn("SECRET", json.dumps([group, read]))

    def test_a_rewritten_named_version_lists_nothing(self):
        self.world(versions=1)
        self.note()
        self.close()
        commit_version(self.folders, 2)
        self.assertEqual(self.line()["line"], UPDATED)
        bound = self.sha_of(1)
        record = self.record(1)
        record["title"] = "U.S. refineries: run rates stay high as output shifts to distillates"
        self.write(1, record)  # rewritten under the closing, its index entry with it: the event still loads (R11)
        self.assertNotEqual(self.sha_of(1), bound)
        history = manual_event_view.history_of(self.folders, EVENT_ID)
        self.assertEqual([change["reason"] for change in history["versions"][1]["changes"]], ["new_observation"])
        line = self.line()
        self.assertEqual((line["state"], line["basis"], line["basis_verifies"]),
                         ("closed", {"version": 1, "sha256": bound}, False))
        self.assertEqual((line["line"], line["since"], line["update"], line["marks"]), (None, [], None, []))
        self.assertEqual({record["on_latest"] for record in event_follow_up(self.follow, EVENT_ID, NOW)["records"]},
                         {False})
        self.world(versions=1)  # an open thread on a version rewritten since: Basis changed, with the sentence
        self.note()
        record = self.record(1)
        record["title"] = "U.S. refineries: run rates stay high as output shifts to distillates"
        self.write(1, record)
        line = self.line()
        self.assertEqual((line["state"], line["line"], line["basis_verifies"], line["since"]),
                         ("open", BASIS_CHANGED, False, []))
        self.assertEqual(line["marks"], [NOT_AS_SAVED.format(version=1)])
        self.assertEqual(line["marks"], ["Version 1 is not as it was when your record named it"])
        commit_version(self.folders, 2)
        self.assertEqual(self.line()["marks"], [EARLIER_MARK, "Version 1 is not as it was when your record named it"])

    def test_no_folders_list_nothing_and_an_unknown_event_reads_none(self):
        self.assertEqual(tracking_group(None, NOW), {
            "state": "ready", "problem": None, "ledger": {"state": "valid", "problem": None, "latest": None},
            "threads": [], "closings": []})
        self.world()
        self.assertIsNone(event_follow_up(self.follow, "no-such-event", NOW))
        read = event_follow_up(self.follow, EVENT_ID, NOW)  # a known event that no record names yet
        self.assertEqual((read["records"], read["thread"], read["event"]["version"], read["ledger"]["latest"]),
                         ([], None, 2, None))
        self.assertEqual(tracking_group(self.follow, NOW)["threads"], [])

    def test_reads_write_nothing(self):
        self.world(versions=1)
        self.note()
        self.close()
        commit_version(self.folders, 2)
        before = tree(self.root)
        with mock.patch("socket.socket", side_effect=AssertionError("a read opened a socket")):
            read = event_follow_up(self.follow, EVENT_ID, NOW)
            group = tracking_group(self.follow, NOW)
            history = manual_event_view.history_of(self.folders, EVENT_ID)
        self.assertEqual(before, tree(self.root))
        self.assertEqual((read["provider_called"], read["thread"]["line"], group["threads"][0]["line"]),
                         (False, UPDATED, UPDATED))
        self.assertEqual([entry["sha256"] for entry in history["versions"]], [self.sha_of(1), self.sha_of(2)])
        source = inspect.getsource(event_follow_view)
        for name in ("httpx", "fuels_eia", "fuels_weekly_eia", "socket"):
            with self.subTest(name=name):
                self.assertNotIn(name, source)


if __name__ == "__main__":
    unittest.main()
