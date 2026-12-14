"""The descriptive analogue report of the period-neutral core: what followed each episode, the references, robustness,
the verdict in words and the report's provenance. Ported from the design prototype cda_report.py.

History, never a forecast. The core never computes a feature or an outcome: states and outcomes come from the domain's
tables, and what followed an episode is copied from `outcomes`, never recomputed. Matching never receives the outcome
table (ruling R5): only the copying, the summaries and the references read it, and only entries whose window ends by
the target and whose end was known by the target's own availability (never by `asof`, so a report does not change
with the day it is run). Nothing is filled: an entry past that cutoff, or not held, is shown as not held, with why.
Exact arithmetic: shown numbers are text, rounded half-even to two decimals (a forward series change, an exact ratio,
is shown in percent under `series_changes_pct`); only the cross-check distances are floats.
The report is plain JSON, and the same inputs give the same report and report id. The module imports no calendar.
"""
from datetime import date, datetime, timezone
import hashlib
import json

from second_order import analogue_core_words as words
from second_order.analogue_core_contract import CoreRefused, available_instant, check_outcomes, check_states
from second_order.analogue_core_match import band_ratio, band_rule, blocks_of, coverage, pool_of, scan, verdict_of
from second_order.analogue_core_method import canonical_sha256
from second_order.analogue_core_robust import (OPEN, distance_rule, leave_one_out, path_rule, regime_split, spreads,
                                               stability, target_path_gap, unit_of, zero_spread)
from second_order.analogue_core_words import pp

ENGINE = "analogue-core-1.0"
PERSONAL = "personal_research_use"
CORE_INPUTS = ("states", "outcomes")
# An outcome field, the followed ids it holds, the key it is shown under, and the scale it is shown at. A series change
# is an exact forward ratio, shown in percent (x 100); a feature change keeps its own unit.
KINDS = (("changes", "features", "changes", 1), ("series_changes", "series", "series_changes_pct", 100))
# The refused words apply to report text, never to identifiers. Dict keys at any depth are names, and a string (or a
# list of strings) directly under one of these keys, or under a key ending in "_id", is an identifier: it is shown,
# never checked. A dict under such a key (the path cross-check) is walked like any other.
IDENTIFIER_KEYS = frozenset({"id", "primary", "adapter", "sha256", "digest", "period", "periods", "label", "labels",
                             "binding", "missed", "dates", "path", "url"})


class ReportRefused(CoreRefused):
    """A report the core will not make. The message names the field or the period, never a value."""

    def __init__(self, message: str, status: int = 422):
        super().__init__(message, status)


# ---------- plain values ----------

def _json_safe(value) -> bool:
    try:
        json.dumps(value)
    except (TypeError, ValueError):
        return False
    return True


def _plain(value):
    """The value as plain JSON: dates as ISO text, tuples as lists."""
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def _median(values: list):
    ordered = sorted(values)
    mid = len(ordered) // 2
    return ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2


def _shown_at(value, scale: int) -> str | None:
    """A value shown at its scale (100 for a percent); the exact value is never replaced by what is shown."""
    return None if value is None else pp(value * scale)


def _stats(values: list, scale: int = 1) -> dict:
    """Every value, then the range and median taken on the exact values and only then shown."""
    entry = {"n": len(values), "values": [_shown_at(value, scale) for value in values]}
    if values:
        entry.update(min=_shown_at(min(values), scale), max=_shown_at(max(values), scale),
                     median=_shown_at(_median(values), scale))
    return entry


def _identifier(key) -> bool:
    return key in IDENTIFIER_KEYS or (isinstance(key, str) and key.endswith("_id"))


def _strings(value, key=None):
    """Every text value a report shows, at any depth, whoever supplied it (the core, the method, the domain's tables,
    `first_held`, `inputs_meta`, the audience): never a dict key, and never an identifier value (IDENTIFIER_KEYS)."""
    if isinstance(value, dict):
        for name, item in value.items():
            yield from _strings(item, name)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item, key)
    elif isinstance(value, str) and not _identifier(key):
        yield value


# ---------- the request ----------

