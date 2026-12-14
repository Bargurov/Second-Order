"""The Desk view (desk_view) on SYNTHETIC folders: new events, follow-ups and data status read from the existing
readers, with nothing requested and nothing written. The world is the event-chain tests' synthetic copper world, the
fuels tests' synthetic snapshot and an Event Inbox filled from SYNTHETIC feeds into a temporary folder. Every text of
the owner's here is a marked test value, never a view of the owner's."""
import contextlib
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
import hashlib
import io
import json
import logging
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import event_chain_fakes as chain_fakes  # noqa: E402
import fuels_fakes  # noqa: E402
import manual_event_fakes  # noqa: E402
import test_follow_ups as ledger  # noqa: E402
from market_fakes import Clock, fill_inbox, inbox_feeds, item_id, keep_package, release_data, release_zip  # noqa: E402
from second_order import (copper_research_view, desk_collect, desk_freshness, desk_news, desk_view, event_chain_evidence,  # noqa: E402
                          event_inbox, event_links, follow_ups, fuels_view, inbox_archive, lifecycle, manual_event_view,
                          market_retrieval, news_feeds,
                          news_region, news_views, newsroom_store, publication_comparison, research_notes)
from test_desk_news import import_chips  # noqa: E402
from test_event_chain_view import fcx_file, flip_byte  # noqa: E402
from test_event_inbox import CONTACT, EIA, FED, Network, eia_item, eia_rss  # noqa: E402

NOW = datetime(2026, 11, 11, 15, 0, tzinfo=timezone.utc)
TODAY = "2026-11-11"
ACCOUNT = {"user_id": "u1", "username": "owner"}
COMPARISON = chain_fakes.WORLD_COMPARISON
COMPARISON_TITLE = "Synthetic: the annual report against the quarterly report"
COPPER_ABOUT = {"kind": "comparison", "id": COMPARISON}
COPPER_NOTE = "TEST VALUE, not the owner's view: the two lines may not be one measure."
COPPER_LATER = "TEST VALUE, not the owner's view: a later note on the same comparison."
COPPER_QUESTION = "TEST VALUE, not the owner's view: does the next quarter agree?"
DENIAL = "does not confirm that the retained copy is the publisher's latest"
SECRET = "operator-secret@example.invalid"
PILOT_NOTE = "SYNTHETIC: a test pilot's statement, not a scheduled one"
PILOT = {  # Its next statement and note differ from the committed pilot's, so a reply shows which pilot was read.
    "pilot_version": "fomc-pilot-0.1", "status": "approved", "protocol": "docs/pilot/fomc-pilot-protocol.md",
    "start_utc": "2026-11-01T00:00:00+00:00",
    "family": "SYNTHETIC: the scheduled statements of a test pilot",
    "primary": {"observable_id": "yield:ust2y_cmt_h15", "horizon": 5},
    "secondary": {"observable_id": "yield:ust10y_cmt_h15", "horizon": 5},
    "statements": [{"date": day, "story_id": f"fomc-{day}", "not_held": None, "missed_reason": None, "note": note}
                   for day, note in (("2026-11-04", None), ("2026-12-16", PILOT_NOTE), ("2027-01-27", None))]}
# A fixed copy of content/desk/freshness.json as approved: the owner's later tuning of the committed rules breaks no
# test or fixture.
RULES = {"freshness_version": "desk-freshness-0.1", "families": [
    {"id": "official-feeds", "title": "Official event feeds", "check_after_days": 2, "data_within_days": None,
     "expected": None, "note": None, "members": {}},
    {"id": "publisher-feeds", "title": "Publisher feeds", "check_after_days": 2, "data_within_days": None,
     "expected": None, "note": None, "members": {}},
    {"id": "treasury-yields", "title": "Treasury yields (H.15)", "check_after_days": 7, "data_within_days": 5,
     "expected": None, "note": None, "members": {}},
    {"id": "fuel-prices", "title": "Fuel prices (EIA)", "check_after_days": 7, "data_within_days": 10,
     "expected": None, "note": None, "members": {}},
    {"id": "sector-data", "title": "Sector data (USGS, IEA, World Bank)", "check_after_days": None,
     "data_within_days": None, "expected": {"kind": "months_after_edition", "months": 12}, "note": None,
     "members": {"worldbank-commodity-markets-outlook": {"expected": {"kind": "months_after_edition", "months": 6}}}},
    {"id": "company-reports", "title": "Company reports", "check_after_days": None, "data_within_days": None,
     "expected": {"kind": "months_after_edition", "months": 12},
     "note": "Only annual reports are retained for the other companies",
     "members": {"fcx-periodic": {"expected": {"kind": "days_after_next_quarter_end", "days": 45}},
                 "fcx-releases": {"expected": None}}},
    {"id": "analyses", "title": "Analyses", "check_after_days": None, "data_within_days": None, "expected": None,
     "note": None, "members": {}}]}


def write_pilot(path: Path, **changes) -> Path:
    path.write_bytes((json.dumps(PILOT | changes, indent=2) + "\n").encode("utf-8"))
    return path


def write_rules(path: Path) -> Path:
    path.write_bytes((json.dumps(RULES, indent=1) + "\n").encode("utf-8"))
    return path


def all_items(news: dict) -> list[dict]:
    """Every item of the news area, Latest first, then the older arrivals."""
    return news["items"] + news["older"]


def day_stamp(day: date) -> str:
    """An EIA-style feed timestamp of one day, 09:00 Eastern."""
    return f"{event_inbox.WEEKDAYS[day.weekday()]}, {day:%d %b %Y}  09:00:00 EST"


def eia_feeds(entries) -> dict:
    """SYNTHETIC feeds: the EIA feed lists (number, title, feed day) entries; the other four list none."""
    answers = inbox_feeds()
    answers[EIA] = [(200, eia_rss([eia_item(n, title, pub=day_stamp(day)) for n, title, day in entries]))]
    return answers


def snapshot(root: Path) -> dict:
    """Every path below root (folders too) with its content digest: a new file, folder or change shows."""
    return {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file()
            else "folder" for path in sorted(root.rglob("*"))}


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def treasury_store(root: Path) -> lifecycle.Folders:
    """A research store holding one SYNTHETIC H.15 snapshot, received 2026-11-09, imported as the app imports one."""
    folders = lifecycle.Folders(store=root / "store" / "research.db", market=root / "market", intake=root / "intake",
                                attempts=root / "attempts", drafts=root / "drafts", published=root / "tracker-drafts",
                                reviews=root / "reviews")
    requested = datetime(2026, 11, 9, 12, tzinfo=timezone.utc)
    package_id = keep_package(folders.market, release_zip(release_data(date(2025, 1, 2), date(2026, 11, 6))), requested)
    market_retrieval.validate_packages(folders.market, lambda: requested + timedelta(minutes=1))
    lifecycle.import_baseline(json.dumps({"package_id": package_id, "start": "2025-01-02"}).encode("utf-8"), folders,
                              lambda: requested + timedelta(minutes=2))
    return folders


