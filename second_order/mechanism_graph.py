"""The Economic Mechanism Graph's inputs: the entity registry, the projection files and the source pins.

A projection only says which field of which committed source becomes which node and edge. This module loads the
registry and a projection, refuses anything it does not know, and pins every source, and every registry entity present
when the projection is prepared (drawn or not), by the SHA-256 of its canonical JSON. A source's kind fixes the path it
is read from. A changed source or entity makes the projection stale; it is never silently re-read.
Reads committed files only: no network, no data/ folder, no model. The view model is built in ``mechanism_view``;
``view`` and the check command are here:

    python -m second_order.mechanism_graph check   # one line per anchor, or its refusal, then the export protection

The export protection: ``GRAPH_CONTENT`` lists the patterns the public export must exclude, and the export manifest
excludes them. ``export_hold`` applies the public export tool's own ``is_excluded`` to a probe under each pattern, to
every tracked graph path and to every tracked graph-format JSON file; ``hold_verdict`` fails on anything it would
publish, in any private checkout, and names a tree without the release folder a public checkout, never a pass.
"""
from __future__ import annotations

import argparse
import collections
import functools
import importlib.util
import json
import re
import subprocess  # noqa: F401 - git runs through it (mechanism_scan); tests patch mg.subprocess.run
import sys
from dataclasses import dataclass
from pathlib import Path

from second_order.bis_snapshot import canonical, sha256

REPO = Path(__file__).resolve().parent.parent
MECHANISM_DIR = REPO / "content" / "mechanism-graph"  # private: not in the public repository
REGISTRY_FILE = "entities.json"
REGISTRY_VERSION = "mechanism-entities-0.1"  # private format
PROJECTION_VERSION = "mechanism-projection-0.1"  # private format
INDEX_VERSION = "mechanism-projection-index-0.1"  # private format

PROJECTION_KEYS = {"projection_version", "id", "version", "title", "kicker", "prepared_by", "prepared_on", "review",
                   "route", "anchor", "sources", "strands", "nodes", "edges", "observations", "references", "gaps",
                   "not_connected", "entity_pins"}
NODE_KEYS = {"id", "entity", "object", "lane", "group", "strand", "over", "collapsed"}
EDGE_KEYS = {"id", "from", "to", "reads", "also_reads", "label", "bind", "figures"}
OBSERVATION_KEYS = {"node", "reads", "figures"}
SOURCE_KEYS = {"kind", "path", "sha256", "index", "index_path", "route", "item_pins"}
MEASURE_KEYS = {"geography", "population", "period"}
ENTITY_KEYS = ("id", "type", "name", "scope", "geography", "words")
FORBIDDEN_EDGE_KEYS = ("state", "evidence", "direction", "conditions", "review", "text", "level", "structure")
LISTED_KEYS = (("references", {"from", "edge", "to", "reads", "placement"}, "reference"),
               ("gaps", {"attach", "reads"}, "gap"),  # a gap's kind is read from its field, never set
               ("not_connected", {"text", "kind", "reads"}, "not_connected"))
STRAND_KEYS = {"id", "source", "label", "collapsed"}


