"""The read-only view of one CBS long-history series (cbs-history-view-0.1), derived on read and never stored.

`view` reads the series folder's verified records (`cbs_history.read_records`) and derives, in number order:
- versions per (month, base identity), exactly as `cbs_cpi` derives them: an ok window listing a month with the same
  value and printed changes (compared as Decimals) as that identity's latest version moves its `last_held_at`; other
  numbers add the next version. A month keeps the versions of the label it was first listed under;
- base conflicts: a month listed under a label whose identity is not in force for it (a known label outside its
  months) or under two identities. It keeps its first identity's versions, never reads `revised` for it and is never
  linked;
- each month's condition in the Data Hub's vocabulary (R11), `first_held_at` (the earliest verified ok window that
  listed it finished), its definition id, regime and measurement era, and `published` only from a verified release
  header (a backfill is never shown as held at the time; a period is never read as a publication date);
- chain versions, each with its `coefficients` (the chain record's links {base_label, coeff}, newest base first, as
  stored): a changed coefficient or label list is a new version, never an overwrite; and the linked index's
  reproduction check on the newest chain version.

Reads only: takes no lock, creates no folder, requests nothing and writes nothing. One record that does not verify
makes the whole view `unreadable` and no month is read. Every number stays the answer's text."""
from copy import deepcopy
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from . import cbs_history_link as link
from .cbs_history import read_records
from .cbs_history_rules import base_identity, definition, series_rules
from .israel_history_content import regime_of, release_moment

VIEW_VERSION = "cbs-history-view-0.1"
# Copied from the Data Hub's vocabulary, in its order (never imported). `unverifiable`, `provider_null`,
# `null_to_value` and `value_to_null` are never assigned here: a value is never null and an unverified record makes
# the whole view unreadable. They stay so the Hub reads one vocabulary.
CONDITIONS = ("unverifiable", "never_requested", "refused", "outside_window", "missing_in_comparable", "not_listed",
              "provider_null", "null_to_value", "value_to_null", "revised", "held")
UNREADABLE = ("A CBS history retrieval record or its answer's bytes do not verify, so no month is read from the "
              "records.")
NULL_CHANGE = "printed change not provided by CBS"
COUNT_EXCESS = "CBS's count states one more month than it served"
VINTAGE_KIND = "cbs_history_version"
ISRAEL = ZoneInfo("Asia/Jerusalem")
FIGURES = ("value", "percent", "percent_year")
CHANGES = ("percent", "percent_year")


def view(folder: Path, code: int, rules: dict, releases: dict | None = None, regimes: dict | None = None) -> dict:
    """The series as its verified records give it. `releases` (load_releases) and `regimes` (load_regimes) are
    optional: without them `published`, `published_basis`, `regime` and `measurement_era` are null."""
    series_rules(rules, code)  # a series the rules file does not hold is refused before anything is read
    held = read_records(Path(folder), rules)
    if held is not None and any(item["series"] != code for item in held):
        held = None
    if held is None:
        return _empty(code, "unreadable", UNREADABLE)
    if not held:
        return _empty(code, "never_refreshed", None)
    replay = _replay(held, rules, code)
    attempts = [_attempt(item, replay["counts"].get(item["number"])) for item in held]
    successes = [attempt for attempt in attempts if attempt["outcome"] == "ok"]
    conflicts = _conflicts(replay)
    conditions = _conditions(_periods(held, rules, code), held, replay)
    months = [_month(period, condition, code, rules, replay, releases, regimes)
              for period, condition in conditions]
    return {"view_version": VIEW_VERSION, "series": code, "state": attempts[-1]["outcome"], "problem": None,
            "last_attempt": attempts[-1], "last_success": successes[-1] if successes else None, "months": months,
            "base_conflicts": conflicts, "chain": {"versions": replay["chain"]}, "coverage": _coverage(months),
            "retrieval_facts": _facts(held),
            "linked": _linked(rules, code, replay["chain"], months, {c["period"] for c in conflicts}),
            "retrievals": [_retrieval(item) for item in held]}


def _empty(code: int, state: str, problem: str | None) -> dict:
    return {"view_version": VIEW_VERSION, "series": code, "state": state, "problem": problem, "last_attempt": None,
            "last_success": None, "months": [], "base_conflicts": [], "chain": {"versions": []},
            "coverage": _coverage([]), "retrieval_facts": [], "linked": None, "retrievals": []}


