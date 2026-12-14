"""Region scopes: the committed file and its strict reader. The synthetic files are written to a temporary folder;
nothing here reads a real feed or a headline."""
import json
from pathlib import Path
import tempfile
import unittest

from second_order import news_region, news_registry
from second_order.news_region import RegionsRefused


def scope(source="bls-cpi", **over):
    base = {"source": source, "region": "us", "scope": "U.S. national statistics", "status": "proposed",
            "approved_on": None,
            "definitions": [{"url": "https://example.org/def", "quote": "SYNTHETIC quote", "read_on": "2026-11-18"}]}
    base.update(over)
    return base


def world(scopes=None, tags=None, **over):
    data = {"regions_version": news_region.REGIONS_VERSION, "scopes": [scope()] if scopes is None else scopes,
            "tags": tags or []}
    data.update(over)
    return data


class RegionsTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def read(self, data):
        # The reader's default sources: the registry's publishers and the imported records' (bis-snapshot).
        path = Path(self.dir.name) / "regions.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return news_region.read_regions(path)

    def refused(self, data, *words):
        with self.assertRaises(RegionsRefused) as caught:
            self.read(data)
        for word in words:
            self.assertIn(word, str(caught.exception))

    def test_the_committed_file_holds_four_proposed_us_scopes_and_the_proposed_cbs_scope(self):
        regions = news_region.read_regions()
        scopes = regions["scopes"]
        self.assertEqual([s["source"] for s in scopes],
                         ["fed-monetary", "bls-cpi", "bls-empsit", "census-indicators", "cbs-cpi"])
        self.assertEqual([s["region"] for s in scopes], ["us"] * 4 + ["il"])
        for s in scopes:
            self.assertEqual(s["status"], "proposed")
            self.assertIsNone(s["approved_on"])
            self.assertTrue(s["definitions"])
            for definition in s["definitions"]:
                self.assertTrue(definition["url"].startswith("https://"))
        self.assertEqual(regions["tags"], [])

    def test_series_scope_attributes_every_record_of_its_source(self):
        regions = news_region.read_regions()
        found = news_region.region_of("bls-cpi", None, regions)
        self.assertEqual(found["status"], "proposed")
        self.assertEqual(found["basis"], "series_scope")
        self.assertEqual((found["code"], found["label"]), ("us", "U.S."))
        self.assertIsNone(news_region.region_of("eia-todayinenergy", None, regions))
        self.assertIsNone(news_region.region_of("wto-news", None, regions))
        self.assertIsNone(news_region.region_of("bls-cpi", None, None))

    def test_an_approved_scope_needs_a_date_and_a_proposed_one_none(self):
        self.refused(world([scope(status="approved")]), "scopes[0]", "approved_on")
        self.refused(world([scope(approved_on="2026-11-20")]), "scopes[0]", "approved_on")
        regions = self.read(world([scope(status="approved", approved_on="2026-11-20")]))
        found = news_region.region_of("bls-cpi", None, regions)
        self.assertEqual((found["status"], found["approved_on"]), ("approved", "2026-11-20"))

    def test_a_checked_tag_attributes_and_an_unchecked_source_does_not(self):
        tag = {"source": "bis-snapshot", "field": "countries", "values": {"SYNTHETIC-Land": "il"},
               "checked_on": "2026-11-18"}
        regions = self.read(world(tags=[tag]))
        found = news_region.region_of("bis-snapshot", ["SYNTHETIC-Land"], regions)
        self.assertEqual(found["basis"], "publisher_tag")
        self.assertEqual((found["tag"], found["code"], found["label"]), ("SYNTHETIC-Land", "il", "Israel"))
        self.assertIsNone(news_region.region_of("bis-snapshot", ["Elsewhere"], regions))
        self.assertIsNone(news_region.region_of("wto-news", ["SYNTHETIC-Land"], regions))

    def test_a_checked_tag_wins_over_a_scope(self):
        tag = {"source": "bls-cpi", "field": "categories", "values": {"SYNTHETIC-Land": "il"},
               "checked_on": "2026-11-18"}
        regions = self.read(world(tags=[tag]))
        self.assertEqual(news_region.region_of("bls-cpi", ["SYNTHETIC-Land"], regions)["basis"], "publisher_tag")
        self.assertEqual(news_region.region_of("bls-cpi", ["other"], regions)["basis"], "series_scope")

    def test_scope_lines_list_each_scope_for_the_sources_fold(self):
        lines = news_region.scope_lines(news_region.read_regions())
        self.assertEqual([line["source"] for line in lines],
                         ["fed-monetary", "bls-cpi", "bls-empsit", "census-indicators", "cbs-cpi"])
        self.assertEqual(lines[0]["status"], "proposed")
        self.assertTrue(lines[0]["definitions"])
        self.assertEqual(news_region.scope_lines(None), [])

    def test_unknown_sources_keys_and_regions_are_refused(self):
        self.refused(world([scope("no-such-source")]), "scopes[0]", "source")
        self.refused(world(extra=1), "top level")
        self.refused(world([scope(region="uk")]), "scopes[0]", "region")
        http = scope(definitions=[{"url": "http://example.org", "quote": "q", "read_on": "2026-11-18"}])
        self.refused(world([http]), "scopes[0]", "https")
        self.refused(world([scope(), scope()]), "twice")
        self.refused(world([scope(extra=1)]), "scopes[0]", "keys")
        self.refused(world(tags=[{"source": "bis-snapshot", "field": "countries", "values": {"x": "uk"},
                                  "checked_on": "2026-11-18"}]), "tags[0]", "region")
        self.refused(world([scope(definitions=[{"url": "https://e.org", "quote": "q", "read_on": "soon"}])]),
                    "scopes[0]", "ISO date")

    def test_a_list_or_object_where_text_belongs_is_refused_not_raised(self):
        # Review Focus 1: a malformed file is refused (RegionsRefused), so the Desk withholds only the regions.
        tag = {"source": "bis-snapshot", "field": "countries", "values": {"SYNTHETIC-Land": "il"},
               "checked_on": "2026-11-18"}
        for wrong in (["bls-cpi"], {"key": "bls-cpi"}, None, 7):
            self.refused(world([scope(source=wrong)]), "scopes[0]", "source")
            self.refused(world(tags=[{**tag, "source": wrong}]), "tags[0]", "source")
        for wrong in (["us"], {"us": 1}, None):
            self.refused(world([scope(region=wrong)]), "scopes[0]", "region")
            self.refused(world(tags=[{**tag, "values": {"SYNTHETIC-Land": wrong}}]), "tags[0]", "region")
            self.refused(world([scope(status=wrong)]), "scopes[0]", "status")
        self.refused(world([scope(status="approved", approved_on=["2026-11-20"])]), "scopes[0]", "approved_on")
        self.refused(world([scope(scope=["U.S."])]), "scopes[0]", "scope")
        self.refused(world([scope(definitions=["https://example.org"])]), "definitions[0]", "keys")
        self.refused(world([scope(definitions={"url": "https://example.org"})]), "scopes[0]", "definition")
        self.refused(world(tags=[{**tag, "field": ["countries"]}]), "tags[0]", "field")
        self.refused(world(tags=[{**tag, "values": ["SYNTHETIC-Land"]}]), "tags[0]", "values")
        self.refused(world(scopes={"source": "bls-cpi"}), "top level", "lists")
        self.refused(world(regions_version=["desk-regions-0.1"]), "regions_version")
        self.refused(["not", "an", "object"], "top level")
        self.refused(world(note=["a list"]), "note")

    def test_a_missing_file_a_file_not_json_and_another_version_are_refused(self):
        with self.assertRaises(RegionsRefused) as caught:
            news_region.read_regions(Path(self.dir.name) / "absent.json")
        self.assertEqual(str(caught.exception), "regions: the file cannot be read")
        path = Path(self.dir.name) / "regions.json"
        path.write_bytes(b"{not json")
        with self.assertRaises(RegionsRefused) as caught:
            news_region.read_regions(path)
        self.assertEqual(str(caught.exception), "regions: the file cannot be read as JSON")
        self.refused(world(regions_version="desk-regions-0.2"), "regions_version", "not the one this build reads")
        self.refused({"regions_version": news_region.REGIONS_VERSION, "scopes": []}, "top level")
        # The note is optional, and when present it is text.
        self.assertEqual(self.read(world(note="SYNTHETIC note"))["scopes"][0]["source"], "bls-cpi")
        self.assertEqual(self.read(world())["tags"], [])

    def test_a_source_tagged_twice_or_a_tag_without_its_checked_date_is_refused(self):
        tag = {"source": "bis-snapshot", "field": "countries", "values": {"SYNTHETIC-Land": "il"},
               "checked_on": "2026-11-18"}
        self.refused(world(tags=[tag, {**tag, "values": {"Other-Land": "us"}}]), "tags", "twice")
        for undated in (None, "", "soon", "2026-11-31", ["2026-11-18"]):
            self.refused(world(tags=[{**tag, "checked_on": undated}]), "tags[0]", "checked_on")
        self.refused(world(tags=[{key: value for key, value in tag.items() if key != "checked_on"}]), "tags[0]", "keys")

    def test_the_default_known_sources_include_the_bis_import_source(self):
        # A checked BIS tag mapping (none is recorded in stage 1) is read with the reader's own default sources.
        tag = {"source": "bis-snapshot", "field": "countries", "values": {"SYNTHETIC-Land": "il"},
               "checked_on": "2026-11-18"}
        path = Path(self.dir.name) / "regions.json"
        path.write_text(json.dumps(world(tags=[tag])), encoding="utf-8")
        regions = news_region.read_regions(path)
        self.assertEqual(news_region.region_of("bis-snapshot", ["SYNTHETIC-Land"], regions)["code"], "il")
        self.assertIn("bis-snapshot", news_region.KNOWN_SOURCES)
        self.assertTrue(set(news_registry.PUBLISHERS) <= set(news_region.KNOWN_SOURCES))

    def test_an_item_tag_of_the_wrong_kind_attributes_nothing(self):
        tag = {"source": "bis-snapshot", "field": "countries", "values": {"SYNTHETIC-Land": "il"},
               "checked_on": "2026-11-18"}
        regions = self.read(world(tags=[tag]))
        self.assertIsNone(news_region.region_of("bis-snapshot", [["SYNTHETIC-Land"], {"x": 1}, None], regions))
        self.assertEqual(news_region.region_of("bis-snapshot", [["x"], "SYNTHETIC-Land"], regions)["code"], "il")


if __name__ == "__main__":
    unittest.main()
