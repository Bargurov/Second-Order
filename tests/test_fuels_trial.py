"""The expectation trial file: its checks, its two times (fuels-trial-0.1)."""
import json
import re
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from second_order import fuels_trial
from second_order.fuels_trial import (SERIES_ID, TRIAL_PATH, TrialRefused, expected_at, find_round, load_trial,
                                      round_id, window_close)

UTC = timezone.utc


def a_round(number: int, week_ending: str, scheduled: str, **changes) -> dict:
    round_ = {"round": number, "week_ending": week_ending, "scheduled": scheduled, "moves": [], "not_held": None,
              "note": None}
    round_.update(changes)
    return round_


def trial(**changes) -> dict:
    """An approved two-round trial file; `changes` replace top-level keys."""
    record = {"trial_version": "fuels-trial-0.1", "status": "approved", "series_id": "WDISTUS1",
              "schedule_source": {"title": "EIA schedule", "url": "https://www.eia.gov/petroleum/supply/weekly/schedule.php",
                                  "read_on": "2026-11-01"},
              "rounds": [a_round(1, "2026-10-30", "2026-11-04T10:30:00-05:00"),
                         a_round(2, "2026-11-06", "2026-11-11T10:30:00-05:00")]}
    record.update(changes)
    return record


def move(to: str) -> dict:
    return {"to": to, "reason": "EIA moved the release", "recorded_on": "2026-11-03"}


class TrialTests(unittest.TestCase):
    def read(self, record=None, raw: bytes | None = None):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trial.json"
            path.write_bytes(raw if raw is not None else json.dumps(record).encode("utf-8"))
            return load_trial(path)

    def round_one(self, **changes) -> dict:
        record = trial()
        record["rounds"][0].update(changes)
        return self.read(record)[0]["rounds"][0]

    def test_committed_file_loads(self):
        """The committed file loads, whether still proposed or activated by the owner; the proposed-only facts hold
        only while it is proposed."""
        record, sha = load_trial(TRIAL_PATH)
        self.assertEqual(record["series_id"], SERIES_ID)
        self.assertRegex(sha, r"^[0-9a-f]{64}$")
        if record["status"] == "proposed":
            self.assertEqual(record["rounds"], [])
            self.assertIsNone(record["schedule_source"]["read_on"])

    def test_approved_file_loads(self):
        record, _ = self.read(trial())
        self.assertEqual(len(record["rounds"]), 2)

    def test_refusals_name_the_place(self):
        def week(day):
            record = trial()
            record["rounds"][1]["week_ending"] = day
            if day == "2026-11-13":
                record["rounds"][1]["scheduled"] = "2026-11-18T10:30:00-05:00"
            return record

        def scheduled(text):
            record = trial()
            record["rounds"][0]["scheduled"] = text
            return record

        early = trial()
        early["rounds"][0]["moves"] = [move("2026-10-29T10:30:00-05:00")]
        no_read = trial()
        no_read["schedule_source"]["read_on"] = None
        one = trial(status="proposed")
        one["rounds"] = one["rounds"][:1]
        extra = trial(surprise=1)
        moved = trial()
        moved["rounds"][0]["moves"] = [move("2026-11-05T10:30:00-0500")]
        cases = [("not a Friday", week("2026-11-26"), ("round 2", "not a Friday")),
                 ("date only", scheduled("2026-11-04"), ("round 1", "scheduled", "offset")),
                 ("naive", scheduled("2026-11-04T10:30:00"), ("round 1", "scheduled", "offset")),
                 # Forms Python's fromisoformat takes and the page does not: [+-]hh:mm and hh:mm are required.
                 ("offset without a colon", scheduled("2026-11-04T10:30:00-0500"), ("round 1", "scheduled", "offset")),
                 ("hour only", scheduled("2026-11-04T10-05:00"), ("round 1", "scheduled", "offset")),
                 ("basic format", scheduled("20261104T103000-0500"), ("round 1", "scheduled", "offset")),
                 ("week date", scheduled("2026-W45-3T10:30:00-05:00"), ("round 1", "scheduled", "offset")),
                 ("move without a colon", moved, ("round 1", "move 1 to", "offset")),
                 ("early move", early, ("round 1", "move 1", "after its week ending")),
                 ("read_on", no_read, ("read_on",)),
                 ("proposed one", one, ("two rounds",)),
                 ("14 days", week("2026-11-13"), ("seven days",)),
                 ("extra key", extra, ("unexpected",))]
        for name, record, words in cases:
            with self.subTest(name):
                with self.assertRaises(TrialRefused) as caught:
                    self.read(record)
                for word in words:
                    self.assertIn(word, caught.exception.message)
        with self.subTest("not JSON"):
            with self.assertRaises(TrialRefused) as caught:
                self.read(raw=b"{not json")
            self.assertIn("JSON", caught.exception.message)

    def test_times_the_page_also_reads_load(self):
        for text in ("2026-11-04T10:30-05:00", "2026-11-04T15:30:00Z", "2026-11-04T10:30:00.5-05:00"):
            with self.subTest(text):
                self.assertEqual(window_close(self.round_one(scheduled=text)),
                                 datetime(2026, 11, 4, 15, 30, tzinfo=UTC) if ".5" not in text
                                 else datetime(2026, 11, 4, 15, 30, 0, 500000, tzinfo=UTC))

    def test_later_move_keeps_the_close_and_moves_the_expected_time(self):
        round_ = self.round_one(moves=[move("2026-11-05T10:30:00-05:00")])
        self.assertEqual(window_close(round_), datetime(2026, 11, 4, 15, 30, tzinfo=UTC))
        self.assertEqual(expected_at(round_), datetime(2026, 11, 5, 15, 30, tzinfo=UTC))

    def test_earlier_move_pulls_the_close_back(self):
        round_ = self.round_one(moves=[move("2026-11-03T10:30:00-05:00")])
        self.assertEqual(window_close(round_), datetime(2026, 11, 3, 15, 30, tzinfo=UTC))
        self.assertEqual(expected_at(round_), datetime(2026, 11, 3, 15, 30, tzinfo=UTC))

    def test_wrong_offset_is_taken_as_written(self):
        round_ = self.round_one(scheduled="2026-11-04T10:30:00-04:00")
        self.assertEqual(window_close(round_), datetime(2026, 11, 4, 14, 30, tzinfo=UTC))

    def test_round_id_and_find(self):
        record, _ = self.read(trial())
        self.assertEqual(round_id("WDISTUS1", "2026-10-30"), "eia-weekly:WDISTUS1:2026-10-30")
        self.assertTrue(fuels_trial.ROUND_ID.fullmatch("eia-weekly:WDISTUS1:2026-10-30"))
        self.assertEqual(find_round(record, "eia-weekly:WDISTUS1:2026-10-30"), record["rounds"][0])
        self.assertIsNone(find_round(record, "eia-weekly:WDISTUS1:2026-11-13"))


if __name__ == "__main__":
    unittest.main()
