"""The owner's follow-ups (follow-up-0.1): an append-only ledger of event notes and explicit closings, and the threads
they make with the copper research notes.

An event note is the owner's own view on one Event Inbox entry: not a source's wording, not the assistant's draft. By
the owner's decision of 2026-11-10 it may hold an expectation, a price's direction included. It names the entry
version on screen ({"item_id", "content_sha256"}) and binds event_links.check_origin's account of it (the item, its
source, the content SHA-256, version n of m, where it was held, the title, the link and the feed's raw timestamp). Only
the entry's latest held version can be named: the one the inbox shows now, or the last one the archive holds for an
entry that left its feed. Fields: the note; optionally a question for the next check, an expectation and one check-by
date (never before the saving day in UTC); optionally the earlier note about the same entry that it follows.

A thread is every note about one subject: an Inbox entry (notes here) or a copper comparison, chain or the thesis (the
copper notes, research-note-0.1, read as research_notes.history returns them and never written). It is open from its
first note until the owner closes it. A closing is one more record here, naming the thread's latest note and the
ledger that holds it; nothing else closes a thread, and a note saved after a closing opens it again. An open thread's
question, expectation and date are each the latest one stated in the notes after its last closing.

One numbered file per record, created exclusively and never rewritten. A record's id is the digest of the record
without the id, and each record names the one before it, so at most one record follows a given parent. The history is
verified on every read and every save (numbering, ids, the parent chain, each record's shape, and that a followed or
closed note of this ledger is an earlier note about the same entry); an inconsistent history refuses saves and nothing
is repaired. Text rules (event_chain_text.owner_text): length, no control character but a line break, the digits 0 to
9 and no six consecutive words of a source: for a note, the entry's title or excerpt in any held version
(entry_quotes); for a closing's words, the quotes its caller passes (the entry's, or the copper subject's). No word list
applies. The saving time is this server's clock, never a date from the request. Nothing here fetches or calls a model.

The functions that verify, append, close and list take the ledger they work on (a Ledger); the default is this one.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re
from typing import Callable

from . import event_links, inbox_archive
from .analysis_flow import FlowRefused, strict_object
from .event_chain_records import RecordRefused
from .event_chain_text import TextRefused, owner_text
from .human_review import ReviewRefused, write_exclusively
from .model_draft import DraftRefused, strict_json
from .store import digest

ROOT = Path(__file__).resolve().parent.parent
FOLLOW_UPS_DIR = ROOT / "data" / "research-notes" / "follow-ups"  # Private records; data/ is ignored by git.
VIEW_VERSION = "follow-up-view-0.2"
MAX_TEXT, MAX_EXPECTATION, MAX_QUESTION, DUE_DAYS = 2000, 500, 280, 7
OPENING_WORDS = 12
COPPER_KINDS = ("comparison", "chain", "thesis")
NOTE_FIELDS = ("parent_note_id", "origin", "follows", "text", "question", "expectation", "check_by")
CLOSING_FIELDS = ("parent_note_id", "about", "closes", "text")
COMMON_FIELDS = {"record_version", "record_kind", "note_id", "parent_note_id", "sequence", "about", "account",
                 "saved_at"}
RECORD_FIELDS = {"event_note": COMMON_FIELDS | {"follows", "text", "question", "expectation", "check_by", "basis"},
                 "closing": COMMON_FIELDS | {"closes", "text"}}
LOCATIONS = ("current", "retained", "imported", "archived")  # Where check_origin found the version.
VERSION_FILE = re.compile(r"(\d{6})\.json")
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
SHA256 = re.compile(r"[0-9a-f]{64}")
ITEM_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*:[0-9a-f]{20}")  # An Inbox entry: its source and a hash of identity.
COPPER_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
INCONSISTENT = "The saved {words} are inconsistent: {why}"
UNVERIFIABLE = "The saved {words} cannot be verified: record {position} {why}"
STALE = "The parent is not the latest record; reload to see it"
ORIGIN = "The origin must name exactly this entry's ID and the content SHA-256 of the version shown"
NOT_HELD = "This machine does not hold that entry; reload the page"
CHANGED = "The entry changed since this page was loaded; reload to see its current version"
NO_THREAD = "No follow-up about that subject is open; reload"
NEWER = "A newer note exists on this follow-up; reload"


def note_id(record: dict) -> str:
    return digest({key: value for key, value in record.items() if key != "note_id"})


def _fields(value: object, keys) -> bool:
    return isinstance(value, dict) and set(value) == set(keys)


def _sha(value: object) -> bool:
    return isinstance(value, str) and SHA256.fullmatch(value) is not None


def _day(value: object) -> bool:
    try:
        return isinstance(value, str) and DAY.fullmatch(value) is not None and bool(date.fromisoformat(value))
    except ValueError:
        return False


def _words(value: object) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _moment(value: object) -> bool:
    """Whether value is a saving time as this code writes one: an ISO date and time with its offset."""
    if not isinstance(value, str):
        return False
    try:
        return datetime.fromisoformat(value).tzinfo is not None
    except ValueError:
        return False


def _about(value: object) -> bool:
    """Whether value names a subject: an Inbox entry, or a copper comparison, chain or the thesis."""
    if not (_fields(value, ("kind", "id")) and isinstance(value["id"], str)):
        return False
    if value["kind"] == "event":
        return ITEM_ID.fullmatch(value["id"]) is not None
    return value["kind"] in COPPER_KINDS and COPPER_ID.fullmatch(value["id"]) is not None


def _bound(value: object, item_id: str) -> bool:
    """Whether a note's basis is check_origin's account of a version of this entry."""
    return (_fields(value, event_links.INBOX_FIELDS) and value["item_id"] == item_id
            and value["source"] == item_id.split(":", 1)[0] and _sha(value["content_sha256"])
            and (value["version"] is None or (type(value["version"]) is int and value["version"] >= 1))
            and type(value["versions"]) is int and value["versions"] >= 0 and value["location"] in LOCATIONS
            and isinstance(value["title"], str) and isinstance(value["link"], str)
            and (value["feed_timestamp_raw"] is None or isinstance(value["feed_timestamp_raw"], str)))


def shaped(record: dict) -> bool:
    """Whether a saved record holds exactly the fields this version writes for its kind, each of the type and form the
    readers expect, so that a file edited by hand makes the history unverifiable. Never raises on any JSON value."""
    kind = record.get("record_kind")
    if kind not in ("event_note", "closing") or not _fields(record, RECORD_FIELDS[kind]) \
            or type(record["sequence"]) is not int or not _about(record["about"]) \
            or not _fields(record["account"], ("user_id", "username")) \
            or not all(isinstance(value, str) and value for value in record["account"].values()) \
            or not _moment(record["saved_at"]) or not _words(record["text"]):
        return False
    about = record["about"]
    if kind == "closing":
        closes = record["closes"]
        return (_fields(closes, ("ledger", "note_id")) and _sha(closes["note_id"])
                and closes["ledger"] == ("follow-ups" if about["kind"] == "event" else "copper"))
    return (about["kind"] == "event" and _fields(record["basis"], ("event",))
            and _bound(record["basis"]["event"], about["id"])
            and (record["follows"] is None or _sha(record["follows"]))
            and all(record[key] is None or _words(record[key]) for key in ("question", "expectation"))
            and (record["check_by"] is None or _day(record["check_by"])))


@dataclass(frozen=True)
class Ledger:
    """One append-only ledger this code verifies, appends to, closes and lists: its name (what a closing's
    closes.ledger holds for its notes), record version, the record_kind of its notes, the shape check of a record and
    the noun its refusal sentences use. It writes ``version`` and reads it with each of ``older`` (records of earlier
    versions it still verifies, in the same chain; its ``shaped`` tells them apart)."""
    name: str
    version: str
    note_kind: str
    shaped: Callable[[dict], bool]
    words: str
    older: tuple[str, ...] = ()


FOLLOW_UPS = Ledger("follow-ups", "follow-up-0.1", "event_note", shaped, "follow-ups")


def _earlier_note(past: list[dict], named: object, about: dict, ledger: Ledger = FOLLOW_UPS) -> bool:
    return any(item["note_id"] == named and item["record_kind"] == ledger.note_kind and item["about"] == about
               for item in past)


def history(folder: Path, ledger: Ledger = FOLLOW_UPS) -> list[dict]:
    """Every saved record, oldest first, verified (see the module docstring). Any failure refuses with 500 and nothing
    is repaired; an absent folder holds no record."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    names = sorted(path.name for path in folder.iterdir() if not path.name.startswith(".tmp-"))
    found: list[dict] = []
    for position, name in enumerate(names, start=1):
        match = VERSION_FILE.fullmatch(name)
        if not match or int(match.group(1)) != position:
            # The name is not echoed: it is whatever was put in the folder, and the page shows this sentence.
            raise RecordRefused(500, INCONSISTENT.format(
                words=ledger.words, why=f"an unexpected file stands where record {position} would"))
        try:
            record = strict_json((folder / name).read_bytes())
        except DraftRefused:
            raise RecordRefused(500, INCONSISTENT.format(
                words=ledger.words, why=f"{name} is not strict JSON")) from None
        if not isinstance(record, dict) or record.get("record_version") not in (ledger.version, *ledger.older):
            raise RecordRefused(500, INCONSISTENT.format(
                words=ledger.words,
                why=f"record {position} is not a {' or '.join((ledger.version, *ledger.older))} record"))
        parent = found[-1]["note_id"] if found else None
        if record.get("sequence") != position or record.get("parent_note_id") != parent \
                or record.get("note_id") != note_id(record):
            raise RecordRefused(500, INCONSISTENT.format(
                words=ledger.words, why=f"record {position} does not follow the one before it"))
        if not ledger.shaped(record):
            raise RecordRefused(500, UNVERIFIABLE.format(
                words=ledger.words, position=position, why="is not the shape this version reads"))
        if record["record_kind"] == ledger.note_kind:
            named = record["follows"]
        else:
            named = record["closes"]["note_id"] if record["closes"]["ledger"] == ledger.name else None
        if named is not None and not _earlier_note(found, named, record["about"], ledger):
            raise RecordRefused(500, UNVERIFIABLE.format(
                words=ledger.words, position=position,
                why="names a note that is not an earlier note about the same entry"))
        found.append(record)
    return found


