"""Stdlib reader for the SF Fed monetary policy surprise workbook (xlsx).

Uses only zipfile and ElementTree. Nothing in the file is executed or fetched.
"""
from __future__ import annotations

import hashlib
import re
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.etree import ElementTree as ET

# Bound on 2026-12-06 from the owner's download; structure checked before the freeze.
SOURCE_PAGE = "https://www.frbsf.org/research-and-insights/data-and-indicators/monetary-policy-surprises/"
SOURCE_FILE_URL = "https://www.frbsf.org/wp-content/uploads/monetary-policy-surprises-data.xlsx?2026-12-04"
SHEET = "FOMC (update 2023)"
DATE_HEADER = "Date"
RAW_HEADER = "MPS"
ORTH_HEADER = "MPS_ORTH"
EXPECTED_SHA256 = "708606624de050cdaf6fd850a320b38d45099ab7c2398e01ba12dcece5743668"

_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_RNS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_PNS = "{http://schemas.openxmlformats.org/package/2006/relationships}"


def sha256_file(path) -> str:
    """Hex SHA-256 of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _col_index(ref: str) -> int:
    letters = re.match(r"[A-Za-z]+", ref).group(0).upper()
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def _text(el) -> str:
    """Concatenate every <t> under an element (handles split rich-text runs)."""
    return "".join(t.text or "" for t in el.iter(_NS + "t"))


def _cell_value(c, shared):
    t = c.get("t")
    if t == "inlineStr":
        is_el = c.find(_NS + "is")
        return _text(is_el) if is_el is not None else None
    v = c.find(_NS + "v")
    raw = v.text if v is not None else None
    if t == "e":
        return None
    if raw is None:
        return None
    if t == "s":
        return shared[int(raw)]
    if t == "str":
        return raw
    if t == "b":
        return raw.strip() in ("1", "true")
    return float(raw)


def _sheet_rows(xml_bytes, shared):
    rows = []
    for row in ET.fromstring(xml_bytes).iter(_NS + "row"):
        cells = []
        for pos, c in enumerate(row.findall(_NS + "c")):
            ref = c.get("r")
            idx = _col_index(ref) if ref else pos
            while len(cells) < idx:
                cells.append(None)
            cells.append(_cell_value(c, shared))
        rows.append(cells)
    return rows


def read_xlsx(path):
    """Return ({sheet name: rows}, date1904). Cells are str, float, bool or None."""
    with zipfile.ZipFile(path) as z:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        targets = {r.get("Id"): r.get("Target") for r in rels.iter(_PNS + "Relationship")}
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            sst = ET.fromstring(z.read("xl/sharedStrings.xml"))
            shared = [_text(si) for si in sst.findall(_NS + "si")]
        pr = wb.find(_NS + "workbookPr")
        date1904 = pr is not None and pr.get("date1904") in ("1", "true")
        sheets = {}
        for sh in wb.find(_NS + "sheets").findall(_NS + "sheet"):
            target = targets[sh.get(_RNS + "id")]
            member = target.lstrip("/") if target.startswith("/") else "xl/" + target
            sheets[sh.get("name")] = _sheet_rows(z.read(member), shared)
    return sheets, date1904


def excel_serial_to_iso(serial: float, *, date1904: bool) -> str:
    """ISO date of an Excel serial; the time of day is dropped."""
    if serial < 61:
        raise ValueError(f"serial {serial} is earlier than any date in use")
    base = date(1904, 1, 1) if date1904 else date(1899, 12, 30)
    return (base + timedelta(days=int(serial))).isoformat()


def cell_to_iso_date(value, *, date1904: bool):
    """ISO date for a serial, a date object or a known text form, else None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            return excel_serial_to_iso(float(value), date1904=date1904)
        except ValueError:
            return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str):
        s = value.strip()
        m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?", s)
        if m:
            y, mo, d = (int(g) for g in m.groups())
        else:
            m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
            if not m:
                return None
            mo, d, y = (int(g) for g in m.groups())
        try:
            return date(y, mo, d).isoformat()
        except ValueError:
            return None
    return None


