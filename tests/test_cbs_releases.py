"""CBS release documents recorded as evidence of their printed date only. Every document here is SYNTHETIC."""
from datetime import date, datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

from second_order import cbs_releases

URL = "https://www.cbs.gov.il/en/mediarelease/Madad/Pages/2031/synthetic-april-2031.aspx"
TEXT = "Release 140/2031. Jerusalem, May 15, 2031. The index for April 2031 rose (invented text)."
KEYS = {"release_version", "series", "period", "number", "dated", "url", "document_sha256", "document_bytes",
        "recorded_at", "checks"}


def clock():
    return datetime(2031, 5, 16, 8, 0, 0, tzinfo=timezone.utc)


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.dir = self.folder / "releases" / "120010"

    def record(self, **changes):
        arguments = {"period": "2031-04", "number": "140/2031", "dated": date(2031, 5, 15), "url": URL,
                     "document": b"<html>synthetic</html>", "text": TEXT, "clock": clock}
        arguments.update(changes)
        return cbs_releases.record(self.folder, **arguments)

    def refused(self, sentence=None, **changes):
        with self.assertRaises(cbs_releases.ReleaseRefused) as caught:
            self.record(**changes)
        self.assertFalse(self.dir.exists() and any(self.dir.iterdir()))
        return str(caught.exception)

    def test_accepted_record_has_exact_keys_and_no_publication_fields(self):
        written = self.record()
        self.assertEqual(set(written), KEYS)
        self.assertFalse([key for key in written if "publish" in key or "embargo" in key or "time" in key])
        self.assertEqual(written["dated"], "2031-05-15")
        self.assertEqual(written["recorded_at"], "2031-05-16T08:00:00+00:00")
        self.assertEqual(written["checks"], {"number": True, "printed_date": True, "index_month": True})
        self.assertEqual(written["document_bytes"], len(b"<html>synthetic</html>"))
        self.assertEqual(json.loads((self.dir / "2031-04.json").read_bytes()), written)
        self.assertEqual((self.dir / "2031-04.doc").read_bytes(), b"<html>synthetic</html>")
        self.assertNotIn(b"\r\n", (self.dir / "2031-04.json").read_bytes())

    def test_releases_reads_back_by_period(self):
        written = self.record()
        self.assertEqual(cbs_releases.releases(self.folder), ({"2031-04": written}, None))

    def test_missing_folder_is_empty_and_creates_nothing(self):
        missing = self.folder / "none"
        self.assertEqual(cbs_releases.releases(missing), ({}, None))
        self.assertFalse(missing.exists())

    def test_refusals_write_nothing(self):
        self.refused(url="https://example.com/en/mediarelease/Madad/x")
        self.refused(url="http://www.cbs.gov.il/en/mediarelease/Madad/x")
        self.refused(number="14/31")
        self.refused(number="140-2031")
        self.refused(text=TEXT.replace("140/2031", "141/2031"))
        self.refused(text=TEXT.replace("May 15, 2031", "May 14, 2031"))
        self.refused(text=TEXT.replace("April 2031", "March 2031"))
        self.refused(dated=date(2031, 4, 30), text=TEXT.replace("May 15", "April 30"))
        self.refused(document=b"x" * (10 * 1024 * 1024 + 1))
        self.refused(period="2031-13")
        self.refused(period="April")

    def test_checks_match_whole_numbers_and_dates(self):
        self.refused(number="014/2031", text=TEXT.replace("140/2031", "114/2031"))
        self.refused(dated=date(2031, 5, 1), text=TEXT.replace("May 15, 2031", "May 15, 20315"))
        self.refused(text=TEXT.replace("April 2031", "April 20311"))
        self.refused(number="14/2031")

    def test_interrupted_record_leaves_the_others_readable_and_can_be_completed(self):
        other = self.record(period="2031-03", text=TEXT.replace("April", "March").replace("140", "139").replace("May", "April"),
                            dated=date(2031, 4, 15), number="139/2031", url=URL.replace("april", "march"))
        (self.dir / "2031-04.doc").write_bytes(b"<html>synthetic</html>")
        (self.dir / ".2031-05.json-ab12.tmp").write_bytes(b"half")
        self.assertEqual(cbs_releases.releases(self.folder), ({"2031-03": other}, None))
        done = self.record()
        self.assertEqual(cbs_releases.releases(self.folder)[0]["2031-04"], done)

    def test_unexpected_file_is_a_problem(self):
        self.record()
        (self.dir / "notes.txt").write_bytes(b"x")
        self.assertEqual(cbs_releases.releases(self.folder), ({}, cbs_releases.UNREADABLE))

    def test_date_on_first_of_next_month_is_accepted_and_printed_without_padding(self):
        written = self.record(dated=date(2031, 5, 5), text=TEXT.replace("May 15", "May 5"))
        self.assertEqual(written["dated"], "2031-05-05")

    def test_second_record_for_a_period_is_refused_and_changes_nothing(self):
        self.record()
        before = (self.dir / "2031-04.json").read_bytes()
        with self.assertRaises(cbs_releases.ReleaseRefused):
            self.record(document=b"other")
        self.assertEqual((self.dir / "2031-04.json").read_bytes(), before)
        self.assertEqual((self.dir / "2031-04.doc").read_bytes(), b"<html>synthetic</html>")

    def test_changed_document_gives_a_problem_and_nothing(self):
        self.record()
        doc = self.dir / "2031-04.doc"
        doc.chmod(0o666)
        doc.write_bytes(b"changed")
        found, problem = cbs_releases.releases(self.folder)
        self.assertEqual(found, {})
        self.assertEqual(problem, cbs_releases.UNREADABLE)

    def test_record_edited_or_misnamed_gives_a_problem(self):
        self.record()
        path = self.dir / "2031-04.json"
        data = json.loads(path.read_bytes())
        path.chmod(0o666)
        path.write_bytes(json.dumps({**data, "published_at": "08:30"}).encode())
        self.assertEqual(cbs_releases.releases(self.folder), ({}, cbs_releases.UNREADABLE))
        path.write_bytes(json.dumps({**data, "period": "2031-03"}).encode())
        self.assertEqual(cbs_releases.releases(self.folder), ({}, cbs_releases.UNREADABLE))


if __name__ == "__main__":
    unittest.main()
