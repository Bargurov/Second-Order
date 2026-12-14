"""The committed source record of the weekly supply series (fuels-weekly-sources-0.2).

content/fuels/weekly-sources.json names each EIA weekly series the fuels page or the physical balance reads (four are
not shown on the page): its API route, and the title and units EIA must give it, its role, unit kind and the terms it
was read under. It is checked strictly on every read. A refusal names the field, never a value. Nothing here fetches.
The helpers are those of fuels_sources, imported.
"""
from datetime import date
from pathlib import Path

from . import bis_snapshot, store
from .fuels_sources import (CONTENT_DIR, MAX_FILE_BYTES, MAX_LABEL, MONTHS, ROOT, SCOPE, TERM_FIELDS, FuelsRefused,
                            _bad, _check, _day, _fields, _https, _text)

WEEKLY_SOURCES_VERSION = "fuels-weekly-sources-0.2"
WEEKLY_FILE = "weekly-sources.json"
PAGE_ROLES = ("utilization", "gross_inputs", "crude_input", "capacity", "gasoline_stocks", "finished_gasoline",
         "blending_components", "distillate_stocks", "distillate_0_15", "distillate_15_500", "distillate_over_500")
BALANCE_ROLES = ("distillate_production", "distillate_imports", "distillate_exports", "distillate_supplied")
ROLES = PAGE_ROLES + BALANCE_ROLES
VISIBLE = ("utilization", "gross_inputs", "gasoline_stocks", "distillate_stocks")
RANGE_ROLES = ("gasoline_stocks", "distillate_stocks")
SERIES = {"utilization": "WPULEUS3", "gross_inputs": "WGIRIUS2", "crude_input": "WCRRIUS2", "capacity": "WOCLEUS2",
          "gasoline_stocks": "WGTSTUS1", "finished_gasoline": "WGFSTUS1", "blending_components": "WBCSTUS1",
          "distillate_stocks": "WDISTUS1", "distillate_0_15": "WD0ST_NUS_1", "distillate_15_500": "WD1ST_NUS_1",
          "distillate_over_500": "WDGSTUS1", "distillate_production": "WDIRPUS2", "distillate_imports": "WDIIMUS2",
          "distillate_exports": "WDIEXUS2", "distillate_supplied": "WDIUPUS2"}
_INPUT_ROLES = ("utilization", "gross_inputs", "crude_input", "capacity")
_BALANCE_ROUTES = {"distillate_production": "petroleum/pnp/wprodrb", "distillate_imports": "petroleum/move/wkly",
                   "distillate_exports": "petroleum/move/wkly", "distillate_supplied": "petroleum/cons/wpsup"}
ROUTES = {role: _BALANCE_ROUTES.get(role) or ("petroleum/pnp/wiup" if role in _INPUT_ROLES else "petroleum/stoc/wstk")
          for role in ROLES}
KINDS = {role: "share" if role == "utilization" else "rate" if role in _INPUT_ROLES + BALANCE_ROLES else "stock"
         for role in ROLES}
UNITS = {role: "percent" if role == "utilization" else "kb_per_calendar_day" if role == "capacity"
         else "kb_per_day" if KINDS[role] == "rate" else "kb" for role in ROLES}
PAGES = {role: f"https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s={SERIES[role]}&f=W" for role in ROLES}
WEEKLY_CREDIT = ("Weekly supply estimates from the U.S. Energy Information Administration (EIA), retrieved through "
                 "its open data API. EIA does not endorse this page.")
COMMON_TERMS = ("eia-reuse", "eia-api-terms", "eia-wpsr-notes")
TOP_FIELDS = {"sources_version", "prepared_on", "credit", "terms", "series"}
SERIES_FIELDS = {"series_id", "role", "label", "unit", "kind", "eia_route", "eia_description", "eia_units", "cadence",
                 "publisher", "url", "scope", "basis", "public", "terms", "range"}


_BALANCE_NOTES = {"distillate_production": "eia-weekly-production-notes", "distillate_imports": "eia-weekly-trade-notes",
                  "distillate_exports": "eia-weekly-trade-notes", "distillate_supplied": "eia-weekly-supplied-notes"}


def _notes_term(role: str) -> str:
    return _BALANCE_NOTES.get(role) or ("eia-weekly-inputs-notes" if role in _INPUT_ROLES
                                        else "eia-weekly-stocks-notes")


