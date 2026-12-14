"""The link-card review routes (link_card_review_api) and the export command, on SYNTHETIC decisions.

GET /api/link-cards/<anchor> reads and writes nothing. POST .../cards/<card id>/decisions saves one decision, and only
for the signed-in owner the owner file names: in accounts mode another administrator gets 403, a user 403, a signed-out
visitor 401, a write without the account binding 428; a server without accounts answers 503, as does one without an
owner file. A stale revision is a 409 of exactly {detail, latest} and writes nothing. `link-cards export-reviews`
writes the same bytes for the same history and fails, writing nothing, when the history cannot be read in full. The
replies the frontend reader is tested against are captured here (SECOND_ORDER_WRITE_FRONTEND_FIXTURES=1 writes them;
otherwise they are compared by parsed JSON).
"""
import argparse
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import account_fakes  # noqa: E402
import link_card_fakes as fakes  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from second_order import __main__ as cli_main, accounts as acc, link_cards as lc, link_card_cli  # noqa: E402
from second_order import link_card_reviews as lcr  # noqa: E402
from second_order.api import create_app  # noqa: E402

ROOT = HERE.parent
FIXTURES = ROOT / "frontend" / "tests" / "fixtures"
WRITE_FIXTURES = "SECOND_ORDER_WRITE_FRONTEND_FIXTURES"
BASE = "http://127.0.0.1:8137"
HEADER = "x-second-order-link-card-review"
LOCAL = {"Origin": BASE, HEADER: "1", "Content-Type": "application/json"}
WRITE = {"Origin": account_fakes.BASE, HEADER: "1", "Content-Type": "application/json"}
UNCTAD = "unctad-hormuz-2026-03-10"
FERTILIZER, HELIUM = "hormuz-nitrogen-fertilizer", "hormuz-helium"
CHECKED = "Checked each cited figure and passage at its locator."
REJECTED = "The strait step rests on a share of all fertilizer trade, not on this region's loadings."


def path(anchor=fakes.ANCHOR_ID, card=None) -> str:
    return f"/api/link-cards/{anchor}" + (f"/cards/{card}/decisions" if card else "")


