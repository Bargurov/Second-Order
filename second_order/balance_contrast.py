"""Unreviewed, offline pair comparisons for US distillate draw readings v1.

Only compare matched tests. True means high supplied/exports, low production/imports
(position), a same-direction share >= 1/3, a positive four-week sum (sum_later),
or a monthly value >= its weekly counterpart. The cumulative window starts at t.
Timing and stocking have one *shared* proposed prediction for a temporary draw:
the supplied sum does not stay positive. Their separate diagnostics remain visible
but cannot discriminate between them. No hypothesis selection or scoring.
"""
import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from itertools import combinations, product

from . import balance_readings as br, store
from .balance_definition import load_definition

VERSION = "distillate-contrast-preview-1"
READINGS_SHA = "a3965d3d111e39198000cf23e6612790b466b51282b2f77403298fcb8cab3470"
D, E, R, I, T, S = ("domestic-offtake", "export-pull", "refinery-shortfall",
                    "import-shortfall", "timing", "secondary-stocking")
_ROLES = {D: "supplied", E: "exports", R: "production", I: "imports", T: "supplied", S: "supplied"}
_MATCHED = {"position": (D, E, R, I), "share": (D, E, R, I), "four_week_position": (D, E, R, I),
            "sum_later": (D, E, T, S), "monthly": (D, E)}


@dataclass(frozen=True)
class Opening:
    """Canonical UTF-8 JSON and its detached digest. Caller retains the original receipt."""
    payload: str
    sha256: str


def outcome_table(test, pair):
    if len(set(pair)) != 2 or len(pair) != 2 or not set(pair) <= set(_MATCHED[test]):
        raise ValueError("expected a matched pair")
    roles = tuple(dict.fromkeys(_ROLES[h] for h in pair))
    rows = []
    for bits in product((False, True), repeat=len(roles)):
        outcomes = dict(zip(roles, bits))
        weakened = tuple(h for h in pair if outcomes[_ROLES[h]] == (h in (T, S)))
        rows.append({"outcomes": outcomes, "weakened": weakened, "separates": len(weakened) == 1})
    return rows


def _plan():
    return [{"pair": pair, "tables": {name: outcome_table(name, pair)
                                      for name, group in _MATCHED.items() if set(pair) <= set(group)}}
            for pair in combinations(_ROLES, 2)]


def _rules():
    definition, digest = load_definition("us-distillate-weekly")
    record, readings_sha = br.load_readings(definition)[0]
    if readings_sha != READINGS_SHA:
        raise ValueError("reading rules changed, pair predictions need review")
    metadata = {"definition_sha256": digest, "readings_sha256": readings_sha, "version": VERSION,
                "engine": br.ENGINE_VERSION, "season": br.season.SEASON_VERSION, "plan": _plan()}
    return definition, record, metadata


def _historical(vintage, period):
    return {"table": {role: {k: v for k, v in rows.items() if k <= period.isoformat()}
                      for role, rows in vintage["table"].items()},
            "context": vintage["context"], "context_states": vintage["context_states"]}


def freeze_opening(vintage, period, references, scheduled):
    """Use one verified initial snapshot. No later rows or hindsight edits allowed."""
    definition, record, rules = _rules()
    release = scheduled.get(period)
    at = vintage["retrieved_at"]
    history = _historical(vintage, period)
    days = [period + timedelta(weeks=i) for i in range(4)]
    known = [scheduled[d] for d in days if d in scheduled]
    if (not release or at < release or known != sorted(set(known)) or any(t <= at for t in known[1:])
            or history["table"] != vintage["table"]):
        raise ValueError("expected the opening release only")
    initial = br.evaluate_readings(definition, record, vintage, period, references, scheduled)
    if initial["direction"] != "draw":
        raise ValueError("expected a checkable draw")
    data = {"rules": rules, "period": period.isoformat(), "vintage": vintage["id"], "retrieved_at": at.isoformat(),
            "history_sha256": store.digest(history), "review": record["review"],
            "references": {d.isoformat(): v for d, v in references.items()},
            "scheduled": {d.isoformat(): scheduled[d].isoformat() for d in days if d in scheduled}}
    return Opening(store.canonical(data), store.digest(data))


