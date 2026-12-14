"""Reviews and readings of a general chain (spec 6.1, 6.2, 6.4, 6.5) on a SYNTHETIC world (chain_fakes.write_world).
A reading is bound to the basis its page showed: the save carries the basis_id the server issued, anything that changed
since is a 409 and nothing is written, and the record keeps the server's basis, never the client's. Every owner value
here is a marked test value."""
from datetime import date, datetime, timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import chain_fakes  # noqa: E402
import event_chain_fakes  # noqa: E402
import fuels_fakes  # noqa: E402
from market_fakes import Clock, fill_inbox  # noqa: E402
from second_order import chain_basis, chain_compare, chain_pin, chain_records, inbox_archive  # noqa: E402
from second_order.event_chain_records import RecordRefused  # noqa: E402
from test_chain_pin import CHAIN, EIA, LATER_EXCERPT, fuels_version, metals_version  # noqa: E402
from test_event_inbox import EIA as EIA_FEED, eia_item, eia_rss  # noqa: E402

EARLY = datetime(2026, 11, 5, 14, tzinfo=timezone.utc)
BEHIND = {"brent": date(2026, 11, 2), "gasoline": date(2026, 11, 2), "diesel": date(2026, 11, 2)}
LATER = datetime(2026, 11, 7, 14, tzinfo=timezone.utc)
SAVED = datetime(2026, 11, 8, 9, tzinfo=timezone.utc)
ACCOUNT = {"user_id": "u-1", "username": "owner-test"}
APPROVAL = "ab" * 32
OTHER_APPROVAL = "cd" * 32
TEST = "TEST VALUE, not the owner's view: "
LINE = TEST + "the first exposure looks stronger to me"
FUELS_EXPOSURES = ["cargo-owners", "fixed-carriers"]


def clock() -> datetime:
    return SAVED


def request_id(n: int = 1) -> str:
    return f"{n:032x}"


def judgments(exposures: list[str], short: str = "holds", long: str = "offset") -> dict:
    return {ident: {"short_term": short, "long_term": long} for ident in exposures}


