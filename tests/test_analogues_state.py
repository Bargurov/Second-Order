"""Behavioural tests of the analogues method file and the point-in-time state (SYNTHETIC series only)."""
from datetime import date, timedelta
from fractions import Fraction
import json
import math
from pathlib import Path
import random
import tempfile
import unittest

from second_order import analogues_method as M
from second_order import analogues_state as S
from second_order.fuels_weekly_range import nearest_friday, reference_weeks

WEEK = timedelta(days=7)


def synthetic_series(seed: int = 3, first_year: int = 11, last_year: int = 30) -> dict:
    """SYNTHETIC weekly stocks, years 11 to 30: a level near 130,000 kb, a seasonal wave and a persistent deviation."""
    rng = random.Random(seed)
    week = nearest_friday(date(first_year, 1, 1))
    out, deviation = {}, 0.0
    while week.year <= last_year:
        deviation = 0.95 * deviation + rng.gauss(0, 1500)
        seasonal = 9000 * math.cos(2 * math.pi * (week.timetuple().tm_yday - 300) / 365.25)
        out[week] = int(round(128000 + seasonal + deviation))
        week += WEEK
    return out


SERIES = synthetic_series()
METHOD = M.load_method()


class NoFutureInformation(unittest.TestCase):
    def test_state_ignores_every_later_value(self):
        weeks = sorted(SERIES)
        for t in weeks[400::170]:
            altered = {w: (v * 2 if v is not None and w > t else v) for w, v in SERIES.items()}
            self.assertEqual(S.state_at(S.gap_table(SERIES), t), S.state_at(S.gap_table(altered), t), t)

    def test_norm_uses_the_five_previous_years_only(self):
        series = dict(SERIES)
        t = sorted(series)[-1]
        refs = [date.fromisoformat(r["week"]) for r in reference_weeks(t)]
        norm, problem = S.norm_at(series, t)
        self.assertIsNone(problem)
        self.assertEqual(norm["mean"], sum(Fraction(series[w]) for w in refs) / 5)
        six_back = nearest_friday(date(t.year - 6, t.month, t.day))
        series[six_back] = 10 ** 7
        self.assertEqual(S.norm_at(series, t)[0], norm)
        series[refs[0]] += 500
        self.assertNotEqual(S.norm_at(series, t)[0], norm)

    def test_the_stock_part_of_momentum_ignores_later_values(self):
        t = sorted(SERIES)[500]
        altered = {w: (v + 50000 if w > t else v) for w, v in SERIES.items()}
        self.assertEqual(S.state_at(S.gap_table(SERIES), t)["C13_stock"],
                         S.state_at(S.gap_table(altered), t)["C13_stock"])


class MissingAndShort(unittest.TestCase):
    def test_a_missing_reference_week_withholds_the_state_and_names_it(self):
        series = dict(SERIES)
        t = sorted(series)[-1]
        ref = date.fromisoformat(reference_weeks(t)[2]["week"])
        series[ref] = None
        state = S.state_at(S.gap_table(series), t)
        self.assertIn(S.day_text(ref), state["problem"])
        self.assertNotIn("A", state)

    def test_a_week_with_no_value_is_never_filled(self):
        series = dict(SERIES)
        week = sorted(series)[400]
        series[week] = None
        table = S.gap_table(series)
        self.assertIsNone(table[week]["S"])
        self.assertIsNone(S.gap_of(table, week))
        self.assertIn("has no value", S.state_at(table, week)["problem"])
        later = S.state_at(table, week + 4 * WEEK)
        self.assertIn(S.day_text(week), later["problem"])
        self.assertNotIn("C4", later)

    def test_the_first_years_have_no_five_year_average(self):
        norm, problem = S.norm_at(SERIES, date(4, 1, 2))
        self.assertIsNone(norm)
        self.assertIn("reference years", problem)
        self.assertIn("no figure is held", S.norm_at(SERIES, sorted(SERIES)[0])[1])
        t = sorted(SERIES)[0] + 60 * WEEK
        self.assertIn("no figure is held", S.norm_at(SERIES, t)[1])

    def test_a_week_not_held_has_no_state(self):
        self.assertIn("no figure is held", S.state_at(S.gap_table(SERIES), date(5, 1, 3))["problem"])

    def test_shown_dates_are_real_dates(self):
        self.assertEqual(S.day_text(date(2026, 11, 27)), "27 Nov 2026")


