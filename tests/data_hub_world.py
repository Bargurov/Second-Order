"""A SYNTHETIC world of EIA folders for the Data Hub's tests, in a temporary root. Not a test module. Every file is
written by the existing fakes (fuels_fakes, fuels_weekly_fakes, round_world); nothing here reads or writes the real
data/ folder.

write_hub_world(root) returns {"folders": Folders, "ids": {...}, "price_windows": ..., ...} holding:
  two price snapshots of different windows (the newer starts later), a full weekly file and a one-series file (the
  mixed store), a history-file vintage of the same weekly series, and one refused weekly series.
edited_record copies a source record with one series' fields edited: a record as it stood before an edit, one edited
since, or (with a field the loader refuses) one that cannot be read.
"""
import dataclasses
import json
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run as a script: import the project from the repo root
import cbs_fakes
import fred_fixtures
import fuels_fakes
import market_fakes
import fuels_weekly_fakes
import round_world
from second_order import (cbs_cpi, fuels_sources, fuels_weekly_snapshots, market_package, market_retrieval,
                          market_store)
from second_order.fred import import_snapshot
from second_order.fuels_eia import refresh as refresh_prices
from second_order.package_snapshots import import_package
from second_order.store import open_store
from second_order.data_hub_sources import Folders

UTC = timezone.utc
OLDER_PRICES = datetime(2026, 11, 6, 14, tzinfo=UTC)
NEWER_PRICES = datetime(2026, 11, 13, 14, tzinfo=UTC)
OLDER_START, NEWER_START = date(2026, 10, 1), date(2026, 10, 20)
HISTORY_RETRIEVED = datetime(2026, 11, 23, 15, tzinfo=UTC)
HISTORY_RELEASE = "11/25/2026"  # as the file states it; the snapshot keeps 2026-11-25
HISTORY_LAST_MODIFIED = "Wed, 02 Dec 2026 15:39:05 GMT"
HISTORY_WEEKS = {"2026-11-06": "5", "2026-11-13": "6", "2026-11-20": None}  # SYNTHETIC; EIA's null on the last
REFUSED_SERIES = "WCRRIUS2"
PRICES_FILE, WEEKLY_FILE = fuels_sources.SOURCES_FILE, "weekly-sources.json"


def edited_record(content: Path, folder: Path, name: str, series_id: str, **fields) -> Path:
    """A copy of the source records in `content` into `folder` (made here) whose file `name` gives `series_id` the
    SYNTHETIC `fields`. Returns the folder."""
    folder = Path(folder)
    folder.mkdir(parents=True)
    for each in (PRICES_FILE, WEEKLY_FILE):
        shutil.copyfile(Path(content) / each, folder / each)
    doc = json.loads((folder / name).read_text(encoding="utf-8"))
    next(entry for entry in doc["series"] if entry["series_id"] == series_id).update(fields)
    (folder / name).write_bytes(json.dumps(doc).encode("utf-8"))
    return folder


def write_prices(snapshots: Path, retrieved: datetime, start: date, content: Path | None = None,
                 data: dict | None = None) -> str:
    """One SYNTHETIC price snapshot (fuels_fakes.write_snapshot's way), taken under the source record in `content`
    (default the committed one) from the fake's `data` (default its positive variant). Returns the snapshot id."""
    fake = fuels_fakes.FakeEia(data or fuels_fakes.datasets())
    return refresh_prices(snapshots, content or fuels_sources.CONTENT_DIR, fuels_fakes.FAKE_KEY, start, fake.client(),
                          lambda: retrieved)["snapshot_id"]


