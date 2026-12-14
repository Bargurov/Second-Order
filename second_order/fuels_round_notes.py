"""The round ledger (release-note-0.2, reading 0.1 too): the owner's notes, expectations and closings about the rounds of the expectation
trial, each round one EIA weekly release named in the trial file (fuels_trial) or the standing round file
(fuels_standing), which carries the weekly rounds on after the trial.

A ledger of the trial's own, in its own folder beside the follow-ups, written and verified by follow_ups' functions
with this ledger (ROUNDS) as their argument: the same numbered files created exclusively, ids, parent chain, strict
request bodies, text rules (checked against no source quotes: a release has no wording to repeat), account and saving
time from the server's clock. Nothing here writes into the follow-up ledger.

A release_note has the event note's fields; its subject is {"kind": "release", "id": "eia-weekly:<series>:<week>"},
its check_by is always a day (the UTC day the figure is expected when none is given), and its basis binds the round and
the data as they stood at saving: the trial file's SHA-256, the round, its week ending, the window's close and the
expected time (UTC), the number of moves, the timing ("before" or "after" the close) and the state of the weekly
snapshots (data_state). Under 0.2 the basis also holds the whole evidence the page showed before the owner wrote
(fuels_round_held.evidence: the panel, every verified snapshot id and the digest of both), and every note request
echoes that digest: when the snapshots held now give another, nothing is saved (409). A 0.1 record, saved before the
evidence was bound, stays readable in the same chain. An expectation is saved only before the window's close, for a round not marked not held, while
no verified snapshot lists the week (with a value or a null). A weekly store that does not verify refuses it with the
store's own sentence; no weekly store at all holds no week, so it allows one. A refused expectation leaves a note
without it free to save. A closing names the round's latest note and closes.ledger "rounds". Reads only local files;
nothing fetches.
"""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import follow_ups, fuels_round_held, fuels_standing, fuels_trial, fuels_weekly_snapshots, fuels_weekly_sources
from .event_chain_records import RecordRefused
from .fuels_sources import FuelsRefused
from .follow_ups import _day, _fields, _moment, _sha, _words

ROOT = Path(__file__).resolve().parent.parent
ROUNDS_DIR = ROOT / "data" / "research-notes" / "release-rounds"  # Private records; data/ is ignored by git.
RECORD_VERSION = "release-note-0.2"
OLDER_VERSIONS = ("release-note-0.1",)  # still read, in the same chain
LEDGER_NAME = "rounds"  # what a closing's closes.ledger holds for this ledger's notes
NOTE_FIELDS = ("parent_note_id", "follows", "text", "question", "expectation", "check_by", "evidence_sha256")
CLOSING_FIELDS = ("parent_note_id", "closes", "text", "verdict")
VERDICT_WORDS = ("held", "did_not_hold", "partly", "cant_judge")
AGAINST_FIELDS = ("snapshot_id", "week", "value_state", "value", "newest_revision_snapshot_id")
BASIS_FIELDS_01 = ("trial_sha256", "round", "week_ending", "window_close", "expected_at", "moves", "timing", "data")
BASIS_FIELDS = BASIS_FIELDS_01 + ("shown", "snapshot_ids", "evidence_sha256")
DATA_FIELDS = ("store", "problem", "snapshots_checked", "newest_snapshot_id", "newest_retrieved_at",
               "latest_week_held", "week_held")
STORES = ("verified", "missing", "changed")
AFTER_TIME = "The first scheduled time has passed; a note can still be saved, without an expectation."
ALREADY_HELD = "The figure for this week is already held; a note can still be saved, without an expectation."
NOT_PUBLISHED = ("This release is marked as not held in its schedule file; a note can still be saved, without an "
                 "expectation.")
NOT_APPROVED = "The trial is not approved yet; nothing can be saved for a round."
NO_ROUND = "No round with that id is in the schedule files"
TRIAL_UNREADABLE = "The trial file cannot be read: {why}"
STANDING_UNREADABLE = "The standing round file cannot be read: {why}"
EVIDENCE_FORM = "evidence_sha256 must be the SHA-256 this server gave with the evidence the page showed"
EVIDENCE_CHANGED = ("The weekly snapshots held here changed after this page was loaded (a refresh ran), so nothing was "
                    "saved: read what is held now, then save again. Your words are kept.")
