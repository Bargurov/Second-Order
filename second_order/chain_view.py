"""General chains as served (chain-view-0.1), the Chains index (chains-index-0.1), the event page's chain block
(entry-chains-0.1), the binding a save is checked against (current), the one approval rule and the Desk summaries.

One read (_Read) loads the general chains once (chain_schema: from each chain's own files and pin; a chain whose files
fail is refused alone, and no fuels or metals content is read at load) and fills each snapshot's figures once. A chain's
own reads (_Chain) are made once per reply: its horizon (a pinned register period it cannot count from refuses that
chain alone, with 500), what is held now (chain_compare.held_now, where every check against the content is made: a
changed cited line is evidence_changed, and content that cannot be read makes each chain citing it cannot_verify, each
link showing what it shows for an item it cannot read) and its state, its owner records (chain_records.history: a
history that cannot be verified is shown as invalid with its reason and no records, never repaired, and the read goes
on), the approval rule (approval_of), the three bases (chain_basis) and "Since your reading". The bases stay apart: the
pinned basis (the approved one while the current approval names the version), the basis the latest reading saw, and
what is held now. Then, on a computed link, is filled from the snapshot the latest reading saw, or the pinned one before
a reading; Now from the latest verified snapshot; a snapshot no longer held withholds its side, never moves it to
another. The copper chains are listed from event_chain_view, read only; copper records that cannot be read leave the
general chains listed. Reads only: nothing here writes, fetches or calls a model.
"""
from pathlib import Path

from . import (chain_basis, chain_compare, chain_figures, chain_pin, chain_records, chain_schema, chain_served,
               event_chain_text, event_chain_view, fuels_changes, fuels_snapshots, fuels_view, store)
from .chain_pin import ChainFolders
from .chain_records import ChainCurrent
from .chain_refs import Refs
from .event_chain_evidence import Folders
from .event_chain_records import RecordRefused
from .event_chain_schema import ChainRefused
from .fuels_sources import FuelsRefused
from .metals_research import ResearchRefused
from .thesis_rules import ThesisRefused
from .thesis_sections import shown as figure_shown

VIEW_VERSION = "chain-view-0.1"
INDEX_VERSION = "chains-index-0.1"
ENTRY_VERSION = "entry-chains-0.1"
COPPER_PATH = "/theses/copper/events"
DESK_LINES = {"awaiting_review": "chain awaiting your review", "evidence_changed": "the chain's evidence changed",
              "cannot_verify": "the chain cannot be verified now"}
WATCHED_LINE = "{n} new {entries} from {label} since {since}"
ENTRY_LINE = "the entry changed since {since}"  # A later or differing version of the entry the chain starts from.
SINCE = {"reading": "your reading", "pin": "the chain was pinned"}  # As fuels_changes.desk_lines words them.
APPROVABLE = ("available", "newer_held")
NO_CHAIN = "No general chain has this id"
NO_COPPER = "No copper folders were given, so the copper chains are not read"
REFUSED_REASON = "The chain's files cannot be read: {problem}"
GENERAL_UNREADABLE = "The general event chains could not be read on this machine ({error}), so they are not listed."
UNREADABLE = "The saved records of this chain could not be read ({error})"
MASK_REASON = "Figures are withheld while what this reading saw does not verify now"


def path_of(chain_id: str) -> str:
    return f"/events/chains/{chain_id}"


def approval_of(version: dict, state: str, reviews: list[dict]) -> tuple[str | None, dict]:
    """The one approval rule: (approval_id, approval). approval_id is the latest review's id when that review is
    approved, names ``version``'s SHA-256 (the latest version) and ``state`` is available or newer_held; else None.
    approval.state: awaiting_review (the latest review does not name the latest version; no review then names it),
    needs_revision, approved (current) or approved_earlier_basis (approved, while the state is cannot_verify or
    evidence_changed)."""
    last = reviews[-1] if reviews else None
    if last is None or last["chain"]["sha256"] != version["sha256"]:
        return None, chain_served.approval("awaiting_review", None)
    if last["status"] == "needs_revision":
        return None, chain_served.approval("needs_revision", last)
    if state in APPROVABLE:
        return last["review_id"], chain_served.approval("approved", last)
    return None, chain_served.approval("approved_earlier_basis", last)


