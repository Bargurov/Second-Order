import tempfile
import unittest
from datetime import date
from pathlib import Path

import fuels_fakes
from second_order import chain_figures, fuels_notes, fuels_sources, fuels_view

DIESEL = "EER_EPD2DXL0_PF4_Y35NY_DPG"
SENTENCE = ("From {week_from} to {week_to}, Brent {week_brent_move} {week_brent_change} ({week_brent_pct}); "
            "the crack {month_crack_move} {month_crack_change}, diesel {week_diesel_move}; Brent {brent}, "
            "basket {basket}, crack {crack}, {brent_change}.")


class ChainFigures(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.content, self.snapshots = fuels_sources.CONTENT_DIR, Path(self.dir.name) / "snapshots"

    def figures(self, snapshot_id):
        return fuels_view.figures_for(self.content, self.snapshots, snapshot_id)

    def test_a_computed_sentence_equals_the_fuels_notes_fill(self):
        snapshot_id = fuels_fakes.write_snapshot(self.snapshots)
        figures = self.figures(snapshot_id)
        self.assertIsNotNone(figures)
        barrel, situation = figures
        reply = chain_figures.fill(SENTENCE, figures)
        self.assertIsNone(reply["problem"])
        self.assertEqual(reply["text"], fuels_notes.fill(SENTENCE, barrel, situation))
        self.assertNotIn("{", reply["text"])

    def test_the_figures_are_the_ones_the_fuels_page_shows(self):
        snapshot_id = fuels_fakes.write_snapshot(self.snapshots)
        page = fuels_view.view(self.content, self.snapshots)
        barrel, situation = self.figures(snapshot_id)
        self.assertEqual(barrel["crack"], page["barrel"]["crack"])
        self.assertEqual(barrel["date"], page["barrel"]["date"])
        self.assertEqual(situation, page["situation"])

    def test_a_missing_snapshot_withholds_it(self):
        fuels_fakes.write_snapshot(self.snapshots)
        self.assertIsNone(self.figures("0" * 64))
        reply = chain_figures.fill("Brent {brent}.", None)
        self.assertEqual(reply, {"text": None, "problem": chain_figures.NOT_HELD})

    def test_an_unverified_set_withholds_it(self):
        snapshot_id = fuels_fakes.write_snapshot(self.snapshots)
        path = next(self.snapshots.glob("*.json"))
        path.write_bytes(path.read_bytes().replace(b"stored", b"storex", 1))
        self.assertIsNone(self.figures(snapshot_id))

    def test_a_series_behind_withholds_it(self):
        snapshot_id = fuels_fakes.write_snapshot(self.snapshots, behind={"diesel": fuels_fakes.YEAR_BEHIND})
        reply = chain_figures.fill("Brent {brent}, crack {crack}.", self.figures(snapshot_id))
        self.assertEqual(reply, {"text": None, "problem": chain_figures.NOT_COMPUTED})

    def test_a_refused_series_withholds_it(self):
        snapshot_id = fuels_fakes.write_snapshot(self.snapshots, status={DIESEL: (404, {"error": {"code": "INVALID_ROUTE", "message": "SYNTHETIC"}})})
        reply = chain_figures.fill("Brent {brent}, crack {crack}.", self.figures(snapshot_id))
        self.assertEqual(reply, {"text": None, "problem": chain_figures.NOT_COMPUTED})

    def test_a_fred_snapshot_withholds_it(self):
        snapshot_id = fuels_fakes.write_fred_snapshot(self.snapshots)
        reply = chain_figures.fill("Brent {brent}.", self.figures(snapshot_id))
        self.assertEqual(reply, {"text": None, "problem": chain_figures.NOT_COMPUTED})

    def test_a_window_the_snapshot_does_not_compute_withholds_it(self):
        snapshot_id = fuels_fakes.write_snapshot(self.snapshots, start=date(2026, 11, 2))
        reply = chain_figures.fill("Over the month, Brent {month_brent_move}.", self.figures(snapshot_id))
        self.assertEqual(reply, {"text": None, "problem": chain_figures.NOT_COMPUTED})


if __name__ == "__main__":
    unittest.main()
