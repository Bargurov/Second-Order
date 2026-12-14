"""Read-only, unreviewed interpretations of a physical balance, in file order.

Use one verified vintage per evaluation. Reference matches and scheduled times are caller inputs.
All comparisons use the seasonal engine's exact values. No observations are fetched or saved.
"""
import re
from datetime import date, datetime
from fractions import Fraction
from pathlib import Path

from . import balance_definition as schema, balance_season as season, bis_snapshot, store
from .balance_definition import BalanceRefused
from .balance_engine import ENGINE_VERSION, period_balance
from .fuels_mechanisms import check_text
from .fuels_sources import FuelsRefused

READINGS_VERSION = "balance-readings-0.1"
_TOP = {"readings_version", "definition_id", "number", "prepared_on", "author", "review", "readings"}
_PROSE = ("title", "logic", "signature", "outside", "cannot_tell")
_ITEM = {"id", "applies_when", "checks", *_PROSE}
_PARAMS = {
    "position": {"positions", "offset"}, "four_week_position": {"positions"},
    "share": {"threshold"}, "kept_later": {"threshold"}, "sign_next": set(),
    "vs_average": {"weakens_if"}, "sum_later": {"weakens_if"}, "monthly": {"series", "weakens_if"},
}
_YEAR = re.compile(r"\b(?:19|20)[0-9]{2}\b")
_REFUSED = re.compile(r"\b(probability|probable|likely|likelihood|chance|odds|confidence|confident|certain|"
                      r"explains|cause|because|driver)\b", re.I)


def _text(value, where):
    try:
        check_text(value, where, schema.MAX_TEXT, digits=False)
    except FuelsRefused:
        raise schema._bad(where, "expected general mechanism prose") from None
    schema._check(value.strip() and not re.search(r"\d", _YEAR.sub("", value)) and not _REFUSED.search(value),
                  where, "expected neutral prose with no digits except years")


def _check_kind(raw, roles, context, stock, where):
    kind = raw.get("kind") if isinstance(raw, dict) else None
    schema._check(isinstance(kind, str) and kind in _PARAMS, where + ".kind", "expected a check kind")
    schema._fields(raw, {"kind", "role"} | _PARAMS[kind], where)
    allowed = [stock] if kind == "kept_later" else roles + context if kind == "position" else roles
    schema._check(raw["role"] in allowed, where + ".role", "expected a declared role for this kind")
    if kind == "position":
        schema._int(raw["offset"], 0, 0, where + ".offset")
    if "positions" in raw:
        pos = schema._list(raw["positions"], 1, 2, where + ".positions")
        schema._check(all(p in ("below", "within", "above") for p in pos) and len(set(pos)) == len(pos),
                      where + ".positions", "expected distinct positions")
    if "threshold" in raw:
        schema._check(raw["threshold"] == ("1/3" if kind == "share" else "2/3"),
                      where + ".threshold", "expected the threshold for this kind")
    if kind == "monthly":
        _text(raw["series"], where + ".series")
    if "weakens_if" in raw:
        options = {"vs_average": ("against_or_equal", "at_or_below", "at_or_above"),
                   "sum_later": ("same_direction", "nonpositive", "nonnegative"),
                   "monthly": ("above_weekly_derived", "below_weekly_derived")}
        schema._check(raw["weakens_if"] in options[kind], where + ".weakens_if", "expected a listed condition")


def check_readings(definition: dict, raw: object, number: int) -> dict:
    record = schema._fields(raw, _TOP, "readings")
    for key, expected in (("readings_version", READINGS_VERSION), ("number", number),
                          ("definition_id", definition["id"]), ("review", "unreviewed")):
        schema._check(record[key] == expected, key, "expected the matching field")
    schema._int(record["number"], 1, 9999, "number")
    schema._day(record["prepared_on"], "prepared_on")
    schema._check(record["author"] in ("Claude (AI-drafted)", "Codex (AI-drafted)", "Owner"),
                  "author", "expected a known author")
    roles = [term["role"] for term in definition["terms"]]
    context = [term["role"] for term in definition["context"]]
    seen = set()
    for i, item in enumerate(schema._list(record["readings"], 1, 100, "readings")):
        where = f"readings[{i}]"
        schema._fields(item, _ITEM, where)
        schema._unique_id(item["id"], seen, where + ".id")
        schema._check(item["applies_when"] in ("draw", "build", "either"), where + ".applies_when",
                      "expected a direction")
        for key in _PROSE:
            _text(item[key], where + "." + key)
        schema._check(item["logic"].startswith(("If ", "When ")), where + ".logic", "expected conditional logic")
        for j, check in enumerate(schema._list(item["checks"], 1, 50, where + ".checks")):
            _check_kind(check, roles, context, definition["stock"]["role"], f"{where}.checks[{j}]")
    return record


