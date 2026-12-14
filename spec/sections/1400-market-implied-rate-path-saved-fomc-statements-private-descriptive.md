## Market-implied rate path (saved FOMC statements, private, descriptive)

`second_order/rate_workbook.py`, `rate_context.py` and `rate_context_api.py`; a panel on `/events/capture/:id` and
`/events/capture/:id/research`. Context for a saved Federal Reserve monetary-policy press release from the Atlanta Fed
Market Probability Tracker's historical workbook (estimated from CME 3-month SOFR options): a separate event record,
never part of a model request, never frozen, evaluated or scored.

- Source (rate-source-acquisition-0.1, rate-source-validation-0.1): `python -m second_order rate-context retain
  --workbook --sha256 --obtained-on --method` keeps a workbook the operator already holds and never downloads one. The
  file must match the named SHA-256 and pass the reader; `data/rate-context/sources/mpt-<16 hex>/` then holds its exact
  bytes, the acquisition record (HTTP status, headers, server time and publication time recorded as unknown; the date
  obtained and the method as the operator states them, the date not before the last observation) and the validation
  record (license paragraphs, the dictionary's description and definitions, header, row count, every observation
  date), staged and renamed into place, read-only. Retaining the same file with another statement is refused.
- Reader (mpt-workbook-parser-0.1): the H.15 package's archive safeguards and protected expat parsing (no DTD, entity
  or external reference). Sheets exactly LICENSE, DICTIONARY, DATA; the 1900 date system. The LICENSE text box's
  paragraphs (runs joined at the drawing's paragraph boundaries) must include the Atlanta Fed's use statement. The
  dictionary's description and the definitions of date, reference_start, target_range, field, value, Rate: mean, Rate:
  25th percentile, Rate: 75th percentile, Prob: cut and Prob: hike must equal the pinned wording; a name defined twice
  must agree. DATA starts with exactly the header; every row has a YYYY-MM-DD observation date, a whole date serial in a
  built-in date format, a target range "<n>bps - <m>bps" with n ≤ m, a statistic name and a plain decimal (no exponent,
  "+", NaN or infinity); no observation, reference start and statistic repeats. Any failure refuses the workbook.
- Context (rate-path-context-0.1): `rate-context prepare --capture <id> [--source <id>]` writes
  `data/rate-context/events/capture-<id>/<n>.json`, created once and read-only, only for a capture whose official link
  is a Federal Reserve monetary-policy press release. It binds the capture (request and source SHA-256, event fields,
  supplied publication time and its New York date), its recorded Inbox origin (link SHA-256, entry, version) or that it
  has none, and the source (workbook and validation-record SHA-256, parser version). Rule
  latest-observation-before-publication-date-1: the latest observation strictly before the publication's New York date,
  never one dated that day (the workbook's dates carry no time of day), and only when the workbook also holds an
  observation on or after it; otherwise no_coverage (none_before or none_on_or_after). The windows are the first four
  the workbook lists for that observation, by start date and labelled as it labels them, each with its Rate: mean, 25th
  and 75th percentile rows (row numbers and exact text); a statistic not listed stays null and no later window moves up.
  The observation's rows must state one target range, and the 25th percentile may not exceed the 75th. Cut and hike
  probabilities are never kept. Preparing again re-derives from the workbook: an identical result writes nothing, a
  difference under the same workbook is refused, and another workbook makes the next version.
- View (rate-path-view-0.1): `GET /api/rate-context/capture/{id}` (also `rate-context show`) never fetches, prepares or
  writes. States: unsupported, not_prepared, unreadable (with the problem; no value shown), no_coverage and available.
  Every read checks the workbook's bytes against their SHA-256, the acquisition and validation records, the capture and
  origin bindings, the selection against the recorded observation dates and every value's form; it does not parse the
  workbook again (preparing again does). Percent is the exact two-place decimal shift of basis points, never rounded.
  Meeting-specific pricing is always unavailable. The limits say that window dates are not meeting dates, average SOFR
  is not the target range, no decision probability or surprise measure is derived, and the workbook was obtained after
  the event without a time of day, publication time or vintage. The panel stays apart from Market context's Treasury
  yields; on the research page it says the analysis's request did not carry it and when it was prepared relative to
  the send. The client refuses a reply whose percents, selection, window order or count, provenance or meeting state
  break these rules.
- Verification: synthetic workbooks (tests/rate_fakes.py) in tests and the browser check. The retained workbook and
  derived records stay under data/, ignored by git; the workbook's license permits personal and educational use only.
