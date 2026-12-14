"""The Desk's news: the committed list rules (desk-news-0.1), the short summary of a publisher's excerpt, each source's
request line, and the news area built from the report pool (news_area).

The rules live in content/desk/news.json and are read strictly: exactly two keys, the version this build reads, and a
list of distinct publisher keys the registry knows (the publishers listed only when chosen). A summary is the first
two sentences of the publisher's own feed excerpt, at most 240 characters, cut at a word when a single sentence is
longer; it is never written by this code. Nothing here fetches, writes a record or calls a model, and a refusal
names the place and the rule, never a value.

The news area lists every pool report its publisher's terms allow showing, except the reports of a publisher feed whose
archive cannot be read (what is new or changed cannot be told without it), the articles attached from the GDELT index
and, on a server that does not read the publisher feeds, any report but an Event Inbox entry. Each report is timed as
the pool times it (news_reports.report_time from the entry's first sighting), except that a stated time later than the
first sighting is not believed: the sighting places it, and Details carries stated_later (also for a stated date later
than the sighting, which report_time already does not believe); the rule is news_reports.placed_time, which the manual
event's page shares. An Event Inbox feed whose archive cannot be read but
whose record reads keeps its current entries listed, since that record is read apart from the archive: only what the
archive alone holds (the version history, an earlier archived sighting) is left out, its fault line says so, and every
action keeps its own check on the server (event_links.check_origin), which then knows only the current version.

The split comes before grouping: each report is placed by its own time and kind first. The feed (items) holds the
reports of the last WINDOW_DAYS; older holds the earlier Event Inbox entries (current or retained) and the earlier
publisher reports that arrived, or whose current version arrived, within RECENT_DAYS; any other report is not listed.
Groups then form inside each list only: reports the newsroom grouped into one story are one item, and a report not yet
in a story joins the item of a story, or of other ungrouped reports, whose headline it repeats
(news_stories.same_headline, the newsroom's one automatic rule, applied on read: nothing is written). The 72-hour limit
is the automatic headline match's; a story has none. An item holds at most one Event Inbox entry (a second leads an
item of its own; the publisher reports stay with the earliest) and is led by it, else by its earliest report, so a
later repeat moves nothing; the leader dates and places the item. Imported BIS records (inbox_imports) are older's
whatever their date, one item each, never grouped (the snapshot keeps its own duplicate rule), dated by the listing
(listing metadata, not the release's dateline). Undated items (placed by a first sighting, with no later time or date
stated) follow every dated item. A manual event (desk_events) then takes its reports' items, verified or not, into one
row of its own, placed by its own date. The facets count the feed and older apart, a source once per item, leader or
member, and an event by the reports inside it.

An item's record kind, actions and region are its leading record's (desk-view-0.5): an Event Inbox entry ("inbox") may
be triaged, opened, followed and analysed when its link is on its publisher's own host (event_inbox.is_official); an
import may be analysed (inbox_imports.official), opened and followed, never triaged; a publisher report ("publisher")
none of these; a manual event ("event", desk-view-0.6) has no action of its own, and each verified report inside it
keeps its own. Its region comes only from news_region.region_of (a checked tag on the item, here only an import's BIS
country tags, else its source's series scope): never from its words, its publisher's country or a model. A credit is on
the face when the publisher's licence asks for it with the use (CREDIT_ON_FACE) or it is an Event Inbox source's own
credit (EIA's and the WTO's); every other credit is in Details.

A CBS CPI month (desk_releases, on a server given a CBS folder) is one row of record kind "release", never grouped,
placed by its first retrieval as an undated report is placed; its source line follows the feeds' and its fault lines
join theirs.

One fault line per fact that changes what the list holds (a family not refreshed in time, a source not requested, a
failed request, an unreadable archive, the publisher feeds not read on this server, the newsroom not read). Every date
comes from the caller's ``now``.
"""
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timezone
import json
import re
from collections.abc import Iterable
from hashlib import sha256
from pathlib import Path
from typing import Literal
from urllib.parse import quote

from . import event_inbox, inbox_imports, news_feeds, news_region, news_registry, news_reports, news_stories, user_news
from .news_registry import Publisher

