"""Guards that hold the copper chains and the follow-ups ledger as they are while the general chains are added: the
copper view reply equals its golden copy, a follow-ups ledger of today reads as before, and no chain module writes
the follow-ups folder. They pass on today's code by design. The golden copy is written only with WRITE_GOLDEN=1."""
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import event_chain_fakes as fakes  # noqa: E402
from second_order import event_chain_evidence as evidence, event_chain_view, follow_ups  # noqa: E402

GOLDEN = HERE / "fixtures" / "event-chains-view-golden.json"
SOURCES = HERE.parent / "second_order"
FOLLOW_UP_WRITES = re.compile(r"FOLLOW_UPS_DIR|follow_ups\.(?:save_\w+|_write)\b|research-notes[/\\]follow-ups"
                              r"|write_exclusively\([^\n]*follow")
ITEM = "guard-feed:" + "0123456789abcdef0123"
SHA = "a" * 64


def canonical(value) -> str:
    """The text a golden copy holds: LF endings, sorted keys, indent 1, a trailing newline."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=1) + "\n"


def basis() -> dict:
    return {"item_id": ITEM, "source": "guard-feed", "content_sha256": SHA, "version": 1, "versions": 1,
            "location": "current", "title": "Simulated: a guard entry", "link": "https://example.invalid/guard",
            "feed_timestamp_raw": None}


def sealed(record: dict) -> dict:
    return dict(record, note_id=follow_ups.note_id(record))


class CopperChainsUnchanged(unittest.TestCase):
    def test_the_copper_view_reply_equals_its_golden_copy(self):
        with tempfile.TemporaryDirectory() as root:
            folders = fakes.write_world(Path(root))
            pinned = evidence.pin(fakes.world_chain(None), folders)
            fakes.write_chain(folders.theses, fakes.WORLD_CHAIN, [fakes.world_chain(pinned)], ["2026-11-09"])
            shown = event_chain_view.view(folders)
        text = canonical(shown)
        if os.environ.get("WRITE_GOLDEN") == "1":
            GOLDEN.write_bytes(text.encode("utf-8"))
        self.assertTrue(GOLDEN.is_file(), "the golden copy is missing; write it once with WRITE_GOLDEN=1")
        self.assertEqual(text, GOLDEN.read_bytes().decode("utf-8"))
        self.assertEqual(shown["view_version"], "event-chains-view-0.1")
        self.assertEqual([chain["id"] for chain in shown["chains"]], [fakes.WORLD_CHAIN])


class FollowUpsUnchanged(unittest.TestCase):
    def test_a_follow_up_ledger_of_today_reads_as_before(self):
        common = {"record_version": "follow-up-0.1", "about": {"kind": "event", "id": ITEM},
                  "account": {"user_id": "u1", "username": "owner"}}
        note = sealed(dict(common, record_kind="event_note", sequence=1, parent_note_id=None, follows=None,
                           text="TEST VALUE, not the owner's view: a note", question=None, expectation=None,
                           check_by="2026-12-01", basis={"event": basis()}, saved_at="2026-11-10T09:00:00+00:00"))
        closing = sealed(dict(common, record_kind="closing", sequence=2, parent_note_id=note["note_id"],
                              closes={"ledger": "follow-ups", "note_id": note["note_id"]},
                              text="TEST VALUE, not the owner's view: closed", saved_at="2026-11-11T09:00:00+00:00"))
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / "follow-ups"
            folder.mkdir()
            for record in (note, closing):
                (folder / f"{record['sequence']:06d}.json").write_bytes(
                    (json.dumps(record, sort_keys=True, indent=1) + "\n").encode("utf-8"))
            read = follow_ups.history(folder)
        self.assertEqual(read, [note, closing])
        self.assertEqual({item["record_version"] for item in read}, {"follow-up-0.1"})
        self.assertEqual(set(read[0]), follow_ups.RECORD_FIELDS["event_note"])
        self.assertEqual(set(read[1]), follow_ups.RECORD_FIELDS["closing"])
        self.assertEqual((read[0]["sequence"], read[0]["parent_note_id"], read[0]["follows"]), (1, None, None))
        self.assertEqual((read[1]["sequence"], read[1]["parent_note_id"]), (2, note["note_id"]))
        self.assertEqual(read[1]["closes"], {"ledger": "follow-ups", "note_id": note["note_id"]})
        self.assertEqual(follow_ups.VIEW_VERSION, "follow-up-view-0.2")

    def test_no_chain_module_writes_the_follow_ups_folder(self):
        for path in sorted(SOURCES.glob("chain_*.py")):
            found = FOLLOW_UP_WRITES.findall(path.read_text(encoding="utf-8"))
            self.assertEqual(found, [], f"{path.name} reaches the follow-ups ledger")


if __name__ == "__main__":
    unittest.main()
