"""The chain replies the frontend reader is tested against (frontend/tests/fixtures/chain-*.json), and the Desk replies
whose general chain's evidence changed (desk-chain-evidence-changed.json) or whose copper chain's evidence changed
(desk-copper-chain-evidence-changed.json): captured from the producer on the SYNTHETIC chain and copper worlds, never
hand-written. SECOND_ORDER_WRITE_FRONTEND_FIXTURES=1 writes them; otherwise each is compared by
parsed JSON. Every owner value is a marked test value."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import chain_fakes  # noqa: E402
import fuels_fakes  # noqa: E402
import test_chain_view as base  # noqa: E402
import test_desk_chains as desk  # noqa: E402
import test_desk_copper_chains as copper_desk  # noqa: E402
from market_fakes import Clock, fill_inbox  # noqa: E402
from second_order import chain_records, chain_view  # noqa: E402
from test_chain_pin import CHAIN, LATER_EXCERPT  # noqa: E402

FIXTURES = HERE.parent / "frontend" / "tests" / "fixtures"
WRITE_FIXTURES = "SECOND_ORDER_WRITE_FRONTEND_FIXTURES"


class Fixtures(base.World):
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
                             "tests.test_chain_fixtures")

    def test_a_chain_with_no_reading(self):
        self.publish([self.version()])
        shown = self.view()
        self.assertEqual((shown["approval"]["state"], shown["reading"]), ("awaiting_review", None))
        self.check_fixture("chain-no-reading.json", shown)

    def test_an_available_chain_with_its_reading(self):
        self.restart_snapshots(behind=base.BEHIND, retrieved=base.EARLY)
        self.publish([self.version()])
        self.review()
        self.read()
        shown = self.view()
        self.assertEqual((shown["chain"]["state"], shown["approval"]["state"]), ("available", "approved"))
        self.check_fixture("chain-available.json", shown)

    def test_newer_data_held_shows_then_and_now(self):
        base.BasesTests.three_snapshots(self)
        shown = self.view()
        self.assertEqual(shown["chain"]["state"], "newer_held")
        self.check_fixture("chain-newer-held.json", shown)

    def test_evidence_changed(self):
        self.publish([self.version()])
        self.review()
        fill_inbox(self.folders.inbox, chain_fakes.world_feeds(excerpt=LATER_EXCERPT), Clock(base.LATER))
        shown = self.view()
        self.assertEqual(shown["chain"]["state"], "evidence_changed")
        self.check_fixture("chain-evidence-changed.json", shown)

    def test_withheld_figures_and_a_masked_reading(self):
        _a, b, _c = base.BasesTests.three_snapshots(self)
        (Path(self.folders.snapshots) / f"{b}.json").unlink()
        shown = self.view()
        self.assertTrue(shown["reading"]["masked"])
        self.check_fixture("chain-withheld.json", shown)

    def test_settle_index_and_entry_replies(self):
        self.publish([self.version()])
        self.copper_chain()
        self.review()
        reading = self.read()
        record, history = chain_records.record_after(self.records, "readings", CHAIN, None)
        self.assertEqual(record["reading_id"], reading["reading_id"])
        self.check_fixture("chain-settle-reading.json",
                           {"view_version": "chain-settle-0.1", "history": history, "record": record})
        none, history = chain_records.record_after(self.records, "readings", CHAIN, record["reading_id"])
        self.assertIsNone(none)
        self.check_fixture("chain-settle-none.json",
                           {"view_version": "chain-settle-0.1", "history": history, "record": None})
        review, history = chain_records.record_after(self.records, "reviews", CHAIN, None)
        self.check_fixture("chain-settle-review.json",
                           {"view_version": "chain-settle-0.1", "history": history, "record": review})
        self.check_fixture("chain-index.json", chain_view.index(self.folders))
        self.check_fixture("chain-entry.json", chain_view.for_entry(self.folders, base.ITEM))

    def test_a_history_that_cannot_be_read(self):
        self.publish([self.version()])
        self.review()
        (self.records / "reviews" / CHAIN / "000001.json").write_bytes(b"not json")
        self.check_fixture("chain-history-invalid.json", self.view())


class DeskFixtures(desk.ChangedWorld):
    """The Desk after a cited driver's "changes when" line changed under an approved general chain
    (chain_fakes.edit_content): the Analyses family reads Evidence changed, given by the chain's member."""

    check_fixture = Fixtures.check_fixture

    def test_a_desk_whose_general_chain_evidence_changed(self):
        self.edit_content(desk.DRIVERS, "refining", "changes_when", 0, desk.NEW_CHANGES_WHEN)
        shown = self.desk_view()
        self.assertEqual(self.family(shown)["held_state"],
                         {"state": "evidence_changed", "member": f"general-chain:{CHAIN}"})
        self.check_fixture("desk-chain-evidence-changed.json", shown)


class CopperDeskFixtures(copper_desk.Desk):
    """The Desk after the FCX passage the unreviewed copper chain pinned changed (test_desk_copper_chains): the chain's
    Analyses member, and so the family, read Evidence changed by the copper engine's own reasons."""

    check_fixture = Fixtures.check_fixture

    def test_a_desk_whose_copper_chain_evidence_changed(self):
        copper_desk.change_passage(self.copper)
        shown = self.view()
        family = self.family(shown, "analyses")
        member = next(item for item in family["members"] if item["id"] == copper_desk.CHAIN)
        self.assertEqual((family["held_state"], member["state"], member["evidence_changed"]),
                         ({"state": "evidence_changed", "member": copper_desk.CHAIN}, "evidence_changed",
                          copper_desk.PASSAGE_TEXT))
        self.check_fixture("desk-copper-chain-evidence-changed.json", shown)


class ContextFixtures(desk.ChangedWorld):
    """The chain after a cited driver's "changes when" line changed under an approved chain with a reading: its link
    rests on context_changed, Since your reading names the state, the basis cites it."""

    check_fixture = Fixtures.check_fixture

    def test_a_chain_whose_context_changed(self):
        self.read()
        self.edit_content(desk.DRIVERS, "refining", "changes_when", 0, desk.NEW_CHANGES_WHEN)
        shown = self.view()
        self.assertEqual(self.link(shown, "run-rates")["rests_on"]["state"], "context_changed")
        [cited] = [item for item in shown["since"]["items"] if item["kind"] == "cited"]
        self.assertEqual((cited["link"], cited["state"]), ("run-rates", "context_changed"))
        self.assertEqual(shown["basis"]["cited"]["run-rates"], "context_changed")
        self.check_fixture("chain-context-changed.json", shown)


if __name__ == "__main__":
    unittest.main()
