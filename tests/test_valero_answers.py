"""Valero's "What changed" answers (spec
docs/superpowers/specs/2026-12-03-valero-what-changed-design.md (private; not in the public repository)).

The 27 computed changes and effects of spec §6, read from the committed package only. These tests write nothing.
"""
import json
import re
import unittest
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "research" / "valero"
FACTS = json.loads((RESEARCH / "facts.json").read_bytes().decode("utf-8"))
RECORDS = {record["id"]: record for record in FACTS["records"]}

NEW = {  # spec §6: id -> value
    "c-bridge-a-change-retention-q3-2026": -50, "c-bridge-a-change-other-opex-q3-2026": -13,
    "c-bridge-a-change-lifo-9m-2026": -44, "c-bridge-a-change-retention-9m-2026": -50,
    "c-bridge-a-change-other-opex-9m-2026": 21,
    "c-bridge-a-effect-adj-opex-q3-2026": -38, "c-bridge-a-effect-da-q3-2026": 148,
    "c-bridge-a-effect-retention-q3-2026": 50, "c-bridge-a-effect-other-opex-q3-2026": 13,
    "c-bridge-a-effect-adj-opex-9m-2026": -49, "c-bridge-a-effect-da-9m-2026": 82, "c-bridge-a-effect-lifo-9m-2026": 44,
    "c-bridge-a-effect-retention-9m-2026": 50, "c-bridge-a-effect-impairment-9m-2026": 1131,
    "c-bridge-a-effect-other-opex-9m-2026": -21,
    "c-ocf-change-q3-2026": 5051, "c-ocf-change-working-capital-q3-2026": -851, "c-ocf-change-9m-2026": 10133,
    "c-bridge-c-change-net-income-9m-2026": 11307, "c-bridge-c-change-da-9m-2026": -80,
    "c-bridge-c-change-impairment-9m-2026": -1131, "c-bridge-c-change-deferred-tax-9m-2026": -287,
    "c-bridge-c-change-deferred-charges-9m-2026": 17, "c-bridge-c-change-long-term-liabilities-9m-2026": 5,
    "c-bridge-c-change-other-operating-9m-2026": 582, "c-bridge-c-change-noncash-9m-2026": -894,
    "c-bridge-c-change-working-capital-9m-2026": -280,
}
PERIOD_MIX = "a change between the period and the same period a year earlier"
BRIDGE_C_LINES = ("da", "impairment", "deferred-tax", "deferred-charges", "long-term-liabilities", "other-operating")
# Bridge A lines whose change is none: zero in both quarters (spec §4.4, the Q3 table's LIFO and impairment rows).
NO_CHANGE = {"c-bridge-a-effect-lifo-q3-2026", "c-bridge-a-effect-impairment-q3-2026"}


def value(rid: str) -> Decimal:
    """A record's value as an exact decimal; a line whose change is none counts as zero."""
    return Decimal(0) if rid in NO_CHANGE else Decimal(str(RECORDS[rid]["value"]))


