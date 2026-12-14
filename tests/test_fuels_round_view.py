"""The one read of a round of the expectation trial (fuels-round-view-0.1) and the rounds group the desk and fuels views
carry. Every world is SYNTHETIC, in a temporary folder; every text of the owner's is a marked test value."""
from dataclasses import replace
from datetime import date, datetime, timezone
import inspect
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from second_order import follow_ups, fuels_round_view, fuels_snapshots, fuels_standing, fuels_trial
from second_order.fuels_round_held import SET_DIFFERS, SET_DIFFERS_01, evidence
from second_order.fuels_round_notes import ROUNDS, TRIAL_UNREADABLE, parse_closing, parse_note, save_closing, save_note
from second_order.fuels_round_view import VIEW_VERSION, RoundFolders, round_view, rounds_group
from second_order.fuels_trial import TrialRefused, load_trial
from second_order.fuels_view import TERMS_CHANGED
from second_order.fuels_weekly_range import reference_weeks
from second_order.fuels_weekly_snapshots import WEEKLY_MISSING, load_weekly
from second_order.fuels_weekly_sources import CONTENT_DIR

from round_world import closing as closing_payload
from round_world import (ACCOUNT, CLOSING, EXPECTATION, ROUND_1, ROUND_2, SERIES_ID, Clock, evidence_of, five_years,
                         move, note, write_changed_terms, write_standing, write_trial, write_weekly)
from test_fuels_round_notes import BEFORE, OTHER, TO_23_OCT, TO_30_OCT, at

UTC = timezone.utc
FIVE_YEARS = {item["week"]: str(110000 + 1000 * number)  # SYNTHETIC levels for the five reference weeks of 30 Oct
              for number, item in enumerate(reference_weeks(date(2026, 10, 30)))}
NOT_HELD = {"reason": "SYNTHETIC: EIA did not publish the week", "recorded_on": "2026-11-03"}
MOVED = "2026-11-05T10:30:00-05:00"  # 15:30 UTC a day after the first scheduled time


def context_of(view: dict) -> dict | None:
    """The latest week held with a value, as the panel before entry shows it (None when it shows none)."""
    shown = view["before_entry"]["shown"]
    return {"week": shown["week"], "value": shown["value"]} if shown["state"] == "shown" else None


def path_of(round_id: str) -> str:
    return "/events/watch/" + round_id.replace(":", "%3A")


class HistoryFileFigure(unittest.TestCase):
    """Round 1 (the week ending 30 Oct 2026) read from EIA's history file (`--history-file`, fuels-weekly-snapshot-0.3):
    an API file of 28 Oct holds the weeks to 23 Oct; the history file, retrieved 5 Nov 09:00 UTC after the window
    closed, holds the weeks to 30 Oct and states the release of 4 Nov. No expectation was saved."""
    RETRIEVED = datetime(2026, 11, 5, 9, tzinfo=UTC)
    NOW = datetime(2026, 11, 5, 12, tzinfo=UTC)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.trial = write_trial(root / "expectation-trial.json")
        self.weekly, self.ledger = root / "weekly", root / "release-rounds"
        self.folders = RoundFolders(trial=self.trial, ledger=self.ledger, weekly=self.weekly, content=CONTENT_DIR)
        write_weekly(self.weekly, datetime(2026, 10, 28, 6, tzinfo=UTC), {**FIVE_YEARS, **TO_23_OCT})

    def history(self, weeks: dict | None = None, retrieved: datetime | None = None, release: str = "11/4/2026") -> str:
        return write_weekly(self.weekly, retrieved or self.RETRIEVED, {**FIVE_YEARS, **(weeks or TO_30_OCT)},
                            history_file=True, release=release)

    def api(self, retrieved: datetime, weeks: dict) -> str:
        return write_weekly(self.weekly, retrieved, {**FIVE_YEARS, **weeks})

    def read(self, now: datetime | None = None) -> dict:
        view = round_view(self.folders, ROUND_1, now or self.NOW)
        self.assertIsNotNone(view)
        self.assertEqual((view["view_version"], VIEW_VERSION), ("fuels-round-view-0.4", "fuels-round-view-0.4"))
        return view

    def source(self, snapshot_id: str) -> dict:
        block = next(s for s in load_weekly(self.weekly)["snapshots"] if s["snapshot_id"] == snapshot_id)["source_file"]
        return {"kind": "history_file", "url": block["url"], "sha256": block["sha256"],
                "last_modified": block["last_modified"], "release_date": block["release_date"]}

    def test_the_figure_names_its_history_file(self):
        held = self.history()
        view = self.read()
        figure, source = view["figure"], self.source(held)
        self.assertEqual((source["url"], source["release_date"], source["last_modified"]),
                         ("https://www.eia.gov/dnav/pet/hist_xls/WDISTUS1w.xls", "2026-11-04",
                          "Wed, 02 Dec 2026 15:39:05 GMT"))
        self.assertEqual(figure["first_value"], {"snapshot_id": held, "retrieved_at": "2026-11-05T09:00:00+00:00",
                                                 "value": "99259", "source": source})
        self.assertEqual(figure["first_held"], {**figure["first_value"], "state": "verified", "problem": None,
                                                "value_state": "value"})
        self.assertEqual(view["publication"], {"date": "2026-11-04", "source": "history_file"})
        self.assertEqual((view["state"], view["missed"], view["expectation_of_record"], view["thread"]["records"]),
                         ("figure_held", True, None, []))
        self.assertEqual(figure["previous"], {"week": "2026-10-23", "value": "102824"})
        self.assertEqual(figure["range"]["state"], "computed")
        self.assertIs(view["synthetic"], True)

    def test_no_publication_when_the_file_holds_a_later_week(self):
        held = self.history({**TO_30_OCT, "2026-11-06": "98000"}, datetime(2026, 11, 12, 9, tzinfo=UTC), "11/11/2026")
        view = self.read(datetime(2026, 11, 12, 12, tzinfo=UTC))
        self.assertEqual(view["figure"]["first_value"]["source"], self.source(held))
        self.assertIsNone(view["publication"])

    def test_api_files_give_no_source_and_no_publication(self):
        self.api(self.RETRIEVED, TO_30_OCT)
        view = self.read()
        self.assertEqual((view["figure"]["first_value"]["source"], view["figure"]["first_held"]["source"],
                          view["publication"]), (None, None, None))

    def test_a_history_file_without_the_week_leaves_the_round_waiting(self):
        held = self.history(TO_23_OCT)
        view = self.read()
        self.assertEqual((view["state"], view["figure"]["state"], view["publication"]), ("waiting", "not_held", None))
        self.assertEqual(view["figure"]["newest_without_week"], {"snapshot_id": held,
                                                                 "retrieved_at": "2026-11-05T09:00:00+00:00",
                                                                 "source": self.source(held)})

    def test_a_later_api_file_with_the_same_value_adds_no_revision(self):
        held = self.history()
        self.api(datetime(2026, 11, 6, 9, tzinfo=UTC), TO_30_OCT)
        figure = self.read(datetime(2026, 11, 6, 12, tzinfo=UTC))["figure"]
        self.assertEqual((figure["revisions"], figure["first_value"]["source"]), ([], self.source(held)))

    def test_a_later_api_file_with_another_value_is_a_revision(self):
        held = self.history()
        later = self.api(datetime(2026, 11, 6, 9, tzinfo=UTC), {**TO_23_OCT, "2026-10-30": "99300"})
        view = self.read(datetime(2026, 11, 6, 12, tzinfo=UTC))
        self.assertEqual(view["figure"]["revisions"], [{"snapshot_id": later,
                                                        "retrieved_at": "2026-11-06T09:00:00+00:00",
                                                        "from": "99259", "value": "99300", "source": None}])
        self.assertEqual(view["figure"]["first_value"]["source"], self.source(held))
        self.assertEqual(view["publication"], {"date": "2026-11-04", "source": "history_file"})


def utc(*parts) -> datetime:
    return datetime(*parts, tzinfo=UTC)


