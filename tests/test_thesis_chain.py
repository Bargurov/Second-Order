"""thesis-0.2's own parts (thesis_chain), read through thesis_schema: the supply chain table, the two readings, the
dated observations and the references outside the retained set. Runs on the SYNTHETIC version 1 (thesis-0.1, published)
and the SYNTHETIC thesis-0.2 version 2 (tests/thesis_chain_fakes.py, a draft) in temporary folders; loading reads
content only.
"""
from pathlib import Path
import shutil
import tempfile
import unittest

import thesis_chain_fakes
import thesis_fakes
from second_order import thesis_chain, thesis_schema
from second_order.thesis_rules import ThesisRefused

ID = thesis_fakes.THESIS_ID
PUBLISHED = ["2026-11-02", None]


def cell(body: dict, stage: str, question: str) -> dict:
    return next(item for item in body["chain"]["cells"] if (item["stage"], item["question"]) == (stage, question))


def reference(body: dict, reference_id: str) -> dict:
    return next(item for item in body["references"] if item["id"] == reference_id)


class ChainTheses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="second-order-thesis-chain-"))
        cls.sources = thesis_fakes.write_sources(cls.tmp / "sources")
        cls.v1 = thesis_fakes.thesis_v1(cls.sources)
        cls.v2 = thesis_chain_fakes.chain_v2(cls.v1, cls.sources)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.content = Path(tempfile.mkdtemp(prefix="second-order-theses-chain-"))
        self.addCleanup(shutil.rmtree, self.content, True)

    def write(self, versions: list[dict], published: list | None = None) -> None:
        shutil.rmtree(self.content / ID, ignore_errors=True)
        thesis_fakes.write_theses(self.content, versions, PUBLISHED[:len(versions)] if published is None else published)

    def load(self, change=None) -> dict:
        self.write([self.v1, thesis_fakes.changed(self.v2, change) if change else self.v2])
        return thesis_schema.load_version(ID, 2, self.content)

    def refused(self, change, where: str, versions: list | None = None) -> str:
        self.write(versions or [self.v1, thesis_fakes.changed(self.v2, change)])
        with self.assertRaises(ThesisRefused) as caught:
            thesis_schema.load_version(ID, 2, self.content)
        self.assertEqual(caught.exception.status, 500, str(caught.exception))
        self.assertIn(f"({where}", str(caught.exception))
        return str(caught.exception)


