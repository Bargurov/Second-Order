"""The links of a general chain (event-chain-0.2 and 0.3): each kind's exact fields, the rules between links, and the
rules against the fuels or metals content a link cites.

Two checks, kept apart. check_links is what loading checks (chain_schema): the links' own fields, kinds, order, ids,
roles, bears_on, Assumes lines, labels, computed text and not-held text, each reference's form, and the form of what a
link cites (a fuels mechanism's line is text, a metals mechanism's is null; a sector claim is a transmission: reference
and at least MIN_CLAIM_WORDS words; its conditions are distinct lines). It reads no content, so a change in the content
never refuses a chain. check_content is the rule against the content as held now: a mechanism's item is held and still
has its line (a metals entry is held), and a sector claim's channel is held, its effect text still holds the claim word
for word and its flips_when still holds each condition. The pin (chain_pin) runs both, so nothing is pinned that the
content does not hold; the comparison (chain_compare) reads cited_content per link, so a line changed since the pin is
Evidence changed. A refusal is ChainRefused(500, "<place>: <rule>") naming the place, never the value. A direction of
effect comes only from content: a sector claim is a word-for-word piece of the channel's effect text.

Beside its cited words a link may show more of its item (pins_context): a fuels driver's mechanism shows the driver's
"changes when" lines, a sector exposure the sentence of the effect text that holds its claim, the channel's lag and
whether the lag is sourced. context_of reads them from the content; an event-chain-0.3 pin holds them as they were
pinned (chain_pin), and the comparison reads them again (chain_compare). Reads only.
"""
import re

from . import event_inbox
from .chain_refs import Refs, sentence_of
from .event_chain_schema import (ChainRefused, MAX_LABEL, MAX_MECHANISM, REF, _check, _ident, _object, _owned_text)
from .event_chain_text import one_line
from .fuels_notes import check_analysis_prose
from .fuels_sources import FuelsRefused

LINK_KINDS = ("event", "stated", "computed", "mechanism", "exposure", "not_held")
ROLES = ("main", "offsetting", "alternative")
EXPOSURE_KINDS = ("sector", "company", "thesis_element")
INBOX_REF = re.compile(r"inbox:([a-z0-9]+(?:-[a-z0-9]+)*:[0-9a-f]{20})")
MECHANISM_REF = re.compile(r"(drivers|transmission):[a-z][a-z0-9_]{0,40}|metals:[a-z0-9]+(?:-[a-z0-9]+)*")
FIELDS = {
    "event": {"id", "kind", "ref", "label"},
    "stated": {"id", "kind", "passage", "label"},
    "computed": {"id", "kind", "source", "text", "label"},
    "mechanism": {"id", "kind", "role", "ref", "line", "bears_on", "assumes"},
    "exposure": {"id", "kind", "of", "name", "claim", "conditions", "assumes"},
    "not_held": {"id", "kind", "text", "for"},
}
MAX_COMPUTED, MAX_NOT_HELD, MIN_CLAIM_WORDS = 420, 240, 4
CONTEXT_FIELDS = ("changes_when", "lag", "lag_sourced", "sentence")  # The order a change in them is named in.
HELD_OPENINGS = ("Not held: ", "No retained source states ")


def _rank(link: dict) -> int:
    kind = link["kind"]
    if kind == "mechanism":
        return 3 + ROLES.index(link["role"])
    return {"event": 0, "stated": 1, "computed": 2, "exposure": 6, "not_held": 7}[kind]


def _list(value: object, where: str) -> list:
    _check(isinstance(value, list), where, "expected a list")
    return value


def _assumes(value: object, where: str) -> None:
    for number, line in enumerate(_list(value, where)):
        _owned_text(line, f"{where}[{number}]", MAX_MECHANISM)
        _check(line.startswith("Assumes "), f"{where}[{number}]", 'expected to start "Assumes "')


