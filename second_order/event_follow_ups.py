"""The event ledger (event-follow-up-0.1): the owner's notes and closings about a manual fuels event, each bound to the
event version on screen.

A ledger of its own, in its own folder beside the follow-ups and the rounds, written and verified by follow_ups'
functions with this ledger (EVENTS) as their argument, as the round ledger is: the same numbered files created
exclusively, ids, parent chain, strict request bodies, text rules, account and saving time from the server's clock.
Nothing here writes into the follow-up ledger or the round ledger.

A note is about {"kind": "manual_event", "id"} and has the event note's fields; its basis is {"event": {"id",
"version", "sha256"}}, exactly the origin the page sent: the event's id, the version on screen and the SHA-256 its
index records. A closing has the same basis and names the thread's latest note (closes.ledger "event-follow-ups").
Both carry the request_id the page drew for that one send, so a reply that was lost can be confirmed. Only the event's
latest version can be named: any other version, or a SHA-256 that is not that version's, is refused with 409. The
owner's words may not repeat six consecutive words of any held version of any member report of the latest version
(event_quotes). Reads only local files; nothing fetches.
"""
from datetime import timezone
from pathlib import Path
import re

from . import follow_ups, manual_event_view, manual_events
from .event_chain_records import RecordRefused
from .follow_ups import _day, _fields, _moment, _sha, _words

ROOT = Path(__file__).resolve().parent.parent
EVENT_FOLLOW_UPS_DIR = ROOT / "data" / "research-notes" / "event-follow-ups"  # Private; data/ is ignored by git.
RECORD_VERSION = "event-follow-up-0.1"
LEDGER_NAME = "event-follow-ups"  # what a closing's closes.ledger holds for this ledger's notes
NOTE_KIND = "event_follow_note"
SUBJECT_KIND = "manual_event"
NOTE_FIELDS = ("parent_note_id", "request_id", "origin", "follows", "text", "question", "expectation", "check_by")
CLOSING_FIELDS = ("parent_note_id", "request_id", "origin", "closes", "text")
ORIGIN_FIELDS = ("id", "version", "sha256")
REQUEST_ID_FORM = re.compile(r"[0-9a-f]{32}")
ORIGIN = "The origin must name exactly this event's id, the version on screen and its file's SHA-256"
NOT_READABLE = "This event cannot be read on this machine; reload the page"
CHANGED = "The event has another latest version than the one on screen; reload to see it"
REQUEST_ID = "request_id must be 32 lowercase hexadecimal characters"
REPEATED = "This request was already saved; reload to see it"


def _request_id(value: object) -> bool:
    return isinstance(value, str) and REQUEST_ID_FORM.fullmatch(value) is not None


def _bound(value: object, event_id: str) -> bool:
    """Whether a record's basis is {"event": {"id", "version", "sha256"}} naming the record's own event."""
    if not _fields(value, ("event",)):
        return False
    event = value["event"]
    return (_fields(event, ORIGIN_FIELDS) and event["id"] == event_id and type(event["version"]) is int
            and event["version"] >= 1 and _sha(event["sha256"]))


def shaped(record: object) -> bool:
    """Whether a saved record holds exactly the fields this version writes for its kind, each of the type and form the
    readers expect, so that a file edited by hand makes the history unverifiable. Never raises on any JSON value."""
    if not isinstance(record, dict):
        return False
    kind = record.get("record_kind")
    fields = {NOTE_KIND: follow_ups.RECORD_FIELDS["event_note"] | {"request_id"},
              "closing": follow_ups.RECORD_FIELDS["closing"] | {"basis", "request_id"}}.get(kind) \
        if isinstance(kind, str) else None
    if fields is None or not _fields(record, fields) or type(record["sequence"]) is not int \
            or not _fields(record["about"], ("kind", "id")) or record["about"]["kind"] != SUBJECT_KIND \
            or not isinstance(record["about"]["id"], str) or not manual_events.ID.fullmatch(record["about"]["id"]) \
            or not _fields(record["account"], ("user_id", "username")) \
            or not all(isinstance(value, str) and value for value in record["account"].values()) \
            or not _moment(record["saved_at"]) or not _words(record["text"]) \
            or not _request_id(record["request_id"]) or not _bound(record["basis"], record["about"]["id"]):
        return False
    if kind == "closing":
        closes = record["closes"]
        return _fields(closes, ("ledger", "note_id")) and closes["ledger"] == LEDGER_NAME and _sha(closes["note_id"])
    return ((record["follows"] is None or _sha(record["follows"]))
            and all(record[key] is None or _words(record[key]) for key in ("question", "expectation"))
            and (record["check_by"] is None or _day(record["check_by"])))