VERDICT_FORM = ("verdict must be null, or a word (held, did_not_hold, partly or cant_judge) and the observation it "
                "judges")
NOTHING_TO_JUDGE = "This round has no expectation of record, so the closing carries no verdict"
ONLY_CANT_JUDGE = "EIA published no value for this week, so the only verdict is Can't judge"
FIGURE_CHANGED = ("The figure changed since this page was loaded, so nothing was saved: read it, then close again. "
                  "Your words are kept.")
FIGURE_NOW_HELD = ("The figure for this week is held now, so this closing needs your verdict and nothing was saved: "
                   "read it, then choose. Your words are kept.")
STANDING_NOT_APPROVED = "The standing round file is not approved yet; nothing can be saved for its rounds."


def _utc(value: object) -> bool:
    """Whether value is a time as this code writes the window's close and the expected time: ISO, in UTC."""
    return _moment(value) and datetime.fromisoformat(value).utcoffset() == timedelta(0)


def _count(value: object) -> bool:
    return type(value) is int and value >= 0


def _data(value: object) -> bool:
    """Whether value is a data_state as save_note records it."""
    return (_fields(value, DATA_FIELDS) and value["store"] in STORES
            and (value["problem"] is None if value["store"] == "verified" else _words(value["problem"]))
            and _count(value["snapshots_checked"])
            and (value["newest_snapshot_id"] is None or _sha(value["newest_snapshot_id"]))
            and (value["newest_retrieved_at"] is None or _moment(value["newest_retrieved_at"]))
            and (value["latest_week_held"] is None or _day(value["latest_week_held"]))
            and type(value["week_held"]) is bool)


def _evidence(basis: dict) -> bool:
    """Whether a 0.2 basis's evidence is what save_note writes: the panel with exactly its fields, the ids as many as
    the snapshots checked, the newest snapshot and the panel's in them, and the digest of the panel and the ids."""
    shown, ids, data = basis["shown"], basis["snapshot_ids"], basis["data"]
    if not (_fields(shown, fuels_round_held.SHOWN_FIELDS) and shown["state"] in ("shown", "withheld", "none")
            and isinstance(ids, list) and all(_sha(one) for one in ids) and len(ids) == data["snapshots_checked"]
            and all(one is None or one in ids for one in (data["newest_snapshot_id"], shown["snapshot_id"]))
            and _sha(basis["evidence_sha256"])):
        return False
    try:
        return fuels_round_held.evidence_sha256(shown, ids) == basis["evidence_sha256"]
    except (TypeError, ValueError):
        return False


def _against(value: object) -> bool:
    """Whether value is the observation a verdict judges: exactly AGAINST_FIELDS, a value or a null held as such."""
    return (_fields(value, AGAINST_FIELDS) and _sha(value["snapshot_id"]) and _day(value["week"])
            and value["value_state"] in ("value", "no_value")
            and (isinstance(value["value"], str) if value["value_state"] == "value" else value["value"] is None)
            and (value["newest_revision_snapshot_id"] is None or _sha(value["newest_revision_snapshot_id"])))


def _verdict(value: object) -> bool:
    """Whether value is a closing's verdict: null (words only), or {word, against}."""
    return value is None or (_fields(value, ("word", "against")) and value["word"] in VERDICT_WORDS
                             and _against(value["against"]))


def _basis(value: object, week_ending: str, version: str) -> bool:
    fields = BASIS_FIELDS_01 if version == "release-note-0.1" else BASIS_FIELDS
    return (_fields(value, fields) and _sha(value["trial_sha256"])
            and type(value["round"]) is int and value["round"] >= 1 and value["week_ending"] == week_ending
            and _utc(value["window_close"]) and _utc(value["expected_at"]) and _count(value["moves"])
            and value["timing"] in ("before", "after") and _data(value["data"])
            and (version == "release-note-0.1" or _evidence(value)))


