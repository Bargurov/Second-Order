"""The Desk at desk-view-0.5 on the SYNTHETIC chain world (chain_fakes.write_world): a general chain is listed in the
chains group, a followed entry's thread carries the chain's lines and link (and the chain gets no second row), a
same-data refresh adds no line, new prices add theirs, the entry carries the chain mark, the Analyses row has a member
per chain, a general chain whose evidence changed is a member of that state (apart from Cannot be verified and Newer
data is held), as a copper chain's is (test_desk_copper_chains) while a comparison's keeps its mapping, a refused chain
leaves the Desk rendering, and every 0.2 archive field stays. Every owner text here is a marked test value, never a
view of the owner's."""
from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import chain_fakes  # noqa: E402
import fuels_fakes  # noqa: E402
import test_follow_ups as ledger  # noqa: E402
from market_fakes import Clock, fill_inbox  # noqa: E402
from second_order import (desk_collect, desk_view, event_chain_evidence, event_inbox, follow_ups,  # noqa: E402
                          inbox_archive)
from test_chain_conditions import DRIVERS, NEW_CHANGES_WHEN, REWORDED_FLIP, TRANSMISSION  # noqa: E402
from test_chain_pin import LATER_EXCERPT  # noqa: E402
from test_chain_view import BEHIND, CHAIN, EARLY, ITEM, LATER, PATH, World  # noqa: E402
from test_desk_view import write_pilot, write_rules  # noqa: E402

NOW = datetime(2026, 10, 30, 15, 0, tzinfo=timezone.utc)  # Within a week of the world's inbox (2026-10-25).
TITLE = "Simulated: refinery runs and the crack"
THREAD_CHAIN = {"id": CHAIN, "title": TITLE, "path": PATH}
ACCOUNT = {"user_id": "u1", "username": "owner"}
# chain_compare's reasons as the Desk embeds them (fuels_changes.embedded): a clause, its first word in lower case.
CONTEXT_TEXT = ("what step 4 shows beside the words it cites is no longer as pinned in Simulated: the refining driver: "
                "what changes the driver")
CITED_TEXT = "the words step 7 cites are no longer in Simulated: shipping logistics"
UNREADABLE = "the fuels mechanism content cannot be read"


class DeskWorld(World):
    def setUp(self):
        super().setUp()
        self.follow, self.notes = self.root / "follow-ups", self.root / "notes"
        self.clock = Clock(NOW)
        self.desk = desk_view.DeskFolders(
            inbox=self.folders.inbox, follow_ups=self.follow, copper_notes=self.notes, copper=self.folders.copper,
            lifecycle=None, fuels_content=self.folders.fuels_content, fuels_snapshots=self.folders.snapshots,
            pilot=write_pilot(self.root / "fomc-pilot.json"), rules=write_rules(self.root / "freshness.json"),
            news=None, chains=self.folders)

    def desk_view(self, **changes) -> dict:
        return desk_view.view(replace(self.desk, **changes), lambda: NOW, lambda: (None, None))

    def follow_entry(self) -> None:
        item = next(entry for entry in event_inbox.inbox_view(self.folders.inbox)["items"] if entry["id"] == ITEM)
        past = follow_ups.history(self.follow)
        fields = {"parent_note_id": past[-1]["note_id"] if past else None,
                  "origin": {"item_id": ITEM, "content_sha256": item["content_sha256"]}, "follows": None,
                  "text": ledger.NOTE, "question": None, "expectation": None, "check_by": None}
        follow_ups.save_event_note(self.follow, self.folders.inbox, ITEM,
                                   follow_ups.parse_note(json.dumps(fields).encode("utf-8")), ACCOUNT, self.clock)

    def thread(self, reply: dict) -> dict:
        [thread] = reply["follow_ups"]["threads"]["items"]
        return thread

    def members(self, reply: dict) -> dict:
        family = next(item for item in reply["status"]["families"] if item["id"] == "analyses")
        return {member["id"]: member for member in family["members"]}

    def read_once(self) -> None:
        self.restart_snapshots(behind=BEHIND, retrieved=EARLY)
        self.publish([self.version()])
        self.review()
        self.read()


