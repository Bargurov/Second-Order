"""Tests for the coverage arithmetic, the lanes and the go/no-go rule. SYNTHETIC inventories only."""
import ast
import time
import unittest
from pathlib import Path

from second_order import metals_history_coverage as cov
from second_order.metals_history_coverage import (
    candidate_eligible, eligible_years, expected_windows, go_no_go, january_reprint_set, lane_months, months_between,
    required_months, required_stock_months, required_use_months, season_year, season_years, state_available,
    state_computable, target_for)
from tests.metals_history_fakes import coverage_inventory, coverage_issue

LAST = "2025-09"


def cont(first, last=LAST):
    return frozenset(months_between(first, last))


def years(first, breaks=(), last=LAST, drop=(), stocks_drop=(), available=None):
    base = cont(first, last)
    stocks = base - frozenset(drop) - frozenset(stocks_drop)
    use = base - frozenset(drop)
    result = eligible_years(stocks, use, last, breaks, available)
    return [result[m] for m in range(1, 13)]


def monthly(first, last, skip=()):
    return [coverage_issue(m) for m in months_between(first, last) if m not in skip]


class MonthHelperTests(unittest.TestCase):
    def test_month_arithmetic(self):
        self.assertEqual(cov.month_text(cov.month_index("2015-06") - 12), "2014-06")
        self.assertEqual(months_between("2014-11", "2015-02"), ["2014-11", "2014-12", "2015-01", "2015-02"])


class InputSetTests(unittest.TestCase):
    def test_input_sets_of_june_2015(self):
        stocks, use = required_stock_months("2015-06"), required_use_months("2015-06")
        self.assertEqual(len(stocks), 13)
        self.assertEqual(min(stocks), "2009-06")
        self.assertEqual(max(stocks), "2015-06")
        self.assertEqual(len(use), 39)
        self.assertEqual(min(use), "2009-04")
        self.assertEqual(max(use), "2015-06")
        for m in ("2015-05", "2015-02", "2014-03"):
            self.assertIn(m, use)
        self.assertNotIn("2014-12", use)

    def test_required_months_is_the_labelled_union_of_the_helpers(self):
        pairs = required_months("2015-06")
        self.assertEqual(len(pairs), 52)
        self.assertEqual({m for s, m in pairs if s == "S"}, set(required_stock_months("2015-06")))
        self.assertEqual({m for s, m in pairs if s == "U"}, set(required_use_months("2015-06")))
        self.assertEqual({s for s, m in pairs}, {"S", "U"})