class Desk(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.copper = chain_fakes.write_world(self.root / "world")
        pinned = event_chain_evidence.pin(chain_fakes.world_chain(None), self.copper)
        chain_fakes.write_chain(self.copper.theses, chain_fakes.WORLD_CHAIN, [chain_fakes.world_chain(pinned)],
                                ["2026-11-09"])
        comparison = chain_fakes.world_comparison(None)
        chain_fakes.write_comparison(self.copper.theses, COMPARISON,
                                     [dict(comparison, evidence=publication_comparison.pin(comparison, self.copper))],
                                     ["2026-11-10"])
        fuels = fuels_fakes.write_world(self.root / "fuels")
        self.fuels_content, self.fuels_snapshots = fuels["content"], fuels["snapshots"]
        self.inbox, self.follow, self.notes = self.root / "event-inbox", self.root / "follow-ups", self.root / "notes"
        self.clock = Clock(NOW)
        self.folders = desk_view.DeskFolders(
            inbox=self.inbox, follow_ups=self.follow, copper_notes=self.notes, copper=self.copper, lifecycle=None,
            fuels_content=self.fuels_content, fuels_snapshots=self.fuels_snapshots,
            pilot=write_pilot(self.root / "fomc-pilot.json"), rules=write_rules(self.root / "freshness.json"),
            news=None)

    # ------------------------------------------------------------------ helpers

    def view(self, moment: datetime = NOW, contact=(None, None), **changes) -> dict:
        return desk_view.view(replace(self.folders, **changes), lambda: moment, lambda: contact)

    @staticmethod
    def family(reply: dict, ident: str) -> dict:
        return next(item for item in reply["status"]["families"] if item["id"] == ident)

    def fill(self) -> tuple[str, str]:
        """The inbox filled at NOW from the follow-ups tests' two EIA entries; their ids."""
        view = fill_inbox(self.inbox, ledger.feeds(), self.clock)
        return item_id(view, ledger.TITLE), item_id(view, ledger.OTHER_TITLE)

    def refresh(self, feeds: dict, moment: datetime, contact: str | None = CONTACT) -> None:
        event_inbox.refresh(self.inbox, Network(feeds).fetcher(contact), Clock(moment))

    def latest(self) -> str | None:
        past = follow_ups.history(self.follow)
        return past[-1]["note_id"] if past else None

    def note(self, ident: str, **changes) -> dict:
        view = event_inbox.inbox_view(self.inbox)
        item = next(entry for entry in view["items"] + view["retained"] if entry["id"] == ident)
        fields = {"parent_note_id": self.latest(), "origin": {"item_id": ident, "content_sha256": item["content_sha256"]},
                  "follows": None, "text": ledger.NOTE, "question": None, "expectation": None, "check_by": None,
                  **changes}
        payload = follow_ups.parse_note(json.dumps(fields).encode("utf-8"))
        return follow_ups.save_event_note(self.follow, self.inbox, ident, payload, ACCOUNT, self.clock)

    def close(self, closes: str, about: dict, copper: list[dict] = (), text: str = ledger.CLOSING) -> dict:
        quotes = (follow_ups.entry_quotes(self.inbox, about["id"]) if about["kind"] == "event"
                  else copper_research_view.subject(self.copper, about["kind"], about["id"])["quotes"])
        payload = follow_ups.parse_closing(json.dumps({"parent_note_id": self.latest(), "about": about,
                                                       "closes": closes, "text": text}).encode("utf-8"))
        return follow_ups.save_closing(self.follow, list(copper), payload, ACCOUNT, self.clock, quotes)

    def copper_notes(self) -> list[dict]:
        """Two research-note-0.1 records about the world's comparison, the later following the first and asking a
        question, as the copper ledger holds them (saved with research_notes.save into a temporary folder)."""
        subject = copper_research_view.subject(self.copper, "comparison", COMPARISON)

        def request(parent, **changes) -> bytes:
            fields = {"parent_note_id": parent, "about": dict(COPPER_ABOUT), "subject_sha256": subject["sha256"],
                      "follows": None, "text": COPPER_NOTE, "expectation": None, "question": None, **changes}
            return json.dumps(fields).encode("utf-8")

        first = research_notes.save(self.notes, subject, research_notes.parse(request(None)), ACCOUNT, self.clock)
        research_notes.save(self.notes, subject, research_notes.parse(request(
            first["note_id"], follows=first["note_id"], text=COPPER_LATER, question=COPPER_QUESTION)), ACCOUNT,
            self.clock)
        return research_notes.history(self.notes)


class Reads(Desk):
    def test_the_desk_serves_news_in_place_of_events(self):
        view = self.view()
        self.assertEqual(view["view_version"], "desk-view-0.9")
        self.assertNotIn("events", view)
        self.assertIn("news", view)
        self.assertIsNone(view["news"]["events_problem"])  # No manual event is read without its folders.

    def test_a_manual_event_takes_its_reports_rows_and_a_refused_one_returns_them(self):  # Review Focus 2
        """The manual event fakes' world read on 19 Nov: its v2 (an update of 18 Nov) is one row of the feed, and its
        three reports, of 4, 5 and 2 Nov, on both sides of the window, are rows nowhere else. Its file refused, they
        return to their rows and one line says why."""
        events = manual_event_fakes.write_event_world(self.root / "manual")
        moment = datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc)
        members = {line["entry_id"] for line in manual_event_view.summaries(events)["events"][0]["members"]}
        alone = self.view(moment, inbox=events.inbox)["news"]
        # Without the event, its reports are rows of the feed (5 Nov) and of Older events (4 and 2 Nov).
        second = item_id(event_inbox.inbox_view(events.inbox), manual_event_fakes.SECOND_TITLE)
        self.assertEqual(({item["id"] for item in alone["items"]} & members,
                          {item["id"] for item in alone["older"]} & members), ({second}, members - {second}))
        news = self.view(moment, inbox=events.inbox, events=events)["news"]
        event_id = f"event:{manual_event_fakes.EVENT_ID}"
        self.assertEqual([item["id"] for item in all_items(news)].count(event_id), 1)
        self.assertEqual({item["id"] for item in all_items(news)} & members, set())
        self.assertIn(event_id, [item["id"] for item in news["items"]])
        (event,) = [item for item in news["items"] if item["id"] == event_id]
        self.assertEqual((event["version"], event["versions"], event["update"]["reason"], event["at"]),
                         (2, 2, "new_observation", "2026-11-18T05:56:00+00:00"))
        inside = {item["id"]: item for item in event["members"] + event["background"]}
        self.assertEqual(set(inside), members)
        self.assertEqual({entry: inside[entry] for entry in members},
                         {item["id"]: item for item in all_items(alone) if item["id"] in members})
        self.assertIsNone(news["events_problem"])
        (events.events / manual_event_fakes.EVENT_ID / "v2.json").write_bytes(b"not json")
        refused = self.view(moment, inbox=events.inbox, events=events)["news"]
        self.assertEqual([item["id"] for item in all_items(refused)], [item["id"] for item in all_items(alone)])
        self.assertEqual(refused["events_problem"],
                         f"The manual event {manual_event_fakes.EVENT_ID} could not be read: "
                         f"{manual_event_fakes.EVENT_ID}/v2.json: not strict UTF-8 JSON. Its reports are listed on "
                         "their own rows.")
        self.assertNotIn(str(self.root), json.dumps(refused))

    def test_followed_and_chain_marks_reach_news_items(self):
        ident, other = self.fill()
        self.note(ident)
        general = {"entry": other, "id": "chain-x", "title": "T", "path": "/p", "desk_lines": []}
        with patch.object(desk_collect.Reads, "general_chains", return_value=[general]):
            items = {item["id"]: item for item in all_items(self.view()["news"])}
        self.assertEqual((items[ident]["followed"], items[ident]["chain"]), (True, False))
        self.assertEqual((items[other]["followed"], items[other]["chain"]), (False, True))

    def test_a_failing_pool_withholds_news_and_the_other_areas_render(self):
        self.fill()
        with patch.object(desk_news, "news_area", side_effect=OSError(str(self.root))):
            view = self.view()
        self.assertEqual((view["news"]["state"], view["news"]["items"], view["news"]["older"], view["news"]["faults"]),
                         ("unreadable", [], [], []))
        self.assertEqual(view["news"]["problem"], "The news could not be read on this machine (OSError).")
        self.assertEqual(view["news"]["facets"]["publishers"], [])
        self.assertEqual(set(view["news"]["facets"]["types"].values()), {0})
        self.assertIn("follow_ups", view)
        self.assertEqual(self.family(view, "official-feeds")["state"], "current")
        self.assertNotIn(str(self.root), json.dumps(view))

    def test_reading_the_desk_three_times_changes_no_file(self):
        ident, _ = self.fill()
        self.note(ident, question=ledger.QUESTION)
        self.copper_notes()
        news = news_views.Desk(newsroom_store.open_at(self.root / "newsroom"), self.inbox, self.root / "news-feeds",
                               self.root / "deeper")
        before = snapshot(self.root)
        for _ in range(3):
            self.view(news=news)
        self.assertEqual(before, snapshot(self.root))

    def test_the_view_requests_nothing_and_writes_nothing(self):
        ident, _ = self.fill()
        self.note(ident, question=ledger.QUESTION)
        self.copper_notes()
        store = treasury_store(self.root / "lifecycle")
        refused = AssertionError("A read of the Desk must not send a request")
        before = snapshot(self.root)
        with patch("httpx.HTTPTransport.handle_request", side_effect=refused), \
                patch("httpx.AsyncHTTPTransport.handle_async_request", side_effect=refused), \
                patch("socket.socket.connect", side_effect=refused):
            first = self.view(lifecycle=store)
            second = self.view(lifecycle=store)
        self.assertEqual(first, second)
        self.assertEqual(before, snapshot(self.root))
        self.assertEqual((first["view_version"], first["provider_called"], first["today"]),
                         ("desk-view-0.9", False, TODAY))
        self.assertEqual(list(first), ["view_version", "provider_called", "today", "contact", "news", "follow_ups",
                                       "status"])
        self.assertEqual([item["id"] for item in first["status"]["families"]], list(desk_freshness.FAMILY_IDS))
        self.assertEqual(first["status"]["rules"], {"version": "desk-freshness-0.1",
                                                    "sha256": desk_freshness.rules_digest(RULES)})
        treasury = self.family(first, "treasury-yields")
        self.assertEqual([member["id"] for member in treasury["members"]], ["RIFLGFCY02_N.B", "RIFLGFCY10_N.B"])
        self.assertEqual({member["requested_at"][:10] for member in treasury["members"]}, {"2026-11-09"})
        self.assertEqual(treasury["action"], {"kind": "link", "label": "Hypotheses: journal and freeze",
                                              "target": "/hypotheses"})
        (chain,) = first["follow_ups"]["chains"]["items"]
        self.assertEqual(chain, {"id": chain_fakes.WORLD_CHAIN, "title": chain_fakes.world_chain(None)["title"],
                                 "waiting": "Awaiting your review", "path": "/theses/copper/events"})

    def test_a_desk_with_a_manual_event_requests_nothing_and_writes_nothing(self):  # Global Constraint 1
        """The manual event fakes' world read on 19 Nov, its event listed: two reads with every request refused give
        the same reply, and no file below the root is new or changed."""
        events = manual_event_fakes.write_event_world(self.root / "manual")
        moment = datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc)
        refused = AssertionError("A read of the Desk must not send a request")
        before = snapshot(self.root)
        with patch("httpx.HTTPTransport.handle_request", side_effect=refused), \
                patch("httpx.AsyncHTTPTransport.handle_async_request", side_effect=refused), \
                patch("socket.socket.connect", side_effect=refused):
            first = self.view(moment, inbox=events.inbox, events=events)
            second = self.view(moment, inbox=events.inbox, events=events)
        self.assertEqual(first, second)
        self.assertEqual(before, snapshot(self.root))
        self.assertEqual((first["provider_called"], first["news"]["events_problem"]), (False, None))
        self.assertIn(f"event:{manual_event_fakes.EVENT_ID}", [item["id"] for item in first["news"]["items"]])

    def test_a_never_refreshed_inbox_has_its_own_state(self):
        reply = self.view()
        events = reply["news"]
        self.assertEqual((events["state"], events["problem"], events["window_days"], events["items"], events["older"]),
                         ("never_refreshed", None, 14, [], []))
        self.assertEqual([(line["key"], line["label"], line["state"], line["requested_at"], line["new"],
                           line["changed"], line["reason"]) for line in events["sources"]],
                         [(source.key, source.label, "never_refreshed", None, None, None,
                           "Never requested on this machine.") for source in event_inbox.SOURCES.values()])
        feeds = self.family(reply, "official-feeds")
        self.assertEqual((feeds["state"], feeds["coverage"]["members"], feeds["coverage"]["held"], feeds["held_state"]),
                         ("nothing_retrieved", 5, 0, None))
        self.assertEqual({member["state"] for member in feeds["members"]}, {"never_requested"})
        self.assertEqual(feeds["action"], {"kind": "button", "label": "Refresh events", "target": "refresh_events"})

    def test_items_of_the_last_fourteen_days_are_listed_newest_first_by_their_own_time(self):
        days = {n: date(2026, 11, n) for n in (1, 2, 3, 4)}
        nine, seven, two = NOW - timedelta(days=9), NOW - timedelta(days=7), NOW - timedelta(days=2)
        self.refresh(eia_feeds([(1, "Synthetic entry one", days[2]), (2, "Synthetic entry two", days[1])]), nine)
        self.refresh(eia_feeds([(1, "Synthetic entry one", days[2]), (2, "Synthetic entry two", days[1]),
                                (3, "Synthetic entry three", days[4])]), seven)
        self.refresh(eia_feeds([(1, "Synthetic entry one, revised", days[2]), (2, "Synthetic entry two", days[1]),
                                (3, "Synthetic entry three", days[4]), (4, "Synthetic entry four", days[3])]), two)
        news = self.view()["news"]
        self.assertEqual([item["title"] for item in news["items"]],
                         ["Synthetic entry three", "Synthetic entry four", "Synthetic entry one, revised",
                          "Synthetic entry two"])
        self.assertEqual((news["state"], news["older"], news["publishers_read"]), ("ready", [], False))
        three, four, one, _ = news["items"]
        self.assertEqual((one["first_seen_at"], one["updated_at"]), (event_inbox.stamp(nine), event_inbox.stamp(two)))
        self.assertEqual((one["details"]["version"], one["details"]["versions"], one["followed"]), (2, 2, False))
        self.assertEqual((three["first_seen_at"], three["details"]["version"]), (event_inbox.stamp(seven), 1))
        self.assertEqual((four["source"], four["publisher"], four["kind"]),
                         ("eia-todayinenergy", "U.S. Energy Information Administration", "Analysis article"))
        self.assertEqual(four["details"]["raw"], day_stamp(days[3]))
        line = next(item for item in news["sources"] if item["key"] == "eia-todayinenergy")
        self.assertEqual((line["state"], line["requested_at"], line["new"], line["changed"], line["reason"]),
                         ("ok", event_inbox.stamp(two), 1, 1, None))

    def test_entries_stated_before_the_window_but_first_seen_now_are_listed_apart_as_older(self):
        # Feed days in US winter time, when an "EST" timestamp is consistent with its date.
        entries = [(n, f"Synthetic entry {n}", date(2025, 11, 2) + timedelta(days=n)) for n in range(1, 26)]
        self.refresh(eia_feeds(entries), NOW)
        news = self.view()["news"]
        self.assertEqual(news["items"], [])
        self.assertEqual([item["title"] for item in news["older"]], [f"Synthetic entry {n}" for n in range(25, 0, -1)])

    def test_the_view_is_desk_view_0_8_with_imports_and_scopes(self):
        answers = ledger.feeds()  # Two EIA entries of 7 Oct (Older events) and a Fed statement of 10 Nov.
        answers[FED] = inbox_feeds(fed=[("SYNTHETIC statement", "Tue, 10 Nov 2026 19:00:00 GMT")])[FED]
        self.refresh(answers, NOW)
        imported = import_chips(self.inbox, self.root)
        view = self.view()
        news = view["news"]
        self.assertEqual(view["view_version"], "desk-view-0.9")
        committed = news_region.read_regions()  # The committed file is the one read; with no CBS folder, not its scope.
        without_cbs = [line for line in news_region.scope_lines(committed) if line["source"] != "cbs-cpi"]
        self.assertEqual((news["scopes"], news["regions_problem"]), (without_cbs, None))
        (statement,) = news["items"]
        self.assertEqual((statement["source"], statement["record"], statement["analyze"], statement["triage"]),
                         ("fed-monetary", "inbox", True, True))
        self.assertEqual(statement["region"], news_region.region_of("fed-monetary", None, committed))
        self.assertEqual(statement["region"]["code"], "us")
        self.assertEqual([(item["source"], item["record"]) for item in news["older"]],
                         [("eia-todayinenergy", "inbox"), ("eia-todayinenergy", "inbox"),
                          ("bis-snapshot", "imported")])
        item = news["older"][2]
        self.assertEqual((item["id"], item["analyze"], item["triage"], item["at_basis"], item["region"]),
                         (imported["id"], True, False, "listing", None))
        self.assertEqual(item["internal_path"], desk_news.event_path(imported["id"]))
        publisher = next(row for row in news["facets"]["publishers"] if row["publisher"] == imported["publisher"])
        self.assertEqual((publisher["count"], publisher["older"]), (0, 1))
        # A regions file that cannot be read: its problem is served, no row has a region, and the rows are unchanged.
        broken = self.root / "regions.json"
        broken.write_bytes(b"not json")
        with patch.object(news_region, "REGIONS_PATH", broken):
            refused = self.view()["news"]
        self.assertEqual((refused["regions_problem"], refused["scopes"]),
                         ("regions: the file cannot be read as JSON", []))
        self.assertEqual([item["region"] for item in all_items(refused)], [None] * 4)
        self.assertEqual([item["id"] for item in all_items(refused)], [item["id"] for item in all_items(news)])
        # Review Focus 1: a file that is JSON but holds a list where text belongs, a missing file or another version is
        # refused the same way; the area stays ready, with every row and no region.
        data = json.loads(news_region.REGIONS_PATH.read_text(encoding="utf-8"))
        tag = {"source": ["bis-snapshot"], "field": "countries", "values": {"SYNTHETIC-Land": "il"},
               "checked_on": "2026-11-18"}
        for changed, problem in (
                ({**data, "scopes": [{**data["scopes"][0], "region": ["us"]}]}, "regions: scopes[0]: region"),
                ({**data, "scopes": [{**data["scopes"][0], "source": ["fed-monetary"]}]}, "regions: scopes[0]: source"),
                ({**data, "tags": [tag]}, "regions: tags[0]: source"),
                ({**data, "tags": [{**tag, "source": "bis-snapshot", "values": {"x": ["us"]}}]}, "regions: tags[0]: a tag"),
                ({**data, "regions_version": "desk-regions-9"}, "regions: regions_version"),
                (None, "regions: the file cannot be read")):
            broken.unlink(missing_ok=True)
            if changed is not None:
                broken.write_text(json.dumps(changed), encoding="utf-8")
            with patch.object(news_region, "REGIONS_PATH", broken):
                refused = self.view()["news"]
            self.assertEqual(refused["state"], "ready", problem)
            self.assertTrue(refused["regions_problem"].startswith(problem), (problem, refused["regions_problem"]))
            self.assertEqual(refused["scopes"], [])
            self.assertEqual([item["region"] for item in all_items(refused)], [None] * 4)
            self.assertEqual([item["id"] for item in all_items(refused)], [item["id"] for item in all_items(news)])


