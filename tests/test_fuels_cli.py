"""The fuels commands: reports carry dates, states and counts, never a price, change or crack value."""
import contextlib
from datetime import date, datetime, timedelta, timezone
import io
import json
import re
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import httpx
import keyring
from keyring.backends import fail
import fuels_weekly_fakes as weekly_fakes
from fuels_fakes import FAKE_KEY, RETRIEVED, FakeEia, FakeVault, MemoryKeyStore, OtherKeyring, datasets
from second_order import fuels_cli, fuels_key, fuels_snapshots, fuels_sources
from second_order.__main__ import main
from second_order.fuels_cli import refresh_report, status_report

CONTENT = fuels_sources.CONTENT_DIR
ROOT = Path(__file__).resolve().parent.parent
# A command run here never reaches the real Windows Credential Manager: keyring's null backend is not its backend,
# so the key commands and a refresh without EIA_API_KEY refuse it before any use.
NO_STORED_KEY = {"PYTHON_KEYRING_BACKEND": "keyring.backends.null.Keyring"}
_previous = None


def setUpModule():
    """In-process, keyring's backend fails on any use, so a path that slips past the fakes fails instead."""
    global _previous
    _previous = keyring.get_keyring()
    keyring.set_keyring(fail.Keyring())


def tearDownModule():
    keyring.set_keyring(_previous)


def keys_in(value) -> set:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in keys_in(v)}
    if isinstance(value, list):
        return {k for v in value for k in keys_in(v)}
    return set()


def command(*args, env=None, stdin=subprocess.DEVNULL):
    env = {**(os.environ if env is None else env), **NO_STORED_KEY}
    return subprocess.run([sys.executable, "-m", "second_order", *args], cwd=ROOT, capture_output=True, text=True,
                          env=env, stdin=stdin, timeout=60)  # a prompt that waits on the console fails, not hangs


class FuelsCliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.snapshots = Path(self._tmp.name) / "snapshots"

    def test_reports_carry_no_values(self):
        report = refresh_report(self.snapshots, CONTENT, FAKE_KEY, None, FakeEia(datasets()).client(),
                                lambda: RETRIEVED)
        status = status_report(CONTENT, self.snapshots)
        latest_payload = fuels_snapshots.load_all(self.snapshots)["snapshots"][-1]
        raws = {raw for entry in latest_payload["series"].values() for _, raw in entry["observations"] if raw}
        text = json.dumps([report, status])
        self.assertTrue(raws)
        self.assertEqual([raw for raw in raws if raw in text], [])
        self.assertEqual(keys_in([report, status]) & {"value", "shown", "basket", "crack", "change", "inputs"},
                         set())
        self.assertEqual(status["latest"]["barrel_date"], "2026-11-03")
        self.assertEqual(report["next"], "python -m second_order fuels status")
        self.assertEqual(status["snapshots"], 1)
        self.assertEqual(status["latest"]["snapshot_id"], report["snapshot_id"])
        self.assertEqual((status["latest"]["provider"], status["latest"]["retrieved_on"]), ("eia", "2026-11-06"))
        self.assertEqual({s["publication_date"] for s in status["latest"]["series"].values()}, {None})
        self.assertNotIn(FAKE_KEY, text)

    def test_status_without_snapshots(self):
        status = status_report(CONTENT, self.snapshots)
        self.assertEqual(status["snapshots"], 0)
        self.assertIsNone(status["latest"])

    def test_without_a_key_nothing_is_requested(self):
        env = {k: v for k, v in os.environ.items() if k not in ("EIA_API_KEY", "FRED_API_KEY")}
        done = command("fuels", "refresh", "--snapshots", str(self.snapshots), env=env)
        self.assertEqual(done.returncode, 1)
        self.assertIn("EIA_API_KEY", done.stderr)
        self.assertFalse(self.snapshots.exists())
        blank = command("fuels", "refresh", "--snapshots", str(self.snapshots), env={**env, "EIA_API_KEY": "  "})
        self.assertEqual(blank.returncode, 1)
        self.assertIn("EIA_API_KEY", blank.stderr)
        for done in (done, blank):
            self.assertIn("EIA_API_KEY is not set", done.stderr)
            self.assertIn("keyring is not using Windows Credential Manager here (Keyring)", done.stderr)

    def test_a_provider_failure_prints_failed_without_the_key_and_writes_nothing(self):
        """The refresh path end to end through main(): EIA answers 403 with the key in its message."""
        fake = FakeEia(datasets(), status={"RBRTE": (403, {"error": {"code": "API_KEY_INVALID", "message": "{KEY}"}})})
        argv = ["second_order", "fuels", "refresh", "--snapshots", str(self.snapshots)]
        import httpx
        real_client = httpx.Client
        with (mock.patch.object(sys, "argv", argv), mock.patch.dict(os.environ, {"EIA_API_KEY": FAKE_KEY}),
              mock.patch("httpx.Client", lambda **_: real_client(transport=httpx.MockTransport(fake))),
              mock.patch("sys.stderr") as stderr, mock.patch("sys.stdout")):
            self.assertEqual(main(), 1)
        written = "".join(call.args[0] for call in stderr.write.call_args_list)
        self.assertIn("Failed: EIA request for RBRTE returned HTTP 403 (API_KEY_INVALID)", written)
        self.assertNotIn(FAKE_KEY, written)
        self.assertFalse(self.snapshots.exists())

    def run_main(self, argv, store=None, environ=None):
        """main() in process with the given key store (default: an empty one in memory); returns (exit code, stdout,
        stderr, FakeEia)."""
        import io
        import httpx
        fake, real_client = FakeEia(datasets()), httpx.Client
        environ = {k: v for k, v in os.environ.items() if k != "EIA_API_KEY"} | (environ or {})
        with (mock.patch.object(sys, "argv", ["second_order", *argv]), mock.patch.dict(os.environ, environ, clear=True),
              mock.patch.object(fuels_key, "default_store", lambda: MemoryKeyStore() if store is None else store),
              mock.patch("httpx.Client", lambda **_: real_client(transport=httpx.MockTransport(fake))),
              mock.patch("sys.stdout", new_callable=io.StringIO) as out,
              mock.patch("sys.stderr", new_callable=io.StringIO) as err):
            code = main()
        return code, out.getvalue(), err.getvalue(), fake

    def test_refresh_reads_the_stored_key_when_the_variable_is_unset(self):
        store = fuels_key.KeyringStore(FakeVault(FAKE_KEY))
        code, out, err, fake = self.run_main(["fuels", "refresh", "--snapshots", str(self.snapshots)], store)
        self.assertEqual(code, 0, err)
        self.assertEqual(fake.keys, [FAKE_KEY] * 20)  # 5 price requests plus 15 weekly requests in the same refresh
        self.assertEqual(json.loads(out)["key_from"], "Windows Credential Manager")
        written = b"".join(path.read_bytes() for path in self.snapshots.iterdir())
        self.assertNotIn(FAKE_KEY, out + err)
        self.assertNotIn(FAKE_KEY.encode(), written)

    def test_weekly_only_reads_the_key_like_the_default(self):
        """The flag takes the key the default takes: the stored one when the variable is unset, else it refuses."""
        store = fuels_key.KeyringStore(FakeVault(FAKE_KEY))
        code, out, err, fake = self.run_main(["fuels", "refresh", "--weekly-only", "--snapshots", str(self.snapshots)],
                                             store)
        self.assertEqual(code, 0, err)
        self.assertEqual(fake.keys, [FAKE_KEY] * 15)  # the fifteen weekly requests only
        self.assertEqual(json.loads(out)["key_from"], "Windows Credential Manager")
        self.assertNotIn(FAKE_KEY, out + err)
        nowhere = Path(self._tmp.name) / "no-key" / "snapshots"
        env = {k: v for k, v in os.environ.items() if k not in ("EIA_API_KEY", "FRED_API_KEY")}
        done = command("fuels", "refresh", "--weekly-only", "--snapshots", str(nowhere), env=env)
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertTrue(done.stderr.startswith("Failed: "), done.stderr)
        self.assertIn("EIA_API_KEY is not set", done.stderr)
        self.assertFalse(nowhere.parent.exists())

    def test_weekly_only_refuses_start(self):
        """--start is the price window: with --weekly-only it is refused before a key is read or a request sent."""
        env = {k: v for k, v in os.environ.items() if k != "EIA_API_KEY"}
        done = command("fuels", "refresh", "--weekly-only", "--start", "2026-01-01", "--snapshots", str(self.snapshots),
                       env=env)
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertIn("not allowed with argument", done.stderr)
        self.assertEqual(done.stdout, "")
        self.assertFalse(self.snapshots.parent.joinpath("weekly").exists())
        self.assertFalse(self.snapshots.exists())

    def test_the_variable_overrides_the_stored_key(self):
        other = "ZYXWVUTSRQPONMLKJIHGFEDCBA9876543210abcd"
        store = fuels_key.KeyringStore(FakeVault(other))
        code, out, err, fake = self.run_main(["fuels", "refresh", "--snapshots", str(self.snapshots)], store,
                                             environ={"EIA_API_KEY": FAKE_KEY})
        self.assertEqual(code, 0, err)
        self.assertEqual(set(fake.keys), {FAKE_KEY})
        self.assertEqual(json.loads(out)["key_from"], "EIA_API_KEY")
        self.assertNotIn(other, out + err)

    def test_with_the_variable_set_another_store_is_never_touched(self):
        backend = OtherKeyring("ZYXWVUTSRQPONMLKJIHGFEDCBA9876543210abcd")
        code, out, err, fake = self.run_main(["fuels", "refresh", "--snapshots", str(self.snapshots)],
                                             fuels_key.KeyringStore(backend), environ={"EIA_API_KEY": FAKE_KEY})
        self.assertEqual(code, 0, err)
        self.assertEqual(set(fake.keys), {FAKE_KEY})
        self.assertEqual(backend.calls, [])

    def test_without_the_variable_another_store_is_refused_before_use(self):
        backend = OtherKeyring()
        code, out, err, fake = self.run_main(["fuels", "refresh", "--snapshots", str(self.snapshots)],
                                             fuels_key.KeyringStore(backend))
        self.assertEqual(code, 1)
        self.assertIn("not using Windows Credential Manager here (OtherKeyring)", err)
        self.assertEqual((backend.calls, fake.keys, out), ([], [], ""))
        self.assertFalse(self.snapshots.exists())

    def test_saving_a_key_stores_it_and_requests_nothing(self):
        store = MemoryKeyStore()
        with (mock.patch.object(fuels_key, "default_store", lambda: store),
              mock.patch.object(fuels_key, "_interactive", lambda: True),
              mock.patch("getpass.getpass", side_effect=[FAKE_KEY, FAKE_KEY]),
              mock.patch("httpx.Client", side_effect=AssertionError("a request was made")),
              mock.patch.object(sys, "argv", ["second_order", "fuels", "key", "set"]),
              mock.patch("sys.stdout") as stdout, mock.patch("sys.stderr")):
            self.assertEqual(main(), 0)
        printed = "".join(call.args[0] for call in stdout.write.call_args_list)
        self.assertEqual(store.key, FAKE_KEY)
        self.assertFalse(json.loads(printed)["refreshed"])
        self.assertNotIn(FAKE_KEY, printed)

    def test_key_status_prints_presence_only(self):
        code, out, err, _ = self.run_main(["fuels", "key", "status"], fuels_key.KeyringStore(FakeVault()))
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out), {"stored": False, "store": "Windows Credential Manager",
                                           "EIA_API_KEY_set": False, "refresh_reads": None,
                                           "next": "python -m second_order fuels key set"})
        code, out, err, _ = self.run_main(["fuels", "key", "status"], fuels_key.KeyringStore(FakeVault(FAKE_KEY)),
                                          environ={"EIA_API_KEY": FAKE_KEY})
        self.assertEqual(code, 0, err)
        self.assertEqual((json.loads(out)["stored"], json.loads(out)["refresh_reads"]), (True, "EIA_API_KEY"))
        self.assertNotIn(FAKE_KEY, out + err)

    def test_key_commands_refuse_another_store(self):
        """Through real processes: keyring's null backend is not Windows Credential Manager's, so each refuses."""
        for action in ("status", "delete"):
            with self.subTest(action):
                done = command("fuels", "key", action)
                self.assertEqual(done.returncode, 1, done.stderr)
                self.assertTrue(done.stderr.startswith(
                    "Failed: keyring is not using Windows Credential Manager here (Keyring)"), done.stderr)
                self.assertEqual(done.stdout, "")

    def test_key_set_without_a_terminal_refuses_at_once(self):
        done = command("fuels", "key", "set")
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertTrue(done.stderr.startswith("Failed: "), done.stderr)
        self.assertIn("terminal", done.stderr)
        self.assertEqual(done.stdout, "")

    def test_status_command_prints_json(self):
        done = command("fuels", "status", "--snapshots", str(self.snapshots))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout)["snapshots"], 0)

    def test_the_commands_are_listed(self):
        done = command("fuels", "--help")
        self.assertEqual(done.returncode, 0)
        self.assertIn("refresh", done.stdout)
        self.assertIn("status", done.stdout)
        self.assertIn("key", done.stdout)
        key = command("fuels", "key", "--help")
        self.assertEqual(key.returncode, 0, key.stderr)
        for action in ("set", "replace", "delete", "status"):
            self.assertIn(action, key.stdout)
        refresh = command("fuels", "refresh", "--help")
        self.assertEqual(refresh.returncode, 0, refresh.stderr)
        self.assertIn("--weekly-only", refresh.stdout)
        self.assertIn("--series", refresh.stdout)

    def test_series_is_refused_by_the_parser_before_any_key_or_request(self):
        """--series needs --weekly-only and takes one id of the weekly record; anything else is refused by the argument
        parser, exit 2, before a key is read (without one the command would exit 1) or a request sent."""
        env = {k: v for k, v in os.environ.items() if k != "EIA_API_KEY"}
        cases = {"without --weekly-only": (["--series", "WDISTUS1"], "argument --series: needs --weekly-only"),
                 "an id the record does not list": (["--weekly-only", "--series", "WXXXXX"], "invalid choice"),
                 "with --start": (["--series", "WDISTUS1", "--start", "2026-01-01"], "needs --weekly-only")}
        for name, (extra, said) in cases.items():
            with self.subTest(name):
                done = command("fuels", "refresh", *extra, "--snapshots", str(self.snapshots), env=env)
                self.assertEqual(done.returncode, 2, done.stderr)
                self.assertIn(said, done.stderr)
                self.assertEqual(done.stdout, "")
                self.assertFalse(self.snapshots.exists())
                self.assertFalse(self.snapshots.parent.joinpath("weekly").exists())

    def test_a_refused_read_prints_failed_not_a_traceback(self):
        content = Path(self._tmp.name) / "content"
        (content / "notes").mkdir(parents=True)
        shutil.copyfile(CONTENT / fuels_sources.SOURCES_FILE, content / fuels_sources.SOURCES_FILE)
        (content / "notes" / "situation-0001.json").write_text("{}", encoding="utf-8")
        done = command("fuels", "status", "--content", str(content), "--snapshots", str(self.snapshots))
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertTrue(done.stderr.startswith("Failed: notes/situation-0001.json"), done.stderr)
        self.assertNotIn("Traceback", done.stderr)
        self.assertEqual(done.stdout, "")


