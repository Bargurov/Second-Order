import unittest
from datetime import date, timedelta
from fractions import Fraction as F

from second_order.fuels_weekly_range import five_year_range, nearest_friday, reference_weeks


def weeks_of(latest):
    return [item["week"] for item in reference_weeks(latest)]


def held_for(latest, levels):
    weeks = [date.fromisoformat(w) for w in weeks_of(latest)]
    return {week: F(level) for week, level in zip(weeks, levels)}


LATEST = date(2026, 11, 6)


class ReferenceWeekTests(unittest.TestCase):
    def test_mid_year(self):
        self.assertEqual(weeks_of(LATEST), ["2025-11-07", "2024-11-08", "2023-11-03", "2022-11-04", "2021-11-05"])

    def test_start_of_year(self):
        latest = date(2027, 1, 1)
        self.assertEqual(weeks_of(latest), ["2026-01-02", "2025-01-03", "2023-12-29", "2022-12-30", "2021-12-31"])
        self.assertEqual(reference_weeks(latest)[4]["target"], "2022-01-01")

    def test_end_of_year(self):
        latest = date(2027, 12, 31)
        self.assertEqual(weeks_of(latest), ["2027-01-01", "2026-01-02", "2025-01-03", "2023-12-29", "2022-12-30"])
        self.assertEqual(reference_weeks(latest)[2]["target"], "2024-12-31")

    def test_year_labels_run_from_y_minus_1_to_y_minus_5(self):
        self.assertEqual([item["year"] for item in reference_weeks(LATEST)], [2025, 2024, 2023, 2022, 2021])

    def test_29_february_without_one_becomes_28_february(self):
        items = reference_weeks(date(2036, 2, 29))
        by_year = {item["year"]: item for item in items}
        self.assertEqual(by_year[2035]["target"], "2035-02-28")
        self.assertEqual(by_year[2035]["week"], "2035-03-02")

    def test_29_february_in_a_leap_year_is_kept(self):
        by_year = {item["year"]: item for item in reference_weeks(date(2036, 2, 29))}
        self.assertEqual(by_year[2032]["target"], "2032-02-29")
        self.assertEqual(by_year[2032]["week"], "2032-02-27")

    def test_nearest_friday_is_at_most_three_days_away_for_every_day_of_2024(self):
        day = date(2024, 1, 1)
        while day.year == 2024:
            friday = nearest_friday(day)
            self.assertEqual(friday.weekday(), 4)
            self.assertLessEqual(abs((friday - day).days), 3)
            day += timedelta(days=1)


class PositionTests(unittest.TestCase):
    levels = ["100", "110", "120", "130", "140"]

    def position(self, latest_value):
        result = five_year_range(held_for(LATEST, self.levels), LATEST, F(latest_value))
        self.assertEqual(result["state"], "computed")
        self.assertIsNone(result["problem"])
        self.assertEqual((result["low"], result["high"]), ("100", "140"))
        return result["position"]

    def test_below_the_low(self):
        self.assertEqual(self.position("99.9"), "below")

    def test_equal_to_the_low_is_within(self):
        self.assertEqual(self.position("100"), "within")

    def test_between_is_within(self):
        self.assertEqual(self.position("125"), "within")

    def test_equal_to_the_high_is_within(self):
        self.assertEqual(self.position("140"), "within")

    def test_above_the_high(self):
        self.assertEqual(self.position("140.1"), "above")

    def test_weeks_carry_exact_text_and_held_flag(self):
        result = five_year_range(held_for(LATEST, ["100.5", "110", "120", "130", "140"]), LATEST, F(125))
        self.assertEqual(result["weeks"][0], {"year": 2025, "target": "2025-11-06", "week": "2025-11-07",
                                              "held": True, "value": "100.5"})
        self.assertEqual(result["low"], "100.5")


class WithheldTests(unittest.TestCase):
    def test_gap_2023_is_unavailable_and_uses_no_neighbour(self):
        values = held_for(LATEST, ["100", "110", "120", "130", "140"])
        del values[date(2023, 11, 3)]
        values[date(2023, 10, 27)] = F(115)
        values[date(2023, 11, 10)] = F(125)
        result = five_year_range(values, LATEST, F(120))
        self.assertEqual(result["state"], "unavailable")
        self.assertIsNone(result["low"])
        self.assertIsNone(result["high"])
        self.assertIsNone(result["position"])
        self.assertIn("3 November 2023", result["problem"])
        self.assertIn("No figure is held", result["problem"])
        self.assertEqual(result["problem"], "No figure is held for the week ending 3 November 2023, the week "
                                            "used for 2023; no neighbouring week is used.")
        held = {item["year"]: item["held"] for item in result["weeks"]}
        self.assertFalse(held[2023])
        self.assertTrue(held[2024])

    def test_null_2023_is_unavailable(self):
        values = held_for(LATEST, ["100", "110", "120", "130", "140"])
        values[date(2023, 11, 3)] = None
        result = five_year_range(values, LATEST, F(120))
        self.assertEqual(result["state"], "unavailable")
        self.assertEqual(result["problem"], "EIA gave no value for the week ending 3 November 2023, the week "
                                            "used for 2023.")
        entry = [item for item in result["weeks"] if item["year"] == 2023][0]
        self.assertTrue(entry["held"])
        self.assertIsNone(entry["value"])

    def test_four_years_held_is_never_computed(self):
        values = held_for(LATEST, ["100", "110", "120", "130", "140"])
        del values[date(2021, 11, 5)]
        result = five_year_range(values, LATEST, F(120))
        self.assertEqual(result["state"], "unavailable")
        self.assertIsNone(result["position"])
        self.assertIn("5 November 2021", result["problem"])


if __name__ == "__main__":
    unittest.main()