def write_hub_world(root: Path, older_record: Path | None = None) -> dict:
    """Write the world under `root` (which must be empty or absent) and return it. With `older_record` the older price
    snapshot is taken under that source record instead of the committed one."""
    root = Path(root)
    content = root / "fuels-content"
    content.mkdir(parents=True)
    for name in (PRICES_FILE, WEEKLY_FILE):
        shutil.copyfile(fuels_sources.CONTENT_DIR / name, content / name)
    snapshots = root / "data" / "fuels" / "snapshots"
    weekly = fuels_weekly_snapshots.weekly_folder(snapshots)
    market = root / "data" / "market"
    market.mkdir(parents=True)
    ids = {
        "prices_older": write_prices(snapshots, OLDER_PRICES, OLDER_START, older_record),
        "prices_newer": fuels_fakes.write_snapshot(snapshots, retrieved=NEWER_PRICES, start=NEWER_START),
    }
    ids["weekly_full"], ids["weekly_one"] = fuels_weekly_fakes.write_mixed_store(weekly)
    ids["weekly_history"] = round_world.write_weekly(weekly, HISTORY_RETRIEVED, HISTORY_WEEKS, history_file=True,
                                                     release=HISTORY_RELEASE)
    ids["weekly_refused"] = round_world.write_weekly(weekly, HISTORY_RETRIEVED, {}, series_id=REFUSED_SERIES,
                                                     state="refused", alone=True)
    folders = Folders(fuels_content=content, fuels_snapshots=snapshots, fuels_weekly=weekly, market=market,
                      store=None, cbs=None)
    return {"folders": folders, "ids": ids, "refused_series": REFUSED_SERIES, "history_series": round_world.SERIES_ID,
            "history_last_modified": HISTORY_LAST_MODIFIED,
            "price_older_window": [OLDER_START.isoformat(), "2026-11-06"],
            "price_newer_window": [NEWER_START.isoformat(), "2026-11-13"]}


# ---- the rates and CBS worlds (Task 4) -------------------------------------------------------------------------
# Everything below is SYNTHETIC: the packages come from market_fakes, the FRED snapshot from fred_fixtures, the CBS
# folder from cbs_fakes through cbs_cpi.refresh. No value is real.

TWO, TEN, FRED_TWO = "RIFLGFCY02_N.B", "RIFLGFCY10_N.B", "DGS2"
ND_THEN_VALUE = date(2026, 9, 15)  # ND in the first package, a number in the second
REVISED_DAY = date(2026, 9, 16)  # a number in both, revised in the second
REVISED_TEXT = "1.23"
FRED_SENTINEL = "9.87"  # SYNTHETIC: a later task proves it never reaches a reply
FRED_SENTINEL_DAY = date(2026, 9, 17)
PACKAGE_FIRST, PACKAGE_SECOND = datetime(2026, 10, 9, 22, tzinfo=UTC), datetime(2026, 10, 16, 22, tzinfo=UTC)
LAST_MODIFIED = {"first": "Thu, 08 Oct 2026 20:15:08 GMT", "second": "Thu, 15 Oct 2026 20:12:41 GMT"}
PREPARED = {"first": "2026-10-08T15:40:02", "second": "2026-10-15T15:41:10"}
RATES_START = date(2026, 9, 1)


