"""What was held for an EIA weekly round (second_order.fuels_round_held): the panel, the ids and their digest, the
first loads and the held-set check. Every figure is SYNTHETIC."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from round_world import five_years, write_changed_terms, write_weekly
from second_order import fuels_weekly_snapshots
from second_order.fuels_round_held import (NO_VALUE_HELD, SET_DIFFERS, SET_DIFFERS_01, SET_STORE, SET_TIME,
                                           SHOWN_FIELDS, evidence, evidence_sha256, first_loaded, held_panel,
                                           set_check, snapshot_ids)
from second_order.fuels_weekly_snapshots import NO_FILE_FOR_SERIES, WEEKLY_MISSING, load_weekly
from second_order.fuels_weekly_sources import CONTENT_DIR, load_weekly_sources

UTC = timezone.utc
SERIES = "WDISTUS1"
W = five_years(datetime(2026, 10, 23).date())  # SYNTHETIC levels 110000 to 114000 for 23 Oct's five reference weeks
TO_23_OCT = {"2026-10-16": "104286", "2026-10-23": "102824"}


def at(month: int, day: int, hour: int = 6) -> datetime:
    return datetime(2026, month, day, hour, tzinfo=UTC)


def record_of(content: Path = CONTENT_DIR) -> dict:
    return next(entry for entry in load_weekly_sources(content)[0]["series"] if entry["series_id"] == SERIES)


class Store(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "weekly"
        self.record = record_of()

    def write(self, retrieved: datetime, weeks: dict, **options) -> str:
        return write_weekly(self.folder, retrieved, weeks, **options)

    def loaded(self) -> dict:
        return load_weekly(self.folder)

    def panel(self, content: Path | None = None) -> dict:
        return held_panel(self.loaded(), self.record if content is None else record_of(content), SERIES)


class Panel(Store):
    def test_panel_shows_latest_week_with_change_and_range(self):
        the_id = self.write(at(10, 28), W | TO_23_OCT)
        shown = self.panel()
        self.assertEqual((shown["state"], shown["week"], shown["value"]), ("shown", "2026-10-23", "102824"))
        self.assertEqual(shown["previous"], {"week": "2026-10-16", "value": "104286"})
        self.assertEqual(shown["change"], {"value": "-1462", "word": "draw"})
        self.assertEqual((shown["range"]["low"], shown["range"]["high"], shown["range"]["position"]),
                         ("110000", "114000", "below"))
        self.assertEqual((shown["snapshot_id"], shown["retrieved_at"]), (the_id, at(10, 28).isoformat()))
        self.assertEqual(set(shown), set(SHOWN_FIELDS))
        json.dumps(shown)  # JSON-native: no Fraction, no date

    def test_range_unavailable_keeps_its_sentence(self):
        self.write(at(10, 28), TO_23_OCT)
        shown = self.panel()
        self.assertEqual(shown["state"], "shown")
        self.assertEqual(shown["range"]["state"], "unavailable")
        self.assertIn("No figure is held for the week ending", shown["range"]["problem"])

    def test_latest_null_week_skipped(self):
        self.write(at(10, 28), W | {**TO_23_OCT, "2026-10-23": None})
        shown = self.panel()
        self.assertEqual((shown["state"], shown["week"], shown["value"]), ("shown", "2026-10-16", "104286"))
        self.assertEqual(shown["change"], None)
        self.assertIn("No figure is held for the week ending 9 October 2026", shown["change_problem"])

    def test_entry_refused_is_withheld(self):
        the_id = self.write(at(10, 28), TO_23_OCT, state="refused")
        shown = self.panel()
        self.assertEqual((shown["state"], shown["week"], shown["value"]), ("withheld", None, None))
        self.assertEqual((shown["snapshot_id"], shown["retrieved_at"]), (the_id, at(10, 28).isoformat()))
        self.assertTrue(shown["problem"])
        self.assertEqual({key for key, value in shown.items() if value is not None},
                         {"state", "problem", "snapshot_id", "retrieved_at"})

    def test_changed_terms_withheld(self):
        self.write(at(10, 28), W | TO_23_OCT)
        changed = write_changed_terms(self.root / "changed")
        shown = self.panel(changed)
        self.assertEqual((shown["state"], shown["week"], shown["value"]), ("withheld", None, None))
        self.assertTrue(shown["problem"])

    def test_none_without_store_or_series(self):
        shown = held_panel(load_weekly(self.folder), self.record, SERIES)
        self.assertEqual((shown["state"], shown["problem"]), ("none", WEEKLY_MISSING))
        self.assertEqual({key for key, value in shown.items() if value is not None}, {"state", "problem"})
        self.write(at(10, 28), {"2026-10-23": "8000"}, series_id="WGTSTUS1", alone=True)
        shown = self.panel()
        self.assertEqual((shown["state"], shown["problem"]), ("none", NO_FILE_FOR_SERIES))

    def test_none_when_every_week_is_null(self):
        self.write(at(10, 28), {"2026-10-16": None, "2026-10-23": None})
        shown = self.panel()
        self.assertEqual((shown["state"], shown["problem"]), ("none", NO_VALUE_HELD))

    def test_newest_for_the_series_not_newest_file(self):
        the_id = self.write(at(10, 28), W | TO_23_OCT)
        self.write(at(10, 29), {"2026-10-23": "8000"}, series_id="WGTSTUS1", alone=True)
        shown = self.panel()
        self.assertEqual((shown["state"], shown["snapshot_id"], shown["value"]), ("shown", the_id, "102824"))


class HeldSet(Store):
    def test_snapshot_ids_oldest_first_and_empty_unless_verified(self):
        self.assertEqual(snapshot_ids(self.loaded()), [])
        first = self.write(at(10, 28), W | TO_23_OCT)
        second = self.write(at(11, 5), W | TO_23_OCT)
        self.assertEqual(snapshot_ids(self.loaded()), [first, second])
        (self.folder / (first + ".json")).write_bytes(b"{}")
        self.assertEqual(self.loaded()["state"], "changed")
        self.assertEqual(snapshot_ids(self.loaded()), [])

    def test_evidence_is_panel_ids_and_digest_from_one_load(self):
        self.write(at(10, 28), W | TO_23_OCT)
        loaded = self.loaded()
        shown, ids = held_panel(loaded, self.record, SERIES), snapshot_ids(loaded)
        self.assertEqual(evidence(loaded, self.record, SERIES),
                         {"shown": shown, "snapshot_ids": ids, "sha256": evidence_sha256(shown, ids)})

    def test_digest_is_canonical_json(self):
        self.write(at(10, 28), W | TO_23_OCT)
        loaded = self.loaded()
        shown, ids = held_panel(loaded, self.record, SERIES), snapshot_ids(loaded)
        self.assertEqual(evidence_sha256(shown, ids), hashlib.sha256(json.dumps(
            {"shown": shown, "snapshot_ids": ids}, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False).encode("utf-8")).hexdigest())
        self.assertEqual(evidence_sha256(dict(reversed(list(shown.items()))), ids), evidence_sha256(shown, ids))
        self.assertEqual(evidence_sha256({"problem": "TEST VALUE: שלום"}, []), hashlib.sha256(
            '{"shown":{"problem":"TEST VALUE: שלום"},"snapshot_ids":[]}'.encode("utf-8")).hexdigest())

    def test_digest_changes_with_any_field(self):
        self.write(at(10, 28), W | TO_23_OCT)
        loaded = self.loaded()
        shown, ids = held_panel(loaded, self.record, SERIES), snapshot_ids(loaded)
        base = evidence_sha256(shown, ids)
        other_range = shown | {"range": shown["range"] | {"low": "109999"}}
        self.assertNotEqual(evidence_sha256(other_range, ids), base)
        self.assertNotEqual(evidence_sha256(shown, ["b" * 64, "a" * 64]), evidence_sha256(shown, ["a" * 64, "b" * 64]))
        self.assertNotEqual(evidence_sha256(shown, ids + ["c" * 64]), base)

    def test_evidence_changes_with_any_new_snapshot(self):
        self.write(at(10, 28), W | TO_23_OCT)
        before = evidence(self.loaded(), self.record, SERIES)
        self.write(at(10, 29), W | TO_23_OCT)  # a later file with the same weeks
        after = evidence(self.loaded(), self.record, SERIES)
        self.assertEqual(len(after["snapshot_ids"]), 2)
        self.assertNotEqual(after["snapshot_ids"], before["snapshot_ids"])
        self.assertNotEqual(after["shown"]["snapshot_id"], before["shown"]["snapshot_id"])
        self.assertNotEqual(after["sha256"], before["sha256"])

    def test_first_loaded_is_earliest_retrieval(self):
        self.write(at(11, 5), W | TO_23_OCT)
        self.write(at(10, 28), W | {"2026-10-23": "102824", "2026-10-16": None})
        first = first_loaded(self.loaded(), SERIES)
        self.assertEqual(first["2026-10-23"], at(10, 28).isoformat())
        self.assertEqual(first["2026-10-16"], at(10, 28).isoformat())  # a null counts
        self.assertEqual(first_loaded(load_weekly(self.root / "none"), SERIES), {})

    def test_first_loaded_ignores_a_file_that_did_not_request_the_series(self):
        self.write(at(10, 28), {"2026-10-23": "8000"}, series_id="WGTSTUS1", alone=True)
        self.assertEqual(first_loaded(self.loaded(), SERIES), {})

    def test_0_2_matches_then_differs(self):
        first = self.write(at(10, 28), W | TO_23_OCT)
        basis = {"snapshot_ids": [first]}
        saved = at(11, 3).isoformat()
        self.assertEqual(set_check(self.loaded(), basis, saved, SERIES), {"state": "matches", "problem": None})
        self.write(at(11, 1), W | TO_23_OCT)  # retrieved before the saving time, written after it
        self.assertEqual(set_check(self.loaded(), basis, saved, SERIES),
                         {"state": "cannot_confirm", "problem": SET_DIFFERS})
        self.write(at(11, 4), W | TO_23_OCT)  # after the saving time: not counted
        self.assertEqual(set_check(self.loaded(), {"snapshot_ids": snapshot_ids(self.loaded())[:2]}, saved, SERIES),
                         {"state": "matches", "problem": None})
        (self.folder / (first + ".json")).unlink()
        self.assertEqual(set_check(self.loaded(), basis, saved, SERIES),
                         {"state": "cannot_confirm", "problem": SET_DIFFERS})

    def test_0_1_count_and_newest(self):
        first = self.write(at(10, 28), W | TO_23_OCT)
        second = self.write(at(10, 30), {"2026-10-23": "8000"}, series_id="WGTSTUS1", alone=True)
        basis = {"data": {"snapshots_checked": 2, "newest_snapshot_id": first}}  # the newest that requested the series
        saved = at(11, 3).isoformat()
        self.assertEqual(set_check(self.loaded(), basis, saved, SERIES), {"state": "matches", "problem": None})
        (self.folder / (second + ".json")).unlink()
        self.assertEqual(set_check(self.loaded(), basis, saved, SERIES),
                         {"state": "cannot_confirm", "problem": SET_DIFFERS_01})

    def test_store_not_verifying_cannot_confirm(self):
        first = self.write(at(10, 28), W | TO_23_OCT)
        (self.folder / (first + ".json")).write_bytes(b"{}")
        loaded = self.loaded()
        self.assertEqual(set_check(loaded, {"snapshot_ids": [first]}, at(11, 3).isoformat(), SERIES),
                         {"state": "cannot_confirm", "problem": SET_STORE.format(problem=loaded["problem"])})

    def test_snapshot_without_retrieval_time_cannot_confirm(self):
        loaded = {"state": "verified", "problem": None, "snapshots": [{"snapshot_id": "a" * 64}]}
        self.assertEqual(set_check(loaded, {"snapshot_ids": ["a" * 64]}, at(11, 3).isoformat(), SERIES),
                         {"state": "cannot_confirm", "problem": SET_TIME})

    def test_missing_store_and_empty_ids_match(self):
        loaded = load_weekly(self.folder)
        self.assertEqual(loaded["state"], "missing")
        saved = at(11, 3).isoformat()
        self.assertEqual(set_check(loaded, {"snapshot_ids": []}, saved, SERIES), {"state": "matches", "problem": None})
        self.assertEqual(set_check(loaded, {"data": {"snapshots_checked": 0, "newest_snapshot_id": None}}, saved, SERIES),
                         {"state": "matches", "problem": None})
        self.assertEqual(set_check(loaded, {"snapshot_ids": ["a" * 64]}, saved, SERIES)["problem"], SET_DIFFERS)


if __name__ == "__main__":
    unittest.main()
