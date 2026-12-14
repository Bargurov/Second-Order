"""The served shapes of a general chain (chain-view-0.1): its links, its exposures for the reading form, its bases, its
approval and the owner's records, as the page reads them. Shapes only: every function here is pure over what
chain_view read (the version, chain_compare.held_now, the fuels items, the filled figures); nothing here reads, writes
or fetches.

Every link shows what it rests on (a fixed sentence and the state of its basis now), what it assumes and what is
missing, in that order and never left out: NOTHING_NAMED stands where nothing is. The source's words (an entry's title
and excerpt, a passage's quote), the assistant's conditional text and the computed figures stay in their own fields.
A stated quote is shown only while its document verifies against its pinned acquisition (a later acquisition whose
pinned copy still verifies keeps it shown) and the passage is found where cited, unchanged; a computed figure only
while its snapshot is held and verifies. A withheld field is null, never left out.

What a link shows beside its cited words (a fuels driver's "changes when" lines; a sector party's sentence that holds
its claim, the channel's lag and whether it is sourced) comes from the pin of an event-chain-0.3 version, in every
state and whether or not the item can be read now, never from the content held now. An event-chain-0.2 version pins
none of it, so it shows none of it and says so (DRIVER_NOT_PINNED, SECTOR_NOT_PINNED).

Pinned and current (the owner's decision of 2026-11-16). A fuels item's title, author, review state and sources are
read from the content held now and served only under a mechanism's or sector exposure's `current` ({"title", "author",
"review", "sources"}; null for a metals mechanism, for an item that cannot be read now, and for a company or
thesis-element exposure), and named in Rests on only by the last sentence, which says it is current and outside the
approved basis (CURRENT_ITEM). Anything under `current` is live and never part of the basis or an approval; nothing else
those links show is read from the content's items. The reasons that name an item's title (CITED_CHANGED,
CONTEXT_CHANGED) are statements about now."""
from dataclasses import dataclass

from . import event_inbox
from .chain_compare import (CITED_CHANGED, CONTENT_UNREADABLE, ENTRY_ARCHIVE_UNREADABLE, ENTRY_DIFFERS, ENTRY_LATER,
                            ENTRY_NOT_HELD, METALS_UNREADABLE, context_changed)
from .chain_copper import COPPER_UNREADABLE, NEWER_DOCUMENT
from .chain_links import pins_context
from .event_chain_evidence import ITEM_REASONS, TARGET_REASONS
from .event_chain_view import CHANGED, GONE, NOT_FOUND, WITHHELD, _what, _where

NOTHING_NAMED = "Nothing named"
EVENT_ASSUMES = ["That the excerpt represents the entry; an account of a cause in it is the source's, not the chain's.",
                 "The feed's timestamp is not a verified publication time."]
REGISTER_ASSUMES = ["Nothing beyond the document's own statement; the chain adds no account of a cause."]
STATED_ASSUMES = ["The passage is the document's own account; a plan it states is not an outcome."]
COMPUTED_ASSUMES = ["An accounting split, not a cause.", "One chosen benchmark, gross of every cost.",
                    "The window is the snapshot's, not the event's."]
LAG = "Lag, for the channel as a whole, {sourced}: {lag}"
CHANGES_WHEN, FLIPS_WHEN = "Changes when: ", "Flips when: "  # A condition under Assumes, never a premise (spec 5.2).
ENTRY_RESTS = ("The Inbox entry, pinned at version {version} of {versions} and first seen here on {day}: feed "
               "metadata, bound by its content SHA-256.")
ENTRY_STATES = {"same": "The entry held now is that version.",
                "left_feed": "The entry held now is that version; it has left its feed and stays in the local archive."}
