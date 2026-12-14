"""The replies the analogues page's reader is tested against (frontend/tests/fixtures/analogues-*.json): captured from
the view and the store route on SYNTHETIC worlds, never hand-written. SECOND_ORDER_WRITE_FRONTEND_FIXTURES=1 writes
them, compact; otherwise they are compared by parsed JSON. The synthetic calendar runs in years 11 to 55, so no
week can be mistaken for real history; no real data, no network, temporary folders only.
"""
from datetime import date
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from second_order import analogues_api, analogues_view as V, fuels_snapshots
from second_order.api import check_local_write, limited_body
from second_order.fuels_weekly_range import nearest_friday
from tests import analogues_world as W
from tests.test_analogues_api import api_snapshot, at, write_long, write_method
from tests.test_analogues_records import BASE, HEADERS, Clock

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "frontend" / "tests" / "fixtures"
WRITE_FIXTURES = "SECOND_ORDER_WRITE_FRONTEND_FIXTURES"
SERIES = "WDISTUS1"
WEEK = W.WEEK


class World:
    """One synthetic world in its own temporary folder: a long history, a frozen test method, a records folder."""

    def __init__(self, weeks: int, history: dict | None = None, method: str = "frozen"):
        self._tmp = tempfile.TemporaryDirectory(prefix="second-order-analogues-fixtures-")
        self.root = Path(self._tmp.name)
        self.weekly = self.root / "weekly"
        self.history = history if history is not None else W.synthetic_history(seed=8, weeks=weeks)
        self.last = max(self.history)
        write_long(self.weekly, self.history)
        self.folders = V.AnaloguesFolders(self.weekly, write_method(self.root / "method.json", method),
                                          self.root / "reports")
        self.clock = Clock()

    def view(self) -> dict:
        return json.loads(json.dumps(V.view(SERIES, None, self.folders)))

    def post(self) -> tuple[int, dict]:
        app = FastAPI()
        analogues_api.add_routes(app, self.folders, check_local_write, limited_body, self.clock)
        reply = TestClient(app, base_url=BASE).post(
            f"/api/analogues/{SERIES}/reports", headers=HEADERS,
            content=json.dumps({"store_report": True, "week": self.last.isoformat()}).encode("utf-8"))
        return reply.status_code, reply.json()

    def close(self) -> None:
        for path in self.root.rglob("*"):
            if path.is_file():
                os.chmod(path, stat.S_IREAD | stat.S_IWRITE)
        self._tmp.cleanup()


def captured() -> dict:
    served = {}
    ready = World(2305)  # analogue_set; a first-held value, revised, and two newer weeks in the weekly snapshot
    fuels_snapshots.write(ready.weekly, api_snapshot(at(ready.last, 5), {
        ready.last: ready.history[ready.last] - 100, ready.last + WEEK: 120001, ready.last + 2 * WEEK: 120002}))
    served["analogues-view-ready.json"] = ready.view()
    status, body = ready.post()
    assert status == 201, (status, body)
    served["analogues-post-created.json"] = body
    status, body = ready.post()
    assert status == 200, (status, body)
    served["analogues-post-reused.json"] = body
    ready.close()

    history = W.synthetic_history(seed=8, weeks=1100)
    history[max(history) - 5 * WEEK] = None  # the target's path lacks week -5: a gap, cross-check C unavailable
    del history[sorted(history)[40]]  # a Friday the file does not list: absent, never filled
    gap = World(0, history)
    served["analogues-view-gap.json"] = gap.view()
    gap.close()

    stored = World(1100)  # isolated_parallels; a record under an earlier long history, then the current one
    assert stored.post()[0] == 201
    revised = {**stored.history, stored.last - 300 * WEEK: stored.history[stored.last - 300 * WEEK] + 900}
    write_long(stored.weekly, revised, retrieved_on="0055-12-08")
    assert stored.post()[0] == 201
    served["analogues-view-stored.json"] = stored.view()
    # The refusal names the damaged report. Corrupt the current one regardless of directory order.
    reports = served["analogues-view-stored.json"]["stored"]
    current, = (item for item in reports if item["standing"] == "current")
    record = stored.folders.records / (current["record_id"] + ".json")
    os.chmod(record, stat.S_IREAD | stat.S_IWRITE)
    record.write_bytes(record.read_bytes().replace(b'"verdict":"', b'"verdict":"x', 1))
    served["analogues-view-stored-problem.json"] = stored.view()
    status, body = stored.post()
    assert status == 409, (status, body)
    served["analogues-post-conflict.json"] = body
    stored.close()

    history = W.synthetic_history(seed=8, weeks=1100)
    last = max(history)
    history[nearest_friday(date(last.year - 3, last.month, last.day))] = None
    blocked = World(0, history)  # a reference week of the target has no value: no state, nothing compared
    served["analogues-view-not-computable.json"] = blocked.view()
    blocked.close()

    for name, weeks in (("analogues-view-no-match.json", 900), ("analogues-view-short.json", 313)):
        world = World(weeks)
        served[name] = world.view()
        world.close()
    draft = World(900, method="draft")
    served["analogues-view-draft.json"] = draft.view()
    draft.close()
    missing = World(313)
    missing.folders = V.AnaloguesFolders(missing.root / "nowhere" / "weekly", missing.folders.method,
                                         missing.folders.records)
    served["analogues-view-missing.json"] = missing.view()
    missing.close()
    return served


class Fixtures(unittest.TestCase):
    def test_frontend_fixtures(self):
        """The replies the frontend reader is tested against: captured from this producer, never hand-written."""
        served = captured()
        verdicts = {name: (reply.get("report") or {}).get("result", {}).get("verdict")
                    for name, reply in served.items()}
        self.assertEqual(verdicts["analogues-view-ready.json"], "analogue_set")
        self.assertEqual(verdicts["analogues-view-stored.json"], "isolated_parallels")
        self.assertEqual(verdicts["analogues-view-no-match.json"], "no_match")
        self.assertEqual(verdicts["analogues-view-short.json"], "history_too_short")
        self.assertEqual(verdicts["analogues-view-not-computable.json"], "target_not_computable")
        gaps = [date.fromisoformat(week) for week, _ in served["analogues-view-gap.json"]["gaps"]]
        self.assertTrue(any((b - a).days > 7 for a, b in zip(gaps, gaps[1:])))  # the absent Friday
        self.assertEqual([item["standing"] for item in served["analogues-view-stored.json"]["stored"]],
                         ["earlier", "current"])
        self.assertIsNone(served["analogues-view-stored-problem.json"]["stored"])
        self.assertFalse(served["analogues-view-gap.json"]["report"]["cross_check"]["path"]["available"])
        self.assertTrue(served["analogues-view-ready.json"]["report"]["lanes"]["held_at_time"]["revised"])
        for name, reply in served.items():
            text = json.dumps(reply, ensure_ascii=False)
            self.assertNotIn("second-order-analogues-fixtures-", text, name)
            self.assertNotIn(str(Path(tempfile.gettempdir())), text, name)
            path = FIXTURES / name
            if os.environ.get(WRITE_FIXTURES) == "1":
                path.write_bytes((json.dumps(reply, ensure_ascii=False, separators=(",", ":")) + "\n")
                                 .encode("utf-8"))
            else:
                self.assertEqual(reply, json.loads(path.read_text(encoding="utf-8")),
                                 f"{name} is stale; regenerate it with {WRITE_FIXTURES}=1 python -B -m unittest "
                                 "tests.test_analogues_frontend_fixtures")


if __name__ == "__main__":
    unittest.main()
