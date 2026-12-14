"""thesis-view-0.2 (thesis_chain_view through thesis_view and the API): a thesis-0.2 version's own parts as served,
each covered cell, reading, together statement, observation and contrast checked against the retained sources like any
other element, and version 1 served exactly as before. Runs on the SYNTHETIC sources and versions
(tests/thesis_fakes.py, tests/thesis_chain_fakes.py) in temporary folders. The frontend fixtures
frontend/tests/fixtures/thesis-v2-*.json are written with SECOND_ORDER_WRITE_FRONTEND_FIXTURES=1 and compared by parsed
JSON otherwise.
"""
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from fastapi.testclient import TestClient

import thesis_chain_fakes
import thesis_fakes
from second_order import thesis_sources, thesis_view
from second_order.api import create_app

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "frontend" / "tests" / "fixtures"
WRITE_FIXTURES = "SECOND_ORDER_WRITE_FRONTEND_FIXTURES"
ID = thesis_fakes.THESIS_ID
PUBLISHED = ["2026-11-02", None]
COVERED = {"cell-mining-quantity": "usgs-2026", "cell-mining-control": "sec-producer-2025",
           "cell-smelting-refining-price": "worldbank", "cell-end-use-quantity": "iea-2026",
           "cell-end-use-price": "sec-maker-2025", "cell-end-use-control": "iea-2021"}  # end-use price is partial.
NEW_ELEMENTS = [*COVERED, "reading-mine-supply", "reading-smelting-capacity", "readings-together", "obs-price",
                "observations-through", "reference-synthetic-balance-link"]
CELL_FRAME = {"id", "stage", "question", "coverage", "reason", "missing"}
CHECK = {"items", "sources", "state", "problems", "not_found"}


def parts_of(body: dict) -> list[dict]:
    """The new parts' elements in reply order, as the frontend counts them."""
    return [*(cell for cell in body["chain"]["cells"] if cell["coverage"] != "not_covered"),
            *body["readings"]["items"], body["readings"]["together"], *body["observations"]["items"],
            body["observations"]["through"],
            *(item["contrast"] for item in body["references"] if item["contrast"] is not None)]


