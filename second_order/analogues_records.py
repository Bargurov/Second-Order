"""Stored analogue reports (plan Task 6): written once, on an explicit local request, never overwritten.

A request is exactly {"store_report": true, "week": "YYYY-MM-DD"}: the server computes the report itself (the view's,
from the long history and the frozen method), and a client's report is never accepted. The record is
<records>/<record_id>.json, where record_id is the SHA-256 of the canonical JSON of {method file SHA-256, long_id,
series_id, week, report}; computed_at is not part of it, so the same inputs give the same id and the first time is kept.
A record is written to a hidden temporary file and hard-linked to its name, which fails if the name exists: it is
complete or absent, then read-only. A record that does not verify is named, kept and never overwritten: the stored
list is withheld (the live report stands) and no new record is written until it verifies (409). Verification detects
accidental change, not deliberate forgery: anyone who can write the folder can recompute an id, and computed_at is
outside the id by design. Reading imports no network module.
"""
from datetime import date, datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile

from .store import canonical
from .analogues_method import ROOT, AnaloguesRefused

RECORDS_DIR = ROOT / "data" / "analogues" / "reports"
RECORD_VERSION = "analogues-record-0.1"
REQUEST_KEYS = {"store_report", "week"}
MAX_BODY = 100
HEADER = "x-second-order-analogues"
IDENTITY_KEYS = ("method_sha256", "long_id", "series_id", "week", "report")
RECORD_KEYS = {"record_version", "record_id", "computed_at", *IDENTITY_KEYS}
_NAME = re.compile(r"[0-9a-f]{64}\.json")
_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _strict_json(text: str) -> object:
    """JSON with no repeated key and no NaN or Infinity; ValueError otherwise."""
    def pairs(items: list) -> dict:
        if len({key for key, _ in items}) != len(items):
            raise ValueError("a key is repeated")
        return dict(items)

    def constant(name: str):
        raise ValueError(f"{name} is not JSON")
    return json.loads(text, object_pairs_hook=pairs, parse_constant=constant)


def _moment(value: object) -> datetime | None:
    try:
        moment = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return moment if moment.utcoffset() is not None else None


def week_of(text: object) -> date:
    """A week asked for as YYYY-MM-DD; 422 with words otherwise (the view checks that it is a Friday)."""
    if not isinstance(text, str) or not _DAY.fullmatch(text):
        raise AnaloguesRefused(422, f"the week must be written YYYY-MM-DD, the Friday it ends on: {text!r}")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise AnaloguesRefused(422, f"the week {text} is not a calendar date") from None


