"""The Israel history content files and their strict readers: CPI weights sets (cpi-weights-0.1), verified past
CBS releases (cbs-cpi-releases-0.1) and dated regimes (israel-regimes-0.1).

Every level has exact keys. A refusal names the field's path and never a value taken from a file. Numbers stay
text. Nothing here fetches anything; the files hold only what the research notes state, each with its source."""
import copy
import datetime
import hashlib
import json
import re
from pathlib import Path

CONTENT_DIR = Path(__file__).resolve().parent.parent / "content" / "israel-history"
WEIGHTS_FILE = CONTENT_DIR / "cpi-weights.json"
RELEASES_FILE = CONTENT_DIR / "cbs-cpi-releases.json"
REGIMES_FILE = CONTENT_DIR / "regimes.json"
WEIGHTS_VERSION = "cpi-weights-0.1"
RELEASES_VERSION = "cbs-cpi-releases-0.1"
REGIMES_VERSION = "israel-regimes-0.1"

_MONTH = re.compile(r"^[0-9]{4}-(0[1-9]|1[0-2])$")
_DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_TIME = re.compile(r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
_CODE = re.compile(r"^[1-9][0-9]{0,8}$")
_NUMBER = re.compile(r"^[0-9]+(\.[0-9]+)?$")
_SIGNED = re.compile(r"^-?[0-9]+(\.[0-9]+)?$")
_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_EVIDENCE = ("release header", "price statistics monthly")
_PRINTED_FIELDS = ("value", "base", "percent", "percent_year")
_ENTRY_KINDS = ("measurement_break", "data_scale", "weights_set", "definition_change", "imputation")
_BREAK_KINDS = ("measurement_break", "data_scale")


class ContentRefused(ValueError):
    """A content file is refused. The text names a field path and a rule, never a value from the file."""


def _refuse(path: str, rule: str):
    raise ContentRefused(f"{path}: {rule}")


def _no_duplicates(pairs):
    seen = {}
    for key, value in pairs:
        if key in seen:
            raise ContentRefused("content file: a key is given twice")
        seen[key] = value
    return seen


def _keys(obj, path: str, keys):
    if not isinstance(obj, dict):
        _refuse(path, "not an object")
    keys = set(keys)
    if set(obj) != keys:
        _refuse(path, "a key is missing" if keys - set(obj) else "a key is not allowed")


def _text(value, path: str):
    if not isinstance(value, str) or not value.strip():
        _refuse(path, "not a non-empty text")


def _month(value, path: str):
    if not isinstance(value, str) or not _MONTH.match(value):
        _refuse(path, "not a month YYYY-MM")


def _id(value, path: str):
    if not isinstance(value, str) or not _ID.match(value):
        _refuse(path, "not a short stable id")


def _list(value, path: str) -> list:
    if not isinstance(value, list):
        _refuse(path, "not a list")
    return value


def _date(value, path: str) -> datetime.date:
    if not isinstance(value, str) or not _DATE.match(value):
        _refuse(path, "not a date YYYY-MM-DD")
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        _refuse(path, "not a date YYYY-MM-DD")


def _next_month(month: str) -> str:
    year, number = int(month[:4]), int(month[5:])
    return f"{year + number // 12:04d}-{number % 12 + 1:02d}"


def _period(period) -> str:
    if not isinstance(period, str) or not _MONTH.match(period):
        raise ValueError("period is not a month YYYY-MM")
    return period


def _load(path, name: str, check) -> dict:
    raw = Path(path).read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_no_duplicates)
    except ContentRefused:
        raise
    except ValueError:
        raise ContentRefused(f"{name} file: not UTF-8 JSON") from None
    check(data)
    data["sha256"] = hashlib.sha256(raw).hexdigest()
    return data


def _top(data, name: str, version: str, key: str):
    _keys(data, f"{name} file", {"version", key})
    if data["version"] != version:
        _refuse("version", "not the version this reader knows")


# ---------------------------------------------------------------- weights

def _check_weights(data):
    _top(data, "weights", WEIGHTS_VERSION, "sets")
    sets = _list(data["sets"], "sets")
    if not sets:
        _refuse("sets", "empty")
    for i, entry in enumerate(sets):
        here = f"sets[{i}]"
        _keys(entry, here, {"effective", "price_reference", "codes", "source"})
        _month(entry["effective"], f"{here}.effective")
        if i and entry["effective"] <= sets[i - 1]["effective"]:
            _refuse(f"{here}.effective", "not after the previous set's month")
        if entry["price_reference"] is not None:
            _text(entry["price_reference"], f"{here}.price_reference")
        _text(entry["source"], f"{here}.source")
        codes = entry["codes"]
        if not isinstance(codes, dict) or not codes:
            _refuse(f"{here}.codes", "not a non-empty object")
        for code, weight in codes.items():
            if not _CODE.match(code):
                _refuse(f"{here}.codes", "a key is not a series code")
            if not isinstance(weight, str) or not _NUMBER.match(weight):
                _refuse(f"{here}.codes.{code}", "not a weight kept as text, such as 26.46")


