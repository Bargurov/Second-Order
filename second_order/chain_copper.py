"""A general chain's copper records, through the copper chains' own evidence code (event_chain_evidence).

A general chain's register event, its stated links and its thesis-element exposure rest on the records the copper
chains read. projection() presents a version in the shape event_chain_evidence.live reads (event-chain-0.1: the event,
the stated steps, the target and no evidence). For a register event its own passage is the first stated step, so its
wording and location are pinned and checked like a stated link's. Every state is decided by event_chain_evidence's
verifiers; nothing here checks a document or a quote itself. Reads only.
"""
from .event_chain_evidence import (DOCUMENT_REASONS, ITEM_REASONS, THESIS_INDEX_REASON, Folders, _document_state, _event,
                                   live, verify_pinned)
from .event_chain_schema import THESIS, ChainRefused


def _element(links: list[dict]) -> dict | None:
    return next((link for link in links if link["kind"] == "exposure" and link["of"] == "thesis_element"), None)


def projection(version: dict) -> dict:
    """The 0.1-shaped chain event_chain_evidence.live reads: the event link's reference, the register event's passage
    (when the event is one) and the stated links' passages as stated steps in link order, the thesis-element exposure
    as the target (None without one), and no evidence."""
    links = version["links"]
    event = links[0]["ref"]
    passages = ([event] if event.startswith("copper:") else []) + \
        [link["passage"] for link in links if link["kind"] == "stated"]
    element = _element(links)
    return {"event": event, "steps": [{"kind": "stated", "passage": passage} for passage in passages],
            "target": None if element is None else {"kind": element["claim"]["kind"], "id": element["claim"]["id"]},
            "evidence": None}


def register_event(version: dict, copper: Folders) -> dict:
    """The pinned register event {"kind": "register", "passage", "event_kind", "when"} of a version whose event is a
    copper register reference. Raises ChainRefused(422) when the register does not hold it."""
    found = _event(projection(version), copper.metals)
    if found is None:
        raise ChainRefused(422, f"event: {version['links'][0]['ref']} is not a copper event on the register")
    return {"kind": "register", "passage": found["passage"], "event_kind": found["kind"], "when": found["when"]}


def pin_copper(version: dict, copper: Folders) -> dict:
    """The pin's copper part {"passages", "documents", "thesis"}, copied from the raw records as the copper chains' pin
    copies them (event_chain_evidence.pin, without its event and mechanism list, which a general chain pins apart).
    Raises ChainRefused(422) when the version has no thesis element, the thesis has no published version, or a cited
    record, the target element or a document's entry is not there."""
    chain = projection(version)
    target = chain["target"]
    if target is None:
        raise ChainRefused(422, "target: a chain citing copper records needs a thesis-element exposure")
    current = live(chain, copper)
    if current["thesis"]["version"] is None:
        raise ChainRefused(422, f"thesis: the {THESIS} thesis has no published version to pin on")
    for ref, item in current["passages"].items():
        if item is None:
            raise ChainRefused(422, f"passages: {ref} is not a record that can be read now")
    if current["target"]["element"] is None:
        raise ChainRefused(422, f"target: the {target['kind']} {target['id']} is not in the thesis's latest published "
                                "version")
    for ref, item in current["documents"].items():
        if item["acquisition"] is None:
            raise ChainRefused(422, f"documents: {ref} has no source entry that can be read now")
    return {"passages": list(current["passages"].values()),
            "documents": [{"ref": ref, "acquisition": item["acquisition"]}
                          for ref, item in sorted(current["documents"].items())],
            "thesis": {"id": THESIS, **current["thesis"]}}


