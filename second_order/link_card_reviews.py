"""The owner's review ledger for the link cards of one report (link-card-review-decision-0.1), its page view and its
export (link-card-review-export-0.1).

The cards are the assistant's, committed under content/link-cards/<anchor id>/ and checked by link_cards; a card file
never holds a decision. Decisions live here, below the records folder (data/link-cards by default, never committed):

- records/owner.json, written once by the owner by hand: {"user_id": the owner's account, "public_name": the name the
  owner approves for publication}. Only that signed-in account may save a decision; without the file nothing is saved.
- records/<anchor id>/decisions/000001.json, ...: one ledger per report, across all its cards and revisions. Each
  decision is a new file, written exclusively and never rewritten. It names the record before it
  (previous_decision_id) and the card's latest earlier decision (supersedes), and its id is the digest of the record
  without the id.
- records/<anchor id>/head.json (link-card-review-head-0.1): the ledger head, {"sequence", "decision_id"} of the last
  committed decision. A save writes its decision first and then replaces the head atomically; the decision counts only
  once the head names it. Because every decision's id covers the one before it, the head pins the whole chain: a lost
  last or only decision, a lost head, and a save interrupted between its decision and its head are all detected.

A decision is bound to the exact card revision (id, version and the SHA-256 the index lists) and to its evidence (every
figure and passage of that revision, each by the SHA-256 of its canonical JSON). verified is allowed only on a card the
validator accepts as affected, which needs direct evidence on every step of its path; evidence_checked confirms a
hypothesis card's cited evidence and keeps its label (may_be_affected); a rejection needs a reason. A save names the
revision, evidence and latest decision the page loaded: if any of them is no longer current, it is a 409 and nothing
is written.

The history is verified on every read, save and export: numbering, ids, the chain of records, each record's shape, its
binding to a published revision, and the head naming the last decision. A new ledger, with no decision and no head, is
valid and empty. A history that cannot be verified in full is shown as an error and refuses saves and the export;
nothing is repaired. The
export holds every decision of the report, with each one's public reviewer name and none of the account details, and
the same history always gives the same bytes.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
import re
import threading
import unicodedata
import uuid
from pathlib import Path

from . import bis_snapshot, link_cards as lc
from .human_review import ReviewRefused as WriteRefused, write_exclusively
from .store import digest

RECORDS_DIR = Path(__file__).resolve().parents[1] / "data" / "link-cards"
OWNER_FILE = "owner.json"
DECISIONS_DIR = "decisions"
HEAD_FILE = "head.json"
HEAD_VERSION = "link-card-review-head-0.1"
HEAD_FIELDS = {"head_version", "anchor_id", "sequence", "decision_id"}
DECISION_VERSION = "link-card-review-decision-0.1"
VIEW_VERSION = "link-card-review-view-0.1"
EXPORT_VERSION = "link-card-review-export-0.1"
DECISIONS = ("verified", "evidence_checked", "rejected")
ALLOWED = {"affected": ("verified", "rejected"), "may_be_affected": ("evidence_checked", "rejected")}
BODY_FIELDS = ("card_version", "card_sha256", "evidence_sha256", "supersedes", "decision", "reason")
RECORD_FIELDS = {"record_version", "decision_id", "sequence", "previous_decision_id", "anchor_id", "card", "evidence",
                 "label", "decision", "reason", "supersedes", "reviewer", "account", "decided_at"}
MAX_REASON = 1000
MAX_NAME = 80
MAX_BODY = 4096
RECORD_FILE = re.compile(r"(\d{6})\.json")
ANCHOR_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SHA256 = re.compile(r"[0-9a-f]{64}")
NO_OWNER = ("No owner is set for link-card reviews, so no decision can be saved. Write owner.json in the review "
            "records folder (data/link-cards by default) with your account's user_id and the public reviewer name you "
            "approve: {\"user_id\": \"...\", \"public_name\": \"...\"}")
UNVERIFIED = "The saved decision history cannot be verified in full: "
# One save at a time in this process, and no read between a save's decision and its head.
_LEDGER = threading.RLock()


class ReviewRefused(Exception):
    """A refused read, save or export. ``latest`` is the card's latest decision id on a 409, so a page can reload."""

    def __init__(self, status: int, message: str, latest: str | None = None):
        super().__init__(message)
        self.status, self.message, self.latest = status, message, latest


