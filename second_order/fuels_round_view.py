"""The one read of a round of the expectation trial or the standing round file (fuels-round-view-0.4), and the rounds
group the desk and fuels views carry.

A round comes from the trial file or, when the trial has none with its id, from the standing round file (fuels_standing:
the rounds open now); the reply's `schedule_file` says which ("trial", "standing" or null when the round is in neither)
and its `trial` part describes that file. round_view joins the trial file (fuels_trial), the round ledger
(fuels_round_notes.ROUNDS, verified by follow_ups) and the verified weekly snapshots into one round: its schedule and
moves as the file gives them now, its state (the first rule that applies, below), its thread (every record about the
round, oldest first), the expectation of record (the first note with an expectation, in the ledger's order, so a clock
that went back cannot displace it) and the figure.

The figure (spec section 6): the first held is the earliest verified snapshot listing the week, a null included, its
time always shown with its entry's state under the committed weekly source record; only an entry that verifies there
(the weekly view's state "verified": stored, and its terms the record's) gives its number or EIA's null, and from any
other the value is withheld with the weekly view's sentence and never sent. The figure is the week in the earliest
verified snapshot holding a value whose entry verifies, with the change and the five-year range in that same snapshot
(the weekly view's rules); the revisions follow the values in order: each later snapshot whose entry verifies and
lists a value (a null included) other than the one shown just before it, from that value to its own; and the newest
snapshot when it does not list the week. "The newest snapshot" is always the newest that requested the series
(fuels_weekly_snapshots.newest_for): a one-series file of another series (`fuels refresh --weekly-only --series`) says
nothing about this one. So after an edit of the record, a refresh under the new terms gives the figure
again. A store that does not verify withholds every value; so does a week listed only in entries that do not verify
(the first held's time still shown), and a newest snapshot whose series is refused or whose terms changed while no
snapshot lists the week.

States, first rule that applies: closed (the thread's latest note is closed), not_in_file, planned (the round's
schedule file is proposed), not_held (the file says EIA did not publish it), already_held (before the window's close
and the week held in any form), figure_held, no_value, withheld (the figure's state; before the close only when the
store does not verify, since a refused series or changed terms leave an expectation free to save), expectation_recorded
and open (before the close), postponed (before the expected time), behind (the newest snapshot, retrieved more than
fuels_weekly_view.BEHIND_DAYS days after the week ended, does not list it), waiting. Beside the state: postponed (a move
later than the first scheduled time) and missed (an approved round of the file, not marked not held, whose window
closed with no expectation of record). None is stored. Every read checks again whether a verified snapshot retrieved
at or before a note's saving time lists the week (held_before_saved). The reply carries "synthetic": true when a
snapshot a figure is read from (the first held, the first value, a revision or the one `before_entry` shows) came from
the test fake, as the weekly view does, so test figures are always marked. Each snapshot the figure names carries its `source`: null for
a file read from EIA's API, or, for a file read from EIA's history file (`fuels refresh --weekly-only --series ID
--history-file`, fuels-weekly-snapshot-0.3), the file's address, SHA-256, the server's Last-Modified and the release
date the file states. Publication time is never inferred: `publication` is null, except that when the first value came
from a history file stating a release date and the round's week is that file's newest week of the series, it is that
stated date (no time), judged on that file alone whatever files come later. Reads only local files and imports no
network module: a read never fetches.

fuels-round-view-0.4 adds, to the above: `before_entry`, the evidence the page shows before the owner writes (the panel
of the latest week held with a value, the ids of every verified snapshot held and their server-issued SHA-256,
fuels_round_held.evidence; it replaces `context`, and a note is saved only against its digest); in the expectation of
record `held_when_saved` (fuels_round_held: the panel as the note recorded it, or recomputed for a 0.1 note when the
held set checks, the set check, and the weeks of the figure's change and range first loaded after the saving time) and
`early_release` (the history file's stated release day when it was before the day the window closed and on or before the
day the expectation was saved, all days in New York: then the expectation is not shown as saved before publication);
and at the top `verdict_terms` (what a closing may say now, fuels_round_notes.verdict_terms), `verdict_of_record` (the
first closing of the round, in the ledger's order, whose verdict is not null, with the revisions held after it: for a
value, those retrieved after its saving time; for EIA's null, the first value and every revision after it) and
`later_verdicts` (the closings with a verdict after it). A text-only closing, a release-note-0.1 closing and a closing
of a round with no expectation never take the verdict of record. Nothing counts verdict words.
"""
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

