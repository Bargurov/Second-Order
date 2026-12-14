"""Behavioural tests for the mechanism graph's registry, projection loader and source pins (SYNTHETIC inputs)."""
import copy
import json
import shutil
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import mechanism_graph_fakes as fakes  # noqa: E402
from mechanism_graph_fakes import CARDS, ITEM, TRANSMISSION  # noqa: E402

from second_order import mechanism_graph as mg  # noqa: E402
from second_order.mechanism_rules import record  # noqa: E402


def entity(id_, **over):
    base = {"id": id_, "type": "commodity", "name": f"SYNTHETIC {id_}", "scope": f"scope {id_}",
            "geography": ["World"], "sectors": [], "words": [f"word {id_}"]}
    base.update(over)
    return base


def checked(*entities):
    return mg.check_registry({"entities": list(entities)})


class RegistryTests(unittest.TestCase):
    def test_registry_refuses_one_identity_twice(self):
        with self.assertRaisesRegex(mg.GraphRefused, "one identity"):
            checked(entity("a", name="Same", scope="S"), entity("b", name="same", scope=" s "))

    def test_registry_entity_words_and_measure_shapes(self):
        good = {"geography": None, "population": ["x"], "period": None}
        self.assertIn("a", checked(entity("a", measure=good)))
        for bad in ({**good, "extra": 1}, {"geography": None, "population": ["x"]}):
            with self.assertRaisesRegex(mg.GraphRefused, "exactly the keys"):
                checked(entity("a", measure=bad))

    def test_two_entities_cannot_share_a_word(self):
        with self.assertRaisesRegex(mg.GraphRefused, "share the word 'natural  GAS'"):
            checked(entity("a", words=["Natural gas"]), entity("b", words=["natural  GAS"]))

    def test_a_measure_must_name_a_population(self):
        with self.assertRaisesRegex(mg.GraphRefused, "names no population"):
            checked(entity("a", measure={"geography": None, "population": [], "period": None}))

    def test_a_measure_s_geography_is_the_entity_s(self):
        with self.assertRaisesRegex(mg.GraphRefused, "not one of its geographies"):
            checked(entity("a", measure={"geography": "Qatar", "population": ["x"], "period": None}))

    def test_duplicate_ids_are_refused(self):
        with self.assertRaisesRegex(mg.GraphRefused, "duplicate id"):
            checked(entity("a"), entity("a", name="Other", words=["other"]))


