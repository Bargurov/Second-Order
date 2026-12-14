"""The aluminium page's read (second_order/aluminum_view): a record is shown only when its retained file verifies on
this read; a withheld record carries only what identifies it and why it is withheld, never a figure, statement or
quote; every calculation is recomputed with exact decimals; the two files reused from the copper thesis are verified
against that thesis's own entries. Every world here is a SYNTHETIC package (aluminum_fakes) in a temporary folder;
the committed research folder is only read.
"""
import json
import re
import sys
import tempfile
import unittest
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aluminum_fakes as fakes  # noqa: E402

from second_order.aluminum_view import VIEW_VERSION, AluminumRefused, view  # noqa: E402

WITHHELD = {"id", "kind", "state", "source", "stage", "reason"}
NUMBERS = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)*(?!\w)")  # a figure standing on its own in text
SKIPPED = re.compile(r"\b(?:10-K|10-Q|8-K)\b|\b\d{4}-\d{2}-\d{2}\b")  # form names and dates are not figures
# Record fields that name, locate or explain, and never state a figure; every other field of a record is read.
NAMING = {"id", "kind", "state", "source", "stage", "reason", "locator_text", "inputs", "formula", "places"}
RULE_PARTS = ("r.s0.stage-rule.bauxite", "r.s0.stage-rule.alumina", "r.s0.stage-rule.aluminum")
COMMITTED = {item["id"]: item for item in fakes.read_json(fakes.RESEARCH / "facts.json")["facts"]}
CSV = "usgs-csv-2026"


def committed(record_id: str) -> dict:
    return COMMITTED[record_id]


def numbers(node) -> set[Decimal]:
    """The standalone figures in every text under ``node`` (a string, list or object), as decimals ("1,310" is 1310;
    a section number such as 3.1.3.2 is not a figure)."""
    if isinstance(node, dict):
        return set().union(set(), *map(numbers, node.values()))
    if isinstance(node, list):
        return set().union(set(), *map(numbers, node))
    tokens = NUMBERS.findall(SKIPPED.sub(" ", node)) if isinstance(node, str) else []
    return {Decimal(token.replace(",", "")) for token in tokens if token.count(".") <= 1}


def figures(record: dict) -> set[Decimal]:
    """A record's verified figures: its number and the figures of its printed value."""
    return numbers([record.get("number"), record.get("value")])


def independently(record: dict, figure: Decimal, reply: dict) -> bool:
    """The exception, made explicit: an available record may print a withheld record's figure when it carries that
    figure from an independently verified source. It does when its own source is verified on this read (so it is not
    the withheld record's), or when the figure is its own (number, value, a formula constant) or is carried, as printed
    or rounded half-even to the places it shows, by a record it declares in its inputs or based_on that is available
    in this reply: that record's number, value, formula, statement or quote. Nothing here trusts the view's own
    decisions beyond the sources' states and the records' states."""
    if record.get("source") is not None:
        return any(item["id"] == record["source"] and item["state"] == "verified" for item in reply["sources"])
    formula = record.get("formula") or {}
    carried = figures(record) | numbers(formula.get("expression"))
    for used in list(formula.get("inputs", {}).values()) + record.get("based_on", []):
        if reply["records"][used]["state"] != "available":
            continue
        held = committed(used)
        carried |= figures(held) | numbers((held.get("formula") or {}).get("expression")) | numbers(held["statement"])
        carried |= numbers([(held.get("locator") or {}).get("quote"), (held.get("locator") or {}).get("note")])
    places = Decimal(1).scaleb(min(0, figure.as_tuple().exponent))
    return any(item == figure or item.quantize(places, ROUND_HALF_EVEN) == figure for item in carried)


def leaks(reply: dict) -> list[tuple[str, str, str]]:
    """(withheld id, its figure, the available id printing it) for each verified figure of a withheld record that an
    available record still prints as a standalone number without carrying it independently. Every field of every
    record is read except NAMING. Not read: `page` (words and record ids only, pinned by its own tests), the sources
    list (documents' titles, dates, addresses, terms and checks) and the reply's version and count fields."""
    held = {rid: figures(committed(rid)) for rid, item in reply["records"].items() if item["state"] == "withheld"}
    found = []
    for rid, item in reply["records"].items():
        if item["state"] == "available":
            shown = numbers({key: value for key, value in item.items() if key not in NAMING})
            found += [(wid, str(figure), rid) for wid, figs in held.items() for figure in sorted(figs & shown)
                      if not independently(committed(rid), figure, reply)]
    return found


def rests_on_csv(record_id: str) -> bool:
    record = committed(record_id)
    if record.get("source") is not None:
        return record["source"] == CSV
    used = list((record.get("formula") or {}).get("inputs", {}).values()) + record.get("based_on", [])
    return any(rests_on_csv(item) for item in used)


