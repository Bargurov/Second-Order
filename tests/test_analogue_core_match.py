"""Behavioural tests of eligibility, pools, complete blocks, episodes, the verdict policy and coverage.

The core knows no frequency: its tests build small state tables by hand on the real calendars and on a tick calendar.
"""
from datetime import date, datetime, timezone
from fractions import Fraction
import subprocess
import sys
import unittest
from unittest import mock

from analogue_core_world import TICK_START, TickCalendar
from second_order import analogue_core_method as am
from second_order.analogue_calendars import MonthlyCalendar

HEX = "a" * 64
MONTHLY = MonthlyCalendar(seasonal=False)
SEASONAL = MonthlyCalendar(seasonal=True)


def method(window=None, eligibility="available", horizons=(3, 6, 12), window_last=12, separation=12, run_gap=2,
           pool_minimum=10, set_minimum=5, set_pool_minimum=10, scope="target"):
    """A checked SYNTHETIC draft method with two matched features and the given matching rules."""
    return am.check({
        "schema": "analogue-method-1.0", "method_id": "synthetic-match", "method_version": "1.0", "status": "draft",
        "frozen_on": None, "tier": "descriptive", "engine": "analogue-core-1", "domain": "test", "title": "SYNTHETIC",
        "synthetic": True, "state_definition": {"id": "s", "version": "1.0", "sha256": HEX}, "breaks_file": None,
        "features": [{"id": "A", "words": "first", "unit": "pp", "band_step": "0.05"},
                     {"id": "B", "words": "second", "unit": "pp", "band_step": "0.05"}],
        "primary": "A",
        "match": {"season_window": window, "eligibility": eligibility, "run_gap": run_gap, "separation": separation,
                  "pool_minimum": pool_minimum, "set_minimum": set_minimum, "set_pool_minimum": set_pool_minimum,
                  "coverage_scope": scope, "sensitivity": [], "pool_from": None, "regimes": [],
                  "cross_check": {"distance_cap": "1.00", "distance_k": 3, "path_feature": "A", "path_periods": 3,
                                  "path_cap": "1.00"}},
        "followed": {"horizons": list(horizons), "features": ["A"], "series": [], "path_before": 1, "path_after": 1,
                     "outcome_window": {"first": 1, "last": window_last}, "summarised_horizons": [horizons[-1]],
                     "season_benchmark": window is not None},
        "bands": None, "calibration": None, "not_compared": [], "words": {}})


def policy(**rules):
    return method(**{"pool_minimum": 10, "set_pool_minimum": 15, "set_minimum": 5, **rules})


def known(day: date, late: date | None = None) -> dict:
    return {"precision": "day", "at": late or day}


def full(day: date, a=0, b=0, late: date | None = None) -> dict:
    return {"values": {"A": Fraction(a), "B": Fraction(b)}, "problem": None, "cause": None, "inputs": frozenset(),
            "available": known(day, late)}


def gap(day: date) -> dict:
    return {"values": {}, "problem": "a gap", "cause": "gap", "inputs": frozenset(), "available": known(day)}


def monthly(first: date, last: date, calendar=MONTHLY) -> dict:
    states, day = {}, first
    while day <= last:
        states[day] = full(day)
        day = calendar.shift(day, 1)
    return states


def item(period: date, **fields) -> dict:
    return {"period": period, "values": {}, "offset": 0, "season_year": None, **fields}


def months(*runs) -> list:
    return [item(MONTHLY.shift(start, k)) for start, length in runs for k in range(length)]


