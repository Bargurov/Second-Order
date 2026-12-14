"""Behavioural tests of the analogue matching and the report (SYNTHETIC histories and a frozen TEST method only).

The test method is the committed file's fields with the prototype's bands 3.00 / 1.50 / 3.00, built in a temporary
folder and read through the strict reader. No real data is read here.
"""
import ast
from datetime import date, timedelta
from fractions import Fraction
import json
from pathlib import Path
import tempfile
import unittest

from second_order import analogues_match as M
from second_order import analogues_method as AM
from second_order import analogues_report as R
from second_order import analogues_state as S
from second_order.fuels_weekly_range import nearest_friday
from tests import analogues_world as W

WEEK = timedelta(days=7)
ROOT = Path(__file__).resolve().parent.parent
_FOLDER = tempfile.TemporaryDirectory()


def test_method(status="frozen", **changes) -> dict:
    raw = json.loads((ROOT / "content" / "analogues" / "method-wdistus1-0.1.json").read_text(encoding="utf-8"))
    raw["bands_pp"] = {"A": "3.00", "C4": "1.50", "C13": "3.00"}
    raw["calibration"]["sd_pp"] = {"A": "6.000000000000", "C4": "3.000000000000", "C13": "6.000000000000"}
    raw.update(changes)
    path = Path(_FOLDER.name) / f"method-{len(list(Path(_FOLDER.name).iterdir()))}.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return AM.load_method(path)


METHOD = test_method()
LONG = {seed: W.synthetic_history(seed=seed) for seed in (1, 7, 8)}


def report(seed=8, history=None, target=None, method=None, **kwargs):
    history = LONG[seed] if history is None else history
    target = max(history) if target is None else target
    return R.analyse(history, target, METHOD if method is None else method, W.describe(history, seed, "test"), **kwargs)


def item(week, key, offset=0, year=None):
    return {"week": week, "key": Fraction(key), "offset": offset, "season_year": year or week.year, "binding": "A"}


class NoFutureInformation(unittest.TestCase):
    def test_report_ignores_everything_after_the_target(self):
        history = LONG[8]
        t0 = sorted(history)[-160]
        altered = {w: (v + 40000 if v is not None and w > t0 else v) for w, v in history.items()}
        first = json.dumps(report(history=history, target=t0), sort_keys=True)
        self.assertEqual(first, json.dumps(report(history=altered, target=t0), sort_keys=True))

    def test_every_candidate_has_its_whole_window_before_the_target(self):
        r = report()
        target = date.fromisoformat(r["target"]["week"])
        for episode in r["result"]["episodes"]:
            week = date.fromisoformat(episode["week"])
            self.assertLessEqual(week + 26 * WEEK, target)
            self.assertTrue(all(h["held"] for h in episode["subsequent"].values()))


class MissingAndShort(unittest.TestCase):
    def test_a_missing_reference_week_withholds_the_target_state(self):
        history = dict(LONG[8])
        t = sorted(history)[-1]
        ref = nearest_friday(date(t.year - 3, t.month, t.day))
        history[ref] = None
        r = report(history=history, target=t)
        self.assertEqual(r["result"]["verdict"], "target_not_computable")
        self.assertEqual(r["result"]["episodes"], [])

    def test_a_missing_week_after_an_episode_reads_not_held(self):
        history = dict(LONG[8])
        week = sorted(history)[-300]
        history[week + 8 * WEEK] = None
        followed = R.subsequent(S.gap_table(history), week, (4, 8, 13))
        self.assertTrue(followed["4"]["held"])
        self.assertEqual(followed["8"], {"week": (week + 8 * WEEK).isoformat(), "held": False,
                                         "reason": f"the week ending {S.day_text(week + 8 * WEEK)} has no value"})
        self.assertTrue(followed["13"]["held"])

    def test_the_target_state_is_the_same_in_the_short_and_the_long_history(self):
        short = W.short_history(LONG[8])
        self.assertEqual(report(history=short)["target"]["state"], report()["target"]["state"])

    def test_the_short_history_is_too_short(self):
        short = W.short_history(LONG[8])
        self.assertEqual(len(short), 313)
        r = report(history=short)
        self.assertEqual(r["result"]["verdict"], "history_too_short")
        self.assertEqual(r["pool"]["count"], 0)
        self.assertEqual(r["result"]["episodes"], [])
        self.assertIn("too short", r["result"]["words"])


