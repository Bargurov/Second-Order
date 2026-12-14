"""The committed source record of the Israel economic monitor (israel-sources-0.1) and CBS's printed release calendar
(israel-cbs-calendar-0.1).

content/israel/private/sources.json holds one record for each series the monitor may show: its publisher, identifier, units,
request form, the terms it was read under, a reading of them (`basis`), the scope of use, the credit line, and, for the
Bank of Israel, an unresolved permission and the quoted description of how the rate is fixed. content/israel/
cbs-calendar.json holds the twelve release dates CBS printed in release 362/2026: a plan, not a publication time.
Both files are checked strictly on every read. A refusal names the file and field, never a value. Nothing here fetches.
"""
from datetime import date, datetime, time, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import bis_snapshot, boi_fx, cbs_cpi, fuels_sources, store

ROOT = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT / "content" / "israel"
SOURCES_FILE = "private/sources.json"
CALENDAR_FILE = "cbs-calendar.json"
SOURCES_VERSION = "israel-sources-0.1"
CALENDAR_VERSION = "israel-cbs-calendar-0.1"
KEYS = ("cbs:120010", "cbs:140690", "cbs:110045", "boi:RER_USD_ILS", "boi:RER_EUR_ILS", "eia:RBRTE")
SCOPES = ("cbs_open_licence_assumption", "personal_research_use", "personal_and_private_demo")
MAX_FILE_BYTES = 200_000
MAX_TEXT = 1200
ISRAEL = ZoneInfo("Asia/Jerusalem")
TOP_FIELDS = {"sources_version", "prepared_on", "records"}
RECORD_FIELDS = {"key", "publisher", "identifier", "name", "name_he", "unit", "frequency", "request_form", "terms",
                 "basis", "scope", "credit", "permission", "fixing", "target_range"}
TERM_FIELDS = {"title", "url", "read_on"}
FIXING_FIELDS = {"quote", "url", "read_on"}
PERMISSION_FIELDS = {"state", "text"}
SCOPE_OF = {"cbs": "cbs_open_licence_assumption", "boi": boi_fx.SCOPE, "eia": "personal_and_private_demo"}
BASIS_END = "A reading of the published terms, not legal advice."
GIVEN = ("permission granted", "approved by", "authorized by", "with the permission of")
CBS_CREDIT = ("הלשכה המרכזית לסטטיסטיקה (הלמ\"ס), {name_he}, (תאריך כריית המידע מהאתר), ניתן לצפייה באתר: קישור למידע "
              "מועתק ומופץ כמות שהוא – as is – על פי רישיון שימוש של הלמ\"ס בכתובת אתר האינטרנט תנאי השימוש.")
BOI_CREDIT = ("Source: Bank of Israel, representative exchange rate {identifier}, retrieved through its series database. "
              "The Bank of Israel does not endorse this page.")
CALENDAR_FIELDS = {"calendar_version", "source", "releases"}
CALENDAR_SOURCE_FIELDS = {"release", "url", "read_on", "heading"}
RELEASE_FIELDS = {"index_month", "printed_label", "date", "time_israel", "note"}
RELEASES = 12


class IsraelRefused(ValueError):
    """A record or calendar that cannot be read; the message names the file and the field, never a value."""


def _bad(where: str, rule: str) -> IsraelRefused:
    return IsraelRefused(f"{where}: {rule}")


def _check(ok: bool, where: str, rule: str) -> None:
    if not ok:
        raise _bad(where, rule)


def _fields(value: object, names: set, where: str) -> dict:
    _check(isinstance(value, dict), where, "expected an object")
    _check(set(value) == names, where, "expected exactly the listed fields")
    return value


def _text(value: object, where: str, limit: int = MAX_TEXT) -> str:
    _check(isinstance(value, str) and 0 < len(value) <= limit, where, "expected non-empty text of limited length")
    return value


def _day(value: object, where: str) -> date:
    try:
        _check(isinstance(value, str) and len(value) == 10, where, "expected a date as YYYY-MM-DD")
        return date.fromisoformat(value)
    except ValueError:
        raise _bad(where, "expected a date as YYYY-MM-DD") from None


def _https(value: object, where: str) -> str:
    _check(isinstance(value, str) and value.startswith("https://") and len(value) <= 400 and " " not in value,
           where, "expected an https URL")
    return value


