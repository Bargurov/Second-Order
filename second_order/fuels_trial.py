"""The committed expectation trial file (fuels-trial-0.1) and the two times it gives each round.

content/fuels/expectation-trial.json is hand-edited: for each of two rounds (one EIA weekly release of WDISTUS1) it
gives the scheduled time and any postponements ("moves"). It is checked strictly on every read; a refusal names the
place. Nothing here fetches. The window closes at the earliest of the scheduled time and every move's time; the
expected time is the last move's, else the scheduled time.
"""
import hashlib
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import model_draft

ROOT = Path(__file__).resolve().parent.parent
TRIAL_VERSION = "fuels-trial-0.1"
SERIES_ID = "WDISTUS1"
TRIAL_PATH = ROOT / "content" / "fuels" / "expectation-trial.json"
ROUND_ID = re.compile(r"eia-weekly:([A-Z0-9]+):(\d{4}-\d{2}-\d{2})")
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
# The one written form of a time the round page also reads (frontend/src/round.ts isMoment): hh:mm and an offset
# [+-]hh:mm or Z. fromisoformat alone takes more (-0500, T10-05:00, the basic format, week dates), which the page
# refuses.
_INSTANT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?(Z|[+-]\d{2}:\d{2})", re.ASCII)
TOP_FIELDS = {"trial_version", "status", "series_id", "schedule_source", "rounds"}
SOURCE_FIELDS = {"title", "url", "read_on"}
ROUND_FIELDS = {"round", "week_ending", "scheduled", "moves", "not_held", "note"}
MOVE_FIELDS = {"to", "reason", "recorded_on"}
NOT_HELD_FIELDS = {"reason", "recorded_on"}


class TrialRefused(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def _check(ok: bool, place: str, problem: str) -> None:
    if not ok:
        raise TrialRefused(f"{place}: {problem}")


def _fields(value: object, names: set, place: str) -> dict:
    _check(isinstance(value, dict), place, "expected an object")
    _check(set(value) == names, place, "expected exactly its fields, none missing and none unexpected"
           if set(value) < names else "unexpected field or fields; expected exactly its fields")
    return value


def _text(value: object, place: str) -> str:
    _check(isinstance(value, str) and bool(value.strip()), place, "expected a non-empty text")
    return value


def _day(value: object, place: str) -> date:
    _check(isinstance(value, str) and _DAY.fullmatch(value) is not None, place, "expected a YYYY-MM-DD day")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise TrialRefused(f"{place}: expected a real YYYY-MM-DD day") from None


def instant(text: str) -> datetime:
    """An aware datetime as written, in the one form the round page also reads (_INSTANT); date-only, naive or any
    other text is refused."""
    if not isinstance(text, str) or _INSTANT.fullmatch(text) is None:
        raise TrialRefused("expected a time with an offset, such as 2026-11-04T10:30:00-05:00")
    try:
        value = datetime.fromisoformat(text)
    except ValueError:
        raise TrialRefused("expected a time with an offset, such as 2026-11-04T10:30:00-05:00") from None
    if value.tzinfo is None or value.utcoffset() is None or "T" not in text:
        raise TrialRefused("expected a time with an offset, such as 2026-11-04T10:30:00-05:00")
    return value


def _checked_instant(value: object, place: str, week_ending: date) -> None:
    try:
        moment = instant(value)  # type: ignore[arg-type]
    except TrialRefused as error:
        raise TrialRefused(f"{place}: {error.message}") from None
    _check(moment.astimezone(timezone.utc).date() > week_ending, place, "expected a time after its week ending")


def _check_round(value: object, number: int) -> date:
    place = f"round {number}"
    round_ = _fields(value, ROUND_FIELDS, place)
    _check(round_["round"] == number and type(round_["round"]) is int, f"{place}.round", f"expected {number}")
    week = _day(round_["week_ending"], f"{place} week_ending")
    _check(week.weekday() == 4, place, f"week_ending {round_['week_ending']} is not a Friday")
    _checked_instant(round_["scheduled"], f"{place} scheduled", week)
    moves = round_["moves"]
    _check(isinstance(moves, list), f"{place} moves", "expected a list")
    for index, one in enumerate(moves, 1):
        where = f"{place} move {index}"
        _fields(one, MOVE_FIELDS, where)
        _checked_instant(one["to"], f"{where} to", week)
        _text(one["reason"], f"{where} reason")
        _day(one["recorded_on"], f"{where} recorded_on")
    if round_["not_held"] is not None:
        held = _fields(round_["not_held"], NOT_HELD_FIELDS, f"{place} not_held")
        _text(held["reason"], f"{place} not_held reason")
        _day(held["recorded_on"], f"{place} not_held recorded_on")
    if round_["note"] is not None:
        _text(round_["note"], f"{place} note")
    return week


def check_trial(raw: object) -> dict:
    record = _fields(raw, TOP_FIELDS, "trial")
    _check(record["trial_version"] == TRIAL_VERSION, "trial_version", "expected the supported version")
    _check(record["status"] in ("proposed", "approved"), "status", "expected proposed or approved")
    _check(record["series_id"] == SERIES_ID, "series_id", f"expected {SERIES_ID}")
    source = _fields(record["schedule_source"], SOURCE_FIELDS, "schedule_source")
    _text(source["title"], "schedule_source title")
    _text(source["url"], "schedule_source url")
    if source["read_on"] is not None:
        _day(source["read_on"], "schedule_source read_on")
    approved = record["status"] == "approved"
    _check(not approved or source["read_on"] is not None, "schedule_source read_on", "expected a day once approved")
    rounds = record["rounds"]
    _check(isinstance(rounds, list), "rounds", "expected a list")
    _check(len(rounds) == 2 or (not approved and not rounds), "rounds",
           "expected two rounds" if approved else "expected no rounds or two rounds")
    weeks = [_check_round(one, number) for number, one in enumerate(rounds, 1)]
    if weeks:
        _check(weeks[1] - weeks[0] == timedelta(days=7), "round 2",
               "week_ending is not seven days after round 1's")
    return record


def load_trial(path: Path) -> tuple[dict, str]:
    """The checked trial and the SHA-256 of the file's bytes; TrialRefused names the place."""
    body = Path(path).read_bytes()
    try:
        raw = model_draft.strict_json(body)
    except model_draft.DraftRefused:
        raise TrialRefused("trial: the file is not strict JSON") from None
    return check_trial(raw), hashlib.sha256(body).hexdigest()


def round_id(series_id: str, week_ending: str) -> str:
    return f"eia-weekly:{series_id}:{week_ending}"


def find_round(trial: dict, round_id: str) -> dict | None:
    for round_ in trial["rounds"]:
        if round_id == f"eia-weekly:{trial['series_id']}:{round_['week_ending']}":
            return round_
    return None


def _utc(text: str) -> datetime:
    return instant(text).astimezone(timezone.utc)


def window_close(round_: dict) -> datetime:
    """The earliest of the scheduled time and every move's time."""
    return min(_utc(t) for t in [round_["scheduled"], *(m["to"] for m in round_["moves"])])


def expected_at(round_: dict) -> datetime:
    """The last move's time, else the scheduled time."""
    return _utc(round_["moves"][-1]["to"] if round_["moves"] else round_["scheduled"])
