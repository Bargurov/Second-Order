"""Behavioral tests of the share rule; every value is synthetic."""

import ast
import re
import sys
import unittest
from fractions import Fraction as F
from pathlib import Path

from second_order.balance_definition import load_definition
from second_order.balance_season import MIN_YEARS, MOSTLY, SEASON_VERSION, SHARE_WORDS, shares

B = F(15)
REFUSED = ("probability", "probable", "likely", "likelihood", "chance", "odds", "confidence", "confident", "certain",
           "explains", "accounts for the cause", "because", "driven by", "due to", "cause", "driver")


def run(d, r=0, bound=B):
    return shares({k: F(v) for k, v in d.items()}, F(r), F(bound))


class ShareRuleTests(unittest.TestCase):
    def assertWithheld(self, result, code, direction=None):
        self.assertEqual(result["state"], "withheld")
        self.assertEqual(result["withheld"], {"code": code, "words": SHARE_WORDS[code]})
        self.assertEqual(result["direction"], direction)
        self.assertIsNone(result["same_direction_sum"])
        self.assertIsNone(result["label"])
        for term in result["terms"].values():
            self.assertEqual(term, {"share_of_difference": None, "standing": None})

    def test_constants(self):
        self.assertEqual(SEASON_VERSION, "balance-season-0.1")
        self.assertEqual(MIN_YEARS, 4)
        self.assertEqual(MOSTLY, F(2, 3))
        self.assertEqual(set(SHARE_WORDS), {"equals_norm", "within_rounding", "rounding_only", "no_term_in_direction",
                                            "does_not_close"})
        self.assertEqual(SHARE_WORDS["does_not_close"], "a week of the comparison does not close within rounding")

    def test_zero_difference_equals_its_norm(self):
        self.assertWithheld(run({"p": 0, "x": 0}), "equals_norm")
        self.assertWithheld(run({"p": 50, "x": -50}), "equals_norm")

    def test_within_rounding_at_the_limit_both_signs(self):
        self.assertWithheld(run({"p": 30}), "within_rounding")
        self.assertWithheld(run({"x": -30}), "within_rounding")

    def test_within_rounding_with_moving_terms(self):
        result = run({"p": 20, "x": -5})
        self.assertEqual(result["difference"], 15)
        self.assertWithheld(result, "within_rounding")

    def test_just_beyond_the_limit_defined(self):
        result = run({"x": F(-61, 2)})
        self.assertEqual((result["state"], result["direction"]), ("defined", "below"))
        self.assertEqual(result["terms"]["x"]["share_of_difference"], 1)
        self.assertEqual(result["label"], {"kind": "mostly", "role": "x"})
        result = run({"p": F(301, 10)})
        self.assertEqual((result["state"], result["direction"]), ("defined", "above"))
        self.assertEqual(result["label"], {"kind": "mostly", "role": "p"})

    def test_rounding_only(self):
        self.assertWithheld(run({"p": 0, "x": 0}, 12), "rounding_only")
        self.assertWithheld(run({"p": 0, "x": 0}, -30), "rounding_only")

    def test_rounding_beyond_the_limit_has_no_term(self):
        self.assertWithheld(run({"p": 0, "x": 0}, 31), "no_term_in_direction", "above")

    def test_no_term_in_the_direction(self):
        result = run({"p": 20}, -60)
        self.assertEqual(result["difference"], -40)
        self.assertWithheld(result, "no_term_in_direction", "below")

    def test_offsetting_and_no_difference(self):
        result = run({"p": 100, "m": 0, "x": -300, "s": -200})
        self.assertEqual(result["difference"], -400)
        self.assertEqual(result["same_direction_sum"], 500)
        terms = result["terms"]
        self.assertEqual(list(terms), ["p", "m", "x", "s"])
        self.assertEqual(terms["x"], {"share_of_difference": F(3, 5), "standing": "share"})
        self.assertEqual(terms["s"], {"share_of_difference": F(2, 5), "standing": "share"})
        self.assertEqual(terms["p"], {"share_of_difference": None, "standing": "offsetting"})
        self.assertEqual(terms["m"], {"share_of_difference": F(0), "standing": "no_difference"})
        self.assertEqual(result["label"], {"kind": "spread", "role": None})

    def test_mostly_at_two_thirds_and_spread_below(self):
        result = run({"x": -200, "s": -100})
        self.assertEqual(result["terms"]["x"]["share_of_difference"], F(2, 3))
        self.assertEqual(result["label"], {"kind": "mostly", "role": "x"})
        result = run({"x": -199, "s": -101})
        self.assertEqual(result["label"], {"kind": "spread", "role": None})

    def test_build_direction(self):
        result = run({"p": 400, "s": 100})
        self.assertEqual(result["direction"], "above")
        self.assertEqual(result["label"], {"kind": "mostly", "role": "p"})
        self.assertEqual(result["terms"]["p"]["share_of_difference"], F(4, 5))

    def test_closure_deviation_never_holds_a_share(self):
        result = run({"x": -40}, -10)
        self.assertEqual(result["difference"], -50)
        self.assertEqual(result["terms"]["x"]["share_of_difference"], 1)
        self.assertEqual(result["same_direction_sum"], 40)
        self.assertEqual(list(result["terms"]), ["x"])

    def test_example_shares(self):
        d = dict(zip("abcd", (F(-2163, 5), F(-1778, 5), F(-8281, 5), F(-7126, 5))))
        result = shares(d, F(12, 5), B)
        values = [result["terms"][k]["share_of_difference"] for k in "abcd"]
        self.assertEqual(values, [F(309, 2764), F(127, 1382), F(1183, 2764), F(509, 1382)])
        self.assertEqual(sum(values), 1)
        self.assertEqual([float(round(v * 100, 1)) for v in values], [11.2, 9.2, 42.8, 36.8])
        self.assertEqual(result["same_direction_sum"], F(19348, 5))
        self.assertEqual(result["label"], {"kind": "spread", "role": None})

    def test_week_that_does_not_close_withholds_every_share(self):
        d = {"x": F(-400), "p": F(0)}
        result = shares(d, F(0), B, closes=False)
        self.assertWithheld(result, "does_not_close")
        self.assertEqual(result["difference"], -400)
        self.assertEqual(list(result["terms"]), ["x", "p"])
        self.assertWithheld(shares({"p": F(0)}, F(0), B, closes=False), "does_not_close")
        self.assertWithheld(shares({"p": F(0)}, F(12), B, closes=False), "does_not_close")
        normal = shares(d, F(0), B, closes=True)
        self.assertEqual(normal, shares(d, F(0), B))
        self.assertEqual((normal["state"], normal["direction"]), ("defined", "below"))
        self.assertEqual(normal["terms"]["x"], {"share_of_difference": 1, "standing": "share"})
        for bad in (0, 1, None, "False"):
            with self.subTest(closes=bad):
                with self.assertRaises(ValueError):
                    shares(d, F(0), B, closes=bad)

    def test_widget_bound(self):
        bound = F(23, 20)
        self.assertWithheld(run({"output": F(23, 10)}, 0, bound), "within_rounding")
        self.assertEqual(run({"output": F(12, 5)}, 0, bound)["state"], "defined")

    def test_words_are_arithmetic(self):
        for words in SHARE_WORDS.values():
            for refused in REFUSED:
                self.assertNotIn(refused, words.lower())

    def test_non_fractions_refused(self):
        for bad in (1.5, 3, True):
            with self.assertRaises(ValueError):
                shares({"p": bad}, F(0), B)
            with self.assertRaises(ValueError):
                shares({"p": F(1)}, bad, B)
            with self.assertRaises(ValueError):
                shares({"p": F(1)}, F(0), bad)

    def test_module_text_is_neutral(self):
        path = Path(__file__).resolve().parent.parent / "second_order" / "balance_season.py"
        text = path.read_text(encoding="utf-8")
        definition = load_definition("us-distillate-weekly")[0]
        names = {definition["stock"]["role"], definition["stock"]["series"]}
        for entry in definition["terms"] + definition["context"]:
            names.update((entry["role"], entry["series"]))
        names.update((definition["units"]["stock"], definition["units"]["flow"]))
        names.update(entry["unit"] for entry in definition["context"])
        names.update(("eia", "distillate", "petroleum", "barrel", "barrels", "fuel", "friday"))
        for name in names:
            self.assertIsNone(re.search(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])", text, re.I), name)
        relative = []
        modules = []
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Import):
                modules.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.level == 0:
                    modules.append(node.module)
                else:
                    self.assertEqual(node.level, 1)
                    relative.append((node.module, [alias.name for alias in node.names]))
        self.assertLessEqual(len(relative), 1)
        for module, imported in relative:
            self.assertTrue(module == "balance_engine" or (module is None and imported == ["balance_engine"]), relative)
        self.assertTrue(modules)
        for name in modules:
            self.assertIn(name.split(".")[0], sys.stdlib_module_names, name)


if __name__ == "__main__":
    unittest.main()
