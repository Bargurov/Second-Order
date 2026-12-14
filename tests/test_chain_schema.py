"""General chain files (event-chain-0.3, and event-chain-0.2 as published): loading, the index, the pin shape (its
context included) and refusal that stays with one chain. The suite builds 0.3 versions; one test loads 0.2 versions with
their five-key pin."""
import copy
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
from second_order import chain_links, chain_schema  # noqa: E402
from second_order.event_chain_schema import ChainRefused  # noqa: E402
import chain_fakes  # noqa: E402
import event_chain_fakes  # noqa: E402

TITLE = "Simulated: a federal brief on refinery throughput"
EXCERPT = "Simulated excerpt: refinery runs rose across the region while product stocks stayed ample this week."
SHA = "a" * 64


def context(links: list[dict], refs) -> list[dict]:
    """What each link shows beside its cited words, as chain_pin pins it (event-chain-0.3)."""
    return [chain_links.context_of(link, refs) for link in links if chain_links.pins_context(link)]


def earlier(version: dict) -> dict:
    """The same version as event-chain-0.2 published it: its pin without "context"."""
    pin = {key: value for key, value in version["pin"].items() if key != "context"}
    return {**version, "chain_version": "event-chain-0.2", "pin": pin}


def fuels_version(refs, number=1) -> dict:
    links = chain_fakes.fuels_links()
    cited = [{"link": link["id"], "words": chain_links.cited_words(link, refs)} for link in links
             if chain_links.cited_words(link, refs)]
    return {
        "chain_version": "event-chain-0.3", "id": "refinery-runs", "version": number,
        "previous_version": number - 1 or None, "title": "Simulated: refinery runs and the crack",
        "domain": "fuels", "horizon": {"days": 30}, "watch": ["eia-todayinenergy"], "links": links,
        "pin": {
            "event": {"kind": "inbox", "item_id": chain_fakes.INBOX_ITEM[len("inbox:"):],
                      "source": "eia-todayinenergy", "content_sha256": SHA, "version": 1, "versions": 1,
                      "title": TITLE, "excerpt": EXCERPT, "link": "https://example.invalid/a",
                      "feed_timestamp_raw": "Mon, 09 Nov 2026 12:00:00 GMT", "first_seen_at": "2026-11-10T08:00:00+00:00"},
            "snapshot": {"id": "snap-1", "retrieved_on": "2026-11-12", "observation_end": "2026-11-10",
                         "engines": {"crack": "fuels-crack-0.1", "situation": "fuels-situation-0.1"}},
            "cited": cited, "copper": None,
            "watch": [{"source": "eia-todayinenergy", "ids": ["0123456789abcdef0123"]}],
            "context": context(links, refs)},
        "change": None if number == 1 else {"answers_review": None, "note": "Simulated note on the revision"},
        "provenance": {"prepared_by": "assistant", "ai_assisted": True, "research_use": "excluded"},
    }


def metals_version(refs) -> dict:
    links = chain_fakes.metals_links()
    passages = [{"ref": ref, "source": "sec-10k", "location": {"page": 3}, "quote": f"Simulated quote for {ref}"}
                for ref in (event_chain_fakes.SECOND, event_chain_fakes.THIRD)]
    return {
        "chain_version": "event-chain-0.3", "id": "pit-halt", "version": 1, "previous_version": None,
        "title": "Simulated: a pit halt", "domain": "metals", "horizon": {"days": 90}, "watch": [], "links": links,
        "pin": {"event": {"kind": "register", "passage": event_chain_fakes.EVENT, "event_kind": "Synthetic sales report",
                          "when": "2025"},
                "snapshot": None,
                "cited": [{"link": "restart", "words": chain_links.cited_words(links[3], refs)},
                          {"link": "stocks", "words": chain_links.cited_words(links[4], refs)}],
                "copper": {"passages": passages, "documents": [],
                           "thesis": {"id": "copper", "version": 1, "sha256": SHA}},
                "watch": [], "context": []},
        "change": None, "provenance": {"prepared_by": "assistant", "ai_assisted": True, "research_use": "excluded"},
    }


class ChainSchemaTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.refs = chain_fakes.refs_for(self.root)
        self.content = self.root / "content"
        self.folder = self.content / "chains"

    def write(self, versions, chain_id="refinery-runs", days=None):
        chain_fakes.write_chain(self.content, chain_id, versions, days or ["2026-11-12"] * len(versions))

    def load(self):
        return chain_schema.load_chains(self.folder)

    def refused_check(self, version, place):
        with self.assertRaises(ChainRefused) as caught:
            chain_schema.check_version(version, version["id"], version["version"], "v1")
        self.assertEqual(caught.exception.status, 500)
        self.assertIn(place, caught.exception.message)

    def test_a_published_chain_loads_with_its_versions(self):
        first = fuels_version(self.refs)
        second = fuels_version(self.refs, 2)
        self.write([first, second], days=["2026-11-12", "2026-11-14"])
        self.write([metals_version(self.refs)], "pit-halt")
        chains, refused = self.load()
        self.assertEqual(refused, {})
        self.assertEqual(sorted(chains), ["pit-halt", "refinery-runs"])
        loaded = chains["refinery-runs"]["versions"]
        self.assertEqual([v["version"] for v in loaded], [1, 2])
        self.assertEqual(loaded[1]["published_on"], "2026-11-14")
        self.assertEqual(len(loaded[0]["sha256"]), 64)
        self.assertEqual(loaded[0]["links"], first["links"])

    def test_event_chain_0_2_versions_load_with_their_five_key_pin(self):
        """Versions published before the context was pinned load as they were; a 0.2 pin that holds a context does
        not."""
        fuels, metals = earlier(fuels_version(self.refs)), earlier(metals_version(self.refs))
        self.write([fuels])
        self.write([metals], "pit-halt")
        chains, refused = self.load()
        self.assertEqual(refused, {})
        for chain_id in ("refinery-runs", "pit-halt"):
            loaded = chains[chain_id]["versions"][0]
            self.assertEqual((loaded["chain_version"], list(loaded["pin"])),
                             ("event-chain-0.2", ["event", "snapshot", "cited", "copper", "watch"]), chain_id)
        self.refused_check({**fuels, "pin": {**fuels["pin"], "context": []}}, "v1.pin")

    def test_a_version_file_that_differs_from_its_index_is_refused(self):
        self.write([fuels_version(self.refs)])
        path = self.folder / "refinery-runs" / "v1.json"
        path.write_text(path.read_text(encoding="utf-8").replace("Simulated: refinery", "Simulated: other"), "utf-8")
        chains, refused = self.load()
        self.assertEqual(chains, {})
        self.assertIn("does not match the SHA-256", refused["refinery-runs"])

    def test_an_edited_version_refuses_only_that_chain(self):
        self.write([fuels_version(self.refs)])
        self.write([metals_version(self.refs)], "pit-halt")
        path = self.folder / "pit-halt" / "v1.json"
        path.write_text(path.read_text(encoding="utf-8").replace("a pit halt", "a pit stop"), "utf-8")
        chains, refused = self.load()
        self.assertEqual(list(chains), ["refinery-runs"])
        self.assertEqual(list(refused), ["pit-halt"])
        self.assertIn("pit-halt/v1.json", refused["pit-halt"])

    def test_an_unreadable_mechanism_file_refuses_no_chain(self):
        """Loading reads the chain's own files and pin only; the content is compared later (chain_compare)."""
        self.write([fuels_version(self.refs)])
        self.write([metals_version(self.refs)], "pit-halt")
        (self.root / "fuels-content" / "drivers.json").write_bytes(b"not json")
        (self.root / "metals" / "mechanisms" / "index.json").write_bytes(b"not json")
        chains, refused = self.load()
        self.assertEqual((sorted(chains), refused), (["pit-halt", "refinery-runs"], {}))

    def test_a_published_version_without_a_pin_is_refused(self):
        version = fuels_version(self.refs)
        version["pin"] = None
        self.refused_check(version, "v1.pin")
        self.write([version])
        chains, refused = self.load()
        self.assertEqual(chains, {})
        self.assertIn("pin", refused["refinery-runs"])

    def test_a_pin_is_checked_field_by_field(self):
        for edit, place in (
                (lambda p: p["event"].pop("title"), "pin.event"),
                (lambda p: p["event"].update(source="fed-monetary"), "pin.event.source"),
                (lambda p: p.update(snapshot=None), "pin.snapshot"),
                (lambda p: p["cited"][0].update(link="nowhere"), "pin.cited[0].link"),
                (lambda p: p["cited"][0].update(words=["Simulated: other words"]), "pin.cited[0].words"),
                (lambda p: p["cited"][3]["words"].pop(), "pin.cited[3].words"),
                (lambda p: p["cited"].pop(0), "v1.links[3]"),
                (lambda p: p["cited"].append(dict(p["cited"][0])), "pin.cited[5].link"),
                (lambda p: p["watch"][0].update(ids=["b", "a"]), "pin.watch[0].ids"),
                (lambda p: p.update(copper={"passages": [], "documents": [], "thesis": {}}), "pin.copper")):
            version = fuels_version(self.refs)
            edit(version["pin"])
            with self.subTest(place=place):
                self.refused_check(version, place)

    def test_a_metals_mechanism_pins_one_text(self):
        for words, place in ((["Simulated: one text", "Simulated: another"], "pin.cited[0].words"),
                             (None, "v1.links[3]")):
            version = metals_version(self.refs)
            if words is None:
                version["pin"]["cited"].pop(0)
            else:
                version["pin"]["cited"][0]["words"] = words
            with self.subTest(place=place):
                self.refused_check(version, place)

    def test_the_event_label_may_not_repeat_six_words_of_the_pinned_excerpt(self):
        version = fuels_version(self.refs)
        version["links"][0]["label"] = "Refinery runs rose across the region"
        self.refused_check(version, "links[0].label")
        version["links"][0]["label"] = "The note on runs, which rose across"
        check = copy.deepcopy(version)
        chain_schema.check_version(check, "refinery-runs", 1, "v1")

    def test_a_stated_label_may_not_repeat_six_words_of_its_quote(self):
        version = metals_version(self.refs)
        quote = version["pin"]["copper"]["passages"][0]["quote"]
        version["links"][1]["label"] = " ".join(quote.split()[:6])
        self.refused_check(version, "links[1].label")

    def test_a_value_of_the_wrong_type_refuses_instead_of_raising(self):
        for edit, place in ((lambda v: v["pin"]["event"].update(source=[]), "pin.event.source"),
                            (lambda v: v.update(domain={}), "v1.domain")):
            version = fuels_version(self.refs)
            edit(version)
            with self.subTest(place=place):
                self.refused_check(version, place)
        version = fuels_version(self.refs)
        version["pin"]["event"]["source"] = []
        self.write([version])
        self.write([metals_version(self.refs)], "pit-halt")
        chains, refused = self.load()
        self.assertEqual(list(chains), ["pit-halt"])
        self.assertIn("pin.event.source", refused["refinery-runs"])

    def test_first_seen_at_is_a_timestamp_with_an_offset(self):
        for value in ("yesterday", "2026-11-10T08:00:00", "2026-11-10"):
            version = fuels_version(self.refs)
            version["pin"]["event"]["first_seen_at"] = value
            with self.subTest(value=value):
                self.refused_check(version, "pin.event.first_seen_at")

    def test_watch_names_known_sources_only(self):
        for watch in (["no-such-source"], ["eia-todayinenergy", "eia-todayinenergy"],
                      ["eia-todayinenergy", "fed-monetary", "bls-empsit", "bls-cpi"]):
            version = fuels_version(self.refs)
            version["watch"] = watch
            with self.subTest(watch=watch):
                self.refused_check(version, "v1.watch")

    def test_horizon_and_change_follow_their_rules(self):
        for days in (0, 3651, True, "30"):
            version = fuels_version(self.refs)
            version["horizon"] = {"days": days}
            with self.subTest(days=days):
                self.refused_check(version, "v1.horizon")
        version = fuels_version(self.refs, 2)
        version["change"] = None
        self.refused_check(version, "v1.change")
        version = fuels_version(self.refs)
        version["change"] = {"answers_review": None, "note": "Simulated note"}
        self.refused_check(version, "v1.change")

    def test_a_register_event_version_without_a_copper_pin_is_refused(self):
        version = metals_version(self.refs)
        version["links"] = [version["links"][0], {**version["links"][3], "bears_on": ["cargo-owners"]},
                            chain_fakes.fuels_links()[6]]
        version["pin"].update(copper=None, cited=version["pin"]["cited"][:1])
        self.refused_check(version, "thesis_element")
        self.write([version], "pit-halt")
        chains, refused = self.load()
        self.assertEqual((chains, list(refused)), ({}, ["pit-halt"]))

    def test_an_absent_folder_loads_nothing(self):
        self.assertEqual(chain_schema.load_chains(self.root / "none"), ({}, {}))


if __name__ == "__main__":
    unittest.main()