class GraphRefused(Exception):
    """A refused load or pin. ``message`` names the file, key or source at fault."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class Source:
    """One pinned source. ``sha256`` is None for a source pinned per item (``item_pins`` then lists the items)."""
    ref: str
    kind: str
    doc: object
    sha256: str | None
    version: int | None
    published_on: str | None
    path: str
    route: str | None
    item_pins: dict | None


# ---------- small helpers ----------

def canonical_sha(value) -> str:
    return sha256(canonical(value))


def norm(text: str) -> str:
    """Folds curly quotes, non-breaking spaces and case, so a quote still matches its source. U+00A0 is mapped
    explicitly; other Unicode spaces fold through the whitespace collapse (``\\s`` is Unicode-aware)."""
    text = text.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace("\u00a0", " ")
    return re.sub(r"\s+", " ", text).strip().lower()


def contains(haystack: str, needle: str) -> bool:
    return norm(needle) in norm(haystack)


def short(sha: str) -> str:
    return sha[:8]


def read_json(path: Path, what: str | None = None):
    what = what or path.name
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise GraphRefused(f"{what} is missing") from None
    except (ValueError, OSError) as error:
        raise GraphRefused(f"{what} is not readable JSON: {error}") from None


def _shape(value, kind: type, what: str):
    """Returns value when it has the expected JSON shape, else refuses naming what was read."""
    if not isinstance(value, kind) or (kind is int and isinstance(value, bool)):
        names = {dict: "an object", list: "a list", str: "a string", int: "an integer"}
        raise GraphRefused(f"{what} must be {names.get(kind, kind.__name__)}")
    return value


def _listed_versions(entries, what: str) -> list[dict]:
    """A list of {version, sha256, ...} entries, each checked for the keys the code reads."""
    out = []
    for entry in _shape(entries, list, what):
        _shape(entry, dict, f"{what} entry")
        _shape(entry.get("version"), int, f"{what} entry version")
        _shape(entry.get("sha256"), str, f"{what} entry v{entry['version']} sha256")
        out.append(entry)
    return out


def pointer_get(doc, pointer: str):
    if pointer == "":
        return doc
    if not pointer.startswith("/"):
        raise GraphRefused(f"pointer {pointer!r} must start with /")
    value = doc
    for raw in pointer[1:].split("/"):
        part = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(value, list):
            if not part.isdigit() or int(part) >= len(value):
                raise GraphRefused(f"pointer {pointer!r}: no item {part}")
            value = value[int(part)]
        elif isinstance(value, dict):
            if part not in value:
                raise GraphRefused(f"pointer {pointer!r}: no key {part!r}")
            value = value[part]
        else:
            raise GraphRefused(f"pointer {pointer!r}: cannot step into {type(value).__name__}")
    return value


# ---------- the entity registry ----------

def load_registry(path: Path) -> dict[str, dict]:
    """Reads entities.json and returns {id: entity}. Refuses a registry that could let two nodes mean one thing."""
    registry = read_json(path, "the entity registry")
    if not isinstance(registry, dict) or registry.get("registry_version") != REGISTRY_VERSION:
        raise GraphRefused(f"registry: registry_version must be {REGISTRY_VERSION}")
    return check_registry(registry)


def check_registry(registry: dict) -> dict[str, dict]:
    seen_ids, seen_keys, seen_words = set(), {}, {}
    entities = _shape(registry.get("entities", []), list, "registry: entities")
    for entity in entities:
        _shape(entity, dict, "registry: an entity")
        for key in ENTITY_KEYS:
            if key not in entity:
                raise GraphRefused(f"registry: entity {entity.get('id', entity)!r} has no {key}")
        for key in ("geography", "words"):
            _shape(entity[key], list, f"registry: {entity['id']}'s {key}")
        for key in ("id", "type", "name", "scope"):
            _shape(entity[key], str, f"registry: {entity['id']}'s {key}")
        if entity["id"] in seen_ids:
            raise GraphRefused(f"registry: duplicate id {entity['id']}")
        seen_ids.add(entity["id"])
        for word in entity["words"]:
            other = seen_words.setdefault(norm(word), entity["id"])
            if other != entity["id"]:
                raise GraphRefused(f"registry: {entity['id']} and {other} share the word {word!r}; "
                                   "a word names one entity")
        measure = entity.get("measure")
        if measure is not None:
            _shape(measure, dict, f"registry: {entity['id']}'s measure")
            if set(measure) != MEASURE_KEYS:
                raise GraphRefused(f"registry: {entity['id']}'s measure must have exactly the keys "
                                   f"{sorted(MEASURE_KEYS)}")
            if not measure["population"]:
                raise GraphRefused(f"registry: {entity['id']}'s measure names no population, "
                                   "so it would fit any figure")
            if measure["geography"] is not None and measure["geography"] not in entity["geography"]:
                raise GraphRefused(f"registry: {entity['id']}'s measure covers {measure['geography']}, "
                                   "which is not one of its geographies")
        key = (entity["type"], norm(entity["name"]), norm(entity["scope"]), tuple(sorted(entity["geography"])))
        if key in seen_keys:
            raise GraphRefused(f"registry: {entity['id']} and {seen_keys[key]} are one identity; use one id")
        seen_keys[key] = entity["id"]
    return {e["id"]: e for e in entities}


# ---------- projections ----------

def _only_keys(item: dict, allowed: set, what: str) -> None:
    unknown = sorted(set(item) - allowed)
    if unknown:
        raise GraphRefused(f"{what}: unknown key {', '.join(repr(k) for k in unknown)}; a projection holds only "
                           "the keys the code enforces, so a new field must arrive with code, never as data")


def check_projection_keys(projection: dict) -> None:
    _only_keys(_shape(projection, dict, "projection"), PROJECTION_KEYS, "projection")
    for item in _shape(projection.get("edges", []), list, "projection edges"):
        set_here = [key for key in FORBIDDEN_EDGE_KEYS if isinstance(item, dict) and key in item]
        if set_here:
            raise GraphRefused(f"edge {item.get('id', '?')}: a projection cannot set {set_here}; they are read from "
                               "the source or computed by code")
    for section, allowed, what in (("nodes", NODE_KEYS, "node"), ("edges", EDGE_KEYS, "edge"),
                                   ("observations", OBSERVATION_KEYS, "observation")):
        for item in _shape(projection.get(section, []), list, f"projection {section}"):
            _shape(item, dict, f"a projection {what}")
            _only_keys(item, allowed, f"{what} {item.get('id', item.get('node', '?'))}")
    for section, allowed, what in LISTED_KEYS:
        for i, item in enumerate(_shape(projection.get(section, []), list, f"projection {section}")):
            _only_keys(_shape(item, dict, f"a projection {what}"), allowed, f"{what} {i}")
    for item in _shape(projection.get("strands", []), list, "projection strands"):
        _only_keys(_shape(item, dict, "a projection strand"), STRAND_KEYS, f"strand {item.get('id', '?')}")
    for ref, spec in _shape(projection.get("sources", {}), dict, "projection sources").items():
        _only_keys(_shape(spec, dict, f"source {ref}"), SOURCE_KEYS, f"source {ref}")
    _shape(projection.get("entity_pins", {}), dict, "projection entity_pins")


def load_projection(folder: Path, anchor: str, version: int | None = None) -> dict:
    """Reads <folder>/<anchor>/index.json and one version file (the latest when version is None).

    The version file's canonical SHA-256 must match its index entry; unknown keys are refused."""
    index = read_json(folder / anchor / "index.json", f"the projection index for {anchor}")
    if not isinstance(index, dict) or index.get("index_version") != INDEX_VERSION or index.get("id") != anchor:
        raise GraphRefused(f"projection {anchor}: its index must be {INDEX_VERSION} with id {anchor}")
    entries = _listed_versions(index.get("versions") or [], f"projection {anchor}: index versions")
    for entry in entries:
        _shape(entry.get("file"), str, f"projection {anchor}: index entry v{entry['version']} file")
    if not entries:
        raise GraphRefused(f"projection {anchor}: its index lists no version")
    if version is None:
        entry = max(entries, key=lambda e: e["version"])
    else:
        entry = next((e for e in entries if e["version"] == version), None)
        if entry is None:
            raise GraphRefused(f"projection {anchor}: no version {version} is listed")
    projection = read_json(folder / anchor / entry["file"], f"projection {anchor} {entry['file']}")
    _shape(projection, dict, f"projection {anchor} {entry['file']}")
    sha = canonical_sha(projection)
    if sha != entry["sha256"]:
        raise GraphRefused(f"projection {anchor} v{entry['version']} changed (the index pins {short(entry['sha256'])}, "
                           f"the file is {short(sha)}); publish a new version instead of editing one")
    if projection.get("projection_version") != PROJECTION_VERSION:
        raise GraphRefused(f"projection {anchor}: projection_version must be {PROJECTION_VERSION}")
    if projection.get("id") != anchor or projection.get("version") != entry["version"]:
        raise GraphRefused(f"projection {anchor}: the file's id and version must match its index entry")
    check_projection_keys(projection)
    return projection