from . import follow_ups, fuels_round_notes, fuels_snapshots, fuels_standing, fuels_trial, fuels_weekly_snapshots
from .fuels_round_held import entry_state as _entry_state, evidence, held_when_saved, rows as _rows
from .fuels_round_notes import ROUNDS, STANDING_UNREADABLE, TRIAL_UNREADABLE
from .fuels_sources import FuelsRefused
from .fuels_view import _made_up
from .fuels_weekly_range import five_year_range
from .fuels_weekly_sources import load_weekly_sources
from .fuels_weekly_view import BEHIND_DAYS, WEEK, _change, _not_held, _null, _text

VIEW_VERSION = "fuels-round-view-0.4"
UNREADABLE = "The rounds could not be read on this machine ({type})"
SERIES_NAMES = {"WDISTUS1": "distillate stocks"}
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
FIGURE_STATES = {"value": "figure_held", "no_value": "no_value", "withheld": "withheld"}


@dataclass(frozen=True)
class RoundFolders:
    """Where a round's read looks: the trial file, the round ledger's folder, the weekly snapshots' folder (None: no
    snapshot), the fuels content folder (the weekly source record, for the series' terms) and the standing round file
    (None: no standing rounds)."""
    trial: Path
    ledger: Path
    weekly: Path | None
    content: Path
    standing: Path | None = None


def _trial(path: Path) -> tuple[dict | None, dict]:
    """The checked trial file and its part of the reply; a file that cannot be read gives None and one sentence."""
    try:
        trial, sha = fuels_trial.load_trial(path)
    except fuels_trial.TrialRefused as error:
        problem = TRIAL_UNREADABLE.format(why=error.message)
    except OSError as error:
        problem = UNREADABLE.format(type=type(error).__name__)
    else:
        return trial, {"state": "ready", "problem": None, "status": trial["status"], "sha256": sha,
                       "schedule_source": trial["schedule_source"]}
    return None, {"state": "unreadable", "problem": problem, "status": None, "sha256": None, "schedule_source": None}


def _standing(path: Path | None, trial: dict | None) -> tuple[dict | None, dict | None]:
    """The checked standing file and its part of the reply; None and None without a path; a file that cannot be read,
    or that does not start after a readable trial's last round, gives None and one sentence."""
    if path is None:
        return None, None
    try:
        standing, sha = fuels_standing.load_standing(path)
        if trial is not None:
            fuels_standing.check_after_trial(standing, trial)
    except fuels_trial.TrialRefused as error:
        problem = STANDING_UNREADABLE.format(why=error.message)
    except OSError as error:
        problem = STANDING_UNREADABLE.format(why=type(error).__name__)
    else:
        return standing, {"state": "ready", "problem": None, "status": standing["status"], "sha256": sha,
                          "schedule_source": standing["schedule_source"]}
    return None, {"state": "unreadable", "problem": problem, "status": None, "sha256": None, "schedule_source": None}


def _world(folders: RoundFolders) -> dict:
    """Everything a round's read joins, each read once. Raises FuelsRefused when the weekly source record cannot be
    read, and OSError when a snapshot cannot be."""
    trial, part = _trial(folders.trial)
    standing, standing_part = _standing(folders.standing, trial)
    records, ledger = follow_ups.ledger_of(folders.ledger, ROUNDS)
    sources, _ = load_weekly_sources(folders.content)
    return {"trial": trial, "trial_part": part, "standing": standing, "standing_part": standing_part,
            "records": records, "ledger": ledger,
            "loaded": fuels_weekly_snapshots.load_weekly(folders.weekly), "series": sources["series"]}