class VerdictPolicy(unittest.TestCase):
    """Section 18.3 and the owner's copper policy (2026-12-13), supplied by the domain, never hard-coded."""

    EXPECTED = {9: {0: "history_too_short", 1: "history_too_short", 4: "history_too_short", 5: "history_too_short"},
                10: {0: "no_match", 1: "isolated_parallels", 4: "isolated_parallels", 5: "isolated_parallels"},
                14: {0: "no_match", 1: "isolated_parallels", 4: "isolated_parallels", 5: "isolated_parallels"},
                15: {0: "no_match", 1: "isolated_parallels", 4: "isolated_parallels", 5: "analogue_set"}}

    def test_the_target_pool_matrix(self):
        from second_order import analogue_core_match as mt
        for pool, row in self.EXPECTED.items():
            for count, verdict in row.items():
                self.assertEqual(mt.verdict_of(count, pool, policy()), verdict, (pool, count))

    def test_the_limiting_month_caps_the_whole_method(self):
        from second_order import analogue_core_match as mt
        for limiting, row in self.EXPECTED.items():
            for count, verdict in row.items():
                expected = "coverage_too_short" if limiting < 10 else verdict
                self.assertEqual(mt.verdict_of(count, 15, policy(), limiting=limiting), expected, (limiting, count))

    def test_fifteen_years_now_but_fourteen_in_another_month_gives_parallels_only(self):
        from second_order import analogue_core_match as mt
        self.assertEqual(mt.verdict_of(5, 15, policy(), limiting=14), "isolated_parallels")
        self.assertEqual(mt.verdict_of(5, 15, policy(), limiting=15), "analogue_set")

    def test_the_policy_is_the_domains_not_the_engines(self):
        from second_order import analogue_core_match as mt
        self.assertEqual(mt.verdict_of(5, 10, policy(set_pool_minimum=10)), "analogue_set")  # WDISTUS1-style
        self.assertEqual(mt.verdict_of(5, 10, policy(set_pool_minimum=15)), "isolated_parallels")  # copper-style
        self.assertEqual(mt.verdict_of(2, 10, policy(set_minimum=2, set_pool_minimum=10)), "analogue_set")
        self.assertEqual(mt.verdict_of(2, 10, policy(set_minimum=3, set_pool_minimum=10)), "isolated_parallels")
        self.assertEqual(mt.verdict_of(0, 12, policy(pool_minimum=12, set_pool_minimum=12)), "no_match")
        self.assertEqual(mt.verdict_of(0, 12, policy(pool_minimum=13, set_pool_minimum=13)), "history_too_short")


