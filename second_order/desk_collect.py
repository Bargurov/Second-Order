"""The Desk's data-status collectors (desk-view-0.3) and the reads the Desk shares.

One collector per freshness family (desk_freshness.FAMILY_IDS) turns what an existing reader already returns into the
facts desk_freshness.member_status reads: each member's id and title, whether its retained file verifies, whether it is
held (and why not), when this machine last obtained it, the date its data covers, its publication, edition and period
dates, whether newer data is held (in words, only with a retained basis), whether a general or a copper chain's
evidence changed (in words; null for every other member) and the page that holds it. Members:

- official-feeds: the five Event Inbox sources; publisher-feeds: each refreshable publisher of the News desk. A source
  with no successful result is not held: contact_not_set (its last attempt was not_requested), never_requested (no
  record), last_request_failed (the attempt failed) or unreadable (the record cannot be read). Data through: the newest
  publication its current entries state, read as the Events home reads its rows (news_reports.report_time: a stated
  instant's UTC day, else a stated date not later than the first sighting); data_basis is "date_only" when that day is
  stated without a time (the WTO's), and null otherwise and on every other member. Each feed also carries when its last
  attempt started and its archive's state and problem: the record and the version history are facts apart (every other
  member has neither).
- treasury-yields: each bound series of the newest H.15 snapshot in the research store (requested: the package's receipt
  time; data through: the last classified date). No store, or no snapshot, has no member.
- fuel-prices: the five series of the latest fuels snapshot (requested: its retrieval time; data through: the series'
  latest observation).
- sector-data: the latest edition of each series among the metals and thesis sources that is not a company's annual
  report (a series named "-10k").
- company-reports: fcx-periodic (the latest 10-K or 10-Q by period end), fcx-releases (the latest news release) and the
  latest annual report of each other company among the thesis sources.
- analyses: the fuels note, the copper thesis, each copper event chain (chain:<id>), each general chain
  (general-chain:<id>; its reasons are chain_view's, by the state each gives: cannot_verify reasons are its note,
  evidence_changed reasons its evidence_changed and newer_held reasons its newer_held, each carried apart from the
  others, so a chain whose evidence changed is Evidence changed, never Cannot be verified or Newer data is held, unless
  it also cannot be verified) and each comparison.
  Evidence that does not verify (a document changed, missing or unreadable, a passage not found where cited, a record
  or passage gone, the thesis version differing from its index or not published, a target element to revalidate)
  cannot be verified, and only those causes are its note. A copper chain makes the same three distinctions by the
  copper engine's own reasons (reasons_by_state, which its Desk row reads too): a register event or passage it pinned
  that now holds other content is Evidence changed, carried apart from the causes of one that also cannot be verified,
  as a general chain's is. Newer data is held only with a retained later basis: the fuels note's snapshot is not the
  latest; a verified FCX document is dated after the thesis version was published; the thesis's, a chain's or a
  comparison's document now has a later acquisition (superseded), a record a comparison pinned changed (its released
  mapping, LATER_STATES) or the thesis has a newer version than a copper chain was pinned on (thesis_newer); or a
  copper chain's approval was given on an earlier basis. A copper chain's or a comparison's later acquisition is newer
  data held only while its pinned copy still verifies, by the served verification of the latest version's documents
  (a copper chain's history basis_documents, a comparison's own basis_documents in the copper research reply); a
  pinned copy missing, changed or not checked is a cause (PINNED_COPY). A later basis of a member that cannot be
  verified, or whose evidence changed, is still newer data held, carried apart.

Reads makes each underlying read once per view and gives its value, or the exception it raised, to every caller. A
collector that combines several reads handles each on its own: what one read cannot give becomes a member that is not
held ("unreadable"), and the members from the other reads are still listed, so one failed read never withholds another
family's lines or a whole family. Nothing here fetches, writes or calls a model, and no fact says a retained copy is the
publisher's latest.
"""
from datetime import datetime, timezone
import re

