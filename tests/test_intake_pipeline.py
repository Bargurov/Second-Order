"""New collections only. No real publisher or research records are used."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest
import json
import importlib.util
from unittest.mock import patch

KEY = "eia-todayinenergy"
T = datetime(2041, 3, 2, 8, tzinfo=timezone.utc)
START = "2041-03-02"
END = T.replace(hour=0) + timedelta(days=30)
SECRET = "SYNTHETIC withheld sample"
LINK = "https://www.eia.gov/todayinenergy/detail.php?id="


def feed(*ids):
    return (
        "<rss><channel>"
        + "".join(f"<item><title>Test</title><link>{LINK}{i}</link></item>" for i in ids)
        + "</channel></rss>"
    ).encode()


def body(day="March 2, 2041", extra=""):
    return (
        '<html><body><div class="tie-article"><h1>Test</h1>'
        f'<span class="date">{day}</span><p>{SECRET} '
        + "The refinery processed oil and diesel. " * 8
        + extra
        + "</p></div></body></html>"
    ).encode()


class IntakeCase(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(
            importlib.util.find_spec("second_order.intake_pipeline"), "The isolated collection pipeline is missing"
        )
        from second_order import intake_pipeline as job, intake_sources, intake_vault

        self.job, self.src, self.db = job, intake_sources, intake_vault
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "private"
        self.repo = Path(tmp.name) / "workspace"
        self.repo.mkdir()
        (self.repo / ".git").mkdir()
        (self.repo / "data").mkdir()
        (self.repo / "README.md").write_text("Clean synthetic project", encoding="utf8")
        self.policy = job.plan(START, [KEY], self.repo)
        self.key = job.digest(self.policy)
        self.now = T
        self.calls = []
        self.responses = {intake_sources.SOURCES[KEY].feed_url: feed(12345), LINK + "12345": body()}

    def seal(self):
        self.job.seal(self.root, self.policy, self.key, T - timedelta(days=1))

    def fetch(self, url):
        self.calls.append(url)
        return self.responses[url]

    def collect(self, **kwargs):
        return self.job.collect(
            self.root, self.key, clock=lambda: self.now, fetch=kwargs.get("fetch", self.fetch), sleep=lambda _: None
        )

    def status(self):
        return self.job.status(self.root, END)

    def test_approval_window_and_cadence_precede_any_request(self):
        with self.assertRaises(ValueError):
            self.job.seal(self.root, self.policy, "0" * 64, T - timedelta(days=1))
        self.assertFalse(self.root.exists())
        self.seal()
        with self.assertRaises(ValueError):
            self.job.collect(self.root, "0" * 64, clock=lambda: T, fetch=self.fetch)
        for self.now in [T - timedelta(days=1), END]:
            with self.assertRaises(ValueError):
                self.collect()
        self.assertEqual(self.calls, [])
        self.now = T
        self.collect()
        self.assertEqual(self.calls, list(self.responses))
        self.collect()
        self.assertEqual(len(self.calls), 2)
        self.now += timedelta(hours=5)
        self.collect()
        self.assertEqual(self.calls.count(LINK + "12345"), 1)

    def test_sealed_preflight_exclusions_never_download_or_count(self):
        from hashlib import sha256

        pin = sha256((LINK + "12345").encode()).hexdigest()
        with self.assertRaises(ValueError):
            self.job.plan(START, [KEY], self.repo, exclusions=["unverified"])
        self.policy = self.job.plan(START, [KEY], self.repo, exclusions=[pin])
        self.assertNotEqual(self.job.digest(self.policy), self.key)
        self.key = self.job.digest(self.policy)
        self.seal()
        report = self.collect()
        self.assertEqual(self.calls, [self.src.SOURCES[KEY].feed_url])
        self.assertEqual((report["discovered"], report["feed_errors"]), (0, 0))
        self.assertEqual(self.status()["screen"]["review_pending"], 0)

    def test_refused_rights_never_retried_and_transient_errors_bounded(self):
        self.seal()
        self.responses[self.src.SOURCES[KEY].feed_url] = feed(12345, 12346)
        self.responses[LINK + "12345"] = body(extra="All rights reserved")
        for _ in range(5):
            self.collect()
            self.now += timedelta(hours=4)
        self.assertEqual(self.calls.count(LINK + "12345"), 1)
        self.assertEqual(self.calls.count(LINK + "12346"), 3)
        self.assertEqual(self.status()["captured"], 0)

    def test_streamed_limits_and_response_refusals(self):
        with patch.object(self.job.httpx, "stream") as stream:
            reply = stream.return_value.__enter__.return_value
            reply.headers = {}
            reply.status_code = 302
            with self.assertRaises(ValueError):
                self.job._download(LINK + "12345")
            self.assertIs(stream.call_args.kwargs["follow_redirects"], False)
            reply.status_code = 200
            reply.headers = {"content-encoding": "gzip"}
            with self.assertRaises(ValueError):
                self.job._download(LINK + "12345")
            reply.headers = {}
            with patch.object(self.job, "MAX_BYTES", 5):
                reply.iter_raw.return_value = [b"123", b"456"]
                with self.assertRaises(ValueError):
                    self.job._download(LINK + "12345")
                reply.iter_raw.return_value = [b"12", b"345"]
                self.assertEqual(self.job._download(LINK + "12345"), b"12345")

    def test_exactly_four_and_five_terms(self):
        self.seal()
        self.responses[self.src.SOURCES[KEY].feed_url] = feed(12345, 12346)
        for suffix, count in (("12345", 4), ("12346", 5)):
            self.responses[LINK + suffix] = body(extra=" diesel" * count).replace(
                b"refinery processed oil and diesel", b"company sold crops and furniture"
            )
        self.collect()
        screen = self.status()["screen"]
        self.assertEqual((screen["terms"], screen["review_pending"]), (1, 1))

    def test_removing_the_primary_data_copy_blocks_collection(self):
        self.seal()
        (self.repo / "data").rmdir()
        with self.assertRaises(ValueError):
            self.collect()
        self.assertFalse(self.calls)

    def test_reproduce_bytes_without_leaking_a_candidate(self):
        self.seal()
        stats = self.collect()
        self.assertEqual(stats["captured"], 1)
        self.assertEqual(stats["phase"], "open")
        self.assertNotIn("screen", stats)
        (snapshot,) = [row for row in self.db.read(self.root) if row[0]["kind"] == "article"]
        self.assertEqual(snapshot[1], body())
        self.assertIn(SECRET, snapshot[2])
        report = self.status()
        self.assertEqual(report["screen"]["review_pending"], 1)
        for token in (SECRET, "12345", "https:", "entry_id", "sha256", "March 2"):
            self.assertNotIn(token, json.dumps(report))
        self.assertEqual(len(list(self.repo.iterdir())), 3)
        (self.repo / "notes.md").write_text(LINK + "12345")
        self.assertEqual(self.status()["screen"]["review_pending"], 0)
        self.assertEqual(self.status()["screen"]["exposure"], 1)

    def test_midnight_is_late_even_when_seen_before(self):
        self.seal()
        self.now = T.replace(hour=23, minute=59)

        def fetch(url):
            if url.startswith(LINK):
                self.now += timedelta(minutes=1)
            return self.fetch(url)

        self.collect(fetch=fetch)
        self.assertEqual(self.status()["screen"]["late"], 1)
        self.assertEqual(self.status()["screen"]["review_pending"], 0)

    def test_changed_extractor_cannot_certify_existing_material(self):
        self.seal()
        self.collect()
        with patch.object(self.src, "extract", return_value={"text": "invented"}):
            self.assertEqual(self.status()["screen"]["unreproducible"], 1)

    def test_failed_article_records_no_content_and_no_url_in_report(self):
        self.seal()
        del self.responses[LINK + "12345"]
        res = self.collect()
        self.assertEqual((res["captured"], res["failed"]), (0, 1))
        self.assertNotIn("12345", json.dumps(res))

    def test_strict_date_and_screen_rules(self):
        self.assertEqual(self.job.printed_day("2041-03-02T23:59:00-09:00").isoformat(), START)
        self.assertEqual(self.job.printed_day("2 March 2041").isoformat(), START)
        self.assertIsNone(self.job.printed_day("03/02/41"))
        self.assertIsNone(self.job.printed_day("2041-03-02Tunknown"))
        self.assertIsNone(self.job.printed_day("2041-03-02T25:61Z"))
        self.assertIsNone(self.job.printed_day("31 February 2041"))
        self.seal()
        url = self.src.SOURCES[KEY].feed_url
        self.responses[url] = feed(12345, 12346, 12347, 12348)
        self.responses[LINK + "12345"] = body("not known")
        self.responses[LINK + "12346"] = body(extra="VaLeRo")
        self.responses[LINK + "12347"] = (
            body(extra="short").replace(b"refinery processed oil and diesel", b"company sold crops and furniture")
            + b" "
        )
        self.responses[LINK + "12348"] = body("March 1, 2041")
        self.collect()
        s = self.status()["screen"]
        self.assertEqual(
            [s[k] for k in ["date_unknown", "target", "terms", "outside_window", "review_pending"]], [1, 1, 1, 1, 0]
        )

    def test_native_guid_without_link_still_blocks(self):
        from hashlib import sha256

        self.responses[self.src.SOURCES[KEY].feed_url] = feed(12345).replace(
            b"<item>", b"<item><guid>native-guid</guid>"
        )
        self.seal()
        self.collect()
        (self.repo / ".ignored").write_text(KEY + ":" + sha256(b"native-guid").hexdigest()[:20])
        self.assertEqual(self.status()["screen"]["exposure"], 1)

    def test_granular_operations_and_timing(self):
        self.responses[self.src.SOURCES[KEY].feed_url] = feed(12345, 12346, 12347, 12348)
        self.responses[LINK + "12346"] = body(extra=" copyrighted")
        self.responses[LINK + "12347"] = b"<html>missing</html>"
        self.seal()
        op = self.collect()
        self.assertEqual([op[k] for k in ("request_errors", "unreadable", "rights_refused")], [1, 1, 1])
        self.assertEqual(self.status()["timing"]["on_time"], 1)
        self.assertEqual(len([1 for _, raw, _ in self.db.read(self.root) if raw]), 1)

    def test_failed_request_preserves_first_discovery_for_later_retrieval(self):
        self.seal()
        self.responses[self.src.SOURCES[KEY].feed_url] = feed(12345, 12346)
        self.responses[LINK + "12346"] = body(extra="second article")
        self.now = T.replace(hour=23)
        del self.responses[LINK + "12346"]
        self.collect()
        self.responses[self.src.SOURCES[KEY].feed_url] = feed(12345)
        self.responses[LINK + "12346"] = body(extra="second article")
        self.now += timedelta(hours=4)
        self.collect()
        self.assertEqual(self.status()["timing"]["late_capture"], 1)
        self.assertEqual(self.status()["timing"]["late_discovery"], 0)

    def test_later_guid_is_checked_even_when_original_was_captured(self):
        import hashlib

        self.seal()
        self.collect()
        self.responses[self.src.SOURCES[KEY].feed_url] = feed(12345).replace(
            b"<item>", b"<item><guid>changed-guid</guid>"
        )
        self.now += timedelta(hours=5)
        self.collect()
        (self.repo / "tracking.md").write_text(KEY + ":" + hashlib.sha256(b"changed-guid").hexdigest()[:20])
        self.assertEqual(self.status()["screen"]["exposure"], 1)
        self.assertEqual(self.calls.count(LINK + "12345"), 1)

    def test_limit_leaves_deferred_item_available_after_rollover(self):
        with patch.object(self.job, "LIMIT", 1):
            self.policy = self.job.plan(START, [KEY], self.repo)
            self.key = self.job.digest(self.policy)
            self.seal()
            feed_url = self.src.SOURCES[KEY].feed_url
            self.responses[feed_url] = feed(12345, 12346)
            self.responses[LINK + "12346"] = body(extra="another")
            self.assertEqual(self.collect()["deferred"], 1)
            self.now += timedelta(hours=5)
            self.responses[feed_url] = feed(12345)
            self.assertEqual(self.collect()["captured"], 2)
            self.assertEqual(self.calls.count(LINK + "12346"), 1)

    def test_interrupt_does_not_retry_or_release_incomplete_results(self):
        self.seal()

        def stop(url):
            raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            self.collect(fetch=stop)
        self.assertEqual(self.job.status(self.root, T)["incomplete"], 1)
        self.now += timedelta(hours=5)
        with self.assertRaises(ValueError):
            self.collect()
        self.assertEqual(self.calls, [])
        with self.assertRaises(ValueError):
            self.status()

    def test_no_supported_links_treated_as_feed_failure(self):
        self.seal()
        url = self.src.SOURCES[KEY].feed_url
        self.responses[url] = feed(12345).replace(b"detail.php", b"layout-change.php")
        self.assertEqual(self.collect()["feed_errors"], 1)
        self.assertEqual(self.calls, [url])

    def test_a_late_seal_is_not_a_prospective_study(self):
        with self.assertRaises(ValueError):
            self.job.seal(self.root, self.policy, self.key, T)
        self.assertFalse(self.root.exists())
