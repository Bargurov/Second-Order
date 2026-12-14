"""The weekly import (fuels-eia-weekly-0.1), on synthetic replies in temporary folders. No network, no real key."""
import json
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
import subprocess
import sys
from pathlib import Path

from second_order import fuels_weekly_eia, fuels_weekly_snapshots, fuels_weekly_sources
from second_order.fred import ImportRefused
import fuels_fakes
import fuels_weekly_fakes as fakes

KEY = fuels_fakes.FAKE_KEY
SERIES = fuels_weekly_sources.SERIES
# The series-description EIA's API sent for these two in the first real refresh, 2026-11-18, copied from its refusal
# report. The record held the series pages' titles instead, which EIA's replies do not use.
RECEIVED = {"WPULEUS3": "U.S. Percent Utilization of Refinery Operable Capacity",
            "WOCLEUS2": "U. S. Operable Crude Oil Distillation Capacity  (Thousand Barrels per Calendar Day)"}
PAGE_TITLES = {"WPULEUS3": "U.S. Percent Utilization of Refinery Operable Capacity (Percent)",
               "WOCLEUS2": "U. S. Operable Crude Oil Distillation Capacity (Thousand Barrels per Calendar Day)"}


class FuelsWeeklyEiaTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.folder = Path(self._tmp.name) / "weekly"
        self.record, _ = fuels_weekly_sources.load_weekly_sources()

    def run_refresh(self, data=None, **options):
        data = data if data is not None else fakes.weekly_datasets()
        fake = fakes.fake_eia(data, **options)
        report = fuels_weekly_eia.refresh_weekly(self.folder, fuels_weekly_sources.CONTENT_DIR, KEY, fake.client(),
                                                 lambda: fakes.RETRIEVED)
        return report, fake

    def stored(self, report):
        return fuels_weekly_snapshots.load_weekly(self.folder)["snapshots"][-1]

    def test_the_versions(self):
        self.assertEqual(fuels_weekly_eia.ADAPTER_VERSION, "fuels-eia-weekly-0.1")
        self.assertEqual(fuels_weekly_eia.HISTORY_DAYS, 2192)
        self.assertIs(fuels_weekly_eia.SNAPSHOT_VERSION, fuels_weekly_snapshots.SNAPSHOT_VERSION)
        self.assertFalse(hasattr(fuels_weekly_eia, "load_weekly"))
        self.assertFalse(hasattr(fuels_weekly_eia, "weekly_folder"))

    def test_the_fifteen_series_are_stored_with_week_null_and_text_values_kept(self):
        data = fakes.weekly_datasets("null_latest")
        report, _ = self.run_refresh(data)
        snapshot = self.stored(report)
        self.assertEqual(snapshot["snapshot_version"], "fuels-weekly-snapshot-0.1")
        self.assertEqual(snapshot["adapter_version"], "fuels-eia-weekly-0.1")
        self.assertEqual(snapshot["request"]["frequency"], "weekly")
        self.assertEqual(set(snapshot["series"]), set(SERIES.values()))
        for series_id, entry in snapshot["series"].items():
            self.assertEqual(entry["state"], "stored", series_id)
            self.assertEqual(entry["metadata"]["frequency"], "weekly")
            self.assertEqual([tuple(o) for o in entry["observations"]],
                             [(d.isoformat(), raw) for d, raw in data[series_id]])
        gasoline = snapshot["series"][SERIES["gasoline_stocks"]]["observations"]
        self.assertEqual(gasoline[-1], [fakes.LATEST.isoformat(), None])
        self.assertIsInstance(snapshot["series"][SERIES["utilization"]]["observations"][-1][1], str)
        self.assertEqual(report["series"][SERIES["gasoline_stocks"]]["last_week"], fakes.LATEST.isoformat())

    def test_one_series_refused_for_its_units_leaves_the_other_fourteen_stored(self):
        report, _ = self.run_refresh(rows={SERIES["distillate_stocks"]: {"units": "SYNTHETIC-DIFFERENT"}})
        states = {sid: entry["state"] for sid, entry in self.stored(report)["series"].items()}
        self.assertEqual(states.pop(SERIES["distillate_stocks"]), "refused")
        self.assertEqual(set(states.values()), {"stored"})
        self.assertEqual(len(states), 14)
        self.assertEqual(self.stored(report)["series"][SERIES["distillate_stocks"]]["observations"], [])
        self.assertIn("units changed", report["series"][SERIES["distillate_stocks"]]["problem"])

    def test_the_descriptions_eia_sent_on_2026_11_18_store_all_fifteen(self):
        report, _ = self.run_refresh(rows={sid: {"series-description": text} for sid, text in RECEIVED.items()})
        stored = self.stored(report)["series"]
        self.assertEqual({sid: entry["state"] for sid, entry in stored.items()},
                         dict.fromkeys(SERIES.values(), "stored"))
        for sid, text in RECEIVED.items():
            self.assertEqual(stored[sid]["metadata"]["description"], text)
            self.assertTrue(stored[sid]["observations"], sid)

    def test_the_page_titles_are_still_refused_the_match_stays_exact(self):
        report, _ = self.run_refresh(rows={sid: {"series-description": text} for sid, text in PAGE_TITLES.items()})
        for sid, text in PAGE_TITLES.items():
            self.assertEqual(report["series"][sid]["state"], "refused", sid)
            self.assertEqual(report["series"][sid]["problem"],
                             f"EIA describes {sid} as '{text}'; the record says '{RECEIVED[sid]}'")
        self.assertEqual(sorted(e["state"] for e in report["series"].values()), ["refused"] * 2 + ["stored"] * 13)

    def test_thursday_periods_refuse_the_series(self):
        data = fakes.weekly_datasets()
        series_id = SERIES["crude_input"]
        data[series_id] = data[series_id][:-1] + [(data[series_id][-1][0] - timedelta(days=1), "15000")]
        report, _ = self.run_refresh(data)
        self.assertEqual(report["series"][series_id]["state"], "refused")
        self.assertIn("Friday", report["series"][series_id]["problem"])
        self.assertEqual(self.stored(report)["series"][series_id]["observations"], [])

    def test_two_thursdays_seven_days_apart_refuse_the_series(self):
        data = fakes.weekly_datasets()
        series_id = SERIES["crude_input"]
        data[series_id] = data[series_id][:-2] + [(d - timedelta(days=1), v) for d, v in data[series_id][-2:]]
        report, _ = self.run_refresh(data)
        self.assertEqual(report["series"][series_id]["state"], "refused")
        self.assertEqual(self.stored(report)["series"][series_id]["observations"], [])

    def test_a_malformed_value_refuses_the_series_and_stores_nothing_of_it(self):
        series_id = SERIES["gasoline_stocks"]
        data = fakes.weekly_datasets()
        data[series_id] = data[series_id][:-1] + [(data[series_id][-1][0], "1,234")]
        report, _ = self.run_refresh(data)
        self.assertEqual(report["series"][series_id]["state"], "refused")
        self.assertIn("plain decimal", report["series"][series_id]["problem"])
        self.assertEqual(self.stored(report)["series"][series_id]["observations"], [])
        self.assertNotIn("1,234", (self.folder / f"{report['snapshot_id']}.json").read_text("utf-8"))

    def test_a_null_value_is_stored_as_null(self):
        report, _ = self.run_refresh(fakes.weekly_datasets("null_2023"))
        rows = dict(map(tuple, self.stored(report)["series"][SERIES["distillate_stocks"]]["observations"]))
        self.assertIn("2023-11-03", rows)
        self.assertIsNone(rows["2023-11-03"])

    def test_the_key_echoed_in_request_params_is_never_kept(self):
        report, fake = self.run_refresh()
        self.assertTrue(all(k == KEY for k in fake.keys))
        text = (self.folder / f"{report['snapshot_id']}.json").read_text("utf-8")
        self.assertNotIn(KEY, text)
        self.assertNotIn("api_key", text)
        self.assertNotIn(KEY, json.dumps(report))

    def test_a_reply_holding_the_key_elsewhere_aborts_with_no_file_written(self):
        with self.assertRaises(ImportRefused) as raised:
            self.run_refresh(extra={SERIES["capacity"]: {"note": "token {KEY}"}})
        self.assertNotIn(KEY, str(raised.exception))
        self.assertFalse(self.folder.exists() and any(self.folder.iterdir()))

    def test_http_429_aborts_with_no_file_written(self):
        with self.assertRaises(ImportRefused) as raised:
            self.run_refresh(status={SERIES["gross_inputs"]: (429, {"error": {"code": "OVER_RATE_LIMIT"}})})
        self.assertIn("429", str(raised.exception))
        self.assertFalse(self.folder.exists() and any(self.folder.iterdir()))

    def test_a_missing_key_aborts(self):
        with self.assertRaises(ImportRefused):
            fuels_weekly_eia.refresh_weekly(self.folder, fuels_weekly_sources.CONTENT_DIR, "", None,
                                            lambda: fakes.RETRIEVED)

    def test_the_report_carries_no_value(self):
        data = fakes.weekly_datasets()
        report, _ = self.run_refresh(data)
        self.assertEqual(set(report), {"snapshot_id", "created", "retrieved_on", "retrieved_at", "requests", "series"})
        self.assertEqual(set(next(iter(report["series"].values()))),
                         {"state", "problem", "rows", "first_week", "last_week"})
        text = json.dumps(report)
        values = {raw for rows in data.values() for _, raw in rows if raw is not None}
        self.assertFalse([v for v in values if len(v) >= 5 and f'"{v}"' in text])
        self.assertTrue(report["created"])
        self.assertGreaterEqual(report["requests"], 15)

    def test_each_request_asks_weekly_over_the_window_in_new_york_dates(self):
        _, fake = self.run_refresh()
        self.assertEqual({s for _, s, _ in fake.calls}, set(SERIES.values()))
        retrieved_on = date(2026, 11, 16)
        for _, _, params in fake.calls:
            self.assertEqual(params["frequency"], "weekly")
            self.assertEqual(params["start"], (retrieved_on - timedelta(days=2192)).isoformat())
            self.assertEqual(params["end"], retrieved_on.isoformat())
        self.assertEqual({r for r, _, _ in fake.calls}, {"petroleum/pnp/wiup", "petroleum/stoc/wstk", "petroleum/pnp/wprodrb", "petroleum/move/wkly",
                                                    "petroleum/cons/wpsup"})

    def test_the_snapshot_is_write_once(self):
        first, _ = self.run_refresh()
        second, _ = self.run_refresh()
        self.assertEqual(first["snapshot_id"], second["snapshot_id"])
        self.assertEqual((first["created"], second["created"]), (True, False))


    # One series by hand: `fuels refresh --weekly-only --series ID` (spec 0.5.72).
    def refresh_one(self, folder, series, data=None, clock=lambda: fakes.RETRIEVED):
        fake = fakes.fake_eia(fakes.weekly_datasets() if data is None else data)
        report = fuels_weekly_eia.refresh_weekly(folder, fuels_weekly_sources.CONTENT_DIR, KEY, fake.client(), clock,
                                                 series=series)
        return report, fake

    def test_one_series_requests_only_it_and_stores_what_a_full_run_stores(self):
        data = fakes.weekly_datasets()
        full = self.stored(self.run_refresh(data)[0])
        alone = Path(self._tmp.name) / "alone"
        report, fake = self.refresh_one(alone, "WDISTUS1", data)
        self.assertEqual([series for _, series, _ in fake.calls], ["WDISTUS1"])
        self.assertEqual(report["requests"], 1)
        self.assertEqual(report["series_requested"], ["WDISTUS1"])
        self.assertEqual(set(report["series"]), {"WDISTUS1"})
        [one] = fuels_weekly_snapshots.load_weekly(alone)["snapshots"]
        self.assertEqual(one["snapshot_version"], "fuels-weekly-snapshot-0.2")
        self.assertEqual(one["series_requested"], ["WDISTUS1"])
        self.assertEqual(set(one["series"]), {"WDISTUS1"})
        for key in ("observation_start", "observation_end", "retrieved_on", "retrieved_at", "sources_sha256", "request",
                    "adapter_version", "provider", "semantics"):
            self.assertEqual(one[key], full[key], key)
        self.assertEqual(one["series"]["WDISTUS1"], full["series"]["WDISTUS1"])
        self.assertEqual(one["series"]["WDISTUS1"]["state"], "stored")

    def test_one_series_retrieved_at_is_the_clock_after_the_reply(self):
        times = iter([datetime(2026, 11, 19, 15, tzinfo=timezone.utc),
                      datetime(2026, 11, 19, 15, 0, 7, tzinfo=timezone.utc)])
        report, _ = self.refresh_one(self.folder, "WDISTUS1", clock=lambda: next(times))
        self.assertEqual(report["retrieved_at"], "2026-11-19T15:00:07+00:00")
        self.assertEqual(self.stored(report)["retrieved_at"], "2026-11-19T15:00:07+00:00")
        self.assertEqual(self.stored(report)["retrieved_on"], "2026-11-19")

    def test_an_id_the_record_does_not_list_is_refused_before_any_request(self):
        fake = fakes.fake_eia(fakes.weekly_datasets())
        with self.assertRaises(ImportRefused) as caught:
            fuels_weekly_eia.refresh_weekly(self.folder, fuels_weekly_sources.CONTENT_DIR, KEY, fake.client(),
                                            lambda: fakes.RETRIEVED, series="WXXXXX")
        self.assertIn("WXXXXX", str(caught.exception))
        self.assertEqual(fake.calls, [])
        self.assertFalse(self.folder.exists())

    def test_without_series_the_file_and_report_are_as_before(self):
        """A guard: a full run's file and report are those of 0.5.71 (it passes before and after the change)."""
        report, _ = self.run_refresh()
        payload = self.stored(report)
        self.assertEqual(payload["snapshot_version"], "fuels-weekly-snapshot-0.1")
        self.assertNotIn("series_requested", payload)
        self.assertNotIn("series_requested", report)
        self.assertEqual(len(payload["series"]), 15)