UNNUMBERED = "This machine cannot number the entry's versions now."
REGISTER_RESTS = "The register event {ref}, which the register dates {when}, and its passage in {document}, {where}."
REGISTER_ONLY = "The register event {ref}, which the register dates {when}."
NOT_PINNED = "Withheld: this version does not pin the passage {ref}, so its wording and place are not checked"
STATED_RESTS = "A passage of {document}, {where}, checked against the document's pinned acquisition."
PASSAGE_SAME = "Its wording and place are as pinned, and the document matches its pinned acquisition."
COMPUTED_RESTS = ("One verified fuels snapshot, filled by code with the engines {crack} and {situation}; the snapshot "
                  "this version was pinned on is with the bases.")
FILLED = "Filled from the latest verified snapshot."
DRIVER_RESTS = "One line of a fuels driver's direction, as pinned. Its cited sources are not retained documents."
CHANNEL_RESTS = "One of a fuels channel's second-order lines, as pinned. Its cited sources are not retained documents."
METALS_RESTS = "The entry {ref} of the metals mechanism list, as pinned."
ITEM_UNREAD = "The item {ref}, as pinned; its content cannot be read now."
SECTOR_RESTS = ("The claim from a fuels channel's effect text, its lag and the lines chosen from what flips it, as "
                "pinned.")
SECTOR_RESTS_UNPINNED = ("The claim from a fuels channel's effect text and the lines chosen from what flips it, as "
                         "pinned.")  # event-chain-0.2, which pins no lag (SECTOR_NOT_PINNED).
CURRENT_ITEM = 'Shown as the content holds it now, outside the approved basis: "{title}", {author}, {review}.'
COMPANY_RESTS = "The company's own passage at step {step}."
THESIS_RESTS = "The {kind} {id} of the copper thesis, version {version}."
THESIS_AVAILABLE = "The element is in the thesis's latest published version and its sources verify."
CITED_SAME = "Same as when pinned."
DRIVER_NOT_PINNED = "This version does not pin what changes the driver, so it is not shown."
SECTOR_NOT_PINNED = ("This version does not pin the channel's lag or the sentence that holds the claim, so they are not "
                     "shown.")
GAP_RESTS = "None: this line is the gap itself."
SHOWN = ("verified", "superseded")  # Document states under which a passage's quote may be shown.


@dataclass(frozen=True)
class Held:
    """What chain_view read for the latest version of one chain, which its links are shaped from."""
    version: dict  # the latest version, with its sha256 and published_on
    now: dict  # chain_compare.held_now of that version
    horizon: dict  # chain_pin.horizon
    items: dict  # each fuels reference -> {"item", "title", "author", "review"}; all None when it cannot be read
    sides: dict  # each computed link id -> {"then": side, "now": side}
    change: dict | None  # fuels_changes.compare_snapshots of Then's and Now's snapshots, when both are held and differ


def _sentence(text: str) -> str:
    return text if text.endswith(".") else text + "."


def _base(link: dict, step: int, label: str | None, rests: list[str], state: str, assumes: list[str],
          missing: list[str]) -> dict:
    return {"id": link["id"], "kind": link["kind"], "step": step, "label": label,
            "rests_on": {"text": " ".join(rests), "state": state}, "assumes": assumes or [NOTHING_NAMED],
            "missing": missing}


def _missing(links: list[dict], ident: str) -> list[str]:
    return [link["text"] for link in links if link["kind"] == "not_held" and link["for"] == ident] or [NOTHING_NAMED]


def _words(version: dict, ident: str) -> list[str]:
    """The words the pin holds for a mechanism or sector exposure: every loaded pin holds them (chain_schema)."""
    return next(item["words"] for item in version["pin"]["cited"] if item["link"] == ident)


def _context(version: dict, ident: str) -> dict | None:
    """What the pin holds of what a link shows beside its cited words, or None: an event-chain-0.3 pin holds it for
    every link that pins_context (chain_schema), an event-chain-0.2 pin for none."""
    return next((item for item in version["pin"].get("context", []) if item["link"] == ident), None)


