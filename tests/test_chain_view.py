"""The general chain as served (chain-view-0.1), the Chains index (chains-index-0.1), the event page's chain block
(entry-chains-0.1), the binding a save is checked against (current) and the Desk summaries, on a SYNTHETIC world
(chain_fakes.write_world). Every link shows what it rests on, what it assumes and what is missing; each exposure has its
own claim and only its own offsets; the three bases stay apart; a withheld figure is null, never left out. Every owner
value here is a marked test value."""
from datetime import date, datetime, timezone
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import chain_fakes  # noqa: E402
import event_chain_fakes  # noqa: E402
import fuels_fakes  # noqa: E402
from market_fakes import Clock, fill_inbox  # noqa: E402
from second_order import (chain_basis, chain_figures, chain_pin, chain_records, chain_served, chain_view,  # noqa: E402
                          event_chain_evidence, event_chain_view, fuels_view, inbox_archive, store)
from second_order.event_chain_schema import ChainRefused  # noqa: E402
from test_chain_pin import CHAIN, LATER_EXCERPT, fuels_version, metals_version  # noqa: E402
from test_event_inbox import EIA as EIA_FEED, eia_item, eia_rss  # noqa: E402

EARLY = datetime(2026, 11, 5, 14, tzinfo=timezone.utc)
MIDDLE = datetime(2026, 11, 6, 14, tzinfo=timezone.utc)
LATER = datetime(2026, 11, 7, 14, tzinfo=timezone.utc)
SAVED = datetime(2026, 11, 8, 9, tzinfo=timezone.utc)
BEHIND = {"brent": date(2026, 11, 2), "gasoline": date(2026, 11, 2), "diesel": date(2026, 11, 2)}
ACCOUNT = {"user_id": "u-1", "username": "owner-test"}
VIEWER = {"user_id": "u-1", "username": "owner-test", "role": "admin"}
TEST = "TEST VALUE, not the owner's view: "
FIRST_SEEN_BASIS = "the day this machine first saw the entry; not a verified publication date"
GAP = {"id": "cracks-apart", "kind": "not_held", "for": "basket",
       "text": "Not held: the gasoline and diesel cracks apart."}
ITEM = chain_fakes.INBOX_ITEM[len("inbox:"):]
PATH = f"/events/chains/{CHAIN}"
TOP = {"view_version", "provider_called", "viewer", "chain", "links", "exposures", "approval", "reading", "since",
       "bases", "history", "basis", "basis_id", "binding"}
COMMON = {"id", "kind", "step", "label", "rests_on", "assumes", "missing"}
KIND_FIELDS = {
    "event": {"ref", "title", "excerpt", "link", "feed_timestamp_raw", "version", "versions", "state", "pinned"},
    "computed": {"then", "now", "change"},
    "mechanism": {"role", "ref", "words", "current", "bears_on"},
    "exposure": {"of", "name", "claim", "sentence", "conditions", "lag", "current"},
    "stated": {"passage", "quote", "where", "problem"},
    "not_held": {"text", "for"},
}
SIDE = {"snapshot_id", "retrieved_on", "through", "text", "problem"}
BASIS = {"snapshot", "entry", "documents", "thesis", "watch", "saved_at"}
THIRD_TITLE = "Simulated: a third entry arrived"
SENTENCE = ("Simulated carriers that index surcharges to published fuel prices can pass much of a fuel cost on to "
            "shippers; simulated carriers on fixed rates absorb more of it.")


def clock() -> datetime:
    return SAVED


def third_entry_feeds() -> dict:
    answers = chain_fakes.world_feeds()
    answers[EIA_FEED] = [(200, eia_rss([
        eia_item(1, chain_fakes.WORLD_TITLE, chain_fakes.WORLD_LINK, description=chain_fakes.WORLD_EXCERPT),
        eia_item(2, chain_fakes.OTHER_TITLE, chain_fakes.OTHER_LINK, description=chain_fakes.OTHER_EXCERPT),
        eia_item(3, THIRD_TITLE, "https://www.eia.gov/todayinenergy/detail.php?id=90003",
                 pub="Fri, 06 Nov 2026  09:00:00 EST")]))]
    return answers


