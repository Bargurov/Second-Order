"""The pure arithmetic of a period balance: contributions, implied change, closure and rounding bound.

The engine receives an already-checked definition and a table of decimal text, and returns exact `Fraction` values.
It reads no file, uses no network and never touches a binary float. A period is withheld, with its problems listed,
when any input it needs is missing, null or inside a window the publisher marked not comparable.
"""

import re
from collections.abc import Mapping
from datetime import date, timedelta
from fractions import Fraction

ENGINE_VERSION = "balance-engine-0.1"

_DAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_NUMBER = re.compile(r"-?[0-9]+(\.[0-9]+)?")


def exact(value: object, where: str) -> Fraction:
    """The exact value of a decimal number given as ASCII text; any other shape is a caller error."""
    if not isinstance(value, str) or not value.isascii() or _NUMBER.fullmatch(value) is None:
        raise ValueError(f"{where}: expected a decimal number as text")
    return Fraction(value)


def rounding_bound(definition: dict) -> Fraction:
    """The most the closure residual can be from rounding alone, in the stock's unit."""
    half = Fraction(1, 2)
    bound = 2 * half * Fraction(1, 10) ** definition["stock"]["published_places"]
    length = definition["period"]["length_days"]
    for term in definition["terms"]:
        bound += length * half * Fraction(1, 10) ** term["published_places"]
    return bound


def _read(table: Mapping, role: str, day: date, problems: list) -> Fraction | None:
    """One input from the table: its exact value, or None with a problem recorded."""
    values = table.get(role)
    key = day.isoformat()
    if values is None or key not in values:
        problems.append({"code": "not_held", "role": role, "period": day, "window": None})
        return None
    raw = values[key]
    if raw is None:
        problems.append({"code": "null", "role": role, "period": day, "window": None})
        return None
    return exact(raw, f"{role} {key}")


def period_balance(definition: dict, table: Mapping[str, Mapping[str, str | None]], period: date) -> dict:
    """The balance of one period: contributions, implied change, residual, bound and whether it closes.

A problem's `period` is the date of the input it concerns: a stock window that covers the previous date reports it."""
    if type(period) is not date:
        raise ValueError("period: expected a date")
    length = definition["period"]["length_days"]
    weekday = definition["period"]["end_weekday"]
    if weekday is not None and _DAY_NAMES[period.weekday()] != weekday:
        raise ValueError(f"period: expected a period end on {weekday}")
    previous = period - timedelta(days=length)
    stock_role = definition["stock"]["role"]

    problems: list = []
    level = _read(table, stock_role, period, problems)
    before = _read(table, stock_role, previous, problems)
    rates = [_read(table, term["role"], period, problems) for term in definition["terms"]]

    term_roles = {term["role"] for term in definition["terms"]}
    for window in definition["not_comparable"]:
        first = date.fromisoformat(window["first_period"])
        last = date.fromisoformat(window["last_period"])
        for role in window["roles"]:
            if role != stock_role and role not in term_roles:
                continue
            day = None
            if first <= period <= last:
                day = period
            elif role == stock_role and first <= previous <= last:
                day = previous
            if day is not None:
                problems.append({"code": "not_comparable", "role": role, "period": day, "window": window["id"]})

    state = "withheld" if problems else "computed"
    contributions: list = [None] * len(rates)
    change = implied = residual = closes = None
    bound = rounding_bound(definition)
    if state == "computed":
        contributions = [length * term["sign"] * rate for term, rate in zip(definition["terms"], rates)]
        change = level - before
        implied = sum(contributions, Fraction(0))
        residual = change - implied
        closes = abs(residual) <= bound

    terms = [{"role": term["role"], "sign": term["sign"], "class": term["class"], "rate": rate,
              "contribution": contribution}
             for term, rate, contribution in zip(definition["terms"], rates, contributions)]
    return {"engine_version": ENGINE_VERSION, "definition_id": definition["id"], "period": period,
            "previous": previous, "state": state, "problems": problems,
            "stock": {"role": stock_role, "level": level, "previous_level": before, "change": change},
            "terms": terms, "implied_change": implied, "closure_residual": residual, "bound": bound,
            "closes": closes}
