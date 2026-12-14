"""The desk's routes (desk_api) on SYNTHETIC folders: the follow-up read writes nothing, a note and a closing are each
one new record, a lost reply is settled from the saved record, every refusal has its exact reply shape, and the Desk
read (GET /api/desk) is served to the operator and an administrator and refused to a user. The replies the frontend
reader is tested against are captured here (SECOND_ORDER_WRITE_FRONTEND_FIXTURES=1 writes them; otherwise they are
compared by parsed JSON). Every text is a marked test value, never a view of the owner's."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import account_fakes  # noqa: E402
import bis_snapshot_fakes as bis_fakes  # noqa: E402
import fuels_fakes  # noqa: E402
import manual_event_fakes  # noqa: E402
import news_desk_fakes  # noqa: E402
import test_bis_snapshot as bis  # noqa: E402
import test_copper_research_api as copper  # noqa: E402
import test_follow_ups as ledger  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from market_fakes import Clock, fill_inbox, inbox_feeds, item_id  # noqa: E402
from second_order import (bis_snapshot, desk_freshness, desk_news, event_inbox, follow_ups, inbox_imports,  # noqa: E402
                          news_feeds, news_region, news_registry, news_reports, news_stories, news_views,
                          pilot_ledger)
from test_desk_news import import_chips  # noqa: E402
from test_desk_view import RULES, write_pilot, write_rules  # noqa: E402
from test_event_chain_api import BASE, FIXTURES, WRITE_FIXTURES  # noqa: E402
from test_event_chain_view import tree  # noqa: E402
from test_event_inbox import Network  # noqa: E402

NOW = datetime(2026, 11, 11, 15, 0, tzinfo=timezone.utc)
HEADERS = {"Origin": BASE, "x-second-order-follow-up": "1", "Content-Type": "application/json"}
AFTER = "/api/desk/follow-ups/after"
CLOSINGS = "/api/desk/follow-ups/closings"
NOTE = ledger.NOTE
CLOSING = ledger.CLOSING


class Desk(copper.Research):
    def setUp(self):
        super().setUp()
        self.inbox = self.root / "inbox"
        self.follow = self.root / "follow-ups"
        self.inbox_clock = Clock(NOW)
        view = fill_inbox(self.inbox, ledger.feeds(), self.inbox_clock)
        self.item_id = item_id(view, ledger.TITLE)
        self.other_id = item_id(view, ledger.OTHER_TITLE)

    def options(self):
        # Empty general chains and manual events folders in place of the committed content/chains and content/events, so
        # the captured replies hold none but the ones a test writes.
        return super().options() | {"follow_ups_dir": self.follow, "desk_clock": lambda: NOW,
                                    "chains_content": self.root / "general-chains",
                                    "manual_events_dir": self.root / "manual-events"}

    # ------------------------------------------------------------------ helpers

    def entry(self, ident=None) -> dict:
        from second_order import event_inbox
        view = event_inbox.inbox_view(self.inbox)
        return next(item for item in view["items"] + view["retained"] + view["imported"]
                    if item["id"] == (ident or self.item_id))

    def note_body(self, client, ident=None, **over) -> dict:
        item = self.entry(ident)
        latest = client.get(AFTER, params={"parent": "0" * 64}).json()["ledger"]["latest"]
        return {"parent_note_id": latest, "origin": {"item_id": item["id"], "content_sha256": item["content_sha256"]},
                "follows": None, "text": NOTE, "question": None, "expectation": None, "check_by": None} | over

    @staticmethod
    def put(client, path, body, headers=HEADERS):
        return client.post(path, content=json.dumps(body).encode("utf-8"), headers=headers)

    def save_note(self, client, ident=None, **over):
        return self.put(client, f"/api/events/inbox/{ident or self.item_id}/notes", self.note_body(client, ident, **over))

    def closing_body(self, client, closes, about=None, **over) -> dict:
        latest = client.get(AFTER, params={"parent": "0" * 64}).json()["ledger"]["latest"]
        return {"parent_note_id": latest, "about": about or {"kind": "event", "id": self.item_id}, "closes": closes,
                "text": CLOSING} | over

    def follow_view(self, client, ident=None) -> dict:
        reply = client.get(f"/api/events/inbox/{ident or self.item_id}/follow-up")
        self.assertEqual(reply.status_code, 200, reply.text)
        return reply.json()

    def folder_files(self) -> list[str]:
        return sorted(path.name for path in self.follow.iterdir()) if self.follow.is_dir() else []

    def check_fixture(self, name: str, reply: dict) -> None:
        text = json.dumps(reply, ensure_ascii=False)
        for path in (str(self.root), tempfile.gettempdir()):  # As written, and as JSON escapes its backslashes.
            self.assertNotIn(path, text, name)
            self.assertNotIn(json.dumps(path)[1:-1], text, name)
        path = FIXTURES / name
        if os.environ.get(WRITE_FIXTURES) == "1":
            path.write_bytes((json.dumps(reply, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        else:
            self.assertEqual(reply, json.loads(path.read_text(encoding="utf-8")),
                             f"{name} is stale; regenerate it with {WRITE_FIXTURES}=1 python -m unittest discover "
                             "-s tests -p test_desk_api.py")


class Notes(Desk):
    def test_a_note_is_saved_through_the_route_on_an_id_with_a_colon(self):
        self.assertIn(":", self.item_id)
        with self.app() as client:
            raw = self.save_note(client)
            self.assertEqual((raw.status_code, list(raw.json())), (201, ["record"]), raw.text)
            record = raw.json()["record"]
            self.assertEqual((record["about"], record["account"], record["saved_at"]),
                             ({"kind": "event", "id": self.item_id}, {"user_id": "local-operator",
                                                                       "username": "operator"},
                              "2026-11-11T15:00:00+00:00"))
            self.assertEqual(self.folder_files(), ["000001.json"])
            encoded = self.item_id.replace(":", "%3A")
            second = self.put(client, f"/api/events/inbox/{encoded}/notes",
                              self.note_body(client, parent_note_id=record["note_id"],
                                             text="TEST VALUE, not the owner's view: a second note."))
            self.assertEqual(second.status_code, 201, second.text)
            self.assertEqual(second.json()["record"]["about"]["id"], self.item_id)
            shown = client.get(f"/api/events/inbox/{encoded}/follow-up")
            self.assertEqual(shown.status_code, 200)
            self.assertEqual([item["note_id"] for item in shown.json()["records"]],
                             [record["note_id"], second.json()["record"]["note_id"]])
        self.assertEqual(self.folder_files(), ["000001.json", "000002.json"])

    def test_the_follow_up_read_writes_nothing_and_lists_the_note(self):
        with self.app() as client:
            empty = self.follow_view(client)
            self.assertEqual((empty["view_version"], empty["records"], empty["thread"], empty["held"]),
                             ("follow-up-view-0.2", [], None, True))
            self.assertFalse(self.follow.exists())
            saved = self.save_note(client, question=ledger.QUESTION).json()["record"]
            before = tree(self.root)
            shown = self.follow_view(client)
            self.assertEqual(self.follow_view(client), shown)
            self.assertEqual(before, tree(self.root))
        (listed,) = shown["records"]
        self.assertEqual((listed["note_id"], listed["text"], listed["on_latest"], listed["differs"]),
                         (saved["note_id"], NOTE, True, []))
        self.assertEqual((shown["thread"]["state"], shown["ledger"]["latest"]), ("open", saved["note_id"]))

    def test_a_write_without_the_header_or_the_account_binding_is_refused(self):
        with self.app() as client:
            body = self.note_body(client)
            path = f"/api/events/inbox/{self.item_id}/notes"
            bare = {key: value for key, value in HEADERS.items() if key != "x-second-order-follow-up"}
            self.assertEqual(self.put(client, path, body, bare).status_code, 403)
            self.assertEqual(self.put(client, path, body, {**HEADERS, "Origin": "http://evil.example"}).status_code,
                             403)
            self.assertEqual(self.put(client, CLOSINGS, self.closing_body(client, "f" * 64), bare).status_code, 403)
            wrong = {**HEADERS, "Content-Type": "text/plain"}
            self.assertEqual(self.put(client, path, body, wrong).status_code, 415)
            self.assertEqual(client.post(path, content=b"x" * 16_385, headers=HEADERS).status_code, 413)
        self.assertFalse(self.follow.exists())
        world = account_fakes.World(self.root / "accounts-world")
        admin, reader = world.ids["admin"], world.ids["reader-a"]
        write = {**HEADERS, "Origin": account_fakes.BASE}
        with TestClient(world.app(inbox=self.inbox, **self.options()), base_url=account_fakes.BASE) as client:
            login = client.post("/api/session/login", headers=account_fakes.SESSION_WRITE,
                                json={"username": "admin", "password": account_fakes.PASSWORDS["admin"]})
            self.assertEqual(login.status_code, 200)
            for path, body in ((f"/api/events/inbox/{self.item_id}/notes", self.note_body(client)),
                               (CLOSINGS, self.closing_body(client, "f" * 64))):
                unbound = self.put(client, path, body, write)
                self.assertEqual((unbound.status_code, unbound.json()["code"]), (428, "account_binding_required"))
                other = self.put(client, path, body, {**write, account_fakes.ACCOUNT: reader})
                self.assertEqual((other.status_code, other.json()["code"]), (401, "account_changed"))
            self.assertFalse(self.follow.exists())
            right = self.put(client, f"/api/events/inbox/{self.item_id}/notes", self.note_body(client),
                             {**write, account_fakes.ACCOUNT: admin})
            self.assertEqual(right.status_code, 201, right.text)
            self.assertEqual(right.json()["record"]["account"], {"user_id": admin, "username": "admin"})
        self.assertEqual(self.folder_files(), ["000001.json"])

    def test_a_stale_parent_answers_409_with_the_latest_id(self):
        with self.app() as client:
            first = self.save_note(client).json()["record"]
            for parent in (None, "0" * 64):
                refused = self.put(client, f"/api/events/inbox/{self.item_id}/notes",
                                   self.note_body(client, parent_note_id=parent))
                self.assertEqual((refused.status_code, set(refused.json())), (409, {"detail", "latest"}))
                self.assertEqual(refused.json()["latest"], first["note_id"])
        self.assertEqual(self.folder_files(), ["000001.json"])

    def test_refusals_have_their_exact_shapes(self):
        with self.app() as client:
            path = f"/api/events/inbox/{self.item_id}/notes"
            body = self.note_body(client)
            for change, status in (({"text": "x" * 2001}, 422), ({"check_by": "2026-11-10"}, 422),
                                   ({"follows": "f" * 64}, 422),
                                   ({"origin": {"item_id": self.other_id, "content_sha256": "0" * 64}}, 422)):
                reply = self.put(client, path, body | change)
                self.assertEqual((reply.status_code, list(reply.json())), (status, ["detail"]), change)
            # An origin whose entry id differs from the one in the path.
            elsewhere = self.put(client, "/api/events/inbox/eia-today:00000000000000000000/notes", body)
            self.assertEqual((elsewhere.status_code, list(elsewhere.json())), (422, ["detail"]))
            extra = client.post(path, content=json.dumps(body | {"saved_at": "2026-01-01"}).encode(), headers=HEADERS)
            self.assertEqual((extra.status_code, list(extra.json())), (422, ["detail"]))
        self.assertFalse(self.follow.exists())

    def test_an_entry_this_machine_does_not_hold_is_refused_with_nothing_written(self):
        absent = self.item_id.split(":")[0] + ":" + "0" * 20
        with self.app() as client:
            body = self.note_body(client, origin={"item_id": absent, "content_sha256": "0" * 64})
            refused = self.put(client, f"/api/events/inbox/{absent}/notes", body)
            self.assertEqual((refused.status_code, set(refused.json())), (409, {"detail", "latest"}))
            self.assertEqual((refused.json()["detail"], refused.json()["latest"]),
                             (follow_ups.NOT_HELD, None))
        self.assertFalse(self.follow.exists())

    def test_an_imported_snapshot_record_can_be_followed(self):
        sources = bis_fakes.write_snapshot(self.root / "sources", releases=bis_fakes.standard_releases())
        index = bis_snapshot.open_index(sources, self.root / "index", lambda: bis.CLOCK)[0]
        key = next(record["key"] for record in index["records"] if record["document"]["path"] == bis.CHIPS)
        inbox_imports.run_import(index, {"keys": [key], "decisions": {}}, self.inbox, lambda: bis.CLOCK)
        (imported,) = inbox_imports.items(self.inbox)[0]
        with self.app() as client:
            saved = self.save_note(client, imported["id"])
            self.assertEqual(saved.status_code, 201, saved.text)
            self.assertEqual(saved.json()["record"]["basis"]["event"]["location"], "imported")
            shown = self.follow_view(client, imported["id"])
        self.assertEqual((shown["held"], [item["note_id"] for item in shown["records"]]),
                         (True, [saved.json()["record"]["note_id"]]))
        # An imported record's versions are its entry files, numbered without an inbox archive.
        self.assertEqual((shown["current"]["version"], shown["archive"]), (1, {"state": "imported", "problem": None}))

    def test_a_user_session_is_refused_on_every_new_route(self):
        world = account_fakes.World(self.root / "accounts-world")
        with TestClient(world.app(inbox=self.inbox, **self.options()), base_url=account_fakes.BASE) as user:
            login = user.post("/api/session/login", headers=account_fakes.SESSION_WRITE,
                              json={"username": "reader-a", "password": account_fakes.PASSWORDS["reader-a"]})
            self.assertEqual(login.status_code, 200)
            write = {**HEADERS, "Origin": account_fakes.BASE, account_fakes.ACCOUNT: world.ids["reader-a"]}
            item = self.entry()
            body = {"parent_note_id": None, "origin": {"item_id": item["id"], "content_sha256": item["content_sha256"]},
                    "follows": None, "text": NOTE, "question": None, "expectation": None, "check_by": None}
            replies = [user.get(f"/api/events/inbox/{self.item_id}/follow-up"), user.get(AFTER),
                       self.put(user, f"/api/events/inbox/{self.item_id}/notes", body, write),
                       self.put(user, CLOSINGS, {"parent_note_id": None, "about": {"kind": "event", "id": self.item_id},
                                                 "closes": "f" * 64, "text": CLOSING}, write)]
            self.assertEqual([reply.status_code for reply in replies], [403] * 4)
        self.assertFalse(self.follow.exists())

    def test_a_server_without_accounts_saves_a_note_as_the_operator(self):
        with self.app() as client:
            record = self.save_note(client).json()["record"]
        self.assertEqual(record["account"], {"user_id": "local-operator", "username": "operator"})


class Closings(Desk):
    def test_a_closing_is_saved_and_a_stale_one_is_refused(self):
        with self.app() as client:
            note = self.save_note(client).json()["record"]
            stale = self.closing_body(client, note["note_id"], parent_note_id="0" * 64)
            refused = self.put(client, CLOSINGS, stale)
            self.assertEqual((refused.status_code, set(refused.json())), (409, {"detail", "latest"}))
            self.assertEqual(refused.json()["latest"], note["note_id"])
            self.assertEqual(self.folder_files(), ["000001.json"])
            saved = self.put(client, CLOSINGS, self.closing_body(client, note["note_id"]))
            self.assertEqual((saved.status_code, list(saved.json())), (201, ["record"]), saved.text)
            closing = saved.json()["record"]
            self.assertEqual((closing["record_kind"], closing["text"], closing["closes"]["note_id"],
                              closing["parent_note_id"]), ("closing", CLOSING, note["note_id"], note["note_id"]))
            self.assertEqual(self.follow_view(client)["thread"]["state"], "closed")
            # No thread is open now.
            none = self.put(client, CLOSINGS, self.closing_body(client, note["note_id"]))
            self.assertEqual((none.status_code, list(none.json())), (404, ["detail"]))
            # A newer note on an open thread: closing at the older note is refused.
            second = self.save_note(client, parent_note_id=closing["note_id"], text="TEST VALUE, not the owner's view: a later note.")
            self.assertEqual(second.status_code, 201, second.text)
            newer = self.put(client, CLOSINGS, self.closing_body(client, note["note_id"]))
            self.assertEqual((newer.status_code, newer.json()["latest"]), (409, second.json()["record"]["note_id"]))
        self.assertEqual(self.folder_files(), ["000001.json", "000002.json", "000003.json"])

    def test_closing_words_repeat_no_six_words_of_the_entry(self):
        with self.app() as client:
            note = self.save_note(client).json()["record"]
            six = " ".join(ledger.EXCERPT.split()[:6])
            refused = self.put(client, CLOSINGS, self.closing_body(client, note["note_id"], text=f"TEST VALUE, not the owner's view: {six}"))
            self.assertEqual((refused.status_code, list(refused.json())), (422, ["detail"]))
            self.assertIn("repeats 6 words of a source", refused.json()["detail"])
        self.assertEqual(self.folder_files(), ["000001.json"])

    def test_closing_the_copper_thread_leaves_the_copper_files_unchanged(self):
        about = {"kind": "comparison", "id": copper.COMPARISON}
        with self.app() as client:
            saved = self.put(client, f"{copper.PATH}/notes", self.body(client), copper.HEADERS)
            self.assertEqual(saved.status_code, 201, saved.text)
            note = saved.json()["record"]
            before_notes, before_world = tree(self.notes), tree(self.root / "world")
            quote = self.view(client)["comparisons"][0]["rows"][0]["earlier"]["quote"]
            repeated = self.put(client, CLOSINGS, self.closing_body(
                client, note["note_id"], about, text=f"TEST VALUE, not the owner's view: {' '.join(quote.split()[:6])}"))
            self.assertEqual(repeated.status_code, 422, repeated.text)
            closed = self.put(client, CLOSINGS, self.closing_body(client, note["note_id"], about))
            self.assertEqual(closed.status_code, 201, closed.text)
            self.assertEqual(closed.json()["record"]["closes"]["note_id"], note["note_id"])
            self.assertEqual((tree(self.notes), tree(self.root / "world")), (before_notes, before_world))
            self.assertEqual(self.folder_files(), ["000001.json"])
            # The thread is closed: a second closing finds no open thread.
            again = self.put(client, CLOSINGS, self.closing_body(client, note["note_id"], about))
            self.assertEqual(again.status_code, 404)

    def test_a_copper_closing_is_refused_when_the_copper_notes_cannot_be_read(self):
        about = {"kind": "comparison", "id": copper.COMPARISON}
        with self.app() as client:
            note = self.put(client, f"{copper.PATH}/notes", self.body(client), copper.HEADERS).json()["record"]
            (self.notes / "000001.json").write_bytes(b"not json")
            refused = self.put(client, CLOSINGS, self.closing_body(client, note["note_id"], about))
            self.assertEqual((refused.status_code, list(refused.json())), (404, ["detail"]))
        self.assertFalse(self.follow.exists())

    def test_the_closing_request_is_checked(self):
        with self.app() as client:
            body = self.closing_body(client, "f" * 64)
            for change in ({"about": {"kind": "thesis", "id": "Not An Id"}}, {"closes": "short"},
                           {"about": {"kind": "event", "id": self.item_id, "x": 1}}):
                reply = self.put(client, CLOSINGS, body | change)
                self.assertEqual((reply.status_code, list(reply.json())), (422, ["detail"]), change)
            extra = client.post(CLOSINGS, content=json.dumps(body | {"saved_at": "x"}).encode(), headers=HEADERS)
            self.assertEqual(extra.status_code, 422)
        self.assertFalse(self.follow.exists())


class Settle(Desk):
    def test_a_lost_reply_to_a_closing_is_settled_from_the_saved_record(self):
        with self.app() as client:
            note = self.save_note(client).json()["record"]
            request = self.closing_body(client, note["note_id"])
            self.put(client, CLOSINGS, request)  # The reply is discarded: the client only knows it never arrived.
            settled = client.get(AFTER, params={"parent": note["note_id"]})
            self.assertEqual(settled.status_code, 200)
            found = settled.json()["record"]
            self.assertEqual((found["record_kind"], found["text"], found["saved_at"]),
                             ("closing", CLOSING, "2026-11-11T15:00:00+00:00"))
            self.assertEqual(settled.json()["ledger"], {"state": "valid", "problem": None,
                                                        "latest": found["note_id"]})
            again = self.put(client, CLOSINGS, request)
            self.assertEqual((again.status_code, again.json()["latest"]), (409, found["note_id"]))
        self.assertEqual(self.folder_files(), ["000001.json", "000002.json"])
        self.assertEqual([item["record_kind"] for item in follow_ups.history(self.follow)], ["event_note", "closing"])

    def test_a_request_that_never_arrived_settles_as_nothing_saved(self):
        with self.app() as client:
            note = self.save_note(client).json()["record"]
            settled = client.get(AFTER, params={"parent": note["note_id"]}).json()
            self.assertEqual((settled["record"], settled["ledger"]["latest"]), (None, note["note_id"]))
            first = client.get(AFTER).json()
            self.assertEqual(first["record"]["note_id"], note["note_id"])
        self.assertEqual(self.folder_files(), ["000001.json"])

    def test_the_settle_read_with_nothing_saved_and_with_a_broken_ledger(self):
        with self.app() as client:
            self.assertEqual(client.get(AFTER).json(), {"view_version": "follow-up-settle-0.1", "record": None,
                                                        "ledger": {"state": "valid", "problem": None, "latest": None}})
            self.save_note(client)
            (self.follow / "000001.json").write_bytes(b"not json")
            before = tree(self.root)
            broken = client.get(AFTER)
            self.assertEqual(broken.status_code, 200)
            self.assertEqual((broken.json()["ledger"]["state"], broken.json()["record"],
                              broken.json()["ledger"]["latest"]), ("invalid", None, None))
            self.assertIn("inconsistent", broken.json()["ledger"]["problem"])
            self.assertEqual(before, tree(self.root))  # The read of a broken ledger writes nothing.
            self.assertEqual(self.folder_files(), ["000001.json"])

    def test_the_settle_read_refuses_a_parent_that_is_not_an_id(self):
        with self.app() as client:
            for parent in ("", "abc", "A" * 64, "g" * 64, "0" * 63, "0" * 65, " " + "0" * 63):
                reply = client.get(AFTER, params={"parent": parent})
                self.assertEqual((reply.status_code, list(reply.json())), (422, ["detail"]), parent)
        self.assertFalse(self.follow.exists())


class Fixtures(Desk):
    def test_frontend_fixtures_of_one_followed_entry(self):
        """The replies the frontend reader is tested against: captured from this producer, never hand-written."""
        with self.app() as client:
            self.check_fixture("follow-up-empty.json", self.follow_view(client))
            note = self.save_note(client, question=ledger.QUESTION, expectation=ledger.EXPECTATION,
                                  check_by="2026-11-20").json()["record"]
            self.check_fixture("follow-up-open.json", self.follow_view(client))
            self.assertEqual(self.put(client, CLOSINGS, self.closing_body(client, note["note_id"])).status_code, 201)
            closed = self.follow_view(client)
            self.assertEqual(closed["thread"]["state"], "closed")
            self.check_fixture("follow-up-closed.json", closed)
            after = client.get(AFTER, params={"parent": note["note_id"]}).json()
            self.assertEqual(after["record"]["record_kind"], "closing")
            self.check_fixture("follow-up-after-closing.json", after)
            none = client.get(AFTER, params={"parent": after["record"]["note_id"]}).json()
            self.assertIsNone(none["record"])
            self.check_fixture("follow-up-after-none.json", none)

    def test_frontend_fixture_of_a_note_on_version_1_of_2(self):
        with self.app() as client:
            self.save_note(client, question=ledger.QUESTION)
            self.inbox_clock.advance(hours=1)
            fill_inbox(self.inbox, ledger.feeds("Synthetic refinery margins article, revised",
                                                "Synthetic: refinery margins narrowed across the coastal region"),
                       self.inbox_clock)
            shown = self.follow_view(client)
            (listed,) = shown["records"]
            self.assertEqual((listed["saved_on"]["version"], listed["on_latest"]), (1, False))
            self.assertEqual((shown["current"]["version"], shown["current"]["versions"]), (2, 2))
            self.assertTrue(listed["differs"])
            self.check_fixture("follow-up-changed.json", shown)


COPPER_QUESTION = "TEST VALUE, not the owner's view: does the next quarterly report keep the same line?"


class DeskReads(Desk):
    """GET /api/desk on the copper world, the follow-ups tests' inbox, the fuels tests' snapshot, a SYNTHETIC pilot
    definition and a fixed copy of the freshness rules in place of the committed ones (create_app reads both paths
    when it is called), with a contact reader that reads no environment. The helpers only: the tests are below."""

    def setUp(self):
        super().setUp()
        fuels = fuels_fakes.write_world(self.root / "fuels")
        self.fuels_content, self.fuels_snapshots = fuels["content"], fuels["snapshots"]
        self.fuels_snapshot_id = fuels["snapshot_id"]
        for target, name, path in ((pilot_ledger, "DEFINITION", write_pilot(self.root / "fomc-pilot.json")),
                                   (desk_freshness, "RULES_PATH", write_rules(self.root / "freshness.json"))):
            patcher = patch.object(target, name, path)
            patcher.start()
            self.addCleanup(patcher.stop)

    def options(self):
        return super().options() | {"fuels_content": self.fuels_content, "fuels_snapshots": self.fuels_snapshots,
                                    "contact_reader": lambda: (None, None)}

    def desk(self, client) -> dict:
        reply = client.get("/api/desk")
        self.assertEqual(reply.status_code, 200, reply.text)
        return reply.json()

    @staticmethod
    def family(shown: dict, ident: str) -> dict:
        return next(item for item in shown["status"]["families"] if item["id"] == ident)

    def set_inbox_aside(self) -> None:
        """The inbox setUp filled moves away (its acquisition records are read-only files): none is held now."""
        self.inbox.rename(self.root / "inbox-set-aside")


class DeskRead(DeskReads):
    def test_the_desk_is_served_without_accounts_and_to_an_admin_and_refused_to_a_user(self):
        with self.app() as client:
            before = tree(self.root)
            shown = self.desk(client)
            self.assertEqual(before, tree(self.root))
        self.assertEqual((shown["view_version"], shown["provider_called"], shown["today"], shown["contact"]),
                         ("desk-view-0.9", False, "2026-11-11", {"state": "not_set", "origin": None, "problem": None}))
        self.assertEqual(self.family(shown, "publisher-feeds")["state"], "not_enabled")
        # The injected pilot (its next statement is 2026-12-16) and the fixed rules are the ones read.
        self.assertEqual([item["id"] for item in shown["follow_ups"]["hypotheses"]["items"]], ["fomc-2026-12-16"])
        self.assertEqual(shown["status"]["rules"]["sha256"], desk_freshness.rules_digest(RULES))
        world = account_fakes.World(self.root / "accounts-world")
        for username, status in (("admin", 200), ("reader-a", 403)):
            with TestClient(world.app(inbox=self.inbox, **self.options()), base_url=account_fakes.BASE) as client:
                login = client.post("/api/session/login", headers=account_fakes.SESSION_WRITE,
                                    json={"username": username, "password": account_fakes.PASSWORDS[username]})
                self.assertEqual(login.status_code, 200)
                reply = client.get("/api/desk")
                self.assertEqual(reply.status_code, status, reply.text)
                if status == 200:  # Accounts mode has a News desk: its refreshable publishers are members.
                    publishers = self.family(reply.json(), "publisher-feeds")
                    self.assertEqual(publishers["state"], "nothing_retrieved")
                    self.assertTrue(publishers["members"])

    def test_frontend_fixture_of_an_empty_desk(self):
        self.set_inbox_aside()
        (self.fuels_content / "notes" / "situation-0001.json").unlink()
        shutil.rmtree(self.fuels_snapshots)
        with self.app() as client:
            shown = self.desk(client)
        self.assertEqual((shown["news"]["state"], shown["follow_ups"]["threads"]["items"],
                          shown["follow_ups"]["closed"]["items"]), ("never_refreshed", [], []))
        self.assertEqual(self.family(shown, "fuel-prices")["state"], "nothing_retrieved")
        self.check_fixture("desk-empty.json", shown)

    def test_frontend_fixture_of_a_desk_with_news_follow_ups_and_status(self):
        with self.app() as client:
            note = self.save_note(client, question=ledger.QUESTION, expectation=ledger.EXPECTATION,
                                  check_by="2026-11-20")
            self.assertEqual(note.status_code, 201, note.text)
            other = self.save_note(client, self.other_id)
            self.assertEqual(other.status_code, 201, other.text)
            closed = self.put(client, CLOSINGS, self.closing_body(client, other.json()["record"]["note_id"],
                                                                  {"kind": "event", "id": self.other_id}))
            self.assertEqual(closed.status_code, 201, closed.text)
            saved = self.put(client, f"{copper.PATH}/notes", self.body(client, question=COPPER_QUESTION),
                             copper.HEADERS)
            self.assertEqual(saved.status_code, 201, saved.text)
            shown = self.desk(client)
        follow = shown["follow_ups"]
        self.assertEqual([(item["about"]["kind"], item["due"]) for item in follow["threads"]["items"]],
                         [("event", "later"), ("comparison", "undated")])
        self.assertEqual([item["about"]["id"] for item in follow["closed"]["items"]], [self.other_id])
        # The open thread's entry is Following; the closed one's offers Follow again.
        self.assertEqual({(item["id"], item["followed"], item["follow"])
                          for item in shown["news"]["items"] + shown["news"]["older"]},
                         {(self.item_id, True, False), (self.other_id, False, True)})
        self.check_fixture("desk-ready.json", shown)

    def test_frontend_fixture_of_a_desk_with_publisher_news(self):
        """Accounts mode with a SYNTHETIC news desk: publisher items, a hidden-by-default TechCrunch item, a pair of
        reports with one headline, an older arrival, and a publisher family last refreshed beyond its two days."""
        refreshed, tech = NOW - timedelta(days=5), news_registry.PUBLISHERS["techcrunch"].feed
        chosen = {key: publisher for key, publisher in news_desk_fakes.publishers().items()
                  if publisher.synthetic or key == "techcrunch" or key in event_inbox.SOURCES}
        archive = news_desk_fakes.item(news_desk_fakes.LEDGER.link_host, "archive",
                                       "Synthetic Ledger looks back at an old steel dispute", NOW - timedelta(days=30),
                                       "SYNTHETIC: A look back at an old dispute. It ended years ago.")
        answers = news_desk_fakes.trade_feeds(refreshed, ledger_extra=[archive])
        answers[tech.feed_url] = (200, news_desk_fakes.rss([news_desk_fakes.item(
            tech.link_host, "gadget", "SYNTHETIC: a gadget maker raises a round", refreshed - timedelta(hours=3),
            "SYNTHETIC: A start-up raised money. Its backers were not named.")], "SYNTHETIC TechCrunch"))
        desk = replace(news_desk_fakes.desk_in(self.root, chosen, news_desk_fakes.Feeds(answers)), inbox=self.inbox)
        news_feeds.refresh(desk.feeds, desk.fetcher, news_feeds.refreshable(chosen), lambda: refreshed)
        world = account_fakes.World(self.root / "news-world")
        with TestClient(world.app(inbox=self.inbox, desk=desk, **self.options()), base_url=account_fakes.BASE) as client:
            login = client.post("/api/session/login", headers=account_fakes.SESSION_WRITE,
                                json={"username": "admin", "password": account_fakes.PASSWORDS["admin"]})
            self.assertEqual(login.status_code, 200)
            shown = self.desk(client)
        news = shown["news"]
        self.assertEqual((news["state"], news["publishers_read"]), ("ready", True))
        everything = news["items"] + news["older"]
        hidden = [item for item in everything if item["default_hidden"]]
        self.assertEqual([item["source"] for item in hidden], ["techcrunch"])
        self.assertTrue(any(item["also"] for item in news["items"]))
        self.assertIn("Synthetic Ledger looks back at an old steel dispute", [item["title"] for item in news["older"]])
        self.assertIn("stale", [fault["kind"] for fault in news["faults"]])
        self.check_fixture("desk-news.json", shown)

    def test_frontend_fixture_of_a_desk_without_the_feed_contact(self):
        self.set_inbox_aside()
        event_inbox.refresh(self.inbox, Network(ledger.feeds()).fetcher(None), self.inbox_clock)
        with self.app() as client:
            shown = self.desk(client)
        feeds = self.family(shown, "official-feeds")
        self.assertEqual((feeds["state"], feeds["coverage"]["held"], feeds["coverage"]["members"]),
                         ("partial_coverage", 3, 5))
        self.check_fixture("desk-partial.json", shown)

    def test_frontend_fixture_of_a_desk_with_an_inconsistent_ledger(self):
        with self.app() as client:
            self.assertEqual(self.save_note(client).status_code, 201)
            (self.follow / "copied research note.json").write_bytes(b"{}")  # A stray file in the ledger's folder.
            shown = self.desk(client)
        follow = shown["follow_ups"]
        self.assertEqual((follow["ledger"]["state"], follow["threads"]["state"], follow["closed"]["state"]),
                         ("invalid", "unreadable", "unreadable"))
        self.assertEqual(shown["news"]["state"], "ready")
        self.check_fixture("desk-ledger-invalid.json", shown)

    def test_frontend_fixture_of_a_desk_whose_news_cannot_be_read(self):
        """The news area fails (here its builder raises, naming a path): it says so in its fixed sentence with the
        exception's class only, lists nothing, and the follow-ups and the data status still render."""
        with self.app() as client:
            note = self.save_note(client, question=ledger.QUESTION, check_by="2026-11-20")
            self.assertEqual(note.status_code, 201, note.text)
            with patch.object(desk_news, "news_area", side_effect=OSError(str(self.root))):
                shown = self.desk(client)
        news = shown["news"]
        self.assertEqual((news["state"], news["problem"], news["items"], news["older"], news["sources"]),
                         ("unreadable", "The news could not be read on this machine (OSError).", [], [], []))
        (thread,) = shown["follow_ups"]["threads"]["items"]
        self.assertEqual((thread["about"]["id"], thread["due"]), (self.item_id, "later"))
        self.assertEqual(self.family(shown, "official-feeds")["state"], "current")
        self.check_fixture("desk-news-unreadable.json", shown)