ROOT = Path(__file__).resolve().parent.parent
NEWS_RULES_PATH = ROOT / "content" / "desk" / "news.json"
RULES_VERSION = "desk-news-0.1"
WINDOW_DAYS = 14
FIRST_VIEW = 8
PER_PUBLISHER = 2
RECENT_DAYS = 7
SUMMARY_SENTENCES = 2
SUMMARY_CHARS = 240
ABBREVIATIONS = {"U.S", "U.K", "E.U", "Mr", "Ms", "Dr", "No", "Inc", "Co", "Corp", "Ltd", "St", "Jan", "Feb", "Mar",
                 "Apr", "Jun", "Jul", "Aug", "Sep", "Sept", "Oct", "Nov", "Dec"}
_STOP = re.compile(r"[.!?][\"')”’]*(?= [A-Z0-9])")
AUDIENCE = "service"  # The registry has no audience yet (a later phase): served so that phase widens the value only.
CREDIT_ON_FACE = frozenset({"voa-news", "globalvoices"})  # Their licences ask for the credit with the use itself.
# Short forms of registry publisher names (and of the BIS imports' publisher, inbox_imports.SOURCES), where one is in
# common use; every other publisher keeps its name.
SHORT_NAMES = {"Board of Governors of the Federal Reserve System": "Federal Reserve",
               "U.S. Bureau of Labor Statistics": "BLS", "U.S. Energy Information Administration": "EIA",
               "World Trade Organization": "WTO", "Reserve Bank of Australia": "RBA",
               "U.S. Census Bureau": "Census Bureau", "Inter Press Service": "IPS",
               "Office of the U.S. Trade Representative": "USTR", "European Central Bank": "ECB",
               "U.S. Department of Justice (Antitrust Division)": "DOJ Antitrust",
               "Office for National Statistics": "ONS", "U.S. Securities and Exchange Commission": "SEC",
               "U.S. Bureau of Economic Analysis": "BEA", "The Associated Press": "AP",
               "U.S. Department of Commerce, Bureau of Industry and Security (BIS)": "BIS",
               "Central Bureau of Statistics (Israel)": "CBS"}
FAMILY_WORDS = {"official-feeds": "inbox", "publisher-feeds": "publisher"}
# A stated instant first, then a stated date, then an import's listing metadata, then a first sighting.
BASES = ("published", "dated", "listing", "first_seen")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
OTHER_TOPIC = {"interest": "other", "label": "Other"}
SOURCE_REASONS = {"never_refreshed": "Never requested on this machine.", "failed": "The last request failed."}
NOT_REQUESTED = "Not requested at its last attempt{on}: the contact was not set then."  # Set now or not: "contact".
ARCHIVE_NOT_READ = ("{problem}; its entries are not listed here, since what is new or changed cannot be told without "
                    "its archive.")  # A publisher feed's.
ARCHIVE_LISTED = ("{problem}; its current entries are listed without their version history, which only its archive "
                  "holds.")  # An Event Inbox feed's, whose current record is read apart from its archive.
FAULT_ORDER = ("not_read", "stale", "not_requested", "failed", "archive", "stories")
FAULT_TEXT = {
    "stale": "The {count} {family} feeds{roles} were last refreshed on {day}, {age}.",
    "stale_some": "{some} of the {count} {family} feeds{roles} were last refreshed on {day}, {age}.",
    "never": "The {count} {family} feeds have not been refreshed on this machine yet.",
    "not_requested": "{names}: not requested on {day}; the contact was not set then.",
    "not_requested_undated": "{names}: not requested at the last attempt; the contact was not set then.",
    "failed": "{name}: the last request failed; entries shown are from {day}.",
    "failed_never": "{name}: the last request failed; none of its entries has been retrieved on this machine.",
    "archive": "{name}: its entries cannot be listed; its archive cannot be read.",
    "archive_listed": "{name}: its archive cannot be read, so its current entries are listed without their version "
                      "history.",
    "not_read": "The {count} publisher feeds are read on a server with accounts.",
    "stories": "Story groups could not be read; reports are listed one by one."}


@dataclass(frozen=True)
class NewsInputs:
    reports: dict[str, dict]  # news_reports.assemble(...)["reports"]
    imported: list[dict]  # event_inbox.inbox_view(...)["imported"]: the imported BIS records
    inbox_sources: list[dict]  # event_inbox.inbox_view(...)["sources"]
    publisher_sources: list[dict] | None  # news_feeds.feed_view(...)["sources"]; None: not read on this server
    archives: dict[str, dict[str, list]]  # desk_collect.Reads.archives()
    story_of: dict[str, str] | None  # news_views.story_index(desk); None: the newsroom could not be read
    names: set[str]  # news_reports.publisher_names(publishers)
    publishers: dict[str, Publisher]  # The full registry (with any SYNTHETIC test publishers), also without accounts.
    followed: set[str]
    chained: set[str]
    rules: dict | None  # read_rules(); None with rules_problem set
    rules_problem: str | None
    regions: dict | None  # news_region.read_regions(); None with regions_problem set: no item has a region
    regions_problem: str | None
    check_after: dict[str, int | None]  # Days, by family, from desk_freshness
    now: datetime
    events: list[dict] = ()  # manual_event_view.summaries(...)["events"] (desk_events)
    events_problem: str | None = None  # desk_events.summaries_of: the events refused at load, or none read
    releases: list[dict] = ()  # desk_releases.area_parts(...)["rows"]: none on a server given no CBS folder
    release_sources: list[dict] = ()  # [its "source"]: the CBS line, after the feeds'
    release_faults: list[dict] = ()  # its "faults"


