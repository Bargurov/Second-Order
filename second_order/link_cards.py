"""Link cards: AI-prepared cards that link one report anchor to what it may affect, and their local validator
(hormuz-card-0.2, hormuz-card-index-0.2; the format keeps the name of the first report it was written for, because a
card's SHA-256 covers it).

content/link-cards/<anchor id>/ holds index.json and one folder per card, <card id>/v<n>.json, one card per link. The
index points to the anchor (kind report) and binds each card version by the SHA-256 of its canonical JSON, so line
endings and key order never change it; a card file the index does not list is refused. A card is prepared by the
assistant from cited sources. It states a conditional claim, the path from the anchor to what it may affect as
evidenced steps,
conditional reasoning, a falsifier, exposures, the figures and passages they rest on, and its open questions. It may
name items of content/fuels/transmission.json for background; that file is read through its own loader, unchanged.

The checks, all strict and all local (nothing here fetches, writes or calls a model):
- An AI-prepared card is always proposed_by_ai. Its effect state, and each exposure's, is affected when it rests on
  direct evidence: a reported figure or a passage whose source carries a URL and a locator and was checked there
  (checked_on; a source check, by whoever made it, is not an owner decision). A card is affected only when every step
  of its path has direct evidence; a company exposure is affected only on a share from the company's own filing. Else
  the state is may_be_affected, and evidence missing from a step or an exposure must be named by an open question.
- Owner decisions are never embedded in an AI-prepared file: any other status or effect state, a decision or review
  field at any depth, an owner-authored file and prose that records an owner's decision are refused. The owner's
  decisions belong to a separate review ledger.
- Each exposure has an explicit type (sector or company) and one of five roles: regional_producer, producer_elsewhere,
  distributor, user, substitute (an alternative product or process; another supplier of the same product takes its
  role in the chain).
- A figure carries a unit, a period or a scope, and, when reported, a source with its kind, URL, date and locator. A
  figure without a denominator stays descriptive; a share names its denominator, and a denominator left blank, like an
  empty company exposure figure, must be named by an open question. A calculated share is recomputed exactly.
- The project's own prose holds no figures (only four-digit years) and no causal or forecast phrasing; its claim and
  reasoning are conditional. Every id is lower-case words joined by single hyphens.
The validator serves any report: a report's own naming rules are checked by that report's content test (for UNCTAD's
Hormuz report, tests/test_hormuz_content.py), never here. A link card is not an event chain (event_chain_*): a chain
reads a past event's links; a card links one report to what it may affect, for the owner's review.
A refusal names the file and the field, never the text.
"""
import re
import sys
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path

from . import bis_snapshot, fuels_mechanisms
from .fuels_notes import refused_phrase
from .fuels_sources import CONTENT_DIR as FUELS_CONTENT_DIR, FuelsRefused

CARD_VERSION = "hormuz-card-0.2"
INDEX_VERSION = "hormuz-card-index-0.2"
LINK_CARDS_DIR = Path(__file__).resolve().parents[1] / "content" / "link-cards"
CONTENT_DIR = LINK_CARDS_DIR / "unctad-hormuz-2026-03-10"
INDEX_FILE = "index.json"
AI_AUTHORS = ("Claude (AI-prepared)",)
AI_STATUS = "proposed_by_ai"
EFFECT_STATES = ("affected", "may_be_affected")
ANCHOR_KINDS = ("report",)
EXPOSURE_TYPES = ("sector", "company")
ROLES = ("regional_producer", "producer_elsewhere", "distributor", "user", "substitute")
DIRECTIONS = ("may gain", "may lose")
SOURCE_KINDS = ("company_filing", "official_publication", "other_publication")
SHARE_UNITS = ("percent", "fraction")
MAX_FILE_BYTES = 200_000

CARD_FIELDS = {"card_version", "id", "version", "previous_version", "title", "anchor", "prepared_by", "prepared_on",
               "status", "effect_state", "research_use", "claim", "path", "conditional_reasoning", "falsifier",
               "transmission_refs", "exposures", "figures", "passages", "open_questions"}
STEP_FIELDS = {"id", "step", "evidence"}
EXPOSURE_FIELDS = {"id", "type", "name", "role", "direction", "effect_state", "reason", "flip_condition", "evidence",
                   "exposure_figure"}
