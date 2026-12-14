"""Behavioral tests of the balance engine; every value is synthetic."""

import ast
import copy
import re
import sys
import unittest
from datetime import date, datetime
from fractions import Fraction
from pathlib import Path

from second_order import balance_engine
from second_order.balance_definition import WEEKDAYS, check_definition, load_definition
from second_order.balance_engine import ENGINE_VERSION, exact, period_balance, rounding_bound
from tests.balance_fakes import EXPECTED_CLOSURE, SYNTHETIC_TABLE, WIDGET_TABLE, synthetic_week, widget_definition

WEEK = date(2041, 12, 6)


def committed() -> dict:
    return load_definition("us-distillate-weekly")[0]


def run(table, period=WEEK, definition=None):
    return period_balance(definition or committed(), table, period)


def table_copy() -> dict:
    return copy.deepcopy(SYNTHETIC_TABLE)


def computed_values(result: dict) -> list:
    return ([result["stock"]["change"], result["implied_change"], result["closure_residual"], result["closes"]]
            + [term["contribution"] for term in result["terms"]])


class BalanceEngineTests(unittest.TestCase):
    def test_synthetic_week_balance(self):
        result = run(SYNTHETIC_TABLE)
        self.assertEqual(result["engine_version"], ENGINE_VERSION)
        self.assertEqual(result["state"], "computed")
        self.assertEqual([term["contribution"] for term in result["terms"]],
                         [Fraction(34034), Fraction(728), Fraction(-9219), Fraction(-29792)])
        self.assertEqual(result["stock"]["change"], -4246)
        self.assertEqual(result["implied_change"], -4249)
        self.assertEqual(result["closure_residual"], 3)
        self.assertEqual(result["bound"], 15)
        self.assertIs(result["closes"], True)
        self.assertEqual(result["previous"], date(2041, 11, 29))
        self.assertEqual(result["problems"], [])

    def test_every_synthetic_week_closes_as_stated(self):
        for week, stated in EXPECTED_CLOSURE.items():
            result = run(SYNTHETIC_TABLE, date.fromisoformat(week))
            self.assertEqual(result["closure_residual"], stated, week)
            self.assertIs(result["closes"], True, week)

    def test_bound_from_published_places(self):
        definition = committed()
        self.assertEqual(rounding_bound(definition), Fraction(15))
        one = copy.deepcopy(definition)
        one["stock"]["published_places"] = 1
        for term in one["terms"]:
            term["published_places"] = 1
        self.assertEqual(rounding_bound(one), Fraction(3, 2))
        self.assertEqual(rounding_bound(widget_definition()), Fraction(8, 5))

    def test_closure_boundary(self):
        for shift, residual, closes in ((12, 15, True), (13, 16, False), (-18, -15, True), (-19, -16, False)):
            table = table_copy()
            table["stocks"]["2041-12-06"] = str(114166 + shift)
            result = run(table)
            self.assertEqual(result["state"], "computed")
            self.assertEqual(result["closure_residual"], residual)
            self.assertEqual(result["implied_change"], -4249)
            self.assertIs(result["closes"], closes)

    def withheld_one(self, table, code, role, day):
        result = run(table)
        self.assertEqual(result["state"], "withheld")
        self.assertEqual(result["problems"], [{"code": code, "role": role, "period": day, "window": None}])
        self.assertEqual(computed_values(result), [None] * 8)
        self.assertEqual(result["bound"], 15)
        return result

    def test_withheld_term_not_held(self):
        table = table_copy()
        del table["exports"]["2041-12-06"]
        result = self.withheld_one(table, "not_held", "exports", WEEK)
        self.assertEqual(result["stock"]["level"], 114166)
        self.assertIsNone([t for t in result["terms"] if t["role"] == "exports"][0]["rate"])

    def test_withheld_null(self):
        table = table_copy()
        table["supplied"]["2041-12-06"] = None
        self.withheld_one(table, "null", "supplied", WEEK)

    def test_withheld_previous_level(self):
        table = table_copy()
        del table["stocks"]["2041-11-29"]
        self.withheld_one(table, "not_held", "stocks", date(2041, 11, 29))

    def test_role_absent_from_table(self):
        table = table_copy()
        del table["imports"]
        self.withheld_one(table, "not_held", "imports", WEEK)

    def test_window_union_boundaries(self):
        withheld = (("2021-10-29", "2021-10-22"), ("2021-11-05", "2021-10-29"),
                    ("2022-02-18", "2022-02-11"), ("2022-03-04", "2022-02-25"))
        for period, previous in withheld:
            result = run(synthetic_week(period, previous), date.fromisoformat(period))
            self.assertEqual(result["state"], "withheld")
            self.assertEqual([(p["code"], p["role"], p["period"], p["window"]) for p in result["problems"]],
                             [("not_comparable", "exports", date.fromisoformat(period), "export-processing-error-2021"),
                              ("not_comparable", "supplied", date.fromisoformat(period), "export-processing-error-2021")])
            self.assertEqual(computed_values(result), [None] * 8)
        for period, previous in (("2021-10-22", "2021-10-15"), ("2022-03-11", "2022-03-04")):
            result = run(synthetic_week(period, previous), date.fromisoformat(period))
            self.assertEqual(result["state"], "computed")
            self.assertEqual(result["closure_residual"], 0)

    def test_number_text_shapes_refused(self):
        for text in ("4,862", "+12", " 12", "1e3", "12.", "١٢", "12\n"):
            table = table_copy()
            table["production"]["2041-12-06"] = text
            with self.assertRaises(ValueError) as caught:
                run(table)
            message = str(caught.exception)
            self.assertIn("production", message)
            self.assertIn("2041-12-06", message)
            self.assertNotIn(text.strip() or "x", message.replace("2041-12-06", ""))

    def test_binary_values_refused(self):
        for value in (4862.0, 4862, True):
            table = table_copy()
            table["production"]["2041-12-06"] = value
            with self.assertRaises(ValueError) as caught:
                run(table)
            self.assertIn("production 2041-12-06", str(caught.exception))

    def test_period_off_weekday_refused(self):
        with self.assertRaises(ValueError) as caught:
            run(SYNTHETIC_TABLE, date(2041, 12, 5))
        self.assertTrue(str(caught.exception).startswith("period:"))

    def test_neutral_widget(self):
        definition = widget_definition()
        check_definition(definition)
        result = run(WIDGET_TABLE, date(2041, 12, 10), definition)
        self.assertEqual(result["previous"], date(2041, 11, 30))
        self.assertEqual([t["contribution"] for t in result["terms"]], [Fraction(120), Fraction(-91), Fraction(4)])
        self.assertEqual(result["implied_change"], 33)
        self.assertEqual(result["stock"]["change"], Fraction(65, 2))
        self.assertEqual(result["closure_residual"], Fraction(-1, 2))
        self.assertEqual(result["bound"], Fraction(8, 5))
        self.assertIs(result["closes"], True)

    def test_exact_large_and_fractional(self):
        self.assertEqual(exact("123456789.123", "x"), Fraction(123456789123, 1000))
        self.assertEqual(sum([exact("0.1", "x")] * 10, Fraction(0)), 1)

    def test_no_float_in_results(self):
        def walk(value):
            self.assertNotIsInstance(value, float)
            if isinstance(value, dict):
                for item in value.values():
                    walk(item)
            elif isinstance(value, list):
                for item in value:
                    walk(item)
        withheld = table_copy()
        del withheld["exports"]["2041-12-06"]
        results = [run(SYNTHETIC_TABLE), run(withheld), run(WIDGET_TABLE, date(2041, 12, 10), widget_definition())]
        self.assertEqual([result["state"] for result in results], ["computed", "withheld", "computed"])
        for result in results:
            walk(result)

    def test_period_must_be_a_date(self):
        for bad in (datetime(2041, 12, 6), "2041-12-06"):
            with self.assertRaises(ValueError) as caught:
                run(SYNTHETIC_TABLE, bad)
            self.assertEqual(str(caught.exception), "period: expected a date")

    def test_weekday_names_match_the_checker(self):
        self.assertEqual(balance_engine._DAY_NAMES, WEEKDAYS)

    def test_stock_window_reports_the_date_of_the_input(self):
        definition = copy.deepcopy(committed())
        definition["not_comparable"].append(
            {"id": "synthetic-stock-window", "roles": ["stocks"], "source_words": "synthetic",
             "reading": "synthetic", "first_period": "2041-12-06", "last_period": "2041-12-06",
             "source": {"document": "synthetic-doc", "locator": "synthetic"}})
        expected = {"2041-11-29": None, "2041-12-06": date(2041, 12, 6), "2041-12-13": date(2041, 12, 6),
                    "2041-12-20": None}
        for week, day in expected.items():
            result = run(SYNTHETIC_TABLE, date.fromisoformat(week), definition)
            if day is None:
                self.assertEqual(result["state"], "computed", week)
                continue
            self.assertEqual(result["state"], "withheld", week)
            self.assertEqual(result["problems"], [{"code": "not_comparable", "role": "stocks", "period": day,
                                                   "window": "synthetic-stock-window"}], week)

    def test_problem_order_missing_inputs_before_not_comparable(self):
        definition = copy.deepcopy(committed())
        definition["not_comparable"] = [
            {"id": "synthetic-stock-window", "roles": ["stocks", "imports"], "source_words": "synthetic",
             "reading": "synthetic", "first_period": "2041-12-06", "last_period": "2041-12-06",
             "source": {"document": "synthetic-doc", "locator": "synthetic"}}]
        table = table_copy()
        del table["stocks"]["2041-11-29"]
        del table["exports"]["2041-12-06"]
        table["production"]["2041-12-06"] = None
        result = run(table, WEEK, definition)
        self.assertEqual([(p["code"], p["role"], p["period"], p["window"]) for p in result["problems"]],
                         [("not_held", "stocks", date(2041, 11, 29), None),
                          ("null", "production", WEEK, None),
                          ("not_held", "exports", WEEK, None),
                          ("not_comparable", "stocks", WEEK, "synthetic-stock-window"),
                          ("not_comparable", "imports", WEEK, "synthetic-stock-window")])

    def test_engine_text_is_commodity_neutral(self):
        path = Path(__file__).resolve().parent.parent / "second_order" / "balance_engine.py"
        text = path.read_text(encoding="utf-8")
        definition = committed()
        names = {definition["stock"]["role"], definition["stock"]["series"]}
        for entry in definition["terms"] + definition["context"]:
            names.update((entry["role"], entry["series"]))
        names.update((definition["units"]["stock"], definition["units"]["flow"]))
        names.update(entry["unit"] for entry in definition["context"])
        names.update(("eia", "distillate", "petroleum", "barrel", "barrels", "fuel"))
        for name in names:
            self.assertIsNone(re.search(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])", text, re.I), name)

    def test_engine_imports_only_the_standard_library(self):
        path = Path(__file__).resolve().parent.parent / "second_order" / "balance_engine.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        modules = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0, "relative import")
                modules.append(node.module)
        self.assertTrue(modules)
        for module in modules:
            self.assertIn(module.split(".")[0], sys.stdlib_module_names, module)


if __name__ == "__main__":
    unittest.main()
