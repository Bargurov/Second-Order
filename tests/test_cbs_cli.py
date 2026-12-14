"""The `cbs` commands (cbs_cli) on SYNTHETIC answers only: no request leaves the machine (the fetch is injected or
`real_fetch` is patched) and no test runs a command on the default folder data/cbs (its parse is only read).

Covers two processes on one folder (one request, the second refused), a refresh without a fetch using `real_fetch`,
a refresh complete only when it is ok and the folder reads, the default folder, and a status that reads only.
`--series`: without it only 120010 as before; `all` requests the three series in order into their own folders, and a
failure or refusal of one never blocks the others.
"""
import argparse
import contextlib
from datetime import datetime, timezone
import io
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cbs_fakes import JSON_TYPE, Network, answer, clock, month, of_series  # noqa: E402
from second_order import attempt_locks, cbs_cli, cbs_cpi  # noqa: E402
from second_order.cbs_cpi import Answer  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
HELPER = ROOT / "tests" / "cbs_two_processes.py"
MAY = ("2031-05-16T06:02:09+00:00", "2031-05-16T06:02:11+00:00")
BUSY = "A CBS refresh is already running on this folder. Nothing was requested."
CODES = (120010, 140690, 110045)
APRIL = {120010: "101.5", 140690: "133.0", 110045: "99.8"}  # SYNTHETIC April 2031 values, one per series
REFRESH_KEYS = {"retrieval", "outcome", "detail", "counts", "state", "complete", "next"}  # the 0.5.88 result
STATUS_KEYS = {"state", "problem", "last_attempt", "last_success", "months"}


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser()
    cbs_cli.add_commands(top.add_subparsers(dest="command", required=True))
    return top


def snapshot(folder: Path) -> dict:
    return {str(path.relative_to(folder)): path.read_bytes() for path in sorted(folder.rglob("*")) if path.is_file()}


def files(base: Path) -> list[str]:
    return sorted(path.relative_to(base).as_posix() for path in base.rglob("*") if path.is_file())


def april(*codes: int) -> list[bytes]:
    """Each series' answer for April 2031 (SYNTHETIC), under its own code and name."""
    return [of_series(code, month(2031, 4, APRIL[code])) for code in codes]


class TwoProcesses(unittest.TestCase):
    def test_two_processes_on_one_folder_request_once(self):
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        with tempfile.TemporaryDirectory() as tmp:
            folder, log, go = Path(tmp) / "cbs", Path(tmp) / "log.txt", Path(tmp) / "go"
            command = [sys.executable, str(HELPER), str(folder), str(log), str(go)]
            first = subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     text=True)
            try:
                deadline = time.monotonic() + 20
                while time.monotonic() < deadline and not (log.exists() and len(log.read_text().splitlines()) == 1):
                    self.assertIsNone(first.poll(), "A ended before it requested")
                    time.sleep(0.05)
                self.assertEqual(len(log.read_text().splitlines()), 1)
                second = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=20)
                self.assertEqual(second.returncode, 1)
                self.assertIn(BUSY, second.stderr)
                self.assertEqual(len(log.read_text().splitlines()), 1)
                go.write_bytes(b"")
                out, err = first.communicate(timeout=20)
                self.assertEqual(first.returncode, 0, err)
            finally:
                go.write_bytes(b"")
                if first.poll() is None:
                    first.kill()
                    first.communicate()
            self.assertEqual(len(list((folder / "retrievals").glob("*.json"))), 1)


