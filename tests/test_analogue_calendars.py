import unittest
from datetime import date, timedelta

from second_order import fuels_weekly_range
from second_order.analogue_calendars import (AnnualCalendar, MonthlyCalendar, QuarterlyCalendar, WeeklyCalendar,
                                             nearest_weekday)
from second_order.analogue_core_contract import Calendar


def calendars():
    return [WeeklyCalendar(4), MonthlyCalendar(True), MonthlyCalendar(False), QuarterlyCalendar(True),
            QuarterlyCalendar(False), AnnualCalendar()]


class CalendarTests(unittest.TestCase):
    def test_weekly_is_the_projects_rule(self):
        start = date(2020, 1, 1)
        for offset in range(3000):
            day = start + timedelta(days=offset)
            self.assertEqual(nearest_weekday(day, 4), fuels_weekly_range.nearest_friday(day))
        cal = WeeklyCalendar(4)
        for latest in (date(2026, 11, 27), date(2024, 3, 1), date(2028, 2, 29)):
            expected = [(item["year"], date.fromisoformat(item["week"]))
                        for item in fuels_weekly_range.reference_weeks(latest)]
            self.assertEqual(cal.season_references(latest, 5), expected)
            self.assertEqual(len(expected), 5)

    def test_period_arithmetic_round_trips(self):
        starts = {"weekly": date(2026, 11, 27), "monthly": date(2026, 11, 1), "quarterly": date(2026, 10, 1),
                  "annual": date(2026, 1, 1)}
        for cal in calendars():
            for start in (starts[cal.name], date(2025, 12, 26) if cal.name == "weekly" else date(2025, 1, 1)):
                for k in (-25, -1, 0, 1, 14):
                    self.assertEqual(cal.steps(start, cal.shift(start, k)), k, (cal.name, start, k))
        # year boundaries
        self.assertEqual(MonthlyCalendar(True).shift(date(2026, 1, 1), -1), date(2025, 12, 1))
        self.assertEqual(QuarterlyCalendar(True).shift(date(2026, 10, 1), 1), date(2027, 1, 1))
        self.assertEqual(QuarterlyCalendar(True).shift(date(2026, 1, 1), -1), date(2025, 10, 1))
        self.assertEqual(AnnualCalendar().shift(date(2026, 1, 1), -25), date(2001, 1, 1))

    def test_labels(self):
        self.assertEqual(QuarterlyCalendar(True).label(date(2026, 10, 1)), "2026 Q4")
        self.assertEqual(MonthlyCalendar(True).label(date(2026, 11, 1)), "Nov 2026")
        self.assertEqual(WeeklyCalendar(4).label(date(2026, 11, 27)), "week ending 27 Nov 2026")
        self.assertEqual(AnnualCalendar().label(date(2026, 1, 1)), "2026")
        # synthetic years below 100 keep the prototype's reading, deterministically
        self.assertEqual(MonthlyCalendar(True).label(date(31, 1, 1)), "Jan yr 31")
        self.assertEqual(AnnualCalendar().label(date(31, 1, 1)), "yr 31")

    def test_monthly_season_distance_wraps_the_year(self):
        cal = MonthlyCalendar(True)
        self.assertEqual(cal.season_distance(date(30, 12, 1), date(31, 1, 1)), (-1, 31))
        self.assertEqual(cal.season_distance(date(31, 1, 1), date(31, 1, 1)), (0, 31))
        self.assertEqual(cal.season_distance(date(31, 2, 1), date(31, 1, 1)), (1, 31))

    def test_season_distance_units(self):
        weekly = WeeklyCalendar(4)
        self.assertEqual(weekly.season_distance(date(2026, 11, 27), date(2025, 11, 28)), (-1, 2026))
        # 2 Jan 2026 is 7 days after the 2025 anniversary, so the season year is 2025
        self.assertEqual(weekly.season_distance(date(2026, 1, 2), date(2025, 12, 26)), (7, 2025))
        quarterly = QuarterlyCalendar(True)
        self.assertEqual(quarterly.season_distance(date(30, 10, 1), date(31, 1, 1)), (-1, 31))

    def test_season_anchor_and_references(self):
        self.assertEqual(WeeklyCalendar(4).season_anchor(2025, date(2026, 11, 27)), date(2025, 11, 28))
        self.assertEqual(MonthlyCalendar(True).season_anchor(2025, date(2026, 11, 1)), date(2025, 11, 1))
        self.assertEqual(QuarterlyCalendar(True).season_references(date(2026, 10, 1), 2),
                         [(2025, date(2025, 10, 1)), (2024, date(2024, 10, 1))])
        self.assertEqual(MonthlyCalendar(True).season_references(date(2026, 3, 1), 1), [(2025, date(2025, 3, 1))])

    def test_calendars_satisfy_the_protocol(self):
        for cal in calendars():
            self.assertIsInstance(cal, Calendar)
        self.assertEqual([c.cycle for c in calendars()], [52, 12, None, 4, None, None])

    def test_non_seasonal_calendar_has_no_season_distance(self):
        for cal in (MonthlyCalendar(False), QuarterlyCalendar(False), AnnualCalendar()):
            self.assertIsNone(cal.season_distance(date(2026, 1, 1), date(2025, 1, 1)))
            with self.assertRaises(ValueError):
                cal.season_anchor(2025, date(2026, 1, 1))

    def test_weekly_steps_refuses_partial_weeks(self):
        with self.assertRaises(ValueError):
            WeeklyCalendar(4).steps(date(2026, 11, 27), date(2026, 11, 29))


if __name__ == "__main__":
    unittest.main()
