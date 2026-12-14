"""The history-file import (fuels-eia-history-file-0.1): one weekly series read from EIA's official history file.

`fuels refresh --weekly-only --series ID --history-file` reads https://www.eia.gov/dnav/pet/hist_xls/<ID>w.xls (the
"Download Data (XLS File)" of the series' EIA page) when EIA's API does not answer. It never reads the API key. With
fuels_eia and fuels_weekly_eia it is the only fuels code that touches the network, and the only code that imports xlrd,
which it loads inside read_book: no reader imports this module.

Every check runs on the book before anything is kept (history_payload): the file's series key is the series asked for;
the units its title states are those of the record's EIA units; its title is "Weekly " and the record's EIA description
(each run of whitespace one space); every data row is a Friday (strictly increasing) with a number or EIA's null; the
Contents sheet's stated latest week is the last row; a stated release date is a day; the six-year window of the API
path holds a week and none after the retrieval; and, with --expect, the week holds exactly that value. Only then are the
exact bytes kept in the weekly-files folder and the fuels-weekly-snapshot-0.3 file written (store). A refusal names the
series and the rule, never a value.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import io
import math
import os
from pathlib import Path
import re

import httpx

from . import fuels_snapshots, fuels_weekly_sources
from .data import ny_date
from .fred import ImportRefused  # the shared refusal the CLI prints as "Failed: ..."
from .fuels_eia import _PLAIN, _quoted
from .fuels_weekly_eia import HISTORY_DAYS
from .fuels_weekly_long import LONG_VERSION, long_folder
from .fuels_weekly_snapshots import (HISTORY_FILE_VERSION, files_folder, history_file_url, load_weekly, requested,
                                     source_file)
from .schema import utc

ADAPTER_VERSION = "fuels-eia-history-file-0.1"
MAX_BYTES = 5_000_000
TIMEOUT = 60.0
EXCEL_TYPE = "application/vnd.ms-excel"
SHEETS = ("Contents", "Data 1")
UNIT_WORDS = {"MBBL": ("Thousand Barrels",),
              "MBBL/D": ("Thousand Barrels per Day", "Thousand Barrels per Calendar Day")}
SEMANTICS = {
    "week_ending": "the Friday a weekly figure ends on, as the history file's date column states it",
    "eia_publication_date": ("the release date the file's Contents sheet states, which dates its newest week only; "
                             "null when it states none; never inferred from a week or the retrieval"),
    "retrieved_at": "our clock after the file's last byte arrived; shows possession, not first public availability",
    "last_modified": "the Last-Modified header EIA's server sent with the file, verbatim; null when none was sent",
    "history": ("the values EIA's file held when retrieved; not a record of what was known in the weeks they "
                "describe, since EIA may revise a value after it first publishes it"),
}
_SLASHED = re.compile(r"([0-9]{1,2})/([0-9]{1,2})/([0-9]{4})")
_PARENTHESIS = re.compile(r"\(([^()]*)\)$")


def read_book(data: bytes, series_id: str) -> dict:
    """The workbook in `data` as a plain book: {"sheets": {name: rows}}, each row a list of (kind, value) cells. Kinds:
    "text" (str), "number" (float), "date" (a naive datetime, read with the book's datemode), "empty" (None, for xlrd's
    empty and blank cells) and "other" (None, any other cell). Raises ImportRefused when xlrd cannot read it."""
    import xlrd  # EIA's history files are the old Excel format; only this import path needs xlrd.
    try:
        book = xlrd.open_workbook(file_contents=data, logfile=io.StringIO())
        sheets = {}
        for sheet in book.sheets():
            rows = []
            for number in range(sheet.nrows):
                row = []
                for cell in sheet.row(number):
                    if cell.ctype == xlrd.XL_CELL_TEXT:
                        row.append(("text", cell.value))
                    elif cell.ctype == xlrd.XL_CELL_NUMBER:
                        row.append(("number", float(cell.value)))
                    elif cell.ctype == xlrd.XL_CELL_DATE:
                        row.append(("date", xlrd.xldate_as_datetime(cell.value, book.datemode)))
                    elif cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
                        row.append(("empty", None))
                    else:
                        row.append(("other", None))
                rows.append(row)
            sheets[sheet.name] = rows
    except Exception:  # noqa: BLE001 - xlrd raises many types on bytes it cannot read; each is one refusal
        raise ImportRefused(f"{series_id}'s history file is not an Excel workbook that can be read") from None
    return {"sheets": sheets}


def _one_space(text: str) -> str:
    return " ".join(text.split())


def _slashed_day(cell: tuple) -> date | None:
    """A Contents day as EIA writes it, text M/D/YYYY; None for anything else."""
    kind, value = cell
    found = _SLASHED.fullmatch(value) if kind == "text" else None
    try:
        return date(int(found.group(3)), int(found.group(1)), int(found.group(2))) if found else None
    except ValueError:
        return None


def _labelled(contents: list, label: str) -> list | None:
    """The first Contents row whose column B is `label` as text."""
    return next((row for row in contents if len(row) > 1 and row[1] == ("text", label)), None)


def _text_of(value: float, series_id: str, week: date) -> str:
    """A number as the API sends it: a whole number as its integer text, else its shortest text, a plain decimal."""
    if not math.isfinite(value):
        raise ImportRefused(f"{series_id} has a value on {week.isoformat()} that is not a plain decimal")
    text = str(int(value)) if value.is_integer() else repr(value)
    if not _PLAIN.fullmatch(text):
        raise ImportRefused(f"{series_id} has a value on {week.isoformat()} that is not a plain decimal")
    return text


def _series_and_title(data: list, record: dict, series_id: str) -> str:
    """The checks of Data 1's header rows: the series key, the units, then the title. Returns the title verbatim."""
    key = data[1] if len(data) > 1 else []
    if len(key) < 2 or key[0] != ("text", "Sourcekey") or key[1][0] != "text":
        raise ImportRefused(f"{series_id}'s history file does not name its series")
    if key[1][1] != series_id:
        raise ImportRefused(f"the history file names its series {_quoted(key[1][1])}, not {series_id}")
    heading = data[2] if len(data) > 2 else []
    if len(heading) < 2 or heading[0] != ("text", "Date") or heading[1][0] != "text":
        raise ImportRefused(f"{series_id}'s history file has no title row")
    title = heading[1][1]
    words = UNIT_WORDS.get(record["eia_units"])
    if words is None:
        raise ImportRefused(f"the units of {series_id} cannot be checked in its history file")
    stated = _PARENTHESIS.search(_one_space(title))
    if stated is None or stated.group(1) not in words:
        raise ImportRefused(f"the history file gives {series_id} in {_quoted(stated.group(1) if stated else '')}; "
                            f"the record's units are {_quoted(record['eia_units'])}")
    expected = "Weekly " + _one_space(record["eia_description"])
    if _one_space(title) != expected:
        raise ImportRefused(f"the history file describes {series_id} as {_quoted(title)}; the record says "
                            f"{_quoted(expected)}")
    return title