def shaped(record: object) -> bool:
    """Whether a saved record holds exactly the fields this version writes for its kind, each of the type and form the
    readers expect, so that a file edited by hand makes the history unverifiable. Never raises on any JSON value."""
    if not isinstance(record, dict) or record.get("record_version") not in (RECORD_VERSION, *OLDER_VERSIONS):
        return False
    kind = record.get("record_kind")
    closing = follow_ups.RECORD_FIELDS["closing"]
    if record.get("record_version") == RECORD_VERSION:
        closing = closing | {"verdict"}
    fields = {"release_note": follow_ups.RECORD_FIELDS["event_note"], "closing": closing}.get(kind) \
        if isinstance(kind, str) else None
    if fields is None or not _fields(record, fields) or type(record["sequence"]) is not int \
            or not _fields(record["about"], ("kind", "id")) or record["about"]["kind"] != "release" \
            or not isinstance(record["about"]["id"], str) \
            or not _fields(record["account"], ("user_id", "username")) \
            or not all(isinstance(value, str) and value for value in record["account"].values()) \
            or not _moment(record["saved_at"]) or not _words(record["text"]):
        return False
    subject = fuels_trial.ROUND_ID.fullmatch(record["about"]["id"])
    if subject is None:
        return False
    if kind == "closing":
        closes = record["closes"]
        return (_fields(closes, ("ledger", "note_id")) and closes["ledger"] == LEDGER_NAME and _sha(closes["note_id"])
                and (record["record_version"] in OLDER_VERSIONS or _verdict(record["verdict"])))
    return ((record["follows"] is None or _sha(record["follows"]))
            and all(record[key] is None or _words(record[key]) for key in ("question", "expectation"))
            and _day(record["check_by"]) and _basis(record["basis"], subject.group(2), record["record_version"]))


ROUNDS = follow_ups.Ledger(LEDGER_NAME, RECORD_VERSION, "release_note", shaped, "round notes", older=OLDER_VERSIONS)


def _listed(snapshot: dict, series_id: str) -> list[str]:
    """The week endings the snapshot's observations list for the series, with a value or a null, whatever the entry's
    state."""
    series = snapshot.get("series")
    entry = series.get(series_id) if isinstance(series, dict) else None
    rows = entry.get("observations") if isinstance(entry, dict) else None
    if not isinstance(rows, list):
        return []
    return [row[0] for row in rows if isinstance(row, list) and row and _day(row[0])]


def data_state(weekly: dict, series_id: str, week: date) -> dict:
    """What the verified weekly snapshots (load_weekly's reply) hold for the series: the store's state and sentence,
    how many snapshots were checked, the id and retrieval time of the newest one that requested the series (a
    one-series file of another series says nothing about it), the latest week any of them lists and whether any lists
    ``week``. Reads nothing."""
    snapshots = weekly["snapshots"] if weekly["state"] == "verified" else []
    weeks = [day for snapshot in snapshots for day in _listed(snapshot, series_id)]
    newest = fuels_weekly_snapshots.newest_for(snapshots, series_id)
    retrieved = newest.get("retrieved_at") if newest else None
    return {"store": weekly["state"], "problem": weekly["problem"], "snapshots_checked": len(snapshots),
            "newest_snapshot_id": newest["snapshot_id"] if newest else None,
            "newest_retrieved_at": retrieved if _moment(retrieved) else None,
            "latest_week_held": max(weeks, default=None), "week_held": week.isoformat() in weeks}


def parse_note(body: bytes) -> dict:
    """The request to save a round note: one strict JSON object with exactly the documented fields (each is checked
    when the note is saved), and the digest of the evidence the page showed in the form this server issues it. Raises
    RecordRefused (413 or 422)."""
    payload = follow_ups._strict(body, NOTE_FIELDS, "note")
    if not _sha(payload["evidence_sha256"]):
        raise RecordRefused(422, EVIDENCE_FORM)
    return payload


def parse_closing(body: bytes) -> dict:
    """The request to close a round: exactly the documented fields, the id of the note it closes at and the verdict's
    form (null, or a word and the observation it judges, never a null observation). Raises RecordRefused (413 or
    422)."""
    payload = follow_ups._strict(body, CLOSING_FIELDS, "closing")
    if not _sha(payload["closes"]):
        raise RecordRefused(422, "closes must name the note the round is closed at")
    if not _verdict(payload["verdict"]):
        raise RecordRefused(422, VERDICT_FORM)
    return payload