# ---------- source pins ----------
# Source kinds are a closed list (``SOURCE_KINDS``, Task 4a): any other kind is refused by name. A source's kind fixes
# where it is read from, so no JSON file can pass as a link card (final review C1):
# - a link-card index is content/link-cards/<its anchor's id>/index.json;
# - a link card names that index (``index``, a link_card_index listed before it) and is read from the file the index
#   lists for its id, version and SHA-256 (<the index's folder>/<file>);
# - the fuels transmission file is content/fuels/transmission.json;
# - a general chain is content/chains/<id>/v<n>.json and a copper chain
#   content/theses/copper/event-chains/<id>/v<n>.json (``CHAIN_FOLDERS``); stage 1 has no read rule for them, so pinning
#   one draws nothing;
# - every path is repo-relative POSIX: no "..", "." or empty segment, no absolute part, backslash or drive.
# A link card and its index are pinned whole, and their route is derived ("/link-cards/<anchor id>"), never chosen.
# Only a chain names an ``index_path``, and it must: its sibling index.json, never another file. A version and a
# published_on come only from that sibling index (chains) or the card's report index (cards), never from a projection.

LINK_CARDS_DIR = "content/link-cards"
TRANSMISSION_PATH = "content/fuels/transmission.json"
LINK_CARD_KINDS = ("link_card", "link_card_index")
CHAIN_FOLDERS = {"general_chain": "content/chains", "copper_chain": "content/theses/copper/event-chains"}
SOURCE_KINDS = ("link_card_index", "link_card", "fuels_transmission", *CHAIN_FOLDERS)
VERSION_FILE = re.compile(r"v[1-9][0-9]*\.json")


