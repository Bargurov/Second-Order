"""Copper magnitudes: the verified inputs, exact recomputation and slot filling for a magnitudes-0.1 file.

resolve() reads the latest magnitudes version and answers each record it names, local or outside, as sent: available
with its value, or withheld with one problem and no value. The file is refused as a whole when the thesis version or
the FCX facts it pins are not the held ones, or when a reading or a source it names is not in the pinned thesis. A
`read` record is checked in the thesis source it names (a CSV row) or in an FCX passage; a `computed` record is
evaluated exactly from its inputs' values and must equal its own stated value at its own decimals. A record that uses
a withheld one is withheld. fill() writes a text with its {slots} replaced, or withholds the whole text. Reads only:
nothing here writes, fetches or calls a model, and resolve() never raises for content.
"""
import argparse
from decimal import Decimal, InvalidOperation
from pathlib import Path
import re

from . import bis_snapshot, company_numbers, company_research_view, metals_view, thesis_schema, thesis_sources, thesis_view
from .event_chain_cli import RECORDS_DIR
from .event_chain_evidence import Folders
from .thesis_arithmetic import decimal_of, shown_value
from .thesis_rules import ThesisRefused
from . import magnitudes_schema as schema
from .magnitudes_schema import MagnitudesRefused

NONE_HELD = "No magnitudes version is held."
NOT_SHOWN = "Not shown: {what}."
RECOMPUTE_ERRORS = (ValueError, KeyError, ZeroDivisionError, InvalidOperation, SyntaxError)


def shown(value: Decimal, decimals: int) -> str:
    """The value as the page prints it: thousands separators and exactly ``decimals`` places."""
    return f"{company_numbers.quantize(value, decimals):,.{decimals}f}"


def _sent(ref: str, kind: str, *, value=None, display=None, unit=None, measure=None, period_end=None, quote=None,
          problem=None) -> dict:
    if problem is not None:
        value = display = quote = None
    return {"id": ref, "kind": kind, "state": "available" if problem is None else "withheld", "value": value,
            "display": display, "unit": unit, "measure": measure, "period_end": period_end, "quote": quote,
            "problem": problem}


def _blocked_problem(refs) -> str:
    return NOT_SHOWN.format(what=f"it uses {', '.join(sorted(refs))}, which is not shown")


def _recompute_problem(record: dict, values: dict[str, Decimal]) -> str | None:
    missing = {ref for ref in record["inputs"].values() if ref not in values}
    if missing:
        return _blocked_problem(missing)
    try:
        result = company_numbers.evaluate(record["formula"], {name: values[ref] for name, ref in
                                                              record["inputs"].items()})
        stated = decimal_of(record["value"])
        if company_numbers.quantize(result, record["decimals"]) == company_numbers.quantize(stated, record["decimals"]):
            return None
    except RECOMPUTE_ERRORS:
        pass
    return NOT_SHOWN.format(what=f"{record['id']} does not recompute from its inputs")


def recompute(doc: dict, values: dict[str, Decimal]) -> dict[str, str]:
    """{computed id: problem} for the computed records that do not recompute from ``values`` (each input's value by its
    ref, local or outside); a record with an input missing from ``values`` is one of them."""
    problems = {}
    for record in doc["records"]:
        if record["kind"] == "computed":
            problem = _recompute_problem(record, values)
            if problem is not None:
                problems[record["id"]] = problem
    return problems


# ---------------------------------------------------------------- the pins

def _refused(problem: str, doc: dict | None = None, entry: dict | None = None) -> dict:
    return {"state": "refused", "problem": problem, "version": doc["version"] if doc else None,
            "sha256": entry["sha256"] if entry else None, "draft": bool(entry and entry["published_on"] is None),
            "thesis": doc["pins"]["thesis"] if doc else None, "records": {}, "doc": doc}


def _facts_sha(research: Path) -> str | None:
    try:
        text = (Path(research) / "facts.json").read_bytes().decode("utf-8")
        return bis_snapshot.sha256(bis_snapshot.canonical(bis_snapshot._strict_json(text, "facts.json")))
    except (OSError, UnicodeDecodeError, bis_snapshot.SnapshotRefused):
        return None


