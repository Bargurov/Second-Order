import json
import tempfile
import sys
import unittest
from unittest.mock import patch
from datetime import date, datetime, timezone
from pathlib import Path

from second_order import fuels_standing
from second_order.__main__ import main
from round_world import write_standing, write_trial
from second_order.fuels_standing import (STANDING_PATH, check_after_trial, check_standing, find_standing,
                                         listed_rounds, load_standing, round_of, rule_time)
from second_order.fuels_trial import ROUND_FIELDS, TrialRefused, expected_at, load_trial, window_close

UTC = timezone.utc


def at(*parts) -> datetime:
    return datetime(*parts, tzinfo=UTC)


def make(**options) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        return load_standing(write_standing(Path(folder) / "s.json", **options))[0]


def holiday(recorded_on: str = "2026-12-12") -> dict:
    return {"week_ending": "2026-12-25", "scheduled": "2026-12-31T11:00:00-05:00", "reason": "SYNTHETIC: holiday",
            "recorded_on": recorded_on}


def move(week: str, to: str) -> dict:
    return {"week_ending": week, "to": to, "reason": "SYNTHETIC: moved", "recorded_on": "2026-11-17"}


class StandingRoundTest(unittest.TestCase):
    def test_committed_file_lists_nothing_before_round_2_closes_and_then_round_3(self):
        record, digest = load_standing(STANDING_PATH)
        self.assertEqual(len(digest), 64)
        self.assertIn(record["status"], ("proposed", "approved"))
        self.assertEqual((record["first_round"], record["from_week"]), (3, "2026-12-11"))
        self.assertEqual(listed_rounds(record, datetime(2026, 12, 9, 15, 29, 59, tzinfo=UTC)), [])
        [first] = listed_rounds(record, datetime(2026, 12, 9, 15, 30, tzinfo=UTC))
        listed = next((one for one in record["exceptions"] if one["week_ending"] == "2026-12-11"), None)
        scheduled = listed["scheduled"] if listed else "2026-12-16T10:30:00-05:00"
        self.assertEqual((first["round"], first["week_ending"], first["scheduled"]), (3, "2026-12-11", scheduled))

    def test_committed_file_follows_the_trial(self):
        record, _ = load_standing(STANDING_PATH)
        trial, _ = load_trial(Path(STANDING_PATH).with_name("expectation-trial.json"))
        check_after_trial(record, trial)

    def test_the_rule_gives_1030_new_york_across_the_dst_change(self):
        rec = make()
        self.assertEqual(rule_time(rec, date(2026, 12, 11)).isoformat(), "2026-12-16T10:30:00-05:00")
        self.assertEqual(rule_time(rec, date(2027, 3, 12)).isoformat(), "2027-03-17T10:30:00-04:00")
        self.assertEqual(window_close(round_of(rec, date(2027, 3, 12))), datetime(2027, 3, 17, 14, 30, tzinfo=UTC))

    def test_round_of_has_the_trial_round_shape(self):
        rec = make()
        one = round_of(rec, date(2026, 11, 13))
        self.assertEqual(set(one), ROUND_FIELDS)
        self.assertEqual((one["round"], one["moves"], one["not_held"], one["note"]), (3, [], None, None))
        self.assertEqual(round_of(rec, date(2026, 11, 27))["round"], 5)

    def test_an_exception_sets_the_first_scheduled_time_and_its_note(self):
        one = round_of(make(exceptions=[holiday()]), date(2026, 12, 25))
        self.assertEqual((one["scheduled"], one["note"]), ("2026-12-31T11:00:00-05:00", "SYNTHETIC: holiday"))

    def test_an_exception_recorded_on_or_after_its_rule_day_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            path = write_standing(Path(folder) / "s.json", exceptions=[holiday("2026-12-30")])
            with self.assertRaises(TrialRefused) as caught:
                load_standing(path)
        self.assertIn("exception 1 recorded_on", caught.exception.message)
        self.assertIn("a later change is a move", caught.exception.message)

    def test_an_exception_scheduled_before_the_rule_day_must_be_recorded_before_its_own_day(self):
        early = {"week_ending": "2026-11-13", "scheduled": "2026-11-17T10:30:00-05:00",
                 "reason": "SYNTHETIC: earlier", "recorded_on": "2026-11-17"}
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(TrialRefused) as caught:
                load_standing(write_standing(Path(folder) / "s.json", exceptions=[early]))
            self.assertIn("exception 1 recorded_on", caught.exception.message)
            self.assertIn("a later change is a move", caught.exception.message)
            early["recorded_on"] = "2026-11-16"
            load_standing(write_standing(Path(folder) / "t.json", exceptions=[early]))

    def test_a_later_move_keeps_the_close_and_moves_the_expected_time(self):
        rec = make(moves=[move("2026-11-13", "2026-11-19T10:30:00-05:00")])
        one = round_of(rec, date(2026, 11, 13))
        self.assertEqual(window_close(one), datetime(2026, 11, 18, 15, 30, tzinfo=UTC))
        self.assertEqual(expected_at(one), datetime(2026, 11, 19, 15, 30, tzinfo=UTC))
        self.assertEqual(one["moves"], [{"to": "2026-11-19T10:30:00-05:00", "reason": "SYNTHETIC: moved",
                                         "recorded_on": "2026-11-17"}])

    def test_a_round_is_listed_once_the_previous_window_closes(self):
        rec = make()
        weeks = lambda now: [one["week_ending"] for one in listed_rounds(rec, now)]
        self.assertEqual(weeks(at(2026, 11, 11, 15, 29)), [])
        self.assertEqual(weeks(at(2026, 11, 11, 15, 30)), ["2026-11-13"])
        self.assertEqual(weeks(at(2026, 11, 18, 15, 30)), ["2026-11-13", "2026-11-20"])
        early = make(moves=[move("2026-11-13", "2026-11-18T09:00:00-05:00")])
        self.assertEqual([o["week_ending"] for o in listed_rounds(early, at(2026, 11, 18, 14, 0))],
                         ["2026-11-13", "2026-11-20"])
        self.assertEqual([o["week_ending"] for o in listed_rounds(early, at(2026, 11, 18, 13, 59))], ["2026-11-13"])

    def test_no_round_after_until_week(self):
        self.assertEqual(len(listed_rounds(make(until_week="2026-11-20"), at(2027, 6, 1))), 2)

    def test_not_held_is_carried_to_the_round(self):
        held = {"week_ending": "2026-11-20", "reason": "SYNTHETIC: not published", "recorded_on": "2026-11-26"}
        self.assertEqual(round_of(make(not_held=[held]), date(2026, 11, 20))["not_held"],
                         {"reason": "SYNTHETIC: not published", "recorded_on": "2026-11-26"})

    def test_find_standing_answers_only_listed_rounds_of_its_series(self):
        rec = make()
        self.assertIsNone(find_standing(rec, "eia-weekly:WDISTUS1:2026-11-20", at(2026, 11, 12)))
        self.assertEqual(find_standing(rec, "eia-weekly:WDISTUS1:2026-11-20", at(2026, 11, 19))["round"], 4)
        self.assertIsNone(find_standing(rec, "eia-weekly:WGTSTUS1:2026-11-13", at(2026, 11, 19)))

    def test_the_file_is_checked_strictly(self):
        def edit(change):
            with tempfile.TemporaryDirectory() as folder:
                path = write_standing(Path(folder) / "s.json")
                record = json.loads(path.read_bytes())
                change(record)
                return record
        edits = {
            "unknown top field": lambda r: r.update(extra=1),
            "status draft": lambda r: r.update(status="draft"),
            "series_id": lambda r: r.update(series_id="WGTSTUS1"),
            "from_week thursday": lambda r: r.update(from_week="2026-11-12"),
            "until before from": lambda r: r.update(until_week="2026-11-06"),
            "first_round 0": lambda r: r.update(first_round=0),
            "first_round True": lambda r: r.update(first_round=True),
            "weekday mismatch": lambda r: r["rule"].update(weekday="Thursday"),
            "days_after_week bool": lambda r: r["rule"].update(days_after_week=True, weekday="Saturday"),
            "days_after_week 14": lambda r: r["rule"].update(days_after_week=14, weekday="Friday"),
            "time 25:00": lambda r: r["rule"].update(time="25:00"),
            "zone": lambda r: r["rule"].update(zone="Mars/Base"),
            "approved without read_on": lambda r: r["schedule_source"].update(read_on=None),
            "two exceptions": lambda r: r.update(exceptions=[holiday(), holiday()]),
            "move outside range": lambda r: r.update(moves=[move("2027-05-14", "2027-05-19T10:30:00-04:00")]),
            "move on its week ending": lambda r: r.update(moves=[move("2026-11-13", "2026-11-13T10:30:00-05:00")]),
        }
        for name, change in edits.items():
            with self.subTest(name):
                with self.assertRaises(TrialRefused):
                    check_standing(edit(change))
        check_standing(edit(lambda r: None))

    def test_a_standing_file_must_start_after_the_trial(self):
        with tempfile.TemporaryDirectory() as folder:
            trial, _ = load_trial(write_trial(Path(folder) / "t.json"))
            with self.assertRaises(TrialRefused) as caught:
                check_after_trial(make(from_week="2026-11-06"), trial)
            self.assertIn("standing from_week", caught.exception.message)
            check_after_trial(make(from_week="2026-11-13"), trial)
            check_after_trial(make(), {"rounds": []})


class Serve(unittest.TestCase):
    def test_serve_reads_the_committed_standing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            accounts = Path(tmp) / "accounts.db"
            accounts.write_bytes(b"")  # serve requires the file; create_app is replaced, so it is never read
            argv = ["second_order", "serve", "--accounts", str(accounts)]
            with (patch.object(sys, "argv", argv), patch("uvicorn.run") as run,
                  patch("second_order.api.create_app", return_value="app") as create):
                self.assertEqual(main(), 0)
        run.assert_called_once()
        self.assertEqual(create.call_args.kwargs["round_standing"], fuels_standing.STANDING_PATH)


if __name__ == "__main__":
    unittest.main()