class Records(unittest.TestCase):
    def test_the_new_records_hold_the_spec_values(self):
        self.assertEqual(len(NEW), 27)
        for rid, expected in NEW.items():
            record = RECORDS[rid]
            self.assertEqual((record["kind"], record["unit"], record["decimals"], record["period_mix"]),
                             ("computed", "USD millions", 0, PERIOD_MIX), rid)
            self.assertEqual(Decimal(str(record["value"])), Decimal(expected), rid)

    def test_each_new_record_is_a_difference_of_its_two_rows_records(self):
        for rid in NEW:
            record = RECORDS[rid]
            now, before = (RECORDS[record["inputs"][key]] for key in ("now", "before"))
            effect = "-effect-" in rid
            self.assertEqual(record["formula"], "before - now" if effect else "now - before", rid)
            difference = Decimal(str(now["value"])) - Decimal(str(before["value"]))
            self.assertEqual(Decimal(str(record["value"])), -difference if effect else difference, rid)
            self.assertEqual(record["period"], now["period"], rid)
            self.assertEqual({record["basis"], before["basis"]}, {now["basis"]}, rid)
            self.assertEqual(now["period"]["kind"], before["period"]["kind"], rid)
            self.assertEqual((now["period"]["label"][-4:], before["period"]["label"][-4:]), ("2026", "2025"), rid)

    def test_non_gaap_is_set_exactly_on_the_adjusted_opex_effects(self):
        flagged = sorted(rid for rid in NEW if RECORDS[rid].get("non_gaap") is True)
        self.assertEqual(flagged, ["c-bridge-a-effect-adj-opex-9m-2026", "c-bridge-a-effect-adj-opex-q3-2026"])

    def test_the_bridge_effects_and_changes_add_up(self):
        for period in ("q3", "9m"):
            with self.subTest(period=period):
                margin = value(f"q3-mda-ref-margin-chg-{period}-2026")
                adjusted = value(f"q3-mda-ref-adj-operating-income-chg-{period}-2026")
                gaap = value(f"q3-mda-ref-operating-income-chg-{period}-2026")
                upper = [value(f"c-bridge-a-effect-{line}-{period}-2026") for line in ("adj-opex", "da")]
                self.assertEqual(margin + sum(upper), adjusted)
                lower = [value(f"c-bridge-a-effect-{line}-{period}-2026")
                         for line in ("lifo", "retention", "impairment", "other-opex")]
                self.assertEqual(adjusted + sum(lower), gaap)
        lines = sum(value(f"c-bridge-c-change-{line}-9m-2026") for line in BRIDGE_C_LINES)
        self.assertEqual(lines, value("c-bridge-c-change-noncash-9m-2026"))
        parts = sum(value(f"c-bridge-c-change-{line}-9m-2026") for line in ("net-income", "noncash", "working-capital"))
        self.assertEqual(parts, value("c-ocf-change-9m-2026"))
        self.assertEqual(value("q3-mda-ref-impairment-chg-9m-2026"), -value("c-bridge-a-effect-impairment-9m-2026"))


# ---------------------------------------------------------------- the page (spec §4, §7)

REFERENCE_CAPTION = "Valero's published market reference. Not Valero's margin and not this project's crack."
PLACEHOLDER = re.compile(r"\{\{([a-z0-9][a-z0-9-]*)(?:\|(signed|size))?\}\}")
ANSWER_ROWS = {  # spec §4.3: each card's rows, (2026, 2025, change)
    "income": [["q3-mda-ref-operating-income-q3-2026", "q3-mda-ref-operating-income-q3-2025",
                "q3-mda-ref-operating-income-chg-q3-2026"],
               ["q3-mda-ref-operating-income-9m-2026", "q3-mda-ref-operating-income-9m-2025",
                "q3-mda-ref-operating-income-chg-9m-2026"]],
    "cash": [["r3-ocf-q3-2026", "r3-ocf-q3-2025", "c-ocf-change-q3-2026"],
             ["q3-cf-operating-9m-2026", "q3-cf-operating-9m-2025", "c-ocf-change-9m-2026"]],
    "margin": [["q3-mda-ref-margin-q3-2026", "q3-mda-ref-margin-q3-2025", "q3-mda-ref-margin-chg-q3-2026"],
               ["q3-mda-ref-margin-9m-2026", "q3-mda-ref-margin-9m-2025", "q3-mda-ref-margin-chg-9m-2026"]],
}
TILES = ["throughput", "margin-per-barrel", "capital-investments", "debt"]
WORKING_CAPITAL_BAR = "Contribution of the change in working capital to cash, lower"


def load_page() -> dict:
    return json.loads((RESEARCH / "page.json").read_bytes().decode("utf-8"))


def named(node) -> set:
    """Every record a part names: placeholders, record keys and table ids."""
    if isinstance(node, str):
        return {match.group(1) for match in PLACEHOLDER.finditer(node)}
    found = set()
    if isinstance(node, dict):
        for key, item in node.items():
            if key in ("value", "compare", "record") and isinstance(item, str):
                found.add(item)
            elif key == "ids":
                found.update(rid for rid in item if rid)
            else:
                found |= named(item)
    elif isinstance(node, list):
        for item in node:
            found |= named(item)
    return found


def parts_of(node) -> list:
    """Every part of every fold, boxes opened, however deep."""
    out = []
    for part in node:
        out.append(part)
        if "boxes" in part:
            for box in part["boxes"]:
                out.extend(parts_of(box["parts"]))
    return out


def blocks_of(node) -> list:
    """Every text block, however deep."""
    if isinstance(node, dict):
        own = [node] if "kind" in node and "text" in node else []
        return own + [block for item in node.values() for block in blocks_of(item)]
    if isinstance(node, list):
        return [block for item in node for block in blocks_of(item)]
    return []


