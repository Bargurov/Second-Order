"""The Data Hub's catalog (data-hub-catalog-0.1) and calendars (data-hub-calendars-0.1), read strictly.

content/data-hub/catalog.json names every family and series the Hub covers, where each is used and which manual
commands refresh it. content/data-hub/calendars.json names the closure calendars; their dates come from the pinned
pandas_market_calendars library, not from a list kept here. A refusal names the place, never a value. Nothing here
fetches. This module names no series: the catalog is the only place the Hub does.
"""
import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

from . import desk_freshness

CATALOG_VERSION = "data-hub-catalog-0.1"
CALENDARS_VERSION = "data-hub-calendars-0.1"
ROOT = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT / "content" / "data-hub"
CATALOG_FILE = "catalog.json"
CALENDARS_FILE = "calendars.json"
MAX_FILE_BYTES = 400_000
READERS = ("eia-prices", "eia-weekly", "h15-package", "store-snapshots", "cbs-cpi")
USE_CLASSES = ("context", "showcase", "research", "neither")
TOP_FIELDS = {"version", "families"}
FAMILY_FIELDS = {"id", "title", "prefix", "reader", "terms_ref", "use_classes", "refresh", "series"}
FAMILY_OPTIONAL = {"freshness", "restriction"}
USE_FIELDS = {"class", "basis"}
REFRESH_FIELDS = {"command", "requests", "writes", "then_changes", "key", "cost"}
RULE_FIELDS = {"check_after_days", "data_within_days", "expected"}
SERIES_FIELDS = {"hub_id", "source_id", "label", "unit", "frequency", "about", "calendars", "used_by", "plumbing"}
SERIES_OPTIONAL = {"observable_id"}
ABOUT_FIELDS = {"file", "key"}
CALENDARS_TOP = {"version", "library", "library_version", "calendars"}
CALENDAR_FIELDS = {"id", "label", "library_calendar", "via", "source"}
SOURCE_FIELDS = {"title", "url", "read_on"}
VIA = (None, "market_calendar")
NO_SESSION = "no session"
_LIBRARY: dict = {}


class CatalogRefused(ValueError):
    """A catalog or calendars file the Hub refuses to read. The message names the place, never a value."""


def _check(ok: bool, where: str, rule: str) -> None:
    if not ok:
        raise CatalogRefused(f"{where}: {rule}")


def _fields(value: object, required: set, where: str, optional: frozenset | set = frozenset()) -> dict:
    _check(isinstance(value, dict), where, "expected an object")
    _check(required <= set(value) <= required | set(optional), where, "expected exactly the listed fields")
    return value


def _text(value: object, where: str) -> str:
    _check(isinstance(value, str) and 0 < len(value) <= 2000, where, "expected non-empty text of limited length")
    return value


def _list(value: object, where: str) -> list:
    _check(isinstance(value, list), where, "expected a list")
    return value


def _texts(value: object, where: str) -> list:
    items = _list(value, where)
    for index, item in enumerate(items):
        _text(item, f"{where}[{index}]")
    return items


def _read(folder: Path, name: str) -> tuple[dict, str]:
    path = Path(folder) / name
    try:
        raw = path.read_bytes()
    except OSError:
        raise CatalogRefused(f"{name}: the file cannot be read") from None
    _check(len(raw) <= MAX_FILE_BYTES, name, "the file is too large")
    try:
        doc = json.loads(raw.decode("utf-8"))
    except ValueError:
        raise CatalogRefused(f"{name}: the file is not valid JSON") from None
    return doc, hashlib.sha256(raw).hexdigest()


