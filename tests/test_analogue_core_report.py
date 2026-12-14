"""Behavioural tests of the analogue core's report: its safeguards, its provenance and each episode's same-month
reference (ruling R7).

The core never computes a feature or an outcome, so these tests build small state and outcome tables by hand (ruling
R8): on the tick calendar, and on a monthly calendar with seasons where a season is needed. Every table is SYNTHETIC.
"""
import copy
from datetime import date, datetime, time, timedelta, timezone
from fractions import Fraction
import json
import subprocess
import sys
import unittest

from analogue_core_world import TICK_START, TickCalendar
from second_order import analogue_core_method as am
from second_order.analogue_calendars import MonthlyCalendar
from second_order.analogue_core_contract import CoreRefused
from second_order.analogue_core_report import ENGINE, ReportRefused, analyse
from second_order.analogue_core_words import check_words, shared_inputs_line

UTC = timezone.utc
HEX = "a" * 64
TICKS = TickCalendar()
SEASONAL = MonthlyCalendar(seasonal=True)
PLAIN = MonthlyCalendar(seasonal=False)


def method(status="frozen", window=None, horizons=(3, 6, 12), summarised=(12,), benchmark=False, separation=12,
           first=1, pool_minimum=4, set_minimum=3, set_pool_minimum=4, scope="target", pool_from=None, regimes=(),
           method_id="synthetic-report", second="B", series="s"):
    """A checked SYNTHETIC method: two matched features (A primary, and `second`) with bands of 1.00 when frozen; A
    and the series `series` are followed."""
    frozen = status == "frozen"
    return am.check({
        "schema": "analogue-method-1.0", "method_id": method_id, "method_version": "1.0", "status": status,
        "frozen_on": "2026-12-13" if frozen else None, "tier": "descriptive", "engine": "analogue-core-1",
        "domain": "test", "title": "SYNTHETIC report", "synthetic": True,
        "state_definition": {"id": "synthetic-states", "version": "1.0", "sha256": HEX}, "breaks_file": None,
        "features": [{"id": "A", "words": "the first feature", "unit": "pp", "band_step": "0.05"},
                     {"id": second, "words": "the second feature", "unit": "pp", "band_step": "0.05"}],
        "primary": "A",
        "match": {"season_window": window, "eligibility": "available", "run_gap": 1, "separation": separation,
                  "pool_minimum": pool_minimum, "set_minimum": set_minimum, "set_pool_minimum": set_pool_minimum,
                  "coverage_scope": scope, "sensitivity": ["0.75", "1.25"], "pool_from": pool_from,
                  "regimes": list(regimes),
                  "cross_check": {"distance_cap": "1.00", "distance_k": 3, "path_feature": "A", "path_periods": 3,
                                  "path_cap": "1.00"}},
        "followed": {"horizons": list(horizons), "features": ["A"], "series": [series], "path_before": 1,
                     "path_after": 1, "outcome_window": {"first": first, "last": horizons[-1]},
                     "summarised_horizons": list(summarised), "season_benchmark": benchmark},
        "bands": {"A": "1.00", second: "1.00"} if frozen else None,
        "calibration": {"rule": "half_population_sd", "method_id": method_id, "data_id": "synthetic",
                        "through": "2026-12-13", "states": 100,
                        "sd": {"A": "2.000000000000", second: "2.000000000000"}} if frozen else None,
        "not_compared": ["the policy rate"], "words": {}})


def full(day: date, a=5, b=0, inputs=(), at: date | None = None) -> dict:
    return {"values": {"A": Fraction(a), "B": Fraction(b)}, "problem": None, "cause": None,
            "inputs": frozenset(inputs), "available": {"precision": "day", "at": at or day}}


def broken(day: date, text: str, cause="gap", at: date | None = None) -> dict:
    return {"values": {}, "problem": text, "cause": cause, "inputs": frozenset(),
            "available": {"precision": "day", "at": at or day}}


def held(h: int, change, series=Fraction(1, 100), context=None) -> dict:
    entry = {"held": True, "levels": {"A": Fraction(change)}, "changes": {"A": Fraction(change)},
             "series_changes": {"s": Fraction(series)}, "inputs": frozenset(), "measures": {"first": 1, "last": h}}
    if context is not None:
        entry["context"] = context
    return entry


def not_held(reason="no figure is held") -> dict:
    return {"held": False, "reason": reason}


# ---------- the tick world: no season ----------

def tick(k: int) -> date:
    return TICKS.shift(TICK_START, k)


TARGET = tick(100)
MATCHES = (10, 30, 50, 70)
TICK_METHOD = method()  # horizons 3, 6, 12; summarised at 12; pool minimum 4, set minimum 3, set pool minimum 4


def tick_world(last=120, context=None, series=None):
    """Ticks 0 to `last`, each known at the end of its own day; the target is tick 100. A is 0 at the four matches
    and the target and 5 elsewhere; B alternates 0 and 0.5, inside its band. The outcome change of A at tick k and
    horizon h is k/10 + h; the series change is `series(k)`, else 1/100. Eligible: ticks 0 to 88; pool: ticks 0, 12,
    ..., 84 (8); episodes: 10, 30, 50, 70."""
    states = {tick(k): full(tick(k), a=0 if k in MATCHES or k == 100 else 5, b=Fraction(k % 2, 2))
              for k in range(last + 1)}
    outcomes = {tick(k): {str(h): held(h, Fraction(k, 10) + h, series=series(k) if series else Fraction(1, 100),
                                       context=context) for h in (3, 6, 12)}
                for k in range(last + 1)}
    return states, outcomes


def iso(*days) -> list:
    return [day.isoformat() for day in days]


