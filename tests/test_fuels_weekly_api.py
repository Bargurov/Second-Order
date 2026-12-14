"""GET /api/fuels/weekly on SYNTHETIC weekly folders (tests/fuels_weekly_fakes.py) in temporary folders: no real snapshot
is read, no key is set and nothing is requested. The replies the frontend reader is tested against are captured here
(SECOND_ORDER_WRITE_FRONTEND_FIXTURES=1 writes them; otherwise they are compared by parsed JSON)."""
import inspect
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import account_fakes
import fuels_fakes
import fuels_weekly_fakes as fakes
from second_order import fuels_snapshots, fuels_weekly_snapshots, fuels_weekly_view
from second_order.api import create_app

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "frontend" / "tests" / "fixtures"
WRITE_FIXTURES = "SECOND_ORDER_WRITE_FRONTEND_FIXTURES"
ROUTE = "/api/fuels/weekly"


class Weekly(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="second-order-fuels-weekly-api-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.world = fuels_fakes.write_world(self.root)
        self.weekly = self.root / "fuels-weekly"
        self.accounts = account_fakes.World(self.root / "accounts")

    def client(self, user: str | None = "admin", weekly: Path | None = ..., **options):
        weekly = self.weekly if weekly is ... else weekly
        return self.accounts.client(user, fuels_content=self.world["content"],
                                    fuels_snapshots=self.world["snapshots"], fuels_weekly=weekly, **options)

    def get(self, **options) -> dict:
        reply = self.client(**options).get(ROUTE)
        self.assertEqual(reply.status_code, 200, reply.text)
        return reply.json()


class Access(Weekly):
    def test_admin_reads_and_a_reader_and_a_signed_out_visitor_do_not(self):
        fakes.write_weekly_snapshot(self.weekly)
        self.assertEqual(self.client().get(ROUTE).status_code, 200)
        reader = self.client(user="reader-a").get(ROUTE)
        self.assertEqual(reader.status_code, 403)
        self.assertNotIn("view_version", reader.text)
        self.assertEqual(self.client(user=None).get(ROUTE).status_code, 401)

    def test_it_is_a_read_only_route(self):
        app = self.accounts.app(fuels_content=self.world["content"], fuels_weekly=self.weekly)
        methods = set()
        for route in app.routes:
            if getattr(route, "path", None) == ROUTE:
                methods |= set(route.methods)
        self.assertEqual(methods, {"GET"})

    def test_by_default_no_weekly_snapshot_is_read_and_the_reply_says_missing(self):
        self.assertIsNone(inspect.signature(create_app).parameters["fuels_weekly"].default)
        fakes.write_weekly_snapshot(self.weekly)
        reply = self.get(weekly=None)
        self.assertEqual(reply["snapshot"]["state"], "missing")
        self.assertEqual(reply["snapshot"]["problem"], fuels_weekly_snapshots.WEEKLY_MISSING)
        self.assertTrue(all(row["latest"] is None for row in reply["series"]))

    def test_serve_lists_the_flag_with_the_sibling_folder_as_its_default(self):
        done = subprocess.run([sys.executable, "-m", "second_order", "serve", "--help"], cwd=ROOT,
                              capture_output=True, text=True, timeout=60)
        text = " ".join(done.stdout.split())
        self.assertIn("--fuels-weekly", text)
        folder = str(fuels_weekly_snapshots.weekly_folder(fuels_snapshots.SNAPSHOTS_DIR))
        self.assertIn(folder.replace(" ", ""), text.replace(" ", ""))  # the help wraps a long path at its hyphens

    def test_the_app_and_the_weekly_route_load_neither_importer(self):
        fakes.write_weekly_snapshot(self.weekly)
        code = ("import sys\nfrom pathlib import Path\nimport second_order.api as api\n"
                f"app = api.create_app(Path({str(self.root / 'none')!r}), fuels_content=Path({str(self.world['content'])!r}), "
                f"fuels_weekly=Path({str(self.weekly)!r}))\n"
                "route = next(r for r in app.routes if getattr(r, 'path', None) == '/api/fuels/weekly')\n"
                "reply = route.endpoint()\n"
                "assert reply['snapshot']['state'] == 'verified', reply['snapshot']\n"
                "print([m in sys.modules for m in ('second_order.fuels_eia', 'second_order.fuels_weekly_eia')])")
        done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.stdout.strip(), "[False, False]", done.stderr)

    def test_the_route_module_and_what_it_imports_load_no_network_module_not_even_httpx(self):
        # The whole app does load httpx (the paid and feed modules use it), so httpx is checked on the route's own chain.
        code = ("import sys, second_order.fuels_api; "
                "print([m in sys.modules for m in ('second_order.fuels_eia', 'second_order.fuels_weekly_eia', 'httpx')])")
        done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.stdout.strip(), "[False, False, False]", done.stderr)

    def test_a_world_from_write_world_alone_reads_missing_when_the_weekly_folder_does_not_exist(self):
        reply = self.get(weekly=self.root / "not-there")
        self.assertEqual(reply["snapshot"]["state"], "missing")
        self.assertEqual(reply["snapshot"]["problem"], fuels_weekly_snapshots.WEEKLY_MISSING)

    def test_the_price_route_is_unchanged_on_the_same_world(self):
        fakes.write_weekly_snapshot(self.weekly)
        with_weekly = self.client().get("/api/fuels").json()
        without = self.client(weekly=None).get("/api/fuels").json()
        self.assertEqual(with_weekly, without)
        self.assertEqual(with_weekly["view_version"], "fuels-view-0.7")

    def test_a_failure_while_the_view_is_built_is_a_500_naming_the_type_only(self):
        for error, word in ((KeyError("/secret/place"), "KeyError"), (ValueError("/secret/place"), "ValueError"),
                            (TypeError("/secret/place"), "TypeError"), (OSError("/secret/place"), "OSError")):
            with self.subTest(error=word), mock.patch.object(fuels_weekly_view, "view", side_effect=error):
                reply = self.client().get(ROUTE)
                self.assertEqual(reply.status_code, 500)
                self.assertIn(f"({word})", reply.json()["detail"])
                self.assertNotIn("secret", reply.text)

    def test_a_refusal_keeps_its_status_and_names_no_path(self):
        broken = self.root / "broken"
        broken.mkdir()
        (broken / "weekly-sources.json").write_text("[1, 2]", encoding="utf-8")
        reply = self.accounts.client("admin", fuels_content=broken, fuels_weekly=self.weekly).get(ROUTE)
        self.assertEqual(reply.status_code, 500)
        self.assertNotIn(str(self.root), reply.text)


