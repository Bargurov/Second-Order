"""Read the two retained MCS CSV editions in place. Annual U.S. context only."""
import csv
import hashlib
import io
from pathlib import Path

from second_order.metals_history_content import ContentRefused, canonical_sha256, load_strict
from second_order.metals_usgs import HEADER, number

# Each canonical acquisition outcome binds its local SHA-256, publisher MD5 and size,
# DOI, approval, retrieval timestamp and exact filename. No source data is copied.
APPROVAL = "copper-usgs-csv-01"
OUTCOMES = {
    2025: (2, "600fc54df399e4e60abdf9cf3715171e115a50a8b6fdda91e31abeaf862854dc"),
    2026: (1, "12474336bbeed2226b8ea83d1d26b812f5c1d5a5d977d399f87269a7f6ae248a"),
}

# Explicit allowlist of comparable physical series. Excludes prices, exchange-inclusive
# stocks, apparent consumption and reliance computed using those stocks.
SERIES = {
    "USprod_Mine_kt": "Production: Mine, recoverable",
    "USprod_Refinery-primary_kt": "Production, Refinery: Primary (from ore)",
    "USprod_Refinery-secondary_kt": "Production, Refinery: Secondary (from scrap)",
    "USprod_Post-consumer_kt": "Copper recovered from old (post-consumer) scrap",
    "Imports_Ores_kt": "Imports for consumption: Ore and concentrate",
    "Imports_Refined_kt": "Imports for consumption: Refined",
    "Exports_Ores_kt": "Exports: Ore and concentrate",
    "Exports_Refined_kt": "Exports: Refined",
    "Consump_Reported_kt": "Consumption: Reported, refined copper",
}
DETAILS = {label: series for series, label in SERIES.items()}
UNIT = "thousand metric tons"


def _source(root, edition):
    attempt, pin = OUTCOMES[edition]
    outcome = load_strict(root / "acquisitions" / APPROVAL / f"outcome-{attempt}.json")
    if canonical_sha256(outcome) != pin:
        raise ContentRefused(f"MCS {edition} acquisition record differs from its reviewed digest")
    relative = Path(outcome["retained"]).relative_to("data/sector-sources/copper")
    data = (root / relative).read_bytes()
    if not (len(data) == outcome["bytes"] == outcome["published_bytes"]
            and hashlib.sha256(data).hexdigest() == outcome["sha256"]
            and hashlib.md5(data).hexdigest() == outcome["published_md5"]):
        raise ContentRefused(f"MCS {edition} document differs from its acquisition record")
    return dict(outcome, edition=edition, outcome_sha256=pin), data


def _cell(edition, year, series, raw, notes, record, column):
    plain = number(raw)
    if plain is None and not (raw == "Less than ½ unit." or (raw == "s" and "Less than ½ unit." in notes)):
        raise ContentRefused(f"MCS {edition} record {record}: unexpected qualifier")
    if plain is not None and not plain.isdigit():
        raise ContentRefused(f"MCS {edition} record {record}: expected whole units")
    # MCS 2025 has no per-cell flags. Its final year is the edition's estimate.
    estimated = year == edition - 1 or "Estimated." in notes
    return {"edition": edition, "year": year, "series": series, "record": record, "column": column,
            "raw": raw, "value": int(plain) if plain is not None else None,
            "notes": notes, "estimated": estimated}


def _cells(edition, data):
    encoding = "utf-8-sig" if edition == 2025 else "cp1252"
    rows = csv.reader(io.StringIO(data.decode(encoding), newline=""), strict=True)
    header = next(rows, [])
    if edition == 2025:
        if header[:12] != ["DataSource", "Commodity", "Year", *SERIES]:
            raise ContentRefused("MCS 2025 header changed")
    elif header != HEADER:
        raise ContentRefused("MCS 2026 header changed")
    for index, row in enumerate(rows, 2):
        if len(row) != len(header):
            raise ContentRefused(f"MCS {edition} record {index}: wrong width")
        if edition == 2025:
            if row[:2] != ["MCS2025", "Copper"]:
                raise ContentRefused(f"MCS 2025 record {index}: wrong commodity or edition")
            for series, raw in zip(SERIES, row[3:12]):
                yield _cell(edition, int(row[2]), series, raw, "", index, series)
        elif row[:4] == ["COPPER", "Salient Statistics—United States", "Copper", "United States"] and row[5] in DETAILS:
            if row[6] != UNIT:
                raise ContentRefused(f"MCS 2026 record {index}: wrong unit")
            yield _cell(edition, int(row[7]), DETAILS[row[5]], row[8], row[9], index, "Value")


def annual_history(root: Path) -> dict:
    """Return both editions. Never fill a missing release or infer a value for qualified cells."""
    sources, observations, revisions = [], [], []
    previous = {}
    for edition in sorted(OUTCOMES):
        source, data = _source(root, edition)
        sources.append(source)
        remaining = {(year, series) for year in range(edition - 5, edition) for series in SERIES}
        for cell in _cells(edition, data):
            key = cell["year"], cell["series"]
            if key not in remaining:
                raise ContentRefused(f"MCS {edition}: duplicate or unexpected cell {key}")
            remaining.remove(key)
            old = previous.get(key)
            if old and None not in (old["value"], cell["value"]) and old["value"] != cell["value"]:
                revisions.append({"year": cell["year"], "series": cell["series"], "from": old["edition"],
                                  "to": edition, "delta": cell["value"] - old["value"]})
            previous[key] = cell
            observations.append(cell)
        if remaining:
            raise ContentRefused(f"MCS {edition}: missing cell {min(remaining)}")
    return {"version": "metals-history-mcs-annual-0.1", "scope": "U.S. copper, annual context only",
            "credit": "U.S. Geological Survey", "unit": UNIT, "series": SERIES, "sources": sources,
            "years": sorted({year for year, _ in previous}), "observations": observations, "revisions": revisions}
