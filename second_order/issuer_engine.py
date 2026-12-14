"""Retrospective issuer exposure, v1. Only comparisons within one Q3 results release.

The registry and company_core own verification. A fixed per-issuer map owns the meaning of
each pair. A later filing can supply context independently, never replacement figures.
"""
from dataclasses import dataclass
from decimal import Decimal, Inexact, InvalidOperation, localcontext
from pathlib import Path
import re

from . import company_core as core, company_registry

VERSION = "issuer-exposure-1"
RELEASE = "release-2026q3"
FILING = "10q-2026q3"
REFINING = "segment:refining"
COPPER = "million recoverable pounds"
# Same accessions as the private company reader. Amended exhibits require a new mapping.
DOCUMENTS = {
    "valero": {
        "issuer": "Valero Energy Corporation (SEC CIK 1035002)",
        RELEASE: ("2026-10-22", "1035002/000162828026066795/a9302026exh9901earningsrel.htm"),
        FILING: ("2026-10-28", "1035002/000162828026067679/vlo-20260930.htm"),
    },
    "fcx": {
        "issuer": "Freeport-McMoRan Inc. (SEC CIK 831259)",
        RELEASE: ("2026-10-27", "831259/000083125926000045/a3q2026exhibit991.htm"),
        FILING: ("2026-11-06", "831259/000083125926000051/fcx-20260930.htm"),
    },
}


@dataclass(frozen=True)
class Line:
    id: str
    metric: str
    unit: str
    basis: str
    page: int
    printed_page: str
    location: str
    row: str
    non_gaap: bool = False


LINES = {
    "valero": (
        Line("refining-margin-per-bbl", "Refining margin per barrel of throughput", "USD per barrel", REFINING,
             13, "Table Page 8", "Refining segment operating highlights > Operating statistics",
             "Refining margin per barrel of throughput", True),
        Line("throughput-total", "Total throughput volumes", "thousand barrels per day", REFINING,
             13, "Table Page 8", "Refining segment operating highlights > Throughput volumes and yields",
             "Total throughput volumes"),
        Line("rec-refining-oi", "Refining operating income", "USD millions", REFINING,
             10, "Table Page 5", "Reconciliation of non-GAAP measures > Reconciliation of operating income (loss) "
             "by segment to segment margin and to adjusted operating income > Refining segment",
             "Refining operating income"),
    ),
    "fcx": (
        Line("cu-production", "Copper production", COPPER, "consolidated", 3, "3", "Summary Operating Data (page 3)",
             "Copper (millions of recoverable pounds) Production"),
        Line("cu-sales", "Copper sales, excluding purchases", COPPER, "consolidated", 3, "3",
             "Summary Operating Data (page 3)", "Sales, excluding purchases"),
        Line("operating-income", "Operating income", "USD millions", "consolidated", 2, "2",
             "Summary Financial Data (page 2)", "Operating incomea,c"),
    ),
}

PASSAGES = {
    "valero": (
        ("q3-p-refining-q3-distillate", "Distillate margins", 49),
        ("q3-p-refining-q3-gasoline", "Gasoline margins", 49),
        ("q3-p-refining-q3-throughput", "Throughput", 49),
    ),
    "fcx": (
        ("q3-p-provisional-mechanism", "Pricing after shipment", 30),
        ("q3-p-production-sales-variability", "Indonesia processing outlook", 44),
        ("q3-p-idle-cost-mechanism", "Idle facility costs", 25),
    ),
}