class FollowUps(Desk):
    def test_a_followed_entry_is_marked_and_its_thread_is_listed(self):
        ident, other = self.fill()
        saved = self.note(ident, question=ledger.QUESTION, check_by="2026-11-20")
        reply = self.view()
        items = {item["id"]: item for item in all_items(reply["news"])}
        self.assertEqual((items[ident]["followed"], items[other]["followed"]), (True, False))
        area = reply["follow_ups"]
        self.assertEqual(area["ledger"], {"state": "valid", "problem": None, "latest": saved["note_id"]})
        (thread,) = area["threads"]["items"]
        self.assertEqual((area["threads"]["state"], area["threads"]["problem"]), ("ready", None))
        self.assertEqual((thread["about"], thread["state"], thread["question"], thread["check_by"], thread["due"],
                          thread["latest_note_id"]),
                         ({"kind": "event", "id": ident}, "open", ledger.QUESTION, "2026-11-20", "later",
                          saved["note_id"]))
        self.assertEqual((thread["title"], thread["path"], thread["marks"]),
                         (ledger.TITLE, "/events/inbox/" + quote(ident, safe=""), []))
        self.assertIn("%3A", thread["path"])
        self.assertEqual(area["closed"], {"state": "ready", "problem": None, "items": []})

    def test_a_changed_entry_marks_the_thread(self):
        ident, _ = self.fill()
        self.note(ident)
        revised = "Synthetic refinery margins article, revised"
        fill_inbox(self.inbox, ledger.feeds(revised), Clock(NOW + timedelta(hours=1)))
        reply = self.view(NOW + timedelta(hours=2))
        (thread,) = reply["follow_ups"]["threads"]["items"]
        self.assertEqual((thread["title"], thread["marks"]), (revised, ["entry changed since your note"]))
        item = next(item for item in all_items(reply["news"]) if item["id"] == ident)
        self.assertEqual((item["details"]["version"], item["details"]["versions"], item["followed"]), (2, 2, True))

    def test_a_closed_thread_is_not_listed_and_its_entry_offers_follow_again(self):
        # "Following" holds while an open follow-up exists (spec 4.2 item 6); after the closing Follow is offered again.
        ident, _ = self.fill()
        saved = self.note(ident)
        before = next(item for item in all_items(self.view()["news"]) if item["id"] == ident)
        self.assertEqual((before["followed"], before["follow"]), (True, False))
        closing = self.close(saved["note_id"], {"kind": "event", "id": ident})
        reply = self.view()
        self.assertEqual(reply["follow_ups"]["threads"]["items"], [])
        item = next(item for item in all_items(reply["news"]) if item["id"] == ident)
        self.assertEqual((item["followed"], item["follow"], item["internal_path"] is not None), (False, True, True))
        (listed,) = reply["follow_ups"]["closed"]["items"]
        self.assertEqual((listed["note_id"], listed["reopened"]), (closing["note_id"], False))

    def test_closed_follow_ups_list_every_closing_with_words_time_title_and_path(self):
        copper = self.copper_notes()
        ident, _ = self.fill()
        first = self.note(ident)
        self.clock.advance(minutes=5)
        self.close(first["note_id"], {"kind": "event", "id": ident})
        self.clock.advance(minutes=5)
        words = "TEST VALUE, not the owner's view: the comparison is settled."
        self.close(copper[-1]["note_id"], COPPER_ABOUT, copper, words)
        area = self.view()["follow_ups"]
        self.assertEqual(area["threads"]["items"], [])
        later, earlier = area["closed"]["items"]
        self.assertEqual((later["about"], later["text"], later["saved_at"], later["title"], later["path"],
                          later["reopened"]),
                         (COPPER_ABOUT, words, "2026-11-11T15:10:00+00:00", COMPARISON_TITLE,
                          f"/copper/comparisons/{COMPARISON}", False))
        self.assertEqual((earlier["about"], earlier["text"], earlier["saved_at"], earlier["title"], earlier["path"]),
                         ({"kind": "event", "id": ident}, ledger.CLOSING, "2026-11-11T15:05:00+00:00", ledger.TITLE,
                          "/events/inbox/" + quote(ident, safe="")))

    def test_the_two_copper_notes_are_one_open_undated_thread(self):
        copper = self.copper_notes()
        (thread,) = self.view()["follow_ups"]["threads"]["items"]
        self.assertEqual((thread["about"], thread["ledger"], thread["state"], thread["due"], thread["check_by"],
                          thread["notes"], thread["question"], thread["latest_note_id"]),
                         (COPPER_ABOUT, "copper", "open", "undated", None, 2, COPPER_QUESTION, copper[-1]["note_id"]))
        self.assertEqual((thread["title"], thread["path"], thread["marks"]),
                         (COMPARISON_TITLE, f"/copper/comparisons/{COMPARISON}", []))

    def test_an_invalid_follow_ups_ledger_is_reported_and_the_other_areas_render(self):
        ident, _ = self.fill()
        self.note(ident)
        (self.follow / "copied research note.json").write_bytes(b"{}")  # A stray file in the ledger's folder.
        before = snapshot(self.follow)
        reply = self.view()
        area = reply["follow_ups"]
        self.assertEqual((area["ledger"]["state"], area["ledger"]["latest"]), ("invalid", None))
        self.assertIn("inconsistent", area["ledger"]["problem"])
        self.assertNotIn("copied", json.dumps(reply))
        for group in ("threads", "closed"):
            self.assertEqual((area[group]["state"], area[group]["items"], area[group]["problem"]),
                             ("unreadable", [], desk_view.NOT_LISTED))
        self.assertEqual(area["chains"]["state"], "ready")
        self.assertEqual(area["hypotheses"]["state"], "ready")
        self.assertEqual((reply["news"]["state"], len(all_items(reply["news"]))), ("ready", 2))
        self.assertNotIn("cannot_read", [family["state"] for family in reply["status"]["families"]])
        self.assertEqual(before, snapshot(self.follow))

    def test_an_unreadable_copper_ledger_still_lists_event_threads(self):
        copper = self.copper_notes()
        self.close(copper[-1]["note_id"], COPPER_ABOUT, copper)
        ident, _ = self.fill()
        self.note(ident)
        (self.notes / "000003.json").write_bytes(b"not json")  # The copper ledger is inconsistent from now on.
        area = self.view()["follow_ups"]
        threads = area["threads"]
        self.assertEqual((threads["state"], threads["problem"]), ("ready", desk_view.COPPER_NOT_READ))
        self.assertEqual([item["about"] for item in threads["items"]], [{"kind": "event", "id": ident}])
        self.assertEqual((area["closed"]["state"], area["closed"]["problem"]), ("ready", desk_view.COPPER_REOPENED))
        (closing,) = area["closed"]["items"]  # Whether it was reopened is in the notes that cannot be read.
        self.assertEqual((closing["about"], closing["reopened"]), (COPPER_ABOUT, None))

    def test_a_later_acquisition_of_a_pinned_document_is_newer_data_and_marks_the_copper_note(self):
        self.copper_notes()
        chain_fakes.replace_fcx_acquisition(self.copper, "10q-2026q3")  # A later retained copy; the pinned one stays.
        reply = self.view()
        (thread,) = reply["follow_ups"]["threads"]["items"]
        self.assertEqual(thread["marks"], ["saved on an earlier basis"])
        (chain,) = reply["follow_ups"]["chains"]["items"]
        self.assertEqual(chain["waiting"], "Awaiting your review; A later acquisition of a document it rests on is "
                                           "held; the pinned copy still verifies")
        members = {member["id"]: member for member in self.family(reply, "analyses")["members"]}
        for ident in (f"chain:{chain_fakes.WORLD_CHAIN}", f"comparison:{COMPARISON}"):
            self.assertEqual((members[ident]["state"], members[ident]["file"]), ("newer_held", "verified"))
            self.assertEqual(members[ident]["newer_held"], "The source entry of fcx:10q-2026q3 now records another "
                                                           "acquisition than the pinned one")
        company = {member["id"]: member for member in self.family(reply, "company-reports")["members"]}
        self.assertEqual((company["fcx-periodic"]["state"], company["fcx-periodic"]["requested_at"]),
                         ("current", chain_fakes.REPLACED_AT))

    def test_a_pinned_document_that_no_longer_matches_its_record_cannot_be_verified(self):
        self.copper_notes()
        flip_byte(fcx_file(self.copper, "10q-2026q3"))  # The retained 10-Q no longer matches its acquisition record.
        reply = self.view()
        members = {member["id"]: member for member in self.family(reply, "analyses")["members"]}
        for ident in (f"chain:{chain_fakes.WORLD_CHAIN}", f"comparison:{COMPARISON}"):
            member = members[ident]
            self.assertEqual((member["state"], member["file"], member["newer_held"]),
                             ("cannot_verify", "changed", None))
            self.assertTrue(member["sentence"].startswith("Cannot be verified"))
            self.assertIn("The document fcx:10q-2026q3 differs from its acquisition record", member["note"])
        self.assertEqual(members["thesis:copper"]["newer_held"], "1 FCX document is dated after version 1 was "
                                                                 "published on 2026-11-02 (the news release dated "
                                                                 "2026-11-04)")
        company = {member["id"]: member for member in self.family(reply, "company-reports")["members"]}
        self.assertEqual((company["fcx-periodic"]["file"], company["fcx-periodic"]["state"]),
                         ("changed", "cannot_verify"))
        self.assertNotIn("Newer data is held: The document", json.dumps(reply))

    def test_an_inbox_that_cannot_be_read_withholds_only_its_own_lines(self):
        ident, _ = self.fill()
        self.note(ident)
        with patch.object(event_inbox, "inbox_view", side_effect=OSError(str(self.root))):
            reply = self.view()
        self.assertEqual({key: reply["news"][key] for key in ("state", "problem", "sources", "items", "older")},
                         {"state": "unreadable", "problem": "The news could not be read on this machine (OSError).",
                          "sources": [], "items": [], "older": []})
        self.assertEqual((self.family(reply, "official-feeds")["state"], self.family(reply, "official-feeds")["problem"]),
                         ("cannot_read", "OSError"))
        (thread,) = reply["follow_ups"]["threads"]["items"]  # Titled from the note's own record of the entry.
        self.assertEqual((thread["title"], thread["marks"]), (ledger.TITLE, []))
        self.assertEqual(self.family(reply, "fuel-prices")["state"], "current")
        self.assertNotIn(str(self.root), json.dumps(reply))

    def test_a_valid_eia_record_with_an_unreadable_archive_keeps_its_entries_and_their_checks(self):
        days = (date(2026, 11, 2), date(2026, 11, 3))
        self.refresh(eia_feeds([(1, "Synthetic entry one", days[0])]), NOW - timedelta(days=1))
        (first,) = [item for item in self.view()["news"]["items"] if item["source"] == "eia-todayinenergy"]
        self.refresh(eia_feeds([(1, "Synthetic entry one, revised", days[0]), (2, "Synthetic entry two", days[1])]),
                     NOW)
        inbox_archive.archive_path(self.inbox, "eia-todayinenergy").write_bytes(b"not json")
        reply = self.view()
        events = reply["news"]
        eia = [item for item in events["items"] + events["older"] if item["source"] == "eia-todayinenergy"]
        # The current record is valid, so its two current entries stay listed with every action.
        self.assertEqual(sorted(item["title"] for item in eia), ["Synthetic entry one, revised", "Synthetic entry two"])
        self.assertEqual({(item["analyze"], item["triage"], item["follow"]) for item in eia}, {(True, True, True)})
        # What only the archive holds is not shown: entry one's version 2 of 2 and when version 2 arrived.
        revised = next(item for item in eia if item["title"] == "Synthetic entry one, revised")
        self.assertEqual((revised["updated_at"], revised["details"]["version"], revised["details"]["versions"]),
                         (None, None, None))
        self.assertEqual([(f["kind"], f["sources"], f["text"]) for f in events["faults"] if f["kind"] == "archive"],
                         [("archive", ["eia-todayinenergy"], "EIA: its archive cannot be read, so its current entries "
                                                             "are listed without their version history.")])
        line = next(item for item in events["sources"] if item["key"] == "eia-todayinenergy")
        self.assertEqual((line["state"], line["reason"]), ("ok", desk_news.ARCHIVE_LISTED.format(
            problem="The local archive is not readable JSON")))
        self.assertEqual([item["reason"] for item in events["sources"] if item["key"] != "eia-todayinenergy"], [None] * 4)
        self.assertEqual(self.family(reply, "official-feeds")["state"], "current")
        self.assertEqual(reply["follow_ups"]["threads"]["state"], "ready")
        # Each action keeps its own check (Analyze and a follow-up note both bind through event_links.check_origin):
        # the current version verifies, and the earlier version, which only the unreadable archive held, is refused.
        bound = event_links.check_origin({"item_id": revised["entry_id"], "content_sha256": revised["version_sha256"]},
                                         self.inbox)
        self.assertEqual((bound["location"], bound["version"], bound["versions"]), ("current", None, 0))
        self.assertEqual(first["entry_id"], revised["entry_id"])
        with self.assertRaises(event_links.LinkRefused) as refused:
            event_links.check_origin({"item_id": first["entry_id"], "content_sha256": first["version_sha256"]},
                                     self.inbox)
        self.assertEqual(refused.exception.status, 409)

    def test_an_unreadable_record_and_archive_read_as_two_sentences(self):
        self.refresh(eia_feeds([(1, "Synthetic entry one", date(2026, 11, 2))]), NOW)
        event_inbox._record_path(self.inbox, "eia-todayinenergy").write_bytes(b"not json")
        inbox_archive.archive_path(self.inbox, "eia-todayinenergy").write_bytes(b"not json")
        reply = self.view()
        line = next(item for item in reply["news"]["sources"] if item["key"] == "eia-todayinenergy")
        self.assertEqual(line["state"], "unreadable")
        self.assertTrue(line["reason"].startswith("The local record is not readable JSON. The local archive is not "
                                                  "readable JSON; its entries are not listed"), line["reason"])
        self.assertEqual([item for item in reply["news"]["items"] if item["source"] == "eia-todayinenergy"], [])
        # Data status keeps the two apart too: the record's own reason (not held, unreadable) and the archive's problem,
        # from which the page words that the record cannot be read either.
        feeds = self.family(reply, "official-feeds")
        eia = next(member for member in feeds["members"] if member["id"] == "eia-todayinenergy")
        self.assertEqual((eia["held"], eia["not_held_reason"], eia["state"], eia["archive"]),
                         (False, "unreadable", "cannot_verify",
                          {"state": "unreadable", "problem": "The local archive is not readable JSON"}))
        self.assertEqual([item["id"] for item in feeds["archive_problems"]], ["eia-todayinenergy"])

    def test_an_unreadable_archive_keeps_every_official_source_listed(self):
        feeds = inbox_feeds(fed=[("Synthetic Fed entry", "Mon, 02 Nov 2026 14:00:00 GMT")])
        feeds.update({EIA: eia_feeds([(1, "Synthetic entry one", date(2026, 11, 2))])[EIA]})
        self.refresh(feeds, NOW)
        before = [item["entry_id"] for item in self.view()["news"]["items"]]
        inbox_archive.archive_path(self.inbox, "eia-todayinenergy").write_bytes(b"not json")
        after = [item["entry_id"] for item in self.view()["news"]["items"]]
        self.assertGreater(len({entry.split(":")[0] for entry in before}), 1)
        self.assertEqual(after, before)

    def test_frozen_hypotheses_and_the_next_pilot_statement_are_waiting(self):
        frozen = "TEST VALUE, not the owner's view: a frozen headline."
        rows = [{"hypothesis_id": "a" * 64, "headline": frozen, "status": "Frozen · Not evaluated"},
                {"hypothesis_id": "b" * 64, "headline": "TEST VALUE, not the owner's view: an assessed headline.",
                 "status": "Frozen · Evaluated"}]
        store = lifecycle.Folders(*(self.root / name for name in ("db", "m", "i", "a", "d", "p", "r")))
        with patch.object(lifecycle, "hypotheses_listing", return_value={"hypotheses": rows}):
            items = self.view(lifecycle=store)["follow_ups"]["hypotheses"]["items"]
        self.assertEqual(items, [
            {"id": "a" * 64, "title": frozen, "date": None, "waiting": "Frozen and not yet evaluated",
             "path": "/hypotheses/" + "a" * 64},
            {"id": "fomc-2026-12-16", "title": "FOMC pilot: statement of 2026-12-16", "date": "2026-12-16",
             "waiting": f"The next scheduled statement of the approved pilot ({PILOT_NOTE})", "path": "/hypotheses"}])
        write_pilot(self.folders.pilot, status="proposed", start_utc=None)
        self.assertEqual(self.view()["follow_ups"]["hypotheses"], {"state": "ready", "problem": None, "items": []})


