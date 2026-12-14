## Electricity by sector (EIA Table 7.6, retrospective, descriptive)

`second_order/electricity_evidence.py` (eia-t76-extract-0.1), `electricity_rules.py`
(electricity-rules-0.1), `electricity_text.py` and `electricity_insights.py`, served by
`electricity_api.py`. Separate from the Treasury and G.17 findings; not research evidence,
not a forecast, not a recommendation. No model, provider or network is involved.
- Evidence: only files named by the outcome records of acquisitions eia-mer-table76-01
  (table76/T07.06.csv, at most 8 MiB; table76/sec7_19.pdf, at most 4 MiB; both with a
  passed format check) and eia-mer-inspection-01 (inspection/landing.html, context only):
  complete HTTP 200 responses from the expected addresses with complete-response hashes,
  each file still at its recorded SHA-256. The CSV is the only source of values: exactly
  the columns MSN, YYYYMM, Value, Column_Order, Description, Unit; exactly the eight
  published series (ESRCPUS, ESCCPUS, ESICPUS, ESACPUS, ESTCPUS, ELDUPUS, ELTCPUS,
  ESVHPUS) with their column order, description and unit (Million Kilowatthours); one row
  per series and YYYYMM; MM 01-12 monthly, 13 annual (kept apart, never a month); values a
  plain decimal or "Not Available" (missing). Anything else is refused. The definitions
  (title, unit, column footnotes a-j, markers, notes, printed edition) were transcribed
  from the PDF's page image and are bound to its SHA-256; another PDF is refused. The
  landing page's release-date statements are read from its bytes. Inspection reports are
  not read. The CSV's edition is never assigned; the extract ID covers its content and
  source hashes, not retrieval times.
- Rules (exact decimals): each month from 2025-07 to 2026-06 against the same month a year
  earlier, and 2026-01..06 against 2025-01..06 (each sector summed first, rates never
  averaged). Analyzed: residential, commercial, industrial retail sales; context:
  transportation (railways only) and total retail sales; excluded: direct use, total end
  use, electric vehicle use. Change in million kWh and percent of the prior; up when change
  x 100 >= prior, down when <= -prior (inclusive), otherwise little_changed; unavailable on
  a missing value or a prior of zero or less. Percentages are kept to two decimals
  truncated toward zero. A monthly finding needs an analyzed sector up and another down;
  one per month. Reconciliation: the four sales sectors against total retail sales,
  within_rounding when |residual| <= 0.0025 million kWh (five values each published to
  0.001), else beyond_rounding (shown, never forced); contributions to the change in the
  total (four sectors and the rounding residual) only when every month involved reconciles.
  The 1% band is a fixed product filter, not significance, calibration or materiality.
- Record (write-once, data/insights/electricity/results/<id>): id = SHA-256 of the result
  version, extract version, rules version, definitions SHA-256, scope and extract ID; it
  holds the definitions, the extract with provenance, the result and its computation time.
  An existing record is reused when it verifies and never overwritten; a concurrent action
  creates it once. A read validates the sources and recomputes the record in memory and
  shows it only when the stored record equals it apart from its time; other versions,
  scopes or sources are kept and not shown; changed or missing sources show a problem.
- Output (electricity-text-0.1): coverage (months compared, file range, retrieval time;
  the last month is never called current), sources with separate provenance and edition
  notes, twelve months with each comparison and class, one card per diverging month (latest
  first) and one for January-June when it diverges, each with observations, what it adds
  to the total, an interpretation labelled as not observed, contributions, a day-count note
  and six disclosures (retail sales not total consumption; not weather- or
  calendar-adjusted; no price normalization or output inference; preliminary status not
  marked; a single acquisition, not a revision history; no cause established), the
  January-June table, the reconciliation and the method with the footnotes.
- Routes: GET /api/insights/electricity reads and verifies only; POST
  /api/insights/electricity/checks with exactly {"check_retained_electricity": true}, from
  this origin with the insights header; 201 when the result was written, 200 when reused;
  unaccepted sources a 409 with the reason; a stored result that does not verify a 409.
- Verified with SYNTHETIC files shaped like the retained ones, and once against the
  retained real files in a private local acceptance run (not committed).
