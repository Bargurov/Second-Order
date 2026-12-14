"""The direction-binding rules that need no committed graph content: SYNTHETIC records only.

The rest of the binding tests run on the committed Hormuz projection and registry, which the public export leaves out,
so they live in tests/test_mechanism_bindings_private.py and tests/test_mechanism_condition_cases_private.py (private;
not in the public repository). Each test here is moved from there byte for byte; GuardsAreLoadBearing there still runs
the two listed in its GUARDS rows. This module imports no private module and reads no private file."""
import unittest

from second_order import mechanism_bindings as mb
from second_order.mechanism_graph import GraphRefused


def lone_start(text):
    """The level of a SYNTHETIC hypothesis exposure whose start is quoted alone ("supply tightens")."""
    rec = {"state": "hypothesis", "pointer": "/exposures/0", "source": "SYNTHETIC", "text": text,
           "structure": {"to_name": "SYNTHETIC party"}}
    ctx = {"nodes": {"a": {"type": "market", "label": "SYNTHETIC market", "words": ["supply tightens"]},
                     "b": {"type": "sector", "label": "SYNTHETIC party", "words": ["SYNTHETIC party"]}},
           "edges": [], "references": []}
    return mb.direction({"id": "lone", "from": "a", "to": "b", "bind": {"from": "supply tightens"}}, rec, ctx)


class DirectionIsBound(unittest.TestCase):
    """The SYNTHETIC negation case; the rest of DirectionIsBound runs on the committed projection."""

    def test_a_negated_statement_is_refused(self):
        rec = {"state": "supported", "pointer": "/path/0", "source": "fert", "structure": None,
               "text": "Natural gas never serves as the feedstock for most ammonia."}
        ctx = {"nodes": {"gas": {"type": "commodity", "label": "Natural gas", "words": ["Natural gas"]},
                         "ammonia": {"type": "production_stage", "label": "Ammonia", "words": ["ammonia"]}},
               "edges": [], "references": []}
        spec = {"id": "neg", "from": "gas", "to": "ammonia",
                "bind": {"from": "Natural gas", "rel": "serves as the feedstock for", "to": "ammonia"}}
        with self.assertRaisesRegex(GraphRefused, "negated"):
            mb.direction(spec, rec, ctx)
        rec["text"] = "If ships cannot pass the strait, that helium does not reach its buyers."
        ctx["nodes"] = {"s": {"type": "region", "label": "Strait", "words": ["the strait"]},
                        "m": {"type": "market", "label": "Helium market", "words": ["reach its buyers"]}}
        spec = {"id": "neg2", "from": "s", "to": "m", "bind": {"from": "the strait", "to": "reach its buyers"}}
        rec["state"] = "hypothesis"
        with self.assertRaisesRegex(GraphRefused, "negated"):
            mb.direction(spec, rec, ctx)


class AdversaryFindings(unittest.TestCase):
    """The SYNTHETIC cross-clause attack; the rest of AdversaryFindings runs on the committed projection."""

    def test_quotes_cannot_join_two_clauses(self):
        rec = {"state": "hypothesis", "pointer": "/links/4", "source": "SYNTHETIC",
               "text": "Sustained wide cracks can lift refinery runs and product supply; narrow cracks can lead "
                       "refiners to cut runs and weaker plants to close."}
        ctx = {"nodes": {"crack": {"type": "variable", "label": "SYNTHETIC crack", "words": ["crack"]},
                         "runs": {"type": "production_stage", "label": "SYNTHETIC runs",
                                  "words": ["refinery runs and product supply"]},
                         "refiners": {"type": "sector", "label": "SYNTHETIC refiners", "words": ["refiners"]}},
               "edges": [], "references": []}
        joined = {"id": "cross", "from": "crack", "to": "refiners",
                  "bind": {"from": "Sustained wide cracks", "rel": "can lift", "to": "refiners to cut runs"}}
        with self.assertRaisesRegex(GraphRefused, "edge cross: .*not in one clause"):
            mb.direction(joined, rec, ctx)
        one = {"id": "one", "from": "crack", "to": "runs",
               "bind": {"from": "Sustained wide cracks", "rel": "can lift", "to": "refinery runs and product supply"}}
        self.assertEqual(mb.direction(one, rec, ctx)["level"], "source")


class ReviewFindings(unittest.TestCase):
    """The SYNTHETIC lone-start rule; the rest of ReviewFindings runs on the committed projection."""

    def test_a_lone_start_binds_only_inside_an_if_or_when_condition(self):
        bound = ["If supply tightens, prices rise.", "Users buy it, so if supply tightens, prices rise.",
                 "Users buy it; if supply tightens, prices rise.", "Users buy it. If supply tightens, prices rise.",
                 "Users buy it, if supply tightens, prices rise."]
        unbound = ["Users buy it if supply tightens, and prices rise.",
                   "Users buy it, when supply tightens, prices rise.",  # a temporal ", when" opens none (fix round 1)
                   "Users buy it; supply tightens, so prices rise.",
                   "Users buy it, so if prices rise, supply tightens.", "Users buy it; if supply tightens",
                   "Users buy it; if prices rise; supply tightens, and more.",
                   "Users buy it, so if supply tightens, supply tightens again."]  # every occurrence counts
        for text in bound:
            with self.subTest(text=text):
                self.assertEqual(lone_start(text)["level"], "source")
        for text in unbound:
            with self.subTest(text=text):
                line = lone_start(text)
                self.assertEqual(line["level"], "partial")
                self.assertIn("'supply tightens' is not inside an If or When condition", line["how"])


class NewRules(unittest.TestCase):
    """Quote folding and the relation lexicon, on SYNTHETIC records."""

    def test_curly_quotes_and_nbsp_match(self):
        rec = {"state": "supported", "pointer": "/path/0", "source": "SYNTHETIC",
               "text": "Natural gas serves as the feedstock for the world’s ammonia."}
        ctx = {"nodes": {"gas": {"type": "commodity", "label": "SYNTHETIC gas", "words": ["Natural gas"]},
                         "ammonia": {"type": "production_stage", "label": "SYNTHETIC ammonia",
                                     "words": ["world’s ammonia"]}},
               "edges": [], "references": []}
        spec = {"id": "curly", "from": "gas", "to": "ammonia",
                "bind": {"from": "Natural gas", "rel": "serves as the feedstock for", "to": "the world's ammonia"}}
        self.assertEqual(mb.direction(spec, rec, ctx)["level"], "source")
        self.assertTrue(mb.contains("the world’s ammonia", "THE WORLD'S  AMMONIA"))
        self.assertEqual(mb.norm("a ‘b’ “c”"), "a 'b' \"c\"")

    def test_lexicon_is_exactly_the_spec_s(self):
        self.assertEqual([(phrase, order) for phrase, order, _ in mb.RELATIONS], [
            ("serves as the feedstock for", "FRT"),
            ("is used to make", "FRT"),
            ("is the largest part of", "FRT"),
            ("(can )?pass(es)? through", "FRT"),
            ("(also )?holds? back", "FRT"),
            ("can lift", "FRT"),
            ("tend to support", "FRT"),
            ("as a by-product of", "TRF"),
            ("tend to find support in", "TRF"),
        ])


class TemporalWhen(unittest.TestCase):
    """A bare ", when" opens no condition for a lone start (fix round 1), on a SYNTHETIC record."""

    def test_a_comma_when_binds_no_lone_start(self):
        self.assertEqual(lone_start("Users buy it, when supply tightens, prices rise.")["level"], "partial")


if __name__ == "__main__":
    unittest.main()
