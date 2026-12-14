"""Manual fuels events (manual-event-0.1): strict loading of the committed, hand-edited event files.

An event is content/events/<id>/: index.json (manual-event-index-0.1) lists versions 1..n as {version, file, sha256,
published_on, reviewed_on}; each v<n>.json is one whole version, written once. The index SHA-256 is over the loaded
file's canonical JSON (the chains' rule), so a CRLF checkout still matches. A review recorded in the index changes no
version file.

Here only the shape of a version is checked, and its text rules: no typed figure in the event's own texts (numbers
belong to code), no update typed by hand. Whether its members are held, its quotes are found in them and its
measurements are in the stored snapshots is checked elsewhere. Reads only; one bad event never hides another: a
refused event is reported by its folder name and the rest still load.
"""
import argparse
from datetime import datetime
from dataclasses import dataclass
from pathlib import Path
import re

from . import bis_snapshot
from .event_chain_schema import DAY, ID, SHA256, ChainRefused, _read
from .event_inbox import INBOX_DIR
from .fuels_snapshots import SNAPSHOTS_DIR
from .fuels_sources import FuelsRefused
from .fuels_mechanisms import check_text

INDEX_VERSION = "manual-event-index-0.1"
RECORD_VERSION = "manual-event-0.1"
EVENTS_DIR = Path(__file__).resolve().parent.parent / "content" / "events"
INDEX = "index.json"
MEMBER = re.compile(r"inbox:[a-z0-9]+(?:-[a-z0-9]+)*:[0-9a-f]{20}")
SERIES = re.compile(r"[A-Z][A-Z0-9_]*")
FUELS_ANCHORS = ("#prices", "#weekly", "#barrel")
MAX_MEMBERS, MAX_ITEMS = 20, 20
MAX_TITLE, MAX_TEXT, MAX_WHAT, MAX_WHY, MAX_QUOTE, MAX_LABEL = 100, 600, 240, 400, 400, 80
FIELDS = {"record_version", "id", "version", "previous_version", "title", "domain", "prepared_by", "research_use",
          "members", "anchor", "reported", "measured", "not_measured", "explanations", "links"}
INDEX_ENTRY = {"version", "file", "sha256", "published_on", "reviewed_on"}


