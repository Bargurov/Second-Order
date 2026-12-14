"""The three bases of a general chain and "Since your reading" (spec 5.5), on a SYNTHETIC world
(chain_fakes.write_world): the basis the version was pinned on, the basis a reading saw, and what is held now. Additional
data is listed; only what is new or changed is counted."""
from copy import deepcopy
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
from second_order import chain_basis, chain_compare, chain_pin, inbox_archive  # noqa: E402
from test_chain_pin import EIA, LATER_EXCERPT, fuels_version, metals_version  # noqa: E402
from test_event_inbox import EIA as EIA_FEED, eia_item, eia_rss  # noqa: E402

EARLY = datetime(2026, 11, 5, 14, tzinfo=timezone.utc)
MIDDLE = datetime(2026, 11, 6, 14, tzinfo=timezone.utc)
LATER = datetime(2026, 11, 7, 14, tzinfo=timezone.utc)
BEHIND = {"brent": date(2026, 11, 2), "gasoline": date(2026, 11, 2), "diesel": date(2026, 11, 2)}
NEW_TITLE = "Simulated: a third entry arrived"
REWORDED_DIRECTION = "Simulated: when refining is tight, the effect is rewritten."
REWORDED_CHANGES_WHEN = "Simulated: the refining condition turns the other way."


class World(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folders = chain_fakes.write_world(Path(tmp.name))

    def restart_snapshots(self, **options) -> str:
        for path in Path(self.folders.snapshots).glob("*.json"):
            path.unlink()
        return fuels_fakes.write_snapshot(self.folders.snapshots, **options)

    def pinned(self, version: dict | None = None) -> dict:
        version = version or fuels_version()
        return {**version, "pin": chain_pin.pin(version, self.folders)}

    def now(self, version: dict) -> dict:
        return chain_compare.held_now(version, self.folders)

    def basis(self, version: dict, approval_id: str | None = None) -> dict:
        return chain_basis.basis(version, self.now(version), approval_id)

    def since(self, version: dict, then: dict, against: str = "reading") -> dict:
        now = self.now(version)
        return chain_basis.since(then, chain_basis.basis(version, now, None), now, against)

    def kinds(self, got: dict) -> list[str]:
        return [item["kind"] for item in got["items"]]


class SnapshotTests(World):
    def test_three_bases_compare_the_reading_with_now(self):
        a = self.restart_snapshots(behind=BEHIND, retrieved=EARLY)
        version = self.pinned()
        b = fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=MIDDLE)
        reading = self.basis(version, "approval-1")
        self.assertEqual(reading["snapshot"], b)
        c = fuels_fakes.write_snapshot(self.folders.snapshots, variant="negative", retrieved=LATER)
        got = self.since(version, reading)
        prices = got["items"][0]
        self.assertEqual((got["against"], prices["kind"]), ("reading", "prices"))
        self.assertEqual(prices["change"]["earlier"]["snapshot_id"], b)
        self.assertEqual(prices["change"]["later"]["snapshot_id"], c)
        self.assertEqual(chain_basis.pinned_basis(version)["snapshot"], a)
        self.assertEqual(self.basis(version)["snapshot"], c)

    def test_before_a_reading_since_compares_the_pin_with_now(self):
        a = self.restart_snapshots(behind=BEHIND, retrieved=EARLY)
        version = self.pinned()
        c = fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)
        got = self.since(version, chain_basis.pinned_basis(version), "pin")
        self.assertEqual(got["against"], "pin")
        self.assertEqual(self.kinds(got), ["prices"])
        self.assertEqual((got["items"][0]["change"]["earlier"]["snapshot_id"], got["items"][0]["change"]["later"]["snapshot_id"]), (a, c))
        self.assertEqual(got["items"][0]["lines"], ["New prices through 2026-11-03 since this version was pinned."])

    def test_new_prices_are_counted(self):
        self.restart_snapshots(behind=BEHIND, retrieved=EARLY)
        version = self.pinned()
        fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)
        got = self.since(version, chain_basis.pinned_basis(version), "pin")
        self.assertEqual((got["items"][0]["counted"], got["counted"]), (True, 1))

    def test_revised_prices_are_counted(self):
        self.restart_snapshots(variant="negative", retrieved=EARLY)
        version = self.pinned()
        fuels_fakes.write_snapshot(self.folders.snapshots, variant="positive", retrieved=LATER)
        got = self.since(version, chain_basis.pinned_basis(version), "reading")
        self.assertEqual(got["items"][0]["lines"], ["EIA revised 1 price already held, on 2026-11-03."])
        self.assertEqual((got["items"][0]["counted"], got["counted"]), (True, 1))

    def test_same_data_is_listed_and_not_counted(self):
        version = self.pinned()
        fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)
        got = self.since(version, chain_basis.pinned_basis(version), "pin")
        self.assertEqual(self.kinds(got), ["prices"])
        self.assertTrue(got["items"][0]["lines"][0].startswith("Requested again on"))
        self.assertEqual((got["items"][0]["counted"], got["counted"]), (False, 0))

    def test_a_reading_snapshot_no_longer_held_is_said_and_not_counted(self):
        version = self.pinned()
        then = chain_basis.pinned_basis(version)
        fuels_fakes.write_snapshot(self.folders.snapshots, retrieved=LATER)
        (Path(self.folders.snapshots) / f"{version['pin']['snapshot']['id']}.json").unlink()
        got = self.since(version, then, "reading")
        self.assertEqual(got["items"][0], {"kind": "prices", "change": None, "counted": False, "lines": [
            "The snapshot your reading saw is not on this machine, so prices cannot be compared with it."]})
        got = self.since(version, then, "pin")
        self.assertEqual(got["items"][0]["lines"], [
            "The snapshot this version was pinned on is not on this machine, so prices cannot be compared with it."])
        self.assertEqual(got["counted"], 0)

    def test_no_verified_snapshot_held_now_is_said(self):
        version = self.pinned()
        then = chain_basis.pinned_basis(version)
        for path in Path(self.folders.snapshots).glob("*.json"):
            path.unlink()
        got = self.since(version, then, "pin")
        self.assertEqual(got["items"], [{"kind": "prices", "change": None, "counted": False,
                                         "lines": ["No verified fuels snapshot is held now."]}])

    def test_a_snapshot_with_nothing_comparable_is_listed_and_not_counted(self):
        version = self.pinned()
        fred = fuels_fakes.write_fred_snapshot(self.folders.snapshots)
        then = {**chain_basis.pinned_basis(version), "snapshot": fred}
        got = self.since(version, then, "reading")
        prices = got["items"][0]
        self.assertEqual(prices["change"]["case"] if prices["change"] else None, "not_comparable")
        self.assertEqual((prices["counted"], got["counted"]), (False, 0))

    def test_nothing_new_gives_an_empty_list(self):
        version = self.pinned()
        got = self.since(version, chain_basis.pinned_basis(version), "pin")
        self.assertEqual(got, {"against": "pin", "items": [], "counted": 0})
        self.assertEqual(chain_basis.pinned_basis(version), {**self.basis(version), "approval_id": None})


