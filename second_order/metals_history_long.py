"""Offline DS-140 copper series, from the single verified 2020 workbook."""
import hashlib
import io
import re
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from second_order.metals_history_content import ContentRefused, canonical_sha256, load_strict

FILENAME = "ds140-copper-2020.xlsx"
# The canonical receipt binds the official download URL, HTTP metadata, length,
# retrieval time and local SHA-256. Verify these bytes before reading any XML.
RECEIPT_SHA256 = "71934302100d25346794861993ee75ba27a3d06c3ec71750ae6f70e91b24146a"
HEADERS = {
    "A2": "U.S. GEOLOGICAL SURVEY",
    "A3": "[All values are in metric tons (t) copper content unless otherwise noted]",
    "A4": "Last modification: June 27, 2023",
    "A5": "Year", "B5": "Primary production", "M5": "World production",
}
# Definitions verified in the workbook's embedded USGS notes under Primary
# Production and World Production. The reader never opens embedded objects.
SERIES = {
    "us_primary_refined": {
        "column": "B", "header": HEADERS["B5"],
        "note": "U.S. primary refined output includes domestic processing of imported material and electrowon "
                "cathodes. Refining methods have changed over time.",
    },
    "world_mine": {
        "column": "M", "header": HEADERS["M5"],
        "note": "World mine production combines country reports with different definitions of copper content. "
                "Country figures for 1940–1985 may include revisions.",
    },
}


def _read_sheet(book):
    sheets = ElementTree.fromstring(book.read("xl/workbook.xml")).findall(".//{*}sheet")
    if [s.get("name") for s in sheets] != ["Copper"]:
        raise ContentRefused("unexpected DS-140 worksheet")
    strings = ["".join(s.itertext()) for s in ElementTree.fromstring(book.read("xl/sharedStrings.xml"))]
    sheet = ElementTree.fromstring(book.read("xl/worksheets/sheet1.xml"))
    cells = {}
    for cell in sheet.findall(".//{*}sheetData/{*}row/{*}c"):
        addr = cell.get("r", "")
        if addr not in HEADERS and not re.fullmatch(r"[ABM][0-9]+", addr):
            continue
        if addr not in HEADERS and not 6 <= int(addr[1:]) <= 126:
            continue
        raw = cell.findtext("{*}v", "")
        if addr in cells or cell.find("{*}f") is not None or not re.fullmatch("[0-9]+", raw):
            raise ContentRefused(f"Copper!{addr}: expected a single literal cell")
        value = int(raw)
        if addr in HEADERS:
            if cell.get("t") != "s" or value >= len(strings) or strings[value] != HEADERS[addr]:
                raise ContentRefused(f"Copper!{addr}: unexpected heading")
        elif cell.get("t", "n") != "n":
            raise ContentRefused(f"Copper!{addr}: expected a numeric cell")
        cells[addr] = value
    if not HEADERS.keys() <= cells.keys():
        raise ContentRefused("incomplete DS-140 headings")
    observations = []
    for row, year in enumerate(range(1900, 2021), 6):
        if cells.get(f"A{row}") != year:
            raise ContentRefused(f"Copper!A{row}: expected {year}")
        values = {key: cells[f"{series['column']}{row}"] for key, series in SERIES.items()}
        observations.append(dict(row=row, year=year, **values))
    return observations


def long_history(root: Path) -> dict:
    receipt = load_strict(root / "receipt.json")
    if canonical_sha256(receipt) != RECEIPT_SHA256:
        raise ContentRefused("unrecognized DS-140 receipt")
    data = (root / FILENAME).read_bytes()
    if not (len(data) == receipt["bytes"] == int(receipt["headers"]["Content-Length"])
            and hashlib.sha256(data).hexdigest() == receipt["sha256"]
            and receipt["headers"]["ETag"] == f'"{hashlib.md5(data).hexdigest()}"'):
        raise ContentRefused("DS-140 workbook differs from its pinned receipt")
    try:
        with ZipFile(io.BytesIO(data)) as book:
            rows = _read_sheet(book)
    except (BadZipFile, KeyError, ElementTree.ParseError) as error:
        raise ContentRefused(f"missing or damaged DS-140 worksheet data ({error})") from error
    return {"version": "metals-history-ds140-copper-0.1", "vintage": "latest_revision_only",
            "frequency": "annual", "unit": "metric tons of copper content", "source": receipt,
            "sheet": "Copper", "sheet_modified": "2023-06-27", "series": SERIES,
            "scope": "Historical context only. Figures may be calculated, estimated or reported. "
                     "Original publication vintages are unavailable.", "observations": rows}
