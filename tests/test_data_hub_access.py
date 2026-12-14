"""Who may read the Data Hub's two routes, through the real app (data_hub_api registered by create_app): signed out is
401, an ordinary client 403, the administrator 200, and no write method ever succeeds or changes a file. The routes
need no entry in auth: every /api/* route not listed as public or user is the administrator's. SYNTHETIC world."""
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent))
import account_fakes
import data_hub_world as world
from second_order import auth
from test_data_hub_view import tree

PATHS = ("/api/data", "/api/data/series/eia:RBRTE")


class DataHubAccess(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.hub = world.write_view_world(self.root / "hub")
        folders, uses = self.hub["folders"], self.hub["uses"]
        self.options = {"fuels_content": folders.fuels_content, "fuels_snapshots": folders.fuels_snapshots,
                        "fuels_weekly": folders.fuels_weekly, "market": folders.market, "store": folders.store,
                        "cbs_dir": folders.cbs, "manual_events_dir": uses.events, "round_trial": uses.trial,
                        "round_standing": uses.standing, "round_notes_dir": uses.round_notes,
                        "desk_clock": lambda: self.hub["now"]}
        self.world = account_fakes.World(self.root / "accounts-world")

    def client(self, username: str | None) -> TestClient:
        client = TestClient(self.world.app(**self.options), base_url=account_fakes.BASE)
        self.addCleanup(client.close)
        if username is not None:
            login = client.post("/api/session/login", headers=account_fakes.SESSION_WRITE,
                                json={"username": username, "password": account_fakes.PASSWORDS[username]})
            self.assertEqual(login.status_code, 200, login.text)
        return client

    def test_the_routes_are_the_administrators_by_default(self):
        for path in PATHS:
            self.assertEqual(auth.route_kind("GET", path), "admin", path)

    def test_signed_out_is_refused(self):
        client = self.client(None)
        for path in PATHS:
            self.assertEqual(client.get(path).status_code, 401, path)

    def test_an_ordinary_client_is_refused(self):
        client = self.client("reader-a")
        for path in PATHS:
            self.assertEqual(client.get(path).status_code, 403, path)

    def test_the_administrator_reads_both(self):
        client = self.client("admin")
        for path in PATHS:
            reply = client.get(path)
            self.assertEqual(reply.status_code, 200, (path, reply.text[:200]))
        self.assertEqual(client.get("/api/data/series/eia:RBRTE").json()["hub_id"], "eia:RBRTE")

    def test_nothing_writes(self):
        before = tree(self.root / "hub")  # every file of the world, by path and digest
        self.assertGreater(len(before), 10)
        for username in (None, "reader-a", "admin"):
            client = self.client(username)
            for path in PATHS:
                client.get(path)
                for method in ("POST", "PUT", "DELETE"):
                    reply = client.request(method, path, headers=account_fakes.ADMIN_WRITE, content=b"{}")
                    self.assertFalse(200 <= reply.status_code < 300, (username, method, path, reply.status_code))
        self.assertEqual(tree(self.root / "hub"), before)


if __name__ == "__main__":
    unittest.main()
