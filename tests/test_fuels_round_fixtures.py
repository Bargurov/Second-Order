"""The round page's frontend fixtures (frontend/tests/fixtures/round-*.json and rounds-group.json): the replies of the
round read (fuels_round_view, the body GET /api/watch/rounds/{id} serves) and of the rounds group, captured on
SYNTHETIC worlds in temporary folders, never hand-written. SECOND_ORDER_WRITE_FRONTEND_FIXTURES=1 writes them;
otherwise each is compared by parsed JSON. Every figure is made up and every text of the owner's is a marked test
value."""
from dataclasses import replace
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from round_world import closing as closing_payload
from round_world import (ACCOUNT, CLOSING, EXPECTATION, ROUND_1, ROUND_2, Clock, evidence_of, five_years, move, note,
                         write_changed_terms, write_standing, write_trial, write_weekly)
from second_order import follow_ups
from second_order.fuels_round_notes import ROUNDS, parse_closing, parse_note, save_closing, save_note
from second_order.fuels_round_view import RoundFolders, round_view, rounds_group
from second_order.fuels_weekly_sources import CONTENT_DIR

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "frontend" / "tests" / "fixtures"
WRITE_FIXTURES = "SECOND_ORDER_WRITE_FRONTEND_FIXTURES"
UTC = timezone.utc
# SYNTHETIC levels for the five reference weeks of both rounds' weeks and of the week before (23 Oct), so each figure
# and the panel before entry have their five-year range.
FIVE_YEARS = five_years(date(2026, 10, 23), date(2026, 10, 30), date(2026, 11, 6))
TO_23_OCT = {"2026-10-16": "104286", "2026-10-23": "102824"}
TO_6_NOV = {"2026-10-23": "102824", "2026-10-30": "99259", "2026-11-06": "103330"}
LATER = "TEST VALUE, not the owner's view: a larger draw than first written."
TO_16_OCT = {"2026-10-09": "104511", "2026-10-16": "103907"}  # a file of 21 Oct: no week after 16 Oct
FROZEN_01 = ROOT / "tests" / "fixtures" / "release-note-0.1-0ab4a1af"


def at(*parts: int) -> datetime:
    return datetime(*parts, tzinfo=UTC)


class World:
    """An approved two-round trial file, a round ledger and a weekly folder in `root`; the clock is set per save."""

    def __init__(self, root: Path, status: str = "approved", second_moves=(), standing: bool = False):
        root.mkdir()
        self.trial = write_trial(root / "expectation-trial.json", status=status, second_moves=second_moves)
        self.weekly, self.ledger = root / "weekly", root / "release-rounds"
        self.standing = write_standing(root / "standing-round.json") if standing else None
        self.folders = RoundFolders(trial=self.trial, ledger=self.ledger, weekly=self.weekly, content=CONTENT_DIR,
                                    standing=self.standing)
        self.clock = Clock(at(2026, 11, 1))

    def snapshot(self, retrieved: datetime, weeks: dict, content: Path | None = None, **options) -> None:
        write_weekly(self.weekly, retrieved, FIVE_YEARS | weeks, content=content, **options)

    def latest(self) -> str | None:
        past = follow_ups.history(self.ledger, ledger=ROUNDS)
        return past[-1]["note_id"] if past else None

    def save(self, when: datetime, round_id: str = ROUND_1, **fields) -> dict:
        self.clock.now = when
        content = self.folders.content
        body = json.dumps(note(parent_note_id=self.latest(), evidence_sha256=evidence_of(self.weekly,
                                                                                         content=content)["sha256"],
                               **fields)).encode("utf-8")
        return save_note(self.ledger, self.trial, self.weekly, round_id, parse_note(body), ACCOUNT, self.clock,
                         content=content)

    def close(self, when: datetime, closes: str, round_id: str = ROUND_1) -> dict:
        self.clock.now = when
        body = json.dumps(closing_payload(parent_note_id=self.latest(), closes=closes)).encode("utf-8")
        return save_closing(self.ledger, round_id, parse_closing(body), ACCOUNT, self.clock,
                            {"words": [], "against": None})

    def judge(self, when: datetime, word: str | None, round_id: str = ROUND_1) -> dict:
        """Close the open thread at its latest note with the verdict `word` (None: words only) on what the read gives
        at `when`."""
        terms = self.read(when, round_id)["verdict_terms"]
        self.clock.now = when
        latest = self.latest()
        verdict = None if word is None else {"word": word, "against": terms["against"]}
        body = json.dumps(closing_payload(parent_note_id=latest, closes=latest, verdict=verdict)).encode("utf-8")
        return save_closing(self.ledger, round_id, parse_closing(body), ACCOUNT, self.clock, terms)

    def read(self, now: datetime, round_id: str = ROUND_1) -> dict:
        return json.loads(json.dumps(round_view(self.folders, round_id, now)))