def _pin_problem(doc: dict, folders: Folders) -> tuple[str | None, dict | None]:
    """(a refusal, or None, and the pinned thesis version when it loaded)."""
    pin = doc["pins"]["thesis"]
    try:
        held = next((item for item in thesis_schema.load_index(schema.THESIS, folders.theses)["versions"]
                     if item["version"] == pin["version"]), None)
    except ThesisRefused as exc:
        return f"The thesis index cannot be read: {exc}", None
    if held is None or held["sha256"] != pin["sha256"]:
        return (f"The magnitudes pin thesis v{pin['version']} at {pin['sha256'][:8]}…, which the thesis index no "
                "longer holds"), None
    facts = doc["pins"]["fcx_facts"]["sha256"]
    if _facts_sha(folders.research) != facts:
        return f"The magnitudes pin the FCX facts at {facts[:8]}…, which facts.json no longer holds", None
    try:
        thesis = thesis_schema.load_version(schema.THESIS, pin["version"], folders.theses)
    except ThesisRefused as exc:
        return f"Thesis v{pin['version']} cannot be read: {exc}", None
    readings = {item["id"] for item in (thesis.get("readings") or {}).get("items", [])}
    for at, item in enumerate(doc["readings"]):
        if item["reading"] not in readings:
            return f"magnitudes.readings[{at}]: {item['reading']} is not a reading of thesis v{pin['version']}", None
    sources = {item["id"]: item for item in thesis["sources"]}
    for record in doc["records"]:
        if record["kind"] == "read" and "source" in record:
            if record["source"] not in sources:
                return f"{record['id']}: {record['source']} is not a source of thesis v{pin['version']}", None
            if sources[record["source"]]["kind"] != "csv":  # only a CSV row can be located by a read record
                return f"{record['id']}: {record['source']} is not a CSV source, so a row of it cannot be read", None
    return None, thesis


# ---------------------------------------------------------------- the outside records

def _fcx(research: Path, company_sources: Path, refs: set[str]) -> dict[str, dict]:
    try:
        _, records, quotes = company_research_view.resolved(research, company_sources)
        problem = None
    except company_research_view.CompanyRefused as exc:
        records = quotes = {}
        problem = NOT_SHOWN.format(what=f"the FCX research cannot be read ({exc})")
    out = {}
    for ref in sorted(refs):
        name = ref.split(":", 1)[1]
        if problem is not None:
            out[ref] = _sent(ref, "figure", problem=problem)
        elif name in quotes:
            item = quotes[name]
            out[ref] = _sent(ref, "passage", quote=item["quote"], problem=item["problem"])
        elif name in records and records[name]["kind"] in ("published", "computed"):
            item = records[name]
            period = item.get("period") or {}
            out[ref] = _sent(ref, "figure", value=item["value"], display=item.get("display"), unit=item.get("unit"),
                             measure=item.get("metric"), period_end=period.get("end"), problem=item["problem"])
        else:
            out[ref] = _sent(ref, "figure", problem=NOT_SHOWN.format(what=f"facts.json holds no figure or passage {ref}"))
    return out


def _thesis_problems(thesis: dict, items: dict[str, dict], sources_root: Path) -> dict[str, str | None]:
    """{key: problem or None} for items {key: figure, passage or read row} of the pinned thesis: each source verified
    once, each item located once in its verified file."""
    by_source: dict[str, list[dict]] = {}
    for key, item in items.items():
        by_source.setdefault(item["source"], []).append({**item, "id": key})
    sources = {item["id"]: item for item in thesis["sources"]}
    found = {}
    for source_id, asked in by_source.items():
        source = sources[source_id]
        try:
            state, raw = thesis_sources.verify(source, sources_root)
        except ValueError as exc:
            state, raw = {"state": "missing", "detail": str(exc)}, None
        if state["state"] != "verified":
            found.update({item["id"]: NOT_SHOWN.format(what=f"{source_id}: {state['detail']}") for item in asked})
            continue
        located = thesis_view._problems(source, raw, asked)
        found.update({key: NOT_SHOWN.format(what=f"{source_id}: {problems[0]}") if problems else None
                      for key, problems in located.items()})
    return found


def _copper(thesis: dict, refs: set[str], sources_root: Path) -> dict[str, dict]:
    figures = {item["id"]: item for item in thesis["figures"]}
    passages = {item["id"]: item for item in thesis["passages"]}
    asked = {ref: figures.get(ref.split(":", 1)[1]) or passages.get(ref.split(":", 1)[1]) for ref in sorted(refs)}
    problems = _thesis_problems(thesis, {ref: item for ref, item in asked.items() if item is not None}, sources_root)
    out = {}
    for ref, item in asked.items():
        if item is None:
            out[ref] = _sent(ref, "figure", problem=NOT_SHOWN.format(what=f"the pinned thesis holds no {ref}"))
        elif "value" in item:
            out[ref] = _sent(ref, "figure", value=item["value"], display=item["as_shown"], unit=item["unit"],
                             measure=item["measure"], problem=problems[ref])
        else:
            out[ref] = _sent(ref, "passage", quote=item["locator"]["quote"], problem=problems[ref])
    return out


# ---------------------------------------------------------------- resolve

