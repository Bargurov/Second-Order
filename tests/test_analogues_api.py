"""The analogue view and its read route (plan Task 5), on a test-built FastAPI app: SYNTHETIC long histories, weekly
snapshots written by hand and a frozen TEST method, in temporary folders only. No real data, no network, no api.py.
"""
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from second_order import analogues_api, analogues_report as R, analogues_state as S, analogues_view as V
from second_order import fuels_snapshots, fuels_weekly_long, fuels_weekly_snapshots
from second_order.analogues_method import load_method
from second_order.fuels_weekly_range import nearest_friday
from tests import analogues_world as W

ROOT = Path(__file__).resolve().parent.parent
SERIES = "WDISTUS1"
WEEK = timedelta(days=7)
HISTORY = W.synthetic_history(seed=8)
LAST = max(HISTORY)
FROM_SNAPSHOT = "a" * 64


def at(day: date, days: int = 0, hour: int = 15) -> str:
    """A retrieval time as the refresh writes it: an ISO date and time with its offset."""
    moment = datetime(day.year, day.month, day.day, hour, tzinfo=timezone.utc) + timedelta(days=days)
    return moment.isoformat()


def text(value) -> str | None:
    return None if value is None else str(value)


def observations(rows: dict) -> list:
    return [[week.isoformat(), text(value)] for week, value in sorted(rows.items())]


def write_long(weekly: Path, history: dict, from_snapshot: str = FROM_SNAPSHOT,
               retrieved_on: str = "0055-12-01") -> str:
    payload = {"long_version": fuels_weekly_long.LONG_VERSION, "series_id": SERIES, "from_snapshot": from_snapshot,
               "retrieved_on": retrieved_on, "observations": observations(history), "absent_fridays": []}
    return fuels_snapshots.write(fuels_weekly_long.long_folder(weekly), payload)[0]


def api_snapshot(retrieved_at: str, rows: dict) -> dict:
    """A SYNTHETIC full weekly file (fuels-weekly-snapshot-0.1) holding the series."""
    return {"snapshot_version": fuels_weekly_snapshots.SNAPSHOT_VERSION, "retrieved_at": retrieved_at,
            "series": {SERIES: {"observations": observations(rows)}}}


def file_snapshot(retrieved_at: str, rows: dict) -> dict:
    """A SYNTHETIC one-series file read from the history file (fuels-weekly-snapshot-0.3)."""
    sha = "b" * 64
    return {"snapshot_version": fuels_weekly_snapshots.HISTORY_FILE_VERSION, "retrieved_at": retrieved_at,
            "series_requested": [SERIES], "series": {SERIES: {"observations": observations(rows)}},
            "source_file": {"url": fuels_weekly_snapshots.history_file_url(SERIES), "content_type": "application/x",
                            "bytes": 10, "sha256": sha, "copy": f"weekly-files/{sha}.xls", "last_modified": None,
                            "release_date": None}}


def write_method(path: Path, status: str = "frozen", **changes) -> Path:
    raw = json.loads((ROOT / "content" / "analogues" / "method-wdistus1-0.1.json").read_text(encoding="utf-8"))
    raw["bands_pp"] = {"A": "3.00", "C4": "1.50", "C13": "3.00"}
    raw["calibration"]["sd_pp"] = {"A": "6.000000000000", "C4": "3.000000000000", "C13": "6.000000000000"}
    if status == "draft":
        raw.update(status="draft", frozen_on=None, calibration=None)
    raw.update(changes)
    path.write_text(json.dumps(raw), encoding="utf-8")
    return path