class Fixtures(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="second-order-round-fixtures-"))
        self.addCleanup(shutil.rmtree, self.root, True)

    def test_frontend_fixtures(self):
        """Round 1 (week ending 30 Oct, first scheduled 4 Nov 15:30 UTC) through its states, round 2 postponed, a week
        first held without a value, the weekly source record edited after the week was held (withheld, then the
        figure after a refresh under the new terms, the first held's value withheld in both), and a week revised and
        revised back: each reply as the page reads it."""
        served = {}
        planned = World(self.root / "planned", status="proposed")
        served["round-planned.json"] = planned.read(at(2026, 11, 3, 21, 10))

        one = World(self.root / "one")
        one.snapshot(at(2026, 10, 28, 6), TO_23_OCT)
        served["round-open.json"] = one.read(at(2026, 11, 3, 21, 10))
        first = one.save(at(2026, 11, 3, 21, 10), expectation=EXPECTATION)
        one.save(at(2026, 11, 3, 21, 30), expectation=LATER, follows=first["note_id"])
        served["round-recorded.json"] = one.read(at(2026, 11, 3, 21, 40))
        served["round-waiting.json"] = one.read(at(2026, 11, 12, 12), ROUND_2)  # missed: no expectation for round 2
        one.snapshot(at(2026, 11, 18, 5, 56), TO_6_NOV)
        one.snapshot(at(2026, 11, 19, 6), TO_6_NOV | {"2026-10-30": "99301"})  # a revision of the first value held
        served["round-figure.json"] = one.read(at(2026, 11, 19, 12))
        one.close(at(2026, 11, 19, 12, 5), one.latest())
        served["round-closed.json"] = one.read(at(2026, 11, 19, 12, 10))
        served["rounds-group.json"] = json.loads(json.dumps(rounds_group(one.folders, at(2026, 11, 19, 12, 10))))

        two = World(self.root / "two", second_moves=[move("2026-11-12T10:30:00-05:00", "2026-11-09")])
        two.snapshot(at(2026, 11, 4, 16), {key: value for key, value in TO_6_NOV.items() if key < "2026-11-06"})
        two.save(at(2026, 11, 10, 20, 5), ROUND_2, expectation=EXPECTATION)
        two.save(at(2026, 11, 11, 18, 40), ROUND_2)  # after the first scheduled time: a note, no expectation
        served["round-postponed.json"] = two.read(at(2026, 11, 11, 18, 45), ROUND_2)

        three = World(self.root / "three")
        three.snapshot(at(2026, 10, 28, 6), TO_23_OCT)
        three.save(at(2026, 11, 3, 21), expectation=EXPECTATION)
        three.snapshot(at(2026, 11, 4, 9), TO_23_OCT | {"2026-10-30": None})  # the week first held without a value
        served["round-already-held.json"] = three.read(at(2026, 11, 4, 10))
        served["round-no-value.json"] = three.read(at(2026, 11, 6, 12))
        three.snapshot(at(2026, 11, 12, 6), TO_6_NOV)
        served["round-null-then-number.json"] = three.read(at(2026, 11, 18, 12))

        four = World(self.root / "four")  # the weekly source record edited after the week was first held
        four.save(at(2026, 11, 3, 21), expectation=EXPECTATION)
        four.snapshot(at(2026, 11, 5, 6), {key: value for key, value in TO_6_NOV.items() if key < "2026-11-06"})
        changed = write_changed_terms(self.root / "changed-content")
        four.folders = replace(four.folders, content=changed)
        served["round-terms-changed.json"] = four.read(at(2026, 11, 5, 12))  # withheld; the first held time kept
        four.snapshot(at(2026, 11, 6, 6), {key: value for key, value in TO_6_NOV.items() if key < "2026-11-06"},
                      content=changed)  # a refresh under the new terms
        served["round-terms-refreshed.json"] = four.read(at(2026, 11, 6, 12))  # first held withheld; the figure

        five = World(self.root / "five")  # the week revised and revised back (A, B, B, A): two revisions (A30)
        five.save(at(2026, 11, 3, 21), expectation=EXPECTATION)
        before = {key: value for key, value in TO_6_NOV.items() if key < "2026-11-06"}
        for day, value in ((5, "99259"), (6, "99301"), (7, "99301"), (8, "99259")):
            five.snapshot(at(2026, 11, day, 6), before | {"2026-10-30": value})
        served["round-revisions.json"] = five.read(at(2026, 11, 8, 12))

        six = World(self.root / "six")  # round 1 read from EIA's history file after its window closed, no expectation
        six.snapshot(at(2026, 10, 28, 6), TO_23_OCT)
        six.snapshot(at(2026, 11, 5, 9), {key: value for key, value in TO_6_NOV.items() if key < "2026-11-06"},
                     history_file=True, release="11/4/2026")
        served["round-history-file.json"] = six.read(at(2026, 11, 5, 12))
        self.assertEqual(served["round-history-file.json"]["publication"], {"date": "2026-11-04",
                                                                            "source": "history_file"})

        standing = World(self.root / "standing", standing=True)  # a standing round (13 Nov), its file named in the reply
        served["round-standing-open.json"] = standing.read(at(2026, 11, 12, 12), "eia-weekly:WDISTUS1:2026-11-13")

        refreshed = World(self.root / "refreshed")  # the open round read after one more snapshot (a refresh)
        refreshed.snapshot(at(2026, 10, 28, 6), TO_23_OCT)
        refreshed.snapshot(at(2026, 11, 2, 6), TO_23_OCT)
        served["round-open-refreshed.json"] = refreshed.read(at(2026, 11, 3, 21, 10))
        self.assertEqual(served["round-open-refreshed.json"]["before_entry"]["snapshot_ids"][0],
                         served["round-open.json"]["before_entry"]["snapshot_ids"][0])

        later = World(self.root / "later", standing=True)  # a week of the change first loaded after the saving time
        later.snapshot(at(2026, 10, 21, 6), TO_16_OCT)
        later.save(at(2026, 11, 3, 21), expectation=EXPECTATION)
        later.snapshot(at(2026, 11, 5, 9), TO_16_OCT | TO_23_OCT | {"2026-10-30": "99259"}, history_file=True,
                       release="11/4/2026")
        served["round-held-later.json"] = later.read(at(2026, 11, 5, 12))
        self.assertIs(served["round-held-later.json"]["expectation_of_record"]["held_when_saved"]["loaded_after"][
            "change_from_later"], True)

        early = World(self.root / "early")  # EIA's history file states a release a day before the window closed
        early.snapshot(at(2026, 10, 28, 6), TO_23_OCT)
        early.save(at(2026, 11, 3, 21), expectation=EXPECTATION)
        early.snapshot(at(2026, 11, 5, 9), TO_23_OCT | {"2026-10-30": "99259"}, history_file=True, release="11/3/2026")
        served["round-early-release.json"] = early.read(at(2026, 11, 5, 12))
        self.assertEqual(served["round-early-release.json"]["expectation_of_record"]["early_release"],
                         {"release_date": "2026-11-03", "close_day": "2026-11-04"})

        judged = World(self.root / "judged")  # a verdict of record, a revision after it, a later verdict
        judged.snapshot(at(2026, 10, 28, 6), TO_23_OCT)
        judged.save(at(2026, 11, 3, 21), expectation=EXPECTATION)
        judged.snapshot(at(2026, 11, 5, 6), TO_23_OCT | {"2026-10-30": "99259"})
        judged.judge(at(2026, 11, 5, 12), "held")
        judged.snapshot(at(2026, 11, 6, 6), TO_23_OCT | {"2026-10-30": "99300"})
        judged.save(at(2026, 11, 6, 9), text="TEST VALUE, not the owner's view: a note after the verdict.")
        judged.judge(at(2026, 11, 6, 10), "partly")
        served["round-verdict.json"] = judged.read(at(2026, 11, 6, 11))
        self.assertEqual((served["round-verdict.json"]["verdict_of_record"]["word"],
                          [one["word"] for one in served["round-verdict.json"]["later_verdicts"]],
                          len(served["round-verdict.json"]["verdict_of_record"]["revisions_after"])),
                         ("held", ["partly"], 1))

        words = World(self.root / "words")  # closed with words only while pending, then the figure and a verdict
        words.snapshot(at(2026, 10, 28, 6), TO_23_OCT)
        words.save(at(2026, 11, 3, 21), expectation=EXPECTATION)
        words.judge(at(2026, 11, 4, 16), None)
        words.snapshot(at(2026, 11, 5, 6), TO_23_OCT | {"2026-10-30": "99259"})
        words.save(at(2026, 11, 5, 9), text="TEST VALUE, not the owner's view: a note that reopens the round.")
        words.judge(at(2026, 11, 5, 10), "held")
        served["round-text-only.json"] = words.read(at(2026, 11, 5, 11))

        null = World(self.root / "null")  # Can't judge on EIA's null, then a value
        null.snapshot(at(2026, 10, 28, 6), TO_23_OCT)
        null.save(at(2026, 11, 3, 21), expectation=EXPECTATION)
        null.snapshot(at(2026, 11, 4, 6), TO_23_OCT | {"2026-10-30": None})
        null.judge(at(2026, 11, 4, 17), "cant_judge")
        null.snapshot(at(2026, 11, 11, 6), TO_23_OCT | {"2026-10-30": "99259"})
        served["round-null-verdict.json"] = null.read(at(2026, 11, 11, 12))
        self.assertEqual([one["from"] for one in served["round-null-verdict.json"]["verdict_of_record"][
            "revisions_after"]], [None])

        frozen = RoundFolders(trial=FROZEN_01 / "expectation-trial.json", ledger=FROZEN_01 / "release-rounds",
                              weekly=FROZEN_01 / "weekly", content=CONTENT_DIR)  # read only, never written
        served["round-release-note-01.json"] = json.loads(json.dumps(round_view(frozen, ROUND_1,
                                                                                at(2026, 11, 5, 12))))

        # Review Focus 1's chain: the frozen 0.1 note and closing, copied, then a 0.2 note and a closing with a verdict.
        mixed = World(self.root / "mixed")
        shutil.copyfile(FROZEN_01 / "expectation-trial.json", mixed.trial)
        for part in ("release-rounds", "weekly"):
            shutil.copytree(FROZEN_01 / part, self.root / "mixed" / part)
        mixed.save(at(2026, 11, 5, 12, 30), text="TEST VALUE, not the owner's view: a 0.2 note that reopens the round.")
        verdict = mixed.judge(at(2026, 11, 5, 13), "held")
        served["round-mixed-chain.json"] = mixed.read(at(2026, 11, 5, 13, 30))
        chain = served["round-mixed-chain.json"]
        self.assertEqual([(one["record_kind"], one["record_version"]) for one in chain["thread"]["records"]],
                         [("release_note", "release-note-0.1"), ("closing", "release-note-0.1"),
                          ("release_note", "release-note-0.2"), ("closing", "release-note-0.2")])
        self.assertEqual((chain["verdict_of_record"]["closing_id"], chain["verdict_of_record"]["word"]),
                         (verdict["note_id"], "held"))

        states = {name: reply["state"] for name, reply in served.items() if "state" in reply and name != "rounds-group.json"}
        self.assertEqual(states, {
            "round-planned.json": "planned", "round-open.json": "open", "round-recorded.json": "expectation_recorded",
            "round-waiting.json": "waiting", "round-figure.json": "figure_held", "round-closed.json": "closed",
            "round-postponed.json": "postponed", "round-already-held.json": "already_held",
            "round-no-value.json": "no_value", "round-null-then-number.json": "figure_held",
            "round-terms-changed.json": "withheld", "round-terms-refreshed.json": "figure_held",
            "round-revisions.json": "figure_held", "round-history-file.json": "figure_held",
            "round-standing-open.json": "open", "round-open-refreshed.json": "open",
            "round-held-later.json": "figure_held", "round-early-release.json": "figure_held",
            "round-verdict.json": "closed", "round-text-only.json": "closed", "round-null-verdict.json": "closed",
            "round-release-note-01.json": "closed", "round-mixed-chain.json": "closed"})
        self.assertEqual([(one["from"], one["value"]) for one in served["round-revisions.json"]["figure"]["revisions"]],
                         [("99259", "99301"), ("99301", "99259")])
        for name in ("round-terms-changed.json", "round-terms-refreshed.json"):  # the number under the old terms
            self.assertEqual((served[name]["figure"]["first_held"]["value_state"],
                              served[name]["figure"]["first_held"]["value"]), ("withheld", None), name)
        for name, reply in served.items():
            text = json.dumps(reply, ensure_ascii=False)
            self.assertNotIn(str(self.root), text, name)
            self.assertNotIn("second-order-round-fixtures", text, name)
            path = FIXTURES / name
            if os.environ.get(WRITE_FIXTURES) == "1":
                path.write_bytes((json.dumps(reply, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
            else:
                self.assertEqual(reply, json.loads(path.read_text(encoding="utf-8")),
                                 f"{name} is stale; regenerate it with {WRITE_FIXTURES}=1 python -B -m unittest discover "
                                 "-s tests -p test_fuels_round_fixtures.py")


if __name__ == "__main__":
    unittest.main()
