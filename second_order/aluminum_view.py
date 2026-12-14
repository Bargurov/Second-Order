"""The aluminium page's read (/metals/aluminum): the committed research package (research/aluminum: facts.json,
sources.json and page.json) with every retained file verified on this read.

A source of the package's own is checked by company_core.verify against its acquisition record (research/aluminum/
acquisition/<approval>/outcome-<n>.json), with its Form 8-K cover beside it when it has one. A source reused from the
copper thesis is checked by thesis_sources.verify against that thesis's own entry (content/theses/copper/v1.json),
whose address, size and SHA-256 the package's entry must repeat. A source is verified, missing or changed.

Nothing that rests on an unverified source is sent:
- a record citing an unverified source is withheld;
- a calculation is recomputed here with exact decimals (half-even at its places) and withheld when an input is
  withheld, when an input has no number (a printed "W" is not zero), or when it does not recompute to its number;
- a record with based_on (a reading, or a calculation whose statement restates other records' figures) is withheld
  when a record it names there is.
A withheld record carries only its id, kind, state, source, stage and the reason, a fixed text that names sources and
record ids, never a value (a period or a place can hold a figure, so neither is sent). An available record also
carries its illustration, check-only and mechanism (if, then, conditions) fields when it has them. page.json holds
words and record ids only and is sent as it is.

The package must record no review: a review is not read by this page version (503). A missing package file is 503, a
malformed one 500. Nothing here writes, fetches or calls a model.
"""
from decimal import Decimal, InvalidOperation
from pathlib import Path, PurePosixPath
import re

from . import company_core, thesis_sources
from .company_numbers import evaluate, quantize, text_of

VIEW_VERSION = "aluminum-page-0.2"
ROOT = Path(__file__).resolve().parent.parent
RESEARCH_DIR = ROOT / "research" / "aluminum"
DATA_ROOT = ROOT / "data"
COPPER_THESIS = ROOT / "content" / "theses" / "copper" / "v1.json"
OWN_PREFIX = "data/sector-sources/aluminum/"
KINDS = ("reported", "outlook", "calculation", "mechanism", "interpretation")
SOURCE_SHOWN = ("id", "title", "publisher", "form", "date", "url", "terms")
SHOWN = ("source", "statement", "value", "number", "unit", "period", "geography", "stage", "definition")
IDENTIFYING = ("source", "stage")
WHEN_SET = ("illustration", "check_only", "mechanism", "ai_draft")  # sent on an available record that has them
CSV_ROW = ("chapter", "country", "detail", "year")
PLAIN = re.compile(r"-?\d+(?:\.\d+)?")
REVIEWED = "The package records a review this page version does not read"


class AluminumRefused(Exception):
    """The package cannot be served: 503 when a file is missing or a review is recorded, 500 when one is malformed."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def _load(folder: Path, name: str):
    try:
        return company_core._load(folder, name)
    except company_core.CompanyRefused as exc:
        raise AluminumRefused(exc.status, str(exc)) from None


def _check(ok: bool, where: str, rule: str) -> None:
    if not ok:
        raise AluminumRefused(500, f"{where}: {rule}")


def _state(name: str, detail: str) -> dict:
    return {"state": name, "detail": detail}


def _listed(ids: list[str], verb: str) -> str:
    """'a, which is' or 'a, b, which are' (verb is "is" or "has")."""
    plural = {"is": "are", "has": "have"}[verb]
    return f"{', '.join(ids)}, which {verb if len(ids) == 1 else plural}"


# ---------------------------------------------------------------- the sources

def _own(source: dict, research: Path, data_root: Path) -> dict:
    """company_core.verify for a file the package acquired itself, at data/sector-sources/aluminum/<folder>/<name>."""
    sid, retained = source["id"], source.get("retained")
    parts = retained[len(OWN_PREFIX):].split("/") if isinstance(retained, str) and retained.startswith(OWN_PREFIX) \
        else []
    _check(len(parts) == 2 and all(company_core._name_ok(part) for part in parts)
           and company_core._name_ok(source.get("approval_id"))
           and type(source.get("attempt")) is int and source["attempt"] >= 1, f"sources.json[{sid}]",
           f"expected a retained file at {OWN_PREFIX}<folder>/<name> with its approval and attempt")
    cover = source.get("cover")
    if cover is not None:
        _check(isinstance(cover, dict) and isinstance(cover.get("retained"), str)
               and PurePosixPath(cover["retained"]).parent == PurePosixPath(retained).parent
               and company_core._name_ok(PurePosixPath(cover["retained"]).name)
               and type(cover.get("attempt")) is int and cover["attempt"] >= 1, f"sources.json[{sid}].cover",
               "expected a Form 8-K cover beside the exhibit, with its attempt")
    try:
        return company_core.verify({**source, "folder": parts[0], "name": parts[1]}, research,
                                   data_root / "sector-sources" / "aluminum")
    except KeyError:
        raise AluminumRefused(500, f"sources.json[{sid}]: not a retained source entry") from None


def _thesis(path: Path) -> dict | None:
    """The copper thesis's sources by id: None when the file is not on this machine, {} when it cannot be read."""
    path = Path(path)
    try:
        data = _load(path.parent, path.name)
    except AluminumRefused as exc:
        return None if exc.status == 503 else {}
    sources = data.get("sources") if isinstance(data, dict) else None
    if not isinstance(sources, list):
        return {}
    return {item["id"]: item for item in sources if isinstance(item, dict) and isinstance(item.get("id"), str)}