class World(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folders = chain_fakes.write_world(Path(tmp.name))
        self.records = Path(self.folders.records)

    def pinned(self, version: dict | None = None) -> dict:
        version = version or fuels_version()
        return {**version, "pin": chain_pin.pin(version, self.folders), "sha256": "12" * 32}

    def current(self, version: dict, approval_id: str | None = APPROVAL) -> dict:
        now = chain_compare.held_now(version, self.folders)
        state = chain_compare.chain_state(version, now)
        basis = chain_basis.basis(version, now, approval_id)
        return {"id": version["id"], "version": version["version"], "sha256": version["sha256"],
                "pin_sha256": "34" * 32, "state": state["state"], "reasons": state["reasons"],
                "approval_id": approval_id,
                "exposures": [link["id"] for link in version["links"] if link["kind"] == "exposure"],
                "basis": basis, "basis_id": chain_basis.basis_id(basis), "horizon": {"days": 90},
                "quotes": [], "allowed": "", "steps": len(version["links"])}

    def reading_body(self, current: dict, parent: str | None = None, **changes) -> bytes:
        body = {"request_id": request_id(), "parent_reading_id": parent, "chain_sha256": current["sha256"],
                "approval_id": current["approval_id"], "basis_id": current["basis_id"],
                "judgments": judgments(current["exposures"]), "line": LINE}
        body.update(changes)
        return json.dumps(body).encode("utf-8")

    def review_body(self, current: dict, parent: str | None = None, **changes) -> bytes:
        body = {"request_id": request_id(), "parent_review_id": parent, "chain_sha256": current["sha256"],
                "status": "needs_revision", "notes": TEST + "notes"}
        body.update(changes)
        return json.dumps(body).encode("utf-8")

    def read(self, current: dict, body: bytes) -> dict:
        return chain_records.save_reading(self.records, current, body, ACCOUNT, clock)

    def files(self) -> list[str]:
        return sorted(path.relative_to(self.records).as_posix() for path in self.records.rglob("*") if path.is_file())

    def refused(self, status: int, call, *args) -> RecordRefused:
        with self.assertRaises(RecordRefused) as caught:
            call(*args)
        self.assertEqual(caught.exception.status, status)
        return caught.exception

    def third_entry_feeds(self) -> dict:
        answers = chain_fakes.world_feeds()
        body = eia_rss([eia_item(1, chain_fakes.WORLD_TITLE, chain_fakes.WORLD_LINK, description=chain_fakes.WORLD_EXCERPT),
                        eia_item(2, chain_fakes.OTHER_TITLE, chain_fakes.OTHER_LINK, description=chain_fakes.OTHER_EXCERPT),
                        eia_item(3, "Simulated: a third entry arrived", "https://www.eia.gov/todayinenergy/detail.php?id=90003",
                                 pub="Fri, 06 Nov 2026  09:00:00 EST")])
        answers[EIA_FEED] = [(200, body)]
        return answers

    def assert_basis_changed(self, version: dict, change, kind: str) -> None:
        """A reading is saved, then the world changes: a save on the old basis (parent: that reading) is 409, nothing
        is written, and the change is still listed against the reading that was saved."""
        old = self.current(version)
        reading = self.read(old, self.reading_body(old))
        change()
        new = self.current(version)
        self.assertNotEqual(new["basis_id"], old["basis_id"])
        body = self.reading_body(old, parent=reading["reading_id"], request_id=request_id(2), line=LINE + " again")
        error = self.refused(409, self.read, new, body)
        self.assertEqual(error.message, chain_records.BASIS_CHANGED)
        self.assertEqual(chain_records.history(self.records, "readings", version["id"]), [reading])
        self.assertEqual(self.files(), [f"readings/{version['id']}/000001.json"])
        now = chain_compare.held_now(version, self.folders)
        got = chain_basis.since(reading["seen"], new["basis"], now, "reading", pinned=chain_basis.pinned_basis(version))
        self.assertIn(kind, [item["kind"] for item in got["items"]])


class ReadingBasisTests(World):
    def test_a_reading_records_the_servers_basis_as_seen(self):
        current = self.current(self.pinned())
        record = self.read(current, self.reading_body(current))
        self.assertEqual(record["seen"], current["basis"])
        self.assertEqual(record["basis_id"], current["basis_id"])
        self.assertEqual(chain_basis.basis_id(record["seen"]), record["basis_id"])
        self.assertEqual((record["record_version"], record["sequence"], record["parent_reading_id"]),
                         ("event-chain-reading-0.2", 1, None))
        self.assertEqual(record["chain"], {"id": CHAIN, "version": 1, "sha256": "12" * 32})
        self.assertEqual((record["approval_id"], record["horizon"], record["line"], record["account"]),
                         (APPROVAL, {"days": 90}, LINE, ACCOUNT))
        self.assertEqual(record["judgments"], judgments(FUELS_EXPOSURES))
        self.assertEqual(self.files(), [f"readings/{CHAIN}/000001.json"])
        self.assertEqual(chain_records.history(self.records, "readings", CHAIN), [record])

    def test_a_reading_on_an_earlier_basis_after_a_new_snapshot_is_409(self):
        self.assert_basis_changed(self.pinned(), lambda: fuels_fakes.write_snapshot(
            self.folders.snapshots, retrieved=LATER), "prices")

    def test_a_reading_on_an_earlier_basis_after_a_later_entry_version_is_409(self):
        self.assert_basis_changed(self.pinned(), lambda: fill_inbox(
            self.folders.inbox, chain_fakes.world_feeds(excerpt=LATER_EXCERPT), Clock(LATER)), "entry")

    def test_a_reading_on_an_earlier_basis_after_a_later_document_acquisition_is_409(self):
        self.assert_basis_changed(self.pinned(metals_version()), lambda: event_chain_fakes.replace_fcx_acquisition(
            self.folders.copper), "document")

    def test_a_reading_on_an_earlier_basis_after_a_new_watched_entry_is_409(self):
        self.assert_basis_changed(self.pinned(), lambda: fill_inbox(
            self.folders.inbox, self.third_entry_feeds(), Clock(LATER)), "watched")

    def test_a_reading_after_a_basis_change_follows_a_reload_with_a_new_record(self):
        version = self.pinned()
        old = self.current(version)
        fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)
        new = self.current(version)
        self.refused(409, self.read, new, self.reading_body(old))
        record = self.read(new, self.reading_body(new))
        self.assertEqual(record["seen"], new["basis"])

    def test_a_reading_without_an_approval_is_409(self):
        current = self.current(self.pinned(), approval_id=None)
        error = self.refused(409, self.read, current, self.reading_body(current, approval_id=APPROVAL))
        self.assertEqual(error.message, chain_records.NO_APPROVAL)
        self.refused(409, self.read, current, self.reading_body(current, approval_id=None))
        self.assertEqual(self.files(), [])

    def test_a_reading_after_the_approval_changed_is_409(self):
        version = self.pinned()
        old = self.current(version, APPROVAL)
        new = self.current(version, OTHER_APPROVAL)
        error = self.refused(409, self.read, new, self.reading_body(old))
        self.assertEqual(error.message, chain_records.NO_APPROVAL)
        self.assertEqual(self.files(), [])

    def test_a_reading_for_another_chain_version_is_409(self):
        current = self.current(self.pinned())
        error = self.refused(409, self.read, current, self.reading_body(current, chain_sha256="99" * 32))
        self.assertEqual(error.message, chain_records.CHAIN_CHANGED)
        self.assertEqual(self.files(), [])

    def test_a_reading_with_an_unreadable_watched_source_saves(self):
        version = self.pinned()
        inbox_archive.archive_path(self.folders.inbox, EIA).write_bytes(b"not json")
        current = self.current(version)
        self.assertEqual(current["basis"]["watch"], [{"source": EIA, "ids": None}])
        self.assertEqual(current["approval_id"], APPROVAL)
        self.assertNotEqual(current["state"], "cannot_verify")
        record = self.read(current, self.reading_body(current))
        self.assertEqual(record["seen"]["watch"], [{"source": EIA, "ids": None}])
        self.assertEqual(record["approval_id"], APPROVAL)


