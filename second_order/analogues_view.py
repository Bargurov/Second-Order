"""The analogue report as a page reads it (plan Task 5): the long history, the frozen method and the weekly snapshots,
from local files only. A read never fetches, never writes and never fills a week in.

The report is the engine's own (analogues_report.analyse), passed through unchanged: its cross-check availability, its
shared-input counts and its lanes are not reinterpreted here. Beside it, under the versioned `input_detail`, the view
lists the exact input dates of the target's state and of each episode's (analogues_state.inputs_of_state): the report's
contract stays as it is, and a reader can check every shared-input count date by date. `stored` lists the reports
stored for the series and week (analogues_records), each labelled current or earlier, when the live report runs. A
stored record that does not verify withholds the stored list only (`stored_problem` names it); the live report
stands. Nothing here writes.
"""
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from . import fuels_snapshots, fuels_weekly_snapshots
from .analogues_method import SERIES_ID, AnaloguesRefused, load_method
from .analogues_records import method_sha256, stored_for
from .analogues_report import NOT_FROZEN, analyse, check_words
from .analogues_state import FEATURES, WEEK, day_text, gap_table, inputs_of_state, pp
from .fuels_weekly_long import load_long

VIEW_VERSION = "analogues-view-0.1"
INPUTS_VERSION = "analogue-inputs-0.1"
SERIES_WORDS = "EIA weekly U.S. ending stocks of distillate fuel oil"
LONG_COMMAND = f"python -m second_order fuels long-history --series {SERIES_ID}"
CALIBRATE_COMMAND = f"python -m second_order analogues calibrate --series {SERIES_ID}"
REFRESH_COMMAND = f"python -m second_order fuels refresh --weekly-only --series {SERIES_ID} --history-file"
NEAR_RELEASE_DAYS = 14  # a first load later than this after the week is reconstruction, not "held at the time"
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
INPUTS_NOTE = ("dates: the exact weeks each state reads (inputs_of_state; dates only, no value). common_with_target: "
               "the weeks an episode's state and the target's state both read, the shared observations. "
               "path_through_target_inputs and path_through_target_path: weeks on the episode's shown path that the "
               "target's state reads, or that lie on the target's own path: overlapping periods, not shared inputs.")


@dataclass(frozen=True)
class AnaloguesFolders:
    weekly: Path | None  # the weekly snapshot folder; the long histories are its sibling `weekly-long`
    method: Path
    records: Path | None  # None in a read-only test app. A read never creates the folder.


def known(series_id: str) -> None:
    if series_id != SERIES_ID:
        raise AnaloguesRefused(404, f"no analogue engine for the series {series_id}: only {SERIES_ID} has one")


def rows(snapshot: dict, series_id: str) -> dict:
    """The weeks a snapshot lists for the series, each with its value (None for EIA's null); none if unreadable."""
    try:
        return fuels_snapshots.values(snapshot["series"][series_id])
    except (KeyError, TypeError, ValueError):
        return {}


def _moment(value: object) -> datetime | None:
    try:
        moment = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return moment if moment.tzinfo is not None else None


def first_held(loaded: dict, series_id: str, week: date) -> dict | None:
    """{"value", "held_at"}: the week's value in the snapshot that first listed it, when that load was at most
    NEAR_RELEASE_DAYS after the week (by the stored time's own date). None otherwise, and for EIA's null: a week first
    loaded long after it ended is reconstruction, like every past state.

    The first load follows fuels_round_held.first_loaded exactly (the earliest usable retrieval time; the first of a
    tie), computed here because that module's imports load httpx, which a read route never loads.
    """
    first = None
    for snapshot in loaded["snapshots"] if loaded.get("state") == "verified" else []:
        moment, listed = _moment(snapshot.get("retrieved_at")), rows(snapshot, series_id)
        if moment is not None and week in listed and (first is None or moment < first[0]):
            first = (moment, snapshot["retrieved_at"], listed[week])
    if first is None or first[2] is None or (first[0].date() - week).days > NEAR_RELEASE_DAYS:
        return None
    return {"value": first[2], "held_at": first[1]}


def input_detail(target: date, weeks: list[date], method: dict) -> dict:
    """The exact input dates of the target's state and of each episode's, and, kept apart from them, the weeks an
    episode's shown path (-path_before to +path_after) shares with the target's inputs or with its own path."""
    def iso(days) -> list[str]:
        return [day.isoformat() for day in sorted(days)]
    theirs = inputs_of_state(target)
    target_path = {target + k * WEEK for k in range(-method["path_before"], 1)}
    episodes = []
    for week in weeks:
        own = inputs_of_state(week)
        shown = {week + k * WEEK for k in range(-method["path_before"], method["path_after"] + 1)}
        episodes.append({"week": week.isoformat(), "dates": iso(own["all"]),
                         "by_feature": {name: iso(own[name]) for name in FEATURES},
                         "common_with_target": iso(own["all"] & theirs["all"]),
                         "path_through_target_inputs": iso(shown & theirs["all"]),
                         "path_through_target_path": iso(shown & target_path)})
    return {"version": INPUTS_VERSION, "note": INPUTS_NOTE,
            "target": {"week": target.isoformat(), "dates": iso(theirs["all"]),
                       "by_feature": {name: iso(theirs[name]) for name in FEATURES}},
            "episodes": episodes}


