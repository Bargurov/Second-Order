"""The analogue-features-1.0 state definition: its strict reader, its calendar, and observations brought to the state's
frequency. An optional helper of the period-neutral analogue core (design section 18.1).

A definition describes a domain's state: the series and how each becomes the calendar's frequency, the span one value
measures, derived identities, the norm, the features from a closed operator vocabulary, the display splits, what is
followed afterwards and the declared breaks. The core method's fields (matched features, bands, match rules, horizons)
are not here. A refusal names the field, never a value.

Pure and offline: no file, no network, no clock. Data only ever moves to a lower frequency, by a declared rule; weekly
to monthly is refused, because a week can straddle two months. Nothing is filled: a period with too few figures has no
value, with the reason. Values are exact (Fractions). Ported from the design prototype's cda_method.py (its definition
parts) and cda_calendar.py (availability and aggregation).
"""
from datetime import date, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
import re

from second_order.analogue_calendars import AnnualCalendar, MonthlyCalendar, QuarterlyCalendar, WeeklyCalendar
from second_order.analogue_core_contract import CoreRefused
from second_order.analogue_core_method import canonical_sha256

SCHEMA = "analogue-features-1.0"
TOP = {"schema", "definition_id", "version", "synthetic", "calendar", "series", "derived", "norm", "features",
       "display", "outcomes", "breaks"}
CALENDAR = {"kind", "week_ending", "seasonal"}
SERIES = {"id", "adapter", "source_id", "label", "unit", "span", "frequency", "aggregate", "availability", "use_scope",
          "revisions"}
DERIVED = {"id", "op", "terms", "unit", "words"}
FEATURE = {"id", "words", "op", "of", "k", "unit"}
DISPLAY = {"id", "op", "of", "k"}
BREAK = {"period", "series", "kind", "source", "note"}
FREQUENCIES = ("daily", "weekly", "monthly", "quarterly", "annual")
RANK = {name: rank for rank, name in enumerate(FREQUENCIES)}
STATE_FREQUENCIES = ("weekly", "monthly", "quarterly", "annual")
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
# The declared ways a finer series may become a coarser one. Weekly to monthly is absent on purpose: a week can
# straddle two months, and splitting it would manufacture figures no one published.
AGGREGATIONS = {("daily", "monthly"), ("daily", "quarterly"), ("daily", "annual"), ("monthly", "quarterly"),
                ("monthly", "annual"), ("quarterly", "annual")}
AGGREGATE_HOW = ("mean", "last", "sum")
# The closed vocabulary. Each operator reads the period and earlier ones only (a test alters every later value).
OPERATORS = {"value": False, "norm_gap_pct": False, "norm_gap": False, "change": True, "pct_change": True,
             "mean": True}  # True: the operator takes k
DISPLAY_OPERATORS = ("gap_change_split",)
NORMS = ("same_season_trailing_mean", "trailing_mean", "none")
BREAK_KINDS = ("definition", "coverage", "base", "regime")  # regime: robustness split only, never a gap
USE_SCOPES = ("open", "personal_research_use")
AVAILABILITY = {"lag_days": {"days": (0, 400)}, "day_of_month_after": {"months": (1, 24), "day": (1, 28)},
                "annual_publication": {"month": (1, 12), "day": (1, 31)}}
SPAN_WORDS = ("the number of the calendar's periods one value measures: 0 for a level or stock at the period's end, 1 "
              "for a flow or mean over the period, 12 for a 12-month change; it is required and never defaulted")
SLUG = re.compile(r"[a-z0-9-]{3,80}")
DAY = re.compile(r"\d{4}-\d\d-\d\d")


class DefinitionRefused(CoreRefused):
    """A definition file the helper will not use; the message names the field. Status 500: an invalid file."""

    def __init__(self, message: str, status: int = 500):
        super().__init__(message, status)


def _need(ok: bool, where: str, rule: str) -> None:
    if not ok:
        raise DefinitionRefused(f"definition file, {where}: {rule}")


def _fields(value, names: set, where: str) -> dict:
    _need(isinstance(value, dict), where, "expected an object")
    missing, unknown = sorted(names - set(value)), sorted(set(value) - names)
    _need(not missing and not unknown, where, "expected exactly the listed fields" +
          (f"; missing {', '.join(missing)}" if missing else "") +
          (f"; unknown {', '.join(unknown)}" if unknown else ""))
    return value


