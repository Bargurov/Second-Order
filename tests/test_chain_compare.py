"""What this machine holds now against a pinned general chain version, and the chain's state (spec 5.4), on a SYNTHETIC
world (chain_fakes.write_world). Additional data alone never cancels an approval; a change in what the version rests on
does; what cannot be checked is said so."""
from datetime import date, datetime, timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import chain_fakes  # noqa: E402
import event_chain_fakes  # noqa: E402
import fuels_fakes  # noqa: E402
import thesis_fakes  # noqa: E402
from market_fakes import Clock, fill_inbox  # noqa: E402
from second_order import chain_compare, chain_pin, chain_copper  # noqa: E402
from second_order import inbox_archive  # noqa: E402
from test_chain_pin import EIA, LATER_EXCERPT, fuels_version, metals_version  # noqa: E402

EARLY = datetime(2026, 11, 5, 14, tzinfo=timezone.utc)
LATER = datetime(2026, 11, 7, 14, tzinfo=timezone.utc)
BEHIND = {"brent": date(2026, 11, 2), "gasoline": date(2026, 11, 2),
          "diesel": date(2026, 11, 2)}
CHANGED_LINE = "Simulated: when refining is tight, the effect is rewritten."


class World(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folders = chain_fakes.write_world(self.root)

    def pinned(self, version: dict | None = None) -> dict:
        version = version or fuels_version()
        return {**version, "pin": chain_pin.pin(version, self.folders)}

    def state(self, version: dict) -> dict:
        return chain_compare.chain_state(version, chain_compare.held_now(version, self.folders))

    def restart_snapshots(self, **options) -> str:
        """Replace the world's snapshot with one written by ``options`` (before pinning)."""
        for path in Path(self.folders.snapshots).glob("*.json"):
            path.unlink()
        return fuels_fakes.write_snapshot(self.folders.snapshots, **options)

    def edit_drivers(self, line_number: int, text: str) -> None:
        path = self.folders.fuels_content / "drivers.json"
        value = json.loads(path.read_bytes().decode("utf-8"))
        item = next(item for item in value["items"] if item["id"] == "refining")
        item["direction"][line_number] = text
        path.write_bytes((json.dumps(value, indent=1) + "\n").encode("utf-8"))


class FuelsStateTests(World):
    def test_an_unchanged_chain_is_available(self):
        version = self.pinned()
        self.assertEqual(self.state(version), {"state": "available", "reasons": []})
        now = chain_compare.held_now(version, self.folders)
        self.assertEqual(now["entry"]["item_id"], chain_fakes.INBOX_ITEM[len("inbox:"):])
        self.assertEqual((now["entry"]["version"], now["entry"]["versions"]), (1, 1))
        self.assertEqual(now["snapshots"]["state"], "verified")
        self.assertEqual(now["snapshots"]["latest_id"], version["pin"]["snapshot"]["id"])
        self.assertEqual(set(now["cited"].values()), {"same"})
        self.assertIsNone(now["copper"])
        self.assertEqual(sorted(now["watch"][EIA]["entries"]), now["watch"][EIA]["ids"])
        self.assertIsNone(now["watch"][EIA]["problem"])

    def test_a_later_entry_version_is_evidence_changed(self):
        version = self.pinned()
        fill_inbox(self.folders.inbox, chain_fakes.world_feeds(excerpt=LATER_EXCERPT), Clock(LATER))
        got = self.state(version)
        self.assertEqual(got, {"state": "evidence_changed", "reasons": [
            "The entry has a later version (2 of 2) than the one this chain was pinned on"]})

    def test_a_changed_cited_line_is_evidence_changed(self):
        version = self.pinned()
        self.edit_drivers(0, CHANGED_LINE)
        got = self.state(version)
        self.assertEqual(got["state"], "evidence_changed")
        self.assertEqual(got["reasons"], ["The words step 4 cites are no longer in Simulated: the refining driver"])
        self.assertEqual(chain_compare.held_now(version, self.folders)["cited_titles"]["run-rates"],
                         "Simulated: the refining driver")

    def test_a_changed_line_the_chain_does_not_cite_changes_nothing(self):
        version = self.pinned()
        self.edit_drivers(1, CHANGED_LINE)
        self.assertEqual(self.state(version), {"state": "available", "reasons": []})

    def test_unreadable_content_cannot_be_verified(self):
        version = self.pinned()
        (self.folders.fuels_content / "drivers.json").write_bytes(b"not json")
        got = self.state(version)
        self.assertEqual(got, {"state": "cannot_verify", "reasons": ["The fuels mechanism content cannot be read"]})

    def test_new_prices_are_newer_data(self):
        self.restart_snapshots(behind=BEHIND, retrieved=EARLY)
        version = self.pinned()
        fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)
        got = self.state(version)
        self.assertEqual(got, {"state": "newer_held",
                               "reasons": ["New prices through 2026-11-03 since this version was pinned."]})

    def test_revised_prices_are_newer_data(self):
        self.restart_snapshots(variant="negative", retrieved=EARLY)
        version = self.pinned()
        fuels_fakes.write_snapshot(self.folders.snapshots, variant="positive", retrieved=LATER)
        got = self.state(version)
        self.assertEqual(got, {"state": "newer_held", "reasons": [
            "EIA revised 1 price already held, on 2026-11-03."]})

    def test_a_same_data_snapshot_changes_nothing(self):
        version = self.pinned()
        later = fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)
        now = chain_compare.held_now(version, self.folders)
        self.assertEqual(now["snapshots"]["latest_id"], later)
        self.assertNotEqual(later, version["pin"]["snapshot"]["id"])
        self.assertEqual(chain_compare.chain_state(version, now), {"state": "available", "reasons": []})

    def test_a_missing_pinned_snapshot_cannot_be_verified(self):
        version = self.pinned()
        fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)
        (Path(self.folders.snapshots) / f"{version['pin']['snapshot']['id']}.json").unlink()
        reasons = ["The snapshot this version was pinned on is not on this machine, or the snapshots do not verify"]
        self.assertEqual(self.state(version), {"state": "cannot_verify", "reasons": reasons})
        for path in Path(self.folders.snapshots).glob("*.json"):
            path.unlink()
        now = chain_compare.held_now(version, self.folders)
        self.assertEqual(now["snapshots"]["state"], "missing")
        self.assertEqual(chain_compare.chain_state(version, now), {"state": "cannot_verify", "reasons": reasons})

    def test_a_snapshot_that_no_longer_verifies_cannot_be_verified(self):
        version = self.pinned()
        path = Path(self.folders.snapshots) / f"{version['pin']['snapshot']['id']}.json"
        path.write_bytes(path.read_bytes() + b" ")
        now = chain_compare.held_now(version, self.folders)
        self.assertEqual(now["snapshots"]["state"], "changed")
        self.assertEqual(chain_compare.chain_state(version, now)["state"], "cannot_verify")

    def test_an_entry_not_held_cannot_be_verified(self):
        version = self.pinned()
        inbox_archive.archive_path(self.folders.inbox, EIA).unlink()
        for path in (Path(self.folders.inbox)).glob("*.json"):
            path.unlink()
        now = chain_compare.held_now(version, self.folders)
        self.assertEqual((now["entry"], now["entry_archive"]), (None, "missing"))
        self.assertEqual(chain_compare.chain_state(version, now), {"state": "cannot_verify", "reasons": [
            "This machine does not hold the entry this chain starts from; it is shown from the chain's own pin"]})

    def test_an_entry_out_of_its_feed_with_an_unreadable_archive_says_so(self):
        """Not "not held": the inbox does not list it now and the archive that would hold its versions cannot be read."""
        version = self.pinned()
        for path in Path(self.folders.inbox).glob("*.json"):
            path.unlink()
        inbox_archive.archive_path(self.folders.inbox, EIA).write_bytes(b"not json")
        now = chain_compare.held_now(version, self.folders)
        self.assertEqual((now["entry"], now["entry_archive"]), (None, "unreadable"))
        self.assertEqual(chain_compare.chain_state(version, now), {"state": "cannot_verify", "reasons": [
            "The entry is not in its feed now and this source's archive cannot be read; it is shown from the chain's "
            "own pin"]})

    def test_a_watched_archive_that_cannot_be_read_is_reported(self):
        version = self.pinned()
        inbox_archive.archive_path(self.folders.inbox, EIA).write_bytes(b"not json")
        watch = chain_compare.held_now(version, self.folders)["watch"][EIA]
        self.assertIsNone(watch["ids"])
        self.assertEqual(watch["problem"], "The local archive is not readable JSON")
        self.assertEqual(watch["entries"], {})
        # The inbox still holds the same content: the archive only numbers versions, so nothing is said of the entry.
        now = chain_compare.held_now(version, self.folders)
        self.assertIsNone(now["entry"]["version"])
        self.assertEqual(chain_compare.chain_state(version, now), {"state": "available", "reasons": []})

    def test_changed_content_with_an_unreadable_archive_is_evidence_changed(self):
        version = self.pinned()
        fill_inbox(self.folders.inbox, chain_fakes.world_feeds(excerpt=LATER_EXCERPT), Clock(LATER))
        inbox_archive.archive_path(self.folders.inbox, EIA).write_bytes(b"not json")
        self.assertEqual(self.state(version), {"state": "evidence_changed", "reasons": [
            "The entry held now differs from the version this chain was pinned on; this machine cannot number its "
            "versions"]})

    def test_unreadable_metals_content_is_not_called_fuels(self):
        version = self.pinned(metals_version())
        (self.folders.metals / "mechanisms" / "index.json").write_bytes(b"not json")
        got = self.state(version)
        self.assertEqual(got, {"state": "cannot_verify", "reasons": ["The metals mechanism list cannot be read"]})

    def test_reasons_come_in_order_cannot_verify_then_changed_then_newer(self):
        self.restart_snapshots(behind=BEHIND, retrieved=EARLY)
        version = self.pinned()
        fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)
        fill_inbox(self.folders.inbox, chain_fakes.world_feeds(excerpt=LATER_EXCERPT), Clock(LATER))
        (self.folders.fuels_content / "drivers.json").write_bytes(b"not json")
        got = self.state(version)
        self.assertEqual(got["state"], "cannot_verify")
        self.assertEqual(got["reasons"][0], "The fuels mechanism content cannot be read")
        self.assertEqual(len(got["reasons"]), 3)
        self.assertTrue(got["reasons"][1].startswith("The entry has a later version"))
        self.assertTrue(got["reasons"][2].startswith("New prices"))


