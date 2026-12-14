"""Synthetic DS-140 worksheet. No published copper values or workbook bytes."""
import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock
from zipfile import ZipFile

from second_order import metals_history_cli as cli, metals_history_long as history
from second_order.metals_history_content import canonical_sha256


class LongHistoryTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.root / history.FILENAME
        self.receipt = self.root / "receipt.json"

    def write(self, change=lambda text: text):
        strings = ["U.S. GEOLOGICAL SURVEY", "[All values are in metric tons (t) copper content unless otherwise noted]",
                   "Last modification: June 27, 2023", "Year", "Primary production", "World production"]
        header = "".join(f'<row><c r="{addr}" t="s"><v>{index}</v></c></row>'
                         for index, addr in enumerate(["A2", "A3", "A4", "A5", "B5", "M5"]))
        body = "".join(f'<row r="{i}"><c r="A{i}"><v>{year}</v></c><c r="B{i}"><v>52</v></c>'
                       f'<c r="K{i}"><v>9009</v></c><c r="M{i}"><v>73</v></c></row>'
                       for i, year in enumerate(range(1900, 2021), 6))
        with ZipFile(self.path, "w") as book:
            book.writestr("xl/workbook.xml", '<workbook><sheets><sheet name="Copper"/></sheets></workbook>')
            book.writestr("xl/sharedStrings.xml", "<sst>" + "".join(f"<si><t>{s}</t></si>" for s in strings) + "</sst>")
            book.writestr("xl/worksheets/sheet1.xml", change(f"<worksheet><sheetData>{header}{body}</sheetData></worksheet>"))
        data = self.path.read_bytes()
        receipt = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                   "headers": {"Content-Length": str(len(data)), "ETag": f'"{hashlib.md5(data).hexdigest()}"'}}
        self.receipt.write_bytes((json.dumps(receipt) + "\n").encode())
        self.enterContext(mock.patch.object(history, "RECEIPT_SHA256", canonical_sha256(receipt)))

    def run_cli(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(["long-history", "--root", str(self.root)])
        return code, out.getvalue(), err.getvalue()

    def test_offline_annual_pair_has_explicit_units_column_context_and_no_prices(self):
        self.write()
        before = {p: p.read_bytes() for p in self.root.iterdir()}
        code, out, err = self.run_cli()
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertEqual(report["vintage"], "latest_revision_only")
        self.assertEqual(report["unit"], "metric tons of copper content")
        self.assertIn("1940", report["series"]["world_mine"]["note"])
        self.assertEqual(report["series"]["us_primary_refined"]["column"], "B")
        self.assertEqual(report["series"]["world_mine"]["column"], "M")
        self.assertEqual(report["observations"], [{"year": year, "row": year - 1894,
                                                  "us_primary_refined": 52, "world_mine": 73}
                                                 for year in range(1900, 2021)])
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.iterdir()})

    def test_damaged_document_and_changed_receipt_fail_before_output(self):
        self.write()
        for path in (self.receipt, self.path):
            data = path.read_bytes()
            path.write_bytes(b"{}\n" if path == self.receipt else b"!" + data[1:])
            self.assertEqual(self.run_cli()[:2], (2, ""))
            path.write_bytes(data)

    def test_unexpected_units_dates_missing_rows_duplicate_cells_and_formulas_are_refused(self):
        for old, new in (('r="A3" t="s"><v>1', 'r="A3" t="s"><v>2'), ("1901", "1900"),
                         ('r="M126"', 'r="M125"'), ('r="B6"', 'r="Z6"'),
                         ('r="M6">', 'r="M6"><f>1</f>'), ("<v>73", "<v>NA")):
            with self.subTest(old=old):
                self.write(lambda s: s.replace(old, new, 1))
                self.assertEqual(self.run_cli()[:2], (2, ""))
