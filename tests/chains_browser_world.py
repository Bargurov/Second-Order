"""The SYNTHETIC world of the chains browser check (frontend/tests/browser/chains-check.mjs), below one served
folder.

Not a test module. tests/review_browser_server.py --chains writes it when it starts (write), beside the synthetic copper
world of --copper-events synthetic, and serves it; the check runs this file's add-snapshot, drop-snapshot and
edit-content between page loads, or with a page open. Every command writes below --root and nowhere else:

- write: seeds the Event Inbox (event-inbox/) in-process with one event_inbox.refresh_source call against the EIA
  feed's first body (EIA_FIRST: the entry the chain starts from and one other entry, tests/chain_fakes.py), so the
  chain's entry is held and archived, first seen now; writes the SYNTHETIC mechanism files beside the committed fuels
  sources record (fuels-content/) and snapshot A (fuels-snapshots/: every series through A_THROUGH, requested at
  A_RETRIEVED); and pins the SYNTHETIC fuels chain of the unit tests (tests/test_chain_pin.py fuels_version, with
  test_chain_view's GAP line) on them with the development command's own function (chain_cli.pin_version) into
  chains/. Its owner records go to chain-records/ (the two folders are the server's chains_content and
  chain_records_dir).
- add-snapshot --kind: one more snapshot, requested a day after the latest one and made from the latest one's own
  observations: same (the same observations), new (one more weekday for every series), revised (the latest day of
  Brent and the two products changed by one cent a barrel or a tenth of a cent a gallon), later (both), partial (the
  same observations, but the diesel series is refused, so it is not stored: a series that cannot be compared). It
  prints the new snapshot's id.
- drop-snapshot --id: removes one snapshot file.
- edit-content --change: one edit of the SYNTHETIC mechanism content, made by chain_fakes.edit_content as the chain
  tests make it (the file written back with LF, both files still loading as fuels content):
  changes-when sets drivers:refining's first "changes when" line to that module's NEW_CHANGES_WHEN (what step 4 shows
  beside the words it cites: the owner's reproduction 1); direction rewords its first direction line, the line step 4
  cites, to REWORDED_DIRECTION (reproduction 2); restore writes both mechanism files again as write wrote them.

feeds(standard) is the server's simulated feeds with the EIA feed answering every request with its second body
(EIA_SECOND: the entry's title edited and two entries added), so the check's one Refresh events brings both changes.
Nothing is fetched (every feed answer and EIA price reply is made in-process), no key is read and no model is called.
"""
import argparse
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re
import shutil
import sys

import httpx

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import chain_fakes  # noqa: E402
import event_chain_fakes  # noqa: E402
import fuels_fakes  # noqa: E402
from second_order import (chain_cli, event_inbox, fuels_eia, fuels_mechanisms, fuels_snapshots,  # noqa: E402
                          fuels_sources)
from second_order.chain_pin import ChainFolders  # noqa: E402
from test_chain_conditions import NEW_CHANGES_WHEN, REWORDED_DIRECTION  # noqa: E402
from test_chain_pin import CHAIN, fuels_version  # noqa: E402
from test_chain_view import GAP  # noqa: E402
from test_event_inbox import EIA, eia_item, eia_rss  # noqa: E402

SOURCE = event_inbox.SOURCES["eia-todayinenergy"]
A_RETRIEVED = datetime(2026, 11, 4, 14, tzinfo=timezone.utc)
A_THROUGH = date(2026, 10, 30)  # A Friday: every series of snapshot A ends here.
COMPARED = ("RBRTE", "EER_EPMRU_PF4_Y35NY_DPG", "EER_EPD2DXL0_PF4_Y35NY_DPG")  # Brent and the two products.
KINDS = ("same", "new", "revised", "later", "partial")
REFUSED = "EER_EPD2DXL0_PF4_Y35NY_DPG"  # The series a "partial" snapshot refuses: New York Harbor diesel.
CHANGES = {"changes-when": ("changes_when", NEW_CHANGES_WHEN), "direction": ("direction", REWORDED_DIRECTION),
           "restore": None}  # Each edit: the field of drivers:refining whose first line it sets, and the line.
EDITED_TITLE = f"{chain_fakes.WORLD_TITLE} (title edited in the feed)"
ADDED = [("Simulated: distillate stocks fell again", "https://www.eia.gov/todayinenergy/detail.php?id=90003",
          "Simulated excerpt: distillate stocks fell while exports held."),
         ("Simulated: jet fuel demand held steady", "https://www.eia.gov/todayinenergy/detail.php?id=90004",
          "Simulated excerpt: jet fuel demand stayed close to last year.")]
EIA_FIRST = chain_fakes.world_feeds()[EIA][0][1]
EIA_SECOND = eia_rss([
    eia_item(1, EDITED_TITLE, chain_fakes.WORLD_LINK, description=chain_fakes.WORLD_EXCERPT),
    eia_item(2, chain_fakes.OTHER_TITLE, chain_fakes.OTHER_LINK, description=chain_fakes.OTHER_EXCERPT),
    *(eia_item(3 + n, title, link, description=excerpt) for n, (title, link, excerpt) in enumerate(ADDED))])
SNAPSHOT_ID = re.compile(r"[0-9a-f]{64}")


def folders(root: Path) -> ChainFolders:
    """The folders the server serves the general chains from (create_app's ChainFolders for --chains)."""
    root = Path(root)
    copper = event_chain_fakes.world_folders(root)
    return ChainFolders(content=root / "chains", fuels_content=root / "fuels-content",
                        snapshots=root / "fuels-snapshots", metals=copper.metals, inbox=root / "event-inbox",
                        records=root / "chain-records", copper=copper)


