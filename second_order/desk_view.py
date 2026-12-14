"""The owner's Desk, read as the Events home (desk-view-0.9): one read of the news, follow-ups and data status, from
local records through the existing readers, and the folders it reads (DeskFolders, which create_app builds from the
folders it already holds).

- news: the news area (desk_news): the reports of the Event Inbox and the publisher feeds, as items of the last
  desk_news.WINDOW_DAYS days, and Older events apart (the earlier Event Inbox entries, the imported BIS records and the
  older publisher reports that arrived recently), each with its record kind, actions, explicit region and face credit,
  marked followed and chained, with the fault lines that change what the list holds, each source's request line and
  the series scopes of content/desk/regions.json (a regions file that cannot be read gives no row a region and says
  why). A manual event (manual_event_view.summaries, read by desk_events) is one row in place of its reports' rows,
  each verified report kept inside it with its own actions, one that does not verify as a line with its state and its
  item; an event refused at load, or events that cannot be read, leave their reports on their own rows and say so in
  events_problem. A CBS CPI month (desk-view-0.9) is one release row (desk_releases: record "release", with its
  `release` block), with its line among the sources and its faults, only on a server given a CBS folder; without one nothing names CBS, its scope line included. Its inputs are the reads this view already
  makes; an area that cannot be built says so with a fixed sentence and the exception's class, lists nothing, and
  leaves the other areas rendered.
- follow_ups: the follow-ups ledger's state; the open threads (follow_ups.threads), each with its subject's title, the
  page where it is acted on and its marks; every closing, newest first; the event chains awaiting the owner's review,
  approved on an earlier basis or not available; the frozen hypotheses not yet evaluated and the approved pilot's next
  statement; the rounds of the expectation trial (desk-view-0.7: fuels_round_view.rounds_group, from the trial file and
  the round ledger, each line with the round's state and never the ledger's due word; a trial file or round ledger that
  cannot be read gives that group one sentence; no rounds without their folders); desk-view-0.8: ``events``, the manual
  events' follow-ups (event_follow_view.tracking_group: one line per event thread, each with its basis, its marks and
  "Updated after you closed it" or "Basis changed", and every closing; the event ledger is read on its own, so one that
  cannot be verified leaves its own group empty and the follow-up groups and the rounds listed; any exception is the
  group's one sentence naming the class only; no events without their folders). A copper chain's state lines come
  from the reading its Analyses member has (desk_collect.reasons_by_state),
  so the row never contradicts the member: a pinned copy that does not verify is named as a cause, its later
  acquisition apart, "Not available" follows the actual reason, and every later basis the member carries is listed
  after the state's own lines. An inconsistent ledger lists no thread or closing
  (nothing is repaired); copper notes that cannot be read still leave the event threads listed, and a copper closing's
  "reopened" is then null (not known). A general chain (chain_view.summaries) is one row per subject: the thread of
  the entry it starts from carries its lines and link (``chain``), and only a chain whose entry has no open thread is a
  row of the chains group, with its lines as what is waiting (a chain with no line is no row, as a copper chain with
  nothing waiting is none; desk.ts refuses an empty waiting). The two kinds are read apart: one that cannot be read
  leaves the other's rows listed, with a fixed problem sentence. An entry a chain starts from carries ``chain`` in the
  news.
- status: one row per freshness family (desk_freshness), its members collected by desk_collect, with the action that
  refreshes it: the Refresh events button, a link, a command or a sentence. A member whose family limits the age of its
  data but whose data date cannot be read says so; an analysis that is current says no newer data is held for what it
  rests on (it has no update interval). A general or a copper chain whose evidence changed is a member state of its own
  (desk_freshness.STATES, right after cannot_verify), apart from Cannot be verified and Newer data is held: every member
  carries evidence_changed, null but for such a chain's (or one that also cannot be verified, carried apart there). A
  feed's archive (its version history) is a fact apart from its record: a family lists each member whose archive cannot
  be read (archive_problems), and that never changes a member's state.
- contact: whether the feed contact is set, whether every refresh would accept it (the Event Inbox's rule) and where
  it was found, never its value.

Each area, group and family is read on its own: a reader that fails withholds its own lines, with a fixed sentence or
its exception's class (never the exception's text), and nothing else. Reads only: nothing here fetches, writes or calls
a model, and no sentence says a retained copy is the publisher's latest.
"""
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import quote