class World(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folders = chain_fakes.write_world(self.root)
        self.records = Path(self.folders.records)
        self.requests = 0

    def version(self, number: int = 1) -> dict:
        """The SYNTHETIC fuels chain with one more "not held" line, which names the first computed link."""
        version = fuels_version(number)
        version["links"].append(dict(GAP))
        return version

    def publish(self, versions: list[dict], chain_id: str = CHAIN) -> list[dict]:
        pinned = [version if version["pin"] is not None else {**version, "pin": chain_pin.pin(version, self.folders)}
                  for version in versions]
        chain_fakes.write_chain(self.root / "content", chain_id, pinned, ["2026-11-10"] * len(pinned))
        return pinned

    def restart_snapshots(self, **options) -> str:
        for path in Path(self.folders.snapshots).glob("*.json"):
            path.unlink()
        return fuels_fakes.write_snapshot(self.folders.snapshots, **options)

    def view(self, chain_id: str = CHAIN) -> dict:
        return chain_view.view(self.folders, chain_id, VIEWER)

    def link(self, shown: dict, ident: str) -> dict:
        return next(link for link in shown["links"] if link["id"] == ident)

    def request_id(self) -> str:
        self.requests += 1
        return f"{self.requests:032x}"

    def review(self, status: str = "approved", chain_id: str = CHAIN) -> dict:
        """A review saved as a page would save it: bound to what the view served, checked against current."""
        shown = self.view(chain_id)
        body = {"request_id": self.request_id(), "parent_review_id": shown["binding"]["parent_review_id"],
                "chain_sha256": shown["binding"]["chain_sha256"], "status": status,
                "notes": TEST + f"a review that says {status}"}
        return chain_records.save_review(self.records, chain_view.current(self.folders, chain_id),
                                         json.dumps(body).encode("utf-8"), ACCOUNT, clock)

    def read(self, line: str = "the freight parties look closest to me", chain_id: str = CHAIN) -> dict:
        """A reading saved with the binding and the basis id the view served."""
        shown = self.view(chain_id)
        body = {"request_id": self.request_id(), "parent_reading_id": shown["binding"]["parent_reading_id"],
                "chain_sha256": shown["binding"]["chain_sha256"], "approval_id": shown["binding"]["approval_id"],
                "basis_id": shown["basis_id"],
                "judgments": {item["id"]: {"short_term": "holds", "long_term": "not_sure"}
                              for item in shown["exposures"]},
                "line": TEST + line}
        return chain_records.save_reading(self.records, chain_view.current(self.folders, chain_id),
                                          json.dumps(body).encode("utf-8"), ACCOUNT, clock)

    def filled(self, ident: str, snapshot_id: str) -> str | None:
        text = next(link["text"] for link in self.version()["links"] if link["id"] == ident)
        return chain_figures.fill(text, fuels_view.figures_for(self.folders.fuels_content, self.folders.snapshots,
                                                               snapshot_id))["text"]

    def copper_chain(self) -> None:
        """One chain in the synthetic copper world, served on the copper page."""
        pinned = event_chain_evidence.pin(event_chain_fakes.world_chain(None), self.folders.copper)
        event_chain_fakes.write_chain(self.folders.copper.theses, event_chain_fakes.WORLD_CHAIN,
                                      [event_chain_fakes.world_chain(pinned)], ["2026-11-09"])


class LinkTests(World):
    def setUp(self):
        super().setUp()
        [self.published] = self.publish([self.version()])

    def test_every_link_has_rests_on_assumes_missing(self):
        shown = self.view()
        for link in shown["links"]:
            with self.subTest(link=link["id"]):
                self.assertEqual(set(link), COMMON | KIND_FIELDS[link["kind"]])
                self.assertEqual(set(link["rests_on"]), {"text", "state"})
                self.assertTrue(isinstance(link["rests_on"]["text"], str) and link["rests_on"]["text"])
                self.assertTrue(isinstance(link["rests_on"]["state"], str) and link["rests_on"]["state"])
                for part in ("assumes", "missing"):
                    self.assertTrue(link[part] and all(isinstance(line, str) and line for line in link[part]))
        self.assertEqual(self.link(shown, "basket")["missing"], [GAP["text"]])
        self.assertEqual(self.link(shown, "split")["missing"], [chain_served.NOTHING_NAMED])
        self.assertEqual(self.link(shown, "run-rates")["assumes"],
                         ["Changes when: Simulated: the refining condition reverses.",
                          "Assumes product stocks stay ample."])
        self.assertEqual(self.link(shown, "capacity")["assumes"], ["Assumes capacity is free to respond."])
        self.assertIn("An accounting split, not a cause.", self.link(shown, "basket")["assumes"])
        self.assertEqual(self.link(shown, "cargo-owners")["assumes"], [
            "Flips when: " + chain_fakes.FLIPS[0],
            "Lag, for the channel as a whole, not sourced: Simulated: weeks to quarters."])
        self.assertEqual(self.link(shown, "event")["rests_on"]["state"], "same")
        self.assertEqual({self.link(shown, ident)["rests_on"]["state"] for ident in ("basket", "split")}, {"filled"})
        self.assertEqual({self.link(shown, ident)["rests_on"]["state"]
                          for ident in ("run-rates", "capacity", "season", "cargo-owners", "fixed-carriers")}, {"same"})

    def test_a_changes_when_or_flips_when_line_is_shown_as_a_condition(self):
        """Spec 5.2: under Assumes, a driver's changes-when line and an exposure's chosen flips-when line are marked as
        conditions, never premises; the lag line and the assistant's own Assumes lines are as written, and the
        exposure's conditions field keeps the channel's own words."""
        shown = self.view()
        self.assertEqual(self.link(shown, "season")["assumes"],
                         ["Changes when: Simulated: the seasonality condition reverses."])
        fixed = self.link(shown, "fixed-carriers")
        self.assertEqual(fixed["assumes"], ["Flips when: " + chain_fakes.FLIPS[1],
                                            "Lag, for the channel as a whole, not sourced: Simulated: weeks to quarters."])
        self.assertEqual(fixed["conditions"], [chain_fakes.FLIPS[1]])
        own = [line for link in shown["links"] for line in link["assumes"] if line.startswith("Assumes ")]
        self.assertEqual(own, ["Assumes product stocks stay ample.", "Assumes capacity is free to respond."])

    def test_an_entry_out_of_its_feed_with_an_unreadable_archive_is_shown_from_the_pin(self):
        for path in Path(self.folders.inbox).glob("*.json"):
            path.unlink()
        inbox_archive.archive_path(self.folders.inbox, "eia-todayinenergy").write_bytes(b"not json")
        shown = self.view()
        event = self.link(shown, "event")
        unread = ("The entry is not in its feed now and this source's archive cannot be read; it is shown from the "
                  "chain's own pin")
        self.assertEqual((event["state"], event["rests_on"]["state"], event["title"], event["excerpt"]),
                         ("archive_unreadable", "archive_unreadable", chain_fakes.WORLD_TITLE, chain_fakes.WORLD_EXCERPT))
        self.assertTrue(event["rests_on"]["text"].endswith(unread + "."))
        self.assertEqual((shown["chain"]["state"], shown["chain"]["reasons"]), ("cannot_verify", [unread]))

    def test_links_keep_the_schema_order_and_step_numbers(self):
        shown = self.view()
        version = self.version()
        self.assertEqual([link["id"] for link in shown["links"]], [link["id"] for link in version["links"]])
        self.assertEqual([link["step"] for link in shown["links"]], list(range(1, len(version["links"]) + 1)))
        self.assertEqual([link["kind"] for link in shown["links"]],
                         ["event", "computed", "computed", "mechanism", "mechanism", "mechanism", "exposure",
                          "exposure", "not_held", "not_held"])
        mechanisms = [link for link in shown["links"] if link["kind"] == "mechanism"]
        self.assertEqual([link["role"] for link in mechanisms], ["main", "offsetting", "alternative"])
        self.assertEqual(mechanisms[0]["words"], version["links"][3]["line"])
        self.assertEqual(mechanisms[0]["current"], {"title": "Simulated: the refining driver",
                                                    "author": "Claude (AI-drafted)",
                                                    "review": {"state": "unreviewed", "reviewed_on": None}, "sources": []})
        self.assertEqual(mechanisms[1]["current"]["title"], "Simulated: refiners energy")
        self.assertEqual(mechanisms[2]["bears_on"], ["basket", "split"])
        event = shown["links"][0]
        self.assertEqual((event["ref"], event["title"], event["excerpt"], event["link"], event["version"],
                          event["versions"], event["pinned"]),
                         (chain_fakes.INBOX_ITEM, chain_fakes.WORLD_TITLE, chain_fakes.WORLD_EXCERPT,
                          chain_fakes.WORLD_LINK, 1, 1, None))

    def test_an_exposures_offsets_are_only_its_own(self):
        shown = self.view()
        self.assertEqual([(item["id"], item["main"], item["offsets"]) for item in shown["exposures"]],
                         [("cargo-owners", ["run-rates"], ["capacity"]), ("fixed-carriers", ["run-rates"], [])])
        for item in shown["exposures"]:
            self.assertEqual(set(item), {"id", "name", "claim", "sentence", "main", "offsets", "conditions",
                                         "missing"})

    def test_a_claim_is_served_in_its_sentence(self):
        shown = self.view()
        exposures = {item["id"]: item for item in shown["exposures"]}
        self.assertEqual((exposures["cargo-owners"]["claim"], exposures["cargo-owners"]["sentence"]),
                         (chain_fakes.CARGO_CLAIM, SENTENCE))
        self.assertEqual((exposures["fixed-carriers"]["claim"], exposures["fixed-carriers"]["sentence"]),
                         (chain_fakes.FIXED_CLAIM, SENTENCE))
        self.assertEqual(exposures["fixed-carriers"]["conditions"], [chain_fakes.FLIPS[1]])
        link = self.link(shown, "cargo-owners")
        self.assertEqual((link["of"], link["name"], link["claim"], link["sentence"], link["conditions"]),
                         ("sector", "Cargo owners paying fuel surcharges", chain_fakes.CARGO_CLAIM, SENTENCE,
                          [chain_fakes.FLIPS[0]]))
        self.assertEqual(link["lag"], {"text": "Simulated: weeks to quarters.", "sourced": False})

    def test_the_horizon_is_served(self):
        chain = self.view()["chain"]
        self.assertEqual(set(chain), {"id", "title", "domain", "version", "sha256", "published_on", "provenance",
                                      "state", "reasons", "horizon"})
        self.assertEqual(chain["horizon"], {"days": 90, "from": "2026-10-25", "from_basis": FIRST_SEEN_BASIS,
                                            "through": "2027-01-23"})

    def test_the_view_names_its_viewer(self):
        shown = self.view()
        self.assertEqual(set(shown), TOP)
        self.assertEqual((shown["view_version"], shown["provider_called"]), ("chain-view-0.1", False))
        self.assertEqual(shown["viewer"], {"user_id": "u-1", "username": "owner-test"})

    def test_the_basis_id_matches_current(self):
        shown = self.view()
        current = chain_view.current(self.folders, CHAIN)
        self.assertEqual((shown["basis"], shown["basis_id"]), (current["basis"], current["basis_id"]))
        self.assertEqual(shown["basis_id"], chain_basis.basis_id(shown["basis"]))
        self.assertEqual((current["id"], current["version"], current["sha256"]),
                         (CHAIN, 1, shown["chain"]["sha256"]))
        self.assertEqual(current["pin_sha256"], store.digest(self.published["pin"]))
        self.assertEqual((current["state"], current["approval_id"], current["horizon"], current["steps"]),
                         ("available", None, shown["chain"]["horizon"], len(shown["links"])))
        self.assertEqual(current["exposures"], ["cargo-owners", "fixed-carriers"])
        self.assertIn(chain_fakes.WORLD_EXCERPT, current["quotes"])
        for ident in ("basket", "split"):
            self.assertIn(self.link(shown, ident)["now"]["text"], current["allowed"])
        self.assertEqual(shown["binding"], {"chain_sha256": shown["chain"]["sha256"], "approval_id": None,
                                            "parent_review_id": None, "parent_reading_id": None})
        review = self.review()
        shown, current = self.view(), chain_view.current(self.folders, CHAIN)
        self.assertEqual((shown["basis_id"], current["approval_id"]), (current["basis_id"], review["review_id"]))
        self.assertEqual((shown["binding"]["approval_id"], shown["binding"]["parent_review_id"]),
                         (review["review_id"], review["review_id"]))

    def same_basis(self, chain_id: str = CHAIN) -> dict:
        """The view and the save check (current) state one basis and one id in this state."""
        shown, current = self.view(chain_id), chain_view.current(self.folders, chain_id)
        self.assertEqual((shown["basis"], shown["basis_id"]), (current["basis"], current["basis_id"]))
        self.assertEqual(shown["basis_id"], chain_basis.basis_id(shown["basis"]))
        return shown

    def test_the_basis_id_matches_current_with_an_unreadable_watched_archive(self):
        inbox_archive.archive_path(self.folders.inbox, "eia-todayinenergy").write_bytes(b"not json")
        shown = self.same_basis()
        self.assertEqual(shown["basis"]["watch"], [{"source": "eia-todayinenergy", "ids": None}])

    def test_the_basis_id_matches_current_with_unreadable_copper_records(self):
        self.publish([metals_version()], chain_id="pit-halt")
        for path in Path(self.folders.copper.theses).rglob("index.json"):
            path.write_bytes(b"not json")
        shown = self.same_basis("pit-halt")
        self.assertEqual({(item["acquisition_sha256"], item["state"]) for item in shown["basis"]["documents"]},
                         {(None, "unreadable")})

    def test_the_basis_id_matches_current_beside_a_masked_reading(self):
        self.restart_snapshots(behind=BEHIND, retrieved=EARLY)
        self.publish([self.version()])
        self.review()
        self.read()
        fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)
        for path in Path(self.folders.snapshots).glob("*.json"):
            if path.stem == self.view()["bases"]["approved"]["snapshot"]["id"]:
                path.unlink()  # The snapshot the reading saw is gone: its line is masked.
        shown = self.same_basis()
        self.assertTrue(shown["reading"]["masked"])

    def test_an_unknown_chain_is_404(self):
        for call in (lambda: chain_view.view(self.folders, "no-such-chain", VIEWER),
                     lambda: chain_view.current(self.folders, "no-such-chain")):
            with self.assertRaises(ChainRefused) as caught:
                call()
            self.assertEqual(caught.exception.status, 404)

    def test_a_withheld_figure_is_null_not_absent(self):
        pinned = self.published["pin"]["snapshot"]
        for path in Path(self.folders.snapshots).glob("*.json"):
            path.unlink()
        shown = self.view()
        self.assertEqual(shown["chain"]["state"], "cannot_verify")
        for ident in ("basket", "split"):
            link = self.link(shown, ident)
            self.assertEqual((set(link["then"]), set(link["now"])), (SIDE, SIDE))
            self.assertEqual(link["now"], {"snapshot_id": None, "retrieved_on": None, "through": None, "text": None,
                                           "problem": chain_figures.NOT_HELD})
            self.assertEqual(link["then"], {"snapshot_id": pinned["id"], "retrieved_on": pinned["retrieved_on"],
                                            "through": pinned["observation_end"], "text": None,
                                            "problem": chain_figures.NOT_HELD})
            self.assertIn("change", link)
            self.assertIsNone(link["change"])
            self.assertEqual(link["rests_on"]["state"], "withheld")
        approved = shown["bases"]["approved"]
        self.assertEqual(set(approved), BASIS | {"label", "computed"})
        self.assertEqual(approved["snapshot"], {"id": pinned["id"], "retrieved_on": pinned["retrieved_on"],
                                                "through": pinned["observation_end"]})
        self.assertEqual(approved["computed"], [{"id": "basket", "text": None, "problem": chain_figures.NOT_HELD},
                                                {"id": "split", "text": None, "problem": chain_figures.NOT_HELD}])
        self.assertIsNone(shown["bases"]["now"]["snapshot"])
        self.assertEqual(set(shown["bases"]["now"]), BASIS)