class StandingRounds(unittest.TestCase):
    """The two-round trial (weeks ending 30 Oct and 6 Nov 2026) and an approved standing file from the week ending
    13 Nov: round 3 opens when round 2's window closes (11 Nov 15:30 UTC) and closes 18 Nov at 15:30 UTC."""
    STANDING_1 = "eia-weekly:WDISTUS1:2026-11-13"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.trial = write_trial(self.root / "expectation-trial.json")
        self.standing = write_standing(self.root / "standing-round.json")
        self.ledger = self.root / "release-rounds"
        self.folders = RoundFolders(trial=self.trial, ledger=self.ledger, weekly=self.root / "weekly",
                                    content=CONTENT_DIR, standing=self.standing)

    def items(self, now: datetime) -> list[str]:
        return [item["id"] for item in rounds_group(self.folders, now)["items"]]

    def test_an_open_standing_round_reads_from_the_standing_file(self):
        reply = round_view(self.folders, self.STANDING_1, utc(2026, 11, 12, 12))
        self.assertEqual((reply["view_version"], reply["schedule_file"], reply["state"]),
                         ("fuels-round-view-0.4", "standing", "open"))
        self.assertEqual((reply["round"]["round"], reply["round"]["scheduled"]), (3, "2026-11-18T10:30:00-05:00"))
        self.assertEqual(reply["trial"]["sha256"], fuels_standing.load_standing(self.standing)[1])
        self.assertEqual(list(reply).index("schedule_file"), list(reply).index("trial") + 1)

    def test_a_trial_round_names_the_trial_file(self):
        reply = round_view(self.folders, ROUND_1, utc(2026, 11, 3, 21))
        self.assertEqual((reply["schedule_file"], reply["trial"]["sha256"]),
                         ("trial", fuels_trial.load_trial(self.trial)[1]))

    def test_a_round_in_neither_file_has_no_schedule_file(self):
        reply = round_view(self.folders, self.STANDING_1, utc(2026, 11, 11, 15, 29))  # not open yet, no record
        self.assertIsNone(reply)
        self.assertIsNone(round_view(self.folders, "eia-weekly:WDISTUS1:2026-11-20", utc(2026, 11, 12)))

    def test_a_proposed_standing_file_makes_its_rounds_planned(self):
        write_standing(self.standing, status="proposed")
        reply = round_view(self.folders, self.STANDING_1, utc(2026, 11, 19, 12))
        self.assertEqual((reply["state"], reply["missed"], reply["schedule_file"]), ("planned", False, "standing"))
        self.assertEqual(reply["trial"]["status"], "proposed")

    def test_a_missed_standing_round_stays_readable(self):
        reply = round_view(self.folders, self.STANDING_1, utc(2026, 11, 19, 12))
        self.assertEqual((reply["state"], reply["missed"]), ("waiting", True))

    def test_the_group_lists_the_trial_rounds_and_the_last_two_standing_rounds(self):
        later = ["eia-weekly:WDISTUS1:2026-11-27", "eia-weekly:WDISTUS1:2026-12-04"]
        self.assertEqual(self.items(utc(2026, 12, 2, 16)), [ROUND_1, ROUND_2, *later])
        parts = fuels_round_view._world(self.folders)["standing_part"]
        self.assertEqual((parts["state"], parts["status"]), ("ready", "approved"))
        body = parse_note(json.dumps(note(parent_note_id=None, expectation=EXPECTATION,
                                          evidence_sha256=evidence_of(self.root / "weekly")["sha256"])).encode("utf-8"))
        save_note(self.ledger, self.trial, self.root / "weekly", self.STANDING_1, body, ACCOUNT,
                  Clock(utc(2026, 11, 12, 12)), standing_path=self.standing)
        self.assertEqual(self.items(utc(2026, 12, 2, 16)), [ROUND_1, ROUND_2, self.STANDING_1, *later])

    def test_the_committed_standing_file_adds_nothing_before_round_2_closes(self):
        folders = replace(self.folders, standing=fuels_standing.STANDING_PATH)
        record, _ = fuels_standing.load_standing(fuels_standing.STANDING_PATH)
        self.assertEqual(self.items_of(folders, utc(2026, 12, 9, 15, 29, 59)), [ROUND_1, ROUND_2])
        group = rounds_group(folders, utc(2026, 12, 9, 15, 30))
        self.assertEqual([item["id"] for item in group["items"]][:2], [ROUND_1, ROUND_2])
        [third] = group["items"][2:]
        listed = next((one for one in record["exceptions"] if one["week_ending"] == "2026-12-11"), None)
        scheduled = listed["scheduled"] if listed else "2026-12-16T10:30:00-05:00"
        self.assertEqual((third["round"], third["week_ending"], third["first_scheduled"]),
                         (3, "2026-12-11", fuels_trial.instant(scheduled).astimezone(UTC).isoformat()))
        self.assertEqual(third["state"], "planned" if record["status"] == "proposed" else "open")

    def test_the_group_lists_a_rolled_out_standing_round_with_a_record_in_week_order(self):
        body = parse_note(json.dumps(note(parent_note_id=None, expectation=EXPECTATION,
                                          evidence_sha256=evidence_of(self.root / "weekly")["sha256"])).encode("utf-8"))
        save_note(self.ledger, self.trial, self.root / "weekly", self.STANDING_1, body, ACCOUNT,
                  Clock(utc(2026, 11, 12, 12)), standing_path=self.standing)
        ids = self.items(utc(2026, 12, 9, 16))
        self.assertEqual(ids, [ROUND_1, ROUND_2, self.STANDING_1, "eia-weekly:WDISTUS1:2026-12-04",
                               "eia-weekly:WDISTUS1:2026-12-11"])

    @staticmethod
    def items_of(folders: RoundFolders, now: datetime) -> list[str]:
        return [item["id"] for item in rounds_group(folders, now)["items"]]

    def test_an_unreadable_or_overlapping_standing_file_gives_the_group_its_sentence(self):
        self.standing.write_bytes(b"{")
        group = rounds_group(self.folders, utc(2026, 12, 2, 16))
        self.assertEqual((group["state"], group["items"]), ("unreadable", []))
        self.assertTrue(group["problem"].startswith("The standing round file cannot be read:"), group["problem"])
        reply = round_view(self.folders, ROUND_1, utc(2026, 11, 3, 21))
        self.assertEqual((reply["schedule_file"], reply["state"]), ("trial", "open"))
        write_standing(self.standing, from_week="2026-11-06")
        group = rounds_group(self.folders, utc(2026, 12, 2, 16))
        self.assertEqual(group["state"], "unreadable")
        self.assertTrue(group["problem"].endswith("expected a week after the trial's last round"), group["problem"])

    def test_a_round_with_a_record_names_the_standing_file_that_cannot_be_read(self):
        body = parse_note(json.dumps(note(parent_note_id=None, expectation=EXPECTATION,
                                          evidence_sha256=evidence_of(self.root / "weekly")["sha256"])).encode("utf-8"))
        save_note(self.ledger, self.trial, self.root / "weekly", self.STANDING_1, body, ACCOUNT,
                  Clock(utc(2026, 11, 12, 12)), standing_path=self.standing)
        self.standing.write_bytes(b"{")
        reply = round_view(self.folders, self.STANDING_1, utc(2026, 11, 19, 12))
        self.assertEqual((reply["trial"]["state"], reply["schedule_file"], reply["state"]),
                         ("unreadable", None, "not_in_file"))
        self.assertTrue(reply["trial"]["problem"].startswith("The standing round file cannot be read:"))

    def test_without_a_standing_folder_nothing_changes(self):
        folders = replace(self.folders, standing=None)
        self.assertEqual(self.items_of(folders, utc(2026, 12, 2, 16)), [ROUND_1, ROUND_2])
        self.assertIsNone(round_view(folders, self.STANDING_1, utc(2026, 11, 12, 12)))


class EveryRound(unittest.TestCase):
    """The standing world of StandingRounds: every standing week listed back to from_week, for the call record."""
    WEEKS = [f"eia-weekly:WDISTUS1:2026-{week}" for week in ("11-13", "11-20", "11-27", "12-04")]

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.trial = write_trial(self.root / "expectation-trial.json")
        self.standing = write_standing(self.root / "standing-round.json")
        self.ledger = self.root / "release-rounds"
        self.folders = RoundFolders(trial=self.trial, ledger=self.ledger, weekly=self.root / "weekly",
                                    content=CONTENT_DIR, standing=self.standing)

    def test_every_standing_week_is_listed_back_to_from_week(self):
        now = utc(2026, 12, 9, 12)
        group = fuels_round_view.every_round(self.folders, now)
        self.assertEqual((group["state"], group["problem"]), ("ready", None))
        self.assertEqual([read["round_id"] for read in group["reads"]], [ROUND_1, ROUND_2, *self.WEEKS])
        self.assertEqual([item["id"] for item in rounds_group(self.folders, now)["items"]],
                         [ROUND_1, ROUND_2, *self.WEEKS[2:]])
        self.assertEqual(group["reads"][3], round_view(self.folders, self.WEEKS[1], now))
        # The weeks the round page would wait on with their threads open: no snapshot holds any of them yet.
        self.assertEqual(group["refresh_due"], [ROUND_1, ROUND_2, *self.WEEKS[:3]])

    def test_a_missed_week_stays_listed(self):
        now = utc(2026, 12, 9, 12)
        reads = {read["round_id"]: read for read in fuels_round_view.every_round(self.folders, now)["reads"]}
        self.assertIs(reads[self.WEEKS[0]]["missed"], True)
        self.assertIs(reads[self.WEEKS[1]]["missed"], True)
        listed = [item["id"] for item in rounds_group(self.folders, now)["items"]]
        self.assertNotIn(self.WEEKS[0], listed)
        self.assertNotIn(self.WEEKS[1], listed)

    def test_every_round_refuses_as_the_group_does(self):
        now = utc(2026, 12, 9, 12)
        self.ledger.mkdir()
        (self.ledger / "000001.json").write_bytes(b"{not json")
        problem = follow_ups.ledger_of(self.ledger, ledger=ROUNDS)[1]["problem"]
        self.assertIn("The saved round notes are inconsistent", problem)
        self.assertEqual(fuels_round_view.every_round(self.folders, now),
                         {"state": "unreadable", "problem": problem, "reads": [], "refresh_due": []})
        missing = replace(self.folders, trial=self.root / "no-such-trial.json")
        self.assertEqual(fuels_round_view.every_round(missing, now), {
            "state": "unreadable", "problem": "The rounds could not be read on this machine (FileNotFoundError)",
            "reads": [], "refresh_due": []})

    def test_every_round_never_fetches(self):
        with mock.patch("socket.socket", side_effect=AssertionError("a read opened a socket")):
            group = fuels_round_view.every_round(self.folders, utc(2026, 12, 9, 12))
        self.assertEqual(group["state"], "ready")


