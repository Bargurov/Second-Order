"""The pin of a general chain version (event-chain-0.3), and its horizon.

The development command (chain_cli) copies into a version what it rests on (spec 5.4). The event: an Inbox entry at
its latest held version, as event_links.check_origin accounts for it, with that version's excerpt and the time its
first archived version was first seen here; or the register event of a retained document. The snapshot, when a link is
computed: the latest verified fuels snapshot, its retrieval day, the last observation its barrel is computed on and the
engine versions, once every computed link fills from it. The content words each mechanism and sector exposure cites,
once the links hold their own rules (chain_links.check_links, what loading checks) and the content as held now
(chain_links.check_content: the item, its line, the claim word for word, the conditions), which loading never reads
again: a later change in the content is the comparison's (chain_compare).
The copper passages, documents and thesis version (chain_copper), when a link is stated or a thesis element is an
exposure. For each watched source, the ids of the entries its archive holds. And what each link shows beside its cited
words (chain_links.context_of): a fuels driver's "changes when" lines, a sector exposure's sentence that holds its claim,
the channel's lag and whether it is sourced, so the page shows them as pinned and a change in them is the comparison's.
Only a version written as event-chain-0.3 is pinned. What cannot be pinned refuses the pin (ChainRefused 422); nothing
is guessed or filled in.

The horizon counts from the pinned event, so it never moves: the UTC day an entry was first seen here, which is not a
verified publication date, or the first day of the period a register event states. Reads only.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import re

from . import chain_copper, chain_figures, event_inbox, event_links, fuels_crack, fuels_situation, fuels_snapshots
from . import fuels_view, inbox_archive
from .chain_links import check_content, check_links, cited_words, context_of, pins_context
from .chain_refs import Refs
from .chain_schema import CHAIN_VERSION
from .event_chain_evidence import Folders
from .event_chain_schema import ChainRefused
from .fuels_sources import FuelsRefused

WRITTEN_AS = (f"chain_version: a new version is written as {CHAIN_VERSION}, whose pin holds what each link shows "
              "beside its cited words")
FIRST_SEEN = "the day this machine first saw the entry; not a verified publication date"
PERIOD_START = "the start of the period the register event states"
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
          "December")
PERIOD = re.compile(r"(?:(?P<month>[A-Z][a-z]+) (?:(?P<day>\d{1,2}), )?)?(?P<year>\d{4})")


@dataclass(frozen=True)
class ChainFolders:
    content: Path  # the general chains, one folder each (content/chains)
    fuels_content: Path  # the fuels sources record and its drivers and transmission files
    snapshots: Path | None  # the fuels price snapshots
    metals: Path  # the register and the metals mechanism list
    inbox: Path  # the Event Inbox cache: its records and archives
    records: Path  # the owner's reviews and readings of the general chains
    copper: Folders | None  # the copper records a register event, a stated link or a thesis element rests on


def _refused(message: str) -> ChainRefused:
    return ChainRefused(422, message)


def _entry(ref: str, inbox: Path) -> dict:
    """The entry at its latest held version: check_origin's account (without where it was found), that version's
    excerpt and the first archived version's first-seen time."""
    item_id = ref.split(":", 1)[1]
    item, _, versions, _ = event_links.held_versions(inbox, item_id)
    latest = item if item is not None else (versions[-1] if versions else None)
    if latest is None:
        raise _refused(f"event: the entry {item_id} is not held on this machine")
    try:
        account = event_links.check_origin({"item_id": item_id, "content_sha256": inbox_archive.content_sha256(latest)},
                                           inbox)
    except event_links.LinkRefused as problem:
        raise _refused(f"event: {problem}") from None
    if account["version"] is None:
        raise _refused(f"event: the archive does not hold the entry {item_id} at its latest version, so its version "
                       "and the day it was first seen cannot be pinned")
    return {"kind": "inbox", "item_id": item_id, "source": account["source"],
            "content_sha256": account["content_sha256"], "version": account["version"],
            "versions": account["versions"], "title": account["title"], "excerpt": latest["excerpt"],
            "link": account["link"], "feed_timestamp_raw": account["feed_timestamp_raw"],
            "first_seen_at": versions[0]["first_seen_at"]}