# ---------- the monthly worlds: a calendar with seasons ----------

def month(year: int, m: int) -> date:
    return date(year, m, 1)


def printed(period: date) -> date:
    """A month is printed on the 15th of the next month."""
    return SEASONAL.shift(period, 1) + timedelta(days=14)


R7_TARGET = month(2010, 8)
R7_EPISODES = (month(2003, 4), month(2006, 4), month(2007, 10))
R7_METHOD = method(benchmark=True, pool_minimum=3, set_minimum=2, set_pool_minimum=3)  # no season window


def season_world(late: dict | None = None, series=None):
    """January 2000 to December 2011; the target is August 2010. A is 0 at the episodes (Apr 2003, Apr 2006, Oct 2007)
    and the target, 5 elsewhere; B is 0 in even years and 0.5 in odd ones. The outcome change of A at month c and
    horizon h is (year - 2000) + h; the series change is `series(c)`, else month / 100. `late` prints some months
    later."""
    states, outcomes, day = {}, {}, month(2000, 1)
    while day <= month(2011, 12):
        a = 0 if day in R7_EPISODES or day == R7_TARGET else 5
        states[day] = full(day, a=a, b=Fraction(day.year % 2, 2), at=(late or {}).get(day, printed(day)))
        change = series(day) if series else Fraction(day.month, 100)
        outcomes[day] = {str(h): held(h, day.year - 2000 + h, series=change) for h in (3, 6, 12)}
        day = SEASONAL.shift(day, 1)
    return states, outcomes


COVERAGE_TARGET = month(2010, 6)


def coverage_world(gaps=range(2000, 2006)):
    """January 2000 to June 2010 (the target). A is 0 throughout and B alternates by year, so every June matches;
    March has no state in the years `gaps`, so March's latest target (Mar 2010) has a pool of 4."""
    states, outcomes, day = {}, {}, month(2000, 1)
    while day <= COVERAGE_TARGET:
        if day.month == 3 and day.year in gaps:
            states[day] = broken(day, f"no figure is held for {SEASONAL.label(day)}", at=printed(day))
        else:
            states[day] = full(day, a=0, b=Fraction(day.year % 2, 2), at=printed(day))
        outcomes[day] = {"1": held(1, day.year - 2000)}
        day = SEASONAL.shift(day, 1)
    return states, outcomes


def coverage_method(**rules):
    return method(window=0, scope="every_season", horizons=(1,), summarised=(1,), benchmark=True, separation=1,
                  **rules)


def episode(report: dict, period: date) -> dict:
    return next(item for item in report["result"]["episodes"] if item["period"] == period.isoformat())


class Refusals(unittest.TestCase):
    def test_a_draft_method_gives_no_report(self):
        with self.assertRaises(ReportRefused) as caught:
            analyse(method(status="draft"), *tick_world(), TICKS, target=TARGET)
        self.assertEqual(caught.exception.status, 409)
        self.assertIn("frozen", str(caught.exception))

    def test_unknown_or_stateless_targets_get_words_not_errors(self):
        states, outcomes = tick_world()
        for wrong in (tick(500), date(2000, 1, 5), datetime.combine(TARGET, time(0), tzinfo=UTC)):
            with self.assertRaises(ReportRefused) as caught:
                analyse(TICK_METHOD, states, outcomes, TICKS, target=wrong)
            self.assertEqual(caught.exception.status, 422)
            self.assertIn("target", str(caught.exception))
        with self.assertRaises(ReportRefused) as caught:
            analyse(TICK_METHOD, states, outcomes, TICKS, target=tick(500))
        self.assertIn(f"{tick(500).isoformat()} is not a period of the state table", str(caught.exception))

        short = copy.deepcopy(states)
        short[TARGET] = broken(TARGET, "no figure is held before tick 0", cause="before_history")
        report = analyse(TICK_METHOD, short, outcomes, TICKS, target=TARGET)
        self.assertEqual(report["result"]["verdict"], "history_too_short")
        self.assertIn("the history is too short to compute the state for tick 100", report["result"]["words"])
        self.assertIn("no figure is held before tick 0", report["result"]["words"])
        self.assertEqual(report["result"]["episodes"], [])
        self.assertNotIn("state", report["target"])

        gap = copy.deepcopy(states)
        gap[TARGET] = broken(TARGET, "a gap at tick 97")
        report = analyse(TICK_METHOD, gap, outcomes, TICKS, target=TARGET)
        self.assertEqual(report["result"]["verdict"], "target_not_computable")
        self.assertIn("a gap at tick 97", report["result"]["words"])
        self.assertIn("Nothing is matched", report["result"]["words"])
        self.assertNotIn("pool", report)

        with self.assertRaises(ReportRefused) as caught:  # nothing was known yet, so there is no latest period
            analyse(TICK_METHOD, states, outcomes, TICKS, asof=datetime(1999, 1, 1, tzinfo=UTC))
        self.assertIn("asof", str(caught.exception))

    def test_a_seasonal_method_needs_a_calendar_with_seasons(self):
        with self.assertRaises(ReportRefused) as caught:
            analyse(method(window=1, benchmark=True), *tick_world(), TICKS, target=TARGET)
        self.assertIn("season_benchmark", str(caught.exception))
        with self.assertRaises(ReportRefused) as caught:
            analyse(method(window=1), *tick_world(), TICKS, target=TARGET)
        self.assertIn("season_window", str(caught.exception))
        with self.assertRaises(ReportRefused) as caught:  # a window with no benchmark names no reference to show
            analyse(method(window=1), *season_world(), SEASONAL, target=R7_TARGET)
        self.assertIn("season_benchmark", str(caught.exception))

    def test_a_declared_window_shorter_than_the_outcomes_is_refused(self):
        states, outcomes = tick_world()
        outcomes[tick(5)]["3"]["measures"] = {"first": -9, "last": 3}  # a 12-month rate read at +3
        with self.assertRaises(CoreRefused) as caught:
            analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET)
        self.assertEqual(caught.exception.status, 409)
        self.assertIn("-9..3", str(caught.exception))
        self.assertIn("1..12", str(caught.exception))
        wide = analyse(method(first=-9, separation=22), states, outcomes, TICKS, target=TARGET)  # declared honestly
        self.assertEqual(wide["result"]["verdict"], "isolated_parallels")
        self.assertEqual([item["period"] for item in wide["result"]["set_aside"]], iso(tick(30), tick(70)))

    def test_outcomes_keyed_by_other_ids_than_the_method_follows_are_refused(self):
        """3e: a held entry keyed by other ids than the method's followed ones would give n = 0 everywhere, with no
        error; `analyse` passes the method's followed ids to the contract check, which refuses it."""
        states, outcomes = tick_world()
        for rule, field in ((method(series="t"), "series_changes"), (method(), "levels")):
            other = copy.deepcopy(outcomes)
            if field == "levels":
                other[tick(40)]["6"]["levels"] = {"Z": Fraction(1)}
            with self.assertRaises(CoreRefused) as caught:
                analyse(rule, states, other, TICKS, target=TARGET)
            self.assertEqual(caught.exception.status, 422)
            self.assertIn(field, str(caught.exception))


