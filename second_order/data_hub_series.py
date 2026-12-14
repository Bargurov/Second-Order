"""The Data Hub series engine: pure functions over a list of vintages.

No file or network access and no other second_order import. Design: docs/superpowers/specs/
2026-12-13-economic-data-hub-design.md, section 5.2a (four times, never merged) and 5.3 (engines).

A vintage is a plain dict:
  {"vintage_id": str, "kind": "snapshot" | "history_file" | "package" | "cbs_version",
   "source": str | None, "retrieved_at": str (ISO, UTC, as stored), "published": str | None,
   "published_basis": str | None, "server_last_modified": str | None, "provider_prepared": str | None,
   "window": [start, end] | None, "state": "stored" | "refused" | "unverifiable",
   "problem": str | None, "record_changed": bool, "observations": [[period, value_text | None], ...]}
Periods are "YYYY-MM-DD" for daily and weekly series and "YYYY-MM" for monthly ones. A period repeated inside one
vintage raises ValueError: the engine never collapses or overwrites an original observation.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Callable

CONDITIONS = ("unverifiable", "never_requested", "refused", "outside_window", "missing_in_comparable",
              "not_listed", "provider_null", "null_to_value", "value_to_null", "revised", "held")


# ---- small helpers -------------------------------------------------------------------------------------------

def _day(text: str) -> date:
    """A period or window bound as a date; a month "YYYY-MM" stands for its first day."""
    if len(text) == 7:
        return date(int(text[:4]), int(text[5:7]), 1)
    return date.fromisoformat(text)


def _instant(text: str) -> datetime:
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _order_key(vintage: dict) -> tuple:
    return (_instant(vintage["retrieved_at"]), vintage["vintage_id"])


class _Prep:
    """One vintage with its period map, parsed window and order key, built once per call."""

    def __init__(self, vintage: dict):
        self.vintage = vintage
        self.listings = _listings(vintage)
        window = vintage.get("window")
        self.bounds = None if window is None else (_day(window[0]), _day(window[1]))
        self.key = _order_key(vintage)

    def covers(self, day: date) -> bool:
        return self.bounds is None or self.bounds[0] <= day <= self.bounds[1]


def _prepare(vintages: list[dict]) -> list[_Prep]:
    return sorted((_Prep(v) for v in vintages), key=lambda p: p.key)


def _listings(vintage: dict) -> dict[str, str | None]:
    """Period to value text, as the vintage lists it. A repeated period is an error, never a silent choice."""
    out: dict[str, str | None] = {}
    for period, value in vintage["observations"]:
        if period in out:
            raise ValueError(f"Vintage {vintage['vintage_id']} lists period {period} more than once.")
        out[period] = value
    return out


def _number(value: str, vintage_id: str, period: str) -> Decimal:
    try:
        number = Decimal(value)
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError(f"Vintage {vintage_id}, period {period}: value {value!r} is not a decimal number.")
    if not number.is_finite():
        raise ValueError(f"Vintage {vintage_id}, period {period}: value {value!r} is not a decimal number.")
    return number


def _stored(vintages: list[dict]) -> list[dict]:
    return [v for v in vintages if v["state"] == "stored"]


# ---- periods and coverage ------------------------------------------------------------------------------------

def expected_periods(frequency: str, start: str, end: str) -> list[str]:
    if frequency == "monthly":
        first, last = _day(start), _day(end)
        out, year, month = [], first.year, first.month
        while (year, month) <= (last.year, last.month):
            out.append(f"{year:04d}-{month:02d}")
            year, month = (year + 1, 1) if month == 12 else (year, month + 1)
        return out
    if frequency not in ("daily", "weekly"):
        raise ValueError(f"Unknown frequency {frequency!r}.")
    wanted = 4 if frequency == "weekly" else None
    day, last, out = _day(start), _day(end), []
    while day <= last:
        if (day.weekday() == wanted) if wanted is not None else (day.weekday() < 5):
            out.append(day.isoformat())
        day += timedelta(days=1)
    return out


def coverage(vintages: list[dict]) -> dict:
    """First and last period listed, distinct periods listed, those whose newest listing is null, newest retrieval
    (as stored) and stored vintages, over stored vintages only."""
    stored = sorted(_stored(vintages), key=_order_key)
    newest: dict[str, str | None] = {}
    for vintage in stored:
        newest.update(_listings(vintage))
    periods = sorted(newest, key=_day)
    return {
        "first": periods[0] if periods else None,
        "last": periods[-1] if periods else None,
        "count": len(periods),
        "nulls": sum(1 for p in periods if newest[p] is None),
        "newest_retrieved_at": stored[-1]["retrieved_at"] if stored else None,
        "vintages": len(stored),
    }


def quality(vintages: list[dict], frequency: str, closures: set[str]) -> dict | None:
    """Count periods, never values. A gap concerns the newest comparable listing, a revision any two
    distinct numbers held for that period. Never extrapolate beyond observations or across unrequested windows."""
    stored = _stored(vintages)
    preps = _prepare([v for v in stored if not v.get("terms_changed")])
    if stored and not preps:
        return None
    listed = {period for p in preps for period in p.listings}
    expected = set(expected_periods(frequency, min(listed), max(listed))) if listed else set()
    missing, revised, last_value = [], [], None
    for period in sorted(expected | listed):
        day = _day(period)
        history = {}
        for p in preps:
            if not p.covers(day):
                continue
            text = p.listings.get(period)
            number = None if text is None else _number(text, p.vintage["vintage_id"], period)
            received = p.key[0]
            if received in history and history[received] != number:
                return None  # a file id cannot establish which of two simultaneous receipts came later
            history[received] = number
        if not history:
            continue
        if len(set(history.values()) - {None}) > 1:
            revised.append(period)
        if next(reversed(history.values())) is not None:
            last_value = period
        elif period in expected and period not in closures:
            missing.append(period)
    return {"missing": len(missing), "latest_missing": missing[-1] if missing else None,
            "revised": len(revised), "latest_revised": revised[-1] if revised else None, "last_value": last_value}


def first_held(vintages: list[dict]) -> dict[str, str]:
    """Period to the retrieved_at text of the earliest verified vintage that lists it, a null included."""
    out: dict[str, str] = {}
    for prep in _prepare(_stored(vintages)):
        for period in prep.listings:
            out.setdefault(period, prep.vintage["retrieved_at"])
    return out


def held_by(vintages: list[dict], instant: datetime) -> list[dict]:
    return [v for v in vintages if _instant(v["retrieved_at"]) <= instant]


# ---- conditions ----------------------------------------------------------------------------------------------

def _nearest_window(preps: list[_Prep], period: str) -> list[str] | None:
    target = _day(period)
    best, best_key = None, None
    for prep in preps:
        if prep.bounds is None:
            continue
        low, high = prep.bounds
        distance = (low - target).days if target < low else (target - high).days
        key = (distance, -prep.key[0].timestamp())
        if best_key is None or key < best_key:
            best, best_key = list(prep.vintage["window"]), key
    return best


def _one_condition(preps: list[_Prep], period: str, closure: Callable[[str], str | None]) -> dict:
    """preps are in retrieval order, so every list taken from them is already oldest first."""
    if not preps:
        return {"condition": "never_requested", "detail": {}}
    day = _day(period)
    covering = [p for p in preps if p.covers(day)]
    if not covering:
        return {"condition": "outside_window", "detail": {"nearest_window": _nearest_window(preps, period)}}
    stored = [p for p in covering if p.vintage["state"] == "stored"]
    unchecked = [p for p in covering if p.vintage["state"] == "unverifiable"]
    if not any(period in p.listings for p in stored) and unchecked:
        return {"condition": "unverifiable",
                "detail": {"vintage_ids": [p.vintage["vintage_id"] for p in unchecked],
                           "problem": unchecked[-1].vintage["problem"]}}
    if not stored and not unchecked:
        newest = covering[-1].vintage
        return {"condition": "refused",
                "detail": {"vintage_id": newest["vintage_id"], "problem": newest["problem"],
                           "record_changed": newest["record_changed"]}}
    listed = [p for p in stored if period in p.listings]
    missing = [p for p in stored if period not in p.listings]
    if listed and missing:
        return {"condition": "missing_in_comparable",
                "detail": {"missing_from": [p.vintage["vintage_id"] for p in missing],
                           "listed_in": [p.vintage["vintage_id"] for p in listed]}}
    if not listed:
        return {"condition": "not_listed", "detail": {"closure": closure(period)}}
    history = [[p.vintage["vintage_id"], p.vintage["retrieved_at"], p.listings[period]] for p in listed]
    numbers = [_number(value, vid, period) for vid, _, value in history if value is not None]
    nulls = len(history) - len(numbers)
    if not numbers:
        return {"condition": "provider_null", "detail": {"history": history}}
    differ = len(set(numbers)) > 1
    if nulls:
        transitions = []
        for (a, _, old), (b, _, new) in zip(history, history[1:]):
            if (old is None) != (new is None):
                transitions.append({"from": a, "to": b, "kind": "null_to_value" if old is None else "value_to_null"})
        kind = "null_to_value" if history[-1][2] is not None else "value_to_null"
        return {"condition": kind,
                "detail": {"history": history, "transitions": transitions, "numbers_differ": differ}}
    if differ:
        return {"condition": "revised", "detail": {"history": history}}
    return {"condition": "held", "detail": {"history": history}}


def conditions(vintages: list[dict], periods: list[str],
               closure: Callable[[str], str | None]) -> dict[str, dict]:
    preps = _prepare(vintages)
    return {period: _one_condition(preps, period, closure) for period in periods}


# ---- revisions, pairs, timeline ------------------------------------------------------------------------------

def revisions(older: dict, newer: dict) -> dict:
    old, new = _listings(older), _listings(newer)
    changed, null_to_value, value_to_null = [], [], []
    common = [p for p in old if p in new]
    for period in sorted(common, key=_day):
        before, after = old[period], new[period]
        if before is None and after is None:
            continue
        if before is None:
            null_to_value.append([period, after])
        elif after is None:
            value_to_null.append([period, before])
        elif _number(before, older["vintage_id"], period) != _number(after, newer["vintage_id"], period):
            changed.append([period, before, after])
    return {
        "older": older["vintage_id"], "newer": newer["vintage_id"], "common": len(common),
        "changed": changed, "null_to_value": null_to_value, "value_to_null": value_to_null,
        "only_older": sorted((p for p in old if p not in new), key=_day),
        "only_newer": sorted((p for p in new if p not in old), key=_day),
    }


def _overlap(a: dict, b: dict) -> bool:
    if a.get("window") is None or b.get("window") is None:
        return True
    return _day(a["window"][0]) <= _day(b["window"][1]) and _day(b["window"][0]) <= _day(a["window"][1])


def default_pair(vintages: list[dict]) -> tuple[str, str] | None:
    stored = sorted(_stored(vintages), key=_order_key, reverse=True)
    if not stored:
        return None
    newest = stored[0]
    for other in stored[1:]:
        if _overlap(newest, other):
            return (newest["vintage_id"], other["vintage_id"])
    return None


def timeline(vintages: list[dict]) -> list[dict]:
    return [{"vintage_id": v["vintage_id"], "window": v.get("window"), "retrieved_at": v["retrieved_at"],
             "published": v.get("published"), "published_basis": v.get("published_basis"),
             "state": v["state"], "source": v.get("source")}
            for v in sorted(vintages, key=_order_key)]
