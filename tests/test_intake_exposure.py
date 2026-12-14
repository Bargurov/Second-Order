"""Synthetic repositories only. No Desk, model, provider, or actual candidate access."""

import hashlib
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from second_order.intake_exposure import scan


def item(number):
    return {
        "entry_id": f"feed:{number:020x}",
        "url": f"https://news.invalid/article/{number}",
        "text_sha256": hashlib.sha256(f"release {number}".encode()).hexdigest(),
    }


class ExposureTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name)

    def put(self, name, data):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_ignored_hidden_and_unusual_files_count_even_for_embedded_literals(self):
        self.put(".audit/old", ("prefix" + item(1)["entry_id"] + "suffix").encode())
        self.put("data/ignored.trace", ("ref " + item(2)["url"] + "tail").encode("utf-16"))
        self.put("frontend/dist/cache.bin", b"\x00\xff" + item(3)["text_sha256"].encode())
        self.put("replay", b"release 4")
        self.put(".git/logs/info", item(5)["entry_id"].encode())
        self.put("frontend/node_modules/pkg/version", item(5)["url"].encode())
        self.assertEqual(scan(self.repo, [item(n) for n in range(1, 6)]), ["exposed"] * 4 + ["clear"])

    def test_normalized_url_in_log_or_feed_and_distinct_query(self):
        self.put("run.log", b"link=(HTTP://WWW.NEWS.invalid:80/article/%31/?utm_source=x#first).")
        self.put("feed", rb'{"page":"https:\/\/NEWS.invalid:443\/article\/2?b=2&amp;a=1"}')
        rows = [
            item(1),
            {**item(2), "url": item(2)["url"] + "?a=1&b=2"},
            {**item(3), "url": item(2)["url"] + "?a=9&b=2"},
        ]
        self.assertEqual(scan(self.repo, rows), ["exposed", "exposed", "clear"])

    def test_literal_url_even_inside_another_url_and_with_apostrophe(self):
        row = {**item(1), "url": item(1)["url"] + "/publisher's"}
        self.put("forward", ("https://redirect.invalid/?to=" + row["url"]).encode())
        self.assertEqual(scan(self.repo, [row]), ["exposed"])

    def test_all_desk_stores_and_split_identity_paths(self):
        for n, store in enumerate(("news-texts", "news-feeds", "event-inbox", "news-index", "headline-archive")):
            self.put(f"data/{store}/held.json", item(n)["entry_id" if n % 2 else "url"].encode())
        self.put("data/news-texts/texts/feed/00000000000000000005/old.txt", b"older text")
        self.assertEqual(scan(self.repo, [item(n) for n in range(7)]), ["exposed"] * 6 + ["clear"])

    def test_grouped_database_reads_logical_rows_without_changing_the_file(self):
        folder = self.repo / "data/newsroom"
        folder.mkdir(parents=True)
        path = folder / "newsroom.db"
        db = sqlite3.connect(path)
        try:
            db.execute("PRAGMA encoding = 'UTF-16'")
            db.execute("PRAGMA journal_mode = WAL")
            db.execute("CREATE TABLE story_members (entry_id TEXT)")
            db.execute("INSERT INTO story_members VALUES (?)", (item(1)["entry_id"],))
            db.commit()
        finally:
            db.close()
        before = path.read_bytes()
        self.assertEqual(scan(self.repo, [item(1), item(2)]), ["exposed", "clear"])
        self.assertTrue(before == path.read_bytes())
        self.assertEqual(len(list(folder.iterdir())), 1)
        self.put("data/newsroom/newsroom.db-wal", b"uncheckpointed")
        self.assertEqual(scan(self.repo, [item(2)]), ["uncertain"])

    def test_revisions_aliases_and_reprints_disqualify_all_sides_without_input_order_bias(self):
        rows = [
            item(1),
            {**item(2), "entry_id": item(1)["entry_id"]},
            item(3),
            {**item(4), "url": item(3)["url"] + "/?utm_medium=rss"},
            item(5),
            {**item(6), "text_sha256": item(5)["text_sha256"]},
            item(7),
        ]
        expected = ["duplicate"] * 6 + ["clear"]
        self.assertEqual(scan(self.repo, rows), expected)
        self.assertEqual(scan(self.repo, rows[::-1]), expected[::-1])

    def test_failure_to_scan_is_never_clear(self):
        self.assertEqual(scan(self.repo / "absent", [item(1)]), ["uncertain"])
        self.put("log", b"ok")
        with patch.object(Path, "open", side_effect=PermissionError):
            self.assertEqual(scan(self.repo, [item(1)]), ["uncertain"])
        self.put("data/newsroom/newsroom.db", b"corrupt")
        self.assertEqual(scan(self.repo, [item(1)]), ["uncertain"])

    def test_undecodable_log_is_uncertain(self):
        self.put("ignored.log", b"\xff\xff")
        self.assertEqual(scan(self.repo, [item(1)]), ["uncertain"])
