"""The Desk's news page, from the report pool assembled out of views already read. SYNTHETIC publishers and feeds in
temporary folders only: nothing is requested from a real publisher and nothing is written but the test's own caches.
The news area's worlds are SYNTHETIC report and source dicts in the pool's and the views' shapes, under the real
registry's publishers (its fault lines name them); none comes from a real feed. An imported record is the BIS fakes'
SYNTHETIC snapshot record, imported into a temporary Event Inbox."""
import copy
from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
import json
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import bis_snapshot_fakes as bis_fakes  # noqa: E402
import test_bis_snapshot as bis  # noqa: E402
from market_fakes import Clock, fill_inbox, inbox_feeds  # noqa: E402
from news_desk_fakes import TARIFF, Feeds, desk_in, rfc822, trade_feeds  # noqa: E402
from test_event_inbox import FED, rss as inbox_rss  # noqa: E402
from second_order import (bis_snapshot, desk_collect, desk_news, event_inbox, inbox_imports, news_feeds,  # noqa: E402
                          news_region, news_registry, news_reports, news_stories, news_views)
from second_order.desk_news import NewsInputs, news_area  # noqa: E402

NOW = datetime(2026, 10, 14, 9, 0, tzinfo=timezone.utc)


class PoolFromViews(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.desk = desk_in(Path(folder.name), network=Feeds(trade_feeds(NOW)))
        fill_inbox(self.desk.inbox, inbox_feeds(fed=[("SYNTHETIC statement", "Tue, 13 Oct 2026 12:00:00 GMT")]),
                   Clock(NOW))
        synthetic = [publisher for publisher in self.desk.publishers.values() if publisher.synthetic]
        news_feeds.refresh(self.desk.feeds, self.desk.fetcher, synthetic, lambda: NOW)

    def reads(self, news=True) -> desk_collect.Reads:
        return desk_collect.Reads(SimpleNamespace(inbox=self.desk.inbox, news=self.desk if news else None),
                                  lambda: NOW)

    def test_pool_is_assemble_over_the_two_views(self):
        pubs = self.desk.publishers
        found = news_reports.pool(self.desk.inbox, self.desk.feeds, pubs)
        self.assertTrue(found["reports"])
        self.assertEqual(found, news_reports.assemble(
            event_inbox.inbox_view(self.desk.inbox),
            news_feeds.feed_view(self.desk.feeds, news_feeds.refreshable(pubs)), pubs))

    def test_reads_reads_each_cache_once(self):
        inbox_calls, feed_calls = [], []
        real_inbox, real_feed = event_inbox.inbox_view, news_feeds.feed_view

        def inbox_view(*args, **kwargs):
            inbox_calls.append(1)
            return real_inbox(*args, **kwargs)

        def feed_view(*args, **kwargs):
            feed_calls.append(1)
            return real_feed(*args, **kwargs)

        reads = self.reads()
        with patch.object(event_inbox, "inbox_view", inbox_view), patch.object(news_feeds, "feed_view", feed_view):
            reads.pool()
            desk_collect.publisher_feeds(reads)
            reads.pool()
        self.assertEqual((len(inbox_calls), len(feed_calls)), (1, 1))

    def test_without_news_the_pool_holds_only_the_inbox(self):
        reads = self.reads(news=False)
        self.assertIsNone(reads.publisher_view())
        found = reads.pool()
        self.assertTrue(found["reports"])
        self.assertEqual({report["source"] for report in found["reports"].values()} - set(event_inbox.SOURCES), set())
        self.assertEqual({row["source"] for row in found["sources"]} - set(event_inbox.SOURCES), set())


def write(case, body):
    folder = tempfile.TemporaryDirectory()
    case.addCleanup(folder.cleanup)
    path = Path(folder.name) / "news.json"
    path.write_text(json.dumps(body), encoding="utf-8")
    return path


class NewsRules(unittest.TestCase):
    def test_the_committed_file_hides_pr_newswire_and_techcrunch(self):
        self.assertEqual(desk_news.read_rules()["listed_only_when_chosen"], ["prnewswire-business", "techcrunch"])

    def test_an_unknown_key_publisher_or_version_is_refused(self):
        for body in ({"news_version": "desk-news-0.1", "listed_only_when_chosen": [], "extra": 1},
                     {"news_version": "desk-news-0.1", "listed_only_when_chosen": ["no-such-publisher"]},
                     {"news_version": "desk-news-0.2", "listed_only_when_chosen": []},
                     {"news_version": "desk-news-0.1", "listed_only_when_chosen": ["techcrunch", "techcrunch"]}):
            with self.assertRaises(desk_news.RulesRefused):
                desk_news.read_rules(write(self, body))


class Summary(unittest.TestCase):
    def test_two_sentences_at_most(self):
        self.assertEqual(desk_news.summary("One rose. Two fell. Three held."), ("One rose. Two fell.", True))

    def test_an_abbreviation_does_not_end_a_sentence(self):  # Review Focus 2
        self.assertEqual(desk_news.summary("U.S. crude oil imports rose. Exports fell.")[0],
                         "U.S. crude oil imports rose. Exports fell.")

    def test_a_long_first_sentence_is_cut_at_a_word_with_an_ellipsis(self):  # Review Focus 2
        text, cut = desk_news.summary("word " * 300)
        self.assertTrue(cut and text.endswith("…") and len(text) <= 240 and not text[:-1].endswith(" "))

    def test_two_sentences_over_240_keep_only_the_first(self):
        first = "A" * 150 + "."
        self.assertEqual(desk_news.summary(f"{first} {'B' * 150}."), (first, True))

    def test_a_stop_before_a_closing_quote_or_bracket_ends_a_sentence(self):
        self.assertEqual(desk_news.summary('He said "up." Then down. Third.'), ('He said "up." Then down.', True))
        self.assertEqual(desk_news.summary("He said (up.) Then down. Third."), ("He said (up.) Then down.", True))

    def test_none_and_blank_give_none(self):
        self.assertEqual(desk_news.summary(None), (None, False))
        self.assertEqual(desk_news.summary("   "), (None, False))


# ---------------------------------------------------------------- the news area

DESK_NOW = datetime(2026, 11, 16, 12, 0, tzinfo=timezone.utc)  # Today is 16 Nov: 19 days ago is 28 Oct.
HOUR, DAY = timedelta(hours=1), timedelta(days=1)
# A fixed copy of the committed rules: the owner's later tuning of content/desk/news.json breaks no test here.
RULES = {"news_version": desk_news.RULES_VERSION, "listed_only_when_chosen": ["prnewswire-business", "techcrunch"],
         "sha256": "a" * 64}
# A fixed copy of the four series scopes, all proposed, as news_region.read_regions gives them: the owner's later
# approval of a scope in content/desk/regions.json breaks no test here.
SCOPED = (("fed-monetary", "U.S. monetary policy, the whole feed", "https://www.federalreserve.gov/monetarypolicy.htm"),
          ("bls-cpi", "U.S. national statistics", "https://www.bls.gov/cpi/"),
          ("bls-empsit", "U.S. national statistics", "https://www.bls.gov/ces/"),
          ("census-indicators", "U.S. national statistics", "https://www.census.gov/economic-indicators/"))
REGIONS = {"regions_version": news_region.REGIONS_VERSION, "sha256": "b" * 64, "tags": [],
           "scopes": [{"source": key, "region": "us", "scope": scope, "status": "proposed", "approved_on": None,
                       "definitions": [{"url": url, "quote": "SYNTHETIC: a test copy of the publisher's definition.",
                                        "read_on": "2026-11-18"}]} for key, scope, url in SCOPED]}
INBOX_KEYS = list(event_inbox.SOURCES)
PUBLISHER_KEYS = [publisher.key for publisher in news_feeds.refreshable(news_registry.PUBLISHERS)]
EXCERPT = "A SYNTHETIC excerpt in the publisher's own words. It has a second sentence. And a third."
SAME = "Synthetic port strike halts container traffic at the main terminal"
UNSET = object()


def stamp(moment: datetime) -> str:
    return event_inbox.stamp(moment)


def published_as(basis: str, moment: datetime) -> dict:
    """What a feed states, as user_news.published gives it: an instant, a date with a placeholder time, or nothing."""
    if basis == "published":
        return {"as_stated": rfc822(moment), "element": "pubDate", "state": "stated", "utc": stamp(moment),
                "date": moment.date().isoformat(), "note": None}
    if basis == "dated":
        return {"as_stated": f"{rfc822(moment)[:16]} 00:00:00 GMT", "element": "pubDate", "state": "date_only",
                "utc": None, "date": moment.date().isoformat(),
                "note": "The feed gives a date with a placeholder time, so no time of day is stated."}
    return {"as_stated": None, "element": None, "state": "unstated", "utc": None, "date": None,
            "note": "The feed states no publication time for this entry."}


def report(source: str, title: str, at: datetime | None = None, first_seen: datetime | None = None,
           basis: str = "published", **fields) -> dict:
    """A SYNTHETIC report in the pool's shape (news_reports._report), timed by the pool's own rule."""
    publisher = news_registry.PUBLISHERS[source]
    moment = DESK_NOW - 2 * HOUR if at is None else at
    seen = moment if first_seen is None else first_seen
    feed = event_inbox.SOURCES.get(source) or publisher.feed
    entry_id = fields.pop("entry_id", f"{source}:{hashlib.sha256(title.encode('utf-8')).hexdigest()[:20]}")
    excerpt = fields.pop("excerpt", EXCERPT if publisher.display == "headline_excerpt" else None)
    published = published_as(basis, moment)
    time, time_basis = news_reports.report_time(published, stamp(seen))
    row = {"report_version": news_reports.REPORT_VERSION, "entry_id": entry_id,
           "version_sha256": hashlib.sha256(f"{entry_id}|{title}".encode("utf-8")).hexdigest(), "source": source,
           "publisher": publisher.name, "role": publisher.role,
           "role_label": news_registry.ROLE_LABEL[publisher.role], "kind": feed.kind,
           "attribution": publisher.attribution, "title": title, "title_shortened": False, "excerpt": excerpt,
           "excerpt_shortened": False, "link": f"https://{feed.link_host}/synthetic/{entry_id[-8:]}",
           "published": published, "first_seen_at": stamp(seen), "last_seen_at": stamp(seen), "listing": "current",
           "stale": False, "at": time, "at_basis": time_basis,
           "topics": news_reports.topics(publisher, title, excerpt), "display": publisher.display,
           "material": publisher.material, "synthetic": publisher.synthetic}
    row.update(fields)
    return row


def source(key: str, state: str = "ok", success=UNSET, attempt: datetime | None = None, archive: str = "ok") -> dict:
    """A source as event_inbox.inbox_view and news_feeds.feed_view serve it."""
    feed = event_inbox.SOURCES.get(key) or news_registry.PUBLISHERS[key].feed
    if success is UNSET:
        success = DESK_NOW - 2 * HOUR if state == "ok" else None
    started = attempt or (success if state == "ok" else DESK_NOW - 2 * HOUR)
    last_attempt = None if state == "never_refreshed" else {
        "started_at": stamp(started), "finished_at": stamp(started), "outcome": state, "detail": None,
        "http_status": 200 if state == "ok" else None}
    latest = None if state in ("never_refreshed", "not_requested") else {
        "started_at": stamp(started), "counts": {"new": 1 if state == "ok" else 0, "changed": 0}}
    return {"key": key, "label": feed.label, "publisher": feed.publisher, "kind": feed.kind, "state": state,
            "problem": None, "last_attempt": last_attempt,
            "last_success": None if success is None else {"retrieved_at": stamp(success), "listed": 1,
                                                          "item_count": 1, "skipped_count": 0},
            "archive": {"state": archive, "retained": 0,
                        "problem": "The local archive is not readable JSON" if archive == "unreadable" else None},
            "acquisitions": {"count": 0 if latest is None else 1, "latest": latest, "unreadable_newer": []}}


def family(keys: list[str], *changed: dict, **every) -> list[dict]:
    """Each key's source, as ``every`` makes it, except those given in ``changed``."""
    found = {row["key"]: row for row in changed}
    return [found.get(key) or source(key, **every) for key in keys]


def inputs(*reports, imported=(), inbox_sources=None, publisher_sources=UNSET, archives=None, story_of=UNSET,
           followed=(), chained=(), rules=RULES, rules_problem=None, regions=REGIONS, regions_problem=None,
           now=DESK_NOW) -> NewsInputs:
    return NewsInputs(
        reports={row["entry_id"]: row for row in reports}, imported=list(imported),
        inbox_sources=family(INBOX_KEYS) if inbox_sources is None else inbox_sources,
        publisher_sources=family(PUBLISHER_KEYS) if publisher_sources is UNSET else publisher_sources,
        archives={} if archives is None else archives, story_of={} if story_of is UNSET else story_of,
        names=news_reports.publisher_names(news_registry.PUBLISHERS), publishers=news_registry.PUBLISHERS,
        followed=set(followed), chained=set(chained), rules=rules, rules_problem=rules_problem, regions=regions,
        regions_problem=regions_problem, check_after={"official-feeds": 2, "publisher-feeds": 2}, now=now)


def import_chips(inbox: Path, root: Path) -> dict:
    """The BIS fakes' chips record (listed 30 Sep 2026 16:00 UTC, tagged "China") imported into ``inbox`` from a
    SYNTHETIC snapshot written under ``root``, as inbox_imports.items lists it."""
    sources = bis_fakes.write_snapshot(root / "bis-sources", releases=bis_fakes.standard_releases())
    index = bis_snapshot.open_index(sources, root / "bis-index", lambda: bis.CLOCK)[0]
    key = next(record["key"] for record in index["records"] if record["document"]["path"] == bis.CHIPS)
    inbox_imports.run_import(index, {"keys": [key], "decisions": {}}, inbox, lambda: bis.CLOCK)
    return next(item for item in inbox_imports.items(inbox)[0] if item["id"] == f"{inbox_imports.SOURCE_KEY}:{key}")


def tree(root: Path) -> dict:
    """Every path below root (folders too) with its bytes' digest: a new file, folder or change shows."""
    return {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file()
            else "folder" for path in sorted(root.rglob("*"))}


class NewsArea(unittest.TestCase):
    def test_window_order_and_first_seen_never_counts_as_published(self):
        area = news_area(inputs(report("bls-cpi", "Synthetic CPI rose", at=DESK_NOW - 30 * DAY,
                                       first_seen=DESK_NOW - HOUR),
                                report("eia-todayinenergy", "Synthetic hydro fell", at=DESK_NOW - 3 * DAY,
                                       first_seen=DESK_NOW - HOUR),
                                report("fed-monetary", "Synthetic statement", at=DESK_NOW - DAY)))
        self.assertEqual([item["title"] for item in area["items"]], ["Synthetic statement", "Synthetic hydro fell"])
        self.assertEqual([item["title"] for item in area["older"]], ["Synthetic CPI rose"])
        self.assertEqual(area["older"][0]["at"], stamp(DESK_NOW - 30 * DAY))

    def test_the_area_and_each_item_have_every_key(self):
        area = news_area(inputs(report("fed-monetary", "Synthetic statement")))
        self.assertEqual(list(area), ["state", "problem", "window_days", "first_view", "per_publisher",
                                      "recent_days", "publishers_read", "rules", "listed_only_when_chosen", "items",
                                      "older", "facets", "faults", "sources", "scopes", "regions_problem",
                                      "events_problem"])
        self.assertEqual((area["scopes"], area["regions_problem"], area["events_problem"]),
                         (news_region.scope_lines(REGIONS), None, None))
        self.assertEqual((area["state"], area["problem"], area["window_days"], area["first_view"],
                          area["per_publisher"], area["recent_days"], area["publishers_read"]),
                         ("ready", None, 14, 8, 2, 7, True))
        self.assertEqual(area["rules"], {"version": "desk-news-0.1", "sha256": "a" * 64, "problem": None})
        self.assertEqual(area["listed_only_when_chosen"], ["prnewswire-business", "techcrunch"])
        (item,) = area["items"]
        self.assertEqual(list(item), ["id", "entry_id", "version_sha256", "source", "publisher", "short_name", "role",
                                      "kind", "title", "link", "summary", "summary_shortened", "at", "at_basis",
                                      "undated", "first_seen_at", "updated_at", "topics", "display", "audience",
                                      "default_hidden", "record", "analyze", "triage", "region", "internal_path",
                                      "follow", "followed", "chain", "also", "details"])
        self.assertEqual(list(item["details"]), ["raw", "element", "note", "stated_later", "stated_day", "credit",
                                                 "credit_visible",
                                                 "terms_url", "version", "versions", "import_label"])
        self.assertEqual((item["details"]["stated_later"], item["undated"], item["details"]["import_label"]),
                         (False, False, None))
        # An imported record's item has the same keys, in the same order, and so have its details.
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        imported = import_chips(Path(folder.name) / "inbox", Path(folder.name))
        (row,) = news_area(inputs(imported=[imported]))["older"]
        self.assertEqual((list(row), list(row["details"])), (list(item), list(item["details"])))
        self.assertEqual((item["short_name"], item["role"], item["audience"], item["summary"],
                          item["summary_shortened"], item["updated_at"]),
                         ("Federal Reserve", "official", "service",
                          "A SYNTHETIC excerpt in the publisher's own words. It has a second sentence.", True, None))
        self.assertEqual([topic["interest"] for topic in item["topics"]], ["monetary-policy"])
        self.assertEqual(item["details"]["terms_url"], news_registry.PUBLISHERS["fed-monetary"].terms_url)
        self.assertEqual([line["key"] for line in area["sources"]], INBOX_KEYS + PUBLISHER_KEYS)

    def test_ties_go_to_a_stated_time_then_a_date_then_the_publisher_name(self):
        # The Fed's name sorts first and WTO's last: only the basis puts them after. The ECB's name sorts before the
        # Census Bureau's ("European" before "U.S."), its key after ("ecb-press" after "census-indicators").
        moment = DESK_NOW - 3 * HOUR
        area = news_area(inputs(report("fed-monetary", "Synthetic undated statement", at=moment, basis="first_seen"),
                                report("wto-news", "Synthetic dated notice", at=moment, basis="dated"),
                                report("census-indicators", "Synthetic indicator", at=moment),
                                report("ecb-press", "Synthetic decision", at=moment)))
        self.assertEqual({item["at"] for item in area["items"]}, {stamp(moment)})
        self.assertEqual([(item["short_name"], item["at_basis"]) for item in area["items"]],
                         [("ECB", "published"), ("Census Bureau", "published"), ("WTO", "dated"),
                          ("Federal Reserve", "first_seen")])

    def test_articles_attached_from_the_index_are_not_listed(self):
        indexed = {**report("voa-news", "Synthetic indexed article"), "source": "gdelt-index",
                   "publisher": "example.org", "display": "headline", "excerpt": None, "indexed": True}
        self.assertEqual(news_area(inputs(indexed))["items"], [])

    def test_a_dated_entry_keeps_its_date_and_no_time(self):
        row = report("wto-news", "Synthetic dated notice", at=datetime(2026, 11, 13, tzinfo=timezone.utc),
                     first_seen=DESK_NOW - DAY, basis="dated")
        (item,) = news_area(inputs(row))["items"]
        self.assertEqual((item["at"], item["at_basis"]), ("2026-11-13T23:59:59+00:00", "dated"))
        self.assertEqual((item["details"]["raw"], item["details"]["element"]),
                         (row["published"]["as_stated"], "pubDate"))
        self.assertEqual(item["first_seen_at"], stamp(DESK_NOW - DAY))

    def test_a_future_stated_time_is_placed_by_first_sighting(self):  # Review Focus 1
        first_seen = DESK_NOW - HOUR
        area = news_area(inputs(report("wto-news", "Synthetic misdated notice", at=DESK_NOW + 2 * DAY,
                                       first_seen=first_seen),
                                report("eia-todayinenergy", "Synthetic article", at=DESK_NOW - HOUR / 2)))
        self.assertEqual([item["title"] for item in area["items"]], ["Synthetic article", "Synthetic misdated notice"])
        item = area["items"][1]
        self.assertEqual((item["at"], item["at_basis"]), (stamp(first_seen), "first_seen"))
        self.assertEqual(item["details"]["note"], "The feed states a later time than this machine first saw the entry.")
        self.assertEqual(item["details"]["raw"], rfc822(DESK_NOW + 2 * DAY))
        # The card must not read "date not stated": the flag tells a later stated time from none stated.
        self.assertEqual((item["details"]["stated_later"], area["items"][0]["details"]["stated_later"]), (True, False))
        # The server serves the day it read, so the page never parses the raw text.
        self.assertEqual((item["details"]["stated_day"], area["items"][0]["details"]["stated_day"]),
                         (stamp(DESK_NOW + 2 * DAY)[:10], None))
        ahead = news_area(inputs(report("wto-news", "Synthetic notice seen by a clock ahead", at=DESK_NOW + HOUR)))
        self.assertEqual((ahead["items"], ahead["older"]), ([], []))  # Never a time later than now.

    def test_a_stated_date_later_than_the_sighting_is_flagged_and_an_unstated_one_is_not(self):
        first_seen = DESK_NOW - HOUR
        dated = report("wto-news", "Synthetic notice dated ahead", at=DESK_NOW + 2 * DAY, first_seen=first_seen,
                       basis="dated")
        unstated = report("fed-monetary", "Synthetic undated statement", at=first_seen, basis="first_seen")
        found = {item["title"]: item for item in news_area(inputs(dated, unstated))["items"]}
        later, none = found["Synthetic notice dated ahead"], found["Synthetic undated statement"]
        self.assertEqual((later["at"], later["at_basis"], later["details"]["stated_later"]),
                         (stamp(first_seen), "first_seen", True))
        self.assertEqual(later["details"]["note"],
                         "The feed states a later date than this machine first saw the entry. The feed gives a date "
                         "with a placeholder time, so no time of day is stated.")
        self.assertEqual(later["details"]["raw"], dated["published"]["as_stated"])
        self.assertEqual((later["details"]["stated_day"], none["details"]["stated_day"]),
                         (dated["published"]["date"], None))
        self.assertEqual((none["at_basis"], none["details"]["stated_later"], none["details"]["raw"]),
                         ("first_seen", False, None))

    def test_an_empty_date_element_serves_a_null_raw_stamp_never_an_empty_one(self):
        """An empty <pubDate/> (RSS) or <published></published> (Atom) states nothing: Details serves null, never "" (the
        page's reader refuses "", and with it the whole Desk), and the entry is placed by its first sighting. Read
        through the real parser (event_inbox.parse_feed, by a refresh from a simulated network) and the pool."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        feeds = inbox_feeds(empsit=[("Synthetic situation without a date", "")])
        feeds[FED] = [(200, inbox_rss([
            "<item><title>Synthetic statement without a date</title>"
            "<link>https://www.federalreserve.gov/newsevents/pressreleases/monetary20261116a.htm</link>"
            "<guid>synthetic-empty-date</guid><pubDate/></item>"]))]
        parsed = event_inbox.parse_feed(feeds[FED][0][1], event_inbox.SOURCES["fed-monetary"])
        self.assertEqual(parsed["items"][0]["feed_timestamp"]["raw"], "")  # The parser keeps the empty value as given.
        seen = DESK_NOW - HOUR
        view = fill_inbox(Path(folder.name) / "inbox", feeds, Clock(seen))
        pool = news_reports.assemble(view, {"items": [], "retained": [], "sources": []}, news_registry.PUBLISHERS)
        self.assertEqual({report["published"]["as_stated"] for report in pool["reports"].values()}, {""})
        area = news_area(inputs(*pool["reports"].values()))
        self.assertEqual(sorted((item["title"], item["at"], item["at_basis"], item["details"]["raw"],
                                 item["details"]["element"]) for item in area["items"]),
                         [("Synthetic situation without a date", stamp(seen), "first_seen", None, "Atom published"),
                          ("Synthetic statement without a date", stamp(seen), "first_seen", None, "RSS pubDate")])
        self.assertEqual({item["details"]["stated_later"] for item in area["items"]}, {False})  # Nothing was stated.

    def test_a_headline_with_no_assessment_or_brief_is_listed(self):
        row = report("prnewswire-business", "Synthetic Maker reports results", display="headline", excerpt=None)
        (item,) = news_area(inputs(row))["items"]
        self.assertEqual((item["summary"], item["summary_shortened"], item["default_hidden"]), (None, False, True))
        self.assertEqual((item["title"], item["link"], item["role"], item["display"]),
                         (row["title"], row["link"], "company", "headline"))

    def test_follow_and_internal_path_only_for_inbox_entries(self):
        fed = report("fed-monetary", "Synthetic statement", at=DESK_NOW - HOUR)
        voa = report("voa-news", "Synthetic report", at=DESK_NOW - 2 * HOUR)
        a, b = news_area(inputs(fed, voa))["items"]
        self.assertEqual((a["follow"], a["internal_path"].startswith("/events/inbox/")), (True, True))
        self.assertIn("%3A", a["internal_path"])
        self.assertEqual((b["follow"], b["internal_path"], b["details"]["credit_visible"]), (False, None, True))
        self.assertFalse(a["details"]["credit_visible"])
        a, b = news_area(inputs(fed, voa, followed={fed["entry_id"]}, chained={fed["entry_id"]}))["items"]
        self.assertEqual((a["follow"], a["followed"], a["chain"], a["internal_path"] is not None),
                         (False, True, True, True))
        self.assertEqual((b["followed"], b["chain"]), (False, False))

    def test_a_publisher_without_a_credit_serves_none_never_an_empty_one(self):
        # BLS's registry attribution is "": the page's reader refuses an empty credit, and with it the whole Desk.
        self.assertEqual(news_registry.PUBLISHERS["bls-cpi"].attribution, "")
        cpi = report("bls-cpi", "Synthetic CPI rose", at=DESK_NOW - HOUR)
        voa = report("voa-news", "Synthetic report without its credit", at=DESK_NOW - 2 * HOUR, attribution="")
        credited = report("eia-todayinenergy", "Synthetic hydro fell", at=DESK_NOW - 3 * HOUR)
        a, b, c = news_area(inputs(cpi, voa, credited))["items"]
        self.assertEqual((a["source"], a["details"]["credit"], a["details"]["credit_visible"]), ("bls-cpi", None, False))
        # A publisher whose credit belongs on the face (VOA) shows none when there is none to show.
        self.assertEqual((b["source"], b["details"]["credit"], b["details"]["credit_visible"]), ("voa-news", None, False))
        self.assertEqual(c["details"]["credit"], news_registry.PUBLISHERS["eia-todayinenergy"].attribution)

    def test_same_headline_collapses_only_ungrouped_reports(self):
        r1 = report("voa-news", SAME, at=DESK_NOW - 10 * HOUR)
        r2 = report("globalvoices", SAME, at=DESK_NOW - 5 * HOUR)
        grouped = "Synthetic ministers sign the river treaty after long talks"
        r3 = report("ec-press", grouped, at=DESK_NOW - 9 * HOUR)
        r4 = report("ecb-press", grouped, at=DESK_NOW - 8 * HOUR)  # Detached by the operator into a story of its own.
        area = news_area(inputs(r1, r2, r3, r4, story_of={r3["entry_id"]: "story-a", r4["entry_id"]: "story-b"}))
        self.assertEqual([(item["entry_id"], [also["publisher"] for also in item["also"]]) for item in area["items"]],
                         [(r4["entry_id"], []), (r3["entry_id"], []), (r1["entry_id"], ["Global Voices"])])
        collapsed = area["items"][2]
        self.assertEqual((collapsed["at"], collapsed["title"], collapsed["link"]), (r1["at"], SAME, r1["link"]))
        self.assertEqual(collapsed["also"], [{"publisher": "Global Voices", "short_name": "Global Voices",
                                              "at": r2["at"], "link": r2["link"], "basis": "same_headline"}])

    def test_an_ungrouped_repeat_joins_its_story(self):
        # One Event Inbox entry and a publisher report in the story (two Inbox entries would be two rows).
        s1 = report("eia-todayinenergy", SAME, at=DESK_NOW - 20 * HOUR)
        s2 = report("globalvoices", "Synthetic shippers reroute cargo around the strike", at=DESK_NOW - 18 * HOUR)
        repeat = report("voa-news", SAME, at=DESK_NOW - 10 * HOUR)
        (item,) = news_area(inputs(s1, s2, repeat, story_of={s1["entry_id"]: "story-a",
                                                             s2["entry_id"]: "story-a"}))["items"]
        self.assertEqual((item["entry_id"], item["at"]), (s1["entry_id"], s1["at"]))
        self.assertEqual([(also["short_name"], also["basis"]) for also in item["also"]],
                         [("Global Voices", "story"), ("Voice of America", "same_headline")])

    def test_shared_names_without_the_headline_stay_apart(self):
        area = news_area(inputs(report("voa-news", "Synthetic Republic raises steel tariff to 15%",
                                       at=DESK_NOW - 3 * HOUR),
                                report("globalvoices", "Synthetic Republic steel tariff of 15% draws protest",
                                       at=DESK_NOW - 2 * HOUR)))
        self.assertEqual([len(item["also"]) for item in area["items"]], [0, 0])

    def test_the_same_headline_more_than_72_hours_apart_stays_apart(self):
        early = report("voa-news", SAME, at=DESK_NOW - 90 * HOUR)
        late = report("globalvoices", SAME, at=DESK_NOW - 10 * HOUR)
        area = news_area(inputs(early, late))
        self.assertEqual([(item["entry_id"], item["also"]) for item in area["items"]],
                         [(late["entry_id"], []), (early["entry_id"], [])])

    def test_a_story_report_older_than_the_window_does_not_take_its_new_member_along(self):  # Review Focus 3
        # The split comes before grouping: the new member stays in Latest; the old publisher report, which did not
        # arrive recently, is listed nowhere (an old Event Inbox entry would be under older: HomePlacement).
        old = report("ecb-press", "Synthetic grid study published", at=DESK_NOW - 20 * DAY)
        new = report("voa-news", "Synthetic follow-up on the grid study", at=DESK_NOW - DAY)
        area = news_area(inputs(old, new, story_of={old["entry_id"]: "story-a", new["entry_id"]: "story-a"}))
        self.assertEqual([(item["entry_id"], item["at"], item["also"]) for item in area["items"]],
                         [(new["entry_id"], stamp(DESK_NOW - DAY), [])])
        self.assertEqual(area["older"], [])

    def test_an_old_inbox_entry_changed_this_week_is_in_older_marked_updated(self):  # acceptance 7a
        # A retained entry carries its current version's first sighting; the archive holds the entry's first.
        changed = report("eia-todayinenergy", "Synthetic article, revised", at=DESK_NOW - 30 * DAY,
                         first_seen=DESK_NOW - 2 * HOUR, listing="retained")
        quiet = report("fed-monetary", "Synthetic old statement", at=DESK_NOW - 30 * DAY)
        versions = [{"content_sha256": "0" * 64, "first_seen_at": stamp(DESK_NOW - 30 * DAY)},
                    {"content_sha256": changed["version_sha256"], "first_seen_at": stamp(DESK_NOW - 2 * HOUR)}]
        archives = {"eia-todayinenergy": {changed["entry_id"]: versions},
                    "fed-monetary": {quiet["entry_id"]: [{"content_sha256": quiet["version_sha256"],
                                                          "first_seen_at": stamp(DESK_NOW - 30 * DAY)}]}}
        area = news_area(inputs(changed, quiet, archives=archives))
        self.assertEqual(area["items"], [])
        # Every Event Inbox entry published before the window is under older; only the changed one is marked updated.
        found = {item["entry_id"]: item for item in area["older"]}
        self.assertEqual(set(found), {changed["entry_id"], quiet["entry_id"]})
        item = found[changed["entry_id"]]
        self.assertEqual((item["entry_id"], item["updated_at"], item["first_seen_at"]),
                         (changed["entry_id"], stamp(DESK_NOW - 2 * HOUR), stamp(DESK_NOW - 30 * DAY)))
        self.assertEqual((item["details"]["version"], item["details"]["versions"]), (2, 2))
        self.assertEqual((found[quiet["entry_id"]]["updated_at"], found[quiet["entry_id"]]["details"]["version"]),
                         (None, 1))

    def test_an_official_feed_with_an_unreadable_archive_keeps_its_current_entries(self):
        # Its current record is valid: its entries stay listed with their actions, and what only the archive holds (the
        # version history, an earlier archived sighting, a newer version's time) is not shown, even if versions are
        # handed in for it.
        entry = report("eia-todayinenergy", "Synthetic article", first_seen=DESK_NOW - 3 * HOUR)
        archived = [{"first_seen_at": stamp(DESK_NOW - 9 * DAY), "content_sha256": "0" * 64},
                    {"first_seen_at": stamp(DESK_NOW - 3 * HOUR), "content_sha256": entry["version_sha256"]}]
        area = news_area(inputs(entry, report("fed-monetary", "Synthetic statement"),
                                inbox_sources=family(INBOX_KEYS, source("eia-todayinenergy", archive="unreadable")),
                                archives={"eia-todayinenergy": {entry["entry_id"]: archived}}))
        self.assertEqual(sorted(item["source"] for item in area["items"]), ["eia-todayinenergy", "fed-monetary"])
        eia = next(item for item in area["items"] if item["source"] == "eia-todayinenergy")
        self.assertEqual((eia["analyze"], eia["triage"], eia["follow"], eia["internal_path"]),
                         (True, True, True, desk_news.event_path(entry["entry_id"])))
        self.assertEqual((eia["first_seen_at"], eia["updated_at"], eia["details"]["version"],
                          eia["details"]["versions"]), (entry["first_seen_at"], None, None, None))
        self.assertEqual(area["faults"], [{"kind": "archive", "family": "official-feeds",
                                           "sources": ["eia-todayinenergy"],
                                           "text": "EIA: its archive cannot be read, so its current entries are listed "
                                                   "without their version history."}])
        line = next(line for line in area["sources"] if line["key"] == "eia-todayinenergy")
        self.assertEqual(line["reason"], desk_news.ARCHIVE_LISTED.format(
            problem="The local archive is not readable JSON"))

    def test_an_official_feed_listing_nothing_never_says_its_entries_are_listed(self):
        # Its record cannot be read either (or it has never been retrieved): no current entry is listed, so its archive
        # line says its entries are not listed, as before, never that they are listed without their history.
        for broken in (source("eia-todayinenergy", "unreadable", archive="unreadable"),
                       source("eia-todayinenergy", "failed", success=None, archive="unreadable")):
            area = news_area(inputs(report("fed-monetary", "Synthetic statement"),
                                    inbox_sources=family(INBOX_KEYS, broken)))
            self.assertEqual([item["source"] for item in area["items"]], ["fed-monetary"])
            self.assertEqual([f["text"] for f in area["faults"] if f["kind"] == "archive"],
                             ["EIA: its entries cannot be listed; its archive cannot be read."], broken["state"])
            line = next(line for line in area["sources"] if line["key"] == "eia-todayinenergy")
            self.assertIn(desk_news.ARCHIVE_NOT_READ.format(problem="The local archive is not readable JSON"),
                          line["reason"])
            self.assertNotIn("are listed", line["reason"])

    def test_a_publisher_feed_with_an_unreadable_archive_still_lists_nothing(self):
        area = news_area(inputs(report("voa-news", "Synthetic report"), report("fed-monetary", "Synthetic statement"),
                                publisher_sources=family(PUBLISHER_KEYS, source("voa-news", archive="unreadable"))))
        self.assertEqual([item["source"] for item in area["items"]], ["fed-monetary"])
        self.assertEqual([(f["family"], f["text"]) for f in area["faults"] if f["kind"] == "archive"],
                         [("publisher-feeds", "Voice of America: its entries cannot be listed; its archive cannot be "
                                              "read.")])
        line = next(line for line in area["sources"] if line["key"] == "voa-news")
        self.assertEqual(line["reason"], desk_news.ARCHIVE_NOT_READ.format(
            problem="The local archive is not readable JSON"))

    def test_a_stale_family_with_no_item_in_the_window_still_has_its_fault(self):  # Review Focus 5
        area = news_area(inputs(report("voa-news", "Synthetic old report", at=DESK_NOW - 19 * DAY),
                                report("fed-monetary", "Synthetic statement"),
                                publisher_sources=family(PUBLISHER_KEYS, success=DESK_NOW - 19 * DAY)))
        self.assertEqual([item["source"] for item in area["items"]], ["fed-monetary"])
        self.assertEqual(area["older"], [])
        self.assertEqual([f["kind"] for f in area["faults"]], ["stale"])
        self.assertIn("19 days ago", area["faults"][0]["text"])
        self.assertEqual(area["faults"][0], {
            "kind": "stale", "family": "publisher-feeds", "sources": PUBLISHER_KEYS,
            "text": "The 16 publisher feeds (11 official, 4 news, 1 company) were last refreshed on 28 Oct, "
                    "19 days ago."})

    def test_a_stale_line_counts_only_the_feeds_retrieved_on_its_day(self):
        publisher = family(PUBLISHER_KEYS, source("voa-news", success=DESK_NOW - 25 * DAY),
                           source("sec-press", "never_refreshed"), success=DESK_NOW - 19 * DAY)
        stale = next(f for f in news_area(inputs(publisher_sources=publisher))["faults"] if f["kind"] == "stale")
        self.assertEqual(stale["text"], "14 of the 16 publisher feeds (10 official, 3 news, 1 company) were last "
                                        "refreshed on 28 Oct, 19 days ago.")
        self.assertEqual(stale["sources"], [k for k in PUBLISHER_KEYS if k not in ("voa-news", "sec-press")])

    def test_a_partial_inbox_family_says_how_many_of_its_feeds(self):
        inbox = family(INBOX_KEYS, source("bls-cpi", "failed", success=DESK_NOW - 5 * DAY), success=DESK_NOW - 3 * DAY)
        self.assertIn("4 of the 5 inbox feeds were last refreshed on 13 Nov, 3 days ago.",
                      [f["text"] for f in news_area(inputs(inbox_sources=inbox))["faults"]])

    def test_a_stale_inbox_reads_as_inbox_feeds(self):
        area = news_area(inputs(inbox_sources=family(INBOX_KEYS, success=DESK_NOW - 3 * DAY)))
        self.assertEqual([f["text"] for f in area["faults"]],
                         ["The 5 inbox feeds were last refreshed on 13 Nov, 3 days ago."])

    def test_a_family_never_refreshed_beside_a_refreshed_one_says_so(self):
        area = news_area(inputs(inbox_sources=family(INBOX_KEYS, state="never_refreshed")))
        self.assertEqual(area["state"], "ready")
        self.assertEqual(area["faults"], [{"kind": "stale", "family": "official-feeds", "sources": INBOX_KEYS,
                                           "text": "The 5 inbox feeds have not been refreshed on this machine yet."}])
        area = news_area(inputs(publisher_sources=family(PUBLISHER_KEYS, state="never_refreshed")))
        self.assertEqual([f["text"] for f in area["faults"]],
                         ["The 16 publisher feeds have not been refreshed on this machine yet."])

    def test_fault_lines_name_sources_by_short_name_in_a_fixed_order(self):
        inbox = family(INBOX_KEYS, source("wto-news", "failed", success=DESK_NOW - 4 * DAY),
                       source("eia-todayinenergy", archive="unreadable"),
                       source("bls-empsit", "not_requested", attempt=DESK_NOW - HOUR),
                       source("bls-cpi", "not_requested", attempt=DESK_NOW - HOUR))
        publisher = family(PUBLISHER_KEYS, source("sec-press", "not_requested", attempt=DESK_NOW - 21 * DAY),
                           source("ons-publications", "not_requested", attempt=DESK_NOW - 21 * DAY),
                           success=DESK_NOW - 19 * DAY)
        area = news_area(inputs(inbox_sources=inbox, publisher_sources=publisher, story_of=None))
        self.assertEqual([(f["kind"], f["family"], f["sources"], f["text"]) for f in area["faults"]], [
            ("stale", "publisher-feeds", [k for k in PUBLISHER_KEYS if k not in ("sec-press", "ons-publications")],
             "14 of the 16 publisher feeds (9 official, 4 news, 1 company) were last refreshed on 28 Oct, "
             "19 days ago."),
            ("not_requested", "official-feeds", ["bls-empsit", "bls-cpi"],
             "BLS: not requested on 16 Nov; the contact was not set then."),
            ("not_requested", "publisher-feeds", ["ons-publications", "sec-press"],
             "ONS and SEC: not requested on 26 Oct; the contact was not set then."),
            ("failed", "official-feeds", ["wto-news"], "WTO: the last request failed; entries shown are from 12 Nov."),
            ("archive", "official-feeds", ["eia-todayinenergy"],
             "EIA: its archive cannot be read, so its current entries are listed without their version history."),
            ("stories", None, [], "Story groups could not be read; reports are listed one by one.")])

    def test_two_feeds_of_one_publisher_that_read_the_same_are_one_line(self):
        inbox = family(INBOX_KEYS, *(source(key, "failed", success=DESK_NOW - 4 * DAY, archive="unreadable")
                                     for key in ("bls-empsit", "bls-cpi")))
        faults = news_area(inputs(inbox_sources=inbox))["faults"]
        self.assertEqual([(f["kind"], f["sources"], f["text"]) for f in faults],
                         [("failed", ["bls-empsit", "bls-cpi"],
                           "BLS: the last request failed; entries shown are from 12 Nov."),
                          ("archive", ["bls-empsit", "bls-cpi"],
                           "BLS: its archive cannot be read, so its current entries are listed without their version "
                           "history.")])

    def test_dates_in_fault_lines_carry_another_year(self):
        area = news_area(inputs(inbox_sources=family(INBOX_KEYS, source(
            "wto-news", "failed", success=datetime(2025, 12, 30, 9, tzinfo=timezone.utc)))))
        self.assertEqual([f["text"] for f in area["faults"]],
                         ["WTO: the last request failed; entries shown are from 30 Dec 2025."])
        area = news_area(inputs(inbox_sources=family(INBOX_KEYS, source("wto-news", "failed", success=None))))
        self.assertEqual([f["text"] for f in area["faults"]],
                         ["WTO: the last request failed; none of its entries has been retrieved on this machine."])

    def test_local_operator_mode_says_the_publisher_feeds_are_not_read(self):
        area = news_area(inputs(report("fed-monetary", "Synthetic statement"), publisher_sources=None))
        self.assertEqual((area["state"], area["publishers_read"]), ("ready", False))
        self.assertEqual(area["faults"], [{"kind": "not_read", "family": "publisher-feeds", "sources": [],
                                           "text": "The 16 publisher feeds are read on a server with accounts."}])
        self.assertEqual([line["key"] for line in area["sources"]], INBOX_KEYS)

    def test_an_unreadable_newsroom_lists_reports_one_by_one(self):
        r1 = report("voa-news", SAME, at=DESK_NOW - 10 * HOUR)
        r2 = report("globalvoices", SAME, at=DESK_NOW - 5 * HOUR)
        area = news_area(inputs(r1, r2, story_of=None))
        self.assertEqual([(item["entry_id"], item["also"]) for item in area["items"]],
                         [(r2["entry_id"], []), (r1["entry_id"], [])])
        self.assertEqual(area["faults"], [{"kind": "stories", "family": None, "sources": [],
                                           "text": "Story groups could not be read; reports are listed one by one."}])

    def test_facets_count_only_present_values_and_hidden_publishers(self):
        area = news_area(inputs(
            report("fed-monetary", "Synthetic statement", at=DESK_NOW - HOUR),
            report("bls-cpi", "Synthetic release", at=DESK_NOW - 2 * HOUR),
            report("bls-empsit", "Synthetic situation", at=DESK_NOW - 3 * HOUR),
            report("prnewswire-business", "Synthetic Maker names a chief", at=DESK_NOW - 4 * HOUR),
            report("voa-news", "Synthetic festival opens in the capital", at=DESK_NOW - 5 * HOUR),
            report("wto-news", "Synthetic old notice", at=DESK_NOW - 20 * DAY, first_seen=DESK_NOW - HOUR)))
        self.assertEqual(len(area["older"]), 1)
        # Types count the feed; sources and topics count the feed and older apart (the old WTO notice is older's).
        self.assertEqual(area["facets"]["types"], {"official": 3, "news": 1, "company": 1})
        self.assertEqual(area["facets"]["topics"], [
            {"interest": "monetary-policy", "label": "Monetary policy", "count": 1, "older": 0},
            {"interest": "employment", "label": "Employment", "count": 1, "older": 0},
            {"interest": "inflation", "label": "Inflation", "count": 1, "older": 0},
            {"interest": "trade", "label": "Trade", "count": 0, "older": 1},
            {"interest": "companies", "label": "Companies", "count": 1, "older": 0},
            {"interest": "other", "label": "Other", "count": 1, "older": 0}])
        self.assertEqual(area["facets"]["publishers"], [
            {"publisher": "U.S. Bureau of Labor Statistics", "short_name": "BLS", "count": 2, "older": 0},
            {"publisher": "Board of Governors of the Federal Reserve System", "short_name": "Federal Reserve",
             "count": 1, "older": 0},
            {"publisher": "PR Newswire", "short_name": "PR Newswire", "count": 1, "older": 0},
            {"publisher": "Voice of America", "short_name": "Voice of America", "count": 1, "older": 0},
            {"publisher": "World Trade Organization", "short_name": "WTO", "count": 0, "older": 1}])

    def test_rules_that_cannot_be_read_hide_nothing_and_say_so(self):
        problem = "news rules: the file cannot be read as JSON"
        area = news_area(inputs(report("prnewswire-business", "Synthetic Maker reports results"), rules=None,
                                rules_problem=problem))
        self.assertEqual((area["rules"], area["listed_only_when_chosen"]),
                         ({"version": None, "sha256": None, "problem": problem}, []))
        self.assertFalse(area["items"][0]["default_hidden"])

    def test_never_refreshed(self):
        area = news_area(inputs(inbox_sources=family(INBOX_KEYS, state="never_refreshed"),
                                publisher_sources=family(PUBLISHER_KEYS, state="never_refreshed")))
        self.assertEqual((area["state"], area["items"], area["older"], area["faults"]),
                         ("never_refreshed", [], [], []))
        self.assertEqual({line["reason"] for line in area["sources"]}, {"Never requested on this machine."})
        area = news_area(inputs(inbox_sources=family(INBOX_KEYS, state="never_refreshed"), publisher_sources=None))
        self.assertEqual((area["state"], [f["kind"] for f in area["faults"]]), ("never_refreshed", ["not_read"]))

    def test_nothing_is_written_and_no_request_is_made(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        desk = desk_in(root, network=Feeds(trade_feeds(DESK_NOW)))
        fill_inbox(desk.inbox, inbox_feeds(fed=[("SYNTHETIC statement", rfc822(DESK_NOW - 3 * HOUR))]),
                   Clock(DESK_NOW - HOUR))
        news_feeds.refresh(desk.feeds, desk.fetcher, [p for p in desk.publishers.values() if p.synthetic],
                           lambda: DESK_NOW - HOUR)
        reads = desk_collect.Reads(SimpleNamespace(inbox=desk.inbox, news=desk), lambda: DESK_NOW)
        held = NewsInputs(reports=reads.pool()["reports"], imported=reads.inbox()["imported"],
                          inbox_sources=reads.inbox()["sources"], publisher_sources=reads.publisher_view()["sources"],
                          archives=reads.archives(), story_of=news_views.story_index(desk),
                          names=news_reports.publisher_names(desk.publishers), publishers=desk.publishers,
                          followed=set(), chained=set(), rules=RULES, rules_problem=None, regions=REGIONS,
                          regions_problem=None, check_after={"official-feeds": 2, "publisher-feeds": 2}, now=DESK_NOW)
        before = tree(root)
        refused = AssertionError("The news area must not send a request")
        with patch("httpx.Client.send", side_effect=refused), patch("socket.socket.connect", side_effect=refused):
            first, second = news_area(held), news_area(held)
        self.assertEqual(before, tree(root))
        self.assertEqual(first, second)
        self.assertIn("SYNTHETIC statement", [item["title"] for item in first["items"]])
        tariff = next(item for item in first["items"] if item["title"] == TARIFF)
        self.assertEqual((tariff["publisher"], [(also["publisher"], also["basis"]) for also in tariff["also"]]),
                         ("Synthetic Ledger", [("Synthetic Courier", "same_headline")]))
        statement = next(item for item in first["items"] if item["source"] == "fed-monetary")
        self.assertEqual((statement["details"]["version"], statement["details"]["versions"]), (1, 1))
        self.assertEqual(first["faults"], [])


# ---------------------------------------------------------------- the feed and Older events (the Events home)

HOME_NOW = datetime(2026, 11, 18, 12, 0, tzinfo=timezone.utc)  # Today is 18 Nov: the window reaches back to 4 Nov.
TWICE = "Synthetic board holds policy rate"  # Five headline words: the automatic match asks for at least four.
OUTAGE = "Synthetic refinery outage cuts regional supply"


def utc(month: int, day: int, hour: int = 12) -> datetime:
    return datetime(2026, month, day, hour, tzinfo=timezone.utc)


def home(*reports, **changes) -> dict:
    return news_area(inputs(*reports, now=HOME_NOW, **changes))


def rows(listed: list[dict]) -> list[tuple]:
    return [(item["entry_id"], [also["publisher"] for also in item["also"]]) for item in listed]


class HomePlacement(unittest.TestCase):
    """Each record is placed in the feed or under older by its own date and kind first; groups form inside each list.
    A group's leader is its Event Inbox entry, else its earliest record; a row holds at most one Inbox entry."""

    def test_the_split_comes_before_grouping(self):
        entry = report("fed-monetary", "Synthetic statement on the policy path", at=utc(10, 20, 18))
        article = report("voa-news", "Synthetic traders weigh the October statement", at=utc(11, 17))
        area = home(entry, article, story_of={entry["entry_id"]: "story-a", article["entry_id"]: "story-a"})
        self.assertEqual(rows(area["items"]), [(article["entry_id"], [])])
        self.assertEqual(rows(area["older"]), [(entry["entry_id"], [])])
        listed = [item["entry_id"] for item in area["items"] + area["older"]]
        self.assertEqual(sorted(listed), sorted([entry["entry_id"], article["entry_id"]]))

    def test_the_headline_match_does_not_join_across_the_window(self):
        inside = report("voa-news", SAME, at=utc(11, 4, 23))
        before = report("globalvoices", SAME, at=utc(11, 3, 22), first_seen=utc(11, 17, 9))  # Arrived this week.
        self.assertIsNotNone(news_stories.same_headline(before, inside, news_reports.publisher_names(
            news_registry.PUBLISHERS)))  # 25 hours apart: the match would join them in one list.
        area = home(inside, before)
        self.assertEqual(rows(area["items"]), [(inside["entry_id"], [])])
        self.assertEqual(rows(area["older"]), [(before["entry_id"], [])])

    def test_two_inbox_entries_with_one_headline_are_two_rows(self):
        first = report("fed-monetary", TWICE, at=utc(11, 12), entry_id="fed-monetary:synthetic-first")
        second = report("fed-monetary", TWICE, at=utc(11, 13), entry_id="fed-monetary:synthetic-second")
        repeat = report("voa-news", TWICE, at=utc(11, 12, 18))
        area = home(first, second, repeat)
        self.assertEqual(rows(area["items"]), [(second["entry_id"], []), (first["entry_id"], ["Voice of America"])])
        # In a newsroom story too: each Inbox entry leads a row, and the publisher report stays with the earliest.
        a = report("fed-monetary", "Synthetic statement one", at=utc(11, 12), entry_id="fed-monetary:synthetic-a")
        b = report("fed-monetary", "Synthetic statement two", at=utc(11, 13), entry_id="fed-monetary:synthetic-b")
        member = report("voa-news", "Synthetic coverage of both statements", at=utc(11, 14))
        story = {row["entry_id"]: "story-a" for row in (a, b, member)}
        area = home(a, b, member, story_of=story)
        self.assertEqual(rows(area["items"]), [(b["entry_id"], []), (a["entry_id"], ["Voice of America"])])
        self.assertEqual(area["items"][1]["also"][0]["basis"], "story")

    def test_a_headline_match_to_two_inbox_rows_joins_the_earlier(self):
        # The later Inbox row is in a newsroom story and the earlier stands alone: the unassigned repeat matches both
        # and joins the earlier by date, not the story because stories are grouped first.
        earlier = report("fed-monetary", TWICE, at=utc(11, 12), entry_id="fed-monetary:synthetic-earlier")
        later = report("fed-monetary", TWICE, at=utc(11, 13), entry_id="fed-monetary:synthetic-later")
        coverage = report("globalvoices", "Synthetic coverage of the later statement", at=utc(11, 14))
        repeat = report("voa-news", TWICE, at=utc(11, 12, 18))
        area = home(earlier, later, coverage, repeat,
                    story_of={later["entry_id"]: "story-b", coverage["entry_id"]: "story-b"})
        self.assertEqual(rows(area["items"]), [(later["entry_id"], ["Global Voices"]),
                                               (earlier["entry_id"], ["Voice of America"])])
        self.assertEqual(area["items"][1]["also"][0]["basis"], "same_headline")
        # The other way round (the earlier row in the story) the repeat still joins the earlier.
        area = home(earlier, later, coverage, repeat,
                    story_of={earlier["entry_id"]: "story-a", coverage["entry_id"]: "story-a"})
        self.assertEqual(rows(area["items"]), [(later["entry_id"], []),
                                               (earlier["entry_id"], ["Voice of America", "Global Voices"])])

    def test_a_repeat_seen_before_both_inbox_rows_still_joins_the_earlier(self):
        # The repeat is dated before the earlier row too (a report seen first is common): it still joins the earlier
        # Inbox row, not the later row's story, which exists first because stories are grouped first.
        earlier = report("fed-monetary", TWICE, at=utc(11, 12), entry_id="fed-monetary:synthetic-earlier")
        later = report("fed-monetary", TWICE, at=utc(11, 13), entry_id="fed-monetary:synthetic-later")
        coverage = report("globalvoices", "Synthetic coverage of the later statement", at=utc(11, 14))
        repeat = report("voa-news", TWICE, at=utc(11, 12, 9))
        area = home(earlier, later, coverage, repeat,
                    story_of={later["entry_id"]: "story-b", coverage["entry_id"]: "story-b"})
        self.assertEqual(rows(area["items"]), [(later["entry_id"], ["Global Voices"]),
                                               (earlier["entry_id"], ["Voice of America"])])

    def test_a_headline_chain_with_one_inbox_entry_stays_one_row(self):
        # Each report is within 72 hours of the one before, not of the first: the chain still makes one row, led by its
        # Inbox entry, as before this round (no second Inbox row, so nothing moves).
        for gap in (50, 40):
            first = report("voa-news", TWICE, at=utc(11, 10, 0))
            middle = report("globalvoices", TWICE, at=utc(11, 10, 0) + gap * HOUR)
            entry = report("fed-monetary", TWICE, at=utc(11, 10, 0) + 2 * gap * HOUR,
                           entry_id="fed-monetary:synthetic-y")
            self.assertEqual(rows(home(first, middle, entry)["items"]),
                             [(entry["entry_id"], ["Voice of America", "Global Voices"])], gap)

    def test_a_story_without_an_inbox_entry_still_comes_first_for_a_repeat(self):
        # Only the choice between Inbox rows changed: a repeat matching a story of publisher reports and an Inbox row's
        # story joins the first, as news_stories.group would (stories first, in time order).
        first = report("globalvoices", TWICE, at=utc(11, 12, 10))
        second = report("globalvoices", "Synthetic second take on the rate", at=utc(11, 12, 11))
        entry = report("fed-monetary", TWICE, at=utc(11, 12, 12), entry_id="fed-monetary:synthetic-u")
        repeat = report("voa-news", TWICE, at=utc(11, 12, 14))
        area = home(first, second, entry, repeat, story_of={first["entry_id"]: "story-t", second["entry_id"]: "story-t",
                                                            entry["entry_id"]: "story-u"})
        self.assertEqual(rows(area["items"]), [(entry["entry_id"], []),
                                               (first["entry_id"], ["Global Voices", "Voice of America"])])

    def test_a_story_membership_is_kept_over_an_earlier_headline_match(self):
        # A report the newsroom assigned to the later row's story stays there, although it repeats the earlier row's
        # headline too: only unassigned reports are matched automatically.
        earlier = report("fed-monetary", TWICE, at=utc(11, 12), entry_id="fed-monetary:synthetic-earlier")
        later = report("fed-monetary", TWICE, at=utc(11, 13), entry_id="fed-monetary:synthetic-later")
        assigned = report("voa-news", TWICE, at=utc(11, 12, 18))
        area = home(earlier, later, assigned,
                    story_of={later["entry_id"]: "story-b", assigned["entry_id"]: "story-b"})
        self.assertEqual(rows(area["items"]), [(later["entry_id"], ["Voice of America"]), (earlier["entry_id"], [])])
        self.assertEqual(area["items"][0]["also"][0]["basis"], "story")

    def test_an_inbox_entry_leads_even_when_a_report_was_seen_first(self):
        seen_first = report("voa-news", TWICE, at=utc(11, 17, 9))
        entry = report("fed-monetary", TWICE, at=utc(11, 17, 10))
        (item,) = home(seen_first, entry)["items"]
        self.assertEqual((item["entry_id"], item["at"], item["internal_path"]),
                         (entry["entry_id"], stamp(utc(11, 17, 10)), desk_news.event_path(entry["entry_id"])))
        self.assertEqual([(also["publisher"], also["at"], also["basis"]) for also in item["also"]],
                         [("Voice of America", stamp(utc(11, 17, 9)), "same_headline")])

    def test_a_later_repeat_does_not_move_the_row(self):
        first = report("voa-news", SAME, at=utc(11, 12))
        repeat = report("globalvoices", SAME, at=utc(11, 13))
        (alone,) = home(first)["items"]
        (item,) = home(first, repeat)["items"]
        self.assertEqual((item["entry_id"], item["at"]), (first["entry_id"], stamp(utc(11, 12))))
        self.assertEqual((item["entry_id"], item["at"]), (alone["entry_id"], alone["at"]))
        self.assertEqual(rows([item]), [(first["entry_id"], ["Global Voices"])])

    def test_undated_rows_follow_every_dated_row(self):
        undated = report("fed-monetary", "Synthetic undated statement", at=utc(11, 17), basis="first_seen")
        dated = report("voa-news", "Synthetic report from early in the window", at=utc(11, 5))
        date_only = report("wto-news", "Synthetic dated notice", at=utc(11, 10, 0), first_seen=utc(11, 11, 9),
                           basis="dated")
        later = report("eia-todayinenergy", "Synthetic article dated ahead", at=utc(11, 20), first_seen=utc(11, 15, 8))
        old_undated = report("bls-cpi", "Synthetic undated release", at=utc(10, 25), basis="first_seen")
        old_dated = report("bls-empsit", "Synthetic situation", at=utc(10, 1))
        area = home(undated, dated, date_only, later, old_undated, old_dated)
        self.assertEqual([(item["entry_id"], item["at_basis"], item["details"]["stated_later"], item["undated"])
                          for item in area["items"]],
                         [(later["entry_id"], "first_seen", True, False),
                          (date_only["entry_id"], "dated", False, False),
                          (dated["entry_id"], "published", False, False),
                          (undated["entry_id"], "first_seen", False, True)])
        # Older events: the same order and the same undated rule.
        self.assertEqual([(item["entry_id"], item["undated"]) for item in area["older"]],
                         [(old_dated["entry_id"], False), (old_undated["entry_id"], True)])

    def test_the_source_facet_counts_members(self):
        entry = report("fed-monetary", TWICE, at=utc(11, 17, 10))
        member = report("voa-news", TWICE, at=utc(11, 17, 9))
        again = report("voa-news", TWICE, at=utc(11, 17, 11), entry_id="voa-news:synthetic-again")
        area = home(entry, member, again)
        self.assertEqual(rows(area["items"]), [(entry["entry_id"], ["Voice of America", "Voice of America"])])
        self.assertEqual(area["facets"]["publishers"], [  # VOA once: a row counts once for each source in it.
            {"publisher": "Board of Governors of the Federal Reserve System", "short_name": "Federal Reserve",
             "count": 1, "older": 0},
            {"publisher": "Voice of America", "short_name": "Voice of America", "count": 1, "older": 0}])
        self.assertEqual(area["facets"]["types"], {"official": 1, "news": 0, "company": 0})  # The leader's type.

    def test_a_source_only_under_older_events_is_a_facet(self):  # R2
        bank = report("boc-press", "SYNTHETIC Bank of Canada holds its policy rate", at=utc(10, 20, 14),
                      first_seen=utc(11, 16, 9))
        entry = report("eia-todayinenergy", OUTAGE, at=utc(10, 25, 10))
        member = report("voa-news", OUTAGE, at=utc(10, 25, 12), first_seen=utc(11, 17, 9))
        feed = report("voa-news", "Synthetic festival opens in the capital", at=utc(11, 17))
        area = home(bank, entry, member, feed)
        self.assertEqual(rows(area["items"]), [(feed["entry_id"], [])])
        self.assertEqual(rows(area["older"]), [(entry["entry_id"], ["Voice of America"]), (bank["entry_id"], [])])
        self.assertEqual(area["facets"]["publishers"], [
            {"publisher": "Bank of Canada", "short_name": "Bank of Canada", "count": 0, "older": 1},
            {"publisher": "U.S. Energy Information Administration", "short_name": "EIA", "count": 0, "older": 1},
            {"publisher": "Voice of America", "short_name": "Voice of America", "count": 1, "older": 1}])
        self.assertEqual(area["facets"]["topics"], [
            {"interest": "monetary-policy", "label": "Monetary policy", "count": 0, "older": 1},
            {"interest": "energy", "label": "Energy", "count": 0, "older": 1},
            {"interest": "other", "label": "Other", "count": 1, "older": 0}])
        self.assertEqual(area["facets"]["types"], {"official": 0, "news": 1, "company": 0})  # The feed's only.


def flags(item: dict) -> tuple:
    return item["record"], item["analyze"], item["triage"], item["follow"], item["internal_path"]


class HomeRows(unittest.TestCase):
    """Each row's record kind, its actions from its leading record's bindings, its explicit region (never from words in
    it) and its face credit; imported BIS records under Older events, whatever their date."""

    def imported(self) -> dict:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return import_chips(Path(folder.name) / "inbox", Path(folder.name))

    def test_the_four_scoped_sources_carry_a_proposed_us_region(self):
        keys = ("bls-cpi", "bls-empsit", "fed-monetary", "census-indicators", "eia-todayinenergy", "wto-news")
        area = home(*(report(key, f"Synthetic release of {key}", at=utc(11, 17, n)) for n, key in enumerate(keys)))
        regions = {item["source"]: item["region"] for item in area["items"]}
        self.assertEqual(set(regions), set(keys))
        for key, scope, url in SCOPED:
            found = regions[key]
            self.assertEqual((found["code"], found["label"], found["basis"], found["status"], found["approved_on"],
                              found["scope"], [definition["url"] for definition in found["definitions"]]),
                             ("us", "U.S.", "series_scope", "proposed", None, scope, [url]), key)
        self.assertEqual((regions["eia-todayinenergy"], regions["wto-news"]), (None, None))
        self.assertEqual(area["scopes"], news_region.scope_lines(REGIONS))

    def test_words_in_a_headline_never_give_a_region(self):
        tech = report("techcrunch", "SYNTHETIC Israel and U.S. talks", at=utc(11, 17, 9))
        voa = report("voa-news", "Synthetic U.S. officials visit Israel", at=utc(11, 17, 10))  # A U.S. publisher.
        area = home(tech, voa)
        self.assertEqual([(item["source"], item["region"]) for item in area["items"]],
                         [("voa-news", None), ("techcrunch", None)])

    def test_actions_follow_the_bindings(self):
        official = report("fed-monetary", "Synthetic statement", at=utc(11, 17, 9))
        elsewhere = report("eia-todayinenergy", "Synthetic article", at=utc(11, 17, 10),
                           link="https://example.org/synthetic/article")  # Off its publisher's host.
        publisher = report("voa-news", "Synthetic report", at=utc(11, 17, 11))
        seen_first = report("voa-news", TWICE, at=utc(11, 16, 9))
        entry = report("fed-monetary", TWICE, at=utc(11, 16, 10))
        imported = self.imported()
        area = home(official, elsewhere, publisher, seen_first, entry, imported=[imported])
        found = {item["id"]: item for item in area["items"] + area["older"]}
        self.assertEqual(set(found), {official["entry_id"], elsewhere["entry_id"], publisher["entry_id"],
                                      entry["entry_id"], imported["id"]})
        self.assertEqual(flags(found[official["entry_id"]]),
                         ("inbox", True, True, True, desk_news.event_path(official["entry_id"])))
        self.assertEqual(flags(found[elsewhere["entry_id"]]),
                         ("inbox", False, True, True, desk_news.event_path(elsewhere["entry_id"])))
        self.assertEqual(flags(found[imported["id"]]),
                         ("imported", True, False, True, desk_news.event_path(imported["id"])))
        self.assertEqual(flags(found[publisher["entry_id"]]), ("publisher", False, False, False, None))
        # The actions belong to the leading record: the Inbox entry's, though the publisher report was seen first.
        self.assertEqual(flags(found[entry["entry_id"]]),
                         ("inbox", True, True, True, desk_news.event_path(entry["entry_id"])))
        self.assertEqual(rows([found[entry["entry_id"]]]), [(entry["entry_id"], ["Voice of America"])])
        (followed,) = home(imported=[imported], followed={imported["id"]})["older"]
        self.assertEqual((followed["follow"], followed["followed"]), (False, True))

    def test_eia_and_wto_credits_stay_on_the_face(self):
        keys = ("eia-todayinenergy", "wto-news", "voa-news", "globalvoices", "fed-monetary", "techcrunch")
        old = report("eia-todayinenergy", "Synthetic old article", at=utc(10, 20), first_seen=utc(11, 17, 8))
        area = home(*(report(key, f"Synthetic item of {key}", at=utc(11, 17, n)) for n, key in enumerate(keys)), old)
        details = {item["source"]: item["details"] for item in area["items"]}
        self.assertEqual({key: found["credit_visible"] for key, found in details.items()},
                         {"eia-todayinenergy": True, "wto-news": True, "voa-news": True, "globalvoices": True,
                          "fed-monetary": False, "techcrunch": False})
        self.assertEqual((details["eia-todayinenergy"]["credit"], details["wto-news"]["credit"]),
                         ("Source: U.S. Energy Information Administration", "WTO news"))
        self.assertEqual(details["fed-monetary"]["credit"], "Source: Board of Governors of the Federal Reserve System")
        (older,) = area["older"]  # Under Older events too.
        self.assertEqual((older["entry_id"], older["details"]["credit_visible"]), (old["entry_id"], True))

    def test_imports_are_older_once_with_their_listing_date(self):
        imported = self.imported()
        # The same headline two hours later, arrived this week: an import never joins a group.
        repeat = report("voa-news", imported["title"], at=utc(9, 30, 18), first_seen=utc(11, 17, 9))
        area = home(repeat, imported=[imported])
        self.assertEqual(area["items"], [])
        self.assertEqual(rows(area["older"]), [(repeat["entry_id"], []), (imported["id"], [])])
        item = area["older"][1]
        self.assertEqual((item["at"], item["at_basis"], item["undated"], item["first_seen_at"], item["updated_at"],
                          item["region"], item["role"], item["source"], item["publisher"], item["short_name"]),
                         ("2026-09-30T16:00:00+00:00", "listing", False, "2026-10-12T16:00:00+00:00", None, None,
                          "official", "bis-snapshot", imported["publisher"], "BIS"))
        # Its kind is the source's own, as the Inbox showed it; where it came from is in its details.
        self.assertEqual((item["kind"], item["details"]["import_label"]),
                         ("Press release", "Imported from a retained BIS snapshot, not a live feed"))
        self.assertEqual((item["details"]["raw"], item["details"]["note"], item["details"]["version"],
                          item["details"]["versions"], item["details"]["credit_visible"]),
                         ("2026-09-30T16:00:00+00:00", inbox_imports.LISTING_NOTE, 1, 1, False))
        self.assertEqual(area["older"][0]["details"]["import_label"], None)  # A publisher report's.
        # Whatever its date: a listing date inside the window still lists it under Older events.
        recent = {**imported, "feed_timestamp": {**imported["feed_timestamp"], "instant_utc": stamp(utc(11, 17))}}
        area = home(imported=[recent])
        self.assertEqual((area["items"], [item["id"] for item in area["older"]]), ([], [imported["id"]]))
        # Its region could come only from the BIS's own country tags through a checked mapping (SYNTHETIC here).
        tagged = copy.deepcopy(imported)
        tagged["imported"]["record"]["publisher"]["countries"] = ["SYNTHETIC United States"]
        mapped = {**REGIONS, "tags": [{"source": inbox_imports.SOURCE_KEY, "field": "countries",
                                       "values": {"SYNTHETIC United States": "us"}, "checked_on": "2026-11-18"}]}
        (item,) = home(imported=[tagged], regions=mapped)["older"]
        self.assertEqual((item["region"]["code"], item["region"]["basis"], item["region"]["tag"]),
                         ("us", "publisher_tag", "SYNTHETIC United States"))

    def test_imports_count_under_older_in_the_source_facet(self):  # R2
        imported = self.imported()
        feed = report("voa-news", "Synthetic festival opens in the capital", at=utc(11, 17))
        area = home(feed, imported=[imported])
        self.assertEqual(area["facets"]["publishers"], [
            {"publisher": imported["publisher"], "short_name": "BIS", "count": 0, "older": 1},
            {"publisher": "Voice of America", "short_name": "Voice of America", "count": 1, "older": 0}])
        self.assertEqual(area["facets"]["topics"], [  # The import's own headline names chips.
            {"interest": "technology", "label": "Technology", "count": 0, "older": 1},
            {"interest": "other", "label": "Other", "count": 1, "older": 0}])
        self.assertEqual(area["facets"]["types"], {"official": 0, "news": 1, "company": 0})  # The feed's only.

    def test_a_missing_regions_file_leaves_rows_without_region_and_says_so(self):
        problem = "regions: the file cannot be read as JSON"
        area = home(report("fed-monetary", "Synthetic statement", at=utc(11, 17)),
                    report("bls-cpi", "Synthetic release", at=utc(10, 20)), imported=[self.imported()], regions=None,
                    regions_problem=problem)
        listed = area["items"] + area["older"]
        self.assertEqual((len(area["items"]), len(area["older"])), (1, 2))
        self.assertEqual([item["region"] for item in listed], [None, None, None])
        self.assertEqual((area["regions_problem"], area["scopes"]), (problem, []))

    def test_without_publisher_feeds_only_inbox_records_are_listed(self):
        entry = report("fed-monetary", TWICE, at=utc(11, 17, 10))
        repeat = report("voa-news", TWICE, at=utc(11, 17, 9))
        alone = report("techcrunch", "Synthetic start-up raises a round", at=utc(11, 17, 8))
        imported = self.imported()
        area = home(entry, repeat, alone, imported=[imported], publisher_sources=None)
        listed = area["items"] + area["older"]
        self.assertEqual(rows(listed), [(entry["entry_id"], []), (imported["id"], [])])
        self.assertEqual([item["record"] for item in listed], ["inbox", "imported"])

    def test_imports_alone_make_the_area_ready(self):
        # A BIS import held before any feed was refreshed: listed, so the area is not "never refreshed".
        area = home(imported=[self.imported()], inbox_sources=family(INBOX_KEYS, state="never_refreshed"),
                    publisher_sources=family(PUBLISHER_KEYS, state="never_refreshed"))
        self.assertEqual((area["state"], len(area["older"])), ("ready", 1))
        self.assertEqual([fault["text"] for fault in area["faults"]],
                         ["The 5 inbox feeds have not been refreshed on this machine yet.",
                          "The 16 publisher feeds have not been refreshed on this machine yet."])


if __name__ == "__main__":
    unittest.main()
