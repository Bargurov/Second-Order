"""What this machine holds now against a pinned general chain version, and the chain's state (spec 5.4, 5.6).

held_now() reads what the pin rests on as this machine holds it now: the entry at its latest held version, the verified
snapshots, whether each cited line or text is still held, the copper records (chain_copper) and the entries of each
watched source's archive. chain_state() compares that with the pin into one of four states with fixed reasons, listed
in the order cannot_verify, evidence_changed, newer_held. Additional data alone (new or revised prices, a later
acquisition of a document whose pinned copy still verifies, a newer thesis version holding the element) does not cancel
an approval: it is newer_held. A change in the evidence the version rests on is evidence_changed. What cannot be
checked is cannot_verify. A snapshot of the same data changes nothing. Reads only: nothing here writes, fetches or calls
a model.

Every check of a link against the fuels or metals content is made here (chain_links.cited_content), never at load:
chain_schema loads a chain from its own files and pin. A cited line, claim or condition the content no longer holds is
evidence_changed (CITED_CHANGED, with the history still reachable), and content that cannot be read makes each chain
that cites it cannot_verify (CONTENT_UNREADABLE, METALS_UNREADABLE). What an event-chain-0.3 link shows beside its cited
words (chain_links.pins_context: a driver's "changes when" lines, a sector claim's sentence, the channel's lag and
whether it is sourced) is pinned too: while the words are still held, a pinned value that differs from the content now
is evidence_changed as well (CONTEXT_CHANGED). An event-chain-0.2 version pins none of them, so they never change it.
"""
from pathlib import Path

from . import chain_copper, chain_links, event_inbox, event_links, fuels_changes, fuels_snapshots, inbox_archive
from .chain_links import cited_words
from .chain_pin import ChainFolders
from .chain_refs import Refs
from .event_chain_evidence import live
from .event_chain_schema import ChainRefused
from .metals_research import ResearchRefused
from .thesis_rules import ThesisRefused

ENTRY_NOT_HELD = "This machine does not hold the entry this chain starts from; it is shown from the chain's own pin"
ENTRY_ARCHIVE_UNREADABLE = ("The entry is not in its feed now and this source's archive cannot be read; it is shown "
                            "from the chain's own pin")
ENTRY_LATER = "The entry has a later version ({version} of {versions}) than the one this chain was pinned on"
SNAPSHOT_NOT_HELD = "The snapshot this version was pinned on is not on this machine, or the snapshots do not verify"
CITED_CHANGED = "The words step {step} cites are no longer in {title}"
CONTEXT_CHANGED = "What step {step} shows beside the words it cites is no longer as pinned in {title}: {what}"
CONTEXT_WORDS = {"changes_when": "what changes the driver", "lag": "the channel's lag",
                 "lag_sourced": "whether the lag is sourced", "sentence": "the sentence that holds the claim"}
CONTENT_UNREADABLE = "The fuels mechanism content cannot be read"
METALS_UNREADABLE = "The metals mechanism list cannot be read"
ENTRY_DIFFERS = ("The entry held now differs from the version this chain was pinned on; this machine cannot number its "
                 "versions")
STATES = ("cannot_verify", "evidence_changed", "newer_held")


def _entry(event: dict, inbox: Path) -> tuple[dict | None, str | None]:
    """(the pinned entry at its latest held version, the current item when held, else the last archived version, or
    None when this machine does not hold it; the state of the archive that numbers its versions, event_links'
    "ok", "missing", "unreadable" or "imported"). (None, None) for a register event."""
    if event["kind"] != "inbox":
        return None, None
    item_id, archive = event["item_id"], None
    try:
        item, _, versions, numbered = event_links.held_versions(inbox, item_id)
        archive = numbered["state"]
        latest = item if item is not None else (versions[-1] if versions else None)
        if latest is None:
            return None, archive
        account = event_links.check_origin({"item_id": item_id, "content_sha256": inbox_archive.content_sha256(latest)},
                                           inbox)
    except (event_links.LinkRefused, OSError, ValueError):
        return None, archive
    return ({"item_id": item_id, "content_sha256": account["content_sha256"], "version": account["version"],
             "versions": account["versions"], "location": account["location"], "title": account["title"],
             "excerpt": latest["excerpt"], "link": account["link"], "feed_timestamp_raw": account["feed_timestamp_raw"]},
            archive)


def _snapshots(folder: Path | None) -> dict:
    loaded = fuels_snapshots.load_all(folder)
    state = loaded["state"] if loaded["state"] in ("verified", "missing") else "changed"
    held = loaded["snapshots"] if state == "verified" else []
    return {"state": state, "by_id": {item["snapshot_id"]: item for item in held},
            "latest_id": held[-1]["snapshot_id"] if held else None}


