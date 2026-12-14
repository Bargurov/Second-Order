"""The synthetic acceptance suite: five SYNTHETIC shapes through one period-neutral analogue core.

Weekly fuels, monthly and annual copper, monthly Israeli CPI and FX, and quarterly company statements. Each example is
read from its feature definition, prepared, built into the core's tables, calibrated on its features alone, frozen in
memory (never written) and reported by `analyse`, with the use scope derived by `use_scope_of` (R4), never by hand.

The oracle is the design prototype's output as at 7e9d8d21 (R6; the pins are unchanged from 4ec7fc06). The prototype
is never imported here: its values are pinned below. Decision 10 (R1) postdates the prototype, so its test pins
structure and invariants only. Every history is SYNTHETIC (years 11 to 55): nothing here is real data.
"""
import copy
from datetime import date, datetime, timezone
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
import subprocess
import sys
import unittest

from analogue_core_world import (EXAMPLES, copper_annual, example_observations, israel_cpi_index, israel_monthly,
                                 load_features, load_method)
from second_order.analogue_core_calibrate import frozen, spread
from second_order.analogue_core_contract import CoreRefused, available_instant
from second_order.analogue_core_method import canonical_sha256, check
from second_order.analogue_core_report import ENGINE, analyse
from second_order.analogue_features import calendar_of, prepare, read_definition
from second_order.analogue_features_eval import build_tables, use_scope_of

ROOT = Path(__file__).resolve().parent.parent
UTC = timezone.utc
FROZEN_ON = date(55, 12, 1)  # a synthetic day, as the prototype froze its examples
DATA_IDS = {"us-distillate-weekly": "synthetic-weekly-seed-7",
            "us-copper-supply-monthly": "synthetic-copper-monthly-seed-3",
            "us-copper-supply-annual": "synthetic-copper-annual-45y-seed-3",
            "israel-cpi-fx-monthly": "synthetic-israel-seed-5", "company-quarterly": "synthetic-company-seed-11"}
# R11: the prototype's season window `size`, in the calendar's season unit (days, months, quarters); None: no window.
SEASON_WINDOWS = {"us-distillate-weekly": 42, "us-copper-supply-monthly": 1, "us-copper-supply-annual": None,
                  "israel-cpi-fx-monthly": None, "company-quarterly": 0}


def end_of(day: date) -> datetime:
    """The last instant of a day in UTC: availability has precision `day`, so an as-of day is compared at its end."""
    return datetime(day.year, day.month, day.day, 23, 59, 59, 999999, tzinfo=UTC)


def built(raw_definition: dict, observations: dict, raw_draft: dict, data_id: str) -> dict:
    """Read the definition, prepare the observations, build the tables, calibrate on the features alone and freeze in
    memory. The frozen method is checked again and never written."""
    definition = read_definition(raw_definition)
    draft = check(raw_draft)
    values, problems = prepare(definition, observations)
    states, outcomes = build_tables(definition, values, problems, draft["matched"], draft["followed"]["horizons"])
    frozen_raw = frozen(raw_draft, draft, spread(states, draft), data_id, FROZEN_ON)
    return {"definition": definition, "calendar": calendar_of(definition), "states": states, "outcomes": outcomes,
            "use_scope": use_scope_of(definition, states, outcomes), "frozen": frozen_raw, "method": check(frozen_raw)}


@lru_cache(maxsize=None)
def example(name: str) -> dict:
    """One unmodified example. Shared: a test never edits what it returns."""
    return built(load_features(name), example_observations(name), load_method(name), DATA_IDS[name])


def report(name: str, **given) -> dict:
    ex = example(name)
    return analyse(ex["method"], ex["states"], ex["outcomes"], ex["calendar"], use_scope=ex["use_scope"], **given)


@lru_cache(maxsize=None)
def latest(name: str) -> dict:
    """The owner's report on the latest period. Shared: a test never edits what it returns."""
    return report(name)


def labels(found: dict) -> list:
    return [episode["label"] for episode in found["result"]["episodes"]]


