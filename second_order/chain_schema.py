"""General chain files (event-chain-0.3, and 0.2 as published): strict loading of content/chains/ and refusal that stays
with one chain.

Content only. A chain is content/chains/<chain id>/ (index.json plus v<n>.json), with the index mechanics of the copper
chains (event_chain_schema): versions 1..n as {version, file, sha256, published_on}, the SHA-256 over the file's
canonical JSON; a version never changes once published. A version holds its links (chain_links), a horizon, the
watched Inbox sources and a pin: what the version rests on, copied in when it was published.

Loading is the chain's own files and its pin, nothing else: the index (versions, SHA-256), each version's fields, its
links' own rules (chain_links.check_links: kinds, order, ids, roles, bears_on, Assumes, labels, computed and not-held
text, each reference's form, the form of a line, a claim and conditions), the chain's text rules, the pin's shape, and
that the pin agrees with the links: pin.cited holds exactly one item for each mechanism and sector exposure, whose words
are what the link names (a fuels line; one text for a metals mechanism, whose line is null; a sector claim's text and
its conditions). No fuels or metals content is read here, so content that changed or cannot be read refuses no chain:
the comparison (chain_compare) says so. Not every hand edit is refused: pin.cited holds words, not references, so a
mechanism's ref or a sector claim's ref changed, or a line changed together with its pinned words (the index SHA-256
recomputed), still loads, and the comparison shows Evidence changed wherever the content does not hold those words. A
chain whose files fail is refused alone, with its message; the others load. Reads only.

Two content versions load. An event-chain-0.3 pin also holds "context": what each link shows beside its cited words
(chain_links.pins_context), exactly one item per fuels driver's mechanism and per sector exposure, in the links' order:
the driver's "changes when" lines, or the sentence that holds the claim (word for word), the channel's lag and whether it
is sourced. An event-chain-0.2 version, published before that, keeps its five-key pin and loads as it was; a 0.2 pin
with "context", or a 0.3 pin without it, is refused. A new version is written as 0.3 (chain_pin).
"""
from datetime import datetime
from pathlib import Path

from . import event_inbox
from .chain_links import _in_words, check_links, cites_content, pins_context
from .event_chain_schema import (ChainRefused, MAX_NOTE, MAX_TITLE, _acquisition, _check, _count, _day,
                                 _digest, _ident, _index, _object, _owned_text, _version_file)
from .event_chain_text import one_line, overlap
from .fuels_mechanisms import MAX_ENTRY, MAX_MECHANISM as MAX_EFFECT_TEXT

CHAIN_VERSION = "event-chain-0.3"  # What a new version is written as; its pin holds "context".
EARLIER_VERSION = "event-chain-0.2"  # Published before the context was pinned: it loads with its five-key pin.
CHAIN_VERSIONS = (EARLIER_VERSION, CHAIN_VERSION)
INDEX_VERSION = "event-chain-index-0.2"
PIN_FIELDS = ("event", "snapshot", "cited", "copper", "watch")
MAX_CHANGES_WHEN = 20  # The fuels list rule (fuels_mechanisms._list): one to twenty lines, each within MAX_ENTRY.
CHAINS_DIR = Path(__file__).resolve().parent.parent / "content" / "chains"
FIELDS = {"chain_version", "id", "version", "previous_version", "title", "domain", "horizon", "watch", "links", "pin",
          "change", "provenance"}
MAX_DAYS, MAX_WATCH = 3650, 3
INBOX_EVENT = {"kind", "item_id", "source", "content_sha256", "version", "versions", "title", "excerpt", "link",
               "feed_timestamp_raw", "first_seen_at"}
REGISTER_EVENT = {"kind", "passage", "event_kind", "when"}
DOMAIN_EVENT = {"fuels": "inbox", "metals": "register"}


def _text(value: object, where: str, *, none: bool = False) -> None:
    _check((none and value is None) or (isinstance(value, str) and bool(value)), where, "expected text")