class ArithmeticTests(unittest.TestCase):
    def test_eligible_years_continuous(self):
        table = {
            "1996-05": [22, 22, 22, 22, 22, 23, 23, 23, 23, 22, 22, 22],
            "2003-01": [15, 16, 16, 16, 16, 16, 16, 16, 16, 15, 15, 15],
            "2004-01": [14, 15, 15, 15, 15, 15, 15, 15, 15, 14, 14, 14],
            "2005-01": [13, 14, 14, 14, 14, 14, 14, 14, 14, 13, 13, 13],
            "2008-01": [10, 11, 11, 11, 11, 11, 11, 11, 11, 10, 10, 10],
            "2009-01": [9, 10, 10, 10, 10, 10, 10, 10, 10, 9, 9, 9],
            "2010-01": [8, 9, 9, 9, 9, 9, 9, 9, 9, 8, 8, 8],
            "2024-01": [0] * 12,
        }
        started = time.monotonic()
        for first, expected in table.items():
            self.assertEqual(years(first), expected, first)
        self.assertLess(time.monotonic() - started, 30)

    def test_breaks(self):
        self.assertEqual(years("1996-05", ("2013-01",)), [15, 15, 15, 15, 15, 16, 16, 16, 16, 15, 15, 15])
        self.assertEqual(years("2004-01", ("2015-01",)), [7, 8, 8, 8, 8, 8, 8, 8, 8, 7, 7, 7])
        self.assertEqual(years("1999-05", ("2013-01",)), [12, 12, 12, 12, 12, 13, 13, 13, 13, 12, 12, 12])

    def test_a_target_whose_state_needs_a_broken_span_gets_zero(self):
        self.assertEqual(years("2004-01", ("2021-01",)), [0] * 12)

    def test_one_missing_month_removes_the_states_that_need_it(self):
        self.assertEqual(years("2004-01", drop=("2015-06",)), [14, 15, 15, 15, 15, 15, 8, 9, 9, 8, 14, 14])

    def test_stocks_are_needed_only_at_r_months(self):
        self.assertEqual(years("2004-01", stocks_drop=("2015-05",)), years("2004-01"))

    def test_each_month_is_judged_at_its_own_latest_target(self):
        for m in (10, 11, 12):
            self.assertEqual(target_for(m, LAST)[:4], "2024")
        for m in range(1, 10):
            self.assertEqual(target_for(m, LAST)[:4], "2025")
        self.assertEqual(target_for(10, LAST), "2024-10")
        self.assertEqual(years("2004-01", drop=("2024-10",)), [0, 0, 0, 15, 15, 15, 15, 15, 15, 0, 0, 0])

    def test_a_target_not_available_at_the_target_counts_zero(self):
        base = cont("2004-01")
        keyed = {m: "A" for m in base}
        self.assertEqual(years("2004-01", available=keyed), years("2004-01"))
        keyed["2024-10"] = "Z"
        self.assertEqual(years("2004-01", available=keyed), [0, 0, 0, 15, 15, 15, 15, 15, 15, 0, 0, 0])

    def test_state_available_is_the_largest_key_and_a_missing_key_raises(self):
        keys = {m: "A" for m in required_use_months("2015-06")}
        keys["2014-03"] = "C"
        self.assertEqual(state_available("2015-06", keys), "C")
        del keys["2015-05"]
        with self.assertRaises(ValueError):
            state_available("2015-06", keys)

    def test_state_computable_needs_inputs_and_no_break_in_the_span(self):
        base = cont("2004-01")
        self.assertTrue(state_computable("2015-06", base, base, ()))
        self.assertFalse(state_computable("2015-06", base - {"2015-05"}, base - {"2015-05"}, ()))
        self.assertFalse(state_computable("2015-06", base, base, ("2012-01",)))
        self.assertTrue(state_computable("2015-06", base, base, ("2015-07",)))

    def test_a_candidate_whose_end_state_is_available_later_is_not_eligible(self):
        base = cont("2004-01")
        keyed = {m: "A" for m in base}
        keyed["2015-06"] = "Z"
        self.assertFalse(candidate_eligible("2014-06", "2025-09", base, base, (), keyed))
        trimmed = base - {"2015-06"}
        keyed2 = {m: "A" for m in trimmed}
        self.assertTrue(candidate_eligible("2014-06", "2025-09", trimmed, trimmed, (), keyed2))

    def test_outcome_months_are_not_required(self):
        base = cont("2004-01")
        self.assertTrue(candidate_eligible("2015-06", "2025-09", base, base, ()))
        trimmed = base - {"2015-12"}
        self.assertTrue(candidate_eligible("2015-06", "2025-09", trimmed, trimmed, ()))

    def test_outcome_availability_is_never_read(self):
        base = cont("2004-01")
        keyed = {m: "A" for m in base}
        keyed["2014-09"] = "Z"
        keyed["2014-12"] = "Z"
        self.assertTrue(candidate_eligible("2014-06", "2025-09", base, base, (), keyed))

    def test_candidate_needs_a_twelve_month_horizon(self):
        base = cont("2004-01")
        self.assertTrue(candidate_eligible("2015-06", "2016-06", base, base, ()))
        self.assertFalse(candidate_eligible("2015-06", "2016-05", base, base, ()))

    def test_the_pool_counts_distinct_season_years(self):
        self.assertEqual(season_years(["2014-04", "2015-02"], "2025-03"), {2014, 2015})
        self.assertEqual(season_years(["2014-12", "2015-01", "2015-02"], "2025-01"), {2015})
        self.assertEqual(season_years(["2014-05"], "2025-03"), set())
        self.assertEqual(season_year("2014-12", "2025-01"), (-1, 2015))

    def test_reference_availability_when_the_last_state_is_not_computable(self):
        # Ruling R-b: with no state at `last`, the reference is the largest key at or before `last`.
        base = cont("2004-01") - {"2025-09"}
        keyed = {m: "A" for m in base}
        keyed["2025-08"] = "B"
        keyed["2025-11"] = "Z"  # after `last`: never the reference
        result = eligible_years(base, base, LAST, (), keyed)
        self.assertEqual(result[9], 0)
        self.assertGreater(result[8], 0)