class Episodes(unittest.TestCase):
    def test_consecutive_weeks_form_one_episode_kept_by_its_closest_week(self):
        start = date(30, 11, 2)
        run = [item(start + k * WEEK, key) for k, key in enumerate(("0.9", "0.4", "0.6", "0.8", "0.5"))]
        other = [item(start + 52 * WEEK, "0.7")]
        kept, set_aside = M.episodes_from(run + other, METHOD)
        self.assertEqual([k["week"] for k in kept], [start + WEEK, start + 52 * WEEK])
        self.assertEqual(kept[0]["run"], {"first": start, "last": start + 4 * WEEK, "weeks": 5})
        self.assertEqual(set_aside, [])

    def test_runs_closer_than_the_longest_horizon_are_set_aside(self):
        start = date(30, 11, 2)
        kept, set_aside = M.episodes_from([item(start, "0.3"), item(start + 10 * WEEK, "0.2")], METHOD)
        self.assertEqual([k["week"] for k in kept], [start + 10 * WEEK])
        self.assertEqual(set_aside[0]["week"], start)
        self.assertEqual(set_aside[0]["overlaps"], start + 10 * WEEK)

    def test_the_band_edge_is_exact_and_inclusive(self):
        target = {"A": Fraction(-5), "C4": Fraction(1), "C13": Fraction(2)}
        on_edge = {"week": date(30, 11, 2), "A": Fraction(-2), "C4": Fraction(1), "C13": Fraction(2), "offset": 0,
                   "season_year": 30}
        just_out = {**on_edge, "week": date(31, 11, 1), "A": Fraction(-2) + Fraction(1, 10 ** 9), "season_year": 31}
        found, _, qualifying = M.band_rule([on_edge, just_out], target, METHOD["bands_pp"], METHOD)
        self.assertEqual([f["week"] for f in found], [on_edge["week"]])
        self.assertEqual(qualifying, 1)

    def test_season_offset_wraps_the_year_end(self):
        self.assertEqual(S.season_offset(date(31, 1, 3), date(55, 12, 27)), (7, 30))
        self.assertEqual(S.season_offset(date(30, 12, 20), date(55, 1, 3)), (-14, 31))


class Verdicts(unittest.TestCase):
    def test_the_tiers_follow_the_predeclared_minimums(self):
        self.assertEqual(M.verdict_of(6, 9, METHOD), "history_too_short")
        self.assertEqual(M.verdict_of(0, 10, METHOD), "no_match")
        self.assertEqual(M.verdict_of(4, 39, METHOD), "isolated_parallels")
        self.assertEqual(M.verdict_of(5, 39, METHOD), "analogue_set")

    def test_no_match_names_the_nearest_week_and_what_excluded_it(self):
        r = report(seed=1)
        self.assertEqual(r["result"]["verdict"], "no_match")
        nearest = r["result"]["nearest"]
        self.assertTrue(nearest["missed"])
        self.assertIn(nearest["label"], r["result"]["words"])
        self.assertIsNone(r["result"]["summary"])

    def test_isolated_parallels_are_listed_without_a_summary(self):
        r = report(seed=7)
        self.assertEqual(r["result"]["verdict"], "isolated_parallels")
        self.assertTrue(1 <= len(r["result"]["episodes"]) <= 4)
        self.assertIsNone(r["result"]["summary"])

    def test_an_analogue_set_shows_every_episode_beside_every_year_at_the_season(self):
        r = report(seed=8)
        result = r["result"]
        self.assertEqual(result["verdict"], "analogue_set")
        count = len(result["episodes"])
        self.assertGreaterEqual(count, 5)
        for h in ("4", "8", "13", "26"):
            self.assertEqual(result["summary"][h]["n"], count)
            self.assertEqual(len(result["summary"][h]["values"]), count)
            self.assertIn("median", result["summary"][h])
        self.assertEqual(r["references"]["season"]["years"], r["pool"]["years"])
        weeks = [date.fromisoformat(e["week"]) for e in result["episodes"]]
        self.assertTrue(all((b - a).days >= 26 * 7 for a, b in zip(weeks, weeks[1:])))
        self.assertEqual(weeks, sorted(weeks))

    def test_every_episode_says_what_differs_and_the_report_lists_what_was_not_compared(self):
        r = report(seed=8)
        self.assertEqual(r["method"], "historical-analogues-0.1")
        for episode in r["result"]["episodes"]:
            self.assertTrue(any("five-year average" in line for line in episode["differences"]))
            self.assertEqual(set(episode["gaps"]), {"A", "C4", "C13"})
        self.assertIn("weather", r["not_compared"])
        self.assertTrue(any(line.startswith("Not compared:") for line in r["lines"]))