@dataclass(frozen=True)
class Owner:
    user_id: str
    public_name: str


def now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------- the owner

def _plain(value: object, limit: int, *, lines: bool = False) -> bool:
    """Non-empty text within the limit, without surrounding space or control characters (newlines with ``lines``)."""
    return (isinstance(value, str) and value == value.strip() and 0 < len(value) <= limit
            and not any(unicodedata.category(char) == "Cc" and not (lines and char == "\n") for char in value))


def read_owner(records: Path) -> Owner:
    """The owner the local owner file names, or 503 naming the file (never its full path, which the page would show)."""
    path = Path(records) / OWNER_FILE
    refusal = ReviewRefused(503, NO_OWNER)
    try:
        raw = bis_snapshot._strict_json(path.read_bytes().decode("utf-8"), OWNER_FILE)
    except (OSError, UnicodeDecodeError, bis_snapshot.SnapshotRefused):
        raise refusal from None
    if not (isinstance(raw, dict) and set(raw) == {"user_id", "public_name"} and _plain(raw["user_id"], 64)
            and _plain(raw["public_name"], MAX_NAME)):
        raise refusal
    return Owner(user_id=raw["user_id"], public_name=raw["public_name"])


def check_owner(records: Path, identity, accounts_enabled: bool) -> Owner:
    """The owner, when the signed-in account is the one the owner file names; otherwise 503 (no accounts, no owner
    file) or 403 (another account)."""
    if not accounts_enabled:
        raise ReviewRefused(503, "This server runs without accounts; only the signed-in owner can save a decision")
    owner = read_owner(records)
    if identity is None or identity.user_id != owner.user_id:
        raise ReviewRefused(403, "Only the owner named in the owner file can save a decision; this account can read "
                                 "the cards")
    return owner


# ---------------------------------------------------------------- the report and its evidence

def load(content: Path, anchor: str, transmission) -> dict:
    """One report's cards, checked by link_cards.load_report; 404 for an unknown report, 500 for one that fails."""
    if not (isinstance(anchor, str) and ANCHOR_ID.fullmatch(anchor)
            and (Path(content) / anchor / lc.INDEX_FILE).is_file()):
        raise ReviewRefused(404, "Unknown link-card report")
    folder = Path(content) / anchor
    try:
        return lc.load_report(folder, transmission)
    except lc.LinkCardRefused as exc:
        raise ReviewRefused(500, f"The link cards could not be verified: {exc}") from None


def _sha(value) -> str:
    return bis_snapshot.sha256(bis_snapshot.canonical(value))


def evidence_of(card: dict) -> dict:
    """Every figure and passage of a card revision, in the card's order, each by the SHA-256 of its canonical JSON."""
    items = [{"id": item["id"], "kind": kind, "sha256": _sha(item)}
             for kind, group in (("figure", "figures"), ("passage", "passages")) for item in card[group]]
    return {"sha256": _sha(items), "items": items}


def _revisions(report: dict, card_id: str) -> list[dict]:
    entry = next(item for item in report["index"]["cards"] if item["id"] == card_id)
    return entry["versions"]


# ---------------------------------------------------------------- the history

def decision_id(record: dict) -> str:
    return digest({key: value for key, value in record.items() if key != "decision_id"})


def _folder(records: Path, report: dict) -> Path:
    return Path(records) / report["index"]["anchor"]["id"] / DECISIONS_DIR


def _when(value: object) -> bool:
    try:
        return isinstance(value, str) and datetime.fromisoformat(value).tzinfo is not None
    except ValueError:
        return False