class DeskChains(DeskWorld):
    def test_a_general_chain_is_listed(self):
        self.publish([self.version()])
        reply = self.desk_view()
        self.assertEqual(reply["view_version"], "desk-view-0.9")
        self.assertEqual(reply["follow_ups"]["chains"], {"state": "ready", "problem": None, "items": [{
            "id": CHAIN, "title": TITLE, "waiting": "chain awaiting your review", "path": PATH}]})

    def test_a_followed_entrys_thread_carries_the_chain_lines_and_link(self):
        self.publish([self.version()])
        self.follow_entry()
        thread = self.thread(self.desk_view())
        self.assertEqual(thread["chain"], {**THREAD_CHAIN, "lines": ["chain awaiting your review"]})

    def test_that_chain_gets_no_second_row(self):
        self.publish([self.version()])
        self.follow_entry()
        self.assertEqual(self.desk_view()["follow_ups"]["chains"]["items"], [])

    def test_a_thread_without_a_chain_has_none(self):
        self.follow_entry()
        reply = self.desk_view()
        self.assertIsNone(self.thread(reply)["chain"])
        self.assertEqual(reply["follow_ups"]["chains"]["items"], [])

    def test_a_same_data_refresh_adds_no_line(self):
        self.read_once()
        self.follow_entry()
        self.assertEqual(self.thread(self.desk_view())["chain"]["lines"], [])
        fuels_fakes.write_snapshot(self.folders.snapshots, behind=BEHIND, retrieved=LATER)  # The same data again.
        self.assertEqual(self.thread(self.desk_view())["chain"], {**THREAD_CHAIN, "lines": []})

    def test_new_prices_add_their_line(self):
        self.read_once()
        self.follow_entry()
        fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)  # New dates.
        self.assertEqual(self.thread(self.desk_view())["chain"]["lines"], ["new prices since your reading"])

    def test_the_entry_carries_the_chain_mark(self):
        self.publish([self.version()])
        rows = {row["id"]: row for row in (lambda news: news["items"] + news["older"])(self.desk_view()["news"])}
        self.assertEqual((rows[ITEM]["chain"], rows[ITEM]["followed"]), (True, False))
        self.assertEqual([row["chain"] for row in rows.values() if row["id"] != ITEM], [False])
        self.follow_entry()
        rows = {row["id"]: row for row in (lambda news: news["items"] + news["older"])(self.desk_view()["news"])}
        self.assertEqual((rows[ITEM]["chain"], rows[ITEM]["followed"]), (True, True))

    def test_the_analyses_row_has_a_member(self):
        self.publish([self.version()])
        member = self.members(self.desk_view())[f"general-chain:{CHAIN}"]
        self.assertEqual((member["title"], member["path"], member["file"], member["published"], member["newer_held"],
                          member["note"], member["state"]),
                         (TITLE, PATH, "verified", "2026-11-10", None, desk_view.NO_NEWER, "current"))
        self.read_once()  # New dates: a later basis, named by the chain's own reasons.
        fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)
        member = self.members(self.desk_view())[f"general-chain:{CHAIN}"]
        self.assertEqual((member["file"], member["note"]), ("verified", None))
        self.assertEqual(member["newer_held"], "new prices through 2026-11-03 since this version was pinned")
        self.assertEqual(member["sentence"], "Newer data is held: new prices through 2026-11-03 since this version was "
                                             "pinned.")
        for path in Path(self.folders.snapshots).glob("*.json"):
            path.unlink()
        member = self.members(self.desk_view())[f"general-chain:{CHAIN}"]
        self.assertEqual(member["file"], "changed")
        self.assertTrue(member["note"])

    def test_evidence_changed_is_its_own_state_never_newer_data_held(self):
        """The chain was checked and its evidence differs from what was approved: the member is Evidence changed, with
        the reason in evidence_changed, its file verified and no cause in its note; newer data held is carried apart,
        never as the evidence change."""
        self.read_once()
        fill_inbox(self.folders.inbox, chain_fakes.world_feeds(excerpt=LATER_EXCERPT), Clock(LATER))
        later = "the entry has a later version (2 of 2) than the one this chain was pinned on"
        member = self.members(self.desk_view())[f"general-chain:{CHAIN}"]
        self.assertEqual((member["state"], member["file"], member["note"], member["newer_held"]),
                         ("evidence_changed", "verified", None, None))
        self.assertEqual(member["evidence_changed"], later)
        self.assertEqual(member["sentence"], f"Evidence changed: {later}.")
        fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)  # New dates, beside the change.
        member = self.members(self.desk_view())[f"general-chain:{CHAIN}"]
        self.assertEqual((member["state"], member["note"], member["evidence_changed"]),
                         ("evidence_changed", None, later))
        self.assertEqual(member["newer_held"], "new prices through 2026-11-03 since this version was pinned")
        self.assertEqual(member["sentence"], f"Evidence changed: {later}.")

    def test_a_refused_chain_leaves_the_desk_rendering(self):
        self.publish([self.version()])
        self.publish([{**self.version(), "id": "other-runs"}], chain_id="other-runs")
        path = self.root / "content" / "chains" / "other-runs" / "v1.json"
        edited = json.loads(path.read_bytes().decode("utf-8"))
        edited["title"] = "Simulated: a title edited by hand"
        path.write_bytes((json.dumps(edited, indent=1) + "\n").encode("utf-8"))
        self.follow_entry()
        reply = self.desk_view()
        self.assertEqual(self.thread(reply)["chain"]["id"], CHAIN)
        [row] = reply["follow_ups"]["chains"]["items"]
        self.assertEqual((row["id"], row["waiting"], row["path"]),
                         ("other-runs", "the chain cannot be verified now", "/events/chains/other-runs"))
        self.assertTrue(row["title"])
        member = self.members(reply)["general-chain:other-runs"]
        self.assertEqual((member["file"], member["path"]), ("changed", "/events/chains/other-runs"))
        self.assertIn("chains/other-runs", member["note"])
        self.assertEqual(reply["news"]["state"], "ready")

    def test_unreadable_mechanism_content_lists_the_chain_as_cannot_verify(self):
        """Content that cannot be read is each chain's state, not the general chains' read problem: the chain keeps its
        row and its member, which names the content reason."""
        self.publish([self.version()])
        (self.folders.fuels_content / "drivers.json").write_bytes(b"not json")
        reply = self.desk_view()
        group = reply["follow_ups"]["chains"]
        self.assertEqual((group["state"], group["problem"]), ("ready", None))
        self.assertEqual(group["items"], [{"id": CHAIN, "title": TITLE, "path": PATH,
                                           "waiting": "chain awaiting your review; the chain cannot be verified now"}])
        members = self.members(reply)
        self.assertNotIn("general-chains", members)
        member = members[f"general-chain:{CHAIN}"]
        self.assertEqual((member["state"], member["file"], member["note"], member["newer_held"]),
                         ("cannot_verify", "changed", "the fuels mechanism content cannot be read", None))
        self.assertEqual(member["sentence"], "Cannot be verified: the fuels mechanism content cannot be read.")
        self.assertEqual({row["chain"] for row in (reply["news"]["items"] + reply["news"]["older"]) if row["id"] == ITEM}, {True})

    def test_a_desk_without_chain_folders_lists_none(self):
        self.publish([self.version()])
        reply = self.desk_view(chains=None)
        self.assertEqual(reply["follow_ups"]["chains"]["items"], [])
        self.assertEqual([row["chain"] for row in (reply["news"]["items"] + reply["news"]["older"])], [False, False])
        self.assertNotIn(f"general-chain:{CHAIN}", self.members(reply))

    def test_the_archive_fields_of_0_2_stay(self):
        self.publish([self.version()])
        problem = "The local archive is not readable JSON"
        inbox_archive.archive_path(self.folders.inbox, "eia-todayinenergy").write_bytes(b"not json")
        reply = self.desk_view()
        family = next(item for item in reply["status"]["families"] if item["id"] == "official-feeds")
        eia = next(member for member in family["members"] if member["id"] == "eia-todayinenergy")
        self.assertEqual(eia["archive"], {"state": "unreadable", "problem": problem})
        self.assertIsNotNone(eia["attempted_at"])
        self.assertEqual(family["archive_problems"], [{"id": "eia-todayinenergy",
                                                       "title": event_inbox.SOURCES["eia-todayinenergy"].label,
                                                       "problem": problem}])
        self.assertEqual(reply["view_version"], "desk-view-0.9")

    def test_two_chains_from_one_entry_give_the_thread_one_and_the_other_its_row(self):
        self.publish([self.version()])
        self.publish([{**self.version(), "id": "other-runs"}], chain_id="other-runs")
        self.follow_entry()
        reply = self.desk_view()
        self.assertEqual(self.thread(reply)["chain"]["id"], "other-runs")  # The first by id.
        self.assertEqual([row["id"] for row in reply["follow_ups"]["chains"]["items"]], [CHAIN])

    def test_a_general_read_that_fails_keeps_the_copper_rows(self):
        self.publish([self.version()])
        self.copper_chain()
        with patch("second_order.chain_view.summaries", side_effect=RuntimeError("secret")):
            reply = self.desk_view()
        group = reply["follow_ups"]["chains"]
        self.assertEqual(group["state"], "ready")
        self.assertEqual([row["path"] for row in group["items"]], ["/theses/copper/events"])
        self.assertEqual(group["problem"], desk_view.GENERAL_NOT_READ.format(error="RuntimeError"))
        self.assertNotIn("secret", json.dumps(reply))
        self.assertEqual(reply["news"]["state"], "ready")
        self.assertEqual({row["chain"] for row in (reply["news"]["items"] + reply["news"]["older"])}, {False})
        self.assertEqual(self.members(reply)["general-chains"]["not_held_reason"], "unreadable")

    def test_a_copper_chains_evidence_change_is_evidence_changed_and_a_comparisons_keeps_its_mapping(self):
        """A copper chain's changed record is Evidence changed, as a general chain's is (test_desk_copper_chains has
        the cases); a comparison's stays newer data held (desk_collect.LATER_STATES), unchanged."""
        self.assertEqual(desk_collect.LATER_STATES, ("evidence_changed", "thesis_newer"))
        changed = event_chain_evidence.ITEM_REASONS["event", "changed"].format(ref="e1")
        item = {"title": "Simulated: a copper chain", "state": "evidence_changed", "documents": [],
                "published_on": "2026-11-09", "reasons": [changed]}
        member = desk_collect._analysis("chain:x", item, "/theses/copper/events")
        self.assertEqual((member["file"], member["note"], member["evidence_changed"], member["newer_held"]),
                         ("verified", None, "the register event e1 differs from the pinned one", None))
        member = desk_collect._analysis("comparison:x", item, "/copper/comparisons/x")
        self.assertEqual((member["file"], member["note"], member["evidence_changed"], member["newer_held"]),
                         ("verified", None, None, changed))

    def test_a_copper_read_that_fails_keeps_the_general_rows(self):
        self.publish([self.version()])
        with patch("second_order.event_chain_view.view", side_effect=RuntimeError("secret")):
            reply = self.desk_view()
        group = reply["follow_ups"]["chains"]
        self.assertEqual((group["state"], [row["id"] for row in group["items"]]), ("ready", [CHAIN]))
        self.assertEqual(group["problem"], desk_view.COPPER_CHAINS_NOT_READ.format(error="RuntimeError"))
        with patch("second_order.event_chain_view.view", side_effect=RuntimeError("x")), \
                patch("second_order.chain_view.summaries", side_effect=RuntimeError("y")):
            both = self.desk_view()["follow_ups"]["chains"]
        self.assertEqual((both["state"], both["items"]), ("unreadable", []))