class EntryAndWatchTests(World):
    def test_a_later_entry_version(self):
        version = self.pinned()
        fill_inbox(self.folders.inbox, chain_fakes.world_feeds(excerpt=LATER_EXCERPT), Clock(LATER))
        got = self.since(version, chain_basis.pinned_basis(version), "pin")
        self.assertEqual(got["items"], [{"kind": "entry", "from": 1, "to": 2, "counted": True}])
        self.assertEqual(got["counted"], 1)

    def test_an_entry_this_machine_cannot_number_has_no_version(self):
        version = self.pinned()
        fill_inbox(self.folders.inbox, chain_fakes.world_feeds(excerpt=LATER_EXCERPT), Clock(LATER))
        inbox_archive.archive_path(self.folders.inbox, EIA).write_bytes(b"not json")
        got = self.since(version, chain_basis.pinned_basis(version), "pin")
        self.assertEqual(got["items"][0], {"kind": "entry", "from": 1, "to": None, "counted": True})

    def feeds_with_a_third_entry(self) -> dict:
        answers = chain_fakes.world_feeds()
        body = eia_rss([eia_item(1, chain_fakes.WORLD_TITLE, chain_fakes.WORLD_LINK, description=chain_fakes.WORLD_EXCERPT),
                        eia_item(2, chain_fakes.OTHER_TITLE, chain_fakes.OTHER_LINK, description=chain_fakes.OTHER_EXCERPT),
                        eia_item(3, NEW_TITLE, "https://www.eia.gov/todayinenergy/detail.php?id=90003", pub="Fri, 06 Nov 2026  09:00:00 EST")])
        answers[EIA_FEED] = [(200, body)]
        return answers

    def test_entries_of_a_watched_source_held_after_the_reading(self):
        version = self.pinned()
        then = self.basis(version)
        fill_inbox(self.folders.inbox, self.feeds_with_a_third_entry(), Clock(LATER))
        got = self.since(version, then)
        self.assertEqual(self.kinds(got), ["watched"])
        item = got["items"][0]
        self.assertEqual((item["source"], item["state"], item["counted"], got["counted"]), (EIA, "ok", True, 1))
        self.assertEqual([entry["title"] for entry in item["entries"]], [NEW_TITLE])
        self.assertEqual(set(item["entries"][0]), {"id", "title", "link", "first_seen_at"})
        self.assertEqual(chain_basis.WATCHED_NOTE, "Listed because they come from a source this chain watches. "
                                                   "Nothing matched them to it.")

    def test_a_reading_saved_while_the_archive_was_unreadable_still_lists_what_came_since(self):
        version = self.pinned()
        pinned = chain_basis.pinned_basis(version)
        archive = inbox_archive.archive_path(self.folders.inbox, EIA)
        good = archive.read_bytes()
        archive.write_bytes(b"not json")
        reading = self.basis(version, "approval-1")
        self.assertEqual(reading["watch"], [{"source": EIA, "ids": None}])
        archive.write_bytes(good)
        fill_inbox(self.folders.inbox, self.feeds_with_a_third_entry(), Clock(LATER))
        now = self.now(version)
        got = chain_basis.since(reading, chain_basis.basis(version, now, None), now, "reading", pinned=pinned)
        self.assertEqual(self.kinds(got), ["watched"])
        self.assertEqual([entry["title"] for entry in got["items"][0]["entries"]], [NEW_TITLE])
        self.assertEqual((got["items"][0]["counted"], got["counted"]), (True, 1))
        without = chain_basis.since(reading, chain_basis.basis(version, now, None), now, "reading")
        self.assertEqual(without["items"], [])

    def test_an_unreadable_watched_source_is_not_counted(self):
        version = self.pinned()
        then = chain_basis.pinned_basis(version)
        inbox_archive.archive_path(self.folders.inbox, EIA).write_bytes(b"not json")
        now_basis = self.basis(version)
        self.assertEqual(now_basis["watch"], [{"source": EIA, "ids": None}])
        got = self.since(version, then, "pin")
        item = next(item for item in got["items"] if item["kind"] == "watched")
        self.assertEqual((item["state"], item["entries"], item["counted"]), ("unreadable", [], False))
        self.assertEqual(got["counted"], 0)


