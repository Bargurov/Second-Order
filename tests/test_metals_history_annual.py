"""Synthetic annual USGS releases, including deliberately excluded columns."""
import csv
import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from second_order import metals_history_annual as annual, metals_history_cli as cli
from second_order.metals_history_content import canonical_sha256
from second_order.metals_usgs import HEADER


class AnnualTest(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(tmp)
        self.meta = self.root / "acquisitions" / "copper-usgs-csv-01"
        self.meta.mkdir(parents=True)
        self.pins = {}
        self.enterContext(mock.patch.object(annual, "OUTCOMES", self.pins))
        self.old = [["DataSource", "Commodity", "Year", *annual.SERIES, "Price_COMEX_ctslb", "Stocks_kt"]]
        self.new = [HEADER]
        for year in range(2020, 2025):
            self.old.append(["MCS2025", "Copper", str(year), *(["81"] * 9), "excluded", "excluded"])
            for label in [*annual.SERIES.values(), "Stock", "Price"]:
                value, notes = "83", ""
                if year == 2023 and label == "Imports for consumption: Ore and concentrate":
                    value, notes = "s", "Less than ½ unit."
                if year == 2024:
                    notes = "Estimated."
                self.new.append(["COPPER", "Salient Statistics—United States", "Copper", "United States",
                                 "Synthetic", label, "thousand metric tons", str(year + 1), value, notes, "", ""])
        self.old[-1][7] = "Less than ½ unit."
        self.write(2025, self.old)
        self.write(2026, self.new)

    def write(self, edition, rows):
        attempt = 2027 - edition
        buf = io.StringIO()
        csv.writer(buf).writerows(rows)
        data = buf.getvalue().encode("utf-8-sig" if edition == 2025 else "cp1252")
        filename = f"example-{edition}.csv"
        (self.root / filename).write_bytes(data)
        record = {"approval_id": "copper-usgs-csv-01", "n": attempt, "url": "https://example.invalid",
                  "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                  "published_bytes": len(data), "published_md5": hashlib.md5(data).hexdigest(),
                  "retained": "data/sector-sources/copper/" + filename, "recorded_at": "2026-11-03T01:10:00+02:00"}
        self.pins[edition] = (attempt, canonical_sha256(record))
        (self.meta / f"outcome-{attempt}.json").write_bytes((json.dumps(record) + "\n").encode())

    def run_cli(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(["annual", "--root", str(self.root)])
        return code, out.getvalue(), err.getvalue()

    def test_read_only_history_has_vintages_estimates_locators_and_exclusions(self):
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        code, out, err = self.run_cli()
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertEqual(report["years"], list(range(2020, 2026)))
        self.assertEqual(len(report["observations"]), 90)
        self.assertEqual(len(report["revisions"]), 35)
        self.assertNotIn("excluded", out)
        self.assertNotIn("Stocks_kt", out)
        self.assertEqual(len(report["sources"]), 2)
        for cell in report["observations"]:
            self.assertEqual(cell["estimated"], cell["year"] == cell["edition"] - 1)
            self.assertGreaterEqual(cell["record"], 2)
            self.assertTrue(cell["column"])
            self.assertIn(cell["series"], annual.SERIES)
        self.assertEqual([r["raw"] for r in report["observations"] if r["value"] is None],
                         ["Less than ½ unit.", "s"])
        self.assertEqual(report["revisions"][0]["delta"], 2)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})

    def test_damage_to_either_source_or_reference_aborts_whole_report(self):
        for path in (self.root / "example-2025.csv", self.meta / "outcome-1.json"):
            data = path.read_bytes()
            path.write_bytes(data.replace(b"81", b"91") if path.suffix == ".csv" else data.replace(b"2026", b"2000"))
            code, out, err = self.run_cli()
            self.assertEqual((code, out), (2, ""))
            self.assertIn("refused", err)
            path.write_bytes(data)

    def test_incomplete_duplicate_or_wrong_unit_series_refused(self):
        for rows in (self.new[:-3], self.new + [self.new[1]], self.new):
            if rows is self.new:
                rows[1][6] = "pounds"
            self.write(2026, rows)
            self.assertEqual(self.run_cli()[:2], (2, ""))
