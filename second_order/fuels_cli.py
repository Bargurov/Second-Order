"""The fuels operator commands (python -m second_order fuels ...). Neither report ever carries a price value."""
import argparse
from datetime import date, datetime, timezone
import hashlib
from pathlib import Path
import re

from . import fuels_snapshots, fuels_sources, fuels_view, fuels_weekly_snapshots, fuels_weekly_sources
from .fred import ImportRefused

NEXT = "python -m second_order fuels status"
_PLAIN = re.compile(r"-?[0-9]+(\.[0-9]+)?")


def _expected(text: str) -> tuple[date, str]:
    """--expect WEEK=VALUE: the week ending (YYYY-MM-DD) and a plain decimal; anything else is the parser's exit 2."""
    week, _, value = text.partition("=")
    try:
        day = date.fromisoformat(week)
    except ValueError:
        day = None
    if day is None or not _PLAIN.fullmatch(value):
        raise argparse.ArgumentTypeError("expected WEEK=VALUE, e.g. 2026-11-27=106809")
    return day, value


def add_commands(commands: argparse._SubParsersAction) -> None:
    fuels = commands.add_parser("fuels", help="The fuels page: refresh its EIA snapshot and read its status")
    actions = fuels.add_subparsers(dest="fuels_action", required=True)
    refresh = actions.add_parser("refresh", help="Request the five EIA spot series and the fifteen weekly series once "
                                                 "and append a snapshot of each; uses EIA_API_KEY when set, else the key stored by `fuels key set`")
    only_one = refresh.add_mutually_exclusive_group()  # --start is the price window, which --weekly-only never asks
    only_one.add_argument("--start", type=date.fromisoformat,
                          help="First observation date of the prices, YYYY-MM-DD (the weekly half has its own window)")
    only_one.add_argument("--weekly-only", action="store_true",
                          help="Request only the fifteen weekly series and append their snapshot; no price is requested "
                               "or written. For a run whose price half failed")
    refresh.add_argument("--series", choices=sorted(fuels_weekly_sources.SERIES.values()), metavar="ID",
                         help="With --weekly-only: request this one weekly series and write a file that holds it alone; "
                              "the other series keep their files. One of: "
                              + ", ".join(sorted(fuels_weekly_sources.SERIES.values())))
    refresh.add_argument("--history-file", action="store_true",
                         help="With --series: read that series from EIA's official history file "
                              "(https://www.eia.gov/dnav/pet/hist_xls/<ID>w.xls) instead of the API; no key is read. "
                              "The exact file is kept in the folder `weekly-files` beside the weekly folder")
    refresh.add_argument("--expect", type=_expected, metavar="WEEK=VALUE",
                         help="With --history-file: write nothing unless the file holds VALUE (a plain decimal) for "
                              "the week ending WEEK (YYYY-MM-DD)")
    refresh.set_defaults(refresh_parser=refresh)  # a flag without the one it needs is refused in _run, exit 2
    status = actions.add_parser("status", help="Snapshot and note states, dates and counts; never a value")
    for sub in (refresh, status):
        sub.add_argument("--snapshots", type=Path, default=fuels_snapshots.SNAPSHOTS_DIR)
        sub.add_argument("--weekly-snapshots", type=Path, default=None, metavar="PATH",
                         help="The weekly snapshot folder (default: the folder `weekly` beside --snapshots)")
        sub.add_argument("--content", type=Path, default=fuels_sources.CONTENT_DIR)
    longer = actions.add_parser("long-history", help="Write the full length of a weekly series from the history file "
                                                     "already kept (no network, no key); prints counts, never a value")
    longer.add_argument("--series", required=True, choices=sorted(fuels_weekly_sources.SERIES.values()), metavar="ID",
                        help="The weekly series, one of: " + ", ".join(sorted(fuels_weekly_sources.SERIES.values())))
    longer.add_argument("--snapshots", type=Path, default=fuels_snapshots.SNAPSHOTS_DIR)
    longer.add_argument("--weekly-snapshots", type=Path, default=None, metavar="PATH",
                        help="The weekly snapshot folder (default: the folder `weekly` beside --snapshots)")
    longer.add_argument("--content", type=Path, default=fuels_sources.CONTENT_DIR)
    key = actions.add_parser("key", help="The EIA key kept in Windows Credential Manager; it is never printed")
    key_actions = key.add_subparsers(dest="key_action", required=True)
    key_actions.add_parser("set", help="Store the key once, typed twice at a hidden prompt; refreshes nothing")
    key_actions.add_parser("replace", help="Store a new key in place of the stored one, typed twice, hidden")
    key_actions.add_parser("delete", help="Remove the stored key")
    key_actions.add_parser("status", help="Whether a key is stored and whether EIA_API_KEY is set; never the key")