def _strict(body: bytes, fields: tuple[str, ...], label: str) -> dict:
    try:
        return strict_object(body, fields, label)
    except FlowRefused as error:
        raise RecordRefused(error.status, str(error)) from None


def parse_note(body: bytes) -> dict:
    """The request to save an event note: one strict JSON object with exactly the documented fields (each is checked
    when the note is saved). Raises RecordRefused (413 or 422)."""
    return _strict(body, NOTE_FIELDS, "note")


def parse_closing(body: bytes) -> dict:
    """The request to close a follow-up: exactly the documented fields, a well-formed subject and the id of the note
    it closes at. Raises RecordRefused (413 or 422)."""
    payload = _strict(body, CLOSING_FIELDS, "closing")
    if not _about(payload["about"]):
        raise RecordRefused(422, "about must name a subject: an Inbox entry, or a copper comparison, chain or the "
                                 "thesis, and its id")
    if not _sha(payload["closes"]):
        raise RecordRefused(422, "closes must name the note the follow-up is closed at")
    return payload


def _text(value: object, quotes: list[str], limit: int, name: str) -> str:
    try:
        return owner_text(value, quotes=quotes, limit=limit, name=name)
    except TextRefused as error:
        raise RecordRefused(error.status, error.message) from None


def _optional(value: object, quotes: list[str], limit: int, name: str) -> str | None:
    return None if value is None else _text(value, quotes, limit, name)