class MetalsStateTests(World):
    def pinned_metals(self) -> dict:
        return self.pinned(metals_version())

    def test_an_unchanged_metals_chain_is_available(self):
        version = self.pinned_metals()
        now = chain_compare.held_now(version, self.folders)
        self.assertIsNone(now["entry"])
        self.assertIsNotNone(now["copper"])
        self.assertEqual(chain_compare.chain_state(version, now), {"state": "available", "reasons": []})

    def test_a_later_acquisition_of_a_verified_document_is_newer_data(self):
        version = self.pinned_metals()
        event_chain_fakes.replace_fcx_acquisition(self.folders.copper)
        got = self.state(version)
        self.assertEqual(got["state"], "newer_held")
        self.assertEqual(len(got["reasons"]), 1)
        self.assertIn("fcx:10q-2026q3", got["reasons"][0])

    def test_a_changed_document_cannot_be_verified(self):
        version = self.pinned_metals()
        document = next(item for item in version["pin"]["copper"]["documents"] if item["ref"] == "fcx:10q-2026q3")
        acquisition = document["acquisition"]
        path = self.folders.copper.company_sources / acquisition["folder"] / acquisition["name"]
        path.write_bytes(path.read_bytes() + b"changed")
        got = self.state(version)
        self.assertEqual(got["state"], "cannot_verify")
        self.assertEqual(got["reasons"], ["The document fcx:10q-2026q3 differs from its acquisition record"])

    def test_a_changed_document_that_was_also_superseded_cannot_be_verified(self):
        version = self.pinned_metals()
        document = next(item for item in version["pin"]["copper"]["documents"] if item["ref"] == "fcx:10q-2026q3")
        acquisition = document["acquisition"]
        event_chain_fakes.replace_fcx_acquisition(self.folders.copper)
        path = self.folders.copper.company_sources / acquisition["folder"] / acquisition["name"]
        path.write_bytes(path.read_bytes() + b"changed")
        got = self.state(version)
        self.assertEqual(got["state"], "cannot_verify")

    def test_document_states_are_held_with_the_live_acquisition(self):
        version = self.pinned_metals()
        states = chain_compare.held_now(version, self.folders)["copper"]["document_states"]
        self.assertEqual({item["ref"] for item in version["pin"]["copper"]["documents"]}, set(states))
        self.assertEqual({item["state"] for item in states.values()}, {"verified"})
        new = event_chain_fakes.replace_fcx_acquisition(self.folders.copper)
        states = chain_compare.held_now(version, self.folders)["copper"]["document_states"]
        self.assertEqual(states["fcx:10q-2026q3"], {"acquisition_sha256": new["sha256"], "state": "superseded"})
        self.assertEqual({ref for ref, item in states.items() if item["state"] != "verified"}, {"fcx:10q-2026q3"})

    def test_a_newer_thesis_version_holding_the_element_is_newer_data(self):
        version = self.pinned_metals()
        v1 = event_chain_fakes.world_thesis(self.folders.copper)
        v2 = thesis_fakes.thesis_v2(v1, self.folders.copper.thesis_sources)
        thesis_fakes.write_theses(self.folders.copper.theses, [v1, v2], [thesis_fakes.OPENED_ON, thesis_fakes.V2_ON],
                                  thesis_id="copper")
        got = self.state(version)
        self.assertEqual(got["state"], "newer_held")
        self.assertEqual(len(got["reasons"]), 1)
        self.assertIn("newer published version (2)", got["reasons"][0])

    def test_a_target_missing_from_the_latest_thesis_cannot_be_verified(self):
        version = self.pinned_metals()
        v1 = event_chain_fakes.world_thesis(self.folders.copper)
        v2 = thesis_fakes.thesis_v2(v1, self.folders.copper.thesis_sources)
        v2 = json.loads(json.dumps(v2).replace("mine-supply-slow", "mine-supply-renamed"))  # The element is gone.
        thesis_fakes.write_theses(self.folders.copper.theses, [v1, v2], [thesis_fakes.OPENED_ON, thesis_fakes.V2_ON],
                                  thesis_id="copper")
        got = self.state(version)
        self.assertEqual(got["state"], "cannot_verify")
        self.assertEqual(got["reasons"][0], chain_copper.TARGET_MISSING)

    def test_a_changed_passage_is_evidence_changed(self):
        version = self.pinned_metals()
        facts = self.folders.copper.research / "facts.json"
        value = json.loads(facts.read_bytes().decode("utf-8"))
        passage = next(item for item in value["passages"] if item["id"] == event_chain_fakes.SECOND.split(":")[1])
        passage["location"] = passage["location"] + " (revised)"
        facts.write_bytes((json.dumps(value, indent=1) + "\n").encode("utf-8"))
        got = self.state(version)
        self.assertEqual(got["state"], "evidence_changed")
        self.assertIn(event_chain_fakes.SECOND, got["reasons"][0])


if __name__ == "__main__":
    unittest.main()