class RoundWorld(unittest.TestCase):
    """Round 1: the week ending 30 Oct 2026, first scheduled for 4 Nov 10:30 New York (15:30 UTC). Round 2: the week
    ending 6 Nov, scheduled for 11 Nov 10:30 New York. Each world starts with no weekly snapshot and no record."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.fresh("world")

    def fresh(self, name: str, content: Path = CONTENT_DIR) -> None:
        """A new world in its own folder: the trial file, no snapshot, no record."""
        root = self.root / name
        root.mkdir()
        self.trial = write_trial(root / "expectation-trial.json")
        self.weekly = root / "weekly"
        self.ledger = root / "release-rounds"
        self.folders = RoundFolders(trial=self.trial, ledger=self.ledger, weekly=self.weekly, content=content)
        self.clock = Clock(BEFORE)

    def history(self) -> list[dict]:
        return follow_ups.history(self.ledger, ledger=ROUNDS)

    def save(self, when: datetime | None = None, round_id: str = ROUND_1, **fields) -> dict:
        """Save a note through the strict request parser, with the latest record as its parent."""
        if when is not None:
            self.clock.now = when
        past = self.history()
        content = self.folders.content
        body = json.dumps(note(parent_note_id=past[-1]["note_id"] if past else None,
                               evidence_sha256=evidence_of(self.weekly, content=content)["sha256"],
                               **fields)).encode("utf-8")
        return save_note(self.ledger, self.trial, self.weekly, round_id, parse_note(body), ACCOUNT, self.clock,
                         content=content)

    def close(self, closes: str, round_id: str = ROUND_1) -> dict:
        body = json.dumps(closing_payload(parent_note_id=self.history()[-1]["note_id"], closes=closes)).encode("utf-8")
        return save_closing(self.ledger, round_id, parse_closing(body), ACCOUNT, self.clock,
                            {"words": [], "against": None})

    def snapshot(self, retrieved: datetime, weeks: dict, **options) -> str:
        return write_weekly(self.weekly, retrieved, weeks, **options)

    def read(self, now: datetime, round_id: str = ROUND_1) -> dict:
        view = round_view(self.folders, round_id, now)
        self.assertIsNotNone(view)
        self.assertEqual((view["view_version"], view["provider_called"]), (VIEW_VERSION, False))
        return view


class RoundView(RoundWorld):
    """The round's reads, each world with no publication time unless it says otherwise."""

    def read(self, now: datetime, round_id: str = ROUND_1) -> dict:
        """The round's read; in every world it never fetches and knows no publication time."""
        view = super().read(now, round_id)
        self.assertIsNone(view["publication"])
        self.assertEqual(view["round_id"], round_id)
        return view

    def test_the_check_is_repeated_on_a_read(self):
        record = self.save(expectation=EXPECTATION)
        self.assertIs(record["basis"]["data"]["week_held"], False)
        view = self.read(at(3, 22))
        self.assertNotIn("synthetic", view)  # no snapshot: no figure read from a made-up one
        self.assertEqual(view["state"], "expectation_recorded")
        self.assertIs(view["expectation_of_record"]["held_before_saved"], False)
        self.snapshot(at(3, 20), TO_30_OCT)  # retrieved before the note's saving time, listing the week
        view = self.read(at(3, 22))
        self.assertIs(view["expectation_of_record"]["held_before_saved"], True)
        self.assertEqual(view["thread"]["records"], [{**record, "held_before_saved": True}])
        self.assertEqual(view["expectation_of_record"]["basis"], record["basis"])  # the saved basis is as it was
        self.assertEqual(view["state"], "already_held")

    def test_expectation_of_record(self):
        first = self.snapshot(datetime(2026, 10, 28, 6, tzinfo=UTC), TO_23_OCT)
        record = self.save(expectation=EXPECTATION)
        view = self.read(at(3, 22))
        self.assertEqual(view["expectation_of_record"], {
            "note_id": record["note_id"], "expectation": EXPECTATION, "saved_at": "2026-11-03T21:12:00+00:00",
            "lead_seconds": 65880, "basis": record["basis"], "held_before_saved": False,
            "held_when_saved": {
                "set": {"state": "matches", "problem": None}, "shown": record["basis"]["shown"],
                "shown_from": "record", "snapshots": [{"snapshot_id": first, "retrieved_at": "2026-10-28T06:00:00+00:00"}],
                "loaded_after": {"state": "computed", "problem": None, "weeks": [], "change_from_later": None}},
            "early_release": None})
        self.assertEqual(view["expectation_of_record"]["basis"]["data"], {
            "store": "verified", "problem": None, "snapshots_checked": 1, "newest_snapshot_id": first,
            "newest_retrieved_at": "2026-10-28T06:00:00+00:00", "latest_week_held": "2026-10-23", "week_held": False})
        self.assertEqual(view["later_expectations"], [])
        self.assertEqual((view["state"], view["in_file"], view["missed"], view["postponed"]),
                         ("expectation_recorded", True, False, False))
        self.assertEqual(view["trial"], {
            "state": "ready", "problem": None, "status": "approved", "sha256": load_trial(self.trial)[1],
            "schedule_source": {"title": "SYNTHETIC: EIA schedule",
                                "url": "https://www.eia.gov/petroleum/supply/weekly/schedule.php",
                                "read_on": "2026-11-01"}})
        self.assertEqual(view["ledger"], {"state": "valid", "problem": None, "latest": record["note_id"]})
        self.assertEqual(view["thread"], {"state": "open", "latest_note_id": record["note_id"],
                                          "records": [{**record, "held_before_saved": False}]})
        self.assertEqual(view["held_now"]["week_held"], False)
        self.assertEqual(context_of(view), {"week": "2026-10-23", "value": "102824"})
        self.assertIs(view["synthetic"], True)  # the context figure comes from the test fake's snapshot
        self.assertEqual(view["figure"]["state"], "not_held")

    def test_figure_held(self):
        held = self.snapshot(datetime(2026, 11, 18, 5, 56, 40, tzinfo=UTC), {**TO_30_OCT, **FIVE_YEARS})
        view = self.read(at(18, 6))
        figure = view["figure"]
        self.assertEqual(view["state"], "figure_held")
        self.assertIs(view["synthetic"], True)  # the figure comes from the test fake's snapshot, as on the weekly view
        self.assertEqual(figure["first_value"], {"snapshot_id": held, "retrieved_at": "2026-11-18T05:56:40+00:00",
                                                 "value": "99259", "source": None})
        self.assertEqual(figure["first_held"], {**figure["first_value"], "state": "verified", "problem": None,
                                                "value_state": "value"})  # the first value's own snapshot
        self.assertEqual((figure["state"], figure["problem"]), ("value", None))
        self.assertEqual(figure["previous"], {"week": "2026-10-23", "value": "102824"})
        self.assertEqual((figure["change"], figure["change_problem"]), ({"value": "-3565", "word": "draw"}, None))
        self.assertEqual((figure["range"]["state"], figure["range"]["low"], figure["range"]["high"],
                          figure["range"]["position"]), ("computed", "110000", "114000", "below"))
        self.assertEqual((figure["revisions"], figure["newest_without_week"]), ([], None))
        self.assertEqual(context_of(view), {"week": "2026-10-30", "value": "99259"})
        self.assertIs(view["missed"], True)  # the window closed with no expectation of record
        self.fresh("no week before")  # the change needs both weeks, seven days apart; the range its five weeks
        self.snapshot(at(18, 6), {"2026-10-16": "103907", "2026-10-30": "99259"})
        figure = self.read(at(18, 7))["figure"]
        self.assertEqual((figure["state"], figure["previous"], figure["change"], figure["change_problem"]),
                         ("value", None, None, "No figure is held for the week ending 23 October 2026."))
        self.assertEqual(figure["range"]["state"], "unavailable")

    def test_figures_not_made_up_are_not_marked(self):
        # A snapshot whose entries carry no SYNTHETIC marker, as EIA's own replies do (its values are still made up
        # here), gives the figure and the context without the test-data mark.
        scratch = self.root / "scratch-weekly"
        write_weekly(scratch, at(5, 6), TO_30_OCT)
        (payload,) = load_weekly(scratch)["snapshots"]
        del payload["snapshot_id"]
        payload["series"][SERIES_ID]["metadata"]["api_version"] = "2.1.0"  # the only marker the fake leaves
        snapshot_id, _ = fuels_snapshots.write(self.weekly, payload)
        view = self.read(at(5, 9))
        self.assertEqual((view["state"], view["figure"]["first_value"]["snapshot_id"], context_of(view)),
                         ("figure_held", snapshot_id, {"week": "2026-10-30", "value": "99259"}))
        self.assertNotIn("synthetic", view)

    def test_revision_keeps_the_first_value(self):
        first = self.snapshot(at(18, 6), TO_30_OCT)
        self.snapshot(at(19, 6), TO_30_OCT)  # the same value again: not a revision
        later = self.snapshot(at(20, 6), {**TO_23_OCT, "2026-10-30": "99300"})
        figure = self.read(at(20, 7))["figure"]
        self.assertEqual((figure["first_value"]["snapshot_id"], figure["first_value"]["value"]), (first, "99259"))
        self.assertEqual(figure["revisions"], [{"snapshot_id": later, "retrieved_at": "2026-11-20T06:00:00+00:00",
                                                "from": "99259", "value": "99300", "source": None}])
        self.snapshot(at(21, 6), {**TO_23_OCT, "2026-10-30": "99300"})  # repeats the value shown last: no revision
        null = self.snapshot(at(22, 6), {**TO_23_OCT, "2026-10-30": None})  # a later null is said too
        view = self.read(at(22, 7))
        self.assertEqual(view["figure"]["revisions"], [
            {"snapshot_id": later, "retrieved_at": "2026-11-20T06:00:00+00:00",
             "from": "99259", "value": "99300", "source": None},
            {"snapshot_id": null, "retrieved_at": "2026-11-22T06:00:00+00:00",
             "from": "99300", "value": None, "source": None}])
        self.assertEqual((view["state"], view["figure"]["first_value"]["value"]), ("figure_held", "99259"))

    def test_revisions_follow_the_values_in_order(self):
        """A18, A30: four verified snapshots give the week A, B, B, A: two revisions, A to B and B to A, each naming the
        value shown just before it, and the first value held stays A. A null between two values gives two revisions
        too: the value to no value, then no value to the value."""
        s1 = self.snapshot(at(18, 6), TO_30_OCT)
        s2 = self.snapshot(at(19, 6), {**TO_23_OCT, "2026-10-30": "99300"})
        self.snapshot(at(20, 6), {**TO_23_OCT, "2026-10-30": "99300"})  # repeats the value shown last: no revision
        s4 = self.snapshot(at(21, 6), TO_30_OCT)
        view = self.read(at(21, 7))
        self.assertEqual((view["state"], view["figure"]["first_value"]), ("figure_held", {
            "snapshot_id": s1, "retrieved_at": "2026-11-18T06:00:00+00:00", "value": "99259", "source": None}))
        self.assertEqual(view["figure"]["revisions"], [
            {"snapshot_id": s2, "retrieved_at": "2026-11-19T06:00:00+00:00",
             "from": "99259", "value": "99300", "source": None},
            {"snapshot_id": s4, "retrieved_at": "2026-11-21T06:00:00+00:00",
             "from": "99300", "value": "99259", "source": None}])
        self.fresh("a null between two values")
        first = self.snapshot(at(18, 6), TO_30_OCT)
        null = self.snapshot(at(19, 6), {**TO_23_OCT, "2026-10-30": None})
        back = self.snapshot(at(20, 6), TO_30_OCT)
        figure = self.read(at(20, 7))["figure"]
        self.assertEqual((figure["state"], figure["first_value"]["snapshot_id"]), ("value", first))
        self.assertEqual(figure["revisions"], [
            {"snapshot_id": null, "retrieved_at": "2026-11-19T06:00:00+00:00",
             "from": "99259", "value": None, "source": None},
            {"snapshot_id": back, "retrieved_at": "2026-11-20T06:00:00+00:00",
             "from": None, "value": "99259", "source": None}])

    def test_a_first_held_value_that_does_not_verify_is_never_sent(self):
        """A29: the first snapshot lists the week with a number under terms that no longer match the committed record.
        First held keeps its snapshot, time, verification state and reason, marks the value withheld, and the number is
        nowhere in the reply; a later snapshot that verifies gives the first value held, and First held stays withheld."""
        changed = write_changed_terms(self.root / "changed-content")
        old = self.snapshot(at(5, 6), {**TO_23_OCT, "2026-10-30": "98765"}, content=changed)
        withheld = {"snapshot_id": old, "retrieved_at": "2026-11-05T06:00:00+00:00", "state": "terms_changed",
                    "problem": TERMS_CHANGED, "value_state": "withheld", "value": None, "source": None}
        view = self.read(at(5, 9))
        self.assertEqual((view["state"], view["figure"]["state"], view["figure"]["problem"]),
                         ("withheld", "withheld", TERMS_CHANGED))
        self.assertEqual((view["figure"]["first_held"], view["figure"]["first_value"]), (withheld, None))
        self.assertNotIn("98765", json.dumps(view))
        new = self.snapshot(at(6, 6), TO_30_OCT)
        view = self.read(at(6, 9))
        self.assertEqual((view["state"], view["figure"]["first_held"], view["figure"]["revisions"]),
                         ("figure_held", withheld, []))
        self.assertEqual(view["figure"]["first_value"], {"snapshot_id": new, "retrieved_at": "2026-11-06T06:00:00+00:00",
                                                         "value": "99259", "source": None})
        self.assertNotIn("98765", json.dumps(view))

    def test_newest_snapshot_without_the_week(self):
        earlier = self.snapshot(at(5, 6), TO_30_OCT)
        newest = self.snapshot(at(5, 7), TO_23_OCT)
        view = self.read(at(5, 8))
        self.assertEqual(view["state"], "figure_held")
        self.assertEqual(view["figure"]["first_value"]["snapshot_id"], earlier)
        self.assertEqual(view["figure"]["newest_without_week"], {"snapshot_id": newest,
                                                                 "retrieved_at": "2026-11-05T07:00:00+00:00",
                                                                 "source": None})
        refused = self.snapshot(at(5, 9), {}, state="refused")  # the series refused at the newest retrieval
        view = self.read(at(5, 10))
        self.assertEqual((view["state"], view["figure"]["first_value"]["value"]), ("figure_held", "99259"))
        self.assertEqual(view["figure"]["newest_without_week"]["snapshot_id"], refused)
        self.assertIsNone(context_of(view))  # the newest snapshot gives no figure for the series

    # One-series files (fuels refresh --weekly-only --series): a round reads its series' own newest file, and a file of
    # another series says nothing about it.
    def test_a_one_series_file_gives_the_figure_with_its_own_capture_time(self):
        self.snapshot(at(1, 12), TO_23_OCT)
        alone = self.snapshot(at(5, 12), TO_30_OCT, alone=True)
        view = self.read(at(5, 13))
        self.fresh("full")
        full = self.snapshot(at(5, 12), TO_30_OCT)
        expected = self.read(at(5, 13))
        self.assertEqual(view["state"], "figure_held")
        self.assertEqual((view["figure"]["first_held"]["snapshot_id"], view["figure"]["first_held"]["retrieved_at"]),
                         (alone, "2026-11-05T12:00:00+00:00"))
        same = lambda figure: json.loads(json.dumps(figure).replace(alone, "FILE").replace(full, "FILE"))  # noqa: E731
        self.assertEqual(same(view["figure"]), same(expected["figure"]))

    def test_a_second_one_series_file_keeps_the_first_held(self):
        self.snapshot(at(1, 12), TO_23_OCT)
        first = self.snapshot(at(5, 12), TO_30_OCT, alone=True)
        self.snapshot(at(6, 12), TO_30_OCT, alone=True)
        figure = self.read(at(6, 13))["figure"]
        self.assertEqual((figure["first_held"]["snapshot_id"], figure["first_value"]["snapshot_id"]), (first, first))
        self.assertEqual(figure["revisions"], [])

    def test_a_newer_file_of_another_series_does_not_hide_the_week(self):
        self.snapshot(at(1, 12), TO_23_OCT)
        self.snapshot(at(5, 12), TO_30_OCT, alone=True)
        before = self.read(at(5, 13))
        self.snapshot(at(7, 12), {"2026-10-30": "8000"}, series_id="WGTSTUS1", alone=True)
        view = self.read(at(7, 13))
        self.assertEqual(view["state"], "figure_held")
        self.assertIsNone(view["figure"]["newest_without_week"])
        self.assertIsNotNone(context_of(before))
        self.assertEqual(context_of(view), context_of(before))

    def test_a_newer_file_of_another_series_does_not_make_the_round_behind(self):
        self.snapshot(at(2, 12), TO_23_OCT)
        self.snapshot(at(20, 12), {"2026-10-30": "8000"}, series_id="WGTSTUS1", alone=True)
        self.assertEqual(self.read(at(21, 12))["state"], "waiting")

    def as_real(self, snapshot_id: str) -> str:
        """The file rewritten without the fake's SYNTHETIC markers, as a real refresh would hold it; re-hashed."""
        path = self.weekly / f"{snapshot_id}.json"
        payload = json.loads(path.read_bytes())
        for entry in payload["series"].values():
            metadata = entry.get("metadata") or {}
            for key in ("api_version", "title"):
                if str(metadata.get(key) or "").startswith("SYNTHETIC"):
                    metadata[key] = "2.1.8"
        path.unlink()
        return fuels_snapshots.write(self.weekly, payload)[0]

    def test_the_synthetic_mark_follows_the_context_file_not_a_newer_file_of_another_series(self):
        self.snapshot(at(1, 12), TO_23_OCT)  # the fake's file: the context figure is read from it
        self.as_real(self.snapshot(at(3, 12), {"2026-10-23": "8000"}, series_id="WGTSTUS1", alone=True))
        view = self.read(BEFORE)
        self.assertEqual(context_of(view), {"week": "2026-10-23", "value": "102824"})
        self.assertIs(view.get("synthetic"), True)

    def test_a_newer_synthetic_file_of_another_series_does_not_mark_a_real_context(self):
        self.as_real(self.snapshot(at(1, 12), TO_23_OCT))
        self.snapshot(at(3, 12), {"2026-10-23": "8000"}, series_id="WGTSTUS1", alone=True)
        view = self.read(BEFORE)
        self.assertEqual(context_of(view), {"week": "2026-10-23", "value": "102824"})
        self.assertNotIn("synthetic", view)

    def test_null_first_then_a_number(self):
        early = self.save(at(4, 5), expectation=EXPECTATION)
        s1 = self.snapshot(at(4, 6), {**TO_23_OCT, "2026-10-30": None})
        self.assertEqual(self.read(at(4, 8))["state"], "already_held")
        view = self.read(at(4, 16))
        null = {"snapshot_id": s1, "retrieved_at": "2026-11-04T06:00:00+00:00", "state": "verified", "problem": None,
                "value_state": "no_value", "value": None,
                "source": None}  # EIA's null, which verifies: not a withheld value
        self.assertEqual(view["state"], "no_value")
        self.assertEqual((view["figure"]["state"], view["figure"]["first_held"], view["figure"]["first_value"]),
                         ("no_value", null, None))
        self.assertEqual(view["figure"]["problem"], "EIA gave no value for the week ending 30 October 2026.")
        s2 = self.snapshot(at(11, 6), TO_30_OCT)
        view = self.read(at(11, 7))
        self.assertEqual(view["state"], "figure_held")
        self.assertEqual(view["figure"]["first_value"], {"snapshot_id": s2,
                                                         "retrieved_at": "2026-11-11T06:00:00+00:00", "value": "99259",
                                                         "source": None})
        self.assertEqual((view["figure"]["first_held"], view["figure"]["revisions"]), (null, []))
        self.assertEqual((view["expectation_of_record"]["note_id"], view["expectation_of_record"]["held_before_saved"]),
                         (early["note_id"], False))
        self.close(early["note_id"])
        self.assertEqual(self.read(at(11, 8))["state"], "closed")

    def test_every_other_state(self):
        with self.subTest("planned"):
            self.fresh("planned")
            write_trial(self.trial, status="proposed")
            view = self.read(at(3, 9))
            self.assertEqual((view["state"], view["trial"]["status"], view["in_file"]), ("planned", "proposed", True))
            view = self.read(at(5, 9))  # after the first scheduled time: a planned round is never missed
            self.assertEqual((view["state"], view["missed"]), ("planned", False))
        with self.subTest("open"):
            self.fresh("open")
            self.snapshot(datetime(2026, 10, 28, 6, tzinfo=UTC), TO_23_OCT)
            view = self.read(BEFORE)
            self.assertEqual((view["state"], view["missed"], view["postponed"]), ("open", False, False))
            self.assertEqual((view["expectation_of_record"], view["thread"]),
                             (None, {"state": None, "latest_note_id": None, "records": []}))
            self.assertIs(view["synthetic"], True)  # no figure, but the context comes from a made-up snapshot
        with self.subTest("expectation_recorded"):
            self.fresh("recorded")
            self.save(expectation=EXPECTATION)
            self.assertEqual(self.read(at(4, 15, 29, 59))["state"], "expectation_recorded")
        with self.subTest("postponed"):
            self.fresh("postponed")
            write_trial(self.trial, moves=[move(MOVED)])
            view = self.read(at(4, 16))
            self.assertEqual((view["state"], view["postponed"], view["missed"]), ("postponed", True, True))
            self.assertEqual(view["round"], {
                "round": 1, "series_id": SERIES_ID, "week_ending": "2026-10-30",
                "scheduled": "2026-11-04T10:30:00-05:00", "scheduled_utc": "2026-11-04T15:30:00+00:00",
                "moves": [{"to": MOVED, "to_utc": "2026-11-05T15:30:00+00:00",
                           "reason": "SYNTHETIC: EIA moved the release", "recorded_on": "2026-11-03"}],
                "window_close": "2026-11-04T15:30:00+00:00", "expected_at": "2026-11-05T15:30:00+00:00",
                "not_held": None, "note": None})
        with self.subTest("waiting"):  # the postponed world, after the moved time
            view = self.read(at(5, 15, 30))
            self.assertEqual((view["state"], view["postponed"], view["missed"]), ("waiting", True, True))
            self.fresh("waiting with an expectation")
            self.save(expectation=EXPECTATION)
            self.snapshot(at(12, 12), TO_23_OCT)  # 13 days after the week ended: not yet behind
            view = self.read(at(12, 13))
            self.assertEqual((view["state"], view["postponed"], view["missed"]), ("waiting", False, False))
        with self.subTest("behind"):
            self.fresh("behind")
            self.snapshot(datetime(2026, 10, 28, 6, tzinfo=UTC), TO_23_OCT)
            newest = self.snapshot(at(20, 6), TO_23_OCT)
            view = self.read(at(20, 7))
            self.assertEqual((view["state"], view["missed"]), ("behind", True))
            self.assertEqual(view["figure"]["newest_without_week"]["snapshot_id"], newest)
        with self.subTest("withheld: the store does not verify"):
            self.fresh("store changed")
            self.snapshot(at(4, 6), TO_30_OCT)
            (self.weekly / "not-its-hash.json").write_bytes(b"{}\n")
            problem = load_weekly(self.weekly)["problem"]
            for now in (at(4, 9), at(5, 9)):  # before the close an expectation is refused with this sentence too
                view = self.read(now)
                self.assertEqual((view["state"], view["figure"]["state"], view["figure"]["problem"]),
                                 ("withheld", "withheld", problem))
                self.assertEqual((view["held_now"]["store"], context_of(view)), ("changed", None))
        with self.subTest("withheld: the series refused, only once the window has closed"):
            self.fresh("series refused")
            self.snapshot(datetime(2026, 10, 28, 6, tzinfo=UTC), TO_23_OCT)
            self.snapshot(at(4, 6), {}, state="refused")
            problem = load_weekly(self.weekly)["snapshots"][-1]["series"][SERIES_ID]["problem"]
            view = self.read(at(4, 9))  # before the close an expectation can still be saved (spec 5.2 item 4)
            self.assertEqual((view["state"], view["figure"]["state"], view["figure"]["problem"]),
                             ("open", "withheld", problem))
            self.save(at(4, 9, 30), expectation=EXPECTATION)
            view = self.read(at(4, 10))
            self.assertEqual((view["state"], view["figure"]["state"]), ("expectation_recorded", "withheld"))
            view = self.read(at(5, 9))
            self.assertEqual((view["state"], view["figure"]["state"], view["figure"]["problem"], view["missed"]),
                             ("withheld", "withheld", problem, False))
        with self.subTest("withheld: the terms changed"):
            self.fresh("terms changed", content=write_changed_terms(self.root / "changed-content"))
            held = self.snapshot(at(5, 6), TO_30_OCT)
            view = self.read(at(5, 9))
            self.assertEqual((view["state"], view["figure"]["state"], view["figure"]["problem"]),
                             ("withheld", "withheld", TERMS_CHANGED))
            self.assertEqual((view["figure"]["first_value"], view["figure"]["change"], context_of(view)),
                             (None, None, None))  # no value of the series is shown
            # The first held keeps its time, as spec 6 says it is always shown, with why its value is not sent.
            self.assertEqual(view["figure"]["first_held"], {
                "snapshot_id": held, "retrieved_at": "2026-11-05T06:00:00+00:00", "state": "terms_changed",
                "problem": TERMS_CHANGED, "value_state": "withheld", "value": None, "source": None})
            self.assertIs(view["held_now"]["week_held"], True)
        with self.subTest("not_held"):
            self.fresh("not held")
            write_trial(self.trial, not_held=NOT_HELD)
            view = self.read(at(5, 9))
            self.assertEqual((view["state"], view["round"]["not_held"], view["missed"]), ("not_held", NOT_HELD, False))
        with self.subTest("closed"):
            self.fresh("closed")
            first = self.save()
            closing = self.close(first["note_id"])
            view = self.read(BEFORE)
            self.assertEqual((view["state"], view["thread"]["state"]), ("closed", "closed"))
            self.assertEqual(view["thread"]["records"], [{**first, "held_before_saved": False}, closing])
            reopening = self.save()
            view = self.read(BEFORE)
            self.assertEqual((view["state"], view["thread"]["state"], view["thread"]["latest_note_id"]),
                             ("open", "open", reopening["note_id"]))

    def test_terms_edit_then_a_refresh_under_the_new_terms(self):
        """The weekly source record is edited after a snapshot held the week: the round is withheld, with the first
        held time kept, until a refresh under the new terms; then the new snapshot gives the figure (its change and
        range too) and the old one stays the first held."""
        old = self.snapshot(at(5, 6), {**TO_30_OCT, **FIVE_YEARS})
        changed = write_changed_terms(self.root / "changed-content")
        self.folders = replace(self.folders, content=changed)
        first_held = {"snapshot_id": old, "retrieved_at": "2026-11-05T06:00:00+00:00", "state": "terms_changed",
                      "problem": TERMS_CHANGED, "value_state": "withheld", "value": None, "source": None}
        view = self.read(at(5, 9))
        self.assertEqual((view["state"], view["figure"]["state"], view["figure"]["problem"]),
                         ("withheld", "withheld", TERMS_CHANGED))
        self.assertEqual((view["figure"]["first_held"], view["figure"]["first_value"]), (first_held, None))
        new = self.snapshot(at(6, 6), {**TO_30_OCT, **FIVE_YEARS}, content=changed)
        view = self.read(at(6, 9))
        figure = view["figure"]
        self.assertEqual((view["state"], figure["state"], figure["problem"]), ("figure_held", "value", None))
        self.assertEqual(figure["first_held"], first_held)
        self.assertEqual(figure["first_value"], {"snapshot_id": new, "retrieved_at": "2026-11-06T06:00:00+00:00",
                                                 "value": "99259", "source": None})
        self.assertEqual((figure["previous"], figure["change"], figure["change_problem"]),
                         ({"week": "2026-10-23", "value": "102824"}, {"value": "-3565", "word": "draw"}, None))
        self.assertEqual((figure["range"]["state"], figure["range"]["position"]), ("computed", "below"))
        self.assertEqual((figure["revisions"], figure["newest_without_week"]), ([], None))
        self.assertEqual(context_of(view), {"week": "2026-10-30", "value": "99259"})

    def test_a_value_under_old_terms_and_a_null_under_the_new(self):
        """Only the null verifies under the committed record: the round reads no value, and the first held is the
        old snapshot, its value withheld with its reason (the page shows its time and why)."""
        old = self.snapshot(at(5, 6), TO_30_OCT)
        changed = write_changed_terms(self.root / "changed-content")
        self.folders = replace(self.folders, content=changed)
        self.snapshot(at(6, 6), {**TO_23_OCT, "2026-10-30": None}, content=changed)
        view = self.read(at(6, 9))
        self.assertEqual((view["state"], view["figure"]["state"], view["figure"]["first_value"]),
                         ("no_value", "no_value", None))
        self.assertEqual(view["figure"]["first_held"], {
            "snapshot_id": old, "retrieved_at": "2026-11-05T06:00:00+00:00", "state": "terms_changed",
            "problem": TERMS_CHANGED, "value_state": "withheld", "value": None, "source": None})

    def test_first_null_names_the_first_verified_null(self):
        """A refused entry lists the week first, then a verified null: first_null is the verified one (not first_held,
        which is the refused one), and it is null in every other state."""
        self.assertIsNone(self.read(BEFORE)["figure"]["first_null"])  # nothing held
        old = self.snapshot(at(5, 6), TO_30_OCT)
        changed = write_changed_terms(self.root / "changed-content")
        self.folders = replace(self.folders, content=changed)
        self.assertIsNone(self.read(at(5, 9))["figure"]["first_null"])  # withheld
        null = self.snapshot(at(6, 6), {**TO_23_OCT, "2026-10-30": None}, content=changed)
        self.snapshot(at(7, 6), {**TO_23_OCT, "2026-10-30": None}, content=changed)
        figure = self.read(at(7, 9))["figure"]
        self.assertEqual(figure["state"], "no_value")
        self.assertEqual(figure["first_held"]["snapshot_id"], old)
        self.assertEqual(figure["first_null"], {"snapshot_id": null, "retrieved_at": "2026-11-06T06:00:00+00:00"})
        self.snapshot(at(8, 6), TO_30_OCT, content=changed)
        figure = self.read(at(8, 9))["figure"]
        self.assertEqual((figure["state"], figure["first_null"]), ("value", None))

    def test_a_later_entry_under_changed_terms_is_not_a_revision(self):
        """A later snapshot whose entry no longer verifies under the committed record lists another value: it is not
        a revision, and the first value stays."""
        first = self.snapshot(at(18, 6), TO_30_OCT)
        changed = write_changed_terms(self.root / "changed-content")
        self.snapshot(at(19, 6), {**TO_23_OCT, "2026-10-30": "99300"}, content=changed)
        later = self.snapshot(at(20, 6), {**TO_23_OCT, "2026-10-30": "99310"})  # verifies: a revision
        view = self.read(at(20, 7))
        figure = view["figure"]
        self.assertEqual((view["state"], figure["first_value"]["snapshot_id"], figure["first_held"]["snapshot_id"]),
                         ("figure_held", first, first))
        self.assertEqual(figure["revisions"], [{"snapshot_id": later, "retrieved_at": "2026-11-20T06:00:00+00:00",
                                                "from": "99259", "value": "99310", "source": None}])

    def test_an_expectation_saved_in_the_last_second_before_the_close(self):
        """Saved 0.4 s before the close, the lead is 0 whole seconds and the round still reads expectation recorded."""
        record = self.save(datetime(2026, 11, 4, 15, 29, 59, 600000, tzinfo=UTC), expectation=EXPECTATION)
        self.assertEqual((record["saved_at"], record["basis"]["timing"]),
                         ("2026-11-04T15:29:59.600000+00:00", "before"))
        view = self.read(datetime(2026, 11, 4, 15, 29, 59, 800000, tzinfo=UTC))
        self.assertEqual((view["state"], view["expectation_of_record"]["note_id"],
                          view["expectation_of_record"]["lead_seconds"]),
                         ("expectation_recorded", record["note_id"], 0))

    def test_round_two_reads_its_own_week(self):
        self.snapshot(at(4, 20), TO_30_OCT)  # round 1's week is held; round 2's is not
        record = self.save(at(10, 12), round_id=ROUND_2, expectation=EXPECTATION)
        view = self.read(at(10, 13), ROUND_2)
        self.assertEqual((view["state"], view["round"]["round"], view["round"]["week_ending"]),
                         ("expectation_recorded", 2, "2026-11-06"))
        self.assertEqual((view["expectation_of_record"]["note_id"], view["expectation_of_record"]["lead_seconds"]),
                         (record["note_id"], 99000))  # 27 h 30 min before 11 Nov 15:30 UTC
        self.assertEqual((view["figure"]["state"], view["held_now"]["week_held"]), ("not_held", False))
        self.assertEqual(context_of(view), {"week": "2026-10-30", "value": "99259"})
        self.assertEqual([item["note_id"] for item in view["thread"]["records"]], [record["note_id"]])
        other = self.read(at(10, 13), ROUND_1)
        self.assertEqual((other["state"], other["expectation_of_record"], other["thread"]["records"]),
                         ("figure_held", None, []))
        self.assertEqual(rounds_group(self.folders, at(10, 13)), {"state": "ready", "problem": None, "items": [
            {"id": ROUND_1, "round": 1, "title": "EIA weekly: distillate stocks, week ending Fri 30 Oct",
             "week_ending": "2026-10-30", "first_scheduled": "2026-11-04T15:30:00+00:00",
             "expected_at": "2026-11-04T15:30:00+00:00", "state": "figure_held", "postponed": False, "missed": True,
             "path": path_of(ROUND_1)},
            {"id": ROUND_2, "round": 2, "title": "EIA weekly: distillate stocks, week ending Fri 6 Nov",
             "week_ending": "2026-11-06", "first_scheduled": "2026-11-11T15:30:00+00:00",
             "expected_at": "2026-11-11T15:30:00+00:00", "state": "expectation_recorded", "postponed": False,
             "missed": False, "path": path_of(ROUND_2)}]})
        self.snapshot(at(12, 6), {**TO_30_OCT, "2026-11-06": "103330"})
        view = self.read(at(12, 7), ROUND_2)
        self.assertEqual((view["state"], view["figure"]["first_value"]["value"], view["figure"]["change"]),
                         ("figure_held", "103330", {"value": "4071", "word": "build"}))
        self.assertIs(view["expectation_of_record"]["held_before_saved"], False)

    def test_round_removed_from_the_file(self):
        first = self.save(expectation=EXPECTATION)
        second = self.save()
        record = json.loads(self.trial.read_bytes())
        for round_, week, scheduled in zip(record["rounds"], ("2026-11-13", "2026-11-20"),
                                           ("2026-11-18T10:30:00-05:00", "2026-11-25T10:30:00-05:00")):
            round_.update(week_ending=week, scheduled=scheduled)
        self.trial.write_bytes((json.dumps(record) + "\n").encode("utf-8"))
        view = self.read(at(5, 9))
        self.assertEqual((view["in_file"], view["round"], view["state"]), (False, None, "not_in_file"))
        self.assertEqual((view["postponed"], view["missed"]), (False, False))
        self.assertEqual([item["note_id"] for item in view["thread"]["records"]],
                         [first["note_id"], second["note_id"]])
        self.assertEqual(view["expectation_of_record"]["lead_seconds"], 65880)  # against the close it was saved with
        items = rounds_group(self.folders, at(5, 9))["items"]
        self.assertEqual([item["id"] for item in items],
                         ["eia-weekly:WDISTUS1:2026-11-13", "eia-weekly:WDISTUS1:2026-11-20", ROUND_1])
        self.assertEqual(items[2], {"id": ROUND_1, "round": None,
                                    "title": "EIA weekly: distillate stocks, week ending Fri 30 Oct",
                                    "week_ending": "2026-10-30", "first_scheduled": None, "expected_at": None,
                                    "state": "not_in_file", "postponed": False, "missed": False,
                                    "path": path_of(ROUND_1)})
        self.close(second["note_id"])
        self.assertEqual(self.read(at(5, 10))["state"], "closed")
        for unknown in ("eia-weekly:WDISTUS1:2026-11-27", "not-a-round"):  # no round in the file, no record
            with self.subTest(unknown=unknown):
                self.assertIsNone(round_view(self.folders, unknown, at(5, 10)))

    def test_clock_went_back(self):
        first = self.save(expectation=EXPECTATION)
        second = self.save(at(3, 20), expectation=OTHER)
        view = self.read(at(3, 22))
        self.assertEqual((view["expectation_of_record"]["note_id"], view["expectation_of_record"]["expectation"]),
                         (first["note_id"], EXPECTATION))
        self.assertEqual(view["later_expectations"], [{"note_id": second["note_id"], "expectation": OTHER,
                                                       "saved_at": "2026-11-03T20:00:00+00:00", "timing": "before"}])

    def test_group_says_one_sentence(self):
        record = self.save()
        trial = json.loads(self.trial.read_bytes())
        trial["rounds"][1]["week_ending"] = "2026-11-07"
        self.trial.write_bytes(json.dumps(trial).encode("utf-8"))
        with self.assertRaises(TrialRefused) as caught:
            load_trial(self.trial)
        problem = TRIAL_UNREADABLE.format(why=caught.exception.message)
        self.assertTrue(problem.startswith("The trial file cannot be read: round 2: "), problem)
        self.assertEqual(rounds_group(self.folders, at(5, 9)), {"state": "unreadable", "problem": problem,
                                                                "items": []})
        view = self.read(at(5, 9))  # the round's own read names the file and still lists the records
        self.assertEqual(view["trial"], {"state": "unreadable", "problem": problem, "status": None, "sha256": None,
                                         "schedule_source": None})
        self.assertEqual((view["in_file"], view["state"], view["thread"]["latest_note_id"]),
                         (False, "not_in_file", record["note_id"]))
        self.assertIsNone(round_view(self.folders, ROUND_2, at(5, 9)))
        write_trial(self.trial)
        (self.ledger / "000002.json").write_bytes(b"{not json")
        problem = follow_ups.ledger_of(self.ledger, ledger=ROUNDS)[1]["problem"]
        self.assertIn("The saved round notes are inconsistent", problem)
        self.assertEqual(rounds_group(self.folders, at(5, 9)), {"state": "unreadable", "problem": problem,
                                                                "items": []})
        self.assertEqual(self.read(at(5, 9))["ledger"], {"state": "invalid", "problem": problem, "latest": None})
        missing = RoundFolders(trial=self.root / "no-such-trial.json", ledger=self.ledger, weekly=self.weekly,
                               content=CONTENT_DIR)
        self.assertEqual(rounds_group(missing, at(5, 9)), {
            "state": "unreadable", "problem": "The rounds could not be read on this machine (FileNotFoundError)",
            "items": []})

    def test_reads_never_fetch(self):
        self.save(at(4, 5), expectation=EXPECTATION)
        self.snapshot(at(4, 6), TO_30_OCT)
        with mock.patch("socket.socket", side_effect=AssertionError("a read opened a socket")):
            view = self.read(at(5, 9))
            group = rounds_group(self.folders, at(5, 9))
        self.assertEqual((view["provider_called"], view["state"]), (False, "figure_held"))
        self.assertEqual([item["state"] for item in group["items"]], ["figure_held", "open"])
        source = inspect.getsource(fuels_round_view)
        for name in ("httpx", "fuels_eia", "fuels_weekly_eia", "socket"):
            with self.subTest(name=name):
                self.assertNotIn(name, source)