def keys_in(value) -> set:
    """Every dict key at any depth."""
    if isinstance(value, dict):
        return set(value).union(*(keys_in(item) for item in value.values()))
    if isinstance(value, list):
        return set().union(*(keys_in(item) for item in value))
    return set()


class FiveShapes(unittest.TestCase):
    def calibrated(self, name: str, bands: dict, states: int) -> None:
        frozen_raw = example(name)["frozen"]
        self.assertEqual((frozen_raw["bands"], frozen_raw["calibration"]["states"]), (bands, states), name)

    def test_each_draft_reads_and_names_its_state_definition(self):
        """Each draft is the prototype's method split to the core's fields: it reads with `check`, names its feature
        definition by SHA-256, summarises every horizon and shows a season benchmark exactly with a season window
        (R10), whose size is in the calendar's unit (R11)."""
        for name in EXAMPLES:
            raw, definition = load_method(name), load_features(name)
            draft = check(raw)
            self.assertEqual((draft["status"], draft["bands"], draft["tier"], draft["synthetic"]),
                             ("draft", None, "descriptive", True), name)
            self.assertEqual(draft["state_definition"],
                             {"id": definition["definition_id"], "version": definition["version"],
                              "sha256": canonical_sha256(definition)}, name)
            followed, window = draft["followed"], draft["match"]["season_window"]
            self.assertEqual(window, SEASON_WINDOWS[name], name)
            self.assertEqual(followed["summarised_horizons"], followed["horizons"], name)
            self.assertIs(followed["season_benchmark"], window is not None, name)
            self.assertEqual({"features": followed["features"], "series": followed["series"]},
                             definition["outcomes"], name)

    def test_distillate_weekly(self):
        self.calibrated("us-distillate-weekly", {"A": "4.00", "C4": "1.50", "C13": "2.75"}, 2013)
        found = latest("us-distillate-weekly")
        self.assertEqual(found["result"]["verdict"], "analogue_set")
        self.assertEqual(found["pool"]["count"], 39)
        episodes = found["result"]["episodes"]
        self.assertEqual([episode["period"] for episode in episodes],
                         ["0031-12-05", "0034-01-06", "0042-11-07", "0046-12-07", "0047-11-08"])
        for episode in episodes:
            self.assertEqual((episode["shared_inputs"]["count"], episode["shared_inputs"]["checked"]), (0, 18))

    def test_copper_monthly(self):
        self.calibrated("us-copper-supply-monthly", {"S": "5.25", "S3": "2.75", "G": "2.25"}, 405)
        found = latest("us-copper-supply-monthly")
        self.assertEqual(found["result"]["verdict"], "no_match")
        self.assertEqual(found["pool"]["count"], 34)
        self.assertEqual(found["result"]["nearest"]["label"], "Oct yr 27")
        limiting = found["coverage"]["limiting"]
        self.assertEqual((limiting["label"], limiting["pool"]), ("Feb yr 55", 32))

    def test_copper_monthly_not_yet_available(self):
        found = report("us-copper-supply-monthly", target=date(55, 9, 1), asof=end_of(date(55, 11, 1)))
        self.assertEqual(found["result"]["verdict"], "target_not_available")

    def test_copper_annual(self):
        found = latest("us-copper-supply-annual")  # 45 synthetic years
        self.assertEqual(found["result"]["verdict"], "isolated_parallels")
        self.assertEqual((found["pool"]["count"], found["pool"]["complete_blocks"]), (13, 12))
        self.assertEqual(labels(found), ["yr 32", "yr 38", "yr 47", "yr 51"])
        ex = example("us-copper-supply-annual")  # the method calibrated on 45 years, run on a five-year table
        values, problems = prepare(ex["definition"], copper_annual())
        states, outcomes = build_tables(ex["definition"], values, problems, ex["method"]["matched"],
                                        ex["method"]["followed"]["horizons"])
        short = analyse(ex["method"], states, outcomes, ex["calendar"],
                        use_scope=use_scope_of(ex["definition"], states, outcomes))
        self.assertEqual(short["result"]["verdict"], "history_too_short")

    def test_israel_monthly(self):
        self.calibrated("israel-cpi-fx-monthly", {"I": "2.25", "I3": "1.20", "F": "5.00"}, 273)
        found = latest("israel-cpi-fx-monthly")
        self.assertEqual(found["use_scope"], ["open", "personal_research_use"])  # derived from what the tables read
        self.assertEqual(found["result"]["verdict"], "isolated_parallels")
        self.assertEqual((found["pool"]["count"], found["pool"]["complete_blocks"]), (11, 10))
        self.assertEqual(labels(found), ["Dec yr 37", "Apr yr 46", "Dec yr 48", "Apr yr 53"])
        self.assertEqual(report("israel-cpi-fx-monthly", audience="public")["result"]["verdict"], "data_restricted")
        early = report("israel-cpi-fx-monthly", target=date(55, 11, 1), asof=end_of(date(55, 12, 10)))
        self.assertEqual(early["result"]["verdict"], "target_not_available")

    def test_company_quarterly(self):
        """The quarterly company example is a permanent acceptance test for future financial statements (the owner's
        point 4): the same core runs a fourth frequency with no change, and compares a fourth quarter with fourth
        quarters only."""
        self.calibrated("company-quarterly", {"G": "6.50", "M": "1.25", "M4": "1.00"}, 172)
        found = latest("company-quarterly")
        self.assertEqual(found["target"]["label"], "yr 55 Q4")
        self.assertEqual(found["result"]["verdict"], "no_match")
        self.assertEqual(found["pool"]["count"], 42)
        self.assertEqual(found["result"]["nearest"]["label"], "yr 15 Q4")
        level = found["references"]["level"]["periods"]
        self.assertTrue(level)
        for period in [episode["period"] for episode in found["result"]["episodes"]] + level:
            self.assertEqual(date.fromisoformat(period).month, 10, period)  # the same fiscal quarter only

    def test_one_core_for_five_shapes(self):
        code = ("import sys, second_order.analogue_core_match, second_order.analogue_core_report; "
                "print(sorted(n for n in sys.modules if n.startswith(('second_order.analogue_calendars', "
                "'second_order.analogue_features'))))")
        done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stdout.strip()), (0, "[]"), done.stderr)
        self.assertEqual({example(name)["calendar"].name for name in EXAMPLES},
                         {"weekly", "monthly", "annual", "quarterly"})
        self.assertEqual({latest(name)["engine"] for name in EXAMPLES}, {ENGINE})


