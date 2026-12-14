"""The committed general chains against the committed fuels content, and the first real chain against spec section 9.1:
it starts from the EIA refinery-runs entry, its horizon counts from the day this machine first saw that entry, and oil
producers are a not-held line, never an exposure. Version 1 is event-chain-0.2 as published (kept byte for byte), so
it shows nothing its pin does not hold beside the cited words; version 2 is the same chain in event-chain-0.3, whose pin
holds each driver's "changes when" lines and each sector party's lag, its sourcing and the claim sentence. Reads only the committed content (and empty temporary folders); the
owner's data folders are not read here (the pin was made from them once, by the development command)."""
from pathlib import Path
import hashlib
import json
import shutil
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))
from second_order import chain_links, chain_pin, chain_schema, chain_served, chain_view, fuels_sources  # noqa: E402
from second_order.chain_refs import Refs  # noqa: E402
from second_order.event_chain_cli import METALS_DIR  # noqa: E402
from second_order.event_chain_text import overlap, rule_problem  # noqa: E402

CHAIN = "eia-refinery-runs"
V1_FILE_SHA256 = "c75575d932ddaf0198553c07a9136ee63cfa137ccb0b2aa39a271c81b8552a9b"
V1_INDEX_SHA256 = "d699b3e6eaa8b8978671c867c415d30e010a4d818a2dc6a5703e7e74ddf7ec1f"  # Of the version, as pinned.
EVENT = "inbox:eia-todayinenergy:11274263ec4ec7aa15ad"
TITLE = "U.S. refineries have been running at very high rates in 2026"
FOUR = ["refiners", "cargo-owners", "fixed-rate-carriers", "airlines"]
# Spec 9.1, word for word from the committed content: each party's claim and the channel it is cited from.
CLAIMS = {
    "refiners": ("transmission:refiners_energy",
                 "refiners gain when the crack widens and lose when crude rises faster than products"),
    "cargo-owners": ("transmission:shipping_logistics",
                     "Carriers that index fuel surcharges to published fuel prices can pass much of a fuel rise on to "
                     "shippers, so the cost tends to fall on cargo owners"),
    "fixed-rate-carriers": ("transmission:shipping_logistics",
                            "carriers on fixed rates, or facing spare ships and trucks, absorb more of it"),
    "airlines": ("transmission:aviation",
                 "Airline margins tend to narrow when jet fuel costs rise faster than fares can follow"),
}
# Spec 9.1, links 4 to 7: each mechanism's role, reference and cited line.
MECHANISMS = [
    ("main", "drivers:refining", "When utilization is high there is little room to raise output, so extra demand tends "
                                 "to show up in wider cracks rather than more product."),
    ("offsetting", "transmission:refiners_energy", "Sustained wide cracks can lift refinery runs and product supply; "
                                                   "narrow cracks can lead refiners to cut runs and weaker plants to "
                                                   "close."),
    ("alternative", "drivers:seasonality", "Distillate prices and the diesel part of the crack tend to find support in "
                                           "autumn and winter, when heating and harvest demand add to freight use."),
    ("alternative", "drivers:inventories", "Gasoline or distillate stocks that are low for the time of year tend to "
                                           "support product prices and widen the crack."),
]


def _load() -> tuple[dict, dict]:
    return chain_schema.load_chains(chain_schema.CHAINS_DIR)


def _first() -> dict:
    chains, refused = _load()
    if CHAIN not in chains:
        raise AssertionError(f"the chain {CHAIN} is not published: {refused.get(CHAIN, 'no folder')}")
    return chains[CHAIN]["versions"][0]


def _second() -> dict:
    return _load()[0][CHAIN]["versions"][1]


def _texts(value) -> list[str]:
    """Every text below value (dicts and lists walked)."""
    if isinstance(value, str):
        return [value]
    items = value.values() if isinstance(value, dict) else value if isinstance(value, list) else []
    return [text for item in items for text in _texts(item)]


def _shown(folder: Path) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        empty = Path(tmp)
        folders = chain_pin.ChainFolders(content=folder, fuels_content=fuels_sources.CONTENT_DIR, snapshots=empty,
                                         metals=METALS_DIR, inbox=empty, records=empty, copper=None)
        return chain_view.view(folders, CHAIN, {"user_id": "u-1", "username": "owner-test"})


def _now(ref: str) -> tuple[dict, str]:
    """The item as the committed content holds it now, and the Rests on sentence that names it as current, outside the
    approved basis."""
    refs = Refs(fuels_sources.CONTENT_DIR, METALS_DIR)
    state, title = refs.state(ref), refs.title(ref)
    review = state["review"]
    words = review["state"] + ("" if review["reviewed_on"] is None else f" on {review['reviewed_on']}")
    return ({"title": title, "author": state["author"], "review": review, "sources": refs.item(ref)["sources"]},
            f'Shown as the content holds it now, outside the approved basis: "{title}", {state["author"]}, {words}.')


