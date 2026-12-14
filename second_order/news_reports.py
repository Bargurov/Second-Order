"""Reports: every feed entry the local caches hold, official and publisher, as the news reads them (news-report-0.1).

The pool joins the Event Inbox cache (the five official feeds) and the publisher-feed cache (news_feeds), current
entries and retained ones, and gives each the registry's word on it (news_registry): its publisher's role (an official
release, a news report or a company's statement), what may be shown (the headline and link, and the feed's excerpt only
where the publisher allows it), and whether it may be material for a shared brief or a deeper analysis. A report's time
is the instant its feed states (``at_basis`` ``published``); when the feed states a calendar date but no usable time (a
date-only feed's placeholder, or a time whose zone contradicts its date), the end of that date in UTC, or when this
server first saw it if that was earlier (``dated``), so a dated release first retrieved days later is not taken for a
new one; otherwise when this server first saw it (``first_seen``). Every view says which.
Reading the pool reads the caches only: no publisher is contacted and nothing is written.
"""
from datetime import date, datetime, time, timedelta, timezone
import hashlib
import json
from email.utils import parsedate_tz
from pathlib import Path

from . import event_inbox, news_feeds, user_news
from .news_registry import PUBLISHERS, ROLE_LABEL, Publisher

REPORT_VERSION = "news-report-0.1"


def topics(publisher: Publisher, title: str, excerpt: str | None) -> list[dict]:
    """The interests a report concerns: its publisher's own topic (when it has one), and every interest whose terms it
    names."""
    found = user_news.topics(publisher.key, title, excerpt)
    own = publisher.interest
    if own is not None and not any(row["interest"] == own and row["basis"] == "source" for row in found):
        terms = next((row["terms"] for row in found if row["interest"] == publisher.interest), [])
        found = [row for row in found if row["interest"] != publisher.interest]
        found.append({"interest": publisher.interest, "basis": "source", "terms": terms})
    order = [interest.slug for interest in user_news.INTERESTS]
    return sorted(found, key=lambda row: order.index(row["interest"]))


def stated_day(published: dict) -> str | None:
    """The calendar date a feed states for an entry whose time is not a usable instant, or None."""
    if published["state"] == "date_only":
        return published["date"]
    if published["state"] != "unstated" or not published["as_stated"]:
        return None
    parsed = parsedate_tz(published["as_stated"])
    try:
        return date(parsed[0], parsed[1], parsed[2]).isoformat() if parsed else None
    except ValueError:
        return None


def report_time(published: dict, first_seen: str) -> tuple[str, str]:
    """(the report's time, its basis): the stated instant; else the stated date's end in UTC or the first sighting,
    whichever is earlier; else the first sighting."""
    if published["state"] == "stated":
        return published["utc"], "published"
    day = stated_day(published)
    seen = datetime.fromisoformat(first_seen)
    if day is not None:
        start = datetime.combine(date.fromisoformat(day), time(0), timezone.utc)
        if seen >= start:  # A date later than the first sighting is not believed; the sighting is used.
            end = start + timedelta(days=1, seconds=-1)
            return (first_seen if seen <= end else end.isoformat()), "dated"
    return first_seen, "first_seen"


LATER_THAN_SEEN = "The feed states a later time than this machine first saw the entry."
LATER_DATE_THAN_SEEN = "The feed states a later date than this machine first saw the entry."


def placed_time(published: dict, first_seen: str) -> dict:
    """A report's time as the Desk places it, one rule for every page that shows it: report_time from the first
    sighting, except that a stated time later than the sighting is not believed (the sighting places it), and a stated
    date later than the sighting, which report_time already does not believe, is said too. {"at", "at_basis", "note",
    "stated_later", "stated_day"}: the note names a later stated time or date before the feed's own note, and
    stated_day is the stated instant's UTC day, or the stated date, only when either is later than the sighting."""
    at, basis = report_time(published, first_seen)
    note, stated_later, day = published.get("note"), False, None
    if basis == "published" and datetime.fromisoformat(at) > datetime.fromisoformat(first_seen):
        at, basis, note, stated_later = first_seen, "first_seen", LATER_THAN_SEEN, True
        day = published["utc"][:10]  # The stated instant's UTC calendar day, as the server read it.
    elif basis == "first_seen" and stated_day(published) is not None:
        # report_time placed it by the sighting although a date is stated: the date is later than the sighting.
        note, stated_later = " ".join(part for part in (LATER_DATE_THAN_SEEN, note) if part), True
        day = stated_day(published)
    return {"at": at, "at_basis": basis, "note": note, "stated_later": stated_later, "stated_day": day}