class CopperTests(World):
    def test_documents_and_thesis_of_a_metals_chain(self):
        version = self.pinned(metals_version())
        pinned = chain_basis.pinned_basis(version)
        self.assertIsNone(pinned["entry"])
        self.assertIsNone(pinned["snapshot"])
        refs = [item["ref"] for item in version["pin"]["copper"]["documents"]]
        self.assertEqual([item["ref"] for item in pinned["documents"]], refs)
        self.assertEqual({item["state"] for item in pinned["documents"]}, {"verified"})
        self.assertEqual(pinned["thesis"], {"version": version["pin"]["copper"]["thesis"]["version"],
                                            "sha256": version["pin"]["copper"]["thesis"]["sha256"]})
        self.assertEqual(self.basis(version), {**pinned, "chain": pinned["chain"]})
        new = event_chain_fakes.replace_fcx_acquisition(self.folders.copper)
        v1 = event_chain_fakes.world_thesis(self.folders.copper)
        v2 = thesis_fakes.thesis_v2(v1, self.folders.copper.thesis_sources)
        thesis_fakes.write_theses(self.folders.copper.theses, [v1, v2], [thesis_fakes.OPENED_ON, thesis_fakes.V2_ON],
                                  thesis_id="copper")
        got = self.since(version, pinned, "pin")
        self.assertEqual(self.kinds(got), ["document", "thesis"])
        self.assertEqual(got["items"][0], {"kind": "document", "ref": "fcx:10q-2026q3", "counted": True})
        self.assertEqual(got["items"][1], {"kind": "thesis", "from": 1, "to": 2, "counted": True})
        document = next(item for item in self.basis(version)["documents"] if item["ref"] == "fcx:10q-2026q3")
        self.assertEqual(document, {"ref": "fcx:10q-2026q3", "acquisition_sha256": new["sha256"],
                                    "state": "superseded"})

    def test_unreadable_copper_records_list_the_pinned_documents_unread(self):
        version = self.pinned(metals_version())
        for path in Path(self.folders.copper.theses).rglob("*.json"):
            path.write_bytes(b"not json")
        got = self.basis(version)
        self.assertIn("problem", self.now(version)["copper"])
        self.assertEqual(got["thesis"], None)
        self.assertEqual({(item["acquisition_sha256"], item["state"]) for item in got["documents"]},
                         {(None, "unreadable")})
        self.assertEqual([item["ref"] for item in got["documents"]],
                         [item["ref"] for item in version["pin"]["copper"]["documents"]])


