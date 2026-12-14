"""A SYNTHETIC expectation-trial world for tests: the trial file, weekly snapshots, a clock, an account and a note
payload, the browser check's worlds (write_browser_world) and the call record's world (write_record_world). Not a test
module. Every value is made up, every text of the owner's is a marked test value, and nothing here reads or writes the
real data/ folder: each helper writes only into the folder or file it is given.
"""
import argparse
from datetime import date, datetime, timezone
import json
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run as a script: import the project from the repo root
from second_order import follow_ups, fuels_weekly_sources
from second_order.fuels_round_held import evidence
from second_order.fuels_round_view import RoundFolders, round_view
from second_order.fuels_weekly_snapshots import load_weekly
from second_order.fuels_weekly_range import reference_weeks
from second_order.fuels_round_notes import ROUNDS, parse_closing, parse_note, save_closing, save_note
from second_order.fuels_weekly_eia import refresh_weekly

from fuels_fakes import FAKE_KEY
from fuels_weekly_fakes import fake_eia, weekly_datasets, write_history_snapshot

UTC = timezone.utc
SERIES_ID = "WDISTUS1"
ROUND_1 = "eia-weekly:WDISTUS1:2026-10-30"
ROUND_2 = "eia-weekly:WDISTUS1:2026-11-06"
SCHEDULED_1 = "2026-11-04T10:30:00-05:00"  # 15:30 UTC: the first round's window closes here
SCHEDULED_2 = "2026-11-11T10:30:00-05:00"
ACCOUNT = {"user_id": "u-1", "username": "owner"}
NOTE = "TEST VALUE, not the owner's view: a note on this round."
EXPECTATION = "TEST VALUE, not the owner's view: a small draw this week."
CLOSING = "TEST VALUE, not the owner's view: the round is done."


class Clock:
    """The server's clock in a test: it answers `now`, which the test sets."""

    def __init__(self, now: datetime):
        self.now = now

    def __call__(self) -> datetime:
        return self.now


def five_years(*weeks: date) -> dict[str, str]:
    """SYNTHETIC levels (110000 + 1000 * n) for the five reference weeks of each given week, so a figure has its
    five-year range; a later week overwrites an earlier one."""
    return {item["week"]: str(110000 + 1000 * number) for week in weeks
            for number, item in enumerate(reference_weeks(week))}


def move(to: str, recorded_on: str = "2026-11-03") -> dict:
    return {"to": to, "reason": "SYNTHETIC: EIA moved the release", "recorded_on": recorded_on}


def write_trial(path: Path, status: str = "approved", moves=(), not_held: dict | None = None,
                scheduled: str = SCHEDULED_1, second_moves=()) -> Path:
    """A two-round trial file (fuels-trial-0.1): weeks ending 30 Oct and 6 Nov 2026; `moves`, `not_held` and
    `scheduled` are round 1's, `second_moves` round 2's. Returns the path."""
    record = {"trial_version": "fuels-trial-0.1", "status": status, "series_id": SERIES_ID,
              "schedule_source": {"title": "SYNTHETIC: EIA schedule",
                                  "url": "https://www.eia.gov/petroleum/supply/weekly/schedule.php",
                                  "read_on": "2026-11-01"},
              "rounds": [{"round": 1, "week_ending": "2026-10-30", "scheduled": scheduled, "moves": list(moves),
                          "not_held": not_held, "note": None},
                         {"round": 2, "week_ending": "2026-11-06", "scheduled": SCHEDULED_2,
                          "moves": list(second_moves), "not_held": None, "note": None}]}
    path = Path(path)
    path.write_bytes((json.dumps(record, indent=1) + "\n").encode("utf-8"))
    return path


STANDING_FILE = "standing-round.json"


