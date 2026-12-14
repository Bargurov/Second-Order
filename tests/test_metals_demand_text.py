"""The demand block's written content (metals_demand_text) and the passages that back it, read from the retained copper
filings. Tests that need the retained files skip when they are absent."""
import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest

from second_order import metals_demand_text, thesis_sources
from second_order.metals_demand_text import DemandTextRefused
from second_order.metals_view import METALS_DIR

SOURCES = thesis_sources.SOURCES_DIR
FILINGS = {"sec-tsla-2025": "tsla-20251231.htm", "sec-scco-2025": "scco-20251231x10k.htm",
           "sec-fcx-2025": "fcx-20251231.htm"}
RETAINED = all((SOURCES / folder / name).is_file() for folder, name in FILINGS.items()) and \
    (SOURCES / "acquisitions" / "copper-sec-01").is_dir()
STEP_LABELS = ["It runs on current", "Copper carries the current", "Tesla lists copper among its raw materials"]


def written(variant):
    """A temp folder holding demand.json as changed by ``variant`` (a function of the loaded dict)."""
    folder = Path(tempfile.mkdtemp())
    content = json.loads((METALS_DIR / "demand.json").read_text(encoding="utf-8"))
    variant(content)
    (folder / "demand.json").write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
    return folder


class Notes(unittest.TestCase):
    def setUp(self):
        self.content = metals_demand_text.load(METALS_DIR)
        self.ev = self.content["uses"]["Electric vehicles"]

    def refused(self, variant):
        folder = written(variant)
        self.addCleanup(shutil.rmtree, folder, True)
        with self.assertRaises(DemandTextRefused):
            metals_demand_text.load(folder)

    def test_the_file_loads(self):
        self.assertEqual(self.content["content_version"], "metals-demand-content-1")
        self.assertEqual(self.content["ai_label"], "AI draft, awaiting your review")

    def test_an_unknown_key_is_refused(self):
        self.refused(lambda c: c.update(extra=1))
        self.refused(lambda c: c["uses"]["Solar PV"].update(extra=1))

    def test_a_back_that_names_no_passage_is_refused(self):
        self.refused(lambda c: c["uses"]["Wind"].update(backs=["nowhere"]))
        self.refused(lambda c: c["uses"]["Electric vehicles"]["steps"][0].update(backs=["nowhere"]))

    def test_another_ai_label_is_refused(self):
        self.refused(lambda c: c.update(ai_label="Reviewed"))

    def test_tesla_steps_name_no_part_or_quantity(self):
        for step in (self.ev["steps"][0], self.ev["steps"][2]):
            text = step["sentence"].lower()
            self.assertFalse(re.search(r"\d", text))
            for word in ("winding", "cable", "kg", "pound", "per car", "per vehicle"):
                self.assertNotIn(word, text)

    def test_the_lead_has_one_sentence_beside_the_drawing(self):
        sentence = self.ev["sentence"]
        self.assertEqual(sentence.count("."), 1)
        self.assertTrue(sentence.endswith("."))

    def test_step_three_is_headed_as_tesla_says(self):
        steps = self.ev["steps"]
        self.assertEqual([step["label"] for step in steps], STEP_LABELS)
        self.assertEqual(steps[2]["backs"], ["tsla-raw-materials"])

    def test_the_content_holds_no_computed_figure(self):
        other = self.content["uses"]["Other uses"]
        for name in ("lead", "subtotal_clause"):
            self.assertRegex(other[name], r"\{\w+\}")
            self.assertNotRegex(re.sub(r"\{\w+\}|2025|Sheet 1", "", other[name]), r"\d")

    def test_copy_uses_typographic_apostrophes(self):
        def strings(value, key=""):
            if isinstance(value, str):
                if key != "quote":
                    yield value
            elif isinstance(value, list):
                for item in value:
                    yield from strings(item, key)
            elif isinstance(value, dict):
                for name, item in value.items():
                    yield from strings(item, name)
        for text in strings(self.content):
            self.assertNotIn("'", text)


@unittest.skipUnless(RETAINED, "the retained copper filings are not on this machine")
class Passages(unittest.TestCase):
    def setUp(self):
        self.content = metals_demand_text.load(METALS_DIR)

    def test_every_passage_is_found_at_its_paragraph(self):
        found = metals_demand_text.passages(self.content, thesis_schema_dir(), SOURCES)
        self.assertEqual(set(found), {item["id"] for item in self.content["passages"]})
        for item in self.content["passages"]:
            entry = found[item["id"]]
            self.assertEqual(entry["state"], "verified", entry["problem"])
            self.assertEqual(entry["quote"], item["quote"])
            self.assertIsNone(entry["problem"])
            self.assertEqual((entry["page"], entry["paragraph"]), (item["page"], item["paragraph"]))

    def test_a_changed_tesla_file_withholds_its_passages_only(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        shutil.copytree(SOURCES / "acquisitions" / "copper-sec-01", root / "acquisitions" / "copper-sec-01")
        for folder, name in FILINGS.items():
            (root / folder).mkdir()
            shutil.copyfile(SOURCES / folder / name, root / folder / name)
        path = root / "sec-tsla-2025" / FILINGS["sec-tsla-2025"]
        raw = bytearray(path.read_bytes())
        raw[-1] ^= 1
        path.write_bytes(bytes(raw))
        found = metals_demand_text.passages(self.content, thesis_schema_dir(), root)
        for name, entry in found.items():
            if name.startswith("tsla-"):
                self.assertEqual(entry["state"], "changed", name)
                self.assertIsNone(entry["quote"])
                self.assertTrue(entry["problem"].startswith("sec-tsla-2025: "))
            else:
                self.assertEqual(entry["state"], "verified", name)
        self.assertEqual(sum(1 for name in found if name.startswith("tsla-")), 4)

    def test_an_unreadable_thesis_leaves_every_passage_unavailable(self):
        found = metals_demand_text.passages(self.content, Path(tempfile.mkdtemp()), SOURCES)
        self.assertTrue(found)
        for entry in found.values():
            self.assertEqual(entry["state"], "unavailable")
            self.assertIsNone(entry["quote"])
            self.assertEqual(entry["problem"], "The copper thesis cannot be read, so its passages are not shown")

    def test_copper_is_in_one_tesla_paragraph(self):
        raw = (SOURCES / "sec-tsla-2025" / FILINGS["sec-tsla-2025"]).read_bytes()
        hits = [number for number, text in enumerate(thesis_sources.html_paragraphs(raw), start=1)
                if "copper" in text.lower()]
        self.assertEqual(hits, [236])


def thesis_schema_dir():
    from second_order import thesis_schema
    return thesis_schema.THESES_DIR


if __name__ == "__main__":
    unittest.main()