def _shaped(record: object, report: dict) -> str | None:
    """Why a saved record is not one this code writes for this report, or None."""
    if not isinstance(record, dict) or set(record) != RECORD_FIELDS or record["record_version"] != DECISION_VERSION:
        return "is not the shape this version reads"
    if record["anchor_id"] != report["index"]["anchor"]["id"]:
        return "belongs to another report"
    card, evidence = record["card"], record["evidence"]
    if not (isinstance(card, dict) and set(card) == {"id", "version", "sha256"} and card["id"] in report["cards"]
            and type(card["version"]) is int and 1 <= card["version"] <= len(report["cards"][card["id"]])):
        return "names a card revision that is not published"
    raw = report["cards"][card["id"]][card["version"] - 1]
    if card["sha256"] != _revisions(report, card["id"])[card["version"] - 1]["sha256"]:
        return "names a card revision by another SHA-256"
    if evidence != evidence_of(raw):
        return "is not bound to that revision's evidence"
    if record["label"] != raw["effect_state"]:
        return "carries another label than its revision"
    if record["decision"] not in ALLOWED[raw["effect_state"]]:
        return "holds a decision that is not allowed for its revision's label"
    reason = record["reason"]
    if not (reason == "" or _plain(reason, MAX_REASON, lines=True)) or (record["decision"] == "rejected"
                                                                         and reason == ""):
        return "holds a reason that is not allowed"
    reviewer, account = record["reviewer"], record["account"]
    if not (isinstance(reviewer, dict) and set(reviewer) == {"public_name"} and _plain(reviewer["public_name"], MAX_NAME)
            and isinstance(account, dict) and set(account) == {"user_id", "username"}
            and _plain(account["user_id"], 64) and _plain(account["username"], 64)):
        return "does not name its reviewer"
    if not _when(record["decided_at"]):
        return "does not hold its time"
    return None


def _head(records: Path, report: dict) -> dict | None:
    """The ledger head, or None when there is none; a head that is not the shape this code writes is a 500."""
    path = _folder(records, report).parent / HEAD_FILE
    if not path.exists():
        return None
    try:
        head = bis_snapshot._strict_json(path.read_bytes().decode("utf-8"), HEAD_FILE)
    except (OSError, UnicodeDecodeError, bis_snapshot.SnapshotRefused):
        head = None
    if not (isinstance(head, dict) and set(head) == HEAD_FIELDS and head["head_version"] == HEAD_VERSION
            and head["anchor_id"] == report["index"]["anchor"]["id"] and type(head["sequence"]) is int
            and head["sequence"] >= 1 and isinstance(head["decision_id"], str) and SHA256.fullmatch(head["decision_id"])):
        raise ReviewRefused(500, f"{UNVERIFIED}the ledger head {HEAD_FILE} cannot be read")
    return head


def _write_head(records: Path, report: dict, record: dict) -> None:
    """Replace the ledger head atomically with one naming ``record``: a complete file, renamed over the old one."""
    folder = _folder(records, report).parent
    data = json.dumps({"head_version": HEAD_VERSION, "anchor_id": record["anchor_id"], "sequence": record["sequence"],
                       "decision_id": record["decision_id"]}, sort_keys=True, indent=1) + "\n"
    temporary = folder / f".tmp-head-{uuid.uuid4().hex}"
    try:
        with open(temporary, "x", encoding="utf-8", newline="\n") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, folder / HEAD_FILE)
    finally:
        temporary.unlink(missing_ok=True)


def history(records: Path, report: dict) -> list[dict]:
    """Every saved decision of the report, oldest first, verified, up to the decision the ledger head names; any failure
    is a 500 and nothing is repaired. No decision and no head is a new, empty ledger."""
    with _LEDGER:
        found = _records(records, report)
        head = _head(records, report)
    if head is None:
        if found:
            raise ReviewRefused(500, f"{UNVERIFIED}decisions are saved but the ledger head {HEAD_FILE} is missing, so a "
                                     "lost decision could not be detected")
        return found
    if len(found) < head["sequence"]:
        raise ReviewRefused(500, f"{UNVERIFIED}the ledger head names {head['sequence']} decisions but only "
                                 f"{len(found)} are saved; a decision is missing")
    if len(found) > head["sequence"]:
        raise ReviewRefused(500, f"{UNVERIFIED}decision {head['sequence'] + 1} is saved but not in the ledger head; a "
                                 "save was interrupted, or the head was put back")
    if found[-1]["decision_id"] != head["decision_id"]:
        raise ReviewRefused(500, f"{UNVERIFIED}the ledger head names another last decision")
    return found