FIGURE_FIELDS = {"id", "kind", "label", "value", "unit", "period", "scope", "basis", "denominator", "source",
                 "calculation"}
SOURCE_FIELDS = {"kind", "publisher", "title", "url", "date", "locator", "checked_on"}
CALCULATION_FIELDS = {"formula", "numerator", "places", "approximate", "note"}
PASSAGE_FIELDS = {"id", "states", "source"}
QUESTION_FIELDS = {"id", "question", "about"}
INDEX_FIELDS = {"index_version", "id", "title", "anchor", "cards"}
ANCHOR_FIELDS = {"id", "kind", "title", "publisher", "date", "url"}
ENTRY_FIELDS = {"id", "versions"}
VERSION_FIELDS = {"version", "file", "sha256"}
ITEM_GROUPS = ("path", "exposures", "figures", "passages", "open_questions")

# Owner decisions: these keys never appear in an AI-prepared file, at any depth, and neither does prose recording one.
OWNER_KEYS = {"decision", "decisions", "decided_on", "decided_by", "approved", "approved_on", "approved_by",
              "approval", "accepted", "accepted_on", "rejected", "rejected_on", "review", "reviewed",
              "reviewed_on", "reviewed_by", "verdict", "sign_off", "signed_off"}
_OWNER_PROSE = re.compile(
    r"\b(?:approved|accepted|rejected|confirmed|endorsed|decided|reviewed|signed\s+off)\s+by\s+the\s+owner\b"
    r"|\bthe\s+owner\s+(?:has\s+|had\s+)?(?:approved|accepted|rejected|confirmed|endorsed|decided|agreed|signed\s+off)"
    r"|\bowner(?:'s|’s)?\s+(?:decision|approval|verdict|sign-off|confirmation)\b", re.IGNORECASE)
_OWNER_RULE = "an owner decision cannot be embedded in an AI-prepared file; it belongs to the review ledger"
_STATE_RULE = ("an AI-prepared draft is affected or may_be_affected; any other state is an owner decision, which "
               "belongs to the review ledger")

_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_DECIMAL = re.compile(r"^(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$")
_FRACTION = re.compile(r"^([1-9][0-9]*)/([1-9][0-9]*)$")
_YEAR_OR_MONTH = re.compile(r"^[0-9]{4}(?:-(?:0[1-9]|1[0-2]))?$")
_YEARS = re.compile(r"\b(?:19|20)[0-9]{2}\b")
_MODAL = re.compile(r"\b(?:may|might|could|can)\b", re.IGNORECASE)
_WILL = re.compile(r"\bwill\b", re.IGNORECASE)
_CONDITIONAL_START = ("If ", "When ")
MAX_TITLE, MAX_LABEL, MAX_TEXT, MAX_LONG, MAX_UNIT = 120, 160, 400, 600, 40
MAX_ITEMS = 20


class LinkCardRefused(Exception):
    """A link card or index that does not pass the local validator. The message names the file and the field."""


def _check(ok: bool, where: str, rule: str) -> None:
    if not ok:
        raise LinkCardRefused(f"{where}: {rule}")


def _fields(value: object, names: set, where: str) -> dict:
    _check(isinstance(value, dict), where, "expected an object")
    _check(set(value) == names, where, "expected exactly the listed fields")
    return value


def _list(value: object, where: str, *, minimum: int = 0, maximum: int = MAX_ITEMS) -> list:
    _check(isinstance(value, list) and minimum <= len(value) <= maximum, where,
           f"expected a list of {minimum} to {maximum} entries")
    return value


def _text(value: object, where: str, limit: int, *, digits: bool = False, phrases: bool = True) -> str:
    """Non-empty text within the limit. The project's own prose (digits False) holds no digit but a four-digit year,
    and (phrases True) none of the refused causal or forecast phrases and no "will"."""
    _check(isinstance(value, str) and value.strip() == value and 0 < len(value) <= limit, where,
           "expected non-empty text of limited length")
    if not digits:
        _check(not re.search(r"[0-9]", _YEARS.sub("", value)), where,
               "numbers belong to the figures: no digits in prose except four-digit years")
    if phrases:
        _check(not refused_phrase(value) and not _WILL.search(value), where,
               "causal and forecast phrasing is not allowed")
    return value


