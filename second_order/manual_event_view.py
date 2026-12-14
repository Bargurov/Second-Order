"""A manual fuels event read against what this machine holds (manual-event-view-0.1), and what each version changed.

Every read verifies, the chains' way. A member must be held in the Event Inbox at the content SHA-256 it was pinned
on (found as chain_compare._entry finds an entry: event_links.held_versions, then check_origin), and each quote and
period must be found, exactly, in that version's title or excerpt; a member's times are the Desk's
(news_reports.placed_time). A measurement's value and unit are read from the cited snapshot at the cited date, with that
snapshot's retrieval time, and only while the whole snapshot set verifies; beside them, what the existing views compute
(a weekly series' change on the week and five-year range, by the weekly view's own code) or a price's change since the
version before. Each value keeps its exact text for comparisons and carries `shown`, the figure as the Fuels page shows
it: a price rounded to its unit's places (fuels_crack.shown with fuels_sources.UNITS, the price tiles' rule), a weekly
figure exact (the weekly tiles print it so). Never anything for the crack. What does not verify says "cannot be
verified" on its own line; the rest stays.

`Updated` is derived here and never typed (spec section 6). A series cited at a later observation date, or for the
first time, is a new observation, dated by the retrieval of the snapshot now cited; the same series and date with
another value is a corrected value, dated likewise; a verified core quote that no core quote of the version before
matches, compared as text (quote_key), is a new source, dated by the first sighting of the pinned version of its
report. Each reason is given once per version, at the latest of its dates. Anything else gives none: wording, an
explanation, a link, a review, a snapshot id with the same values on the same dates, a member re-pinned at another
SHA-256 with the same quotes, a member added whose quote the version before already had, or a change that cannot be
verified. An event is placed by the later of its latest update and its newest core report's Published, so an update
never moves it earlier. Each change carries its findings (each series with its label and date, whether it is cited for
the first time, a corrected value's old and new figures as Fuels shows them; each new source's report and quote) and
one short sentence in words built from them (manual_event_words.what), which the feed row and the event page show.

Reads only: nothing here writes, fetches or calls a model.
"""
from datetime import date, datetime
from fractions import Fraction
from pathlib import Path
import re
import unicodedata

from . import (chain_view, event_inbox, event_links, fuels_changes, fuels_snapshots, fuels_sources,
               fuels_weekly_snapshots, fuels_weekly_sources, fuels_weekly_view, inbox_archive, manual_event_words,
               manual_events, news_reports, user_news)
from .fuels_crack import exact_text, shown as rounded
from .fuels_weekly_range import five_year_range
from .manual_events import EventRefused, Folders

VIEW_VERSION = "manual-event-view-0.1"
SUMMARIES_VERSION = "manual-events-0.1"
VERIFIED, CANNOT = "verified", "cannot_be_verified"
REASONS = ("new_observation", "corrected_value", "new_source")
INDEX_FIELDS = ("version", "file", "sha256", "published_on", "reviewed_on")

NOT_A_FEED = "This report is not an entry of an Event Inbox feed"
NOT_HELD = "This machine does not hold this report"
OTHER_VERSION = "This machine does not hold the version of this report the event was pinned on"
INBOX_UNREADABLE = "The Event Inbox cannot be read"
MEMBER_UNVERIFIED = "The report it quotes cannot be verified"
NOT_FOUND = {("quote",): "The quote is not in the version of its report the event was pinned on",
             ("period",): "The period is not in the version of its report the event was pinned on",
             ("quote", "period"): "Neither the quote nor the period is in the version of its report the event was "
                                  "pinned on"}
SNAPSHOT_NOT_HELD = "The snapshot {snapshot} is not on this machine"
SERIES_NOT_STORED = "The snapshot holds no stored series {series}"
NO_VALUE = "The snapshot holds no value of {series} on {observed}"
NO_EVENT = "No manual event has this id"
NO_VERSION = "This manual event has no version {version}"
WEEKLY_ROLES = {series: role for role, series in fuels_weekly_sources.SERIES.items()}