def repo_path(value, what: str) -> str:
    """A repo-relative POSIX path, else refused naming what was read."""
    path = _shape(value, str, what)
    if not path or path.startswith("/") or "\\" in path or ":" in path \
            or any(part in ("", ".", "..") for part in path.split("/")):
        raise GraphRefused(f"{what} {path!r} must be a repo-relative POSIX path (no '..', '.' or empty segment, no "
                           "absolute part, no backslash, no drive)")
    return path


def _source_spec(ref: str, spec) -> dict:
    """The spec of one source, every field shape-checked (final review I5)."""
    _only_keys(_shape(spec, dict, f"source {ref}"), SOURCE_KEYS, f"source {ref}")
    if ("sha256" in spec) == ("item_pins" in spec):
        raise GraphRefused(f"source {ref}: it must have exactly one of sha256 or item_pins")
    for key in ("kind", "path"):
        if key not in spec:
            raise GraphRefused(f"source {ref}: no {key}")
    if not _shape(spec["kind"], str, f"source {ref}: kind"):
        raise GraphRefused(f"source {ref}: kind must name a kind")
    if spec["kind"] not in SOURCE_KINDS:
        raise GraphRefused(f"source {ref}: kind {spec['kind']!r} is not known in this version (it knows "
                           f"{', '.join(SOURCE_KINDS)}); a new kind arrives with code")
    for key in ("path", "index_path"):
        if key in spec:
            repo_path(spec[key], f"source {ref}: {key}")
    for key in ("sha256", "index", "route"):
        if key in spec:
            _shape(spec[key], str, f"source {ref}: {key}")
    if "item_pins" in spec:
        for pointer, pinned in _shape(spec["item_pins"], dict, f"source {ref}: item_pins").items():
            if not isinstance(pointer, str) or not pointer.startswith("/"):
                raise GraphRefused(f"source {ref}: item_pins key {pointer!r} must be a pointer (a string starting "
                                   "with /)")
            _shape(pinned, str, f"source {ref}: the pin for {pointer}")
    if "index" in spec and spec["kind"] != "link_card":
        raise GraphRefused(f"source {ref}: only a link card names an index, not a {spec['kind']}")
    if spec["kind"] in LINK_CARD_KINDS and "sha256" not in spec:
        raise GraphRefused(f"source {ref}: a {spec['kind']} is pinned whole (sha256), never per item")
    _index_path_rule(ref, spec)
    return spec


def _index_path_rule(ref: str, spec: dict) -> None:
    """Only a chain names an index_path (Task 4a), and it must: the index.json beside the version file it pins, which
    lies in its kind's folder (<folder>/<id>/v<n>.json). Any other kind takes none."""
    kind, path = spec["kind"], spec["path"]
    folder = CHAIN_FOLDERS.get(kind)
    if folder is None:
        if "index_path" in spec:
            raise GraphRefused(f"source {ref}: a {kind} takes no index_path; its version and published_on are never a "
                               "projection's to supply")
        return
    parts = path[len(folder) + 1:].split("/") if path.startswith(folder + "/") else []
    if len(parts) != 2 or not VERSION_FILE.fullmatch(parts[1]):
        raise GraphRefused(f"source {ref}: a {kind} is read from {folder}/<id>/v<n>.json, not {path}")
    sibling = f"{folder}/{parts[0]}/index.json"
    if "index_path" not in spec:
        raise GraphRefused(f"source {ref}: a {kind} names its sibling index {sibling} as index_path")
    if spec["index_path"] != sibling:
        raise GraphRefused(f"source {ref}: a {kind}'s index_path must be its sibling index {sibling}, never another "
                           f"file, not {spec['index_path']}")


