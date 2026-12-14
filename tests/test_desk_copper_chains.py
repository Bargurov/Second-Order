"""The copper event chains on the Desk (desk-view-0.5) follow the same three distinctions as a general chain, by the
copper engine's own reasons, for the chain's Analyses member and its chains-group row together: a register event or
passage the chain pinned that now holds other content is Evidence changed; a later acquisition or a newer thesis version
only is Newer data is held; a document changed, missing or unreadable, or a record gone, is Cannot be verified, with an
evidence change carried apart. A later acquisition is newer data held only while the pinned copy still verifies, by the
latest version's own verification (the history's basis_documents); a pinned copy missing or changed is Cannot be
verified, the later acquisition carried apart. The row lists every later basis the member carries. A publication
comparison's later acquisition follows the same rule, by the copper research reply's own basis_documents. The world is
the Desk tests' SYNTHETIC copper world (event_chain_fakes.write_world); the copper engine and its records are only read
and edited here as the existing tests edit them."""
from datetime import date
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import event_chain_fakes as chain_fakes  # noqa: E402
import thesis_fakes  # noqa: E402
from second_order import (copper_research_view, desk_collect, desk_freshness, desk_view,  # noqa: E402
                          event_chain_evidence, event_chain_view)
from test_desk_view import COMPARISON, RULES, Desk  # noqa: E402
from test_event_chain_evidence import edit_json, passage  # noqa: E402
from test_event_chain_view import fcx_file, flip_byte  # noqa: E402

CHAIN = f"chain:{chain_fakes.WORLD_CHAIN}"
EVENT, PASSAGE = chain_fakes.EVENT, chain_fakes.SECOND  # The register event and an FCX passage the chain pins.
ANNUAL, QUARTERLY = "fcx:10k-2025", "fcx:10q-2026q3"  # Two documents the chain pins.
ITEM, DOCUMENT = event_chain_evidence.ITEM_REASONS, event_chain_evidence.DOCUMENT_REASONS
SUPERSEDED = DOCUMENT["superseded"].format(ref=QUARTERLY)
THESIS_NEWER = "The thesis has a newer published version (2) than the one this chain was pinned on (1)"
# The engine's evidence-change reasons as the Desk embeds them (fuels_changes.embedded): a clause, lower case first.
PASSAGE_TEXT = "the passage fcx:k25-mud-rush-85pct differs from its pinned wording or location"
EVENT_TEXT = "the register event copper:producer-sales-2025 differs from the pinned one"
# The row's lines: the world chain has no review yet, so each row starts with it.
AWAITING = "Awaiting your review"
CHANGED_LINE = "Its evidence changed since it was pinned"
CANNOT_LINE = "The chain cannot be verified now"
NOT_AVAILABLE = "Not available: a document it rests on is not on this machine"
REVALIDATE = "Needs revalidation: a document or passage it rests on is not as it was pinned"
THESIS_LINE = "The thesis has a newer version than the one it was pinned on"
LATER_LINE = "A later acquisition of a document it rests on is held; the pinned copy still verifies"
NO_THESIS = "The thesis has no published version"  # event_chain_evidence.compare's reason, a literal there.
# A later acquisition of the 10-Q whose pinned copy does not verify (the Desk's own sentences), and the rows' lines.
PINNED_MISSING = ("The pinned copy of the document fcx:10q-2026q3 is not on this machine, or its pinned acquisition "
                  "record is not")
PINNED_CHANGED = "The pinned copy of the document fcx:10q-2026q3 differs from its pinned acquisition record"
PINNED_UNCHECKED = "The pinned copy of the document fcx:10q-2026q3 could not be checked"
LATER_HELD = "A later acquisition of a document it rests on is held"  # Never "the pinned copy still verifies" here.
TARGET_GONE = event_chain_evidence.TARGET_REASONS["missing"][1]
TARGET_GONE_LINE = "Not available: the target element is not in the thesis's latest published version"
COMPARED = f"comparison:{COMPARISON}"  # The world's publication comparison, which pins the 10-K and the 10-Q too.