class PinTests(unittest.TestCase):
    def setUp(self):
        self.repo = fakes.tmp_repo(self)
        self.projection = fakes.synthetic_projection(self.repo)

    def test_pinned_sources_load_with_their_versions(self):
        sources = mg.pin_sources(self.projection, self.repo)
        self.assertEqual(sources["fert"].kind, "link_card")
        self.assertEqual(sources["fert"].version, 1)
        self.assertEqual(sources["fert"].doc["id"], "hormuz-nitrogen-fertilizer")
        self.assertIsNone(sources["transmission"].sha256)
        self.assertEqual(list(sources["transmission"].item_pins), [ITEM])

    def test_a_changed_source_is_stale(self):
        path = self.repo / CARDS / "hormuz-nitrogen-fertilizer" / "v1.json"
        card = fakes.read_json(path)
        card["title"] = card["title"] + " (SYNTHETIC edit)"
        fakes.write_json(path, card)
        with self.assertRaisesRegex(mg.GraphRefused, "changed"):
            mg.pin_sources(self.projection, self.repo)

    def test_reindentation_is_not_a_change(self):
        path = self.repo / CARDS / "hormuz-nitrogen-fertilizer" / "v1.json"
        path.write_bytes(json.dumps(fakes.read_json(path), indent=8, ensure_ascii=True).encode("utf-8"))
        self.assertIn("fert", mg.pin_sources(self.projection, self.repo))

    def test_index_must_list_the_pinned_version(self):
        index_path = self.repo / CARDS / "index.json"
        index = fakes.read_json(index_path)
        for card in index["cards"]:
            card["versions"][0]["sha256"] = "0" * 64
        fakes.write_json(index_path, index)
        self.projection["sources"]["index"]["sha256"] = mg.canonical_sha(index)
        with self.assertRaisesRegex(mg.GraphRefused, "index does not list"):
            mg.pin_sources(self.projection, self.repo)

    def test_an_unversioned_file_is_pinned_per_item(self):
        path = self.repo / TRANSMISSION
        doc = fakes.read_json(path)
        doc["review"]["reviewed_on"] = "2026-12-01"
        fakes.write_json(path, doc)
        self.assertIn("transmission", mg.pin_sources(self.projection, self.repo))
        doc["items"][4]["effect_text"] += " SYNTHETIC edit"
        fakes.write_json(path, doc)
        with self.assertRaisesRegex(mg.GraphRefused, "/items/4 changed"):
            mg.pin_sources(self.projection, self.repo)

    def test_a_source_has_one_kind_of_pin(self):
        spec = self.projection["sources"]["transmission"]
        spec["sha256"] = "0" * 64
        with self.assertRaisesRegex(mg.GraphRefused, "exactly one of sha256 or item_pins"):
            mg.pin_sources(self.projection, self.repo)
        del spec["sha256"], spec["item_pins"]
        with self.assertRaisesRegex(mg.GraphRefused, "exactly one of sha256 or item_pins"):
            mg.pin_sources(self.projection, self.repo)

    def test_a_missing_source_is_refused_not_raised(self):
        (self.repo / TRANSMISSION).unlink()
        with self.assertRaisesRegex(mg.GraphRefused, "is missing"):
            mg.pin_sources(self.projection, self.repo)

    def test_a_newer_listed_version_is_a_notice_not_a_refusal(self):
        index_path = self.repo / CARDS / "index.json"
        index = fakes.read_json(index_path)
        card = next(c for c in index["cards"] if c["id"] == "hormuz-nitrogen-fertilizer")
        card["versions"].append({"version": 2, "file": "hormuz-nitrogen-fertilizer/v2.json", "sha256": "1" * 64})
        fakes.write_json(index_path, index)
        self.projection["sources"]["index"]["sha256"] = mg.canonical_sha(index)
        sources = mg.pin_sources(self.projection, self.repo)
        self.assertEqual(mg.notices(sources, self.repo),
                         [{"kind": "newer_version", "source": "fert", "pinned": 1, "latest": 2}])

    def test_no_notice_when_the_pin_is_the_latest(self):
        self.assertEqual(mg.notices(mg.pin_sources(self.projection, self.repo), self.repo), [])


class LoadProjectionTests(unittest.TestCase):
    def setUp(self):
        self.repo = fakes.tmp_repo(self)
        self.projection = fakes.synthetic_projection(self.repo)
        self.folder = self.repo / "content" / "mechanism-graph"  # the private folder, in a SYNTHETIC repo

    def write(self, projection=None):
        fakes.write_projection(self.folder, projection or self.projection)

    def refused(self, pattern):
        with self.assertRaisesRegex(mg.GraphRefused, pattern):
            mg.load_projection(self.folder, "synthetic-projection")

    def test_the_latest_version_loads(self):
        self.write()
        loaded = mg.load_projection(self.folder, "synthetic-projection")
        self.assertEqual(loaded["id"], "synthetic-projection")
        self.assertEqual(mg.load_projection(self.folder, "synthetic-projection", 1)["version"], 1)

    def test_an_unknown_version_is_refused(self):
        self.write()
        with self.assertRaisesRegex(mg.GraphRefused, "no version 3"):
            mg.load_projection(self.folder, "synthetic-projection", 3)

    def test_an_unknown_anchor_is_refused_not_raised(self):
        with self.assertRaisesRegex(mg.GraphRefused, "is missing"):
            mg.load_projection(self.folder, "no-such-anchor")

    def test_an_edited_version_file_is_refused(self):
        self.write()
        path = self.folder / "synthetic-projection" / "v1.json"
        doc = fakes.read_json(path)
        doc["title"] = "SYNTHETIC edited"
        fakes.write_json(path, doc)
        self.refused("changed")

    def test_unknown_projection_keys_are_refused(self):
        cases = [("top level", lambda p: p.update(analogues=[]), "analogues"),
                 ("top level context", lambda p: p.update(context="x"), "context"),
                 ("node", lambda p: p["nodes"][0].update(context="x"), "context"),
                 ("edge", lambda p: p["edges"].append({"id": "e", "from": "a", "to": "b", "analogues": []}),
                  "analogues"),
                 ("observation", lambda p: p["observations"].append({"node": "a", "context": "x"}), "context"),
                 ("source", lambda p: p["sources"]["fert"].update(context="x"), "context")]
        for name, mutate, key in cases:
            with self.subTest(name):
                projection = copy.deepcopy(self.projection)
                mutate(projection)
                self.write(projection)
                self.refused(f"unknown key '{key}'")

    def test_the_allowed_keys_load(self):
        self.projection["nodes"][0].update(object=None, lane="x", group="g", strand="s", over="b", collapsed=True)
        self.write()
        mg.load_projection(self.folder, "synthetic-projection")