def _source(snapshot: dict) -> dict | None:
    """Where a snapshot was read from: None for EIA's API, else its history file (fuels_weekly_snapshots.source_file):
    the address, SHA-256, the server's Last-Modified and the release date the file states."""
    block = fuels_weekly_snapshots.source_file(snapshot)
    return None if block is None else {"kind": "history_file", "url": block["url"], "sha256": block["sha256"],
                                       "last_modified": block["last_modified"], "release_date": block["release_date"]}


def _seen(snapshot: dict, value) -> dict:
    return {"snapshot_id": snapshot["snapshot_id"], "retrieved_at": snapshot.get("retrieved_at"), "value": _text(value),
            "source": _source(snapshot)}


def _first_held(snapshot: dict, value, checked: tuple[str, str | None]) -> dict:
    """The earliest snapshot listing the week, with its entry's state under the current record (`checked`, as
    _entry_state gives it). Only an entry that verifies gives its number ("value") or EIA's null ("no_value"); from any
    other the number, or the null, is not sent ("withheld")."""
    state, problem = checked
    value_state = "withheld" if state != "verified" else "no_value" if value is None else "value"
    return {"snapshot_id": snapshot["snapshot_id"], "retrieved_at": snapshot.get("retrieved_at"), "state": state,
            "problem": problem, "value_state": value_state, "value": _text(value) if value_state == "value" else None,
            "source": _source(snapshot)}


def _revisions(verified: list[tuple[dict, dict]], week: date, first) -> list[dict]:
    """The revisions after the first value held, in the verified snapshots that follow its own (oldest first): each
    snapshot whose value differs from the value shown last (the first value, or the previous revision), from that
    value to its own; a snapshot repeating the value shown last is none."""
    revisions, shown = [], first
    for snapshot, rows in verified:
        if rows[week] != shown:
            revisions.append({"snapshot_id": snapshot["snapshot_id"], "retrieved_at": snapshot.get("retrieved_at"),
                              "from": _text(shown), "value": _text(rows[week]), "source": _source(snapshot)})
            shown = rows[week]
    return revisions


def _figure(loaded: dict, record: dict | None, series_id: str, week: date) -> dict:
    """The round's figure in the verified snapshots (load_weekly's reply, oldest first); see the module docstring."""
    figure = {"state": "not_held", "problem": _not_held(week), "first_held": None, "first_value": None,
              "previous": None, "change": None, "change_problem": None, "range": None, "revisions": [],
              "newest_without_week": None, "first_null": None}
    if loaded["state"] != "verified":
        return figure | {"state": "withheld" if loaded["state"] == "changed" else "not_held",
                         "problem": loaded["problem"]}
    newest = fuels_weekly_snapshots.newest_for(loaded["snapshots"], series_id)
    if newest is None:  # no file requested the series: nothing of it is held
        return figure
    snapshots = [(snapshot, _rows(snapshot, series_id)) for snapshot in loaded["snapshots"]]
    if week not in _rows(newest, series_id):
        figure["newest_without_week"] = {"snapshot_id": newest["snapshot_id"],
                                         "retrieved_at": newest.get("retrieved_at"), "source": _source(newest)}
    listing = [(snapshot, rows) for snapshot, rows in snapshots if week in rows]
    if not listing:
        state, problem = _entry_state(loaded, record, newest, series_id)
        return figure | ({"state": "withheld", "problem": problem} if state in ("refused", "terms_changed") else {})
    checked = [(snapshot, rows, _entry_state(loaded, record, snapshot, series_id)) for snapshot, rows in listing]
    figure["first_held"] = _first_held(checked[0][0], checked[0][1][week], checked[0][2])
    verified = [(snapshot, rows) for snapshot, rows, (state, _) in checked if state == "verified"]
    if not verified:  # nothing of the series is shown, as on the weekly view, with the first value's reason
        problem = next((why for _, rows, (_, why) in checked if rows[week] is not None), checked[0][2][1])
        return figure | {"state": "withheld", "problem": problem}
    index = next((number for number, (_, rows) in enumerate(verified) if rows[week] is not None), None)
    if index is None:
        first = verified[0][0]
        return figure | {"state": "no_value", "problem": _null(week),
                         "first_null": {"snapshot_id": first["snapshot_id"], "retrieved_at": first.get("retrieved_at")}}
    snapshot, rows = verified[index]
    first, previous = rows[week], week - WEEK
    change, why = _change(rows, week, record["kind"])
    return figure | {
        "state": "value", "problem": None, "first_value": _seen(snapshot, first),
        "previous": {"week": previous.isoformat(), "value": _text(rows[previous])} if previous in rows else None,
        "change": change, "change_problem": why,
        "range": five_year_range(rows, week, first) if record["range"] else None,
        "revisions": _revisions(verified[index + 1:], week, first)}


