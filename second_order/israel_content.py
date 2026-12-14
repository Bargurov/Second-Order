"""The committed case content of the Israel economic monitor (israel-case-0.1): four labelled layers.

content/israel/private/case.json holds the arithmetic card, the regulator's rule, the published estimates and the hypotheses.
The file is checked strictly on every read: exact field sets, fixed hypothesis order, https sources, and, for the
hypotheses, the fuels text rules (no digits, no attribution or forecast phrasing). The estimates' `quote` texts are the
publishers' own words and are checked only for being text. A refusal names the file and field, never a value. Nothing
here fetches.

`arithmetic.text` is a sentence with four named placeholders that the page fills from computed figures: `{shekels}`
stands for s (Brent in shekels), `{dollar}` for p (from the dollar price), `{rate}` for x (from shekels per dollar) and
`{both}` for p·x (from both together).
"""
from pathlib import Path

from .fuels_mechanisms import check_text
from .fuels_sources import FuelsRefused
from .israel_sources import (CONTENT_DIR, IsraelRefused, _bad, _check, _day, _fields, _https, _load)

CASE_VERSION = "israel-case-0.1"
CASE_FILE = "private/case.json"
AUTHOR = "Claude (AI-drafted)"
HYPOTHESIS_IDS = ("timing", "offsetting", "beyond_fuel", "state")
PLACEHOLDERS = ("{shekels}", "{dollar}", "{rate}", "{both}")
TOP_FIELDS = {"case_version", "author", "review", "arithmetic", "rule", "estimates", "hypotheses"}
REVIEW_FIELDS = {"state", "reviewed_on"}
ARITHMETIC_FIELDS = {"text"}
RULE_FIELDS = {"text", "order", "url", "read_on", "later"}
ESTIMATE_FIELDS = {"quote", "publisher", "document", "locator", "sample", "method", "horizon", "url", "read_on"}
HYPOTHESIS_FIELDS = {"id", "title", "statement", "consistent", "contradicting", "needs"}
ESTIMATE_TEXTS = ("publisher", "document", "locator", "sample", "method", "horizon")
HYPOTHESIS_TEXTS = ("title", "statement", "consistent", "contradicting", "needs")
MAX_FILE_BYTES = 100_000
MAX_QUOTE, MAX_TEXT, MAX_RULE = 700, 400, 1200


def _text(value: object, where: str, limit: int, drafted: bool = False) -> str:
    """Non-empty text of limited length. Drafted text also passes the fuels text rules (no digits, no attribution or
    forecast phrasing); fixed words and publishers' words are checked for being text only."""
    try:
        return check_text(value, where, limit, digits=drafted, phrases=drafted)
    except FuelsRefused as refusal:
        raise _bad(f"{CASE_FILE}: {where}", str(refusal).rsplit(": ", 1)[-1]) from None


def _checked(raw: object) -> dict:
    name = CASE_FILE
    top = _fields(raw, TOP_FIELDS, name)
    _check(top["case_version"] == CASE_VERSION, f"{name}: case_version", "expected the supported version")
    _check(top["author"] == AUTHOR, f"{name}: author", "expected the AI-drafted author")
    review = _fields(top["review"], REVIEW_FIELDS, f"{name}: review")
    _check(review["state"] == "unreviewed" and review["reviewed_on"] is None, f"{name}: review",
           "expected an unreviewed case")
    arithmetic = _fields(top["arithmetic"], ARITHMETIC_FIELDS, f"{name}: arithmetic")
    _text(arithmetic["text"], "arithmetic.text", MAX_RULE)
    _check(all(arithmetic["text"].count(p) == 1 for p in PLACEHOLDERS), f"{name}: arithmetic.text",
           "expected each named placeholder once")
    rule = _fields(top["rule"], RULE_FIELDS, f"{name}: rule")
    for field in ("text", "order", "later"):
        _text(rule[field], f"rule.{field}", MAX_RULE)
    _https(rule["url"], f"{name}: rule.url")
    _day(rule["read_on"], f"{name}: rule.read_on")
    estimates = top["estimates"]
    _check(isinstance(estimates, list) and len(estimates) == 3, f"{name}: estimates", "expected the three estimates")
    for index, estimate in enumerate(estimates):
        where = f"estimates[{index}]"
        _fields(estimate, ESTIMATE_FIELDS, f"{name}: {where}")
        _text(estimate["quote"], f"{where}.quote", MAX_QUOTE)
        for field in ESTIMATE_TEXTS:
            _text(estimate[field], f"{where}.{field}", MAX_TEXT)
        _https(estimate["url"], f"{name}: {where}.url")
        _day(estimate["read_on"], f"{name}: {where}.read_on")
    hypotheses = top["hypotheses"]
    _check(isinstance(hypotheses, list) and len(hypotheses) == len(HYPOTHESIS_IDS), f"{name}: hypotheses",
           "expected the four hypotheses")
    for index, hypothesis in enumerate(hypotheses):
        where = f"hypotheses[{index}]"
        _fields(hypothesis, HYPOTHESIS_FIELDS, f"{name}: {where}")
        _check(hypothesis["id"] == HYPOTHESIS_IDS[index], f"{name}: {where}.id", "expected the fixed order of ids")
        for field in HYPOTHESIS_TEXTS:
            _text(hypothesis[field], f"{where}.{field}", MAX_TEXT, drafted=True)
    return top


def load_case(folder: Path = CONTENT_DIR) -> dict:
    """The checked case: {case_version, author, review, arithmetic, rule, estimates, hypotheses}."""
    path = Path(folder) / CASE_FILE
    _check(not path.exists() or path.stat().st_size <= MAX_FILE_BYTES, CASE_FILE, "the file is larger than the limit")
    return _checked(_load(folder, CASE_FILE))