def attribution(publisher: Publisher, item: dict) -> str:
    """The credit a report carries: its publisher's, preceded by the entry's creator where the publisher's licence asks
    for the creator to be credited (event_inbox.Source.credit_creator). An entry whose rights are read one by one and
    are not the publisher's own (feed_credits item rights) is credited to whom it names, as listed by the publisher."""
    rights = item.get("rights")
    if rights is not None and rights["basis"] != "own":
        return (f"By {', '.join(rights['credited'])}; listed by {publisher.name}" if rights["credited"] else
                f"Listed by {publisher.name}; creator not stated")
    creator = item.get("creator")
    return f"By {creator} for {publisher.attribution}" if creator else publisher.attribution


def _report(item: dict, listing: str, publisher: Publisher, source: event_inbox.Source) -> dict:
    # Item rights (feed_credits): an entry that is not the publisher's own is its headline and link, never material.
    rights = item.get("rights")
    own = rights is None or rights["basis"] == "own"
    display, material = (publisher.display, publisher.material) if own else ("headline", "none")
    shown_excerpt = item["excerpt"] if display == "headline_excerpt" and item["excerpt"] and \
        not item["excerpt_repeats_title"] else None
    published = user_news.published(item["feed_timestamp"], source)
    first_seen = item["first_seen_at"]
    last_seen = item["retrieved_at"] if listing == "current" else item["last_seen_at"]
    at, basis = report_time(published, first_seen)
    return {"report_version": REPORT_VERSION, "entry_id": item["id"], "version_sha256": item["content_sha256"],
            "source": publisher.key, "publisher": publisher.name, "role": publisher.role,
            "role_label": ROLE_LABEL[publisher.role], "kind": source.kind, "attribution": attribution(publisher, item),
            "title": item["title"], "title_shortened": item["title_truncated"], "excerpt": shown_excerpt,
            "excerpt_shortened": bool(shown_excerpt) and item["excerpt_truncated"], "link": item["link"],
            "published": published, "first_seen_at": first_seen, "last_seen_at": last_seen, "listing": listing,
            "stale": bool(item.get("stale")),
            "at": at, "at_basis": basis,
            "topics": topics(publisher, item["title"], shown_excerpt), "display": display,
            "material": material, "synthetic": publisher.synthetic,
            **({"item_rights": dict(rights)} if rights is not None else {})}


def _index_report(row: dict) -> dict:
    """An article the GDELT index listed and the operator attached to a story (news_index): its publisher is its
    domain, its title as indexed, its link; no excerpt, no text, never material."""
    from . import news_index
    seen = news_index._seen(row.get("seendate")) or row["attached_at"]
    return {"report_version": REPORT_VERSION, "entry_id": row["entry_id"],
            "version_sha256": hashlib.sha256(json.dumps(row, sort_keys=True).encode("utf-8")).hexdigest(),
            "source": news_index.SOURCE_KEY, "publisher": (row.get("domain") or "unknown").lower(), "role": "news",
            "role_label": ROLE_LABEL["news"], "kind": "News article listed by the GDELT index",
            "attribution": news_index.ATTRIBUTION, "title": row.get("title") or row["url"], "title_shortened": False,
            "excerpt": None, "excerpt_shortened": False, "link": row["url"],
            "published": {"as_stated": None, "element": None, "state": "unstated", "utc": None, "date": None,
                          "note": (f"Kept from a GDELT index lookup attached "
                                   f"{row['attached_at'][:16].replace('T', ' ')} UTC: the index saw it at {seen} and "
                                   "states no publication time. It is not checked again unless an editor looks the "
                                   "story up again.")},
            "first_seen_at": row["attached_at"], "last_seen_at": row["attached_at"], "listing": "current",
            "stale": False, "at": seen, "at_basis": "first_seen", "topics": [], "display": "headline",
            "material": "none", "synthetic": False, "indexed": True}