class OutcomeWindows(unittest.TestCase):
    def test_declared_windows_cover_what_the_outcomes_measure(self):
        """R2: each example's declared window contains every held entry's measured periods. R9: the Israel example
        declared as 1..12 (and separation 12) still reads, but its analysis is refused, naming the declared window and
        the first refused entry's own measured periods (the +3 entry's -9..3), never their union."""
        for name in EXAMPLES:
            ex = example(name)
            window = ex["method"]["followed"]["outcome_window"]
            measured = [entry["measures"] for by_h in ex["outcomes"].values() for entry in by_h.values()
                        if entry["held"]]
            self.assertTrue(measured, name)
            for item in measured:
                self.assertTrue(window["first"] <= item["first"] <= item["last"] <= window["last"], (name, item))
        israel = example("israel-cpi-fx-monthly")
        self.assertEqual(min(entry["measures"]["first"] for by_h in israel["outcomes"].values()
                             for entry in by_h.values() if entry["held"]), -9)  # the wide-window positive control
        raw = load_method("israel-cpi-fx-monthly")
        raw["followed"]["outcome_window"] = {"first": 1, "last": 12}
        raw["match"]["separation"] = 12
        narrow = check(raw)  # the file reads
        method = check(frozen(raw, narrow, spread(israel["states"], narrow), DATA_IDS["israel-cpi-fx-monthly"],
                              FROZEN_ON))
        with self.assertRaises(CoreRefused) as caught:
            analyse(method, israel["states"], israel["outcomes"], israel["calendar"], use_scope=israel["use_scope"])
        message = str(caught.exception)
        self.assertEqual(caught.exception.status, 409)
        self.assertIn("1..12", message)
        self.assertIn("at horizon 3 measures periods -9..3", message)
        self.assertNotIn("-9..12", message)