def _records(records: Path, report: dict) -> list[dict]:
    """Every decision file of the report, oldest first, each verified with the chain before it."""
    folder = _folder(records, report)
    if not folder.exists():
        return []
    try:
        names = sorted(path.name for path in folder.iterdir() if not path.name.startswith(".tmp-"))
    except OSError as exc:
        raise ReviewRefused(500, f"The saved decision history cannot be read ({type(exc).__name__})") from None
    found: list[dict] = []
    latest: dict[str, str] = {}
    for position, name in enumerate(names, start=1):
        match = RECORD_FILE.fullmatch(name)
        if not match or int(match.group(1)) != position:
            raise ReviewRefused(500, f"The saved decision history is inconsistent: unexpected file {name}")
        problem = f"The saved decision history cannot be verified: record {position}"
        try:
            record = bis_snapshot._strict_json((folder / name).read_bytes().decode("utf-8"), name)
        except (OSError, UnicodeDecodeError, bis_snapshot.SnapshotRefused):
            raise ReviewRefused(500, f"{problem} cannot be read as strict JSON") from None
        why = _shaped(record, report)
        if why is not None:
            raise ReviewRefused(500, f"{problem} {why}")
        if record["sequence"] != position or record["decision_id"] != decision_id(record):
            raise ReviewRefused(500, f"{problem} does not hold its own number and content id")
        if record["previous_decision_id"] != (found[-1]["decision_id"] if found else None):
            raise ReviewRefused(500, f"{problem} does not follow the record before it")
        if record["supersedes"] != latest.get(record["card"]["id"]):
            raise ReviewRefused(500, f"{problem} does not follow its card's latest decision")
        found.append(record)
        latest[record["card"]["id"]] = record["decision_id"]
    return found


def _latest(past: list[dict], card_id: str) -> str | None:
    return next((item["decision_id"] for item in reversed(past) if item["card"]["id"] == card_id), None)


def binding(report: dict, records: Path, card_id: str, past: list[dict] | None = None) -> dict:
    """What a save of this card must name: its current revision, that revision's evidence and its latest decision."""
    past = history(records, report) if past is None else past
    current = report["cards"][card_id][-1]
    return {"card_version": current["version"], "card_sha256": _revisions(report, card_id)[-1]["sha256"],
            "evidence_sha256": evidence_of(current)["sha256"], "supersedes": _latest(past, card_id)}


# ---------------------------------------------------------------- a save

def _body(body: bytes) -> dict:
    if len(body) > MAX_BODY:
        raise ReviewRefused(413, f"A decision is limited to {MAX_BODY} bytes")
    try:
        payload = bis_snapshot._strict_json(body.decode("utf-8"), "decision")
    except (UnicodeDecodeError, bis_snapshot.SnapshotRefused):
        raise ReviewRefused(422, "A decision must be strict JSON") from None
    if not isinstance(payload, dict) or set(payload) != set(BODY_FIELDS):
        raise ReviewRefused(422, f"A decision must contain exactly {', '.join(BODY_FIELDS)}")
    if type(payload["card_version"]) is not int or not all(
            isinstance(payload[key], str) and SHA256.fullmatch(payload[key]) for key in ("card_sha256",
                                                                                          "evidence_sha256")):
        raise ReviewRefused(422, "A decision names its card revision by version and SHA-256, and its evidence by "
                                 "SHA-256")
    if payload["supersedes"] is not None and not (isinstance(payload["supersedes"], str)
                                                  and SHA256.fullmatch(payload["supersedes"])):
        raise ReviewRefused(422, "supersedes is null or the id of the card's latest decision")
    if payload["decision"] not in DECISIONS:
        raise ReviewRefused(422, f"decision must be one of {', '.join(DECISIONS)}")
    if not isinstance(payload["reason"], str):
        raise ReviewRefused(422, "reason must be text")
    reason = payload["reason"].strip()
    if reason and not _plain(reason, MAX_REASON, lines=True):
        raise ReviewRefused(422, f"reason must be at most {MAX_REASON} characters, without control characters")
    return payload | {"reason": reason}


