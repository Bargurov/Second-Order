"""The manual fuels event record: strict loading, refusals naming their place, the index and the review.

Every world here is SYNTHETIC and built in a temporary folder (tests/manual_event_fakes.py).
"""
import contextlib
import copy
import io
import json
import unittest.mock
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
from second_order import __main__ as cli, bis_snapshot, event_links, inbox_archive, manual_events  # noqa: E402
import manual_event_fakes as fakes  # noqa: E402


class ManualEventTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folders = fakes.write_event_world(Path(self.temp.name) / "world")

    def record(self, number: int) -> dict:
        path = self.folders.events / fakes.EVENT_ID / f"v{number}.json"
        return json.loads(path.read_bytes().decode("utf-8"))

    def refused_with(self, number: int, edit) -> str:
        """Edit version `number` of a fresh copy of the record, write it back and return the refusal message."""
        record = copy.deepcopy(self.record(number))
        edit(record)
        fakes.write_event_version(self.folders, fakes.EVENT_ID, number, record)
        events, refused = manual_events.load_events(self.folders.events)
        self.assertEqual([], events)
        return refused[fakes.EVENT_ID]

    def test_loads_both_versions_in_order(self):
        events, refused = manual_events.load_events(self.folders.events)
        self.assertEqual({}, refused)
        self.assertEqual([fakes.EVENT_ID], [event["id"] for event in events])
        versions = events[0]["versions"]
        self.assertEqual([1, 2], [version["version"] for version in versions])
        self.assertEqual(["v1.json", "v2.json"], [version["file"] for version in versions])
        self.assertEqual([None, None], [version["reviewed_on"] for version in versions])
        self.assertEqual(self.record(2), versions[1]["record"])
        self.assertEqual(bis_snapshot.sha256(bis_snapshot.canonical(self.record(1))), versions[0]["sha256"])

    def test_index_sha_mismatch_refuses_that_event_only(self):
        other = copy.deepcopy(self.record(1))
        other["id"] = "second-event"
        fakes.write_event_version(self.folders, "second-event", 1, other)
        index = self.folders.events / fakes.EVENT_ID / "index.json"
        data = json.loads(index.read_bytes().decode("utf-8"))
        data["versions"][1]["sha256"] = "0" * 64
        index.write_bytes((json.dumps(data, indent=1) + "\n").encode("utf-8"))
        events, refused = manual_events.load_events(self.folders.events)
        self.assertEqual(["second-event"], [event["id"] for event in events])
        self.assertEqual([fakes.EVENT_ID], list(refused))
        self.assertIn("does not match the SHA-256 its index records", refused[fakes.EVENT_ID])

    def test_unknown_key_refused_naming_place(self):
        message = self.refused_with(2, lambda record: record["reported"][0].update(extra="x"))
        self.assertIn("v2.json: reported[0]", message)

    def test_typed_figure_in_explanation_refused(self):
        message = self.refused_with(1, lambda record: record["explanations"][0].update(
            text="Distillate output rose 12 percent"))
        self.assertIn("explanations[0].text", message)
        self.assertIn("numbers belong to code", message)

    def test_year_and_321_allowed(self):
        def edit(record):
            record["explanations"][0]["text"] = "Output in 2026 may reflect the 3-2-1 crack ratio"
            record["not_measured"][0]["why"] = "Refused in 2026"
        record = copy.deepcopy(self.record(1))
        edit(record)
        fakes.write_event_version(self.folders, fakes.EVENT_ID, 1, record)
        events, refused = manual_events.load_events(self.folders.events)
        self.assertEqual({}, refused)
        self.assertEqual(2, len(events[0]["versions"]))

    def test_member_ref_must_be_inbox_id(self):
        def edit(record):
            record["reported"][0]["member"] = "fred:abc"
        self.assertIn("reported[0].member", self.refused_with(1, edit))
        record = self.record(1)
        record["members"][0]["ref"] = "eia-todayinenergy:" + "a" * 20
        fakes.write_event_version(self.folders, fakes.EVENT_ID, 1, record)
        _, refused = manual_events.load_events(self.folders.events)
        self.assertIn("members[0].ref", refused[fakes.EVENT_ID])

    def test_measured_needs_series_snapshot_and_day(self):
        for key, bad, place in (("observed", "2026-11-3", "observed"), ("observed", "2026-02-30", "observed"),
                                ("snapshot", "9c94687f", "snapshot"), ("series", "diesel", "series")):
            with self.subTest(key=key, bad=bad):
                message = self.refused_with(2, lambda record: record["measured"][0].update({key: bad}))
                self.assertIn(f"v2.json: measured[0].{place}", message)
        message = self.refused_with(2, lambda record: record["measured"][0].pop("snapshot"))
        self.assertIn("v2.json: measured[0]", message)

    def test_before_after_must_be_null(self):
        message = self.refused_with(1, lambda record: record["links"].update(before_after={"anchor": "x"}))
        self.assertIn("links.before_after", message)

    def test_anchor_must_be_a_core_member(self):
        background = self.record(1)["members"][2]["ref"]
        message = self.refused_with(1, lambda record: record["anchor"].update(member=background))
        self.assertIn("anchor.member", message)
        self.assertIn("core member", message)

    def test_review_in_index_changes_no_version(self):
        folder = self.folders.events / fakes.EVENT_ID
        before = {name: (folder / name).read_bytes() for name in ("v1.json", "v2.json")}
        index = json.loads((folder / "index.json").read_bytes().decode("utf-8"))
        index["versions"][1]["reviewed_on"] = "2026-11-20"
        (folder / "index.json").write_bytes((json.dumps(index, indent=1) + "\n").encode("utf-8"))
        events, refused = manual_events.load_events(self.folders.events)
        self.assertEqual({}, refused)
        self.assertEqual("2026-11-20", events[0]["versions"][1]["reviewed_on"])
        self.assertEqual(before, {name: (folder / name).read_bytes() for name in before})

    def test_a_missing_folder_has_no_events(self):
        self.assertEqual(([], {}), manual_events.load_events(Path(self.temp.name) / "nowhere"))

    def test_the_command_verifies_every_version_and_exits_one_when_refused(self):
        def run(event: str) -> tuple[int, dict]:
            out = io.StringIO()
            argv = ["events", "check", event, "--events", str(self.folders.events), "--inbox", str(self.folders.inbox),
                    "--snapshots", str(self.folders.fuels_snapshots),
                    "--weekly-snapshots", str(self.folders.fuels_weekly)]
            with contextlib.redirect_stdout(out), unittest.mock.patch.object(sys, "argv", ["second_order", *argv]):
                code = cli.main()
            return code, json.loads(out.getvalue())
        code, result = run(fakes.EVENT_ID)
        self.assertEqual((0, True, []), (code, result["complete"], result["refusals"]))
        self.assertEqual([1, 2], [version["version"] for version in result["versions"]])
        code, result = run("no-such-event")
        self.assertEqual((1, False), (code, result["complete"]))
        self.assertEqual(1, len(result["refusals"]))

    def test_the_fake_world_is_readable_the_way_task_two_reads_members(self):
        events, _ = manual_events.load_events(self.folders.events)
        for member in events[0]["versions"][1]["record"]["members"]:
            item, location, versions, numbered = event_links.held_versions(self.folders.inbox,
                                                                           member["ref"].removeprefix("inbox:"))
            self.assertEqual("current", location)
            self.assertEqual(member["content_sha256"], inbox_archive.content_sha256(item))
            self.assertEqual("ok", numbered["state"])

    def test_repin_appends_a_version_with_its_own_sha(self):
        member = self.record(1)["members"][0]
        entry = member["ref"].removeprefix("inbox:")
        sha = fakes.repin_member(self.folders, entry, excerpt="SYNTHETIC excerpt, spaced  differently.")
        _, _, versions, numbered = event_links.held_versions(self.folders.inbox, entry)
        self.assertEqual("ok", numbered["state"])
        self.assertEqual([member["content_sha256"], sha], [version["content_sha256"] for version in versions])
        self.assertNotEqual(member["content_sha256"], sha)

    def test_members_not_held_leaves_the_event_loading(self):
        folders = fakes.write_event_world(Path(self.temp.name) / "bare", members_held=False, v2=False)
        events, refused = manual_events.load_events(folders.events)
        self.assertEqual({}, refused)
        self.assertEqual(1, len(events[0]["versions"]))
        member = events[0]["versions"][0]["record"]["members"][0]
        self.assertIsNone(event_links.held_versions(folders.inbox, member["ref"].removeprefix("inbox:"))[0])


if __name__ == "__main__":
    unittest.main()