def _reused(source: dict, thesis: dict | None, data_root: Path) -> dict:
    """thesis_sources.verify for a file reused from the copper thesis, checked against that thesis's own entry."""
    sid, reused = source["id"], source.get("reused")
    _check(isinstance(reused, dict) and reused.get("thesis") == "copper" and isinstance(reused.get("source"), str),
           f"sources.json[{sid}].reused", "expected a source of the copper thesis")
    cid = reused["source"]
    if thesis is None:
        return _state("missing", f"The copper thesis is not on this machine; its source {cid} is not used.")
    entry = thesis.get(cid)
    if entry is None:
        return _state("changed", f"The copper thesis has no readable entry {cid}; the reused file is not used.")
    if any(type(source.get(key)) is not type(entry.get(key)) or source.get(key) != entry.get(key)
           for key in ("url", "sha256", "bytes")):
        return _state("changed", f"This source's address, size or SHA-256 differs from the copper thesis's entry "
                                 f"{cid}; the reused file is not used.")
    try:
        found, _ = thesis_sources.verify(entry, data_root / "sector-sources" / "copper")
    except OSError:  # the file is there but cannot be read (a lock, a permission): not used, and the page still serves
        return _state("missing", f"The copper thesis's retained file for {cid} cannot be read on this machine; the "
                                 "reused file is not used.")
    except (ValueError, KeyError):
        return _state("changed", f"The copper thesis's entry {cid} does not name one retained file; the reused file is "
                                 "not used.")
    return _state(found["state"], f"Reused from the copper thesis (its source {cid}): {found['detail']}")


def _sources(listing, research: Path, data_root: Path, copper_thesis: Path) -> tuple[list[dict], dict]:
    _check(isinstance(listing, dict) and isinstance(listing.get("sources"), list)
           and all(isinstance(item, dict) and isinstance(item.get("id"), str) for item in listing["sources"]),
           "sources.json", "expected a sources list with ids")
    entries = listing["sources"]
    _check(len({item["id"] for item in entries}) == len(entries), "sources.json", "a repeated id")
    thesis = _thesis(copper_thesis) if any("reused" in item for item in entries) else None
    states = {item["id"]: _reused(item, thesis, data_root) if "reused" in item else _own(item, research, data_root)
              for item in entries}
    return entries, states


# ---------------------------------------------------------------- the records

def _locator_text(locator, rid: str) -> str | None:
    """Where a record is read: page N, row: <chapter> · <country> · <detail> · <year>, or cell <ref> of <sheet>.
    None without a locator; any other locator refuses the read."""
    if locator is None:
        return None
    if isinstance(locator, dict):
        row = locator.get("csv")
        if type(locator.get("page")) is int:
            return f"page {locator['page']}"
        if isinstance(row, dict) and all(isinstance(row.get(key), str) for key in CSV_ROW):
            return "row: " + " · ".join(row[key] for key in CSV_ROW)
        if isinstance(locator.get("cell"), str) and isinstance(locator.get("sheet"), str):
            return f"cell {locator['cell']} of {locator['sheet']}"
    raise AluminumRefused(500, f"facts.json[{rid}].locator: expected a page, a CSV row or a workbook cell")


def _quote(locator) -> str | None:
    """The words a record is read from: a page's quote, or a CSV row's note."""
    if not isinstance(locator, dict):
        return None
    return locator.get("note") if "csv" in locator else locator.get("quote")


def _validated(facts: list, states: dict) -> tuple[dict, dict]:
    """Every record by id, and each one's locator text; a malformed record refuses the read (500)."""
    by_id, texts = {}, {}
    for record in facts:
        _check(isinstance(record, dict) and isinstance(record.get("id"), str), "facts.json", "a record without an id")
        rid = record["id"]
        _check(rid not in by_id, f"facts.json[{rid}]", "a repeated id")
        _check(record.get("kind") in KINDS, f"facts.json[{rid}]", "an unknown kind")
        _check(record.get("source") is None or record["source"] in states, f"facts.json[{rid}].source",
               "not a source in sources.json")
        if record["kind"] == "calculation":
            formula = record.get("formula")
            _check(isinstance(formula, dict) and isinstance(formula.get("expression"), str)
                   and isinstance(formula.get("inputs"), dict) and formula["inputs"]
                   and all(isinstance(used, str) for used in formula["inputs"].values())
                   and type(formula.get("places")) is int and formula["places"] >= 0, f"facts.json[{rid}].formula",
                   "a calculation needs an expression, inputs and places")
        if "based_on" in record:
            _check(isinstance(record["based_on"], list) and record["based_on"]
                   and all(isinstance(item, str) for item in record["based_on"]), f"facts.json[{rid}].based_on",
                   "expected the ids of the records it reads")
        by_id[rid] = record
        texts[rid] = _locator_text(record.get("locator"), rid)
    return by_id, texts


