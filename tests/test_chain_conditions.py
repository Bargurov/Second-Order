"""A general chain loads from its own files and its pin; what it cites from the fuels or metals content is compared
(chain_compare), never checked at load. On a SYNTHETIC world (chain_fakes.write_world) with the SYNTHETIC fuels chain
published (test_chain_api.Api): a reworded cited direction line or a reworded chosen "flips when" line shows Evidence
changed with the approval on an earlier basis and the history reachable; a line the chain does not use changes
nothing; a reworded effect text that drops a claim, or a revised metals entry, is that link's change; a chain file
whose links and pin no longer agree is still refused alone; and mechanism content that cannot be read, or a fuels file
that is absent, makes each chain citing it cannot be verified instead of refusing the whole read.

What a link shows beside its cited words (event-chain-0.3, pin.context): the owner's reproduction 1, a changed "changes
when" line of a cited driver, or a changed lag, lag attribution or claim sentence of a cited channel, shows Evidence
changed with the pinned values still shown, the approval on an earlier basis, another basis id and a reading from the
old screen refused with nothing written; an item the chain does not show changes nothing; an earlier event-chain-0.2
version shows none of these values and is never changed by them; a broken context is refused at load, naming its place;
and the pin writes the context exactly.

Pinned and current: a fuels item's title, author, review state and sources are served under `current` and named in Rests
on by one sentence that says it is current and outside the approved basis; a change to them changes only that, never the
state, the approval or the basis. Every test drives chain_view.view, chain_records.save_reading and/or the API. Every
owner value here is a marked test value."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import chain_fakes  # noqa: E402
import event_chain_fakes  # noqa: E402
from second_order import (chain_compare, chain_pin, chain_records, chain_schema, chain_served, chain_view,  # noqa: E402
                          fuels_mechanisms)
from second_order.event_chain_records import RecordRefused  # noqa: E402
from second_order.event_chain_schema import ChainRefused  # noqa: E402
from test_chain_api import Api  # noqa: E402
from test_chain_pin import fuels_version, metals_version  # noqa: E402
from test_chain_view import ACCOUNT, CHAIN, PATH, SENTENCE, TEST, clock  # noqa: E402

API_PATH = f"/api/chains/{CHAIN}"
DRIVERS, TRANSMISSION = fuels_mechanisms.DRIVERS_FILE, fuels_mechanisms.TRANSMISSION_FILE
REWORDED_DIRECTION = "Simulated: when refining is tight, the effect is said another way."
REWORDED_FLIP = "Simulated: freight demand is soft, so carriers take on fuel costs."
REWORDED_UNUSED = "Simulated: when inventories are ample, the effect is said another way."
WITHOUT_FIXED_CLAIM = chain_fakes.EFFECT_TEXT.replace("absorb more of it", "take on more of it")
REVISED_RESTART = ("When a halted mine restarts in stages, the metal it would have supplied reaches users later than "
                   "first planned.")
REFINING = "Simulated: the refining driver"  # The driver's title, as chain_fakes writes it.
SHIPPING = "Simulated: shipping logistics"  # The channel's sector, its title.
DAMAGED = "damaged-runs"
OLD = "old-runs"
CONTEXT = "What step {step} shows beside the words it cites is no longer as pinned in {title}: {what}"
PINNED_CHANGES_WHEN = "Simulated: the refining condition reverses."  # As chain_fakes writes it, and the pin keeps it.
NEW_CHANGES_WHEN = "Simulated: the refining condition turns the other way."
UNUSED_CHANGES_WHEN = "Simulated: the inventories condition turns the other way."
PINNED_LAG = "Simulated: weeks to quarters."
NEW_LAG = "Simulated: days to weeks."
PINNED_LAG_LINE = "Lag, for the channel as a whole, not sourced: " + PINNED_LAG
OWN_ASSUMES = "Assumes product stocks stay ample."  # run-rates' own Assumes line.
# The sentence that holds both claims, reworded so the cargo owners' claim breaks and the fixed carriers' still holds.
CARGO_BROKEN = chain_fakes.EFFECT_TEXT.replace("on to shippers;", "on to cargo owners;")
SOURCE = {"title": "Simulated: a note on freight surcharges", "publisher": "Simulated publisher", "date": None,
          "url": "https://example.invalid/freight", "checked_on": "2026-11-05", "locator": None}
DRIVER_NOT_PINNED = "This version does not pin what changes the driver, so it is not shown."
SECTOR_NOT_PINNED = ("This version does not pin the channel's lag or the sentence that holds the claim, so they are not "
                     "shown.")
DRIVER_PINNED = "One line of a fuels driver's direction, as pinned. Its cited sources are not retained documents."
CHANNEL_PINNED = "One of a fuels channel's second-order lines, as pinned. Its cited sources are not retained documents."
SECTOR_PINNED = ("The claim from a fuels channel's effect text, its lag and the lines chosen from what flips it, as "
                 "pinned.")
SECTOR_UNPINNED = ("The claim from a fuels channel's effect text and the lines chosen from what flips it, as "
                   "pinned.")  # A 0.2 party's Rests on names no lag.
CURRENT = 'Shown as the content holds it now, outside the approved basis: "{title}", {author}, {review}.'
AI, UNREVIEWED = "Claude (AI-drafted)", {"state": "unreviewed", "reviewed_on": None}
RETITLED = "Simulated: the refining driver, retitled"
REVIEWED = {"state": "reviewed", "reviewed_on": "2026-11-12"}
OLD_FIELDS = {"item_title", "author", "review", "sources"}
# The sentence that holds both claims, reworded around them: each claim still holds, word for word.
BOTH_CLAIMS_KEPT = chain_fakes.EFFECT_TEXT.replace("; simulated carriers", "; by contrast, simulated carriers")
WRITTEN_AS = ("chain_version: a new version is written as event-chain-0.3, whose pin holds what each link shows beside "
              "its cited words")
PINNED_CONTEXT = [
    {"link": "run-rates", "changes_when": [PINNED_CHANGES_WHEN]},
    {"link": "season", "changes_when": ["Simulated: the seasonality condition reverses."]},
    {"link": "cargo-owners", "sentence": SENTENCE, "lag": PINNED_LAG, "lag_sourced": False},
    {"link": "fixed-carriers", "sentence": SENTENCE, "lag": PINNED_LAG, "lag_sourced": False}]


def context(step: int, title: str, what: str) -> str:
    return CONTEXT.format(step=step, title=title, what=what)


def current(title: str, author: str = AI, review: str = "unreviewed") -> str:
    return CURRENT.format(title=title, author=author, review=review)


class Conditions(Api):
    """The world with the SYNTHETIC fuels chain published (Api.setUp); ``published`` is its v1.json as written."""

    def setUp(self):
        super().setUp()
        path = self.root / "content" / "chains" / CHAIN / "v1.json"
        self.published = json.loads(path.read_bytes().decode("utf-8"))

    def content_item(self, name: str, ident: str) -> dict:
        value = json.loads((self.folders.fuels_content / name).read_bytes().decode("utf-8"))
        return next(item for item in value["items"] if item["id"] == ident)

    def edit_content(self, name: str, ident: str, field: str, number: int | None, text: str) -> None:
        """chain_fakes.edit_content on the world's SYNTHETIC drivers.json or transmission.json, then the edited line
        as the file now holds it, written with LF."""
        chain_fakes.edit_content(self.folders.fuels_content, name, ident, field, number, text)
        self.assertNotIn(b"\r", (self.folders.fuels_content / name).read_bytes())
        found = self.content_item(name, ident)
        self.assertEqual(found[field] if number is None else found[field][number], text)

    def get(self, path: str = API_PATH):
        with self.app() as client:
            return client.get(path)

    def assert_shown_as_pinned(self, served: dict) -> None:
        """What the published (event-chain-0.3) links show beside their cited words, from the pin: the refining driver's
        "changes when" line, and each sector party's sentence, lag and Lag line, whatever the content holds now."""
        links = {link["id"]: link for link in served["links"]}
        self.assertEqual(links["run-rates"]["assumes"], ["Changes when: " + PINNED_CHANGES_WHEN, OWN_ASSUMES])
        for ident, flip in (("cargo-owners", chain_fakes.FLIPS[0]), ("fixed-carriers", chain_fakes.FLIPS[1])):
            link = links[ident]
            self.assertEqual((link["assumes"], link["sentence"], link["lag"]),
                             (["Flips when: " + flip, PINNED_LAG_LINE], SENTENCE,
                              {"text": PINNED_LAG, "sourced": False}), ident)