# ---------------------------------------------------------------- the Events home (desk-view-0.5)

HOME_NOW = datetime(2026, 11, 18, 12, 0, tzinfo=timezone.utc)  # Today is 18 Nov: the window reaches back to 4 Nov.
HOME_INBOX_AT = datetime(2026, 11, 17, 15, 0, tzinfo=timezone.utc)  # When the official feeds were refreshed.
HOME_FEEDS_AT = datetime(2026, 11, 17, 20, 0, tzinfo=timezone.utc)  # When the three publisher feeds were refreshed.
TWICE = "Synthetic board holds policy rate"  # Five headline words: the automatic match asks for at least four.
OCTOBER = "SYNTHETIC statement on the policy path"
WEIGH = "Synthetic traders weigh the October statement"
OUTAGE = "Synthetic refinery outage cuts regional supply"
UNDATED = "SYNTHETIC CPI release without a date"
NOTICE = "SYNTHETIC trade notice"
TALKS = "SYNTHETIC Israel and U.S. talks"
BANK = "SYNTHETIC Bank of Canada holds its policy rate"
FOUND = ("SYNTHETIC statement found by the refresh", "Wed, 18 Nov 2026 10:00:00 GMT")
HOME_PUBLISHERS = ("voa-news", "techcrunch", "boc-press")