def _check_request(method, calendar, audience, use_scope, asof, inputs_meta, first_held) -> None:
    """Refuse, naming the field, what no report can be made from."""
    if method["status"] != "frozen" or method["bands"] is None:
        raise ReportRefused(words.NOT_FROZEN.format(status=method["status"]), 409)
    match, followed = method["match"], method["followed"]
    if calendar.cycle is None:
        for field, used in (("followed.season_benchmark", followed["season_benchmark"]),
                            ("match.season_window", match["season_window"] is not None),
                            ("match.coverage_scope", match["coverage_scope"] == "every_season")):
            if used:
                raise ReportRefused(f"{field}: the {calendar.name} calendar has no season, so the method cannot use "
                                    f"one")
    if match["season_window"] is not None and not followed["season_benchmark"]:
        raise ReportRefused("followed.season_benchmark: a method with a season window shows its season benchmark; "
                            "its pool holds season years, not the dates an unconditional reference needs")
    if not isinstance(audience, str) or not audience:
        raise ReportRefused("audience: expected the name of the audience the report is built for")
    if not (isinstance(use_scope, (set, frozenset)) and use_scope
            and all(isinstance(scope, str) and scope for scope in use_scope)):
        raise ReportRefused("use_scope: expected a non-empty set of use-scope names")
    if asof is not None and (not isinstance(asof, datetime) or asof.utcoffset() is None):
        raise ReportRefused("asof: expected a datetime with a time zone")
    if inputs_meta is not None and not (
            isinstance(inputs_meta, dict) and not set(inputs_meta) & set(CORE_INPUTS) and _json_safe(inputs_meta)
            and all(isinstance(name, str) and isinstance(item, dict) for name, item in inputs_meta.items())):
        raise ReportRefused("inputs_meta: expected {name: {field: JSON text or number}}, with no name "
                            "'states' or 'outcomes'")
    if first_held is not None and not (isinstance(first_held, dict) and _json_safe(list(first_held.values()))):
        raise ReportRefused("first_held: expected {period: JSON text or number}")


def _check_target(states, target) -> None:
    if isinstance(target, datetime) or not isinstance(target, date):
        raise ReportRefused("target: expected a period of the state table (a date, not a datetime)")
    if isinstance(states, dict) and target not in states:
        raise ReportRefused(f"target {target.isoformat()} is not a period of the state table; nothing is matched")


def _latest(states: dict, asof) -> date:
    """The latest period whose state was known by `asof` (the latest period when `asof` is None)."""
    known = [period for period in sorted(states)
             if asof is None or available_instant(states[period]["available"]) <= asof]
    if not known:
        raise ReportRefused("target: no period of the state table was known by the asof instant" if asof is not None
                            else "target: the state table holds no period")
    return known[-1]


def _head(method: dict, use_scope) -> dict:
    return {"engine": ENGINE, "tier": method["tier"], "synthetic": method["synthetic"],
            "method": {"method_id": method["method_id"], "method_version": method["method_version"],
                       "sha256": method["sha256"], "frozen_on": method["frozen_on"].isoformat(),
                       "state_definition": dict(method["state_definition"])},
            "use_scope": sorted(use_scope)}


def _available(given: dict, known: datetime) -> dict:
    basis = given.get("basis")
    return {"precision": given["precision"], "at": given["at"].isoformat(), "known_from": known.isoformat(),
            "basis": basis if isinstance(basis, str) and basis else words.BASIS[given["precision"]]}


def _finish(report: dict, lines: list) -> dict:
    """Check every line and every text value the report shows against the refused words, then seal it with its id."""
    words.check_words(lines + list(_strings(report)))
    report["lines"] = lines
    report["report_id"] = canonical_sha256(report)
    return report


# ---------- provenance: digests of what was read ----------