from . import (chain_pin, desk_collect, desk_events, desk_freshness, desk_news, desk_releases, event_chain_evidence,
               event_follow_view, event_inbox, follow_ups, fuels_changes, fuels_round_view, inbox_archive, lifecycle,
               manual_events, news_region, news_registry, news_reports, news_views, pilot_ledger)
from .desk_news import event_path

VIEW_VERSION = "desk-view-0.9"
NOT_LISTED = "Follow-ups are not listed while the saved follow-ups cannot be verified; nothing is repaired."
COPPER_NOT_READ = "The copper notes could not be read on this machine, so copper follow-ups are not listed."
COPPER_REOPENED = ("The copper notes could not be read on this machine, so whether a copper follow-up was reopened is "
                   "not known.")
NEWS_NOT_READ = "The news could not be read on this machine ({error})."
THREADS_NOT_READ = "The follow-ups could not be listed on this machine ({error})."
CHAINS_NOT_READ = "The event chains could not be read on this machine ({error})."
GENERAL_NOT_READ = "The general event chains could not be read on this machine ({error}), so they are not listed."
COPPER_CHAINS_NOT_READ = "The copper event chains could not be read on this machine ({error}), so they are not listed."
ROUNDS_NOT_READ = "The rounds could not be read on this machine ({error})."
EVENTS_NOT_READ = "The event follow-ups could not be read on this machine ({error})."
HYPOTHESES_NOT_READ = "The frozen hypotheses or the pilot could not be read on this machine ({error})."
CHANGED_MARK = "entry changed since your note"
EARLIER_MARK = "saved on an earlier basis"
COPPER_PATHS = {"thesis": "/theses/copper", "chain": "/theses/copper/events"}
APPROVAL_WAITING = {"awaiting_review": "Awaiting your review", "approved_earlier_basis": "Approved on an earlier basis"}
STATE_WAITING = {"unavailable": "Not available: a document it rests on is not on this machine",
                 "needs_revalidation": "Needs revalidation: a document or passage it rests on is not as it was pinned",
                 "evidence_changed": "Its evidence changed since it was pinned",
                 "thesis_newer": "The thesis has a newer version than the one it was pinned on"}
CANNOT_VERIFY_WAITING = "The chain cannot be verified now"  # As a general chain's row says it (chain_view.DESK_LINES).
# A copper chain's pinned copy that does not verify: its member's cause, as a clause (desk_collect.PINNED_COPY).
PINNED_COPY_WAITING = "Cannot be verified: {cause}"
# A copper chain's later acquisition: newer data held, in the page's words for a stated link. A chain with a pinned copy
# that does not verify (a superseded one's, or a document's changed, missing or unreadable) says only the first clause.
LATER_ACQUISITION_HELD = "A later acquisition of a document it rests on is held"
LATER_ACQUISITION_WAITING = f"{LATER_ACQUISITION_HELD}; the pinned copy still verifies"
LATER_ACQUISITION = tuple(event_chain_evidence.DOCUMENT_REASONS["superseded"].split("{ref}"))  # (head, tail)
# The unavailable reasons of a document not on this machine or not checked (a pinned one, or a source of the target
# element), as (head, tail): STATE_WAITING's "Not available" line. NOT_A_DOCUMENT's reasons each give their own line.
NOT_HERE = (*(tuple(event_chain_evidence.DOCUMENT_REASONS[state].split("{ref}"))
              for state in ("missing", "unreadable")), (event_chain_evidence.TARGET_REASONS["unavailable"][1], ""))
