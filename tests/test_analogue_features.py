"""Behavioural tests of the feature helper: analogue-features-1.0 definitions that build the core's tables.

Every definition and every history here is SYNTHETIC (years 11 to 55). The five example definitions are split from the
design prototype's method files (ruling R12); their matched features, horizons and outcome windows below are the
prototype's own, which Task 10 writes into the core method drafts. Ported from the prototype's `Frequencies`,
`NoLookAheadAndNoFilling` and shared-input tests, with rulings R2 (spans and measured windows), R3 (forward series
changes) and R4 (use scope).
"""
from datetime import date, datetime, timedelta, timezone
from fractions import Fraction
from functools import lru_cache
import unittest

from analogue_core_world import (EXAMPLES, example_observations, israel_cpi_index, israel_monthly, load_features,
                                 load_method)
from second_order.analogue_calendars import (AnnualCalendar, MonthlyCalendar, QuarterlyCalendar, WeeklyCalendar)
from second_order.analogue_core_calibrate import frozen, spread
from second_order.analogue_core_contract import CoreRefused, available_instant, check_outcomes, check_states
from second_order.analogue_core_method import check
from second_order.analogue_core_report import analyse
from second_order.analogue_features import (DefinitionRefused, aggregate, available_at, calendar_of, period_end,
                                            prepare, read_definition)
from second_order.analogue_features_eval import build_tables, span_of, split_of, use_scope_of

MATCHED = {"us-distillate-weekly": ["A", "C4", "C13"], "us-copper-supply-monthly": ["S", "S3", "G"],
           "us-copper-supply-annual": ["S", "G"], "israel-cpi-fx-monthly": ["I", "I3", "F"],
           "company-quarterly": ["G", "M", "M4"]}
HORIZONS = {"us-distillate-weekly": [4, 8, 13, 26], "us-copper-supply-monthly": [3, 6, 12],
            "us-copper-supply-annual": [1, 2, 3], "israel-cpi-fx-monthly": [3, 6, 12], "company-quarterly": [1, 2, 4]}
WINDOWS = {"us-distillate-weekly": {"first": 1, "last": 26}, "us-copper-supply-monthly": {"first": 1, "last": 12},
           "us-copper-supply-annual": {"first": 1, "last": 3}, "israel-cpi-fx-monthly": {"first": -11, "last": 12},
           "company-quarterly": {"first": 1, "last": 4}}
# The prototype's calibration counts (full states, from pool_from when its method sets one) and last full state.
STATE_COUNTS = {"us-distillate-weekly": (2013, None, date(55, 11, 26)),
                "us-copper-supply-monthly": (405, None, date(55, 9, 1)),
                "us-copper-supply-annual": (40, None, date(55, 1, 1)),
                "israel-cpi-fx-monthly": (273, date(33, 1, 1), date(55, 11, 1)),
                "company-quarterly": (172, None, date(55, 10, 1))}
FRIDAYS = WeeklyCalendar(4)
MONTHS = MonthlyCalendar(seasonal=True)
BASIS = "scheduled or declared lag, not an observed publication"


def build(raw_definition: dict, observations: dict, matched: list, horizons: list):
    definition = read_definition(raw_definition)
    values, problems = prepare(definition, observations)
    states, outcomes = build_tables(definition, values, problems, matched, horizons)
    return definition, states, outcomes


@lru_cache(maxsize=None)
def example(name: str):
    """(definition, states, outcomes) of an unmodified example. Shared: a test never edits what it returns."""
    return build(load_features(name), example_observations(name), MATCHED[name], HORIZONS[name])


def refused(test, raw: dict, *words: str) -> str:
    with test.assertRaises(DefinitionRefused) as caught:
        read_definition(raw)
    for text in words:
        test.assertIn(text, str(caught.exception))
    test.assertEqual(caught.exception.status, 500)
    return str(caught.exception)


def full(states: dict) -> list:
    return [period for period in sorted(states) if states[period]["problem"] is None]


def later_than(observations: dict, end: date) -> dict:
    """Every value dated after `end` changed (scaled by 1.37), every earlier one kept; missing values stay missing."""
    return {sid: {day: (v if v is None or day <= end else str(Fraction(v) * Fraction(137, 100)))
                  for day, v in series.items()} for sid, series in observations.items()}