def save_note(folder: Path, trial_path: Path, weekly_folder: Path | None, round_id: str, payload: dict,
              account: dict, clock, standing_path: Path | None = None,
              content: Path = fuels_weekly_sources.CONTENT_DIR) -> dict:
    """Append one note about the round ``round_id`` of the trial file, or, given ``standing_path``, of the standing
    round file when the trial file has no such round (the basis then binds the standing file's SHA-256 and series).
    Raises RecordRefused: 409 with the latest record's id for a stale parent, a trial not approved (for a round of the
    trial) or a standing file not approved (for one of its rounds); 404 for a round in neither file; 422 for text, a
    date or a followed note that breaks a rule, or an expectation the round no longer takes; 409 too when the digest
    the request echoes is not that of the evidence held now (``content`` is the folder of the weekly source record);
    500 for an unreadable trial, standing or weekly source file or an inconsistent history. Writes one file, or
    nothing."""
    folder = Path(folder)
    past = follow_ups.history(folder, ROUNDS)
    latest = past[-1]["note_id"] if past else None
    if payload["parent_note_id"] != latest:
        raise RecordRefused(409, follow_ups.STALE, latest)
    try:
        trial, sha = fuels_trial.load_trial(trial_path)
    except fuels_trial.TrialRefused as error:
        raise RecordRefused(500, TRIAL_UNREADABLE.format(why=error.message)) from None
    now = clock().astimezone(timezone.utc)
    round_ = fuels_trial.find_round(trial, round_id)
    if standing_path is None or round_ is not None:
        if trial["status"] != "approved":
            raise RecordRefused(409, NOT_APPROVED, latest)
        if round_ is None:
            raise RecordRefused(404, NO_ROUND, latest)
        series_id = trial["series_id"]
    else:
        try:
            standing, sha = fuels_standing.load_standing(standing_path)
            fuels_standing.check_after_trial(standing, trial)
        except fuels_trial.TrialRefused as error:
            raise RecordRefused(500, STANDING_UNREADABLE.format(why=error.message)) from None
        except OSError as error:
            raise RecordRefused(500, STANDING_UNREADABLE.format(why=type(error).__name__)) from None
        round_ = fuels_standing.find_standing(standing, round_id, now)
        if round_ is None:
            raise RecordRefused(404, NO_ROUND, latest)
        if standing["status"] != "approved":
            raise RecordRefused(409, STANDING_NOT_APPROVED, latest)
        series_id = standing["series_id"]
    text = follow_ups._text(payload["text"], [], follow_ups.MAX_TEXT, "the note")
    question = follow_ups._optional(payload["question"], [], follow_ups.MAX_QUESTION, "the question")
    expectation = follow_ups._optional(payload["expectation"], [], follow_ups.MAX_EXPECTATION, "the expectation")
    close, expected = fuels_trial.window_close(round_), fuels_trial.expected_at(round_)
    check_by, floor = payload["check_by"], max(expected.date(), now.date()).isoformat()
    if check_by is None:
        check_by = expected.date().isoformat()
    elif not _day(check_by) or check_by < floor:
        raise RecordRefused(422, f"the check-by date must be a date, YYYY-MM-DD, not before {floor}: the day the "
                                 f"figure is expected, or today when later")
    about = {"kind": "release", "id": round_id}
    if payload["follows"] is not None and not follow_ups._earlier_note(past, payload["follows"], about, ROUNDS):
        raise RecordRefused(422, "follows must name an earlier note about the same round")
    loaded = fuels_weekly_snapshots.load_weekly(weekly_folder)
    data = data_state(loaded, series_id, date.fromisoformat(round_["week_ending"]))
    try:
        sources, _ = fuels_weekly_sources.load_weekly_sources(content)
    except FuelsRefused as error:
        raise RecordRefused(500, str(error)) from None
    held = fuels_round_held.evidence(loaded, next((one for one in sources["series"] if one["series_id"] == series_id),
                                                  None), series_id)
    if payload["evidence_sha256"] != held["sha256"]:
        raise RecordRefused(409, EVIDENCE_CHANGED, latest)
    if expectation is not None:
        refusal = (AFTER_TIME if now >= close else NOT_PUBLISHED if round_["not_held"] is not None
                   else data["problem"] if data["store"] == "changed" else ALREADY_HELD if data["week_held"] else None)
        if refusal is not None:
            raise RecordRefused(422, refusal)
    return follow_ups._write(folder, {
        "record_version": RECORD_VERSION, "record_kind": "release_note", "sequence": len(past) + 1,
        "parent_note_id": latest, "about": about, "follows": payload["follows"], "text": text, "question": question,
        "expectation": expectation, "check_by": check_by,
        "basis": {"trial_sha256": sha, "round": round_["round"], "week_ending": round_["week_ending"],
                  "window_close": close.isoformat(), "expected_at": expected.isoformat(),
                  "moves": len(round_["moves"]), "timing": "before" if now < close else "after", "data": data,
                  "shown": held["shown"], "snapshot_ids": held["snapshot_ids"], "evidence_sha256": held["sha256"]},
        "account": {"user_id": account["user_id"], "username": account["username"]}, "saved_at": now.isoformat()},
        ROUNDS)