class PoolBoundaries(unittest.TestCase):
    """Cases agreed with the Israel historical data track (separation 12): P is the pool (greedy, at least 12 apart),
    B the complete 12-period blocks reported beside it, never the pool."""

    RULE = method()

    def check(self, eligible, pool, blocks):
        from second_order import analogue_core_match as mt
        self.assertEqual((len(mt.pool_of(eligible, self.RULE, MONTHLY)), mt.blocks_of(eligible, self.RULE, MONTHLY)),
                         (pool, blocks))

    def test_a_run_then_a_one_period_gap_then_one_period(self):
        # A per-run shortcut (summing ceil(n / 12) over runs) would give 3.
        self.check(months((date(2000, 1, 1), 13), (date(2001, 3, 1), 1)), 2, 1)

    def test_unbroken_runs(self):
        for length, pool, blocks in ((12, 1, 1), (13, 2, 1), (24, 2, 2), (25, 3, 2)):
            self.check(months((date(2000, 4, 1), length)), pool, blocks)

    def test_two_periods_exactly_and_just_under_twelve_apart(self):
        self.check([item(date(2000, 1, 1)), item(date(2001, 1, 1))], 2, 0)
        self.check([item(date(2000, 1, 1)), item(date(2000, 12, 1))], 1, 0)

    def test_two_runs_of_six_around_eight_missing_periods(self):
        self.check(months((date(2000, 1, 1), 6), (date(2001, 3, 1), 6)), 2, 0)

    def test_a_break_splits_the_runs_counted_separately(self):
        self.check(months((date(2000, 1, 1), 13), (date(2001, 6, 1), 13)), 3, 2)

    def test_the_israel_tracks_recomputed_pools(self):
        for first, n, pool, blocks in ((date(2000, 4, 1), 307, 26, 25), (date(2004, 4, 1), 259, 22, 21),
                                       (date(2008, 1, 1), 214, 18, 17), (date(2011, 1, 1), 178, 15, 14),
                                       (date(2012, 1, 1), 166, 14, 13)):
            self.check(months((first, n)), pool, blocks)

    def test_blocks_are_never_the_pool(self):
        """On one non-seasonal table the pool (2) and the complete blocks (1) differ, and the pool is the greedy dates."""
        from second_order import analogue_core_match as mt
        states = monthly(date(2000, 1, 1), date(2001, 1, 1))  # a run of 13
        states.update({date(2001, 3, 1): full(date(2001, 3, 1))})  # a one-period gap, then one
        target = date(2002, 3, 1)
        states.update({d: full(d) for d in (target,)})
        method_ = method(horizons=(1,), window_last=12)
        eligible, _ = mt.scan(states, MONTHLY, target, method_)
        periods = [e["period"] for e in eligible]
        self.assertEqual(len(periods), 14)
        pool = mt.pool_of(eligible, method_, MONTHLY)
        self.assertEqual(pool, [date(2000, 1, 1), date(2001, 1, 1)])
        self.assertEqual(mt.blocks_of(eligible, method_, MONTHLY), 1)
        self.assertIsInstance(pool, list)
        self.assertNotEqual(len(pool), mt.blocks_of(eligible, method_, MONTHLY))

    def test_a_seasonal_pool_is_distinct_season_years_not_dates_twelve_apart(self):
        from second_order import analogue_core_match as mt
        near = [item(date(2000, 1, 1), season_year=2000), item(date(2000, 12, 1), season_year=2001)]  # 11 apart
        self.assertEqual(mt.pool_of(near, method(window=1, scope="target"), SEASONAL), [2000, 2001])
        self.assertEqual(len(mt.pool_of(near, method(), MONTHLY)), 1)
        twice = near + [item(date(2000, 11, 1), season_year=2001)]
        self.assertEqual(mt.pool_of(twice, method(window=1), SEASONAL), [2000, 2001])


