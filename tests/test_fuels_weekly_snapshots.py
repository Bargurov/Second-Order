"""The weekly snapshot reader and its folder: local files only, apart from the network."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from second_order import fuels_snapshots, fuels_weekly_snapshots
import fuels_fakes
import fuels_weekly_fakes

ROOT = Path(__file__).resolve().parent.parent


class FuelsWeeklySnapshotsTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def test_importing_the_reader_loads_no_network_module(self):
        code = ("import sys, second_order.fuels_weekly_snapshots; "
                "print([m for m in ('second_order.fuels_eia', 'second_order.fuels_weekly_eia', 'httpx', "
                "'second_order.fred', 'second_order.fuels_weekly_file', 'xlrd') if m in sys.modules])")
        done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.stdout.strip(), "[]", done.stderr)

    def test_the_weekly_folder_is_the_sibling_of_the_price_snapshots(self):
        self.assertEqual(fuels_weekly_snapshots.weekly_folder(self.root / "data" / "fuels" / "snapshots"),
                         self.root / "data" / "fuels" / "weekly")
        self.assertEqual(fuels_weekly_snapshots.WEEKLY_DIR_NAME, "weekly")
        self.assertEqual(fuels_weekly_snapshots.SNAPSHOT_VERSION, "fuels-weekly-snapshot-0.1")

    def test_a_missing_folder_gives_the_weekly_words(self):
        result = fuels_weekly_snapshots.load_weekly(self.root / "none")
        self.assertEqual((result["state"], result["snapshots"]), ("missing", []))
        self.assertEqual(result["problem"], fuels_weekly_snapshots.WEEKLY_MISSING)
        self.assertEqual(fuels_weekly_snapshots.WEEKLY_MISSING,
                         "No weekly snapshot on this machine. Run: python -m second_order fuels refresh")

    def test_a_written_snapshot_reads_back_verified(self):
        snapshot_id = fuels_weekly_fakes.write_weekly_snapshot(self.root / "weekly")
        result = fuels_weekly_snapshots.load_weekly(self.root / "weekly")
        self.assertEqual(result["state"], "verified")
        self.assertEqual([s["snapshot_id"] for s in result["snapshots"]], [snapshot_id])

    def test_an_edited_file_does_not_verify_and_withholds_every_weekly_figure(self):
        folder = self.root / "weekly"
        snapshot_id = fuels_weekly_fakes.write_weekly_snapshot(folder)
        path = folder / f"{snapshot_id}.json"
        path.write_bytes(path.read_bytes().replace(b"WGIRIUS2", b"WGIRIUS3", 1))
        result = fuels_weekly_snapshots.load_weekly(folder)
        self.assertEqual((result["state"], result["snapshots"]), ("changed", []))
        self.assertEqual(result["problem"], f"Weekly snapshot {snapshot_id[:12]} no longer matches its hash; "
                                            "every weekly figure is withheld.")

    def test_a_price_snapshot_in_the_weekly_folder_is_refused(self):
        folder = self.root / "weekly"
        price_id = fuels_fakes.write_snapshot(folder)
        result = fuels_weekly_snapshots.load_weekly(folder)
        self.assertEqual((result["state"], result["snapshots"]), ("changed", []))
        self.assertEqual(result["problem"], f"Weekly snapshot {price_id[:12]} is not a snapshot of the expected "
                                            "version; every weekly figure is withheld.")


def one_series(base: dict, series_id: str, retrieved_at: str) -> dict:
    """A one-series payload (fuels-weekly-snapshot-0.2) made from a full one: only `series_id`, and its list."""
    payload = {key: value for key, value in base.items() if key != "snapshot_id"}
    return {**payload, "snapshot_version": "fuels-weekly-snapshot-0.2", "retrieved_at": retrieved_at,
            "series": {series_id: payload["series"][series_id]}, "series_requested": [series_id]}


class OneSeriesFiles(unittest.TestCase):
    """A file written by `fuels refresh --weekly-only --series ID` speaks only for the series it requested."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.folder = Path(self._tmp.name) / "weekly"
        self.full_id = fuels_weekly_fakes.write_weekly_snapshot(self.folder)  # retrieved 2026-11-16 15:00 UTC
        self.base = fuels_weekly_snapshots.load_weekly(self.folder)["snapshots"][0]

    def write(self, payload: dict, folder: Path | None = None) -> str:
        return fuels_snapshots.write(self.folder if folder is None else folder, payload)[0]

    def loaded(self, folder: Path | None = None) -> list[dict]:
        result = fuels_weekly_snapshots.load_weekly(self.folder if folder is None else folder)
        self.assertEqual(result["state"], "verified", result["problem"])
        return result["snapshots"]

    def test_a_one_series_file_reads_back_verified(self):
        one_id = self.write(one_series(self.base, "WDISTUS1", "2026-11-19T15:00:00+00:00"))
        self.assertEqual([s["snapshot_id"] for s in self.loaded()], [self.full_id, one_id])
        self.assertEqual(fuels_weekly_snapshots.SERIES_SNAPSHOT_VERSION, "fuels-weekly-snapshot-0.2")

    def test_a_malformed_series_list_withholds_every_weekly_figure(self):
        good = one_series(self.base, "WDISTUS1", "2026-11-19T15:00:00+00:00")
        cases = {"absent": None, "empty": [], "repeated": ["WDISTUS1", "WDISTUS1"], "another series": ["WGTSTUS1"],
                 "not a list": "WDISTUS1"}
        for name, listed in cases.items():
            with self.subTest(name):
                folder = Path(self._tmp.name) / name
                payload = {k: v for k, v in good.items() if k != "series_requested"}
                if listed is not None:
                    payload["series_requested"] = listed
                one_id = self.write(payload, folder)
                result = fuels_weekly_snapshots.load_weekly(folder)
                self.assertEqual((result["state"], result["snapshots"]), ("changed", []))
                self.assertEqual(result["problem"], f"Weekly snapshot {one_id[:12]} does not say which series it "
                                                    "holds; every weekly figure is withheld.")

    def test_requested_is_every_series_for_a_full_file_and_the_list_for_a_one_series_file(self):
        self.write(one_series(self.base, "WDISTUS1", "2026-11-19T15:00:00+00:00"))
        full, one = self.loaded()
        self.assertIsNone(fuels_weekly_snapshots.requested(full))
        self.assertEqual(fuels_weekly_snapshots.requested(one), frozenset({"WDISTUS1"}))

    def test_newest_for_takes_the_newest_file_that_requested_the_series(self):
        newest_for = fuels_weekly_snapshots.newest_for
        one_id = self.write(one_series(self.base, "WDISTUS1", "2026-11-19T15:00:00+00:00"))
        snapshots = self.loaded()
        self.assertEqual(newest_for(snapshots, "WDISTUS1")["snapshot_id"], one_id)
        self.assertEqual(newest_for(snapshots, "WGTSTUS1")["snapshot_id"], self.full_id)
        later = {k: v for k, v in self.base.items() if k != "snapshot_id"} | {"retrieved_at": "2026-11-20T15:00:00+00:00"}
        later_id = self.write(later)
        snapshots = self.loaded()
        self.assertEqual(newest_for(snapshots, "WDISTUS1")["snapshot_id"], later_id)
        self.assertEqual(newest_for(snapshots, "WGTSTUS1")["snapshot_id"], later_id)
        alone = Path(self._tmp.name) / "alone"
        self.write(one_series(self.base, "WDISTUS1", "2026-11-19T15:00:00+00:00"), alone)
        self.assertIsNone(newest_for(self.loaded(alone), "WGTSTUS1"))
        self.assertIsNone(newest_for([], "WDISTUS1"))

    def test_an_eleven_series_refresh_does_not_supersede_an_earlier_flow(self):
        # The two historical weekly source records differ only in two descriptions. A full
        # snapshot still speaks for any missing original entry, but never for a later addition.
        for digest in ("dd21ffbf25c6c11a422dce4ef2b398f6cbcffc30e47f45f3b7158c107d383a24",
                       "ffecce8412139a9b24c3eb74f8564f2b3703dece11d41641d5ce4e91ea58caad"):
            with self.subTest(digest=digest):
                folder = self.folder / digest
                earlier = self.write(one_series(self.base, "WDIIMUS2", "2026-11-17T15:00:00+00:00"), folder)
                payload = {k: v for k, v in self.base.items() if k != "snapshot_id"}
                absent = {"WDIRPUS2", "WDIIMUS2", "WDIEXUS2", "WDIUPUS2", "WGTSTUS1"}
                payload.update(retrieved_at="2026-11-20T15:00:00+00:00", sources_sha256=digest,
                               series={k: v for k, v in payload["series"].items() if k not in absent})
                later = self.write(payload, folder)
                snapshots = self.loaded(folder)
                self.assertEqual(fuels_weekly_snapshots.newest_for(snapshots, "WDIIMUS2")["snapshot_id"], earlier)
                self.assertEqual(fuels_weekly_snapshots.newest_for(snapshots, "WGTSTUS1")["snapshot_id"], later)

    def test_an_older_one_series_file_does_not_override_a_newer_full_file(self):
        self.write(one_series(self.base, "WDISTUS1", "2026-11-10T15:00:00+00:00"))
        snapshots = self.loaded()
        self.assertEqual(fuels_weekly_snapshots.newest_for(snapshots, "WDISTUS1")["snapshot_id"], self.full_id)

    def test_the_no_file_sentence(self):
        self.assertEqual(fuels_weekly_snapshots.NO_FILE_FOR_SERIES,
                         "No weekly snapshot on this machine holds this series. Run: python -m second_order fuels "
                         "refresh")


