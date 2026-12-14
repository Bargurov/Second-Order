"""A SYNTHETIC world for the event follow-up ledger tests: manual_event_fakes' event world with its versions staged on
demand, refreshes that bring the same data again, newer snapshots of series the event does not cite, and saves through
event_follow_ups. Not a test module. Every owner text here is a marked test value without a digit; nothing reads or
writes the real data/ folder: each helper writes only into the folder it is given.
"""
from datetime import datetime, timedelta
import json
from pathlib import Path
import secrets
import shutil

import event_follow_replay
import fuels_fakes
import fuels_weekly_fakes
import manual_event_fakes
from second_order import event_follow_ups, follow_ups, fuels_sources, manual_events
from second_order.fuels_eia import refresh

EVENT_ID = manual_event_fakes.EVENT_ID
ACCOUNT = {"user_id": "test-owner", "username": "test-owner"}
NOTE = "TEST VALUE: watch whether the distillate draw goes on."
QUESTION = "TEST VALUE: does the draw go on?"
EXPECTATION = "TEST VALUE: stocks stay below the usual range."
CLOSING = "TEST VALUE: closing this event follow-up."
STAGED = "staged-versions"  # beside the event folders' root: a version kept aside, out of the index


def write_world(root: Path, *, versions: int = 2) -> manual_events.Folders:
    """manual_event_fakes.write_event_world(root); with versions=1 version 2 is staged (kept aside, out of the
    index) until commit_version puts it in place."""
    folders = manual_event_fakes.write_event_world(Path(root))
    if versions == 1:
        folder, staged = folders.events / EVENT_ID, Path(root) / STAGED
        staged.mkdir()
        shutil.copyfile(folder / manual_events.INDEX, staged / "index.json")
        shutil.move(folder / "v2.json", staged / "v2.json")
        index = json.loads((folder / manual_events.INDEX).read_bytes())
        index["versions"] = [entry for entry in index["versions"] if entry["version"] == 1]
        (folder / manual_events.INDEX).write_bytes(manual_event_fakes._canonical_json(index))
    return folders


def commit_version(folders: manual_events.Folders, number: int) -> None:
    """Put a staged version in place: its file back, its entry in the index. The entries already in the index stay as
    they are (a version rewritten since keeps its new SHA-256)."""
    folder, staged = folders.events / EVENT_ID, folders.events.parent / STAGED
    shutil.move(staged / f"v{number}.json", folder / f"v{number}.json")
    full = json.loads((staged / "index.json").read_bytes())
    index = json.loads((folder / manual_events.INDEX).read_bytes())
    index["versions"] += [entry for entry in full["versions"] if entry["version"] == number]
    (folder / manual_events.INDEX).write_bytes(manual_event_fakes._canonical_json(index))


def identical_refresh(folders: manual_events.Folders, at: datetime) -> dict:
    """{"price": id, "weekly": id}: a fuels refresh over manual_event_fakes._extended() with clock ``at`` (as
    _write_newer_snapshot does), a weekly snapshot retrieved at ``at`` and an Inbox refresh at ``at``: new snapshot
    ids, the same observations, no new report version."""
    fake = fuels_fakes.FakeEia(manual_event_fakes._extended())
    price = refresh(folders.fuels_snapshots, fuels_sources.CONTENT_DIR, fuels_fakes.FAKE_KEY, None, fake.client(),
                    lambda: at)["snapshot_id"]
    weekly = fuels_weekly_fakes.write_weekly_snapshot(folders.fuels_weekly, retrieved=at)
    manual_event_fakes.refresh_inbox(folders, at)
    return {"price": price, "weekly": weekly}


def newer_snapshot(folders: manual_events.Folders, kind: str, cited: str, later: timedelta,
                   extend: tuple[str, ...]) -> str:
    """The snapshot ``cited`` of ``kind`` ("price" or "weekly") written again in its own folder through the snapshot
    writer, retrieved ``later`` after it, each series of ``extend`` with one observation more, the last value repeated
    (event_follow_replay.written_again, as the replay's uncited stage writes it). Returns its id."""
    folder = folders.fuels_snapshots if kind == "price" else folders.fuels_weekly
    return event_follow_replay.written_again(folder / f"{cited}.json", folder, later, extend)["again"]