_FOLD = str.maketrans({"‘": "'", "’": "'", "‚": "'", "‛": "'",
                       "“": '"', "”": '"', "„": '"', "‟": '"',
                       "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "―": "-"})
_SPACES = re.compile(r"\s+")


def quote_key(text: str) -> str:
    """A quote as text, not bytes: NFKC, typographic quotes, apostrophes and dashes folded to their plain forms, runs of
    white space made one space, the ends trimmed, the case folded."""
    return _SPACES.sub(" ", unicodedata.normalize("NFKC", text).translate(_FOLD)).strip().casefold()


def _instant(text: str) -> datetime:
    return datetime.fromisoformat(text)


# ---------------------------------------------------------------- what this machine holds

def _held(folders: Folders) -> dict:
    """What one read holds: both snapshot sets, loaded once, and each pinned member, verified once."""
    return {"inbox": folders.inbox, "prices": fuels_snapshots.load_all(folders.fuels_snapshots),
            "weekly": fuels_weekly_snapshots.load_weekly(folders.fuels_weekly), "members": {}}


def _pinned(ref: str, content_sha256: str, inbox: Path) -> tuple[dict, tuple[str, str | None] | None]:
    """(the member's line without its role, the pinned version's (title, excerpt) or None when it is not held there).
    Its times are the Desk's for the same entry (desk_news._placed): news_reports.placed_time from the first sighting of
    the entry's first archived version, and updated_at, the first sighting of the pinned version when it is not the
    first."""
    entry_id = ref.removeprefix("inbox:")
    key = entry_id.split(":", 1)[0]
    line = {"ref": ref, "entry_id": entry_id, "source": key, "content_sha256": content_sha256, "state": CANNOT,
            "problem": None, "title": None, "link": None, "published": None, "at": None, "at_basis": None,
            "note": None, "stated_later": False, "stated_day": None, "first_seen_at": None, "updated_at": None,
            "version": None, "versions": None}
    if key not in event_inbox.SOURCES:
        return {**line, "problem": NOT_A_FEED}, None
    try:
        item, _, versions, _ = event_links.held_versions(inbox, entry_id)
        if item is None and not versions:
            return {**line, "problem": NOT_HELD}, None
        account = event_links.check_origin({"item_id": entry_id, "content_sha256": content_sha256}, inbox)
    except event_links.LinkRefused:  # Held, but not at the pinned version.
        return {**line, "problem": OTHER_VERSION}, None
    except (OSError, ValueError):
        return {**line, "problem": INBOX_UNREADABLE}, None
    shown = item if item is not None and inbox_archive.content_sha256(item) == content_sha256 \
        else versions[account["version"] - 1]
    first_seen = versions[0]["first_seen_at"] if versions else item["first_seen_at"]  # The Desk's first sighting.
    version = account["version"]
    published = user_news.published(shown["feed_timestamp"], event_inbox.SOURCES[key])
    return ({**line, "state": VERIFIED, "title": account["title"], "link": account["link"], "published": published,
             **news_reports.placed_time(published, first_seen), "first_seen_at": first_seen,
             "updated_at": versions[version - 1]["first_seen_at"] if version and version > 1 else None,
             "version": version, "versions": account["versions"]}, (shown["title"], shown["excerpt"]))


def _member(member: dict, held: dict) -> tuple[dict, tuple[str, str | None] | None]:
    key = (member["ref"], member["content_sha256"])
    if key not in held["members"]:
        held["members"][key] = _pinned(member["ref"], member["content_sha256"], held["inbox"])
    line, texts = held["members"][key]
    return {**line, "role": member["role"]}, texts


def _weekly_computed(series: str, values: dict, day: date) -> dict | None:
    """What the weekly view computes for a series, at the cited week rather than the latest: the change on the week
    (fuels_weekly_view._change: exact, with build or draw for a stock, or why there is none) and, for the series the
    page gives a range, the five-year range for that week with the position (fuels_weekly_range.five_year_range).
    None for a series the weekly record does not list."""
    role = WEEKLY_ROLES.get(series)
    if role is None:
        return None
    change, why = fuels_weekly_view._change(values, day, fuels_weekly_sources.KINDS[role])
    return {"week_change": change, "week_change_problem": why,
            "range": five_year_range(values, day, values[day]) if role in fuels_weekly_sources.RANGE_ROLES else None}


def shown(kind: str, unit: str | None, value: Fraction) -> str:
    """A figure as the Fuels page shows it: a price rounded half-even to its unit's places, as the price tiles and
    their changes are (fuels_crack.shown, fuels_sources.UNITS); a weekly figure, or a price in a unit the record does
    not list, exact, as the weekly tiles print it."""
    places = fuels_sources.UNITS.get(unit or "") if kind == "price" else None
    return exact_text(value) if places is None else rounded(value, places)


def _price_change(series: str, unit: str, value: Fraction, previous: list[dict] | None) -> dict | None:
    """The change from the version before's verified value of the same price series (its latest cited date), exact,
    each with its figure as Fuels shows it; None for a first version, or when the version before did not cite the
    series or its value does not verify."""
    earlier = [line for line in previous or () if line["kind"] == "price" and line["series"] == series and
               line["state"] == VERIFIED]
    if not earlier:
        return None
    before = max(earlier, key=lambda line: line["observed"])
    change = value - Fraction(before["value"])
    return {"from_value": before["value"], "from_shown": shown("price", unit, Fraction(before["value"])),
            "from_observed": before["observed"], "change": exact_text(change),
            "change_shown": shown("price", unit, change)}


def measurement(m: dict, prices: dict, weekly: dict, previous: list[dict] | None = None) -> dict:
    """One cited observation read from its snapshot: its value at the observed date, its unit (the snapshot's own
    record), the snapshot's retrieval time and what the existing views compute for it, or why it cannot be verified.
    ``prices`` and ``weekly`` are fuels_snapshots.load_all's and load_weekly's results; ``previous`` is the version
    before's measured lines, for a price's change since that version. The value is exact; ``shown`` is it as Fuels shows
    it (shown). Never anything for the crack."""
    loaded = prices if m["kind"] == "price" else weekly
    line = {"kind": m["kind"], "series": m["series"], "label": None, "unit": None, "snapshot": m["snapshot"],
            "observed": m["observed"], "value": None, "shown": None, "retrieved_at": None, "state": CANNOT,
            "problem": None, "computed": None}
    if loaded["state"] != "verified":
        return {**line, "problem": loaded["problem"]}
    snapshot = next((item for item in loaded["snapshots"] if item["snapshot_id"] == m["snapshot"]), None)
    if snapshot is None:
        return {**line, "problem": SNAPSHOT_NOT_HELD.format(snapshot=m["snapshot"][:12])}
    entry = (snapshot.get("series") or {}).get(m["series"])
    if not isinstance(entry, dict) or entry.get("state") != "stored":
        return {**line, "problem": SERIES_NOT_STORED.format(series=m["series"])}
    line["label"], line["unit"] = entry["terms"]["label"], entry["terms"]["unit"]
    values, day = fuels_snapshots.values(entry), date.fromisoformat(m["observed"])
    if values.get(day) is None:
        return {**line, "problem": NO_VALUE.format(series=m["series"], observed=m["observed"])}
    computed = _weekly_computed(m["series"], values, day) if m["kind"] == "weekly" else \
        _price_change(m["series"], line["unit"], values[day], previous)
    return {**line, "value": exact_text(values[day]), "shown": shown(m["kind"], line["unit"], values[day]),
            "retrieved_at": snapshot["retrieved_at"], "state": VERIFIED, "problem": None, "computed": computed}


def _quoted(entry: dict, fields: tuple[str, ...], members: dict, texts: dict) -> dict:
    """Whether each of ``fields`` of a quoting entry is found in its member's pinned title or excerpt."""
    if members[entry["member"]]["state"] != VERIFIED:
        return {**entry, "state": CANNOT, "problem": MEMBER_UNVERIFIED}
    title, excerpt = texts[entry["member"]]
    missing = tuple(name for name in fields if entry[name] not in title and entry[name] not in (excerpt or ""))
    return {**entry, "state": CANNOT if missing else VERIFIED, "problem": NOT_FOUND.get(missing)}


def _blocks(record: dict, held: dict, previous: dict | None = None) -> dict:
    """One version's blocks, each line verified against what this machine holds; ``previous`` is the version before's
    blocks (None for a first version)."""
    members, texts = {}, {}
    for member in record["members"]:
        members[member["ref"]], texts[member["ref"]] = _member(member, held)
    anchor = members[record["anchor"]["member"]]
    return {"title": record["title"], "domain": record["domain"], "prepared_by": record["prepared_by"],
            "research_use": record["research_use"], "members": list(members.values()),
            "anchor": {"member": anchor["ref"], "at": anchor["at"], "at_basis": anchor["at_basis"],
                       "state": anchor["state"]},
            "reported": [_quoted(entry, ("quote", "period"), members, texts) for entry in record["reported"]],
            "measured": [measurement(entry, held["prices"], held["weekly"], previous["measured"] if previous else None)
                         for entry in record["measured"]],
            "not_measured": record["not_measured"],
            "explanations": [{"text": entry["text"],
                              "stated_by": [_quoted(stated, ("quote",), members, texts)
                                            for stated in entry["stated_by"]]}
                             for entry in record["explanations"]],
            "links": record["links"]}


def _all_blocks(versions: list[dict], held: dict) -> list[dict]:
    """The blocks of each of ``versions`` (load_events' entries, oldest first), each built with the one before it."""
    blocks: list[dict] = []
    for entry in versions:
        blocks.append(_blocks(entry["record"], held, blocks[-1] if blocks else None))
    return blocks


# ---------------------------------------------------------------- what changed

def _finding(line: dict, first_time: bool, before: dict | None = None) -> dict:
    """A measured finding: the series cited (its kind, id, label, unit and observation date), whether the version before
    cited the series at all, and for a corrected value the old and the new figure as Fuels shows them."""
    return {"kind": line["kind"], "series": line["series"], "label": line["label"], "unit": line["unit"],
            "observed": line["observed"], "first_time": first_time,
            "old": None if before is None else before["shown"], "new": None if before is None else line["shown"]}


def changes(before: dict | None, after: dict) -> list[dict]:
    """What ``after`` changed from ``before`` (two versions as view builds them; None before a first version): at most
    one {"reason", "on", "what", "findings"} per reason, in the order new observation, corrected value, new source,
    dated by the latest of its findings, its sentence built from them (manual_event_words.what). A measured finding is
    _finding's; a new source's is {"member", "title", "quote"}. Only what verifies counts."""
    if before is None:
        return []
    found: dict[str, list[tuple[str, dict]]] = {reason: [] for reason in REASONS}
    earlier: dict[str, dict[str, dict]] = {}
    for line in before["measured"]:
        earlier.setdefault(line["series"], {})[line["observed"]] = line
    for line in after["measured"]:
        if line["state"] != VERIFIED:
            continue
        cited = earlier.get(line["series"])
        if cited is None:
            found["new_observation"].append((line["retrieved_at"], _finding(line, True)))
        elif line["observed"] > max(cited):
            found["new_observation"].append((line["retrieved_at"], _finding(line, False)))
        elif line["observed"] in cited and cited[line["observed"]]["state"] == VERIFIED and \
                cited[line["observed"]]["value"] != line["value"]:
            found["corrected_value"].append((line["retrieved_at"], _finding(line, False, cited[line["observed"]])))
    roles = {line["ref"]: line["role"] for line in before["members"]}
    known = {quote_key(entry["quote"]) for entry in before["reported"] if roles[entry["member"]] == "core"}
    members = {line["ref"]: line for line in after["members"]}
    for entry in after["reported"]:
        member, key = members[entry["member"]], quote_key(entry["quote"])
        if member["role"] == "core" and entry["state"] == VERIFIED and key not in known:
            known.add(key)  # Dated by the first sighting of the pinned version, the one that holds the quote.
            found["new_source"].append((member["updated_at"] or member["first_seen_at"],
                                        {"member": member["ref"], "title": member["title"], "quote": entry["quote"]}))
    return [{"reason": reason, "on": max((on for on, _ in found[reason]), key=_instant),
             "what": manual_event_words.what(reason, [one for _, one in found[reason]]),
             "findings": [one for _, one in found[reason]]}
            for reason in REASONS if found[reason]]


def _history(blocks: list[dict]) -> list[list[dict]]:
    """Each version's changes from the one before it, oldest first."""
    return [changes(blocks[at - 1] if at else None, version) for at, version in enumerate(blocks)]


def _latest(history: list[list[dict]]) -> dict | None:
    """The latest change of all versions, by its date (then the later version), as {"reason", "on", "what"}, or
    None."""
    found = [(_instant(change["on"]), at, position, change)
             for at, version in enumerate(history) for position, change in enumerate(version)]
    if not found:
        return None
    change = max(found, key=lambda row: row[:3])[3]
    return {key: change[key] for key in ("reason", "on", "what")}


def _own(record: dict, kind: str, loaded: dict) -> tuple[str | None, list[str]]:
    """(the latest-retrieved verified snapshot of ``kind`` this version cites or None, the set's ids by retrieval)."""
    order = [item["snapshot_id"] for item in loaded["snapshots"]] if loaded["state"] == "verified" else []
    cited = {entry["snapshot"] for entry in record["measured"] if entry["kind"] == kind} & set(order)
    return (max(cited, key=order.index) if cited else None), order


def _last_week(snapshot: dict, series: set[str]) -> str | None:
    """The latest week ending with a value in any stored series of a weekly snapshot among `series` (the ones the version
    cites: a one-series file of another series, `fuels refresh --weekly-only --series`, says nothing about them)."""
    weeks = [day for series_id, entry in (snapshot.get("series") or {}).items()
             if series_id in series and isinstance(entry, dict) and entry.get("state") == "stored"
             for day, value in fuels_snapshots.values(entry).items() if value is not None]
    return max(weeks).isoformat() if weeks else None


def _cited_only(snapshot: dict, cited: set[str]) -> dict:
    """A price snapshot holding only the series in ``cited``."""
    return {**snapshot, "series": {series: entry for series, entry in (snapshot.get("series") or {}).items()
                                   if series in cited}}


def _newer_held(record: dict, held: dict) -> list[str]:
    """Newer data held than this version cites, each a sentence in words (manual_event_words); the event's place does
    not move. Only the series the version cites count. Prices: when the latest price snapshot is newer than the
    version's and its prices of those series differ, what it brings (fuels_changes.compare_snapshots, the comparison the
    chain's newer-held reason reads, over the two snapshots holding the cited series only); a role the version does not
    cite is neither compared nor said to be not compared. Weekly figures (no comparison exists for them): one line per
    verified weekly snapshot retrieved after the version's that holds a later week of a weekly series the version cites,
    naming that week and the retrieval day."""
    found = []
    own, order = _own(record, "price", held["prices"])
    if own is not None and own != order[-1]:
        by_id = {item["snapshot_id"]: item for item in held["prices"]["snapshots"]}
        cited = {entry["series"] for entry in record["measured"] if entry["kind"] == "price"}
        change = fuels_changes.compare_snapshots(_cited_only(by_id[own], cited), _cited_only(by_id[order[-1]], cited))
        if change["case"] not in ("same", "not_comparable"):
            found += manual_event_words.price_lines({**change, "not_compared": [
                role for role in change["not_compared"] if fuels_sources.SERIES[role] in cited]})
    own, order = _own(record, "weekly", held["weekly"])
    if own is not None:
        snapshots = held["weekly"]["snapshots"]
        cited = {entry["series"] for entry in record["measured"] if entry["kind"] == "weekly"}
        since = _last_week(snapshots[order.index(own)], cited)
        for snapshot in snapshots[order.index(own) + 1:]:
            week = _last_week(snapshot, cited)
            if week is not None and (since is None or week > since):
                found.append(manual_event_words.weekly_line(week, fuels_snapshots.retrieved_on(snapshot)))
    return found


# ---------------------------------------------------------------- the reads

def _found(folders: Folders, event_id: str) -> dict:
    events, refused = manual_events.load_events(folders.events)
    event = next((one for one in events if one["id"] == event_id), None)
    if event_id in refused:
        raise EventRefused(500, refused[event_id])
    if event is None:
        raise EventRefused(404, NO_EVENT)
    return event


def view(folders: Folders, event_id: str, version: int | None = None) -> dict:
    """One version (default: the latest) with its verified blocks, what it changed, the latest update up to it, its
    three times (_times, as the feed row gives them), its chain link with the chain page's address (_chain) and the
    newer-data hint. Raises EventRefused: 404 for an unknown event or version, 500 for an event refused at load."""
    event = _found(folders, event_id)
    latest = len(event["versions"])
    number = latest if version is None else version
    if not 1 <= number <= latest:
        raise EventRefused(404, NO_VERSION.format(version=number))
    held = _held(folders)
    blocks = _all_blocks(event["versions"][:number], held)
    history = _history(blocks)
    entry = event["versions"][number - 1]
    return {"view_version": VIEW_VERSION, "provider_called": False, "id": event_id, "version": number,
            "latest": latest, "versions": [{key: item[key] for key in ("version", "published_on", "reviewed_on")}
                                           for item in event["versions"]],
            "sha256": entry["sha256"], "published_on": entry["published_on"], "reviewed_on": entry["reviewed_on"],
            **blocks[-1], "changes": history[-1], "update": _latest(history), "times": _times(blocks[-1]),
            "chain": _chain(entry["record"]), "newer_held": _newer_held(entry["record"], held)}


def history_of(folders: Folders, event_id: str) -> dict:
    """The event's versions, oldest first, each with its SHA-256 and what it changed from the one before (changes),
    verified against what this machine holds now exactly as view verifies them, with the latest version's title and
    number: {"id", "title", "latest", "versions": [{"version", "sha256", "changes"}]}. The event follow-ups read it.
    Raises EventRefused as view does: 404 for an unknown event, 500 for an event refused at load. Reads only."""
    event = _found(folders, event_id)
    history = _history(_all_blocks(event["versions"], _held(folders)))
    return {"id": event_id, "title": event["versions"][-1]["record"]["title"], "latest": len(event["versions"]),
            "versions": [{"version": entry["version"], "sha256": entry["sha256"], "changes": found}
                         for entry, found in zip(event["versions"], history)]}


def _cites(record: dict) -> list[dict]:
    return [{key: entry[key] for key in ("series", "snapshot", "observed")} for entry in record["measured"]]


def _placed(update: dict | None, published: str | None) -> tuple[str | None, str]:
    """(placed_at, placed_basis): the later of the latest update's date and the newest core Published, so an update
    dated before the event's place never moves it earlier; the update on a tie."""
    if update is not None and (published is None or _instant(update["on"]) >= _instant(published)):
        return update["on"], "update"
    return published, "published"


def _times(shown: dict) -> dict:
    """The three times apart, from one version's verified lines (as _blocks builds them): its core reports' Published
    as the home shows them (the first, the last and how many reports give them), the latest observation of each kind,
    the latest retrieval. A time with nothing verified is None (a count of 0). The feed row and the event page show
    these same times."""
    published = sorted((line["at"] for line in shown["members"] if line["role"] == "core" and line["state"] == VERIFIED),
                       key=_instant)
    measured = [line for line in shown["measured"] if line["state"] == VERIFIED]
    return {"published": {"first": published[0] if published else None, "last": published[-1] if published else None,
                          "count": len(published)},
            "observed": {kind: max((line["observed"] for line in measured if line["kind"] == kind), default=None)
                         for kind in ("price", "weekly")},
            "retrieved": max((line["retrieved_at"] for line in measured), key=_instant, default=None)}


def _chain(record: dict) -> dict:
    """The version's chain link as the record gives it, with the chain page's address."""
    chain = record["links"]["chain"]
    return {"id": chain["id"], "version": chain["version"], "path": chain_view.path_of(chain["id"])}


def _summary(event: dict, held: dict) -> dict:
    blocks = _all_blocks(event["versions"], held)
    update = _latest(_history(blocks))
    shown, record = blocks[-1], event["versions"][-1]["record"]
    times = _times(shown)
    placed_at, basis = _placed(update, times["published"]["last"])  # The newest core Published.
    return {"id": event["id"], "title": record["title"], "domain": record["domain"],
            "version": event["versions"][-1]["version"], "versions": len(event["versions"]),
            "path": f"/events/event/{event['id']}",
            "members": [{key: line[key] for key in ("entry_id", "role", "state", "title")}
                        for line in shown["members"]],
            "placed_at": placed_at, "placed_basis": basis, "update": update, "times": times,
            "chain": _chain(record),
            "verifies": any(line["state"] == VERIFIED for line in shown["members"]) and
            any(line["state"] == VERIFIED for line in shown["measured"]),
            "cites": _cites(record),
            "cited_by_version": [{"version": entry["version"], "cites": _cites(entry["record"])}
                                 for entry in event["versions"]]}


def summaries(folders: Folders) -> dict:
    """Every event as the feed and Fuels list it (with its latest version's times, _times, and chain link, _chain; each
    member with its entry id, role, state and its pinned version's title, None when it does not verify), and every
    event refused at load with its problem."""
    events, refused = manual_events.load_events(folders.events)
    held = _held(folders)
    return {"view_version": SUMMARIES_VERSION, "provider_called": False,
            "events": [_summary(event, held) for event in events],
            "refused": [{"id": event_id, "problem": problem} for event_id, problem in refused.items()]}


def _failures(where: str, blocks: dict) -> list[str]:
    """One line per member, quote, period or measurement of a version that does not verify."""
    lines = [(f"members[{at}]", line) for at, line in enumerate(blocks["members"])]
    lines += [(f"reported[{at}]", line) for at, line in enumerate(blocks["reported"])]
    lines += [(f"explanations[{at}].stated_by[{position}]", line) for at, entry in enumerate(blocks["explanations"])
              for position, line in enumerate(entry["stated_by"])]
    lines += [(f"measured[{at}]", line) for at, line in enumerate(blocks["measured"])]
    return [f"{where}: {place}: {line['problem']}" for place, line in lines if line["state"] != VERIFIED]


def check(folders: Folders, event_id: str) -> dict:
    """`events check`: {"id", "provider_called", "complete", "refusals", "versions"}, each version with what it
    changed. Complete when the event loads and every member, quote, period and measurement of every version verifies.
    Reads only."""
    events, refused = manual_events.load_events(folders.events)
    event = next((one for one in events if one["id"] == event_id), None)
    if event is None:
        problem = refused.get(event_id) or f"{event_id}: there is no such event under {folders.events}"
        return {"id": event_id, "provider_called": False, "complete": False, "refusals": [problem], "versions": []}
    held = _held(folders)
    blocks = _all_blocks(event["versions"], held)
    refusals = [line for entry, version in zip(event["versions"], blocks)
                for line in _failures(f"{event_id}/{entry['file']}", version)]
    return {"id": event_id, "provider_called": False, "complete": not refusals, "refusals": refusals,
            "versions": [{**{key: entry[key] for key in INDEX_FIELDS}, "changes": found}
                         for entry, found in zip(event["versions"], _history(blocks))]}