def passage(ref: str, version: dict, copper: dict) -> dict:
    """{"quote", "where", "problem", "state", "document", "superseded"} of a pinned passage against the live copper
    records (held_now's copper part, which every version citing a passage pins): the quote only while it may be shown,
    else null with the reason."""
    pinned = next((item for item in version["pin"]["copper"]["passages"] if item["ref"] == ref), None)
    if pinned is None:  # A register passage cut from a hand-edited pin: the loader checks the stated passages only.
        return {"quote": None, "where": None, "problem": NOT_PINNED.format(ref=ref), "state": "not_pinned",
                "document": None, "superseded": False}
    document = f"{ref.partition(':')[0]}:{pinned['source']}"
    found = {"quote": None, "where": _where(ref, pinned["location"]), "problem": None, "state": "unreadable",
             "document": document, "superseded": False}
    if "problem" in copper:
        return {**found, "problem": COPPER_UNREADABLE}
    current = copper["passages"].get(ref)
    where = _where(ref, (current or pinned)["location"])
    held = copper["document_states"].get(document, {"state": "missing"})["state"]
    found.update(where=where, state=held, superseded=held == "superseded")
    if held not in SHOWN:
        return {**found, "problem": WITHHELD.get(held, WITHHELD["missing"]).format(name=document)}
    if copper["quote_states"].get(ref) == "not_found":
        return {**found, "state": "not_found", "problem": NOT_FOUND.format(ref=ref, where=where)}
    if current is None:
        return {**found, "state": "record_gone", "problem": GONE.format(ref=ref)}
    if current != pinned:
        what, verb = _what(pinned, current)
        return {**found, "state": "record_changed", "problem": CHANGED.format(ref=ref, what=what, verb=verb)}
    return {**found, "state": "verified", "quote": current["quote"]}


def _passage_says(found: dict) -> list[str]:
    if found["state"] != "verified":
        return [_sentence(found["problem"])]
    return [PASSAGE_SAME] + ([_sentence(NEWER_DOCUMENT.format(ref=found["document"]))] if found["superseded"] else [])


def _inbox_event(link: dict, held: Held, step: int, missing: list[str]) -> dict:
    pinned, entry = held.version["pin"]["event"], held.now["entry"]
    says = ENTRY_RESTS.format(version=pinned["version"], versions=pinned["versions"], day=held.horizon["from"])
    if entry is None:  # Shown from the pin: not held, or out of its feed while its archive cannot be read.
        unread = held.now["entry_archive"] == "unreadable"
        state = "archive_unreadable" if unread else "not_held"
        shown, numbers = pinned, (pinned["version"], pinned["versions"])
        sentences = [_sentence(ENTRY_ARCHIVE_UNREADABLE if unread else ENTRY_NOT_HELD)]
    else:
        shown, numbers = entry, (entry["version"], entry["versions"] if entry["version"] is not None else None)
        if entry["content_sha256"] == pinned["content_sha256"]:
            state = "same" if entry["location"] == "current" else "left_feed"
            sentences = [ENTRY_STATES[state]] + ([UNNUMBERED] if entry["version"] is None else [])
        elif entry["version"] is None:
            state, sentences = "differs", [_sentence(ENTRY_DIFFERS)]
        else:
            state = "later"
            sentences = [_sentence(ENTRY_LATER.format(version=entry["version"], versions=entry["versions"]))]
    return {**_base(link, step, link["label"], [says, *sentences], state, list(EVENT_ASSUMES), missing),
            "ref": link["ref"], "title": shown["title"], "excerpt": shown["excerpt"], "link": shown["link"],
            "feed_timestamp_raw": shown["feed_timestamp_raw"], "version": numbers[0], "versions": numbers[1],
            "state": state,
            "pinned": {key: pinned[key] for key in ("title", "excerpt", "link")} if state in ("later", "differs")
            else None}


