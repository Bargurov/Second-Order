"""The `boi` commands (boi_cli) on SYNTHETIC answers only: no request leaves the machine (the fetch is injected or
`real_fetch` is patched) and no test runs a command on the default folder data/boi/fx (its parse is only read).

The entry-point test uses main(). The others build a parser or call boi_cli.run. Covers a refresh that requires --series; `all` requesting
RER_USD_ILS then RER_EUR_ILS into their own folders, where a refusal or a failure of one never stops the other;
--last from 1 to 750; two processes on one folder (one request, the second refused); a refresh without a fetch using
`real_fetch`; and a status that reads only and carries the scope and the permission.
"""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from boi_fakes import Network, answer, clock, rate  # noqa: E402
from second_order import attempt_locks, boi_cli, boi_fx  # noqa: E402
from second_order.__main__ import main
from second_order.cbs_cpi import Answer  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
HELPER = ROOT / "tests" / "boi_two_processes.py"
USD, EUR = "RER_USD_ILS", "RER_EUR_ILS"
OCT30 = ("2026-10-30T14:00:05+00:00", "2026-10-30T14:00:07+00:00")
NOV02 = ("2026-11-02T14:00:05+00:00", "2026-11-02T14:00:07+00:00")
BUSY = "A Bank of Israel refresh is already running on this folder. Nothing was requested."
NEXT = "python -m second_order boi status"
FRIDAY = {USD: "3.9150", EUR: "4.4410"}  # SYNTHETIC rates of Friday 30 October 2026, one per series
STATUS_KEYS = {"state", "problem", "last_attempt", "last_success", "days", "scope", "permission"}


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser()
    boi_cli.add_commands(top.add_subparsers(dest="command", required=True))
    return top


def snapshot(folder: Path) -> dict:
    return {str(path.relative_to(folder)): path.read_bytes() for path in sorted(folder.rglob("*")) if path.is_file()}


def files(base: Path) -> list[str]:
    return sorted(path.relative_to(base).as_posix() for path in base.rglob("*") if path.is_file())


def friday(*series: str, usd: str = FRIDAY[USD]) -> list[bytes]:
    """Each series' answer for Friday 30 October 2026 (SYNTHETIC), under its own code."""
    values = {**FRIDAY, USD: usd}
    return [answer(rate("2026-10-30", values[code], code)) for code in series]


class TwoProcesses(unittest.TestCase):
    def test_two_processes_on_one_folder_request_once(self):
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        with tempfile.TemporaryDirectory() as tmp:
            root, log, go = Path(tmp) / "fx", Path(tmp) / "log.txt", Path(tmp) / "go"
            command = [sys.executable, str(HELPER), str(root), str(log), str(go)]
            first = subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     text=True)
            try:
                deadline = time.monotonic() + 20
                while time.monotonic() < deadline and not (log.exists() and len(log.read_text().splitlines()) == 1):
                    self.assertIsNone(first.poll(), "A ended before it requested")
                    time.sleep(0.05)
                self.assertEqual(log.read_text().splitlines(), [boi_fx.request_url(USD, 30)])
                second = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=20)
                self.assertEqual(second.returncode, 1)
                self.assertIn(BUSY, second.stderr)
                self.assertEqual(len(log.read_text().splitlines()), 1)
                go.write_bytes(b"")
                out, err = first.communicate(timeout=20)
                self.assertEqual(first.returncode, 0, err)
                self.assertIn('"complete": true', out)
            finally:
                go.write_bytes(b"")
                if first.poll() is None:
                    first.kill()
                    first.communicate()
            self.assertEqual(len(list((root / USD / "retrievals").glob("*.json"))), 1)


