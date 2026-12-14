"""Check every record in research/valero/facts.json. Reads local files only; changes nothing.

FCX's checker (research/fcx/tools/check_facts.py), copied and extended for a refiner, so the FCX package stays
unchanged until the owner decides on shared company tooling (decision D6). The same rules, plus four:

Published figures:
- the retained file matches its SHA-256 in sources.json (and so does each 8-K cover retained beside an exhibit);
- the quote occurs on the stated page of that file (page texts from source_text.py);
- the printed figure occurs in the quote and reads as the stated value.

Computed figures:
- the formula, evaluated on its inputs, gives the stated value at the stated rounding;
- inputs share one basis, one period and one unit, unless the record names the mix and why;
- new: a formula may name ``days`` without listing it as an input. Days are then the record's own period, end - start
  + 1 inclusive, never typed. Per-barrel figures from a dollar amount use
  ``1000 * margin / (throughput * days)`` with the margin in USD millions and throughput in thousand barrels per day;
- new: no formula takes a company market reference (``"reference": true``) together with a company result. A reference
  is the company's published market indicator, not its margin and not this project's crack;
- new: no record names the fuels page's crack (``fuels-crack``, ``fuels_crack``) or the fuels snapshot.

Classification (new, 2026-11-17): a record carries ``"non_gaap": true`` if and only if its metric names a measure the
company defines as non-GAAP (``NON_GAAP_MEASURES``), or states one per unit, as a change or as a ratio, or rebuilds or
differences one. The GAAP lines and adjustment amounts of a reconciliation, the company's quantified drivers of a
change, and per-unit amounts of a GAAP figure carry no flag: they name no listed measure, or match
``NOT_THE_MEASURE``.

Cross-checks: ``pairs`` of records from different reports must be equal in value and unit, and must agree on
``non_gaap`` and on ``reference``: a computed record that rebuilds a printed figure is classified as that figure is
(new, 2026-11-16; ``reference`` 2026-11-17). New: ``within_rounding`` items show that a published figure is consistent
with printed inputs given their rounding. The release states the per-barrel formula (the dollar amount divided by the
volume for the period, the volume being the daily volume times the days in the period: passages
r3-p-per-barrel-note and r3-p-per-barrel-note-volumes), but not the company's internal precision or rounding. On
throughput printed to whole thousand barrels per day, the formula can miss a printed per-barrel figure by a cent; an
exact pair would then fail although the figures may agree before rounding, and an exact computed record would hide the
gap. Both kinds are kept: the computed record shows the formula's own result, and the rounding check shows whether the
published figure lies within the range the printed inputs' rounding allows.

Names: no figure's name, unit, basis, location or period label carries a percentage.

Assumptions must say what they assume and which records use them. Ids are unique, and every id a document cites in
backticks exists. Passages are at most 40 words.

``--fragment PATH`` checks one extraction file (records and passages) on its own: the same rules, with ids it cites
from outside the fragment reported rather than failed.

When the retained files are absent (a checkout without data/), the source checks are reported as skipped, and the
rest still runs. Exit status 0 means no failure.

Run: python -I research/valero/tools/check_facts.py [--fragment PATH]
"""
import ast
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import source_text  # noqa: E402

FOLDER = Path(__file__).resolve().parents[1]
BASES = {"consolidated", "attributable_to_stockholders", "noncontrolling_interests", "company_definition",
         "market_reference"}
BASIS_PREFIXES = ("segment:", "region:", "refinery:", "joint_venture:")
PERIOD_KINDS = {"quarter", "nine_months", "year", "as_of", "outlook"}
KINDS = {"published", "computed", "assumption"}
DOCS = ["README.md", "business.md", "comparison.md", "mechanisms.md", "gaps.md", "sources.md", "extraction-notes.md",
        "data-table.md", "preliminary-check.md"]
