"""The expectation trial's round routes (fuels_round_api) and the rounds in the desk and fuels views, served by
create_app on SYNTHETIC folders: a note, an expectation and a closing are each one record in the round ledger and
nothing in the follow-ups folder; every refusal has the follow-up routes' shape and binding; a lost reply is settled
from the round ledger; the desk view (desk-view-0.8) and the fuels view (fuels-view-0.7) carry the rounds' lines and
keep every other part as it was; the FOMC pilot is untouched; and no read fetches. Every text of the owner's is a
marked test value."""
from datetime import datetime, timedelta, timezone
import inspect
import json
from pathlib import Path
import socket
import unittest
from unittest import mock
from urllib.parse import quote

import account_fakes
import test_desk_api as desk
from fastapi import FastAPI
from fastapi.testclient import TestClient
import round_world
from round_world import (CLOSING, EXPECTATION, ROUND_1, ROUND_2, evidence_of, note, write_changed_terms,
                         write_proposed_trial,
                         write_standing, write_trial, write_weekly)
from second_order import (follow_ups, fuels_api, fuels_round_api, fuels_round_notes, fuels_round_view, fuels_sources,
                          fuels_trial, fuels_view, pilot_ledger)
from second_order.api import create_app
from second_order.desk_api import MAX_BODY

ROOT = Path(__file__).resolve().parent.parent
PILOT = ROOT / "content" / "pilot" / "fomc-pilot.json"
HEADERS = desk.HEADERS
AFTER = "/api/watch/rounds/after"
ANY = "a" * 64  # a digest of the right form, for requests that are refused before the evidence is looked at
UNKNOWN = "eia-weekly:WDISTUS1:2026-11-13"  # a Friday that no round of the trial file names
EMPTY = {"state": "ready", "problem": None, "items": []}
HELD = {"2026-10-09": "104511", "2026-10-16": "103907", "2026-10-23": "102824", "2026-10-30": "99259"}
# SYNTHETIC levels listed under terms that no longer match the committed record: none of them may leave the server.
UNVERIFIED = {"2026-10-09": "97531", "2026-10-16": "97642", "2026-10-23": "97753", "2026-10-30": "98765"}


def path(round_id: str, kind: str | None = None) -> str:
    """The round's address as the page sends it: the id percent-encoded."""
    return "/api/watch/rounds/" + quote(round_id, safe="") + (f"/{kind}" if kind else "")


def closing(parent: str | None, closes: str, verdict: dict | None = None) -> dict:
    return round_world.closing(parent_note_id=parent, closes=closes, verdict=verdict)


def apart(reply: dict, *keys: str) -> dict:
    """The reply without the rounds: the top-level key "rounds", or follow_ups' "rounds" with ("follow_ups",)."""
    if keys:
        return {**reply, keys[0]: {key: value for key, value in reply[keys[0]].items() if key != "rounds"}}
    return {key: value for key, value in reply.items() if key != "rounds"}


class Rounds(desk.DeskReads):
    """The Desk tests' SYNTHETIC world (copper, inbox, follow-ups, fuels prices, a SYNTHETIC pilot) with an approved
    two-round trial file, an empty round ledger and no weekly snapshot, all in the test's folder. The server's clock is
    the Desk tests' NOW, 11 Nov 2026 15:00 UTC: round 1's window closed on 4 Nov and round 2's closes at 15:30 today."""

    def setUp(self):
        super().setUp()
        self.trial = write_trial(self.root / "expectation-trial.json")
        self.rounds = self.root / "release-rounds"
        self.weekly = self.root / "fuels-weekly"

    def options(self):
        return super().options() | {"round_trial": self.trial, "round_notes_dir": self.rounds,
                                    "fuels_weekly": self.weekly}

    def latest(self, client) -> str | None:
        return client.get(AFTER).json()["ledger"]["latest"]

    def save(self, client, round_id: str = ROUND_2, headers=HEADERS, **fields):
        digest = evidence_of(self.weekly)["sha256"]  # what a read of the round issues, with no snapshot held
        return self.put(client, path(round_id, "notes"),
                        note(parent_note_id=self.latest(client), **{"evidence_sha256": digest, **fields}), headers)

    def close(self, client, closes: str, round_id: str = ROUND_2, headers=HEADERS):
        return self.put(client, path(round_id, "closings"), closing(self.latest(client), closes), headers)

    def read(self, client, round_id: str = ROUND_2) -> dict:
        reply = client.get(path(round_id))
        self.assertEqual(reply.status_code, 200, reply.text)
        return reply.json()

    def fuels(self, client) -> dict:
        reply = client.get("/api/fuels")
        self.assertEqual(reply.status_code, 200, reply.text)
        return reply.json()

    def ledger_files(self) -> list[str]:
        return sorted(item.name for item in self.rounds.iterdir()) if self.rounds.is_dir() else []


class StandingWrites(Rounds):
    """The same world with an approved standing round file from the week ending 13 Nov, the server's clock at 12 Nov."""

    def setUp(self):
        super().setUp()
        self.standing = write_standing(self.root / "standing-round.json")

    def options(self):
        return super().options() | {"round_standing": self.standing,
                                    "desk_clock": lambda: datetime(2026, 11, 12, 12, tzinfo=timezone.utc)}

    def test_a_note_on_a_standing_round_is_saved_through_the_route(self):
        with self.app() as client:
            saved = self.save(client, UNKNOWN, expectation=EXPECTATION)
            self.assertEqual(saved.status_code, 201, saved.text)
            self.assertEqual(saved.json()["record"]["basis"]["round"], 3)
            shown = self.read(client, UNKNOWN)
            self.assertEqual((shown["schedule_file"], shown["state"]), ("standing", "expectation_recorded"))