def verdict_terms(figure: dict, has_expectation: bool, week: str) -> dict:
    """What a closing may say now: {"words", "against"}. No expectation, a figure not held or withheld: no word and no
    observation (a text-only closing). A value: all four words, against the first value and the last revision. EIA's
    null: only cant_judge, against the first verified snapshot holding it. Reads nothing."""
    if not has_expectation:
        return {"words": [], "against": None}
    if figure["state"] == "value":
        revisions = figure["revisions"]
        return {"words": list(VERDICT_WORDS),
                "against": {"snapshot_id": figure["first_value"]["snapshot_id"], "week": week, "value_state": "value",
                            "value": figure["first_value"]["value"],
                            "newest_revision_snapshot_id": revisions[-1]["snapshot_id"] if revisions else None}}
    if figure["state"] == "no_value":
        return {"words": ["cant_judge"],
                "against": {"snapshot_id": figure["first_null"]["snapshot_id"], "week": week,
                            "value_state": "no_value", "value": None, "newest_revision_snapshot_id": None}}
    return {"words": [], "against": None}


def save_closing(folder: Path, round_id: str, payload: dict, account: dict, clock, terms: dict) -> dict:
    """Append one closing of the round's open thread at its latest note, payload["closes"], with the owner's verdict
    (follow_ups.save_closing on this ledger, with the owner's words checked against no source quotes). ``terms`` is
    what verdict_terms gives for the round now. Raises RecordRefused: 409 with the latest record's id for a stale
    parent (first), then, in this order, 422 for a verdict on a round with no expectation of record, 409 for a verdict
    whose observation is not the one held now, 422 for a word the terms do not list, 409 for no verdict while the terms
    list words; then 409 for a newer note; 404 when the id is not a round id (before the ledger is read) or no thread
    about the round is open; 422 for words that break a text rule; 500 for an inconsistent history. Writes one file,
    or nothing."""
    if not (isinstance(round_id, str) and fuels_trial.ROUND_ID.fullmatch(round_id)):
        raise RecordRefused(404, follow_ups.NO_THREAD)
    past = follow_ups.history(Path(folder), ROUNDS)
    latest = past[-1]["note_id"] if past else None
    if payload["parent_note_id"] != latest:
        raise RecordRefused(409, follow_ups.STALE, latest)
    verdict = payload["verdict"]
    if verdict is not None:
        # The same predicate as the read's expectation_of_record (the first release_note about the round with an
        # expectation), over the same ledger, so this agrees with the terms the route computed from the read.
        if not any(record["record_kind"] == "release_note" and record["about"]["id"] == round_id
                   and record["expectation"] is not None for record in past):
            raise RecordRefused(422, NOTHING_TO_JUDGE)
        if verdict["against"] != terms["against"]:
            raise RecordRefused(409, FIGURE_CHANGED, latest)
        if verdict["word"] not in terms["words"]:
            raise RecordRefused(422, ONLY_CANT_JUDGE)
    elif terms["words"]:
        raise RecordRefused(409, FIGURE_NOW_HELD, latest)
    return follow_ups.save_closing(folder, [], {
        "parent_note_id": payload["parent_note_id"], "about": {"kind": "release", "id": round_id},
        "closes": payload["closes"], "text": payload["text"]}, account, clock, [], ledger=ROUNDS,
        extra={"verdict": verdict})
