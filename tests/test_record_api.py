"""GET /api/record (record_api): the call record's view served read-only to the admin, a user session refused, no write
of any kind, and a failed read naming its exception's class only. SYNTHETIC folders in a temporary folder."""
import json
from pathlib import Path
import unittest
from unittest import mock

import account_fakes
import test_desk_api as desk
from fastapi.testclient import TestClient
from round_world import write_trial
from second_order import record_view

SECRET = "SYNTHETIC secret detail"


class RecordRoute(desk.DeskReads):
    def setUp(self):
        super().setUp()
        self.trial = write_trial(self.root / "expectation-trial.json")

    def options(self):
        return super().options() | {"round_trial": self.trial, "round_notes_dir": self.root / "release-rounds",
                                    "fuels_weekly": self.root / "fuels-weekly"}

    def files(self) -> list[str]:
        return sorted(str(path.relative_to(self.root)) for path in self.root.rglob("*") if path.is_file())

    def test_get_record_serves_the_view(self):
        with self.app() as client, mock.patch.object(record_view, "view", wraps=record_view.view) as spy:
            reply = client.get("/api/record")
        self.assertEqual(reply.status_code, 200, reply.text)
        folders, clock = spy.call_args.args
        self.assertEqual(reply.json(), json.loads(json.dumps(record_view.view(folders, clock))))
        self.assertEqual((reply.json()["view_version"], reply.json()["provider_called"]),
                         (record_view.VIEW_VERSION, False))
        self.assertEqual(reply.json()["rounds"]["state"], "ready")

    def test_a_user_session_is_refused(self):
        world = account_fakes.World(self.root / "accounts-world")
        for username, status in (("admin", 200), ("reader-a", 403)):
            with TestClient(world.app(inbox=self.inbox, **self.options()), base_url=account_fakes.BASE) as client:
                login = client.post("/api/session/login", headers=account_fakes.SESSION_WRITE,
                                    json={"username": username, "password": account_fakes.PASSWORDS[username]})
                self.assertEqual(login.status_code, 200)
                reply = client.get("/api/record")
                self.assertEqual(reply.status_code, status, reply.text)

    def test_the_record_writes_nothing(self):
        with self.app() as client:
            before = self.files()
            self.assertEqual(client.get("/api/record").status_code, 200)
            for method in ("POST", "PUT", "DELETE"):
                reply = client.request(method, "/api/record", headers=desk.HEADERS, content=b"{}")
                self.assertFalse(200 <= reply.status_code < 300, (method, reply.status_code))
            self.assertEqual(self.files(), before)

    def test_a_failure_names_the_class_only(self):
        with self.app() as client, mock.patch.object(record_view, "view", side_effect=KeyError(SECRET)):
            reply = client.get("/api/record")
        self.assertEqual(reply.status_code, 500)
        self.assertEqual(reply.json(), {"detail": "The call record could not be read on this machine (KeyError)."})
        self.assertNotIn(SECRET, reply.text)


if __name__ == "__main__":
    unittest.main()
