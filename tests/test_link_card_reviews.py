"""The owner's review ledger for link cards (link_card_reviews), on SYNTHETIC cards and SYNTHETIC decisions.

Only the owner named in the local owner file may save a decision. verified is allowed only for a sourced affected card;
evidence_checked confirms a hypothesis card's cited evidence and keeps its label; a rejection needs a reason and stays in
the history. Every decision is appended, bound to the exact card revision and its evidence, and a stale revision is a
409 that writes nothing. The export holds every decision of the report, fails when the history cannot be read in full,
and gives identical bytes for the same history.
"""
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import link_card_fakes as fakes
from second_order import link_cards as lc, link_card_reviews as lcr
from second_order.accounts import Identity

HYPOTHESIS, SOURCED = fakes.HYPOTHESIS, fakes.SOURCED
CHECKED = "Checked each cited figure and passage at its locator."
REJECTED = "The second step's share is not about the strait."


class World(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.content, self.records = fakes.write_world(self.root)
        self.owner = lcr.read_owner(self.records)

    def report(self) -> dict:
        return lcr.load(self.content, fakes.ANCHOR_ID, fakes.TRANSMISSION)

    def body(self, card_id: str, decision: str, reason: str = "", **over) -> bytes:
        binding = lcr.binding(self.report(), self.records, card_id)
        return json.dumps(binding | {"decision": decision, "reason": reason} | over).encode("utf-8")

    def save(self, card_id: str, decision: str, reason: str = "", body: bytes | None = None) -> dict:
        body = body if body is not None else self.body(card_id, decision, reason)
        return lcr.save_decision(self.records, self.report(), card_id, body, self.owner, fakes.OWNER_ACCOUNT,
                                lambda: fakes.FIXED)

    def refused(self, status: int, card_id: str, body: bytes, *fragments: str) -> lcr.ReviewRefused:
        with self.assertRaises(lcr.ReviewRefused) as caught:
            lcr.save_decision(self.records, self.report(), card_id, body, self.owner, fakes.OWNER_ACCOUNT,
                             lambda: fakes.FIXED)
        self.assertEqual(caught.exception.status, status, str(caught.exception))
        for fragment in fragments:
            self.assertIn(fragment, str(caught.exception))
        return caught.exception

    def files(self) -> list[str]:
        folder = self.records / fakes.ANCHOR_ID / "decisions"
        return sorted(path.name for path in folder.iterdir()) if folder.is_dir() else []

    def record_path(self, number: int) -> Path:
        return self.records / fakes.ANCHOR_ID / "decisions" / f"{number:06d}.json"

    def rewrite(self, number: int, change, recompute: bool = True) -> None:
        """Change a saved record on disk; with ``recompute`` its content id is recomputed, as a careful forger would."""
        path = self.record_path(number)
        record = json.loads(path.read_text(encoding="utf-8"))
        change(record)
        if recompute:
            record["decision_id"] = lcr.decision_id(record)
        path.write_text(json.dumps(record), encoding="utf-8")


class Owner(World):
    def test_the_owner_file_names_one_account_and_its_public_name(self):
        self.assertEqual(self.owner, lcr.Owner(user_id="u-synthetic-owner", public_name="Synthetic Reviewer"))

    def test_a_missing_or_malformed_owner_file_refuses_with_503(self):
        path = self.records / "owner.json"
        for text in (None, "{", '{"user_id": "u-1"}', '{"user_id": "u-1", "public_name": "A", "extra": 1}',
                     '{"user_id": "u-1", "public_name": ""}', '{"user_id": "", "public_name": "A"}',
                     '{"user_id": "u-1", "public_name": " A"}', '{"user_id": "u-1", "public_name": "A\\u0007"}',
                     '{"user_id": "u-1", "user_id": "u-2", "public_name": "A"}', "[]"):
            path.unlink(missing_ok=True)
            if text is not None:
                path.write_text(text, encoding="utf-8")
            with self.subTest(text=text), self.assertRaises(lcr.ReviewRefused) as caught:
                lcr.read_owner(self.records)
            self.assertEqual(caught.exception.status, 503)
            self.assertIn("owner.json", str(caught.exception))

    def test_only_the_signed_in_owner_may_save(self):
        owner = Identity("u-synthetic-owner", "synthetic-owner", "Owner (synthetic)", "admin")
        other = Identity("u-other-admin", "other-admin", "Other (synthetic)", "admin")
        self.assertEqual(lcr.check_owner(self.records, owner, accounts_enabled=True), self.owner)
        for identity, enabled, status in ((other, True, 403), (owner, False, 503), (None, True, 403)):
            with self.subTest(identity=identity, enabled=enabled), self.assertRaises(lcr.ReviewRefused) as caught:
                lcr.check_owner(self.records, identity, accounts_enabled=enabled)
            self.assertEqual(caught.exception.status, status)


class Saves(World):
    def test_evidence_checked_on_a_hypothesis_is_bound_to_the_revision_and_keeps_the_label(self):
        report = self.report()
        raw = report["cards"][HYPOTHESIS][-1]
        record = self.save(HYPOTHESIS, "evidence_checked", CHECKED)
        self.assertEqual(self.files(), ["000001.json"])
        self.assertEqual(record["card"], {"id": HYPOTHESIS, "version": 1, "sha256": lc.card_sha256(raw)})
        self.assertEqual(record["label"], "may_be_affected")
        self.assertEqual(record["decision"], "evidence_checked")
        self.assertEqual(record["evidence"], lcr.evidence_of(raw))
        self.assertEqual([item["id"] for item in record["evidence"]["items"]],
                         [item["id"] for item in raw["figures"] + raw["passages"]])
        self.assertEqual((record["sequence"], record["previous_decision_id"], record["supersedes"]), (1, None, None))
        self.assertEqual(record["reviewer"], {"public_name": "Synthetic Reviewer"})
        self.assertEqual(record["account"], fakes.OWNER_ACCOUNT)
        self.assertEqual(record["decided_at"], "2026-12-06T09:00:00+00:00")
        self.assertEqual(record["decision_id"], lcr.decision_id(record))
        self.assertEqual(json.loads(self.record_path(1).read_text(encoding="utf-8")), record)
        # The card file itself is untouched: the label stays the assistant's, the decision lives in the ledger.
        self.assertEqual(self.report()["cards"][HYPOTHESIS][-1]["effect_state"], "may_be_affected")

    def test_verified_is_refused_on_a_hypothesis(self):
        self.refused(422, HYPOTHESIS, self.body(HYPOTHESIS, "verified", CHECKED), "verified", "may_be_affected")
        self.assertEqual(self.files(), [])

    def test_verified_is_allowed_on_a_sourced_affected_card(self):
        record = self.save(SOURCED, "verified", CHECKED)
        self.assertEqual((record["decision"], record["label"]), ("verified", "affected"))

    def test_evidence_checked_is_for_hypotheses_only(self):
        self.refused(422, SOURCED, self.body(SOURCED, "evidence_checked"), "evidence_checked", "affected")
        self.assertEqual(self.files(), [])

    def test_a_rejection_needs_a_reason_and_stays_in_the_history(self):
        for reason in ("", "   \n "):
            self.refused(422, HYPOTHESIS, self.body(HYPOTHESIS, "rejected", reason), "reason")
        self.assertEqual(self.files(), [])
        rejected = self.save(HYPOTHESIS, "rejected", f"  {REJECTED}  ")
        self.assertEqual(rejected["reason"], REJECTED)
        later = self.save(HYPOTHESIS, "evidence_checked", CHECKED)
        self.assertEqual(later["supersedes"], rejected["decision_id"])
        past = lcr.history(self.records, self.report())
        self.assertEqual([item["decision"] for item in past], ["rejected", "evidence_checked"])

    def test_a_malformed_body_is_refused_with_422(self):
        good = json.loads(self.body(HYPOTHESIS, "evidence_checked"))
        for body in (b"[]", b"{", json.dumps(good | {"extra": 1}).encode(),
                     json.dumps({k: v for k, v in good.items() if k != "reason"}).encode(),
                     json.dumps(good | {"decision": "approved"}).encode(),
                     json.dumps(good | {"reason": 3}).encode(),
                     json.dumps(good | {"reason": "x" * 1001}).encode(),
                     json.dumps(good | {"reason": "bell \u0007"}).encode(),
                     json.dumps(good | {"card_version": "1"}).encode()):
            with self.subTest(body=body[:60]):
                self.refused(422, HYPOTHESIS, body)
        self.assertEqual(self.files(), [])

    def test_an_unknown_card_is_404(self):
        self.refused(404, "no-such-card", self.body(HYPOTHESIS, "evidence_checked"))

    def test_a_stale_revision_is_a_409_that_writes_nothing(self):
        loaded = self.body(HYPOTHESIS, "evidence_checked", CHECKED)
        fakes.publish_next(self.content, HYPOTHESIS)
        refusal = self.refused(409, HYPOTHESIS, loaded, "revision 2")
        self.assertIsNone(refusal.latest)
        self.assertEqual(self.files(), [])
        stale_sha = json.loads(loaded) | json.loads(self.body(HYPOTHESIS, "evidence_checked"))
        stale_sha["card_sha256"] = json.loads(loaded)["card_sha256"]
        self.refused(409, HYPOTHESIS, json.dumps(stale_sha).encode())
        self.assertEqual(self.files(), [])
        self.assertEqual(self.save(HYPOTHESIS, "evidence_checked", CHECKED)["card"]["version"], 2)

    def test_stale_evidence_is_a_409(self):
        body = json.loads(self.body(HYPOTHESIS, "evidence_checked")) | {"evidence_sha256": "0" * 64}
        self.refused(409, HYPOTHESIS, json.dumps(body).encode(), "evidence")
        self.assertEqual(self.files(), [])

    def test_a_decision_that_does_not_follow_the_latest_one_is_a_409(self):
        first_body = self.body(HYPOTHESIS, "evidence_checked", CHECKED)
        first = self.save(HYPOTHESIS, "evidence_checked", CHECKED, body=first_body)
        second = self.save(HYPOTHESIS, "rejected", REJECTED)
        stale = json.loads(self.body(HYPOTHESIS, "evidence_checked")) | {"supersedes": first["decision_id"]}
        refusal = self.refused(409, HYPOTHESIS, json.dumps(stale).encode(), "newer decision")
        self.assertEqual(refusal.latest, second["decision_id"])
        self.refused(409, HYPOTHESIS, first_body)  # The first page's body again: its supersedes is null.
        self.assertEqual(self.files(), ["000001.json", "000002.json"])

    def test_an_identical_decision_on_the_same_revision_is_refused(self):
        self.save(HYPOTHESIS, "evidence_checked", CHECKED)
        self.refused(422, HYPOTHESIS, self.body(HYPOTHESIS, "evidence_checked", CHECKED), "identical")

    def test_both_cards_share_one_ledger(self):
        a = self.save(HYPOTHESIS, "evidence_checked", CHECKED)
        b = self.save(SOURCED, "verified", CHECKED)
        c = self.save(HYPOTHESIS, "rejected", REJECTED)
        self.assertEqual([r["sequence"] for r in (a, b, c)], [1, 2, 3])
        self.assertEqual([r["previous_decision_id"] for r in (a, b, c)], [None, a["decision_id"], b["decision_id"]])
        self.assertEqual([r["supersedes"] for r in (a, b, c)], [None, None, a["decision_id"]])

    def test_a_racing_writer_is_a_409(self):
        body = self.body(HYPOTHESIS, "evidence_checked", CHECKED)
        self.save(SOURCED, "verified", CHECKED)
        with mock.patch.object(lcr, "history", return_value=[]):
            refusal = self.refused(409, HYPOTHESIS, body, "same time")
        self.assertEqual(self.files(), ["000001.json"])
        self.assertIsNone(refusal.latest)


class History(World):
    def saved_three(self):
        self.save(HYPOTHESIS, "evidence_checked", CHECKED)
        self.save(SOURCED, "verified", CHECKED)
        self.save(HYPOTHESIS, "rejected", REJECTED)

    def unreadable(self, *fragments: str) -> None:
        for call in (lambda: lcr.history(self.records, self.report()), lambda: lcr.export(self.report(), self.records),
                     lambda: self.save(SOURCED, "rejected", REJECTED)):
            with self.assertRaises(lcr.ReviewRefused) as caught:
                call()
            self.assertEqual(caught.exception.status, 500)
            for fragment in fragments:
                self.assertIn(fragment, str(caught.exception))

    def test_a_valid_history_reads_in_order(self):
        self.saved_three()
        self.assertEqual([r["sequence"] for r in lcr.history(self.records, self.report())], [1, 2, 3])

    def test_an_edited_record_breaks_the_history(self):
        self.saved_three()
        self.rewrite(2, lambda r: r.update(reason="Edited later."), recompute=False)
        self.unreadable("record 2")

    def test_a_forged_record_with_a_recomputed_id_still_breaks_the_chain(self):
        self.saved_three()
        self.rewrite(2, lambda r: r.update(reason="Edited later."))
        self.unreadable("record 3")

    def test_a_missing_record_breaks_the_history(self):
        self.saved_three()
        self.record_path(2).unlink()
        self.unreadable("000003.json")

    def test_a_stray_file_breaks_the_history(self):
        self.saved_three()
        (self.records / fakes.ANCHOR_ID / "decisions" / "notes.txt").write_text("x", encoding="utf-8")
        self.unreadable("notes.txt")

    def test_a_record_that_is_not_strict_json_breaks_the_history(self):
        self.saved_three()
        self.record_path(3).write_text('{"a": 1, "a": 2}', encoding="utf-8")
        self.unreadable("record 3")

    def test_a_record_naming_a_revision_that_is_not_published_breaks_the_history(self):
        self.save(HYPOTHESIS, "evidence_checked", CHECKED)
        self.rewrite(1, lambda r: r["card"].update(version=2))
        self.unreadable("record 1")

    def test_a_record_whose_label_or_evidence_differs_from_its_revision_breaks_the_history(self):
        for change in (lambda r: r.update(label="affected"),
                       lambda r: r["evidence"].update(sha256="0" * 64),
                       lambda r: r.update(decision="verified"),
                       lambda r: r.update(decision="rejected", reason=""),
                       lambda r: r.update(account={"user_id": "", "username": "x"}),
                       lambda r: r.update(reviewer={"public_name": ""})):
            shutil.rmtree(self.records / fakes.ANCHOR_ID, ignore_errors=True)
            self.save(HYPOTHESIS, "evidence_checked", CHECKED)
            self.rewrite(1, change)
            with self.subTest(change=change):
                self.unreadable("record 1")

    def test_a_record_of_another_report_breaks_the_history(self):
        self.save(HYPOTHESIS, "evidence_checked", CHECKED)
        self.rewrite(1, lambda r: r.update(anchor_id="other-report"))
        self.unreadable("record 1")


class Export(World):
    def full_history(self) -> list[dict]:
        """Both cards and two revisions of one: a check, a rejection superseding it, a verification of the other card,
        then a check of the hypothesis card's second revision."""
        saved = [self.save(HYPOTHESIS, "evidence_checked", CHECKED), self.save(HYPOTHESIS, "rejected", REJECTED),
                 self.save(SOURCED, "verified", CHECKED)]
        fakes.publish_next(self.content, HYPOTHESIS)
        saved.append(self.save(HYPOTHESIS, "evidence_checked", CHECKED))
        return saved

    def test_the_export_holds_every_decision_of_the_report(self):
        saved = self.full_history()
        data = lcr.export(self.report(), self.records)
        self.assertEqual(data["export_version"], "link-card-review-export-0.1")
        self.assertEqual(data["anchor"], fakes.ANCHOR)
        self.assertEqual(data["decision_count"], 4)
        self.assertEqual(data["last_decision_id"], saved[-1]["decision_id"])
        decisions = data["decisions"]
        self.assertEqual([d["decision_id"] for d in decisions], [r["decision_id"] for r in saved])
        self.assertEqual([(d["card"]["id"], d["card"]["version"], d["decision"]) for d in decisions],
                         [(HYPOTHESIS, 1, "evidence_checked"), (HYPOTHESIS, 1, "rejected"), (SOURCED, 1, "verified"),
                          (HYPOTHESIS, 2, "evidence_checked")])
        self.assertEqual([d["superseded_by"] for d in decisions],
                         [saved[1]["decision_id"], saved[3]["decision_id"], None, None])
        self.assertEqual(decisions[1]["reason"], REJECTED)
        self.assertEqual(decisions[0]["card"]["title"], "A synthetic hypothesis card")
        self.assertEqual(decisions[3]["evidence"], saved[3]["evidence"])
        self.assertEqual(set(decisions[0]), {"decision_id", "sequence", "previous_decision_id", "card", "label",
                                             "evidence", "decision", "reason", "supersedes", "superseded_by",
                                             "reviewer", "decided_at"})

    def test_the_export_names_the_public_reviewer_and_no_account(self):
        self.full_history()
        text = lcr.export_bytes(self.content, self.records, fakes.ANCHOR_ID, fakes.TRANSMISSION).decode("utf-8")
        self.assertIn('"public_name": "Synthetic Reviewer"', text)
        for internal in ("u-synthetic-owner", "synthetic-owner", '"account"', "user_id", "username"):
            self.assertNotIn(internal, text)

    def test_repeated_exports_of_the_same_history_are_identical_bytes(self):
        self.full_history()
        first = lcr.export_bytes(self.content, self.records, fakes.ANCHOR_ID, fakes.TRANSMISSION)
        (self.records / "owner.json").unlink()  # The export reads the history only, never the owner file.
        second = lcr.export_bytes(self.content, self.records, fakes.ANCHOR_ID, fakes.TRANSMISSION)
        self.assertEqual(first, second)
        self.assertTrue(first.endswith(b"}\n") and b"\r" not in first)
        self.assertEqual(json.loads(first), lcr.export(self.report(), self.records))

    def test_the_export_fails_when_the_history_cannot_be_read_in_full(self):
        self.full_history()
        self.record_path(2).unlink()
        with self.assertRaises(lcr.ReviewRefused) as caught:
            lcr.export_bytes(self.content, self.records, fakes.ANCHOR_ID, fakes.TRANSMISSION)
        self.assertEqual(caught.exception.status, 500)

    def test_an_empty_history_exports_no_decisions(self):
        data = lcr.export(self.report(), self.records)
        self.assertEqual((data["decision_count"], data["decisions"], data["last_decision_id"]), (0, [], None))

    def test_an_unknown_report_is_refused(self):
        for anchor in ("no-such-report", "../content", "Unctad"):
            with self.subTest(anchor=anchor), self.assertRaises(lcr.ReviewRefused) as caught:
                lcr.export_bytes(self.content, self.records, anchor, fakes.TRANSMISSION)
            self.assertEqual(caught.exception.status, 404)


class View(World):
    def test_the_view_shows_each_card_with_its_binding_allowed_decisions_and_states(self):
        first = self.save(HYPOTHESIS, "evidence_checked", CHECKED)
        second = self.save(HYPOTHESIS, "rejected", REJECTED)
        fakes.publish_next(self.content, HYPOTHESIS)
        view = lcr.view(self.report(), self.records, {"can_save": True, "public_name": "Synthetic Reviewer",
                                                    "problem": None})
        self.assertEqual(view["view_version"], "link-card-review-view-0.1")
        self.assertEqual([c["id"] for c in view["cards"]], [HYPOTHESIS, SOURCED])
        hypothesis, sourced = view["cards"]
        self.assertEqual(hypothesis["allowed"], ["evidence_checked", "rejected"])
        self.assertEqual(sourced["allowed"], ["verified", "rejected"])
        self.assertEqual([r["version"] for r in hypothesis["revisions"]], [1, 2])
        self.assertEqual(hypothesis["card"]["version"], 2)
        self.assertEqual(hypothesis["binding"], lcr.binding(self.report(), self.records, HYPOTHESIS))
        self.assertEqual(hypothesis["binding"]["supersedes"], second["decision_id"])
        self.assertEqual([(d["decision_id"], d["state"]) for d in hypothesis["decisions"]],
                         [(first["decision_id"], "superseded"), (second["decision_id"], "earlier_revision")])
        self.assertEqual(sourced["decisions"], [])
        self.assertEqual(view["history"], {"state": "valid", "problem": None, "decisions": 2})
        self.assertNotIn("u-synthetic-owner", json.dumps(view))

    def test_an_unreadable_history_is_shown_as_invalid_without_decisions(self):
        self.save(HYPOTHESIS, "evidence_checked", CHECKED)
        self.rewrite(1, lambda r: r.update(reason="Edited later."), recompute=False)
        view = lcr.view(self.report(), self.records, {"can_save": True, "public_name": None, "problem": None})
        self.assertEqual(view["history"]["state"], "invalid")
        self.assertIn("record 1", view["history"]["problem"])
        self.assertTrue(all(card["decisions"] == [] and card["binding"]["supersedes"] is None
                            for card in view["cards"]))


class Crash(BaseException):
    """A save stopped from outside, as when the process is killed: no handler of the save runs."""


class Completeness(World):
    """The ledger head (head.json) names the last committed decision, so a lost last or only decision, a lost head and a
    save interrupted between its record and its head are each detected, shown as an error and refused for saving and
    export; a new, empty ledger stays valid."""

    def head_path(self) -> Path:
        return self.records / fakes.ANCHOR_ID / "head.json"

    def refused_everywhere(self, body: bytes, *fragments: str) -> None:
        """The view shows the error without decisions; history, a save and the export are refused with 500, and the
        refused save writes nothing."""
        before = self.files()
        view = lcr.view(self.report(), self.records, {"can_save": True, "public_name": None, "problem": None})
        self.assertEqual(view["history"]["state"], "invalid")
        self.assertTrue(all(card["decisions"] == [] for card in view["cards"]))
        for fragment in fragments:
            self.assertIn(fragment, view["history"]["problem"])
        for call in (lambda: lcr.history(self.records, self.report()),
                     lambda: lcr.export_bytes(self.content, self.records, fakes.ANCHOR_ID, fakes.TRANSMISSION),
                     lambda: self.save(SOURCED, "rejected", REJECTED, body=body)):
            with self.assertRaises(lcr.ReviewRefused) as caught:
                call()
            self.assertEqual(caught.exception.status, 500)
            for fragment in fragments:
                self.assertIn(fragment, caught.exception.message)
        self.assertEqual(self.files(), before)

    def test_a_new_empty_ledger_is_valid_and_its_first_save_writes_the_head(self):
        self.assertFalse((self.records / fakes.ANCHOR_ID).exists())
        self.assertEqual(lcr.history(self.records, self.report()), [])
        self.assertEqual(lcr.export(self.report(), self.records)["decision_count"], 0)
        first = self.save(HYPOTHESIS, "evidence_checked", CHECKED)
        self.assertEqual(json.loads(self.head_path().read_text(encoding="utf-8")),
                         {"head_version": "link-card-review-head-0.1", "anchor_id": fakes.ANCHOR_ID, "sequence": 1,
                          "decision_id": first["decision_id"]})
        second = self.save(HYPOTHESIS, "rejected", REJECTED)
        self.assertEqual(json.loads(self.head_path().read_text(encoding="utf-8"))["decision_id"],
                         second["decision_id"])

    def test_the_loss_of_the_last_decision_is_detected(self):
        self.save(HYPOTHESIS, "evidence_checked", CHECKED)
        self.save(HYPOTHESIS, "rejected", REJECTED)
        self.save(SOURCED, "verified", CHECKED)
        body = self.body(SOURCED, "rejected", REJECTED)
        self.record_path(3).unlink()
        self.refused_everywhere(body, "names 3 decisions", "2 are saved")

    def test_the_loss_of_the_only_decision_is_detected(self):
        self.save(HYPOTHESIS, "rejected", REJECTED)
        body = self.body(SOURCED, "rejected", REJECTED)
        self.record_path(1).unlink()
        self.refused_everywhere(body, "names 1 decisions", "0 are saved")
        shutil.rmtree(self.records / fakes.ANCHOR_ID / "decisions")
        self.refused_everywhere(body, "names 1 decisions", "0 are saved")

    def test_a_lost_or_unreadable_head_is_detected(self):
        self.save(HYPOTHESIS, "evidence_checked", CHECKED)
        body = self.body(SOURCED, "rejected", REJECTED)
        self.head_path().unlink()
        self.refused_everywhere(body, "head.json is missing")
        self.head_path().write_text("{", encoding="utf-8")
        self.refused_everywhere(body, "head.json cannot be read")

    def test_a_head_that_names_another_last_decision_is_detected(self):
        first = self.save(HYPOTHESIS, "evidence_checked", CHECKED)
        self.save(HYPOTHESIS, "rejected", REJECTED)
        body = self.body(SOURCED, "rejected", REJECTED)
        head = json.loads(self.head_path().read_text(encoding="utf-8"))
        self.head_path().write_text(json.dumps(head | {"decision_id": first["decision_id"]}), encoding="utf-8")
        self.refused_everywhere(body, "another last decision")

    def test_a_save_interrupted_before_its_record_is_complete_saves_nothing(self):
        self.save(HYPOTHESIS, "evidence_checked", CHECKED)
        with mock.patch.object(lcr, "write_exclusively", side_effect=Crash), self.assertRaises(Crash):
            self.save(SOURCED, "verified", CHECKED)
        # A half-written temporary file, as a killed writer leaves it, is never read as a decision.
        (self.records / fakes.ANCHOR_ID / "decisions" / ".tmp-0123abcd").write_bytes(b'{"record_version": "hor')
        self.assertEqual(len(lcr.history(self.records, self.report())), 1)
        self.assertEqual(lcr.export(self.report(), self.records)["decision_count"], 1)
        self.assertEqual(self.save(SOURCED, "verified", CHECKED)["sequence"], 2)

    def test_a_save_interrupted_between_its_record_and_its_head_is_refused_everywhere(self):
        self.save(HYPOTHESIS, "evidence_checked", CHECKED)
        body = self.body(SOURCED, "rejected", REJECTED)
        with mock.patch.object(lcr, "_write_head", side_effect=Crash), self.assertRaises(Crash):
            self.save(SOURCED, "verified", CHECKED)
        self.assertEqual(self.files(), ["000001.json", "000002.json"])
        self.refused_everywhere(body, "decision 2 is saved but not in the ledger head")

    def test_a_head_that_cannot_be_written_takes_its_record_back(self):
        self.save(HYPOTHESIS, "evidence_checked", CHECKED)
        with mock.patch.object(lcr, "_write_head", side_effect=PermissionError("synthetic")):
            refusal = self.refused(500, SOURCED, self.body(SOURCED, "verified", CHECKED), "nothing was saved")
        self.assertIsNone(refusal.latest)
        self.assertEqual(self.files(), ["000001.json"])
        self.assertEqual(len(lcr.history(self.records, self.report())), 1)
        self.assertEqual(self.save(SOURCED, "verified", CHECKED)["sequence"], 2)

    def test_a_whole_ledger_still_exports_every_decision(self):
        saved = [self.save(HYPOTHESIS, "evidence_checked", CHECKED), self.save(HYPOTHESIS, "rejected", REJECTED),
                 self.save(SOURCED, "verified", CHECKED), self.save(HYPOTHESIS, "evidence_checked", "")]
        data = lcr.export(self.report(), self.records)
        self.assertEqual([d["decision_id"] for d in data["decisions"]], [r["decision_id"] for r in saved])
        self.assertEqual([d["decision"] for d in data["decisions"]],
                         ["evidence_checked", "rejected", "verified", "evidence_checked"])
        self.assertEqual([d["superseded_by"] for d in data["decisions"]],
                         [saved[1]["decision_id"], saved[3]["decision_id"], None, None])


if __name__ == "__main__":
    unittest.main()
