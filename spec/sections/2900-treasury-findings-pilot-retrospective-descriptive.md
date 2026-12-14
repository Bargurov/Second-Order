## Treasury findings pilot (retrospective, descriptive)

`second_order/insight_evidence.py`, `insight_events.py`, `insight_rules.py`,
`insight_text.py` and `insights.py`, served by `insight_api.py`. A retrospective,
single-market pilot: not cross-sector discovery, not research evidence, not a measure of
forecasting performance. No model, provider or network is involved; every number comes
from code and every sentence from a fixed template.
- Evidence (insight-evidence-0.1): the newest accepted kept H.15 release package, read
  through market_package's protected parser and member checks (no DTD, entity or external
  resource); the structure entries, which begin with a DOCTYPE, are never opened. Seven series, each required with its exact attributes
  (FREQ 9, Percent:_Per_Year, UNIT_MULT 1): nominal constant maturity RIFLGFCM03_N.B,
  RIFLGFCY02_N.B, RIFLGFCY05_N.B, RIFLGFCY10_N.B; inflation-indexed RIFLGFCY05_XII_N.B,
  RIFLGFCY10_XII_N.B; and the discount window primary credit rate RIFSRP_F02_N.B, read
  from its raw rows as context only. Each yield series is classified on the SIFMA
  calendar; a stated gap stays missing. A package has no vintage, and shared
  Treasury/Board/FRED lineage is a dependency, never corroboration.
- Events: captures (date basis supplied), Event inbox Federal Reserve and BLS entries
  (confirmed, else the New York date of the feed timestamp as unconfirmed metadata;
  ambiguous timestamps have no date), case library cases (editorial: recorded by an
  editor, not independently verified). Records join only when publisher, canonical URL
  (https, lowercase host, no query or fragment) and date agree, keeping every originating
  record; disagreeing dates are a date_conflict, recurring titles never merge. Supported
  families: Federal Reserve monetary policy, BLS Employment Situation, BLS CPI; others are
  listed as outside the pilot. An occasion is one New York date; co-dated releases share
  one measurement.
- Measurement (insight-rules-0.1): the grid is the union of the six yield grids. B1 and
  B6 are the last and sixth grid dates before the event date, A1 and A5 the first and
  fifth after it. W1 = B1 to A1 and W5 = B1 to A5 include the event date's own session
  when it is a grid date (span 2 for W1, else 1), so they never isolate an announcement;
  PRE = B6 to B1. Measures: the four nominal and two real yields, 5- and 10-year
  breakevens (nominal minus inflation-indexed) and the 2s10s slope (10-year minus
  2-year); W1 and W5 for all nine, PRE for the 2-year and 3-month yields. Changes are
  exact decimal bp; a missing endpoint leaves a change unavailable, with no interpolation
  or shifted date. Reference windows have the measured window's span and end at grid
  indexes m-249 to m (m = its start); rank = (smaller + 1/2 x equal absolute changes) /
  eligible windows, with at least 200 eligible.
- Rules (exploratory, designed after inspecting this dataset): R1 (5y and 10y, W1 and W5)
  nominal rank below 0.5 while real and breakeven ranks are 0.8 or more with opposite
  signs; R2 (same subjects) nominal rank 0.9 or more and the component with the larger
  absolute change has the nominal sign and at least 0.75 of the two components' combined
  absolute change, both components shown in bp (a zero nominal change or zero components is
  never met: no share is defined); R3 (W1, W5) 2s10s rank 0.9 or more; R4 (2-year, 3-month) PRE rank 0.9 or more
  with W5 below 0.5, or the reverse. Twelve checks per occasion, each met, not met or not
  evaluable.
- Comparison sessions (insight-comparison-0.1): 200 grid dates from 2005-01-03 to
  2025-12-31 ordered by SHA-256 of the recorded seed and date, excluding any whose B6..A5
  span contains an occasion's date; each check's met/evaluable counts there describe how
  common the pattern is, never a p-value or chance probability.
- Records (write-once, data/insights/): results/<id>.json, id = SHA-256 of the result
  version, definitions SHA-256, occasion date and the SHA-256 of the exact observations
  read (yields from the earliest reference start to A5, discount-rate rows of B6..A5),
  keeping the package it was first computed from; comparisons/<id>.json; checks/<id>.json
  with the package read, each event with its records, date and basis, and each occasion's
  result, its ID excluding the check time so an unchanged repeat writes nothing. Event
  membership, order, packages and timestamps never invalidate a result; a newer package is
  used only by the next explicit check. Reads verify check and comparison records against
  their IDs and recompute each result's evaluation and policy context from its stored
  inputs, refusing (never showing) any that differs or was computed under other
  definitions; comparison counts are bound only through their identity.
- Routes: GET /api/insights, /api/insights/occasions/<date>,
  /api/insights/events/(inbox|capture)/<id> read only; POST /api/insights/checks with
  exactly {"check_retained_evidence": true}, from this origin with the insights header,
  returns 201 when it wrote a check record and 200 otherwise; no kept package is a 409.
- Output: each finding shows its observations with series IDs and dates, the comparison,
  what it adds beyond the headline and the 2-year/10-year context, an inference labelled
  as not observed, alternatives, and what would strengthen or weaken it. A zero-finding
  occasion is stated with its numbers; unsupported, undated and unmeasurable entries are
  listed with their reasons.
- Verified with SYNTHETIC packages and temporary folders, and once against the retained
  real package in a bounded local retrospective exercise (private, not committed).