def _only_v1(tmp: str) -> Path:
    """A chains folder holding just version 1 of the chain: the world as it was before version 2."""
    folder = Path(tmp) / CHAIN
    folder.mkdir()
    shutil.copy(chain_schema.CHAINS_DIR / CHAIN / "v1.json", folder / "v1.json")
    index = json.loads((chain_schema.CHAINS_DIR / CHAIN / "index.json").read_text(encoding="utf-8"))
    index["versions"] = index["versions"][:1]
    (folder / "index.json").write_text(json.dumps(index, indent=1) + "\n", encoding="utf-8", newline="\n")
    return Path(tmp)


class CommittedChainsTest(unittest.TestCase):
    def test_the_committed_chains_load(self):
        chains, refused = _load()
        self.assertEqual(refused, {})
        self.assertIn(CHAIN, chains)
        self.assertEqual([version["version"] for version in chains[CHAIN]["versions"]], [1, 2])
        refs = Refs(fuels_sources.CONTENT_DIR, METALS_DIR)  # Loading reads no content, so it is checked here.
        for chain in chains.values():
            for version in chain["versions"]:
                chain_links.check_content(version["links"], f"{chain['id']}/v{version['version']}.links", refs)

    def test_the_first_chain_starts_from_the_eia_entry(self):
        version = _first()
        event = version["pin"]["event"]
        self.assertEqual(version["links"][0]["ref"], EVENT)
        self.assertEqual(event["title"], TITLE)
        self.assertTrue(event["first_seen_at"].startswith("2026-10-25"), event["first_seen_at"])
        self.assertEqual((version["domain"], version["watch"]), ("fuels", ["eia-todayinenergy"]))

    def test_the_horizon_ends_on_2027_01_23(self):
        version = _first()
        self.assertEqual(version["horizon"], {"days": 90})
        horizon = chain_pin.horizon(version["pin"], version["horizon"]["days"])
        self.assertEqual((horizon["from"], horizon["through"]), ("2026-10-25", "2027-01-23"))

    def test_oil_producers_are_not_an_exposure(self):
        links = _first()["links"]
        exposures = [link for link in links if link["kind"] == "exposure"]
        self.assertEqual([link["id"] for link in exposures], FOUR)
        self.assertFalse(any("producer" in link["name"].lower() for link in exposures))
        refiners = Refs(fuels_sources.CONTENT_DIR, METALS_DIR).item("transmission:refiners_energy")
        about_producers = [line for line in refiners["flips_when"] if "roducer" in line]
        self.assertEqual(len(about_producers), 2)
        self.assertFalse(set(about_producers) & set(exposures[0]["conditions"]))
        producers = [link for link in links if link["kind"] == "not_held" and "oil producers" in link["text"]]
        self.assertEqual(len(producers), 1)

    def test_the_links_follow_spec_9_1(self):
        links = _first()["links"]
        self.assertEqual([link["kind"] for link in links[:13]],
                         ["event", "computed", "computed", *["mechanism"] * 4, *["exposure"] * 4, "not_held",
                          "not_held"])
        self.assertTrue(all(link["kind"] == "not_held" for link in links[13:]))
        self.assertEqual([link["for"] for link in links[13:]], [link["id"] for link in links[:11]])
        for link in links[3:11]:  # The assistant's own lines never repeat six words of the content they sit under.
            cited = [link["line"]] if link["kind"] == "mechanism" else [link["claim"]["text"], *link["conditions"]]
            for line in link["assumes"]:
                self.assertIsNone(overlap(line, cited), line)
        mechanisms = links[3:7]
        self.assertEqual([(link["role"], link["ref"], link["line"]) for link in mechanisms], MECHANISMS)
        for link in mechanisms[:2]:
            self.assertEqual(link["bears_on"], FOUR)
        for link in mechanisms[2:]:
            self.assertEqual(link["bears_on"], [links[1]["id"], links[2]["id"]])
        self.assertEqual({link["id"]: (link["claim"]["ref"], link["claim"]["text"]) for link in links[7:11]}, CLAIMS)
        self.assertNotIn("crack", links[2]["text"])  # The split by product names no crack.
        snapshot = _first()["pin"]["snapshot"]
        self.assertEqual((snapshot["retrieved_on"], snapshot["observation_end"]), ("2026-11-07", "2026-11-03"))

    def test_version_1_is_kept_as_published(self):
        folder = chain_schema.CHAINS_DIR / CHAIN
        self.assertEqual(hashlib.sha256((folder / "v1.json").read_bytes()).hexdigest(), V1_FILE_SHA256)
        entry = json.loads((folder / "index.json").read_text(encoding="utf-8"))["versions"][0]
        self.assertEqual((entry["version"], entry["sha256"]), (1, V1_INDEX_SHA256))
        first = _first()
        self.assertEqual((first["chain_version"], sorted(first["pin"])),
                         ("event-chain-0.2", ["cited", "copper", "event", "snapshot", "watch"]))

    def test_version_2_is_the_same_chain_with_its_conditions_pinned(self):
        first, second = _first(), _second()
        self.assertEqual((second["chain_version"], second["version"], second["previous_version"]),
                         ("event-chain-0.3", 2, 1))
        for key in ("id", "title", "domain", "horizon", "watch", "links", "provenance"):
            self.assertEqual(second[key], first[key], key)
        self.assertEqual({key: value for key, value in second["pin"].items() if key != "context"}, first["pin"])
        self.assertIsNone(second["change"]["answers_review"])
        self.assertIsNone(rule_problem(second["change"]["note"]))
        self.assertNotRegex(second["change"]["note"], r"\d")
        self.assertNotIn("\n", second["change"]["note"])
        # The note repeats no six words of any text the version pins or its links hold.
        texts = _texts([second["pin"], second["links"]])
        self.assertIsNone(overlap(second["change"]["note"], texts))
        sample = next(text for text in texts if len(text.split()) >= 6)  # The same check catches a repeated run.
        self.assertIsNotNone(overlap(f"Pins {sample}", texts))

    def test_version_2s_context_is_what_the_committed_content_gives(self):
        second = _second()
        refs = Refs(fuels_sources.CONTENT_DIR, METALS_DIR)
        expected = [chain_links.context_of(link, refs) for link in second["links"] if chain_links.pins_context(link)]
        self.assertEqual(len(expected), 7)
        self.assertEqual(second["pin"]["context"], expected)

    def test_the_latest_version_shows_its_pinned_conditions_and_lags(self):
        """event-chain-0.3 pins each driver's "changes when" lines and each sector party's lag, sourcing and claim
        sentence: the page shows them from the pin, and the history lists both versions."""
        shown = _shown(chain_schema.CHAINS_DIR)
        self.assertEqual([item["version"] for item in shown["history"]["versions"]], [1, 2])
        lines = {link["id"]: link["assumes"] for link in shown["links"]}
        drivers = [link for link in shown["links"] if link["kind"] == "mechanism" and link["ref"].startswith("drivers:")]
        sectors = [link for link in shown["links"] if link["kind"] == "exposure"]
        self.assertEqual((len(drivers), len(sectors)), (3, 4))
        for link in drivers:
            current, sentence = _now(link["ref"])
            text = link["rests_on"]["text"]
            self.assertTrue(any(line.startswith("Changes when: ") for line in lines[link["id"]]), link["id"])
            self.assertNotIn(chain_served.DRIVER_NOT_PINNED, text, link["id"])
            self.assertTrue(text.startswith(chain_served.DRIVER_RESTS + " ") and text.endswith(" " + sentence), text)
            self.assertEqual(link["current"], current, link["id"])
        for link in sectors:
            current, sentence = _now(CLAIMS[link["id"]][0])
            text = link["rests_on"]["text"]
            self.assertTrue(any(line.startswith("Lag, ") for line in lines[link["id"]]), link["id"])
            self.assertIsNotNone(link["lag"], link["id"])
            self.assertIn("its lag", text, link["id"])
            self.assertNotIn(chain_served.SECTOR_NOT_PINNED, text, link["id"])
            self.assertTrue(text.startswith(chain_served.SECTOR_RESTS + " ") and text.endswith(" " + sentence), text)
            self.assertEqual(link["current"], current, link["id"])
        self.assertTrue(all(item["sentence"] for item in shown["exposures"]))

    def test_version_1_alone_shows_nothing_beside_its_cited_words_that_its_pin_does_not_hold(self):
        """event-chain-0.2 pins no "changes when" line, lag or claim sentence: its page shows none of them, never the
        content's current ones, and each driver and sector party says so."""
        with tempfile.TemporaryDirectory() as tmp:
            shown = _shown(_only_v1(tmp))
        self.assertEqual([item["version"] for item in shown["history"]["versions"]], [1])
        lines = [line for link in shown["links"] for line in link["assumes"]]
        self.assertEqual([line for line in lines if line.startswith(("Changes when: ", "Lag, "))], [])
        drivers = [link for link in shown["links"] if link["kind"] == "mechanism" and link["ref"].startswith("drivers:")]
        sectors = [link for link in shown["links"] if link["kind"] == "exposure"]
        self.assertEqual((len(drivers), len(sectors)), (3, 4))
        for link in drivers:  # The not-pinned sentence after the cited one; the current item last.
            text, sentence = link["rests_on"]["text"], _now(link["ref"])[1]
            self.assertTrue(text.startswith(chain_served.DRIVER_RESTS + " "), text)
            self.assertTrue(text.endswith(f" {chain_served.DRIVER_NOT_PINNED} {sentence}"), text)
        for link in sectors:
            text, sentence = link["rests_on"]["text"], _now(CLAIMS[link["id"]][0])[1]
            self.assertEqual((link["sentence"], link["lag"]), (None, None), link["id"])
            self.assertTrue(text.startswith(chain_served.SECTOR_RESTS_UNPINNED + " "), text)
            self.assertTrue(text.endswith(f" {chain_served.SECTOR_NOT_PINNED} {sentence}"), text)
            self.assertNotIn("its lag", text, link["id"])  # It names nothing it does not pin.
        self.assertEqual([item["sentence"] for item in shown["exposures"]], [None] * 4)


if __name__ == "__main__":
    unittest.main()