CITED = re.compile(r"`((?:r3|q3|k25|nr|r25|c|a)-[a-z0-9-]+)`")
PERCENT = re.compile(r"\d\s*%")
FUELS = re.compile(r"fuels[-_]crack|fuels[-_]snapshot|content/fuels", re.I)
# The measures the company lists as non-GAAP: the releases' note (h), the 10-Q's note (d) and the 10-K's note (f), and
# their capital investments sections. A metric that names one, also per unit, as a change, as a ratio to one, or as a
# computed record that rebuilds or differences one, is non-GAAP. Matched case-insensitively anywhere in the metric.
NON_GAAP_MEASURES = {
    "Refining, Renewable Diesel and Ethanol margin": r"\b(refining|renewable diesel|ethanol)( segment)? margin\b",
    "adjusted operating income, total company and by segment":
        r"\badjusted (refining |ethanol )?operating (income|loss)\b|\b(refining|total company) adjusted operating "
        r"income\b",
    "adjusted Refining operating expenses (excluding D&A)":
        r"\badjusted (refining )?operating expenses\b|\brefining adjusted operating expenses\b",
    "adjusted net income and adjusted earnings per share":
        r"\badjusted net income\b|\badjusted earnings per common share\b",
    "adjusted net cash provided by operating activities, DGD's included": r"\badjusted net cash provided by\b",
    "capital investments attributable to Valero, its outlook and its split":
        r"\bcapital investments attributable to valero\b",
}
# Metrics that name such a measure without being it: a reconciliation's GAAP lines and adjustments ("... (refining
# margin reconciliation)"), the company's quantified drivers of a change ("Refining margin driver: ...", "... change
# against 2024: ..."), the excluded share of DGD's cash flow that belongs to the other joint venture member, and Bridge
# A's step back to GAAP operating income ("... less the items the adjusted measure leaves out").
NOT_THE_MEASURE = re.compile(r"reconciliation\)|\bdriver:|\b(change|increase) against 2024: |"
                             r"attributable to the other joint venture member|leaves out", re.I)


def non_gaap_by_rule(metric: str) -> bool:
    """Whether the package's rule classifies a metric as non-GAAP."""
    named = any(re.search(pattern, metric, re.I) for pattern in NON_GAAP_MEASURES.values())
    return named and not NOT_THE_MEASURE.search(metric)


def names(record: dict) -> dict:
    """What names a figure and is sent even when it is withheld."""
    named = {key: record[key] for key in ("metric", "unit", "basis", "location") if isinstance(record.get(key), str)}
    return {**named, "period label": str((record.get("period") or {}).get("label") or "")}


def number(display: str) -> float:
    if display in ("—", "-"):
        return 0.0
    negative = display.startswith("(") and display.endswith(")")
    return (-1 if negative else 1) * float(display.strip("()").replace(",", "").rstrip("%"))


def formula_names(formula: str) -> set:
    return {node.id for node in ast.walk(ast.parse(formula, mode="eval")) if isinstance(node, ast.Name)}


def evaluate(formula: str, values: dict) -> float:
    """Arithmetic only: + - * / and parentheses over named inputs and numbers."""
    tree = ast.parse(formula, mode="eval")

    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            left, right = walk(node.left), walk(node.right)
            return {ast.Add: left + right, ast.Sub: left - right, ast.Mult: left * right,
                    ast.Div: left / right if right else float("nan")}[type(node.op)]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -walk(node.operand)
        if isinstance(node, ast.Name):
            return values[node.id]
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        raise ValueError(f"not allowed in a formula: {ast.dump(node)}")

    return walk(tree)


def period_days(period: dict) -> int:
    return (date.fromisoformat(period["end"]) - date.fromisoformat(period["start"])).days + 1


def rounding_failure(item: dict, pool: dict):
    """A published figure is consistent with printed, rounded inputs.

    item: {"published": id, "formula": str, "inputs": {name: id}, "half_step": {name: number}}. Each input with a
    half step may lie anywhere within plus or minus that step of its printed value (a figure printed to whole thousand
    barrels per day lies within 0.5 of it). The formula is evaluated at every corner of those ranges; the published
    figure, read as the range its own rounding allows, must overlap the result. ``days`` comes from the published
    record's period. Returns a failure line, or None."""
    target = pool.get(item["published"])
    missing = [i for i in [item["published"], *item["inputs"].values()] if i not in pool]
    if missing:
        return f"within_rounding names unknown ids {missing}"
    base = {name: float(pool[i]["value"]) for name, i in item["inputs"].items()}
    if "days" in formula_names(item["formula"]):
        base["days"] = float(period_days(target["period"]))
    steps = item.get("half_step", {})
    corners = [dict(base)]
    for name, step in steps.items():
        corners = [{**c, name: c[name] + sign * step} for c in corners for sign in (-1, 1)]
    results = [evaluate(item["formula"], c) for c in corners]
    places = len(target["display"].strip("()").split(".")[1]) if "." in target["display"] else 0
    half = 0.5 * 10 ** -places
    value = float(target["value"])
    if max(results) < value - half or min(results) > value + half:
        return (f"within_rounding: {item['published']} = {value} lies outside {min(results):.4f}..{max(results):.4f} "
                f"from {item['formula']}")
    return None


def basis_ok(basis: str) -> bool:
    return basis in BASES or basis.startswith(BASIS_PREFIXES) or basis == "segment"


def sha_ok(path: Path, expected: str) -> bool:
    return hashlib.sha256(path.read_bytes()).hexdigest() == expected


