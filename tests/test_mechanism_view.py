"""The view's one-line summary, on a SYNTHETIC view. The view tests that build the committed Hormuz view live in
tests/test_mechanism_view_private.py (private; not in the public repository), because the public export leaves the
graph content out. This test is moved from there byte for byte."""
import unittest

from second_order import mechanism_graph as mg


class CheckCommand(unittest.TestCase):
    """The check command's summary line counts every state and direction level it sees."""

    def test_the_summary_counts_every_state(self):
        shown = {"id": "SYNTHETIC", "projection": {"version": 1}, "nodes": [], "notices": [],
                 "edges": [{"state": s, "binding": {"level": level}} for s, level in
                           (("supported", "source"), ("computed", "source"), ("reference", "SYNTHETIC"))]}
        self.assertEqual(mg.summary(shown), "SYNTHETIC v1: 3 lines (1 supported, 1 computed, 1 reference); "
                                            "direction 2 source, 1 SYNTHETIC; 0 nodes")


if __name__ == "__main__":
    unittest.main()