TOP_KEYS = {"view_version", "provider_called", "synthetic", "round_id", "trial", "schedule_file", "in_file", "round",
            "state", "postponed", "missed", "ledger", "thread", "expectation_of_record", "later_expectations", "figure",
            "held_now", "before_entry", "publication", "verdict_terms", "verdict_of_record", "later_verdicts"}
RECORD_KEYS = {"note_id", "expectation", "saved_at", "lead_seconds", "basis", "held_before_saved", "held_when_saved",
               "early_release"}
FIVE_OLD = five_years(date(2026, 10, 16), date(2026, 10, 30))  # SYNTHETIC levels for the five-year ranges of both weeks
OCT_21, OCT_28 = datetime(2026, 10, 21, 6, tzinfo=UTC), datetime(2026, 10, 28, 6, tzinfo=UTC)
OLD_WEEKS = {**FIVE_OLD, "2026-10-09": "104511", "2026-10-16": "103907"}  # a file of 21 Oct: no week after 16 Oct


class HeldWorld(RoundWorld):
    """Round 1 with an approved standing file (for the older weeks' rule times), the clock at the evening of 3 Nov."""

    def setUp(self):
        super().setUp()
        standing = write_standing(self.root / "world" / "standing-round.json")
        self.folders = replace(self.folders, standing=standing)

    def terms(self, now: datetime) -> dict:
        return self.read(now)["verdict_terms"]

    def judge(self, word: str | None, now: datetime) -> dict:
        """Close the open thread at its latest note with the verdict `word` on what the read gives now (None: words
        only)."""
        self.clock.now = now
        terms = self.terms(now)
        latest = self.history()[-1]["note_id"]
        verdict = None if word is None else {"word": word, "against": terms["against"]}
        body = json.dumps(closing_payload(parent_note_id=latest, closes=latest, verdict=verdict)).encode("utf-8")
        return save_closing(self.ledger, ROUND_1, parse_closing(body), ACCOUNT, self.clock, terms)