class Status(Desk):
    def test_official_feeds_without_a_contact_are_partial_coverage(self):
        self.refresh(ledger.feeds(), NOW, contact=None)
        reply = self.view()
        feeds = self.family(reply, "official-feeds")
        self.assertEqual((feeds["state"], feeds["coverage"]["members"], feeds["coverage"]["held"]),
                         ("partial_coverage", 5, 3))
        then = "not requested at its last attempt: the contact was not set then"
        self.assertEqual(feeds["coverage"]["not_held"],
                         [{"id": "bls-empsit", "title": "BLS: The Employment Situation", "reason": then},
                          {"id": "bls-cpi", "title": "BLS: Consumer Price Index", "reason": then}])
        self.assertEqual(feeds["held_state"], {"state": "current", "member": "fed-monetary"})
        lines = {line["key"]: line for line in reply["news"]["sources"]}
        self.assertEqual((lines["bls-cpi"]["state"], lines["bls-cpi"]["requested_at"], lines["bls-cpi"]["reason"]),
                         ("not_requested", None,
                          "Not requested at its last attempt, on 2026-11-11: the contact was not set then."))
        self.assertEqual(reply["contact"], {"state": "not_set", "origin": None, "problem": None})

    def test_an_attempt_not_sent_for_want_of_a_contact_is_history_apart_from_the_contact_now(self):
        attempted = NOW - timedelta(days=16)
        self.refresh(ledger.feeds(), attempted, contact=None)
        records: list[str] = []

        class Keep(logging.Handler):
            def emit(self, record):
                records.append(record.getMessage())

        handler, root = Keep(level=logging.DEBUG), logging.getLogger()
        old_level = root.level
        root.addHandler(handler)
        root.setLevel(logging.DEBUG)
        self.addCleanup(root.removeHandler, handler)
        self.addCleanup(root.setLevel, old_level)
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed):
            reply = self.view(contact=(SECRET, "windows_user"))
        feeds = self.family(reply, "official-feeds")
        cpi = next(member for member in feeds["members"] if member["id"] == "bls-cpi")
        sentence = "Not requested at its last attempt, on 2026-10-26: the contact was not set then."
        self.assertEqual((cpi["held"], cpi["state"], cpi["attempted_at"], cpi["sentence"]),
                         (False, "not_requested_contact", attempted.isoformat(), sentence))
        line = next(item for item in reply["news"]["sources"] if item["key"] == "bls-cpi")
        self.assertEqual((line["state"], line["reason"]), ("not_requested", sentence))
        self.assertEqual(reply["contact"], {"state": "set", "origin": "windows_user", "problem": None})
        self.assertNotIn("contact is not set", json.dumps(reply))
        for text in (json.dumps(reply), printed.getvalue(), *records):
            self.assertNotIn(SECRET, text)

    def test_an_unreadable_archive_is_shown_in_the_data_status_apart_from_its_feed_record(self):
        self.refresh(eia_feeds([(1, "Synthetic entry one", date(2026, 11, 2))]), NOW)
        problem = "The local archive is not readable JSON"
        inbox_archive.archive_path(self.inbox, "eia-todayinenergy").write_bytes(b"not json")
        reply = self.view()
        feeds = self.family(reply, "official-feeds")
        members = {member["id"]: member for member in feeds["members"]}
        eia = members["eia-todayinenergy"]
        # The record reads, so the member is held with its dates and state; its version history is a fact apart.
        self.assertEqual((eia["held"], eia["file"], eia["state"], eia["data_through"]),
                         (True, "verified", "current", "2026-11-02"))
        self.assertEqual(eia["archive"], {"state": "unreadable", "problem": problem})
        self.assertEqual(members["fed-monetary"]["archive"], {"state": "ok", "problem": None})
        self.assertEqual((feeds["state"], feeds["archive_problems"]),
                         ("current", [{"id": "eia-todayinenergy",
                                       "title": event_inbox.SOURCES["eia-todayinenergy"].label, "problem": problem}]))
        others = [member for family in reply["status"]["families"]
                  if family["id"] not in ("official-feeds", "publisher-feeds") for member in family["members"]]
        self.assertTrue(others)
        self.assertEqual({(member["archive"], member["attempted_at"]) for member in others}, {(None, None)})
        self.assertEqual([family["archive_problems"] for family in reply["status"]["families"]
                          if family["id"] != "official-feeds" and family["coverage"] is not None], [[]] * 5)

    def test_a_fuels_snapshot_taken_today_with_old_data_reads_no_newer_data(self):
        later = datetime(2026, 11, 20, 14, tzinfo=timezone.utc)
        snapshots = self.root / "later-snapshots"
        fuels_fakes.write_snapshot(snapshots, retrieved=later)  # Its data still ends 2026-11-03.
        fuels = self.family(self.view(later + timedelta(hours=1), fuels_snapshots=snapshots), "fuel-prices")
        self.assertEqual((fuels["state"], fuels["coverage"]["held"]), ("no_newer_data", 5))
        self.assertEqual([member["id"] for member in fuels["members"]], ["brent", "wti", "gasoline", "diesel",
                                                                         "henry_hub"])
        for member in fuels["members"]:
            self.assertEqual((member["state"], member["data_through"], member["requested_days"], member["data_days"]),
                             ("no_newer_data", "2026-11-03", 0, 17))
            self.assertEqual(member["sentence"], "Requested 2026-11-20; the data still ends 2026-11-03. Asking again "
                                                 "will not help until the source publishes.")
        self.assertEqual(fuels["action"], {"kind": "command", "label": "Run the fuels refresh",
                                           "target": "python -m second_order fuels refresh"})

    def test_a_collector_that_raises_withholds_only_its_family(self):
        self.fill()
        with patch.object(desk_collect, "sector_data", side_effect=RuntimeError(str(self.root / "a private path"))):
            reply = self.view()
        sector = self.family(reply, "sector-data")
        self.assertEqual({key: sector[key] for key in ("state", "problem", "coverage", "held_state", "members")},
                         {"state": "cannot_read", "problem": "RuntimeError", "coverage": None, "held_state": None,
                          "members": []})
        self.assertEqual(sector["action"], {"kind": "text", "label": "An owner-approved acquisition", "target": None})
        others = [family["state"] for family in reply["status"]["families"] if family["id"] != "sector-data"]
        self.assertNotIn("cannot_read", others)
        self.assertEqual(reply["news"]["state"], "ready")
        self.assertNotIn(str(self.root), json.dumps(reply))

    def test_unreadable_rules_withhold_only_the_data_status(self):
        self.fill()
        reply = self.view(rules=self.root / "no-rules.json")
        self.assertEqual(reply["status"]["rules"], {"version": None, "sha256": None})
        self.assertEqual([(family["id"], family["state"], family["problem"]) for family in reply["status"]["families"]],
                         [(ident, "cannot_read", "RulesRefused") for ident in desk_freshness.FAMILY_IDS])
        self.assertEqual({json.dumps(family["archive_problems"]) for family in reply["status"]["families"]}, {"[]"})
        self.assertEqual(reply["news"]["state"], "ready")

    def test_the_publisher_family_is_not_enabled_without_a_news_desk(self):
        publishers = self.family(self.view(), "publisher-feeds")
        self.assertEqual({key: publishers[key] for key in ("state", "problem", "coverage", "members", "action")},
                         {"state": "not_enabled", "problem": None, "coverage": None, "members": [],
                          "action": {"kind": "text", "label": "The News desk is not enabled on this server",
                                     "target": None}})
        news = news_views.Desk(newsroom_store.open_at(self.root / "newsroom"), self.inbox, self.root / "news-feeds",
                               self.root / "deeper")
        enabled = self.family(self.view(news=news), "publisher-feeds")
        expected = [publisher.feed.key for publisher in news_feeds.refreshable(news.publishers)]
        self.assertTrue(expected)
        self.assertEqual([member["id"] for member in enabled["members"]], expected)
        self.assertEqual((enabled["state"], {member["state"] for member in enabled["members"]}),
                         ("nothing_retrieved", {"never_requested"}))
        self.assertEqual(enabled["action"], {"kind": "link", "label": "News desk update run", "target": "/admin/news"})
        # A publisher feed carries its last attempt and its archive like an official one; a withheld family has the
        # same fields as a read one, with no archive problem.
        self.assertEqual({(member["attempted_at"], json.dumps(member["archive"])) for member in enabled["members"]},
                         {(None, json.dumps({"state": "missing", "problem": None}))})
        self.assertEqual((list(publishers), publishers["archive_problems"]), (list(enabled), []))

    def test_analyses_say_when_newer_data_is_held(self):
        analyses = self.family(self.view(), "analyses")
        members = {member["id"]: member for member in analyses["members"]}
        self.assertEqual(list(members), ["fuels-note", "thesis:copper", f"chain:{chain_fakes.WORLD_CHAIN}",
                                         f"comparison:{COMPARISON}"])
        # The world's thesis version was published on 2026-11-02; the synthetic FCX package holds later documents.
        thesis = members["thesis:copper"]
        self.assertEqual((thesis["state"], thesis["path"]), ("newer_held", "/theses/copper"))
        self.assertEqual(thesis["newer_held"], "2 FCX documents are dated after version 1 was published on 2026-11-02 "
                                               "(the 10-Q dated 2026-11-06, the news release dated 2026-11-04)")
        self.assertEqual((members["fuels-note"]["state"], members["fuels-note"]["path"]), ("current", "/fuels"))
        self.assertEqual(members[f"comparison:{COMPARISON}"]["path"], f"/copper/comparisons/{COMPARISON}")
        # A current analysis has no update interval: its note says what "current" means for it.
        for ident in ("fuels-note", f"chain:{chain_fakes.WORLD_CHAIN}", f"comparison:{COMPARISON}"):
            self.assertEqual((members[ident]["state"], members[ident]["note"]),
                             ("current", "No newer data is held for what it rests on."))
        self.assertIsNone(thesis["note"])

    def test_a_failed_fuels_read_withholds_the_fuels_note_and_lists_the_other_analyses(self):
        with patch.object(fuels_view, "view", side_effect=RuntimeError("a refused read")):
            reply = self.view()
        self.assertEqual((self.family(reply, "fuel-prices")["state"], self.family(reply, "fuel-prices")["problem"]),
                         ("cannot_read", "RuntimeError"))
        analyses = self.family(reply, "analyses")
        members = {member["id"]: member for member in analyses["members"]}
        self.assertEqual(list(members), ["fuels-note", "thesis:copper", f"chain:{chain_fakes.WORLD_CHAIN}",
                                         f"comparison:{COMPARISON}"])
        self.assertEqual((members["fuels-note"]["held"], members["fuels-note"]["not_held_reason"]),
                         (False, "unreadable"))
        self.assertEqual((analyses["state"], analyses["coverage"]["held"], analyses["coverage"]["not_held"]),
                         ("partial_coverage", 3, [{"id": "fuels-note", "title": "Fuels note",
                                                   "reason": "the record cannot be read"}]))

    def test_a_thesis_that_cannot_be_read_leaves_the_metals_editions_and_the_fcx_documents_listed(self):
        with patch.object(event_chain_evidence, "latest_published", return_value=None):
            reply = self.view()
        sector = {member["id"]: member for member in self.family(reply, "sector-data")["members"]}
        self.assertEqual(list(sector), ["synthetic-usgs-csv-2026", "synthetic-iea-dataset-2026", "thesis-sources"])
        self.assertEqual({member["state"] for ident, member in sector.items() if ident != "thesis-sources"},
                         {"current"})
        self.assertEqual((sector["thesis-sources"]["held"], sector["thesis-sources"]["not_held_reason"]),
                         (False, "unreadable"))
        company = {member["id"]: member for member in self.family(reply, "company-reports")["members"]}
        self.assertEqual(list(company), ["fcx-periodic", "fcx-releases", "other-companies"])
        self.assertEqual((company["fcx-periodic"]["state"], company["fcx-releases"]["state"],
                          company["other-companies"]["not_held_reason"]), ("current", "current", "unreadable"))
        self.assertEqual(self.family(reply, "analyses")["members"][0]["id"], "fuels-note")
        self.assertNotIn("cannot_read", [family["state"] for family in reply["status"]["families"]])

    def test_no_sentence_in_the_reply_says_latest_without_the_denial(self):
        ident, _ = self.fill()
        self.note(ident, question=ledger.QUESTION)
        self.copper_notes()
        reply = self.view(lifecycle=treasury_store(self.root / "lifecycle"))
        names = {source.label for source in event_inbox.SOURCES.values()}  # A feed's own name, e.g. "Latest news".
        found = list(strings(reply))
        self.assertTrue(any(DENIAL in text for text in found))
        for text in found:
            if "latest" in text.lower() and text not in names:
                self.assertIn(DENIAL, text)

    def test_the_contact_is_reported_as_set_or_not_set_and_never_as_text(self):
        self.fill()
        records: list[str] = []

        class Keep(logging.Handler):
            def emit(self, record):
                records.append(record.getMessage())

        handler, root = Keep(level=logging.DEBUG), logging.getLogger()
        old_level = root.level
        root.addHandler(handler)
        root.setLevel(logging.DEBUG)
        self.addCleanup(root.removeHandler, handler)
        self.addCleanup(root.setLevel, old_level)
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed):
            shown = self.view(contact=(SECRET, "windows_user"))
            with patch.object(desk_collect, "fuel_prices", side_effect=ValueError("a refused read")):
                withheld = self.view(contact=(SECRET, "process"))
        self.assertEqual(shown["contact"], {"state": "set", "origin": "windows_user", "problem": None})
        self.assertEqual(withheld["contact"], {"state": "set", "origin": "process", "problem": None})
        for text in (json.dumps(shown), json.dumps(withheld), printed.getvalue(), *records):
            self.assertNotIn(SECRET, text)
        self.assertEqual(self.view()["contact"], {"state": "not_set", "origin": None, "problem": None})

    def test_a_contact_every_refresh_would_refuse_is_set_but_not_usable_with_its_reason(self):
        body = "unusable-contact-marker"
        for value, reason in ((body + "\nsecond line", "it runs over more than one line"),
                              (body + " " + "x" * 200, "it is longer than 200 characters"),
                              (body + " café", "it has characters that are not printable ASCII")):
            shown = self.view(contact=(value, "windows_user"))
            self.assertEqual(shown["contact"], {"state": "unusable", "origin": "windows_user", "problem": reason})
            self.assertNotIn(body, json.dumps(shown))
            with self.assertRaises(ValueError):  # The refresh refuses exactly these values.
                event_inbox.FeedFetcher(value)
        usable = self.view(contact=("a" * 200, "process"))["contact"]
        self.assertEqual(usable, {"state": "set", "origin": "process", "problem": None})