EVENTS = follow_ups.Ledger(LEDGER_NAME, RECORD_VERSION, NOTE_KIND, shaped, "event follow-ups")


def _parse(body: bytes, fields: tuple[str, ...], label: str) -> dict:
    """The strict body; a body whose only fault is a missing request_id is refused with REQUEST_ID, and a request_id of
    the wrong form is too."""
    try:
        payload = follow_ups._strict(body, fields, label)
    except RecordRefused as error:
        if error.status != 422:
            raise
        try:
            follow_ups._strict(body, tuple(name for name in fields if name != "request_id"), label)
        except RecordRefused:  # another fault: the original sentence, which names request_id
            raise error from None
        raise RecordRefused(422, REQUEST_ID) from None
    if not _request_id(payload["request_id"]):
        raise RecordRefused(422, REQUEST_ID)
    return payload


def parse_note(body: bytes) -> dict:
    """The request to save an event note: one strict JSON object with exactly the documented fields (each is checked
    when the note is saved). Raises RecordRefused (413 or 422)."""
    return _parse(body, NOTE_FIELDS, "note")


def parse_closing(body: bytes) -> dict:
    """The request to close an event's thread: exactly the documented fields and the id of the note it closes at.
    Raises RecordRefused (413 or 422)."""
    payload = _parse(body, CLOSING_FIELDS, "closing")
    if not _sha(payload["closes"]):
        raise RecordRefused(422, "closes must name the note the follow-up is closed at")
    return payload


def latest_version(folders: manual_events.Folders, event_id: str) -> dict:
    """{"id", "version", "sha256", "record"} of the event's latest version, as manual_events.load_events verifies it.
    Raises RecordRefused: 404 NO_EVENT for an unknown event, 409 NOT_READABLE for one refused at load (or whose folder
    cannot be read)."""
    try:
        events, refused = manual_events.load_events(folders.events)
    except OSError:
        raise RecordRefused(409, NOT_READABLE) from None
    if event_id in refused:
        raise RecordRefused(409, NOT_READABLE)
    event = next((one for one in events if one["id"] == event_id), None)
    if event is None:
        raise RecordRefused(404, manual_event_view.NO_EVENT)
    last = event["versions"][-1]
    return {"id": event_id, "version": last["version"], "sha256": last["sha256"], "record": last["record"]}


def event_quotes(folders: manual_events.Folders, record: dict) -> list[str]:
    """The sources an owner's text about the event may not repeat six consecutive words of: the title and excerpt of
    every held version of every member report of ``record`` (a version's record). Reads only."""
    found: list[str] = []
    for member in record["members"]:
        for text in follow_ups.entry_quotes(folders.inbox, member["ref"].removeprefix("inbox:")):
            if text not in found:
                found.append(text)
    return found


def _origin(origin: object, event_id: str) -> dict:
    if not (_fields(origin, ORIGIN_FIELDS) and origin["id"] == event_id and type(origin["version"]) is int
            and origin["version"] >= 1 and _sha(origin["sha256"])):
        raise RecordRefused(422, ORIGIN)
    return origin


