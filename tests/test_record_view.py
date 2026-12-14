"""The call record's read (call-record-view-0.1): every EIA round's whole read with its stage, newest week first, and
the counts of the first five stages, known or not known with the reason. Every world is SYNTHETIC, in a temporary
folder; every text of the owner's is a marked test value."""
from datetime import datetime, timezone
import hashlib
import inspect
import json
import tempfile
import dataclasses
import unittest
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

from second_order import event_chain_evidence, follow_ups, record_view
from second_order.fuels_round_notes import ROUNDS
from second_order.fuels_round_view import RoundFolders, round_view
from second_order.fuels_weekly_snapshots import load_weekly
from second_order.fuels_weekly_sources import CONTENT_DIR
from second_order.record_view import (AIM, COUNTED, COUNTS_UNKNOWN, ROUNDS_NOT_CONFIGURED, STAGES, VIEW_VERSION,
                                      RecordFolders, stage, view)
from second_order.record_view import PILOT_NOT_READ

from test_pilot_ledger import LedgerHarness, case_form
from test_pilot_rehearsal import FREEZE_AT

from round_world import (CLOCK_FILE, RECORD_WEEKS, ROUND_1, ROUND_2, ROUND_3, ROUND_4, ROUND_5, STANDING_FILE,
                         TRIAL_FILE, Clock, write_browser_world, write_record_world, write_standing, write_weekly)

UTC = timezone.utc
NOW = datetime(2026, 11, 26, 12, tzinfo=UTC)
WORLD_STAGES = {ROUND_5: "open", ROUND_4: "waiting_for_figure", ROUND_3: "missed", ROUND_2: "with_verdict",
                ROUND_1: "waiting_for_verdict"}
ALL_WORDS = ["held", "did_not_hold", "partly", "cant_judge"]
NOT_KNOWN = {"with_verdict": None, "waiting_for_verdict": None, "waiting_for_figure": None, "open": None,
             "missed": None}
TOP_KEYS = {"view_version", "provider_called", "read_at", "aim", "counts", "rounds", "notes", "showcase"}


def counts(with_verdict: int, waiting_for_verdict: int, waiting_for_figure: int, open_: int, missed: int) -> dict:
    return {"state": "known", "problem": None, "with_verdict": with_verdict, "waiting_for_verdict": waiting_for_verdict,
            "waiting_for_figure": waiting_for_figure, "open": open_, "missed": missed}


def record_folders(root: Path, rounds: RoundFolders | None) -> RecordFolders:
    """The call record's folders: `rounds`, and for every other source a folder below `root` that does not exist."""
    copper = event_chain_evidence.Folders(*(root / "copper" / name for name in (
        "theses", "thesis-sources", "metals", "metals-sources", "research", "company-sources", "records")))
    return RecordFolders(rounds=rounds, follow_ups=root / "follow-ups", inbox=root / "inbox", copper=copper,
                         copper_notes=root / "copper-notes", event_follow=None, pilot=root / "fomc-pilot.json",
                         store=None)


def stages_of(reply: dict) -> list[tuple[str, str]]:
    """Each item's round id and stage, in the reply's order."""
    return [(item["read"]["round_id"], item["stage"]) for item in reply["rounds"]["items"]]


