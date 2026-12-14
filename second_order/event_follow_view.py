"""One line per event follow-up thread (event-follow-up-view-0.1), the event page's follow-up read and My tracking's
group of event threads.

The event ledger (event_follow_ups.EVENTS, verified by follow_ups) is joined with each event's version history as
manual_event_view.history_of verifies it now. A thread's basis is the version its latest record named: the latest
note's when the thread is open, the last closing's when it is closed. The basis verifies when the history holds that
version at that SHA-256; only then are the changes of every later version listed (since), each with its version, and
the latest of them by date, then by the later version, is the update. A closed thread with a change since is listed
under "Updated after you closed it" (UPDATED): an update on the version the closing named, or before it, lists nothing,
and a version whose changes are empty (the same data retrieved again, a member re-pinned with the same quotes, a
wording) gives no line. An open thread whose latest note named an earlier version than the latest, or a version that is
no longer as it was, is listed under "Basis changed" (BASIS_CHANGED), with its marks. A version file rewritten under a
record lists nothing since. Every line is computed on each read from what verifies now: it never expires, is never
stored, and goes while its update cannot be verified. An event that cannot be read keeps its thread listed with the
refusal's sentence, no line and no mark.

Reads only local files and imports no network module: a read never fetches, writes or calls a model.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from . import follow_ups, manual_event_view, manual_events
from .event_follow_ups import EVENTS, SUBJECT_KIND
from .manual_events import EventRefused

VIEW_VERSION = "event-follow-up-view-0.1"
UPDATED, BASIS_CHANGED = "updated_after_closing", "basis_changed"
UPDATED_MARK = "event updated since your note"
EARLIER_MARK = "saved on an earlier version of the event"
NOT_AS_SAVED = "Version {version} is not as it was when your record named it"
NOT_READABLE = "This event cannot be read on this machine ({error})."
NOT_READ = "The event follow-ups could not be read on this machine ({error})."
THREAD_FIELDS = ("state", "latest_note_id", "notes", "question", "expectation", "check_by", "due", "opening_words",
                 "last_saved_at", "closed")
CHANGE_FIELDS = ("reason", "on", "what")


@dataclass(frozen=True)
class EventFollowFolders:
    """Where an event follow-up read looks: the event ledger's folder and the manual events' folders."""
    ledger: Path
    events: manual_events.Folders


def _path(event_id: str) -> str:
    return "/events/event/" + quote(event_id, safe="")


def _named(record: dict) -> dict:
    """The version a record named: {"version", "sha256"} of its basis."""
    bound = record["basis"]["event"]
    return {"version": bound["version"], "sha256": bound["sha256"]}


def _history(folders: manual_events.Folders, event_id: str) -> tuple[dict | None, str | None, int | None]:
    """(the event's history, None, None), or (None, the refusal's sentence, its status) for an event that cannot be
    read (an OSError reading the events' folder is a 409 sentence naming the class only, never a path)."""
    try:
        return manual_event_view.history_of(folders, event_id), None, None
    except EventRefused as error:
        return None, error.message, error.status
    except OSError as error:
        return None, NOT_READABLE.format(error=type(error).__name__), 409


def thread_line(thread: dict, records: list[dict], history: dict | None, problem: str | None) -> dict:
    """A thread's line: ``thread`` is a row of follow_ups.threads over this ledger, ``records`` the verified records
    that hold its notes and closings, ``history`` the event's history_of (None when the event cannot be read, and
    ``problem`` then the refusal's sentence). See the module docstring for its rules."""
    by_id = {record["note_id"]: record for record in records}
    is_open = thread["state"] == "open"
    basis = _named(by_id[thread["latest_note_id"] if is_open else thread["closed"]["note_id"]])
    event = None if history is None else {"version": history["latest"], "sha256": history["versions"][-1]["sha256"]}
    verifies = history is not None and any(
        version["version"] == basis["version"] and version["sha256"] == basis["sha256"]
        for version in history["versions"])
    later = [version for version in history["versions"] if version["version"] > basis["version"]] if verifies else []
    since = [{"version": version["version"], **{key: change[key] for key in CHANGE_FIELDS}}
             for version in later for change in version["changes"]]
    earlier = event is not None and event["version"] > basis["version"]
    if not is_open and since:
        line = UPDATED
    elif is_open and event is not None and (earlier or not verifies):
        line = BASIS_CHANGED
    else:
        line = None
    marks = [] if not is_open or event is None else [
        mark for mark, holds in ((UPDATED_MARK, bool(since)), (EARLIER_MARK, earlier),
                                 (NOT_AS_SAVED.format(version=basis["version"]), not verifies)) if holds]
    event_id = thread["about"]["id"]
    return {"id": event_id, "title": None if history is None else history["title"], "path": _path(event_id),
            **{key: thread[key] for key in THREAD_FIELDS}, "basis": basis, "basis_verifies": verifies,
            "event": event, "event_problem": None if history is not None else problem, "since": since,
            "update": manual_event_view._latest([version["changes"] for version in later]), "line": line,
            "marks": marks}


def event_follow_up(folders: EventFollowFolders, event_id: str, now: datetime) -> dict | None:
    """The event page's follow-up read: the ledger's state, the event's latest version (None, with the refusal's
    sentence, when it cannot be read), every record about the event, oldest first, each with the version it named and
    whether that is the latest version as held now, and its thread's line (None before a first note). An inconsistent
    ledger is named in "ledger" and lists no record; it is never repaired. None when the event is unknown and no
    record names it. An OSError reading the events' folder is an event None with its sentence in "event_problem", as for a refused
    event (R8), never raised. Reads only."""
    records, ledger = follow_ups.ledger_of(folders.ledger, ledger=EVENTS)
    about = {"kind": SUBJECT_KIND, "id": event_id}
    mine = [record for record in records if record["about"] == about]
    history, problem, status = _history(folders.events, event_id)
    if history is None and status == 404 and not mine:
        return None
    event = None if history is None else {"version": history["latest"], "sha256": history["versions"][-1]["sha256"],
                                          "title": history["title"], "latest": history["latest"]}
    latest = None if event is None else {"version": event["version"], "sha256": event["sha256"]}
    today = now.astimezone(timezone.utc).date().isoformat()
    thread = next(iter(follow_ups.threads(mine, [], today, ledger=EVENTS)), None)
    return {"view_version": VIEW_VERSION, "provider_called": False, "id": event_id, "ledger": ledger,
            "event": event, "event_problem": problem,
            "records": [{**record, "named": _named(record),
                         "on_latest": latest is not None and _named(record) == latest} for record in mine],
            "thread": None if thread is None else thread_line(thread, mine, history, problem)}


def _ready(ledger: dict, threads: list[dict], closings: list[dict]) -> dict:
    return {"state": "ready", "problem": None, "ledger": ledger, "threads": threads, "closings": closings}


def tracking_group(folders: EventFollowFolders | None, now: datetime) -> dict:
    """My tracking's event group: {"state", "problem", "ledger", "threads", "closings"}. Each thread's line in
    follow_ups.threads' order, and each closing (follow_ups.closings' row, newest first) with its event's title, path
    and the version it named. Without folders, ready and empty. An inconsistent ledger is "unreadable" with its
    sentence and lists nothing. Never raises: anything else that fails gives NOT_READ with the exception's class only.
    Reads only."""
    if folders is None:
        return _ready({"state": "valid", "problem": None, "latest": None}, [], [])
    try:
        records, ledger = follow_ups.ledger_of(folders.ledger, ledger=EVENTS)
        if ledger["state"] != "valid":
            return {"state": "unreadable", "problem": ledger["problem"], "ledger": ledger, "threads": [],
                    "closings": []}
        histories: dict[str, tuple[dict | None, str | None]] = {}

        def read(event_id: str) -> tuple[dict | None, str | None]:
            if event_id not in histories:
                histories[event_id] = _history(folders.events, event_id)[:2]
            return histories[event_id]

        today = now.astimezone(timezone.utc).date().isoformat()
        threads = [thread_line(thread, records, *read(thread["about"]["id"]))
                   for thread in follow_ups.threads(records, [], today, ledger=EVENTS)]
        by_id = {record["note_id"]: record for record in records}
        closings = []
        for row in follow_ups.closings(records, [], ledger=EVENTS):
            history, _ = read(row["about"]["id"])
            closings.append({**row, "title": None if history is None else history["title"],
                             "path": _path(row["about"]["id"]), "named": _named(by_id[row["note_id"]])})
    except Exception as exc:  # noqa: BLE001 - one fixed sentence in place of the group's lines; never raised
        sentence = NOT_READ.format(error=type(exc).__name__)
        return {"state": "unreadable", "problem": sentence,
                "ledger": {"state": "invalid", "problem": sentence, "latest": None}, "threads": [], "closings": []}
    return _ready(ledger, threads, closings)
