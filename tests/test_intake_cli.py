"""The operator's isolated intake commands, always offline in these tests."""

from contextlib import redirect_stdout, redirect_stderr
from datetime import timedelta
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from second_order import __main__ as cli
from second_order import intake_pipeline as job
from test_intake_pipeline import T, END, START, KEY


class Commands(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "vault"
        self.out = Path(tmp.name) / "screen.html"
        self.primary = Path(tmp.name) / "primary"
        (self.primary / "data").mkdir(parents=True)
        (self.primary / ".git").mkdir()
        self.flags = ["--start", START, "--source", KEY, "--project", self.primary]

    def call(self, *args, ok=True):
        with (
            patch.object(sys, "argv", ["second_order", "research-intake", *map(str, args)]),
            redirect_stdout(StringIO()) as out,
            redirect_stderr(StringIO()) as err,
        ):
            try:
                rc = cli.main()
            except SystemExit as exc:
                rc = exc.code
        if not ok:
            self.assertNotEqual(rc, 0)
            return err.getvalue()
        self.assertEqual(rc, 0, err.getvalue())
        return json.loads(out.getvalue())

    def test_plan_requires_explicit_primary_with_data_not_empty_worktree(self):
        self.call("plan", *self.flags[:-2], ok=False)
        worktree = self.primary.parent / "sibling"
        (worktree / "data").mkdir(parents=True)
        (worktree / ".git").write_text("gitdir: elsewhere")
        self.call("plan", *self.flags[:-1], worktree, ok=False)
        config = self.call("plan", *self.flags)["plan"]
        self.assertEqual(config["repository"], str(self.primary.resolve()))
        (self.primary / "data").rmdir()
        self.call("plan", *self.flags, ok=False)

    def test_watch_restart_does_not_miss_next_due_time(self):
        from second_order import intake_cli as ops

        config = job.plan(START, [KEY], self.primary)
        digest = job.digest(config)
        job.seal(self.root, config, digest, T - timedelta(days=1))
        job.collect(self.root, digest, clock=lambda: END - timedelta(hours=4), fetch=lambda _: b"invalid")
        now = [END - timedelta(hours=2)]

        def wait(seconds):
            now[0] += timedelta(seconds=seconds)

        calls = []

        def record_call(*args, **kwargs):
            calls.append(now[0])
            return dict(runs=2, feed_errors=0, failed=0, deferred=0, incomplete=0)

        with patch.object(job, "collect", side_effect=record_call), redirect_stderr(StringIO()):
            ops.watch(self.root, digest, lambda: now[0], wait)
        self.assertEqual(calls, [END - timedelta(hours=1)])

    def test_preview_to_empty_aggregate_never_requests(self):
        with (
            patch("httpx.stream", side_effect=AssertionError("offline")) as request,
            patch.object(job, "utcnow", return_value=T - timedelta(days=2)),
        ):
            self.assertFalse(self.call("sources")["doe-announcements"]["enabled"])
            self.call("plan", "--source", "federal-register", "--start", START, "--project", self.primary, ok=False)
            plan = self.call("plan", *self.flags)
            self.assertFalse(self.root.exists())
            self.call("seal", *self.flags, "--vault", self.root, "--approve-plan", "wrong", ok=False)
            self.assertFalse(self.root.exists())
            self.call("seal", *self.flags, "--vault", self.root, "--approve-plan", plan["sha256"])
            self.call("watch", "--vault", self.root, ok=False)
            self.call("collect", "--vault", self.root, "--approve-plan", plan["sha256"], ok=False)
            self.assertEqual(self.call("status", "--vault", self.root)["phase"], "scheduled")
            self.call("dashboard", "--vault", self.root, "--out", self.out)
            self.assertIn("html", self.out.read_text(encoding="utf8"))
            self.call("dashboard", "--vault", self.root, "--out", self.out, ok=False)
            self.call("dashboard", "--vault", self.root, "--out", self.root / "x.html", ok=False)
            request.assert_not_called()

    def test_watch_stops_at_window_end_and_never_backfills_skipped_intervals(self):
        from second_order import intake_cli as ops

        now = [END - timedelta(hours=4)]

        def wait(seconds):
            now[0] += timedelta(seconds=seconds)

        config = job.plan(START, [KEY], self.primary)
        job.seal(self.root, config, job.digest(config), T - timedelta(days=1))
        with (
            patch.object(
                job, "collect", return_value=dict(runs=1, feed_errors=0, failed=0, deferred=0, incomplete=0)
            ) as collect,
            redirect_stderr(StringIO()),
        ):
            ops.watch(self.root, job.digest(config), lambda: now[0], wait)
        self.assertEqual(now[0], END)
        self.assertEqual(collect.call_count, 2)

    def test_watch_flags_feed_failure_without_a_link_or_screen(self):
        from second_order import intake_cli as ops

        config = job.plan(START, [KEY], self.primary)
        key = job.digest(config)
        job.seal(self.root, config, key, T - timedelta(days=1))
        now = [END - timedelta(minutes=20)]

        def wait(seconds):
            now[0] += timedelta(seconds=seconds)

        with (
            patch.object(job, "_get", side_effect=ValueError("confidential link")),
            redirect_stderr(StringIO()) as err,
        ):
            ops.watch(self.root, key, lambda: now[0], wait)
        self.assertIn("feed_errors", err.getvalue())
        self.assertNotIn("confidential", err.getvalue())
        self.assertNotIn("screen", err.getvalue())

    def test_synthetic_example_is_local_and_labelled(self):
        with patch("httpx.stream", side_effect=AssertionError("network used")) as request:
            self.call("example", "--out", self.out)
            self.assertIn("synthetic", self.out.read_text(encoding="utf8").lower())
            request.assert_not_called()
