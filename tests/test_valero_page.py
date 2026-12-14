"""Valero's company page texts and tables (research/valero/page.json, company-page-0.4), written by
research/valero/tools/build_page.py from research/valero/facts.json.

The page shows how fuel market conditions reach Valero's operations, results and cash. Every number in it is a
record; the page's own words hold placeholders, never digits but years and form names. Interpretation is AI-drafted and
awaits the owner's review. The company's market references stay off the Overview and carry their fixed caption.

These tests read the committed package only and write nothing.
"""
import importlib.util
import json
import re
import unittest
from decimal import Decimal
from pathlib import Path

from second_order.phrase_rule import refused_phrase

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "research" / "valero"
BUILDER = RESEARCH / "tools" / "build_page.py"
FACTS = json.loads((RESEARCH / "facts.json").read_bytes().decode("utf-8"))
RECORDS = {record["id"]: record for record in FACTS["records"]}
PASSAGES = {passage["id"] for passage in FACTS["passages"]}

REFERENCE_CAPTION = "Valero's published market reference. Not Valero's margin and not this project's crack."
PLACEHOLDER = re.compile(r"\{\{([a-z0-9][a-z0-9-]*)(?:\|(signed|size))?\}\}")
YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
FORMS = re.compile(r"\b(?:10-K|10-Q|8-K)\b")
BANNED = re.compile(r"\b(?:captur\w*|beat\w*\s+the\s+crack|valuation\w*|undervalued|overvalued|fair\s+value|"
                    r"intrinsic\s+value|target\s+price|price\s+target|ratings?|recommend\w*|overweight|underweight|"
                    r"upside|downside)\b", re.IGNORECASE)
REF_KEYS = ("value", "compare", "record")
# Keys whose strings are ids, dates, links or period labels rather than the page's own words.
NOT_PROSE = {"id", "kind", "value", "compare", "record", "ids", "passages", "link", "figures_to", "stated",
             "page_version", "view", "columns"}
VIEW_KINDS = {"q": "quarter", "9m": "nine_months", "year": "year"}
# The Open questions that name no record and cite no passage: each says only what is still to be found (the owner's
# round of 2026-11-18). Any other Open question makes a claim, so it names the records or passages it rests on.
GENERAL_QUESTIONS = (
    "What \"Brent\" and \"Dated Brent\" each stand for in the company's market references, which are under Numbers "
    "with their caption. A definition is still to be found.",
    "The split of operating costs into fixed and variable is still to be found. Without it, the volume effect on costs "
    "per barrel is a direction, not a size.",
)
TEN_Q_DRIVERS = {"q3-p-refining-q3-distillate", "q3-p-refining-q3-gasoline", "q3-p-refining-q3-throughput"}


def load_page() -> dict:
    return json.loads((RESEARCH / "page.json").read_bytes().decode("utf-8"))


def walk(node):
    """Every (key, value) pair in the page, however deep."""
    if isinstance(node, dict):
        for name, value in node.items():
            yield name, value
            yield from walk(value)
    elif isinstance(node, list):
        for item in node:
            yield from walk(item)


def prose(node):
    """The page's own words: every string not under an id, date, link or period-label key."""
    if isinstance(node, dict):
        for name, value in node.items():
            if name in NOT_PROSE:
                continue
            if isinstance(value, str):
                yield name, value
            else:
                yield from prose(value)
    elif isinstance(node, list):
        for item in node:
            yield from prose(item)


def blocks(node) -> list[dict]:
    out = []
    if isinstance(node, dict):
        if "kind" in node and "text" in node:
            out.append(node)
        for value in node.values():
            out.extend(blocks(value))
    elif isinstance(node, list):
        for item in node:
            out.extend(blocks(item))
    return out


def tables(node, view=None) -> list[tuple[str | None, dict]]:
    """Every table (columns and rows of ids), with the Numbers view it sits in, if any: a Numbers view by its id, a
    section's table by its "view" key."""
    out = []
    if isinstance(node, dict):
        here = node["id"] if "main" in node and node.get("id") in VIEW_KINDS else node.get("view", view)
        if "columns" in node and "rows" in node:
            out.append((here, node))
        for value in node.values():
            out.extend(tables(value, here))
    elif isinstance(node, list):
        for item in node:
            out.extend(tables(item, view))
    return out