def _event(pin: dict, link: dict, domain: str, where: str) -> list[str]:
    """Check the pinned event against the event link; returns the pinned texts the event label must not repeat."""
    event = pin["event"]
    _check(isinstance(event, dict) and event.get("kind") == DOMAIN_EVENT[domain], f"{where}.kind",
           f"expected {DOMAIN_EVENT[domain]} for a {domain} chain")
    if event["kind"] == "register":
        _object(event, where, REGISTER_EVENT)
        _check(event["passage"] == link["ref"], f"{where}.passage", "differs from the event link's reference")
        _text(event["event_kind"], f"{where}.event_kind")
        _text(event["when"], f"{where}.when")
        return []
    _object(event, where, INBOX_EVENT)
    _check(isinstance(event["source"], str) and event["source"] in event_inbox.SOURCES, f"{where}.source", "expected a listed source")
    _check(link["ref"] == f"inbox:{event['item_id']}" if isinstance(event["item_id"], str) else False,
           f"{where}.item_id", "differs from the event link's reference")
    _check(event["item_id"].rsplit(":", 1)[0] == event["source"], f"{where}.source", "differs from the item's source")
    _digest(event["content_sha256"], f"{where}.content_sha256")
    _count(event["version"], f"{where}.version")
    _count(event["versions"], f"{where}.versions")
    _check(event["versions"] >= event["version"], f"{where}.versions", "expected at least the pinned version")
    for key in ("title", "excerpt", "first_seen_at"):
        _text(event[key], f"{where}.{key}")
    try:
        stamp = datetime.fromisoformat(event["first_seen_at"])
    except ValueError:
        stamp = None
    _check(stamp is not None and stamp.utcoffset() is not None, f"{where}.first_seen_at",
           "expected an ISO 8601 timestamp with an offset")
    for key in ("link", "feed_timestamp_raw"):
        _text(event[key], f"{where}.{key}", none=True)
    return [event["title"], event["excerpt"]]


def _snapshot(value: object, links: list[dict], where: str) -> None:
    computed = any(link["kind"] == "computed" for link in links)
    _check((value is not None) == computed, where, "expected a snapshot exactly when a link is computed")
    if value is None:
        return
    _object(value, where, {"id", "retrieved_on", "observation_end", "engines"})
    _text(value["id"], f"{where}.id")
    _day(value["retrieved_on"], f"{where}.retrieved_on")
    _day(value["observation_end"], f"{where}.observation_end")
    engines = _object(value["engines"], f"{where}.engines", {"crack", "situation"})
    for key in ("crack", "situation"):
        _text(engines[key], f"{where}.engines.{key}")


def _names(link: dict, words: list[str]) -> bool:
    """Whether pinned words are what a citing link names: its line (fuels), one text (a metals mechanism, whose line is
    null), or its claim's text and its conditions (a sector exposure)."""
    if link["kind"] == "mechanism":
        return len(words) == 1 if link["ref"].startswith("metals:") else words == [link["line"]]
    return words == [link["claim"]["text"], *link["conditions"]]


def _cited(value: object, links: list[dict], where: str, base: str) -> None:
    """Exactly one pinned item per mechanism and sector exposure, each holding the words its link names."""
    _check(isinstance(value, list), where, "expected a list")
    kinds = {link["id"]: link for link in links}
    seen: set = set()
    for number, item in enumerate(value):
        at = f"{where}[{number}]"
        _object(item, at, {"link", "words"})
        _check(isinstance(item["link"], str) and item["link"] in kinds and item["link"] not in seen, f"{at}.link",
               "expected the id of a link, each once")
        seen.add(item["link"])
        link = kinds[item["link"]]
        _check(cites_content(link), f"{at}.link", "expected a mechanism or a sector exposure")
        _check(isinstance(item["words"], list) and bool(item["words"]) and
               all(isinstance(line, str) and bool(line) for line in item["words"]), f"{at}.words",
               "expected the cited words, at least one")
        _check(_names(link, item["words"]), f"{at}.words", "differs from the words its link names")
    for number, link in enumerate(links):
        _check(not cites_content(link) or link["id"] in seen, f"{base}.links[{number}]",
               "the pin holds no cited words for this link")


def _copied(value: object, limit: int) -> bool:
    """Whether a pinned copy of a content text is one line of 1 to ``limit`` characters, the limit fuels_mechanisms
    holds that text to. The content's own phrase and digit rules (fuels_mechanisms.check_text) are not run again: the
    text met them when it was pinned, and a later change in those rules must not refuse a published version."""
    return isinstance(value, str) and 0 < len(value) <= limit and one_line(value)


