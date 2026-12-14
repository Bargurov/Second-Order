"""The shared core of a company page as served: a committed research package (research/<company>: facts.json,
sources.json and page.json) with its retained documents verified on every read. company_research_view (FCX) and
company_valero_view call it with their registry entry (company_registry.Company).

Each retained file is checked against its committed acquisition record (research/<company>/acquisition/<approval>/
outcome-<n>.json) and its sources.json entry: the record must be a complete HTTP 200 response for the same address,
retrieval time, size and SHA-256, and the file on this machine must have that size and SHA-256. An exhibit filed with
a Form 8-K is verified with its cover beside it (the entry's "cover", taken only for a company whose registry
entry declares covers), each against its own record; a cover that
disagrees makes the exhibit's source "changed". A source that is not on this machine is "missing"; one that disagrees
anywhere is "changed".

Nothing that rests on an unverified source is sent:
- a published figure or passage from it carries no value, printed figure or quote, only why it is withheld;
- a computed figure is recomputed here with exact decimals (ROUND_HALF_EVEN at its stated places, as thesis_arithmetic
  rounds) and is withheld when any input is withheld or when it does not recompute;
- a page text that names a withheld figure or passage is withheld whole (company_page).

What names a figure (its name, unit, basis, location and period label) is sent even when it is withheld, so it carries
no percentage: a share or rate from a document is a figure of its own record. A name that carries one refuses the read.

For a classified company (company.classified), a figure also carries its classification, shown and withheld alike:
"non_gaap" and "reference" are sent as true or left out (false or null), and "direction" (the company's own word for
an effect) is sent when the record names one. A computed figure's value is sent at its stated places there (FCX's as
stated). A formula there may name "days" without listing it: the record's own period, end - start + 1. A formula never
combines a company market reference with a company result, directly or through a computed input: such a package is
refused.

Problems are fixed text that names sources and record ids, never a value from a file. Nothing here writes, fetches or
calls a model.
"""
import json
import re
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from pathlib import Path, PurePosixPath

from .company_numbers import (  # noqa: F401  (the core's exact numbers, kept importable from here)
    PRECISION, evaluate, formula_names, number, period_days, printed_value, quantize, text_of, with_days)
from .phrase_rule import refused_phrase

SOURCE_SHOWN = ("id", "title", "issuer", "form", "period_end", "date", "date_kind", "url", "host", "format", "bytes",
                "sha256", "retrieved_at", "acquisition", "terms")
SOURCE_FIELDS = set(SOURCE_SHOWN) | {"sec_accession", "sec_accession_basis", "retained", "pages", "approval_id",
                                     "attempt", "folder", "name"}
COVER_FIELDS = {"url", "bytes", "sha256", "attempt", "retained"}
KINDS = ("published", "computed", "assumption")
PLACEHOLDER = re.compile(r"\{\{([a-z0-9][a-z0-9-]*)(?:\|(signed|size))?\}\}")
YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
FORMS = re.compile(r"\b(?:10-K|10-Q|8-K)\b")  # document names, not figures
MAX_TEXT = 1200
SEGMENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,199}$")
PERCENT = re.compile(r"\d\s*%")
NAME_FIELDS = ("metric", "unit", "basis", "location")
VALUATION = re.compile(r"\b(?:target price|price target|fair value|valuation of|buy rating|sell rating|"
                       r"recommend(?:ation)?|overweight|underweight|upside|downside)\b", re.IGNORECASE)
DIRECTIONS = ("increase", "decrease", "favorable", "unfavorable")
COUNTS = {4: "four", 5: "five"}


