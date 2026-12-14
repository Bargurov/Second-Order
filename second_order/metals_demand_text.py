"""The written content of the copper "What drives demand" block (content/metals/demand.json) and the passages that back
it. The content holds no computed figure: the Other uses texts carry {placeholders} the page fills from the engine
(metals_demand). Each passage is a quote from a retained SEC filing, checked on every read against the copper thesis's
source entry for that filing, so a filing changed by one byte withholds its own passages and no others. Reads only."""
from pathlib import Path

from . import bis_snapshot, thesis_rules, thesis_schema, thesis_sources

CONTENT_VERSION = "metals-demand-content-1"
AI_LABEL = "AI draft, awaiting your review"
FILE = "demand.json"
THESIS = "copper"
THESIS_UNAVAILABLE = "The copper thesis cannot be read, so its passages are not shown"
STATES = ("verified", "changed", "missing", "not_found", "unavailable")
TOP_KEYS = {"content_version", "mineral", "thesis", "ai_label", "uses", "passages"}
PASSAGE_KEYS = {"id", "source", "paragraph", "page", "label", "note", "quote"}
STANDARD_KEYS = {"drawing", "sentence", "backing_line", "backs"}
USE_KEYS = {
    "Electric vehicles": STANDARD_KEYS | {"key", "steps"},
    "Other uses": {"drawing", "lead", "explanation", "subtotal_clause", "after"},
    "Electricity networks": STANDARD_KEYS, "Solar PV": STANDARD_KEYS, "Wind": STANDARD_KEYS}
STEP_KEYS = {"label", "sentence", "backs"}
STEP_LABELS = ("It runs on current", "Copper carries the current", "Tesla lists copper among its raw materials")
KEY_LINES = 4
SHOWN = ("title", "publisher", "edition", "edition_date")


class DemandTextRefused(ValueError):
    """The content file is missing, not strict JSON, or not the shape this version reads."""


def _need(ok: bool, what: str):
    if not ok:
        raise DemandTextRefused(f"{FILE}: {what}")


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _keys(value: object, keys: set, place: str):
    _need(isinstance(value, dict), f"{place} is not an object")
    _need(set(value) == keys, f"{place} does not have exactly the keys {', '.join(sorted(keys))}")


def _backs(value: object, ids: set, place: str):
    _need(isinstance(value, list) and bool(value) and all(isinstance(item, str) for item in value),
          f"{place} is not a list of passage ids")
    _need(all(item in ids for item in value) and len(set(value)) == len(value),
          f"{place} names a passage that is not in the file, or names one twice")


def validate(content: object) -> dict:
    _keys(content, TOP_KEYS, "the file")
    _need(content["content_version"] == CONTENT_VERSION, "the content version is not " + CONTENT_VERSION)
    _need(content["mineral"] == "copper" and content["thesis"] == THESIS, "the file is not about copper")
    _need(content["ai_label"] == AI_LABEL, "the AI label is not the fixed one")
    passages = content["passages"]
    _need(isinstance(passages, list) and bool(passages), "passages is not a list")
    for number, item in enumerate(passages):
        place = f"passages[{number}]"
        _keys(item, PASSAGE_KEYS, place)
        _need(all(_text(item[name]) for name in ("id", "source", "quote")), f"{place} lacks an id, source or quote")
        _need(all(type(item[name]) is int and item[name] >= 1 for name in ("paragraph", "page")),
              f"{place} has a paragraph or page that is not a whole number")
        _need(all(item[name] is None or _text(item[name]) for name in ("label", "note")),
              f"{place} has a label or note that is neither text nor null")
    ids = [item["id"] for item in passages]
    _need(len(set(ids)) == len(ids), "a passage id is repeated")
    ids = set(ids)
    uses = content["uses"]
    _need(isinstance(uses, dict) and set(uses) == set(USE_KEYS), "uses does not hold exactly the five rows")
    for name, keys in USE_KEYS.items():
        use = uses[name]
        _keys(use, keys, f"uses.{name}")
        _need(all(_text(use[key]) for key in keys if key not in ("backs", "key", "steps")),
              f"uses.{name} has a text that is empty or not text")
        if "backs" in use:
            _backs(use["backs"], ids, f"uses.{name}.backs")
    ev = uses["Electric vehicles"]
    _need(isinstance(ev["key"], list) and len(ev["key"]) == KEY_LINES and all(_text(line) for line in ev["key"]),
          "the key does not have four lines")
    steps = ev["steps"]
    _need(isinstance(steps, list) and len(steps) == len(STEP_LABELS), "the steps are not three")
    for number, step in enumerate(steps):
        place = f"uses.Electric vehicles.steps[{number}]"
        _keys(step, STEP_KEYS, place)
        _need(step["label"] == STEP_LABELS[number], f"{place} is not headed \u201c{STEP_LABELS[number]}\u201d")
        _need(_text(step["sentence"]), f"{place} has no sentence")
        _backs(step["backs"], ids, place + ".backs")
    return content


