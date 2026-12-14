"""Valero's server view (company_valero_view, company-research-0.4) on the shared company core and registry.

Every test runs on a SYNTHETIC Valero package in a temporary folder (valero_fakes): the committed records and page with
made-up documents. A document missing or changed withholds only what rests on it; a changed 8-K cover makes its
release "changed". The page is refused when a company market reference stands where the Overview shows values, when a
section is unknown or not listed for the company, or when a references row is a company result. A formula never takes
a reference and a company result together, and a cross-check is sent only when it holds. FCX's reply, through the same
core, stays its golden copy. data/ is never read here except by the FCX golden check, which is skipped without it.
"""
import dataclasses
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import valero_fakes as fakes  # noqa: E402
from test_company_research import DATA, FIXTURES, HAVE_DATA, RESEARCH as FCX_RESEARCH, fixture_subset  # noqa: E402

from second_order import company_core as core, company_registry as registry  # noqa: E402
from second_order import company_research_view as crv, company_valero_view as cv  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FACTS = fakes.read_json(fakes.RESEARCH / "facts.json")
RAW = {record["id"]: record for record in FACTS["records"]}
CLASSES = ("non_gaap", "reference", "direction")
WITHHELD_PUBLISHED = {"id", "kind", "metric", "unit", "period", "basis", "source", "page", "printed_page", "location",
                      *CLASSES, "rests_on", "state", "problem", "value", "display", "quote"}
CAPTION = "Valero's published market reference. Not Valero's margin and not this project's crack."
REFERENCE = "r3-ref-brent-q3-2026"  # a company market reference from the Q3 release
RESULT = "r3-throughput-total-q3-2026"  # a company result from the same release
PAIR = ["q3-cost-of-materials-q3-2026", "r3-cost-of-materials-q3-2026"]  # 10-Q against release; neither is an input
SOURCE_OF = {passage["id"]: passage["source"] for passage in FACTS["passages"]}
BROKEN = {variant: sid for variant, (sid, part, _) in fakes.BROKEN.items() if part == "file"}  # 10-Q, Q3, Houston


def documents(rid: str) -> set:
    """The documents a record rests on: its source, or its inputs' documents."""
    record = RAW[rid]
    return {record["source"]} if "source" in record else set().union(*map(documents, record.get("inputs", {}).values()))


def classification(record: dict) -> dict:
    """How a figure is classified, as sent: non_gaap and reference only when true, direction only when named."""
    flags = {field: True for field in ("non_gaap", "reference") if record.get(field) is True}
    return {**flags, "direction": record["direction"]} if record.get("direction") is not None else flags


def blocks(node, out=None) -> list[dict]:
    """Every resolved text block, however deep."""
    out = [] if out is None else out
    if isinstance(node, dict):
        if "segments" in node and "state" in node:
            out.append(node)
        for value in node.values():
            blocks(value, out)
    elif isinstance(node, list):
        for item in node:
            blocks(item, out)
    return out


def named(node, out=None) -> set:
    """Every record id a page part names in a value, compare, record or ids key, or in a block's refs."""
    out = set() if out is None else out
    if isinstance(node, dict):
        for key, value in node.items():
            if key in ("value", "compare", "record") and isinstance(value, str):
                out.add(value)
            elif key in ("ids", "refs") and isinstance(value, list):
                out.update(item for item in value if item)
            else:
                named(value, out)
    elif isinstance(node, list):
        for item in node:
            named(item, out)
    return out


def answers(reply: dict) -> dict:
    """The answers of a reply (company-page-0.4), by id."""
    return {item["id"]: item for item in reply["page"]["answers"]["items"]}


def bars_records(item: dict) -> list:
    """Every record a fold's bars rows name, in order."""
    return [row["record"] for part in item["detail"]["parts"] if "bars" in part
            for panel in part["bars"]["panels"] for row in panel["rows"]]


def fold_tables(item: dict) -> list:
    """Every table in a fold, boxes opened."""
    found = []
    for part in item["detail"]["parts"]:
        found += [part["table"]] if "table" in part else []
        for box in part.get("boxes", []):
            found += [inner["table"] for inner in box["parts"] if "table" in inner]
    return found


class Worlds(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="second-order-valero-"))
        self.addCleanup(shutil.rmtree, self.root, True)

    def world(self, variant: str = "verified") -> tuple[Path, Path]:
        target = Path(tempfile.mkdtemp(prefix=f"{variant}-", dir=self.root))  # one folder per world, subtests too
        return fakes.synthetic_package(target, variant)

    def reply(self, variant: str = "verified") -> dict:
        return cv.view(*self.world(variant))

    def refused(self, research: Path, documents: Path) -> core.CompanyRefused:
        with self.assertRaises(core.CompanyRefused) as caught:
            cv.view(research, documents)
        return caught.exception

    def resting_on(self, reply: dict, sid: str) -> set:
        return {rid for rid, record in reply["records"].items() if sid in record.get("rests_on", [])}