def load_weights(path: Path = WEIGHTS_FILE) -> dict:
    """The checked weights file as a dict, with `"sha256"` (of the file's bytes) added."""
    return _load(path, "weights", _check_weights)


def weights_set(weights: dict, period: str) -> dict | None:
    """The weights set in force for the month (the newest set effective on or before it), or None when the
    month precedes the first recorded set. A set lacks the codes the notes do not quote for it."""
    _period(period)
    found = None
    for entry in weights["sets"]:
        if entry["effective"] <= period:
            found = entry
    return copy.deepcopy(found)


# ---------------------------------------------------------------- releases

def _check_printed(printed, path: str):
    if not isinstance(printed, dict):
        _refuse(path, "not an object")
    for code, fields in printed.items():
        if not _CODE.match(code):
            _refuse(path, "a key is not a series code")
        here = f"{path}.{code}"
        if not isinstance(fields, dict) or not fields:
            _refuse(here, "not a non-empty object")
        if not set(fields) <= set(_PRINTED_FIELDS):
            _refuse(here, "a key is not allowed")
        for name, value in fields.items():
            if name == "base":
                _text(value, f"{here}.base")
            elif not isinstance(value, str) or not _SIGNED.match(value):
                _refuse(f"{here}.{name}", "not a number kept as text")