from . import (chain_view, company_research_view, copper_research_view, event_chain_evidence, event_chain_view, event_inbox,
               fuels_changes, fuels_snapshots, fuels_view, inbox_archive, lifecycle, metals_view, news_feeds,
               news_registry, news_reports, research_notes, research_readiness, thesis_schema, thesis_sources,
               user_news)
from .event_chain_schema import THESIS

FACT_KEYS = ("id", "title", "file", "held", "not_held_reason", "requested_at", "attempted_at", "data_through",
             "data_basis", "published", "edition_date", "period_end", "newer_held", "evidence_changed", "note", "path",
             "archive")
NOT_HELD = {"never_refreshed": "never_requested", "unreadable": "unreadable", "not_requested": "contact_not_set",
            "failed": "last_request_failed"}
PERIODIC = ("10-K", "10-Q")
COMPANY_SERIES = re.compile(r".+-10k")  # A company's annual reports on Form 10-K, as the thesis's sources name them.
UNVERIFIED_DOCUMENTS = ("changed", "missing", "unreadable")
NOT_FOUND = "is not found where it is cited"  # event_chain_evidence.compare's reason for such a passage.
NO_PUBLISHED_THESIS = "The thesis has no published version"  # event_chain_evidence.compare's literal (unavailable).
THESIS_NEWER = "The thesis has a newer published version"  # How event_chain_evidence.compare's thesis_newer opens.
TARGET_TO_REVALIDATE = event_chain_evidence.TARGET_REASONS["needs_revalidation"][1]
# Reasons of evidence_changed that name a lost record or a broken index, not a retained later basis, as (head, tail).
NOT_A_LATER_BASIS = (*(tuple(event_chain_evidence.ITEM_REASONS[key].split("{ref}"))
                       for key in (("event", "gone"), ("passage", "gone"))),
                     (event_chain_evidence.THESIS_INDEX_REASON, ""))
# The reasons of a pinned document that does not verify (changed, missing, unreadable), as (head, tail).
UNVERIFIED_REASONS = tuple(tuple(event_chain_evidence.DOCUMENT_REASONS[state].split("{ref}"))
                           for state in UNVERIFIED_DOCUMENTS)
TARGET_UNAVAILABLE = tuple(event_chain_evidence.TARGET_REASONS[state][1] for state in ("unavailable", "missing"))
# A copper chain's reasons that a register event or passage it pinned now holds other content, as (head, tail): an
# evidence change, the Desk state Evidence changed (a comparison's changed record stays a later basis, LATER_STATES).
EVIDENCE_CHANGES = tuple(tuple(event_chain_evidence.ITEM_REASONS[key].split("{ref}"))
                         for key in (("event", "changed"), ("passage", "changed")))
# A copper chain's or a comparison's document that the engine calls superseded, whose pinned copy does not verify by
# the served verification (verify_pinned through the pinned acquisition: event_chain_view's
# history.versions[].basis_documents, copper_research_view's comparisons[].basis_documents), by that copy's state: a
# cause, the later acquisition carried apart. "unchecked": that verification is not there to read, so the copy is not
# taken as verified (fail-closed).
PINNED_COPY = {"missing": "The pinned copy of the document {ref} is not on this machine, or its pinned acquisition "
                          "record is not",
               "changed": "The pinned copy of the document {ref} differs from its pinned acquisition record",
               "unchecked": "The pinned copy of the document {ref} could not be checked"}
PINNED_COPY_REASONS = tuple(tuple(text.split("{ref}")) for text in PINNED_COPY.values())
# Engine states whose reasons left are later bases, newer data held: a comparison's changed record (its released
# mapping) and a copper chain's newer thesis version. A copper chain's changed record is an evidence change instead.
LATER_STATES = ("evidence_changed", "thesis_newer")
EARLIER_APPROVAL = "its approval was given on an earlier basis"
PERIODIC_TITLE, RELEASES_TITLE = "FCX periodic report (10-K or 10-Q)", "FCX news releases"


