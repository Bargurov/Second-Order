"""The fuels adapter of the physical balance: verified weekly snapshots become balance vintages.

This is the one balance module that knows the weekly source record. It reads the loaded snapshot store (the caller
loads it), checks every identity series entry exactly as the Fuels page does (state, terms, provider), and hands
vintages to the commodity-neutral selection in balance_vintages. History files of one release date make as-of sets: from
the file that first completes the identity, each file adds a vintage of its own, so a later re-read never changes an
earlier vintage. It reads no clock and writes nothing.

The definition's context series stay beside the identity. A snapshot vintage keeps the context rows, sources and states
of its own snapshot only, and a history set keeps none, so a later refresh never fills a gap at the first-held cutoff.
Seasons run on the vintages the selection chose, with the reference weeks and the five-year stock-level range of the
Fuels page's weekly range.
"""
from datetime import date, datetime, timedelta

from . import fuels_weekly_snapshots as snapshots
from .balance_definition import BalanceRefused
from .balance_engine import exact
from .balance_season import SEASON_VERSION, context_ranges, four_week_comparison, later_comparison, week_comparison
from .balance_vintages import SELECTION_VERSION, select
from .fuels_view import _state_of
from .fuels_weekly_range import five_year_range, reference_weeks

ADAPTER_VERSION = "balance-fuels-0.1"


def identity_series(definition: dict) -> dict:
    """Role to series id for the stock and the terms of the identity."""
    out = {definition["stock"]["role"]: definition["stock"]["series"]}
    out.update({term["role"]: term["series"] for term in definition["terms"]})
    return out


def _identity_units(definition: dict) -> dict:
    out = {definition["stock"]["role"]: definition["units"]["stock"]}
    out.update({term["role"]: definition["units"]["flow"] for term in definition["terms"]})
    return out


def context_series(definition: dict) -> dict:
    """Role to series id for the context series, which stay outside the identity."""
    return {entry["role"]: entry["series"] for entry in definition["context"]}


def _context_units(definition: dict) -> dict:
    return {entry["role"]: entry["unit"] for entry in definition["context"]}


def _check_record(series: dict, units: dict, known: dict) -> None:
    """Every role's series is in the weekly source record, in the unit the definition gives it."""
    for role, series_id in series.items():
        if series_id not in known:
            raise BalanceRefused(500, f"{role}: expected a series of the weekly source record")
        if known[series_id]["unit"] != units[role]:
            raise BalanceRefused(500, f"{role}: expected the unit {units[role]} of the definition")


def _retrieved(snapshot: dict) -> datetime | None:
    try:
        when = datetime.fromisoformat(snapshot["retrieved_at"])
    except (KeyError, TypeError, ValueError):
        return None
    return when if when.utcoffset() is not None else None


def _rows(entry: dict) -> dict:
    return {day: text for day, text in entry["observations"]}


def _release(snapshot: dict) -> date | None:
    source = snapshots.source_file(snapshot)
    text = None if source is None else source.get("release_date")
    try:
        return None if text is None else date.fromisoformat(text)
    except (TypeError, ValueError):
        return None


def _mixed(table: dict) -> dict | None:
    """The roles' latest observed weeks when they differ (a retrieval across a release), else None."""
    latest = {role: max(rows, default=None) for role, rows in table.items()}
    return latest if len(set(latest.values())) > 1 else None


def _vintage(snapshot: dict, when: datetime, table: dict, release: date | None, mixed, context: dict) -> dict:
    sources = {role: snapshot["snapshot_id"] for role in table}
    return {"id": snapshot["snapshot_id"], "retrieved_at": when, "release_date": release, "table": table,
            "sources": sources, "mixed": mixed, **context}


def _read(loaded: dict, known: dict, snapshot: dict, listed, series_by_role: dict) -> tuple[dict, dict, list]:
    """One snapshot's own series, checked as the Fuels page checks them: the verified rows, the state of each series
    the snapshot speaks for, and an entry for each one not verified."""
    rows, states, skipped = {}, {}, []
    for role, series in series_by_role.items():
        if listed is not None and series not in listed:
            continue
        entry = snapshot["series"].get(series)
        state, reason = _state_of(loaded, known[series], entry, snapshot.get("provider"))
        states[role] = state
        if state == "verified":
            rows[role] = _rows(entry)
        else:
            skipped.append({"snapshot_id": snapshot["snapshot_id"], "role": role, "state": state, "reason": reason})
    return rows, states, skipped


def _history_sets(identity: dict, history: dict) -> list:
    """The as-of vintages of each release date. Its files are walked by retrieval time (then snapshot id), holding the
    newest file of each role so far; from the file that first completes the identity, every file adds one vintage.
    A history set carries no context."""
    vintages = []
    for release in sorted(history):
        held = {}
        for when, snapshot_id, table in sorted(history[release], key=lambda f: (f[0], f[1])):
            held.update({role: (snapshot_id, rows) for role, rows in table.items()})
            if not all(role in held for role in identity):
                continue
            rows = {role: held[role][1] for role in identity}
            vintages.append({"id": f"release-{release.isoformat()}-{snapshot_id}", "retrieved_at": when,
                             "release_date": release, "table": rows,
                             "sources": {role: held[role][0] for role in identity}, "mixed": _mixed(rows),
                             "context": {}, "context_sources": {}, "context_states": {}})
    return vintages