class Verified(Worlds):
    def test_every_document_verified_gives_0_4_with_classification(self):
        reply = self.reply()
        self.assertEqual((reply["view_version"], reply["company"], reply["provider_called"]),
                         ("company-research-0.4", "valero", False))
        self.assertEqual([s["id"] for s in reply["sources"]], list(registry.COMPANIES["valero"].source_ids))
        self.assertEqual({s["state"] for s in reply["sources"]}, {"verified"})
        self.assertEqual(reply["verified"], 5)
        self.assertEqual(reply["requests"], [])
        self.assertEqual(set(reply["records"]), set(RAW))
        self.assertEqual({r["state"] for r in reply["records"].values()}, {"available"})
        for rid, record in reply["records"].items():
            self.assertEqual(classification(record), classification(RAW[rid]), rid)
        self.assertTrue(any("non_gaap" in r for r in reply["records"].values()))
        self.assertTrue(any("reference" in r for r in reply["records"].values()))
        self.assertTrue(any("direction" in r for r in reply["records"].values()))
        self.assertTrue(any(RAW[rid].get("non_gaap", True) is None for rid in reply["records"]))  # null: left out
        self.assertEqual(reply["records"]["c-margin-per-bbl-q3-2026"]["state"], "available")  # days from its period
        self.assertEqual({b["state"] for b in blocks(reply["page"])}, {"available"})
        self.assertEqual(reply["page"]["sections"]["measures"]["link"], "/fuels")

    def test_a_pair_and_a_rounding_check_are_sent_as_they_are_when_their_records_are_available(self):
        checks = self.reply()["checks"]
        self.assertEqual(checks["pairs"], FACTS["cross_checks"]["pairs"])
        self.assertEqual(len(checks["within_rounding"]), len(FACTS["cross_checks"]["within_rounding"]))
        first, raw = checks["within_rounding"][0], FACTS["cross_checks"]["within_rounding"][0]
        self.assertEqual({k: first[k] for k in ("published", "formula", "inputs")},
                         {k: raw[k] for k in ("published", "formula", "inputs")})
        self.assertEqual(first["half_step"], {name: str(step) for name, step in raw["half_step"].items()})