class World(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.weekly = self.root / "fuels" / "weekly"
        self.folders = V.AnaloguesFolders(weekly=self.weekly, method=write_method(self.root / "method.json"),
                                          records=self.root / "analogues" / "reports")

    def client(self, folders=None) -> TestClient:
        app = FastAPI()
        analogues_api.add_routes(app, folders or self.folders, None, None, None)
        return TestClient(app)

    def listing(self) -> dict:
        return {str(p.relative_to(self.root)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(self.root.rglob("*")) if p.is_file()}


class Guidance(World):
    def test_view_without_a_long_history_names_the_command(self):
        for folders in (self.folders, V.AnaloguesFolders(None, self.folders.method, self.folders.records)):
            view = V.view(SERIES, None, folders)
            self.assertEqual((view["view_version"], view["state"]), ("analogues-view-0.1", "long_history_missing"))
            self.assertEqual(view["command"], "python -m second_order fuels long-history --series WDISTUS1")
            self.assertIn("No long history of WDISTUS1 on this machine", view["problem"])
            self.assertIsNone(view["report"])
        reply = self.client().get("/api/analogues/WDISTUS1")
        self.assertEqual(reply.status_code, 200)  # guidance, not an error page
        self.assertEqual(reply.json()["state"], "long_history_missing")

    def test_a_draft_method_gives_no_report(self):
        write_long(self.weekly, HISTORY)
        draft = V.AnaloguesFolders(self.weekly, write_method(self.root / "draft.json", "draft"), self.folders.records)
        view = V.view(SERIES, None, draft)
        self.assertEqual(view["state"], "method_not_frozen")
        self.assertEqual(view["problem"], R.NOT_FROZEN)
        self.assertEqual(view["command"], "python -m second_order analogues calibrate --series WDISTUS1")
        self.assertIsNone(view["report"])
        reply = self.client(draft).get("/api/analogues/WDISTUS1")
        self.assertEqual(reply.status_code, 409)
        self.assertEqual(reply.json()["problem"], R.NOT_FROZEN)

    def test_a_method_edited_by_hand_after_freezing_gives_no_report(self):
        write_long(self.weekly, HISTORY)
        edited = V.AnaloguesFolders(self.weekly, write_method(self.root / "edited.json",
                                                              bands_pp={"A": "3.00", "C4": "1.75", "C13": "3.00"}),
                                    self.folders.records)
        view = V.view(SERIES, None, edited)
        self.assertEqual((view["state"], view["command"], view["report"]), ("changed", None, None))
        self.assertIn("band rule", view["problem"])
        self.assertEqual(self.client(edited).get("/api/analogues/WDISTUS1").status_code, 409)

    def test_a_long_history_that_no_longer_matches_its_hash_gives_no_report(self):
        name = write_long(self.weekly, HISTORY)
        path = fuels_weekly_long.long_folder(self.weekly) / f"{name}.json"
        path.write_bytes(path.read_bytes().replace(b'"0055-12-01"', b'"0055-12-02"'))
        view = V.view(SERIES, None, self.folders)
        self.assertEqual((view["state"], view["report"]), ("changed", None))
        self.assertIn("no longer matches its hash", view["problem"])

    TWO_STEPS = ["python -m second_order fuels refresh --weekly-only --series WDISTUS1 --history-file",
                 "python -m second_order fuels long-history --series WDISTUS1"]

    def test_view_says_when_the_snapshots_hold_newer_weeks(self):
        write_long(self.weekly, HISTORY)
        newer = {LAST + k * WEEK: 120000 + k for k in range(1, 4)}
        fuels_snapshots.write(self.weekly, api_snapshot(at(LAST, 26), {LAST: HISTORY[LAST], **newer}))
        view = V.view(SERIES, None, self.folders)
        self.assertEqual((view["state"], view["newer_weeks"], view["weekly_problem"]), ("ready", 3, None))
        self.assertEqual(view["report"]["target"]["week"], LAST.isoformat())  # the long history's last week
        self.assertEqual(view["newer_commands"], self.TWO_STEPS)
        self.assertEqual(view["newer_words"],
                         f"The newest weekly snapshot lists 3 weeks after the long history's last week, "
                         f"{S.day_text(LAST)}; the long history stops at that week. To extend it, read EIA's history "
                         f"file again, then write the long history: the two commands in turn.")
        past = V.view(SERIES, LAST - 104 * WEEK, self.folders)  # a past target: the long history still stops there
        self.assertIn(f"last week, {S.day_text(LAST)}; the long history stops at that week", past["newer_words"])
        fuels_snapshots.write(self.weekly, file_snapshot(at(LAST, 27), {LAST: HISTORY[LAST], **newer}))
        view = V.view(SERIES, None, self.folders)
        self.assertEqual(view["newer_commands"], ["python -m second_order fuels long-history --series WDISTUS1"])
        self.assertIn("a newer history file is already kept", view["newer_words"])

    def test_a_kept_history_file_without_a_newer_week_is_not_offered(self):
        # The long history's own file, then a same-day re-fetch with the same rows: neither extends it.
        rows = {week: HISTORY[week] for week in sorted(HISTORY)[-10:]}
        source = fuels_snapshots.write(self.weekly, file_snapshot(at(LAST, 5), rows))[0]
        write_long(self.weekly, HISTORY, from_snapshot=source)
        fuels_snapshots.write(self.weekly, file_snapshot(at(LAST, 5, 20), rows))
        fuels_snapshots.write(self.weekly, api_snapshot(at(LAST, 19), {**rows, LAST + WEEK: 1, LAST + 2 * WEEK: 2}))
        view = V.view(SERIES, None, self.folders)
        self.assertEqual((view["newer_weeks"], view["newer_commands"]), (2, self.TWO_STEPS))
        self.assertNotIn("already kept", view["newer_words"])

    def test_weekly_snapshots_that_do_not_verify_are_named_not_ignored(self):
        write_long(self.weekly, HISTORY)
        view = V.view(SERIES, None, self.folders)
        self.assertEqual((view["state"], view["newer_weeks"]), ("ready", None))  # not known, and said why
        self.assertEqual(view["weekly_problem"], fuels_weekly_snapshots.WEEKLY_MISSING)
        self.weekly.mkdir(parents=True, exist_ok=True)
        (self.weekly / f"{'c' * 64}.json").write_text("{}", encoding="utf-8")
        view = V.view(SERIES, None, self.folders)
        self.assertEqual((view["state"], view["newer_weeks"], view["newer_commands"]), ("ready", None, []))
        self.assertIn("no longer matches its hash", view["weekly_problem"])
        self.assertEqual(view["report"]["lanes"]["lines"][-1],
                         "The target week's first-held value is not part of this report.")

    def test_no_newer_week_says_nothing_and_asks_nothing(self):
        write_long(self.weekly, HISTORY)
        fuels_snapshots.write(self.weekly, api_snapshot(at(LAST, 5), {LAST: HISTORY[LAST]}))
        view = V.view(SERIES, None, self.folders)
        self.assertEqual((view["newer_weeks"], view["newer_commands"], view["newer_words"]), (0, [], None))
        self.assertIsNone(view["command"])
        self.assertIsNone(view["problem"])
        self.assertIsNone(view["weekly_problem"])


class Route(World):
    def test_week_query_errors_are_422_or_404_with_words(self):
        write_long(self.weekly, HISTORY)
        client = self.client()
        for week, status, words in (("55-11-26", 422, "YYYY-MM-DD"), ("0055-13-01", 422, "not a calendar date"),
                                    ("", 422, "YYYY-MM-DD"), ("0055-11-25", 422, "not a Friday"),
                                    ("0055-12-03", 404, "holds no week ending 3 Dec 55"),
                                    ("0001-01-05", 404, "holds no week ending 5 Jan 1")):
            reply = client.get("/api/analogues/WDISTUS1", params={"week": week})
            self.assertEqual(reply.status_code, status, (week, reply.text))
            self.assertIn(words, reply.json()["detail"], week)
        reply = client.get("/api/analogues/WCESTUS1")
        self.assertEqual(reply.status_code, 404)
        self.assertIn("WDISTUS1", reply.json()["detail"])
        self.assertEqual(client.get("/api/analogues/WCESTUS1", params={"week": "bad"}).status_code, 404)

    def test_the_week_defaults_to_the_long_historys_last_week_and_a_past_week_can_be_asked(self):
        write_long(self.weekly, HISTORY)
        client = self.client()
        reply = client.get("/api/analogues/WDISTUS1")
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(reply.json()["report"]["target"]["week"], LAST.isoformat())
        past = LAST - 160 * WEEK
        reply = client.get("/api/analogues/WDISTUS1", params={"week": past.isoformat()})
        self.assertEqual((reply.status_code, reply.json()["state"]), (200, "ready"))
        self.assertEqual(reply.json()["report"]["target"]["week"], past.isoformat())
        gaps = reply.json()["gaps"]
        self.assertEqual([row[0] for row in gaps], [week.isoformat() for week in sorted(HISTORY)])
        table = S.gap_table(HISTORY)
        self.assertEqual(dict(gaps)[past.isoformat()], S.pp(table[past]["A"]))
        self.assertIsNone(dict(gaps)[sorted(HISTORY)[0].isoformat()])  # no five-year average yet: never filled

    def test_the_route_never_writes(self):
        write_long(self.weekly, HISTORY)
        fuels_snapshots.write(self.weekly, api_snapshot(at(LAST, 5), {LAST: HISTORY[LAST]}))
        draft = V.AnaloguesFolders(self.weekly, write_method(self.root / "draft.json", "draft"), self.folders.records)
        before = self.listing()
        for folders, week in ((self.folders, None), (self.folders, (LAST - 52 * WEEK).isoformat()),
                              (self.folders, "0055-11-25"), (self.folders, "0001-01-05"), (draft, None)):
            self.client(folders).get("/api/analogues/WDISTUS1", params={} if week is None else {"week": week})
        self.assertEqual(self.listing(), before)
        self.assertFalse(self.folders.records.exists())

    def test_the_route_chain_imports_no_network_module_and_no_xlrd(self):
        write_long(self.weekly, HISTORY)
        fuels_snapshots.write(self.weekly, api_snapshot(at(LAST, 5), {LAST: HISTORY[LAST]}))
        code = ("import json, sys\nfrom pathlib import Path\nfrom fastapi import FastAPI\n"
                "from second_order import analogues_api, analogues_view\n"
                "app = FastAPI()\n"
                f"folders = analogues_view.AnaloguesFolders(Path({str(self.weekly)!r}), "
                f"Path({str(self.folders.method)!r}), Path({str(self.folders.records)!r}))\n"
                "analogues_api.add_routes(app, folders, None, None, None)\n"
                "route = next(r for r in app.routes if getattr(r, 'path', None) == '/api/analogues/{series_id}')\n"
                "reply = route.endpoint('WDISTUS1', None)\n"
                "assert reply.status_code == 200 and json.loads(reply.body)['state'] == 'ready', reply.body[:300]\n"
                "print([m in sys.modules for m in ('second_order.fuels_eia', 'second_order.fuels_weekly_eia', "
                "'second_order.fuels_weekly_file', 'httpx', 'xlrd')])")
        done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.stdout.strip(), "[False, False, False, False, False]", done.stderr)


class FirstHeld(unittest.TestCase):
    @staticmethod
    def loaded(*snapshots) -> dict:
        return {"state": "verified", "problem": None,
                "snapshots": [{**snapshot, "snapshot_id": f"{n:064x}"} for n, snapshot in enumerate(snapshots)]}

    def test_first_held_counts_only_near_the_release(self):
        week = LAST
        near = self.loaded(api_snapshot(at(week, 5), {week: 106809}))
        self.assertEqual(V.first_held(near, SERIES, week), {"value": 106809, "held_at": at(week, 5)})
        late = self.loaded(api_snapshot(at(week, 400), {week: 106809}))
        self.assertIsNone(V.first_held(late, SERIES, week))
        self.assertIsNotNone(V.first_held(self.loaded(api_snapshot(at(week, 14, 23), {week: 1})), SERIES, week))
        self.assertIsNone(V.first_held(self.loaded(api_snapshot(at(week, 15, 0), {week: 1})), SERIES, week))

    def test_first_held_is_the_earliest_load_with_its_own_value(self):
        week = LAST
        both = self.loaded(api_snapshot(at(week, 20), {week: 2}), api_snapshot(at(week, 6), {week: 1}))
        self.assertEqual(V.first_held(both, SERIES, week), {"value": 1, "held_at": at(week, 6)})
        self.assertIsNone(V.first_held(self.loaded(api_snapshot(at(week, 5), {week: None})), SERIES, week))
        self.assertIsNone(V.first_held(self.loaded(api_snapshot(at(week, 5), {week - WEEK: 1})), SERIES, week))
        self.assertIsNone(V.first_held({"state": "changed", "problem": "x", "snapshots": []}, SERIES, week))

    def test_the_first_load_is_the_one_the_round_records_find(self):
        from second_order import fuels_round_held  # its imports load httpx: the view computes the same first load
        week = LAST
        for loaded, value in (
                (self.loaded(api_snapshot(at(week, 9), {week: 3}), api_snapshot(at(week, 6), {week: 1})), 1),
                (self.loaded(api_snapshot("not a time", {week: 5}), api_snapshot(at(week, 7), {week: 2})), 2),
                (self.loaded(api_snapshot(at(week, 8), {week: 4}), api_snapshot(at(week, 8), {week: 6})), 4),
                (self.loaded(api_snapshot("0055-12-03T23:00:00-05:00", {week: 7}),
                             api_snapshot(at(week, 8), {week: 8})), 7)):
            held = V.first_held(loaded, SERIES, week)
            self.assertEqual(held["held_at"], fuels_round_held.first_loaded(loaded, SERIES)[week.isoformat()])
            self.assertEqual(held["value"], value)

    def test_the_view_passes_the_first_held_value_to_the_target_lane(self):
        with tempfile.TemporaryDirectory() as directory:
            weekly = Path(directory) / "weekly"
            write_long(weekly, HISTORY)
            fuels_snapshots.write(weekly, api_snapshot(at(LAST, 5), {LAST: HISTORY[LAST] - 100}))
            folders = V.AnaloguesFolders(weekly, write_method(Path(directory) / "m.json"), Path(directory) / "r")
            held = V.view(SERIES, None, folders)["report"]["lanes"]["held_at_time"]
        self.assertEqual((held["first_value_kb"], held["value_now_kb"], held["revised"]),
                         (str(HISTORY[LAST] - 100), str(HISTORY[LAST]), True))


class PassThrough(World):
    def test_the_report_is_the_engines_own_unchanged(self):
        history = dict(HISTORY)
        history[LAST - 5 * WEEK] = None  # the path cross-check becomes unavailable
        write_long(self.weekly, history)
        view = V.view(SERIES, None, self.folders)
        long = fuels_weekly_long.load_long(self.weekly, SERIES)
        expected = R.analyse(long["values"], LAST, load_method(self.folders.method), view["report"]["data"])
        self.assertEqual(view["report"], expected)
        self.assertFalse(view["report"]["cross_check"]["path"]["available"])
        self.assertEqual(view["report"]["cross_check"]["path"]["reason"], expected["cross_check"]["path"]["reason"])
        self.assertNotIn("input_detail", view["report"])  # the report's contract is unchanged
        self.assertEqual(view["report"]["data"]["long_id"], long["long_id"])
        self.assertEqual(view["report"]["data"]["label"],
                         f"EIA weekly U.S. ending stocks of distillate fuel oil (WDISTUS1), {len(history):,} weeks "
                         f"{min(history).isoformat()} to {LAST.isoformat()}, long history {long['long_id'][:12]}")
        json.dumps(view)


class InputDetail(World):
    def test_each_states_input_dates_are_exact_and_agree_with_the_shared_counts(self):
        write_long(self.weekly, HISTORY)
        sharing, overlapping = set(), set()
        # 5 Jan 52: two of its episodes read input weeks the target reads (2 and 1), so the agreement is not only
        # between empty sets; at the last week no episode shares one.
        for week in (LAST, date(52, 1, 5)):
            view = V.view(SERIES, week, self.folders)
            detail = view["input_detail"]
            self.assertEqual(detail["version"], "analogue-inputs-0.1")
            target = detail["target"]
            own = S.inputs_of_state(week)
            self.assertEqual(target["week"], week.isoformat())
            self.assertEqual(target["dates"], [day.isoformat() for day in sorted(own["all"])])
            episodes = view["report"]["result"]["episodes"]
            self.assertTrue(episodes)
            self.assertEqual([item["week"] for item in detail["episodes"]], [e["week"] for e in episodes])
            for item, episode in zip(detail["episodes"], episodes):
                inputs = S.inputs_of_state(date.fromisoformat(item["week"]))
                self.assertEqual(item["dates"], [day.isoformat() for day in sorted(inputs["all"])])
                self.assertEqual(item["dates"], sorted(set(item["dates"])))
                shared = episode["shared_inputs"]
                self.assertEqual((len(item["dates"]), len(target["dates"])),
                                 (shared["checked"], shared["target_checked"]))
                common = sorted(set(item["dates"]) & set(target["dates"]))
                self.assertEqual(item["common_with_target"], common)
                self.assertEqual((item["common_with_target"], len(common)), (shared["dates"], shared["count"]))
                for name in S.FEATURES:
                    self.assertEqual(item["by_feature"][name], [day.isoformat() for day in sorted(inputs[name])])
                    self.assertEqual(sorted(set(item["by_feature"][name]) & set(target["by_feature"][name])),
                                     shared["by_feature"][name])
                shown = {date.fromisoformat(item["week"]) + k * WEEK for k, _ in episode["path"]}
                self.assertEqual(item["path_through_target_inputs"],
                                 sorted(day.isoformat() for day in shown if day.isoformat() in target["dates"]))
                if common:
                    sharing.add((week, item["week"], len(common)))
                if item["path_through_target_inputs"]:
                    overlapping.add(item["week"])
        self.assertEqual(sorted(count for _, _, count in sharing), [1, 2])
        self.assertTrue(overlapping)

    def test_the_detail_lists_the_dates_two_states_really_share(self):
        method = load_method(self.folders.method)
        ref = nearest_friday(date(LAST.year - 1, LAST.month, LAST.day))
        earlier = ref - 52 * WEEK
        item = V.input_detail(ref, [earlier], method)["episodes"][0]
        shared = R.shared_inputs(earlier, ref)
        self.assertTrue(shared["dates"])
        self.assertEqual(item["common_with_target"], shared["dates"])
        target = V.input_detail(ref, [earlier], method)["target"]
        for name in S.FEATURES:
            self.assertEqual(sorted(set(item["by_feature"][name]) & set(target["by_feature"][name])),
                             shared["by_feature"][name])

    def test_path_overlap_is_kept_apart_from_common_state_inputs(self):
        method = load_method(self.folders.method)
        ref = nearest_friday(date(LAST.year - 1, LAST.month, LAST.day))  # the target's reference week for a year
        near, recent = ref + 2 * WEEK, LAST - 30 * WEEK
        detail = V.input_detail(LAST, [near, recent], method)
        first, second = detail["episodes"]
        self.assertEqual(first["common_with_target"], [])  # it reads no week the target reads
        self.assertIn(ref.isoformat(), first["path_through_target_inputs"])  # yet its shown path passes through one
        self.assertEqual(first["path_through_target_path"], [])
        self.assertEqual(second["common_with_target"], [])
        self.assertEqual(second["path_through_target_inputs"],
                         [(LAST - 13 * WEEK).isoformat(), (LAST - 4 * WEEK).isoformat()])
        self.assertEqual(second["path_through_target_path"], [(LAST + k * WEEK).isoformat() for k in range(-13, -3)])
        self.assertIn("not shared inputs", detail["note"])


if __name__ == "__main__":
    unittest.main()