def pool(inbox: Path, feeds: Path, publishers: dict[str, Publisher] | None = None, index: Path | None = None) -> dict:
    """{reports: {entry_id: report}, sources: [what each source holds and how fresh it is]}. Reads only. ``index``
    adds the articles the operator attached from the GDELT index (news_index). The two cache reads are made here;
    ``assemble`` builds the pool from views a caller already holds."""
    publishers = publishers or PUBLISHERS
    third = [publisher for publisher in publishers.values() if publisher.feed is not None]
    found = assemble(event_inbox.inbox_view(inbox), news_feeds.feed_view(feeds, third), publishers)
    return _with_index(found, publishers, index)


def assemble(official: dict, others: dict, publishers: dict[str, Publisher]) -> dict:
    """{reports, sources} from the Event Inbox view and the publisher feeds' view, as ``pool`` gives them without the
    GDELT index. Reads nothing: the views are the caller's."""
    feeds = {p.key: p.feed for p in publishers.values() if p.feed is not None}
    reports: dict[str, dict] = {}
    for view, sources_of in ((official, event_inbox.SOURCES), (others, feeds)):
        for listing, rows in (("current", view["items"]), ("retained", view["retained"])):
            for item in rows:
                if item["source"] in publishers and item["id"] not in reports:
                    reports[item["id"]] = _report(item, listing, publishers[item["source"]], sources_of[item["source"]])
    rows = []
    for source in official["sources"] + others["sources"]:
        publisher = publishers.get(source["key"])
        if publisher is None:
            continue
        success = source["last_success"]
        attempt = source["last_attempt"]
        rows.append({"source": source["key"], "publisher": publisher.name, "label": source["label"],
                     "role": publisher.role, "role_label": ROLE_LABEL[publisher.role], "state": source["state"],
                     "last_success_at": success["retrieved_at"] if success else None,
                     "last_attempt_at": (attempt["finished_at"] or attempt["started_at"]) if attempt else None,
                     "stale": success is not None and source["state"] != "ok",
                     "reports": sum(1 for report in reports.values() if report["source"] == source["key"]),
                     "display": publisher.display, "material": publisher.material,
                     "attribution": publisher.attribution, "terms_url": publisher.terms_url,
                     "status": publisher.status, "synthetic": publisher.synthetic})
    return {"reports": reports, "sources": rows}


def _with_index(found: dict, publishers: dict[str, Publisher], index: Path | None) -> dict:
    """``found`` with the articles the operator attached from the GDELT index, and that source's row."""
    reports, rows = found["reports"], found["sources"]
    if index is not None and "gdelt-index" in publishers:
        from . import news_index
        held = news_index.entries(index)
        for row in held:
            reports.setdefault(row["entry_id"], _index_report(row))
        latest = news_index.last_lookup(index)
        publisher = publishers["gdelt-index"]
        rows.append({"source": publisher.key, "publisher": publisher.name, "label": "GDELT Project: news index lookups",
                     "role": publisher.role, "role_label": ROLE_LABEL[publisher.role],
                     "state": "never_refreshed" if latest is None else "ok" if latest["outcome"] == "ok" else "failed",
                     "last_success_at": latest["requested_at"] if latest and latest["outcome"] == "ok" else None,
                     "last_attempt_at": latest["requested_at"] if latest else None, "stale": False,
                     "reports": len(held), "display": publisher.display, "material": publisher.material,
                     "attribution": publisher.attribution, "terms_url": publisher.terms_url, "status": publisher.status,
                     "synthetic": publisher.synthetic})
    return {"reports": reports, "sources": rows}


def publisher_names(publishers: dict[str, Publisher] | None = None) -> set[str]:
    """Publisher names, case-folded, as a headline's trailing credit may give them."""
    return {publisher.name.casefold() for publisher in (publishers or PUBLISHERS).values()}
