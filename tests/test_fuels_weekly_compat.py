"""Guards that pin today's price-side fuels behaviour. They pass before the weekly figures exist and after every task."""
import tempfile
import unittest
from pathlib import Path

from second_order import fuels_snapshots, fuels_view
import fuels_fakes

# The synthetic positive price snapshot, read before any change (2026-11-16):
PRICE_SNAPSHOT_ID = "71d4f7c85e0669c45ab14d8fc13e8996b7b1056a5890c23d5ade711b03dfac15"


class FuelsWeeklyCompatTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_the_synthetic_price_snapshot_is_byte_for_byte_as_before(self):
        self.assertEqual(fuels_fakes.write_snapshot(self.root / "snaps"), PRICE_SNAPSHOT_ID)

    def test_the_price_snapshot_reader_keeps_its_versions_and_messages(self):
        self.assertEqual(fuels_snapshots.READABLE_VERSIONS, ("fuels-snapshot-0.1", "fuels-snapshot-0.2"))
        self.assertEqual(fuels_snapshots.load_all(self.root / "none")["problem"], fuels_snapshots.MISSING)
        folder = self.root / "snaps"
        snapshot_id = fuels_fakes.write_snapshot(folder)
        (folder / f"{snapshot_id}.json").rename(folder / "renamed.json")
        result = fuels_snapshots.load_all(folder)
        self.assertEqual(result["state"], "changed")
        self.assertEqual(result["snapshots"], [])
        self.assertEqual(result["problem"], "Fuels snapshot renamed.json has a name that is not its content hash; "
                                            "every price is withheld.")

    def test_the_fuels_view_has_no_weekly_field(self):
        world = fuels_fakes.write_world(self.root)
        page = fuels_view.view(world["content"], world["snapshots"])
        self.assertEqual(page["view_version"], "fuels-view-0.7")
        self.assertNotIn("weekly", page)


if __name__ == "__main__":
    unittest.main()