NOT_A_DOCUMENT = (event_chain_evidence.TARGET_REASONS["missing"][1], desk_collect.NO_PUBLISHED_THESIS)
FROZEN_WAITING = "Frozen and not yet evaluated"
PILOT_WAITING = "The next scheduled statement of the approved pilot"
NO_DATE = "The date the data covers could not be read"
NO_NEWER = "No newer data is held for what it rests on."  # An analysis that is current: it has no update interval.
ACQUISITION = {"kind": "text", "label": "An owner-approved acquisition", "target": None}
ACTIONS = {
    "official-feeds": {"kind": "button", "label": "Refresh events", "target": "refresh_events"},
    "publisher-feeds": {"kind": "link", "label": "News desk update run", "target": "/admin/news"},
    "treasury-yields": {"kind": "link", "label": "Hypotheses: journal and freeze", "target": "/hypotheses"},
    "fuel-prices": {"kind": "command", "label": "Run the fuels refresh",
                    "target": "python -m second_order fuels refresh"},
    "sector-data": ACQUISITION, "company-reports": ACQUISITION,
    "analyses": {"kind": "text", "label": "A new note or version is an authoring step; each analysis links to its page",
                 "target": None}}
NOT_ENABLED = {"kind": "text", "label": "The News desk is not enabled on this server", "target": None}
COLLECTORS = {"official-feeds": "official_feeds", "publisher-feeds": "publisher_feeds",
              "treasury-yields": "treasury_yields", "fuel-prices": "fuel_prices", "sector-data": "sector_data",
              "company-reports": "company_reports", "analyses": "analyses"}  # Looked up when called.


@dataclass(frozen=True)
class DeskFolders:
    inbox: Path
    follow_ups: Path
    copper_notes: Path
    copper: event_chain_evidence.Folders
    lifecycle: lifecycle.Folders | None  # None: this server has no research store.
    fuels_content: Path
    fuels_snapshots: Path | None
    pilot: Path  # content/pilot/fomc-pilot.json
    rules: Path
    news: news_views.Desk | None  # None: accounts are not enabled on this server.
    chains: chain_pin.ChainFolders | None = None  # None: no general chains are read.
    events: manual_events.Folders | None = None  # None: no manual event is read.
    rounds: fuels_round_view.RoundFolders | None = None  # None: no expectation trial is read.
    event_follow: event_follow_view.EventFollowFolders | None = None  # None: no event follow-ups are read.
    cbs: Path | None = None  # The CBS CPI folder (serve: data/cbs); None: nothing about CBS is shown.


def _copper_path(about: dict) -> str:
    return f"/copper/comparisons/{about['id']}" if about["kind"] == "comparison" else COPPER_PATHS[about["kind"]]


# ---------------------------------------------------------------- news

def _general(reads: desk_collect.Reads) -> list[dict]:
    """The general chains, or none when they cannot be read: the chains group says so by its own read."""
    try:
        return reads.general_chains()
    except Exception:  # noqa: BLE001 - the Desk renders without the chain marks and lines
        return []


def _unreadable_news(exc: Exception) -> dict:
    """The area as the news could not be read: a fixed sentence with the exception's class, nothing listed."""
    return {"state": "unreadable", "problem": NEWS_NOT_READ.format(error=type(exc).__name__),
            "window_days": desk_news.WINDOW_DAYS, "first_view": desk_news.FIRST_VIEW,
            "per_publisher": desk_news.PER_PUBLISHER, "recent_days": desk_news.RECENT_DAYS, "publishers_read": False,
            "rules": {"version": None, "sha256": None, "problem": None}, "listed_only_when_chosen": [], "items": [],
            "older": [], "facets": {"types": {role: 0 for role in news_registry.ROLE_LABEL}, "topics": [],
                                    "publishers": []}, "faults": [], "sources": [], "scopes": [],
            "regions_problem": None, "events_problem": None}


def _check_after(folders: DeskFolders) -> dict[str, int | None]:
    try:
        rules = desk_freshness.load_rules(folders.rules)
        families = {family["id"]: family["check_after_days"] for family in rules["families"]}
    except Exception:  # noqa: BLE001 - without the rules the news area states no stale line
        return {family: None for family in desk_news.FAMILY_WORDS}
    return {family: families.get(family) for family in desk_news.FAMILY_WORDS}