class FailClosedTests(unittest.TestCase):
    """Malformed or disagreeing external JSON is a named refusal, never a KeyError or AttributeError."""

    def setUp(self):
        self.repo = fakes.tmp_repo(self)
        self.projection = fakes.synthetic_projection(self.repo)
        self.folder = self.repo / "content" / "mechanism-graph"  # the private folder, in a SYNTHETIC repo

    def refused(self, pattern, call, *args):
        with self.assertRaisesRegex(mg.GraphRefused, pattern):
            call(*args)

    def test_a_bad_registry_version_is_refused(self):
        path = self.repo / "entities.json"
        fakes.write_json(path, {"registry_version": "mechanism-entities-9", "entities": []})  # private format
        self.refused("registry_version must be", mg.load_registry, path)

    def test_a_malformed_registry_is_refused(self):
        self.refused("entities must be a list", mg.check_registry, {"entities": {"a": 1}})
        self.refused("an entity must be an object", mg.check_registry, {"entities": ["a"]})
        self.refused("words must be a list", mg.check_registry, {"entities": [entity("a", words="x")]})
        self.refused("measure must be an object", mg.check_registry, {"entities": [entity("a", measure=[1])]})

    def test_pointers_refuse_by_name(self):
        doc = {"items": [{"k": 1}], "s": "text"}
        self.assertEqual(mg.pointer_get(doc, "/items/0/k"), 1)
        for pointer, pattern in (("items", "must start with /"), ("/items/5", "no item 5"),
                                 ("/items/x", "no item x"), ("/nope", "no key 'nope'"),
                                 ("/s/0", "cannot step into str")):
            with self.subTest(pointer):
                self.refused(pattern, mg.pointer_get, doc, pointer)

    def test_an_entity_pinned_but_not_in_the_registry_is_refused(self):
        self.projection["entity_pins"] = {"stage:synthetic-gone": "0" * 64}
        self.projection["nodes"] = []
        self.refused("stage:synthetic-gone is pinned but not in the registry",
                     mg.check_entity_pins, self.projection, {})

    def test_an_index_source_must_be_listed_before_its_card(self):
        sources = self.projection["sources"]
        self.projection["sources"] = {k: sources[k] for k in ("fert", "index", "transmission")}
        self.refused("must be listed before it", mg.pin_sources, self.projection, self.repo)

    def test_a_projection_must_agree_with_its_index_entry(self):
        for key, value, pattern in (("projection_version", "mechanism-projection-9", "projection_version must be"),  # private format
                                    ("id", "SYNTHETIC-other", "id and version must match"),
                                    ("version", 7, "id and version must match")):
            with self.subTest(key):
                projection = copy.deepcopy(self.projection)
                projection[key] = value
                fakes.write_projection(self.folder, projection)
                index_path = self.folder / "synthetic-projection" / "index.json"
                index = fakes.read_json(index_path)
                index["versions"][0]["version"] = 1
                fakes.write_json(index_path, index)
                self.refused(pattern, mg.load_projection, self.folder, "synthetic-projection")

    def test_a_malformed_projection_index_is_refused(self):
        fakes.write_projection(self.folder, self.projection)
        index_path = self.folder / "synthetic-projection" / "index.json"
        good = fakes.read_json(index_path)
        for name, mutate, pattern in (
                ("no version number", lambda i: i["versions"][0].pop("version"), "version must be an integer"),
                ("no file", lambda i: i["versions"][0].pop("file"), "file must be a string"),
                ("no sha", lambda i: i["versions"][0].pop("sha256"), "sha256 must be a string"),
                ("entry not an object", lambda i: i.update(versions=["v1"]), "entry must be an object"),
                ("versions not a list", lambda i: i.update(versions={}), "versions|no version")):
            with self.subTest(name):
                index = copy.deepcopy(good)
                mutate(index)
                fakes.write_json(index_path, index)
                self.refused(pattern, mg.load_projection, self.folder, "synthetic-projection")
        index_path.write_bytes(b"[]")
        self.refused("its index must be", mg.load_projection, self.folder, "synthetic-projection")

    def test_non_object_projection_parts_are_refused(self):
        for name, mutate, pattern in (
                ("nodes", lambda p: p.update(nodes={}), "nodes must be a list"),
                ("node", lambda p: p.update(nodes=["a"]), "node must be an object"),
                ("edge", lambda p: p.update(edges=[3]), "edge must be an object"),
                ("observation", lambda p: p.update(observations=[None]), "observation must be an object"),
                ("sources", lambda p: p.update(sources=[]), "sources must be an object"),
                ("source", lambda p: p["sources"].update(fert=[]), "source fert must be an object"),
                ("entity_pins", lambda p: p.update(entity_pins=[]), "entity_pins must be an object")):
            with self.subTest(name):
                projection = copy.deepcopy(self.projection)
                mutate(projection)
                self.refused(pattern, mg.check_projection_keys, projection)

    def test_malformed_source_data_is_refused(self):
        spec = self.projection["sources"]["transmission"]
        spec["item_pins"] = ["/items/4"]
        self.refused("item_pins must be an object", mg.pin_sources, self.projection, self.repo)
        spec["item_pins"] = {ITEM: 5}
        self.refused("the pin for /items/4 must be a string", mg.pin_sources, self.projection, self.repo)
        index_path = self.repo / CARDS / "index.json"
        index = fakes.read_json(index_path)
        index["cards"][0]["versions"] = [{"sha256": "0" * 64}]
        fakes.write_json(index_path, index)
        self.projection["sources"]["index"]["sha256"] = mg.canonical_sha(index)
        self.projection["sources"]["transmission"] = fakes.synthetic_projection(self.repo)["sources"]["transmission"]
        self.refused("version must be an integer", mg.pin_sources, self.projection, self.repo)


