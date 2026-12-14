"""The committed Hormuz link cards: content/link-cards/unctad-hormuz-2026-03-10 holds index.json and one versioned card
per link (nitrogen fertilizer and helium) on the UNCTAD report of 10 March 2026. Read through the local validator,
never fetched. This report's own naming rule lives here, not in the generic validator: every id of the index and of
each card carries the word hormuz, and every title Hormuz."""
import copy
import unittest
from decimal import Decimal
from pathlib import Path

from second_order import link_cards as lc

ROOT = Path(__file__).resolve().parents[1]
ANCHOR_ID = "unctad-hormuz-2026-03-10"
FOLDER = ROOT / "content" / "link-cards" / ANCHOR_ID
UNCTAD_PDF = "https://unctad.org/system/files/official-document/osgttinf2026d1_en.pdf"
USGS_PDF = "https://pubs.usgs.gov/periodicals/mcs2026/mcs2026.pdf"
IEA_SUMMARY = "https://www.iea.org/reports/ammonia-technology-roadmap/executive-summary"
USGS_QATAR = "https://www.usgs.gov/centers/national-minerals-information-center/qatar"


def by_id(items, item_id):
    return next(item for item in items if item["id"] == item_id)


def naming_problems(report):
    """Where an id of this report lacks the word hormuz or a title lacks Hormuz; [] when every one carries it."""
    index = report["index"]
    ids = [("index.id", index["id"]), ("index.anchor.id", index["anchor"]["id"])]
    ids += [(f"index.cards[{n}].id", entry["id"]) for n, entry in enumerate(index["cards"])]
    titles = [("index.title", index["title"]), ("index.anchor.title", index["anchor"]["title"])]
    for versions in report["cards"].values():
        for raw in versions:
            name = f"{raw['id']}/v{raw['version']}"
            ids += [(f"{name}.id", raw["id"]), (f"{name}.anchor.id", raw["anchor"]["id"])]
            ids += [(f"{name}.{group}[{n}].id", item["id"]) for group in lc.ITEM_GROUPS
                    for n, item in enumerate(raw[group])]
            titles.append((f"{name}.title", raw["title"]))
    return ([where for where, value in ids if "hormuz" not in value.split("-")]
            + [where for where, value in titles if "Hormuz" not in value])