def _news(reads: desk_collect.Reads, followed: set[str], now: datetime) -> dict:
    """The news area (desk_news) on the reads of this view; every failure not handled inside it withholds the area."""
    folders = reads.folders
    try:
        news = folders.news
        publishers = news_registry.PUBLISHERS if news is None else news.publishers
        try:
            story_of = {} if news is None else news_views.story_index(news)
        except Exception:  # noqa: BLE001 - the area says story groups could not be read
            story_of = None
        try:
            rules, problem = desk_news.read_rules(), None
        except desk_news.RulesRefused as exc:
            rules, problem = None, str(exc)
        try:  # Read at its module's path when called, so a test can name another file.
            regions, regions_problem = news_region.read_regions(news_region.REGIONS_PATH), None
        except news_region.RegionsRefused as exc:
            regions, regions_problem = None, str(exc)
        events, events_problem = desk_events.summaries_of(folders.events)
        cbs = desk_releases.news_inputs(folders.cbs, regions, now.astimezone(timezone.utc).date())
        inputs = desk_news.NewsInputs(
            reports=reads.pool()["reports"], imported=reads.inbox()["imported"], inbox_sources=reads.inbox()["sources"],
            publisher_sources=None if news is None else reads.publisher_view()["sources"],
            archives=reads.archives(), story_of=story_of, names=news_reports.publisher_names(publishers),
            publishers=publishers, followed=followed, chained={chain["entry"] for chain in _general(reads)},
            rules=rules, rules_problem=problem, regions_problem=regions_problem, check_after=_check_after(folders),
            now=now, events=events, events_problem=events_problem, **cbs)
        return desk_news.news_area(inputs)
    except Exception as exc:  # noqa: BLE001 - the area says it cannot be read; the other areas still render
        return _unreadable_news(exc)


# ---------------------------------------------------------------- follow-ups

class _Subjects:
    """The title, page and marks of a follow-up's subject, from the reads the view already makes."""

    def __init__(self, reads: desk_collect.Reads, records: list[dict]):
        self.reads = reads
        self.notes = {record["note_id"]: record for record in records if record["record_kind"] == "event_note"}
        self.saved_titles = {record["about"]["id"]: record["basis"]["event"]["title"] for record in self.notes.values()}
        self.starts = {}  # The first general chain (by id) that starts from each entry.
        for chain in _general(reads):
            if chain["entry"] is not None:
                self.starts.setdefault(chain["entry"], chain)

    def chain(self, about: dict) -> dict | None:
        found = self.starts.get(about["id"]) if about["kind"] == "event" else None
        return None if found is None else {"id": found["id"], "title": found["title"], "path": found["path"],
                                           "lines": list(found["desk_lines"])}

    def held(self, item_id: str) -> tuple[str, str] | None:
        """The title and content SHA-256 of the entry's latest held version, or None."""
        try:
            view = self.reads.inbox()
            item = next((entry for entry in view["items"] + view["retained"] + view["imported"]
                         if entry["id"] == item_id), None)
            if item is not None:
                return item["title"], inbox_archive.content_sha256(item)
            versions = self.reads.archives().get(item_id.split(":", 1)[0], {}).get(item_id, [])
            return (versions[-1]["title"], versions[-1]["content_sha256"]) if versions else None
        except Exception:  # noqa: BLE001 - the news area reports an inbox that cannot be read
            return None

    def copper(self) -> dict | None:
        try:
            return self.reads.copper()
        except Exception:  # noqa: BLE001 - the status reports copper research that cannot be read
            return None

    def line(self, about: dict) -> dict:
        if about["kind"] == "event":
            held = self.held(about["id"])
            return {"title": held[0] if held else self.saved_titles.get(about["id"]), "path": event_path(about["id"])}
        found = self.copper()
        titles = {(item["kind"], item["id"]): item["title"] for item in (found or {}).get("subjects", [])}
        return {"title": titles.get((about["kind"], about["id"])), "path": _copper_path(about)}

    def marks(self, thread: dict) -> list[str]:
        if thread["about"]["kind"] == "event":
            held, note = self.held(thread["about"]["id"]), self.notes.get(thread["latest_note_id"])
            changed = held is not None and note is not None and note["basis"]["event"]["content_sha256"] != held[1]
            return [CHANGED_MARK] if changed else []
        notes = ((self.copper() or {}).get("notes") or {}).get("items", [])
        latest = next((item for item in notes if item["note_id"] == thread["latest_note_id"]), None)
        return [EARLIER_MARK] if latest is not None and latest["state"] == "earlier_basis" else []