def facts(ident: str, title: str | None, **values) -> dict:
    """A member's facts: every key member_status reads, verified and held unless stated otherwise."""
    found = dict.fromkeys(FACT_KEYS)
    found.update(id=ident, title=title, file="verified", held=True)
    found.update(values)
    return found


def not_held(ident: str, title: str | None, reason: str) -> dict:
    return facts(ident, title, file="not_applicable", held=False, not_held_reason=reason)


def _members(read, ident: str, title: str) -> list[dict]:
    """The members one read gives, or one member that is not held because that read failed."""
    try:
        return read()
    except Exception:  # noqa: BLE001 - this read's members only; the collector's other reads are still listed
        return [not_held(ident, title, "unreadable")]


# ---------------------------------------------------------------- the shared reads

def _archives(inbox) -> dict:
    """{source key: {entry id: its archived versions}}; an archive that cannot be read holds none here."""
    found = {}
    for key, source in event_inbox.SOURCES.items():
        state, archive, _ = inbox_archive.read_archive(
            inbox, key, source.feed_url, lambda link, source=source: event_inbox.is_official(link, source))
        found[key] = {entry["id"]: entry["versions"] for entry in archive["entries"]} if state == "ok" else {}
    return found


def _thesis(theses) -> tuple[dict, dict]:
    published = event_chain_evidence.latest_published(theses)
    if published is None:
        raise LookupError("The copper thesis has no published version")
    return published, thesis_schema.load_version(THESIS, published["version"], theses)


def _fcx(copper) -> list[dict]:
    """The FCX documents of the research's sources list, each with its verification state."""
    return [{**source, "state": company_research_view.verify(source, copper.research, copper.company_sources)["state"]}
            for source in company_research_view.load_sources(copper.research)]


class Reads:
    """The reads the Desk shares, each made at most once per view (see the module docstring)."""

    def __init__(self, folders, clock):
        self.folders, self.clock = folders, clock
        self._kept: dict[str, tuple[bool, object]] = {}

    def _once(self, name: str, read):
        if name not in self._kept:
            try:
                self._kept[name] = (True, read())
            except Exception as exc:  # noqa: BLE001 - kept, and raised again to each caller, whose wrapper reports it
                self._kept[name] = (False, exc)
        ok, value = self._kept[name]
        if not ok:
            raise value
        return value

    def inbox(self) -> dict:
        return self._once("inbox", lambda: event_inbox.inbox_view(self.folders.inbox))

    def publisher_view(self) -> dict | None:
        """news_feeds.feed_view of the refreshable publishers; None when this Desk was given no news folders."""
        news = self.folders.news
        return self._once("publisher-view", lambda: None if news is None else news_feeds.feed_view(
            news.feeds, news_feeds.refreshable(news.publishers)))

    def pool(self) -> dict:
        """news_reports.assemble over the inbox view and the publisher view read once. Without news folders the
        publisher view is empty and only the registry's official sources are held."""
        news = self.folders.news
        if news is None:
            held = {key: publisher for key, publisher in news_registry.PUBLISHERS.items()
                    if key in event_inbox.SOURCES}
        else:
            held = news.publishers
        return self._once("pool", lambda: news_reports.assemble(
            self.inbox(), self.publisher_view() or {"sources": [], "items": [], "retained": []}, held))

    def archives(self) -> dict:
        return self._once("archives", lambda: _archives(self.folders.inbox))

    def copper_notes(self) -> list[dict]:
        return self._once("copper-notes", lambda: research_notes.history(self.folders.copper_notes))

    def copper(self) -> dict:
        return self._once("copper", lambda: copper_research_view.view(self.folders.copper, self.folders.copper_notes,
                                                                      self.clock))

    def chains(self) -> list[dict]:
        return self._once("chains", lambda: event_chain_view.view(self.folders.copper)["chains"])

    def general_chains(self) -> list[dict]:
        """chain_view.summaries of the general chains; none when this Desk was given no chain folders."""
        return self._once("general-chains", lambda: [] if self.folders.chains is None
                          else chain_view.summaries(self.folders.chains))

    def fuels(self) -> dict:
        return self._once("fuels", lambda: fuels_view.view(self.folders.fuels_content, self.folders.fuels_snapshots))

    def thesis(self) -> tuple[dict, dict]:
        return self._once("thesis", lambda: _thesis(self.folders.copper.theses))

    def fcx(self) -> list[dict]:
        return self._once("fcx", lambda: _fcx(self.folders.copper))


