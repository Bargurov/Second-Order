"""The Data Hub's H.15 and FRED readers: kept packages become vintages, store snapshots never do.

Reads only. A kept H.15 package is read through market_store.package_state (which verifies it again); the store is
opened read-only (store.connect_read_only), listed, and each board snapshot that lists the series is verified. What is
retained or recorded here (packages, snapshots, download attempts) is reported as evidence and a source state; a missing
package folder never reads as a request that never happened. FRED is coverage only: no value is read or returned.

Times stay apart. A package states no release time, so `published` and `published_basis` are None. The acquisition
record's Last-Modified header is `server_last_modified`, verbatim (server metadata, not a verified publication time);
the Board's "prepared" stamp is `provider_prepared`, as printed; `retrieved_at` is the receipt time as stored.
Design: docs/superpowers/specs/2026-12-13-economic-data-hub-design.md (private; not in the public repository),
sections 5.2 and 5.2a.
"""
from __future__ import annotations

import gc
import sqlite3
from pathlib import Path

from . import data_hub_series, market_package, market_store, registry, snapshots, store
from .data_hub_sources import Folders, _result

NO_EVIDENCE = ("No recorded request or retained evidence: no H.15 package, imported snapshot or download attempt is "
               "recorded on this machine.")
NO_FRED = "No FRED snapshot is held in the research store."
NO_VALUE = market_package.NO_VALUE  # the Board's no-data marker, "ND"


def _package_folders(market: Path) -> list[Path]:
    folder = market / market_store.PACKAGES
    if not folder.is_dir():
        return []
    return sorted(path for path in folder.iterdir() if path.is_dir() and not path.name.startswith("."))


def _listing(folders: Folders) -> tuple[list[dict], str | None]:
    """The store's snapshots (listing only, read-only), or the reason there are none to list."""
    if folders.store is None or not Path(folders.store).is_file():
        return [], None
    try:
        connection = store.connect_read_only(str(folders.store))
    except ValueError as refusal:
        return [], str(refusal)
    except (sqlite3.DatabaseError, OSError) as failure:
        problem = f"The research store cannot be read ({type(failure).__name__}: {failure})"
    else:
        problem = None
    if problem is not None:
        gc.collect()  # connect_read_only leaves a connection open when the file is not a database at all
        return [], problem
    try:
        return snapshots.list_snapshots(connection), None
    except (sqlite3.DatabaseError, OSError) as failure:
        return [], f"The research store cannot be read ({type(failure).__name__}: {failure})"
    finally:
        connection.close()


def _board_snapshots(folders: Folders) -> tuple[list[dict], str | None]:
    listed, problem = _listing(folders)
    return sorted((item for item in listed if item["provider"] == registry.BOARD_H15),
                  key=lambda item: (item["retrieved_at"], item["snapshot_id"])), problem


def _store_extras(board: list[dict], problem: str | None, source_id: str) -> dict:
    """The store's snapshots of the series, and whether the Desk's Treasury-yields family has no member: None
    (unknown) when the store could not be read."""
    extras = {"store_snapshots": [{"snapshot_id": item["snapshot_id"], "retrieved_at": item["retrieved_at"],
                                   "imported_from_package": item["built_from"]["package_id"]}
                                  for item in board if source_id in item["series"]],
              "desk_family_empty": None if problem else not board}
    if problem:
        extras["store_problem"] = problem
    return extras


def _verified(folders: Folders, snapshot_ids: list[str]) -> dict[str, str | None]:
    """Snapshot ID -> None when it verifies, else the verification's message. The store stays read-only."""
    if not snapshot_ids:
        return {}
    outcome = {}
    try:
        connection = store.connect_read_only(str(folders.store))
    except ValueError as refusal:
        return dict.fromkeys(snapshot_ids, str(refusal))
    try:
        for snapshot_id in snapshot_ids:
            try:
                snapshots.verify_snapshot(connection, snapshot_id)
                outcome[snapshot_id] = None
            except Exception as failure:  # noqa: BLE001 - whatever the check raises is this snapshot's evidence, not an escape
                text = str(failure)
                outcome[snapshot_id] = text if isinstance(failure, (ValueError, sqlite3.Error)) and text else (
                    f"{type(failure).__name__}: {text}" if text else type(failure).__name__)
    finally:
        connection.close()
    return outcome


def _attempt_count(market: Path) -> int:
    """Recorded download attempts: the retrieval page's and the Hypotheses page's (lifecycle) ones."""
    try:
        return (len(market_store.read_attempts(market)) + len(market_store.read_attempts(
            market, market_store.LIFECYCLE_ATTEMPTS, (market_store.LIFECYCLE_ATTEMPT_VERSION,))))
    except OSError:
        return 0


def _observations(rows: dict) -> list[list]:
    """The package's validated rows of one series: ND stays a provider-reported null (None), never 0, never dropped."""
    return [[day.isoformat(), None if text == NO_VALUE else text] for day, text in sorted(rows.items())]


