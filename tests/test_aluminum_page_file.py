"""The aluminium page file: words and record ids only, no figure retyped."""

import json
import re
import unittest
from pathlib import Path

from second_order.company_core import FORMS, YEAR

ROOT = Path(__file__).resolve().parents[1] / "research" / "aluminum"
PLACEHOLDER = re.compile(r"\{(\w+)\}")
ORDINAL = re.compile(r"^[123] · (Mined|Refined|Smelted)$")
WHEN = re.compile(
    r"^(?:\d{1,2} [A-Z][a-z]{2} \d{4}"
    r"|[A-Z][a-z]{2} \d{4}"
    r"|[A-Z][a-z]{2} to [A-Z][a-z]{2} \d{4}"
    r"|FY \d{4}"
    r"|10-K for \d{4})$"
)
TAGS = {"POWER", "METAL PRICE", "TARIFF", "OUTCOME"}
DETAIL_IDS = ["bauxite", "alumina", "aluminum", "electricity", "stages", "scrap"]
FORBIDDEN = ("because", "caused", "led to", "resulted", "better", "worse", "than")
# A figure spelt out is still a figure: page words carry none of these words.
NUMBER_WORDS = re.compile(
    r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
    r"|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion"
    r"|half|double|triple|twice|quarter|third)\b",
    re.IGNORECASE,
)
# The only phrases allowed to hold a number word, each because it counts the page's own parts or is a fixed rule, never
# a record's figure (matched case-insensitively and removed before the scan):
NUMBER_PHRASES = (
    "three stages",  # the drawing's three stages, the figure's structure (header lead; the scrap detail's kicker)
    "three kinds of place",  # spec 4.2's lead: the drawing's three vessels
    "the last one",  # a pronoun: the last stage
    "not zero",  # USGS's "W" rule (spec 4.4): a withheld figure is not zero; it states no figure
    "one company's",  # Alcoa's or Century's figures as one company's (spec 4.4: "one company is not the world")
    "three plant lines",  # spec 4.4's caveat, pinned above: it counts the table's lines, not their figures
    "one documented case",  # spec 4.1 and 4.2: the page's one case
    "two us smelters",  # spec 4.2's case pin: the case's two columns
    "two ways of buying power",  # the case title: the same two columns
    "stated three ways",  # spec 4.5: Century's three statements, shown verbatim side by side
)


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def strings(node, skip=()):
    """Every string in the tree, except under a key in `skip`."""
    if isinstance(node, str):
        yield node
    elif isinstance(node, list):
        for item in node:
            yield from strings(item, skip)
    elif isinstance(node, dict):
        for key, value in node.items():
            if key not in skip:
                yield from strings(value, skip)


def without_figures(text):
    return YEAR.sub("", FORMS.sub("", text))


def demand_passages(page):
    """Every record id behind a sentence of the demand block: backs and step passages."""
    d = page["demand"]
    found = list(d["lead"]["backs"])
    for step in d["lead"]["steps"]:
        found += step["passages"]
    for plate in d["plates"]:
        found += plate["backs"]
    return list(dict.fromkeys(found))


def all_substitutes(page):
    d = page["demand"]
    found = list(d["lead"]["substitutes"])
    for plate in d["plates"]:
        found += plate["substitutes"]
    return found


def demand_ids(page):
    """Every record id the demand block names."""
    d = page["demand"]
    found = [d["lead"]["share"], d["other"]["share"]] + [p["share"] for p in d["plates"]]
    found += demand_passages(page) + all_substitutes(page) + list(d["labels"]) + list(d["notes"])
    return found


