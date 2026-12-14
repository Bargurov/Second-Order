"""The active manual event's real version 1 to version 2, replayed on copies of a folder's stored data (ruling R10), for
tests/review_browser_server.py --event-replay SOURCE and frontend/tests/browser/event-follow-replay.mjs. Not a test
module. SOURCE (the main folder) is only read: its data/event-inbox/**, data/fuels/snapshots/*.json and
data/fuels/weekly/*.json, to copy them and to compare each copy's SHA-256 with its own. Every file is written below the
root it is given.

The replay is version 1 to version 2 whatever later versions the committed index lists: each index it writes holds the
committed entries of the versions its stage needs. Its copies hold the stored data as it stood for that update: every
Inbox file, and each price and weekly snapshot retrieved no later than the newest snapshot version 2 cites (its as_of).
A snapshot retrieved later, such as WDISTUS1 through the week ending 27 Nov 2026 read from EIA's history file on 3 Dec
2026, is left out and recorded, so it changes no stage and raises no "Newer data is held" in the controls below.

stage(source, root) writes:
- root/data/event-inbox/**, root/data/fuels/snapshots/*.json and root/data/fuels/weekly/*.json: copies of the source's
  files as above, each verified by its SHA-256 against its source (ReplayRefused otherwise, so nothing is served);
- root/content/events/refinery-runs-and-distillate/: v1.json, byte-identical to this checkout's committed one, and
  index.json, the committed index with version 1's entry only;
- root/staged/v2/: v2.json, byte-identical to the committed one, and index.json, the committed index with the entries
  of versions 1 and 2 (byte-identical to the committed index while it lists only those);
- root/staged/same-data/fuels-snapshots/ and fuels-weekly/: the price and weekly snapshots version 2 cites, their
  payloads written again through the snapshot writer (fuels_snapshots.write) with retrieved_at one day later and
  retrieved_on, its New York date, as the writers derive it: new ids, the same observations;
- root/staged/v3/: v3.json, version 2 citing those two snapshots at the same series and dates, and index.json with
  the committed entries of versions 1 and 2 and this one. It exists below the root only and is never committed; a
  committed version 3 is not used;
- root/staged/uncited/fuels-snapshots/ and fuels-weekly/: the same two payloads written again through the snapshot
  writer, retrieved two days later, each with one observation more of one series version 2 does not cite (UNCITED: WTI
  the next weekday, crude oil input the next week), its value the series' last one repeated. These added observations
  are SYNTHETIC; nothing else in the payloads changes;
- root/stage.json: what was staged, with the copies' SHA-256 list, as_of and the snapshots left out (path, SHA-256,
  bytes, retrieved_at), and manual_event_view.check on the copy as served.

`python tests/event_follow_replay.py check ROOT` prints manual_event_view.check on ROOT's copy as it stands now.
"""
from datetime import date, datetime, timedelta
import hashlib
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
from second_order import (bis_snapshot, fuels_snapshots, fuels_sources, fuels_weekly_snapshots,  # noqa: E402
                          manual_event_view, manual_events, store)
from second_order.data import ny_date  # noqa: E402

EVENT = "refinery-runs-and-distillate"
CONTENT = manual_events.EVENTS_DIR / EVENT  # This checkout's committed event.
INBOX, SNAPSHOTS, WEEKLY = Path("data/event-inbox"), Path("data/fuels/snapshots"), Path("data/fuels/weekly")
STAGED, STAGE_FILE = "staged", "stage.json"
FOLDERS = {"price": ("fuels-snapshots", SNAPSHOTS), "weekly": ("fuels-weekly", WEEKLY)}
UNCITED = {"price": "RWTC", "weekly": "WCRRIUS2"}  # WTI spot and crude oil input: series version 2 does not cite.
WEEKLY_VERSIONS = (fuels_weekly_snapshots.SNAPSHOT_VERSION, fuels_weekly_snapshots.SERIES_SNAPSHOT_VERSION)


class ReplayRefused(Exception):
    pass


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _json(path: Path) -> dict:
    return json.loads(path.read_bytes().decode("utf-8"))


