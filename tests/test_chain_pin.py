"""The pin of a general chain (event-chain-0.3), its horizon and the development command that writes it, on a SYNTHETIC
world: an Event Inbox filled from simulated feeds, one synthetic fuels snapshot, the synthetic mechanism files and the
synthetic copper world (chain_fakes.write_world). Nothing here reaches a network or the app's own folders."""
import argparse
import dataclasses
from datetime import datetime, timezone
import hashlib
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
from market_fakes import Clock, fill_inbox  # noqa: E402
from second_order import chain_cli, chain_pin, chain_schema, event_chain_evidence, event_inbox  # noqa: E402
from second_order import event_links, inbox_archive  # noqa: E402
from second_order.event_chain_schema import ChainRefused  # noqa: E402

FIRST_SEEN = "2026-10-25T09:32:20+00:00"
FIRST_SEEN_BASIS = "the day this machine first saw the entry; not a verified publication date"
PERIOD_BASIS = "the start of the period the register event states"
LATER_EXCERPT = "Simulated excerpt, revised: refinery runs eased slightly while product stocks were unchanged."
CHAIN = "refinery-runs"
EIA = "eia-todayinenergy"


def fuels_version(number: int = 1) -> dict:
    """An unpinned SYNTHETIC fuels chain version on the world's EIA entry (chain_fakes.fuels_links)."""
    return {
        "chain_version": "event-chain-0.3", "id": CHAIN, "version": number, "previous_version": number - 1 or None,
        "title": "Simulated: refinery runs and the crack", "domain": "fuels", "horizon": {"days": 90},
        "watch": [EIA], "links": chain_fakes.fuels_links(), "pin": None,
        "change": None if number == 1 else {"answers_review": None, "note": "Simulated note on the revision"},
        "provenance": {"prepared_by": "assistant", "ai_assisted": True, "research_use": "excluded"},
    }


def metals_version() -> dict:
    """An unpinned SYNTHETIC metals chain version on the copper world's register (chain_fakes.metals_links)."""
    return {
        "chain_version": "event-chain-0.3", "id": "pit-halt", "version": 1, "previous_version": None,
        "title": "Simulated: a pit halt", "domain": "metals", "horizon": {"days": 90}, "watch": [],
        "links": chain_fakes.metals_links(), "pin": None, "change": None,
        "provenance": {"prepared_by": "assistant", "ai_assisted": True, "research_use": "excluded"},
    }


def inbox_pin(first_seen_at: str) -> dict:
    return {"event": {"kind": "inbox", "first_seen_at": first_seen_at}}


def register_pin(when: str) -> dict:
    return {"event": {"kind": "register", "passage": event_chain_fakes.EVENT, "event_kind": "Synthetic", "when": when}}


def files_of(folder: Path) -> dict[str, bytes]:
    return {str(path.relative_to(folder)): path.read_bytes() for path in sorted(Path(folder).rglob("*"))
            if path.is_file()}


def read_json(path: Path):
    return json.loads(Path(path).read_bytes().decode("utf-8"))