class Audience(unittest.TestCase):
    PERSONAL = frozenset({"open", "personal_research_use"})

    def test_personal_use_inputs_are_withheld_from_any_other_audience(self):
        states, outcomes = tick_world()
        report = analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET, audience="public",
                         use_scope=self.PERSONAL)
        self.assertEqual(set(report), {"engine", "tier", "synthetic", "method", "use_scope", "result", "lines",
                                       "report_id"})
        self.assertEqual(report["result"]["verdict"], "data_restricted")
        self.assertNotIn("episodes", report["result"])
        self.assertEqual(report["lines"], [report["result"]["words"]])
        owner = analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET, use_scope=self.PERSONAL)
        self.assertEqual(owner["result"]["verdict"], "analogue_set")

    def test_use_scope_and_audience_reach_the_report(self):
        states, outcomes = tick_world()
        default = analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET)
        self.assertEqual((default["use_scope"], default["result"]["audience"]), (["open"], "owner"))
        owner = analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET, use_scope=self.PERSONAL)
        self.assertEqual((owner["use_scope"], owner["result"]["audience"]),
                         (["open", "personal_research_use"], "owner"))
        public = analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET, audience="public",
                         use_scope=frozenset({"open", "attribution"}))
        self.assertEqual((public["use_scope"], public["result"]["audience"]), (["attribution", "open"], "public"))
        self.assertEqual(public["result"]["verdict"], "analogue_set")
        withheld = analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET, audience="public",
                           use_scope=self.PERSONAL)
        self.assertEqual((withheld["use_scope"], withheld["result"]["audience"]),
                         (["open", "personal_research_use"], "public"))
        self.assertNotEqual(default["report_id"], public["report_id"])  # the record names whom it was built for
        for bad in (frozenset(), frozenset({""}), ["open"]):
            with self.assertRaises(ReportRefused) as caught:
                analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET, use_scope=bad)
            self.assertIn("use_scope", str(caught.exception))


class Verdicts(unittest.TestCase):
    def test_not_yet_available_targets_are_not_matched(self):
        states, outcomes = tick_world()
        noon = datetime.combine(TARGET, time(12), tzinfo=UTC)  # tick 100 is known only from its last instant
        report = analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET, asof=noon)
        self.assertEqual(report["result"]["verdict"], "target_not_available")
        self.assertIn("could not have been known", report["result"]["words"])
        self.assertEqual(report["asof"], noon.isoformat())
        self.assertNotIn("state", report["target"])
        self.assertNotIn("pool", report)
        self.assertEqual(analyse(TICK_METHOD, states, outcomes, TICKS, asof=noon)["target"]["period"],
                         tick(99).isoformat())  # the latest period known by then
        self.assertEqual(analyse(TICK_METHOD, states, outcomes, TICKS)["target"]["period"], tick(120).isoformat())
        with self.assertRaises(ReportRefused) as caught:
            analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET, asof=datetime(2003, 1, 1))  # naive
        self.assertIn("asof", str(caught.exception))

    def test_an_analogue_set_from_the_tick_world(self):
        report = analyse(TICK_METHOD, *tick_world(), TICKS, target=TARGET)
        result = report["result"]
        self.assertEqual(result["verdict"], "analogue_set")
        self.assertEqual([item["period"] for item in result["episodes"]], iso(*(tick(k) for k in MATCHES)))
        self.assertEqual(report["pool"], {"units": iso(*(tick(k) for k in range(0, 85, 12))), "count": 8,
                                          "eligible_periods": 89, "unit": "separate windows", "complete_blocks": 7})
        self.assertEqual(report["coverage"], {"scope": "target"})
        self.assertEqual(report["target"]["state"], {"A": "+0.00", "B": "+0.00"})
        self.assertEqual(result["qualifying_periods"], 4)
        self.assertEqual(result["words"], "Analogue set: 4 separate episodes out of 8 separate windows.")
        self.assertEqual(report["cross_check"]["distance"]["periods"], iso(tick(10), tick(30), tick(50)))
        self.assertTrue(all(item["core"] for item in result["episodes"]))

    def test_coverage_too_short_shows_no_episode(self):
        short = analyse(coverage_method(pool_minimum=5, set_minimum=1, set_pool_minimum=5), *coverage_world(),
                        SEASONAL, target=COVERAGE_TARGET)
        self.assertEqual(short["pool"]["count"], 10)
        self.assertEqual(len(short["coverage"]["pools"]), 12)
        self.assertEqual(short["coverage"]["limiting"], {"season": "2010-03-01", "label": "Mar 2010", "pool": 4})
        self.assertEqual(short["result"]["verdict"], "coverage_too_short")
        self.assertEqual(short["result"]["episodes"], [])
        self.assertIsNone(short["result"]["summary"])
        self.assertIn("The limiting season, Mar 2010, has 4 eligible years", short["result"]["words"])
        whole = analyse(coverage_method(pool_minimum=5, set_minimum=1, set_pool_minimum=5), *coverage_world(gaps=()),
                        SEASONAL, target=COVERAGE_TARGET)
        self.assertEqual(whole["coverage"]["limiting"], {"season": "2009-07-01", "label": "Jul 2009", "pool": 9})
        self.assertEqual(whole["result"]["verdict"], "analogue_set")
        self.assertEqual(len(whole["result"]["episodes"]), 10)

    def test_capped_parallels_say_why(self):
        limited = analyse(coverage_method(pool_minimum=3, set_minimum=2, set_pool_minimum=10), *coverage_world(),
                          SEASONAL, target=COVERAGE_TARGET)
        self.assertEqual((limited["pool"]["count"], limited["result"]["verdict"]), (10, "isolated_parallels"))
        self.assertEqual(len(limited["result"]["episodes"]), 10)
        self.assertIn("limiting", limited["result"]["words"])
        self.assertIn("Mar 2010, has 4", limited["result"]["words"])
        capped = analyse(method(set_pool_minimum=9), *tick_world(), TICKS, target=TARGET)
        self.assertEqual(capped["result"]["verdict"], "isolated_parallels")
        self.assertIn("for the target; it has 8", capped["result"]["words"])
        self.assertIsNone(capped["result"]["summary"])