def _anchor_id(index_doc, ref: str) -> str:
    """The id of the report a link-card index hangs on: one folder name under content/link-cards."""
    anchor = _shape(_shape(index_doc, dict, f"source {ref}").get("anchor"), dict, f"source {ref}: its anchor")
    anchor_id = _shape(anchor.get("id"), str, f"source {ref}: its anchor's id")
    if anchor_id in ("", ".", "..") or "/" in anchor_id or "\\" in anchor_id:
        raise GraphRefused(f"source {ref}: its anchor's id {anchor_id!r} must be one folder name")
    return anchor_id


def _published_on(entry: dict, what: str) -> str | None:
    published_on = entry.get("published_on")
    return None if published_on is None else _shape(published_on, str, f"{what} v{entry['version']} published_on")


def _sibling_entry(ref: str, spec: dict, sha: str | None, repo: Path) -> tuple[int, str | None]:
    """(version, published_on) of a chain: the entry its sibling index (``index_path``) lists for its SHA-256, at the
    pinned file's own name."""
    if sha is None:
        raise GraphRefused(f"source {ref}: an index_path needs a whole-file sha256")
    where = spec["index_path"]
    index = _shape(read_json(repo / where, f"source {ref}: {where}"), dict, f"source {ref}: {where}")
    match = [v for v in _listed_versions(index.get("versions", []), f"source {ref}: {where} versions")
             if v["sha256"] == sha]
    if not match:
        raise GraphRefused(f"source {ref}: {where} does not list this SHA-256")
    name = spec["path"].rsplit("/", 1)[1]
    if match[0].get("file") != name:
        raise GraphRefused(f"source {ref}: {where} lists this SHA-256 at {match[0].get('file')}, not {name}")
    return match[0]["version"], _published_on(match[0], f"source {ref}: {where}")


def _kind_route(ref: str, spec: dict, doc, sha: str | None, loaded: dict,
                repo: Path) -> tuple[str | None, int | None, str | None]:
    """Refused unless the source is read from where its kind says. Returns (route, version, published_on): a link
    card's route is derived and its version and published_on are its report index's entry for it; a chain's are its
    sibling index's entry; any other kind's version is its file's own, with no published_on."""
    kind, path = spec["kind"], spec["path"]
    route = spec.get("route")
    version, published_on = (doc.get("version") if isinstance(doc, dict) else None), None
    if kind == "link_card_index":
        anchor_id = _anchor_id(doc, ref)
        want = f"{LINK_CARDS_DIR}/{anchor_id}/index.json"
        if path != want:
            raise GraphRefused(f"source {ref}: a link-card index is read from {want}, not {path}")
        route = f"/link-cards/{anchor_id}"
    elif kind == "link_card":
        if "index" not in spec:
            raise GraphRefused(f"source {ref}: a link card names its report's index (index), which must list it")
        index = loaded.get(spec["index"])
        if index is None:
            raise GraphRefused(f"source {ref}: its index {spec['index']} must be listed before it")
        if index.kind != "link_card_index":
            raise GraphRefused(f"source {ref}: its index {spec['index']} is a {index.kind}, not a link-card index")
        card_id = _shape(_shape(doc, dict, f"source {ref}: {path}").get("id"), str, f"source {ref}: the card's id")
        entry = next((v for v in _card_versions(index.doc, card_id, f"source {spec['index']}") or []
                      if v["sha256"] == sha and v["version"] == version), None)
        if entry is None:
            raise GraphRefused(f"source {ref}: the index does not list version {version} with this SHA-256")
        file = _shape(entry.get("file"), str, f"source {spec['index']}: {card_id} v{version} file")
        want = f"{index.path.rsplit('/', 1)[0]}/{file}"
        if path != want:
            raise GraphRefused(f"source {ref}: its index lists this card at {want}, not {path}")
        route = index.route
        version, published_on = entry["version"], _published_on(entry, f"source {spec['index']}: {card_id}")
    elif kind == "fuels_transmission" and path != TRANSMISSION_PATH:
        raise GraphRefused(f"source {ref}: a fuels_transmission is read from {TRANSMISSION_PATH}, not {path}")
    elif kind in CHAIN_FOLDERS:
        version, published_on = _sibling_entry(ref, spec, sha, repo)
    if kind in LINK_CARD_KINDS and spec.get("route", route) != route:
        raise GraphRefused(f"source {ref}: route {spec['route']!r} is not {route!r}; a link card's route is derived "
                           "from its report, never chosen")
    return route, version, published_on


