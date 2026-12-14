"""The FCX company page as served (company-research-0.2): the committed research package (research/fcx: facts.json,
sources.json, key_tables.json and page.json) with its four retained documents verified on every read.

The work is the shared company core's (company_core: sources, records, exact numbers and prose; company_page: the page
walk), called with FCX's registry entry (company_registry.COMPANIES["fcx"]). This module keeps FCX's names, signatures
and reply: each retained file is checked against its committed acquisition record and its sources.json entry; a source
that is not on this machine is "missing" and one that disagrees anywhere is "changed"; nothing that rests on an
unverified source is sent (a published figure or passage carries no value, printed figure or quote; a computed figure
is recomputed exactly and withheld with any withheld input; a page text that names a withheld figure or passage is
withheld whole). What names a figure carries no percentage. Problems are fixed text that names sources and record ids,
never a value from a file. The page's prose holds no digits but years: every number in it is a placeholder
({{record-id}}; {{record-id|signed}} with its sign, or {{record-id|size}} without one) that the page fills from the
record. Nothing here writes, fetches or calls a model, and every reply carries "provider_called": false.
"""
from decimal import Decimal  # noqa: F401  (part of this module's names: tests read crv.Decimal)
from pathlib import Path

from . import company_core as core, company_page
from .company_core import (  # noqa: F401  (FCX's names, kept for the modules and tests that import them here)
    FORMS, KINDS, MAX_TEXT, NAME_FIELDS, PERCENT, PLACEHOLDER, PRECISION, SEGMENT, SOURCE_FIELDS, SOURCE_SHOWN,
    VALUATION, YEAR, CompanyRefused, IDENTIFYING, _check, _load, _strict, evaluate, number, printed_value, prose,
    quantize, refused_requests, segments, text_of, verify)
from .company_page import BLOCK_KINDS, LINKS, REF_KEYS, TEXT_KEYS  # noqa: F401
from .company_registry import COMPANIES

FCX = COMPANIES["fcx"]
VIEW_VERSION = FCX.view_version
PAGE_VERSION = FCX.page_version
RESEARCH_DIR = FCX.research
SOURCES_DIR = FCX.sources
SOURCE_IDS = FCX.source_ids
SHORT_NAMES = FCX.short_names


def load_sources(research: Path) -> list[dict]:
    return core.load_sources(research, FCX)


def _validate_records(facts) -> tuple[list[dict], list[dict]]:
    return core.validate_records(facts, FCX)


def resolve_records(records: list[dict], passages: list[dict], sources: dict) -> tuple[dict, dict]:
    """Every record and passage as sent: available with its value, or withheld with a fixed reason and no value."""
    return core.resolve_records(records, passages, sources, FCX)


def resolve_page(page, records: dict, passages: dict, sources: dict) -> dict:
    """page.json checked and resolved: every text block in segments, with the state of what it names."""
    _check(isinstance(page, dict) and page.get("page_version") == PAGE_VERSION, "page.json",
           f"expected page_version {PAGE_VERSION}")
    walk = company_page.walker(records, passages, sources, FCX)
    return walk({key: value for key, value in page.items() if key != "page_version"}, "page.json")


# ---------------------------------------------------------------- the view

def facts_passages(research: Path = RESEARCH_DIR) -> list[dict]:
    """The raw passages of facts.json, validated as resolved() validates them. Raises CompanyRefused. Reads only."""
    return _validate_records(_load(Path(research), "facts.json"))[1]


def resolved(research: Path = RESEARCH_DIR, sources_root: Path = SOURCES_DIR) -> tuple[dict, dict, dict]:
    """The sources with their states, and every record and passage as sent, verified now. Reads only."""
    sources, records, quotes, _ = core.read(research, sources_root, FCX)
    return sources, records, quotes


def view(research: Path = RESEARCH_DIR, sources_root: Path = SOURCES_DIR) -> dict:
    """The whole read (see the module docstring). Reads only."""
    return view_with_approval(research, sources_root)[0]


def view_with_approval(research: Path, sources_root: Path) -> tuple[dict, str | None]:
    research = Path(research)
    sources, records, quotes, facts = core.read(research, sources_root, FCX)
    raw_page = _load(research, "page.json")
    page = resolve_page(raw_page, records, quotes, sources)
    verified = sum(1 for item in sources.values() if item["state"] == "verified")
    return {
        "view_version": VIEW_VERSION,
        "provider_called": False,
        "sources": list(sources.values()),
        "verified": verified,
        "requests": refused_requests(research),
        "records": records,
        "passages": quotes,
        "page": page,
    }, core.display_approved_on(FCX.id, raw_page, facts)