def _rows(data: list, series_id: str) -> list[tuple[date, float | None]]:
    """Data 1's rows after the three header rows: a Friday at midnight, strictly increasing, with a number or EIA's
    null (an empty cell)."""
    rows, previous = [], None
    for number, row in enumerate(data[3:], start=4):
        (day_kind, day), (value_kind, value) = row
        if day_kind != "date" or day.time() != datetime.min.time() or value_kind not in ("number", "empty"):
            raise ImportRefused(f"the history file's row {number} for {series_id} is not a week's date and a value")
        week = day.date()
        if week.weekday() != 4:
            raise ImportRefused(f"the history file has a week for {series_id} that does not end on a Friday")
        if previous is not None and week <= previous:
            raise ImportRefused(f"the history file's weeks for {series_id} do not strictly increase")
        rows.append((week, value))
        previous = week
    return rows


def _checked_rows(book: dict, record: dict) -> tuple[str, list[tuple[date, float | None]], date]:
    """The checks every read of a history file shares: the sheets, two columns, the series key, units and title, the
    rows, and the Contents sheet's stated latest week being the last row. Returns (title, rows, latest)."""
    series_id = record["series_id"]
    sheets = book["sheets"]
    if any(name not in sheets for name in SHEETS):
        raise ImportRefused(f"{series_id}'s history file does not have EIA's sheets Contents and Data 1")
    contents, data = sheets["Contents"], sheets["Data 1"]
    if any(len(row) != 2 for row in data):
        raise ImportRefused(f"{series_id}'s history file does not have two columns in Data 1")
    title = _series_and_title(data, record, series_id)
    rows = _rows(data, series_id)
    listed = _labelled(contents, "Data 1")
    latest = _slashed_day(listed[5]) if listed is not None and len(listed) > 5 else None
    if not rows or latest != rows[-1][0]:
        raise ImportRefused(f"the history file's stated latest week for {series_id} is not its last row")
    return title, rows, latest