# ---------------------------------------------------------------- feeds

def _newest(items: list[dict], feed: event_inbox.Source) -> tuple[str | None, str | None]:
    """(the newest publication day a feed's current entries state, its basis): read as the home reads a row
    (news_reports.report_time), a stated instant gives its UTC day and a stated date not later than the first sighting
    gives that day, "date_only"; an entry with neither is not counted. On one day an instant wins."""
    found = []
    for item in items:
        published = user_news.published(item["feed_timestamp"], feed)
        at, basis = news_reports.report_time(published, item["first_seen_at"])
        if basis == "published":
            found.append((datetime.fromisoformat(at).astimezone(timezone.utc).date().isoformat(), True))
        elif basis == "dated":
            found.append((news_reports.stated_day(published), False))
    if not found:
        return None, None
    day, timed = max(found)
    return day, None if timed else "date_only"


def _feed(source: dict, items: list[dict], feed: event_inbox.Source | None = None) -> dict:
    """A feed member from its source as inbox_view and news_feeds.feed_view serve it (``feed``, its registered source,
    is read once it has a successful result), with when its last attempt started and its archive's state and problem:
    the record and the version history are facts apart."""
    success = source["last_success"]
    apart = {"attempted_at": (source["last_attempt"] or {}).get("started_at"),
             "archive": {"state": source["archive"]["state"], "problem": source["archive"]["problem"]}}
    if success is None:
        return {**not_held(source["key"], source["label"], NOT_HELD.get(source["state"], "unreadable")), **apart}
    newest, basis = _newest([item for item in items if item["source"] == source["key"]], feed)
    return facts(source["key"], source["label"], requested_at=success["retrieved_at"], data_through=newest,
                 data_basis=basis, **apart)


def official_feeds(reads: Reads) -> list[dict]:
    view = reads.inbox()
    return [_feed(source, view["items"], event_inbox.SOURCES[source["key"]]) for source in view["sources"]]


def publisher_feeds(reads: Reads) -> list[dict]:
    view = reads.publisher_view()
    feeds = {publisher.feed.key: publisher.feed for publisher in news_feeds.refreshable(reads.folders.news.publishers)}
    return [_feed(source, view["items"], feeds[source["key"]]) for source in view["sources"]]


# ---------------------------------------------------------------- prices

def treasury_yields(reads: Reads) -> list[dict]:
    if reads.folders.lifecycle is None:
        return []
    snapshots = lifecycle.baselines(reads.folders.lifecycle)["snapshots"]
    if not snapshots:
        return []
    newest = max(snapshots, key=lambda item: (datetime.fromisoformat(item["package"]["received_at"]),
                                              item["snapshot_id"]))
    return [facts(series, research_readiness.LABELS.get(entry["observable_id"], series),
                  requested_at=newest["package"]["received_at"], data_through=entry["classified_through"])
            for series, entry in sorted(newest["coverage"].items())]


def fuel_prices(reads: Reads) -> list[dict]:
    page = reads.fuels()
    snapshot = page["snapshot"]
    found = []
    for row in page["series"]:
        ident, title = row["role"], row["label"]
        if snapshot["state"] == "missing":
            found.append(not_held(ident, title, "never_requested"))
        elif snapshot["state"] != "verified":  # A retained snapshot no longer matches its hash: every value withheld.
            found.append(facts(ident, title, file="changed"))
        elif row["state"] in ("refused", "missing"):
            found.append(not_held(ident, title, "last_request_failed" if row["state"] == "refused"
                                  else "never_requested"))
        else:
            found.append(facts(ident, title, requested_at=snapshot["retrieved_at"],
                               data_through=(row["latest"] or {}).get("date")))
    return found