class Definitions(unittest.TestCase):
    def test_each_example_definition_reads_with_its_calendar(self):
        kinds = {"us-distillate-weekly": WeeklyCalendar, "us-copper-supply-monthly": MonthlyCalendar,
                 "us-copper-supply-annual": AnnualCalendar, "israel-cpi-fx-monthly": MonthlyCalendar,
                 "company-quarterly": QuarterlyCalendar}
        for name in EXAMPLES:
            definition = read_definition(load_features(name))
            self.assertEqual(definition["schema"], "analogue-features-1.0")
            self.assertIs(type(calendar_of(definition)), kinds[name], name)
        self.assertEqual(calendar_of(read_definition(load_features("us-distillate-weekly"))).weekday, 4)
        self.assertEqual(calendar_of(read_definition(load_features("company-quarterly"))).cycle, 4)
        self.assertIsNone(calendar_of(read_definition(load_features("us-copper-supply-annual"))).cycle)

    def test_every_series_declares_its_span(self):
        """R2: span is required and never defaulted; a refusal names the series."""
        raw = load_features("israel-cpi-fx-monthly")
        del raw["series"][1]["span"]
        refused(self, raw, "usd_ils", "span")
        for bad in (-1, True, 1.5, "1", None):
            raw = load_features("israel-cpi-fx-monthly")
            raw["series"][1]["span"] = bad
            refused(self, raw, "usd_ils", "span")
        spans = {sid: item["span"] for sid, item in read_definition(load_features("us-copper-supply-monthly"))
                 ["series"].items()}
        self.assertEqual(spans, {"refined": 1, "imports": 1, "exports": 1, "stocks": 0, "mine": 1})

    def test_a_definition_holds_no_core_method_field(self):
        raw = load_features("us-copper-supply-monthly")
        raw["features"][0]["band_step"] = "0.25"
        refused(self, raw, "features[0]", "band_step")
        raw = load_features("us-copper-supply-monthly")
        raw["match"] = {}
        refused(self, raw, "unknown match")
        raw = load_features("us-copper-supply-monthly")
        raw["features"][0]["op"] = "zscore"
        refused(self, raw, "features[0].op", "vocabulary")


class Frequencies(unittest.TestCase):
    def test_a_coarser_series_cannot_enter_a_finer_state(self):
        raw = load_features("us-distillate-weekly")
        raw["series"][0]["frequency"] = "monthly"
        refused(self, raw, "no rule makes weekly figures from monthly ones")

    def test_weekly_figures_never_become_monthly_ones(self):
        raw = load_features("israel-cpi-fx-monthly")
        raw["series"][1]["frequency"] = "weekly"
        refused(self, raw, "no declared rule turns weekly figures into monthly ones")
        with self.assertRaises(ValueError):
            aggregate({date(30, 1, 5): 1}, "weekly", "monthly", "mean", 1)

    def test_observations_are_exact_and_on_the_calendar(self):
        """A float is refused (its binary value is not the printed figure), and so is a day that is not a period of a
        series at the state's frequency."""
        definition = read_definition(load_features("company-quarterly"))
        for bad, words in (({date(20, 1, 1): 12.5}, "not float"), ({date(20, 1, 1): "n/a"}, "not a number"),
                           ({date(20, 2, 1): "12.5"}, "not a quarterly period")):
            with self.assertRaises(CoreRefused) as caught:
                prepare(definition, {"margin": bad})
            self.assertIn(words, str(caught.exception))
        values, _ = prepare(definition, {"margin": {date(20, 1, 1): "12.35"}})
        self.assertEqual(values["margin"], {date(20, 1, 1): Fraction(247, 20)})

    def test_a_thin_month_has_no_value_and_says_why(self):
        definition, states, _ = example("israel-cpi-fx-monthly")
        _, problems = prepare(definition, example_observations("israel-cpi-fx-monthly"))
        self.assertIn("only 10 daily values are held for Aug yr 47", problems["usd_ils"][date(47, 8, 1)])
        state = states[date(48, 8, 1)]  # needs Aug yr 47 for the 12-month change in the rate
        self.assertIn("fewer than the 15 the definition requires", state["problem"])
        self.assertEqual(state["cause"], "gap")