def _group(read, sentence: str) -> dict:
    try:
        return {"state": "ready", "problem": None, "items": read()}
    except Exception as exc:  # noqa: BLE001 - one fixed sentence in place of the group's rows
        return {"state": "unreadable", "problem": sentence.format(error=type(exc).__name__), "items": []}


def _not_available(causes: list[str]) -> list[str]:
    """A copper chain's "Not available" lines by its causes: STATE_WAITING's for a document not on this machine or not
    checked (NOT_HERE), and each reason that is not a document's (NOT_A_DOCUMENT: the target element not in the
    thesis's latest published version, or no published thesis) as its own line."""
    here = any(reason.startswith(head) and reason.endswith(tail) for reason in causes for head, tail in NOT_HERE)
    own = [f"Not available: {fuels_changes.embedded([reason])}" for reason in causes if reason in NOT_A_DOCUMENT]
    return [*([STATE_WAITING["unavailable"]] if here else []), *own] or [CANNOT_VERIFY_WAITING]


def _later_lines(newer_held: list[str], verifies: bool) -> list[str]:
    """The row's line for each later basis a copper chain's member carries (its newer_held, in the member's order, each
    line once): a later acquisition (the engine's superseded), LATER_ACQUISITION_WAITING while every pinned copy it
    rests on verifies, else LATER_ACQUISITION_HELD (never "the pinned copy still verifies"); a newer thesis version,
    STATE_WAITING's thesis_newer line. The copper engine gives no other later basis."""
    lines = []
    for reason in newer_held:
        if reason.startswith(LATER_ACQUISITION[0]) and reason.endswith(LATER_ACQUISITION[1]):
            line = LATER_ACQUISITION_WAITING if verifies else LATER_ACQUISITION_HELD
        elif reason.startswith(desk_collect.THESIS_NEWER):
            line = STATE_WAITING["thesis_newer"]
        else:
            continue
        if line not in lines:
            lines.append(line)
    return lines


def _copper_state_lines(chain: dict) -> list[str]:
    """A copper chain's state lines on its row, from the reading its Analyses member has
    (desk_collect.reasons_by_state), so the row never contradicts the member. One that cannot be verified says so
    first: when its engine state is unavailable, the "Not available" lines of its actual causes (_not_available); when
    it needs revalidation, that line, unless a pinned copy that does not verify is the only cause; else
    CANNOT_VERIFY_WAITING (a record gone or the thesis index differing is never only "its evidence changed"). Each
    pinned copy that does not verify follows as "Cannot be verified: <its cause>", then its evidence change if it has
    one, as a general chain's row does. One whose evidence changed says so. One whose revalidation a later acquisition
    alone explains holds newer data, as its member does, never "Needs revalidation". In these three, every later basis
    the member carries follows the state's own lines (_later_lines, whatever the cause), "the pinned copy still
    verifies" only while every pinned copy verifies: a document of it changed, missing or unreadable, or a pinned copy
    that does not verify, rules it out. Any other says its engine state, as before."""
    state, grouped = desk_collect.reasons_by_state(chain, copper_chain=True)
    if state == "cannot_verify":
        copies = [reason for reason in grouped["cannot_verify"] if desk_collect.a_pinned_copy_cause(reason)]
        causes = [reason for reason in grouped["cannot_verify"] if reason not in copies]
        if chain["state"] == "unavailable":
            lines = _not_available(causes)
        elif chain["state"] == "needs_revalidation":
            lines = [STATE_WAITING["needs_revalidation"]] if causes or not copies else []
        else:
            lines = [CANNOT_VERIFY_WAITING]
        lines += [PINNED_COPY_WAITING.format(cause=fuels_changes.embedded([reason])) for reason in copies]
        lines += [STATE_WAITING["evidence_changed"]] if grouped["evidence_changed"] else []
        # A superseded document whose pinned copy verifies keeps the engine's state here (the others are causes).
        verifies = not copies and all(item["state"] in ("verified", "superseded") for item in chain["documents"])
        return lines + _later_lines(grouped["newer_held"], verifies)
    if state == "evidence_changed":  # Every pinned copy verifies, or the chain could not be verified.
        return [STATE_WAITING["evidence_changed"], *_later_lines(grouped["newer_held"], True)]
    if chain["state"] == "needs_revalidation":  # Not cannot_verify: a superseded document alone explains it.
        return _later_lines(grouped["newer_held"], True)
    return [STATE_WAITING.get(chain["state"], "Not available now")]


