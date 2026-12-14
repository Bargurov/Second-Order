"""The Valero research package's checker (research/valero/tools/check_facts.py): the package passes it; a record
carries the non-GAAP flag exactly when its measure is one the company defines as non-GAAP; and a pair of records
stating the same figure must agree on whether it is a non-GAAP measure and on whether it is a company market reference.
Each direction added on 2026-11-18 is the word ("favorable" or "unfavorable") of the record's own quote, and no driver
record whose quote says one of those words is left without a direction. The 10-Q's six net income drivers carry
"increase", the 10-Q's own word for each change (2026-11-19), with their figures, pages and quotes as before, and each
figure agrees with the change between the statement of income's two columns.

The retained documents live under data/company-sources/valero/, which Git ignores; without them the checker skips the
quote checks and still runs every other rule. No test writes to the committed research folder or to data/: a fragment
is written to a temporary folder, and records copied from the package are changed only in that copy.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "research" / "valero" / "tools" / "check_facts.py"
FACTS = ROOT / "research" / "valero" / "facts.json"
MARGIN = "r3-refining-margin-q3-2026"  # a printed figure the company lists as non-GAAP (refining margin)
RETENTION = "r3-note-adj-opex-retention-q3-2025"  # an adjustment row: employee retention and separation costs
BRENT = "r3-ref-brent-q3-2026"  # a company market reference
# The 10-K's driver records given a direction on 2026-11-18, each the word its own quote uses (the owner's round).
ADDED_DIRECTIONS = {
    "k25-drv-ref-distillate-fy2025": "favorable", "k25-drv-ref-other-products-fy2025": "favorable",
    "k25-drv-ref-gasoline-fy2025": "favorable", "k25-drv-ref-throughput-fy2025": "favorable",
    "k25-drv-ref-crude-diff-fy2025": "unfavorable", "k25-drv-ref-feedstock-diff-fy2025": "unfavorable",
    "k25-drv-rd-feedstock-fy2025": "unfavorable", "k25-drv-rd-incentives-fy2025": "unfavorable",
    "k25-drv-rd-prices-fy2025": "favorable", "k25-drv-eth-prices-fy2025": "favorable",
    "k25-drv-eth-volume-fy2025": "favorable", "k25-drv-eth-corn-fy2025": "unfavorable",
}
IMPACT = re.compile(r"\b(?:a (favorable)|an (unfavorable)) impact\b")
# The 10-Q's net income drivers (file pages 42 and 43, printed 40 and 41): "an increase in operating income of $7.6
# billion, partially offset by an increase in income tax expense of $1.7 billion and an increase in net income
# attributable to noncontrolling interests of $190 million" (the quarter; the nine months 14.4, 3.2 and 710). Each
# carries "increase" since 2026-11-19 (the owner's round): the record id -> (the words its quote states, the value
# and unit, the file page, the statement of income's two records whose change it is).
NET_INCOME_DRIVERS = {
    "q3-driver-ni-driver-operating-income-chg-q3-2026": (
        "an increase in operating income of $7.6 billion", 7.6, "USD billions", 42,
        ("q3-operating-income-q3-2026", "q3-operating-income-q3-2025")),
    "q3-driver-ni-driver-income-tax-chg-q3-2026": (
        "an increase in income tax expense of $1.7 billion", 1.7, "USD billions", 42,
        ("q3-income-tax-expense-q3-2026", "q3-income-tax-expense-q3-2025")),
    "q3-driver-ni-driver-nci-chg-q3-2026": (
        "an increase in net income attributable to noncontrolling interests of $190 million", 190, "USD millions", 42,
        ("q3-net-income-nci-q3-2026", "q3-net-income-nci-q3-2025")),
    "q3-driver-ni-driver-operating-income-chg-9m-2026": (
        "an increase in operating income of $14.4 billion", 14.4, "USD billions", 43,
        ("q3-operating-income-9m-2026", "q3-operating-income-9m-2025")),
    "q3-driver-ni-driver-income-tax-chg-9m-2026": (
        "an increase in income tax expense of $3.2 billion", 3.2, "USD billions", 43,
        ("q3-income-tax-expense-9m-2026", "q3-income-tax-expense-9m-2025")),
    "q3-driver-ni-driver-nci-chg-9m-2026": (
        "an increase in net income attributable to noncontrolling interests of $710 million", 710, "USD millions", 43,
        ("q3-net-income-nci-9m-2026", "q3-net-income-nci-9m-2025")),
}


def run_checker(*arguments: str) -> subprocess.CompletedProcess:
    # A Windows pipe carries the checker's output in the code page, so a metric's typographic apostrophe is not UTF-8.
    return subprocess.run([sys.executable, "-I", str(CHECKER), *arguments], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def package_copy(record_id: str, new_id: str) -> dict:
    """A copy of one of the package's records under a new id; its quote and page stay those of the original."""
    records = json.loads(FACTS.read_bytes().decode("utf-8"))["records"]
    return {**next(r for r in records if r["id"] == record_id), "id": new_id}


def rebuilt(record_id: str, non_gaap: bool) -> dict:
    """A computed record that rebuilds the printed refining margin from that record alone."""
    record = {"id": record_id, "kind": "computed", "metric": "Refining margin rebuilt (test fragment)",
              "value": 10730.0, "decimals": 0, "unit": "USD millions",
              "period": {"kind": "quarter", "label": "Q3 2026", "start": "2026-07-01", "end": "2026-09-30"},
              "basis": "segment:refining", "formula": "m", "inputs": {"m": MARGIN}, "note": "A test fragment."}
    if non_gaap:
        record["non_gaap"] = True
    return record