def utc(month: int, day: int, hour: int = 12) -> datetime:
    return datetime(2026, month, day, hour, tzinfo=timezone.utc)


def home_inbox_feeds(*extra_fed: tuple[str, str], eia: tuple = (), wto: tuple = ()) -> dict:
    """The official feeds of the Events home's world: the Fed's October statement (the newsroom story's), two Fed
    statements with one title a day apart, a CPI release whose date is not stated, a WTO notice dated without a time
    and an EIA article; ``extra_fed``, ``eia`` and ``wto`` list entries after these in their feeds."""
    rfc822 = news_desk_fakes.rfc822
    return inbox_feeds(fed=[(OCTOBER, rfc822(utc(10, 20, 18))), (TWICE, rfc822(utc(11, 12))),
                            (TWICE, rfc822(utc(11, 13))), *extra_fed],
                       cpi=[(UNDATED, "")], wto=[(NOTICE, "Fri, 13 Nov 2026 00:00:00 GMT"), *wto],
                       eia=[(OUTAGE, "Mon, 16 Nov 2026  09:00:00 EST"), *eia])


def home_world(root: Path, inbox: Path, feeds: dict | None = None, voa: tuple = (),
               network=news_desk_fakes.Feeds) -> news_views.Desk:
    """The Events home's SYNTHETIC world on 18 Nov 2026 (desk-home.json). The official feeds above, refreshed on 17 Nov
    into ``inbox``, and the BIS fakes' chips record imported there; the VOA, TechCrunch and Bank of Canada feeds,
    refreshed that evening: a VOA report repeating the Fed's title, a VOA article on the October statement, a
    TechCrunch report whose headline names Israel and the U.S., and a Bank of Canada release of 20 Oct that lies only
    under Older events; and a newsroom story holding the October statement and the VOA article. Returns the news desk
    over ``inbox`` and folders under ``root``. ``feeds`` replaces the official feeds, ``voa`` lists VOA reports after
    its two, and ``network`` builds the simulated network that answers the publisher feeds from their answers (the
    browser-check launcher's records each request it is sent once the world is written)."""
    fill_inbox(inbox, feeds or home_inbox_feeds(), Clock(HOME_INBOX_AT))
    import_chips(inbox, root)
    chosen = {key: publisher for key, publisher in news_registry.PUBLISHERS.items()
              if key in event_inbox.SOURCES or key in HOME_PUBLISHERS}

    def feed(key: str, *entries: tuple[str, datetime]) -> tuple[str, tuple[int, bytes]]:
        source = chosen[key].feed
        return source.feed_url, (200, news_desk_fakes.rss([news_desk_fakes.item(
            source.link_host, f"synthetic-{n}", title, at, "SYNTHETIC: an excerpt for the test. It has a second "
            "sentence.") for n, (title, at) in enumerate(entries, start=1)], f"SYNTHETIC {chosen[key].name}"))

    answers = dict((feed("voa-news", (WEIGH, utc(11, 17)), (TWICE, utc(11, 12, 18)), *voa),
                    feed("techcrunch", (TALKS, utc(11, 15, 10))), feed("boc-press", (BANK, utc(10, 20, 14)))))
    desk = replace(news_desk_fakes.desk_in(root, chosen, network(answers)), inbox=inbox)
    news_feeds.refresh(desk.feeds, desk.fetcher, news_feeds.refreshable(chosen), lambda: HOME_FEEDS_AT)
    reports = news_reports.pool(inbox, desk.feeds, chosen)["reports"]
    october, weigh = (next(report for report in reports.values() if report["title"] == title)
                      for title in (OCTOBER, WEIGH))
    names = news_reports.publisher_names(chosen)
    for n, report in enumerate((october, weigh), start=1):  # Each in a story of its own, then one story.
        news_stories.group(desk.newsroom, {report["entry_id"]: report}, names, "synthetic-editor", HOME_FEEDS_AT,
                           f"home-group-{n:04d}")
    index = news_views.story_index(desk)
    news_stories.merge(desk.newsroom, index[weigh["entry_id"]], {
        "into": index[october["entry_id"]], "reason": "SYNTHETIC: an article on the statement",
        "idempotency_key": "home-merge-0001"}, "synthetic-editor", HOME_FEEDS_AT)
    return desk


