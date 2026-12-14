"""A manual event on the Events home (desk-view-0.6): one event row in place of its reports' rows.

Each event comes from manual_event_view.summaries. Every member the feed lists leaves the feed and Older events, verified
or not, and is kept inside the event row. A verified member is the very item the Desk built for that report on its own
row (desk_news._item), unchanged, with its actions bound to its own Inbox id and its Also reported by, which comes from
the Desk's grouping by headline and never from the event's record. A member that does not verify (not held, or held at
another SHA-256 than its pin) is a line {"entry_id", "role", "state", "title", "item"}: its state, its title null, and
in "item" that same feed item, unchanged with its also, or null when the feed does not list the report; the page shows
it as "cannot be verified", with no action bound to a version the event does not pin. A verified member the feed does
not list is such a line in the state "not_listed", with the title of the version the event pins and its item null; the
row shows that title with "not in the feed".

The row is placed by the summary's placed_at with the Inbox rule of desk_news._record_list (within the window in the
feed, earlier under Older events, never later than now) and sorted by desk_news._order. An event that cannot be placed
(no core report verifies and no update was found, or its date is later than now) is not listed, and its reports keep
their rows, with one line in events_problem; so is an event refused at load (summaries_of). The row is its own source
("manual-event:<id>", "Manual event"): its topics, the filters and the facets look at every report inside it that
carries an item, verified or not, with that item's also (desk_news._rows). Its region is none, since no member gives it
one. It carries the summary's times (its reports' Published, the latest observation of each kind, the latest
retrieval, and how many core reports give the Published) and its chain link ({"id", "version", "path"}) unchanged, and
no citation (the Fuels view reads those apart).

Reads only: nothing here fetches, writes or calls a model.
"""
from datetime import date, datetime

from . import desk_news, manual_event_view, user_news
from .manual_events import Folders

PUBLISHER = "Manual event"
NOT_LISTED = "not_listed"
NO_MEASUREMENT = "None of its measurements can be verified on this machine."
NOT_READ = "The manual events could not be read on this machine ({error}); their reports are listed on their own rows."
REFUSED = "The manual event {id} could not be read: {problem}. Its reports are listed on their own rows."
UNPLACED = "The manual event {id} could not be placed in the feed: {why}. Its reports are listed on their own rows."
NO_CORE = "none of its core reports can be verified"
LATER = "its date is later than now"


def summaries_of(folders: Folders | None) -> tuple[list[dict], str | None]:
    """(the events as manual_event_view.summaries lists them, the events' problem): one line for each event refused at
    load, or one line with the exception's class when the events cannot be read at all. None reads no event."""
    if folders is None:
        return [], None
    try:
        reply = manual_event_view.summaries(folders)
    except Exception as exc:  # noqa: BLE001 - the reports stay on their own rows; the line says why
        return [], NOT_READ.format(error=type(exc).__name__)
    lines = [REFUSED.format(id=refused["id"], problem=refused["problem"].rstrip(".")) for refused in reply["refused"]]
    return reply["events"], " ".join(lines) or None


def _place(summary: dict, now: datetime, today: date) -> str | None:
    """"items" or "older" by placed_at, as desk_news._record_list places an Event Inbox entry; None when it has no
    date or a date later than now."""
    at = summary["placed_at"]
    if at is None:
        return None
    if (today - desk_news.utc_day(at)).days <= desk_news.WINDOW_DAYS:
        return "items" if datetime.fromisoformat(at) <= now else None
    return "older"


def _line(member: dict, listed: dict[str, dict]) -> dict:
    """A member inside the event: its own feed item, unchanged, when it verifies; else its entry id, role, state, the
    pinned version's title (None for a member that does not verify) and that feed item (unchanged, or None when the feed
    does not list it)."""
    if member["state"] == manual_event_view.VERIFIED and member["entry_id"] in listed:
        return listed[member["entry_id"]]
    state = NOT_LISTED if member["state"] == manual_event_view.VERIFIED else member["state"]
    return {"entry_id": member["entry_id"], "role": member["role"], "state": state,
            "title": member["title"] if state == NOT_LISTED else None, "item": listed.get(member["entry_id"])}


def _event(summary: dict, listed: dict[str, dict]) -> dict:
    lines = {"core": [], "background": []}
    for member in summary["members"]:
        lines[member["role"]].append(_line(member, listed))
    verified = any(member["state"] == manual_event_view.VERIFIED for member in summary["members"])
    ident = f"event:{summary['id']}"
    event = {"id": ident, "record": "event", "entry_id": ident, "source": f"manual-event:{summary['id']}",
             "publisher": PUBLISHER, "short_name": PUBLISHER, "title": summary["title"], "at": summary["placed_at"],
             "at_basis": "published", "undated": False, "topics": [], "region": None, "path": summary["path"],
             "version": summary["version"], "versions": summary["versions"], "update": summary["update"],
             "times": summary["times"], "chain": summary["chain"], "members": lines["core"], "background": lines["background"],
             "faults": [NO_MEASUREMENT] if verified and not summary["verifies"] else []}
    topics: dict[str, dict] = {}
    for row in desk_news._rows(event):  # Every report inside that carries an item, verified or not.
        for topic in row["topics"]:
            topics.setdefault(topic["interest"], topic)
    order = [interest.slug for interest in user_news.INTERESTS]
    event["topics"] = sorted(topics.values(), key=lambda topic: order.index(topic["interest"]))
    return event


def merge(items: list[dict], older: list[dict], summaries: list[dict], now: datetime,
          today: date) -> tuple[list[dict], list[dict]]:
    """(items, older) with each event placed as one row and the rows of its members the feed lists, verified or not,
    taken inside it."""
    listed = {item["entry_id"]: item for item in items + older}
    taken: set[str] = set()
    events: dict[str, list[dict]] = {"items": [], "older": []}
    for summary in summaries:
        place = _place(summary, now, today)
        if place is None:
            continue
        events[place].append(_event(summary, listed))
        taken |= {member["entry_id"] for member in summary["members"] if member["entry_id"] in listed}

    def kept(rows: list[dict]) -> list[dict]:
        return [item for item in rows if item["entry_id"] not in taken]

    return (sorted(kept(items) + events["items"], key=desk_news._order),
            sorted(kept(older) + events["older"], key=desk_news._order))


def problem(given: str | None, summaries: list[dict], now: datetime, today: date) -> str | None:
    """The news area's events_problem: the lines it was given (the events refused at load), then one line for each
    event that cannot be placed."""
    lines = [given] if given else []
    lines += [UNPLACED.format(id=summary["id"], why=NO_CORE if summary["placed_at"] is None else LATER)
              for summary in summaries if _place(summary, now, today) is None]
    return " ".join(lines) or None
