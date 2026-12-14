"""daily-h15-research-0.1: the narrow research rule for the Board's two H.15 yields (owner's option B, 2026-12-12).

The research timestamp gate (a research leg needs verified observation timestamps) is lifted for one class of legs
only: a prospective research hypothesis whose every leg is one of the two IDs below, each measured on the Board's own
series (registry source board-h15) under the daily date convention. Measurement is unchanged: daily_ny_date anchors,
rules 0.5.0, freshness policy B and the baseline received before the freeze. FRED, EIA, replay, a hypothesis mixing
these legs with any other, an H.15 ID measured on another source, and every other date-only series keep the gate.

The headline label of a hypothesis is the result on the first package that covers its target: the earliest-received
usable snapshot whose stated dates reach the primary leg's target (or that already decides the leg as unavailable).
It is found in the inventory, never among the evaluations an operator chose to record. The inventory is the store's
Board snapshots, each verified, and the packages kept under the market-context folder given; a package kept anywhere
else is outside it. When that first snapshot has no recorded evaluation that decides the primary leg, the label is
"evaluation required"; when a package received no later than it may hold the target but is not in the store as a
usable snapshot (not imported, imported from after the publication date, not validated, or not verifying), the label
waits for it. A kept package that is not imported is judged by its records only, so it holds the label back whenever it
states a date after the freeze date, even one that ends before the target. Missing and corrupted evidence differ: a
verified snapshot whose package is outside the inventory is used, and the result says so; a kept package that does not
verify holds the label back whenever it could decide the first result, even when the snapshot imported from it
verifies, until its original bytes are restored. A later package that changes the primary
result is listed beside the label as a revision and never relabels. Because the rule left the rules (and so the rules
hash) unchanged, only an evaluation whose every leg carries this rule's marker is read for labels, revisions, counts and
rates; a record made before the rule, under the timestamp gate, is never read here and stays in the store unchanged. Results under the rule are summarised by the
rule's name only. They are never pooled with the research scoreboard, with research on verified timestamps or with
showcase cases. The summary reads only: it never imports, evaluates or fetches. Research intake (INCLUSION.md) is not
changed here.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import TYPE_CHECKING

from . import market_package, market_store
from .data import DAILY_DATE_CONVENTION, Series, ny_date
from .registry import BOARD_H15, binding, resolve
from .schema import Hypothesis

if TYPE_CHECKING:
    from .snapshots import Snapshot

RULE = "daily-h15-research-0.1"
OBSERVABLES = frozenset({"yield:ust2y_cmt_h15", "yield:ust10y_cmt_h15"})
DECIDED = ("supported", "contradicted", "inconclusive", "unavailable", "excluded")


def applies(hypothesis: Hypothesis) -> bool:
    """A prospective research hypothesis whose every leg is one of the rule's two observables."""
    return (hypothesis.usage == "research" and hypothesis.evidence_class == "prospective" and bool(hypothesis.legs)
            and all(leg.observable_id in OBSERVABLES for leg in hypothesis.legs))


def _board(observable_id: str, series: Series | None) -> bool:
    return (series is not None and observable_id in OBSERVABLES and series.observable_id == observable_id
            and series.timestamp_basis == DAILY_DATE_CONVENTION and series.source == resolve(observable_id).source)


def exempt(hypothesis: Hypothesis, observable_id: str, series: Series,
           all_series: dict[str, Series] | None = None) -> bool:
    """Whether this leg is measured under the rule instead of meeting the timestamp gate. When every leg's series is
    given, each must be the Board's own, so the legs of one hypothesis are all under the rule or none is."""
    if not applies(hypothesis) or not _board(observable_id, series):
        return False
    return all_series is None or all(_board(leg.observable_id, all_series.get(leg.observable_id))
                                     for leg in hypothesis.legs)