class Degenerate(unittest.TestCase):
    """The owner's corrections of 2026-12-13 to the WDISTUS1 report, applied to the period-neutral core."""

    def test_zero_variance_marks_the_distance_cross_check_unavailable_and_keeps_the_rest(self):
        states = {tick(k): full(tick(k), a=0, b=0) for k in range(101)}
        outcomes = {tick(k): {str(h): held(h, h) for h in (3, 6, 12)} for k in range(101)}
        loose = method(pool_minimum=1, set_minimum=1, set_pool_minimum=1)
        report = analyse(loose, states, outcomes, TICKS, target=TARGET)
        distance = report["cross_check"]["distance"]
        self.assertFalse(distance["available"])
        self.assertIn("zero spread", distance["reason"])
        self.assertEqual(report["result"]["verdict"], "analogue_set")  # the band rule of record still stands
        self.assertEqual([item["period"] for item in report["result"]["episodes"]], iso(tick(0)))
        self.assertTrue(report["cross_check"]["path"]["available"])

    def test_a_target_whose_state_has_a_problem_says_why(self):
        states, outcomes = tick_world()
        states[TARGET] = broken(TARGET, "the norm for tick 100 is zero")
        report = analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET)
        self.assertEqual(report["result"]["verdict"], "target_not_computable")
        self.assertIn("is zero", report["result"]["words"])

    def test_a_missing_path_tick_makes_the_path_cross_check_unavailable_not_empty(self):
        states, outcomes = tick_world()
        states[tick(98)] = broken(tick(98), "no figure is held for tick 98")
        report = analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET)
        path = report["cross_check"]["path"]
        self.assertFalse(path["available"])
        self.assertIn("tick 98", path["reason"])
        self.assertEqual(path["periods"], [])
        self.assertEqual(report["target"]["state"], {"A": "+0.00", "B": "+0.00"})  # the target's own state stands
        self.assertEqual(report["result"]["verdict"], "analogue_set")
        self.assertTrue(report["cross_check"]["distance"]["available"])

    def test_a_state_printed_after_the_target_moves_no_cross_check(self):
        """With availability that is not monotone (a past state reprinted after the target), that state reaches
        neither the spread, nor the distance cross-check, nor any path: changing it moves none of them."""
        states, outcomes = tick_world()
        states[tick(29)]["available"]["at"] = tick(150)  # printed after the target's own print
        base = analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET)
        moved = copy.deepcopy(states)
        moved[tick(29)]["values"] = {"A": Fraction(99999), "B": Fraction(-99999)}
        again = analyse(TICK_METHOD, moved, outcomes, TICKS, target=TARGET)
        self.assertEqual(again["cross_check"], base["cross_check"])
        self.assertEqual(again["result"]["verdict"], "analogue_set")
        self.assertTrue(base["cross_check"]["path"]["available"])
        # ticks 0 and 1 reach before tick 0, as in every tick world; ticks 30 and 31 read tick 29, which is not read
        self.assertEqual(base["cross_check"]["path"]["candidates_without_full_path"], 4)
        late = copy.deepcopy(states)
        late[tick(99)]["available"]["at"] = tick(150)  # in the target's own path
        path = analyse(TICK_METHOD, late, outcomes, TICKS, target=TARGET)["cross_check"]["path"]
        self.assertFalse(path["available"])
        self.assertIn("lacks tick 99: not known by the target", path["reason"])

    def test_an_incomplete_horizon_is_not_held_and_never_filled(self):
        states, outcomes = tick_world()
        outcomes[tick(30)]["6"] = not_held("no figure is held for tick 36")
        outcomes[tick(30)]["12"] = not_held("no figure is held for tick 42")
        report = analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET)
        after = episode(report, tick(30))["subsequent"]
        self.assertEqual(after["6"], {"period": tick(36).isoformat(), "held": False,
                                      "reason": "no figure is held for tick 36"})
        self.assertTrue(after["3"]["held"])
        twelve = report["result"]["summary"]["changes"]["A"]["12"]
        self.assertEqual(twelve, {"n": 3, "values": ["+13.00", "+17.00", "+19.00"], "min": "+13.00",
                                  "max": "+19.00", "median": "+17.00"})