class Writes(Rounds):
    def test_save_read_close(self):
        with self.app() as client:
            self.assertEqual(self.read(client)["state"], "open")
            saved = self.save(client, expectation=EXPECTATION)
            self.assertEqual((saved.status_code, list(saved.json())), (201, ["record"]), saved.text)
            record = saved.json()["record"]
            self.assertEqual((record["record_kind"], record["about"], record["expectation"], record["saved_at"],
                              record["account"], record["basis"]["timing"]),
                             ("release_note", {"kind": "release", "id": ROUND_2}, EXPECTATION,
                              "2026-11-11T15:00:00+00:00", {"user_id": "local-operator", "username": "operator"},
                              "before"))
            shown = self.read(client)
            self.assertEqual((shown["state"], shown["expectation_of_record"]["note_id"],
                              shown["expectation_of_record"]["expectation"]),
                             ("expectation_recorded", record["note_id"], EXPECTATION))
            closed = self.close(client, record["note_id"])
            self.assertEqual((closed.status_code, list(closed.json())), (201, ["record"]), closed.text)
            self.assertEqual(closed.json()["record"]["closes"], {"ledger": "rounds", "note_id": record["note_id"]})
            shown = self.read(client)
            self.assertEqual((shown["state"], shown["thread"]["state"]), ("closed", "closed"))
            self.assertEqual(shown["expectation_of_record"]["note_id"], record["note_id"])
        self.assertEqual(self.ledger_files(), ["000001.json", "000002.json"])
        self.assertFalse(self.follow.exists())  # nothing under the follow-ups folder

    def test_post_note_with_the_issued_digest_saves(self):
        with self.app() as client:
            issued = evidence_of(self.weekly)
            saved = self.save(client, evidence_sha256=issued["sha256"])
            self.assertEqual(saved.status_code, 201, saved.text)
            basis = saved.json()["record"]["basis"]
            self.assertEqual((saved.json()["record"]["record_version"], basis["evidence_sha256"], basis["shown"],
                              basis["snapshot_ids"]),
                             ("release-note-0.2", issued["sha256"], issued["shown"], issued["snapshot_ids"]))

    def test_post_note_with_a_stale_or_malformed_digest_refuses_and_writes_nothing(self):
        with self.app() as client:
            stale = self.save(client, evidence_sha256=ANY)
            self.assertEqual((stale.status_code, stale.json()),
                             (409, {"detail": fuels_round_notes.EVIDENCE_CHANGED, "latest": None}))
            malformed = self.save(client, evidence_sha256="A" * 64)
            self.assertEqual((malformed.status_code, malformed.json()), (422, {"detail": fuels_round_notes.EVIDENCE_FORM}))
        self.assertEqual(self.ledger_files(), [])

    def test_the_defaults_are_the_committed_trial_file_and_the_private_round_ledger(self):
        parameters = inspect.signature(create_app).parameters
        self.assertEqual((parameters["round_trial"].default, parameters["round_notes_dir"].default),
                         (fuels_trial.TRIAL_PATH, fuels_round_notes.ROUNDS_DIR))

    def test_refusals(self):
        with self.app() as client:
            bare = {key: value for key, value in HEADERS.items() if key != "x-second-order-follow-up"}
            for kind, body in (("notes", note(expectation=EXPECTATION, evidence_sha256=ANY)), ("closings", closing(None, "f" * 64))):
                target = path(ROUND_2, kind)
                missing = self.put(client, target, body, bare)
                self.assertEqual((missing.status_code, missing.json()),
                                 (403, {"detail": "The round request action header is missing"}), kind)
                foreign = self.put(client, target, body, {**HEADERS, "Origin": "http://evil.example"})
                self.assertEqual(foreign.status_code, 403, kind)
                self.assertEqual(self.put(client, target, body, {**HEADERS, "Content-Type": "text/plain"}).status_code,
                                 415, kind)
                large = client.post(target, content=b"x" * 16_385, headers=HEADERS)
                self.assertEqual((large.status_code, large.json()),
                                 (413, {"detail": "A round request is limited to 16384 bytes"}), kind)
                unknown = self.put(client, target, body | {"saved_at": "2026-11-01T00:00:00+00:00"})
                self.assertEqual((unknown.status_code, list(unknown.json())), (422, ["detail"]), kind)
            self.assertEqual(self.ledger_files(), [])
            late = self.save(client, ROUND_1, expectation=EXPECTATION)  # round 1's window closed on 4 Nov
            self.assertEqual((late.status_code, late.json()), (422, {"detail": fuels_round_notes.AFTER_TIME}))
            first = self.save(client).json()["record"]
            for kind, body in (("notes", note(evidence_sha256=ANY)), ("closings", closing(None, first["note_id"]))):
                stale = self.put(client, path(ROUND_2, kind), body)
                self.assertEqual((stale.status_code, set(stale.json()), stale.json()["latest"]),
                                 (409, {"detail", "latest"}, first["note_id"]), kind)
            for round_id in (UNKNOWN, "not-a-round", "eia-weekly:WDISTUS1:2026-13-45", "after-all"):
                gone = client.get(path(round_id))
                self.assertEqual((gone.status_code, gone.json()), (404, {"detail": "No round with that id"}), round_id)
            for kind, body in (("notes", note(parent_note_id=first["note_id"], evidence_sha256=ANY)),
                               ("closings", closing(first["note_id"], first["note_id"]))):
                for round_id in (UNKNOWN, "not-a-round"):
                    gone = self.put(client, path(round_id, kind), body)
                    self.assertEqual((gone.status_code, list(gone.json())), (404, ["detail"]), (kind, round_id))
        self.assertEqual(self.ledger_files(), ["000001.json"])
        self.assertFalse(self.follow.exists())

    def test_accounts_binding(self):
        """A26: with SYNTHETIC accounts, a write that names no account is refused here (428) and one that names
        another account before any route runs (401), for both writes, as for the follow-up writes."""
        world = account_fakes.World(self.root / "accounts-world")
        admin, reader = world.ids["admin"], world.ids["reader-a"]
        write = {**HEADERS, "Origin": account_fakes.BASE}
        with TestClient(world.app(inbox=self.inbox, **self.options()), base_url=account_fakes.BASE) as client:
            login = client.post("/api/session/login", headers=account_fakes.SESSION_WRITE,
                                json={"username": "admin", "password": account_fakes.PASSWORDS["admin"]})
            self.assertEqual(login.status_code, 200)
            for kind, body in (("notes", note(evidence_sha256=ANY)), ("closings", closing(None, "f" * 64))):
                unbound = self.put(client, path(ROUND_2, kind), body, write)
                self.assertEqual((unbound.status_code, unbound.json()["code"]), (428, "account_binding_required"),
                                 kind)
                other = self.put(client, path(ROUND_2, kind), body, {**write, account_fakes.ACCOUNT: reader})
                self.assertEqual((other.status_code, other.json()["code"]), (401, "account_changed"), kind)
            self.assertEqual(self.ledger_files(), [])
            bound = {**write, account_fakes.ACCOUNT: admin}
            saved = self.save(client, headers=bound)
            self.assertEqual(saved.status_code, 201, saved.text)
            self.assertEqual(saved.json()["record"]["account"], {"user_id": admin, "username": "admin"})
            closed = self.close(client, saved.json()["record"]["note_id"], headers=bound)
            self.assertEqual(closed.status_code, 201, closed.text)
        self.assertEqual(self.ledger_files(), ["000001.json", "000002.json"])
        self.assertFalse(self.follow.exists())

    def test_settle_after(self):
        with self.app() as client:
            self.assertEqual(client.get(AFTER).json(),
                             {"view_version": "round-settle-0.1",
                              "ledger": {"state": "valid", "problem": None, "latest": None}, "record": None})
            first = self.save(client).json()["record"]
            self.assertEqual(client.get(AFTER).json()["record"], first)  # no parent: the first record
            self.assertIsNone(client.get(AFTER, params={"parent": first["note_id"]}).json()["record"])
            closed = self.close(client, first["note_id"]).json()["record"]
            after = client.get(AFTER, params={"parent": first["note_id"]}).json()
            self.assertEqual((after["view_version"], after["ledger"]["latest"], after["record"]),
                             ("round-settle-0.1", closed["note_id"], closed))
            for parent in ("", "abc", "A" * 64, "g" * 64, "0" * 63, "0" * 65):
                malformed = client.get(AFTER, params={"parent": parent})
                self.assertEqual((malformed.status_code, list(malformed.json())), (422, ["detail"]), parent)
        self.assertFalse(self.follow.exists())

    def test_a_read_that_cannot_be_served_keeps_its_status_or_names_only_the_exception_type(self):
        with self.app() as client:
            refused = fuels_sources.FuelsRefused(503, "SYNTHETIC: the trial file is refused")
            with mock.patch.object(fuels_round_api, "round_view", side_effect=refused):
                reply = client.get(path(ROUND_2))
            self.assertEqual((reply.status_code, reply.json()), (503, {"detail": "SYNTHETIC: the trial file is refused"}))
            with mock.patch.object(fuels_round_api, "round_view", side_effect=PermissionError("C:/secret/place")):
                reply = client.get(path(ROUND_2))
            self.assertEqual((reply.status_code, reply.json()),
                             (500, {"detail": "The local records could not be read (PermissionError)"}))
            self.assertNotIn("secret", reply.text)
            # A malformed record that fails while the read is built, as fuels_api answers it: the class only.
            for error in (ValueError("C:/secret/value"), KeyError("secret-key"), TypeError("secret type")):
                with self.subTest(type(error).__name__):
                    with mock.patch.object(fuels_round_api, "round_view", side_effect=error):
                        reply = client.get(path(ROUND_2))
                    self.assertEqual((reply.status_code, reply.json()),
                                     (500, {"detail": f"The local records are malformed ({type(error).__name__})"}))
                    self.assertNotIn("secret", reply.text)

    def test_a_round_only_in_the_ledger_is_still_served(self):
        with self.app() as client:
            saved = self.save(client, expectation=EXPECTATION).json()["record"]
            trial = json.loads(self.trial.read_text(encoding="utf-8"))
            trial["rounds"] = [one for one in trial["rounds"] if one["week_ending"] != "2026-11-06"]
            self.trial.write_bytes(json.dumps(trial).encode("utf-8"))
            reply = client.get(path(ROUND_2))
        self.assertEqual(reply.status_code, 200, reply.text)
        self.assertEqual(reply.json()["state"], "not_in_file")
        self.assertEqual(reply.json()["expectation_of_record"]["note_id"], saved["note_id"])

    def test_a_user_session_is_refused_on_every_round_route(self):
        world = account_fakes.World(self.root / "accounts-world")
        with TestClient(world.app(inbox=self.inbox, **self.options()), base_url=account_fakes.BASE) as user:
            login = user.post("/api/session/login", headers=account_fakes.SESSION_WRITE,
                              json={"username": "reader-a", "password": account_fakes.PASSWORDS["reader-a"]})
            self.assertEqual(login.status_code, 200)
            write = {**HEADERS, "Origin": account_fakes.BASE, account_fakes.ACCOUNT: world.ids["reader-a"]}
            replies = [user.get(path(ROUND_2)), user.get(AFTER),
                       self.put(user, path(ROUND_2, "notes"), note(expectation=EXPECTATION, evidence_sha256=ANY), write),
                       self.put(user, path(ROUND_2, "closings"), closing(None, "f" * 64), write)]
            self.assertEqual([reply.status_code for reply in replies], [403] * 4)
        self.assertEqual(self.ledger_files(), [])


