## Market context for selected events (private, descriptive)

`second_order/market_store.py` (CSV retrievals market-retrieval-0.1, read only; attempts
market-retrieval-attempt-0.2, with 0.1 still read), `market_package.py` (release packages market-package-0.1,
validation records market-package-validation-0.1, parser h15-release-xml-parser-0.1), `event_context.py`
(confirmations event-market-context-0.2, view event-market-context-view-0.1) and `market_retrieval.py` (plan
market-retrieval-plan-0.2, page event-market-context-page-0.2, list event-market-context-list-0.2, result
market-retrieval-result-0.2). Records live under `data/market-context/` (git-ignored); the case library and its
bundle are only read.

- Supported events: Event inbox entries of `fed-monetary`, `bls-empsit` and `bls-cpi` (current or retained), and
  verified captures whose source URL is an https `www.federalreserve.gov/newsevents/pressreleases/monetaryYYYYMMDDx.htm`
  or a `www.bls.gov/news.release/` Employment Situation or CPI release (`empsit.nr0`, `empsit.toc`,
  `archives/empsit_MMDDYYYY`, and the same for `cpi`). Energy and trade entries, and other captures, are outside
  this slice, with that reason; nothing is planned or shown for them.
- Context date (convention new-york-calendar-date-1): a capture's is the New York date of its supplied time and
  offset (`published_at_as_supplied`), unchanged and unconfirmed. An Inbox entry has none until the user confirms a
  date and the convention (`POST /api/market-context/inbox/<item>/confirm` with `{"context_date", "convention",
  "version"}`). The suggestion is the New York date of the feed's `instant_utc`, or nothing when the timestamp states
  no instant. Refused: a malformed or unreal date, a date after today's New York date, another convention, an
  unsupported source (422); a version other than the next one, or unreadable saved versions (409). A repeat of the
  current date for the same entry version writes nothing. Versions are `events/<key>/<n>.json`, created
  exclusively and read-only, each keeping the entry's metadata and content fingerprint so it reopens after the entry
  leaves the inbox; a confirmation applies only while the entry's content fingerprint is unchanged.
- Window: 14 calendar days either side of the context date. Sessions: the SIFMA calendar (market_calendar) with
  the versioned calendar exceptions.
- Retrievals: the committed bundle's downloads, read in place; earlier private CSV retrievals
  (`retrievals/<id>/source.csv` and `retrieval.json`), read and never written now; and kept release packages whose
  current validation accepted them (`packages/<id>/`). A CSV is verified on every read: the address must be exactly
  `market_context.export_url` of its range; an HTTP 200 text/csv reply whose request, receipt and server Date agree
  within 300 seconds; the size and SHA-256; `parse_h15_csv`; rows inside the requested range and not after the
  request's New York date. A package is verified as described under Release packages. A failing one is reported and
  unused. A CSV states a value, ND or no row for every date from its requested start to its last returned date, and
  nothing after it. A package states the dates both series cover (the later first observation to the earlier last
  one), and nothing from there to the day before its request.