def _terms(value: object, where: str) -> None:
    _check(isinstance(value, list) and 0 < len(value) <= 10, where, "expected a short list")
    for number, term in enumerate(value):
        item = f"{where}[{number}]"
        _fields(term, TERM_FIELDS, item)
        _text(term["title"], f"{item}.title", 200)
        _https(term["url"], f"{item}.url")
        _day(term["read_on"], f"{item}.read_on")


def _check_record(entry: object, number: int) -> None:
    where = f"records[{number}]"
    _fields(entry, RECORD_FIELDS, where)
    key = entry["key"]
    _check(key == KEYS[number], f"{where}.key", "expected the keys in their fixed order")
    publisher, identifier = key.split(":")
    _check(entry["identifier"] == identifier, f"{where}.identifier", "expected the identifier of the key")
    _text(entry["publisher"], f"{where}.publisher", 120)
    _text(entry["name"], f"{where}.name", 200)
    _text(entry["unit"], f"{where}.unit", 60)
    _check(entry["frequency"] in ("monthly", "daily"), f"{where}.frequency", "expected monthly or daily")
    _text(entry["request_form"], f"{where}.request_form")
    _terms(entry["terms"], f"{where}.terms")
    _text(entry["basis"], f"{where}.basis")
    _check(entry["basis"].endswith(BASIS_END), f"{where}.basis", "expected the closing sentence")
    _check(isinstance(entry["scope"], str) and entry["scope"] in SCOPES, f"{where}.scope", "expected a listed scope")
    _check(entry["scope"] == SCOPE_OF[publisher], f"{where}.scope", "expected the scope fixed for its publisher")
    _text(entry["credit"], f"{where}.credit")
    _check(entry["target_range"] is None, f"{where}.target_range", "expected null")
    if publisher == "cbs":
        series = cbs_cpi.SERIES_TABLE[int(identifier)]
        _check(entry["name"] == series.name, f"{where}.name", "expected the name in the series table")
        _check(entry["name_he"] == series.name_he, f"{where}.name_he", "expected the name in the series table")
        _check(entry["credit"] == CBS_CREDIT.format(name_he=series.name_he), f"{where}.credit",
               "expected the licence credit template")
        _check(entry["permission"] is None and entry["fixing"] is None, f"{where}.permission",
               "expected no permission and no fixing")
    elif publisher == "boi":
        _check(entry["name_he"] is None, f"{where}.name_he", "expected null")
        permission = entry["permission"]
        _check(permission is not None, f"{where}.permission", "expected an unresolved permission")
        _fields(permission, PERMISSION_FIELDS, f"{where}.permission")
        _check(permission["state"] == "unresolved", f"{where}.permission.state", "expected unresolved")
        _check(permission["text"] == boi_fx.PERMISSION, f"{where}.permission.text", "expected the fixed permission text")
        _check(entry["credit"] == BOI_CREDIT.format(identifier=identifier), f"{where}.credit", "expected the fixed credit")
        for field in ("basis", "credit"):
            lowered = entry[field].lower()
            _check(not any(phrase in lowered for phrase in GIVEN), f"{where}.{field}",
                   "expected no wording that presents permission as given")
        fixing = _fields(entry["fixing"], FIXING_FIELDS, f"{where}.fixing")
        _text(fixing["quote"], f"{where}.fixing.quote")
        _https(fixing["url"], f"{where}.fixing.url")
        _day(fixing["read_on"], f"{where}.fixing.read_on")
    else:
        _check(entry["name_he"] is None, f"{where}.name_he", "expected null")
        _check(entry["credit"] == fuels_sources.CREDIT, f"{where}.credit", "expected the fixed EIA credit")
        _check(entry["permission"] is None and entry["fixing"] is None, f"{where}.permission",
               "expected no permission and no fixing")


def check_sources(raw: object) -> dict:
    """The record, if it is exactly the committed shape; otherwise IsraelRefused naming the field."""
    record = _fields(raw, TOP_FIELDS, "sources.json")
    _check(record["sources_version"] == SOURCES_VERSION, "sources.json: sources_version", "expected the supported version")
    _day(record["prepared_on"], "sources.json: prepared_on")
    records = record["records"]
    _check(isinstance(records, list) and len(records) == len(KEYS), "sources.json: records",
           "expected one record for each key")
    for number, entry in enumerate(records):
        try:
            _check_record(entry, number)
        except IsraelRefused as refused:
            raise _bad("sources.json", str(refused)) from None
    return record