def _write(folder: Path, record: dict, ledger: Ledger = FOLLOW_UPS) -> dict:
    """Write the record with its id as the next numbered file, created exclusively, or nothing."""
    record["note_id"] = note_id(record)
    data = (json.dumps(record, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")
    try:
        write_exclusively(folder, f"{record['sequence']:06d}.json", data)
    except ReviewRefused as error:
        if error.status != 409:
            raise RecordRefused(error.status, str(error)) from None
        try:
            newest = history(folder, ledger)[-1]["note_id"]
        except (RecordRefused, IndexError):
            newest = None
        raise RecordRefused(409, "Another record was saved at the same time; reload to see it", newest) from None
    return record


def entry_quotes(inbox: Path, item_id: str) -> list[str]:
    """The title and excerpt of every held version of the entry (the archive's versions and the item the inbox shows
    now): the sources an owner's text about it may not repeat six consecutive words of. Reads only."""
    item, _, versions = event_links._versions(inbox, item_id)
    return [text for version in versions + ([item] if item is not None else [])
            for text in (version["title"], version["excerpt"]) if text]


def save_event_note(folder: Path, inbox: Path, item_id: str, payload: dict, account: dict, clock) -> dict:
    """Append one note about the Inbox entry ``item_id``, bound to the version payload["origin"] names. Raises
    RecordRefused: 409 with the latest record's id for a stale parent, an entry not held or a version that is not the
    entry's latest held one; 422 for an origin, text, date or followed note that breaks a rule; 500 for an inconsistent
    history. Writes one file, or nothing."""
    folder = Path(folder)
    past = history(folder)
    latest = past[-1]["note_id"] if past else None
    if payload["parent_note_id"] != latest:
        raise RecordRefused(409, STALE, latest)
    origin = payload["origin"]
    if not (_fields(origin, ("item_id", "content_sha256")) and origin["item_id"] == item_id
            and isinstance(item_id, str) and ITEM_ID.fullmatch(item_id) and _sha(origin["content_sha256"])):
        raise RecordRefused(422, ORIGIN)
    item, _, versions = event_links._versions(inbox, item_id)
    if item is None and not versions:
        raise RecordRefused(409, NOT_HELD, latest)
    try:
        bound = event_links.check_origin(origin, inbox)
    except event_links.LinkRefused as error:
        raise RecordRefused(error.status, ORIGIN if error.status == 422 else CHANGED, latest) from None
    # A version found only in the archive is the latest held one when it is the archive's last and the inbox shows
    # no other: the last version of an entry that left its feed.
    if bound["location"] == "archived" and (item is not None or bound["version"] != bound["versions"]):
        raise RecordRefused(409, CHANGED, latest)
    now = clock().astimezone(timezone.utc)
    today = now.date().isoformat()
    quotes = entry_quotes(inbox, item_id)
    text = _text(payload["text"], quotes, MAX_TEXT, "the note")
    question = _optional(payload["question"], quotes, MAX_QUESTION, "the question")
    expectation = _optional(payload["expectation"], quotes, MAX_EXPECTATION, "the expectation")
    check_by = payload["check_by"]
    if check_by is not None and (not _day(check_by) or check_by < today):
        raise RecordRefused(422, f"the check-by date must be a date, YYYY-MM-DD, not before today ({today})")
    about = {"kind": "event", "id": item_id}
    if payload["follows"] is not None and not _earlier_note(past, payload["follows"], about):
        raise RecordRefused(422, "follows must name an earlier note about the same entry")
    return _write(folder, {
        "record_version": FOLLOW_UPS.version, "record_kind": "event_note", "sequence": len(past) + 1,
        "parent_note_id": latest, "about": about, "follows": payload["follows"], "text": text, "question": question,
        "expectation": expectation, "check_by": check_by, "basis": {"event": bound},
        "account": {"user_id": account["user_id"], "username": account["username"]}, "saved_at": now.isoformat()})


def save_closing(folder: Path, copper_notes: list[dict], payload: dict, account: dict, clock,
                 quotes: list[str], ledger: Ledger = FOLLOW_UPS, extra: dict | None = None) -> dict:
    """Append one closing of the open thread about payload["about"] at its latest note, payload["closes"], recording
    which ledger holds that note. ``copper_notes``: the copper notes as research_notes.history returns them;
    ``quotes``: the subject's sources the words may not repeat six words of (entry_quotes for an entry, the copper
    subject's quotes for a copper one). Raises RecordRefused: 409 with the latest record's id for a stale parent or a
    newer note on the thread; 404 when no thread about that subject is open; 422 for words that break a text rule; 500
    for an inconsistent history. ``extra``: fields a ledger of its own adds to its closings (the event ledger's basis
    and request_id), merged into the record only when given. Writes one file, or nothing."""
    folder = Path(folder)
    past = history(folder, ledger)
    latest = past[-1]["note_id"] if past else None
    if payload["parent_note_id"] != latest:
        raise RecordRefused(409, STALE, latest)
    about = payload["about"]
    now = clock().astimezone(timezone.utc)
    thread = next((item for item in threads(past, copper_notes, now.date().isoformat(), ledger)
                   if item["about"] == about and item["state"] == "open"), None)
    if thread is None:
        raise RecordRefused(404, NO_THREAD, latest)
    if thread["latest_note_id"] != payload["closes"]:
        raise RecordRefused(409, NEWER, latest)
    return _write(folder, {
        "record_version": ledger.version, "record_kind": "closing", "sequence": len(past) + 1,
        "parent_note_id": latest, "about": {"kind": about["kind"], "id": about["id"]},
        "closes": {"ledger": thread["ledger"], "note_id": payload["closes"]},
        "text": _text(payload["text"], quotes, MAX_TEXT, "the closing"),
        "account": {"user_id": account["user_id"], "username": account["username"]}, "saved_at": now.isoformat(),
        **(extra or {})}, ledger)


def _subject(about: dict) -> tuple[str, str]:
    return about["kind"], about["id"]


def _notes(records: list[dict], copper_notes: list[dict], ledger: Ledger) -> dict[tuple[str, str], list[dict]]:
    """Every note as a thread reads it, by subject, in the order of the ledger that holds it (a subject never spans
    the two ledgers), so a clock that went back cannot put a note before the one it was saved after."""
    found: dict[tuple[str, str], list[dict]] = {}
    for record in records:
        if record["record_kind"] == ledger.note_kind:
            found.setdefault(_subject(record["about"]), []).append({key: record[key] for key in (
                "note_id", "sequence", "saved_at", "text", "question", "expectation", "check_by")})
    for note in copper_notes:
        expectation = note["expectation"] or {"text": None, "check_by": None}
        found.setdefault(_subject(note["about"]), []).append({
            "note_id": note["note_id"], "sequence": note["sequence"], "saved_at": note["saved_at"],
            "text": note["text"], "question": note["question"], "expectation": expectation["text"],
            "check_by": expectation["check_by"]})
    return {key: sorted(notes, key=lambda note: note["sequence"]) for key, notes in found.items()}


def _after(notes: list[dict], closed_note_id: str) -> list[dict]:
    """The notes after the one a closing named. The closing named the thread's latest note when it was saved, so these
    were saved after it; when that note is not among them, the closing applies to none of them."""
    ids = [note["note_id"] for note in notes]
    return notes[ids.index(closed_note_id) + 1:] if closed_note_id in ids else notes


def _standing(notes: list[dict], field: str):
    return next((note[field] for note in reversed(notes) if note[field] is not None), None)


def _due(check_by: str | None, today: str) -> str:
    if check_by is None:
        return "undated"
    if check_by < today:
        return "overdue"
    return "due" if check_by <= (date.fromisoformat(today) + timedelta(days=DUE_DAYS)).isoformat() else "later"


def _opening(text: str) -> str:
    words = text.split()
    return " ".join(words[:OPENING_WORDS]) + ("…" if len(words) > OPENING_WORDS else "")


def threads(records: list[dict], copper_notes: list[dict], today: str,
            ledger: Ledger = FOLLOW_UPS) -> list[dict]:
    """Every thread, open and closed, from the verified records of this ledger and the copper notes: dated ones by
    date (so overdue first), undated last. Reads nothing."""
    closings_by_subject: dict[tuple[str, str], list[dict]] = {}
    for record in records:
        if record["record_kind"] == "closing":
            closings_by_subject.setdefault(_subject(record["about"]), []).append(record)
    found = []
    for key, notes in _notes(records, copper_notes, ledger).items():
        last = closings_by_subject.get(key, [None])[-1]
        newest = notes[-1]
        closed = last is not None and last["closes"]["note_id"] == newest["note_id"]
        since = notes if last is None else _after(notes, last["closes"]["note_id"])
        check_by = _standing(since, "check_by")
        found.append({"about": {"kind": key[0], "id": key[1]},
                      "ledger": "copper" if key[0] in COPPER_KINDS else ledger.name,
                      "state": "closed" if closed else "open", "latest_note_id": newest["note_id"],
                      "notes": len(notes), "question": _standing(since, "question"),
                      "expectation": _standing(since, "expectation"), "check_by": check_by,
                      "due": _due(check_by, today), "opening_words": _opening(newest["text"]),
                      "last_saved_at": newest["saved_at"],
                      "closed": {"note_id": last["note_id"], "saved_at": last["saved_at"]} if closed else None})
    return sorted(found, key=lambda thread: (thread["check_by"] is None, thread["check_by"] or ""))


def closings(records: list[dict], copper_notes: list[dict], ledger: Ledger = FOLLOW_UPS) -> list[dict]:
    """Every closing ever saved, newest first, with whether a note about its subject was saved after it. Reads
    nothing."""
    notes = _notes(records, copper_notes, ledger)
    return [{"note_id": record["note_id"], "parent_note_id": record["parent_note_id"], "about": record["about"],
             "closes": record["closes"], "text": record["text"], "saved_at": record["saved_at"],
             "account": {"username": record["account"]["username"]},
             "reopened": bool(_after(notes.get(_subject(record["about"]), []), record["closes"]["note_id"]))}
            for record in reversed(records) if record["record_kind"] == "closing"]


def record_after(records: list[dict], parent_note_id: str | None) -> dict | None:
    """The one record whose parent is that id (None: the first record), or None. Settles a save whose reply was lost."""
    return next((record for record in records if record["parent_note_id"] == parent_note_id), None)


def _differs(seen: dict | None, bound: dict, current: dict | None) -> list[str]:
    """Which of the title, excerpt, link and timestamp of the version a note was saved on differ from the entry now.
    When that version is not held, the note's own record is compared, and it holds no excerpt."""
    if current is None:
        return []
    if seen is not None:
        then = {"title": seen["title"], "excerpt": seen["excerpt"], "link": seen["link"],
                "timestamp": seen["feed_timestamp"]["raw"]}
    else:
        then = {"title": bound["title"], "link": bound["link"], "timestamp": bound["feed_timestamp_raw"]}
    now = {"title": current["title"], "excerpt": current["excerpt"], "link": current["link"],
           "timestamp": current["feed_timestamp_raw"]}
    return [field for field in ("title", "excerpt", "link", "timestamp") if field in then and then[field] != now[field]]


def ledger_of(folder: Path, ledger: Ledger = FOLLOW_UPS) -> tuple[list[dict], dict]:
    """The verified records and the ledger's state, {"state", "problem", "latest"}: "valid" with the newest record's id
    (None when there is none), or "invalid" with a fixed sentence, the latest None and no records. Reads only."""
    try:
        records = history(folder, ledger)
    except RecordRefused as error:
        return [], {"state": "invalid", "problem": error.message, "latest": None}
    except OSError as error:
        return [], {"state": "invalid", "latest": None,
                    "problem": f"The saved {ledger.words} could not be read ({type(error).__name__})"}
    return records, {"state": "valid", "problem": None, "latest": records[-1]["note_id"] if records else None}


def entry_view(folder: Path, inbox: Path, item_id: str, today: str) -> dict:
    """One entry's follow-up: the version the inbox holds now, the versions the archive holds and the state of that
    archive (event_links.held_versions: why a version may have no number), every note and closing about the entry
    (oldest first; a note says which version it was saved on and what differs now), its thread and the ledger's state.
    An inconsistent ledger is reported, never repaired. Reads only."""
    records, ledger = ledger_of(folder)
    item, _, versions, archive = event_links.held_versions(inbox, item_id)
    shown = item if item is not None else (versions[-1] if versions else None)
    by_sha = {version["content_sha256"]: version for version in versions}
    current = None
    if shown is not None:
        sha = inbox_archive.content_sha256(shown)
        by_sha.setdefault(sha, shown)
        numbered = [number for number, version in enumerate(versions, start=1) if version["content_sha256"] == sha]
        current = {"content_sha256": sha, "version": numbered[-1] if numbered else None, "versions": len(versions),
                   "title": shown["title"], "excerpt": shown["excerpt"], "link": shown["link"],
                   "feed_timestamp_raw": shown["feed_timestamp"]["raw"]}
    about = {"kind": "event", "id": item_id}
    listed = []
    for record in records:
        if record["about"] != about:
            continue
        if record["record_kind"] == "closing":
            listed.append(record)
            continue
        bound = record["basis"]["event"]
        seen = by_sha.get(bound["content_sha256"])
        listed.append({**record, "saved_on": {"version": bound["version"], "versions": bound["versions"]},
                       "on_latest": current is not None and bound["content_sha256"] == current["content_sha256"],
                       "differs": _differs(seen, bound, current), "basis_held": seen is not None})
    thread = next((found for found in threads(records, [], today) if found["about"] == about), None)
    return {"view_version": VIEW_VERSION, "item_id": item_id, "held": shown is not None, "current": current,
            "versions": versions, "archive": archive, "records": listed, "thread": thread, "ledger": ledger}
