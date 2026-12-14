"""The call record's notes: each saved note that holds an expectation is one call of its own (spec 5.9), listed with its
check-by date, the version it was saved on, its own "since saved" lines and its closing's words. Notes are listed, never
counted: the record's counts are the EIA rounds' only, and a note's closing carries no verdict.

Three ledgers hold such notes. Each is read through its existing reader and in its own try (as desk_view._group reads
a group), so one that cannot be read is named in "sources" with its own sentence and leaves the others listed:

- follow_ups: the notes on Event Inbox entries (follow_ups.ledger_of, and entry_view for what differs now);
- copper: the copper research notes as copper_research_view.view serves them, masked while a pinned document does not
  verify; their closings are in the follow-ups ledger, so none is shown while that ledger cannot be read;
- event_follow_ups: the notes on manual events (event_follow_view.event_follow_up); none without their folders.

A "since saved" line is always an existing reader's fixed sentence: an entry's differs (ENTRY_CHANGED) and basis_held
(VERSION_NOT_HELD); the copper view's differs, hindsight and mask_reason, verbatim; an event's on_latest (EVENT_NEWER,
or event_follow_view.NOT_AS_SAVED when the version named is the latest but no longer as it was), or the refusal of an
event that cannot be read. saved_on is {"version", "versions"}: an entry note's "version n of m" as its record names
them; a copper or event note's record names its version only, so its versions is None. Items run newest saved first.
Reads only local files: nothing here fetches, writes or calls a model.
"""
from datetime import datetime, timezone
from pathlib import Path

from . import copper_research_view, desk_view, event_chain_evidence, event_follow_view, follow_ups
from .desk_news import event_path
from .event_follow_ups import EVENTS, NOTE_KIND
from .event_follow_view import EventFollowFolders

ENTRY_CHANGED = "The entry changed since you saved: its {fields}"
VERSION_NOT_HELD = "The version you saved on is no longer held here"
EVENT_NEWER = "Saved on version {saved}; the event's latest version is {latest}"
SOURCE_NOT_READ = "The {words} could not be read on this machine ({error})."
CLOSING_FIELDS = ("note_id", "saved_at", "text")


def closing_after(note_id: str, subject_note_ids: list[str], closings: list[dict]) -> dict | None:
    """A note's closing: the first of ``closings`` (closing records, in ledger order) at this note or at a later note
    about its subject (``subject_note_ids``: every note about the subject, in its ledger's order), as {"note_id",
    "saved_at", "text"}; None while no closing came after the note."""
    later = set(subject_note_ids[subject_note_ids.index(note_id):]) if note_id in subject_note_ids else set()
    found = next((closing for closing in closings if closing["closes"]["note_id"] in later), None)
    return None if found is None else {key: found[key] for key in CLOSING_FIELDS}


def _call(source: str, note: dict, expectation: dict, subject: dict, saved_on: dict, since: list[str], masked: bool,
          closing: dict | None) -> tuple[tuple, dict]:
    """(the sort key, the call): ``expectation`` is {"text", "check_by"}; the key puts the newest saved first, and a
    later note of one ledger first at the same instant."""
    key = (datetime.fromisoformat(note["saved_at"]), note["sequence"])
    return key, {"source": source, "note_id": note["note_id"], "saved_at": note["saved_at"],
                 "expectation": expectation["text"], "check_by": expectation["check_by"], "subject": subject,
                 "saved_on": saved_on, "since": since, "masked": masked, "closing": closing}


def _with_expectation(records: list[dict], kind: str) -> list[str]:
    """The subjects' ids, in ledger order, of the notes of this kind that hold an expectation."""
    return list(dict.fromkeys(record["about"]["id"] for record in records
                              if record["record_kind"] == kind and record["expectation"] is not None))


def _entry_notes(folder: Path, inbox: Path, today: str) -> tuple[str | None, list]:
    records, ledger = follow_ups.ledger_of(folder)
    if ledger["state"] != "valid":
        return ledger["problem"], []
    calls = []
    for item_id in _with_expectation(records, "event_note"):
        entry = follow_ups.entry_view(folder, inbox, item_id, today)
        notes = [record for record in entry["records"] if record["record_kind"] == "event_note"]
        closings = [record for record in entry["records"] if record["record_kind"] == "closing"]
        ids = [note["note_id"] for note in notes]
        for note in notes:
            if note["expectation"] is None:
                continue
            title = entry["current"]["title"] if entry["current"] is not None else note["basis"]["event"]["title"]
            since = [ENTRY_CHANGED.format(fields=", ".join(note["differs"]))] if note["differs"] else []
            since += [] if note["basis_held"] else [VERSION_NOT_HELD]
            calls.append(_call("follow_ups", note, {"text": note["expectation"], "check_by": note["check_by"]},
                               {"kind": "event", "id": item_id, "title": title, "path": event_path(item_id)},
                               note["saved_on"], since, False, closing_after(note["note_id"], ids, closings)))
    return None, calls