def _write_json(path: Path, value: dict) -> None:
    """As the committed event files are written: indent 1, UTF-8, LF, one final newline."""
    path.write_bytes((json.dumps(value, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))


def _held(source: Path) -> None:
    """Refuses a source without its three folders."""
    missing = [folder.as_posix() for folder in (INBOX, SNAPSHOTS, WEEKLY) if not (Path(source) / folder).is_dir()]
    if missing:
        raise ReplayRefused(f"{source} holds no {', '.join(missing)}")


def retrieved(path: Path) -> datetime:
    """When the snapshot file ``path`` says it was retrieved. Refuses a file that does not say so in a form the
    snapshot writers write (an ISO time with its offset)."""
    try:
        moment = datetime.fromisoformat(_json(path)["retrieved_at"])
    except (ValueError, KeyError, TypeError):
        moment = None
    if moment is None or moment.tzinfo is None:
        raise ReplayRefused(f"{path.name} does not say when it was retrieved")
    return moment


def _snapshots(source: Path) -> list[Path]:
    return [path for folder in (SNAPSHOTS, WEEKLY) for path in (source / folder).glob("*.json") if path.is_file()]


def sources(source: Path, as_of: datetime | None = None) -> list[Path]:
    """The source files the replay copies, relative to ``source``, sorted: every Inbox file, and every price and weekly
    snapshot, or with ``as_of`` each one retrieved no later than it. Refuses a source without its three folders, and,
    with ``as_of``, a snapshot that does not say when it was retrieved."""
    source = Path(source)
    _held(source)
    files = [path for path in (source / INBOX).rglob("*") if path.is_file()]
    files += [path for path in _snapshots(source) if as_of is None or retrieved(path) <= as_of]
    return sorted(path.relative_to(source) for path in files)


def left_out(source: Path, as_of: datetime) -> list[dict]:
    """The price and weekly snapshots retrieved after ``as_of``, which the replay does not copy: [{"path", "sha256",
    "bytes", "retrieved_at"}], sorted by path."""
    source = Path(source)
    later = [(path, retrieved(path)) for path in _snapshots(source)]
    return [{"path": path.relative_to(source).as_posix(), "sha256": _sha(path), "bytes": path.stat().st_size,
             "retrieved_at": moment.isoformat()}
            for path, moment in sorted(later, key=lambda one: one[0].relative_to(source).as_posix()) if moment > as_of]


def _copy(origin: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(origin, target)


def verify(source: Path, root: Path, as_of: datetime | None = None) -> list[dict]:
    """Each copied source file's copy below ``root`` (sources(source, as_of)): [{"path", "sha256", "bytes"}], the
    copy's SHA-256 equal to its source's. Raises ReplayRefused for a copy that is missing or differs."""
    found = []
    for relative in sources(source, as_of):
        copy = Path(root) / relative
        if not copy.is_file():
            raise ReplayRefused(f"{relative.as_posix()} was not copied")
        digest = _sha(copy)
        if digest != _sha(Path(source) / relative):
            raise ReplayRefused(f"the copy of {relative.as_posix()} does not have its source's SHA-256")
        found.append({"path": relative.as_posix(), "sha256": digest, "bytes": copy.stat().st_size})
    return found


def folders(root: Path) -> manual_events.Folders:
    """The folders the review server reads below a staged root (its events, its copies and the committed fuels
    content)."""
    root = Path(root)
    return manual_events.Folders(events=root / "content" / "events", inbox=root / INBOX,
                                 fuels_content=fuels_sources.CONTENT_DIR, fuels_snapshots=root / SNAPSHOTS,
                                 fuels_weekly=root / WEEKLY)


def check(root: Path) -> dict:
    """manual_event_view.check on the staged copy as it stands now."""
    return manual_event_view.check(folders(root), EVENT)


def _next(day: str, weekly: bool) -> str:
    """The observation date after ``day``: a week later for a weekly series, else the next weekday."""
    after = date.fromisoformat(day) + timedelta(days=7 if weekly else 1)
    while after.weekday() >= 5:
        after += timedelta(days=1)
    return after.isoformat()


def written_again(stored: Path, folder: Path, later: timedelta, extend: tuple[str, ...] = ()) -> dict:
    """The snapshot file ``stored`` written again into ``folder`` through the snapshot writer (fuels_snapshots.write),
    retrieved ``later`` after it, with retrieved_on its New York date as the writers derive it, and each series of
    ``extend`` given one observation more after its last (the next week for a weekly snapshot, else the next weekday),
    its value the last one repeated; nothing else changes. {"cited", "again", "retrieved_at": [before, after], "added":
    {series: [day, value]}}. Refuses a file the writer would not write as it is, and a series of ``extend`` the file does
    not store with observations: the payload's form is kept, never invented."""
    payload = _json(stored)
    if hashlib.sha256(store.canonical(payload).encode("utf-8")).hexdigest() != stored.stem:
        raise ReplayRefused(f"{stored.name} is not as the snapshot writer writes it")
    weekly = payload.get("snapshot_version") in WEEKLY_VERSIONS
    added = {}
    for series in extend:
        entry = (payload.get("series") or {}).get(series)
        rows = entry.get("observations") if isinstance(entry, dict) and entry.get("state") == "stored" else None
        if not isinstance(rows, list) or not rows:
            raise ReplayRefused(f"{stored.name} stores no observations of {series}")
        added[series] = [_next(rows[-1][0], weekly), rows[-1][1]]
        rows.append(list(added[series]))
    moment = datetime.fromisoformat(payload["retrieved_at"]) + later
    snapshot_id, _ = fuels_snapshots.write(folder, {**payload, "retrieved_at": moment.isoformat(),
                                                    "retrieved_on": ny_date(moment).isoformat()})
    return {"cited": stored.stem, "again": snapshot_id, "retrieved_at": [payload["retrieved_at"], moment.isoformat()],
            "added": added}


def stage(source: Path, root: Path, content: Path = CONTENT) -> dict:
    """The replay's files below ``root`` (see the module notes) from ``source``'s stored data and ``content``, the
    committed event folder; returns what stage.json records. Raises ReplayRefused."""
    source, root, content = Path(source).resolve(), Path(root).resolve(), Path(content)
    if root == source or root.is_relative_to(source) or source.is_relative_to(root):
        raise ReplayRefused("the root must lie outside the source, and the source outside the root")
    if any((root / name).exists() for name in ("data", "content", STAGED, STAGE_FILE)):
        raise ReplayRefused(f"{root} is already staged")
    _held(source)
    index = _json(content / manual_events.INDEX)
    entries = index["versions"][:2]  # The committed entries of versions 1 and 2, whatever versions follow them.
    if [entry.get("version") for entry in entries] != [1, 2]:
        raise ReplayRefused("the committed index does not list versions 1 and 2 first; the replay is 1 to 2")
    v2 = _json(content / "v2.json")
    cited = {}
    for kind, (_, stored) in FOLDERS.items():
        ids = sorted({entry["snapshot"] for entry in v2["measured"] if entry["kind"] == kind})
        if len(ids) != 1 or not (source / stored / f"{ids[0]}.json").is_file():
            raise ReplayRefused(f"version 2 cites {ids} as its {kind} snapshots; the replay needs one that is held")
        if any(entry["series"] == UNCITED[kind] for entry in v2["measured"]):
            raise ReplayRefused(f"version 2 cites {UNCITED[kind]}; the uncited stage needs a series it does not cite")
        cited[kind] = stored / f"{ids[0]}.json"
    as_of = max(retrieved(source / path) for path in cited.values())
    for relative in sources(source, as_of):
        _copy(source / relative, root / relative)
    copies = verify(source, root, as_of)
    later = left_out(source, as_of)
    event = root / "content" / "events" / EVENT
    event.mkdir(parents=True)
    shutil.copyfile(content / "v1.json", event / "v1.json")
    _write_json(event / manual_events.INDEX, {**index, "versions": entries[:1]})
    staged = root / STAGED
    (staged / "v2").mkdir(parents=True)
    shutil.copyfile(content / "v2.json", staged / "v2" / "v2.json")
    _write_json(staged / "v2" / manual_events.INDEX, {**index, "versions": entries})
    same, uncited = {}, {}
    for kind, (folder, _) in FOLDERS.items():
        same[kind] = written_again(root / cited[kind], staged / "same-data" / folder, timedelta(days=1))
        uncited[kind] = {"series": UNCITED[kind], **written_again(
            root / cited[kind], staged / "uncited" / folder, timedelta(days=2), (UNCITED[kind],))}
    moved = {one["cited"]: one["again"] for one in same.values()}
    v3 = {**v2, "version": 3, "previous_version": 2,
          "measured": [{**entry, "snapshot": moved.get(entry["snapshot"], entry["snapshot"])}
                       for entry in v2["measured"]]}
    try:
        manual_events.check_version(v3, EVENT, 3, f"{EVENT}/v3.json")
    except manual_events.EventRefused as problem:
        raise ReplayRefused(problem.message) from None
    v3_sha256 = bis_snapshot.sha256(bis_snapshot.canonical(v3))
    published = ny_date(datetime.fromisoformat(same["price"]["retrieved_at"][1])).isoformat()
    (staged / "v3").mkdir()
    _write_json(staged / "v3" / "v3.json", v3)
    _write_json(staged / "v3" / manual_events.INDEX, {**index, "versions": [*entries, {
        "version": 3, "file": "v3.json", "sha256": v3_sha256, "published_on": published, "reviewed_on": None}]})
    record = {"event": EVENT, "source": str(source), "root": str(root), "copies": copies, "as_of": as_of.isoformat(),
              "left_out": later,
              "content": {name: _sha(event / name) for name in ("v1.json", manual_events.INDEX)},
              "staged": {path.relative_to(staged).as_posix(): _sha(path)
                         for path in sorted(staged.rglob("*")) if path.is_file()},
              "same_data": same, "uncited": uncited, "v3": {"sha256": v3_sha256, "published_on": published},
              "check": check(root)}
    (root / STAGE_FILE).write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n", encoding="utf-8",
                                   newline="\n")
    return record


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] != "check":
        print("usage: python tests/event_follow_replay.py check ROOT", file=sys.stderr)
        return 2
    print(json.dumps(check(Path(argv[1])), indent=1))  # ASCII escapes: a Windows console prints them all.
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