class AluminumPageFile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = load("page.json")
        cls.facts = {fact["id"]: fact for fact in load("facts.json")["facts"]}
        cls.ids = set(cls.facts)

    def named_records(self):
        """Every record id the page names, wherever it stands."""
        page = self.page
        found = list(page["figure"]["parts"].values())
        for detail in page["details"]:
            for row in detail["rows"]:
                found += row["records"].values()
        for row in page["case"]["rows"]:
            found += row["records"]
        for step in page["case"]["timeline"]:
            found += step["records"]
        found += page["case"]["causes"]
        for key in ("outlook", "checks", "open"):
            found += page["case"]["folds"][key]
        uses = page["uses"]
        found += uses["records"] + uses["substitution"] + list(uses["sum"]["records"].values())
        for item in page["lower"]:
            found += item["records"]
        found += demand_ids(page)
        return found

    def test_every_named_record_exists(self):
        found = self.named_records()
        self.assertGreater(len(found), 100)
        self.assertEqual([i for i in found if i not in self.ids], [])

    def test_the_page_shape(self):
        page = self.page
        self.assertEqual(page["page_version"], "aluminum-page-2")
        self.assertEqual([d["id"] for d in page["details"]], DETAIL_IDS)
        self.assertEqual(set(page["figure"]["parts"]), {"bauxite", "alumina", "aluminum"})
        self.assertEqual(
            [s["step"] for s in page["figure"]["stages"]],
            ["1 · Mined", "2 · Refined", "3 · Smelted"],
        )
        self.assertEqual(
            [i["title"] for i in page["lower"]],
            ["Companies by stage", "What users' filings say", "Method, kinds and sources"],
        )
        self.assertEqual(page["lower"][2]["teaser"], "every source with its terms")
        for detail in page["details"]:
            self.assertTrue(detail["rows"], detail["id"])
            self.assertTrue(detail["caveats"], detail["id"])

    def test_each_detail_carries_the_caveats_the_spec_names(self):
        required = {
            "bauxite": ["excludes us production", "withheld is not zero", "not output"],
            "alumina": ["approximate range across relevant facilities", "no year", "not the world"],
            "aluminum": ["not a utilisation rate", "no idle capacity is computed",
                         "never divided by us consumption"],
            "electricity": ["one company's figures", "never multiplied into a cost per tonne",
                            "printed total does not match", "three plant lines", "unexplained"],
            "stages": ["rule of thumb, not a measurement", "no source explains the gap"],
            "scrap": ["not a recycling rate", "not a share of consumption", "united states only"],
        }
        for detail in self.page["details"]:
            text = " ".join(detail["caveats"]).lower()
            for words in required[detail["id"]]:
                self.assertIn(words, text, detail["id"])

    def test_each_figure_template_and_its_records_match(self):
        def check(row, where):
            figure, records = row["figure"], row["records"]
            if figure is None:
                self.assertTrue(records, where)  # a statement-only row names a record
                return
            self.assertEqual(set(PLACEHOLDER.findall(figure)), set(records), where)
            self.assertFalse(re.search(r"\d", PLACEHOLDER.sub("", figure)), where)

        for detail in self.page["details"]:
            for number, row in enumerate(detail["rows"]):
                check(row, f"{detail['id']} row {number}")
        check(self.page["uses"]["sum"], "uses sum")

    def test_the_stages_detail_opens_with_the_rule_parts(self):
        first = self.page["details"][4]["rows"][0]
        self.assertEqual(first["figure"], "{a} : {b} : {c}")
        self.assertEqual(
            first["records"],
            {
                "a": "r.s0.stage-rule.bauxite",
                "b": "r.s0.stage-rule.alumina",
                "c": "r.s0.stage-rule.aluminum",
            },
        )
        self.assertEqual(self.page["figure"]["parts"]["bauxite"], "r.s0.stage-rule.bauxite")

    def test_the_stages_detail_quotes_the_rule_in_usgss_words(self):
        # Spec 4.4 and ruling R11: under the parts, the rule's own record shown as its quoted note, not a paraphrase.
        first, second = self.page["details"][4]["rows"][:2]
        self.assertTrue(first["text"])
        self.assertFalse(re.search(r"\d", first["text"]))
        self.assertEqual(second, {"figure": None, "records": {"a": "r.s0.stage-rule"}, "show": "quote"})

    def test_a_quote_row_has_one_record_and_no_figure_or_words(self):
        rows = [row for detail in self.page["details"] for row in detail["rows"]]
        quoted = [row for row in rows if "show" in row]
        self.assertTrue(quoted)
        for row in quoted:
            self.assertEqual(row["show"], "quote")
            self.assertIsNone(row["figure"])
            self.assertNotIn("text", row)
            self.assertEqual(len(row["records"]), 1)
        self.assertEqual({key for row in rows for key in row}, {"figure", "records", "text", "show"})

    def test_page_words_carry_no_figure(self):
        # Record ids and the date field are exempt; the stage ordinals are allowed. No digit, and no number word but in
        # one of NUMBER_PHRASES.
        bad = []
        for text in strings(self.page, skip=("when", "page_version")):
            if text in self.ids or ORDINAL.match(text):
                continue
            words = text.lower()
            for phrase in NUMBER_PHRASES:
                words = words.replace(phrase, " ")
            if re.search(r"\d", without_figures(text)) or NUMBER_WORDS.search(words):
                bad.append(text)
        self.assertEqual(bad, [])

    def test_every_allowed_number_phrase_is_used(self):
        # The allow-list stays as short as the page needs: a phrase no page word holds any more is removed.
        words = " ".join(strings(self.page, skip=("when", "page_version"))).lower()
        self.assertEqual([phrase for phrase in NUMBER_PHRASES if phrase not in words], [])

    def test_the_malaysia_row_says_nothing_of_its_value(self):
        # The Malaysia row once told the reader its ratio stood above a hundred, which stayed on the page when the ratio
        # was withheld.
        row = next(row for row in self.page["details"][2]["rows"]
                   if row["records"] == {"a": "c.s0.output-to-capacity.malaysia"})
        self.assertEqual(row["text"], "Malaysia: the same ratio.")

    def test_the_first_view_holds_no_digit_but_the_stage_ordinals(self):
        figure, header = self.page["figure"], self.page["header"]
        words = list(strings(header))
        for key, value in figure.items():
            if key != "parts":
                words += [t for t in strings(value) if not ORDINAL.match(t)]
        self.assertEqual([t for t in words if re.search(r"\d", t)], [])
        self.assertTrue(figure["rule_control"])

    def test_the_case_pin_is_short_and_the_case_title_names_the_two_ways_of_buying_power(self):
        # The owner's wording of 2026-11-23: the pin on the figure says only which case it opens; the case heading
        # explains why the two plants stand together.
        self.assertEqual(self.page["figure"]["case_pin"], "Century Aluminum case")
        self.assertEqual(self.page["case"]["title"], "Century Aluminum: two US smelters, two ways of buying power")

    def test_gramercy_keeps_its_annual_capacity_apart_from_its_activity_in_2025(self):
        # The figure is a capacity, never an output: the row names it as the refinery's annual refining capacity, and
        # says in a sentence of its own that the plant produced alumina in 2025, with no output figure.
        row = next(r for d in self.page["details"] for r in d["rows"]
                   if r["records"] == {"a": "r.mcs-bx.us.gramercy-capacity"})
        self.assertEqual(row["figure"], "{a} Mt/yr")
        first, *rest = [s.strip() for s in row["text"].split(".") if s.strip()]
        self.assertIn("annual refining capacity", first)
        self.assertNotIn("2025", first)
        self.assertTrue(any("produced alumina in 2025" in s for s in rest), row["text"])
        self.assertIn("no output figure", row["text"])

    def test_the_caption_calls_the_proportion_a_rule_of_thumb(self):
        caption = self.page["figure"]["caption"]
        self.assertIn("rule of thumb", caption)
        self.assertIn("USGS", caption)
        self.assertFalse(re.search(r"\d", caption))
        self.assertEqual(
            caption,
            "The fills stand in the proportion of a rule of thumb that USGS prints for the chain "
            "from ore to metal. It is a rule of thumb, not a measurement of any plant or year, "
            "and nothing else in the drawing is to scale. Arrows show material moving on, not "
            "trade between countries.",
        )
        self.assertEqual(
            self.page["figure"]["rule_control"], "The rule, its numbers and its source ›"
        )

    def test_the_uses_are_the_seven_records_in_order_with_no_stated_basis(self):
        uses = self.page["uses"]
        self.assertEqual(
            uses["records"],
            [
                "r.mcs-al.us.end-use." + name
                for name in (
                    "transportation", "packaging", "building", "electrical",
                    "consumer-durables", "machinery", "other",
                )
            ],
        )
        self.assertEqual(uses["basis_note"], "Basis not stated in the source")
        self.assertEqual(len(uses["substitution"]), 2)
        self.assertFalse(re.search(r"\d", without_figures(uses["after"])))

    def test_each_use_has_a_short_name_and_one_figure_template(self):
        uses = self.page["uses"]
        self.assertEqual(
            uses["names"],
            ["Transportation", "Packaging", "Building", "Electrical", "Consumer durables",
             "Machinery", "Other"],
        )
        self.assertEqual(len(uses["names"]), len(uses["records"]))
        for name in uses["names"]:
            self.assertFalse(re.search(r"\d", name), name)
        self.assertEqual(uses["figure"], "{a}%")
        self.assertEqual(PLACEHOLDER.findall(uses["figure"]), ["a"])

    def test_the_demand_block_has_exactly_the_contract_keys(self):
        d = self.page["demand"]
        self.assertEqual(
            list(d),
            ["kicker", "title", "intro", "single_year", "legend", "illustration", "row_named", "tile", "sources",
             "lead", "others_heading", "others_order", "plates", "other", "closed", "closed_none", "labels", "notes",
             "opened", "substitutes_after", "no_substitute", "unchecked_step", "unchecked_plate",
             "not_shown_title", "not_shown_teaser", "not_shown", "caption"],
        )
        self.assertEqual(list(d["tile"]), ["head", "line", "labels", "out_of", "kind"])
        self.assertEqual(d["tile"]["labels"], ["Year", "Out of", "Source", "Kind"])
        self.assertEqual(
            list(d["lead"]),
            ["use", "share", "stamp", "heading", "drawing", "sentence", "backs", "after", "steps", "key",
             "substitutes", "closed"],
        )
        self.assertEqual(list(d["other"]), ["use", "share", "stamp", "drawing", "sentence", "tag", "closed"])
        self.assertEqual(
            list(d["opened"]), ["steps", "steps_intro", "marks", "key", "share", "substitutes", "reason"]
        )
        for plate in d["plates"]:
            self.assertEqual(
                list(plate), ["use", "share", "drawing", "sentence", "backs", "after", "substitutes"]
            )
        self.assertEqual(self.page["uses"]["title"], "Uses and substitution")

    def test_the_plates_are_the_uses_in_usgs_order(self):
        d = self.page["demand"]
        shares = [d["lead"]["share"]] + [p["share"] for p in d["plates"]] + [d["other"]["share"]]
        self.assertEqual(shares, self.page["uses"]["records"])
        names = [d["lead"]["use"]] + [p["use"] for p in d["plates"]] + [d["other"]["use"]]
        self.assertEqual(names, self.page["uses"]["names"])

    def test_every_passage_is_a_quoted_page_record(self):
        passages = demand_passages(self.page)
        self.assertEqual(len(passages), 11)
        for rid in passages:
            self.assertIn("quote", self.facts[rid]["locator"], rid)
            self.assertIn("page", self.facts[rid]["locator"], rid)

    def test_substitutes_are_usgs_substitute_sentences(self):
        subs = all_substitutes(self.page)
        self.assertGreater(len(subs), 5)
        for rid in subs:
            self.assertRegex(rid, r"^r\.mcs-al\.substitute\.|^r\.mcs-cu\.aluminum-for-copper$")

    def test_the_lead_steps_and_key(self):
        lead = self.page["demand"]["lead"]
        self.assertEqual(
            [s["label"] for s in lead["steps"]],
            ["It is light", "Less mass, less fuel", "Where it goes in a vehicle"],
        )
        self.assertEqual([len(s["passages"]) for s in lead["steps"]], [2, 1, 3])
        self.assertEqual([k["mark"] for k in lead["key"]], ["ruled", "ruled", "ink"])
        self.assertIn("Not marked as aluminium", lead["key"][2]["line"])
        self.assertEqual(
            lead["substitutes"],
            ["r.mcs-al.substitute.ground-transportation", "r.mcs-al.substitute.aircraft"],
        )

    def test_the_drawings_and_source_names_are_known(self):
        d = self.page["demand"]
        drawings = {"al-transport", "al-can", "al-building", "al-power-line", "al-durables", "al-machinery", "crate"}
        used = [d["lead"]["drawing"]] + [p["drawing"] for p in d["plates"]] + [d["other"]["drawing"]]
        self.assertEqual(used, ["al-transport", "al-can", "al-building", "al-power-line", "al-durables",
                                "al-machinery", "crate"])
        self.assertLessEqual(set(used), drawings)
        self.assertEqual(
            d["sources"],
            {
                "usgs-mcs2026-aluminum": "USGS, aluminum chapter",
                "usgs-mcs2026-copper": "USGS, copper chapter",
                "jrc-2024": "JRC",
                "doe-bandwidth-2017": "DOE",
                "aa-10k-2025": "Alcoa, 10-K for 2025",
                "cck-10k-2025": "Crown, 10-K for 2025",
            },
        )
        for rid in demand_passages(self.page) + all_substitutes(self.page):
            self.assertIn(self.facts[rid]["source"], d["sources"], rid)

    def test_machinery_names_no_substitute_and_other_gives_no_reason(self):
        d = self.page["demand"]
        self.assertEqual(d["plates"][-1]["use"], "Machinery")
        self.assertEqual(d["plates"][-1]["substitutes"], [])
        self.assertNotIn("backs", d["other"])
        self.assertEqual(d["other"]["tag"], "Reason not stated by the source")
        self.assertEqual([p["use"] for p in d["plates"]],
                         ["Packaging", "Building", "Electrical", "Consumer durables", "Machinery"])
        self.assertEqual([p["after"] is None for p in d["plates"]], [True, False, True, False, True])

    def test_labels_and_notes_name_only_known_passages(self):
        d = self.page["demand"]
        self.assertEqual(set(d["labels"]), {"r.aa.characteristics", "r.cck.cans-recyclable"})
        self.assertEqual(
            set(d["notes"]),
            {"r.aa.characteristics", "r.cck.cans-recyclable", "r.doe.use.transport-fuel-economy"},
        )
        self.assertLessEqual(set(d["labels"]) | set(d["notes"]), set(demand_passages(self.page)))

    def test_the_uses_sum_is_a_figure_row_from_a_record(self):
        self.assertEqual(
            self.page["uses"]["sum"],
            {
                "figure": "They add to {a}.",
                "records": {"a": "c.mcs-al.us.end-use-sum"},
            },
        )

    def test_timeline_tags_are_known_and_the_third_cause_carries_two(self):
        timeline = self.page["case"]["timeline"]
        self.assertTrue(timeline)
        for step in timeline:
            self.assertTrue(step["tags"], step["when"])
            self.assertLessEqual(set(step["tags"]), TAGS)
            self.assertTrue(step["records"], step["when"])
        both = [s for s in timeline if "r.cenx.hawesville.cause-energy-lme-2024" in s["records"]]
        self.assertEqual(len(both), 1)
        self.assertEqual(both[0]["tags"], ["POWER", "METAL PRICE"])
        self.assertEqual(
            self.page["case"]["causes"],
            [
                "r.cenx.hawesville.ukraine-framing-2022",
                "r.cenx.hawesville.weather-framing-2024",
                "r.cenx.hawesville.cause-energy-lme-2024",
            ],
        )

    def test_the_case_has_five_folds_each_with_a_title_and_a_teaser(self):
        # Spec 4.5: Timeline; the cause, stated three ways; outlook; checks; what stays open.
        case = self.page["case"]
        self.assertEqual(case["timeline_title"], "Timeline")
        self.assertEqual(
            case["causes_title"], "The cause of the 2022 curtailment, stated three ways"
        )
        folds = [
            (case["timeline_title"], case["timeline_teaser"]),
            (case["causes_title"], case["causes_teaser"]),
        ]
        words = case["fold_words"]
        folds += [(words[key]["title"], words[key]["teaser"]) for key in case["folds"]]
        self.assertEqual(len(folds), 5)
        for title, teaser in folds:
            self.assertTrue(title and teaser, title)
        self.assertFalse(re.search(r"\d", case["causes_teaser"]))

    def test_a_timeline_date_matches_one_of_the_date_forms(self):
        for step in self.page["case"]["timeline"]:
            self.assertRegex(step["when"], WHEN)

    def test_the_case_rows_each_name_a_record_and_two_cells(self):
        case = self.page["case"]
        self.assertEqual(len(case["columns"]), 2)
        self.assertEqual(len(case["rows"]), 4)
        for row in case["rows"]:
            self.assertEqual(len(row["cells"]), 2)
            self.assertTrue(row["records"])

    def test_the_case_words_name_no_cause_and_compare_no_plant(self):
        case = self.page["case"]
        words = [case["kicker"], case["title"], case["closing"], *case["columns"]]
        for row in case["rows"]:
            words += [row["label"], *row["cells"]]
        words += list(strings(case["fold_words"]))
        keys = ("causes_title", "causes_lead", "causes_teaser", "timeline_title", "timeline_teaser")
        for key in keys:
            words.append(case[key])
        text = " ".join(words).lower()
        for phrase in FORBIDDEN:
            self.assertIsNone(re.search(rf"\b{phrase}\b", text), phrase)


if __name__ == "__main__":
    unittest.main()