def _day(value: object, where: str) -> date:
    try:
        _check(isinstance(value, str) and len(value) == 10, where, "expected a date as YYYY-MM-DD")
        return date.fromisoformat(value)
    except ValueError:
        raise LinkCardRefused(f"{where}: expected a date as YYYY-MM-DD") from None


def _source_date(value: object, where: str) -> str:
    """A source's own date as precise as it states it: YYYY, YYYY-MM or YYYY-MM-DD."""
    if isinstance(value, str) and _YEAR_OR_MONTH.match(value):
        return value
    _day(value, where)
    return value


def _https(value: object, where: str) -> str:
    _check(isinstance(value, str) and value.startswith("https://") and len(value) <= 300 and value.isascii()
           and " " not in value, where, "expected an https URL")
    return value


def _id(value: object, where: str) -> str:
    _check(isinstance(value, str) and len(value) <= 100 and bool(_ID.match(value)), where,
           "expected a lower-case id: words of letters and digits joined by single hyphens")
    return value


def _title(value: object, where: str) -> str:
    return _text(value, where, MAX_TITLE, digits=True)


# ---------------------------------------------------------------- owner decisions

def find_owner_decision(value: object, where: str) -> None:
    """Refuse any owner decision embedded in an AI-prepared file: a decision or review key at any depth, or a string
    that records one. Runs before the field sets, so the refusal says what it is."""
    if isinstance(value, dict):
        for key, item in value.items():
            here = f"{where}.{key}"
            _check(not (key in OWNER_KEYS or key.startswith("owner")), here, _OWNER_RULE)
            find_owner_decision(item, here)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            find_owner_decision(item, f"{where}[{index}]")
    elif isinstance(value, str):
        _check(not _OWNER_PROSE.search(value), where, _OWNER_RULE)


# ---------------------------------------------------------------- figures and sources

def _value(figure: dict, where: str) -> None:
    value, unit = figure["value"], figure["unit"]
    fraction = _FRACTION.match(value) if isinstance(value, str) else None
    if fraction:
        _check(unit == "fraction" and int(fraction.group(1)) <= int(fraction.group(2)), f"{where}.value",
               "a fraction value needs the fraction unit and is at most one")
        return
    _check(isinstance(value, str) and bool(_DECIMAL.match(value)), f"{where}.value",
           "expected an exact decimal written as text")
    if unit == "percent" and figure["basis"] == "share":
        _check(Decimal(value) <= 100, f"{where}.value", "a share is at most 100 percent")
    if unit == "fraction":
        _check(Decimal(value) <= 1, f"{where}.value", "a fraction is at most one")


def _source(source: object, where: str, prepared: date) -> None:
    """A cited source. Its title, publisher and locator quote or name the source, so they may hold digits; the
    locator says where in the source the item stands. checked_on is the day the item was found at that locator (a
    source check), or null when no one has checked it there."""
    _fields(source, SOURCE_FIELDS, where)
    _check(source["kind"] in SOURCE_KINDS, f"{where}.kind", "expected a listed source kind")
    _text(source["publisher"], f"{where}.publisher", MAX_LABEL, digits=True, phrases=False)
    _text(source["title"], f"{where}.title", MAX_LABEL, digits=True, phrases=False)
    _https(source["url"], f"{where}.url")
    _source_date(source["date"], f"{where}.date")
    _text(source["locator"], f"{where}.locator", MAX_LABEL + 40, digits=True, phrases=False)
    if source["checked_on"] is not None:
        _check(_day(source["checked_on"], f"{where}.checked_on") <= prepared, f"{where}.checked_on",
               "expected a day not after prepared_on")


