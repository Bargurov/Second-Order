"""The Israel source record's checks (israel_sources) on the SYNTHETIC record tests/fixtures/israel-content-synthetic,
and CBS's committed printed calendar (exportable). tests/test_israel_sources_private.py runs every test here again on
the committed record, which is private, and adds the checks that need it."""
import copy
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from second_order import boi_fx, cbs_cpi
from second_order.israel_sources import (SOURCES_FILE, CALENDAR_VERSION, CONTENT_DIR, KEYS, SCOPES, SOURCES_VERSION, IsraelRefused,
                                         load_cbs_calendar, load_sources, next_cbs_release, record_for)

PHRASES = ("permission granted", "approved by", "authorized by", "with the permission of")
SYNTHETIC = Path(__file__).resolve().parent / "fixtures" / "israel-content-synthetic"


def _write(folder: Path, name: str, payload: dict) -> None:
    (folder / name).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def _committed(folder: Path) -> tuple[dict, dict]:
    """The source record in `folder` and CBS's committed calendar."""
    sources = json.loads((folder / SOURCES_FILE).read_text(encoding="utf-8"))
    calendar = json.loads((CONTENT_DIR / "cbs-calendar.json").read_text(encoding="utf-8"))
    return sources, calendar


class IsraelSourcesTests(unittest.TestCase):
    SOURCES = SYNTHETIC  # the folder whose sources.json every test reads; the private subclass gives content/israel

    def refused(self, edit, name="sources.json") -> str:
        """The message of the refusal that `edit` (applied to a copy of the record or the calendar) provokes."""
        sources, calendar = _committed(self.SOURCES)
        target = sources if name == "sources.json" else calendar
        edit(target)
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "private").mkdir()
            _write(Path(folder), SOURCES_FILE, sources)
            _write(Path(folder), "cbs-calendar.json", calendar)
            with self.assertRaises(IsraelRefused) as caught:
                (load_sources if name == "sources.json" else load_cbs_calendar)(Path(folder))
        return str(caught.exception)

    def test_the_record_and_the_calendar_load(self):
        sources, digest = load_sources(self.SOURCES)
        self.assertEqual(sources["sources_version"], SOURCES_VERSION)
        self.assertEqual([r["key"] for r in sources["records"]], list(KEYS))
        self.assertRegex(digest, "^[0-9a-f]{64}$")
        for code, series in cbs_cpi.SERIES_TABLE.items():
            record = record_for(sources, f"cbs:{code}")
            self.assertEqual((record["name"], record["name_he"]), (series.name, series.name_he))
            self.assertEqual(record["scope"], "cbs_open_licence_assumption")
            self.assertIsNone(record["permission"])
            self.assertIsNone(record["fixing"])
        for key in ("boi:RER_USD_ILS", "boi:RER_EUR_ILS"):
            record = record_for(sources, key)
            self.assertEqual(record["scope"], boi_fx.SCOPE)
            self.assertEqual(record["permission"], {"state": "unresolved", "text": boi_fx.PERMISSION})
            self.assertEqual(set(record["fixing"]), {"quote", "url", "read_on"})
        self.assertEqual(record_for(sources, "eia:RBRTE")["scope"], "personal_and_private_demo")
        self.assertTrue(all(r["target_range"] is None for r in sources["records"]))
        self.assertTrue(all(r["basis"].endswith("A reading of the published terms, not legal advice.")
                            for r in sources["records"]))
        self.assertEqual(set(SCOPES), {r["scope"] for r in sources["records"]})
        with self.assertRaises(IsraelRefused):
            record_for(sources, "boi:RER_GBP_ILS")
        calendar = load_cbs_calendar()
        self.assertEqual(calendar["calendar_version"], CALENDAR_VERSION)
        self.assertEqual(calendar["source"]["release"], "362/2026")
        self.assertEqual(len(calendar["releases"]), 12)
        self.assertEqual(set(calendar), {"calendar_version", "source", "releases", "sha256"})
        self.assertRegex(calendar["sha256"], "^[0-9a-f]{64}$")

    def test_a_boi_record_must_be_personal_research_use_with_an_unresolved_permission(self):
        def granted(r):
            r["records"][3]["permission"]["state"] = "granted"

        def missing(r):
            r["records"][3]["permission"] = None

        def other_text(r):
            r["records"][4]["permission"]["text"] += " Fine."

        def other_scope(r):
            r["records"][3]["scope"] = "personal_and_private_demo"

        for edit in (granted, missing, other_text, other_scope):
            self.assertIn("records[", self.refused(edit))
        self.assertIn("records[3].permission", self.refused(missing))

    def test_words_that_present_permission_as_given_are_refused(self):
        for phrase in PHRASES:
            for field in ("basis", "credit"):
                message = self.refused(lambda r, p=phrase, f=field: r["records"][4].update({f: r["records"][4][f] + " " + p.upper()}))
                self.assertIn(f"records[4].{field}", message)
                self.assertNotIn(phrase.upper(), message)

    def test_a_term_url_must_be_https_and_read_on_an_iso_date(self):
        for edit, field in ((lambda r: r["records"][0]["terms"][0].update(url="http://www.cbs.gov.il/x"), "url"),
                            (lambda r: r["records"][0]["terms"][0].update(read_on="13/12/2026"), "read_on"),
                            (lambda r: r["records"][0]["terms"][0].update(read_on="2026-02-30"), "read_on"),
                            (lambda r: r["records"][5]["terms"][0].update(url="ftp://eia.gov/x"), "url")):
            message = self.refused(edit)
            self.assertIn(f".terms[0].{field}", message)
            self.assertNotIn("http://www.cbs", message)
            self.assertNotIn("13/12/2026", message)

    def test_an_unknown_key_or_scope_is_refused(self):
        self.assertIn("records[0].key", self.refused(lambda r: r["records"][0].update(key="cbs:999999")))
        self.assertIn("records[0].scope", self.refused(lambda r: r["records"][0].update(scope="public_domain")))
        self.assertIn("records", self.refused(lambda r: r["records"].pop()))
        self.assertIn("records[0]", self.refused(lambda r: r["records"][0].update(extra=1)))
        self.assertIn("records[1].name_he", self.refused(lambda r: r["records"][1].update(name_he="x")))
        self.assertIn("records[3].target_range", self.refused(lambda r: r["records"][3].update(target_range=[1, 2])))

    def test_a_missing_file_and_a_bad_calendar_are_refused_by_file_and_field(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(IsraelRefused) as caught:
                load_cbs_calendar(Path(folder))
            self.assertIn("cbs-calendar", str(caught.exception))
        self.assertIn("releases[2].date", self.refused(lambda r: r["releases"][2].update(date="2027-02-30"), "cbs"))
        self.assertIn("releases[2].time_israel", self.refused(lambda r: r["releases"][2].update(time_israel="6:30pm"), "cbs"))
        self.assertIn("releases", self.refused(lambda r: r["releases"].reverse(), "cbs"))
        self.assertIn("source.release", self.refused(lambda r: r["source"].update(release="363/2026"), "cbs"))

    def test_the_next_release_after_13_december_2026_is_15_december_18_30(self):
        calendar = load_cbs_calendar()
        nxt = next_cbs_release(calendar, datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc))
        self.assertEqual((nxt["index_month"], nxt["printed_label"], nxt["date"], nxt["time_israel"]),
                         ("2026-11", "November 2026", "2026-12-15", "18:30"))
        self.assertEqual(nxt["at_utc"], "2026-12-15T16:30:00+00:00")
        self.assertEqual(nxt["source"], calendar["source"])
        with self.assertRaises(ValueError):
            next_cbs_release(calendar, datetime(2026, 12, 13, 9, 0))
        israel_evening = datetime(2026, 12, 15, 18, 31, tzinfo=timezone(timedelta(hours=2)))
        self.assertEqual(next_cbs_release(calendar, israel_evening)["index_month"], "2026-12")

    def test_a_summer_row_converts_with_summer_time(self):
        calendar = load_cbs_calendar()
        nxt = next_cbs_release(calendar, datetime(2027, 8, 1, tzinfo=timezone.utc))
        self.assertEqual((nxt["index_month"], nxt["time_israel"]), ("2027-07", "18:30"))
        self.assertEqual(nxt["at_utc"], "2027-08-15T15:30:00+00:00")

    def test_after_the_last_row_there_is_no_next_release(self):
        calendar = load_cbs_calendar()
        self.assertIsNone(next_cbs_release(calendar, datetime(2027, 11, 15, 16, 31, tzinfo=timezone.utc)))
        self.assertIsNotNone(next_cbs_release(calendar, datetime(2027, 11, 15, 16, 29, tzinfo=timezone.utc)))

    def test_the_misprinted_row_keeps_its_label_and_note(self):
        last = load_cbs_calendar()["releases"][-1]
        self.assertEqual((last["index_month"], last["printed_label"], last["date"]),
                         ("2027-10", "October 2026", "2027-11-15"))
        self.assertEqual(last["note"], "Printed as October 2026 in release 362/2026; the row follows September 2027.")
        calendar = load_cbs_calendar()
        self.assertTrue(all(row["note"] is None for row in calendar["releases"][:-1]))
        self.assertEqual(calendar["releases"][1]["printed_label"], "December 2026 and Annual Summary of 2026")
        self.assertEqual(next_cbs_release(calendar, datetime(2027, 11, 1, tzinfo=timezone.utc))["printed_label"],
                         "October 2026")


if __name__ == "__main__":
    unittest.main()
