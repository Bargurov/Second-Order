"""The committed copper magnitudes version 1: its index and pins, the stated values against the design's arithmetic, an
offline recomputation of every computed record from the held thesis and FCX files, the fixed wording of the headline,
and the folder of thesis files unchanged. One opt-in test reads the real retained copper and FCX folders
(SECOND_ORDER_THESIS_SOURCES and SECOND_ORDER_FCX_SOURCES, both read only) and resolves every record."""
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
from second_order import company_research_view, magnitudes, metals_view, thesis_schema  # noqa: E402
from second_order.event_chain_evidence import Folders  # noqa: E402
from second_order.event_chain_cli import RECORDS_DIR  # noqa: E402

THESES, RESEARCH = thesis_schema.THESES_DIR, company_research_view.RESEARCH_DIR
FOLDER = THESES / "copper" / "magnitudes"
THESIS_OPT_IN, FCX_OPT_IN = "SECOND_ORDER_THESIS_SOURCES", "SECOND_ORDER_FCX_SOURCES"
EXPECTED = {"ptfi-normal-rate-kt": "771.1", "grasberg-share-2024": "3.35", "grasberg-share-rows-2024": "3.36",
            "grasberg-share-rows-2025": "3.35", "grasberg-share-low": "3.18", "grasberg-share-high": "3.53",
            "world-mine-rows-2024": "22981", "world-mine-rows-2025": "23013", "ptfi-h1-2025": "655",
            "ptfi-h1-2025-annual": "1310", "ptfi-h1-2025-below-normal": "390", "ptfi-h1-2025-below-normal-pct": "23",
            "ptfi-fy2024-above-normal": "100", "ptfi-fy2024-above-normal-pct": "6", "outside-indonesia-2024": "21971",
            "outside-indonesia-2025": "22303", "outside-indonesia-change": "332", "outside-indonesia-change-pct": "1.5",
            "world-mine-weakens-a": "24150", "iea-2035-weakens-a": "21770", "ptfi-smelting-kt": "800",
            "smelting-to-mine": "1.04"}


def read_json(path: Path):
    return json.loads(Path(path).read_bytes().decode("utf-8"))