class Matching(unittest.TestCase):
    def test_overlapping_representatives_are_set_aside(self):
        from second_order import analogue_core_match as mt
        tick = TickCalendar()
        items = [{"period": tick.shift(TICK_START, k), "key": Fraction(key), "offset": 0, "season_year": None}
                 for k, key in ((0, "0.5"), (1, "0.4"), (12, "0.2"))]
        kept, aside = mt.episodes_from(items, method(), tick)
        self.assertEqual([i["period"] for i in kept], [items[2]["period"]])
        self.assertEqual([i["period"] for i in aside], [items[1]["period"]])
        self.assertEqual(aside[0]["overlaps"], items[2]["period"])
        self.assertEqual(kept[0]["run"], {"first": items[2]["period"], "last": items[2]["period"], "periods": 1})

    def test_ties_are_broken_by_feature_order_offset_then_date(self):
        from second_order import analogue_core_match as mt
        values, target, bands = {"A": Fraction(1), "B": Fraction(1)}, {"A": Fraction(0), "B": Fraction(0)}, \
            {"A": Fraction(1), "B": Fraction(1)}
        self.assertEqual(mt.band_ratio(values, target, bands, ["A", "B"]), (Fraction(1), "A"))
        self.assertEqual(mt.band_ratio(values, target, bands, ["B", "A"]), (Fraction(1), "B"))
        self.assertEqual(mt.band_ratio({"A": Fraction(3, 2), "B": Fraction(1)}, target, bands, ["A", "B"]),
                         (Fraction(3, 2), "A"))
        first, second, third = (date(2001, m, 1) for m in (1, 2, 3))
        key = Fraction(1, 2)
        tied = [{"period": second, "key": key, "offset": -1, "season_year": 1},
                {"period": first, "key": key, "offset": 1, "season_year": 1}]
        kept, _ = mt.episodes_from(tied, method(), MONTHLY)
        self.assertEqual([i["period"] for i in kept], [first])  # equal key and |offset|: the earlier period
        nearer = tied + [{"period": third, "key": key, "offset": 0, "season_year": 1}]
        kept, _ = mt.episodes_from(nearer, method(), MONTHLY)
        self.assertEqual([i["period"] for i in kept], [third])  # equal key: the smaller absolute offset
        # across two runs of equal key that overlap, the smaller offset is kept, then the earlier period
        runs = [{"period": date(2001, 1, 1), "key": key, "offset": 2, "season_year": 1},
                {"period": date(2001, 6, 1), "key": key, "offset": -1, "season_year": 2}]
        kept, aside = mt.episodes_from(runs, method(), MONTHLY)
        self.assertEqual([i["period"] for i in kept], [date(2001, 6, 1)])
        self.assertEqual(aside[0]["period"], date(2001, 1, 1))
        # equal binding ratios: band_rule reports the earlier feature as binding and records the key exactly
        eligible = [{"period": date(2001, 1, 1), "values": values, "offset": 0, "season_year": None}]
        found, _, count = mt.band_rule(eligible, target, bands, method(), MONTHLY)
        self.assertEqual((count, found[0]["binding"], found[0]["key"]), (1, "A", Fraction(1)))

    def test_a_candidate_on_the_band_edge_qualifies_and_beyond_it_does_not(self):
        from second_order import analogue_core_match as mt
        target, bands = {"A": Fraction(0), "B": Fraction(0)}, {"A": Fraction(1, 4), "B": Fraction(1, 4)}
        edge = {"period": date(2001, 1, 1), "values": {"A": Fraction(1, 4), "B": Fraction(0)}, "offset": 0,
                "season_year": None}
        beyond = {"period": date(2002, 6, 1), "values": {"A": Fraction(0), "B": Fraction(1, 3)}, "offset": 0,
                  "season_year": None}
        found, aside, count = mt.band_rule([edge, beyond], target, bands, method(), MONTHLY)
        self.assertEqual(([i["period"] for i in found], aside, count), ([edge["period"]], [], 1))


