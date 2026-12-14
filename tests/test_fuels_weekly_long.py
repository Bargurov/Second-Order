"""The long history (fuels-weekly-long-0.1): the retained SYNTHETIC history file read to its full length, locally.
Temporary folders only; no network, no key, never the real data/ folder."""
from datetime import date, timedelta
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import httpx

from second_order import fuels_weekly_file, fuels_weekly_long, fuels_weekly_snapshots, fuels_weekly_sources
from second_order.fred import ImportRefused
import fuels_history_fakes
from fuels_history_fakes import HISTORY_LAST_MODIFIED, HISTORY_RETRIEVED, HISTORY_ROWS

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "tests" / "fixtures" / "fuels-history" / "WDISTUS1w-synthetic.xls"
CONTENT = fuels_weekly_sources.CONTENT_DIR


def import_snapshot(weekly: Path) -> str:
    """The 0.3 snapshot of the SYNTHETIC workbook, by the import path of the history file (a mock transport)."""
    def handler(request):
        return httpx.Response(200, content=FIXTURE.read_bytes(), headers={
            "Content-Type": fuels_weekly_file.EXCEL_TYPE, "Last-Modified": HISTORY_LAST_MODIFIED})
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return fuels_weekly_file.import_history_file(weekly, CONTENT, "WDISTUS1", client,
                                                 lambda: HISTORY_RETRIEVED)["snapshot_id"]


def the_long_files(weekly: Path) -> list[Path]:
    folder = fuels_weekly_long.long_folder(weekly)
    return sorted(folder.iterdir()) if folder.is_dir() else []