class ChainFolders(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="second-order-thesis-chain-view-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        thesis_sources._MEMO.clear()
        self.sources = thesis_fakes.write_sources(self.root / "sources")
        self.content = self.root / "content"
        self.v1 = thesis_fakes.thesis_v1(self.sources)
        thesis_fakes.write_theses(self.content, [self.v1, thesis_chain_fakes.chain_v2(self.v1, self.sources)],
                                  PUBLISHED)

    def view(self, version: int | None = None) -> dict:
        return thesis_view.view(ID, version, self.content, self.sources)


class ChainViewTests(ChainFolders):
    def test_every_part_is_served_and_available_with_every_source(self):
        body = self.view()
        self.assertEqual((body["view_version"], body["thesis_version"], body["version"], body["draft"]),
                         ("thesis-view-0.2", "thesis-0.2", 2, True))
        chain = body["chain"]
        self.assertEqual([item["id"] for item in chain["stages"]],
                         ["mining", "concentrate", "smelting-refining", "semis", "end-use"])
        self.assertEqual([item["label"] for item in chain["questions"]],
                         ["Quantity", "Price at this stage", "Who controls it", "Short-run rigidity", "Inventories"])
        self.assertEqual(len(chain["cells"]), 25)
        for cell in chain["cells"]:
            with self.subTest(cell=cell["id"]):
                if cell["id"] in COVERED:
                    self.assertEqual(set(cell), CELL_FRAME | CHECK | {"statement", "period", "scope"})
                    self.assertEqual((cell["state"], cell["sources"], cell["reason"]),
                                     ("available", [COVERED[cell["id"]]], None))
                    partial = cell["id"] == "cell-end-use-price"
                    self.assertEqual((cell["coverage"], cell["missing"]),
                                     ("partial", thesis_chain_fakes.MISSING) if partial else ("covered", None))
                else:
                    self.assertEqual(set(cell), CELL_FRAME)
                    self.assertEqual((cell["coverage"], cell["reason"], cell["missing"]),
                                     ("not_covered", thesis_chain_fakes.NOT_COVERED, None))
        self.assertEqual(set(chain["coverage_labels"]), {"covered", "partial", "not_covered"})
        self.assertTrue(chain["coverage_labels"]["partial"].startswith("Partial: "))
        mining = chain["cells"][0]
        self.assertEqual((mining["period"], mining["scope"], mining["statement"]["figures"][0]["as_shown"],
                          mining["statement"]["figures"][0]["unit"]), ("2025", "Synthetic world", "23,300", "kt"))
        observations = body["observations"]
        self.assertEqual(set(observations), {"plain", "items", "through", "separate"})
        self.assertEqual((observations["through"]["statement"]["text"], observations["separate"]),
                         (thesis_chain_fakes.THROUGH, ["synthetic-balance-link"]))
        self.assertEqual([item["state"] for item in parts_of(body)], ["available"] * len(NEW_ELEMENTS))
        self.assertEqual([item["id"] for item in parts_of(body)], NEW_ELEMENTS)
        readings = body["readings"]
        self.assertEqual(readings["logic_label"], "Economic logic: reasoning, not a statement any source makes")
        self.assertEqual(readings["items"][0]["logic"][0]["topic"], "supply-rigidity")
        self.assertEqual(readings["items"][0]["weakened_by"][0]["refs"], ["mine-output-rising"])
        link, unchecked, unused = body["references"]
        self.assertEqual((link["note"], link["checked"]["sha256"], link["contrast"]["state"]),
                         ("Synthetic Study Group forecasts a surplus in 2026 and in 2027.", "a" * 64, "available"))
        self.assertEqual((unchecked["note"], unchecked["checked"], unchecked["contrast"]), (None, None, None))
        self.assertEqual((unused["use"], unused["reason"]),
                         ("not_used", "Synthetic: no permission to retain it was given."))
        self.assertEqual(body["counts"]["elements"], {"available": 18 + len(NEW_ELEMENTS), "needs_revalidation": 0,
                                                      "unavailable": 0})

    def test_a_missing_source_withholds_only_the_parts_that_cite_it(self):
        shutil.rmtree(self.sources / "usgs-2026")
        body = self.view()
        states = {item["id"]: item["state"] for item in parts_of(body)}
        self.assertEqual({name for name, state in states.items() if state != "available"},
                         {"cell-mining-quantity", "reading-mine-supply"})
        cell = body["chain"]["cells"][0]
        self.assertEqual((cell["state"], cell["statement"], cell["period"], cell["scope"]),
                         ("unavailable", None, None, None))
        self.assertTrue(cell["problems"][0].startswith("usgs-2026: "))
        reading = body["readings"]["items"][0]
        self.assertEqual((reading["state"], reading["statement"], reading["title"]),
                         ("unavailable", None, "Synthetic constrained mine supply"))  # A title without a digit stays.
        self.assertEqual(reading["logic"][0]["topic"], "supply-rigidity")  # Reasoning cites nothing and stays.
        self.assertEqual(body["chain"]["cells"][1]["reason"], thesis_chain_fakes.NOT_COVERED)  # Never withheld.

    def test_a_withheld_partial_cell_still_says_what_is_missing(self):
        shutil.rmtree(self.sources / "sec-maker-2025")
        body = self.view()
        cell = next(item for item in body["chain"]["cells"] if item["id"] == "cell-end-use-price")
        self.assertEqual((cell["coverage"], cell["state"], cell["statement"], cell["period"], cell["scope"]),
                         ("partial", "unavailable", None, None, None))
        self.assertEqual(cell["missing"], thesis_chain_fakes.MISSING)  # Author text without figures: always shown.

    def test_a_changed_source_withholds_the_parts_that_cite_it_for_revalidation(self):
        pink = self.sources / "worldbank" / "pink.xlsx"
        pink.write_bytes(pink.read_bytes() + b"\0")
        body = self.view()
        states = {item["id"]: item["state"] for item in parts_of(body)}
        self.assertEqual({name for name, state in states.items() if state != "available"},
                         {"cell-smelting-refining-price", "obs-price", "observations-through"})
        observation = body["observations"]["items"][0]
        self.assertEqual((observation["state"], observation["as_of"], observation["statement"]),
                         ("needs_revalidation", None, None))
        through = body["observations"]["through"]
        self.assertEqual((through["id"], through["state"], through["statement"]),
                         ("observations-through", "needs_revalidation", None))
        self.assertEqual(body["observations"]["separate"], ["synthetic-balance-link"])  # A link is never read.

    def test_version_1_is_served_as_before_beside_a_thesis_0_2_version(self):
        beside = self.view(1)
        alone_content = self.root / "alone"
        thesis_fakes.write_theses(alone_content, [self.v1], PUBLISHED[:1])
        alone = thesis_view.view(ID, 1, alone_content, self.sources)
        self.assertEqual(beside["view_version"], "thesis-view-0.1")
        self.assertFalse({"chain", "readings", "observations", "references"} & set(beside))
        self.assertEqual({key: value for key, value in beside.items() if key != "versions"},
                         {key: value for key, value in alone.items() if key != "versions"})


class ChainFixtureTests(ChainFolders):
    def app(self) -> TestClient:
        return TestClient(create_app(self.root / "prepared", None, self.root / "drafts", self.root / "reviews",
                                     self.root / "intake", self.root / "attempts", inbox=self.root / "inbox",
                                     triage=self.root / "triage", links=self.root / "links",
                                     market=self.root / "market", related_records=self.root / "related",
                                     enrichment_sources=self.root / "es", snapshot_sources=self.root / "snap",
                                     snapshot_index=self.root / "index", theses=self.content,
                                     thesis_sources_dir=self.sources), base_url="http://127.0.0.1:8137")

    def get(self) -> dict:
        thesis_sources._MEMO.clear()
        with self.app() as client:
            response = client.get(f"/api/theses/{ID}")
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_served_replies_match_the_committed_frontend_fixtures(self):
        served = {"thesis-v2-available.json": self.get()}
        pink = self.sources / "worldbank" / "pink.xlsx"
        pink.write_bytes(pink.read_bytes() + b"\0")
        served["thesis-v2-revalidation.json"] = self.get()
        shutil.rmtree(self.sources / "usgs-2026")
        served["thesis-v2-withheld.json"] = self.get()
        for name, body in served.items():
            path = FIXTURES / name
            if os.environ.get(WRITE_FIXTURES) == "1":
                path.write_bytes((json.dumps(body, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
            with self.subTest(fixture=name):
                self.assertEqual(json.loads(path.read_text(encoding="utf-8")), body,
                                 f"{name} is stale; regenerate it with {WRITE_FIXTURES}=1")


if __name__ == "__main__":
    unittest.main()
