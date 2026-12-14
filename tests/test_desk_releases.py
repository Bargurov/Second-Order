"""A CBS CPI month as one release row of the Events home (desk_releases), its source line and fault lines, on SYNTHETIC
retrievals only: every retrieval is written by cbs_cpi.refresh with a cbs_fakes Network (no request leaves the
machine), every month is a fictional month of 2031, and no test reads or writes the default folder data/cbs. The
regions are the committed content/desk/regions.json (its proposed CBS series scope). Spec 2026-12-03
events-freshness-cbs-cpi, 2.2, 2.3, 2.5, 2.7 and 2.8 criteria 7 to 10."""
from dataclasses import replace
from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

import httpx

HERE = Path(__file__).resolve().parent
for _path in (HERE.parent, HERE):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
import test_desk_api  # noqa: E402
from cbs_fakes import Network, answer, clock, month  # noqa: E402
from second_order import cbs_cpi, cbs_releases, desk_news, desk_releases, news_region  # noqa: E402
from second_order.__main__ import main  # noqa: E402
from second_order.cbs_cpi import Answer  # noqa: E402
from test_desk_news import INBOX_KEYS, PUBLISHER_KEYS, family, inputs, report  # noqa: E402

MAY = ("2031-05-16T06:02:09+00:00", "2031-05-16T06:02:11+00:00")
JUN = ("2031-06-15T06:00:05+00:00", "2031-06-15T06:00:07+00:00")
JUL = ("2031-07-15T06:00:04+00:00", "2031-07-15T06:00:06+00:00")
TODAY = date(2031, 7, 20)
REQUEST = cbs_cpi.request_url(3)
URL = "https://www.cbs.gov.il/en/mediarelease/Madad/Pages/2031/synthetic-april-2031.aspx"
TEXT = "Release 140/2031. Jerusalem, May 15, 2031. The index for April 2031 rose (invented text)."
DOCUMENT = b"<html>SYNTHETIC release 140/2031, invented text</html>"
APRIL = "cbs-cpi:120010:2031-04"
ITEM_KEYS = {"id", "entry_id", "version_sha256", "source", "publisher", "short_name", "role", "kind", "title", "link",
             "summary", "summary_shortened", "at", "at_basis", "undated", "first_seen_at", "updated_at", "topics",
             "display", "audience", "default_hidden", "record", "analyze", "triage", "region", "internal_path",
             "follow", "followed", "chain", "also", "details"}
DETAIL_KEYS = {"raw", "element", "note", "stated_later", "stated_day", "credit", "credit_visible", "terms_url",
               "version", "versions", "import_label"}
RELEASE_KEYS = {"series", "series_name", "series_name_he", "period", "value", "base_desc", "percent", "percent_year",
                "version", "versions", "changed", "first_retrieved_at", "retrieved_at", "last_held_at", "request_url",
                "answer_sha256", "document", "other_bases", "credit"}
NEVER = {"key": "cbs-cpi", "label": "CBS: Consumer Price Index – General (120010)", "state": "never_refreshed",
         "requested_at": None, "new": None, "changed": None, "reason": "Never requested on this machine."}
SCOPE = {"source": "cbs-cpi", "region": "il", "scope": "Israel national statistics", "status": "proposed",
         "approved_on": None, "definitions": [
             {"url": "https://www.cbs.gov.il/he/mediarelease/Madad/DocLib/2026/082/10_26_082e.pdf",
              "quote": "State of Israel", "read_on": "2026-12-03"},
             {"url": "https://api.cbs.gov.il/index/data/price?id=120010&format=json&download=false&lang=en&coef=false",
              "quote": "Consumer Price Index - General", "read_on": "2026-12-03"}]}


def to_april(april: str = "117.4", percent: str = "0.3", percent_year: str = "2.6") -> bytes:
    """February to April 2031 (SYNTHETIC), with April's figures given."""
    return answer(month(2031, 2, "116.9", percent="0.2", percent_year="2.4"),
                  month(2031, 3, "117.1", percent="0.2", percent_year="2.5"),
                  month(2031, 4, april, percent=percent, percent_year=percent_year))


def snapshot(base: Path) -> dict:
    return {path.relative_to(base).as_posix(): (path.read_bytes() if path.is_file() else None)
            for path in base.rglob("*")}


def committed_without_cbs() -> list[dict]:
    return [line for line in news_region.scope_lines(news_region.read_regions()) if line["source"] != "cbs-cpi"]


