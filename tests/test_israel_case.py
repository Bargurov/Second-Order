"""Tests for the Brent-in-shekels arithmetic. Every value is SYNTHETIC."""

import unittest
from datetime import date, timedelta
from fractions import Fraction

from second_order import israel_case as case


def weekdays(year: int, month: int, count: int) -> list[date]:
    day = date(year, month, 1)
    found = []
    while len(found) < count:
        if day.weekday() < 5:
            found.append(day)
        day += timedelta(days=1)
    return found


def every_weekday(first: date, last: date, value) -> dict:
    """`value` on every weekday from `first` to `last` (SYNTHETIC)."""
    held, day = {}, first
    while day <= last:
        if day.weekday() < 5:
            held[day] = Fraction(value)
        day += timedelta(days=1)
    return held


def table(rows: list[dict]) -> list[tuple]:
    return [(row["month"], row["state"], row["reason"]) for row in rows]


def flat_month(year, month, dollar, rate, count=12, brent=None, rates=None):
    brent = {} if brent is None else brent
    rates = {} if rates is None else rates
    for day in weekdays(year, month, count):
        brent[day] = Fraction(dollar)
        rates[day] = Fraction(rate)
    return brent, rates


class IsraelCaseTests(unittest.TestCase):
    def test_the_decomposition_is_exact(self):
        brent, rate = flat_month(2031, 1, 80, "3.5")
        flat_month(2031, 2, 96, "3.85", brent=brent, rates=rate)
        flat_month(2031, 3, 72, "3.6", brent=brent, rates=rate)
        figures = [case.month_figures(brent, rate, m) for m in ("2031-01", "2031-02", "2031-03")]
        for before, after in zip(figures, figures[1:]):
            change = case.decompose(before, after)
            self.assertEqual((1 + change["dollar"]) * (1 + change["rate"]), 1 + change["shekels"])
            self.assertEqual(change["both"], change["dollar"] * change["rate"])
        first = case.decompose(figures[0], figures[1])
        self.assertEqual(first["dollar"], Fraction(1, 5))
        self.assertEqual(first["rate"], Fraction(1, 10))
        self.assertEqual(first["shekels"], Fraction(32, 100))

    def test_the_ratio_of_the_lines_not_their_gap_is_the_currency_change(self):
        brent, rate = flat_month(2031, 1, 100, 3)
        flat_month(2031, 2, 120, "3.3", brent=brent, rates=rate)
        figures = [case.month_figures(brent, rate, m) for m in ("2031-01", "2031-02")]
        table = case.indexed(figures)
        self.assertEqual(table["months"], ["2031-01", "2031-02"])
        self.assertEqual(table["dollar"], [Fraction(100), Fraction(120)])
        self.assertEqual(table["shekels"], [Fraction(100), Fraction(132)])
        self.assertEqual(table["rate_ratio"][1], Fraction(11, 10))
        self.assertEqual(table["shekels"][1] - table["dollar"][1], 12)

    def test_the_product_of_averages_is_not_the_average_of_daily_prices(self):
        brent = {date(2031, 1, 1): Fraction(100), date(2031, 1, 2): Fraction(80)}
        rate = {date(2031, 1, 1): Fraction(3), date(2031, 1, 2): Fraction(4)}
        figures = case.month_figures(brent, rate, "2031-01")
        self.assertEqual(figures.shekels, 315)
        self.assertEqual(case.average_of_daily(brent, rate, "2031-01"), 310)
        self.assertEqual(case.covariance(brent, rate, "2031-01"), -5)
        self.assertEqual(case.average_of_daily(brent, rate, "2031-01"),
                         figures.shekels + case.covariance(brent, rate, "2031-01"))

    def test_holiday_nulls_are_left_out_of_common_days(self):
        brent, rate = flat_month(2031, 1, 80, 3, count=5)
        days = weekdays(2031, 1, 5)
        brent[days[1]] = None
        del rate[days[3]]
        self.assertEqual(case.common_days(brent, rate, "2031-01"), [days[0], days[2], days[4]])
        self.assertEqual(case.common_days(brent, rate, "2031-02"), [])

    def test_a_month_with_fewer_than_ten_common_days_is_not_computed(self):
        brent, rate = flat_month(2031, 1, 80, 3, count=8)
        brent[date(2031, 1, 31)] = Fraction(80)
        rate[date(2031, 1, 31)] = Fraction(3)
        rows = case.months(brent, rate, brent_end=date(2031, 1, 31), rate_end=date(2031, 1, 31),
                           today=date(2031, 2, 15))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["month"], "2031-01")
        self.assertEqual(rows[0]["state"], "not_computed")
        self.assertEqual(rows[0]["reason"], "9 common days (fewer than 10).")

    def test_a_month_not_ended_or_past_an_inputs_end_is_not_computed(self):
        brent, rate = flat_month(2031, 1, 80, 3)
        flat_month(2031, 2, 80, 3, brent=brent, rates=rate)
        flat_month(2031, 3, 80, 3, brent=brent, rates=rate)
        rows = case.months(brent, rate, brent_end=date(2031, 2, 27), rate_end=date(2031, 3, 20),
                           today=date(2031, 3, 25))
        by_month = {row["month"]: row for row in rows}
        self.assertEqual(by_month["2031-01"]["state"], "computed")
        self.assertEqual(by_month["2031-02"]["reason"], "Brent ends on 27 Feb 2031.")
        self.assertEqual(by_month["2031-03"]["reason"], "The month has not ended.")
        rows = case.months(brent, rate, brent_end=date(2031, 3, 31), rate_end=date(2031, 1, 5),
                           today=date(2031, 4, 2))
        by_month = {row["month"]: row for row in rows}
        self.assertEqual(by_month["2031-01"]["reason"], "The representative rates end on 5 Jan 2031.")
        self.assertEqual(by_month["2031-03"]["reason"], "The representative rates end on 5 Jan 2031.")

    def test_an_input_covers_a_month_through_its_last_weekday(self):
        brent, rate = flat_month(2031, 5, 80, 3)
        flat_month(2031, 8, 80, 3, brent=brent, rates=rate)
        rows = case.months(brent, rate, brent_end=date(2031, 5, 30), rate_end=date(2031, 5, 30),
                           today=date(2031, 6, 3))
        self.assertEqual(rows[0]["state"], "computed")
        rows = case.months(brent, rate, brent_end=date(2031, 8, 29), rate_end=date(2031, 8, 29),
                           today=date(2031, 9, 2))
        self.assertEqual(rows[-1]["month"], "2031-08")
        self.assertEqual(rows[-1]["state"], "computed")
        rows = case.months(brent, rate, brent_end=date(2031, 5, 29), rate_end=date(2031, 5, 30),
                           today=date(2031, 6, 3))
        self.assertEqual(rows[0]["reason"], "Brent ends on 29 May 2031.")
        rows = case.months(brent, rate, brent_end=date(2031, 5, 30), rate_end=date(2031, 5, 29),
                           today=date(2031, 6, 3))
        self.assertEqual(rows[0]["reason"], "The representative rates end on 29 May 2031.")

    def test_a_change_needs_the_month_before_computed(self):
        brent, rate = flat_month(2031, 1, 100, 3)
        flat_month(2031, 2, 120, "3.3", count=4, brent=brent, rates=rate)
        flat_month(2031, 3, 150, 3, brent=brent, rates=rate)
        flat_month(2031, 4, 150, 3, brent=brent, rates=rate)
        rows = case.months(brent, rate, brent_end=date(2031, 4, 30), rate_end=date(2031, 4, 30),
                           today=date(2031, 5, 3))
        states = [row["state"] for row in rows]
        self.assertEqual(states, ["computed", "not_computed", "computed", "computed"])
        self.assertIsNone(rows[0]["change"])
        self.assertEqual(rows[2]["reason"], "No change: the month before was not computed.")
        self.assertIsNone(rows[2]["change"])
        self.assertEqual(rows[3]["change"]["shekels"], 0)
        self.assertIsNone(rows[3]["reason"])

    def test_a_month_an_input_starts_inside_is_not_computed(self):
        end, today = date(2025, 12, 5), date(2025, 12, 10)
        not_ended = ("2025-12", "not_computed", "The month has not ended.")
        rates = every_weekday(date(2025, 9, 1), end, "3.7")
        brent = every_weekday(date(2025, 10, 14), end, 80)  # Tuesday 14 October
        rows = case.months(brent, rates, brent_end=end, rate_end=end, today=today)
        self.assertEqual(table(rows), [("2025-09", "not_computed", "Brent starts on 14 Oct 2025."),
                                       ("2025-10", "not_computed", "Brent starts on 14 Oct 2025."),
                                       ("2025-11", "computed", "No change: the month before was not computed."),
                                       not_ended])
        self.assertEqual([row["figures"] is None for row in rows], [True, True, False, True])
        self.assertIsNone(rows[2]["change"])
        self.assertEqual(rows[2]["figures"].days[0], date(2025, 11, 3))

        brent = every_weekday(date(2025, 9, 1), end, 80)
        rates = every_weekday(date(2025, 10, 15), end, "3.7")  # Wednesday 15 October
        rows = case.months(brent, rates, brent_end=end, rate_end=end, today=today)
        self.assertEqual(table(rows), [("2025-09", "not_computed", "The representative rates start on 15 Oct 2025."),
                                       ("2025-10", "not_computed", "The representative rates start on 15 Oct 2025."),
                                       ("2025-11", "computed", "No change: the month before was not computed."),
                                       not_ended])
        self.assertIsNone(rows[2]["change"])

        # 1 and 2 November 2025 are a weekend, so a first day on Monday 3 November covers the month; Tuesday 4 does not.
        for late in ("brent", "rates"):
            with self.subTest(late=late):
                early, monday = every_weekday(date(2025, 9, 1), end, 80), every_weekday(date(2025, 11, 3), end, 80)
                brent, rates = (monday, early) if late == "brent" else (early, monday)
                rows = case.months(brent, rates, brent_end=end, rate_end=end, today=today)
                self.assertEqual([row["state"] for row in rows],
                                 ["not_computed", "not_computed", "computed", "not_computed"])
                reason = ("Brent starts on 3 Nov 2025." if late == "brent"
                          else "The representative rates start on 3 Nov 2025.")
                self.assertEqual([row["reason"] for row in rows[:2]], [reason, reason])
                tuesday = every_weekday(date(2025, 11, 4), end, 80)
                brent, rates = (tuesday, early) if late == "brent" else (early, tuesday)
                rows = case.months(brent, rates, brent_end=end, rate_end=end, today=today)
                self.assertEqual(rows[2]["state"], "not_computed")
                self.assertEqual(rows[2]["reason"], reason.replace("3 Nov", "4 Nov"))

    def test_a_missing_observation_inside_coverage_is_not_a_coverage_start(self):
        end, today = date(2025, 12, 31), date(2026, 1, 5)
        brent = every_weekday(date(2025, 9, 1), end, 80)
        rates = every_weekday(date(2025, 9, 1), end, "3.7")
        brent[date(2025, 9, 1)] = None  # EIA held the day without a value: Brent's coverage still starts on 1 Sep
        brent[date(2025, 10, 1)] = None  # a Brent holiday on October's first weekday
        del rates[date(2025, 10, 2)]  # a Bank of Israel holiday
        del rates[date(2025, 12, 1)]  # no rate on December's first weekday
        rows = case.months(brent, rates, brent_end=end, rate_end=end, today=today)
        self.assertEqual([row["state"] for row in rows], ["computed"] * 4)
        self.assertEqual([row["reason"] for row in rows],
                         ["No change: the month before was not computed.", None, None, None])
        self.assertEqual((len(rows[0]["figures"].days), len(rows[1]["figures"].days), len(rows[3]["figures"].days)),
                         (21, 21, 22))
        for row in rows:
            self.assertNotIn("starts on", row["reason"] or "")

        for day in list(rates):  # a Bank of Israel gap inside coverage: October keeps nine common days
            if date(2025, 10, 1) <= day <= date(2025, 10, 20):
                del rates[day]
        rows = case.months(brent, rates, brent_end=end, rate_end=end, today=today)
        self.assertEqual(table(rows)[1], ("2025-10", "not_computed", "9 common days (fewer than 10)."))

    def test_a_change_is_never_taken_across_a_month_not_computed(self):
        end, today = date(2025, 12, 31), date(2026, 1, 5)
        brent = every_weekday(date(2025, 9, 1), end, 80) | every_weekday(date(2025, 11, 3), date(2025, 11, 28), 96)
        rates = {day: value for day, value in every_weekday(date(2025, 9, 1), end, "3.7").items()
                 if not date(2025, 11, 10) <= day <= date(2025, 11, 28)}  # November keeps five common days
        rows = case.months(brent, rates, brent_end=end, rate_end=end, today=today)
        self.assertEqual(table(rows), [("2025-09", "computed", "No change: the month before was not computed."),
                                       ("2025-10", "computed", None),
                                       ("2025-11", "not_computed", "5 common days (fewer than 10)."),
                                       ("2025-12", "computed", "No change: the month before was not computed.")])
        self.assertEqual(rows[1]["change"]["shekels"], 0)
        self.assertIsNone(rows[3]["change"])  # never a change against October

    def test_per_litre_uses_158_987294928_litres(self):
        self.assertEqual(case.LITRES_PER_BARREL, Fraction("158.987294928"))
        self.assertEqual(case.MIN_COMMON_DAYS, 10)
        brent, rate = flat_month(2031, 1, 100, 3)
        figures = case.month_figures(brent, rate, "2031-01")
        self.assertEqual(figures.per_litre, Fraction(300) / Fraction("158.987294928"))
        self.assertIn("the month's average dollar price × the month's average rate", case.DEFINITION)


if __name__ == "__main__":
    unittest.main()
