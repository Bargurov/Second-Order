"""The weekly supply view (fuels-weekly-view-0.3): one read that joins the committed weekly source record and the
verified weekly snapshots. Reads never fetch; this module takes the snapshots from fuels_weekly_snapshots and imports no
importer and no network client.

Each series is read from the newest file that requested it (fuels_weekly_snapshots.newest_for): a full refresh's file
speaks for every series, a one-series file (`fuels refresh --weekly-only --series ID`) for its own alone. Each row names
that file (`snapshot`: id, retrieval time and day, whether it was requested alone, and its source: "api", or
"history_file" for a file read from EIA's history file with `--history-file`), and its attribution and its
"behind" count from that file's retrieval day. The top-level `snapshot` is the store's state and its newest file.

Rules (SPEC): a snapshot set that is not verified withholds every value; a refused series, or one whose committed terms
changed after the snapshot, is withheld. The latest week is the last row held, null included, and never falls back to an
earlier one. A change needs both weeks held with values, seven days apart. A history is never padded. The week ending
is the one most visible series share. No publication date is known, so none is given.
"""
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

from . import fuels_snapshots, fuels_view, fuels_weekly_snapshots
from .fuels_crack import exact_text
from .fuels_weekly_range import _long_date, five_year_range
from .fuels_weekly_sources import (KINDS, PAGES, PAGE_ROLES, RANGE_ROLES, ROLES, UNITS, VISIBLE, load_weekly_sources,
                                   weekly_attribution)

VIEW_VERSION = "fuels-weekly-view-0.3"
BEHIND_DAYS = 13  # a week ended more than this long before the retrieval day: a release was missed
HISTORY_WEEKS = 52
WEEK = timedelta(days=7)
CAPACITY_UNAVAILABLE = "The capacity comparison is not available: "
UTILIZATION_NO_CHANGE = "utilization has no change for the week. "


def _not_held(day: date) -> str:
    return f"No figure is held for the week ending {_long_date(day)}."


def _null(day: date) -> str:
    return f"EIA gave no value for the week ending {_long_date(day)}."


def _why_missing(values: dict, day: date) -> str | None:
    """Why the figure for `day` cannot be used: not held, or null; None when it has a value."""
    if day not in values:
        return _not_held(day)
    return _null(day) if values[day] is None else None


def _text(value: Fraction | None) -> str | None:
    return None if value is None else exact_text(value)


def _change(values: dict, latest: date, kind: str) -> tuple[dict | None, str | None]:
    """The latest figure minus the one seven days earlier, exact; or the reason there is none (None, None when the
    latest week itself has no value: its own problem says so)."""
    if values[latest] is None:
        return None, None
    previous = latest - WEEK
    reason = _why_missing(values, previous)
    if reason:
        return None, reason
    difference = values[latest] - values[previous]
    word = None if kind != "stock" or difference == 0 else "build" if difference > 0 else "draw"
    return {"value": exact_text(difference), "word": word}, None


def _capacity(held: dict, latest: date, util: dict) -> dict:
    """Capacity on utilization's own latest and previous weeks, never on capacity's own latest week. Each week carries
    capacity's own observation (held, and its value), so the reader can check the note even when the weeks lie before
    the 52 weeks of capacity's history. When utilization itself has no change for the week, the comparison is
    unavailable and says whose figure is missing. A capacity series that is not verified holds no figure, so the reason
    is that no figure is held."""
    weeks = [latest - WEEK, latest]
    reason = next((r for r in (_why_missing(held, day) for day in weeks) if r), None)
    if util["change"] is None:
        reason = UTILIZATION_NO_CHANGE + (util["change_problem"] or util["latest_problem"] or "")
    out = {"state": "unavailable",
           "weeks": [{"week": day.isoformat(), "held": day in held, "value": _text(held.get(day))} for day in weeks],
           "change": None, "problem": None if reason is None else CAPACITY_UNAVAILABLE + reason}
    if reason is None:
        difference = held[latest] - held[weeks[0]]
        out |= {"state": "changed" if difference else "unchanged", "change": _text(difference) if difference else None}
    return out


def _empty(record: dict, role: str, state: str, problem: str | None) -> dict:
    return {"series_id": record["series_id"], "role": role, "label": record["label"], "unit": UNITS[role],
            "kind": KINDS[role], "visible": role in VISIBLE, "has_range": role in RANGE_ROLES, "state": state,
            "problem": problem, "url": record["url"], "attribution": weekly_attribution(record, None),
            "published_on": None, "latest": None, "latest_problem": None, "previous": None, "change": None,
            "change_problem": None, "behind": None, "history": [], "range": None, "capacity": None, "snapshot": None}