def _early_release(publication: dict | None, note: dict) -> dict | None:
    """The release-day guard: the stated release day and the window's closing day (both New York dates) when the
    release was before the closing day and on or before the day the note was saved; else None."""
    if publication is None:
        return None
    new_york = ZoneInfo("America/New_York")
    released = date.fromisoformat(publication["date"])
    close = datetime.fromisoformat(note["basis"]["window_close"]).astimezone(new_york).date()
    saved = datetime.fromisoformat(note["saved_at"]).astimezone(new_york).date()
    if released < close and released <= saved:
        return {"release_date": released.isoformat(), "close_day": close.isoformat()}
    return None


def _after(revisions: list[dict], saved_at: str) -> list[dict]:
    """The revisions retrieved after a verdict's saving time, as {snapshot_id, retrieved_at, from, value}."""
    saved = datetime.fromisoformat(saved_at)
    return [{key: one[key] for key in ("snapshot_id", "retrieved_at", "from", "value")} for one in revisions
            if follow_ups._moment(one["retrieved_at"]) and datetime.fromisoformat(one["retrieved_at"]) > saved]


def _brief(closing: dict) -> dict:
    return {"closing_id": closing["note_id"], "word": closing["verdict"]["word"],
            "against": closing["verdict"]["against"], "saved_at": closing["saved_at"]}


def _verdicts(mine: list[dict], figure: dict) -> tuple[dict | None, list[dict]]:
    """The verdict of record (the first closing in the ledger's order whose verdict is not null) and the later ones."""
    judged = [one for one in mine if one["record_kind"] == "closing" and one.get("verdict") is not None]
    if not judged:
        return None, []
    first = judged[0]
    against = first["verdict"]["against"]
    if against["value_state"] == "value":
        later = _after(figure["revisions"], first["saved_at"])
    else:  # EIA's null: the first value that came after it, then every revision after that
        seen = figure["first_value"]
        later = [] if seen is None else _after([{**seen, "from": None}, *figure["revisions"]], first["saved_at"])
    return ({**_brief(first), "revisions_after": later}, [_brief(one) for one in judged[1:]])


def _behind(loaded: dict, series_id: str, week: date) -> bool:
    """Whether the newest snapshot that requested the series, retrieved more than BEHIND_DAYS days after the week ended,
    does not list it."""
    newest = fuels_weekly_snapshots.newest_for(loaded["snapshots"], series_id)
    if newest is None or week in _rows(newest, series_id):
        return False
    try:
        retrieved = date.fromisoformat(fuels_snapshots.retrieved_on(newest))
    except (TypeError, ValueError):
        return False
    return (retrieved - week).days > BEHIND_DAYS


def _publication(loaded: dict, figure: dict, series_id: str, week: date) -> dict | None:
    """The release date a history file states, when the first value came from it and the round's week is that file's
    newest week of the series; otherwise None (the module docstring)."""
    seen = figure["first_value"]
    if seen is None or seen["source"] is None or seen["source"]["release_date"] is None:
        return None
    snapshot = next(one for one in loaded["snapshots"] if one["snapshot_id"] == seen["snapshot_id"])
    rows = _rows(snapshot, series_id)
    return {"date": seen["source"]["release_date"], "source": "history_file"} if rows and max(rows) == week else None


def _held_times(loaded: dict, series_id: str, week: date) -> list[datetime]:
    """The retrieval times of the verified snapshots that list the week."""
    return [datetime.fromisoformat(snapshot["retrieved_at"]) for snapshot in loaded["snapshots"]
            if follow_ups._moment(snapshot.get("retrieved_at")) and week in _rows(snapshot, series_id)]


def _utc(text: str) -> str:
    return fuels_trial.instant(text).astimezone(timezone.utc).isoformat()


