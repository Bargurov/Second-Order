"""SYNTHETIC local CBS files, using the two independent storage formats."""
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

from second_order import cbs_cpi, cbs_history, cbs_history_rules, israel_view
from tests import cbs_fakes as current, cbs_history_fakes as history

NOW = datetime(2031, 1, 1, tzinfo=timezone.utc)


class LongHistory(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.monitor = self.root / "cbs"
        self.folder = self.root / "cbs-history" / "120010"
        rules = cbs_history_rules.load_rules()
        for number in ("101.0", "101.3"):
            body = history.window_answer(history.row(1998, 12, "100.0", base="Average 1993"),
                                         history.row(1999, 1, "100.2", base="Average 1998"),
                                         history.row(1999, 12, number, base="Average 1998"),
                                         name=rules["series"]["120010"]["names"][0])
            fetch = history.fetch_from({cbs_history.window_url(120010, 1990):
                                        cbs_history.Answer(200, history.JSON_TYPE, body)})
            result = cbs_history.refresh(self.folder, 120010, "window", 1990, fetch, lambda: NOW, rules)
            self.assertEqual(result["outcome"], "ok")

    def view(self, root, synthetic=False):
        return israel_view.view(cbs_root=root, boi_root=None, fuels_content=self.root, fuels_snapshots=None,
                                content=self.root, now=NOW, synthetic=synthetic)

    def test_compares_only_unambiguous_months_without_returning_history_values(self):
        for base in ("Average 1993", "Average 1998"):
            answer = current.answer(current.month(1998, 12, "100.0", base=base),
                                    current.month(1999, 1, "100.20", base="Average 1998"),
                                    current.month(1999, 12, "103.1", base="Average 1998"))
            cbs_cpi.refresh(self.monitor, current.Network(answer), lambda: NOW, 24)
        reply = self.view(self.monitor)
        self.assertIn("history", reply)
        held = reply["history"]
        self.assertEqual(set(held), {"120010", "140690", "110045"})
        self.assertEqual(held["140690"]["state"], "never_refreshed")
        self.assertEqual(held["120010"], {"state": "ok", "first": "1998-12", "last": "1999-12", "held": 3,
                                         "revised": 1, "gaps": 10, "omissions": 0, "conflicts": 0,
                                         "compared": 2, "agree": 1, "excluded": 1, "differences": ["1999-12"]})
        self.assertNotIn("101.3", json.dumps(held))
        self.assertNotIn(self.root.name, json.dumps(held))

    def test_live_sibling_only_and_unreadable_records_isolated(self):
        for root, synthetic in ((None, False), (self.root / "alternate", False), (self.monitor, True)):
            self.assertNotIn("history", self.view(root, synthetic))
        (self.folder / "retrievals" / "000001.body").chmod(0o600)
        (self.folder / "retrievals" / "000001.body").write_bytes(b"broken")
        reply = self.view(self.monitor)
        self.assertIn("history", reply)
        self.assertEqual(reply["history"]["120010"]["state"], "unreadable")
        self.assertEqual(reply["history"]["120010"]["held"], 0)
        self.assertEqual(reply["cpi"]["120010"]["state"], "never_refreshed")