class ChangedContentTests(Conditions):
    def setUp(self):
        super().setUp()
        self.approval = self.review()

    def test_a_reworded_cited_direction_line_is_evidence_changed(self):
        pinned = chain_fakes.fuels_links()[3]["line"]
        self.assertEqual(self.content_item(DRIVERS, "refining")["direction"][0], pinned)
        self.edit_content(DRIVERS, "refining", "direction", 0, REWORDED_DIRECTION)
        shown = self.view()  # Loads: no ChainRefused.
        self.assertEqual(shown["chain"]["state"], "evidence_changed")
        self.assertIn(chain_compare.CITED_CHANGED.format(step=4, title=REFINING), shown["chain"]["reasons"])
        link = self.link(shown, "run-rates")
        self.assertEqual((link["step"], link["rests_on"]["state"], link["words"]), (4, "changed", pinned))
        self.assertEqual((shown["approval"]["state"], shown["approval"]["review_id"]),
                         ("approved_earlier_basis", self.approval["review_id"]))
        self.assertEqual([item["version"] for item in shown["history"]["versions"]], [1])
        self.assertEqual([(item["review_id"], item["state"]) for item in shown["history"]["reviews"]],
                         [(self.approval["review_id"], "approved_earlier_basis")])
        self.assertEqual(shown["history"]["state"], "valid")
        reply = self.get()
        self.assertEqual(reply.status_code, 200, reply.text)
        self.assertEqual((reply.json()["chain"]["state"], reply.json()["chain"]["reasons"],
                          reply.json()["approval"]["state"]),
                         ("evidence_changed", shown["chain"]["reasons"], "approved_earlier_basis"))

    def test_a_reworded_chosen_flips_when_line_is_evidence_changed(self):
        self.assertEqual(self.content_item(TRANSMISSION, "shipping_logistics")["flips_when"][0], chain_fakes.FLIPS[0])
        self.edit_content(TRANSMISSION, "shipping_logistics", "flips_when", 0, REWORDED_FLIP)
        shown = self.view()
        cargo, fixed = self.link(shown, "cargo-owners"), self.link(shown, "fixed-carriers")
        self.assertEqual((cargo["step"], cargo["rests_on"]["state"]), (7, "changed"))
        self.assertEqual(cargo["conditions"], [chain_fakes.FLIPS[0]])  # The pinned words, as pinned.
        self.assertEqual((fixed["step"], fixed["rests_on"]["state"]), (8, "same"))
        self.assertEqual((shown["chain"]["state"], shown["chain"]["reasons"]),
                         ("evidence_changed", [chain_compare.CITED_CHANGED.format(step=7, title=SHIPPING)]))
        self.assertEqual(shown["approval"]["state"], "approved_earlier_basis")
        reply = self.get()
        self.assertEqual(reply.status_code, 200, reply.text)
        self.assertEqual((reply.json()["chain"]["state"], reply.json()["approval"]["state"]),
                         ("evidence_changed", "approved_earlier_basis"))
        states = {link["id"]: link["rests_on"]["state"] for link in reply.json()["links"]}
        self.assertEqual((states["cargo-owners"], states["fixed-carriers"]), ("changed", "same"))

    def test_a_line_the_chain_does_not_use_changes_nothing(self):
        before = self.view()
        self.assertEqual((before["chain"]["state"], before["approval"]["state"]), ("available", "approved"))
        # No exposure chose the third flips-when line, and no link cites the inventories driver.
        self.edit_content(TRANSMISSION, "shipping_logistics", "flips_when", 2, REWORDED_FLIP)
        self.edit_content(DRIVERS, "inventories", "direction", 0, REWORDED_UNUSED)
        shown = self.view()
        self.assertEqual((shown["chain"]["state"], shown["chain"]["reasons"]), ("available", []))
        self.assertEqual((shown["approval"]["state"], shown["approval"]["review_id"]),
                         ("approved", self.approval["review_id"]))
        self.assertEqual(shown["basis_id"], before["basis_id"])
        reply = self.get()
        self.assertEqual(reply.status_code, 200, reply.text)
        self.assertEqual((reply.json()["chain"]["state"], reply.json()["approval"]["state"], reply.json()["basis_id"]),
                         ("available", "approved", before["basis_id"]))


