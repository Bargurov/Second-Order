"""Agreement checks (cbs_history_checks) on SYNTHETIC worlds: months 2031-02 to 2031-04, built through
cbs_cpi.refresh (monitor), cbs_history.refresh (history) and cbs_releases.record (recorded releases)."""
import copy
from datetime import date, datetime, timezone
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cbs_fakes import Network, answer, clock, month  # noqa: E402
from cbs_history_fakes import JSON_TYPE, fetch_from, row, rules_world, window_answer  # noqa: E402
from second_order import cbs_cpi, cbs_history as h, cbs_history_view as v, cbs_releases  # noqa: E402
from second_order import cbs_history_checks as c  # noqa: E402
from second_order.cbs_history_rules import load_rules  # noqa: E402

CODE = 120010
ROWS = (("2031-02", "116.9", "0.2", "2.4"), ("2031-03", "117.1", "0.2", "2.5"), ("2031-04", "117.4", "0.3", "2.6"))
MOMENT = datetime(2031, 5, 16, 6, 0, tzinfo=timezone.utc)
URL = "https://www.cbs.gov.il/en/mediarelease/Madad/Pages/2031/synthetic-april-2031.aspx"
TEXT = "Release 140/2031. Jerusalem, May 15, 2031. The index for April 2031 rose (invented text)."


def history_rows(rows=ROWS, base="Average 2030"):
    return [row(int(p[:4]), int(p[5:]), val, percent=pc, percent_year=py, base=base) for p, val, pc, py in rows]


def monitor_rows(rows=ROWS, base="Average 2030"):
    return [month(int(p[:4]), int(p[5:]), val, percent=pc, percent_year=py, base=base) for p, val, pc, py in rows]