def _records(facts: list, entries: list[dict], states: dict) -> dict:
    """Every record as sent: available with its figure, or withheld with its reason and nothing it rests on."""
    by_id, texts = _validated(facts, states)
    reused = {item["id"]: item["reused"]["source"] for item in entries if "reused" in item}
    out: dict[str, dict] = {}

    def withheld(record: dict, reason: str) -> dict:
        return {"id": record["id"], "kind": record["kind"], "state": "withheld",
                **{key: record.get(key) for key in IDENTIFYING}, "reason": reason}

    def available(record: dict) -> dict:
        locator = record.get("locator")
        sent = {"id": record["id"], "kind": record["kind"], "state": "available",
                **{key: record.get(key) for key in SHOWN}, "locator_text": texts[record["id"]],
                "quote": _quote(locator)}
        if record["kind"] == "calculation":
            formula = record["formula"]
            sent.update({"formula": formula["expression"], "inputs": dict(formula["inputs"]),
                         "places": formula["places"]})
        sent.update({key: record[key] for key in WHEN_SET if key in record})
        return sent

    def calculation(record: dict, trail: tuple) -> str | None:
        rid, formula = record["id"], record["formula"]
        inputs = {name: resolve(used, trail, f"facts.json[{rid}].formula.inputs.{name}")
                  for name, used in formula["inputs"].items()}
        blocked = sorted({item["id"] for item in inputs.values() if item["state"] != "available"})
        if blocked:
            return f"Not shown: it uses {_listed(blocked, 'is')} withheld."
        bare = sorted({item["id"] for item in inputs.values()
                       if not (isinstance(item["number"], str) and PLAIN.fullmatch(item["number"]))})
        if bare:
            return f"Not shown: it uses {_listed(bare, 'has')} no number to compute with."
        try:
            values = {name: Decimal(item["number"]) for name, item in inputs.items()}
            result = quantize(evaluate(formula["expression"], values), formula["places"])
            ok = isinstance(record.get("number"), str) and text_of(result) == record["number"]
        except (ValueError, KeyError, ZeroDivisionError, InvalidOperation, SyntaxError):
            ok = False
        return None if ok else f"Not shown: {rid} does not recompute from its inputs at its places."

    def reason(record: dict, trail: tuple) -> str | None:
        sid = record.get("source")
        if sid is not None and states[sid]["state"] != "verified":
            via = f" (the copper thesis's source {reused[sid]})" if sid in reused else ""
            return f"Not shown: it rests on {sid}{via}, which is {states[sid]['state']} on this read."
        why = calculation(record, trail) if record["kind"] == "calculation" else None
        if why:
            return why
        if "based_on" in record:  # what a reading or a calculation's statement restates: withheld with it
            read = [resolve(used, trail, f"facts.json[{record['id']}].based_on") for used in record["based_on"]]
            blocked = sorted({item["id"] for item in read if item["state"] != "available"})
            if blocked:
                return f"Not shown: it reads {_listed(blocked, 'is')} withheld."
        return None

    def resolve(rid, trail: tuple = (), where: str = "facts.json") -> dict:
        if rid in out:
            return out[rid]
        _check(rid in by_id, where, f"names {rid}, which is not a record")
        _check(rid not in trail, f"facts.json[{rid}]", "a record reads itself")
        record = by_id[rid]
        why = reason(record, trail + (rid,))
        out[rid] = withheld(record, why) if why else available(record)
        return out[rid]

    return {rid: resolve(rid) for rid in by_id}


# ---------------------------------------------------------------- the reply

def view(research: Path = RESEARCH_DIR, data_root: Path = DATA_ROOT, copper_thesis: Path = COPPER_THESIS) -> dict:
    """The page's reply: the sources with their states, every record as sent and page.json. Reads only."""
    research, data_root = Path(research), Path(data_root)
    facts, listing, page = (_load(research, name) for name in ("facts.json", "sources.json", "page.json"))
    _check(isinstance(facts, dict) and isinstance(facts.get("facts"), list) and "review" in facts, "facts.json",
           "expected the facts and a review field")
    if facts["review"] is not None:
        raise AluminumRefused(503, REVIEWED)
    entries, states = _sources(listing, research, data_root, copper_thesis)
    records = _records(facts["facts"], entries, states)
    return {
        "view_version": VIEW_VERSION,
        "provider_called": False,
        "package": facts.get("package"),
        "review": None,
        "sources": [{**{key: item.get(key) for key in SOURCE_SHOWN}, **states[item["id"]]} for item in entries],
        "verified": {"sources": sum(state["state"] == "verified" for state in states.values()), "of": len(entries)},
        "records": records,
        "page": page,
    }