def _event(link: dict, at: str, domain: str) -> None:
    ref = link["ref"]
    if domain == "fuels":
        found = INBOX_REF.fullmatch(ref) if isinstance(ref, str) else None
        _check(found is not None and found.group(1).rsplit(":", 1)[0] in event_inbox.SOURCES, f"{at}.ref",
               "expected an inbox: reference to an entry of a listed source")
    else:
        _check(isinstance(ref, str) and bool(REF.fullmatch(ref)) and ref.startswith("copper:"), f"{at}.ref",
               "expected a copper: register reference")
    _owned_text(link["label"], f"{at}.label", MAX_LABEL)


def _stated(link: dict, at: str) -> None:
    passage = link["passage"]
    _check(isinstance(passage, str) and bool(REF.fullmatch(passage)), f"{at}.passage",
           "expected a copper: or fcx: reference")
    _owned_text(link["label"], f"{at}.label", MAX_LABEL)


def _computed(link: dict, at: str) -> None:
    _check(link["source"] == "fuels", f"{at}.source", 'expected "fuels"')
    _owned_text(link["label"], f"{at}.label", MAX_LABEL)
    _check(isinstance(link["text"], str) and one_line(link["text"]), f"{at}.text", "expected one line of text")
    try:
        check_analysis_prose(link["text"], MAX_COMPUTED, f"{at}.text")
    except FuelsRefused as refused:
        raise ChainRefused(refused.status, str(refused)) from None


def _mechanism(link: dict, at: str) -> None:
    _check(link["role"] in ROLES, f"{at}.role", "expected main, offsetting or alternative")
    ref = link["ref"]
    _check(isinstance(ref, str) and bool(MECHANISM_REF.fullmatch(ref)), f"{at}.ref",
           "expected a drivers:, transmission: or metals: reference")
    _list(link["bears_on"], f"{at}.bears_on")
    _assumes(link["assumes"], f"{at}.assumes")
    if ref.startswith("metals:"):
        _check(link["line"] is None, f"{at}.line", "expected null for a metals mechanism")
    else:
        _check(isinstance(link["line"], str) and bool(link["line"]), f"{at}.line", "expected a line of text")


def _word_edge(text: str, found: int, end: int) -> bool:
    return (found == 0 or not text[found - 1].isalnum()) and (end == len(text) or not text[end].isalnum())


def _in_words(text: str, claim: str) -> bool:
    found = text.find(claim)
    while found != -1:
        if _word_edge(text, found, found + len(claim)):
            return True
        found = text.find(claim, found + 1)
    return False


def _sector(link: dict, at: str) -> None:
    claim = _object(link["claim"], f"{at}.claim", {"ref", "text"})
    ref, text = claim["ref"], claim["text"]
    _check(isinstance(ref, str) and ref.startswith("transmission:") and bool(MECHANISM_REF.fullmatch(ref)),
           f"{at}.claim.ref", "expected a transmission: reference")
    _check(isinstance(text, str) and len(text.split()) >= MIN_CLAIM_WORDS and text == text.strip(), f"{at}.claim",
           "expected at least four words, without spaces around them")
    conditions = link["conditions"]
    _check(isinstance(conditions, list) and bool(conditions) and len(set(map(str, conditions))) == len(conditions) and
           all(isinstance(line, str) and bool(line) for line in conditions), f"{at}.conditions",
           "expected distinct lines, at least one")


def _exposure(link: dict, at: str, kinds: dict[str, dict]) -> None:
    _check(link["of"] in EXPOSURE_KINDS, f"{at}.of", "expected sector, company or thesis_element")
    _owned_text(link["name"], f"{at}.name", MAX_LABEL)
    _assumes(link["assumes"], f"{at}.assumes")
    if link["of"] == "sector":
        _sector(link, at)
        return
    _check(link["conditions"] == [], f"{at}.conditions", "expected none outside a sector exposure")
    if link["of"] == "company":
        claim = _object(link["claim"], f"{at}.claim", {"link"})
        stated = kinds.get(claim["link"]) if isinstance(claim["link"], str) else None
        _check(stated is not None and stated["kind"] == "stated" and stated["passage"].startswith("fcx:"),
               f"{at}.claim", 'expected the id of a stated link whose passage starts "fcx:"')
    else:
        claim = _object(link["claim"], f"{at}.claim", {"kind", "id"})
        _check(claim["kind"] in ("reason", "risk"), f"{at}.claim.kind", "expected reason or risk")
        _ident(claim["id"], f"{at}.claim.id")