def load_calendars(folder: Path = CONTENT_DIR) -> dict:
    doc, digest = _read(folder, CALENDARS_FILE)
    _fields(doc, CALENDARS_TOP, "calendars file")
    _check(doc["version"] == CALENDARS_VERSION, "version", "not the supported version")
    _text(doc["library"], "library")
    _text(doc["library_version"], "library_version")
    calendars = {}
    for index, entry in enumerate(_list(doc["calendars"], "calendars")):
        where = f"calendars[{index}]"
        _fields(entry, CALENDAR_FIELDS, where)
        _check(isinstance(entry["id"], str) and entry["id"] not in calendars, f"{where}.id", "expected a new text id")
        _text(entry["label"], f"{where}.label")
        _text(entry["library_calendar"], f"{where}.library_calendar")
        _check(entry["via"] in VIA, f"{where}.via", "expected a known route")
        source = _fields(entry["source"], SOURCE_FIELDS, f"{where}.source")
        _text(source["title"], f"{where}.source.title")
        _check(isinstance(source["url"], str) and source["url"].startswith("https://"), f"{where}.source.url",
               "expected an https address")
        try:
            date.fromisoformat(source["read_on"])
        except (TypeError, ValueError):
            raise CatalogRefused(f"{where}.source.read_on: expected a date as YYYY-MM-DD") from None
        calendars[entry["id"]] = {key: entry[key] for key in CALENDAR_FIELDS - {"id"}}
    return {"version": doc["version"], "sha256": digest, "library": doc["library"],
            "library_version": doc["library_version"], "calendars": calendars}


def _freshness(value: object, where: str, desk_ids: tuple) -> None:
    _check(isinstance(value, dict), where, "expected an object")
    if set(value) == {"desk_family"}:
        _check(value["desk_family"] in desk_ids, f"{where}.desk_family", "not a Desk family")
        return
    _fields(value, RULE_FIELDS, where)
    for key in ("check_after_days", "data_within_days"):
        _check(type(value[key]) is int and value[key] > 0, f"{where}.{key}", "expected a positive whole number")
    _check(value["expected"] is None, f"{where}.expected", "expected none")


def _family(family: object, index: int, calendars: dict, seen: set, desk_ids: tuple) -> list:
    where = f"families[{index}]"
    _fields(family, FAMILY_FIELDS, where, FAMILY_OPTIONAL)
    for key in ("id", "title", "prefix", "terms_ref"):
        _text(family[key], f"{where}.{key}")
    _check(family["reader"] in READERS, f"{where}.reader", "expected a known reader")
    uses = _list(family["use_classes"], f"{where}.use_classes")
    _check(bool(uses), f"{where}.use_classes", "expected at least one use class")
    classes = []
    for position, use in enumerate(uses):
        place = f"{where}.use_classes[{position}]"
        _fields(use, USE_FIELDS, place)
        _check(use["class"] in USE_CLASSES and use["class"] not in classes, f"{place}.class", "expected a new known class")
        classes.append(use["class"])
        _text(use["basis"], f"{place}.basis")
    if "freshness" in family:
        _freshness(family["freshness"], f"{where}.freshness", desk_ids)
    refresh = _list(family["refresh"], f"{where}.refresh")
    for position, entry in enumerate(refresh):
        place = f"{where}.refresh[{position}]"
        _fields(entry, REFRESH_FIELDS, place)
        for key in REFRESH_FIELDS:
            _text(entry[key], f"{place}.{key}")
    if family["reader"] == "store-snapshots":
        _text(family.get("restriction"), f"{where}.restriction")
        _check(not refresh, f"{where}.refresh", "a restricted family offers no command")
    else:
        _check("restriction" not in family, f"{where}.restriction", "only a restricted family carries one")
    series_list = _list(family["series"], f"{where}.series")
    _check(bool(series_list), f"{where}.series", "expected at least one series")
    out = []
    for position, series in enumerate(series_list):
        place = f"{where}.series[{position}]"
        _fields(series, SERIES_FIELDS, place, SERIES_OPTIONAL)
        for key in ("source_id", "label", "unit", "frequency"):
            _text(series[key], f"{place}.{key}")
        if "observable_id" in series:
            _text(series["observable_id"], f"{place}.observable_id")
        _check(series["hub_id"] == f"{family['prefix']}:{series['source_id']}" and series["hub_id"] not in seen,
               f"{place}.hub_id", "expected the family prefix and source id, once")
        seen.add(series["hub_id"])
        about = _fields(series["about"], ABOUT_FIELDS, f"{place}.about")
        _text(about["file"], f"{place}.about.file")
        _text(about["key"], f"{place}.about.key")
        for slot, name in enumerate(_texts(series["calendars"], f"{place}.calendars")):
            _check(name in calendars, f"{place}.calendars[{slot}]", "not a calendar in calendars.json")
        _texts(series["used_by"], f"{place}.used_by")
        _texts(series["plumbing"], f"{place}.plumbing")
        out.append(dict(series, family=family["id"]))
    return out