class RulesRefused(ValueError):
    """The news rules file is not exactly what the Desk reads; the message names the place and the rule."""


def read_rules(path: Path = NEWS_RULES_PATH, known: Iterable[str] = news_registry.PUBLISHERS) -> dict:
    try:
        raw = Path(path).read_bytes()
        rules = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError):
        raise RulesRefused("news rules: the file cannot be read as JSON") from None
    if not isinstance(rules, dict) or set(rules) != {"news_version", "listed_only_when_chosen"}:
        raise RulesRefused("news rules: the top level must hold exactly news_version and listed_only_when_chosen")
    if rules["news_version"] != RULES_VERSION:
        raise RulesRefused("news rules: news_version is not the one this build reads")
    keys = rules["listed_only_when_chosen"]
    if not isinstance(keys, list) or not all(isinstance(key, str) for key in keys):
        raise RulesRefused("news rules: listed_only_when_chosen must be a list of publisher keys")
    if len(set(keys)) != len(keys):
        raise RulesRefused("news rules: listed_only_when_chosen must not repeat a publisher")
    if not set(keys) <= set(known):
        raise RulesRefused("news rules: listed_only_when_chosen names a publisher the registry does not know")
    return {"news_version": rules["news_version"], "listed_only_when_chosen": list(keys),
            "sha256": sha256(raw).hexdigest()}


def _ends_sentence(text: str, stop: int) -> bool:
    token = text[:stop].split()[-1].lstrip("(\"'“‘") if text[:stop].split() else ""
    return not (token in ABBREVIATIONS or (len(token) == 1 and token.isupper()))


def _sentences(text: str) -> list[str]:
    parts, start = [], 0
    for match in _STOP.finditer(text):
        if _ends_sentence(text, match.start()):
            parts.append(text[start:match.end()])
            start = match.end() + 1
    parts.append(text[start:])
    return [part for part in parts if part]


def summary(excerpt: str | None) -> tuple[str | None, bool]:
    """The publisher's own words shortened: (text, shortened). None for no excerpt."""
    text = " ".join(excerpt.split()) if isinstance(excerpt, str) else ""
    if not text:
        return None, False
    sentences = _sentences(text)
    kept = sentences[:SUMMARY_SENTENCES]
    if len(" ".join(kept)) > SUMMARY_CHARS:
        kept = kept[:1]
    out = " ".join(kept)
    shortened = len(kept) < len(sentences)
    if len(out) > SUMMARY_CHARS:
        cut = out[:SUMMARY_CHARS].rfind(" ")
        out = out[:cut if cut > 0 else SUMMARY_CHARS - 1].rstrip() + "…"
        shortened = True
    return out, shortened


# ---------------------------------------------------------------- each source's request line

def utc_day(moment: str) -> date:
    return datetime.fromisoformat(moment).astimezone(timezone.utc).date()


def event_path(entry_id: str) -> str:
    return "/events/inbox/" + quote(entry_id, safe="")


def _listed_without_history(source: dict) -> bool:
    """Whether a source whose archive cannot be read still has its current entries listed: an Event Inbox feed whose
    record reads and has been retrieved at least once. One whose record cannot be read, or that was never retrieved,
    lists nothing, and a publisher feed's entries are withheld."""
    return (source["key"] in event_inbox.SOURCES and source["state"] != "unreadable"
            and source["last_success"] is not None)