class ValeroChecker(unittest.TestCase):
    def test_the_facts_checker_passes(self):
        run = run_checker()
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("OK", run.stdout)

    def fragment(self, records: list, pairs: list) -> subprocess.CompletedProcess:
        folder = Path(tempfile.mkdtemp(prefix="second-order-valero-"))
        self.addCleanup(shutil.rmtree, folder, True)
        path = folder / "fragment.json"
        path.write_text(json.dumps({"records": records, "passages": [], "cross_checks": {"pairs": pairs}}),
                        encoding="utf-8")
        return run_checker("--fragment", str(path))

    def test_a_rebuilt_figure_classified_unlike_its_printed_pair_fails(self):
        run = self.fragment([rebuilt("c-test-margin-q3-2026", non_gaap=False)], [["c-test-margin-q3-2026", MARGIN]])
        self.assertEqual(run.returncode, 1, run.stdout)
        self.assertIn(f"c-test-margin-q3-2026 and {MARGIN} state the same figure but disagree on non_gaap", run.stdout)

    def test_a_rebuilt_figure_classified_like_its_printed_pair_passes(self):
        run = self.fragment([rebuilt("c-test-margin-q3-2026", non_gaap=True)], [["c-test-margin-q3-2026", MARGIN]])
        self.assertNotIn("disagree on non_gaap", run.stdout)
        self.assertEqual(run.returncode, 0, run.stdout)

    def test_two_records_in_one_fragment_that_disagree_fail(self):
        records = [rebuilt("c-test-a-q3-2026", non_gaap=True), rebuilt("c-test-b-q3-2026", non_gaap=False)]
        run = self.fragment(records, [["c-test-a-q3-2026", "c-test-b-q3-2026"]])
        self.assertIn("c-test-a-q3-2026 and c-test-b-q3-2026 state the same figure but disagree on non_gaap",
                      run.stdout)

    def test_a_gaap_line_flagged_non_gaap_fails(self):
        row = {**package_copy(RETENTION, "r3-test-retention-q3-2025"), "non_gaap": True}
        run = self.fragment([row], [])
        self.assertEqual(run.returncode, 1, run.stdout)
        self.assertIn("r3-test-retention-q3-2025: non_gaap does not follow the package's rule for Employee retention "
                      "and separation costs (adjustment to operating expenses)", run.stdout)

    def test_a_listed_measure_without_its_flag_fails(self):
        row = package_copy(MARGIN, "r3-test-margin-q3-2026")
        row.pop("non_gaap", None)
        run = self.fragment([row], [])
        self.assertEqual(run.returncode, 1, run.stdout)
        self.assertIn("r3-test-margin-q3-2026: non_gaap does not follow the package's rule for Refining margin",
                      run.stdout)

    def test_a_listed_measure_with_its_flag_and_a_gaap_line_without_pass(self):
        margin = {**package_copy(MARGIN, "r3-test-margin-q3-2026"), "non_gaap": True}
        retention = package_copy(RETENTION, "r3-test-retention-q3-2025")
        retention.pop("non_gaap", None)
        run = self.fragment([margin, retention], [])
        self.assertNotIn("does not follow the package's rule", run.stdout)
        self.assertEqual(run.returncode, 0, run.stdout)

    def test_a_pair_disagreeing_on_reference_fails(self):
        reference = package_copy(BRENT, "r3-test-brent-q3-2026")
        company = {**package_copy(BRENT, "r3-test-brent-result-q3-2026"), "basis": "consolidated"}
        company.pop("reference")
        run = self.fragment([reference, company], [["r3-test-brent-q3-2026", "r3-test-brent-result-q3-2026"]])
        self.assertEqual(run.returncode, 1, run.stdout)
        self.assertIn("cross check: r3-test-brent-q3-2026 and r3-test-brent-result-q3-2026 state the same figure but "
                      "disagree on reference", run.stdout)


class Directions(unittest.TestCase):
    def setUp(self):
        self.records = {r["id"]: r for r in json.loads(FACTS.read_bytes().decode("utf-8"))["records"]}

    def test_each_added_direction_is_the_word_of_its_own_quote(self):
        for rid, word in ADDED_DIRECTIONS.items():
            with self.subTest(record=rid):
                said = IMPACT.search(self.records[rid]["quote"])
                self.assertEqual((self.records[rid].get("direction"), said and (said.group(1) or said.group(2))),
                                 (word, word))

    def test_no_driver_record_whose_quote_says_favorable_or_unfavorable_is_left_without_a_direction(self):
        drivers = [r for r in self.records.values()
                   if r["kind"] == "published" and re.search(r"-(?:drv|driver)-", r["id"])]
        self.assertGreater(len(drivers), 60)
        left = [r["id"] for r in drivers if r.get("direction") is None and IMPACT.search(r["quote"])]
        self.assertEqual(left, [])
        self.assertNotIn("direction", self.records["k25-drv-ref-throughput-volume-fy2025"])  # a volume: no word

    def test_the_10q_net_income_drivers_carry_increase_with_their_figures_and_quotes_unchanged(self):
        for rid, (words, value, unit, page, (now, before)) in NET_INCOME_DRIVERS.items():
            record = self.records[rid]
            with self.subTest(record=rid):
                self.assertEqual(record["direction"], "increase")
                self.assertIn(words, record["quote"])
                self.assertEqual((record["value"], record["unit"], record["source"], record["page"],
                                  record["printed_page"]), (value, unit, "10q-2026q3", page, str(page - 2)))
                # The statement of income's change, in USD millions, rounds to the printed figure.
                change = self.records[now]["value"] - self.records[before]["value"]
                printed = value * 1000 if unit == "USD billions" else value
                step = 100 if unit == "USD billions" else 1
                self.assertGreater(change, 0)
                self.assertLessEqual(abs(change - printed), step / 2)


if __name__ == "__main__":
    unittest.main()