# ---------------------------------------------------------------- editions and company documents

def _company(entry: dict) -> bool:
    return COMPANY_SERIES.fullmatch(entry["series"]) is not None


def _latest_editions(entries) -> list[tuple[dict, object]]:
    """The latest edition of each series by edition date, the first listed winning a tie, each with its root."""
    latest: dict[str, tuple[dict, object]] = {}
    for entry, root in entries:
        kept = latest.get(entry["series"])
        if kept is None or entry["edition_date"] > kept[0]["edition_date"]:
            latest[entry["series"]] = (entry, root)
    return list(latest.values())


def _edition(entry: dict, root, title: str) -> dict:
    state, _ = thesis_sources.verify(entry, root)
    return facts(entry["series"], title, file=state["state"], requested_at=entry["retrieved_at"],
                 edition_date=entry["edition_date"])


def sector_data(reads: Reads) -> list[dict]:
    """The latest editions; the metals sources and the thesis's sources are read apart, so either is listed when the
    other cannot be read."""
    copper = reads.folders.copper
    entries, unread = [], []
    try:
        entries += [(entry, copper.metals_sources) for entry in metals_view.load_sources(copper.metals)]
    except Exception:  # noqa: BLE001 - the thesis's editions are still listed
        unread.append(not_held("metals-sources", "The metals sources", "unreadable"))
    listed = {entry["id"] for entry, _ in entries}
    try:
        entries += [(entry, copper.thesis_sources) for entry in reads.thesis()[1]["sources"]
                    if entry["id"] not in listed]
    except Exception:  # noqa: BLE001 - the metals editions are still listed
        unread.append(not_held("thesis-sources", "The copper thesis's sources", "unreadable"))
    return [_edition(entry, root, entry["title"])
            for entry, root in _latest_editions(pair for pair in entries if not _company(pair[0]))] + unread


def _fcx_members(documents: list[dict]) -> list[dict]:
    found = []
    periodic = [item for item in documents if item["form"] in PERIODIC]
    if periodic:
        latest = max(periodic, key=lambda item: item["period_end"])
        found.append(facts("fcx-periodic", PERIODIC_TITLE, file=latest["state"], requested_at=latest["retrieved_at"],
                           data_through=latest["period_end"], period_end=latest["period_end"],
                           published=latest["date"]))
    releases = [item for item in documents if item["form"] not in PERIODIC]
    if releases:
        latest = max(releases, key=lambda item: item["date"])
        found.append(facts("fcx-releases", RELEASES_TITLE, file=latest["state"], requested_at=latest["retrieved_at"],
                           data_through=latest["period_end"], published=latest["date"]))
    return found


def _other_companies(reads: Reads, fcx: set[str]) -> list[dict]:
    copper = reads.folders.copper
    others = [(entry, copper.thesis_sources) for entry in reads.thesis()[1]["sources"]
              if _company(entry) and entry["publisher"] not in fcx]
    return [_edition(entry, root, f"{entry['publisher']} annual report") for entry, root in _latest_editions(others)]


def company_reports(reads: Reads) -> list[dict]:
    """FCX's documents and the other companies' annual reports, read apart: either is listed when the other cannot be
    read. Without FCX's own list, no thesis series can be told to be FCX's, so none is left out of the others."""
    try:
        documents = reads.fcx()
        found = _fcx_members(documents)
    except Exception:  # noqa: BLE001 - the other companies are still listed
        documents = []
        found = [not_held("fcx-periodic", PERIODIC_TITLE, "unreadable"),
                 not_held("fcx-releases", RELEASES_TITLE, "unreadable")]
    fcx = {item["issuer"].split(" (")[0] for item in documents}
    return found + _members(lambda: _other_companies(reads, fcx), "other-companies", "Other companies' annual reports")


# ---------------------------------------------------------------- analyses