def write_same_values_version(folders: manual_events.Folders, number: int, price: str, weekly: str) -> None:
    """Version ``number``: the latest record, citing ``price`` and ``weekly`` at the same series and dates."""
    folder = folders.events / EVENT_ID
    index = json.loads((folder / manual_events.INDEX).read_bytes())
    record = json.loads((folder / index["versions"][-1]["file"]).read_bytes())
    record["version"], record["previous_version"] = number, number - 1
    for line in record["measured"]:
        line["snapshot"] = price if line["kind"] == "price" else weekly
    manual_event_fakes.write_event_version(folders, EVENT_ID, number, record)


def latest_origin(folders: manual_events.Folders, event_id: str = EVENT_ID) -> dict:
    """The {"id", "version", "sha256"} of the event's latest version, as a page would send it."""
    latest = event_follow_ups.latest_version(folders, event_id)
    return {key: latest[key] for key in event_follow_ups.ORIGIN_FIELDS}


def _origin(folders: manual_events.Folders, event_id: str, version: int | None, origin: dict | None) -> dict:
    if origin is not None:
        return origin
    if version is None:
        return latest_origin(folders, event_id)
    events, _ = manual_events.load_events(folders.events)
    entry = next(event for event in events if event["id"] == event_id)["versions"][version - 1]
    return {"id": event_id, "version": version, "sha256": entry["sha256"]}


def _parent(ledger: Path, fields: dict) -> str | None:
    if "parent_note_id" in fields:
        return fields["parent_note_id"]
    past = follow_ups.history(ledger, event_follow_ups.EVENTS)
    return past[-1]["note_id"] if past else None


def _thread_note(ledger: Path, event_id: str) -> str | None:
    past = follow_ups.history(ledger, event_follow_ups.EVENTS)
    notes = [record for record in past if record["record_kind"] == event_follow_ups.NOTE_KIND
             and record["about"]["id"] == event_id]
    return notes[-1]["note_id"] if notes else None


def note(ledger: Path, folders: manual_events.Folders, clock, *, version: int | None = None,
         origin: dict | None = None, request_id: str | None = None, event_id: str = EVENT_ID, **fields) -> dict:
    """Parse a JSON note body and save it through event_follow_ups: the origin is the latest version, or
    ``version``'s entry, or ``origin`` as given; the request id is a fresh secrets.token_hex(16) unless given; the
    parent is the ledger's latest record unless ``parent_note_id`` is given."""
    body = {"parent_note_id": _parent(ledger, fields), "request_id": request_id or secrets.token_hex(16),
            "origin": _origin(folders, event_id, version, origin), "follows": None, "text": NOTE, "question": None,
            "expectation": None, "check_by": None, **fields}
    payload = event_follow_ups.parse_note(json.dumps(body).encode("utf-8"))
    return event_follow_ups.save_note(ledger, folders, event_id, payload, ACCOUNT, clock)


def close(ledger: Path, folders: manual_events.Folders, clock, *, version: int | None = None,
          origin: dict | None = None, request_id: str | None = None, text: str = CLOSING,
          event_id: str = EVENT_ID, **fields) -> dict:
    """Parse a JSON closing body and save it through event_follow_ups, closing the thread at its latest note (or
    ``closes``); origin, request id and parent as for note."""
    body = {"parent_note_id": _parent(ledger, fields), "request_id": request_id or secrets.token_hex(16),
            "origin": _origin(folders, event_id, version, origin), "closes": _thread_note(ledger, event_id),
            "text": text, **fields}
    payload = event_follow_ups.parse_closing(json.dumps(body).encode("utf-8"))
    return event_follow_ups.save_closing(ledger, folders, event_id, payload, ACCOUNT, clock)