class Eligibility(unittest.TestCase):
    TARGET = date(2010, 12, 1)

    def eligible(self, states, method_, calendar=MONTHLY, season_of=None):
        from second_order import analogue_core_match as mt
        return mt.scan(states, calendar, self.TARGET, method_, season_of)

    def test_available_eligibility_waits_for_the_longest_window(self):
        states = monthly(date(2008, 1, 1), self.TARGET)
        eligible, computed = self.eligible(states, method(horizons=(3, 6)))
        self.assertEqual(eligible[-1]["period"], date(2010, 6, 1))  # June + 6 = the target
        self.assertEqual(len(computed), 36)
        eligible, _ = self.eligible(states, method())
        self.assertEqual(eligible[-1]["period"], date(2009, 12, 1))  # + 12 = the target, and no later
        self.assertEqual(eligible[0]["period"], date(2008, 1, 1))
        periods, _ = self.eligible(states, method(eligibility="periods", horizons=(3, 6), window_last=6))
        self.assertEqual(periods[-1]["period"], date(2009, 12, 1))  # the legacy rule waits for the separation

    def test_a_candidate_known_only_after_the_target_never_enters(self):
        states = monthly(date(2008, 1, 1), self.TARGET)
        states[date(2010, 11, 1)] = full(date(2010, 11, 1), late=date(2012, 1, 1))
        eligible, _ = self.eligible(states, method())
        periods = [e["period"] for e in eligible]
        self.assertNotIn(date(2009, 11, 1), periods)  # its +12 month was printed after the target
        self.assertIn(date(2009, 10, 1), periods)
        self.assertIn(date(2009, 12, 1), periods)

    def test_a_candidate_printed_after_the_target_is_never_eligible(self):
        late = date(2012, 1, 1)
        states = monthly(date(2008, 1, 1), self.TARGET)
        states[date(2009, 1, 1)] = full(date(2009, 1, 1), late=late)
        del states[date(2010, 1, 1)]  # (a) its end period is absent
        eligible, _ = self.eligible(states, method())
        self.assertNotIn(date(2009, 1, 1), [e["period"] for e in eligible])
        self.assertIn(date(2009, 2, 1), [e["period"] for e in eligible])
        states = monthly(date(2008, 1, 1), self.TARGET)
        states[date(2009, 1, 1)] = full(date(2009, 1, 1), late=late)  # (b) its end was printed before it (a revision)
        eligible, _ = self.eligible(states, method())
        self.assertNotIn(date(2009, 1, 1), [e["period"] for e in eligible])
        legacy, _ = self.eligible(states, method(eligibility="periods"))  # the legacy rule is unchanged
        self.assertIn(date(2009, 1, 1), [e["period"] for e in legacy])

    def test_a_state_printed_after_the_target_is_not_computed(self):
        """The computed states feed the spread of the distance cross-check: under `available` eligibility only states
        known by the target's own availability count; the legacy `periods` rule is unchanged."""
        states = monthly(date(2008, 1, 1), self.TARGET)
        states[date(2009, 5, 1)] = full(date(2009, 5, 1), a=99999, late=date(2012, 1, 1))
        _, computed = self.eligible(states, method())
        self.assertNotIn(date(2009, 5, 1), [state["period"] for state in computed])
        self.assertEqual(len(computed), 35)
        _, legacy = self.eligible(states, method(eligibility="periods"))
        self.assertIn(date(2009, 5, 1), [state["period"] for state in legacy])
        self.assertEqual(len(legacy), 36)

    def test_a_missing_horizon_month_keeps_the_candidate_eligible(self):
        states = monthly(date(2008, 1, 1), self.TARGET)
        del states[date(2008, 7, 1)]  # the +6 period of January 2008
        states[date(2008, 8, 1)] = gap(date(2008, 8, 1))
        eligible, _ = self.eligible(states, method())
        periods = [e["period"] for e in eligible]
        self.assertIn(date(2008, 1, 1), periods)
        self.assertNotIn(date(2008, 7, 1), periods)  # it has no state of its own
        self.assertNotIn(date(2008, 8, 1), periods)

    def test_a_candidate_whose_end_month_is_absent_is_kept(self):
        states = monthly(date(2008, 1, 1), self.TARGET)
        del states[date(2009, 3, 1)]  # the longest window's end for March 2008: outcomes are never required
        eligible, _ = self.eligible(states, method())
        self.assertIn(date(2008, 3, 1), [e["period"] for e in eligible])

    def test_a_season_window_gives_offsets_and_season_years(self):
        states = monthly(date(2005, 1, 1), self.TARGET, SEASONAL)
        eligible, _ = self.eligible(states, method(window=1), SEASONAL)
        self.assertEqual([(e["period"], e["offset"], e["season_year"]) for e in eligible],
                         [(date(2005, 1, 1), 1, 2004), (date(2005, 11, 1), -1, 2005), (date(2005, 12, 1), 0, 2005), (date(2006, 1, 1), 1, 2005),
                          (date(2006, 11, 1), -1, 2006), (date(2006, 12, 1), 0, 2006), (date(2007, 1, 1), 1, 2006),
                          (date(2007, 11, 1), -1, 2007), (date(2007, 12, 1), 0, 2007), (date(2008, 1, 1), 1, 2007),
                          (date(2008, 11, 1), -1, 2008), (date(2008, 12, 1), 0, 2008), (date(2009, 1, 1), 1, 2008),
                          (date(2009, 11, 1), -1, 2009), (date(2009, 12, 1), 0, 2009)])
        plain, _ = self.eligible(states, method(), MONTHLY)
        self.assertTrue(all(e["offset"] == 0 and e["season_year"] is None for e in plain))

    def test_a_season_of_other_than_the_target_re_centres_the_window(self):
        states = monthly(date(2005, 1, 1), self.TARGET, SEASONAL)
        eligible, _ = self.eligible(states, method(window=0), SEASONAL, season_of=date(2010, 6, 1))
        self.assertEqual({e["period"].month for e in eligible}, {6})

    def test_nothing_before_pool_from_enters(self):
        states = monthly(date(2005, 1, 1), self.TARGET)
        raw_method = method()
        raw_method["match"]["pool_from"] = date(2008, 1, 1)
        eligible, computed = self.eligible(states, raw_method)
        self.assertEqual(eligible[0]["period"], date(2008, 1, 1))
        self.assertEqual(computed[0]["period"], date(2008, 1, 1))