class MovedContentRuleTests(Conditions):
    """The two content rules the load no longer runs, each met through the view: a claim the channel's effect text no
    longer holds, and a metals entry whose text was revised."""

    def test_an_effect_text_that_drops_a_sector_claim_is_evidence_changed(self):
        """The edit is inside the sentence that holds both claims: the cargo owners' claim is still held, so their link
        changed only beside its words (the sentence it shows, event-chain-0.3)."""
        self.assertIn(chain_fakes.FIXED_CLAIM, chain_fakes.EFFECT_TEXT)
        self.assertNotIn(chain_fakes.FIXED_CLAIM, WITHOUT_FIXED_CLAIM)
        self.assertIn(chain_fakes.CARGO_CLAIM, WITHOUT_FIXED_CLAIM)
        self.edit_content(TRANSMISSION, "shipping_logistics", "effect_text", None, WITHOUT_FIXED_CLAIM)
        shown = self.view()
        fixed, cargo = self.link(shown, "fixed-carriers"), self.link(shown, "cargo-owners")
        self.assertEqual((fixed["step"], fixed["rests_on"]["state"], fixed["claim"]),
                         (8, "changed", chain_fakes.FIXED_CLAIM))
        self.assertEqual(cargo["rests_on"]["state"], "context_changed")
        self.assertEqual((shown["chain"]["state"], shown["chain"]["reasons"]),
                         ("evidence_changed", [context(7, SHIPPING, "the sentence that holds the claim"),
                                               chain_compare.CITED_CHANGED.format(step=8, title=SHIPPING)]))
        reply = self.get()
        self.assertEqual((reply.status_code, reply.json()["chain"]["state"]), (200, "evidence_changed"))

    def revise_metals_entry(self, ident: str, text: str) -> None:
        """Publish version 2 of the world's SYNTHETIC metals mechanism list with ``ident``'s text revised."""
        folder = self.folders.metals / "mechanisms"
        index = json.loads((folder / "index.json").read_bytes().decode("utf-8"))
        first = json.loads((folder / "v1.json").read_bytes().decode("utf-8"))
        second = {**first, "version": 2, "entries": [{**entry, "text": text} if entry["id"] == ident else entry
                                                     for entry in first["entries"]]}
        self.assertNotEqual(second["entries"], first["entries"])
        event_chain_fakes._write(folder / "v2.json", second)
        index["versions"].append({"version": 2, "file": "v2.json", "published_on": "2026-11-12",
                                  "sha256": hashlib.sha256(event_chain_fakes._canonical(second)).hexdigest()})
        event_chain_fakes._write(folder / "index.json", index)

    def test_a_revised_metals_entry_text_is_changed(self):
        self.publish([metals_version()], chain_id="pit-halt")
        self.revise_metals_entry("restart-takes-time", REVISED_RESTART)
        shown = self.view("pit-halt")
        restart, stocks = self.link(shown, "restart"), self.link(shown, "stocks")
        self.assertEqual((restart["step"], restart["rests_on"]["state"], restart["words"]),
                         (4, "changed", event_chain_fakes.MECHANISMS["restart-takes-time"]))
        self.assertEqual(stocks["rests_on"]["state"], "same")
        self.assertEqual((shown["chain"]["state"], shown["chain"]["reasons"]),
                         ("evidence_changed",
                          [chain_compare.CITED_CHANGED.format(step=4, title="metals:restart-takes-time")]))
        reply = self.get("/api/chains/pit-halt")
        self.assertEqual((reply.status_code, reply.json()["chain"]["state"]), (200, "evidence_changed"))


class DamagedFileTests(Conditions):
    """A version edited after it was pinned, its index SHA-256 recomputed (chain_fakes.write_chain), so only the rule
    between its links and its pin refuses it. A version file whose SHA-256 no longer matches its index stays refused:
    test_chain_schema.ChainSchemaTest.test_a_version_file_that_differs_from_its_index_is_refused (the loader) and
    test_chain_view.IndexTests.test_the_index_survives_a_refused_chain (the view, the index and the Desk)."""

    def refused(self, edit) -> str:
        version = json.loads(json.dumps(self.published))
        version["id"] = DAMAGED
        edit(version)
        chain_fakes.write_chain(self.root / "content", DAMAGED, [version], ["2026-11-10"])
        with self.assertRaises(ChainRefused) as caught:
            self.view(DAMAGED)
        message = caught.exception.message
        self.assertEqual(caught.exception.status, 500)
        self.assertTrue(message.startswith(f"chains/{DAMAGED}/v1.json."), message)
        index = chain_view.index(self.folders)
        self.assertEqual(index["general"], {"state": "ready", "problem": None})
        self.assertEqual([row["id"] for group in index["groups"] for row in group["chains"]], [CHAIN])
        self.assertEqual(index["refused"], [{"id": DAMAGED, "problem": message}])
        self.assertEqual(self.view()["chain"]["state"], "available")  # The other chain still loads.
        reply = self.get(f"/api/chains/{DAMAGED}")
        self.assertEqual((reply.status_code, reply.json()), (500, {"detail": message}))
        self.assertEqual(self.get().status_code, 200)
        return message

    def test_a_mechanism_line_that_differs_from_its_pinned_words_is_refused(self):
        other = self.content_item(DRIVERS, "refining")["direction"][1]  # A line the item holds, not the pinned one.
        self.assertNotEqual(other, self.published["links"][3]["line"])

        def edit(version):
            version["links"][3]["line"] = other

        message = self.refused(edit)
        self.assertIn(f"chains/{DAMAGED}/v1.json.pin.cited[0].words", message)

    def test_sector_conditions_that_differ_from_their_pinned_words_are_refused(self):
        def edit(version):
            version["links"][6]["conditions"] = [chain_fakes.FLIPS[2]]  # A line the channel holds, not the pinned one.

        message = self.refused(edit)
        self.assertIn(f"chains/{DAMAGED}/v1.json.pin.cited[3].words", message)

    def test_a_pin_without_a_mechanisms_cited_words_is_refused(self):
        def edit(version):
            version["pin"]["cited"] = [item for item in version["pin"]["cited"] if item["link"] != "run-rates"]

        message = self.refused(edit)
        self.assertIn(f"chains/{DAMAGED}/v1.json.links[3]", message)

    def test_a_pin_without_what_a_link_shows_beside_its_cited_words_is_refused(self):
        def edit(version):
            version["pin"]["context"] = [item for item in version["pin"]["context"] if item["link"] != "fixed-carriers"]

        message = self.refused(edit)
        self.assertIn(f"chains/{DAMAGED}/v1.json.links[7]:", message)