class CoverageAgreedWithMetals(unittest.TestCase):
    def test_each_months_pool_is_the_pool_of_its_latest_target(self):
        """R6, R8: each month's pool is the pool of a report whose target is that month's latest period."""
        name, target = "us-copper-supply-monthly", date(55, 9, 1)
        calendar = example(name)["calendar"]
        pools = report(name, target=target)["coverage"]["pools"]
        self.assertEqual(len(pools), 12)
        for k in range(12):
            month = calendar.shift(target, -k)
            self.assertEqual(pools[calendar.label(month)], report(name, target=month)["pool"]["count"], month)


# ---------- decision 10: forward changes of a SYNTHETIC CPI index ----------

CONTEXT = ("rate_12m_pct", "scheduled_pct", "new_pct")
# The two targets, and what each gives (a verdict, never an episode date). Nov yr 55, the latest month, finds isolated
# parallels: no summary, yet every parallel carries its values and its same-month references (R7). Oct yr 55 is the
# latest month whose report is an analogue set, so the +12 summary exists. Under both, episodes lie in months other
# than the target's, so each needs a same-month reference of its own rather than the target's season.
D10_TARGETS = {date(55, 11, 1): "isolated_parallels", date(55, 10, 1): "analogue_set"}


def decision_10() -> dict:
    """The Israel example followed by forward changes (R1): a SYNTHETIC monthly CPI index derived from its 12-month
    rate (same availability, span 1), followed alone, so each held entry measures 1..h. The matched features and the
    band rule are the Israel example's; horizons 3, 6 and 12, window 1..12, separation 12, a summary at +12 only and a
    season benchmark without a season window. The domain attaches each held entry's context: the published 12-month
    rate at c+h and its split into what was scheduled at month 0 and what is new since, in percent, exact."""
    israel = israel_monthly()
    rate, index = israel["cpi_yoy"], israel_cpi_index(israel["cpi_yoy"])
    raw_definition = load_features("israel-cpi-fx-monthly")
    series = copy.deepcopy(raw_definition["series"][0])  # the rate's availability rule and use scope
    series.update(id="cpi_index", source_id="derived from the synthetic 12-month rate", unit="index", span=1,
                  label="CPI index derived from the 12-month rate (synthetic)", revisions="derived; never revised")
    raw_definition["series"].append(series)
    raw_definition["definition_id"] = "synthetic-israel-cpi-index-monthly"
    raw_definition["outcomes"] = {"features": [], "series": ["cpi_index"]}
    raw = load_method("israel-cpi-fx-monthly")
    raw.update(method_id="synthetic-israel-forward-changes",
               title="SYNTHETIC Israeli inflation and the shekel, followed by forward changes in a CPI index",
               state_definition={"id": raw_definition["definition_id"], "version": raw_definition["version"],
                                 "sha256": canonical_sha256(raw_definition)})
    raw["match"]["separation"] = 12
    raw["followed"].update(horizons=[3, 6, 12], features=[], series=["cpi_index"],
                           outcome_window={"first": 1, "last": 12}, summarised_horizons=[12], season_benchmark=True)
    ex = built(raw_definition, {"cpi_yoy": rate, "usd_ils": israel["usd_ils"], "cpi_index": index}, raw,
               "synthetic-israel-seed-5-index")
    shift = ex["calendar"].shift
    for c, by_h in ex["outcomes"].items():
        for h, entry in by_h.items():
            end, back = shift(c, int(h)), shift(c, int(h) - 12)
            if entry["held"] and end in rate:
                entry["context"] = {"rate_12m_pct": Fraction(rate[end]),
                                    "scheduled_pct": 100 * (index[c] / index[back] - 1),
                                    "new_pct": 100 * entry["series_changes"]["cpi_index"]}
                entry["inputs"] = entry["inputs"] | {("cpi_yoy", "value", end), ("cpi_index", "value", back)}
    return ex