FAR = datetime(9999, 12, 31, tzinfo=timezone.utc)  # Candidates are listed whenever received; receipt orders them.
WAITING = ("evaluation_required", "package_unresolved", "pending")
BOUNDARY = ("The inventory is the store's Board H.15 snapshots, each verified, and the packages kept under "
            "packages_dir/packages. A package kept anywhere else (a backup, another worktree or clone) is outside it "
            "and cannot hold a label back. Missing evidence: a verified snapshot whose package is outside the "
            "inventory is used, and its result says package_status outside_inventory. Corrupted evidence: a kept "
            "package that does not verify holds the label back whenever it was received no later than the first "
            "package that covers the target and may state a date after the freeze date, even if the snapshot imported"
            " from it verifies; a later one does not, and its revision says package_status does_not_verify. A kept "
            "package that is not in the store as a usable snapshot is judged by its acquisition and validation "
            "records only: when it may state a date after the freeze date it holds the label back until it is "
            "imported, even if it ends before the target. Receipt times are those its acquisition recorded; a package"
            " whose records do not verify is placed by the request time in its ID, which is no later than its "
            "receipt.")


def _primary(row: dict) -> dict:
    return next(leg for leg in row["legs"] if leg["primary"])


def under_rule(row: dict) -> bool:
    """Whether a recorded evaluation was made under this rule: every leg carries exactly this rule's marker. The rules
    hash cannot tell, because the rule left the rules unchanged: a record made before the rule (the timestamp gate, no
    marker), one marked by another rule, or one marked on some legs only is never read here. An evaluation under the
    rule on a usable snapshot marks every leg, since a usable snapshot holds every leg's Board series."""
    legs = row.get("legs") or []
    return bool(legs) and all(leg.get("research_rule") == RULE for leg in legs)


def _requested(package_id: str) -> datetime | None:
    match = market_package.PACKAGE_ID.fullmatch(package_id)
    return datetime.strptime(match.group(1), "%Y%m%dT%H%M%S%f").replace(tzinfo=timezone.utc) if match else None


def holdings(connection: sqlite3.Connection, packages_dir: Path) -> dict[str, dict]:
    """Every package the rule can see, by ID: those kept under packages_dir/packages (with their status, receipt and
    stated dates) and those a Board snapshot in the store was built from, with those snapshots' IDs. Reads only."""
    from .snapshots import has_market_tables  # snapshots imports evaluation, which imports this module.
    held: dict[str, dict] = {}
    _, problems, packages = market_store.local_data(packages_dir, None)
    for package in packages:
        held[package["package_id"]] = {
            "package_id": package["package_id"], "kept": True, "status": package["status"],
            "received_at": package["received_at"], "series": package["series"] or {}, "snapshots": [], "problems": []}
    for problem in problems:
        if problem["retrieval"].startswith("package:"):
            package_id = problem["retrieval"].removeprefix("package:")
            held[package_id] = {"package_id": package_id, "kept": True, "status": "does_not_verify",
                                "received_at": None, "series": {}, "snapshots": [], "problems": [problem["problem"]]}
    if has_market_tables(connection):
        for snapshot_id, retrieved_at, payload in connection.execute(
                "SELECT id, retrieved_at, payload FROM market_snapshots WHERE provider=? ORDER BY retrieved_at, id",
                (BOARD_H15,)):
            try:
                package_id = json.loads(payload)["source"]["package_id"]
            except (ValueError, KeyError, TypeError):
                package_id = f"snapshot:{snapshot_id}"
            entry = held.setdefault(package_id, {"package_id": package_id, "kept": False,
                                                 "status": "outside_inventory",
                                                 "received_at": retrieved_at, "series": {}, "snapshots": [],
                                                 "problems": []})
            entry["snapshots"].append(snapshot_id)
    return held


def _needs(entry: dict, found: dict[str, dict], published: str) -> str:
    start = f"from on or before {published}"
    if entry["status"] == "acquired_unvalidated":
        return f"It is not validated: validate it (market-packages validate), then import it {start}."
    if entry["status"] == "does_not_verify":
        imported = any(found.get(snapshot_id, {}).get("usable") for snapshot_id in entry["snapshots"])
        aside = " (the snapshot imported from it verifies, but is not used while its package fails)" if imported else ""
        return (f"The kept package does not verify, so the label waits until its original bytes are restored{aside}: "
                f"{entry['problems'][0]}")
    stored = [problem for snapshot_id in entry["snapshots"]
              for problem in found.get(snapshot_id, {}).get("problems", [])]
    if stored:
        return f"Its stored snapshot is not usable ({' '.join(stored)}); import the package {start}."
    return f"It is not imported: import it (market import-package) {start}."