def pin_sources(projection: dict, repo: Path) -> dict[str, Source]:
    """Loads and pins every source of the projection. A changed source is stale and refuses."""
    loaded: dict[str, Source] = {}
    for ref, spec in _shape(projection.get("sources", {}), dict, "projection sources").items():
        spec = _source_spec(ref, spec)
        doc = read_json(repo / spec["path"], f"source {ref}: {spec['path']}")
        sha, item_pins = None, None
        if "sha256" in spec:
            sha = canonical_sha(doc)
            if sha != spec["sha256"]:
                raise GraphRefused(f"source {ref}: {spec['path']} changed (pinned {short(spec['sha256'])}, "
                                   f"now {short(sha)}); the projection is stale and must be redrawn for the new "
                                   "version")
        else:
            item_pins = dict(spec["item_pins"])
            for pointer, pinned in item_pins.items():
                now = canonical_sha(pointer_get(doc, pointer))
                if now != pinned:
                    raise GraphRefused(f"source {ref}: {spec['path']} {pointer} changed (pinned {short(pinned)}, "
                                       f"now {short(now)}); the projection is stale and must be redrawn")
        route, version, published_on = _kind_route(ref, spec, doc, sha, loaded, repo)
        if version is not None and (not isinstance(version, int) or isinstance(version, bool)):
            raise GraphRefused(f"source {ref}: its version must be an integer, not {version!r}")
        loaded[ref] = Source(ref, spec["kind"], doc, sha, version, published_on, spec["path"], route, item_pins)
    return loaded


def _card_versions(index_doc, card_id, what: str = "the link-card index") -> list | None:
    """The versions a link-card index lists for the card with this id, or None when it does not list it. Every entry
    names its id, so a card with no id never matches an entry with none."""
    cards = _shape(_shape(index_doc, dict, what).get("cards", []), list, f"{what}: cards")
    for entry in cards:
        entry_id = _shape(_shape(entry, dict, f"{what}: a card entry").get("id"), str, f"{what}: a card entry's id")
        if isinstance(card_id, str) and entry_id == card_id:
            return _listed_versions(entry.get("versions"), f"{what}: {entry_id} versions")
    return None


def check_entity_pins(projection: dict, registry: dict[str, dict]) -> None:
    """A projection pins every registry entity present when it is prepared, drawn or not. A pinned entity removed or
    changed stales the projection. The registry grows only by appending, so an unpinned entity that comes before a
    pinned one was there when the projection was prepared, and is refused; one appended later stales no pin. Quotes
    still compete over every current registry entity (``mechanism_view.build_ctx``), so an entity added later can
    refuse an older binding, which then needs a redraw."""
    pins = _shape(projection.get("entity_pins", {}), dict, "projection entity_pins")
    for node in projection.get("nodes", []):
        if "entity" in node:
            _shape(node["entity"], str, f"node {node.get('id')}: its entity")
        if "entity" in node and node["entity"] not in pins:
            raise GraphRefused(f"node {node['id']}: entity {node['entity']} is not in entity_pins")
    for entity_id, pinned in pins.items():
        if entity_id not in registry:
            raise GraphRefused(f"entity {entity_id} is pinned but not in the registry; the projection is stale and "
                               "must be redrawn")
        _shape(pinned, str, f"the pin for entity {entity_id}")
        now = canonical_sha(registry[entity_id])
        if now != pinned:
            raise GraphRefused(f"entity {entity_id} changed (pinned {short(pinned)}, now {short(now)}); "
                               "the projection is stale and must be redrawn for the new entity")
    order = list(registry)
    last = max((order.index(entity_id) for entity_id in pins), default=-1)
    unpinned = [entity_id for entity_id in order[:last] if entity_id not in pins]
    if unpinned:
        raise GraphRefused(f"entity {unpinned[0]} is in the registry before {order[last]}, which this projection pins, "
                           "but it is not pinned; a projection pins every registry entity present when it is "
                           "prepared (the registry grows only by appending)")