def placed(listed: list[dict]) -> list[tuple]:
    return [(item["id"], item["at"], item["first_seen_at"], item["undated"]) for item in listed]


class HomeRead(DeskReads):
    """GET /api/desk as the Events home reads it, on 18 Nov 2026, from the Events home's world (the inbox setUp filled
    is set aside first)."""

    def options(self):
        return super().options() | {"desk_clock": lambda: HOME_NOW}

    def test_an_identical_inbox_refresh_keeps_the_home_rows(self):
        self.set_inbox_aside()
        clock = Clock(HOME_INBOX_AT)
        fill_inbox(self.inbox, home_inbox_feeds(), clock)
        with self.app() as client:
            first = self.desk(client)["news"]
            clock.advance(hours=18)
            fill_inbox(self.inbox, home_inbox_feeds(), clock)  # The same content, read again a day later.
            second = self.desk(client)["news"]
        self.assertEqual((placed(second["items"]), placed(second["older"])),
                         (placed(first["items"]), placed(first["older"])))
        self.assertEqual([(item["title"], item["undated"]) for item in first["items"] + first["older"]],
                         [(OUTAGE, False), (NOTICE, False), (TWICE, False), (TWICE, False), (UNDATED, True),
                          (OCTOBER, False)])
        self.assertEqual([item["updated_at"] for item in second["items"] + second["older"]], [None] * 6)
        self.assertEqual(second["facets"], first["facets"])

    def test_a_refresh_that_adds_an_entry_lists_it_in_both_reads(self):  # R1
        self.set_inbox_aside()
        clock = Clock(HOME_INBOX_AT)
        fill_inbox(self.inbox, home_inbox_feeds(), clock)
        with self.app() as client:
            before = self.desk(client)["news"]
            clock.moment = datetime(2026, 11, 18, 11, 0, tzinfo=timezone.utc)
            fill_inbox(self.inbox, home_inbox_feeds(FOUND), clock)
            after = self.desk(client)["news"]
            inbox = client.get("/api/inbox")
        self.assertEqual(inbox.status_code, 200, inbox.text)
        (row,) = [item for item in after["items"] + after["older"] if item["title"] == FOUND[0]]
        self.assertEqual(after["items"][0], row)  # The newest row of the feed.
        self.assertEqual((row["record"], row["analyze"], row["triage"], row["at"], row["internal_path"]),
                         ("inbox", True, True, "2026-11-18T10:00:00+00:00", desk_news.event_path(row["id"])))
        self.assertEqual([item["id"] for item in inbox.json()["items"]].count(row["id"]), 1)
        self.assertEqual((placed(after["items"][1:]), placed(after["older"])),
                         (placed(before["items"]), placed(before["older"])))

    def test_each_feed_member_gives_its_newest_publication_a_date_only_one_included(self):  # Ruling 10
        """The sources fold's feed members: the newest publication each feed holds, read as the home reads its rows (a
        stated instant, else a stated date not later than the first sighting), so the WTO's date-only notice counts and
        says so; a feed holding only an undated entry, or nothing, gives no date."""
        self.set_inbox_aside()
        fill_inbox(self.inbox, home_inbox_feeds(), Clock(HOME_INBOX_AT))
        with self.app() as client:
            shown = self.desk(client)
        members = {member["id"]: member for member in self.family(shown, "official-feeds")["members"]}
        self.assertEqual({key: (member["data_through"], member["data_basis"]) for key, member in members.items()},
                         {"fed-monetary": ("2026-11-13", None), "bls-empsit": (None, None), "bls-cpi": (None, None),
                          "eia-todayinenergy": ("2026-11-16", None), "wto-news": ("2026-11-13", "date_only")})
        self.assertEqual((members["wto-news"]["state"], members["wto-news"]["data_days"]), ("current", 5))
        others = [member for family in shown["status"]["families"] if family["id"] != "official-feeds"
                  for member in family["members"]]
        self.assertEqual({member["data_basis"] for member in others}, {None})

    def test_frontend_fixture_of_the_events_home(self):
        self.set_inbox_aside()
        event_feeds = home_inbox_feeds(eia=manual_event_fakes.HOME_EIA)  # The home's feeds and the event's own reports.
        desk = home_world(self.root / "home", self.inbox, event_feeds, manual_event_fakes.HOME_VOA)
        manual_event_fakes.write_home_event(self.root / "manual-events", self.inbox, self.fuels_snapshots,
                                            self.fuels_snapshot_id)
        world = account_fakes.World(self.root / "home-accounts")
        with TestClient(world.app(inbox=self.inbox, desk=desk, **self.options()), base_url=account_fakes.BASE) as client:
            login = client.post("/api/session/login", headers=account_fakes.SESSION_WRITE,
                                json={"username": "admin", "password": account_fakes.PASSWORDS["admin"]})
            self.assertEqual(login.status_code, 200)
            shown = self.desk(client)
        news = shown["news"]
        self.assertEqual((shown["view_version"], news["state"], news["publishers_read"], news["regions_problem"],
                          news["events_problem"]), ("desk-view-0.9", "ready", True, None, None))

        def rows(listed: list[dict]) -> list[tuple]:
            return [(item["title"], "event") if item["record"] == "event" else
                    (item["title"], item["record"], item["analyze"], item["triage"],
                     None if item["region"] is None else (item["region"]["code"], item["region"]["status"]),
                     [also["short_name"] for also in item["also"]]) for item in listed]

        us = ("us", "proposed")
        title = manual_event_fakes.HOME_EVENT_TITLE
        self.assertEqual(rows(news["items"]), [
            (WEIGH, "publisher", False, False, None, []),  # Its story's October statement is under Older events.
            (title, "event"),  # Placed by its update of 17 Nov 06:00, later than its reports.
            (OUTAGE, "inbox", True, True, None, []),
            (TALKS, "publisher", False, False, None, []),  # Words in a headline never give a region.
            (NOTICE, "inbox", True, True, None, []),
            (TWICE, "inbox", True, True, us, []),
            (TWICE, "inbox", True, True, us, ["Voice of America"]),
            (UNDATED, "inbox", True, True, us, [])])
        chips = next(item["title"] for item in news["older"] if item["record"] == "imported")
        self.assertEqual(rows(news["older"]), [
            (OCTOBER, "inbox", True, True, us, []),
            (BANK, "publisher", False, False, None, []),
            (chips, "imported", True, False, None, [])])
        # The event's four reports, on both sides of the window, are rows nowhere else: the two core reports (the one of
        # the window with VOA's repeat), the background report, and the one that does not verify as its state and item.
        (event,) = [item for item in news["items"] if item["record"] == "event"]
        *verified, unverified = event["members"] + event["background"]
        self.assertEqual((rows(event["members"]), rows(event["background"][:1])), (
            [(manual_event_fakes.HOME_RUNS, "inbox", True, True, None, ["Voice of America"]),
             (manual_event_fakes.HOME_SHARE, "inbox", True, True, None, [])],
            [(manual_event_fakes.HOME_BACKGROUND, "inbox", True, True, None, [])]))
        self.assertEqual((list(unverified), unverified["role"], unverified["state"], unverified["item"]["title"],
                          unverified["entry_id"]), (["entry_id", "role", "state", "title", "item"], "background",
                                                    "cannot_be_verified", manual_event_fakes.HOME_UNVERIFIED,
                                                    unverified["item"]["id"]))
        inside = {row["id"] for row in verified} | {unverified["entry_id"]}
        self.assertEqual({item["id"] for item in news["items"] + news["older"]} & inside, set())
        self.assertEqual(event["members"][1]["at_basis"], "dated")  # October's "EST" stamp: a date only.
        retrieved = manual_event_fakes.HOME_RETRIEVED.isoformat()
        self.assertEqual((event["id"], event["at"], event["version"], event["versions"], event["update"]["reason"],
                          event["update"]["on"], event["region"], event["faults"], event["times"], event["chain"]),
                         (f"event:{manual_event_fakes.HOME_EVENT}", retrieved, 2, 2, "new_observation", retrieved,
                          None, [], {"published": {"first": event["members"][1]["at"], "last": event["members"][0]["at"],
                                                   "count": 2}, "observed": {"price": "2026-11-03", "weekly": None}, "retrieved": retrieved},
                          {"id": "eia-refinery-runs", "version": 2, "path": "/events/chains/eia-refinery-runs"}))
        items = {item["title"]: item for item in news["items"] if item["record"] != "event"}
        self.assertEqual((items[NOTICE]["at_basis"], items[UNDATED]["undated"], items[TALKS]["default_hidden"]),
                         ("dated", True, True))
        self.assertEqual({title: item["details"]["credit_visible"] for title, item in items.items()},
                         {WEIGH: True, OUTAGE: True, TALKS: False, NOTICE: True, TWICE: False, UNDATED: False})
        facets = {row["short_name"]: (row["count"], row["older"]) for row in news["facets"]["publishers"]}
        # VOA's three: its article, its repeat of the Fed's title, and its repeat under the event's core report.
        self.assertEqual((facets["Bank of Canada"], facets["BIS"], facets["Voice of America"], facets["EIA"]),
                         ((0, 1), (0, 1), (3, 0), (2, 0)))
        self.assertNotIn("Manual event", facets)
        imported = news["older"][2]
        self.assertEqual((imported["kind"], imported["short_name"], imported["details"]["import_label"]),
                         ("Press release", "BIS", "Imported from a retained BIS snapshot, not a live feed"))
        self.assertEqual(news["scopes"], news_region.scope_lines(news_region.read_regions())[:-1])  # No CBS folder.
        self.check_fixture("desk-home.json", shown)


if __name__ == "__main__":
    unittest.main()