def _checked(folder: Path, folders: manual_events.Folders, event_id: str,
             payload: dict) -> tuple[list[dict], str | None, dict, dict]:
    """The checks a note and a closing share, in order: the parent, the request id, the origin's shape, the event and
    that the origin is its latest version. Returns (the records, the latest record's id, the origin, the latest
    version)."""
    past = follow_ups.history(Path(folder), EVENTS)
    latest = past[-1]["note_id"] if past else None
    if payload["parent_note_id"] != latest:
        raise RecordRefused(409, follow_ups.STALE, latest)
    if any(record["request_id"] == payload["request_id"] for record in past):
        raise RecordRefused(409, REPEATED, latest)
    origin = _origin(payload["origin"], event_id)
    try:
        version = latest_version(folders, event_id)
    except RecordRefused as error:
        raise RecordRefused(error.status, error.message, latest) from None
    if origin["version"] != version["version"] or origin["sha256"] != version["sha256"]:
        raise RecordRefused(409, CHANGED, latest)
    return past, latest, {key: origin[key] for key in ORIGIN_FIELDS}, version


def save_note(folder: Path, folders: manual_events.Folders, event_id: str, payload: dict, account: dict,
              clock) -> dict:
    """Append one note about the manual event ``event_id``, bound to the origin the payload names. Raises
    RecordRefused: 409 with the latest record's id for a stale parent, a request already saved, an event that cannot
    be read or an origin that is not the event's latest version; 404 for an unknown event; 422 for an origin, text,
    date or followed note that breaks a rule; 500 for an inconsistent history. Writes one file, or nothing."""
    folder = Path(folder)
    past, latest, bound, version = _checked(folder, folders, event_id, payload)
    now = clock().astimezone(timezone.utc)
    quotes = event_quotes(folders, version["record"])
    text = follow_ups._text(payload["text"], quotes, follow_ups.MAX_TEXT, "the note")
    question = follow_ups._optional(payload["question"], quotes, follow_ups.MAX_QUESTION, "the question")
    expectation = follow_ups._optional(payload["expectation"], quotes, follow_ups.MAX_EXPECTATION, "the expectation")
    check_by, today = payload["check_by"], now.date().isoformat()
    if check_by is not None and (not _day(check_by) or check_by < today):
        raise RecordRefused(422, f"the check-by date must be a date, YYYY-MM-DD, not before today ({today})")
    about = {"kind": SUBJECT_KIND, "id": event_id}
    if payload["follows"] is not None and not follow_ups._earlier_note(past, payload["follows"], about, EVENTS):
        raise RecordRefused(422, "follows must name an earlier note about the same event")
    return follow_ups._write(folder, {
        "record_version": RECORD_VERSION, "record_kind": NOTE_KIND, "sequence": len(past) + 1,
        "parent_note_id": latest, "about": about, "follows": payload["follows"], "text": text, "question": question,
        "expectation": expectation, "check_by": check_by, "basis": {"event": bound},
        "request_id": payload["request_id"],
        "account": {"user_id": account["user_id"], "username": account["username"]}, "saved_at": now.isoformat()},
        EVENTS)


def save_closing(folder: Path, folders: manual_events.Folders, event_id: str, payload: dict, account: dict,
                 clock) -> dict:
    """Append one closing of the event's open thread at its latest note, payload["closes"], bound to the origin the
    payload names (follow_ups.save_closing on this ledger). Raises RecordRefused: 409 with the latest record's id for a
    stale parent, a request already saved, an event that cannot be read, an origin that is not the event's latest
    version or a newer note; 404 for an unknown event or no open thread; 422 for an origin or words that break a rule;
    500 for an inconsistent history. Writes one file, or nothing."""
    _, _, bound, version = _checked(Path(folder), folders, event_id, payload)
    return follow_ups.save_closing(
        Path(folder), [], {"parent_note_id": payload["parent_note_id"],
                           "about": {"kind": SUBJECT_KIND, "id": event_id},
                           "closes": payload["closes"], "text": payload["text"]},
        account, clock, event_quotes(folders, version["record"]), ledger=EVENTS,
        extra={"basis": {"event": bound}, "request_id": payload["request_id"]})
