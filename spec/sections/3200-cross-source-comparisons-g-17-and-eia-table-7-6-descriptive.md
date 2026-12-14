## Cross-source comparisons (G.17 and EIA Table 7.6, descriptive)

`second_order/g17_columns.py` (g17-columns-0.1), `crosssource_rules.py`
(cross-source-rules-0.1), `crosssource_text.py` and `crosssource_insights.py`, served by
`crosssource_api.py`. Descriptive comparisons, not transmission findings or research
evidence. No model, provider or network is involved.
- G.17 evidence: the same retained Table 1 pages and validation as the industry findings
  (acquisition record and SHA-256, identity, dates, title, unit, id/headers structure),
  then two rows by path and NAICS code (Manufacturing (NAICS) 31-33; Utilities / Electric
  2211) and two columns resolved through the header cells each value names: "Fourth quarter
  to fourth quarter" with one four-digit year, and the 12-month column, whose heading must
  be the release's latest monthly column against a year earlier. Values are one-decimal
  rates or blanks (missing); anything else refuses the release. Its own extract ID; the
  g17-extract-0.1 records and IDs are untouched.
- EIA evidence: the retained Table 7.6 CSV as in Electricity by sector (identities, units,
  monthly rows apart from annual totals, decimals or "Not Available"; definitions bound to
  the PDF), reading the five sales series for each fourth quarter and 12-month period.
- Rules: periods are the fourth quarters of 2023-2025 against the previous fourth quarter
  and each 12-month period a retained release prints. EIA: October-December totals (all
  three months in both years) or the month against the same month a year earlier; change in
  million kWh, percentage truncated toward zero to two decimals; "not_covered" outside the
  file's range, "unavailable" for a missing value or a prior total of zero or less. G.17:
  the latest retained release printing a fourth quarter (every release's value listed), or
  the release whose 12-month column is exactly that month (with its marker); no month is
  substituted. Signs (industrial comparison only): same_sign, opposite_signs or no_direction
  (an exact zero EIA change or a printed 0.0); no threshold; not the ±1% categories. No
  growth rates are subtracted or combined. The customer breakdown decomposes EIA total
  retail sales (four classes and the rounding residual) when every month reconciles within
  0.0025 million kWh; it is not a decomposition of G.17 output.
- Record (write-once, data/insights/cross-source/results/<id>): id = SHA-256 of the
  result, columns, extract and rules versions (including electricity-rules), definitions,
  scope, the EIA extract ID and every G.17 columns extract ID. Reused when it verifies,
  never overwritten; reads recompute and compare; other versions or sources are kept and
  not shown.
- Output (cross-source-text-0.1): coverage (EIA range, retrieval, unassigned edition, the
  G.17 releases), two tables with each value's release, marker and source, sign-only labels,
  measures, the differences that keep them from being the same measurement, possibilities
  labelled as not established, links to the G.17 and electricity parts, and limits
  (vintages differ; source dependence unresolved, so agreement is not corroboration; observed
  periods only; no cause).
- Routes: GET /api/insights/cross-source reads and verifies only; POST
  /api/insights/cross-source/checks with exactly {"check_cross_source": true}, from this
  origin with the insights header; 201 when written, 200 when reused; unaccepted sources and
  a stored result that does not verify are 409s.
- Verified with SYNTHETIC pages and files, and once against the retained real material in a
  private local acceptance run (not committed).
