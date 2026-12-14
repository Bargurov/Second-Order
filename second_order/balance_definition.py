"""The committed definition record of a physical market balance (balance-definition-0.1).

content/balance/<id>/definition.json says what one balance is: its period, its units, the stock and the signed terms
that make its identity, which term is the residual, the context series kept outside the identity, what is missing and
which windows are not comparable, each statement tied to a listed document. It is checked strictly on every read. A
refusal names the field, never a value. Nothing here fetches or computes a balance.
"""
import re
from datetime import date
from pathlib import Path

from . import bis_snapshot, store

DEFINITION_VERSION = "balance-definition-0.1"
ROOT = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT / "content" / "balance"
DEFINITION_FILE = "definition.json"
MAX_FILE_BYTES = 200_000
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
CLASSES = ("measured", "smoothed", "estimated", "residual", "adjustment")
STOCK_CLASSES = ("measured", "smoothed", "estimated")
MAX_TEXT = 600
MAX_LABEL = 120
TOP_FIELDS = {"definition_version", "id", "title", "commodity", "geography", "publisher", "prepared_on", "period",
              "units", "identity", "stock", "terms", "residual_role", "context", "missing", "not_comparable",
              "documents"}
PERIOD_FIELDS = {"length_days", "end_weekday", "boundary", "source"}
UNITS_FIELDS = {"stock", "flow", "relation", "source"}
IDENTITY_FIELDS = {"statement", "source"}
STOCK_FIELDS = {"role", "series", "label", "class", "method", "published_places", "coverage", "exclusions", "source"}
EXCLUSION_FIELDS = {"text", "source"}
TERM_FIELDS = {"role", "series", "label", "sign", "class", "method", "published_places", "source"}
CONTEXT_FIELDS = {"role", "series", "label", "unit", "published_places", "note", "source"}
MISSING_FIELDS = {"id", "text", "source"}
WINDOW_FIELDS = {"id", "roles", "source_words", "reading", "first_period", "last_period", "source"}
DOCUMENT_FIELDS = {"id", "title", "publisher", "url", "read_on"}
SOURCE_FIELDS = {"document", "locator"}
UNIT_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,30}$")
ROLE_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
ID_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DAY_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
SERIES_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,59}$")