class Withheld(Worlds):
    def test_a_missing_release_withholds_each_of_its_records_with_only_what_identifies_it(self):
        reply = self.reply("release-missing")
        mine = [r for r in reply["records"].values() if r["kind"] == "published" and r["source"] == fakes.RELEASE]
        self.assertGreater(len(mine), 900)
        for record in mine:
            with self.subTest(record=record["id"]):
                self.assertEqual(record["state"], "withheld")
                self.assertLessEqual(set(record), WITHHELD_PUBLISHED)
                self.assertEqual((record["value"], record["display"], record["quote"]), (None, None, None))
                self.assertEqual(classification(record), classification(RAW[record["id"]]))
                self.assertIn("results release of 22 October 2026", record["problem"])
        others = [r for r in reply["records"].values() if r["kind"] == "published" and r["source"] != fakes.RELEASE]
        self.assertEqual({r["state"] for r in others}, {"available"})

    def test_computed_records_and_page_blocks_naming_them_are_withheld_with_no_words(self):
        reply = self.reply("release-missing")
        resting = self.resting_on(reply, fakes.RELEASE)
        computed = [reply["records"][rid] for rid in resting if reply["records"][rid]["kind"] == "computed"]
        self.assertGreater(len(computed), 50)
        self.assertEqual({(r["state"], r["value"]) for r in computed}, {("withheld", None)})
        self.assertTrue(all("note" not in r for r in computed))
        naming = [b for b in blocks(reply["page"]) if set(b["refs"]) & resting]
        self.assertGreater(len(naming), 10)
        for block in naming:
            self.assertEqual((block["state"], block["segments"]), ("withheld", None))
        clear = [b for b in blocks(reply["page"]) if not set(b["refs"]) & resting and not b["passages"]]
        self.assertTrue(clear and all(b["state"] == "available" for b in clear))

    def test_a_note_on_what_a_document_says_withholds_with_it(self):  # each names its record or passage
        reply, raw = self.reply("release-missing"), fakes.read_json(fakes.RESEARCH / "page.json")
        self.assertEqual({b["state"] for b in reply["page"]["numbers"]["difference"]}, {"withheld"})
        cash = [next(c for c in page["answers"]["items"] if c["id"] == "cash")["detail"]["parts"]
                for page in (raw, reply["page"])]
        at = next(i for i, b in enumerate(cash[0])
                  if b.get("text", "").startswith("The release does not define the payout"))
        self.assertEqual((cash[1][at]["state"], cash[1][at]["segments"]), ("withheld", None))

    def test_tiles_and_section_rows_naming_them_are_withheld(self):
        reply = self.reply("release-missing")
        page, resting = reply["page"], self.resting_on(reply, fakes.RELEASE)
        for part, node in (("tiles", page["tiles"]), ("references", page["sections"]["references"]),
                           ("regions", page["sections"]["regions"])):
            with self.subTest(part=part):
                hit = named(node) & resting
                self.assertTrue(hit)
                self.assertEqual({reply["records"][rid]["state"] for rid in hit}, {"withheld"})
        self.assertEqual(reply["records"][page["tiles"][0]["value"]]["state"], "withheld")
        self.assertEqual(reply["records"]["q3-cf-operating-9m-2026"]["state"], "available")  # the nine-month cash row

    def test_a_missing_release_withholds_the_quarters_cash_row_and_keeps_the_nine_months_and_bridge_c(self):
        # Spec §4.8 (the owner's correction, 2026-12-03): the 10-Q verified, the Q3 release missing.
        reply = self.reply("release-missing")
        state = lambda rid: reply["records"][rid]["state"]  # noqa: E731
        items = answers(reply)
        quarter, nine = items["cash"]["table"]["rows"]
        self.assertEqual({state(rid) for rid in quarter["ids"]}, {"withheld"})
        self.assertEqual({state(rid) for rid in nine["ids"]}, {"available"})
        self.assertEqual(len(bars_records(items["cash"])), 4)
        self.assertEqual({state(rid) for rid in bars_records(items["cash"])}, {"available"})
        bridge_c = fold_tables(items["cash"])[1]
        self.assertTrue(bridge_c["rows"][0]["label"].startswith("Net income"))
        self.assertEqual({state(rid) for row in bridge_c["rows"] for rid in row["ids"] if rid}, {"available"})
        self.assertEqual(items["cash"]["lines"][0]["state"], "available")
        self.assertEqual((items["cash"]["answer"]["state"], items["cash"]["answer"]["segments"]), ("withheld", None))
        self.assertEqual({rid for rid in bars_records(items["margin"]) if state(rid) == "withheld"},
                         {"c-margin-drivers-unexplained-q3-2026", "c-margin-drivers-unexplained-9m-2026"})
        for table in fold_tables(items["income"])[:2]:
            for row in table["rows"]:
                levels = [rid for rid in row["ids"][:2] if rid]
                effect = row["ids"][3]
                self.assertEqual({state(rid) for rid in levels} | {"withheld"}, {"withheld"}, row["label"])
                if effect and effect.startswith("c-bridge-a-"):
                    self.assertEqual(state(effect), "withheld", row["label"])

    def test_a_missing_10q_is_the_reverse(self):
        # Spec §4.8: the Q3 release verified, the 10-Q missing.
        reply = self.reply("10q-missing")
        state = lambda rid: reply["records"][rid]["state"]  # noqa: E731
        items = answers(reply)
        quarter, nine = items["cash"]["table"]["rows"]
        self.assertEqual({state(rid) for rid in quarter["ids"]}, {"available"})
        self.assertEqual({state(rid) for rid in nine["ids"]}, {"withheld"})
        self.assertEqual({state(rid) for rid in bars_records(items["cash"])}, {"withheld"})
        self.assertEqual({state(rid) for row in fold_tables(items["cash"])[1]["rows"] for rid in row["ids"] if rid},
                         {"withheld"})
        self.assertEqual(items["cash"]["lines"][0]["state"], "withheld")
        self.assertEqual({state(rid) for card in ("income", "margin") for row in items[card]["table"]["rows"]
                          for rid in row["ids"]}, {"withheld"})
        self.assertEqual((items["income"]["answer"]["state"], items["income"]["answer"]["segments"]),
                         ("withheld", None))
        self.assertEqual(items["margin"]["answer"]["state"], "available")
        self.assertEqual({state(rid) for rid in bars_records(items["margin"])}, {"withheld"})

    def test_a_changed_houston_exhibit_withholds_the_houston_card_and_keeps_the_rest(self):
        reply = self.reply("news-changed")
        states = {s["id"]: s["state"] for s in reply["sources"]}
        self.assertEqual(states.pop(fakes.NEWS), "changed")
        self.assertEqual(set(states.values()), {"verified"})
        deal = reply["page"]["sections"]["deal"]
        self.assertEqual({(b["state"], b["segments"]) for b in deal["decided"]}, {("withheld", None)})
        self.assertEqual({(b["state"], b["segments"]) for b in deal["estimate_notes"]}, {("withheld", None)})
        for row in deal["estimates"]:
            self.assertEqual(reply["records"][row["record"]]["state"], "withheld")
            self.assertIsNone(reply["records"][row["record"]]["value"])
        resting = self.resting_on(reply, fakes.NEWS)
        rest = [rid for rid in reply["records"] if rid not in resting]
        self.assertEqual({reply["records"][rid]["state"] for rid in rest}, {"available"})
        self.assertEqual({b["state"] for b in blocks(reply["page"]["summary"])}, {"available"})
        self.assertEqual({reply["records"][t["value"]]["state"] for t in reply["page"]["tiles"]}, {"available"})

    def test_a_changed_8k_cover_makes_its_release_changed_and_withholds_what_rests_on_it(self):
        research, documents = self.world("cover-changed")
        entry = next(s for s in fakes.read_json(research / "sources.json")["sources"] if s["id"] == fakes.RELEASE)
        exhibit = fakes.file_path(documents, entry).read_bytes()
        self.assertEqual(sha256(exhibit).hexdigest(), entry["sha256"])  # the exhibit itself verifies
        reply = cv.view(research, documents)
        source = next(s for s in reply["sources"] if s["id"] == fakes.RELEASE)
        self.assertEqual(source["state"], "changed")
        self.assertIn("8-K cover", source["detail"])
        self.assertEqual(reply["verified"], 4)
        resting = self.resting_on(reply, fakes.RELEASE)
        self.assertEqual({reply["records"][rid]["state"] for rid in resting}, {"withheld"})
        self.assertEqual(reply["records"]["q3-cost-of-materials-q3-2026"]["state"], "available")

    def test_a_missing_8k_cover_makes_its_release_missing(self):
        reply = self.reply("cover-missing")
        source = next(s for s in reply["sources"] if s["id"] == fakes.RELEASE)
        self.assertEqual(source["state"], "missing")
        self.assertIn("8-K cover", source["detail"])

    def questions_withheld_with(self, how: str) -> None:
        """For each of the 10-Q, the Q3 release and the Houston release, missing or changed (``how``): a block naming a
        record or citing a passage of that document is withheld with no words, and every other block is shown; a
        general question, naming none, stays shown; the remainders' computations withhold as their records do."""
        for variant, sid in [(variant, sid) for variant, sid in BROKEN.items() if variant.endswith(how)]:
            with self.subTest(variant=variant):
                reply = self.reply(variant)
                self.assertEqual(next(s["state"] for s in reply["sources"] if s["id"] == sid), how)
                differences, questions = (group["items"] for group in reply["page"]["questions"])
                for block in differences + questions:
                    rests = set().union(*map(documents, block["refs"])) | {SOURCE_OF[p] for p in block["passages"]}
                    shown = ("withheld", False) if sid in rests else ("available", True)
                    self.assertEqual((block["state"], block["segments"] is not None), shown, block["refs"])
                self.assertTrue([b for b in questions if b["state"] == "withheld"])
                general = [b for b in questions if not b["refs"] and not b["passages"]]
                self.assertTrue(general and all(b["state"] == "available" for b in general))
                remainders = {b["refs"][-1]: b["state"] for b in differences
                              if b["refs"][-1].startswith("c-margin-drivers-unexplained-")}
                ids = [f"c-margin-drivers-unexplained-{period}" for period in ("q3-2026", "9m-2026", "fy2025")]
                state = "available" if sid == fakes.NEWS else "withheld"  # the Q3 release and the 10-Q, not 2025's
                self.assertEqual(remainders, dict(zip(ids, (state, state, "available"))))
                self.assertEqual(remainders, {rid: reply["records"][rid]["state"] for rid in remainders})

    def test_a_missing_document_withholds_the_open_questions_resting_on_it(self):
        self.questions_withheld_with("missing")

    def test_a_changed_document_withholds_the_open_questions_resting_on_it(self):
        self.questions_withheld_with("changed")


