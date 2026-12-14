"""The manual fuels event read against stored data: members, quotes and measurements verified on every read, and what
each version changed (`Updated`, spec section 6), derived and never typed.

Every world here is SYNTHETIC and built in a temporary folder (tests/manual_event_fakes.py): v1 cites the older price
snapshot, v2 the newer one and three weekly series, with v1's quotes.
"""
import contextlib
import copy
from datetime import datetime, timezone
from fractions import Fraction
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import unittest.mock

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
from second_order import (__main__ as cli, desk_collect, desk_news, event_inbox, event_links,  # noqa: E402
                          fuels_snapshots, fuels_sources, fuels_weekly_snapshots, fuels_weekly_sources,
                          fuels_weekly_view, manual_event_view as view_model, news_registry, news_reports)
import fuels_weekly_fakes  # noqa: E402
import manual_event_fakes as fakes  # noqa: E402

MEASUREMENT_KEYS = {"kind", "series", "label", "unit", "snapshot", "observed", "value", "shown", "retrieved_at",
                    "state", "problem", "computed"}
TIME_KEYS = ("at", "at_basis", "note", "stated_later", "stated_day", "first_seen_at", "updated_at")
LATER = ("SYNTHETIC: refinery runs held up into November", "https://www.eia.gov/todayinenergy/detail.php?id=91004")
SUMMARY_KEYS = {"id", "title", "domain", "version", "versions", "path", "members", "placed_at", "placed_basis", "update",
                "times", "chain", "verifies", "cites", "cited_by_version"}
WEEKLY_RETRIEVED = fuels_weekly_fakes.RETRIEVED.isoformat()
WTO_EXCERPT = "SYNTHETIC trade excerpt: refinery runs stayed high between May and September."


