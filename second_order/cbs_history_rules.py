"""The CBS long-history rules file (cbs-history-rules-0.1) and its strict reader.

The file declares, per series, what the acquisition may accept: the API's names, the definitions in force, the
months whose printed changes may be null, the windows where CBS's count may state one more month than it served,
and the base timeline (each base identity with its first month only and its scale). Every level has exact keys.
A refusal names the field's path and never a value taken from the file. Nothing here fetches anything."""
import hashlib
import json
import re
from fractions import Fraction
from pathlib import Path

RULES_VERSION = "cbs-history-rules-0.1"
RULES_FILE = Path(__file__).resolve().parent.parent / "content" / "israel-history" / "cbs-history-rules.json"

_MONTH = re.compile(r"^[0-9]{4}-(0[1-9]|1[0-2])$")
_SCALE = re.compile(r"^[1-9][0-9]*(/[1-9][0-9]*)?$")
_CODE = re.compile(r"^[1-9][0-9]{0,8}$")
_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_FIELDS = ("percent", "percent_year")
_SERIES_KEYS = {"code", "names", "name_he", "catalogue_first", "first_served", "definitions", "null_changes",
                "count_excess", "bases"}


class RulesRefused(ValueError):
    """The rules file is refused. The text names a field path and a rule, never a value from the file."""


def _refuse(path: str, rule: str):
    raise RulesRefused(f"{path}: {rule}")


def _no_duplicates(pairs):
    seen = {}
    for key, value in pairs:
        if key in seen:
            raise RulesRefused("rules file: a key is given twice")
        seen[key] = value
    return seen


def _keys(obj, path: str, keys: set):
    if not isinstance(obj, dict):
        _refuse(path, "not an object")
    if set(obj) != keys:
        missing = keys - set(obj)
        _refuse(path, "a key is missing" if missing else "a key is not allowed")


def _text(value, path: str):
    if not isinstance(value, str) or not value.strip():
        _refuse(path, "not a non-empty text")


def _month(value, path: str):
    if not isinstance(value, str) or not _MONTH.match(value):
        _refuse(path, "not a month YYYY-MM")


def _list(value, path: str) -> list:
    if not isinstance(value, list):
        _refuse(path, "not a list")
    return value


def _range(entry: dict, path: str):
    _month(entry["from"], f"{path}.from")
    if entry["to"] is not None:
        _month(entry["to"], f"{path}.to")
        if entry["from"] > entry["to"]:
            _refuse(path, "first is after last")


def _check_names(series: dict, path: str):
    names = _list(series["names"], f"{path}.names")
    # An empty list is allowed: no API name is verified yet, so a parser accepts no answer for the series.
    for i, name in enumerate(names):
        _text(name, f"{path}.names[{i}]")
    if len(set(names)) != len(names):
        _refuse(f"{path}.names", "a name is given twice")


def _check_definitions(series: dict, path: str):
    entries = _list(series["definitions"], f"{path}.definitions")
    if not entries:
        _refuse(f"{path}.definitions", "empty")
    ids = set()
    for i, entry in enumerate(entries):
        here = f"{path}.definitions[{i}]"
        _keys(entry, here, {"id", "from", "to", "text", "source"})
        if not isinstance(entry["id"], str) or not _ID.match(entry["id"]):
            _refuse(f"{here}.id", "not a short stable id")
        if entry["id"] in ids:
            _refuse(f"{here}.id", "given twice")
        ids.add(entry["id"])
        _text(entry["text"], f"{here}.text")
        _text(entry["source"], f"{here}.source")
        if entry["from"] is None:
            _refuse(f"{here}.from", "not a month YYYY-MM")
        _range(entry, here)
    if entries[0]["from"] != series["catalogue_first"]:
        _refuse(f"{path}.definitions[0].from", "does not start at the catalogue's first month")
    for i in range(1, len(entries)):
        before = entries[i - 1]["to"]
        if before is None or _next_month(before) != entries[i]["from"]:
            _refuse(f"{path}.definitions[{i}].from", "overlaps or leaves a gap after the previous definition")
    if entries[-1]["to"] is not None:
        _refuse(f"{path}.definitions[{len(entries) - 1}].to", "the last definition must stay open")


def _check_null_changes(series: dict, path: str):
    nulls = series["null_changes"]
    _keys(nulls, f"{path}.null_changes", set(_FIELDS))
    for field in _FIELDS:
        entries = _list(nulls[field], f"{path}.null_changes.{field}")
        for i, entry in enumerate(entries):
            here = f"{path}.null_changes.{field}[{i}]"
            _keys(entry, here, {"from", "to", "source"})
            if entry["to"] is None:
                _refuse(f"{here}.to", "not a month YYYY-MM")
            _range(entry, here)
            _text(entry["source"], f"{here}.source")


def _check_count_excess(series: dict, path: str):
    entries = _list(series["count_excess"], f"{path}.count_excess")
    seen = set()
    for i, entry in enumerate(entries):
        here = f"{path}.count_excess[{i}]"
        _keys(entry, here, {"decade", "most", "evidence"})
        decade = entry["decade"]
        if type(decade) is not int or decade < 1900 or decade % 10 or decade in seen:
            _refuse(f"{here}.decade", "not a distinct decade")
        seen.add(decade)
        if type(entry["most"]) is not int or entry["most"] < 1:
            _refuse(f"{here}.most", "not a positive whole number")
        _text(entry["evidence"], f"{here}.evidence")