class ReferencesAndStability(unittest.TestCase):
    def test_the_level_only_reference_matches_on_the_level_gap_alone(self):
        r = report(seed=8)
        level_years = set(r["references"]["level"]["years"])
        self.assertTrue({e["season_year"] for e in r["result"]["episodes"]} <= level_years)
        self.assertGreater(len(level_years), len(r["result"]["episodes"]))
        target_gap = Fraction(r["target"]["state"]["A"])
        for row in r["references"]["level"]["paths"]:
            at_zero = dict((k, v) for k, v in row["path"])[0]
            self.assertLessEqual(abs(Fraction(at_zero) - target_gap), Fraction("3.0") + Fraction("0.01"))

    def test_core_episodes_are_those_still_found_with_narrower_bands(self):
        r = report(seed=8)
        stability = r["result"]["stability"]
        self.assertNotIn("unstable", stability)
        self.assertEqual(set(stability["core"]), set(stability["base"]) & set(stability["x0.75"]["years"]))
        for episode in r["result"]["episodes"]:
            self.assertEqual(episode["core"], episode["season_year"] in stability["core"])


class DefinitionBreaks(unittest.TestCase):
    def test_no_state_or_horizon_is_computed_across_a_declared_break(self):
        history = LONG[8]
        brk = sorted(history)[1200]
        method = {**METHOD, "breaks": [{"date": brk, "source": "test", "note": "test"}]}
        r = report(history=history, method=method)
        for episode in r["result"]["episodes"]:
            week = date.fromisoformat(episode["week"])
            self.assertFalse(week - 13 * WEEK - timedelta(days=5 * 366) < brk <= week)
            for followed in episode["subsequent"].values():
                if week < brk <= date.fromisoformat(followed["week"]):
                    self.assertFalse(followed["held"])
        self.assertTrue(S.break_problem(brk + 100 * WEEK, method))
        self.assertIsNone(S.break_problem(brk + 6 * 53 * WEEK, method))
        followed = R.subsequent(S.gap_table(history), brk - 2 * WEEK, (4,), (brk,))
        self.assertIn("definition break", followed["4"]["reason"])
        self.assertIn("Declared definition breaks", " ".join(r["lines"]))