def _schedule(round_: dict, series_id: str) -> dict:
    """The round as the file gives it now: each time as written and in UTC, the window's close and the expected time."""
    return {"round": round_["round"], "series_id": series_id, "week_ending": round_["week_ending"],
            "scheduled": round_["scheduled"], "scheduled_utc": _utc(round_["scheduled"]),
            "moves": [{"to": move["to"], "to_utc": _utc(move["to"]), "reason": move["reason"],
                       "recorded_on": move["recorded_on"]} for move in round_["moves"]],
            "window_close": fuels_trial.window_close(round_).isoformat(),
            "expected_at": fuels_trial.expected_at(round_).isoformat(),
            "not_held": round_["not_held"], "note": round_["note"]}


def _state(status: str | None, round_: dict | None, thread: dict | None, figure: dict, held_now: dict, expectation: bool,
           behind: bool, now: datetime) -> str:
    """The round's state: the first rule that applies (the module docstring)."""
    if thread is not None and thread["state"] == "closed":
        return "closed"
    if round_ is None:
        return "not_in_file"
    if status == "proposed":
        return "planned"
    if round_["not_held"] is not None:
        return "not_held"
    close, expected = fuels_trial.window_close(round_), fuels_trial.expected_at(round_)
    if now < close and held_now["week_held"]:
        return "already_held"
    # Before the close only a store that does not verify withholds the round: a series refused or with changed terms in
    # the newest snapshot leaves an expectation free to save (spec 5.2 item 4), and the figure says why it is empty.
    withheld = figure["state"] == "withheld" and (now >= close or held_now["store"] == "changed")
    if figure["state"] in ("value", "no_value") or withheld:
        return FIGURE_STATES[figure["state"]]
    if now < close:
        return "expectation_recorded" if expectation else "open"
    if now < expected:
        return "postponed"
    return "behind" if behind else "waiting"


def _read(world: dict, round_id: str, now: datetime) -> dict | None:
    """The whole read of one round from a loaded world; None when the id names no round in the file and no record."""
    found = _read_and_open_state(world, round_id, now)
    return None if found is None else found[0]


