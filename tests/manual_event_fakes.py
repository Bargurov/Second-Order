"""A SYNTHETIC world for the manual fuels event tests. Not a test module; nothing here reaches the network.

write_world builds, below one root: an Event Inbox cache (EIA entries and one WTO entry that repeats a member's
headline, so the WTO is the second publisher with an "Also reported by" report), two price snapshots (the older holds
observations to 3 Nov 2026, the newer to 11 Nov), one weekly snapshot (weeks to 6 Nov) and an event with v1 (the older
price snapshot) and v2 (the newer price snapshot and three weekly series). v2 adds no quote to v1, so v1 to v2 is a
pure new observation. The event's own files are written LF with the repo's canonical SHA-256 in the index.
refresh_inbox refreshes that Inbox once more, later, with extra entries; repin_member appends a stored version of one.
write_home_event writes the event of the Events home's world (test_desk_api.home_world, desk-home.json), with its
two keywords the event of the manual event browser check (tests/review_browser_server.py --manual-events synthetic),
and with versions=1 the start of the event follow-up check's world (tests/event_follow_review.py).
"""
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import shutil
import stat
import sys

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
from second_order import (bis_snapshot, event_inbox, fuels_sources, fuels_weekly_snapshots, inbox_archive,  # noqa: E402
                          manual_events)
from second_order.fuels_eia import refresh  # noqa: E402
import fuels_fakes  # noqa: E402
import fuels_weekly_fakes  # noqa: E402
from market_fakes import Clock, fill_inbox, inbox_feeds  # noqa: E402
from test_event_inbox import EIA, WTO, eia_item, eia_rss, wto_item, wto_rss  # noqa: E402

EVENT_ID = "refinery-runs-and-distillate"
SEEN = datetime(2026, 11, 16, 20, 17, tzinfo=timezone.utc)
OLDER_RETRIEVED = datetime(2026, 11, 7, 14, tzinfo=timezone.utc)
NEWER_RETRIEVED = datetime(2026, 11, 18, 5, 56, tzinfo=timezone.utc)
OLDER_OBSERVED, NEWER_OBSERVED, WEEK_ENDING = "2026-11-03", "2026-11-11", "2026-11-06"
DIESEL, GASOLINE = fuels_fakes.SERIES_OF["diesel"], fuels_fakes.SERIES_OF["gasoline"]
DISTILLATE = fuels_weekly_fakes.SERIES["distillate_stocks"]
GROSS_INPUTS = fuels_weekly_fakes.SERIES["gross_inputs"]
CAPACITY = fuels_weekly_fakes.SERIES["capacity"]

CORE_TITLE = "SYNTHETIC: U.S. refineries ran at high rates"
CORE_EXCERPT = ("SYNTHETIC excerpt: refinery runs stayed high between May and September while distillate output "
                "was strong.")
SECOND_TITLE = "SYNTHETIC: distillate share of refinery output grew"
SECOND_EXCERPT = "SYNTHETIC excerpt: refiners shifted toward middle distillates in the same months."
BACKGROUND_TITLE = "SYNTHETIC: background on diesel markets"
BACKGROUND_EXCERPT = "SYNTHETIC excerpt: diesel supply depends on refinery configuration."
QUOTE = "refinery runs stayed high"
PERIOD = "between May and September"
SECOND_QUOTE = "shifted toward middle distillates"
SECOND_PERIOD = "in the same months"  # the second report's own words for its period, found in its excerpt
LINKS = {"core": "https://www.eia.gov/todayinenergy/detail.php?id=91001",
         "second": "https://www.eia.gov/todayinenergy/detail.php?id=91002",
         "background": "https://www.eia.gov/todayinenergy/detail.php?id=91003"}


def _canonical_json(value) -> bytes:
    return (json.dumps(value, indent=1, ensure_ascii=False) + "\n").encode("utf-8")


def _extended(variant: str = "positive") -> dict:
    """The price datasets through 11 Nov: the older ones, then each series' weekdays after 3 Nov."""
    data = fuels_fakes.datasets(variant)
    for series, rows in data.items():
        places, last, day = fuels_fakes.DECIMALS.get(series, 2), float(rows[-1][1]), rows[-1][0]
        while day < date.fromisoformat(NEWER_OBSERVED):
            day += timedelta(days=1)
            if day.weekday() < 5:
                last += 0.07
                rows.append((day, f"{last:.{places}f}"))
    return data


def _write_newer_snapshot(folder: Path) -> str:
    fake = fuels_fakes.FakeEia(_extended())
    report = refresh(folder, fuels_sources.CONTENT_DIR, fuels_fakes.FAKE_KEY, None, fake.client(),
                     lambda: NEWER_RETRIEVED)
    return report["snapshot_id"]