def _figure_shape(figure: object, where: str, prepared: date) -> dict:
    _fields(figure, FIGURE_FIELDS, where)
    _check(figure["kind"] in ("reported", "calculated"), f"{where}.kind", "expected reported or calculated")
    _text(figure["label"], f"{where}.label", MAX_LABEL)
    _text(figure["unit"], f"{where}.unit", MAX_UNIT, phrases=False)
    _check(figure["period"] is not None or figure["scope"] is not None, where, "expected a period or a scope")
    for name in ("period", "scope"):
        if figure[name] is not None:
            _text(figure[name], f"{where}.{name}", MAX_LABEL)
    _check(figure["basis"] in ("descriptive", "share"), f"{where}.basis", "expected descriptive or share")
    denominator = figure["denominator"]
    if denominator is None:
        _check(figure["basis"] == "descriptive", f"{where}.basis",
               "a figure without a denominator stays descriptive")
    else:
        _check(figure["basis"] == "share", f"{where}.basis", "a descriptive figure carries no denominator")
        _fields(denominator, {"figure", "label"}, f"{where}.denominator")
        _text(denominator["label"], f"{where}.denominator.label", MAX_LABEL)
        _check(figure["unit"] in SHARE_UNITS, f"{where}.unit", "a share is in percent or a fraction")
    _value(figure, where)
    if figure["kind"] == "reported":
        _source(figure["source"], f"{where}.source", prepared)
        _check(figure["calculation"] is None, f"{where}.calculation", "a reported figure carries no calculation")
    else:
        _check(figure["source"] is None, f"{where}.source",
               "a calculated figure carries no source of its own: its inputs carry theirs")
        _calculation_shape(figure, where)
    return figure


def _calculation_shape(figure: dict, where: str) -> None:
    calc = _fields(figure["calculation"], CALCULATION_FIELDS, f"{where}.calculation")
    _check(calc["formula"] == "share_percent", f"{where}.calculation.formula",
           "expected share_percent (numerator divided by denominator, times one hundred)")
    _check(figure["basis"] == "share" and figure["unit"] == "percent", f"{where}.basis",
           "a calculated share is a share in percent")
    _check(type(calc["places"]) is int and 0 <= calc["places"] <= 4, f"{where}.calculation.places",
           "expected a whole number of places from 0 to 4")
    _check(type(calc["approximate"]) is bool, f"{where}.calculation.approximate", "expected true or false")
    _text(calc["note"], f"{where}.calculation.note", MAX_TEXT)


def _resolve_figures(figures: dict, where_of: dict, asked: set) -> None:
    """Cross-figure rules: denominators name another figure of the card or are blank and asked about, and a calculated
    share recomputes exactly from reported inputs of one unit and one period."""
    for fig_id, figure in figures.items():
        where = where_of[fig_id]
        denominator = figure["denominator"]
        if denominator is not None:
            target = denominator["figure"]
            if target is None:
                _check(figure["kind"] == "reported", f"{where}.denominator.figure",
                       "a calculated share needs its denominator figure")
                _check(fig_id in asked, f"{where}.denominator",
                       "a blank denominator must be named by an open question")
            else:
                _check(target in figures and target != fig_id, f"{where}.denominator.figure",
                       "expected another figure of this card")
        if figure["kind"] == "calculated":
            numerator = figures.get(figure["calculation"]["numerator"])
            base = figures.get(denominator["figure"])
            _check(numerator is not None and numerator is not figure and numerator is not base,
                   f"{where}.calculation.numerator", "expected another figure of this card")
            for name, item in (("numerator", numerator), ("denominator", base)):
                _check(item["kind"] == "reported" and bool(_DECIMAL.match(item["value"])), f"{where}.calculation",
                       f"the {name} must be a reported figure with a decimal value")
            _check(numerator["unit"] == base["unit"], f"{where}.calculation", "inputs must share a unit")
            _check(numerator["period"] == base["period"] == figure["period"], f"{where}.calculation",
                   "inputs and result must share a period")
            _check(Decimal(base["value"]) != 0, f"{where}.calculation", "the denominator is zero")
            places = figure["calculation"]["places"]
            exact = Decimal(numerator["value"]) / Decimal(base["value"]) * 100
            shown = exact.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_EVEN)
            _check(str(shown) == figure["value"], f"{where}.value",
                   "the calculated value does not recompute from its inputs at its places")


# ---------------------------------------------------------------- the card

def _is_direct(ref: str, figures: dict, passages: dict) -> bool:
    """Direct evidence: a reported figure or a passage whose source was checked at its locator."""
    item = passages.get(ref) or (figures.get(ref) if figures.get(ref, {}).get("kind") == "reported" else None)
    return item is not None and item["source"]["checked_on"] is not None


def _evidence(refs: object, where: str, item_id: str, kinds: dict, asked: set) -> list:
    """Evidence names figures or passages of the card; evidence left missing must be named by an open question."""
    _list(refs, where, maximum=10)
    for index, ref in enumerate(refs):
        _check(kinds.get(ref) in ("figures", "passages"), f"{where}[{index}]",
               "expected figures or passages of this card")
    _check(bool(refs) or item_id in asked, where, "missing evidence must be named by an open question")
    return refs