def refresh_report(snapshots: Path, content: Path, api_key: str, start: date | None, client=None,
                   clock=lambda: datetime.now(timezone.utc), weekly: Path | None = None) -> dict:
    """The price half, then the weekly half. A price abort raises, with the weekly half never requested; a weekly abort
    keeps the price file and is reported with complete false."""
    from .fuels_eia import refresh  # The only network path; loaded only here.
    try:
        report = refresh(snapshots, content, api_key, start, client, clock)
    except ImportRefused as exc:
        raise ImportRefused(f"{exc}; nothing was written and the weekly figures were not requested") from None
    half = _weekly_half(snapshots, content, api_key, client, clock, weekly)
    return {**report, "weekly": half, "complete": half["state"] == "written", "next": NEXT}


def weekly_report(snapshots: Path, content: Path, api_key: str, client=None,
                  clock=lambda: datetime.now(timezone.utc), weekly: Path | None = None,
                  series: str | None = None) -> dict:
    """`fuels refresh --weekly-only`: the weekly half alone, as refresh_report runs it; no price is requested. With
    `series` (`--series`) only that series is requested, and the run is complete only when it is stored."""
    half = _weekly_half(snapshots, content, api_key, client, clock, weekly, series)
    complete = half["state"] == "written" and (series is None or half["series"][series]["state"] == "stored")
    return {"prices": {"state": "not_requested"}, "weekly": half, "complete": complete, "next": NEXT}


def _weekly_half(snapshots: Path, content: Path, api_key: str, client, clock, weekly: Path | None,
                 series: str | None = None) -> dict:
    """The weekly half (or its one series): written with its report, or aborted with its problem and nothing written."""
    from .fuels_weekly_eia import refresh_weekly  # The weekly network path; loaded only here.
    folder = fuels_weekly_snapshots.weekly_folder(snapshots) if weekly is None else weekly
    try:
        return {"state": "written", **refresh_weekly(folder, content, api_key, client, clock, series=series)}
    except (ImportRefused, fuels_sources.FuelsRefused, OSError, ValueError) as exc:
        return {"state": "aborted", "problem": f"{exc}; nothing was written for the weekly half"}


def history_file_report(snapshots: Path, content: Path, series: str, client=None,
                        clock=lambda: datetime.now(timezone.utc), weekly: Path | None = None,
                        expect: tuple[date, str] | None = None) -> dict:
    """`fuels refresh --weekly-only --series ID --history-file`: the series from EIA's history file, no key read and no
    price requested; complete only when it is stored."""
    from .fuels_weekly_file import import_history_file  # The history file's network path; loaded only here.
    folder = fuels_weekly_snapshots.weekly_folder(snapshots) if weekly is None else weekly
    try:
        half = {"state": "written", **import_history_file(folder, content, series, client, clock, expect)}
    except (ImportRefused, fuels_sources.FuelsRefused, OSError, ValueError) as exc:
        half = {"state": "aborted", "problem": f"{exc}; nothing was written for the weekly half"}
    complete = half["state"] == "written" and half["series"][series]["state"] == "stored"
    return {"prices": {"state": "not_requested"}, "weekly": half, "complete": complete, "next": NEXT}


def _copy_state(folder: Path, block: dict) -> str:
    """Whether the history file a 0.3 file names is still kept, byte for byte: matches, missing or changed."""
    path = fuels_weekly_snapshots.files_folder(folder) / f"{block['sha256']}.xls"
    try:
        data = path.read_bytes()
    except OSError:
        return "missing"
    return "matches" if hashlib.sha256(data).hexdigest() == block["sha256"] else "changed"


