"""The call record's read (call-record-view-0.1): every EIA weekly round, each with its stage, and the counts.

`rounds` lists every round fuels_round_view.every_round reads, newest week first, each item embedding the round's whole
read (fuels-round-view-0.4, exactly round_view's reply at the same instant) beside its stage. The stage is the first of
these rules that applies (`stage`, deterministic; the page only re-derives it to refuse a reply that disagrees):

1. with_verdict: the round has a verdict of record.
2. waiting_for_verdict: a closing may carry a verdict word now (an expectation of record, and a value or EIA's null
   held), even when a closing in words only was saved before the figure came.
3. With an expectation of record: nothing_to_judge when the schedule file marks the round not held; open while its
   window is open (expectation_recorded); otherwise waiting_for_figure (a weekly store that does not verify included).
4. missed: an approved round's window closed with no expectation of record.
5. open: the round's state is open, or withheld (before the close, a weekly store that does not verify).
6. planned: the round's schedule file is proposed.
7. nothing_to_judge: any other round (the week already held before the scheduled time, a round marked not held, a
   round no longer in its file).

`refresh_due` beside it says whether the round page's refresh command applies: the round's state, its thread read as
open, is waiting (every_round's refresh_due), so a round closed in words only while its figure is still awaited gets the
command once its expected time has passed, as an open one does. It is never due too early (the window open, or the
release moved later), for a release the schedule file marks not held, for EIA's null, or where another remedy applies
(a store that does not verify, a value withheld, a store behind the weeks).

`counts` tallies the first five stages (COUNTED); planned and nothing_to_judge are listed, never counted, and nothing
counts verdict words. The counts are known only while the rounds are read: with no round source configured, or rounds
that cannot be read (a ledger that does not verify, a file this machine cannot open), every count is null and the
counts' problem gives the reason (COUNTS_UNKNOWN), never 0. `aim` is the owner's aim, a number of calls by a day.
`notes` lists each saved note that holds an expectation as a call of its own (record_notes.notes_section), apart from
the rounds: a note is never counted. `showcase` is the FOMC pilot's ledger (pilot_ledger), read-only and apart: its rows are never counted and
nothing names the research store's path. Reads only local files: a read never fetches and writes nothing.
"""
from dataclasses import dataclass
from datetime import timezone
from pathlib import Path

from . import event_chain_evidence
from .event_follow_view import EventFollowFolders
from .fuels_round_view import RoundFolders, every_round
from .fuels_trial import ROUND_ID
from .data import NEW_YORK
from .pilot_ledger import DefinitionRefused, ledger, load_definition
from .record_notes import notes_section

VIEW_VERSION = "call-record-view-0.1"
STAGES = ("with_verdict", "waiting_for_verdict", "waiting_for_figure", "open", "missed", "planned", "nothing_to_judge")
COUNTED = STAGES[:5]
AIM = {"calls": 8, "by": "2027-01-31"}
ROUNDS_NOT_CONFIGURED = "No EIA round source is configured on this server."
COUNTS_UNKNOWN = "The EIA round counts are not known: {reason}"
PILOT_NOT_READ = "The FOMC pilot could not be read on this machine ({error})."
UNREADABLE = "The rounds could not be read on this machine ({error})."


@dataclass(frozen=True)
class RecordFolders:
    """Where the call record reads: the EIA rounds (None: no round source configured), the follow-ups ledger, the Event
    Inbox, the copper chains' folders and the copper notes, the manual events' follow-ups (None: none), the FOMC pilot's
    definition and the research store (None: none)."""
    rounds: RoundFolders | None
    follow_ups: Path
    inbox: Path
    copper: event_chain_evidence.Folders
    copper_notes: Path
    event_follow: EventFollowFolders | None
    pilot: Path
    store: Path | None


def stage(read: dict) -> str:
    """A round's stage from its read (fuels-round-view-0.4): the first rule that applies (the module docstring)."""
    if read["verdict_of_record"] is not None:
        return "with_verdict"
    if read["verdict_terms"]["words"]:
        return "waiting_for_verdict"
    if read["expectation_of_record"] is not None:
        if read["round"] is not None and read["round"]["not_held"] is not None:
            return "nothing_to_judge"
        return "open" if read["state"] == "expectation_recorded" else "waiting_for_figure"
    if read["missed"]:
        return "missed"
    if read["state"] in ("open", "withheld"):
        return "open"
    if read["state"] == "planned":
        return "planned"
    return "nothing_to_judge"


