"""Valero's company page as served (company-research-0.4): the committed research package (research/valero:
facts.json, sources.json and page.json) with its five retained documents, and each Form 8-K's cover beside its
exhibit, verified on every read by the shared company core (company_core, company_page) with Valero's registry entry.

The reply is FCX's (sources, verified, requests, records, passages, page) plus "company": "valero" and "checks", and
every figure carries its classification (non_gaap, reference, direction), withheld or not. Nothing that rests on an
unverified document is sent, as for FCX.

The checks are facts.json's cross_checks, each sent only when it holds:
- a pair is sent as [a, b] when both records are available and agree in value (as decimals), unit, non_gaap and
  reference; available records that disagree refuse the read (500, naming both), since the package's checker
  guarantees agreement and a disagreement means an edited package;
- a within_rounding item is sent when every record it names is available and the published figure lies within the
  range its inputs' printed rounding allows (every corner of the half steps, days from the published record's period);
  otherwise the read is refused;
- an item naming a withheld record is sent as {"state": "withheld", "ids": [...]}, so a row's detail can say why.

The page (company-page-0.4) keeps FCX's rules and adds its own: only the core parts and the typed sections the registry
lists for the company; the refinery, aspect and caption words are page text too; the three-measures card links to
/fuels and nowhere else does; a table's view is one of the Numbers views and an estimate's date is a date. A company
market reference (reference: true) is named only in the references table and in a block of Mechanisms that carries the
fixed caption, never in a tile, the summary, the answers, a Numbers table or the three-measures card (ruling R10: as
the reader places it); the references table holds only references, under its fixed caption, and the three-measures
card names no record at all. Each breach refuses the read (500), naming the place and the record. Nothing here writes,
fetches or calls a model.

From company-page-0.4 the Overview's "answers" replace FCX's "changes" (spec
docs/superpowers/specs/2026-12-03-valero-what-changed-design.md (private; not in the public repository)
§7-8): three answers, each {id, title, answer, table,
lines, more, detail: {title, teaser, parts}}, and the pointer to the market references, a captioned note that names no
record. A fold's part is a text block or exactly one of heading, table, bars, boxes (which do not nest), passages and
open (a note that goes to Open questions); a table row's role is line, subtotal or group, and a bars row's is driver,
part, open, rounding or total, with exactly one total, last in its panel. A shape out of these refuses the read (500),
naming the place. Withholding is as for any part: a block naming a withheld record or passage is sent with no words,
and a table cell or a bars row names its record, whose state the reply carries.
"""
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from . import company_core as core, company_page
from .company_core import CompanyRefused, _check, _load
from .company_registry import COMPANIES

VALERO = COMPANIES["valero"]
VIEW_VERSION = VALERO.view_version
PAGE_VERSION = VALERO.page_version
SECTION_KINDS = ("regions", "references", "measures", "deal")
PAGE_PARTS = ("page_version", "company", "question", "figures_to", "review", "summary", "summary_more", "tiles",
              "answers", "reading_guide", "business", "numbers", "mechanisms", "questions", "method", "sections")
TEXT_KEYS = frozenset(company_page.TEXT_KEYS | {"region", "country", "state", "crack", "references", "margin"})
ANSWER_KEYS = ("id", "title", "answer", "table", "lines", "more", "detail")
FOLD_KEYS = ("title", "teaser", "parts")
TABLE_ROLES = ("line", "subtotal", "group")
BAR_ROLES = ("driver", "part", "open", "rounding", "total")
PART_KINDS = ("heading", "table", "bars", "boxes", "passages", "open")
PANEL_KEYS = ("title", "lead", "rows", "note")
REFERENCE_CAPTION = "Valero's published market reference. Not Valero's margin and not this project's crack."
REFERENCE_PARTS = ("mechanisms", "sections.references")  # captioned Mechanisms blocks and the references table
FUELS_LINK = "/fuels"
MEASURES_LINK = "page.json.sections.measures.link"
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ROUNDING_FIELDS = {"published", "formula", "inputs", "half_step"}


# ---------------------------------------------------------------- the page

def _exactly(node, keys: tuple, where: str, words: str) -> None:
    _check(isinstance(node, dict) and set(node) == set(keys), where, f"expected exactly {words}")


def _is_block(node) -> bool:
    return isinstance(node, dict) and "kind" in node and "text" in node


def _table_shape(table, where: str) -> None:
    _check(isinstance(table, dict) and isinstance(table.get("columns"), list) and isinstance(table.get("rows"), list)
           and set(table) == {"columns", "rows"}, where, "expected exactly columns and rows")
    for at, row in enumerate(table["rows"]):
        here = f"{where}.rows[{at}]"
        _check(isinstance(row, dict) and isinstance(row.get("ids"), list) and len(row["ids"]) == len(table["columns"]),
               here, "expected ids, one for each column")
        if "role" in row:
            _check(row["role"] in TABLE_ROLES, f"{here}.role", f"expected one of {', '.join(TABLE_ROLES)}")
        if row.get("role") == "group":
            _check(all(rid is None for rid in row["ids"]), f"{here}.ids", "a group row names no record")


