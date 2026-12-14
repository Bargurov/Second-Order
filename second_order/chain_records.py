"""Append-only owner records of a general chain: reviews of a version and readings of its exposures (spec 6.1 to 6.5).

Mirrors event_chain_records (one new file per record, written exclusively, its id the digest of the record without the
id, the whole history verified on every read and save) and reuses its helpers. A reading is bound to what its page
showed: the save carries the basis_id the server issued with the view, the server's own basis is what the record keeps
as "seen", and a save on an earlier basis is a 409 that writes nothing. Each save carries a request id, which settles a
lost reply (record_after)."""
import json
import re
from datetime import timezone
from pathlib import Path
from typing import Literal, TypedDict

from .event_chain_records import (RecordRefused, VERSION_FILE, UNVERIFIABLE, NOT_SHAPED, _body, _count, _fields, _latest,
                                  _name, _sha, _text, record_id)
from .event_chain_text import owner_line, owner_notes
from .human_review import ReviewRefused, write_exclusively
from .model_draft import DraftRefused, strict_json
from .store import digest

RECORDS_DIR = Path(__file__).resolve().parent.parent / "data" / "chains"
REVIEW_VERSION = "event-chain-review-0.2"
READING_VERSION = "event-chain-reading-0.2"
STATUSES = ("approved", "needs_revision")
JUDGMENTS = ("holds", "offset", "neither", "not_sure")
REQUEST_ID = re.compile(r"[0-9a-f]{32}")
HORIZONS = ("short_term", "long_term")
REVIEW_FIELDS = ("request_id", "parent_review_id", "chain_sha256", "status", "notes")
READING_FIELDS = ("request_id", "parent_reading_id", "chain_sha256", "approval_id", "basis_id", "judgments", "line")
KINDS = {
    "reviews": {"version": REVIEW_VERSION, "id": "review_id", "parent": "parent_review_id"},
    "readings": {"version": READING_VERSION, "id": "reading_id", "parent": "parent_reading_id"},
}
COMMON_FIELDS = {"record_version", "chain_id", "sequence", "request_id", "chain", "account", "saved_at"}
RECORD_FIELDS = {
    "reviews": COMMON_FIELDS | {"review_id", "parent_review_id", "pin_sha256", "status", "notes"},
    "readings": COMMON_FIELDS | {"reading_id", "parent_reading_id", "approval_id", "basis_id", "seen", "horizon",
                                 "judgments", "line"},
}
BASIS_CHANGED = ("What this page showed has changed since it was loaded. Your draft is kept: review the change, then "
                 "save again.")
NO_APPROVAL = "The chain has no current approval, or it is not this one; reload to see it"
STALE = "The parent is not the latest {kind}; reload to see it"
CHAIN_CHANGED = "The chain changed since this page was loaded; reload to see its latest version"
RACE = "Another record was saved at the same time; reload to see it"
NOT_APPROVABLE = "The chain cannot be approved while its state is {state}: {reasons}"


class ChainCurrent(TypedDict):
    id: str
    version: int
    sha256: str
    pin_sha256: str
    state: str
    reasons: list[str]
    approval_id: str | None
    exposures: list[str]
    basis: dict
    basis_id: str
    horizon: dict
    quotes: list[str]
    allowed: str
    steps: int


def _shaped(record: dict, kind: str, chain_id: str) -> bool:
    """Whether a saved record holds exactly the fields written for its kind, each of the type read. Never raises."""
    if not _fields(record, RECORD_FIELDS[kind]) or type(record["sequence"]) is not int:
        return False
    chain, account = record["chain"], record["account"]
    if not (_fields(chain, ("id", "version", "sha256")) and chain["id"] == chain_id and _count(chain["version"])
            and _sha(chain["sha256"]) and _fields(account, ("user_id", "username"))
            and _name(account["user_id"]) and _name(account["username"]) and isinstance(record["saved_at"], str)
            and isinstance(record["request_id"], str) and REQUEST_ID.fullmatch(record["request_id"])):
        return False
    if kind == "reviews":
        return record["status"] in STATUSES and isinstance(record["notes"], str) and _sha(record["pin_sha256"])
    seen, found = record["seen"], record["judgments"]
    return (_sha(record["approval_id"]) and _sha(record["basis_id"]) and isinstance(seen, dict)
            and digest(seen) == record["basis_id"] and isinstance(record["horizon"], dict)
            and isinstance(record["line"], str) and isinstance(found, dict) and bool(found)
            and all(_name(key) and _fields(value, HORIZONS) and all(word in JUDGMENTS for word in value.values())
                    for key, value in found.items()))