class Commands(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "fx"

    def run_words(self, *words: str, **given) -> dict:
        return boi_cli.run(parser().parse_args(["boi", *words, "--folder", str(self.root)]), **given)

    def exits_two(self, words: list[str]) -> str:
        """The parser's error text for words it refuses with exit 2."""
        with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as stopped:
            parser().parse_args(words)
        self.assertEqual(stopped.exception.code, 2, words)
        return err.getvalue()

    def test_refresh_requires_series(self):
        self.assertIn("--series", self.exits_two(["boi", "refresh"]))
        for words in (["boi", "refresh", "--last", "5"], ["boi", "refresh", "--series", "RER_GBP_ILS"],
                      ["boi", "refresh", "--series", "usd"], ["boi", "status", "--series", "RER_GBP_ILS"]):
            with self.subTest(words):
                self.exits_two(words)
        refresh = parser().parse_args(["boi", "refresh", "--series", USD])
        self.assertEqual((refresh.boi_action, refresh.series, refresh.last, refresh.folder),
                         ("refresh", USD, 30, boi_fx.BOI_DIR))
        self.assertEqual(boi_fx.BOI_DIR, ROOT / "data" / "boi" / "fx")
        status = parser().parse_args(["boi", "status"])  # status only reads, so it defaults to both series
        self.assertEqual((status.boi_action, status.series, status.folder), ("status", "all", boi_fx.BOI_DIR))
        for choice in (USD, EUR, "all"):
            self.assertEqual(parser().parse_args(["boi", "refresh", "--series", choice]).series, choice)
            self.assertEqual(parser().parse_args(["boi", "status", "--series", choice]).series, choice)

    def test_series_all_requests_usd_then_eur(self):
        net = Network(*friday(USD, EUR))
        result = self.run_words("refresh", "--series", "all", "--last", "5", fetch=net, clock=clock(*OCT30 * 2))
        self.assertEqual(net.requests, [boi_fx.request_url(USD, 5), boi_fx.request_url(EUR, 5)])
        self.assertEqual(result, {"series": [
            {"series": series, "retrieval": 1, "outcome": "ok", "detail": None,
             "counts": {"new": 1, "unchanged": 0, "changed": 0}, "state": "ok", "complete": True}
            for series in (USD, EUR)], "complete": True, "next": NEXT})
        self.assertEqual(files(self.root), [
            "RER_EUR_ILS/locks/boi-refresh.lock", "RER_EUR_ILS/retrievals/000001.body",
            "RER_EUR_ILS/retrievals/000001.json", "RER_USD_ILS/locks/boi-refresh.lock",
            "RER_USD_ILS/retrievals/000001.body", "RER_USD_ILS/retrievals/000001.json"])
        for series in (USD, EUR):
            [observation] = boi_fx.view(boi_fx.series_folder(self.root, series))["observations"]
            self.assertEqual((observation["period"], observation["versions"][0]["value"],
                              observation["versions"][0]["request_url"]),
                             ("2026-10-30", FRIDAY[series], boi_fx.request_url(series, 5)), series)
        # One series: one request, and the result names its series.
        net = Network(*friday(EUR))
        one = self.run_words("refresh", "--series", EUR, fetch=net, clock=clock(*NOV02))
        self.assertEqual(net.requests, [boi_fx.request_url(EUR, 30)])
        self.assertEqual(one, {"series": EUR, "retrieval": 2, "outcome": "ok", "detail": None,
                               "counts": {"new": 0, "unchanged": 1, "changed": 0}, "state": "ok", "complete": True,
                               "next": NEXT})

    def test_one_series_refused_or_failing_does_not_stop_the_other(self):
        net = Network(*friday(EUR))
        with attempt_locks.hold(boi_fx.series_folder(self.root, USD) / "locks", "boi-refresh"):
            result = self.run_words("refresh", "--series", "all", fetch=net, clock=clock(*OCT30))
        self.assertEqual(net.requests, [boi_fx.request_url(EUR, 30)])
        self.assertEqual(result["series"][0], {"series": USD, "refused": "refresh_in_progress", "detail": BUSY,
                                               "complete": False})
        self.assertEqual((result["series"][1]["series"], result["series"][1]["complete"]), (EUR, True))
        self.assertIs(result["complete"], False)

        failing = Answer(500, "text/html", b"<html>SYNTHETIC</html>")
        result = self.run_words("refresh", "--series", "all", fetch=Network(failing, *friday(EUR)),
                                clock=clock(*NOV02 * 2))
        self.assertEqual([(item["series"], item["outcome"], item["detail"], item["state"], item["complete"])
                          for item in result["series"]],
                         [(USD, "failed", "HTTP 500 from the Bank of Israel.", "failed", False),
                          (EUR, "ok", None, "ok", True)])
        self.assertIs(result["complete"], False)

        with self.assertRaises(boi_fx.BoiRefused):  # one series named alone: its refusal is the command's
            with attempt_locks.hold(boi_fx.series_folder(self.root, EUR) / "locks", "boi-refresh"):
                self.run_words("refresh", "--series", EUR, fetch=Network(), clock=clock(*NOV02))

    def test_last_outside_one_to_750_exits_two(self):
        for value in ("0", "751", "-1", "x", "1.5", ""):
            with self.subTest(value):
                self.assertIn("a whole number from 1 to 750",
                              self.exits_two(["boi", "refresh", "--series", USD, "--last", value]))
        for value in (1, 750):
            self.assertEqual(parser().parse_args(["boi", "refresh", "--series", USD, "--last", str(value)]).last,
                             value)

    def test_main_exits_one_when_a_boi_retrieval_fails(self):
        argv = ["second_order", "boi", "refresh", "--folder", str(self.root), "--series", USD]
        with mock.patch.object(sys, "argv", argv), mock.patch.object(sys, "stdout", io.StringIO()) as output, \
                mock.patch.object(boi_fx, "real_fetch", return_value=Answer(503, "text/plain", b"unavailable")):
            code = main()
        self.assertEqual(code, 1)
        self.assertFalse(json.loads(output.getvalue())["complete"])

    def test_refresh_without_a_fetch_uses_the_real_fetch(self):
        calls = []

        def fake(url):
            calls.append(url)
            return Answer(200, "text/csv;charset=UTF-8", friday(USD)[0])

        with mock.patch.object(boi_fx, "real_fetch", fake):
            result = self.run_words("refresh", "--series", USD, clock=clock(*OCT30))
        self.assertEqual(calls, [boi_fx.request_url(USD, 30)])
        self.assertEqual((result["series"], result["complete"], result["next"]), (USD, True, NEXT))

    def test_status_reads_only_and_carries_the_scope(self):
        never = self.run_words("status")
        self.assertEqual([(item["series"], item["state"], item["days"]) for item in never["series"]],
                         [(USD, "never_refreshed", []), (EUR, "never_refreshed", [])])
        self.assertFalse(self.root.exists())
        self.run_words("refresh", "--series", "all", fetch=Network(*friday(USD, EUR)), clock=clock(*OCT30 * 2))
        self.run_words("refresh", "--series", "all", fetch=Network(*friday(USD, EUR, usd="3.9162")),
                       clock=clock(*NOV02 * 2))
        before = snapshot(self.root)
        every = self.run_words("status", "--series", "all")
        self.assertEqual(list(every), ["series"])
        self.assertEqual([(item["series"], set(item) - {"series"}, item["state"], item["scope"], item["permission"])
                          for item in every["series"]],
                         [(series, STATUS_KEYS, "ok", "personal_research_use", boi_fx.PERMISSION)
                          for series in (USD, EUR)])
        self.assertEqual(every["series"][0]["days"], [
            {"day": "2026-10-30", "value": "3.9162", "version": 2, "versions": 2, "latest": "held"}])
        self.assertEqual(every["series"][1]["last_success"]["retrieval"], 2)
        self.assertEqual(self.run_words("status"), every)
        one = self.run_words("status", "--series", EUR)
        self.assertEqual(set(one), STATUS_KEYS | {"series"})
        self.assertEqual((one["series"], one["days"]), (EUR, [
            {"day": "2026-10-30", "value": "4.4410", "version": 1, "versions": 1, "latest": "held"}]))
        self.assertEqual(snapshot(self.root), before)


if __name__ == "__main__":
    unittest.main()
