"""The `cbs-history` commands (cbs_history_cli) on SYNTHETIC answers only: no request leaves the machine (the fetch
is injected) and no test touches data/. Tests that need synthetic months pass a SYNTHETIC rules file through the hidden
`--rules` option."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cbs_history_fakes import JSON_TYPE, chain_answer, fetch_from, row, rules_world, window_answer  # noqa: E402
from second_order import cbs_cpi, cbs_history_cli  # noqa: E402
from second_order.cbs_history import Answer, chain_url, window_url  # noqa: E402

RULES_PATH = "content/israel-history/cbs-history-rules.json"


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser()
    cbs_history_cli.add_commands(top.add_subparsers(dest="command", required=True))
    return top


def clock(year=2031, month=6):
    """A clock that steps one second per reading."""
    state = {"at": datetime(year, month, 16, 6, 0, 0, tzinfo=timezone.utc)}

    def now():
        state["at"] += timedelta(seconds=1)
        return state["at"]
    return now


def snapshot(folder: Path) -> dict:
    return {str(p.relative_to(folder)): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


def ok(body: bytes) -> Answer:
    return Answer(200, JSON_TYPE, body)


class Refresh(unittest.TestCase):
    def test_refresh_all_order(self):
        seen = []

        def fetch(url):
            seen.append(url)
            return Answer(500, None, b"")
        with tempfile.TemporaryDirectory() as tmp:
            args = parser().parse_args(["cbs-history", "refresh", "--series", "all", "--folder", tmp])
            result = cbs_history_cli.run(args, fetch=fetch, clock=clock(2026, 12))
        expected = [window_url(120010, d) for d in range(1950, 2021, 10)] + [chain_url(120010)]
        expected += [window_url(140690, d) for d in range(1980, 2021, 10)] + [chain_url(140690)]
        expected += [window_url(110045, d) for d in range(2000, 2021, 10)] + [chain_url(110045)]
        self.assertEqual(len(seen), 19)
        self.assertEqual(seen, expected)
        self.assertEqual([(r["series"], r["kind"], r["decade"]) for r in result["requests"]][:2],
                         [(120010, "window", 1950), (120010, "window", 1960)])
        self.assertFalse(result["complete"])

    def test_one_decade_still_requests_the_chain(self):
        seen = []
        with tempfile.TemporaryDirectory() as tmp:
            args = parser().parse_args(["cbs-history", "refresh", "--series", "140690", "--decade", "1990",
                                        "--folder", tmp])
            cbs_history_cli.run(args, fetch=lambda url: seen.append(url) or Answer(500, None, b""),
                                clock=clock(2026, 12))
        self.assertEqual(seen, [window_url(140690, 1990), chain_url(140690)])

    def test_failure_does_not_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = rules_world(Path(tmp))
            answers = {window_url(120010, 2030): Answer(500, None, b""),
                       window_url(120010, 2040): ok(window_answer(row(2041, 2, "101.5"))),
                       chain_url(120010): ok(chain_answer("120010", "2041-02", "Average 2030", []))}
            fetch = fetch_from(answers)
            args = parser().parse_args(["cbs-history", "refresh", "--series", "120010", "--folder",
                                        str(Path(tmp) / "h"), "--rules", str(rules)])
            result = cbs_history_cli.run(args, fetch=fetch, clock=clock(2041, 6))
        self.assertEqual(fetch.requested, [window_url(120010, 2030), window_url(120010, 2040), chain_url(120010)])
        self.assertEqual([r["outcome"] for r in result["requests"]], ["failed", "ok", "ok"])
        self.assertEqual(result["requests"][0]["detail"], "HTTP 500 from CBS.")
        self.assertFalse(result["complete"])

    def test_decade_out_of_range(self):
        for series, decade in (("110045", "1990"), ("120010", "2030"), ("120010", "1945")):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "h"
                args = parser().parse_args(["cbs-history", "refresh", "--series", series, "--decade", decade,
                                            "--folder", str(root)])
                fetch = fetch_from({})
                with self.assertRaises(ValueError) as stopped:
                    cbs_history_cli.run(args, fetch=fetch, clock=clock(2026, 12))
                self.assertIn("decade", str(stopped.exception))
                self.assertEqual(fetch.requested, [])
                self.assertFalse(root.exists())

    def test_one_bad_decade_among_all_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "h"
            args = parser().parse_args(["cbs-history", "refresh", "--series", "all", "--decade", "1960",
                                        "--folder", str(root)])
            with self.assertRaises(ValueError):  # 1960 is before 140690's first decade
                cbs_history_cli.run(args, fetch=fetch_from({}), clock=clock(2026, 12))
            self.assertFalse(root.exists())

    def test_complete_when_all_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = rules_world(Path(tmp))
            fetch = fetch_from({window_url(120010, 2030): ok(window_answer(row(2031, 2, "101.5"))),
                                chain_url(120010): ok(chain_answer("120010", "2031-02", "Average 2030", []))})
            args = parser().parse_args(["cbs-history", "refresh", "--series", "120010", "--decade", "2030",
                                        "--folder", str(Path(tmp) / "h"), "--rules", str(rules)])
            result = cbs_history_cli.run(args, fetch=fetch, clock=clock(2031, 6))
        self.assertTrue(result["complete"])
        self.assertEqual(result["states"], {"120010": "ok"})


class Status(unittest.TestCase):
    def test_main_registers_cbs_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = subprocess.run(
                [sys.executable, "-B", "-m", "second_order", "cbs-history", "status",
                 "--folder", str(root / "history"), "--cbs-folder", str(root / "monitor")],
                cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            rows = json.loads(result.stdout)["series"]
            self.assertEqual(set(rows), {"120010", "140690", "110045"})
            self.assertTrue(all(row["state"] == "never_refreshed" for row in rows.values()))
            self.assertEqual(list(root.iterdir()), [])

    def refresh(self, tmp, answers, year=2031):
        rules = rules_world(Path(tmp))
        args = parser().parse_args(["cbs-history", "refresh", "--series", "120010", "--decade", "2030",
                                    "--folder", str(Path(tmp) / "h"), "--rules", str(rules)])
        cbs_history_cli.run(args, fetch=fetch_from(answers), clock=clock(year, 6))
        return rules

    def status_args(self, tmp, rules, *more):
        return parser().parse_args(["cbs-history", "status", "--series", "120010", "--folder",
                                    str(Path(tmp) / "h"), "--cbs-folder", str(Path(tmp) / "cbs"),
                                    "--rules", str(rules), *more])

    def test_empty_window_cannot_be_recorded_as_a_success(self):
        for with_history in (False, True):
            with self.subTest(with_history=with_history), tempfile.TemporaryDirectory() as tmp:
                url = window_url(120010, 2030)
                chain = chain_url(120010)
                failure = Answer(500, None, b"")
                if with_history:
                    self.refresh(tmp, {url: ok(window_answer(row(2031, 2, "101.5"))), chain: failure})
                rules = self.refresh(tmp, {url: ok(window_answer()), chain: failure})
                args = self.status_args(tmp, rules)
                before = cbs_history_cli.run(args)["series"]["120010"]
                self.assertNotEqual(before["state"], "unreadable")
                folder = args.folder / "120010"
                path = folder / "retrievals" / ("000003.json" if with_history else "000001.json")
                record = json.loads(path.read_bytes())
                self.assertEqual((record["outcome"], record["records"]), ("failed", []))
                # Only the claimed outcome changes. The stored reply and its digest still agree.
                record.update(outcome="ok", detail=None)
                path.chmod(0o600)
                path.write_text(json.dumps(record), encoding="utf-8")
                saved = snapshot(folder)
                status = cbs_history_cli.run(args)["series"]["120010"]
                self.assertEqual(status["state"], "unreadable")
                self.assertIsNone(status["last_success"])
                self.assertEqual(snapshot(folder), saved)

    def test_new_base_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = window_answer(row(2031, 2, "101.5", base="Average 2099"))
            rules = self.refresh(tmp, {window_url(120010, 2030): ok(bad), chain_url(120010): Answer(500, None, b"")})
            status = cbs_history_cli.run(self.status_args(tmp, rules))
        remedy = status["series"]["120010"]["remedy"]
        self.assertIn("content/israel-history/cbs-history-rules.json", remedy["file"])
        self.assertEqual(remedy["served"], "Average 2099")
        self.assertIn("Average 2099", remedy["words"])

    def test_new_name_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = window_answer(row(2031, 2, "101.5"), name="Another Name")
            rules = self.refresh(tmp, {window_url(120010, 2030): ok(bad), chain_url(120010): Answer(500, None, b"")})
            status = cbs_history_cli.run(self.status_args(tmp, rules))
        remedy = status["series"]["120010"]["remedy"]
        self.assertEqual(remedy["served"], "Another Name")
        self.assertIn("content/israel-history/cbs-history-rules.json", remedy["file"])

    def test_resolved_name_never_reappears_after_a_new_chain_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            url = window_url(120010, 2030)
            chain = chain_url(120010)
            failure = Answer(500, None, b"")
            bad = window_answer(row(2031, 2, "101.5"), name="Another Name")
            rules = self.refresh(tmp, {url: ok(bad), chain: failure})
            args = self.status_args(tmp, rules)
            self.assertEqual(cbs_history_cli.run(args)["series"]["120010"]["remedy"]["served"], "Another Name")
            self.refresh(tmp, {url: ok(window_answer(row(2031, 2, "101.5"))), chain: failure})
            self.assertNotIn("remedy", cbs_history_cli.run(args)["series"]["120010"])

    def test_no_remedy_for_other_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = self.refresh(tmp, {window_url(120010, 2030): Answer(500, None, b""),
                                       chain_url(120010): Answer(500, None, b"")})
            status = cbs_history_cli.run(self.status_args(tmp, rules))
        self.assertNotIn("remedy", status["series"]["120010"])

    def test_status_reads_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = self.refresh(tmp, {window_url(120010, 2030): ok(window_answer(row(2031, 2, "101.5"))),
                                       chain_url(120010): ok(chain_answer("120010", "2031-02", "Average 2030", []))})
            before = snapshot(Path(tmp))
            with mock.patch("second_order.cbs_history.real_fetch", side_effect=AssertionError("fetch")):
                status = cbs_history_cli.run(self.status_args(tmp, rules), fetch=mock.Mock(side_effect=AssertionError))
            self.assertEqual(snapshot(Path(tmp)), before)
            self.assertFalse((Path(tmp) / "cbs").exists())
        shown = status["series"]["120010"]
        self.assertEqual(shown["state"], "ok")
        self.assertEqual(shown["coverage"]["served"], 1)
        self.assertEqual(shown["counts_by_condition"]["held"], 1)
        for key in ("linked", "retrieval_facts", "base_conflicts", "agreement"):
            self.assertIn(key, shown)
        self.assertEqual(set(status["agreement"]), {"releases", "printing"})

    def test_status_on_an_empty_folder_creates_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            rules = rules_world(Path(tmp))
            before = snapshot(Path(tmp))
            status = cbs_history_cli.run(self.status_args(tmp, rules))
            self.assertEqual(snapshot(Path(tmp)), before)
            self.assertFalse((Path(tmp) / "h").exists())
        self.assertEqual(status["series"]["120010"]["state"], "never_refreshed")

    def test_monitor_check_uses_all_three_local_series_folders(self):
        root = Path("cbs")
        for code in (120010, 140690, 110045):
            with self.subTest(code=code), mock.patch.object(cbs_cpi, "view", return_value={
                    "observations": [], "state": "never_refreshed"}) as reader:
                result = cbs_history_cli.monitor_check(code, {"months": []}, root)
                reader.assert_called_once_with(root if code == 120010 else root / "series" / str(code))
                self.assertEqual(result["compared"], 0)

    def test_monitor_check_refuses_cross_series_versions(self):
        other = {"observations": [{"versions": [{"request_url": cbs_cpi.request_url(24)}]}], "state": "ok"}
        with mock.patch.object(cbs_cpi, "view", return_value=other):
            result = cbs_history_cli.monitor_check(110045, {"months": []}, Path("cbs"))
            self.assertIn("not_available", result)

    def test_monitor_check_uses_series_folder_when_present(self):
        seen = []
        fake = lambda root, code: seen.append((root, code)) or Path(root) / str(code)  # noqa: E731
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(cbs_cpi, "series_folder", fake, create=True):
            result = cbs_history_cli.monitor_check(140690, {"state": "never_refreshed", "months": []}, Path(tmp))
        self.assertEqual(seen, [(Path(tmp), 140690)])
        self.assertEqual(result["compared"], 0)


class Options(unittest.TestCase):
    def test_defaults(self):
        refresh = parser().parse_args(["cbs-history", "refresh", "--series", "all"])
        self.assertEqual((refresh.folder, refresh.decade), (cbs_cpi.CBS_DIR.parent / "cbs-history", "all"))
        status = parser().parse_args(["cbs-history", "status"])
        self.assertEqual((status.series, status.cbs_folder), ("all", cbs_cpi.CBS_DIR))

    def test_series_is_required_for_refresh(self):
        with self.assertRaises(SystemExit):
            parser().parse_args(["cbs-history", "refresh"])


if __name__ == "__main__":
    unittest.main()