def history_payload(book: dict, fetched: dict, record: dict, sources_sha: str, retrieved_at: datetime,
                    expect: tuple[date, str] | None = None) -> dict:
    """The fuels-weekly-snapshot-0.3 payload of one series read from its history file, after every check (the module
    docstring). `fetched` is {"data": the exact bytes, "content_type", "last_modified": the header or None}. Raises
    ImportRefused naming the series and the rule."""
    series_id = record["series_id"]
    title, rows, latest = _checked_rows(book, record)
    contents = book["sheets"]["Contents"]
    release_row = _labelled(contents, "Release Date:")
    release = None
    if release_row is not None:
        release = _slashed_day(release_row[2]) if len(release_row) > 2 else None
        if release is None:
            raise ImportRefused(f"the history file's release date for {series_id} is not a date")
    source_row = _labelled(contents, "Source:")
    file_source = (source_row[2][1].strip() or None) if source_row is not None and len(source_row) > 2 \
        and source_row[2][0] == "text" else None
    retrieved_on = ny_date(utc(retrieved_at))
    start = retrieved_on - timedelta(days=HISTORY_DAYS)
    if rows[-1][0] > retrieved_on:
        raise ImportRefused(f"the history file has a week for {series_id} after the retrieval date")
    observations = [[week.isoformat(), None if value is None else _text_of(value, series_id, week)]
                    for week, value in rows if week >= start]
    if not observations:
        raise ImportRefused(f"the history file holds no week of {series_id} in the window")
    if expect is not None:
        held = dict(observations).get(expect[0].isoformat())
        try:
            matches = held is not None and Decimal(held) == Decimal(expect[1])
        except InvalidOperation:
            matches = False
        if not matches:
            raise ImportRefused(f"the history file does not hold the expected value for {series_id} in the week "
                                f"ending {expect[0].isoformat()}")
    data_bytes = fetched["data"]
    sha = hashlib.sha256(data_bytes).hexdigest()
    entry = {"state": "stored", "problem": None, "terms": record, "release": None, "release_dates": [],
             "metadata": {"source": "history_file", "series": series_id, "title": title,
                          "description": record["eia_description"], "units": record["eia_units"],
                          "frequency": "weekly", "latest_data_for": latest.isoformat(), "file_source": file_source},
             "observations": observations, "responses_sha256": [sha]}
    return {"snapshot_version": HISTORY_FILE_VERSION, "adapter_version": ADAPTER_VERSION, "provider": "eia",
            "semantics": SEMANTICS, "retrieved_on": retrieved_on.isoformat(), "observation_start": start.isoformat(),
            "observation_end": retrieved_on.isoformat(), "retrieved_at": utc(retrieved_at).isoformat(),
            "sources_sha256": sources_sha, "series_requested": [series_id],
            "source_file": {"url": history_file_url(series_id), "content_type": fetched["content_type"],
                            "bytes": len(data_bytes), "sha256": sha, "last_modified": fetched["last_modified"],
                            "release_date": None if release is None else release.isoformat(),
                            "copy": f"weekly-files/{sha}.xls"},
            "series": {series_id: entry}}


def store(weekly: Path, data: bytes, payload: dict) -> tuple[str, bool]:
    """Keep the exact bytes in the weekly-files folder (an identical file already there is left as it is), then write
    the snapshot in `weekly`. Returns the snapshot id and whether it was created."""
    folder = files_folder(weekly)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{payload['source_file']['sha256']}.xls"
    if not (path.exists() and path.read_bytes() == data):
        temporary = folder / f"{path.name}.tmp"
        temporary.write_bytes(data)
        os.replace(temporary, path)
    return fuels_snapshots.write(weekly, payload)


def fetch(client: httpx.Client, url: str, series_id: str) -> dict:
    """One GET of the file, redirects not followed: {"data": the exact bytes, "content_type", "last_modified": the
    header verbatim, or None when absent or empty}. Kept only when the status is 200, the type is EIA's Excel type and
    the body is at most MAX_BYTES; otherwise ImportRefused naming the status or the rule."""
    said = f"EIA's history file for {series_id}"
    try:
        with client.stream("GET", url, follow_redirects=False) as response:
            if response.status_code != 200:
                raise ImportRefused(f"{said} answered HTTP {response.status_code}")
            content_type = response.headers.get("content-type", "")
            if not content_type.startswith(EXCEL_TYPE) or len(content_type) > 100:
                raise ImportRefused(f"{said} is not an Excel file (Content-Type {_quoted(content_type)})")
            last_modified = response.headers.get("last-modified") or None
            if last_modified is not None and len(last_modified) > 100:
                raise ImportRefused(f"{said} sent a Last-Modified header longer than 100 characters")
            chunks, size = [], 0
            for chunk in response.iter_bytes():
                size += len(chunk)
                if size > MAX_BYTES:
                    raise ImportRefused(f"{said} is larger than {MAX_BYTES:,} bytes")
                chunks.append(chunk)
    except httpx.HTTPError as exc:
        raise ImportRefused(f"{said} could not be fetched ({type(exc).__name__})") from None
    return {"data": b"".join(chunks), "content_type": content_type, "last_modified": last_modified}


