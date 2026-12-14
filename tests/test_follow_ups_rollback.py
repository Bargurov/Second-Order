"""The ledger as an argument of follow_ups, the follow-up ledger read by the commit this branch forks from, and the
round ledger saved beside it leaving it untouched. Records are saved from SYNTHETIC Inbox feeds and a SYNTHETIC trial
file into temporary folders; every text of the owner's here is a marked test value."""
from datetime import datetime, timezone
import inspect
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

from second_order import event_inbox, follow_ups, fuels_round_notes

import round_world
from market_fakes import Clock, fill_inbox, item_id
from test_follow_ups import ACCOUNT, CLOSING, NOTE, QUESTION, TITLE, feeds

BASE = "b0bba5e529f7a02224ced0f9bd240ff8fca6d2d1"  # the main fuels/weekly-expectation-trial was rebased onto
ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 11, 11, 15, 0, tzinfo=timezone.utc)
RUNNER = """
import json, sys
from pathlib import Path
from second_order import follow_ups
records, ledger = follow_ups.ledger_of(Path(sys.argv[1]))
print(json.dumps({"state": ledger["state"], "ids": [r["note_id"] for r in records],
                  "threads": follow_ups.threads(records, [], sys.argv[2])}))
"""


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True)


def follow_up_folder(root: Path) -> Path:
    """SYNTHETIC follow-ups: two event notes about one entry and a closing of the second, saved with the current code."""
    folder, inbox, clock = root / "follow-ups", root / "event-inbox", Clock(NOW)
    ident = item_id(fill_inbox(inbox, feeds(), clock), TITLE)
    about = {"kind": "event", "id": ident}

    def latest():
        past = follow_ups.history(folder)
        return past[-1]["note_id"] if past else None

    def note(text: str, **changes):
        shown = next(item for item in event_inbox.inbox_view(inbox)["items"] if item["id"] == ident)
        fields = {"parent_note_id": latest(), "origin": {"item_id": ident, "content_sha256": shown["content_sha256"]},
                  "follows": None, "text": text, "question": None, "expectation": None, "check_by": None, **changes}
        payload = follow_ups.parse_note(json.dumps(fields).encode("utf-8"))
        return follow_ups.save_event_note(folder, inbox, ident, payload, ACCOUNT, clock)

    first = note(NOTE)
    second = note(NOTE + " Again.", follows=first["note_id"], question=QUESTION, check_by="2026-11-20")
    payload = follow_ups.parse_closing(json.dumps({
        "parent_note_id": latest(), "about": about, "closes": second["note_id"], "text": CLOSING}).encode("utf-8"))
    follow_ups.save_closing(folder, [], payload, ACCOUNT, clock, follow_ups.entry_quotes(inbox, ident))
    return folder