def _text(value, where: str) -> str:
    _need(isinstance(value, str) and value != "", where, "expected text")
    return value


def _int(value, where: str, low: int = 1, high: int = 10_000) -> int:
    _need(isinstance(value, int) and not isinstance(value, bool) and low <= value <= high, where,
          "expected a whole number in range")
    return value


def _day(value, where: str) -> date:
    _need(isinstance(value, str) and DAY.fullmatch(value) is not None, where, "expected YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise DefinitionRefused(f"definition file, {where}: expected a real date") from None


def _ids(value, where: str, known) -> list:
    _need(isinstance(value, list) and all(isinstance(v, str) for v in value) and len(set(value)) == len(value),
          where, "expected a list of distinct ids")
    _need(all(v in known for v in value), where, "expected ids declared in the definition")
    return list(value)


# ---------- the reader ----------

def _calendar(raw) -> dict:
    cal = _fields(raw, CALENDAR, "calendar")
    kind = cal["kind"]
    _need(kind in STATE_FREQUENCIES, "calendar.kind", "expected weekly, monthly, quarterly or annual")
    _need(isinstance(cal["seasonal"], bool), "calendar.seasonal", "expected true or false")
    if kind == "weekly":
        _need(cal["week_ending"] in WEEKDAYS, "calendar.week_ending", "a weekly state names the weekday its weeks end on")
        _need(cal["seasonal"], "calendar.seasonal", "a weekly calendar always has its seasons")
    else:
        _need(cal["week_ending"] is None, "calendar.week_ending", "only a weekly state has one")
    _need(kind != "annual" or not cal["seasonal"], "calendar.seasonal", "annual figures have no season")
    return {"kind": kind, "week_ending": cal["week_ending"], "seasonal": cal["seasonal"],
            "weekday": WEEKDAYS.index(cal["week_ending"]) if kind == "weekly" else None}


def _availability(rule, where: str) -> dict:
    _need(isinstance(rule, dict) and rule.get("kind") in AVAILABILITY, where,
          "expected lag_days, day_of_month_after or annual_publication")
    fields = AVAILABILITY[rule["kind"]]
    _fields(rule, {"kind", "basis", *fields}, where)
    _text(rule["basis"], f"{where}.basis")
    for name, (low, high) in fields.items():
        _int(rule[name], f"{where}.{name}", low=low, high=high)
    if rule["kind"] == "annual_publication":
        try:
            date(2001, rule["month"], rule["day"])
        except ValueError:
            raise DefinitionRefused(f"definition file, {where}: expected a real month and day") from None
    return dict(rule)


def _one_series(item, n: int, kind: str) -> dict:
    sid = item.get("id") if isinstance(item, dict) else None
    where = f"series[{n}] ({sid})"
    _need(not isinstance(item, dict) or "span" in item, f"{where}.span", "span is " + SPAN_WORDS)
    _fields(item, SERIES, where)
    _text(sid, f"{where}.id")
    _need(isinstance(item["span"], int) and not isinstance(item["span"], bool) and 0 <= item["span"] <= 600,
          f"{where}.span", "expected a whole number, 0 or more: " + SPAN_WORDS)
    freq = item["frequency"]
    _need(freq in FREQUENCIES, f"{where}.frequency", "unknown frequency")
    _need(RANK[freq] <= RANK[kind], f"{where}.frequency",
          f"a {freq} series cannot enter a {kind} state: no rule makes {kind} figures from {freq} ones")
    if freq == kind:
        _need(item["aggregate"] is None, f"{where}.aggregate", "a series at the state's frequency is not aggregated")
    else:
        agg = item["aggregate"]
        _need(isinstance(agg, dict) and set(agg) == {"how", "minimum"}, f"{where}.aggregate",
              "a finer series needs {how, minimum}")
        _need((freq, kind) in AGGREGATIONS, f"{where}.aggregate",
              f"no declared rule turns {freq} figures into {kind} ones")
        _need(agg["how"] in AGGREGATE_HOW, f"{where}.aggregate.how", "expected mean, last or sum")
        _int(agg["minimum"], f"{where}.aggregate.minimum", high=400)
    _need(item["use_scope"] in USE_SCOPES, f"{where}.use_scope", "expected open or personal_research_use")
    for name in ("adapter", "source_id", "label", "unit", "revisions"):
        _text(item[name], f"{where}.{name}")
    return {**item, "availability": _availability(item["availability"], f"{where}.availability")}


def _operand(value, where: str, series: set, features: set) -> dict:
    _need(isinstance(value, dict) and len(value) == 1 and set(value) <= {"series", "feature"}, where,
          "expected {\"series\": id} or {\"feature\": id}")
    kind, ref = next(iter(value.items()))
    _need(ref in (series if kind == "series" else features), where, f"names a {kind} that is not declared before it")
    return {"kind": kind, "id": ref}


def _features(raw, ids: set, norm: dict) -> dict:
    _need(isinstance(raw, list) and raw, "features", "expected a non-empty list")
    features = {}
    for n, item in enumerate(raw):
        where = f"features[{n}]"
        _fields(item, FEATURE, where)
        _need(isinstance(item["id"], str) and item["id"] != "" and item["id"] not in ids | set(features),
              f"{where}.id", "expected a unique id")
        _need(item["op"] in OPERATORS, f"{where}.op", "not in the operator vocabulary")
        operand = _operand(item["of"], f"{where}.of", ids, set(features))
        if item["op"] in ("norm_gap_pct", "norm_gap"):
            _need(operand["kind"] == "series", f"{where}.of", "a gap to the norm is taken of a series")
            _need(norm["kind"] != "none", f"{where}.op", "the definition declares no norm")
        if OPERATORS[item["op"]]:
            _int(item["k"], f"{where}.k", high=600)
        else:
            _need(item["k"] is None, f"{where}.k", "this operator takes no k")
        _text(item["words"], f"{where}.words")
        _text(item["unit"], f"{where}.unit")
        features[item["id"]] = {**item, "of": operand}
    return features


def read_definition(raw: dict) -> dict:
    """The parsed definition, if it is exactly the committed shape; otherwise DefinitionRefused naming the field."""
    d = _fields(raw, TOP, "file")
    _need(d["schema"] == SCHEMA, "schema", f"expected {SCHEMA}")
    _need(isinstance(d["definition_id"], str) and SLUG.fullmatch(d["definition_id"]) is not None, "definition_id",
          "expected a lower-case slug")
    _need(isinstance(d["synthetic"], bool), "synthetic", "expected true or false")
    out = {"schema": SCHEMA, "definition_id": d["definition_id"], "version": _text(d["version"], "version"),
           "synthetic": d["synthetic"], "calendar": _calendar(d["calendar"])}
    kind = out["calendar"]["kind"]
    _need(isinstance(d["series"], list) and d["series"], "series", "expected a non-empty list")
    series = {}
    for n, item in enumerate(d["series"]):
        parsed = _one_series(item, n, kind)
        _need(parsed["id"] not in series, f"series[{n}].id", "expected a unique id")
        series[parsed["id"]] = parsed
    out["series"] = series

    _need(isinstance(d["derived"], list), "derived", "expected a list")
    derived = {}
    for n, item in enumerate(d["derived"]):
        where = f"derived[{n}]"
        _fields(item, DERIVED, where)
        _need(isinstance(item["id"], str) and item["id"] not in series | derived, f"{where}.id",
              "expected a unique id")
        _need(item["op"] == "signed_sum", f"{where}.op", "only signed_sum (an accounting identity) is offered")
        _need(isinstance(item["terms"], list) and item["terms"], f"{where}.terms", "expected a non-empty list")
        for t, term in enumerate(item["terms"]):
            _need(isinstance(term, dict) and set(term) == {"series", "sign"} and term["series"] in series
                  and term["sign"] in (1, -1) and not isinstance(term["sign"], bool), f"{where}.terms[{t}]",
                  "expected {series, sign of 1 or -1} over a declared series")
            _need(series[term["series"]]["unit"] == item["unit"], f"{where}.terms[{t}]", "expected the same unit")
        _text(item["words"], f"{where}.words")
        derived[item["id"]] = item
    out["derived"] = derived

    norm = d["norm"]
    _need(isinstance(norm, dict) and norm.get("kind") in NORMS, "norm.kind", "unknown norm")
    if norm["kind"] == "same_season_trailing_mean":
        _need(out["calendar"]["seasonal"], "norm.kind", "the calendar has no season")
        _need(set(norm) == {"kind", "years"}, "norm", "expected kind and years")
        _int(norm["years"], "norm.years", high=30)
    elif norm["kind"] == "trailing_mean":
        _need(set(norm) == {"kind", "periods"}, "norm", "expected kind and periods")
        _int(norm["periods"], "norm.periods", high=600)
    else:
        _need(set(norm) == {"kind"}, "norm", "expected kind only")
    out["norm"] = dict(norm)
    features = _features(d["features"], set(series) | set(derived), norm)
    out["features"] = features

    _need(isinstance(d["display"], list), "display", "expected a list")
    for n, item in enumerate(d["display"]):
        _fields(item, DISPLAY, f"display[{n}]")
        _text(item["id"], f"display[{n}].id")
        _need(item["op"] in DISPLAY_OPERATORS and item["of"] in features and
              features[item["of"]]["op"] == "norm_gap_pct", f"display[{n}]",
              "gap_change_split is shown for a gap to the norm only")
        _int(item["k"], f"display[{n}].k", high=600)
    out["display"] = [dict(item) for item in d["display"]]

    followed = _fields(d["outcomes"], {"features", "series"}, "outcomes")
    out["outcomes"] = {"features": _ids(followed["features"], "outcomes.features", features),
                       "series": _ids(followed["series"], "outcomes.series", set(series) | set(derived))}
    _need(out["outcomes"]["features"] or out["outcomes"]["series"], "outcomes",
          "expected at least one feature or series to follow")

    _need(isinstance(d["breaks"], list), "breaks", "expected a list")
    breaks = []
    for n, item in enumerate(d["breaks"]):
        where = f"breaks[{n}]"
        _fields(item, BREAK, where)
        _need(item["kind"] in BREAK_KINDS, f"{where}.kind", "expected definition, coverage, base or regime")
        _need(isinstance(item["series"], list) and all(s in series for s in item["series"]), f"{where}.series",
              "expected declared series (an empty list means every series)")
        breaks.append({**item, "period": _day(item["period"], f"{where}.period")})
    out["breaks"] = breaks
    out["sha256"] = canonical_sha256(raw)
    return out


def calendar_of(definition: dict):
    """The calendar object the definition names (analogue_calendars)."""
    cal = definition["calendar"]
    if cal["kind"] == "weekly":
        return WeeklyCalendar(cal["weekday"])
    if cal["kind"] == "monthly":
        return MonthlyCalendar(seasonal=cal["seasonal"])
    if cal["kind"] == "quarterly":
        return QuarterlyCalendar(seasonal=cal["seasonal"])
    return AnnualCalendar()


# ---------- periods and availability ----------

def _add_months(first: date, months: int) -> date:
    index = first.year * 12 + first.month - 1 + months
    return date(index // 12, index % 12 + 1, 1)


def is_period(freq: str, day: date, weekday: int | None = None) -> bool:
    if freq == "weekly":
        return weekday is not None and day.weekday() == weekday
    if freq == "monthly":
        return day.day == 1
    if freq == "quarterly":
        return day.day == 1 and day.month in (1, 4, 7, 10)
    if freq == "annual":
        return day.day == 1 and day.month == 1
    return freq == "daily"


def period_of(freq: str, day: date) -> date:
    """The coarser period that contains `day` (monthly, quarterly or annual)."""
    if freq == "monthly":
        return date(day.year, day.month, 1)
    if freq == "quarterly":
        return date(day.year, 3 * ((day.month - 1) // 3) + 1, 1)
    if freq == "annual":
        return date(day.year, 1, 1)
    raise CoreRefused(f"no containing period for {freq} figures", 422)


def period_end(freq: str, period: date) -> date:
    """The last day a period covers (a weekly period is its ending day)."""
    if freq in ("daily", "weekly"):
        return period
    if freq == "monthly":
        return _add_months(period, 1) - timedelta(days=1)
    if freq == "quarterly":
        return _add_months(period, 3) - timedelta(days=1)
    if freq == "annual":
        return date(period.year, 12, 31)
    raise CoreRefused(f"unknown frequency: {freq}", 422)


def available_at(rule: dict, freq: str, period: date) -> date:
    """The first day a figure for `period` could have been known, under the series' declared rule.

    - lag_days: the period's last day plus N days (a declared assumption, e.g. EIA's Wednesday after a Friday week);
    - day_of_month_after: day D of the month `months` after the period's last month (e.g. CBS on the 15th);
    - annual_publication: a fixed month and day of the year after (e.g. a yearbook printed each January).
    A scheduled day is a plan, never an observed publication.
    """
    end = period_end(freq, period)
    if rule["kind"] == "lag_days":
        return end + timedelta(days=rule["days"])
    if rule["kind"] == "day_of_month_after":
        return _add_months(date(end.year, end.month, 1), rule["months"]).replace(day=rule["day"])
    if rule["kind"] == "annual_publication":
        return date(end.year + 1, rule["month"], rule["day"])
    raise CoreRefused(f"unknown availability rule: {rule['kind']}", 422)


# ---------- observations at the state's frequency (down only) ----------

LABELS = {"monthly": MonthlyCalendar(seasonal=False).label, "quarterly": QuarterlyCalendar(seasonal=False).label,
          "annual": AnnualCalendar().label}


def aggregate(values: dict, source: str, target: str, how: str, minimum: int) -> tuple[dict, dict]:
    """A finer series as a coarser one: ({period: Fraction | None}, {period: reason}).

    `how` is mean, last (the last held value in the period) or sum. A period with fewer than `minimum` held values has
    no value, with the reason; nothing is filled in. Only the pairs in AGGREGATIONS exist: weekly to monthly is
    refused."""
    if (source, target) not in AGGREGATIONS:
        raise CoreRefused(f"no declared rule turns {source} figures into {target} ones", 422)
    if how not in AGGREGATE_HOW:
        raise CoreRefused(f"unknown aggregation: {how}", 422)
    grouped: dict[date, list] = {}
    for day in sorted(values):
        grouped.setdefault(period_of(target, day), []).append(values[day])
    out, problems = {}, {}
    for period, items in grouped.items():
        held = [Fraction(value) for value in items if value is not None]
        if len(held) < minimum:
            out[period] = None
            problems[period] = (f"only {len(held)} {source} values are held for {LABELS[target](period)}, fewer than "
                                f"the {minimum} the definition requires")
        elif how == "mean":
            out[period] = sum(held) / len(held)
        elif how == "sum":
            out[period] = sum(held)
        else:
            out[period] = held[-1]
    return out, problems


def _exact(sid: str, day, value) -> Fraction | None:
    """An observation as an exact value. A float is refused: its binary value is not the figure that was printed."""
    if isinstance(day, datetime) or not isinstance(day, date):
        raise CoreRefused(f"series {sid}: {day!r} is not a date", 422)
    if value is None:
        return None
    if isinstance(value, (bool, float)) or not isinstance(value, (int, str, Fraction, Decimal)):
        raise CoreRefused(f"series {sid} at {day.isoformat()}: expected text, a whole number or a Fraction, not "
                          f"{type(value).__name__}", 422)
    try:
        return Fraction(value)
    except (ValueError, ZeroDivisionError, OverflowError):
        raise CoreRefused(f"series {sid} at {day.isoformat()}: the value is not a number", 422) from None


def prepare(definition: dict, raw_observations: dict) -> tuple[dict, dict]:
    """({series id: {period: Fraction | None}} at the state's frequency, {series id: {period: reason}}). A series at
    the state's frequency must hold that calendar's periods only; a finer one is aggregated down by its declared rule.
    A declared series the observations lack is empty; an observation of an undeclared series is never read."""
    kind, weekday = definition["calendar"]["kind"], definition["calendar"]["weekday"]
    values, problems = {}, {}
    for sid, spec in definition["series"].items():
        held = raw_observations.get(sid, {})
        if not isinstance(held, dict):
            raise CoreRefused(f"series {sid}: expected {{day: value}}", 422)
        exact = {day: _exact(sid, day, value) for day, value in held.items()}
        freq = spec["frequency"]
        for day in exact:
            if not is_period(freq, day, weekday if freq == kind else None):
                raise CoreRefused(f"series {sid}: {day.isoformat()} is not a {freq} period", 422)
        if freq == kind:
            values[sid], problems[sid] = exact, {}
        else:
            agg = spec["aggregate"]
            values[sid], problems[sid] = aggregate(exact, freq, kind, agg["how"], agg["minimum"])
    return values, problems