class WeeklyFakesTests(unittest.TestCase):
    def rows(self, variant, role):
        return dict(fakes.weekly_datasets(variant)[SERIES[role]])

    def test_positive_holds_the_reference_weeks_and_a_changing_last_week(self):
        for role in ("gasoline_stocks", "distillate_stocks"):
            rows = self.rows("positive", role)
            for week in ("2025-11-07", "2024-11-08", "2023-11-03", "2022-11-04", "2021-11-05", "2026-11-06"):
                self.assertIn(date.fromisoformat(week), rows)
            self.assertTrue(all(d.weekday() == 4 for d in rows))
            self.assertEqual(max(rows), fakes.LATEST)
            self.assertNotEqual(rows[fakes.LATEST], rows[fakes.LATEST - timedelta(days=7)])
        util, gross, cap = (self.rows("positive", r) for r in ("utilization", "gross_inputs", "capacity"))
        self.assertEqual(util[fakes.LATEST], f"{int(gross[fakes.LATEST]) / int(cap[fakes.LATEST]) * 100:.1f}")
        self.assertEqual(fakes.weekly_datasets(), fakes.weekly_datasets())

    def test_the_mixed_store_fake_writes_a_full_file_then_a_distillate_only_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "weekly"
            full_id, one_id = fakes.write_mixed_store(folder)
            loaded = fuels_weekly_snapshots.load_weekly(folder)
            self.assertEqual(loaded["state"], "verified")
            full, one = loaded["snapshots"]
            self.assertEqual((full["snapshot_id"], one["snapshot_id"]), (full_id, one_id))
            self.assertEqual(one["series_requested"], ["WDISTUS1"])
            self.assertEqual(one["retrieved_at"], fakes.SERIES_RETRIEVED.isoformat())
            self.assertEqual(one["series"]["WDISTUS1"]["observations"][-1][0], fakes.LATER_WEEK.isoformat())
            self.assertEqual(full["series"]["WDISTUS1"]["observations"][-1][0], fakes.LATEST.isoformat())
            other = Path(tmp) / "by-command"
            done = subprocess.run([sys.executable, str(Path(fakes.__file__)), "mixed-store", str(other)],
                                  capture_output=True, text=True, timeout=120)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(sorted(p.stem for p in other.iterdir()), sorted([full_id, one_id]))

    def test_each_variant_bends_only_what_it_names(self):
        last, before = fakes.LATEST, fakes.LATEST - timedelta(days=7)
        self.assertIsNone(self.rows("null_latest", "gasoline_stocks")[last])
        self.assertNotIn(date(2023, 11, 3), self.rows("gap_2023", "distillate_stocks"))
        self.assertIn(date(2023, 10, 27), self.rows("gap_2023", "distillate_stocks"))
        self.assertIn(date(2023, 11, 10), self.rows("gap_2023", "distillate_stocks"))
        self.assertIsNone(self.rows("null_2023", "distillate_stocks")[date(2023, 11, 3)])
        self.assertIsNone(self.rows("capacity_null", "capacity")[date(2026, 10, 30)])
        self.assertEqual(max(self.rows("capacity_later", "capacity")), date(2026, 11, 13))
        self.assertEqual(max(self.rows("capacity_later", "utilization")), last)
        self.assertEqual(int(self.rows("capacity_changed", "capacity")[last]),
                         int(self.rows("positive", "capacity")[last]) + 50)
        self.assertEqual(max(self.rows("behind", "gross_inputs")), date(2026, 10, 30))
        self.assertEqual(min(self.rows("short", "crude_input")), date(2026, 8, 7))
        gap, positive = self.rows("previous_gap", "gross_inputs"), self.rows("positive", "gross_inputs")
        self.assertEqual(set(positive) - set(gap), {date(2026, 10, 30)})
        self.assertEqual({d: v for d, v in positive.items() if d != date(2026, 10, 30)}, gap)
        for role in ("utilization", "gasoline_stocks", "capacity"):
            self.assertEqual(self.rows("previous_gap", role), self.rows("positive", role))
        zero = self.rows("zero", "gasoline_stocks")
        self.assertEqual(zero[last], zero[before])
        self.assertEqual(self.rows("zero", "distillate_stocks"), self.rows("positive", "distillate_stocks"))


if __name__ == "__main__":
    unittest.main()