class LongHistory(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.weekly = self.root / "weekly"

    def test_the_long_file_keeps_every_row_of_the_retained_file(self):
        snapshot_id = import_snapshot(self.weekly)
        window = fuels_weekly_snapshots.load_weekly(self.weekly)["snapshots"][0]["series"]["WDISTUS1"]["observations"]
        report = fuels_weekly_file.import_long_history(self.weekly, CONTENT, "WDISTUS1")
        first, last = HISTORY_ROWS[0][0], HISTORY_ROWS[-1][0]
        every = [first + timedelta(weeks=n) for n in range((last - first).days // 7 + 1)]
        listed = {week for week, _ in HISTORY_ROWS}
        absent = [week.isoformat() for week in every if week not in listed]
        self.assertEqual((report["weeks"], report["first"], report["last"]),
                         (len(HISTORY_ROWS), first.isoformat(), last.isoformat()))
        self.assertGreater(report["weeks"], len(window))  # not the six-year window
        self.assertEqual(report["absent_fridays"], absent)
        got = fuels_weekly_long.load_long(self.weekly, "WDISTUS1")
        self.assertEqual((got["state"], got["problem"], got["long_id"], got["snapshot_id"], got["retrieved_on"]),
                         ("verified", None, report["long_id"], snapshot_id, "2026-12-03"))
        self.assertEqual(len(got["values"]), len(HISTORY_ROWS))
        self.assertEqual(sorted(got["values"]), [week for week, _ in HISTORY_ROWS])
        self.assertIsNone(got["values"][fuels_history_fakes.NULL_WEEK])
        self.assertEqual(got["values"][last], HISTORY_ROWS[-1][1])
        self.assertEqual(got["absent_fridays"], absent)

    def test_a_friday_the_file_does_not_list_is_named_never_filled(self):
        import_snapshot(self.weekly)
        snapshot = fuels_weekly_snapshots.load_weekly(self.weekly)["snapshots"][0]
        record = snapshot["series"]["WDISTUS1"]["terms"]
        gap = HISTORY_ROWS[10][0]
        rows = [row for row in HISTORY_ROWS if row[0] != gap]
        made = fuels_weekly_file.long_history_payload(fuels_history_fakes.synthetic_book(rows=rows), b"", record, snapshot)
        self.assertEqual(made["absent_fridays"], [gap.isoformat()])
        self.assertNotIn(gap.isoformat(), [day for day, _ in made["observations"]])
        self.assertEqual(len(made["observations"]), len(rows))

    def test_the_copy_must_match_the_snapshot_record(self):
        import_snapshot(self.weekly)
        copy = next((self.root / "weekly-files").iterdir())
        data = bytearray(copy.read_bytes())
        data[-1] ^= 1
        copy.write_bytes(bytes(data))
        with self.assertRaises(ImportRefused) as raised:
            fuels_weekly_file.import_long_history(self.weekly, CONTENT, "WDISTUS1")
        self.assertIn("does not match", str(raised.exception))
        self.assertEqual(the_long_files(self.weekly), [])
        self.assertEqual(fuels_weekly_long.load_long(self.weekly, "WDISTUS1")["state"], "missing")

    def test_without_a_history_file_snapshot_the_import_names_the_refresh(self):
        with self.assertRaises(ImportRefused) as raised:
            fuels_weekly_file.import_long_history(self.weekly, CONTENT, "WDISTUS1")
        self.assertIn("fuels refresh --weekly-only --series WDISTUS1 --history-file", str(raised.exception))
        self.assertEqual(the_long_files(self.weekly), [])

    def test_the_import_is_write_once(self):
        import_snapshot(self.weekly)
        first = fuels_weekly_file.import_long_history(self.weekly, CONTENT, "WDISTUS1")
        second = fuels_weekly_file.import_long_history(self.weekly, CONTENT, "WDISTUS1")
        self.assertEqual((first["created"], second["created"]), (True, False))
        self.assertEqual(first["long_id"], second["long_id"])
        self.assertEqual([path.name for path in the_long_files(self.weekly)], [f"{first['long_id']}.json"])

    def test_a_changed_long_file_is_changed_not_read(self):
        import_snapshot(self.weekly)
        report = fuels_weekly_file.import_long_history(self.weekly, CONTENT, "WDISTUS1")
        path = the_long_files(self.weekly)[0]
        document = json.loads(path.read_text(encoding="utf-8"))
        document["observations"][0][1] = "1"
        path.write_text(json.dumps(document), encoding="utf-8", newline="\n")
        got = fuels_weekly_long.load_long(self.weekly, "WDISTUS1")
        self.assertEqual((got["state"], got["values"]), ("changed", {}))
        self.assertIn(report["long_id"][:12], got["problem"])

    def test_no_folder_or_another_series_is_missing(self):
        self.assertEqual(fuels_weekly_long.load_long(self.weekly, "WDISTUS1")["state"], "missing")
        self.assertEqual(fuels_weekly_long.load_long(None, "WDISTUS1")["state"], "missing")
        import_snapshot(self.weekly)
        fuels_weekly_file.import_long_history(self.weekly, CONTENT, "WDISTUS1")
        other = fuels_weekly_long.load_long(self.weekly, "WCESTUS1")
        self.assertEqual((other["state"], other["values"]), ("missing", {}))
        self.assertIn("fuels long-history --series WCESTUS1", other["problem"])

    def test_reading_the_long_file_imports_no_network_module_and_no_xlrd(self):
        code = ("import sys; import second_order.fuels_weekly_long as m; m.load_long(None, 'WDISTUS1'); "
                "print([n for n in ('httpx', 'xlrd', 'second_order.fuels_weekly_file', 'second_order.fuels_eia', "
                "'second_order.fuels_weekly_eia') if n in sys.modules])")
        done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.stdout.strip(), "[]", done.stderr)

    def test_the_command_prints_counts_never_a_value(self):
        import_snapshot(self.weekly)
        done = subprocess.run([sys.executable, "-m", "second_order", "fuels", "long-history", "--series", "WDISTUS1",
                               "--snapshots", str(self.root / "snapshots")],
                              cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        report = json.loads(done.stdout)
        self.assertEqual((report["weeks"], report["first"], report["last"], report["created"]),
                         (len(HISTORY_ROWS), HISTORY_ROWS[0][0].isoformat(), HISTORY_ROWS[-1][0].isoformat(), True))
        self.assertEqual(report["absent_fridays"], 0)  # the fixture lists every Friday
        self.assertEqual(len(the_long_files(self.weekly)), 1)
        values = {str(value) for _, value in HISTORY_ROWS if value is not None}
        self.assertFalse(values & {str(item) for item in report.values()})
        self.assertNotIn("observations", done.stdout)


if __name__ == "__main__":
    unittest.main()