def _read_and_open_state(world: dict, round_id: str, now: datetime) -> tuple[dict, str] | None:
    """`_read`'s read, with the state the round would have were its thread open: the read's own state unless the thread
    is closed (the call record's refresh_due is that state being waiting)."""
    trial, standing = world["trial"], world["standing"]
    round_ = fuels_trial.find_round(trial, round_id) if trial is not None else None
    source, schedule_file, part = trial, "trial" if round_ is not None else None, world["trial_part"]
    if round_ is None and standing is not None:
        round_ = fuels_standing.find_standing(standing, round_id, now)
        if round_ is not None:
            source, schedule_file, part = standing, "standing", world["standing_part"]
    if round_ is None and part["state"] == "ready" and standing is None and world["standing_part"] is not None:
        part = world["standing_part"]  # a standing file that cannot be read is named, not hidden behind the trial's part
    about = {"kind": "release", "id": round_id}
    mine = [record for record in world["records"] if record["about"] == about]
    subject = fuels_trial.ROUND_ID.fullmatch(round_id) if isinstance(round_id, str) else None
    if (round_ is None and not mine) or subject is None or not follow_ups._day(subject.group(2)):
        return None
    series_id, week = subject.group(1), date.fromisoformat(subject.group(2))
    loaded = world["loaded"]
    record = next((entry for entry in world["series"] if entry["series_id"] == series_id), None)
    figure = _figure(loaded, record, series_id, week)
    held_now = fuels_round_notes.data_state(loaded, series_id, week)
    held_at = _held_times(loaded, series_id, week)

    def held_before(saved_at: str) -> bool:
        return any(retrieved <= datetime.fromisoformat(saved_at) for retrieved in held_at)

    thread = next((found for found in follow_ups.threads(mine, [], now.date().isoformat(), ledger=ROUNDS)
                   if found["about"] == about), None)
    expectations = [item for item in mine if item["record_kind"] == "release_note" and item["expectation"] is not None]
    first = expectations[0] if expectations else None
    of_record = None if first is None else {
        "note_id": first["note_id"], "expectation": first["expectation"], "saved_at": first["saved_at"],
        "lead_seconds": int((datetime.fromisoformat(first["basis"]["window_close"])
                             - datetime.fromisoformat(first["saved_at"])).total_seconds()),
        "basis": first["basis"], "held_before_saved": held_before(first["saved_at"])}
    publication = _publication(loaded, figure, series_id, week)
    if of_record is not None:
        of_record |= {"held_when_saved": held_when_saved(loaded, record, series_id, first, figure, standing),
                      "early_release": _early_release(publication, first)}
    in_file = round_ is not None
    scheduled = fuels_trial.instant(round_["scheduled"]) if in_file else None
    before_entry = evidence(loaded, record, series_id)
    used = {seen["snapshot_id"] for seen in (figure["first_held"], figure["first_value"], *figure["revisions"]) if seen}
    if before_entry["shown"]["state"] == "shown":  # the panel's figure is a snapshot's too (as `context` was)
        used.add(before_entry["shown"]["snapshot_id"])
    of_verdict, later_verdicts = _verdicts(mine, figure)
    synthetic = any(_made_up(snapshot) for snapshot in loaded["snapshots"] if snapshot["snapshot_id"] in used)
    behind = _behind(loaded, series_id, week)
    read = {
        "view_version": VIEW_VERSION, "provider_called": False, **({"synthetic": True} if synthetic else {}),
        "round_id": round_id, "trial": part, "schedule_file": schedule_file,
        "in_file": in_file, "round": _schedule(round_, source["series_id"]) if in_file else None,
        "state": _state(part["status"], round_, thread, figure, held_now, first is not None, behind, now),
        "postponed": in_file and any(fuels_trial.instant(move["to"]) > scheduled for move in round_["moves"]),
        "missed": (in_file and part["status"] == "approved" and round_["not_held"] is None and first is None
                   and now >= fuels_trial.window_close(round_)),
        "ledger": world["ledger"],
        "thread": {"state": thread["state"] if thread else None,
                   "latest_note_id": thread["latest_note_id"] if thread else None,
                   "records": [{**item, "held_before_saved": held_before(item["saved_at"])}
                               if item["record_kind"] == "release_note" else item for item in mine]},
        "expectation_of_record": of_record,
        "later_expectations": [{"note_id": item["note_id"], "expectation": item["expectation"],
                                "saved_at": item["saved_at"], "timing": item["basis"]["timing"]}
                               for item in expectations[1:]],
        "figure": figure, "held_now": held_now, "before_entry": before_entry, "publication": publication,
        "verdict_terms": fuels_round_notes.verdict_terms(figure, first is not None, week.isoformat()),
        "verdict_of_record": of_verdict, "later_verdicts": later_verdicts}
    return read, _state(part["status"], round_, None, figure, held_now, first is not None, behind, now)


def round_view(folders: RoundFolders, round_id: str, now: datetime) -> dict | None:
    """The one read of a round (see the module docstring); None when the id names no round in the trial file and no
    record in the round ledger. A trial file that cannot be read is named in "trial", and a round with records then
    reads as not in the file; an inconsistent ledger is named in "ledger" and lists no record. Raises FuelsRefused when
    the committed weekly source record cannot be read, and OSError when a weekly snapshot cannot be. Reads only."""
    return _read(_world(folders), round_id, now.astimezone(timezone.utc))


def _item(read: dict) -> dict:
    """A round's line in the group: times in UTC."""
    subject = fuels_trial.ROUND_ID.fullmatch(read["round_id"])
    series_id, week = subject.group(1), date.fromisoformat(subject.group(2))
    round_ = read["round"]
    return {"id": read["round_id"], "round": round_["round"] if round_ else None,
            "title": f"EIA weekly: {SERIES_NAMES.get(series_id, series_id)}, week ending {DAYS[week.weekday()]} "
                     f"{week.day} {MONTHS[week.month - 1]}",
            "week_ending": week.isoformat(), "first_scheduled": round_["scheduled_utc"] if round_ else None,
            "expected_at": round_["expected_at"] if round_ else None, "state": read["state"],
            "postponed": read["postponed"], "missed": read["missed"],
            "path": "/events/watch/" + quote(read["round_id"], safe="")}