def _attempt(item: dict, counts: dict | None) -> dict:
    """As cbs_cpi's attempt, with the kind and decade. counts: an ok window's {"new", "unchanged", "changed"} against
    the state before it; an ok chain's {"links": n}; None for a failed retrieval."""
    return {"retrieval": item["number"], "kind": item["kind"], "decade": _decade_of(item),
            "started_at": item["started_at"], "finished_at": item["finished_at"], "outcome": item["outcome"],
            "detail": item["detail"], "counts": counts}


def _decade_of(item: dict) -> int | None:
    return item["window"]["decade"] if item["kind"] == "window" else None


def _ok_windows(held: list[dict]) -> list[dict]:
    return [item for item in held if item["kind"] == "window" and item["outcome"] == "ok"]


# ---------------------------------------------------------------- replay: versions, listings, chain versions

def _replay(held: list[dict], rules: dict, code: int) -> dict:
    """Versions of each (month, label as served), each month's first label and its identity key, the identity keys
    and retrievals that listed it, when it was first held, and the chain's versions. For one month a label names at
    most one identity, so (month, label) is (month, base identity)."""
    identities: dict[tuple[str, str], list[dict]] = {}
    first: dict[str, tuple[str, str | None]] = {}
    keys: dict[str, list] = {}
    listed_by: dict[str, list[int]] = {}
    first_held: dict[str, str] = {}
    counts: dict[int, dict] = {}
    chain: list[dict] = []
    for item in held:
        if item["outcome"] != "ok":
            continue
        if item["kind"] == "chain":
            _chain_step(chain, item)
            counts[item["number"]] = {"links": len(item["records"][0]["links"])}
            continue
        tally = {"new": 0, "unchanged": 0, "changed": 0}
        for row in item["records"]:
            period, label = row["period"], row["base_label"]
            identity = base_identity(rules, code, period, label)
            key = identity["id"] if identity else None
            first.setdefault(period, (label, key))
            if key not in keys.setdefault(period, []):
                keys[period].append(key)
            listed_by.setdefault(period, []).append(item["number"])
            if period not in first_held or _when(item["finished_at"]) < _when(first_held[period]):
                first_held[period] = item["finished_at"]
            versions = identities.setdefault((period, label), [])
            if versions and _content(versions[-1]) == _content(row):
                versions[-1]["last_held_at"] = item["finished_at"]
                tally["unchanged"] += 1
                continue
            tally["changed" if versions else "new"] += 1
            versions.append({"version": len(versions) + 1, "value": row["value"], "percent": row["percent"],
                             "percent_year": row["percent_year"], "retrieved_at": item["finished_at"],
                             "retrieval": item["number"], "request_url": item["request_url"],
                             "body_sha256": item["body_sha256"], "last_held_at": item["finished_at"]})
        counts[item["number"]] = tally
    return {"identities": identities, "first": first, "keys": keys, "listed_by": listed_by,
            "first_held": first_held, "counts": counts, "chain": chain}


def _content(row: dict) -> tuple:
    """A version's content: the value and the two printed changes as Decimals (a null change stays None)."""
    return tuple(None if row[key] is None else Decimal(row[key]) for key in FIGURES)


def _chain_content(base_label: str, coefficients: list[dict]) -> tuple:
    return base_label, tuple((entry["base_label"], Decimal(entry["coeff"])) for entry in coefficients)


def _chain_step(chain: list[dict], item: dict):
    """An ok chain answer: the same labels and coefficients as the latest version move its last_held_at; anything
    else is the next version."""
    record = item["records"][0]
    if chain and (_chain_content(chain[-1]["base_label"], chain[-1]["coefficients"])
                  == _chain_content(record["base_label"], record["links"])):
        chain[-1]["last_held_at"] = item["finished_at"]
        return
    chain.append({"version": len(chain) + 1, "coefficients": [dict(entry) for entry in record["links"]],
                  "base_label": record["base_label"], "period": record["period"],
                  "retrieved_at": item["finished_at"], "retrieval": item["number"],
                  "last_held_at": item["finished_at"]})


