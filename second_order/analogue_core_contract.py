"""The contract between the period-neutral analogue core and the domains that supply its tables.

A domain gives the core a calendar, a state table and an outcome table. This module defines their shapes and refuses
malformed tables. It knows no frequency, no domain and no file. Values are Fractions, never floats; availability
instants are timezone-aware UTC datetimes.

An outcome entry carries no availability of its own: the core counts the outcome at (c, h) as known when the state at
c+h is known. The domain must therefore date each state no earlier than every series the state reads and every
followed series it reports for that period.
"""
from datetime import date, datetime, time, timedelta, timezone
from fractions import Fraction
from typing import Protocol, runtime_checkable

CAUSES = ("before_history", "gap", "break")
PRECISIONS = ("instant", "rule", "day", "month")
STATE_KEYS = ("values", "problem", "cause", "inputs", "available")  # the state shape: every key is required


class CoreRefused(ValueError):
    """A table or request the core will not use. status: 409 refused, 422 malformed, 500 invalid file."""

    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.status = status


@runtime_checkable
class Calendar(Protocol):
    name: str
    cycle: int | None  # seasons per cycle (52, 12 or 4), or None for no season

    def shift(self, period: date, k: int) -> date: ...

    def steps(self, start: date, end: date) -> int: ...

    def label(self, period: date) -> str: ...

    def season_distance(self, candidate: date, target: date) -> tuple[int, int] | None: ...

    def season_anchor(self, year: int, target: date) -> date: ...


def _refuse(message: str) -> CoreRefused:
    return CoreRefused(message, 422)


def _check_fractions(mapping, where: str) -> None:
    if not isinstance(mapping, dict):
        raise _refuse(f"{where} must be a mapping")
    for key, value in mapping.items():
        if not isinstance(value, Fraction):
            raise _refuse(f"{where}: {key} must be a Fraction, not {type(value).__name__}")


