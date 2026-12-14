"""GET /api/metals/aluminum: admin only, read only, the error mapping of the company routes.

Every test serves a SYNTHETIC aluminium package from a temporary folder (aluminum_fakes); data/ is never read. The
captured replies (frontend/tests/fixtures/aluminum-view*.json) are compared to the producer; regenerate them with
SECOND_ORDER_WRITE_FIXTURES=1 python -m unittest tests.test_aluminum_api
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import account_fakes  # noqa: E402
import aluminum_fakes as fakes  # noqa: E402

from second_order import aluminum_view as av  # noqa: E402
from second_order import aluminum_api  # noqa: E402

FIXTURES = Path(__file__).resolve().parents[1] / "frontend" / "tests" / "fixtures"
WRITE_FIXTURES = "SECOND_ORDER_WRITE_FIXTURES"


class AluminumApi(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.accounts = account_fakes.World(self.root / "accounts")
        self.paths = fakes.synthetic_package(self.root / "verified", "verified")

    def options(self, paths=None):
        research, data_root, thesis = paths or self.paths
        return dict(aluminum_research_dir=research, aluminum_data_dir=data_root, aluminum_copper_thesis=thesis)

    def client(self, user, paths=None):
        return self.accounts.client(user, **self.options(paths))

    def test_admin_reads_the_view(self):
        reply = self.client("admin").get("/api/metals/aluminum")
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(reply.json(), av.view(*self.paths))
        self.assertEqual(reply.json()["view_version"], "aluminum-page-0.2")

    def test_a_reader_is_refused(self):
        reply = self.client("reader-a").get("/api/metals/aluminum")
        self.assertEqual(reply.status_code, 403)
        self.assertNotIn("aluminum-page", reply.text)

    def test_signed_out_is_unauthorised(self):
        self.assertEqual(self.client(None).get("/api/metals/aluminum").status_code, 401)

    def test_the_route_is_get_only(self):
        app = self.accounts.app(**self.options())
        methods = {m for route in app.routes if getattr(route, "path", "") == "/api/metals/aluminum"
                   for m in route.methods}
        self.assertEqual(methods, {"GET"})
        self.assertEqual(self.client("admin").post("/api/metals/aluminum", json={}).status_code, 405)

    def test_missing_package_files_are_503(self):
        research, data_root, thesis = self.paths
        partial = self.root / "partial"
        shutil.copytree(research, partial)
        (partial / "page.json").unlink()
        reply = self.client("admin", (partial, data_root, thesis)).get("/api/metals/aluminum")
        self.assertEqual(reply.status_code, 503)
        self.assertNotIn(str(self.root), reply.text)

    def test_a_malformed_package_is_500_naming_the_type_only(self):
        with mock.patch.object(av, "view", side_effect=KeyError("secret-key")):
            reply = self.client("admin").get("/api/metals/aluminum")
        self.assertEqual(reply.status_code, 500)
        self.assertIn("malformed (KeyError)", reply.text)
        self.assertNotIn("secret-key", reply.text)

    def test_an_unreadable_file_is_500(self):
        with mock.patch.object(av, "view", side_effect=PermissionError("C:/private/path")):
            reply = self.client("admin").get("/api/metals/aluminum")
        self.assertEqual(reply.status_code, 500)
        self.assertIn("could not be read (PermissionError)", reply.text)
        self.assertNotIn("private", reply.text)

    def test_a_refusal_keeps_its_status(self):
        with mock.patch.object(av, "view", side_effect=av.AluminumRefused(503, "A review is recorded")):
            reply = self.client("admin").get("/api/metals/aluminum")
        self.assertEqual(reply.status_code, 503)
        self.assertIn("A review is recorded", reply.text)

    def test_the_metals_route_is_unchanged(self):
        reply = self.client("admin").get("/api/metals")
        self.assertNotEqual(reply.status_code, 404)
        if reply.status_code == 200:
            self.assertNotEqual(reply.json().get("view_version"), av.VIEW_VERSION)
            self.assertIn("view_version", reply.json())


class Fixtures(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)

    def check(self, name: str, mode: str) -> None:
        reply = av.view(*fakes.synthetic_package(self.root / mode, mode))
        text = json.dumps(reply, ensure_ascii=False)
        self.assertNotIn(str(self.root), text, name)
        self.assertNotIn(str(self.root).replace("\\", "/"), text, name)
        path = FIXTURES / name
        if os.environ.get(WRITE_FIXTURES) == "1":
            path.write_bytes((json.dumps(reply, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
        else:
            self.assertEqual(reply, json.loads(path.read_text(encoding="utf-8")),
                             f"{name} is stale; regenerate it with {WRITE_FIXTURES}=1 python -m unittest "
                             "tests.test_aluminum_api")

    def test_the_fixtures(self):
        self.check("aluminum-view.json", "verified")
        self.check("aluminum-view-csv-changed.json", "csv-changed")
        self.check("aluminum-view-copper-missing.json", "copper-missing")


if __name__ == "__main__":
    unittest.main()