class Degenerate(unittest.TestCase):
    """Owner's corrections of 2026-12-13: a cross-check that cannot be computed is unavailable with the exact missing
    input; it never crashes the report and never changes the band result of record. Nothing is filled in."""

    def test_zero_variance_marks_the_distance_cross_check_unavailable_and_keeps_the_rest(self):
        flat = {week: 130000 for week in LONG[8]}
        r = report(history=flat)
        distance = r["cross_check"]["distance"]
        self.assertFalse(distance["available"])
        self.assertIsNone(distance["verdict"])
        self.assertEqual(distance["episodes"], [])
        for words in ("zero spread", "level gap", "4-week change", "13-week momentum"):
            self.assertIn(words, distance["reason"])
        self.assertEqual(r["result"]["verdict"], "analogue_set")  # the band rule of record still stands
        self.assertEqual(r["result"]["verdict"], M.verdict_of(len(r["result"]["episodes"]), r["pool"]["count"], METHOD))
        self.assertTrue(r["cross_check"]["path"]["available"])
        self.assertTrue(all(row["distance"] is None for row in r["cross_check"]["agreement"]))
        self.assertTrue(any(line.startswith("Cross-check B, the standardised distance, is unavailable: ")
                            for line in r["lines"]))

    def test_a_zero_norm_withholds_the_gap_with_its_reason(self):
        zero = {week: 0 for week in LONG[8]}
        r = report(history=zero)
        self.assertEqual(r["result"]["verdict"], "target_not_computable")
        self.assertIn("is zero", r["result"]["words"])
        early = {week: (0 if index < 400 else value) for index, (week, value) in enumerate(sorted(LONG[8].items()))}
        self.assertIn(report(history=early)["result"]["verdict"],
                      ("analogue_set", "isolated_parallels", "no_match", "history_too_short"))
        self.assertTrue(any(row["problem"] and "is zero" in row["problem"] for row in S.gap_table(early).values()))

    def test_the_zero_spread_reason_names_each_feature_and_a_single_state(self):
        self.assertEqual(R.zero_spread_reason(["C4"], 2031),
                         "it divides by each feature's spread, and the 4-week change had zero spread over the 2,031 "
                         "computed states")
        self.assertIn("the level gap, 4-week change and 13-week momentum had zero spread",
                      R.zero_spread_reason(["A", "C4", "C13"], 2))
        self.assertEqual(R.zero_spread_reason(["A", "C4", "C13"], 1),
                         "it divides by each feature's spread, which needs at least two computed states, and only 1 "
                         "is held")

    def test_a_missing_path_week_makes_the_path_cross_check_unavailable_not_empty(self):
        history = dict(LONG[8])
        target = max(history)
        gap = target - 5 * WEEK
        history[gap] = None
        r, whole = report(history=history), report()
        path = r["cross_check"]["path"]
        self.assertFalse(path["available"])
        self.assertIsNone(path["verdict"])
        self.assertEqual(path["episodes"], [])
        self.assertIn(f"lacks the week ending {S.day_text(gap)}", path["reason"])
        self.assertIn("has no value", path["reason"])
        self.assertTrue(all(row["path"] is None for row in r["cross_check"]["agreement"]))
        self.assertEqual(r["target"]["state"], whole["target"]["state"])  # the target's own state is unaffected
        self.assertEqual(r["result"]["verdict"], whole["result"]["verdict"])
        self.assertEqual([e["week"] for e in r["result"]["episodes"]], [e["week"] for e in whole["result"]["episodes"]])
        self.assertTrue(r["cross_check"]["distance"]["available"])
        self.assertIsNone(r["cross_check"]["distance"]["reason"])
        self.assertIsNone(whole["cross_check"]["path"]["reason"])
        self.assertTrue(any(line.startswith("Cross-check C, the path match, is unavailable: ") for line in r["lines"]))

    def test_a_path_week_without_its_reference_week_names_that_reference_week(self):
        history = dict(LONG[8])
        target = max(history)
        week = target - 6 * WEEK
        ref = nearest_friday(date(week.year - 2, week.month, week.day))
        history[ref] = None
        path = report(history=history)["cross_check"]["path"]
        self.assertFalse(path["available"])
        self.assertIn(f"lacks the week ending {S.day_text(week)}", path["reason"])
        self.assertIn(S.day_text(ref), path["reason"])

    def test_candidates_without_a_full_path_are_counted_and_left_out(self):
        whole = report()
        self.assertEqual(whole["cross_check"]["path"]["candidates_without_full_path"], 0)
        week = date.fromisoformat(whole["cross_check"]["path"]["episodes"][0]["week"])
        hole = week - 3 * WEEK
        self.assertNotIn(hole, S.inputs_of_state(max(LONG[8]))["all"])
        r = report(history={**LONG[8], hole: None})
        path = r["cross_check"]["path"]
        self.assertTrue(path["available"])
        self.assertGreaterEqual(path["candidates_without_full_path"], 1)
        self.assertNotIn(week.isoformat(), [e["week"] for e in path["episodes"]])

    def test_an_incomplete_horizon_is_not_held_and_never_filled(self):
        history = dict(LONG[8])
        week = sorted(history)[-300]
        history[week + 13 * WEEK] = None
        later = week + 26 * WEEK
        ref = nearest_friday(date(later.year - 1, later.month, later.day))
        history[ref] = None
        followed = R.subsequent(S.gap_table(history), week, (4, 8, 13, 26))
        self.assertTrue(followed["4"]["held"] and followed["8"]["held"])
        self.assertEqual(followed["13"], {"week": (week + 13 * WEEK).isoformat(), "held": False,
                                          "reason": f"the week ending {S.day_text(week + 13 * WEEK)} has no value"})
        self.assertFalse(followed["26"]["held"])
        self.assertIn(S.day_text(ref), followed["26"]["reason"])
        self.assertNotIn("gap", followed["26"])
        summary = R.horizon_summary([followed], (4, 13, 26), with_median=True)
        self.assertEqual(summary["4"]["n"], 1)
        self.assertEqual((summary["13"]["n"], summary["13"]["values"]), (0, []))
        self.assertNotIn("median", summary["13"])
        self.assertEqual(summary["13"]["not_held"], [{"week": (week + 13 * WEEK).isoformat(),
                                                      "reason": followed["13"]["reason"]}])
        self.assertEqual(summary["4"]["not_held"], [])