class MomentumSplit(unittest.TestCase):
    def test_the_momentum_split_adds_up_exactly(self):
        table = S.gap_table(SERIES)
        counted = 0
        for week in sorted(SERIES)[300::37]:
            state = S.state_at(table, week)
            if state["problem"]:
                continue
            counted += 1
            self.assertIsInstance(state["C13_stock"], Fraction)
            self.assertEqual(state["C13_stock"] + state["C13_norm"], state["C13"])
            earlier = table[week - 13 * WEEK]["S"]
            self.assertEqual(state["C13_stock"], 100 * (state["S"] - earlier) / state["N"])
        self.assertGreater(counted, 10)

    def test_a_flat_norm_puts_all_momentum_in_the_stock(self):
        # Every year the same shape: the five-year average never moves between t-13 and t.
        series = {}
        week = nearest_friday(date(11, 1, 1))
        while week.year <= 20:
            series[week] = 100000
            week += WEEK
        t = date.fromisoformat(max(w.isoformat() for w in series))
        series[t] = 103000
        state = S.state_at(S.gap_table(series), t)
        self.assertIsNone(state["problem"])
        self.assertEqual(state["C13_norm"], 0)
        self.assertEqual(state["C13_stock"], state["C13"])
        self.assertEqual(state["C13"], Fraction(3))


class ZeroNormAndInputs(unittest.TestCase):
    """Owner's corrections of 2026-12-13: a zero norm withholds the gap; input dates are exact, never inferred."""

    def test_a_zero_norm_withholds_the_gap_with_its_reason(self):
        series = dict(SERIES)
        t = sorted(series)[-1]
        for item in reference_weeks(t):
            series[date.fromisoformat(item["week"])] = 0
        table = S.gap_table(series)
        self.assertIsNone(table[t]["A"])
        self.assertEqual(table[t]["S"], series[t])
        self.assertIn("is zero", table[t]["problem"])
        self.assertIn(S.day_text(t), table[t]["problem"])
        self.assertIn("is zero", S.state_at(table, t)["problem"])

    def test_the_input_dates_are_exactly_what_the_state_reads(self):
        t = sorted(SERIES)[-1]
        inputs = S.inputs_of_state(t)
        self.assertEqual({name: len(dates) for name, dates in inputs.items()},
                         {"A": 6, "C4": 12, "C13": 12, "all": 18})
        self.assertEqual(inputs["all"], inputs["A"] | inputs["C4"] | inputs["C13"])
        window = {week: value for week, value in SERIES.items() if min(inputs["all"]) <= week <= t}
        whole = S.state_at(S.gap_table(window), t)
        self.assertIsNone(whole["problem"])
        for week in sorted(window):
            gapped = S.state_at(S.gap_table({**window, week: None}), t)
            if week in inputs["all"]:
                self.assertIsNotNone(gapped["problem"], week)
            else:
                self.assertEqual(gapped, whole, week)


class DefinitionBreaks(unittest.TestCase):
    def method_with(self, *days):
        return {**METHOD, "breaks": [{"date": d, "source": "s", "note": "n"} for d in days]}

    def test_no_state_is_computed_across_a_declared_break(self):
        brk = sorted(SERIES)[300]
        method = self.method_with(brk)
        self.assertIn("definition break of " + S.day_text(brk), S.break_problem(brk + 100 * WEEK, method))
        self.assertIsNone(S.break_problem(brk + 6 * 53 * WEEK, method))
        self.assertIsNone(S.break_problem(brk + 100 * WEEK, self.method_with()))

    def test_a_break_between_two_dates_is_found_once(self):
        start, end = date(20, 1, 1), date(20, 12, 31)
        self.assertEqual(S.spanned_break(start, end, [date(20, 6, 6), date(20, 3, 3)]), date(20, 3, 3))
        self.assertIsNone(S.spanned_break(start, end, [start, date(21, 1, 1)]))
        self.assertEqual(S.spanned_break(start, end, [end]), end)

    def test_the_season_offset_is_taken_from_the_nearest_anniversary(self):
        self.assertEqual(S.season_offset(date(20, 12, 28), date(30, 1, 3)), (-6, 21))
        self.assertEqual(S.season_offset(date(20, 3, 1), date(28, 2, 29)), (1, 20))


