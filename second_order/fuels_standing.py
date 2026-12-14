"""The committed standing weekly round file (standing-round-0.1) and the rounds it computes.

content/fuels/standing-round.json is hand-edited: one rule (a weekday after each week ending, a clock time and a zone)
gives every EIA weekly release of WDISTUS1 its scheduled time, from `from_week` to `until_week`; exceptions (recorded
before the rule's day), moves (postponements) and not-held weeks are listed per week. It is checked strictly on every
read; a refusal names the place. This module only reads and computes: nothing here fetches. Each computed round has
the shape of a trial round (fuels_trial.ROUND_FIELDS), so the trial's window and expected-time functions apply.
"""
import hashlib
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import fuels_trial, model_draft
from .fuels_trial import (MOVE_FIELDS, NOT_HELD_FIELDS, ROOT, ROUND_FIELDS, SERIES_ID, SOURCE_FIELDS, TrialRefused,
                          _check, _checked_instant, _day, _fields, _text)

STANDING_VERSION = "standing-round-0.1"
STANDING_PATH = ROOT / "content" / "fuels" / "standing-round.json"
TOP_FIELDS = {"standing_version", "status", "series_id", "first_round", "from_week", "until_week", "rule",
              "schedule_source", "exceptions", "moves", "not_held"}
RULE_FIELDS = {"weekday", "days_after_week", "time", "zone"}
EXCEPTION_FIELDS = {"week_ending", "scheduled", "reason", "recorded_on"}
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def _friday(value: object, place: str) -> date:
    week = _day(value, place)
    _check(week.weekday() == 4, place, f"{value} is not a Friday")
    return week


def _clock(value: object, place: str) -> time:
    ok = isinstance(value, str) and len(value) == 5 and value[2] == ":" and value[:2].isdigit() \
        and value[3:].isdigit() and value.isascii()
    _check(ok, place, "expected a HH:MM time")
    hour, minute = int(value[:2]), int(value[3:])
    _check(hour < 24 and minute < 60, place, "expected a time from 00:00 to 23:59")
    return time(hour, minute)


def _check_rule(value: object) -> None:
    rule = _fields(value, RULE_FIELDS, "rule")
    days = rule["days_after_week"]
    _check(type(days) is int and 1 <= days <= 13, "rule days_after_week", "expected a whole number from 1 to 13")
    _check(rule["weekday"] == WEEKDAYS[(4 + days) % 7], "rule weekday",
           f"expected {WEEKDAYS[(4 + days) % 7]}, the day {days} days after a Friday")
    _clock(rule["time"], "rule time")
    _check(isinstance(rule["zone"], str) and bool(rule["zone"]), "rule zone", "expected a time zone name")
    try:
        ZoneInfo(rule["zone"])
    except (ZoneInfoNotFoundError, ValueError, OSError):
        raise TrialRefused("rule zone: expected a known time zone name") from None


def _week_list(record: dict, name: str, fields: set, first: date, last: date) -> list:
    """The checked entries of one per-week list: each in range and a Friday, no week twice."""
    entries = record[name]
    _check(isinstance(entries, list), name, "expected a list")
    seen = set()
    for index, one in enumerate(entries, 1):
        place = f"{name[:-1] if name.endswith('s') else name} {index}"
        _fields(one, fields, place)
        week = _friday(one["week_ending"], f"{place} week_ending")
        _check(first <= week <= last, f"{place} week_ending", "expected a week from from_week to until_week")
        if name != "moves":
            _check(week not in seen, f"{place} week_ending", "expected one entry for a week")
        seen.add(week)
        _text(one["reason"], f"{place} reason")
        _day(one["recorded_on"], f"{place} recorded_on")
        if "to" in one:
            _checked_instant(one["to"], f"{place} to", week)
    return entries