class Views(Rounds):
    def test_desk_view_carries_the_rounds(self):
        """A25: My tracking's rounds group carries each round's state (never the ledger's due word); the rest of the
        Desk is the same with and without round records, and a malformed trial file makes only the group unreadable."""
        with self.app() as client:
            before = self.desk(client)
            group = before["follow_ups"]["rounds"]
            self.assertEqual(before["view_version"], "desk-view-0.9")
            self.assertEqual((group["state"], group["problem"], [item["id"] for item in group["items"]]),
                             ("ready", None, [ROUND_1, ROUND_2]))
            self.assertEqual([item["state"] for item in group["items"]], ["waiting", "open"])
            self.save(client, expectation=EXPECTATION)
            after = self.desk(client)
            items = after["follow_ups"]["rounds"]["items"]
            self.assertEqual([item["state"] for item in items], ["waiting", "expectation_recorded"])
            self.assertEqual([item["state"] for item in items],
                             [self.read(client, ROUND_1)["state"], self.read(client, ROUND_2)["state"]])
            self.assertTrue(all("due" not in item for item in items))
            for name in ("threads", "hypotheses", "ledger", "closed", "chains"):
                self.assertEqual(after["follow_ups"][name], before["follow_ups"][name], name)
            self.assertEqual(apart(after, "follow_ups"), apart(before, "follow_ups"))
            trial = json.loads(self.trial.read_text(encoding="utf-8"))
            trial["rounds"][0]["week_ending"] = "2026-10-29"
            self.trial.write_bytes(json.dumps(trial).encode("utf-8"))
            broken = self.desk(client)
        group = broken["follow_ups"]["rounds"]
        self.assertEqual((group["state"], group["items"]), ("unreadable", []))
        self.assertIn("round 1: week_ending 2026-10-29 is not a Friday", group["problem"])
        self.assertEqual(apart(broken, "follow_ups"), apart(before, "follow_ups"))

    def test_fuels_view_carries_the_rounds(self):
        """A24, A25: the fuels view's rounds part beside events; every other part (the barrel, the crack history and
        Situation Now included) is the same with and without round records, and with a round ledger that cannot be
        read, which gives the part one sentence."""
        with self.app() as client:
            before = self.fuels(client)
            self.assertEqual(before["view_version"], "fuels-view-0.7")
            self.assertEqual(list(before)[-2:], ["events", "rounds"])
            self.assertEqual([(item["id"], item["state"]) for item in before["rounds"]["items"]],
                             [(ROUND_1, "waiting"), (ROUND_2, "open")])
            self.assertEqual((before["barrel"]["state"], bool(before["crack_history"]), before["situation"]["state"]),
                             ("computed", True, "computed"))
            self.save(client, expectation=EXPECTATION)
            after = self.fuels(client)
            self.assertEqual(after["rounds"]["items"][1]["state"], "expectation_recorded")
            for key in ("barrel", "crack_history", "situation"):
                self.assertEqual(after[key], before[key], key)
            self.assertEqual(apart(after), apart(before))
            (self.rounds / "000002.json").write_bytes(b"{}")
            broken = self.fuels(client)
        self.assertEqual((broken["rounds"]["state"], broken["rounds"]["items"]), ("unreadable", []))
        self.assertIn("inconsistent", broken["rounds"]["problem"])
        self.assertEqual(apart(broken), apart(before))
        # Without the trial's folders the part is the empty group.
        self.assertEqual(fuels_view.view(self.fuels_content, self.fuels_snapshots)["rounds"], EMPTY)

    def test_any_error_in_the_rounds_read_makes_only_the_group_unreadable(self):
        """A rounds read that fails in any way (here a KeyError) is one fixed sentence naming only the type; the desk
        and the fuels view answer 200 and every other part is as it was."""
        with self.app() as client:
            desk_before, fuels_before = self.desk(client), self.fuels(client)
            with mock.patch.object(fuels_round_view, "rounds_group", side_effect=KeyError("secret-key")):
                desk_after, fuels_after = self.desk(client), self.fuels(client)
        problem = "The rounds could not be read on this machine (KeyError)."
        expected = {"state": "unreadable", "problem": problem, "items": []}
        self.assertEqual(desk_after["follow_ups"]["rounds"], expected)
        self.assertEqual(fuels_after["rounds"], expected)
        self.assertNotIn("secret-key", json.dumps([desk_after, fuels_after]))
        self.assertEqual(apart(desk_after, "follow_ups"), apart(desk_before, "follow_ups"))
        self.assertEqual(apart(fuels_after), apart(fuels_before))

    def test_the_fuels_route_without_a_clock_reads_at_the_real_time(self):
        """add_routes given the rounds and no clock does not fail every read: it takes the real clock."""
        app = FastAPI()
        folders = fuels_round_view.RoundFolders(trial=self.trial, ledger=self.rounds, weekly=self.weekly,
                                                content=self.fuels_content)
        fuels_api.add_routes(app, self.fuels_content, self.fuels_snapshots, rounds=folders)
        with TestClient(app) as client:
            reply = client.get("/api/fuels")
        self.assertEqual(reply.status_code, 200, reply.text)
        self.assertEqual(len(reply.json()["rounds"]["items"]), 2)

    def pilot_ledger_output(self) -> list:
        """What the pilot-ledger command prints (pilot_ledger.ledger, and its --table form) for the committed
        definition and the SYNTHETIC one this Desk reads, from the store this app reads (none here), at the Desk's
        clock."""
        out = []
        for definition in (PILOT, pilot_ledger.DEFINITION):
            result = pilot_ledger.ledger(pilot_ledger.load_definition(definition), None, clock=lambda: desk.NOW)
            out += [result, pilot_ledger.table(result)]
        return out

    def test_pilot_untouched(self):
        """A23: the committed pilot file (and the SYNTHETIC one this Desk reads) keep their bytes, the pilot-ledger
        output is the same, and the pilot's line in My tracking is the same with and without round records."""
        committed, read = PILOT.read_bytes(), (self.root / "fomc-pilot.json").read_bytes()
        printed = self.pilot_ledger_output()
        self.assertTrue(all(result["statements"] for result in printed[0::2]))
        self.assertTrue(all(text.startswith("FOMC pilot ledger") for text in printed[1::2]))
        with self.app() as client:
            before = self.desk(client)["follow_ups"]["hypotheses"]
            self.assertEqual([item["id"] for item in before["items"]], ["fomc-2026-12-16"])
            first = self.save(client, expectation=EXPECTATION).json()["record"]
            self.assertEqual(self.close(client, first["note_id"]).status_code, 201)
            self.assertEqual(self.save(client, ROUND_1).status_code, 201)
            after = self.desk(client)["follow_ups"]["hypotheses"]
        self.assertEqual(after, before)
        self.assertEqual(self.pilot_ledger_output(), printed)
        self.assertEqual((PILOT.read_bytes(), (self.root / "fomc-pilot.json").read_bytes()), (committed, read))
        self.assertEqual(self.ledger_files(), ["000001.json", "000002.json", "000003.json"])

    def test_reads_never_fetch(self):
        """A22: with every connection and name lookup refused, the round reads, the Desk and the fuels page answer,
        write nothing and say provider_called false. The socket class itself stays: the test client's own event loop
        checks its sockets against it (asyncio's proactor on Windows), so its connecting methods are refused instead,
        as the Desk and fuels tests refuse them."""
        write_weekly(self.weekly, datetime(2026, 11, 5, 6, tzinfo=timezone.utc), HELD)  # round 1's week, held
        refused = AssertionError("a read opened a connection")
        with self.app() as client:
            self.assertEqual(self.save(client, expectation=EXPECTATION).status_code, 201)
            before = desk.tree(self.root)
            # Not socket.socket itself: asyncio's Windows proactor checks its own sockets against that class.
            with mock.patch.object(socket.socket, "connect", side_effect=refused), \
                    mock.patch.object(socket.socket, "connect_ex", side_effect=refused), \
                    mock.patch("socket.getaddrinfo", side_effect=refused):
                replies = {target: client.get(target) for target in (path(ROUND_1), path(ROUND_2), "/api/desk",
                                                                     "/api/fuels")}
            self.assertEqual(desk.tree(self.root), before)
        for target, reply in replies.items():
            self.assertEqual(reply.status_code, 200, (target, reply.text))
            self.assertIs(reply.json()["provider_called"], False, target)
        self.assertEqual((replies[path(ROUND_1)].json()["state"], replies[path(ROUND_2)].json()["state"]),
                         ("figure_held", "expectation_recorded"))
        self.assertEqual([item["state"] for item in replies["/api/desk"].json()["follow_ups"]["rounds"]["items"]],
                         ["figure_held", "expectation_recorded"])


