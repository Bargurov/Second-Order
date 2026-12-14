"""The Data Hub's two GET routes, on a bare FastAPI app and a SYNTHETIC world. Registered only by add_routes."""
import json
import shutil
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_hub_world as world
from second_order import data_hub_api
from second_order import data_hub_catalog as catalog
from test_data_hub_view import tree

TWO = f"h15:{world.TWO}"


class ApiCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.w = world.write_view_world(self.root)
        self.client = self.client_for(self.w["folders"], self.w["uses"])

    def client_for(self, folders, uses, catalog_dir=catalog.CONTENT_DIR):
        app = FastAPI()
        data_hub_api.add_routes(app, folders, uses, catalog_dir, lambda: self.w["now"])
        return TestClient(app)


class RouteTests(ApiCase):
    def test_quality_is_derived_from_local_versions_without_a_series_request(self):
        before = tree(self.root)
        reply = self.client.get("/api/data?quality=1")
        self.assertEqual(before, tree(self.root))
        self.assertNotIn(world.FRED_SENTINEL, reply.text)
        rows = {r["hub_id"]: r for f in reply.json()["families"] for r in f["series"]}
        self.assertIn("quality", rows[TWO])
        rates = rows[TWO]["quality"]
        self.assertEqual((rates["revised"], rates["latest_revised"]), (1, "2026-09-16"))
        self.assertEqual((rates["stale"], rates["limit_days"]), (True, 5))
        self.assertIsNone(rows["fred:DGS2"]["quality"])
        self.assertIsNone(rows["eia:WPULEUS3"]["quality"]["last_value"])
        self.assertIsNone(rows["eia:WPULEUS3"]["quality"]["stale"])
        self.assertIs(rows["eia:WGIRIUS2"]["quality"]["stale"], True)
        cbs = rows["cbs:120010"]["quality"]
        self.assertEqual((cbs["latest_revised"], cbs["missing"], cbs["stale"]), ("2026-09", 0, False))

    def test_overview_route(self):
        reply = self.client.get("/api/data")
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(reply.json()["view_version"], "data-hub-view-0.1")
        self.assertEqual(reply.json()["read_at"], self.w["now"].isoformat())

    def test_ids_with_colon_and_dot(self):
        encoded = self.client.get("/api/data/series/h15%3ARIFLGFCY02_N.B")
        raw = self.client.get(f"/api/data/series/{TWO}")
        self.assertEqual((encoded.status_code, raw.status_code), (200, 200))
        self.assertEqual(encoded.json()["hub_id"], TWO)
        self.assertEqual(encoded.json(), raw.json())
        missing = self.client.get("/api/data/series/eia%3ANOPE")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json()["detail"], "No series eia:NOPE in the Data Hub catalog.")

    def test_vintage_query(self):
        newer, older = self.w["hub"]["ids"]["prices_newer"], self.w["hub"]["ids"]["prices_older"]
        reply = self.client.get("/api/data/series/eia%3ARBRTE", params={"vintage": older, "against": newer})
        self.assertEqual(reply.json()["selected"]["vintage_id"], older)
        bad = self.client.get("/api/data/series/eia%3ARBRTE", params={"vintage": "nope"})
        self.assertEqual(bad.status_code, 404)
        self.assertEqual(bad.json()["detail"], "No vintage nope for eia:RBRTE.")

    def test_fred_never_leaks(self):
        for path in ("/api/data", "/api/data/series/fred%3ADGS2", "/api/data/series/fred%3ADGS10"):
            reply = self.client.get(path)
            self.assertEqual(reply.status_code, 200)
            self.assertNotIn(world.FRED_SENTINEL, reply.text)

    def test_empty_machine(self):
        folders, uses = world.empty_view_machine(self.root)
        client = self.client_for(folders, uses)
        reply = client.get("/api/data")
        self.assertEqual(reply.status_code, 200)
        self.assertNotIn("Traceback", reply.text)
        states = {row["state"] for family in reply.json()["families"] for row in family["series"]}
        self.assertEqual(states, {"never_requested", "not_offered", "no_evidence"})  # no_evidence: the two H.15 series
        for hub_id in ("eia:RBRTE", "eia:WPULEUS3", TWO, "fred:DGS2", "cbs:120010"):
            one = client.get(f"/api/data/series/{hub_id}")
            self.assertEqual(one.status_code, 200, hub_id)
            self.assertNotIn("Traceback", one.text)

    def test_broken_catalog_withholds_rows(self):
        broken = self.root / "broken"
        shutil.copytree(catalog.CONTENT_DIR, broken)
        (broken / catalog.CATALOG_FILE).write_text("[]", encoding="utf-8")
        client = self.client_for(self.w["folders"], self.w["uses"], broken)
        for path in ("/api/data", "/api/data/series/eia%3ARBRTE"):
            reply = client.get(path)
            self.assertEqual(reply.status_code, 200)
            self.assertEqual(reply.json()["families"], [])
            self.assertEqual(len(reply.json()["problems"]), 1)
            self.assertNotIn("Traceback", reply.text)

    def test_an_unexpected_failure_is_not_a_traceback(self):
        with mock.patch("second_order.data_hub_uses.citations", side_effect=RuntimeError("boom")):
            reply = self.client.get("/api/data/series/eia%3ARBRTE")
        self.assertEqual(reply.status_code, 200)
        self.assertNotIn("Traceback", reply.text)
        self.assertTrue(any(c["kind"] == "unreadable" for c in reply.json()["citations"]))

    def test_no_route_connects(self):
        attempts = []
        real = socket.socket.connect

        def refuse(sock, address, *args, **kwargs):
            if address[0] in ("127.0.0.1", "::1"):  # the event loop's own self-pipe, not a route's doing
                return real(sock, address, *args, **kwargs)
            attempts.append(address)
            raise AssertionError(f"a socket connect to {address} was attempted")
        with mock.patch.object(socket.socket, "connect", refuse):
            self.assertEqual(self.client.get("/api/data").status_code, 200)
            self.assertEqual(self.client.get("/api/data?quality=1").status_code, 200)
            for hub_id in (TWO, "eia:WDISTUS1", "eia:RBRTE", "cbs:120010", "fred:DGS2"):
                self.assertEqual(self.client.get(f"/api/data/series/{hub_id}").status_code, 200, hub_id)
        self.assertEqual(attempts, [])

    def test_only_two_routes_both_get(self):
        app = FastAPI()
        data_hub_api.add_routes(app, self.w["folders"], self.w["uses"])
        routes = sorted((route.path, tuple(sorted(route.methods))) for route in app.routes
                        if route.path.startswith("/api/data"))
        self.assertEqual(routes, [("/api/data", ("GET",)), ("/api/data/series/{hub_id:path}", ("GET",))])

    def test_reads_write_nothing(self):
        before = tree(self.root)
        self.client.get("/api/data")
        for hub_id in catalog.load_catalog()["series"]:
            self.client.get(f"/api/data/series/{hub_id}")
        self.assertEqual(before, tree(self.root))


if __name__ == "__main__":
    unittest.main()
