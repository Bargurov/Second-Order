"""tests/event_follow_replay.py's stage on a SYNTHETIC source tree in a temporary folder: manual_event_fakes'
event world laid out as a main folder's data/ is (data/event-inbox, data/fuels/snapshots, data/fuels/weekly), with its
event's folder as the committed content. The copies are verified by SHA-256 (a changed or missing copy refuses), the
served index holds one entry, the staged files are as described, manual_event_view.check gives the replay's results at
each stage, and the source is unchanged. StageWithVersion3AndLaterData runs every test again when the committed index
also lists a version 3 and the source holds a later figure of a series version 2 cites, as the real data does since
3 Dec 2026. Every file is SYNTHETIC."""
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import event_follow_replay as replay  # noqa: E402
import fuels_weekly_fakes  # noqa: E402
import manual_event_fakes as fakes  # noqa: E402
from second_order import (bis_snapshot, fuels_snapshots, fuels_weekly_snapshots, manual_event_view,  # noqa: E402
                          manual_events)
from second_order.data import ny_date  # noqa: E402


def _writable(function, path, _error):
    os.chmod(path, stat.S_IWRITE)  # The Inbox keeps its raw files read-only.
    function(path)


def tree(folder: Path) -> dict:
    """Every file below ``folder``: its SHA-256, size and modification time."""
    return {path.relative_to(folder).as_posix(): (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_size,
                                                  path.stat().st_mtime_ns)
            for path in sorted(folder.rglob("*")) if path.is_file()}


def digests(folder: Path) -> dict:
    return {path: entry[0] for path, entry in tree(folder).items()}


def load(path: Path) -> dict:
    return json.loads(path.read_bytes().decode("utf-8"))


def as_committed(value: dict) -> bytes:
    """As the committed event files are written: indent 1, UTF-8, LF, one final newline."""
    return (json.dumps(value, indent=1, ensure_ascii=False) + "\n").encode("utf-8")