class VerdictTests(unittest.TestCase):
    def pool(self, low, month=3):
        pool = {m: 20 for m in range(1, 13)}
        pool[month] = low
        return pool

    def test_go_no_go_verdicts(self):
        full = go_no_go(self.pool(15))
        self.assertEqual((full["verdict"], full["eligible_years"], full["limiting_month"]), ("full", 15, 3))
        self.assertEqual(full["text"], "At least 15 eligible years at every target month: the full analogue method may "
                         "run; an analogue-set summary still needs five distinct qualifying episodes.")
        for low in (14, 10):
            r = go_no_go(self.pool(low))
            self.assertEqual(r["verdict"], "isolated_parallels_only")
            self.assertEqual(r["text"], "10 to 14 eligible years at the limiting target month: isolated parallels only, "
                             "without aggregate summaries.")
        for low in (9, 0):
            r = go_no_go(self.pool(low))
            self.assertEqual(r["verdict"], "stop")
            self.assertEqual(r["text"], "Fewer than 10 eligible years at a target month: the monthly case stops; "
                             "annual context only.")
        tie = {m: 12 for m in range(1, 13)}
        self.assertEqual(go_no_go(tie)["limiting_month"], 1)

    def test_go_no_go_on_the_continuous_lists(self):
        expect = {"2003-01": ("full", 15), "2004-01": ("isolated_parallels_only", 14),
                  "2008-01": ("isolated_parallels_only", 10), "2009-01": ("stop", 9)}
        for first, (verdict, low) in expect.items():
            result = eligible_years(cont(first), cont(first), LAST)
            r = go_no_go(result)
            self.assertEqual((r["verdict"], r["eligible_years"], r["limiting_month"]), (verdict, low, 1), first)


class WindowTests(unittest.TestCase):
    def test_expected_windows(self):
        jun = expected_windows(coverage_issue("2015-06"))
        self.assertEqual(jun["stocks"], {"from": "2014-06", "to": "2015-06", "basis": "rule-2019"})
        self.assertEqual(jun["consumption"], {"from": "2014-07", "to": "2015-06", "basis": "rule-2019"})
        self.assertFalse(jun["unknown"])
        jan = expected_windows(coverage_issue("2015-01"))
        self.assertEqual(jan["consumption"], {"from": "2014-01", "to": "2015-01", "basis": "rule-2019"})
        read = coverage_issue("2015-06", windows_read={"stocks": {"from": "2014-01", "to": "2015-06"}, "consumption": None})
        w = expected_windows(read)
        self.assertEqual(w["stocks"], {"from": "2014-01", "to": "2015-06", "basis": "read"})
        self.assertEqual(w["consumption"]["basis"], "rule-2019")
        months = expected_windows(coverage_issue("2015-02/2015-03", combined_prints="months"))
        self.assertEqual(months["stocks"], {"from": "2014-03", "to": "2015-03", "basis": "rule-2019"})
        self.assertEqual(months["consumption"], {"from": "2014-04", "to": "2015-03", "basis": "rule-2019"})
        totals = expected_windows(coverage_issue("2015-02/2015-03", combined_prints="totals"))
        self.assertEqual((totals["stocks"], totals["consumption"], totals["unknown"]), (None, None, False))
        unknown = expected_windows(coverage_issue("2015-02/2015-03"))
        self.assertEqual((unknown["stocks"], unknown["consumption"], unknown["unknown"]), (None, None, True))
        assumed = expected_windows(coverage_issue("2015-02/2015-03"), "months")
        self.assertEqual(assumed["stocks"]["to"], "2015-03")
        self.assertFalse(assumed["unknown"])