def _register_event(link: dict, held: Held, step: int, missing: list[str]) -> dict:
    pinned, copper = held.version["pin"]["event"], held.now["copper"]
    found = passage(pinned["passage"], held.version, copper)
    if found["document"] is None:
        says = REGISTER_ONLY.format(ref=pinned["passage"], when=pinned["when"])
    else:
        says = REGISTER_RESTS.format(ref=pinned["passage"], when=pinned["when"], document=found["document"],
                                     where=found["where"])
    title, sentences, state, event_state = pinned["event_kind"], _passage_says(found), found["state"], "unreadable"
    if "problem" not in copper:
        current = copper["event"]
        if current is None:
            event_state, state = "gone", "gone"
            sentences = [_sentence(ITEM_REASONS["event", "gone"].format(ref=pinned["passage"]))]
        elif (current["passage"], current["kind"], current["when"]) != \
                (pinned["passage"], pinned["event_kind"], pinned["when"]):
            event_state, state, title = "changed", "changed", current["kind"]
            sentences = [_sentence(ITEM_REASONS["event", "changed"].format(ref=pinned["passage"]))]
        else:
            event_state = "same"
    quote = next((item["quote"] for item in held.version["pin"]["copper"]["passages"]
                  if item["ref"] == pinned["passage"]), None)
    return {**_base(link, step, link["label"], [says, *sentences], state, list(REGISTER_ASSUMES), missing),
            "ref": link["ref"], "title": title, "excerpt": found["quote"], "link": None, "feed_timestamp_raw": None,
            "version": None, "versions": None, "state": event_state,
            "pinned": {"title": pinned["event_kind"], "excerpt": quote if found["state"] in SHOWN else None,
                       "link": None} if event_state in ("changed", "gone") else None}


def _stated(link: dict, held: Held, step: int, missing: list[str]) -> dict:
    found = passage(link["passage"], held.version, held.now["copper"])
    says = STATED_RESTS.format(document=found["document"], where=found["where"])
    return {**_base(link, step, link["label"], [says, *_passage_says(found)], found["state"], list(STATED_ASSUMES),
                    missing),
            "passage": link["passage"], "quote": found["quote"], "where": found["where"], "problem": found["problem"]}


def _computed(link: dict, held: Held, step: int, missing: list[str]) -> dict:
    sides = held.sides[link["id"]]
    engines = held.version["pin"]["snapshot"]["engines"]
    filled = sides["now"]["text"] is not None
    says = [COMPUTED_RESTS.format(crack=engines["crack"], situation=engines["situation"]),
            FILLED if filled else _sentence(sides["now"]["problem"])]
    return {**_base(link, step, link["label"], says, "filled" if filled else "withheld", list(COMPUTED_ASSUMES),
                    missing),
            "then": dict(sides["then"]), "now": dict(sides["now"]), "change": held.change}


def _current(info: dict) -> dict | None:
    """{"title", "author", "review", "sources"} of a fuels item as the content holds it now, or None when it cannot be
    read now: served apart from the pin, never part of the basis."""
    if info["item"] is None:
        return None
    return {"title": info["title"], "author": info["author"], "review": dict(info["review"]),
            "sources": [dict(source) for source in info["item"]["sources"]]}


def _current_says(current: dict | None) -> list[str]:
    """The sentence that names the item as current, outside the approved basis; none when it cannot be read now."""
    if current is None:
        return []
    review = current["review"]
    words = review["state"] if review["reviewed_on"] is None else f"{review['state']} on {review['reviewed_on']}"
    return [CURRENT_ITEM.format(title=current["title"], author=current["author"], review=words)]


def _cited_says(link: dict, held: Held, step: int, metals: bool) -> tuple[str, str]:
    """The state of the words a mechanism or sector exposure cites, which every pin holds (chain_schema), and its
    sentence."""
    state = held.now["cited"][link["id"]]
    if state == "same":
        return state, CITED_SAME
    if state == "changed":
        return state, _sentence(CITED_CHANGED.format(step=step, title=held.now["cited_titles"][link["id"]]))
    if state == "context_changed":
        return state, _sentence(context_changed(step, held.now["cited_titles"][link["id"]],
                                                held.now["context_changes"][link["id"]]))
    return state, _sentence(METALS_UNREADABLE if metals else CONTENT_UNREADABLE)


