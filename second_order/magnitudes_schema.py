"""Copper magnitudes (magnitudes-0.1): strict loading of the computed sizes file and its index.

Content only. The folder is content/theses/copper/magnitudes/ (index.json plus v<n>.json). The index lists versions
1..n as {version, file, sha256, published_on}; the SHA-256 is over the loaded file's canonical JSON, so a CRLF checkout
still matches. published_on is a date, or null while the version is a draft.

Here only the file's shape and its internal links are checked: unique ids, formula names against inputs, assumptions
linked both ways, slots naming a ref, no loops among computed records. Whether the pins match the held thesis and FCX
facts, and whether the numbers recompute, is checked elsewhere. Reads only.

Refusals: MagnitudesRefused(500, ...) for content that is invalid (a wrong shape, an edited file); MagnitudesRefused(503,
...) for a file that is not there or cannot be read, and, in the later pin check, for a pin that does not match.
"""
import ast
from datetime import datetime
from pathlib import Path
import re

from . import bis_snapshot, company_numbers
from .thesis_arithmetic import decimal_of

MAGNITUDES_VERSION = "magnitudes-0.1"
INDEX_VERSION = "magnitudes-index-0.1"
THESIS = "copper"
INDEX = "index.json"
MAX_FILE_BYTES = 1_000_000
MAX_DECIMALS = 6
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
REF = re.compile(r"(?:(?:copper|fcx):)?[a-z0-9]+(?:-[a-z0-9]+)*")
EXTERNAL = re.compile(r"(?:copper|fcx):[a-z0-9]+(?:-[a-z0-9]+)*")
SLOT = re.compile(r"\{((?:copper|fcx):[a-z0-9]+(?:-[a-z0-9]+)*|[a-z0-9]+(?:-[a-z0-9]+)*)\}")
SHA256 = re.compile(r"[0-9a-f]{64}")
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
FIELDS = {"magnitudes_version", "id", "version", "previous_version", "prepared_on", "provenance", "pins", "records",
          "grasberg", "price", "tc", "readings", "watch_until", "watch"}
PROVENANCE = {"ai_assisted": True, "human_review": "not_reviewed", "research_use": "excluded"}
RECORD_FIELDS = {
    "read": {"id", "kind", "source", "measure", "unit", "value", "as_shown", "year", "basis", "locator"},
    "passage": {"id", "kind", "passage", "measure", "unit", "value", "as_shown"},
    "computed": {"id", "kind", "measure", "unit", "value", "decimals", "formula", "inputs", "assumptions", "mix",
                 "note"},
    "assumption": {"id", "kind", "statement", "used_by"},
}
LOCATOR = {"row", "column", "label_column", "label"}
GRASBERG = {"sentence", "basis", "scale_note", "method", "loss", "chain_note", "not_measured"}
LOSS = {"label", "why", "missing", "examples"}
WATCH = {"id", "observation", "expected", "expected_basis", "held_now", "against_a", "against_b"}