class HeldWhenSaved(HeldWorld):
    def saved_then_refreshed(self) -> dict:
        """An expectation saved 3 Nov 21:00 UTC over the file of 21 Oct, then a history file retrieved 5 Nov 09:00
        that holds to 30 Oct (so it lists the week ending 23 Oct for the first time) and states the release of 4 Nov."""
        self.snapshot(OCT_21, OLD_WEEKS)
        record = self.save(at(3, 21), expectation=EXPECTATION)
        self.snapshot(at(5, 9), {**FIVE_OLD, **TO_30_OCT}, history_file=True, release="11/4/2026")
        return record

    def test_week_loaded_later_marks_the_change(self):
        record = self.saved_then_refreshed()
        held = self.read(at(5, 12))["expectation_of_record"]["held_when_saved"]
        self.assertEqual((held["set"], held["shown_from"], held["shown"]["week"], held["shown"]),
                         ({"state": "matches", "problem": None}, "record", "2026-10-16", record["basis"]["shown"]))
        self.assertEqual(held["loaded_after"]["weeks"],
                         [{"week": "2026-10-23", "first_loaded": "2026-11-05T09:00:00+00:00",
                           "rule_time": "2026-10-28T10:30:00-04:00"}])
        self.assertEqual((held["loaded_after"]["state"], held["loaded_after"]["problem"]), ("computed", None))
        self.assertIs(held["loaded_after"]["change_from_later"], True)
        self.assertEqual(held["snapshots"], [{"snapshot_id": record["basis"]["snapshot_ids"][0],
                                              "retrieved_at": "2026-10-21T06:00:00+00:00"}])

    def test_without_the_standing_file_the_marks_carry_no_rule_time(self):
        self.saved_then_refreshed()
        self.folders = replace(self.folders, standing=None)
        weeks = self.read(at(5, 12))["expectation_of_record"]["held_when_saved"]["loaded_after"]["weeks"]
        self.assertEqual([(one["week"], one["rule_time"]) for one in weeks], [("2026-10-23", None)])

    def test_a_week_held_when_saved_is_not_marked(self):
        self.snapshot(OCT_28, {**FIVE_OLD, **TO_23_OCT})
        self.save(at(3, 21), expectation=EXPECTATION)
        self.snapshot(at(5, 9), {**FIVE_OLD, **TO_30_OCT})
        after = self.read(at(5, 12))["expectation_of_record"]["held_when_saved"]["loaded_after"]
        self.assertEqual((after["state"], after["weeks"], after["change_from_later"]), ("computed", [], False))

    def test_a_range_week_loaded_later_is_marked_without_the_change(self):
        self.snapshot(OCT_28, {**{key: value for key, value in FIVE_OLD.items() if key != "2025-10-31"}, **TO_23_OCT})
        self.save(at(3, 21), expectation=EXPECTATION)
        self.snapshot(at(5, 9), {**FIVE_OLD, **TO_30_OCT})
        after = self.read(at(5, 12))["expectation_of_record"]["held_when_saved"]["loaded_after"]
        self.assertEqual(([one["week"] for one in after["weeks"]], after["change_from_later"]),
                         (["2025-10-31"], False))

    def test_frozen_shown_survives_a_lost_snapshot(self):
        record = self.saved_then_refreshed()
        (self.weekly / f"{record['basis']['snapshot_ids'][0]}.json").unlink()
        held = self.read(at(5, 12))["expectation_of_record"]["held_when_saved"]
        self.assertEqual(held["set"], {"state": "cannot_confirm", "problem": SET_DIFFERS})
        self.assertEqual((held["shown"], held["shown_from"]), (record["basis"]["shown"], "record"))
        self.assertEqual(held["snapshots"], [{"snapshot_id": record["basis"]["snapshot_ids"][0], "retrieved_at": None}])
        self.assertEqual(held["loaded_after"], {"state": "withheld", "problem": SET_DIFFERS, "weeks": [],
                                                "change_from_later": None})

    def test_before_entry_is_the_evidence(self):
        self.snapshot(OCT_21, OLD_WEEKS)
        view = self.read(at(3, 20))
        self.assertEqual(view["before_entry"], evidence_of(self.weekly))
        self.assertEqual(view["before_entry"]["shown"]["week"], "2026-10-16")
        self.assertNotIn("context", view)
        self.assertIs(view["synthetic"], True)  # the panel's snapshot is the test fake's