def _mechanism(link: dict, held: Held, step: int, missing: list[str]) -> dict:
    ref = link["ref"]
    metals = ref.startswith("metals:")
    state, sentence = _cited_says(link, held, step, metals)
    current = None if metals else _current(held.items[ref])
    if metals:
        says = METALS_RESTS.format(ref=ref)
    elif current is None:
        says = ITEM_UNREAD.format(ref=ref)
    else:
        says = DRIVER_RESTS if ref.startswith("drivers:") else CHANNEL_RESTS
    pinned = _context(held.version, link["id"])  # A driver's "changes when" lines, as pinned (event-chain-0.3).
    assumes = [CHANGES_WHEN + line for line in (pinned["changes_when"] if pinned is not None else [])] + \
        list(link["assumes"])
    rests = [says, sentence] + ([DRIVER_NOT_PINNED] if pinned is None and pins_context(link) else []) + \
        _current_says(current)
    words = _words(held.version, link["id"])
    return {**_base(link, step, None, rests, state, assumes, missing),
            "role": link["role"], "ref": ref, "words": words[0], "current": current,
            "bears_on": list(link["bears_on"])}


def _exposure(link: dict, held: Held, step: int, missing: list[str], served: dict, steps: dict) -> dict:
    claim = sentence = lag = current = None
    conditions, assumes = [], list(link["assumes"])
    if link["of"] == "sector":
        state, cited = _cited_says(link, held, step, False)
        current = _current(held.items[link["claim"]["ref"]])
        words = _words(held.version, link["id"])
        claim, conditions = words[0], words[1:]
        pinned, lags = _context(held.version, link["id"]), []
        if pinned is not None:  # The sentence, the lag and its attribution as pinned (event-chain-0.3), in every state.
            sentence, lag = pinned["sentence"], {"text": pinned["lag"], "sourced": pinned["lag_sourced"]}
            lags = [LAG.format(sourced="sourced" if pinned["lag_sourced"] else "not sourced", lag=pinned["lag"])]
        if current is not None:
            says = SECTOR_RESTS if pinned is not None else SECTOR_RESTS_UNPINNED
        else:
            says = ITEM_UNREAD.format(ref=link["claim"]["ref"])
        assumes = [FLIPS_WHEN + line for line in conditions] + lags + assumes
        rests = [says, cited] + ([SECTOR_NOT_PINNED] if pinned is None else []) + _current_says(current)
    elif link["of"] == "company":
        stated = served[link["claim"]["link"]]
        claim, state = stated["quote"], stated["rests_on"]["state"]
        rests = [COMPANY_RESTS.format(step=steps[stated["id"]]),
                 PASSAGE_SAME if stated["problem"] is None else _sentence(stated["problem"])]
    else:
        copper, pinned = held.now["copper"], held.version["pin"]["copper"]["thesis"]
        target = link["claim"]
        if "problem" in copper:
            state, version, sentences = "unreadable", pinned["version"], [_sentence(COPPER_UNREADABLE)]
        else:
            element = copper["target"]["element"]
            state, version = copper["target"]["state"], copper["thesis"]["version"] or pinned["version"]
            sentences = [THESIS_AVAILABLE if state == "available" else _sentence(TARGET_REASONS[state][1])]
            if element is not None:
                claim, sentence = element["title"], (element.get("statement") or {}).get("text")
        rests = [THESIS_RESTS.format(kind=target["kind"], id=target["id"], version=version), *sentences]
    return {**_base(link, step, link["name"], rests, state, assumes, missing),
            "of": link["of"], "name": link["name"], "claim": claim, "sentence": sentence, "conditions": conditions,
            "lag": lag, "current": current}


def _not_held(link: dict, step: int, missing: list[str]) -> dict:
    return {**_base(link, step, None, [GAP_RESTS], "gap", [], missing), "text": link["text"], "for": link["for"]}


