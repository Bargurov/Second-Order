"""Read rules for link cards: the state a field's kind gives it, on the committed Hormuz cards and SYNTHETIC edits."""
import unittest

from second_order.mechanism_graph import GraphRefused
from second_order.mechanism_rules import provenance, record
from tests.mechanism_graph_fakes import card, index_doc, sources_of


def rec(doc, pointer, kind="link_card"):
    return record(sources_of(doc, kind), "c", pointer)


class LinkCardRules(unittest.TestCase):
    def test_a_step_with_located_evidence_is_supported(self):
        r = rec(card(), "/path/0")
        self.assertEqual((r["kind"], r["state"]), ("step", "supported"))
        self.assertTrue(r["evidence"])

    def test_a_step_with_no_evidence_is_missing(self):
        r = rec(card("hormuz-helium"), "/path/2")
        self.assertEqual(r["state"], "missing")
        self.assertEqual(r["gaps"][0]["kind"], "missing")

    def test_reasoning_and_flips_are_hypotheses(self):
        self.assertEqual(rec(card(), "/conditional_reasoning/0")["state"], "hypothesis")
        flip = rec(card(), "/exposures/0/flip_condition")
        self.assertEqual((flip["kind"], flip["state"]), ("flip", "hypothesis"))

    def test_an_open_question_is_missing_and_names_itself(self):
        r = rec(card(), "/open_questions/1")
        self.assertEqual((r["kind"], r["state"]), ("question", "missing"))
        self.assertEqual(r["questions"][0]["id"], "hormuz-nitrogen-question-gulf-loading")
        self.assertEqual(r["gaps"][0]["kind"], "missing")

    def test_an_affected_exposure_needs_located_evidence(self):
        doc = card()
        self.assertEqual(rec(doc, "/exposures/2")["state"], "hypothesis")  # may_be_affected
        doc["exposures"][2]["effect_state"] = "affected"
        self.assertEqual(rec(doc, "/exposures/2")["state"], "supported")
        doc["figures"][3]["source"]["locator"] = ""
        self.assertEqual(rec(doc, "/exposures/2")["state"], "hypothesis")

    def test_a_computed_figure_counts_only_with_located_inputs(self):
        doc = card("hormuz-helium")
        doc["path"][1]["evidence"] = ["hormuz-helium-qatar-share-2025"]
        r = rec(doc, "/path/1")
        self.assertEqual(r["state"], "supported")
        self.assertIn("computed", r["qualifiers"])
        self.assertTrue(r["evidence"][0]["inputs_located"])
        for f in doc["figures"]:
            if f["id"] == "hormuz-helium-qatar-production-2025":
                f["source"]["locator"] = None
        r = rec(doc, "/path/1")
        self.assertEqual(r["state"], "missing")
        self.assertFalse(r["evidence"][0]["inputs_located"])

    def test_structure_facts(self):
        doc = card()
        self.assertEqual(rec(doc, "/exposures/0")["structure"], {"to_name": doc["exposures"][0]["name"]})
        self.assertEqual(rec(doc, "/exposures/1/flip_condition")["structure"], {"to_name": doc["exposures"][1]["name"]})
        self.assertEqual(rec(index_doc(), "/anchor/title", "link_card_index")["structure"], {"anchor": True})
        self.assertNotIn("structure", rec(doc, "/path/0"))
        self.assertNotIn("structure", rec(doc, "/conditional_reasoning/0"))
        self.assertNotIn("structure", rec(doc, "/open_questions/0"))

    def test_figure_wholes(self):
        doc = card()
        share = rec(doc, "/figures/1")["evidence"][0]
        self.assertEqual(share["whole"], doc["figures"][1]["denominator"]["label"])
        level = doc["figures"][0]
        item = rec(doc, "/figures/0")["evidence"][0]
        self.assertEqual(item["whole"], f"{level['label']} {level['scope']}")
        self.assertEqual(item["period"], level["period"])

    def test_bind_text_is_the_reason_only(self):
        doc = card()
        e = doc["exposures"][0]
        r = rec(doc, "/exposures/0")
        self.assertEqual(r["bind_text"], e["reason"])
        self.assertNotIn(e["name"], r["bind_text"])
        self.assertEqual(rec(doc, "/exposures/0/flip_condition")["bind_text"], e["flip_condition"])
        self.assertNotIn("bind_text", rec(doc, "/path/0"))

    def test_a_pointer_with_no_rule_is_refused(self):
        with self.assertRaises(GraphRefused):
            rec(card(), "/claim")
        with self.assertRaises(GraphRefused):
            rec(index_doc(), "/anchor/id", "link_card_index")

    def test_a_figure_observation_needs_a_located_source(self):
        doc = card()
        self.assertEqual(rec(doc, "/figures/0")["state"], "supported")
        doc["figures"][0]["source"]["locator"] = None
        r = rec(doc, "/figures/0")
        self.assertEqual(r["state"], "missing")
        self.assertEqual(r["gaps"][0]["kind"], "missing")
        helium = card("hormuz-helium")
        self.assertEqual(rec(helium, "/figures/2")["state"], "computed")
        helium["figures"][0]["source"]["locator"] = None  # an input loses its locator
        self.assertEqual(rec(helium, "/figures/2")["state"], "missing")

    def test_a_calculated_figure_with_located_inputs_is_computed(self):
        helium = card("hormuz-helium")
        helium["figures"][2]["source"] = {"locator": "x"}
        for f in helium["figures"][:2]:
            f["source"]["locator"] = "x"
        self.assertEqual(rec(helium, "/figures/2")["state"], "computed")

    def test_every_record_carries_search(self):
        doc = card()
        for pointer in ("/path/0", "/conditional_reasoning/0", "/exposures/0", "/exposures/0/flip_condition",
                        "/transmission_refs/0", "/figures/0", "/open_questions/0"):
            r = rec(doc, pointer)
            self.assertTrue(r["search"], pointer)
        self.assertEqual(rec(doc, "/path/0")["search"], rec(doc, "/path/0")["text"])
        e = doc["exposures"][0]
        self.assertEqual(rec(doc, "/exposures/0")["search"], f"{e['name']} {e['direction']}: {e['reason']}")
        self.assertTrue(rec(index_doc(), "/anchor/title", "link_card_index")["search"])

    def test_a_level_figure_without_scope_has_a_bare_label_whole(self):
        doc = card()
        doc["figures"][0]["scope"] = None
        self.assertEqual(rec(doc, "/figures/0")["evidence"][0]["whole"], doc["figures"][0]["label"])

    def test_provenance_names_no_owner_decision(self):
        p = provenance(sources_of(card())["c"])
        self.assertEqual(p["kind"], "link_card")
        self.assertNotIn("13 Dec", p["review_text"])

    def test_the_transmission_review_text_is_read_live(self):  # final review M1
        def text(review):
            doc = {"author": "SYNTHETIC", "prepared_on": "2026-12-01", "items": []}
            if review is not None:
                doc["review"] = review
            return provenance(sources_of(doc, "fuels_transmission")["c"])
        unreviewed = text({"state": "unreviewed", "reviewed_on": None})
        self.assertEqual((unreviewed["review"], unreviewed["review_text"]),
                         ("unreviewed", "AI-drafted general channels; marked unreviewed in the file."))
        reviewed = text({"state": "reviewed", "reviewed_on": "2026-12-01"})
        self.assertEqual((reviewed["review"], reviewed["review_text"]),
                         ("reviewed", "AI-drafted general channels; marked reviewed in the file, on 2026-12-01."))
        for review in (None, "reviewed", {"reviewed_on": "2026-12-01"}):
            with self.subTest(review=review):
                self.assertEqual(text(review)["review_text"],
                                 "AI-drafted general channels; the file records no review state.")

    def test_unlocated_evidence_is_not_called_no_evidence(self):  # final review M5
        doc = card()
        self.assertEqual(rec(card("hormuz-helium"), "/path/2")["gaps"][0]["text"],
                         "The card cites no evidence for this step.")
        for passage in doc["passages"]:
            passage["source"]["locator"] = None
        r = rec(doc, "/path/0")
        self.assertEqual((r["state"], [g["text"] for g in r["gaps"]]),
                         ("missing", ["The card cites evidence that is not located at a place in its source."]))


if __name__ == "__main__":
    unittest.main()
