import json
from pathlib import Path
import tempfile
import unittest

from second_order import cbs_history as h
from second_order.cbs_history_rules import base_identity, load_rules
from tests.cbs_history_fakes import NAME, chain_answer, row, rules_world, window_answer

NOW = "2059-12"


class World(unittest.TestCase):
    def rules(self, **overrides):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(tmp, ignore_errors=True))
        return load_rules(rules_world(tmp, **overrides))

    def window(self, *rows, decade=2030, now=NOW, rules=None, **kw):
        return h.parse_window(window_answer(*rows, **kw), 120010, decade, now, rules or self.rules())

    def refused(self, place, rule, call):
        with self.assertRaises(h.AnswerRefused) as caught:
            call()
        self.assertEqual((caught.exception.place, caught.exception.rule), (place, rule))
        return caught.exception


class TestWindow(World):
    def test_window_ok(self):
        rows, extras = self.window(row(2031, 3, "117.40"), row(2031, 1, "100.0", percent=None, percent_year=None),
                                   row(2031, 2, "101.5"))
        self.assertEqual([r["period"] for r in rows], ["2031-01", "2031-02", "2031-03"])
        self.assertEqual(rows[2], {"period": "2031-03", "base_label": "Average 2030", "value": "117.40",
                                   "percent": "0.3", "percent_year": "2.6"})
        self.assertIsNone(rows[0]["percent"])
        self.assertEqual(extras, {})

    def test_scale_segment_by_month(self):
        rules = self.rules()
        rows, _ = self.window(row(2032, 6, "1.2"), row(2033, 1, "1.3"), rules=rules)
        self.assertEqual(rows[0]["base_label"], "Average 2030")
        self.assertEqual(base_identity(rules, 120010, "2032-06", "Average 2030")["id"], "avg2030-b")
        self.assertEqual(base_identity(rules, 120010, "2033-01", rows[1]["base_label"]), None)
        self.assertEqual(rows[1]["base_label"], "Average 2030")

    def test_new_base_refused(self):
        self.refused("month[0].date[0].currBase.baseDesc", "not in the base timeline",
                     lambda: self.window(row(2031, 2, "1.0", base="Average 2099")))
        self.assertEqual(str(h.AnswerRefused("a", "b")), "a: b")

    def test_null_changes(self):
        self.window(row(2031, 5, "1.0", percent_year=None))
        self.refused("month[0].date[0].percentYear", "not a number",
                     lambda: self.window(row(2032, 5, "1.0", percent_year=None)))
        self.refused("month[0].date[0].percent", "not a number",
                     lambda: self.window(row(2031, 5, "1.0", percent=None)))

    def test_count_excess(self):
        rows = [row(2041, m, "1.0") for m in (1, 2, 3)]
        self.assertEqual(self.window(*rows, decade=2040, total_items=4)[1], {"declared_total": 4, "served": 3})
        self.refused("paging.total_items", "not the number of months",
                     lambda: self.window(*rows, decade=2040, total_items=5))
        self.refused("paging.total_items", "not the number of months",
                     lambda: self.window(row(2031, 1, "1.0"), row(2031, 2, "1.0"), total_items=3))
        self.assertEqual(self.window(*rows, decade=2040, total_items=3)[1], {})

    def test_next_url_refused(self):
        self.refused("paging.next_url", "not null", lambda: self.window(row(2031, 2, "1.0"), next_url="x"))

    def test_month_outside_window_refused(self):
        self.refused("month[0].date[1]", "a month outside the window",
                     lambda: self.window(row(2031, 2, "1.0"), row(2041, 2, "1.0")))

    def test_month_after_retrieval_refused(self):
        self.refused("month[0].date[0]", "a month later than the retrieval",
                     lambda: self.window(row(2031, 7, "1.0"), now="2031-06"))

    def test_month_twice_refused(self):
        self.refused("month[0].date[1]", "a month given twice",
                     lambda: self.window(row(2031, 2, "1.0"), row(2031, 2, "1.1")))

    def test_shape_rules(self):
        self.refused("month[0].name", "not an accepted name",
                     lambda: self.window(row(2031, 2, "1.0"), name="Other"))
        self.refused("month[0].code", "not 120010", lambda: self.window(row(2031, 2, "1.0"), code="140690"))
        self.refused("month[0].date[0].prevBase", "not null",
                     lambda: self.window(row(2031, 2, "1.0", prev_base=[])))
        with self.assertRaises(ValueError):
            h.parse_window(b"nope", 120010, 2030, NOW, self.rules())

    def test_allowed_urls(self):
        self.assertEqual(h.allowed(120010, "window", 2030), h.window_url(120010, 2030))
        self.assertEqual(h.allowed(110045, "chain", None), h.chain_url(110045))
        self.assertIn("startPeriod=01-2030&endPeriod=12-2039&pagesize=1000&page=1", h.window_url(120010, 2030))
        for bad in ((1, "window", 2030), (120010, "window", 2035), (120010, "window", None),
                    (120010, "chain", 2030), (120010, "other", None)):
            with self.assertRaises(ValueError):
                h.allowed(*bad)


class TestChain(World):
    def parse(self, body, rules=None):
        return h.parse_chain(body, 120010, NOW, rules or self.rules())

    def test_chain_ok(self):
        out = self.parse(chain_answer("120010", "2036-01", "Average 2034",
                                      [("Average 2032", "1.250"), ("Average 2030", "225.0")]))
        self.assertEqual(out, [{"period": "2036-01", "base_label": "Average 2034", "links": [
            {"base_label": "Average 2032", "coeff": "1.250"}, {"base_label": "Average 2030", "coeff": "225.0"}]}])

    def test_chain_missing_base(self):
        self.refused("month[0].date[0].prevBase", "not the older bases of the timeline, newest first",
                     lambda: self.parse(chain_answer("120010", "2036-01", "Average 2034", [("Average 2032", "1.250")])))

    def test_chain_wrong_order(self):
        self.refused("month[0].date[0].prevBase", "not the older bases of the timeline, newest first",
                     lambda: self.parse(chain_answer("120010", "2036-01", "Average 2034",
                                                     [("Average 2030", "225.0"), ("Average 2032", "1.250")])))

    def test_chain_bad_coeff(self):
        self.refused("month[0].date[0].prevBase[0].coeff", "not a positive number",
                     lambda: self.parse(chain_answer("120010", "2033-01", "Average 2032",
                                                     [("Average 2030", "0.0")])))

    def test_old_chain_after_growth(self):
        body = chain_answer("120010", "2036-01", "Average 2034",
                            [("Average 2032", "1.250"), ("Average 2030", "225.0")])
        before = self.parse(body)
        grown = self.rules(extra_bases=(("avg2037", "Average 2037", "2038-01", "1"),))
        self.assertEqual(self.parse(body, grown), before)

    def test_renamed_series(self):
        rules = self.rules(extra_names=("Synthetic Price Index - Renamed",))
        rows, _ = h.parse_window(window_answer(row(2031, 2, "1.0"), name="Synthetic Price Index - Renamed"),
                                 120010, 2030, NOW, rules)
        self.assertEqual(len(rows), 1)
        self.refused("month[0].name", "not an accepted name",
                     lambda: h.parse_window(window_answer(row(2031, 2, "1.0"), name="Unlisted"),
                                            120010, 2030, NOW, rules))


if __name__ == "__main__":
    unittest.main()