class SharedInputs(unittest.TestCase):
    """Owner's correction of 2026-12-13: shared observations are computed date by date, never inferred from years."""

    def test_shared_inputs_are_exact_input_dates_never_calendar_proximity(self):
        target = max(LONG[8])
        ref = nearest_friday(date(target.year - 1, target.month, target.day))
        self.assertIn(ref, S.inputs_of_state(target)["A"])
        shared = R.shared_inputs(ref, target)
        self.assertIn(ref.isoformat(), shared["dates"])
        self.assertIn(ref.isoformat(), shared["by_feature"]["A"])
        self.assertEqual(shared["count"], len(shared["dates"]))
        near = R.shared_inputs(ref + 2 * WEEK, target)  # the same year, two weeks off: proximity, not shared data
        self.assertIn(ref.year, near["years_in_common"])
        self.assertEqual((near["count"], near["dates"]), (0, []))
        self.assertEqual(near["by_feature"], {"A": [], "C4": [], "C13": []})
        self.assertEqual((near["checked"], near["target_checked"]), (18, 18))

    def test_the_report_counts_shared_inputs_per_episode_and_never_infers_them(self):
        r = report(seed=8)
        target = date.fromisoformat(r["target"]["week"])
        for episode in r["result"]["episodes"]:
            self.assertEqual(episode["shared_inputs"], R.shared_inputs(date.fromisoformat(episode["week"]), target))
            self.assertEqual(episode["lane"], "reconstruction")
        text = " ".join(r["lines"])
        self.assertNotIn("share part of their five-year average", text)
        self.assertIn("checked exactly, date by date", text)
        self.assertIn("The weeks that followed an episode are not part of this check", text)
        pairs = r["result"]["shared_between_episodes"]
        weeks = [date.fromisoformat(e["week"]) for e in r["result"]["episodes"]]
        self.assertEqual(pairs, R.shared_between_episodes(weeks))
        self.assertIn(R.shared_between_line(pairs), r["lines"])

    def test_the_lines_name_each_sharing_episode_and_keep_proximity_apart(self):
        target = max(LONG[8])
        ref = nearest_friday(date(target.year - 1, target.month, target.day))
        records = [{"label": S.day_text(week), "shared_inputs": R.shared_inputs(week, target)}
                   for week in (ref - 300 * WEEK, ref)]
        line = R.shared_inputs_line(records)
        self.assertIn(f"1 of 2 episodes shares input weeks with the target's state: {S.day_text(ref)} (", line)
        self.assertIn("Years in common are calendar proximity, not shared data", line)
        none = R.shared_inputs_line(records[:1] * 2)
        self.assertIn("none of the 2 episodes shares an input week with the target's state", none)
        self.assertIn("the one episode shares no input week with the target's state", R.shared_inputs_line(records[:1]))
        R.check_words([line, none])
        first, second = ref - 52 * WEEK, ref
        pairs = R.shared_between_episodes([first, second, ref + 600 * WEEK])
        common = sorted(S.inputs_of_state(first)["all"] & S.inputs_of_state(second)["all"])
        self.assertTrue(common)
        self.assertEqual(pairs, [{"weeks": [first.isoformat(), second.isoformat()],
                                  "labels": [S.day_text(first), S.day_text(second)], "count": len(common),
                                  "dates": [day.isoformat() for day in common]}])
        self.assertEqual(R.shared_between_episodes([ref - 600 * WEEK, ref]), [])
        self.assertEqual(R.shared_between_line([]),
                         "Between episodes, checked the same way, no two share an input week.")
        one = [{"labels": ["1 Jan 40", "2 Jan 45"], "count": 1}, {"labels": ["3 Jan 46", "4 Jan 47"], "count": 3}]
        self.assertEqual(R.shared_between_line(one), "Between episodes, checked the same way: 1 Jan 40 and 2 Jan 45 "
                                                     "share 1 input week; 3 Jan 46 and 4 Jan 47 share 3 input weeks.")