class UnreadableContentTests(Conditions):
    def test_unreadable_fuels_mechanism_content_makes_the_chain_cannot_verify(self):
        (self.folders.fuels_content / DRIVERS).write_bytes(b"not json")
        shown = self.view()
        self.assertEqual((shown["chain"]["state"], shown["chain"]["reasons"]),
                         ("cannot_verify", [chain_compare.CONTENT_UNREADABLE]))
        for ident, ref in (("run-rates", "drivers:refining"), ("capacity", "transmission:refiners_energy"),
                           ("cargo-owners", "transmission:shipping_logistics")):
            with self.subTest(ident):
                link = self.link(shown, ident)
                self.assertEqual(link["rests_on"]["state"], "unreadable")
                self.assertEqual(link["rests_on"]["text"], " ".join([
                    chain_served.ITEM_UNREAD.format(ref=ref), chain_compare.CONTENT_UNREADABLE + "."]))
        self.assertEqual(self.link(shown, "run-rates")["words"], chain_fakes.fuels_links()[3]["line"])
        self.assert_shown_as_pinned(shown)  # Neither fuels file reads, and the pinned values still show.
        index = chain_view.index(self.folders)
        self.assertEqual(index["general"], {"state": "ready", "problem": None})
        self.assertEqual(index["refused"], [])
        self.assertEqual([(group["domain"], [(row["id"], row["state"], row["path"]) for row in group["chains"]])
                          for group in index["groups"]], [("fuels", [(CHAIN, "cannot_verify", PATH)])])
        chain, listed = self.get(), self.get("/api/chains")
        self.assertEqual((chain.status_code, listed.status_code), (200, 200), chain.text + listed.text)
        self.assertEqual((chain.json()["chain"]["state"], chain.json()["chain"]["reasons"]),
                         ("cannot_verify", [chain_compare.CONTENT_UNREADABLE]))
        self.assertEqual(listed.json()["general"]["state"], "ready")

    def test_an_unreadable_metals_mechanism_list_makes_only_a_metals_chain_cannot_verify(self):
        self.publish([metals_version()], chain_id="pit-halt")
        (self.folders.metals / "mechanisms" / "index.json").write_bytes(b"not json")
        shown = self.view("pit-halt")
        self.assertEqual((shown["chain"]["state"], shown["chain"]["reasons"]),
                         ("cannot_verify", [chain_compare.METALS_UNREADABLE]))
        self.assertEqual({self.link(shown, ident)["rests_on"]["state"] for ident in ("restart", "stocks")},
                         {"unreadable"})
        self.assertEqual(self.view()["chain"]["state"], "available")
        index = chain_view.index(self.folders)
        self.assertEqual((index["general"]["state"], index["refused"]), ("ready", []))
        self.assertEqual({row["id"]: row["state"] for group in index["groups"] for row in group["chains"]},
                         {CHAIN: "available", "pit-halt": "cannot_verify"})
        reply = self.get("/api/chains/pit-halt")
        self.assertEqual((reply.status_code, reply.json()["chain"]["state"]), (200, "cannot_verify"))



class AbsentContentTests(Conditions):
    """A fuels mechanism file that is absent is content this machine cannot read: the links citing it cannot be
    verified, never "changed"; the links citing the other file are compared as usual."""

    def setUp(self):
        super().setUp()
        self.approval = self.review()

    def absent(self, name: str, unread: dict[str, str], same: tuple[str, ...]) -> None:
        (self.folders.fuels_content / name).unlink()
        shown = self.view()
        self.assertEqual((shown["chain"]["state"], shown["chain"]["reasons"]),
                         ("cannot_verify", [chain_compare.CONTENT_UNREADABLE]))
        self.assertEqual(shown["approval"]["state"], "approved_earlier_basis")
        for ident, ref in unread.items():
            with self.subTest(ident):
                link = self.link(shown, ident)
                self.assertEqual(link["rests_on"]["state"], "unreadable")
                self.assertEqual(link["rests_on"]["text"], " ".join([
                    chain_served.ITEM_UNREAD.format(ref=ref), chain_compare.CONTENT_UNREADABLE + "."]))
        self.assertEqual({self.link(shown, ident)["rests_on"]["state"] for ident in same}, {"same"})
        self.assert_shown_as_pinned(shown)  # The absent file's items still show what was pinned beside their words.
        reply = self.get()
        self.assertEqual(reply.status_code, 200, reply.text)
        served = reply.json()
        self.assertEqual((served["chain"]["state"], served["chain"]["reasons"], served["approval"]["state"]),
                         ("cannot_verify", [chain_compare.CONTENT_UNREADABLE], "approved_earlier_basis"))
        self.assert_shown_as_pinned(served)
        states = {link["id"]: link["rests_on"]["state"] for link in served["links"]}
        self.assertEqual({ident: states[ident] for ident in [*unread, *same]},
                         {**{ident: "unreadable" for ident in unread}, **{ident: "same" for ident in same}})

    def test_an_absent_drivers_file_cannot_be_verified(self):
        self.absent(DRIVERS, {"run-rates": "drivers:refining", "season": "drivers:seasonality"},
                    ("capacity", "cargo-owners", "fixed-carriers"))

    def test_an_absent_transmission_file_cannot_be_verified(self):
        self.absent(TRANSMISSION, {"capacity": "transmission:refiners_energy",
                                   "cargo-owners": "transmission:shipping_logistics",
                                   "fixed-carriers": "transmission:shipping_logistics"},
                    ("run-rates", "season"))