class BasesTests(World):
    def three_snapshots(self) -> tuple[str, str, str]:
        """Approved on A, a reading saved while B was shown, then C arrives (spec 5.5)."""
        a = self.restart_snapshots(behind=BEHIND, retrieved=EARLY)
        self.publish([self.version()])
        self.approval = self.review()
        b = fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=MIDDLE)
        self.reading = self.read()
        c = fuels_fakes.write_snapshot(self.folders.snapshots, variant="negative", retrieved=LATER)
        return a, b, c

    def test_then_is_the_readings_snapshot_and_now_the_latest(self):
        a, b, c = self.three_snapshots()
        shown = self.view()
        for ident in ("basket", "split"):
            link = self.link(shown, ident)
            self.assertEqual((link["then"]["snapshot_id"], link["now"]["snapshot_id"]), (b, c))
            self.assertEqual((link["then"]["text"], link["now"]["text"]),
                             (self.filled(ident, b), self.filled(ident, c)))
            self.assertIsNotNone(link["then"]["text"])
            self.assertEqual((link["change"]["earlier"]["snapshot_id"], link["change"]["later"]["snapshot_id"]),
                             (b, c))
        basket = self.link(shown, "basket")
        self.assertNotEqual(basket["then"]["text"], basket["now"]["text"])
        self.assertEqual(shown["since"]["against"], "reading")
        prices = shown["since"]["items"][0]
        self.assertEqual((prices["kind"], prices["change"]["earlier"]["snapshot_id"],
                          prices["change"]["later"]["snapshot_id"]), ("prices", b, c))
        bases = shown["bases"]
        self.assertEqual((bases["approved"]["snapshot"]["id"], bases["approved"]["label"]), (a, "approved"))
        self.assertEqual(bases["approved"]["saved_at"], self.approval["saved_at"])
        self.assertEqual(bases["approved"]["computed"][0], {"id": "basket", "text": self.filled("basket", a),
                                                            "problem": None})
        self.assertEqual((bases["reading"]["snapshot"]["id"], bases["reading"]["saved_at"]),
                         (b, self.reading["saved_at"]))
        self.assertEqual((bases["now"]["snapshot"]["id"], bases["now"]["saved_at"]), (c, None))
        self.assertEqual((set(bases["reading"]), set(bases["now"])), (BASIS, BASIS))
        self.assertEqual(bases["now"]["entry"], {"version": 1, "versions": 1})
        self.assertEqual(bases["now"]["watch"], [{"source": "eia-todayinenergy", "label": "EIA: Today in Energy",
                                                  "count": 2}])
        self.assertEqual((shown["chain"]["state"], shown["approval"]["state"]), ("newer_held", "approved"))
        self.assertTrue(shown["reading"]["current"])
        self.assertEqual(shown["reading"]["reading_id"], self.reading["reading_id"])

    def test_then_is_withheld_when_the_readings_snapshot_is_gone(self):
        _a, b, c = self.three_snapshots()
        (Path(self.folders.snapshots) / f"{b}.json").unlink()
        shown = self.view()
        for ident in ("basket", "split"):
            link = self.link(shown, ident)
            self.assertEqual(link["then"], {"snapshot_id": b, "retrieved_on": None, "through": None, "text": None,
                                            "problem": chain_figures.NOT_HELD})
            self.assertEqual(link["now"]["text"], self.filled(ident, c))
            self.assertIsNone(link["change"])
        self.assertEqual(shown["since"]["items"][0]["lines"],
                         [chain_basis.EARLIER_GONE.format(whose="your reading saw")])
        self.assertEqual(shown["bases"]["reading"]["snapshot"], {"id": b, "retrieved_on": None, "through": None})
        self.assertTrue(shown["reading"]["masked"])

    def test_a_reading_line_is_masked_while_what_it_saw_does_not_verify(self):
        self.publish([self.version()])
        self.review()
        crack = re.search(r"the crack is \$([0-9]+\.[0-9]+)", self.link(self.view(), "basket")["now"]["text"]).group(1)
        line = f"step 2 puts the crack at {crack} for me"
        self.read(line)
        reading = self.view()["reading"]
        self.assertEqual((reading["line"], reading["masked"], reading["mask_reason"]), (TEST + line, False, None))
        self.assertEqual(self.view()["history"]["readings"][0]["line"], TEST + line)
        fuels_fakes.write_snapshot(self.folders.snapshots, variant="negative", retrieved=LATER)
        pinned = self.view()["bases"]["approved"]["snapshot"]["id"]
        (Path(self.folders.snapshots) / f"{pinned}.json").unlink()  # The snapshot the reading saw is gone.
        reading = self.view()["reading"]
        self.assertEqual(reading["line"], TEST + "step 2 puts the crack at [figure withheld] for me")
        self.assertEqual((reading["masked"], reading["mask_reason"]), (True, chain_view.MASK_REASON))

    def test_through_is_one_date_wherever_the_pinned_snapshot_is_served(self):
        # BEHIND: Brent and the two products end a day before the other series, so the barrel's day is not the
        # snapshot's last observation.
        self.restart_snapshots(behind=BEHIND, retrieved=EARLY)
        [published] = self.publish([self.version()])
        end = published["pin"]["snapshot"]["observation_end"]
        self.assertEqual(end, "2026-11-02")

        def throughs() -> list:
            shown = self.view()
            return [shown["bases"]["approved"]["snapshot"]["through"],
                    shown["history"]["versions"][0]["basis"]["snapshot"]["through"],
                    self.link(shown, "basket")["then"]["through"]]

        self.assertEqual(throughs(), [end] * 3)
        self.assertEqual(self.link(self.view(), "basket")["now"]["through"], end)
        sources = self.folders.fuels_content / "sources.json"  # The terms a series was stored under change.
        record = json.loads(sources.read_bytes().decode("utf-8"))
        record["series"][0]["label"] = record["series"][0]["label"] + " (relabelled)"
        sources.write_bytes((json.dumps(record, indent=1) + "\n").encode("utf-8"))
        self.assertIsNone(self.link(self.view(), "basket")["now"]["text"])
        self.assertEqual(throughs(), [end] * 3)
        (Path(self.folders.snapshots) / f"{published['pin']['snapshot']['id']}.json").unlink()
        self.assertEqual(throughs(), [end] * 3)


