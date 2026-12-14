"""The thesis routes (thesis_api): reads only, no outside request, no POST, and the replies the frontend validator is
tested against, captured from the SYNTHETIC sources and versions (tests/thesis_fakes.py) in temporary folders.
Fixtures are written with SECOND_ORDER_WRITE_FRONTEND_FIXTURES=1 and compared by parsed JSON otherwise.

The committed copper thesis (content/theses/copper) is checked as content only in the default run; one opt-in class
(SECOND_ORDER_THESIS_SOURCES=<the retained data/sector-sources/copper folder>) checks it against the real retained
sources, read-only.
"""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import thesis_fakes
from second_order import event_inbox, headline_triage, thesis_schema, thesis_sources, thesis_view, thesis_workbook
from second_order.api import create_app

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "frontend" / "tests" / "fixtures"
WRITE_FIXTURES = "SECOND_ORDER_WRITE_FRONTEND_FIXTURES"
BASE = "http://127.0.0.1:8137"
ID = thesis_fakes.THESIS_ID
PUBLISHED = ["2026-11-02", "2026-11-16"]


def tree(folder: Path) -> dict:
    return {path.relative_to(folder).as_posix(): (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns)
            for path in sorted(folder.rglob("*")) if path.is_file()} if folder.exists() else {}


