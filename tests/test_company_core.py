"""The shared company core (company_core) on rules that differ by registry entry: a classified company's computed
figure is sent at its stated places, FCX's as stated; only a company whose registry entry declares covers takes a Form
8-K cover beside an exhibit in sources.json. The committed research folders are only read (copied to temporary
folders when edited); every Valero reply here is a SYNTHETIC package (valero_fakes).
"""
import dataclasses
import json
import shutil
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import valero_fakes as fakes  # noqa: E402

from second_order import company_core as core, company_registry as registry, company_valero_view as cv  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FCX, VALERO = registry.COMPANIES["fcx"], registry.COMPANIES["valero"]
VERIFIED = {sid: {"state": "verified"} for sid in FCX.source_ids + VALERO.source_ids}


def places(text: str) -> int:
    return len(text.split(".")[1]) if "." in text else 0


def figures(stated: Decimal, decimals: int) -> list[dict]:
    """A published figure and a computed figure that doubles it, stated as ``stated`` at ``decimals`` places."""
    period = {"kind": "year", "label": "FY 2025", "start": "2025-01-01", "end": "2025-12-31"}
    half = stated / 2
    display = f"({core.text_of(-half)})" if half < 0 else core.text_of(half)  # the records print a negative in brackets
    published = {"id": "a", "kind": "published", "metric": "A figure", "value": half, "display": display, "unit": "x",
                 "period": period, "basis": "consolidated", "source": "10k-2025", "page": 1, "quote": "q"}
    computed = {"id": "c", "kind": "computed", "metric": "Twice it", "value": stated, "decimals": decimals, "unit": "x",
                "period": period, "basis": "consolidated", "formula": "2 * a", "inputs": {"a": "a"}}
    return [published, computed]


class ComputedPlaces(unittest.TestCase):
    def test_a_classified_computed_figure_is_sent_at_its_stated_places(self):
        for stated, decimals, sent in ((Decimal("-381.0"), 0, "-381"), (Decimal("45.6"), 2, "45.60"),
                                       (Decimal("0.9"), 3, "0.900"), (Decimal("6999.0"), 0, "6999")):
            with self.subTest(stated=stated):
                records, _ = core.resolve_records(figures(stated, decimals), [], VERIFIED, VALERO)
                self.assertEqual(records["c"]["state"], "available")
                self.assertEqual(records["c"]["value"], sent)

    def test_fcx_keeps_a_computed_figure_as_stated(self):
        for stated, decimals in ((Decimal("0.9"), 3), (Decimal("1.35"), 3), (Decimal("-381.0"), 0)):
            with self.subTest(stated=stated):
                records, _ = core.resolve_records(figures(stated, decimals), [], VERIFIED, FCX)
                self.assertEqual(records["c"]["value"], core.text_of(stated))

    def test_fcx_bagdad_funding_figures_keep_their_stated_digits(self):
        facts = json.loads((FCX.research / "facts.json").read_text(encoding="utf-8"), parse_float=Decimal)
        stated = {r["id"]: r for r in facts["records"] if r["id"].startswith("c-bagdad-funding-")
                  and places(core.text_of(r["value"])) != r["decimals"]}  # stated with fewer digits than its places
        self.assertEqual(len(stated), 3)
        records, _ = core.resolve_records(facts["records"], [], VERIFIED, FCX)
        for rid, raw in stated.items():
            with self.subTest(record=rid):
                self.assertEqual(records[rid]["state"], "available")
                self.assertEqual(records[rid]["value"], core.text_of(raw["value"]))

    def test_every_available_valero_computed_figure_has_exactly_its_places(self):
        root = Path(tempfile.mkdtemp(prefix="second-order-core-"))
        self.addCleanup(shutil.rmtree, root, True)
        reply = cv.view(*fakes.synthetic_package(root, "verified"))
        computed = [r for r in reply["records"].values() if r["kind"] == "computed"]
        self.assertGreater(len(computed), 200)
        for record in computed:
            self.assertEqual(places(record["value"]), record["decimals"], record["id"])
        self.assertEqual(reply["records"]["c-margin-drivers-unexplained-q3-2026"]["value"], "-381")
        self.assertEqual(reply["records"]["c-margin-per-bbl-na-q3-2026"]["value"], "45.60")


class SourceCovers(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="second-order-covers-"))
        self.addCleanup(shutil.rmtree, self.root, True)

    def copied(self, company, change=None) -> Path:
        folder = Path(tempfile.mkdtemp(dir=self.root))
        shutil.copyfile(company.research / "sources.json", folder / "sources.json")
        if change is not None:
            fakes.edit(folder / "sources.json", change)
        return folder

    @staticmethod
    def fcx_cover(data: dict) -> None:
        entry = next(item for item in data["sources"] if item["id"] == "release-2026q3")
        entry["cover"] = {"url": entry["url"], "bytes": 1, "sha256": "0" * 64, "attempt": entry["attempt"] + 1,
                          "retained": f"{entry['folder']}/cover.htm"}

    def test_the_registry_declares_covers_for_valero_only(self):
        self.assertEqual((FCX.covers, VALERO.covers), (False, True))

    def test_an_fcx_entry_with_a_cover_is_refused_with_fcx_s_message(self):
        with self.assertRaises(core.CompanyRefused) as caught:
            core.load_sources(self.copied(FCX, self.fcx_cover), FCX)
        self.assertEqual(caught.exception.status, 500)
        self.assertEqual(str(caught.exception),
                         "sources.json[release-2026q3]: not exactly a company source entry's fields")
        self.assertEqual([s["id"] for s in core.load_sources(self.copied(FCX), FCX)], list(FCX.source_ids))

    def test_valero_s_covers_are_read_and_only_through_the_flag(self):
        sources = core.load_sources(self.copied(VALERO), VALERO)
        self.assertEqual(sum(1 for item in sources if "cover" in item), 3)
        without = dataclasses.replace(VALERO, covers=False)
        with self.assertRaises(core.CompanyRefused) as caught:
            core.load_sources(self.copied(VALERO), without)
        self.assertIn("not exactly a company source entry's fields", str(caught.exception))
        with_covers = dataclasses.replace(FCX, covers=True)
        self.assertIn("cover", core.load_sources(self.copied(FCX, self.fcx_cover), with_covers)[2])


if __name__ == "__main__":
    unittest.main()