class Stage(unittest.TestCase):
    left_out: tuple[str, ...] = ()  # Source files below data/ the replay does not copy (retrieved after v2's).

    def copied(self) -> dict:
        """The source files below data/ the replay copies, with their SHA-256."""
        return {path: digest for path, digest in digests(self.source / "data").items() if path not in self.left_out}

    def setUp(self):
        base = Path(tempfile.mkdtemp(prefix="event-follow-replay-"))
        self.addCleanup(shutil.rmtree, base, onexc=_writable)
        world = fakes.write_event_world(base / "world")
        self.source = base / "main"
        shutil.copytree(world.inbox, self.source / "data" / "event-inbox")
        for folder, name in ((world.fuels_snapshots, "snapshots"), (world.fuels_weekly, "weekly")):
            (self.source / "data" / "fuels" / name).mkdir(parents=True)
            for path in folder.glob("*.json"):
                shutil.copy2(path, self.source / "data" / "fuels" / name / path.name)
        self.content = world.events / fakes.EVENT_ID
        self.root = base / "root"
        self.root.mkdir()
        self.before = tree(self.source)
        self.event = self.root / "content" / "events" / replay.EVENT
        self.staged = self.root / replay.STAGED

    def stage(self) -> dict:
        return replay.stage(self.source, self.root, self.content)

    def move(self, *names: str) -> None:
        """Move staged files in as the replay does: a version file before the index that names it."""
        for name in names:
            folder, file = name.rsplit("/", 1)
            target = {"v2": self.event, "v3": self.event, "same-data/fuels-snapshots": self.root / replay.SNAPSHOTS,
                      "same-data/fuels-weekly": self.root / replay.WEEKLY,
                      "uncited/fuels-snapshots": self.root / replay.SNAPSHOTS,
                      "uncited/fuels-weekly": self.root / replay.WEEKLY}[folder]
            os.replace(self.staged / folder / file, target / file)

    def test_every_copy_has_its_source_sha256_and_the_source_is_unchanged(self):
        record = self.stage()
        source = self.copied()
        self.assertEqual(digests(self.root / "data"), source)
        self.assertGreater(len(source), 5)
        self.assertEqual(record["copies"], [{"path": f"data/{path}", "sha256": digest,
                                             "bytes": (self.source / "data" / path).stat().st_size}
                                            for path, digest in sorted(source.items())])
        self.assertEqual([one["path"] for one in record["left_out"]], [f"data/{path}" for path in self.left_out])
        self.assertEqual(load(self.root / replay.STAGE_FILE), record)
        self.assertEqual(tree(self.source), self.before)

    def test_the_copies_hold_the_snapshots_retrieved_up_to_version_2s_newest(self):
        record = self.stage()
        v2 = load(self.content / "v2.json")
        cited = {(entry["kind"], entry["snapshot"]) for entry in v2["measured"]}
        newest = max(datetime.fromisoformat(load(self.source / (replay.SNAPSHOTS if kind == "price" else replay.WEEKLY)
                                                 / f"{snapshot}.json")["retrieved_at"]) for kind, snapshot in cited)
        self.assertEqual(record["as_of"], newest.isoformat())
        for folder in (replay.SNAPSHOTS, replay.WEEKLY):
            for path in (self.root / folder).glob("*.json"):
                self.assertLessEqual(datetime.fromisoformat(load(path)["retrieved_at"]), newest, path.name)
        self.assertEqual(tree(self.source), self.before)

    def test_a_changed_copy_refuses_and_nothing_is_staged(self):
        copy = replay._copy
        weekly = next(path.name for path in sorted((self.source / replay.WEEKLY).glob("*.json"))
                      if f"fuels/weekly/{path.name}" not in self.left_out)

        def changed(origin: Path, target: Path) -> None:
            copy(origin, target)
            if target.name == weekly:
                target.write_bytes(target.read_bytes() + b" ")

        with mock.patch.object(replay, "_copy", changed):
            with self.assertRaisesRegex(replay.ReplayRefused, "does not have its source's SHA-256"):
                self.stage()
        self.assertFalse((self.root / "content").exists())
        self.assertFalse((self.root / replay.STAGED).exists())
        self.assertFalse((self.root / replay.STAGE_FILE).exists())
        self.assertEqual(tree(self.source), self.before)

    def test_verify_refuses_a_copy_changed_or_missing_after_staging(self):
        as_of = datetime.fromisoformat(self.stage()["as_of"])
        self.assertEqual(len(replay.verify(self.source, self.root, as_of)), len(self.copied()))
        archive = sorted((self.root / replay.INBOX / "archive").rglob("*.json"))[0]
        archive.chmod(archive.stat().st_mode | stat.S_IWUSR)
        archive.write_bytes(archive.read_bytes() + b"\n")
        with self.assertRaisesRegex(replay.ReplayRefused, "does not have its source's SHA-256"):
            replay.verify(self.source, self.root, as_of)
        archive.unlink()
        with self.assertRaisesRegex(replay.ReplayRefused, "was not copied"):
            replay.verify(self.source, self.root, as_of)
        self.assertEqual(tree(self.source), self.before)

    def test_the_served_event_is_version_1_with_an_index_of_one_entry(self):
        self.stage()
        committed = load(self.content / "index.json")
        index = load(self.event / "index.json")
        self.assertEqual(index, {**committed, "versions": committed["versions"][:1]})
        self.assertEqual(len(index["versions"]), 1)
        self.assertEqual((self.event / "v1.json").read_bytes(), (self.content / "v1.json").read_bytes())
        self.assertEqual(sorted(path.name for path in self.event.iterdir()), ["index.json", "v1.json"])
        events, refused = manual_events.load_events(self.root / "content" / "events")
        self.assertEqual((refused, [len(event["versions"]) for event in events]), ({}, [1]))

    def test_the_staged_files_are_version_2_an_identical_refresh_version_3_and_uncited_series(self):
        record = self.stage()
        v2 = load(self.content / "v2.json")
        price = {entry["snapshot"] for entry in v2["measured"] if entry["kind"] == "price"}.pop()
        weekly = {entry["snapshot"] for entry in v2["measured"] if entry["kind"] == "weekly"}.pop()
        again = {kind: record["same_data"][kind]["again"] for kind in ("price", "weekly")}
        uncited = {kind: record["uncited"][kind]["again"] for kind in ("price", "weekly")}
        self.assertEqual(sorted(record["staged"]), sorted([
            "v2/index.json", "v2/v2.json", f"same-data/fuels-snapshots/{again['price']}.json",
            f"same-data/fuels-weekly/{again['weekly']}.json", "v3/index.json", "v3/v3.json",
            f"uncited/fuels-snapshots/{uncited['price']}.json", f"uncited/fuels-weekly/{uncited['weekly']}.json"]))
        committed = load(self.content / "index.json")
        # Version 2: its file byte-identical to the committed one, and the committed index with versions 1 and 2 only,
        # written as the committed files are (byte-identical to it while it lists those two).
        self.assertEqual((self.staged / "v2" / "v2.json").read_bytes(), (self.content / "v2.json").read_bytes())
        self.assertEqual((self.staged / "v2" / "index.json").read_bytes(),
                         as_committed({**committed, "versions": committed["versions"][:2]}))
        kinds = (("price", price, "fuels-snapshots", replay.SNAPSHOTS, fuels_snapshots.load_all),
                 ("weekly", weekly, "fuels-weekly", replay.WEEKLY, fuels_weekly_snapshots.load_weekly))
        # The uncited stage: each payload written again two days later, one series v2 does not cite with one observation
        # more (WTI the next weekday, crude oil input the next week, its last value repeated), nothing else changed.
        for kind, cited, folder, stored, reader in kinds:
            loaded = reader(self.staged / "uncited" / folder)
            self.assertEqual(loaded["state"], "verified", loaded["problem"])
            [written] = loaded["snapshots"]
            series = replay.UNCITED[kind]
            self.assertNotIn(series, {entry["series"] for entry in v2["measured"]})
            original = load(self.source / stored / f"{cited}.json")
            rows = original["series"][series]["observations"]
            added = [{"price": "2026-11-12", "weekly": "2026-11-13"}[kind], rows[-1][1]]
            later = datetime.fromisoformat(original["retrieved_at"]) + timedelta(days=2)
            original["series"][series]["observations"] = rows + [added]
            self.assertEqual({key: value for key, value in written.items() if key != "snapshot_id"},
                             {**original, "retrieved_at": later.isoformat(), "retrieved_on": ny_date(later).isoformat()})
            self.assertEqual(record["uncited"][kind], {"series": series, "cited": cited, "again": uncited[kind],
                                                       "retrieved_at": [load(self.source / stored / f"{cited}.json")
                                                                        ["retrieved_at"], later.isoformat()],
                                                       "added": {series: added}})
        # The identical refresh: each payload written again one day later, new ids and the same observations.
        for kind, cited, folder, stored, reader in kinds:
            loaded = reader(self.staged / "same-data" / folder)
            self.assertEqual(loaded["state"], "verified", loaded["problem"])
            [written] = loaded["snapshots"]
            self.assertEqual((written["snapshot_id"], record["same_data"][kind]["cited"]), (again[kind], cited))
            self.assertNotEqual(again[kind], cited)
            original = load(self.source / stored / f"{cited}.json")
            later = datetime.fromisoformat(original["retrieved_at"]) + timedelta(days=1)
            self.assertEqual({key: value for key, value in written.items() if key != "snapshot_id"},
                             {**original, "retrieved_at": later.isoformat(),
                              "retrieved_on": ny_date(later).isoformat()})
            self.assertEqual(written["series"], original["series"])
        # Version 3: version 2 citing those two snapshots at the same series and dates, after versions 1 and 2.
        v3 = load(self.staged / "v3" / "v3.json")
        moved = {price: again["price"], weekly: again["weekly"]}
        self.assertEqual(v3, {**v2, "version": 3, "previous_version": 2, "measured": [
            {**entry, "snapshot": moved[entry["snapshot"]]} for entry in v2["measured"]]})
        index = load(self.staged / "v3" / "index.json")
        self.assertEqual(len(index["versions"]), 3)
        self.assertEqual(index["versions"][:2], committed["versions"][:2])
        self.assertEqual(index["versions"][2], {"version": 3, "file": "v3.json",
                                                "sha256": bis_snapshot.sha256(bis_snapshot.canonical(v3)),
                                                "published_on": record["v3"]["published_on"], "reviewed_on": None})
        self.assertEqual(tree(self.source), self.before)

    def test_check_at_each_stage_gives_the_replays_results(self):
        record = self.stage()
        self.assertTrue(record["check"]["complete"], record["check"]["refusals"])
        self.assertEqual([version["changes"] for version in record["check"]["versions"]], [[]])
        self.move("v2/v2.json", "v2/index.json")
        after_v2 = replay.check(self.root)
        self.assertTrue(after_v2["complete"], after_v2["refusals"])
        self.assertEqual([[change["reason"] for change in version["changes"]] for version in after_v2["versions"]],
                         [[], ["new_observation"]])
        again = {kind: record["same_data"][kind]["again"] for kind in ("price", "weekly")}
        self.move(f"same-data/fuels-snapshots/{again['price']}.json", f"same-data/fuels-weekly/{again['weekly']}.json")
        self.assertEqual(replay.check(self.root), after_v2)  # Retrieving again changes no version.
        self.move("v3/v3.json", "v3/index.json")
        after_v3 = replay.check(self.root)
        self.assertTrue(after_v3["complete"], after_v3["refusals"])
        self.assertEqual([version["changes"] for version in after_v3["versions"]],
                         [version["changes"] for version in after_v2["versions"]] + [[]])
        folders = replay.folders(self.root)
        shown = (manual_event_view.view(folders, replay.EVENT), manual_event_view.summaries(folders)["events"])
        uncited = {kind: record["uncited"][kind]["again"] for kind in ("price", "weekly")}
        self.move(f"uncited/fuels-snapshots/{uncited['price']}.json", f"uncited/fuels-weekly/{uncited['weekly']}.json")
        newest = fuels_snapshots.load_all(self.root / replay.SNAPSHOTS)["snapshots"][-1]["snapshot_id"]
        self.assertEqual(newest, uncited["price"])  # WTI a day later is the newest price snapshot held
        self.assertEqual(replay.check(self.root), after_v3)  # A series v2 does not cite changes no version.
        self.assertEqual((manual_event_view.view(folders, replay.EVENT), manual_event_view.summaries(folders)["events"]),
                         shown)
        self.assertEqual(shown[0]["newer_held"], [])
        self.assertEqual(tree(self.source), self.before)

    def test_the_uncited_stage_refuses_a_cited_or_missing_series(self):
        content = self.root.parent / "content-citing-wti"
        shutil.copytree(self.content, content)
        v2 = load(content / "v2.json")
        v2["measured"].append({**v2["measured"][0], "series": replay.UNCITED["price"]})
        (content / "v2.json").write_bytes((json.dumps(v2, indent=1) + "\n").encode("utf-8"))
        with self.assertRaisesRegex(replay.ReplayRefused, "version 2 cites RWTC"):
            replay.stage(self.source, self.root, content)
        stored = next((self.source / replay.SNAPSHOTS).glob("*.json"))
        with self.assertRaisesRegex(replay.ReplayRefused, "stores no observations of NO_SUCH_SERIES"):
            replay.written_again(stored, self.root / "elsewhere", timedelta(days=2), ("NO_SUCH_SERIES",))
        self.assertFalse((self.root / "elsewhere").exists())
        self.assertEqual(tree(self.source), self.before)

    def test_refusals_write_nothing(self):
        inside = self.source / "replay-root"
        with self.assertRaisesRegex(replay.ReplayRefused, "outside the source"):
            replay.stage(self.source, inside, self.content)
        self.assertFalse(inside.exists())
        bare = self.root.parent / "bare"
        (bare / "data" / "event-inbox").mkdir(parents=True)
        with self.assertRaisesRegex(replay.ReplayRefused, "holds no data/fuels/snapshots, data/fuels/weekly"):
            replay.stage(bare, self.root, self.content)
        self.assertEqual(list(self.root.iterdir()), [])
        self.stage()
        with self.assertRaisesRegex(replay.ReplayRefused, "already staged"):
            self.stage()
        self.assertEqual(tree(self.source), self.before)

    def test_a_committed_index_without_versions_1_and_2_refuses_and_nothing_is_staged(self):
        content = self.root.parent / "content-version-1-only"
        shutil.copytree(self.content, content)
        index = load(content / "index.json")
        (content / "index.json").write_bytes(as_committed({**index, "versions": index["versions"][:1]}))
        with self.assertRaisesRegex(replay.ReplayRefused, "does not list versions 1 and 2"):
            replay.stage(self.source, self.root, content)
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertEqual(tree(self.source), self.before)

    def test_a_snapshot_that_does_not_say_when_it_was_retrieved_refuses_and_nothing_is_staged(self):
        stray = self.source / replay.WEEKLY / f"{'0' * 64}.json"
        stray.write_bytes(b'{"snapshot_version": "fuels-weekly-snapshot-0.1"}\n')
        with self.assertRaisesRegex(replay.ReplayRefused, f"{stray.name} does not say when it was retrieved"):
            self.stage()
        self.assertEqual(list(self.root.iterdir()), [])


