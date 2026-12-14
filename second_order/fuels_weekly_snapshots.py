"""Reading the weekly supply snapshots (fuels-weekly-snapshot-0.1, 0.2 and 0.3): local files only, apart from the
network.

This module imports no network module (never fuels_eia, fuels_weekly_eia, fuels_weekly_file, httpx or xlrd), so a page
read can never fetch. The importers take the versions and the words from here; the weekly files live in a folder beside
the price snapshots and are verified on every read by the same hash rule as the price snapshots.

A 0.1 file (a full refresh) requested every series in its source record at retrieval.
A 0.2 file (`fuels refresh --weekly-only --series ID`) holds
`series_requested`, the series it asked for, and speaks for those alone: each series is read from the newest file that
requested it (newest_for), so a one-series file leaves the other series with their own files and dates. A 0.3 file
(`... --series ID --history-file`) is a one-series file read from EIA's history file: it lists exactly one series and
names the file in `source_file` (its address, size, SHA-256, Last-Modified, stated release date and the copy kept in
the weekly-files folder). Reads never open that copy; `fuels status` checks it.
"""
from datetime import date
from pathlib import Path
import re

from . import fuels_snapshots, fuels_weekly_sources

SNAPSHOT_VERSION = "fuels-weekly-snapshot-0.1"
SERIES_SNAPSHOT_VERSION = "fuels-weekly-snapshot-0.2"
HISTORY_FILE_VERSION = "fuels-weekly-snapshot-0.3"  # one series, read from EIA's history file (fuels_weekly_file)
# Both committed 0.1 source records predate the balance flows. Use the record digest, never the
# number of entries: an omitted entry in a full refresh must still block fallback to an older value.
_ELEVEN_SOURCE_DIGESTS = (
    "dd21ffbf25c6c11a422dce4ef2b398f6cbcffc30e47f45f3b7158c107d383a24",  # original
    "ffecce8412139a9b24c3eb74f8564f2b3703dece11d41641d5ce4e91ea58caad",  # corrected descriptions
)
_ELEVEN_SERIES = frozenset(fuels_weekly_sources.SERIES[role] for role in fuels_weekly_sources.PAGE_ROLES)
HISTORY_FILE_URL = "https://www.eia.gov/dnav/pet/hist_xls/{series}w.xls"
WEEKLY_DIR_NAME = "weekly"
FILES_DIR_NAME = "weekly-files"  # the exact history files kept, beside the weekly folder
WEEKLY_MISSING = "No weekly snapshot on this machine. Run: python -m second_order fuels refresh"
NO_FILE_FOR_SERIES = "No weekly snapshot on this machine holds this series. Run: python -m second_order fuels refresh"
_NOUN, _WITHHELD = "Weekly snapshot", "every weekly figure"


def weekly_folder(snapshots: Path) -> Path:
    """The weekly folder: the sibling of the price snapshots folder."""
    return Path(snapshots).parent / WEEKLY_DIR_NAME


def files_folder(weekly: Path) -> Path:
    """The folder of the history files kept: the sibling of the weekly folder."""
    return Path(weekly).parent / FILES_DIR_NAME


def history_file_url(series_id: str) -> str:
    """EIA's official history file of a weekly series (its page's "Download Data (XLS File)")."""
    return HISTORY_FILE_URL.format(series=series_id)


def _lists_its_series(snapshot: dict) -> bool:
    """A 0.2 file's `series_requested`: a non-empty list of distinct ids, exactly the keys of its `series`."""
    listed, series = snapshot.get("series_requested"), snapshot.get("series")
    return (isinstance(listed, list) and bool(listed) and all(isinstance(item, str) for item in listed)
            and len(set(listed)) == len(listed) and isinstance(series, dict) and set(listed) == set(series))


_SHA = re.compile(r"[0-9a-f]{64}")
_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
SOURCE_FILE_FIELDS = {"url", "content_type", "bytes", "sha256", "last_modified", "release_date", "copy"}


def _short_text(value: object, most: int = 100) -> bool:
    return isinstance(value, str) and 0 < len(value) <= most


def _a_day(value: object) -> bool:
    if not (isinstance(value, str) and _DAY.fullmatch(value)):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _states_its_file(snapshot: dict) -> bool:
    """A 0.3 file's one series and its `source_file`: the address of that series' history file, a content type, a
    positive size, a SHA-256, the copy named by it, and a Last-Modified and a release day each null or well formed."""
    block, listed = snapshot.get("source_file"), snapshot["series_requested"]
    if len(listed) != 1 or not isinstance(block, dict) or set(block) != SOURCE_FILE_FIELDS:
        return False
    sha, size = block["sha256"], block["bytes"]
    return (block["url"] == history_file_url(listed[0]) and _short_text(block["content_type"])
            and isinstance(size, int) and not isinstance(size, bool) and size > 0
            and isinstance(sha, str) and bool(_SHA.fullmatch(sha)) and block["copy"] == f"{FILES_DIR_NAME}/{sha}.xls"
            and (block["last_modified"] is None or _short_text(block["last_modified"]))
            and (block["release_date"] is None or _a_day(block["release_date"])))


def load_weekly(folder: Path | None) -> dict:
    versions = (SNAPSHOT_VERSION, SERIES_SNAPSHOT_VERSION, HISTORY_FILE_VERSION)
    loaded = fuels_snapshots.load_all(folder, versions=versions, missing=WEEKLY_MISSING, noun=_NOUN, withheld=_WITHHELD)
    for snapshot in loaded["snapshots"]:
        version = snapshot["snapshot_version"]
        if version in (SERIES_SNAPSHOT_VERSION, HISTORY_FILE_VERSION) and not _lists_its_series(snapshot):
            return fuels_snapshots._changed(snapshot["snapshot_id"], "does not say which series it holds", _NOUN,
                                            _WITHHELD)
        if version == HISTORY_FILE_VERSION and not _states_its_file(snapshot):
            return fuels_snapshots._changed(snapshot["snapshot_id"], "does not say which file it was read from", _NOUN,
                                            _WITHHELD)
    return loaded


def requested(snapshot: dict) -> frozenset[str] | None:
    """None covers the full current set. Older full files and explicit requests cover only their own series."""
    if snapshot.get("snapshot_version") in (SERIES_SNAPSHOT_VERSION, HISTORY_FILE_VERSION):
        return frozenset(snapshot["series_requested"])
    if snapshot.get("snapshot_version") == SNAPSHOT_VERSION and snapshot.get("sources_sha256") in _ELEVEN_SOURCE_DIGESTS:
        return _ELEVEN_SERIES
    return None


def source_file(snapshot: dict) -> dict | None:
    """The history file a 0.3 file was read from (its `source_file`); None for a file read from EIA's API."""
    return snapshot["source_file"] if snapshot.get("snapshot_version") == HISTORY_FILE_VERSION else None


def newest_for(snapshots: list[dict], series_id: str) -> dict | None:
    """The newest of `snapshots` (load_weekly's, oldest first) that requested the series; None when none did."""
    for snapshot in reversed(snapshots):
        listed = requested(snapshot)
        if listed is None or series_id in listed:
            return snapshot
    return None