class Verdicts(Rounds):
    """Round 2 (the week ending 6 Nov) with an expectation saved at the server's clock, 11 Nov 15:00 UTC, before its
    window closes at 15:30; the figure arrives, or does not, as each test writes the snapshots."""
    WEEK = "2026-11-06"

    def setUp(self):
        super().setUp()
        write_weekly(self.weekly, datetime(2026, 11, 5, 6, tzinfo=timezone.utc), HELD)

    def snapshot(self, day: int, value: str | None) -> str:
        return write_weekly(self.weekly, datetime(2026, 11, day, 6, tzinfo=timezone.utc), {**HELD, self.WEEK: value})

    def against(self, client) -> dict:
        """The observation the page would send, as the read of the round states it."""
        figure = self.read(client)["figure"]
        if figure["state"] == "no_value":
            return {"snapshot_id": figure["first_null"]["snapshot_id"], "week": self.WEEK, "value_state": "no_value",
                    "value": None, "newest_revision_snapshot_id": None}
        return {"snapshot_id": figure["first_value"]["snapshot_id"], "week": self.WEEK, "value_state": "value",
                "value": figure["first_value"]["value"],
                "newest_revision_snapshot_id": figure["revisions"][-1]["snapshot_id"] if figure["revisions"] else None}

    def verdict_close(self, client, note_id: str, verdict):
        return self.put(client, path(ROUND_2, "closings"), closing(self.latest(client), note_id, verdict), HEADERS)

    def test_closing_with_the_figure_read_now_saves(self):
        with self.app() as client:
            note_ = self.save(client, expectation=EXPECTATION).json()["record"]
            self.snapshot(11, "98100")
            verdict = {"word": "held", "against": self.against(client)}
            saved = self.verdict_close(client, note_["note_id"], verdict)
            self.assertEqual(saved.status_code, 201, saved.text)
            self.assertEqual(saved.json()["record"]["verdict"], verdict)
            self.assertEqual(saved.json()["record"]["record_version"], "release-note-0.2")
        self.assertEqual(len(self.ledger_files()), 2)

    def test_closing_after_a_new_revision_is_409(self):
        with self.app() as client:
            note_ = self.save(client, expectation=EXPECTATION).json()["record"]
            self.snapshot(11, "98100")
            verdict = {"word": "held", "against": self.against(client)}
            self.snapshot(12, "98200")  # a revision after the page read the round
            refused = self.verdict_close(client, note_["note_id"], verdict)
            self.assertEqual((refused.status_code, refused.json()),
                             (409, {"detail": fuels_round_notes.FIGURE_CHANGED, "latest": note_["note_id"]}))
        self.assertEqual(len(self.ledger_files()), 1)

    def test_text_only_closing_while_waiting_is_201(self):
        with self.app() as client:
            note_ = self.save(client, expectation=EXPECTATION).json()["record"]
            saved = self.verdict_close(client, note_["note_id"], None)
            self.assertEqual(saved.status_code, 201, saved.text)
            self.assertIsNone(saved.json()["record"]["verdict"])

    def test_figure_arriving_before_a_text_only_closing_is_409(self):
        with self.app() as client:
            note_ = self.save(client, expectation=EXPECTATION).json()["record"]
            self.read(client)  # the page loaded, with no figure
            self.snapshot(11, "98100")
            refused = self.verdict_close(client, note_["note_id"], None)
            self.assertEqual((refused.status_code, refused.json()),
                             (409, {"detail": fuels_round_notes.FIGURE_NOW_HELD, "latest": note_["note_id"]}))
        self.assertEqual(len(self.ledger_files()), 1)

    def test_cant_judge_on_eia_null_is_201(self):
        with self.app() as client:
            note_ = self.save(client, expectation=EXPECTATION).json()["record"]
            self.snapshot(11, None)
            verdict = {"word": "cant_judge", "against": self.against(client)}
            self.assertEqual(verdict["against"]["value_state"], "no_value")
            wrong = self.verdict_close(client, note_["note_id"], {**verdict, "word": "held"})
            self.assertEqual((wrong.status_code, wrong.json()), (422, {"detail": fuels_round_notes.ONLY_CANT_JUDGE}))
            self.assertEqual(len(self.ledger_files()), 1)  # nothing written
            saved = self.verdict_close(client, note_["note_id"], verdict)
            self.assertEqual(saved.status_code, 201, saved.text)
            self.assertEqual(saved.json()["record"]["verdict"], verdict)

    def test_a_verdict_without_an_expectation_is_422(self):
        with self.app() as client:
            note_ = self.save(client).json()["record"]
            self.snapshot(11, "98100")
            refused = self.verdict_close(client, note_["note_id"], {"word": "held", "against": self.against(client)})
            self.assertEqual((refused.status_code, refused.json()),
                             (422, {"detail": fuels_round_notes.NOTHING_TO_JUDGE}))
            self.assertEqual(len(self.ledger_files()), 1)  # nothing written