def main(argv: list) -> int:
    fragment = Path(argv[argv.index("--fragment") + 1]) if "--fragment" in argv else None
    data = json.loads(((fragment or FOLDER / "facts.json")).read_bytes().decode("utf-8"))
    facts, passages = data.get("records", []), data.get("passages", [])
    sources = {s["id"]: s for s in json.loads((FOLDER / "sources.json").read_bytes().decode("utf-8"))["sources"]}
    failures, notes = [], []
    by_id = {}
    for record in facts:
        if record["id"] in by_id:
            failures.append(f"duplicate id {record['id']}")
        by_id[record["id"]] = record
    if fragment:
        whole = FOLDER / "facts.json"
        outside = json.loads(whole.read_bytes().decode("utf-8")) if whole.exists() else {}
        known_outside = {r["id"]: r for r in outside.get("records", [])}
    else:
        known_outside = {}

    texts, retained = {}, {}
    for sid, source in sources.items():
        path = source_text.SOURCES.get(sid)
        if path is None or not path.exists():
            retained[sid] = False
            notes.append(f"{sid}: retained file absent here; its quotes were not checked")
            continue
        if not sha_ok(path, source["sha256"]):
            failures.append(f"{sid}: SHA-256 differs from sources.json {source['sha256']}")
            retained[sid] = False
            continue
        cover = source.get("cover")
        if cover:
            cover_path = source_text.COVERS.get(sid)
            if cover_path is None or not cover_path.exists():
                notes.append(f"{sid}: the 8-K cover is absent here; the exhibit's designation was not checked")
            elif not sha_ok(cover_path, cover["sha256"]):
                failures.append(f"{sid}: the 8-K cover's SHA-256 differs from sources.json {cover['sha256']}")
        retained[sid] = True
        texts[sid] = source_text.pages(sid)

    counts = {"published": 0, "computed": 0, "assumption": 0, "quotes_checked": 0, "references": 0}
    for record in facts:
        rid, kind = record["id"], record.get("kind")
        if FUELS.search(json.dumps(record, ensure_ascii=False)):
            failures.append(f"{rid}: names the fuels page's crack or snapshot; this package never uses it")
        if kind not in KINDS:
            failures.append(f"{rid}: kind {kind!r}")
            continue
        counts[kind] += 1
        if kind != "assumption" and bool(record.get("non_gaap")) != non_gaap_by_rule(record.get("metric", "")):
            failures.append(f"{rid}: non_gaap does not follow the package's rule for {record.get('metric')}")
        if kind == "assumption":
            if not record.get("statement") or not record.get("used_by"):
                failures.append(f"{rid}: an assumption needs a statement and used_by")
            if not isinstance(record.get("rests_on"), list) or any(s not in sources for s in record["rests_on"]):
                failures.append(f"{rid}: an assumption names the documents its statement describes in rests_on "
                                "(a list of source ids, empty for a statement of method)")
            for used in record.get("used_by", []):
                if used not in by_id and used not in known_outside:
                    failures.append(f"{rid}: used_by names unknown id {used}")
            continue
        if record.get("reference"):
            counts["references"] += 1
            if record.get("basis") != "market_reference":
                failures.append(f"{rid}: a company market reference has basis market_reference")
        elif record.get("basis") == "market_reference":
            failures.append(f"{rid}: basis market_reference needs \"reference\": true")
        period = record.get("period") or {}
        if period.get("kind") not in PERIOD_KINDS or not period.get("end"):
            failures.append(f"{rid}: period {period}")
        if period.get("kind") in ("quarter", "nine_months", "year") and not period.get("start"):
            failures.append(f"{rid}: a {period.get('kind')} needs its start date")
        if not basis_ok(record.get("basis", "")):
            failures.append(f"{rid}: basis {record.get('basis')!r}")
        if not record.get("unit"):
            failures.append(f"{rid}: no unit")
        for field, text in names(record).items():
            if PERCENT.search(text):
                failures.append(f"{rid}: {field} carries a percentage; a share or rate from a document is a figure of "
                                "its own record, not part of what names this one")
        if kind == "published":
            sid = record.get("source")
            if sid not in sources:
                failures.append(f"{rid}: unknown source {sid}")
                continue
            display, quote = record["display"], record["quote"]
            if display not in quote:
                failures.append(f"{rid}: display {display!r} not in its quote")
            try:
                if abs(number(display) - float(record["value"])) > 1e-9:
                    failures.append(f"{rid}: display {display!r} does not read as value {record['value']}")
            except ValueError:
                failures.append(f"{rid}: display {display!r} is not a number")
            if retained.get(sid):
                page = record["page"]
                pages = texts[sid]
                if not 1 <= page <= len(pages):
                    failures.append(f"{rid}: page {page} outside 1..{len(pages)}")
                elif source_text.normal(quote) not in pages[page - 1]:
                    failures.append(f"{rid}: quote not found on {sid} page {page}: {quote[:80]!r}")
                else:
                    counts["quotes_checked"] += 1
        if kind == "computed":
            inputs = record.get("inputs", {})
            pool = {**known_outside, **by_id}
            missing = [i for i in inputs.values() if i not in pool]
            if missing:
                (notes if fragment else failures).append(f"{rid}: unknown inputs {missing}")
                continue
            values = {name: float(pool[i]["value"]) for name, i in inputs.items()}
            if "days" in formula_names(record["formula"]) and "days" not in inputs:
                if not period.get("start"):
                    failures.append(f"{rid}: names days but its period has no start")
                    continue
                values["days"] = float(period_days(period))
            result = evaluate(record["formula"], values)
            places = record.get("decimals", 0)
            if round(result, places) != round(float(record["value"]), places):
                failures.append(f"{rid}: {record['formula']} = {result:.6f}, stated {record['value']}")
            used = [pool[i] for i in inputs.values()]
            refs = {bool(u.get("reference")) for u in used}
            if len(refs) > 1:
                failures.append(f"{rid}: takes a company market reference and a company result together")
            if any(u.get("reference") for u in used) and not record.get("reference"):
                failures.append(f"{rid}: computed from company market references, so it is one too "
                                "(\"reference\": true, basis market_reference)")
            bases = {u.get("basis") for u in used}
            if len(bases) > 1 and not record.get("basis_mix"):
                failures.append(f"{rid}: mixes bases {sorted(bases)} without basis_mix")
            labels = {u["period"]["label"] for u in used}
            if len(labels) > 1 and not record.get("period_mix"):
                failures.append(f"{rid}: mixes periods {sorted(labels)} without period_mix")
            units = {u.get("unit") for u in used}
            if len(units) > 1 and not record.get("unit_mix"):
                failures.append(f"{rid}: mixes units {sorted(units)} without unit_mix")
            for assumption in record.get("assumptions", []):
                if pool.get(assumption, {}).get("kind") != "assumption":
                    failures.append(f"{rid}: {assumption} is not an assumption record")

    for passage in passages:
        pid, sid = passage["id"], passage["source"]
        if pid in by_id:
            failures.append(f"duplicate id {pid}")
        by_id[pid] = passage
        if len(passage["quote"].split()) > 40:
            failures.append(f"{pid}: passage longer than 40 words")
        if sid not in sources:
            failures.append(f"{pid}: unknown source {sid}")
        elif retained.get(sid):
            pages = texts[sid]
            if not 1 <= passage["page"] <= len(pages) or \
                    source_text.normal(passage["quote"]) not in pages[passage["page"] - 1]:
                failures.append(f"{pid}: passage not found on {sid} page {passage['page']}")
            else:
                counts["quotes_checked"] += 1

    checks = data.get("cross_checks", {})
    paired = {**known_outside, **by_id}  # a fragment's pair may name a record of the whole file
    for a, b in checks.get("pairs", []):
        if a not in paired or b not in paired:
            failures.append(f"cross check names unknown id {a if a not in paired else b}")
        else:
            left, right = paired[a], paired[b]
            if float(left["value"]) != float(right["value"]) or left["unit"] != right["unit"]:
                failures.append(f"cross check: {a} ({left['value']} {left['unit']}) differs from {b} "
                                f"({right['value']} {right['unit']})")
            for field in ("non_gaap", "reference"):
                if bool(left.get(field)) != bool(right.get(field)):
                    failures.append(f"cross check: {a} and {b} state the same figure but disagree on {field} "
                                    f"({bool(left.get(field))} against {bool(right.get(field))})")
    counts["cross_checks"] = len(checks.get("pairs", []))
    for item in checks.get("within_rounding", []):
        failure = rounding_failure(item, {**known_outside, **by_id})
        if failure:
            failures.append(failure)
    counts["within_rounding"] = len(checks.get("within_rounding", []))

    cited = set()
    if not fragment:
        for name in DOCS + sorted(x.name for x in FOLDER.glob("extraction-notes-*.md")):
            path = FOLDER / name
            if path.exists():
                cited |= set(CITED.findall(path.read_bytes().decode("utf-8")))
        for rid in sorted(cited - set(by_id)):
            failures.append(f"a document cites unknown id {rid}")

    print(f"records: {len(facts)} ({counts['published']} published, {counts['computed']} computed, "
          f"{counts['assumption']} assumptions; {counts['references']} company market references); passages: "
          f"{len(passages)}; quotes checked against the retained files: {counts['quotes_checked']}; same figure in "
          f"two reports: {counts['cross_checks']} pairs; consistent within printed rounding: "
          f"{counts.get('within_rounding', 0)}; ids cited in documents: {len(cited)}")
    for note in notes:
        print("note:", note)
    for failure in failures:
        print("FAIL:", failure)
    print("OK" if not failures else f"{len(failures)} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