def _copper_rows(reads: desk_collect.Reads) -> list[dict]:
    rows = []
    for chain in reads.chains():
        waiting = [APPROVAL_WAITING[chain["approval"]["state"]]] if chain["approval"]["state"] in APPROVAL_WAITING \
            else []
        if chain["state"] != "available":
            waiting += _copper_state_lines(chain)
        if waiting:
            rows.append({"id": chain["id"], "title": chain["title"], "waiting": "; ".join(waiting),
                         "path": "/theses/copper/events"})
    return rows


def _general_rows(reads: desk_collect.Reads, carried: set[str]) -> list[dict]:
    return [{"id": chain["id"], "title": chain["title"] or chain["id"], "waiting": "; ".join(chain["desk_lines"]),
             "path": chain["path"]}
            for chain in reads.general_chains() if chain["desk_lines"] and chain["id"] not in carried]


def _chains(reads: desk_collect.Reads, carried: set[str]) -> dict:
    """The chains group: the copper chains waiting, then the general chains with lines (a chain with none is no row,
    as a copper chain with nothing waiting is none), but not a chain a thread already carries. Each is read apart:
    one that cannot be read leaves the other's rows listed, with a fixed sentence naming it."""
    found, problems, errors = [], [], []
    for read, sentence in ((lambda: _copper_rows(reads), COPPER_CHAINS_NOT_READ),
                           (lambda: _general_rows(reads, carried), GENERAL_NOT_READ)):
        try:
            found.append(read())
        except Exception as exc:  # noqa: BLE001 - this kind's rows only
            problems.append(sentence.format(error=type(exc).__name__))
            errors.append(type(exc).__name__)
    if len(problems) == 2:
        return {"state": "unreadable", "problem": CHAINS_NOT_READ.format(error=errors[0]),
                "items": []}
    return {"state": "ready", "problem": problems[0] if problems else None, "items": [row for rows in found
                                                                                         for row in rows]}


def _hypotheses(folders: DeskFolders, today: date) -> list[dict]:
    rows = []
    if folders.lifecycle is not None:
        rows += [{"id": row["hypothesis_id"], "title": row["headline"], "date": None, "waiting": FROZEN_WAITING,
                  "path": "/hypotheses/" + quote(row["hypothesis_id"], safe="")}
                 for row in lifecycle.hypotheses_listing(folders.lifecycle)["hypotheses"]
                 if row["status"] == lifecycle.FROZEN_NOT_EVALUATED]
    definition = pilot_ledger.load_definition(folders.pilot)
    if definition["status"] == "approved":
        upcoming = next((item for item in definition["statements"]
                         if item["date"] >= today.isoformat() and item["not_held"] is None), None)
        if upcoming is not None:
            waiting = PILOT_WAITING + (f" ({upcoming['note']})" if upcoming["note"] else "")
            rows.append({"id": upcoming["story_id"], "title": f"FOMC pilot: statement of {upcoming['date']}",
                         "date": upcoming["date"], "waiting": waiting, "path": "/hypotheses"})
    return rows