def keep_package_with_header(market: Path, package: bytes, requested: datetime, last_modified: str) -> str:
    """market_fakes.keep_package, but the acquisition record keeps the server's Last-Modified header (SYNTHETIC)."""
    digest = market_fakes.market_context.sha256(package)
    requested = requested.astimezone(UTC)
    package_id = f"p{requested:%Y%m%dT%H%M%S%f}Z-{digest[:12]}"
    staging = market_store.package_staging(market)
    (staging / market_package.PACKAGE_FILE).write_bytes(package)
    entries, findings = market_package.check_archive(staging / market_package.PACKAGE_FILE)
    headers = {"content-type": "application/x-zip-compressed", "content-length": str(len(package)),
               "content-encoding": None, "date": format_datetime(requested, usegmt=True),
               "last-modified": last_modified, "etag": None}
    market_store.write_package(market, staging, {
        "package_record_version": market_package.PACKAGE_RECORD_VERSION, "package_id": package_id,
        "source": market_package.SOURCE_ID, "url": market_package.PACKAGE_URL,
        "acquisition_method": "SYNTHETIC: written directly by the test, as an operator's one-off acquisition records it",
        "approval": {"approval_id": "synthetic-one-off", "requests": 1},
        "requested_at": requested.isoformat(timespec="microseconds"),
        "received_at": (requested + timedelta(seconds=1)).isoformat(timespec="microseconds"), "http_status": 200,
        "http_version": "HTTP/1.1", "response_headers": {key: value for key, value in headers.items() if value},
        "set_cookie": {"present": False, "count": 0, "values_stored": False}, "headers": headers,
        "redirect_followed": False, "bytes": len(package), "sha256": digest,
        "client": {"library": "SYNTHETIC", "transport": "SYNTHETIC: written directly by the test",
                   "request_headers_sent": {"user-agent": "SYNTHETIC test"}},
        "archive": {"entries": entries, "entry_count": len(entries), "extracted_to_disk": False},
        "marker_findings": findings, "validation_status": "acquired_unvalidated", "note": "SYNTHETIC"})
    return package_id


def write_rates_world(root: Path, board_snapshot: bool = True, fred_snapshot: bool = True, second: bool = True) -> dict:
    """Two kept, validated H.15 packages (the second revises one day and fills the first's ND), a store with one
    board-h15 snapshot of the second and one FRED snapshot holding the sentinel "9.87". The 2-year value on
    ND_THEN_VALUE is ND in the first package and a number in the second."""
    root = Path(root)
    market, store_path = root / "data" / "market", root / "data" / "store.db"
    market.mkdir(parents=True)
    first = market_fakes.synthetic_pair(ND_THEN_VALUE)
    other = market_fakes.synthetic_pair(REVISED_DAY)
    ids = {"first": keep_package_with_header(
        market, market_fakes.release_zip(market_fakes.release_data(
            RATES_START, date(2026, 10, 8), {ND_THEN_VALUE: ("ND", first[1])}, prepared=PREPARED["first"])),
        PACKAGE_FIRST, LAST_MODIFIED["first"])}
    if second:
        ids["second"] = keep_package_with_header(
            market, market_fakes.release_zip(market_fakes.release_data(
                RATES_START, date(2026, 10, 15), {REVISED_DAY: (REVISED_TEXT, other[1])}, prepared=PREPARED["second"])),
            PACKAGE_SECOND, LAST_MODIFIED["second"])
    market_retrieval.validate_packages(market, lambda: PACKAGE_SECOND + timedelta(minutes=5))
    snapshot_ids = {}
    if board_snapshot or fred_snapshot:
        connection = open_store(str(store_path))
        try:
            if board_snapshot:
                snapshot_ids["board"] = import_package(
                    connection, ids["second" if second else "first"], RATES_START, market,
                    lambda: PACKAGE_SECOND + timedelta(hours=1))["snapshot_id"]
            if fred_snapshot:
                data = fred_fixtures.datasets(date(2026, 10, 14), {"DGS2": {FRED_SENTINEL_DAY: FRED_SENTINEL}},
                                              first=RATES_START)
                snapshot_ids["fred"] = import_snapshot(
                    connection, fred_fixtures.FAKE_KEY, RATES_START, date(2026, 10, 15),
                    fred_fixtures.FakeFred(data, date(2026, 10, 15)).client(),
                    lambda: PACKAGE_SECOND + timedelta(hours=2))["snapshot_id"]
        finally:
            connection.close()
    folders = Folders(fuels_content=root / "fuels-content", fuels_snapshots=None, fuels_weekly=None, market=market,
                      store=store_path if snapshot_ids else None, cbs=None)
    return {"folders": folders, "package_ids": ids, "snapshot_ids": snapshot_ids, "series": TWO,
            "nd_then_value": ND_THEN_VALUE.isoformat(), "revised_day": REVISED_DAY.isoformat(),
            "last_modified": LAST_MODIFIED, "prepared": PREPARED}


