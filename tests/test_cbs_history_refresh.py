from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

import httpx

from second_order import cbs_history as h
from second_order.cbs_history_rules import load_rules
from tests.cbs_history_fakes import (JSON_TYPE, NAME, chain_answer, failing, fetch_from, row, rules_world,
                                     window_answer)

ROOT = Path(__file__).resolve().parent.parent
HELPER = ROOT / "tests" / "cbs_history_two_processes.py"
WHEN = datetime(2031, 5, 16, 6, 0, tzinfo=timezone.utc)
URL = h.window_url(120010, 2030)
KEYS = {"retrieval_version", "number", "series", "kind", "window", "request_url", "started_at", "finished_at",
        "outcome", "http_status", "content_type", "detail", "body_sha256", "body_bytes", "rules_version",
        "rules_sha256", "extras", "records"}


def overwrite(path: Path, data: bytes):
    """Tamper with a write-once file (stored read-only): remove it, write it again."""
    os.chmod(path, 0o600)
    path.unlink()
    path.write_bytes(data)


def clock(moment=WHEN):
    return lambda: moment


class World(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.rules = load_rules(rules_world(self.tmp))
        self.folder = self.tmp / "data" / "120010"

    def grown(self, base):
        (self.tmp / "g").mkdir()
        return load_rules(rules_world(self.tmp / "g", extra_bases=(base,)))

    def files(self):
        retrievals = self.folder / "retrievals"
        return sorted(p.name for p in retrievals.iterdir()) if retrievals.is_dir() else []

    def record(self, number=1):
        return json.loads((self.folder / "retrievals" / f"{number:06d}.json").read_bytes())

    def window(self, body, status=200, decade=2030, url=URL, **kw):
        fetch = fetch_from({url: h.Answer(status, JSON_TYPE, body)})
        result = h.refresh(self.folder, 120010, "window", decade, fetch, clock(), self.rules, **kw)
        return result, fetch


class TestRefresh(World):
    def test_metadata_integrity_on_failure(self):
        for n, (status, body, forged) in enumerate([
            (404, b"absent", "HTTP 503 from CBS."),
            (502, b"offline", "The answer is not readable JSON."),
            (200, b"x", "HTTP 404 from CBS."),
            (200, b"x", "The answer is larger than 1 MB."),
            (200, b"x" * (h.MAX_BODY + 1), "The answer holds no index month."),
        ]):
            with self.subTest(status=status, forged=forged):
                self.folder = self.tmp / str(n) / "120010"
                self.window(body, status=status)
                self.assertIsNotNone(h.read_records(self.folder, self.rules))
                record = self.record()
                record["detail"] = forged
                overwrite(self.folder / "retrievals/000001.json", json.dumps(record).encode())
                self.assertIsNone(h.read_records(self.folder, self.rules))

    def test_metadata_integrity_on_oversized_success(self):
        import hashlib
        body = window_answer(row(2031, 2, "101.5"))
        self.window(body)
        record = self.record()
        self.assertEqual(record["outcome"], "ok")
        padded = body.ljust(h.MAX_BODY + 1)
        record.update(body_bytes=len(padded), body_sha256=hashlib.sha256(padded).hexdigest())
        overwrite(self.folder / "retrievals/000001.body", padded)
        overwrite(self.folder / "retrievals/000001.json", json.dumps(record).encode())
        self.assertIsNone(h.read_records(self.folder, self.rules))


    def test_refresh_writes_body_then_record(self):
        body = window_answer(row(2031, 2, "101.5"), row(2031, 1, "100.0", percent=None, percent_year=None))
        order = []
        real = h.write_once
        h.write_once = lambda path, data: (order.append(path.name), real(path, data))[1]
        try:
            result, fetch = self.window(body)
        finally:
            h.write_once = real
        self.assertEqual(order, ["000001.body", "000001.json"])
        self.assertEqual(fetch.requested, [URL])
        self.assertEqual(result, {"retrieval": 1, "outcome": "ok", "detail": None, "counts": {"months": 2}})
        self.assertEqual((self.folder / "retrievals" / "000001.body").read_bytes(), body)
        record = self.record()
        self.assertEqual(set(record), KEYS)
        self.assertEqual((record["kind"], record["window"], record["series"], record["request_url"]),
                         ("window", {"decade": 2030}, 120010, URL))
        self.assertEqual((record["started_at"], record["finished_at"]), ("2031-05-16T06:00:00+00:00",) * 2)
        self.assertEqual((record["http_status"], record["content_type"], record["body_bytes"]), (200, JSON_TYPE,
                                                                                                len(body)))
        self.assertEqual((record["rules_version"], record["rules_sha256"]), ("cbs-history-rules-0.1",
                                                                            self.rules["sha256"]))
        self.assertEqual(record["extras"], {})
        self.assertEqual([r["period"] for r in record["records"]], ["2031-01", "2031-02"])
        self.assertEqual(h.read_records(self.folder, self.rules), [record])

    def test_window_extras_and_chain_record(self):
        later = datetime(2041, 3, 1, tzinfo=timezone.utc)
        fetch = fetch_from({h.window_url(120010, 2040): h.Answer(200, JSON_TYPE,
                                                                  window_answer(row(2041, 1, "100.0"), total_items=2))})
        h.refresh(self.folder, 120010, "window", 2040, fetch, clock(later), self.rules)
        self.assertEqual(self.record(1)["extras"], {"declared_total": 2, "served": 1})
        chain = chain_answer("120010", "2035-03", "Average 2034", [("Average 2032", "1.5"), ("Average 2030", "2.0")])
        fetch = fetch_from({h.chain_url(120010): h.Answer(200, JSON_TYPE, chain)})
        later = datetime(2035, 4, 1, tzinfo=timezone.utc)
        result = h.refresh(self.folder, 120010, "chain", None, fetch, clock(later), self.rules)
        self.assertEqual(result["counts"], {"links": 2})
        record = self.record(2)
        self.assertEqual((record["kind"], record["window"], record["extras"]), ("chain", None, {}))
        self.assertEqual(record["records"][0]["period"], "2035-03")
        self.assertEqual(len(h.read_records(self.folder, self.rules)), 2)

    def test_every_outcome_recorded(self):
        cases = [
            (h.Answer(500, JSON_TYPE, b"oops"), "HTTP 500 from CBS."),
            (h.Answer(200, JSON_TYPE, b"not json"), "The answer is not readable JSON."),
            (h.Answer(200, JSON_TYPE, b"[" * 100000), "The answer is not readable JSON."),
            (h.Answer(200, JSON_TYPE, b"x" * (h.MAX_BODY + 1)), "The answer is larger than 1 MB."),
            (h.Answer(200, JSON_TYPE, window_answer(row(2031, 1, "100.0", base="Average 2099"))),
             "The answer is not shaped as documented: month[0].date[0].currBase.baseDesc: not in the base timeline."),
            (h.Answer(200, JSON_TYPE, window_answer()), "The answer holds no index month."),
        ]
        for number, (answer, detail) in enumerate(cases, 1):
            with self.subTest(detail=detail, number=number):
                result = h.refresh(self.folder, 120010, "window", 2030, fetch_from({URL: answer}), clock(), self.rules)
                self.assertEqual((result["retrieval"], result["outcome"], result["detail"], result["counts"]),
                                 (number, "failed", detail, None))
                record = self.record(number)
                self.assertEqual((record["records"], record["extras"]), ([], {}))
                self.assertEqual((self.folder / "retrievals" / f"{number:06d}.body").read_bytes(), answer.body)
                self.assertEqual(record["body_bytes"], len(answer.body))
        self.assertEqual(len(h.read_records(self.folder, self.rules)), len(cases))

    def test_no_answer_writes_no_body(self):
        fetch = failing(httpx.ReadTimeout("slow"))
        result = h.refresh(self.folder, 120010, "window", 2030, fetch, clock(), self.rules)
        self.assertEqual((result["outcome"], result["detail"]), ("failed", "No answer from CBS (ReadTimeout)."))
        self.assertEqual(self.files(), ["000001.json"])
        record = self.record()
        self.assertEqual([record[k] for k in ("http_status", "content_type", "body_sha256", "body_bytes")], [None] * 4)
        self.assertEqual(len(h.read_records(self.folder, self.rules)), 1)

    def test_failed_record_verifies_by_form(self):
        self.window(window_answer(row(2031, 1, "100.0", base="Average 2099")))
        grown = self.grown(("x", "Average 2099", "2037-01", "1"))
        self.assertEqual(len(h.read_records(self.folder, grown)), 1)
        self.assertEqual(len(h.read_records(self.folder, self.rules)), 1)

    def test_ok_record_reverifies(self):
        self.window(window_answer(row(2031, 1, "100.0")))
        self.assertEqual(len(h.read_records(self.folder, self.rules)), 1)
        body = self.folder / "retrievals" / "000001.body"
        original = body.read_bytes()
        overwrite(body, original.replace(b"100.0", b"100.1"))
        self.assertIsNone(h.read_records(self.folder, self.rules))
        overwrite(body, original)
        path = self.folder / "retrievals" / "000001.json"
        record = self.record()
        for edit in (lambda r: r["records"][0].update(value="100.1"), lambda r: r.update(request_url=h.chain_url(120010)),
                     lambda r: r.update(extras={"declared_total": 2, "served": 1}), lambda r: r.update(number=2),
                     lambda r: r.update(window={"decade": 2040}), lambda r: r.update(extra=1)):
            changed = json.loads(json.dumps(record))
            edit(changed)
            overwrite(path, json.dumps(changed).encode())
            self.assertIsNone(h.read_records(self.folder, self.rules))
        overwrite(path, json.dumps(record).encode())
        self.assertEqual(len(h.read_records(self.folder, self.rules)), 1)

    def test_grown_rules_keep_records(self):
        self.window(window_answer(row(2031, 1, "100.0"), row(2031, 2, "101.0")))
        chain = chain_answer("120010", "2031-03", "Average 2030", [])
        h.refresh(self.folder, 120010, "chain", None, fetch_from({h.chain_url(120010): h.Answer(200, JSON_TYPE, chain)}),
                  clock(), self.rules)
        grown = self.grown(("avg2036", "Average 2036", "2037-01", "1"))
        self.assertNotEqual(grown["sha256"], self.rules["sha256"])
        self.assertEqual(h.read_records(self.folder, grown), h.read_records(self.folder, self.rules))
        self.assertEqual(len(h.read_records(self.folder, grown)), 2)

    def test_lone_body_skipped(self):
        retrievals = self.folder / "retrievals"
        retrievals.mkdir(parents=True)
        (retrievals / "000001.body").write_bytes(b"left by an interrupted refresh")
        self.assertEqual(h.read_records(self.folder, self.rules), [])
        result, _ = self.window(window_answer(row(2031, 1, "100.0")))
        self.assertEqual(result["retrieval"], 2)
        self.assertEqual([r["number"] for r in h.read_records(self.folder, self.rules)], [2])

    def test_clock_stepped_back_finishes_at_start(self):
        times = iter([WHEN, WHEN, datetime(2031, 5, 16, 5, 0, tzinfo=timezone.utc)])
        h.refresh(self.folder, 120010, "window", 2030, fetch_from({URL: h.Answer(200, JSON_TYPE, window_answer(
            row(2031, 1, "100.0")))}), lambda: next(times), self.rules)
        self.assertEqual(self.record()["finished_at"], self.record()["started_at"])

    def test_parse_month_is_the_started_month(self):
        # a month later than the retrieval is refused, and the stored record is judged with the same month
        self.window(window_answer(row(2031, 6, "100.0")))
        self.assertEqual(self.record()["detail"],
                         "The answer is not shaped as documented: month[0].date[0]: a month later than the retrieval.")
        self.window(window_answer(row(2031, 5, "100.0")))
        self.assertEqual(self.record(2)["outcome"], "ok")
        self.assertEqual(len(h.read_records(self.folder, self.rules)), 2)

    def test_series_in_another_folder_name_is_other_series(self):
        record = self.window(window_answer(row(2031, 1, "100.0")))[0]
        self.assertEqual(record["outcome"], "ok")
        data = self.record()
        data["series"] = 140690
        overwrite(self.folder / "retrievals" / "000001.json", json.dumps(data).encode())
        self.assertIsNone(h.read_records(self.folder, self.rules))
        before = self.files()
        fetch = fetch_from({})
        with self.assertRaises(h.HistoryRefused) as caught:
            h.refresh(self.folder, 120010, "window", 2030, fetch, clock(), self.rules)
        self.assertEqual(caught.exception.code, "other_series")
        self.assertEqual((fetch.requested, self.files()), ([], before))
        elsewhere = self.tmp / "data" / "140690"
        with self.assertRaises(h.HistoryRefused) as caught:
            h.refresh(elsewhere, 120010, "window", 2030, fetch, clock(), self.rules)
        self.assertEqual(caught.exception.code, "other_series")
        self.assertFalse(elsewhere.exists())

    def test_not_a_decade(self):
        fetch = fetch_from({})
        for kind, decade in (("window", 2020), ("window", 2040), ("window", 2035), ("window", None), ("chain", 2030),
                             ("window", "2030")):
            with self.subTest(kind=kind, decade=decade):
                with self.assertRaises(h.HistoryRefused) as caught:
                    h.refresh(self.folder, 120010, kind, decade, fetch, clock(), self.rules)
                self.assertEqual(caught.exception.code, "not_a_decade")
        self.assertEqual(fetch.requested, [])
        self.assertFalse(self.folder.exists())

    def test_unknown_series_or_kind_is_a_value_error(self):
        for args in ((999, "window", 2030), (120010, "page", None)):
            with self.assertRaises(ValueError):
                h.refresh(self.folder, *args, fetch_from({}), clock(), self.rules)
        self.assertFalse(self.folder.exists())

    def test_two_processes(self):
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        folder, log, go = self.tmp / "x" / "120010", self.tmp / "log.txt", self.tmp / "go"
        command = [sys.executable, str(HELPER), str(folder), str(log), str(go), str(self.tmp / "rules.json")]
        first = subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline and not (log.exists() and len(log.read_text().splitlines()) == 1):
                self.assertIsNone(first.poll(), "A ended before it requested")
                time.sleep(0.05)
            self.assertEqual(len(log.read_text().splitlines()), 1)
            second = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=20)
            self.assertEqual(second.returncode, 1)
            self.assertIn("refresh_in_progress", second.stderr)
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