# TEST VALUE, not the owner's view: the marker, then Hebrew words and spaces, with one line break and no digit ("a test value only, not
# the owner's view of this week"), long enough to fill each field's limit.
HEBREW = ("TEST VALUE: ערך בדיקה בלבד ולא דעתו של הבעלים על השבוע הזה " * 30 + "\n" + "ערך בדיקה בלבד ולא דעתו של הבעלים " * 40)
FIRST_FILE = datetime(2026, 10, 28, 6, tzinfo=timezone.utc)


class Evidence(Rounds):
    """The note route against the evidence the read issues. The server's clock is 11 Nov 2026 15:00 UTC, so round 2 (the
    week ending 6 Nov) is open for 30 more minutes."""

    def post_note(self, client, round_id: str = ROUND_2, **fields):
        """A note request as the page sends it: UTF-8 JSON (the Hebrew is not escaped, so the body is as small as the
        page's)."""
        body = json.dumps(note(**fields), ensure_ascii=False).encode("utf-8")
        return client.post(path(round_id, "notes"), content=body, headers=HEADERS)

    def test_two_tabs_refresh_between_load_and_save(self):
        write_weekly(self.weekly, FIRST_FILE, {k: v for k, v in HELD.items() if k != "2026-10-30"})
        with self.app() as client:
            tab_a = self.read(client)
            write_weekly(self.weekly, datetime(2026, 11, 2, 6, tzinfo=timezone.utc), HELD)  # the refresh
            tab_b = self.read(client)
            self.assertNotEqual(tab_a["before_entry"]["sha256"], tab_b["before_entry"]["sha256"])
            refused = self.post_note(client, evidence_sha256=tab_a["before_entry"]["sha256"],
                                     expectation=EXPECTATION)
            self.assertEqual((refused.status_code, refused.json()),
                             (409, {"detail": fuels_round_notes.EVIDENCE_CHANGED, "latest": None}))
            self.assertEqual(self.ledger_files(), [])  # nothing written
            saved = self.post_note(client, evidence_sha256=tab_b["before_entry"]["sha256"], expectation=EXPECTATION)
            self.assertEqual(saved.status_code, 201, saved.text)
            basis = saved.json()["record"]["basis"]
            self.assertEqual((basis["shown"], basis["snapshot_ids"], basis["evidence_sha256"]),
                             (tab_b["before_entry"]["shown"], tab_b["before_entry"]["snapshot_ids"],
                              tab_b["before_entry"]["sha256"]))
            again = self.post_note(client, evidence_sha256=self.read(client)["before_entry"]["sha256"],
                                   expectation=EXPECTATION)  # tab A read again, its parent still none: STALE
            self.assertEqual((again.status_code, again.json()["detail"], again.json()["latest"]),
                             (409, follow_ups.STALE, saved.json()["record"]["note_id"]))
        self.assertEqual(self.ledger_files(), ["000001.json"])

    def test_long_hebrew_note_with_201_held_snapshots(self):
        for hour in range(201):  # SYNTHETIC files an hour apart, the last at 10 Nov 14:00 UTC
            write_weekly(self.weekly, datetime(2026, 11, 2, 6, tzinfo=timezone.utc) + timedelta(hours=hour), HELD)
        with self.app() as client:
            read = self.read(client)
            self.assertEqual(len(read["before_entry"]["snapshot_ids"]), 201)
            saved = self.post_note(client, evidence_sha256=read["before_entry"]["sha256"],
                                   text=HEBREW[:follow_ups.MAX_TEXT], expectation=HEBREW[:follow_ups.MAX_EXPECTATION],
                                   question=HEBREW[:follow_ups.MAX_QUESTION])
            self.assertEqual(saved.status_code, 201, saved.text)
            self.assertLess(len(saved.request.content), MAX_BODY)
            record = saved.json()["record"]
            self.assertEqual(record["basis"]["snapshot_ids"], read["before_entry"]["snapshot_ids"])
            self.assertEqual(follow_ups.history(self.rounds, fuels_round_notes.ROUNDS)[-1]["note_id"],
                             record["note_id"])  # reads back
            shown = self.read(client)["expectation_of_record"]
            self.assertEqual((shown["note_id"], shown["held_when_saved"]["set"]["state"],
                              len(shown["held_when_saved"]["snapshots"])), (record["note_id"], "matches", 201))