CBS_REFRESHES = (  # SYNTHETIC: (the months CBS answers, the refresh's start and end)
    ((cbs_fakes.month(2031, 1, "100.0", "0.1", "2.0"), cbs_fakes.month(2031, 2, "100.5", "0.5", "2.1")),
     "2031-03-05T09:00:00+00:00", "2031-03-05T09:00:01+00:00"),
    ((cbs_fakes.month(2031, 1, "100.0", "0.1", "2.0"), cbs_fakes.month(2031, 2, "100.7", "0.7", "2.3"),
      cbs_fakes.month(2031, 3, "101.0", "0.3", "2.4")),
     "2031-04-05T09:00:00+00:00", "2031-04-05T09:00:01+00:00"),
)


def write_cbs_world(root: Path, refreshes=CBS_REFRESHES) -> Path:
    """A CBS folder written through cbs_cpi.refresh with SYNTHETIC answers: month 2031-02 is revised by the second.
    A refresh whose months are None gets no answer (the fake network raises), so cbs_cpi records it as failed."""
    folder = Path(root) / "cbs"
    for months, started, finished in refreshes:
        reply = OSError("SYNTHETIC: no answer") if months is None else cbs_fakes.answer(*months)
        cbs_cpi.refresh(folder, cbs_fakes.Network(reply), cbs_fakes.clock(started, finished), 3)
    return folder


# ---- the uses world (Task 5) -----------------------------------------------------------------------------------

USE_RULES_VERSION = "synthetic-rules-1"
USE_VERDICT = "supported"
USE_LEG_SECRET = "SYNTHETIC-LEG-DETAIL"  # a test proves it never reaches a citation


def write_use_rows(store_path: Path, baseline_snapshot: str, outcome_snapshot: str) -> dict:
    """Add a SYNTHETIC frozen hypothesis bound to `baseline_snapshot`, and one evaluation recorded by an assessment that
    named `outcome_snapshot`, to the store at `store_path`. Raw rows: no hypothesis is validated or evaluated."""
    hypothesis, evaluation, other = "synthetic-hypothesis-1", "synthetic-evaluation-1", "synthetic-evaluation-2"
    recorded = "2026-10-16T00:00:00+00:00"
    connection = open_store(str(store_path))
    try:
        with connection:
            connection.execute("INSERT INTO hypotheses VALUES (?,?,?,?)", (hypothesis, "synthetic-request", recorded,
                                                                          json.dumps({"synthetic": True})))
            connection.execute("INSERT INTO freeze_bindings VALUES (?,?,?)", (hypothesis, baseline_snapshot, recorded))
            for identity, verdict in ((evaluation, USE_VERDICT), (other, "contradicted")):
                connection.execute("INSERT INTO evaluations VALUES (?,?,?,?)", (
                    identity, hypothesis, recorded, json.dumps({
                        "hypothesis_id": hypothesis, "verdict": verdict, "rules": {"version": USE_RULES_VERSION},
                        "legs": [{"detail": USE_LEG_SECRET}]})))
            connection.execute("INSERT INTO assessment_actions VALUES (?,?,?,?,?)", (
                "synthetic-action-1", hypothesis, evaluation, recorded, json.dumps({
                    "baseline_snapshot_id": baseline_snapshot, "outcome_snapshot_id": outcome_snapshot,
                    "evaluation_id": evaluation})))
    finally:
        connection.close()
    return {"hypothesis": hypothesis, "evaluations": [evaluation, other]}


# ---- the view world (Task 6) -----------------------------------------------------------------------------------
# The three worlds above composed into one machine: EIA from the hub world, H.15 and FRED from the rates world, CBS from
# a SYNTHETIC folder whose months lie in 2026 (so the view's fixed clock reaches them). Uses read an empty events folder
# and the rates store's SYNTHETIC frozen hypothesis, so the fixtures never hold a real record.