def source_line(source: dict) -> dict:
    """A source's request line from its latest request record (inbox_view or feed_view), or why it was not requested
    (an attempt without the contact is dated and worded as history), and its archive's problem when it cannot be
    read."""
    latest = (source["acquisitions"] or {}).get("latest")
    counts = latest["counts"] if latest else None
    reason = source["problem"] if source["state"] == "unreadable" else SOURCE_REASONS.get(source["state"])
    if source["state"] == "not_requested":
        on = (source["last_attempt"] or {}).get("started_at")
        reason = NOT_REQUESTED.format(on=f", on {utc_day(on).isoformat()}" if on else "")
    if source["archive"]["state"] == "unreadable":  # A fixed sentence of inbox_archive's, never the file's text.
        sentence = ARCHIVE_LISTED if _listed_without_history(source) else ARCHIVE_NOT_READ
        archive = sentence.format(problem=source["archive"]["problem"])
        reason = archive if reason is None else f"{reason.rstrip('.')}. {archive}"
    return {"key": source["key"], "label": source["label"], "state": source["state"],
            "requested_at": latest["started_at"] if latest else None, "new": counts["new"] if counts else None,
            "changed": counts["changed"] if counts else None, "reason": reason}


# ---------------------------------------------------------------- the news area

def short_name(name: str) -> str:
    return SHORT_NAMES.get(name, name)


def _moment(text: str) -> datetime:
    return datetime.fromisoformat(text)


def _placed(report: dict, archives: dict[str, dict[str, list]]) -> dict:
    """The report with the Desk's time (news_reports.placed_time from the entry's first sighting: its first archived
    version's, for an Event Inbox entry); and its version n of m."""
    versions = archives.get(report["source"], {}).get(report["entry_id"]) or []
    first_seen = versions[0]["first_seen_at"] if versions else report["first_seen_at"]
    timed = news_reports.placed_time(report["published"], first_seen)
    numbered = [n for n, version in enumerate(versions, start=1)
                if version["content_sha256"] == report["version_sha256"]]
    version = numbered[-1] if numbered else None
    return {**report, "at": timed["at"], "at_basis": timed["at_basis"], "first_seen_at": first_seen,
            "note": timed["note"], "stated_later": timed["stated_later"], "stated_day": timed["stated_day"],
            "updated_at": versions[version - 1]["first_seen_at"] if version and version > 1 else None,
            "version": version, "versions": len(versions) if versions else None}


def _earliest(row: dict) -> tuple:
    return _moment(row["at"]), row["entry_id"]


def _inbox(row: dict) -> bool:
    """Whether the report is an Event Inbox entry (current or retained), not a publisher feed's."""
    return row["source"] in event_inbox.SOURCES


def _record_list(row: dict, now: datetime, today: date) -> Literal["items", "older"] | None:
    """"items" for a report of the window (never one later than now); "older" for an earlier Event Inbox entry, or an
    earlier publisher report that arrived, or whose current version arrived, within RECENT_DAYS; else None."""
    if (today - utc_day(row["at"])).days <= WINDOW_DAYS:
        return "items" if _moment(row["at"]) <= now else None
    if _inbox(row):
        return "older"
    arrived = [row["first_seen_at"]] + ([row["updated_at"]] if row["updated_at"] else [])
    return "older" if any((today - utc_day(moment)).days <= RECENT_DAYS for moment in arrived) else None