def vintages_from_weekly(definition: dict, sources: dict, loaded: dict) -> dict:
    """The vintages of a loaded weekly store: {"store", "vintages", "skipped", "context_skipped"}; none unless the store
    is verified. The table, `mixed`, `sources` and `skipped` read the identity alone; context failures are apart."""
    identity = identity_series(definition)
    context = context_series(definition)
    known = {entry["series_id"]: entry for entry in sources["series"]}
    _check_record(identity, _identity_units(definition), known)
    _check_record(context, _context_units(definition), known)
    store = {"state": loaded["state"], "problem": loaded["problem"]}
    if loaded["state"] != "verified":
        return {"store": store, "vintages": [], "skipped": [], "context_skipped": []}
    vintages, skipped, context_skipped, history = [], [], [], {}
    for snapshot in loaded["snapshots"]:
        when = _retrieved(snapshot)
        if when is None:
            skipped.append({"snapshot_id": snapshot["snapshot_id"], "role": None, "state": "skipped",
                            "reason": "no usable retrieval time"})
            continue
        listed = snapshots.requested(snapshot)
        table, _, unverified = _read(loaded, known, snapshot, listed, identity)
        skipped.extend(unverified)
        rows, states, unverified = _read(loaded, known, snapshot, listed, context)
        context_skipped.extend(unverified)
        own = {"context": rows, "context_sources": {role: snapshot["snapshot_id"] for role in states},
               "context_states": states}
        if not table:
            continue
        if snapshot["snapshot_version"] == snapshots.SNAPSHOT_VERSION:
            vintages.append(_vintage(snapshot, when, table, None, _mixed(table), own))
            continue
        release = _release(snapshot)
        vintages.append(_vintage(snapshot, when, table, release, None, own))
        if release is not None:
            history.setdefault(release, []).append((when, snapshot["snapshot_id"], table))
    vintages.extend(_history_sets(identity, history))
    return {"store": store, "vintages": vintages, "skipped": skipped, "context_skipped": context_skipped}


def week_balance(definition: dict, sources: dict, loaded: dict, period: date) -> dict:
    """The selection of one period from the loaded weekly store, with the store state and what was skipped."""
    found = vintages_from_weekly(definition, sources, loaded)
    head = {"adapter_version": ADAPTER_VERSION, "store": found["store"], "skipped": found["skipped"]}
    if found["store"]["state"] != "verified":
        return {**head, "selection_version": SELECTION_VERSION, "period": period, "state": "withheld",
                "first_held": None, "later": None, "revisions": [],
                "problems": [{"code": "store", "detail": found["store"]["problem"]}]}
    return {**head, **select(definition, found["vintages"], period)}


def reference_map(weeks: list[date]) -> dict:
    """Each week's reference weeks, matched as the Fuels page's five-year range matches them."""
    return {week: reference_weeks(week) for week in weeks}


def stock_level_range(definition: dict, vintage: dict, period: date) -> dict | None:
    """The Fuels page's five-year range of the stock level, called as it is on this vintage's stock rows; None when
    the level at the period is not held or null. No exclusion window or year set touches it."""
    role = definition["stock"]["role"]
    rows = vintage["table"].get(role) or {}
    if rows.get(period.isoformat()) is None:
        return None
    values = {date.fromisoformat(day): None if text is None else exact(text, f"{vintage['id']} {role} {day}")
              for day, text in rows.items()}
    return five_year_range(values, period, values[period])


def _context_reasons(states: dict, ranges: list) -> list:
    """Each range of a context series this vintage did not verify names that reason instead of its missing rows."""
    for item in ranges:
        role = item["role"]
        if role not in states:
            item["problems"] = [{"code": "not_in_vintage", "role": role}]
        elif states[role] != "verified":
            item["problems"] = [{"code": "not_verified", "role": role, "state": states[role]}]
    return ranges


def vintage_season(definition: dict, vintage: dict, period: date) -> dict:
    """The three comparisons, the context ranges and the stock-level range of one vintage, from its own table and its
    own context only. A context range whose series this vintage does not hold verified is withheld and says why:
    `not_verified` with the series' state, or `not_in_vintage` when the vintage holds no state for it."""
    length = definition["period"]["length_days"]
    references = reference_map([period + timedelta(days=length * step) for step in range(-3, 4)])
    table = vintage["table"]
    week = week_comparison(definition, table, period, references)
    ranges = context_ranges(definition, vintage["context"], period, week)
    context = {"vintage": vintage["id"], "retrieved_at": vintage["retrieved_at"],
               "sources": dict(vintage["context_sources"]), "states": dict(vintage["context_states"]),
               "ranges": _context_reasons(vintage["context_states"], ranges)}
    return {"vintage": vintage["id"], "week": week,
            "four_week": four_week_comparison(definition, table, period, references),
            "later": later_comparison(definition, table, period, references),
            "context": context, "stock_level_range": stock_level_range(definition, vintage, period)}


def week_season(definition: dict, sources: dict, loaded: dict, period: date) -> dict:
    """week_balance's reply unchanged, with the context skipped and the season of each vintage it selected (first held
    and later); both seasons are None when the selection is withheld or the store is not verified."""
    found = vintages_from_weekly(definition, sources, loaded)
    reply = week_balance(definition, sources, loaded, period)
    seasons = {"first_held": None, "later": None}
    if reply["state"] == "selected":
        chosen = {vintage["id"]: vintage for vintage in found["vintages"]}
        seasons = {key: vintage_season(definition, chosen[reply[key]["vintage"]], period) for key in seasons}
    return {**reply, "season_version": SEASON_VERSION, "context_skipped": found["context_skipped"],
            "seasons": seasons}