class SourceKindTests(unittest.TestCase):
    """Final review C1 and M4: a source's kind fixes where it is read from, so no JSON file can pass as a link card."""

    def setUp(self):
        self.repo = fakes.tmp_repo(self)
        self.projection = fakes.synthetic_projection(self.repo)
        self.fert = f"{CARDS}/hormuz-nitrogen-fertilizer/v1.json"

    def refused(self, pattern, projection=None):
        with self.assertRaisesRegex(mg.GraphRefused, pattern):
            mg.pin_sources(projection or self.projection, self.repo)

    def copy_to(self, source: str, target: str) -> dict:
        doc = fakes.read_json(self.repo / source)
        fakes.write_json(self.repo / target, doc)
        return doc

    def test_a_synthetic_card_outside_its_index_is_refused(self):
        """The reviewer's repro: a SYNTHETIC copy of the fertilizer card, its step 3 rewritten to a regional claim,
        saved in the projection's own folder and pinned as a link card."""
        doc = fakes.card()
        doc["path"][3]["step"] = "All fertilizer shipped by sea from the Persian Gulf region passes through the Strait."
        fake = "content/mechanism-graph/unctad-hormuz-2026-03-10/SYNTHETIC-card.json"  # private folder
        fakes.write_json(self.repo / fake, doc)
        sources = self.projection["sources"]
        sources["fake"] = {"kind": "link_card", "path": fake, "sha256": mg.canonical_sha(doc)}
        self.refused("source fake: a link card names its report's index")
        sources["fake"]["index"] = "index"
        self.refused("source fake: the index does not list version 1 with this SHA-256")

    def test_a_path_climbing_out_of_the_repo_is_refused(self):
        outside = "../" + self.repo.name + "-SYNTHETIC-outside.json"
        bad = ["../x.json", outside, "content/../content/fuels/transmission.json", "/content/fuels/transmission.json",
               "C:/x.json", "content\\fuels\\transmission.json", "content//fuels/transmission.json",
               "./content/fuels/transmission.json", ""]
        for path in bad:
            for key in ("path", "index_path"):
                with self.subTest(path=path, key=key):
                    projection = copy.deepcopy(self.projection)
                    projection["sources"]["chain"] = {"kind": "general_chain", "sha256": "0" * 64,
                                                      "path": "content/fuels/transmission.json", key: path}
                    self.refused(f"source chain: {key} .* must be a repo-relative POSIX path", projection)

    def test_a_link_card_index_is_read_from_its_anchor_s_folder(self):
        moved = "content/mechanism-graph/unctad-hormuz-2026-03-10/index.json"  # the private folder
        self.copy_to(f"{CARDS}/index.json", moved)
        self.projection["sources"]["index"]["path"] = moved
        self.refused(f"source index: a link-card index is read from {CARDS}/index.json, not {moved}")

    def test_a_card_is_read_from_the_file_its_index_lists(self):
        copied = f"{CARDS}/SYNTHETIC-copy/v1.json"
        self.copy_to(self.fert, copied)  # the same bytes, so the same SHA-256, at a path the index does not list
        self.projection["sources"]["fert"]["path"] = copied
        self.refused(f"source fert: its index lists this card at {self.fert}, not {copied}")

    def test_a_card_s_index_is_a_link_card_index_listed_before_it(self):
        sources = self.projection["sources"]
        sources["fert2"] = dict(sources["fert"], index="transmission")
        self.refused("source fert2: its index transmission is a fuels_transmission, not a link-card index")
        sources["fert2"]["index"] = "fert"
        self.refused("source fert2: its index fert is a link_card, not a link-card index")

    def test_only_a_link_card_names_an_index_and_link_card_kinds_are_pinned_whole(self):
        projection = copy.deepcopy(self.projection)
        projection["sources"]["transmission"]["index"] = "index"
        self.refused("source transmission: only a link card names an index", projection)
        projection = copy.deepcopy(self.projection)
        fert = projection["sources"]["fert"]
        fert["item_pins"] = {"/path/0": mg.canonical_sha(fakes.card()["path"][0])}
        del fert["sha256"]
        self.refused("source fert: a link_card is pinned whole", projection)

    def test_the_transmission_file_is_read_from_its_own_path(self):
        moved = "content/mechanism-graph/SYNTHETIC/transmission.json"  # the private folder
        self.copy_to(TRANSMISSION, moved)
        self.projection["sources"]["transmission"]["path"] = moved
        self.refused(f"source transmission: a fuels_transmission is read from {TRANSMISSION}, not {moved}")

    def test_a_link_card_s_route_is_derived_from_its_report(self):
        sources = mg.pin_sources(self.projection, self.repo)
        self.assertEqual({sources[ref].route for ref in ("index", "fert")}, {"/link-cards/unctad-hormuz-2026-03-10"})
        self.projection["sources"]["fert"]["route"] = "/link-cards/unctad-hormuz-2026-03-10"
        mg.pin_sources(self.projection, self.repo)
        for ref in ("fert", "index"):
            with self.subTest(ref):
                projection = copy.deepcopy(self.projection)
                projection["sources"][ref]["route"] = "/link-cards/SYNTHETIC-other-report"
                self.refused(f"source {ref}: route '/link-cards/SYNTHETIC-other-report' is not "
                             "'/link-cards/unctad-hormuz-2026-03-10'", projection)


