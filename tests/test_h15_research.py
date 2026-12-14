"""daily-h15-research-0.1: the narrow research rule for the Board's two H.15 yields (SYNTHETIC data; temporary stores).

The rule covers only a prospective research hypothesis whose every leg is one of yield:ust2y_cmt_h15 and
yield:ust10y_cmt_h15, measured on the Board's own series. Every other date-only leg (FRED, replay, a mixed hypothesis,
an H.15 ID on another source) keeps the timestamp gate. Under the rule, pending is reported before unavailable, the
headline label is the evaluation on the earliest-received outcome snapshot that covers the target (never the order in
which evaluations were made or recorded), later revisions are listed beside it, and the results are summarised apart
from the research scoreboard.
"""
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import unittest
from unittest import mock

from market_fakes import synthetic_pair
from second_order import h15_research, market_package
from second_order.assessment import leg_readiness
from second_order.data import DAILY_DATE_CONVENTION, Observation, Series, daily_observation_time, ny_date
from second_order.evaluation import evaluate, scoreboard
from second_order.registry import resolve
from second_order.schema import Hypothesis
from second_order.scoring import Rules
from second_order.snapshots import evaluate_bound, load_snapshot, verify_snapshot
from second_order.store import connect_read_only, freeze, open_store, read_evaluations, save_evaluation
from test_daily import SESSIONS, cmt_hypothesis, ny
from test_package_snapshots import BASELINE_REQUEST, FIRST, FROZEN, Packages, h15_hypothesis, snapshot

RULE = "daily-h15-research-0.1"
ROOT = Path(__file__).resolve().parent.parent
GATE = "Research requires verified observation timestamps"
H15 = {"yield:ust2y_cmt": "yield:ust2y_cmt_h15", "yield:ust10y_cmt": "yield:ust10y_cmt_h15"}
DECIDED = {"supported", "contradicted", "inconclusive"}


def board_series(observable_id: str, days=None, source: str | None = None, open_ended: bool = True) -> Series:
    """A SYNTHETIC date-only series under an H.15 ID, from the Board's source unless another is named."""
    days = SESSIONS if days is None else days
    points = tuple(Observation(daily_observation_time(day), 4 + .01 * (i % 17)) for i, day in enumerate(days))
    return Series(observable_id, points, source or resolve(observable_id).source, "raw",
                  timestamp_basis=DAILY_DATE_CONVENTION, open_ended=open_ended)


def on_h15(hypothesis: Hypothesis, keep_fred: int | None = None) -> Hypothesis:
    """The same hypothesis with its legs re-pointed to the H.15 IDs (one leg kept on FRED when keep_fred names it)."""
    payload = hypothesis.model_dump(mode="json")
    for number, leg in enumerate(payload["legs"]):
        if number != keep_fred:
            leg["observable_id"] = H15[leg["observable_id"]]
    return Hypothesis.model_validate(payload)


def research_h15(published=None, frozen=None, replay=False, horizon=5) -> Hypothesis:
    published = published or ny(2025, 6, 10, 14)
    frozen = frozen or ny(2025, 6, 10, 17, 5)
    return on_h15(cmt_hypothesis(published, frozen, horizon=horizon, replay=replay, usage="research"))


def series_for(hypothesis: Hypothesis, **kwargs) -> dict:
    return {leg.observable_id: board_series(leg.observable_id, **kwargs) for leg in hypothesis.legs}


