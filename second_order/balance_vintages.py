"""Choosing the vintage of a period balance: first held, later, and what revised in between.

A vintage is one retrieval of the publisher's figures, already assembled by an adapter with the source of each input;
this module reads no file and no clock. It decides which vintages hold a period, which held it first and which holds it
latest (each with its sources), lists the identity inputs whose value changed between them, and says why a period is
withheld when no single vintage can be used.
"""

from datetime import date, timedelta

from .balance_engine import exact, period_balance

SELECTION_VERSION = "balance-vintages-0.1"


def _holds(table: dict, role: str, days: list) -> bool:
    values = table.get(role) or {}
    return all(day.isoformat() in values for day in days)


def _holds_period(definition: dict, vintage: dict, period: date) -> bool:
    return not _missing(definition, vintage, period)


def _days(definition: dict, role: str, period: date) -> list:
    days = [period]
    if role == definition["stock"]["role"]:
        days.append(period - timedelta(days=definition["period"]["length_days"]))
    return days


def _roles(definition: dict) -> list:
    return [definition["stock"]["role"]] + [term["role"] for term in definition["terms"]]


def _missing(definition: dict, vintage: dict, period: date) -> list:
    return [role for role in _roles(definition) if not _holds(vintage["table"], role, _days(definition, role, period))]


def _entry(definition: dict, vintage: dict, period: date) -> dict:
    return {"vintage": vintage["id"], "retrieved_at": vintage["retrieved_at"],
            "release_date": vintage["release_date"], "sources": dict(vintage["sources"]),
            "balance": period_balance(definition, vintage["table"], period)}


def _revisions(definition: dict, first: dict, later: dict, period: date) -> list:
    previous = period - timedelta(days=definition["period"]["length_days"])
    stock = definition["stock"]["role"]
    places = [(stock, period), (stock, previous)] + [(term["role"], period) for term in definition["terms"]]
    found = []
    for role, day in places:
        key = day.isoformat()
        one, other = first["table"][role][key], later["table"][role][key]
        value = None if one is None else exact(one, f"{first['id']} {role} {key}")
        changed = None if other is None else exact(other, f"{later['id']} {role} {key}")
        if value != changed:
            found.append({"role": role, "week": day, "first": one, "later": other})
    return found


def _problems(definition: dict, vintages: list, period: date) -> list:
    mixed = [v for v in vintages if v["mixed"] is not None and _holds_period(definition, v, period)]
    if mixed:
        return [{"code": "mixed_vintage", "vintage": v["id"], "latest_weeks": dict(v["mixed"])} for v in mixed]
    roles = _roles(definition)
    plain = [v for v in vintages if v["mixed"] is None]
    held = {v["id"]: [role for role in roles if _holds(v["table"], role, _days(definition, role, period))]
            for v in plain}
    if all(any(role in held[v["id"]] for v in plain) for role in roles):
        listed = [{"vintage": v["id"], "release_date": v["release_date"], "roles": held[v["id"]]}
                  for v in plain if held[v["id"]]]
        dates = sorted({v["release_date"] for v in plain if v["release_date"] is not None})
        return [{"code": "mixed_vintage", "vintages": listed, "release_dates": dates}]
    return [{"code": "not_held", "role": role} for role in roles
            if not any(role in held[v["id"]] for v in plain)]


def select(definition: dict, vintages: list[dict], period: date) -> dict:
    """The first-held and later vintages of a period with their balances and revisions, or why it is withheld."""
    candidates = [v for v in vintages if v["mixed"] is None and _holds_period(definition, v, period)]
    for vintage in candidates:
        if vintage["retrieved_at"].tzinfo is None or vintage["retrieved_at"].utcoffset() is None:
            raise ValueError(f"{vintage['id']}: expected a timezone-aware retrieval time")
    if not candidates:
        return {"selection_version": SELECTION_VERSION, "period": period, "state": "withheld",
                "first_held": None, "later": None, "revisions": [],
                "problems": _problems(definition, vintages, period)}
    ordered = sorted(candidates, key=lambda v: (v["retrieved_at"], v["id"]))
    first, later = ordered[0], ordered[-1]
    revisions = [] if first is later else _revisions(definition, first, later, period)
    return {"selection_version": SELECTION_VERSION, "period": period, "state": "selected",
            "first_held": _entry(definition, first, period), "later": _entry(definition, later, period),
            "revisions": revisions, "problems": []}
