"""Event Inbox writes that fail: an entry version is shown, and a follow-up can be bound to it, only once the source's
archive holds it; a file replaced while a reader holds it open (a sharing violation on Windows) is retried briefly; an
archive the system cannot read during a refresh stops that refresh like one it cannot write.

SYNTHETIC feeds through an injected MockTransport (test_event_inbox.Network), in temporary folders; every text of the
owner's is a marked test value. The failing replace is injected either where every inbox writer calls it (os.replace,
so the owner's reproduction runs unchanged against the code before the fix) or through the retry helper's own replace
and sleep (inbox_archive.replace_retrying); a failing read is a Path method that refuses the archive's path only. The
Windows test holds the archive open for real.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import partial
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from second_order import event_inbox, event_links, follow_ups, inbox_archive
from second_order.event_chain_records import RecordRefused

from market_fakes import Clock, inbox_feeds
from test_event_inbox import CONTACT, EIA, Network, eia_item, eia_rss

KEY = "eia-todayinenergy"
SOURCE = event_inbox.SOURCES[KEY]
NOW = datetime(2026, 11, 11, 15, 0, tzinfo=timezone.utc)
TODAY = "2026-11-11"
ACCOUNT = {"user_id": "u1", "username": "owner"}
EXCERPT = "Synthetic: refinery margins widened across the coastal region during the week"
V1 = "Synthetic refinery margins article"
V2 = "Synthetic refinery margins article, revised"
V3 = "Synthetic refinery margins article, revised again"
NOTE = "TEST VALUE, not the owner's view: a note on the revised entry."
UNWRITTEN = ("The publisher answered, but the local archive could not be written ({}), so nothing was changed: the "
             "entries shown are from the last successful refresh. Refresh again.")
UNREAD = ("The publisher answered, but the local archive could not be read ({}), so nothing was changed: the entries "
          "shown are from the last successful refresh. Refresh again.")
UNWRITTEN_NOTHING_HELD = ("The publisher answered, but the local archive could not be written ({}), so nothing was "
                          "changed: nothing is held for this source yet. Refresh again.")
UNREAD_NOTHING_HELD = ("The publisher answered, but the local archive could not be read ({}), so nothing was changed: "
                       "nothing is held for this source yet. Refresh again.")
REAL_REPLACE = os.replace


def feeds(title: str) -> dict:
    """SYNTHETIC feeds: one energy entry with this title; the other sources list nothing."""
    answers = inbox_feeds()
    answers[EIA] = [(200, eia_rss([eia_item(1, title, description=EXCERPT)]))]
    return answers


def sha_of(title: str) -> str:
    """The content SHA-256 of the energy entry with this title, from the parser alone (nothing is read or stored)."""
    [item] = event_inbox.parse_feed(eia_rss([eia_item(1, title, description=EXCERPT)]), SOURCE)["items"]
    return inbox_archive.content_sha256(item)


class WriteFailures(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.inbox, self.folder = root / "event-inbox", root / "follow-ups"
        self.archive_file = inbox_archive.archive_path(self.inbox, KEY)
        self.record_file = event_inbox._record_path(self.inbox, KEY)
        self.clock = Clock(NOW)
        self.planned: dict[Path, tuple[type[OSError], int | None]] = {}
        self.attempts: list[Path] = []
        self.waits: list[float] = []

    # ------------------------------------------------------------------ helpers

    def refresh(self, title: str) -> dict:
        """One explicit refresh of the five sources an hour later; the energy source's outcome."""
        self.clock.advance(hours=1)
        result = event_inbox.refresh(self.inbox, Network(feeds(title)).fetcher(CONTACT), self.clock)
        return next(row for row in result["refreshed"] if row["source"] == KEY)

    def refresh_one(self, title: str) -> dict:
        """One explicit refresh of the energy source alone an hour later (event_inbox.refresh_source): its outcome."""
        self.clock.advance(hours=1)
        return event_inbox.refresh_source(SOURCE, Network(feeds(title)).fetcher(CONTACT), self.inbox, self.clock)

    def plan(self, target: Path, error: type[OSError], times: int | None) -> None:
        """The next ``times`` replaces onto ``target`` raise ``error``; every one of them when ``times`` is None."""
        self.planned[target] = (error, times)

    def replace(self, source, target) -> None:
        """os.replace, unless an error is planned for this target; every attempt is counted."""
        target = Path(target)
        self.attempts.append(target)
        error, times = self.planned.get(target, (None, 0))
        if error is not None and (times is None or times > 0):
            self.planned[target] = (error, None if times is None else times - 1)
            raise error("SYNTHETIC: the file could not be replaced")
        REAL_REPLACE(source, target)

    @contextmanager
    def through_os_replace(self):
        """os.replace, where every inbox writer calls it, is this test's replace; time.sleep only records its waits."""
        with patch("os.replace", self.replace), patch("time.sleep", self.waits.append):
            yield

    @contextmanager
    def through_helper(self, replace=None, sleep=None):
        """The retry helper with this test's replace and a sleep that records its waits, or the ones a test passes."""
        helper = inbox_archive.replace_retrying
        with patch.object(inbox_archive, "replace_retrying",
                          partial(helper, replace=replace or self.replace, sleep=sleep or self.waits.append)):
            yield

    @contextmanager
    def refusing(self, method: str, target: Path):
        """Path.<method> raises PermissionError for ``target`` (the system refuses to open it) and works for any other
        path: an archive that cannot be read, as distinct from one that reads but does not verify."""
        real = getattr(Path, method)

        def refused(path, *args, **kwargs):
            if path == target:
                raise PermissionError("SYNTHETIC: the file could not be opened")
            return real(path, *args, **kwargs)

        with patch.object(Path, method, refused):
            yield

    def record(self) -> dict:
        state, record, _ = event_inbox.read_record(self.inbox, KEY)
        self.assertEqual(state, "ok")
        return record

    def shown(self) -> dict:
        return next(item for item in event_inbox.inbox_view(self.inbox)["items"] if item["source"] == KEY)

    def archived(self) -> list[str]:
        """The titles of the entry's archived versions, oldest first."""
        state, archive, _ = inbox_archive.read_archive(self.inbox, KEY, SOURCE.feed_url,
                                                       lambda link: event_inbox.is_official(link, SOURCE))
        self.assertEqual(state, "ok")
        [entry] = archive["entries"]
        return [version["title"] for version in entry["versions"]]

    def note(self, item_id: str, content_sha256: str) -> dict:
        past = follow_ups.history(self.folder)
        payload = follow_ups.parse_note(json.dumps({
            "parent_note_id": past[-1]["note_id"] if past else None, "follows": None, "text": NOTE,
            "origin": {"item_id": item_id, "content_sha256": content_sha256}, "question": None, "expectation": None,
            "check_by": None}).encode("utf-8"))
        return follow_ups.save_event_note(self.folder, self.inbox, item_id, payload, ACCOUNT, self.clock)

    # ------------------------------------------------------------------ tests

    def test_the_owners_reproduction_no_longer_loses_a_bindable_version(self):
        first = self.refresh(V1)  # Refresh 1 keeps v1.
        self.assertEqual(first["outcome"], "ok")
        held, raw = self.shown(), sorted((self.inbox / "raw" / KEY).iterdir())
        item_id = held["id"]
        self.plan(self.archive_file, PermissionError, None)
        with self.through_os_replace():  # Refresh 2: every replace of the archive fails.
            second = self.refresh(V2)
        self.assertEqual((second["outcome"], second["detail"]), ("failed", UNWRITTEN.format("PermissionError")))
        self.assertEqual(self.attempts.count(self.archive_file), inbox_archive.REPLACE_ATTEMPTS)
        self.assertEqual(self.waits, list(inbox_archive.REPLACE_WAITS))
        found = second["acquisition"]  # Recorded as a response that was not accepted: no entries, nothing kept raw.
        self.assertEqual((found["outcome"], found["detail"], found["parser_version"], found["counts"],
                          found["body"]["kept"]), ("refused", UNWRITTEN.format("PermissionError"), None, None, None))
        self.assertEqual(sorted((self.inbox / "raw" / KEY).iterdir()), raw)
        _, record, _ = event_inbox.read_record(self.inbox, KEY)
        self.assertEqual({key: record["last_attempt"][key] for key in ("outcome", "http_status", "detail")},
                         {"outcome": "failed", "http_status": 200, "detail": UNWRITTEN.format("PermissionError")})
        self.assertEqual(record["last_success"]["retrieved_at"], held["retrieved_at"])
        source = next(row for row in event_inbox.inbox_view(self.inbox)["sources"] if row["key"] == KEY)
        self.assertEqual(source["state"], "failed")
        still = self.shown()  # The record still shows v1, from refresh 1, marked as from an earlier refresh.
        self.assertEqual(({**still, "stale": False}, still["stale"]), (held, True))
        self.assertEqual((held["content_sha256"], self.archived()), (sha_of(V1), [V1]))
        with self.assertRaises(RecordRefused) as refused:  # v2 is not held, so nothing can be bound to it.
            self.note(item_id, sha_of(V2))
        self.assertEqual((refused.exception.status, refused.exception.message), (409, follow_ups.CHANGED))
        self.assertFalse(self.folder.exists())

        third = self.refresh(V2)  # Refresh 3 serves v2 again.
        self.assertEqual((third["outcome"], self.archived(), self.shown()["title"]), ("ok", [V1, V2], V2))
        saved = self.note(item_id, sha_of(V2))
        self.assertEqual({key: saved["basis"]["event"][key] for key in ("location", "version", "versions")},
                         {"location": "current", "version": 2, "versions": 2})

        fourth = self.refresh(V3)  # Refresh 4 serves v3.
        self.assertEqual((fourth["outcome"], self.archived(), self.shown()["title"]), ("ok", [V1, V2, V3], V3))
        view = follow_ups.entry_view(self.folder, self.inbox, item_id, TODAY)
        [listed] = view["records"]
        self.assertEqual((listed["note_id"], listed["saved_on"], listed["basis_held"], listed["on_latest"]),
                         (saved["note_id"], {"version": 2, "versions": 2}, True, False))
        self.assertEqual((view["current"]["version"], view["current"]["versions"]), (3, 3))
        bound = event_links.check_origin({"item_id": item_id, "content_sha256": sha_of(V2)}, self.inbox)
        self.assertEqual((bound["location"], bound["version"], bound["versions"]), ("archived", 2, 3))

    def test_a_transient_sharing_violation_is_retried_and_the_version_is_archived(self):
        self.refresh(V1)
        self.plan(self.archive_file, PermissionError, 2)
        with self.through_helper():
            second = self.refresh(V2)
        self.assertEqual((second["outcome"], second["detail"]), ("ok", None))
        self.assertEqual((self.archived(), self.shown()["title"]), ([V1, V2], V2))
        self.assertEqual(self.attempts.count(self.archive_file), 3)
        self.assertEqual(self.waits, list(inbox_archive.REPLACE_WAITS[:2]))
        self.assertLess(sum(inbox_archive.REPLACE_WAITS), 1)
        self.assertEqual(inbox_archive.REPLACE_ATTEMPTS, len(inbox_archive.REPLACE_WAITS) + 1)

    def test_the_record_write_retries_a_sharing_violation_the_same_way(self):
        self.refresh(V1)
        self.plan(self.record_file, PermissionError, 1)
        with self.through_helper():
            second = self.refresh(V2)
        self.assertEqual((second["outcome"], second["detail"]), ("ok", None))
        self.assertEqual((self.archived(), self.shown()["title"]), ([V1, V2], V2))
        self.assertEqual(self.attempts.count(self.record_file), 2)
        self.assertEqual(self.waits, [inbox_archive.REPLACE_WAITS[0]])

    def test_another_os_error_is_not_retried(self):
        self.refresh(V1)
        self.plan(self.archive_file, OSError, None)
        with self.through_helper():
            second = self.refresh(V2)
        self.assertEqual((second["outcome"], second["detail"]), ("failed", UNWRITTEN.format("OSError")))
        self.assertEqual((self.attempts.count(self.archive_file), self.waits), (1, []))
        self.assertEqual((self.archived(), self.shown()["title"]), ([V1], V1))

    def test_an_archive_that_cannot_be_read_during_a_refresh_changes_nothing(self):
        self.refresh(V1)
        held = self.shown()
        for method in ("read_bytes", "exists"):  # Opening or reading the file fails; its content is never judged.
            with self.subTest(method=method):
                with self.refusing(method, self.archive_file):
                    second = self.refresh_one(V2)
                self.assertEqual((second["outcome"], second["detail"]), ("failed", UNREAD.format("PermissionError")))
                self.assertEqual((second["acquisition"]["outcome"], second["acquisition"]["counts"],
                                  second["acquisition"]["body"]["kept"]), ("refused", None, None))
                record = self.record()
                self.assertEqual((record["last_attempt"]["outcome"], record["last_attempt"]["http_status"],
                                  record["last_attempt"]["detail"], record["last_success"]["retrieved_at"]),
                                 ("failed", 200, UNREAD.format("PermissionError"), held["retrieved_at"]))
                self.assertEqual(({**self.shown(), "stale": False}, self.archived()), (held, [V1]))
        with self.assertRaises(RecordRefused) as refused:  # v2 was never shown, so nothing can be bound to it.
            self.note(held["id"], sha_of(V2))
        self.assertEqual((refused.exception.status, refused.exception.message), (409, follow_ups.CHANGED))
        third = self.refresh(V2)  # The next good refresh archives v2 before showing it.
        self.assertEqual((third["outcome"], self.archived(), self.shown()["title"]), ("ok", [V1, V2], V2))

    def test_a_source_with_nothing_held_says_so_when_its_archive_cannot_be_read_or_written(self):
        self.plan(self.archive_file, PermissionError, None)
        with self.through_helper():  # The first refresh ever: there is no archive yet, and its write fails.
            first = self.refresh_one(V1)
        self.assertEqual((first["outcome"], first["detail"]),
                         ("failed", UNWRITTEN_NOTHING_HELD.format("PermissionError")))
        with self.refusing("exists", self.archive_file):  # Whether an archive exists cannot even be found out.
            second = self.refresh_one(V1)
        self.assertEqual((second["outcome"], second["detail"]),
                         ("failed", UNREAD_NOTHING_HELD.format("PermissionError")))
        self.assertEqual((self.record()["last_success"], self.archive_file.exists()), (None, False))
        third = self.refresh_one(V1)
        self.assertEqual((third["outcome"], self.archived(), self.shown()["title"]), ("ok", [V1], V1))

    def test_a_record_write_that_fails_after_the_archive_leaves_the_archive_ahead(self):
        self.refresh(V1)
        held = self.shown()
        self.plan(self.record_file, PermissionError, None)
        with self.through_helper(), self.assertRaises(PermissionError):  # The refresh stops at this source's record.
            self.refresh(V2)
        self.assertEqual(self.attempts.count(self.record_file), inbox_archive.REPLACE_ATTEMPTS)
        self.assertEqual(self.waits, list(inbox_archive.REPLACE_WAITS))
        self.assertEqual(self.archived(), [V1, V2])  # Ahead: v2 was retrieved and archived, but never shown.
        self.assertEqual((self.record()["last_success"]["retrieved_at"], self.shown()), (held["retrieved_at"], held))
        third = self.refresh(V2)  # The next good refresh brings the record level with the archive.
        self.assertEqual((third["outcome"], self.archived(), self.shown()["title"]), ("ok", [V1, V2], V2))
        _, archive, _ = inbox_archive.read_archive(self.inbox, KEY, SOURCE.feed_url, lambda link: True)
        self.assertEqual(archive["entries"][0]["versions"][-1]["content_sha256"], self.shown()["content_sha256"])

    @unittest.skipUnless(sys.platform == "win32", "only Windows refuses to replace a file another handle holds open")
    def test_a_reader_holding_the_archive_open_during_a_refresh_on_windows(self):
        self.refresh(V1)
        opened, release, closed = threading.Event(), threading.Event(), threading.Event()

        def reader() -> None:  # As a page read holds the archive open while it reads it.
            with open(self.archive_file, "rb"):
                opened.set()
                release.wait(10)
            closed.set()

        thread = threading.Thread(target=reader, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 10)
        self.addCleanup(release.set)
        self.assertTrue(opened.wait(10))
        refused = []

        def replace(source, target) -> None:
            """The real os.replace; its first refusal lets the reader close the file before the helper tries again."""
            try:
                REAL_REPLACE(source, target)
            except PermissionError:
                refused.append(Path(target))
                release.set()
                closed.wait(10)
                raise

        with self.through_helper(replace, time.sleep):
            second = self.refresh(V2)
        self.assertEqual((second["outcome"], second["detail"]), ("ok", None))
        self.assertEqual(self.archived(), [V1, V2])
        self.assertIn(self.archive_file, refused)  # The reader really held the file during the replace.


if __name__ == "__main__":
    unittest.main()
