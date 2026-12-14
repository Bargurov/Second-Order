"""A manual event on the Events home (desk_events): one event row in place of its reports' rows, each report kept inside
it as the Desk built it. The reports are SYNTHETIC rows in the pool's shape (test_desk_news.report) under the real
registry's publishers; the events are SYNTHETIC summaries in manual_event_view.summaries' shape, except the refused one
and the one with a member held at another SHA-256, which are the manual event fakes' world in a temporary folder (a
version file broken, or a version added)."""
from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import manual_event_fakes  # noqa: E402
from second_order import (desk_events, event_inbox, inbox_archive, manual_event_view, manual_events,  # noqa: E402
                          news_registry, news_reports)
from second_order.desk_news import news_area  # noqa: E402
from test_desk_news import DAY, DESK_NOW, HOUR, inputs, report  # noqa: E402

EVENT = "synthetic-refinery-event"
RUNS = "Synthetic refinery runs stayed high across the coastal region"
SHARE = "Synthetic distillate share of refinery output grew"
NOTICE = "Synthetic trade notice on fuel exports"
OTHER = "Synthetic statement"
ABSENT = "eia-todayinenergy:" + "0" * 20  # An entry no report of the pool holds.
UPDATE = {"reason": "new_observation", "on": "2026-11-14T05:56:00+00:00",
          "what": "New observation: SYNTHETIC diesel through 11 Nov 2026."}
EVENT_KEYS = ["id", "record", "entry_id", "source", "publisher", "short_name", "title", "at", "at_basis", "undated",
              "topics", "region", "path", "version", "versions", "update", "times", "chain", "members", "background",
              "faults"]


def reports() -> dict:
    """A core report of the window repeated by VOA, a core report of 20 days ago (Older events), a WTO background report
    and a Fed statement that is no member."""
    return {"core": report("eia-todayinenergy", RUNS, at=DESK_NOW - 3 * DAY),
            "older_core": report("eia-todayinenergy", SHARE, at=DESK_NOW - 20 * DAY),
            "background": report("wto-news", NOTICE, at=DESK_NOW - 5 * DAY),
            "repeat": report("voa-news", RUNS, at=DESK_NOW - 3 * DAY + 2 * HOUR),
            "other": report("fed-monetary", OTHER, at=DESK_NOW - DAY)}


def summary(*members: tuple, placed_at: str | None, update: dict | None = None, verifies: bool = True,
            version: int = 1, versions: int = 1) -> dict:
    """An event as manual_event_view.summaries lists it. Each member is (a report or an entry id, its role[, its
    state]); the state is verified unless given, and a verified member carries a title (its report's, or one made up for
    an entry id)."""
    lines = []
    for row, role, *rest in members:
        state = rest[0] if rest else manual_event_view.VERIFIED
        entry = row if isinstance(row, str) else row["entry_id"]
        made_up = f"SYNTHETIC report {entry}" if isinstance(row, str) else row["title"]
        title = made_up if state == manual_event_view.VERIFIED else None
        lines.append({"entry_id": entry, "role": role, "state": state, "title": title})
    cites = [{"series": "EER_EPD2DXL0_PF4_Y35NY_DPG", "snapshot": "a" * 64, "observed": "2026-11-11"}]
    return {"id": EVENT, "title": "SYNTHETIC: refinery runs and a shift to middle distillates", "domain": "fuels",
            "version": version, "versions": versions, "path": f"/events/event/{EVENT}", "members": lines,
            "placed_at": placed_at, "placed_basis": "update" if update else "published", "update": update,
            "times": {"published": {"first": placed_at, "last": placed_at, "count": 1 if placed_at else 0},
                      "observed": {"price": "2026-11-11", "weekly": None}, "retrieved": UPDATE["on"]},
            "chain": {"id": "eia-refinery-runs", "version": 2, "path": "/events/chains/eia-refinery-runs"},
            "verifies": verifies, "cites": cites,
            "cited_by_version": [{"version": number, "cites": cites} for number in range(1, versions + 1)]}


def the_event(rows: dict) -> dict:
    """The world's event: the two core reports, on both sides of the window, and the WTO report as background, placed by
    the newer core report."""
    return summary((rows["core"], "core"), (rows["older_core"], "core"), (rows["background"], "background"),
                   placed_at=rows["core"]["at"])


def area(rows: dict, *events: dict, problem: str | None = None) -> dict:
    return news_area(replace(inputs(*rows.values()), events=list(events), events_problem=problem))


def ids(listed: list[dict]) -> list[str]:
    return [item["id"] for item in listed]