def notices(sources: dict[str, Source], repo: Path) -> list[dict]:
    """A newer version listed in a source's index is a notice, never a refusal: the pinned version is still drawn."""
    found = []
    for ref, source in sources.items():
        if not isinstance(source.doc, dict) or source.version is None:
            continue
        listed = None
        if source.kind == "link_card":
            for other in sources.values():
                if other.kind == "link_card_index":
                    listed = listed or _card_versions(other.doc, source.doc.get("id"), f"source {other.ref}")
        else:
            index_file = (repo / source.path).parent / "index.json"
            if index_file.exists():
                index = _shape(read_json(index_file), dict, f"source {ref}: {index_file.name}")
                listed = _listed_versions(index.get("versions", []), f"source {ref}: {index_file.name} versions")
        latest = max((v["version"] for v in listed or []), default=None)
        if latest is not None and latest > source.version:
            found.append({"kind": "newer_version", "source": ref, "pinned": source.version, "latest": latest})
    return found


# ---------- the view and the check command ----------

STATES = ("supported", "hypothesis", "missing", "anchor")
LEVELS = ("source", "partial", "assistant")


def view(anchor: str, *, folder: Path = MECHANISM_DIR, repo: Path = REPO) -> dict:
    """The view model of one anchor (``mechanism-graph-view-0.1``, a private format), built by ``mechanism_view``."""
    from second_order import mechanism_view  # imported here: the view module reads this module's loaders
    return mechanism_view.view(anchor, folder=folder, repo=repo)


def summary(shown: dict) -> str:
    """One line for a built view: its lines by evidence state and by direction level, its nodes and its notices."""
    def counted(counter: collections.Counter, order: tuple) -> str:  # every value counted: known ones first
        keys = [k for k in order if counter[k]] + sorted(k for k in counter if k not in order)
        return ", ".join(f"{counter[k]} {k}" for k in keys)
    states = collections.Counter(e["state"] for e in shown["edges"])
    levels = collections.Counter(e["binding"]["level"] for e in shown["edges"])
    line = (f"{shown['id']} v{shown['projection']['version']}: {len(shown['edges'])} lines "
            f"({counted(states, STATES)}); direction {counted(levels, LEVELS)}; {len(shown['nodes'])} nodes")
    for notice in shown["notices"]:
        line += f"; {notice['source']} drawn from v{notice['pinned']}, v{notice['latest']} exists"
    return line


def check(folder: Path = MECHANISM_DIR, repo: Path = REPO, manifest: Path | None = None) -> int:
    """Builds the view of every anchor under folder and prints one line each, or its refusal, then the export
    protection's verdict (``hold_verdict``): "export: excluded (why)", "export: FAIL (why)", "export: public checkout
    (why)" in a tree without the release folder, or "export: refused: why" when git cannot run or the export tool
    cannot load. Returns 1 when an anchor is refused, none is found, or the protection fails or is refused; else 0."""
    anchors = sorted(p.name for p in folder.iterdir() if (p / "index.json").is_file()) if folder.is_dir() else []
    code = 0 if anchors else 1
    if not anchors:
        print(f"no projection under {folder}")
    for anchor in anchors:
        try:
            print(summary(view(anchor, folder=folder, repo=repo)))
        except GraphRefused as refusal:
            print(f"{anchor}: refused: {refusal.message}")
            code = 1
    try:
        verdict, why = hold_verdict(repo, manifest)
    except GraphRefused as refusal:
        print(f"export: refused: {refusal.message}")
        return 1
    print(f"export: {EXPORT_STATES[verdict]} ({why})")
    return 1 if verdict == "fail" else code


# ---------- the export protection ----------
# The patterns, the content scan and git live in ``mechanism_scan`` (re-exported here); this module loads the public
# export tool and judges a checkout.
from second_order.mechanism_scan import (  # noqa: E402,F401 - re-exported for callers and tests
    GRAPH_CONTENT, GRAPH_FORMATS, _git, _on_disk, _tracked, graph_format_files, is_graph_path, matches, probe)

EXPORT_TOOL = REPO / "release" / "public_export.py"
EXPORT_STATES = {"pass": "excluded", "fail": "FAIL", "public": "public checkout"}  # how ``check`` names a verdict
MANIFEST_PATH = Path("release", "public-export.json").as_posix()  # the export manifest, repo-relative