def _bars_shape(bars, where: str) -> None:
    _check(isinstance(bars, dict) and set(bars) == {"panels"} and isinstance(bars["panels"], list)
           and bool(bars["panels"]), where, "expected panels")
    for at, panel in enumerate(bars["panels"]):
        here = f"{where}.panels[{at}]"
        _check(isinstance(panel, dict) and {"title", "rows"} <= set(panel) <= set(PANEL_KEYS)
               and isinstance(panel["rows"], list), here, "expected a title, rows and at most a lead and a note")
        for number, row in enumerate(panel["rows"]):
            _check(isinstance(row, dict) and set(row) == {"label", "record", "role"}, f"{here}.rows[{number}]",
                   "expected exactly label, record and role")
            _check(row["role"] in BAR_ROLES, f"{here}.rows[{number}].role", f"expected one of {', '.join(BAR_ROLES)}")
        roles = [row["role"] for row in panel["rows"]]
        _check(roles.count("total") == 1 and roles[-1] == "total", here, "expected exactly one total, as its last row")


def _parts_shape(parts, where: str, boxed: bool = False) -> None:
    _check(isinstance(parts, list), where, "expected a list of parts")
    for at, part in enumerate(parts):
        here = f"{where}[{at}]"
        if _is_block(part):
            continue
        kinds = [key for key in part if key in PART_KINDS] if isinstance(part, dict) else []
        _check(isinstance(part, dict) and len(part) == 1 and len(kinds) == 1, here,
               f"expected a text block or exactly one of {', '.join(PART_KINDS)}")
        kind = kinds[0]
        if kind == "heading":
            _check(isinstance(part["heading"], str), f"{here}.heading", "expected words")
        elif kind == "table":
            _table_shape(part["table"], f"{here}.table")
        elif kind == "bars":
            _bars_shape(part["bars"], f"{here}.bars")
        elif kind == "boxes":
            _check(not boxed, here, "boxes do not nest")
            _check(isinstance(part["boxes"], list) and bool(part["boxes"]), f"{here}.boxes", "expected boxes")
            for number, box in enumerate(part["boxes"]):
                _exactly(box, ("title", "parts"), f"{here}.boxes[{number}]", "title and parts")
                _parts_shape(box["parts"], f"{here}.boxes[{number}].parts", boxed=True)
        elif kind == "passages":
            _check(isinstance(part["passages"], list) and bool(part["passages"]), f"{here}.passages",
                   "expected passage ids")
        else:
            _check(_is_block(part["open"]) and part["open"].get("kind") == "note"
                   and part["open"].get("go") == "questions", f"{here}.open",
                   "expected a note that goes to Open questions")


def _answers_shape(answers) -> None:
    """The answers' shape (see the module docstring). Raises CompanyRefused (500) naming the place."""
    where = "page.json.answers"
    _exactly(answers, ("items", "pointer"), where, "items and pointer")
    _check(isinstance(answers["items"], list) and bool(answers["items"]), f"{where}.items", "expected the answers")
    for at, item in enumerate(answers["items"]):
        here = f"{where}.items[{at}]"
        _exactly(item, ANSWER_KEYS, here, "id, title, answer, table, lines, more and detail")
        # An answer's "more" is its link's words, page text. A Numbers view's "more" is its list of tables, so the
        # key is not a text key everywhere; the prose rule is applied here.
        core.prose(item["more"], f"{here}.more", placeholders=False)
        _check(_is_block(item["answer"]), f"{here}.answer", "expected a text block")
        _table_shape(item["table"], f"{here}.table")
        _check(isinstance(item["lines"], list) and all(map(_is_block, item["lines"])), f"{here}.lines",
               "expected text blocks")
        _exactly(item["detail"], FOLD_KEYS, f"{here}.detail", "title, teaser and parts")
        _parts_shape(item["detail"]["parts"], f"{here}.detail.parts")
    pointer = answers["pointer"]
    _check(_is_block(pointer), f"{where}.pointer", "expected a text block")
    _check(pointer.get("caption") == REFERENCE_CAPTION, f"{where}.pointer.caption",
           f"expected the fixed caption \"{REFERENCE_CAPTION}\"")
    texts = [pointer["text"], *(block.get("text", "") for block in pointer.get("detail", []) if isinstance(block, dict))]
    _check(not any(core.PLACEHOLDER.search(text) for text in texts if isinstance(text, str)), f"{where}.pointer",
           "names a record; the pointer holds words only")