def _standing_week(standing: dict, round_id: str) -> bool:
    """Whether the id names one of the standing file's weeks: its series, a Friday from from_week to until_week."""
    subject = fuels_trial.ROUND_ID.fullmatch(round_id) if isinstance(round_id, str) else None
    if subject is None or subject.group(1) != standing["series_id"] or not follow_ups._day(subject.group(2)):
        return False
    week = date.fromisoformat(subject.group(2))
    first = date.fromisoformat(standing["from_week"])
    return first <= week <= date.fromisoformat(standing["until_week"]) and (week - first).days % 7 == 0


def _unreadable(problem: str) -> dict:
    return {"state": "unreadable", "problem": problem, "items": []}


def _round_ids(world: dict, now: datetime, every: bool) -> list[str]:
    """The ids of the trial's rounds in order, then the standing file's by week ending (the last two listed, or every
    one listed when `every`, and every one with a record), then any round only in the ledger."""
    trial, standing = world["trial"], world["standing"]
    ids = [fuels_trial.round_id(trial["series_id"], round_["week_ending"]) for round_ in trial["rounds"]]
    later = []
    if standing is not None:
        listed = fuels_standing.listed_rounds(standing, now)
        later = [fuels_trial.round_id(standing["series_id"], round_["week_ending"])
                 for round_ in (listed if every else listed[-2:])]
        later += [one["about"]["id"] for one in world["records"]
                  if one["about"]["id"] not in ids + later and _standing_week(standing, one["about"]["id"])]
        ids += sorted(later, key=lambda found: found[-10:])
    for record in world["records"]:
        if record["about"]["id"] not in ids:
            ids.append(record["about"]["id"])
    return ids


def _reads(folders: RoundFolders, now: datetime, every: bool) -> tuple[str | None, list[tuple[dict, str]]]:
    """(the one sentence, each read with the state it would have with its thread open): a sentence and no read when
    the rounds cannot be read."""
    now = now.astimezone(timezone.utc)
    try:
        world = _world(folders)
        if world["trial"] is None:
            return world["trial_part"]["problem"], []
        if world["ledger"]["state"] != "valid":
            return world["ledger"]["problem"], []
        if world["standing_part"] is not None and world["standing_part"]["state"] != "ready":
            return world["standing_part"]["problem"], []
        reads = [_read_and_open_state(world, round_id, now) for round_id in _round_ids(world, now, every)]
    except FuelsRefused as error:
        return str(error), []
    except OSError as error:
        return UNREADABLE.format(type=type(error).__name__), []
    return None, [read for read in reads if read is not None]


def rounds_group(folders: RoundFolders, now: datetime) -> dict:
    """The rounds' short lines for the desk and fuels views: the trial's rounds in order, then the standing file's (the
    last two listed and every one with a record) by week ending, then any round only in the ledger. Never raises: a
    trial or standing file or ledger that cannot be read, a weekly source record that cannot be read or a file this
    machine cannot open gives the group one sentence and no line. Reads only."""
    problem, reads = _reads(folders, now, False)
    if problem is not None:
        return _unreadable(problem)
    return {"state": "ready", "problem": None, "items": [_item(read) for read, _ in reads]}


def every_round(folders: RoundFolders, now: datetime) -> dict:
    """The call record's rounds: `rounds_group`'s order and refusals, but every standing round listed from the standing
    file's first week (a week missed long ago stays listed), each as `round_view`'s reply at `now`; and `refresh_due`,
    the ids of the rounds the round page would wait on for the figure were their threads open (state waiting: the
    expected time passed, the release not marked not held, nothing of the week held, the store verified and not
    behind), the rounds whose figure an ordinary refresh brings. Reads only."""
    problem, reads = _reads(folders, now, True)
    if problem is not None:
        return {"state": "unreadable", "problem": problem, "reads": [], "refresh_due": []}
    return {"state": "ready", "problem": None, "reads": [read for read, _ in reads],
            "refresh_due": [read["round_id"] for read, state in reads if state == "waiting"]}
