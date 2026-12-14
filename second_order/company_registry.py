"""The companies with published research: a fixed list (spec 2026-11-16 section 7.6, item 3).

Each entry names the company's research package (research/<id>), its retained documents (data/company-sources/<id>,
private), its source ids in order with the short names a withheld figure's reason uses, the reply and page versions,
whether its figures carry a classification (non_gaap, reference, direction), whether its sources.json may set a Form
8-K cover beside an exhibit (covers), and the typed page sections it may hold. FCX keeps company-research-0.2 and
company-page-0.2 with no covers and no sections. An unknown id is a 404 refusal.
"""
from dataclasses import dataclass
from pathlib import Path

from .company_core import CompanyRefused
from .thesis_sources import ROOT


@dataclass(frozen=True)
class Company:
    id: str
    name: str
    research: Path
    sources: Path
    source_ids: tuple
    short_names: dict
    view_version: str
    page_version: str
    classified: bool
    covers: bool
    sections: tuple[str, ...]


COMPANIES = {
    "fcx": Company(
        id="fcx", name="Freeport-McMoRan", research=ROOT / "research" / "fcx",
        sources=ROOT / "data" / "company-sources" / "fcx",
        source_ids=("10k-2025", "10q-2026q3", "release-2026q3", "news-2026-11-04"),
        short_names={"10k-2025": "the 2025 Form 10-K", "10q-2026q3": "the third-quarter 2026 Form 10-Q",
                     "release-2026q3": "the results release of 27 October 2026",
                     "news-2026-11-04": "the Bagdad release of 4 November 2026"},
        view_version="company-research-0.2", page_version="company-page-0.2", classified=False, covers=False,
        sections=()),
    "valero": Company(
        id="valero", name="Valero Energy", research=ROOT / "research" / "valero",
        sources=ROOT / "data" / "company-sources" / "valero",
        source_ids=("10k-2025", "10q-2026q3", "release-2026q3", "news-2026-10-30", "release-2025q4"),
        short_names={"10k-2025": "the 2025 Form 10-K", "10q-2026q3": "the third-quarter 2026 Form 10-Q",
                     "release-2026q3": "the results release of 22 October 2026",
                     "news-2026-10-30": "the Houston release of 30 October 2026",
                     "release-2025q4": "the results release of 29 January 2026"},
        view_version="company-research-0.4", page_version="company-page-0.4", classified=True,
        covers=True, sections=("regions", "references", "measures", "deal")),
}


def company(company_id) -> Company:
    """The registry entry for an address's company id; an unknown id is a 404 refusal."""
    if isinstance(company_id, str) and company_id in COMPANIES:
        return COMPANIES[company_id]
    raise CompanyRefused(404, "No company research is published under that address")