def _snapshot(links: list[dict], folders: ChainFolders) -> dict | None:
    """The latest verified snapshot, when a link is computed and every computed link fills from it."""
    computed = [(step, link) for step, link in enumerate(links, start=1) if link["kind"] == "computed"]
    if not computed:
        return None
    loaded = fuels_snapshots.load_all(folders.snapshots)
    if loaded["state"] != "verified":
        raise _refused(f"snapshot: {loaded['problem']}")
    latest = loaded["snapshots"][-1]
    try:
        figures = fuels_view.figures_for(folders.fuels_content, folders.snapshots, latest["snapshot_id"])
    except FuelsRefused as problem:
        raise _refused(f"snapshot: the fuels sources record cannot be read ({problem})") from None
    barrel = figures[0] if figures is not None else None
    if barrel is None or barrel["state"] != "computed":
        raise _refused(f"snapshot: the latest snapshot {latest['snapshot_id'][:12]} has no complete barrel")
    for step, link in computed:
        problem = chain_figures.fill(link["text"], figures)["problem"]
        if problem is not None:
            raise _refused(f"snapshot: step {step} does not fill from the latest snapshot ({problem})")
    return {"id": latest["snapshot_id"], "retrieved_on": fuels_snapshots.retrieved_on(latest),
            "observation_end": barrel["date"],
            "engines": {"crack": fuels_crack.ENGINE_VERSION, "situation": fuels_situation.ENGINE_VERSION}}


def _copper_folders(folders: ChainFolders) -> Folders:
    if folders.copper is None:
        raise _refused("copper: no copper folders were given, so the copper records cannot be pinned")
    return folders.copper


def _watched(source: object, inbox: Path) -> dict:
    """The ids of the entries a watched source's archive holds (none when it has no archive yet)."""
    listed = event_inbox.SOURCES.get(source) if isinstance(source, str) else None
    if listed is None:
        raise _refused(f"watch: {source!r} is not a listed Inbox source")
    state, archive, problem = inbox_archive.read_archive(inbox, source, listed.feed_url,
                                                         lambda link: event_inbox.is_official(link, listed))
    if state == "unreadable":
        raise _refused(f"watch: the archive of {source} cannot be read ({problem})")
    return {"source": source, "ids": sorted({entry["id"] for entry in (archive or {}).get("entries", [])})}


def pin(version: dict, folders: ChainFolders) -> dict:
    """The pin of an unpinned version: {"event", "snapshot", "cited", "copper", "watch", "context"} (see the module
    docstring). Raises ChainRefused(422) naming what cannot be pinned: a version not written as event-chain-0.3
    (WRITTEN_AS), a link that breaks its own rules or a rule against the content (check_links, then check_content), the
    entry or register event, the snapshot, a copper record or a watched source's archive. Reads only."""
    if version.get("chain_version") != CHAIN_VERSION:
        raise _refused(WRITTEN_AS)
    refs = Refs(folders.fuels_content, folders.metals)
    try:
        links = check_content(check_links(version.get("links"), "links", version.get("domain")), "links", refs)
    except ChainRefused as problem:
        raise _refused(problem.message) from None
    if version["domain"] == "fuels":
        event = _entry(links[0]["ref"], folders.inbox)
    else:
        event = chain_copper.register_event(version, _copper_folders(folders))
        _period_start(event["when"])  # A period the horizon cannot count from is not pinned.
    watch = version.get("watch")
    if not isinstance(watch, list):
        raise _refused("watch: expected a list of Inbox sources")
    needs_copper = version["domain"] != "fuels" or any(  # A register event's own passage is always pinned.
        link["kind"] == "stated" or (link["kind"] == "exposure" and link["of"] == "thesis_element") for link in links)
    return {"event": event, "snapshot": _snapshot(links, folders),
            "cited": [{"link": link["id"], "words": words} for link in links if (words := cited_words(link, refs))],
            "copper": chain_copper.pin_copper(version, _copper_folders(folders)) if needs_copper else None,
            "watch": [_watched(source, folders.inbox) for source in watch],
            "context": [context_of(link, refs) for link in links if pins_context(link)]}


def _period_start(when: object) -> date:
    """The first day of the period a register event states: "2025", "September 2025" or "September 8, 2025"."""
    found = PERIOD.fullmatch(when) if isinstance(when, str) else None
    month = found["month"] if found else None
    if found is not None and (month is None or month in MONTHS):
        try:
            return date(int(found["year"]), MONTHS.index(month) + 1 if month else 1, int(found["day"] or 1))
        except ValueError:  # A day the month does not have.
            pass
    raise _refused(f"event.when: {when!r} is not a year, a month and year, or a day, month and year to count the "
                   "horizon from")


def horizon(pin: dict, days: int) -> dict:
    """{"days", "from", "from_basis", "through"}: counted from the UTC day the pinned entry was first seen here, or from
    the first day of the period the pinned register event states; through is that day plus ``days``."""
    event = pin["event"]
    if event["kind"] == "inbox":
        start, basis = datetime.fromisoformat(event["first_seen_at"]).astimezone(timezone.utc).date(), FIRST_SEEN
    else:
        start, basis = _period_start(event["when"]), PERIOD_START
    return {"days": days, "from": start.isoformat(), "from_basis": basis,
            "through": (start + timedelta(days=days)).isoformat()}