class Folder(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.folder = self.root / "cbs"

    def refresh(self, reply, moments) -> dict:
        return cbs_cpi.refresh(self.folder, Network(reply), clock(*moments))

    def release(self, period: str = "2031-04") -> dict:
        return cbs_releases.record(self.folder, period, "140/2031", date(2031, 5, 15), URL, DOCUMENT, TEXT,
                                   lambda: datetime(2031, 5, 16, 8, 0, tzinfo=timezone.utc))

    def parts(self, today: date = TODAY) -> dict:
        return desk_releases.area_parts(cbs_cpi.view(self.folder), *cbs_releases.releases(self.folder),
                                        news_region.read_regions(), today)

    def row(self, ident: str = APRIL, **given) -> dict:
        return next(row for row in self.parts(**given)["rows"] if row["id"] == ident)


class Rows(Folder):
    """The four cases of spec 2.5, as the screens show them."""

    def test_an_identical_retrieval_keeps_the_row_and_moves_its_last_held_retrieval(self):
        self.refresh(to_april(), MAY)
        before = self.row()
        result = self.refresh(to_april(), JUN)
        self.assertEqual(result["counts"], {"new": 0, "unchanged": 3, "changed": 0})
        after = self.row()
        self.assertEqual(after["title"], "Consumer Price Index – General, April 2031: 117.4 (base: Average 2030)")
        same = ("id", "at", "first_seen_at", "updated_at", "title", "link", "version_sha256", "details")
        self.assertEqual({key: after[key] for key in same}, {key: before[key] for key in same})
        shown = after["release"]
        self.assertEqual((before["release"]["last_held_at"], shown["last_held_at"]), (MAY[1], JUN[1]))
        self.assertEqual((shown["value"], shown["percent"], shown["percent_year"], shown["version"], shown["versions"],
                          shown["changed"], shown["retrieved_at"], shown["credit"]["extracted_on"]),
                         ("117.4", "0.3", "2.6", 1, 1, None, MAY[1], "16/05/2031"))

    def test_a_changed_value_shows_the_current_value_its_changed_line_and_version_two(self):
        self.refresh(to_april(), MAY)
        self.refresh(to_april("117.5", "0.4", "2.7"), JUN)
        row = self.row()
        self.assertEqual(row["title"], "Consumer Price Index – General, April 2031: 117.5 (base: Average 2030)")
        shown = row["release"]
        self.assertEqual(shown["changed"], {"fields": ["value", "percent", "percent_year"], "from_value": "117.4",
                                            "from_percent": "0.3", "from_percent_year": "2.6",
                                            "from_retrieved_at": MAY[1], "to_retrieved_at": JUN[1]})
        self.assertEqual((shown["value"], shown["percent"], shown["percent_year"], shown["version"], shown["versions"],
                          shown["first_retrieved_at"], shown["retrieved_at"], shown["credit"]["extracted_on"]),
                         ("117.5", "0.4", "2.7", 2, 2, MAY[1], JUN[1], "15/06/2031"))
        self.assertEqual((row["at"], row["first_seen_at"], row["updated_at"], row["details"]["version"],
                          row["details"]["versions"]), (MAY[1], MAY[1], JUN[1], 2, 2))
        [april] = [item for item in cbs_cpi.view(self.folder)["observations"] if item["period"] == "2031-04"]
        self.assertEqual(row["version_sha256"], april["versions"][1]["content_sha256"])
        self.assertIsNone(self.row("cbs-cpi:120010:2031-03")["release"]["changed"])

    def test_a_return_to_an_earlier_value_is_version_three_changed_from_version_two(self):
        self.refresh(to_april(), MAY)
        self.refresh(to_april("117.5", "0.4", "2.7"), JUN)
        self.refresh(to_april(), JUL)
        row = self.row()
        self.assertEqual(row["title"], "Consumer Price Index – General, April 2031: 117.4 (base: Average 2030)")
        shown = row["release"]
        self.assertEqual(shown["changed"], {"fields": ["value", "percent", "percent_year"], "from_value": "117.5",
                                            "from_percent": "0.4", "from_percent_year": "2.7",
                                            "from_retrieved_at": JUN[1], "to_retrieved_at": JUL[1]})
        self.assertEqual((shown["value"], shown["percent"], shown["percent_year"], shown["version"], shown["versions"],
                          shown["credit"]["extracted_on"]), ("117.4", "0.3", "2.6", 3, 3, "15/07/2031"))
        self.assertEqual((row["at"], row["updated_at"]), (MAY[1], JUL[1]))

    def test_the_changed_block_names_the_figures_that_changed_as_numbers(self):
        """R6: fields lists value, percent and percent_year in that order when the previous version's text and the
        current one differ as numbers; the from_* texts are the previous version's, unchanged."""
        def changed(*answers) -> dict:
            folder = self.root / f"case-{len(list(self.root.iterdir()))}"
            for reply, moments in zip(answers, (MAY, JUN)):
                cbs_cpi.refresh(folder, Network(reply), clock(*moments))
            parts = desk_releases.area_parts(cbs_cpi.view(folder), {}, None, None, TODAY)
            return next(row for row in parts["rows"] if row["id"] == APRIL)["release"]

        value = changed(to_april(), to_april("117.5"))
        self.assertEqual(value["changed"], {"fields": ["value"], "from_value": "117.4", "from_percent": "0.3",
                                            "from_percent_year": "2.6", "from_retrieved_at": MAY[1],
                                            "to_retrieved_at": JUN[1]})
        percent = changed(to_april(), to_april("117.4", "0.4"))
        self.assertEqual((percent["changed"]["fields"], percent["changed"]["from_value"], percent["value"],
                          percent["changed"]["from_percent"], percent["percent"], percent["version"]),
                         (["percent"], "117.4", "117.4", "0.3", "0.4", 2))
        # "0.3" and "0.30" are one number: a new version only by its value, which alone is listed.
        texts = changed(to_april(), to_april("117.5", "0.30", "2.60"))
        self.assertEqual((texts["changed"]["fields"], texts["changed"]["from_percent"], texts["percent"],
                          texts["changed"]["from_percent_year"], texts["percent_year"], texts["version"]),
                         (["value"], "0.3", "0.30", "2.6", "2.60", 2))
        # The same texts written as other numbers' twins make no version at all (cbs_cpi compares numbers).
        same = changed(to_april(), to_april("117.40", "0.30", "2.60"))
        self.assertEqual((same["changed"], same["version"], same["value"]), (None, 1, "117.4"))

    def test_a_month_on_another_base_keeps_its_first_base_and_lists_the_other_never_compared(self):
        self.refresh(to_april(), MAY)
        self.refresh(answer(month(2031, 4, "100.2", base="Average 2032")), JUN)
        rows = [row for row in self.parts()["rows"] if row["release"]["period"] == "2031-04"]
        self.assertEqual(len(rows), 1)
        [row] = rows
        self.assertEqual(row["title"], "Consumer Price Index – General, April 2031: 117.4 (base: Average 2030)")
        shown = row["release"]
        self.assertEqual(shown["other_bases"],
                         [{"base_desc": "Average 2032", "value": "100.2", "retrieved_at": JUN[1]}])
        self.assertEqual((shown["base_desc"], shown["value"], shown["changed"], shown["version"], shown["versions"],
                          shown["credit"]["extracted_on"], row["updated_at"]),
                         ("Average 2030", "117.4", None, 1, 1, "16/05/2031", None))

    def test_the_row_has_every_item_key_no_action_and_the_licence_credit(self):
        self.refresh(to_april(), MAY)
        row = self.row()
        self.assertEqual(set(row), ITEM_KEYS | {"release"})
        self.assertEqual(set(row["details"]), DETAIL_KEYS)
        self.assertEqual(set(row["release"]), RELEASE_KEYS)
        self.assertEqual({key: row[key] for key in ITEM_KEYS - {"title", "version_sha256", "topics", "region",
                                                                "details"}},
                         {"id": APRIL, "entry_id": APRIL, "source": "cbs-cpi",
                          "publisher": "Central Bureau of Statistics (Israel)", "short_name": "CBS", "role": "official",
                          "kind": "Statistical release", "link": REQUEST, "summary": None, "summary_shortened": False,
                          "at": MAY[1], "at_basis": "first_seen", "undated": True, "first_seen_at": MAY[1],
                          "updated_at": None, "display": "headline", "audience": "service", "default_hidden": False,
                          "record": "release", "analyze": False, "triage": False, "internal_path": None,
                          "follow": False, "followed": False, "chain": False, "also": []})
        self.assertEqual(row["details"], {"raw": None, "element": None, "note": None, "stated_later": False,
                                          "stated_day": None, "credit": None, "credit_visible": False,
                                          "terms_url": cbs_cpi.LICENCE_URL, "version": 1, "versions": 1,
                                          "import_label": None})
        body = (self.folder / "retrievals" / "000001.body").read_bytes()
        shown = row["release"]
        self.assertEqual({key: shown[key] for key in ("series", "series_name", "series_name_he", "period",
                                                      "base_desc", "request_url", "answer_sha256", "document",
                                                      "other_bases", "first_retrieved_at", "last_held_at")},
                         {"series": 120010, "series_name": "Consumer Price Index - General",
                          "series_name_he": "מדד המחירים לצרכן - כללי", "period": "2031-04",
                          "base_desc": "Average 2030", "request_url": REQUEST,
                          "answer_sha256": hashlib.sha256(body).hexdigest(), "document": None, "other_bases": [],
                          "first_retrieved_at": MAY[1], "last_held_at": MAY[1]})
        self.assertEqual(shown["credit"], {"product": "מדד המחירים לצרכן - כללי (קוד 120010)",
                                           "extracted_on": "16/05/2031", "info_url": REQUEST,
                                           "licence_url": cbs_cpi.LICENCE_URL})
        self.assertEqual((desk_releases.PUBLISHER, desk_releases.SHORT, desk_releases.KIND),
                         ("Central Bureau of Statistics (Israel)", "CBS", "Statistical release"))
        self.assertEqual(desk_news.short_name(desk_releases.PUBLISHER), desk_releases.SHORT)
        self.assertEqual([row["id"] for row in self.parts()["rows"]],
                         ["cbs-cpi:120010:2031-02", "cbs-cpi:120010:2031-03", APRIL])

    def test_a_held_release_is_dated_apart_and_never_moves_the_row(self):
        self.refresh(to_april(), MAY)
        without = self.row()
        written = self.release()
        held = self.row()
        self.assertEqual(held["release"]["document"], {"number": "140/2031", "dated": "2031-05-15", "url": URL,
                                                       "sha256": written["document_sha256"]})
        self.assertEqual((held["link"], held["release"]["credit"]["info_url"]), (URL, URL))
        self.assertEqual((without["release"]["document"], without["link"]), (None, REQUEST))
        for row in (without, held):
            self.assertEqual((row["at"], row["at_basis"], row["undated"], row["first_seen_at"]),
                             (MAY[1], "first_seen", True, MAY[1]))
            # Every item has a publisher key; no other key and no word of the row says published.
            self.assertNotIn("publish", json.dumps(row, ensure_ascii=False).lower().replace('"publisher":', ""))
        march = self.row("cbs-cpi:120010:2031-03")
        self.assertEqual((march["release"]["document"], march["link"]), (None, REQUEST))

    def test_every_number_is_shown_as_cbs_wrote_it(self):
        self.refresh(answer(month(2031, 4, "117.40", percent="0.30", percent_year="2.60")), MAY)
        row = self.row()
        self.assertEqual(row["title"], "Consumer Price Index – General, April 2031: 117.40 (base: Average 2030)")
        self.assertEqual((row["release"]["value"], row["release"]["percent"], row["release"]["percent_year"]),
                         ("117.40", "0.30", "2.60"))

    def test_release_records_that_do_not_verify_leave_every_row_without_a_document(self):
        self.refresh(to_april(), MAY)
        written = self.release()
        (self.folder / "releases" / "120010" / "stray.txt").write_bytes(b"SYNTHETIC")
        self.assertEqual(cbs_releases.releases(self.folder), ({}, cbs_releases.UNREADABLE))
        parts = self.parts()
        self.assertEqual([(row["release"]["document"], row["link"]) for row in parts["rows"]], [(None, REQUEST)] * 3)
        self.assertEqual((parts["faults"], parts["source"]["reason"]), ([], None))
        # Given releases with a problem, area_parts uses none of them.
        given = desk_releases.area_parts(cbs_cpi.view(self.folder), {"2031-04": written}, cbs_releases.UNREADABLE,
                                         news_region.read_regions(), TODAY)
        self.assertEqual([row["release"]["document"] for row in given["rows"]], [None] * 3)

    def test_the_row_is_under_israel_by_the_proposed_series_scope_and_under_inflation_by_its_source(self):
        self.refresh(to_april(), MAY)
        row = self.row()
        self.assertEqual(row["region"], {"code": "il", "label": "Israel", "basis": "series_scope", "tag": None,
                                         "scope": "Israel national statistics", "status": "proposed",
                                         "approved_on": None,
                                         "definitions": [{"url": item["url"], "quote": item["quote"]}
                                                         for item in SCOPE["definitions"]]})
        self.assertEqual([(topic["interest"], topic["basis"]) for topic in row["topics"]], [("inflation", "source")])
        no_regions = desk_releases.area_parts(cbs_cpi.view(self.folder), {}, None, None, TODAY)
        self.assertIsNone(no_regions["rows"][0]["region"])


class SourceLineAndFaults(Folder):
    def test_a_folder_never_refreshed_says_never_requested_with_no_row_and_no_fault(self):
        absent = self.root / "absent"
        parts = desk_releases.area_parts(cbs_cpi.view(absent), *cbs_releases.releases(absent),
                                         news_region.read_regions(), TODAY)
        self.assertEqual(parts, {"rows": [], "source": NEVER, "faults": []})
        self.assertFalse(absent.exists())

    def test_an_ok_retrieval_gives_its_request_time_and_counts(self):
        self.refresh(to_april(), MAY)
        parts = self.parts()
        self.assertEqual(parts["source"], dict(NEVER, state="ok", requested_at=MAY[0], new=3, changed=0, reason=None))
        self.assertEqual(parts["faults"], [])
        self.refresh(to_april("117.5", "0.4", "2.7"), JUN)
        self.assertEqual(self.parts()["source"], dict(NEVER, state="ok", requested_at=JUN[0], new=0, changed=1,
                                                      reason=None))

    def test_a_failed_request_after_a_success_keeps_the_values_and_says_from_when(self):
        self.refresh(to_april(), MAY)
        self.refresh(Answer(503, "text/html", b"<html>SYNTHETIC busy page</html>"), JUN)
        parts = self.parts()
        self.assertEqual(parts["source"], dict(NEVER, state="failed", requested_at=JUN[0],
                                               reason="The last request failed."))
        self.assertEqual(parts["faults"], [{"kind": "failed", "family": None, "sources": ["cbs-cpi"],
                                            "text": "CBS CPI: the last request failed; values shown are from 16 May."}])
        self.assertEqual(len(parts["rows"]), 3)
        self.assertEqual(self.parts(date(2032, 1, 10))["faults"][0]["text"],
                         "CBS CPI: the last request failed; values shown are from 16 May 2031.")

    def test_an_answer_with_no_index_month_keeps_the_values_and_says_from_when(self):
        self.refresh(to_april(), MAY)
        self.refresh(answer(), JUN)
        parts = self.parts()
        self.assertEqual(parts["source"], dict(NEVER, state="failed", requested_at=JUN[0],
                                               reason="The last request failed."))
        self.assertEqual([fault["text"] for fault in parts["faults"]],
                         ["CBS CPI: the last request failed; values shown are from 16 May."])
        self.assertEqual([(row["release"]["version"], row["release"]["last_held_at"]) for row in parts["rows"]],
                         [(1, MAY[1])] * 3)

    def test_a_first_request_that_failed_has_no_value(self):
        self.refresh(httpx.ConnectError("SYNTHETIC: connection refused"), MAY)
        parts = self.parts()
        self.assertEqual(parts["rows"], [])
        self.assertEqual(parts["source"], dict(NEVER, state="failed", requested_at=MAY[0],
                                               reason="The last request failed."))
        self.assertEqual(parts["faults"], [{
            "kind": "failed", "family": None, "sources": ["cbs-cpi"],
            "text": "CBS CPI: the last request failed; no value has been retrieved on this machine."}])

    def test_records_that_do_not_verify_list_no_value_and_say_so_once(self):
        self.refresh(to_april(), MAY)
        body = self.folder / "retrievals" / "000001.body"
        os.chmod(body, stat.S_IREAD | stat.S_IWRITE)
        body.write_bytes(body.read_bytes().replace(b"117.4", b"117.9", 1))
        parts = self.parts()
        self.assertEqual(parts, {"rows": [], "source": dict(NEVER, state="unreadable", reason=cbs_cpi.UNREADABLE),
                                 "faults": [{"kind": "archive", "family": None, "sources": ["cbs-cpi"],
                                             "text": "CBS CPI: its records cannot be read, so no value is listed."}]})


class NewsArea(Folder):
    """The rows, the line and the faults in desk_news.news_area, beside SYNTHETIC reports and sources."""

    def area(self, now: datetime, *reports, **given) -> dict:
        parts = self.parts(now.date())
        return desk_news.news_area(replace(inputs(*reports, now=now, **given), releases=parts["rows"],
                                           release_sources=[parts["source"]], release_faults=parts["faults"]))

    def test_rows_follow_every_dated_item_and_are_counted_in_the_facets(self):
        self.refresh(to_april(), MAY)
        statement = report("fed-monetary", "Synthetic statement", at=datetime(2031, 5, 10, 18, 0, tzinfo=timezone.utc))
        area = self.area(datetime(2031, 5, 20, 12, 0, tzinfo=timezone.utc), statement)
        self.assertEqual([(item["source"], item["record"]) for item in area["items"]],
                         [("fed-monetary", "inbox")] + [("cbs-cpi", "release")] * 3)
        self.assertEqual(area["items"][1]["id"], APRIL)
        self.assertEqual((area["older"], area["state"]), ([], "ready"))
        self.assertEqual(area["sources"][-1], dict(NEVER, state="ok", requested_at=MAY[0], new=3, changed=0,
                                                   reason=None))
        self.assertEqual([line["key"] for line in area["sources"]].count("cbs-cpi"), 1)
        facets = area["facets"]
        self.assertIn({"publisher": "Central Bureau of Statistics (Israel)", "short_name": "CBS", "count": 3,
                       "older": 0}, facets["publishers"])
        self.assertEqual(facets["types"]["official"], 4)
        self.assertIn({"interest": "inflation", "label": "Inflation", "count": 3, "older": 0}, facets["topics"])

    def test_months_of_one_retrieval_are_listed_newest_first_among_the_undated_items(self):
        """R8 and P1: every CBS row is undated and placed by its month's first retrieval among the other undated items
        (after every dated one); months first held by one retrieval tie on that time and are listed newest month
        first; a month first held by a later retrieval is placed by that retrieval."""
        self.refresh(to_april(), MAY)
        self.refresh(answer(month(2031, 4, "117.4"), month(2031, 5, "117.8")),
                     ("2031-05-18T06:00:05+00:00", "2031-05-18T06:00:07+00:00"))
        dated = report("fed-monetary", "Synthetic statement", at=datetime(2031, 5, 10, 18, 0, tzinfo=timezone.utc))
        undated = report("bls-cpi", "Synthetic undated release", at=datetime(2031, 5, 17, 9, 0, tzinfo=timezone.utc),
                         basis="first_seen")
        area = self.area(datetime(2031, 5, 20, 12, 0, tzinfo=timezone.utc), dated, undated)
        self.assertEqual([(item["source"], item["release"]["period"] if item["record"] == "release" else None)
                          for item in area["items"]],
                         [("fed-monetary", None), ("cbs-cpi", "2031-05"), ("bls-cpi", None), ("cbs-cpi", "2031-04"),
                          ("cbs-cpi", "2031-03"), ("cbs-cpi", "2031-02")])
        rows = [item for item in area["items"] if item["source"] == "cbs-cpi"]
        self.assertEqual({(item["undated"], item["at_basis"]) for item in rows}, {(True, "first_seen")})

    def test_a_month_first_retrieved_before_the_window_is_older_only_while_its_change_is_recent(self):
        self.refresh(to_april(), MAY)
        self.refresh(to_april("117.5", "0.4", "2.7"), JUN)
        area = self.area(datetime(2031, 6, 16, 12, 0, tzinfo=timezone.utc))
        self.assertEqual(([item["id"] for item in area["items"] if item["source"] == "cbs-cpi"],
                          [item["id"] for item in area["older"]]), ([], [APRIL]))
        later = self.area(datetime(2031, 6, 30, 12, 0, tzinfo=timezone.utc))
        self.assertEqual([item["id"] for item in later["items"] + later["older"]], [])

    def test_the_area_is_never_refreshed_only_without_a_release_row(self):
        never = {"inbox_sources": family(INBOX_KEYS, state="never_refreshed"),
                 "publisher_sources": family(PUBLISHER_KEYS, state="never_refreshed")}
        now = datetime(2031, 5, 20, 12, 0, tzinfo=timezone.utc)
        self.assertEqual(self.area(now, **never)["state"], "never_refreshed")
        self.refresh(to_april(), MAY)
        area = self.area(now, **never)
        self.assertEqual((area["state"], len(area["items"])), ("ready", 3))

    def test_the_cbs_fault_joins_the_fault_lines_in_their_order(self):
        self.refresh(to_april(), MAY)
        self.refresh(Answer(503, "text/html", b"<html>SYNTHETIC busy page</html>"), JUN)
        area = self.area(datetime(2031, 6, 16, 12, 0, tzinfo=timezone.utc))
        cbs = [fault for fault in area["faults"] if fault["sources"] == ["cbs-cpi"]]
        self.assertEqual(cbs, [{"kind": "failed", "family": None, "sources": ["cbs-cpi"],
                                "text": "CBS CPI: the last request failed; values shown are from 16 May."}])
        kinds = [desk_news.FAULT_ORDER.index(fault["kind"]) for fault in area["faults"]]
        self.assertEqual(kinds, sorted(kinds))
        self.assertIn("stale", [fault["kind"] for fault in area["faults"]])  # the feeds' own lines are kept


class Committed(unittest.TestCase):
    def test_the_committed_regions_hold_the_proposed_cbs_scope_last(self):
        self.assertEqual(json.loads(news_region.REGIONS_PATH.read_bytes())["scopes"][-1], SCOPE)
        self.assertEqual(news_region.read_regions()["scopes"][-1], SCOPE)

    def test_serve_passes_the_cbs_folder_of_its_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            accounts = Path(tmp) / "accounts.db"
            accounts.write_bytes(b"")  # serve requires the file; create_app is replaced, so it is never read
            argv = ["second_order", "serve", "--accounts", str(accounts)]
            with (patch.object(sys, "argv", argv), patch("uvicorn.run") as run,
                  patch("second_order.api.create_app", return_value="app") as create):
                self.assertEqual(main(), 0)
        run.assert_called_once()
        self.assertEqual(create.call_args.kwargs["cbs_dir"], cbs_cpi.CBS_DIR)
        self.assertEqual(cbs_cpi.CBS_DIR, Path(cbs_cpi.__file__).resolve().parent.parent / "data" / "cbs")


class DeskApi(test_desk_api.DeskReads):
    """GET /api/desk on the desk tests' world, with or without a CBS folder in a temporary folder."""

    def setUp(self):
        super().setUp()
        self.cbs_dir: Path | None = None
        self.now = datetime(2031, 6, 15, 12, 0, tzinfo=timezone.utc)

    def options(self):
        given = {"desk_clock": lambda: self.now}
        return super().options() | given | ({} if self.cbs_dir is None else {"cbs_dir": self.cbs_dir})

    def refresh(self, reply, moments) -> dict:
        return cbs_cpi.refresh(self.cbs_dir, Network(reply), clock(*moments))

    @staticmethod
    def cbs_lines(news: dict) -> tuple[list, list, list]:
        return ([item["id"] for item in news["items"] + news["older"] if item["source"] == "cbs-cpi"],
                [line for line in news["sources"] if line["key"] == "cbs-cpi"],
                [fault for fault in news["faults"] if "cbs-cpi" in fault["sources"]])

    def test_a_server_given_no_cbs_folder_shows_nothing_about_cbs(self):
        with self.app() as client:
            shown = self.desk(client)
        self.assertEqual(self.cbs_lines(shown["news"]), ([], [], []))
        self.assertEqual(shown["news"]["scopes"], committed_without_cbs())
        self.assertEqual(len(shown["news"]["scopes"]), 4)
        self.assertNotIn("cbs", json.dumps(shown, ensure_ascii=False).lower())

    def test_a_folder_that_does_not_exist_reads_never_requested_and_is_not_created(self):
        self.cbs_dir = self.root / "cbs"
        with self.app() as client:
            shown = self.desk(client)
        self.assertEqual(self.cbs_lines(shown["news"]), ([], [NEVER], []))
        self.assertEqual([line["source"] for line in shown["news"]["scopes"]][-1], "cbs-cpi")
        self.assertFalse(self.cbs_dir.exists())

    def test_the_desk_read_requests_nothing_and_changes_no_byte_of_the_folder(self):
        self.cbs_dir = self.root / "cbs"
        self.refresh(to_april(), MAY)
        self.refresh(to_april("117.5", "0.4", "2.7"), JUN)
        before = snapshot(self.cbs_dir)
        refused = AssertionError("a read requested something")
        with (patch.object(cbs_cpi, "real_fetch", side_effect=refused),
              patch.object(cbs_cpi, "refresh", side_effect=refused),
              patch.object(httpx.HTTPTransport, "handle_request", side_effect=refused)):
            with self.app() as client:
                shown = self.desk(client)
        self.assertEqual(snapshot(self.cbs_dir), before)
        ids, lines, faults = self.cbs_lines(shown["news"])
        self.assertEqual((ids, lines, faults),
                         ([APRIL], [dict(NEVER, state="ok", requested_at=JUN[0], new=0, changed=1, reason=None)], []))
        april = next(item for item in shown["news"]["older"] if item["id"] == APRIL)
        self.assertEqual((april["id"], april["region"]["code"], april["release"]["changed"]["from_value"]),
                         (APRIL, "il", "117.4"))

    @staticmethod
    def other_lines(news: dict) -> tuple[list, list, list]:
        """The news area's rows, source lines and fault lines that are not CBS's."""
        return ([item["id"] for item in news["items"] + news["older"] if item["source"] != "cbs-cpi"],
                [line for line in news["sources"] if line["key"] != "cbs-cpi"],
                [fault for fault in news["faults"] if "cbs-cpi" not in fault["sources"]])

    def test_a_cbs_read_that_raises_shows_cbs_unreadable_and_keeps_the_rest_of_the_news_area(self):
        """A CBS view that raises (Python 3.12 raises PermissionError for a folder it may not read): no CBS row, the CBS
        line "unreadable" naming the exception's class (never its message), one CBS fault; every other row, line and
        fault is the one the same world shows with no CBS folder, and the area is ready."""
        with self.app() as client:
            without = self.desk(client)["news"]
        self.cbs_dir = self.root / "cbs"
        self.refresh(to_april(), JUN)
        denied = PermissionError(13, "SYNTHETIC: access is denied", "C:\\private\\cbs")
        with patch.object(cbs_cpi, "view", side_effect=denied):
            with self.app() as client:
                shown = self.desk(client)
        news = shown["news"]
        self.assertEqual(news["state"], "ready")
        self.assertEqual(self.cbs_lines(news), ([], [dict(NEVER, state="unreadable", reason=(
            "The CBS records could not be read on this machine (PermissionError), so no value is read from them."))],
            [{"kind": "archive", "family": None, "sources": ["cbs-cpi"],
              "text": "CBS CPI: its records cannot be read, so no value is listed."}]))
        self.assertTrue(self.other_lines(news)[0])
        self.assertEqual(self.other_lines(news), self.other_lines(without))
        self.assertNotIn("private", json.dumps(shown, ensure_ascii=False))
        self.assertNotIn("access is denied", json.dumps(shown, ensure_ascii=False))

    def test_a_folder_python_may_not_read_is_unreadable_in_both_readers(self):
        """is_dir() raising (as Python 3.12 does for a denied folder) is caught inside each reader's own try."""
        self.cbs_dir = self.root / "cbs"
        self.refresh(to_april(), JUN)
        with patch.object(Path, "is_dir", side_effect=PermissionError(13, "SYNTHETIC: access is denied")):
            shown = cbs_cpi.view(self.cbs_dir)
            self.assertEqual((shown["state"], shown["problem"]), ("unreadable", cbs_cpi.UNREADABLE))
            self.assertEqual(cbs_releases.releases(self.cbs_dir), ({}, cbs_releases.UNREADABLE))

    def test_release_records_whose_read_raises_leave_the_rows_with_no_document(self):
        """The chosen rule: a release read that raises is taken as release records that do not verify. The values are
        still listed, every row with no document (as for a record that does not verify), and no CBS fault is added."""
        self.cbs_dir = self.root / "cbs"
        self.refresh(to_april(), JUN)
        cbs_releases.record(self.cbs_dir, "2031-04", "140/2031", date(2031, 5, 15), URL, DOCUMENT, TEXT,
                            lambda: datetime(2031, 6, 15, 8, 0, tzinfo=timezone.utc))
        with self.app() as client:
            held = self.desk(client)["news"]
        with patch.object(cbs_releases, "releases", side_effect=PermissionError(13, "SYNTHETIC: access is denied")):
            with self.app() as client:
                news = self.desk(client)["news"]
        rows = [item for item in held["items"] + held["older"] if item["source"] == "cbs-cpi"]
        self.assertEqual([row["release"]["document"]["number"] for row in rows if row["id"] == APRIL], ["140/2031"])
        ids, lines, faults = self.cbs_lines(news)
        self.assertEqual(ids, [row["id"] for row in rows])
        self.assertEqual(len(ids), 3)
        self.assertEqual([(item["release"]["document"], item["link"]) for item in news["items"] + news["older"]
                          if item["source"] == "cbs-cpi"], [(None, REQUEST)] * 3)
        self.assertEqual((lines, faults), (self.cbs_lines(held)[1], []))
        self.assertEqual(lines[0]["state"], "ok")
        self.assertEqual(self.other_lines(news), self.other_lines(held))

    def test_the_frontend_fixture_of_a_changed_month_with_its_release_and_a_new_month(self):
        """desk-release.json: April 2031 changed on 15 Jun and holds release 140/2031 (in Older events, first retrieved
        on 16 May); May 2031 is new on 15 Jun, with no release document (in the window). February and March were first
        retrieved 30 days earlier and are unchanged, so they are not listed."""
        self.cbs_dir = self.root / "cbs"
        self.refresh(to_april(), MAY)
        cbs_releases.record(self.cbs_dir, "2031-04", "140/2031", date(2031, 5, 15), URL, DOCUMENT, TEXT,
                            lambda: datetime(2031, 5, 16, 8, 0, tzinfo=timezone.utc))
        self.refresh(answer(month(2031, 3, "117.1", percent="0.2", percent_year="2.5"),
                            month(2031, 4, "117.5", percent="0.4", percent_year="2.7"),
                            month(2031, 5, "117.8", percent="0.3", percent_year="2.8")), JUN)
        with self.app() as client:
            shown = self.desk(client)
        news = shown["news"]
        self.assertEqual([item["id"] for item in news["items"] if item["source"] == "cbs-cpi"],
                         ["cbs-cpi:120010:2031-05"])
        april = next(item for item in news["older"] if item["source"] == "cbs-cpi")
        self.assertEqual((april["id"], april["release"]["document"]["number"], april["release"]["version"]),
                         (APRIL, "140/2031", 2))
        self.assertIsNone(news["items"][-1]["release"]["document"])
        self.check_fixture("desk-release.json", shown)


if __name__ == "__main__":
    unittest.main()