def _index(reply):
    """One observation per metric and window, even when used with opposite predictions."""
    observations, checks = {}, {}
    for item in reply["readings"]:
        h = item["id"]
        for check in item["checks"]:
            key = f"{check['kind']}:{check['role']}"
            identity = (h, key)
            if identity in checks and checks[identity] != check:
                raise ValueError("conflicting duplicate check")
            checks[identity] = check
            sample = {k: check[k] for k in ("value", "needs", "reason", "initial", "standing") if k in check}
            entry = observations.setdefault(key, {**sample, "used_by": ()})
            if sample != {k: v for k, v in entry.items() if k != "used_by"}:
                raise ValueError("inconsistent shared evidence")
            if h not in entry["used_by"]:
                entry["used_by"] += (h,)
    return observations, checks


def _match(test, pair, table, checks):
    # T uses S's temporary-reversal proxy only in the joint outcome table.
    evidence = {h: checks[S if h == T else h, f"{test}:{_ROLES[h]}"] for h in pair}
    base = {"table": table, "can_separate": any(row["separates"] for row in table)}
    reasons = tuple(dict.fromkeys(c["reason"] for c in evidence.values() if c["state"] == "cannot_check"))
    if reasons:
        return {**base, "state": "cannot_check", "reasons": reasons}
    needs = sorted({n["scheduled"] for c in evidence.values() for n in c.get("needs", [])})
    if needs:
        return {**base, "state": "waiting", "next_release": needs[0], "ready_after": needs[-1]}
    outcomes, values = {}, {}
    for h, check in evidence.items():
        role = _ROLES[h]
        positive = (check["state"] == "weakens") == (h in (S, T))
        if outcomes.setdefault(role, positive) != positive:
            raise ValueError("inconsistent readings of one observation")
        values[role] = check["value"]
    row = next(r for r in table if r["outcomes"] == outcomes)
    return {**base, **row, "weakened": tuple(row["weakened"]),
            "state": "separates" if row["separates"] else "same_response", "values": values}


def compare(opening, vintage):
    """Evaluate a single verified vintage against an unchanged receipt. Refuse historical revisions."""
    data = json.loads(opening.payload)
    definition, record, rules = _rules()
    if store.digest(data) != opening.sha256 or store.canonical(rules) != store.canonical(data["rules"]):
        raise ValueError("opening or rules changed")
    period = date.fromisoformat(data["period"])
    at = vintage["retrieved_at"]
    if vintage["mixed"] is not None or at < datetime.fromisoformat(data["retrieved_at"]):
        raise ValueError("expected one chronological vintage")
    if store.digest(_historical(vintage, period)) != data["history_sha256"]:
        raise ValueError("opening inputs changed, keep revisions separate")
    references = {date.fromisoformat(k): v for k, v in data["references"].items()}
    scheduled = {date.fromisoformat(k): datetime.fromisoformat(v) for k, v in data["scheduled"].items()}
    # No availability is inferred from the presence of a row alone.
    visible = {d.isoformat() for d, t in scheduled.items() if t <= at}
    table = {role: {k: v for k, v in rows.items() if k <= data["period"] or k in visible}
             for role, rows in vintage["table"].items()}
    reply = br.evaluate_readings(definition, record, dict(vintage, table=table), period, references, scheduled)
    observations, checks = _index(reply)
    outside = {r["id"]: r["outside"] for r in record["readings"]}
    pairs, coverage, separated, upcoming = [], [], [], {}
    for spec in data["rules"]["plan"]:
        pair = tuple(spec["pair"])
        tests = {name: _match(name, pair, rows, checks) for name, rows in spec["tables"].items()}
        usable = {k: v for k, v in tests.items() if v["can_separate"]}
        if usable:
            coverage.append(pair)
        if any(test["state"] == "separates" for test in usable.values()):
            separated.append(pair)
        for name, test in usable.items():
            if test["state"] == "waiting":
                entry = upcoming.setdefault(name, {"test": name, "pairs": [], "next_release": test["next_release"],
                                                   "ready_after": test["ready_after"]})
                entry["pairs"].append(pair)
        state = "matched" if usable else "indistinguishable" if tests else "no_joint_test"
        pairs.append({"pair": pair, "state": state, "tests": tests, "outside": tuple(outside[h] for h in pair)})
    return {"opening_sha256": opening.sha256, "opening_vintage": data["vintage"], "review": data["review"],
            "vintage": vintage["id"], "retrieved_at": at, "period": period, "version": VERSION,
            "observations": observations, "checks": checks, "pairs": pairs, "coverage": coverage,
            "separated": separated, "next": sorted(upcoming.values(),
                key=lambda row: (-len(row["pairs"]), row["ready_after"], row["test"]))}