def _cell(spec: Line, records: dict, year: int) -> tuple[dict | None, str | None, list[str]]:
    label = f"Q3 {year}"
    rid = f"r3-{spec.id}-q3-{year}"
    # Reject even a uniquely pinned id if the broader accounting key became ambiguous.
    key = {"kind": "published", "source": RELEASE, "metric": spec.metric, "basis": spec.basis, "unit": spec.unit}
    matches = sorted(r["id"] for r in records.values()
                     if all(r.get(k) == v for k, v in key.items())
                     and r["period"]["kind"] == "quarter" and r["period"]["label"] == label)
    if len(matches) > 1:
        return None, f"Several {label} records match. No row was selected.", matches
    record = records.get(rid)
    if not record:
        return None, f"The release lacks the expected {label} record.", matches
    if record["state"] != "available":
        return None, f"The {label} figure could not be verified.", []
    period = {"kind": "quarter", "label": label, "start": f"{year}-07-01", "end": f"{year}-09-30"}
    if record.get("period") != period:
        return None, f"The measurement period differs from {label}.", []
    if (matches != [rid] or record.get("rests_on") != [RELEASE]
            or record.get("non_gaap", False) != spec.non_gaap
            or record.get("reference") or record.get("direction") is not None or "assumptions" in record):
        return None, f"The {label} document, definition, scope or unit differs.", matches
    coordinates = {"page": spec.page, "printed_page": spec.printed_page, "location": spec.location,
                   "row": spec.row, "column": f"Three Months Ended September 30, {year}"}
    if any(record.get(k) != v for k, v in coordinates.items()):
        return None, f"The {label} table, row or column differs.", []
    try:
        value = Decimal(record["value"])
        places = 2 if spec.id == "refining-margin-per-bbl" else 0
        if (not record.get("quote") or "%" in record["display"] or core.printed_value(record["display"]) != value
                or value != value.quantize(Decimal(1).scaleb(-places))):
            raise ValueError
    except (ValueError, InvalidOperation, TypeError):
        return None, f"The {label} printed figure differs from the recorded value.", []
    return {k: record[k] for k in ("id", "value", "display", "source", "period", *coordinates)}, None, []


def compare(spec: Line, records: dict, release: dict) -> dict:
    row = {"id": spec.id, "metric": spec.metric, "unit": spec.unit, "basis": spec.basis,
           "non_gaap": spec.non_gaap, "prior": None, "current": None, "delta": None, "candidates": []}
    if release["state"] != "verified":
        return {**row, "problem": "The retained results release could not be verified."}
    problems = []
    for side, year in (("prior", 2025), ("current", 2026)):
        row[side], reason, choices = _cell(spec, records, year)
        if reason:
            problems.append(reason)
            row["candidates"].extend(choices)
    if not problems:
        with localcontext() as ctx:
            ctx.prec = core.PRECISION
            ctx.traps[Inexact] = True
            try:
                row["delta"] = core.text_of(Decimal(row["current"]["value"]) - Decimal(row["prior"]["value"]))
            except Inexact:
                problems.append("The change exceeds the supported decimal precision.")
    return {**row, "problem": " ".join(problems) or None}


def _document(company: str, sources: dict, sid: str) -> dict:
    doc = sources[sid]
    form = "news release" if sid == RELEASE else "10-Q"
    day, path = DOCUMENTS[company][sid]
    if (doc["id"] != sid or doc["form"] != form or doc["period_end"] != "2026-09-30"
            or doc["date"] != day or doc["issuer"] != DOCUMENTS[company]["issuer"]
            or doc["url"] != f"https://www.sec.gov/Archives/edgar/data/{path}"
            or not re.fullmatch("[a-f0-9]{64}", doc["sha256"])):
        raise core.CompanyRefused(500, "A company document does not match the selected issuer or quarter.")
    return {k: doc[k] for k in ("id", "title", "date", "date_kind", "period_end", "url",
                                "state", "sha256", "retrieved_at")}


def exposure(company: str, research: Path, sources_root: Path) -> dict:
    entry = company_registry.company(company)
    sources, records, passages, _ = core.read(research, sources_root, entry)
    release = _document(company, sources, RELEASE)
    filing = _document(company, sources, FILING)
    notes = []
    for pid, title, page in PASSAGES[company]:
        item = passages.get(pid, {})
        available = (filing["state"] == "verified" and item.get("state") == "available"
                     and item.get("source") == FILING and item.get("id") == pid and item.get("page") == page)
        notes.append({"id": pid, "title": title, "quote": item["quote"] if available else None,
                      "printed_page": item["printed_page"] if available else None,
                      "location": item["location"] if available else None, "page": page})
    return {"view_version": VERSION, "company": company, "name": entry.name, "provider_called": False,
            "release": release, "filing": filing, "rows": [compare(s, records, release) for s in LINES[company]],
            "passages": notes}
