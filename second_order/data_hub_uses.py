"""Where each Data Hub series is used: the catalog's static uses and the citations computed from saved records.

Reads only. A citation names a record that cites the series (a manual event version, a round file, a round note, a
freeze binding) or an evaluation that used a snapshot of it. An evaluation is named by its id, its rules version and the
verdict stored with it, and nothing else: the Hub never judges. No module here imports the evaluation, assessment or
research modules, and none holds a literal series id (the catalog is the one place that does).
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import gc
import json
from pathlib import Path
import sqlite3

from . import follow_ups, fuels_round_notes, fuels_standing, fuels_trial, manual_events
from .event_chain_records import RecordRefused
from .store import connect_read_only

ROOT = Path(__file__).resolve().parent.parent
NOT_MEASURED = "listed as not measured"
_LATE = datetime(2100, 1, 1, tzinfo=timezone.utc)


@dataclass(frozen=True)
class UseFolders:
    events: Path
    trial: Path
    standing: Path | None
    round_notes: Path
    store: Path | None


def static_uses(series: dict) -> dict:
    """The catalog's own lists: the pages and files that use the series, and the code that carries it."""
    return {"used_by": list(series["used_by"]), "plumbing": list(series["plumbing"])}


def mentions(roots: list[Path], token: str) -> list[str]:
    """Repo-relative paths (forward slashes) of the files under `roots` whose text contains `token`, sorted."""
    found = []
    for root in roots:
        root = Path(root)
        paths = [root] if root.is_file() else sorted(root.rglob("*")) if root.is_dir() else []
        for path in paths:
            if not path.is_file() or "__pycache__" in path.parts or path.suffix == ".pyc":
                continue
            if token in path.read_bytes().decode("utf-8", "ignore"):
                try:
                    found.append(path.resolve().relative_to(ROOT).as_posix())
                except ValueError:
                    found.append(path.as_posix())
    return sorted(set(found))


def _cite(kind: str, record: str, version, vintage_id, note: str) -> dict:
    return {"kind": kind, "record": record, "version": version, "vintage_id": vintage_id, "note": note}


def _where(path: Path) -> str:
    """The path as the reader shows it: repo-relative where it lies in the repo, else as given."""
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return Path(path).as_posix()


def _why(error: Exception) -> str:
    """The reader's own refusal sentence."""
    return getattr(error, "message", None) or str(error) or type(error).__name__


def _unreadable(path: Path, note: str) -> dict:
    return _cite("unreadable", _where(path), None, None, note)


def _event_citations(source_id: str, folder: Path) -> list[dict]:
    try:
        events, refused = manual_events.load_events(folder)
    except OSError as error:
        return [_unreadable(folder, _why(error))]
    found = [_unreadable(Path(folder) / name, why) for name, why in sorted(refused.items())]
    for event in events:
        for version in event["versions"]:
            record = version["record"]
            for entry in record["measured"]:
                if entry["series"] == source_id:
                    found.append(_cite("manual_event", event["id"], version["version"], entry["snapshot"],
                                       f"measured, observed {entry['observed']}"))
            for entry in record["not_measured"]:
                if entry.get("series") == source_id:
                    found.append(_cite("manual_event", event["id"], version["version"], None, NOT_MEASURED))
    return found


def _round_file(path: Path, loader, ids) -> tuple[list[tuple[dict, Path, list[str]]], list[dict]]:
    """(the file's record, path and round ids, or nothing; the unreadable citation, or nothing)."""
    path = Path(path)
    if not path.is_file():
        return [], []
    try:
        record, _sha = loader(path)
        return [(record, path, ids(record))], []
    except (fuels_trial.TrialRefused, OSError, ValueError, KeyError, TypeError) as error:
        return [], [_unreadable(path, _why(error))]


def _round_citations(source_id: str, trial: Path, standing: Path | None) -> list[dict]:
    files = [_round_file(trial, fuels_trial.load_trial,
                         lambda r: [fuels_trial.round_id(r["series_id"], x["week_ending"]) for x in r["rounds"]])]
    if standing is not None:  # None: no standing round file is configured
        files.append(_round_file(standing, fuels_standing.load_standing,
                                 lambda r: [fuels_trial.round_id(r["series_id"], x["week_ending"])
                                            for x in fuels_standing.listed_rounds(r, _LATE)]))
    found = []
    for read, problems in files:
        found += problems
        for record, path, ids in read:
            if record["series_id"] == source_id:
                found.append(_cite("round", ", ".join(ids) if ids else path.name, None, None, f"named in {path.name}"))
    return found


