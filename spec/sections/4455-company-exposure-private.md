## Company exposure (private)

`/companies/exposure` reads `GET /api/companies/exposure` for an administrator. The optional `company` query
selects `valero` (default) or `fcx`. An unknown issuer gets a 404. The response version is `issuer-exposure-1`.
Each read checks the selected company's retained documents through `company_core.read`. It uses the same
research directory and private files as the company page. The route never contacts a provider, retrieves prices,
writes a call or changes a research score.

The Q3 2026 results exhibit supplies July–September 2025 and July–September 2026. This is a retrospective
comparison. The comparative column cannot establish what the owner knew before publication. Each document
shows its date and date basis, retrieval timestamp, SEC address and expected SHA-256. The later Form 10-Q can
supply management commentary independently. Its figures never replace a release column.

- Valero compares the entire refining segment's non-GAAP margin per barrel, throughput per day and reported
  operating income. National weekly fuel data have different geography and timing. Links to the fuel balance
  and distillate mechanism provide context only. This version binds no week or event to an issuer.
- FCX compares consolidated copper production, sales excluding purchases, and consolidated operating income.
  The financial result includes other operations. Mine-level commentary and an outlook cannot establish the
  cause of a consolidated move.

`second_order/issuer_engine.py` fixes the issuer, accession, document, date and three row definitions per
issuer. Each period must have exactly one published candidate in the release for its metric, basis, unit and
quarter. The mapped record must match the full dates, classification, table, page, row, column, sign and
precision. An ambiguous group lists candidate IDs without selecting one. A missing or invalid side leaves
a verified counterpart visible. A change requires both sides and uses decimal subtraction in the original
unit. The browser checks the period, source, scope and arithmetic again before displaying the comparison.
Expanding a line reveals both source cells and a question for the reader. Only the reader evaluates the claim.