class CommittedLinkCards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = lc.load_report()
        cls.nitrogen = cls.report["cards"]["hormuz-nitrogen-fertilizer"][-1]
        cls.helium = cls.report["cards"]["hormuz-helium"][-1]

    def questions_about(self, raw, item_id):
        return [q for q in raw["open_questions"] if item_id in q["about"]]

    def evidence_sources(self, raw, refs):
        found = {**{f["id"]: f for f in raw["figures"]}, **{p["id"]: p for p in raw["passages"]}}
        return [found[ref]["source"] for ref in refs]

    def test_the_folder_holds_the_index_and_one_versioned_card_per_link(self):
        files = sorted(p.relative_to(FOLDER).as_posix() for p in FOLDER.rglob("*") if p.is_file())
        self.assertEqual(files, ["hormuz-helium/v1.json", "hormuz-nitrogen-fertilizer/v1.json", "index.json"])
        self.assertEqual(lc.CONTENT_DIR, FOLDER)
        self.assertFalse((ROOT / "content" / "hormuz").exists())

    def test_the_index_points_to_the_report_anchor_and_the_card_hashes(self):
        index = self.report["index"]
        self.assertEqual(index["anchor"]["id"], ANCHOR_ID)
        self.assertEqual(index["anchor"]["kind"], "report")
        self.assertEqual(index["anchor"]["date"], "2026-03-10")
        self.assertEqual(index["anchor"]["url"], UNCTAD_PDF)
        self.assertIn("Strait of Hormuz Disruptions", index["anchor"]["title"])
        for entry, raw in zip(index["cards"], (self.nitrogen, self.helium)):
            self.assertEqual(entry["id"], raw["id"])
            self.assertEqual(entry["versions"], [{"version": 1, "file": f"{raw['id']}/v1.json",
                                                  "sha256": lc.card_sha256(raw)}])
            self.assertEqual(raw["anchor"], {"id": ANCHOR_ID, "kind": "report"})

    def test_both_cards_stay_may_be_affected_proposals(self):
        for raw in (self.nitrogen, self.helium):
            self.assertEqual(raw["status"], "proposed_by_ai")
            self.assertEqual(raw["effect_state"], "may_be_affected")
            self.assertEqual(raw["prepared_by"], "Claude (AI-prepared)")
            self.assertEqual(raw["research_use"], "excluded")
            self.assertTrue(raw["claim"] and raw["path"] and raw["conditional_reasoning"] and raw["falsifier"])
            for exposure in raw["exposures"]:
                self.assertEqual(exposure["effect_state"], "may_be_affected")

    def test_exposure_types_and_roles_follow_the_owner_mapping(self):
        roles = {e["id"]: (e["type"], e["role"]) for raw in (self.nitrogen, self.helium) for e in raw["exposures"]}
        self.assertEqual(roles, {
            "hormuz-nitrogen-sector-producers-elsewhere": ("sector", "producer_elsewhere"),
            "hormuz-nitrogen-sector-import-dependent-farmers": ("sector", "user"),
            "hormuz-nitrogen-company-cf-industries": ("company", "producer_elsewhere"),
            "hormuz-helium-sector-semiconductors": ("sector", "user"),
            "hormuz-helium-sector-mri": ("sector", "user"),
            "hormuz-helium-sector-producers-elsewhere": ("sector", "producer_elsewhere"),
            "hormuz-helium-company-air-products": ("company", "distributor"),
        })

    def test_the_fertilizer_path_runs_from_natural_gas_to_ammonia_to_urea(self):
        steps = {s["id"]: s for s in self.nitrogen["path"]}
        self.assertEqual(list(steps)[:2], ["hormuz-nitrogen-step-gas-to-ammonia", "hormuz-nitrogen-step-ammonia-to-urea"])
        gas = self.evidence_sources(self.nitrogen, steps["hormuz-nitrogen-step-gas-to-ammonia"]["evidence"])
        urea = self.evidence_sources(self.nitrogen, steps["hormuz-nitrogen-step-ammonia-to-urea"]["evidence"])
        for source in gas + urea:
            self.assertEqual(source["url"], IEA_SUMMARY)
            self.assertEqual(source["kind"], "official_publication")
            self.assertIsNotNone(source["checked_on"])
        self.assertIn("feedstock", steps["hormuz-nitrogen-step-gas-to-ammonia"]["step"])
        self.assertIn("urea", steps["hormuz-nitrogen-step-ammonia-to-urea"]["step"])

    def test_the_helium_path_names_extraction_as_a_by_product_of_qatari_natural_gas(self):
        step = by_id(self.helium["path"], "hormuz-helium-step-gas-by-product")
        self.assertIn("by-product", step["step"])
        [source] = self.evidence_sources(self.helium, step["evidence"])
        self.assertEqual(source["url"], USGS_QATAR)
        self.assertIn("Commodity review", source["locator"])
        self.assertIn("Helium", source["locator"])

    def test_the_share_of_qatari_helium_shipped_through_the_strait_stays_open(self):
        step = by_id(self.helium["path"], "hormuz-helium-step-through-the-strait")
        self.assertEqual(step["evidence"], [])
        self.assertTrue(self.questions_about(self.helium, step["id"]))

    def test_urea_is_the_67_percent_slice_of_16_million_tonnes_shipped_from_the_gulf_in_2024(self):
        total = by_id(self.nitrogen["figures"], "hormuz-nitrogen-gulf-seaborne-fertilizer-2024")
        urea = by_id(self.nitrogen["figures"], "hormuz-nitrogen-urea-share-gulf-seaborne-2024")
        self.assertEqual((total["value"], total["unit"], total["period"], total["basis"]),
                         ("16", "million tonnes", "2024", "descriptive"))
        self.assertEqual((urea["value"], urea["unit"], urea["basis"]), ("67", "percent", "share"))
        self.assertEqual(urea["denominator"]["figure"], total["id"])
        for figure in (total, urea):
            self.assertEqual(figure["source"]["url"], UNCTAD_PDF + "#page=7")
            self.assertIn("page 7", figure["source"]["locator"])
        self.assertIn('"Urea"', urea["source"]["locator"])

    def test_one_third_of_global_seaborne_fertilizer_trade_is_a_reported_share_with_blank_tonnage(self):
        share = by_id(self.nitrogen["figures"], "hormuz-nitrogen-global-seaborne-share-via-hormuz")
        self.assertEqual((share["kind"], share["value"], share["unit"], share["basis"]),
                         ("reported", "1/3", "fraction", "share"))
        self.assertIsNone(share["denominator"]["figure"])
        self.assertTrue(self.questions_about(self.nitrogen, share["id"]))

    def test_cf_industries_net_sales_rest_on_the_checked_p49_row_and_stay_descriptive(self):
        sales = by_id(self.nitrogen["figures"], "hormuz-nitrogen-cf-granular-urea-net-sales-2025")
        self.assertEqual((sales["value"], sales["unit"], sales["basis"]), ("1781", "US$ million", "descriptive"))
        self.assertEqual(sales["source"]["kind"], "company_filing")
        self.assertEqual(sales["source"]["locator"], "p. 49, Granular Urea Segment, Net sales row, 2025")
        self.assertEqual(sales["source"]["checked_on"], "2026-12-06")
        company = by_id(self.nitrogen["exposures"], "hormuz-nitrogen-company-cf-industries")
        self.assertIsNone(company["exposure_figure"])
        self.assertTrue(self.questions_about(self.nitrogen, company["id"]))

    def test_air_products_rests_on_the_checked_p23_paragraph_and_its_exposure_figure_is_empty(self):
        company = by_id(self.helium["exposures"], "hormuz-helium-company-air-products")
        self.assertIsNone(company["exposure_figure"])
        [source] = self.evidence_sources(self.helium, company["evidence"])
        self.assertEqual(source["kind"], "company_filing")
        self.assertEqual(source["locator"], "p. 23, Item 2. Properties, paragraph on the helium processing sites")
        self.assertEqual(source["checked_on"], "2026-12-06")
        self.assertTrue(self.questions_about(self.helium, company["id"]))

    def test_qatar_is_about_33_percent_of_2025_helium_output_by_calculation_from_two_usgs_figures(self):
        qatar = by_id(self.helium["figures"], "hormuz-helium-qatar-production-2025")
        world = by_id(self.helium["figures"], "hormuz-helium-world-production-2025")
        share = by_id(self.helium["figures"], "hormuz-helium-qatar-share-2025")
        self.assertEqual((qatar["value"], world["value"]), ("63", "190"))
        for figure in (qatar, world):
            self.assertEqual(figure["source"]["url"], USGS_PDF + "#page=101")
            self.assertIn("p. 97", figure["source"]["locator"])
        self.assertEqual((share["kind"], share["value"], share["unit"]), ("calculated", "33", "percent"))
        self.assertTrue(share["calculation"]["approximate"])
        self.assertEqual(round(Decimal(63) / Decimal(190) * 100), 33)

    def test_the_semiconductor_and_mri_links_stay_conditional(self):
        for exposure_id in ("hormuz-helium-sector-semiconductors", "hormuz-helium-sector-mri"):
            exposure = by_id(self.helium["exposures"], exposure_id)
            self.assertEqual(exposure["direction"], "may lose")
            self.assertRegex(exposure["reason"], r"\b[Ii]f\b")
            self.assertRegex(exposure["reason"], r"\bcan\b")

    def test_the_nitrogen_card_draws_background_from_the_existing_agriculture_item(self):
        self.assertEqual(self.nitrogen["transmission_refs"], ["agriculture"])

    def test_every_id_carries_hormuz_and_every_title_hormuz(self):
        self.assertEqual(naming_problems(self.report), [])
        counted = sum(len(raw[group]) for raw in (self.nitrogen, self.helium) for group in lc.ITEM_GROUPS)
        self.assertGreater(counted, 20)

    def test_the_naming_rule_names_an_id_or_a_title_without_hormuz(self):
        report = copy.deepcopy(self.report)
        helium = report["cards"]["hormuz-helium"][-1]
        helium["figures"][0]["id"] = "helium-world-production-2025"
        helium["title"] = "Helium supply from Qatar"
        report["index"]["id"] = "link-index"
        report["index"]["title"] = "Link cards on UNCTAD's report"
        self.assertEqual(naming_problems(report), ["index.id", "hormuz-helium/v1.figures[0].id", "index.title",
                                                   "hormuz-helium/v1.title"])


if __name__ == "__main__":
    unittest.main()