class HistoryFiles(unittest.TestCase):
    """A file written by `fuels refresh --weekly-only --series ID --history-file` (fuels-weekly-snapshot-0.3)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.folder = Path(self._tmp.name) / "weekly"
        self.full_id = fuels_weekly_fakes.write_weekly_snapshot(self.folder)  # retrieved 2026-11-16 15:00 UTC
        rows = fuels_weekly_fakes.weekly_datasets()["WDISTUS1"]
        self.history_id = fuels_weekly_fakes.write_history_snapshot(self.folder, fuels_weekly_fakes.SERIES_RETRIEVED,
                                                                    rows)

    def loaded(self, folder: Path | None = None) -> dict:
        return fuels_weekly_snapshots.load_weekly(self.folder if folder is None else folder)

    def history(self) -> dict:
        return next(s for s in self.loaded()["snapshots"] if s["snapshot_id"] == self.history_id)

    def test_a_history_file_reads_back_verified(self):
        result = self.loaded()
        self.assertEqual(result["state"], "verified", result["problem"])
        self.assertEqual([s["snapshot_id"] for s in result["snapshots"]], [self.full_id, self.history_id])
        self.assertEqual(fuels_weekly_snapshots.HISTORY_FILE_VERSION, "fuels-weekly-snapshot-0.3")
        self.assertEqual(fuels_weekly_snapshots.requested(self.history()), frozenset({"WDISTUS1"}))

    def test_a_malformed_source_file_withholds_every_weekly_figure(self):
        good = {key: value for key, value in self.history().items() if key != "snapshot_id"}
        block = good["source_file"]
        self.assertEqual(block["copy"], f"weekly-files/{block['sha256']}.xls")
        cases = {"no block": None,
                 "a URL of another series": {**block, "url": block["url"].replace("WDISTUS1", "WGTSTUS1")},
                 "a sha256 that is not hex": {**block, "sha256": "Z" * 64, "copy": f"weekly-files/{'Z' * 64}.xls"},
                 "a copy of another file": {**block, "copy": f"weekly-files/{'0' * 64}.xls"},
                 "no bytes": {**block, "bytes": 0},
                 "a release date that is not a day": {**block, "release_date": "12/2/2026"},
                 "a long Last-Modified": {**block, "last_modified": "x" * 101},
                 "another key": {**block, "etag": "SYNTHETIC"}}
        sentence = "Weekly snapshot {} does not say which file it was read from; every weekly figure is withheld."
        for name, changed in cases.items():
            with self.subTest(name):
                folder = Path(self._tmp.name) / name
                payload = {k: v for k, v in good.items() if k != "source_file"}
                if changed is not None:
                    payload["source_file"] = changed
                bad_id = fuels_snapshots.write(folder, payload)[0]
                result = fuels_weekly_snapshots.load_weekly(folder)
                self.assertEqual((result["state"], result["snapshots"]), ("changed", []))
                self.assertEqual(result["problem"], sentence.format(bad_id[:12]))
        with self.subTest("two series listed"):
            folder = Path(self._tmp.name) / "two"
            full = self.loaded()["snapshots"][0]
            payload = {**good, "series": {**good["series"], "WGTSTUS1": full["series"]["WGTSTUS1"]},
                       "series_requested": ["WDISTUS1", "WGTSTUS1"]}
            bad_id = fuels_snapshots.write(folder, payload)[0]
            self.assertEqual(fuels_weekly_snapshots.load_weekly(folder)["problem"], sentence.format(bad_id[:12]))

    def test_a_history_file_speaks_for_its_series_alone(self):
        snapshots = self.loaded()["snapshots"]
        self.assertEqual(fuels_weekly_snapshots.newest_for(snapshots, "WGTSTUS1")["snapshot_id"], self.full_id)
        self.assertEqual(fuels_weekly_snapshots.newest_for(snapshots, "WDISTUS1")["snapshot_id"], self.history_id)

    def test_source_file_is_none_for_api_files(self):
        full, history = self.loaded()["snapshots"]
        self.assertIsNone(fuels_weekly_snapshots.source_file(full))
        self.assertEqual(fuels_weekly_snapshots.source_file(history), history["source_file"])
        self.assertEqual(history["source_file"]["url"], "https://www.eia.gov/dnav/pet/hist_xls/WDISTUS1w.xls")

    def test_the_synthetic_mark_reads_the_file_source(self):
        from second_order import fuels_view
        history = self.history()
        self.assertTrue(fuels_view._made_up(history))
        entry = history["series"]["WDISTUS1"]
        real = {**history, "series": {"WDISTUS1": {**entry, "metadata": {
            **entry["metadata"], "file_source": "U.S. Energy Information Administration"}}}}
        self.assertFalse(fuels_view._made_up(real))

    def test_the_helper_writes_what_the_importer_writes(self):
        from second_order import fuels_weekly_file, fuels_weekly_sources
        import fuels_history_fakes
        fixture = ROOT / "tests" / "fixtures" / "fuels-history" / "WDISTUS1w-synthetic.xls"
        sources, sha = fuels_weekly_sources.load_weekly_sources()
        record = next(entry for entry in sources["series"] if entry["series_id"] == "WDISTUS1")
        real = fuels_weekly_file.history_payload(
            fuels_weekly_file.read_book(fixture.read_bytes(), "WDISTUS1"),
            {"data": fixture.read_bytes(), "content_type": fuels_weekly_file.EXCEL_TYPE,
             "last_modified": fuels_history_fakes.HISTORY_LAST_MODIFIED}, record, sha,
            fuels_history_fakes.HISTORY_RETRIEVED)
        helper = self.history()
        self.assertEqual(set(helper) - {"snapshot_id"}, set(real))
        self.assertEqual(set(helper["source_file"]), set(real["source_file"]))
        self.assertEqual(set(helper["series"]["WDISTUS1"]), set(real["series"]["WDISTUS1"]))
        self.assertEqual(set(helper["series"]["WDISTUS1"]["metadata"]), set(real["series"]["WDISTUS1"]["metadata"]))


if __name__ == "__main__":
    unittest.main()
