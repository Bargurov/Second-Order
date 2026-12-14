"""Exercise historical inputs on both sides of an outcome. No observed data."""
import unittest
from datetime import date
from tests.test_analogue_acceptance import example


class ReferenceBreakTests(unittest.TestCase):
    def setUp(self):
        self.rows = example("us-copper-supply-monthly")["outcomes"]

    def test_a_post_break_pair_can_still_measure_pre_break_stock(self):
        for year in (33, 34, 35, 36, 37):
            for cell in self.rows[date(year, 1, 1)].values():
                self.assertFalse(cell["held"], (year, cell))
                self.assertIn("coverage", cell["reason"])

    def test_first_clean_reference_and_last_earlier_period_stay_available(self):
        for year in (29, 38):
            for cell in self.rows[date(year, 1, 1)].values():
                self.assertTrue(cell["held"], (year, cell))

    def test_no_mixed_stock_periods_in_any_held_horizon(self):
        held = [cell for row in self.rows.values() for cell in row.values() if cell["held"]]
        boundary = date(33, 1, 1)
        bad = [cell for cell in held if len({d < boundary for sid, _, d in cell["inputs"] if sid == "stocks"}) > 1]
        self.assertEqual(len(bad), 0)
        self.assertEqual(len(held), 1209)