VIEW_NOW = datetime(2026, 12, 14, 15, 30, tzinfo=UTC)  # SYNTHETIC fixed clock: Monday 14 Dec 2026, 10:30 in New York
VIEW_CBS = (
    ((cbs_fakes.month(2026, 8, "100.0", "0.1", "2.0"), cbs_fakes.month(2026, 9, "100.5", "0.5", "2.1")),
     "2026-10-16T09:00:00+00:00", "2026-10-16T09:00:01+00:00"),
    ((cbs_fakes.month(2026, 8, "100.0", "0.1", "2.0"), cbs_fakes.month(2026, 9, "100.7", "0.7", "2.3"),
      cbs_fakes.month(2026, 10, "101.0", "0.3", "2.4")),
     "2026-11-16T09:00:00+00:00", "2026-11-16T09:00:01+00:00"),
)


TERMS_SERIES = "RNGWHHD"  # SYNTHETIC: its older price snapshot was taken under an earlier record; its newest was not
EARLIER_BASIS = "SYNTHETIC: the basis as the record stated it before an edit."


def write_view_world(root: Path) -> dict:
    """The composed machine. Returns {"folders": Folders, "uses": UseFolders, "now", "hub", "rates", "use_rows"}. The
    older price snapshot was taken under an earlier record of TERMS_SERIES (its basis read EARLIER_BASIS), so that
    series' older vintage is flagged and its newest is not."""
    from second_order.data_hub_uses import UseFolders
    root = Path(root)
    earlier = edited_record(fuels_sources.CONTENT_DIR, root / "earlier-record", PRICES_FILE, TERMS_SERIES,
                            basis=EARLIER_BASIS)
    hub = write_hub_world(root / "hub", older_record=earlier)
    _weekly_without_the_full_file(hub)
    rates = write_rates_world(root / "rates")
    cbs = write_cbs_world(root / "cbs-world", VIEW_CBS)
    for code, change in ((140690, "3.5"), (110045, "1.7")):
        body = cbs_fakes.of_series(code, cbs_fakes.month(2026, 10, "100.9", percent_year=change))
        cbs_cpi.refresh(cbs_cpi.series_folder(cbs, code), cbs_fakes.Network(body),
                        cbs_fakes.clock(*VIEW_CBS[-1][1:]), 1, series=code)
    folders = dataclasses.replace(hub["folders"], market=rates["folders"].market, store=rates["folders"].store, cbs=cbs)
    use_rows = write_use_rows(rates["folders"].store, rates["snapshot_ids"]["board"], rates["snapshot_ids"]["board"])
    events = root / "empty-events"
    events.mkdir()
    uses = UseFolders(events=events, trial=root / "no-trial.json", standing=root / "no-standing.json",
                      round_notes=root / "no-notes", store=rates["folders"].store)
    return {"folders": folders, "uses": uses, "now": VIEW_NOW, "hub": hub, "rates": rates, "use_rows": use_rows}


VIEW_REFUSED = "WPULEUS3"  # SYNTHETIC: refused in the only file that asked for it, so no vintage ever stored it
VIEW_REFUSED_THEN_STORED = "WOCLEUS2"  # SYNTHETIC: refused by one file, then stored by a later one
VIEW_STORED_THEN_REFUSED = "WGIRIUS2"  # SYNTHETIC: stored by one file, then refused by a later one
EARLIER_WEEKLY, LATER_WEEKLY = datetime(2026, 11, 20, 16, tzinfo=UTC), datetime(2026, 12, 4, 16, tzinfo=UTC)
STORED_AFTER = {"2026-11-20": "4321", "2026-11-27": "4322"}  # SYNTHETIC
STORED_FIRST = {"2026-11-06": "15001", "2026-11-13": "15002"}  # SYNTHETIC