class SharedInputs(unittest.TestCase):
    def test_shared_inputs_are_exact_and_the_line_never_infers_them(self):
        states, outcomes = tick_world()

        def reads(*ks):
            return frozenset(("s", "value", tick(k)) for k in ks)

        states[TARGET]["inputs"] = reads(100, 99, 4)
        states[tick(10)]["inputs"] = reads(10, 4)
        states[tick(70)]["inputs"] = reads(70, 69)
        report = analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET)
        self.assertEqual(episode(report, tick(10))["shared_inputs"],
                         {"count": 1, "checked": 2, "target_checked": 3, "dates": [f"s value {tick(4).isoformat()}"]})
        self.assertEqual(episode(report, tick(70))["shared_inputs"],
                         {"count": 0, "checked": 2, "target_checked": 3, "dates": []})
        for item in report["result"]["episodes"]:
            self.assertEqual(item["shared_inputs"]["count"], len(item["shared_inputs"]["dates"]))
        text = " ".join(report["lines"])
        self.assertNotIn("share part of their norm", text)
        self.assertIn("exact", text)
        self.assertIn("1 of 4 episodes shares at least one with the target's state (tick 10).", text)
        none = shared_inputs_line([{"label": "tick 70", "shared_inputs": {"count": 0}}])
        self.assertIn("none of the 1 episodes shares an input observation", none)
        self.assertIn("Calendar proximity is not shared data", none)


class Provenance(unittest.TestCase):
    def test_reports_are_reproducible(self):
        states, outcomes = tick_world()
        first = analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET)
        again = analyse(TICK_METHOD, *tick_world(), TICKS, target=TARGET)
        self.assertEqual(first["report_id"], again["report_id"])
        self.assertEqual(first, again)
        self.assertEqual(json.loads(json.dumps(first)), first)  # JSON as it stands: text, numbers, lists, no dates
        self.assertEqual(first["report_id"], am.canonical_sha256({k: v for k, v in first.items() if k != "report_id"}))
        self.assertEqual((first["engine"], first["tier"], first["synthetic"]), (ENGINE, "descriptive", True))
        self.assertEqual(first["method"], {"method_id": "synthetic-report", "method_version": "1.0",
                                           "sha256": TICK_METHOD["sha256"], "frozen_on": "2026-12-13",
                                           "state_definition": {"id": "synthetic-states", "version": "1.0",
                                                                "sha256": HEX}})
        check_words(first["lines"])
        with self.assertRaises(ValueError):
            check_words(["Stocks will fall."])
        check_words(["This is history, not a forecast."])
        states[tick(10)]["values"]["B"] = Fraction(1, 4)
        self.assertNotEqual(analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET)["report_id"],
                            first["report_id"])

    def test_inputs_name_what_was_read(self):
        states, outcomes = tick_world()
        meta = {"s": {"adapter": "synthetic", "source_id": "SYNTHETIC s", "digest": "b" * 64}}
        report = analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET, inputs_meta=meta,
                         first_held={TARGET: "first held as +0.10"})
        inputs = report["inputs"]
        self.assertEqual(set(inputs), {"states", "outcomes", "s"})
        self.assertEqual(inputs["s"], meta["s"])
        self.assertEqual(inputs["states"]["periods"], 101)  # ticks 0 to 100: none after the target
        self.assertEqual(inputs["outcomes"]["entries"], 98 + 95 + 89)  # windows that end by the target
        self.assertEqual(report["lanes"]["held_at_time"], "first held as +0.10")
        later = copy.deepcopy(outcomes)
        later[tick(95)]["12"] = held(12, 999)  # ends at tick 107, after the target: never read
        later_states = copy.deepcopy(states)
        later_states[tick(110)] = full(tick(110), a=3)
        same = analyse(TICK_METHOD, later_states, later, TICKS, target=TARGET, inputs_meta=meta,
                       first_held={TARGET: "first held as +0.10"})
        self.assertEqual(same["inputs"], inputs)
        self.assertEqual(same["report_id"], report["report_id"])
        read = copy.deepcopy(outcomes)
        read[tick(5)]["3"] = held(3, 999)
        changed = analyse(TICK_METHOD, states, read, TICKS, target=TARGET, inputs_meta=meta)
        self.assertNotEqual(changed["inputs"]["outcomes"]["digest"], inputs["outcomes"]["digest"])
        self.assertEqual(changed["inputs"]["states"], inputs["states"])
        for bad in ({"states": {"digest": "c" * 64}}, {"s": {"through": date(2000, 1, 1)}}, {"s": "text"}):
            with self.assertRaises(ReportRefused) as caught:
                analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET, inputs_meta=bad)
            self.assertIn("inputs_meta", str(caught.exception))

    def test_the_report_imports_no_calendar(self):
        code = ("import sys, second_order.analogue_core_report; bad = [n for n in sys.modules if n.startswith("
                "('second_order.analogue_calendars', 'second_order.analogue_features', 'second_order.fuels', "
                "'second_order.analogues_', 'httpx', 'xlrd'))]; print(bad); sys.exit(1 if bad else 0)")
        done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stdout.strip()), (0, "[]"), done.stderr)