def data_of(long: dict) -> dict:
    weeks = sorted(long["values"])
    return {"kind": "EIA", "series_id": SERIES_ID, "long_id": long["long_id"], "retrieved_on": long["retrieved_on"],
            "label": f"{SERIES_WORDS} ({SERIES_ID}), {len(weeks):,} weeks {weeks[0].isoformat()} to "
                     f"{weeks[-1].isoformat()}, long history {long['long_id'][:12]}",
            "vintage": f"EIA's history file as retrieved {long['retrieved_on']}"}


def newer(loaded: dict, last: date) -> dict:
    """How many weeks the newest weekly snapshot of the series lists after the long history's last week (EIA's null
    counted, as a listed week), and the commands that extend the long history: from the newest history file kept, when
    it lists a later week, or after reading the file again. Weekly snapshots that do not verify are named, not
    ignored: the count is then not known."""
    if loaded["state"] != "verified":
        return {"newer_weeks": None, "newer_commands": [], "newer_words": None, "weekly_problem": loaded["problem"]}
    newest = fuels_weekly_snapshots.newest_for(loaded["snapshots"], SERIES_ID)
    count = sum(1 for week in (rows(newest, SERIES_ID) if newest else {}) if week > last)
    if not count:
        return {"newer_weeks": 0, "newer_commands": [], "newer_words": None, "weekly_problem": None}
    files = [item for item in loaded["snapshots"] if fuels_weekly_snapshots.source_file(item) is not None
             and SERIES_ID in fuels_weekly_snapshots.requested(item)]
    kept = bool(files) and any(week > last for week in rows(files[-1], SERIES_ID))
    words = (f"The newest weekly snapshot lists {count:,} {'week' if count == 1 else 'weeks'} after the long history's "
             f"last week, {day_text(last)}; the long history stops at that week. " +
             ("To extend it, a newer history file is already kept: write the long history from it." if kept else
              "To extend it, read EIA's history file again, then write the long history: the two commands in turn."))
    return {"newer_weeks": count, "newer_commands": [LONG_COMMAND] if kept else [REFRESH_COMMAND, LONG_COMMAND],
            "newer_words": check_words([words])[0], "weekly_problem": None}


def view(series_id: str, week: date | None, folders: AnaloguesFolders) -> dict:
    """The page's view of the analogues for `week` (default: the long history's last week). A missing long history,
    a method not frozen and a file that no longer verifies give their state, the problem and, where one step is
    missing, its command; no report runs then. Raises AnaloguesRefused: 404 for another series or a week the long
    history does not hold, 422 for a day that is not a Friday, 503 for a method file not on this machine."""
    known(series_id)
    if week is not None and week.weekday() != 4:
        raise AnaloguesRefused(422, f"the week {week.isoformat()} is a {DAYS[week.weekday()]}, not a Friday: a week "
                                    f"is named by the Friday it ends on")
    out = {"view_version": VIEW_VERSION, "series_id": series_id, "state": None, "problem": None, "command": None,
           "report": None, "gaps": [], "stored": None, "newer_weeks": None, "newer_commands": [], "newer_words": None,
           "weekly_problem": None, "input_detail": None, "stored_problem": None, "method_sha256": None}
    long = load_long(folders.weekly, series_id)
    if long["state"] == "missing":
        return {**out, "state": "long_history_missing", "problem": long["problem"], "command": LONG_COMMAND}
    if long["state"] != "verified" or not long["values"]:
        return {**out, "state": "changed", "problem": long["problem"] or "the long history holds no week"}
    try:
        method_sha = method_sha256(folders.method)  # before it is parsed; the store compares it after
    except OSError:
        method_sha = None  # load_method names the problem
    try:
        method = load_method(folders.method)
    except AnaloguesRefused as exc:
        if exc.status == 503:
            raise
        return {**out, "state": "changed", "problem": str(exc)}  # e.g. a frozen file edited by hand
    if method["status"] != "frozen":
        return {**out, "state": "method_not_frozen", "problem": NOT_FROZEN, "command": CALIBRATE_COMMAND}
    values = long["values"]
    first, last = min(values), max(values)
    target = last if week is None else week
    if target not in values:
        raise AnaloguesRefused(404, f"the long history holds no week ending {day_text(target)}: it runs from "
                                    f"{day_text(first)} to {day_text(last)}")
    loaded = fuels_weekly_snapshots.load_weekly(folders.weekly)
    if loaded["state"] == "verified":
        held = first_held(loaded, series_id, target)
        lane = {target: held} if held else {}
    else:
        lane = None  # no verified weekly snapshot: the first-held value is not part of this report
    report = analyse(values, target, method, data_of(long), lane)
    try:
        if folders.records is None:
            raise AnaloguesRefused(503, "No analogue reports folder is configured. Saving is unavailable.")
        stored, stored_problem = stored_for(series_id, target, folders, report, method_sha), None
    except AnaloguesRefused as exc:
        stored, stored_problem = None, str(exc)
    table = gap_table(values)
    episodes = [date.fromisoformat(item["week"]) for item in report["result"]["episodes"]]
    return {**out, "state": "ready", "report": report, "stored": stored, "stored_problem": stored_problem,
            "method_sha256": method_sha,
            "gaps": [[day.isoformat(), pp(table[day]["A"])] for day in sorted(table)],
            **newer(loaded, last), "input_detail": input_detail(target, episodes, method)}