def check_weekly_sources(raw: object) -> dict:
    """The record, if it is exactly the committed shape; otherwise FuelsRefused(500) naming the field."""
    record = _fields(raw, TOP_FIELDS, "weekly sources")
    _check(record["sources_version"] == WEEKLY_SOURCES_VERSION, "sources_version", "expected the supported version")
    _day(record["prepared_on"], "prepared_on")
    _check(record["credit"] == WEEKLY_CREDIT, "credit", "expected the fixed EIA credit")
    terms = record["terms"]
    _check(isinstance(terms, list) and 0 < len(terms) <= 20, "terms", "expected a short list")
    term_ids: set = set()
    for number, term in enumerate(terms):
        where = f"terms[{number}]"
        _fields(term, TERM_FIELDS, where)
        _check(isinstance(term["id"], str) and 0 < len(term["id"]) <= 60, f"{where}.id", "expected an identifier")
        _check(term["id"] not in term_ids, f"{where}.id", "expected a unique identifier")
        term_ids.add(term["id"])
        _text(term["title"], f"{where}.title")
        _https(term["url"], f"{where}.url")
        _day(term["read_on"], f"{where}.read_on")
    series = record["series"]
    _check(isinstance(series, list) and len(series) == len(ROLES), "series", "expected one entry per role")
    for number, (entry, role) in enumerate(zip(series, ROLES)):
        where = f"series[{number}]"
        _fields(entry, SERIES_FIELDS, where)
        _check(entry["role"] == role, f"{where}.role", "expected the roles in their fixed order")
        _check(entry["series_id"] == SERIES[role], f"{where}.series_id", "expected the series fixed for its role")
        label = _text(entry["label"], f"{where}.label")
        _check(len(label) <= MAX_LABEL, f"{where}.label", "expected a short label")
        _check("diesel" not in label.lower() or "fuel oils" in label.lower(), f"{where}.label",
               "expected distillate fuel oil never to be called diesel alone")
        _check(entry["unit"] == UNITS[role], f"{where}.unit", "expected the unit fixed for its role")
        _check(entry["kind"] == KINDS[role], f"{where}.kind", "expected the kind fixed for its role")
        _check(entry["eia_route"] == ROUTES[role], f"{where}.eia_route", "expected the route fixed for its role")
        _text(entry["eia_description"], f"{where}.eia_description")
        _check(isinstance(entry["eia_units"], str) and 0 < len(entry["eia_units"]) <= 20 and entry["eia_units"].isascii()
               and " " not in entry["eia_units"], f"{where}.eia_units", "expected a short units text")
        _check(entry["cadence"] == "weekly", f"{where}.cadence", "expected weekly")
        _text(entry["publisher"], f"{where}.publisher")
        _check(entry["url"] == PAGES[role], f"{where}.url", "expected EIA's page for the series")
        _check(entry["scope"] == SCOPE, f"{where}.scope", "expected the personal and private demonstration scope")
        _text(entry["basis"], f"{where}.basis")
        _check(entry["public"] == "not_assessed", f"{where}.public", "expected not_assessed")
        listed = entry["terms"]
        _check(isinstance(listed, list) and bool(listed) and all(isinstance(t, str) for t in listed)
               and len(set(listed)) == len(listed) and set(listed) <= term_ids, f"{where}.terms",
               "expected unique ids of listed terms")
        _check(set(COMMON_TERMS + (_notes_term(role),)) <= set(listed), f"{where}.terms",
               "expected the reuse, API and notes terms of its table")
        _check(entry["range"] is (role in RANGE_ROLES), f"{where}.range",
               "expected a range only for the two stock totals")
    return record


def load_weekly_sources(folder: Path = CONTENT_DIR) -> tuple[dict, str]:
    """The checked record and the SHA-256 of its canonical JSON. A missing file is a 503."""
    path = Path(folder) / WEEKLY_FILE
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            raise _bad("weekly sources", "the file is larger than the limit")
        text = path.read_bytes().decode("utf-8")
    except FileNotFoundError:
        raise FuelsRefused(503, "weekly sources: the source record is not on this machine") from None
    except (OSError, UnicodeDecodeError):
        raise _bad("weekly sources", "the file cannot be read") from None
    try:
        raw = bis_snapshot._strict_json(text, "weekly sources")
    except bis_snapshot.SnapshotRefused:
        raise _bad("weekly sources", "the file is not strict JSON") from None
    record = check_weekly_sources(raw)
    return record, store.digest(record)


def weekly_attribution(record: dict, retrieved_on: date | None) -> str:
    """EIA's acknowledgment for one weekly series: source, EIA's title and series id, the retrieval date (left out
    without one) and EIA's page."""
    text = f"Source: U.S. Energy Information Administration, {record['eia_description']} [{record['series_id']}]"
    if retrieved_on is not None:
        text += f", retrieved {MONTHS[retrieved_on.month - 1]} {retrieved_on.day}, {retrieved_on.year}"
    return text + f"; {record['url']}."
