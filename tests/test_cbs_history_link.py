"""Exact base linking and the reproduction of CBS's printed changes. SYNTHETIC worlds only (months 2031-2059)."""
import tempfile
import unittest
from fractions import Fraction

from second_order import cbs_history_link as L
from second_order import cbs_history_rules as R
from tests.cbs_history_fakes import rules_world

CODE = 120010
LINKS = [{"base_label": "Average 2032", "coeff": "1.050"}, {"base_label": "Average 2030", "coeff": "1.100"}]
NEWEST = "Average 2034"


def world(links=LINKS, newest=NEWEST):
    with tempfile.TemporaryDirectory() as tmp:
        rules = R.load_rules(rules_world(tmp))
    return rules, L.factors(rules, CODE, links, newest)


def rows_of(rules, spec):
    """spec: (period, label, value, percent, percent_year) -> rows with base_id derived as the view derives it."""
    out = {}
    for period, label, value, percent, percent_year in spec:
        identity = R.base_identity(rules, CODE, period, label)
        out[period] = {"period": period, "base_id": identity and identity["id"], "value": value,
                       "percent": percent, "percent_year": percent_year}
    return out


class LinkTests(unittest.TestCase):
    def test_factors_per_identity(self):
        _, f = world()
        self.assertEqual(f, {"avg2030": Fraction(1), "avg2030-b": Fraction(100), "avg2032": Fraction("1.100"),
                             "avg2034": Fraction("1.100") * Fraction("1.050")})

    def test_newer_identities_are_absent(self):
        _, f = world(LINKS[1:], "Average 2032")
        self.assertEqual(set(f), {"avg2030", "avg2030-b", "avg2032"})
        self.assertEqual(f["avg2032"], Fraction("1.100"))

    def test_links_must_match_the_labels(self):
        rules, _ = world()
        for links in (LINKS[::-1], LINKS[:1], [], LINKS + LINKS[:1]):
            with self.assertRaises(ValueError):
                L.factors(rules, CODE, links, NEWEST)
        with self.assertRaises(ValueError):
            L.factors(rules, CODE, LINKS, "Average 2099")

    def test_link_direction(self):
        rules, f = world()
        rows = rows_of(rules, [("2034-12", "Average 2032", "104.0", None, None),
                               ("2035-01", "Average 2034", "100.0", "0.9", None)])
        levels, unlinked = L.linked(rows, f)
        self.assertEqual(unlinked, [])
        self.assertEqual(levels["2035-01"], Fraction("115.5"))
        self.assertEqual(levels["2034-12"], Fraction("114.4"))
        self.assertEqual(levels["2035-01"] / levels["2034-12"] - 1, Fraction(1, 104))
        # the links applied the other way round give a different ratio
        _, wrong = world([{"base_label": "Average 2032", "coeff": "1.100"},
                          {"base_label": "Average 2030", "coeff": "1.050"}])
        levels_w, _ = L.linked(rows, wrong)
        self.assertNotEqual(levels_w["2035-01"] / levels_w["2034-12"], Fraction(105, 104))

    def test_scale_segment(self):
        rules, f = world()
        spec = [("2031-12", "Average 2030", "100.0", None, None), ("2032-01", "Average 2030", "1.02", "2.0", None)]
        rows = rows_of(rules, spec)
        self.assertEqual(rows["2032-01"]["base_id"], "avg2030-b")
        levels, _ = L.linked(rows, f)
        self.assertEqual(levels["2032-01"], Fraction(102))
        self.assertTrue(L.reproduction(rows, levels)["verified"])
        no_scale = dict(f, **{"avg2030-b": Fraction(1)})
        levels2, _ = L.linked(rows, no_scale)
        out = L.reproduction(rows, levels2)
        self.assertFalse(out["verified"])
        self.assertEqual(out["mismatches"][0]["period"], "2032-01")

    def test_levels_are_exact(self):
        rules, f = world()
        rows = rows_of(rules, [("2033-01", "Average 2032", "0.1", None, None)])
        levels, _ = L.linked(rows, f)
        self.assertEqual(levels["2033-01"], Fraction(1, 10) * Fraction(11, 10))
        self.assertIsInstance(levels["2033-01"], Fraction)

    def test_unlinked_base(self):
        rules, f = world(LINKS[1:], "Average 2032")
        rows = rows_of(rules, [("2034-12", "Average 2032", "104.0", None, None),
                               ("2035-01", "Average 2034", "100.0", "0.9", None),
                               ("2035-02", "Average 2034", "101.0", "1.0", None)])
        levels, unlinked = L.linked(rows, f)
        self.assertEqual(unlinked, [{"period": "2035-01", "base_id": "avg2034"},
                                    {"period": "2035-02", "base_id": "avg2034"}])
        self.assertEqual(set(levels), {"2034-12"})
        out = L.reproduction(rows, levels)
        self.assertEqual((out["checked"], out["not_reproducible"], out["mismatches"]), (0, [], []))
        self.assertTrue(out["verified"])

    def test_known_label_outside_its_months_is_unlinked(self):
        rules, f = world()
        rows = rows_of(rules, [("2031-06", "Average 2032", "100.0", None, None)])
        self.assertIsNone(rows["2031-06"]["base_id"])
        levels, unlinked = L.linked(rows, f)
        self.assertEqual((levels, unlinked), ({}, [{"period": "2031-06", "base_id": None}]))

    def test_later_links_cancel(self):
        rules, f = world()
        spec = [("2031-05", "Average 2030", "90.0", None, None), ("2032-03", "Average 2030", "1.1", None, None),
                ("2033-04", "Average 2032", "95.0", None, None), ("2034-12", "Average 2032", "104.0", None, None)]
        rows = rows_of(rules, spec)
        base, _ = L.linked(rows, f)
        sevenfold = [dict(LINKS[0], coeff="7.350"), LINKS[1]]  # the link newer than Average 2032's base times 7
        _, f7 = world(sevenfold)
        changed, _ = L.linked(rows, f7)
        for a in base:
            for b in base:
                self.assertEqual(base[a] / base[b], changed[a] / changed[b])