class Folders(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="second-order-thesis-api-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.sources = thesis_fakes.write_sources(self.root / "sources")
        self.content = self.root / "content"
        v1 = thesis_fakes.thesis_v1(self.sources)
        thesis_fakes.write_theses(self.content, [v1, thesis_fakes.thesis_v2(v1, self.sources)], PUBLISHED)

    def app(self, sources: Path | None = None, content: Path | None = None) -> TestClient:
        return TestClient(create_app(self.root / "prepared", None, self.root / "drafts", self.root / "reviews",
                                     self.root / "intake", self.root / "attempts", inbox=self.root / "inbox",
                                     triage=self.root / "triage", links=self.root / "links",
                                     market=self.root / "market", related_records=self.root / "related",
                                     enrichment_sources=self.root / "es", snapshot_sources=self.root / "snap",
                                     snapshot_index=self.root / "index", theses=content or self.content,
                                     thesis_sources_dir=sources or self.sources), base_url=BASE)


class ApiTests(Folders):
    def test_reading_writes_nothing_and_makes_no_outside_request_or_model_call(self):
        calls = []
        connect = socket.socket.connect

        def local_only(sock, address):
            if not (isinstance(address, tuple) and address[0] in ("127.0.0.1", "::1", "localhost")):
                calls.append(("connect", address))
                raise AssertionError("an outside connection was attempted")
            return connect(sock, address)

        def counted(name):
            def call(*args, **kwargs):
                calls.append((name, None))
                raise AssertionError(f"{name} was called")
            return call
        watched = [self.root / "sources", self.root / "content", ROOT / "content", FIXTURES]
        before = [tree(folder) for folder in watched]
        with patch("socket.socket.connect", local_only), patch("socket.getaddrinfo", counted("name lookup")), \
                patch.object(event_inbox.FeedFetcher, "fetch", counted("feed fetch")), \
                patch.object(headline_triage, "build_request", counted("model request")), \
                patch("second_order.triage_flow.dispatch", counted("triage dispatch")):
            with self.app() as client:
                first = client.get(f"/api/theses/{ID}")
                again = client.get(f"/api/theses/{ID}")
                old = client.get(f"/api/theses/{ID}/versions/1")
                listed = client.get("/api/theses")
        self.assertEqual(calls, [])
        self.assertEqual([r.status_code for r in (first, again, old, listed)], [200, 200, 200, 200])
        self.assertEqual(first.json(), again.json())
        self.assertEqual((first.json()["version"], old.json()["version"]), (2, 1))
        self.assertIs(first.json()["provider_called"], False)
        self.assertIs(listed.json()["provider_called"], False)
        self.assertEqual([tree(folder) for folder in watched], before)
        self.assertFalse((self.root / "inbox").exists())

    def test_the_catalog_lists_the_latest_versions_from_content_alone(self):
        shutil.rmtree(self.sources)  # No retained source is needed to list the theses.
        with self.app() as client:
            catalog = client.get("/api/theses").json()
        self.assertEqual(catalog["view_version"], thesis_schema.CATALOG_VERSION)
        self.assertEqual([(item["id"], item["latest_version"], item["href"]) for item in catalog["theses"]],
                         [(ID, 2, f"/theses/{ID}")])

    def test_unknown_or_malformed_routes_are_not_found(self):
        with self.app() as client:
            for path in ("/api/theses/x", "/api/theses/Bad_Id", "/api/theses/x/versions/1",
                         f"/api/theses/{ID}/versions/0", f"/api/theses/{ID}/versions/01",
                         f"/api/theses/{ID}/versions/a", f"/api/theses/{ID}/versions/-1",
                         f"/api/theses/{ID}/versions/10000", f"/api/theses/{ID}/versions/3",
                         f"/api/theses/{ID}/versions/1.0", f"/api/theses/{ID}/versions/1٣", f"/api/theses/{ID}/versions/%20"):
                with self.subTest(path=path):
                    self.assertEqual(client.get(path).status_code, 404)
            self.assertEqual(client.get(f"/api/theses/{ID}/versions/0").json()["detail"],
                             "This thesis has no such version")

    def test_there_is_no_post(self):
        with self.app() as client:
            for path in ("/api/theses", f"/api/theses/{ID}", f"/api/theses/{ID}/versions/1"):
                for method in ("post", "put", "delete", "patch"):
                    with self.subTest(path=path, method=method):
                        self.assertEqual(getattr(client, method)(path).status_code, 405)
        routes = [route for route in self.app().app.routes if getattr(route, "path", "").startswith("/api/theses")
                  and "/event-chains" not in route.path  # The owner's event-chain records have their own routes,
                  and "/copper/research" not in route.path  # and so have the copper research view and the notes,
                  and "/copper/decision-sheet" not in route.path]  # and the read-only decision sheet.
        self.assertEqual([(route.path, route.methods) for route in routes],
                         [("/api/theses", {"GET"}), ("/api/theses/{thesis_id}", {"GET"}),
                          ("/api/theses/{thesis_id}/versions/{version}", {"GET"})])

    def test_an_unreadable_record_is_a_500_naming_only_its_type(self):
        with self.app() as client, patch("second_order.thesis_view.view", side_effect=PermissionError("secret path")):
            reply = client.get(f"/api/theses/{ID}")
        self.assertEqual((reply.status_code, reply.json()["detail"]),
                         (500, "The local records could not be read (PermissionError)"))

    def test_served_replies_match_the_committed_frontend_fixtures(self):
        def get(client, path):
            reply = client.get(path)
            self.assertEqual(reply.status_code, 200, path)
            return reply.json()
        served = {}
        with self.app() as client:  # Every source present: version 2 (published) and version 1.
            served["thesis-available.json"] = get(client, f"/api/theses/{ID}")
            served["thesis-version-1.json"] = get(client, f"/api/theses/{ID}/versions/1")
            served["thesis-catalog.json"] = get(client, "/api/theses")
        drafts = self.root / "draft-content"  # Version 1 published and version 2 a draft (published_on null).
        v1 = thesis_fakes.thesis_v1(self.sources)
        thesis_fakes.write_theses(drafts, [v1, thesis_fakes.thesis_v2(v1, self.sources)], [PUBLISHED[0], None])
        with self.app(content=drafts) as client:
            served["thesis-draft.json"] = get(client, f"/api/theses/{ID}")
        # Two kinds of revalidation: the maker's paragraph 5 is edited and re-recorded (its bytes match the record, the
        # cited figure is no longer found there), and the IEA workbook's bytes change after they were recorded.
        changed, edited = self.root / "changed", self.root / "changed-content"
        shutil.copytree(self.sources, changed)
        thesis_fakes.retain(changed, "sec-maker-2025", thesis_fakes.maker_html().replace(b"210,000", b"220,000"))
        v1 = thesis_fakes.thesis_v1(changed)
        thesis_fakes.write_theses(edited, [v1, thesis_fakes.thesis_v2(v1, changed)], PUBLISHED)
        dataset = changed / "iea-2026" / "dataset.xlsx"
        dataset.write_bytes(dataset.read_bytes() + b"\0")
        with self.app(changed, edited) as client:
            served["thesis-revalidation.json"] = get(client, f"/api/theses/{ID}")
        empty = self.root / "empty"  # A machine with no retained source at all.
        empty.mkdir()
        with self.app(empty) as client:
            served["thesis-unavailable.json"] = get(client, f"/api/theses/{ID}")
        counts = {name: body["counts"] for name, body in served.items() if "counts" in body}
        self.assertEqual(counts["thesis-available.json"]["elements"], {"available": 18, "needs_revalidation": 0,
                                                                       "unavailable": 0})
        self.assertEqual(counts["thesis-revalidation.json"]["elements"],
                         {"available": 8, "needs_revalidation": 10, "unavailable": 0})
        self.assertEqual(counts["thesis-revalidation.json"]["sources"], {"verified": 8, "changed": 1, "missing": 0})
        draft = served["thesis-draft.json"]
        self.assertEqual((draft["version"], draft["draft"], draft["published_on"], draft["counts"]["elements"]),
                         (2, True, None, {"available": 18, "needs_revalidation": 0, "unavailable": 0}))
        self.assertEqual([item["published_on"] for item in draft["versions"]], [PUBLISHED[0], None])
        revalidation = served["thesis-revalidation.json"]
        every = [revalidation["view"], *revalidation["balance"]["tables"], *revalidation["differs"],
                 *revalidation["reasons"], *revalidation["risks"], *revalidation["conditions"],
                 *revalidation["exposure"]["movers"], *revalidation["exposure"]["moved"], revalidation["price_record"]]
        states = {item["id"]: item["state"] for item in revalidation["sources"]}
        # Both kinds are present: an element not found where cited whose sources all verify, and one on a changed source.
        self.assertTrue([e for e in every if e["not_found"] and {states[s] for s in e["sources"]} == {"verified"}])
        self.assertTrue([e for e in every if "changed" in {states[s] for s in e["sources"]}])
        self.assertEqual(counts["thesis-unavailable.json"]["elements"],
                         {"available": 0, "needs_revalidation": 0, "unavailable": 18})
        for name, body in served.items():
            text = json.dumps(body, ensure_ascii=False)
            self.assertNotIn(str(self.root), text, name)
            self.assertNotIn("second-order-thesis-api", text, name)
            path = FIXTURES / name
            if os.environ.get(WRITE_FIXTURES) == "1":
                path.write_bytes((json.dumps(body, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
            else:
                self.assertEqual(body, json.loads(path.read_text(encoding="utf-8")),
                                 f"{name} is stale; regenerate it with {WRITE_FIXTURES}=1 python -m unittest discover "
                                 "-s tests -p test_thesis_api.py")


# ---------------------------------------------------------------- the committed copper thesis (Task 11)

COPPER = "copper"
REAL_SOURCES = "SECOND_ORDER_THESIS_SOURCES"  # Explicit opt-in: the retained data/sector-sources/copper folder.


# R16: the edition dates the publishers state, and where (stated here, independently of v1.json).
EDITION_DATES = {
    "iea-dataset-2026": "2026-01-01",       # year only: "2026" in the publisher's file name; no month or day stated
    "usgs-csv-2026": "2026-02-06",          # data release publication date (copper-usgs-csv-01 plan, editions[0])
    "usgs-2026": "2026-02-01",              # chapter footer: "Mineral Commodity Summaries, February 2026"
    "usgs-2025": "2025-01-01",              # chapter footer: "Mineral Commodity Summaries, January 2025"
    "worldbank-cmo-2026-10": "2026-10-01",  # page header: "Commodity Markets Outlook | October 2026"
    "sec-fcx-2025": "2026-02-13", "sec-fcx-2024": "2025-02-14",    # signature blocks
    "sec-scco-2025": "2026-02-27", "sec-scco-2024": "2025-03-03",
    "sec-mli-2025": "2026-02-25", "sec-mli-2024": "2025-02-26",
    "sec-tsla-2025": "2026-01-28", "sec-tsla-2024": "2025-01-29",
}


def every_element(body: dict) -> list[dict]:
    shown = [body["view"], *body["balance"]["tables"], *body["differs"], *body["reasons"], *body["risks"],
             *body["conditions"], *body["exposure"]["movers"], *body["exposure"]["moved"], body["price_record"]]
    if "chain" in body:  # thesis-view-0.2: the covered and partial cells, readings, together, observations, the line
        # saying how far they reach and the contrasts.
        shown += [*(cell for cell in body["chain"]["cells"] if cell["coverage"] != "not_covered"),
                  *body["readings"]["items"], body["readings"]["together"], *body["observations"]["items"],
                  body["observations"]["through"],
                  *(item["contrast"] for item in body["references"] if item["contrast"] is not None)]
    return shown


class CommittedContentTests(unittest.TestCase):
    """The committed content/theses/copper files, read as content only (default run: no retained source is read)."""

    def test_the_committed_thesis_is_valid_and_matches_its_index(self):
        index = thesis_schema.load_index(COPPER)
        self.assertEqual([(entry["version"], entry["file"], entry["published_on"]) for entry in index["versions"]],
                         [(1, "v1.json", "2026-11-03"), (2, "v2.json", None)])  # v1 published at Checkpoint 2 (the
        # owner approved); v2 a draft for the owner's review (CommittedVersionTwoTests).
        thesis = thesis_schema.load_version(COPPER, 1)  # Checks the file, its canonical SHA-256 and every section.
        self.assertEqual((thesis["id"], thesis["version"], thesis["opened_on"], thesis["prepared_on"]),
                         (COPPER, 1, "2026-11-03", "2026-11-03"))
        listed = [item for item in thesis_schema.catalog()["theses"] if item["id"] == COPPER]
        self.assertEqual([(item["latest_version"], item["published_on"]) for item in listed], [(2, None)])
        # The content minimums of the plan's Task 11, as far as the retained sources allow (see the task report).
        # No table computes a gap: no retained publication gives both sides on one world basis, and the United States
        # refined table is context, met by trade and stocks (controller ruling, fix round 2). That minimum reads short.
        tables = thesis["balance"]["tables"]
        self.assertEqual([(table["id"], table["gap"]) for table in tables],
                         [("balance-iea", "not_computed"), ("us-refined-context", "not_computed")])
        self.assertGreaterEqual(len(thesis["differs"]), 1)
        self.assertTrue(3 <= len(thesis["reasons"]) <= 5)
        self.assertGreaterEqual(len(thesis["risks"]), 3)
        self.assertTrue(any(risk["measure"] is None for risk in thesis["risks"]))
        self.assertGreaterEqual(len(thesis["conditions"]), 1)
        self.assertGreaterEqual(len(thesis["exposure"]["movers"]), 2)
        moved = thesis["exposure"]["moved"]
        self.assertGreaterEqual(len(moved), 3)
        self.assertEqual({item["side"] for item in moved}, {"producer", "consumer"})
        self.assertEqual(thesis["log"][0]["kind"], "opened")
        self.assertTrue(thesis["not_claimed"])
        # No source is an IEA file flagged third-party, and the Pink Sheet copper series is not cited (decision 3).
        self.assertNotIn("worldbank-pink", {source["id"] for source in thesis["sources"]})
        self.assertNotIn("iea-2021", {source["id"] for source in thesis["sources"]})
        # The price record is the USGS producer cathode annual average, in cents per pound (ruling R18), one figure.
        figures = {figure["id"]: figure for figure in thesis["figures"]}
        record = thesis["price_record"]
        self.assertEqual((record["opening"], record["latest"]), ("usgs26-producer-price-2025",) * 2)
        self.assertEqual((figures[record["opening"]]["source"], figures[record["opening"]]["unit"]),
                         ("usgs-csv-2026", "usd_cents_per_lb"))
        self.assertNotIn("cmo-copper-2025", figures)
        # Every PDF figure and passage was read from the PDF's text layer (R17), and the provenance says so exactly.
        method = "transcribed from the PDF's text layer"
        self.assertEqual({source["transcription"]["method"] for source in thesis["sources"] if source["kind"] == "pdf"},
                         {method})
        self.assertIn(method, thesis["provenance"]["method"])
        # R16: each edition date is the day (or first day of the month or year) its publisher states.
        self.assertEqual({source["id"]: source["edition_date"] for source in thesis["sources"]}, EDITION_DATES)

    def test_without_retained_sources_nothing_is_shown_as_checked(self):
        with tempfile.TemporaryDirectory(prefix="second-order-thesis-empty-") as empty:
            body = thesis_view.view(COPPER, 1, sources_root=Path(empty))
            latest = thesis_view.view(COPPER, sources_root=Path(empty))
        for reply in (body, latest):
            elements = every_element(reply)
            self.assertEqual(reply["counts"]["sources"],
                             {"verified": 0, "changed": 0, "missing": len(reply["sources"])})
            self.assertEqual(reply["counts"]["elements"],
                             {"available": 0, "needs_revalidation": 0, "unavailable": len(elements)})
            self.assertTrue(all(element["state"] == "unavailable" and element["problems"] for element in elements))
            self.assertIsNone(reply["view"]["statement"])
            self.assertTrue(all(reason["status"] is None and reason["statement"] is None
                                for reason in reply["reasons"]))
        self.assertFalse(body["draft"])
        self.assertTrue(latest["draft"])
        self.assertEqual(len(every_element(latest)), V2_ELEMENTS)
        self.assertTrue(all(cell["reason"] for cell in latest["chain"]["cells"] if cell["coverage"] == "not_covered"))
        self.assertTrue(all(cell["missing"] for cell in latest["chain"]["cells"] if cell["coverage"] == "partial"))

    def test_the_content_names_no_contact_address(self):
        folder = thesis_schema.THESES_DIR / COPPER
        own = sorted(path.name for path in folder.iterdir() if path.is_file())
        self.assertEqual(own, ["index.json", "v1.json", "v2.json"])  # The thesis's own files; its event chains sit
        # below.
        for path in sorted(path for path in folder.rglob("*") if path.is_file()):
            with self.subTest(file=path.relative_to(folder).as_posix()):
                self.assertNotIn("@", path.read_text(encoding="utf-8"))


# Copper version 2 (thesis-0.2, a draft): stated here, independently of v2.json.
V1_FILE_SHA = "62003ff7840516b255dcb2fdf9f77043fe48973935de0cf7051d0c6eec7478c9"  # v1.json's bytes, LF, as committed.
V1_CANONICAL_SHA = "4893928f936d3dd3a75ffb37238526d69c809131c72351f938b134d2249e956f"  # Its index entry.
COMMENTARY = "iea-commentary-2026-03"
# The coverage map, under the owner's test of 2026-12-06: covered when the evidence answers the question for the whole
# stage, partial when only for one company, one country or part of the question, not covered when no retained source
# answers it. Each covered or partial cell with the sources its items come from.
COVERAGE = {
    ("mining", "quantity"): {"usgs-csv-2026"},
    ("mining", "rigidity"): {COMMENTARY, "usgs-2026"},
    ("concentrate", "price"): {COMMENTARY},
    ("concentrate", "control"): {COMMENTARY},
    ("concentrate", "rigidity"): {COMMENTARY},
    ("smelting-refining", "quantity"): {"usgs-csv-2026"},
    ("smelting-refining", "rigidity"): {COMMENTARY, "usgs-2026"},
    ("end-use", "quantity"): {"iea-dataset-2026"},
}
PARTIAL = {
    ("mining", "price"): {"sec-fcx-2025"},             # One producer's terms and its recorded price.
    ("mining", "control"): {"usgs-csv-2026"},          # Output by country; no owner.
    ("mining", "inventories"): {"sec-fcx-2025"},       # One producer's stockpiles (once Not covered).
    ("concentrate", "quantity"): {"sec-fcx-2025"},     # One producer's share sold as concentrate (once Not covered).
    ("smelting-refining", "price"): {COMMENTARY, "usgs-csv-2026"},  # A figure for the United States only.
    ("smelting-refining", "control"): {COMMENTARY, "usgs-csv-2026"},  # Owners named for China only.
    ("smelting-refining", "inventories"): {"usgs-csv-2026"},  # United States stocks only.
    ("semis", "quantity"): {"usgs-2026", "usgs-csv-2026"},  # United States only; refined copper used, not output.
    ("semis", "price"): {"sec-mli-2025"},              # One fabricator's pricing terms; no price is given.
    ("semis", "control"): {"sec-fcx-2025", "usgs-2026"},  # China named without a share; United States plants.
    ("semis", "inventories"): {"sec-mli-2025"},        # One fabricator's hedged copper inventory (once Not covered).
    ("end-use", "control"): {"usgs-2026"},             # United States end uses only.
    ("end-use", "rigidity"): {"sec-mli-2025", "usgs-2026"},  # Where aluminum substitutes, not how fast.
}
NOT_COVERED = {("concentrate", "inventories"), ("semis", "rigidity"), ("end-use", "price"),
               ("end-use", "inventories")}
NEW_PASSAGES = {  # The places in retained filings the reclassification of 2026-12-06 cites.
    "fcx-stockpiles-2025": ("sec-fcx-2025", 4302, "1.4 billion pounds in leach stockpiles"),
    "fcx-sales-forms-2025": ("sec-fcx-2025", 219, "43% of our mined copper was sold in concentrate"),
    "mli-inventory-futures-2025": ("sec-mli-2025", 2925, "related to copper inventory"),
}
V2_ELEMENTS = 54  # 23 kept from version 1, 21 covered or partial cells, 2 readings, together, 5 observations,
# the line saying how far they reach, and the ICSG contrast.
# The commentary's paragraphs v2 may quote: the IEA's own sentences. Never a chart caption, note or source line, and
# never a sentence the IEA attributes by a link to another publisher.
COMMENTARY_PARAGRAPHS = {154, 155, 159, 173, 174, 175, 181, 185, 186}
# The commentary is kept as a selection of those sentences (owner, 2026-12-06), never as the page: the page's SHA-256 as
# received, and the kept selection's, stated here apart.
PAGE_SHA = "6c510452e4d9310ec9c3df7b08f163fbe3ffb60184b217c4a8f84ce02e2a29b0"
PAGE_NAME = "copper-smelters-commentary.html"
SELECTION_NAME = "copper-smelters-commentary-iea-sentences.json"
SELECTION_SHA = "d7a43aa73d864ba4b7b063424f36fbd667c91fb9ae7c9652f8bd7e0a06e89d40"
# Checked absent from the kept selection itself: chart data, markup, and the third parties the page names or links.
ABSENT_FROM_SELECTION = ("wood mackenzie", "data-chart", "chart-csv", "<", ">", "bhp", "s&p", "spglobal",
                         "fastmarkets", "cnmia", "reuters", "bloomberg", "mining.com", "economies.com")
LINKED_CLAIMS = ("40% since 1991", "only 5%", "Wood Mackenzie", "by over 10%", "2 million tonnes", "emergency",
                 "physical output targets", "capacity caps")
# The parts that cite the commentary, which a missing or changed commentary withholds; nothing else is affected.
CITE_COMMENTARY = {"cell-mining-rigidity", "cell-concentrate-price", "cell-concentrate-control",
                   "cell-concentrate-rigidity", "cell-smelting-refining-price", "cell-smelting-refining-control",
                   "cell-smelting-refining-rigidity", "mine-supply-constrained", "smelting-overcapacity",
                   "readings-together", "obs-benchmark-2026", "obs-spot-terms", "obs-smelter-economics",
                   "observations-through", "reference-icsg-forecast-2026-10"}


def cells_by_key(thesis: dict) -> dict:
    return {(cell["stage"], cell["question"]): cell for cell in thesis["chain"]["cells"]}


class CommittedVersionTwoTests(unittest.TestCase):
    """Copper version 2, a thesis-0.2 draft, read as content only (default run: no retained source is read)."""

    @classmethod
    def setUpClass(cls):
        cls.v1 = thesis_schema.load_version(COPPER, 1)
        cls.v2 = thesis_schema.load_version(COPPER, 2)  # Checks the file, its hash, every part and the chain.

    def test_version_1_its_hash_and_its_index_entry_are_unchanged(self):
        folder = thesis_schema.THESES_DIR / COPPER
        raw = (folder / "v1.json").read_bytes()
        self.assertEqual(hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest(), V1_FILE_SHA)
        entry = thesis_schema.load_index(COPPER)["versions"][0]
        self.assertEqual((entry["file"], entry["sha256"], entry["published_on"]),
                         ("v1.json", V1_CANONICAL_SHA, "2026-11-03"))
        self.assertEqual(self.v1["thesis_version"], "thesis-0.1")
        with tempfile.TemporaryDirectory(prefix="second-order-thesis-empty-") as empty:
            self.assertEqual(thesis_view.view(COPPER, 1, sources_root=Path(empty))["view_version"], "thesis-view-0.1")

    def test_version_2_is_a_draft_keeping_every_evidence_id_of_version_1(self):
        v1, v2 = self.v1, self.v2
        self.assertEqual((v2["thesis_version"], v2["version"], v2["previous_version"], v2["prepared_on"]),
                         ("thesis-0.2", 2, 1, "2026-12-06"))
        for kind in ("sources", "figures", "passages"):  # The metals page, its demand text and the event chains
            with self.subTest(kind=kind):                 # read these by id.
                kept = {item["id"]: item for item in v2[kind]}
                self.assertEqual([kept.get(item["id"]) for item in v1[kind]], v1[kind])
        for key in ("title", "topic", "opened_on", "confidence", "view", "balance", "differs", "reasons", "risks",
                    "conditions", "exposure", "price_record", "plain"):
            self.assertEqual(v2[key], v1[key], key)
        self.assertEqual(v2["log"][:len(v1["log"])], v1["log"])
        self.assertEqual([(entry["date"], entry["kind"]) for entry in v2["log"][len(v1["log"]):]],
                         [("2026-12-06", "note")])
        self.assertEqual(v2["not_claimed"][:len(v1["not_claimed"])], v1["not_claimed"])
        self.assertEqual({key: v2["provenance"][key] for key in ("ai_assisted", "human_review", "research_use")},
                         {"ai_assisted": True, "human_review": "not_reviewed", "research_use": "excluded"})
        # Exchange prices stay excluded by design (docs/copper-thesis-sources.md): no LME or COMEX row is cited.
        labels = [figure["locator"].get("label", "") for figure in v2["figures"]]
        self.assertFalse([label for label in labels
                          if "London Metal Exchange" in label or "COMEX, high-grade" in label])

    def test_the_coverage_map(self):
        cells = cells_by_key(self.v2)
        self.assertEqual(len(cells), 25)
        items = {item["id"]: item for item in [*self.v2["figures"], *self.v2["passages"]]}
        for key, cell in cells.items():
            with self.subTest(cell=key):
                if key in COVERAGE or key in PARTIAL:
                    self.assertEqual(cell["coverage"], "covered" if key in COVERAGE else "partial")
                    self.assertEqual({items[name]["source"] for name in cell["statement"]["cites"]},
                                     COVERAGE.get(key) or PARTIAL[key])
                    self.assertTrue(cell["period"] and cell["scope"])
                    self.assertEqual(bool(cell["missing"]), key in PARTIAL)  # A partial cell says what is missing.
                else:
                    self.assertIn(key, NOT_COVERED)
                    self.assertEqual(cell["coverage"], "not_covered")
                    self.assertTrue(cell["reason"].startswith("No retained source states"))
        # The three counts, taken from the cells themselves, and their sum.
        counts = Counter(cell["coverage"] for cell in cells.values())
        self.assertEqual((counts["covered"], counts["partial"], counts["not_covered"]), (8, 13, 4))
        self.assertEqual(sum(counts.values()), 25)
        self.assertEqual((len(COVERAGE), len(PARTIAL), len(NOT_COVERED)), (8, 13, 4))
        # Pricing terms are not a price: the fabricator's cell says no price is given, and states no figure.
        semis_price = cells[("semis", "price")]
        self.assertIn("no price", semis_price["scope"])
        self.assertFalse(any(char.isdigit() for char in semis_price["statement"]["text"]))
        passages = {item["id"]: item for item in self.v2["passages"]}
        for name, (source, paragraph, words) in NEW_PASSAGES.items():
            with self.subTest(passage=name):
                self.assertEqual((passages[name]["source"], passages[name]["locator"]["paragraph"]), (source, paragraph))
                self.assertIn(words, passages[name]["locator"]["quote"])

    def test_the_commentary_is_kept_as_a_selection_and_only_its_own_sentences_are_quoted(self):
        source = next(item for item in self.v2["sources"] if item["id"] == COMMENTARY)
        self.assertEqual((source["kind"], source["origin"], source["approval_id"], source["attempt"],
                          source["edition_date"], source["terms"]["licence"]),
                         ("html", "selection", "copper-iea-commentary-01", 1, "2026-03-02", "CC BY 4.0"))
        self.assertEqual(source["url"], "https://www.iea.org/commentaries/copper-prices-have-hit-record-highs-but-"
                                        "smelters-face-mounting-strategic-pressures")
        # Two hashes, apart: the page as received (not kept) and the selection kept.
        self.assertEqual((source["selection"]["page_sha256"], source["selection"]["page_bytes"]), (PAGE_SHA, 296395))
        self.assertEqual((source["name"], source["sha256"], source["bytes"]), (SELECTION_NAME, SELECTION_SHA, 5459))
        self.assertEqual(source["selection"]["record"], 1)
        self.assertEqual([kept["paragraph"] for kept in source["selection"]["paragraphs"]],
                         sorted(COMMENTARY_PARAGRAPHS))
        self.assertTrue(all(kept["heading"] for kept in source["selection"]["paragraphs"]))
        self.assertIn("Kept here as a selection", source["terms"]["note"])
        quoted = [item for item in [*self.v2["figures"], *self.v2["passages"]] if item["source"] == COMMENTARY]
        self.assertTrue(quoted)
        for item in quoted:
            with self.subTest(item=item["id"]):
                self.assertIn(item["locator"]["paragraph"], COMMENTARY_PARAGRAPHS)
                self.assertFalse([claim for claim in LINKED_CLAIMS if claim in item["locator"]["quote"]])
        by_id = {item["id"]: item["locator"]["quote"] for item in quoted}
        self.assertIn("around 17 years from discovery to production", by_id["iea-cm-lead-times"])
        self.assertIn("Chilean miner Antofagasta and major Chinese smelters", by_id["iea-cm-benchmark-parties"])
        self.assertIn("gold, silver and sulphuric acid", by_id["iea-cm-byproducts"])

    def test_the_links_outside_the_retained_set(self):
        references = {item["id"]: item for item in self.v2["references"]}
        self.assertEqual(list(references), ["icsg-forecast-2026-10", "bhp-ore-grades", "spglobal-discoveries"])
        icsg = references["icsg-forecast-2026-10"]
        self.assertEqual((icsg["use"], icsg["published_on"], icsg["cells"], icsg["years"]),
                         ("link", "2026-10-14", ["smelting-refining.quantity"], ["2026", "2027"]))
        self.assertTrue(icsg["url"].startswith("https://icsg.org/download/2026-10-14-press-release-icsg-copper-"))
        self.assertEqual(icsg["note"], "ICSG forecasts a surplus of refined copper in 2026 and in 2027.")
        self.assertEqual(icsg["checked"]["sha256"],
                         "94b3400bd73acee37f7700074013f52945ce309d8a3d5623d731fd432d20311b")
        self.assertEqual(icsg["contrast"]["cites"], ["iea-cm-deficit-2035"])
        self.assertIn("by 2035", icsg["contrast"]["text"])
        bhp = references["bhp-ore-grades"]
        self.assertEqual((bhp["use"], bhp["note"], bhp["checked"], bhp["cells"]),
                         ("link", None, None, ["mining.rigidity"]))
        self.assertNotIn("40", json.dumps(bhp))  # The estimate itself is not shown.
        self.assertNotIn("40%", json.dumps(cells_by_key(self.v2)[("mining", "rigidity")]))
        spglobal = references["spglobal-discoveries"]
        self.assertEqual((spglobal["use"], spglobal["note"], spglobal["checked"], spglobal["contrast"]),
                         ("not_used", None, None, None))

    def test_the_two_readings_and_the_dated_observations(self):
        readings = self.v2["readings"]
        self.assertEqual([item["id"] for item in readings["items"]],
                         ["mine-supply-constrained", "smelting-overcapacity"])
        self.assertIn("can operate at the same time", readings["together"]["text"])
        self.assertIn("do not decide between the two readings", readings["together"]["text"])
        self.assertEqual({logic["topic"] for item in readings["items"] for logic in item["logic"]},
                         {"supply-rigidity", "scarcity-rent", "shutdown-conditions"})
        self.assertTrue(all(item["weakened_by"] for item in readings["items"]))
        observations = self.v2["observations"]["items"]
        self.assertEqual(len(observations), 5)
        self.assertTrue(all(item["as_of"] and item["statement"]["status"] == "stated" and item["statement"]["cites"]
                            for item in observations))

    def test_the_observations_say_how_far_they_reach_and_keep_the_icsg_forecast_apart(self):
        part = self.v2["observations"]
        sources = {source["id"]: source for source in self.v2["sources"]}
        items = {item["id"]: item for item in [*self.v2["figures"], *self.v2["passages"]]}
        cited = {name for item in part["items"] for name in item["statement"]["cites"]}
        # The latest edition the observations cite is the IEA commentary, printed 2 March 2026 (EDITION_DATES above
        # for the others): the line names that day.
        self.assertEqual(max(sources[items[name]["source"]]["edition_date"] for name in cited), "2026-03-02")
        self.assertIn("2 March 2026", part["through"]["text"])
        for words in ("January 2026", "since 2024", "2025 annual average", "31 December 2025"):
            self.assertIn(words, part["through"]["text"])
        self.assertTrue(set(part["through"]["cites"]) <= cited)
        # The October forecast is shown apart, as a link; it is not an observation and none cites it.
        self.assertEqual(part["separate"], ["icsg-forecast-2026-10"])
        # No claim about a peak or a later fall is added without a retained source.
        text = json.dumps(part, ensure_ascii=False)
        for word in ("September", "November", "peak"):
            self.assertNotIn(word, text)


def real_sources() -> Path:
    folder = Path(os.environ[REAL_SOURCES])
    return folder if folder.is_absolute() else ROOT / folder


# R14: each figure cited from the long-format MCS 2026 CSV, with the Country, Statistics_detail and Year its row must
# hold, and whether its Notes cell marks it "Estimated." (an estimated figure must say so in its measure or basis).
# Stated here, independently of the locators in v1.json.
US, TMT = "United States", "thousand metric tons"
USGS_CSV_2026_ROWS = {
    "usgs26-world-mine-2024": ("World total", "Mine production: rounded", "2024", False),
    "usgs26-world-mine-2025": ("World total", "Mine production: rounded", "2025", True),
    "usgs26-us-refinery-2024": (US, "Refinery production", "2024", False),
    "usgs26-us-refinery-2025": (US, "Refinery production", "2025", True),
    "usgs26-us-consumption-2024": (US, "Consumption: Reported, refined copper", "2024", False),
    "usgs26-us-consumption-2025": (US, "Consumption: Reported, refined copper", "2025", True),
    "usgs26-us-primary-2024": (US, "Production, Refinery: Primary (from ore)", "2024", False),
    "usgs26-us-primary-2025": (US, "Production, Refinery: Primary (from ore)", "2025", True),
    "usgs26-us-secondary-2024": (US, "Production, Refinery: Secondary (from scrap)", "2024", False),
    "usgs26-us-secondary-2025": (US, "Production, Refinery: Secondary (from scrap)", "2025", True),
    "usgs26-us-imports-2024": (US, "Imports for consumption: Refined", "2024", False),
    "usgs26-us-imports-2025": (US, "Imports for consumption: Refined", "2025", True),
    "usgs26-us-exports-2024": (US, "Exports: Refined", "2024", False),
    "usgs26-us-exports-2025": (US, "Exports: Refined", "2025", True),
    "usgs26-us-stocks-2024": (US, "Stocks, refined, held by U.S. producers, consumers, and metal exchanges, yearend",
                              "2024", False),
    "usgs26-us-stocks-2025": (US, "Stocks, refined, held by U.S. producers, consumers, and metal exchanges, yearend",
                              "2025", True),
    "usgs26-us-old-scrap-2024": (US, "Copper recovered from old (post-consumer) scrap", "2024", True),
    "usgs26-us-old-scrap-2025": (US, "Copper recovered from old (post-consumer) scrap", "2025", True),
    "usgs26-producer-price-2025": (US, "Price, annual average, cents per pound: U.S. producer, cathode (COMEX + premium)",
                                   "2025", True),
}
CSV_UNITS = {"kt": TMT, "usd_cents_per_lb": "cents per pound"}  # A figure's unit and the CSV's Unit cell for it.
# The IEA workbook's layout, read independently: per sheet, the header row of years, the cell naming each column
# block's scenario (None: the base year, which no scenario heads) and the cell naming each column block's mineral.
IEA_DEMAND, IEA_SUPPLY = "1 Total demand for key minerals", "2 Total supply for key minerals"
IEA_YEAR_ROW = {IEA_DEMAND: 5, IEA_SUPPLY: 4}
IEA_SCENARIO_CELL = {IEA_DEMAND: {"B": None, **{c: "D4" for c in "DEFGH"}, **{c: "J4" for c in "JKLMN"},
                                  **{c: "P4" for c in "PQRST"}},
                     IEA_SUPPLY: {c: "A2" for c in "BCDEHIJK"}}
# Each copper block runs from the row after its title to the row before the next block's title (cobalt), so a figure
# pointed at another mineral's row fails.
IEA_BLOCK = {IEA_DEMAND: {c: ("A7", "Copper", "A21", "Cobalt") for c in "BDEFGHJKLMNPQRST"},
             IEA_SUPPLY: {**{c: ("A6", "Copper - Mining", "A17", "Cobalt - Mining") for c in "BCDE"},
                          **{c: ("G6", "Copper - Refining", "G17", "Cobalt - Refining") for c in "HIJK"}}}
STATUSES = {"reasons": {"grid-demand": "strengthening", "ev-demand": "strengthening", "mine-pipeline": "strengthening",
                        "producer-plans": "strengthening", "world-mine-output": "unchanged"},
            "risks": {"aluminium-substitution": "not_tracked", "recycling": "materialising",
                      "china-construction": "not_tracked", "other-uses-fall": "unchanged"},
            "conditions": {"mine-meets-demand": "not_happened", "refinery-falls-short": "not_happened"}}
# R14 for the figures version 2 adds from the MCS 2026 CSV (stated here, independently of v2.json).
V2_CSV_ROWS = {
    "usgs26-chile-mine-2025": ("Chile", "Mine production", "2025", True),
    "usgs26-congo-mine-2025": ("Congo (Kinshasa)", "Mine production", "2025", True),
    "usgs26-peru-mine-2025": ("Peru", "Mine production", "2025", True),
    "usgs26-china-refinery-2025": ("China", "Refinery production", "2025", True),
    "usgs26-world-refinery-2025": ("World total", "Refinery production: rounded", "2025", True),
}


@unittest.skipUnless(os.environ.get(REAL_SOURCES), f"opt-in: set {REAL_SOURCES} to the retained "
                                                   "data/sector-sources/copper folder")
class RetainedSourcesTests(unittest.TestCase):
    """The committed copper thesis against the real retained sources. Read-only."""

    def setUp(self):
        self.folder = real_sources()
        self.assertTrue((self.folder / "acquisitions").is_dir(),
                        f"{REAL_SOURCES} must name the folder holding acquisitions/ and the retained files")

    def test_every_element_is_available_against_the_retained_sources(self):
        thesis_sources._MEMO.clear()
        body = thesis_view.view(COPPER, sources_root=self.folder)
        elements = every_element(body)
        self.assertEqual(body["counts"]["sources"], {"verified": len(body["sources"]), "changed": 0, "missing": 0})
        self.assertEqual(body["counts"]["elements"],
                         {"available": len(elements), "needs_revalidation": 0, "unavailable": 0},
                         [(element["id"], element["problems"]) for element in elements if element["problems"]])
        for section, expected in STATUSES.items():
            self.assertEqual({item["id"]: item["status"] for item in body[section]}, expected, section)
        thesis = thesis_schema.load_version(COPPER, 1)
        sources = {source["id"]: source for source in thesis["sources"]}
        # R14: every figure cited from the MCS 2026 CSV sits on a row of the country, statistic and year it claims.
        cited = {figure["id"]: figure for figure in thesis["figures"] if figure["source"] == "usgs-csv-2026"}
        self.assertEqual(set(cited), set(USGS_CSV_2026_ROWS))
        source = sources["usgs-csv-2026"]
        rows = thesis_sources.csv_rows((self.folder / source["folder"] / source["name"]).read_bytes(),
                                       source["encoding"])
        header = rows[0]
        for figure_id, (country, detail, year, estimated) in USGS_CSV_2026_ROWS.items():
            with self.subTest(figure=figure_id):
                figure = cited[figure_id]
                row = rows[figure["locator"]["row"] - 1]
                self.assertEqual((row[header.index("Country")], row[header.index("Statistics_detail")],
                                  row[header.index("Year")]), (country, detail, year))
                self.assertEqual(figure["year"], year)
                self.assertEqual(row[header.index("Unit")], CSV_UNITS[figure["unit"]])
                self.assertEqual(row[header.index("Notes")].startswith("Estimated."), estimated)
                if estimated:  # An estimate says so where the figure is described.
                    self.assertIn("estimate", f"{figure['measure']} {figure['basis'] or ''}".lower())
        # The IEA figures: each cell's column is headed by the figure's year and scenario, in the copper block.
        source = sources["iea-dataset-2026"]
        raw = (self.folder / source["folder"] / source["name"]).read_bytes()
        workbook, refused = thesis_workbook.read_sheets(raw, (IEA_DEMAND, IEA_SUPPLY))
        self.assertEqual(refused, {})
        for figure in (item for item in thesis["figures"] if item["source"] == "iea-dataset-2026"):
            with self.subTest(figure=figure["id"]):
                sheet, cell = figure["locator"]["sheet"], figure["locator"]["cell"]
                cells, column = workbook[sheet], cell.rstrip("0123456789")
                row = int(cell[len(column):])
                self.assertEqual(cells[f"{column}{IEA_YEAR_ROW[sheet]}"], figure["year"])
                block_cell, block, next_cell, next_block = IEA_BLOCK[sheet][column]
                self.assertEqual((cells[block_cell], cells[next_cell]), (block, next_block))
                self.assertTrue(int(block_cell[1:]) < row < int(next_cell[1:]), "outside the copper block")
                self.assertEqual(figure["unit"], "kt")
                self.assertTrue(cells["A2"].endswith("(kt)"))
                scenario_cell = IEA_SCENARIO_CELL[sheet][column]
                if sheet == IEA_SUPPLY:
                    self.assertIn(figure["scenario"], cells[scenario_cell])
                else:
                    self.assertEqual(figure["scenario"], None if scenario_cell is None else cells[scenario_cell])

    def test_reading_the_retained_sources_changes_nothing(self):
        watched = [self.folder, thesis_schema.THESES_DIR]
        before = [tree(folder) for folder in watched]
        thesis_sources._MEMO.clear()
        first = thesis_view.view(COPPER, sources_root=self.folder)
        self.assertEqual(thesis_view.view(COPPER, sources_root=self.folder), first)
        self.assertEqual([tree(folder) for folder in watched], before)

    def test_version_2_is_available_against_the_retained_sources(self):
        thesis_sources._MEMO.clear()
        body = thesis_view.view(COPPER, 2, sources_root=self.folder)
        elements = every_element(body)
        self.assertEqual(len(elements), V2_ELEMENTS)
        self.assertEqual(body["counts"]["elements"], {"available": V2_ELEMENTS, "needs_revalidation": 0,
                                                      "unavailable": 0},
                         [(element["id"], element["problems"]) for element in elements if element["problems"]])
        self.assertEqual(body["counts"]["sources"], {"verified": 14, "changed": 0, "missing": 0})
        thesis = thesis_schema.load_version(COPPER, 2)
        cited = {figure["id"]: figure for figure in thesis["figures"] if figure["source"] == "usgs-csv-2026"}
        self.assertEqual(set(cited), set(USGS_CSV_2026_ROWS) | set(V2_CSV_ROWS))
        source = next(item for item in thesis["sources"] if item["id"] == "usgs-csv-2026")
        rows = thesis_sources.csv_rows((self.folder / source["folder"] / source["name"]).read_bytes(),
                                       source["encoding"])
        header = rows[0]
        for figure_id, (country, detail, year, estimated) in V2_CSV_ROWS.items():
            with self.subTest(figure=figure_id):
                figure, row = cited[figure_id], rows[cited[figure_id]["locator"]["row"] - 1]
                self.assertEqual((row[header.index("Country")], row[header.index("Statistics_detail")],
                                  row[header.index("Year")]), (country, detail, year))
                self.assertEqual(row[header.index("Unit")], CSV_UNITS[figure["unit"]])
                self.assertEqual(row[header.index("Notes")].startswith("Estimated."), estimated)
                self.assertIn("estimate", f"{figure['measure']} {figure['basis'] or ''}".lower())

    def copy_without_the_page(self, tmp: str) -> Path:
        """A copy of the retained folder without the commentary's page: what main's data will hold."""
        copy = Path(tmp) / "copper"
        shutil.copytree(self.folder, copy)
        page = copy / COMMENTARY / PAGE_NAME
        if page.exists():
            page.unlink()
        return copy

    def test_the_kept_selection_is_clean_and_holds_every_quote(self):
        thesis = thesis_schema.load_version(COPPER, 2)
        source = next(item for item in thesis["sources"] if item["id"] == COMMENTARY)
        raw = (self.folder / COMMENTARY / SELECTION_NAME).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), SELECTION_SHA)
        text = raw.decode("utf-8")
        self.assertEqual([word for word in ABSENT_FROM_SELECTION if word in text.lower()], [])
        self.assertEqual([claim for claim in LINKED_CLAIMS if claim in text], [])
        body = json.loads(text)
        self.assertEqual(body["page"], {"sha256": PAGE_SHA, "bytes": 296395})
        self.assertEqual((body["source"]["licence"], body["source"]["date_printed"], body["source"]["url"],
                          body["source"]["authors"]),
                         ("CC BY 4.0", "02 March 2026", source["url"], ["Shobhan Dhir", "Mari Nishiumi", "Tae-Yoon Kim"]))
        self.assertTrue(body["source"]["citation"].startswith("IEA (2026), Copper prices have hit record highs"))
        self.assertIn("not the whole page", body["what"])
        kept = {item["paragraph"]: " ".join(item["sentences"]) for item in body["paragraphs"]}
        self.assertEqual(set(kept), COMMENTARY_PARAGRAPHS)
        for item in (item for item in [*thesis["figures"], *thesis["passages"]] if item["source"] == COMMENTARY):
            with self.subTest(item=item["id"]):
                self.assertIn(item["locator"]["quote"], kept[item["locator"]["paragraph"]])
        record = json.loads((self.folder / "acquisitions" / "copper-iea-commentary-01" / "selection-1.json")
                            .read_text(encoding="utf-8"))
        self.assertEqual((record["page"]["sha256"], record["selection"]["sha256"]), (PAGE_SHA, SELECTION_SHA))
        self.assertNotEqual(record["page"]["sha256"], record["selection"]["sha256"])

    def test_version_2_needs_no_page_only_its_selection(self):
        with tempfile.TemporaryDirectory(prefix="second-order-thesis-copy-") as tmp:
            copy = self.copy_without_the_page(tmp)
            thesis_sources._MEMO.clear()
            body = thesis_view.view(COPPER, 2, sources_root=copy)
        self.assertEqual(body["counts"]["elements"], {"available": V2_ELEMENTS, "needs_revalidation": 0,
                                                      "unavailable": 0})
        served = next(item for item in body["sources"] if item["id"] == COMMENTARY)
        self.assertEqual((served["state"], served["origin"], served["sha256"], served["selection"]["page_sha256"]),
                         ("verified", "selection", SELECTION_SHA, PAGE_SHA))
        self.assertIn("page itself is not kept here", served["detail"])

    def test_a_missing_or_changed_commentary_withholds_exactly_the_parts_that_cite_it(self):
        with tempfile.TemporaryDirectory(prefix="second-order-thesis-copy-") as tmp:
            copy = self.copy_without_the_page(tmp)  # Every case runs without the page, on the selection alone.
            retained = copy / COMMENTARY / SELECTION_NAME
            original = retained.read_bytes()
            records = copy / "acquisitions" / "copper-iea-commentary-01"
            for case, change, state in (
                    ("selection missing", retained.unlink, "unavailable"),
                    ("selection changed", lambda: retained.write_bytes(original + b"\n"), "needs_revalidation"),
                    ("selection record changed", ("selection-1.json", b'"n": 1', b'"n": 2'), "needs_revalidation"),
                    ("selection record missing", lambda: (records / "selection-1.json").unlink(), "unavailable"),
                    ("page record changed", ("outcome-1.json", b'"http_status": 200', b'"http_status": 203'),
                     "needs_revalidation"),
                    ("page record missing", lambda: (records / "outcome-1.json").unlink(), "unavailable")):
                with self.subTest(case=case):
                    retained.write_bytes(original)
                    kept = {name: (records / name).read_bytes() for name in ("selection-1.json", "outcome-1.json")}
                    if isinstance(change, tuple):
                        name, old, new = change
                        self.assertIn(old, kept[name])
                        (records / name).write_bytes(kept[name].replace(old, new, 1))
                    else:
                        change()
                    thesis_sources._MEMO.clear()
                    body = thesis_view.view(COPPER, 2, sources_root=copy)
                    for name, data in kept.items():
                        (records / name).write_bytes(data)
                    withheld = {element["id"]: element for element in every_element(body)
                                if element["state"] != "available"}
                    self.assertEqual(set(withheld), CITE_COMMENTARY)
                    self.assertTrue(all(element["state"] == state for element in withheld.values()))
                    self.assertTrue(all(element.get("statement") is None for element in withheld.values()))
                    self.assertEqual(body["counts"]["elements"]["available"], V2_ELEMENTS - len(CITE_COMMENTARY))
                    version_1 = thesis_view.view(COPPER, 1, sources_root=copy)  # v1 never cites the commentary.
                    self.assertEqual(version_1["counts"]["elements"]["available"], 23)
                    open_cells = [cell for cell in body["chain"]["cells"] if cell["coverage"] == "not_covered"]
                    self.assertTrue(len(open_cells) == 4 and all(cell["reason"] for cell in open_cells))
                    partial = [cell for cell in body["chain"]["cells"] if cell["coverage"] == "partial"]
                    self.assertTrue(len(partial) == 13 and all(cell["missing"] for cell in partial))  # Never withheld.


if __name__ == "__main__":
    unittest.main()