class CoverageAgreedWithMetals(unittest.TestCase):
    TARGET = date(2010, 12, 1)

    def table(self):
        return monthly(date(1990, 7, 1), self.TARGET, SEASONAL)

    def setUp(self):
        from second_order import analogue_core_match as mt
        self.mt = mt
        self.method = method(window=0, scope="every_season")

    def test_each_months_pool_is_the_pool_of_its_latest_target(self):
        states = self.table()
        covered = self.mt.coverage(states, SEASONAL, self.TARGET, self.method)
        self.assertEqual(covered["scope"], "every_season")
        self.assertEqual(len(covered["pools"]), 12)
        for k in range(12):
            latest = SEASONAL.shift(self.TARGET, -k)
            eligible, _ = self.mt.scan(states, SEASONAL, latest, self.method)
            self.assertEqual(covered["pools"][SEASONAL.label(latest)],
                             len(self.mt.pool_of(eligible, self.method, SEASONAL)), latest)
        self.assertEqual(covered["pools"][SEASONAL.label(self.TARGET)], 20)
        self.assertEqual(covered["pools"][SEASONAL.label(date(2010, 7, 1))], 20)
        self.assertEqual(covered["pools"][SEASONAL.label(date(2010, 6, 1))], 19)
        self.assertEqual(covered["pools"][SEASONAL.label(date(2010, 1, 1))], 19)
        self.assertEqual(covered["limiting"], {"season": date(2010, 1, 1), "label": SEASONAL.label(date(2010, 1, 1)),
                                               "pool": 19})  # the smallest pool, the earliest latest target
        self.assertEqual(list(covered["pools"]), [SEASONAL.label(SEASONAL.shift(date(2010, 1, 1), j))
                                                  for j in range(12)])  # in period order

    def test_a_month_whose_latest_target_has_no_state_counts_zero(self):
        for broken in (None, "problem"):
            states = self.table()
            if broken is None:
                del states[date(2010, 9, 1)]
            else:
                states[date(2010, 9, 1)] = gap(date(2010, 9, 1))
            covered = self.mt.coverage(states, SEASONAL, self.TARGET, self.method)
            self.assertEqual(covered["pools"][SEASONAL.label(date(2010, 9, 1))], 0)
            self.assertEqual(covered["limiting"], {"season": date(2010, 9, 1),
                                                   "label": SEASONAL.label(date(2010, 9, 1)), "pool": 0})
            self.assertEqual(self.mt.verdict_of(5, 20, self.method, limiting=0), "coverage_too_short")

    def test_a_month_not_yet_available_at_the_target_counts_zero(self):
        states = self.table()
        states[date(2010, 11, 1)] = full(date(2010, 11, 1), late=date(2011, 3, 1))  # printed after December's print
        covered = self.mt.coverage(states, SEASONAL, self.TARGET, self.method)
        label = SEASONAL.label(date(2010, 11, 1))
        self.assertEqual(covered["pools"][label], 0)
        self.assertEqual(covered["limiting"]["season"], date(2010, 11, 1))
        # November 2009 is the +12 month of nothing the target knew: no December-onward pool reads it either
        december, _ = self.mt.scan(states, SEASONAL, self.TARGET, method(window=1), None)
        self.assertNotIn(date(2009, 11, 1), [e["period"] for e in december])
        # (c) a candidate printed after the target enters no month's pool
        states = self.table()
        states[date(2005, 3, 1)] = full(date(2005, 3, 1), late=date(2012, 1, 1))
        covered = self.mt.coverage(states, SEASONAL, self.TARGET, self.method)
        self.assertEqual(covered["pools"][SEASONAL.label(date(2010, 7, 1))], 20)
        self.assertEqual(covered["pools"][SEASONAL.label(date(2010, 3, 1))], 17)  # 2005 itself and 2004 (its end) are gone
        self.assertEqual(self.mt.coverage(self.table(), SEASONAL, self.TARGET, self.method)["pools"][
            SEASONAL.label(date(2010, 3, 1))], 19)
        # an earlier month stays judged by its own target
        self.assertEqual(covered["pools"][SEASONAL.label(date(2010, 10, 1))], 20)

    def test_coverage_is_none_when_only_the_target_counts(self):
        self.assertIsNone(self.mt.coverage(self.table(), SEASONAL, self.TARGET, method(window=0, scope="target")))

    def test_coverage_reads_no_outcomes(self):
        import inspect
        for name in ("scan", "pool_of", "blocks_of", "episodes_from", "band_rule", "verdict_of", "coverage"):
            self.assertNotIn("outcome", " ".join(inspect.signature(getattr(self.mt, name)).parameters), name)