def load(folder: Path) -> dict:
    """The checked content of FILE in ``folder``. Raises DemandTextRefused for a file that is missing, unreadable, not
    strict JSON or not the shape this version reads. Reads only."""
    try:
        text = (Path(folder) / FILE).read_text(encoding="utf-8")
    except FileNotFoundError:
        raise DemandTextRefused(f"{FILE}: the file is not there") from None
    except (OSError, UnicodeDecodeError):
        raise DemandTextRefused(f"{FILE}: the file cannot be read as UTF-8 text") from None
    try:
        content = bis_snapshot._strict_json(text, "The demand content")
    except bis_snapshot.SnapshotRefused:
        raise DemandTextRefused(f"{FILE}: the file is not strict JSON") from None
    return validate(content)


def _entry(item: dict, source: dict | None, state: str, problem: str | None) -> dict:
    return {"id": item["id"], "source": item["source"],
            **{key: (source[key] if source else None) for key in SHOWN},
            "page": item["page"], "paragraph": item["paragraph"], "label": item["label"], "note": item["note"],
            "quote": item["quote"] if state == "verified" else None, "state": state, "problem": problem}


def passages(content: dict, theses: Path, sources_root: Path) -> dict:
    """{passage id: {"id", "source", "title", "publisher", "edition", "edition_date", "page", "paragraph", "label",
    "note", "quote", "state", "problem"}} in the file's order. A passage is "verified" when its filing matches its
    acquisition record and the quote is found at its paragraph (problem None); "changed" or "missing" with the filing's
    own problem; "not_found" when the page cannot be read or does not hold the quote there. The quote is None unless
    verified. The copper thesis is read once; if it cannot be read every entry is "unavailable"."""
    items = content["passages"]
    try:
        index = thesis_schema.load_index(THESIS, Path(theses))
        thesis = thesis_schema.load_version(THESIS, len(index["versions"]), Path(theses))
    except thesis_rules.ThesisRefused:
        return {item["id"]: _entry(item, None, "unavailable", THESIS_UNAVAILABLE) for item in items}
    entries = {source["id"]: source for source in thesis["sources"]}
    checked, found = {}, {}
    for item in items:
        source = entries.get(item["source"])
        if source is None:
            found[item["id"]] = _entry(item, None, "not_found", f"{item['id']}: the copper thesis has no source "
                                                                f"{item['source']}")
            continue
        if item["source"] not in checked:
            checked[item["source"]] = thesis_sources.verify(source, Path(sources_root))
        state, raw = checked[item["source"]]
        if state["state"] != "verified":
            found[item["id"]] = _entry(item, source, state["state"], f"{item['source']}: {state['detail']}")
            continue
        try:
            held = thesis_sources.content(source, raw)
            problems = thesis_sources.locate({"id": item["id"], "locator": {"paragraph": item["paragraph"],
                                                                            "quote": item["quote"]}}, source, held)
        except thesis_sources.Unreadable as exc:
            problems = [str(exc)]
        if problems:
            found[item["id"]] = _entry(item, source, "not_found", f"{item['id']}: {problems[0]}")
        else:
            found[item["id"]] = _entry(item, source, "verified", None)
    return found
