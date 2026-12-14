import unittest
from datetime import date, datetime, timezone
from fractions import Fraction

from second_order.analogue_core_contract import (
    Calendar, CoreRefused, available_instant, check_outcomes, check_states)
from analogue_core_world import TickCalendar

AVAIL = {"at": date(2030, 2, 1), "precision": "month", "basis": "printed"}


def state(period=date(2030, 1, 1), **over):
    entry = {"values": {"f": Fraction(1)}, "problem": None, "cause": None,
             "inputs": frozenset({("x", "value", period)}), "available": dict(AVAIL)}
    entry.update(over)
    return {period: entry}


def held(first=1, last=3, **over):
    """A held entry at the default horizon 3: its measured window ends at the horizon (final review, ruling 3c)."""
    entry = {"held": True, "levels": {"f": Fraction(1)}, "changes": {"f": Fraction(1, 2)},
             "series_changes": {"s": Fraction(1, 3)}, "inputs": frozenset(),
             "measures": {"first": first, "last": last}}
    entry.update(over)
    return entry


def outcomes(entry, period=date(2030, 1, 1), h=3):
    return {period: {str(h): entry}}


class ContractTest(unittest.TestCase):
    def refused(self, call, status):
        with self.assertRaises(CoreRefused) as caught:
            call()
        self.assertEqual(caught.exception.status, status)
        return str(caught.exception)

    def test_an_input_after_the_state_period_is_refused(self):
        late = state(inputs=frozenset({("x", "value", date(2030, 2, 1))}))
        message = self.refused(lambda: check_states(late, ["f"]), 422)
        self.assertIn("2030-02-01", message)
        self.assertEqual(check_states(state(), ["f"]), state())

    def test_a_full_state_must_carry_every_matched_feature(self):
        self.refused(lambda: check_states(state(), ["f", "g"]), 422)
        partial = state(values={}, problem="gap", cause="gap")
        self.assertIn(date(2030, 1, 1), check_states(partial, ["f"]))

    def test_a_problem_needs_a_known_cause(self):
        for cause in ("before_history", "gap", "break"):
            check_states(state(problem="p", cause=cause, values={}), ["f"])
        self.refused(lambda: check_states(state(problem="p", cause="other"), ["f"]), 422)
        self.refused(lambda: check_states(state(problem="p", cause=None), ["f"]), 422)
        self.refused(lambda: check_states(state(problem=None, cause="gap"), ["f"]), 422)

    def test_naive_instants_are_refused_and_months_end_late(self):
        month = available_instant({"at": date(2026, 5, 1), "precision": "month", "basis": "b"})
        self.assertEqual(month.isoformat(), "2026-05-31T23:59:59.999999+00:00")
        day = available_instant({"at": date(2026, 5, 14), "precision": "day", "basis": "b"})
        self.assertEqual(day.isoformat(), "2026-05-14T23:59:59.999999+00:00")
        self.refused(lambda: available_instant(
            {"at": datetime(2026, 5, 14, 9), "precision": "instant", "basis": "b"}), 422)
        aware = datetime(2026, 5, 14, 9, tzinfo=timezone.utc)
        self.assertEqual(available_instant({"at": aware, "precision": "rule", "basis": "b"}), aware)
        self.refused(lambda: available_instant({"at": aware, "precision": "hour", "basis": "b"}), 422)

    def test_values_are_fractions_never_floats(self):
        self.refused(lambda: check_states(state(values={"f": 1.5}), ["f"]), 422)
        self.refused(lambda: check_outcomes(outcomes(held(levels={"f": 0.5})), [3]), 422)

    def test_outcome_entries_are_held_or_give_a_reason(self):
        ok = outcomes({"held": False, "reason": "not yet printed"})
        self.assertEqual(check_outcomes(ok, [3]), ok)
        self.assertEqual(check_outcomes(outcomes(held()), [3]), outcomes(held()))
        self.refused(lambda: check_outcomes(outcomes({"held": False}), [3]), 422)
        self.refused(lambda: check_outcomes(outcomes(held(), h=6), [3]), 422)
        self.refused(lambda: check_outcomes(outcomes({"held": 1}), [3]), 422)

    def test_outcome_context_is_accepted_and_typed(self):
        ok = outcomes(held(context={"rate": Fraction(1, 4), "split": "new since"}))
        self.assertEqual(check_outcomes(ok, [3]), ok)
        self.refused(lambda: check_outcomes(outcomes(held(context={"rate": 0.25})), [3]), 422)

    def test_a_held_outcome_must_state_what_it_measures(self):
        missing = held()
        del missing["measures"]
        self.refused(lambda: check_outcomes(outcomes(missing), [3]), 422)
        self.refused(lambda: check_outcomes(outcomes(held(first=5, last=2)), [3]), 422)

    def test_outcomes_measuring_outside_the_declared_window_are_refused(self):
        wide = outcomes(held(first=-11, last=12), h=12)
        message = self.refused(lambda: check_outcomes(wide, [12], {"first": 1, "last": 12}), 409)
        for text in ("2030-01-01", "12", "-11..12", "1..12"):
            self.assertIn(text, message)
        same = outcomes(held(first=1, last=12), h=12)
        self.assertEqual(check_outcomes(same, [12], {"first": 1, "last": 12}), same)
        self.assertEqual(check_outcomes(wide, [12], {"first": -11, "last": 12}), wide)
        # without a window only the shape is checked
        self.assertEqual(check_outcomes(wide, [12]), wide)

    def test_a_state_lacking_a_key_of_its_shape_is_refused(self):
        """3a: a hand-built table reaches the core with no reader in between; a missing key is refused, never a
        KeyError later in matching, the path or calibration."""
        for key in ("values", "problem", "cause", "inputs", "available"):
            lacking = state()
            del lacking[date(2030, 1, 1)][key]
            message = self.refused(lambda: check_states(lacking, ["f"]), 422)
            self.assertIn("2030-01-01", message)
            self.assertIn(key, message)

    def test_period_keys_are_dates_never_datetimes_or_text(self):
        """3b: every period key of the states and the outcomes is a date, not a datetime; the refusal names it."""
        entry = state()[date(2030, 1, 1)]
        for key in ("2030-01-01", datetime(2030, 1, 1), 20300101):
            message = self.refused(lambda: check_states({key: entry}, ["f"]), 422)
            self.assertIn(repr(key), message)
            message = self.refused(lambda: check_outcomes({key: {"3": held()}}, [3]), 422)
            self.assertIn(repr(key), message)

    def test_measures_are_whole_periods_ending_at_the_horizon(self):
        """3c: first and last are ints, never bools, and last is the entry's own horizon (R2 always gives last = h)."""
        for first, last, h in ((True, 3, 3), (1, True, 1), (1, 2, 3), (1, 12, 3), (-9, 12, 3), ("1", 3, 3)):
            self.refused(lambda: check_outcomes(outcomes(held(first=first, last=last), h=h), [h]), 422)
        for first, last, h in ((1, 3, 3), (-9, 3, 3), (0, 12, 12)):
            ok = outcomes(held(first=first, last=last), h=h)
            self.assertEqual(check_outcomes(ok, [h]), ok)

    def test_inputs_are_series_figure_period_triples(self):
        """3d: a held outcome's inputs are checked as a state's are: a frozenset of (str, str, date) tuples."""
        when = date(2030, 4, 1)
        for bad in (frozenset({("x", "value")}), frozenset({("x", "value", "2030-04-01")}), frozenset({"x"}),
                    frozenset({(1, "value", when)}), frozenset({("x", None, when)}),
                    frozenset({("x", "value", datetime(2030, 4, 1))}), {("x", "value", when)}):
            self.refused(lambda: check_outcomes(outcomes(held(inputs=bad)), [3]), 422)
        good = outcomes(held(inputs=frozenset({("x", "value", when)})))
        self.assertEqual(check_outcomes(good, [3]), good)
        for bad in (frozenset({(1, "value", date(2030, 1, 1))}), frozenset({("x", "value", datetime(2030, 1, 1))})):
            self.refused(lambda: check_states(state(inputs=bad), ["f"]), 422)

    def test_held_entries_carry_the_followed_ids(self):
        """3e: given the followed ids, a held entry's levels and changes are keyed by the followed features and its
        series changes by the followed series; otherwise every summary would be silently empty."""
        given = {"features": ["f"], "series": ["s"]}
        entry = outcomes(held())
        self.assertEqual(check_outcomes(entry, [3], followed=given), entry)
        self.assertEqual(check_outcomes(entry, [3]), entry)  # without followed ids only the shape is checked
        not_held = outcomes({"held": False, "reason": "not yet printed"})
        self.assertEqual(check_outcomes(not_held, [3], followed=given), not_held)
        for followed, field in (({"features": ["g"], "series": ["s"]}, "levels"),
                                ({"features": ["f", "g"], "series": ["s"]}, "levels"),
                                ({"features": ["f"], "series": []}, "series_changes"),
                                ({"features": ["f"], "series": ["t"]}, "series_changes")):
            message = self.refused(lambda: check_outcomes(entry, [3], followed=followed), 422)
            self.assertIn(field, message)
            self.assertIn("2030-01-01", message)
        message = self.refused(lambda: check_outcomes(outcomes(held(changes={"g": Fraction(1)})), [3],
                                                      followed=given), 422)
        self.assertIn("changes", message)

    def test_tick_calendar_satisfies_the_protocol(self):
        tick = TickCalendar()
        self.assertIsInstance(tick, Calendar)
        self.assertIsNone(tick.cycle)
        self.assertIsNone(tick.season_distance(date(2000, 1, 11), date(2000, 3, 1)))
        self.assertEqual(tick.shift(date(2000, 1, 1), 2), date(2000, 1, 21))
        self.assertEqual(tick.steps(date(2000, 1, 1), date(2000, 1, 21)), 2)


if __name__ == "__main__":
    unittest.main()