class ReadingContentTests(World):
    def test_a_missing_judgment_is_422(self):
        current = self.current(self.pinned())
        partial = judgments(FUELS_EXPOSURES[:1])
        self.refused(422, self.read, current, self.reading_body(current, judgments=partial))
        half = judgments(FUELS_EXPOSURES)
        del half["cargo-owners"]["long_term"]
        self.refused(422, self.read, current, self.reading_body(current, judgments=half))
        self.assertEqual(self.files(), [])

    def test_a_word_outside_the_list_is_422(self):
        current = self.current(self.pinned())
        for word in ("supports", "", None, 3):
            bad = judgments(FUELS_EXPOSURES)
            bad["cargo-owners"]["short_term"] = word
            self.refused(422, self.read, current, self.reading_body(current, judgments=bad))
        self.assertEqual(self.files(), [])

    def test_a_judgment_for_a_link_that_is_not_an_exposure_is_422(self):
        current = self.current(self.pinned())
        for extra in ("producers", "basket", "nowhere"):
            self.refused(422, self.read, current,
                         self.reading_body(current, judgments=judgments(FUELS_EXPOSURES + [extra])))
        self.assertEqual(self.files(), [])

    def test_the_body_and_request_id_are_checked_first(self):
        current = self.current(self.pinned())
        self.refused(422, self.read, current, b"{}")
        self.refused(422, self.read, current, self.reading_body(current, request_id="ABC"))
        self.refused(422, self.read, current, self.reading_body(current, request_id=request_id(255).upper()))
        self.refused(422, self.read, current, self.reading_body(current, request_id=7))

    def test_an_identical_reading_is_refused_while_the_basis_is_the_same(self):
        current = self.current(self.pinned())
        first = self.read(current, self.reading_body(current))
        error = self.refused(422, self.read, current,
                             self.reading_body(current, parent=first["reading_id"], request_id=request_id(2)))
        self.assertIn("identical", error.message)
        self.assertEqual(len(self.files()), 1)

    def test_the_same_reading_on_a_new_basis_is_a_new_record(self):
        version = self.pinned()
        current = self.current(version)
        first = self.read(current, self.reading_body(current))
        fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)
        new = self.current(version)
        second = self.read(new, self.reading_body(new, parent=first["reading_id"], request_id=request_id(2)))
        self.assertEqual((second["sequence"], second["parent_reading_id"]), (2, first["reading_id"]))
        self.assertNotEqual(second["basis_id"], first["basis_id"])
        self.assertEqual(len(chain_records.history(self.records, "readings", CHAIN)), 2)

    def test_a_stale_parent_is_409_with_the_latest(self):
        current = self.current(self.pinned())
        first = self.read(current, self.reading_body(current))
        error = self.refused(409, self.read, current, self.reading_body(current, request_id=request_id(2)))
        self.assertEqual(error.message, chain_records.STALE.format(kind="reading"))
        self.assertEqual(error.latest, first["reading_id"])
        self.assertEqual(len(self.files()), 1)

    def test_a_hebrew_line_naming_step_three_is_accepted(self):
        current = self.current(self.pinned())
        line = TEST + "בשלב 3 הנתונים נראים לי חזקים יותר"
        record = self.read(current, self.reading_body(current, line=line))
        self.assertEqual(record["line"], line)
        raw = (self.records / "readings" / CHAIN / "000001.json").read_bytes().decode("utf-8")
        self.assertIn("בשלב 3", raw)

    def test_a_figure_the_page_did_not_show_is_422(self):
        current = self.current(self.pinned())
        self.refused(422, self.read, current, self.reading_body(current, line=TEST + "it will reach 97 soon"))
        self.assertEqual(self.files(), [])

    def test_a_body_that_names_what_was_seen_is_422(self):
        current = self.current(self.pinned())
        for key in ("seen", "basis"):
            body = json.loads(self.reading_body(current))
            body[key] = {**current["basis"], "snapshot": "ee" * 32}
            self.refused(422, self.read, current, json.dumps(body).encode("utf-8"))
        self.assertEqual(self.files(), [])

    def test_a_record_that_history_would_not_read_is_never_written(self):
        current = self.current(self.pinned())
        for key, value in (("horizon", "90 days"), ("pin_sha256", "x")):
            bad = {**current, key: value}
            if key == "horizon":
                self.refused(500, self.read, bad, self.reading_body(bad))
            else:
                self.refused(500, chain_records.save_review, self.records, bad, self.review_body(bad), ACCOUNT, clock)
        self.assertEqual(self.files(), [])

    def test_two_saves_racing_on_one_parent_write_one_record(self):
        current = self.current(self.pinned())
        first_body = self.reading_body(current)
        second_body = self.reading_body(current, request_id=request_id(2), line=LINE + " too")
        self.read(current, first_body)
        real = chain_records.history
        calls = []

        def stale_once(*args, **kwargs):  # The second request read its history before the first one was written.
            calls.append(1)
            return [] if len(calls) == 1 else real(*args, **kwargs)

        with mock.patch.object(chain_records, "history", stale_once):
            error = self.refused(409, self.read, current, second_body)
        self.assertEqual(error.message, chain_records.RACE)
        first = json.loads((self.records / "readings" / CHAIN / "000001.json").read_text("utf-8"))
        self.assertEqual(error.latest, first["reading_id"])
        self.assertEqual(self.files(), [f"readings/{CHAIN}/000001.json"])
        self.assertEqual(json.loads((self.records / "readings" / CHAIN / "000001.json").read_text("utf-8"))
                         ["request_id"], request_id())


