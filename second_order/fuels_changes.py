"""What a refresh brought: two fuels snapshots compared by their observations of Brent, New York Harbor gasoline and
diesel, never by their retrieval time. Pure functions over snapshots as fuels_snapshots.load_all returns them: no
read, no write, no fetch."""
from __future__ import annotations

from typing import Literal

from . import fuels_snapshots
from .fuels_sources import SERIES

ROLES = ("brent", "gasoline", "diesel")
LABELS = {"brent": "Brent", "gasoline": "New York Harbor gasoline", "diesel": "New York Harbor diesel"}
OWNER = {"reading": "your reading's", "pin": "the pinned snapshot's", "note": "the note's snapshot's"}
SINCE = {"reading": "your reading", "pin": "this version was pinned", "note": "the note was written"}


def _entry(snapshot: dict, role: str) -> dict | None:
    entry = (snapshot.get("series") or {}).get(SERIES[role])
    return entry if isinstance(entry, dict) and entry.get("state") == "stored" else None


def _through(held: list[dict]) -> str | None:
    """The latest date every compared role holds; None when no role is compared or they share none."""
    if not held:
        return None
    shared = set.intersection(*(set(values) for values in held))
    return max(shared).isoformat() if shared else None


def _side(snapshot: dict, held: list[dict]) -> dict:
    return {"snapshot_id": snapshot.get("snapshot_id"), "retrieved_on": fuels_snapshots.retrieved_on(snapshot),
            "through": _through(held)}


def compare_snapshots(earlier: dict, later: dict) -> dict:
    not_compared, new_days, revised = [], set(), []
    before, after = [], []
    for role in ROLES:
        first, second = _entry(earlier, role), _entry(later, role)
        if first is None or second is None:
            not_compared.append(role)
            continue
        old, new = fuels_snapshots.values(first), fuels_snapshots.values(second)
        before.append(old)
        after.append(new)
        last = max(old) if old else None
        new_days |= {day for day in new if last is None or day > last}
        window = min(new) if new else None
        for day in old:
            if day in new:
                changed = old[day] != new[day]
            else:
                changed = window is not None and day >= window
            if changed:
                revised.append([role, day.isoformat()])
    if not before:
        case = "not_comparable"
    elif new_days and revised:
        case = "new_and_revised"
    elif new_days:
        case = "new"
    elif revised:
        case = "revised"
    else:
        case = "same"
    return {"case": case, "new_through": max(new_days).isoformat() if new_days else None,
            "new_days": len(new_days), "revised": sorted(revised), "not_compared": not_compared,
            "earlier": _side(earlier, before), "later": _side(later, after)}


def lines(change: dict, against: Literal["reading", "pin", "note"]) -> list[str]:
    out = []
    case = change["case"]
    if case == "same":
        compared = "the prices it could compare are" if change["not_compared"] else "the prices are"
        out.append(f"Requested again on {change['later']['retrieved_on']}; {compared} the same as "
                   f"{OWNER[against]}, through {change['later']['through']}.")
    if case in ("new", "new_and_revised"):
        out.append(f"New prices through {change['new_through']} since {SINCE[against]}.")
    if case in ("revised", "new_and_revised"):
        days = [day for _, day in change["revised"]]
        count = f"{len(days)} price" if len(days) == 1 else f"{len(days)} prices"
        when = f"on {days[0]}" if min(days) == max(days) else f"from {min(days)} to {max(days)}"
        out.append(f"EIA revised {count} already held, {when}.")
    out.extend(f"Not compared: {LABELS[role]} is not stored in both snapshots." for role in change["not_compared"])
    return out


def embedded(found: list[str]) -> str:
    """Lines as clauses inside one sentence (the Desk's "Newer data is held: ..."): each without its closing period, an
    ordinary first word in lower case while a name keeps its capitals ("EIA revised ..."), joined by "; "."""
    clauses = [line.rstrip(".") for line in found]
    return "; ".join(text[0].lower() + text[1:] if text[1:2].islower() else text for text in clauses)


def desk_lines(change: dict, against: Literal["reading", "pin"]) -> list[str]:
    since = "your reading" if against == "reading" else "the chain was pinned"
    out = []
    if change["case"] in ("new", "new_and_revised"):
        out.append(f"new prices since {since}")
    if change["case"] in ("revised", "new_and_revised"):
        out.append(f"revised prices since {since}")
    return out