def _groups(placed: list[dict], story_of: dict[str, str] | None, names: set[str]) -> list[list[tuple[dict, str]]]:
    """Each item's reports, earliest first, with how each joined: "story" (the newsroom's membership, never changed
    here), "same_headline" (an ungrouped report repeating a member's headline) or "own" (the report that started an item
    of ungrouped reports). Stories are grouped first, then every ungrouped report in time order, so a headline chain
    (each report within the match's 72 hours of the one before) stays one item. An ungrouped report joins the first item
    it matches, as news_stories.group would (stories first, in time order), except that when that item holds an Inbox
    entry it joins, among the matched items holding one, the one whose entry is earliest. A publisher report that joined
    a later Inbox entry's item before the earlier entry's item existed (it was seen first) then moves to the matched
    item with the earliest Inbox entry, so a repeat of two Inbox rows sits with the earlier, even when the later is in a
    story; a story's own members never move. An item holds at most one Event Inbox entry: a second one of a story starts
    an item of its own (the story's other reports stay with the first), and an Inbox entry's headline lookup skips the
    items that hold one. same_headline holds only for identical headline words, so only members with the same words are
    asked."""
    if story_of is None:
        return [[(row, "own")] for row in placed]
    groups: list[list[tuple[dict, str]]] = []
    story_group: dict[str, int] = {}
    inbox_first: dict[int, tuple] = {}  # The groups that hold an Event Inbox entry: that entry's (at, entry_id).
    holding: dict[tuple[str, ...], list[tuple[int, dict]]] = {}  # Headline words: (group index, member).

    def new_group() -> int:
        groups.append([])
        return len(groups) - 1

    def add(index: int, row: dict, joined: str) -> None:
        groups[index].append((row, joined))
        if _inbox(row):
            inbox_first[index] = min(inbox_first.get(index, _earliest(row)), _earliest(row))
        holding.setdefault(tuple(news_stories.headline_words(row["title"], names)), []).append((index, row))

    def chosen(matched: set[int]) -> int | None:
        """The first matched item; when it holds an Inbox entry, the matched item whose Inbox entry is earliest."""
        first = min(matched, default=None)
        if first is None or first not in inbox_first:
            return first
        return min((index for index in matched if index in inbox_first), key=lambda index: (inbox_first[index], index))

    for row in sorted((row for row in placed if row["entry_id"] in story_of), key=_earliest):
        story = story_of[row["entry_id"]]
        if story not in story_group:
            story_group[story] = new_group()
        index = story_group[story]
        add(new_group() if _inbox(row) and index in inbox_first else index, row, "story")
    for row in sorted((row for row in placed if row["entry_id"] not in story_of), key=_earliest):
        same = holding.get(tuple(news_stories.headline_words(row["title"], names)), [])
        found = chosen({index for index, member in same if not (_inbox(row) and index in inbox_first)
                        and news_stories.same_headline(member, row, names)})
        add(new_group() if found is None else found, row, "own" if found is None else "same_headline")
    # A report seen before the earlier of two Inbox rows joined the later one's item: it moves to the matched item whose
    # Inbox entry is earliest. Only a publisher report that joined by its headline moves, only between items holding an
    # Inbox entry, and only to an earlier entry's item, so nothing moves twice.
    for row in sorted((row for index in inbox_first for row, joined in groups[index]
                       if joined == "same_headline" and not _inbox(row)), key=_earliest):
        words = tuple(news_stories.headline_words(row["title"], names))
        at = next(index for index, member in holding[words] if member is row)
        earlier = {index for index, member in holding[words] if member is not row and index in inbox_first
                   and inbox_first[index] < inbox_first[at] and news_stories.same_headline(member, row, names)}
        if earlier:
            target = min(earlier, key=lambda index: (inbox_first[index], index))
            groups[at] = [pair for pair in groups[at] if pair[0] is not row]
            groups[target].append((row, "same_headline"))
            holding[words] = [(target if member is row else index, member) for index, member in holding[words]]
    return [sorted(members, key=lambda pair: _earliest(pair[0])) for members in groups]


def _on_face(source: str, credit: str | None) -> bool:
    """Whether the credit is shown beside the headline with Details closed: the publisher's licence asks for it with
    the use (CREDIT_ON_FACE), or it is an Event Inbox source's own credit (EIA's, the WTO's), which the Inbox row
    showed."""
    own = event_inbox.SOURCES[source].attribution if source in event_inbox.SOURCES else ""
    return credit is not None and (source in CREDIT_ON_FACE or own != "")


def _item(members: list[tuple[dict, str]], inputs: NewsInputs, hidden: list[str]) -> dict:
    """The item led by its Event Inbox entry, else by its earliest report; every other member is under also. Its
    actions and region are its leader's."""
    primary = next((row for row, _ in members if _inbox(row)), members[0][0])
    inbox = _inbox(primary)
    text, shortened = summary(primary["excerpt"])
    path = event_path(primary["entry_id"]) if inbox else None
    followed = primary["entry_id"] in inputs.followed
    credit = primary["attribution"] or None  # A publisher with no credit (BLS's is "") serves none, never "".
    return {
        "id": primary["entry_id"], "entry_id": primary["entry_id"], "version_sha256": primary["version_sha256"],
        "source": primary["source"], "publisher": primary["publisher"], "short_name": short_name(primary["publisher"]),
        "role": primary["role"], "kind": primary["kind"], "title": primary["title"], "link": primary["link"],
        "summary": text, "summary_shortened": shortened, "at": primary["at"], "at_basis": primary["at_basis"],
        # No readable publication date: placed by the first sighting, with no later time or date stated.
        "undated": primary["at_basis"] == "first_seen" and not primary["stated_later"],
        "first_seen_at": primary["first_seen_at"], "updated_at": primary["updated_at"], "topics": primary["topics"],
        "display": primary["display"], "audience": AUDIENCE, "default_hidden": primary["source"] in hidden,
        "record": "inbox" if inbox else "publisher",
        "analyze": inbox and event_inbox.is_official(primary["link"], event_inbox.SOURCES[primary["source"]]),
        "triage": inbox, "region": news_region.region_of(primary["source"], None, inputs.regions),
        "internal_path": path, "follow": path is not None and not followed, "followed": followed,
        "chain": primary["entry_id"] in inputs.chained,
        "also": [{"publisher": row["publisher"], "short_name": short_name(row["publisher"]), "at": row["at"],
                  "link": row["link"], "basis": "story" if joined == "story" else "same_headline"}
                 for row, joined in members if row is not primary],
        # An empty date element (<pubDate/>) states nothing: its raw value is null, never "" (the page refuses "").
        "details": {"raw": primary["published"]["as_stated"] or None, "element": primary["published"]["element"],
                    # True when the feed states a time or date later than the first sighting, which then places it.
                    "note": primary["note"], "stated_later": primary["stated_later"],
                    "stated_day": primary["stated_day"], "credit": credit,
                    "credit_visible": _on_face(primary["source"], credit),
                    "terms_url": inputs.publishers[primary["source"]].terms_url, "version": primary["version"],
                    "versions": primary["versions"], "import_label": None}}