def _copper_notes(folders: event_chain_evidence.Folders, notes_dir: Path, follow_ups_dir: Path,
                  now: datetime) -> tuple[str | None, list]:
    notes = copper_research_view.view(folders, notes_dir, lambda: now)["notes"]
    if notes["state"] != "valid":
        return notes["problem"], []
    records, _ = follow_ups.ledger_of(follow_ups_dir)  # A copper note's closing is there: none while it is unreadable.
    closings = [record for record in records if record["record_kind"] == "closing"]
    ids: dict[tuple[str, str], list[str]] = {}
    for note in notes["items"]:
        ids.setdefault((note["about"]["kind"], note["about"]["id"]), []).append(note["note_id"])
    calls = []
    for note in notes["items"]:
        about = note["about"]
        if note["expectation"] is None:
            continue
        since = [*note["differs"], *([note["hindsight"]] if note["hindsight"] else []),
                 *([note["mask_reason"]] if note["masked"] else [])]
        calls.append(_call("copper", note, note["expectation"],
                           {"kind": about["kind"], "id": about["id"], "title": note["subject_title"],
                            "path": desk_view._copper_path(about)},
                           {"version": note["basis"][about["kind"]]["version"], "versions": None}, since,
                           note["masked"], closing_after(note["note_id"], ids[about["kind"], about["id"]], closings)))
    return None, calls


def _event_notes(folders: EventFollowFolders | None, now: datetime) -> tuple[str | None, list]:
    if folders is None:
        return None, []
    records, ledger = follow_ups.ledger_of(folders.ledger, ledger=EVENTS)
    if ledger["state"] != "valid":
        return ledger["problem"], []
    calls = []
    for event_id in _with_expectation(records, NOTE_KIND):
        read = event_follow_view.event_follow_up(folders, event_id, now)
        event = read["event"]
        notes = [record for record in read["records"] if record["record_kind"] == NOTE_KIND]
        closings = [record for record in read["records"] if record["record_kind"] == "closing"]
        ids = [note["note_id"] for note in notes]
        for note in notes:
            if note["expectation"] is None:
                continue
            named = note["named"]
            if event is None:
                since = [read["event_problem"]]
            elif note["on_latest"]:
                since = []
            elif named["version"] != event["latest"]:
                since = [EVENT_NEWER.format(saved=named["version"], latest=event["latest"])]
            else:
                since = [event_follow_view.NOT_AS_SAVED.format(version=named["version"])]
            calls.append(_call("event_follow_ups", note, {"text": note["expectation"], "check_by": note["check_by"]},
                               {"kind": note["about"]["kind"], "id": event_id,
                                "title": None if event is None else event["title"],
                                "path": event_follow_view._path(event_id)},
                               {"version": named["version"], "versions": None}, since, False,
                               closing_after(note["note_id"], ids, closings)))
    return None, calls


def notes_section(follow_ups_dir: Path, inbox: Path, copper: event_chain_evidence.Folders, copper_notes: Path,
                  event_follow: EventFollowFolders | None, now: datetime) -> dict:
    """{"state": "ready", "problem": None, "sources": [{"source", "state", "problem"}] (follow_ups, copper,
    event_follow_ups), "items": [each call, newest saved first]} (the module docstring). A source that cannot be read
    is "unreadable" with its ledger's own sentence, or SOURCE_NOT_READ naming the exception's class only, and lists no
    call. Never raises for a source. Reads only."""
    now = now.astimezone(timezone.utc)
    today = now.date().isoformat()
    sources, calls = [], []
    for name, words, read in (
            ("follow_ups", "follow-ups", lambda: _entry_notes(follow_ups_dir, inbox, today)),
            ("copper", "copper notes", lambda: _copper_notes(copper, copper_notes, follow_ups_dir, now)),
            ("event_follow_ups", "event follow-ups", lambda: _event_notes(event_follow, now))):
        try:
            problem, found = read()
        except Exception as error:  # noqa: BLE001 - the class name only: a message may carry a path or a record's words
            problem, found = SOURCE_NOT_READ.format(words=words, error=type(error).__name__), []
        sources.append({"source": name, "state": "ready" if problem is None else "unreadable", "problem": problem})
        calls += found
    calls.sort(key=lambda pair: pair[0], reverse=True)
    return {"state": "ready", "problem": None, "sources": sources, "items": [call for _, call in calls]}