class ReviewTests(World):
    def review(self, current: dict, body: bytes) -> dict:
        return chain_records.save_review(self.records, current, body, ACCOUNT, clock)

    def test_a_review_is_recorded_with_the_chain_and_pin(self):
        current = self.current(self.pinned())
        record = self.review(current, self.review_body(current, status="approved"))
        self.assertEqual((record["record_version"], record["status"], record["notes"], record["sequence"]),
                         ("event-chain-review-0.2", "approved", TEST + "notes", 1))
        self.assertEqual((record["chain"], record["pin_sha256"], record["request_id"], record["account"]),
                         ({"id": CHAIN, "version": 1, "sha256": "12" * 32}, "34" * 32, request_id(), ACCOUNT))
        self.assertEqual(chain_records.history(self.records, "reviews", CHAIN), [record])
        self.assertEqual(self.files(), [f"reviews/{CHAIN}/000001.json"])

    def evidence_changed(self, version: dict) -> dict:
        fill_inbox(self.folders.inbox, chain_fakes.world_feeds(excerpt=LATER_EXCERPT), Clock(LATER))
        current = self.current(version)
        self.assertEqual(current["state"], "evidence_changed")
        return current

    def test_approved_is_refused_while_evidence_changed(self):
        current = self.evidence_changed(self.pinned())
        error = self.refused(409, self.review, current, self.review_body(current, status="approved"))
        self.assertIn("evidence", error.message.lower())
        self.assertEqual(self.files(), [])

    def test_needs_revision_is_accepted_while_evidence_changed(self):
        current = self.evidence_changed(self.pinned())
        record = self.review(current, self.review_body(current, status="needs_revision"))
        self.assertEqual(record["status"], "needs_revision")

    def test_approved_is_accepted_while_newer_data_is_held(self):
        for path in Path(self.folders.snapshots).glob("*.json"):
            path.unlink()
        fuels_fakes.write_snapshot(self.folders.snapshots, behind=BEHIND, retrieved=EARLY)
        version = self.pinned()
        fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)
        current = self.current(version)
        self.assertEqual(current["state"], "newer_held")
        record = self.review(current, self.review_body(current, status="approved"))
        self.assertEqual(record["status"], "approved")

    def test_a_status_outside_the_list_and_bad_notes_are_422(self):
        current = self.current(self.pinned())
        self.refused(422, self.review, current, self.review_body(current, status="maybe"))
        self.refused(422, self.review, current, self.review_body(current, notes=""))
        self.refused(422, self.review, current, self.review_body(current, request_id="x"))
        self.assertEqual(self.files(), [])

    def test_an_identical_review_on_the_same_version_is_422(self):
        current = self.current(self.pinned())
        first = self.review(current, self.review_body(current))
        error = self.refused(422, self.review, current,
                             self.review_body(current, parent=first["review_id"], request_id=request_id(2)))
        self.assertIn("identical", error.message)
        changed = self.review(current, self.review_body(current, parent=first["review_id"], request_id=request_id(2),
                                                        status="approved"))
        self.assertEqual(changed["sequence"], 2)

    def test_a_stale_review_parent_is_409(self):
        current = self.current(self.pinned())
        first = self.review(current, self.review_body(current))
        error = self.refused(409, self.review, current, self.review_body(current, request_id=request_id(2)))
        self.assertEqual((error.message, error.latest), (chain_records.STALE.format(kind="review"),
                                                         first["review_id"]))