def _package_status(held: dict[str, dict], snapshot_id: str) -> str:
    """The evidence behind a snapshot's package: verified, outside_inventory, does_not_verify or not validated."""
    entry = next((item for item in held.values() if snapshot_id in item["snapshots"]), None)
    if entry is None or not entry["kept"]:
        return "outside_inventory"
    return "verified" if entry["status"] == "accepted" else entry["status"]


def _unresolved(held: dict[str, dict], found: dict[str, dict], series_id: str, frozen: date, published: date,
                bound: datetime | None) -> list[dict]:
    """Packages received no later than ``bound`` (any, without one) that may state a date after the freeze date and
    are not in the store as a usable snapshot for this hypothesis."""
    waiting = []
    for entry in held.values():
        usable = any(found[item]["usable"] for item in entry["snapshots"] if item in found)
        if entry["status"] == "refused" or (usable and entry["status"] != "does_not_verify"):
            continue  # Refused never holds a value; a usable snapshot settles a package whose own bytes verify.
        received = (datetime.fromisoformat(entry["received_at"]) if entry["received_at"]
                    else _requested(entry["package_id"]))  # Records that do not verify: the request time, no later.
        if bound is not None and received is not None and received > bound:
            continue
        stated = entry["series"].get(series_id)
        if entry["status"] == "accepted" and stated:
            if date.fromisoformat(stated["first"]) > published or date.fromisoformat(stated["last"]) <= frozen:
                continue  # It can never be this hypothesis's outcome, or it states nothing after the freeze date.
        elif received is not None and market_store.new_york_day(received) <= frozen:
            continue  # A package states no date after the day it was requested.
        waiting.append({"package_id": entry["package_id"], "received_at": entry["received_at"],
                        "status": entry["status"], "snapshots": entry["snapshots"],
                        "needs": _needs(entry, found, published.isoformat())})
    return waiting


def headline(connection: sqlite3.Connection, hypothesis_id: str, hypothesis: Hypothesis, baseline: Snapshot,
             evaluations: list[dict], rules_hash: str, held: dict[str, dict]) -> dict:
    """One hypothesis under the rule: its headline label from the first package that covers the target, with later
    revisions beside it, or why there is none yet. Reads only."""
    from .assessment import candidates  # assessment imports this module for the gate.
    primary = next(leg for leg in hypothesis.legs if leg.primary)
    series_id = binding(primary.observable_id)[1]
    found = {item["snapshot_id"]: item for item in candidates(connection, hypothesis, baseline, FAR)}
    covering = [item for item in found.values() if item["usable"] and
                next(leg for leg in item["legs"] if leg["primary"])["state"] != "outcome_missing"]
    first = covering[0] if covering else None
    bound = datetime.fromisoformat(first["summary"]["retrieved_at"]) if first else None
    base = {"hypothesis_id": hypothesis_id, "rule": RULE}
    waiting = _unresolved(held, found, series_id, ny_date(hypothesis.frozen_at), ny_date(hypothesis.event.published_at),
                          bound)
    if waiting:
        return {**base, "state": "package_unresolved", "packages": waiting,
                "reason": "A package received no later than the first usable one that covers the target may hold it "
                          "but is not in the store as a usable snapshot, or does not verify itself; no label is "
                          "published before it is resolved."}
    if first is None:
        return {**base, "state": "pending", "reason": "No usable snapshot in the inventory covers the target yet."}
    decided: dict[str, dict] = {}
    for row in sorted(evaluations, key=lambda item: item["as_of"]):
        outcome = (row.get("snapshots") or {}).get("outcome")
        if (row["hypothesis_id"] == hypothesis_id and row["rules_hash"] == rules_hash and outcome in found
                and under_rule(row) and _primary(row)["verdict"] != "pending"):
            decided.setdefault(outcome, row)
    where = {"outcome_snapshot": first["snapshot_id"], "package_id": first["summary"]["package"]["package_id"],
             "received_at": first["summary"]["retrieved_at"],
             "package_status": _package_status(held, first["snapshot_id"])}
    row = decided.get(first["snapshot_id"])
    if row is None:
        return {**base, "state": "evaluation_required", **where,
                "reason": "The first package that covers the target has no recorded evaluation that decides the "
                          "primary leg under these rules and this rule (every leg marked daily-h15-research-0.1); a "
                          "record made before the rule is never read, and a result on a later package is never the "
                          "headline."}
    label = _primary(row)
    revisions = []
    for item in covering[1:]:
        later = decided.get(item["snapshot_id"])
        if later and (_primary(later)["verdict"], _primary(later).get("measured_change")) != \
                (label["verdict"], label.get("measured_change")):
            revisions.append({"outcome_snapshot": item["snapshot_id"], "received_at": item["summary"]["retrieved_at"],
                              "verdict": _primary(later)["verdict"],
                              "measured_change": _primary(later).get("measured_change"),
                              "package_status": _package_status(held, item["snapshot_id"])})
    return {**base, "state": "labelled", "label": label["verdict"], "measured_change": label.get("measured_change"),
            **where, "evaluation_as_of": row["as_of"], "revisions": revisions}


