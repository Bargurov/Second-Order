"""Behavioral tests of the single-week seasonal comparison; every value is synthetic."""

import unittest
import copy
from datetime import date, timedelta
from fractions import Fraction as F

from second_order.balance_definition import load_definition
from second_order.balance_engine import period_balance
from second_order.balance_season import (MIN_YEARS, SEASON_VERSION, SHARE_WORDS, context_ranges, four_week_comparison,
                                         later_comparison, shares, week_comparison, year_set)
from tests.balance_season_fakes import (PERIOD, REFUSED, example_context, example_table, flat_table, fuels_references,
                                        strings, widget_world, with_window)


def committed() -> dict:
    return load_definition("us-distillate-weekly")[0]


def compare(table=None, definition=None, period=PERIOD):
    return week_comparison(definition or committed(), table if table is not None else example_table(), period,
                           fuels_references([period]))


def windowed() -> dict:
    return with_window(committed(), "synthetic-2038", ["exports"], date(2038, 12, 3), date(2038, 12, 3))


def by_role(reply: dict) -> dict:
    return {term["role"]: term for term in reply["terms"]}


def numbers(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from numbers(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from numbers(item)
    else:
        yield value


class FakeWorldTests(unittest.TestCase):
    def test_fake_world_is_the_example(self):
        weeks = [date(2036, 12, 5), date(2037, 12, 4), date(2038, 12, 3), date(2039, 12, 9), date(2040, 12, 7)]
        results = [period_balance(committed(), example_table(), week) for week in weeks]
        self.assertEqual([r["closure_residual"] for r in results], [2, -3, 0, 5, -1])
        self.assertEqual([r["stock"]["level"] for r in results], [126540, 119880, 131205, 122310, 128774])


class WeekComparisonTests(unittest.TestCase):
    def test_example_week_against_five_years(self):
        reply = compare()
        self.assertEqual(reply["season_version"], SEASON_VERSION)
        self.assertEqual(reply["kind"], "week")
        self.assertEqual(reply["definition_id"], "us-distillate-weekly")
        self.assertEqual(reply["period"], PERIOD)
        self.assertEqual(reply["weeks"], [PERIOD])
        self.assertEqual(reply["state"], "computed")
        self.assertEqual(reply["problems"], [])
        self.assertEqual(reply["units"], {"stock": "kb", "flow": "kb_per_day"})
        self.assertEqual(reply["bound"], 15)
        self.assertEqual(reply["rounding_limit"], 30)
        self.assertEqual([y["year"] for y in reply["years"]], [2040, 2039, 2038, 2037, 2036])
        self.assertEqual([y["lag"] for y in reply["years"]], [1, 2, 3, 4, 5])
        self.assertEqual([y["weeks"] for y in reply["years"]],
                         [[date(2040, 12, 7)], [date(2039, 12, 9)], [date(2038, 12, 3)], [date(2037, 12, 4)],
                          [date(2036, 12, 5)]])
        self.assertEqual(reply["excluded"], [])
        self.assertEqual([t["role"] for t in reply["terms"]], ["production", "imports", "exports", "supplied"])
        terms = by_role(reply)
        self.assertEqual(terms["production"]["values"], [4934, 4889, 5027, 4811, 4958])
        expected = {
            "production": (1, "measured", 4862, F(24619, 5), 4811, 5027, "within", F(-309, 5), F(-2163, 5),
                           F(309, 2764)),
            "imports": (1, "smoothed", 104, F(774, 5), 96, 211, "within", F(-254, 5), F(-1778, 5), F(127, 1382)),
            "exports": (-1, "estimated", 1317, F(5402, 5), 968, 1187, "above", F(1183, 5), F(-8281, 5),
                        F(1183, 2764)),
            "supplied": (-1, "residual", 4256, F(20262, 5), 3868, 4301, "within", F(1018, 5), F(-7126, 5),
                         F(509, 1382)),
        }
        for role, (sign, kind, rate, average, low, high, position, rate_dev, dev, share) in expected.items():
            term = terms[role]
            self.assertEqual(
                (term["sign"], term["class"], term["rate"], term["average"], term["low"], term["high"],
                 term["position"], term["rate_deviation"], term["deviation"], term["share_of_difference"]),
                (sign, kind, rate, average, low, high, position, rate_dev, dev, share), role)
            self.assertEqual(term["standing"], "share")
        change = reply["stock_change"]
        self.assertEqual(change["value"], -4246)
        self.assertEqual(change["values"], [-960, 320, 707, -3356, 1395])
        self.assertEqual((change["average"], change["low"], change["high"], change["position"],
                          change["deviation"]), (F(-1894, 5), -3356, 1395, "below", F(-19336, 5)))
        closure = reply["closure_residual"]
        self.assertEqual((closure["value"], closure["average"], closure["deviation"]), (3, F(3, 5), F(12, 5)))
        self.assertEqual((closure["closes"], closure["years_not_closing"]), (True, []))
        shares = reply["shares"]
        self.assertEqual(shares["state"], "defined")
        self.assertEqual(shares["same_direction_sum"], F(19348, 5))
        self.assertEqual(shares["direction"], "below")
        self.assertEqual(shares["label"], {"kind": "spread", "role": None})
        self.assertEqual(sum(t["share_of_difference"] for t in reply["terms"]), 1)
        self.assertNotIn("terms", shares)

    def test_deviation_identity_is_exact(self):
        reply = compare()
        self.assertEqual(reply["deviation_check"], {"sum_of_parts": F(-19336, 5), "equals_difference": True})
        self.assertEqual(reply["stock_change"]["deviation"], F(-19336, 5))
        for value in numbers(reply):
            self.assertNotIsInstance(value, float)

    def test_product_supplied_stays_the_residual(self):
        reply = compare()
        self.assertEqual([t["role"] for t in reply["terms"] if t["class"] == "residual"], ["supplied"])
        self.assertEqual(reply["residual_role"], "supplied")
        self.assertIn("closure_residual", reply)
        self.assertNotIn("residual", reply)

    def test_arithmetic_is_not_a_cause(self):
        for reply in (compare(), compare(definition=windowed())):
            for text in strings(reply):
                for word in REFUSED:
                    self.assertNotIn(word, text.lower())

    def test_window_on_one_term_excludes_the_year_for_every_term(self):
        reply = compare(definition=windowed())
        self.assertEqual([y["year"] for y in reply["years"]], [2040, 2039, 2037, 2036])
        self.assertEqual(reply["excluded"], [{
            "year": 2038, "lag": 3, "weeks": [date(2038, 12, 3)],
            "problems": [{"code": "not_comparable", "role": "exports", "period": date(2038, 12, 3),
                          "window": "synthetic-2038"}]}])
        terms = by_role(reply)
        expected = {
            "production": (4898, 4811, 4958, "within", -252, F(18, 257)),
            "imports": (F(339, 2), 132, 211, "below", F(-917, 2), F(131, 1028)),
            "exports": (F(2217, 2), 1034, 1187, "above", F(-2919, 2), F(417, 1028)),
            "supplied": (4052, 3868, 4301, "within", -1428, F(102, 257)),
        }
        for role, (average, low, high, position, dev, share) in expected.items():
            term = terms[role]
            self.assertEqual((term["average"], term["low"], term["high"], term["position"], term["deviation"],
                              term["share_of_difference"]), (average, low, high, position, dev, share), role)
        self.assertEqual(reply["shares"]["same_direction_sum"], 3598)
        self.assertEqual(reply["shares"]["label"], {"kind": "spread", "role": None})
        self.assertEqual(len(terms["production"]["values"]), 4)

    def test_displayed_rounding_is_half_even_and_apart(self):
        reply = compare(definition=windowed())
        change = reply["stock_change"]
        self.assertEqual(round(change["average"], 1), F(-6502, 10))
        self.assertEqual(round(reply["closure_residual"]["deviation"], 1), F(22, 10))
        self.assertEqual(change["average"], F(-2601, 4))
        self.assertEqual(reply["closure_residual"]["deviation"], F(9, 4))
        self.assertEqual(reply["deviation_check"]["sum_of_parts"], F(-14383, 4))
        self.assertEqual(change["deviation"], F(-14383, 4))

    def test_three_years_withheld_with_every_reason(self):
        table = example_table()
        del table["imports"]["2039-12-09"]
        reply = compare(table, windowed())
        self.assertEqual(reply["state"], "withheld")
        self.assertEqual(reply["problems"], [{"code": "too_few_years", "years_left": 3, "needed": MIN_YEARS}])
        self.assertEqual([(e["year"], e["lag"], [p["code"] for p in e["problems"]]) for e in reply["excluded"]],
                         [(2039, 2, ["not_held"]), (2038, 3, ["not_comparable"])])
        self.assertEqual(reply["excluded"][0]["problems"],
                         [{"code": "not_held", "role": "imports", "period": date(2039, 12, 9), "window": None}])
        self.assertEqual([y["year"] for y in reply["years"]], [2040, 2037, 2036])

    def test_null_excludes_the_year(self):
        table = example_table()
        table["supplied"]["2037-12-04"] = None
        reply = compare(table)
        self.assertEqual(reply["state"], "computed")
        self.assertEqual([y["year"] for y in reply["years"]], [2040, 2039, 2038, 2036])
        self.assertEqual([(e["year"], [p["code"] for p in e["problems"]]) for e in reply["excluded"]],
                         [(2037, ["null"])])

    def test_previous_level_not_held_excludes_the_year(self):
        table = example_table()
        del table["stocks"]["2036-11-28"]
        reply = compare(table)
        self.assertEqual([e["year"] for e in reply["excluded"]], [2036])
        self.assertEqual(reply["excluded"][0]["problems"],
                         [{"code": "not_held", "role": "stocks", "period": date(2036, 11, 28), "window": None}])
        self.assertEqual(len(reply["years"]), 4)

    def test_no_neighbouring_week_is_used(self):
        table = example_table()
        del table["exports"]["2039-12-09"]
        for neighbour in ("2039-12-02", "2039-12-16"):
            self.assertIn(neighbour, table["exports"])
        reply = compare(table)
        self.assertEqual([e["year"] for e in reply["excluded"]], [2039])
        exports = by_role(reply)["exports"]
        self.assertEqual((exports["low"], exports["high"]), (968, 1121))
        self.assertEqual([y["year"] for y in reply["years"]], [2040, 2038, 2037, 2036])

    def test_committed_window_boundaries(self):
        table = flat_table(date(2016, 9, 2), date(2027, 4, 30))
        cases = [(date(2026, 10, 23), [], 5), (date(2026, 10, 30), [2021], 4), (date(2027, 3, 5), [2022], 4),
                 (date(2027, 3, 12), [], 5)]
        for period, excluded, used in cases:
            with self.subTest(period=period):
                reply = compare(table, period=period)
                self.assertEqual([e["year"] for e in reply["excluded"]], excluded)
                self.assertEqual(len(reply["years"]), used)
                self.assertEqual(reply["state"], "computed")
        reply = compare(table, period=date(2026, 10, 30))
        self.assertEqual(reply["excluded"][0]["weeks"], [date(2021, 10, 29)])
        self.assertEqual([(p["code"], p["role"], p["window"]) for p in reply["excluded"][0]["problems"]],
                         [("not_comparable", "exports", "export-processing-error-2021"),
                          ("not_comparable", "supplied", "export-processing-error-2021")])
        self.assertEqual([y["year"] for y in reply["years"]], [2025, 2024, 2023, 2022])

    def test_period_inside_the_window_withheld(self):
        table = flat_table(date(2016, 9, 2), date(2027, 4, 30))
        reply = compare(table, period=date(2021, 11, 5))
        self.assertEqual(reply["state"], "withheld")
        problem = reply["problems"][0]
        self.assertEqual((problem["code"], problem["period"]), ("period_withheld", date(2021, 11, 5)))
        self.assertEqual([(p["code"], p["role"]) for p in problem["problems"]],
                         [("not_comparable", "exports"), ("not_comparable", "supplied")])
        self.assertEqual(reply["terms"], [])

    def assertNoShares(self, reply):
        split = reply["shares"]
        self.assertEqual(split["state"], "withheld")
        self.assertEqual(split["withheld"], {"code": "does_not_close", "words": SHARE_WORDS["does_not_close"]})
        self.assertEqual((split["direction"], split["same_direction_sum"], split["label"]), (None, None, None))
        for term in reply["terms"]:
            self.assertEqual((term["share_of_difference"], term["standing"]), (None, None), term["role"])
        deviations = {term["role"]: term["deviation"] for term in reply["terms"]}
        unflagged = shares(deviations, reply["closure_residual"]["deviation"], reply["bound"])
        self.assertEqual(unflagged["withheld"]["code"], "rounding_only")
        for text in strings(reply):
            for word in REFUSED:
                self.assertNotIn(word, text.lower())

    def test_period_that_does_not_close(self):
        table = flat_table(date(2016, 9, 2), date(2027, 4, 30))
        period = date(2027, 3, 12)
        table["stocks"][period.isoformat()] = str(int(table["stocks"][period.isoformat()]) + 25)
        self.assertFalse(period_balance(committed(), table, period)["closes"])
        reply = compare(table, period=period)
        self.assertEqual((reply["state"], reply["problems"], len(reply["years"])), ("computed", [], 5))
        closure = reply["closure_residual"]
        self.assertEqual((closure["value"], closure["average"], closure["deviation"]), (25, 0, 25))
        self.assertEqual((closure["closes"], closure["years_not_closing"]), (False, []))
        self.assertNoShares(reply)
        self.assertEqual(reply["shares"]["difference"], 25)
        self.assertEqual([term["deviation"] for term in reply["terms"]], [0, 0, 0, 0])
        self.assertEqual(reply["stock_change"]["deviation"], 25)
        self.assertEqual(reply["deviation_check"], {"sum_of_parts": 25, "equals_difference": True})

    def test_reference_year_that_does_not_close(self):
        table = flat_table(date(2016, 9, 2), date(2027, 4, 30))
        period, reference = date(2027, 3, 12), date(2025, 3, 14)
        table["stocks"][reference.isoformat()] = str(int(table["stocks"][reference.isoformat()]) + 25)
        reply = compare(table, period=period)
        self.assertEqual((reply["state"], len(reply["years"])), ("computed", 5))
        self.assertEqual(reply["years"][1], {"year": 2025, "lag": 2, "weeks": [reference]})
        closure = reply["closure_residual"]
        self.assertEqual((closure["value"], closure["average"], closure["deviation"]), (0, 5, -5))
        self.assertEqual((closure["closes"], closure["years_not_closing"]), (True, [2025]))
        self.assertNoShares(reply)
        self.assertEqual(reply["shares"]["difference"], -5)
        self.assertEqual(reply["deviation_check"], {"sum_of_parts": -5, "equals_difference": True})

    def test_twenty_ninth_february_matches_the_range(self):
        table = flat_table(date(2031, 1, 3), date(2036, 3, 28))
        period = date(2036, 2, 29)
        reply = compare(table, period=period)
        self.assertEqual([y["year"] for y in reply["years"]], [2035, 2034, 2033, 2032, 2031])
        weeks = [date(2035, 3, 2), date(2034, 3, 3), date(2033, 2, 25), date(2032, 2, 27), date(2031, 2, 28)]
        self.assertEqual([y["weeks"] for y in reply["years"]], [[w] for w in weeks])
        self.assertEqual([item["week"] for item in fuels_references([period])[period]],
                         [w.isoformat() for w in weeks])
        self.assertEqual(len(reply["years"]), 5)

    def test_references_must_cover_every_week(self):
        definition, table = committed(), example_table()
        good = fuels_references([PERIOD])
        with self.assertRaisesRegex(ValueError, "^references"):
            week_comparison(definition, table, PERIOD, {})
        with self.assertRaisesRegex(ValueError, "^references"):
            year_set(definition, table, PERIOD, [PERIOD, date(2041, 12, 13)], good)
        uneven = {PERIOD: good[PERIOD], date(2041, 12, 13): good[PERIOD][:4]}
        with self.assertRaisesRegex(ValueError, "^references"):
            year_set(definition, table, PERIOD, [PERIOD, date(2041, 12, 13)], uneven)
        with self.assertRaisesRegex(ValueError, "^references"):
            week_comparison(definition, table, PERIOD, {PERIOD: []})

    def test_year_set_shape(self):
        result = year_set(committed(), example_table(), PERIOD, [PERIOD], fuels_references([PERIOD]))
        self.assertEqual(set(result), {"candidates", "years", "excluded"})
        self.assertEqual(result["candidates"], 5)

    def test_withheld_reply_keeps_its_shape(self):
        table = example_table()
        table["supplied"]["2037-12-04"] = None
        table["supplied"]["2036-12-05"] = None
        reply = compare(table)
        full = compare()
        self.assertEqual(reply["state"], "withheld")
        self.assertEqual(set(reply), set(full))
        self.assertEqual(reply["problems"], [{"code": "too_few_years", "years_left": 3, "needed": 4}])
        self.assertEqual(reply["terms"], [])
        for key in ("stock_change", "closure_residual", "deviation_check", "shares"):
            self.assertIsNone(reply[key])
        self.assertEqual(len(reply["years"]), 3)
        self.assertEqual(len(reply["excluded"]), 2)
        self.assertEqual(reply["bound"], 15)

    def test_malformed_reference_entries_refused(self):
        definition, table = committed(), example_table()
        good = fuels_references([PERIOD])
        cases = [["2040-12-07"], [{"year": 2040}], [{"week": "2040-12-07"}],
                 [{"year": 2040, "week": "not a date"}], [{"year": 2040, "week": 20401207}]]
        for entry in cases:
            with self.subTest(entry=entry):
                with self.assertRaisesRegex(ValueError, "^references:"):
                    week_comparison(definition, table, PERIOD, {PERIOD: entry + good[PERIOD][1:]})


def weeks_around(period: date, back: int, ahead: int) -> list:
    return [period + timedelta(days=7 * step) for step in range(-back, ahead + 1)]


def four_weeks(table=None, definition=None, period=PERIOD):
    return four_week_comparison(definition or committed(), table if table is not None else example_table(), period,
                                fuels_references(weeks_around(period, 3, 0)))


def later(table=None, definition=None, period=PERIOD):
    return later_comparison(definition or committed(), table if table is not None else example_table(), period,
                            fuels_references(weeks_around(period, 0, 3)))


def years_of(reply: dict) -> list:
    return [year["year"] for year in reply["years"]]


class FourWeekTests(unittest.TestCase):
    def test_four_weeks_ending_t_positions(self):
        reply = four_weeks()
        self.assertEqual((reply["kind"], reply["state"], reply["problems"]), ("four_week", "computed", []))
        self.assertEqual(reply["weeks"], weeks_around(PERIOD, 3, 0))
        self.assertEqual(years_of(reply), [2040, 2039, 2038, 2037, 2036])
        self.assertEqual(reply["residual_role"], "supplied")
        expected = {"production": (F(9789, 2), F(19527, 4), F(19773, 4), "within"),
                    "imports": (F(499, 4), F(569, 4), 166, "below"),
                    "exports": (F(4843, 4), F(2101, 2), 1083, "above"),
                    "supplied": (F(8083, 2), 3927, F(8093, 2), "within")}
        self.assertEqual([t["role"] for t in reply["terms"]], list(expected))
        for term in reply["terms"]:
            self.assertEqual((term["average"], term["low"], term["high"], term["position"]), expected[term["role"]])
        self.assertEqual([(t["sign"], t["class"]) for t in reply["terms"]],
                         [(1, "measured"), (1, "smoothed"), (-1, "estimated"), (-1, "residual")])

    def test_four_week_years_are_common(self):
        definition = with_window(committed(), "synthetic-2038", ["exports"], date(2038, 11, 19), date(2038, 11, 19))
        reply = four_weeks(definition=definition)
        self.assertEqual(years_of(reply), [2040, 2039, 2037, 2036])
        self.assertEqual([e["year"] for e in reply["excluded"]], [2038])
        self.assertEqual(years_of(compare(definition=definition)), [2040, 2039, 2038, 2037, 2036])

    def test_four_week_window_last_boundary(self):
        table = flat_table(date(2016, 9, 2), date(2027, 4, 30))
        reply = four_weeks(table, period=date(2027, 3, 26))
        self.assertEqual([e["year"] for e in reply["excluded"]], [2022])
        self.assertEqual(reply["excluded"][0]["weeks"][0], date(2022, 3, 4))
        self.assertEqual(len(reply["years"]), 4)
        reply = four_weeks(table, period=date(2027, 4, 2))
        self.assertEqual((reply["excluded"], len(reply["years"])), ([], 5))
        self.assertEqual(reply["years"][4]["weeks"][0], date(2022, 3, 11))

    def test_four_weeks_across_twenty_ninth_february(self):
        table = flat_table(date(2010, 12, 31), date(2016, 4, 29))
        reply = four_weeks(table, period=date(2016, 3, 4))
        self.assertEqual((reply["state"], reply["excluded"], len(reply["years"])), ("computed", [], 5))
        by_lag = {year["lag"]: year for year in reply["years"]}
        self.assertEqual((by_lag[3]["year"], by_lag[3]["weeks"]),
                         (2013, [date(2013, 2, 15), date(2013, 2, 22), date(2013, 3, 1), date(2013, 3, 1)]))
        self.assertEqual((by_lag[1]["year"], by_lag[1]["weeks"]),
                         (2015, [date(2015, 2, 13), date(2015, 2, 20), date(2015, 2, 27), date(2015, 3, 6)]))
        self.assertEqual((by_lag[4]["year"], by_lag[4]["weeks"]),
                         (2012, [date(2012, 2, 10), date(2012, 2, 17), date(2012, 2, 24), date(2012, 3, 2)]))

    def test_calendar_flags_repeat_keeps_both_weights(self):
        table = flat_table(date(2010, 12, 31), date(2016, 4, 29))
        table["production"]["2013-03-01"] = "5400"
        table["supplied"]["2013-03-01"] = "4499"
        back = four_weeks(table, period=date(2016, 3, 4))
        ahead = later(table, period=date(2016, 2, 12))
        for reply in (back, ahead):
            self.assertEqual(reply["calendar_flags"], [
                {"code": "repeated_week", "year": 2013, "lag": 3, "week": date(2013, 3, 1)}])
            self.assertEqual(len(reply["years"]), 5)
        self.assertEqual(by_role(back)["production"]["high"], 5200)
        self.assertEqual(ahead["sums"]["deviation"]["production"], -1120)
        del table["exports"]["2013-03-01"]
        only_four = four_weeks(table, period=date(2016, 3, 4))
        self.assertEqual(only_four["calendar_flags"], [])
        self.assertEqual(len(only_four["years"]), 4)

    def test_calendar_flags_gap_keeps_the_four_eligible_years(self):
        table = flat_table(date(2020, 12, 25), date(2027, 4, 30))
        for day in (5, 12, 19):
            end = date(2027, 3, day)
            for reply in (four_weeks(table, period=end), later(table, period=end - timedelta(days=21))):
                self.assertEqual((reply["state"], len(reply["years"])), ("computed", 4))
                self.assertEqual([row["year"] for row in reply["excluded"]], [2022])
                self.assertEqual(reply["calendar_flags"], [
                    {"code": "skipped_week", "year": 2024, "lag": 3, "week": date(2024, 3, 1)}])
        self.assertEqual(four_weeks(table, period=date(2027, 3, 26))["calendar_flags"], [])
        self.assertNotIn("calendar_flags", compare(table, period=date(2027, 3, 5)))

    def test_four_week_withheld_when_a_current_week_is_withheld(self):
        table = example_table()
        del table["supplied"]["2041-11-22"]
        reply = four_weeks(table)
        self.assertEqual(reply["state"], "withheld")
        self.assertEqual([(p["code"], p["period"]) for p in reply["problems"]], [("period_withheld", date(2041, 11, 22))])
        self.assertEqual(reply["terms"], [])


class LaterTests(unittest.TestCase):
    def test_later_sums_over_t_to_t3(self):
        reply = later()
        self.assertEqual((reply["kind"], reply["state"]), ("later", "computed"))
        self.assertEqual(reply["weeks"], weeks_around(PERIOD, 0, 3))
        self.assertEqual(years_of(reply), [2040, 2039, 2038, 2037, 2036])
        self.assertEqual(reply["sums"]["rate_deviation"], {"production": F(-306, 5), "imports": F(-104, 5),
                                                           "exports": F(4058, 5), "supplied": F(-2927, 5)})
        weeks = reply["per_week"]
        self.assertEqual([w["period"] for w in weeks], weeks_around(PERIOD, 0, 3))
        self.assertEqual([w["terms"]["supplied"]["rate_deviation"] for w in weeks],
                         [F(1018, 5), F(-2149, 5), F(-298, 5), F(-1498, 5)])
        self.assertEqual([w["terms"]["exports"]["rate_deviation"] for w in weeks],
                         [F(1183, 5), 240, F(1073, 5), F(602, 5)])
        self.assertEqual([w["stock_change_deviation"] for w in weeks],
                         [F(-19336, 5), F(6291, 5), F(-5068, 5), F(7342, 5)])
        self.assertEqual(reply["sums"]["stock_change_deviation"], F(-10771, 5))
        for week in weeks:
            parts = sum((t["deviation"] for t in week["terms"].values()), F(0)) + week["closure_residual_deviation"]
            self.assertEqual(parts, week["stock_change_deviation"])
        self.assertEqual(reply["sums"]["deviation"]["exports"],
                         -sum((w["terms"]["exports"]["rate_deviation"] for w in weeks), F(0)) * 7)

    def test_later_window_first_boundary_via_t_plus_3(self):
        table = flat_table(date(2016, 9, 2), date(2027, 4, 30))
        period = date(2026, 10, 9)
        reply = later(table, period=period)
        self.assertEqual([e["year"] for e in reply["excluded"]], [2021])
        self.assertEqual(reply["excluded"][0]["weeks"][3], date(2021, 10, 29))
        self.assertEqual(len(reply["years"]), 4)
        self.assertEqual(len(compare(table, period=period)["years"]), 5)
        reply = later(table, period=date(2026, 10, 2))
        self.assertEqual((reply["excluded"], len(reply["years"])), ([], 5))
        self.assertEqual(reply["years"][4]["weeks"][3], date(2021, 10, 22))

    def test_later_years_differ_from_the_week_years(self):
        definition = with_window(committed(), "synthetic-2037", ["supplied"], date(2037, 12, 18), date(2037, 12, 18))
        reply = later(definition=definition)
        self.assertEqual(years_of(reply), [2040, 2039, 2038, 2036])
        self.assertEqual(reply["per_week"][0]["stock_change_deviation"], F(-9223, 2))
        week = compare(definition=definition)
        self.assertEqual(years_of(week), [2040, 2039, 2038, 2037, 2036])
        self.assertEqual(week["stock_change"]["deviation"], F(-19336, 5))

    def test_later_weeks_not_yet_held_withheld(self):
        table = example_table()
        for role in table:
            for day in ("2041-12-20", "2041-12-27"):
                table[role].pop(day, None)
        reply = later(table)
        self.assertEqual(reply["state"], "withheld")
        self.assertEqual([(p["code"], p["period"]) for p in reply["problems"]],
                         [("period_withheld", date(2041, 12, 20)), ("period_withheld", date(2041, 12, 27))])
        for problem in reply["problems"]:
            self.assertEqual({p["code"] for p in problem["problems"]}, {"not_held"})
        self.assertEqual((reply["per_week"], reply["sums"]), ([], None))
        self.assertEqual(compare(table)["state"], "computed")

    def test_later_across_twenty_ninth_february(self):
        table = flat_table(date(2010, 12, 31), date(2016, 4, 29))
        reply = later(table, period=date(2016, 2, 26))
        self.assertEqual((reply["state"], reply["excluded"], len(reply["years"])), ("computed", [], 5))
        by_lag = {year["lag"]: year for year in reply["years"]}
        self.assertEqual((by_lag[3]["year"], by_lag[3]["weeks"]),
                         (2013, [date(2013, 3, 1), date(2013, 3, 1), date(2013, 3, 8), date(2013, 3, 15)]))
        self.assertEqual((by_lag[4]["year"], by_lag[4]["weeks"]),
                         (2012, [date(2012, 2, 24), date(2012, 3, 2), date(2012, 3, 9), date(2012, 3, 16)]))

    def test_cross_year_lags_named_by_the_period(self):
        table = flat_table(date(2036, 11, 7), date(2042, 1, 31))
        reply = later(table, period=date(2041, 12, 20))
        self.assertEqual(reply["state"], "computed")
        self.assertEqual(years_of(reply), [2040, 2039, 2038, 2037, 2036])
        self.assertEqual(reply["years"][2]["weeks"], [date(2038, 12, 17), date(2038, 12, 24), date(2038, 12, 31),
                                                      date(2039, 1, 7)])
        reply = four_weeks(table, period=date(2042, 1, 3))
        self.assertEqual(reply["state"], "computed")
        self.assertEqual(years_of(reply), [2041, 2040, 2039, 2038, 2037])
        self.assertEqual(reply["years"][2]["weeks"], [date(2038, 12, 10), date(2038, 12, 17), date(2038, 12, 24),
                                                      date(2038, 12, 31)])


class ContextTests(unittest.TestCase):
    def ranges(self, context=None, comparison=None, definition=None):
        context = example_context() if context is None else context
        comparison = comparison if comparison is not None else compare()
        return context_ranges(definition or committed(), context, PERIOD, comparison)

    def test_context_range_from_the_common_years(self):
        utilization, capacity = self.ranges()
        self.assertEqual((utilization["role"], utilization["unit"], utilization["state"]),
                         ("utilization", "percent", "computed"))
        self.assertEqual((utilization["value"], utilization["low"], utilization["high"], utilization["position"]),
                         (F(459, 5), F(452, 5), F(931, 10), "within"))
        self.assertEqual([(w["year"], w["week"]) for w in utilization["weeks"]],
                         [(2040, date(2040, 12, 7)), (2039, date(2039, 12, 9)), (2038, date(2038, 12, 3)),
                          (2037, date(2037, 12, 4)), (2036, date(2036, 12, 5))])
        self.assertEqual(utilization["values"], [F(920, 10), F(912, 10), F(931, 10), F(904, 10), F(926, 10)])
        self.assertEqual(utilization["period"], PERIOD)
        windowed_utilization = self.ranges(comparison=compare(definition=windowed()))[0]
        self.assertEqual((windowed_utilization["low"], windowed_utilization["high"]), (F(452, 5), F(463, 5)))
        self.assertEqual(len(windowed_utilization["weeks"]), 4)
        self.assertEqual((capacity["role"], capacity["state"], capacity["value"], capacity["values"]),
                         ("capacity", "withheld", None, []))
        self.assertEqual({p["code"] for p in capacity["problems"]}, {"not_held"})
        self.assertEqual(capacity["problems"][0], {"code": "not_held", "role": "capacity", "period": PERIOD})

    def test_context_reference_missing_withheld_not_reduced(self):
        context = example_context()
        del context["utilization"]["2039-12-09"]
        comparison = compare()
        utilization = self.ranges(context, comparison)[0]
        self.assertEqual(utilization["state"], "withheld")
        self.assertEqual(utilization["problems"], [{"code": "not_held", "role": "utilization",
                                                    "period": date(2039, 12, 9)}])
        self.assertEqual(len(comparison["years"]), 5)
        self.assertEqual(len(utilization["weeks"]), 5)
        context["utilization"]["2039-12-09"] = None
        self.assertEqual(self.ranges(context, comparison)[0]["problems"][0]["code"], "null")

    def test_context_without_the_series_withheld(self):
        comparison = compare()
        before = copy.deepcopy(comparison)
        ranges = self.ranges({}, comparison)
        self.assertEqual([r["state"] for r in ranges], ["withheld", "withheld"])
        self.assertEqual(comparison, before)
        self.assertEqual(compare(), before)

    def test_context_on_the_four_week_comparison_reads_week_t(self):
        week = self.ranges()[0]
        four = self.ranges(comparison=four_weeks())[0]
        for key in ("weeks", "values", "low", "high", "position", "value"):
            self.assertEqual(four[key], week[key], key)
        self.assertEqual(four["values"], [F(920, 10), F(912, 10), F(931, 10), F(904, 10), F(926, 10)])
        self.assertEqual((four["low"], four["high"], four["position"]), (F(452, 5), F(931, 10), "within"))
        later_range = self.ranges(comparison=later())[0]
        self.assertEqual(later_range["weeks"], week["weeks"])

    def test_context_period_outside_the_comparison_weeks_refused(self):
        with self.assertRaises(ValueError):
            context_ranges(committed(), example_context(), date(2041, 12, 13), compare())

    def test_withheld_comparison_withholds_the_context(self):
        table = example_table()
        table["supplied"]["2041-12-06"] = None
        comparison = compare(table)
        for entry in self.ranges(comparison=comparison):
            self.assertEqual((entry["state"], entry["problems"]), ("withheld", [{"code": "comparison_withheld"}]))

    def test_context_never_changes_a_comparison(self):
        for comparison in (compare(), four_weeks(), later()):
            before = copy.deepcopy(comparison)
            self.ranges(comparison=comparison)
            self.assertEqual(comparison, before)


class WholeReplyTests(unittest.TestCase):
    def test_replies_hold_no_causal_or_probability_word(self):
        for definition in (committed(), windowed()):
            replies = [compare(definition=definition), four_weeks(definition=definition), later(definition=definition)]
            replies.append(self.ranges_of(definition, replies[0]))
            for reply in replies:
                for text in strings(reply):
                    for word in REFUSED:
                        self.assertNotIn(word, text.lower())

    def ranges_of(self, definition, comparison):
        return context_ranges(definition, example_context(), PERIOD, comparison)

    def test_widget_season(self):
        definition, table, period, references = widget_world()
        reply = week_comparison(definition, table, period, references)
        self.assertEqual(reply["state"], "computed")
        self.assertEqual(len(reply["years"]), 5)
        self.assertEqual(reply["shares"]["difference"], 7)
        terms = {t["role"]: t for t in reply["terms"]}
        self.assertEqual(terms["output"]["deviation"], 7)
        for role in ("shipments", "balancing"):
            self.assertEqual((terms[role]["deviation"], terms[role]["standing"]), (0, "no_difference"))
        self.assertEqual(reply["shares"]["direction"], "above")
        self.assertEqual(reply["shares"]["label"], {"kind": "mostly", "role": "output"})
        self.assertEqual(reply["deviation_check"], {"sum_of_parts": 7, "equals_difference": True})
        self.assertEqual(reply["bound"], F(23, 20))

    def test_widget_multi_week_and_context(self):
        definition, table, period, references = widget_world()
        four = four_week_comparison(definition, table, period, references)
        self.assertEqual((four["state"], len(four["years"]), four["residual_role"]), ("computed", 5, "shipments"))
        terms = {t["role"]: t for t in four["terms"]}
        self.assertEqual((terms["output"]["average"], terms["output"]["low"], terms["output"]["high"],
                          terms["output"]["position"]), (F(49, 4), 12, 12, "above"))
        self.assertEqual((terms["shipments"]["class"], terms["shipments"]["position"]), ("residual", "within"))
        after = later_comparison(definition, table, period, references)
        self.assertEqual((after["state"], len(after["years"])), ("computed", 5))
        self.assertEqual([week["period"] for week in after["per_week"]],
                         [period + timedelta(days=7 * step) for step in range(4)])
        for week in after["per_week"]:
            parts = sum((t["deviation"] for t in week["terms"].values()), F(0)) + week["closure_residual_deviation"]
            self.assertEqual(parts, week["stock_change_deviation"], week["period"])
        self.assertEqual(after["sums"]["deviation"], {"output": 7, "shipments": 0, "balancing": 0})
        self.assertEqual(after["sums"]["stock_change_deviation"], 7)
        week = week_comparison(definition, table, period, references)
        readings = {period.isoformat(): "81.5"}
        readings.update({year["weeks"][0].isoformat(): value
                         for year, value in zip(week["years"], ("80.0", "80.4", "79.6", "80.8", "80.2"))})
        [rate] = context_ranges(definition, {"rate": readings}, period, week)
        self.assertEqual((rate["role"], rate["unit"], rate["state"], rate["problems"]),
                         ("rate", "percent", "computed", []))
        self.assertEqual([item["week"] for item in rate["weeks"]], [year["weeks"][0] for year in week["years"]])
        self.assertEqual((rate["value"], rate["low"], rate["high"], rate["position"]),
                         (F(163, 2), F(398, 5), F(404, 5), "above"))


if __name__ == "__main__":
    unittest.main()
