"""Behavioral tests of vintage selection; every value is synthetic."""

import ast
import copy
import re
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from second_order.balance_definition import load_definition
from second_order.balance_engine import period_balance
from second_order.balance_vintages import SELECTION_VERSION, select
from tests.balance_fakes import SYNTHETIC_TABLE, WIDGET_TABLE, widget_definition

WEEK = date(2041, 12, 6)
T0 = datetime(2041, 12, 8, 12, 0, tzinfo=timezone.utc)


def committed() -> dict:
    return load_definition("us-distillate-weekly")[0]


def vintage(vid, table=None, hours=0, release=None, mixed=None) -> dict:
    table = copy.deepcopy(SYNTHETIC_TABLE if table is None else table)
    return {"id": vid, "retrieved_at": T0 + timedelta(hours=hours), "release_date": release, "table": table,
            "sources": {role: f"{vid}-{role}" for role in table}, "mixed": mixed}


def only(table: dict, roles) -> dict:
    return {role: dict(values) for role, values in table.items() if role in roles}


class VintageSelectionTests(unittest.TestCase):
    def test_single_vintage_selected(self):
        definition = committed()
        reply = select(definition, [vintage("a", release=date(2041, 12, 7))], WEEK)
        self.assertEqual(set(reply), {"selection_version", "period", "state", "first_held", "later", "revisions",
                                      "problems"})
        self.assertEqual(reply["selection_version"], SELECTION_VERSION)
        self.assertEqual(reply["period"], WEEK)
        self.assertEqual(reply["state"], "selected")
        self.assertEqual(reply["first_held"]["vintage"], "a")
        self.assertEqual(reply["first_held"]["retrieved_at"], T0)
        self.assertEqual(reply["first_held"]["release_date"], date(2041, 12, 7))
        self.assertEqual(reply["first_held"]["balance"], period_balance(definition, SYNTHETIC_TABLE, WEEK))
        self.assertEqual(reply["later"]["vintage"], "a")
        self.assertEqual(reply["revisions"], [])
        self.assertEqual(reply["problems"], [])

    def test_first_held_and_later(self):
        changed = copy.deepcopy(SYNTHETIC_TABLE)
        changed["supplied"]["2041-12-06"] = "4260"
        inputs = [vintage("new", changed, hours=24), vintage("old", hours=0)]
        before = copy.deepcopy(inputs)
        reply = select(committed(), inputs, WEEK)
        self.assertEqual(inputs, before)
        self.assertEqual(reply["first_held"]["vintage"], "old")
        self.assertEqual(reply["later"]["vintage"], "new")
        self.assertEqual(set(reply["first_held"]), {"vintage", "retrieved_at", "release_date", "sources", "balance"})
        self.assertEqual(reply["first_held"]["sources"], {role: f"old-{role}" for role in SYNTHETIC_TABLE})
        self.assertEqual(reply["later"]["sources"], {role: f"new-{role}" for role in SYNTHETIC_TABLE})
        self.assertEqual(reply["revisions"], [{"role": "supplied", "week": WEEK, "first": "4256", "later": "4260"}])
        self.assertNotEqual(reply["first_held"]["balance"]["closure_residual"],
                            reply["later"]["balance"]["closure_residual"])

    def test_revision_compares_values(self):
        same = copy.deepcopy(SYNTHETIC_TABLE)
        same["supplied"]["2041-12-06"] = "4256.0"
        reply = select(committed(), [vintage("a"), vintage("b", same, hours=1)], WEEK)
        self.assertEqual(reply["revisions"], [])
        same["stocks"]["2041-11-29"] = "118413"
        reply = select(committed(), [vintage("a"), vintage("b", same, hours=1)], WEEK)
        self.assertEqual(reply["revisions"], [{"role": "stocks", "week": date(2041, 11, 29),
                                               "first": "118412", "later": "118413"}])

    def test_revision_with_a_null(self):
        nulled = copy.deepcopy(SYNTHETIC_TABLE)
        nulled["imports"]["2041-12-06"] = None
        reply = select(committed(), [vintage("a"), vintage("b", nulled, hours=1)], WEEK)
        self.assertEqual(reply["revisions"], [{"role": "imports", "week": WEEK, "first": "104", "later": None}])

    def test_equal_retrieval_times_break_by_id(self):
        changed = copy.deepcopy(SYNTHETIC_TABLE)
        changed["production"]["2041-12-06"] = "4800"
        reply = select(committed(), [vintage("b", changed), vintage("a")], WEEK)
        self.assertEqual(reply["first_held"]["vintage"], "a")
        self.assertEqual(reply["later"]["vintage"], "b")
        self.assertEqual(len(reply["revisions"]), 1)

    def test_naive_retrieval_time_is_refused(self):
        naive = vintage("naive")
        naive["retrieved_at"] = datetime(2041, 12, 8, 12, 0)
        with self.assertRaisesRegex(ValueError, "naive: expected a timezone-aware retrieval time"):
            select(committed(), [naive], WEEK)

    def test_mixed_vintage_excluded_and_named(self):
        mixed = vintage("m", hours=-5, mixed={"stocks": "2041-12-06", "supplied": "2041-12-13"})
        reply = select(committed(), [mixed, vintage("a", hours=1)], WEEK)
        self.assertEqual(reply["state"], "selected")
        self.assertEqual(reply["first_held"]["vintage"], "a")
        alone = select(committed(), [mixed], WEEK)
        self.assertEqual(alone["state"], "withheld")
        self.assertIsNone(alone["first_held"])
        self.assertIsNone(alone["later"])
        self.assertEqual(alone["revisions"], [])
        self.assertEqual(alone["problems"], [{"code": "mixed_vintage", "vintage": "m",
                                              "latest_weeks": {"stocks": "2041-12-06",
                                                               "supplied": "2041-12-13"}}])

    def test_partials_of_different_release_dates_refused(self):
        one = vintage("p1", only(SYNTHETIC_TABLE, ("stocks", "production")), release=date(2041, 12, 9))
        two = vintage("p2", only(SYNTHETIC_TABLE, ("imports", "exports", "supplied")), release=date(2041, 12, 2))
        three = vintage("p3", only(SYNTHETIC_TABLE, ("supplied",)))
        reply = select(committed(), [one, two, three], WEEK)
        self.assertEqual(reply["state"], "withheld")
        self.assertEqual(reply["problems"], [{
            "code": "mixed_vintage",
            "vintages": [{"vintage": "p1", "release_date": date(2041, 12, 9), "roles": ["stocks", "production"]},
                         {"vintage": "p2", "release_date": date(2041, 12, 2),
                          "roles": ["imports", "exports", "supplied"]},
                         {"vintage": "p3", "release_date": None, "roles": ["supplied"]}],
            "release_dates": [date(2041, 12, 2), date(2041, 12, 9)]}])

    def test_not_held_roles_named(self):
        partial = only(SYNTHETIC_TABLE, ("stocks", "production", "supplied"))
        reply = select(committed(), [vintage("p", partial)], WEEK)
        self.assertEqual(reply["state"], "withheld")
        self.assertEqual(reply["problems"], [{"code": "not_held", "role": "imports"},
                                             {"code": "not_held", "role": "exports"}])
        reply = select(committed(), [], WEEK)
        self.assertEqual([p["role"] for p in reply["problems"]],
                         ["stocks", "production", "imports", "exports", "supplied"])

    def test_previous_stock_week_is_needed(self):
        short = copy.deepcopy(SYNTHETIC_TABLE)
        del short["stocks"]["2041-11-29"]
        reply = select(committed(), [vintage("a", short)], WEEK)
        self.assertEqual(reply["state"], "withheld")
        self.assertEqual(reply["problems"], [{"code": "not_held", "role": "stocks"}])

    def test_null_inside_a_selected_vintage(self):
        nulled = copy.deepcopy(SYNTHETIC_TABLE)
        nulled["exports"]["2041-12-06"] = None
        reply = select(committed(), [vintage("a", nulled)], WEEK)
        self.assertEqual(reply["state"], "selected")
        self.assertEqual(reply["problems"], [])
        balance = reply["first_held"]["balance"]
        self.assertEqual(balance["state"], "withheld")
        self.assertEqual([p["code"] for p in balance["problems"]], ["null"])

    def test_widget_vintages(self):
        definition = widget_definition()
        period = date(2041, 12, 10)
        later = copy.deepcopy(WIDGET_TABLE)
        later["output"]["2041-12-10"] = "12.5"
        reply = select(definition, [vintage("w2", later, hours=3), vintage("w1", WIDGET_TABLE)], period)
        self.assertEqual(reply["state"], "selected")
        self.assertEqual(reply["first_held"]["vintage"], "w1")
        self.assertEqual(reply["later"]["vintage"], "w2")
        self.assertEqual(reply["revisions"], [{"role": "output", "week": period, "first": "12.0", "later": "12.5"}])
        self.assertEqual(reply["first_held"]["balance"]["previous"], date(2041, 11, 30))

    def test_module_text_is_neutral(self):
        path = Path(__file__).resolve().parent.parent / "second_order" / "balance_vintages.py"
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
        tree = ast.parse(text)
        relative = []
        modules = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.level == 0:
                    modules.append(node.module)
                else:
                    self.assertEqual(node.level, 1)
                    relative.append((node.module, [alias.name for alias in node.names]))
        self.assertEqual(len(relative), 1)
        module, imported = relative[0]
        self.assertTrue(module == "balance_engine" or (module is None and imported == ["balance_engine"]), relative)
        self.assertTrue(modules)
        for name in modules:
            self.assertIn(name.split(".")[0], sys.stdlib_module_names, name)


if __name__ == "__main__":
    unittest.main()
