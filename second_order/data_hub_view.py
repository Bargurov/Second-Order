"""The Data Hub's overview: every catalog family and series with its coverage and state. Reads only; fetches nothing.

`series_view` (one series' page) lives in data_hub_series_view and is re-exported here. A refused catalog gives
`problems` and no rows.
Design: docs/superpowers/specs/2026-12-13-economic-data-hub-design.md (private; not in the public repository),
section 5.5.
"""
from datetime import datetime
from pathlib import Path

from . import data_hub_catalog, desk_freshness
from .data_hub_rows import VIEW_VERSION, SeriesUnknown, VintageUnknown, quality, read, summarise
from .data_hub_series_view import series_view  # noqa: F401 - the module's second public function
from .data_hub_sources import Folders
from .data_hub_uses import UseFolders

ROW_KEYS = ("first", "last", "newest_retrieved_at", "vintages", "state", "sentence")
EMPTY_DESK_FAMILY = "{title} on the Desk has no member until a package is imported"
__all__ = ["VIEW_VERSION", "overview", "refused_body", "series_view", "SeriesUnknown", "VintageUnknown"]


def refused_body(now: datetime, problem: str) -> dict:
    """What a refused catalog gives instead of rows."""
    return {"view_version": VIEW_VERSION, "catalog": None, "read_at": now.isoformat(), "families": [],
            "problems": [problem]}


def _family(family: dict, folders: Folders, rules: dict, now: datetime, calendars: dict | None) -> dict:
    rows, extras = [], []
    for series in family["series"]:
        got = read(family, series, folders)
        extras.append(got["extras"])
        got, row = summarise(family, series, got, rules, now)
        checks = {} if calendars is None else {"quality": quality(family, series, got, row, rules, calendars, now)}
        rows.append((got, {"hub_id": series["hub_id"], "source_id": series["source_id"], "label": series["label"],
                           "unit": series["unit"], "frequency": series["frequency"],
                           **{key: row[key] for key in ROW_KEYS}, **checks}, row))
    problems = {row["problem"] for got, _, row in rows if got["state"] == "unverifiable"}
    all_unverifiable = all(got["state"] == "unverifiable" for got, _, _ in rows)
    desk = (family.get("freshness") or {}).get("desk_family")
    flags = [item["desk_family_empty"] for item in extras if "desk_family_empty" in item]
    empty = flags[0] if flags and desk else None
    note = None
    if empty and desk:
        title = next(item["title"] for item in rules["families"] if item["id"] == desk)
        note = EMPTY_DESK_FAMILY.format(title=title)
    return {"id": family["id"], "title": family["title"], "use_classes": family["use_classes"],
            "restriction": family.get("restriction"), "terms_ref": family["terms_ref"],
            "problem": problems.pop() if all_unverifiable and len(problems) == 1 else None,
            "desk_family_empty": empty, "desk_family_note": note, "series": [row for _, row, _ in rows]}


def overview(catalog_dir: Path, folders: Folders, uses: UseFolders, now: datetime, *, with_quality: bool = False) -> dict:
    try:
        found = data_hub_catalog.load_catalog(catalog_dir)
        calendars = data_hub_catalog.load_calendars(catalog_dir) if with_quality else None
    except data_hub_catalog.CatalogRefused as refusal:
        return refused_body(now, str(refusal))
    rules = desk_freshness.load_rules()
    return {"view_version": VIEW_VERSION, "catalog": {"version": found["version"], "sha256": found["sha256"]},
            "read_at": now.isoformat(), "families": [_family(f, folders, rules, now, calendars) for f in found["families"]],
            "problems": []}