class PageRefusals(Worlds):
    def edited_page(self, change) -> tuple[Path, Path]:
        research, documents = self.world()
        fakes.edit(research / "page.json", change)
        return research, documents

    def test_a_reference_record_in_a_tile_is_refused_naming_the_tile_and_the_record(self):
        error = self.refused(*self.edited_page(lambda page: page["tiles"][1].update(value=REFERENCE)))
        self.assertEqual(error.status, 500)
        self.assertIn("tiles[1].value", str(error))
        self.assertIn(REFERENCE, str(error))

    def test_a_reference_record_in_a_summary_change_or_measures_card_is_refused(self):
        places = {
            "summary[0].text": lambda page: page["summary"][0].update(text=f"It was {{{{{REFERENCE}}}}}."),
            "answers.items[0].lines[0].text":
                lambda page: page["answers"]["items"][0]["lines"][0].update(text=f"It was {{{{{REFERENCE}}}}}."),
            "sections.measures.rule.text":
                lambda page: page["sections"]["measures"]["rule"].update(text=f"It was {{{{{REFERENCE}}}}}."),
        }
        for where, change in places.items():
            with self.subTest(place=where):
                error = self.refused(*self.edited_page(change))
                self.assertEqual(error.status, 500)
                self.assertIn(where, str(error))
                self.assertIn(REFERENCE, str(error))

    def test_a_reference_in_a_numbers_table_or_outside_a_mechanisms_block_is_refused(self):  # ruling R10
        row = lambda page: page["numbers"]["views"][0]["main"]["rows"][0]  # noqa: E731
        error = self.refused(*self.edited_page(lambda page: row(page).update(ids=[REFERENCE, "r3-ref-brent-q3-2025"])))
        self.assertIn(f"numbers.views[0].main.rows[0].ids[0]: names the company market reference {REFERENCE}",
                      str(error))
        error = self.refused(*self.edited_page(lambda page: page["mechanisms"]["steps"][0].update(record=REFERENCE)))
        self.assertIn(f"mechanisms.steps[0].record: names the company market reference {REFERENCE}", str(error))

    def test_the_three_measures_card_names_no_record(self):
        for rid in (REFERENCE, "r3-refining-margin-q3-2026"):
            with self.subTest(record=rid):
                block = lambda page: page["sections"]["measures"]["items"][0]["blocks"][0]  # noqa: E731
                error = self.refused(*self.edited_page(lambda page: block(page).update(text=f"It was {{{{{rid}}}}}.")))
                self.assertEqual(error.status, 500)
                self.assertIn(f"sections.measures.items[0].blocks[0].text: names {rid}; the three-measures card holds "
                              "words only", str(error))

    def test_a_mechanisms_block_naming_a_reference_carries_the_caption(self):
        error = self.refused(*self.edited_page(lambda page: page["mechanisms"]["steps"][0]["blocks"][2].pop("caption")))
        self.assertEqual(error.status, 500)
        self.assertRegex(str(error), r"mechanisms\.steps\[0\]\.blocks\[2\]\.text: names the company market reference "
                                     r"\S+ without its caption")

    def test_an_unknown_section_key_is_refused(self):
        error = self.refused(*self.edited_page(lambda page: page["sections"].update(scenarios={"title": "Scenarios"})))
        self.assertEqual(error.status, 500)
        self.assertIn("sections.scenarios", str(error))
        self.assertIn("an unknown section", str(error))

    def test_a_section_the_registry_does_not_list_for_the_company_is_refused(self):
        research, documents = self.world()
        sources, records, passages, _ = core.read(research, documents, registry.COMPANIES["valero"])
        fewer = dataclasses.replace(registry.COMPANIES["valero"], sections=("regions", "references", "measures"))
        with self.assertRaises(core.CompanyRefused) as caught:
            cv.resolve_page(fakes.read_json(research / "page.json"), records, passages, sources, fewer)
        self.assertEqual(caught.exception.status, 500)
        self.assertIn("sections.deal", str(caught.exception))
        self.assertIn("does not list", str(caught.exception))

    def test_a_company_result_in_the_references_table_is_refused(self):
        change = lambda page: page["sections"]["references"]["tables"][0]["rows"][0].update(ids=[RESULT])  # noqa
        error = self.refused(*self.edited_page(change))
        self.assertEqual(error.status, 500)
        self.assertIn("sections.references.tables[0].rows[0].ids[0]", str(error))
        self.assertIn(RESULT, str(error))

    def test_the_references_caption_is_the_fixed_one(self):
        error = self.refused(*self.edited_page(lambda page: page["sections"]["references"].update(caption="Prices.")))
        self.assertIn("sections.references.caption", str(error))

    def test_the_fuels_link_is_taken_only_on_the_measures_card(self):
        error = self.refused(*self.edited_page(lambda page: page["mechanisms"]["steps"][0].update(link="/fuels")))
        self.assertIn("mechanisms.steps[0].link", str(error))
        error = self.refused(*self.edited_page(lambda page: page["sections"]["measures"].update(link="/metals")))
        self.assertIn("sections.measures.link", str(error))

    def test_the_new_text_keys_are_page_text(self):
        places = {
            "business[1].refineries[0].region":
                lambda page: page["business"][1]["refineries"][0].update(region="Area 9"),
            "business[1].refineries[0].country":
                lambda page: page["business"][1]["refineries"][0].update(country="Zone 9"),
            "business[1].refineries[0].state": lambda page: page["business"][1]["refineries"][0].update(state="Up 9"),
            "sections.measures.aspects[0].crack":
                lambda page: page["sections"]["measures"]["aspects"][0].update(crack="It rose because of 3 things"),
            "sections.measures.aspects[0].references":
                lambda page: page["sections"]["measures"]["aspects"][0].update(references="Prices 4"),
            "sections.measures.aspects[0].margin":
                lambda page: page["sections"]["measures"]["aspects"][0].update(margin="Margin 5"),
            "answers.pointer.caption": lambda page: page["answers"]["pointer"].update(caption="Caption 6"),
            "answers.items[0].more": lambda page: page["answers"]["items"][0].update(more="Bridge 8, line by line"),
            "sections.deal.title": lambda page: page["sections"]["deal"].update(title="The 7 deal"),
        }
        for where, change in places.items():
            with self.subTest(place=where):
                error = self.refused(*self.edited_page(change))
                self.assertEqual(error.status, 500)
                self.assertIn(where, str(error))

    def test_a_table_view_and_an_estimate_date_are_checked(self):
        error = self.refused(*self.edited_page(lambda page: page["sections"]["regions"]["tables"][0].update(view="h1")))
        self.assertIn("sections.regions.tables[0].view", str(error))
        change = lambda page: page["sections"]["deal"]["estimates"][0].update(stated="late October")  # noqa: E731
        self.assertIn("sections.deal.estimates[0].stated", str(self.refused(*self.edited_page(change))))

    def test_an_unknown_page_key_is_refused(self):
        error = self.refused(*self.edited_page(lambda page: page.update(scenarios={"title": "Scenarios"})))
        self.assertIn("page.json.scenarios", str(error))

    # ------------------------------------------------ the answers' shape (spec 2026-12-03 §8)

    def refused_at(self, change, where: str, why: str) -> None:
        error = self.refused(*self.edited_page(change))
        self.assertEqual(error.status, 500)
        self.assertIn("page.json.answers" + (f".{where}" if where else "") + ":", str(error))
        self.assertIn(why, str(error))

    def test_a_reference_in_an_answer_table_or_bars_row_is_refused(self):  # ruling R10
        self.refused_at(lambda page: page["answers"]["items"][0]["table"]["rows"][0]["ids"].__setitem__(0, REFERENCE),
                        "items[0].table.rows[0].ids[0]", f"names the company market reference {REFERENCE}")
        error = self.refused(*self.edited_page(
            lambda page: page["answers"]["items"][2]["detail"]["parts"][1]["bars"]["panels"][0]["rows"][0].update(
                record=REFERENCE)))
        self.assertIn("answers.items[2].detail.parts[1].bars.panels[0].rows[0].record", str(error))
        self.assertIn("the answers", str(error))

    def test_an_answer_part_of_no_known_kind_is_refused(self):
        self.refused_at(lambda page: page["answers"]["items"][0]["detail"]["parts"].append({"chart": "x"}),
                        "items[0].detail.parts[12]", "expected a text block or exactly one of")
        self.refused_at(lambda page: page["answers"]["items"][0]["detail"]["parts"][2].update(table={}),
                        "items[0].detail.parts[2]", "expected a text block or exactly one of")

    def test_an_answer_or_a_fold_with_a_key_too_many_or_too_few_is_refused(self):
        self.refused_at(lambda page: page["answers"]["items"][1].pop("more"), "items[1]", "expected exactly")
        self.refused_at(lambda page: page["answers"]["items"][1]["detail"].update(open="yes"), "items[1].detail",
                        "expected exactly")
        self.refused_at(lambda page: page["answers"].update(extra=[]), "", "expected exactly items and pointer")

    def test_a_table_or_bars_role_outside_its_list_is_refused(self):
        self.refused_at(lambda page: page["answers"]["items"][0]["detail"]["parts"][3]["table"]["rows"][0].update(
            role="total"), "items[0].detail.parts[3].table.rows[0].role", "expected one of line, subtotal, group")
        self.refused_at(
            lambda page: page["answers"]["items"][2]["detail"]["parts"][1]["bars"]["panels"][0]["rows"][0].update(
                role="line"), "items[2].detail.parts[1].bars.panels[0].rows[0].role",
            "expected one of driver, part, open, rounding, total")

    def test_go_other_than_questions_is_refused(self):
        self.refused_at(lambda page: page["answers"]["items"][2]["lines"][1].update(go="numbers"),
                        "items[2].lines[1].go", "expected one of questions")

    def test_a_bars_panel_needs_exactly_one_total_last(self):
        def two_totals(page):
            rows = page["answers"]["items"][1]["detail"]["parts"][4]["bars"]["panels"][0]["rows"]
            rows[0]["role"] = "total"
        self.refused_at(two_totals, "items[1].detail.parts[4].bars.panels[0]", "exactly one total, as its last row")

        def total_first(page):
            rows = page["answers"]["items"][1]["detail"]["parts"][4]["bars"]["panels"][0]["rows"]
            rows.insert(0, rows.pop())
        self.refused_at(total_first, "items[1].detail.parts[4].bars.panels[0]", "exactly one total, as its last row")

    def test_boxes_do_not_nest(self):
        def nest(page):
            boxes = page["answers"]["items"][1]["detail"]["parts"][6]["boxes"]
            boxes[0]["parts"].append({"boxes": [{"title": "Inside", "parts": []}]})
        self.refused_at(nest, "items[1].detail.parts[6].boxes[0].parts[3]", "boxes do not nest")

    def test_the_pointer_needs_its_caption_and_names_no_record(self):
        self.refused_at(lambda page: page["answers"]["pointer"].pop("caption"), "pointer.caption",
                        "expected the fixed caption")
        self.refused_at(lambda page: page["answers"]["pointer"].update(
            text="The quarter's figures are in Numbers, from {{r3-ocf-q3-2026}}."), "pointer",
            "names a record; the pointer holds words only")