def _not_a_later_basis(reason: str) -> bool:
    return any(reason.startswith(head) and reason.endswith(tail) for head, tail in NOT_A_LATER_BASIS)


def _a_cause(reason: str) -> bool:
    """Whether a reason is why the evidence cannot be verified: a passage not found where it is cited, a target element
    to revalidate or not available, a document changed, missing or unreadable, a record or passage gone, the thesis
    version differing from its index, or a thesis with no published version. Every other reason is a retained later
    basis or a copper chain's evidence change (reasons_by_state): a later acquisition, a changed record or a newer
    thesis version."""
    return NOT_FOUND in reason or reason == TARGET_TO_REVALIDATE or reason in TARGET_UNAVAILABLE \
        or reason == NO_PUBLISHED_THESIS or _not_a_later_basis(reason) \
        or any(reason.startswith(head) and reason.endswith(tail) for head, tail in UNVERIFIED_REASONS)


def _an_evidence_change(reason: str) -> bool:
    return any(reason.startswith(head) and reason.endswith(tail) for head, tail in EVIDENCE_CHANGES)


def a_pinned_copy_cause(reason: str) -> bool:
    """Whether a cause is a pinned copy that does not verify (PINNED_COPY), as a copper chain's Desk row names it."""
    return any(reason.startswith(head) and reason.endswith(tail) for head, tail in PINNED_COPY_REASONS)


def _served_basis(item: dict, copper_chain: bool) -> list[dict] | None:
    """The served verification of the latest version's documents, None when it is not served: a copper chain's latest
    version's basis_documents (the history version in state "latest", else the last; the history's own state is not
    read: an invalid history concerns the owner records, and its versions are still served), or a comparison's own
    basis_documents (copper_research_view)."""
    if not copper_chain:
        return item.get("basis_documents")
    versions = (item.get("history") or {}).get("versions") or []
    latest = next((version for version in versions if version["state"] == "latest"), versions[-1] if versions else {})
    return latest.get("basis_documents")


def _pinned_copies(item: dict, basis: list[dict] | None) -> dict[str, str]:
    """{ref: its pinned copy's state} for each document of a copper chain or a comparison that the engine calls
    superseded, from ``basis``, the served verification of its documents (_served_basis): "verified", "changed" or
    "missing", or "unchecked" when none is served, it holds no state for that ref, or a state no verification gives
    (fail-closed: a missing verification is never a valid one)."""
    checked = {document["ref"]: document["state"] for document in basis or []}
    found = {}
    for document in item["documents"]:
        if document["state"] == "superseded":
            state = checked.get(document["ref"])
            found[document["ref"]] = state if state in ("verified", "changed", "missing") else "unchecked"
    return found


def _unverified(item: dict, documents: list[dict], causes: list[str]) -> bool:
    """Fail-closed: the item is unavailable, a reason is a cause, a document (by its effective state, reasons_by_state)
    does not verify, or a revalidation is not explained by a later acquisition alone."""
    superseded = any(document["state"] == "superseded" for document in documents)
    unverified = (*UNVERIFIED_DOCUMENTS, *PINNED_COPY)  # A document, or a superseded one's pinned copy, that fails.
    return item["state"] == "unavailable" or bool(causes) \
        or any(document["state"] in unverified for document in documents) \
        or (item["state"] == "needs_revalidation" and not superseded)