def _feeds(eia: tuple = (), wto: tuple = ()) -> dict:
    """The world's feeds, with each extra EIA item (title, link, pub, excerpt) and WTO item (title, pub, excerpt) after
    the world's own."""
    feeds = inbox_feeds()
    feeds[EIA] = [(200, eia_rss([
        eia_item(1, CORE_TITLE, LINKS["core"], pub="Wed, 04 Nov 2026 14:00:00 GMT", description=CORE_EXCERPT),
        eia_item(2, SECOND_TITLE, LINKS["second"], pub="Thu, 05 Nov 2026 14:00:00 GMT", description=SECOND_EXCERPT),
        eia_item(3, BACKGROUND_TITLE, LINKS["background"], pub="Mon, 02 Nov 2026 14:00:00 GMT",
                 description=BACKGROUND_EXCERPT)] +
        [eia_item(4 + n, title, link, pub=pub, description=excerpt)
         for n, (title, link, pub, excerpt) in enumerate(eia)]))]
    feeds[WTO] = [(200, wto_rss([wto_item(1, CORE_TITLE, pub="Wed, 04 Nov 2026 16:00:00 GMT",
                                          description="SYNTHETIC trade excerpt repeating the headline.")] +
                                [wto_item(2 + n, title, pub=pub, description=excerpt)
                                 for n, (title, pub, excerpt) in enumerate(wto)]))]
    return feeds


def refresh_inbox(folders: manual_events.Folders, at: datetime, *, eia: tuple = (), wto: tuple = ()) -> dict:
    """Refresh the world's Inbox once more at ``at``: its own entries unchanged (only their last sighting moves), plus
    each extra EIA item (title, link, pub, excerpt) and WTO item (title, pub, excerpt), first seen then. Returns each
    extra entry's {"ref", "content_sha256"} by title."""
    view = fill_inbox(folders.inbox, _feeds(eia, wto), Clock(at))
    titles = {item[0] for item in (*eia, *wto)}
    return {item["title"]: {"ref": f"inbox:{item['id']}", "content_sha256": item["content_sha256"]}
            for item in view["items"] if item["title"] in titles}


def _inbox(inbox: Path) -> dict:
    """Fill the inbox; returns each member's entry id and content SHA-256 by name."""
    view = fill_inbox(inbox, _feeds(), Clock(SEEN))
    found = {}
    for name, title in (("core", CORE_TITLE), ("second", SECOND_TITLE), ("background", BACKGROUND_TITLE)):
        item = next(item for item in view["items"] if item["title"] == title and item["source"] == "eia-todayinenergy")
        found[name] = {"ref": f"inbox:{item['id']}", "content_sha256": item["content_sha256"]}
    found["wto"] = {"ref": "inbox:" + next(item["id"] for item in view["items"] if item["source"] == "wto-news")}
    return found


def _record(version: int, members: dict, measured: list[dict]) -> dict:
    core, second, background = members["core"], members["second"], members["background"]
    return {
        "record_version": manual_events.RECORD_VERSION, "id": EVENT_ID, "version": version,
        "previous_version": version - 1 if version > 1 else None,
        "title": "U.S. refineries: high run rates and a shift to middle distillates", "domain": "fuels",
        "prepared_by": "Claude (AI-drafted)", "research_use": "excluded",
        "members": [{**core, "role": "core"}, {**second, "role": "core"}, {**background, "role": "background"}],
        "anchor": {"member": core["ref"]},
        "reported": [{"member": core["ref"], "quote": QUOTE, "period": PERIOD},
                     {"member": second["ref"], "quote": SECOND_QUOTE, "period": SECOND_PERIOD}],
        "measured": measured,
        "not_measured": [{"what": "Refinery utilization is not held in a verified series", "series": None,
                          "why": "The weekly utilization series was refused when it was retrieved"}],
        "explanations": [{"text": "Strong middle distillate output may reflect refiners favouring diesel yields",
                          "stated_by": [{"member": second["ref"], "quote": SECOND_QUOTE}]}],
        "links": {"fuels": ["#prices", "#weekly", "#barrel"],
                  "chain": {"id": "eia-refinery-runs", "version": 2}, "before_after": None}}


def _price(series: str, snapshot: str, observed: str) -> dict:
    return {"kind": "price", "series": series, "snapshot": snapshot, "observed": observed}


def _weekly(series: str, snapshot: str) -> dict:
    return {"kind": "weekly", "series": series, "snapshot": snapshot, "observed": WEEK_ENDING}


