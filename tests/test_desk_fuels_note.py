"""The Desk's fuels note member: Newer data is held only when a later snapshot brings new or revised prices, never for
a later retrieval of the same data. On test_desk_view's synthetic world."""
from datetime import datetime, timezone
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import fuels_fakes  # noqa: E402
from test_desk_view import Desk  # noqa: E402


class FuelsNote(Desk):
    def member(self) -> dict:
        return next(item for item in self.family(self.view(), "analyses")["members"] if item["id"] == "fuels-note")

    def test_the_fuels_note_is_not_newer_after_a_same_data_retrieval(self):
        fuels_fakes.write_snapshot(self.fuels_snapshots, retrieved=datetime(2026, 11, 10, 14, tzinfo=timezone.utc))
        note = self.member()
        self.assertEqual((note["state"], note["newer_held"]), ("current", None))

    def test_the_fuels_note_is_newer_after_new_prices(self):
        # The note is bound to a snapshot that ends 3 Nov; a later snapshot with a revised 3 Nov and a later retrieval.
        fuels_fakes.write_snapshot(self.fuels_snapshots, variant="negative",
                                   retrieved=datetime(2026, 11, 10, 14, tzinfo=timezone.utc))
        note = self.member()
        self.assertEqual(note["state"], "newer_held")
        self.assertEqual(note["newer_held"], "a fuels snapshot retrieved on 2026-11-10 holds "
                                             "EIA revised 1 price already held, on 2026-11-03")
        self.assertEqual(note["sentence"], "Newer data is held: a fuels snapshot retrieved on 2026-11-10 holds "
                                           "EIA revised 1 price already held, on 2026-11-03.")


if __name__ == "__main__":
    unittest.main()