def _context(value: object, links: list[dict], where: str, base: str) -> None:
    """Exactly one item per link that pins_context, in the links' order: a driver's "changes when" lines (the fuels list
    rule), or a sector exposure's sentence (which holds its claim from word to word), the channel's lag and whether it
    is sourced; each copied text one line within its fuels limit (_copied). Only the shape is checked here: the content
    they were copied from is never read at load."""
    _check(isinstance(value, list), where, "expected a list")
    positions = {link["id"]: number for number, link in enumerate(links)}
    seen: set = set()
    last = -1
    for number, item in enumerate(value):
        at = f"{where}[{number}]"
        ident = item.get("link") if isinstance(item, dict) else None
        _check(isinstance(ident, str) and ident in positions, f"{at}.link", "expected the id of a link")
        link = links[positions[ident]]
        _check(pins_context(link), f"{at}.link", "expected a fuels driver's mechanism or a sector exposure")
        _check(ident not in seen, f"{at}.link", "repeats an earlier item's link")
        _check(positions[ident] > last, f"{at}.link", "expected the links' order")
        seen.add(ident)
        last = positions[ident]
        if link["kind"] == "mechanism":
            _object(item, at, {"link", "changes_when"})
            lines = item["changes_when"]
            _check(isinstance(lines, list) and 1 <= len(lines) <= MAX_CHANGES_WHEN and
                   all(_copied(line, MAX_ENTRY) for line in lines), f"{at}.changes_when",
                   f"expected the driver's changes-when lines, one to {MAX_CHANGES_WHEN}, each one line of at most "
                   f"{MAX_ENTRY} characters")
        else:
            _object(item, at, {"link", "sentence", "lag", "lag_sourced"})
            _check(_copied(item["sentence"], MAX_EFFECT_TEXT) and _in_words(item["sentence"], link["claim"]["text"]),
                   f"{at}.sentence", f"expected one line of at most {MAX_EFFECT_TEXT} characters that holds the claim, "
                   "from word to word")
            _check(_copied(item["lag"], MAX_ENTRY), f"{at}.lag", f"expected one line of at most {MAX_ENTRY} characters")
            _check(type(item["lag_sourced"]) is bool, f"{at}.lag_sourced", "expected true or false")
    for number, link in enumerate(links):
        _check(not pins_context(link) or link["id"] in seen, f"{base}.links[{number}]",
               "the pin's context holds nothing of what this link shows beside its cited words")


def _copper(value: object, links: list[dict], where: str) -> dict[str, str]:
    """Check the copper part; returns the pinned quotes by passage reference."""
    needed = links[0]["ref"].startswith("copper:") or any(
        link["kind"] == "stated" or (link["kind"] == "exposure" and link["of"] == "thesis_element") for link in links)
    _check((value is not None) == needed, where,
           "expected exactly when the event is a register event or a link is stated or a thesis element")
    if value is None:
        return {}
    _object(value, where, {"passages", "documents", "thesis"})
    quotes = {}
    _check(isinstance(value["passages"], list), f"{where}.passages", "expected a list")
    for number, item in enumerate(value["passages"]):
        at = f"{where}.passages[{number}]"
        _object(item, at, {"ref", "source", "location", "quote"})
        _text(item["ref"], f"{at}.ref")
        _ident(item["source"], f"{at}.source")
        _check(isinstance(item["location"], dict) and bool(item["location"]), f"{at}.location", "expected an object")
        _text(item["quote"], f"{at}.quote")
        quotes[item["ref"]] = item["quote"]
    _check(isinstance(value["documents"], list), f"{where}.documents", "expected a list")
    for number, item in enumerate(value["documents"]):
        at = f"{where}.documents[{number}]"
        _object(item, at, {"ref", "acquisition"})
        _check(isinstance(item["ref"], str) and item["ref"].partition(":")[0] in ("copper", "fcx"), f"{at}.ref",
               "expected a copper: or fcx: reference")
        _acquisition(item["acquisition"], f"{at}.acquisition", item["ref"].partition(":")[0])
    thesis = _object(value["thesis"], f"{where}.thesis", {"id", "version", "sha256"})
    _check(thesis["id"] == "copper", f"{where}.thesis.id", "expected copper")
    _count(thesis["version"], f"{where}.thesis.version")
    _digest(thesis["sha256"], f"{where}.thesis.sha256")
    return quotes


def _watch(value: object, watch: list[str], where: str) -> None:
    _check(isinstance(value, list) and len(value) == len(watch), where, "expected one entry per watched source")
    for number, (item, source) in enumerate(zip(value, watch)):
        at = f"{where}[{number}]"
        _object(item, at, {"source", "ids"})
        _check(item["source"] == source, f"{at}.source", "differs from the chain's watch, in its order")
        ids = item["ids"]
        _check(isinstance(ids, list) and all(isinstance(ident, str) and bool(ident) for ident in ids) and
               ids == sorted(set(ids)), f"{at}.ids", "expected sorted entry ids, each once")