class Both:
    """One MockTransport handler for both halves: daily requests go to the price fake, weekly ones to the weekly fake."""

    def __init__(self, price: FakeEia, weekly: FakeEia):
        self.price, self.weekly = price, weekly

    def __call__(self, request):
        fake = self.weekly if request.url.params["frequency"] == "weekly" else self.price
        return fake(request)

    def client(self):
        import httpx
        return httpx.Client(transport=httpx.MockTransport(self))


WEEKLY_IDS = set(weekly_fakes.SERIES.values())


class TwoHalves(unittest.TestCase):
    """One `fuels refresh` runs the price half, then the weekly half; each writes its own file (all SYNTHETIC)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.snapshots, self.weekly = self.root / "snapshots", self.root / "weekly"

    def fakes(self, price_options=None, weekly_data=None, **weekly_options):
        price = FakeEia(datasets(), **(price_options or {}))
        weekly = weekly_fakes.fake_eia(weekly_data or weekly_fakes.weekly_datasets(), **weekly_options)
        return price, weekly

    def run_main(self, price, weekly, *extra):
        import httpx
        real_client = httpx.Client
        both = Both(price, weekly)
        argv = ["second_order", "fuels", "refresh", "--snapshots", str(self.snapshots), *extra]
        with (mock.patch.object(sys, "argv", argv), mock.patch.dict(os.environ, {"EIA_API_KEY": FAKE_KEY}),
              mock.patch("httpx.Client", lambda **_: real_client(transport=httpx.MockTransport(both))),
              mock.patch("sys.stdout", new_callable=io.StringIO) as out,
              mock.patch("sys.stderr", new_callable=io.StringIO) as err):
            code = main()
        return code, out.getvalue(), err.getvalue()

    def files(self, folder):
        return sorted(folder.iterdir()) if folder.is_dir() else []

    def assert_key_nowhere(self, out, err):
        written = b"".join(path.read_bytes() for folder in (self.snapshots, self.weekly) for path in self.files(folder))
        self.assertNotIn(FAKE_KEY, out + err)
        self.assertNotIn(FAKE_KEY.encode(), written)

    def test_a_full_run_writes_both_files_and_is_complete(self):
        price, weekly = self.fakes()
        code, out, err = self.run_main(price, weekly)
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertIs(report["complete"], True)
        self.assertEqual(report["weekly"]["state"], "written")
        self.assertEqual(len(self.files(self.snapshots)), 1)
        self.assertEqual(len(self.files(self.weekly)), 1)
        self.assertEqual(self.files(self.weekly)[0].stem, report["weekly"]["snapshot_id"])
        self.assertEqual(self.files(self.snapshots)[0].stem, report["snapshot_id"])
        self.assertEqual({s["state"] for s in report["weekly"]["series"].values()}, {"stored"})
        self.assert_key_nowhere(out, err)

    def test_a_price_abort_sends_no_weekly_request_and_writes_nothing(self):
        price, weekly = self.fakes({"status": {"RBRTE": (403, {"error": {"code": "API_KEY_INVALID", "message": "{KEY}"}})}})
        code, out, err = self.run_main(price, weekly)
        self.assertEqual(code, 1)
        self.assertEqual(weekly.calls, [])
        self.assertFalse({series for _, series, _ in price.calls} & WEEKLY_IDS)
        self.assertEqual(self.files(self.snapshots) + self.files(self.weekly), [])
        self.assertIn("Failed: EIA request for RBRTE returned HTTP 403", err)
        self.assertIn("nothing was written and the weekly figures were not requested", err)
        self.assert_key_nowhere(out, err)

    def test_a_weekly_abort_keeps_the_price_file_and_exits_one(self):
        price, weekly = self.fakes(status={weekly_fakes.SERIES["utilization"]: (429, {"error": "{KEY}"})})
        code, out, err = self.run_main(price, weekly)
        self.assertEqual(code, 1)
        report = json.loads(out)
        self.assertIs(report["complete"], False)
        self.assertEqual(len(self.files(self.snapshots)), 1)
        self.assertEqual(report["snapshot_id"], self.files(self.snapshots)[0].stem)
        self.assertEqual(self.files(self.weekly), [])
        self.assertEqual(report["weekly"]["state"], "aborted")
        self.assertIn("HTTP 429", report["weekly"]["problem"])
        self.assert_key_nowhere(out, err)

    def weekly_half_raises(self, error):
        price, weekly = self.fakes()
        with mock.patch("second_order.fuels_weekly_eia.refresh_weekly", side_effect=error):
            code, out, err = self.run_main(price, weekly)
        self.assertEqual(code, 1)
        self.assertNotIn("Failed:", err)
        report = json.loads(out)
        self.assertIs(report["complete"], False)
        self.assertEqual(report["snapshot_id"], self.files(self.snapshots)[0].stem)
        self.assertEqual(report["weekly"]["state"], "aborted")
        self.assertEqual(self.files(self.weekly), [])
        self.assert_key_nowhere(out, err)
        return report

    def test_a_bad_weekly_record_is_reported_beside_the_kept_price_file(self):
        report = self.weekly_half_raises(fuels_sources.FuelsRefused(500, "weekly-sources.json is not valid"))
        self.assertIn("weekly-sources.json is not valid", report["weekly"]["problem"])

    def test_a_weekly_write_error_is_reported_beside_the_kept_price_file(self):
        report = self.weekly_half_raises(OSError("disk full"))
        self.assertIn("disk full", report["weekly"]["problem"])

    def test_a_wrong_weekly_route_refuses_every_series_and_is_still_complete(self):
        """Review focus 1: EIA answers 404 for each weekly series while prices succeed."""
        status = {series: (404, {"error": "not found"}) for series in WEEKLY_IDS}
        price, weekly = self.fakes(status=status)
        code, out, err = self.run_main(price, weekly)
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertIs(report["complete"], True)
        series = report["weekly"]["series"]
        self.assertEqual(len(series), 15)
        for entry in series.values():
            self.assertEqual(entry["state"], "refused")
            self.assertIn("HTTP 404", entry["problem"])
        self.assertEqual(len(self.files(self.snapshots)), 1)
        weekly_file = json.loads(self.files(self.weekly)[0].read_text(encoding="utf-8"))
        self.assertEqual({e["state"] for e in weekly_file["series"].values()}, {"refused"})
        self.assertEqual(len(weekly_file["series"]), 15)
        self.assert_key_nowhere(out, err)

    def test_status_reports_weekly_states_and_weeks_and_no_value(self):
        price, weekly = self.fakes()
        self.run_main(price, weekly)
        status = status_report(CONTENT, self.snapshots, self.weekly)
        section = status["weekly"]
        self.assertEqual((section["snapshots"], section["state"], section["problem"]), (1, "verified", None))
        latest = section["latest"]
        self.assertEqual(len(latest["series"]), 15)
        self.assertEqual({e["state"] for e in latest["series"].values()}, {"stored"})
        self.assertEqual({e["last_week"] for e in latest["series"].values()}, {"2026-11-06"})
        self.assertTrue(all(e["rows"] > 100 for e in latest["series"].values()))
        self.assertEqual(set(latest), {"snapshot_id", "retrieved_at", "series"})
        for entry in latest["series"].values():  # structural: a series entry carries no figure, only its state and weeks
            self.assertEqual(set(entry),
                             {"state", "last_week", "rows", "snapshot_id", "retrieved_at", "source", "copy"})
            self.assertEqual((entry["source"], entry["copy"]), ("api", None))
            self.assertEqual(entry["snapshot_id"], latest["snapshot_id"])
            self.assertIsInstance(entry["rows"], int)
            self.assertTrue(entry["last_week"] is None or re.fullmatch(r"\d{4}-\d{2}-\d{2}", entry["last_week"]))
        self.assertEqual(keys_in(status) & {"value", "shown", "change", "observations"}, set())

    def test_legacy_full_files_are_not_receipts_for_new_flows(self):
        frozen = ROOT / "tests" / "fixtures" / "release-note-0.1-0ab4a1af" / "weekly"
        latest = fuels_cli.weekly_status(frozen)["latest"]
        self.assertEqual(latest["series"]["WDISTUS1"]["snapshot_id"], latest["snapshot_id"])
        for flow in ("WDIRPUS2", "WDIIMUS2", "WDIEXUS2", "WDIUPUS2"):
            with self.subTest(flow=flow):
                row = latest["series"][flow]
                self.assertEqual((row["state"], row["snapshot_id"], row["retrieved_at"], row["source"]),
                                 ("missing", None, None, None))

    def test_status_defaults_the_weekly_folder_beside_the_snapshots(self):
        price, weekly = self.fakes()
        self.run_main(price, weekly)
        done = command("fuels", "status", "--snapshots", str(self.snapshots))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout)["weekly"]["state"], "verified")
        elsewhere = command("fuels", "status", "--snapshots", str(self.snapshots),
                            "--weekly-snapshots", str(self.root / "nowhere"))
        self.assertEqual(json.loads(elsewhere.stdout)["weekly"]["state"], "missing")
        self.assertIsNone(json.loads(elsewhere.stdout)["weekly"]["latest"])

    def test_refresh_writes_to_the_named_weekly_folder(self):
        price, weekly = self.fakes()
        other = self.root / "elsewhere"
        code, out, err = self.run_main(price, weekly, "--weekly-snapshots", str(other))
        self.assertEqual(code, 0, err)
        self.assertEqual(len(self.files(other)), 1)
        self.assertEqual(self.files(self.weekly), [])

    # --weekly-only: the weekly half alone, for a run whose price half keeps failing. RBRTE timing out is the owner's
    # case of 2026-12-02 ("EIA request for RBRTE failed (ReadTimeout)").
    PRICE_TIMES_OUT = {"raise_for": "RBRTE", "raise_as": httpx.ReadTimeout}

    def test_the_default_still_stops_at_a_price_timeout(self):
        price, weekly = self.fakes(self.PRICE_TIMES_OUT)
        code, out, err = self.run_main(price, weekly)
        self.assertEqual(code, 1)
        self.assertIn("Failed: EIA request for RBRTE failed (ReadTimeout); nothing was written and the weekly figures "
                      "were not requested", err)
        self.assertEqual(weekly.calls, [])
        self.assertEqual(self.files(self.snapshots) + self.files(self.weekly), [])
        self.assert_key_nowhere(out, err)

    def test_weekly_only_requests_no_price_and_writes_only_the_weekly_file(self):
        price, weekly = self.fakes(self.PRICE_TIMES_OUT)
        code, out, err = self.run_main(price, weekly, "--weekly-only")
        self.assertEqual(code, 0, err)
        self.assertNotIn("Failed:", err)
        report = json.loads(out)
        self.assertEqual(price.calls, [])
        self.assertEqual(len(weekly.calls), 15)
        self.assertEqual(report["prices"], {"state": "not_requested"})
        self.assertEqual(report["weekly"]["state"], "written")
        self.assertIs(report["complete"], True)
        self.assertEqual(report["next"], "python -m second_order fuels status")
        self.assertEqual([path.stem for path in self.files(self.weekly)], [report["weekly"]["snapshot_id"]])
        self.assertEqual(self.files(self.snapshots), [])
        self.assertEqual({s["state"] for s in report["weekly"]["series"].values()}, {"stored"})
        self.assertEqual(keys_in(report) & {"value", "observations", "shown", "change"}, set())
        self.assert_key_nowhere(out, err)

    def test_weekly_only_writes_the_same_file_as_a_full_run(self):
        """One weekly half: with one clock and the same replies, the flag writes the very file a full run writes."""
        clock = lambda: weekly_fakes.RETRIEVED
        full = refresh_report(self.snapshots, CONTENT, FAKE_KEY, None, Both(*self.fakes()).client(), clock,
                              weekly=self.weekly)
        alone_prices, alone_weekly = self.root / "alone" / "snapshots", self.root / "alone" / "weekly"
        alone = fuels_cli.weekly_report(alone_prices, CONTENT, FAKE_KEY, Both(*self.fakes()).client(), clock,
                                        weekly=alone_weekly)
        self.assertEqual(full["weekly"]["state"], "written")
        self.assertEqual(alone["weekly"]["snapshot_id"], full["weekly"]["snapshot_id"])
        self.assertEqual(self.files(alone_weekly)[0].read_bytes(), self.files(self.weekly)[0].read_bytes())
        self.assertFalse(alone_prices.exists())
        stored = json.loads(self.files(self.weekly)[0].read_text(encoding="utf-8"))
        self.assertEqual(stored["snapshot_version"], "fuels-weekly-snapshot-0.1")  # a full weekly file stays 0.1
        self.assertNotIn("series_requested", stored)
        self.assertNotIn("series_requested", full["weekly"])

    def test_a_weekly_only_abort_writes_nothing_and_exits_one(self):
        utilization = weekly_fakes.SERIES["utilization"]
        cases = {
            "read timeout": ({"raise_for": "WDISTUS1", "raise_as": httpx.ReadTimeout}, None,
                             "EIA request for WDISTUS1 failed (ReadTimeout)"),
            "rate limit": ({"status": {utilization: (429, {"error": "{KEY}"})}}, None, "HTTP 429"),
            "write error": ({}, OSError("disk full"), "disk full"),
            "bad record": ({}, fuels_sources.FuelsRefused(500, "weekly-sources.json is not valid"),
                           "weekly-sources.json is not valid"),
        }
        for name, (weekly_options, raised, reason) in cases.items():
            with self.subTest(name):
                self.snapshots, self.weekly = self.root / name / "snapshots", self.root / name / "weekly"
                price, weekly = self.fakes(self.PRICE_TIMES_OUT, **weekly_options)
                patched = (mock.patch("second_order.fuels_weekly_eia.refresh_weekly", side_effect=raised) if raised
                           else contextlib.nullcontext())
                with patched:
                    code, out, err = self.run_main(price, weekly, "--weekly-only")
                self.assertEqual(code, 1)
                self.assertNotIn("Failed:", err)
                report = json.loads(out)
                self.assertEqual(report["prices"], {"state": "not_requested"})
                self.assertIs(report["complete"], False)
                self.assertEqual(report["weekly"]["state"], "aborted")
                self.assertIn(reason, report["weekly"]["problem"])
                self.assertIn("nothing was written for the weekly half", report["weekly"]["problem"])
                self.assertEqual(self.files(self.snapshots) + self.files(self.weekly), [])
                self.assertEqual(price.calls, [])
                self.assert_key_nowhere(out, err)

    def test_weekly_only_leaves_the_price_file_as_it_is(self):
        code, out, err = self.run_main(*self.fakes())
        self.assertEqual(code, 0, err)
        [price_file] = self.files(self.snapshots)
        before = price_file.read_bytes()
        code, out, err = self.run_main(*self.fakes(), "--weekly-only")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.files(self.snapshots), [price_file])
        self.assertEqual(price_file.read_bytes(), before)
        self.assertEqual(len(self.files(self.weekly)), 2)

    def test_weekly_only_writes_to_the_named_weekly_folder(self):
        other = self.root / "elsewhere"
        code, out, err = self.run_main(*self.fakes(), "--weekly-only", "--weekly-snapshots", str(other))
        self.assertEqual(code, 0, err)
        self.assertEqual(len(self.files(other)), 1)
        self.assertEqual(self.files(self.weekly) + self.files(self.snapshots), [])

    # --series: one weekly series by hand. WPULEUS3 answering HTTP 503 before WDISTUS1 was requested is the owner's case
    # of 2026-12-03 (two --weekly-only runs).
    UTILIZATION_503 = {"status": {weekly_fakes.SERIES["utilization"]: (503, {"error": "{KEY}"})}}

    def weekly_file(self) -> dict:
        [path] = self.files(self.weekly)
        return json.loads(path.read_text(encoding="utf-8"))

    def run_series(self, price, weekly, series="WDISTUS1"):
        return self.run_main(price, weekly, "--weekly-only", "--series", series)

    def test_series_requests_only_that_series_past_a_503_on_utilization(self):
        price, weekly = self.fakes(self.PRICE_TIMES_OUT, **self.UTILIZATION_503)
        code, out, err = self.run_series(price, weekly)
        self.assertEqual(code, 0, err)
        self.assertNotIn("Failed:", err)
        report = json.loads(out)
        self.assertEqual(price.calls, [])
        self.assertEqual([series for _, series, _ in weekly.calls], ["WDISTUS1"])
        self.assertEqual(report["prices"], {"state": "not_requested"})
        half = report["weekly"]
        self.assertEqual((half["state"], half["series_requested"], set(half["series"])),
                         ("written", ["WDISTUS1"], {"WDISTUS1"}))
        self.assertEqual(half["series"]["WDISTUS1"]["state"], "stored")
        self.assertIs(report["complete"], True)
        self.assertEqual(report["next"], "python -m second_order fuels status")
        stored = self.weekly_file()
        self.assertEqual(stored["snapshot_version"], "fuels-weekly-snapshot-0.2")
        self.assertEqual(stored["series_requested"], ["WDISTUS1"])
        self.assertEqual(set(stored["series"]), {"WDISTUS1"})
        self.assertEqual(date.fromisoformat(stored["observation_start"]),
                         date.fromisoformat(stored["retrieved_on"]) - timedelta(days=2192))
        self.assertEqual(stored["retrieved_at"], half["retrieved_at"])
        self.assertEqual(self.files(self.snapshots), [])
        self.assertEqual(keys_in(report) & {"value", "observations", "shown", "change"}, set())
        self.assert_key_nowhere(out, err)

    def test_series_refused_by_the_checks_is_written_and_exits_one(self):
        data = weekly_fakes.weekly_datasets()
        rows = data["WDISTUS1"]
        thursday = {**data, "WDISTUS1": rows[:-1] + [(rows[-1][0] - timedelta(days=1), rows[-1][1])]}
        cases = {"units": (None, {"rows": {"WDISTUS1": {"units": "SYNTHETIC-DIFFERENT"}}}, "units"),
                 "description": (None, {"rows": {"WDISTUS1": {"series-description": "SYNTHETIC other"}}}, "describes"),
                 "a Thursday": (thursday, {}, "Friday")}
        for name, (bent, options, word) in cases.items():
            with self.subTest(name):
                self.snapshots, self.weekly = self.root / name / "snapshots", self.root / name / "weekly"
                price, weekly = self.fakes(None, bent, **options)
                code, out, err = self.run_series(price, weekly)
                self.assertEqual(code, 1, err)
                self.assertNotIn("Failed:", err)
                report = json.loads(out)
                self.assertIs(report["complete"], False)
                self.assertEqual(report["weekly"]["state"], "written")
                self.assertEqual(report["weekly"]["series"]["WDISTUS1"]["state"], "refused")
                self.assertIn(word, report["weekly"]["series"]["WDISTUS1"]["problem"])
                stored = self.weekly_file()
                self.assertEqual((stored["snapshot_version"], stored["series"]["WDISTUS1"]["state"]),
                                 ("fuels-weekly-snapshot-0.2", "refused"))
                self.assert_key_nowhere(out, err)

    def test_series_abort_writes_nothing_and_exits_one(self):
        cases = {"server error": ({"status": {"WDISTUS1": (503, {"error": "{KEY}"})}}, "HTTP 503"),
                 "read timeout": ({"raise_for": "WDISTUS1", "raise_as": httpx.ReadTimeout}, "(ReadTimeout)")}
        for name, (options, reason) in cases.items():
            with self.subTest(name):
                self.snapshots, self.weekly = self.root / name / "snapshots", self.root / name / "weekly"
                price, weekly = self.fakes(None, None, **options)
                code, out, err = self.run_series(price, weekly)
                self.assertEqual(code, 1)
                self.assertNotIn("Failed:", err)
                report = json.loads(out)
                self.assertIs(report["complete"], False)
                self.assertEqual(report["weekly"]["state"], "aborted")
                self.assertIn(reason, report["weekly"]["problem"])
                self.assertIn("nothing was written for the weekly half", report["weekly"]["problem"])
                self.assertEqual(self.files(self.snapshots) + self.files(self.weekly), [])
                self.assert_key_nowhere(out, err)

    def test_status_names_each_series_own_file(self):
        code, out, err = self.run_main(*self.fakes())
        self.assertEqual(code, 0, err)
        full = json.loads(out)["weekly"]
        code, out, err = self.run_series(*self.fakes())
        self.assertEqual(code, 0, err)
        one = json.loads(out)["weekly"]
        latest = status_report(CONTENT, self.snapshots, self.weekly)["weekly"]["latest"]
        self.assertEqual((latest["snapshot_id"], latest["retrieved_at"]), (one["snapshot_id"], one["retrieved_at"]))
        self.assertEqual(list(latest["series"]), list(weekly_fakes.SERIES.values()))
        for series_id, entry in latest["series"].items():
            own = one if series_id == "WDISTUS1" else full
            self.assertEqual((entry["snapshot_id"], entry["retrieved_at"]), (own["snapshot_id"], own["retrieved_at"]),
                             series_id)
            self.assertEqual((entry["state"], entry["last_week"], entry["rows"]),
                             (own["series"][series_id]["state"], own["series"][series_id]["last_week"],
                              own["series"][series_id]["rows"]), series_id)

    def test_status_of_a_store_with_only_a_one_series_file(self):
        code, out, err = self.run_series(*self.fakes())
        self.assertEqual(code, 0, err)
        one = json.loads(out)["weekly"]
        latest = status_report(CONTENT, self.snapshots, self.weekly)["weekly"]["latest"]
        missing = {"state": "missing", "last_week": None, "rows": 0, "snapshot_id": None, "retrieved_at": None,
                   "source": None, "copy": None}
        for series_id, entry in latest["series"].items():
            if series_id == "WDISTUS1":
                self.assertEqual((entry["state"], entry["snapshot_id"], entry["source"], entry["copy"]),
                                 ("stored", one["snapshot_id"], "api", None))
            else:
                self.assertEqual(entry, missing, series_id)


HISTORY_FIXTURE = ROOT / "tests" / "fixtures" / "fuels-history" / "WDISTUS1w-synthetic.xls"


class HistoryFileCommand(unittest.TestCase):
    """`fuels refresh --weekly-only --series ID --history-file`: EIA's history file, never the key (all SYNTHETIC)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.snapshots, self.weekly = self.root / "snapshots", self.root / "weekly"
        self.requests = []

    def handler(self, status=200):
        def answer(request):
            self.requests.append(request)
            return httpx.Response(status, content=HISTORY_FIXTURE.read_bytes(),
                                  headers={"Content-Type": "application/vnd.ms-excel",
                                           "Last-Modified": "Wed, 02 Dec 2026 15:39:05 GMT"})
        return answer

    def run_main(self, *extra, status=200):
        """main() in process: no EIA_API_KEY, keyring failing on any use (setUpModule), fuels_key.refresh_key failing
        the test if called, and httpx answering from the SYNTHETIC workbook."""
        real_client = httpx.Client
        argv = ["second_order", "fuels", "refresh", "--weekly-only", "--series", "WDISTUS1", "--history-file",
                "--snapshots", str(self.snapshots), *extra]
        with (mock.patch.object(sys, "argv", argv), mock.patch.dict(os.environ, {}, clear=True),
              mock.patch.object(fuels_key, "refresh_key", side_effect=AssertionError("the key was read")),
              mock.patch("httpx.Client", lambda **_: real_client(transport=httpx.MockTransport(self.handler(status)))),
              mock.patch("sys.stdout", new_callable=io.StringIO) as out,
              mock.patch("sys.stderr", new_callable=io.StringIO) as err):
            code = main()
        return code, out.getvalue(), err.getvalue()

    def test_the_history_file_branch_reads_no_key_and_completes(self):
        code, out, err = self.run_main()
        self.assertEqual(code, 0, err)
        report = json.loads(out)
        self.assertEqual((report["complete"], report["prices"], report["weekly"]["state"]),
                         (True, {"state": "not_requested"}, "written"))
        self.assertNotIn("key_from", report)
        self.assertEqual(report["weekly"]["series_requested"], ["WDISTUS1"])
        self.assertEqual(report["weekly"]["source_file"]["url"], "https://www.eia.gov/dnav/pet/hist_xls/WDISTUS1w.xls")
        self.assertEqual([str(request.url) for request in self.requests],
                         ["https://www.eia.gov/dnav/pet/hist_xls/WDISTUS1w.xls"])
        self.assertEqual(len(list(self.weekly.iterdir())), 1)
        self.assertEqual(len(list((self.root / "weekly-files").iterdir())), 1)
        self.assertFalse(self.snapshots.exists())

    def test_a_refusal_exits_1_with_nothing_written(self):
        code, out, err = self.run_main(status=503)
        self.assertEqual(code, 1, err)
        report = json.loads(out)
        self.assertEqual((report["complete"], report["weekly"]["state"]), (False, "aborted"))
        self.assertEqual(report["weekly"]["problem"], "EIA's history file for WDISTUS1 answered HTTP 503; nothing was "
                                                      "written for the weekly half")
        self.assertFalse(self.weekly.exists() or (self.root / "weekly-files").exists())

    def test_expect_passes_on_to_the_import(self):
        code, out, err = self.run_main("--expect", "2026-11-27=1")
        self.assertEqual(code, 1, err)
        self.assertEqual(json.loads(out)["weekly"]["problem"],
                         "the history file does not hold the expected value for WDISTUS1 in the week ending "
                         "2026-11-27; nothing was written for the weekly half")
        self.assertFalse(self.weekly.exists())

    def test_the_flags_are_refused_by_the_parser_before_any_key_or_request(self):
        env = {k: v for k, v in os.environ.items() if k != "EIA_API_KEY"}
        weekly = ["--weekly-only", "--series", "WDISTUS1"]
        cases = {"--history-file without --series": (["--weekly-only", "--history-file"],
                                                     "argument --history-file: needs --series"),
                 "--expect without --history-file": ([*weekly, "--expect", "2026-11-27=106809"],
                                                     "argument --expect: needs --history-file"),
                 "a value with a comma": ([*weekly, "--history-file", "--expect", "2026-11-27=106,809"],
                                          "expected WEEK=VALUE, e.g. 2026-11-27=106809"),
                 "a value alone": ([*weekly, "--history-file", "--expect", "106809"],
                                   "expected WEEK=VALUE, e.g. 2026-11-27=106809"),
                 "a day that is not a date": ([*weekly, "--history-file", "--expect", "2026-11-31=106809"],
                                              "expected WEEK=VALUE, e.g. 2026-11-27=106809")}
        for name, (extra, said) in cases.items():
            with self.subTest(name):
                done = command("fuels", "refresh", *extra, "--snapshots", str(self.snapshots), env=env)
                self.assertEqual(done.returncode, 2, done.stderr)
                self.assertIn(said, done.stderr)
                self.assertEqual(done.stdout, "")
                self.assertFalse(self.weekly.exists())

    def test_expect_parses_a_week_and_a_plain_decimal(self):
        self.assertEqual(fuels_cli._expected("2026-11-27=106809"), (date(2026, 11, 27), "106809"))
        self.assertEqual(fuels_cli._expected("2026-11-27=93.4"), (date(2026, 11, 27), "93.4"))

    def test_status_names_each_series_source_and_copy(self):
        self.assertEqual(self.run_main()[0], 0)
        weekly_fakes.write_weekly_snapshot(self.weekly)  # an API file of every series, retrieved earlier (16 Nov)
        def series():
            return status_report(CONTENT, self.snapshots, self.weekly)["weekly"]["latest"]["series"]
        listed = series()
        self.assertEqual((listed["WDISTUS1"]["source"], listed["WDISTUS1"]["copy"]), ("history_file", "matches"))
        for series_id, entry in listed.items():
            if series_id != "WDISTUS1":
                self.assertEqual((entry["source"], entry["copy"]), ("api", None), series_id)
        copy_path = next((self.root / "weekly-files").iterdir())
        copy_path.write_bytes(copy_path.read_bytes() + b"SYNTHETIC edit")
        self.assertEqual(series()["WDISTUS1"]["copy"], "changed")
        copy_path.unlink()
        self.assertEqual(series()["WDISTUS1"]["copy"], "missing")

    def test_status_checks_every_history_file_copy_after_a_later_api_file(self):
        """The kept copy of a history file stays checked once a later API file is the series' newest (round 1's
        evidence after round 2's refresh)."""
        self.assertEqual(self.run_main()[0], 0)
        history_id = next(self.weekly.iterdir()).name[:-len(".json")]
        later = datetime.now(timezone.utc) + timedelta(days=1)
        weekly_fakes.write_weekly_snapshot(self.weekly, retrieved=later)  # every series, from the API, newer
        def weekly():
            return status_report(CONTENT, self.snapshots, self.weekly)["weekly"]
        found = weekly()
        self.assertEqual(found["latest"]["series"]["WDISTUS1"]["source"], "api")
        (history,) = found["history_files"]
        sha = history["sha256"]
        self.assertEqual(history, {"snapshot_id": history_id, "series": "WDISTUS1",
                                   "retrieved_at": history["retrieved_at"], "sha256": sha, "copy": "matches"})
        (self.root / "weekly-files" / f"{sha}.xls").unlink()
        self.assertEqual(weekly()["history_files"][0]["copy"], "missing")

    def test_status_lists_no_history_file_without_one(self):
        weekly_fakes.write_weekly_snapshot(self.weekly)
        self.assertEqual(status_report(CONTENT, self.snapshots, self.weekly)["weekly"]["history_files"], [])
        empty = self.root / "none"
        self.assertEqual(status_report(CONTENT, self.snapshots, empty)["weekly"]["history_files"], [])