def _threads(reads: desk_collect.Reads, records: list[dict], notes: list[dict], copper_read: bool,
             today: date) -> tuple[dict, dict, list[dict]]:
    """(the open threads, every closing, every thread open or closed)."""
    try:
        every = follow_ups.threads(records, notes, today.isoformat())
        subjects = _Subjects(reads, records)
        open_rows = [{**thread, **subjects.line(thread["about"]), "marks": subjects.marks(thread),
                      "chain": subjects.chain(thread["about"])}
                     for thread in every if thread["state"] == "open"]
        closed_rows = [{**closing, **subjects.line(closing["about"])} for closing in follow_ups.closings(records, notes)]
        if not copper_read:  # Whether a copper follow-up was reopened is in the notes that could not be read.
            closed_rows = [{**row, "reopened": None} if row["closes"]["ledger"] == "copper" else row
                           for row in closed_rows]
    except Exception as exc:  # noqa: BLE001 - the two groups say so; the rest of the Desk renders
        withheld = {"state": "unreadable", "problem": THREADS_NOT_READ.format(error=type(exc).__name__), "items": []}
        return withheld, dict(withheld), []
    return ({"state": "ready", "problem": None if copper_read else COPPER_NOT_READ, "items": open_rows},
            {"state": "ready", "problem": None if copper_read else COPPER_REOPENED, "items": closed_rows}, every)


def _rounds(folders: DeskFolders, now: datetime) -> dict:
    """My tracking's rounds group (fuels_round_view.rounds_group); empty without their folders, and any exception
    from it is the group's one fixed sentence naming the type only."""
    if folders.rounds is None:
        return {"state": "ready", "problem": None, "items": []}
    try:
        return fuels_round_view.rounds_group(folders.rounds, now)
    except Exception as exc:  # noqa: BLE001 - one fixed sentence in place of the group's rows
        return {"state": "unreadable", "problem": ROUNDS_NOT_READ.format(error=type(exc).__name__), "items": []}


def _events(folders: DeskFolders, now: datetime) -> dict:
    """My tracking's group of event follow-ups (event_follow_view.tracking_group); empty without their folders, and any
    exception from it is the group's one fixed sentence naming the type only, with the ledger invalid and no lines."""
    try:
        return event_follow_view.tracking_group(folders.event_follow, now)
    except Exception as exc:  # noqa: BLE001 - one fixed sentence in place of the group's lines
        sentence = EVENTS_NOT_READ.format(error=type(exc).__name__)
        return {"state": "unreadable", "problem": sentence,
                "ledger": {"state": "invalid", "problem": sentence, "latest": None}, "threads": [], "closings": []}


def _follow_ups(reads: desk_collect.Reads, today: date, now: datetime) -> tuple[dict, list[dict]]:
    """The follow-ups area, and every thread (open or closed); the open event threads mark the news items followed."""
    records, ledger = follow_ups.ledger_of(reads.folders.follow_ups)
    try:
        notes, copper_read = reads.copper_notes(), True
    except Exception:  # noqa: BLE001 - the copper ledger refuses or cannot be read: event threads are still listed
        notes, copper_read = [], False
    if ledger["state"] == "valid":
        threads, closed, every = _threads(reads, records, notes, copper_read, today)
    else:
        threads, closed, every = ({"state": "unreadable", "problem": NOT_LISTED, "items": []},
                                  {"state": "unreadable", "problem": NOT_LISTED, "items": []}, [])
    return {"ledger": ledger, "threads": threads, "closed": closed,
            "chains": _chains(reads, {row["chain"]["id"] for row in threads["items"]
                                      if row["chain"] is not None}),
            "hypotheses": _group(lambda: _hypotheses(reads.folders, today), HYPOTHESES_NOT_READ),
            "rounds": _rounds(reads.folders, now), "events": _events(reads.folders, now)}, every