def event_row(shown: dict) -> dict:
    (found,) = [item for item in shown["items"] + shown["older"] if item["record"] == "event"]
    return found


class EventRow(unittest.TestCase):
    def test_members_leave_items_and_older_one_event_row_remains(self):  # Review Focus 2
        rows = reports()
        before = area(rows)
        self.assertEqual((ids(before["items"]), ids(before["older"])),
                         ([rows["other"]["entry_id"], rows["core"]["entry_id"], rows["background"]["entry_id"]],
                          [rows["older_core"]["entry_id"]]))
        shown = area(rows, the_event(rows))
        # The event is placed by its newer core report, in the feed; neither core report is a row of its own, in the
        # feed or under Older events, and the VOA repeat stays under the report it repeats.
        self.assertEqual((ids(shown["items"]), ids(shown["older"])), ([rows["other"]["entry_id"], f"event:{EVENT}"], []))
        event = event_row(shown)
        self.assertEqual((event["at"], event["at_basis"], event["undated"]), (rows["core"]["at"], "published", False))
        self.assertEqual([row["entry_id"] for row in event["members"]],
                         [rows["core"]["entry_id"], rows["older_core"]["entry_id"]])
        self.assertEqual([row["entry_id"] for row in event["background"]], [rows["background"]["entry_id"]])

    def test_member_keeps_its_also_reports(self):
        rows = reports()
        core = event_row(area(rows, the_event(rows)))["members"][0]
        self.assertEqual(core["also"], [{"publisher": "Voice of America", "short_name": "Voice of America",
                                         "at": rows["repeat"]["at"], "link": rows["repeat"]["link"],
                                         "basis": "same_headline"}])

    def test_member_item_unchanged_inside_event(self):
        rows = reports()
        before = area(rows)
        alone = {item["id"]: item for item in before["items"] + before["older"]}
        event = event_row(area(rows, the_event(rows)))
        # The very item the Desk built for each report on its own row: its actions, its time, its also.
        self.assertEqual(event["members"], [alone[rows["core"]["entry_id"]], alone[rows["older_core"]["entry_id"]]])
        self.assertEqual(event["background"], [alone[rows["background"]["entry_id"]]])
        self.assertEqual({(row["triage"], row["analyze"]) for row in event["members"]}, {(True, True)})

    def test_event_in_older_when_placed_before_window(self):  # Review Focus 2
        rows = reports()
        older = summary((rows["older_core"], "core"), (rows["core"], "background"), placed_at=rows["older_core"]["at"])
        shown = area(rows, older)
        # Placed by its only core report, 20 days ago: under Older events, once; its background report of the window
        # leaves the feed with it.
        self.assertEqual((ids(shown["items"]), ids(shown["older"])),
                         ([rows["other"]["entry_id"], rows["background"]["entry_id"]], [f"event:{EVENT}"]))
        event = event_row(shown)
        self.assertEqual((event["at"], [row["entry_id"] for row in event["members"]],
                          [row["entry_id"] for row in event["background"]]),
                         (rows["older_core"]["at"], [rows["older_core"]["entry_id"]], [rows["core"]["entry_id"]]))

    def test_not_held_member_listed_with_state(self):  # Review Focus 1
        rows = reports()
        unlisted = "eia-todayinenergy:" + "1" * 20
        event = event_row(area(rows, summary(
            (rows["core"], "core"), (ABSENT, "core", manual_event_view.CANNOT), (unlisted, "core"),
            (rows["background"], "background"), placed_at=rows["core"]["at"])))
        # A member this machine does not hold is its entry id, its role and its state, with no item: no action bound to
        # another version. A verified member the feed does not list says so.
        self.assertEqual(event["members"][1:], [
            {"entry_id": ABSENT, "role": "core", "state": "cannot_be_verified", "title": None, "item": None},
            {"entry_id": unlisted, "role": "core", "state": "not_listed", "title": f"SYNTHETIC report {unlisted}",
             "item": None}])
        self.assertEqual((event["members"][0]["entry_id"], event["background"][0]["entry_id"]),
                         (rows["core"]["entry_id"], rows["background"]["entry_id"]))
        self.assertEqual(event["faults"], [])

    def test_a_member_that_cannot_be_verified_leaves_its_row_and_its_line_carries_the_item(self):  # Review Focus 1
        rows = reports()
        alone = area(rows)
        found = {item["id"]: item for item in alone["items"] + alone["older"]}
        shown = area(rows, summary((rows["core"], "core", manual_event_view.CANNOT), (rows["older_core"], "core"),
                                   (rows["background"], "background"), placed_at=rows["older_core"]["at"]))
        # Placed by its only verified core report, under Older events. The core report of the window, repeated by VOA,
        # is no row of its own: inside the event, its state and the very item the feed built for it, with its also.
        self.assertEqual((ids(shown["items"]), ids(shown["older"])), ([rows["other"]["entry_id"]], [f"event:{EVENT}"]))
        event = event_row(shown)
        self.assertEqual(event["members"][0], {"entry_id": rows["core"]["entry_id"], "role": "core",
                                               "state": "cannot_be_verified", "title": None,
                                               "item": found[rows["core"]["entry_id"]]})
        self.assertEqual([also["short_name"] for also in event["members"][0]["item"]["also"]], ["Voice of America"])
        # The facets still find the event through that report and its also, under Older events where it now is.
        publishers = {row["short_name"]: (row["count"], row["older"]) for row in shown["facets"]["publishers"]}
        self.assertEqual(publishers, {"EIA": (0, 1), "WTO": (0, 1), "Voice of America": (0, 1),
                                      "Federal Reserve": (1, 0)})
        self.assertEqual(shown["facets"]["types"], {"official": 1, "news": 0, "company": 0})

    def test_a_member_held_at_another_sha256_leaves_its_row_and_is_counted(self):  # Review Focus 1
        """The manual event fakes' world, read on 19 Nov through manual_event_view.summaries, with a v3 that adds the WTO
        entry as background pinned at a content SHA-256 this machine never held: it does not verify, and its report,
        listed in the feed, is no row of its own."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        folders = manual_event_fakes.write_event_world(Path(folder.name))
        view = event_inbox.inbox_view(folders.inbox)
        wto = next(item for item in view["items"] if item["source"] == "wto-news")
        never_held = inbox_archive.content_sha256({**wto, "excerpt": "SYNTHETIC: a version this machine never held."})
        record = json.loads((folders.events / manual_event_fakes.EVENT_ID / "v2.json").read_bytes().decode("utf-8"))
        manual_event_fakes.write_event_version(folders, manual_event_fakes.EVENT_ID, 3, {
            **record, "version": 3, "previous_version": 2,
            "members": record["members"] + [{"ref": f"inbox:{wto['id']}", "content_sha256": never_held,
                                             "role": "background"}]})
        events, problem = desk_events.summaries_of(folders)
        self.assertEqual(problem, None)
        (line,) = [member for member in events[0]["members"] if member["entry_id"] == wto["id"]]
        self.assertEqual(line["state"], manual_event_view.CANNOT)
        pool = news_reports.assemble(view, {"items": [], "retained": [], "sources": []}, news_registry.PUBLISHERS)
        world = inputs(*pool["reports"].values(), now=datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc))
        alone, shown = news_area(world), news_area(replace(world, events=events))
        own = next(item for item in alone["items"] + alone["older"] if item["id"] == wto["id"])
        self.assertNotIn(wto["id"], ids(shown["items"]) + ids(shown["older"]))
        event = event_row(shown)
        self.assertEqual(event["background"][-1], {"entry_id": wto["id"], "role": "background",
                                                   "state": "cannot_be_verified", "title": None, "item": own})
        counted = {row["short_name"]: (row["count"], row["older"]) for row in shown["facets"]["publishers"]}
        self.assertEqual(counted["WTO"], (1, 0))  # Through the event, the WTO report's only place now.
        self.assertIn("trade", [topic["interest"] for topic in event["topics"]])

    def test_refused_event_members_stay_rows_and_problem_line(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        folders = manual_event_fakes.write_event_world(Path(folder.name))
        (folders.events / manual_event_fakes.EVENT_ID / "v2.json").write_bytes(b"not json")
        refusal = manual_events.load_events(folders.events)[1][manual_event_fakes.EVENT_ID]
        events, problem = desk_events.summaries_of(folders)
        expected = (f"The manual event {manual_event_fakes.EVENT_ID} could not be read: {refusal.rstrip('.')}. Its "
                    "reports are listed on their own rows.")
        self.assertEqual((events, problem), ([], expected))
        rows = reports()
        shown = area(rows, *events, problem=problem)
        self.assertEqual((ids(shown["items"]), ids(shown["older"])), (ids(area(rows)["items"]), ids(area(rows)["older"])))
        self.assertEqual(shown["events_problem"], expected)
        # A folder that cannot be read at all: one line with the exception's class, never its text.
        with patch.object(manual_event_view, "summaries", side_effect=OSError(folder.name)):
            self.assertEqual(desk_events.summaries_of(folders),
                             ([], "The manual events could not be read on this machine (OSError); their reports are "
                                  "listed on their own rows."))
        self.assertEqual(desk_events.summaries_of(None), ([], None))

    def test_an_event_without_a_place_leaves_its_reports_on_their_rows(self):
        rows = reports()
        unplaced = summary((rows["core"], "core", manual_event_view.CANNOT), (rows["background"], "background"),
                           placed_at=None)
        shown = area(rows, unplaced, problem="SYNTHETIC: an earlier line.")
        self.assertEqual((ids(shown["items"]), ids(shown["older"])), (ids(area(rows)["items"]), ids(area(rows)["older"])))
        self.assertEqual(shown["events_problem"],
                         f"SYNTHETIC: an earlier line. The manual event {EVENT} could not be placed in the feed: none "
                         "of its core reports can be verified. Its reports are listed on their own rows.")
        later = summary((rows["core"], "core"), placed_at="2026-11-16T13:00:00+00:00")  # An hour after now.
        shown = area(rows, later)
        self.assertEqual(ids(shown["items"]), ids(area(rows)["items"]))
        self.assertEqual(shown["events_problem"], f"The manual event {EVENT} could not be placed in the feed: its date "
                                                  "is later than now. Its reports are listed on their own rows.")
        self.assertIsNone(area(rows, the_event(rows))["events_problem"])

    def test_facets_count_members_topics_and_also_publishers(self):
        rows = reports()
        before, shown = area(rows), area(rows, the_event(rows))
        publishers = {row["short_name"]: (row["count"], row["older"]) for row in shown["facets"]["publishers"]}
        # The event counts once for each publisher of its reports and of their also, in the list it is in; the Fed
        # statement is counted as before.
        self.assertEqual({row["short_name"]: (row["count"], row["older"]) for row in before["facets"]["publishers"]},
                         {"EIA": (1, 1), "WTO": (1, 0), "Voice of America": (1, 0), "Federal Reserve": (1, 0)})
        self.assertEqual(publishers, {"EIA": (1, 0), "WTO": (1, 0), "Voice of America": (1, 0),
                                      "Federal Reserve": (1, 0)})
        topics = {row["interest"]: (row["count"], row["older"]) for row in shown["facets"]["topics"]}
        self.assertEqual(topics, {"energy": (1, 0), "trade": (1, 0), "monetary-policy": (1, 0)})
        self.assertEqual(shown["facets"]["types"], {"official": 2, "news": 0, "company": 0})
        self.assertEqual(before["facets"]["types"], {"official": 3, "news": 0, "company": 0})

    def test_identical_inputs_identical_area(self):
        rows = reports()
        first, second = area(rows, the_event(rows)), area(rows, the_event(rows))
        self.assertEqual(first, second)
        self.assertEqual((ids(first["items"]), ids(first["older"]), first["facets"]),
                         (ids(second["items"]), ids(second["older"]), second["facets"]))
        event = event_row(first)
        # No mark: no update was found, and no report inside it is a later version.
        self.assertIsNone(event["update"])
        self.assertEqual([row["updated_at"] for row in event["members"] + event["background"]], [None] * 3)

    def test_event_is_its_own_source(self):
        rows = reports()
        shown = area(rows, the_event(rows))
        event = event_row(shown)
        self.assertEqual((event["id"], event["entry_id"], event["record"], event["source"], event["publisher"],
                          event["short_name"]),
                         (f"event:{EVENT}", f"event:{EVENT}", "event", f"manual-event:{EVENT}", "Manual event",
                          "Manual event"))
        # Not a publisher of the filters: Source finds the event through its reports.
        self.assertNotIn("Manual event", [row["publisher"] for row in shown["facets"]["publishers"]])

    def test_the_event_item_carries_the_summary_and_no_citations(self):
        rows = reports()
        given = summary((rows["core"], "core"), (rows["background"], "background"), placed_at=UPDATE["on"],
                        update=UPDATE, verifies=False, version=2, versions=2)
        event = event_row(area(rows, given))
        self.assertEqual(list(event), EVENT_KEYS)
        self.assertEqual((event["title"], event["at"], event["path"], event["version"], event["versions"],
                          event["update"], event["region"], event["times"], event["chain"]),
                         (given["title"], UPDATE["on"], f"/events/event/{EVENT}", 2, 2, UPDATE, None, given["times"],
                          given["chain"]))
        # The members' topics, each once, in the interests' order.
        self.assertEqual([topic["interest"] for topic in event["topics"]], ["energy", "trade"])
        self.assertEqual(event["faults"], ["None of its measurements can be verified on this machine."])


if __name__ == "__main__":
    unittest.main()