def check_standing(raw: object) -> dict:
    record = _fields(raw, TOP_FIELDS, "standing")
    _check(record["standing_version"] == STANDING_VERSION, "standing_version", "expected the supported version")
    _check(record["status"] in ("proposed", "approved"), "status", "expected proposed or approved")
    _check(record["series_id"] == SERIES_ID, "series_id", f"expected {SERIES_ID}")
    _check(type(record["first_round"]) is int and record["first_round"] >= 1, "first_round",
           "expected a whole number from 1")
    first = _friday(record["from_week"], "from_week")
    last = _friday(record["until_week"], "until_week")
    _check(last >= first, "until_week", "expected a week on or after from_week")
    _check_rule(record["rule"])
    source = _fields(record["schedule_source"], SOURCE_FIELDS, "schedule_source")
    _text(source["title"], "schedule_source title")
    _text(source["url"], "schedule_source url")
    if source["read_on"] is not None:
        _day(source["read_on"], "schedule_source read_on")
    _check(record["status"] != "approved" or source["read_on"] is not None, "schedule_source read_on",
           "expected a day once approved")
    for index, one in enumerate(_week_list(record, "exceptions", EXCEPTION_FIELDS, first, last), 1):
        week = date.fromisoformat(one["week_ending"])
        _checked_instant(one["scheduled"], f"exception {index} scheduled", week)
        zone = ZoneInfo(record["rule"]["zone"])
        day = min(rule_time(record, week).date(), datetime.fromisoformat(one["scheduled"]).astimezone(zone).date())
        _check(date.fromisoformat(one["recorded_on"]) < day, f"exception {index} recorded_on",
               f"expected a day before {day.isoformat()}, the earlier of the rule's day and the scheduled day; "
               "a later change is a move")
    _week_list(record, "moves", MOVE_FIELDS | {"week_ending"}, first, last)
    _week_list(record, "not_held", NOT_HELD_FIELDS | {"week_ending"}, first, last)
    return record


def load_standing(path: Path) -> tuple[dict, str]:
    """The checked standing file and the SHA-256 of the file's bytes; TrialRefused names the place."""
    body = Path(path).read_bytes()
    try:
        raw = model_draft.strict_json(body)
    except model_draft.DraftRefused:
        raise TrialRefused("standing: the file is not strict JSON") from None
    return check_standing(raw), hashlib.sha256(body).hexdigest()


def rule_time(record: dict, week: date) -> datetime:
    """The rule's scheduled time for the week ending `week`, aware, in the rule's zone."""
    rule = record["rule"]
    hour, minute = int(rule["time"][:2]), int(rule["time"][3:])
    return datetime.combine(week + timedelta(days=rule["days_after_week"]), time(hour, minute),
                            tzinfo=ZoneInfo(rule["zone"]))


def round_of(record: dict, week: date) -> dict:
    """The round for the week ending `week`, in the shape of a trial round."""
    text = week.isoformat()
    exception = next((one for one in record["exceptions"] if one["week_ending"] == text), None)
    held = next((one for one in record["not_held"] if one["week_ending"] == text), None)
    return {"round": record["first_round"] + (week - date.fromisoformat(record["from_week"])).days // 7,
            "week_ending": text,
            "scheduled": exception["scheduled"] if exception else rule_time(record, week).isoformat(),
            "moves": [{key: one[key] for key in MOVE_FIELDS} for one in record["moves"]
                      if one["week_ending"] == text],
            "not_held": {key: held[key] for key in NOT_HELD_FIELDS} if held else None,
            "note": exception["reason"] if exception else None}


def _opening(record: dict, week: date) -> datetime:
    """When the round for `week` opens: the previous week's window closing (its rule time for the first week)."""
    before = week - timedelta(days=7)
    if week == date.fromisoformat(record["from_week"]):
        return rule_time(record, before).astimezone(timezone.utc)
    return fuels_trial.window_close(round_of(record, before))


def listed_rounds(record: dict, now: datetime) -> list[dict]:
    """The rounds open at `now`, in order: each from the close of the previous week's window, to until_week."""
    rounds = []
    week, last = date.fromisoformat(record["from_week"]), date.fromisoformat(record["until_week"])
    while week <= last and _opening(record, week) <= now:
        rounds.append(round_of(record, week))
        week += timedelta(days=7)
    return rounds


def find_standing(record: dict, round_id: str, now: datetime) -> dict | None:
    for round_ in listed_rounds(record, now):
        if round_id == fuels_trial.round_id(record["series_id"], round_["week_ending"]):
            return round_
    return None


def check_after_trial(record: dict, trial: dict) -> None:
    """The standing file must start after the trial's last round."""
    weeks = [one["week_ending"] for one in trial["rounds"]]
    if weeks and date.fromisoformat(record["from_week"]) <= date.fromisoformat(max(weeks)):
        raise TrialRefused("standing from_week: expected a week after the trial's last round")