def parse_request(data: bytes) -> date:
    """The week of an exact store request; 422 for anything else, a client's report included."""
    try:
        payload = _strict_json(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise AnaloguesRefused(422, 'the request must be strict JSON: {"store_report": true, "week": "YYYY-MM-DD"}') \
            from None
    if not isinstance(payload, dict) or set(payload) != REQUEST_KEYS:
        raise AnaloguesRefused(422, "the request must hold exactly store_report and week; the server computes the "
                                    "report itself")
    if payload["store_report"] is not True:
        raise AnaloguesRefused(422, "store_report must be true")
    return week_of(payload["week"])


def method_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def identity_of(method_sha: str, long_id: str, series_id: str, week: date, report: dict) -> dict:
    return {"method_sha256": method_sha, "long_id": long_id, "series_id": series_id, "week": week.isoformat(),
            "report": report}


def record_id(identity: dict) -> str:
    return hashlib.sha256(canonical(identity).encode("utf-8")).hexdigest()


def write_once(path: Path, data: bytes) -> bool:
    """Create `path` with `data` unless it exists: complete or absent, then read-only. True if written now.

    The pattern of bis_snapshot and market_store.write_exclusive, kept here for bytes and without the latter's
    exclusive-create fallback, which could leave a partial record; market_store is not on a read route's imports.
    A temporary that cannot be removed after the link is left (readers skip hidden names): the record stands.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=f".{path.name}-", suffix=".tmp", dir=path.parent)
    linked = False
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        try:
            os.link(temporary, path)
            linked = True
        except FileExistsError:
            return False
    finally:
        try:
            os.remove(temporary)
        except OSError:
            if not linked:
                raise
    os.chmod(path, stat.S_IREAD)
    return True


def _agrees(record: dict) -> bool:
    """The record's own report is for its week, series and long history."""
    report = record["report"]
    target, data = (report.get("target"), report.get("data")) if isinstance(report, dict) else (None, None)
    return (isinstance(target, dict) and isinstance(data, dict) and target.get("week") == record["week"]
            and data.get("series_id") == record["series_id"] and data.get("long_id") == record["long_id"])


def read_record(path: Path) -> dict:
    """A stored record, verified; AnaloguesRefused 409 naming it otherwise."""
    def bad(why: str) -> AnaloguesRefused:
        return AnaloguesRefused(409, f"Stored analogue report {path.name[:12]} {why}; it is kept and not overwritten, "
                                     f"and no stored report is shown until it verifies.")
    if not _NAME.fullmatch(path.name) or not path.is_file():
        raise bad("is not a stored report (a record's name is its record id)")
    data = path.read_bytes()
    try:
        record = _strict_json(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise bad("is not strict JSON") from None
    if not isinstance(record, dict) or set(record) != RECORD_KEYS or record["record_version"] != RECORD_VERSION:
        raise bad("does not have the shape of a stored report")
    if data != canonical(record).encode("utf-8"):
        raise bad("is not in the form it was written in")
    if record["record_id"] != path.name[:-len(".json")] or \
            record_id({key: record[key] for key in IDENTITY_KEYS}) != record["record_id"]:
        raise bad("no longer matches its record id")
    if not _agrees(record) or _moment(record["computed_at"]) is None:
        raise bad("does not agree with its own report or time")
    return record


def read_all(folder: Path) -> list[dict]:
    """Every stored record, verified; hidden names (a write cut off before its rename) are skipped."""
    if not Path(folder).is_dir():
        return []
    return [read_record(path) for path in sorted(Path(folder).iterdir()) if not path.name.startswith(".")]


def stored_for(series_id: str, week: date, folders, current_report: dict, method_sha: str | None = None) -> list[dict]:
    """The stored reports of the series and week, oldest first. "current" when the record was made from the same long
    history, method file (`method_sha`, the SHA-256 of the file the current report used) and report as the current
    one; "earlier" otherwise, with what differs. Each keeps its own report, never recomputed. Reads only."""
    method_now = method_sha or method_sha256(folders.method)
    long_now = current_report["data"]["long_id"]
    items = []
    for record in sorted(read_all(folders.records), key=lambda item: (_moment(item["computed_at"]), item["record_id"])):
        if record["series_id"] != series_id or record["week"] != week.isoformat():
            continue
        differs = [name for name, same in (("long_history", record["long_id"] == long_now),
                                           ("method", record["method_sha256"] == method_now),
                                           ("report", record["report"] == current_report)) if not same]
        items.append({"record_id": record["record_id"], "computed_at": record["computed_at"],
                      "standing": "earlier" if differs else "current", "differs": differs, "report": record["report"]})
    return items


def store(series_id: str, data: bytes, folders, clock) -> dict:
    """Store the server's own report for the week asked for: {"created", "record_id", "computed_at"}. An existing
    record is reused with its first time and bytes. Every check runs before anything is written."""
    from .analogues_view import known, view  # imported here: the view lists the stored reports
    known(series_id)
    week = parse_request(data)
    page = view(series_id, week, folders)  # 404, 422 and 503 raise, as for a read; verifies every stored record
    if page["state"] != "ready":
        raise AnaloguesRefused(409, f"no report can be stored: {page['problem']}")
    if page["stored_problem"]:
        raise AnaloguesRefused(409, f"no report is stored while a stored record does not verify: "
                                    f"{page['stored_problem']}")
    before = page["method_sha256"]  # read by the view before it parsed the method
    if method_sha256(folders.method) != before:
        raise AnaloguesRefused(409, "the method file changed while the report was made; nothing was stored")
    moment = clock()
    if moment.utcoffset() is None:
        raise AnaloguesRefused(500, "the server's clock gives no time zone; nothing was stored")
    report = page["report"]
    identity = identity_of(before, report["data"]["long_id"], series_id, week, report)
    made = {"record_version": RECORD_VERSION, "record_id": record_id(identity), "computed_at": moment.isoformat(),
            **identity}
    path = Path(folders.records) / f"{made['record_id']}.json"
    if write_once(path, canonical(made).encode("utf-8")):
        return {"created": True, "record_id": made["record_id"], "computed_at": made["computed_at"]}
    kept = read_record(path)  # written first by an identical request: its own time and bytes stand
    try:
        os.chmod(path, stat.S_IREAD)
    except OSError:
        pass  # the record verifies; read-only is a guard, not its proof
    return {"created": False, "record_id": kept["record_id"], "computed_at": kept["computed_at"]}