def _file_of(snapshot: dict) -> dict:
    """The file a row is read from: its id, retrieval time and day, whether it requested this series alone, and whether
    it was read from EIA's API or from EIA's history file."""
    listed = fuels_weekly_snapshots.requested(snapshot)
    return {"id": snapshot["snapshot_id"], "retrieved_at": snapshot["retrieved_at"],
            "retrieved_on": fuels_snapshots.retrieved_on(snapshot), "alone": listed is not None and len(listed) == 1,
            "source": "history_file" if fuels_weekly_snapshots.source_file(snapshot) else "api"}


def _series_row(record: dict, state: str, problem: str | None, values: dict, snapshot: dict | None) -> dict:
    role = record["role"]
    if state == "verified" and not values:
        state, problem = "missing", "The snapshot holds no row for this series."
    row = _empty(record, role, state, problem)
    if snapshot is not None:
        row["snapshot"] = _file_of(snapshot)
    if state != "verified":
        return row
    retrieved = date.fromisoformat(fuels_snapshots.retrieved_on(snapshot))
    latest = max(values)
    change, why = _change(values, latest, KINDS[role])
    previous = latest - WEEK
    cutoff = latest - WEEK * HISTORY_WEEKS
    row.update(
        attribution=weekly_attribution(record, retrieved),
        latest={"week": latest.isoformat(), "value": _text(values[latest])},
        latest_problem=_null(latest) if values[latest] is None else None,
        previous={"week": previous.isoformat(), "value": _text(values[previous])} if previous in values else None,
        change=change, change_problem=why,
        behind={"days": (retrieved - latest).days} if (retrieved - latest).days > BEHIND_DAYS else None,
        history=[[day.isoformat(), _text(value)] for day, value in sorted(values.items()) if day > cutoff])
    if role in RANGE_ROLES and values[latest] is not None:
        row["range"] = five_year_range(values, latest, values[latest])
    return row


def _week_ending(rows: list[dict]) -> str | None:
    """The latest week most visible verified series share; the later week on a tie."""
    weeks = [row["latest"]["week"] for row in rows if row["visible"] and row["latest"]]
    return max(weeks, key=lambda week: (weeks.count(week), week), default=None)


def view(content: Path, weekly: Path | None, synthetic: bool = False) -> dict:
    """The whole reply. It carries ``"synthetic": true`` when the review server says its world is SYNTHETIC or the shown
    snapshot came from the test fake; otherwise the key is absent."""
    sources, sha = load_weekly_sources(content)
    loaded = fuels_weekly_snapshots.load_weekly(weekly)
    verified = loaded["state"] == "verified" and bool(loaded["snapshots"])
    latest = loaded["snapshots"][-1] if verified else None
    rows, held = [], {}
    for record in (entry for entry in sources["series"] if entry["role"] in PAGE_ROLES):
        own = fuels_weekly_snapshots.newest_for(loaded["snapshots"], record["series_id"]) if verified else None
        if verified and own is None:
            state, problem, entry = "missing", fuels_weekly_snapshots.NO_FILE_FOR_SERIES, None
        else:
            entry = own["series"].get(record["series_id"]) if own else None
            state, problem = fuels_view._state_of(loaded, record, entry,
                                                  own.get("provider") if own else fuels_view.PROVIDER)
        synthetic = synthetic or fuels_view._made_up(own)
        held[record["role"]] = fuels_snapshots.values(entry) if state == "verified" else {}
        rows.append(_series_row(record, state, problem, held[record["role"]], own))
    util = next(row for row in rows if row["role"] == "utilization")
    if util["latest"]:
        util["capacity"] = _capacity(held["capacity"], date.fromisoformat(util["latest"]["week"]), util)
    snapshot = {"state": loaded["state"], "problem": loaded["problem"], "id": None, "retrieved_at": None,
                "retrieved_on": None, "adapter_version": None}
    if latest:
        snapshot |= {"id": latest["snapshot_id"], "retrieved_at": latest["retrieved_at"],
                     "retrieved_on": fuels_snapshots.retrieved_on(latest), "adapter_version": latest["adapter_version"]}
    return {"view_version": VIEW_VERSION, "provider_called": False, **({"synthetic": True} if synthetic else {}),
            "frequency": "weekly", "credit": sources["credit"], "terms": sources["terms"],
            "sources": {"version": sources["sources_version"], "sha256": sha}, "snapshot": snapshot,
            "week_ending": _week_ending(rows), "series": rows}