class FormulaAndCheckRefusals(Worlds):
    def edited_facts(self, change) -> tuple[Path, Path]:
        research, documents = self.world()
        fakes.edit(research / "facts.json", change)
        return research, documents

    @staticmethod
    def computed(rid: str, inputs: dict, **extra) -> dict:
        return {"id": rid, "kind": "computed", "metric": "A test figure", "value": 0, "decimals": 2,
                "unit": "USD per barrel", "period": RAW[REFERENCE]["period"], "basis": "segment:refining",
                "formula": " + ".join(inputs), "inputs": inputs, **extra}

    def test_a_formula_taking_a_reference_and_a_company_result_is_refused(self):
        mixed = self.computed("c-test-mixed", {"a": REFERENCE, "b": RESULT})
        error = self.refused(*self.edited_facts(lambda facts: facts["records"].append(mixed)))
        self.assertEqual(error.status, 500)
        for part in ("c-test-mixed", REFERENCE, RESULT):
            self.assertIn(part, str(error))

    def test_a_formula_taking_a_reference_through_a_computed_input_is_refused(self):
        spread = self.computed("c-test-spread", {"a": REFERENCE, "b": "r3-ref-wti-q3-2026"}, reference=True,
                               basis="market_reference")
        mixed = self.computed("c-test-mixed", {"a": "c-test-spread", "b": RESULT})
        error = self.refused(*self.edited_facts(lambda facts: facts["records"].extend([mixed, spread])))
        self.assertEqual(error.status, 500)
        for part in ("c-test-mixed", "c-test-spread", RESULT):
            self.assertIn(part, str(error))

    def test_a_pair_with_a_missing_source_is_withheld_with_its_ids(self):
        checks = self.reply("release-missing")["checks"]
        pairs = dict(zip(map(tuple, FACTS["cross_checks"]["pairs"]), checks["pairs"]))
        self.assertEqual(pairs[tuple(PAIR)], {"state": "withheld", "ids": PAIR})
        both_elsewhere = [p for p in FACTS["cross_checks"]["pairs"]
                          if all(RAW[i].get("source") in ("10k-2025", "10q-2026q3") for i in p)]
        self.assertTrue(both_elsewhere)
        for pair in both_elsewhere:
            self.assertEqual(pairs[tuple(pair)], pair)
        for item, raw in zip(checks["within_rounding"], FACTS["cross_checks"]["within_rounding"]):
            ids = [raw["published"], *raw["inputs"].values()]
            if any(RAW[i].get("source") == fakes.RELEASE for i in ids):  # every item reads the Q3 or full-year release
                self.assertEqual(item, {"state": "withheld", "ids": ids})
            else:
                self.assertEqual(item["published"], raw["published"])

    def test_a_rounding_check_that_does_not_hold_refuses(self):
        first = FACTS["cross_checks"]["within_rounding"][0]
        error = self.refused(*self.edited_facts(
            lambda facts: facts["cross_checks"]["within_rounding"][0].update(formula="2000 * m / (t * days)")))
        self.assertEqual(error.status, 500)
        self.assertIn("within_rounding[0]", str(error))
        self.assertIn(first["published"], str(error))

    def disagreeing(self, change) -> core.CompanyRefused:
        def edit(facts):
            change(next(r for r in facts["records"] if r["id"] == PAIR[0]))
        error = self.refused(*self.edited_facts(edit))
        self.assertEqual(error.status, 500)
        self.assertIn(PAIR[0], str(error))
        self.assertIn(PAIR[1], str(error))
        return error

    def test_a_pair_differing_in_value_refuses(self):
        self.assertIn("value", str(self.disagreeing(lambda r: r.update(value=32742, display="32,742"))))

    def test_a_pair_differing_in_unit_refuses(self):
        self.assertIn("unit", str(self.disagreeing(lambda r: r.update(unit="USD billions"))))

    def test_a_pair_differing_in_non_gaap_refuses(self):
        self.assertIn("non_gaap", str(self.disagreeing(lambda r: r.update(non_gaap=True))))

    def test_a_pair_differing_in_reference_refuses(self):
        self.assertIn("reference", str(self.disagreeing(lambda r: r.update(reference=True))))


