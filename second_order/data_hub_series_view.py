"""One Data Hub series' page: header, vintages, the selected vintage's observations, the periods' conditions, revisions,
the refresh commands and where the series is used. Reads only; fetches nothing; raises SeriesUnknown, VintageUnknown or
CatalogRefused, and nothing else a caller must handle.

The four times stay apart: `published`, `server_last_modified`, `provider_prepared` and `retrieved_at` are copied from
the vintage as the reader gave them, and `first_held` is the reader's own period map. Nothing derives one from another.
A CBS vintage is one month version, so its default comparison is the two newest versions of the newest month that has
two (a chosen version: it and the version before it), never two different months.
Design: docs/superpowers/specs/2026-12-13-economic-data-hub-design.md (private; not in the public repository),
sections 5.2a, 5.3 and 5.5.
"""
from datetime import date, datetime
from pathlib import Path

from . import data_hub_catalog, data_hub_series, data_hub_uses, desk_freshness
from .data_hub_rows import (VIEW_VERSION, SeriesUnknown, VintageUnknown, instant, is_restricted, new_york_date, read,
                            summarise, times, unverifiable)
from .data_hub_sources import Folders
from .data_hub_uses import UseFolders

LABELS = {"package": "package received {at}", "history_file": "history file retrieved {at}",
          "cbs_version": "version retrieved {at}", "snapshot": "snapshot retrieved {at}"}


def _summaries(vintages: list[dict], broken: bool, restricted: bool = False) -> list[dict]:
    """Every vintage without its values, oldest retrieval first (as held, when the engine refused the times)."""
    order = [v["vintage_id"] for v in vintages] if broken else [
        entry["vintage_id"] for entry in data_hub_series.timeline(vintages)]
    by_id = {v["vintage_id"]: v for v in vintages}
    return [{"vintage_id": vid, "kind": by_id[vid]["kind"], "source": by_id[vid].get("source"),
             "label": LABELS.get(by_id[vid]["kind"], "retrieved {at}").format(at=by_id[vid]["retrieved_at"]),
             "window": by_id[vid].get("window"), "state": by_id[vid]["state"],
             "problem": None if restricted else by_id[vid]["problem"],
             "record_changed": by_id[vid]["record_changed"],
             "terms_changed": False if restricted else by_id[vid].get("terms_changed", False),
             "count": len(by_id[vid]["observations"]), **times(by_id[vid])} for vid in order]


def _timeline(vintages: list[dict], summaries: list[dict], broken: bool, restricted: bool) -> list[dict]:
    """What was held when, oldest first. A refused or unverifiable vintage carries its own stored problem, verbatim;
    a stored one, and every restricted one, carries none (a restricted family never carries a terms flag either)."""
    if broken:
        return []
    extra = {item["vintage_id"]: item for item in summaries}
    keep = ("label", "kind", "server_last_modified", "provider_prepared", "server_last_modified_note",
            "provider_prepared_note", "record_changed", "terms_changed")
    return [{**entry, **{key: extra[entry["vintage_id"]][key] for key in keep},
             "problem": None if restricted or entry["state"] not in ("refused", "unverifiable")
             else extra[entry["vintage_id"]]["problem"]}
            for entry in data_hub_series.timeline(vintages)]


def _span(series: dict, vintages: list[dict], now: datetime) -> list[str]:
    periods = [period for v in vintages if v["state"] == "stored" for period, _ in v["observations"]]
    starts = [v["window"][0] for v in vintages if v.get("window")]
    start = min(periods) if periods else min(starts) if starts else None
    if start is None:
        return []
    today = new_york_date(now)
    end = today.isoformat()[:7] if series["frequency"] == "monthly" else today.isoformat()
    return data_hub_series.expected_periods(series["frequency"], start, end)


