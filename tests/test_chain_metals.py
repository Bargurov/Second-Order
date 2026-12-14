"""Spec test 13: the same loader, pin and view serve a second domain from content alone. A SYNTHETIC metals chain on the
synthetic copper world (chain_fakes.write_world): a register event, document-backed stated links whose quotes verify,
a thesis-element exposure and a company exposure, with horizons counted from the period the register states. A quote
that does not verify is withheld as null with its reason, and a reading's line is masked while what it saw does not
verify."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import chain_fakes  # noqa: E402
import event_chain_fakes  # noqa: E402
import thesis_fakes  # noqa: E402
from second_order import chain_compare, chain_copper, chain_pin, chain_served, chain_view  # noqa: E402
from second_order.event_chain_view import GONE, WITHHELD  # noqa: E402
from test_chain_pin import metals_version  # noqa: E402
from test_chain_view import TEST, World  # noqa: E402

VIEWER = {"user_id": "u-1", "username": "owner-test"}
PERIOD_BASIS = "the start of the period the register event states"


class MetalsFixtureTests(unittest.TestCase):
    def test_the_metals_fixture_is_served(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folders = chain_fakes.write_world(root)
            register = folders.copper.metals / "research.json"
            content = json.loads(register.read_bytes().decode("utf-8"))
            content["metals"]["copper"]["events"][0]["when"] = "September 2025"  # The world chain's event.
            register.write_bytes((json.dumps(content, indent=1) + "\n").encode("utf-8"))
            version = metals_version()
            pinned = {**version, "pin": chain_pin.pin(version, folders)}
            chain_fakes.write_chain(root / "content", "pit-halt", [pinned], ["2026-11-10"])
            shown = chain_view.view(folders, "pit-halt", VIEWER)
            element = chain_compare.held_now({**pinned, "sha256": None}, folders)["copper"]["target"]["element"]

        quotes = {item["ref"]: item["quote"] for item in pinned["pin"]["copper"]["passages"]}
        links = {link["id"]: link for link in shown["links"]}
        self.assertEqual((shown["chain"]["domain"], shown["chain"]["state"]), ("metals", "available"))
        self.assertEqual(shown["chain"]["horizon"], {"days": 90, "from": "2025-09-01", "from_basis": PERIOD_BASIS,
                                                     "through": "2025-11-30"})
        event = links["event"]
        self.assertEqual((event["kind"], event["ref"], event["title"], event["excerpt"], event["state"]),
                         ("event", event_chain_fakes.EVENT, "Synthetic sales report", quotes[event_chain_fakes.EVENT],
                          "same"))
        self.assertEqual((event["link"], event["feed_timestamp_raw"], event["version"], event["versions"],
                          event["pinned"]), (None, None, None, None, None))
        self.assertEqual(event["rests_on"]["state"], "verified")
        for ident, ref in (("halt", event_chain_fakes.SECOND), ("ramp", event_chain_fakes.THIRD)):
            with self.subTest(ident):
                link = links[ident]
                self.assertEqual((link["passage"], link["quote"], link["problem"], link["rests_on"]["state"]),
                                 (ref, quotes[ref], None, "verified"))
                self.assertTrue(isinstance(link["where"], str) and link["where"])
        self.assertEqual(links["ramp"]["missing"], ["No retained source states the reported output after the restart."])
        self.assertEqual(links["halt"]["missing"], [chain_served.NOTHING_NAMED])
        restart = links["restart"]
        self.assertEqual((restart["ref"], restart["words"], restart["current"], restart["rests_on"]["state"]),
                         ("metals:restart-takes-time", event_chain_fakes.MECHANISMS["restart-takes-time"], None, "same"))
        element_link = links["mine-supply"]
        self.assertEqual((element_link["of"], element_link["claim"], element_link["rests_on"]["state"]),
                         ("thesis_element", element["title"], element["state"]))
        self.assertEqual((links["company"]["of"], links["company"]["claim"], links["company"]["rests_on"]["state"]),
                         ("company", quotes[event_chain_fakes.SECOND], "verified"))
        self.assertEqual([(item["id"], item["main"], item["offsets"]) for item in shown["exposures"]],
                         [("mine-supply", ["restart"], ["stocks"]), ("company", ["restart"], [])])
        approved = shown["bases"]["approved"]
        self.assertEqual((approved["entry"], approved["snapshot"], approved["computed"], approved["watch"]),
                         (None, None, [], []))
        self.assertEqual(approved["thesis"], {"version": pinned["pin"]["copper"]["thesis"]["version"],
                                              "sha256": pinned["pin"]["copper"]["thesis"]["sha256"]})
        self.assertEqual([item["ref"] for item in approved["documents"]],
                         [item["ref"] for item in pinned["pin"]["copper"]["documents"]])
        self.assertEqual(shown["since"], {"against": "pin", "items": [], "counted": 0})


class MetalsWorld(World):
    def setUp(self):
        super().setUp()
        [self.published] = self.publish([metals_version()], chain_id="pit-halt")

    def links(self) -> dict:
        return {link["id"]: link for link in self.view("pit-halt")["links"]}

    def quote(self, ref: str) -> str:
        return next(item["quote"] for item in self.published["pin"]["copper"]["passages"] if item["ref"] == ref)

    def edit_facts(self, change) -> None:
        facts = self.folders.copper.research / "facts.json"
        value = json.loads(facts.read_bytes().decode("utf-8"))
        change(value["passages"])
        facts.write_bytes((json.dumps(value, indent=1) + "\n").encode("utf-8"))


class WithheldQuoteTests(MetalsWorld):
    def test_a_document_that_no_longer_matches_withholds_its_quote(self):
        document = next(item for item in self.published["pin"]["copper"]["documents"]
                        if item["ref"] == "fcx:10q-2026q3")
        path = self.folders.copper.company_sources / document["acquisition"]["folder"] / document["acquisition"]["name"]
        path.write_bytes(path.read_bytes() + b"changed")
        links = self.links()
        ramp = links["ramp"]
        self.assertEqual((ramp["quote"], ramp["problem"], ramp["rests_on"]["state"]),
                         (None, WITHHELD["changed"].format(name="fcx:10q-2026q3"), "changed"))
        self.assertIn(ramp["problem"], ramp["rests_on"]["text"])
        self.assertEqual((links["halt"]["quote"], links["halt"]["rests_on"]["state"]),
                         (self.quote(event_chain_fakes.SECOND), "verified"))

    def test_a_passage_not_found_where_cited_is_withheld(self):
        v1 = event_chain_fakes.world_thesis(self.folders.copper)
        v2 = thesis_fakes.thesis_v2(v1, self.folders.copper.thesis_sources)
        # The thesis now cites the sales passage with words its source does not hold.
        v2 = json.loads(json.dumps(v2).replace("Synthetic copper sales were 4,120",
                                               "Synthetic copper shipments were 4,120"))
        thesis_fakes.write_theses(self.folders.copper.theses, [v1, v2], [thesis_fakes.OPENED_ON, thesis_fakes.V2_ON],
                                  thesis_id="copper")
        event = self.links()["event"]
        self.assertEqual((event["excerpt"], event["rests_on"]["state"]), (None, "not_found"))
        self.assertIn(f"the passage {event_chain_fakes.EVENT} is not found where it is cited",
                      event["rests_on"]["text"])

    def test_a_changed_or_gone_record_is_withheld(self):
        second, third = (ref.split(":", 1)[1] for ref in (event_chain_fakes.SECOND, event_chain_fakes.THIRD))

        def change(passages: list) -> None:
            next(item for item in passages if item["id"] == second)["location"] += " (revised)"
            passages.remove(next(item for item in passages if item["id"] == third))

        self.edit_facts(change)
        links = self.links()
        halt, ramp = links["halt"], links["ramp"]
        self.assertEqual((halt["quote"], halt["rests_on"]["state"]), (None, "record_changed"))
        self.assertEqual(halt["problem"], f"{event_chain_fakes.SECOND}: its location differs from the pinned version")
        self.assertEqual((ramp["quote"], ramp["rests_on"]["state"], ramp["problem"]),
                         (None, "record_gone", GONE.format(ref=event_chain_fakes.THIRD)))
        self.assertIsNone(links["company"]["claim"])  # The company's claim is its passage, withheld with it.

    def test_unreadable_copper_records_withhold_every_quote(self):
        for path in Path(self.folders.copper.theses).rglob("index.json"):
            path.write_bytes(b"not json")
        shown = self.view("pit-halt")
        links = {link["id"]: link for link in shown["links"]}
        self.assertEqual(shown["chain"]["state"], "cannot_verify")
        for ident in ("halt", "ramp"):
            self.assertEqual((links[ident]["quote"], links[ident]["problem"], links[ident]["rests_on"]["state"]),
                             (None, chain_copper.COPPER_UNREADABLE, "unreadable"))
        self.assertEqual((links["event"]["excerpt"], links["event"]["state"]), (None, "unreadable"))
        self.assertEqual((links["mine-supply"]["claim"], links["mine-supply"]["rests_on"]["state"]),
                         (None, "unreadable"))

    def test_a_register_passage_missing_from_a_hand_edited_pin_is_served_as_not_pinned(self):
        edited = json.loads(json.dumps(self.published))
        edited["pin"]["copper"]["passages"] = [item for item in edited["pin"]["copper"]["passages"]
                                               if item["ref"] != event_chain_fakes.EVENT]
        chain_fakes.write_chain(self.root / "content", "pit-halt", [edited], ["2026-11-10"])
        event = self.links()["event"]
        self.assertEqual((event["excerpt"], event["rests_on"]["state"]), (None, "not_pinned"))
        self.assertIn(chain_served.NOT_PINNED.format(ref=event_chain_fakes.EVENT), event["rests_on"]["text"])


class MetalsReadingTests(MetalsWorld):
    def test_a_document_the_latest_version_no_longer_cites_masks_the_reading(self):
        self.review(chain_id="pit-halt")
        line = "the company names 80% for the block cave at step 3"
        self.read(line, chain_id="pit-halt")
        self.assertEqual(self.view("pit-halt")["reading"]["line"], TEST + line)
        second = {**metals_version(), "version": 2, "previous_version": 1,
                  "change": {"answers_review": None, "note": "Simulated note on the revision"},
                  "links": [link for link in chain_fakes.metals_links() if link["id"] not in ("ramp", "no-output")]}
        self.publish([self.published, second], chain_id="pit-halt")
        shown = self.view("pit-halt")
        self.assertNotIn("fcx:10q-2026q3", [item["ref"] for item in shown["basis"]["documents"]])
        self.assertEqual((shown["reading"]["masked"], shown["reading"]["line"]),
                         (True, TEST + "the company names [figure withheld] for the block cave at step 3"))


if __name__ == "__main__":
    unittest.main()