def _week(read: dict) -> str:
    return ROUND_ID.fullmatch(read["round_id"]).group(2)


def _rounds(folders: RoundFolders | None, now) -> dict:
    """Every round's item, newest week first; one sentence and no item when no round source is configured or the
    rounds cannot be read."""
    if folders is None:
        return {"state": "not_configured", "problem": ROUNDS_NOT_CONFIGURED, "items": []}
    try:
        group = every_round(folders, now)
        if group["state"] != "ready":
            return {"state": "unreadable", "problem": group["problem"], "items": []}
        reads = sorted(group["reads"], key=_week, reverse=True)
        due = set(group["refresh_due"])
        items = [{"stage": stage(read), "refresh_due": read["round_id"] in due, "read": read} for read in reads]
    except Exception as error:  # noqa: BLE001 - the class name only: a message may carry a path or a record's words
        return {"state": "unreadable", "problem": UNREADABLE.format(error=type(error).__name__), "items": []}
    return {"state": "ready", "problem": None, "items": items}


def _counts(rounds: dict) -> dict:
    """The tally of the counted stages while the rounds are read; otherwise every count null, with the reason."""
    if rounds["state"] != "ready":
        return {"state": "not_known", "problem": COUNTS_UNKNOWN.format(reason=rounds["problem"]),
                **{name: None for name in COUNTED}}
    stages = [item["stage"] for item in rounds["items"]]
    return {"state": "known", "problem": None, **{name: stages.count(name) for name in COUNTED}}


def _statement(row: dict) -> dict:
    """One pilot row as the page needs it: the case's freeze time and directions, and the hypothesis it links to."""
    case = next((item for item in row["versions"] if item["role"] == "case"), None)
    return {"date": row["date"], "story_id": row["story_id"], "note": row["note"], "state": row["state"],
            "reason": row["reason"], "case": row["case"], "frozen_at": case["frozen_at"] if case else None,
            "directions": case["directions"] if case else None, "labels": row["labels"],
            "in_summary": row["in_summary"], "path": f"/hypotheses/{row['case']}" if row["case"] else None}


def _showcase(folders: RecordFolders, now) -> dict:
    """The FOMC pilot's ledger at the same instant, read-only, without the store's path or any count; one sentence
    when the definition or the store cannot be read."""
    try:
        result = ledger(load_definition(folders.pilot), folders.store, clock=lambda: now.astimezone(NEW_YORK))
        pilot = {"ledger_version": result["ledger_version"], "status": result["status"], "phase": result["phase"],
                 "today_new_york": result["today_new_york"],
                 "statements": [_statement(row) for row in result["statements"]]}
    except Exception as error:  # noqa: BLE001 - the class name only: a message may carry a path
        name = "DefinitionRefused" if isinstance(error, DefinitionRefused) else type(error).__name__
        return {"state": "unreadable", "problem": PILOT_NOT_READ.format(error=name), "pilot": None}
    return {"state": "ready", "problem": None, "pilot": pilot}


def view(folders: RecordFolders, clock) -> dict:
    """The call record at the clock's one instant (the module docstring). The rounds and the notes never raise: a source
    that cannot be read is named in its own section. Reads only."""
    now = clock().astimezone(timezone.utc)
    rounds = _rounds(folders.rounds, now)
    synthetic = any(item["read"].get("synthetic") for item in rounds["items"])
    return {"view_version": VIEW_VERSION, "provider_called": False, **({"synthetic": True} if synthetic else {}),
            "read_at": now.isoformat(), "aim": dict(AIM), "counts": _counts(rounds), "rounds": rounds,
            "notes": notes_section(folders.follow_ups, folders.inbox, folders.copper, folders.copper_notes,
                                   folders.event_follow, now),
            "showcase": _showcase(folders, now)}