- Statuses per date and series: the statements of every retrieval that states the date are combined only when
  identical (else `conflict`, with every version listed); an agreed statement is classified as
  `market_calendar.reconcile` does (`session_value`, `session_missing`, `session_absent`, `issuer_no_observation`,
  `calendar_holiday`, `issuer_observation_on_calendar_holiday`, `unreconciled_value_on_calendar_holiday`), with
  `weekend` named apart; a session no retrieval states is `future` (on or after today's New York date),
  `after_retrieval` (inside a retrieval's requested range after its last returned date) or `not_held`.
- Descriptive changes (endpoint-rule-1): from the last expected session before the context date to the first and
  the fifth expected sessions after it, per series: (end - start) x 100 basis points with Decimal arithmetic on the
  published text. Unavailable, with the reason, unless both endpoints are `session_value`.
- Plan: expected sessions in the events' windows before today, minus those any verified retrieval states; at most
  one request, for the release package (`request`: the fixed address, `download: "full_release_package"`, the
  number of missing sessions and the first and last). The plan's source says the download is the whole release
  (every series, full history), not two series or a date range. Its SHA-256 covers the plan version, source, events
  and context dates, missing sessions and address, so an approval of a 0.1 plan (the two-series CSV) never matches.
  The page and plan list kept packages that are not used (`packages_not_used`: not yet validated, or refused).
  `GET /api/market-context/plan?event=…` previews several saved events together.
- Dispatch (`POST /api/market-context/retrievals` with `{"plan_sha256", "events", "attempt"}`): only with a fetcher
  chosen at startup (`serve --enable-market-retrieval`, `ReleaseFetcher`); under the store's non-blocking
  cross-process lock (busy: 409); the plan recomputed from local data and required to match (else 409, nothing
  sent); a non-empty plan; the attempt number exactly the next one. `attempts/<plan>/<n>.started.json` is written
  exclusively before the request and `<n>.outcome.json` after (`saved`, `retained_not_accepted`, `refused_reply`,
  `no_reply` or `not_saved`); a start without an outcome is shown as unrecorded. The request: GET of the fixed
  address only, `Accept: */*`, `Accept-Encoding: identity`, the app's User-Agent, no cookie (refused before sending
  if one would be sent), no redirect, no retry, connect 10 s, read 60 s, a 600-second deadline, at most 200 MB
  (declared or streamed), raw bytes streamed to `packages/.staging-<hex>/package.zip`. Refused without keeping
  anything: a redirect, a non-200 (at most 4 KiB of its body kept as an untrusted excerpt, marked complete or not),
  any content encoding other than identity (never decoded), a type other than `application/zip` or
  `application/x-zip-compressed`, a short body, the deadline, or an archive that fails a safeguard. Set-Cookie
  values are never stored: only their presence and count. A kept package is validated at once: `saved` when
  accepted, `retained_not_accepted` (kept, listed, never used) when refused.
- Reads (`GET /api/market-context`, `/api/market-context/<inbox|capture>/<id>`, the plan) never contact the Board,
  write, lock or create a folder.
- Source: the Board's H.15 release package, `https://www.federalreserve.gov/releases/h15/data/FRB_h15_xml.zip`,
  which replaces the Data Download Program's two-series package (`DDP_PACKAGE`) for new requests: the Board
  announced (checked 2026-10-09) that "Build Your Package" is to be removed the week of 9 November 2026 and the
  program later retired, and directs users to the XML file on each release page. The plan states this; no other
  source is substituted, and a failing address is shown as a failed attempt.
- Release packages (`market_package`): `packages/<id>/` holds `package.zip` exactly as received and
  `acquisition.json` (written once, read-only: source, address, request and receipt times, HTTP status and
  version, response headers without Set-Cookie values, size, SHA-256, the archive inventory, the DOCTYPE/ENTITY
  byte-pattern findings, the client and approval, `validation_status: "acquired_unvalidated"`), and one
  `validation-<parser version>.json` per parser version (created exclusively). The ID is
  `p<request time, UTC, microseconds>Z-<first 12 hex of the SHA-256>`.
  - Archive safeguards, on the actual bytes and without extracting to disk: 1 to 50 entries; unique names; no
    absolute path, drive, backslash, `..` or control character; no symbolic link; no encryption flag; stored or
    deflated only; at most 512 MB per entry (declared and actual) and 1 GB in all decompressed; at most 200:1; every
    CRC. Byte patterns `<!DOCTYPE` and `<!ENTITY` are recorded per entry (offset, at most 200 bytes of untrusted
    context, at most 20 excerpts, the rest counted), never acted on.
  - Parsing: only `H15_data.xml`, streamed through expat with DOCTYPE, entity, notation and unparsed-entity
    declarations refused by handler, parameter entities never parsed and external entity references refused;
    depth, text and observation counts are bounded. Required: an SDMX `MessageGroup` whose header ID is `H15`; each
    of `RIFLGFCY02_N.B` and `RIFLGFCY10_N.B` exactly once, in the `H15` dataset (namespace
    `…/compact/H15_H15`), with exactly the attributes CURRENCY `NA`, FREQ `9`, INSTRUMENT `TCMNOM`, MATURITY `Y2` or
    `Y10`, SERIES_NAME, UNIT `Percent:_Per_Year`, UNIT_MULT `1`, the short description `<n>-year Treasury constant
    maturity` and the CSV header's long description (whitespace aside); observations with exactly OBS_STATUS,
    OBS_VALUE and TIME_PERIOD, real ISO dates, weekdays only, strictly increasing; status `A` with a plain decimal
    (kept as text) or `ND` with `-9999` (stated as `ND`); no observation after the request's New York date; a
    common date range. Anything else refuses the data, with the blocker recorded. FREQ `9` is checked as a code; its
    label lives in the DOCTYPE-bearing structure entries, which are not parsed, so the business-day frequency is
    checked from the observations. A weekday absent inside a series' range is no row (`missing_weekdays` counts
    them).
  - Validation record (market-package-validation-0.1): versions, package ID and SHA-256, time, the parser and its
    protections, status `accepted` or `refused` with the blocker; for accepted, the archive inventory and findings,
    the data entry's size, CRC and SHA-256, the header (ID, name, prepared time), each series' attributes,
    descriptions, first and last dates and counts, the common coverage, the rows and their SHA-256. Verified on
    every read against the package's SHA-256 and the current parser version, with every row, count and the
    coverage recomputed; a record for other bytes, another package or parser version, or with any difference, is
    not used. A package without a current record is `acquired_unvalidated` and not used.
  - `python -m second_order market-packages validate` validates each kept package without a current record, under
    the write lock, and fetches nothing; `market-packages list` reads only. GET routes never validate.