class MalformedSourceSpecs(unittest.TestCase):
    """Final review I5: every field of a source spec is shape-checked, so malformed data is a named refusal."""

    BAD = [None, 0, 1.5, True, [], {}, ["x"], {"a": 1}]

    def setUp(self):
        self.repo = fakes.tmp_repo(self)
        self.projection = fakes.synthetic_projection(self.repo)

    def outcome(self, projection) -> str:
        try:
            mg.pin_sources(projection, self.repo)
        except mg.GraphRefused:
            return "refused"
        except Exception as error:  # noqa: BLE001 - the test reports any other exception as the failure
            return f"{type(error).__name__}: {error}"
        return "accepted"

    def test_malformed_fields_are_refused_by_name(self):
        for ref in ("index", "fert", "transmission"):
            for key in ("kind", "path", "sha256", "index", "index_path", "route", "item_pins"):
                for value in self.BAD + ["", "SYNTHETIC", "/", ".."]:
                    projection = copy.deepcopy(self.projection)
                    spec = projection["sources"][ref]
                    spec[key] = value
                    if key == "sha256":
                        spec.pop("item_pins", None)
                    if key == "item_pins":
                        spec.pop("sha256", None)
                    with self.subTest(ref=ref, key=key, value=value):
                        result = self.outcome(projection)
                        self.assertIn(result, ("refused", "accepted"))
                        if not isinstance(value, str) and key != "item_pins":
                            self.assertEqual(result, "refused")

    def test_malformed_item_pins_are_refused_by_name(self):
        for pins in ({5: "0" * 64}, {"items/4": "0" * 64}, {"": "0" * 64}, {ITEM: None}, {ITEM: ["x"]}):
            projection = copy.deepcopy(self.projection)
            projection["sources"]["transmission"]["item_pins"] = pins
            with self.subTest(pins=pins):
                self.assertEqual(self.outcome(projection), "refused")

    def test_a_card_and_an_index_entry_without_ids_do_not_match(self):
        index_path = self.repo / CARDS / "index.json"
        index = fakes.read_json(index_path)
        for entry in index["cards"]:
            del entry["id"]
        fakes.write_json(index_path, index)
        card_path = self.repo / CARDS / "hormuz-nitrogen-fertilizer" / "v1.json"
        doc = fakes.read_json(card_path)
        del doc["id"]
        fakes.write_json(card_path, doc)
        self.projection["sources"]["index"]["sha256"] = mg.canonical_sha(index)
        self.projection["sources"]["fert"]["sha256"] = mg.canonical_sha(doc)
        with self.assertRaisesRegex(mg.GraphRefused, "source fert: the card's id must be a string"):
            mg.pin_sources(self.projection, self.repo)
        doc["id"] = "hormuz-nitrogen-fertilizer"
        fakes.write_json(card_path, doc)
        self.projection["sources"]["fert"]["sha256"] = mg.canonical_sha(doc)
        with self.assertRaisesRegex(mg.GraphRefused, "source index: a card entry's id must be a string"):
            mg.pin_sources(self.projection, self.repo)


