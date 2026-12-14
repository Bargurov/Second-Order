import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fuels_weekly_fakes as fakes  # noqa: E402
from second_order import fuels_snapshots, fuels_weekly_sources, fuels_weekly_snapshots  # noqa: E402
from second_order.fuels_crack import exact_text  # noqa: E402
from second_order.fuels_weekly_view import BEHIND_DAYS, HISTORY_WEEKS, VIEW_VERSION, view  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONTENT = fuels_weekly_sources.CONTENT_DIR
LATEST = fakes.LATEST
PREVIOUS = LATEST - timedelta(days=7)


class Weekly(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.folder = Path(self._tmp.name) / "weekly"

    def read(self, variant="positive", **options):
        fakes.write_weekly_snapshot(self.folder, variant, **options)
        return view(CONTENT, self.folder)

    def row(self, reply, role):
        return next(s for s in reply["series"] if s["role"] == role)

    def held(self, role, variant="positive"):
        return dict(fakes.weekly_datasets(variant)[fuels_weekly_sources.SERIES[role]])


FROZEN = ROOT / "tests" / "fixtures" / "release-note-0.1-0ab4a1af" / "weekly"


class Sources02(Weekly):
    def test_reply_lists_page_roles_only(self):
        reply = self.read()
        stored = fuels_weekly_snapshots.load_weekly(self.folder)["snapshots"][-1]
        self.assertEqual(len(stored["series"]), 15)
        self.assertEqual([s["role"] for s in reply["series"]], list(fuels_weekly_sources.PAGE_ROLES))
        self.assertEqual(len(reply["series"]), 11)
        self.assertEqual(reply["view_version"], "fuels-weekly-view-0.3")

    def test_frozen_snapshots_verify_under_0_2(self):
        reply = view(CONTENT, FROZEN)
        self.assertEqual(reply["snapshot"]["state"], "verified")
        self.assertEqual(len(reply["series"]), 11)
        self.assertNotIn("terms_changed", [s["state"] for s in reply["series"]])
        # the frozen file holds one verified series; EIA returned no observations for the other ten (as written then)
        states = {s["role"]: s["state"] for s in reply["series"]}
        self.assertEqual(states.pop("distillate_stocks"), "verified")
        self.assertEqual(set(states.values()), {"refused"})
        self.assertTrue(all(s["problem"].startswith("EIA returned no observations")
                            for s in reply["series"] if s["state"] == "refused"))


class Shape(Weekly):
    def test_constants(self):
        self.assertEqual((VIEW_VERSION, BEHIND_DAYS, HISTORY_WEEKS), ("fuels-weekly-view-0.3", 13, 52))

    def test_positive_has_four_visible_rows_with_exact_changes_and_no_publication_date(self):
        reply = self.read()
        self.assertEqual(reply["view_version"], VIEW_VERSION)
        self.assertIs(reply["provider_called"], False)
        self.assertEqual(reply["frequency"], "weekly")
        self.assertEqual(reply["snapshot"]["state"], "verified")
        self.assertEqual([s["role"] for s in reply["series"]], list(fuels_weekly_sources.PAGE_ROLES))
        visible = [s["role"] for s in reply["series"] if s["visible"]]
        self.assertEqual(visible, list(fuels_weekly_sources.VISIBLE))
        for role in fuels_weekly_sources.PAGE_ROLES:
            row = self.row(reply, role)
            held = self.held(role)
            self.assertEqual(row["state"], "verified")
            self.assertIsNone(row["published_on"])
            self.assertEqual(row["latest"], {"week": LATEST.isoformat(), "value": held[LATEST]})
            self.assertEqual(row["previous"], {"week": PREVIOUS.isoformat(), "value": held[PREVIOUS]})
            difference = Fraction(held[LATEST]) - Fraction(held[PREVIOUS])
            self.assertEqual(row["change"]["value"], exact_text(difference))
            self.assertIsInstance(row["change"]["value"], str)

    def test_stock_changes_carry_build_or_draw_and_other_kinds_no_word(self):
        reply = self.read()
        words = set()
        for role in fuels_weekly_sources.PAGE_ROLES:
            row = self.row(reply, role)
            if row["kind"] != "stock":
                self.assertIsNone(row["change"]["word"])
                continue
            sign = Fraction(row["change"]["value"])
            expected = "build" if sign > 0 else "draw" if sign < 0 else None
            self.assertEqual(row["change"]["word"], expected)
            words.add(row["change"]["word"])
        self.assertEqual(words, {"build", "draw"})

    def test_a_zero_change_has_no_word(self):
        row = self.row(self.read("zero"), "gasoline_stocks")
        self.assertEqual(row["change"], {"value": "0", "word": None})


class Missing(Weekly):
    def test_null_latest_has_no_change_range_or_fallback_week(self):
        row = self.row(self.read("null_latest"), "gasoline_stocks")
        self.assertEqual(row["latest"], {"week": LATEST.isoformat(), "value": None})
        self.assertEqual(row["latest_problem"], "EIA gave no value for the week ending 6 November 2026.")
        self.assertIsNone(row["change"])
        self.assertIsNone(row["range"])

    def test_an_earlier_week_not_held_withholds_the_change(self):
        row = self.row(self._bent(fakes.DROP), "gross_inputs")
        self.assertIsNone(row["previous"])
        self.assertIsNone(row["change"])
        self.assertEqual(row["change_problem"], "No figure is held for the week ending 30 October 2026.")

    def test_an_earlier_week_null_withholds_the_change(self):
        row = self.row(self._bent(None), "gross_inputs")
        self.assertEqual(row["previous"], {"week": PREVIOUS.isoformat(), "value": None})
        self.assertIsNone(row["change"])
        self.assertEqual(row["change_problem"], "EIA gave no value for the week ending 30 October 2026.")

    def _bent(self, value):
        fake = fakes.fake_eia(fakes.weekly_datasets("positive", gross_inputs={PREVIOUS: value}))
        from second_order.fuels_weekly_eia import refresh_weekly
        refresh_weekly(self.folder, CONTENT, fakes.FAKE_KEY, fake.client(), lambda: fakes.RETRIEVED)
        return view(CONTENT, self.folder)

    def test_a_missing_folder_withholds_every_value(self):
        reply = view(CONTENT, Path(self._tmp.name) / "nothing")
        self.assertEqual(reply["snapshot"]["state"], "missing")
        self.assertEqual(reply["snapshot"]["problem"], fuels_weekly_snapshots.WEEKLY_MISSING)
        self.assertIsNone(reply["week_ending"])
        for row in reply["series"]:
            self.assertEqual(row["state"], "missing")
            self.assertEqual(row["problem"], fuels_weekly_snapshots.WEEKLY_MISSING)
            for key in ("latest", "previous", "change", "behind", "range", "capacity", "snapshot"):
                self.assertIsNone(row[key])
            self.assertEqual(row["history"], [])

    def test_a_refused_series_says_so_in_eias_words_and_the_others_verify(self):
        role = "distillate_stocks"
        reply = self.read(rows={fuels_weekly_sources.SERIES[role]: {"units": "SYNTHETIC-DIFFERENT"}})
        row = self.row(reply, role)
        self.assertEqual(row["state"], "refused")
        stored = fuels_weekly_snapshots.load_weekly(self.folder)["snapshots"][-1]
        self.assertTrue(row["problem"])
        self.assertEqual(row["problem"], stored["series"][fuels_weekly_sources.SERIES[role]]["problem"])
        self.assertIsNone(row["latest"])
        for other in fuels_weekly_sources.PAGE_ROLES:
            if other != role:
                self.assertEqual(self.row(reply, other)["state"], "verified")


UTC = timezone.utc


class OwnFiles(Weekly):
    """Each row is read from the newest file that requested its series: a one-series file (`fuels refresh --weekly-only
    --series ID`, fuels-weekly-snapshot-0.2) speaks for its series alone, and the others keep their files and dates."""

    def file_of(self, snapshot_id: str, retrieved: datetime, alone: bool, source: str = "api") -> dict:
        return {"id": snapshot_id, "retrieved_at": retrieved.isoformat(), "retrieved_on": retrieved.date().isoformat(),
                "alone": alone, "source": source}

    def full_alone(self) -> dict:
        folder = Path(self._tmp.name) / "full-alone"
        fakes.write_weekly_snapshot(folder)
        return view(CONTENT, folder)

    def later_distillate(self) -> dict:
        later = str(int(self.held("distillate_stocks")[LATEST]) + 1500)
        return {"distillate_stocks": {fakes.LATER_WEEK: later}}

    def test_each_row_names_its_own_file(self):
        full_id, one_id = fakes.write_mixed_store(self.folder)
        reply = view(CONTENT, self.folder)
        distillate = self.row(reply, "distillate_stocks")
        self.assertEqual(distillate["snapshot"], self.file_of(one_id, fakes.SERIES_RETRIEVED, True))
        self.assertEqual(distillate["latest"]["week"], fakes.LATER_WEEK.isoformat())
        self.assertIn("retrieved November 19, 2026", distillate["attribution"])
        for row in reply["series"]:
            if row["role"] != "distillate_stocks":
                self.assertEqual(row["snapshot"], self.file_of(full_id, fakes.RETRIEVED, False), row["role"])
                self.assertIn("retrieved November 16, 2026", row["attribution"])
        self.assertEqual(reply["snapshot"]["id"], one_id)  # the newest file overall, as before

    def test_a_history_file_row_names_its_source(self):
        """A file read from EIA's history file (`--history-file`, fuels-weekly-snapshot-0.3) is a one-series file whose
        row says so; the other rows keep their API file."""
        full_id, history_id = fakes.write_history_store(self.folder)
        reply = view(CONTENT, self.folder)
        self.assertEqual(reply["view_version"], "fuels-weekly-view-0.3")
        self.assertEqual(VIEW_VERSION, "fuels-weekly-view-0.3")
        distillate = self.row(reply, "distillate_stocks")
        self.assertEqual(distillate["snapshot"], self.file_of(history_id, fakes.SERIES_RETRIEVED, True, "history_file"))
        self.assertEqual((distillate["state"], distillate["latest"]["week"]),
                         ("verified", fakes.LATER_WEEK.isoformat()))
        for row in reply["series"]:
            if row["role"] != "distillate_stocks":
                self.assertEqual(row["snapshot"], self.file_of(full_id, fakes.RETRIEVED, False), row["role"])
        self.assertTrue(reply["synthetic"])

    def test_the_other_rows_are_those_of_the_full_file_alone(self):
        fakes.write_mixed_store(self.folder)
        reply, alone = view(CONTENT, self.folder), self.full_alone()
        for row, before in zip(reply["series"], alone["series"]):
            if row["role"] != "distillate_stocks":
                self.assertEqual(row, before, row["role"])
        self.assertEqual(reply["week_ending"], alone["week_ending"])

    def test_behind_counts_from_each_rows_own_retrieval(self):
        """A one-series file retrieved 21 Nov, 15 days after the others' latest week: they stay not behind, read from
        their own retrieval on 16 Nov (10 days)."""
        fakes.write_weekly_snapshot(self.folder)
        fakes.write_weekly_snapshot(self.folder, retrieved=datetime(2026, 11, 21, 15, tzinfo=UTC), series="WDISTUS1",
                                    bends=self.later_distillate())
        reply = view(CONTENT, self.folder)
        self.assertEqual([row["role"] for row in reply["series"] if row["behind"]], [])
        self.assertEqual(self.row(reply, "gasoline_stocks")["snapshot"]["retrieved_on"], "2026-11-16")

    def test_a_later_full_file_takes_over_every_row(self):
        fakes.write_mixed_store(self.folder)
        later = datetime(2026, 11, 20, 15, tzinfo=UTC)
        later_id = fakes.write_weekly_snapshot(self.folder, retrieved=later)
        reply = view(CONTENT, self.folder)
        for row in reply["series"]:
            self.assertEqual(row["snapshot"], self.file_of(later_id, later, False), row["role"])
        self.assertEqual(self.row(reply, "distillate_stocks")["latest"]["week"], LATEST.isoformat())

    def test_a_full_file_without_an_entry_shows_it_missing_without_reaching_back(self):
        fakes.write_weekly_snapshot(self.folder)
        base = fuels_weekly_snapshots.load_weekly(self.folder)["snapshots"][0]
        payload = {k: v for k, v in base.items() if k != "snapshot_id"}
        payload |= {"retrieved_at": "2026-11-20T15:00:00+00:00",
                    "series": {k: v for k, v in base["series"].items() if k != "WGTSTUS1"}}
        newer_id, _ = fuels_snapshots.write(self.folder, payload)
        row = self.row(view(CONTENT, self.folder), "gasoline_stocks")
        self.assertEqual((row["state"], row["problem"]), ("missing", "The snapshot holds no entry for this series"))
        self.assertEqual(row["snapshot"]["id"], newer_id)
        self.assertIsNone(row["latest"])

    def test_a_refused_one_series_file_shows_that_series_refused_and_no_other(self):
        fakes.write_weekly_snapshot(self.folder)
        one_id = fakes.write_weekly_snapshot(self.folder, retrieved=fakes.SERIES_RETRIEVED, series="WDISTUS1",
                                             rows={"WDISTUS1": {"units": "SYNTHETIC-DIFFERENT"}})
        reply, alone = view(CONTENT, self.folder), self.full_alone()
        distillate = self.row(reply, "distillate_stocks")
        self.assertEqual(distillate["state"], "refused")
        self.assertIn("units", distillate["problem"])
        self.assertEqual(distillate["snapshot"], self.file_of(one_id, fakes.SERIES_RETRIEVED, True))
        self.assertIsNone(distillate["latest"])
        for row, before in zip(reply["series"], alone["series"]):
            if row["role"] != "distillate_stocks":
                self.assertEqual(row, before, row["role"])

    def test_a_store_with_only_a_one_series_file(self):
        one_id = fakes.write_weekly_snapshot(self.folder, retrieved=fakes.SERIES_RETRIEVED, series="WDISTUS1")
        reply = view(CONTENT, self.folder)
        self.assertEqual(reply["snapshot"]["state"], "verified")
        for row in reply["series"]:
            if row["role"] == "distillate_stocks":
                self.assertEqual((row["state"], row["snapshot"]["id"]), ("verified", one_id))
                continue
            self.assertEqual((row["state"], row["problem"]), ("missing", fuels_weekly_snapshots.NO_FILE_FOR_SERIES))
            self.assertIsNone(row["snapshot"])
            self.assertIsNone(row["latest"])
        self.assertEqual(reply["week_ending"], LATEST.isoformat())

    def test_capacity_reads_its_own_file_beside_a_newer_utilization(self):
        full_id = fakes.write_weekly_snapshot(self.folder)
        fakes.write_weekly_snapshot(self.folder, retrieved=fakes.SERIES_RETRIEVED, series="WPULEUS3",
                                    bends={"utilization": {fakes.LATER_WEEK: "91.0"}})
        reply = view(CONTENT, self.folder)
        utilization = self.row(reply, "utilization")
        self.assertEqual(utilization["latest"]["week"], fakes.LATER_WEEK.isoformat())
        self.assertEqual(utilization["capacity"]["state"], "unavailable")
        self.assertIn("13 November 2026", utilization["capacity"]["problem"])
        self.assertEqual(self.row(reply, "capacity")["snapshot"]["id"], full_id)


class NoRows(Weekly):
    def test_a_series_with_no_rows_is_missing_with_a_full_stop(self):
        snapshot_id = fakes.write_weekly_snapshot(self.folder)
        path = self.folder / f"{snapshot_id}.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["series"][fuels_weekly_sources.SERIES["crude_input"]]["observations"] = []
        data = json.dumps(payload).encode("utf-8")
        path.unlink()
        (self.folder / f"{hashlib.sha256(data).hexdigest()}.json").write_bytes(data)
        row = self.row(view(CONTENT, self.folder), "crude_input")
        self.assertEqual((row["state"], row["problem"]), ("missing", "The snapshot holds no row for this series."))


LATE = fakes.UTILIZATION_LATE
LATE_PREVIOUS = LATE - timedelta(days=7)


def observed(week: date, held: bool, value: str | None) -> dict:
    return {"week": week.isoformat(), "held": held, "value": value}


class Capacity(Weekly):
    def test_changed_capacity_names_the_difference(self):
        capacity = self.row(self.read("capacity_changed"), "utilization")["capacity"]
        self.assertEqual(capacity["state"], "changed")
        self.assertEqual(capacity["change"], "50")
        self.assertEqual([item["week"] for item in capacity["weeks"]], [PREVIOUS.isoformat(), LATEST.isoformat()])

    def test_equal_capacity_is_unchanged(self):
        capacity = self.row(self.read(), "utilization")["capacity"]
        self.assertEqual(capacity["state"], "unchanged")
        self.assertIsNone(capacity["change"])
        self.assertIsNone(capacity["problem"])

    def test_the_note_carries_capacitys_own_observation_for_each_of_utilizations_weeks(self):
        capacity = self.row(self.read(), "utilization")["capacity"]
        held = self.held("capacity")
        self.assertEqual(capacity["weeks"], [observed(PREVIOUS, True, held[PREVIOUS]), observed(LATEST, True, held[LATEST])])
        self.assertNotIn("values", capacity)

    def test_capacity_is_compared_on_utilizations_weeks_not_its_own_latest(self):
        reply = self.read("capacity_later")
        capacity = self.row(reply, "utilization")["capacity"]
        self.assertEqual(self.row(reply, "capacity")["latest"]["week"], "2026-11-13")
        held = self.held("capacity", "capacity_later")
        self.assertEqual(capacity["weeks"], [observed(date(2026, 10, 30), True, held[date(2026, 10, 30)]),
                                             observed(LATEST, True, held[LATEST])])

    def test_a_null_capacity_week_makes_the_comparison_unavailable(self):
        capacity = self.row(self.read("capacity_null"), "utilization")["capacity"]
        self.assertEqual(capacity["state"], "unavailable")
        self.assertEqual(capacity["weeks"][0], observed(PREVIOUS, True, None))
        self.assertIsNone(capacity["change"])
        self.assertEqual(capacity["problem"],
                         "The capacity comparison is not available: EIA gave no value for the week ending 30 October 2026.")

    def test_a_capacity_series_not_verified_holds_neither_week(self):
        reply = self.read(rows={fuels_weekly_sources.SERIES["capacity"]: {"units": "SYNTHETIC-DIFFERENT"}})
        self.assertEqual(self.row(reply, "capacity")["state"], "refused")
        capacity = self.row(reply, "utilization")["capacity"]
        self.assertEqual(capacity["weeks"], [observed(PREVIOUS, False, None), observed(LATEST, False, None)])
        self.assertEqual(capacity["problem"],
                         "The capacity comparison is not available: No figure is held for the week ending 30 October 2026.")

    def test_capacity_is_unavailable_when_utilization_has_no_change(self):
        for bend, label in ((fakes.DROP, "not held"), (None, "null")):
            with self.subTest(label):
                folder = Path(self._tmp.name) / f"c{label[:2]}"
                fake = fakes.fake_eia(fakes.weekly_datasets("positive", utilization={PREVIOUS: bend}))
                from second_order.fuels_weekly_eia import refresh_weekly
                refresh_weekly(folder, CONTENT, fakes.FAKE_KEY, fake.client(), lambda: fakes.RETRIEVED)
                util = self.row(view(CONTENT, folder), "utilization")
                self.assertIsNone(util["change"])
                capacity = util["capacity"]
                self.assertEqual(capacity["state"], "unavailable")
                self.assertIsNone(capacity["change"])
                self.assertTrue(capacity["problem"].startswith(
                    "The capacity comparison is not available: utilization has no change for the week. "))
                self.assertIn(util["change_problem"], capacity["problem"])

    def test_utilization_a_year_behind_capacity_is_compared_on_its_own_weeks_beyond_capacitys_52(self):
        reply = self.read("utilization_late")
        util, capacity_row = self.row(reply, "utilization"), self.row(reply, "capacity")
        self.assertEqual(util["latest"]["week"], LATE.isoformat())
        self.assertEqual(util["behind"], {"days": (fakes.RETRIEVED_ON - LATE).days})
        self.assertEqual(capacity_row["latest"]["week"], LATEST.isoformat())
        self.assertGreater(capacity_row["history"][0][0], LATE.isoformat())  # the weeks lie before capacity's 52
        held = self.held("capacity", "utilization_late")
        self.assertEqual(util["capacity"], {"state": "unchanged", "change": None, "problem": None, "weeks": [
            observed(LATE_PREVIOUS, True, held[LATE_PREVIOUS]), observed(LATE, True, held[LATE])]})

    def test_capacity_changed_beyond_its_52_weeks_names_the_difference(self):
        before = self.held("capacity", "utilization_late")[LATE_PREVIOUS]
        changed = str(int(before) + 50)
        util = self.row(self._bent(fakes.weekly_datasets("utilization_late", capacity={LATE: changed})), "utilization")
        self.assertEqual((util["capacity"]["state"], util["capacity"]["change"]), ("changed", "50"))
        self.assertEqual(util["capacity"]["weeks"][1], observed(LATE, True, changed))

    def test_a_capacity_week_not_held_beyond_its_52_weeks_names_that_week(self):
        capacity = self.row(self.read("utilization_late_capacity_gap"), "utilization")["capacity"]
        self.assertEqual(capacity["state"], "unavailable")
        self.assertEqual(capacity["weeks"][0], observed(LATE_PREVIOUS, False, None))
        self.assertEqual(capacity["problem"],
                         "The capacity comparison is not available: No figure is held for the week ending 29 August 2025.")

    def test_a_null_capacity_week_beyond_its_52_weeks_names_that_week(self):
        capacity = self.row(self.read("utilization_late_capacity_null"), "utilization")["capacity"]
        self.assertEqual(capacity["state"], "unavailable")
        self.assertEqual(capacity["weeks"][1], observed(LATE, True, None))
        self.assertEqual(capacity["problem"],
                         "The capacity comparison is not available: EIA gave no value for the week ending 5 September 2025.")

    def _bent(self, data):
        from second_order.fuels_weekly_eia import refresh_weekly
        refresh_weekly(self.folder, CONTENT, fakes.FAKE_KEY, fakes.fake_eia(data).client(), lambda: fakes.RETRIEVED)
        return view(CONTENT, self.folder)

    def test_only_utilization_carries_capacity(self):
        reply = self.read()
        for row in reply["series"]:
            if row["role"] != "utilization":
                self.assertIsNone(row["capacity"])


class Behind(Weekly):
    def test_behind_gross_inputs_are_marked_and_week_ending_is_the_shared_week(self):
        reply = self.read("behind")
        gross = self.row(reply, "gross_inputs")
        self.assertEqual(gross["latest"]["week"], "2026-10-30")
        self.assertGreater(gross["behind"]["days"], 13)
        self.assertEqual(reply["week_ending"], LATEST.isoformat())
        self.assertIsNone(self.row(reply, "utilization")["behind"])

    def test_a_series_that_is_null_and_behind_still_says_how_far(self):
        gross = self.row(self.read("behind_null"), "gross_inputs")
        self.assertIsNone(gross["latest"]["value"])
        self.assertEqual(gross["latest"]["week"], "2026-10-30")
        self.assertGreater(gross["behind"]["days"], 13)

    def test_thirteen_days_is_not_behind_and_fourteen_is(self):
        for days, expected in ((13, False), (14, True)):
            with self.subTest(days=days):
                folder = Path(self._tmp.name) / f"w{days}"
                when = datetime.combine(LATEST + timedelta(days=days), datetime.min.time(), timezone.utc) + timedelta(hours=15)
                fakes.write_weekly_snapshot(folder, "positive", retrieved=when)
                row = self.row(view(CONTENT, folder), "utilization")
                self.assertEqual(row["behind"] is not None, expected)
                if expected:
                    self.assertEqual(row["behind"], {"days": 14})


class History(Weekly):
    def test_a_short_history_is_not_padded(self):
        row = self.row(self.read("short"), "crude_input")
        weeks = [week for week, _ in row["history"]]
        self.assertEqual(weeks[0], "2026-08-07")
        self.assertEqual(weeks[-1], LATEST.isoformat())
        self.assertEqual(len(weeks), (LATEST - date(2026, 8, 7)).days // 7 + 1)

    def test_a_long_history_holds_52_weeks_up_to_latest(self):
        row = self.row(self.read(), "utilization")
        self.assertEqual(len(row["history"]), 52)
        self.assertEqual(row["history"][-1][0], LATEST.isoformat())
        self.assertEqual(row["history"][0][0], (LATEST - timedelta(weeks=51)).isoformat())


class Range(Weekly):
    def test_range_is_served_for_the_two_stock_totals_only(self):
        reply = self.read()
        for row in reply["series"]:
            if row["role"] in fuels_weekly_sources.RANGE_ROLES:
                self.assertTrue(row["has_range"])
                self.assertEqual(row["range"]["state"], "computed")
                self.assertEqual(len(row["range"]["weeks"]), 5)
                self.assertIn(row["range"]["position"], ("below", "within", "above"))
            else:
                self.assertFalse(row["has_range"])
                self.assertIsNone(row["range"])


class Access(Weekly):
    def test_the_read_path_loads_no_network_module(self):
        fakes.write_weekly_snapshot(self.folder)
        code = ("import sys\nfrom pathlib import Path\nfrom second_order import fuels_weekly_view, fuels_weekly_sources\n"
                f"reply = fuels_weekly_view.view(fuels_weekly_sources.CONTENT_DIR, Path({str(self.folder)!r}))\n"
                "assert reply['snapshot']['state'] == 'verified'\n"
                "print([m in sys.modules for m in ('second_order.fuels_eia', 'second_order.fuels_weekly_eia', 'httpx')])")
        done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.stdout.strip(), "[False, False, False]", done.stderr)


if __name__ == "__main__":
    unittest.main()