class RecordView(unittest.TestCase):
    """The record world (round_world.write_record_world) at 26 Nov 2026 12:00 UTC: round 5 open, round 4 waiting for a
    figure, round 3 missed, round 2 with a verdict, round 1 (release-note-0.1) waiting for a verdict."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.rounds, self.now = self.world("record")

    def world(self, name: str) -> tuple[RoundFolders, datetime]:
        return write_record_world(self.root / name, self.root / name / "release-rounds")

    def view(self, rounds: RoundFolders | None = None, now: datetime | None = None) -> dict:
        reply = view(record_folders(self.root / "other", rounds or self.rounds), Clock(now or self.now))
        self.assertEqual((reply["view_version"], reply["provider_called"]), (VIEW_VERSION, False))
        self.assertEqual(VIEW_VERSION, "call-record-view-0.1")
        return reply

    def stage_of(self, rounds: RoundFolders, round_id: str, now: datetime | None = None) -> tuple[str, dict]:
        read = round_view(rounds, round_id, now or self.now)
        return stage(read), read

    def test_stage_follows_the_first_rule_that_applies(self):
        self.assertEqual((self.now, (self.root / "record" / CLOCK_FILE).read_bytes()),
                         (NOW, b"2026-11-26T12:00:00+00:00"))
        for round_id, expected in WORLD_STAGES.items():
            with self.subTest(world="record", round_id=round_id):
                self.assertEqual(self.stage_of(self.rounds, round_id)[0], expected)
        with self.subTest(world="EIA's null held after an expectation"):
            rounds, _ = self.world("null")
            write_weekly(rounds.weekly, datetime(2026, 11, 26, 6, tzinfo=UTC),
                         {**RECORD_WEEKS, "2026-11-13": "97650", "2026-11-20": None})
            found, read = self.stage_of(rounds, ROUND_4)
            self.assertEqual((found, read["verdict_terms"]["words"]), ("waiting_for_verdict", ["cant_judge"]))
        with self.subTest(world="a round marked not held, with an expectation"):
            rounds, _ = self.world("not-held")
            write_standing(rounds.standing, not_held=[{"week_ending": "2026-11-20", "recorded_on": "2026-11-25",
                                                       "reason": "SYNTHETIC: EIA did not publish the week"}])
            found, read = self.stage_of(rounds, ROUND_4)
            self.assertIsNotNone(read["expectation_of_record"])
            self.assertEqual(found, "nothing_to_judge")
        with self.subTest(world="a proposed standing file"):
            rounds, _ = self.world("proposed")
            write_standing(rounds.standing, status="proposed")
            found, read = self.stage_of(rounds, ROUND_5)
            self.assertEqual((found, read["state"]), ("planned", "planned"))
        with self.subTest(world="the week already held before the scheduled time"):
            rounds, _ = self.world("already-held")
            write_weekly(rounds.weekly, datetime(2026, 11, 30, 6, tzinfo=UTC),
                         {**RECORD_WEEKS, "2026-11-13": "97650", "2026-11-20": "96800", "2026-11-27": "96100"})
            found, read = self.stage_of(rounds, ROUND_5, datetime(2026, 11, 30, 12, tzinfo=UTC))
            self.assertEqual((found, read["state"], read["missed"]), ("nothing_to_judge", "already_held", False))

    def test_counts_tally_the_counted_stages(self):
        self.assertEqual(STAGES, ("with_verdict", "waiting_for_verdict", "waiting_for_figure", "open", "missed",
                                  "planned", "nothing_to_judge"))
        self.assertEqual(COUNTED, STAGES[:5])
        reply = self.view()
        self.assertEqual(reply["counts"], counts(1, 1, 1, 1, 1))
        self.assertEqual(reply["aim"], {"calls": 8, "by": "2027-01-31"})
        self.assertEqual(AIM, {"calls": 8, "by": "2027-01-31"})
        write_standing(self.rounds.standing, status="proposed")  # planned rounds are listed, never counted
        reply = self.view()
        self.assertEqual(stages_of(reply), [(ROUND_5, "planned"), (ROUND_4, "waiting_for_figure"), (ROUND_3, "planned"),
                                            (ROUND_2, "with_verdict"), (ROUND_1, "waiting_for_verdict")])
        self.assertEqual(reply["counts"], counts(1, 1, 1, 0, 0))

    def test_each_item_embeds_the_round_read(self):
        reply = self.view(now=self.now.astimezone(ZoneInfo("America/New_York")))
        self.assertEqual(set(reply), TOP_KEYS | {"synthetic"})
        self.assertEqual((reply["read_at"], reply["synthetic"]), ("2026-11-26T12:00:00+00:00", True))
        self.assertEqual((reply["rounds"]["state"], reply["rounds"]["problem"]), ("ready", None))
        self.assertEqual(stages_of(reply), list(WORLD_STAGES.items()))
        items = reply["rounds"]["items"]
        for item in items:
            with self.subTest(round_id=item["read"]["round_id"]):
                self.assertEqual(set(item), {"stage", "refresh_due", "read"})
                self.assertIs(type(item["refresh_due"]), bool)
                self.assertEqual(item["read"], round_view(self.rounds, item["read"]["round_id"], self.now))
                self.assertEqual(item["stage"], stage(item["read"]))
        weeks = [item["read"]["round_id"][-10:] for item in items]
        self.assertTrue(all(newer > older for newer, older in zip(weeks, weeks[1:])), weeks)

    def test_an_unverifiable_ledger_leaves_the_counts_unknown(self):
        path = self.rounds.ledger / "000002.json"
        record = json.loads(path.read_bytes())
        record["text"] = "TEST VALUE, not the owner's view: the closing's words edited by hand."
        path.write_bytes(json.dumps(record, indent=1).encode("utf-8"))
        problem = follow_ups.ledger_of(self.rounds.ledger, ledger=ROUNDS)[1]["problem"]
        self.assertTrue(problem.startswith("The saved round notes"), problem)
        reply = self.view()
        self.assertEqual(reply["rounds"], {"state": "unreadable", "problem": problem, "items": []})
        self.assertEqual(reply["counts"], {"state": "not_known", "problem": COUNTS_UNKNOWN.format(reason=problem),
                                           **NOT_KNOWN})
        self.assertEqual(reply["counts"]["problem"], "The EIA round counts are not known: " + problem)
        self.assertEqual(set(reply), TOP_KEYS)

    def test_a_store_that_does_not_verify_withholds_but_keeps_the_stage(self):
        path = sorted(self.rounds.weekly.iterdir())[0]
        before = path.read_bytes()
        path.write_bytes(before.replace(b'"102824"', b'"102825"'))
        self.assertNotEqual(path.read_bytes(), before)
        loaded = load_weekly(self.rounds.weekly)
        self.assertEqual(loaded["state"], "changed")
        reply = self.view()
        self.assertEqual(stages_of(reply), [(ROUND_5, "open"), (ROUND_4, "waiting_for_figure"), (ROUND_3, "missed"),
                                            (ROUND_2, "with_verdict"), (ROUND_1, "waiting_for_figure")])
        for item in reply["rounds"]["items"]:
            with self.subTest(round_id=item["read"]["round_id"]):
                figure = item["read"]["figure"]
                self.assertEqual((figure["state"], figure["problem"], figure["first_value"]),
                                 ("withheld", loaded["problem"], None))
        self.assertEqual([item["read"]["round_id"] for item in reply["rounds"]["items"] if item["read"]["missed"]],
                         [ROUND_3])
        self.assertEqual(reply["counts"], counts(1, 0, 2, 1, 1))

    def refresh_of(self, reply: dict) -> dict[str, bool]:
        return {item["read"]["round_id"]: item["refresh_due"] for item in reply["rounds"]["items"]}

    def test_the_refresh_command_is_due_where_the_round_page_would_wait_for_the_figure(self):
        reply = self.view()
        states = {item["read"]["round_id"]: item["read"]["state"] for item in reply["rounds"]["items"]}
        self.assertEqual((states[ROUND_4], states[ROUND_3]), ("closed", "waiting"))
        # Round 4 is closed in words only, its expected time passed and nothing of the week held: due, as round 3's
        # missed week waiting for its figure is (unchanged); never for an open window or a figure held.
        self.assertEqual(self.refresh_of(reply), {ROUND_5: False, ROUND_4: True, ROUND_3: True, ROUND_2: False,
                                                  ROUND_1: False})

    def test_no_refresh_is_due_too_early_unpublished_for_a_null_or_for_another_remedy(self):
        with self.subTest(case="too early: the release moved after the clock, the round closed in words"):
            rounds, now = self.world("moved")
            write_standing(rounds.standing, moves=[{"week_ending": "2026-11-20", "to": "2026-11-27T10:30:00-05:00",
                                                    "reason": "SYNTHETIC: moved", "recorded_on": "2026-11-24"}])
            reply = self.view(rounds, now)
            item = next(one for one in reply["rounds"]["items"] if one["read"]["round_id"] == ROUND_4)
            self.assertEqual((item["read"]["state"], item["read"]["postponed"]), ("closed", True))
            self.assertIs(item["refresh_due"], False)
            self.assertIs(self.refresh_of(reply)[ROUND_3], True)
        with self.subTest(case="too early: the window still open when the round was closed in words"):
            rounds, _ = self.world("early")
            reply = self.view(rounds, datetime(2026, 11, 25, 12, tzinfo=UTC))
            self.assertEqual(self.refresh_of(reply)[ROUND_4], False)
        with self.subTest(case="unpublished: the schedule file marks the release not held"):
            rounds, now = self.world("not-held")
            write_standing(rounds.standing, not_held=[{"week_ending": "2026-11-20", "recorded_on": "2026-11-25",
                                                       "reason": "SYNTHETIC: EIA did not publish the week"}])
            self.assertEqual(self.refresh_of(self.view(rounds, now))[ROUND_4], False)
        with self.subTest(case="a published null: EIA's null held for the week"):
            rounds, now = self.world("null")
            write_weekly(rounds.weekly, datetime(2026, 11, 26, 6, tzinfo=UTC),
                         {**RECORD_WEEKS, "2026-11-13": "97650", "2026-11-20": None})
            reply = self.view(rounds, now)
            self.assertEqual((self.refresh_of(reply)[ROUND_4], self.refresh_of(reply)[ROUND_3]), (False, False))
        with self.subTest(case="another remedy: a weekly store that does not verify"):
            rounds, now = self.world("changed")
            path = sorted(rounds.weekly.iterdir())[0]
            path.write_bytes(path.read_bytes().replace(b'"102824"', b'"102825"'))
            self.assertEqual(set(self.refresh_of(self.view(rounds, now)).values()), {False})
        with self.subTest(case="another remedy: behind, a newer snapshot without the weeks"):
            rounds, _ = self.world("behind")
            write_weekly(rounds.weekly, datetime(2026, 12, 5, 6, tzinfo=UTC), RECORD_WEEKS)
            reply = self.view(rounds, datetime(2026, 12, 5, 12, tzinfo=UTC))
            states = {item["read"]["round_id"]: item["read"]["state"] for item in reply["rounds"]["items"]}
            self.assertEqual((states[ROUND_4], states[ROUND_3]), ("closed", "behind"))
            self.assertEqual((self.refresh_of(reply)[ROUND_4], self.refresh_of(reply)[ROUND_3]), (False, False))
            self.assertIs(self.refresh_of(reply)[ROUND_5], True)  # its week ended 8 days before: waiting, so due

    def test_a_closing_in_words_then_the_figure(self):
        found, read = self.stage_of(self.rounds, ROUND_4)
        self.assertEqual((found, read["thread"]["state"]), ("waiting_for_figure", "closed"))
        write_weekly(self.rounds.weekly, datetime(2026, 11, 26, 6, tzinfo=UTC),
                     {**RECORD_WEEKS, "2026-11-13": "97650", "2026-11-20": "96800"})
        reply = self.view()
        item = next(item for item in reply["rounds"]["items"] if item["read"]["round_id"] == ROUND_4)
        self.assertEqual((item["stage"], item["read"]["thread"]["state"]), ("waiting_for_verdict", "closed"))
        self.assertEqual((item["read"]["verdict_of_record"], item["read"]["verdict_terms"]["words"]),
                         (None, ALL_WORDS))
        self.assertEqual(reply["counts"], counts(1, 2, 0, 1, 1))

    def test_an_empty_history(self):
        world = self.root / "empty"  # the browser check's "standing" world: the approved trial and standing file
        world.mkdir()
        write_browser_world(world, "standing", world / "release-rounds")
        rounds = RoundFolders(trial=world / TRIAL_FILE, ledger=world / "release-rounds", weekly=world / "fuels-weekly",
                              content=CONTENT_DIR, standing=world / STANDING_FILE)
        self.assertFalse(rounds.ledger.exists())
        now = datetime.fromisoformat((world / CLOCK_FILE).read_text(encoding="ascii"))
        self.assertEqual(now, datetime(2026, 11, 12, 12, tzinfo=UTC))
        reply = self.view(rounds, now)
        self.assertEqual(stages_of(reply), [(ROUND_3, "open"), (ROUND_2, "missed"), (ROUND_1, "missed")])
        self.assertEqual(reply["counts"], counts(0, 0, 0, 1, 2))
        for name in COUNTED:
            with self.subTest(count=name):
                self.assertIs(type(reply["counts"][name]), int)
        self.assertEqual(reply["notes"]["items"], [])  # notes are listed apart, never counted
        self.assertEqual([source["source"] for source in reply["notes"]["sources"]],
                         ["follow_ups", "copper", "event_follow_ups"])
        self.assertEqual(set(reply), TOP_KEYS | {"synthetic"})

    def test_no_round_source_leaves_the_counts_unknown(self):
        reply = view(record_folders(self.root / "other", None), Clock(NOW))
        self.assertEqual(ROUNDS_NOT_CONFIGURED, "No EIA round source is configured on this server.")
        self.assertEqual(reply["rounds"], {"state": "not_configured", "problem": ROUNDS_NOT_CONFIGURED, "items": []})
        self.assertEqual(reply["counts"], {
            "state": "not_known", "problem": COUNTS_UNKNOWN.format(reason=ROUNDS_NOT_CONFIGURED), **NOT_KNOWN})
        self.assertEqual(reply["counts"]["problem"],
                         "The EIA round counts are not known: No EIA round source is configured on this server.")
        self.assertEqual(set(reply), TOP_KEYS)
        self.assertEqual((reply["view_version"], reply["provider_called"], reply["read_at"], reply["aim"]),
                         (VIEW_VERSION, False, "2026-11-26T12:00:00+00:00", AIM))

    def test_an_exception_that_escapes_names_its_class_only(self):
        with mock.patch.object(record_view, "every_round", side_effect=KeyError("SYNTHETIC secret detail")):
            reply = self.view()
        problem = "The rounds could not be read on this machine (KeyError)."
        self.assertEqual(reply["rounds"], {"state": "unreadable", "problem": problem, "items": []})
        self.assertEqual(reply["counts"], {"state": "not_known", "problem": COUNTS_UNKNOWN.format(reason=problem),
                                           **NOT_KNOWN})
        self.assertNotIn("secret", json.dumps(reply))

    def test_a_read_whose_round_id_does_not_parse_is_unreadable_not_raised(self):
        group = {"state": "ready", "problem": None, "reads": [{"round_id": "SYNTHETIC-not-a-round-id"}], "refresh_due": []}
        with mock.patch.object(record_view, "every_round", return_value=group):
            reply = self.view()
        problem = "The rounds could not be read on this machine (AttributeError)."
        self.assertEqual(reply["rounds"], {"state": "unreadable", "problem": problem, "items": []})
        self.assertEqual(reply["counts"], {"state": "not_known", "problem": COUNTS_UNKNOWN.format(reason=problem),
                                           **NOT_KNOWN})

    def test_reads_only_and_never_fetches(self):
        def hashes() -> dict:
            return {path.relative_to(self.root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                    for path in self.root.rglob("*") if path.is_file()}

        before = hashes()
        self.assertIn("record/release-rounds/000006.json", before)
        with mock.patch("socket.socket", side_effect=AssertionError("a read opened a socket")):
            reply = self.view()
        self.assertEqual(hashes(), before)
        self.assertEqual(reply["counts"], counts(1, 1, 1, 1, 1))
        source = inspect.getsource(record_view)
        for name in ("httpx", "socket", "fuels_eia", "fuels_weekly_eia", "urllib.request"):
            with self.subTest(name=name):
                self.assertNotIn(name, source)


class Showcase(LedgerHarness):
    """The FOMC pilot beside the rounds: its ledger read-only, apart, never counted, never naming the store."""
    NOW = datetime(2026, 12, 12, 12, tzinfo=UTC)

    def setUp(self):
        super().setUp()
        self.rounds, _ = write_record_world(self.root / "record", self.root / "record" / "release-rounds")

    def read_view(self, pilot: Path | None = None) -> dict:
        folders = dataclasses.replace(record_folders(self.root / "other", self.rounds),
                                      pilot=pilot or self.definition(), store=self.store)
        return view(folders, Clock(self.NOW))

    def test_the_pilot_is_apart_and_never_counted(self):
        reply = self.read_view()
        pilot = reply["showcase"]["pilot"]
        self.assertEqual((reply["showcase"]["state"], reply["showcase"]["problem"]), ("ready", None))
        self.assertEqual((pilot["statements"][0]["date"], pilot["statements"][0]["state"]), ("2026-12-09", "missed"))
        self.assertEqual(reply["counts"]["missed"],
                         [item["stage"] for item in reply["rounds"]["items"]].count("missed"))
        self.assertEqual(set(pilot), {"ledger_version", "status", "phase", "today_new_york", "statements"})
        self.assertEqual(pilot["today_new_york"], "2026-12-12")

    def test_the_reply_never_names_the_store(self):
        self.store.parent.mkdir(parents=True, exist_ok=True)
        reply = self.read_view()
        for key in ("store", "counts", "unmatched"):
            self.assertNotIn(key, reply["showcase"]["pilot"])
        self.assertNotIn(str(self.store), json.dumps(reply))

    def test_a_case_links_to_its_hypothesis(self):
        baseline = self.baseline_for_night()
        case = self.freeze_form(baseline, case_form(), FREEZE_AT)
        before = hashlib.sha256(self.store.read_bytes()).hexdigest()
        reply = self.read_view()
        row = reply["showcase"]["pilot"]["statements"][0]
        self.assertEqual((row["state"], row["case"], row["path"]), ("pending", case, f"/hypotheses/{case}"))
        self.assertEqual(row["frozen_at"], "2026-12-09T22:00:00Z")
        self.assertEqual(set(row["directions"]), {"yield:ust2y_cmt_h15", "yield:ust10y_cmt_h15"})
        self.assertEqual(set(row), {"date", "story_id", "note", "state", "reason", "case", "frozen_at", "directions",
                                    "labels", "in_summary", "path"})
        self.assertIsNone(reply["showcase"]["pilot"]["statements"][1]["path"])
        self.assertIsNone(reply["showcase"]["pilot"]["statements"][1]["frozen_at"])
        self.assertEqual(hashlib.sha256(self.store.read_bytes()).hexdigest(), before)

    def test_an_unreadable_definition_is_one_sentence(self):
        good = self.read_view()
        broken = self.root / "broken.json"
        broken.write_bytes(b"{not json")
        reply = self.read_view(broken)
        self.assertEqual((reply["showcase"]["state"], reply["showcase"]["pilot"]), ("unreadable", None))
        self.assertEqual(reply["showcase"]["problem"], PILOT_NOT_READ.format(error="DefinitionRefused"))
        for key in ("counts", "rounds", "notes"):
            self.assertEqual(reply[key], good[key])


if __name__ == "__main__":
    unittest.main()