GENERAL = "content/chains/eia-refinery-runs"  # a real general chain folder (index.json, v1.json, v2.json)
COPPER = "content/theses/copper/event-chains/us-ore-grades"  # a real copper chain folder (never Bagdad's)


def chain_spec(repo: Path, folder: str, kind: str, version: int = 1) -> dict:
    """A source spec pinning a SYNTHETIC copy of a real chain folder (copied into the temporary repo) whole, with its
    sibling index.json as index_path."""
    shutil.copytree(fakes.ROOT / folder, repo / folder, dirs_exist_ok=True)
    path = f"{folder}/v{version}.json"
    return {"kind": kind, "path": path, "index_path": f"{folder}/index.json",
            "sha256": mg.canonical_sha(fakes.read_json(repo / path))}


class IndexPathTests(unittest.TestCase):
    """A versioned chain read with its sibling index.json (the two chain kinds stage 3 reads), on SYNTHETIC copies of
    real chain folders in a temporary repo. Chain kinds have no read rule yet, so pinning one draws nothing."""

    def setUp(self):
        self.repo = fakes.tmp_repo(self)
        self.index = self.repo / GENERAL / "index.json"
        self.projection = {"sources": {"chain": chain_spec(self.repo, GENERAL, "general_chain")}}

    def refused(self, pattern):
        with self.assertRaisesRegex(mg.GraphRefused, pattern):
            mg.pin_sources(self.projection, self.repo)

    def test_the_sibling_index_supplies_version_and_date(self):  # Task 4a negative control, both chain kinds
        source = mg.pin_sources(self.projection, self.repo)["chain"]
        self.assertEqual((source.kind, source.path, source.version, source.published_on),
                         ("general_chain", f"{GENERAL}/v1.json", 1, "2026-11-16"))
        copper = {"sources": {"copper": chain_spec(self.repo, COPPER, "copper_chain")}}
        source = mg.pin_sources(copper, self.repo)["copper"]
        self.assertEqual((source.kind, source.version, source.published_on), ("copper_chain", 1, "2026-11-09"))
        with self.assertRaisesRegex(mg.GraphRefused, "general_chain: no rule reads /links/0"):
            record(mg.pin_sources(self.projection, self.repo), "chain", "/links/0")

    def test_an_index_that_does_not_list_the_sha_refuses(self):
        index = fakes.read_json(self.index)
        for entry in index["versions"]:
            entry["sha256"] = "0" * 64
        fakes.write_json(self.index, index)
        self.refused("does not list this SHA-256")

    def test_the_index_lists_the_pinned_file(self):
        index = fakes.read_json(self.index)
        index["versions"][0]["file"] = "v2.json"  # SYNTHETIC: v1's SHA-256 listed at another file
        fakes.write_json(self.index, index)
        self.refused(f"source chain: {GENERAL}/index.json lists this SHA-256 at v2.json, not v1.json")

    def test_an_index_path_needs_a_whole_file_pin(self):
        spec = self.projection["sources"]["chain"]
        del spec["sha256"]
        spec["item_pins"] = {"/id": mg.canonical_sha("eia-refinery-runs")}
        self.refused("needs a whole-file sha256")

    def test_a_malformed_index_is_refused(self):
        self.index.write_bytes(b"[]")
        self.refused("must be an object")
        fakes.write_json(self.index, {"versions": [{"version": 1, "file": "v1.json", "published_on": 20261116,
                                                    "sha256": self.projection["sources"]["chain"]["sha256"]}]})
        self.refused("published_on must be a string")

    def test_a_newer_version_in_the_sibling_index_is_a_notice(self):
        sources = mg.pin_sources(self.projection, self.repo)  # the real index lists v1 and v2
        self.assertEqual(mg.notices(sources, self.repo),
                         [{"kind": "newer_version", "source": "chain", "pinned": 1, "latest": 2}])