def cannot(cause: str) -> str:
    """The row's line for a pinned copy that does not verify: its member's cause, as a clause."""
    return f"Cannot be verified: {cause[0].lower()}{cause[1:]}"


def change_passage(folders) -> None:
    """The FCX passage the chain pinned now names another printed page: other content in the same record."""
    edit_json(folders.research / "facts.json",
              lambda facts: passage(facts, PASSAGE.split(":", 1)[1]).update(printed_page="24"))


class CopperChainDesk(Desk):
    def setUp(self):
        super().setUp()
        self.facts, self.register = self.copper.research / "facts.json", self.copper.metals / "research.json"

    def read(self) -> tuple[dict, dict, dict]:
        """The copper chain's Analyses member, its chains-group row and the Analyses family, from one Desk read."""
        reply = self.view()
        family = self.family(reply, "analyses")
        member = next(item for item in family["members"] if item["id"] == CHAIN)
        [row] = [item for item in reply["follow_ups"]["chains"]["items"] if item["id"] == chain_fakes.WORLD_CHAIN]
        return member, row, family

    def fields(self, member: dict) -> tuple:
        return member["state"], member["file"], member["note"], member["evidence_changed"], member["newer_held"]

    def change_passage(self) -> None:
        change_passage(self.copper)

    def change_event(self) -> None:
        edit_json(self.register, lambda content: content["metals"]["copper"]["events"][0].update(
            kind="Synthetic sales record"))

    def newer_thesis(self) -> None:
        v1 = chain_fakes.world_thesis(self.copper)
        thesis_fakes.write_theses(self.copper.theses, [v1, thesis_fakes.thesis_v2(v1, self.copper.thesis_sources)],
                                  [thesis_fakes.OPENED_ON, thesis_fakes.V2_ON], thesis_id="copper")

    def pinned_copy(self, ref: str) -> tuple[str, str]:
        """(the engine's document state, the pinned copy's state in the latest version's history), as the copper page
        serves them (event_chain_view)."""
        chains = event_chain_view.view(self.copper)["chains"]
        [chain] = [item for item in chains if item["id"] == chain_fakes.WORLD_CHAIN]
        latest = next(version for version in chain["history"]["versions"] if version["state"] == "latest")
        return (next(item["state"] for item in chain["documents"] if item["ref"] == ref),
                next(item["state"] for item in latest["basis_documents"] if item["ref"] == ref))

    def later_acquisition(self, change) -> None:
        """The owner's reproduction: the pinned 10-Q's path kept, a later acquisition added, ``change`` made to the kept
        file."""
        kept = fcx_file(self.copper, QUARTERLY.split(":", 1)[1])
        chain_fakes.replace_fcx_acquisition(self.copper, "10q-2026q3")
        change(kept)

    def later_acquisition_then(self, change) -> tuple[dict, dict]:
        """The owner's reproduction (later_acquisition), then the chain's member and row read again."""
        self.later_acquisition(change)
        member, row, _ = self.read()
        return member, row

    def comparison(self) -> tuple[tuple[str, str | None], dict]:
        """(the engine's state of the 10-Q in the comparison's reply, its pinned copy's state in the reply's own
        basis_documents, None when not served), as the copper research view serves them, and the comparison's Analyses
        member from a Desk read."""
        reply = copper_research_view.view(self.copper, self.notes, self.clock)
        [served] = [item for item in reply["comparisons"] if item["id"] == COMPARISON]
        states = (next(item["state"] for item in served["documents"] if item["ref"] == QUARTERLY),
                  next((item["state"] for item in served.get("basis_documents", []) if item["ref"] == QUARTERLY), None))
        member = next(item for item in self.family(self.view(), "analyses")["members"] if item["id"] == COMPARED)
        return states, member

    def newer_thesis_without_the_target(self) -> None:
        """A published version 2 that no longer holds the reason the chain is aimed at (it is renamed)."""
        v1 = chain_fakes.world_thesis(self.copper)
        v2 = json.loads(json.dumps(thesis_fakes.thesis_v2(v1, self.copper.thesis_sources))
                        .replace("mine-supply-slow", "mine-supply-renamed"))
        thesis_fakes.write_theses(self.copper.theses, [v1, v2], [thesis_fakes.OPENED_ON, thesis_fakes.V2_ON],
                                  thesis_id="copper")

    def restored(self, *paths: Path):
        """Each path's bytes now, written back by the returned call (a file removed meanwhile is written again)."""
        held = {path: path.read_bytes() for path in paths}

        def restore() -> None:
            for path, data in held.items():
                path.write_bytes(data)
        return restore

    # ---------------------------------------------------------------- an actual evidence change

    def test_a_changed_passage_record_is_evidence_changed_on_the_member_and_the_row(self):
        self.change_passage()
        member, row, _ = self.read()
        self.assertEqual(self.fields(member), ("evidence_changed", "verified", None, PASSAGE_TEXT, None))
        self.assertEqual(member["sentence"], f"Evidence changed: {PASSAGE_TEXT}.")
        self.assertEqual(row["waiting"], f"{AWAITING}; {CHANGED_LINE}")

    def test_a_changed_register_event_is_evidence_changed_on_the_member_and_the_row(self):
        self.change_event()
        member, row, _ = self.read()
        self.assertEqual(self.fields(member), ("evidence_changed", "verified", None, EVENT_TEXT, None))
        self.assertEqual(member["sentence"], f"Evidence changed: {EVENT_TEXT}.")
        self.assertEqual(row["waiting"], f"{AWAITING}; {CHANGED_LINE}")

    # ---------------------------------------------------------------- newer data only

    def test_a_later_acquisition_only_is_newer_data_held(self):
        chain_fakes.replace_fcx_acquisition(self.copper, "10q-2026q3")  # A later retained copy; the pinned one stays.
        member, row, _ = self.read()
        self.assertEqual(self.pinned_copy(QUARTERLY), ("superseded", "verified"))  # It still verifies: newer data only.
        self.assertEqual(self.fields(member), ("newer_held", "verified", None, None, SUPERSEDED))
        self.assertEqual(member["sentence"], f"Newer data is held: {SUPERSEDED}.")
        # The engine reads needs_revalidation; the row says what the member says, never "Needs revalidation".
        self.assertEqual(row["waiting"], f"{AWAITING}; {LATER_LINE}")

    def test_a_newer_thesis_version_only_is_newer_data_held(self):
        self.newer_thesis()
        member, row, _ = self.read()
        self.assertEqual(self.fields(member), ("newer_held", "verified", None, None, THESIS_NEWER))
        self.assertEqual(member["sentence"], f"Newer data is held: {THESIS_NEWER}.")
        self.assertEqual(row["waiting"], f"{AWAITING}; {THESIS_LINE}")

    def test_a_later_acquisition_and_a_newer_thesis_version_are_newer_data_held_both_on_the_row(self):
        chain_fakes.replace_fcx_acquisition(self.copper, "10q-2026q3")
        self.newer_thesis()
        member, row, _ = self.read()
        self.assertEqual(self.fields(member), ("newer_held", "verified", None, None, f"{SUPERSEDED}; {THESIS_NEWER}"))
        self.assertEqual(row["waiting"], f"{AWAITING}; {LATER_LINE}; {THESIS_LINE}")

    # ---------------------------------------------------------------- a later acquisition whose pinned copy fails

    def test_a_later_acquisition_whose_pinned_copy_is_gone_cannot_be_verified_with_the_acquisition_apart(self):
        member, row = self.later_acquisition_then(Path.unlink)
        # The owner's observation: the engine says superseded; the latest version's history finds the copy missing.
        self.assertEqual(self.pinned_copy(QUARTERLY), ("superseded", "missing"))
        self.assertEqual(self.fields(member), ("cannot_verify", "changed", PINNED_MISSING, None, SUPERSEDED))
        self.assertEqual(member["sentence"], f"Cannot be verified: {PINNED_MISSING}.")
        self.assertEqual(row["waiting"], f"{AWAITING}; {cannot(PINNED_MISSING)}; {LATER_HELD}")
        self.assertNotIn("still verifies", row["waiting"])

    def test_a_later_acquisition_whose_pinned_copy_changed_cannot_be_verified_with_the_acquisition_apart(self):
        member, row = self.later_acquisition_then(flip_byte)
        self.assertEqual(self.pinned_copy(QUARTERLY), ("superseded", "changed"))
        self.assertEqual(self.fields(member), ("cannot_verify", "changed", PINNED_CHANGED, None, SUPERSEDED))
        self.assertEqual(member["sentence"], f"Cannot be verified: {PINNED_CHANGED}.")
        self.assertEqual(row["waiting"], f"{AWAITING}; {cannot(PINNED_CHANGED)}; {LATER_HELD}")
        self.assertNotIn("still verifies", row["waiting"])

    def test_an_invalid_owner_history_still_serves_the_versions_the_pinned_copy_is_read_from(self):
        """event_chain_view's invalid history concerns the owner records only: its versions, and their verification,
        are still served, so the Desk reads them (no approval is current, so no approval line)."""
        reviews = self.copper.records / "reviews" / chain_fakes.WORLD_CHAIN
        reviews.mkdir(parents=True)
        (reviews / "000001.json").write_bytes(b"not json")
        kept = fcx_file(self.copper, QUARTERLY.split(":", 1)[1])
        chain_fakes.replace_fcx_acquisition(self.copper, "10q-2026q3")
        member, row, _ = self.read()
        self.assertEqual((self.fields(member), row["waiting"]),
                         (("newer_held", "verified", None, None, SUPERSEDED), LATER_LINE))
        kept.unlink()
        member, row, _ = self.read()
        self.assertEqual((self.fields(member), row["waiting"]),
                         (("cannot_verify", "changed", PINNED_MISSING, None, SUPERSEDED),
                          f"{cannot(PINNED_MISSING)}; {LATER_HELD}"))

    # ---------------------------------------------------------------- a comparison's later acquisition

    def test_a_comparisons_later_acquisition_whose_pinned_copy_is_gone_cannot_be_verified_with_the_acquisition_apart(
            self):
        self.later_acquisition(Path.unlink)
        states, member = self.comparison()
        # The engine says superseded; the reply's own verification finds the pinned copy missing; the member says so.
        self.assertEqual((states, self.fields(member)),
                         (("superseded", "missing"), ("cannot_verify", "changed", PINNED_MISSING, None, SUPERSEDED)))
        self.assertEqual(member["sentence"], f"Cannot be verified: {PINNED_MISSING}.")
        self.assertNotIn("still verifies", member["sentence"])

    def test_a_comparisons_later_acquisition_whose_pinned_copy_changed_cannot_be_verified_with_the_acquisition_apart(
            self):
        self.later_acquisition(flip_byte)
        states, member = self.comparison()
        self.assertEqual((states, self.fields(member)),
                         (("superseded", "changed"), ("cannot_verify", "changed", PINNED_CHANGED, None, SUPERSEDED)))
        self.assertEqual(member["sentence"], f"Cannot be verified: {PINNED_CHANGED}.")
        self.assertNotIn("still verifies", member["sentence"])

    def test_a_comparisons_later_acquisition_alone_is_newer_data_held_while_its_pinned_copy_verifies(self):
        self.later_acquisition(lambda kept: None)  # The pinned copy stays as it was.
        states, member = self.comparison()
        self.assertEqual((states, self.fields(member)),
                         (("superseded", "verified"), ("newer_held", "verified", None, None, SUPERSEDED)))
        self.assertEqual(member["sentence"], f"Newer data is held: {SUPERSEDED}.")

    def test_a_comparisons_pinned_copy_its_reply_does_not_verify_could_not_be_checked(self):
        """Fail-closed, on the generalised helper: a comparison with no basis_documents served, none for that ref, or
        a state no verification gives, is not taken as verified; only a "verified" copy keeps the later acquisition
        newer data."""
        item = {"title": "Simulated: a comparison", "published_on": "2026-11-10", "state": "needs_revalidation",
                "reasons": [SUPERSEDED], "documents": [{"ref": ANNUAL, "state": "verified"},
                                                       {"ref": QUARTERLY, "state": "superseded"}]}
        unchecked = ("unchecked", ("changed", PINNED_UNCHECKED, SUPERSEDED))
        cases = {"not served": (item, unchecked),
                 "ref absent": ({**item, "basis_documents": [{"ref": ANNUAL, "state": "verified"}]}, unchecked),
                 "not a verification": ({**item, "basis_documents": [{"ref": QUARTERLY, "state": "superseded"}]},
                                        unchecked),
                 "verified": ({**item, "basis_documents": [{"ref": QUARTERLY, "state": "verified"}]},
                              ("verified", ("verified", None, SUPERSEDED)))}
        for name, (found, (copy, fields)) in cases.items():
            with self.subTest(name):
                self.assertEqual(desk_collect._pinned_copies(found, found.get("basis_documents")), {QUARTERLY: copy})
                member = desk_collect._analysis("comparison:x", found, "/copper/comparisons/x")
                self.assertEqual((member["file"], member["note"], member["newer_held"]), fields)

    def test_a_pinned_copy_the_history_does_not_hold_could_not_be_checked(self):
        """Fail-closed. The served history always holds the latest version's documents, a superseded one included
        (event_chain_view._versions, whatever the owner records' state), so a ref it lacks, or no history, is read here
        on a stub chain: the pinned copy is not verified. The latest version is the one in state "latest"."""
        def chain(history: dict | None) -> dict:
            found = {"id": "x", "title": "Simulated: a copper chain", "published_on": "2026-11-09",
                     "state": "needs_revalidation", "reasons": [SUPERSEDED],
                     "documents": [{"ref": QUARTERLY, "state": "superseded"}], "approval": {"state": "approved"}}
            return found if history is None else {**found, "history": history}

        def version(state: str, documents: list[dict]) -> dict:
            return {"version": 1, "state": state, "basis_documents": documents}

        verified, missing = {"ref": QUARTERLY, "state": "verified"}, {"ref": QUARTERLY, "state": "missing"}
        unchecked = (("changed", PINNED_UNCHECKED, None, SUPERSEDED), f"{cannot(PINNED_UNCHECKED)}; {LATER_HELD}")
        cases = {"no history": (chain(None), unchecked),
                 "no versions": (chain({"state": "valid", "versions": []}), unchecked),
                 "ref absent": (chain({"state": "valid", "versions": [version("latest", [])]}), unchecked),
                 "the latest version verifies": (chain({"state": "invalid", "versions": [
                     version("earlier", [missing]), version("latest", [verified])]}),
                     (("verified", None, None, SUPERSEDED), LATER_LINE))}
        for name, (item, (fields, waiting)) in cases.items():
            with self.subTest(name):
                member = desk_collect._analysis("chain:x", item, "/theses/copper/events", "approved")
                self.assertEqual((member["file"], member["note"], member["evidence_changed"], member["newer_held"]),
                                 fields)
                reads = type("StubReads", (), {"chains": staticmethod(lambda item=item: [item])})()
                [row] = desk_view._copper_rows(reads)
                self.assertEqual(row["waiting"], waiting)

    # ---------------------------------------------------------------- what cannot be verified

    def test_a_document_changed_missing_or_unreadable_cannot_be_verified(self):
        annual = fcx_file(self.copper, ANNUAL.split(":", 1)[1])
        cases = {"changed": (lambda: flip_byte(annual), [DOCUMENT["changed"].format(ref=ANNUAL)], REVALIDATE),
                 "missing": (annual.unlink, [DOCUMENT["missing"].format(ref=ANNUAL)], NOT_AVAILABLE),
                 "unreadable": (lambda: self.facts.write_bytes(b"not json"),  # Every FCX document is not checked.
                                [DOCUMENT["unreadable"].format(ref=ref) for ref in (ANNUAL, QUARTERLY)], NOT_AVAILABLE)}
        for name, (change, causes, line) in cases.items():
            with self.subTest(name):
                restore = self.restored(annual, self.facts)
                try:
                    change()
                    member, row, _ = self.read()
                    note = "; ".join(causes)
                    self.assertEqual(self.fields(member), ("cannot_verify", "changed", note, None, None))
                    self.assertEqual(member["sentence"], f"Cannot be verified: {note}.")
                    self.assertEqual(row["waiting"], f"{AWAITING}; {line}")
                finally:
                    restore()

    def test_a_record_gone_cannot_be_verified_and_its_row_never_says_only_that_the_evidence_changed(self):
        def without_event(content):
            content["metals"]["copper"]["events"] = [event for event in content["metals"]["copper"]["events"]
                                                     if event["passage"] != EVENT]

        def without_passage(facts):
            facts["passages"] = [item for item in facts["passages"] if f"fcx:{item['id']}" != PASSAGE]

        event_gone, passage_gone = ITEM["event", "gone"].format(ref=EVENT), ITEM["passage", "gone"].format(ref=PASSAGE)
        cases = {"event gone": (lambda: edit_json(self.register, without_event), event_gone, None),
                 "passage gone": (lambda: edit_json(self.facts, without_passage), passage_gone, None),
                 "event gone, passage changed": (lambda: (edit_json(self.register, without_event),
                                                          self.change_passage()), event_gone, PASSAGE_TEXT)}
        for name, (change, cause, evidence) in cases.items():
            with self.subTest(name):
                restore = self.restored(self.register, self.facts)
                try:
                    change()
                    member, row, _ = self.read()
                    self.assertEqual(self.fields(member), ("cannot_verify", "changed", cause, evidence, None))
                    self.assertEqual(member["sentence"], f"Cannot be verified: {cause}.")
                    # The cannot-verify line first; the evidence change only after it, never alone.
                    lines = [AWAITING, CANNOT_LINE] + ([CHANGED_LINE] if evidence else [])
                    self.assertEqual(row["waiting"], "; ".join(lines))
                finally:
                    restore()

    def test_a_target_element_the_latest_thesis_drops_is_not_available_by_its_own_reason_on_the_row(self):
        self.newer_thesis_without_the_target()
        member, row, _ = self.read()
        self.assertEqual(self.fields(member), ("cannot_verify", "changed", TARGET_GONE, None, THESIS_NEWER))
        self.assertEqual(member["sentence"], f"Cannot be verified: {TARGET_GONE}.")
        # Not "a document it rests on is not on this machine": no document is missing. The newer thesis the member
        # carries follows, as every later basis does.
        self.assertEqual(row["waiting"], f"{AWAITING}; {TARGET_GONE_LINE}; {THESIS_LINE}")

    def test_a_chain_that_cannot_be_verified_for_another_cause_ends_its_row_with_its_later_acquisition(self):
        """Whatever the cause, the 10-Q's later acquisition whose pinned copy verifies is carried apart on the member
        and ends the row; "the pinned copy still verifies" only while every pinned copy verifies (not with the 10-K
        changed or missing). A passage not found and the thesis index differing are read on a stub, as above."""
        annual = fcx_file(self.copper, ANNUAL.split(":", 1)[1])

        def without_event(content):
            content["metals"]["copper"]["events"] = [event for event in content["metals"]["copper"]["events"]
                                                     if event["passage"] != EVENT]

        both = f"{SUPERSEDED}; {THESIS_NEWER}"
        cases = {"a document changed": (lambda: flip_byte(annual), DOCUMENT["changed"].format(ref=ANNUAL), SUPERSEDED,
                                        [REVALIDATE, LATER_HELD]),
                 "a document missing": (annual.unlink, DOCUMENT["missing"].format(ref=ANNUAL), SUPERSEDED,
                                        [NOT_AVAILABLE, LATER_HELD]),
                 "a record gone": (lambda: edit_json(self.register, without_event),
                                   ITEM["event", "gone"].format(ref=EVENT), SUPERSEDED, [REVALIDATE, LATER_LINE]),
                 "the target": (self.newer_thesis_without_the_target, TARGET_GONE, both,
                                [TARGET_GONE_LINE, LATER_LINE, THESIS_LINE])}
        kept = [annual, self.register, self.copper.research / "sources.json",
                *sorted((self.copper.theses / "copper").glob("*.json"))]
        for name, (change, cause, later, lines) in cases.items():
            with self.subTest(name):
                restore = self.restored(*kept)
                try:
                    change()
                    chain_fakes.replace_fcx_acquisition(self.copper, "10q-2026q3")
                    member, row, _ = self.read()
                    self.assertEqual(self.fields(member), ("cannot_verify", "changed", cause, None, later))
                    self.assertEqual(row["waiting"], "; ".join([AWAITING, *lines]))
                finally:
                    restore()
        verified = {"state": "valid", "versions": [{"version": 1, "state": "latest",
                                                    "basis_documents": [{"ref": QUARTERLY, "state": "verified"}]}]}
        not_found = f"The passage {PASSAGE} is not found where it is cited"
        index = event_chain_evidence.THESIS_INDEX_REASON
        for cause, reasons in ((not_found, [not_found, SUPERSEDED]), (index, [SUPERSEDED, index])):
            with self.subTest(cause):
                chain = {"id": "x", "title": "Simulated: a copper chain", "published_on": "2026-11-09",
                         "state": "needs_revalidation", "reasons": reasons, "history": verified,
                         "documents": [{"ref": QUARTERLY, "state": "superseded"}], "approval": {"state": "approved"}}
                member = desk_collect._analysis("chain:x", chain, "/theses/copper/events", "approved")
                self.assertEqual((member["file"], member["note"], member["newer_held"]),
                                 ("changed", cause, SUPERSEDED))
                reads = type("StubReads", (), {"chains": staticmethod(lambda chain=chain: [chain])})()
                [row] = desk_view._copper_rows(reads)
                self.assertEqual(row["waiting"], f"{REVALIDATE}; {LATER_LINE}")

    def test_a_thesis_version_that_differs_from_its_index_cannot_be_verified_on_the_member_and_the_row(self):
        index = event_chain_evidence.THESIS_INDEX_REASON  # The engine's state is evidence_changed; it is a cause.
        chain = {"id": "x", "title": "Simulated: a copper chain", "published_on": "2026-11-09",
                 "state": "evidence_changed", "reasons": [index], "documents": [], "approval": {"state": "approved"}}
        member = desk_collect._analysis("chain:x", chain, "/theses/copper/events", "approved")
        self.assertEqual((member["file"], member["note"], member["evidence_changed"], member["newer_held"]),
                         ("changed", index, None, None))
        reads = type("StubReads", (), {"chains": staticmethod(lambda: [chain])})()
        [row] = desk_view._copper_rows(reads)
        self.assertEqual(row["waiting"], CANNOT_LINE)

    def test_a_thesis_with_no_published_version_is_a_cause_named_in_the_note_never_newer_data(self):
        """The copper chains' read refuses on the Desk while no thesis version is published (event_chain_view, 503), so
        the reason is read here as the engine gives it: a cause for a chain, and for a comparison or the thesis member
        if either ever carried it."""
        item = {"title": "Simulated: a copper analysis", "published_on": "2026-11-09", "state": "unavailable",
                "reasons": [NO_THESIS], "documents": []}
        for ident in ("chain:x", "comparison:x"):
            member = desk_collect._analysis(ident, item, "/p", "approved")
            self.assertEqual((member["file"], member["note"], member["evidence_changed"], member["newer_held"]),
                             ("changed", NO_THESIS, None, None), ident)
            status = desk_freshness.member_status(member, desk_freshness.rule_for(RULES, "analyses", ident),
                                                  date(2026, 11, 11))
            self.assertEqual(status["sentence"], f"Cannot be verified: {NO_THESIS}.", ident)
        subject = {"kind": "thesis", "title": "T", "state": "unavailable", "reasons": [NO_THESIS]}
        published = {"version": 1, "published_on": "2026-11-02"}
        reads = type("StubReads", (), {"thesis": staticmethod(lambda: (published, {})),
                                       "copper": staticmethod(lambda: {"subjects": [subject]}),
                                       "fcx": staticmethod(lambda: [])})()
        thesis = desk_collect._thesis_member(reads)
        self.assertEqual((thesis["file"], thesis["note"], thesis["newer_held"]), ("changed", NO_THESIS, None))

    # ---------------------------------------------------------------- two at once

    def test_a_changed_passage_and_a_missing_document_cannot_be_verified_with_the_change_carried_apart(self):
        self.change_passage()
        fcx_file(self.copper, QUARTERLY.split(":", 1)[1]).unlink()
        missing = DOCUMENT["missing"].format(ref=QUARTERLY)
        member, row, family = self.read()
        self.assertEqual(self.fields(member), ("cannot_verify", "changed", missing, PASSAGE_TEXT, None))
        self.assertEqual(member["sentence"], f"Cannot be verified: {missing}.")
        self.assertEqual(row["waiting"], f"{AWAITING}; {NOT_AVAILABLE}; {CHANGED_LINE}")
        self.assertEqual(family["state"], "cannot_verify")

    def test_a_changed_passage_and_a_later_acquisition_are_evidence_changed_with_the_acquisition_apart(self):
        self.change_passage()
        chain_fakes.replace_fcx_acquisition(self.copper, "10q-2026q3")
        member, row, _ = self.read()
        self.assertEqual(self.fields(member), ("evidence_changed", "verified", None, PASSAGE_TEXT, SUPERSEDED))
        self.assertEqual(member["sentence"], f"Evidence changed: {PASSAGE_TEXT}.")
        # The pinned copy still verifies: the later acquisition follows, as the member carries it.
        self.assertEqual(row["waiting"], f"{AWAITING}; {CHANGED_LINE}; {LATER_LINE}")

    def test_a_chain_whose_evidence_changed_lists_a_newer_thesis_version_after_its_other_later_basis(self):
        self.change_passage()
        self.newer_thesis()
        member, row, _ = self.read()
        self.assertEqual(self.fields(member), ("evidence_changed", "verified", None, PASSAGE_TEXT, THESIS_NEWER))
        self.assertEqual(row["waiting"], f"{AWAITING}; {CHANGED_LINE}; {THESIS_LINE}")
        chain_fakes.replace_fcx_acquisition(self.copper, "10q-2026q3")  # Both later bases, in the member's order.
        member, row, _ = self.read()
        self.assertEqual(self.fields(member),
                         ("evidence_changed", "verified", None, PASSAGE_TEXT, f"{SUPERSEDED}; {THESIS_NEWER}"))
        self.assertEqual(row["waiting"], f"{AWAITING}; {CHANGED_LINE}; {LATER_LINE}; {THESIS_LINE}")

    # ---------------------------------------------------------------- the family

    def test_the_analyses_family_reads_evidence_changed_when_the_copper_chain_is_its_worst_member(self):
        self.change_passage()
        _, _, family = self.read()
        self.assertEqual((family["state"], family["held_state"]),
                         ("evidence_changed", {"state": "evidence_changed", "member": CHAIN}))
        # The comparison cites the same passage and keeps its mapping (a changed record is newer data held); no member
        # but the copper chain holds evidence_changed.
        self.assertEqual({member["id"]: (member["state"], member["evidence_changed"]) for member in family["members"]},
                         {"fuels-note": ("current", None), "thesis:copper": ("newer_held", None),
                          CHAIN: ("evidence_changed", PASSAGE_TEXT), f"comparison:{COMPARISON}": ("newer_held", None)})


if __name__ == "__main__":
    unittest.main()