def _imported_item(item: dict, inputs: NewsInputs) -> dict:
    """An imported BIS record (inbox_imports.items) as an item of older: an official release of its source's own kind
    ("Press release"), with where it came from (the import's label) in its details, dated by the listing's instant
    (listing metadata, never a suggested publication time; else its first import, as undated), its headline only. It
    is analysed, opened and followed as on the Inbox, never triaged; its region could come only from the BIS's own
    country tags through a checked mapping."""
    stamp, imported = item["feed_timestamp"], item["imported"]
    followed = item["id"] in inputs.followed
    return {
        "id": item["id"], "entry_id": item["id"], "version_sha256": item["content_sha256"], "source": item["source"],
        "publisher": item["publisher"], "short_name": short_name(item["publisher"]), "role": "official",
        "kind": item["kind"], "title": item["title"], "link": item["link"], "summary": None,
        "summary_shortened": False, "at": stamp["instant_utc"] or item["first_seen_at"], "at_basis": "listing",
        "undated": stamp["instant_utc"] is None, "first_seen_at": item["first_seen_at"],
        "updated_at": imported["imported_at"] if imported["version"] > 1 else None,
        "topics": user_news.topics(item["source"], item["title"], None), "display": "headline", "audience": AUDIENCE,
        "default_hidden": False, "record": "imported", "analyze": inbox_imports.official(item["link"]),
        "triage": False,
        "region": news_region.region_of(item["source"], imported["record"]["publisher"]["countries"], inputs.regions),
        "internal_path": event_path(item["id"]), "follow": not followed, "followed": followed,
        "chain": item["id"] in inputs.chained, "also": [],
        "details": {"raw": stamp["raw"], "element": stamp["origin"], "note": stamp["problem"], "stated_later": False,
                    "stated_day": None, "credit": None, "credit_visible": False, "terms_url": None,
                    "version": imported["version"],
                    "versions": imported["versions"], "import_label": imported["label"]}}


def _order(item: dict) -> tuple:
    """Dated items first, newest first (undated ones by their first sighting), then basis, publisher, a CBS month newest
    first (months first held by one retrieval tie on the rest) and id."""
    return (item["undated"], -_moment(item["at"]).timestamp(), BASES.index(item["at_basis"]), item["publisher"],
            -_release_month(item), item["entry_id"])


def _release_month(item: dict) -> int:
    """A release row's index month as a count of months (2031-06 is 2031 * 12 + 6); 0 for every other item."""
    if item["record"] != "release":
        return 0
    year, month = item["release"]["period"].split("-")
    return int(year) * 12 + int(month)


def _rows(item: dict) -> list[dict]:
    """The reports a filter looks at: the item itself, or each report inside a manual event (desk_events) that carries
    an item: a verified member's own item, or the item on the line of one that does not verify."""
    if item["record"] != "event":
        return [item]
    return [line if "record" in line else line["item"] for line in item["members"] + item["background"]
            if "record" in line or line["item"] is not None]


def _topic_counts(listed: list[dict]) -> Counter:
    """Items by their reports' topics, each topic once per item; a report without one counts under Other."""
    return Counter(slug for item in listed for slug in set().union(*(
        {topic["interest"] for topic in row["topics"]} or {OTHER_TOPIC["interest"]} for row in _rows(item))))


