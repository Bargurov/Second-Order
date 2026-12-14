"""The general chain's links: each kind's fields and rules (check_links, what loading checks) and the rules against
the content they cite (check_content, what the pin checks and the comparison reads), on SYNTHETIC fuels and metals
chains."""
import copy
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
from second_order import chain_links  # noqa: E402
from second_order.event_chain_schema import ChainRefused  # noqa: E402
import chain_fakes  # noqa: E402

# fuels_links(): 0 event, 1-2 computed, 3 main, 4 offsetting, 5 alternative, 6-7 sector exposures, 8 not held.
# metals_links(): 0 event, 1-2 stated, 3 main, 4 offsetting, 5 thesis element, 6 company, 7-8 not held.


class ChainLinksTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.refs = chain_fakes.refs_for(Path(self.tmp.name))
        self.fuels = chain_fakes.fuels_links()
        self.metals = chain_fakes.metals_links()

    def check(self, links, domain="fuels"):
        """The links as a pin checks them: their own rules (check_links), then against the content (check_content)."""
        return chain_links.check_content(chain_links.check_links(links, "links", domain), "links", self.refs)

    def refused(self, links, place, domain="fuels"):
        with self.assertRaises(ChainRefused) as caught:
            self.check(links, domain)
        self.assertEqual(caught.exception.status, 500)
        self.assertIn(place, caught.exception.message)
        return caught.exception.message

    def test_a_valid_fuels_chain_loads(self):
        self.assertEqual(self.check(self.fuels), self.fuels)

    def test_a_valid_metals_chain_loads(self):
        self.assertEqual(self.check(self.metals, "metals"), self.metals)

    def test_the_first_link_must_be_the_event(self):
        links = self.fuels[1:]
        self.refused(links, "links[0]")
        links = [self.fuels[1], self.fuels[0]] + self.fuels[2:]
        self.refused(links, "links[0]")

    def test_a_typed_digit_in_computed_prose_is_refused(self):
        links = copy.deepcopy(self.fuels)
        links[1]["text"] = "Brent is at 90 {brent}."
        self.refused(links, "links[1].text")

    def test_a_reference_to_a_missing_item_is_refused(self):
        links = copy.deepcopy(self.fuels)
        links[3]["ref"] = "drivers:no_such_driver"
        self.refused(links, "links[3].ref")
        links = copy.deepcopy(self.metals)
        links[3]["ref"] = "metals:no-such-entry"
        self.refused(links, "links[3].ref", "metals")

    def test_a_mechanism_line_that_is_not_a_line_of_its_item_is_refused(self):
        links = copy.deepcopy(self.fuels)
        links[3]["line"] = "Simulated: a line the driver does not hold"
        self.refused(links, "links[3].line")
        links = copy.deepcopy(self.metals)
        links[3]["line"] = "anything"
        self.refused(links, "links[3].line", "metals")

    def test_a_flips_when_line_as_a_mechanism_line_is_refused(self):
        links = copy.deepcopy(self.fuels)
        item = self.refs.item(links[4]["ref"])
        links[4]["line"] = item["flips_when"][0]
        self.refused(links, "links[4].line")

    def test_a_claim_that_is_not_words_of_the_effect_text_is_refused(self):
        links = copy.deepcopy(self.fuels)
        links[7]["claim"]["text"] = "Simulated carriers on fixed rates absorb something else entirely"
        self.refused(links, "links[7].claim")
        links = copy.deepcopy(self.fuels)
        links[7]["claim"]["text"] = "carriers on fixed"  # three words
        self.refused(links, "links[7].claim")
        links = copy.deepcopy(self.fuels)
        links[7]["claim"]["text"] = "imulated carriers on fixed rates"  # starts inside a word
        self.refused(links, "links[7].claim")

    def test_a_condition_that_is_not_a_flips_when_line_is_refused(self):
        links = copy.deepcopy(self.fuels)
        links[6]["conditions"] = ["Simulated: a condition the channel does not hold"]
        self.refused(links, "links[6].conditions")
        links[6]["conditions"] = []
        self.refused(links, "links[6].conditions")

    def test_check_links_reads_no_content(self):
        """Loading checks a link's own form; a line, claim or condition the content does not hold, or a metals entry
        the list does not hold, is the content's rule (check_content), so check_links alone accepts it."""
        links = copy.deepcopy(self.fuels)
        links[3]["line"] = "Simulated: a line the driver does not hold"
        links[7]["claim"]["text"] = "Simulated carriers on fixed rates absorb something else entirely"
        links[6]["conditions"] = ["Simulated: a condition the channel does not hold"]
        self.assertEqual(chain_links.check_links(links, "links", "fuels"), links)
        with self.assertRaises(ChainRefused) as caught:
            chain_links.check_content(links, "links", self.refs)
        self.assertIn("links[3].line", caught.exception.message)
        metals = copy.deepcopy(self.metals)
        metals[3]["ref"] = "metals:no-such-entry"
        self.assertEqual(chain_links.check_links(metals, "links", "metals"), metals)

    def test_the_form_of_a_line_a_claim_and_conditions_is_checked_without_content(self):
        for change, place in ((lambda links: links[3].update(line=None), "links[3].line"),
                              (lambda links: links[3].update(line=""), "links[3].line"),
                              (lambda links: links[6]["claim"].update(text=" " + chain_fakes.CARGO_CLAIM),
                               "links[6].claim"),
                              (lambda links: links[6]["claim"].update(ref="drivers:refining"), "links[6].claim.ref"),
                              (lambda links: links[6].update(conditions=[chain_fakes.FLIPS[0]] * 2),
                               "links[6].conditions"),
                              (lambda links: links[6].update(conditions=[""]), "links[6].conditions")):
            links = copy.deepcopy(self.fuels)
            change(links)
            with self.subTest(place=place), self.assertRaises(ChainRefused) as caught:
                chain_links.check_links(links, "links", "fuels")
            self.assertIn(place, caught.exception.message)

    def test_an_exposure_no_main_mechanism_bears_on_is_refused(self):
        links = copy.deepcopy(self.fuels)
        links[3]["bears_on"] = [links[6]["id"]]
        self.refused(links, "links[7]")

    def test_an_offsetting_mechanism_naming_no_exposure_is_refused(self):
        links = copy.deepcopy(self.fuels)
        links[4]["bears_on"] = []
        self.refused(links, "links[4].bears_on")
        links[4]["bears_on"] = [links[1]["id"]]
        self.refused(links, "links[4].bears_on")
        links = copy.deepcopy(self.fuels)
        links[5]["bears_on"] = [links[6]["id"]]
        self.refused(links, "links[5].bears_on")

    def test_stated_links_without_a_thesis_element_are_refused(self):
        links = [link for link in self.metals if link["kind"] != "exposure" or link["of"] != "thesis_element"]
        links[3]["bears_on"] = [link["id"] for link in links if link["kind"] == "exposure"]
        links[4]["bears_on"] = list(links[3]["bears_on"])
        self.refused(links, "links", "metals")

    def test_a_register_event_without_a_thesis_element_is_refused(self):
        # Its own passage is checked through the copper projection, which reads the thesis element (spec 5.4, 9.2).
        links = [self.metals[0], {**self.metals[3], "bears_on": ["cargo-owners"]}, self.fuels[6]]
        message = self.refused(links, "links", "metals")
        self.assertIn("thesis_element", message)
        links = [self.metals[0], {**self.metals[3], "bears_on": ["mine-supply"]}, self.metals[5]]
        self.assertEqual(self.check(links, "metals"), links)

    def test_a_claim_word_in_assistant_text_is_refused(self):
        links = copy.deepcopy(self.fuels)
        links[0]["label"] = "The entry proves the margin story"
        self.refused(links, "links[0].label")
        links = copy.deepcopy(self.fuels)
        links[6]["name"] = "Refiners, who earn 5 more"
        self.refused(links, "links[6].name")

    def test_a_not_held_line_without_its_opening_is_refused(self):
        links = copy.deepcopy(self.fuels)
        links[8]["text"] = "Oil producers are not judged here"
        self.refused(links, "links[8].text")

    def test_links_out_of_order_are_refused(self):
        links = copy.deepcopy(self.fuels)
        links[3], links[4] = links[4], links[3]
        self.refused(links, "links[4]")
        links = copy.deepcopy(self.fuels)
        links[8], links[7] = links[7], links[8]
        self.refused(links, "links[8]")

    def test_cited_words_of_a_sector_exposure(self):
        exposure = self.fuels[6]
        self.assertEqual(chain_links.cited_words(exposure, self.refs),
                         [exposure["claim"]["text"], *exposure["conditions"]])
        main = self.fuels[3]
        self.assertEqual(chain_links.cited_words(main, self.refs), [main["line"]])
        metals = self.metals[3]
        self.assertEqual(chain_links.cited_words(metals, self.refs),
                         [self.refs.metals_text(metals["ref"].split(":")[1])])
        self.assertEqual(chain_links.cited_words(self.fuels[0], self.refs), [])
        self.assertEqual(chain_links.cited_words(self.fuels[8], self.refs), [])


if __name__ == "__main__":
    unittest.main()