class ApprovalTests(World):
    def test_the_approval_is_current_while_newer_data_is_held(self):
        self.restart_snapshots(behind=BEHIND, retrieved=EARLY)
        self.publish([self.version()])
        review = self.review()
        fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)
        shown = self.view()
        self.assertEqual(shown["chain"]["state"], "newer_held")
        self.assertEqual(shown["approval"], {"state": "approved", "review_id": review["review_id"],
                                             "saved_at": review["saved_at"], "notes": review["notes"],
                                             "account": ACCOUNT})
        self.assertEqual((shown["binding"]["approval_id"], shown["basis"]["approval_id"]),
                         (review["review_id"], review["review_id"]))
        self.assertEqual(shown["bases"]["approved"]["label"], "approved")
        self.assertEqual(chain_view.current(self.folders, CHAIN)["approval_id"], review["review_id"])

    def test_the_approval_is_not_current_after_evidence_changed(self):
        self.publish([self.version()])
        review = self.review()
        fill_inbox(self.folders.inbox, chain_fakes.world_feeds(excerpt=LATER_EXCERPT), Clock(LATER))
        shown = self.view()
        self.assertEqual(shown["chain"]["state"], "evidence_changed")
        self.assertEqual((shown["approval"]["state"], shown["approval"]["review_id"]),
                         ("approved_earlier_basis", review["review_id"]))
        self.assertEqual((shown["binding"]["approval_id"], shown["basis"]["approval_id"]), (None, None))
        self.assertEqual(shown["bases"]["approved"]["label"], "pinned")
        self.assertIsNone(chain_view.current(self.folders, CHAIN)["approval_id"])
        event = shown["links"][0]
        self.assertEqual((event["state"], event["rests_on"]["state"], event["version"], event["versions"],
                          event["excerpt"]), ("later", "later", 2, 2, LATER_EXCERPT))
        self.assertEqual(event["pinned"], {"title": chain_fakes.WORLD_TITLE, "excerpt": chain_fakes.WORLD_EXCERPT,
                                           "link": chain_fakes.WORLD_LINK})

    def test_a_review_of_an_earlier_version_leaves_the_chain_awaiting_review(self):
        [first] = self.publish([self.version()])
        review = self.review()
        self.publish([first, self.version(2)])
        shown = self.view()
        self.assertEqual(shown["chain"]["version"], 2)
        self.assertEqual(shown["approval"], {"state": "awaiting_review", "review_id": None, "saved_at": None,
                                             "notes": None, "account": None})
        self.assertEqual((shown["binding"]["approval_id"], shown["binding"]["parent_review_id"]),
                         (None, review["review_id"]))
        self.assertEqual([item["version"] for item in shown["history"]["versions"]], [1, 2])
        self.assertEqual([(item["review_id"], item["state"]) for item in shown["history"]["reviews"]],
                         [(review["review_id"], "approved_earlier_basis")])
        self.assertEqual(chain_view.summaries(self.folders)[0]["desk_lines"], ["chain awaiting your review"])

    def test_a_record_history_that_cannot_be_verified_leaves_the_view_rendering(self):
        self.publish([self.version()])
        self.review()
        (self.records / "reviews" / CHAIN / "000001.json").write_bytes(b"not json")
        shown = self.view()
        self.assertEqual((shown["history"]["state"], shown["history"]["reviews"], shown["history"]["readings"]),
                         ("invalid", [], []))
        self.assertTrue(isinstance(shown["history"]["problem"], str) and shown["history"]["problem"])
        self.assertEqual(shown["approval"], {"state": None, "review_id": None, "saved_at": None, "notes": None,
                                             "account": None})
        self.assertEqual(shown["binding"], {"chain_sha256": shown["chain"]["sha256"], "approval_id": None,
                                            "parent_review_id": None, "parent_reading_id": None})
        self.assertEqual(len(shown["links"]), len(self.version()["links"]))