class CompanyRefused(Exception):
    """The committed research cannot be served: 503 when a file is missing, 500 when one is malformed, 404 when no
    company is published under the address."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def _strict(text: str, what: str):
    def pairs(items):
        if len({key for key, _ in items}) != len(items):
            raise ValueError("a repeated key")
        return dict(items)

    def constant(name):
        raise ValueError(f"the non-standard constant {name}")
    try:
        return json.loads(text, object_pairs_hook=pairs, parse_constant=constant, parse_float=Decimal)
    except (ValueError, RecursionError):
        raise CompanyRefused(500, f"{what} is not strict JSON") from None


def _load(folder: Path, name: str):
    path = Path(folder) / name
    try:
        text = path.read_bytes().decode("utf-8")
    except FileNotFoundError:
        raise CompanyRefused(503, f"The research file {name} is missing; nothing is served") from None
    except (OSError, UnicodeDecodeError) as exc:
        raise CompanyRefused(500, f"The research file {name} cannot be read ({type(exc).__name__})") from None
    return _strict(text, f"The research file {name}")


def _check(ok: bool, where: str, rule: str) -> None:
    if not ok:
        raise CompanyRefused(500, f"{where}: {rule}")


# ---------------------------------------------------------------- the sources

def _name_ok(value) -> bool:
    return isinstance(value, str) and bool(SEGMENT.match(value)) and value not in (".", "..")


def load_sources(research: Path, company) -> list[dict]:
    data = _load(research, "sources.json")
    _check(isinstance(data, dict) and isinstance(data.get("sources"), list), "sources.json", "expected a sources list")
    sources, ids = data["sources"], list(company.source_ids)
    _check(all(isinstance(item, dict) for item in sources) and [item.get("id") for item in sources] == ids,
           "sources.json", f"expected exactly the {COUNTS.get(len(ids), len(ids))} {company.id.upper()} documents, "
                           "in order")
    covers = {"cover"} if company.covers else set()  # a Form 8-K cover only where the registry declares covers
    for item in sources:
        _check(set(item) - covers == SOURCE_FIELDS, f"sources.json[{item['id']}]",
               "not exactly a company source entry's fields")
        for field in ("approval_id", "folder", "name"):
            _check(_name_ok(item[field]), f"sources.json[{item['id']}].{field}",
                   "expected a single file or folder name")
        _check(type(item["attempt"]) is int and item["attempt"] >= 1, f"sources.json[{item['id']}].attempt",
               "expected a whole number of at least 1")
        _check(type(item["bytes"]) is int and isinstance(item["sha256"], str) and len(item["sha256"]) == 64,
               f"sources.json[{item['id']}]", "expected a size and a SHA-256")
        if "cover" in item:
            cover, where = item["cover"], f"sources.json[{item['id']}].cover"
            _check(isinstance(cover, dict) and set(cover) == COVER_FIELDS, where,
                   "not exactly a Form 8-K cover's fields")
            retained = PurePosixPath(cover["retained"]) if isinstance(cover["retained"], str) else None
            _check(retained is not None and _name_ok(retained.name) and retained.parent.name == item["folder"],
                   f"{where}.retained", "expected a file beside the exhibit")
            _check(type(cover["attempt"]) is int and cover["attempt"] >= 1 and cover["attempt"] != item["attempt"],
                   f"{where}.attempt", "expected a whole number of at least 1, not the exhibit's")
            _check(isinstance(cover["url"], str) and type(cover["bytes"]) is int and isinstance(cover["sha256"], str)
                   and len(cover["sha256"]) == 64, where, "expected an address, a size and a SHA-256")
    return sources


def _state(name: str, detail: str) -> dict:
    return {"state": name, "detail": detail}


# What each outcome of a file's check says, for an exhibit or document and for a Form 8-K cover beside one.
FILE_TEXTS = {
    "no-record": ("missing", "The acquisition record (approval {approval}, attempt {attempt}) is not in the research "
                             "folder; the retained file is not used."),
    "no-file": ("missing", "The retained file {where} is not on this machine."),
    "bad-record": ("changed", "The acquisition record cannot be read as one strict JSON object; the retained file is "
                              "not used."),
    "disagree": ("changed", "The acquisition record disagrees with this source on {fields}; the retained file is not "
                            "used."),
    "size": ("changed", "The retained file's size differs from its acquisition record; it is not used."),
    "unreadable": ("missing", "The retained file {where} cannot be read here."),
    "hash": ("changed", "The retained file's size or SHA-256 differs from its acquisition record; it is not used."),
    "verified": ("verified", "The retained file matches its acquisition record: address, retrieval time, size and "
                             "SHA-256."),
}
COVER_TEXTS = {
    "no-record": ("missing", "The acquisition record of the Form 8-K cover (approval {approval}, attempt {attempt}) is "
                             "not in the research folder; the exhibit is not used."),
    "no-file": ("missing", "The Form 8-K cover {where} is not on this machine; the exhibit is not used."),
    "bad-record": ("changed", "The acquisition record of the Form 8-K cover cannot be read as one strict JSON object; "
                              "the exhibit is not used."),
    "disagree": ("changed", "The acquisition record of the Form 8-K cover disagrees with it on {fields}; the "
                            "exhibit is not used."),
    "size": ("changed", "The Form 8-K cover's size differs from its acquisition record; the exhibit is not used."),
    "unreadable": ("missing", "The Form 8-K cover {where} cannot be read here; the exhibit is not used."),
    "hash": ("changed", "The Form 8-K cover's size or SHA-256 differs from its acquisition record; the exhibit is not "
                        "used."),
    "verified": ("verified", "Its Form 8-K cover matches its own acquisition record: address, size and SHA-256."),
}


def _file(record_path: Path, path: Path, expected: dict) -> tuple[str, list]:
    """How one retained file stands against its acquisition record: (outcome, the fields that disagree)."""
    if not record_path.is_file():
        return "no-record", []
    if not path.is_file():
        return "no-file", []
    try:
        record = _strict(record_path.read_bytes().decode("utf-8"), "The acquisition record")
    except (OSError, UnicodeDecodeError, CompanyRefused):
        record = None
    if not isinstance(record, dict):
        return "bad-record", []
    disagree = [field for field, value in expected.items()
                if not (type(record.get(field)) is type(value) and record.get(field) == value)]
    if disagree:
        return "disagree", disagree
    try:
        if path.stat().st_size != expected["bytes"]:
            return "size", []
        raw = path.read_bytes()
    except OSError:
        return "unreadable", []
    if len(raw) != expected["bytes"] or sha256(raw).hexdigest() != expected["sha256"]:
        return "hash", []
    return "verified", []


def _told(texts: dict, outcome: str, fields: list, **names) -> dict:
    state, text = texts[outcome]
    return _state(state, text.format(fields=", ".join(fields), **names))


def verify(source: dict, research: Path, sources_root: Path) -> dict:
    """{"state": "verified" | "missing" | "changed", "detail"} for one retained document; reads only."""
    approval, attempt, folder = source["approval_id"], source["attempt"], source["folder"]
    base = {"outcome": "complete", "http_status": 200, "hash_kind": "complete_response", "approval_id": approval}
    records = Path(research) / "acquisition" / approval
    outcome, fields = _file(records / f"outcome-{attempt}.json", Path(sources_root) / folder / source["name"],
                            {**base, "n": attempt, "url": source["url"], "sha256": source["sha256"],
                             "bytes": source["bytes"], "dispatched_at": source["retrieved_at"]})
    found = _told(FILE_TEXTS, outcome, fields, approval=approval, attempt=attempt, where=f"{folder}/{source['name']}")
    cover = source.get("cover")
    if outcome != "verified" or cover is None:
        return found
    name = PurePosixPath(cover["retained"]).name
    outcome, fields = _file(records / f"outcome-{cover['attempt']}.json", Path(sources_root) / folder / name,
                            {**base, "n": cover["attempt"], "url": cover["url"], "sha256": cover["sha256"],
                             "bytes": cover["bytes"]})
    told = _told(COVER_TEXTS, outcome, fields, approval=approval, attempt=cover["attempt"], where=f"{folder}/{name}")
    return _state("verified", f"{found['detail']} {told['detail']}") if outcome == "verified" else told


def refused_requests(research: Path) -> list[dict]:
    """Every committed request record whose outcome is not complete: shown as a request, never as a source."""
    found = []
    for path in sorted((Path(research) / "acquisition").glob("*/outcome-*.json")):
        try:
            record = _strict(path.read_bytes().decode("utf-8"), "An acquisition record")
        except (OSError, UnicodeDecodeError, CompanyRefused):
            continue
        if isinstance(record, dict) and record.get("outcome") != "complete":
            found.append({key: record.get(key) for key in ("approval_id", "n", "url", "outcome", "http_status")})
    return found


# ---------------------------------------------------------------- the records

def _period_ok(period) -> bool:
    return isinstance(period, dict) and isinstance(period.get("label"), str) and isinstance(period.get("end"), str) \
        and period.get("kind") in ("quarter", "half_year", "nine_months", "year", "as_of", "outlook")


def validate_records(facts, company) -> tuple[list[dict], list[dict]]:
    _check(isinstance(facts, dict) and isinstance(facts.get("records"), list)
           and isinstance(facts.get("passages"), list), "facts.json", "expected records and passages")
    seen = set()
    for record in facts["records"]:
        _check(isinstance(record, dict) and isinstance(record.get("id"), str), "facts.json", "a record without an id")
        rid = record["id"]
        _check(rid not in seen, f"facts.json[{rid}]", "a repeated id")
        seen.add(rid)
        _check(record.get("kind") in KINDS, f"facts.json[{rid}]", "an unknown kind")
        if record["kind"] == "assumption":
            _check(isinstance(record.get("statement"), str) and isinstance(record.get("used_by"), list),
                   f"facts.json[{rid}]", "an assumption needs a statement and used_by")
            _check(isinstance(record.get("rests_on"), list)
                   and all(s in company.source_ids for s in record["rests_on"]), f"facts.json[{rid}].rests_on",
                   "expected the source ids of the documents its statement describes")
            continue
        _check(_period_ok(record.get("period")) and isinstance(record.get("unit"), str) and record["unit"]
               and isinstance(record.get("basis"), str) and record["basis"], f"facts.json[{rid}]",
               "a figure needs a period, a unit and a basis")
        named = {field: record[field] for field in NAME_FIELDS if isinstance(record.get(field), str)}
        for field, text in {**named, "period.label": record["period"]["label"]}.items():
            _check(not PERCENT.search(text), f"facts.json[{rid}].{field}",
                   "what names a figure carries no percentage: a share or rate from a document is its own record")
        if company.classified:
            for field in ("non_gaap", "reference"):
                _check(record.get(field) is None or isinstance(record[field], bool), f"facts.json[{rid}].{field}",
                       "expected true, false or null")
            _check(record.get("direction") is None or record["direction"] in DIRECTIONS, f"facts.json[{rid}].direction",
                   f"expected one of {', '.join(DIRECTIONS)}, or null")
        if record["kind"] == "published":
            _check(all(isinstance(record.get(k), str) and record[k] for k in ("source", "display", "quote"))
                   and type(record.get("page")) is int, f"facts.json[{rid}]",
                   "a published figure needs a source, a page, a printed figure and a quote")
            _check(record["source"] in company.source_ids, f"facts.json[{rid}]", "an unknown source")
        else:
            _check(isinstance(record.get("formula"), str) and isinstance(record.get("inputs"), dict)
                   and type(record.get("decimals", 0)) is int, f"facts.json[{rid}]",
                   "a computed figure needs a formula, inputs and its places")
    for passage in facts["passages"]:
        _check(isinstance(passage, dict) and isinstance(passage.get("id"), str)
               and passage.get("source") in company.source_ids and isinstance(passage.get("quote"), str)
               and type(passage.get("page")) is int, "facts.json",
               "a passage needs an id, a known source, a page and a quote")
        _check(passage["id"] not in seen, f"facts.json[{passage['id']}]", "a repeated id")
        seen.add(passage["id"])
    for record in facts["records"]:
        for name, used in (record.get("inputs") or {}).items():
            _check(used in seen and used != record["id"], f"facts.json[{record['id']}].inputs.{name}",
                   "names an unknown record")
    if company.classified:
        _references_apart(facts["records"])
    return facts["records"], facts["passages"]


def _references_apart(records: list[dict]) -> None:
    """No formula takes a company market reference and a company result together. A computed figure is a reference when
    all its figure inputs are references, and then it says so ("reference": true); one that mixes them is refused."""
    by_id = {record["id"]: record for record in records}
    kinds: dict[str, bool] = {}

    def reference(rid: str, trail: tuple):
        record = by_id.get(rid)
        if record is None or record["kind"] == "assumption":
            return None  # not a figure
        if rid not in kinds:
            if record["kind"] == "published":
                kinds[rid] = record.get("reference") is True
            else:
                _check(rid not in trail, f"facts.json[{rid}]", "a computed figure depends on itself")
                used = {item: reference(item, trail + (rid,)) for item in record["inputs"].values()}
                used = {item: kind for item, kind in used.items() if kind is not None}
                if len(set(used.values())) > 1:
                    listed = ", ".join(f"{item} ({'reference' if kind else 'company result'})"
                                       for item, kind in used.items())
                    raise CompanyRefused(500, f"facts.json[{rid}].inputs: a formula never combines a company market "
                                              f"reference with a company result ({listed})")
                kinds[rid] = bool(used) and all(used.values())
                _check(kinds[rid] == (record.get("reference") is True), f"facts.json[{rid}].reference",
                       "a figure computed from company market references is one itself, and only such a figure")
        return kinds[rid]

    for record in records:
        reference(record["id"], ())


# What a withheld record still carries: what it is, where it would come from, its classification, and why it is not
# shown. Everything else (a note, a computation's explanation, printed row and column labels, a quote, a value) rests on
# the document and stays out of the reply.
IDENTIFYING = {
    "published": ("id", "kind", "metric", "unit", "period", "basis", "source", "page", "printed_page", "location"),
    "computed": ("id", "kind", "metric", "unit", "period", "basis", "formula", "inputs", "decimals", "assumptions"),
}
SHOWN = {
    "published": IDENTIFYING["published"] + ("row", "column", "note"),
    "computed": ("id", "kind", "metric", "unit", "period", "basis", "formula", "inputs", "note", "basis_mix",
                 "period_mix", "unit_mix", "assumptions"),
}


def names(ids, company) -> str:
    listed = [company.short_names[sid] for sid in sorted(ids)]
    return listed[0] if len(listed) == 1 else ", ".join(listed[:-1]) + " and " + listed[-1]


def withheld_text(sources: dict, sid: str, company) -> str:
    return f"Not shown: it rests on {company.short_names[sid]}, which is {sources[sid]['state']} on this machine."


def unverified_text(subject: str, bad: set, company) -> str:
    verb = "is" if len(bad) == 1 else "are"
    return f"Not shown: {subject} rests on {names(bad, company)}, which {verb} not verified on this machine."


def resolve_records(records: list[dict], passages: list[dict], sources: dict, company) -> tuple[dict, dict]:
    """Every record and passage as sent: available with its value, or withheld with a fixed reason and no value."""
    by_id = {record["id"]: record for record in records}
    out: dict[str, dict] = {}

    def classes(record: dict) -> dict:
        """A classified figure's classification, each field present or left out (left out: false or none)."""
        if not company.classified:
            return {}
        flags = {field: True for field in ("non_gaap", "reference") if record.get(field) is True}
        return {**flags, "direction": record["direction"]} if record.get("direction") is not None else flags

    def identity(record: dict) -> dict:
        return {**{key: record[key] for key in IDENTIFYING[record["kind"]] if key in record}, **classes(record)}

    def published(record: dict) -> dict:
        shown = {**{key: record[key] for key in SHOWN["published"] if key in record}, **classes(record)}
        shown["rests_on"] = [record["source"]]
        withheld = {**identity(record), "rests_on": [record["source"]], "state": "withheld", "value": None,
                    "display": None, "quote": None}
        state = sources[record["source"]]["state"]
        if state != "verified":
            return {**withheld, "problem": withheld_text(sources, record["source"], company)}
        try:
            value = number(record["value"])
            ok = printed_value(record["display"]) == value
        except (ValueError, InvalidOperation):
            ok = False
        if not ok:
            return {**withheld, "problem": f"Not shown: the printed figure of {record['id']} does not read as its "
                                           "value."}
        return {**shown, "state": "available", "problem": None, "value": text_of(value), "display": record["display"],
                "quote": record["quote"]}

    def computed(record: dict, trail: tuple) -> dict:
        shown = {**{key: record[key] for key in SHOWN["computed"] if key in record}, **classes(record)}
        shown["decimals"] = record.get("decimals", 0)
        inputs = {name: resolve(used, trail + (record["id"],)) for name, used in record["inputs"].items()}
        shown["rests_on"] = sorted({sid for item in inputs.values() for sid in item.get("rests_on", [])})
        withheld = {**identity(record), "decimals": shown["decimals"], "rests_on": shown["rests_on"],
                    "state": "withheld", "value": None}
        blocked = sorted({used for name, used in record["inputs"].items() if inputs[name]["state"] != "available"})
        if blocked:
            bad = {sid for sid in shown["rests_on"] if sources[sid]["state"] != "verified"}
            return {**withheld, "problem": unverified_text("it", bad, company) if bad else
                    f"Not shown: it uses {', '.join(blocked)}, which is not shown."}
        try:
            values = {name: Decimal(item["value"]) for name, item in inputs.items()}
            if company.classified:
                values = with_days(record["formula"], record["inputs"], values, record["period"])
            result = quantize(evaluate(record["formula"], values), shown["decimals"])
            stated = number(record["value"])
            ok = result == quantize(stated, shown["decimals"])
        except (ValueError, KeyError, ZeroDivisionError, InvalidOperation, SyntaxError):
            ok = False
        if not ok:
            return {**withheld, "problem": f"Not shown: {record['id']} does not recompute from its inputs."}
        sent = quantize(stated, shown["decimals"]) if company.classified else stated  # FCX's as stated, as before
        return {**shown, "state": "available", "problem": None, "value": text_of(sent)}

    def resolve(rid: str, trail: tuple = ()) -> dict:
        if rid in out:
            return out[rid]
        if rid in trail:
            raise CompanyRefused(500, f"facts.json[{rid}]: a computed figure depends on itself")
        record = by_id.get(rid)
        if record is None:  # a passage named as an input is not a figure
            raise CompanyRefused(500, f"facts.json: {rid} is not a figure")
        if record["kind"] == "published":
            out[rid] = published(record)
        elif record["kind"] == "computed":
            out[rid] = computed(record, trail)
        else:  # an assumption: its statement is withheld when a document it describes is not verified
            bad = {sid for sid in record["rests_on"] if sources[sid]["state"] != "verified"}
            out[rid] = {"id": rid, "kind": "assumption", "used_by": record["used_by"], "rests_on": record["rests_on"],
                        "statement": None if bad else record["statement"], "state": "withheld" if bad else "available",
                        "problem": unverified_text("this assumption", bad, company) if bad else None}
        return out[rid]

    for record in records:
        resolve(record["id"])
    sent = {record["id"]: out[record["id"]] for record in records}
    quotes = {}
    for passage in passages:
        shown = {key: passage[key] for key in ("id", "source", "page", "printed_page", "location", "topic")
                 if key in passage}
        if sources[passage["source"]]["state"] == "verified":
            quotes[passage["id"]] = {**shown, "state": "available", "problem": None, "quote": passage["quote"]}
        else:
            quotes[passage["id"]] = {**shown, "state": "withheld", "quote": None,
                                     "problem": withheld_text(sources, passage["source"], company)}
    return sent, quotes


