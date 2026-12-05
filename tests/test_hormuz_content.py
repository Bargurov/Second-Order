"""The committed Hormuz report: content/hormuz holds one report index and two AI-prepared card files (nitrogen
fertilizer and helium) on the UNCTAD report of 10 March 2026. Read through the local validator, never fetched."""
import unittest
from decimal import Decimal
from pathlib import Path

from second_order import hormuz_cards as hc

ROOT = Path(__file__).resolve().parents[1]
ANCHOR_ID = "unctad-hormuz-2026-03-10"
UNCTAD_PDF = "https://unctad.org/system/files/official-document/osgttinf2026d1_en.pdf"
USGS_PDF = "https://pubs.usgs.gov/periodicals/mcs2026/mcs2026.pdf"


def by_id(items, item_id):
    return next(item for item in items if item["id"] == item_id)


class CommittedReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = hc.load_report()
        cls.nitrogen = cls.report["cards"]["hormuz-nitrogen-fertilizer"][-1]
        cls.helium = cls.report["cards"]["hormuz-helium"][-1]

    def questions_about(self, raw, item_id):
        return [q for q in raw["open_questions"] if item_id in q["about"]]

    def test_the_index_lists_one_anchor_and_two_cards_at_version_one(self):
        index = self.report["index"]
        self.assertEqual(index["id"], "hormuz-report-index")
        self.assertEqual([c["id"] for c in index["cards"]], ["hormuz-nitrogen-fertilizer", "hormuz-helium"])
        self.assertEqual([[v["version"] for v in c["versions"]] for c in index["cards"]], [[1], [1]])

    def test_the_anchor_is_the_unctad_report_of_10_march_2026(self):
        anchor = by_id(self.report["index"]["anchors"], ANCHOR_ID)
        self.assertEqual(anchor["kind"], "report")
        self.assertEqual(anchor["date"], "2026-03-10")
        self.assertEqual(anchor["url"], UNCTAD_PDF)
        self.assertIn("Strait of Hormuz Disruptions", anchor["title"])
        for raw in (self.nitrogen, self.helium):
            self.assertEqual(raw["anchor"], {"id": ANCHOR_ID, "kind": "report"})

    def test_both_cards_start_proposed_by_ai_and_may_be_affected(self):
        for raw in (self.nitrogen, self.helium):
            self.assertEqual(raw["status"], "proposed_by_ai")
            self.assertEqual(raw["effect_state"], "may_be_affected")
            self.assertEqual(raw["prepared_by"], "Claude (AI-prepared)")
            self.assertEqual(raw["research_use"], "excluded")
            self.assertTrue(raw["claim"] and raw["conditional_reasoning"] and raw["falsifier"])

    def test_urea_is_the_67_percent_slice_of_16_million_tonnes_shipped_from_the_gulf_in_2024(self):
        total = by_id(self.nitrogen["figures"], "hormuz-nitrogen-gulf-seaborne-fertilizer-2024")
        urea = by_id(self.nitrogen["figures"], "hormuz-nitrogen-urea-share-gulf-seaborne-2024")
        self.assertEqual((total["value"], total["unit"], total["period"], total["basis"]),
                         ("16", "million tonnes", "2024", "descriptive"))
        self.assertEqual((urea["value"], urea["unit"], urea["basis"]), ("67", "percent", "share"))
        self.assertEqual(urea["denominator"]["figure"], total["id"])
        for figure in (total, urea):
            self.assertEqual(figure["source"]["url"], UNCTAD_PDF + "#page=7")
            self.assertEqual(figure["source"]["date"], "2026-03-10")
            self.assertIn("page 7", figure["source"]["locator"])
        self.assertIn('"Urea"', urea["source"]["locator"])

    def test_one_third_of_global_seaborne_fertilizer_trade_is_a_reported_share_with_blank_tonnage(self):
        share = by_id(self.nitrogen["figures"], "hormuz-nitrogen-global-seaborne-share-via-hormuz")
        self.assertEqual((share["kind"], share["value"], share["unit"], share["basis"]),
                         ("reported", "1/3", "fraction", "share"))
        self.assertIsNone(share["denominator"]["figure"])
        self.assertEqual(share["source"]["url"], UNCTAD_PDF + "#page=7")
        self.assertTrue(self.questions_about(self.nitrogen, share["id"]))

    def test_cf_industries_granular_urea_net_sales_stay_descriptive_and_its_effect_conditional(self):
        sales = by_id(self.nitrogen["figures"], "hormuz-nitrogen-cf-granular-urea-net-sales-2025")
        self.assertEqual((sales["value"], sales["unit"], sales["basis"]), ("1781", "US$ million", "descriptive"))
        self.assertIsNone(sales["denominator"])
        self.assertIn("p. 49", sales["source"]["locator"])
        company = by_id(self.nitrogen["company_exposures"], "hormuz-nitrogen-company-cf-industries")
        self.assertEqual(company["direction"], "may gain")
        self.assertIn(sales["id"], company["evidence"])
        self.assertIsNone(company["exposure_figure"])
        self.assertTrue(self.questions_about(self.nitrogen, company["id"]))

    def test_the_nitrogen_card_draws_background_from_the_existing_agriculture_item(self):
        self.assertEqual(self.nitrogen["transmission_refs"], ["agriculture"])

    def test_qatar_is_about_33_percent_of_2025_helium_output_by_calculation_from_two_usgs_figures(self):
        qatar = by_id(self.helium["figures"], "hormuz-helium-qatar-production-2025")
        world = by_id(self.helium["figures"], "hormuz-helium-world-production-2025")
        share = by_id(self.helium["figures"], "hormuz-helium-qatar-share-2025")
        self.assertEqual((qatar["value"], world["value"]), ("63", "190"))
        for figure in (qatar, world):
            self.assertEqual(figure["unit"], "million cubic meters")
            self.assertEqual(figure["basis"], "descriptive")
            self.assertEqual(figure["source"]["url"], USGS_PDF + "#page=101")
            self.assertEqual(figure["source"]["date"], "2026-02")
            self.assertIn("p. 97", figure["source"]["locator"])
            self.assertIn("World Production and Reserves", figure["source"]["locator"])
        self.assertEqual((share["kind"], share["value"], share["unit"]), ("calculated", "33", "percent"))
        self.assertEqual((share["calculation"]["numerator"], share["denominator"]["figure"]), (qatar["id"], world["id"]))
        self.assertTrue(share["calculation"]["approximate"])
        self.assertEqual(round(Decimal(63) / Decimal(190) * 100), 33)

    def test_the_share_of_qatari_helium_exposed_to_the_strait_stays_open(self):
        self.assertTrue(self.questions_about(self.helium, "hormuz-helium-qatar-production-2025"))

    def test_air_products_is_linked_by_its_page_23_passage_and_its_exposure_figure_is_empty(self):
        company = by_id(self.helium["company_exposures"], "hormuz-helium-company-air-products")
        self.assertIsNone(company["exposure_figure"])
        passage = by_id(self.helium["passages"], company["evidence"][0])
        self.assertIn("p. 23", passage["source"]["locator"])
        for place in ("Qatar", "Algeria", "United States"):
            self.assertIn(place, passage["states"])
        self.assertTrue(self.questions_about(self.helium, company["id"]))

    def test_the_semiconductor_and_mri_links_stay_conditional(self):
        for exposure_id in ("hormuz-helium-sector-semiconductors", "hormuz-helium-sector-mri"):
            exposure = by_id(self.helium["sector_exposures"], exposure_id)
            self.assertEqual(exposure["direction"], "may lose")
            self.assertRegex(exposure["reason"], r"\b[Ii]f\b")
            self.assertRegex(exposure["reason"], r"\bcan\b")
            self.assertTrue(exposure["flip_condition"])

    def test_every_new_file_carries_hormuz_in_its_name(self):
        names = [p.name for p in (ROOT / "content" / "hormuz").iterdir()]
        self.assertEqual(sorted(names), ["hormuz-card-helium-v1.json", "hormuz-card-nitrogen-fertilizer-v1.json",
                                         "hormuz-report-index.json"])
        for path in (ROOT / "second_order" / "hormuz_cards.py", ROOT / "tests" / "test_hormuz_cards.py",
                     ROOT / "tests" / "test_hormuz_content.py"):
            self.assertTrue(path.is_file(), path.name)


if __name__ == "__main__":
    unittest.main()