class PathBefore(unittest.TestCase):
    """The path line of 7.1 (correction of 2026-12-13): a week one path lacks is named with the exact missing input and
    never counted as within the band; an observed separation is reported, and not called the first when an earlier
    week is not compared. Only that line changes: the matched set, the verdict, the summaries and the lanes stand."""

    WITHIN = "The 13 weeks before stayed within one level band of each other."
    EPISODE, TARGET = date(40, 11, 23), date(55, 11, 26)

    def line(self, episode: dict, target: dict, absent=()) -> str:
        """The line for hand-made paths: {k: gap or a problem text} for each side; `absent` lists the episode's k that
        the table does not hold at all."""
        table = {}
        for week, gaps in ((self.EPISODE, episode), (self.TARGET, target)):
            for k in range(-13, 1):
                value = gaps.get(k, 0)
                if week == self.EPISODE and k in absent:
                    continue
                table[week + k * WEEK] = ({"A": None, "problem": value} if isinstance(value, str) else
                                          {"A": Fraction(value), "problem": None})
        return R.path_before_line(table, self.EPISODE, self.TARGET, METHOD)

    def test_complete_paths_keep_their_lines(self):
        self.assertEqual(self.line({}, {-9: 1}), self.WITHIN)
        self.assertEqual(self.line({-9: 4}, {}), "The paths before were more than one level band apart at week -9.")
        self.assertEqual(self.line({-9: 3}, {}), self.WITHIN)  # the band edge is inclusive, as in the band rule

    def test_a_week_one_path_lacks_is_named_never_counted_as_within(self):
        self.assertEqual(self.line({}, {-5: "P5"}),
                         "The paths before are not shown to have stayed within one level band of each other: they did "
                         "so in the 13 of the 14 weeks from -13 to 0 that both hold. Weeks not compared: week -5, "
                         "which the target's path lacks (P5).")
        self.assertEqual(self.line({-12: "Q"}, {-2: "R"}, absent=(-7,)),
                         "The paths before are not shown to have stayed within one level band of each other: they did "
                         "so in the 11 of the 14 weeks from -13 to 0 that both hold. Weeks not compared: week -12, "
                         "which the episode's path lacks (Q); week -7, which the episode's path lacks (no figure is "
                         f"held for the week ending {S.day_text(self.EPISODE - 7 * WEEK)}); week -2, which the "
                         "target's path lacks (R).")
        self.assertEqual(self.line({-3: "E3"}, {-3: "T3"}),
                         "The paths before are not shown to have stayed within one level band of each other: they did "
                         "so in the 13 of the 14 weeks from -13 to 0 that both hold. Weeks not compared: week -3, "
                         "which both paths lack (the episode's: E3; the target's: T3).")

    def test_an_observed_separation_is_reported_but_not_called_the_first_after_a_missing_week(self):
        self.assertEqual(self.line({-9: 4}, {-5: "P5"}),
                         "The paths before were more than one level band apart at week -9. Weeks not compared: week "
                         "-5, which the target's path lacks (P5).")
        self.assertEqual(self.line({-3: 4, -1: 9}, {-5: "P5"}),
                         "The paths before were more than one level band apart at week -3, the earliest compared week "
                         "at which they were apart; an earlier week is not compared, so an earlier separation is not "
                         "ruled out. Weeks not compared: week -5, which the target's path lacks (P5).")
        self.assertEqual(self.line({-5: 9, -3: 4}, {-5: "P5"}), self.line({-3: 4}, {-5: "P5"}))  # never read
        for line in (self.line({}, {-5: "P5"}), self.line({-3: 4}, {-5: "P5"})):
            R.check_words([line])

    def assert_only_the_path_line_changed(self, r: dict, whole: dict) -> None:
        for key in ("verdict", "summary", "stability", "set_aside", "qualifying_weeks", "shared_between_episodes"):
            self.assertEqual(r["result"][key], whole["result"][key], key)
        self.assertEqual(r["target"]["state"], whole["target"]["state"])
        self.assertEqual(r["lanes"], whole["lanes"])
        self.assertEqual(len(r["result"]["episodes"]), len(whole["result"]["episodes"]))
        for got, was in zip(r["result"]["episodes"], whole["result"]["episodes"]):
            for key in ("week", "gaps", "subsequent", "shared_inputs", "lane", "core", "line"):
                self.assertEqual(got[key], was[key], (got["week"], key))
            self.assertEqual(got["differences"][:-1], was["differences"][:-1])

    def test_end_to_end_a_week_the_target_path_lacks_breaks_no_claim_of_staying_within(self):
        # Seed 7's complete history shows the one separation of 5 Dec 31 at week -5, the very week removed here: the
        # old line called the paths within the band because the missing pair was skipped.
        apart = "The paths before were more than one level band apart at week -5."
        for seed, week, complete in ((8, "0018-10-26", self.WITHIN), (7, "0031-12-05", apart)):
            history = dict(LONG[seed])
            hole = max(history) - 5 * WEEK
            history[hole] = None
            r, whole = report(history=history, seed=seed), report(seed=seed)
            self.assertFalse(r["cross_check"]["path"]["available"])
            self.assert_only_the_path_line_changed(r, whole)
            was = next(e for e in whole["result"]["episodes"] if e["week"] == week)
            self.assertEqual(was["differences"][-1], complete)  # the complete control
            got = next(e for e in r["result"]["episodes"] if e["week"] == week)
            self.assertNotIn(self.WITHIN, got["differences"])
            self.assertIn("are not shown to have stayed within one level band", got["differences"][-1])
            for episode in r["result"]["episodes"]:
                self.assertTrue(episode["differences"][-1].endswith(
                    f"Weeks not compared: week -5, which the target's path lacks (the week ending "
                    f"{S.day_text(hole)} has no value)."), episode["week"])
            self.assertNotIn(self.WITHIN, r["lines"])

    def test_end_to_end_an_earlier_missing_week_withholds_the_first_separation(self):
        history = dict(LONG[8])
        history[max(history) - 5 * WEEK] = None
        r, whole = report(history=history), report()
        seen = set()
        for got, was in zip(r["result"]["episodes"], whole["result"]["episodes"]):
            if was["differences"][-1] == self.WITHIN:
                continue
            k = int(was["differences"][-1].rsplit(" ", 1)[1].rstrip("."))  # the first separation, complete history
            line = got["differences"][-1]
            if k < -5:  # every week before it is compared: still the first
                self.assertIn(f"apart at week {k}. Weeks not compared: week -5", line)
                seen.add("before")
            elif k > -5:  # week -5 comes first and is not compared
                self.assertIn(f"apart at week {k}, the earliest compared week at which they were apart", line)
                self.assertIn("so an earlier separation is not ruled out", line)
                seen.add("after")
            else:  # the first separation is the missing week itself: never reported as seen
                self.assertNotIn("apart at week -5", line)
                self.assertTrue("not ruled out" in line or "not shown to have stayed within" in line, line)
                seen.add("at")
        self.assertEqual(seen, {"before", "after", "at"})

    def test_end_to_end_a_week_the_episode_path_lacks_and_one_both_lack(self):
        week = date(18, 10, 26)
        target = max(LONG[8])
        whole = report()
        for holes, words in (((week - 3 * WEEK,), "week -3, which the episode's path lacks (the week ending "
                                                  f"{S.day_text(week - 3 * WEEK)} has no value)"),
                             ((week - 3 * WEEK, target - 3 * WEEK), "week -3, which both paths lack (the episode's: the "
                              f"week ending {S.day_text(week - 3 * WEEK)} has no value; the target's: the week ending "
                              f"{S.day_text(target - 3 * WEEK)} has no value)")):
            r = report(history={**LONG[8], **{hole: None for hole in holes}})
            self.assert_only_the_path_line_changed(r, whole)
            got = next(e for e in r["result"]["episodes"] if e["week"] == week.isoformat())
            self.assertTrue(got["differences"][-1].startswith("The paths before are not shown to have stayed within"))
            self.assertTrue(got["differences"][-1].endswith(f"Weeks not compared: {words}."))

    def test_end_to_end_a_path_week_without_its_reference_week_names_that_input(self):
        target = max(LONG[8])
        week = target - 6 * WEEK
        ref = nearest_friday(date(week.year - 2, week.month, week.day))
        r, whole = report(history={**LONG[8], ref: None}), report()
        self.assert_only_the_path_line_changed(r, whole)
        got = r["result"]["episodes"][0]
        self.assertEqual(whole["result"]["episodes"][0]["differences"][-1], self.WITHIN)
        self.assertTrue(got["differences"][-1].endswith(
            f"Weeks not compared: week -6, which the target's path lacks (no five-year average for the week ending "
            f"{S.day_text(week)}: the week ending {S.day_text(ref)}, its reference week for {ref.year}, has no "
            f"value)."))

    def test_end_to_end_complete_histories_keep_the_original_lines(self):
        for seed in (1, 7, 8):
            for episode in report(seed=seed)["result"]["episodes"]:
                line = episode["differences"][-1]
                self.assertTrue(line == self.WITHIN or
                                (line.startswith("The paths before were more than one level band apart at week -")
                                 and "Not compared" not in line), line)