def load_readings(definition: dict, folder: Path = schema.CONTENT_DIR) -> list:
    """All versions in order with canonical SHA-256 digests. No automatic version selection."""
    schema._id(definition["id"], "definition_id")
    paths = sorted((Path(folder) / definition["id"]).glob("readings-*.json"))
    if not paths:
        raise BalanceRefused(503, "readings: no record on this machine")
    result = []
    for number, path in enumerate(paths, 1):
        schema._check(path.name == f"readings-{number:04}.json", "number", "expected consecutive files from 0001")
        try:
            schema._check(path.stat().st_size <= schema.MAX_FILE_BYTES, "readings", "expected a limited file")
            raw = bis_snapshot._strict_json(path.read_bytes().decode("utf-8"), "readings")
        except (OSError, UnicodeDecodeError, bis_snapshot.SnapshotRefused):
            raise schema._bad("readings", "expected readable strict UTF-8 JSON") from None
        checked = check_readings(definition, raw, number)
        result.append((checked, store.digest(checked)))
    return result


def _cannot(reason, **detail):
    return {"state": "cannot_check", "reason": reason, **detail}


def _result(weakens, value, **detail):
    return {"state": "weakens" if weakens else "does_not_weaken", "value": value, **detail}


def _terms(comparison):
    return {t["role"]: t for t in comparison["terms"]}


def _window(definition, vintage, comparison, scheduled, size):
    """Only require current observations through the check's own horizon. Retain the common reference lags."""
    weeks = comparison["weeks"][:size]
    if len(comparison["years"]) < season.MIN_YEARS:
        return _cannot("too_few_years", excluded=comparison["excluded"])
    needs = []
    used = [d for year in comparison["years"] for d in year["weeks"][:size]]
    for day in dict.fromkeys(used + weeks):
        # Do not use subsequent rows beyond the scheduled cutoff, even in an inconsistent input table.
        when = scheduled.get(day)
        if day > comparison["period"] and when is not None and when > vintage["retrieved_at"]:
            needs.append({"period": day, "scheduled": when})
            continue
        balance = period_balance(definition, vintage["table"], day)
        if balance["state"] == "computed":
            if not balance["closes"]:
                return _cannot("does_not_close", period=day)
            continue
        problems = balance["problems"]
        if any(p["code"] != "not_held" for p in problems):
            return _cannot("period_withheld", problems=problems)
        if day > comparison["period"] and when is None:
            return _cannot("schedule_unknown", period=day)
        return _cannot("not_held", problems=problems)
    if needs:
        return {"state": "waiting", "needs": needs}
    return None


def _next_terms(definition, table, later, references):
    """The next release alone suffices. Restrict both weeks to the full horizon's common reference lags."""
    days = later["weeks"][:2]
    common = {day: [references[day][y["lag"] - 1] for y in later["years"]] for day in days}
    return [_terms(season.week_comparison(definition, table, day, common)) for day in days]