def resolve(folders: Folders) -> dict:
    """The latest magnitudes version resolved against the held thesis, FCX research and retained sources (see the
    module docstring): {"state": "available" | "refused", "problem", "version", "sha256", "draft", "thesis", "records",
    "doc"}. ``records`` holds every local id and every outside ref of the file, each as sent."""
    theses = Path(folders.theses)
    if not (schema.folder(theses) / schema.INDEX).is_file():
        return _refused(NONE_HELD)
    try:
        entry, doc = schema.latest(theses)
    except MagnitudesRefused as exc:
        return _refused(exc.message)
    problem, thesis = _pin_problem(doc, folders)
    if problem is not None:
        return _refused(problem, doc, entry)

    named = schema.external(doc)
    out = _fcx(folders.research, folders.company_sources, {ref for ref in named if ref.startswith("fcx:")})
    out.update(_copper(thesis, {ref for ref in named if ref.startswith("copper:")}, folders.thesis_sources))
    local = {item["id"]: item for item in doc["records"]}
    rows = {f"local:{rid}": {"source": item["source"], "value": item["value"], "locator": item["locator"]}
            for rid, item in local.items() if item["kind"] == "read" and "source" in item}
    row_problems = _thesis_problems(thesis, rows, folders.thesis_sources)

    def get(ref: str) -> dict:
        if ref in out:
            return out[ref]
        item = local[ref]
        kind = item["kind"]
        if kind == "assumption":
            out[ref] = _sent(ref, "assumption")
            return out[ref]
        common = {"unit": item["unit"], "measure": item["measure"]}
        if kind == "computed":
            inputs = {name: get(used) for name, used in item["inputs"].items()}
            blocked = {used for name, used in item["inputs"].items()
                       if inputs[name]["state"] != "available" or inputs[name]["value"] is None}
            failed = _blocked_problem(blocked) if blocked else _recompute_problem(
                item, {used: Decimal(inputs[name]["value"]) for name, used in item["inputs"].items()})
            out[ref] = _sent(ref, "computed", value=item["value"], problem=failed, **common,
                             display=shown(decimal_of(item["value"]), item["decimals"]))
        elif "source" in item:
            out[ref] = _sent(ref, "read", value=item["value"], display=item["as_shown"],
                             problem=row_problems[f"local:{ref}"], **common)
        else:
            passage = get(item["passage"])
            out[ref] = _sent(ref, "passage", value=item["value"], display=item["as_shown"], quote=passage["quote"],
                             problem=_passage_problem(item, passage), **common)
        return out[ref]

    for ref in local:
        get(ref)
    return {"state": "available", "problem": None, "version": doc["version"], "sha256": entry["sha256"],
            "draft": entry["published_on"] is None, "thesis": doc["pins"]["thesis"], "records": out, "doc": doc}


def _passage_problem(item: dict, passage: dict) -> str | None:
    if passage["state"] != "available":
        return passage["problem"]
    if passage["kind"] != "passage" or passage["quote"] is None:
        return NOT_SHOWN.format(what=f"{item['id']}: {item['passage']} is not a passage")
    if item["as_shown"] not in passage["quote"]:
        return NOT_SHOWN.format(what=f"{item['id']}: the passage {item['passage']} does not show “{item['as_shown']}”")
    try:
        ok = shown_value(item["as_shown"]) == decimal_of(item["value"])
    except ValueError:
        ok = False
    return None if ok else NOT_SHOWN.format(what=f"“{item['as_shown']}” does not read as the value of {item['id']}")


# ---------------------------------------------------------------- fill

def fill(text: str, resolved: dict) -> dict:
    """{"text", "problem"}: the text with each {slot} replaced by its record's display (a computed record's value at its
    own decimals), or {"text": None, "problem": the first withheld slot's problem} when any slot is not shown."""
    records = resolved["records"]
    for ref in schema.slots(text):
        sent = records.get(ref)
        if sent is None:
            return {"text": None, "problem": resolved["problem"] or NOT_SHOWN.format(what=f"{ref} is not held")}
        if sent["state"] != "available":
            return {"text": None, "problem": sent["problem"]}

    def one(match: re.Match) -> str:
        sent = records[match.group(1)]
        for key in ("display", "value", "quote"):
            if sent[key] is not None:
                return sent[key]
        return ""
    return {"text": schema.SLOT.sub(one, text), "problem": None}


# ---------------------------------------------------------------- the command

def add_commands(commands: argparse._SubParsersAction) -> None:
    group = commands.add_parser("magnitudes", help="Copper magnitudes: check the latest version against the held "
                                                   "thesis, FCX research and retained sources (reads only)")
    actions = group.add_subparsers(dest="magnitudes_action", required=True)
    check = actions.add_parser("check", help="Print OK, or one FAIL line for each record that is not shown")
    check.add_argument("--theses", type=Path, default=thesis_schema.THESES_DIR)
    check.add_argument("--thesis-sources", type=Path, default=thesis_sources.SOURCES_DIR)
    check.add_argument("--research", type=Path, default=company_research_view.RESEARCH_DIR)
    check.add_argument("--company-sources", type=Path, default=company_research_view.SOURCES_DIR)


def run(args: argparse.Namespace) -> int:
    folders = Folders(args.theses, args.thesis_sources, metals_view.METALS_DIR, args.thesis_sources, args.research,
                      args.company_sources, RECORDS_DIR)
    got = resolve(folders)
    if got["state"] == "refused":
        print(f"FAIL: magnitudes: {got['problem']}")
        return 1
    withheld = [sent for sent in got["records"].values() if sent["state"] == "withheld"]
    for sent in withheld:
        print(f"FAIL: {sent['id']}: {sent['problem']}")
    if withheld:
        return 1
    print(f"OK: magnitudes v{got['version']}, {len(got['records'])} records available")
    return 0
