"""The Data Hub's catalog and calendars: read strictly, never fetching. Synthetic mutations only; no data/ folder."""
import argparse
import copy
import json
import re
import shlex
import shutil
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import pandas_market_calendars

from second_order import data_hub_catalog as hub
from second_order import data_hub_uses as uses
from second_order import fuels_sources, fuels_weekly_sources, fuels_weekly_view

ROOT = Path(__file__).resolve().parent.parent
FAMILY_IDS = ["eia-prices", "eia-weekly", "h15", "fred", "cbs"]


class _Parsed(Exception):
    def __init__(self, namespace):
        super().__init__("parsed")
        self.namespace = namespace


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for name in ("catalog.json", "calendars.json"):
            shutil.copy(hub.CONTENT_DIR / name, self.tmp / name)

    def mutate(self, change, name="catalog.json"):
        path = self.tmp / name
        shutil.copy(hub.CONTENT_DIR / name, path)  # Each mutation starts from the committed file.
        doc = json.loads(path.read_text(encoding="utf-8"))
        change(doc)
        path.write_text(json.dumps(doc), encoding="utf-8")

    def refused(self, change, place, bad=None, name="catalog.json"):
        self.mutate(change, name)
        with self.assertRaises(hub.CatalogRefused) as caught:
            hub.load_catalog(self.tmp)
        self.assertIn(place, str(caught.exception))
        if bad:
            self.assertNotIn(bad, str(caught.exception))

    def test_committed_catalog_loads(self):
        catalog = hub.load_catalog()
        self.assertEqual(catalog["version"], "data-hub-catalog-0.1")
        self.assertEqual([family["id"] for family in catalog["families"]], FAMILY_IDS)
        self.assertEqual(len(catalog["series"]), 27)
        self.assertRegex(catalog["sha256"], r"^[0-9a-f]{64}$")
        prefixes = {family["id"]: family["prefix"] for family in catalog["families"]}
        for hub_id, series in catalog["series"].items():
            self.assertEqual(hub_id, f"{prefixes[series['family']]}:{series['source_id']}")
        self.assertEqual(catalog["series"]["h15:RIFLGFCY02_N.B"]["observable_id"], "yield:ust2y_cmt_h15")
        self.assertEqual(hub.USE_CLASSES, ("context", "showcase", "research", "neither"))
        fred = catalog["families"][3]
        self.assertEqual(fred["refresh"], [])
        self.assertEqual([use["class"] for use in fred["use_classes"]], ["showcase"])
        self.assertTrue(fred["restriction"])

    def test_every_fuels_series_is_catalogued(self):
        catalog = hub.load_catalog()
        held = {series["source_id"] for hub_id, series in catalog["series"].items() if hub_id.startswith("eia:")}
        sources, _ = fuels_sources.load_sources(fuels_sources.CONTENT_DIR)
        expected = {entry["series_id"] for entry in sources["series"]} | set(fuels_weekly_sources.SERIES.values())
        self.assertEqual(held, expected)

    def test_balance_routes_and_source_metadata_follow_the_weekly_record(self):
        catalog = hub.load_catalog()
        record = json.loads((ROOT / "content/fuels/weekly-sources.json").read_text(encoding="utf-8"))
        weekly = {s["series_id"]: s for s in record["series"]}
        for key in ("WDIRPUS2", "WDIIMUS2", "WDIEXUS2", "WDIUPUS2"):
            with self.subTest(key=key):
                row = catalog["series"]["eia:" + key]
                self.assertEqual((row["label"], row["unit"], row["frequency"]),
                                 (weekly[key]["label"], weekly[key]["unit"], "weekly"))
                self.assertIn("content/balance/us-distillate-weekly/definition.json", row["used_by"])
        for family in catalog["families"]:
            for step in family["refresh"]:
                if step["command"] in ("python -m second_order fuels refresh",
                                       "python -m second_order fuels refresh --weekly-only"):
                    self.assertIn(f"{len(weekly)} weekly series", step["requests"])

    def test_refusals(self):
        self.refused(lambda d: d["families"][0].update(bogus=1), "families[0]")
        self.refused(lambda d: d["families"][1]["series"][0].update(bogus=1), "families[1].series[0]")
        self.refused(lambda d: d["families"][1]["series"][2].update(hub_id=d["families"][0]["series"][0]["hub_id"]),
                     "families[1].series[2].hub_id", "eia:RBRTE")
        self.refused(lambda d: d["families"][2].update(reader="nonesuch"), "families[2].reader", "nonesuch")
        self.refused(lambda d: d["families"][0]["use_classes"][0].update({"class": "scored"}),
                     "families[0].use_classes[0].class", "scored")
        self.refused(lambda d: d["families"][0].update(use_classes=[]), "families[0].use_classes")
        self.refused(lambda d: d["families"][0].update(freshness={"desk_family": "nope"}),
                     "families[0].freshness.desk_family", "nope")
        self.refused(lambda d: d["families"][0]["series"][0].update(calendars=["zz-closed"]),
                     "families[0].series[0].calendars[0]", "zz-closed")
        self.refused(lambda d: d["families"][3].pop("restriction"), "families[3].restriction")
        self.refused(lambda d: d["families"][3].update(refresh=copy.deepcopy(d["families"][4]["refresh"][:1])),
                     "families[3].refresh")
        self.refused(lambda d: d.update(version="data-hub-catalog-9"), "version", "data-hub-catalog-9")

    def test_refuses_a_bad_calendars_file(self):
        self.refused(lambda d: d["calendars"][0].update(bogus=1), "calendars[0]", name="calendars.json")
        self.refused(lambda d: d["calendars"].append(copy.deepcopy(d["calendars"][0])), "calendars[3].id",
                     "sifma-us", name="calendars.json")

    def test_commands_parse_with_the_real_parser(self):
        from second_order import __main__ as entry
        original = argparse.ArgumentParser.parse_args

        def capture(parser, args=None, namespace=None):
            raise _Parsed(original(parser, args, namespace))

        fixed = {"<id>": next(iter(fuels_weekly_sources.SERIES.values())), "<date>": "2026-01-02",
                 "WEEK=VALUE": "2026-01-02=1"}
        count = 0
        for family in hub.load_catalog()["families"]:
            for refresh in family["refresh"]:
                text = refresh["command"]
                for key, value in fixed.items():
                    text = text.replace(key, value)
                self.assertTrue(text.startswith("python -m second_order "), text)
                argv = ["second_order"] + shlex.split(text[len("python -m second_order "):])
                with mock.patch.object(sys, "argv", argv), \
                        mock.patch.object(argparse.ArgumentParser, "parse_args", capture):
                    try:
                        entry.main()
                    except _Parsed:
                        count += 1
                    except SystemExit as stop:
                        self.fail(f"does not parse (exit {stop.code}): {refresh['command']}")
                    else:
                        self.fail(f"was run, not parsed: {refresh['command']}")
        self.assertGreaterEqual(count, 12)
        commands = {r["command"] for f in hub.load_catalog()["families"] for r in f["refresh"]}
        self.assertIn("python -m second_order serve --enable-market-retrieval", commands)

    def listed(self):
        for series in hub.load_catalog()["series"].values():
            for field in ("used_by", "plumbing"):
                for item in series[field]:
                    yield series, field, item

    def test_listed_paths_and_routes_exist(self):
        routes = (ROOT / "frontend" / "src" / "routes.ts").read_text(encoding="utf-8")
        for series, field, item in self.listed():
            if item.startswith("/"):
                # The weekly report delegates URL validation to its reader.
                source = routes
                if item == "/fuels/analogues":
                    self.assertIn('import { analoguesLocation } from "./analogues.ts"', routes)
                    self.assertIn("analoguesLocation(pathname, search)", routes)
                    source = (ROOT / "frontend/src/analogues.ts").read_text(encoding="utf-8")
                self.assertRegex(item, r"^/[^/]", f"a route needs a path segment: {item}")
                # As routes.ts writes it: in quotes, or inside a pattern with its slashes escaped.
                found = any(re.search("[\"'`^]" + re.escape(form), source) for form in (item, item.replace("/", "\\/")))
                self.assertTrue(found, f"{series['hub_id']} {field}: route {item}")
            else:
                self.assertTrue((ROOT / item).exists(), f"{series['hub_id']} {field}: {item}")

    def test_about_points_at_a_record_that_holds_its_key(self):
        for hub_id, series in hub.load_catalog()["series"].items():
            path = ROOT / series["about"]["file"]
            self.assertTrue(path.is_file(), f"{hub_id}: about.file")
            self.assertIn(series["about"]["key"], path.read_text(encoding="utf-8"), f"{hub_id}: about.key")

    def test_local_investigations_list_the_series_they_use(self):
        rows = hub.load_catalog()["series"]
        expected = {"eia:" + code for code in ("WDISTUS1", "WDIRPUS2", "WDIIMUS2", "WDIEXUS2", "WDIUPUS2")}

        def using(route):
            return {k for k, v in rows.items() if route in v["used_by"]}

        self.assertEqual(using("/israel/analogues"), {"cbs:120010"})
        self.assertEqual(using("/events/mechanisms/distillate"), expected)
        self.assertEqual(using("/fuels/balance"), expected | {"eia:WPULEUS3", "eia:WOCLEUS2"})

    def test_cbs_is_used_by_the_events_home_rows(self):
        self.assertIn("frontend/src/components/ReleaseRow.tsx", hub.load_catalog()["series"]["cbs:120010"]["used_by"])

    def test_fuels_route_lists_only_prices_and_the_series_on_the_weekly_page(self):
        prices, _ = fuels_sources.load_sources(fuels_sources.CONTENT_DIR)
        weekly = fuels_weekly_view.view(fuels_sources.CONTENT_DIR, None)
        on_page = {entry["series_id"] for entry in prices["series"] + weekly["series"]}
        listed = {series["source_id"] for series in hub.load_catalog()["series"].values()
                  if "/fuels" in series["used_by"]}
        self.assertEqual(listed, on_page)

    def test_every_file_naming_a_series_is_listed_for_it(self):
        own = {"content/data-hub/catalog.json", "content/data-hub/calendars.json"}
        for series in hub.load_catalog()["series"].values():
            listed = [ROOT / item for item in series["used_by"] + series["plumbing"] if not item.startswith("/")]
            for name in uses.mentions([ROOT / folder for folder in ("content", "research", "second_order")],
                                      series["source_id"]):
                path = ROOT / name
                if name in own:
                    continue
                self.assertTrue(any(path == item or item in path.parents for item in listed),
                                f"{name} names {series['hub_id']} but is not listed")

    def test_hub_modules_name_no_series(self):
        ids = {series["source_id"] for series in hub.load_catalog()["series"].values() if not series["source_id"].isdigit()}
        modules = sorted((ROOT / "second_order").glob("data_hub_*.py"))
        for series_id in ids:
            self.assertEqual(uses.mentions(modules, series_id), [], series_id)


