"""The copper decision sheet route (decision_sheet_api, decision_sheet_view) on the SYNTHETIC world: the draft thesis v2
and magnitudes v1, a newer published thesis, an absent magnitudes folder, absent retained sources, a changed thesis pin,
no write route, and a golden reply the frontend reader is tested against (SECOND_ORDER_WRITE_FRONTEND_FIXTURES=1 writes
it; otherwise the reply is compared by parsed JSON)."""
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import shutil
import sys
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import magnitudes_fakes as mf  # noqa: E402
from test_event_chain_api import FIXTURES, WRITE_FIXTURES, Api  # noqa: E402
from test_event_chain_view import read_json, tree, write_json  # noqa: E402
from second_order import decision_sheet_view as sheet  # noqa: E402

PATH = "/api/theses/copper/decision-sheet"
CLOCK = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)
GOLDEN = "decision-sheet-view.json"


class Sheet(Api):
    def options(self):
        return super().options() | {"copper_clock": lambda: CLOCK}

    def v2(self, published_on=None, magnitudes=True):
        mf.write_thesis_v2(self.folders, published_on)
        if magnitudes:
            mf.write_magnitudes(self.folders.theses, [mf.magnitudes_v1(self.folders)], [None])

    def get(self):
        with self.app() as client:
            return client.get(PATH)

    def body(self) -> dict:
        reply = self.get()
        self.assertEqual(reply.status_code, 200, reply.text)
        return reply.json()


