"""The aluminium research package's checker (research/aluminum/tools/check_facts.py): the package passes it; the three
parts of USGS's 4 : 2 : 1 rule stand as records and each number is in the note it is read from; a source reused from
the copper thesis matches that thesis's own entry; and the package's review field is empty (null) while the owner has
not reviewed it.

The retained documents live under data/, which Git ignores; without them the checker ends INCOMPLETE (exit 2). No test
writes to the committed research folder or to data/: a fragment is written to a temporary folder, and records copied
from the package are changed only in that copy.
"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "research" / "aluminum" / "tools" / "check_facts.py"
FACTS = ROOT / "research" / "aluminum" / "facts.json"
SOURCES = ROOT / "research" / "aluminum" / "sources.json"
PARTS = ("bauxite", "alumina", "aluminum")


def load(path: Path) -> dict:
    return json.loads(path.read_bytes().decode("utf-8"))


def record(record_id: str) -> dict:
    return next(r for r in load(FACTS)["facts"] if r["id"] == record_id)


def all_retained_present() -> bool:
    """True when every retained path (and every cover's) named in sources.json exists under the repository root."""
    for source in load(SOURCES)["sources"]:
        paths = [source["retained"]] + ([source["cover"]["retained"]] if source.get("cover") else [])
        if not all((ROOT / p).exists() for p in paths):
            return False
    return True


def run_checker(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(CHECKER), *arguments], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


SKIPPED = re.compile(r"\b(?:10-K|10-Q|8-K)\b|\b\d{4}-\d{2}-\d{2}\b")  # form names and dates are not figures
NUMBER = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)*(?!\w)")  # a figure standing on its own in text


def numbers(text) -> set[Decimal]:
    """The standalone figures of a text, as decimals ("1,310" is 1310; a section number such as 3.1.3.2 is not one)."""
    return {Decimal(token.replace(",", "")) for token in NUMBER.findall(SKIPPED.sub(" ", text or ""))
            if token.count(".") <= 1}


def matches(figure: Decimal, candidates: set[Decimal]) -> bool:
    """A candidate is the figure as printed, or rounds (half-even) to it at the places it shows ("83%" for 82.8)."""
    places = Decimal(1).scaleb(min(0, figure.as_tuple().exponent))
    return any(item == figure or item.quantize(places, ROUND_HALF_EVEN) == figure for item in candidates)