class World(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.rules = load_rules(rules_world(self.tmp))

    def history(self, rows=ROWS, base="Average 2030"):
        folder = self.tmp / "history" / "120010"
        fetch = fetch_from({h.window_url(CODE, 2030): h.Answer(200, JSON_TYPE, window_answer(*history_rows(rows, base)))})
        result = h.refresh(folder, CODE, "window", 2030, fetch, lambda: MOMENT, self.rules)
        self.assertEqual(result["outcome"], "ok", result["detail"])
        return v.view(folder, CODE, self.rules)

    def monitor(self, rows=ROWS, base="Average 2030"):
        folder = self.tmp / "cbs"
        result = cbs_cpi.refresh(folder, Network(answer(*monitor_rows(rows, base))),
                                 clock("2031-05-16T06:02:09+00:00", "2031-05-16T06:02:11+00:00"))
        self.assertEqual(result["outcome"], "ok", result["detail"])
        return cbs_cpi.view(folder)


class MonitorTests(World):
    def test_monitor_agrees(self):
        history, monitor = self.history(), self.monitor()
        self.assertEqual(c.monitor_agreement(history, monitor),
                         {"compared": 3, "agree": 3, "differ": [], "only_monitor": []})

    def test_monitor_differs_reported(self):
        history = self.history()
        monitor = self.monitor(rows=(ROWS[0], ROWS[1], ("2031-04", "117.4", "0.4", "2.6")))
        before = copy.deepcopy((history, monitor))
        self.assertEqual(c.monitor_agreement(history, monitor),
                         {"compared": 3, "agree": 2, "only_monitor": [],
                          "differ": [{"period": "2031-04", "field": "percent", "history": "0.3", "monitor": "0.4"}]})
        self.assertEqual((history, monitor), before)

    def test_decimal_comparison(self):
        monitor = self.monitor(rows=(("2031-02", "116.90", "0.20", "2.4"),))
        self.assertEqual(c.monitor_agreement(self.history(), monitor)["differ"], [])

    def test_monitor_only_months(self):
        history = self.history(rows=ROWS[:2])
        result = c.monitor_agreement(history, self.monitor())
        self.assertEqual(result["only_monitor"], ["2031-04"])
        self.assertEqual((result["compared"], result["agree"]), (2, 2))

    def test_different_base_label_not_compared(self):
        history = self.history(rows=ROWS[:2])
        result = c.monitor_agreement(history, self.monitor_other_base())
        # 02 and 03 are held under another label (neither compared nor monitor-only); 04 is not held at all
        self.assertEqual(result, {"compared": 0, "agree": 0, "differ": [], "only_monitor": ["2031-04"]})

    def monitor_other_base(self):
        folder = self.tmp / "cbs-other"
        cbs_cpi.refresh(folder, Network(answer(*monitor_rows(base="Average 2032"))),
                        clock("2031-05-16T06:02:09+00:00", "2031-05-16T06:02:11+00:00"))
        return cbs_cpi.view(folder)

    def test_failed_newest_attempt_still_compares_held_months(self):
        history, monitor = self.history(), self.monitor()
        folder = self.tmp / "cbs"
        failed = cbs_cpi.refresh(folder, Network(cbs_cpi.Answer(500, "text/plain", b"error")),
                                 clock("2031-06-16T06:02:09+00:00", "2031-06-16T06:02:11+00:00"))
        self.assertEqual(failed["outcome"], "failed")
        after = cbs_cpi.view(folder)
        self.assertEqual(after["state"], "failed")
        self.assertEqual(c.monitor_agreement(history, after),
                         {"compared": 3, "agree": 3, "differ": [], "only_monitor": []})

    def test_nothing_to_compare(self):
        history = self.history()
        never = cbs_cpi.view(self.tmp / "nowhere")
        self.assertEqual(c.monitor_agreement(history, never),
                         {"compared": 0, "agree": 0, "differ": [], "only_monitor": []})
        empty = v.view(self.tmp / "none" / "120010", CODE, self.rules)
        self.assertEqual(c.monitor_agreement(empty, self.monitor())["compared"], 0)


class ReleaseTests(World):
    def recorded(self, dated=date(2031, 5, 15), text=TEXT):
        folder = self.tmp / "cbs"
        cbs_releases.record(folder, "2031-04", "140/2031", dated, URL, b"<html>x</html>", text, lambda: MOMENT)
        return cbs_releases.releases(folder)[0]

    @staticmethod
    def ours(printed_date="2031-05-15"):
        return {"releases": {"2031-04": {"number": "140/2031", "printed_date": printed_date, "printed_time": None,
                                         "url": URL, "read_on": "2031-05-16", "evidence": "release header",
                                         "printed": {}},
                             "2031-03": {"number": None, "printed_date": None, "printed_time": None, "url": URL,
                                         "read_on": "2031-05-16", "evidence": "price statistics monthly",
                                         "printed": {}}}}

    def test_release_agreement(self):
        recorded, ours = self.recorded(), self.ours()
        before = copy.deepcopy((recorded, ours))
        self.assertEqual(c.release_agreement(ours, recorded), {"compared": 1, "agree": 1, "differ": []})
        self.assertEqual((recorded, ours), before)

    def test_one_day_apart_differs(self):
        result = c.release_agreement(self.ours("2031-05-14"), self.recorded())
        self.assertEqual(result, {"compared": 1, "agree": 0,
                                  "differ": [{"period": "2031-04", "ours": "2031-05-14", "recorded": "2031-05-15"}]})

    def test_nothing_recorded_compares_nothing(self):
        self.assertEqual(c.release_agreement(self.ours(), {}), {"compared": 0, "agree": 0, "differ": []})


class PrintingTests(World):
    @staticmethod
    def releases(**changes):
        printed = {"value": "117.4", "base": "Average 2030", "percent": "0.3", "percent_year": "2.6"}
        printed.update(changes)
        return {"releases": {
            "2031-04": {"number": "140/2031", "printed_date": "2031-05-15", "printed_time": None, "url": "u",
                        "read_on": "2031-05-16", "evidence": "release header", "printed": {"120010": printed}},
            "2031-03": {"number": None, "printed_date": None, "printed_time": None, "url": "u",
                        "read_on": "2031-05-16", "evidence": "price statistics monthly",
                        "printed": {"120010": {"value": "117.10", "percent": "0.2"}, "140690": {"percent": "0.1"}}},
            "2031-09": {"number": None, "printed_date": None, "printed_time": None, "url": "u",
                        "read_on": "2031-05-16", "evidence": "price statistics monthly",
                        "printed": {"120010": {"value": "1.0"}}}}}

    def test_printing_agreement(self):
        releases, views = self.releases(), {CODE: self.history()}
        before = copy.deepcopy((releases, views))
        self.assertEqual(c.printing_agreement(releases, views),
                         {"checked": 2, "checked_on_release": 1, "agree": 2, "differ": []})
        self.assertEqual((releases, views), before)

    def test_one_differing_field_listed(self):
        result = c.printing_agreement(self.releases(value="117.5", base="Average 2031"), {CODE: self.history()})
        self.assertEqual((result["checked"], result["checked_on_release"], result["agree"]), (2, 1, 1))
        self.assertEqual(result["differ"], [
            {"period": "2031-04", "series": "120010", "field": "value", "printed": "117.5", "served": "117.4"},
            {"period": "2031-04", "series": "120010", "field": "base", "printed": "Average 2031",
             "served": "Average 2030"}])

    def test_no_view_nothing_checked(self):
        self.assertEqual(c.printing_agreement(self.releases(), {}),
                         {"checked": 0, "checked_on_release": 0, "agree": 0, "differ": []})


if __name__ == "__main__":
    unittest.main()