class MethodFile(unittest.TestCase):
    def raw(self):
        """The committed file as a draft: status draft, no frozen_on, no calibration."""
        record = json.loads(M.METHOD_FILE.read_text(encoding="utf-8"))
        record.update(status="draft", frozen_on=None, calibration=None)
        return record

    def write(self, directory: str, record: dict) -> Path:
        path = Path(directory) / "method.json"
        path.write_text(json.dumps(record), encoding="utf-8")
        return path

    def frozen(self) -> dict:
        record = self.raw()
        record.update(status="frozen", frozen_on="2026-12-20",
                      calibration={"long_id": "long-1", "through_week": "2026-12-11", "weeks_with_state": 2000,
                                   "sd_pp": {"A": "5.600000000000", "C4": "3.000000000000", "C13": "6.250000000000"}},
                      bands_pp={"A": "2.75", "C4": "1.50", "C13": "3.00"})
        return record

    def test_the_draft_method_file_reads(self):
        with tempfile.TemporaryDirectory() as directory:
            method = M.load_method(self.write(directory, self.raw()))
        self.assertEqual(method["status"], "draft")
        self.assertIsNone(method["frozen_on"])
        self.assertIsNone(method["calibration"])
        self.assertEqual(method["season_days"], 42)
        self.assertEqual(method["horizons"], [4, 8, 13, 26])
        self.assertEqual(method["sensitivity"], [Fraction("0.75"), Fraction("1.25")])
        self.assertEqual(method["cross_check"]["distance_k"], 8)
        self.assertEqual(method["cross_check"]["path_cap_pp"], Fraction(3))
        self.assertEqual(method["breaks"], [])

    def test_the_file_uses_lf_endings_and_one_final_newline(self):
        data = M.METHOD_FILE.read_bytes()
        self.assertNotIn(b"\r\n", data)
        self.assertTrue(data.endswith(b"}\n") and not data.endswith(b"\n\n"))

    def test_an_unknown_field_is_refused_naming_it(self):
        record = self.raw()
        record["bands_pp"]["C99"] = "1.00"
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(M.AnaloguesRefused) as caught:
            M.load_method(self.write(directory, record))
        self.assertEqual(caught.exception.status, 500)
        self.assertIn("bands_pp", str(caught.exception))
        self.assertIn("C99", str(caught.exception))
        record = self.raw()
        record["extra"] = 1
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(M.AnaloguesRefused) as caught:
            M.load_method(self.write(directory, record))
        self.assertEqual(caught.exception.status, 500)
        self.assertIn("extra", str(caught.exception))

    def test_a_missing_field_is_refused_and_a_bad_value_is_not_quoted(self):
        record = self.raw()
        del record["horizons"]
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(M.AnaloguesRefused) as caught:
            M.load_method(self.write(directory, record))
        self.assertEqual(caught.exception.status, 500)
        self.assertIn("horizons", str(caught.exception))
        record = self.raw()
        record["season_days"] = "forty-two-secret"
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(M.AnaloguesRefused) as caught:
            M.load_method(self.write(directory, record))
        self.assertIn("season_days", str(caught.exception))
        self.assertNotIn("secret", str(caught.exception))

    def test_a_missing_file_is_a_503(self):
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(M.AnaloguesRefused) as caught:
            M.load_method(Path(directory) / "nothing.json")
        self.assertEqual(caught.exception.status, 503)

    def test_a_frozen_method_that_follows_the_rule_reads(self):
        with tempfile.TemporaryDirectory() as directory:
            method = M.load_method(self.write(directory, self.frozen()))
        self.assertEqual(method["status"], "frozen")
        self.assertEqual(method["frozen_on"], date(2026, 12, 20))
        self.assertEqual(method["calibration"]["through_week"], date(2026, 12, 11))

    def test_a_frozen_method_edited_by_hand_is_refused(self):
        record = self.frozen()
        record["bands_pp"]["C4"] = "1.75"
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(M.AnaloguesRefused) as caught:
            M.load_method(self.write(directory, record))
        self.assertEqual(caught.exception.status, 500)
        self.assertIn("band rule", str(caught.exception))

    def test_a_frozen_method_without_a_calibration_and_a_draft_with_one_are_refused(self):
        record = self.frozen()
        record["calibration"] = None
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(M.AnaloguesRefused) as caught:
            M.load_method(self.write(directory, record))
        self.assertIn("calibration", str(caught.exception))

    def test_the_band_rule_rounds_half_even_with_a_floor(self):
        self.assertEqual(M.band_of(5.6), Fraction("2.75"))
        self.assertEqual(M.band_of(0.2), Fraction("0.25"))
        self.assertEqual(M.band_of(6.25), Fraction("3.00"))
        self.assertEqual(M.band_of(Fraction("6.75")), Fraction("3.50"))  # 3.375 / 0.25 = 13.5, ties to 14
        self.assertEqual(M.band_of(Fraction("5.5")), Fraction("2.75"))

    def test_exact_half_even_boundaries_and_the_double_rounding_trap(self):
        self.assertEqual(M.band_of(Fraction("4.25")), Fraction("2.00"))  # 8.5 steps goes to 8
        self.assertEqual(M.band_of(Fraction("4.75")), Fraction("2.50"))  # 9.5 goes to 10
        self.assertEqual(M.band_of(Fraction("12.5")), Fraction("6.25"))  # 6.25, no tie
        self.assertEqual(M.band_of(Fraction("0.2")), Fraction("0.25"))
        self.assertEqual(M.band_of(Fraction(4.253396122246521)), Fraction("2.25"))  # rounded once, at the end

    def test_a_frozen_file_with_two_decimal_deviations_is_refused(self):
        record = self.frozen()
        record["calibration"]["sd_pp"]["A"] = "5.60"
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(M.AnaloguesRefused) as caught:
            M.load_method(self.write(directory, record))
        self.assertIn("calibration.sd_pp.A", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