def _view_ids(page: dict) -> tuple:
    numbers = page.get("numbers")
    views = numbers.get("views") if isinstance(numbers, dict) else None
    return tuple(item["id"] for item in views if isinstance(item, dict) and isinstance(item.get("id"), str)) \
        if isinstance(views, list) else ()


def resolve_page(page, records: dict, passages: dict, sources: dict, company=VALERO) -> dict:
    """page.json (company-page-0.4) checked and resolved: every text block in segments, with the state of what it
    names; the answers' shape checked first; the typed sections walked as the rest of the page. Raises CompanyRefused
    (500) naming the place."""
    _check(isinstance(page, dict) and page.get("page_version") == company.page_version, "page.json",
           f"expected page_version {company.page_version}")
    for key in page:
        _check(key in PAGE_PARTS, f"page.json.{key}", f"not a part of a {company.page_version} page")
    sections = page.get("sections")
    _check(isinstance(sections, dict), "page.json.sections", "expected the typed sections")
    for key in sections:
        _check(key in SECTION_KINDS, f"page.json.sections.{key}",
               f"an unknown section; expected one of {', '.join(SECTION_KINDS)}")
        _check(key in company.sections, f"page.json.sections.{key}",
               f"a section the registry does not list for {company.name}")
    if "references" in sections:
        _check(isinstance(sections["references"], dict)
               and sections["references"].get("caption") == REFERENCE_CAPTION, "page.json.sections.references.caption",
               f"expected the fixed caption \"{REFERENCE_CAPTION}\"")
    view_ids = _view_ids(page)
    if "answers" in page:
        _answers_shape(page["answers"])

    def placed(rid: str, where: str, part: str, block) -> None:
        """Where a record may be named, as the reader places it (companySections.ts): the three-measures card holds
        words only, the references table only references, and a reference stands only there or in a block of
        Mechanisms (in its words or its own keys) that carries the fixed caption."""
        reference = records[rid].get("reference") is True
        if part == "sections.measures":
            raise CompanyRefused(500, f"{where}: names {rid}; the three-measures card holds words only")
        if part == "sections.references" and not reference:
            raise CompanyRefused(500, f"{where}: {rid} is not a company market reference; the references table holds "
                                      "only the company's references")
        if not reference:
            return
        if part not in REFERENCE_PARTS or (part == "mechanisms" and block is None):
            raise CompanyRefused(500, f"{where}: names the company market reference {rid}; a reference appears only "
                                      "in the references table and the captioned rows of Mechanisms, never in a tile, "
                                      "the summary, the answers, a Numbers table or the three-measures card")
        if block is not None and block.get("caption") != REFERENCE_CAPTION:
            raise CompanyRefused(500, f"{where}: names the company market reference {rid} without its caption")

    def link(value, here: str, part: str):
        if here == MEASURES_LINK:
            _check(value == FUELS_LINK, here, f"expected {FUELS_LINK}, the fuels page")
            return value
        return company_page.one_of(company_page.LINKS)(value, here, part)

    def view(value, here: str, part: str):
        _check(isinstance(value, str) and value in view_ids, here, f"expected one of the Numbers views "
                                                                   f"({', '.join(view_ids)})")
        return value

    def stated(value, here: str, part: str):
        try:
            ok = isinstance(value, str) and bool(ISO_DATE.match(value)) and bool(date.fromisoformat(value))
        except ValueError:
            ok = False
        _check(ok, here, "expected the date the company stated it, as YYYY-MM-DD")
        return value

    rules = {"link": link, "view": view, "stated": stated, "role": company_page.one_of(TABLE_ROLES + BAR_ROLES),
             "go": company_page.one_of(("questions",))}
    walk = company_page.walker(records, passages, sources, company, text_keys=TEXT_KEYS, on_ref=placed, rules=rules,
                               block_fields=True)
    body = walk({key: value for key, value in page.items() if key not in ("page_version", "sections")}, "page.json")
    return {**body, "sections": {key: walk(value, f"page.json.sections.{key}", f"sections.{key}")
                                 for key, value in sections.items()}}


# ---------------------------------------------------------------- the cross-checks

def _pair(pair, where: str, records: dict, figures: set):
    _check(isinstance(pair, list) and len(pair) == 2 and all(isinstance(rid, str) and rid in figures for rid in pair)
           and pair[0] != pair[1], where, "expected two different figure ids")
    left, right = records[pair[0]], records[pair[1]]
    if left["state"] != "available" or right["state"] != "available":
        return {"state": "withheld", "ids": list(pair)}
    compared = {"value": (Decimal(left["value"]), Decimal(right["value"])), "unit": (left["unit"], right["unit"]),
                **{field: (bool(left.get(field)), bool(right.get(field))) for field in ("non_gaap", "reference")}}
    differ = [field for field, (one, other) in compared.items() if one != other]
    _check(not differ, where, f"{pair[0]} and {pair[1]} state the same figure but differ in {', '.join(differ)}; a "
                              "cross-check is sent only when it holds")
    return list(pair)


