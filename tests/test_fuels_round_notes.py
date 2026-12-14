"""The round ledger (release-note-0.2, reading 0.1): saving a note, an expectation and a closing about a round of the expectation
trial. Every world is SYNTHETIC, in a temporary folder; every text of the owner's is a marked test value."""
from datetime import date, datetime, timezone
import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from second_order import follow_ups
from second_order.event_chain_records import RecordRefused
from second_order.fuels_round_held import SHOWN_FIELDS, evidence_sha256
from second_order.fuels_round_notes import (AFTER_TIME, FIGURE_CHANGED, FIGURE_NOW_HELD, NOTHING_TO_JUDGE,
                                            ONLY_CANT_JUDGE, VERDICT_FORM, verdict_terms, ALREADY_HELD, BASIS_FIELDS, BASIS_FIELDS_01, EVIDENCE_CHANGED,
                                            EVIDENCE_FORM, NO_ROUND, NOT_APPROVED, NOT_PUBLISHED, ROUNDS, ROUNDS_DIR,
                                            STANDING_NOT_APPROVED, STANDING_UNREADABLE, data_state, parse_closing,
                                            parse_note, save_closing, save_note, shaped)
from second_order.fuels_trial import load_trial
from second_order.fuels_weekly_snapshots import load_weekly

from round_world import (ACCOUNT, CLOSING, EXPECTATION, ROUND_1, ROUND_2, Clock, STANDING_FILE, evidence_of,
                         move, note, write_standing, write_trial, write_weekly)
from round_world import closing as closing_payload
from test_follow_ups_rollback import follow_up_folder

UTC = timezone.utc
NOTHING = {"words": [], "against": None}
BEFORE = datetime(2026, 11, 3, 21, 12, tzinfo=UTC)  # the evening before the first round's 15:30 UTC close
TO_23_OCT = {"2026-10-09": "104511", "2026-10-16": "103907", "2026-10-23": "102824"}
TO_30_OCT = {**TO_23_OCT, "2026-10-30": "99259"}
OTHER = "TEST VALUE, not the owner's view: a second expectation, a larger draw."


def at(day: int, hour: int, minute: int = 0, second: int = 0) -> datetime:
    return datetime(2026, 11, day, hour, minute, second, tzinfo=UTC)