def weekly_status(folder: Path) -> dict:
    """The weekly store's state, its newest file, and each series of the record from its own newest file (the newest
    that requested it: a one-series file speaks for its series alone), with that file's source (api or history_file)
    and, for a history file, whether its kept copy still matches; and every history file in the store (`history_files`,
    oldest first: id, series, retrieval time, SHA-256 and its copy's state), so a copy stays checked once a later file
    is its series' newest. Never a value."""
    loaded = fuels_weekly_snapshots.load_weekly(folder)
    latest = None
    if loaded["snapshots"]:
        snapshot = loaded["snapshots"][-1]
        series = {}
        for series_id in fuels_weekly_sources.SERIES.values():
            own = fuels_weekly_snapshots.newest_for(loaded["snapshots"], series_id)
            entry = own["series"].get(series_id) if own else None
            observations = entry["observations"] if entry else []
            block = fuels_weekly_snapshots.source_file(own) if own else None
            series[series_id] = {"state": entry["state"] if entry else "missing",
                                 "last_week": observations[-1][0] if observations else None,
                                 "rows": len(observations), "snapshot_id": own["snapshot_id"] if own else None,
                                 "retrieved_at": own["retrieved_at"] if own else None,
                                 "source": None if own is None else "history_file" if block else "api",
                                 "copy": _copy_state(folder, block) if block else None}
        latest = {"snapshot_id": snapshot["snapshot_id"], "retrieved_at": snapshot["retrieved_at"], "series": series}
    history_files = []  # every history file, its series' newest or not: each kept copy stays checked
    for snapshot in loaded["snapshots"]:
        block = fuels_weekly_snapshots.source_file(snapshot)
        if block is not None:
            history_files.append({"snapshot_id": snapshot["snapshot_id"], "series": snapshot["series_requested"][0],
                                  "retrieved_at": snapshot["retrieved_at"], "sha256": block["sha256"],
                                  "copy": _copy_state(folder, block)})
    return {"snapshots": len(loaded["snapshots"]), "state": loaded["state"], "problem": loaded["problem"],
            "latest": latest, "history_files": history_files}


def long_history_report(snapshots: Path, content: Path, series: str, weekly: Path | None = None) -> dict:
    """`fuels long-history`: identities, dates and counts of the long history written; never a value."""
    from .fuels_weekly_file import import_long_history  # The writer reads the xls with xlrd; loaded only here.
    folder = fuels_weekly_snapshots.weekly_folder(snapshots) if weekly is None else weekly
    done = import_long_history(folder, content, series)
    return {**done, "absent_fridays": len(done["absent_fridays"]), "series": series, "next": NEXT}


def status_report(content: Path, snapshots: Path, weekly: Path | None = None) -> dict:
    page = fuels_view.view(content, snapshots)
    snapshot, barrel = page["snapshot"], page["barrel"]
    latest = None
    if snapshot["id"]:
        latest = {"snapshot_id": snapshot["id"], "retrieved_at": snapshot["retrieved_at"],
                  "retrieved_on": snapshot["retrieved_on"], "provider": snapshot["provider"], "barrel_date": barrel["date"],
                  "previous_date": barrel["previous_date"], "barrel_state": barrel["state"],
                  "series": {row["series_id"]: {"state": row["state"],
                                                "last_date": row["latest"]["date"] if row["latest"] else None,
                                                "publication_date":
                                                    row["latest"]["published_on"] if row["latest"] else None}
                             for row in page["series"]}}
    notes = [{key: note[key] for key in ("number", "state", "snapshot_id", "observation_date")}
             for note in page["notes"]]
    return {"snapshots": len(page["snapshots"]), "state": snapshot["state"], "problem": snapshot["problem"],
            "latest": latest, "notes": notes,
            "weekly": weekly_status(fuels_weekly_snapshots.weekly_folder(snapshots) if weekly is None else weekly)}


def run(args: argparse.Namespace) -> dict:
    """A refusal leaves as ImportRefused, so main() prints "Failed: <message>" rather than a traceback."""
    try:
        return _run(args)
    except fuels_sources.FuelsRefused as exc:
        raise ImportRefused(str(exc)) from None


def _run(args: argparse.Namespace) -> dict:
    if args.fuels_action == "refresh":  # each exits 2, before any key or request
        if args.series and not args.weekly_only:
            args.refresh_parser.error("argument --series: needs --weekly-only")
        if args.history_file and not args.series:
            args.refresh_parser.error("argument --history-file: needs --series")
        if args.expect is not None and not args.history_file:
            args.refresh_parser.error("argument --expect: needs --history-file")
        if args.history_file:  # EIA's history file: the key is never read
            return history_file_report(args.snapshots, args.content, args.series, weekly=args.weekly_snapshots,
                                       expect=args.expect)
    if args.fuels_action == "status":
        return status_report(args.content, args.snapshots, args.weekly_snapshots)
    if args.fuels_action == "long-history":
        return long_history_report(args.snapshots, args.content, args.series, args.weekly_snapshots)
    from . import fuels_key  # The key's store: loaded only by `fuels key` and `fuels refresh`.
    if args.fuels_action == "key":
        return fuels_key.run(args.key_action)
    api_key, source = fuels_key.refresh_key()
    if args.weekly_only:
        return {**weekly_report(args.snapshots, args.content, api_key, weekly=args.weekly_snapshots,
                                series=args.series), "key_from": source}
    return {**refresh_report(args.snapshots, args.content, api_key, args.start,
                                  weekly=args.weekly_snapshots), "key_from": source}
