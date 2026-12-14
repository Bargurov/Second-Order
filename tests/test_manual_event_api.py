"""The manual event routes (manual_event_api) on a SYNTHETIC world (tests/manual_event_fakes.py): GET only, 404 for an
unknown event or version, a refused event's own problem with 500, and reads that reach no network and write nothing
under the world's folders."""
import json
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
from fastapi.testclient import TestClient  # noqa: E402
from second_order.api import create_app  # noqa: E402
import manual_event_fakes as fakes  # noqa: E402

BASE = "http://127.0.0.1:8137"
LIST = "/api/events/manual"
ONE = f"/api/events/manual/{fakes.EVENT_ID}"


def tree(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


class ManualEventApiTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.world = Path(temp.name) / "world"
        self.folders = fakes.write_event_world(self.world)
        self.server = Path(temp.name) / "server"  # the app's own folders, apart from the world

    def client(self) -> TestClient:
        r, f = self.server, self.folders
        return TestClient(create_app(r / "prepared", None, r / "drafts", r / "reviews", r / "intake", r / "attempts",
                                     triage=r / "triage", links=r / "links", market=r / "market",
                                     related_records=r / "related", enrichment_sources=r / "es",
                                     snapshot_sources=r / "snap", snapshot_index=r / "index",
                                     follow_ups_dir=r / "follow-ups", event_follow_ups_dir=r / "event-follow-ups", research_notes_dir=r / "notes",
                                     chain_records_dir=r / "chain-records", event_chain_records=r / "event-chains",
                                     inbox=f.inbox, fuels_content=f.fuels_content, fuels_snapshots=f.fuels_snapshots,
                                     fuels_weekly=f.fuels_weekly, manual_events_dir=f.events), base_url=BASE)

    def test_list_and_one_version_get_only(self):
        with self.client() as client:
            listed = client.get(LIST)
            self.assertEqual(200, listed.status_code, listed.text)
            self.assertEqual([fakes.EVENT_ID], [event["id"] for event in listed.json()["events"]])
            latest = client.get(ONE)
            self.assertEqual(200, latest.status_code, latest.text)
            self.assertEqual(("manual-event-view-0.1", 2), (latest.json()["view_version"], latest.json()["version"]))
            self.assertEqual(1, client.get(f"{ONE}?version=1").json()["version"])
            for path in (LIST, ONE, f"{ONE}?version=1"):
                for method in ("post", "put", "delete"):
                    with self.subTest(path=path, method=method):
                        self.assertEqual(405, getattr(client, method)(path).status_code)

    def test_unknown_version_404(self):
        with self.client() as client:
            for path in (f"{ONE}?version=3", f"{ONE}?version=0", "/api/events/manual/no-such-event"):
                with self.subTest(path=path):
                    reply = client.get(path)
                    self.assertEqual(404, reply.status_code)
                    self.assertEqual({"detail"}, set(reply.json()))
            index = self.folders.events / fakes.EVENT_ID / "index.json"
            data = json.loads(index.read_bytes().decode("utf-8"))
            data["versions"][1]["sha256"] = "0" * 64
            index.write_bytes((json.dumps(data, indent=1) + "\n").encode("utf-8"))
            refused = client.get(ONE)
            listed = client.get(LIST).json()
        self.assertEqual(500, refused.status_code)
        self.assertEqual({"detail": listed["refused"][0]["problem"]}, refused.json())
        self.assertEqual([], listed["events"])

    def test_reads_with_network_blocked(self):
        attempts, connect = [], socket.socket.connect

        def local_only(sock, address):  # The test client's own event loop opens a loopback pair on Windows.
            if not (isinstance(address, tuple) and address[0] in ("127.0.0.1", "::1", "localhost")):
                attempts.append(address)
                raise AssertionError("a manual event read reached for the network")
            return connect(sock, address)
        before = tree(self.world)
        with patch.object(socket.socket, "connect", local_only), \
                patch("httpx.HTTPTransport.handle_request", side_effect=AssertionError("an outside request")), \
                self.client() as client:
            replies = [client.get(path) for path in (LIST, ONE, f"{ONE}?version=1")]
        self.assertEqual([200] * 3, [reply.status_code for reply in replies])
        self.assertEqual([False] * 3, [reply.json()["provider_called"] for reply in replies])
        self.assertEqual([], attempts)
        self.assertEqual(before, tree(self.world))


if __name__ == "__main__":
    unittest.main()