class AluminumChecker(unittest.TestCase):
    def write(self, folder: str, name: str, document: dict) -> str:
        path = Path(folder) / name
        path.write_text(json.dumps(document), encoding="utf-8")
        return str(path)

    def test_the_package_checker_passes(self):
        run = run_checker()
        self.assertEqual(run.returncode, 0 if all_retained_present() else 2, run.stdout + run.stderr)

    def test_the_demand_passages_are_quoted_records(self):
        passages = {  # spec 6.7: id -> (source, page, quote)
            "r.mcs-al.substitute.aircraft": ("usgs-mcs2026-aluminum", 2,
                "Composites can substitute for aluminum in aircraft fuselages and wings."),
            "r.mcs-al.substitute.packaging": ("usgs-mcs2026-aluminum", 2,
                "Glass, paper, plastics, and steel can substitute for aluminum in packaging."),
            "r.mcs-al.substitute.ground-transportation": ("usgs-mcs2026-aluminum", 2,
                "Composites, magnesium, steel, and titanium can substitute for aluminum in ground transportation uses."),
            "r.mcs-al.substitute.construction": ("usgs-mcs2026-aluminum", 2,
                "Composites, steel, vinyl, and wood can substitute for aluminum in construction."),
            "r.jrc.property.light": ("jrc-2024", 13,
                "The characteristics of aluminium are that it is light (1/3 the density of steel)"),
            "r.jrc.property.corrosion-recyclability": ("jrc-2024", 13,
                "excellent corrosion resistance, high recyclability"),
            "r.jrc.uses.mechanical-properties": ("jrc-2024", 13,
                "Due to its excellent mechanical properties it has found its way into many areas such as machinery, transportation, containers & packaging, building & construction, consumer durables and electrical."),
            "r.doe.use.transport-fuel-economy": ("doe-bandwidth-2017", 18,
                "Aluminum is used in transportation applications, where mass reductions can provide substantial energy savings through improved fuel economy."),
            "r.doe.use.automotive-parts": ("doe-bandwidth-2017", 18,
                "1) Automotive lightweighting (e.g., vehicle chassis, body, doors)"),
            "r.doe.use.aerospace-parts": ("doe-bandwidth-2017", 18,
                "4) Aerospace (e.g., aircraft fairings, fuselages, floor panels)"),
            "r.aa.characteristics": ("aa-10k-2025", 15,
                "Where aluminum products compete with other materials, the characteristics of aluminum are also a significant factor, particularly its light weight, strength, and recyclability."),
            "r.cck.cans-recyclable": ("cck-10k-2025", 4,
                "Both aluminum and steel cans are infinitely recyclable."),
        }
        for record_id, (source, page, quote) in passages.items():
            fact = record(record_id)
            self.assertEqual((fact["kind"], fact["quantity"], fact["stage"]), ("reported", "text", "use"), record_id)
            self.assertEqual((fact["source"], fact["locator"]), (source, {"page": page, "quote": quote}), record_id)
            self.assertIsNone(fact["number"], record_id)
            self.assertIsNone(fact["value"], record_id)

    def test_the_rule_parts_stand_four_two_one(self):
        numbers = [record(f"r.s0.stage-rule.{p}")["number"] for p in PARTS]
        self.assertEqual(numbers, ["4", "2", "1"])

    def test_a_rule_part_not_in_its_note_is_refused(self):
        doc = load(FACTS)
        part = next(r for r in doc["facts"] if r["id"] == "r.s0.stage-rule.bauxite")
        part["number"] = "5"
        with tempfile.TemporaryDirectory() as folder:
            run = run_checker(self.write(folder, "facts.json", doc))
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("r.s0.stage-rule.bauxite", run.stdout)

    def test_a_reused_source_must_match_its_thesis_entry(self):
        doc = load(SOURCES)
        csv = next(s for s in doc["sources"] if s["id"] == "usgs-csv-2026")
        csv["sha256"] = csv["sha256"][:-1] + ("0" if csv["sha256"][-1] != "0" else "1")
        with tempfile.TemporaryDirectory() as folder:
            run = run_checker(str(FACTS), self.write(folder, "sources.json", doc))
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("usgs-csv-2026", run.stdout)
        self.assertIn("copper", run.stdout)

    def test_a_reused_source_is_not_acquired_again(self):
        doc = load(SOURCES)
        next(s for s in doc["sources"] if s["id"] == "usgs-mcs2026-copper")["attempt"] = 1
        with tempfile.TemporaryDirectory() as folder:
            run = run_checker(str(FACTS), self.write(folder, "sources.json", doc))
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("attempt", run.stdout)

    def test_a_review_is_refused_in_this_package_version(self):
        doc = load(FACTS)
        doc["review"] = {"by": "owner"}
        with tempfile.TemporaryDirectory() as folder:
            run = run_checker(self.write(folder, "facts.json", doc))
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("review", run.stdout)

    def test_a_missing_review_field_is_refused(self):
        doc = load(FACTS)
        del doc["review"]
        with tempfile.TemporaryDirectory() as folder:
            run = run_checker(self.write(folder, "facts.json", doc))
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)

    def test_no_record_id_carries_its_own_figure(self):
        # An id is sent even when its record is withheld, so it names no figure of its own: neither its number nor a
        # digit-bearing value stands in the id as a whole token (the id split on "." and "-"), bare or with a unit
        # suffix such as "pct".
        def tokens(text: str) -> list[str]:
            return re.split(r"[.-]", text)

        def carries(record_id: str, figure: str) -> bool:
            ids, parts = tokens(record_id), tokens(figure)
            last = re.compile(re.escape(parts[-1]) + r"[a-z]*")
            return any(ids[at:at + len(parts) - 1] == parts[:-1] and last.fullmatch(ids[at + len(parts) - 1])
                       for at in range(len(ids) - len(parts) + 1))

        carrying = [(item["id"], figure) for item in load(FACTS)["facts"]
                    for figure in (item.get("number"), item.get("value"))
                    if isinstance(figure, str) and re.search(r"\d", figure) and carries(item["id"], figure)]
        self.assertEqual(carrying, [])

    def test_a_derived_statement_declares_every_record_whose_figure_it_restates(self):
        # A calculation or a reading is shown while the records it declares (formula inputs, based_on) verify. A figure
        # in its words (statement, definition, mechanism) that is another record's number or printed value, as printed
        # or rounded, must come from a record it declares: that record itself, or a declared record carrying the figure
        # in its own number, value, formula, statement or quote. Its own figure (number, value, a formula constant)
        # needs nothing.
        facts = {item["id"]: item for item in load(FACTS)["facts"]}

        def figures(item: dict) -> set[Decimal]:
            return numbers(item.get("number")) | numbers(item.get("value"))

        def own(item: dict) -> set[Decimal]:
            return figures(item) | numbers((item.get("formula") or {}).get("expression"))

        def carried(item: dict) -> set[Decimal]:
            locator = item.get("locator") or {}
            return own(item) | numbers(item["statement"]) | numbers(locator.get("quote")) | numbers(locator.get("note"))

        undeclared = []
        for rid, item in facts.items():
            declared = set((item.get("formula") or {}).get("inputs", {}).values()) | set(item.get("based_on", []))
            mechanism = item.get("mechanism") or {}
            words = [item["statement"], item["definition"], mechanism.get("if"), mechanism.get("then"),
                     *mechanism.get("conditions", [])]
            for figure in sorted(set().union(*map(numbers, words)) - own(item)) if declared else []:
                others = {other for other, held in facts.items() if other != rid and matches(figure, figures(held))}
                if others and not others & declared and \
                        not any(matches(figure, carried(facts[used])) for used in declared):
                    undeclared.append((rid, str(figure), sorted(others)))
        self.assertEqual(undeclared, [])

    def test_the_2024_four_column_check_reads_the_printed_total(self):
        # Its statement restates Century's printed total, so it names that record in based_on and is withheld with it.
        self.assertEqual(record("c.check.cenx-2024-sensitivity-four-sum")["based_on"],
                         ["r.cenx.all.power-sensitivity-1usd-total"])

    def test_a_based_on_naming_no_record_is_refused(self):  # on any record, a calculation's included
        doc = load(FACTS)
        next(r for r in doc["facts"] if r["id"] == "c.s0.share.bauxite.guinea")["based_on"] = ["r.no.such-record"]
        with tempfile.TemporaryDirectory() as folder:
            run = run_checker(self.write(folder, "facts.json", doc))
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("r.no.such-record", run.stdout)


if __name__ == "__main__":
    unittest.main()
