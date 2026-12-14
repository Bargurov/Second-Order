"""The words a manual event's read gives in sentences (manual-event-view-0.1): what a version changed, in one short
sentence grouped by kind, and the newer-data hint lines, with dates as the pages write them ("11 Nov 2026", "the week
ending 6 Nov 2026"). The feed row and the event page show these same sentences; the event page lists each finding
apart from the structured findings beside them. No figure is in a sentence, and nothing names the crack.

Pure functions: nothing here reads, writes, fetches or calls a model.
"""
from datetime import date

from .fuels_changes import LABELS

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
KINDS = ("price", "weekly")
NOUN = {"price": "prices", "weekly": "weekly supply figures"}
REASON_WORDS = {"new_observation": "New observation", "corrected_value": "Corrected value", "new_source": "New source"}
PINNED = "since this version was pinned"


def day_words(day: str) -> str:
    """"2026-11-11" (or an instant whose first ten characters are that day) as "11 Nov 2026"."""
    value = date.fromisoformat(day[:10])
    return f"{value.day} {MONTHS[value.month - 1]} {value.year}"


def _when(kind: str, days: list[str], *, through: bool) -> str:
    """The dates of a group: through its latest ("11 Nov 2026", "the week ending 6 Nov 2026"), or each date it names,
    one or a span ("on 3 Nov 2026", "from 3 Nov 2026 to 4 Nov 2026", "for the week ending 6 Nov 2026")."""
    first, last = day_words(min(days)), day_words(max(days))
    if kind == "weekly":
        if through:
            return f"the week ending {last}"
        return f"for the week ending {last}" if first == last else f"for the weeks ending {first} to {last}"
    if through:
        return last
    return f"on {last}" if first == last else f"from {first} to {last}"


def _groups(findings: list[dict]) -> list[tuple[str, list[dict]]]:
    return [(kind, [one for one in findings if one["kind"] == kind]) for kind in KINDS
            if any(one["kind"] == kind for one in findings)]


def _name(kind: str, group: list[dict]) -> str:
    """One series: its label; several: the kind's noun."""
    series = {one["series"] for one in group}
    return group[0]["label"] if len(series) == 1 else NOUN[kind]


def _observed(kind: str, group: list[dict]) -> str:
    """"prices through 11 Nov 2026", "the first weekly supply figures, through the week ending 6 Nov 2026"; one series
    reads by its label ("Brent spot through 11 Nov 2026", "... , cited for the first time, through ...")."""
    when = _when(kind, [one["observed"] for one in group], through=True)
    name = _name(kind, group)
    if not all(one["first_time"] for one in group):
        return f"{name} through {when}"
    single = len({one["series"] for one in group}) == 1
    return f"{name}, cited for the first time, through {when}" if single else f"the first {name}, through {when}"


def what(reason: str, findings: list[dict]) -> str:
    """The one short sentence of a change, from its findings (manual_event_view.changes): "New observation: prices
    through 11 Nov 2026, and the first weekly supply figures, through the week ending 6 Nov 2026."; "Corrected value: NY
    Harbor ULSD spot on 3 Nov 2026."; "New source: <the report's title>."."""
    if reason == "new_source":
        titles = list(dict.fromkeys(one["title"] for one in findings))
        return f"{REASON_WORDS[reason]}: {'; '.join(titles)}."
    if reason == "new_observation":
        parts = [_observed(kind, group) for kind, group in _groups(findings)]
    else:
        parts = [f"{_name(kind, group)} {_when(kind, [one['observed'] for one in group], through=False)}"
                 for kind, group in _groups(findings)]
    return f"{REASON_WORDS[reason]}: {', and '.join(parts)}."


def price_lines(change: dict) -> list[str]:
    """The hint lines for a newer price snapshot (a fuels_changes.compare_snapshots result that is neither "same" nor
    "not_comparable"), in words: "Newer data is held: new prices through 11 Nov 2026 since this version was pinned.",
    "Newer data is held: EIA revised 2 prices already held, on 3 Nov 2026.", and a series not compared."""
    out = []
    if change["case"] in ("new", "new_and_revised"):
        out.append(f"Newer data is held: new prices through {day_words(change['new_through'])} {PINNED}.")
    if change["case"] in ("revised", "new_and_revised"):
        days = [day for _, day in change["revised"]]
        count = "1 price" if len(days) == 1 else f"{len(days)} prices"
        out.append(f"Newer data is held: EIA revised {count} already held, {_when('price', days, through=False)}.")
    out.extend(f"Not compared: {LABELS[role]} is not stored in both snapshots." for role in change["not_compared"])
    return out


def weekly_line(week: str, retrieved_on: str) -> str:
    """The hint line for a newer weekly snapshot that holds a later week, in words."""
    return (f"Newer data is held: new weekly figures through the week ending {day_words(week)}, retrieved on "
            f"{day_words(retrieved_on)}, {PINNED}.")