class SchemaTests(ChainTheses):
    def test_the_vocabularies_are_as_specified(self):
        self.assertEqual(thesis_chain.THESIS_VERSION, "thesis-0.2")
        self.assertEqual(thesis_chain.FIELDS, {"chain", "readings", "observations", "references"})
        self.assertEqual([key for key, _ in thesis_chain.STAGES], list(thesis_chain_fakes.STAGES))
        self.assertEqual([key for key, _ in thesis_chain.QUESTIONS], list(thesis_chain_fakes.QUESTIONS))
        self.assertEqual(dict(thesis_chain.STAGES)["smelting-refining"], "Smelting and refining")
        self.assertEqual(dict(thesis_chain.QUESTIONS)["rigidity"], "Short-run rigidity")
        self.assertEqual([key for key, _ in thesis_chain.TOPICS],
                         ["supply-rigidity", "scarcity-rent", "shutdown-conditions"])
        self.assertEqual(thesis_chain.cell_id("end-use", "price"), "cell-end-use-price")
        self.assertEqual(len(thesis_chain.cell_keys()), 25)
        self.assertEqual(thesis_chain.COVERAGE, ("covered", "partial", "not_covered"))
        self.assertEqual(thesis_chain.THROUGH_ID, "observations-through")

    def test_a_thesis_0_2_version_loads_after_a_thesis_0_1_version(self):
        loaded = self.load()
        self.assertEqual((loaded["thesis_version"], loaded["version"]), ("thesis-0.2", 2))
        self.assertEqual(len(loaded["chain"]["cells"]), 25)
        self.assertEqual(thesis_schema.load_version(ID, 1, self.content)["thesis_version"], "thesis-0.1")
        listed = thesis_schema.catalog(self.content)["theses"]
        self.assertEqual([(item["latest_version"], item["published_on"]) for item in listed], [(2, None)])

    def test_the_fields_decide_the_schema_a_file_names(self):
        self.refused(lambda b: b.update(thesis_version="thesis-0.1"), "thesis_version")
        self.refused(lambda b: b.pop("references"), "thesis")  # 27 fields: neither schema
        with_parts = thesis_fakes.changed(self.v1, lambda b: b.update(thesis_chain_fakes.parts()))
        self.write([with_parts])
        with self.assertRaises(ThesisRefused) as caught:  # thesis-0.1 named on a file carrying the new parts
            thesis_schema.load_version(ID, 1, self.content)
        self.assertIn("(thesis_version", str(caught.exception))

    def test_a_later_version_does_not_go_back_to_thesis_0_1(self):
        v3 = thesis_fakes.changed(self.v1, lambda b: b.update(
            version=3, previous_version=2, prepared_on=thesis_chain_fakes.V2_ON,
            log=self.v2["log"] + [{"date": thesis_chain_fakes.V2_ON, "kind": "note", "refs": [],
                                   "text": "Synthetic: back to the earlier schema."}]))
        self.write([self.v1, self.v2, v3], ["2026-11-02", thesis_chain_fakes.V2_ON, None])
        with self.assertRaises(ThesisRefused) as caught:
            thesis_schema.load_version(ID, 3, self.content)
        self.assertIn("(thesis_version: a later version does not go back", str(caught.exception))

    def test_the_table_has_twenty_five_cells_stage_by_stage(self):
        self.refused(lambda b: b["chain"]["cells"].pop(), "chain.cells")
        self.refused(lambda b: b["chain"]["cells"].append(b["chain"]["cells"][0]), "chain.cells")
        self.refused(lambda b: b["chain"]["cells"].reverse(), "chain.cells[0]")
        self.refused(lambda b: b["chain"]["cells"][1].update(question="quantity"), "chain.cells[1]")
        self.refused(lambda b: b["chain"]["cells"][0].update(coverage="partly"),
                     "chain.cells[cell-mining-quantity].coverage")
        self.refused(lambda b: b["chain"].update(plain="Synthetic: 25 cells."), "chain.plain")

    def test_a_covered_cell_cites_something_and_states_period_and_scope_from_it(self):
        where = "chain.cells[cell-mining-quantity]"
        self.refused(lambda b: cell(b, "mining", "quantity")["statement"].update(cites=[]), f"{where}.statement.cites")
        self.refused(lambda b: cell(b, "mining", "quantity").update(
            statement={"status": "not_stated", "text": "Synthetic: not stated.", "cites": []}),
            f"{where}.statement.status")
        self.refused(lambda b: cell(b, "mining", "quantity").update(period=None), f"{where}.period")
        self.refused(lambda b: cell(b, "mining", "quantity").update(period="2024"), f"{where}.period")
        self.refused(lambda b: cell(b, "mining", "quantity").update(scope="Synthetic world, 190 countries"),
                     f"{where}.scope")
        self.refused(lambda b: cell(b, "mining", "quantity").update(reason="Synthetic."), f"{where}.reason")
        self.refused(lambda b: cell(b, "mining", "quantity").update(missing="Synthetic: the rest."), f"{where}.missing")
        self.refused(lambda b: cell(b, "mining", "quantity")["statement"].update(
            text="Synthetic world mine production was 23,301 kt in 2025."), f"{where}.statement.text")
        self.refused(lambda b: cell(b, "mining", "quantity").update(scope="Synthetic world: buy"), f"{where}.scope")
        # The period may name its source's edition text (here the report's year), never another figure.
        loaded = self.load()
        self.assertEqual(cell(loaded, "end-use", "control")["period"], "As of the synthetic 2021 report")

    def test_a_cell_that_is_not_covered_gives_its_reason_and_nothing_else(self):
        where = "chain.cells[cell-concentrate-quantity]"
        self.refused(lambda b: cell(b, "concentrate", "quantity").update(reason=None), f"{where}.reason")
        self.refused(lambda b: cell(b, "concentrate", "quantity").update(reason="Synthetic: none since 2024."),
                     f"{where}.reason")
        self.refused(lambda b: cell(b, "concentrate", "quantity").update(period="2025"), f"{where}.period")
        self.refused(lambda b: cell(b, "concentrate", "quantity").update(
            statement={"status": "stated", "text": "Synthetic.", "cites": ["usgs26-mine-2025"]}),
            f"{where}.statement")
        self.refused(lambda b: cell(b, "concentrate", "quantity").update(missing="Synthetic: all of it."),
                     f"{where}.missing")

    def test_a_partial_cell_states_what_was_measured_and_what_is_missing(self):
        where = "chain.cells[cell-end-use-price]"
        loaded = cell(self.load(), "end-use", "price")
        self.assertEqual((loaded["coverage"], loaded["missing"], loaded["reason"]),
                         ("partial", thesis_chain_fakes.MISSING, None))
        self.refused(lambda b: cell(b, "end-use", "price").update(missing=None), f"{where}.missing")
        self.refused(lambda b: cell(b, "end-use", "price").update(missing="Synthetic: the other 12 makers."),
                     f"{where}.missing")
        self.refused(lambda b: cell(b, "end-use", "price").update(missing="Synthetic: a view that prices rise."),
                     f"{where}.missing")
        self.refused(lambda b: cell(b, "end-use", "price").update(reason="Synthetic."), f"{where}.reason")
        self.refused(lambda b: cell(b, "end-use", "price")["statement"].update(cites=[]), f"{where}.statement.cites")
        self.refused(lambda b: cell(b, "end-use", "price").update(period=None), f"{where}.period")
        self.refused(lambda b: cell(b, "end-use", "price").update(scope="One synthetic maker of 40"), f"{where}.scope")
        self.refused(lambda b: cell(b, "end-use", "price")["statement"].update(
            text="Synthetic Maker states an average selling price of $46,000 per vehicle in 2025."),
            f"{where}.statement.text")

    def test_cell_ids_share_the_version_namespace(self):
        self.refused(lambda b: b["risks"][2].update(id="cell-mining-price"), "chain.cells[cell-mining-price].id")

    def test_items_used_only_by_the_new_parts_count_as_used(self):
        figure = thesis_fakes._figure("usgs26-extra", "usgs-2026", "Synthetic world mine production", "kt", "23300",
                                      "23,300", "2025", {"row": 3, "column": "World mine production (kt)",
                                                         "label_column": "Year", "label": "2025"})

        def extra(body):
            body["figures"].append(figure)
            body["observations"]["items"][0]["statement"]["cites"].append("usgs26-extra")
            body["observations"]["items"][0]["statement"]["text"] += " Mines produced 23,300 kt in 2025."
        self.assertIn("usgs26-extra", {item["id"] for item in self.load(extra)["figures"]})
        self.refused(lambda b: b["figures"].append(figure), "figures: lists figures that no element uses")

    def test_two_readings_with_all_three_kinds_of_economic_logic(self):
        self.refused(lambda b: b["readings"]["items"].pop(), "readings.items")
        self.refused(lambda b: b["readings"]["items"].append(b["readings"]["items"][0]), "readings.items")
        first = "readings.items[reading-mine-supply]"
        self.refused(lambda b: b["readings"]["items"][0]["statement"].update(status="stated"),
                     f"{first}.statement.status")
        self.refused(lambda b: b["readings"]["items"][0]["logic"].pop(), "readings.items: the economic logic leaves")
        self.refused(lambda b: b["readings"]["items"][0]["logic"][0].update(topic="moral-hazard"),
                     f"{first}.logic[0].topic")
        self.refused(lambda b: b["readings"]["items"][0]["logic"].append(b["readings"]["items"][0]["logic"][0]),
                     f"{first}.logic")
        self.refused(lambda b: b["readings"]["items"][0]["logic"][0].update(text="Synthetic: 2 years of output."),
                     f"{first}.logic[0].text")
        self.refused(lambda b: b["readings"]["items"][0].update(weakened_by=[]), f"{first}.weakened_by")
        self.refused(lambda b: b["readings"]["items"][0]["weakened_by"][0].update(refs=["absent"]),
                     f"{first}.weakened_by[0].refs")
        self.refused(lambda b: b["readings"]["items"][0].update(id="clean-tech-demand"), "readings.items[0].id")
        self.refused(lambda b: b["readings"]["together"].update(cites=[]), "readings.together.cites")
        self.refused(lambda b: b["readings"]["together"].update(status="stated"), "readings.together.status")

    def test_observations_are_dated_source_statements(self):
        where = "observations.items[obs-price]"
        self.refused(lambda b: b["observations"].update(items=[]), "observations.items")
        self.refused(lambda b: b["observations"]["items"][0]["statement"].update(status="interpretation"),
                     f"{where}.statement.status")
        self.refused(lambda b: b["observations"]["items"][0].update(as_of="October 2025"), f"{where}.as_of")
        self.refused(lambda b: b["observations"]["items"][0].update(as_of=""), f"{where}.as_of")

    def test_the_observations_say_how_far_they_reach_from_the_evidence(self):
        where = "observations.through"
        self.assertEqual(self.load()["observations"]["through"]["text"], thesis_chain_fakes.THROUGH)
        self.refused(lambda b: b["observations"].pop("through"), "observations")
        self.refused(lambda b: b["observations"]["through"].update(cites=[]), f"{where}.cites")
        self.refused(lambda b: b["observations"]["through"].update(status="stated"), f"{where}.status")
        # The day named is the latest edition date of what the observations cite (here 2 November 2026), stated so.
        self.refused(lambda b: b["observations"]["through"].update(
            text="Synthetic: the saved observations reach October 2026."), f"{where}.text")
        self.refused(lambda b: b["observations"]["through"].update(
            text="Synthetic: the saved observations reach 3 November 2026."), f"{where}.text")
        self.refused(lambda b: b["observations"]["through"].update(
            text="Synthetic: the saved observations reach 2 November 2026, with a peak in 2025."), f"{where}.text")
        # It speaks only for the observations: an item none of them cites is refused.
        self.refused(lambda b: b["observations"]["through"]["cites"].append("usgs26-mine-2025"), f"{where}.cites")

    def test_links_shown_apart_from_the_observations_are_checked_links(self):
        where = "observations.separate"
        self.assertEqual(self.load()["observations"]["separate"], ["synthetic-balance-link"])
        self.assertEqual(self.load(lambda b: b["observations"].update(separate=[]))["observations"]["separate"], [])
        for value in (["absent"], ["synthetic-not-used"], ["synthetic-balance-link"] * 2, "synthetic-balance-link"):
            with self.subTest(separate=value):
                self.refused(lambda b, value=value: b["observations"].update(separate=value), where)

    def test_a_reference_note_needs_a_check_and_states_no_quantity(self):
        where = "references[synthetic-balance-link]"
        self.refused(lambda b: reference(b, "synthetic-balance-link").update(checked=None), f"{where}.note")
        self.refused(lambda b: reference(b, "synthetic-balance-link").update(
            note="Synthetic Study Group forecasts a surplus of 104 kt in 2026."), f"{where}.note")
        self.refused(lambda b: reference(b, "synthetic-balance-link").update(
            note="Synthetic Study Group expects higher prices in 2026."), f"{where}.note")
        self.refused(lambda b: reference(b, "synthetic-balance-link").update(
            note="Synthetic Study Group says buy in 2026."), f"{where}.note")
        self.refused(lambda b: reference(b, "synthetic-balance-link").update(years=["2026"]), f"{where}.scope")
        self.refused(lambda b: reference(b, "synthetic-balance-link")["checked"].update(on="2026-12-31"),
                     f"{where}.checked.on")
        self.refused(lambda b: reference(b, "synthetic-balance-link")["checked"].update(sha256="abc"),
                     f"{where}.checked.sha256")
        self.refused(lambda b: reference(b, "synthetic-balance-link").update(url="http://example.org/x"),
                     f"{where}.url")
        self.refused(lambda b: reference(b, "synthetic-balance-link").update(cells=["mining.quality"]),
                     f"{where}.cells")
        self.refused(lambda b: reference(b, "synthetic-balance-link")["contrast"].update(cites=[]),
                     f"{where}.contrast.cites")
        # A link whose original could not be checked keeps its direction open: no note.
        loaded = self.load()
        self.assertIsNone(reference(loaded, "synthetic-unchecked-link")["note"])

    def test_a_source_not_used_carries_only_its_reason(self):
        where = "references[synthetic-not-used]"
        for key, value in (("note", "Synthetic Research forecasts a surplus."),
                           ("checked", {"on": "2026-11-16", "what": "Synthetic", "sha256": "a" * 64}),
                           ("contrast", {"status": "interpretation", "text": "Synthetic.",
                                         "cites": ["iea26-demand-2030"]})):
            with self.subTest(key=key):
                self.refused(lambda b, key=key, value=value: reference(b, "synthetic-not-used").update({key: value}),
                             f"{where}.{key}")
        self.refused(lambda b: reference(b, "synthetic-not-used").update(use="maybe"), f"{where}.use")
        self.refused(lambda b: reference(b, "synthetic-not-used").update(reason="Synthetic: refused in 2026."),
                     f"{where}.reason")


if __name__ == "__main__":
    unittest.main()