class DecisionTen(unittest.TestCase):
    def test_israel_decision_10_forward_changes(self):
        ex = decision_10()
        calendar, states, outcomes, method = ex["calendar"], ex["states"], ex["outcomes"], ex["method"]
        self.assertEqual(ex["frozen"]["bands"], example("israel-cpi-fx-monthly")["frozen"]["bands"])
        attached = 0
        for c, by_h in outcomes.items():
            for h, entry in by_h.items():
                if entry["held"]:
                    self.assertEqual(entry["measures"], {"first": 1, "last": int(h)}, (c, h))
                if "context" in entry:
                    attached += 1
                    given = entry["context"]
                    self.assertEqual(given["new_pct"], 100 * entry["series_changes"]["cpi_index"])
                    self.assertEqual((1 + given["scheduled_pct"] / 100) * (1 + given["new_pct"] / 100),
                                     1 + given["rate_12m_pct"] / 100, (c, h))  # exact Fractions
                    if h == "12":
                        self.assertEqual(given["scheduled_pct"], 0)
        self.assertTrue(attached)
        for target, verdict in D10_TARGETS.items():
            with self.subTest(target=target):
                found = analyse(method, states, outcomes, calendar, target=target, use_scope=ex["use_scope"])
                self.assertEqual(found["result"]["verdict"], verdict)
                self.check_forward_changes(found, ex, target)

    def check_forward_changes(self, found: dict, ex: dict, target: date) -> None:
        calendar, states, result = ex["calendar"], ex["states"], found["result"]
        episodes, pool_from = result["episodes"], ex["method"]["match"]["pool_from"]
        self.assertTrue(episodes)
        if result["verdict"] == "analogue_set":  # medians and ranges across episodes at +12 only
            self.assertEqual(result["summary"]["changes"], {})
            summary = result["summary"]["series_changes_pct"]["cpi_index"]
            self.assertEqual(list(summary), ["12"])
            self.assertEqual(summary["12"]["n"], len(episodes))
            self.assertLessEqual({"median", "min", "max"}, set(summary["12"]))
        else:
            self.assertIsNone(result["summary"])
        periods = [date.fromisoformat(episode["period"]) for episode in episodes]
        self.assertTrue(any(period.month != target.month for period in periods))
        for before, after in zip(periods, periods[1:]):
            self.assertGreaterEqual(calendar.steps(before, after), 12)  # kept representatives 12 months apart
        cutoff = available_instant(states[target]["available"])
        for period, episode in zip(periods, episodes):
            self.assertEqual(sorted(episode["subsequent"]), ["12", "3", "6"])
            for h, shown in episode["subsequent"].items():
                self.assertTrue(shown["held"], (period, h))
                self.assertIsNotNone(shown["series_changes_pct"]["cpi_index"])
                self.assertEqual(sorted(shown["context"]), sorted(CONTEXT))  # context per episode
            self.assertEqual(sorted(episode["same_month"]), ["3", "6"])
            for h, reference in episode["same_month"].items():
                cell = reference["series_changes_pct"]["cpi_index"]
                self.assertEqual(cell["episode"], episode["subsequent"][h]["series_changes_pct"]["cpi_index"])
                self.assertEqual(cell["n"], reference["n"])
                self.assertGreater(reference["n"], 0)
                self.assertIn("median", cell)
                for anchor in map(date.fromisoformat, reference["anchors"]):
                    self.assertEqual(anchor.month, period.month, (period, h, anchor))  # the episode's month
                    self.assertNotEqual(anchor, period)
                    self.assertGreaterEqual(anchor, pool_from)
                    end = calendar.shift(anchor, int(h))
                    self.assertLessEqual(end, target)  # the anchor's window ends by the target
                    if end in states:
                        self.assertLessEqual(available_instant(states[end]["available"]), cutoff)
        names = {"context", *CONTEXT}
        for part in (result["summary"], found["references"], *[episode["same_month"] for episode in episodes]):
            self.assertFalse(names & keys_in(part))  # context is never summarised


if __name__ == "__main__":
    unittest.main()
