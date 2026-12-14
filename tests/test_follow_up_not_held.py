"""The follow-up reply for an entry the inbox does not hold while its source's archive cannot be read: captured from
the route as the frontend reader's fixture (never hand-written)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from second_order import inbox_archive  # noqa: E402
import test_desk_api  # noqa: E402

UNHELD = "eia-todayinenergy:0123456789abcdef0123"


class NotHeld(test_desk_api.Desk):
    def test_frontend_fixture_of_an_entry_not_held_with_an_unreadable_archive(self):
        inbox_archive.archive_path(self.inbox, "eia-todayinenergy").write_bytes(b"not json")
        with self.app() as client:
            shown = self.follow_view(client, UNHELD)
            self.assertEqual((shown["held"], shown["current"], shown["versions"]), (False, None, []))
            self.assertEqual(shown["archive"],
                             {"state": "unreadable", "problem": "The local archive is not readable JSON"})
            self.check_fixture("follow-up-unreadable-archive.json", shown)


if __name__ == "__main__":
    unittest.main()
