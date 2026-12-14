"""GET /api/companies/valero: admin only, read only, the error mapping of the FCX route, unknown companies are 404.

Every test serves a SYNTHETIC Valero package from a temporary folder (valero_fakes); data/ is never read. The captured
replies (frontend/tests/fixtures/company-valero-*.json) are subsets (fixture_subset, as FCX's), compared to the producer; regenerate them with
SECOND_ORDER_WRITE_FIXTURES=1 python -m unittest discover -s tests -p test_company_valero_api.py
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import account_fakes  # noqa: E402
import valero_fakes as fakes  # noqa: E402
from test_company_research import FIXTURES, WRITE_FIXTURES, fixture_subset  # noqa: E402

from second_order import company_valero_view as cv  # noqa: E402

FCX_FIELDS = ("Freeport", "Grasberg", "Bagdad", "Cerro Verde")


class ValeroApi(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.accounts = account_fakes.World(self.root / "accounts")
        self.research, self.documents = fakes.synthetic_package(self.root / "verified")

    def client(self, user, research=None, documents=None):
        return self.accounts.client(user, valero_research_dir=research or self.research,
                                    valero_sources_dir=documents or self.documents)

    def test_admin_reads_the_view(self):
        reply = self.client("admin").get("/api/companies/valero")
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(reply.json(), cv.view(self.research, self.documents))
        self.assertEqual(reply.json()["company"], "valero")

    def test_a_reader_is_refused(self):
        reply = self.client("reader-a").get("/api/companies/valero")
        self.assertEqual(reply.status_code, 403)
        self.assertNotIn("Valero", reply.text)

    def test_signed_out_is_unauthorised(self):
        self.assertEqual(self.client(None).get("/api/companies/valero").status_code, 401)

    def test_the_route_is_get_only(self):
        app = self.accounts.app(valero_research_dir=self.research, valero_sources_dir=self.documents)
        methods = {m for route in app.routes if getattr(route, "path", "") == "/api/companies/valero"
                   for m in route.methods}
        self.assertEqual(methods, {"GET"})

    def test_there_is_no_valero_scenario_route(self):
        client = self.client("admin")
        reply = client.post("/api/companies/valero/scenario", json={},
                            headers={"x-second-order-scenario": "1"})
        self.assertIn(reply.status_code, (404, 405))

    def test_an_unknown_company_is_404_with_no_fcx_field(self):
        reply = self.client("admin").get("/api/companies/xom")
        self.assertEqual(reply.status_code, 404)
        for word in FCX_FIELDS + ("records", "passages"):
            self.assertNotIn(word, reply.text)

    def test_missing_research_files_are_503(self):
        research = self.root / "partial"
        shutil.copytree(self.research, research)
        (research / "page.json").unlink()
        reply = self.client("admin", research=research).get("/api/companies/valero")
        self.assertEqual(reply.status_code, 503)
        self.assertIn("page.json is missing", reply.text)  # the FCX route's own 503 wording
        self.assertNotIn(str(self.root), reply.text)

    def test_the_fcx_route_still_answers_for_fcx(self):
        # The FCX route is untouched: with no FCX documents on this machine it still answers, not 404.
        reply = self.client("admin").get("/api/companies/fcx")
        self.assertNotEqual(reply.status_code, 404)


def check_ids(item) -> list:
    """The record ids a check item names: a pair, a withheld item's ids, or a rounding item's published and inputs."""
    if isinstance(item, list):
        return item
    if "ids" in item:
        return item["ids"]
    return [item["published"], *item["inputs"].values()]


def with_whole_checks(reply: dict) -> dict:
    """The subset with only the check items whose records are all in it, as the server always sends them whole."""
    present = reply["records"]
    kept = {name: [item for item in items if all(rid in present for rid in check_ids(item))]
            for name, items in reply["checks"].items()}
    return {**reply, "checks": kept}


class ReviewServerWorlds(unittest.TestCase):
    """--company-valero serves folders below the root and never data/."""

    def test_each_mode_serves_the_named_state_from_below_the_root(self):
        import review_valero
        states = {"synthetic": None, "missing": ("release-2026q3", "missing"), "changed": ("news-2026-10-30", "changed"),
                  "10q-missing": ("10q-2026q3", "missing")}
        self.assertEqual(set(review_valero.MODES), set(states))
        for mode in review_valero.MODES:
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                research, documents = review_valero.serve_valero(Path(tmp), mode)
                self.assertTrue(Path(tmp) in research.parents and Path(tmp) in documents.parents)
                reply = cv.view(research, documents)
                states_by_source = {s["id"]: s["state"] for s in reply["sources"]}
                if states[mode] is None:
                    self.assertTrue(all(state == "verified" for state in states_by_source.values()))
                else:
                    self.assertEqual(states_by_source[states[mode][0]], states[mode][1])

    def test_no_mode_withholds_everything_and_reads_no_data(self):
        import review_valero
        with tempfile.TemporaryDirectory() as tmp:
            research, documents = review_valero.serve_valero(Path(tmp), None)
            self.assertEqual(documents, Path(tmp) / "valero-no-documents")
            self.assertFalse(cv.view(research, documents)["verified"])


class Fixtures(unittest.TestCase):
    """The reply subset the FCX fixtures use (the page, the sources, every record and passage the page names): a full reply is about 3.9 MB."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)

    def check(self, name: str, variant: str) -> None:
        research, documents = fakes.synthetic_package(self.root / variant, variant)
        reply = with_whole_checks(fixture_subset(cv.view(research, documents)))
        text = json.dumps(reply, ensure_ascii=False)
        self.assertNotIn(str(self.root), text, name)
        self.assertNotIn(str(self.root).replace("\\", "/"), text, name)
        for items in reply["checks"].values():
            for item in items:
                self.assertTrue(all(rid in reply["records"] for rid in check_ids(item)), f"{name}: {item}")
        path = FIXTURES / name
        if os.environ.get(WRITE_FIXTURES) == "1":
            path.write_bytes((json.dumps(reply, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
        else:
            self.assertEqual(reply, json.loads(path.read_text(encoding="utf-8")),
                             f"{name} is stale; regenerate it with {WRITE_FIXTURES}=1 python -m unittest discover "
                             "-s tests -p test_company_valero_api.py")

    def test_the_verified_fixture(self):
        self.check("company-valero-view.json", "verified")
        checks = json.loads((FIXTURES / "company-valero-view.json").read_text(encoding="utf-8"))["checks"]
        self.assertTrue(any(isinstance(p, list) for p in checks["pairs"]))  # some available pairs
        self.assertTrue(any("published" in i for i in checks["within_rounding"]))  # some available rounding items

    def test_the_release_missing_fixture(self):
        self.check("company-valero-release-missing.json", "release-missing")
        checks = json.loads((FIXTURES / "company-valero-release-missing.json").read_text(encoding="utf-8"))["checks"]
        self.assertTrue(any(isinstance(i, dict) and i.get("state") == "withheld"
                            for items in checks.values() for i in items))  # some withheld items

    def test_the_exhibit_changed_fixture(self):
        self.check("company-valero-news-changed.json", "news-changed")

    def test_the_10q_missing_fixture(self):  # spec 2026-12-03 §4.8: the reverse of the missing release
        self.check("company-valero-10q-missing.json", "10q-missing")
        reply = json.loads((FIXTURES / "company-valero-10q-missing.json").read_text(encoding="utf-8"))
        self.assertEqual(next(s["state"] for s in reply["sources"] if s["id"] == "10q-2026q3"), "missing")


if __name__ == "__main__":
    unittest.main()