class GateTests(unittest.TestCase):
    """Which research legs the rule measures; every other date-only research leg keeps the timestamp gate."""

    def test_a_prospective_research_hypothesis_on_both_h15_yields_is_measured_under_the_rule(self):
        hypothesis = research_h15()
        result = evaluate(hypothesis, series_for(hypothesis), ny(2025, 7, 1, 12))
        self.assertEqual({leg["research_rule"] for leg in result["legs"]}, {RULE})
        self.assertTrue(all(leg["verdict"] in DECIDED for leg in result["legs"]), result["legs"])

    def test_fred_yields_keep_the_timestamp_gate(self):
        hypothesis = cmt_hypothesis(ny(2025, 6, 10, 14), ny(2025, 6, 10, 17, 5), usage="research")
        result = evaluate(hypothesis, {leg.observable_id: board_series(leg.observable_id, source="fred:test")
                                       for leg in hypothesis.legs}, ny(2025, 7, 1, 12))
        self.assertEqual({(leg["verdict"], leg["reason"]) for leg in result["legs"]}, {("unavailable", GATE)})
        self.assertFalse(any("research_rule" in leg for leg in result["legs"]))

    def test_a_replay_on_the_h15_yields_keeps_the_timestamp_gate(self):
        hypothesis = research_h15(replay=True)
        result = evaluate(hypothesis, series_for(hypothesis), ny(2025, 7, 1, 12))
        self.assertEqual({(leg["verdict"], leg["reason"]) for leg in result["legs"]}, {("unavailable", GATE)})
        self.assertFalse(any("research_rule" in leg for leg in result["legs"]))

    def test_a_hypothesis_mixing_an_h15_leg_with_a_fred_leg_keeps_the_gate_on_every_leg(self):
        hypothesis = on_h15(cmt_hypothesis(ny(2025, 6, 10, 14), ny(2025, 6, 10, 17, 5), usage="research"), keep_fred=1)
        series = {leg.observable_id: board_series(leg.observable_id, source=None if leg.observable_id.endswith("_h15")
                                                  else "fred:test") for leg in hypothesis.legs}
        result = evaluate(hypothesis, series, ny(2025, 7, 1, 12))
        self.assertEqual({(leg["verdict"], leg["reason"]) for leg in result["legs"]}, {("unavailable", GATE)})
        self.assertFalse(any("research_rule" in leg for leg in result["legs"]))

    def test_an_h15_id_measured_on_another_source_keeps_the_gate(self):
        hypothesis = research_h15()
        result = evaluate(hypothesis, series_for(hypothesis, source="fred:test"), ny(2025, 7, 1, 12))
        self.assertEqual({(leg["verdict"], leg["reason"]) for leg in result["legs"]}, {("unavailable", GATE)})

    def test_one_leg_measured_on_another_source_keeps_the_gate_on_every_leg(self):
        hypothesis = research_h15()
        series = series_for(hypothesis)
        secondary = next(leg for leg in hypothesis.legs if not leg.primary).observable_id
        series[secondary] = board_series(secondary, source="fred:test")
        result = evaluate(hypothesis, series, ny(2025, 7, 1, 12))
        self.assertEqual({(leg["verdict"], leg["reason"]) for leg in result["legs"]}, {("unavailable", GATE)})
        self.assertFalse(any("research_rule" in leg for leg in result["legs"]))

    def test_a_showcase_evaluation_carries_no_rule_marker(self):
        hypothesis = on_h15(cmt_hypothesis(ny(2025, 6, 10, 14), ny(2025, 6, 10, 17, 5)))
        result = evaluate(hypothesis, series_for(hypothesis), ny(2025, 7, 1, 12))
        self.assertFalse(any("research_rule" in leg for leg in result["legs"]))
        self.assertTrue(all(leg["verdict"] in DECIDED for leg in result["legs"]))

    def test_pending_is_reported_before_unavailable(self):
        hypothesis = research_h15()
        frozen = ny_date(hypothesis.frozen_at)
        cases = {"no date after the freeze date": [day for day in SESSIONS if day <= frozen],
                 "target not imported yet": [day for day in SESSIONS if day <= frozen + timedelta(days=3)]}
        for name, days in cases.items():
            with self.subTest(name):
                result = evaluate(hypothesis, series_for(hypothesis, days=days), ny(2025, 7, 1, 12))
                primary = next(leg for leg in result["legs"] if leg["primary"])
                self.assertEqual((primary["verdict"], primary["research_rule"]), ("pending", RULE))

    def test_a_holiday_inside_horizon_five_is_not_counted_as_an_observation(self):
        # Frozen Tuesday 17 June 2025: S is Wednesday 18 June; Juneteenth (Thursday 19 June) is a SIFMA holiday.
        juneteenth = date(2025, 6, 19)
        self.assertNotIn(juneteenth, SESSIONS)
        hypothesis = research_h15(ny(2025, 6, 17, 14), ny(2025, 6, 17, 17, 5))
        result = evaluate(hypothesis, series_for(hypothesis), ny(2025, 7, 1, 12))
        primary = next(leg for leg in result["legs"] if leg["primary"])
        score = SESSIONS.index(date(2025, 6, 18))
        self.assertEqual(ny_date(datetime.fromisoformat(primary["score_anchor"])), date(2025, 6, 18))
        self.assertEqual(ny_date(datetime.fromisoformat(primary["target_at"])), SESSIONS[score + 5])
        self.assertEqual(SESSIONS[score + 5], date(2025, 6, 26))


UTC = timezone.utc
# Each SYNTHETIC outcome package: the last date it states and its request (receipt follows one second later).
OUTCOMES = {"short": (date(2025, 6, 9), datetime(2025, 6, 9, 22, tzinfo=UTC)),  # Ends before the target.
            "same_day": (date(2025, 6, 11), datetime(2025, 6, 11, 22, tzinfo=UTC)),  # Received on the target date.
            "early": (date(2025, 6, 12), datetime(2025, 6, 12, 22, tzinfo=UTC)),
            "late": (date(2025, 6, 20), datetime(2025, 6, 20, 22, tzinfo=UTC))}
WAITING = ("evaluation_required", "package_unresolved", "pending")


def primary(result: dict) -> str:
    """The primary leg's verdict of one evaluation."""
    return next(leg for leg in result["legs"] if leg["primary"])["verdict"]