def _source_counts(listed: list[dict]) -> Counter:
    """Items by publisher, each publisher once per item, whether it leads a report of the item or is under its also."""
    return Counter(name for item in listed for name in {
        publisher for row in _rows(item)
        for publisher in (row["publisher"], *(also["publisher"] for also in row["also"]))})


def _facets(items: list[dict], older: list[dict]) -> dict:
    """The filters' choices: types count the feed's items; each topic and each source counts the feed's items and
    older's apart, and is listed when either list holds one (a choice found only under older keeps its link). A manual
    event counts once for each type, topic and source of the reports inside it, never as a publisher of its own."""
    topics, older_topics = _topic_counts(items), _topic_counts(older)
    sources, older_sources = _source_counts(items), _source_counts(older)
    interests = [(interest.slug, interest.label) for interest in user_news.INTERESTS]
    return {"types": {role: sum(1 for item in items if role in {row["role"] for row in _rows(item)})
                      for role in news_registry.ROLE_LABEL},
            "topics": [{"interest": slug, "label": label, "count": topics[slug], "older": older_topics[slug]}
                       for slug, label in interests + [(OTHER_TOPIC["interest"], OTHER_TOPIC["label"])]
                       if topics[slug] or older_topics[slug]],
            "publishers": [{"publisher": name, "short_name": short_name(name), "count": sources[name],
                            "older": older_sources[name]}
                           for name in sorted(set(sources) | set(older_sources),
                                              key=lambda name: (short_name(name).casefold(), name))]}


# ---------------------------------------------------------------- fault lines

def _day_text(day: date, today: date) -> str:
    return f"{day.day} {MONTHS[day.month - 1]}" + ("" if day.year == today.year else f" {day.year}")


def _age(day: date, today: date) -> str:
    days = (today - day).days
    return "today" if days == 0 else "1 day ago" if days == 1 else f"{days} days ago"