class RefusedWords(unittest.TestCase):
    """The refused words apply to report text, never to identifiers: every text value a report shows passes the check,
    whoever supplied it, and a refused word there refuses the report as a domain reason does. Names (dict keys) and
    identifier values (ids, adapters, digests, periods, labels, paths) are not text."""

    def refused(self, word: str, **given):
        states, outcomes = given.pop("tables", None) or tick_world()
        with self.assertRaises(CoreRefused) as caught:
            analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET, **given)
        self.assertEqual(caught.exception.status, 422)
        self.assertIn(repr(word), str(caught.exception))

    def test_caller_supplied_text_passes_the_refused_word_check(self):
        self.refused("expect", first_held={TARGET: "we expect a rise; buy"})
        self.refused("bullish", inputs_meta={"s": {"note": "bullish signal"}})
        self.refused("predict", inputs_meta={"s": {"source_name": "we predict a rise"}})
        self.refused("likely", inputs_meta={"s": {"notes": ["held", {"deep": "a likely turn"}]}})  # any depth
        self.refused("will", first_held={TARGET: {"note": "prices will rise"}})
        self.refused("buy", audience="buy-side desk")
        self.refused("will", tables=tick_world(context={"note": "it will turn"}))
        failing = tick_world()
        failing[1][tick(30)]["6"] = not_held("the figure will be revised")
        self.refused("will", tables=failing)
        gap = tick_world()  # the path cross-check is a dict under "path": its reason is text, and is checked
        gap[0][tick(98)] = broken(tick(98), "a gap that will close")
        self.refused("will", tables=gap)

    def test_identifiers_are_never_refused(self):
        """An id such as the Bank of Israel's inflation-expectations series names data; it states no expectation."""
        series, second = "boi-inflation-expectations", "inflation-expectations-gap"
        rule = method(method_id="boi-inflation-expectations-test", second=second, series=series)
        states, outcomes = tick_world(context={"expectations-split": Fraction(1, 2)})
        for entry in states.values():
            entry["values"][second] = entry["values"].pop("B")
        states[tick(30)]["values"][second] = Fraction(1, 2)  # tick 30 binds on the second feature
        states[TARGET]["inputs"] = frozenset({(series, "expectations-value", tick(4))})
        states[tick(10)]["inputs"] = frozenset({(series, "expectations-value", tick(4))})
        for by in outcomes.values():
            for entry in by.values():
                entry["series_changes"] = {series: entry["series_changes"].pop("s")}
        meta = {series: {"source_id": "BoI inflation expectations", "adapter": "boi-expectations-lane",
                         "digest": "b" * 64, "path": "data/boi/expectations.csv",
                         "url": "https://example.invalid/expectations", "note": "a SYNTHETIC series"},
                "sell-side-panel": {"id": "expectations-panel", "note": "kept beside, never matched"}}
        report = analyse(rule, states, outcomes, TICKS, target=TARGET, inputs_meta=meta)
        self.assertEqual(report["result"]["verdict"], "analogue_set")
        self.assertEqual(report["method"]["method_id"], "boi-inflation-expectations-test")
        self.assertEqual(episode(report, tick(30))["binding"], second)
        self.assertEqual(episode(report, tick(10))["shared_inputs"]["dates"],
                         [f"{series} expectations-value {tick(4).isoformat()}"])
        self.assertEqual(set(report["result"]["summary"]["series_changes_pct"]), {series})
        self.assertEqual(episode(report, tick(10))["subsequent"]["3"]["context"], {"expectations-split": "+0.50"})
        self.assertEqual(report["inputs"][series], meta[series])
        self.assertIn(second, report["result"]["leave_one_out"])

    def test_clean_caller_text_still_reports(self):
        meta = {"s": {"note": "not a forecast: a SYNTHETIC series", "source_id": "SYNTHETIC s", "ids": ["s1", "s2"]}}
        report = analyse(TICK_METHOD, *tick_world(), TICKS, target=TARGET, inputs_meta=meta,
                         first_held={TARGET: {"note": "first held as +0.10"}}, audience="public")
        self.assertEqual(report["inputs"]["s"], meta["s"])
        self.assertEqual(report["lanes"]["held_at_time"], {"note": "first held as +0.10"})
        self.assertEqual(report["result"]["verdict"], "analogue_set")