def _conflicts(replay: dict) -> list[dict]:
    """Months listed under more than one identity key, or under a known label outside its months (key None)."""
    out = []
    for period in sorted(replay["keys"]):
        keys = replay["keys"][period]
        if len(keys) > 1 or None in keys:
            out.append({"period": period, "base_ids": list(keys), "retrievals": list(replay["listed_by"][period])})
    return out


# ---------------------------------------------------------------- months and their conditions

def _next_month(period: str) -> str:
    year, month = int(period[:4]), int(period[5:])
    return f"{year + month // 12:04d}-{month % 12 + 1:02d}"


def _periods(held: list[dict], rules: dict, code: int) -> list[str]:
    """The catalogue's first month through the newest month any ok window lists; with no ok window, through the
    newest month an ok chain answer gives; with neither, no month."""
    listed = [row["period"] for item in _ok_windows(held) for row in item["records"]]
    if not listed:
        listed = [item["records"][0]["period"] for item in held if item["kind"] == "chain" and item["outcome"] == "ok"]
    if not listed:
        return []
    period, last, out = series_rules(rules, code)["catalogue_first"], max(listed), []
    while period <= last:
        out.append(period)
        period = _next_month(period)
    return out


def _conditions(periods: list[str], held: list[dict], replay: dict) -> list[tuple[str, str]]:
    """R11, in the Data Hub's precedence. A failed window covers its whole decade; an ok window covers its decade up
    to the newest month it lists (a later, shorter answer implies no deletion; a month not yet published at the
    retrieval is never missing)."""
    windows = []  # (decade, newest month listed or None for a failed record, the months listed or None)
    for item in held:
        if item["kind"] != "window":
            continue
        if item["outcome"] == "ok":
            listed = {row["period"] for row in item["records"]}
            windows.append((item["window"]["decade"], max(listed), listed))
        else:
            windows.append((item["window"]["decade"], None, None))
    return [(period, _condition(period, windows, replay)) for period in periods]


def _condition(period: str, windows: list[tuple], replay: dict) -> str:
    if not windows:
        return "never_requested"
    decade = int(period[:4]) // 10 * 10
    covering = [w for w in windows if w[0] == decade and (w[1] is None or period <= w[1])]
    if not covering:
        return "outside_window"
    answers = [listed for _, _, listed in covering if listed is not None]
    if not answers:
        return "refused"
    listing = sum(period in listed for listed in answers)
    if listing == 0:
        return "not_listed"
    if listing < len(answers):
        return "missing_in_comparable"
    label = replay["first"][period][0]
    if len(replay["identities"][(period, label)]) > 1:
        return "revised"
    return "held"


def _month(period: str, condition: str, code: int, rules: dict, replay: dict, releases: dict | None,
           regimes: dict | None) -> dict:
    label, base_id = replay["first"].get(period, (None, None))
    versions = replay["identities"][(period, label)] if label is not None else []
    current = versions[-1] if versions else None
    notes = [{"field": field, "words": NULL_CHANGE} for field in CHANGES if current and current[field] is None]
    published, basis = _published(releases, period)
    labels = regime_of(regimes, period) if regimes is not None else None
    return {"period": period, "base_id": base_id, "base_label": label,
            "definition": definition(rules, code, period)["id"],
            "regime": labels["regime"]["id"] if labels else None,
            "measurement_era": labels["measurement_era"]["id"] if labels else None,
            "condition": condition, "notes": notes, "published": published, "published_basis": basis,
            "first_held_at": replay["first_held"].get(period), "versions": versions}


def _published(releases: dict | None, period: str) -> tuple[str | None, str | None]:
    """The index month's release moment in Israel time, only from a release header quoting its date and time;
    never derived from the period or from a retrieval."""
    row = releases["releases"].get(period) if releases is not None else None
    moment = release_moment(row) if row is not None else None
    if moment is None:
        return None, None
    date, time = moment
    text = datetime.fromisoformat(f"{date}T{time}").replace(tzinfo=ISRAEL).isoformat(timespec="minutes")
    return text, "release header" if row["number"] is None else f"release header {row['number']}"


def _coverage(months: list[dict]) -> dict:
    """The first and newest months listed, how many months are listed, and the months per condition (every
    condition, zeros included, in CONDITIONS order)."""
    served = [m["period"] for m in months if m["first_held_at"] is not None]
    by_condition = dict.fromkeys(CONDITIONS, 0)
    for month in months:
        by_condition[month["condition"]] += 1
    return {"first": served[0] if served else None, "last": served[-1] if served else None, "served": len(served),
            "months_by_condition": by_condition}