class SourceKindTable(unittest.TestCase):
    """Task 4a (owner, on a1be753c): source kinds are a closed list in code, and no projection supplies an index that
    changes a source's displayed version or publication date."""

    def setUp(self):
        self.repo = fakes.tmp_repo(self)
        self.projection = fakes.synthetic_projection(self.repo)

    def refused(self, pattern, projection=None):
        with self.assertRaisesRegex(mg.GraphRefused, pattern):
            mg.pin_sources(projection or self.projection, self.repo)

    def crafted(self, doc, folder: str = "content/mechanism-graph/synthetic-projection") -> str:  # private
        """A SYNTHETIC index beside the projection that lists doc's SHA-256 as v7, published 2020-01-01."""
        path = f"{folder}/index.json"
        fakes.write_json(self.repo / path, {"versions": [{"version": 7, "file": "v1.json", "published_on": "2020-01-01",
                                                          "sha256": mg.canonical_sha(doc)}]})
        return path

    def test_index_path_is_refused_on_cards_indexes_and_the_transmission_file(self):
        for ref, kind in (("index", "link_card_index"), ("fert", "link_card"), ("transmission", "fuels_transmission")):
            projection = copy.deepcopy(self.projection)
            spec = projection["sources"][ref]
            doc = fakes.read_json(self.repo / spec["path"])
            spec.pop("item_pins", None)
            spec["sha256"] = mg.canonical_sha(doc)  # pinned whole, so only the index_path is at fault
            spec["index_path"] = self.crafted(doc)
            with self.subTest(kind=kind):
                self.refused(f"source {ref}: a {kind} takes no index_path; its version and published_on are never "
                             "a projection's to supply", projection)

    def test_the_reviewer_s_crafted_index_cannot_redate_a_card(self):
        """The reviewer's probe: fert pinned with a crafted index_path was shown as v7, published 2020-01-01."""
        fert = self.projection["sources"]["fert"]
        fert["index_path"] = self.crafted(fakes.read_json(self.repo / fert["path"]))
        self.refused("source fert: a link_card takes no index_path")
        del fert["index_path"]
        shown = mg.pin_sources(self.projection, self.repo)["fert"]
        self.assertEqual((shown.version, shown.published_on), (1, None))  # its report index's entry

    def test_a_chain_s_index_path_is_its_sibling_index(self):
        spec = chain_spec(self.repo, GENERAL, "general_chain")
        copper = chain_spec(self.repo, COPPER, "copper_chain")
        crafted = self.crafted(fakes.read_json(self.repo / spec["path"]))
        sibling = f"{GENERAL}/index.json"
        must = f"a general_chain's index_path must be its sibling index {sibling}, never another file, not"
        for name, bad, pattern in (
                ("a crafted index", dict(spec, index_path=crafted), f"{must} {crafted}"),
                ("another chain's index", dict(spec, index_path=copper["index_path"]),
                 f"{must} {copper['index_path']}"),
                ("no index_path", {k: v for k, v in spec.items() if k != "index_path"},
                 f"a general_chain names its sibling index {sibling} as index_path")):
            with self.subTest(name):
                self.refused(f"source chain: {pattern}", {"sources": {"chain": bad}})

    def test_a_chain_is_read_from_its_kind_s_folder(self):
        spec = chain_spec(self.repo, GENERAL, "general_chain")
        fake = "content/mechanism-graph/synthetic-projection"  # SYNTHETIC chain and index, private folder
        fakes.write_json(self.repo / fake / "v1.json", fakes.read_json(self.repo / spec["path"]))
        self.crafted(fakes.read_json(self.repo / spec["path"]))
        copper = chain_spec(self.repo, COPPER, "copper_chain")
        for name, bad in (("beside the projection",
                           dict(spec, path=f"{fake}/v1.json", index_path=f"{fake}/index.json")),
                          ("the other chain kind's folder", dict(copper, kind="general_chain")),
                          ("not a version file", dict(spec, path=f"{GENERAL}/index.json")),
                          ("one folder too deep", dict(spec, path=f"{GENERAL}/SYNTHETIC/v1.json"))):
            with self.subTest(name):
                self.refused("source chain: a general_chain is read from content/chains/<id>/v<n>.json, not",
                             {"sources": {"chain": bad}})

    def test_an_unknown_kind_is_refused(self):
        self.assertEqual(mg.SOURCE_KINDS, ("link_card_index", "link_card", "fuels_transmission", "general_chain",
                                           "copper_chain"))
        fert = self.projection["sources"]["fert"]
        self.projection["sources"]["other"] = {"kind": "SYNTHETIC_kind", "path": fert["path"], "sha256": fert["sha256"]}
        self.refused("source other: kind 'SYNTHETIC_kind' is not known in this version")


class NormTests(unittest.TestCase):
    def test_norm_folds_curly_quotes_and_non_breaking_spaces(self):
        self.assertTrue(mg.contains("It\u2019s \u201cthe\u201d\u00a0Strait", "it's \"the\" strait"))


if __name__ == "__main__":
    unittest.main()