class CitedTests(World):
    def edit_drivers(self, text: str, field: str = "direction") -> None:
        path = self.folders.fuels_content / "drivers.json"
        value = json.loads(path.read_bytes().decode("utf-8"))
        item = next(item for item in value["items"] if item["id"] == "refining")
        item[field][0] = text
        path.write_bytes((json.dumps(value, indent=1) + "\n").encode("utf-8"))

    def test_a_changed_cited_line_is_listed_with_its_step(self):
        version = self.pinned()
        then = chain_basis.pinned_basis(version)
        self.assertEqual(set(then["cited"].values()), {"same"})
        self.edit_drivers(REWORDED_DIRECTION)
        got = self.since(version, then, "pin")
        self.assertEqual(got["items"], [{"kind": "cited", "link": "run-rates", "step": 4, "state": "changed",
                                         "counted": True}])

    def cited(self, version: dict, then: dict) -> list[dict]:
        return [item for item in self.since(version, then)["items"] if item["kind"] == "cited"]

    def test_a_link_already_changed_beside_its_words_is_not_listed_again(self):
        version = self.pinned()
        self.edit_drivers(REWORDED_CHANGES_WHEN, "changes_when")
        then = self.basis(version, "approval-1")  # What a reading saw: run-rates already changed beside its words.
        self.assertEqual(then["cited"]["run-rates"], "context_changed")
        self.assertEqual(self.cited(version, then), [])

    def test_a_link_whose_words_change_after_is_listed_again_as_changed(self):
        version = self.pinned()
        self.edit_drivers(REWORDED_CHANGES_WHEN, "changes_when")
        then = self.basis(version, "approval-1")
        self.edit_drivers(REWORDED_DIRECTION)
        self.assertEqual(self.cited(version, then), [{"kind": "cited", "link": "run-rates", "step": 4,
                                                      "state": "changed", "counted": True}])

    def test_a_link_whose_words_come_back_is_listed_again_as_changed_beside_them(self):
        version = self.pinned()
        self.edit_drivers(REWORDED_CHANGES_WHEN, "changes_when")
        self.edit_drivers(REWORDED_DIRECTION)
        then = self.basis(version, "approval-1")
        self.assertEqual(then["cited"]["run-rates"], "changed")
        self.edit_drivers(version["links"][3]["line"])  # The pinned words are held again; the changes-when line not.
        self.assertEqual(self.cited(version, then), [{"kind": "cited", "link": "run-rates", "step": 4,
                                                      "state": "context_changed", "counted": True}])


class BasisIdTests(World):
    def test_two_reads_of_an_unchanged_world_give_the_same_basis_id(self):
        for version in (self.pinned(), self.pinned(metals_version())):
            first = chain_basis.basis_id(self.basis(version, "approval-1"))
            self.assertEqual(first, chain_basis.basis_id(self.basis(version, "approval-1")))

    def test_the_basis_id_changes_with_each_part(self):
        base = self.basis(self.pinned(metals_version()), "approval-1")
        base["entry"] = {"item_id": "x", "content_sha256": "a" * 64, "version": 1, "versions": 1}
        base["snapshot"] = "s1"
        base["watch"] = [{"source": EIA, "ids": ["a"]}]
        self.assertRegex(chain_basis.basis_id(base), r"^[0-9a-f]{64}$")

        def entry(item):
            item["entry"]["content_sha256"] = "b" * 64

        def document(item):
            item["documents"][0]["acquisition_sha256"] = "c" * 64

        changes = {
            "snapshot": lambda item: item.update(snapshot="s2"),
            "entry": entry,
            "document": document,
            "thesis": lambda item: item["thesis"].update(version=item["thesis"]["version"] + 1),
            "cited": lambda item: item["cited"].update({next(iter(item["cited"]), "step"): "changed"}),
            "watch": lambda item: item["watch"][0].update(ids=["a", "b"]),
            "approval": lambda item: item.update(approval_id="approval-2"),
        }
        for name, change in changes.items():
            with self.subTest(name):
                changed = deepcopy(base)
                change(changed)
                self.assertNotEqual(chain_basis.basis_id(changed), chain_basis.basis_id(base))


if __name__ == "__main__":
    unittest.main()