@functools.lru_cache(maxsize=None)
def _load_export_tool(path: Path):
    """The public export tool, loaded by path (its folder is not a package) without writing bytecode beside it."""
    if not path.is_file():
        raise GraphRefused("the public export tool is missing, so the export protection cannot tell what it publishes")
    saved, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec = importlib.util.spec_from_file_location("_mechanism_graph_public_export", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except Exception as error:  # noqa: BLE001 - any failure to load is the same refusal, named
        raise GraphRefused(f"the public export tool cannot load ({type(error).__name__}: {error}), so the export "
                           "protection cannot tell what it publishes") from None
    finally:
        sys.dont_write_bytecode = saved
    if not callable(getattr(module, "is_excluded", None)):
        raise GraphRefused("the public export tool has no is_excluded, so the export protection cannot tell what it "
                           "publishes")
    return module


def _export_tool():
    return _load_export_tool(EXPORT_TOOL)


def _patterns(value, what: str) -> list[str]:
    patterns = _shape(value, list, what)
    if not all(isinstance(p, str) for p in patterns):
        raise GraphRefused(f"{what} must list strings")
    return patterns


def export_hold(repo: Path = REPO, manifest: Path | None = None) -> dict:
    """What the export manifest leaves exposed, by the export tool's own ``is_excluded`` over its ``exclude``:
    {"missing": the GRAPH_CONTENT patterns whose probe it does not exclude, "paths": the tracked paths under
    GRAPH_CONTENT, "formats": the tracked graph-format JSON files, "not_excluded": the paths and files it would
    publish}. Reads the manifest and the tool; writes neither."""
    manifest = manifest or repo / MANIFEST_PATH
    loaded = _shape(read_json(manifest, "the export manifest"), dict, "the export manifest")
    patterns = _patterns(loaded.get("exclude"), "the export manifest's exclude")
    is_excluded = _export_tool().is_excluded
    tracked = _tracked(repo)
    paths = [p for p in tracked if is_excluded(p, list(GRAPH_CONTENT))]
    formats = graph_format_files(repo, tracked)
    exposed = sorted({p for p in paths + formats if not is_excluded(p, patterns)})
    return {"missing": [p for p in GRAPH_CONTENT if not is_excluded(probe(p), patterns)], "paths": paths,
            "formats": formats, "not_excluded": exposed}


def _more(paths: list[str]) -> str:
    return f"{paths[0]} (and {len(paths) - 1} more)"


def hold_verdict(repo: Path = REPO, manifest: Path | None = None) -> tuple[str, str]:
    """The export protection's verdict on one checkout. There is no skip, and main is never consulted.

    - A private checkout (it tracks files under release/, or a manifest is given): ("pass", why) only when the manifest
      excludes a SYNTHETIC path under every GRAPH_CONTENT pattern and every tracked graph path and graph-format file;
      else ("fail", why), naming each missing pattern and the first path it would publish.
    - A public checkout (nothing tracked under release/): ("public", why) while it holds no graph path or graph-format
      file, tracked or on the disk under a GRAPH_CONTENT pattern, never "pass"; else ("fail", why), naming the first.

    Refused (``GraphRefused``) when git cannot run or read the tracked files, or the manifest or tool cannot be read."""
    tracked = _tracked(repo)
    if manifest is None and not any(p.startswith("release/") for p in tracked):
        found = sorted({p for p in tracked if is_graph_path(p)} | set(graph_format_files(repo, tracked))
                       | set(_on_disk(repo)))
        if found:
            return "fail", (f"this checkout tracks nothing under release/, as a public tree does, but holds graph "
                            f"content: {_more(found)}")
        return "public", ("nothing tracked under release/ and no graph content, tracked or on the disk under a "
                          "GRAPH_CONTENT pattern: a public tree, where the private export rules cannot be checked")
    hold = export_hold(repo, manifest)
    if hold["missing"] or hold["not_excluded"]:
        named = [f"the export manifest does not exclude {p}" for p in hold["missing"]]
        if hold["not_excluded"]:
            named.append(f"{_more(hold['not_excluded'])} would be published")
        elif hold["missing"]:
            named.append(f"a {probe(hold['missing'][0])} would be published")
        return "fail", "; ".join(named)
    return "pass", (f"every required exclusion ({len(GRAPH_CONTENT)} patterns) is in the export manifest, and every "
                    f"tracked graph path ({len(hold['paths'])}) and graph-format file ({len(hold['formats'])}) is "
                    "excluded")

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m second_order.mechanism_graph",
                                     description="The Economic Mechanism Graph's projections, checked offline.")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("check", help="build every projection's view and report the export hold")
    run.add_argument("--folder", type=Path, default=MECHANISM_DIR, help="the projections folder (default: content)")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    return check(args.folder)


if __name__ == "__main__":
    from second_order import mechanism_graph as _module  # the importable module: its GraphRefused is the view's
    sys.exit(_module.main())