class JudgeTests(unittest.TestCase):
    def test_tie_either_digit(self):
        self.assertEqual(L.judge(Fraction(-1875, 100), "-18.8"), "tie")
        self.assertEqual(L.judge(Fraction(-1875, 100), "-18.7"), "tie")
        self.assertEqual(L.judge(Fraction(1175, 100), "11.7"), "tie")
        self.assertEqual(L.judge(Fraction(1175, 100), "11.8"), "tie")
        self.assertEqual(L.judge(Fraction(1174, 100), "11.8"), "differ")
        self.assertEqual(L.judge(Fraction(1175, 100), "11.9"), "differ")
        self.assertEqual(L.judge(Fraction(1175, 100), "11.6"), "differ")

    def test_equal_and_differ(self):
        self.assertEqual(L.judge(Fraction(1174, 100), "11.7"), "equal")
        self.assertEqual(L.judge(Fraction(1176, 100), "11.8"), "equal")
        self.assertEqual(L.judge(Fraction(-1174, 100), "-11.7"), "equal")
        self.assertEqual(L.judge(Fraction(-1176, 100), "-11.8"), "equal")
        self.assertEqual(L.judge(Fraction(0), "-0.0"), "equal")
        self.assertEqual(L.judge(Fraction(4), "4"), "equal")
        self.assertEqual(L.judge(Fraction(1174, 100), "11.6"), "differ")
        self.assertEqual(L.judge(Fraction(-1175, 100), "-11.8"), "tie")