def _set_index(folders: manual_events.Folders, event_id: str, number: int, record: dict, published_on: str | None = None,
               reviewed_on: str | None = None) -> None:
    folder = folders.events / event_id
    folder.mkdir(parents=True, exist_ok=True)
    data = _canonical_json(record)
    (folder / f"v{number}.json").write_bytes(data)
    path = folder / manual_events.INDEX
    index = json.loads(path.read_bytes().decode("utf-8")) if path.exists() else {
        "index_version": manual_events.INDEX_VERSION, "id": event_id, "versions": []}
    old = next((entry for entry in index["versions"] if entry["version"] == number), {})
    entry = {"version": number, "file": f"v{number}.json",
             "sha256": bis_snapshot.sha256(bis_snapshot.canonical(json.loads(data.decode("utf-8")))),
             "published_on": published_on or old.get("published_on", "2026-11-19"),
             "reviewed_on": reviewed_on if reviewed_on is not None else old.get("reviewed_on")}
    index["versions"] = sorted([e for e in index["versions"] if e["version"] != number] + [entry],
                               key=lambda e: e["version"])
    path.write_bytes(_canonical_json(index))


def write_event_version(folders: manual_events.Folders, event_id: str, number: int, record: dict) -> None:
    """Write v<number>.json (LF) and set its index entry, with the SHA-256 of its canonical JSON. An entry already in
    the index keeps its dates."""
    _set_index(folders, event_id, number, record)


def write_event_world(root: Path, *, members_held: bool = True, v2: bool = True) -> manual_events.Folders:
    """The world described in the module docstring. ``members_held=False`` empties the inbox after the members were
    pinned, so none of them is held; ``v2=False`` writes only v1."""
    root = Path(root)
    inbox = root / "event-inbox"
    members = _inbox(inbox)
    content = root / "fuels-content"
    content.mkdir(parents=True)
    snapshots = root / "fuels-snapshots"
    older = fuels_fakes.write_snapshot(snapshots, retrieved=OLDER_RETRIEVED,
                                       behind={role: date.fromisoformat(OLDER_OBSERVED)
                                               for role in fuels_fakes.SERIES_OF})
    newer = _write_newer_snapshot(snapshots)
    weekly = fuels_weekly_fakes.write_weekly_snapshot(fuels_weekly_snapshots.weekly_folder(snapshots))
    folders = manual_events.Folders(events=root / "content-events", inbox=inbox, fuels_content=content,
                                    fuels_snapshots=snapshots,
                                    fuels_weekly=fuels_weekly_snapshots.weekly_folder(snapshots))
    _set_index(folders, EVENT_ID, 1,
               _record(1, members, [_price(DIESEL, older, OLDER_OBSERVED), _price(GASOLINE, older, OLDER_OBSERVED)]),
               "2026-11-16")
    if v2:
        _set_index(folders, EVENT_ID, 2,
                   _record(2, members, [_price(DIESEL, newer, NEWER_OBSERVED), _price(GASOLINE, newer, NEWER_OBSERVED),
                                        _weekly(DISTILLATE, weekly), _weekly(GROSS_INPUTS, weekly),
                                        _weekly(CAPACITY, weekly)]), "2026-11-19")
    if not members_held:
        shutil.rmtree(inbox, onexc=lambda function, path, error: (os.chmod(path, stat.S_IWRITE), function(path)))
        inbox.mkdir()
    return folders


# ---------------------------------------------------------------- the Events home's event (desk-home.json)

HOME_EVENT = "synthetic-home-event"
HOME_EVENT_TITLE = "SYNTHETIC: refinery runs and a shift to middle distillates"
HOME_RUNS = "Synthetic refinery runs stay high at coastal plants"
HOME_SHARE = "Synthetic distillate share of refinery output grew"
HOME_BACKGROUND = "Synthetic background on diesel markets"
HOME_UNVERIFIED = "Synthetic note on the refinery maintenance season"
# Its own EIA entries, after the home's (test_desk_api.home_inbox_feeds(eia=...)): one of the window, one of October
# (whose "EST" stamp the feed gives a date only), one of 2 Nov, under Older events, and one of 5 Nov.
HOME_EIA = ((HOME_RUNS, "Tue, 10 Nov 2026  09:00:00 EST"), (HOME_SHARE, "Wed, 28 Oct 2026  09:00:00 EST"),
            (HOME_BACKGROUND, "Mon, 02 Nov 2026  09:00:00 EST"), (HOME_UNVERIFIED, "Thu, 05 Nov 2026  09:00:00 EST"))
HOME_VOA = ((HOME_RUNS, datetime(2026, 11, 10, 18, tzinfo=timezone.utc)),)  # VOA repeats the report of the window.
# The browser check's world only (write_home_event(wto=True)): a WTO entry, dated 2 Nov without a time, that is the
# event's one report of its publisher, in the background (test_desk_api.home_inbox_feeds(wto=...)).
HOME_WTO = ("SYNTHETIC WTO note on trade in refined products", "Mon, 02 Nov 2026 00:00:00 GMT")
HOME_RETRIEVED = datetime(2026, 11, 17, 6, tzinfo=timezone.utc)  # The snapshot version 2 cites.
NEVER_HELD = "SYNTHETIC: a version of this report this machine never held."


