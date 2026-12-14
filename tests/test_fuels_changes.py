"""What a refresh brought (fuels_changes) on SYNTHETIC snapshots from fuels_fakes: two snapshots compared by their
observations, never by their retrieval time."""
from datetime import date, timedelta
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import fuels_fakes  # noqa: E402
from second_order import fuels_changes, fuels_snapshots  # noqa: E402
from second_order.fuels_changes import compare_snapshots, desk_lines, lines  # noqa: E402

EARLY_END = date(2026, 10, 28)  # a Wednesday, before fuels_fakes.LAST
BEHIND = {role: EARLY_END for role in fuels_changes.ROLES}
DAY_AFTER = fuels_fakes.RETRIEVED + timedelta(days=1)


class Compare(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def snap(self, **options) -> dict:
        snapshot_id = fuels_fakes.write_snapshot(self.folder, **options)
        loaded = fuels_snapshots.load_all(self.folder)["snapshots"]
        return next(item for item in loaded if item["snapshot_id"] == snapshot_id)

    def test_same_observations_with_a_later_retrieval_are_the_same_data(self):
        a = self.snap()
        a_again = self.snap(retrieved=DAY_AFTER)
        self.assertNotEqual(a["snapshot_id"], a_again["snapshot_id"])
        change = compare_snapshots(a, a_again)
        self.assertEqual(change["case"], "same")
        through = fuels_fakes.LAST.isoformat()
        self.assertEqual(change["later"]["through"], through)
        self.assertEqual(lines(change, "reading"), [f"Requested again on {a_again['retrieved_on']}; the prices are "
                                                    f"the same as your reading's, through {through}."])
        self.assertEqual(desk_lines(change, "reading"), [])
        self.assertIn("the pinned snapshot's", lines(change, "pin")[0])
        self.assertIn("the note's snapshot's", lines(change, "note")[0])

    def test_later_dates_are_new_prices(self):
        a = self.snap(behind=BEHIND)
        b = self.snap(retrieved=DAY_AFTER)
        change = compare_snapshots(a, b)
        self.assertEqual((change["case"], change["new_through"], change["revised"]),
                         ("new", fuels_fakes.LAST.isoformat(), []))
        self.assertEqual(change["new_days"], 4)  # 29, 30 Oct, 2, 3 Nov
        self.assertEqual(lines(change, "reading"),
                         [f"New prices through {fuels_fakes.LAST.isoformat()} since your reading."])
        self.assertEqual(lines(change, "pin"), [f"New prices through 2026-11-03 since this version was pinned."])
        self.assertEqual(lines(change, "note"), ["New prices through 2026-11-03 since the note was written."])
        self.assertEqual(desk_lines(change, "reading"), ["new prices since your reading"])
        self.assertEqual(desk_lines(change, "pin"), ["new prices since the chain was pinned"])

    def test_a_changed_value_on_a_held_date_is_revised(self):
        a = self.snap(variant="negative")
        b = self.snap(variant="positive", retrieved=DAY_AFTER)
        change = compare_snapshots(a, b)
        self.assertEqual(change["case"], "revised")
        self.assertIsNone(change["new_through"])
        self.assertEqual(change["revised"], [["brent", "2026-11-03"]])
        self.assertEqual(lines(change, "reading"), ["EIA revised 1 price already held, on 2026-11-03."])
        self.assertEqual(desk_lines(change, "reading"), ["revised prices since your reading"])
        self.assertEqual(desk_lines(change, "pin"), ["revised prices since the chain was pinned"])

    def revised_at(self, changes: list[tuple[str, int]]) -> dict:
        """A later snapshot whose value of each (role, row) is changed: revised prices on dates both hold."""
        a = self.snap()
        b = self.snap(retrieved=DAY_AFTER)
        for role, row in changes:
            key = fuels_changes.SERIES[role]
            rows = [list(item) for item in b["series"][key]["observations"]]
            rows[row][1] = "1.00"
            b["series"][key] = dict(b["series"][key], observations=rows)
        return compare_snapshots(a, b)

    def test_revised_prices_on_two_dates_are_counted_from_the_first_to_the_last(self):
        change = self.revised_at([("brent", 3), ("brent", 7)])
        days = sorted(day for _, day in change["revised"])
        self.assertEqual(lines(change, "reading"),
                         [f"EIA revised 2 prices already held, from {days[0]} to {days[1]}."])

    def test_revised_prices_on_one_date_are_named_on_that_date(self):
        change = self.revised_at([("brent", 5), ("diesel", 5)])
        [day] = sorted({day for _, day in change["revised"]})
        self.assertEqual(lines(change, "reading"), [f"EIA revised 2 prices already held, on {day}."])

    def test_lines_embedded_in_a_sentence_lose_their_periods_and_capitals_but_keep_names(self):
        self.assertEqual(fuels_changes.embedded([
            "New prices through 2026-11-03 since the note was written.", "EIA revised 1 price already held, on 2026-11-03.",
            "Not compared: New York Harbor diesel is not stored in both snapshots."]),
            "new prices through 2026-11-03 since the note was written; EIA revised 1 price already held, on 2026-11-03; "
            "not compared: New York Harbor diesel is not stored in both snapshots")

    def test_new_and_revised_together(self):
        a = self.snap(variant="negative", behind={"brent": date(2026, 11, 2), "gasoline": date(2026, 11, 2),
                                                  "diesel": date(2026, 11, 2)})
        b = self.snap(variant="positive", retrieved=DAY_AFTER)
        # Brent's 2 Nov is the same in both, so nothing is revised; make the held date differ via 2 Nov of a variant.
        change = compare_snapshots(a, b)
        self.assertEqual((change["case"], change["new_through"], change["revised"]), ("new", "2026-11-03", []))
        c = self.snap(variant="negative", behind={"brent": date(2026, 11, 3), "gasoline": date(2026, 11, 3),
                                                  "diesel": date(2026, 11, 3)}, start=date(2025, 9, 1))
        earlier = dict(c)
        earlier["series"] = {**c["series"], fuels_changes.SERIES["brent"]: dict(
            c["series"][fuels_changes.SERIES["brent"]],
            observations=[*c["series"][fuels_changes.SERIES["brent"]]["observations"][:-1], ["2026-11-03", "1.00"]])}
        # Drop the last gasoline day from the earlier one so it has a later date to learn.
        key = fuels_changes.SERIES["gasoline"]
        earlier["series"][key] = dict(c["series"][key], observations=c["series"][key]["observations"][:-1])
        change = compare_snapshots(earlier, b)
        self.assertEqual(change["case"], "new_and_revised")
        self.assertEqual(change["revised"], [["brent", "2026-11-03"]])
        self.assertEqual(change["new_through"], "2026-11-03")
        self.assertEqual(len(lines(change, "reading")), 2)
        self.assertEqual(desk_lines(change, "reading"),
                         ["new prices since your reading", "revised prices since your reading"])

    def test_a_date_before_the_later_window_is_not_compared(self):
        a = self.snap()
        b = self.snap(start=date(2026, 10, 1), retrieved=DAY_AFTER)
        change = compare_snapshots(a, b)
        self.assertEqual(change["case"], "same")
        self.assertEqual(change["revised"], [])

    def test_a_date_inside_the_later_window_that_it_lacks_is_revised(self):
        a = self.snap()
        b = self.snap(retrieved=DAY_AFTER)
        key = fuels_changes.SERIES["diesel"]
        rows = b["series"][key]["observations"]
        gap = rows[10][0]
        b["series"][key] = dict(b["series"][key], observations=rows[:10] + rows[11:])
        change = compare_snapshots(a, b)
        self.assertEqual((change["case"], change["revised"]), ("revised", [["diesel", gap]]))

    def test_a_series_not_stored_in_both_is_not_compared(self):
        a = self.snap(behind=BEHIND)
        b = self.snap(retrieved=DAY_AFTER, rows={fuels_fakes.SERIES_OF["diesel"]: {"units": "$/BBL"}})
        self.assertEqual(b["series"][fuels_fakes.SERIES_OF["diesel"]]["state"], "refused")
        change = compare_snapshots(a, b)
        self.assertEqual((change["case"], change["not_compared"]), ("new", ["diesel"]))
        self.assertEqual(lines(change, "reading")[-1],
                         "Not compared: New York Harbor diesel is not stored in both snapshots.")
        self.assertEqual(change["revised"], [])

    def test_the_same_line_says_only_what_was_compared_when_a_series_was_not(self):
        a = self.snap()
        b = self.snap(retrieved=DAY_AFTER, rows={fuels_fakes.SERIES_OF["diesel"]: {"units": "$/BBL"}})
        change = compare_snapshots(a, b)
        self.assertEqual((change["case"], change["not_compared"]), ("same", ["diesel"]))
        through = fuels_fakes.LAST.isoformat()
        self.assertEqual(lines(change, "reading"), [
            f"Requested again on {b['retrieved_on']}; the prices it could compare are the same as your reading's, "
            f"through {through}.", "Not compared: New York Harbor diesel is not stored in both snapshots."])

    def test_the_not_compared_lines_come_last_one_per_role(self):
        """frontend/src/chainWords.ts comparisonLines slices the last len(not_compared) lines of a prices item."""
        a = self.snap(behind=BEHIND)
        refused = {fuels_fakes.SERIES_OF["diesel"]: {"units": "$/BBL"}}
        fred_id = fuels_fakes.write_fred_snapshot(self.folder)
        fred = next(item for item in fuels_snapshots.load_all(self.folder)["snapshots"]
                    if item["snapshot_id"] == fred_id)
        for earlier, later in ((a, self.snap(retrieved=DAY_AFTER, rows=refused)), (self.snap(), fred)):
            change = compare_snapshots(earlier, later)
            self.assertTrue(change["not_compared"])
            for against in ("reading", "pin", "note"):
                shown = lines(change, against)
                tail = [f"Not compared: {fuels_changes.LABELS[role]} is not stored in both snapshots."
                        for role in change["not_compared"]]
                self.assertEqual(shown[-len(tail):], tail)
                self.assertFalse(any(line.startswith("Not compared") for line in shown[:-len(tail)]))

    def test_a_fred_snapshot_is_not_comparable(self):
        a = self.snap()
        fred_id = fuels_fakes.write_fred_snapshot(self.folder)
        fred = next(item for item in fuels_snapshots.load_all(self.folder)["snapshots"]
                    if item["snapshot_id"] == fred_id)
        for pair in ((a, fred), (fred, a)):
            change = compare_snapshots(*pair)
            self.assertEqual((change["case"], change["new_through"], change["revised"], change["new_days"]),
                             ("not_comparable", None, [], 0))
            self.assertEqual(change["not_compared"], ["brent", "gasoline", "diesel"])
            self.assertEqual(len(lines(change, "reading")), 3)
            self.assertEqual(desk_lines(change, "reading"), [])


if __name__ == "__main__":
    unittest.main()
