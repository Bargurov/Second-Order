"""What was held for an EIA weekly expectation round (the evidence before entry, the first loads and the held-set
check). Pure functions of one `load_weekly` reply (fuels_weekly_snapshots.load_weekly) and the weekly source record's
entry for the series; nothing here reads a file or fetches.

`held_panel` is what the round page's panel shows: the latest week with a value in the newest verified snapshot that
requested the series, with the change and the five-year range in that same snapshot, computed as the round's figure
computes them. `snapshot_ids` lists every verified snapshot held, oldest first. `evidence` joins the two with their
digest (`evidence_sha256`, the canonical JSON's SHA-256), so a saved note can say what was held. `first_loaded` gives
the first time each week was listed. `set_check` says whether the snapshots held now, as of a saving time, are the ones
a saved note listed. `held_when_saved` joins them for the expectation of record: the panel as the note recorded it
(0.2) or as the snapshots retrieved by the saving time give it (0.1, only when the set check passes), and the weeks of
the figure's change and range that were first loaded after the saving time. A value in the panel is JSON-native text,
never a Fraction or a date.
"""
from datetime import date, datetime
import hashlib
import json

from . import fuels_snapshots, fuels_standing, fuels_weekly_snapshots
from .fuels_view import _state_of
from .fuels_weekly_range import five_year_range
from .fuels_weekly_snapshots import NO_FILE_FOR_SERIES
from .fuels_weekly_view import WEEK, _change, _text

SHOWN_FIELDS = ("state", "problem", "snapshot_id", "retrieved_at", "week", "value", "previous", "change",
                "change_problem", "range")
NO_VALUE_HELD = "No week of this series is held with a value."
SET_STORE = "the weekly snapshots do not verify now: {problem}"
SET_TIME = "a weekly snapshot's retrieval time is not recorded"
SET_DIFFERS = "the snapshots retrieved by the saving time are not the ones the note lists"
SET_DIFFERS_01 = ("the snapshots retrieved by the saving time do not match the count and the newest snapshot the note "
                  "recorded")


def rows(snapshot: dict, series_id: str) -> dict:
    """The weeks the snapshot's observations list for the series, each with its value (None for EIA's null), whatever
    the entry's state; none when the snapshot holds no readable entry for it."""
    try:
        return fuels_snapshots.values(snapshot["series"][series_id])
    except (KeyError, TypeError, ValueError):
        return {}


def entry_state(loaded: dict, record: dict | None, snapshot: dict, series_id: str) -> tuple[str, str | None]:
    """The weekly view's state of the series in one snapshot: verified, missing, refused or terms_changed."""
    series = snapshot.get("series")
    entry = series.get(series_id) if isinstance(series, dict) else None
    return _state_of(loaded, record, entry, snapshot.get("provider"))


def _panel(state: str, problem: str | None = None, snapshot: dict | None = None, **found) -> dict:
    shown = dict.fromkeys(SHOWN_FIELDS)
    shown.update(state=state, problem=problem, **found)
    if snapshot is not None:
        shown.update(snapshot_id=snapshot["snapshot_id"], retrieved_at=snapshot.get("retrieved_at"))
    return shown


def held_panel(loaded: dict, record: dict | None, series_id: str) -> dict:
    """What the panel shows (SHOWN_FIELDS): state "none" with the sentence of why nothing is held (no store, no file
    for the series, no week with a value), "withheld" when the newest snapshot that requested the series does not
    verify the entry (its id, time and the weekly view's sentence only), or "shown"."""
    if loaded["state"] != "verified" or not loaded["snapshots"]:
        return _panel("none", loaded["problem"])
    newest = fuels_weekly_snapshots.newest_for(loaded["snapshots"], series_id)
    if newest is None:
        return _panel("none", NO_FILE_FOR_SERIES)
    state, problem = entry_state(loaded, record, newest, series_id)
    if state != "verified":
        return _panel("withheld", problem, newest)
    held = rows(newest, series_id)
    valued = {day: value for day, value in held.items() if value is not None}
    if not valued:
        return _panel("none", NO_VALUE_HELD)
    week = max(valued)
    previous = week - WEEK
    change, why = _change(held, week, record["kind"])
    return _panel("shown", None, newest, week=week.isoformat(), value=_text(valued[week]),
                  previous={"week": previous.isoformat(), "value": _text(held[previous])} if previous in held else None,
                  change=change, change_problem=why,
                  range=five_year_range(held, week, valued[week]) if record["range"] else None)


def snapshot_ids(loaded: dict) -> list[str]:
    """Every verified weekly snapshot id held, oldest first; none when the store is missing or does not verify."""
    return [snapshot["snapshot_id"] for snapshot in loaded["snapshots"]] if loaded["state"] == "verified" else []