class Reproduction(Conditions):
    """The owner's reproduction 1: the chain is published and approved, a reading body is built on the basis the view
    showed (kept, as an open page keeps it), and then only what a link shows beside its cited words changes."""

    def setUp(self):
        super().setUp()
        self.approval = self.review()
        self.body = self.reading_from(self.view())

    def reading_from(self, shown: dict) -> dict:
        """A reading body bound to what ``shown`` served, as World.read builds it."""
        return {"request_id": self.request_id(), "parent_reading_id": shown["binding"]["parent_reading_id"],
                "chain_sha256": shown["binding"]["chain_sha256"], "approval_id": shown["binding"]["approval_id"],
                "basis_id": shown["basis_id"],
                "judgments": {item["id"]: {"short_term": "holds", "long_term": "not_sure"}
                              for item in shown["exposures"]},
                "line": TEST + "the freight parties look closest to me"}

    def save_old_body(self) -> dict:
        return chain_records.save_reading(self.records, chain_view.current(self.folders, CHAIN),
                                          json.dumps(self.body).encode("utf-8"), ACCOUNT, clock)

    def assert_no_longer_current(self, shown: dict, reasons: list[str], since: dict[str, tuple[int, str]]) -> None:
        """Evidence changed with exactly ``reasons``, the approval on an earlier basis, another basis id, each link in
        ``since`` (id -> (step, state)) listed and counted, and the API serving the same."""
        with self.subTest("the state and its reasons"):
            self.assertEqual((shown["chain"]["state"], shown["chain"]["reasons"]), ("evidence_changed", reasons))
        with self.subTest("the approval"):
            self.assertEqual((shown["approval"]["state"], shown["approval"]["review_id"]),
                             ("approved_earlier_basis", self.approval["review_id"]))
        with self.subTest("the basis"):
            self.assertNotEqual(shown["basis_id"], self.body["basis_id"])
        with self.subTest("since"):
            self.assertEqual(shown["since"]["items"], [{"kind": "cited", "link": ident, "step": step, "state": state,
                                                        "counted": True} for ident, (step, state) in since.items()])
            self.assertEqual(shown["since"]["counted"], len(since))
        reply = self.get()
        with self.subTest("the API"):
            self.assertEqual(reply.status_code, 200, reply.text)
            self.assertEqual({key: reply.json()[key] for key in ("chain", "approval", "basis_id", "since", "links")},
                             {key: shown[key] for key in ("chain", "approval", "basis_id", "since", "links")})

    def assert_parties(self, shown: dict, states: dict[str, str]) -> None:
        """Each sector party still shows its pinned sentence, lag and Lag line, in whatever state ``states`` names."""
        for ident, flip in (("cargo-owners", chain_fakes.FLIPS[0]), ("fixed-carriers", chain_fakes.FLIPS[1])):
            link = self.link(shown, ident)
            with self.subTest(ident):
                self.assertEqual(link["rests_on"]["state"], states[ident])
                self.assertEqual(link["assumes"], ["Flips when: " + flip, PINNED_LAG_LINE])
                self.assertEqual((link["sentence"], link["lag"]), (SENTENCE, {"text": PINNED_LAG, "sourced": False}))
        self.assertEqual({item["id"]: item["sentence"] for item in shown["exposures"]},
                         {"cargo-owners": SENTENCE, "fixed-carriers": SENTENCE})