def _evaluate_check(check, data):
    kind, role = check["kind"], check["role"]
    if kind == "monthly":
        return _cannot("monthly_not_held")
    if kind == "position" and role in data["context"]:
        state = data["states"].get(role)
        if state != "verified":
            return _cannot("not_in_vintage" if state is None else "not_verified", verification=state)
        item = data["context"][role]
        if item["problems"]:
            return _cannot(item["problems"][0]["code"], problems=item["problems"])
        return _result(item["position"] in check["positions"], item["position"])
    if kind == "kept_later":
        if data["later_problem"]:
            return data["later_problem"]
        later = data["later"]
        initial = later["per_week"][0]["stock_change_deviation"]
        if not initial:
            return _cannot("zero_start")
        retained = later["sums"]["stock_change_deviation"] / initial
        return _result(retained >= Fraction(check["threshold"]), retained)
    term = data["terms"][role]
    if kind in ("position", "four_week_position"):
        if kind == "four_week_position":
            if data["four_problem"]:
                return data["four_problem"]
            term = data["four"][role]
        return _result(term["position"] in check["positions"], term["position"])
    if kind == "share":
        value = term["share_of_difference"]
        return _result(term["standing"] == "offsetting" or value < Fraction(check["threshold"]),
                       value, standing=term["standing"])
    if kind == "sign_next":
        if data["next_problem"]:
            return data["next_problem"]
        first, other = [terms[role]["rate_deviation"] for terms in data["next"]]
        if not first:
            return _cannot("zero_start")
        return _result(first * other > 0, other, initial=first)
    # Compare the *rate*, not its signed stock contribution. The sign maps the rate back to stock direction.
    along = term["sign"] * data["direction_sign"]
    if kind == "vs_average":
        value = term["rate_deviation"]
        return _result({"against_or_equal": value * along <= 0, "at_or_below": value <= 0,
                        "at_or_above": value >= 0}[check["weakens_if"]], value)
    if kind == "sum_later":
        if data["later_problem"]:
            return data["later_problem"]
        value = data["later"]["sums"]["rate_deviation"][role]
        return _result({"same_direction": value * along > 0, "nonpositive": value <= 0,
                        "nonnegative": value >= 0}[check["weakens_if"]], value)
    raise ValueError("unknown check kind")


def evaluate_readings(definition: dict, record: dict, vintage: dict, period: date, references: dict,
                      scheduled: dict) -> dict:
    """Read a checked definition and one verified vintage. Times are aware, the schedule in publisher local time."""
    check_readings(definition, record, record.get("number"))
    retrieved = vintage["retrieved_at"]
    for stamp in [retrieved, *scheduled.values()]:
        if not isinstance(stamp, datetime) or stamp.utcoffset() is None:
            raise ValueError("expected aware release and retrieval times")
    release = scheduled.get(period)
    prepared = date.fromisoformat(record["prepared_on"])
    mode = None if release is None else "prospective" if release.date() > prepared else "replay"
    reply = {"engine_version": ENGINE_VERSION, "season_version": season.SEASON_VERSION,
             "definition_id": definition["id"], "author": record["author"], "review": record["review"],
             "number": record["number"], "prepared_on": prepared,
             "readings_version": READINGS_VERSION, "definition_sha256": store.digest(definition),
             "readings_sha256": store.digest(record), "vintage": vintage["id"], "retrieved_at": retrieved,
             "mode": mode, "period": period, "scheduled": release, "readings": [], "direction": None, "reason": None}
    if vintage["mixed"] is not None:
        return {**reply, "reason": "mixed_vintage"}
    table = vintage["table"]
    week = season.week_comparison(definition, table, period, references)
    reply["years"], reply["excluded"] = week["years"], week["excluded"]
    if week["problems"]:
        return {**reply, "reason": week["problems"][0]["code"], "problems": week["problems"]}
    if week["shares"]["withheld"]:
        reason = week["shares"]["withheld"]["code"]
        if reason in ("equals_norm", "within_rounding", "rounding_only"):
            reply["readings"] = [{"id": item["id"], "state": "not_applicable", "checks": []}
                                 for item in record["readings"]]
        return {**reply, "reason": reason}
    direction = "draw" if week["shares"]["direction"] == "below" else "build"
    reply["direction"] = direction
    later = season.later_comparison(definition, table, period, references)
    four = season.four_week_comparison(definition, table, period, references)
    reply["windows"] = {c["kind"]: {k: c[k] for k in ("years", "excluded", "calendar_flags")} for c in (four, later)}
    context = season.context_ranges(definition, vintage["context"], period, week)
    next_problem = _window(definition, vintage, later, scheduled, 2)
    data = {"terms": _terms(week), "direction_sign": -1 if direction == "draw" else 1,
            "states": vintage["context_states"], "context": {item["role"]: item for item in context},
            "four": _terms(four), "four_problem": _window(definition, vintage, four, {}, 4),
            "later": later, "later_problem": _window(definition, vintage, later, scheduled, 4),
            "next_problem": next_problem,
            "next": None if next_problem else _next_terms(definition, table, later, references)}
    for item in record["readings"]:
        applies = item["applies_when"] in (direction, "either")
        checks = [{**c, **_evaluate_check(c, data)} for c in item["checks"]] if applies else []
        reply["readings"].append({"id": item["id"], "state": "applicable" if applies else "not_applicable",
                                  "checks": checks})
    return reply