def _periods(series: dict, got: dict, calendars: dict, now: datetime) -> dict:
    counts = dict.fromkeys(data_hub_series.CONDITIONS, 0)
    if got["state"] == "unverifiable":  # one item about the whole series, counted once
        counts["unverifiable"] = 1
        return {"counts": counts, "items": [{"period": None, "condition": "unverifiable",
                                             "detail": {"problem": got["problem"]}}]}
    span = _span(series, got["vintages"], now)
    named = {}
    if span and series["frequency"] != "monthly" and series["calendars"]:  # one library pass over the whole span
        named = data_hub_catalog.closures_between(calendars, series["calendars"], date.fromisoformat(span[0]),
                                                  date.fromisoformat(span[-1]))
    closure = lambda period: named.get(date.fromisoformat(period)) if named else None  # noqa: E731
    found = data_hub_series.conditions(got["vintages"], span, closure) if got["vintages"] else {}
    items = []
    for period, entry in found.items():
        counts[entry["condition"]] += 1
        if entry["condition"] == "held":
            continue
        detail = entry["detail"]
        if entry["condition"] == "provider_null" and closure(period):
            detail = {**detail, "closure": closure(period)}
        items.append({"period": period, "condition": entry["condition"], "detail": detail})
    return {"counts": counts, "items": items}


def _find(vintages: list[dict], vintage_id: str, hub_id: str) -> dict:
    for vintage in vintages:
        if vintage["vintage_id"] == vintage_id:
            return vintage
    raise VintageUnknown(vintage_id, hub_id)


def _selected(vintages: list[dict], vintage: str | None, hub_id: str) -> dict | None:
    if vintage is not None:
        return _find(vintages, vintage, hub_id)
    stored = [v for v in vintages if v["state"] == "stored"]
    ordered = [entry["vintage_id"] for entry in data_hub_series.timeline(stored)]
    return _find(stored, ordered[-1], hub_id) if ordered else None


def _observations(got: dict, selected: dict | None, vintage: str | None) -> list[dict]:
    """The selected vintage's own values. A CBS vintage is one month, so with none chosen the series' newest figure of
    each month is given instead."""
    if selected is None:
        return []
    if vintage is None and selected["kind"] == "cbs_version":
        newest = {}
        for entry in data_hub_series.timeline([v for v in got["vintages"] if v["state"] == "stored"]):
            for period, value in next(v for v in got["vintages"] if v["vintage_id"] == entry["vintage_id"])["observations"]:
                newest[period] = value
        return [{"period": period, "value": newest[period]} for period in sorted(newest)]
    return [{"period": period, "value": value} for period, value in selected["observations"]]


def _basis(selected: dict | None, vintage: str | None) -> str:
    """What the observations are: one stored vintage, or (CBS, none chosen) each month's newest version."""
    return "newest_version_per_period" if selected is not None and vintage is None \
        and selected["kind"] == "cbs_version" else "selected_vintage"


def _compared(vintages: list[dict], selected: dict | None, revisions: dict | None) -> list[dict]:
    """The compared vintage's own observations, exactly as held: the other vintage of the revisions pair. None when no
    comparison resolves (no pair, a pair the selected vintage is not in, or the CBS composite, which has no single
    selected vintage)."""
    if selected is None or revisions is None or selected["vintage_id"] not in (revisions["older"], revisions["newer"]):
        return []
    other = revisions["older"] if revisions["newer"] == selected["vintage_id"] else revisions["newer"]
    if other == selected["vintage_id"]:
        return []
    return [{"period": period, "value": value} for period, value in _find(vintages, other, "")["observations"]]


def _one_month(held: list[dict], selected: dict | None, vintage: str | None) -> list[dict]:
    """CBS: the stored versions of one month: the chosen version's month, else the newest month with two versions."""
    stored = [v for v in held if v["state"] == "stored"]
    if vintage is not None:
        return [v for v in stored if v["window"] == selected["window"]]
    months: dict[str, int] = {}
    for version in stored:
        months[version["window"][0]] = months.get(version["window"][0], 0) + 1
    revised = sorted(month for month, versions in months.items() if versions > 1)
    return [v for v in stored if v["window"][0] == revised[-1]] if revised else []


