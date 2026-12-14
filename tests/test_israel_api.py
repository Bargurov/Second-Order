"""Israel's read route on synthetic local files, including accounts and the serve entry point."""
from datetime import datetime, timezone
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent))
import account_fakes
import israel_world
from second_order import boi_fx, israel_view
from second_order.__main__ import main

NOW = datetime(2026, 12, 13, 10, tzinfo=timezone.utc)


class IsraelRead(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.accounts = account_fakes.World(self.root / "accounts")
        self.inputs = israel_world.write_world(self.root / "inputs")

    def client(self, user):
        w = self.inputs
        app = self.accounts.app(cbs_dir=w["cbs_root"], fuels_content=w["fuels_content"],
                                fuels_snapshots=w["fuels_snapshots"], desk_clock=lambda: NOW,
                                boi_dir=w["boi_root"], israel_content=w["content"], fuels_synthetic=True)
        client = TestClient(app, base_url=account_fakes.BASE)
        self.addCleanup(client.close)
        if user:
            logged = client.post("/api/session/login", headers=account_fakes.SESSION_WRITE,
                                 json={"username": user, "password": account_fakes.PASSWORDS[user]})
            self.assertEqual(logged.status_code, 200)
        return client

    def test_the_route_is_admin_only(self):
        for user, status in ((None, 401), ("reader-a", 403), ("admin", 200)):
            self.assertEqual(self.client(user).get("/api/israel").status_code, status, user)

    def test_the_reply_is_the_view(self):
        client = self.client("admin")

        def stored():
            return {p: p.read_bytes() for p in (self.root / "inputs").rglob("*") if p.is_file()}
        before = stored()
        with mock.patch.object(boi_fx, "real_fetch", side_effect=AssertionError):
            response = client.get("/api/israel")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), israel_view.view(**self.inputs, now=NOW, synthetic=True))
            self.assertFalse(response.json()["provider_called"])
            self.assertEqual(client.post("/api/israel", headers=account_fakes.ADMIN_WRITE, json={}).status_code, 405)
        self.assertEqual(stored(), before)

    def test_a_read_that_raises_is_a_500_naming_the_class_only(self):
        client = self.client("admin")
        with mock.patch.object(israel_view, "view", side_effect=OSError("private folder")):
            reply = client.get("/api/israel")
        self.assertEqual(reply.status_code, 500)
        self.assertEqual(reply.json(), {"detail": "OSError"})

    def test_serve_passes_data_boi_and_creates_nothing(self):
        folder = self.root / "missing-fx"
        with mock.patch.object(boi_fx, "BOI_DIR", folder), mock.patch("uvicorn.run"), \
                mock.patch.object(sys, "argv", ["second_order", "serve", "--accounts", str(self.accounts.store_path)]), \
                mock.patch("second_order.api.create_app") as create:
            self.assertEqual(main(), 0)
        self.assertEqual(create.call_args.kwargs.get("boi_dir"), folder)
        self.assertFalse(folder.exists())