class IndexTests(World):
    def test_the_index_groups_general_and_copper_chains(self):
        self.publish([self.version()])
        self.publish([metals_version()], chain_id="pit-halt")
        self.copper_chain()
        index = chain_view.index(self.folders)
        self.assertEqual(set(index), {"view_version", "groups", "refused", "general", "copper"})
        self.assertEqual(index["view_version"], "chains-index-0.1")
        self.assertEqual(index["general"], {"state": "ready", "problem": None})
        self.assertEqual([group["domain"] for group in index["groups"]], ["fuels", "metals"])
        self.assertEqual(index["groups"][0]["chains"], [{
            "id": CHAIN, "title": "Simulated: refinery runs and the crack", "event_title": chain_fakes.WORLD_TITLE,
            "state": "available", "approval": "awaiting_review", "reading": None, "recheck": 0, "path": PATH}])
        metals = index["groups"][1]["chains"][0]
        self.assertEqual((metals["id"], metals["event_title"], metals["path"]),
                         ("pit-halt", "Synthetic sales report", "/events/chains/pit-halt"))
        self.assertEqual(index["refused"], [])
        copper = event_chain_view.view(self.folders.copper)["chains"]
        self.assertEqual(index["copper"], {"state": "ready", "problem": None, "chains": [
            {"id": event_chain_fakes.WORLD_CHAIN, "title": copper[0]["title"], "state": copper[0]["state"],
             "path": "/theses/copper/events"}]})

    def test_the_index_survives_a_refused_chain(self):
        self.publish([self.version()])
        self.publish([{**self.version(), "id": "other-runs"}], chain_id="other-runs")
        path = self.root / "content" / "chains" / "other-runs" / "v1.json"
        edited = json.loads(path.read_bytes().decode("utf-8"))
        edited["title"] = "Simulated: a title edited by hand"
        path.write_bytes((json.dumps(edited, indent=1) + "\n").encode("utf-8"))
        # A register period the loader accepts as text and the horizon cannot count from (a hand edit).
        odd = {**metals_version(), "id": "odd-period"}
        odd = {**odd, "pin": chain_pin.pin(odd, self.folders)}
        odd["pin"]["event"]["when"] = "Sometime soon"
        chain_fakes.write_chain(self.root / "content", "odd-period", [odd], ["2026-11-10"])
        self.copper_chain()
        index = chain_view.index(self.folders)
        self.assertEqual([row["id"] for group in index["groups"] for row in group["chains"]], [CHAIN])
        self.assertEqual([item["id"] for item in index["refused"]], ["odd-period", "other-runs"])
        problems = {item["id"]: item["problem"] for item in index["refused"]}
        self.assertIn("event.when", problems["odd-period"])
        self.assertIn("chains/other-runs", problems["other-runs"])
        self.assertEqual(index["copper"]["state"], "ready")
        for ident in ("odd-period", "other-runs"):
            with self.subTest(ident), self.assertRaises(ChainRefused) as caught:
                self.view(ident)
            self.assertEqual((caught.exception.status, caught.exception.message), (500, problems[ident]))
        self.assertEqual(self.view()["chain"]["id"], CHAIN)
        self.assertEqual([chain["id"] for chain in chain_view.for_entry(self.folders, ITEM)["chains"]], [CHAIN])
        summaries = {item["id"]: item for item in chain_view.summaries(self.folders)}
        self.assertEqual(sorted(summaries), ["odd-period", "other-runs", CHAIN])
        self.assertEqual((summaries["other-runs"]["state"], summaries["other-runs"]["entry"],
                          summaries["other-runs"]["desk_lines"]),
                         ("cannot_verify", None, ["the chain cannot be verified now"]))
        self.assertEqual(summaries[CHAIN]["desk_lines"], ["chain awaiting your review"])

    def test_the_index_survives_unreadable_copper_chains(self):
        self.publish([self.version()])
        self.copper_chain()
        for path in Path(self.folders.copper.theses).rglob("index.json"):
            path.write_bytes(b"not json")
        index = chain_view.index(self.folders)
        self.assertEqual((index["copper"]["state"], index["copper"]["chains"]), ("unreadable", []))
        self.assertTrue(isinstance(index["copper"]["problem"], str) and index["copper"]["problem"])
        self.assertEqual([row["id"] for group in index["groups"] for row in group["chains"]], [CHAIN])

    def test_for_entry_lists_the_chains_starting_from_it(self):
        self.publish([self.version()])
        self.publish([metals_version()], chain_id="pit-halt")
        self.assertEqual(chain_view.for_entry(self.folders, ITEM), {
            "view_version": "entry-chains-0.1", "item_id": ITEM, "chains": [{
                "id": CHAIN, "title": "Simulated: refinery runs and the crack", "version": 1, "state": "available",
                "approval": "awaiting_review", "reading": None, "recheck": 0, "path": PATH}], "refused": [],
            "problem": None})
        other = inbox_archive.entry_id("eia-todayinenergy", chain_fakes.OTHER_LINK)
        self.assertEqual(chain_view.for_entry(self.folders, other),
                         {"view_version": "entry-chains-0.1", "item_id": other, "chains": [], "refused": [],
                          "problem": None})

    def edit_by_hand(self, chain_id: str) -> None:
        """A second fuels chain whose version file was edited by hand after it was published: it is refused alone."""
        self.publish([{**self.version(), "id": chain_id}], chain_id=chain_id)
        path = self.root / "content" / "chains" / chain_id / "v1.json"
        edited = json.loads(path.read_bytes().decode("utf-8"))
        edited["title"] = "Simulated: a title edited by hand"
        path.write_bytes((json.dumps(edited, indent=1) + "\n").encode("utf-8"))

    def test_for_entry_names_a_chain_it_could_not_read(self):
        """Whether a refused chain starts from the entry is not known, so every refused chain is named, never dropped."""
        self.publish([self.version()])
        self.edit_by_hand("other-runs")
        block = chain_view.for_entry(self.folders, ITEM)
        self.assertEqual(([chain["id"] for chain in block["chains"]], [item["id"] for item in block["refused"]],
                          block["problem"]), ([CHAIN], ["other-runs"], None))
        self.assertIn("chains/other-runs", block["refused"][0]["problem"])
        other = inbox_archive.entry_id("eia-todayinenergy", chain_fakes.OTHER_LINK)
        block = chain_view.for_entry(self.folders, other)
        self.assertEqual((block["chains"], [item["id"] for item in block["refused"]]), ([], ["other-runs"]))

    def test_unreadable_mechanism_content_leaves_the_copper_chains_listed(self):
        """Unreadable mechanism content refuses no chain: the general chain is listed as cannot be verified, beside the
        copper chains, and the event block lists it."""
        self.publish([self.version()])
        self.copper_chain()
        (self.folders.fuels_content / "drivers.json").write_bytes(b"not json")
        index = chain_view.index(self.folders)
        self.assertEqual(([(row["id"], row["state"]) for group in index["groups"] for row in group["chains"]],
                          index["refused"], index["general"]),
                         ([(CHAIN, "cannot_verify")], [], {"state": "ready", "problem": None}))
        self.assertEqual((index["copper"]["state"], [row["id"] for row in index["copper"]["chains"]]),
                         ("ready", [event_chain_fakes.WORLD_CHAIN]))
        block = chain_view.for_entry(self.folders, ITEM)
        self.assertEqual(([(chain["id"], chain["state"]) for chain in block["chains"]], block["refused"],
                          block["problem"]), ([(CHAIN, "cannot_verify")], [], None))