class FrozenRound(unittest.TestCase):
    """A copy of the frozen release-note-0.1 folder: a note with an expectation for round 1 (3 Nov 21:00 UTC, over the
    file of 28 Oct), the file of 5 Nov that adds the week ending 30 Oct, and a 0.1 closing (5 Nov 12:00 UTC)."""
    PINNED_CLOSING = "cc509b8b4985c7bc57329d65bef5221e948366813dfe15c5897b557d797b9d64"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.copy = Path(tmp.name) / "frozen"
        shutil.copytree(Path(__file__).resolve().parent / "fixtures" / "release-note-0.1-0ab4a1af", self.copy)
        self.ledger, self.weekly = self.copy / "release-rounds", self.copy / "weekly"
        self.trial = self.copy / "expectation-trial.json"
        self.folders = RoundFolders(trial=self.trial, ledger=self.ledger, weekly=self.weekly, content=CONTENT_DIR)
        self.clock = Clock(at(6, 12))

    def read(self, now: datetime | None = None) -> dict:
        return round_view(self.folders, ROUND_1, now or at(6, 12))

    def test_0_1_part_one_recomputed_or_withheld(self):
        view = self.read()
        held = view["expectation_of_record"]["held_when_saved"]
        self.assertEqual(set(view["expectation_of_record"]), RECORD_KEYS)
        self.assertEqual((held["set"], held["shown_from"], held["shown"]["week"]),
                         ({"state": "matches", "problem": None}, "recomputed", "2026-10-23"))
        self.assertEqual([one["retrieved_at"] for one in held["snapshots"]], ["2026-10-28T06:00:00+00:00"])
        self.assertEqual((held["loaded_after"]["state"], held["loaded_after"]["weeks"]), ("computed", []))
        first = min(self.weekly.iterdir(), key=lambda one: json.loads(one.read_bytes())["retrieved_at"])
        first.unlink()
        held = self.read()["expectation_of_record"]["held_when_saved"]
        self.assertEqual((held["shown"], held["shown_from"], held["snapshots"]), (None, None, []))
        self.assertEqual(held["set"], {"state": "cannot_confirm", "problem": SET_DIFFERS_01})
        self.assertEqual(held["loaded_after"], {"state": "withheld", "problem": SET_DIFFERS_01, "weeks": [],
                                                "change_from_later": None})

    def test_0_1_note_saved_over_a_missing_store_recomputes_with_the_stores_sentence(self):
        for one in self.weekly.iterdir():  # the note's data block recorded no snapshot: the store was missing
            one.unlink()
        path = self.ledger / "000001.json"
        record = json.loads(path.read_bytes())
        record["basis"]["data"] |= {"store": "missing", "problem": WEEKLY_MISSING, "snapshots_checked": 0,
                                    "newest_snapshot_id": None, "newest_retrieved_at": None}
        record["note_id"] = follow_ups.note_id(record)
        path.write_bytes(json.dumps(record).encode("utf-8"))
        (self.ledger / "000002.json").unlink()
        write_weekly(self.weekly, at(5, 6), {**FIVE_OLD, **TO_30_OCT})  # a refresh after saving (3 Nov 21:00 UTC)
        held = self.read()["expectation_of_record"]["held_when_saved"]
        self.assertEqual(held["set"], {"state": "matches", "problem": None})
        self.assertEqual((held["shown_from"], held["shown"]["state"], held["shown"]["problem"], held["snapshots"]),
                         ("recomputed", "none", WEEKLY_MISSING, []))

    def test_0_1_closing_has_no_verdict_then_first_0_2_counts(self):
        view = self.read()
        self.assertEqual((view["verdict_of_record"], view["later_verdicts"]), (None, []))
        self.assertEqual(view["verdict_terms"]["words"], ["held", "did_not_hold", "partly", "cant_judge"])
        self.clock.now = at(6, 13)
        body = json.dumps(note(parent_note_id=self.PINNED_CLOSING, text="TEST VALUE: the round again.",
                               evidence_sha256=evidence_of(self.weekly)["sha256"])).encode("utf-8")
        reopened = save_note(self.ledger, self.trial, self.weekly, ROUND_1, parse_note(body), ACCOUNT, self.clock)
        terms = self.read(at(6, 14))["verdict_terms"]
        self.clock.now = at(6, 14)
        body = json.dumps(closing_payload(parent_note_id=reopened["note_id"], closes=reopened["note_id"],
                                          verdict={"word": "held", "against": terms["against"]})).encode("utf-8")
        closed = save_closing(self.ledger, ROUND_1, parse_closing(body), ACCOUNT, self.clock, terms)
        view = self.read(at(6, 15))
        self.assertEqual((view["verdict_of_record"]["closing_id"], view["verdict_of_record"]["word"],
                          view["later_verdicts"]), (closed["note_id"], "held", []))