class LaneTests(unittest.TestCase):
    def lanes(self):
        inv = coverage_inventory(monthly("2010-01", "2012-12"))
        retr = lambda issue: issue["issue_id"] != "2011-06"
        return lane_months(inv, retr, "latest"), lane_months(inv, retr, "first_published")

    def test_latest_is_not_established_when_a_later_issue_is_missing(self):
        latest, first = self.lanes()
        self.assertEqual(latest["as_of"], "2012-12")
        self.assertIn("2010-06", latest["stocks"]["not_established"])
        self.assertIn("2010-06", first["stocks"]["held"])
        self.assertIn("2010-06", latest["use"]["held"])
        self.assertIn("2010-07", latest["use"]["not_established"])
        self.assertIn("2010-08", latest["stocks"]["held"])
        self.assertIn("2010-08", first["stocks"]["held"])
        for table in ("stocks", "use"):
            self.assertIn("2011-06", latest[table]["held"])
            self.assertIn("2011-06", first[table]["not_established"])
        self.assertEqual(latest["lane"], "latest")

    def test_a_not_established_month_is_a_possible_printer(self):
        inv = coverage_inventory(monthly("2010-01", "2012-12", skip=("2011-06",)), not_established=["2011-06"])
        latest = lane_months(inv, lambda i: True, "latest")
        first = lane_months(inv, lambda i: True, "first_published")
        self.assertIn("2010-06", latest["stocks"]["not_established"])
        self.assertIn("2010-07", latest["use"]["not_established"])
        self.assertIn("2010-06", latest["use"]["held"])
        self.assertIn("2011-06", first["stocks"]["not_established"])

    def test_unknown_combined_windows_are_possible_printers(self):
        issues = monthly("2010-01", "2010-12") + [coverage_issue("2011-01/2011-06")]
        inv = coverage_inventory(issues)
        always = lambda i: True
        self.assertIn("2010-08", lane_months(inv, always, "latest")["stocks"]["not_established"])
        self.assertIn("2010-08", lane_months(inv, always, "latest", "months")["stocks"]["held"])
        self.assertIn("2010-08", lane_months(inv, always, "latest", "totals")["stocks"]["held"])
        self.assertEqual(lane_months(inv, always, "latest")["unknown_issues"], ["2011-01/2011-06"])
        self.assertEqual(lane_months(inv, always, "latest", "months")["unknown_issues"], [])

    def test_months_after_the_newest_issue_are_latest_as_of_it(self):
        inv = coverage_inventory(monthly("2010-01", "2010-12"), not_posted=["2011-01", "2011-02"])
        latest = lane_months(inv, lambda i: True, "latest")
        self.assertEqual(latest["as_of"], "2010-12")
        everything = latest["stocks"]["held"] | latest["stocks"]["not_established"]
        self.assertNotIn("2011-01", everything)
        self.assertNotIn("2011-02", everything)
        self.assertIn("2010-12", latest["stocks"]["held"])
        self.assertIn("2010-06", latest["stocks"]["held"])

    def test_availability_is_the_earliest_printing_issue(self):
        inv = coverage_inventory(monthly("2010-01", "2010-12"))
        latest = lane_months(inv, lambda i: True, "latest")
        self.assertEqual(latest["availability"]["2010-06"], "2010-06")
        self.assertEqual(latest["availability"]["2009-12"], "2010-01")
        self.assertEqual(latest["availability"]["2010-12"], "2010-12")
        self.assertTrue(set(latest["availability"]) <= latest["stocks"]["held"] | latest["use"]["held"])

    def test_lane_months_reports_rule_2019_months_and_unknown_issues(self):
        read = {"stocks": {"from": "2009-12", "to": "2010-01"}, "consumption": {"from": "2009-12", "to": "2010-01"}}
        inv = coverage_inventory([coverage_issue("2010-01", windows_read=read), coverage_issue("2010-02")])
        latest = lane_months(inv, lambda i: True, "latest")
        self.assertEqual(latest["unknown_issues"], [])
        self.assertIn("2009-12", latest["stocks"]["held"])
        self.assertIn("2010-02", latest["rule_2019_months"])
        self.assertIn("2009-12", latest["rule_2019_months"])  # the newest printer of 2009-12 is the 2010-02 issue
        self.assertEqual(latest["rule_2019_months"], sorted(latest["rule_2019_months"]))
        first = lane_months(inv, lambda i: True, "first_published")
        self.assertNotIn("2009-12", first["rule_2019_months"])  # its earliest printer read the window
        self.assertIn("2010-02", first["rule_2019_months"])