def _weekly_without_the_full_file(hub: dict) -> None:
    """Replace the hub world's weekly folder: its full file speaks for all eleven series, so no series could read
    "never stored". Here WDISTUS1 has a one-series file and a history-file vintage, WPULEUS3 only a refusal, WOCLEUS2 a
    refusal and then a stored file, and WGIRIUS2 a stored file and then a refusal (each file for its series alone)."""
    weekly = hub["folders"].fuels_weekly
    shutil.rmtree(weekly)
    ids = hub["ids"]
    for key in ("weekly_full", "weekly_one", "weekly_history", "weekly_refused"):
        ids.pop(key, None)
    ids["weekly_one"] = fuels_weekly_fakes.write_weekly_snapshot(
        weekly, retrieved=fuels_weekly_fakes.SERIES_RETRIEVED, series=hub["history_series"])
    ids["weekly_history"] = round_world.write_weekly(weekly, HISTORY_RETRIEVED, HISTORY_WEEKS, history_file=True,
                                                     release=HISTORY_RELEASE)
    ids["weekly_refused"] = round_world.write_weekly(weekly, HISTORY_RETRIEVED, {}, series_id=VIEW_REFUSED,
                                                     state="refused", alone=True)
    ids["refused_first"] = round_world.write_weekly(weekly, EARLIER_WEEKLY, {}, series_id=VIEW_REFUSED_THEN_STORED,
                                                    state="refused", alone=True)
    ids["stored_after"] = round_world.write_weekly(weekly, LATER_WEEKLY, STORED_AFTER,
                                                   series_id=VIEW_REFUSED_THEN_STORED, alone=True)
    ids["stored_first"] = round_world.write_weekly(weekly, EARLIER_WEEKLY, STORED_FIRST,
                                                   series_id=VIEW_STORED_THEN_REFUSED, alone=True)
    ids["refused_after"] = round_world.write_weekly(weekly, LATER_WEEKLY, {}, series_id=VIEW_STORED_THEN_REFUSED,
                                                    state="refused", alone=True)
    hub["refused_series"] = VIEW_REFUSED


RECORD_SENTINEL = "97531.86"  # SYNTHETIC: a held value no reply may show while its family's record cannot be read
SENTINEL_PRICES = datetime(2026, 11, 20, 14, tzinfo=UTC)
LONG_UNITS = "SYNTHETIC-UNITS-TEXT-LONGER-THAN-THE-LIMIT"  # the loader refuses it: "expected a short units text"


def write_sentinels(folders: Folders) -> dict:
    """One more price snapshot, whose RBRTE lists RECORD_SENTINEL on its last day, and one more file of the weekly
    series round_world.SERIES_ID, whose one week lists it. Returns their ids."""
    data = fuels_fakes.datasets()
    data["RBRTE"] = data["RBRTE"][:-1] + [(data["RBRTE"][-1][0], RECORD_SENTINEL)]
    return {"prices": write_prices(folders.fuels_snapshots, SENTINEL_PRICES, NEWER_START, data=data),
            "weekly": round_world.write_weekly(folders.fuels_weekly, LATER_WEEKLY, {"2026-11-27": RECORD_SENTINEL},
                                               alone=True)}


def empty_view_machine(root: Path) -> tuple:
    """Folders and UseFolders whose every path is missing: the public app, a demo, a fresh checkout."""
    from second_order.data_hub_uses import UseFolders
    root = Path(root)
    gone = root / "nothing-here"
    return (Folders(fuels_content=gone / "content", fuels_snapshots=gone / "snapshots", fuels_weekly=gone / "weekly",
                    market=gone / "market", store=None, cbs=gone / "cbs"),
            UseFolders(events=gone / "events", trial=gone / "t.json", standing=gone / "s.json",
                       round_notes=gone / "notes", store=None))