def history(records: Path, kind: Literal["reviews", "readings"], chain_id: str) -> list[dict]:
    """Every saved record of one kind, oldest first, verified: numbering, content ids, the parent chain and each
    record's shape. Any failure refuses with 500 and nothing is repaired."""
    spec = KINDS[kind]
    folder = records / kind / chain_id
    if not folder.is_dir():
        return []
    names = sorted(path.name for path in folder.iterdir() if not path.name.startswith(".tmp-"))
    found: list[dict] = []
    for position, name in enumerate(names, start=1):
        match = VERSION_FILE.fullmatch(name)
        if not match or int(match.group(1)) != position:
            raise RecordRefused(500, f"The saved {kind} history is inconsistent: unexpected file {name}")
        try:
            record = strict_json((folder / name).read_bytes())
        except DraftRefused:
            raise RecordRefused(500, f"The saved {kind} history is inconsistent: {name} is not strict JSON") from None
        parent = found[-1][spec["id"]] if found else None
        if not isinstance(record, dict) or record.get("record_version") != spec["version"] \
                or record.get("chain_id") != chain_id or record.get("sequence") != position \
                or record.get(spec["parent"]) != parent or record.get(spec["id"]) != record_id(kind, record):
            raise RecordRefused(500, f"The saved {kind} history is inconsistent at record {position}")
        if not _shaped(record, kind, chain_id):
            raise RecordRefused(500, UNVERIFIABLE.format(kind=kind, position=position, why=NOT_SHAPED))
        found.append(record)
    return found


def record_after(records: Path, kind: Literal["reviews", "readings"], chain_id: str, parent: str | None) \
        -> tuple[dict | None, dict]:
    """(the one record whose parent is ``parent``, {"state", "problem", "latest"}). Settles a save whose reply was
    lost; on an unverifiable history there is no record and the state is "invalid"."""
    try:
        past = history(records, kind, chain_id)
    except RecordRefused as error:
        return None, {"state": "invalid", "problem": error.message, "latest": None}
    found = next((record for record in past if record[KINDS[kind]["parent"]] == parent), None)
    return found, {"state": "valid", "problem": None, "latest": _latest(past, kind)}


def _checked(records: Path, kind: str, current: ChainCurrent, payload: dict) -> list[dict]:
    """The checks both kinds share, in order: request id, a valid history, the parent, the chain version."""
    request = payload["request_id"]
    if not isinstance(request, str) or REQUEST_ID.fullmatch(request) is None:
        raise RecordRefused(422, "request_id must be 32 lowercase hexadecimal characters")
    past = history(records, kind, current["id"])
    latest = _latest(past, kind)
    if payload[KINDS[kind]["parent"]] != latest:
        raise RecordRefused(409, STALE.format(kind=kind[:-1]), latest)
    if payload["chain_sha256"] != current["sha256"]:
        raise RecordRefused(409, CHAIN_CHANGED, latest)
    return past