class World(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folders = chain_fakes.write_world(self.root)
        self.item_id = chain_fakes.INBOX_ITEM[len("inbox:"):]

    def pin(self, version: dict | None = None, folders=None) -> dict:
        return chain_pin.pin(version or fuels_version(), folders or self.folders)

    def refused(self, version: dict, place: str, folders=None) -> str:
        with self.assertRaises(ChainRefused) as caught:
            self.pin(version, folders)
        self.assertEqual(caught.exception.status, 422)
        self.assertIn(place, caught.exception.message)
        return caught.exception.message


class EntryPinTests(World):
    def test_the_entry_pin_is_check_origins_account_plus_excerpt_and_first_seen(self):
        view = event_inbox.inbox_view(self.folders.inbox)
        shown = next(item for item in view["items"] if item["id"] == self.item_id)
        account = event_links.check_origin({"item_id": self.item_id, "content_sha256": shown["content_sha256"]},
                                           self.folders.inbox)
        account.pop("location")
        event = self.pin()["event"]
        self.assertEqual(event, {"kind": "inbox", **account, "excerpt": chain_fakes.WORLD_EXCERPT,
                                 "first_seen_at": FIRST_SEEN})
        self.assertEqual((event["version"], event["versions"], event["title"]), (1, 1, chain_fakes.WORLD_TITLE))

    def test_a_later_version_is_pinned_with_the_first_versions_first_seen(self):
        fill_inbox(self.folders.inbox, chain_fakes.world_feeds(excerpt=LATER_EXCERPT),
                   Clock(datetime(2026, 10, 27, 8, 0, tzinfo=timezone.utc)))
        _, _, versions, _ = event_links.held_versions(self.folders.inbox, self.item_id)
        event = self.pin()["event"]
        self.assertEqual((event["version"], event["versions"], event["excerpt"]), (2, 2, LATER_EXCERPT))
        self.assertEqual(event["content_sha256"], versions[-1]["content_sha256"])
        self.assertEqual(event["first_seen_at"], FIRST_SEEN)
        self.assertEqual(versions[-1]["first_seen_at"], "2026-10-27T08:00:00+00:00")

    def test_an_entry_not_held_cannot_be_pinned(self):
        version = fuels_version()
        version["links"][0]["ref"] = f"inbox:{EIA}:" + "f" * 20
        self.refused(version, "event")
        # Held in the latest retrieval but in no archive: its version and first-seen day cannot be pinned.
        inbox_archive.archive_path(self.folders.inbox, EIA).unlink()
        self.refused(fuels_version(), "event")


class HorizonTests(unittest.TestCase):
    def test_the_horizon_counts_ninety_days_from_the_first_seen_day(self):
        with tempfile.TemporaryDirectory() as tmp:
            pinned = chain_pin.pin(fuels_version(), chain_fakes.write_world(Path(tmp)))
        self.assertEqual(pinned["event"]["first_seen_at"], FIRST_SEEN)
        self.assertEqual(chain_pin.horizon(pinned, 90), {"days": 90, "from": "2026-10-25",
                                                         "from_basis": FIRST_SEEN_BASIS, "through": "2027-01-23"})

    def test_the_horizon_counts_from_the_utc_day(self):
        got = chain_pin.horizon(inbox_pin("2026-10-25T23:30:00-04:00"), 90)
        self.assertEqual(got, {"days": 90, "from": "2026-10-26", "from_basis": FIRST_SEEN_BASIS,
                               "through": "2027-01-24"})

    def test_a_register_event_counts_from_its_period(self):
        for when, start, end in (("September 2025", "2025-09-01", "2025-11-30"), ("2025", "2025-01-01", "2025-04-01"),
                                 ("September 8, 2025", "2025-09-08", "2025-12-07")):
            with self.subTest(when=when):
                self.assertEqual(chain_pin.horizon(register_pin(when), 90),
                                 {"days": 90, "from": start, "from_basis": PERIOD_BASIS, "through": end})
        for when in ("Q3 2025", "Septembre 2025", "February 30, 2025"):
            with self.subTest(when=when), self.assertRaises(ChainRefused):
                chain_pin.horizon(register_pin(when), 90)


class SnapshotPinTests(World):
    def test_the_snapshot_pin_names_the_latest_verified_snapshot(self):
        later = fuels_fakes.write_snapshot(self.folders.snapshots,
                                           retrieved=datetime(2026, 11, 9, 14, tzinfo=timezone.utc))
        self.assertEqual(len(list(self.folders.snapshots.glob("*.json"))), 2)
        self.assertEqual(self.pin()["snapshot"], {
            "id": later, "retrieved_on": "2026-11-09", "observation_end": "2026-11-03",
            "engines": {"crack": "fuels-crack-0.1", "situation": "fuels-situation-0.1"}})
        self.refused(fuels_version(), "snapshot", dataclasses.replace(self.folders, snapshots=self.root / "none"))


class CitedAndWatchTests(World):
    def test_cited_words_are_pinned(self):
        drivers = read_json(self.folders.fuels_content / "drivers.json")["items"]
        channels = read_json(self.folders.fuels_content / "transmission.json")["items"]
        item = lambda items, ident: next(found for found in items if found["id"] == ident)  # noqa: E731
        self.assertEqual(self.pin()["cited"], [
            {"link": "run-rates", "words": [item(drivers, "refining")["direction"][0]]},
            {"link": "capacity", "words": [item(channels, "refiners_energy")["second_order"][0]]},
            {"link": "season", "words": [item(drivers, "seasonality")["direction"][0]]},
            {"link": "cargo-owners", "words": [chain_fakes.CARGO_CLAIM, chain_fakes.FLIPS[0]]},
            {"link": "fixed-carriers", "words": [chain_fakes.FIXED_CLAIM, chain_fakes.FLIPS[1]]}])
        version = fuels_version()
        version["links"][3]["line"] = "Simulated: a line the driver does not hold."
        self.refused(version, "links[3].line")

    def test_watch_pins_the_entry_ids_held(self):
        version = fuels_version()
        version["watch"] = [EIA, "wto-news"]
        view = event_inbox.inbox_view(self.folders.inbox)
        held = sorted(item["id"] for item in view["items"] if item["source"] == EIA)
        self.assertEqual(len(held), 2)
        self.assertEqual(self.pin(version)["watch"], [{"source": EIA, "ids": held}, {"source": "wto-news", "ids": []}])
        # An entry that left its feed is still held in the archive, so its id stays among the pinned ones.
        fill_inbox(self.folders.inbox, chain_fakes.world_feeds(listed=False),
                   Clock(datetime(2026, 10, 27, 8, 0, tzinfo=timezone.utc)))
        self.assertEqual(self.pin(version)["watch"][0], {"source": EIA, "ids": held})

    def test_a_watched_archive_that_cannot_be_read_cannot_be_pinned(self):
        version = fuels_version()
        version["watch"] = [EIA, "wto-news"]
        inbox_archive.archive_path(self.folders.inbox, "wto-news").write_bytes(b"not json")
        self.refused(version, "watch")


class MetalsPinTests(World):
    def test_the_metals_fixture_pins_its_copper_records(self):
        version = metals_version()
        pinned = self.pin(version)
        old = event_chain_evidence.pin(event_chain_fakes.world_chain(None), self.folders.copper)
        self.assertEqual(pinned["event"], {"kind": "register", "passage": event_chain_fakes.EVENT,
                                           "event_kind": "Synthetic sales report", "when": "2025"})
        self.assertEqual(old["event"], {"passage": event_chain_fakes.EVENT, "kind": "Synthetic sales report",
                                        "when": "2025"})
        self.assertIsNone(pinned["snapshot"])
        self.assertEqual(pinned["watch"], [])
        # The same records, through the copper chains' own pin: the register event's passage first, then the stated
        # links' passages, every document they and the thesis element rest on, and the thesis version.
        self.assertEqual(pinned["copper"], {key: old[key] for key in ("passages", "documents", "thesis")})
        self.assertEqual([item["ref"] for item in pinned["copper"]["passages"]],
                         [event_chain_fakes.EVENT, event_chain_fakes.SECOND, event_chain_fakes.THIRD])
        index = read_json(self.folders.copper.theses / "copper" / "index.json")
        self.assertEqual(pinned["copper"]["thesis"], {"id": "copper", "version": 1,
                                                      "sha256": index["versions"][0]["sha256"]})
        self.assertEqual(pinned["cited"], [
            {"link": "restart", "words": [event_chain_fakes.MECHANISMS["restart-takes-time"]]},
            {"link": "stocks", "words": [event_chain_fakes.MECHANISMS["thin-stocks"]]}])
        loaded = chain_schema.check_version({**version, "pin": pinned}, "pit-halt", 1, "v1")
        self.assertEqual(loaded["pin"], pinned)
        self.assertEqual(chain_pin.horizon(pinned, 90)["from"], "2025-01-01")
        self.refused(version, "copper", dataclasses.replace(self.folders, copper=None))

    def test_a_register_event_chain_always_pins_its_own_passage(self):
        links = chain_fakes.metals_links()
        version = {**metals_version(), "links": [links[0], {**links[3], "bears_on": ["mine-supply"]}, links[5]]}
        pinned = self.pin(version)
        self.assertEqual([item["ref"] for item in pinned["copper"]["passages"]], [event_chain_fakes.EVENT])
        version = {**metals_version(), "links": [links[0], {**links[3], "bears_on": ["cargo-owners"]},
                                                 chain_fakes.fuels_links()[6]]}
        self.refused(version, "thesis_element")


class CommandTests(World):
    def write_unpinned(self, number: int = 1, version: dict | None = None) -> None:
        event_chain_fakes._write(self.folders.content / CHAIN / f"v{number}.json", version or fuels_version(number))

    def run_pin(self, number: int = 1) -> dict:
        parser = argparse.ArgumentParser()
        chain_cli.add_commands(parser.add_subparsers(dest="command"))
        folders, copper = self.folders, self.folders.copper
        args = parser.parse_args([
            "chains", "pin", "--chain", CHAIN, "--version", str(number), "--published-on", "2026-11-15",
            "--content", str(folders.content), "--fuels-content", str(folders.fuels_content),
            "--snapshots", str(folders.snapshots), "--inbox", str(folders.inbox), "--metals", str(folders.metals),
            "--theses", str(copper.theses), "--thesis-sources", str(copper.thesis_sources),
            "--metals-sources", str(copper.metals_sources), "--research", str(copper.research),
            "--company-sources", str(copper.company_sources)])
        return chain_cli.run(args)

    def test_pin_writes_the_version_and_appends_the_index(self):
        read_only = {name: files_of(path) for name, path in (("inbox", self.folders.inbox),
                                                             ("snapshots", self.folders.snapshots))}
        folder = self.folders.content / CHAIN
        self.write_unpinned()
        first = self.run_pin()
        self.write_unpinned(2)
        second = self.run_pin(2)
        entries = []
        for number, result in ((1, first), (2, second)):
            data = (folder / f"v{number}.json").read_bytes()
            written = read_json(folder / f"v{number}.json")
            self.assertNotIn(b"\r", data)
            self.assertEqual(data, (json.dumps(written, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
            self.assertEqual(written, {**fuels_version(number), "pin": chain_pin.pin(fuels_version(number),
                                                                                     self.folders)})
            sha = hashlib.sha256(event_chain_fakes._canonical(written)).hexdigest()
            self.assertEqual(result, {"chain": CHAIN, "version": number, "sha256": sha})
            entries.append({"version": number, "file": f"v{number}.json", "sha256": sha,
                            "published_on": "2026-11-15"})
        index = (folder / "index.json").read_bytes()
        self.assertNotIn(b"\r", index)
        self.assertEqual(read_json(folder / "index.json"),
                         {"index_version": "event-chain-index-0.2", "id": CHAIN, "versions": entries})
        chains, refused = chain_schema.load_chains(self.folders.content)
        self.assertEqual(refused, {})
        self.assertEqual([version["version"] for version in chains[CHAIN]["versions"]], [1, 2])
        self.assertEqual(sorted(path.name for path in folder.iterdir()), ["index.json", "v1.json", "v2.json"])
        for name, path in (("inbox", self.folders.inbox), ("snapshots", self.folders.snapshots)):
            self.assertEqual(files_of(path), read_only[name], name)

    def test_a_published_version_is_refused(self):
        self.write_unpinned()
        self.run_pin()
        before = files_of(self.folders.content)
        with self.assertRaises(ChainRefused) as caught:
            self.run_pin()
        self.assertEqual(caught.exception.status, 422)
        self.assertIn("already in the index", caught.exception.message)
        self.assertEqual(files_of(self.folders.content), before)

    def test_a_version_written_as_event_chain_0_2_is_refused(self):
        self.write_unpinned(version={**fuels_version(), "chain_version": "event-chain-0.2"})
        before = files_of(self.folders.content)
        with self.assertRaises(ChainRefused) as caught:
            self.run_pin()
        self.assertEqual((caught.exception.status, caught.exception.message),
                         (422, "chain_version: a new version is written as event-chain-0.3, whose pin holds what each "
                               "link shows beside its cited words"))
        self.assertEqual(files_of(self.folders.content), before)

    def test_only_the_next_unpinned_version_is_pinned(self):
        pinned = {**fuels_version(), "pin": chain_pin.pin(fuels_version(), self.folders)}
        self.write_unpinned(version=pinned)
        for number, place in ((2, "the next version is 1"), (1, '"pin": null')):
            with self.subTest(number=number), self.assertRaises(ChainRefused) as caught:
                self.run_pin(number)
            self.assertIn(place, caught.exception.message)
        self.assertFalse((self.folders.content / CHAIN / "index.json").exists())


if __name__ == "__main__":
    unittest.main()