class ReproductionTests(Reproduction):
    def test_the_reason_is_worded_as_the_controller_ruled(self):
        self.assertEqual(chain_compare.CONTEXT_CHANGED, CONTEXT)

    def test_a_changed_changes_when_line_is_evidence_changed_and_the_pinned_line_is_shown(self):
        self.edit_content(DRIVERS, "refining", "changes_when", 0, NEW_CHANGES_WHEN)
        shown = self.view()
        reason = context(4, REFINING, "what changes the driver")
        self.assert_no_longer_current(shown, [reason], {"run-rates": (4, "context_changed")})
        link = self.link(shown, "run-rates")
        with self.subTest("Assumes shows the pinned line"):
            self.assertEqual(link["assumes"], ["Changes when: " + PINNED_CHANGES_WHEN, OWN_ASSUMES])
            self.assertFalse(NEW_CHANGES_WHEN in json.dumps(shown), "the new line is shown")
        with self.subTest("what it rests on"):
            self.assertEqual(link["rests_on"]["state"], "context_changed")
            self.assertEqual(link["rests_on"]["text"], " ".join([DRIVER_PINNED, reason + ".", current(REFINING)]))
            self.assertEqual(link["words"], chain_fakes.fuels_links()[3]["line"])

    def test_a_reading_from_the_screen_before_the_change_is_refused_and_nothing_is_written(self):
        """The approval is no longer current, so the record code refuses with its no-approval 409 before it compares
        the basis (chain_records.save_reading's order); the basis has changed too."""
        self.edit_content(DRIVERS, "refining", "changes_when", 0, NEW_CHANGES_WHEN)
        with self.assertRaises(RecordRefused) as caught:
            self.save_old_body()
        self.assertEqual((caught.exception.status, caught.exception.message), (409, chain_records.NO_APPROVAL))
        self.assertNotEqual(chain_view.current(self.folders, CHAIN)["basis_id"], self.body["basis_id"])
        self.assertEqual(chain_records.history(self.records, "readings", CHAIN), [])
        self.assertEqual(self.files(), [f"reviews/{CHAIN}/000001.json"])

    def test_the_api_refuses_the_reading_from_the_screen_before_the_change(self):
        with self.app() as client:
            body = self.reading_body(client)
            self.edit_content(DRIVERS, "refining", "changes_when", 0, NEW_CHANGES_WHEN)
            reply = self.post(client, "readings", body)
            self.assertEqual((reply.status_code, reply.json()), (409, {"detail": chain_records.NO_APPROVAL,
                                                                       "latest": None}))
        self.assertEqual(self.files(), [f"reviews/{CHAIN}/000001.json"])

    def test_a_changed_lag_is_evidence_changed_for_each_party_and_the_pinned_lag_is_shown(self):
        self.edit_content(TRANSMISSION, "shipping_logistics", "lag", None, NEW_LAG)
        shown = self.view()
        self.assert_no_longer_current(shown, [context(7, SHIPPING, "the channel's lag"),
                                              context(8, SHIPPING, "the channel's lag")],
                                      {"cargo-owners": (7, "context_changed"), "fixed-carriers": (8, "context_changed")})
        self.assert_parties(shown, {"cargo-owners": "context_changed", "fixed-carriers": "context_changed"})
        self.assertFalse(NEW_LAG in json.dumps(shown), "the new lag is shown")
        with self.assertRaises(RecordRefused) as caught:
            self.save_old_body()
        self.assertEqual((caught.exception.status, self.files()), (409, [f"reviews/{CHAIN}/000001.json"]))

    def test_a_lag_that_turns_sourced_alone_is_evidence_changed(self):
        self.edit_content(TRANSMISSION, "shipping_logistics", "sources", None, [SOURCE])  # true needs a listed source
        self.assertEqual(self.view()["chain"]["state"], "available")  # A sector party does not show its sources.
        self.edit_content(TRANSMISSION, "shipping_logistics", "lag_sourced", None, True)
        shown = self.view()
        self.assert_no_longer_current(shown, [context(7, SHIPPING, "whether the lag is sourced"),
                                              context(8, SHIPPING, "whether the lag is sourced")],
                                      {"cargo-owners": (7, "context_changed"), "fixed-carriers": (8, "context_changed")})
        self.assert_parties(shown, {"cargo-owners": "context_changed", "fixed-carriers": "context_changed"})

    def test_a_reworded_claim_sentence_is_each_partys_own_change(self):
        """One edit inside the sentence that holds both claims: the cargo owners' claim words break ("changed", which
        wins), the fixed carriers' still hold while their sentence differs ("context_changed")."""
        self.assertIn(chain_fakes.FIXED_CLAIM, CARGO_BROKEN)
        self.assertNotIn(chain_fakes.CARGO_CLAIM, CARGO_BROKEN)
        self.edit_content(TRANSMISSION, "shipping_logistics", "effect_text", None, CARGO_BROKEN)
        shown = self.view()
        self.assert_no_longer_current(shown, [chain_compare.CITED_CHANGED.format(step=7, title=SHIPPING),
                                              context(8, SHIPPING, "the sentence that holds the claim")],
                                      {"cargo-owners": (7, "changed"), "fixed-carriers": (8, "context_changed")})
        self.assert_parties(shown, {"cargo-owners": "changed", "fixed-carriers": "context_changed"})

    def test_two_or_three_changed_fields_are_named_together(self):
        """The lag and the claim's sentence change together ("a and b"); then the lag turns sourced too ("a, b and
        c"). The edit keeps both claims word for word, so both parties change only beside their words."""
        self.assertTrue(chain_fakes.CARGO_CLAIM in BOTH_CLAIMS_KEPT and chain_fakes.FIXED_CLAIM in BOTH_CLAIMS_KEPT)
        self.edit_content(TRANSMISSION, "shipping_logistics", "lag", None, NEW_LAG)
        self.edit_content(TRANSMISSION, "shipping_logistics", "effect_text", None, BOTH_CLAIMS_KEPT)
        two = "the channel's lag and the sentence that holds the claim"
        self.assert_no_longer_current(self.view(), [context(7, SHIPPING, two), context(8, SHIPPING, two)],
                                      {"cargo-owners": (7, "context_changed"), "fixed-carriers": (8, "context_changed")})
        self.edit_content(TRANSMISSION, "shipping_logistics", "sources", None, [SOURCE])
        self.edit_content(TRANSMISSION, "shipping_logistics", "lag_sourced", None, True)
        three = "the channel's lag, whether the lag is sourced and the sentence that holds the claim"
        shown = self.view()
        self.assertEqual(shown["chain"]["reasons"], [context(7, SHIPPING, three), context(8, SHIPPING, three)])
        self.assertEqual(self.link(shown, "fixed-carriers")["rests_on"]["text"],
                         " ".join([SECTOR_PINNED, context(8, SHIPPING, three) + ".", current(SHIPPING)]))
        self.assert_parties(shown, {"cargo-owners": "context_changed", "fixed-carriers": "context_changed"})

    def test_items_the_chain_does_not_show_change_nothing(self):
        """A driver no link cites, a channel no link cites, and the lag of a channel only a mechanism cites (a
        mechanism of a channel shows nothing beside its cited line)."""
        before = self.view()
        self.edit_content(DRIVERS, "inventories", "changes_when", 0, UNUSED_CHANGES_WHEN)
        self.edit_content(TRANSMISSION, "aviation", "lag", None, NEW_LAG)
        self.edit_content(TRANSMISSION, "refiners_energy", "lag", None, NEW_LAG)
        shown = self.view()
        self.assertEqual((shown["chain"]["state"], shown["chain"]["reasons"]), ("available", []))
        self.assertEqual((shown["approval"]["state"], shown["approval"]["review_id"]),
                         ("approved", self.approval["review_id"]))
        self.assertEqual((shown["basis_id"], shown["links"]), (before["basis_id"], before["links"]))
        record = self.save_old_body()
        self.assertEqual(record["basis_id"], self.body["basis_id"])
        self.assertEqual(self.files(), [f"readings/{CHAIN}/000001.json", f"reviews/{CHAIN}/000001.json"])