def reasons_by_state(item: dict, copper_chain: bool) -> tuple[str | None, dict[str, list[str]]]:
    """A copper chain's or a comparison's reasons by the Desk state each gives, in the engine's order, and the state
    they give it. cannot_verify: the causes (_a_cause); evidence_changed: for a copper chain only, a register event or
    passage it pinned that now holds other content (EVIDENCE_CHANGES); newer_held: every other reason, a retained later
    basis. A superseded document is a later acquisition alone while its pinned copy still verifies (_pinned_copies, by
    the served verification, _served_basis); one whose pinned copy does not is a cause too (PINNED_COPY, after the
    engine's causes) and takes that copy's state as its effective state, while the engine's superseded reason stays in
    newer_held, the later acquisition carried apart. The state is cannot_verify while the evidence does not verify
    (_unverified, on the effective states), else evidence_changed with an evidence change, else None (_analysis reads a
    later basis or the approval). A copper chain's Analyses member and its Desk row (desk_view) both read it, so the
    two never disagree."""
    reasons = item["reasons"]
    copies = _pinned_copies(item, _served_basis(item, copper_chain))
    failing = {ref: state for ref, state in copies.items() if state != "verified"}
    causes = [reason for reason in reasons if _a_cause(reason)]
    causes += [PINNED_COPY[state].format(ref=ref) for ref, state in failing.items()]
    changes = [reason for reason in reasons if copper_chain and _an_evidence_change(reason)]
    later = [reason for reason in reasons if not _a_cause(reason) and reason not in changes]
    documents = [{**document, "state": failing[document["ref"]]} if document["ref"] in failing else document
                 for document in item["documents"]]
    state = "cannot_verify" if _unverified(item, documents, causes) else "evidence_changed" if changes else None
    return state, {"cannot_verify": causes, "evidence_changed": changes, "newer_held": later}


def _reasons(item: dict) -> str | None:
    return "; ".join(item["reasons"]) or None


def _newer_snapshot(reads: Reads, noted: str | None, latest: dict) -> str | None:
    """A later snapshot is newer data only when its observations differ from the note's snapshot's: new or revised
    prices. A later retrieval of the same data is not. A snapshot set that does not verify keeps the plain wording."""
    plain = f"a fuels snapshot retrieved on {latest['retrieved_on']} is newer than the one this note was written for"
    loaded = fuels_snapshots.load_all(reads.folders.fuels_snapshots)
    held = {snapshot["snapshot_id"]: snapshot for snapshot in loaded["snapshots"]}
    if loaded["state"] != "verified" or noted not in held or latest["id"] not in held:
        return plain
    change = fuels_changes.compare_snapshots(held[noted], held[latest["id"]])
    if change["case"] not in ("new", "revised", "new_and_revised"):
        return None
    lines = fuels_changes.embedded(fuels_changes.lines(change, "note"))
    return f"a fuels snapshot retrieved on {latest['retrieved_on']} holds {lines}"


def _fuels_note(reads: Reads) -> list[dict]:
    page = reads.fuels()
    note, latest = page["note"], page["snapshot"]
    if note["state"] == "none":
        return []
    newer = None
    if latest["id"] is not None and note["snapshot_id"] != latest["id"]:
        newer = _newer_snapshot(reads, note["snapshot_id"], latest)
    unbound = note["state"] == "unbound"
    return [facts("fuels-note", f"Fuels note {note['number']}", file="missing" if unbound else "verified",
                  published=note["written_on"], data_through=note["observation_date"], newer_held=newer,
                  note=note["problem"] if unbound else None, path="/fuels")]


def _thesis_member(reads: Reads) -> dict:
    published, _ = reads.thesis()
    subject = next(item for item in reads.copper()["subjects"] if item["kind"] == "thesis")
    later = sorted((item for item in reads.fcx() if item["state"] == "verified"
                    and item["date"] > published["published_on"]), key=lambda item: item["date"], reverse=True)
    newer = None
    if later:
        count = f"{len(later)} FCX documents are" if len(later) > 1 else "1 FCX document is"
        newer = (f"{count} dated after version {published['version']} was published on {published['published_on']} ("
                 + ", ".join(f"the {item['form']} dated {item['date']}" for item in later) + ")")
    # A source changed, missing or unreadable is a cause. A source entry that records a later acquisition is a later
    # basis, as it is for a chain or comparison: newer data held, beside the later FCX documents.
    causes = [reason for reason in subject["reasons"] if _a_cause(reason)]
    basis = [*([newer] if newer else []), *(reason for reason in subject["reasons"] if not _a_cause(reason))]
    return facts(f"thesis:{THESIS}", subject["title"], file="changed" if causes else "verified",
                 published=published["published_on"], newer_held="; ".join(basis) or None,
                 note="; ".join(causes) or None, path="/theses/copper")