COPPER_UNREADABLE = "The copper records cannot be read, so what this chain cites from them is not checked"
NEWER_DOCUMENT = "A later acquisition of {ref} is held; the pinned copy still verifies"
THESIS_NEWER = "The thesis has a newer published version ({latest}) holding the element than the one this chain was "                "pinned on ({pinned})"
NO_THESIS = "The thesis has no published version"
TARGET_MISSING = "The thesis element this chain rests on is not in the thesis's latest published version"
NOT_FOUND = "The passage {ref} is not found where it is cited"
TARGET_UNVERIFIED = ("The thesis element this chain rests on cannot be verified: a source of it is not on this machine "
                     "or differs from its acquisition record, or an item of it is not found where cited")


def document_states(version: dict, copper_now: dict, copper: Folders) -> dict[str, str]:
    """{pinned document ref: "verified" | "superseded" | "changed" | "missing" | "unreadable"}. "superseded": its source
    entry records a later acquisition and the pinned copy still verifies (verify_pinned); when it does not, the state is
    what verify_pinned found. A document the live records no longer name (its passage or the target element is gone) is
    checked through its pinned copy alone."""
    found = {}
    for document in version["pin"]["copper"]["documents"]:
        ref = document["ref"]
        current = copper_now["documents"].get(ref)
        state = _document_state(document, current) if current is not None else "superseded"
        if state == "superseded":
            checked = verify_pinned(document, copper)["state"]
            state = checked if checked != "verified" else "verified" if current is None else "superseded"
        found[ref] = state
    return found


def compare_copper(version: dict, copper_now: dict, copper: Folders) -> list[tuple[str, str]]:
    """(state, reason) pairs of the pinned copper records against ``copper_now`` (event_chain_evidence.live of the
    version's projection), in the order found. A passage or register event that changed or is gone is
    evidence_changed, as is a thesis index that differs from the pinned one at the same version. A quote not found
    where cited, a document that is missing, unreadable or changed, or a target element not in the latest thesis is
    cannot_verify. A document whose source entry records a later acquisition is newer_held when its pinned copy still
    verifies (verify_pinned), else cannot_verify; so is a newer thesis version that holds the element. Reads only."""
    pin = version["pin"]
    pinned = pin["copper"]
    found = []
    event = pin["event"]
    if event["kind"] == "register":
        now = copper_now["event"]
        held = None if now is None else {"passage": now["passage"], "event_kind": now["kind"], "when": now["when"]}
        if held != {key: event[key] for key in ("passage", "event_kind", "when")}:
            found.append(("evidence_changed", ITEM_REASONS["event", "gone" if now is None else "changed"]
                          .format(ref=event["passage"])))
    for item in pinned["passages"]:
        ref = item["ref"]
        quote = copper_now["quote_states"].get(ref)
        current = copper_now["passages"].get(ref)
        if quote != "unreadable" and current != item:
            found.append(("evidence_changed", ITEM_REASONS["passage", "gone" if current is None else "changed"]
                          .format(ref=ref)))
        elif quote == "not_found":
            found.append(("cannot_verify", NOT_FOUND.format(ref=ref)))
    for ref, state in document_states(version, copper_now, copper).items():
        if state == "superseded":
            found.append(("newer_held", NEWER_DOCUMENT.format(ref=ref)))
        elif state != "verified":
            found.append(("cannot_verify", DOCUMENT_REASONS[state].format(ref=ref)))
    latest, was = copper_now["thesis"], pinned["thesis"]
    if latest["version"] is None:
        found.append(("cannot_verify", NO_THESIS))
        return found
    if copper_now["target"]["element"] is None:
        found.append(("cannot_verify", TARGET_MISSING))
    elif copper_now["target"]["state"] in ("unavailable", "needs_revalidation"):
        found.append(("cannot_verify", TARGET_UNVERIFIED))
    if was["version"] < latest["version"]:
        if copper_now["target"]["element"] is not None:
            found.append(("newer_held", THESIS_NEWER.format(latest=latest["version"], pinned=was["version"])))
    elif (was["version"], was["sha256"]) != (latest["version"], latest["sha256"]):
        found.append(("evidence_changed", THESIS_INDEX_REASON))
    return found