def feeds(standard: dict) -> dict:
    """The server's simulated feeds: ``standard``, with the EIA feed's second body answering every request."""
    return {**standard, SOURCE.feed_url: ((200, EIA_SECOND),) * 2}


def _snapshot(snapshots: Path, data: dict, retrieved: datetime, **fake_options) -> str:
    """One SYNTHETIC snapshot of ``data`` (series id -> [(date, raw value)]), through the importer and a fake EIA."""
    report = fuels_eia.refresh(snapshots, fuels_sources.CONTENT_DIR, fuels_fakes.FAKE_KEY, None,
                               fuels_fakes.FakeEia(data, **fake_options).client(), lambda: retrieved)
    return report["snapshot_id"]


def write(root: Path, clock=lambda: datetime.now(timezone.utc)) -> ChainFolders:
    """The world below ``root`` (see the module docstring); the copper world must already be there."""
    found = folders(root)
    answer = httpx.MockTransport(lambda request: httpx.Response(200, content=EIA_FIRST,
                                                                headers={"content-type": "text/xml"}))
    seeded = event_inbox.refresh_source(SOURCE, event_inbox.FeedFetcher(None, answer), found.inbox, clock)
    if seeded["outcome"] != "ok":
        raise SystemExit(f"the chains world's inbox was not seeded: {seeded}")
    chain_fakes.write_mechanism_files(found.fuels_content)
    shutil.copyfile(fuels_sources.CONTENT_DIR / fuels_sources.SOURCES_FILE,
                    found.fuels_content / fuels_sources.SOURCES_FILE)
    _snapshot(found.snapshots, fuels_fakes.datasets("positive", {series: A_THROUGH for series in fuels_fakes.BASES}),
              A_RETRIEVED)
    version = fuels_version(1)
    version["links"].append(dict(GAP))
    (found.content / CHAIN).mkdir(parents=True)
    (found.content / CHAIN / "v1.json").write_bytes((json.dumps(version, indent=1) + "\n").encode("utf-8"))
    chain_cli.pin_version(CHAIN, 1, clock().astimezone(timezone.utc).date(), found)
    return found


def _next_weekday(day: date) -> date:
    day += timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day


def _moved(raw: str, step: str) -> str:
    """``raw`` plus ``step`` at raw's own number of decimals."""
    places = len(raw.split(".")[1]) if "." in raw else 0
    return f"{float(raw) + float(step):.{places}f}"


def add_snapshot(root: Path, kind: str) -> str:
    """One more snapshot of ``kind`` (see the module docstring), requested a day after the latest one."""
    snapshots = folders(root).snapshots
    loaded = fuels_snapshots.load_all(snapshots)
    if loaded["state"] != "verified":
        raise SystemExit(f"the snapshots do not verify: {loaded['problem']}")
    latest = loaded["snapshots"][-1]
    data = {series: [(date.fromisoformat(day), raw) for day, raw in entry["observations"]]
            for series, entry in latest["series"].items()}
    if kind in ("revised", "later"):
        for series in COMPARED:
            day, raw = data[series][-1]
            data[series][-1] = (day, _moved(raw, "0.01" if series == "RBRTE" else "0.001"))
    if kind in ("new", "later"):
        for series, rows in data.items():
            day, raw = rows[-1]
            rows.append((_next_weekday(day), _moved(raw, "0.5" if series in ("RBRTE", "RWTC") else "0.02")))
    retrieved = datetime.fromisoformat(latest["retrieved_at"]) + timedelta(days=1)
    last = max(rows[-1][0] for rows in data.values())
    if retrieved.date() <= last:
        retrieved = datetime(last.year, last.month, last.day, 14, tzinfo=timezone.utc) + timedelta(days=1)
    refused = {REFUSED: {"units": "$/BBL"}} if kind == "partial" else {}
    return _snapshot(snapshots, data, retrieved, rows=refused)


def drop_snapshot(root: Path, snapshot_id: str) -> None:
    if not SNAPSHOT_ID.fullmatch(snapshot_id):
        raise SystemExit(f"{snapshot_id!r} is not a snapshot id")
    path = folders(root).snapshots / f"{snapshot_id}.json"
    if not path.is_file():
        raise SystemExit(f"no snapshot {snapshot_id} below {root}")
    path.unlink()


def edit_content(root: Path, change: str) -> None:
    """One edit of the world's SYNTHETIC mechanism content (see the module docstring)."""
    content = folders(root).fuels_content
    if CHANGES[change] is None:
        chain_fakes.write_mechanism_files(content)
        return
    field, text = CHANGES[change]
    try:
        chain_fakes.edit_content(content, fuels_mechanisms.DRIVERS_FILE, "refining", field, 0, text)
    except ValueError as problem:
        raise SystemExit(str(problem)) from None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("write", "add-snapshot", "drop-snapshot", "edit-content"):
        command = commands.add_parser(name)
        command.add_argument("--root", type=Path, required=True, help="the folder the server serves")
        if name == "add-snapshot":
            command.add_argument("--kind", choices=KINDS, required=True)
        if name == "drop-snapshot":
            command.add_argument("--id", required=True, help="the snapshot's id (its file name without .json)")
        if name == "edit-content":
            command.add_argument("--change", choices=list(CHANGES), required=True)
    args = parser.parse_args()
    if args.command == "write":
        write(args.root)
    elif args.command == "add-snapshot":
        print(add_snapshot(args.root, args.kind))
    elif args.command == "drop-snapshot":
        drop_snapshot(args.root, args.id)
    else:
        edit_content(args.root, args.change)


if __name__ == "__main__":
    main()