class StageWithVersion3AndLaterData(Stage):
    """Every test above again, with the committed index also listing a version 3 (version 2 with WDISTUS1 cited at the
    week ending 27 Nov 2026) and the source holding that later figure: a fuels-weekly-snapshot-0.3 of WDISTUS1 read from
    a history file on 3 Dec 2026, through the week ending 27 Nov, retrieved after every snapshot version 2 cites. The
    replay of version 1 to version 2 is as it was: the indexes it serves hold the versions each stage needs, and the
    later file is left out of the copies, so it changes no check and raises no "Newer data is held"."""
    LATER = datetime(2026, 12, 3, 18, 10, 50, tzinfo=timezone.utc)

    def setUp(self):
        super().setUp()
        weekly = self.source / replay.WEEKLY
        [cited] = [load(path) for path in weekly.glob("*.json")]
        rows = [(date.fromisoformat(day), value) for day, value in cited["series"]["WDISTUS1"]["observations"]]
        last = int(float(rows[-1][1]))
        rows += [(rows[-1][0] + timedelta(weeks=weeks), str(last + 1000 * weeks)) for weeks in (1, 2, 3)]
        self.assertEqual(rows[-1][0], date(2026, 11, 27))
        self.later = fuels_weekly_fakes.write_history_snapshot(weekly, self.LATER, rows, "WDISTUS1",
                                                               release="12/2/2026")
        shutil.rmtree(self.source / "data" / "fuels" / "weekly-files")  # Its kept copy: not a file the replay reads.
        self.left_out = (f"fuels/weekly/{self.later}.json",)
        v2 = load(self.content / "v2.json")
        v3 = {**v2, "version": 3, "previous_version": 2, "measured": [
            {**entry, "snapshot": self.later, "observed": "2026-11-27"} if entry["series"] == "WDISTUS1" else entry
            for entry in v2["measured"]]}
        manual_events.check_version(v3, fakes.EVENT_ID, 3, "v3.json")
        (self.content / "v3.json").write_bytes(as_committed(v3))
        index = load(self.content / "index.json")
        (self.content / "index.json").write_bytes(as_committed({**index, "versions": [*index["versions"], {
            "version": 3, "file": "v3.json", "sha256": bis_snapshot.sha256(bis_snapshot.canonical(v3)),
            "published_on": "2026-12-03", "reviewed_on": None}]}))
        self.before = tree(self.source)

    def test_the_later_figure_is_left_out_recorded_and_not_served(self):
        record = self.stage()
        later = self.source / replay.WEEKLY / f"{self.later}.json"
        self.assertEqual(record["left_out"], [{"path": f"data/{self.left_out[0]}",
                                               "sha256": hashlib.sha256(later.read_bytes()).hexdigest(),
                                               "bytes": later.stat().st_size, "retrieved_at": self.LATER.isoformat()}])
        self.assertFalse((self.root / replay.WEEKLY / later.name).exists())
        self.assertNotIn(self.later, json.dumps(record["staged"]))
        self.assertEqual(sorted(path.name for path in self.event.iterdir()), ["index.json", "v1.json"])
        # The staged version 3 is the replay's identical refresh, never the committed one.
        self.assertNotEqual(load(self.staged / "v3" / "v3.json"), load(self.content / "v3.json"))
        self.assertEqual(tree(self.source), self.before)


if __name__ == "__main__":
    unittest.main()