class EarlyRelease(HeldWorld):
    def guard(self, saved: datetime, release: str) -> dict | None:
        self.snapshot(OCT_28, {**FIVE_OLD, **TO_23_OCT})
        self.save(saved, expectation=EXPECTATION)
        self.snapshot(at(5, 9), {**FIVE_OLD, **TO_30_OCT}, history_file=True, release=release)
        return self.read(at(5, 12))["expectation_of_record"]["early_release"]

    def test_stated_release_before_the_close_day(self):
        self.assertEqual(self.guard(at(3, 21), "11/3/2026"), {"release_date": "2026-11-03", "close_day": "2026-11-04"})

    def test_saved_a_new_york_day_earlier_is_not_flagged(self):
        self.assertIsNone(self.guard(at(3, 3), "11/3/2026"))  # 03:00 UTC on 3 Nov is 2 Nov at 22:00 in New York

    def test_release_on_the_close_day_is_not_flagged(self):
        self.assertIsNone(self.guard(at(3, 21), "11/4/2026"))


class VerdictRead(HeldWorld):
    def expecting(self) -> dict:
        self.snapshot(OCT_28, TO_23_OCT)
        return self.save(at(3, 21), expectation=EXPECTATION)

    def test_first_verdict_is_of_record_later_listed_apart(self):
        self.expecting()
        self.snapshot(at(5, 6), TO_30_OCT)
        first = self.judge("held", at(5, 12))
        self.save(at(6, 9), text="TEST VALUE: a note after the verdict.")
        second = self.judge("partly", at(6, 10))
        view = self.read(at(6, 11))
        against = {"snapshot_id": view["figure"]["first_value"]["snapshot_id"], "week": "2026-10-30",
                   "value_state": "value", "value": "99259", "newest_revision_snapshot_id": None}
        self.assertEqual(view["verdict_of_record"], {"closing_id": first["note_id"], "word": "held", "against": against,
                                                     "saved_at": "2026-11-05T12:00:00+00:00", "revisions_after": []})
        self.assertEqual(view["later_verdicts"], [{"closing_id": second["note_id"], "word": "partly",
                                                   "against": against, "saved_at": "2026-11-06T10:00:00+00:00"}])

    def test_text_only_closing_does_not_take_the_verdict_of_record(self):
        self.expecting()
        self.assertEqual(self.terms(at(4, 16)), {"words": [], "against": None})  # nothing held after the close
        self.judge(None, at(4, 16))
        self.snapshot(at(5, 6), TO_30_OCT)
        self.save(at(5, 9), text="TEST VALUE: a note that reopens the round.")
        second = self.judge("held", at(5, 10))
        view = self.read(at(5, 11))
        self.assertEqual((view["verdict_of_record"]["closing_id"], view["verdict_of_record"]["word"],
                          view["later_verdicts"]), (second["note_id"], "held", []))
        self.assertEqual([one["verdict"] for one in view["thread"]["records"] if one["record_kind"] == "closing"],
                         [None, {"word": "held", "against": view["verdict_of_record"]["against"]}])

    def test_terms_while_pending_or_without_an_expectation_are_text_only(self):
        self.snapshot(at(5, 6), TO_30_OCT)
        self.assertEqual(self.read(at(5, 7))["verdict_terms"], {"words": [], "against": None})  # no expectation
        self.fresh("pending")
        self.assertEqual(self.read(at(3, 20))["verdict_terms"], {"words": [], "against": None})

    def test_revision_after_verdict_listed_under_it(self):
        self.expecting()
        self.snapshot(at(5, 6), TO_30_OCT)
        self.judge("held", at(5, 12))
        revised = self.snapshot(at(6, 6), {**TO_23_OCT, "2026-10-30": "99300"})
        view = self.read(at(6, 7))
        self.assertEqual(view["verdict_of_record"]["revisions_after"],
                         [{"snapshot_id": revised, "retrieved_at": "2026-11-06T06:00:00+00:00", "from": "99259",
                           "value": "99300"}])
        self.assertIsNone(view["verdict_of_record"]["against"]["newest_revision_snapshot_id"])
        self.assertEqual(view["verdict_terms"]["against"]["newest_revision_snapshot_id"], revised)

    def test_a_revision_before_the_verdict_is_not_listed_after_it(self):
        self.expecting()
        self.snapshot(at(5, 6), TO_30_OCT)
        revised = self.snapshot(at(6, 6), {**TO_23_OCT, "2026-10-30": "99300"})
        self.judge("held", at(6, 12))
        view = self.read(at(6, 13))
        self.assertEqual(view["verdict_of_record"]["revisions_after"], [])
        self.assertEqual(view["verdict_of_record"]["against"]["newest_revision_snapshot_id"], revised)

    def test_cant_judge_on_null_then_a_value_listed_after(self):
        self.expecting()
        null = self.snapshot(at(4, 6), {**TO_23_OCT, "2026-10-30": None})
        self.assertEqual(self.terms(at(4, 16))["words"], ["cant_judge"])
        self.judge("cant_judge", at(4, 17))
        value = self.snapshot(at(11, 6), TO_30_OCT)
        later = self.snapshot(at(12, 6), {**TO_23_OCT, "2026-10-30": "99300"})
        view = self.read(at(12, 7))
        record = view["verdict_of_record"]
        self.assertEqual(record["against"], {"snapshot_id": null, "week": "2026-10-30", "value_state": "no_value",
                                             "value": None, "newest_revision_snapshot_id": None})
        self.assertEqual(record["revisions_after"],
                         [{"snapshot_id": value, "retrieved_at": "2026-11-11T06:00:00+00:00", "from": None,
                           "value": "99259"},
                          {"snapshot_id": later, "retrieved_at": "2026-11-12T06:00:00+00:00", "from": "99259",
                           "value": "99300"}])

    def test_no_tally_in_the_reply(self):
        self.expecting()
        self.snapshot(at(5, 6), TO_30_OCT)
        self.judge("held", at(5, 12))
        view = self.read(at(5, 13))
        self.assertEqual(set(view), TOP_KEYS)
        self.assertEqual(set(view["expectation_of_record"]), RECORD_KEYS)
        self.assertEqual(set(view["verdict_of_record"]),
                         {"closing_id", "word", "against", "saved_at", "revisions_after"})


if __name__ == "__main__":
    unittest.main()