def _digest(rows: list) -> str:
    return hashlib.sha256(json.dumps(rows, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


def _exact(mapping: dict) -> dict:
    return {str(key): str(value) for key, value in sorted(mapping.items())}


def _reads(inputs) -> list:
    return sorted([str(series), str(kind), day.isoformat()] for series, kind, day in inputs)


def _state_digest(states: dict, target: date) -> dict:
    rows = [[period.isoformat(), _exact(states[period]["values"]), states[period].get("problem"),
             states[period].get("cause"), _reads(states[period]["inputs"]),
             available_instant(states[period]["available"]).isoformat()]
            for period in sorted(p for p in states if p <= target)]
    return {"periods": len(rows), "digest": _digest(rows)}


def _outcome_digest(reach: dict) -> dict:
    rows = []
    for (period, h), entry in sorted(reach.items()):
        if entry["held"]:
            rows.append([period.isoformat(), h, True, _exact(entry["levels"]), _exact(entry["changes"]),
                         _exact(entry["series_changes"]), [entry["measures"]["first"], entry["measures"]["last"]],
                         _exact(entry.get("context", {})), _reads(entry["inputs"])])
        else:
            rows.append([period.isoformat(), h, False, entry["reason"]])
    return {"entries": len(rows), "digest": _digest(rows)}


# ---------- what followed: the outcome table as one report may read it ----------

def _past_cutoff(view: dict, period: date, h: int) -> str | None:
    """Why the outcome at `period` + h is past the report's cutoff, or None. Its window must end by the target and,
    when the end period has a state, that state must have been known by the target's own availability."""
    calendar, states = view["calendar"], view["states"]
    end = calendar.shift(period, h)
    if end > view["target"]:
        return f"its window ends at {calendar.label(end)}, after the target"
    if end in states and available_instant(states[end]["available"]) > view["cutoff"]:
        return f"{calendar.label(end)} was not known by the target's own availability"
    return None


def _reach(view: dict, outcomes: dict) -> dict:
    """{(period, h): entry} for every outcome entry within the cutoff: the only entries any step reads."""
    return {(period, h): by_horizon[str(h)] for period, by_horizon in outcomes.items()
            for h in view["method"]["followed"]["horizons"] if _past_cutoff(view, period, h) is None}


def _held(view: dict, period: date, h: int) -> dict | None:
    entry = view["reach"].get((period, h))
    return entry if entry is not None and entry["held"] else None


def _shown(view: dict, period: date, h: int) -> dict:
    """What followed `period` at horizon h, copied from the outcome table and rounded for showing; never filled."""
    out = {"period": view["calendar"].shift(period, h).isoformat()}
    entry = view["reach"].get((period, h))
    if entry is None:
        reason = _past_cutoff(view, period, h) if period in view["outcomes"] else None
        return {**out, "held": False, "reason": reason or "no outcome is supplied for this period"}
    if not entry["held"]:
        return {**out, "held": False, "reason": entry["reason"]}
    out["held"] = True
    for field in ("levels", "changes"):
        out[field] = {name: pp(value) for name, value in entry[field].items()}
    out["series_changes_pct"] = {name: _shown_at(value, 100) for name, value in entry["series_changes"].items()}
    out["measures"] = {"first": entry["measures"]["first"], "last": entry["measures"]["last"]}
    if "context" in entry:  # explanatory, per episode only: never summarised
        out["context"] = {name: value if isinstance(value, str) else pp(value)
                          for name, value in entry["context"].items()}
    return out


def _distribution(view: dict, periods: list, horizons: list) -> dict:
    """Each followed feature's change and each followed series' change (in percent) at each horizon, over the held
    entries."""
    followed, out = view["method"]["followed"], {}
    for field, ids, key, scale in KINDS:
        out[key] = {}
        for name in followed[ids]:
            per = {}
            for h in horizons:
                entries = [entry for entry in (_held(view, period, h) for period in periods) if entry is not None]
                per[str(h)] = _stats([entry[field][name] for entry in entries if name in entry[field]], scale)
            out[key][name] = per
    return out


def _same_season(calendar, a: date, b: date) -> bool:
    distance = calendar.season_distance(a, b)
    return distance is not None and distance[0] == 0


def _same_month(view: dict, period: date) -> dict:
    """Ruling R7: the episode beside the same calendar month of every other year, at each horizon that is not
    summarised. Anchors share the episode's own season (not the target's), leave the episode out, start at
    `pool_from`, need a held outcome within the cutoff at h, and need no state. A reference across years for one
    episode, never a summary across episodes."""
    method, calendar = view["method"], view["calendar"]
    followed, pool_from = method["followed"], method["match"]["pool_from"]
    months = [a for a in sorted(view["outcomes"]) if a != period and (pool_from is None or a >= pool_from)
              and _same_season(calendar, a, period)]
    out = {}
    for h in followed["horizons"]:
        if h in followed["summarised_horizons"]:
            continue
        anchors = [(a, _held(view, a, h)) for a in months if _held(view, a, h) is not None]
        own = _held(view, period, h)
        item = {"anchors": [a.isoformat() for a, _ in anchors], "labels": [calendar.label(a) for a, _ in anchors],
                "n": len(anchors)}
        for field, ids, key, scale in KINDS:
            item[key] = {}
            for name in followed[ids]:
                values = [entry[field][name] for _, entry in anchors if name in entry[field]]
                cell = {"episode": None if own is None else _shown_at(own[field].get(name), scale), "n": len(values)}
                if values:
                    cell.update(median=_shown_at(_median(values), scale), min=_shown_at(min(values), scale),
                                max=_shown_at(max(values), scale))
                item[key][name] = cell
        out[str(h)] = item
    return out


def _record(view: dict, item: dict, with_same_month: bool) -> dict:
    """One episode: its state, why it qualified, the exact input observations it shares with the target's state (an
    intersection of input sets, never calendar proximity), what followed it and, under R7, its same-month reference."""
    period, states, calendar = item["period"], view["states"], view["calendar"]
    own, target_inputs = states[period]["inputs"], states[view["target"]]["inputs"]
    shared = sorted(own & target_inputs, key=lambda read: (read[2], str(read[0]), str(read[1])))
    record = {"period": period.isoformat(), "label": calendar.label(period), "season_year": item["season_year"],
              "offset": item["offset"],
              "run": {"first": item["run"]["first"].isoformat(), "last": item["run"]["last"].isoformat(),
                      "periods": item["run"]["periods"]},
              "values": {name: pp(value) for name, value in states[period]["values"].items()},
              "binding": item["binding"], "binding_ratio": pp(item["key"], signed=False),
              "shared_inputs": {"count": len(shared), "checked": len(own), "target_checked": len(target_inputs),
                                "dates": [f"{series} {kind} {day.isoformat()}" for series, kind, day in shared]},
              "subsequent": {str(h): _shown(view, period, h) for h in view["method"]["followed"]["horizons"]},
              "lane": "reconstruction"}
    if with_same_month:
        record["same_month"] = _same_month(view, period)
    return record


def _reference(view: dict, rows: list) -> dict:
    """What followed each row's period (a row needs the primary feature at its period), at every horizon."""
    primary, states = view["method"]["primary"], view["states"]
    kept = [(unit, period) for unit, period in rows if primary in states.get(period, {"values": {}})["values"]]
    return {"units": [str(unit) for unit, _ in kept], "periods": [period.isoformat() for _, period in kept],
            "horizons": _distribution(view, [period for _, period in kept], view["method"]["followed"]["horizons"])}


def _references(view: dict, eligible: list, pool: list, target_values: dict) -> dict:
    """The season benchmark (each benchmark year's same-season anchor of the target: the pool's season years with a
    season window, else the distinct years of eligible periods) or the unconditional reference (every pool date); and
    the level reference, matched on the primary feature alone."""
    method, calendar = view["method"], view["calendar"]
    seasonal = method["match"]["season_window"] is not None
    if method["followed"]["season_benchmark"]:
        years = pool if seasonal else sorted({state["period"].year for state in eligible})
        name, rows = "season", [(year, calendar.season_anchor(year, view["target"])) for year in years]
    else:
        name, rows = "unconditional", [(period.isoformat(), period) for period in pool]
    level_bands = {n: (method["bands"][n] if n == method["primary"] else OPEN) for n in method["matched"]}
    level, _, _ = band_rule(eligible, target_values, level_bands, method, calendar)
    level_rows = [(item["season_year"] if seasonal else item["period"].isoformat(), item["period"]) for item in level]
    return {name: _reference(view, rows), "level": _reference(view, level_rows)}


# ---------- matching's companions ----------

def _nearest(eligible: list, target_values: dict, method: dict, calendar) -> dict:
    bands, matched = method["bands"], method["matched"]
    best = min(eligible, key=lambda s: (band_ratio(s["values"], target_values, bands, matched)[0], abs(s["offset"]),
                                        s["period"]))
    missed = [n for n in matched if abs(best["values"][n] - target_values[n]) > bands[n]]
    text = "; ".join(f"{method['features'][n]['words']} {pp(best['values'][n] - target_values[n])} apart (band "
                     f"{pp(bands[n], signed=False)})" for n in missed)
    return {"period": best["period"].isoformat(), "label": calendar.label(best["period"]), "missed": missed,
            "words": text}


def _cross_checks(view, eligible, computed, target_values, pool: int, limiting) -> dict:
    """Cross-checks B (standardised distance) and C (path). One that cannot be computed is unavailable, with its
    reason; the band result of record and the other comparison stand. Nothing is filled to make one computable."""
    method, calendar, states, target = view["method"], view["calendar"], view["states"], view["target"]
    features = method["features"]
    sigma = spreads(computed, method["matched"]) if computed else {}
    flat = zero_spread(sigma) if computed else []
    if not computed or flat:
        reason = (f"the standardised distance divides by each feature's spread; "
                  f"{', '.join(features[n]['words'] for n in flat)} had zero spread over the {len(computed)} "
                  f"computed states" if computed else
                  "the standardised distance needs the spread of computed states, and none lies in the pool's era")
        distance = {"available": False, "verdict": None, "periods": [], "reason": reason}
    else:
        found = distance_rule(eligible, target_values, sigma, method, calendar)
        distance = {"available": True, "verdict": verdict_of(len(found), pool, method, limiting),
                    "periods": [item["period"].isoformat() for item in found]}
    cross = method["match"]["cross_check"]
    gap = target_path_gap(states, calendar, target, method)
    if gap is not None:
        path = {"available": False, "verdict": None, "periods": [], "candidates_without_full_path": None,
                "reason": f"the target's {cross['path_periods']}-period path of "
                          f"{features[cross['path_feature']]['words']} lacks {calendar.label(gap[0])}: {gap[1]}"}
    else:
        found, skipped = path_rule(eligible, states, calendar, target, method)
        path = {"available": True, "verdict": verdict_of(len(found), pool, method, limiting),
                "periods": [item["period"].isoformat() for item in found], "candidates_without_full_path": skipped}
    return {"sigma": {n: pp(value, signed=False) for n, value in sigma.items()}, "distance": distance, "path": path}


# ---------- the report ----------

def analyse(method: dict, states: dict, outcomes: dict, calendar, target: date | None = None,
            asof: datetime | None = None, audience: str = "owner", use_scope: frozenset = frozenset({"open"}),
            first_held: dict | None = None, inputs_meta: dict | None = None) -> dict:
    """The descriptive analogue report for `target` (default: the latest period whose state was known by `asof`, or
    the latest period). `use_scope` is derived by the domain from every series its tables read; a report for any
    audience but the owner withholds everything when it holds `personal_research_use`. Refuses (ReportRefused, or
    CoreRefused from the contract checks) rather than guess."""
    _check_request(method, calendar, audience, use_scope, asof, inputs_meta, first_held)
    report = _head(method, use_scope)
    if audience != "owner" and PERSONAL in use_scope:
        report["result"] = {"verdict": "data_restricted", "words": words.RESTRICTED, "audience": audience}
        return _finish(report, [words.RESTRICTED])
    if target is not None:
        _check_target(states, target)
    followed = method["followed"]
    check_states(states, method["matched"])
    check_outcomes(outcomes, followed["horizons"], window=followed["outcome_window"],
                   followed={"features": followed["features"], "series": followed["series"]})
    target = target if target is not None else _latest(states, asof)
    tstate, label = states[target], calendar.label(target)
    cutoff = available_instant(tstate["available"])
    report["target"] = {"period": target.isoformat(), "label": label, "available": _available(tstate["available"],
                                                                                              cutoff)}
    if asof is not None:
        asof = asof.astimezone(timezone.utc)
        report["asof"] = asof.isoformat()
        if cutoff > asof:
            text = words.not_available_words(label, asof.isoformat(), cutoff.isoformat())
            report["result"] = {"verdict": "target_not_available", "words": text, "audience": audience}
            return _finish(report, [text])

    view = {"method": method, "states": states, "outcomes": outcomes, "calendar": calendar, "target": target,
            "cutoff": cutoff}
    view["reach"] = _reach(view, outcomes)
    report["inputs"] = {"states": _state_digest(states, target), "outcomes": _outcome_digest(view["reach"]),
                        **json.loads(json.dumps(inputs_meta or {}))}
    report["lanes"] = {"reconstruction": words.RECONSTRUCTION, "published_at_time": words.PUBLISHED,
                       "held_at_time": None if first_held is None else json.loads(json.dumps(first_held.get(target)))}
    lines = [words.RECONSTRUCTION, words.PUBLISHED]
    if tstate.get("problem") is not None:
        short = tstate["cause"] == "before_history"
        text = words.target_problem_words(label, tstate["problem"], short)
        report["result"] = {"verdict": "history_too_short" if short else "target_not_computable", "words": text,
                            "episodes": [], "audience": audience}
        return _finish(report, lines + [text])
    target_values = tstate["values"]
    report["target"]["state"] = {name: pp(value) for name, value in target_values.items()}

    eligible, computed = scan(states, calendar, target, method)  # matching never receives the outcome table (R5)
    pool = pool_of(eligible, method, calendar)
    seasonal = method["match"]["season_window"] is not None
    unit_word = "years at this season" if seasonal else "separate windows"
    report["pool"] = {"units": [str(unit) for unit in pool], "count": len(pool), "eligible_periods": len(eligible),
                      "unit": unit_word, "complete_blocks": None if seasonal else blocks_of(eligible, method, calendar)}
    cov = coverage(states, calendar, target, method)  # the domain's policy: the limiting season can cap the method
    report["coverage"] = {"scope": "target"} if cov is None else {
        **cov, "limiting": {**cov["limiting"], "season": cov["limiting"]["season"].isoformat()}}
    limiting = None if cov is None else cov["limiting"]["pool"]
    episodes, set_aside, qualifying = band_rule(eligible, target_values, method["bands"], method, calendar)
    verdict = verdict_of(len(episodes), len(pool), method, limiting)
    shown = [] if verdict in ("history_too_short", "coverage_too_short") else episodes
    with_same_month = followed["season_benchmark"] and any(h not in followed["summarised_horizons"]
                                                           for h in followed["horizons"])
    records = [_record(view, item, with_same_month) for item in shown]
    near = _nearest(eligible, target_values, method, calendar) if verdict == "no_match" else None
    result = {"verdict": verdict, "qualifying_periods": qualifying, "episodes": records,
              "set_aside": [{"period": item["period"].isoformat(), "overlaps": item["overlaps"].isoformat()}
                            for item in set_aside],
              "nearest": near, "words": words.verdict_words(verdict, len(shown), len(pool), method, near, unit_word,
                                                            cov),
              "summary": (_distribution(view, [item["period"] for item in shown], followed["summarised_horizons"])
                          if verdict == "analogue_set" else None),
              "stability": None, "leave_one_out": None, "regime": None, "audience": audience}
    if verdict in ("analogue_set", "isolated_parallels"):
        found = stability(eligible, target_values, episodes, method, calendar)
        for record, item in zip(records, shown):
            record["core"] = unit_of(item, episodes) in found["core"]
        result.update(stability=_plain(found),
                      leave_one_out=_plain(leave_one_out(eligible, target_values, episodes, method, calendar)),
                      regime=_plain(regime_split(eligible, target_values, episodes, method, calendar)))
    report["result"] = result
    report["cross_check"] = _cross_checks(view, eligible, computed, target_values, len(pool), limiting)
    report["references"] = _references(view, eligible, pool, target_values)
    lines.append(result["words"])
    if records:
        lines.append(words.shared_inputs_line(records))
    if method["not_compared"]:
        lines.append("Not compared: " + ", ".join(method["not_compared"]) + ".")
    return _finish(report, lines)