def _histories(records: Path, chain_id: str) -> tuple[list[dict], list[dict], str | None]:
    """(reviews, readings, None), or ([], [], why) when either history cannot be verified or read."""
    try:
        return (chain_records.history(records, "reviews", chain_id),
                chain_records.history(records, "readings", chain_id), None)
    except RecordRefused as problem:
        return [], [], problem.message
    except OSError as problem:
        return [], [], UNREADABLE.format(error=type(problem).__name__)


class _Read:
    """What one reply reads once: the general chains, each snapshot's figures and each fuels item."""

    def __init__(self, folders: ChainFolders):
        self.folders = folders
        self.refs = Refs(folders.fuels_content, folders.metals)
        self.chains, self.refused = chain_schema.load_chains(folders.content)
        self._figures: dict[str, tuple | None] = {}
        self._items: dict[str, dict] = {}

    def figures(self, snapshot_id: str) -> tuple | None:
        """(barrel, Situation Now) of a snapshot in the verified set, or None (fuels_view.figures_for), once."""
        if snapshot_id not in self._figures:
            try:
                found = fuels_view.figures_for(self.folders.fuels_content, self.folders.snapshots, snapshot_id)
            except FuelsRefused:
                found = None
            self._figures[snapshot_id] = found
        return self._figures[snapshot_id]

    def item(self, ref: str) -> dict:
        """{"item", "title", "author", "review"} of a "drivers:" or "transmission:" reference; all None when it is not
        held or its file cannot be read."""
        if ref not in self._items:
            found = {"item": None, "title": None, "author": None, "review": None}
            try:
                item = self.refs.item(ref)
                if item is not None:
                    state = self.refs.state(ref)
                    found = {"item": item, "title": self.refs.title(ref), "author": state["author"],
                             "review": dict(state["review"])}
            except ChainRefused:
                pass
            self._items[ref] = found
        return self._items[ref]

    def chain(self, chain_id: str) -> "_Chain":
        if chain_id in self.refused:
            raise ChainRefused(500, self.refused[chain_id])
        if chain_id not in self.chains:
            raise ChainRefused(404, NO_CHAIN)
        return _Chain(self, self.chains[chain_id])

    def each(self, wanted=lambda chain: True) -> tuple[list["_Chain"], dict[str, str]]:
        """The wanted chains that are served, by id; and every refused chain by id with its message (its files, or a
        pinned period its horizon cannot count from)."""
        refused = dict(self.refused)
        found = []
        for chain_id in sorted(self.chains):
            if not wanted(self.chains[chain_id]):
                continue
            try:
                found.append(_Chain(self, self.chains[chain_id]))
            except ChainRefused as problem:
                refused[chain_id] = problem.message
        return found, dict(sorted(refused.items()))