class Commands(unittest.TestCase):
    def test_refresh_without_a_fetch_uses_the_real_fetch(self):
        calls = []

        def fake(url):
            calls.append(url)
            return Answer(200, JSON_TYPE, answer(month(2031, 4, "101.5")))

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(cbs_cpi, "real_fetch", fake):
            folder = Path(tmp) / "cbs"
            result = cbs_cli.run(argparse.Namespace(cbs_action="refresh", last=3, folder=folder), clock=clock(*MAY))
            self.assertEqual(calls, [cbs_cpi.request_url(3)])
            self.assertEqual(len(list((folder / "retrievals").glob("*.json"))), 1)
            self.assertTrue(result["complete"])
            self.assertEqual(result["next"], "python -m second_order cbs status")

    def test_a_refresh_is_complete_only_when_it_is_ok_and_the_folder_reads(self):
        """The result names the folder's view state after the write: an ok retrieval on a folder whose earlier record
        does not verify is state "unreadable" and not complete (counts null), and a failed one is state "failed"."""
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "cbs"
            refresh = argparse.Namespace(cbs_action="refresh", last=3, folder=folder)
            net = Network(answer(month(2031, 4, "101.5")), Answer(503, "text/html", b"<html>SYNTHETIC</html>"),
                          answer(month(2031, 4, "101.5")))
            first = cbs_cli.run(refresh, fetch=net, clock=clock(*MAY))
            self.assertEqual({key: first[key] for key in ("outcome", "state", "complete")}, {
                "outcome": "ok", "state": "ok", "complete": True})
            failed = cbs_cli.run(refresh, fetch=net,
                                 clock=clock("2031-05-17T06:00:00+00:00", "2031-05-17T06:00:01+00:00"))
            self.assertEqual({key: failed[key] for key in ("outcome", "state", "complete")}, {
                "outcome": "failed", "state": "failed", "complete": False})
            body = folder / "retrievals" / "000001.body"
            os.chmod(body, stat.S_IREAD | stat.S_IWRITE)
            body.write_bytes(body.read_bytes().replace(b"101.5", b"101.9", 1))
            after = cbs_cli.run(refresh, fetch=net,
                                clock=clock("2031-05-18T06:00:00+00:00", "2031-05-18T06:00:01+00:00"))
            self.assertEqual({key: after[key] for key in ("retrieval", "outcome", "counts", "state", "complete")}, {
                "retrieval": 3, "outcome": "ok", "counts": None, "state": "unreadable", "complete": False})
            self.assertEqual(net.answers, [])

    def test_an_answer_with_no_index_month_is_not_complete_and_keeps_the_last_success(self):
        """HTTP 200 with no index month: the retrieval is failed, the refresh is not complete (main() exits 1), and
        status still gives the earlier month and the earlier retrieval as the last success."""
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "cbs"
            refresh = argparse.Namespace(cbs_action="refresh", last=3, folder=folder)
            net = Network(answer(month(2031, 4, "101.5")), answer())
            cbs_cli.run(refresh, fetch=net, clock=clock(*MAY))
            empty = cbs_cli.run(refresh, fetch=net,
                                clock=clock("2031-05-17T06:00:00+00:00", "2031-05-17T06:00:01+00:00"))
            self.assertEqual({key: empty[key] for key in ("retrieval", "outcome", "detail", "counts", "state",
                                                          "complete")},
                             {"retrieval": 2, "outcome": "failed", "detail": "The answer holds no index month.",
                              "counts": None, "state": "failed", "complete": False})
            status = cbs_cli.run(parser().parse_args(["cbs", "status", "--folder", str(folder)]))
            self.assertEqual((status["last_attempt"]["retrieval"], status["last_success"]["retrieval"],
                              status["last_success"]["finished_at"]), (2, 1, MAY[1]))
            self.assertEqual(status["months"], [
                {"period": "2031-04", "base_desc": "Average 2030", "value": "101.5", "version": 1, "versions": 1}])

    def test_main_exits_one_for_an_answer_with_no_index_month(self):
        from second_order.__main__ import main
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "cbs"
            argv = ["second_order", "cbs", "refresh", "--folder", str(folder)]
            with mock.patch.object(sys, "argv", argv),                     mock.patch.object(cbs_cpi, "real_fetch", lambda url: Answer(200, JSON_TYPE, answer())),                     contextlib.redirect_stdout(io.StringIO()) as out:
                code = main()
            self.assertEqual(code, 1)
            self.assertIn('"complete": false', out.getvalue())
            self.assertIn("The answer holds no index month.", out.getvalue())

    def test_the_default_folder_is_data_cbs(self):
        for words in (["cbs", "refresh"], ["cbs", "status"]):
            self.assertEqual(parser().parse_args(words).folder, cbs_cpi.CBS_DIR)
        self.assertEqual(parser().parse_args(["cbs", "refresh"]).last, 3)

    def test_status_reads_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "cbs"
            net = Network(answer(month(2031, 3, "100.0"), month(2031, 4, "101.5")),
                          answer(month(2031, 3, "100.0"), month(2031, 4, "101.7")))
            for moments in (MAY, ("2031-05-17T06:00:00+00:00", "2031-05-17T06:00:01+00:00")):
                cbs_cli.run(argparse.Namespace(cbs_action="refresh", last=3, folder=folder), fetch=net,
                            clock=clock(*moments))
            before = snapshot(folder)
            result = cbs_cli.run(parser().parse_args(["cbs", "status", "--folder", str(folder)]))
            self.assertEqual(snapshot(folder), before)
            self.assertEqual(result["state"], "ok")
            self.assertEqual(result["last_success"]["retrieval"], 2)
            self.assertEqual(result["months"], [
                {"period": "2031-03", "base_desc": "Average 2030", "value": "100.0", "version": 1, "versions": 1},
                {"period": "2031-04", "base_desc": "Average 2030", "value": "101.7", "version": 2, "versions": 2}])

    def test_last_outside_one_to_twenty_four_exits_two(self):
        for value in ("0", "25", "x"):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stopped:
                parser().parse_args(["cbs", "refresh", "--last", value])
            self.assertEqual(stopped.exception.code, 2)
        self.assertEqual(parser().parse_args(["cbs", "refresh", "--last", "24"]).last, 24)