class Summaries(unittest.TestCase):
    def test_medians_only_at_summarised_horizons(self):
        report = analyse(TICK_METHOD, *tick_world(), TICKS, target=TARGET)
        summary = report["result"]["summary"]
        self.assertEqual(set(summary), {"changes", "series_changes_pct"})
        self.assertEqual(summary["changes"]["A"], {"12": {"n": 4, "values": ["+13.00", "+15.00", "+17.00", "+19.00"],
                                                          "min": "+13.00", "max": "+19.00", "median": "+16.00"}})
        self.assertEqual(set(summary["series_changes_pct"]["s"]), {"12"})
        for item in report["result"]["episodes"]:
            self.assertEqual(set(item["subsequent"]), {"3", "6", "12"})
            self.assertTrue(all(entry["held"] for entry in item["subsequent"].values()))
        first = episode(report, tick(10))["subsequent"]
        self.assertEqual([first[h]["changes"] for h in ("3", "6", "12")], [{"A": "+4.00"}, {"A": "+7.00"},
                                                                          {"A": "+13.00"}])
        self.assertEqual(first["3"]["series_changes_pct"], {"s": "+1.00"})  # a ratio of 1/100, in percent
        self.assertEqual(first["3"]["period"], tick(13).isoformat())

    def test_series_changes_are_shown_in_percent(self):
        """A forward change is an exact ratio; it is shown in percent, and medians, minima and maxima are taken on the
        exact ratios first and only then shown (rounding first would give +0.18 here, not +0.19)."""
        ratios = {10: Fraction(1, 800), 30: Fraction(-1, 400), 50: Fraction(1, 400), 70: Fraction(8, 1000)}
        report = analyse(TICK_METHOD, *tick_world(series=lambda k: ratios.get(k, Fraction(8, 1000))), TICKS,
                         target=TARGET)
        self.assertEqual([item["subsequent"]["3"]["series_changes_pct"] for item in report["result"]["episodes"]],
                         [{"s": "+0.12"}, {"s": "-0.25"}, {"s": "+0.25"}, {"s": "+0.80"}])
        self.assertNotIn("series_changes", episode(report, tick(10))["subsequent"]["3"])
        self.assertEqual(episode(report, tick(10))["subsequent"]["3"]["changes"], {"A": "+4.00"})  # unchanged
        twelve = {"n": 4, "values": ["+0.12", "-0.25", "+0.25", "+0.80"], "min": "-0.25", "max": "+0.80",
                  "median": "+0.19"}
        self.assertEqual(report["result"]["summary"]["series_changes_pct"]["s"], {"12": twelve})
        references = report["references"]
        self.assertEqual(references["level"]["horizons"]["series_changes_pct"]["s"]["12"], twelve)
        self.assertEqual(references["unconditional"]["horizons"]["series_changes_pct"]["s"]["3"]["median"], "+0.80")
        self.assertEqual(set(references["level"]["horizons"]), {"changes", "series_changes_pct"})

        april = {2000: Fraction(-1, 400), 2001: Fraction(8, 1000), 2002: Fraction(1, 800), 2003: Fraction(-3, 1000),
                 2004: Fraction(1, 400)}
        seasonal = analyse(R7_METHOD, *season_world(series=lambda day: april.get(day.year, Fraction(1, 100))
                                                    if day.month == 4 else Fraction(1, 100)),
                           SEASONAL, target=R7_TARGET)
        same = episode(seasonal, month(2003, 4))["same_month"]["3"]
        self.assertNotIn("series_changes", same)
        # anchors 2000-2002 and 2004-2010: -1/400, 8/1000, 1/800, 1/400 and six of 1/100
        self.assertEqual(same["series_changes_pct"]["s"], {"episode": "-0.30", "n": 10, "median": "+1.00",
                                                          "min": "-0.25", "max": "+1.00"})

    def test_outcome_context_is_never_summarised(self):
        context = {"scheduled": Fraction(3, 2), "note": "new since the base month"}
        states, outcomes = tick_world(context=context)
        report = analyse(TICK_METHOD, states, outcomes, TICKS, target=TARGET)
        for item in report["result"]["episodes"]:
            for h in ("3", "6", "12"):
                self.assertEqual(item["subsequent"][h]["context"],
                                 {"scheduled": "+1.50", "note": "new since the base month"})
        for part in (report["result"]["summary"], report["references"]):
            text = json.dumps(part)
            for word in ("context", "scheduled", "new since"):
                self.assertNotIn(word, text)

    def test_the_unconditional_and_level_references(self):
        report = analyse(TICK_METHOD, *tick_world(), TICKS, target=TARGET)
        references = report["references"]
        self.assertEqual(set(references), {"unconditional", "level"})
        self.assertEqual(references["unconditional"]["periods"], report["pool"]["units"])
        self.assertEqual(references["level"]["periods"], iso(*(tick(k) for k in MATCHES)))
        self.assertEqual(references["unconditional"]["horizons"]["changes"]["A"]["3"]["median"], "+7.20")

    def test_a_season_benchmark_without_a_season_window(self):
        report = analyse(R7_METHOD, *season_world(), SEASONAL, target=R7_TARGET)
        season = report["references"]["season"]
        self.assertEqual(set(report["references"]), {"season", "level"})
        self.assertEqual(season["periods"], [month(year, 8).isoformat() for year in range(2000, 2010)])
        self.assertEqual(season["units"], [str(year) for year in range(2000, 2010)])
        self.assertEqual(season["horizons"]["changes"]["A"]["12"]["n"], 10)
        with self.assertRaises(ReportRefused) as caught:
            analyse(R7_METHOD, *season_world(), PLAIN, target=R7_TARGET)
        self.assertIn("season_benchmark", str(caught.exception))


class OutcomeBlindMatching(unittest.TestCase):
    """Ruling R5: matching never receives outcomes."""

    @staticmethod
    def matched(report: dict) -> tuple:
        result = report["result"]
        return (result["verdict"], [item["period"] for item in result["episodes"]], result["qualifying_periods"],
                result["set_aside"], result["nearest"], report["pool"], report["coverage"], report["cross_check"],
                result["stability"], result["leave_one_out"], result["regime"])

    def test_matching_is_blind_to_outcomes(self):
        worlds = ((TICK_METHOD, tick_world(), TICKS, TARGET),
                  (coverage_method(pool_minimum=3, set_minimum=2, set_pool_minimum=10), coverage_world(), SEASONAL,
                   COVERAGE_TARGET),
                  (R7_METHOD, season_world(), SEASONAL, R7_TARGET))
        for rule, (states, outcomes), calendar, target in worlds:
            base = analyse(rule, states, outcomes, calendar, target=target)
            self.assertTrue(base["result"]["episodes"])
            changed = {p: {k: held(int(k), -1000 - int(k), series=-7) for k in by} for p, by in outcomes.items()}
            dropped = {p: {k: not_held("withheld for this test") for k in by} for p, by in outcomes.items()}
            for other in (changed, dropped, {}):
                report = analyse(rule, states, other, calendar, target=target)
                self.assertEqual(self.matched(report), self.matched(base), calendar.name)
                self.assertNotEqual(report["result"]["episodes"], base["result"]["episodes"])  # outcomes were read