def _append(records: Path, report: dict, card_id: str, body: bytes, owner: Owner, account: dict, clock) -> dict:
    if card_id not in report["cards"]:
        raise ReviewRefused(404, "Unknown card of this report")
    payload = _body(body)
    past = history(records, report)
    current = binding(report, records, card_id, past)
    latest = current["supersedes"]
    if (payload["card_version"], payload["card_sha256"]) != (current["card_version"], current["card_sha256"]):
        raise ReviewRefused(409, f"The card changed since this page was loaded: revision {current['card_version']} is "
                                 "current. Reload to review it; nothing was saved", latest)
    if payload["evidence_sha256"] != current["evidence_sha256"]:
        raise ReviewRefused(409, "The card's evidence changed since this page was loaded; reload to review it. Nothing "
                                 "was saved", latest)
    if payload["supersedes"] != latest:
        raise ReviewRefused(409, "A newer decision on this card was saved since this page was loaded; reload to see "
                                 "it. Nothing was saved", latest)
    raw = report["cards"][card_id][-1]
    label, decision, reason = raw["effect_state"], payload["decision"], payload["reason"]
    if decision not in ALLOWED[label]:
        allowed = " or ".join(ALLOWED[label])
        raise ReviewRefused(422, f"{decision} is not allowed on this card: it is labelled {label}, which allows "
                                 f"{allowed}. verified is only for an affected card whose every step rests on direct "
                                 "evidence; evidence_checked keeps a hypothesis label")
    if decision == "rejected" and not reason:
        raise ReviewRefused(422, "A rejection needs a reason")
    previous = next((item for item in reversed(past) if item["decision_id"] == latest), None)
    if previous is not None and previous["card"]["sha256"] == current["card_sha256"] \
            and (previous["decision"], previous["reason"]) == (decision, reason):
        raise ReviewRefused(422, "This decision is identical to the latest one on this revision")
    record = {
        "record_version": DECISION_VERSION, "sequence": len(past) + 1,
        "previous_decision_id": past[-1]["decision_id"] if past else None,
        "anchor_id": report["index"]["anchor"]["id"],
        "card": {"id": card_id, "version": current["card_version"], "sha256": current["card_sha256"]},
        "evidence": evidence_of(raw), "label": label, "decision": decision, "reason": reason, "supersedes": latest,
        "reviewer": {"public_name": owner.public_name},
        "account": {"user_id": account["user_id"], "username": account["username"]},
        "decided_at": clock().astimezone(timezone.utc).isoformat(),
    }
    record["decision_id"] = decision_id(record)
    data = (json.dumps(record, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")
    name = f"{record['sequence']:06d}.json"
    try:
        write_exclusively(_folder(records, report), name, data)
    except WriteRefused as exc:
        if exc.status != 409:
            raise ReviewRefused(exc.status, str(exc)) from None
        raise ReviewRefused(409, "Another decision was saved at the same time; reload to see it. Nothing was saved",
                            latest) from None
    try:  # The decision counts only once the head names it.
        _write_head(records, report, record)
    except OSError as exc:
        try:  # This save's own decision, not yet committed: taken back, so the ledger stays whole.
            (_folder(records, report) / name).unlink()
        except OSError:
            raise ReviewRefused(500, f"The decision was written but the ledger head could not be updated "
                                     f"({type(exc).__name__}); the ledger refuses saves and the export until it is "
                                     "checked") from None
        raise ReviewRefused(500, f"The ledger head could not be updated ({type(exc).__name__}); nothing was saved. "
                                 "Reload before saving again") from None
    return record


def save_decision(records: Path, report: dict, card_id: str, body: bytes, owner: Owner, account: dict, clock) -> dict:
    """Append one decision of the owner on one card's current revision, or refuse it with nothing written. One save at a
    time: the history is read, the decision written and the head replaced without another save or read between."""
    with _LEDGER:
        return _append(records, report, card_id, body, owner, account, clock)


# ---------------------------------------------------------------- the public form, the view and the export

def public(record: dict, report: dict, past: list[dict]) -> dict:
    """A decision as the page and the export show it: its public reviewer name, never its account."""
    later = next((item["decision_id"] for item in past[record["sequence"]:]
                  if item["card"]["id"] == record["card"]["id"]), None)
    card, evidence = record["card"], record["evidence"]
    title = report["cards"][card["id"]][card["version"] - 1]["title"]
    return {"decision_id": record["decision_id"], "sequence": record["sequence"],
            "previous_decision_id": record["previous_decision_id"],
            "card": {"id": card["id"], "version": card["version"], "sha256": card["sha256"], "title": title},
            "label": record["label"],
            "evidence": {"sha256": evidence["sha256"],
                         "items": [{"id": item["id"], "kind": item["kind"], "sha256": item["sha256"]}
                                   for item in evidence["items"]]},
            "decision": record["decision"],
            "reason": record["reason"], "supersedes": record["supersedes"], "superseded_by": later,
            "reviewer": dict(record["reviewer"]), "decided_at": record["decided_at"]}


def view(report: dict, records: Path, owner: dict) -> dict:
    """The page's read: every card with its current revision, its decisions and the binding a save must name.
    ``owner`` says whether the reader may save ({"can_save", "public_name", "problem"}). An unreadable history is shown
    as invalid, without decisions; nothing is written."""
    try:
        past, state, problem = history(records, report), "valid", None
    except ReviewRefused as exc:
        past, state, problem = [], "invalid", exc.message
    cards = []
    for entry in report["index"]["cards"]:
        card_id, revisions = entry["id"], report["cards"][entry["id"]]
        current = revisions[-1]
        decisions = []
        for record in past:
            if record["card"]["id"] != card_id:
                continue
            shown = public(record, report, past)
            shown["state"] = "superseded" if shown["superseded_by"] is not None else (
                "current" if record["card"]["version"] == current["version"] else "earlier_revision")
            decisions.append(shown)
        cards.append({"id": card_id, "title": current["title"], "label": current["effect_state"],
                      "card": current, "evidence": evidence_of(current),
                      "revisions": [{"version": raw["version"], "sha256": listed["sha256"], "title": raw["title"],
                                     "label": raw["effect_state"]} for raw, listed in zip(revisions, entry["versions"])],
                      "allowed": list(ALLOWED[current["effect_state"]]), "decisions": decisions,
                      "binding": binding(report, records, card_id, past)})
    return {"view_version": VIEW_VERSION, "provider_called": False, "anchor": dict(report["index"]["anchor"]),
            "owner": dict(owner), "history": {"state": state, "problem": problem, "decisions": len(past)},
            "cards": cards}


def export(report: dict, records: Path) -> dict:
    """Every decision of the report, across all its cards and revisions, rejections and superseded decisions
    included, in the ledger's order. There is no filter. An unreadable history refuses the export."""
    past = history(records, report)
    return {"export_version": EXPORT_VERSION, "anchor": dict(report["index"]["anchor"]),
            "decision_count": len(past), "last_decision_id": past[-1]["decision_id"] if past else None,
            "decisions": [public(record, report, past) for record in past]}


def export_bytes(content: Path, records: Path, anchor: str, transmission) -> bytes:
    """The export's exact bytes: UTF-8 JSON, two-space indentation, keys in a fixed order, LF line ends, one final
    newline. Nothing in it depends on the clock, the owner file or the machine, so the same history gives the same
    bytes."""
    data = export(load(content, anchor, transmission), records)
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