def _check_bases(series: dict, path: str):
    bases = _list(series["bases"], f"{path}.bases")
    if not bases:
        _refuse(f"{path}.bases", "empty")
    ids = set()
    for i, base in enumerate(bases):
        here = f"{path}.bases[{i}]"
        _keys(base, here, {"id", "label", "first", "scale", "source"})
        if not isinstance(base["id"], str) or not _ID.match(base["id"]):
            _refuse(f"{here}.id", "not a short stable id")
        if base["id"] in ids:
            _refuse(f"{here}.id", "given twice")
        ids.add(base["id"])
        _text(base["label"], f"{here}.label")
        _month(base["first"], f"{here}.first")
        if not isinstance(base["scale"], str) or not _SCALE.match(base["scale"]):
            _refuse(f"{here}.scale", "not a positive fraction such as 1 or 1/100")
        _text(base["source"], f"{here}.source")
        if i and base["first"] <= bases[i - 1]["first"]:
            _refuse(f"{here}.first", "not after the previous identity's first month (overlap)")
    if bases[0]["first"] != series["catalogue_first"]:
        _refuse(f"{path}.bases[0].first", "does not start at the catalogue's first month (gap)")


def _check_series(code: str, series: dict):
    path = f"series.{code}"
    _keys(series, path, _SERIES_KEYS)
    if series["code"] != int(code) or type(series["code"]) is not int:
        _refuse(f"{path}.code", "does not match the series key")
    _text(series["name_he"], f"{path}.name_he")
    _month(series["catalogue_first"], f"{path}.catalogue_first")
    _month(series["first_served"], f"{path}.first_served")
    if series["first_served"] < series["catalogue_first"]:
        _refuse(f"{path}.first_served", "before the catalogue's first month")
    _check_names(series, path)
    _check_definitions(series, path)
    _check_null_changes(series, path)
    _check_count_excess(series, path)
    _check_bases(series, path)


def _check(data) -> None:
    _keys(data, "rules file", {"rules_version", "series"})
    if data["rules_version"] != RULES_VERSION:
        _refuse("rules_version", "not the version this reader knows")
    if not isinstance(data["series"], dict) or not data["series"]:
        _refuse("series", "not a non-empty object")
    for code, series in data["series"].items():
        if not _CODE.match(code):
            _refuse("series", "a key is not a series code")
        _check_series(code, series)


def load_rules(path: Path = RULES_FILE) -> dict:
    """The checked rules file as a dict, with `"sha256"` (of the file's bytes) added."""
    raw = Path(path).read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_no_duplicates)
    except RulesRefused:
        raise
    except ValueError:
        raise RulesRefused("rules file: not UTF-8 JSON") from None
    _check(data)
    data["sha256"] = hashlib.sha256(raw).hexdigest()
    return data


def _next_month(month: str) -> str:
    year, number = int(month[:4]), int(month[5:])
    return f"{year + number // 12:04d}-{number % 12 + 1:02d}"


def _period(period: str) -> str:
    if not isinstance(period, str) or not _MONTH.match(period):
        raise ValueError("period is not a month YYYY-MM")
    return period


def series_rules(rules: dict, code: int) -> dict:
    series = rules["series"].get(str(code))
    if series is None:
        raise RulesRefused("series: not in the rules file")
    return series


def base_identity(rules: dict, code: int, period: str, label: str) -> dict | None:
    """The identity `{"id", "label", "scale"}` in force for `period` with this label as served, or None when the
    label is known but the month lies outside its months (or before the timeline)."""
    _period(period)
    bases = series_rules(rules, code)["bases"]
    for i, base in enumerate(bases):
        last = bases[i + 1]["first"] if i + 1 < len(bases) else None
        if base["label"] == label and base["first"] <= period and (last is None or period < last):
            return {"id": base["id"], "label": base["label"], "scale": Fraction(base["scale"])}
    return None


def _labels(rules: dict, code: int) -> list[str]:
    """The distinct labels, oldest first, in order of first appearance."""
    labels = []
    for base in series_rules(rules, code)["bases"]:
        if base["label"] not in labels:
            labels.append(base["label"])
    return labels


def known_label(rules: dict, code: int, label: str) -> bool:
    return label in _labels(rules, code)


def older_labels(rules: dict, code: int, label: str) -> list[str]:
    """The distinct labels older than `label`, newest first (empty for the oldest or an unknown label)."""
    labels = _labels(rules, code)
    if label not in labels:
        return []
    return labels[:labels.index(label)][::-1]


def accepted_names(rules: dict, code: int) -> list[str]:
    return list(series_rules(rules, code)["names"])


def null_allowed(rules: dict, code: int, period: str, field: str) -> bool:
    """Whether a null `percent` or `percent_year` is declared for this month."""
    if field not in _FIELDS:
        raise ValueError("field is not percent or percent_year")
    _period(period)
    return any(e["from"] <= period <= e["to"] for e in series_rules(rules, code)["null_changes"][field])


def count_excess(rules: dict, code: int, decade: int) -> int:
    """How many months CBS's count may state beyond those served in this decade's window (0 when none)."""
    for entry in series_rules(rules, code)["count_excess"]:
        if entry["decade"] == decade:
            return entry["most"]
    return 0


def decades(rules: dict, code: int, through: str) -> list[int]:
    """The decades from the series' first served month's decade to the decade of `through`."""
    first = int(series_rules(rules, code)["first_served"][:4]) // 10 * 10
    last = int(_period(through)[:4]) // 10 * 10
    return list(range(first, last + 1, 10))


def definition(rules: dict, code: int, period: str) -> dict:
    """The definition entry in force for the month."""
    _period(period)
    for entry in series_rules(rules, code)["definitions"]:
        if entry["from"] <= period and (entry["to"] is None or period <= entry["to"]):
            return entry
    raise RulesRefused("definitions: none in force for the month")