def _store(records: Path, kind: str, current: ChainCurrent, record: dict) -> dict:
    spec = KINDS[kind]
    record[spec["id"]] = record_id(kind, record)
    if not _shaped(record, kind, current["id"]):  # An append-only record that history would refuse is never written.
        raise RecordRefused(500, f"The {kind[:-1]} to save is not the shape this version reads; nothing was written")
    data = (json.dumps(record, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")
    try:
        write_exclusively(records / kind / current["id"], f"{record['sequence']:06d}.json", data)
    except ReviewRefused as error:
        if error.status != 409:
            raise RecordRefused(error.status, str(error)) from None
        try:
            latest = _latest(history(records, kind, current["id"]), kind)
        except RecordRefused:
            latest = None
        raise RecordRefused(409, RACE, latest) from None
    return record


def _common(kind: str, current: ChainCurrent, past: list[dict], payload: dict, account: dict, clock) -> dict:
    return {
        "record_version": KINDS[kind]["version"], "chain_id": current["id"], "sequence": len(past) + 1,
        KINDS[kind]["parent"]: _latest(past, kind), "request_id": payload["request_id"],
        "chain": {"id": current["id"], "version": current["version"], "sha256": current["sha256"]},
        "account": {"user_id": account["user_id"], "username": account["username"]},
        "saved_at": clock().astimezone(timezone.utc).isoformat(),
    }


def save_review(records: Path, current: ChainCurrent, body: bytes, account: dict, clock) -> dict:
    payload = _body(body, REVIEW_FIELDS, "review")
    past = _checked(records, "reviews", current, payload)
    status = payload["status"]
    if status not in STATUSES:
        raise RecordRefused(422, f"status must be one of {', '.join(STATUSES)}")
    if status == "approved" and current["state"] not in ("available", "newer_held"):
        raise RecordRefused(409, NOT_APPROVABLE.format(state=current["state"].replace("_", " "),
                                                       reasons="; ".join(current["reasons"])), _latest(past, "reviews"))
    notes = _text(lambda: owner_notes(payload["notes"], quotes=current["quotes"], steps=current["steps"]))
    if past and (past[-1]["status"], past[-1]["notes"], past[-1]["chain"]["sha256"]) \
            == (status, notes, current["sha256"]):
        raise RecordRefused(422, "This review is identical to the latest one")
    record = _common("reviews", current, past, payload, account, clock)
    record.update(pin_sha256=current["pin_sha256"], status=status, notes=notes)
    return _store(records, "reviews", current, record)


def _judgments(value: object, exposures: list[str]) -> dict:
    if not isinstance(value, dict) or set(value) != set(exposures):
        raise RecordRefused(422, "judgments must name exactly the chain's exposures: " + ", ".join(exposures))
    for ident, pair in value.items():
        if not isinstance(pair, dict) or set(pair) != set(HORIZONS):
            raise RecordRefused(422, f"{ident} needs exactly {' and '.join(HORIZONS)}")
        for horizon in HORIZONS:
            if pair[horizon] not in JUDGMENTS:
                raise RecordRefused(422, f"{ident} {horizon} must be one of {', '.join(JUDGMENTS)}")
    return {ident: {horizon: value[ident][horizon] for horizon in HORIZONS} for ident in exposures}


def save_reading(records: Path, current: ChainCurrent, body: bytes, account: dict, clock) -> dict:
    payload = _body(body, READING_FIELDS, "reading")
    past = _checked(records, "readings", current, payload)
    latest = _latest(past, "readings")
    if current["approval_id"] is None or payload["approval_id"] != current["approval_id"]:
        raise RecordRefused(409, NO_APPROVAL, latest)
    if payload["basis_id"] != current["basis_id"]:
        raise RecordRefused(409, BASIS_CHANGED, latest)
    found = _judgments(payload["judgments"], current["exposures"])
    line = _text(lambda: owner_line(payload["line"], quotes=current["quotes"], allowed=current["allowed"],
                                    steps=current["steps"]))
    if past and (past[-1]["judgments"], past[-1]["line"], past[-1]["basis_id"]) \
            == (found, line, current["basis_id"]):
        raise RecordRefused(422, "This reading is identical to the latest one")
    record = _common("readings", current, past, payload, account, clock)
    record.update(approval_id=current["approval_id"], basis_id=current["basis_id"], seen=current["basis"],
                  horizon=current["horizon"], judgments=found, line=line)
    return _store(records, "readings", current, record)