def _load(folder: Path, name: str) -> object:
    path = Path(folder) / name
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            raise _bad(name, "the file is larger than the limit")
        text = path.read_bytes().decode("utf-8")
    except FileNotFoundError:
        raise _bad(name, "the file is not on this machine") from None
    except (OSError, UnicodeDecodeError):
        raise _bad(name, "the file cannot be read") from None
    try:
        return bis_snapshot._strict_json(text, name)
    except bis_snapshot.SnapshotRefused:
        raise _bad(name, "the file is not strict JSON") from None


def load_sources(folder: Path = CONTENT_DIR) -> tuple[dict, str]:
    """The checked record and the SHA-256 of its canonical JSON."""
    record = check_sources(_load(folder, SOURCES_FILE))
    return record, store.digest(record)


def record_for(sources: dict, key: str) -> dict:
    for entry in sources["records"]:
        if entry["key"] == key:
            return entry
    raise _bad("records", "no record for the key")


def _check_calendar(raw: object) -> dict:
    calendar = _fields(raw, CALENDAR_FIELDS, "cbs-calendar.json")
    _check(calendar["calendar_version"] == CALENDAR_VERSION, "cbs-calendar.json: calendar_version",
           "expected the supported version")
    source = _fields(calendar["source"], CALENDAR_SOURCE_FIELDS, "cbs-calendar.json: source")
    _check(source["release"] == "362/2026", "cbs-calendar.json: source.release", "expected release 362/2026")
    _https(source["url"], "cbs-calendar.json: source.url")
    _day(source["read_on"], "cbs-calendar.json: source.read_on")
    _text(source["heading"], "cbs-calendar.json: source.heading", 300)
    releases = calendar["releases"]
    _check(isinstance(releases, list) and len(releases) == RELEASES, "cbs-calendar.json: releases",
           "expected twelve rows")
    months, days = [], []
    for number, row in enumerate(releases):
        where = f"cbs-calendar.json: releases[{number}]"
        _fields(row, RELEASE_FIELDS, where)
        month = row["index_month"]
        _check(isinstance(month, str) and len(month) == 7 and month[4] == "-", f"{where}.index_month",
               "expected a month as YYYY-MM")
        _day(month + "-01", f"{where}.index_month")
        _text(row["printed_label"], f"{where}.printed_label", 120)
        days.append(_day(row["date"], f"{where}.date"))
        stamp = row["time_israel"]
        try:
            _check(isinstance(stamp, str) and len(stamp) == 5 and stamp[2] == ":", f"{where}.time_israel",
                   "expected a time as HH:MM")
            time.fromisoformat(stamp)
        except ValueError:
            raise _bad(where + ".time_israel", "expected a time as HH:MM") from None
        _check(row["note"] is None or (isinstance(row["note"], str) and 0 < len(row["note"]) <= 300),
               f"{where}.note", "expected text or null")
        months.append(month)
    _check(months == sorted(set(months)), "cbs-calendar.json: releases", "expected months in strict order")
    _check(days == sorted(set(days)), "cbs-calendar.json: releases", "expected dates in strict order")
    return calendar


def load_cbs_calendar(folder: Path = CONTENT_DIR) -> dict:
    """The checked calendar with the SHA-256 of its canonical JSON as `sha256`."""
    calendar = _check_calendar(_load(folder, CALENDAR_FILE))
    return {**calendar, "sha256": store.digest(calendar)}


def next_cbs_release(calendar: dict, moment: datetime) -> dict | None:
    """The first printed release strictly after `moment` (an aware datetime), or None past the last row. The row is a
    plan CBS printed, not a publication time."""
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("moment must have a timezone")
    for row in calendar["releases"]:
        local = datetime.combine(date.fromisoformat(row["date"]), time.fromisoformat(row["time_israel"]), tzinfo=ISRAEL)
        at_utc = local.astimezone(timezone.utc)
        if at_utc > moment:
            return {"index_month": row["index_month"], "printed_label": row["printed_label"], "date": row["date"],
                    "time_israel": row["time_israel"], "at_utc": at_utc.isoformat(), "source": dict(calendar["source"])}
    return None