class RoundWorld(unittest.TestCase):
    """Round 1: the week ending 30 Oct 2026, first scheduled for 4 Nov 10:30 New York (15:30 UTC); one verified
    snapshot retrieved 28 Oct 06:00 UTC lists the series to 23 Oct."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.trial = write_trial(self.root / "expectation-trial.json")
        self.weekly = self.root / "weekly"
        self.first_snapshot = write_weekly(self.weekly, datetime(2026, 10, 28, 6, tzinfo=UTC), TO_23_OCT)
        self.folder = self.root / "release-rounds"
        self.clock = Clock(BEFORE)

    def history(self) -> list[dict]:
        return follow_ups.history(self.folder, ledger=ROUNDS)

    def latest(self) -> str | None:
        past = self.history()
        return past[-1]["note_id"] if past else None

    def save(self, when: datetime | None = None, round_id: str = ROUND_1, weekly: Path | None = None,
             **fields) -> dict:
        """Save a note through the strict request parser, with the latest record as its parent unless given."""
        if when is not None:
            self.clock.now = when
        weekly = self.weekly if weekly is None else weekly
        body = json.dumps(note(**{"parent_note_id": self.latest(), "evidence_sha256": evidence_of(weekly)["sha256"],
                                  **fields})).encode("utf-8")
        return save_note(self.folder, self.trial, weekly, round_id, parse_note(body), ACCOUNT, self.clock)

    def close(self, closes: str, text: object = CLOSING, round_id: str = ROUND_1, verdict=None,
              terms: dict | None = None, parent: str | None = "latest") -> dict:
        """Close through the strict request parser; `terms` default to a round with nothing held."""
        body = json.dumps(closing_payload(parent_note_id=self.latest() if parent == "latest" else parent, closes=closes,
                                  text=text, verdict=verdict)).encode("utf-8")
        return save_closing(self.folder, round_id, parse_closing(body), ACCOUNT, self.clock,
                            NOTHING if terms is None else terms)

    def assertRefused(self, status: int, message: str, call, *args, **kwargs) -> RecordRefused:
        with self.assertRaises(RecordRefused) as caught:
            call(*args, **kwargs)
        self.assertEqual((caught.exception.status, caught.exception.message), (status, message))
        return caught.exception

    def held_world(self, *snapshots: tuple[datetime, dict]) -> list[str]:
        return [write_weekly(self.weekly, retrieved, weeks) for retrieved, weeks in snapshots]


class RoundNotes(RoundWorld):
    def test_the_ledger_has_its_own_folder(self):
        self.assertEqual(ROUNDS_DIR.parts[-3:], ("data", "research-notes", "release-rounds"))
        self.assertEqual((ROUNDS.name, ROUNDS.version, ROUNDS.note_kind, ROUNDS.words),
                         ("rounds", "release-note-0.2", "release_note", "round notes"))
        self.assertEqual(ROUNDS.older, ("release-note-0.1",))

    def test_expectation_before_the_close(self):
        record = self.save(expectation=EXPECTATION)
        self.assertEqual(self.history(), [record])
        self.assertEqual((record["record_version"], record["record_kind"], record["sequence"]),
                         ("release-note-0.2", "release_note", 1))
        self.assertEqual(record["about"], {"kind": "release", "id": ROUND_1})
        self.assertEqual(record["account"], ACCOUNT)
        self.assertEqual(record["saved_at"], "2026-11-03T21:12:00+00:00")
        self.assertEqual(record["expectation"], EXPECTATION)
        self.assertEqual(record["check_by"], "2026-11-04")
        basis = record["basis"]
        self.assertEqual(basis["timing"], "before")
        self.assertEqual(basis["trial_sha256"], load_trial(self.trial)[1])
        self.assertEqual((basis["round"], basis["week_ending"]), (1, "2026-10-30"))
        self.assertEqual(basis["window_close"], "2026-11-04T15:30:00+00:00")
        self.assertEqual(basis["expected_at"], "2026-11-04T15:30:00+00:00")
        self.assertEqual(basis["moves"], 0)
        self.assertEqual(basis["data"], {"store": "verified", "problem": None, "snapshots_checked": 1,
                                         "newest_snapshot_id": self.first_snapshot,
                                         "newest_retrieved_at": "2026-10-28T06:00:00+00:00",
                                         "latest_week_held": "2026-10-23", "week_held": False})
        with self.assertRaises(RecordRefused) as caught:  # a date in the request is never taken
            parse_note(json.dumps(note(saved_at="2026-11-01T00:00:00+00:00")).encode("utf-8"))
        self.assertEqual(caught.exception.status, 422)

    def test_at_and_after_the_close(self):
        for when in (at(4, 15, 30), at(4, 15, 30, 1)):
            with self.subTest(when.isoformat()):
                self.assertRefused(422, AFTER_TIME, self.save, when, expectation=EXPECTATION)
                record = self.save(when)
                self.assertEqual(record["basis"]["timing"], "after")
                self.assertEqual(record["saved_at"], when.isoformat())
        self.assertEqual([record["expectation"] for record in self.history()], [None, None])

    def test_postponement_does_not_reopen(self):
        write_trial(self.trial, moves=[move("2026-11-05T10:30:00-05:00", recorded_on="2026-11-03")])
        record = self.save(at(4, 10), expectation=EXPECTATION)
        self.assertEqual(record["basis"]["window_close"], "2026-11-04T15:30:00+00:00")
        self.assertEqual(record["basis"]["expected_at"], "2026-11-05T15:30:00+00:00")
        self.assertEqual((record["basis"]["moves"], record["check_by"]), (1, "2026-11-05"))
        for when in (at(4, 16), at(5, 16)):  # before the moved time, and after it
            with self.subTest(when.isoformat()):
                self.assertRefused(422, AFTER_TIME, self.save, when, expectation=OTHER)
        self.assertEqual(len(self.history()), 1)

    def test_second_expectation_is_appended(self):
        first = self.save(expectation=EXPECTATION)
        second = self.save(at(4, 9), expectation=OTHER)
        self.assertEqual([record["note_id"] for record in self.history()], [first["note_id"], second["note_id"]])
        self.assertEqual([record["basis"]["timing"] for record in self.history()], ["before", "before"])

    def test_saved_note_never_changes_with_the_file(self):
        record = self.save(expectation=EXPECTATION)
        saved = (self.folder / "000001.json").read_bytes()
        write_trial(self.trial, scheduled="2026-11-04T11:30:00-05:00", moves=[move("2026-11-06T10:30:00-05:00")])
        self.assertNotEqual(load_trial(self.trial)[1], record["basis"]["trial_sha256"])
        self.assertEqual((self.folder / "000001.json").read_bytes(), saved)
        self.assertEqual(self.history()[0]["basis"], record["basis"])
        self.assertEqual(record["basis"]["window_close"], "2026-11-04T15:30:00+00:00")

    def assertHeld(self, latest_week: str):
        self.assertRefused(422, ALREADY_HELD, self.save, expectation=EXPECTATION)
        record = self.save()
        self.assertIs(record["basis"]["data"]["week_held"], True)
        self.assertEqual(record["basis"]["data"]["latest_week_held"], latest_week)
        self.assertEqual(record["basis"]["timing"], "before")
        return record

    def test_held_in_the_latest_snapshot(self):
        (held,) = self.held_world((at(4, 6), TO_30_OCT))
        self.clock.now = at(4, 7)
        record = self.assertHeld("2026-10-30")
        self.assertEqual(record["basis"]["data"]["newest_snapshot_id"], held)
        self.assertEqual(record["basis"]["data"]["snapshots_checked"], 2)
        self.assertRefused(422, AFTER_TIME, self.save, at(4, 16), expectation=EXPECTATION)  # the close is said first

    def test_held_only_in_an_earlier_snapshot(self):
        _, newest = self.held_world((at(4, 6), TO_30_OCT), (at(4, 6, 30), TO_23_OCT))
        self.clock.now = at(4, 7)
        record = self.assertHeld("2026-10-30")
        self.assertEqual(record["basis"]["data"]["newest_snapshot_id"], newest)
        self.assertEqual(record["basis"]["data"]["newest_retrieved_at"], "2026-11-04T06:30:00+00:00")

    def test_held_in_a_refused_series(self):
        self.held_world((at(4, 6), TO_30_OCT))
        write_weekly(self.weekly, at(4, 6, 30), {}, state="refused")
        self.clock.now = at(4, 7)
        self.assertHeld("2026-10-30")

    def test_held_with_a_null(self):
        self.held_world((at(4, 6), {**TO_23_OCT, "2026-10-30": None}))
        self.clock.now = at(4, 7)
        self.assertHeld("2026-10-30")

    def test_a_listed_week_counts_whatever_the_entry_state(self):
        weekly = {"state": "verified", "problem": None, "snapshots": [
            {"snapshot_id": "a" * 64, "retrieved_at": "2026-11-04T06:00:00+00:00",
             "series": {"WDISTUS1": {"state": "refused", "observations": [["2026-10-30", None]]}}},
            {"snapshot_id": "b" * 64, "retrieved_at": "SYNTHETIC: not a time", "series": ["not", "a", "mapping"]}]}
        self.assertEqual(data_state(weekly, "WDISTUS1", date(2026, 10, 30)), {
            "store": "verified", "problem": None, "snapshots_checked": 2, "newest_snapshot_id": "b" * 64,
            "newest_retrieved_at": None, "latest_week_held": "2026-10-30", "week_held": True})
        self.assertIs(data_state(weekly, "WGTSTUS1", date(2026, 10, 30))["week_held"], False)

    # A one-series file (fuels refresh --weekly-only --series) speaks for its series alone: the basis names the newest
    # file that requested the note's series.
    FULL = {"snapshot_id": "a" * 64, "snapshot_version": "fuels-weekly-snapshot-0.1",
            "retrieved_at": "2026-11-04T06:00:00+00:00",
            "series": {"WDISTUS1": {"state": "stored", "observations": [["2026-10-23", "102824"]]},
                       "WGTSTUS1": {"state": "stored", "observations": [["2026-10-23", "8000"]]}}}
    GASOLINE_ALONE = {"snapshot_id": "c" * 64, "snapshot_version": "fuels-weekly-snapshot-0.2",
                      "retrieved_at": "2026-11-05T06:00:00+00:00", "series_requested": ["WGTSTUS1"],
                      "series": {"WGTSTUS1": {"state": "stored", "observations": [["2026-10-30", "8100"]]}}}

    def test_the_basis_names_the_newest_file_for_the_series(self):
        weekly = {"state": "verified", "problem": None, "snapshots": [self.FULL, self.GASOLINE_ALONE]}
        data = data_state(weekly, "WDISTUS1", date(2026, 10, 30))
        self.assertEqual((data["newest_snapshot_id"], data["newest_retrieved_at"]),
                         ("a" * 64, "2026-11-04T06:00:00+00:00"))
        self.assertEqual((data["snapshots_checked"], data["latest_week_held"], data["week_held"]),
                         (2, "2026-10-23", False))
        self.assertEqual(data_state(weekly, "WGTSTUS1", date(2026, 10, 30))["newest_snapshot_id"], "c" * 64)

    def test_the_basis_with_no_file_for_the_series(self):
        weekly = {"state": "verified", "problem": None, "snapshots": [self.GASOLINE_ALONE]}
        data = data_state(weekly, "WDISTUS1", date(2026, 10, 30))
        self.assertEqual((data["newest_snapshot_id"], data["newest_retrieved_at"], data["snapshots_checked"],
                          data["latest_week_held"], data["week_held"]), (None, None, 1, None, False))

    def test_null_first_then_a_number(self):
        early = self.save(at(4, 5), expectation=EXPECTATION)
        self.held_world((at(4, 6), {**TO_23_OCT, "2026-10-30": None}))
        self.assertRefused(422, ALREADY_HELD, self.save, at(4, 7), expectation=OTHER)
        self.held_world((at(4, 9), TO_30_OCT))
        self.assertRefused(422, ALREADY_HELD, self.save, at(4, 10), expectation=OTHER)
        self.assertEqual(self.history(), [early])
        self.assertIs(early["basis"]["data"]["week_held"], False)
        self.assertEqual(early["expectation"], EXPECTATION)

    def test_store_does_not_verify(self):
        (self.weekly / "not-its-hash.json").write_bytes(b"{}\n")
        problem = load_weekly(self.weekly)["problem"]
        self.assertIn("withheld", problem)
        self.assertRefused(422, problem, self.save, expectation=EXPECTATION)
        record = self.save()
        self.assertEqual(record["basis"]["data"], {"store": "changed", "problem": problem, "snapshots_checked": 0,
                                                   "newest_snapshot_id": None, "newest_retrieved_at": None,
                                                   "latest_week_held": None, "week_held": False})

    def test_no_snapshot(self):
        empty = self.root / "empty-weekly"
        empty.mkdir()
        for name, weekly in (("an empty folder", empty), ("no folder", None)):
            with self.subTest(name):
                body = json.dumps(note(parent_note_id=self.latest(), expectation=EXPECTATION,
                                       evidence_sha256=evidence_of(weekly)["sha256"])).encode("utf-8")
                record = save_note(self.folder, self.trial, weekly, ROUND_1, parse_note(body), ACCOUNT, self.clock)
                data = record["basis"]["data"]
                self.assertEqual(record["expectation"], EXPECTATION)
                self.assertEqual((data["store"], data["snapshots_checked"], data["newest_snapshot_id"],
                                  data["newest_retrieved_at"], data["latest_week_held"], data["week_held"]),
                                 ("missing", 0, None, None, None, False))
                self.assertEqual(data["problem"], load_weekly(None)["problem"])

    def test_not_approved_and_unknown_round(self):
        write_trial(self.trial, status="proposed")
        refused = self.assertRefused(409, NOT_APPROVED, self.save, expectation=EXPECTATION)
        self.assertIsNone(refused.latest)
        self.assertRefused(409, NOT_APPROVED, self.save)
        write_trial(self.trial)
        self.assertRefused(404, NO_ROUND, self.save, round_id="eia-weekly:WDISTUS1:2026-11-13")
        self.trial.write_bytes(b"{not json")
        self.assertRefused(500, "The trial file cannot be read: trial: the file is not strict JSON", self.save)
        self.assertEqual(self.history(), [])

    def test_not_held_round(self):
        write_trial(self.trial, not_held={"reason": "SYNTHETIC: EIA did not publish the week",
                                          "recorded_on": "2026-11-03"})
        self.assertRefused(422, NOT_PUBLISHED, self.save, expectation=EXPECTATION)
        self.assertIsNone(self.save()["expectation"])

    def test_closing_and_reopening(self):
        first = self.save()
        second = self.save(follows=first["note_id"], question="TEST VALUE: what does the figure say?")
        closing = self.close(second["note_id"])
        self.assertEqual((closing["record_version"], closing["record_kind"]), ("release-note-0.2", "closing"))
        self.assertEqual(closing["about"], {"kind": "release", "id": ROUND_1})
        self.assertEqual(closing["closes"], {"ledger": "rounds", "note_id": second["note_id"]})
        (thread,) = follow_ups.threads(self.history(), [], "2026-11-03", ledger=ROUNDS)
        self.assertEqual((thread["state"], thread["ledger"], thread["closed"]["note_id"]),
                         ("closed", "rounds", closing["note_id"]))
        self.assertRefused(404, follow_ups.NO_THREAD, self.close, second["note_id"])
        third = self.save()
        (thread,) = follow_ups.threads(self.history(), [], "2026-11-03", ledger=ROUNDS)
        self.assertEqual((thread["state"], thread["latest_note_id"]), ("open", third["note_id"]))
        refused = self.assertRefused(409, follow_ups.NEWER, self.close, second["note_id"])
        self.assertEqual(refused.latest, third["note_id"])
        for words in (None, " "):  # the owner's closing words stay required
            with self.subTest(words=words):
                with self.assertRaises(RecordRefused) as caught:
                    self.close(third["note_id"], text=words)
                self.assertEqual(caught.exception.status, 422)
        self.assertRefused(404, follow_ups.NO_THREAD, self.close, third["note_id"], round_id="eia-weekly:wdistus1:x")
        stale = parse_closing(json.dumps(closing_payload(closes=third["note_id"])).encode())
        self.assertRefused(404, follow_ups.NO_THREAD, save_closing, self.folder, "not-a-round", stale, ACCOUNT,
                           self.clock, NOTHING)  # an id that names no round is refused before the ledger is read
        self.assertEqual(len(self.history()), 4)
        self.assertEqual(self.close(third["note_id"])["closes"]["note_id"], third["note_id"])

    def test_two_saves_at_once(self):
        first = self.save(expectation=EXPECTATION)
        refused = self.assertRefused(409, follow_ups.STALE, self.save, parent_note_id=None, expectation=OTHER)
        self.assertEqual(refused.latest, first["note_id"])
        self.assertEqual(sorted(path.name for path in self.folder.iterdir()), ["000001.json"])

        # Both read the same parent; the other request writes its record while this one is being checked.
        other, digest = Clock(BEFORE), evidence_of(self.weekly)["sha256"]
        racing = self.root / "racing"

        def clock_with_a_race():
            body = json.dumps(note(parent_note_id=None, expectation=EXPECTATION, evidence_sha256=digest)).encode("utf-8")
            winner.append(save_note(racing, self.trial, self.weekly, ROUND_1, parse_note(body), ACCOUNT, other))
            return BEFORE

        winner: list[dict] = []
        body = json.dumps(note(parent_note_id=None, expectation=OTHER, evidence_sha256=digest)).encode("utf-8")
        with self.assertRaises(RecordRefused) as caught:
            save_note(racing, self.trial, self.weekly, ROUND_1, parse_note(body), ACCOUNT, clock_with_a_race)
        self.assertEqual((caught.exception.status, caught.exception.latest), (409, winner[0]["note_id"]))
        self.assertEqual([record["expectation"] for record in follow_ups.history(racing, ledger=ROUNDS)],
                         [EXPECTATION])

    def test_clock_went_back(self):
        first = self.save(expectation=EXPECTATION)
        second = self.save(at(3, 20), expectation=OTHER)
        self.assertLess(second["saved_at"], first["saved_at"])
        self.assertEqual([(record["sequence"], record["expectation"]) for record in self.history()],
                         [(1, EXPECTATION), (2, OTHER)])

    def assertDayRefused(self, day: str, **fields):
        with self.assertRaises(RecordRefused) as caught:
            self.save(**fields)
        self.assertEqual(caught.exception.status, 422)
        self.assertIn(f"not before {day}", caught.exception.message)

    def test_check_by_rules(self):
        for given in ("2026-11-03", "2026-11-4", 20261110):  # before the expected day; not a day
            with self.subTest(given=given):
                self.assertDayRefused("2026-11-04", check_by=given)
        self.assertEqual(self.save(check_by="2026-11-10")["check_by"], "2026-11-10")
        self.assertEqual(self.save(check_by="2026-11-04")["check_by"], "2026-11-04")
        self.assertDayRefused("2026-11-06", when=at(6, 9), check_by="2026-11-05")  # today is later than that day
        self.assertEqual(self.save(at(6, 9))["check_by"], "2026-11-04")  # a null is the expected day, as it was
        self.assertEqual(len(self.history()), 3)

    def test_follows_names_an_earlier_note_about_the_round(self):
        first = self.save()
        closing = self.close(first["note_id"])
        for follows in (closing["note_id"], "0" * 64):
            with self.subTest(follows=follows):
                self.assertRefused(422, "follows must name an earlier note about the same round", self.save,
                                   follows=follows)
        self.assertEqual(self.save(follows=first["note_id"])["follows"], first["note_id"])

    def test_round_ledger_refuses_a_follow_up_record(self):
        follow_ups_folder = follow_up_folder(self.root)
        self.folder.mkdir()
        shutil.copyfile(follow_ups_folder / "000001.json", self.folder / "000001.json")
        records, state = follow_ups.ledger_of(self.folder, ledger=ROUNDS)
        self.assertEqual((records, state["state"]), ([], "invalid"))
        self.assertIn("The saved round notes are inconsistent", state["problem"])
        with self.assertRaises(RecordRefused) as caught:
            self.save()
        self.assertEqual(caught.exception.status, 500)

    def test_a_hand_edited_record_is_unverifiable(self):
        record = self.save(expectation=EXPECTATION)
        closing = self.close(record["note_id"])
        edits = {
            "basis a list": (record, lambda r: r.update(basis=[])),
            "data a text": (record, lambda r: r["basis"].update(data="verified")),
            "week_held a number": (record, lambda r: r["basis"]["data"].update(week_held=1)),
            "snapshots_checked a boolean": (record, lambda r: r["basis"]["data"].update(snapshots_checked=True)),
            "store unknown": (record, lambda r: r["basis"]["data"].update(store="fresh")),
            "window_close in New York time": (record, lambda r: r["basis"].update(
                window_close="2026-11-04T10:30:00-05:00")),
            "expected_at a day": (record, lambda r: r["basis"].update(expected_at="2026-11-04")),
            "timing unknown": (record, lambda r: r["basis"].update(timing="during")),
            "round a boolean": (record, lambda r: r["basis"].update(round=True)),
            "week_ending of another round": (record, lambda r: r["basis"].update(week_ending="2026-11-06")),
            "trial_sha256 short": (record, lambda r: r["basis"].update(trial_sha256="abc")),
            "check_by null": (record, lambda r: r.update(check_by=None)),
            "about an event": (record, lambda r: r.update(about={"kind": "event", "id": ROUND_1})),
            "about id a number": (record, lambda r: r["about"].update(id=7)),
            "account null": (record, lambda r: r.update(account=None)),
            "an extra key": (record, lambda r: r.update(saved_on="2026-11-03")),
            "a follow-up note": (record, lambda r: r.update(record_kind="event_note")),
            "closing of the follow-ups": (closing, lambda r: r["closes"].update(ledger="follow-ups")),
            "closing words a list": (closing, lambda r: r.update(text=["x"])),
        }
        for name, (saved, edit) in edits.items():
            with self.subTest(name):
                edited = json.loads(json.dumps(saved))
                edit(edited)
                edited["note_id"] = follow_ups.note_id(edited)  # the id still matches: only the shape can tell
                path = self.folder / f"{saved['sequence']:06d}.json"
                original = path.read_bytes()
                path.write_bytes(json.dumps(edited).encode("utf-8"))
                state = follow_ups.ledger_of(self.folder, ledger=ROUNDS)[1]
                path.write_bytes(original)
                self.assertEqual(state["state"], "invalid")
                self.assertEqual(state["problem"], f"The saved round notes cannot be verified: record "
                                                   f"{saved['sequence']} is not the shape this version reads")
        self.assertEqual(follow_ups.ledger_of(self.folder, ledger=ROUNDS)[1]["state"], "valid")
        for value in (None, True, 1, 1.5, "text", [], [record], {}, {"record_kind": "release_note"}):
            with self.subTest(value=value):
                self.assertIs(shaped(value), False)

STANDING_1 = "eia-weekly:WDISTUS1:2026-11-13"  # standing round 3: from_week 13 Nov, first scheduled 18 Nov 10:30 NY


A, B, N = "a" * 64, "b" * 64, "c" * 64


def value_figure(revisions=()) -> dict:
    return {"state": "value", "first_value": {"snapshot_id": A, "value": "99259"}, "first_null": None,
            "revisions": [{"snapshot_id": one} for one in revisions]}


def against(**fields) -> dict:
    return {"snapshot_id": A, "week": "2026-10-30", "value_state": "value", "value": "99259",
            "newest_revision_snapshot_id": None, **fields}


NULL_AGAINST = against(snapshot_id=N, value_state="no_value", value=None)
ALL_WORDS = ["held", "did_not_hold", "partly", "cant_judge"]
VALUE_TERMS = {"words": ALL_WORDS, "against": against()}
NULL_TERMS = {"words": ["cant_judge"], "against": NULL_AGAINST}


class Verdicts(RoundWorld):
    def test_terms_follow_the_observation(self):
        week = "2026-10-30"
        self.assertEqual(verdict_terms(value_figure(), True, week), VALUE_TERMS)
        self.assertEqual(verdict_terms(value_figure([B]), True, week),
                         {"words": ALL_WORDS, "against": against(newest_revision_snapshot_id=B)})
        null = {"state": "no_value", "first_null": {"snapshot_id": N, "retrieved_at": "2026-11-05T06:00:00+00:00"},
                "first_value": None, "revisions": []}
        self.assertEqual(verdict_terms(null, True, week), NULL_TERMS)
        for state in ("not_held", "withheld"):
            self.assertEqual(verdict_terms({**value_figure(), "state": state}, True, week), NOTHING)
        for figure in (value_figure(), null):
            self.assertEqual(verdict_terms(figure, False, week), NOTHING)

    def test_text_only_closing_while_pending(self):
        note_ = self.save(expectation=EXPECTATION)
        saved = self.close(note_["note_id"])
        self.assertEqual((saved["record_version"], saved["verdict"]), ("release-note-0.2", None))
        self.assertTrue(shaped(saved))
        self.assertEqual(self.history(), [note_, saved])

    def test_closing_is_0_2_with_its_verdict(self):
        note_ = self.save(expectation=EXPECTATION)
        verdict = {"word": "partly", "against": against()}
        saved = self.close(note_["note_id"], verdict=verdict, terms=VALUE_TERMS)
        self.assertEqual(saved["record_version"], "release-note-0.2")
        self.assertEqual(saved["verdict"], verdict)
        self.assertTrue(shaped(saved))
        self.assertEqual(self.history()[-1], saved)

    def test_verdict_while_pending_is_409(self):
        note_ = self.save(expectation=EXPECTATION)
        refused = self.assertRefused(409, FIGURE_CHANGED, self.close, note_["note_id"],
                                     verdict={"word": "held", "against": against()}, terms=NOTHING)
        self.assertEqual(refused.latest, note_["note_id"])
        self.assertEqual(self.history(), [note_])

    def test_figure_held_since_load_text_only_is_409(self):
        note_ = self.save(expectation=EXPECTATION)
        refused = self.assertRefused(409, FIGURE_NOW_HELD, self.close, note_["note_id"], terms=VALUE_TERMS)
        self.assertEqual(refused.latest, note_["note_id"])
        self.assertEqual(self.history(), [note_])

    def test_null_allows_only_cant_judge_bound_to_it(self):
        note_ = self.save(expectation=EXPECTATION)
        self.assertRefused(422, ONLY_CANT_JUDGE, self.close, note_["note_id"],
                           verdict={"word": "held", "against": NULL_AGAINST}, terms=NULL_TERMS)
        self.assertEqual(self.history(), [note_])
        saved = self.close(note_["note_id"], verdict={"word": "cant_judge", "against": NULL_AGAINST}, terms=NULL_TERMS)
        self.assertEqual(saved["verdict"], {"word": "cant_judge", "against": NULL_AGAINST})
        self.assertTrue(shaped(saved))

    def test_no_verdict_without_an_expectation(self):
        note_ = self.save()
        self.assertRefused(422, NOTHING_TO_JUDGE, self.close, note_["note_id"],
                           verdict={"word": "cant_judge", "against": against()}, terms=VALUE_TERMS)
        self.assertEqual(self.history(), [note_])
        self.assertIsNone(self.close(note_["note_id"])["verdict"])

    def test_the_order_of_the_checks(self):
        """Each case breaks two rules, and the earlier one in the order is the one refused."""
        stale = against(snapshot_id=B)
        bad = {"word": "held", "against": stale}
        plain = self.save()  # no expectation: a verdict has nothing to judge, whatever it is against
        self.assertRefused(422, NOTHING_TO_JUDGE, self.close, plain["note_id"], verdict=bad, terms=VALUE_TERMS)
        note_ = self.save(expectation=EXPECTATION)
        # a wrong word on a null world and an against that is not the null: FIGURE_CHANGED comes first
        self.assertRefused(409, FIGURE_CHANGED, self.close, note_["note_id"], verdict=bad, terms=NULL_TERMS)
        self.assertRefused(422, ONLY_CANT_JUDGE, self.close, note_["note_id"],
                           verdict={"word": "held", "against": NULL_AGAINST}, terms=NULL_TERMS)
        self.assertEqual(self.history(), [plain, note_])

    def test_against_must_be_the_figure_read_now(self):
        note_ = self.save(expectation=EXPECTATION)
        for other in (against(snapshot_id=B), against(newest_revision_snapshot_id=B), against(value="1"),
                      against(week="2026-10-23")):
            with self.subTest(other=other):
                self.assertRefused(409, FIGURE_CHANGED, self.close, note_["note_id"],
                                   verdict={"word": "held", "against": other}, terms=VALUE_TERMS)
        self.assertEqual(self.history(), [note_])

    def test_stale_parent_before_verdict_rules(self):
        note_ = self.save(expectation=EXPECTATION)
        refused = self.assertRefused(409, follow_ups.STALE, self.close, note_["note_id"], parent=None,
                                     verdict={"word": "held", "against": against(snapshot_id=B)}, terms=VALUE_TERMS)
        self.assertEqual(refused.latest, note_["note_id"])

    def test_words_still_required_with_a_verdict(self):
        note_ = self.save(expectation=EXPECTATION)
        with self.assertRaises(RecordRefused) as caught:
            self.close(note_["note_id"], text="", verdict={"word": "held", "against": against()}, terms=VALUE_TERMS)
        self.assertEqual(caught.exception.status, 422)
        self.assertEqual(self.history(), [note_])

    def test_parse_closing_refuses_a_malformed_verdict(self):
        good = {"word": "held", "against": against()}
        base = closing_payload(parent_note_id=None, closes=A)
        bad = {"a word outside the four": {**good, "word": "maybe"}, "an extra field": {**good, "extra": 1},
               "against null": {"word": "held", "against": None}, "against missing a field":
                   {"word": "held", "against": {k: v for k, v in against().items() if k != "week"}},
               "against with an extra field": {"word": "held", "against": {**against(), "x": 1}},
               "a value state outside the two": {"word": "held", "against": against(value_state="withheld")},
               "a value for a null": {"word": "held", "against": against(value_state="no_value")},
               "no value for a value": {"word": "held", "against": against(value=None)},
               "a snapshot id not a digest": {"word": "held", "against": against(snapshot_id="x")},
               "a week not a day": {"word": "held", "against": against(week="soon")},
               "a revision id not a digest": {"word": "held", "against": against(newest_revision_snapshot_id="x")},
               "a string": "held", "a list": []}
        for name, verdict in bad.items():
            with self.subTest(name):
                with self.assertRaises(RecordRefused) as caught:
                    parse_closing(json.dumps({**base, "verdict": verdict}).encode())
                self.assertEqual((caught.exception.status, caught.exception.message), (422, VERDICT_FORM))
        without = {key: value for key, value in base.items() if key != "verdict"}
        with self.assertRaises(RecordRefused) as caught:
            parse_closing(json.dumps(without).encode())
        self.assertEqual(caught.exception.status, 422)
        self.assertEqual(parse_closing(json.dumps({**base, "verdict": good}).encode())["verdict"], good)
        self.assertIsNone(parse_closing(json.dumps({**base, "verdict": None}).encode())["verdict"])

    def test_shape_of_a_0_2_closing_requires_a_well_formed_verdict(self):
        note_ = self.save(expectation=EXPECTATION)
        saved = self.close(note_["note_id"])
        without = {key: value for key, value in saved.items() if key != "verdict"}
        self.assertFalse(shaped(without))
        self.assertFalse(shaped({**saved, "verdict": {"word": "held", "against": None}}))
        self.assertFalse(shaped({**saved, "verdict": {"word": "maybe", "against": against()}}))
        self.assertTrue(shaped({**saved, "verdict": {"word": "held", "against": against()}}))


class StandingRounds(unittest.TestCase):
    """The trial's two rounds (30 Oct, 6 Nov) and an approved standing file from 13 Nov (round 3), an empty weekly
    folder."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.trial = write_trial(self.root / "expectation-trial.json")
        self.standing = write_standing(self.root / STANDING_FILE)
        self.weekly = self.root / "weekly"
        self.weekly.mkdir()
        self.folder = self.root / "release-rounds"
        self.clock = Clock(at(12, 12))

    def latest(self) -> str | None:
        past = follow_ups.history(self.folder, ledger=ROUNDS)
        return past[-1]["note_id"] if past else None

    def save(self, when: datetime, round_id: str, standing: Path | None | str = "file", **fields) -> dict:
        self.clock.now = when
        body = json.dumps(note(**{"parent_note_id": self.latest(),
                                  "evidence_sha256": evidence_of(self.weekly)["sha256"], **fields})).encode("utf-8")
        path = self.standing if standing == "file" else standing
        return save_note(self.folder, self.trial, self.weekly, round_id, parse_note(body), ACCOUNT, self.clock,
                         standing_path=path)

    def assertRefused(self, status: int, message: str, *args, **kwargs) -> RecordRefused:
        with self.assertRaises(RecordRefused) as caught:
            self.save(*args, **kwargs)
        self.assertEqual((caught.exception.status, caught.exception.message), (status, message))
        return caught.exception

    def test_an_expectation_for_an_open_standing_round_binds_the_standing_file(self):
        record = self.save(at(12, 12), STANDING_1, expectation=EXPECTATION)
        basis = record["basis"]
        self.assertEqual(basis["trial_sha256"], hashlib.sha256(self.standing.read_bytes()).hexdigest())
        self.assertEqual((basis["round"], basis["week_ending"], basis["window_close"], basis["timing"]),
                         (3, "2026-11-13", "2026-11-18T15:30:00+00:00", "before"))
        self.assertEqual(record["record_version"], "release-note-0.2")
        self.assertEqual(record["about"], {"kind": "release", "id": STANDING_1})
        self.assertEqual(record["check_by"], "2026-11-18")
        self.assertEqual(basis["data"]["store"], "missing")
        self.assertIs(shaped(record), True)

    def test_a_trial_round_still_binds_the_trial_file(self):
        record = self.save(BEFORE, ROUND_1, expectation=EXPECTATION)
        self.assertEqual(record["basis"]["trial_sha256"], load_trial(self.trial)[1])

    def test_a_week_not_yet_open_or_past_until_week_is_not_a_round(self):
        self.assertRefused(404, NO_ROUND, at(11, 15), STANDING_1)
        write_standing(self.standing, until_week="2026-11-13")
        self.assertRefused(404, NO_ROUND, datetime(2026, 12, 1, tzinfo=UTC), "eia-weekly:WDISTUS1:2026-11-20")
        self.assertEqual(follow_ups.history(self.folder, ledger=ROUNDS), [])

    def test_a_proposed_standing_file_refuses_with_its_sentence(self):
        write_standing(self.standing, status="proposed")
        self.assertRefused(409, STANDING_NOT_APPROVED, at(12, 12), STANDING_1)
        first = self.save(BEFORE, ROUND_1)  # a trial round still saves
        self.assertEqual(self.assertRefused(409, STANDING_NOT_APPROVED, at(12, 12), STANDING_1).latest,
                         first["note_id"])

    def test_an_unreadable_or_overlapping_standing_file_refuses_500(self):
        self.standing.write_bytes(b"{")
        with self.assertRaises(RecordRefused) as caught:
            self.save(at(12, 12), STANDING_1)
        self.assertEqual(caught.exception.status, 500)
        self.assertTrue(caught.exception.message.startswith("The standing round file cannot be read:"))
        write_standing(self.standing, from_week="2026-11-06")
        with self.assertRaises(RecordRefused) as caught:
            self.save(at(12, 12), STANDING_1)
        self.assertEqual(caught.exception.status, 500)
        self.assertTrue(caught.exception.message.endswith("expected a week after the trial's last round"))
        self.assertTrue(caught.exception.message.startswith("The standing round file cannot be read:"))
        self.assertEqual(STANDING_UNREADABLE.format(why="x"), "The standing round file cannot be read: x")
        self.standing.unlink()  # a missing file is an OSError, also unreadable
        with self.assertRaises(RecordRefused) as caught:
            self.save(at(12, 12), STANDING_1)
        self.assertEqual(caught.exception.status, 500)
        self.assertTrue(caught.exception.message.startswith("The standing round file cannot be read:"))

    def test_a_broken_standing_file_leaves_the_trials_rounds_savable(self):
        self.standing.write_bytes(b"{")
        record = self.save(BEFORE, ROUND_1, expectation=EXPECTATION)
        self.assertEqual(record["basis"]["round"], 1)

    def test_a_proposed_trial_still_refuses_its_rounds_but_not_the_standing_lookup(self):
        write_trial(self.trial, status="proposed")
        self.assertRefused(409, NOT_APPROVED, BEFORE, ROUND_1)
        record = self.save(at(12, 12), STANDING_1)
        self.assertEqual(record["basis"]["round"], 3)

    def test_the_window_and_already_held_rules_hold_for_standing_rounds(self):
        self.assertRefused(422, AFTER_TIME, at(18, 15, 30), STANDING_1, expectation=EXPECTATION)
        self.assertEqual(self.save(at(18, 15, 30), STANDING_1)["basis"]["timing"], "after")
        write_weekly(self.weekly, at(14, 6), {"2026-11-06": "100000", "2026-11-13": "99000"})
        self.assertRefused(422, ALREADY_HELD, at(14, 12), STANDING_1, expectation=EXPECTATION)

    def test_a_standing_round_marked_not_held_takes_no_expectation(self):
        write_standing(self.standing, not_held=[{"week_ending": "2026-11-13", "reason": "TEST VALUE: not published",
                                                 "recorded_on": "2026-11-12"}])
        self.assertRefused(422, NOT_PUBLISHED, at(12, 12), STANDING_1, expectation=EXPECTATION)

    def test_without_a_standing_file_a_standing_id_is_not_a_round(self):
        self.assertRefused(404, NO_ROUND, at(12, 12), STANDING_1, standing=None)
        self.assertEqual(follow_ups.history(self.folder, ledger=ROUNDS), [])