def read(research: Path, sources_root: Path, company) -> tuple[dict, dict, dict, dict]:
    """The sources with their states, every record and passage as sent, verified now, and the raw facts. Reads only."""
    research, sources_root = Path(research), Path(sources_root)
    entries = load_sources(research, company)
    states = {item["id"]: verify(item, research, sources_root) for item in entries}
    sources = {item["id"]: {**{key: item[key] for key in SOURCE_SHOWN}, **states[item["id"]]} for item in entries}
    facts = _load(research, "facts.json")
    records, quotes = resolve_records(*validate_records(facts, company), sources, company)
    return sources, records, quotes, facts


# The owner approved these two analyses for display on 14 Dec 2026. Pin the authored page and
# the facts behind its placeholders together, before local source availability masks any content.
# Source verification is a separate check on every read, independent of this approval.
DISPLAY_APPROVALS = {
    ("fcx", "39d9b937ce32f9aecb7199d372ba39bec8c600aa48097ef43a473068d6906f21"): "2026-12-14",
    ("valero", "b5af8ddb4ae950b938eff4c34b0de55d8353dbedd5f8d8ab9d506a1e3bc34133"): "2026-12-14",
}


def display_approved_on(company_id: str, page: dict, facts: dict) -> str | None:
    # _strict retains exact decimal numbers. Distinguish them from quoted strings in the digest.
    analysis = json.dumps([page, facts], sort_keys=True, separators=(",", ":"), default=lambda n: {"$decimal": str(n)})
    return DISPLAY_APPROVALS.get((company_id, sha256(analysis.encode()).hexdigest()))


# ---------------------------------------------------------------- the page texts

def prose(value, where: str, placeholders: bool) -> None:
    _check(isinstance(value, str) and 0 < len(value) <= MAX_TEXT, where, "expected non-empty text of limited length")
    rest = PLACEHOLDER.sub("", value) if placeholders else value
    _check("{" not in rest and "}" not in rest, where, "braces may only form a record placeholder")
    _check(not re.search(r"\d", YEAR.sub("", FORMS.sub("", rest))), where,
           "numbers belong to the records: no digits except years and form names")
    _check(not refused_phrase(value), where, "causal and forecast phrasing is not allowed in the page's own words")
    _check(not VALUATION.search(value), where, "no valuation, target price, rating or recommendation")


def segments(text: str) -> list[dict]:
    out, at = [], 0
    for match in PLACEHOLDER.finditer(text):
        if match.start() > at:
            out.append({"text": text[at:match.start()]})
        out.append({"ref": match.group(1), "mode": match.group(2)})
        at = match.end()
    if at < len(text):
        out.append({"text": text[at:]})
    return out