class LabelTests(Packages):
    """The headline label comes from the earliest-received package that covers the target, found in the inventory
    (the store's verified Board snapshots and the kept packages), never from the evaluations an operator chose to
    record. Later packages that change the result are revisions beside it (SYNTHETIC)."""

    def setUp(self):
        super().setUp()
        self.target = date(2025, 6, 11)  # Frozen 3 June: S is 4 June; the primary (10-year, up, horizon 5) targets it.
        self.hypothesis = h15_hypothesis(usage="research")
        baseline = self.keep(date(2025, 6, 2), BASELINE_REQUEST)
        self.baseline = self.run_package(baseline, moment=BASELINE_REQUEST + timedelta(hours=1))["snapshot_id"]
        connection = open_store(self.db)
        try:
            self.identity = freeze(connection, self.hypothesis, FROZEN, self.baseline)
        finally:
            connection.close()
        self.packages, self.snapshots = {}, {}
        start_ten = float(synthetic_pair(date(2025, 6, 4))[1])
        self.up, self.down = f"{start_ten + .80:.2f}", f"{start_ten - .80:.2f}"  # The target's 10-year value.

    def hold(self, name: str, ten: str | None = None, imported: bool = True, start: date = FIRST) -> str:
        """Keep one outcome package (its target 10-year text replaced when ten is given), imported unless told not."""
        through, requested = OUTCOMES[name]
        overrides = {self.target: (synthetic_pair(self.target)[0], ten)} if ten is not None else None
        self.packages[name] = self.keep(through, requested, overrides)
        if imported:
            self.load(name, start)
        return self.packages[name]

    def load(self, name: str, start: date = FIRST) -> str:
        moment = OUTCOMES[name][1] + timedelta(hours=1)
        self.snapshots[name] = self.run_package(self.packages[name], start, moment)["snapshot_id"]
        return self.snapshots[name]

    def record(self, name: str, clock: datetime | None = None) -> dict:
        """Evaluate on one outcome snapshot and record it, as an operator would."""
        clock = clock or OUTCOMES[name][1] + timedelta(days=1)
        connection = open_store(self.db)
        try:
            result = evaluate_bound(connection, self.identity, self.snapshots[name], clock)
            save_evaluation(connection, self.identity, result, clock)
            return result
        finally:
            connection.close()

    def legacy(self, name: str, clock: datetime | None = None) -> dict:
        """Evaluate on one outcome snapshot as main 14535d28 did before the rule, and record it: the timestamp gate on
        every leg and no rule marker, under the same rules hash (the rule left the rules unchanged)."""
        clock = clock or OUTCOMES[name][1] + timedelta(hours=12)
        connection = open_store(self.db)
        try:
            with mock.patch.object(h15_research, "exempt", return_value=False):
                result = evaluate_bound(connection, self.identity, self.snapshots[name], clock)
            save_evaluation(connection, self.identity, result, clock)
            return result
        finally:
            connection.close()

    def assert_before_the_rule(self, result: dict):
        """A record as main 14535d28 made it: unavailable under the timestamp gate on every leg, with no marker."""
        self.assertEqual({(leg["verdict"], leg["reason"], leg.get("research_rule")) for leg in result["legs"]},
                         {("unavailable", GATE, None)})

    def board(self, packages_dir: Path | None = None) -> dict:
        connection = connect_read_only(self.db)
        try:
            return h15_research.summary(connection, read_evaluations(self.db), Rules().hash,
                                        packages_dir or self.market)
        finally:
            connection.close()

    def result(self, packages_dir: Path | None = None) -> dict:
        board = self.board(packages_dir)
        self.assertEqual(board["hypotheses"], 1)
        return board["results"][0]

    def corrupt(self, name: str) -> bytes:
        """Append one byte to a kept package's file, leaving any snapshot imported from it untouched; returns the
        original bytes."""
        package = self.writable(self.folder(self.packages[name]) / market_package.PACKAGE_FILE)
        original = package.read_bytes()
        package.write_bytes(original + b"\0")
        return original

    def assert_blocked_by_corruption(self, result: dict, name: str):
        self.assertEqual((result["state"], [(item["package_id"], item["status"]) for item in result["packages"]]),
                         ("package_unresolved", [(self.packages[name], "does_not_verify")]))
        self.assertIn("does not verify", result["packages"][0]["needs"])
        self.assertNotIn("label", result)

    def received(self, name: str) -> str:
        return (OUTCOMES[name][1] + timedelta(seconds=1)).isoformat()

    def assert_label(self, result: dict, label: str, name: str, revisions: list[tuple[str, str]],
                     package_status: str = "verified"):
        self.assertEqual((result["state"], result["label"], result["outcome_snapshot"], result["package_id"],
                          result["received_at"], result["package_status"]),
                         ("labelled", label, self.snapshots[name], self.packages[name], self.received(name),
                          package_status))
        self.assertEqual([(item["outcome_snapshot"], item["verdict"]) for item in result["revisions"]],
                         [(self.snapshots[later], verdict) for later, verdict in revisions])

    def test_the_first_covering_package_labels_when_it_is_the_only_one(self):
        self.hold("early", self.up)
        self.record("early")
        self.assert_label(self.result(), "supported", "early", [])

    def test_a_later_result_is_never_the_headline_while_the_first_covering_snapshot_is_unevaluated(self):
        # The review's sequence: both snapshots are held; the late one is evaluated first, then the early one.
        self.hold("early", self.up)
        self.hold("late", self.down)
        self.assertEqual(primary(self.record("late")), "contradicted")
        board = self.board()
        result = board["results"][0]
        self.assertEqual((result["state"], result["outcome_snapshot"], result["package_id"], result["received_at"]),
                         ("evaluation_required", self.snapshots["early"], self.packages["early"],
                          self.received("early")))
        self.assertNotIn("label", result)
        self.assertNotIn("contradicted", json.dumps(result))  # The later result is not shown as the headline.
        self.assertEqual((board["counts"]["evaluation_required"], board["counts"]["contradicted"],
                          board["eligible_primary_legs"]), (1, 0, 0))
        self.record("early")  # No new market data: the held early snapshot is evaluated.
        self.assert_label(self.result(), "supported", "early", [("late", "contradicted")])

    def test_both_evaluation_orders_give_one_label_and_one_revision(self):
        orders = {"early first": ["early", "late"], "late first": ["late", "early"]}
        boards = {}
        for name, order in orders.items():
            with self.subTest(name):
                self.setUp()  # A new temporary store and the same packages.
                self.hold("early", self.up)
                self.hold("late", self.down)
                for step, package in enumerate(order):
                    self.record(package, datetime(2025, 6, 22 + step, tzinfo=UTC))
                rows = read_evaluations(self.db)
                self.assertEqual([row["snapshots"]["outcome"] for row in rows],
                                 [self.snapshots[package] for package in order])
                board = boards[name] = self.board()
                self.assert_label(board["results"][0], "supported", "early", [("late", "contradicted")])
                # Never pooled: the research scoreboard does not count a hypothesis under the rule.
                self.assertEqual(scoreboard(rows, "prospective", Rules().hash)["hypotheses"], 0)
        first, second = boards.values()
        self.assertEqual((first["counts"], first["eligible_primary_legs"]), (second["counts"], 1))

    def test_an_earlier_package_that_ends_before_the_target_neither_labels_nor_holds_the_label_back(self):
        self.hold("short")
        self.hold("early", self.up)
        self.assertEqual(primary(self.record("short")), "pending")
        self.record("early")
        self.assert_label(self.result(), "supported", "early", [])

    def test_an_unavailable_observation_in_the_first_covering_package_is_the_label(self):
        self.hold("early", "ND")  # The Board states no 10-year value for the target date.
        self.hold("late", self.down)
        self.assertEqual(primary(self.record("late")), "contradicted")
        self.assertEqual(self.result()["state"], "evaluation_required")
        self.assertEqual(primary(self.record("early")), "unavailable")
        board = self.board()
        self.assert_label(board["results"][0], "unavailable", "early", [("late", "contradicted")])
        self.assertEqual((board["counts"]["unavailable"], board["eligible_primary_legs"]), (1, 0))

    def test_a_record_made_before_the_rule_is_never_the_headline(self):
        # The review's case 1: main 14535d28 evaluated the first covering snapshot under the timestamp gate.
        self.hold("early", self.up)
        self.assert_before_the_rule(self.legacy("early"))
        rows = read_evaluations(self.db)
        board = self.board()
        result = board["results"][0]
        self.assertEqual((result["state"], result["outcome_snapshot"]), ("evaluation_required", self.snapshots["early"]))
        self.assertNotIn("label", result)
        self.assertEqual((board["counts"]["unavailable"], board["counts"]["evaluation_required"]), (0, 1))
        self.assertEqual(read_evaluations(self.db), rows)  # The summary only reads: the old record stays as it was.

    def test_an_evaluation_under_the_rule_labels_beside_a_record_made_before_it(self):
        # The review's case 2: the same snapshot evaluated again under the rule.
        self.hold("early", self.up)
        self.legacy("early")
        evaluated = self.record("early")
        self.assertEqual({leg["research_rule"] for leg in evaluated["legs"]}, {RULE})
        result = self.result()
        self.assert_label(result, "supported", "early", [])
        rows = read_evaluations(self.db)
        self.assertEqual([primary(row) for row in rows], ["unavailable", "supported"])  # Both kept, unchanged.
        self.assertEqual(result["evaluation_as_of"], rows[1]["as_of"])

    def test_a_record_made_before_the_rule_is_never_a_revision(self):
        # The review's case 3: a later snapshot whose verdict under the rule is contradicted.
        self.hold("early", self.up)
        self.hold("late", self.down)
        self.record("early")
        self.assert_before_the_rule(self.legacy("late"))
        self.assert_label(self.result(), "supported", "early", [])
        self.assertEqual(primary(self.record("late")), "contradicted")
        self.assert_label(self.result(), "supported", "early", [("late", "contradicted")])

    def test_records_made_before_the_rule_never_enter_its_counts_or_rates(self):
        self.hold("early", self.up)
        self.hold("late", self.down)
        for name in ("early", "late"):
            self.legacy(name)
            self.record(name)
        board = self.board()
        self.assert_label(board["results"][0], "supported", "early", [("late", "contradicted")])
        self.assertEqual({state: count for state, count in board["counts"].items() if count}, {"supported": 1})
        self.assertEqual((board["eligible_primary_legs"], board["rates"]),
                         (1, {"supported": 1.0, "contradicted": 0.0, "inconclusive": 0.0}))

    def test_a_record_with_a_missing_foreign_or_partial_rule_marker_is_never_read(self):
        markers = {"missing": (None, None), "another rule": ("daily-h15-research-0.2", "daily-h15-research-0.2"),
                   "on the primary leg only": (RULE, None), "on the secondary leg only": (None, RULE),
                   "two different rules": (RULE, "daily-h15-research-0.2")}
        for name, (on_primary, on_secondary) in markers.items():
            with self.subTest(name):
                self.setUp()  # A new temporary store and the same packages.
                self.hold("early", self.up)
                clock = OUTCOMES["early"][1] + timedelta(days=1)
                connection = open_store(self.db)
                try:
                    result = evaluate_bound(connection, self.identity, self.snapshots["early"], clock)
                    self.assertEqual(primary(result), "supported")
                    for leg in result["legs"]:
                        marker = on_primary if leg["primary"] else on_secondary
                        leg.pop("research_rule", None)
                        if marker is not None:
                            leg["research_rule"] = marker
                    save_evaluation(connection, self.identity, result, clock)
                finally:
                    connection.close()
                board = self.board()
                self.assertEqual(board["results"][0]["state"], "evaluation_required")
                self.assertEqual((board["counts"]["supported"], board["eligible_primary_legs"]), (0, 0))

    def test_an_unavailable_verdict_under_the_rule_stays_the_label_beside_a_record_made_before_it(self):
        self.hold("early", "ND")  # The Board states no 10-year value for the target date.
        self.legacy("early")
        evaluated = self.record("early")
        leg = next(item for item in evaluated["legs"] if item["primary"])
        self.assertEqual((leg["verdict"], leg["research_rule"]), ("unavailable", RULE))
        self.assertNotEqual(leg["reason"], GATE)
        result = self.result()
        self.assert_label(result, "unavailable", "early", [])
        self.assertEqual(result["evaluation_as_of"], read_evaluations(self.db)[1]["as_of"])  # The rule's record.

    def test_a_kept_package_not_usable_in_the_store_holds_the_label_back_until_it_is_imported(self):
        cases = {"not imported": {"imported": False},
                 "imported from after the publication date": {"start": date(2025, 6, 5)}}
        for name, options in cases.items():
            with self.subTest(name):
                self.setUp()
                self.hold("early", self.up, **options)
                self.hold("late", self.down)
                self.record("late")
                result = self.result()
                self.assertEqual((result["state"], [item["package_id"] for item in result["packages"]]),
                                 ("package_unresolved", [self.packages["early"]]))
                self.assertIn("from on or before 2025-06-03", result["packages"][0]["needs"])
                self.assertNotIn("contradicted", json.dumps(result))
                self.load("early")
                self.assertEqual(self.result()["state"], "evaluation_required")
                self.record("early")
                self.assert_label(self.result(), "supported", "early", [("late", "contradicted")])

    def test_a_kept_package_not_validated_or_not_verifying_holds_the_label_back(self):
        self.hold("late", self.down)
        self.record("late")
        through, requested = OUTCOMES["early"]
        self.packages["early"] = self.keep(through, requested, {self.target: (synthetic_pair(self.target)[0], self.up)},
                                           validate=False)
        for case, needs in (("not validated", "validate it"), ("not verifying", "does not verify")):
            with self.subTest(case):
                if case == "not verifying":
                    package = self.writable(self.folder(self.packages["early"]) / market_package.PACKAGE_FILE)
                    package.write_bytes(package.read_bytes() + b"\0")
                result = self.result()
                self.assertEqual((result["state"], [item["package_id"] for item in result["packages"]]),
                                 ("package_unresolved", [self.packages["early"]]))
                self.assertIn(needs, result["packages"][0]["needs"])
                self.assertNotIn("contradicted", json.dumps(result))

    def test_a_kept_package_corrupted_after_import_and_evaluation_blocks_the_headline(self):
        # The review's case: the imported snapshot still verifies, but the package it was built from does not.
        self.hold("early", self.up)
        self.hold("late", self.down)
        self.record("early")
        self.record("late")
        self.assert_label(self.result(), "supported", "early", [("late", "contradicted")])
        self.corrupt("early")
        connection = open_store(self.db)
        try:
            verify_snapshot(connection, self.snapshots["early"])  # The snapshot alone still verifies.
        finally:
            connection.close()
        self.assert_blocked_by_corruption(self.result(), "early")

    def test_a_kept_package_corrupted_before_evaluation_blocks_the_headline(self):
        self.hold("early", self.up)
        self.hold("late", self.down)
        self.corrupt("early")
        self.record("late")
        self.assert_blocked_by_corruption(self.result(), "early")
        self.record("early")  # Evaluation reads the store, so it runs; the headline still waits.
        self.assert_blocked_by_corruption(self.result(), "early")

    def test_restoring_the_original_package_lifts_the_block(self):
        self.hold("early", self.up)
        self.hold("late", self.down)
        self.record("early")
        self.record("late")
        original = self.corrupt("early")
        self.assert_blocked_by_corruption(self.result(), "early")
        (self.folder(self.packages["early"]) / market_package.PACKAGE_FILE).write_bytes(original)
        self.assert_label(self.result(), "supported", "early", [("late", "contradicted")])

    def test_a_later_corrupted_package_does_not_block_and_its_revision_says_so(self):
        self.hold("early", self.up)
        self.hold("late", self.down)
        self.record("early")
        self.record("late")
        self.corrupt("late")  # Received after the first covering package: it cannot determine the first result.
        result = self.result()
        self.assert_label(result, "supported", "early", [("late", "contradicted")])
        self.assertEqual(result["revisions"][0]["package_status"], "does_not_verify")

    def test_a_verified_snapshot_whose_package_is_outside_the_inventory_labels_and_says_so(self):
        # Missing evidence is not corrupted evidence: the snapshot's own copy verifies, and the result names the gap.
        self.hold("early", self.up)
        self.hold("late", self.down)
        self.record("early")
        self.record("late")
        elsewhere = self.root / "another-market-context"  # A declared folder that keeps neither package.
        board = self.board(elsewhere)
        result = board["results"][0]
        self.assert_label(result, "supported", "early", [("late", "contradicted")], "outside_inventory")
        self.assertEqual(result["revisions"][0]["package_status"], "outside_inventory")
        self.assertEqual({(item["package_id"], item["kept"], item["status"]) for item in board["inventory"]["packages"]
                          if item["package_id"] in (self.packages["early"], self.packages["late"])},
                         {(self.packages["early"], False, "outside_inventory"),
                          (self.packages["late"], False, "outside_inventory")})
        self.corrupt("early")  # The same package kept, but corrupted, in the declared folder: that blocks.
        self.assert_blocked_by_corruption(self.result(), "early")

    def test_a_kept_package_that_ends_before_the_target_holds_the_label_back_until_it_is_imported(self):
        # The inventory boundary: a package that is not imported is judged by its records only, and it states dates
        # after the freeze date, so it may hold the target until the store shows it does not.
        self.hold("short", imported=False)
        self.hold("early", self.up)
        self.record("early")
        result = self.result()
        self.assertEqual((result["state"], result["packages"][0]["package_id"]),
                         ("package_unresolved", self.packages["short"]))
        self.load("short")
        self.assert_label(self.result(), "supported", "early", [])

    def test_a_covering_package_evaluated_before_its_target_date_ended_still_needs_an_evaluation(self):
        self.hold("same_day", self.up)  # Received at 18:00 in New York on the target date, it states the target.
        self.assertEqual(primary(self.record("same_day", datetime(2025, 6, 12, 1, tzinfo=UTC))),
                         "pending")  # 21:00 in New York: the target date has not ended.
        self.assertEqual((self.result()["state"], self.result()["outcome_snapshot"]),
                         ("evaluation_required", self.snapshots["same_day"]))
        self.record("same_day", datetime(2025, 6, 12, 12, tzinfo=UTC))
        self.assert_label(self.result(), "supported", "same_day", [])

    def test_a_snapshot_that_does_not_verify_is_never_used_and_holds_the_label_back(self):
        self.hold("early", self.up)
        self.hold("late", self.down)
        self.record("early")
        self.record("late")
        writer = sqlite3.connect(self.db)
        writer.execute("DROP TRIGGER market_observations_no_update")
        writer.execute("UPDATE market_observations SET value = value + 1 WHERE snapshot_id=? AND date=?",
                       (self.snapshots["early"], self.target.isoformat()))
        writer.commit()
        writer.close()
        result = self.result()
        self.assertEqual((result["state"], [item["package_id"] for item in result["packages"]]),
                         ("package_unresolved", [self.packages["early"]]))
        self.assertIn("does not verify", result["packages"][0]["needs"])

    def test_no_package_covering_the_target_leaves_the_hypothesis_pending(self):
        board = self.board()  # Frozen, nothing evaluated: the hypothesis is counted all the same.
        self.assertEqual((board["hypotheses"], board["results"][0]["state"]), (1, "pending"))
        self.hold("short")
        self.record("short")
        board = self.board()
        self.assertEqual((board["results"][0]["state"], board["counts"]["pending"]), ("pending", 1))
        self.assertEqual(set(WAITING) | set(h15_research.DECIDED), set(board["counts"]))

    # The combined report: the ordinary research summaries never hold a hypothesis the rule's summary holds.

    def combined(self, extra: list[dict] = ()) -> dict:
        """The combined report of `scoreboard --rules-hash` on this store's records and ``extra`` records."""
        connection = connect_read_only(self.db)
        try:
            return h15_research.scoreboards(connection, read_evaluations(self.db) + list(extra), Rules().hash,
                                            self.market)
        finally:
            connection.close()

    def outside(self, identity: str, story: str, replay: bool = False, marker: dict | None = None) -> dict:
        """A research record of a hypothesis outside the rule (SYNTHETIC): the FRED yields, or the H.15 yields in replay,
        unavailable under the timestamp gate. ``marker`` maps leg IDs to a value written as their research_rule."""
        hypothesis = cmt_hypothesis(ny(2025, 6, 10, 14), ny(2025, 6, 10, 17, 5), replay=replay, usage="research")
        hypothesis = (on_h15(hypothesis) if replay else hypothesis).model_copy(update={"story_id": story})
        row = {"hypothesis_id": identity, **evaluate(hypothesis, series_for(hypothesis), ny(2025, 7, 1, 12))}
        for leg in row["legs"]:
            if marker and leg["leg_id"] in marker:
                leg["research_rule"] = marker[leg["leg_id"]]
        return row

    def assert_apart(self, report: dict, outside_rows: list[dict]):
        """The rule's summary holds the rule's hypothesis, and each ordinary summary is exactly the one built from the
        records of hypotheses outside the rule, with any marker on them disregarded."""
        unmarked = json.loads(json.dumps(outside_rows))
        for row in unmarked:
            for leg in row["legs"]:
                leg.pop("research_rule", None)
        for kind in ("prospective", "replay"):
            board = {key: value for key, value in report[kind].items() if key != "summarised_apart"}
            self.assertEqual(board, scoreboard(unmarked, kind, Rules().hash), kind)
            self.assertEqual(report[kind].get("summarised_apart"), {"rule": RULE, "hypotheses": 1}, kind)
        self.assertEqual([item["hypothesis_id"] for item in report[RULE]["results"]], [self.identity])

    def test_a_hypothesis_whose_only_record_was_made_before_the_rule_is_in_the_rule_summary_alone(self):
        # The owner's case 1: a record made before the rule, and none under it.
        self.hold("early", self.up)
        self.legacy("early")
        report = self.combined()
        self.assert_apart(report, [])
        self.assertEqual(report[RULE]["counts"]["evaluation_required"], 1)
        # Standalone, without the inventory (the demo), the ordinary scoreboard cannot tell: it counts the record.
        self.assertEqual(scoreboard(read_evaluations(self.db), "prospective", Rules().hash)["counts"]["unavailable"], 1)

    def test_a_hypothesis_with_records_before_and_under_the_rule_is_in_the_rule_summary_alone(self):
        # The owner's case 2: a record made before the rule and a valid one under it.
        self.hold("early", self.up)
        self.legacy("early")
        self.record("early")
        report = self.combined()
        self.assert_apart(report, [])
        self.assertEqual((report[RULE]["counts"]["supported"], report[RULE]["results"][0]["label"]), (1, "supported"))

    def test_a_hypothesis_in_any_waiting_state_under_the_rule_is_never_in_the_ordinary_summary(self):
        cases = {"evaluation required, nothing recorded": ("evaluation_required", lambda: self.hold("early", self.up)),
                 "evaluation required, a record made before the rule": (
                     "evaluation_required", lambda: (self.hold("early", self.up), self.legacy("early"))),
                 "package unresolved": ("package_unresolved", lambda: (
                     self.hold("early", self.up, imported=False), self.hold("late", self.down), self.legacy("late"),
                     self.record("late"))),
                 "pending, nothing held": ("pending", lambda: None),
                 "pending, a record made before the rule": ("pending", lambda: (self.hold("short"),
                                                                                self.legacy("short")))}
        for name, (state, steps) in cases.items():
            with self.subTest(name):
                self.setUp()  # A new temporary store and the same packages.
                steps()
                report = self.combined()
                self.assertEqual(report[RULE]["results"][0]["state"], state)
                self.assert_apart(report, [])

    def test_unrelated_research_and_replay_stay_in_the_ordinary_summaries(self):
        self.hold("early", self.up)
        self.legacy("early")
        self.record("early")
        others = [self.outside("fred-research", "fred-story"),
                  self.outside("h15-replay", "replay-story", replay=True)]
        report = self.combined(others)
        self.assertEqual((report["prospective"]["hypotheses"], report["replay"]["hypotheses"]), (1, 1))
        self.assert_apart(report, others)

    def test_a_foreign_partial_or_malformed_marker_never_moves_a_hypothesis_between_summaries(self):
        self.hold("early", self.up)
        clock = OUTCOMES["early"][1] + timedelta(days=1)
        connection = open_store(self.db)
        try:  # The rule's hypothesis, recorded with markers the rule never reads.
            for step, markers in enumerate(({}, {"primary": "another-rule", "secondary": "another-rule"},
                                            {"primary": RULE})):
                result = evaluate_bound(connection, self.identity, self.snapshots["early"], clock + timedelta(hours=step))
                for leg in result["legs"]:
                    leg.pop("research_rule", None)
                    if leg["leg_id"] in markers:
                        leg["research_rule"] = markers[leg["leg_id"]]
                save_evaluation(connection, self.identity, result, clock + timedelta(hours=step))
        finally:
            connection.close()
        others = [self.outside("foreign", "story-1", marker={"primary": "another-rule", "secondary": "another-rule"}),
                  self.outside("partial", "story-2", marker={"primary": RULE}),
                  self.outside("malformed", "story-3", marker={"secondary": 7})]
        report = self.combined(others)
        self.assertEqual(report[RULE]["results"][0]["state"], "evaluation_required")
        self.assertEqual(report["prospective"]["hypotheses"], 3)  # Unrelated research is never suppressed by a marker.
        self.assert_apart(report, others)

    def test_counts_rates_and_story_groups_count_only_hypotheses_outside_the_rule(self):
        self.hold("early", self.up)
        self.hold("late", self.down)
        for name in ("early", "late"):
            self.legacy(name)
            self.record(name)
        rule_record = next(row for row in read_evaluations(self.db) if primary(row) == "supported")
        decided = json.loads(json.dumps({**rule_record, "hypothesis_id": "decided-outside", "story_id": "outside-1"}))
        for leg in decided["legs"]:
            leg.pop("research_rule")  # SYNTHETIC: research outside the rule with a decided primary verdict.
        others = [decided, self.outside("fred-1", "outside-1"), self.outside("fred-2", "outside-2")]
        report = self.combined(others)
        board = report["prospective"]
        self.assertEqual((board["hypotheses"], board["story_groups"], board["eligible_primary_legs"]), (3, 2, 1))
        self.assertEqual(({state: n for state, n in board["counts"].items() if n}, board["rates"]["supported"]),
                         ({"supported": 1, "unavailable": 2}, 1.0))
        self.assertEqual((report[RULE]["counts"]["supported"], report[RULE]["rates"]["supported"]), (1, 1.0))
        self.assert_apart(report, others)

    def test_the_scoreboard_command_reads_the_inventory_and_writes_nothing(self):
        self.hold("early", self.up)
        self.hold("late", self.down)
        command = [sys.executable, "-m", "second_order", "scoreboard", "--db", self.db, "--rules-hash", Rules().hash,
                   "--packages-dir", str(self.market)]

        def scoreboard_command() -> dict:
            before = (Path(self.db).read_bytes(), snapshot(self.market))
            reply = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=60)
            self.assertEqual(reply.returncode, 0, reply.stderr)
            self.assertEqual((Path(self.db).read_bytes(), snapshot(self.market)), before)
            return json.loads(reply.stdout)

        self.legacy("late")  # A record made before the rule: the ordinary summary still never holds the hypothesis.
        self.record("late")
        first = scoreboard_command()
        self.assertEqual((first["prospective"]["hypotheses"], first["replay"]["hypotheses"]), (0, 0))
        self.assertEqual(first["prospective"]["summarised_apart"], {"rule": RULE, "hypotheses": 1})
        self.assertEqual((first[RULE]["hypotheses"], first[RULE]["results"][0]["state"]), (1, "evaluation_required"))
        self.assertEqual(first[RULE]["inventory"]["packages_dir"], str(self.market))
        self.record("early")
        second = scoreboard_command()[RULE]
        self.assertEqual((second["counts"]["supported"], second["results"][0]["label"],
                          second["results"][0]["revisions"][0]["verdict"]), (1, "supported", "contradicted"))

    def test_readiness_measures_the_rule_legs_and_keeps_the_gate_for_fred(self):
        self.hold("late", self.down)
        connection = open_store(self.db)
        try:
            outcome, baseline = load_snapshot(connection, self.snapshots["late"]), load_snapshot(connection,
                                                                                                 self.baseline)
        finally:
            connection.close()
        moment = datetime(2025, 6, 22, tzinfo=UTC)
        states = {leg.id: leg_readiness(self.hypothesis, leg, baseline, outcome, moment) for leg in self.hypothesis.legs}
        self.assertEqual({entry["state"] for entry in states.values()}, {"ready"})
        mixed = h15_hypothesis(usage="research", mixed=True)
        h15_leg = next(leg for leg in mixed.legs if leg.observable_id.endswith("_h15"))
        entry = leg_readiness(mixed, h15_leg, baseline, outcome, moment)
        self.assertEqual(entry["state"], "missing_values")
        self.assertIn("research requires verified observation timestamps", entry["detail"])

if __name__ == "__main__":
    unittest.main()