class _Chain:
    """One chain's reads, made once: horizon, what is held now, state, records, approval, bases and since."""

    def __init__(self, read: _Read, chain: dict):
        self.read, self.id, self.versions = read, chain["id"], chain["versions"]
        latest = self.latest = chain["versions"][-1]
        try:
            self.horizon = chain_pin.horizon(latest["pin"], latest["horizon"]["days"])
        except ChainRefused as problem:  # A hand-edited period the loader accepts as text: this chain alone.
            raise ChainRefused(500, f"chains/{self.id}/v{latest['version']}.json.pin.{problem.message}") from None
        self.now = chain_compare.held_now(latest, read.folders)
        self.pairs = chain_compare.reason_pairs(latest, self.now)
        compared = chain_compare.state_of(self.pairs)
        self.state, self.reasons = compared["state"], compared["reasons"]
        self.reviews, self.readings, self.problem = _histories(read.folders.records, self.id)
        if self.problem is None:
            self.approval_id, self.approval = approval_of(latest, self.state, self.reviews)
        else:
            self.approval_id, self.approval = None, chain_served.approval(None, None)
        self.basis = chain_basis.basis(latest, self.now, self.approval_id)
        self.pinned = chain_basis.pinned_basis(latest)
        self.recorded = {version["pin"]["snapshot"]["id"]: version["pin"]["snapshot"] for version in self.versions
                         if version["pin"]["snapshot"] is not None}  # Each pinned snapshot, as its pin recorded it.
        self.reading = self.readings[-1] if self.readings else None
        self.against = "reading" if self.reading is not None else "pin"
        self.then = self.reading["seen"] if self.reading is not None else self.pinned
        self.since = chain_basis.since(self.then, self.basis, self.now, self.against, pinned=self.pinned)

    # ------------------------------------------------------------ snapshots and figures

    def _held(self, snapshot_id: str | None) -> dict | None:
        return self.now["snapshots"]["by_id"].get(snapshot_id) if snapshot_id is not None else None

    def snapshot(self, snapshot_id: str | None) -> dict | None:
        """{"id", "retrieved_on", "through"} of a snapshot. "through" means one thing wherever it is served: the day the
        snapshot's barrel is computed on. A snapshot a version was pinned on serves what its pin recorded (the pin's
        observation_end is that day), whether or not the file is still held or its barrel can still be computed; any
        other held snapshot serves the day computed now (null when its barrel is not computed); one neither pinned nor
        held serves its id alone."""
        if snapshot_id is None:
            return None
        recorded, held = self.recorded.get(snapshot_id), self._held(snapshot_id)
        if recorded is not None:
            return {"id": snapshot_id, "retrieved_on": recorded["retrieved_on"], "through": recorded["observation_end"]}
        if held is not None:
            figures = self.read.figures(snapshot_id)
            barrel = figures[0] if figures is not None else None
            through = barrel["date"] if barrel is not None and barrel.get("state") == "computed" else None
            return {"id": snapshot_id, "retrieved_on": fuels_snapshots.retrieved_on(held), "through": through}
        return {"id": snapshot_id, "retrieved_on": None, "through": None}

    def fill(self, text: str, snapshot_id: str | None) -> dict:
        held = self._held(snapshot_id) is not None
        return chain_figures.fill(text, self.read.figures(snapshot_id) if held else None)

    def side(self, text: str, snapshot_id: str | None) -> dict:
        found = self.snapshot(snapshot_id) or {"id": None, "retrieved_on": None, "through": None}
        return {"snapshot_id": found["id"], "retrieved_on": found["retrieved_on"], "through": found["through"],
                **self.fill(text, snapshot_id)}

    # ------------------------------------------------------------ the served parts

    def links(self) -> list[dict]:
        latest = self.latest
        then_id, now_id = self.then["snapshot"], self.now["snapshots"]["latest_id"]
        then, now = self._held(then_id), self._held(now_id)
        change = fuels_changes.compare_snapshots(then, now) if then is not None and now is not None and \
            then_id != now_id else None
        refs = [link["ref"] for link in latest["links"] if link["kind"] == "mechanism"
                and not link["ref"].startswith("metals:")]
        refs += [link["claim"]["ref"] for link in latest["links"] if link["kind"] == "exposure"
                 and link["of"] == "sector"]
        held = chain_served.Held(
            version=latest, now=self.now, horizon=self.horizon, items={ref: self.read.item(ref) for ref in refs},
            sides={link["id"]: {"then": self.side(link["text"], then_id), "now": self.side(link["text"], now_id)}
                   for link in latest["links"] if link["kind"] == "computed"},
            change=change)
        return chain_served.links(held)

    def pinned_figures(self) -> list[dict]:
        """Each computed link filled from the snapshot this version was pinned on, or withheld."""
        return [{"id": link["id"], **self.fill(link["text"], self.pinned["snapshot"])}
                for link in self.latest["links"] if link["kind"] == "computed"]

    def bases(self) -> dict:
        approved = chain_served.basis(self.pinned, self.snapshot(self.pinned["snapshot"]),
                                      self.approval["saved_at"] if self.approval_id is not None else None)
        approved.update(label="approved" if self.approval_id is not None else "pinned",
                        computed=self.pinned_figures())
        reading = None if self.reading is None else self.seen(self.reading)
        return {"approved": approved, "reading": reading,
                "now": chain_served.basis(self.basis, self.snapshot(self.basis["snapshot"]), None)}

    def seen(self, record: dict) -> dict:
        return chain_served.basis(record["seen"], self.snapshot(record["seen"]["snapshot"]), record["saved_at"])

    def _unverified(self, seen: dict) -> bool:
        """Whether what a reading saw does not verify now: its snapshot is not held, or a document it saw is not
        verified now, a document the latest version no longer cites (and so no longer checks) included."""
        if seen["snapshot"] is not None and self._held(seen["snapshot"]) is None:
            return True
        states = {item["ref"]: item["state"] for item in self.basis["documents"]}
        return any(states.get(item["ref"]) not in chain_served.SHOWN for item in seen["documents"])

    def _steps_of(self, chain: dict) -> int:
        number = chain["version"]
        version = self.versions[number - 1] if 1 <= number <= len(self.versions) else self.latest
        return len(version["links"])

    def _reading_state(self, record: dict) -> str:
        """"current" for the latest reading when it was saved under the current approval on the latest version; else
        "earlier_basis"."""
        current = record is self.readings[-1] and self.approval_id is not None and \
            record["approval_id"] == self.approval_id and record["chain"]["sha256"] == self.latest["sha256"]
        return "current" if current else "earlier_basis"

    def reading_record(self, record: dict) -> dict:
        masked = self._unverified(record["seen"])
        line = event_chain_text.masked(record["line"], self._steps_of(record["chain"])) if masked else record["line"]
        return chain_served.reading_record(record, self._reading_state(record), self.seen(record), line,
                                           MASK_REASON if masked else None)

    def reading_state(self) -> str | None:
        return None if self.reading is None else self._reading_state(self.reading)

    def history(self) -> dict:
        versions = []
        for version in self.versions:
            pinned = version["pin"]["snapshot"]
            snapshot = None if pinned is None else self.snapshot(pinned["id"])
            versions.append({"version": version["version"], "sha256": version["sha256"],
                             "published_on": version["published_on"], "title": version["title"],
                             "change": None if version["change"] is None else dict(version["change"]),
                             "state": "latest" if version is self.latest else "earlier",
                             "basis": chain_served.basis(chain_basis.pinned_basis(version), snapshot, None)})
        reviews = [chain_served.review_record(record, "needs_revision" if record["status"] == "needs_revision" else
                                              "approved" if record["review_id"] == self.approval_id else
                                              "approved_earlier_basis") for record in self.reviews]
        return {"state": "valid" if self.problem is None else "invalid", "problem": self.problem,
                "versions": versions, "reviews": reviews,
                "readings": [self.reading_record(record) for record in self.readings]}

    def served(self, viewer: dict) -> dict:
        latest = self.latest
        links = self.links()
        reading = None if self.reading is None else self.reading_record(self.reading)
        return {
            "view_version": VIEW_VERSION, "provider_called": False,
            "viewer": {"user_id": viewer["user_id"], "username": viewer["username"]},
            "chain": {"id": self.id, "title": latest["title"], "domain": latest["domain"],
                      "version": latest["version"], "sha256": latest["sha256"], "published_on": latest["published_on"],
                      "provenance": dict(latest["provenance"]), "state": self.state, "reasons": list(self.reasons),
                      "horizon": dict(self.horizon)},
            "links": links, "exposures": chain_served.exposures(latest, links), "approval": dict(self.approval),
            "reading": None if reading is None else {**reading, "current": reading["state"] == "current"},
            "since": self.since, "bases": self.bases(), "history": self.history(),
            "basis": self.basis, "basis_id": chain_basis.basis_id(self.basis),
            "binding": {"chain_sha256": latest["sha256"], "approval_id": self.approval_id,
                        "parent_review_id": self.reviews[-1]["review_id"] if self.reviews else None,
                        "parent_reading_id": self.readings[-1]["reading_id"] if self.readings else None},
        }

    def words(self, links: list[dict]) -> tuple[list[str], str]:
        """(quotes, allowed) for the owner's text: the source's words the page holds (the entry's title and excerpt,
        pinned and now; each passage's pinned and current quote; the thesis element's cited passages), which the
        owner's text may not repeat six words of; and the text whose figures the owner's line may state, which is those
        words with every filled computed sentence, the exposures' claims and sentences and the thesis element's
        figures."""
        event, copper = self.latest["pin"]["event"], self.now["copper"]
        quotes = [event["title"], event["excerpt"]] if event["kind"] == "inbox" else []
        if self.now["entry"] is not None:
            quotes += [self.now["entry"]["title"], self.now["entry"]["excerpt"]]
        stated: list[str] = []
        if self.latest["pin"]["copper"] is not None:
            quotes += [item["quote"] for item in self.latest["pin"]["copper"]["passages"]]
            if copper is not None and "problem" not in copper:
                quotes += [item["quote"] for item in copper["passages"].values() if item is not None]
                element = copper["target"]["element"] or {}
                statement = element.get("statement") or {}
                quotes += [item["quote"] for item in statement.get("passages", [])]
                stated = [figure_shown(figure) for figure in statement.get("figures", [])] + \
                    ([element["change_pct"]] if element.get("change_pct") else [])
        quotes = list(dict.fromkeys(text for text in quotes if text))
        filled = [side["text"] for link in links if link["kind"] == "computed"
                  for side in (link["then"], link["now"]) if side["text"]]
        filled += [item["text"] for item in self.pinned_figures() if item["text"]]
        exposed = [text for link in links if link["kind"] == "exposure" for text in (link["claim"], link["sentence"])
                   if text]
        return quotes, " ".join(quotes + filled + exposed + stated)

    def row(self) -> dict:
        """The chain's facts the index, the entry block and the Desk share."""
        return {"id": self.id, "title": self.latest["title"], "state": self.state,
                "approval": self.approval["state"], "reading": self.reading_state(),
                "recheck": self.since["counted"], "path": path_of(self.id)}

    def event_title(self) -> str:
        event = self.latest["pin"]["event"]
        if event["kind"] == "inbox":
            return self.now["entry"]["title"] if self.now["entry"] is not None else event["title"]
        copper = self.now["copper"]
        held = copper.get("event") if copper is not None and "problem" not in copper else None
        return held["kind"] if held is not None else event["event_kind"]

    def desk_lines(self) -> list[str]:
        lines = [DESK_LINES["awaiting_review"]] if self.approval["state"] == "awaiting_review" else []
        if self.state in ("evidence_changed", "cannot_verify"):
            lines.append(DESK_LINES[self.state])
        if self.state == "cannot_verify" and any(state == "evidence_changed" for state, _ in self.pairs):
            lines.append(DESK_LINES["evidence_changed"])  # A chain that cannot be verified keeps its evidence change.
        for item in self.since["items"]:
            if item["kind"] == "prices" and item["change"] is not None:
                lines += fuels_changes.desk_lines(item["change"], self.against)
            elif item["kind"] == "entry" and item["counted"]:
                lines.append(ENTRY_LINE.format(since=SINCE[self.against]))
            elif item["kind"] == "watched" and item["counted"]:
                count = len(item["entries"])
                lines.append(WATCHED_LINE.format(n=count, entries="entry" if count == 1 else "entries",
                                                 label=item["label"], since=SINCE[self.against]))
        return lines