class WholeReply(Rounds):
    """A29: a first snapshot lists round 1's week with a number under terms that no longer match the committed weekly
    source record (the app reads the committed copy in the fuels content folder; the snapshot was taken under an edited
    one). The whole round reply is compared key by key with the reply built here, only the snapshot ids and the trial
    file's SHA-256 filled in from the world, and no level of that snapshot is in it, nor in the desk and fuels replies.
    The server's clock is 11 Nov 15:00 UTC: round 1's window closed on 4 Nov with no expectation."""

    def setUp(self):
        super().setUp()
        self.maxDiff = None
        self.changed = write_changed_terms(self.root / "changed-weekly-content")

    def served(self) -> dict:
        """The round reply, and the desk, fuels and weekly replies, each checked to hold no unverified level."""
        with self.app() as client:
            replies = {"round": self.read(client, ROUND_1), "desk": self.desk(client), "fuels": self.fuels(client),
                       "weekly": client.get("/api/fuels/weekly").json()}
        for name, reply in replies.items():
            text = json.dumps(reply)
            for number in UNVERIFIED.values():
                self.assertNotIn(number, text, name)
        return replies["round"]

    @staticmethod
    def withheld(snapshot_id: str) -> dict:
        return {"snapshot_id": snapshot_id, "retrieved_at": "2026-11-05T06:00:00+00:00", "state": "terms_changed",
                "problem": fuels_view.TERMS_CHANGED, "value_state": "withheld", "value": None, "source": None}

    def expected(self, state: str, figure: dict, held_now: dict, context: dict | None) -> dict:
        """Round 1's whole reply in this world: the trial file as written, no record, the window closed (missed).
        `context` is the week and value the panel before entry must show (None: it shows none)."""
        before = evidence_of(self.weekly)  # the panel and the digest the server issues for the world's snapshots
        shown = before["shown"]
        self.assertEqual({"week": shown["week"], "value": shown["value"]} if shown["state"] == "shown" else None,
                         context)
        return {
            "view_version": "fuels-round-view-0.4", "provider_called": False, "synthetic": True, "round_id": ROUND_1,
            "trial": {"state": "ready", "problem": None, "status": "approved",
                      "sha256": fuels_trial.load_trial(self.trial)[1],
                      "schedule_source": {"title": "SYNTHETIC: EIA schedule",
                                          "url": "https://www.eia.gov/petroleum/supply/weekly/schedule.php",
                                          "read_on": "2026-11-01"}},
            "schedule_file": "trial", "in_file": True,
            "round": {"round": 1, "series_id": "WDISTUS1", "week_ending": "2026-10-30",
                      "scheduled": "2026-11-04T10:30:00-05:00", "scheduled_utc": "2026-11-04T15:30:00+00:00",
                      "moves": [], "window_close": "2026-11-04T15:30:00+00:00",
                      "expected_at": "2026-11-04T15:30:00+00:00", "not_held": None, "note": None},
            "state": state, "postponed": False, "missed": True,
            "ledger": {"state": "valid", "problem": None, "latest": None},
            "thread": {"state": None, "latest_note_id": None, "records": []},
            "expectation_of_record": None, "later_expectations": [],
            "figure": {"first_value": None, "previous": None, "change": None, "change_problem": None, "range": None,
                       "revisions": [], "newest_without_week": None, "first_null": None, **figure},
            "held_now": {"store": "verified", "problem": None, "latest_week_held": "2026-10-30", "week_held": True,
                         **held_now},
            "before_entry": before, "publication": None, "verdict_terms": {"words": [], "against": None},
            "verdict_of_record": None, "later_verdicts": []}

    def test_a_first_held_value_that_does_not_verify_is_never_sent(self):
        old = write_weekly(self.weekly, datetime(2026, 11, 5, 6, tzinfo=timezone.utc), UNVERIFIED, content=self.changed)
        self.assertEqual(self.served(), self.expected(
            "withheld", {"state": "withheld", "problem": fuels_view.TERMS_CHANGED, "first_held": self.withheld(old)},
            {"snapshots_checked": 1, "newest_snapshot_id": old, "newest_retrieved_at": "2026-11-05T06:00:00+00:00"},
            None))

    def test_a_later_verified_snapshot_gives_the_figure_and_first_held_stays_withheld(self):
        old = write_weekly(self.weekly, datetime(2026, 11, 5, 6, tzinfo=timezone.utc), UNVERIFIED, content=self.changed)
        new = write_weekly(self.weekly, datetime(2026, 11, 6, 6, tzinfo=timezone.utc), HELD)
        weeks = [("2025", "2025-10-30", "2025-10-31"), ("2024", "2024-10-30", "2024-11-01"),
                 ("2023", "2023-10-30", "2023-10-27"), ("2022", "2022-10-30", "2022-10-28"),
                 ("2021", "2021-10-30", "2021-10-29")]
        self.assertEqual(self.served(), self.expected("figure_held", {
            "state": "value", "problem": None, "first_held": self.withheld(old),
            "first_value": {"snapshot_id": new, "retrieved_at": "2026-11-06T06:00:00+00:00",
                            "value": "99259", "source": None},
            "previous": {"week": "2026-10-23", "value": "102824"}, "change": {"value": "-3565", "word": "draw"},
            "range": {"state": "unavailable",
                      "problem": "No figure is held for the week ending 31 October 2025, the week used for 2025; no "
                                 "neighbouring week is used.",
                      "weeks": [{"year": int(year), "target": target, "week": week, "held": False, "value": None}
                                for year, target, week in weeks],
                      "low": None, "high": None, "position": None}},
            {"snapshots_checked": 2, "newest_snapshot_id": new, "newest_retrieved_at": "2026-11-06T06:00:00+00:00"},
            {"week": "2026-10-30", "value": "99259"}))

    def test_a_verified_null_first_is_eia_null_not_a_withheld_value(self):
        """The first snapshot verifies and gives EIA's null; a later one under the edited terms lists a number, which
        is no revision and is not sent (nor is it the context: the newest snapshot does not verify)."""
        null = write_weekly(self.weekly, datetime(2026, 11, 5, 6, tzinfo=timezone.utc),
                            {**HELD, "2026-10-30": None})
        later = write_weekly(self.weekly, datetime(2026, 11, 6, 6, tzinfo=timezone.utc), UNVERIFIED,
                             content=self.changed)
        self.assertEqual(self.served(), self.expected("no_value", {
            "state": "no_value", "problem": "EIA gave no value for the week ending 30 October 2026.",
            "first_held": {"snapshot_id": null, "retrieved_at": "2026-11-05T06:00:00+00:00", "state": "verified",
                           "problem": None, "value_state": "no_value", "value": None, "source": None},
            "first_null": {"snapshot_id": null, "retrieved_at": "2026-11-05T06:00:00+00:00"}},
            {"snapshots_checked": 2, "newest_snapshot_id": later, "newest_retrieved_at": "2026-11-06T06:00:00+00:00"},
            None))