class ReproductionTests(unittest.TestCase):
    def setUp(self):
        self.rules, self.f = world()

    def run_spec(self, spec, through=None):
        rows = rows_of(self.rules, spec)
        levels, _ = L.linked(rows, self.f)
        return L.reproduction(rows, levels, through)

    def test_reproduction_counts(self):
        out = self.run_spec([("2033-01", "Average 2032", "80.0", None, None),
                             ("2033-02", "Average 2032", "81.0", "1.3", None),    # tie: x = 1.25
                             ("2033-03", "Average 2032", "84.24", "4.0", None),   # equal
                             ("2033-04", "Average 2032", "85.0", "9.9", None)])   # planted mismatch
        self.assertFalse(out["verified"])
        self.assertEqual(out["checked"], 3)
        self.assertEqual([e["period"] for e in out["mismatches"]], ["2033-04"])
        self.assertEqual(out["mismatches"][0]["field"], "percent")
        self.assertEqual(out["mismatches"][0]["printed"], "9.9")
        self.assertEqual(out["mismatches"][0]["link"], {"from": "avg2032", "to": "avg2032"})
        self.assertEqual(out["mismatches"][0]["other"], "2033-03")
        self.assertEqual([e["period"] for e in out["ties"]], ["2033-02"])
        self.assertEqual(out["not_reproducible"], [])

    def test_tie_is_listed_and_counted(self):
        out = self.run_spec([("2033-01", "Average 2032", "80.0", None, None),
                             ("2033-02", "Average 2032", "81.0", "1.3", None),    # x = 1.25 exactly
                             ("2033-03", "Average 2032", "81.0", "0.0", None)])
        self.assertTrue(out["verified"])
        self.assertEqual(out["checked"], 2)
        self.assertEqual([e["period"] for e in out["ties"]], ["2033-02"])
        self.assertEqual(out["ties"][0]["exact"], "5/4")
        self.assertEqual(out["mismatches"], [])

    def test_twelve_month_change_and_link_ends(self):
        out = self.run_spec([("2034-01", "Average 2032", "100.0", None, None),
                             ("2034-12", "Average 2032", "100.0", None, None),
                             ("2035-01", "Average 2034", "104.5", None, "4.5")])
        # 104.5*1.155 = 120.6975 against 100*1.1 = 110: x = 9.725..., not the printed 4.5
        self.assertEqual(out["checked"], 1)
        self.assertEqual(len(out["mismatches"]), 1)
        self.assertEqual(out["mismatches"][0]["field"], "percent_year")
        self.assertEqual(out["mismatches"][0]["link"], {"from": "avg2032", "to": "avg2034"})

    def test_not_reproducible(self):
        out = self.run_spec([("2033-02", "Average 2032", "104.0", "4.0", None),   # 2033-01 not served
                             ("2034-01", "Average 2032", "110.0", None, "5.7")])  # 2033-01 not served
        self.assertEqual(out["checked"], 0)
        self.assertTrue(out["verified"])
        self.assertEqual(out["mismatches"], [])
        self.assertEqual([(e["period"], e["field"], e["other"]) for e in out["not_reproducible"]],
                         [("2033-02", "percent", "2033-01"), ("2034-01", "percent_year", "2033-01")])
        self.assertEqual(out["not_reproducible"][0]["printed"], "4.0")

    def test_through_limits_the_check(self):
        spec = [("2033-01", "Average 2032", "100.0", None, None),
                ("2033-02", "Average 2032", "104.0", "4.0", None),
                ("2033-03", "Average 2032", "106.0", "9.9", None)]
        self.assertFalse(self.run_spec(spec)["verified"])
        out = self.run_spec(spec, through="2033-02")
        self.assertTrue(out["verified"])
        self.assertEqual((out["checked"], out["mismatches"]), (1, []))

    def test_null_changes_are_skipped(self):
        out = self.run_spec([("2033-01", "Average 2032", "100.0", None, None)])
        self.assertEqual((out["checked"], out["verified"]), (0, True))


if __name__ == "__main__":
    unittest.main()