class JanuaryReprintTests(unittest.TestCase):
    def test_january_reprint_set_prefers_january_then_december_then_widest_joint_cover(self):
        inv = coverage_inventory([coverage_issue("2010-01"), coverage_issue("2010-11"), coverage_issue("2011-12")])
        result = january_reprint_set(inv, lambda i: True)
        self.assertEqual(result, {"issues": ["2010-01", "2010-11", "2011-12"], "uncovered": ["2010-12"],
                                  "unknown_windows": []})
        january_year = coverage_inventory([coverage_issue("2010-01"), coverage_issue("2010-12"), coverage_issue("2011-01"),
                                           coverage_issue("2011-03")])
        chosen = january_reprint_set(january_year, lambda i: True)
        self.assertEqual(chosen["issues"], ["2010-01", "2011-01", "2011-03"])
        december = january_reprint_set(coverage_inventory([coverage_issue("2010-12"), coverage_issue("2011-03")]),
                                       lambda i: True)
        self.assertIn("2010-12", december["issues"])

    def test_january_reprint_set_never_picks_an_unretrievable_issue(self):
        inv = coverage_inventory([coverage_issue("2010-01"), coverage_issue("2011-01"), coverage_issue("2010-12")])
        result = january_reprint_set(inv, lambda i: i["issue_id"] != "2011-01")
        self.assertNotIn("2011-01", result["issues"])
        self.assertIn("2010-12", result["issues"])

    def test_an_unknown_window_issue_is_listed_and_never_chosen(self):
        inv = coverage_inventory([coverage_issue("2010-01"), coverage_issue("2011-01/2011-02")])
        result = january_reprint_set(inv, lambda i: True)
        self.assertEqual(result["unknown_windows"], ["2011-01/2011-02"])
        self.assertNotIn("2011-01/2011-02", result["issues"])

    def test_a_spreadsheet_wins_a_tie_on_joint_cover_before_the_later_issue(self):
        read = {"stocks": {"from": "2010-01", "to": "2010-04"}, "consumption": {"from": "2010-01", "to": "2010-04"}}
        inv = coverage_inventory([coverage_issue("2010-05", fmt="xlsx", windows_read=read),
                                  coverage_issue("2010-06", windows_read=read)])
        result = january_reprint_set(inv, lambda i: True)
        self.assertEqual(result["issues"], ["2010-05"])
        self.assertEqual(result["uncovered"], ["2010-05", "2010-06"])


class PurityTests(unittest.TestCase):
    def test_the_module_imports_no_network_or_io_modules(self):
        tree = ast.parse(Path(cov.__file__).read_text(encoding="utf-8"))
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                names.add(node.module)
        for banned in ("httpx", "urllib.request", "http.client", "socket", "ssl", "requests"):
            self.assertNotIn(banned, names)


if __name__ == "__main__":
    unittest.main()
