"""Region scopes for the Desk's news: the committed file content/desk/regions.json (desk-regions-0.1), read strictly,
and the rule that attributes a record to a region.

A record gets a region only from a checked publisher tag on the item itself (a `tags` entry) or from a series scope the
publisher documents for the whole source (a `scopes` entry, `proposed` until the owner approves it with a date). A
checked tag wins over a scope. Headline words, the publisher's country, GDELT's sourcecountry and model output are never
used: this module is given only a source key and the item's tags. Nothing here fetches or writes, and a refusal names
the place and the rule, never a value. Every value is checked for its kind before it is compared, so a malformed file
(a list where text belongs, say) is refused with RegionsRefused, never raised as another error."""
from __future__ import annotations

from datetime import date
import json
from hashlib import sha256
from pathlib import Path
from typing import Iterable, Sequence

from . import cbs_cpi, inbox_imports, news_registry

REGIONS_PATH = Path(__file__).resolve().parent.parent / "content" / "desk" / "regions.json"
REGIONS_VERSION = "desk-regions-0.1"
LABELS = {"us": "U.S.", "il": "Israel"}
_TOP = {"regions_version", "note", "scopes", "tags"}
_SCOPE = {"source", "region", "scope", "status", "approved_on", "definitions"}
_DEFINITION = {"url", "quote", "read_on"}
_TAG = {"source", "field", "values", "checked_on"}
# The sources a scope or a tag may name: the registry's publishers, the imported records' sources (the BIS snapshot),
# so a checked BIS tag mapping, when one is recorded, is read like any other, and CBS's CPI series (desk_releases).
KNOWN_SOURCES = (*news_registry.PUBLISHERS, *inbox_imports.SOURCES, cbs_cpi.SOURCE_KEY)


class RegionsRefused(ValueError):
    pass


def _refuse(place: str, rule: str):
    raise RegionsRefused(f"regions: {place}: {rule}")


def _text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _day(value) -> bool:
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _definition(place: str, item) -> dict:
    if not isinstance(item, dict) or set(item) != _DEFINITION:
        _refuse(place, "a definition must hold exactly the keys url, quote and read_on")
    if not (_text(item["url"]) and item["url"].startswith("https://")):
        _refuse(place, "a definition url must be an https address")
    if not _text(item["quote"]):
        _refuse(place, "a definition quote must be text")
    if not _day(item["read_on"]):
        _refuse(place, "read_on must be an ISO date")
    return {key: item[key] for key in ("url", "quote", "read_on")}


def _scope(place: str, item, known: set[str]) -> dict:
    if not isinstance(item, dict) or set(item) != _SCOPE:
        _refuse(place, "a scope must hold exactly the keys " + ", ".join(sorted(_SCOPE)))
    if not isinstance(item["source"], str) or item["source"] not in known:
        _refuse(place, "source is not a publisher the registry knows")
    if not isinstance(item["region"], str) or item["region"] not in LABELS:
        _refuse(place, "region must be us or il")
    if not _text(item["scope"]):
        _refuse(place, "scope must be text")
    if not isinstance(item["status"], str) or item["status"] not in ("proposed", "approved"):
        _refuse(place, "status must be proposed or approved")
    if (item["status"] == "approved") != (item["approved_on"] is not None) or (
            item["approved_on"] is not None and not _day(item["approved_on"])):
        _refuse(place, "approved_on must be an ISO date when approved and null when proposed")
    definitions = item["definitions"]
    if not isinstance(definitions, list) or not definitions:
        _refuse(place, "a scope needs at least one definition")
    return {**{key: item[key] for key in ("source", "region", "scope", "status", "approved_on")},
            "definitions": [_definition(f"{place}.definitions[{n}]", d) for n, d in enumerate(definitions)]}


def _tag(place: str, item, known: set[str]) -> dict:
    if not isinstance(item, dict) or set(item) != _TAG:
        _refuse(place, "a tag entry must hold exactly the keys " + ", ".join(sorted(_TAG)))
    if not isinstance(item["source"], str) or item["source"] not in known:
        _refuse(place, "source is not a source the registry knows")
    if not _text(item["field"]):
        _refuse(place, "field must be text")
    values = item["values"]
    if not isinstance(values, dict) or not values or not all(_text(key) for key in values):
        _refuse(place, "values must map tag spellings to regions")
    if not all(isinstance(value, str) and value in LABELS for value in values.values()):
        _refuse(place, "a tag's region must be us or il")
    if not _day(item["checked_on"]):
        _refuse(place, "checked_on must be an ISO date")
    return {key: item[key] for key in ("source", "field", "values", "checked_on")}


def read_regions(path: Path = REGIONS_PATH, known: Iterable[str] = KNOWN_SOURCES) -> dict:
    try:
        raw = Path(path).read_bytes()
    except OSError:
        raise RegionsRefused("regions: the file cannot be read") from None
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):  # Not UTF-8, not JSON, or nested past what the parser reads.
        raise RegionsRefused("regions: the file cannot be read as JSON") from None
    if not isinstance(data, dict) or not {"regions_version", "scopes", "tags"} <= set(data) <= _TOP:
        _refuse("top level", "must hold regions_version, scopes and tags (and a note) and nothing else")
    if data["regions_version"] != REGIONS_VERSION:
        _refuse("regions_version", "not the one this build reads")
    if "note" in data and not isinstance(data["note"], str):
        _refuse("note", "the note must be text")
    if not isinstance(data["scopes"], list) or not isinstance(data["tags"], list):
        _refuse("top level", "scopes and tags must be lists")
    known = set(known)
    scopes = [_scope(f"scopes[{n}]", item, known) for n, item in enumerate(data["scopes"])]
    if len({s["source"] for s in scopes}) != len(scopes):
        _refuse("scopes", "a source must not be scoped twice")
    tags = [_tag(f"tags[{n}]", item, known) for n, item in enumerate(data["tags"])]
    if len({t["source"] for t in tags}) != len(tags):
        _refuse("tags", "a source must not appear twice")
    return {"regions_version": data["regions_version"], "scopes": scopes, "tags": tags,
            "sha256": sha256(raw).hexdigest()}


def region_of(source: str, tags: Sequence[str] | None, regions: dict | None) -> dict | None:
    """The explicit region of one record, or None ("No stated region"). A checked tag wins over a series scope."""
    if not regions:
        return None
    for entry in regions["tags"]:
        if entry["source"] != source:
            continue
        for tag in tags or ():
            if isinstance(tag, str) and tag in entry["values"]:
                code = entry["values"][tag]
                return {"code": code, "label": LABELS[code], "basis": "publisher_tag", "tag": tag, "scope": None,
                        "status": None, "approved_on": None, "definitions": []}
    for entry in regions["scopes"]:
        if entry["source"] == source:
            return {"code": entry["region"], "label": LABELS[entry["region"]], "basis": "series_scope", "tag": None,
                    "scope": entry["scope"], "status": entry["status"], "approved_on": entry["approved_on"],
                    "definitions": [{"url": d["url"], "quote": d["quote"]} for d in entry["definitions"]]}
    return None


def scope_lines(regions: dict | None) -> list[dict]:
    """The series scopes for the Sources fold: source, region, scope words, status, date and definitions."""
    if not regions:
        return []
    return [{"source": s["source"], "code": s["region"], "label": LABELS[s["region"]], "scope": s["scope"],
             "status": s["status"], "approved_on": s["approved_on"],
             "definitions": [{"url": d["url"], "quote": d["quote"]} for d in s["definitions"]]}
            for s in regions["scopes"]]