def write_standing(path: Path, status: str = "approved", first_round: int = 3, from_week: str = "2026-11-13",
                   until_week: str = "2027-05-07", exceptions=(), moves=(), not_held=(),
                   read_on: str | None = "2026-11-10") -> Path:
    """A standing round file (standing-round-0.1) with the committed rule and source (the source title marked
    SYNTHETIC). `exceptions`, `moves` and `not_held` are lists of the entries the file takes, each with its
    week_ending. Returns the path."""
    record = {"standing_version": "standing-round-0.1", "status": status, "series_id": SERIES_ID,
              "first_round": first_round, "from_week": from_week, "until_week": until_week,
              "rule": {"weekday": "Wednesday", "days_after_week": 5, "time": "10:30", "zone": "America/New_York"},
              "schedule_source": {"title": "SYNTHETIC: EIA schedule",
                                  "url": "https://www.eia.gov/petroleum/supply/weekly/schedule.php",
                                  "read_on": read_on},
              "exceptions": list(exceptions), "moves": list(moves), "not_held": list(not_held)}
    path = Path(path)
    path.write_bytes((json.dumps(record, indent=1) + "\n").encode("utf-8"))
    return path


def write_proposed_trial(path: Path) -> Path:
    """A proposed trial file with no rounds, as the committed one is before the owner activates it: the trial file the
    shared app helpers use, so no fixture changes when the owner adds the two rounds. Writes only `path`'s file (its
    folder is made); returns the path."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_trial(path, status="proposed")
    record = json.loads(path.read_bytes())
    record["rounds"] = []
    path.write_bytes((json.dumps(record, indent=1) + "\n").encode("utf-8"))
    return path


def write_weekly(folder: Path, retrieved: datetime, weeks: dict[str, str | None], series_id: str = SERIES_ID,
                 state: str = "stored", content: Path | None = None, alone: bool = False,
                 history_file: bool = False, release: str | None = None) -> str:
    """One SYNTHETIC weekly snapshot (fuels-weekly-snapshot-0.1, or 0.2 with `alone`) in `folder`, written by the
    weekly importer from the fake EIA (fuels_weekly_fakes.write_weekly_snapshot's way, which cannot take given rows):
    the series lists exactly
    `weeks` (week ending to value text, or None for EIA's null), and every other series answers no rows and is
    refused. With state "refused" the series' units differ from its record, so the importer refuses it and it lists
    no week. Each week must be a Friday inside the retrieval window. `content` is the folder of the weekly source
    record the refresh runs under (default: the committed one; write_changed_terms gives another). Returns the
    snapshot id. With `alone` the file holds that series alone (fuels-weekly-snapshot-0.2, as `fuels refresh
    --weekly-only --series` writes it), and every other series keeps the file it was read from. With `history_file` the
    file is read from a SYNTHETIC EIA history file instead (fuels-weekly-snapshot-0.3, `--history-file`, through
    fuels_weekly_fakes.write_history_snapshot), stating `release` (M/D/YYYY; default the Wednesday after its last
    week); only state "stored" and the committed record apply."""
    if state not in ("stored", "refused"):
        raise ValueError(f"unknown state {state!r}")
    rows = sorted((date.fromisoformat(week), value) for week, value in weeks.items())
    if history_file:
        if state != "stored" or content is not None:
            raise ValueError("a history file is written stored, under the committed record")
        return write_history_snapshot(Path(folder), retrieved, rows, series_id, release=release)
    options = {"rows": {series_id: {"units": "SYNTHETIC-DIFFERENT"}}} if state == "refused" else {}
    fake = fake_eia({series_id: rows}, **options)
    report = refresh_weekly(Path(folder), fuels_weekly_sources.CONTENT_DIR if content is None else Path(content),
                            FAKE_KEY, fake.client(), lambda: retrieved, series=series_id if alone else None)
    held = report["series"][series_id]
    if held["state"] != state or (state == "stored" and held["rows"] != len(rows)):
        raise ValueError(f"the fake import did not give the rows asked for: {held}")
    return report["snapshot_id"]


def evidence_of(weekly: Path | None, series_id: str = SERIES_ID, content: Path | None = None) -> dict:
    """The evidence as the server would issue it with a read: {"shown", "snapshot_ids", "sha256"} of the weekly folder
    (None: no store) under the weekly source record in `content` (default the committed one)."""
    sources, _ = fuels_weekly_sources.load_weekly_sources(fuels_weekly_sources.CONTENT_DIR if content is None
                                                          else Path(content))
    record = next((entry for entry in sources["series"] if entry["series_id"] == series_id), None)
    return evidence(load_weekly(weekly), record, series_id)


def write_changed_terms(folder: Path) -> Path:
    """A copy of the committed weekly source record in `folder` (made here) whose distillate stocks entry no longer
    matches what a snapshot taken under the committed one stored, as after an edit of the record. Returns the folder."""
    record = json.loads((fuels_weekly_sources.CONTENT_DIR / fuels_weekly_sources.WEEKLY_FILE).read_bytes())
    entry = next(entry for entry in record["series"] if entry["series_id"] == SERIES_ID)
    entry["basis"] = "SYNTHETIC: the basis as changed after the snapshot was taken."
    folder = Path(folder)
    folder.mkdir(parents=True)
    (folder / fuels_weekly_sources.WEEKLY_FILE).write_bytes(json.dumps(record).encode("utf-8"))
    return folder


def note(**fields) -> dict:
    """A whole note payload: every field null but the text, then `fields`."""
    return {"parent_note_id": None, "follows": None, "text": NOTE, "question": None, "expectation": None,
            "check_by": None, **fields}


def closing(**fields) -> dict:
    """A whole closing payload: the words and no verdict (a closing with words only), then `fields`."""
    return {"parent_note_id": None, "closes": None, "text": CLOSING, "verdict": None, **fields}


WORLDS = ("synthetic", "null-then-number", "history-file", "standing", "judged", "record")
CLOCK_FILE = "trial-clock.txt"  # the review server's clock for --trial-world: an ISO instant the check may rewrite
TRIAL_FILE = "expectation-trial.json"


def write_full_weekly(folder: Path, retrieved: datetime, **bends) -> str:
    """One SYNTHETIC weekly snapshot holding every weekly series (fuels_weekly_fakes' positive dataset, `bends` as its
    weekly_datasets takes them) up to the retrieval day, so the Fuels page's weekly section reads normally. Returns the
    snapshot id."""
    fake = fake_eia(weekly_datasets("positive", **bends))
    return refresh_weekly(Path(folder), fuels_weekly_sources.CONTENT_DIR, FAKE_KEY, fake.client(),
                          lambda: retrieved)["snapshot_id"]


def write_browser_world(root: Path, name: str, ledger: Path) -> Path:
    """The browser check's SYNTHETIC trial world in `root` (tests/review_browser_server.py --trial-world): the approved
    two-round trial file (TRIAL_FILE: round 1 the week ending 30 Oct 2026, first scheduled 4 Nov 10:30 New York; round 2
    the week ending 6 Nov, scheduled 11 Nov), one full SYNTHETIC weekly snapshot in fuels-weekly/ retrieved 28 Oct 2026
    (weeks to 23 Oct), and the server's starting time in CLOCK_FILE. "synthetic": no record, the clock at 3 Nov 21:10
    UTC, before round 1's window closes. "null-then-number": an expectation for round 1 saved in `ledger` at 3 Nov 21:00
    UTC, the clock at 4 Nov 08:30 UTC; the check adds the snapshots that hold the week (this module's command line).
    "history-file": no record; distillate stocks read from a SYNTHETIC EIA history file (`--history-file`) retrieved
    5 Nov 09:00 UTC, holding the weeks to 30 Oct, stating the release of 4 Nov and the server's Last-Modified of 4 Nov
    15:39:05 GMT; the clock at 5 Nov 12:00 UTC, after round 1's window closed with no expectation. "standing": the
    "synthetic" files plus the approved standing round file (STANDING_FILE: from the week ending 13 Nov 2026, first
    round 3), the clock at 12 Nov 12:00 UTC, after round 2's window closed, so round 3 is open. "judged": the full
    snapshot is retrieved 21 Oct instead (weeks to 16 Oct); an expectation for round 1 saved at 3 Nov 21:00 UTC with
    the digest of that evidence; then a SYNTHETIC history file retrieved 5 Nov 09:00 UTC holding distillate stocks to
    30 Oct and stating the release of 4 Nov, so the week before (23 Oct) is first loaded after the saving time; the
    clock at 5 Nov 12:00 UTC. "record": write_record_world's five rounds (clock 26 Nov 12:00 UTC), plus a SYNTHETIC
    Hebrew test expectation saved on the open 27 Nov round at 26 Nov 11:00 UTC (its stage stays open; this world only,
    so the captured fixtures, which read write_record_world itself, are unchanged). Returns the trial file's path."""
    if name not in WORLDS:
        raise ValueError(f"unknown world {name!r}")
    root, weekly = Path(root), Path(root) / "fuels-weekly"
    if name == "record":
        folders, _ = write_record_world(root, ledger)
        _expect(folders, ROUND_5, datetime(2026, 11, 26, 11, tzinfo=UTC), HEBREW_EXPECTATION)
        return folders.trial
    trial = write_trial(root / TRIAL_FILE)
    write_full_weekly(weekly, datetime(2026, 10, 21 if name == "judged" else 28, 6, tzinfo=UTC))
    start = datetime(2026, 11, 3, 21, 10, tzinfo=UTC)
    if name == "judged":
        body = json.dumps(note(expectation=EXPECTATION, evidence_sha256=evidence_of(weekly)["sha256"])).encode("utf-8")
        save_note(ledger, trial, weekly, ROUND_1, parse_note(body), ACCOUNT, Clock(datetime(2026, 11, 3, 21, tzinfo=UTC)))
        rows = [(week, value) for week, value in weekly_datasets()[SERIES_ID] if week <= date(2026, 10, 30)]
        write_history_snapshot(weekly, datetime(2026, 11, 5, 9, tzinfo=UTC), rows, SERIES_ID, release="11/4/2026")
        start = datetime(2026, 11, 5, 12, tzinfo=UTC)
    if name == "history-file":
        rows = [(week, value) for week, value in weekly_datasets()[SERIES_ID] if week <= date(2026, 10, 30)]
        write_history_snapshot(weekly, datetime(2026, 11, 5, 9, tzinfo=UTC), rows, SERIES_ID, release="11/4/2026",
                               last_modified="Wed, 04 Nov 2026 15:39:05 GMT")
        start = datetime(2026, 11, 5, 12, tzinfo=UTC)
    if name == "null-then-number":
        body = json.dumps(note(expectation=EXPECTATION, evidence_sha256=evidence_of(weekly)["sha256"])).encode("utf-8")
        save_note(ledger, trial, weekly, ROUND_1, parse_note(body), ACCOUNT, Clock(datetime(2026, 11, 3, 21, tzinfo=UTC)))
        start = datetime(2026, 11, 4, 8, 30, tzinfo=UTC)
    if name == "standing":
        write_standing(root / STANDING_FILE)
        start = datetime(2026, 11, 12, 12, tzinfo=UTC)
    (root / CLOCK_FILE).write_bytes(start.isoformat().encode("ascii"))
    return trial


FROZEN_01 = Path(__file__).resolve().parent / "fixtures" / "release-note-0.1-0ab4a1af"  # never regenerated
ROUND_3, ROUND_4, ROUND_5 = (f"eia-weekly:{SERIES_ID}:2026-11-{day}" for day in ("13", "20", "27"))  # standing rounds
RECORD_WEEKS = {**five_years(date(2026, 10, 30), date(2026, 11, 6)), "2026-10-09": "104511", "2026-10-16": "103907",
                "2026-10-23": "102824", "2026-10-30": "99259", "2026-11-06": "98113"}  # SYNTHETIC: the file of 12 Nov
RECORD_NOW = datetime(2026, 11, 26, 12, tzinfo=UTC)


HEBREW_EXPECTATION = "ערך בדיקה, לא דעתו של הבעלים: ירידה קטנה במלאי השבוע."  # SYNTHETIC test value


def _expect(folders: RoundFolders, round_id: str, when: datetime, text: str = EXPECTATION) -> dict:
    """Save a note with the marked test expectation about the round at `when`, after the ledger's latest record."""
    latest = follow_ups.history(folders.ledger, ROUNDS)[-1]["note_id"]
    body = json.dumps(note(parent_note_id=latest, expectation=text,
                           evidence_sha256=evidence_of(folders.weekly)["sha256"])).encode("utf-8")
    return save_note(folders.ledger, folders.trial, folders.weekly, round_id, parse_note(body), ACCOUNT, Clock(when),
                     standing_path=folders.standing)


def _close(folders: RoundFolders, round_id: str, word: str | None, when: datetime) -> dict:
    """Close the round's thread at its latest note at `when`, with the verdict `word` on what the read gives then
    (None: words only)."""
    terms = round_view(folders, round_id, when)["verdict_terms"]
    latest = follow_ups.history(folders.ledger, ROUNDS)[-1]["note_id"]
    verdict = None if word is None else {"word": word, "against": terms["against"]}
    body = json.dumps(closing(parent_note_id=latest, closes=latest, verdict=verdict)).encode("utf-8")
    return save_closing(folders.ledger, round_id, parse_closing(body), ACCOUNT, Clock(when), terms)


def write_record_world(root: Path, ledger: Path) -> tuple[RoundFolders, datetime]:
    """The call record's SYNTHETIC world: TRIAL_FILE, STANDING_FILE, fuels-weekly/ and CLOCK_FILE in `root`, the round
    records in `ledger`, every text of the owner's a marked test value. Returns the round folders and the clock,
    26 Nov 2026 12:00 UTC. Each round, newest week first:
    - round 5 (27 Nov): no record, its window open: open;
    - round 4 (20 Nov): a 0.2 expectation saved 24 Nov 20:00 UTC, then a closing in words only 25 Nov 18:00 UTC, no
      figure held: waiting for a figure;
    - round 3 (13 Nov): no record: missed;
    - round 2 (6 Nov): a 0.2 expectation saved 10 Nov 20:00 UTC, a snapshot retrieved 12 Nov 06:00 UTC holding the week,
      and a closing with the verdict "held" 12 Nov 12:00 UTC: with a verdict;
    - round 1 (30 Oct): the frozen release-note-0.1 folder (FROZEN_01: the trial file, its snapshots of 28 Oct and
      5 Nov, a 0.1 expectation and a 0.1 closing): the figure held and no verdict of record: waiting for a verdict, its
      thread closed.
    The standing file is write_standing's (approved, from the week ending 13 Nov)."""
    root, ledger = Path(root), Path(ledger)
    root.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(FROZEN_01 / TRIAL_FILE, root / TRIAL_FILE)
    shutil.copytree(FROZEN_01 / "weekly", root / "fuels-weekly")
    shutil.copytree(FROZEN_01 / "release-rounds", ledger, dirs_exist_ok=True)
    folders = RoundFolders(trial=root / TRIAL_FILE, ledger=ledger, weekly=root / "fuels-weekly",
                           content=fuels_weekly_sources.CONTENT_DIR, standing=write_standing(root / STANDING_FILE))
    _expect(folders, ROUND_2, datetime(2026, 11, 10, 20, tzinfo=UTC))
    write_weekly(folders.weekly, datetime(2026, 11, 12, 6, tzinfo=UTC), RECORD_WEEKS)
    _close(folders, ROUND_2, "held", datetime(2026, 11, 12, 12, tzinfo=UTC))
    _expect(folders, ROUND_4, datetime(2026, 11, 24, 20, tzinfo=UTC))
    _close(folders, ROUND_4, None, datetime(2026, 11, 25, 18, tzinfo=UTC))
    (root / CLOCK_FILE).write_bytes(RECORD_NOW.isoformat().encode("ascii"))
    return folders, RECORD_NOW


if __name__ == "__main__":  # The round check adds a snapshot while the server runs.
    parser = argparse.ArgumentParser(description="Write one full SYNTHETIC weekly snapshot (round check).")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--retrieved", type=datetime.fromisoformat, required=True)
    parser.add_argument("--null-week", type=date.fromisoformat, default=None,
                        help="a week that distillate stocks hold without a value")
    arguments = parser.parse_args()
    print(write_full_weekly(arguments.folder, arguments.retrieved,
                            **({"distillate_stocks": {arguments.null_week: None}} if arguments.null_week else {})))
