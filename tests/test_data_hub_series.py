"""Behavioural tests for the Data Hub series engine. All data is SYNTHETIC, dated 2041."""
import time
import unittest
from datetime import datetime, timezone

from second_order import data_hub_series as S


def vintage(vid, retrieved, observations, window=("2041-03-01", "2041-03-31"), state="stored", **extra):
    base = {
        "vintage_id": vid, "kind": "snapshot", "source": "SYNTHETIC", "retrieved_at": retrieved,
        "published": None, "published_basis": None, "server_last_modified": None, "provider_prepared": None,
        "window": list(window) if window else None, "state": state, "problem": None,
        "record_changed": False, "observations": [list(o) for o in observations],
    }
    base.update(extra)
    return base


T1 = "2041-03-10T01:00:00Z"
T2 = "2041-03-11T02:00:00Z"
T3 = "2041-03-12T03:00:00Z"


def none_closure(period):
    return None


def one(vs, period="2041-03-14", closure=none_closure):
    return S.conditions(vs, [period], closure)[period]


class SeriesEngineTests(unittest.TestCase):
    def test_checks_distinguish_gaps_from_closures_fills_and_shorter_windows(self):
        v1 = vintage("v1", T1, [(f"2041-03-{d}", value) for d, value in (
            ("01", "1"), ("04", "2.00"), ("05", None), ("06", "4"), ("07", "6"), ("08", "7"))])
        v2 = vintage("v2", T2, [(f"2041-03-{d}", value) for d, value in (
            ("04", "2"), ("05", "0"), ("06", "4.0000000000000001"), ("08", None), ("12", None))],
            window=("2041-03-04", "2041-03-12"))
        old_terms = vintage("other", T3, [["2041-03-04", "999"]], terms_changed=True)
        report = S.quality([v2, old_terms, v1], "daily", {"2041-03-11"})
        self.assertEqual(report, {"missing": 3, "latest_missing": "2041-03-12", "last_value": "2041-03-06",
                                  "revised": 1, "latest_revised": "2041-03-06"})

    def test_checks_skip_unrequested_intervals_and_ambiguous_receipts(self):
        first = vintage("v1", T1, [["2041-03", "1"]], window=("2041-03", "2041-03"))
        last = vintage("v2", T2, [["2041-05", "3"]], window=("2041-05", "2041-05"))
        self.assertEqual(S.quality([first, last], "monthly", set())["missing"], 0)
        conflict = vintage("v3", T2, [["2041-05", "4"]], window=("2041-05", "2041-05"))
        self.assertIsNone(S.quality([first, last, conflict], "monthly", set()))

    def test_conditions_are_in_the_design_order(self):
        self.assertEqual(S.CONDITIONS, (
            "unverifiable", "never_requested", "refused", "outside_window", "missing_in_comparable",
            "not_listed", "provider_null", "null_to_value", "value_to_null", "revised", "held"))

    def test_never_requested(self):
        r = S.conditions([], ["2041-03-01"], lambda p: None)
        self.assertEqual(r["2041-03-01"]["condition"], "never_requested")

    def test_refused_quotes_the_newest_refusal(self):
        older = vintage("v1", T1, [], state="refused", problem="old sentence", record_changed=False)
        newer = vintage("v2", T2, [], state="refused", problem="new sentence", record_changed=True)
        r = one([older, newer])
        self.assertEqual(r["condition"], "refused")
        self.assertEqual(r["detail"], {"vintage_id": "v2", "problem": "new sentence", "record_changed": True})

    def test_shorter_window_is_never_missing(self):
        v1 = vintage("v1", T1, [["2041-03-04", "1.0"]], window=("2041-03-01", "2041-03-20"))
        v2 = vintage("v2", T2, [], window=("2041-03-10", "2041-03-31"))
        r = S.conditions([v1, v2], ["2041-03-04", "2041-03-14", "2041-04-02"], none_closure)
        self.assertEqual(r["2041-03-04"]["condition"], "held")
        self.assertEqual(r["2041-04-02"]["condition"], "outside_window")
        self.assertEqual(r["2041-04-02"]["detail"]["nearest_window"], ["2041-03-10", "2041-03-31"])
        self.assertNotIn("missing_in_comparable", [x["condition"] for x in r.values()])

    def test_missing_in_comparable_names_both(self):
        v1 = vintage("v1", T1, [["2041-03-14", "1.0"]])
        v2 = vintage("v2", T2, [])
        r = one([v1, v2])
        self.assertEqual(r["condition"], "missing_in_comparable")
        self.assertEqual(r["detail"], {"missing_from": ["v2"], "listed_in": ["v1"]})

    def test_not_listed_with_and_without_closure(self):
        v1 = vintage("v1", T1, [])
        v2 = vintage("v2", T2, [])
        names = {"2041-03-17": "SYNTHETIC holiday"}
        r = S.conditions([v1, v2], ["2041-03-17", "2041-03-18"], names.get)
        self.assertEqual(r["2041-03-17"], {"condition": "not_listed", "detail": {"closure": "SYNTHETIC holiday"}})
        self.assertEqual(r["2041-03-18"]["detail"], {"closure": None})

    def test_provider_null(self):
        v1 = vintage("v1", T1, [["2041-03-14", None]])
        v2 = vintage("v2", T2, [["2041-03-14", None]])
        r = one([v1, v2])
        self.assertEqual(r["condition"], "provider_null")
        self.assertEqual(r["detail"]["history"], [["v1", T1, None], ["v2", T2, None]])

    def test_written_form_is_not_a_revision(self):
        a = vintage("v1", T1, [["2041-03-14", "4.7"]])
        b = vintage("v2", T2, [["2041-03-14", "4.70"]])
        self.assertEqual(one([a, b])["condition"], "held")
        c = vintage("v2", T2, [["2041-03-14", "4.8"]])
        r = one([a, c])
        self.assertEqual(r["condition"], "revised")
        self.assertEqual(r["detail"]["history"], [["v1", T1, "4.7"], ["v2", T2, "4.8"]])

    def test_null_to_value(self):
        a = vintage("v1", T1, [["2041-03-14", None]])
        b = vintage("v2", T2, [["2041-03-14", "5.0"]])
        r = one([b, a])
        self.assertEqual(r["condition"], "null_to_value")
        d = r["detail"]
        self.assertEqual(d["history"], [["v1", T1, None], ["v2", T2, "5.0"]])
        self.assertEqual(d["transitions"], [{"from": "v1", "to": "v2", "kind": "null_to_value"}])
        self.assertFalse(d["numbers_differ"])

    def test_value_to_null(self):
        a = vintage("v1", T1, [["2041-03-14", "5.0"]])
        b = vintage("v2", T2, [["2041-03-14", None]])
        r = one([a, b])
        self.assertEqual(r["condition"], "value_to_null")
        self.assertEqual(r["detail"]["transitions"], [{"from": "v1", "to": "v2", "kind": "value_to_null"}])
        self.assertFalse(r["detail"]["numbers_differ"])

    def test_round_trip_keeps_every_listing(self):
        vs = [vintage("v1", T1, [["2041-03-14", "5"]]), vintage("v2", T2, [["2041-03-14", None]]),
              vintage("v3", T3, [["2041-03-14", "6"]])]
        r = one(vs)
        self.assertEqual(r["condition"], "null_to_value")
        self.assertEqual(r["detail"]["transitions"], [
            {"from": "v1", "to": "v2", "kind": "value_to_null"},
            {"from": "v2", "to": "v3", "kind": "null_to_value"}])
        self.assertTrue(r["detail"]["numbers_differ"])
        self.assertEqual(r["detail"]["history"], [["v1", T1, "5"], ["v2", T2, None], ["v3", T3, "6"]])
        vs = [vintage("v1", T1, [["2041-03-14", None]]), vintage("v2", T2, [["2041-03-14", "5"]]),
              vintage("v3", T3, [["2041-03-14", None]])]
        r = one(vs)
        self.assertEqual(r["condition"], "value_to_null")
        self.assertEqual(r["detail"]["transitions"], [
            {"from": "v1", "to": "v2", "kind": "null_to_value"},
            {"from": "v2", "to": "v3", "kind": "value_to_null"}])
        self.assertFalse(r["detail"]["numbers_differ"])
        self.assertEqual(r["detail"]["history"], [["v1", T1, None], ["v2", T2, "5"], ["v3", T3, None]])

    def test_repeated_period_in_one_vintage_raises(self):
        v = vintage("v7", T1, [["2041-03-14", "1"], ["2041-03-14", "2"]])
        with self.assertRaises(ValueError) as cm:
            one([v])
        self.assertIn("v7", str(cm.exception))
        self.assertIn("2041-03-14", str(cm.exception))
        with self.assertRaises(ValueError):
            S.first_held([v])

    def test_twenty_thousand_periods_finish_quickly(self):
        periods = S.expected_periods("daily", "2041-01-01", "2140-12-31")[:20000]
        self.assertEqual(len(periods), 20000)
        vs = [vintage(f"v{i}", f"2041-03-1{i}T01:00:00Z", [[p, str(i)] for p in periods],
                      window=("2041-01-01", "2140-12-31")) for i in range(3)]
        start = time.perf_counter()
        result = S.conditions(vs, periods, none_closure)
        S.first_held(vs)
        self.assertLess(time.perf_counter() - start, 2.0)
        self.assertEqual(result[periods[0]]["condition"], "revised")

    def test_unparseable_value_raises_naming_vintage_and_period(self):
        v = vintage("v9", T1, [["2041-03-14", "n/a"]])
        with self.assertRaises(ValueError) as cm:
            one([v, vintage("v8", T2, [["2041-03-14", "1"]])])
        self.assertIn("v9", str(cm.exception))
        self.assertIn("2041-03-14", str(cm.exception))

    def test_revisions_split_transitions_from_changes(self):
        old = vintage("v1", T1, [["2041-03-03", "1.0"], ["2041-03-04", None], ["2041-03-05", "3.0"],
                                 ["2041-03-06", "4.0"], ["2041-03-07", "5.0"]])
        new = vintage("v2", T2, [["2041-03-03", "1.5"], ["2041-03-04", "2.0"], ["2041-03-05", None],
                                 ["2041-03-06", "4.00"], ["2041-03-10", "9"]])
        r = S.revisions(old, new)
        self.assertEqual(r["changed"], [["2041-03-03", "1.0", "1.5"]])
        self.assertEqual(r["null_to_value"], [["2041-03-04", "2.0"]])
        self.assertEqual(r["value_to_null"], [["2041-03-05", "3.0"]])
        self.assertEqual(r["only_older"], ["2041-03-07"])
        self.assertEqual(r["only_newer"], ["2041-03-10"])
        self.assertEqual(r["common"], 4)
        self.assertEqual((r["older"], r["newer"]), ("v1", "v2"))

    def test_unverifiable_only(self):
        v = vintage("v1", T1, [["2041-03-14", "1.0"]], state="unverifiable", problem="bytes changed")
        r = one([v])
        self.assertEqual(r["condition"], "unverifiable")
        self.assertEqual(r["detail"], {"vintage_ids": ["v1"], "problem": "bytes changed"})

    def test_first_held_earliest_verified_listing(self):
        p = "2041-03-14"
        vs = [vintage("a", "2041-03-10T01:00:00Z", [[p, "1"]], state="unverifiable"),
              vintage("b", "2041-03-10T02:00:00Z", []),
              vintage("c", "2041-03-10T03:00:00Z", [[p, None]])]
        self.assertEqual(S.first_held(vs), {p: "2041-03-10T03:00:00Z"})

    def test_held_by_gives_the_earlier_answer(self):
        vs = [vintage("v1", T1, [["2041-03-14", "1"]]), vintage("v2", T2, [["2041-03-14", "2"]]),
              vintage("v3", T3, [["2041-03-15", "3"]])]
        t = datetime(2041, 3, 11, 12, 0, tzinfo=timezone.utc)
        self.assertEqual([v["vintage_id"] for v in S.held_by(vs, t)], ["v1", "v2"])
        self.assertEqual(S.coverage(S.held_by(vs, t)), S.coverage(vs[:2]))
        self.assertEqual(S.coverage(S.held_by(vs, t))["vintages"], 2)

    def test_coverage_counts_stored_only(self):
        vs = [vintage("v1", T1, [["2041-03-14", "1"], ["2041-03-15", None]]),
              vintage("v2", T2, [["2041-03-16", "2"]], state="unverifiable")]
        c = S.coverage(vs)
        self.assertEqual(c, {"first": "2041-03-14", "last": "2041-03-15", "count": 2, "nulls": 1,
                             "newest_retrieved_at": T1, "vintages": 1})

    def test_expected_periods(self):
        self.assertEqual(len(S.expected_periods("daily", "2041-03-01", "2041-03-08")), 6)
        self.assertEqual(S.expected_periods("weekly", "2041-03-01", "2041-03-22"),
                         ["2041-03-01", "2041-03-08", "2041-03-15", "2041-03-22"])
        self.assertEqual(S.expected_periods("monthly", "2041-01", "2041-03"), ["2041-01", "2041-02", "2041-03"])

    def test_revisions_and_default_pair(self):
        old = vintage("v1", T1, [["2041-02-03", "1"]], window=("2041-02-01", "2041-02-10"))
        mid = vintage("v2", T2, [["2041-03-03", "1"], ["2041-03-04", "2"]], window=("2041-03-01", "2041-03-20"))
        new = vintage("v3", T3, [["2041-03-03", "2"], ["2041-03-04", "2"]], window=("2041-03-02", "2041-03-31"))
        self.assertEqual(S.default_pair([old, mid, new]), ("v3", "v2"))
        self.assertEqual(S.default_pair([old, new]), None)
        oldest = vintage("v0", "2041-03-09T01:00:00Z", [["2041-03-05", "1"]], window=("2041-03-01", "2041-03-10"))
        self.assertEqual(S.default_pair([oldest, old, new]), ("v3", "v0"))
        self.assertEqual(S.default_pair([new]), None)
        r = S.revisions(mid, new)
        self.assertEqual(r["common"], 2)
        self.assertEqual(len(r["changed"]), 1)
        tl = S.timeline([new, old, mid])
        self.assertEqual([t["vintage_id"] for t in tl], ["v1", "v2", "v3"])
        self.assertEqual(tl[0]["window"], ["2041-02-01", "2041-02-10"])
        self.assertEqual(set(tl[0]), {"vintage_id", "window", "retrieved_at", "published",
                                      "published_basis", "state", "source"})


if __name__ == "__main__":
    unittest.main()