class CurrentItemTests(Reproduction):
    """The owner's decision of 2026-11-16: a fuels item's title, author, review state and sources stay live, served
    under `current` and named in Rests on by one sentence marked as current and outside the approved basis; the pinned
    words, conditions and lag are not."""

    def edit_file(self, name: str, **fields) -> None:
        """Set top-level fields (the author, the review) of the world's SYNTHETIC drivers.json or transmission.json."""
        path = self.folders.fuels_content / name
        value = json.loads(path.read_bytes().decode("utf-8"))
        value.update(fields)
        path.write_bytes((json.dumps(value, indent=1) + "\n").encode("utf-8"))
        self.assertIsNotNone(fuels_mechanisms.load_drivers(self.folders.fuels_content))
        self.assertIsNotNone(fuels_mechanisms.load_transmission(self.folders.fuels_content))

    def without_current(self, link: dict) -> dict:
        """The link with `current` and its sentence (the last of Rests on) taken out: what comes from the pin."""
        shown = json.loads(json.dumps(link))
        found = shown.pop("current", None)
        if found is not None:
            review = found["review"]
            words = review["state"] + ("" if review["reviewed_on"] is None else " on " + review["reviewed_on"])
            sentence = " " + current(found["title"], found["author"], words)
            self.assertTrue(shown["rests_on"]["text"].endswith(sentence), shown["rests_on"]["text"])
            shown["rests_on"]["text"] = shown["rests_on"]["text"][:-len(sentence)]
        return shown

    def test_a_mechanism_serves_its_item_under_current_and_nowhere_else(self):
        self.assertEqual(chain_served.CURRENT_ITEM, CURRENT)
        shown = self.view()
        self.assertEqual(self.link(shown, "run-rates")["current"],
                         {"title": REFINING, "author": AI, "review": UNREVIEWED, "sources": []})
        self.assertEqual(self.link(shown, "capacity")["current"],
                         {"title": "Simulated: refiners energy", "author": AI, "review": UNREVIEWED, "sources": []})
        for link in shown["links"]:
            self.assertFalse(OLD_FIELDS & set(link), link["id"])
        texts = {ident: self.link(shown, ident)["rests_on"]["text"] for ident in ("run-rates", "capacity", "cargo-owners")}
        self.assertEqual(texts, {
            "run-rates": " ".join([DRIVER_PINNED, "Same as when pinned.", current(REFINING)]),
            "capacity": " ".join([CHANNEL_PINNED, "Same as when pinned.", current("Simulated: refiners energy")]),
            "cargo-owners": " ".join([SECTOR_PINNED, "Same as when pinned.", current(SHIPPING)])})

    def test_a_changed_title_author_review_or_source_changes_only_what_is_current(self):
        before = self.view()
        self.edit_content(DRIVERS, "refining", "title", None, RETITLED)
        self.edit_content(DRIVERS, "refining", "sources", None, [SOURCE])
        self.edit_file(DRIVERS, author="Owner", review=REVIEWED)
        shown = self.view()
        run = self.link(shown, "run-rates")
        self.assertEqual(run["current"], {"title": RETITLED, "author": "Owner", "review": REVIEWED, "sources": [SOURCE]})
        self.assertEqual(run["rests_on"]["text"], " ".join([DRIVER_PINNED, "Same as when pinned.",
                                                            current(RETITLED, "Owner", "reviewed on 2026-11-12")]))
        self.assertEqual(self.link(shown, "season")["current"]["review"], REVIEWED)  # The same file's other driver.
        self.assertEqual(self.link(shown, "capacity")["current"], self.link(before, "capacity")["current"])
        self.assertEqual([self.without_current(link) for link in shown["links"]],
                         [self.without_current(link) for link in before["links"]])
        self.assertEqual((shown["chain"]["state"], shown["chain"]["reasons"], shown["approval"]["state"],
                          shown["approval"]["review_id"], shown["basis_id"]),
                         ("available", [], "approved", self.approval["review_id"], self.body["basis_id"]))
        self.assertEqual(self.save_old_body()["basis_id"], self.body["basis_id"])  # Outside the basis: it saves.

    def test_a_sector_party_serves_its_channel_and_a_company_or_thesis_party_serves_none(self):
        self.edit_content(TRANSMISSION, "shipping_logistics", "sources", None, [SOURCE])
        shown = self.view()
        for ident in ("cargo-owners", "fixed-carriers"):
            self.assertEqual(self.link(shown, ident)["current"],
                             {"title": SHIPPING, "author": AI, "review": UNREVIEWED, "sources": [SOURCE]}, ident)
        self.assertEqual(shown["chain"]["state"], "available")
        self.publish([metals_version()], chain_id="pit-halt")
        metals = self.view("pit-halt")
        self.assertEqual({link["id"]: link["current"] for link in metals["links"]
                          if link["kind"] in ("mechanism", "exposure")},
                         {"restart": None, "stocks": None, "mine-supply": None, "company": None})
        self.assertEqual(self.link(metals, "restart")["rests_on"]["text"],
                         "The entry metals:restart-takes-time of the metals mechanism list, as pinned. Same as when "
                         "pinned.")

    def test_an_item_that_cannot_be_read_serves_no_current(self):
        (self.folders.fuels_content / TRANSMISSION).unlink()
        shown = self.view()
        for ident, ref in (("capacity", "transmission:refiners_energy"),
                           ("cargo-owners", "transmission:shipping_logistics")):
            link = self.link(shown, ident)
            self.assertEqual((link["current"], link["rests_on"]["text"]),
                             (None, " ".join([chain_served.ITEM_UNREAD.format(ref=ref),
                                              chain_compare.CONTENT_UNREADABLE + "."])), ident)
        self.assertEqual(self.link(shown, "run-rates")["current"]["title"], REFINING)  # Its own file still reads.