class Api(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.content, self.records = fakes.write_world(self.root / "world")

    def options(self, content=None) -> dict:
        return dict(link_cards_dir=content or self.content, link_card_records=self.records,
                    link_card_transmission=fakes.TRANSMISSION, link_card_clock=lambda: fakes.FIXED)

    def local(self, **over) -> TestClient:
        r = self.root
        return TestClient(create_app(r / "prepared", None, r / "drafts", r / "reviews", r / "intake", r / "attempts",
                                     inbox=r / "inbox", triage=r / "triage", links=r / "links", market=r / "market",
                                     related_records=r / "related", enrichment_sources=r / "es",
                                     snapshot_sources=r / "snap", snapshot_index=r / "index",
                                     **(self.options() | over)), base_url=BASE)

    def world(self) -> account_fakes.World:
        world = account_fakes.World(self.root / "accounts-world")
        fakes.write_owner(self.records, user_id=world.ids["admin"])
        return world

    @staticmethod
    def body(client, card=fakes.HYPOTHESIS, decision="evidence_checked", reason=CHECKED, anchor=fakes.ANCHOR_ID,
             **over) -> bytes:
        found = next(item for item in client.get(path(anchor)).json()["cards"] if item["id"] == card)
        return json.dumps(found["binding"] | {"decision": decision, "reason": reason} | over).encode("utf-8")

    def files(self, anchor=fakes.ANCHOR_ID) -> list[str]:
        folder = self.records / anchor / "decisions"
        return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []

    def assert_409(self, reply, latest):
        self.assertEqual(reply.status_code, 409)
        self.assertEqual(set(reply.json()), {"detail", "latest"})
        self.assertEqual(reply.json()["latest"], latest)


class LocalOperator(Api):
    def test_the_read_serves_every_card_and_writes_nothing(self):
        before = account_fakes.every_file(self.root)
        with self.local() as client:
            reply = client.get(path())
        self.assertEqual(reply.status_code, 200)
        view = reply.json()
        self.assertEqual(view["view_version"], "link-card-review-view-0.1")
        self.assertEqual([c["id"] for c in view["cards"]], [fakes.HYPOTHESIS, fakes.SOURCED])
        self.assertEqual(view["owner"]["can_save"], False)
        self.assertIn("without accounts", view["owner"]["problem"])
        self.assertEqual(before, account_fakes.every_file(self.root))

    def test_a_save_without_accounts_is_503_and_writes_nothing(self):
        with self.local() as client:
            reply = client.post(path(card=fakes.HYPOTHESIS), content=self.body(client), headers=LOCAL)
        self.assertEqual((reply.status_code, list(reply.json())), (503, ["detail"]))
        self.assertEqual(self.files(), [])

    def test_the_local_write_checks_run_first(self):
        with self.local() as client:
            body = self.body(client)
            target = path(card=fakes.HYPOTHESIS)
            self.assertEqual(client.post(target, content=body, headers={k: v for k, v in LOCAL.items()
                                                                        if k != HEADER}).status_code, 403)
            self.assertEqual(client.post(target, content=body, headers=LOCAL | {"Origin": "http://evil.example"})
                             .status_code, 403)
            self.assertEqual(client.post(target, content=body, headers=LOCAL | {"Content-Type": "text/plain"})
                             .status_code, 415)
            self.assertEqual(client.post(target, content=b"x" * 4097, headers=LOCAL).status_code, 413)
        self.assertEqual(self.files(), [])

    def test_an_unknown_report_is_404(self):
        with self.local() as client:
            for anchor in ("no-such-report", "UNCTAD"):
                reply = client.get(path(anchor))
                self.assertEqual((reply.status_code, list(reply.json())), (404, ["detail"]))

    def test_a_card_set_that_fails_its_validator_is_500(self):
        index = self.content / fakes.ANCHOR_ID / "index.json"
        data = json.loads(index.read_text(encoding="utf-8"))
        data["cards"][0]["versions"][0]["sha256"] = "0" * 64
        index.write_text(json.dumps(data), encoding="utf-8")
        with self.local() as client:
            reply = client.get(path())
        self.assertEqual(reply.status_code, 500)
        self.assertIn("could not be verified", reply.json()["detail"])


class Owner(Api):
    def sign_in(self, client, username, password=None):
        reply = client.post("/api/session/login", headers=account_fakes.SESSION_WRITE,
                            json={"username": username, "password": password or account_fakes.PASSWORDS[username]})
        self.assertEqual(reply.status_code, 200)
        return reply.json()["user"]["user_id"]

    def test_the_owner_saves_and_the_record_holds_the_account_and_the_public_name(self):
        world = self.world()
        with TestClient(world.app(**self.options()), base_url=account_fakes.BASE) as client:
            owner = self.sign_in(client, "admin")
            view = client.get(path()).json()
            self.assertEqual(view["owner"], {"can_save": True, "public_name": "Synthetic Reviewer", "problem": None})
            reply = client.post(path(card=fakes.HYPOTHESIS), content=self.body(client),
                                headers=WRITE | {account_fakes.ACCOUNT: owner})
            self.assertEqual((reply.status_code, list(reply.json())), (201, ["decision"]))
            shown = reply.json()["decision"]
            self.assertEqual((shown["decision"], shown["label"], shown["reviewer"]),
                             ("evidence_checked", "may_be_affected", {"public_name": "Synthetic Reviewer"}))
            self.assertNotIn(owner, json.dumps(reply.json()))
        saved = json.loads((self.records / fakes.ANCHOR_ID / "decisions" / "000001.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["account"], {"user_id": owner, "username": "admin"})

    def test_everyone_but_the_owner_is_refused_and_nothing_is_written(self):
        world = self.world()
        acc.create_user(world.accounts, "admin-b", "admin-b (synthetic)", "admin", "synthetic-admin-b-pass",
                        "test-setup", world.clock())
        with TestClient(world.app(**self.options()), base_url=account_fakes.BASE) as client:
            owner = self.sign_in(client, "admin")
            body = self.body(client)
            target = path(card=fakes.HYPOTHESIS)
            unbound = client.post(target, content=body, headers=WRITE)
            self.assertEqual((unbound.status_code, unbound.json()["code"]), (428, "account_binding_required"))
            other = client.post(target, content=body, headers=WRITE | {account_fakes.ACCOUNT: world.ids["reader-a"]})
            self.assertEqual((other.status_code, other.json()["code"]), (401, "account_changed"))
        with TestClient(world.app(**self.options()), base_url=account_fakes.BASE) as client:
            second = self.sign_in(client, "admin-b", "synthetic-admin-b-pass")
            view = client.get(path()).json()
            self.assertEqual(view["owner"]["can_save"], False)
            self.assertIn("Only the owner", view["owner"]["problem"])
            refused = client.post(target, content=body, headers=WRITE | {account_fakes.ACCOUNT: second})
            self.assertEqual((refused.status_code, list(refused.json())), (403, ["detail"]))
        with TestClient(world.app(**self.options()), base_url=account_fakes.BASE) as client:
            reader = self.sign_in(client, "reader-a")
            self.assertEqual(client.get(path()).status_code, 403)
            refused = client.post(target, content=body, headers=WRITE | {account_fakes.ACCOUNT: reader})
            self.assertEqual((refused.status_code, refused.json()["code"]), (403, "forbidden"))
        with TestClient(world.app(**self.options()), base_url=account_fakes.BASE) as client:
            self.assertEqual(client.get(path()).status_code, 401)
            self.assertEqual(client.post(target, content=body, headers=WRITE).status_code, 401)
        self.assertEqual(self.files(), [])
        self.assertIsNotNone(owner)

    def test_without_an_owner_file_nothing_is_saved(self):
        world = self.world()
        (self.records / "owner.json").unlink()
        with TestClient(world.app(**self.options()), base_url=account_fakes.BASE) as client:
            owner = self.sign_in(client, "admin")
            view = client.get(path()).json()
            self.assertEqual((view["owner"]["can_save"], view["owner"]["public_name"]), (False, None))
            reply = client.post(path(card=fakes.HYPOTHESIS), content=self.body(client),
                                headers=WRITE | {account_fakes.ACCOUNT: owner})
            self.assertEqual(reply.status_code, 503)
            self.assertIn("owner.json", reply.json()["detail"])
        self.assertEqual(self.files(), [])

    def test_a_stale_revision_is_409_and_writes_nothing(self):
        world = self.world()
        with TestClient(world.app(**self.options()), base_url=account_fakes.BASE) as client:
            owner = self.sign_in(client, "admin")
            headers = WRITE | {account_fakes.ACCOUNT: owner}
            first = client.post(path(card=fakes.HYPOTHESIS), content=self.body(client), headers=headers)
            loaded = self.body(client, decision="rejected", reason=REJECTED)
            fakes.publish_next(self.content, fakes.HYPOTHESIS)
            self.assert_409(client.post(path(card=fakes.HYPOTHESIS), content=loaded, headers=headers),
                            first.json()["decision"]["decision_id"])
            self.assertEqual(self.files(), ["000001.json"])
            again = client.post(path(card=fakes.HYPOTHESIS), content=self.body(client, decision="rejected",
                                                                               reason=REJECTED), headers=headers)
            self.assertEqual((again.status_code, again.json()["decision"]["card"]["version"]), (201, 2))

    def test_a_decision_the_label_does_not_allow_is_422(self):
        world = self.world()
        with TestClient(world.app(**self.options()), base_url=account_fakes.BASE) as client:
            headers = WRITE | {account_fakes.ACCOUNT: self.sign_in(client, "admin")}
            verified = client.post(path(card=fakes.HYPOTHESIS), content=self.body(client, decision="verified"),
                                   headers=headers)
            self.assertEqual(verified.status_code, 422)
            no_reason = client.post(path(card=fakes.HYPOTHESIS), content=self.body(client, decision="rejected",
                                                                                   reason=" "), headers=headers)
            self.assertEqual(no_reason.status_code, 422)
            ok = client.post(path(card=fakes.SOURCED), content=self.body(client, fakes.SOURCED, "verified"),
                             headers=headers)
            self.assertEqual(ok.status_code, 201)
        self.assertEqual(self.files(), ["000001.json"])

    def test_an_unreadable_history_is_shown_and_refuses_saves(self):
        world = self.world()
        report = lcr.load(self.content, fakes.ANCHOR_ID, fakes.TRANSMISSION)
        body = json.dumps(lcr.binding(report, self.records, fakes.HYPOTHESIS)
                          | {"decision": "evidence_checked", "reason": CHECKED}).encode()
        lcr.save_decision(self.records, report, fakes.HYPOTHESIS, body, lcr.read_owner(self.records),
                         fakes.OWNER_ACCOUNT, lambda: fakes.FIXED)
        saved = self.records / fakes.ANCHOR_ID / "decisions" / "000001.json"
        saved.write_text(saved.read_text(encoding="utf-8").replace(CHECKED, "Edited later."), encoding="utf-8")
        with TestClient(world.app(**self.options()), base_url=account_fakes.BASE) as client:
            owner = self.sign_in(client, "admin")
            view = client.get(path()).json()
            self.assertEqual(view["history"]["state"], "invalid")
            reply = client.post(path(card=fakes.SOURCED), content=self.body(client, fakes.SOURCED, "verified"),
                                headers=WRITE | {account_fakes.ACCOUNT: owner})
            self.assertEqual((reply.status_code, list(reply.json())), (500, ["detail"]))
        self.assertEqual(self.files(), ["000001.json"])

    def test_a_lost_last_decision_is_shown_as_an_error_and_refuses_saves(self):
        world = self.world()
        with TestClient(world.app(**self.options()), base_url=account_fakes.BASE) as client:
            headers = WRITE | {account_fakes.ACCOUNT: self.sign_in(client, "admin")}
            for card, decision, reason in ((fakes.HYPOTHESIS, "evidence_checked", CHECKED),
                                           (fakes.HYPOTHESIS, "rejected", REJECTED)):
                saved = client.post(path(card=card), content=self.body(client, card, decision, reason),
                                    headers=headers)
                self.assertEqual(saved.status_code, 201)
            body = self.body(client, fakes.SOURCED, "verified")
            (self.records / fakes.ANCHOR_ID / "decisions" / "000002.json").unlink()
            view = client.get(path()).json()
            self.assertEqual((view["history"]["state"], view["history"]["decisions"]), ("invalid", 0))
            self.assertIn("names 2 decisions but only 1 are saved", view["history"]["problem"])
            self.assertTrue(all(card["decisions"] == [] for card in view["cards"]))
            reply = client.post(path(card=fakes.SOURCED), content=body, headers=headers)
            self.assertEqual((reply.status_code, list(reply.json())), (500, ["detail"]))
        self.assertEqual(self.files(), ["000001.json"])


class Export(Api):
    def history(self):
        report = lambda: lcr.load(self.content, fakes.ANCHOR_ID, fakes.TRANSMISSION)  # noqa: E731
        for card, decision, reason in ((fakes.HYPOTHESIS, "evidence_checked", CHECKED),
                                       (fakes.HYPOTHESIS, "rejected", REJECTED), (fakes.SOURCED, "verified", "")):
            body = json.dumps(lcr.binding(report(), self.records, card) | {"decision": decision, "reason": reason})
            lcr.save_decision(self.records, report(), card, body.encode(), lcr.read_owner(self.records),
                             fakes.OWNER_ACCOUNT, lambda: fakes.FIXED)

    def run_cli(self, out: Path | None = None) -> tuple[int, bytes, str]:
        args = argparse.Namespace(command="link-cards", link_cards_action="export-reviews", anchor=fakes.ANCHOR_ID,
                                  out=out)
        stdout, stderr = io.BytesIO(), io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = link_card_cli.run(args, content=self.content, records=self.records,
                                         transmission=fakes.TRANSMISSION, stdout=stdout)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_the_command_takes_the_anchor_and_an_output_file_and_no_filter(self):
        parser = argparse.ArgumentParser()
        link_card_cli.add_commands(parser.add_subparsers(dest="command"))
        args = parser.parse_args(["link-cards", "export-reviews", "--anchor", UNCTAD])
        self.assertEqual(vars(args), {"command": "link-cards", "link_cards_action": "export-reviews", "anchor": UNCTAD,
                                      "out": None})
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            parser.parse_args(["link-cards", "export-reviews"])

    def test_repeated_exports_are_identical_bytes_on_stdout_and_in_a_file(self):
        self.history()
        out = self.root / "reviews.json"
        first = self.run_cli(out)
        self.assertEqual(first[0], 0, first[2])
        second = self.run_cli(out)
        printed = self.run_cli()
        self.assertEqual(out.read_bytes(), lcr.export_bytes(self.content, self.records, fakes.ANCHOR_ID,
                                                           fakes.TRANSMISSION))
        self.assertEqual((second[0], printed[0]), (0, 0))
        self.assertEqual(printed[1], out.read_bytes())
        data = json.loads(out.read_bytes())
        self.assertEqual([d["decision"] for d in data["decisions"]], ["evidence_checked", "rejected", "verified"])
        self.assertEqual(data["decisions"][0]["superseded_by"], data["decisions"][1]["decision_id"])

    def test_an_unreadable_history_fails_the_export_and_writes_nothing(self):
        self.history()
        out = self.root / "reviews.json"
        out.write_bytes(b"earlier export\n")
        (self.records / fakes.ANCHOR_ID / "decisions" / "000002.json").unlink()
        code, printed, errors = self.run_cli(out)
        self.assertEqual((code, printed), (1, b""))
        self.assertTrue(errors.startswith("Failed: "), errors)
        self.assertEqual(out.read_bytes(), b"earlier export\n")
        self.assertEqual(self.run_cli()[:2], (1, b""))

    def test_a_lost_last_or_only_decision_fails_the_export_and_writes_nothing(self):
        out = self.root / "reviews.json"
        self.history()
        self.assertEqual(self.run_cli(out)[0], 0)
        complete = out.read_bytes()
        decisions = self.records / fakes.ANCHOR_ID / "decisions"
        (decisions / "000003.json").unlink()  # The last decision, a verification of the other card.
        code, printed, errors = self.run_cli(out)
        self.assertEqual((code, printed), (1, b""))
        self.assertIn("names 3 decisions but only 2 are saved", errors)
        self.assertEqual(out.read_bytes(), complete)
        for name in ("000001.json", "000002.json"):
            (decisions / name).unlink()  # Every decision gone, the head still there.
        code, printed, errors = self.run_cli(out)
        self.assertEqual((code, printed), (1, b""))
        self.assertIn("names 3 decisions but only 0 are saved", errors)
        self.assertEqual(out.read_bytes(), complete)

    def test_main_dispatches_the_command(self):
        self.history()
        out = self.root / "via-main.json"
        argv = ["second_order", "link-cards", "export-reviews", "--anchor", fakes.ANCHOR_ID, "--out", str(out)]
        printed = io.BytesIO()
        console = io.TextIOWrapper(printed, encoding="utf-8")
        with mock.patch.object(sys, "argv", argv), mock.patch.object(sys, "stdout", console), \
                mock.patch.object(link_card_cli, "CONTENT_DIR", self.content), \
                mock.patch.object(link_card_cli, "RECORDS_DIR", self.records), \
                mock.patch.object(link_card_cli, "TRANSMISSION", fakes.TRANSMISSION):
            self.assertEqual(cli_main.main(), 0)
            console.flush()
        self.assertTrue(printed.getvalue().startswith(b"Wrote 3 decisions of test-report-2026-03-10 to "))
        self.assertEqual(out.read_bytes(), lcr.export_bytes(self.content, self.records, fakes.ANCHOR_ID,
                                                           fakes.TRANSMISSION))


class Fixtures(Api):
    """The replies the frontend reader is tested against: captured from this producer, never hand-written. Decisions
    are saved through the ledger with a fixed synthetic account, so their ids do not depend on the accounts store."""

    def save(self, content, anchor, card, decision, reason, transmission=None):
        report = lcr.load(content, anchor, transmission)
        body = json.dumps(lcr.binding(report, self.records, card) | {"decision": decision, "reason": reason})
        return lcr.save_decision(self.records, report, card, body.encode(), lcr.read_owner(self.records),
                                fakes.OWNER_ACCOUNT, lambda: fakes.FIXED)

    def test_frontend_fixtures(self):
        world = account_fakes.World(self.root / "accounts-world")
        served = {}
        # The two committed Hormuz cards of UNCTAD's report, with SYNTHETIC decisions on the fertilizer card.
        self.save(lc.LINK_CARDS_DIR, UNCTAD, FERTILIZER, "evidence_checked", CHECKED)
        self.save(lc.LINK_CARDS_DIR, UNCTAD, FERTILIZER, "rejected", REJECTED)
        fakes.write_owner(self.records, user_id=world.ids["admin"])
        options = self.options(lc.LINK_CARDS_DIR) | {"link_card_transmission": None}
        with TestClient(world.app(**options), base_url=account_fakes.BASE) as client:
            reply = client.post("/api/session/login", headers=account_fakes.SESSION_WRITE,
                                json={"username": "admin", "password": account_fakes.PASSWORDS["admin"]})
            self.assertEqual(reply.status_code, 200)
            served["link-card-review-unctad-hormuz.json"] = client.get(path(UNCTAD)).json()
        # The SYNTHETIC world: a sourced card verified, a hypothesis checked on revision 1, then revision 2 published,
        # read by an administrator who is not the owner.
        self.save(self.content, fakes.ANCHOR_ID, fakes.SOURCED, "verified", CHECKED, fakes.TRANSMISSION)
        self.save(self.content, fakes.ANCHOR_ID, fakes.HYPOTHESIS, "evidence_checked", CHECKED, fakes.TRANSMISSION)
        fakes.publish_next(self.content, fakes.HYPOTHESIS)
        fakes.write_owner(self.records, user_id="u-someone-else")
        with TestClient(world.app(**self.options()), base_url=account_fakes.BASE) as client:
            client.post("/api/session/login", headers=account_fakes.SESSION_WRITE,
                        json={"username": "admin", "password": account_fakes.PASSWORDS["admin"]})
            served["link-card-review-synthetic.json"] = client.get(path()).json()
            saved = self.records / fakes.ANCHOR_ID / "decisions" / "000001.json"
            saved.write_text(saved.read_text(encoding="utf-8").replace(CHECKED, "Edited later."), encoding="utf-8")
            served["link-card-review-invalid.json"] = client.get(path()).json()
        self.assertEqual([c["decisions"][-1]["state"] for c in served["link-card-review-synthetic.json"]["cards"]],
                         ["earlier_revision", "current"])
        self.assertEqual(served["link-card-review-invalid.json"]["history"]["state"], "invalid")
        for name, reply in served.items():
            text = json.dumps(reply, ensure_ascii=False)
            self.assertNotIn(str(self.root), text, name)
            self.assertNotIn(world.ids["admin"], text, name)
            target = FIXTURES / name
            if os.environ.get(WRITE_FIXTURES) == "1":
                target.write_bytes((json.dumps(reply, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
            else:
                self.assertEqual(reply, json.loads(target.read_text(encoding="utf-8")),
                                 f"{name} is stale; regenerate it with {WRITE_FIXTURES}=1 python -m unittest discover "
                                 "-s tests -p test_link_card_review_api.py")


if __name__ == "__main__":
    unittest.main()
