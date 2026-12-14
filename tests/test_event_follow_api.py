"""The manual event's follow-up routes (event_follow_api) on a SYNTHETIC world (tests/event_follow_world.py): a follow,
a closing and a reopening through the routes, refusals with the follow-up routes' shape and binding, a settle read that
names the record after a parent and the caller's account, two competing saves of which one is written, the follow-up
and round folders left byte for byte as they were, and the page-read fixtures. Every owner text is a marked test
value."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
from fastapi.testclient import TestClient  # noqa: E402
import account_fakes  # noqa: E402
import event_follow_world as world  # noqa: E402
import round_world  # noqa: E402
import test_fuels_round_api as rounds_api  # noqa: E402
import test_follow_ups_rollback as rollback  # noqa: E402
from second_order import event_follow_ups, event_follow_view, follow_ups, fuels_round_notes  # noqa: E402
from second_order.api import create_app  # noqa: E402

BASE = "http://127.0.0.1:8137"
HEADERS = {"Origin": BASE, "x-second-order-follow-up": "1", "Content-Type": "application/json"}
AFTER = "/api/events/manual/follow-ups/after"
EVENT = f"/api/events/manual/{world.EVENT_ID}"
NOW = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
SETTLE = "event-follow-up-settle-0.1"
LOCAL = {"user_id": "local-operator", "username": "operator"}
ACCOUNTS_BASE = "8926245754b972422f69e063a1f5e139439bbcf4"
FIXTURES = HERE.parent / "frontend" / "tests" / "fixtures"
WRITE_FIXTURES = "SECOND_ORDER_WRITE_FRONTEND_FIXTURES"


def tree(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


class Routes(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folders = world.write_world(self.root / "world", versions=1)
        self.server = self.root / "server"
        self.ledger = self.root / "event-follow-ups"
        self.counter = 0

    def options(self) -> dict:
        f, r = self.folders, self.server
        return {"follow_ups_dir": r / "follow-ups", "research_notes_dir": r / "notes",
                "chain_records_dir": r / "chain-records", "event_chain_records": r / "event-chains",
                "inbox": f.inbox, "fuels_content": f.fuels_content, "fuels_snapshots": f.fuels_snapshots,
                "fuels_weekly": f.fuels_weekly, "manual_events_dir": f.events,
                "event_follow_ups_dir": self.ledger, "desk_clock": lambda: NOW}

    def client(self) -> TestClient:
        r = self.server
        return TestClient(create_app(r / "prepared", None, r / "drafts", r / "reviews", r / "intake", r / "attempts",
                                     triage=r / "triage", links=r / "links", market=r / "market",
                                     related_records=r / "related", enrichment_sources=r / "es",
                                     snapshot_sources=r / "snap", snapshot_index=r / "index", **self.options()),
                          base_url=BASE)

    def request_id(self) -> str:
        self.counter += 1
        return f"{self.counter:032x}"

    def latest(self, client) -> str | None:
        return client.get(AFTER).json()["ledger"]["latest"]

    def body(self, client, **fields) -> dict:
        return {"parent_note_id": self.latest(client), "request_id": self.request_id(),
                "origin": world.latest_origin(self.folders), "follows": None, "text": world.NOTE, "question": None,
                "expectation": None, "check_by": None, **fields}

    def closing_body(self, client, **fields) -> dict:
        records = event_follow_ups_records(self.ledger)
        notes = [one for one in records if one["record_kind"] == event_follow_ups.NOTE_KIND]
        return {"parent_note_id": self.latest(client), "request_id": self.request_id(),
                "origin": world.latest_origin(self.folders), "closes": notes[-1]["note_id"],
                "text": world.CLOSING, **fields}

    @staticmethod
    def put(client, path, body, headers=HEADERS):
        return client.post(path, content=json.dumps(body).encode("utf-8"), headers=headers)

    def save(self, client, **fields):
        return self.put(client, f"{EVENT}/notes", self.body(client, **fields))

    def close(self, client, **fields):
        return self.put(client, f"{EVENT}/closings", self.closing_body(client, **fields))

    def follow(self, client) -> dict:
        reply = client.get(f"{EVENT}/follow-up")
        self.assertEqual(reply.status_code, 200, reply.text)
        return reply.json()

    def ledger_files(self) -> list[str]:
        return sorted(item.name for item in self.ledger.iterdir()) if self.ledger.is_dir() else []

    def test_follow_close_and_reopen_through_the_routes(self):
        with self.client() as client:
            first = self.follow(client)
            self.assertEqual((first["view_version"], first["thread"], first["records"]),
                             (event_follow_view.VIEW_VERSION, None, []))
            saved = self.save(client)
            self.assertEqual((saved.status_code, list(saved.json())), (201, ["record"]), saved.text)
            record = saved.json()["record"]
            self.assertEqual((record["record_kind"], record["about"], record["account"], record["saved_at"]),
                             ("event_follow_note", {"kind": "manual_event", "id": world.EVENT_ID}, LOCAL,
                              NOW.isoformat()))
            self.assertEqual(self.follow(client)["thread"]["state"], "open")
            closed = self.close(client)
            self.assertEqual((closed.status_code, list(closed.json())), (201, ["record"]), closed.text)
            self.assertEqual(self.follow(client)["thread"]["state"], "closed")
            world.commit_version(self.folders, 2)
            updated = self.follow(client)["thread"]
            self.assertEqual((updated["state"], updated["line"]), ("closed", "updated_after_closing"))
            again = self.save(client)
            self.assertEqual(again.status_code, 201, again.text)
            reopened = self.follow(client)["thread"]
            self.assertEqual((reopened["state"], reopened["line"]), ("open", None))
        self.assertEqual(self.ledger_files(), ["000001.json", "000002.json", "000003.json"])
        self.assertFalse((self.server / "follow-ups").exists())

    def test_a_note_on_an_older_version_is_409_with_latest(self):
        with self.client() as client:
            old = world.latest_origin(self.folders)
            first = self.save(client).json()["record"]
            world.commit_version(self.folders, 2)
            stale = self.put(client, f"{EVENT}/notes", self.body(client, origin=old))
            self.assertEqual((stale.status_code, set(stale.json()), stale.json()["latest"]),
                             (409, {"detail", "latest"}, first["note_id"]), stale.text)
            self.assertEqual(stale.json()["detail"], event_follow_ups.CHANGED)
        self.assertEqual(self.ledger_files(), ["000001.json"])

    def test_writes_need_the_header_and_the_account(self):
        with self.client() as client:
            bare = {key: value for key, value in HEADERS.items() if key != "x-second-order-follow-up"}
            for kind, body in (("notes", self.body(client)), ("closings", {"x": 1})):
                missing = self.put(client, f"{EVENT}/{kind}", body, bare)
                self.assertEqual((missing.status_code, missing.json()),
                                 (403, {"detail": "The event follow-up request action header is missing"}), kind)
        self.assertEqual(self.ledger_files(), [])
        accounts = account_fakes.World(self.root / "accounts-world")
        admin, reader = accounts.ids["admin"], accounts.ids["reader-a"]
        write = {**HEADERS, "Origin": account_fakes.BASE}
        options = self.options() | {"manual_events_dir": self.folders.events, "inbox": self.folders.inbox}
        with TestClient(accounts.app(**options), base_url=account_fakes.BASE) as client:
            login = client.post("/api/session/login", headers=account_fakes.SESSION_WRITE,
                                json={"username": "admin", "password": account_fakes.PASSWORDS["admin"]})
            self.assertEqual(login.status_code, 200)
            for kind in ("notes", "closings"):
                body = self.body(client)
                unbound = self.put(client, f"{EVENT}/{kind}", body, write)
                self.assertEqual((unbound.status_code, unbound.json()["code"]), (428, "account_binding_required"), kind)
                other = self.put(client, f"{EVENT}/{kind}", body, {**write, account_fakes.ACCOUNT: reader})
                self.assertEqual((other.status_code, other.json()["code"]), (401, "account_changed"), kind)
            self.assertEqual(self.ledger_files(), [])
            saved = self.put(client, f"{EVENT}/notes", self.body(client), {**write, account_fakes.ACCOUNT: admin})
            self.assertEqual(saved.status_code, 201, saved.text)
            self.assertEqual(saved.json()["record"]["account"], {"user_id": admin, "username": "admin"})

    def test_the_event_reads_stay_get_only(self):
        with self.client() as client:
            for method in ("post", "put", "delete"):
                self.assertEqual(getattr(client, method)(EVENT).status_code, 405, method)
            missing = client.get("/api/events/manual/no-such-event/follow-up")
            self.assertEqual((missing.status_code, list(missing.json())), (404, ["detail"]))

    def test_settle_names_the_record_after_a_parent(self):
        with self.client() as client:
            self.assertEqual(client.get(AFTER).json(),
                             {"view_version": SETTLE, "ledger": {"state": "valid", "problem": None, "latest": None},
                              "record": None, "account": LOCAL})
            first = self.save(client).json()["record"]
            self.assertEqual(client.get(AFTER).json()["record"], first)
            self.assertIsNone(client.get(AFTER, params={"parent": first["note_id"]}).json()["record"])
            closed = self.close(client).json()["record"]
            after = client.get(AFTER, params={"parent": first["note_id"]}).json()
            self.assertEqual((after["ledger"]["latest"], after["record"]), (closed["note_id"], closed))
            for parent in ("", "abc", "A" * 64, "g" * 64, "0" * 63, "0" * 65):
                bad = client.get(AFTER, params={"parent": parent})
                self.assertEqual((bad.status_code, list(bad.json())), (422, ["detail"]), parent)

    def test_settle_carries_the_callers_account(self):
        with self.client() as client:
            sent = self.body(client)
            record = self.put(client, f"{EVENT}/notes", sent).json()["record"]
            reply = client.get(AFTER).json()
            self.assertEqual((reply["account"], reply["record"]["account"], reply["record"]["request_id"]),
                             (LOCAL, LOCAL, sent["request_id"]))
            self.assertEqual(record["request_id"], sent["request_id"])
        accounts = account_fakes.World(self.root / "accounts-world")
        admin, reader = accounts.ids["admin"], accounts.ids["reader-a"]
        options = self.options() | {"manual_events_dir": self.folders.events, "inbox": self.folders.inbox}
        for username, user_id in (("admin", admin),):
            with TestClient(accounts.app(**options), base_url=account_fakes.BASE) as client:
                login = client.post("/api/session/login", headers=account_fakes.SESSION_WRITE,
                                    json={"username": username, "password": account_fakes.PASSWORDS[username]})
                self.assertEqual(login.status_code, 200)
                bound = {account_fakes.ACCOUNT: user_id}
                reply = client.get(AFTER, headers=bound)
                self.assertEqual(reply.status_code, 200, reply.text)
                self.assertEqual(reply.json()["account"], {"user_id": admin, "username": "admin"})
                other = client.get(AFTER, headers={account_fakes.ACCOUNT: reader})
                self.assertEqual((other.status_code, other.json()["code"]), (401, "account_changed"))
                self.assertNotIn("record", other.json())

    def test_two_competing_saves_through_the_routes(self):
        with self.client() as client:
            parent = self.latest(client)
            first = self.put(client, f"{EVENT}/notes", self.body(client, parent_note_id=parent))
            second = self.put(client, f"{EVENT}/notes", self.body(client, parent_note_id=parent))
            self.assertEqual(first.status_code, 201, first.text)
            self.assertEqual((second.status_code, set(second.json()), second.json()["latest"]),
                             (409, {"detail", "latest"}, first.json()["record"]["note_id"]), second.text)
            self.assertEqual(self.ledger_files(), ["000001.json"])
            sent = self.body(client)
            self.assertEqual(self.put(client, f"{EVENT}/notes", sent).status_code, 201)
            repeated = self.put(client, f"{EVENT}/notes", {**self.body(client), "request_id": sent["request_id"]})
            self.assertEqual((repeated.status_code, repeated.json()["detail"], repeated.json()["latest"]),
                             (409, event_follow_ups.REPEATED, self.latest(client)), repeated.text)
        self.assertEqual(self.ledger_files(), ["000001.json", "000002.json"])

    def test_the_follow_up_and_round_folders_stay_byte_identical(self):
        today = "2026-11-12"
        follow = rollback.follow_up_folder(self.root / "beside")
        rounds = self.root / "beside" / "release-rounds"
        trial = round_world.write_trial(self.root / "expectation-trial.json")
        rclock = round_world.Clock(datetime(2026, 11, 3, 21, 12, tzinfo=timezone.utc))
        body = json.dumps(round_world.note(
            parent_note_id=None, expectation=round_world.EXPECTATION,
            evidence_sha256=round_world.evidence_of(self.root / "weekly")["sha256"])).encode("utf-8")
        fuels_round_notes.save_note(rounds, trial, self.root / "weekly", round_world.ROUND_1,
                                    fuels_round_notes.parse_note(body), round_world.ACCOUNT, rclock)
        before = (rollback.files(follow), rollback.files(rounds))
        records, ledger = follow_ups.ledger_of(follow)
        expected = {"state": ledger["state"], "ids": [r["note_id"] for r in records],
                    "threads": follow_ups.threads(records, [], today)}
        self.ledger = self.root / "beside" / "event-follow-ups"
        with self.client() as client:
            self.assertEqual(self.save(client).status_code, 201)
            self.assertEqual(self.close(client).status_code, 201)
            world.commit_version(self.folders, 2)
            self.assertEqual(self.save(client).status_code, 201)
        self.assertEqual(len(self.ledger_files()), 3)
        self.assertEqual((rollback.files(follow), rollback.files(rounds)), before)
        again, state = follow_ups.ledger_of(follow)
        self.assertEqual((again, state), (records, ledger))
        self.assertEqual(follow_ups.threads(again, [], today), expected["threads"])
        self.assertEqual(follow_ups.closings(again, []), follow_ups.closings(records, []))
        self.assertEqual(follow_ups.ledger_of(rounds, fuels_round_notes.ROUNDS)[1]["state"], "valid")
        if rollback.git("cat-file", "-e", f"{ACCOUNTS_BASE}^{{commit}}").returncode:
            self.skipTest("the base commit is not in this checkout's history, so its follow_ups cannot read the folder")
        self.assertEqual(rollback.read_with_base(follow, today, ACCOUNTS_BASE), json.loads(json.dumps(expected)))


    def check_fixture(self, name: str, reply: dict) -> None:
        text = json.dumps(reply, ensure_ascii=False)
        for path in (str(self.root), tempfile.gettempdir()):
            self.assertNotIn(path, text, name)
            self.assertNotIn(json.dumps(path)[1:-1], text, name)
        path = FIXTURES / name
        if os.environ.get(WRITE_FIXTURES) == "1":
            path.write_bytes((json.dumps(reply, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        else:
            self.assertEqual(reply, json.loads(path.read_text(encoding="utf-8")),
                             f"{name} is stale; regenerate it with {WRITE_FIXTURES}=1 python -m unittest "
                             "tests.test_event_follow_api")

    def test_the_page_read_fixtures(self):
        with self.client() as client:
            self.check_fixture("event-follow-none.json", self.follow(client))
            self.assertEqual(self.save(client).status_code, 201)
            self.check_fixture("event-follow-open.json", self.follow(client))
            self.assertEqual(self.close(client).status_code, 201)
            world.commit_version(self.folders, 2)
            shown = self.follow(client)
            self.assertEqual(shown["thread"]["line"], "updated_after_closing")
            self.check_fixture("event-follow-updated.json", shown)

def event_follow_ups_records(folder: Path) -> list[dict]:
    return follow_ups.history(folder, event_follow_ups.EVENTS)


if __name__ == "__main__":
    unittest.main()