FROZEN = Path(__file__).resolve().parent / "fixtures" / "release-note-0.1-0ab4a1af"  # written by the 0.1 code; never regenerated
PINNED_NOTE = "277fcfaa3dd0719741534c828a4b2e605d486d9be08e1858534a815e292eea7e"
PINNED_CLOSING = "cc509b8b4985c7bc57329d65bef5221e948366813dfe15c5897b557d797b9d64"
UNVERIFIABLE_1 = "The saved round notes cannot be verified: record {position} is not the shape this version reads"


def rewrite(path: Path, **changes) -> None:
    """Edit one saved record by hand and recompute its id, so that only the shape can tell."""
    record = json.loads(path.read_bytes())
    record.update(changes)
    record["note_id"] = follow_ups.note_id(record)
    path.write_bytes(json.dumps(record).encode("utf-8"))


class OlderRecords(unittest.TestCase):
    """A copy of the frozen release-note-0.1 folder (a note with an expectation for round 1, a closing)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.copy = Path(tmp.name) / "frozen"
        shutil.copytree(FROZEN, self.copy)
        self.rounds, self.weekly, self.trial = (self.copy / "release-rounds", self.copy / "weekly",
                                                self.copy / "expectation-trial.json")

    def test_release_note_0_1_still_reads_after_0_2(self):
        past = follow_ups.history(self.rounds, ROUNDS)
        self.assertEqual([r["record_version"] for r in past], ["release-note-0.1", "release-note-0.1"])
        self.assertEqual([r["note_id"] for r in past], [PINNED_NOTE, PINNED_CLOSING])
        self.assertEqual(set(past[0]["basis"]), set(BASIS_FIELDS_01))
        self.assertEqual(follow_ups.ledger_of(self.rounds, ROUNDS)[1]["state"], "valid")

    def test_a_0_2_note_appends_after_0_1_records(self):
        clock = Clock(datetime(2026, 11, 10, 12, tzinfo=UTC))
        body = json.dumps(note(parent_note_id=PINNED_CLOSING, expectation=EXPECTATION, text="TEST VALUE: round 2.",
                               evidence_sha256=evidence_of(self.weekly)["sha256"])).encode("utf-8")
        saved = save_note(self.rounds, self.trial, self.weekly, ROUND_2, parse_note(body), ACCOUNT, clock)
        past = follow_ups.history(self.rounds, ROUNDS)
        self.assertEqual([r["record_version"] for r in past], ["release-note-0.1", "release-note-0.1", "release-note-0.2"])
        self.assertEqual(past[2], saved)
        self.assertEqual(set(past[2]["basis"]), set(BASIS_FIELDS))

    def test_0_1_label_with_0_2_basis_is_unverifiable(self):
        clock = Clock(datetime(2026, 11, 10, 12, tzinfo=UTC))
        body = json.dumps(note(parent_note_id=PINNED_CLOSING, text="TEST VALUE: round 2.",
                               evidence_sha256=evidence_of(self.weekly)["sha256"])).encode("utf-8")
        save_note(self.rounds, self.trial, self.weekly, ROUND_2, parse_note(body), ACCOUNT, clock)
        rewrite(self.rounds / "000003.json", record_version="release-note-0.1")
        with self.assertRaises(RecordRefused) as caught:
            follow_ups.history(self.rounds, ROUNDS)
        self.assertEqual((caught.exception.status, caught.exception.message), (500, UNVERIFIABLE_1.format(position=3)))

    def test_0_2_label_with_0_1_basis_is_unverifiable(self):
        rewrite(self.rounds / "000001.json", record_version="release-note-0.2")
        with self.assertRaises(RecordRefused) as caught:
            follow_ups.history(self.rounds, ROUNDS)
        self.assertEqual((caught.exception.status, caught.exception.message), (500, UNVERIFIABLE_1.format(position=1)))

    def test_another_version_is_still_inconsistent(self):
        rewrite(self.rounds / "000001.json", record_version="release-note-0.3")
        with self.assertRaises(RecordRefused) as caught:
            follow_ups.history(self.rounds, ROUNDS)
        self.assertEqual(caught.exception.status, 500)
        self.assertIn("is not a release-note-0.2 or release-note-0.1 record", caught.exception.message)


class Evidence02(RoundWorld):
    """The world of RoundNotes: round 1, one snapshot retrieved 28 Oct 06:00 UTC listing the series to 23 Oct."""

    def edited(self, **basis_changes) -> list[dict]:
        record = self.save(expectation=EXPECTATION)
        path = self.folder / "000001.json"
        edited = json.loads(path.read_bytes())
        edited["basis"].update(basis_changes)
        edited["note_id"] = follow_ups.note_id(edited)
        path.write_bytes(json.dumps(edited).encode("utf-8"))
        return [record]

    def assertUnverifiable(self):
        with self.assertRaises(RecordRefused) as caught:
            follow_ups.history(self.folder, ROUNDS)
        self.assertEqual((caught.exception.status, caught.exception.message), (500, UNVERIFIABLE_1.format(position=1)))

    def test_note_stores_the_whole_evidence_its_digest_covers(self):
        issued = evidence_of(self.weekly)
        saved = self.save(at(3, 21), expectation=EXPECTATION, evidence_sha256=issued["sha256"])
        basis = saved["basis"]
        self.assertEqual(saved["record_version"], "release-note-0.2")
        self.assertEqual((basis["shown"], basis["snapshot_ids"], basis["evidence_sha256"]),
                         (issued["shown"], issued["snapshot_ids"], issued["sha256"]))
        self.assertEqual(basis["shown"]["state"], "shown")
        self.assertEqual(basis["shown"]["snapshot_id"], basis["data"]["newest_snapshot_id"])
        self.assertEqual(set(basis["shown"]), set(SHOWN_FIELDS))
        self.assertEqual(basis["evidence_sha256"], evidence_sha256(basis["shown"], basis["snapshot_ids"]))
        self.assertEqual(self.history(), [saved])

    def test_note_without_store_shows_none(self):
        saved = self.save(weekly=self.root / "no-folder")
        basis = saved["basis"]
        self.assertEqual((basis["shown"]["state"], basis["snapshot_ids"], basis["data"]["snapshots_checked"]),
                         ("none", [], 0))
        self.assertEqual(self.history(), [saved])

    def test_ids_not_matching_the_count_unverifiable(self):
        self.edited(snapshot_ids=[])
        self.assertUnverifiable()

    def test_ids_must_be_sha_ids(self):
        self.edited(snapshot_ids=["not-an-id"])
        self.assertUnverifiable()

    def test_the_newest_snapshot_must_be_in_the_ids(self):
        record = self.save(expectation=EXPECTATION)
        other = "0" * 64
        self.edited(snapshot_ids=[other], evidence_sha256=evidence_sha256(record["basis"]["shown"], [other]))
        self.assertUnverifiable()

    def test_digest_not_matching_the_stored_panel_unverifiable(self):
        record = self.save(expectation=EXPECTATION)
        path = self.folder / "000001.json"
        shown = {**record["basis"]["shown"], "value": "1"}
        rewrite(path, basis={**record["basis"], "shown": shown})
        self.assertUnverifiable()

    def test_shown_with_a_missing_or_extra_field_unverifiable(self):
        record = self.save(expectation=EXPECTATION)
        for name, shown in (("missing", {k: v for k, v in record["basis"]["shown"].items() if k != "range"}),
                            ("extra", {**record["basis"]["shown"], "extra": None}),
                            ("state unknown", {**record["basis"]["shown"], "state": "fresh"})):
            with self.subTest(name):
                path = self.folder / "000001.json"
                original = path.read_bytes()
                basis = {**record["basis"], "shown": shown,
                         "evidence_sha256": evidence_sha256(shown, record["basis"]["snapshot_ids"])}
                rewrite(path, basis=basis)
                self.assertUnverifiable()
                path.write_bytes(original)

    def test_the_0_2_shape_check_never_raises(self):
        record = self.save(expectation=EXPECTATION)
        for value in (None, True, 1, "x", [], {}, [1], {"a": 1}):
            for key in ("shown", "snapshot_ids", "evidence_sha256"):
                with self.subTest(key=key, value=value):
                    self.assertIs(shaped({**record, "basis": {**record["basis"], key: value}}), False)

    def test_unreadable_source_record_refuses_500(self):
        empty = self.root / "no-content"
        empty.mkdir()
        body = json.dumps(note(evidence_sha256="a" * 64)).encode("utf-8")
        with self.assertRaises(RecordRefused) as caught:
            save_note(self.folder, self.trial, self.weekly, ROUND_1, parse_note(body), ACCOUNT, self.clock, content=empty)
        self.assertEqual(caught.exception.status, 500)
        self.assertIn("weekly sources", caught.exception.message)
        self.assertEqual(self.history(), [])


class EvidenceBinding(RoundWorld):
    def stale_digest(self) -> tuple[str, dict]:
        """tab A loads; a refresh adds a snapshot with the same weeks"""
        issued = evidence_of(self.weekly)["sha256"]
        write_weekly(self.weekly, at(2, 6), TO_23_OCT)
        return issued, {"evidence_sha256": issued}

    def assertChanged(self, **fields):
        with self.assertRaises(RecordRefused) as caught:
            self.save(**fields)
        self.assertEqual((caught.exception.status, str(caught.exception), caught.exception.latest),
                         (409, EVIDENCE_CHANGED, self.latest()))
        return caught.exception

    def test_a_refresh_between_load_and_save_is_409(self):
        _, stale = self.stale_digest()
        self.assertChanged(expectation=EXPECTATION, **stale)
        self.assertFalse(self.folder.exists() and list(self.folder.iterdir()))

    def test_a_plain_note_is_bound_too(self):
        _, stale = self.stale_digest()
        self.assertChanged(**stale)
        self.assertFalse(self.folder.exists() and list(self.folder.iterdir()))

    def test_a_digest_the_server_never_issued_is_409(self):
        self.assertChanged(evidence_sha256=hashlib.sha256(b"another text").hexdigest())

    def test_the_new_read_then_saves(self):
        _, stale = self.stale_digest()
        self.assertChanged(**stale)
        self.assertEqual(self.save(expectation=EXPECTATION)["expectation"], EXPECTATION)

    def test_stale_parent_is_refused_before_the_evidence(self):
        first = self.save()
        _, stale = self.stale_digest()
        self.assertRefused(409, follow_ups.STALE, self.save, parent_note_id=None, **stale)
        self.assertEqual(self.latest(), first["note_id"])

    def test_evidence_before_expectation_refusals(self):
        issued = evidence_of(self.weekly)["sha256"]
        write_weekly(self.weekly, at(2, 6), TO_30_OCT)  # the refresh holds the week
        self.assertChanged(expectation=EXPECTATION, evidence_sha256=issued)
        self.assertRefused(422, ALREADY_HELD, self.save, expectation=EXPECTATION)  # the fresh digest meets the rule

    def test_follows_is_refused_before_the_evidence(self):
        self.assertRefused(422, "follows must name an earlier note about the same round", self.save,
                           follows="0" * 64, evidence_sha256="0" * 64)

    def test_digest_form_is_checked_on_parse(self):
        good = note(evidence_sha256="a" * 64)
        for name, value in (("63 characters", "a" * 63), ("upper case", "A" * 64), ("null", None), ("an object", {}),
                            ("a number", 7), ("not hex", "g" * 64)):
            with self.subTest(name):
                with self.assertRaises(RecordRefused) as caught:
                    parse_note(json.dumps({**good, "evidence_sha256": value}).encode("utf-8"))
                self.assertEqual((caught.exception.status, caught.exception.message), (422, EVIDENCE_FORM))
        without = {k: v for k, v in good.items() if k != "evidence_sha256"}
        with self.assertRaises(RecordRefused) as caught:
            parse_note(json.dumps(without).encode("utf-8"))
        self.assertEqual(caught.exception.status, 422)  # a missing field is the strict parser's refusal
        self.assertEqual(parse_note(json.dumps(good).encode("utf-8"))["evidence_sha256"], "a" * 64)


if __name__ == "__main__":
    unittest.main()