def _analysis(ident: str, item: dict, path: str, approval: str | None = None) -> dict:
    """A copper chain (``chain:<id>``) or a comparison, by reasons_by_state: Cannot be verified while its evidence does
    not verify (fail-closed: a revalidation not explained by a later acquisition alone counts as such), with only its
    causes in the note, which the state's sentence names. For a copper chain only, a register event or passage it
    pinned that now holds other content is Evidence changed (file verified, no note), its reasons embedded as clauses
    in evidence_changed as a general chain's are; one that also cannot be verified carries them apart. For both, a
    later acquisition is newer data held only while the pinned copy still verifies by the served verification
    (_served_basis); a pinned copy that does not, or whose verification is not served, is a cause (reasons_by_state).
    Newer data held only with a retained later basis, carried apart in every state. A comparison's changed record stays
    a later basis (LATER_STATES); the thesis member is not read here."""
    state, grouped = reasons_by_state(item, ident.startswith("chain:"))
    # Read only with no Desk state below, where every superseded document's pinned copy verifies (reasons_by_state).
    superseded = any(document["state"] == "superseded" for document in item["documents"])
    newer = None
    if state is not None:  # Each later basis carried apart, never named as a cause or as the evidence change.
        newer = "; ".join(grouped["newer_held"]) or None
    elif superseded or item["state"] in LATER_STATES:
        newer = _reasons(item)  # Every reason is a later basis (superseded, a comparison's record, thesis_newer).
    elif approval == "approved_earlier_basis":
        newer = EARLIER_APPROVAL
    unverified = state == "cannot_verify"
    return facts(ident, item["title"], file="changed" if unverified else "verified", published=item["published_on"],
                 newer_held=newer, evidence_changed=fuels_changes.embedded(grouped["evidence_changed"]) or None,
                 note=("; ".join(grouped["cannot_verify"]) or None) if unverified else None, path=path)


def _general_chain(chain: dict) -> dict:
    """A general chain's member, from chain_view's own reasons by state (not _analysis, which classifies the copper
    chains' sentences), each state's reasons carried apart. Only the cannot_verify reasons are causes: they alone make
    the note and the file "changed". A chain whose evidence changed was checked, and its evidence differs from what was
    approved: its reasons are evidence_changed, the fact of its own state (desk_freshness), never a cause and never
    newer data held; a chain that also cannot be verified is Cannot be verified, its evidence change carried apart.
    Newer data held is carried apart in every state. Each reason is embedded as a clause (price lines are sentences of
    their own)."""
    grouped = chain["reasons_by_state"]
    note = fuels_changes.embedded(grouped["cannot_verify"]) or None
    return facts(f"general-chain:{chain['id']}", chain["title"] or chain["id"],
                 file="changed" if note else "verified", published=chain["published_on"],
                 newer_held=fuels_changes.embedded(grouped["newer_held"]) or None,
                 evidence_changed=fuels_changes.embedded(grouped["evidence_changed"]) or None, note=note,
                 path=chain["path"])


def analyses(reads: Reads) -> list[dict]:
    """Each analysis read apart: a read that fails gives one member that is not held, and the others are listed."""
    return [
        *_members(lambda: _fuels_note(reads), "fuels-note", "Fuels note"),
        *_members(lambda: [_thesis_member(reads)], f"thesis:{THESIS}", "Copper thesis"),
        *_members(lambda: [_analysis(f"chain:{chain['id']}", chain, "/theses/copper/events",
                                     chain["approval"]["state"]) for chain in reads.chains()],
                  "chains", "Event chains"),
        *_members(lambda: [_general_chain(chain) for chain in reads.general_chains()],
                  "general-chains", "General event chains"),
        *_members(lambda: [_analysis(f"comparison:{item['id']}", item, f"/copper/comparisons/{item['id']}")
                           for item in reads.copper()["comparisons"]], "comparisons", "Publication comparisons")]