class SharedHelpers(desk.DeskReads):
    """Tests never read the real data/: the shared app helpers (test_event_chain_api's Api.app, which the Desk tests
    use, and account_fakes.World.app) give the round ledger a folder inside the test's own, so the replies the
    frontend fixtures are captured from are the same on a machine that holds real round records."""

    def round_ledgers(self, read) -> list[Path]:
        """The folders the round ledger was read from while ``read`` ran."""
        with mock.patch.object(follow_ups, "ledger_of", wraps=follow_ups.ledger_of) as spy:
            read()
        return [Path(call.args[0]) for call in spy.call_args_list if call.args[1:] == (fuels_round_notes.ROUNDS,)]

    def assertInTheTestFolder(self, folders: list[Path]) -> None:
        self.assertTrue(folders)
        for folder in folders:
            self.assertIn(self.root.resolve(), folder.resolve().parents, folder)
            self.assertNotEqual(folder.resolve(), fuels_round_notes.ROUNDS_DIR.resolve())

    def fuels(self, client) -> dict:
        reply = client.get("/api/fuels")
        self.assertEqual(reply.status_code, 200, reply.text)
        return reply.json()

    def test_the_desk_tests_app_reads_a_round_ledger_in_the_test_folder(self):
        with self.app() as client:
            self.assertInTheTestFolder(self.round_ledgers(lambda: (self.desk(client), self.fuels(client))))

    def test_the_accounts_world_reads_a_round_ledger_in_its_folder(self):
        world = account_fakes.World(self.root / "accounts-world")
        client = world.client("admin", fuels_content=self.fuels_content, fuels_snapshots=self.fuels_snapshots)
        self.assertInTheTestFolder(self.round_ledgers(lambda: self.fuels(client)))

    def trial_files(self, read) -> list[Path]:
        """The trial files read while ``read`` ran."""
        with mock.patch.object(fuels_trial, "load_trial", wraps=fuels_trial.load_trial) as spy:
            read()
        return [Path(call.args[0]) for call in spy.call_args_list]

    def test_the_desk_tests_app_reads_a_proposed_trial_in_the_test_folder(self):
        with self.app() as client:
            self.assertInTheTestFolder(self.trial_files(lambda: (self.desk(client), self.fuels(client))))
            self.assertEqual(self.fuels(client)["rounds"], EMPTY)

    def test_the_accounts_world_reads_a_proposed_trial_in_its_folder(self):
        world = account_fakes.World(self.root / "accounts-world")
        client = world.client("admin", fuels_content=self.fuels_content, fuels_snapshots=self.fuels_snapshots)
        self.assertInTheTestFolder(self.trial_files(lambda: self.fuels(client)))
        self.assertEqual(self.fuels(client)["rounds"], EMPTY)
        self.assertEqual(fuels_trial.load_trial(write_proposed_trial(self.root / "again.json"))[0]["rounds"], [])


if __name__ == "__main__":
    unittest.main()