def _revisions(vintages: list[dict], selected: dict | None, vintage: str | None, against: str | None,
               hub_id: str) -> dict | None:
    if against is not None:
        other = _find(vintages, against, hub_id)
        if selected is None:
            return None
        order = [entry["vintage_id"] for entry in data_hub_series.timeline(vintages)]
        first, second = sorted((selected, other), key=lambda v: order.index(v["vintage_id"]))
        return data_hub_series.revisions(first, second)
    held = vintages if vintage is None else data_hub_series.held_by(vintages, instant(selected["retrieved_at"]))
    if any(v["kind"] == "cbs_version" for v in held):
        held = _one_month(held, selected, vintage)
    pair = data_hub_series.default_pair(held)
    if pair is None:
        return None
    return data_hub_series.revisions(_find(vintages, pair[1], hub_id), _find(vintages, pair[0], hub_id))


def _citations(source_id: str, uses: UseFolders) -> list[dict]:
    try:
        return data_hub_uses.citations(source_id, uses)
    except Exception as failure:  # noqa: BLE001 - one citation names the failure; the page still opens
        return [{"kind": "unreadable", "record": "citations", "version": None, "vintage_id": None,
                 "note": str(failure) or type(failure).__name__}]


def series_view(hub_id: str, catalog_dir: Path, folders: Folders, uses: UseFolders, now: datetime,
                vintage: str | None = None, against: str | None = None) -> dict:
    found = data_hub_catalog.load_catalog(catalog_dir)
    series = found["series"].get(hub_id)
    if series is None:
        raise SeriesUnknown(hub_id)
    family = next(f for f in found["families"] if f["id"] == series["family"])
    calendars = data_hub_catalog.load_calendars(catalog_dir)
    got = read(family, series, folders, now=now)
    rules = desk_freshness.load_rules()
    args = (hub_id, family, series, calendars, uses, now, vintage, against, rules)
    try:
        return _build(got, *args)
    except data_hub_catalog.CatalogRefused:
        raise
    except ValueError as refusal:  # the engine's own sentence: this series only reads unverifiable
        return _build(unverifiable(got, str(refusal)), *args)


def _build(got: dict, hub_id: str, family: dict, series: dict, calendars: dict, uses: UseFolders, now: datetime,
           vintage: str | None, against: str | None, rules: dict) -> dict:
    got, stated = summarise(family, series, got, rules, now)
    restricted, broken = is_restricted(family), got["state"] == "unverifiable"
    vintages = got["vintages"]
    selected = None if restricted or broken else _selected(vintages, vintage, hub_id)
    for wanted in (vintage, against):
        if wanted is not None and not broken:
            _find(vintages, wanted, hub_id)
    hidden = restricted or broken
    revisions = None if hidden else _revisions(vintages, selected, vintage, against, hub_id)
    composite = _basis(selected, vintage) == "newest_version_per_period"
    refresh = [] if restricted else family["refresh"]
    if family["reader"] == "cbs-cpi":
        # A command without --series acts on the general index only, even on a component page.
        suffixes = ("--series " + series["source_id"], "--series all")
        refresh = [entry for entry in refresh if entry["command"].endswith(suffixes)]
    static = data_hub_uses.static_uses(series)
    summaries = _summaries(vintages, broken, restricted)
    header = {"hub_id": hub_id, "source_id": series["source_id"], "observable_id": series.get("observable_id"),
              "label": series["label"], "unit": series["unit"], "frequency": series["frequency"],
              "family_id": family["id"], "family_title": family["title"], **stated}
    return {
        "view_version": VIEW_VERSION, "hub_id": hub_id, "header": header,
        **({"next_release": got["extras"].get("next_release")} if family["reader"] == "cbs-cpi" else {}),
        "about": {**series["about"], "label": series["label"]},
        "use_classes": family["use_classes"], "restriction": family.get("restriction"),
        "vintages": summaries,
        "selected": None if selected is None else next(s for s in summaries if s["vintage_id"] == selected["vintage_id"]),
        "observations": [] if restricted or broken else _observations(got, selected, vintage),
        "observations_basis": _basis(selected, vintage),
        "compared_observations": [] if hidden or composite else _compared(vintages, selected, revisions),
        "first_held": {} if restricted or broken else got["first_held"],
        "timeline": _timeline(vintages, summaries, broken, restricted),
        "revisions": revisions,
        "periods": None if restricted else _periods(series, got, calendars, now),
        "refresh": refresh,
        "uses": static["used_by"], "plumbing": static["plumbing"],
        "citations": _citations(series["source_id"], uses),
    }