def _headline(vintages: list[dict], evidence: list[dict], attempts: int, built_from: dict[str, str],
              store_problem: str | None = None) -> tuple[str, str, str | None]:
    """(series state, source state, problem). The first rule that holds wins; see the design's section 5.2a."""
    if vintages and not any(item["state"] == "does_not_verify" and item["kind"] == "package" for item in evidence):
        return "ok", "packages_usable", None

    def first(kind: str, state: str):
        return next((item for item in evidence if item["kind"] == kind and item["state"] == state), None)

    if item := first("package", "does_not_verify"):
        return "unverifiable", "package_does_not_verify", item["note"]
    if item := first("snapshot", "verified_package_absent"):
        return "not_held", "snapshot_without_package", (
            f"The imported H.15 snapshot {item['id']} verifies, but the package it was built from ({built_from[item['id']]}) "
            "is not kept here, so it gives no vintage to chart.")
    if item := first("package", "refused"):
        return "not_held", "package_refused", f"A retained H.15 package was refused at validation: {item['note']}"
    if first("package", "unvalidated"):
        return "not_held", "package_unvalidated", (
            "A retained H.15 package has not been validated, so none of its values is used.")
    if item := first("snapshot", "does_not_verify"):
        return "unverifiable", "snapshot_does_not_verify", item["note"]
    if store_problem:
        return "unverifiable", "store_unreadable", (
            f"The research store could not be read, so whether an H.15 snapshot was imported is unknown: {store_problem}")
    if attempts:
        return "not_held", "request_recorded", (
            "A download attempt is recorded but no H.15 package or imported snapshot is retained.")
    return "not_held", "no_evidence", NO_EVIDENCE


def h15_series(folders: Folders, source_id: str) -> dict:
    board, store_problem = _board_snapshots(folders)
    extras = _store_extras(board, store_problem, source_id)
    imported = {item["built_from"]["package_id"] for item in board}
    vintages, not_used, evidence = [], [], []
    kept = _package_folders(folders.market)
    for folder in kept:
        try:
            summary, retrieval = market_store.package_state(folder)
        except market_store.StoreRefused as refusal:
            evidence.append({"kind": "package", "id": folder.name, "state": "does_not_verify", "note": str(refusal)})
            continue
        status = summary["status"]
        state = ("unvalidated" if status == "acquired_unvalidated" else "refused" if status == "refused" else
                 "accepted_imported" if summary["package_id"] in imported else "accepted_not_imported")
        evidence.append({"kind": "package", "id": summary["package_id"], "state": state,
                         "note": summary["detail"] if state == "refused" else None})
        if retrieval is None or source_id not in retrieval.rows:
            not_used.append({"package_id": summary["package_id"], "status": status, "detail": summary["detail"]})
            continue
        stated = summary["series"][source_id]
        vintages.append({
            "vintage_id": summary["package_id"], "kind": "package", "source": None,
            "retrieved_at": summary["received_at"], "published": None, "published_basis": None,
            "server_last_modified": summary["last_modified"], "provider_prepared": summary["release_prepared"],
            "window": [stated["first"], stated["last"]], "state": "stored", "problem": None, "record_changed": False,
            "observations": _observations(retrieval.rows[source_id])})
    names = {folder.name for folder in kept}
    listing = [item for item in board if source_id in item["series"]]
    checked = _verified(folders, [item["snapshot_id"] for item in listing])
    for item in listing:
        package_id = item["built_from"]["package_id"]
        problem = checked[item["snapshot_id"]]
        state = ("does_not_verify" if problem else "verified_package_kept" if package_id in names
                 else "verified_package_absent")
        evidence.append({"kind": "snapshot", "id": item["snapshot_id"], "state": state, "note": problem})
    attempts = _attempt_count(folders.market)
    if attempts:
        evidence.append({"kind": "attempts", "id": None, "state": "recorded",
                         "note": f"{attempts} download attempt(s) recorded"})
    if not_used:
        extras["packages_not_used"] = not_used
    state, source_state, problem = _headline(vintages, evidence, attempts,
                                                {item["snapshot_id"]: item["built_from"]["package_id"] for item in listing},
                                                store_problem)
    extras["evidence"] = evidence
    extras["source_state"] = source_state
    if state == "ok":
        return _result("ok", None, vintages, data_hub_series.first_held(vintages), extras)
    return _result(state, problem, extras=extras)


def fred_series(folders: Folders, source_id: str) -> dict:
    """Coverage only: one empty-valued vintage per snapshot, and the counts the store's rows give. No value is read."""
    listed, problem = _listing(folders)
    if problem:
        return _result("unverifiable", problem)
    vintages, covered = [], []
    for item in listed:
        entry = item["series"].get(source_id)
        if item["provider"] != registry.FRED or entry is None:
            continue
        covered.append({"snapshot_id": item["snapshot_id"], "vintage_date": item["vintage_date"],
                        "retrieved_at": item["retrieved_at"], "first": entry["first_date"],
                        "last": entry["last_date"], "count": entry["rows"]})
        vintages.append({
            "vintage_id": item["snapshot_id"], "kind": "snapshot", "source": None,
            "retrieved_at": item["retrieved_at"], "published": None, "published_basis": None,
            "server_last_modified": None, "provider_prepared": None, "window": [entry["first_date"], entry["last_date"]],
            "state": "stored", "problem": None, "record_changed": False, "observations": []})
    if not vintages:
        return _result("not_held", NO_FRED)
    return _result("ok", None, vintages, {}, {"snapshots": covered})