class CalendarTests(unittest.TestCase):
    def setUp(self):
        self.calendars = hub.load_calendars()

    def test_the_library_version_is_the_recorded_one(self):
        self.assertEqual(self.calendars["library_version"], pandas_market_calendars.__version__)
        self.assertEqual(self.calendars["version"], "data-hub-calendars-0.1")
        self.assertRegex(self.calendars["sha256"], r"^[0-9a-f]{64}$")

    def test_each_calendar_has_a_source(self):
        self.assertEqual(list(self.calendars["calendars"]), ["sifma-us", "uk-lse", "cme-energy"])
        for entry in self.calendars["calendars"].values():
            self.assertTrue(entry["label"])
            self.assertTrue(entry["source"]["url"].startswith("https://"))
            date.fromisoformat(entry["source"]["read_on"])

    def test_closures_between_equals_closure(self):
        c = self.calendars
        days = [date(2025, 11, 11), date(2026, 4, 3), date(2026, 8, 31), date(1976, 7, 5), date(1962, 12, 25),
                date(2026, 11, 25), date(2026, 8, 29), date(2026, 12, 25)]
        for ids in (["sifma-us"], ["uk-lse"], ["sifma-us", "cme-energy"], ["uk-lse", "sifma-us"], []):
            found = hub.closures_between(c, ids, date(1962, 1, 1), date(2026, 12, 31))
            for day in days:
                self.assertEqual(found.get(day), hub.closure(c, ids, day), f"{ids} {day}")
        with self.assertRaises(hub.CatalogRefused):
            hub.closures_between(c, ["nowhere"], date(2026, 1, 1), date(2026, 2, 1))
        self.assertEqual(hub.closures_between(c, ["sifma-us"], date(2026, 2, 1), date(2026, 1, 1)), {})

    def test_closures_between_a_long_span_is_fast(self):
        import time
        started = time.monotonic()
        found = hub.closures_between(self.calendars, ["sifma-us"], date(1962, 1, 1), date(2026, 12, 14))
        self.assertLess(time.monotonic() - started, 3)
        self.assertGreater(len(found), 500)

    def test_closures(self):
        c = self.calendars
        self.assertEqual(hub.closure(c, ["uk-lse"], date(2026, 8, 31)), "London Stock Exchange: Summer Bank Holiday")
        self.assertIn("Veterans Day", hub.closure(c, ["sifma-us"], date(2025, 11, 11)))
        self.assertIsNone(hub.closure(c, ["sifma-us"], date(2026, 11, 25)))
        self.assertEqual(hub.closure(c, ["sifma-us"], date(2026, 11, 26)), "SIFMA: Thanksgiving")
        self.assertIsNone(hub.closure(c, [], date(2026, 12, 25)))
        # SIFMA's Good Friday rule ends in 2020, so the second calendar names it.
        self.assertIsNone(hub.closure(c, ["sifma-us"], date(2026, 4, 3)))
        self.assertEqual(hub.closure(c, ["sifma-us", "cme-energy"], date(2026, 4, 3)),
                         "CME Globex energy: Good Friday 1908+")
        # The first calendar that names the day wins; a weekend is never a closure.
        self.assertTrue(hub.closure(c, ["uk-lse", "sifma-us"], date(2026, 12, 25)).startswith("London"))
        self.assertIsNone(hub.closure(c, ["uk-lse", "sifma-us"], date(2026, 8, 29)))

    def test_a_weekday_without_a_sifma_session_is_named_when_no_rule_does(self):
        with mock.patch("second_order.market_calendar.expected_sessions", return_value=set()):
            self.assertEqual(hub.closure(self.calendars, ["sifma-us"], date(2026, 11, 25)), "SIFMA: no session")

    def test_refuses_an_unknown_calendar(self):
        with self.assertRaises(hub.CatalogRefused):
            hub.closure(self.calendars, ["nowhere"], date(2026, 11, 25))


if __name__ == "__main__":
    unittest.main()