# ---------------------------------------------------------------- the replies

def view(folders: ChainFolders, chain_id: str, viewer: dict) -> dict:
    """The chain view (chain-view-0.1, see the module docstring). Raises ChainRefused: 404 for an unknown id, 500 with
    its message for a refused chain (its own files or pin, or a pinned period its horizon cannot count from); content
    that changed or cannot be read is the chain's state, never a refusal. Reads only."""
    return _Read(folders).chain(chain_id).served(viewer)


def current(folders: ChainFolders, chain_id: str) -> ChainCurrent:
    """What a save on ``chain_id`` is checked against and binds (chain_records.ChainCurrent), from the same reads as
    view: the latest version, the digest of its pin, its state and reasons, the current approval, its exposures, the
    basis the view serves and its id, the horizon, the source's words (quotes), the text whose figures the owner's line
    may state (allowed) and the step count. Raises ChainRefused as view does. Reads only."""
    chain = _Read(folders).chain(chain_id)
    latest = chain.latest
    quotes, allowed = chain.words(chain.links())
    return ChainCurrent(
        id=chain.id, version=latest["version"], sha256=latest["sha256"], pin_sha256=store.digest(latest["pin"]),
        state=chain.state, reasons=list(chain.reasons), approval_id=chain.approval_id,
        exposures=[link["id"] for link in latest["links"] if link["kind"] == "exposure"], basis=chain.basis,
        basis_id=chain_basis.basis_id(chain.basis), horizon=dict(chain.horizon), quotes=quotes, allowed=allowed,
        steps=len(latest["links"]))