class Lanes(unittest.TestCase):
    def test_the_reconstruction_lane_names_the_retrieval_and_no_held_lane_without_first_held(self):
        r = report()
        self.assertEqual(r["lanes"]["reconstruction"],
                         "Every past state and what followed it is reconstructed from EIA's file as retrieved 1 Dec 55, "
                         "as if at each date.")
        self.assertIsNone(r["lanes"]["held_at_time"])
        self.assertIn("never inferred", r["lanes"]["published_at_time"])
        self.assertFalse(any("first held" in line for line in r["lines"]))

    def test_a_revised_target_week_is_stated_beside_its_first_held_value(self):
        history = LONG[8]
        target = max(history)
        r = report(history=history, first_held={target: {"value": history[target] + 412, "held_at": "30 Nov 55"}})
        held = r["lanes"]["held_at_time"]
        self.assertTrue(held["revised"])
        self.assertTrue(any("revised after it was first held" in line for line in r["lines"]))


class LaneLines(unittest.TestCase):
    RECON = ("An analogue is a reconstruction: at the time, an analyst saw first-published figures and an earlier "
             "five-year average, so an episode may not have looked as close then.")
    ONLY = ("The target is the only state near its own time; it rests on the latest held week, and a revision of that "
            "week can change the analogues.")
    PAST = "The target is itself a past week here: its state is reconstructed from the same file, like the analogues."

    def lines(self, **kwargs):
        lines = report(**kwargs)["lanes"]["lines"]
        R.check_words(lines)
        self.assertEqual(lines[2], self.RECON)
        return lines

    def test_no_first_held(self):
        lines = self.lines()
        self.assertEqual(lines[3], self.ONLY)
        self.assertEqual(lines[4], "The target week's first-held value is not part of this report.")
        self.assertEqual(len(lines), 5)

    def test_first_held_without_an_entry_for_the_target(self):
        lines = self.lines(first_held={})
        self.assertEqual(lines[3], self.ONLY)
        self.assertEqual(lines[4], "No first-held value is recorded for the target week.")

    def test_first_held_equal_to_the_current_value(self):
        target = max(LONG[8])
        lines = self.lines(first_held={target: {"value": LONG[8][target], "held_at": "30 Nov 55"}})
        self.assertEqual(lines[4], "The target week was first held here at 30 Nov 55 with the value used now.")

    def test_first_held_revised(self):
        target = max(LONG[8])
        v = LONG[8][target]
        lines = self.lines(first_held={target: {"value": v + 412, "held_at": "30 Nov 55"}})
        self.assertEqual(lines[4], f"The target week was first held here at 30 Nov 55 as {v + 412} kb; the history now "
                                   f"holds {v} kb. The figure was revised after it was first held.")

    def test_a_target_earlier_than_the_latest_supplied_week(self):
        lines = self.lines(target=sorted(LONG[8])[-160])
        self.assertEqual(lines[3], self.PAST)
        self.assertNotIn(self.ONLY, lines)