def _month_end(period: str) -> datetime.date:
    year, number = int(period[:4]), int(period[5:])
    return datetime.date(year + number // 12, number % 12 + 1, 1) - datetime.timedelta(days=1)


def _check_release(period: str, row):
    here = f"releases.{period}"
    _keys(row, here, {"number", "printed_date", "printed_time", "url", "read_on", "evidence", "printed"})
    if row["number"] is not None:
        _text(row["number"], f"{here}.number")
    read_on = _date(row["read_on"], f"{here}.read_on")
    monthly = row["evidence"] == "price statistics monthly"
    if row["evidence"] not in _EVIDENCE:
        _refuse(f"{here}.evidence", "not one of the two fixed kinds")
    if row["printed_date"] is None:
        if not monthly:
            _refuse(f"{here}.printed_date", "a release header needs the date it quotes")
        if row["printed_time"] is not None:
            _refuse(f"{here}.printed_time", "a time needs a date")
    else:
        printed = _date(row["printed_date"], f"{here}.printed_date")
        if printed <= _month_end(period):
            _refuse(f"{here}.printed_date", "not after the index month's last day")
        if printed > read_on:
            _refuse(f"{here}.printed_date", "after the day it was read: a schedule is not a release")
    if row["printed_time"] is not None and (not isinstance(row["printed_time"], str)
                                            or not _TIME.match(row["printed_time"])):
        _refuse(f"{here}.printed_time", "not an Israel local time HH:MM")
    url = row["url"]
    if not isinstance(url, str) or not url.startswith("https://") or re.search(r"\s", url):
        _refuse(f"{here}.url", "not an https URL")
    _check_printed(row["printed"], f"{here}.printed")
    if monthly and not row["printed"]:
        _refuse(f"{here}.printed", "a monthly issue row needs the figures it printed")


def _check_releases(data):
    _top(data, "releases", RELEASES_VERSION, "releases")
    rows = data["releases"]
    if not isinstance(rows, dict) or not rows:
        _refuse("releases", "not a non-empty object")
    for period, row in rows.items():
        if not _MONTH.match(period):
            _refuse("releases", "a key is not a month YYYY-MM")
        _check_release(period, row)


def load_releases(path: Path = RELEASES_FILE) -> dict:
    """`{"releases": {"YYYY-MM": row}, "sha256": ...}` plus the file's version; each row keeps `printed`."""
    data = _load(path, "releases", _check_releases)
    return {"version": data["version"], "releases": data["releases"], "sha256": data["sha256"]}


# ---------------------------------------------------------------- regimes

def _words_id(obj, path: str):
    _keys(obj, path, {"id", "words"})
    _id(obj["id"], f"{path}.id")
    _text(obj["words"], f"{path}.words")


def _check_regimes_list(regimes):
    regimes = _list(regimes, "regimes")
    if not regimes:
        _refuse("regimes", "empty")
    ids = set()
    for i, entry in enumerate(regimes):
        here = f"regimes[{i}]"
        _keys(entry, here, {"id", "from", "to", "words", "source"})
        _id(entry["id"], f"{here}.id")
        if entry["id"] in ids:
            _refuse(f"{here}.id", "given twice")
        ids.add(entry["id"])
        _text(entry["words"], f"{here}.words")
        _text(entry["source"], f"{here}.source")
        for end in ("from", "to"):
            if entry[end] is not None:
                _month(entry[end], f"{here}.{end}")
        if i == 0 and entry["from"] is not None:
            _refuse(f"{here}.from", "the first regime must be open at its start")
        if i == len(regimes) - 1 and entry["to"] is not None:
            _refuse(f"{here}.to", "the last regime must stay open")
        if i and (regimes[i - 1]["to"] is None or entry["from"] is None
                  or _next_month(regimes[i - 1]["to"]) != entry["from"]):
            _refuse(f"{here}.from", "overlaps or leaves a gap after the previous regime")
        if entry["from"] is not None and entry["to"] is not None and entry["from"] > entry["to"]:
            _refuse(here, "first is after last")


def _check_entries(entries):
    entries = _list(entries, "entries")
    ids, breaks = set(), []
    for i, entry in enumerate(entries):
        here = f"entries[{i}]"
        if not isinstance(entry, dict):
            _refuse(here, "not an object")
        if entry.get("kind") not in _ENTRY_KINDS:
            _refuse(f"{here}.kind", "not a known kind")
        base = {"id", "kind", "from", "to", "words", "source"}
        extra = {"era_before", "era_after"} if entry["kind"] == "measurement_break" else set()
        if set(entry) - base - extra:
            _refuse(here, "a key is not allowed")
        if base - set(entry):
            _refuse(here, "a key is missing")
        for key in sorted(extra):
            if key not in entry:
                _refuse(f"{here}.{key}", "a key is missing")
            _words_id(entry[key], f"{here}.{key}")
        _id(entry["id"], f"{here}.id")
        if entry["id"] in ids:
            _refuse(f"{here}.id", "given twice")
        ids.add(entry["id"])
        _month(entry["from"], f"{here}.from")
        if entry["to"] is not None:
            _month(entry["to"], f"{here}.to")
            if entry["from"] > entry["to"]:
                _refuse(here, "first is after last")
        _text(entry["words"], f"{here}.words")
        _text(entry["source"], f"{here}.source")
        if extra:
            breaks.append((entry["from"], i))
    if not breaks:
        _refuse("entries", "no measurement break")
    breaks.sort()
    for (first, _), (second, j) in zip(breaks, breaks[1:]):
        if first == second:
            _refuse(f"entries[{j}].from", "a measurement break is given twice")
    for (_, a), (_, b) in zip(breaks, breaks[1:]):
        if entries[a]["era_after"] != entries[b]["era_before"]:
            _refuse(f"entries[{b}].era_before", "does not match the era the previous break opens")


def _check_regimes(data):
    _top_keys = {"version", "regimes", "entries"}
    _keys(data, "regimes file", _top_keys)
    if data["version"] != REGIMES_VERSION:
        _refuse("version", "not the version this reader knows")
    _check_regimes_list(data["regimes"])
    _check_entries(data["entries"])


def load_regimes(path: Path = REGIMES_FILE) -> dict:
    """The checked regimes file as a dict, with `"sha256"` (of the file's bytes) added."""
    return _load(path, "regimes", _check_regimes)


def _in_regime(entry: dict, period: str) -> bool:
    return (entry["from"] is None or entry["from"] <= period) and (entry["to"] is None or period <= entry["to"])


def regime_of(regimes: dict, period: str) -> dict:
    """`{"regime": {"id", "words"}, "measurement_era": {"id", "words"}}` for the month. The measurement era
    changes at each `measurement_break` entry: the months before the first break are one era, and each break's
    month starts the next."""
    _period(period)
    regime = next(e for e in regimes["regimes"] if _in_regime(e, period))
    ordered = sorted((e for e in regimes["entries"] if e["kind"] == "measurement_break"), key=lambda e: e["from"])
    era = ordered[0]["era_before"]
    for entry in ordered:
        if entry["from"] <= period:
            era = entry["era_after"]
    return {"regime": {"id": regime["id"], "words": regime["words"]},
            "measurement_era": {"id": era["id"], "words": era["words"]}}


def breaks(regimes: dict) -> list[dict]:
    """The entries of kind `measurement_break` and `data_scale`, in the file's order."""
    return [copy.deepcopy(e) for e in regimes["entries"] if e["kind"] in _BREAK_KINDS]


def release_moment(row: dict) -> tuple[str, str] | None:
    """`(printed_date, printed_time)` for a "release header" row with both quoted; None for any other row
    (a monthly issue attests the printing, not the release moment). Published dates come only from here."""
    if row["evidence"] == "release header" and row["printed_date"] and row["printed_time"]:
        return row["printed_date"], row["printed_time"]
    return None
