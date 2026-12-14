# Valero Energy (VLO): company research, stage 2 (research package)

Status: **research package, 2026-11-16, for the owner's review.** It follows the design approved with corrections on
2026-11-16 (`docs/superpowers/specs/2026-11-16-refiner-company-page-design.md` (private; not in the public repository)).

- **Who wrote it:** the assistant (Claude).
- **Review:** **all interpretation is an AI draft, awaiting the owner's review.** Figures are quoted from SEC copies of
  Valero's filings and checked by a script; the reading of them is not checked by anyone yet.
- **What it is not:** a page, a valuation, a target price or advice. The page, and the shared company code it would
  need, wait for the owner's review of this package (decision D6).

## Purpose

The question: *what changed in Valero's refining margin, operating income and cash flow in 2026, and what did the
company say were the drivers of those changes?* The package keeps three measures apart: the market reference margins
Valero publishes, the refining margin it reports, and this project's computed crack, which is not what Valero earned.
Until 2026-11-21 the question read "how did the 2026 jump in fuel margins reach Valero's refining margin, operating
income and cash"; the owner reworded it.

| Part | File |
| --- | --- |
| The source package: five SEC documents, how they were obtained, dates and hashes | `sources.md`, `sources.json`, `acquisition/` |
| Every figure: published, computed, cross-checks | `facts.json` |
| The business: segments, refineries and capacity, Benicia, Houston | `business.md` (AI draft) |
| What changed: quarter, nine months and year kept apart; the summary draft | `comparison.md` (AI draft) |
| From markets to cash: the three measures, the drivers, the three bridges, uses of cash, limits | `mechanisms.md` (AI draft) |
| The preliminary read against the retained documents | `preliminary-check.md` |
| Missing information and questions | `gaps.md` (AI draft) |
| How the records were made, and the extractors' notes | `extraction-notes.md`, `extraction-notes-*.md` |
| The checker and the page texts | `tools/check_facts.py`, `tools/source_text.py` |

## How the numbers are kept honest

- **`facts.json` holds every number.** Each has a unit, a period with its dates, a basis and a kind, as in FCX's
  package:
  - a **published** record quotes its document verbatim, with page, section, row and column;
  - a **computed** record is a formula over record ids.
- **Basis** keeps the measures apart:
  - consolidated;
  - attributable to stockholders;
  - noncontrolling interests;
  - a consolidated company definition;
  - a segment, a region or a refinery;
  - DGD;
  - **market_reference**, the company's published market indicators. These carry `"reference": true`.
- **`tools/check_facts.py`** is FCX's checker, copied and extended. It confirms:
  - each retained file's SHA-256, and each 8-K cover's;
  - that every quote occurs on its stated page, and that every printed figure reads as its value;
  - that every computed figure recomputes. Days are derived from the period, never typed;
  - that no calculation mixes bases, periods or units without saying so;
  - that **no formula takes a company market reference together with a company result**;
  - that no record names the fuels page's crack;
  - that a record carries the non-GAAP flag exactly when its measure is one the documents list as non-GAAP, also per
    unit, as a change or as a ratio (`extraction-notes.md`);
  - that every pair of records stating the same figure agrees in value, unit, non-GAAP classification and company
    market reference, and that each published per-barrel figure is consistent with its printed, rounded inputs;
  - that every id cited in these documents exists.
- **Current size:**
  - 3,972 published records: 1,059 from the Q3 release, 1,137 from the 10-Q, 738 from the 10-K, 1,028 from the
    full-year 2025 release and 10 from the Houston release. 378 of them are company market references;
  - 255 computed records;
  - 403 passages;
  - 636 pairs of the same figure in two documents;
  - 59 per-barrel rounding checks.

Run from the repository root:

```text
python -I research/valero/tools/check_facts.py
```

Without the private retained files (`data/company-sources/valero/`), the checker skips the quote checks and says so.

## Sources in one line

All five are SEC EDGAR copies, acquired 2026-11-16:

- the 2025 Form 10-K;
- the Q3 2026 Form 10-Q;
- three releases, each exhibit 99.01 to a Form 8-K: Q3 2026 results, the Houston acquisition, and full-year 2025
  results.

Each 8-K's cover is retained beside its exhibit. Exhibit 99.02 of the Houston 8-K (slide images) was not used, so it
was not acquired. Details are in `sources.md`.

## Boundaries

- **Within the approvals.** Fourteen SEC requests, no paid call and no third-party data. The SEC contact is the
  owner's existing user-level setting, read at request time and written nowhere.
- **No shared changes.** The server, `main`, the active `data/`, FCX's package and tools, the fuels files and the EIA
  weekly task are unchanged.
  - On this branch, `AGENTS.md` rule 6 carries the one-sentence amendment the owner approved for company-published
    reference margins.
- **Three measures apart.** This project's crack appears nowhere in the package. The company's references and its
  results never meet in a formula.