class NoFrequency(unittest.TestCase):
    def test_the_core_runs_on_a_calendar_with_no_frequency(self):
        tick = TickCalendar()
        states = {}
        for i in range(400):
            day = tick.shift(TICK_START, i)
            states[day] = full(day, a=i % 7, b=i % 5)
        target = tick.shift(TICK_START, 399)
        method_ = method(separation=12)
        for name in [n for n in sys.modules if n == "second_order.analogue_core_match"]:
            del sys.modules[name]
        with mock.patch.dict(sys.modules, {"second_order.analogue_calendars": None}):
            from second_order import analogue_core_match as mt
            eligible, computed = mt.scan(states, tick, target, method_)
            pool = mt.pool_of(eligible, method_, tick)
            bands = {"A": Fraction(1), "B": Fraction(1)}
            episodes, aside, count = mt.band_rule(eligible, states[target]["values"], bands, method_, tick)
            verdict = mt.verdict_of(len(episodes), len(pool), method_)
            self.assertIsNone(mt.coverage(states, tick, target, method_))
        self.assertEqual((len(computed), len(eligible), len(pool)), (400, 388, 33))
        self.assertEqual(pool[:2], [TICK_START, tick.shift(TICK_START, 12)])
        self.assertTrue(episodes)
        self.assertEqual(count, sum(1 for e in eligible if abs(e["values"]["A"]) <= 1
                                    and abs(e["values"]["B"] - 4) <= 1))
        self.assertEqual(verdict, mt.verdict_of(len(episodes), 33, method_))
        self.assertIn(verdict, ("isolated_parallels", "analogue_set"))

    def test_the_match_module_imports_no_calendar_fuels_or_outcome_module(self):
        code = ("import sys, second_order.analogue_core_match; bad = [n for n in sys.modules if n.startswith("
                "('second_order.analogue_calendars', 'second_order.fuels', 'second_order.analogues_', "
                "'httpx', 'xlrd'))]; print(bad); sys.exit(1 if bad else 0)")
        done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stdout.strip()), (0, "[]"), done.stderr)


if __name__ == "__main__":
    unittest.main()