class Registry(unittest.TestCase):
    def test_the_two_companies(self):
        fcx, valero = registry.COMPANIES["fcx"], registry.COMPANIES["valero"]
        self.assertEqual(list(registry.COMPANIES), ["fcx", "valero"])
        self.assertEqual((fcx.source_ids, fcx.view_version, fcx.page_version, fcx.classified, fcx.sections),
                         (crv.SOURCE_IDS, "company-research-0.2", "company-page-0.2", False, ()))
        self.assertEqual((valero.source_ids, valero.view_version, valero.page_version, valero.classified,
                          valero.sections),
                         (("10k-2025", "10q-2026q3", "release-2026q3", "news-2026-10-30", "release-2025q4"),
                          "company-research-0.4", "company-page-0.4", True,
                          ("regions", "references", "measures", "deal")))
        self.assertEqual((fcx.research, valero.research), (ROOT / "research" / "fcx", ROOT / "research" / "valero"))
        self.assertEqual(set(valero.short_names), set(valero.source_ids))

    def test_an_unknown_company_is_a_404_refusal(self):
        for unknown in ("xom", "FCX", "", None):
            with self.subTest(company=unknown), self.assertRaises(core.CompanyRefused) as caught:
                registry.company(unknown)
            self.assertEqual(caught.exception.status, 404)
            self.assertEqual(str(caught.exception), "No company research is published under that address")
        self.assertIs(registry.company("valero"), registry.COMPANIES["valero"])