class EventRefused(ValueError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


@dataclass(frozen=True)
class Folders:
    events: Path
    inbox: Path
    fuels_content: Path
    fuels_snapshots: Path | None
    fuels_weekly: Path | None


def _refuse(where: str, place: str, rule: str) -> EventRefused:
    return EventRefused(500, f"{where}: {place}: {rule}" if place else f"{where}: {rule}")


class _Rules:
    """The checks of one file; every refusal names the file and the place."""

    def __init__(self, where: str):
        self.where = where

    def check(self, condition: bool, place: str, rule: str) -> None:
        if not condition:
            raise _refuse(self.where, place, rule)

    def object(self, value: object, place: str, keys: set) -> dict:
        self.check(isinstance(value, dict), place, "expected an object")
        self.check(set(value) == keys, place, f"expected exactly the fields {sorted(keys)}")
        return value

    def items(self, value: object, place: str, minimum: int, limit: int) -> list:
        self.check(isinstance(value, list) and minimum <= len(value) <= limit, place,
                   f"expected a list of {minimum} to {limit} entries")
        return value

    def line(self, value: object, place: str, limit: int) -> str:
        self.check(isinstance(value, str) and bool(value) and value == value.strip() and len(value) <= limit and
                   "\n" not in value and "\r" not in value, place,
                   f"expected one line of text of at most {limit} characters")
        return value

    def own_text(self, value: object, place: str, limit: int) -> str:
        """The event's own words: one line, and no number but a year or 3-2-1. Quotes and periods are exempt."""
        self.line(value, place, limit)
        try:
            check_text(value, place, limit, digits=True, phrases=False)
        except FuelsRefused as problem:
            raise _refuse(self.where, place, str(problem).split(": ", 1)[-1]) from None
        return value

    def digest(self, value: object, place: str) -> str:
        self.check(isinstance(value, str) and bool(SHA256.fullmatch(value)), place,
                   "expected 64 lowercase hex characters")
        return value

    def day(self, value: object, place: str) -> str:
        self.check(isinstance(value, str) and bool(DAY.fullmatch(value)), place, "expected a date, YYYY-MM-DD")
        try:
            datetime.strptime(value, "%Y-%m-%d")
        except ValueError:
            raise _refuse(self.where, place, "expected a real date") from None
        return value

    def member(self, value: object, place: str, members: dict) -> str:
        self.check(isinstance(value, str) and bool(MEMBER.fullmatch(value)), place,
                   "expected an Inbox entry reference, inbox:<entry id>")
        self.check(value in members, place, "expected one of the event's members")
        return value

    def series(self, value: object, place: str) -> str:
        self.check(isinstance(value, str) and bool(SERIES.fullmatch(value)), place, "expected an EIA series id")
        return value


def check_version(raw: object, event_id: str, number: int, where: str) -> dict:
    """One version's shape and text rules. Raises EventRefused (500, "<where>: <place>: <rule>")."""
    rules = _Rules(where)
    rules.object(raw, "", FIELDS)
    rules.check(raw["record_version"] == RECORD_VERSION, "record_version", f"expected {RECORD_VERSION}")
    rules.check(raw["id"] == event_id, "id", f"expected {event_id}")
    rules.check(raw["version"] == number and type(raw["version"]) is int, "version", f"expected {number}")
    previous = number - 1 if number > 1 else None
    rules.check(raw["previous_version"] == previous and type(raw["previous_version"]) is type(previous),
                "previous_version", f"expected {previous if previous else 'null'}")
    rules.own_text(raw["title"], "title", MAX_TITLE)
    rules.check(raw["domain"] == "fuels", "domain", "expected fuels")
    rules.line(raw["prepared_by"], "prepared_by", MAX_LABEL)
    rules.check(raw["research_use"] == "excluded", "research_use", "expected excluded")
    members = {}
    for at, member in enumerate(rules.items(raw["members"], "members", 1, MAX_MEMBERS)):
        place = f"members[{at}]"
        rules.object(member, place, {"ref", "content_sha256", "role"})
        rules.check(isinstance(member["ref"], str) and bool(MEMBER.fullmatch(member["ref"])), f"{place}.ref",
                    "expected an Inbox entry reference, inbox:<entry id>")
        rules.check(member["ref"] not in members, f"{place}.ref", "repeats an earlier member")
        rules.digest(member["content_sha256"], f"{place}.content_sha256")
        rules.check(member["role"] in ("core", "background"), f"{place}.role", "expected core or background")
        members[member["ref"]] = member["role"]
    rules.check("core" in members.values(), "members", "expected at least one core member")
    rules.object(raw["anchor"], "anchor", {"member"})
    rules.member(raw["anchor"]["member"], "anchor.member", members)
    rules.check(members[raw["anchor"]["member"]] == "core", "anchor.member", "expected a core member")
    for at, entry in enumerate(rules.items(raw["reported"], "reported", 1, MAX_ITEMS)):
        place = f"reported[{at}]"
        rules.object(entry, place, {"member", "quote", "period"})
        rules.member(entry["member"], f"{place}.member", members)
        rules.line(entry["quote"], f"{place}.quote", MAX_QUOTE)
        rules.line(entry["period"], f"{place}.period", MAX_LABEL)
    cited = set()
    for at, entry in enumerate(rules.items(raw["measured"], "measured", 1, MAX_ITEMS)):
        place = f"measured[{at}]"
        rules.object(entry, place, {"kind", "series", "snapshot", "observed"})
        rules.check(entry["kind"] in ("price", "weekly"), f"{place}.kind", "expected price or weekly")
        rules.series(entry["series"], f"{place}.series")
        rules.digest(entry["snapshot"], f"{place}.snapshot")
        rules.day(entry["observed"], f"{place}.observed")
        key = (entry["series"], entry["observed"])
        rules.check(key not in cited, place, "repeats an earlier series and observation date")
        cited.add(key)
    for at, entry in enumerate(rules.items(raw["not_measured"], "not_measured", 0, MAX_ITEMS)):
        place = f"not_measured[{at}]"
        rules.object(entry, place, {"what", "series", "why"})
        rules.own_text(entry["what"], f"{place}.what", MAX_WHAT)
        if entry["series"] is not None:
            rules.series(entry["series"], f"{place}.series")
        rules.own_text(entry["why"], f"{place}.why", MAX_WHY)
    for at, entry in enumerate(rules.items(raw["explanations"], "explanations", 0, MAX_ITEMS)):
        place = f"explanations[{at}]"
        rules.object(entry, place, {"text", "stated_by"})
        rules.own_text(entry["text"], f"{place}.text", MAX_TEXT)
        for position, stated in enumerate(rules.items(entry["stated_by"], f"{place}.stated_by", 0, MAX_MEMBERS)):
            there = f"{place}.stated_by[{position}]"
            rules.object(stated, there, {"member", "quote"})
            rules.member(stated["member"], f"{there}.member", members)
            rules.line(stated["quote"], f"{there}.quote", MAX_QUOTE)
    rules.object(raw["links"], "links", {"fuels", "chain", "before_after"})
    fuels = rules.items(raw["links"]["fuels"], "links.fuels", 0, len(FUELS_ANCHORS))
    rules.check(all(anchor in FUELS_ANCHORS for anchor in fuels) and len(set(fuels)) == len(fuels), "links.fuels",
                f"expected distinct anchors from {list(FUELS_ANCHORS)}")
    chain = rules.object(raw["links"]["chain"], "links.chain", {"id", "version"})
    rules.check(isinstance(chain["id"], str) and bool(ID.fullmatch(chain["id"])), "links.chain.id",
                "expected a lowercase id")
    rules.check(type(chain["version"]) is int and chain["version"] >= 1, "links.chain.version",
                "expected a whole number of at least 1")
    rules.check(raw["links"]["before_after"] is None, "links.before_after", "expected null; it is not built")
    return raw


def _index(folder: Path, event_id: str) -> dict:
    what = f"{event_id}/{INDEX}"
    raw = _read_file(folder / INDEX, what)
    rules = _Rules(what)
    rules.object(raw, "", {"index_version", "id", "versions"})
    rules.check(raw["index_version"] == INDEX_VERSION, "index_version", f"expected {INDEX_VERSION}")
    rules.check(raw["id"] == event_id, "id", f"expected {event_id}")
    for at, entry in enumerate(rules.items(raw["versions"], "versions", 1, 1000)):
        place = f"versions[{at}]"
        number = at + 1
        rules.object(entry, place, INDEX_ENTRY)
        rules.check(entry["version"] == number and type(entry["version"]) is int, f"{place}.version",
                    f"expected {number}")
        rules.check(entry["file"] == f"v{number}.json", f"{place}.file", f"expected v{number}.json")
        rules.digest(entry["sha256"], f"{place}.sha256")
        rules.day(entry["published_on"], f"{place}.published_on")
        if entry["reviewed_on"] is not None:
            rules.day(entry["reviewed_on"], f"{place}.reviewed_on")
    return raw


def _read_file(path: Path, what: str) -> object:
    try:
        return _read(path, what)
    except ChainRefused as problem:
        raise EventRefused(problem.status, problem.message) from None


def _load_one(folder: Path) -> dict:
    event_id = folder.name
    rules = _Rules(event_id)
    rules.check(bool(ID.fullmatch(event_id)), "", "expected a lowercase event id as the folder name")
    versions = []
    for entry in _index(folder, event_id)["versions"]:
        what = f"{event_id}/{entry['file']}"
        raw = _read_file(folder / entry["file"], what)
        if bis_snapshot.sha256(bis_snapshot.canonical(raw)) != entry["sha256"]:
            raise _refuse(what, "", "does not match the SHA-256 its index records")
        record = check_version(raw, event_id, entry["version"], what)
        versions.append({**entry, "record": record})
    return {"id": event_id, "versions": versions}


def load_events(folder: Path) -> tuple[list[dict], dict[str, str]]:
    """(events, refusals by folder name). Each event is {"id", "versions": [{"version", "file", "sha256",
    "published_on", "reviewed_on", "record"}]}. A refused event is left out and named in the refusals; an OSError
    reading the folder is raised."""
    folder = Path(folder)
    events: list[dict] = []
    refused: dict[str, str] = {}
    if not folder.is_dir():
        return events, refused
    for sub in sorted(path for path in folder.iterdir() if path.is_dir()):
        try:
            events.append(_load_one(sub))
        except EventRefused as problem:
            refused[sub.name] = problem.message
    return events, refused


# ---------------------------------------------------------------- the command

def add_commands(commands: argparse._SubParsersAction) -> None:
    """`events check <id>` (run by manual_event_view.check): the folders default to this checkout's own."""
    events = commands.add_parser("events", help="Manual fuels events (read-only): check an event's files")
    actions = events.add_subparsers(dest="events_action", required=True)
    checking = actions.add_parser("check", help="Load one event, verify every version against the stored Inbox and "
                                                "snapshots, print what each version changed; exit 1 when incomplete")
    checking.add_argument("event", help="The event id (its folder under --events)")
    checking.add_argument("--events", type=Path, default=EVENTS_DIR, help="The events folder (content/events)")
    checking.add_argument("--inbox", type=Path, default=INBOX_DIR, help="The Event Inbox cache (data/event-inbox)")
    checking.add_argument("--snapshots", type=Path, default=SNAPSHOTS_DIR,
                          help="The fuels price snapshots (data/fuels/snapshots)")
    checking.add_argument("--weekly-snapshots", type=Path, default=None, metavar="PATH",
                          help="The weekly snapshot folder (default: the folder `weekly` beside --snapshots)")
