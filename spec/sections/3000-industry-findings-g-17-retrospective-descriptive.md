## Industry findings (G.17, retrospective, descriptive)

`second_order/g17_evidence.py` (g17-extract-0.1), `g17_rules.py` (g17-rules-0.1),
`g17_text.py` and `g17_insights.py`, served by `g17_api.py`. Separate from the Treasury
findings; not research evidence, not a measure of forecasting performance. No model,
provider or network is involved.
- Evidence: only files named by the outcome records of acquisitions g17-release-tables-01
  (release.html) and g17-industry-tables-01 (table1.htm): complete HTTP 200 responses with
  complete-response hashes, the file still at its recorded SHA-256, at most 2 MiB, under
  its release folder and archive address. Table 2, inspection reports and notes are not
  read. Rows and columns are resolved through the tables' id/headers attributes: a row's
  path is its section and ancestor rows (its indent class must agree), a value's column the
  header cells it names. Refused: no G.17 identity; a release date other than the folder's;
  a last update other than the release date; another heading, title or unit than "Table 1
  Industrial Production: Market and Industry Group Summary" / "Percent change, seasonally
  adjusted" (summary: "Seasonally adjusted"); monthly columns other than six consecutive
  months marked [r] with the last [p]; a repeated path or id; a value cell not naming its
  row; a value other than a one-decimal rate or blank (a blank stays missing); Table 1's
  Total IP, Manufacturing, Mining or Utilities differing from the release summary in any
  month, or months and markers differing; a page holding a marked section html_markup
  does not read. An extract's ID covers its content and source hashes, not retrieval
  times.
- Comparisons (exact decimals on printed rates; a printed 0.0 has no resolvable
  direction; blank = missing): within one release and reference month, Manufacturing,
  Mining (21) and Utilities (2211,2) against Total IP, and each NAICS-coded child of
  Durable or Nondurable manufacturing (under Manufacturing (NAICS), 31-33) against that
  parent: opposing, same, no_direction (which side printed 0.0) or unavailable, with the
  gap (row minus parent) in percentage points. Across two releases (earlier first): Total
  IP and every INDUSTRY GROUP row matched by path and code, each shared reference month:
  reversal (both directions known and opposite), to_printed_zero, from_printed_zero,
  same_direction, unchanged (equal printed values) or unavailable, with the revision in
  percentage points. Broad Manufacturing and Manufacturing (NAICS) are different rows;
  market groups, Table 2 aggregates, index levels, weights and contributions are not used.
- Records (write-once, data/insights/g17/): extracts/<extract id>; releases/<id> with id =
  SHA-256(result version, definitions SHA-256, extract id); revisions/<id> with id =
  SHA-256(version, definitions, earlier and later extract ids) for consecutive selected
  releases; checks/<id> with the selection and the records it maps to, id excluding the
  time. Every input is validated before anything is written; a repeat writes nothing, a
  changed selection reuses unchanged results, and a new release adds an extract, a release
  result and a revision pair without touching others. Reads verify every record against
  its ID and recompute the comparisons in memory; a mismatch is refused, and results under
  other definitions stay on disk but are shown only after a new explicit check.
- Output (g17-text-0.1): divergence cards from the latest selected release printing each
  month, opposing only, ordered by month (latest first), absolute gap, then path, at most
  six with totals; revision cards are strict reversals between consecutive releases,
  ordered by absolute revision, month, path; changes to or from a printed 0.0 are listed
  apart; parents printed 0.0 are listed as having no directional comparison. Each card
  states the observations (rates, path, code, column, release date as published, Table 1
  address and hash), what it adds, an interpretation labelled as not observed, and
  card-specific limitations. Library cases are linked when their source address is the
  release's (no title matching). No time zone is attributed to release dates.
- Routes: GET /api/insights/g17 and /api/insights/g17/tables read and verify only; POST
  /api/insights/g17/checks with {"check_retained_g17": true} and optionally "releases",
  from this origin with the insights header; 201 when a check record was written, 200
  otherwise; no retained release is a 409, an invalid one a 409 with its reason.
- Verified with SYNTHETIC pages shaped like the Board's, and once against the three
  retained real releases in a private local acceptance run (not committed).
- Manufacturing breadth (`g17_breadth.py`, g17-breadth-0.1; `g17_breadth_text.py`):
  universe = the 11 coded rows directly under Durable manufacturing and the 8 under
  Nondurable manufacturing, a fixed list of path and NAICS code; a release whose rows
  differ (missing, extra, moved or recoded) has breadth "unavailable" with the difference,
  and its industry findings stand. Per release and month: positive, negative, printed-zero
  (0.0 or -0.0) and missing counts, overall and by group, expected 19, members, and the
  Manufacturing (NAICS) printed rate. Shares (count / 19, printed zeros in the
  denominator) and states (majority_up or majority_down when count x 2 > 19, else
  no_majority) exist only when nothing is missing; otherwise the state is incomplete and
  the month enters no finding. Findings: aggregate_vs_breadth (complete; aggregate printed
  up or down; more than half printed the other way); breadth_shift (consecutive complete
  months of one release with different states); breadth_revision (the same complete month
  in consecutive releases with a different state or aggregate_vs_breadth condition). Every
  revised month records count changes, strict reversals, changes to or from a printed 0.0
  and coverage changes, and flags unchanged counts with switched members. Cards: one
  aggregate_vs_breadth card per month from the latest selected release printing it, shifts
  from the latest selected release only, revisions for every consecutive pair; ordered by
  kind then month; at most six with totals. Records (write-once): breadth/releases/<id>
  (id = SHA-256 of version, breadth definitions and extract ID), breadth/revisions/<id>
  (both extract IDs) and breadth/checks/<id> naming the G.17 check; the G.17 check reply
  reports breadth work created and reused; reads verify by recomputation; other breadth
  definitions are kept and shown only after a new explicit check. Unweighted counts, not
  contributions, weights or the whole economy.