class AfterTests(World):
    def test_the_record_after_a_parent_carries_request_id_and_account(self):
        current = self.current(self.pinned())
        self.assertEqual(chain_records.record_after(self.records, "readings", CHAIN, None),
                         (None, {"state": "valid", "problem": None, "latest": None}))
        first = self.read(current, self.reading_body(current))
        second_body = self.reading_body(current, parent=first["reading_id"], request_id=request_id(2), line=LINE + " too")
        second = self.read(current, second_body)
        found, status = chain_records.record_after(self.records, "readings", CHAIN, None)
        self.assertEqual((found["request_id"], found["account"], status), (request_id(), ACCOUNT, {
            "state": "valid", "problem": None, "latest": second["reading_id"]}))
        found, _ = chain_records.record_after(self.records, "readings", CHAIN, first["reading_id"])
        self.assertEqual(found, second)
        self.assertIsNone(chain_records.record_after(self.records, "readings", CHAIN, second["reading_id"])[0])

    def test_an_unverifiable_history_is_500_and_reported_invalid(self):
        current = self.current(self.pinned())
        self.read(current, self.reading_body(current))
        path = self.records / "readings" / CHAIN / "000001.json"
        value = json.loads(path.read_text("utf-8"))
        value["line"] = TEST + "edited by hand"
        path.write_text(json.dumps(value), encoding="utf-8")
        self.refused(500, self.read, current, self.reading_body(current, request_id=request_id(2)))
        self.refused(500, chain_records.history, self.records, "readings", CHAIN)
        found, status = chain_records.record_after(self.records, "readings", CHAIN, None)
        self.assertIsNone(found)
        self.assertEqual((status["state"], status["latest"]), ("invalid", None))
        self.assertTrue(status["problem"])


if __name__ == "__main__":
    unittest.main()