def import_history_file(weekly: Path, content: Path, series: str, client: httpx.Client | None = None,
                        clock=lambda: datetime.now(timezone.utc), expect: tuple[date, str] | None = None) -> dict:
    """Read `series` from its history file and keep it (module docstring): the file in the weekly-files folder beside
    `weekly`, and a fuels-weekly-snapshot-0.3 file in `weekly`. The retrieval time is `clock()` read after the last
    byte. Returns the report: identities, dates, states, counts and the file's address, size, SHA-256, Last-Modified
    and release date, never a value. Any refusal raises ImportRefused with nothing written."""
    sources, sources_sha = fuels_weekly_sources.load_weekly_sources(content)
    record = next((entry for entry in sources["series"] if entry["series_id"] == series), None)
    if record is None:
        raise ImportRefused(f"{series} is not a weekly series of the record")
    own_client = client is None
    client = client or httpx.Client(timeout=TIMEOUT)
    try:
        fetched = fetch(client, history_file_url(series), series)
    finally:
        if own_client:
            client.close()
    retrieved_at = utc(clock())
    payload = history_payload(read_book(fetched["data"], series), fetched, record, sources_sha, retrieved_at, expect)
    snapshot_id, created = store(Path(weekly), fetched["data"], payload)
    observations = payload["series"][series]["observations"]
    return {"snapshot_id": snapshot_id, "created": created, "retrieved_on": payload["retrieved_on"],
            "retrieved_at": payload["retrieved_at"],
            "series": {series: {"state": "stored", "problem": None, "rows": len(observations),
                                "first_week": observations[0][0], "last_week": observations[-1][0]}},
            "series_requested": [series], "source_file": payload["source_file"]}


def long_history_payload(book: dict, data: bytes, record: dict, snapshot: dict) -> dict:
    """The fuels-weekly-long-0.1 payload of one series: every row of the retained history file `data` (read as `book`),
    with no window, the snapshot it came from, and the Fridays between its first and last row that it does not list
    (never filled). Runs the checks of history_payload on the book. Raises ImportRefused naming the series and the
    rule."""
    series_id = record["series_id"]
    _, rows, _ = _checked_rows(book, record)
    if rows[-1][0] > date.fromisoformat(snapshot["retrieved_on"]):
        raise ImportRefused(f"the history file has a week for {series_id} after the retrieval date")
    listed = {week for week, _ in rows}
    absent = [week.isoformat() for week in (rows[0][0] + timedelta(weeks=number)
                                            for number in range((rows[-1][0] - rows[0][0]).days // 7 + 1))
              if week not in listed]
    return {"long_version": LONG_VERSION, "series_id": series_id, "from_snapshot": snapshot["snapshot_id"],
            "retrieved_on": snapshot["retrieved_on"], "source_file": snapshot["source_file"],
            "semantics": {**SEMANTICS, "absent_fridays": ("Fridays between the first and last row that the file "
                                                          "does not list; never filled")},
            "observations": [[week.isoformat(), None if value is None else _text_of(value, series_id, week)]
                             for week, value in rows],
            "absent_fridays": absent}


def import_long_history(weekly: Path, content: Path, series: str) -> dict:
    """Write the long history of `series` from the history file kept beside `weekly`: the newest 0.3 snapshot of the
    series names the file, whose size and SHA-256 are checked before it is read. Fetches nothing and reads no key.
    Returns {"long_id", "created", "weeks", "first", "last", "absent_fridays"}, never a value. Any refusal raises
    ImportRefused with nothing written."""
    sources, _ = fuels_weekly_sources.load_weekly_sources(content)
    record = next((entry for entry in sources["series"] if entry["series_id"] == series), None)
    if record is None:
        raise ImportRefused(f"{series} is not a weekly series of the record")
    loaded = load_weekly(Path(weekly))
    if loaded["state"] == "changed":
        raise ImportRefused(loaded["problem"])
    snapshot = next((item for item in reversed(loaded["snapshots"])
                     if source_file(item) is not None and series in requested(item)), None)
    if snapshot is None:
        raise ImportRefused(f"No weekly snapshot on this machine was read from {series}'s history file. Run: python -m "
                            f"second_order fuels refresh --weekly-only --series {series} --history-file")
    block = source_file(snapshot)
    path = files_folder(Path(weekly)) / f"{block['sha256']}.xls"
    data = path.read_bytes() if path.is_file() else None
    if data is None or len(data) != block["bytes"] or hashlib.sha256(data).hexdigest() != block["sha256"]:
        raise ImportRefused(f"the kept history file of {series} does not match its snapshot record")
    payload = long_history_payload(read_book(data, series), data, record, snapshot)
    long_id, created = fuels_snapshots.write(long_folder(Path(weekly)), payload)
    observations = payload["observations"]
    return {"long_id": long_id, "created": created, "weeks": len(observations), "first": observations[0][0],
            "last": observations[-1][0], "absent_fridays": payload["absent_fridays"]}