class AluminumView(unittest.TestCase):
    def world(self, mode: str = "verified", change=None) -> tuple[Path, Path, Path]:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        research, data_root, thesis = fakes.synthetic_package(Path(folder.name), mode)
        if change is not None:
            fakes.edit(research / "facts.json", change)
        return research, data_root, thesis

    def read(self, mode: str = "verified", change=None) -> dict:
        return view(*self.world(mode, change))

    @staticmethod
    def calculation(record_id: str, change):
        def edit(facts):
            change(next(item for item in facts["facts"] if item["id"] == record_id))
        return edit

    def test_every_record_is_available_when_every_file_verifies(self):
        reply = self.read()
        self.assertEqual(reply["view_version"], VIEW_VERSION)
        self.assertEqual(reply["package"], "aluminum-research-1")
        self.assertIsNone(reply["review"])
        self.assertEqual(reply["verified"], {"sources": 23, "of": 23})
        self.assertEqual({item["state"] for item in reply["sources"]}, {"verified"})
        self.assertEqual(set(reply["sources"][0]), {"id", "title", "publisher", "form", "date", "url", "terms", "state",
                                                    "detail"})
        self.assertEqual(list(reply["records"]), list(COMMITTED))
        self.assertEqual({rid for rid, item in reply["records"].items() if item["state"] != "available"}, set())
        self.assertEqual(reply["page"], fakes.read_json(fakes.RESEARCH / "page.json"))
        records = reply["records"]
        guinea = records["r.s0.bauxite.guinea"]
        self.assertEqual((guinea["number"], guinea["value"], guinea["source"]), ("150000", "150,000", CSV))
        self.assertEqual(guinea["locator_text"],
                         "row: BAUXITE AND ALUMINA · Guinea · Bauxite, mine production · 2025")
        self.assertIsNone(guinea["quote"])
        self.assertEqual(records["r.s0.stage-rule.bauxite"]["quote"], committed("r.s0.stage-rule")["locator"]["note"])
        smelters = records["r.mcs-al.us.smelters-2025"]
        self.assertEqual(smelters["locator_text"], "page 1")
        self.assertEqual(smelters["quote"], committed("r.mcs-al.us.smelters-2025")["locator"]["quote"])
        self.assertEqual(records["r.myb-al.cap.hawesville-2022"]["locator_text"], "cell E15 of T2")
        share = records["c.s0.share.bauxite.guinea"]
        self.assertEqual((share["number"], share["formula"], share["places"], share["locator_text"], share["quote"]),
                         ("34.1", "a / b * 100", 1, None, None))
        self.assertEqual(share["inputs"], {"a": "r.s0.bauxite.guinea", "b": "r.s0.bauxite.world"})
        self.assertNotIn("ai_draft", share)
        self.assertIs(records["i.stages-led-by-different-countries"]["ai_draft"], True)
        self.assertIs(records["c.case.illustration-output-to-capacity-less-shut-plants"]["illustration"], True)
        self.assertIs(records["c.check.us-smelter-capacity-plant-sum"]["check_only"], True)
        self.assertEqual(records["m.jrc.scrap-drives-secondary"]["mechanism"],
                         committed("m.jrc.scrap-drives-secondary")["mechanism"])
        self.assertEqual({"illustration", "check_only", "mechanism"} & set(share), set())

    def test_a_changed_csv_withholds_the_rule_parts_and_every_calculation_on_them(self):
        reply = self.read("csv-changed")
        csv = next(item for item in reply["sources"] if item["id"] == CSV)
        self.assertEqual(csv["state"], "changed")
        self.assertIn("usgs-csv-2026", csv["detail"])
        for rid in RULE_PARTS:
            self.assertEqual(reply["records"][rid]["state"], "withheld", rid)
            self.assertIn(CSV, reply["records"][rid]["reason"])
            self.assertIn("changed", reply["records"][rid]["reason"])
        calculations = [rid for rid, item in COMMITTED.items() if item["kind"] == "calculation"]
        on_csv = [rid for rid in calculations if rests_on_csv(rid)]
        self.assertGreater(len(on_csv), 10)
        for rid in calculations:
            self.assertEqual(reply["records"][rid]["state"], "withheld" if rid in on_csv else "available", rid)
        withheld = {rid for rid, item in reply["records"].items() if item["state"] == "withheld"}
        self.assertEqual(withheld, {rid for rid in COMMITTED if rests_on_csv(rid)})
        self.assertIn("r.s0.bauxite.guinea", reply["records"]["c.s0.share.bauxite.guinea"]["reason"])

    def test_a_withheld_record_carries_only_identifying_fields(self):
        replies = {mode: self.read(mode) for mode in ("csv-changed", "pdf-missing")}
        research, data_root, thesis = self.world()  # the JRC report missing: its mechanism is withheld
        jrc = next(item for item in fakes.read_json(research / "sources.json")["sources"] if item["id"] == "jrc-2024")
        (data_root.parent / jrc["retained"]).unlink()
        replies["jrc-missing"] = view(research, data_root, thesis)
        self.assertEqual(replies["jrc-missing"]["records"]["m.jrc.scrap-drives-secondary"]["state"], "withheld")
        illustration = "c.case.illustration-output-to-capacity-less-shut-plants"
        self.assertEqual(replies["csv-changed"]["records"][illustration]["state"], "withheld")
        for mode, reply in replies.items():
            withheld = [item for item in reply["records"].values() if item["state"] == "withheld"]
            self.assertTrue(withheld, mode)
            for record in withheld:  # every withheld record: no verified number, value, statement or quote
                rid, sent = record["id"], json.dumps(record, ensure_ascii=False)
                self.assertEqual(set(record), WITHHELD, rid)
                original = committed(rid)
                for figure in (original["number"], original["value"]):
                    if figure and re.search(r"\d", figure):
                        found = set(NUMBERS.findall(sent)) if NUMBERS.fullmatch(figure) else sent
                        self.assertNotIn(figure, found, rid)
                locator = original.get("locator") or {}
                for text in (original["statement"], locator.get("quote"), locator.get("note")):
                    if text:
                        self.assertNotIn(text, sent, rid)
        reply = self.read("csv-changed")
        self.assertNotIn("150,000", json.dumps(reply["records"]["r.s0.bauxite.guinea"]))
        self.assertNotIn("34.1", json.dumps(reply["records"]["c.s0.share.bauxite.guinea"]))
        self.assertNotIn("2025", json.dumps(reply["records"]["r.s0.bauxite.guinea"]))  # its period is not sent

    def test_no_withheld_figure_is_printed_anywhere_in_the_reply(self):
        for mode in ("csv-changed", "pdf-missing", "copper-missing"):
            reply = self.read(mode)
            self.assertEqual(leaks(reply), [], mode)
            if mode == "csv-changed":  # USGS's capacity, restated by Alcoa's and Century's check, goes with its file
                check = reply["records"]["c.check.us-smelter-capacity-plant-sum"]
                self.assertEqual(check["state"], "withheld")
                self.assertIn("r.s0.capacity.united-states", check["reason"])
                self.assertIn("c.case.illustration-output-to-capacity-less-shut-plants", check["reason"])

    def test_a_calculation_is_recomputed_and_withheld_when_it_does_not_recompute(self):
        reply = self.read(change=self.calculation("c.s0.share.bauxite.guinea",
                                                  lambda item: item.update({"number": "34.2"})))
        share = reply["records"]["c.s0.share.bauxite.guinea"]
        self.assertEqual(share["state"], "withheld")
        self.assertEqual(set(share), WITHHELD)
        self.assertIn("does not recompute", share["reason"])
        self.assertNotIn("34.2", json.dumps(share))
        self.assertEqual(reply["records"]["c.s0.share.bauxite.australia"]["state"], "available")
        self.assertEqual(reply["records"]["i.stages-led-by-different-countries"]["state"], "withheld")

    def test_a_calculation_on_a_number_less_input_is_withheld(self):
        def change(item):
            item["formula"]["inputs"]["a"] = "r.s0.bauxite.united-states"
        reply = self.read(change=self.calculation("c.s0.share.bauxite.guinea", change))
        self.assertEqual(reply["records"]["r.s0.bauxite.united-states"]["state"], "available")
        self.assertEqual(reply["records"]["r.s0.bauxite.united-states"]["value"], "W")
        share = reply["records"]["c.s0.share.bauxite.guinea"]
        self.assertEqual(share["state"], "withheld")
        self.assertIn("r.s0.bauxite.united-states", share["reason"])
        self.assertIn("no number", share["reason"])
        self.assertEqual(reply["verified"], {"sources": 23, "of": 23})

    def test_a_calculation_is_withheld_when_a_record_it_reads_is(self):
        # Alcoa's inputs verify; the record it declares in based_on (a USGS CSV row) does not.
        reads = self.calculation("c.aa.power-price-10-per-mwh.low",
                                 lambda item: item.update({"based_on": ["r.s0.capacity.united-states"]}))
        withheld = self.read("csv-changed", reads)["records"]["c.aa.power-price-10-per-mwh.low"]
        self.assertEqual(withheld["state"], "withheld")
        self.assertEqual(set(withheld), WITHHELD)
        self.assertIn("r.s0.capacity.united-states", withheld["reason"])
        self.assertEqual(self.read("verified", reads)["records"]["c.aa.power-price-10-per-mwh.low"]["state"],
                         "available")

    def test_missing_copper_files_withhold_only_their_records(self):
        reply = self.read("copper-missing")
        copper = next(item for item in reply["sources"] if item["id"] == "usgs-mcs2026-copper")
        self.assertEqual(copper["state"], "missing")
        self.assertIn("usgs-2026", copper["detail"])
        withheld = {rid: item for rid, item in reply["records"].items() if item["state"] == "withheld"}
        self.assertEqual(set(withheld), {"r.mcs-cu.aluminum-for-copper"})
        reason = withheld["r.mcs-cu.aluminum-for-copper"]["reason"]
        self.assertIn("usgs-mcs2026-copper", reason)
        self.assertIn("usgs-2026", reason)
        self.assertIn("missing", reason)
        aa = [rid for rid in reply["records"] if rid.startswith("r.aa.")]
        self.assertTrue(aa)
        self.assertTrue(all(reply["records"][rid]["state"] == "available" for rid in aa))
        self.assertEqual(reply["records"]["r.s0.stage-rule.bauxite"]["state"], "available")
        self.assertEqual(reply["verified"], {"sources": 22, "of": 23})

    def test_an_unreadable_reused_file_is_missing_and_the_page_still_serves(self):
        # The copper CSV is on the machine but cannot be read (a permission, a lock): the source is missing with a fixed
        # reason, what rests on it is withheld, and the read still answers.
        research, data_root, thesis = self.world()
        entry = next(item for item in fakes.read_json(thesis)["sources"] if item["id"] == "usgs-csv-2026")
        unreadable = data_root / "sector-sources" / "copper" / entry["folder"] / entry["name"]
        self.assertTrue(unreadable.is_file())
        read_bytes = Path.read_bytes

        def refusing(path):
            if Path(path) == unreadable:
                raise PermissionError(13, "Access is denied", str(path))
            return read_bytes(path)

        with mock.patch.object(Path, "read_bytes", refusing):
            reply = view(research, data_root, thesis)
        csv = next(item for item in reply["sources"] if item["id"] == CSV)
        self.assertEqual(csv["state"], "missing")
        self.assertEqual(csv["detail"], "The copper thesis's retained file for usgs-csv-2026 cannot be read on this "
                                        "machine; the reused file is not used.")
        self.assertEqual(reply["verified"], {"sources": 22, "of": 23})
        rule = reply["records"]["r.s0.stage-rule.bauxite"]
        self.assertEqual(rule["state"], "withheld")
        self.assertIn("missing", rule["reason"])
        self.assertEqual(reply["records"]["r.aa.input.refining.bauxite"]["state"], "available")

    def test_an_interpretation_is_withheld_when_a_record_it_reads_is(self):
        reply = self.read("csv-changed")
        reading = reply["records"]["i.us-ratio-is-not-idle-capacity"]
        self.assertEqual(reading["state"], "withheld")
        self.assertEqual(set(reading), WITHHELD)
        self.assertIn("c.s0.output-to-capacity.united-states", reading["reason"])
        self.assertNotIn("r.mcs-al.us.smelters-shut", reading["reason"])  # read, but shown
        self.assertEqual(reply["records"]["r.mcs-al.us.smelters-shut"]["state"], "available")
        self.assertEqual(reply["records"]["i.users-exposed-through-contracts-and-bottlenecks"]["state"], "available")
        self.assertEqual(reply["records"]["i.contract-type-sets-what-moves-cost"]["state"], "available")

    def test_the_reply_counts_the_verified_sources(self):
        reply = self.read("pdf-missing")
        self.assertEqual(reply["verified"], {"sources": 22, "of": 23})
        states = {item["id"]: item["state"] for item in reply["sources"]}
        self.assertEqual(states.pop("usgs-mcs2026-aluminum"), "missing")
        self.assertEqual(set(states.values()), {"verified"})
        on_pdf = {rid for rid, item in COMMITTED.items() if item.get("source") == "usgs-mcs2026-aluminum"}
        self.assertTrue(on_pdf)
        self.assertTrue(all(reply["records"][rid]["state"] == "withheld" for rid in on_pdf))

    def test_a_recorded_review_is_refused(self):
        world = self.world(change=lambda facts: facts.update({"review": {}}))
        with self.assertRaises(AluminumRefused) as caught:
            view(*world)
        self.assertEqual(caught.exception.status, 503)
        self.assertEqual(str(caught.exception), "The package records a review this page version does not read")

    def test_a_missing_package_file_is_503(self):
        research, data_root, thesis = self.world()
        (research / "page.json").unlink()
        with self.assertRaises(AluminumRefused) as caught:
            view(research, data_root, thesis)
        self.assertEqual(caught.exception.status, 503)
        self.assertIn("page.json", str(caught.exception))

    def test_the_view_calls_no_provider(self):
        self.assertIs(self.read()["provider_called"], False)


if __name__ == "__main__":
    unittest.main()