class MagnitudesRefused(ValueError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def folder(theses: Path) -> Path:
    return Path(theses) / THESIS / "magnitudes"


def _refuse(where: str, rule: str, status: int = 500) -> MagnitudesRefused:
    return MagnitudesRefused(status, f"{where}: {rule}")


def _check(condition: bool, where: str, rule: str) -> None:
    if not condition:
        raise _refuse(where, rule)


def _object(value: object, where: str, keys: set | tuple) -> dict:
    _check(isinstance(value, dict), where, "expected an object")
    _check(set(value) == set(keys), where, f"expected exactly the fields {sorted(keys)}")
    return value


def _text(value: object, where: str) -> str:
    _check(isinstance(value, str) and bool(value) and value == value.strip() and "\n" not in value, where,
           "expected one line of text")
    return value


def _texts(value: object, where: str, *, empty: bool = True) -> list[str]:
    _check(isinstance(value, list) and (empty or bool(value)), where, "expected a list of text lines")
    for at, item in enumerate(value):
        _text(item, f"{where}[{at}]")
    return value


def _ident(value: object, where: str) -> str:
    _check(isinstance(value, str) and bool(ID.fullmatch(value)), where, "expected a lowercase id")
    return value


def _ref(value: object, where: str) -> str:
    _check(isinstance(value, str) and bool(REF.fullmatch(value)), where,
           "expected a record id, or a copper: or fcx: reference")
    return value


def _digest(value: object, where: str) -> str:
    _check(isinstance(value, str) and bool(SHA256.fullmatch(value)), where, "expected 64 lowercase hex characters")
    return value


def _day(value: object, where: str) -> str:
    _check(isinstance(value, str) and bool(DAY.fullmatch(value)), where, "expected a date, YYYY-MM-DD")
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        raise _refuse(where, "expected a real date") from None
    return value


def _count(value: object, where: str, minimum: int = 1) -> int:
    _check(type(value) is int and value >= minimum, where, f"expected a whole number of at least {minimum}")
    return value


def _decimal(value: object, where: str) -> str:
    try:
        decimal_of(value)
    except ValueError:
        raise _refuse(where, "expected a plain decimal string") from None
    return value


# ---------------------------------------------------------------- loading

def _read(path: Path, what: str) -> object:
    if not path.is_file():
        raise _refuse(what, "the file is not there", 503)
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            raise _refuse(what, "larger than a content file may be")
        return bis_snapshot._strict_json(path.read_bytes().decode("utf-8"), f"The file {what}")
    except OSError:
        raise _refuse(what, "the file cannot be read", 503) from None
    except (UnicodeDecodeError, bis_snapshot.SnapshotRefused):
        raise _refuse(what, "not strict UTF-8 JSON") from None


def load_index(theses: Path) -> dict:
    where = f"magnitudes/{INDEX}"
    raw = _read(folder(theses) / INDEX, where)
    _object(raw, where, {"index_version", "id", "versions"})
    _check(raw["index_version"] == INDEX_VERSION, f"{where}.index_version", f"expected {INDEX_VERSION}")
    _check(raw["id"] == THESIS, f"{where}.id", f"expected {THESIS}")
    _check(isinstance(raw["versions"], list) and bool(raw["versions"]), f"{where}.versions", "expected a list")
    for number, entry in enumerate(raw["versions"], start=1):
        at = f"{where}.versions[{number - 1}]"
        _object(entry, at, {"version", "file", "sha256", "published_on"})
        _check(entry["version"] == number and type(entry["version"]) is int, f"{at}.version", f"expected {number}")
        _check(entry["file"] == f"v{number}.json", f"{at}.file", f"expected v{number}.json")
        _digest(entry["sha256"], f"{at}.sha256")
        if entry["published_on"] is not None:
            _day(entry["published_on"], f"{at}.published_on")
    return raw


def _entry(index: dict, version: int) -> dict:
    for entry in index["versions"]:
        if entry["version"] == version:
            return entry
    raise _refuse("magnitudes", f"no version {version} is listed", 503)


def _load(index: dict, entry: dict, theses: Path) -> dict:
    name = f"magnitudes/{entry['file']}"
    doc = _read(folder(theses) / entry["file"], name)
    _check(bis_snapshot.sha256(bis_snapshot.canonical(doc)) == entry["sha256"], name,
           "does not match the SHA-256 its index records")
    check(doc)
    _check(doc["version"] == entry["version"], f"{name}.version", f"expected {entry['version']}")
    return doc


def load_version(version: int, theses: Path) -> dict:
    index = load_index(theses)
    return _load(index, _entry(index, version), theses)


def latest(theses: Path) -> tuple[dict, dict]:
    """(the last index entry, its version file)."""
    index = load_index(theses)
    entry = index["versions"][-1]
    return entry, _load(index, entry, theses)


# ---------------------------------------------------------------- slots

def slots(text: str) -> list[str]:
    """The refs inside {...} in the text, in order."""
    return SLOT.findall(text)


def _walk_texts(doc: dict):
    """(where, text) for every line of prose in the file: the places where a slot may stand."""
    grasberg = doc["grasberg"]
    for key in ("sentence", "basis", "scale_note", "chain_note", "not_measured"):
        yield f"grasberg.{key}", grasberg[key]
    for at, line in enumerate(grasberg["method"]):
        yield f"grasberg.method[{at}]", line
    loss = grasberg["loss"]
    for key in ("label", "why", "missing"):
        yield f"grasberg.loss.{key}", loss[key]
    for at, line in enumerate(loss["examples"]):
        yield f"grasberg.loss.examples[{at}]", line
    yield "tc.text", doc["tc"]["text"]
    for number, reading in enumerate(doc["readings"]):
        for at, line in enumerate(reading["thresholds"]):
            yield f"readings[{number}].thresholds[{at}]", line
        if reading["magnitude"] is not None:
            yield f"readings[{number}].magnitude", reading["magnitude"]
    for number, item in enumerate(doc["watch"]):
        for key in ("observation", "expected", "expected_basis", "held_now", "against_a", "against_b"):
            yield f"watch[{number}].{key}", item[key]
    for item in doc["records"]:
        if item["kind"] == "assumption":
            yield f"records.{item['id']}.statement", item["statement"]
        elif item["kind"] == "computed":
            for key in ("mix", "note"):
                if item[key] is not None:
                    yield f"records.{item['id']}.{key}", item[key]


def external(doc: dict) -> set[str]:
    """Every fcx: or copper: ref the file names, in any ref field or slot."""
    found = set()
    for item in doc["records"]:
        if item["kind"] == "computed":
            found.update(ref for ref in item["inputs"].values() if EXTERNAL.fullmatch(ref))
        elif item["kind"] == "read" and "passage" in item:
            found.add(item["passage"])
    price = doc["price"]
    found.update(ref for ref in [price["headline"], *price["others"], price["thesis_record"], *doc["tc"]["quotes"]]
                 if EXTERNAL.fullmatch(ref))
    for _, line in _walk_texts(doc):
        found.update(ref for ref in slots(line) if EXTERNAL.fullmatch(ref))
    return found


# ---------------------------------------------------------------- the shape check

_FORMULA_NODES = (ast.Expression, ast.BinOp, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.UnaryOp, ast.USub, ast.Name,
                  ast.Load, ast.Constant)


def _formula_names(formula: str, record_id: str) -> set[str]:
    """The names in a formula company_numbers can evaluate: + - * / unary minus, parentheses, names and plain numbers."""
    try:
        tree = ast.parse(formula, mode="eval")
        names = company_numbers.formula_names(formula)
    except (SyntaxError, ValueError):
        raise _refuse(record_id, "the formula cannot be parsed") from None
    for node in ast.walk(tree):
        _check(isinstance(node, _FORMULA_NODES) and (not isinstance(node, ast.Constant) or
                                                     type(node.value) in (int, float)),
               record_id, "the formula uses more than + - * / and parentheses over names and numbers")
    return names


def _records(value: object, where: str) -> dict[str, dict]:
    _check(isinstance(value, list) and bool(value), where, "expected a list of records")
    by_id = {}
    for number, item in enumerate(value):
        at = f"{where}[{number}]"
        _check(isinstance(item, dict), at, "expected an object")
        kind = item.get("kind")
        shape = "passage" if kind == "read" and "passage" in item else kind
        _check(shape in RECORD_FIELDS, f"{at}.kind", "expected read, computed or assumption")
        _object(item, at, RECORD_FIELDS[shape])
        _ident(item["id"], f"{at}.id")
        _check(item["id"] not in by_id, f"{at}.id", "repeats an earlier record")
        by_id[item["id"]] = item
        if kind == "assumption":
            _text(item["statement"], f"{at}.statement")
            _check(isinstance(item["used_by"], list), f"{at}.used_by", "expected a list")
            for place, used in enumerate(item["used_by"]):
                _ident(used, f"{at}.used_by[{place}]")
            continue
        _text(item["measure"], f"{at}.measure")
        _text(item["unit"], f"{at}.unit")
        _decimal(item["value"], f"{at}.value")
        if kind == "computed":
            _count(item["decimals"], f"{at}.decimals", 0)
            _check(item["decimals"] <= MAX_DECIMALS, f"{at}.decimals", f"expected at most {MAX_DECIMALS} places")
            _text(item["formula"], f"{at}.formula")
            _check(isinstance(item["inputs"], dict) and bool(item["inputs"]), f"{at}.inputs", "expected an object")
            for name, ref in item["inputs"].items():
                _check(bool(NAME.fullmatch(name)), f"{at}.inputs", f"{name!r} is not a formula name")
                _ref(ref, f"{at}.inputs.{name}")
            _check(_formula_names(item["formula"], item["id"]) == set(item["inputs"]), item["id"],
                   "the names in the formula differ from the inputs")
            _check(isinstance(item["assumptions"], list), f"{at}.assumptions", "expected a list")
            for place, used in enumerate(item["assumptions"]):
                _ident(used, f"{at}.assumptions[{place}]")
            for key in ("mix", "note"):
                if item[key] is not None:
                    _text(item[key], f"{at}.{key}")
        else:
            _text(item["as_shown"], f"{at}.as_shown")
            if shape == "passage":
                _check(isinstance(item["passage"], str) and item["passage"].startswith("fcx:") and
                       bool(EXTERNAL.fullmatch(item["passage"])), f"{at}.passage", "expected an fcx: passage")
            else:
                _ident(item["source"], f"{at}.source")
                _text(item["year"], f"{at}.year")
                _text(item["basis"], f"{at}.basis")
                _object(item["locator"], f"{at}.locator", LOCATOR)
                for key in LOCATOR:
                    _check(isinstance(item["locator"][key], (str, int)) and item["locator"][key] != "",
                           f"{at}.locator.{key}", "expected a value")
    return by_id


def _links(by_id: dict[str, dict]) -> None:
    named: dict[str, set[str]] = {}
    for item in by_id.values():
        if item["kind"] != "computed":
            continue
        for ref in item["inputs"].values():
            if not EXTERNAL.fullmatch(ref):
                _check(ref in by_id and by_id[ref]["kind"] != "assumption", item["id"],
                       f"input {ref!r} is not a record that holds a value")
        for used in item["assumptions"]:
            _check(used in by_id and by_id[used]["kind"] == "assumption", item["id"],
                   f"assumption {used!r} is not an assumption record")
            named.setdefault(used, set()).add(item["id"])
    for item in by_id.values():
        if item["kind"] == "assumption":
            _check(len(set(item["used_by"])) == len(item["used_by"]) and
                   set(item["used_by"]) == named.get(item["id"], set()), item["id"],
                   "used_by differs from the computed records that name this assumption")
    state: dict[str, int] = {}

    def visit(record_id: str) -> None:
        state[record_id] = 1
        for ref in by_id[record_id]["inputs"].values():
            if ref in by_id and by_id[ref]["kind"] == "computed":
                _check(state.get(ref) != 1, record_id, "computed records form a loop")
                if ref not in state:
                    visit(ref)
        state[record_id] = 2

    for record_id, item in by_id.items():
        if item["kind"] == "computed" and record_id not in state:
            visit(record_id)


def check(doc: dict) -> None:
    """Raise MagnitudesRefused(500, "<place>: <rule>") unless the file has exactly the magnitudes-0.1 shape."""
    where = "magnitudes"
    _object(doc, where, FIELDS)
    _check(doc["magnitudes_version"] == MAGNITUDES_VERSION, f"{where}.magnitudes_version",
           f"expected {MAGNITUDES_VERSION}")
    _check(doc["id"] == THESIS, f"{where}.id", f"expected {THESIS}")
    number = _count(doc["version"], f"{where}.version")
    _check(doc["previous_version"] == (number - 1 or None) and type(doc["previous_version"]) in (int, type(None)),
           f"{where}.previous_version", f"expected {number - 1 or None}")
    _day(doc["prepared_on"], f"{where}.prepared_on")
    _check(doc["provenance"] == PROVENANCE and set(doc["provenance"]) == set(PROVENANCE) and
           all(type(doc["provenance"][key]) is type(PROVENANCE[key]) for key in PROVENANCE),
           f"{where}.provenance", f"expected exactly {PROVENANCE}")
    pins = _object(doc["pins"], f"{where}.pins", {"thesis", "fcx_facts"})
    thesis = _object(pins["thesis"], f"{where}.pins.thesis", {"id", "version", "sha256"})
    _check(thesis["id"] == THESIS, f"{where}.pins.thesis.id", f"expected {THESIS}")
    _count(thesis["version"], f"{where}.pins.thesis.version")
    _digest(thesis["sha256"], f"{where}.pins.thesis.sha256")
    _digest(_object(pins["fcx_facts"], f"{where}.pins.fcx_facts", {"sha256"})["sha256"],
            f"{where}.pins.fcx_facts.sha256")
    by_id = _records(doc["records"], f"{where}.records")

    grasberg = _object(doc["grasberg"], f"{where}.grasberg", GRASBERG)
    for key in ("sentence", "basis", "scale_note", "chain_note", "not_measured"):
        _text(grasberg[key], f"{where}.grasberg.{key}")
    _texts(grasberg["method"], f"{where}.grasberg.method")
    loss = _object(grasberg["loss"], f"{where}.grasberg.loss", LOSS)
    for key in ("label", "why", "missing"):
        _text(loss[key], f"{where}.grasberg.loss.{key}")
    _texts(loss["examples"], f"{where}.grasberg.loss.examples")

    price = _object(doc["price"], f"{where}.price", {"headline", "others", "thesis_record"})
    _ref(price["headline"], f"{where}.price.headline")
    _check(isinstance(price["others"], list), f"{where}.price.others", "expected a list")
    for at, ref in enumerate(price["others"]):
        _ref(ref, f"{where}.price.others[{at}]")
    _ref(price["thesis_record"], f"{where}.price.thesis_record")

    tc = _object(doc["tc"], f"{where}.tc", {"text", "quotes"})
    _text(tc["text"], f"{where}.tc.text")
    _check(isinstance(tc["quotes"], list), f"{where}.tc.quotes", "expected a list")
    for at, ref in enumerate(tc["quotes"]):
        _check(isinstance(ref, str) and ref.startswith("copper:") and bool(EXTERNAL.fullmatch(ref)),
               f"{where}.tc.quotes[{at}]", "expected a copper: passage reference")

    _check(isinstance(doc["readings"], list), f"{where}.readings", "expected a list")
    seen = set()
    for at, item in enumerate(doc["readings"]):
        place = f"{where}.readings[{at}]"
        _object(item, place, {"reading", "thresholds", "magnitude"})
        _ident(item["reading"], f"{place}.reading")
        _check(item["reading"] not in seen, f"{place}.reading", "repeats an earlier reading")
        seen.add(item["reading"])
        _texts(item["thresholds"], f"{place}.thresholds")
        if item["magnitude"] is not None:
            _text(item["magnitude"], f"{place}.magnitude")

    _day(doc["watch_until"], f"{where}.watch_until")
    _check(isinstance(doc["watch"], list), f"{where}.watch", "expected a list")
    seen = set()
    for at, item in enumerate(doc["watch"]):
        place = f"{where}.watch[{at}]"
        _object(item, place, WATCH)
        _ident(item["id"], f"{place}.id")
        _check(item["id"] not in seen, f"{place}.id", "repeats an earlier watch item")
        seen.add(item["id"])
        for key in WATCH - {"id"}:
            _text(item[key], f"{place}.{key}")

    for place, line in _walk_texts(doc):
        for ref in slots(line):
            _check(EXTERNAL.fullmatch(ref) is not None or ref in by_id, place,
                   f"the slot {{{ref}}} names no record")
            _check(ref not in by_id or by_id[ref]["kind"] != "assumption", place,
                   f"the slot {{{ref}}} names an assumption, which holds no value")
    for place, ref in [("price.headline", price["headline"]), ("price.thesis_record", price["thesis_record"]),
                       *((f"price.others[{at}]", ref) for at, ref in enumerate(price["others"]))]:
        _check(EXTERNAL.fullmatch(ref) is not None or ref in by_id, f"{where}.{place}", "names no record")
    _links(by_id)