def summary(connection: sqlite3.Connection, evaluations: list[dict], rules_hash: str, packages_dir: Path) -> dict:
    """Every frozen hypothesis under the rule, under one rules configuration, counted apart from every other summary.
    Reads the store and the kept packages only."""
    from .snapshots import has_market_tables, load_snapshot
    held = holdings(connection, packages_dir)
    results = []
    if has_market_tables(connection):
        for identity, payload, baseline_id in connection.execute(
                "SELECT h.id, h.payload, b.baseline_snapshot_id FROM hypotheses h JOIN freeze_bindings b "
                "ON b.hypothesis_id = h.id ORDER BY h.id"):
            hypothesis = Hypothesis.model_validate_json(payload)
            if applies(hypothesis) and not hypothesis.supersedes:
                results.append(headline(connection, identity, hypothesis, load_snapshot(connection, baseline_id),
                                        evaluations, rules_hash, held))
    counts = {state: sum(1 for item in results if item.get("label") == state) for state in DECIDED}
    counts.update({state: sum(1 for item in results if item["state"] == state) for state in WAITING})
    eligible = sum(counts[state] for state in ("supported", "contradicted", "inconclusive"))
    return {"rule": RULE, "rules_hash": rules_hash, "hypotheses": len(results), "counts": counts,
            "eligible_primary_legs": eligible,
            "rates": {state: counts[state] / eligible if eligible else None
                      for state in ("supported", "contradicted", "inconclusive")},
            "results": results,
            "inventory": {"packages_dir": str(packages_dir), "boundary": BOUNDARY,
                          "packages": [{key: entry[key] for key in ("package_id", "kept", "status", "received_at",
                                                                    "snapshots")}
                                       for entry in sorted(held.values(), key=lambda item: (item["received_at"] or "",
                                                                                            item["package_id"]))]},
            "note": ("Each label comes from the first package that covers its target, found in the inventory; later "
                     "revisions are listed and never relabel. Never pooled with the research scoreboard or with "
                     "showcase cases.")}


def scoreboards(connection: sqlite3.Connection, evaluations: list[dict], rules_hash: str, packages_dir: Path) -> dict:
    """The combined report of `scoreboard --rules-hash`: the ordinary research summaries and this rule's summary, for
    one rules configuration, with no hypothesis in both. The rule's summary is read first. The hypotheses it holds,
    waiting states included, are its membership, and every record of theirs is left out of the ordinary summaries,
    whatever marker it carries or lacks. Reads the store and the kept packages only."""
    from .evaluation import RULES_HASH, scoreboard  # evaluation imports this module for the gate.
    if not isinstance(rules_hash, str) or not RULES_HASH.fullmatch(rules_hash):
        raise ValueError("Select one rules configuration by its 64-character hash")
    rule = summary(connection, evaluations, rules_hash, packages_dir)
    apart = frozenset(item["hypothesis_id"] for item in rule["results"])
    result = {kind: scoreboard(evaluations, kind, rules_hash, apart) for kind in ("prospective", "replay")}
    result[RULE] = rule
    return result