def _company_filing_share(exposure: dict, figures: dict) -> bool:
    """A company exposure's figure counts only as a share reported in the company's own filing, checked there."""
    figure = figures.get(exposure["exposure_figure"])
    if figure is None or figure["kind"] != "reported" or figure["basis"] != "share":
        return False
    source = figure["source"]
    return (source["kind"] == "company_filing" and source["publisher"].startswith(exposure["name"])
            and source["checked_on"] is not None)


def check_card(raw: object, name: str, transmission: object) -> dict:
    """The checked card, or LinkCardRefused naming the file and the field. transmission is the set of item ids of the
    fuels transmission file that a card may name for background."""
    find_owner_decision(raw, name)
    _fields(raw, CARD_FIELDS, name)
    _check(raw["card_version"] == CARD_VERSION, f"{name}.card_version", "expected the supported version")
    _id(raw["id"], f"{name}.id")
    _check(type(raw["version"]) is int and raw["version"] >= 1, f"{name}.version", "expected a version from 1")
    expected_previous = None if raw["version"] == 1 else raw["version"] - 1
    _check(raw["previous_version"] == expected_previous and type(raw["previous_version"]) in (int, type(None)),
           f"{name}.previous_version", "expected null for version 1, else the version before")
    _title(raw["title"], f"{name}.title")
    anchor = _fields(raw["anchor"], {"id", "kind"}, f"{name}.anchor")
    _id(anchor["id"], f"{name}.anchor.id")
    _check(anchor["kind"] in ANCHOR_KINDS, f"{name}.anchor.kind", "expected a listed anchor kind")
    _check(raw["prepared_by"] in AI_AUTHORS, f"{name}.prepared_by",
           "a card is AI-prepared; an owner decision or the owner's own text belongs to the review ledger")
    prepared = _day(raw["prepared_on"], f"{name}.prepared_on")
    _check(raw["status"] == AI_STATUS, f"{name}.status",
           f"an AI-prepared card is only {AI_STATUS}; any other status is an owner decision, which belongs to the "
           f"review ledger")
    _check(raw["effect_state"] in EFFECT_STATES, f"{name}.effect_state", _STATE_RULE)
    _check(raw["research_use"] == "excluded", f"{name}.research_use", "a card never enters research scores")

    _text(raw["claim"], f"{name}.claim", MAX_LONG)
    _check(bool(_MODAL.search(raw["claim"])), f"{name}.claim", "expected a conditional claim (may, might, could, can)")
    for index, step in enumerate(_list(raw["conditional_reasoning"], f"{name}.conditional_reasoning", minimum=1,
                                       maximum=8)):
        where = f"{name}.conditional_reasoning[{index}]"
        _text(step, where, MAX_TEXT)
        _check(step.startswith(_CONDITIONAL_START), where, "expected a conditional step starting with If or When")
    _text(raw["falsifier"], f"{name}.falsifier", MAX_TEXT)

    refs = _list(raw["transmission_refs"], f"{name}.transmission_refs", maximum=7)
    _check(len(set(map(str, refs))) == len(refs), f"{name}.transmission_refs", "an item is named twice")
    for index, ref in enumerate(refs):
        _check(isinstance(ref, str) and ref in transmission, f"{name}.transmission_refs[{index}]",
               "expected an item id of the fuels transmission file")

    # Every id of the card, once, before any reference is resolved.
    kinds: dict[str, str] = {}
    where_of: dict[str, str] = {}
    minimums = {"path": 2, "exposures": 1, "figures": 1}
    for group in ITEM_GROUPS:
        for index, item in enumerate(_list(raw[group], f"{name}.{group}", minimum=minimums.get(group, 0),
                                           maximum=10 if group == "path" else MAX_ITEMS)):
            _check(isinstance(item, dict) and "id" in item, f"{name}.{group}[{index}]", "expected an object with an id")
            item_id = _id(item["id"], f"{name}.{group}[{index}].id")
            _check(item_id not in kinds, f"{name} {item_id}", "an id is repeated within the card")
            kinds[item_id], where_of[item_id] = group, f"{name} {item_id}"

    figures = {f["id"]: _figure_shape(f, where_of[f["id"]], prepared) for f in raw["figures"]}
    passages = {}
    for passage in raw["passages"]:
        where = where_of[passage["id"]]
        _fields(passage, PASSAGE_FIELDS, where)
        _text(passage["states"], f"{where}.states", MAX_TEXT)
        _source(passage["source"], f"{where}.source", prepared)
        passages[passage["id"]] = passage
    asked: set[str] = set()
    for question in raw["open_questions"]:
        where = where_of[question["id"]]
        _fields(question, QUESTION_FIELDS, where)
        _text(question["question"], f"{where}.question", MAX_LONG, digits=True)
        for item_id in _list(question["about"], f"{where}.about", maximum=10):
            _check(item_id in kinds and kinds[item_id] != "open_questions", f"{where}.about",
                   "expected ids of steps, exposures, figures or passages of this card")
            asked.add(item_id)

    for step in raw["path"]:
        where = where_of[step["id"]]
        _fields(step, STEP_FIELDS, where)
        _text(step["step"], f"{where}.step", MAX_TEXT)
        evidence = _evidence(step["evidence"], f"{where}.evidence", step["id"], kinds, asked)
        if raw["effect_state"] == "affected":
            _check(any(_is_direct(ref, figures, passages) for ref in evidence), f"{where}.evidence",
                   "an affected card needs direct evidence on every step: a reported figure or a passage checked at "
                   "its source and locator")

    for exposure in raw["exposures"]:
        where = where_of[exposure["id"]]
        _fields(exposure, EXPOSURE_FIELDS, where)
        _check(exposure["type"] in EXPOSURE_TYPES, f"{where}.type", "expected an explicit type: sector or company")
        _text(exposure["name"], f"{where}.name", MAX_LABEL, digits=True)
        _check(exposure["role"] in ROLES, f"{where}.role", "expected one of the five roles: " + ", ".join(ROLES))
        _check(exposure["direction"] in DIRECTIONS, f"{where}.direction", "expected may gain or may lose")
        _check(exposure["effect_state"] in EFFECT_STATES, f"{where}.effect_state", _STATE_RULE)
        _text(exposure["reason"], f"{where}.reason", MAX_TEXT)
        _text(exposure["flip_condition"], f"{where}.flip_condition", MAX_TEXT)
        evidence = _evidence(exposure["evidence"], f"{where}.evidence", exposure["id"], kinds, asked)
        target = exposure["exposure_figure"]
        if target is not None:
            _check(target in figures, f"{where}.exposure_figure", "expected a figure of this card")
            _check(figures[target]["basis"] == "share", f"{where}.exposure_figure",
                   "an exposure figure is a share with its denominator, never a descriptive figure")
        elif exposure["type"] == "company":
            _check(exposure["id"] in asked, f"{where}.exposure_figure",
                   "an empty company exposure figure must be named by an open question")
        if exposure["effect_state"] == "affected":
            _check(any(_is_direct(ref, figures, passages) for ref in evidence), f"{where}.evidence",
                   "an affected exposure needs direct evidence: a reported figure or a passage checked at its "
                   "source and locator")
            if exposure["type"] == "company":
                _check(_company_filing_share(exposure, figures), f"{where}.effect_state",
                       "a company exposure is affected only on a share reported in its own filing and checked there; "
                       "without one it stays may_be_affected")
    _resolve_figures(figures, where_of, asked)
    return raw


