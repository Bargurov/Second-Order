"""Tests for the stdlib reader of the SF Fed surprise workbook (synthetic xlsx)."""
from __future__ import annotations

import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import if1_surprise_source as src  # noqa: E402

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
RNS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PNS = "http://schemas.openxmlformats.org/package/2006/relationships"

# Shared strings: 0..2 are the header cells of the first sheet.
SHARED = ["Date", "Raw surprise", "Orth surprise"]


def _sheet_xml(rows):
    """rows: list of lists of raw cell XML strings (with column letters)."""
    body = ""
    for i, cells in enumerate(rows, start=1):
        body += f'<row r="{i}">' + "".join(cells) + "</row>"
    return f'<worksheet xmlns="{NS}"><sheetData>{body}</sheetData></worksheet>'


def _make_xlsx(path, rows, date1904=False):
    pr = '<workbookPr date1904="1"/>' if date1904 else "<workbookPr/>"
    workbook = (
        f'<workbook xmlns="{NS}" xmlns:r="{RNS}">{pr}<sheets>'
        '<sheet name="Data" sheetId="1" r:id="rId1"/>'
        '<sheet name="Notes" sheetId="2" r:id="rId2"/>'
        "</sheets></workbook>"
    )
    rels = (
        f'<Relationships xmlns="{PNS}">'
        '<Relationship Id="rId1" Type="x" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="x" Target="/xl/worksheets/sheet2.xml"/>'
        "</Relationships>"
    )
    shared = f'<sst xmlns="{NS}">' + "".join(
        f"<si><r><t>{s[:2]}</t></r><r><t>{s[2:]}</t></r></si>" for s in SHARED
    ) + "</sst>"
    notes = _sheet_xml([[f'<c r="A1" t="inlineStr"><is><t>Source notes</t></is></c>',
                         '<c r="C1"><v>7</v></c>']])
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/workbook.xml", workbook)
        z.writestr("xl/_rels/workbook.xml.rels", rels)
        z.writestr("xl/sharedStrings.xml", shared)
        z.writestr("xl/worksheets/sheet1.xml", _sheet_xml(rows))
        z.writestr("xl/worksheets/sheet2.xml", notes)


def _header():
    return [f'<c r="A1" t="s"><v>0</v></c>',
            f'<c r="B1" t="s"><v>1</v></c>',
            f'<c r="C1" t="s"><v>2</v></c>']


def _row(n, date, raw=None, orth=None):
    cells = [f'<c r="A{n}"><v>{date}</v></c>']
    if raw is not None:
        cells.append(f'<c r="B{n}"><v>{raw}</v></c>')
    if orth is not None:
        cells.append(f'<c r="C{n}" t="n"><v>{orth}</v></c>')
    return cells


GOOD_ROWS = lambda: [
    _header(),
    _row(2, 43131, 1.5, -0.25),          # 2018-01-31
    _row(3, 43159, 2.5),                  # 2018-02-28, orth empty
    [f'<c r="A4" t="inlineStr"><is><t>2018-03-21</t></is></c>',
     '<c r="B4"><v>-3.0</v></c>', '<c r="C4" t="inlineStr"><is><t>n/a</t></is></c>'],
    [f'<c r="B5"><v>9</v></c>'],          # no date: skipped
]


class SourceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "s.xlsx"

    def _load(self, **kw):
        return src.load_surprises(self.path, sheet="Data", date_header="Date",
                                  raw_header="Raw surprise",
                                  orth_header="Orth surprise", **kw)

    def test_serial_dates(self):
        self.assertEqual(src.excel_serial_to_iso(43131.0, date1904=False), "2018-01-31")
        self.assertEqual(src.excel_serial_to_iso(43131.5833, date1904=False), "2018-01-31")
        self.assertEqual(src.excel_serial_to_iso(41669.0, date1904=True), "2018-01-31")
        with self.assertRaises(ValueError):
            src.excel_serial_to_iso(60.0, date1904=False)

    def test_text_dates(self):
        for text in ("2020-03-15 17:00", "2020-03-15", "3/15/2020", "2020-03-15 17:00:05"):
            self.assertEqual(src.cell_to_iso_date(text, date1904=False), "2020-03-15")
        self.assertEqual(src.cell_to_iso_date(43131.0, date1904=False), "2018-01-31")
        self.assertIsNone(src.cell_to_iso_date("", date1904=False))
        self.assertIsNone(src.cell_to_iso_date(None, date1904=False))
        self.assertIsNone(src.cell_to_iso_date("soon", date1904=False))

    def test_read_and_describe(self):
        _make_xlsx(self.path, GOOD_ROWS())
        sheets, d1904 = src.read_xlsx(self.path)
        self.assertFalse(d1904)
        self.assertEqual(list(sheets), ["Data", "Notes"])
        self.assertEqual(sheets["Data"][0], ["Date", "Raw surprise", "Orth surprise"])
        self.assertEqual(sheets["Data"][2], [43159.0, 2.5])
        self.assertEqual(sheets["Notes"][0], ["Source notes", None, 7.0])
        info = src.describe_workbook(self.path)
        self.assertEqual(info["sha256"], src.sha256_file(self.path))
        self.assertEqual(info["size"], self.path.stat().st_size)
        self.assertFalse(info["date1904"])
        self.assertEqual(info["sheets"][0],
                         {"name": "Data", "n_rows": 4,
                          "header": ["Date", "Raw surprise", "Orth surprise"]})
        self.assertEqual(info["sheets"][1]["header"], ["Source notes", "", ""])
        text = repr(info)
        for number in ("43131", "1.5", "2.5", "0.25"):
            self.assertNotIn(number, text)

    def test_1904_flag(self):
        _make_xlsx(self.path, GOOD_ROWS(), date1904=True)
        self.assertTrue(src.read_xlsx(self.path)[1])

    def test_load_surprises(self):
        _make_xlsx(self.path, GOOD_ROWS())
        got = self._load()
        self.assertEqual(got, {
            "2018-01-31": {"raw": 1.5, "orth": -0.25},
            "2018-02-28": {"raw": 2.5, "orth": None},
            "2018-03-21": {"raw": -3.0, "orth": None},
        })
        self.assertEqual(src.count_skipped_rows(self.path, sheet="Data",
                                                date_header="Date"), 1)

    def test_duplicate_date_refused(self):
        rows = GOOD_ROWS() + [_row(6, 43131, 1.0, 1.0)]
        _make_xlsx(self.path, rows)
        with self.assertRaises(ValueError):
            self._load()

    def test_missing_header_refused(self):
        _make_xlsx(self.path, GOOD_ROWS())
        with self.assertRaisesRegex(ValueError, "Nope"):
            src.load_surprises(self.path, sheet="Data", date_header="Date",
                               raw_header="Nope", orth_header="Orth surprise")
        with self.assertRaises(ValueError):
            src.load_surprises(self.path, sheet="Missing", date_header="Date",
                               raw_header="Raw surprise", orth_header="Orth surprise")

    def test_match_reasons(self):
        surprises = {"2018-01-31": {"raw": 1.5, "orth": None}}
        got = src.match(["2018-01-31", "2018-05-01"], surprises, "raw")
        self.assertEqual(got, {"2018-01-31": (1.5, None), "2018-05-01": (None, "S1")})
        got = src.match(["2018-01-31"], surprises, "orth")
        self.assertEqual(got, {"2018-01-31": (None, "S2")})
        with self.assertRaises(ValueError):
            src.match(["2018-01-31"], surprises, "other")


if __name__ == "__main__":
    unittest.main()