def links(held: Held) -> list[dict]:
    """Every link of the version as served, in its order, each with its step number (its position)."""
    version_links = held.version["links"]
    steps = {link["id"]: step for step, link in enumerate(version_links, start=1)}
    served: dict[str, dict] = {}
    for step, link in enumerate(version_links, start=1):
        kind, missing = link["kind"], _missing(version_links, link["id"])
        if kind == "event":
            shaped = (_inbox_event if held.version["pin"]["event"]["kind"] == "inbox" else _register_event)(
                link, held, step, missing)
        elif kind == "stated":
            shaped = _stated(link, held, step, missing)
        elif kind == "computed":
            shaped = _computed(link, held, step, missing)
        elif kind == "mechanism":
            shaped = _mechanism(link, held, step, missing)
        elif kind == "exposure":
            shaped = _exposure(link, held, step, missing, served, steps)
        else:
            shaped = _not_held(link, step, missing)
        served[link["id"]] = shaped
    return list(served.values())


def exposures(version: dict, served: list[dict]) -> list[dict]:
    """The exposures as the reading form shows them: each party's claim in its sentence, the main mechanisms that bear
    on it, only the offsetting mechanisms whose bears_on names it, its conditions and what is missing."""
    by_id = {link["id"]: link for link in served}
    mechanisms = [link for link in version["links"] if link["kind"] == "mechanism"]
    found = []
    for link in version["links"]:
        if link["kind"] != "exposure":
            continue
        shown = by_id[link["id"]]
        found.append({"id": link["id"], "name": link["name"], "claim": shown["claim"], "sentence": shown["sentence"],
                      "main": [item["id"] for item in mechanisms
                               if item["role"] == "main" and link["id"] in item["bears_on"]],
                      "offsets": [item["id"] for item in mechanisms
                                  if item["role"] == "offsetting" and link["id"] in item["bears_on"]],
                      "conditions": list(shown["conditions"]), "missing": list(shown["missing"])})
    return found


def basis(held: dict, snapshot: dict | None, saved_at: str | None) -> dict:
    """A chain_basis basis as the page shows it: the snapshot ({"id", "retrieved_on", "through"}, given by the caller),
    the entry's version, the documents, the thesis, each watched source with the number of entries it held (null when
    its archive could not be read) and when the basis was saved (null for the pinned and the held-now basis)."""
    entry = held["entry"]
    return {"snapshot": None if snapshot is None else dict(snapshot),
            "entry": None if entry is None else {"version": entry["version"], "versions": entry["versions"]},
            "documents": [dict(item) for item in held["documents"]],
            "thesis": None if held["thesis"] is None else dict(held["thesis"]),
            "watch": [{"source": item["source"], "label": event_inbox.SOURCES[item["source"]].label,
                       "count": None if item["ids"] is None else len(item["ids"])} for item in held["watch"]],
            "saved_at": saved_at}


def approval(state: str | None, review: dict | None) -> dict:
    """{"state", "review_id", "saved_at", "notes", "account"}: the approval and the review it comes from, if any."""
    if review is None:
        return {"state": state, "review_id": None, "saved_at": None, "notes": None, "account": None}
    return {"state": state, "review_id": review["review_id"], "saved_at": review["saved_at"], "notes": review["notes"],
            "account": dict(review["account"])}


def review_record(record: dict, state: str) -> dict:
    return {**{key: record[key] for key in ("review_id", "parent_review_id", "sequence", "status", "notes",
                                            "saved_at", "pin_sha256")},
            "account": dict(record["account"]), "chain": dict(record["chain"]), "state": state}


def reading_record(record: dict, state: str, seen: dict, line: str, mask_reason: str | None) -> dict:
    """A reading as served: its line (masked while what it saw does not verify now), its judgments, what it saw (a
    served basis) and its state, "current" or "earlier_basis"."""
    return {**{key: record[key] for key in ("reading_id", "parent_reading_id", "sequence", "approval_id", "basis_id",
                                            "saved_at")},
            "account": dict(record["account"]), "chain": dict(record["chain"]), "horizon": dict(record["horizon"]),
            "judgments": {ident: dict(pair) for ident, pair in record["judgments"].items()}, "line": line,
            "masked": mask_reason is not None, "mask_reason": mask_reason, "seen": seen, "state": state}