def _header_index(rows):
    for i, row in enumerate(rows):
        if any(isinstance(c, str) and c.strip() for c in row):
            return i
    return None


def describe_workbook(path) -> dict:
    """Structure only: hash, size, sheet names, row counts and header strings."""
    sheets, date1904 = read_xlsx(path)
    out = []
    for name, rows in sheets.items():
        h = _header_index(rows)
        if h is None:
            out.append({"name": name, "n_rows": 0, "header": []})
            continue
        header = [c if isinstance(c, str) else "" for c in rows[h]]
        n = sum(1 for r in rows[h + 1:] if any(c is not None for c in r))
        out.append({"name": name, "n_rows": n, "header": header})
    return {"sha256": sha256_file(path), "size": Path(path).stat().st_size,
            "date1904": date1904, "sheets": out}


def _scan(path, sheet, date_header, value_headers):
    """Yield (iso date or None, [values]) per non-empty row after the header."""
    sheets, date1904 = read_xlsx(path)
    if sheet not in sheets:
        raise ValueError(f"sheet not found: {sheet}")
    rows = sheets[sheet]
    h = _header_index(rows)
    if h is None:
        raise ValueError(f"sheet has no header row: {sheet}")
    header = rows[h]
    wanted = [date_header, *value_headers]
    missing = [w for w in wanted if w not in header]
    if missing:
        raise ValueError(f"header not found in sheet {sheet}: {missing}")
    cols = [header.index(w) for w in wanted]
    for row in rows[h + 1:]:
        if not any(c is not None for c in row):
            continue
        cells = [row[i] if i < len(row) else None for i in cols]
        yield cell_to_iso_date(cells[0], date1904=date1904), cells[1:]


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def load_surprises(path, *, sheet, date_header, raw_header, orth_header,
                   decision_dates=None):
    """{iso date: {"raw": float|None, "orth": float|None}}.

    Without decision_dates any duplicate date raises. With it, a duplicate on a
    decision date raises and a duplicate elsewhere is dropped entirely (no row
    of it is kept).
    """
    out, dup = {}, set()
    for iso, (raw, orth) in _scan(path, sheet, date_header, [raw_header, orth_header]):
        if iso is None:
            continue
        if iso in out or iso in dup:
            if decision_dates is None:
                raise ValueError(f"duplicate date in surprise sheet: {iso}")
            dup.add(iso)
            out.pop(iso, None)
            continue
        out[iso] = {"raw": _num(raw), "orth": _num(orth)}
    if decision_dates is not None:
        hit = sorted(dup & set(decision_dates))
        if hit:
            raise ValueError(f"duplicate rows on decision date: {hit[0]}")
    return out


def duplicate_dates(path, *, sheet, date_header) -> list[str]:
    """Sorted ISO dates that have more than one dated row."""
    seen, dup = set(), set()
    for iso, _ in _scan(path, sheet, date_header, []):
        if iso is None:
            continue
        (dup if iso in seen else seen).add(iso)
    return sorted(dup)


def count_skipped_rows(path, *, sheet, date_header) -> int:
    """Number of non-empty rows whose date cell is empty or unparsable."""
    return sum(1 for iso, _ in _scan(path, sheet, date_header, []) if iso is None)


def match(decision_dates, surprises, measure):
    """Per decision date: (value, None), (None, "S1") no row, (None, "S2") empty value."""
    if measure not in ("raw", "orth"):
        raise ValueError(f"measure must be 'raw' or 'orth', got {measure!r}")
    out = {}
    for d in decision_dates:
        row = surprises.get(d)
        if row is None:
            out[d] = (None, "S1")
        elif row[measure] is None:
            out[d] = (None, "S2")
        else:
            out[d] = (row[measure], None)
    return out