def _cited_ref(link: dict) -> str:
    return link["ref"] if link["kind"] == "mechanism" else link["claim"]["ref"]


def _cited_state(link: dict, words: list, pinned: dict | None, refs: Refs) -> tuple[str, list[str]]:
    """(state, the fields that differ): whether the words a link cites, and what it shows beside them, are still held as
    pinned. "unreadable" when the content it points into cannot be read; "changed" when the link fails its rule against
    the content held now (chain_links.cited_content: the item or channel is held and still has the line, the claim and
    each condition; a metals entry is held) or a metals text differs from the pinned one; "context_changed" when the
    words are held but a field of the ``pinned`` context (None for a link or a version that pins none) differs from
    the content now, those fields listed in the order of chain_links.CONTEXT_FIELDS; else "same". "changed" wins."""
    if not refs.readable(_cited_ref(link)):
        return "unreadable", []
    try:
        chain_links.cited_content(link, "link", refs)
    except ChainRefused:
        return "changed", []
    if cited_words(link, refs) != words:
        return "changed", []
    if pinned is None:
        return "same", []
    now = chain_links.context_of(link, refs)
    fields = [name for name in chain_links.CONTEXT_FIELDS if name in pinned and pinned[name] != now[name]]
    return ("context_changed" if fields else "same"), fields


def context_changed(step: int, title: str, fields: list[str]) -> str:
    """The CONTEXT_CHANGED reason of a link whose ``fields`` (held_now's context_changes) differ from its pin, their
    words joined "a", "a and b", "a, b and c"."""
    words = [CONTEXT_WORDS[name] for name in fields]
    what = words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]
    return CONTEXT_CHANGED.format(step=step, title=title, what=what)


def _cited_title(link: dict, refs: Refs) -> str:
    """The title of the driver or channel a link cites while it is still held; else its reference. A metals mechanism
    keeps its reference."""
    ref = _cited_ref(link)
    if ref.startswith("metals:"):
        return ref
    try:
        return refs.title(ref)
    except ChainRefused:
        return ref


def _copper(version: dict, folders: ChainFolders) -> dict | None:
    """The live copper projections (event_chain_evidence.live) with what compare_copper makes of them under "compared"
    (it needs the folders for a superseded document's pinned copy, which chain_state is not given); None when the version
    pins no copper records."""
    if version["pin"]["copper"] is None:
        return None
    try:
        if folders.copper is None:
            raise ValueError("no copper folders were given")
        current = live(chain_copper.projection(version), folders.copper)
    except (ThesisRefused, ResearchRefused, OSError, ValueError) as problem:
        return {"problem": str(problem), "compared": [("cannot_verify", chain_copper.COPPER_UNREADABLE)]}
    states = chain_copper.document_states(version, current, folders.copper)
    held = {ref: item["acquisition"] for ref, item in current["documents"].items()}
    return {**current, "compared": chain_copper.compare_copper(version, current, folders.copper),
            "document_states": {ref: {"acquisition_sha256": (held.get(ref) or {}).get("sha256"), "state": state}
                                for ref, state in states.items()}}


def _watch(source: str, inbox: Path) -> dict:
    listed = event_inbox.SOURCES[source]
    state, archive, problem = inbox_archive.read_archive(inbox, source, listed.feed_url,
                                                         lambda link: event_inbox.is_official(link, listed))
    if state == "unreadable":
        return {"ids": None, "problem": problem, "entries": {}}
    entries = {entry["id"]: {"title": entry["versions"][-1]["title"], "link": entry["versions"][-1]["link"],
                             "first_seen_at": entry["versions"][0]["first_seen_at"]}
               for entry in (archive or {}).get("entries", [])}
    return {"ids": sorted(entries), "problem": None, "entries": entries}