def _check_pin(pin: object, raw: dict, where: str, base: str) -> None:
    _check(pin is not None, where, "a published version holds its pin")
    context = raw["chain_version"] == CHAIN_VERSION
    _object(pin, where, PIN_FIELDS + (("context",) if context else ()))
    links = raw["links"]
    texts = _event(pin, links[0], raw["domain"], f"{where}.event")
    run = overlap(links[0]["label"], texts) if texts else None
    _check(run is None, f"{base}.links[0].label", f"repeats six words of the pinned title or excerpt: {run!r}")
    _snapshot(pin["snapshot"], links, f"{where}.snapshot")
    _cited(pin["cited"], links, f"{where}.cited", base)
    if context:
        _context(pin["context"], links, f"{where}.context", base)
    quotes = _copper(pin["copper"], links, f"{where}.copper")
    for number, link in enumerate(links):
        if link["kind"] == "stated":
            quote = quotes.get(link["passage"])
            _check(quote is not None, f"{base}.links[{number}].passage", "is not among the pinned passages")
            run = overlap(link["label"], [quote])
            _check(run is None, f"{base}.links[{number}].label", f"repeats six words of its quote: {run!r}")
    _watch(pin["watch"], raw["watch"], f"{where}.watch")


def check_version(raw: object, chain_id: str, number: int, where: str) -> dict:
    """The version if every field and rule of its own file and pin holds (the module docstring: no content is read);
    otherwise ChainRefused(500, "<place>: <rule>")."""
    _object(raw, where, FIELDS)
    _check(raw["chain_version"] in CHAIN_VERSIONS, f"{where}.chain_version",
           f"expected {EARLIER_VERSION} or {CHAIN_VERSION}")
    _check(raw["id"] == chain_id, f"{where}.id", f"expected {chain_id}")
    _check(raw["version"] == number and type(raw["version"]) is int, f"{where}.version", f"expected {number}")
    _check(raw["previous_version"] == (number - 1 or None) and type(raw["previous_version"]) in (int, type(None)),
           f"{where}.previous_version", f"expected {number - 1 or None}")
    _owned_text(raw["title"], f"{where}.title", MAX_TITLE)
    _check(isinstance(raw["domain"], str) and raw["domain"] in DOMAIN_EVENT, f"{where}.domain", "expected fuels or metals")
    horizon = _object(raw["horizon"], f"{where}.horizon", {"days"})
    _check(type(horizon["days"]) is int and 1 <= horizon["days"] <= MAX_DAYS, f"{where}.horizon.days",
           f"expected a whole number of days from 1 to {MAX_DAYS}")
    watch = raw["watch"]
    _check(isinstance(watch, list) and len(watch) <= MAX_WATCH and len(set(map(str, watch))) == len(watch) and
           all(isinstance(key, str) and key in event_inbox.SOURCES for key in watch), f"{where}.watch",
           f"expected at most {MAX_WATCH} listed Inbox sources, each once")
    check_links(raw["links"], f"{where}.links", raw["domain"])
    _check_pin(raw["pin"], raw, f"{where}.pin", where)
    change = raw["change"]
    if number == 1:
        _check(change is None, f"{where}.change", "expected null in version 1")
    else:
        _object(change, f"{where}.change", {"answers_review", "note"})
        if change["answers_review"] is not None:
            _digest(change["answers_review"], f"{where}.change.answers_review")
        _owned_text(change["note"], f"{where}.change.note", MAX_NOTE)
    provenance = _object(raw["provenance"], f"{where}.provenance", {"prepared_by", "ai_assisted", "research_use"})
    _text(provenance["prepared_by"], f"{where}.provenance.prepared_by")
    _check(provenance["ai_assisted"] is True, f"{where}.provenance.ai_assisted", "expected true")
    _check(provenance["research_use"] == "excluded", f"{where}.provenance.research_use", 'expected "excluded"')
    return raw


def _load_one(sub: Path) -> dict:
    chain_id = sub.name
    what = f"chains/{chain_id}"
    _ident(chain_id, what)
    index = _index(sub, INDEX_VERSION, chain_id, what)
    versions = []
    for entry in index["versions"]:
        loaded = check_version(_version_file(sub, entry, what), chain_id, entry["version"],
                               f"{what}/{entry['file']}")
        versions.append(dict(loaded, sha256=entry["sha256"], published_on=entry["published_on"]))
    return {"id": chain_id, "versions": versions}


def load_chains(folder: Path) -> tuple[dict[str, dict], dict[str, str]]:
    """(chains by id, each {"id", "versions": [version + "sha256" + "published_on"]}; refused chains by id, message).
    Only the chains' own files are read, never the fuels or metals content. An OSError reading the folder or a chain's
    files is raised."""
    folder = Path(folder)
    chains: dict[str, dict] = {}
    refused: dict[str, str] = {}
    if not folder.is_dir():
        return chains, refused
    for sub in sorted(path for path in folder.iterdir() if path.is_dir()):
        try:
            chains[sub.name] = _load_one(sub)
        except ChainRefused as problem:
            refused[sub.name] = problem.message
    return chains, refused
