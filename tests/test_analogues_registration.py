"""WDISTUS1 through the actual application, with only temporary accounts and SYNTHETIC files."""
from datetime import datetime, timezone
import hashlib
import sys
from unittest.mock import patch

from fastapi.testclient import TestClient

from second_order import __main__, accounts, analogues_records
from second_order.api import create_app
from tests.test_analogues_api import HISTORY, LAST, WEEK, World, write_long

BASE = "http://127.0.0.1"
PAGE = "/fuels/analogues"
READ = "/api/analogues/WDISTUS1"
SAVE = READ + "/reports"
PASSWORD = "synthetic-password"
BINDING = "X-Second-Order-Account"
WRITE = {"Origin": BASE, "X-Second-Order-Analogues": "1"}
BODY = {"store_report": True, "week": LAST.isoformat()}
STAMP = datetime(2026, 1, 2, 10, tzinfo=timezone.utc)


class Registration(World):
    def test_no_history_by_default(self):
        with TestClient(create_app(), base_url=BASE) as client:
            reply = client.get(READ)
            self.assertEqual(reply.status_code, 200, reply.text)
            self.assertEqual(reply.json()["state"], "long_history_missing")

    def test_local_test_app_has_no_implicit_records_folder(self):
        write_long(self.weekly, HISTORY)
        app = create_app(fuels_weekly=self.weekly, analogues_method=self.folders.method)
        with TestClient(app, base_url=BASE) as client:
            self.assertEqual(client.get(READ).json()["state"], "ready")
            self.assertEqual(client.post(SAVE, headers=WRITE, json=BODY).status_code, 503)


class AdminRoutes(World):
    def setUp(self):
        super().setUp()
        write_long(self.weekly, HISTORY)
        self.database = self.root / "accounts.db"
        accounts.create_store(self.database)
        self.accounts = accounts.Accounts.open(self.database)
        self.admin = self.root / "admin"
        self.public = self.root / "public"
        for folder, name in ((self.admin, "index.html"), (self.public, "client.html")):
            folder.mkdir()
            (folder / name).write_text(name, encoding="utf-8")

    def application(self):
        return create_app(accounts=self.database, static=self.admin, client_static=self.public,
                          fuels_weekly=self.weekly, analogues_method=self.folders.method,
                          analogues_records=self.folders.records, analogues_clock=lambda: STAMP)

    def login(self, client, role="admin"):
        accounts.create_user(self.accounts, "tester", "Synthetic", role, PASSWORD, "local-command")
        reply = client.post("/api/session/login", headers={"Origin": BASE, "X-Second-Order-Session": "1"},
                            json={"username": "tester", "password": PASSWORD})
        self.assertEqual(reply.status_code, 200, reply.text)
        client.headers[BINDING] = reply.json()["user"]["user_id"]

    def test_visitor_and_reader_get_only_the_client_shell_and_no_reports(self):
        with TestClient(self.application(), base_url=BASE) as client:
            for status in (401, 403):
                if status == 403:
                    self.login(client, "user")
                self.assertEqual(client.get(PAGE).text, "client.html")
                for reply in (client.get(READ), client.post(SAVE, headers=WRITE, json=BODY)):
                    self.assertEqual(reply.status_code, status)
                    self.assertNotIn("view_version", reply.text)
                    self.assertNotIn("record_id", reply.text)
        self.assertFalse(self.folders.records.exists())

    def test_bound_admin_reads_an_earlier_week_and_stores_once_only_on_request(self):
        with TestClient(self.application(), base_url=BASE) as client:
            self.login(client)
            self.assertEqual(client.get(PAGE).text, "index.html")
            week = (LAST - WEEK).isoformat()
            self.assertEqual(client.get(READ, params={"week": week}).json()["report"]["target"]["week"], week)
            self.assertEqual(client.get(READ + "?week=0055-11-25").status_code, 422)
            self.assertEqual(client.get("/api/analogues/OTHER").status_code, 404)
            self.assertFalse(self.folders.records.exists())
            created = client.post(SAVE, headers=WRITE, json=BODY)
            self.assertEqual(created.status_code, 201, created.text)
            self.assertEqual(created.json()["computed_at"], STAMP.isoformat())
            self.assertEqual(client.post(SAVE, headers=WRITE, json=BODY).status_code, 200)
            stored = client.get(READ).json()["stored"]
            self.assertEqual([item["record_id"] for item in stored], [created.json()["record_id"]])
            self.assertEqual(len(list(self.folders.records.glob("*.json"))), 1)

    def test_stale_session_unbound_save_and_wrong_origin_stop_before_storage(self):
        with TestClient(self.application(), base_url=BASE) as client:
            self.login(client)
            stale = {BINDING: "another-account"}
            self.assertEqual(client.get(READ, headers=stale).status_code, 401)
            self.assertEqual(client.post(SAVE, headers={**WRITE, **stale}, json=BODY).status_code, 401)
            self.assertEqual(client.post(SAVE, headers={"Origin": BASE}, json=BODY).status_code, 403)
            self.assertEqual(client.post(SAVE, headers={**WRITE, "Origin": "http://localhost"},
                                         json=BODY).status_code, 403)
            del client.headers[BINDING]
            self.assertEqual(client.post(SAVE, headers=WRITE, json=BODY).status_code, 428)
        self.assertFalse(self.folders.records.exists())

    def test_serve_wires_the_requested_folders_without_starting_a_listener(self):
        argv = ["second_order", "serve", "--accounts", str(self.database), "--fuels-weekly", str(self.weekly),
                "--analogues-method", str(self.folders.method), "--analogues-records", str(self.folders.records)]
        with patch.object(sys, "argv", argv), patch("uvicorn.run") as launch, \
                patch.object(analogues_records, "RECORDS_DIR", self.root / "unused"):
            self.assertEqual(__main__.main(), 0)
        with TestClient(launch.call_args.args[0], base_url=BASE) as client:
            self.login(client)
            view = client.get(READ).json()
            self.assertEqual(view["state"], "ready")
            self.assertEqual(view["method_sha256"], hashlib.sha256(self.folders.method.read_bytes()).hexdigest())
            self.assertFalse(self.folders.records.exists())
            self.assertEqual(client.post(SAVE, headers=WRITE, json=BODY).status_code, 201)
            self.assertEqual(len(list(self.folders.records.glob("*.json"))), 1)