def _holds(item: dict, records: dict) -> bool:
    """Whether the published figure, read as the range its printed places allow, meets the formula's results at every
    corner of the inputs' half steps (as the package's checker reads it, in exact decimals)."""
    target = records[item["published"]]
    try:
        base = {name: Decimal(records[rid]["value"]) for name, rid in item["inputs"].items()}
        corners = [core.with_days(item["formula"], item["inputs"], base, target["period"])]
        for name, step in item["half_step"].items():
            corners = [{**corner, name: corner[name] + sign * core.number(step)} for corner in corners
                       for sign in (-1, 1)]
        results = [core.evaluate(item["formula"], corner) for corner in corners]
        printed = target["display"].strip("()").rstrip("%")
        half = Decimal(5).scaleb(-(len(printed.split(".")[1]) + 1 if "." in printed else 1))
        value = Decimal(target["value"])
    except (ValueError, KeyError, ZeroDivisionError, InvalidOperation, SyntaxError):
        return False
    return max(results) >= value - half and min(results) <= value + half


def _rounding(item, where: str, records: dict, figures: set):
    _check(isinstance(item, dict) and set(item) == ROUNDING_FIELDS, where,
           "expected published, formula, inputs and half_step")
    published, inputs, steps, formula = item["published"], item["inputs"], item["half_step"], item["formula"]
    _check(isinstance(published, str) and published in figures and records[published]["kind"] == "published",
           f"{where}.published", "expected a published figure")
    _check(isinstance(inputs, dict) and bool(inputs) and all(isinstance(rid, str) and rid in figures
                                                             for rid in inputs.values()), f"{where}.inputs",
           "expected named figure ids")
    _check(isinstance(steps, dict) and set(steps) <= set(inputs)
           and all(not isinstance(step, bool) and isinstance(step, (int, Decimal)) and step >= 0
                   for step in steps.values()), f"{where}.half_step", "expected a half step for named inputs")
    try:
        named = core.formula_names(formula) if isinstance(formula, str) else None
    except (SyntaxError, ValueError):
        named = None
    _check(named is not None and named <= set(inputs) | {"days"}, f"{where}.formula",
           "expected a formula over its inputs")
    ids = [published, *inputs.values()]
    if any(records[rid]["state"] != "available" for rid in ids):
        return {"state": "withheld", "ids": ids}
    _check(_holds(item, records), where, f"{published} lies outside the range its inputs' printed rounding allows; a "
                                         "cross-check is sent only when it holds")
    return {"published": published, "formula": formula, "inputs": inputs,
            "half_step": {name: core.text_of(Decimal(step)) for name, step in steps.items()}}


def checks(facts: dict, records: dict) -> dict:
    """facts.json's cross_checks as sent (see the module docstring). Raises CompanyRefused (500)."""
    data = facts.get("cross_checks")
    _check(isinstance(data, dict) and isinstance(data.get("pairs"), list) and isinstance(data.get("within_rounding"),
                                                                                         list),
           "facts.json.cross_checks", "expected pairs and within_rounding lists")
    figures = {rid for rid, record in records.items() if record["kind"] != "assumption"}
    return {"pairs": [_pair(pair, f"facts.json.cross_checks.pairs[{at}]", records, figures)
                      for at, pair in enumerate(data["pairs"])],
            "within_rounding": [_rounding(item, f"facts.json.cross_checks.within_rounding[{at}]", records, figures)
                                for at, item in enumerate(data["within_rounding"])]}


# ---------------------------------------------------------------- the view

def view(research: Path = VALERO.research, sources_root: Path = VALERO.sources) -> dict:
    """The whole read (see the module docstring). Reads only."""
    return view_with_approval(research, sources_root)[0]


def view_with_approval(research: Path, sources_root: Path) -> tuple[dict, str | None]:
    research = Path(research)
    sources, records, quotes, facts = core.read(research, sources_root, VALERO)
    sent_checks = checks(facts, records)
    raw_page = _load(research, "page.json")
    page = resolve_page(raw_page, records, quotes, sources)
    return {
        "view_version": VIEW_VERSION,
        "company": VALERO.id,
        "provider_called": False,
        "sources": list(sources.values()),
        "verified": sum(1 for item in sources.values() if item["state"] == "verified"),
        "requests": core.refused_requests(research),
        "records": records,
        "passages": quotes,
        "checks": sent_checks,
        "page": page,
    }, core.display_approved_on(VALERO.id, raw_page, facts)