class EarlierVersionTests(Conditions):
    """An event-chain-0.2 version, built from the pinned 0.3 one (its context dropped), as the published chains of
    0.2 are: it loads, shows nothing it does not pin, and is never changed by what it does not pin."""

    def setUp(self):
        super().setUp()
        old = json.loads(json.dumps(self.published))
        old.update(id=OLD, chain_version="event-chain-0.2")
        old["pin"].pop("context", None)
        chain_fakes.write_chain(self.root / "content", OLD, [old], ["2026-11-10"])

    def test_it_loads_and_shows_no_value_it_does_not_pin(self):
        shown = self.view(OLD)
        self.assertEqual(shown["chain"]["state"], "available")
        lines = [line for link in shown["links"] for line in link["assumes"]]
        self.assertFalse([line for line in lines if line.startswith(("Changes when: ", "Lag, "))], lines)
        self.assertEqual(self.link(shown, "run-rates")["assumes"], [OWN_ASSUMES])
        self.assertEqual(self.link(shown, "season")["assumes"], [chain_served.NOTHING_NAMED])
        for ident, title in (("run-rates", REFINING), ("season", "Simulated: the seasonality driver")):
            self.assertEqual(self.link(shown, ident)["rests_on"]["text"],
                             " ".join([DRIVER_PINNED, "Same as when pinned.", DRIVER_NOT_PINNED, current(title)]), ident)
        self.assertNotIn(DRIVER_NOT_PINNED, self.link(shown, "capacity")["rests_on"]["text"])
        for ident, flip in (("cargo-owners", chain_fakes.FLIPS[0]), ("fixed-carriers", chain_fakes.FLIPS[1])):
            link = self.link(shown, ident)
            self.assertEqual((link["sentence"], link["lag"], link["assumes"]), (None, None, ["Flips when: " + flip]))
            self.assertEqual(link["rests_on"]["text"], " ".join([SECTOR_UNPINNED, "Same as when pinned.",
                                                                 SECTOR_NOT_PINNED, current(SHIPPING)]), ident)
            self.assertNotIn("its lag", link["rests_on"]["text"], ident)
        self.assertIn("its lag", self.link(self.view(CHAIN), "cargo-owners")["rests_on"]["text"])  # 0.3 pins it.
        self.assertEqual([item["sentence"] for item in shown["exposures"]], [None, None])
        self.assertNotIn(SENTENCE, chain_view.current(self.folders, OLD)["allowed"])  # Only what is shown.
        self.assertIn(SENTENCE, chain_view.current(self.folders, CHAIN)["allowed"])

    def test_a_change_beside_its_cited_words_leaves_its_approval_and_basis(self):
        approval = self.review(chain_id=OLD)
        before = self.view(OLD)
        self.edit_content(DRIVERS, "refining", "changes_when", 0, NEW_CHANGES_WHEN)
        self.edit_content(TRANSMISSION, "shipping_logistics", "lag", None, NEW_LAG)
        shown = self.view(OLD)
        self.assertEqual((shown["chain"]["state"], shown["approval"]["state"], shown["approval"]["review_id"]),
                         ("available", "approved", approval["review_id"]))
        self.assertEqual((shown["basis_id"], shown["links"]), (before["basis_id"], before["links"]))
        for text in (NEW_CHANGES_WHEN, NEW_LAG, PINNED_LAG):
            self.assertFalse(text in json.dumps(shown), text)
        self.read(chain_id=OLD)
        self.assertEqual(self.view(CHAIN)["chain"]["state"], "evidence_changed")  # The 0.3 chain pins them.


class ContextSchemaTests(Conditions):
    """pin.context at load (chain_schema.check_version on the published version, then edited): its shape, keys, order
    and coverage, and the sentence holding the pinned claim word for word. Each refusal names its place."""

    def refused(self, edit) -> str:
        version = json.loads(json.dumps(self.published))
        edit(version)
        with self.assertRaises(ChainRefused) as caught:
            chain_schema.check_version(version, CHAIN, 1, "v1")
        self.assertEqual(caught.exception.status, 500)
        return caught.exception.message

    def test_the_published_version_is_event_chain_0_3_and_loads(self):
        self.assertEqual(self.published["chain_version"], "event-chain-0.3")
        self.assertEqual(list(self.published["pin"]), ["event", "snapshot", "cited", "copper", "watch", "context"])
        self.assertEqual(chain_schema.check_version(json.loads(json.dumps(self.published)), CHAIN, 1, "v1")["pin"],
                         self.published["pin"])

    def test_a_broken_context_is_refused_naming_its_place(self):
        other = {"link": "capacity", "changes_when": [PINNED_CHANGES_WHEN]}
        for name, edit, place in (
                ("a 0.3 pin without it", lambda v: v["pin"].pop("context"), "v1.pin"),
                ("a 0.2 pin with it", lambda v: v.update(chain_version="event-chain-0.2"), "v1.pin"),
                ("an item for a link of another kind", lambda v: v["pin"]["context"].insert(1, other),
                 "v1.pin.context[1].link"),
                ("a missing item", lambda v: v["pin"]["context"].pop(3), "v1.links[7]"),
                ("a repeated item", lambda v: v["pin"]["context"].append(dict(v["pin"]["context"][3])),
                 "v1.pin.context[4].link"),
                ("items out of the links' order", lambda v: v["pin"]["context"].reverse(), "v1.pin.context[1].link"),
                ("a sentence without the claim",
                 lambda v: v["pin"]["context"][2].update(sentence="Simulated freight rates also depend on demand."),
                 "v1.pin.context[2].sentence"),
                ("no changes-when line", lambda v: v["pin"]["context"][0].update(changes_when=[]),
                 "v1.pin.context[0].changes_when"),
                ("a lag attribution that is not true or false",
                 lambda v: v["pin"]["context"][3].update(lag_sourced="no"), "v1.pin.context[3].lag_sourced"),
                ("a driver item with a channel's field", lambda v: v["pin"]["context"][0].update(lag=PINNED_LAG),
                 "v1.pin.context[0]"),
                ("a changes-when line of two lines",
                 lambda v: v["pin"]["context"][0].update(changes_when=["Simulated: the refining condition\nreverses."]),
                 "v1.pin.context[0].changes_when"),
                ("a lag of two lines", lambda v: v["pin"]["context"][2].update(lag="Simulated: weeks\nto quarters."),
                 "v1.pin.context[2].lag"),
                ("a lag past the fuels limit", lambda v: v["pin"]["context"][2].update(lag="Simulated: " + "x" * 240),
                 "v1.pin.context[2].lag"),
                ("a sentence of two lines",
                 lambda v: v["pin"]["context"][2].update(sentence=SENTENCE.replace("; ", ";\n")),
                 "v1.pin.context[2].sentence"),
                ("a sentence past the effect text's limit",
                 lambda v: v["pin"]["context"][2].update(sentence=SENTENCE + " x" * 300),
                 "v1.pin.context[2].sentence")):
            with self.subTest(name):
                self.assertTrue(self.refused(edit).startswith(place + ": "), (name, place))


class ContextPinTests(Conditions):
    def test_a_version_not_written_as_event_chain_0_3_is_not_pinned(self):
        version = {**fuels_version(), "chain_version": "event-chain-0.2"}
        with self.assertRaises(ChainRefused) as caught:
            chain_pin.pin(version, self.folders)
        self.assertEqual((caught.exception.status, caught.exception.message), (422, WRITTEN_AS))

    def test_the_pin_holds_what_each_link_shows_beside_its_cited_words(self):
        pinned = chain_pin.pin(fuels_version(), self.folders)
        self.assertEqual(list(pinned), ["event", "snapshot", "cited", "copper", "watch", "context"])
        self.assertEqual(pinned["context"], PINNED_CONTEXT)
        self.assertEqual(self.published["pin"]["context"], PINNED_CONTEXT)
        self.assertEqual(chain_pin.pin(metals_version(), self.folders)["context"], [])


if __name__ == "__main__":
    unittest.main()