def held_now(version: dict, folders: ChainFolders) -> dict:
    """What this machine holds now of everything the pinned ``version`` rests on (see the module docstring):
    {"entry", "entry_archive", "snapshots", "cited", "context_changes", "cited_titles", "copper", "watch"}. Nothing is
    repaired, fetched or written. "entry_archive" is the state of the archive that numbers the entry's versions (None
    for a register event): an entry this machine does not hold while that archive cannot be read is said apart.

    "cited" maps each cited link id (the pin holds one for every mechanism and sector exposure, chain_schema) to
    "same", "changed", "context_changed" or "unreadable" (_cited_state); "context_changes" maps each link that is
    "context_changed" to the names of its fields that differ, in the order changes_when, lag, lag_sourced, sentence (an
    event-chain-0.2 pin holds no context, so none of its links is ever "context_changed"); "cited_titles" maps each
    cited link id to the title of the item it cites while that item is held, else its reference (a metals mechanism
    keeps its reference). "copper" is None when the version pins no copper
    records. Otherwise it is event_chain_evidence.live's dict plus "compared" (compare_copper's (state, reason) pairs)
    and "document_states" {pinned ref: {"acquisition_sha256": the live source entry's sha256 or None, "state":
    "verified" | "superseded" | "changed" | "missing" | "unreadable"}}; when the copper records cannot be read it is the
    problem variant {"problem", "compared"} alone. An entry present without a numbered version has "version" None."""
    pin = version["pin"]
    refs = Refs(folders.fuels_content, folders.metals)
    links = {link["id"]: link for link in version["links"]}
    entry, archive = _entry(pin["event"], folders.inbox)
    context = {item["link"]: item for item in pin.get("context", [])}
    cited = {item["link"]: _cited_state(links[item["link"]], item["words"], context.get(item["link"]), refs)
             for item in pin["cited"]}
    return {"entry": entry, "entry_archive": archive, "snapshots": _snapshots(folders.snapshots),
            "cited": {ident: state for ident, (state, _) in cited.items()},
            "context_changes": {ident: fields for ident, (_, fields) in cited.items() if fields},
            "cited_titles": {item["link"]: _cited_title(links[item["link"]], refs) for item in pin["cited"]},
            "copper": _copper(version, folders),
            "watch": {source: _watch(source, folders.inbox) for source in version["watch"]}}


def _entry_reasons(pin: dict, now: dict) -> list[tuple[str, str]]:
    if pin["event"]["kind"] != "inbox":
        return []
    entry = now["entry"]
    if entry is None:
        return [("cannot_verify", ENTRY_ARCHIVE_UNREADABLE if now["entry_archive"] == "unreadable" else ENTRY_NOT_HELD)]
    if entry["content_sha256"] == pin["event"]["content_sha256"]:
        return []
    if entry["version"] is None:
        return [("evidence_changed", ENTRY_DIFFERS)]
    return [("evidence_changed", ENTRY_LATER.format(version=entry["version"], versions=entry["versions"]))]


def _snapshot_reasons(pin: dict, now: dict) -> list[tuple[str, str]]:
    pinned = pin["snapshot"]
    if pinned is None:
        return []
    held = now["snapshots"]
    if held["state"] != "verified" or pinned["id"] not in held["by_id"]:
        return [("cannot_verify", SNAPSHOT_NOT_HELD)]
    if held["latest_id"] == pinned["id"]:
        return []
    change = fuels_changes.compare_snapshots(held["by_id"][pinned["id"]], held["by_id"][held["latest_id"]])
    if change["case"] in ("same", "not_comparable"):
        return []
    return [("newer_held", line) for line in fuels_changes.lines(change, "pin")]


def _cited_reasons(version: dict, now: dict) -> list[tuple[str, str]]:
    found = []
    for step, link in enumerate(version["links"], start=1):
        state = now["cited"].get(link["id"])
        if state == "changed":
            found.append(("evidence_changed", CITED_CHANGED.format(step=step, title=now["cited_titles"][link["id"]])))
        elif state == "context_changed":
            found.append(("evidence_changed", context_changed(step, now["cited_titles"][link["id"]],
                                                              now["context_changes"][link["id"]])))
        elif state == "unreadable":
            reason = METALS_UNREADABLE if link["kind"] == "mechanism" and link["ref"].startswith("metals:")                 else CONTENT_UNREADABLE
            if ("cannot_verify", reason) not in found:
                found.append(("cannot_verify", reason))
    return found


def reason_pairs(version: dict, now: dict) -> list[tuple[str, str]]:
    """Every (state, reason) that applies, grouped in the order cannot_verify, evidence_changed, newer_held."""
    pin = version["pin"]
    found = _entry_reasons(pin, now) + _snapshot_reasons(pin, now) + _cited_reasons(version, now)
    if pin["copper"] is not None:
        found += now["copper"]["compared"]
    return [(state, reason) for name in STATES for state, reason in found if state == name]


def state_of(pairs: list[tuple[str, str]]) -> dict:
    """{"state": "cannot_verify" | "evidence_changed" | "newer_held" | "available", "reasons": [...]} of reason_pairs:
    the first state that applies, and every reason in that order."""
    return {"state": pairs[0][0] if pairs else "available", "reasons": [reason for _, reason in pairs]}


def chain_state(version: dict, now: dict) -> dict:
    """The chain's state and every reason (state_of over reason_pairs)."""
    return state_of(reason_pairs(version, now))
