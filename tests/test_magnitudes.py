"""Behavioural tests of the magnitudes-0.1 file: loading, the canonical-SHA index and the shape check."""
import copy
import dataclasses
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import event_chain_fakes  # noqa: E402
import fcx_fakes  # noqa: E402
import magnitudes_fakes  # noqa: E402
from second_order import bis_snapshot, magnitudes, magnitudes_schema  # noqa: E402


class SchemaTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.folders = event_chain_fakes.write_world(Path(self._tmp.name))
        magnitudes_fakes.write_thesis_v2(self.folders, None)
        self.doc = magnitudes_fakes.magnitudes_v1(self.folders)

    def edited(self, change) -> dict:
        doc = copy.deepcopy(self.doc)
        change(doc)
        return doc

    def refused(self, doc: dict, *words: str) -> None:
        with self.assertRaises(magnitudes_schema.MagnitudesRefused) as caught:
            magnitudes_schema.check(doc)
        self.assertEqual(caught.exception.status, 500)
        for word in words:
            self.assertIn(word, caught.exception.message)

    def test_synthetic_version_loads_and_pins_canonical_sha(self):
        magnitudes_fakes.write_magnitudes(self.folders.theses, [self.doc], [None])
        entry, loaded = magnitudes_schema.latest(self.folders.theses)
        self.assertEqual(entry["sha256"], bis_snapshot.sha256(bis_snapshot.canonical(self.doc)))
        self.assertEqual(loaded, self.doc)
        self.assertEqual(magnitudes_schema.load_version(1, self.folders.theses), self.doc)

    def test_edited_file_is_refused_by_its_index_sha(self):
        magnitudes_fakes.write_magnitudes(self.folders.theses, [self.doc], [None])
        path = magnitudes_schema.folder(self.folders.theses) / "v1.json"
        edited = json.loads(path.read_text(encoding="utf-8"))
        edited["records"][0]["value"] = "22401"
        path.write_text(json.dumps(edited, indent=1), encoding="utf-8")
        with self.assertRaises(magnitudes_schema.MagnitudesRefused) as caught:
            magnitudes_schema.latest(self.folders.theses)
        self.assertEqual(caught.exception.status, 500)

    def test_absent_folder_is_refused_not_raised_as_another_error(self):
        with self.assertRaises(magnitudes_schema.MagnitudesRefused) as caught:
            magnitudes_schema.load_index(self.folders.theses)
        self.assertEqual(caught.exception.status, 503)

    def test_formula_names_must_match_inputs(self):
        def change(doc):
            doc["records"][3]["inputs"] = {"a": "ptfi-normal-rate-kt"}
        self.refused(self.edited(change), "ptfi-share-of-mine")

    def test_assumption_links_both_ways(self):
        def change(doc):
            doc["records"][4]["used_by"] = ["ptfi-share-of-mine", "ptfi-normal-rate-kt"]
        self.refused(self.edited(change), "whole-pit-basis")

        def unnamed(doc):
            doc["records"][3]["assumptions"] = []
        self.refused(self.edited(unnamed), "whole-pit-basis")

    def test_slot_naming_an_unknown_local_id_is_refused(self):
        def change(doc):
            doc["grasberg"]["sentence"] = "About {no-such-record}% of the world."
        self.refused(self.edited(change), "grasberg.sentence", "no-such-record")

    def test_invalid_formulas_are_refused_naming_the_record(self):
        for formula in ("a +", "a ** b", "a / b)", "abs(a) / b"):
            def change(doc, formula=formula):
                doc["records"][3]["formula"] = formula
            self.refused(self.edited(change), "ptfi-share-of-mine")

        def number(doc):
            doc["records"][3]["formula"] = "a / b * 1e2"
        magnitudes_schema.check(self.edited(number))  # a plain number, not a spurious name

    def test_slot_naming_an_assumption_is_refused(self):
        def change(doc):
            doc["grasberg"]["sentence"] = "Counted on {whole-pit-basis}."
        self.refused(self.edited(change), "grasberg.sentence", "whole-pit-basis")

    def test_decimals_are_bounded(self):
        def change(doc):
            doc["records"][2]["decimals"] = 70
        self.refused(self.edited(change), "decimals")

    def test_cyclic_computed_records_are_refused(self):
        def change(doc):
            doc["records"][2]["formula"] = "a"
            doc["records"][2]["inputs"] = {"a": "ptfi-share-of-mine"}
        self.refused(self.edited(change), "loop")

    def test_provenance_is_fixed(self):
        def change(doc):
            doc["provenance"]["human_review"] = "reviewed"
        self.refused(self.edited(change), "provenance")

    def test_value_must_be_a_plain_decimal(self):
        def change(doc):
            doc["records"][0]["value"] = "22,400"
        self.refused(self.edited(change), "value")

    def test_unknown_field_is_refused(self):
        self.refused(self.edited(lambda doc: doc.update(extra=1)), "exactly the fields")

    def test_slots_reads_refs_in_order(self):
        self.assertEqual(magnitudes_schema.slots("{a-b} of {fcx:x-y} in {copper:z}"), ["a-b", "fcx:x-y", "copper:z"])

    def test_external_names_every_outside_ref(self):
        found = magnitudes_schema.external(self.doc)
        self.assertIn("fcx:k25-ptfi-normal-rate-copper", found)
        self.assertIn("fcx:q3-p-smelting-capacity", found)
        self.assertIn("copper:usgs26-mine-2024", found)
        self.assertIn("fcx:r3-lme-avg-q3-2026", found)
        self.assertIn("copper:producer-sales-2025", found)
        self.assertNotIn("ptfi-share-of-mine", found)


class ResolveTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.folders = event_chain_fakes.write_world(self.root)
        magnitudes_fakes.write_thesis_v2(self.folders, None)
        self.doc = magnitudes_fakes.magnitudes_v1(self.folders)
        self.write(self.doc)

    def write(self, doc: dict) -> None:
        magnitudes_fakes.write_magnitudes(self.folders.theses, [doc], [None])

    def edit(self, change) -> None:
        doc = copy.deepcopy(self.doc)
        change(doc)
        self.write(doc)

    def changed_10q(self):
        research, sources = fcx_fakes.synthetic_package(self.root / "fcx-changed", "10q-changed")
        return dataclasses.replace(self.folders, research=research, company_sources=sources)

    def test_synthetic_magnitudes_resolve_available(self):
        got = magnitudes.resolve(self.folders)
        self.assertEqual(got["state"], "available")
        self.assertIsNone(got["problem"])
        self.assertEqual((got["version"], got["draft"]), (1, True))
        self.assertEqual(got["thesis"], self.doc["pins"]["thesis"])
        self.assertEqual(got["records"]["ptfi-normal-rate-kt"]["value"], "771.1")
        self.assertEqual(got["records"]["smelting-capacity-t"]["state"], "available")
        self.assertTrue(got["records"]["smelting-capacity-t"]["quote"].startswith("PTFI has combined smelting"))
        self.assertEqual(set(got["records"]), {item["id"] for item in self.doc["records"]}
                         | magnitudes_schema.external(self.doc))
        for ref, sent in got["records"].items():
            self.assertEqual(sent["state"], "available", ref)
        self.assertEqual(magnitudes.fill("{ptfi-normal-rate-kt} kt", got), {"text": "771.1 kt", "problem": None})
        self.assertEqual(magnitudes.fill("{ptfi-share-of-mine}% of {copper:usgs26-mine-2024} kt", got),
                         {"text": "3.37% of 22,900 kt", "problem": None})

    def test_thesis_sha_change_refuses_whole_file(self):
        path = self.folders.theses / "copper" / "v2.json"
        v2 = json.loads(path.read_text(encoding="utf-8"))
        v2["title"] = "Synthetic title, edited"
        path.write_text(json.dumps(v2, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        index_path = self.folders.theses / "copper" / "index.json"
        index = json.loads(index_path.read_text(encoding="utf-8"))
        index["versions"][1]["sha256"] = bis_snapshot.sha256(bis_snapshot.canonical(v2))
        index_path.write_text(json.dumps(index, indent=1) + "\n", encoding="utf-8", newline="\n")
        got = magnitudes.resolve(self.folders)
        self.assertEqual(got["state"], "refused")
        self.assertTrue(got["problem"].startswith("The magnitudes pin thesis v2 at "), got["problem"])
        self.assertIn(self.doc["pins"]["thesis"]["sha256"][:8] + "…", got["problem"])
        self.assertEqual(got["records"], {})
        self.assertEqual(got["thesis"], self.doc["pins"]["thesis"])
        self.assertEqual(got["version"], 1)
        self.assertIsNone(magnitudes.fill("{ptfi-normal-rate-kt} kt", got)["text"])

    def test_facts_sha_change_refuses_whole_file(self):
        path = self.folders.research / "facts.json"
        facts = json.loads(path.read_text(encoding="utf-8"))
        facts["passages"].append(copy.deepcopy(facts["passages"][0]) | {"id": "added-passage"})
        path.write_text(json.dumps(facts, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        got = magnitudes.resolve(self.folders)
        self.assertEqual(got["state"], "refused")
        self.assertTrue(got["problem"].startswith("The magnitudes pin the FCX facts at "), got["problem"])
        self.assertEqual(got["records"], {})

    def test_reading_not_in_the_pinned_thesis_refuses(self):
        def change(doc):
            doc["readings"][0]["reading"] = "reading-no-such"
        self.edit(change)
        got = magnitudes.resolve(self.folders)
        self.assertEqual(got["state"], "refused")
        self.assertIn("reading-no-such", got["problem"])

    def test_read_source_not_in_the_pinned_thesis_refuses(self):
        def change(doc):
            doc["records"][0]["source"] = "no-such-source"
        self.edit(change)
        got = magnitudes.resolve(self.folders)
        self.assertEqual(got["state"], "refused")
        self.assertIn("usgs-mine-2023", got["problem"])

    def test_withheld_fcx_input_cascades(self):
        got = magnitudes.resolve(self.changed_10q())
        self.assertEqual(got["state"], "available")  # the pins hold; only the records are withheld
        sent = got["records"]["smelting-capacity-t"]
        self.assertEqual(sent["state"], "withheld")
        self.assertIsNone(sent["value"])
        self.assertEqual(got["records"]["ptfi-normal-rate-kt"]["state"], "available")
        done = magnitudes.fill("{smelting-capacity-t} t", got)
        self.assertIsNone(done["text"])
        self.assertEqual(done["problem"], sent["problem"])

    def test_computed_that_uses_a_withheld_input_is_withheld(self):
        def change(doc):
            doc["records"][3]["inputs"]["b"] = "smelting-capacity-t"
        self.edit(change)
        got = magnitudes.resolve(self.changed_10q())
        share = got["records"]["ptfi-share-of-mine"]
        self.assertEqual(share["state"], "withheld")
        self.assertEqual(share["problem"], "Not shown: it uses smelting-capacity-t, which is not shown.")
        self.assertIsNone(magnitudes.fill("{ptfi-share-of-mine}%", got)["text"])

    def test_wrong_stated_value_does_not_recompute(self):
        def change(doc):
            doc["records"][3]["value"] = "3.36"
        self.edit(change)
        got = magnitudes.resolve(self.folders)
        share = got["records"]["ptfi-share-of-mine"]
        self.assertEqual(share["state"], "withheld")
        self.assertEqual(share["problem"], "Not shown: ptfi-share-of-mine does not recompute from its inputs.")
        self.assertEqual(got["records"]["ptfi-normal-rate-kt"]["state"], "available")

    def test_recompute_reports_only_the_failing_records(self):
        values = {"fcx:k25-ptfi-normal-rate-copper": Decimal("1.7"), "ptfi-normal-rate-kt": Decimal("771.1"),
                  "copper:usgs26-mine-2024": Decimal("22900")}
        self.assertEqual(magnitudes.recompute(self.doc, values), {})
        values["copper:usgs26-mine-2024"] = Decimal("23000")
        self.assertEqual(list(magnitudes.recompute(self.doc, values)), ["ptfi-share-of-mine"])

    def test_csv_read_row_moved_is_withheld(self):
        def change(doc):
            doc["records"][0]["locator"]["row"] = 5
        self.edit(change)
        got = magnitudes.resolve(self.folders)
        sent = got["records"]["usgs-mine-2023"]
        self.assertEqual(sent["state"], "withheld")
        self.assertIsNone(sent["value"])
        self.assertTrue(sent["problem"])
        self.assertIsNone(magnitudes.fill("{usgs-mine-2023} kt", got)["text"])

    def test_csv_read_value_not_in_the_file_is_withheld(self):
        def change(doc):
            doc["records"][0]["value"] = "22401"
        self.edit(change)
        self.assertEqual(magnitudes.resolve(self.folders)["records"]["usgs-mine-2023"]["state"], "withheld")

    def test_missing_thesis_source_withholds_its_reads_and_figures(self):
        for path in (self.folders.thesis_sources / "usgs-2026").rglob("*.csv"):
            path.unlink()
        got = magnitudes.resolve(self.folders)
        self.assertEqual(got["state"], "available")
        self.assertEqual(got["records"]["usgs-mine-2023"]["state"], "withheld")
        self.assertEqual(got["records"]["copper:usgs26-mine-2024"]["state"], "withheld")
        self.assertEqual(got["records"]["ptfi-share-of-mine"]["state"], "withheld")
        self.assertEqual(got["records"]["ptfi-normal-rate-kt"]["state"], "available")

    def test_passage_read_must_show_as_shown(self):
        def change(doc):
            doc["records"][1]["as_shown"] = "900,000"
            doc["records"][1]["value"] = "900000"
        self.edit(change)
        self.assertEqual(magnitudes.resolve(self.folders)["records"]["smelting-capacity-t"]["state"], "withheld")

    def test_passage_read_value_must_match_as_shown(self):
        def change(doc):
            doc["records"][1]["value"] = "700000"
        self.edit(change)
        self.assertEqual(magnitudes.resolve(self.folders)["records"]["smelting-capacity-t"]["state"], "withheld")

    def test_copper_passage_and_unknown_refs(self):
        def change(doc):
            doc["tc"]["text"] = "Synthetic: {copper:producer-sales-2025} and {copper:no-such-figure}."
        self.edit(change)
        got = magnitudes.resolve(self.folders)
        passage = got["records"]["copper:producer-sales-2025"]
        self.assertEqual(passage["state"], "available")
        self.assertIsNone(passage["value"])
        self.assertIn("Synthetic copper sales", passage["quote"])
        self.assertEqual(got["records"]["copper:no-such-figure"]["state"], "withheld")

    def test_read_of_a_non_csv_source_refuses_the_file(self):
        for source in ("iea-2026", "sec-producer-2025", "iea-2021"):  # xlsx, html, pdf
            def change(doc, source=source):
                doc["records"][0]["source"] = source
            self.edit(change)
            got = magnitudes.resolve(self.folders)
            self.assertEqual(got["state"], "refused", source)
            self.assertIn("usgs-mine-2023", got["problem"])
            self.assertIn(source, got["problem"])

    def test_passage_read_naming_a_figure_is_withheld(self):
        def change(doc):
            doc["records"][1]["passage"] = "fcx:k25-ptfi-normal-rate-copper"
        self.edit(change)
        sent = magnitudes.resolve(self.folders)["records"]["smelting-capacity-t"]
        self.assertEqual(sent["state"], "withheld")
        self.assertIn("fcx:k25-ptfi-normal-rate-copper", sent["problem"])

    def test_shown_formats(self):
        self.assertEqual(magnitudes.shown(Decimal("22981"), 0), "22,981")
        self.assertEqual(magnitudes.shown(Decimal("3.3526"), 2), "3.35")
        self.assertEqual(magnitudes.shown(Decimal("771.1"), 1), "771.1")

    def test_absent_folder_is_refused_not_raised(self):
        folder = self.folders.theses / "copper" / "magnitudes"
        for path in folder.iterdir():
            path.unlink()
        folder.rmdir()
        got = magnitudes.resolve(self.folders)
        self.assertEqual(got["state"], "refused")
        self.assertEqual(got["problem"], "No magnitudes version is held.")
        self.assertEqual(got["records"], {})
        self.assertIsNone(got["doc"])
        self.assertIsNone(got["thesis"])

    def test_edited_file_is_refused_not_raised(self):
        path = self.folders.theses / "copper" / "magnitudes" / "v1.json"
        path.write_text(path.read_text(encoding="utf-8").replace("771.1", "771.2"), encoding="utf-8", newline="\n")
        got = magnitudes.resolve(self.folders)
        self.assertEqual(got["state"], "refused")
        self.assertIn("SHA-256", got["problem"])
        self.assertIsNone(got["thesis"])

    def check_cli(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-m", "second_order", "magnitudes", "check", "--theses", str(self.folders.theses),
             "--thesis-sources", str(self.folders.thesis_sources), "--research", str(self.folders.research),
             "--company-sources", str(self.folders.company_sources)],
            cwd=HERE.parent, capture_output=True, text=True, encoding="utf-8")

    def test_cli_check_ok_and_fail(self):
        done = self.check_cli()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("OK: magnitudes v1", done.stdout)

        def change(doc):
            doc["records"][3]["value"] = "3.36"
        self.edit(change)
        done = self.check_cli()
        self.assertEqual(done.returncode, 1)
        self.assertIn("FAIL: ptfi-share-of-mine: Not shown: ptfi-share-of-mine does not recompute", done.stdout)


if __name__ == "__main__":
    unittest.main()