def evidence_sha256(shown: dict, snapshot_ids: list[str]) -> str:
    """The SHA-256 (hex) of the canonical JSON of the panel and the ids: sorted keys, no spaces, UTF-8."""
    text = json.dumps({"shown": shown, "snapshot_ids": snapshot_ids}, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def evidence(loaded: dict, record: dict | None, series_id: str) -> dict:
    """The panel, the ids and their digest, from one load."""
    shown, ids = held_panel(loaded, record, series_id), snapshot_ids(loaded)
    return {"shown": shown, "snapshot_ids": ids, "sha256": evidence_sha256(shown, ids)}


def _moment(value: object) -> datetime | None:
    """A retrieval time as this code writes one: an ISO date and time with its offset; else None."""
    try:
        moment = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return moment if moment.tzinfo is not None else None


def first_loaded(loaded: dict, series_id: str) -> dict[str, str]:
    """For each week any verified snapshot lists (a null and any entry state counted), the earliest retrieval time as
    stored. A snapshot without a usable retrieval time lists no first load."""
    first: dict[str, tuple[datetime, str]] = {}
    for snapshot in loaded["snapshots"] if loaded["state"] == "verified" else []:
        moment = _moment(snapshot.get("retrieved_at"))
        if moment is None:
            continue
        for day in rows(snapshot, series_id):
            if day.isoformat() not in first or moment < first[day.isoformat()][0]:
                first[day.isoformat()] = (moment, snapshot["retrieved_at"])
    return {day: stored for day, (_, stored) in first.items()}


def set_check(loaded: dict, basis: dict, saved_at: str, series_id: str) -> dict:
    """Whether the verified snapshots retrieved at or before `saved_at` are the ones the note's basis recorded:
    under 0.2 (`snapshot_ids` in the basis) their ids equal the listed ids in order; under 0.1 their count equals
    `data.snapshots_checked` and the newest that requested the series is `data.newest_snapshot_id`. A store that does
    not verify now, or a snapshot without a retrieval time, cannot be confirmed; a missing store matches an empty
    record."""
    if loaded["state"] not in ("verified", "missing"):
        return {"state": "cannot_confirm", "problem": SET_STORE.format(problem=loaded["problem"])}
    snapshots = loaded["snapshots"]
    if any(_moment(snapshot.get("retrieved_at")) is None for snapshot in snapshots):
        return {"state": "cannot_confirm", "problem": SET_TIME}
    saved = datetime.fromisoformat(saved_at)
    held = [snapshot for snapshot in snapshots if datetime.fromisoformat(snapshot["retrieved_at"]) <= saved]
    if "snapshot_ids" in basis:
        matches, why = [snapshot["snapshot_id"] for snapshot in held] == basis["snapshot_ids"], SET_DIFFERS
    else:
        newest = fuels_weekly_snapshots.newest_for(held, series_id)
        data = basis["data"]  # a 0.1 note's data block holds the count and the newest snapshot it saw
        matches = (len(held) == data["snapshots_checked"]
                   and (newest["snapshot_id"] if newest else None) == data["newest_snapshot_id"])
        why = SET_DIFFERS_01
    return {"state": "matches", "problem": None} if matches else {"state": "cannot_confirm", "problem": why}


def _retrievals(loaded: dict) -> dict[str, str | None]:
    """Each verified snapshot id held, with its retrieval time as stored."""
    return {snapshot["snapshot_id"]: snapshot.get("retrieved_at")
            for snapshot in (loaded["snapshots"] if loaded["state"] == "verified" else [])}


def _after(loaded: dict, saved_at: str, figure: dict, series_id: str, standing: dict | None) -> dict:
    """The weeks of the figure's change and range first loaded after `saved_at`, each with its first load and, when
    the standing file is read, its rule time. Computed only after a set check that passed."""
    first, saved = first_loaded(loaded, series_id), datetime.fromisoformat(saved_at)
    previous = figure["previous"]["week"] if figure["state"] == "value" and figure["previous"] else None
    candidates = {previous} if previous else set()
    if figure["state"] == "value" and figure["range"]:
        candidates |= {item["week"] for item in figure["range"]["weeks"] if item["held"]}
    later = sorted(day for day in candidates if day in first and datetime.fromisoformat(first[day]) > saved)
    weeks = [{"week": day, "first_loaded": first[day],
              "rule_time": None if standing is None
              else fuels_standing.rule_time(standing, date.fromisoformat(day)).isoformat()} for day in later]
    return {"state": "computed", "problem": None, "weeks": weeks,
            "change_from_later": (previous in later) if figure["state"] == "value" else None}


def held_when_saved(loaded: dict, record: dict | None, series_id: str, note: dict, figure: dict,
                    standing: dict | None) -> dict:
    """What was held when the expectation of record was saved: {"set", "shown", "shown_from", "snapshots",
    "loaded_after"}. Under 0.2 `shown` is the note's own panel ("record") and `snapshots` its ids with their retrieval
    times while still held; under 0.1 `shown` is the panel recomputed on the snapshots retrieved by the saving time
    ("recomputed"), only when the set check passes, else none of it. The loaded-after marks are withheld, with the
    set's reason, unless the check passes."""
    basis, saved_at = note["basis"], note["saved_at"]
    check = set_check(loaded, basis, saved_at, series_id)
    passes = check["state"] == "matches"
    times = _retrievals(loaded)
    if "snapshot_ids" in basis:
        shown, shown_from = basis["shown"], "record"
        listed = [{"snapshot_id": one, "retrieved_at": times.get(one)} for one in basis["snapshot_ids"]]
    elif passes:
        saved = datetime.fromisoformat(saved_at)
        held = [one for one in loaded["snapshots"] if datetime.fromisoformat(one["retrieved_at"]) <= saved]
        # Nothing was held by the saving time: the panel reads as over a missing store, with the store's own sentence.
        then = {**loaded, "snapshots": held} if held else {**loaded, "state": "missing", "snapshots": [],
                                                           "problem": fuels_weekly_snapshots.WEEKLY_MISSING}
        shown, shown_from = held_panel(then, record, series_id), "recomputed"
        listed = [{"snapshot_id": one["snapshot_id"], "retrieved_at": one["retrieved_at"]} for one in held]
    else:
        shown, shown_from, listed = None, None, []
    after = (_after(loaded, saved_at, figure, series_id, standing) if passes else
             {"state": "withheld", "problem": check["problem"], "weeks": [], "change_from_later": None})
    return {"set": check, "shown": shown, "shown_from": shown_from, "snapshots": listed, "loaded_after": after}