def _copper(folders: Folders | None) -> dict:
    """The copper chains' rows from their own view (read only), or "unreadable" with the reason."""
    if folders is None:
        return {"state": "unreadable", "problem": NO_COPPER, "chains": []}
    try:
        shown = event_chain_view.view(folders)
    except ChainRefused as problem:
        return {"state": "unreadable", "problem": problem.message, "chains": []}
    except (ThesisRefused, ResearchRefused) as problem:
        return {"state": "unreadable", "problem": str(problem), "chains": []}
    return {"state": "ready", "problem": None,
            "chains": [{"id": chain["id"], "title": chain["title"], "state": chain["state"], "path": COPPER_PATH}
                       for chain in shown["chains"]]}


def _general(folders: ChainFolders, wanted=lambda chain: True) -> tuple[list[_Chain], dict[str, str], str | None]:
    """(the wanted chains, every refused chain by id, None); or ([], {}, GENERAL_UNREADABLE) when the general chains
    cannot be read at all, so a reply that also lists the copper chains still lists them. That is only an OSError: the
    chains folder (or a chain's file) cannot be read, or a folder a chain's comparison reads (the snapshots, an Inbox
    archive) fails at the operating system's level. A chain whose files fail is refused alone, and fuels or metals
    content that changed or cannot be read is each chain's state (chain_compare), never this."""
    try:
        chains, refused = _Read(folders).each(wanted)
    except OSError as problem:
        return [], {}, GENERAL_UNREADABLE.format(error=type(problem).__name__)
    return chains, refused, None