class NoLookAheadAndNoFilling(unittest.TestCase):
    def test_every_operator_reads_only_its_own_past(self):
        """Altering every value after t leaves every state up to t, and every outcome whose window ends by t,
        unchanged: for each example and for a definition that matches each of the six operators."""
        every = load_features("us-copper-supply-monthly")
        every["features"][:0] = [
            {"id": "V", "words": "stock level", "op": "value", "of": {"series": "stocks"}, "k": None, "unit": "kt"},
            {"id": "NG", "words": "stock gap in kt", "op": "norm_gap", "of": {"series": "stocks"}, "k": None,
             "unit": "kt"}]
        cases = [(name, load_features(name), MATCHED[name], HORIZONS[name]) for name in EXAMPLES]
        cases.append(("us-copper-supply-monthly", every, ["V", "NG", "S", "S3", "supply3", "G"], [3, 6, 12]))
        for name, raw_definition, matched, horizons in cases:
            observations = example_observations(name)
            definition, states, outcomes = build(raw_definition, observations, matched, horizons)
            ops = {definition["features"][fid]["op"] for fid in matched}
            calendar, kind = calendar_of(definition), definition["calendar"]["kind"]
            held = full(states)
            t = held[len(held) // 2]
            altered = later_than(observations, period_end(kind, t))
            self.assertNotEqual(altered, observations)
            _, after_states, after_outcomes = build(raw_definition, altered, matched, horizons)
            for period in states:
                if period <= t:
                    self.assertEqual(after_states[period], states[period], (name, period))
                for h in horizons:
                    if calendar.shift(period, h) <= t:
                        self.assertEqual(after_outcomes[period][str(h)], outcomes[period][str(h)], (name, period, h))
            changed = [p for p in states if p > t and after_states[p] != states[p]]
            self.assertTrue(changed, name)  # the alteration reached the later states
            if len(matched) == 6:
                self.assertEqual(ops, {"value", "norm_gap", "norm_gap_pct", "change", "mean", "pct_change"})

    def test_a_missing_reference_withholds_the_state_and_names_it(self):
        observations = example_observations("us-distillate-weekly")
        target = date(50, 11, 25)
        ref = FRIDAYS.season_references(target, 5)[2][1]
        observations["stocks"][ref] = None
        _, states, _ = build(load_features("us-distillate-weekly"), observations, MATCHED["us-distillate-weekly"],
                             [4])
        self.assertIn(FRIDAYS.label(ref), states[target]["problem"])
        self.assertEqual(states[target]["cause"], "gap")

    def test_no_state_or_horizon_across_a_coverage_break(self):
        _, states, outcomes = example("us-copper-supply-monthly")
        self.assertIn("coverage break", states[date(35, 6, 1)]["problem"])
        self.assertEqual(states[date(35, 6, 1)]["cause"], "break")
        self.assertIsNone(states[date(39, 6, 1)]["problem"])
        after = outcomes[date(32, 6, 1)]["12"]
        self.assertFalse(after["held"])
        self.assertIn("spans the declared coverage break", after["reason"])

    def test_a_regime_break_withholds_nothing(self):
        _, states, outcomes = example("israel-cpi-fx-monthly")
        for period in (date(32, 12, 1), date(33, 1, 1)):
            self.assertIsNone(states[period]["problem"])
        self.assertTrue(outcomes[date(32, 12, 1)]["3"]["held"])

    def test_a_base_break_refuses_index_changes_across_it(self):
        raw = load_features("israel-cpi-fx-monthly")
        raw["series"].append({**raw["series"][0], "id": "cpi_index", "label": "CPI index", "unit": "index",
                              "span": 1})
        raw["features"].append({"id": "X", "words": "12-month change in the index", "op": "pct_change",
                                "of": {"series": "cpi_index"}, "k": 12, "unit": "pp"})
        raw["outcomes"]["series"] = ["cpi_index"]
        raw["breaks"].append({"period": "0041-01-01", "series": ["cpi_index"], "kind": "base",
                              "source": "synthetic rebasing", "note": "levels not comparable across it"})
        index = israel_monthly()["cpi_index"]
        observations = {**example_observations("israel-cpi-fx-monthly"), "cpi_index": index}
        _, states, outcomes = build(raw, observations, ["I", "I3", "F", "X"], [3, 6, 12])
        self.assertIn("base break", states[date(41, 6, 1)]["problem"])
        self.assertEqual(states[date(41, 6, 1)]["cause"], "break")
        self.assertIsNone(states[date(42, 1, 1)]["problem"])  # it reads Jan yr 41 onward: on the new base only
        for period, h in ((date(40, 6, 1), "12"), (date(40, 12, 1), "3")):
            self.assertFalse(outcomes[period][h]["held"])
            self.assertIn("spans the declared base break", outcomes[period][h]["reason"])
        entry = outcomes[date(41, 6, 1)]["12"]
        self.assertEqual(entry["series_changes"]["cpi_index"],
                         Fraction(index[date(42, 6, 1)]) / Fraction(index[date(41, 6, 1)]) - 1)

    def test_no_state_spans_the_accounting_standard_change(self):
        _, states, _ = example("company-quarterly")
        self.assertIn("definition break", states[date(40, 7, 1)]["problem"])
        self.assertIsNone(states[date(41, 1, 1)]["problem"])

    def test_an_incomplete_horizon_is_not_held_and_never_filled(self):
        week = date(40, 11, 30)
        observations = example_observations("us-distillate-weekly")
        observations["stocks"][week + timedelta(days=7 * 13)] = None
        _, _, outcomes = build(load_features("us-distillate-weekly"), observations, ["A"], [13, 26])
        self.assertFalse(outcomes[week]["13"]["held"])
        self.assertIn("no value", outcomes[week]["13"]["reason"])
        self.assertEqual(set(outcomes[week]["13"]), {"held", "reason"})
        self.assertTrue(outcomes[week]["26"]["held"])
        self.assertTrue(example("us-distillate-weekly")[2][week]["13"]["held"])

    def test_a_zero_norm_withholds_the_gap_with_its_reason(self):
        observations = {"stocks": {day: 0 for day in example_observations("us-distillate-weekly")["stocks"]}}
        _, states, _ = build(load_features("us-distillate-weekly"), observations, ["A"], [4])
        last = states[max(states)]
        self.assertIn("is zero", last["problem"])
        self.assertEqual(last["cause"], "gap")

    def test_a_state_with_a_problem_keeps_the_features_that_compute(self):
        """Partial values serve the core's paths and references (as the prototype's report read each feature), never
        matching: every matched feature that computes is kept, whatever its place in the matched order."""
        _, states, _ = example("us-copper-supply-monthly")
        self.assertEqual(set(states[date(35, 6, 1)]["values"]), {"S", "S3", "G"})  # a break withholds the state only
        early = states[date(14, 6, 1)]  # the stock norm needs five earlier years; supply growth needs fifteen months
        self.assertEqual((early["cause"], set(early["values"])), ("before_history", {"G"}))

    def test_causes_say_why_a_state_is_missing(self):
        _, states, _ = example("us-distillate-weekly")
        first = states[min(states)]
        self.assertEqual(first["cause"], "before_history")
        self.assertIn("before", first["problem"])
        missing = min(states) + timedelta(days=7 * 1500)  # the generator's missing week
        self.assertEqual((states[missing]["cause"], states[missing]["values"]), ("gap", {}))
        for name in EXAMPLES:
            for entry in example(name)[1].values():
                self.assertNotIn("BEFORE_HISTORY", entry["problem"] or "")
                self.assertEqual(entry["cause"] is None, entry["problem"] is None)


class Tables(unittest.TestCase):
    def test_tables_satisfy_the_contract(self):
        for name in EXAMPLES:
            definition, states, outcomes = example(name)
            values, _ = prepare(definition, example_observations(name))
            held = set().union(*[set(series) for series in values.values()])
            self.assertEqual(set(states), held, name)  # keyed by every held period
            self.assertEqual(set(outcomes), held, name)
            self.assertIs(check_states(states, MATCHED[name]), states)
            self.assertIs(check_outcomes(outcomes, HORIZONS[name], window=WINDOWS[name]), outcomes)

    def test_state_counts_equal_the_prototypes(self):
        for name, (count, since, through) in STATE_COUNTS.items():
            held = [p for p in full(example(name)[1]) if since is None or p >= since]
            self.assertEqual((len(held), held[-1]), (count, through), name)

    def test_availability_is_the_latest_rule_across_the_series_read(self):
        expected = {"us-distillate-weekly": (date(55, 11, 26), date(55, 12, 1)),
                    "us-copper-supply-monthly": (date(55, 9, 1), date(55, 9, 30) + timedelta(days=270)),
                    "us-copper-supply-annual": (date(55, 1, 1), date(56, 1, 31)),
                    "israel-cpi-fx-monthly": (date(55, 11, 1), date(55, 12, 15)),
                    "company-quarterly": (date(55, 10, 1), date(55, 12, 31) + timedelta(days=45))}
        for name, (period, day) in expected.items():
            states = example(name)[1]
            self.assertEqual(states[period]["available"], {"at": day, "precision": "day", "basis": BASIS}, name)
            ordered = [available_instant(states[p]["available"]) for p in sorted(states)]
            self.assertEqual(ordered, sorted(ordered), name)
        observations = example_observations("israel-cpi-fx-monthly")
        _, rate_only, _ = build(load_features("israel-cpi-fx-monthly"), observations, ["F"], [3])
        # matched on the rate alone, but the outcomes follow I (the CPI) too: the CPI's print on the 15th dates it
        self.assertEqual(rate_only[date(55, 11, 1)]["available"]["at"], date(55, 12, 15))
        raw = load_features("israel-cpi-fx-monthly")
        raw["outcomes"]["features"] = ["F"]
        _, rate_followed, _ = build(raw, observations, ["F"], [3])
        self.assertEqual(rate_followed[date(55, 11, 1)]["available"]["at"], date(55, 12, 1))  # the rate: a day after

    def test_a_followed_series_printed_later_dates_the_state(self):
        """The core counts an outcome at (c, h) as known when the state at c+h is, so a state is dated by the latest
        rule across the series it reads and every series the outcomes follow. The final review's probe: copper's mine
        output printed 400 days after its month, and followed."""
        raw = load_features("us-copper-supply-monthly")
        raw["series"][4]["availability"] = {"kind": "lag_days", "days": 400, "basis": "synthetic: printed late"}
        observations = example_observations("us-copper-supply-monthly")
        matched, target = MATCHED["us-copper-supply-monthly"], date(55, 9, 1)
        _, unfollowed, _ = build(raw, observations, matched, [3, 6, 12])
        self.assertEqual(unfollowed[target]["available"]["at"], date(56, 6, 26))  # not followed: the matched 270 days
        raw["outcomes"]["series"] = ["stocks", "mine"]
        _, states, outcomes = build(raw, observations, matched, [3, 6, 12])
        self.assertNotIn("mine", {sid for sid, _, _ in states[target]["inputs"]})  # matching never reads it
        self.assertIn(("mine", "value", target), outcomes[date(54, 9, 1)]["12"]["inputs"])  # the Sep yr 54 row
        self.assertEqual(states[target]["available"], {"at": date(56, 11, 3), "precision": "day", "basis": BASIS})
        ordered = [available_instant(states[p]["available"]) for p in sorted(states)]
        self.assertEqual(ordered, sorted(ordered))

    def test_publisher_figures_count_as_one_observation(self):
        """A printed 12-month change is one input observation per period read, though it measures twelve months."""
        definition, states, outcomes = example("israel-cpi-fx-monthly")
        t = date(45, 6, 1)
        back = MONTHS.shift
        self.assertEqual(states[t]["inputs"], frozenset({("cpi_yoy", "value", t), ("cpi_yoy", "value", back(t, -3)),
                                                         ("usd_ils", "mean", t), ("usd_ils", "mean", back(t, -12))}))
        self.assertEqual(span_of(definition, {"series": "cpi_yoy"}), 12)
        entry = outcomes[t]["12"]
        self.assertEqual(entry["inputs"], frozenset({("cpi_yoy", "value", t), ("cpi_yoy", "value", back(t, 12)),
                                                     ("usd_ils", "mean", back(t, -12)), ("usd_ils", "mean", t),
                                                     ("usd_ils", "mean", back(t, 12))}))

    def test_series_changes_are_forward_cumulative(self):
        """R3: value(c+h) / value(c) - 1, exact; held only when both are held and value(c) is not 0."""
        _, _, outcomes = example("us-copper-supply-monthly")
        stocks = example_observations("us-copper-supply-monthly")["stocks"]
        c = date(45, 9, 1)
        g = {h: outcomes[c][str(h)]["series_changes"]["stocks"] for h in (3, 6, 12)}
        for h, change in g.items():
            self.assertIsInstance(change, Fraction)
            self.assertEqual(change, Fraction(stocks[MONTHS.shift(c, h)]) / Fraction(stocks[c]) - 1)
        g3_later = outcomes[MONTHS.shift(c, 3)]["3"]["series_changes"]["stocks"]
        g6_later = outcomes[MONTHS.shift(c, 6)]["6"]["series_changes"]["stocks"]
        self.assertEqual(1 + g[6], (1 + g[3]) * (1 + g3_later))  # cumulative from c, never period by period
        self.assertEqual(1 + g[12], (1 + g[6]) * (1 + g6_later))
        raw = load_features("us-copper-supply-monthly")
        raw["outcomes"] = {"features": [], "series": ["stocks"]}
        observations = example_observations("us-copper-supply-monthly")
        observations["stocks"][c] = "0"
        observations["stocks"][MONTHS.shift(c, 30)] = None
        _, _, after = build(raw, observations, ["G"], [3, 6])
        self.assertFalse(after[c]["3"]["held"])
        self.assertIn("zero", after[c]["3"]["reason"])
        self.assertFalse(after[MONTHS.shift(c, 27)]["3"]["held"])
        self.assertIn("no value", after[MONTHS.shift(c, 27)]["3"]["reason"])
        self.assertTrue(after[MONTHS.shift(c, 27)]["6"]["held"])

    def test_measured_windows_follow_the_definitions(self):
        """R2: an outcome at h of a quantity with total span s measures min(1, h - s + 1) .. h, from the definition."""
        def series(sid, span):
            return {"id": sid, "adapter": "synthetic", "source_id": sid, "label": sid, "unit": "u", "span": span,
                    "frequency": "monthly", "aggregate": None, "use_scope": "open", "revisions": "none",
                    "availability": {"kind": "lag_days", "days": 30, "basis": "synthetic"}}

        def feature(fid, op, of, k=None):
            return {"id": fid, "words": fid, "op": op, "of": of, "k": k, "unit": "u"}

        raw = {"schema": "analogue-features-1.0", "definition_id": "synthetic-windows", "version": "1.0",
               "synthetic": True, "calendar": {"kind": "monthly", "week_ending": None, "seasonal": True},
               "series": [series("stock", 0), series("rate", 12), series("flow", 1)], "derived": [],
               "norm": {"kind": "same_season_trailing_mean", "years": 2},
               "features": [feature("L", "value", {"series": "stock"}), feature("R", "value", {"series": "rate"}),
                            feature("P", "pct_change", {"series": "flow"}, 12),
                            feature("N", "norm_gap_pct", {"series": "stock"}),
                            feature("M", "mean", {"series": "flow"}, 3)],
               "display": [], "outcomes": {"features": [], "series": []}, "breaks": []}
        months = [MONTHS.shift(date(11, 1, 1), i) for i in range(72)]
        observations = {sid: {m: str(100 + i + j) for i, m in enumerate(months)}
                        for j, sid in enumerate(("stock", "rate", "flow"))}
        cases = [({"features": ["L"], "series": []}, 0, (1, 3)), ({"features": ["R"], "series": []}, 12, (-8, 3)),
                 ({"features": ["P"], "series": []}, 13, (-9, 3)), ({"features": ["N"], "series": []}, 0, (1, 3)),
                 ({"features": [], "series": ["stock"]}, 0, (1, 3)), ({"features": ["M"], "series": []}, 3, (1, 3)),
                 ({"features": ["L", "R"], "series": ["stock"]}, None, (-8, 3))]
        for followed, span, (first, last) in cases:
            raw["outcomes"] = followed
            definition, _, outcomes = build(raw, observations, ["L"], [3])
            quantity = {"feature": followed["features"][0]} if followed["features"] else {"series": "stock"}
            if span is not None:
                self.assertEqual(span_of(definition, quantity), span, followed)
            entries = [by_h["3"] for by_h in outcomes.values() if by_h["3"]["held"]]
            self.assertTrue(entries, followed)
            for entry in entries:
                self.assertEqual(entry["measures"], {"first": first, "last": last}, followed)
        definition = read_definition(load_features("us-copper-supply-monthly"))
        self.assertEqual([span_of(definition, {"feature": f}) for f in ("S", "S3", "supply3", "G", "mine12")],
                         [0, 3, 3, 15, 13])
        measured = {h: {(e["measures"]["first"], e["measures"]["last"]) for e in by_h.values() if e["held"]}
                    for h, by_h in _by_horizon(example("israel-cpi-fx-monthly")[2]).items()}
        self.assertEqual(measured, {"3": {(-9, 3)}, "6": {(-6, 6)}, "12": {(0, 12)}})  # the wide-window control (R9)

    def test_use_scope_of_collects_every_series_read(self):
        """R4: the use scope of every series the states and the outcomes read, and of no other."""
        definition, states, outcomes = example("israel-cpi-fx-monthly")
        self.assertEqual(use_scope_of(definition, states, outcomes), frozenset({"open", "personal_research_use"}))
        observations = example_observations("israel-cpi-fx-monthly")
        raw = load_features("israel-cpi-fx-monthly")
        raw["outcomes"]["features"] = ["I"]
        self.assertEqual(use_scope_of(*build(raw, observations, ["I", "I3"], [3])), frozenset({"open"}))
        raw["outcomes"]["features"] = ["I", "F"]  # the states read the CPI only; the outcomes read the rate too
        self.assertEqual(use_scope_of(*build(raw, observations, ["I", "I3"], [3])),
                         frozenset({"open", "personal_research_use"}))
        raw = load_features("us-copper-supply-monthly")
        raw["series"][4]["use_scope"] = "personal_research_use"  # mine output: only the unmatched mine12 reads it
        self.assertEqual(use_scope_of(*build(raw, example_observations("us-copper-supply-monthly"),
                                             MATCHED["us-copper-supply-monthly"], [3])), frozenset({"open"}))

    def test_split_of_divides_the_gap_change_into_own_move_and_norm(self):
        definition = read_definition(load_features("us-distillate-weekly"))
        values, problems = prepare(definition, example_observations("us-distillate-weekly"))
        states = example("us-distillate-weekly")[1]
        t = date(55, 11, 26)
        split = split_of(definition, values, definition["display"][0], t)
        self.assertEqual((split["id"], split["held"]), ("C13_split", True))
        self.assertEqual(split["own"] + split["norm"], states[t]["values"]["C13"])
        early = split_of(definition, values, definition["display"][0], min(values["stocks"]))
        self.assertFalse(early["held"])
        self.assertTrue(early["reason"])

    def test_a_display_split_across_a_declared_break_is_withheld(self):
        """A split reads its gap at t and t - k, each with its norm: a gap-making break inside that reach withholds
        it, with the break's reason, as it withholds the state; a split wholly after the break is held."""
        observations = example_observations("us-distillate-weekly")
        for kind, withheld in (("coverage", True), ("regime", False)):
            raw = load_features("us-distillate-weekly")
            raw["breaks"].append({"period": "0050-01-07", "series": ["stocks"], "kind": kind,
                                  "source": "synthetic survey change", "note": "levels not comparable across it"})
            definition = read_definition(raw)
            values, problems = prepare(definition, observations)
            display = definition["display"][0]
            states, _ = build_tables(definition, values, problems, MATCHED["us-distillate-weekly"], [4])
            inside = split_of(definition, values, display, date(50, 2, 11))
            self.assertEqual(inside["held"], not withheld, kind)
            self.assertEqual(states[date(50, 2, 11)]["cause"], "break" if withheld else None)
            if withheld:
                self.assertEqual(set(inside), {"id", "held", "reason"})
                self.assertIn("coverage break of week ending 7 Jan yr 50", inside["reason"])
            after = split_of(definition, values, display, date(55, 11, 26))  # its reach starts in Aug yr 50
            self.assertTrue(after["held"], kind)
            self.assertEqual(after["own"] + after["norm"], states[date(55, 11, 26)]["values"]["C13"])

    def test_build_tables_refuses_what_it_cannot_follow(self):
        definition = read_definition(load_features("company-quarterly"))
        values, problems = prepare(definition, example_observations("company-quarterly"))
        for matched, horizons, words in ((["Z"], [1], "Z"), ([], [1], "matched"), (["G"], [0], "horizon"),
                                         (["G"], [], "horizon")):
            with self.assertRaises(CoreRefused) as caught:
                build_tables(definition, values, problems, matched, horizons)
            self.assertIn(words, str(caught.exception))


class SharedInputs(unittest.TestCase):
    def test_shared_inputs_are_exact_input_dates_never_calendar_proximity(self):
        states = example("us-distillate-weekly")[1]
        target = date(55, 11, 26)
        inputs = states[target]["inputs"]
        self.assertEqual(len(inputs), 18)  # t, t-4, t-13 and five reference weeks of each
        self.assertEqual({kind for _, kind, _ in inputs}, {"value"})
        same_week_a_year_back = FRIDAYS.season_references(target, 1)[0][1]
        self.assertTrue(states[same_week_a_year_back]["inputs"] & inputs)  # a reference week of the target
        self.assertEqual(states[date(20, 11, 27)]["inputs"] & inputs, frozenset())

    def test_the_prototypes_episodes_share_no_input_with_the_target(self):
        states = example("us-distillate-weekly")[1]
        target = states[date(55, 11, 26)]["inputs"]
        for day in (date(31, 12, 5), date(34, 1, 6), date(42, 11, 7), date(46, 12, 7), date(47, 11, 8)):
            self.assertIsNone(states[day]["problem"])
            self.assertEqual((len(states[day]["inputs"]), len(states[day]["inputs"] & target)), (18, 0), day)


class LateFollowedSeries(unittest.TestCase):
    def test_the_candidate_the_reference_row_and_the_same_month_anchor_wait_for_its_print(self):
        """A followed series printed later than the matched ones: the Israel example followed by forward changes in a
        SYNTHETIC CPI index (as decision 10), the index printed three months after the rate. The target's report
        waits for the index's print, and every held entry it shows (each episode's, each same-month anchor's and each
        reference row's) reads only figures printed by the target's own availability."""
        israel = israel_monthly()
        raw = load_features("israel-cpi-fx-monthly")
        rule = {"kind": "day_of_month_after", "months": 4, "day": 15, "basis": "synthetic: three months after the rate"}
        raw["series"].append({**raw["series"][0], "id": "cpi_index", "label": "CPI index (synthetic)", "unit": "index",
                              "span": 1, "availability": rule})
        raw["outcomes"] = {"features": [], "series": ["cpi_index"]}
        draft_raw = load_method("israel-cpi-fx-monthly")
        draft_raw["match"]["separation"] = 12
        draft_raw["followed"].update(horizons=[3, 6, 12], features=[], series=["cpi_index"],
                                     outcome_window={"first": 1, "last": 12}, summarised_horizons=[12],
                                     season_benchmark=True)
        draft = check(draft_raw)
        definition, states, outcomes = build(raw, {"cpi_yoy": israel["cpi_yoy"], "usd_ils": israel["usd_ils"],
                                                   "cpi_index": israel_cpi_index(israel["cpi_yoy"])},
                                             draft["matched"], [3, 6, 12])
        method = check(frozen(draft_raw, draft, spread(states, draft), "synthetic-late-index", date(55, 12, 1)))
        calendar, target, scope = calendar_of(definition), date(55, 11, 1), use_scope_of(definition, states, outcomes)

        def printed(period: date) -> date:
            return available_at(rule, "monthly", period)

        known = states[target]["available"]["at"]
        self.assertEqual(known, printed(target))  # 15 Mar yr 56, not the rate's 15 Dec yr 55
        rate_print = datetime(55, 12, 15, 23, 59, 59, 999999, tzinfo=timezone.utc)
        early = analyse(method, states, outcomes, calendar, target=target, asof=rate_print, use_scope=scope)
        self.assertEqual(early["result"]["verdict"], "target_not_available")
        found = analyse(method, states, outcomes, calendar, target=target, use_scope=scope)
        episodes = found["result"]["episodes"]
        self.assertTrue(episodes)
        read = [(date.fromisoformat(item["period"]), int(h)) for item in episodes
                for h, shown in item["subsequent"].items() if shown["held"]]
        anchors = [(date.fromisoformat(a), int(h)) for item in episodes for h, cell in item["same_month"].items()
                   for a in cell["anchors"]]
        rows = [(date.fromisoformat(p), h) for part in found["references"].values() for p in part["periods"]
                for h in (3, 6, 12) if calendar.shift(date.fromisoformat(p), h) <= target]
        self.assertTrue(read and anchors and rows)
        self.assertIn(target, [calendar.shift(p, h) for p, h in rows + anchors])  # entries that end at the target
        for period, h in read + anchors + rows:
            self.assertLessEqual(printed(calendar.shift(period, h)), known, (period, h))


def _by_horizon(outcomes: dict) -> dict:
    out = {}
    for period, by_h in outcomes.items():
        for h, entry in by_h.items():
            out.setdefault(h, {})[period] = entry
    return out


if __name__ == "__main__":
    unittest.main()