class ServeFuelsSnapshotsTests(unittest.TestCase):
    """`serve --fuels-snapshots PATH` lets a worktree's server read another checkout's snapshots. No server starts:
    uvicorn.run and create_app are replaced, and only the arguments create_app receives are read."""

    def test_serve_lists_the_option(self):
        done = command("serve", "--help")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("--fuels-snapshots", done.stdout)

    def serve_with(self, *extra) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            accounts = Path(tmp) / "accounts.db"
            accounts.write_bytes(b"")  # serve requires the file to exist; create_app is replaced, so it is never read
            argv = ["second_order", "serve", "--accounts", str(accounts), *extra]
            with (mock.patch.object(sys, "argv", argv), mock.patch("uvicorn.run") as run,
                  mock.patch("second_order.api.create_app", return_value="app") as create):
                self.assertEqual(main(), 0)
            run.assert_called_once()
            self.assertEqual(run.call_args.args, ("app",))
            return create.call_args.kwargs

    def test_serve_reads_its_own_checkout_by_default(self):
        self.assertEqual(self.serve_with()["fuels_snapshots"], fuels_snapshots.SNAPSHOTS_DIR)

    def test_serve_reads_the_named_folder(self):
        folder = Path(tempfile.gettempdir()) / "second-order-v2" / "data" / "fuels" / "snapshots"
        self.assertEqual(self.serve_with("--fuels-snapshots", str(folder))["fuels_snapshots"], folder)


if __name__ == "__main__":
    unittest.main()