# ---------------------------------------------------------------- data status

def _withheld(family: dict, state: str, problem: str | None, action: dict | None = None) -> dict:
    return {"id": family["id"], "title": family["title"], "state": state, "coverage": None, "held_state": None,
            "archive_problems": [], "note": family["note"], "members": [], "problem": problem,
            "action": action or ACTIONS[family["id"]]}


def _member(found: dict, rule: dict, today: date) -> dict:
    """member_status, after the one ruling of this view: a member whose family limits the age of its data, but whose
    data date cannot be read, says so and carries no date."""
    if found["held"] and rule["data_within_days"] is not None:
        try:
            date.fromisoformat(found["data_through"])
        except (TypeError, ValueError):
            found = {**found, "data_through": None, "note": NO_DATE}
    return desk_freshness.member_status(found, rule, today)


def _family(family: dict, rules: dict, reads: desk_collect.Reads, today: date) -> dict:
    ident = family["id"]
    if ident == "publisher-feeds" and reads.folders.news is None:
        return _withheld(family, "not_enabled", None, NOT_ENABLED)
    try:
        members = [_member(found, desk_freshness.rule_for(rules, ident, found["id"]), today)
                   for found in getattr(desk_collect, COLLECTORS[ident])(reads)]
        if ident == "analyses":
            members = [{**member, "note": NO_NEWER} if member["state"] == "current" and member["note"] is None
                       else member for member in members]
        return {**desk_freshness.family_summary(family, members), "problem": None, "action": ACTIONS[ident]}
    except Exception as exc:  # noqa: BLE001 - what the collector did not handle per read: this family only is withheld
        return _withheld(family, "cannot_read", type(exc).__name__)


def _status(reads: desk_collect.Reads, today: date) -> dict:
    try:
        rules = desk_freshness.load_rules(reads.folders.rules)
    except desk_freshness.RulesRefused as exc:
        return {"rules": {"version": None, "sha256": None},
                "families": [_withheld({"id": ident, "title": ident, "note": None}, "cannot_read", type(exc).__name__)
                             for ident in desk_freshness.FAMILY_IDS]}
    return {"rules": {"version": rules["freshness_version"], "sha256": desk_freshness.rules_digest(rules)},
            "families": [_family(family, rules, reads, today) for family in rules["families"]]}


# ---------------------------------------------------------------- the reply

def _contact_problem(contact: str) -> str | None:
    """Why every refresh would refuse this contact, in words that never repeat it; None when it is usable. The rule is
    the Event Inbox's own (event_inbox.CONTACT)."""
    if event_inbox.CONTACT.fullmatch(contact):
        return None
    if "\n" in contact or "\r" in contact:
        return "it runs over more than one line"
    if len(contact) > 200:
        return "it is longer than 200 characters"
    return "it has characters that are not printable ASCII"


def _contact(contact_reader) -> dict:
    """Whether the feed contact is set, usable and where it was found; the value itself goes nowhere."""
    contact, origin = contact_reader()
    if not contact:
        return {"state": "not_set", "origin": None, "problem": None}
    problem = _contact_problem(contact)
    return {"state": "set" if problem is None else "unusable", "origin": origin, "problem": problem}


def view(folders: DeskFolders, clock, contact_reader) -> dict:
    """The Desk (see the module docstring). ``clock`` is the server's; today is its UTC date. Reads only."""
    now = clock()
    today = now.astimezone(timezone.utc).date()
    reads = desk_collect.Reads(folders, clock)
    area, threads = _follow_ups(reads, today, now)
    # "Following" while an open follow-up exists (spec 4.2): after a closing, Follow is offered again.
    followed = {thread["about"]["id"] for thread in threads
                if thread["about"]["kind"] == "event" and thread["state"] == "open"}
    return {"view_version": VIEW_VERSION, "provider_called": False, "today": today.isoformat(),
            "contact": _contact(contact_reader), "news": _news(reads, followed, now), "follow_ups": area,
            "status": _status(reads, today)}