def load_catalog(folder: Path = CONTENT_DIR) -> dict:
    doc, digest = _read(folder, CATALOG_FILE)
    _fields(doc, TOP_FIELDS, "catalog file")
    _check(doc["version"] == CATALOG_VERSION, "version", "not the supported version")
    calendars = load_calendars(folder)["calendars"]
    rules = desk_freshness.load_rules()
    desk_ids = tuple(item["id"] for item in rules["families"])
    families, series, seen, ids = [], {}, set(), set()
    for index, family in enumerate(_list(doc["families"], "families")):
        for item in _family(family, index, calendars, seen, desk_ids):
            series[item["hub_id"]] = item
        _check(family["id"] not in ids, f"families[{index}].id", "expected a new id")
        ids.add(family["id"])
        families.append(family)
    return {"version": doc["version"], "sha256": digest, "families": families, "series": series}


def _library(name: str):
    if name not in _LIBRARY:
        import pandas_market_calendars  # Needed only when a closure is asked for.
        _LIBRARY[name] = pandas_market_calendars.get_calendar(name)
    return _LIBRARY[name]


def _rule_name(calendar, day: date) -> str | None:
    """The name of the library's full-day holiday rule that falls on the day, if any."""
    import pandas as pd
    stamp = pd.Timestamp(day)
    for rule in calendar.regular_holidays.rules:
        if len(rule.dates(stamp, stamp)):
            return rule.name
    return None


def _closed(entry: dict, calendar, day: date) -> bool:
    if entry["via"] == "market_calendar":
        from . import market_calendar
        return day not in market_calendar.expected_sessions(day, day)
    return len(calendar.valid_days(day.isoformat(), day.isoformat())) == 0


def closure(calendars: dict, calendar_ids: list, day: date) -> str | None:
    """The first listed calendar's "<label>: <holiday rule>" naming a weekday full-day closure, else None."""
    for calendar_id in calendar_ids:
        if calendar_id not in calendars["calendars"]:
            raise CatalogRefused("calendar_ids: not a calendar in calendars.json")
    if day.weekday() >= 5:
        return None
    for calendar_id in calendar_ids:
        entry = calendars["calendars"][calendar_id]
        calendar = _library(entry["library_calendar"])
        if _closed(entry, calendar, day):
            return f"{entry['label']}: {_rule_name(calendar, day) or NO_SESSION}"
    return None


def _closed_days(entry: dict, calendar, start: date, end: date) -> set:
    """The weekdays from start to end the calendar has no session on, from one library computation."""
    if entry["via"] == "market_calendar":
        from . import market_calendar
        sessions = market_calendar.expected_sessions(start, end)
    else:
        sessions = {stamp.date() for stamp in calendar.valid_days(start.isoformat(), end.isoformat())}
    return {start + timedelta(days=offset) for offset in range((end - start).days + 1)
            if (start + timedelta(days=offset)).weekday() < 5 and start + timedelta(days=offset) not in sessions}


def _rule_names(calendar, start: date, end: date) -> dict:
    """The library's full-day holiday rule names by date over the span; the first rule that names a date wins."""
    import pandas as pd
    names = {}
    for rule in calendar.regular_holidays.rules:
        for stamp in rule.dates(pd.Timestamp(start), pd.Timestamp(end)):
            names.setdefault(stamp.date(), rule.name)
    return names


def closures_between(calendars: dict, calendar_ids: list, start: date, end: date) -> dict:
    """closure() for every day from start to end at once: {day: text} for the days a listed calendar names, the same
    texts and the same first-calendar-wins order, with one library computation per calendar."""
    for calendar_id in calendar_ids:
        if calendar_id not in calendars["calendars"]:
            raise CatalogRefused("calendar_ids: not a calendar in calendars.json")
    found: dict = {}
    if end < start:
        return found
    for calendar_id in calendar_ids:
        entry = calendars["calendars"][calendar_id]
        calendar = _library(entry["library_calendar"])
        closed = _closed_days(entry, calendar, start, end) - set(found)
        names = _rule_names(calendar, start, end) if closed else {}
        for day in closed:
            found[day] = f"{entry['label']}: {names.get(day) or NO_SESSION}"
    return found