def tree(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


def reasons(found: list[dict]) -> list[str]:
    return [change["reason"] for change in found]


class World(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "world"
        self.folders = fakes.write_event_world(self.root)
        v1, v2 = self.record(1), self.record(2)
        self.older, self.newer = v1["measured"][0]["snapshot"], v2["measured"][0]["snapshot"]
        self.weekly = v2["measured"][2]["snapshot"]
        self.core, self.second, self.background = (member["ref"] for member in v2["members"])

    def record(self, number: int) -> dict:
        path = self.folders.events / fakes.EVENT_ID / f"v{number}.json"
        return json.loads(path.read_bytes().decode("utf-8"))

    def next_version(self, number: int) -> dict:
        """A copy of the latest version renumbered as ``number``, to be edited and written."""
        record = copy.deepcopy(self.record(number - 1))
        record["version"], record["previous_version"] = number, number - 1
        return record

    def write(self, number: int, record: dict) -> None:
        fakes.write_event_version(self.folders, fakes.EVENT_ID, number, record)

    def view(self, version: int | None = None) -> dict:
        return view_model.view(self.folders, fakes.EVENT_ID, version)

    def summary(self) -> dict:
        found = view_model.summaries(self.folders)
        self.assertEqual([], found["refused"])
        self.assertEqual([fakes.EVENT_ID], [event["id"] for event in found["events"]])
        return found["events"][0]

    def loaded(self) -> tuple[dict, dict]:
        return (fuels_snapshots.load_all(self.folders.fuels_snapshots),
                fuels_weekly_snapshots.load_weekly(self.folders.fuels_weekly))

    def copy_snapshot(self, snapshot_id: str, retrieved: datetime, revise: tuple = (), append: tuple = (),
                      folder: Path | None = None) -> str:
        """The snapshot ``snapshot_id`` (a price one unless ``folder`` says otherwise) as if retrieved again at
        ``retrieved``, each (series, day, text) of ``revise`` replacing that observation and of ``append`` added after
        the last; written hash-named like any snapshot. Returns its id."""
        folder = folder or self.folders.fuels_snapshots
        payload = json.loads((folder / f"{snapshot_id}.json").read_bytes().decode("utf-8"))
        payload["retrieved_at"], payload["retrieved_on"] = retrieved.isoformat(), retrieved.date().isoformat()
        for series, day, text in revise:
            rows = payload["series"][series]["observations"]
            rows[[row[0] for row in rows].index(day)][1] = text
        for series, day, text in append:
            payload["series"][series]["observations"].append([day, text])
        return fuels_snapshots.write(folder, payload)[0]

    @staticmethod
    def cite(record: dict, kind: str, snapshot: str, observed: str | None = None) -> None:
        for entry in record["measured"]:
            if entry["kind"] == kind:
                entry["snapshot"] = snapshot
                entry["observed"] = observed or entry["observed"]


class Verification(World):
    def test_measurement_reads_value_at_observed_date(self):
        prices, weekly = self.loaded()
        for entry in self.record(2)["measured"]:
            with self.subTest(series=entry["series"]):
                shown = view_model.measurement(entry, prices, weekly)
                folder = self.folders.fuels_snapshots if entry["kind"] == "price" else self.folders.fuels_weekly
                payload = json.loads((folder / f"{entry['snapshot']}.json").read_bytes().decode("utf-8"))
                stored = payload["series"][entry["series"]]
                self.assertEqual(MEASUREMENT_KEYS, set(shown))
                self.assertEqual(("verified", None), (shown["state"], shown["problem"]))
                self.assertEqual({key: entry[key] for key in ("kind", "series", "snapshot", "observed")},
                                 {key: shown[key] for key in ("kind", "series", "snapshot", "observed")})
                self.assertEqual(Fraction(dict(stored["observations"])[entry["observed"]]), Fraction(shown["value"]))
                self.assertEqual((payload["retrieved_at"], stored["terms"]["label"], stored["terms"]["unit"]),
                                 (shown["retrieved_at"], shown["label"], shown["unit"]))
        diesel = view_model.measurement(self.record(2)["measured"][0], prices, weekly)
        self.assertEqual((fakes.NEWER_OBSERVED, fakes.NEWER_RETRIEVED.isoformat()),
                         (diesel["observed"], diesel["retrieved_at"]))

    def test_measurement_price_change_since_the_version_before(self):
        self.assertEqual([None, None], [line["computed"] for line in self.view(1)["measured"]])  # a first version
        diesel = self.view(2)["measured"][0]  # 3.000 on 3 Nov in v1, 3.420 on 11 Nov in v2
        self.assertEqual(("usd_per_gal", {"from_value": "3", "from_shown": "3.000", "from_observed": fakes.OLDER_OBSERVED,
                                          "change": "0.42", "change_shown": "0.420"}),
                         (diesel["unit"], diesel["computed"]))
        record = self.next_version(3)
        record["measured"].append({"kind": "price", "series": "RBRTE", "snapshot": self.newer,
                                   "observed": fakes.NEWER_OBSERVED})
        self.write(3, record)
        shown = self.view(3)
        self.assertEqual("0", shown["measured"][0]["computed"]["change"])  # the same observation as v2 cites
        self.assertEqual(("verified", None), (shown["measured"][-1]["state"], shown["measured"][-1]["computed"]))
        first = self.record(1)
        first["measured"][0]["observed"] = "2026-11-01"  # a Sunday: v1's diesel no longer verifies
        self.write(1, first)
        self.assertIsNone(self.view(2)["measured"][0]["computed"])
        self.assertIsNotNone(self.view(2)["measured"][1]["computed"])

    def test_weekly_measurement_computed_as_the_weekly_view_computes_it(self):
        rows = {row["series_id"]: row for row in
                fuels_weekly_view.view(fuels_weekly_sources.CONTENT_DIR, self.folders.fuels_weekly)["series"]}
        weekly = [line for line in self.view(2)["measured"] if line["kind"] == "weekly"]
        self.assertEqual([fakes.DISTILLATE, fakes.GROSS_INPUTS, fakes.CAPACITY], [line["series"] for line in weekly])
        for line in weekly:
            with self.subTest(series=line["series"]):
                row = rows[line["series"]]
                self.assertEqual("verified", row["state"])
                self.assertEqual((row["latest"]["week"], row["latest"]["value"], row["latest"]["value"], row["unit"]),
                                 (line["observed"], line["value"], line["shown"], line["unit"]))
                self.assertEqual({"week_change": row["change"], "week_change_problem": row["change_problem"],
                                  "range": row["range"]}, line["computed"])
        distillate, gross = weekly[0], weekly[1]
        self.assertEqual(("kb", "computed"), (distillate["unit"], distillate["computed"]["range"]["state"]))
        self.assertIn(distillate["computed"]["range"]["position"], ("below", "within", "above"))
        self.assertIn(distillate["computed"]["week_change"]["word"], ("build", "draw"))
        self.assertIsNone(gross["computed"]["range"])  # refinery inputs have no five-year range on the page
        self.assertIsNotNone(gross["computed"]["week_change"])

    def test_measurement_missing_date_cannot_be_verified(self):
        prices, weekly = self.loaded()
        diesel = self.record(2)["measured"][0]
        for change, words in (({"observed": "2026-11-08"}, "2026-11-08"),  # a Sunday: no price that day
                              ({"series": "RNGWHHDX"}, "RNGWHHDX"),
                              ({"snapshot": "0" * 64}, "000000000000")):
            with self.subTest(change=change):
                shown = view_model.measurement({**diesel, **change}, prices, weekly)
                self.assertEqual(("cannot_be_verified", None, None), (shown["state"], shown["value"],
                                                                      shown["retrieved_at"]))
                self.assertIn(words, shown["problem"])
        record = self.record(2)
        record["measured"][0]["observed"] = "2026-11-08"
        self.write(2, record)
        shown = self.view(2)
        self.assertEqual(["cannot_be_verified"] + ["verified"] * 4, [entry["state"] for entry in shown["measured"]])
        found = view_model.check(self.folders, fakes.EVENT_ID)
        self.assertFalse(found["complete"])
        self.assertEqual(1, len(found["refusals"]))
        self.assertIn(f"{fakes.EVENT_ID}/v2.json: measured[0]: ", found["refusals"][0])

    def test_unverified_snapshot_set_marks_every_measurement(self):
        older = self.folders.fuels_snapshots / f"{self.older}.json"
        older.write_bytes(older.read_bytes() + b" ")  # v1's snapshot no longer matches its hash
        shown = self.view(2)
        prices = [entry for entry in shown["measured"] if entry["kind"] == "price"]
        self.assertEqual({"cannot_be_verified"}, {entry["state"] for entry in prices})  # v2 cites the newer one
        self.assertTrue(all("no longer matches its hash" in entry["problem"] for entry in prices))
        self.assertEqual({None}, {entry["value"] for entry in prices})
        self.assertEqual(["verified"] * 3, [entry["state"] for entry in shown["measured"] if entry["kind"] == "weekly"])
        weekly = self.folders.fuels_weekly / f"{self.weekly}.json"
        weekly.write_bytes(weekly.read_bytes() + b" ")
        self.assertEqual({"cannot_be_verified"}, {entry["state"] for entry in self.view(2)["measured"]})
        self.assertFalse(self.summary()["verifies"])

    def test_changed_member_line_cannot_be_verified_rest_stays(self):
        record = self.record(2)
        record["members"][1]["content_sha256"] = "f" * 64  # held, but not at this version
        self.write(2, record)
        shown = self.view(2)
        self.assertEqual(["verified", "cannot_be_verified", "verified"], [m["state"] for m in shown["members"]])
        second = shown["members"][1]
        self.assertEqual((self.second, None), (second["ref"], second["title"]))
        self.assertIn("version", second["problem"])
        self.assertEqual(["verified", "cannot_be_verified"], [entry["state"] for entry in shown["reported"]])
        self.assertEqual("cannot_be_verified", shown["explanations"][0]["stated_by"][0]["state"])
        self.assertEqual({"verified"}, {entry["state"] for entry in shown["measured"]})
        self.assertEqual((record["title"], fakes.CORE_TITLE), (shown["title"], shown["members"][0]["title"]))
        summary = self.summary()
        self.assertEqual(["verified", "cannot_be_verified", "verified"],
                         [member["state"] for member in summary["members"]])
        self.assertTrue(summary["verifies"])
        found = view_model.check(self.folders, fakes.EVENT_ID)
        self.assertFalse(found["complete"])
        places = ("members[1]", "reported[1]", "explanations[0].stated_by[0]")
        self.assertEqual(len(places), len(found["refusals"]), found["refusals"])
        for place, line in zip(places, found["refusals"]):
            self.assertTrue(line.startswith(f"{fakes.EVENT_ID}/v2.json: {place}: "), line)

    def test_members_not_held_cannot_be_verified_and_the_event_stays(self):
        folders = fakes.write_event_world(Path(self.temp.name) / "bare", members_held=False, v2=False)
        shown = view_model.view(folders, fakes.EVENT_ID)
        self.assertEqual({"cannot_be_verified"}, {member["state"] for member in shown["members"]})
        self.assertTrue(all("does not hold" in member["problem"] for member in shown["members"]))
        self.assertEqual({"cannot_be_verified"}, {entry["state"] for entry in shown["reported"]})
        self.assertEqual({"verified"}, {entry["state"] for entry in shown["measured"]})
        summary = view_model.summaries(folders)["events"][0]
        self.assertEqual((None, "published", False), (summary["placed_at"], summary["placed_basis"],
                                                      summary["verifies"]))

    def test_member_times_as_the_home_shows_them(self):
        core = self.view(2)["members"][0]
        self.assertEqual(("verified", "2026-11-04T14:00:00+00:00", "published", fakes.SEEN.isoformat()),
                         (core["state"], core["at"], core["at_basis"], core["first_seen_at"]))
        self.assertEqual(("stated", "Wed, 04 Nov 2026 14:00:00 GMT"),
                         (core["published"]["state"], core["published"]["as_stated"]))
        self.assertEqual((fakes.LINKS["core"], 1, 1), (core["link"], core["version"], core["versions"]))

    def test_member_times_are_the_desks_for_the_same_entry(self):
        seen = datetime(2026, 11, 17, 9, tzinfo=timezone.utc)
        added = fakes.refresh_inbox(
            self.folders, seen,
            eia=(("SYNTHETIC: a notice stated ahead", "https://www.eia.gov/todayinenergy/detail.php?id=91005",
                  "Sat, 21 Nov 2026 14:00:00 GMT", "SYNTHETIC excerpt stated ahead."),),  # a time after the sighting
            wto=(("SYNTHETIC trade notice dated ahead", "Sat, 21 Nov 2026 00:00:00 GMT",  # a date after it
                  "SYNTHETIC trade excerpt dated ahead."),))
        record = self.next_version(3)
        record["members"] += [{**added[title], "role": "background"} for title in sorted(added)]
        self.write(3, record)
        lines = {line["entry_id"]: line for line in self.view(3)["members"]}
        publishers = {key: one for key, one in news_registry.PUBLISHERS.items() if key in event_inbox.SOURCES}
        reports = news_reports.assemble(event_inbox.inbox_view(self.folders.inbox),
                                        {"sources": [], "items": [], "retained": []}, publishers)["reports"]
        archives = desk_collect._archives(self.folders.inbox)
        self.assertEqual(5, len(lines))
        for entry_id, line in lines.items():
            with self.subTest(entry=entry_id):
                placed = desk_news._placed(reports[entry_id], archives)
                self.assertEqual({key: placed[key] for key in TIME_KEYS}, {key: line[key] for key in TIME_KEYS})
        ahead = lines[added["SYNTHETIC: a notice stated ahead"]["ref"].removeprefix("inbox:")]
        self.assertEqual((seen.isoformat(), "first_seen", True, "2026-11-21"),
                         (ahead["at"], ahead["at_basis"], ahead["stated_later"], ahead["stated_day"]))
        dated = lines[added["SYNTHETIC trade notice dated ahead"]["ref"].removeprefix("inbox:")]
        self.assertEqual((True, "2026-11-21"), (dated["stated_later"], dated["stated_day"]))
        self.assertTrue(dated["note"].startswith(news_reports.LATER_DATE_THAN_SEEN))


class Changes(World):
    def test_changes_later_observation_is_new_observation_dated_by_snapshot_retrieval(self):
        shown = self.view(2)
        self.assertEqual(["new_observation"], reasons(shown["changes"]))
        change = shown["changes"][0]
        self.assertEqual({"reason", "on", "what", "findings"}, set(change))
        self.assertEqual(fakes.NEWER_RETRIEVED.isoformat(), change["on"])  # the retrieval, not the 11 Nov observation
        self.assertEqual("New observation: prices through 11 Nov 2026, and the first weekly supply figures, through the "
                         "week ending 6 Nov 2026.", change["what"])
        self.assertEqual([(fakes.DIESEL, fakes.NEWER_OBSERVED, False), (fakes.DISTILLATE, fakes.WEEK_ENDING, True)],
                         [(one["series"], one["observed"], one["first_time"]) for one in change["findings"]
                          if one["series"] in (fakes.DIESEL, fakes.DISTILLATE)])
        self.assertEqual({key: change[key] for key in ("reason", "on", "what")}, shown["update"])
        self.assertEqual(shown["changes"], view_model.changes(self.view(1), shown))
        self.assertEqual(([], None), (self.view(1)["changes"], self.view(1)["update"]))
        self.assertEqual([], view_model.changes(None, self.view(1)))

    def test_changes_first_cited_series_is_new_observation(self):
        record = {**self.record(1), "version": 2, "previous_version": 1}  # v1's prices as v1 cites them, one weekly
        record["measured"] = record["measured"] + [{"kind": "weekly", "series": fakes.DISTILLATE,
                                                    "snapshot": self.weekly, "observed": fakes.WEEK_ENDING}]
        self.write(2, record)
        changes = self.view(2)["changes"]
        self.assertEqual(["new_observation"], reasons(changes))
        self.assertEqual(WEEKLY_RETRIEVED, changes[0]["on"])
        self.assertEqual([(fakes.DISTILLATE, True)],
                         [(one["series"], one["first_time"]) for one in changes[0]["findings"]])
        self.assertEqual("New observation: Distillate fuel oil stocks (diesel fuels and fuel oils), cited for the first "
                         "time, through the week ending 6 Nov 2026.", changes[0]["what"])

    def test_changes_same_date_other_value_is_corrected_value(self):
        revised = self.copy_snapshot(self.older, datetime(2026, 11, 20, 9, tzinfo=timezone.utc),
                                     ((fakes.DIESEL, fakes.OLDER_OBSERVED, "3.010"),))
        record = {**self.record(1), "version": 2, "previous_version": 1}
        self.cite(record, "price", revised)
        self.write(2, record)
        shown = self.view(2)
        self.assertEqual(["corrected_value"], reasons(shown["changes"]))
        self.assertEqual("2026-11-20T09:00:00+00:00", shown["changes"][0]["on"])
        self.assertEqual("Corrected value: NY Harbor ULSD spot on 3 Nov 2026.", shown["changes"][0]["what"])
        self.assertEqual([(fakes.DIESEL, fakes.OLDER_OBSERVED, "3.000", "3.010")],  # gasoline: the same value, no reason
                         [(one["series"], one["observed"], one["old"], one["new"])
                          for one in shown["changes"][0]["findings"]])
        self.assertEqual(("3.01", "3.010"), (shown["measured"][0]["value"], shown["measured"][0]["shown"]))

    def test_changes_new_material_quote_is_new_source_dated_by_first_seen(self):
        record = {**self.record(1), "version": 2, "previous_version": 1}
        record["reported"] = record["reported"] + [{"member": self.core, "quote": "distillate output was strong",
                                                    "period": fakes.PERIOD}]
        self.write(2, record)
        shown = self.view(2)
        self.assertEqual("verified", shown["reported"][-1]["state"])
        self.assertEqual(["new_source"], reasons(shown["changes"]))
        self.assertEqual(fakes.SEEN.isoformat(), shown["changes"][0]["on"])  # not the 4 Nov Published
        self.assertEqual([{"member": self.core, "title": fakes.CORE_TITLE, "quote": "distillate output was strong"}],
                         shown["changes"][0]["findings"])
        self.assertEqual(f"New source: {fakes.CORE_TITLE}.", shown["changes"][0]["what"])
        self.assertEqual({key: shown["changes"][0][key] for key in ("reason", "on", "what")}, shown["update"])

    def test_changes_new_source_from_a_repinned_report_dated_by_that_version(self):
        entry = self.core.removeprefix("inbox:")
        sha = fakes.repin_member(self.folders, entry, excerpt=fakes.CORE_EXCERPT.replace(
            "was strong.", "was strong and exports rose."))
        record = self.next_version(3)
        record["members"][0]["content_sha256"] = sha
        record["reported"].append({"member": self.core, "quote": "exports rose", "period": fakes.PERIOD})
        self.write(3, record)
        shown = self.view(3)
        versions = event_links.held_versions(self.folders.inbox, entry)[2]
        self.assertEqual((2, versions[1]["first_seen_at"], fakes.SEEN.isoformat()),
                         (shown["members"][0]["version"], shown["members"][0]["updated_at"],
                          shown["members"][0]["first_seen_at"]))
        self.assertEqual(["new_source"], reasons(shown["changes"]))
        self.assertEqual(versions[1]["first_seen_at"], shown["changes"][0]["on"])  # not the entry's first sighting
        self.assertNotEqual(fakes.SEEN.isoformat(), shown["changes"][0]["on"])

    def test_changes_repinned_member_same_quotes_is_nothing(self):
        before = self.summary()
        for case, change in (("excerpt", {"excerpt": fakes.CORE_EXCERPT.replace(": ", ":  ")}),
                             ("link", {"link": fakes.LINKS["core"] + "?utm_source=feed"})):
            with self.subTest(case=case):
                self.folders = fakes.write_event_world(Path(self.temp.name) / case)
                sha = fakes.repin_member(self.folders, self.core.removeprefix("inbox:"), **change)
                record = self.next_version(3)
                record["members"][0]["content_sha256"] = sha
                self.write(3, record)
                shown = self.view(3)
                self.assertEqual(("verified", 2), (shown["members"][0]["state"], shown["members"][0]["version"]))
                self.assertEqual({"verified"}, {entry["state"] for entry in shown["reported"]})
                self.assertEqual([], shown["changes"])
                after = self.summary()
                self.assertEqual((before["placed_at"], before["update"]), (after["placed_at"], after["update"]))
                self.assertEqual(3, after["version"])

    def test_changes_quote_spacing_or_typography_only_is_nothing(self):
        self.assertEqual(view_model.quote_key("refiners' runs stayed \"high\" - between"),
                         view_model.quote_key(" Refiners’  runs\tstayed “high” — between "))
        self.assertNotEqual(view_model.quote_key("runs stayed high"), view_model.quote_key("runs stayed higher"))
        entry = self.core.removeprefix("inbox:")
        plain = fakes.repin_member(self.folders, entry, excerpt="SYNTHETIC excerpt: refiners' runs stayed \"high\" - "
                                                                "between May and September.")
        curly = fakes.repin_member(self.folders, entry, excerpt="SYNTHETIC excerpt: Refiners’  runs stayed "
                                                                "“high” — between May and September.")
        for number, sha, quote in ((3, plain, "refiners' runs stayed \"high\" - between"),
                                   (4, curly, "Refiners’  runs stayed “high” — between")):
            record = self.next_version(number)
            record["members"][0]["content_sha256"] = sha
            record["reported"][0]["quote"] = quote
            self.write(number, record)
        self.assertEqual(["new_source"], reasons(self.view(3)["changes"]))  # other words: a new source
        shown = self.view(4)
        self.assertEqual(("verified", "verified"), (shown["members"][0]["state"], shown["reported"][0]["state"]))
        self.assertEqual([], shown["changes"])  # the same words, typed otherwise

    def test_changes_added_member_with_known_quote_is_nothing(self):
        wto = self.wto_entry()  # another publisher's report, here repeating the core report's words
        sha = fakes.repin_member(self.folders, wto, excerpt=WTO_EXCERPT)
        record = self.next_version(3)
        record["members"].append({"ref": f"inbox:{wto}", "content_sha256": sha, "role": "core"})
        record["reported"].append({"member": f"inbox:{wto}", "quote": fakes.QUOTE, "period": fakes.PERIOD})
        self.write(3, record)
        shown = self.view(3)
        self.assertEqual(("verified", "verified"), (shown["members"][-1]["state"], shown["reported"][-1]["state"]))
        self.assertEqual([], shown["changes"])

    def wto_entry(self) -> str:
        return next(item["id"] for item in event_inbox.inbox_view(self.folders.inbox)["items"]
                    if item["source"] == "wto-news")

    def test_changes_unverified_new_quote_is_nothing(self):
        for case, edit in (("not in the report", lambda record: record["reported"].append(
                               {"member": self.core, "quote": "refiners exported record volumes",
                                "period": fakes.PERIOD})),
                           ("report held at another version", lambda record: (
                               record["members"].append({"ref": f"inbox:{self.wto_entry()}",
                                                         "content_sha256": "e" * 64, "role": "core"}),
                               record["reported"].append({"member": f"inbox:{self.wto_entry()}",
                                                          "quote": "SYNTHETIC trade excerpt",
                                                          "period": "SYNTHETIC"})))):
            with self.subTest(case=case):
                record = self.next_version(3)
                edit(record)
                self.write(3, record)
                shown = self.view(3)
                self.assertEqual("cannot_be_verified", shown["reported"][-1]["state"])
                self.assertEqual([], shown["changes"])

    def test_changes_newer_snapshot_same_values_is_nothing(self):
        before = self.summary()
        again = self.copy_snapshot(self.newer, datetime(2026, 11, 19, 6, tzinfo=timezone.utc))
        record = self.next_version(3)
        self.cite(record, "price", again)
        self.write(3, record)
        shown = self.view(3)
        self.assertEqual("2026-11-19T06:00:00+00:00", shown["measured"][0]["retrieved_at"])
        self.assertEqual([], shown["changes"])
        self.assertEqual([], self.view(2)["newer_held"])  # requested again, the same prices: no hint
        after = self.summary()
        self.assertEqual((before["placed_at"], before["update"]), (after["placed_at"], after["update"]))

    def test_changes_wording_only_is_nothing(self):
        before = self.summary()
        record = self.next_version(3)
        record["title"] = "U.S. refineries: run rates stay high as output shifts to distillates"
        record["explanations"][0] = {"text": "Refiners may be favouring diesel yields", "stated_by": []}
        record["not_measured"][0]["why"] = "The weekly utilization series was refused at retrieval"
        record["links"]["fuels"] = ["#prices"]
        record["reported"][0]["period"] = "May and September"
        self.write(3, record)
        index = self.folders.events / fakes.EVENT_ID / "index.json"
        data = json.loads(index.read_bytes().decode("utf-8"))
        data["versions"][2]["reviewed_on"] = "2026-11-21"
        index.write_bytes((json.dumps(data, indent=1) + "\n").encode("utf-8"))
        self.assertEqual([], self.view(3)["changes"])
        after = self.summary()
        self.assertEqual((before["placed_at"], before["update"]), (after["placed_at"], after["update"]))


class Summaries(World):
    def test_summary_cited_by_version_lists_each_versions_cites(self):
        summary = self.summary()
        self.assertEqual(SUMMARY_KEYS, set(summary))
        v1 = [{"series": series, "snapshot": self.older, "observed": fakes.OLDER_OBSERVED}
              for series in (fakes.DIESEL, fakes.GASOLINE)]
        v2 = [{"series": series, "snapshot": self.newer, "observed": fakes.NEWER_OBSERVED}
              for series in (fakes.DIESEL, fakes.GASOLINE)] + \
             [{"series": series, "snapshot": self.weekly, "observed": fakes.WEEK_ENDING}
              for series in (fakes.DISTILLATE, fakes.GROSS_INPUTS, fakes.CAPACITY)]
        self.assertEqual([{"version": 1, "cites": v1}, {"version": 2, "cites": v2}], summary["cited_by_version"])
        self.assertEqual(v2, summary["cites"])
        self.assertEqual((fakes.EVENT_ID, "fuels", 2, 2, "/events/event/refinery-runs-and-distillate", True),
                         (summary["id"], summary["domain"], summary["version"], summary["versions"], summary["path"],
                          summary["verifies"]))
        self.assertEqual([{"entry_id": ref.removeprefix("inbox:"), "role": role, "state": "verified", "title": title}
                          for ref, role, title in ((self.core, "core", fakes.CORE_TITLE),
                                                   (self.second, "core", fakes.SECOND_TITLE),
                                                   (self.background, "background", fakes.BACKGROUND_TITLE))],
                         summary["members"])

    def test_summary_placed_by_update_else_newest_core_published(self):
        summary = self.summary()
        self.assertEqual((fakes.NEWER_RETRIEVED.isoformat(), "update"),
                         (summary["placed_at"], summary["placed_basis"]))
        self.assertEqual(self.view(2)["update"], summary["update"])
        self.folders = fakes.write_event_world(Path(self.temp.name) / "first", v2=False)
        summary = self.summary()
        self.assertEqual(("2026-11-05T14:00:00+00:00", "published", None),  # the second core report, 5 Nov
                         (summary["placed_at"], summary["placed_basis"], summary["update"]))
        record = self.record(1)
        record["members"][1]["role"] = "background"
        self.write(1, record)
        self.assertEqual("2026-11-04T14:00:00+00:00", self.summary()["placed_at"])  # a background report never places

    def test_summary_placement_never_moves_earlier(self):
        record = self.next_version(3)  # a new source dated by its 16 Nov sighting, after v2's 18 Nov update
        record["reported"].append({"member": self.core, "quote": "distillate output was strong",
                                   "period": fakes.PERIOD})
        self.write(3, record)
        self.assertEqual(["new_source"], reasons(self.view(3)["changes"]))
        summary = self.summary()
        self.assertEqual((fakes.NEWER_RETRIEVED.isoformat(), "update", "new_observation"),
                         (summary["placed_at"], summary["placed_basis"], summary["update"]["reason"]))
        # A core report published on 18 Nov, after the core member was first seen on 16 Nov: the new source dated by
        # that sighting is earlier than the newest core Published, which keeps the place.
        self.folders = fakes.write_event_world(Path(self.temp.name) / "late")
        added = fakes.refresh_inbox(
            self.folders, datetime(2026, 11, 20, 9, tzinfo=timezone.utc),
            eia=((*LATER, "Wed, 18 Nov 2026 14:00:00 GMT", "SYNTHETIC excerpt: a later report."),))
        record = {**self.record(1), "version": 2, "previous_version": 1}
        record["members"] = record["members"] + [{**added[LATER[0]], "role": "core"}]
        record["reported"] = record["reported"] + [{"member": self.core, "quote": "distillate output was strong",
                                                    "period": fakes.PERIOD}]
        self.write(2, record)
        summary = self.summary()
        self.assertEqual(("new_source", fakes.SEEN.isoformat()), (summary["update"]["reason"], summary["update"]["on"]))
        self.assertEqual(("2026-11-18T14:00:00+00:00", "published"), (summary["placed_at"], summary["placed_basis"]))

    def test_summary_chain_is_the_latest_versions_link_with_the_chains_path(self):
        self.assertEqual({"id": "eia-refinery-runs", "version": 2, "path": "/events/chains/eia-refinery-runs"},
                         self.summary()["chain"])
        record = self.next_version(3)  # a link changes no reason, and the latest version's link is the one given
        record["links"]["chain"] = {"id": "synthetic-other-chain", "version": 1}
        self.write(3, record)
        self.assertEqual([], self.view(3)["changes"])
        self.assertEqual({"id": "synthetic-other-chain", "version": 1, "path": "/events/chains/synthetic-other-chain"},
                         self.summary()["chain"])

    def test_summary_times_are_the_latest_versions_verified_ones(self):
        # v2: its core reports' Published (4 and 5 Nov; the background report of 2 Nov is not one), its newer prices of
        # 11 Nov, its weekly figures for the week ending 6 Nov and the newest retrieval it cites (the prices', 18 Nov).
        self.assertEqual(self.summary()["times"], {
            "published": {"first": "2026-11-04T14:00:00+00:00", "last": "2026-11-05T14:00:00+00:00", "count": 2},
            "observed": {"price": fakes.NEWER_OBSERVED, "weekly": fakes.WEEK_ENDING},
            "retrieved": fakes.NEWER_RETRIEVED.isoformat()})
        # v1's own prices (3 Nov, retrieved 7 Nov) are no time of the latest version; alone, they are its times.
        self.assertNotIn(fakes.OLDER_RETRIEVED.isoformat(), json.dumps(self.summary()["times"]))
        self.folders = fakes.write_event_world(Path(self.temp.name) / "first", v2=False)
        self.assertEqual(self.summary()["times"], {
            "published": {"first": "2026-11-04T14:00:00+00:00", "last": "2026-11-05T14:00:00+00:00", "count": 2},
            "observed": {"price": fakes.OLDER_OBSERVED, "weekly": None},
            "retrieved": fakes.OLDER_RETRIEVED.isoformat()})

    def test_summary_times_leave_out_what_does_not_verify(self):
        record = self.record(2)
        record["measured"][0]["observed"] = "2026-11-13"  # Diesel on a day the snapshot holds no value for.
        self.write(2, record)
        self.assertEqual(["cannot_be_verified"] + ["verified"] * 4, [entry["state"] for entry in self.view()["measured"]])
        self.assertEqual(self.summary()["times"]["observed"], {"price": fakes.NEWER_OBSERVED,  # Gasoline's 11 Nov.
                                                               "weekly": fakes.WEEK_ENDING})
        newer = self.folders.fuels_snapshots / f"{self.newer}.json"
        newer.write_bytes(newer.read_bytes() + b" ")  # No price snapshot verifies now: the weekly retrieval is the latest.
        times = self.summary()["times"]
        self.assertEqual((times["observed"], times["retrieved"]),
                         ({"price": None, "weekly": fakes.WEEK_ENDING}, WEEKLY_RETRIEVED))
        weekly = self.folders.fuels_weekly / f"{self.weekly}.json"
        weekly.write_bytes(weekly.read_bytes() + b" ")
        record["members"][0]["content_sha256"] = record["members"][1]["content_sha256"] = "f" * 64
        self.write(2, record)
        self.assertEqual(self.summary()["times"], {"published": {"first": None, "last": None, "count": 0},
                                                   "observed": {"price": None, "weekly": None}, "retrieved": None})

    def test_identical_reads_give_identical_summaries(self):
        before = tree(self.root)
        self.assertEqual(view_model.summaries(self.folders), view_model.summaries(self.folders))
        self.assertEqual(self.view(2), self.view(2))
        self.assertEqual(view_model.check(self.folders, fakes.EVENT_ID),
                         view_model.check(self.folders, fakes.EVENT_ID))
        self.assertEqual(before, tree(self.root))
        found = view_model.summaries(self.folders)
        self.assertEqual(("manual-events-0.1", False), (found["view_version"], found["provider_called"]))

    def test_refused_event_listed_with_its_problem(self):
        index = self.folders.events / fakes.EVENT_ID / "index.json"
        data = json.loads(index.read_bytes().decode("utf-8"))
        data["versions"][1]["sha256"] = "0" * 64
        index.write_bytes((json.dumps(data, indent=1) + "\n").encode("utf-8"))
        found = view_model.summaries(self.folders)
        self.assertEqual([], found["events"])
        self.assertEqual([fakes.EVENT_ID], [row["id"] for row in found["refused"]])
        self.assertIn("does not match the SHA-256 its index records", found["refused"][0]["problem"])
        with self.assertRaises(view_model.EventRefused) as refused:
            self.view()
        self.assertEqual((500, found["refused"][0]["problem"]), (refused.exception.status, refused.exception.message))


class Reading(World):
    def test_view_shape_and_versions(self):
        shown = self.view()
        self.assertEqual(("manual-event-view-0.1", False, fakes.EVENT_ID, 2, 2),
                         (shown["view_version"], shown["provider_called"], shown["id"], shown["version"],
                          shown["latest"]))
        self.assertEqual([{"version": 1, "published_on": "2026-11-16", "reviewed_on": None},
                          {"version": 2, "published_on": "2026-11-19", "reviewed_on": None}], shown["versions"])
        self.assertEqual({"member": self.core, "at": "2026-11-04T14:00:00+00:00", "at_basis": "published",
                          "state": "verified"}, shown["anchor"])
        self.assertEqual(self.record(2)["not_measured"], shown["not_measured"])
        self.assertEqual(self.record(2)["links"], shown["links"])
        first = self.view(1)
        self.assertEqual((1, 2, 2), (first["version"], first["latest"], len(first["measured"])))
        self.assertEqual(["Newer data is held: new prices through 11 Nov 2026 since this version was pinned."],
                         first["newer_held"])
        self.assertEqual([], shown["newer_held"])
        for version in (0, 3):
            with self.subTest(version=version), self.assertRaises(view_model.EventRefused) as refused:
                self.view(version)
            self.assertEqual(404, refused.exception.status)
        with self.assertRaises(view_model.EventRefused) as refused:
            view_model.view(self.folders, "no-such-event")
        self.assertEqual(404, refused.exception.status)

    def test_newer_weekly_snapshot_is_said_and_moves_nothing(self):
        before = self.summary()
        weekly = self.folders.fuels_weekly
        self.copy_snapshot(self.weekly, datetime(2026, 11, 19, 15, tzinfo=timezone.utc), folder=weekly)
        self.assertEqual([], self.view(2)["newer_held"])  # requested again, no later week: nothing newer
        self.copy_snapshot(self.weekly, datetime(2026, 11, 20, 15, tzinfo=timezone.utc), folder=weekly,
                           append=((fakes.DISTILLATE, "2026-11-13", "115000"),))
        self.assertEqual(["Newer data is held: new weekly figures through the week ending 13 Nov 2026, retrieved on "
                          "20 Nov 2026, since this version was pinned."], self.view(2)["newer_held"])
        self.assertEqual(["Newer data is held: new prices through 11 Nov 2026 since this version was pinned."],
                         self.view(1)["newer_held"])  # v1 cites no weekly figure
        after = self.summary()
        self.assertEqual((before["placed_at"], before["update"]), (after["placed_at"], after["update"]))

    def test_check_refuses_quote_not_in_pinned_version(self):
        found = view_model.check(self.folders, fakes.EVENT_ID)
        self.assertEqual((True, [], False), (found["complete"], found["refusals"], found["provider_called"]))
        self.assertIs(False, view_model.check(self.folders, "no-such-event")["provider_called"])
        self.assertEqual([[], ["new_observation"]], [reasons(version["changes"]) for version in found["versions"]])
        self.assertEqual([1, 2], [version["version"] for version in found["versions"]])
        record = self.record(2)
        record["reported"][0]["quote"] = "refinery runs stayed very high"
        self.write(2, record)
        found = view_model.check(self.folders, fakes.EVENT_ID)
        self.assertFalse(found["complete"])
        self.assertEqual(1, len(found["refusals"]))
        self.assertIn(f"{fakes.EVENT_ID}/v2.json: reported[0]: ", found["refusals"][0])
        self.assertIn("quote", found["refusals"][0])
        record["reported"][0]["quote"], record["reported"][1]["period"] = fakes.QUOTE, "between June and August"
        self.write(2, record)
        refusals = view_model.check(self.folders, fakes.EVENT_ID)["refusals"]
        self.assertEqual(1, len(refusals))
        self.assertIn("v2.json: reported[1]: ", refusals[0])
        self.assertIn("period", refusals[0])

    def test_the_command_prints_the_check_and_exits_one_when_incomplete(self):
        def run() -> tuple[int, dict]:
            out = io.StringIO()
            argv = ["events", "check", fakes.EVENT_ID, "--events", str(self.folders.events),
                    "--inbox", str(self.folders.inbox), "--snapshots", str(self.folders.fuels_snapshots),
                    "--weekly-snapshots", str(self.folders.fuels_weekly)]
            with contextlib.redirect_stdout(out), unittest.mock.patch.object(sys, "argv", ["second_order", *argv]):
                code = cli.main()
            return code, json.loads(out.getvalue())
        code, found = run()
        self.assertEqual((0, True), (code, found["complete"]))
        self.assertEqual(["new_observation"], reasons(found["versions"][1]["changes"]))
        record = self.record(1)
        record["reported"][0]["quote"] = "refinery runs stayed very high"
        self.write(1, record)
        code, found = run()
        self.assertEqual((1, False), (code, found["complete"]))

    def test_no_crack_key_anywhere_in_view(self):
        def walk(value, where: str) -> None:
            if isinstance(value, dict):
                for key, item in value.items():
                    self.assertNotIn("crack", key.lower(), f"{where}.{key}")
                    if key == "links" and where == "view":
                        links(item)
                    else:
                        walk(item, f"{where}.{key}")
            elif isinstance(value, list):
                for position, item in enumerate(value):
                    walk(item, f"{where}[{position}]")
            elif isinstance(value, str):
                self.assertNotIn("crack", value.lower(), where)

        def links(block: dict) -> None:  # only a chain's title may name the crack, the way the spec links to it
            for key, item in block.items():
                if key == "chain":
                    for field, text in item.items():
                        if field != "title":
                            walk(text, f"links.chain.{field}")
                else:
                    walk(item, f"links.{key}")

        for version in (1, 2):
            shown = self.view(version)
            walk(shown, "view")
            self.assertIn("#barrel", shown["links"]["fuels"])
        walk(view_model.summaries(self.folders), "summaries")
        walk(view_model.check(self.folders, fakes.EVENT_ID), "check")



class NewerWeeklyFile(unittest.TestCase):
    """The "newer data is held" line beside a full weekly file and a newer distillate-stocks-only file (`fuels refresh
    --weekly-only --series`, SYNTHETIC): a later week is said only for a series the version cites."""

    def setUp(self):
        from second_order import fuels_weekly_snapshots
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name) / "weekly"
        self.full_id, _ = fuels_weekly_fakes.write_mixed_store(folder)
        self.held = {"prices": {"state": "missing", "problem": None, "snapshots": []},
                     "weekly": fuels_weekly_snapshots.load_weekly(folder)}

    def newer(self, series: str) -> list[str]:
        from second_order import manual_event_view
        record = {"measured": [{"kind": "weekly", "series": series, "snapshot": self.full_id, "observed": "2026-11-06"}]}
        return manual_event_view._newer_held(record, self.held)

    def test_a_later_week_of_a_series_the_version_does_not_cite_is_not_said(self):
        self.assertEqual(self.newer("WGTSTUS1"), [])

    def test_a_later_week_of_a_cited_series_is_said(self):
        from second_order import manual_event_words
        self.assertEqual(self.newer("WDISTUS1"), [manual_event_words.weekly_line("2026-11-13", "2026-11-19")])


class NewerPriceFile(unittest.TestCase):
    """The "newer data is held" lines beside a newer price snapshot (SYNTHETIC, in memory, every price 1.000 on 11 Nov
    in the cited one): only the price series the version cites are compared, counted and said not to be compared."""
    DIESEL, GASOLINE, BRENT, WTI, HENRY_HUB = (fuels_sources.SERIES[role] for role in
                                                ("diesel", "gasoline", "brent", "wti", "henry_hub"))
    LATER, REVISED = [["2026-11-11", "1.000"], ["2026-11-12", "1.100"]], [["2026-11-11", "1.200"]]
    NEW, ONE_REVISED = ("Newer data is held: new prices through 12 Nov 2026 since this version was pinned.",
                        "Newer data is held: EIA revised 1 price already held, on 11 Nov 2026.")

    def newer(self, cited: tuple[str, ...], later: dict) -> list[str]:
        """_newer_held for a version citing ``cited``, beside a later snapshot with ``later``'s rows by series (None:
        not stored)."""
        def snapshot(name: str, rows: dict) -> dict:
            return {"snapshot_id": name * 32, "retrieved_at": f"2026-11-{name}T06:00:00+00:00", "retrieved_on": None,
                    "series": {series: {"state": "refused", "observations": []} if found is None else
                               {"state": "stored", "observations": found} for series, found in rows.items()}}
        rows = {series: [["2026-11-11", "1.000"]] for series in fuels_sources.SERIES.values()}
        older, newer = snapshot("18", rows), snapshot("20", {**rows, **later})
        held = {"prices": {"state": "verified", "problem": None, "snapshots": [older, newer]},
                "weekly": {"state": "missing", "problem": None, "snapshots": []}}
        return view_model._newer_held({"measured": [{"kind": "price", "series": series, "snapshot": "18" * 32,
                                                     "observed": "2026-11-11"} for series in cited]}, held)

    def test_only_the_cited_prices_are_compared_and_counted(self):
        self.assertEqual(self.newer((self.DIESEL,), {self.BRENT: self.LATER, self.GASOLINE: self.REVISED,
                                                     self.WTI: self.LATER, self.HENRY_HUB: self.LATER}), [])
        self.assertEqual(self.newer((self.DIESEL,), {self.DIESEL: self.REVISED, self.BRENT: self.REVISED}),
                         [self.ONE_REVISED])
        self.assertEqual(self.newer((self.DIESEL, self.GASOLINE), {
            self.DIESEL: self.LATER, self.GASOLINE: self.REVISED, self.BRENT: self.LATER + [["2026-11-13", "1.200"]]}),
            [self.NEW, self.ONE_REVISED])  # through diesel's 12 Nov, not Brent's 13 Nov

    def test_only_a_cited_price_is_said_not_compared(self):
        self.assertEqual(self.newer((self.DIESEL,), {self.DIESEL: self.LATER, self.GASOLINE: None}), [self.NEW])
        self.assertEqual(self.newer((self.DIESEL, self.GASOLINE), {self.DIESEL: self.LATER, self.GASOLINE: None}),
                         [self.NEW, "Not compared: New York Harbor gasoline is not stored in both snapshots."])


if __name__ == "__main__":
    unittest.main()