def _not_held(link: dict, at: str) -> None:
    text = _owned_text(link["text"], f"{at}.text", MAX_NOT_HELD)
    _check(text.startswith(HELD_OPENINGS), f"{at}.text", 'expected to start "Not held: " or "No retained source states "')


def _bears_on(links: list[dict], where: str) -> None:
    """The mechanisms' bears_on against the kinds of the links they name, and every exposure reached by a main one."""
    kinds = {link["id"]: link["kind"] for link in links}
    reached: set = set()
    for number, link in enumerate(links):
        if link["kind"] != "mechanism":
            continue
        at = f"{where}[{number}].bears_on"
        named = link["bears_on"]
        allowed = ("computed", "stated") if link["role"] == "alternative" else ("exposure",)
        _check(bool(named) and len(set(map(str, named))) == len(named) and
               all(isinstance(ident, str) and kinds.get(ident) in allowed for ident in named), at,
               f"expected distinct ids of {' or '.join(allowed)} links, at least one")
        if link["role"] == "main":
            reached.update(named)
    for number, link in enumerate(links):
        if link["kind"] == "exposure":
            _check(link["id"] in reached, f"{where}[{number}]", "no main mechanism bears on this exposure")


def check_links(links: object, where: str, domain: str) -> list[dict]:
    """The links if each kind's fields and every rule between links hold; otherwise ChainRefused(500) naming the place.
    What loading checks: no content is read (check_content holds the rules against it)."""
    _check(domain in ("fuels", "metals"), f"{where}", "expected the domain fuels or metals")
    _check(isinstance(links, list) and bool(links), where, "expected a list of links")
    seen: dict[str, dict] = {}
    for number, link in enumerate(links):
        at = f"{where}[{number}]"
        _check(isinstance(link, dict) and link.get("kind") in LINK_KINDS, f"{at}.kind", "expected a listed kind")
        _object(link, at, FIELDS[link["kind"]])
        _ident(link["id"], f"{at}.id")
        _check(link["id"] not in seen, f"{at}.id", "repeats an earlier link's id")
        seen[link["id"]] = link
        if link["kind"] == "mechanism":
            _check(link["role"] in ROLES, f"{at}.role", "expected main, offsetting or alternative")
    _check(links[0]["kind"] == "event", f"{where}[0]", "the first link must be the event")
    rank = 0
    for number, link in enumerate(links):
        at = f"{where}[{number}]"
        _check(link["kind"] != "event" or number == 0, at, "expected exactly one event, first")
        _check(_rank(link) >= rank, at, "links come in the order event, stated, computed, mechanism, exposure, not held")
        rank = _rank(link)
    for number, link in enumerate(links):
        at = f"{where}[{number}]"
        kind = link["kind"]
        if kind == "event":
            _event(link, at, domain)
        elif kind == "stated":
            _stated(link, at)
        elif kind == "computed":
            _computed(link, at)
        elif kind == "mechanism":
            _mechanism(link, at)
        elif kind == "exposure":
            _exposure(link, at, seen)
        else:
            _not_held(link, at)
            target = link["for"]
            _check(target is None or (isinstance(target, str) and target in seen and target != link["id"]),
                   f"{at}.for", "expected null or the id of another link")
    _bears_on(links, where)
    # A register event's own passage is checked like a stated link's, through the copper projection, which reads the
    # thesis element (spec 5.4, 9.2).
    if links[0]["ref"].startswith("copper:") or any(link["kind"] == "stated" for link in links):
        elements = sum(1 for link in links if link["kind"] == "exposure" and link["of"] == "thesis_element")
        _check(elements == 1, where, "a register event or stated links need exactly one thesis_element exposure")
    return links


def cites_content(link: dict) -> bool:
    """Whether a link cites content words, which its version's pin holds: a mechanism or a sector exposure."""
    return link["kind"] == "mechanism" or (link["kind"] == "exposure" and link["of"] == "sector")