def card_sha256(raw: dict) -> str:
    """The SHA-256 of the card's canonical JSON (sorted keys, no whitespace, UTF-8), so line endings, indentation and
    key order never change it."""
    return bis_snapshot.sha256(bis_snapshot.canonical(raw))


# ---------------------------------------------------------------- the index and the report

def check_index(raw: object, name: str = "index") -> dict:
    """The checked index of one anchor folder, or LinkCardRefused naming the field."""
    find_owner_decision(raw, name)
    _fields(raw, INDEX_FIELDS, name)
    _check(raw["index_version"] == INDEX_VERSION, f"{name}.index_version", "expected the supported version")
    _id(raw["id"], f"{name}.id")
    _title(raw["title"], f"{name}.title")
    anchor = _fields(raw["anchor"], ANCHOR_FIELDS, f"{name}.anchor")
    _id(anchor["id"], f"{name}.anchor.id")
    _check(anchor["kind"] in ANCHOR_KINDS, f"{name}.anchor.kind", "expected a listed anchor kind")
    _title(anchor["title"], f"{name}.anchor.title")
    _text(anchor["publisher"], f"{name}.anchor.publisher", MAX_LABEL, digits=True, phrases=False)
    _day(anchor["date"], f"{name}.anchor.date")
    _https(anchor["url"], f"{name}.anchor.url")
    seen = set()
    for index, entry in enumerate(_list(raw["cards"], f"{name}.cards", minimum=1)):
        where = f"{name}.cards[{index}]"
        _fields(entry, ENTRY_FIELDS, where)
        card_id = _id(entry["id"], f"{where}.id")
        _check(card_id not in seen, f"{where}.id", "a card is listed twice")
        seen.add(card_id)
        for number, version in enumerate(_list(entry["versions"], f"{where}.versions", minimum=1), start=1):
            here = f"{where}.versions[{number - 1}]"
            _fields(version, VERSION_FIELDS, here)
            _check(version["version"] == number and type(version["version"]) is int, f"{where}.versions",
                   "expected consecutive versions from 1")
            _check(version["file"] == f"{card_id}/v{number}.json", f"{here}.file",
                   "expected <card id>/v<version>.json")
            _check(isinstance(version["sha256"], str) and bool(re.fullmatch(r"[0-9a-f]{64}", version["sha256"])),
                   f"{here}.sha256", "expected a lower-case SHA-256")
    return raw