class SeriesCommands(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "cbs"

    def run_words(self, *words: str, **given) -> dict:
        return cbs_cli.run(parser().parse_args(["cbs", *words, "--folder", str(self.root)]), **given)

    def test_the_default_refresh_requests_only_120010_as_before(self):
        net = Network(*april(120010))
        result = self.run_words("refresh", fetch=net, clock=clock(*MAY))
        self.assertEqual(net.requests, [cbs_cpi.request_url(3)])
        self.assertEqual(files(self.root), ["locks/cbs-refresh.lock", "retrievals/000001.body",
                                            "retrievals/000001.json"])
        self.assertEqual(set(result), REFRESH_KEYS)
        self.assertEqual(result, {"retrieval": 1, "outcome": "ok", "detail": None,
                                  "counts": {"new": 1, "unchanged": 0, "changed": 0}, "state": "ok",
                                  "complete": True, "next": "python -m second_order cbs status"})
        # An explicit --series 120010 is the same request into the same folder; the result names its series.
        net = Network(*april(120010))
        named = self.run_words("refresh", "--series", "120010", fetch=net,
                               clock=clock("2031-05-17T06:00:00+00:00", "2031-05-17T06:00:01+00:00"))
        self.assertEqual(net.requests, [cbs_cpi.request_url(3)])
        self.assertEqual(set(named), REFRESH_KEYS | {"series"})
        self.assertEqual((named["series"], named["retrieval"], named["complete"]), (120010, 2, True))
        self.assertFalse((self.root / "series").exists())

    def test_series_all_requests_three_series_in_order_into_their_folders(self):
        net = Network(*april(*CODES))
        result = self.run_words("refresh", "--series", "all", "--last", "2", fetch=net, clock=clock(*MAY * 3))
        self.assertEqual(net.requests, [cbs_cpi.request_url(2, code) for code in CODES])
        self.assertEqual(result, {"series": [
            {"series": code, "retrieval": 1, "outcome": "ok", "detail": None,
             "counts": {"new": 1, "unchanged": 0, "changed": 0}, "state": "ok", "complete": True} for code in CODES],
            "complete": True, "next": "python -m second_order cbs status"})
        self.assertEqual(files(self.root), [
            "locks/cbs-refresh.lock", "retrievals/000001.body", "retrievals/000001.json",
            "series/110045/locks/cbs-refresh.lock", "series/110045/retrievals/000001.body",
            "series/110045/retrievals/000001.json",
            "series/140690/locks/cbs-refresh.lock", "series/140690/retrievals/000001.body",
            "series/140690/retrievals/000001.json"])
        for code in CODES:
            folder = cbs_cpi.series_folder(self.root, code)
            [observation] = cbs_cpi.view(folder)["observations"]
            self.assertEqual((observation["period"], observation["versions"][0]["value"],
                              observation["versions"][0]["request_url"]),
                             ("2031-04", APRIL[code], cbs_cpi.request_url(2, code)), code)

    def test_one_series_failing_leaves_the_others_and_is_not_complete(self):
        general, excluding = april(120010, 110045)
        failing = Answer(500, "text/html", b"<html>SYNTHETIC</html>")
        result = self.run_words("refresh", "--series", "all", fetch=Network(general, failing, excluding),
                                clock=clock(*MAY * 3))
        self.assertEqual([(item["series"], item["outcome"], item["detail"], item["state"], item["complete"])
                          for item in result["series"]],
                         [(120010, "ok", None, "ok", True), (140690, "failed", "HTTP 500 from CBS.", "failed", False),
                          (110045, "ok", None, "ok", True)])
        self.assertIs(result["complete"], False)
        for code, value in ((120010, "101.5"), (110045, "99.8")):
            [observation] = cbs_cpi.view(cbs_cpi.series_folder(self.root, code))["observations"]
            self.assertEqual(observation["versions"][0]["value"], value)

        from second_order.__main__ import main
        run, net = cbs_cli.run, Network(general, failing, excluding)
        fixed = datetime(2031, 5, 16, 6, 2, 9, tzinfo=timezone.utc)  # the fake months are of 2031
        argv = ["second_order", "cbs", "refresh", "--series", "all", "--folder", str(self.root.parent / "main")]
        with (mock.patch.object(sys, "argv", argv),
              mock.patch.object(cbs_cli, "run", lambda args: run(args, fetch=net, clock=lambda: fixed)),
              contextlib.redirect_stdout(io.StringIO()) as out):
            code = main()
        self.assertEqual(code, 1)
        self.assertEqual(len(net.requests), 3)
        self.assertIn("HTTP 500 from CBS.", out.getvalue())

    def test_one_series_refused_does_not_block_the_others(self):
        net = Network(*april(120010, 110045))
        with attempt_locks.hold(cbs_cpi.series_folder(self.root, 140690) / "locks", "cbs-refresh"):
            result = self.run_words("refresh", "--series", "all", fetch=net, clock=clock(*MAY * 2))
        self.assertEqual(net.requests, [cbs_cpi.request_url(3, 120010), cbs_cpi.request_url(3, 110045)])
        self.assertEqual(result["series"][1], {"series": 140690, "refused": "refresh_in_progress", "detail": BUSY,
                                               "complete": False})
        self.assertEqual([(item["series"], item["complete"]) for item in result["series"]],
                         [(120010, True), (140690, False), (110045, True)])
        self.assertIs(result["complete"], False)

    def test_status_defaults_to_120010_and_lists_three_with_all(self):
        self.run_words("refresh", "--series", "all", fetch=Network(*april(*CODES)), clock=clock(*MAY * 3))
        before = snapshot(self.root)

        def months(value: str) -> list[dict]:
            return [{"period": "2031-04", "base_desc": "Average 2030", "value": value, "version": 1, "versions": 1}]

        default = self.run_words("status")
        self.assertEqual(set(default), STATUS_KEYS)
        self.assertEqual((default["state"], default["months"]), ("ok", months("101.5")))
        one = self.run_words("status", "--series", "140690")
        self.assertEqual(set(one), STATUS_KEYS | {"series"})
        self.assertEqual((one["series"], one["state"], one["months"]), (140690, "ok", months("133.0")))
        every = self.run_words("status", "--series", "all")
        self.assertEqual(list(every), ["series"])
        self.assertEqual([(item["series"], set(item) - {"series"}, item["state"], item["months"])
                          for item in every["series"]],
                         [(code, STATUS_KEYS, "ok", months(APRIL[code])) for code in CODES])
        self.assertEqual(snapshot(self.root), before)

    def test_a_series_outside_the_choices_exits_two(self):
        for words in (["cbs", "refresh", "--series", "120011"], ["cbs", "status", "--series", "fuel"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stopped:
                parser().parse_args(words)
            self.assertEqual(stopped.exception.code, 2)
        for choice in ("120010", "140690", "110045", "all"):
            self.assertEqual(parser().parse_args(["cbs", "status", "--series", choice]).series, choice)


if __name__ == "__main__":
    unittest.main()