class NotHeldReasonTests(unittest.TestCase):
    """What a collector gives for a failed request and for evidence that is not a later retained basis."""
    TODAY = date(2026, 11, 11)

    def sentence(self, member, family="official-feeds"):
        rule = desk_freshness.rule_for(RULES, family, member["id"])
        return desk_freshness.member_status(member, rule, self.TODAY)["sentence"]

    def test_a_feed_whose_last_request_failed_is_not_said_to_be_never_requested(self):
        source = {"key": "bls", "label": "BLS", "state": "failed", "last_success": None,
                  "last_attempt": {"started_at": "2026-11-10T09:00:00+00:00"},
                  "archive": {"state": "missing", "problem": None}}
        member = desk_collect._feed(source, [])
        self.assertEqual(member["not_held_reason"], "last_request_failed")
        self.assertEqual(self.sentence(member), "Not held: the last request failed and nothing earlier is held.")
        source["state"] = "never_refreshed"
        self.assertEqual(self.sentence(desk_collect._feed(source, [])), "Never requested on this machine.")

    def test_a_fuels_series_the_source_refused_says_the_request_failed(self):
        page = {"snapshot": {"state": "verified", "retrieved_at": "2026-11-10T14:00:00+00:00"},
                "series": [{"role": "a", "label": "A", "state": "refused", "latest": None},
                           {"role": "b", "label": "B", "state": "missing", "latest": None}]}
        reads = type("StubReads", (), {"fuels": staticmethod(lambda: page)})()
        refused, missing = desk_collect.fuel_prices(reads)
        self.assertEqual(self.sentence(refused, "fuel-prices"),
                         "Not held: the last request failed and nothing earlier is held.")
        self.assertEqual(self.sentence(missing, "fuel-prices"), "Never requested on this machine.")

    def analysis(self, state, reasons, documents=()):
        item = {"title": "T", "published_on": "2026-11-02", "state": state, "reasons": reasons,
                "documents": [{"ref": "d", "state": name} for name in documents]}
        return desk_collect._analysis("chain:x", item, "/p", "approved")

    def test_a_chain_that_lost_its_record_or_whose_index_differs_cannot_be_verified(self):
        ITEM = event_chain_evidence.ITEM_REASONS
        for reason in (ITEM["event", "gone"].format(ref="e1"), ITEM["passage", "gone"].format(ref="p1"),
                       event_chain_evidence.THESIS_INDEX_REASON):
            member = self.analysis("evidence_changed", [reason])
            self.assertEqual((member["file"], member["newer_held"], member["note"]), ("changed", None, reason))
            self.assertTrue(self.sentence(member, "analyses").startswith("Cannot be verified: "))

    def test_a_retained_later_basis_still_reads_newer_data(self):
        newer = "The thesis has a newer published version (2) than the one this chain was pinned on (1)"
        member = self.analysis("thesis_newer", [newer])  # A changed record: see test_desk_copper_chains.
        self.assertEqual((member["file"], member["newer_held"], member["evidence_changed"]), ("verified", newer, None))
        # A later acquisition is newer data only while its pinned copy still verifies: see test_desk_copper_chains.

    def test_a_chain_that_cannot_be_verified_names_its_cause_and_carries_its_later_basis_apart(self):
        not_found = "The passage p1 is not found where it is cited"
        newer = "The thesis has a newer published version (2) than the one this chain was pinned on (1)"
        member = self.analysis("needs_revalidation", [not_found, newer])
        self.assertEqual((member["file"], member["note"], member["newer_held"]), ("changed", not_found, newer))
        status = desk_freshness.member_status(member, desk_freshness.rule_for(RULES, "analyses", member["id"]),
                                              self.TODAY)
        self.assertEqual(status["sentence"], f"Cannot be verified: {not_found}.")
        # The family's held-state line shows that member's sentence: the cause, and never the later basis.
        family = desk_freshness.family_summary({"id": "analyses", "title": "Analyses", "note": None}, [status])
        self.assertEqual(family["held_state"], {"state": "cannot_verify", "member": "chain:x"})
        # A changed document is a cause; a later acquisition whose pinned copy still verifies is a later basis.
        reasons = event_chain_evidence.DOCUMENT_REASONS
        changed, superseded = reasons["changed"].format(ref="d"), reasons["superseded"].format(ref="e")
        copies = {"versions": [{"state": "latest", "basis_documents": [{"ref": "e", "state": "verified"}]}]}
        member = desk_collect._analysis("chain:x", {"title": "T", "published_on": "2026-11-02", "history": copies,
                                                    "state": "needs_revalidation", "reasons": [changed, superseded],
                                                    "documents": [{"ref": "d", "state": "changed"},
                                                                  {"ref": "e", "state": "superseded"}]}, "/p")
        self.assertEqual((member["file"], member["note"], member["newer_held"]), ("changed", changed, superseded))

    def thesis(self, reasons, later=()):
        subject = {"kind": "thesis", "title": "T", "state": "needs_revalidation" if reasons else "available",
                   "reasons": reasons}
        reads = type("StubReads", (), {
            "thesis": staticmethod(lambda: ({"version": 1, "published_on": "2026-11-02"}, {})),
            "copper": staticmethod(lambda: {"subjects": [subject]}),
            "fcx": staticmethod(lambda: list(later))})()
        return desk_collect._thesis_member(reads)

    def test_the_thesis_names_a_changed_source_as_its_cause_and_a_later_acquisition_apart(self):
        reasons = event_chain_evidence.DOCUMENT_REASONS
        changed, superseded = reasons["changed"].format(ref="copper:a"), reasons["superseded"].format(ref="copper:b")
        later = [{"state": "verified", "date": "2026-11-06", "form": "10-Q"}]
        member = self.thesis([changed, superseded], later)
        self.assertEqual((member["file"], member["note"]), ("changed", changed))
        self.assertEqual(member["newer_held"], "1 FCX document is dated after version 1 was published on 2026-11-02 "
                                               f"(the 10-Q dated 2026-11-06); {superseded}")
        self.assertEqual(self.sentence(member, "analyses"), f"Cannot be verified: {changed}.")
        # A later acquisition alone is a later basis, as it is for a chain: newer data is held, nothing is unverified.
        member = self.thesis([superseded])
        self.assertEqual((member["file"], member["note"], member["newer_held"]), ("verified", None, superseded))
        self.assertEqual(self.sentence(member, "analyses"), f"Newer data is held: {superseded}.")


if __name__ == "__main__":
    unittest.main()