def named(node) -> set[str]:
    """Every record a part of the page names: placeholders, record keys and table ids."""
    found = set()
    if isinstance(node, str):
        return {match.group(1) for match in PLACEHOLDER.finditer(node)}
    if isinstance(node, dict):
        for name, value in node.items():
            if name in REF_KEYS and isinstance(value, str):
                found.add(value)
            elif name == "ids":
                found.update(item for item in value if item)
            else:
                found |= named(value)
    elif isinstance(node, list):
        for item in node:
            found |= named(item)
    return found


def is_reference(record_id: str) -> bool:
    return RECORDS[record_id].get("reference") is True


def is_capacity(record_id: str) -> bool:
    return "capacity" in RECORDS[record_id]["metric"].lower()


def is_throughput(record_id: str) -> bool:
    return RECORDS[record_id]["unit"] == "thousand barrels per day" and not is_capacity(record_id)


def is_margin_per_barrel(record_id: str) -> bool:
    record = RECORDS[record_id]
    return record["unit"] == "USD per barrel" and bool(re.search(r"margin per barrel", record["metric"], re.I))


class Builder(unittest.TestCase):
    def test_page_json_is_what_the_builder_writes(self):
        spec = importlib.util.spec_from_file_location("valero_build_page", BUILDER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(load_page(), module.page(),
                         "page.json is stale; run python -I research/valero/tools/build_page.py")
        self.assertEqual(load_page()["page_version"], "company-page-0.4")

    def test_the_committed_files_are_lf(self):
        for path in [RESEARCH / "page.json", *sorted((RESEARCH / "tools").glob("*.py"))]:
            self.assertNotIn(b"\r", path.read_bytes(), path.name)


class Content(unittest.TestCase):
    def setUp(self):
        self.page = load_page()

    def test_every_placeholder_and_id_names_a_record_and_every_passage_exists(self):
        names = named(self.page)
        self.assertTrue(names)
        self.assertEqual(sorted(name for name in names if name not in RECORDS), [])
        cited = {passage for key, value in walk(self.page) if key == "passages" for passage in value}
        self.assertTrue(cited)
        self.assertEqual(sorted(cited - PASSAGES), [])
        for key, text in prose(self.page):
            rest = PLACEHOLDER.sub("", text)
            self.assertNotIn("{", rest, text)
            self.assertNotIn("}", rest, text)

    def test_no_text_has_a_typed_digit_but_years_and_form_names(self):
        for key, text in prose(self.page):
            rest = YEAR.sub("", FORMS.sub("", PLACEHOLDER.sub("", text)))
            self.assertIsNone(re.search(r"\d", rest), f"{key}: {text}")
        for view, table in tables(self.page):
            for at, header in enumerate(table["columns"]):
                labels = {RECORDS[row["ids"][at]]["period"]["label"] for row in table["rows"] if row["ids"][at]}
                rest = header
                for label in labels:
                    rest = rest.replace(label, "")
                rest = YEAR.sub("", FORMS.sub("", rest))
                self.assertIsNone(re.search(r"\d", rest), f"{table.get('title')}: column {header}")

    def test_no_text_says_captured_beat_the_crack_or_a_valuation_word(self):
        for key, text in prose(self.page):
            self.assertIsNone(BANNED.search(text), f"{key}: {text}")
            self.assertFalse(refused_phrase(text), f"{key}: {text}")
            self.assertNotIn("snapshot", text.lower(), text)
        self.assertNotIn("fuels-crack", json.dumps(self.page))

    def test_no_overview_element_names_a_reference_record(self):
        overview = {"tiles": self.page["tiles"], "summary": self.page["summary"],
                    "summary_more": self.page["summary_more"], "answers": self.page["answers"],
                    "measures": self.page["sections"]["measures"]}
        for part, node in overview.items():
            self.assertEqual(sorted(name for name in named(node) if is_reference(name)), [], part)

    def test_every_references_row_is_a_reference_record_and_carries_the_caption(self):
        references = self.page["sections"]["references"]
        self.assertEqual(references["caption"], REFERENCE_CAPTION)
        rows = [row for _, table in tables(references) for row in table["rows"]]
        self.assertTrue(rows)
        for row in rows:
            ids = [item for item in row["ids"] if item]
            self.assertTrue(ids, row["label"])
            self.assertTrue(all(is_reference(item) for item in ids), row["label"])
        elsewhere = {key: value for key, value in self.page.items() if key != "sections"}
        elsewhere["sections"] = {key: value for key, value in self.page["sections"].items() if key != "references"}
        for _, table in tables(elsewhere):
            self.assertEqual(sorted(name for name in named(table) if is_reference(name)), [], table.get("title"))
        for block in blocks(elsewhere):
            if any(is_reference(name) for name in named(block["text"])):
                self.assertEqual(block.get("caption"), REFERENCE_CAPTION, block["text"])

    def test_fixed_costs_are_never_attached_to_the_margin_per_barrel(self):
        for block in blocks(self.page):
            margin = any(is_margin_per_barrel(name) for name in named(block["text"])) or \
                re.search(r"margin (?:per|a) barrel", block["text"], re.I)
            if margin:
                self.assertIsNone(re.search(r"\bfixed\b", block["text"], re.I), block["text"])

    def test_no_table_mixes_period_kinds(self):
        # The three answer-card tables hold one period kind per row instead (spec 2026-12-03 §5); the per-row rule is
        # pinned in test_valero_answers. Every other table, the answers' detail tables included, holds one kind.
        cards = [item["table"] for item in self.page["answers"]["items"]]
        found = [(view, table) for view, table in tables(self.page) if not any(table is card for card in cards)]
        self.assertTrue(found)
        for view, table in found:
            title = table.get("title")
            self.assertTrue(all(len(row["ids"]) == len(table["columns"]) for row in table["rows"]), title)
            kinds = {RECORDS[item]["period"]["kind"] for row in table["rows"] for item in row["ids"] if item}
            self.assertEqual(len(kinds), 1, f"{title}: {sorted(kinds)}")
            if view is not None:
                self.assertEqual(kinds, {VIEW_KINDS[view]}, title)
        for table in self.page["numbers"]["dated"]:
            kinds = {RECORDS[item]["period"]["kind"] for row in table["rows"] for item in row["ids"] if item}
            self.assertLessEqual(kinds, {"as_of", "outlook"}, table["title"])

    def test_no_table_row_mixes_bases(self):
        # The reader's rule (frontend/src/companyResearch.ts), guarded at the source: a row's unit line names one basis.
        rows = [row for _, table in tables(self.page) for row in table["rows"]]
        self.assertTrue(rows)
        for row in rows:
            bases = {RECORDS[item]["basis"] for item in row["ids"] if item}
            self.assertLessEqual(len(bases), 1, f"{row['label']}: {sorted(bases)}")

    def test_every_reading_sits_under_the_review_stamp(self):
        self.assertEqual(self.page["review"], {"author": "Claude (AI-drafted)", "state": "awaiting the owner's review"})
        self.assertTrue([block for block in blocks(self.page) if block["kind"] == "reading"])
        self.assertNotEqual(self.page["review"]["state"], "reviewed")
        keys = {key for key, _ in walk(self.page)}
        self.assertEqual(sorted(key for key in keys if "owner" in key or key.startswith("reviewed")), [])

    def test_no_scenarios_and_no_ratio_of_throughput_to_capacity(self):
        self.assertNotIn("scenarios", {key for key, _ in walk(self.page)})
        for record in FACTS["records"]:
            if record["kind"] == "computed":
                inputs = list(record["inputs"].values())
                self.assertFalse(any(map(is_capacity, inputs)) and any(map(is_throughput, inputs)), record["id"])
        rows = [row for _, table in tables(self.page) for row in table["rows"]]
        for part in [*blocks(self.page), *rows]:
            names = named(part.get("text", part))
            self.assertFalse(any(map(is_capacity, names)) and any(map(is_throughput, names)), part)

    def test_differences_recorded_are_notes_naming_their_difference_records(self):
        groups = self.page["questions"]
        self.assertEqual([group["title"] for group in groups], ["Differences recorded", "Open questions"])
        differences = re.compile(r"^c-(?:difference|margin-drivers-unexplained)-")
        covered = set()
        for item in groups[0]["items"]:
            self.assertEqual(item["kind"], "note", item["text"])
            names = {name for name in named(item["text"]) if differences.match(name)}
            self.assertTrue(names, item["text"])
            covered |= names
        self.assertEqual(covered, {record_id for record_id in RECORDS if differences.match(record_id)})
        self.assertTrue(groups[1]["items"])

    def test_every_open_question_names_what_it_rests_on_but_the_listed_general_ones(self):
        items = self.page["questions"][1]["items"]
        general = [item["text"] for item in items if not named(item["text"]) and not item.get("passages")]
        self.assertEqual(general, list(GENERAL_QUESTIONS))
        for item in [*items, *self.page["questions"][0]["items"]]:
            self.assertEqual(item.get("caption"), None, item["text"])
            self.assertEqual(sorted(name for name in named(item["text"]) if is_reference(name)), [], item["text"])

    def test_each_remainder_line_shows_its_computation_and_its_limitation(self):
        """The margin change less each driver the remainder's formula takes, each a record, the remainder named last
        (the line is about it); the drivers approximate, in words, with no typed digit and no explanation."""
        lines = self.page["questions"][0]["items"]
        for record_id in sorted(rid for rid in RECORDS if rid.startswith("c-margin-drivers-unexplained-")):
            with self.subTest(remainder=record_id):
                line = next(item for item in lines if record_id in named(item["text"]))
                order = [match.group(1) for match in PLACEHOLDER.finditer(line["text"])]
                self.assertEqual(order[-1], record_id)
                self.assertEqual(set(order), {record_id, *RECORDS[record_id]["inputs"].values()})
                self.assertRegex(line["text"], r"approximate amount")
                self.assertRegex(line["text"], r"do not say what \"approximately\" covers")
                self.assertRegex(line["text"], r"rounding assumption")
                # Each states its own limitation: another line may be withheld while this one shows.
                self.assertNotRegex(line["text"], r"same limitation|\btoo\b")

    def test_the_remainders_open_question_offers_no_explanation(self):
        remainder = "c-margin-drivers-unexplained-q3-2026"
        found = [item for item in self.page["questions"][1]["items"] if remainder in named(item["text"])]
        self.assertEqual(len(found), 1)
        self.assertEqual(named(found[0]["text"]), {remainder})
        self.assertEqual(set(found[0]["passages"]), TEN_Q_DRIVERS)
        about = [block for block in blocks(self.page) if remainder in named(block["text"])]
        # The open question, its difference recorded, card 3's note and fold 3's open part.
        self.assertEqual(len(about), 4)
        for block in about:
            self.assertIsNone(re.search(r"other products|crude differential|compliance", block["text"], re.I),
                              block["text"])

    def test_every_houston_estimate_is_stated_on_the_release_date(self):
        deal = self.page["sections"]["deal"]
        self.assertTrue(deal["decided"])
        self.assertTrue(deal["estimates"])
        for estimate in deal["estimates"]:
            self.assertEqual(estimate["stated"], "2026-10-30", estimate["label"])
            record = RECORDS[estimate["record"]]
            self.assertEqual((record["source"], record["period"]["kind"]), ("news-2026-10-30", "outlook"))
        self.assertEqual(deal["computed"], [])

    def test_the_cash_and_capital_lines_reconcile_to_the_printed_totals(self):
        """As the company's reconciliations print them: the capital lines add to capital investments, the adjustments
        lead to capital investments attributable to Valero, and operating cash less the excluded lines is the adjusted
        measure."""
        found = [table for _, table in tables(self.page["numbers"]) if table["title"] == "Cash and capital"]
        self.assertEqual(len(found), 3)
        for table in found:
            rows = {row["label"]: row["ids"] for row in table["rows"]}
            for at, column in enumerate(table["columns"]):
                def value(label):
                    return Decimal(str(RECORDS[rows[label][at]]["value"]))

                def total(prefixes):
                    return sum((value(label) for label in rows if label.startswith(prefixes) and rows[label][at]),
                               Decimal(0))
                lines = total(("Capital expenditures", "Deferred turnaround", "Investments in nonconsolidated"))
                self.assertEqual(lines, value("Capital investments"), column)
                self.assertEqual(value("Capital investments") + total(("Adjustment:",)),
                                 value("Capital investments attributable to Valero"), column)
                self.assertEqual(value("Net cash provided by operating activities") - total(("Excluded:",)),
                                 value("Adjusted net cash provided by operating activities"), column)


class Shape(unittest.TestCase):
    """The keys the brief names for company-page-0.3, with the answers of company-page-0.4: FCX's core keys, Valero's
    tabs, and four sections."""

    def setUp(self):
        self.page = load_page()

    def test_the_question_is_the_owners_wording_and_the_page_stays_a_draft(self):
        # Reworded by the owner on 2026-11-21. "drivers", not "drove": the phrase rule refuses "drove" in the page's
        # own words, and the drivers are the company's, as its documents state them.
        self.assertEqual(self.page["question"], "What changed in Valero's refining margin, operating income and cash "
                         "flow in 2026, and what did the company say were the drivers of those changes?")
        self.assertFalse(refused_phrase(self.page["question"]))
        self.assertEqual(self.page["review"], {"author": "Claude (AI-drafted)", "state": "awaiting the owner's review"})

    def test_the_overview_follows_the_spec(self):
        self.assertEqual(self.page["company"],
                         {"name": "Valero Energy", "short": "VLO", "kicker": "Company research · petroleum refiner"})
        tiles = [(tile["value"], tile.get("compare")) for tile in self.page["tiles"]]
        self.assertEqual(tiles, [
            ("r3-throughput-total-q3-2026", "r3-throughput-total-q3-2025"),
            ("r3-refining-margin-per-bbl-q3-2026", "r3-refining-margin-per-bbl-q3-2025"),
            ("r3-capital-investments-attributable-9m-2026", None),
            ("r3-debt-total-2026-09-30", "r3-bs-cash-2026-09-30"),
        ])
        self.assertEqual([item["id"] for item in self.page["answers"]["items"]], ["income", "cash", "margin"])
        market = self.page["answers"]["pointer"]
        self.assertEqual(named(market), set())
        self.assertEqual(market["caption"], REFERENCE_CAPTION)

    def test_the_tabs_carry_their_parts(self):
        self.assertEqual(sorted(self.page["sections"]), ["deal", "measures", "references", "regions"])
        self.assertEqual([view["id"] for view in self.page["numbers"]["views"]], ["q", "9m", "year"])
        self.assertEqual(self.page["sections"]["measures"]["link"], "/fuels")
        self.assertEqual(named(self.page["sections"]["measures"]), set(), "the measures card holds words only")
        self.assertEqual(sorted(self.page["mechanisms"]), ["limits", "steps"])
        self.assertEqual(len(self.page["mechanisms"]["limits"]), 5)
        checks = ("c-throughput-regions-", "c-margin-regions-", "c-oi-regions-")
        for table in self.page["sections"]["regions"]["tables"]:
            ids = [item for item in table["rows"][-1]["ids"] if item]
            self.assertEqual([prefix for prefix in checks if any(item.startswith(prefix) for item in ids)],
                             list(checks), table["title"])
        bridges = {table["title"]: table for view in self.page["numbers"]["views"] for table in view["more"]
                   if table["title"].startswith("Bridge C")}
        self.assertTrue(bridges)
        for table in bridges.values():
            self.assertTrue(table["rows"][0]["ids"][0].startswith("q3-cf-net-income-"), table["title"])
            self.assertEqual(RECORDS[table["rows"][0]["ids"][0]]["basis"], "consolidated")

    def test_the_method_states_the_release_formula_and_the_unknown_rounding(self):
        checks = self.page["method"]["checks"]
        formula = [block for block in checks if {"r3-p-per-barrel-note", "r3-p-per-barrel-note-volumes"}
                   <= set(block.get("passages", []))]
        self.assertTrue(formula)
        self.assertTrue([block for block in checks if re.search(r"rounding", block["text"])
                         and re.search(r"unknown", block["text"])])


if __name__ == "__main__":
    unittest.main()