class SameMonthReference(unittest.TestCase):
    """Ruling R7: each episode's same-month reference, at the horizons that are not summarised."""

    def test_each_episode_has_its_own_same_month_reference(self):
        report = analyse(R7_METHOD, *season_world(), SEASONAL, target=R7_TARGET)
        self.assertEqual(report["result"]["verdict"], "analogue_set")
        self.assertEqual([item["period"] for item in report["result"]["episodes"]], iso(*R7_EPISODES))
        for item in report["result"]["episodes"]:
            own = date.fromisoformat(item["period"]).month
            for h in ("3", "6"):
                anchors = [date.fromisoformat(day) for day in item["same_month"][h]["anchors"]]
                self.assertTrue(anchors)
                self.assertEqual({day.month for day in anchors}, {own})
                self.assertNotIn(R7_TARGET.month, {day.month for day in anchors})
        october = episode(report, month(2007, 10))["same_month"]["3"]
        self.assertEqual(october["anchors"], iso(*(month(y, 10) for y in (2000, 2001, 2002, 2003, 2004, 2005, 2006,
                                                                          2008, 2009))))
        april = episode(report, month(2003, 4))["same_month"]
        self.assertEqual(april["3"]["n"], 10)
        self.assertEqual(april["3"]["changes"]["A"], {"episode": "+6.00", "n": 10, "median": "+8.50",
                                                      "min": "+3.00", "max": "+13.00"})
        self.assertEqual(april["3"]["series_changes_pct"]["s"], {"episode": "+4.00", "n": 10, "median": "+4.00",
                                                                 "min": "+4.00", "max": "+4.00"})
        self.assertEqual(april["6"]["changes"]["A"], {"episode": "+9.00", "n": 9, "median": "+11.00",
                                                      "min": "+6.00", "max": "+15.00"})
        self.assertEqual(report["result"]["summary"]["changes"]["A"]["12"]["median"], "+18.00")
        self.assertEqual(json.loads(json.dumps(report)), report)

    def test_the_same_month_reference_leaves_the_episode_out(self):
        report = analyse(R7_METHOD, *season_world(), SEASONAL, target=R7_TARGET)
        early = episode(report, month(2003, 4))["same_month"]["3"]["anchors"]
        later = episode(report, month(2006, 4))["same_month"]["3"]["anchors"]
        self.assertNotIn("2003-04-01", early)
        self.assertIn("2006-04-01", early)  # another same-month year, though it is an episode too
        self.assertNotIn("2006-04-01", later)
        self.assertIn("2003-04-01", later)

    def test_the_same_month_reference_stops_at_the_target(self):
        states, outcomes = season_world()
        base = analyse(R7_METHOD, states, outcomes, SEASONAL, target=R7_TARGET)
        april = episode(base, month(2003, 4))["same_month"]
        # +3 can hold Apr 2010 (its window ends Jul 2010); +6 cannot yet (Oct 2010 is after the target); Apr 2011 never
        self.assertEqual(april["3"]["anchors"], iso(*(month(y, 4) for y in (2000, 2001, 2002, 2004, 2005, 2006, 2007,
                                                                            2008, 2009, 2010))))
        self.assertEqual(april["6"]["anchors"], iso(*(month(y, 4) for y in (2000, 2001, 2002, 2004, 2005, 2006, 2007,
                                                                            2008, 2009))))
        # Jul 2009 is printed after the target's own print (15 Sep 2010): Apr 2009 leaves +3, even with a later asof
        late_states, late_outcomes = season_world(late={month(2009, 7): date(2010, 12, 1)})
        late = analyse(R7_METHOD, late_states, late_outcomes, SEASONAL, target=R7_TARGET,
                       asof=datetime(2011, 1, 1, tzinfo=UTC))
        late_april = episode(late, month(2003, 4))["same_month"]
        self.assertNotIn("2009-04-01", late_april["3"]["anchors"])
        self.assertEqual(late_april["3"]["n"], 9)
        self.assertIn("2009-04-01", late_april["6"]["anchors"])
        # every outcome entry past the cutoff can change without moving any same-month reference
        moved = copy.deepcopy(late_outcomes)
        for period, by in moved.items():
            for key in by:
                end = SEASONAL.shift(period, int(key))
                if end > R7_TARGET or end == month(2009, 7):
                    by[key] = held(int(key), 999, series=999)
        again = analyse(R7_METHOD, late_states, moved, SEASONAL, target=R7_TARGET,
                        asof=datetime(2011, 1, 1, tzinfo=UTC))
        self.assertEqual([item["same_month"] for item in again["result"]["episodes"]],
                         [item["same_month"] for item in late["result"]["episodes"]])

    def test_no_same_month_reference_at_a_summarised_horizon(self):
        report = analyse(R7_METHOD, *season_world(), SEASONAL, target=R7_TARGET)
        for item in report["result"]["episodes"]:
            self.assertEqual(set(item["same_month"]), {"3", "6"})
        every = method(benchmark=True, summarised=(3, 6, 12), pool_minimum=3, set_minimum=2, set_pool_minimum=3)
        no_benchmark = method(pool_minimum=3, set_minimum=2, set_pool_minimum=3)
        for rule in (every, no_benchmark):
            report = analyse(rule, *season_world(), SEASONAL, target=R7_TARGET)
            self.assertEqual(len(report["result"]["episodes"]), 3)
            for item in report["result"]["episodes"]:
                self.assertNotIn("same_month", item)


if __name__ == "__main__":
    unittest.main()