class FcxThroughTheCore(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="second-order-valero-fcx-"))
        self.addCleanup(shutil.rmtree, self.root, True)

    def test_the_fcx_view_uses_the_core(self):
        self.assertIs(crv.CompanyRefused, core.CompanyRefused)
        self.assertIs(crv.verify, core.verify)
        self.assertIs(crv.SHORT_NAMES, registry.COMPANIES["fcx"].short_names)
        self.assertEqual((crv.RESEARCH_DIR, crv.SOURCES_DIR),
                         (registry.COMPANIES["fcx"].research, registry.COMPANIES["fcx"].sources))

    def test_fcx_through_the_core_equals_its_golden_copies(self):
        public = self.root / "public-research"  # as the fixtures were built: without the private acquisitions
        shutil.copytree(FCX_RESEARCH, public, ignore=shutil.ignore_patterns("fcx-filings-*", "fcx-news-*"))
        states = [("company-fcx-unavailable.json", self.root / "no-data")]
        if HAVE_DATA:
            states.append(("company-fcx-view.json", DATA))
        for fixture, documents in states:
            with self.subTest(fixture=fixture):
                golden = json.loads((FIXTURES / fixture).read_text(encoding="utf-8"))
                self.assertEqual(fixture_subset(crv.view(public, documents)), golden)


class Imports(unittest.TestCase):
    def test_the_valero_view_loads_no_fuels_module(self):
        code = ("import sys; import second_order.company_valero_view, second_order.company_registry; "
                "print(sorted(m for m in sys.modules if m.startswith('second_order.fuels')))")
        done = subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.strip(), "[]")


if __name__ == "__main__":
    unittest.main()