class BalanceRefused(Exception):
    """A balance read that cannot be served: status 503 when something is missing, 500 when it is invalid."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def _bad(where: str, rule: str) -> BalanceRefused:
    return BalanceRefused(500, f"{where}: {rule}")


def _check(ok: bool, where: str, rule: str) -> None:
    if not ok:
        raise _bad(where, rule)


def _fields(value: object, names: set, where: str) -> dict:
    _check(isinstance(value, dict), where, "expected an object")
    _check(set(value) == names, where, "expected exactly the listed fields")
    return value


def _list(value: object, low: int, high: int, where: str) -> list:
    _check(isinstance(value, list) and low <= len(value) <= high, where, f"expected {low} to {high} entries")
    return value


def _text(value: object, where: str, limit: int = MAX_TEXT) -> str:
    _check(isinstance(value, str) and 0 < len(value) <= limit, where, "expected non-empty text of limited length")
    return value


def _int(value: object, low: int, high: int, where: str) -> int:
    _check(type(value) is int and low <= value <= high, where, f"expected a whole number from {low} to {high}")
    return value


def _day(value: object, where: str) -> date:
    try:
        _check(isinstance(value, str) and DAY_PATTERN.fullmatch(value) is not None, where,
               "expected a date as YYYY-MM-DD")
        return date.fromisoformat(value)
    except ValueError:
        raise _bad(where, "expected a date as YYYY-MM-DD") from None


def _pattern(value: object, pattern: re.Pattern, where: str, rule: str, limit: int = 0) -> str:
    _check(isinstance(value, str) and pattern.fullmatch(value) is not None and (not limit or len(value) <= limit),
           where, rule)
    return value


def _id(value: object, where: str) -> str:
    return _pattern(value, ID_PATTERN, where, "expected an identifier", 60)


def _unique_id(value: object, seen: set, where: str) -> None:
    _id(value, where)
    _check(value not in seen, where, "expected a unique identifier")
    seen.add(value)


def _source(value: object, documents: set, where: str) -> None:
    _fields(value, SOURCE_FIELDS, where)
    _check(isinstance(value["document"], str) and value["document"] in documents, f"{where}.document",
           "expected a listed document")
    _text(value["locator"], f"{where}.locator")


def _documents(raw: object, prepared: date) -> set:
    ids: set = set()
    for number, entry in enumerate(_list(raw, 1, 40, "documents")):
        where = f"documents[{number}]"
        _fields(entry, DOCUMENT_FIELDS, where)
        _unique_id(entry["id"], ids, f"{where}.id")
        _text(entry["title"], f"{where}.title", MAX_LABEL)
        _text(entry["publisher"], f"{where}.publisher", MAX_LABEL)
        url = entry["url"]
        _check(isinstance(url, str) and url.startswith("https://") and len(url) <= 300 and url.isascii()
               and not any(char.isspace() for char in url), f"{where}.url", "expected an https URL without spaces")
        _check(_day(entry["read_on"], f"{where}.read_on") <= prepared, f"{where}.read_on",
               "expected a date on or before the preparation date")
    return ids


def _period(raw: object, documents: set) -> int | None:
    period = _fields(raw, PERIOD_FIELDS, "period")
    length = _int(period["length_days"], 1, 366, "period.length_days")
    weekday = period["end_weekday"]
    _check(weekday is None or (isinstance(weekday, str) and weekday in WEEKDAYS), "period.end_weekday",
           "expected a weekday name or null")
    _check(weekday is None or length % 7 == 0, "period.end_weekday", "expected null unless the period is whole weeks")
    _text(period["boundary"], "period.boundary")
    _source(period["source"], documents, "period.source")
    return None if weekday is None else WEEKDAYS.index(weekday)


def _units(raw: object, documents: set) -> None:
    units = _fields(raw, UNITS_FIELDS, "units")
    for name in ("stock", "flow"):
        _pattern(units[name], UNIT_PATTERN, f"units.{name}", "expected a unit name")
    _check(units["flow"] == units["stock"] + "_per_day", "units.flow", "expected the stock unit per day")
    _text(units["relation"], "units.relation")
    _source(units["source"], documents, "units.source")


class _Names:
    """The roles and series already used, so that each is used once across stock, terms and context."""

    def __init__(self):
        self.roles: set = set()
        self.series: set = set()
        self.identity: set = set()

    def take(self, entry: dict, where: str, in_identity: bool) -> None:
        _pattern(entry["role"], ROLE_PATTERN, f"{where}.role", "expected a role name")
        _check(entry["role"] not in self.roles, f"{where}.role", "expected a role not used before")
        _pattern(entry["series"], SERIES_PATTERN, f"{where}.series", "expected a series identifier")
        _check(entry["series"] not in self.series, f"{where}.series",
               "expected a series not used before" if in_identity else "expected a series outside the identity")
        self.roles.add(entry["role"])
        self.series.add(entry["series"])


def _stock(raw: object, documents: set, names: _Names) -> None:
    stock = _fields(raw, STOCK_FIELDS, "stock")
    names.take(stock, "stock", True)
    _text(stock["label"], "stock.label", MAX_LABEL)
    _check(stock["class"] in STOCK_CLASSES if isinstance(stock["class"], str) else False, "stock.class",
           "expected a listed class")
    _text(stock["method"], "stock.method")
    _int(stock["published_places"], 0, 6, "stock.published_places")
    _text(stock["coverage"], "stock.coverage")
    for number, entry in enumerate(_list(stock["exclusions"], 0, 10, "stock.exclusions")):
        where = f"stock.exclusions[{number}]"
        _fields(entry, EXCLUSION_FIELDS, where)
        _text(entry["text"], f"{where}.text")
        _source(entry["source"], documents, f"{where}.source")
    _source(stock["source"], documents, "stock.source")


def _terms(raw: object, residual_role: object, documents: set, names: _Names) -> list:
    roles = []
    residuals = []
    for number, term in enumerate(_list(raw, 1, 12, "terms")):
        where = f"terms[{number}]"
        _fields(term, TERM_FIELDS, where)
        names.take(term, where, True)
        _text(term["label"], f"{where}.label", MAX_LABEL)
        _check(type(term["sign"]) is int and term["sign"] in (1, -1), f"{where}.sign", "expected 1 or -1")
        _check(isinstance(term["class"], str) and term["class"] in CLASSES, f"{where}.class", "expected a listed class")
        _text(term["method"], f"{where}.method")
        _int(term["published_places"], 0, 6, f"{where}.published_places")
        _source(term["source"], documents, f"{where}.source")
        roles.append(term["role"])
        if term["class"] == "residual":
            residuals.append(term["role"])
    _check(len(residuals) <= 1, "terms", "expected at most one residual term")
    _check(residual_role == (residuals[0] if residuals else None), "residual_role",
           "expected the role of the residual term, or null when there is none")
    return roles


def _context(raw: object, documents: set, names: _Names) -> None:
    for number, entry in enumerate(_list(raw, 0, 10, "context")):
        where = f"context[{number}]"
        _fields(entry, CONTEXT_FIELDS, where)
        names.take(entry, where, False)
        _text(entry["label"], f"{where}.label", MAX_LABEL)
        _pattern(entry["unit"], UNIT_PATTERN, f"{where}.unit", "expected a unit name")
        _int(entry["published_places"], 0, 6, f"{where}.published_places")
        _text(entry["note"], f"{where}.note")
        _source(entry["source"], documents, f"{where}.source")


def _missing(raw: object, documents: set) -> None:
    ids: set = set()
    for number, entry in enumerate(_list(raw, 0, 20, "missing")):
        where = f"missing[{number}]"
        _fields(entry, MISSING_FIELDS, where)
        _unique_id(entry["id"], ids, f"{where}.id")
        _text(entry["text"], f"{where}.text")
        _source(entry["source"], documents, f"{where}.source")


def _windows(raw: object, identity_roles: list, weekday: int | None, documents: set) -> None:
    ids: set = set()
    for number, entry in enumerate(_list(raw, 0, 20, "not_comparable")):
        where = f"not_comparable[{number}]"
        _fields(entry, WINDOW_FIELDS, where)
        _unique_id(entry["id"], ids, f"{where}.id")
        roles = entry["roles"]
        _check(isinstance(roles, list) and 0 < len(roles) <= len(identity_roles)
               and all(isinstance(role, str) for role in roles) and len(set(roles)) == len(roles)
               and set(roles) <= set(identity_roles), f"{where}.roles",
               "expected a non-empty, unique subset of the stock and term roles")
        _text(entry["source_words"], f"{where}.source_words")
        _text(entry["reading"], f"{where}.reading")
        first = _day(entry["first_period"], f"{where}.first_period")
        last = _day(entry["last_period"], f"{where}.last_period")
        _check(first <= last, where, "expected the first period not after the last")
        if weekday is not None:
            _check(first.weekday() == weekday, f"{where}.first_period", "expected the period's end weekday")
            _check(last.weekday() == weekday, f"{where}.last_period", "expected the period's end weekday")
        _source(entry["source"], documents, f"{where}.source")


def check_definition(raw: object) -> dict:
    """The record, if it is exactly the committed shape; otherwise BalanceRefused(500) naming the field."""
    record = _fields(raw, TOP_FIELDS, "definition")
    _check(record["definition_version"] == DEFINITION_VERSION, "definition_version", "expected the supported version")
    _id(record["id"], "id")
    _text(record["title"], "title", MAX_LABEL)
    _text(record["commodity"], "commodity", MAX_LABEL)
    _text(record["geography"], "geography", MAX_LABEL)
    _text(record["publisher"], "publisher", MAX_LABEL)
    prepared = _day(record["prepared_on"], "prepared_on")
    documents = _documents(record["documents"], prepared)
    weekday = _period(record["period"], documents)
    _units(record["units"], documents)
    identity = _fields(record["identity"], IDENTITY_FIELDS, "identity")
    _text(identity["statement"], "identity.statement")
    _source(identity["source"], documents, "identity.source")
    names = _Names()
    _stock(record["stock"], documents, names)
    term_roles = _terms(record["terms"], record["residual_role"], documents, names)
    _context(record["context"], documents, names)
    _missing(record["missing"], documents)
    _windows(record["not_comparable"], [record["stock"]["role"]] + term_roles, weekday, documents)
    return record


def load_definition(definition_id: str, folder: Path = CONTENT_DIR) -> tuple[dict, str]:
    """The checked record of one definition and the SHA-256 of its canonical JSON."""
    _id(definition_id, "definition_id")
    path = Path(folder) / definition_id / DEFINITION_FILE
    if not path.is_file():
        raise BalanceRefused(503, "balance definition: the record is not on this machine")
    try:
        _check(path.stat().st_size <= MAX_FILE_BYTES, "balance definition", "expected a record of limited size")
        text = path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        raise _bad("balance definition", "expected a readable UTF-8 file") from None
    try:
        raw = bis_snapshot._strict_json(text, "balance definition")
    except bis_snapshot.SnapshotRefused:
        raise _bad("balance definition", "expected strict JSON") from None
    record = check_definition(raw)
    _check(record["id"] == definition_id, "id", "expected the folder's name")
    return record, store.digest(record)