class Guards(unittest.TestCase):
    def test_a_draft_method_refuses_the_report(self):
        raw = json.loads((ROOT / "content" / "analogues" / "method-wdistus1-0.1.json").read_text(encoding="utf-8"))
        raw.update(status="draft", frozen_on=None, calibration=None)
        path = Path(_FOLDER.name) / "draft.json"
        path.write_text(json.dumps(raw), encoding="utf-8")
        draft = AM.load_method(path)
        with self.assertRaises(AM.AnaloguesRefused) as caught:
            report(method=draft)
        self.assertEqual(caught.exception.status, 409)
        self.assertEqual(str(caught.exception),
                         "the bands are not frozen yet: run python -m second_order analogues calibrate")

    def test_the_split_line_appears_and_names_no_refused_word(self):
        r = report(seed=8)
        state = r["target"]["state"]
        self.assertLessEqual(abs(Fraction(state["C13_stock"]) + Fraction(state["C13_norm"]) - Fraction(state["C13"])),
                             Fraction("0.02"))
        for episode in r["result"]["episodes"]:
            lines = [line for line in episode["differences"] if line.startswith("Of the 13-week momentum, ")]
            self.assertEqual(len(lines), 1)
            self.assertTrue(lines[0].endswith(" pp the five-year average moving."))
            self.assertIn(" pp is the stock's own change and ", lines[0])
            R.check_words(lines)
        R.check_words(r["lines"])

    def test_report_text_never_forecasts(self):
        for seed in (1, 7, 8):
            R.check_words(report(seed=seed)["lines"])
        with self.assertRaises(ValueError):
            R.check_words(["Stocks will fall after this week."])
        with self.assertRaises(ValueError):
            R.check_words(["A bullish setup."])

    def test_the_report_is_deterministic(self):
        self.assertEqual(json.dumps(report(seed=8), sort_keys=True), json.dumps(report(seed=8), sort_keys=True))

    def test_no_report_line_presents_a_reconstruction_as_what_was_available_then(self):
        text = " ".join(report(seed=8)["lines"]).lower()
        self.assertNotIn("available at the time", text)
        self.assertNotIn("known at the time", text)

    def test_the_modules_import_only_the_standard_library_and_the_package(self):
        allowed = {"datetime", "decimal", "fractions", "math", "re", "statistics"}
        for name in ("analogues_match.py", "analogues_report.py"):
            tree = ast.parse((ROOT / "second_order" / name).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    found = {alias.name for alias in node.names}
                elif isinstance(node, ast.ImportFrom):
                    found = {node.module} if node.level == 0 else set()
                else:
                    continue
                self.assertTrue(found <= allowed, (name, found))


if __name__ == "__main__":
    unittest.main()
