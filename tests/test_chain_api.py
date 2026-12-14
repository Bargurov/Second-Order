"""The general-chain routes (chain_api) on a SYNTHETIC world (chain_fakes.write_world): a read writes nothing, the two
owner writes save one record each, every refusal has its exact reply shape (a 409 is exactly {detail, latest}), the
account binding is needed in accounts mode, a user session reads nothing, a lost reply is settled from the saved
record, and the event overview reply is as it was before these routes existed (its golden copy is written only with
WRITE_GOLDEN=1). Every owner value here is a marked test value."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import account_fakes  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from second_order.api import create_app  # noqa: E402
from test_chain_view import CHAIN, ITEM, TEST, World  # noqa: E402
from test_event_chain_view import tree  # noqa: E402

BASE = "http://127.0.0.1:8137"
HEADERS = {"Origin": BASE, "x-second-order-chain": "1", "Content-Type": "application/json"}
FIXED = datetime(2026, 11, 8, 9, 0, tzinfo=timezone.utc)
GOLDEN = HERE / "fixtures" / "event-overview-golden.json"
PATH = f"/api/chains/{CHAIN}"
HEX = "0" * 64


def canonical(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=1) + "\n"


class Api(World):
    def setUp(self):
        super().setUp()
        self.publish([self.version()])

    def options(self) -> dict:
        f, c = self.folders, self.folders.copper
        return dict(chains_content=f.content, chain_records_dir=f.records, fuels_content=f.fuels_content,
                    fuels_snapshots=f.snapshots, metals_dir=f.metals, inbox=f.inbox,
                    theses=c.theses, thesis_sources_dir=c.thesis_sources, metals_sources_dir=c.metals_sources,
                    company_research_dir=c.research, company_sources_dir=c.company_sources,
                    event_chain_records=c.records, copper_clock=lambda: FIXED, desk_clock=lambda: FIXED)

    def app(self) -> TestClient:
        r = self.root
        return TestClient(create_app(r / "prepared", None, r / "drafts", r / "reviews", r / "intake", r / "attempts",
                                     triage=r / "triage", links=r / "links", market=r / "market",
                                     related_records=r / "related", enrichment_sources=r / "es",
                                     snapshot_sources=r / "snap", snapshot_index=r / "index",
                                     follow_ups_dir=r / "follow-ups", event_follow_ups_dir=r / "event-follow-ups", research_notes_dir=r / "notes",
                                     **self.options()), base_url=BASE)

    @staticmethod
    def post(client, kind, body, headers=HEADERS, chain=CHAIN):
        return client.post(f"/api/chains/{chain}/{kind}", content=json.dumps(body).encode("utf-8"), headers=headers)

    def review_body(self, client, status="approved", **over) -> dict:
        binding = client.get(PATH).json()["binding"]
        return {"request_id": self.request_id(), "parent_review_id": binding["parent_review_id"],
                "chain_sha256": binding["chain_sha256"], "status": status, "notes": TEST + "a review"} | over

    def reading_body(self, client, **over) -> dict:
        shown = client.get(PATH).json()
        binding = shown["binding"]
        return {"request_id": self.request_id(), "parent_reading_id": binding["parent_reading_id"],
                "chain_sha256": binding["chain_sha256"], "approval_id": binding["approval_id"],
                "basis_id": shown["basis_id"],
                "judgments": {item["id"]: {"short_term": "holds", "long_term": "not_sure"}
                              for item in shown["exposures"]},
                "line": TEST + "the freight parties look closest to me"} | over

    def files(self) -> list[str]:
        return sorted(p.relative_to(self.records).as_posix() for p in self.records.rglob("*.json"))


class Reads(Api):
    def test_reads_never_write(self):
        self.review()
        before = tree(self.root)
        with self.app() as client:
            for path in ("/api/chains", PATH, f"{PATH}/after?kind=reviews", f"{PATH}/after?kind=readings&parent={HEX}",
                         f"/api/events/inbox/{ITEM}/chains"):
                self.assertEqual(client.get(path).status_code, 200, path)
            self.assertEqual(client.get("/api/chains/no-such-chain").status_code, 404)
        self.assertEqual(before, tree(self.root))

    def test_the_reads_serve_the_views(self):
        with self.app() as client:
            self.assertEqual(client.get("/api/chains").json()["view_version"], "chains-index-0.1")
            shown = client.get(PATH).json()
            self.assertEqual((shown["view_version"], shown["viewer"]),
                             ("chain-view-0.1", {"user_id": "local-operator", "username": "operator"}))
            self.assertEqual(client.get(f"/api/events/inbox/{ITEM}/chains").json()["item_id"], ITEM)

    def test_the_entry_block_route(self):
        with self.app() as client:
            block = client.get(f"/api/events/inbox/{ITEM.replace(':', '%3A')}/chains").json()
            self.assertEqual((block["view_version"], [c["id"] for c in block["chains"]]), ("entry-chains-0.1", [CHAIN]))
            self.assertEqual(client.get("/api/events/inbox/other-0123/chains").json()["chains"], [])

    def test_unreadable_mechanism_content_is_a_reply_not_a_500(self):
        self.copper_chain()
        (self.folders.fuels_content / "drivers.json").write_bytes(b"not json")
        with self.app() as client:
            index = client.get("/api/chains")
            block = client.get(f"/api/events/inbox/{ITEM}/chains")
        self.assertEqual((index.status_code, block.status_code), (200, 200), index.text + block.text)
        self.assertEqual((index.json()["general"], index.json()["copper"]["state"],
                          len(index.json()["copper"]["chains"])), ({"state": "ready", "problem": None}, "ready", 1))
        self.assertEqual([(row["id"], row["state"]) for group in index.json()["groups"] for row in group["chains"]],
                         [(CHAIN, "cannot_verify")])
        self.assertEqual(([(chain["id"], chain["state"]) for chain in block.json()["chains"]], block.json()["problem"]),
                         ([(CHAIN, "cannot_verify")], None))

    def test_the_event_overview_reply_is_unchanged(self):
        with self.app() as client:
            reply = client.get(f"/api/events/inbox/{ITEM}")
        self.assertEqual(reply.status_code, 200, reply.text)
        text = canonical(reply.json())
        if os.environ.get("WRITE_GOLDEN") == "1":
            GOLDEN.write_bytes(text.encode("utf-8"))
        self.assertTrue(GOLDEN.is_file(), "the golden copy is missing; write it once with WRITE_GOLDEN=1")
        self.assertEqual(text, GOLDEN.read_bytes().decode("utf-8"))


class Writes(Api):
    def test_a_review_needs_the_header(self):
        with self.app() as client:
            body = self.review_body(client)
            bare = {k: v for k, v in HEADERS.items() if k != "x-second-order-chain"}
            self.assertEqual(self.post(client, "reviews", body, bare).status_code, 403)
            foreign = {**HEADERS, "Origin": "http://evil.example"}
            self.assertEqual(self.post(client, "reviews", body, foreign).status_code, 403)
        self.assertEqual(self.files(), [])

    def test_a_server_without_accounts_saves_a_review(self):
        with self.app() as client:
            reply = self.post(client, "reviews", self.review_body(client))
            self.assertEqual((reply.status_code, list(reply.json())), (201, ["record"]), reply.text)
            self.assertEqual(reply.json()["record"]["account"], {"user_id": "local-operator", "username": "operator"})
            self.assertEqual(reply.json()["record"]["saved_at"], "2026-11-08T09:00:00+00:00")
            reading = self.post(client, "readings", self.reading_body(client))
            self.assertEqual((reading.status_code, list(reading.json())), (201, ["record"]), reading.text)
        self.assertEqual(self.files(), [f"readings/{CHAIN}/000001.json", f"reviews/{CHAIN}/000001.json"])

    def test_a_stale_parent_is_409_with_latest(self):
        with self.app() as client:
            first = self.post(client, "reviews", self.review_body(client)).json()["record"]
            stale = self.post(client, "reviews", self.review_body(client, parent_review_id=None,
                                                                  status="needs_revision"))
            self.assertEqual((stale.status_code, sorted(stale.json())), (409, ["detail", "latest"]))
            self.assertEqual(stale.json()["latest"], first["review_id"])
        self.assertEqual(self.files(), [f"reviews/{CHAIN}/000001.json"])

    def test_a_changed_basis_is_409_with_the_kept_draft_sentence(self):
        with self.app() as client:
            self.post(client, "reviews", self.review_body(client))
            body = self.reading_body(client, basis_id="f" * 64)
            reply = self.post(client, "readings", body)
            self.assertEqual((reply.status_code, sorted(reply.json())), (409, ["detail", "latest"]))
            self.assertIn("Your draft is kept", reply.json()["detail"])
            self.assertIsNone(reply.json()["latest"])
        self.assertEqual(self.files(), [f"reviews/{CHAIN}/000001.json"])

    def test_the_body_limit_and_unknown_chain(self):
        with self.app() as client:
            big = self.review_body(client, notes=TEST + "x" * 17_000)
            self.assertEqual(self.post(client, "reviews", big).status_code, 413)
            body = self.review_body(client)
            reply = self.post(client, "reviews", body, chain="no-such-chain")
            self.assertEqual((reply.status_code, list(reply.json())), (404, ["detail"]))
        self.assertEqual(self.files(), [])

    def test_a_refused_chain_is_a_500_refusal(self):
        (self.root / "content" / "chains" / CHAIN / "v1.json").write_bytes(b"{}")
        with self.app() as client:
            reply = self.post(client, "reviews", {"request_id": "1" * 32})
            self.assertEqual((reply.status_code, list(reply.json())), (500, ["detail"]))

    def test_two_posts_racing_on_one_parent(self):
        with self.app() as client:
            first, second = (self.review_body(client), self.review_body(client, status="needs_revision"))
            with ThreadPoolExecutor(2) as pool:
                replies = list(pool.map(lambda body: self.post(client, "reviews", body), (first, second)))
        self.assertEqual(sorted(reply.status_code for reply in replies), [201, 409], [r.text for r in replies])
        loser = next(reply for reply in replies if reply.status_code == 409)
        self.assertEqual(sorted(loser.json()), ["detail", "latest"])
        self.assertEqual(self.files(), [f"reviews/{CHAIN}/000001.json"])


class After(Api):
    def after(self, client, **params):
        return client.get(f"{PATH}/after", params=params)

    def test_the_record_after_a_parent_is_served(self):
        with self.app() as client:
            empty = self.after(client, kind="reviews").json()
            self.assertEqual((empty["view_version"], empty["record"], empty["history"]["state"]),
                             ("chain-settle-0.1", None, "valid"))
            saved = self.post(client, "reviews", self.review_body(client)).json()["record"]
            found = self.after(client, kind="reviews").json()
            self.assertEqual((found["record"], found["history"]["latest"]), (saved, saved["review_id"]))
            self.assertIsNone(self.after(client, kind="reviews", parent=saved["review_id"]).json()["record"])
            self.assertIsNone(self.after(client, kind="readings").json()["record"])

    def test_a_bad_kind_or_parent_is_422(self):
        with self.app() as client:
            for params in ({}, {"kind": "notes"}, {"kind": "reviews", "parent": "xyz"},
                           {"kind": "reviews", "parent": "A" * 64}):
                reply = self.after(client, **params)
                self.assertEqual((reply.status_code, list(reply.json())), (422, ["detail"]), params)

    def test_an_invalid_history_is_stated_not_raised(self):
        with self.app() as client:
            self.post(client, "reviews", self.review_body(client))
            (self.records / "reviews" / CHAIN / "000001.json").write_bytes(b"{}")
            reply = self.after(client, kind="reviews")
            self.assertEqual(reply.status_code, 200)
            self.assertEqual((reply.json()["history"]["state"], reply.json()["record"]), ("invalid", None))


class Accounts(Api):
    def sign_in(self, client, username):
        login = client.post("/api/session/login", headers=account_fakes.SESSION_WRITE,
                            json={"username": username, "password": account_fakes.PASSWORDS[username]})
        self.assertEqual(login.status_code, 200)

    def write_headers(self) -> dict:
        return {**HEADERS, "Origin": account_fakes.BASE, "X-Second-Order-Admin": "1"}

    def test_accounts_mode_needs_the_account_binding(self):
        world = account_fakes.World(self.root / "accounts-world")
        admin = world.ids["admin"]
        with self.app() as local:
            body = self.review_body(local)
        with TestClient(world.app(**self.options()), base_url=account_fakes.BASE) as client:
            self.sign_in(client, "admin")
            unbound = self.post(client, "reviews", body, self.write_headers())
            self.assertEqual((unbound.status_code, unbound.json()["code"]), (428, "account_binding_required"))
            self.assertEqual(self.files(), [])
            right = self.post(client, "reviews", body, {**self.write_headers(), account_fakes.ACCOUNT: admin})
            self.assertEqual(right.status_code, 201, right.text)
            self.assertEqual(right.json()["record"]["account"], {"user_id": admin, "username": "admin"})
            self.assertEqual(client.get(PATH).json()["viewer"], {"user_id": admin, "username": "admin"})

    def test_a_user_session_cannot_read_chains(self):
        world = account_fakes.World(self.root / "accounts-world")
        with TestClient(world.app(**self.options()), base_url=account_fakes.BASE) as user:
            self.sign_in(user, "reader-a")
            for path in ("/api/chains", PATH, f"{PATH}/after?kind=reviews", f"/api/events/inbox/{ITEM}/chains"):
                self.assertEqual(user.get(path).status_code, 403, path)


if __name__ == "__main__":
    unittest.main()