def canonical_sha256(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


class CommittedMagnitudes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read_json(FOLDER / "v1.json")
        cls.index = read_json(FOLDER / "index.json")

    def test_index_pins_v1_by_canonical_sha_as_a_draft(self):
        self.assertEqual(self.index["versions"], [{"version": 1, "file": "v1.json",
                                                    "sha256": canonical_sha256(self.doc), "published_on": None}])
        self.assertEqual(self.doc["prepared_on"], "2026-12-09")
        self.assertEqual(self.doc["provenance"], {"ai_assisted": True, "human_review": "not_reviewed",
                                                  "research_use": "excluded"})

    def test_pins_match_the_committed_thesis_v2_and_facts(self):
        thesis_index = read_json(THESES / "copper" / "index.json")
        self.assertEqual(self.doc["pins"]["thesis"], {"id": "copper", "version": 2,
                                                      "sha256": thesis_index["versions"][1]["sha256"]})
        self.assertEqual(self.doc["pins"]["fcx_facts"]["sha256"], canonical_sha256(read_json(RESEARCH / "facts.json")))
        self.assertIsNone(thesis_index["versions"][1]["published_on"])

    def test_stated_values_are_the_designs(self):
        computed = {item["id"]: item["value"] for item in self.doc["records"] if item["kind"] == "computed"}
        self.assertEqual({key: computed.get(key) for key in EXPECTED}, EXPECTED)

    def test_every_computed_record_recomputes_offline(self):
        facts = {item["id"]: item["value"] for item in read_json(RESEARCH / "facts.json")["records"]
                 if "value" in item}
        figures = {item["id"]: item["value"] for item in read_json(THESES / "copper" / "v2.json")["figures"]}
        values = {item["id"]: Decimal(item["value"]) for item in self.doc["records"]
                  if item["kind"] in ("read", "computed")}
        for item in self.doc["records"]:
            if item["kind"] == "computed":
                for ref in item["inputs"].values():
                    if ref.startswith("fcx:"):
                        values[ref] = Decimal(str(facts[ref[4:]]))
                    elif ref.startswith("copper:"):
                        values[ref] = Decimal(str(figures[ref[7:]]))
        self.assertEqual(magnitudes.recompute(self.doc, values), {})

    def test_conversion_is_exact(self):
        self.assertEqual(Decimal("1.7") * Decimal("453.59237"), Decimal("771.107029"))

    def test_headline_states_its_basis_and_keeps_the_band_in_the_method(self):
        grasberg = self.doc["grasberg"]
        self.assertIn("{grasberg-share-2024}%", grasberg["sentence"])
        self.assertNotIn("{grasberg-share-low}", grasberg["sentence"])
        self.assertIn("recoverable", grasberg["basis"])
        self.assertIn("copper content", grasberg["basis"])
        self.assertIn("assumed rounding", grasberg["method"][0])
        self.assertIn("{grasberg-share-low}", grasberg["method"][0])

    def test_loss_is_not_computed_with_both_examples(self):
        loss = self.doc["grasberg"]["loss"]
        self.assertEqual(loss["label"], "Loss not computed")
        self.assertEqual(len(loss["examples"]), 2)
        self.assertTrue(loss["examples"][0].startswith("FY2024"))
        self.assertTrue(loss["examples"][1].startswith("H1 2025"))
        self.assertEqual([item["id"] for item in self.doc["records"] if "loss" in item["id"]], [])

    def test_reading_ids_are_thesis_v2s(self):
        thesis = read_json(THESES / "copper" / "v2.json")
        self.assertEqual({item["reading"] for item in self.doc["readings"]},
                         {"mine-supply-constrained", "smelting-overcapacity"})
        self.assertEqual({item["id"] for item in thesis["readings"]["items"]},
                         {item["reading"] for item in self.doc["readings"]})

    def test_the_watch_list_has_the_designs_five_rows(self):
        self.assertEqual([item["id"] for item in self.doc["watch"]],
                         ["usgs-mcs-2027", "benchmark-2027", "smelter-cuts", "iea-2027", "fcx-2027-reports"])
        self.assertEqual(self.doc["watch_until"], "2027-12-08")
        self.assertEqual(self.doc["watch"][3]["expected_basis"], "Unverified: the held edition names only its year.")

    def test_thesis_folder_files_unchanged(self):
        self.assertEqual(sorted(path.name for path in (THESES / "copper").iterdir() if path.is_file()),
                         ["index.json", "v1.json", "v2.json"])


@unittest.skipUnless(os.environ.get(THESIS_OPT_IN) and os.environ.get(FCX_OPT_IN), "the retained files are opt-in")
class RealFiles(unittest.TestCase):
    def test_real_files_resolve_every_record(self):
        sources = Path(os.environ[THESIS_OPT_IN])
        folders = Folders(THESES, sources, metals_view.METALS_DIR, sources, RESEARCH, Path(os.environ[FCX_OPT_IN]),
                          RECORDS_DIR)
        got = magnitudes.resolve(folders)
        self.assertEqual(got["state"], "available", got["problem"])
        self.assertEqual([(ref, sent["problem"]) for ref, sent in got["records"].items()
                          if sent["state"] != "available"], [])
        doc = read_json(FOLDER / "v1.json")
        self.assertEqual(magnitudes.fill(doc["grasberg"]["sentence"], got)["text"],
                         "At normal operating rates, PTFI's underground operations produce about 1.7 billion pounds "
                         "of copper a year (about 771.1 kt). That is about 3.35% of world mine output in 2024 "
                         "(23,000 kt, USGS, rounded).")


if __name__ == "__main__":
    unittest.main()