class TestRealFetch(unittest.TestCase):
    def transport(self, calls):
        def handler(request):
            calls.append(str(request.url))
            return httpx.Response(200, content=b"{}", headers={"content-type": "application/json"})
        return httpx.MockTransport(handler)

    def test_real_fetch_refuses_other_urls(self):
        def never(request):
            raise AssertionError("a request was sent")
        transport = httpx.MockTransport(never)
        now = datetime.now(timezone.utc).year // 10 * 10
        for url in (h.API_URL, h.window_url(120010, 1890), h.window_url(120010, now + 10), h.window_url(120010, 2035),
                    h.window_url(999999, 2000), h.chain_url(999999), h.chain_url(120010) + "&x=1",
                    "https://example.com/index/data/price?id=120010"):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    h.real_fetch(url, transport)

    def test_real_fetch_sends_an_allowed_url_once(self):
        calls = []
        answer = h.real_fetch(h.chain_url(140690), self.transport(calls))
        self.assertEqual((calls, answer.status, answer.body), ([h.chain_url(140690)], 200, b"{}"))
        now = datetime.now(timezone.utc).year // 10 * 10
        first = load_rules()["series"]["120010"]["first_served"]
        calls.clear()
        h.real_fetch(h.window_url(120010, int(first[:4]) // 10 * 10), self.transport(calls))
        h.real_fetch(h.window_url(110045, now), self.transport(calls))
        self.assertEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