class ChangedWorld(DeskWorld):
    """The chain published on a snapshot and approved, with the content edit of the chain tests at hand."""

    def setUp(self):
        super().setUp()
        self.restart_snapshots(behind=BEHIND, retrieved=EARLY)
        self.publish([self.version()])
        self.review()

    def edit_content(self, name: str, ident: str, field: str, number: int | None, text: str) -> None:
        chain_fakes.edit_content(self.folders.fuels_content, name, ident, field, number, text)

    def family(self, reply: dict) -> dict:
        return next(item for item in reply["status"]["families"] if item["id"] == "analyses")


class DeskEvidenceChanged(ChangedWorld):
    """A general chain whose fuels content changed after its approval: the chain was checked, so its member is Evidence
    changed, apart from Cannot be verified and from Newer data is held; a chain that also cannot be verified is Cannot
    be verified, its evidence change carried apart, as newer data held is."""

    def test_a_changed_condition_makes_an_evidence_changed_member_and_family(self):
        self.edit_content(DRIVERS, "refining", "changes_when", 0, NEW_CHANGES_WHEN)
        reply = self.desk_view()
        member = self.members(reply)[f"general-chain:{CHAIN}"]
        self.assertEqual((member["state"], member["file"], member["note"], member["newer_held"]),
                         ("evidence_changed", "verified", None, None))
        self.assertEqual(member["evidence_changed"], CONTEXT_TEXT)
        self.assertEqual(member["sentence"], f"Evidence changed: {CONTEXT_TEXT}.")
        self.assertEqual([ident for ident, found in self.members(reply).items() if found["evidence_changed"]],
                         [f"general-chain:{CHAIN}"])  # Every other member holds null.
        family = self.family(reply)
        self.assertEqual((family["state"], family["held_state"]),
                         ("evidence_changed", {"state": "evidence_changed", "member": f"general-chain:{CHAIN}"}))
        self.assertEqual(reply["follow_ups"]["chains"]["items"],
                         [{"id": CHAIN, "title": TITLE, "waiting": "the chain's evidence changed", "path": PATH}])
        fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)  # New dates: carried apart.
        member = self.members(self.desk_view())[f"general-chain:{CHAIN}"]
        self.assertEqual((member["state"], member["evidence_changed"], member["sentence"]),
                         ("evidence_changed", CONTEXT_TEXT, f"Evidence changed: {CONTEXT_TEXT}."))
        self.assertEqual(member["newer_held"], "new prices through 2026-11-03 since this version was pinned")

    def test_a_chain_that_also_cannot_be_verified_carries_its_evidence_change_apart(self):
        self.edit_content(TRANSMISSION, "shipping_logistics", "flips_when", 0, REWORDED_FLIP)
        (self.folders.fuels_content / DRIVERS).unlink()
        reply = self.desk_view()
        member = self.members(reply)[f"general-chain:{CHAIN}"]
        self.assertEqual((member["state"], member["file"], member["note"], member["newer_held"]),
                         ("cannot_verify", "changed", UNREADABLE, None))
        self.assertEqual(member["evidence_changed"], CITED_TEXT)
        self.assertEqual(member["sentence"], f"Cannot be verified: {UNREADABLE}.")
        self.assertEqual(self.family(reply)["state"], "cannot_verify")
        [row] = reply["follow_ups"]["chains"]["items"]  # The row says both, the cannot-verify line first.
        self.assertEqual(row["waiting"], "the chain cannot be verified now; the chain's evidence changed")
        fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)  # New dates: carried apart too.
        member = self.members(self.desk_view())[f"general-chain:{CHAIN}"]
        self.assertEqual((member["state"], member["note"], member["evidence_changed"], member["sentence"]),
                         ("cannot_verify", UNREADABLE, CITED_TEXT, f"Cannot be verified: {UNREADABLE}."))
        self.assertEqual(member["newer_held"], "new prices through 2026-11-03 since this version was pinned")


if __name__ == "__main__":
    unittest.main()