def signed_millions(rid: str, role: str) -> Decimal:
    """A bars row's value in USD millions: billions × 1000, a driver signed by its direction word (spec §4.7)."""
    record = RECORDS[rid]
    amount = Decimal(str(record["value"])) * (1000 if record["unit"] == "USD billions" else 1)
    if role == "driver":
        return -amount if record["direction"] in ("unfavorable", "decrease") else amount
    return amount


class Page(unittest.TestCase):
    def setUp(self):
        self.page = load_page()
        self.answers = {item["id"]: item for item in self.page["answers"]["items"]}

    def fold_tables(self, card: str) -> list:
        return [part["table"] for part in parts_of(self.answers[card]["detail"]["parts"]) if "table" in part]

    def bars(self, card: str) -> dict:
        return next(part["bars"] for part in self.answers[card]["detail"]["parts"] if "bars" in part)

    def test_the_answers_are_income_cash_margin_with_their_rows(self):
        self.assertEqual(self.page["page_version"], "company-page-0.4")
        self.assertNotIn("changes", self.page)
        self.assertEqual([item["id"] for item in self.page["answers"]["items"]], ["income", "cash", "margin"])
        for card, rows in ANSWER_ROWS.items():
            table = self.answers[card]["table"]
            self.assertEqual(table["columns"], ["2026", "2025", "Change"], card)
            self.assertEqual([row["ids"] for row in table["rows"]], rows, card)
            self.assertEqual([row["label"] for row in table["rows"]], ["The third quarter", "The first nine months"])
            self.assertEqual(set(self.answers[card]), {"id", "title", "answer", "table", "lines", "more", "detail"})
            self.assertEqual(set(self.answers[card]["detail"]), {"title", "teaser", "parts"})

    def test_each_answer_row_holds_one_period_kind_and_its_change_is_that_period(self):
        for card, item in self.answers.items():
            kinds = []
            for row in item["table"]["rows"]:
                now, before, change = (RECORDS[rid] for rid in row["ids"])
                self.assertEqual({now["period"]["kind"], before["period"]["kind"], change["period"]["kind"]},
                                 {now["period"]["kind"]}, card)
                self.assertEqual(change["period"]["label"], now["period"]["label"], card)
                kinds.append(now["period"]["kind"])
            self.assertEqual(kinds, ["quarter", "nine_months"], card)

    def test_every_change_cell_is_now_less_before(self):
        tables = [item["table"] for item in self.answers.values()]
        tables += [table for card in self.answers for table in self.fold_tables(card)]
        checked = 0
        for table in tables:
            if len(table["columns"]) < 3 or not table["columns"][2].startswith("Change"):
                continue
            for row in table["rows"]:
                now, before, change = row["ids"][:3]
                if now is None and before is None:
                    self.assertEqual(row.get("role"), "group", row["label"])
                    continue
                levels = Decimal(str(RECORDS[now]["value"])), Decimal(str(RECORDS[before]["value"]))
                if change is None:
                    self.assertEqual(levels, (0, 0), row["label"])
                    continue
                self.assertEqual(Decimal(str(RECORDS[change]["value"])), levels[0] - levels[1], row["label"])
                checked += 1
        self.assertGreater(checked, 30)

    def test_every_effect_is_the_change_or_its_opposite(self):
        bridges = self.fold_tables("income")[:2]
        self.assertEqual([table["columns"][2:] for table in bridges],
                         [["Change in the line", "Effect on operating income"]] * 2)
        for table in bridges:
            for row in table["rows"]:
                change, effect = row["ids"][2:]
                if row["label"].startswith(("Refining margin", "Adjusted refining operating income",
                                            "Refining operating income")):
                    self.assertEqual(effect, change, row["label"])
                elif change is None:
                    self.assertIsNone(effect, row["label"])
                else:
                    self.assertEqual(Decimal(str(RECORDS[effect]["value"])), -Decimal(str(RECORDS[change]["value"])),
                                     row["label"])

    def test_no_tile_repeats_an_answer_row(self):
        self.assertEqual([tile["id"] for tile in self.page["tiles"]], TILES)

        def key(rid):
            record = RECORDS[rid]
            return Decimal(str(record["value"])), record["unit"], record["basis"], record["period"]["label"]
        rows = {(key(row["ids"][0]), key(row["ids"][1])) for item in self.answers.values()
                for row in item["table"]["rows"]}
        for tile in self.page["tiles"]:
            if tile.get("compare"):
                self.assertNotIn((key(tile["value"]), key(tile["compare"])), rows, tile["id"])

    def test_the_bars_add_up_to_their_totals(self):
        panels = [*self.bars("cash")["panels"], *self.bars("margin")["panels"]]
        self.assertEqual(len(panels), 3)
        for panel in panels:
            rows = panel["rows"]
            self.assertEqual([row["role"] for row in rows].count("total"), 1, panel["title"])
            self.assertEqual(rows[-1]["role"], "total", panel["title"])
            parts = sum(signed_millions(row["record"], row["role"]) for row in rows[:-1])
            self.assertEqual(parts, signed_millions(rows[-1]["record"], "total"), panel["title"])

    def test_the_2025_net_income_is_the_statement_record(self):
        boxes = next(part["boxes"] for part in self.answers["cash"]["detail"]["parts"] if "boxes" in part)
        company = boxes[0]
        table = next(part["table"] for part in company["parts"] if "table" in part)
        self.assertEqual(table["rows"][0]["ids"], ["q3-mda-ocf-net-income-9m-2026", "q3-cf-net-income-9m-2025"])
        self.assertEqual([rid for rid, record in RECORDS.items()
                          if record["metric"] == "Operating cash flow explanation: net income"],
                         ["q3-mda-ocf-net-income-9m-2026"])
        quotes = [rid for part in company["parts"] for rid in part.get("passages", []) if "kind" not in part]
        self.assertEqual(quotes, ["q3-p-operating-cash-flow-2026", "q3-p-operating-cash-flow-2025"])

    def test_the_noncash_groupings_agree_after_rounding_for_2025_only(self):
        def rounded(rid):
            return (Decimal(str(RECORDS[rid]["value"])) / 1000).quantize(Decimal("0.1"), rounding=ROUND_HALF_EVEN)
        company = {year: Decimal(str(RECORDS[f"q3-mda-ocf-noncash-9m-{year}"]["value"])) for year in ("2025", "2026")}
        self.assertEqual(rounded("c-bridge-c-noncash-9m-2025"), company["2025"])
        self.assertNotEqual(rounded("c-bridge-c-noncash-9m-2026"), company["2026"])

    def test_the_nine_month_remainder_lies_within_rounding_and_the_quarter_does_not(self):
        ranges = {}
        for panel, period in zip(self.bars("margin")["panels"], ("q3", "9m")):
            drivers = [row["record"] for row in panel["rows"] if row["role"] == "driver"]
            half = sum(Decimal("50") if RECORDS[rid]["unit"] == "USD billions" else Decimal("0.5") for rid in drivers)
            remainder = Decimal(str(RECORDS[f"c-margin-drivers-unexplained-{period}-2026"]["value"]))
            ranges[period] = (remainder - half, remainder + half)
        self.assertTrue(ranges["9m"][0] <= 0 <= ranges["9m"][1], ranges["9m"])
        self.assertLess(ranges["q3"][1], 0, ranges["q3"])

    def test_the_answers_name_no_reference_and_the_pointer_names_none(self):
        items = self.page["answers"]["items"]
        self.assertEqual(sorted(rid for rid in named(items) if RECORDS[rid].get("reference") is True), [])
        pointer = self.page["answers"]["pointer"]
        self.assertEqual(named(pointer), set())
        self.assertEqual((pointer["id"], pointer["caption"]), ("market", REFERENCE_CAPTION))

    def test_go_is_questions_on_exactly_the_two_open_lines(self):
        going = [block for block in blocks_of(self.page["answers"]) if "go" in block]
        self.assertEqual([block["go"] for block in going], ["questions", "questions"])
        margin = self.answers["margin"]
        self.assertIs(going[0], margin["lines"][1])
        self.assertIs(going[1], next(part["open"] for part in margin["detail"]["parts"] if "open" in part))

    def test_the_working_capital_change_reads_as_a_lower_contribution_to_cash(self):
        rows = {row["record"]: row["label"] for row in self.bars("cash")["panels"][0]["rows"]}
        self.assertEqual(rows["c-bridge-c-change-working-capital-9m-2026"], WORKING_CAPITAL_BAR)
        self.assertIn("a lower contribution of the change in working capital to cash",
                      self.answers["cash"]["lines"][0]["text"])
        self.assertNotIn("Working capital, lower", json.dumps(self.page))


if __name__ == "__main__":
    unittest.main()