def write_home_event(events: Path, inbox: Path, snapshots: Path, earlier: str, *, weekly: str | None = None,
                     wto: bool = False, versions: int = 2) -> str:
    """The Events home's event, written in ``events`` once the home's world (with HOME_EIA and HOME_VOA) is in
    ``inbox``. Core: the report of 10 Nov, in the window, which VOA repeats, and the report of 28 Oct, before it.
    Background: the report of 2 Nov, and the report of 5 Nov pinned at a version this machine never held (it does not
    verify). Version 1 cites the diesel price on 2 Nov in ``earlier`` (a fuels fakes snapshot); version 2 the same
    series on 3 Nov in a snapshot written here, retrieved on 17 Nov (HOME_RETRIEVED), after its newest core report and
    inside the window: a new observation that places the row. Returns that snapshot's id.
    The browser check's world adds two things: ``weekly`` (a fuels weekly fakes snapshot id) makes version 2 cite
    distillate stocks and gross inputs too, at that snapshot's latest week (WEEK_ENDING); ``wto`` adds the WTO entry
    HOME_WTO, which ``inbox`` must then hold, as a background report after the 2 Nov one. ``versions=1`` writes version 1
    only (and the newer snapshot all the same), as the event follow-up check's world starts
    (tests/event_follow_review.py)."""
    later = fuels_fakes.write_snapshot(snapshots, retrieved=HOME_RETRIEVED)
    view = event_inbox.inbox_view(inbox)
    found = {item["title"]: item for item in view["items"] if item["source"] in ("eia-todayinenergy", "wto-news")}

    def pin(title: str, role: str) -> dict:
        return {"ref": f"inbox:{found[title]['id']}", "content_sha256": found[title]["content_sha256"], "role": role}

    unverified = {**pin(HOME_UNVERIFIED, "background"),
                  "content_sha256": inbox_archive.content_sha256({**found[HOME_UNVERIFIED], "excerpt": NEVER_HELD})}
    members = [pin(HOME_RUNS, "core"), pin(HOME_SHARE, "core"), pin(HOME_BACKGROUND, "background"),
               *([pin(HOME_WTO[0], "background")] if wto else []), unverified]
    folders = manual_events.Folders(events=events, inbox=inbox, fuels_content=fuels_sources.CONTENT_DIR,
                                    fuels_snapshots=snapshots, fuels_weekly=None)
    stocks = [] if weekly is None else [_weekly(DISTILLATE, weekly), _weekly(GROSS_INPUTS, weekly)]
    written = ((1, earlier, "2026-11-02", []), (2, later, "2026-11-03", stocks))[:versions]
    for version, snapshot, observed, more in written:
        write_event_version(folders, HOME_EVENT, version, {
            "record_version": manual_events.RECORD_VERSION, "id": HOME_EVENT, "version": version,
            "previous_version": version - 1 if version > 1 else None, "title": HOME_EVENT_TITLE, "domain": "fuels",
            "prepared_by": "SYNTHETIC test author", "research_use": "excluded", "members": members,
            "anchor": {"member": members[0]["ref"]},
            "reported": [{"member": members[0]["ref"], "quote": "refinery runs stay high",
                          "period": "Synthetic energy excerpt"}],
            "measured": [_price(DIESEL, snapshot, observed), *more], "not_measured": [], "explanations": [],
            "links": {"fuels": ["#prices"], "chain": {"id": "eia-refinery-runs", "version": 2}, "before_after": None}})
    return later


def repin_member(folders: manual_events.Folders, entry_id: str, *, link: str | None = None,
                 excerpt: str | None = None) -> str:
    """Append a stored version of an Inbox entry (the way the archive keeps versions) with the given link or excerpt
    and everything else equal; returns that version's content SHA-256 (inbox_archive.content_sha256)."""
    key = entry_id.split(":", 1)[0]
    source = event_inbox.SOURCES[key]
    state, archive, problem = inbox_archive.read_archive(
        folders.inbox, key, source.feed_url, lambda address: event_inbox.is_official(address, source))
    assert state == "ok", problem
    entry = next(entry for entry in archive["entries"] if entry["id"] == entry_id)
    latest = entry["versions"][-1]
    changed = dict(latest)
    if link is not None:
        changed["link"] = link
    if excerpt is not None:
        changed["excerpt"] = excerpt
    changed["content_sha256"] = inbox_archive.content_sha256(changed)
    assert changed["content_sha256"] != latest["content_sha256"], "nothing changed"
    seen = (datetime.fromisoformat(latest["last_seen_at"]) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    changed["first_seen_at"] = changed["last_seen_at"] = seen
    entry["versions"].append(changed)
    inbox_archive.write_archive(folders.inbox, key, archive)
    return changed["content_sha256"]