def available_instant(available: dict) -> datetime:
    """The aware UTC instant from which a state or outcome is known. A day or month is known at its last instant."""
    if not isinstance(available, dict):
        raise _refuse("availability must be a mapping")
    precision, at = available.get("precision"), available.get("at")
    if precision not in PRECISIONS:
        raise _refuse(f"availability precision must be one of {', '.join(PRECISIONS)}, not {precision!r}")
    if precision in ("instant", "rule"):
        if not isinstance(at, datetime) or at.tzinfo is None or at.utcoffset() is None:
            raise _refuse(f"availability at {at!r} must be a datetime with a time zone")
        return at.astimezone(timezone.utc)
    if isinstance(at, datetime) or not isinstance(at, date):
        raise _refuse(f"availability at {at!r} must be a date for precision {precision}")
    if precision == "month":
        following = date(at.year + at.month // 12, at.month % 12 + 1, 1)
        last_day = following - timedelta(days=1)
    else:
        last_day = at
    return datetime.combine(last_day, time.max, tzinfo=timezone.utc)


def _check_period(period, where: str) -> None:
    """A period key is a date, never a datetime (whose comparison with a date fails) and never text."""
    if isinstance(period, datetime) or not isinstance(period, date):
        raise _refuse(f"{where} period {period!r} must be a date, not {type(period).__name__}")


def _whole(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _check_inputs(inputs, where: str) -> None:
    """Exact input observations: a frozenset of (series, figure, period) as (str, str, date) tuples."""
    if not isinstance(inputs, frozenset):
        raise _refuse(f"{where} inputs must be a frozenset")
    for item in inputs:
        if not (isinstance(item, tuple) and len(item) == 3 and isinstance(item[0], str) and isinstance(item[1], str)
                and isinstance(item[2], date) and not isinstance(item[2], datetime)):
            raise _refuse(f"{where} has an input that is not (series, figure, period) as (text, text, date)")


def check_states(states: dict, matched: list[str]) -> dict:
    """Return the states, or refuse (422) naming the period that breaks the contract."""
    if not isinstance(states, dict):
        raise _refuse("states must be a mapping from period to entry")
    for period, entry in states.items():
        _check_period(period, "state")
        where = f"state {period}"
        if not isinstance(entry, dict):
            raise _refuse(f"{where} must be a mapping")
        lacking = [key for key in STATE_KEYS if key not in entry]
        if lacking:
            raise _refuse(f"{where} lacks {', '.join(lacking)}: a state holds {', '.join(STATE_KEYS)}")
        _check_fractions(entry["values"], f"{where} values")
        problem, cause = entry["problem"], entry["cause"]
        if problem is None:
            if cause is not None:
                raise _refuse(f"{where} has a cause but no problem")
            missing = [fid for fid in matched if fid not in entry["values"]]
            if missing:
                raise _refuse(f"{where} is a full state but lacks {', '.join(missing)}")
        else:
            if not isinstance(problem, str):
                raise _refuse(f"{where} problem must be text")
            if cause not in CAUSES:
                raise _refuse(f"{where} has a problem with cause {cause!r}; it must be one of {', '.join(CAUSES)}")
        _check_inputs(entry["inputs"], where)
        for item in entry["inputs"]:
            if item[2] > period:
                raise _refuse(f"{where} reads {item[0]} at {item[2].isoformat()}, after its own period")
        available_instant(entry["available"])
    return states


def _check_context(context, where: str) -> None:
    if not isinstance(context, dict):
        raise _refuse(f"{where} context must be a mapping")
    for name, value in context.items():
        if not isinstance(value, (Fraction, str)):
            raise _refuse(f"{where} context {name} must be a Fraction or text, not {type(value).__name__}")


def _check_followed(entry: dict, followed: dict, where: str) -> None:
    """A held entry keyed by other ids than the method follows would leave every summary empty: refuse it."""
    for field, ids in (("levels", "features"), ("changes", "features"), ("series_changes", "series")):
        if set(entry[field]) != set(followed[ids]):
            raise _refuse(f"{where} {field} hold {', '.join(sorted(entry[field])) or 'nothing'}, but the method "
                          f"follows the {ids} {', '.join(followed[ids]) or '(none)'}")


def check_outcomes(outcomes: dict, horizons: list[int], window: dict | None = None,
                   followed: dict | None = None) -> dict:
    """Return the outcomes, or refuse. A held entry measures whole periods {first, last} with last = its horizon.
    With a window {first, last}, a held entry that measures outside it is 409. With the followed ids
    {"features": [...], "series": [...]}, a held entry's levels and changes are keyed by the followed features and its
    series changes by the followed series (422 otherwise)."""
    if not isinstance(outcomes, dict):
        raise _refuse("outcomes must be a mapping from period to horizons")
    for period, by_horizon in outcomes.items():
        _check_period(period, "outcomes")
        if not isinstance(by_horizon, dict):
            raise _refuse(f"outcomes {period} must be a mapping from horizon to entry")
        for key in by_horizon:
            if key not in {str(h) for h in horizons}:
                raise _refuse(f"outcomes {period} has horizon {key}, which is not a declared horizon")
        for h in horizons:
            entry = by_horizon.get(str(h))
            where = f"outcome {period} +{h}"
            if not isinstance(entry, dict):
                raise _refuse(f"{where} is missing")
            held = entry.get("held")
            if held is False:
                if not isinstance(entry.get("reason"), str) or not entry["reason"]:
                    raise _refuse(f"{where} is not held and gives no reason")
                continue
            if held is not True:
                raise _refuse(f"{where} must be held (True) or not held (False)")
            for field in ("levels", "changes", "series_changes"):
                _check_fractions(entry.get(field), f"{where} {field}")
            _check_inputs(entry.get("inputs"), where)
            if "context" in entry:
                _check_context(entry["context"], where)
            measures = entry.get("measures")
            if not (isinstance(measures, dict) and _whole(measures.get("first"))
                    and _whole(measures.get("last")) and measures["first"] <= measures["last"]):
                raise _refuse(f"{where} must state the periods it measures as whole numbers first <= last")
            if measures["last"] != h:
                raise _refuse(f"{where} measures periods {measures['first']}..{measures['last']}; an entry at "
                              f"horizon {h} measures up to period {h}")
            if followed is not None:
                _check_followed(entry, followed, where)
            if window is not None and (measures["first"] < window["first"] or measures["last"] > window["last"]):
                raise CoreRefused(
                    f"outcome {period.isoformat()} at horizon {h} measures periods "
                    f"{measures['first']}..{measures['last']}, outside the declared window "
                    f"{window['first']}..{window['last']}", 409)
    return outcomes