def read_with_base(folder: Path, today: str, base: str = BASE) -> dict:
    """What ``base``'s (default BASE) follow_ups reads of the folder: {"state", "ids", "threads"}. The commit's
    second_order/ and content/ are exported with git archive into a temporary folder and run there in a subprocess."""
    with tempfile.TemporaryDirectory() as tmp:
        export = Path(tmp) / "base"
        export.mkdir()
        archived = git("archive", "--format=tar", base, "second_order", "content")
        if archived.returncode:
            raise RuntimeError(archived.stderr.decode("utf-8", "replace"))
        with tarfile.open(fileobj=io.BytesIO(archived.stdout)) as tar:
            tar.extractall(export, filter="data")
        done = subprocess.run([sys.executable, "-c", RUNNER, str(folder), today], cwd=export, capture_output=True,
                              env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        if done.returncode:
            raise RuntimeError(done.stderr.decode("utf-8", "replace"))
        return json.loads(done.stdout)


class LedgerArgument(unittest.TestCase):
    def test_follow_ups_is_the_default(self):
        self.assertEqual(follow_ups.FOLLOW_UPS,
                         follow_ups.Ledger("follow-ups", "follow-up-0.1", "event_note", follow_ups.shaped, "follow-ups"))
        for name in ("history", "_write", "save_closing", "threads", "closings", "ledger_of"):
            self.assertIs(inspect.signature(getattr(follow_ups, name)).parameters["ledger"].default,
                          follow_ups.FOLLOW_UPS)

    def test_another_ledger_refuses_follow_up_records(self):
        other = follow_ups.Ledger("rounds", "release-note-0.1", "release_note", lambda record: True, "round notes")
        with tempfile.TemporaryDirectory() as tmp:
            folder = follow_up_folder(Path(tmp))
            records, state = follow_ups.ledger_of(folder, ledger=other)
            self.assertEqual((records, state["state"]), ([], "invalid"))
            self.assertIn("The saved round notes are inconsistent", state["problem"])
            self.assertNotIn("follow-ups", state["problem"])
            self.assertEqual(follow_ups.ledger_of(folder)[1]["state"], "valid")


class PreviousVersion(unittest.TestCase):
    def test_base_is_the_branch_base_and_predates_the_trial(self):
        if git("cat-file", "-e", f"{BASE}^{{commit}}").returncode:
            self.skipTest("the base commit is not in this checkout's history (an archive or a shallow clone), "
                          "so the previous version cannot be read")
        self.assertEqual(git("merge-base", "--is-ancestor", BASE, "HEAD").returncode, 0)
        self.assertNotIn(b"class Ledger", git("show", f"{BASE}:second_order/follow_ups.py").stdout)

    def test_previous_version_reads_the_follow_ups(self):
        if git("cat-file", "-e", f"{BASE}^{{commit}}").returncode:
            self.skipTest("the base commit is not in this checkout's history (an archive or a shallow clone), "
                          "so the previous version cannot be read")
        today = "2026-11-12"
        with tempfile.TemporaryDirectory() as tmp:
            folder = follow_up_folder(Path(tmp))
            records, ledger = follow_ups.ledger_of(folder)
            expected = {"state": ledger["state"], "ids": [r["note_id"] for r in records],
                        "threads": follow_ups.threads(records, [], today)}
            self.assertEqual(len(records), 3)
            self.assertEqual(read_with_base(folder, today), json.loads(json.dumps(expected)))
        self.assertEqual(expected["state"], "valid")


def files(folder: Path) -> dict[str, bytes | None]:
    """Every path under the folder, with a file's bytes (None for a folder)."""
    return {path.relative_to(folder).as_posix(): path.read_bytes() if path.is_file() else None
            for path in folder.rglob("*")}


class RoundLedgerBeside(unittest.TestCase):
    def test_round_saves_leave_the_follow_ups_identical_and_readable(self):
        today = "2026-11-12"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = follow_up_folder(root)
            before = files(folder)
            records, ledger = follow_ups.ledger_of(folder)
            expected = {"state": ledger["state"], "ids": [r["note_id"] for r in records],
                        "threads": follow_ups.threads(records, [], today)}
            trial = round_world.write_trial(root / "expectation-trial.json")
            rounds, weekly = root / "release-rounds", root / "weekly"  # beside follow-ups, as in data/research-notes
            clock = round_world.Clock(datetime(2026, 11, 3, 21, 12, tzinfo=timezone.utc))

            def latest():
                past = follow_ups.history(rounds, ledger=fuels_round_notes.ROUNDS)
                return past[-1]["note_id"] if past else None

            def note(**fields):
                body = json.dumps(round_world.note(
                    parent_note_id=latest(), evidence_sha256=round_world.evidence_of(weekly)["sha256"],
                    **fields)).encode("utf-8")
                return fuels_round_notes.save_note(rounds, trial, weekly, round_world.ROUND_1,
                                                   fuels_round_notes.parse_note(body), round_world.ACCOUNT, clock)

            expectation = note(expectation=round_world.EXPECTATION)
            second = note(follows=expectation["note_id"])
            body = json.dumps(round_world.closing(parent_note_id=latest(), closes=second["note_id"])).encode("utf-8")
            fuels_round_notes.save_closing(rounds, round_world.ROUND_1, fuels_round_notes.parse_closing(body),
                                           round_world.ACCOUNT, clock, {"words": [], "against": None})
            note()  # opens the round again
            saved = follow_ups.history(rounds, ledger=fuels_round_notes.ROUNDS)
            self.assertEqual([r["record_kind"] for r in saved], ["release_note", "release_note", "closing",
                                                                 "release_note"])

            self.assertEqual(files(folder), before)
            again, state = follow_ups.ledger_of(folder)
            self.assertEqual((again, state), (records, ledger))
            self.assertEqual(follow_ups.threads(again, [], today), expected["threads"])
            self.assertEqual(follow_ups.closings(again, []), follow_ups.closings(records, []))
            self.assertEqual(state["state"], "valid")
            if git("cat-file", "-e", f"{BASE}^{{commit}}").returncode:
                self.skipTest("the base commit is not in this checkout's history (an archive or a shallow clone), "
                              "so the previous version cannot be read")
            self.assertEqual(read_with_base(folder, today), json.loads(json.dumps(expected)))


if __name__ == "__main__":
    unittest.main()