class SummaryTests(World):
    def test_summaries_carry_desk_lines(self):
        self.assertEqual(chain_view.DESK_LINES, {"awaiting_review": "chain awaiting your review",
                                                 "evidence_changed": "the chain's evidence changed",
                                                 "cannot_verify": "the chain cannot be verified now"})
        self.restart_snapshots(behind=BEHIND, retrieved=EARLY)
        self.publish([self.version()])
        self.assertEqual(chain_view.summaries(self.folders), [{
            "id": CHAIN, "title": "Simulated: refinery runs and the crack", "entry": ITEM, "path": PATH,
            "state": "available", "approval": "awaiting_review", "published_on": "2026-11-10", "reasons": [],
            "reasons_by_state": {"cannot_verify": [], "evidence_changed": [], "newer_held": []},
            "desk_lines": ["chain awaiting your review"], "recheck": 0}])
        self.review()
        self.read()
        [summary] = chain_view.summaries(self.folders)
        self.assertEqual((summary["approval"], summary["desk_lines"], summary["recheck"]), ("approved", [], 0))
        fuels_fakes.write_snapshot(self.folders.snapshots, behind=BEHIND, retrieved=MIDDLE)  # The same data again.
        [summary] = chain_view.summaries(self.folders)
        self.assertEqual((summary["desk_lines"], summary["recheck"]), ([], 0))
        fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)  # New dates.
        fill_inbox(self.folders.inbox, third_entry_feeds(), Clock(LATER))
        [summary] = chain_view.summaries(self.folders)
        self.assertEqual((summary["state"], summary["approval"]), ("newer_held", "approved"))
        self.assertEqual(summary["desk_lines"], ["new prices since your reading",
                                                 "1 new entry from EIA: Today in Energy since your reading"])
        self.assertEqual(summary["recheck"], 2)
        fill_inbox(self.folders.inbox, chain_fakes.world_feeds(excerpt=LATER_EXCERPT), Clock(LATER))
        [summary] = chain_view.summaries(self.folders)
        self.assertEqual((summary["state"], summary["approval"]), ("evidence_changed", "approved_earlier_basis"))
        self.assertEqual(summary["reasons_by_state"], {"cannot_verify": [], "evidence_changed": [
            "The entry has a later version (2 of 2) than the one this chain was pinned on"], "newer_held": [
            "New prices through 2026-11-03 since this version was pinned."]})
        self.assertEqual(summary["desk_lines"], ["the chain's evidence changed", "new prices since your reading",
                                                 "the entry changed since your reading",
                                                 "1 new entry from EIA: Today in Energy since your reading"])
        for path in Path(self.folders.snapshots).glob("*.json"):
            path.unlink()
        [summary] = chain_view.summaries(self.folders)
        self.assertEqual(summary["desk_lines"], ["the chain cannot be verified now", "the chain's evidence changed",
                                                 "the entry changed since your reading",
                                                 "1 new entry from EIA: Today in Energy since your reading"])

    def test_a_later_entry_before_any_reading_has_its_desk_line(self):
        self.publish([self.version()])
        fill_inbox(self.folders.inbox, chain_fakes.world_feeds(excerpt=LATER_EXCERPT), Clock(LATER))
        [summary] = chain_view.summaries(self.folders)
        self.assertEqual(summary["desk_lines"], ["chain awaiting your review", "the chain's evidence changed",
                                                 "the entry changed since the chain was pinned"])
        self.assertEqual(summary["recheck"], 1)


if __name__ == "__main__":
    unittest.main()