def _joined(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _fault(kind: str, family: str | None, sources: list[str], text: str) -> dict:
    return {"kind": kind, "family": family, "sources": sources, "text": text}


def _family_faults(family: str, rows: list[dict], inputs: NewsInputs, today: date, never: bool) -> list[dict]:
    def name(key: str) -> str:
        return short_name(inputs.publishers[key].name) if key in inputs.publishers else key

    found, keys, word = [], [row["key"] for row in rows], FAMILY_WORDS[family]
    succeeded = [utc_day(row["last_success"]["retrieved_at"]) for row in rows if row["last_success"]]
    check = inputs.check_after.get(family)
    if rows and not succeeded and not never:
        found.append(_fault("stale", family, keys, FAULT_TEXT["never"].format(count=len(rows), family=word)))
    elif succeeded and check is not None and (today - max(succeeded)).days > check:
        newest = max(succeeded)
        counted = [row["key"] for row in rows
                   if row["last_success"] and utc_day(row["last_success"]["retrieved_at"]) == newest]
        roles = Counter(inputs.publishers[key].role for key in counted if key in inputs.publishers)
        shown = ", ".join(f"{roles[role]} {role}" for role in news_registry.ROLE_LABEL if roles[role])
        text = FAULT_TEXT["stale" if len(counted) == len(rows) else "stale_some"]
        found.append(_fault("stale", family, counted, text.format(
            some=len(counted), count=len(rows), family=word,
            roles=f" ({shown})" if family == "publisher-feeds" and shown else "",
            day=_day_text(newest, today), age=_age(newest, today))))
    by_day: dict[date | None, list[str]] = {}
    for row in rows:
        if row["state"] == "not_requested":
            started = (row["last_attempt"] or {}).get("started_at")
            by_day.setdefault(utc_day(started) if started else None, []).append(row["key"])
    for day, group in by_day.items():
        names = _joined(list(dict.fromkeys(name(key) for key in group)))
        text = FAULT_TEXT["not_requested"].format(names=names, day=_day_text(day, today)) if day else \
            FAULT_TEXT["not_requested_undated"].format(names=names)
        found.append(_fault("not_requested", family, group, text))
    for row in (row for row in rows if row["state"] == "failed"):
        success = row["last_success"]
        text = FAULT_TEXT["failed_never"].format(name=name(row["key"])) if success is None else \
            FAULT_TEXT["failed"].format(name=name(row["key"]), day=_day_text(utc_day(success["retrieved_at"]), today))
        found.append(_fault("failed", family, [row["key"]], text))
    found += [_fault("archive", family, [row["key"]], FAULT_TEXT[
        "archive_listed" if _listed_without_history(row) else "archive"].format(name=name(row["key"])))
              for row in rows if row["archive"]["state"] == "unreadable"]
    return found


def _faults(inputs: NewsInputs, today: date, never: bool) -> list[dict]:
    """Every fault line, in FAULT_ORDER and, within a kind, the inbox family's first; lines that read the same (two
    feeds of one publisher) are one line naming both sources."""
    found = []
    if inputs.publisher_sources is None:
        count = len(news_feeds.refreshable(inputs.publishers))
        found.append(_fault("not_read", "publisher-feeds", [], FAULT_TEXT["not_read"].format(count=count)))
    found += _family_faults("official-feeds", inputs.inbox_sources, inputs, today, never)
    if inputs.publisher_sources is not None:
        found += _family_faults("publisher-feeds", inputs.publisher_sources, inputs, today, never)
    found += inputs.release_faults
    if inputs.story_of is None:
        found.append(_fault("stories", None, [], FAULT_TEXT["stories"]))
    merged: list[dict] = []
    for fault in found:
        same = next((line for line in merged if (line["kind"], line["family"], line["text"]) ==
                     (fault["kind"], fault["family"], fault["text"])), None)
        if same is None:
            merged.append(fault)
        else:
            same["sources"] = same["sources"] + fault["sources"]
    return sorted(merged, key=lambda fault: FAULT_ORDER.index(fault["kind"]))


def news_area(inputs: NewsInputs) -> dict:
    """The Desk's news area (see the module docstring). Pure: it reads only ``inputs``; every date is from its now."""
    today = inputs.now.astimezone(timezone.utc).date()
    rows = inputs.inbox_sources + (inputs.publisher_sources or [])
    unread = {row["key"] for row in rows if row["archive"]["state"] == "unreadable"}
    # An Event Inbox feed's current record is read apart from its archive, so its current entries stay listed; nothing
    # its unreadable archive would give (versions, an earlier sighting) is used. A publisher feed's are withheld.
    withheld = {key for key in unread if key not in event_inbox.SOURCES}
    archives = {key: held for key, held in inputs.archives.items() if key not in unread}
    hidden = list(inputs.rules["listed_only_when_chosen"]) if inputs.rules else []
    placed = [_placed(report, archives) for report in inputs.reports.values()
              if not report.get("indexed") and report["source"] not in withheld
              and report["source"] in inputs.publishers
              and inputs.publishers[report["source"]].display in news_registry.DISPLAY
              and (inputs.publisher_sources is not None or _inbox(report))]
    lists: dict[str, list[dict]] = {"items": [], "older": []}
    for report in placed:  # Each report is placed by its own time and kind first; groups form inside each list.
        found = _record_list(report, inputs.now, today)
        if found is not None:
            lists[found].append(report)
    released: dict[str, list[dict]] = {"items": [], "older": []}
    for row in inputs.releases:  # A CBS month is placed as a report is, by its first retrieval, and never grouped.
        found = _record_list(row, inputs.now, today)
        if found is not None:
            released[found].append(row)

    def grouped(listed: list[dict]) -> list[dict]:
        return [_item(members, inputs, hidden) for members in _groups(listed, inputs.story_of, inputs.names)]

    items = sorted(grouped(lists["items"]) + released["items"], key=_order)
    older = sorted(grouped(lists["older"]) + [_imported_item(item, inputs) for item in inputs.imported]
                   + released["older"], key=_order)
    from . import desk_events  # It imports this module for its rules, so it is imported here, not at the top.
    events = list(inputs.events)
    items, older = desk_events.merge(items, older, events, inputs.now, today)
    # An import is listed, and so is a CBS month.
    never = all(row["state"] == "never_refreshed" for row in rows) and not inputs.imported and not inputs.releases
    return {"state": "never_refreshed" if never else "ready", "problem": None, "window_days": WINDOW_DAYS,
            "first_view": FIRST_VIEW, "per_publisher": PER_PUBLISHER, "recent_days": RECENT_DAYS,
            "publishers_read": inputs.publisher_sources is not None,
            "rules": {"version": inputs.rules["news_version"] if inputs.rules else None,
                      "sha256": inputs.rules["sha256"] if inputs.rules else None, "problem": inputs.rules_problem},
            "listed_only_when_chosen": hidden, "items": items, "older": older,
            "facets": _facets(items, older), "faults": _faults(inputs, today, never),
            "sources": [source_line(row) for row in rows] + list(inputs.release_sources),
            "scopes": news_region.scope_lines(inputs.regions),
            "regions_problem": inputs.regions_problem,
            "events_problem": desk_events.problem(inputs.events_problem, events, inputs.now, today)}