def index(folders: ChainFolders) -> dict:
    """The Chains index (chains-index-0.1): the general chains grouped by domain, each refused chain with its message,
    whether the general chains could be read at all ("general", see _general: unreadable content is not that), and the
    copper chains, which open their own page; one side that cannot be read never hides the other. Reads only."""
    chains, refused, problem = _general(folders)
    groups = []
    for domain in chain_schema.DOMAIN_EVENT:
        rows = [{**chain.row(), "event_title": chain.event_title()} for chain in chains
                if chain.latest["domain"] == domain]
        if rows:
            groups.append({"domain": domain, "chains": [{key: row[key] for key in (
                "id", "title", "event_title", "state", "approval", "reading", "recheck", "path")} for row in rows]})
    return {"view_version": INDEX_VERSION, "groups": groups,
            "refused": [{"id": ident, "problem": message} for ident, message in refused.items()],
            "general": {"state": "ready" if problem is None else "unreadable", "problem": problem},
            "copper": _copper(folders.copper)}


def for_entry(folders: ChainFolders, item_id: str) -> dict:
    """The event page's chain block (entry-chains-0.1): the chains that start from the Inbox entry ``item_id``, joined
    by the entry's identity alone; every chain that was refused, since whether it starts from this entry is not known
    ("refused", its files unread, or its first link known and its horizon refused); and "problem" when the general
    chains cannot be read at all (_general). Reads only."""
    ref = f"inbox:{item_id}"
    chains, refused, problem = _general(folders, lambda chain: chain["versions"][-1]["links"][0]["ref"] == ref)
    return {"view_version": ENTRY_VERSION, "item_id": item_id,
            "chains": [{**chain.row(), "version": chain.latest["version"]} for chain in chains],
            "refused": [{"id": ident, "problem": message} for ident, message in refused.items()], "problem": problem}


def summaries(folders: ChainFolders) -> list[dict]:
    """Each general chain for the Desk, by id: its entry (the Inbox item it starts from, else None), state, approval,
    reasons (also by the state each gives, reasons_by_state), the recheck count and its Desk lines (DESK_LINES; what a
    refresh brought, from fuels_changes.desk_lines; ENTRY_LINE for a later version of the entry; "<n> new entry|entries
    from <source> since your reading" for a watched source). A refused chain is listed as cannot be verified with its
    reason, so the Desk still says it. Reads only."""
    chains, refused = _Read(folders).each()
    found = []
    for chain in chains:
        event = chain.latest["pin"]["event"]
        found.append({"id": chain.id, "title": chain.latest["title"],
                      "entry": event["item_id"] if event["kind"] == "inbox" else None, "path": path_of(chain.id),
                      "state": chain.state, "approval": chain.approval["state"],
                      "published_on": chain.latest["published_on"], "reasons": list(chain.reasons),
                      "reasons_by_state": {name: [reason for state, reason in chain.pairs if state == name]
                                           for name in chain_compare.STATES},
                      "desk_lines": chain.desk_lines(), "recheck": chain.since["counted"]})
    for ident, problem in refused.items():
        reason = REFUSED_REASON.format(problem=problem)
        found.append({"id": ident, "title": None, "entry": None, "path": path_of(ident), "state": "cannot_verify",
                      "approval": None, "published_on": None, "reasons": [reason],
                      "reasons_by_state": {"cannot_verify": [reason], "evidence_changed": [], "newer_held": []},
                      "desk_lines": [DESK_LINES["cannot_verify"]], "recheck": 0})
    return sorted(found, key=lambda item: item["id"])