class Fixtures(Weekly):
    def test_frontend_fixtures(self):
        """The replies the frontend reader is tested against: captured from this producer, never hand-written."""
        served = {}
        served["fuels-weekly-missing.json"] = self.get()  # no weekly folder yet
        for name, options in (("fuels-weekly.json", {"variant": "positive"}),
                              ("fuels-weekly-null.json", {"variant": "null_latest"}),
                              ("fuels-weekly-gap.json", {"variant": "gap_2023"}),
                              ("fuels-weekly-capacity.json", {"variant": "capacity_null"}),
                              ("fuels-weekly-behind.json", {"variant": "behind"}),
                              ("fuels-weekly-late.json", {"variant": "utilization_late"}),
                              ("fuels-weekly-late-capacity.json", {"variant": "utilization_late_capacity_gap"})):
            shutil.rmtree(self.weekly, ignore_errors=True)
            fakes.write_weekly_snapshot(self.weekly, **options)
            served[name] = self.get()
        shutil.rmtree(self.weekly)
        done = subprocess.run([sys.executable, str(Path(fakes.__file__)), "refused-snapshot", str(self.weekly)],
                              cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        served["fuels-weekly-refused.json"] = self.get()
        shutil.rmtree(self.weekly)
        fakes.write_mixed_store(self.weekly)  # a full file, then a newer distillate-stocks-only file (--series)
        served["fuels-weekly-series.json"] = self.get()
        shutil.rmtree(self.weekly)
        fakes.write_history_store(self.weekly)  # a full file, then a newer distillate file from EIA's history file
        served["fuels-weekly-history.json"] = self.get()
        for name, reply in served.items():
            text = json.dumps(reply, ensure_ascii=False)
            self.assertNotIn(str(self.root), text, name)
            self.assertNotIn("second-order-fuels-weekly-api", text, name)
            path = FIXTURES / name
            if os.environ.get(WRITE_FIXTURES) == "1":
                path.write_bytes((json.dumps(reply, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
            else:
                self.assertEqual(reply, json.loads(path.read_text(encoding="utf-8")),
                                 f"{name} is stale; regenerate it with {WRITE_FIXTURES}=1 python -B -m unittest discover "
                                 "-s tests -p test_fuels_weekly_api.py")


if __name__ == "__main__":
    unittest.main()