def mechanism_content(link: dict, at: str, refs: Refs) -> None:
    """A mechanism against the content held now: its metals entry is held, or its fuels item is held and still has its
    line among its direction (a driver) or second_order (a channel) lines. ChainRefused(500) naming the place
    otherwise, or Refs' own refusal when the content cannot be read."""
    ref = link["ref"]
    if ref.startswith("metals:"):
        _check(refs.metals_text(ref.split(":", 1)[1]) is not None, f"{at}.ref", "names a mechanism that is not held")
        return
    item = refs.item(ref)
    _check(item is not None, f"{at}.ref", "names an item that is not held")
    lines = item["direction"] if ref.startswith("drivers:") else item["second_order"]
    _check(link["line"] in lines, f"{at}.line", "expected a line of the item's direction or second_order")


def sector_content(link: dict, at: str, refs: Refs) -> None:
    """A sector exposure against the content held now: its channel is held, its effect text still holds the claim from
    word to word, and its flips_when still holds each condition. ChainRefused(500) naming the place otherwise, or Refs'
    own refusal when the content cannot be read."""
    item = refs.item(link["claim"]["ref"])
    _check(item is not None, f"{at}.claim.ref", "names a channel that is not held")
    _check(_in_words(item["effect_text"], link["claim"]["text"]), f"{at}.claim",
           "expected words of the channel's effect text, from word to word")
    _check(all(line in item["flips_when"] for line in link["conditions"]), f"{at}.conditions",
           "expected lines of the channel's flips_when")


def cited_content(link: dict, at: str, refs: Refs) -> None:
    """One link that cites content (cites_content) against the content held now: mechanism_content or sector_content.
    A link that cites none passes."""
    if link["kind"] == "mechanism":
        mechanism_content(link, at, refs)
    elif cites_content(link):
        sector_content(link, at, refs)


def check_content(links: list[dict], where: str, refs: Refs) -> list[dict]:
    """The links, which check_links accepted, if each that cites content still holds against the content held now
    (cited_content); otherwise ChainRefused(500) naming the place. The pin runs it; loading never does."""
    for number, link in enumerate(links):
        cited_content(link, f"{where}[{number}]", refs)
    return links


def cited_words(link: dict, refs: Refs) -> list[str]:
    """The content words a link cites, which a pin holds: a fuels line, a metals entry's text, a sector claim and its
    conditions; none for any other link."""
    if link["kind"] == "mechanism":
        if link["ref"].startswith("metals:"):
            return [refs.metals_text(link["ref"].split(":", 1)[1])]
        return [link["line"]]
    if link["kind"] == "exposure" and link["of"] == "sector":
        return [link["claim"]["text"], *link["conditions"]]
    return []


def pins_context(link: dict) -> bool:
    """Whether a version's pin (event-chain-0.3) holds what a link shows beside its cited words: a fuels driver's
    mechanism (the driver's "changes when" lines) or a sector exposure (its claim's sentence, the channel's lag and
    whether it is sourced). A channel's or a metals mechanism, and every other link, shows nothing beside them."""
    return ((link["kind"] == "mechanism" and link["ref"].startswith("drivers:"))
            or (link["kind"] == "exposure" and link["of"] == "sector"))


def context_of(link: dict, refs: Refs) -> dict:
    """What a link that pins_context shows beside its cited words, from the content held now, whose item it names must
    be held: a driver's {"link", "changes_when"}; a sector exposure's {"link", "sentence", "lag", "lag_sourced"}, the
    sentence being the one of the channel's effect text that holds the claim (chain_refs.sentence_of)."""
    if link["kind"] == "mechanism":
        return {"link": link["id"], "changes_when": list(refs.item(link["ref"])["changes_when"])}
    item = refs.item(link["claim"]["ref"])
    return {"link": link["id"], "sentence": sentence_of(item["effect_text"], link["claim"]["text"]),
            "lag": item["lag"], "lag_sourced": item["lag_sourced"]}