def _read_json(path: Path, name: str) -> object:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            raise LinkCardRefused(f"{name}: the file is larger than the limit")
        text = path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        raise LinkCardRefused(f"{name}: the file cannot be read") from None
    try:
        return bis_snapshot._strict_json(text, name)
    except bis_snapshot.SnapshotRefused:
        raise LinkCardRefused(f"{name}: the file is not strict JSON") from None


def transmission_ids(content: Path = FUELS_CONTENT_DIR) -> tuple:
    """The item ids of the fuels transmission file, read through its own strict loader; () when it is absent."""
    loaded = fuels_mechanisms.load_transmission(content)
    return () if loaded is None else tuple(item["id"] for item in loaded["items"])


def load_report(folder: Path = CONTENT_DIR, transmission: object = None) -> dict:
    """{"index", "cards": {card id: [version 1, ...]}} for one anchor folder with every file checked, or
    LinkCardRefused. transmission defaults to the committed fuels transmission file's ids."""
    folder = Path(folder)
    allowed = frozenset(transmission_ids() if transmission is None else transmission)
    index = check_index(_read_json(folder / INDEX_FILE, "index"))
    anchor = index["anchor"]
    _check(folder.name == anchor["id"], "index.anchor.id", "the folder is named after its anchor")
    listed = {version["file"] for entry in index["cards"] for version in entry["versions"]}
    for path in sorted(folder.rglob("*.json")):
        relative = path.relative_to(folder).as_posix()
        _check(relative == INDEX_FILE or relative in listed, relative, "a JSON file is not in the index")
    cards = {}
    for entry in index["cards"]:
        versions = []
        for version in entry["versions"]:
            name = version["file"]
            raw = _read_json(folder / name, name)
            _check(card_sha256(raw) == version["sha256"], name,
                   "the SHA-256 of its canonical JSON differs from the index")
            check_card(raw, name, allowed)
            _check(raw["id"] == entry["id"] and raw["version"] == version["version"], name,
                   "the card's id and version differ from its index entry")
            _check(raw["anchor"] == {"id": anchor["id"], "kind": anchor["kind"]}, f"{name}.anchor",
                   "expected the anchor and kind of the index")
            versions.append(raw)
        cards[entry["id"]] = versions
    return {"index": index, "cards": cards}


def main(argv: list | None = None, *, transmission: object = None) -> int:
    """`python -m second_order.link_cards [anchor folder]`: check one anchor folder locally. Prints OK or Failed."""
    args = sys.argv[1:] if argv is None else argv
    folder = Path(args[0]) if args else CONTENT_DIR
    try:
        report = load_report(folder, transmission)
    except (LinkCardRefused, FuelsRefused) as exc:
        print(f"Failed: {exc}")
        return 1
    count = sum(len(versions) for versions in report["cards"].values())
    print(f"OK: anchor {report['index']['anchor']['id']}, {len(report['cards'])} cards, {count} card versions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