def _facts(held: list[dict]) -> list[dict]:
    """Retrieval-level facts: each ok window whose count states more months than it served."""
    facts = []
    for item in _ok_windows(held):
        if item["extras"]:
            extra = item["extras"]
            n = extra["declared_total"] - extra["served"]
            words = COUNT_EXCESS if n == 1 else f"CBS's count states {n} more months than it served"
            facts.append({"retrieval": item["number"], "decade": item["window"]["decade"],
                          "declared_total": extra["declared_total"], "served": extra["served"], "words": words})
    return facts


def _retrieval(item: dict) -> dict:
    entry = {"retrieval": item["number"], "kind": item["kind"], "decade": _decade_of(item),
             "outcome": item["outcome"], "started_at": item["started_at"], "finished_at": item["finished_at"],
             "request_url": item["request_url"], "body_sha256": item["body_sha256"], "detail": item["detail"],
             "extras": dict(item["extras"])}
    if item["kind"] == "window" and item["outcome"] == "ok":
        entry["observations"] = [[row["period"], row["value"]]
                                 for row in sorted(item["records"], key=lambda row: row["period"])]
    return entry


# ---------------------------------------------------------------- linking

def _linked(rules: dict, code: int, chain: list[dict], months: list[dict], conflicts: set[str]) -> dict | None:
    """The reproduction check on the newest chain version: each listed month's current version on its first
    identity (None for a base conflict, so it is never linked). None while no chain answer is held."""
    if not chain:
        return None
    newest = chain[-1]
    factors = link.factors(rules, code, newest["coefficients"], newest["base_label"])
    rows = {}
    for month in months:
        if month["versions"]:
            current = month["versions"][-1]
            rows[month["period"]] = {"base_id": None if month["period"] in conflicts else month["base_id"],
                                     **{key: current[key] for key in FIGURES}}
    levels, unlinked = link.linked(rows, factors)
    result = link.reproduction(rows, levels)
    return {"verified": result["verified"], "checked": result["checked"], "ties": result["ties"],
            "mismatches": result["mismatches"], "not_reproducible": result["not_reproducible"], "unlinked": unlinked}


# ---------------------------------------------------------------- as at a moment, and vintages

def _when(text: str) -> datetime:
    return datetime.fromisoformat(text)


def _aware(moment: datetime) -> datetime:
    if not isinstance(moment, datetime) or moment.utcoffset() is None:
        raise ValueError("The moment must be a time with its zone")
    return moment


def held_at(view: dict, moment: datetime) -> list[str]:
    """The months held at `moment`: those whose first verified retrieval finished at or before it, whatever the
    month's period (a long history retrieved later holds nothing earlier). What CBS had published by then is a
    separate statement (`published`)."""
    moment = _aware(moment)
    return [m["period"] for m in view["months"]
            if m["first_held_at"] is not None and _when(m["first_held_at"]) <= moment]


def chain_as_at(view: dict, moment: datetime) -> dict | None:
    """The newest chain version retrieved at or before `moment`, or None before the first."""
    moment = _aware(moment)
    found = None
    for version in (view.get("chain") or {}).get("versions", []):
        if _when(version["retrieved_at"]) <= moment:
            found = version
    return deepcopy(found)


def vintages(view: dict) -> list[dict]:
    """The Data Hub's vintage shape, one per ok window retrieval in retrieval order. `published` stays null: a
    decade's answer is not one publication (month-level `published` lives in the months)."""
    out = []
    for entry in view["retrievals"]:
        if entry["kind"] != "window" or entry["outcome"] != "ok":
            continue
        decade = entry["decade"]
        out.append({"vintage_id": f"{view['series']}:{entry['retrieval']:06d}", "kind": VINTAGE_KIND,
                    "source": "api", "retrieved_at": entry["finished_at"], "published": None,
                    "published_basis": None, "server_last_modified": None, "provider_prepared": None,
                    "window": [f"{decade}-01", f"{decade + 9}-12"], "state": "stored", "problem": None,
                    "record_changed": False, "observations": [list(pair) for pair in entry["observations"]]})
    return out