def _note_citations(source_id: str, folder: Path) -> list[dict]:
    try:
        records = follow_ups.history(folder, fuels_round_notes.ROUNDS)
    except (RecordRefused, OSError) as error:
        return [_unreadable(folder, _why(error))]
    found = []
    for record in records:
        about = fuels_trial.ROUND_ID.fullmatch(record["about"]["id"])
        if about and about.group(1) == source_id:
            found.append(_cite("round_note", record["note_id"], record["record_version"], None,
                               f"{record['record_kind']} about {record['about']['id']}"))
    return found


def _has(connection: sqlite3.Connection, *tables: str) -> bool:
    held = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    return set(tables) <= held


def _store_citations(source_id: str, path: Path | None) -> list[dict]:
    if path is None or not Path(path).is_file():
        return []
    problem = None
    try:
        connection = connect_read_only(str(path))
    except (ValueError, sqlite3.Error) as error:
        problem = _why(error)
    if problem is not None:
        gc.collect()  # connect_read_only leaves a connection open when the file is not a database at all
        return [_unreadable(path, problem)]
    try:
        return _read_store(connection, source_id, path)
    except sqlite3.Error as error:
        return [_unreadable(path, _why(error))]
    finally:
        connection.close()


def _read_store(connection: sqlite3.Connection, source_id: str, path: Path) -> list[dict]:
    if not _has(connection, "market_series"):
        return []
    snapshots = [row[0] for row in connection.execute(
        "SELECT snapshot_id FROM market_series WHERE series_id=? ORDER BY snapshot_id", (source_id,))]
    found: list[dict] = []
    tied, problems = _assessments(connection, path)
    stored: dict[str, dict | None] = {}
    for snapshot in snapshots:
        if _has(connection, "freeze_bindings"):
            for (hypothesis,) in connection.execute(
                    "SELECT hypothesis_id FROM freeze_bindings WHERE baseline_snapshot_id=? ORDER BY hypothesis_id",
                    (snapshot,)):
                found.append(_cite("freeze_binding", hypothesis, None, snapshot, "baseline bound at freeze"))
        for identity in sorted(_evaluation_ids(connection, snapshot) | tied.get(snapshot, set())):
            if identity not in stored:
                stored[identity] = _evaluation(connection, identity, path, problems)
            if stored[identity] is not None:
                found.append(_cite("evaluation", identity, stored[identity]["rules"]["version"], snapshot,
                                   f"stored verdict: {stored[identity]['verdict']}"))
    return found + problems


def _evaluation_ids(connection: sqlite3.Connection, snapshot: str) -> set[str]:
    """Evaluations whose hypothesis was bound to the snapshot at freeze."""
    if not _has(connection, "evaluations", "freeze_bindings"):
        return set()
    return {row[0] for row in connection.execute(
        "SELECT e.id FROM evaluations e JOIN freeze_bindings b ON b.hypothesis_id = e.hypothesis_id "
        "WHERE b.baseline_snapshot_id=?", (snapshot,))}


def _assessments(connection: sqlite3.Connection, path: Path) -> tuple[dict[str, set[str]], list[dict]]:
    """(the evaluation ids each snapshot is tied to by an assessment as baseline or outcome; the unreadable rows)."""
    tied: dict[str, set[str]] = {}
    problems: list[dict] = []
    if not _has(connection, "evaluations", "assessment_actions"):
        return tied, problems
    for action_id, evaluation_id, payload in connection.execute(
            "SELECT action_id, evaluation_id, payload FROM assessment_actions ORDER BY action_id"):
        try:
            action = json.loads(payload)
            for name in ("outcome_snapshot_id", "baseline_snapshot_id"):
                if action.get(name) is not None:
                    tied.setdefault(action[name], set()).add(evaluation_id)
        except (ValueError, TypeError, AttributeError) as error:
            problems.append(_unreadable(path, f"assessment action {action_id} cannot be read: {_why(error)}"))
    return tied, problems


def _evaluation(connection: sqlite3.Connection, identity: str, path: Path, problems: list[dict]) -> dict | None:
    """The stored evaluation, or None with an unreadable citation added when its row is not what the store writes."""
    row = connection.execute("SELECT payload FROM evaluations WHERE id=?", (identity,)).fetchone()
    try:
        stored = json.loads(row[0])
        stored["rules"]["version"], stored["verdict"]
        return stored
    except (ValueError, TypeError, KeyError, AttributeError, IndexError) as error:
        problems.append(_unreadable(path, f"evaluation {identity} cannot be read: {_why(error)}"))
        return None


def citations(source_id: str, folders: UseFolders) -> list[dict]:
    """Every saved record that cites the series, in the order: events, rounds, round notes, the store."""
    return (_event_citations(source_id, folders.events) + _round_citations(source_id, folders.trial, folders.standing)
            + _note_citations(source_id, folders.round_notes) + _store_citations(source_id, folders.store))