class Tests(Sheet):
    def test_draft_v2_sheet_reads_the_pinned_draft(self):
        self.v2()
        body = self.body()
        self.assertEqual(body["view_version"], sheet.VIEW_VERSION)
        self.assertEqual(body["thesis"]["version"], 2)
        self.assertTrue(body["thesis"]["draft"])
        self.assertEqual(body["thesis"]["latest_published"], 1)
        self.assertIsNone(body["thesis"]["newer"])
        self.assertEqual(body["magnitudes"]["state"], "available")
        self.assertTrue(body["magnitudes"]["draft"])
        self.assertNotIn("stance", body)
        self.assertNotIn("notes", body)
        self.assertEqual(body["today"], "2026-12-08")
        self.assertIn("3.37%", body["grasberg"]["sentence"]["text"])
        self.assertIsNotNone(body["readings"])

    def test_newer_published_thesis_is_named(self):
        self.v2("2026-11-20")
        v3 = read_json(self.folders.theses / "copper" / "v2.json") | {"version": 3, "previous_version": 2}
        write_json(self.folders.theses / "copper" / "v3.json", v3)
        index = read_json(self.folders.theses / "copper" / "index.json")
        from second_order import bis_snapshot
        index["versions"].append({"version": 3, "file": "v3.json", "sha256": bis_snapshot.sha256(bis_snapshot.canonical(v3)),
                                  "published_on": "2026-11-25"})
        write_json(self.folders.theses / "copper" / "index.json", index)
        mf.write_magnitudes(self.folders.theses, [mf.magnitudes_v1(self.folders)], [None])
        body = self.body()
        self.assertEqual(body["thesis"]["version"], 2)
        self.assertEqual(body["thesis"]["latest_published"], 3)
        self.assertEqual(body["thesis"]["newer"], sheet.NEWER.format(published=3, version=2))
        self.assertEqual(body["magnitudes"]["state"], "available")

    def test_absent_magnitudes_folder_keeps_readings(self):
        self.v2(magnitudes=False)
        body = self.body()
        self.assertEqual(body["magnitudes"]["state"], "refused")
        self.assertEqual(body["magnitudes"]["problem"], "No magnitudes version is held.")
        self.assertEqual(body["thesis"]["version"], 2)
        self.assertIsNotNone(body["readings"])
        self.assertEqual(body["sheet_readings"], [])
        self.assertEqual(body["watch"], [])
        self.assertIsNone(body["grasberg"]["sentence"]["text"])
        self.assertEqual(body["grasberg"]["sentence"]["problem"], "No magnitudes version is held.")

    def test_absent_magnitudes_on_a_plain_thesis_serves_no_readings(self):
        body = self.body()  # the world's thesis-0.1 version 1 only
        self.assertEqual(body["thesis"]["version"], 1)
        self.assertIsNone(body["readings"])
        self.assertIsNone(body["observations"])
        self.assertEqual(body["magnitudes"]["state"], "refused")

    def test_price_through_and_days_old(self):
        self.v2()
        price = self.body()["price"]
        self.assertEqual(price["headline"]["ref"], "fcx:r3-lme-avg-q3-2026")
        end = price["headline"]["period_end"]
        self.assertIsNotNone(end)
        self.assertEqual(price["through"], end)
        self.assertEqual(price["days_old"], (date(2026, 12, 8) - date.fromisoformat(end)).days)
        self.assertEqual(len(price["others"]), 2)

    def test_missing_thesis_sources_withhold_lines_not_the_page(self):
        self.v2()
        shutil.rmtree(self.folders.thesis_sources)
        body = self.body()
        self.assertIsNone(body["grasberg"]["sentence"]["text"])
        self.assertTrue(body["grasberg"]["sentence"]["problem"])
        self.assertEqual(body["thesis"]["version"], 2)

    def test_refused_magnitudes_keep_readings(self):
        self.v2()
        path = self.folders.theses / "copper" / "magnitudes" / "v1.json"
        doc = read_json(path)
        doc["pins"]["thesis"]["sha256"] = "0" * 64
        index_path = path.parent / "index.json"
        mf.write_magnitudes(self.folders.theses, [doc], [None])
        body = self.body()
        self.assertEqual(body["magnitudes"]["state"], "refused")
        self.assertTrue(body["magnitudes"]["problem"])
        self.assertIsNotNone(body["readings"])
        self.assertEqual(body["sheet_readings"], [])
        self.assertTrue(index_path.is_file())

    def test_pin_to_a_version_the_index_lacks_falls_back_to_the_latest(self):
        self.v2()
        doc = mf.magnitudes_v1(self.folders)
        doc["pins"]["thesis"]["version"] = 9
        mf.write_magnitudes(self.folders.theses, [doc], [None])
        body = self.body()
        self.assertEqual(body["magnitudes"]["state"], "refused")
        self.assertEqual(body["thesis"]["version"], 2)
        self.assertIsNotNone(body["readings"])

    def test_malformed_period_end_leaves_days_old_null(self):
        self.v2()
        from unittest.mock import patch
        from second_order import magnitudes
        real = magnitudes.resolve(self.folders)
        real["records"]["fcx:r3-lme-avg-q3-2026"]["period_end"] = "2026-09"
        with patch("second_order.magnitudes.resolve", return_value=real):
            body = self.body()
        self.assertIsNone(body["price"]["through"])
        self.assertIsNone(body["price"]["days_old"])

    def test_no_write_route_added(self):
        self.v2()
        with self.app() as client:
            for method in ("post", "put", "delete", "patch"):
                self.assertEqual(getattr(client, method)(PATH).status_code, 405, method)

    def test_reads_write_nothing(self):
        self.v2()
        before = tree(self.root / "world")
        with self.app() as client:
            client.get(PATH)
            client.get(PATH)
        self.assertEqual(before, tree(self.root / "world"))
        self.assertFalse((self.root / "research-notes").exists())

    def test_golden_reply(self):
        self.v2()
        reply = self.body()
        text = json.dumps(reply, indent=1, ensure_ascii=False) + "\n"
        self.assertNotIn(str(self.root), text)
        path = FIXTURES / GOLDEN
        if os.environ.get(WRITE_FIXTURES) == "1":
            path.write_bytes(text.encode("utf-8"))
        else:
            self.assertEqual(reply, json.loads(path.read_text(encoding="utf-8")),
                             f"{GOLDEN} is stale; regenerate it with {WRITE_FIXTURES}=1 python -m unittest "
                             "tests.test_decision_sheet_api")


if __name__ == "__main__":
    unittest.main()
