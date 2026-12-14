"""Reading the long history of a weekly series (fuels-weekly-long-0.1): local files only, apart from the network.

`fuels long-history --series ID` reads the history file already kept in the weekly-files folder (the copy a 0.3 weekly
snapshot names) and writes every row of it, without the six-year window of the snapshot, as one write-once file in the
folder `weekly-long` beside the weekly folder. The writer is fuels_weekly_file; this module only reads.

This module imports no network module (never fuels_eia, fuels_weekly_eia, fuels_weekly_file, httpx or xlrd), so a page
read can never fetch or load xlrd. Like the snapshots, each file is named by the SHA-256 of its bytes and is verified on
every read: a file whose name, bytes, JSON or shape is wrong makes the whole read "changed" and withholds every value.
"""
import hashlib
from datetime import date
from pathlib import Path
import re

from . import bis_snapshot, fuels_snapshots

LONG_VERSION = "fuels-weekly-long-0.1"
LONG_DIR_NAME = "weekly-long"  # beside the weekly folder
_NAME = re.compile(r"[0-9a-f]{64}\.json")
_NOUN, _WITHHELD = "Long history", "every long-history figure"


def long_folder(weekly: Path) -> Path:
    """The folder of the long histories: the sibling of the weekly folder."""
    return Path(weekly).parent / LONG_DIR_NAME


def _empty(state: str, problem: str, long_id: str | None = None) -> dict:
    return {"state": state, "problem": problem, "long_id": long_id, "snapshot_id": None, "retrieved_on": "",
            "values": {}, "absent_fridays": []}


def _changed(name: str, why: str) -> dict:
    return _empty("changed", f"{_NOUN} {name[:12]} {why}; {_WITHHELD} is withheld.", name[:64])


def _well_formed(payload: dict) -> bool:
    """The shape the reader relies on: the ids, the day text, and each observation a day with a text or null."""
    observations, absent = payload.get("observations"), payload.get("absent_fridays")
    if not (isinstance(payload.get("series_id"), str) and isinstance(payload.get("retrieved_on"), str)
            and isinstance(payload.get("from_snapshot"), str) and isinstance(observations, list)
            and isinstance(absent, list)):
        return False
    try:
        for item in observations:
            day, text = item
            date.fromisoformat(day)
            if text is not None and not isinstance(text, str):
                return False
        for day in absent:
            date.fromisoformat(day)
        fuels_snapshots.values({"observations": observations})
    except (TypeError, ValueError, ArithmeticError):
        return False
    return True


def load_long(weekly: Path | None, series_id: str) -> dict:
    """The newest long history of `series_id` (by retrieved_on, then long_id), verified: {"state": "verified", "missing"
    or "changed", "problem", "long_id", "snapshot_id" (the 0.3 snapshot it came from), "retrieved_on", "values" (week
    -> Fraction or None), "absent_fridays" (ISO days)}. Reads local files only."""
    folder = long_folder(weekly) if weekly is not None else None
    files = sorted(p for p in folder.iterdir() if p.name.endswith(".json")) if folder is not None \
        and folder.is_dir() else []
    missing = (f"No long history of {series_id} on this machine. Run: python -m second_order fuels long-history "
               f"--series {series_id}")
    if not files:
        return _empty("missing", missing)
    held = []
    for path in files:
        if not _NAME.fullmatch(path.name):
            return _changed(path.name, "has a name that is not its content hash")
        data = path.read_bytes()
        long_id = path.name[:-len(".json")]
        if hashlib.sha256(data).hexdigest() != long_id:
            return _changed(long_id, "no longer matches its hash")
        try:
            payload = bis_snapshot._strict_json(data.decode("utf-8"), "long history")
        except (bis_snapshot.SnapshotRefused, UnicodeDecodeError):
            return _changed(long_id, "is not strict JSON")
        if not isinstance(payload, dict) or payload.get("long_version") != LONG_VERSION:
            return _changed(long_id, "is not a long history of the expected version")
        if not _well_formed(payload):
            return _changed(long_id, "does not have the shape of a long history")
        held.append({**payload, "long_id": long_id})
    own = [item for item in held if item["series_id"] == series_id]
    if not own:
        return _empty("missing", missing)
    newest = max(own, key=lambda item: (item["retrieved_on"], item["long_id"]))
    return {"state": "verified", "problem": None, "long_id": newest["long_id"], "snapshot_id": newest["from_snapshot"],
            "retrieved_on": newest["retrieved_on"],
            "values": fuels_snapshots.values({"observations": newest["observations"]}),
            "absent_fridays": list(newest["absent_fridays"])}
