## Market context (case library, descriptive)

Manifest and view format market-context-0.1, index market-context-index-0.1, served view
market-context-view-0.2 (0.2 adds the acquisition run and the index hash), preparation
market-context-prep-0.1, committed in `content/market-context/` (marked `-text` in
`.gitattributes` so its hashed bytes survive any checkout). The cases with context are
those listed in the collection's `market_context` field. The field holds distinct IDs of
listed cases, and names the twelve macro cases; a test checks that it equals the cases
whose context verifies. Sector cases have no market context: Treasury yields do not
measure activity in those sectors, and the case page says so plainly.
- Series: the Federal Reserve Board's H.15 Treasury constant-maturity yields at 2 and 10
  years, `H15/H15/RIFLGFCY02_N.B` and `H15/H15/RIFLGFCY10_N.B` ("Market yield on U.S.
  Treasury securities at N-year constant maturity, quoted on investment basis"): unit
  `Percent:_Per_Year`, multiplier 1, business-day frequency, source U.S. Treasury. The
  Board's DDP-FRED crosswalk maps them to FRED DGS2 and DGS10, which are recorded as
  equivalents only; nothing is obtained from FRED, whose terms prohibit storing its
  content in a compilation and using it in connection with software development. The
  Board's website states that its information is in the public domain and may be copied
  and distributed without permission, citing the Board; it excepts non-Board material
  marked as copyrighted or trademarked and the Board's seals and logos, none of which
  are used, and nothing implies the Board's endorsement. There are no other assets, and
  no substitute series.
- Window: the publication instant, converted to America/New_York, gives the publication
  date. The window is that date plus or minus 14 calendar days, inclusive (29 dates). It
  is the same for every case and was fixed before any data were read.
- Sources: one Data Download Program CSV per case holding both series for exactly that
  window (the Program's direct-download address for the package of the two series,
  `Output.aspx?rel=H15&series=aa2b841a39cf82a8a04208d30ba16c2e&from=MM/DD/YYYY&to=…`),
  kept byte for byte. Parsing is strict:
  - six labelled header rows must name exactly the two series, each with its expected
    description, unit, multiplier, currency and column;
  - dates are YYYY-MM-DD and strictly increase;
  - `ND` (the source gives no value) is missing; every other value is a plain decimal,
    and the raw text is kept.
  Rows must lie inside the window and reach within 3 days of each edge.
- Acquisition runs: each staging folder is one run, downloaded together, with its own
  acquisition record and manifest. Run 1 is `manifest.json` with
  `sources/acquisition.json`; run N is `manifest-N.json` with `sources/acquisition-N.json`.
  `index.json` lists the runs in order, each with its manifest's SHA-256, and a case
  belongs to exactly one run. Runs made at different times are never merged or
  relabelled, and appending a run changes no existing file. The committed bundle has
  run 1 (2026-10-07 22:07 UTC: fomc-2025-03-19, empsit-2025-07-03, cpi-2025-07-15) and
  run 2 (22:48–22:50 UTC: the other nine).
- Acquisition record (kept byte for byte in `sources/`): a tool and one record per kept
  download with exactly case, file, url, requested_at and received_at (explicit
  offsets), http_status, content_type, response_date (HTTP Date), bytes and sha256. The
  address must be the case's expected one, the reply a 200 `text/csv`, the three times
  within five minutes of each other and in order, and the bytes those of the file. An
  optional `discarded` list records refused replies with exactly case, url, the times,
  status, type, response date, bytes, sha256 and a reason; each must name a case of the
  record and its address, and nothing from it is kept or served as data.
- Classification: the SIFMA US bond calendar and exceptions used by the research import
  (keyed by the FRED-equivalent IDs) give the expected sessions. Each date and series
  gets exactly one status: session_value, session_missing (an `ND` on a session),
  session_absent (no row), calendar_holiday, not_a_session (a weekend, with or without
  an `ND` row) or one of the calendar's documented exceptions. A value is shown only for
  session_value, or for a documented issuer observation on a holiday. Nothing is
  interpolated, filled, carried forward or moved.
- Preparation is explicit and offline; it never downloads. `prepare` starts a bundle
  with run 1; `append` adds the next run for declared cases the bundle does not hold.
  The staging folder must hold exactly one `<case>.csv` per case and an acquisition
  record with exactly one valid kept download for each. Anything missing, extra,
  mismatched or short refuses the whole run. `append` first copies the bundle byte for
  byte to a temporary folder and verifies every existing context there (a bundle from
  before the index is indexed as run 1, its manifest unchanged); it refuses cases
  already held or not declared, writes the new run beside the existing files without
  overwriting any, verifies every context again and that every existing file is
  byte-identical, and only then moves the result into place.
  - `prepare` and `append` hold one non-blocking cross-process write lock for the bundle
    from their initial read through publication. A concurrent writer is refused, never
    queued or retried. Its persistent sidecar is outside the replaced folder and is
    released by the OS on exit; reads neither acquire it nor create it. The default
    sidecar is git-ignored. Their read-only refusals are checked before the lock is
    taken and again under it, so a refused `append` to a missing path creates nothing.
  - `append` rechecks the live bundle before publication, including the index and file
    set, and refuses an external change. `prepare` without replace rechecks that its
    destination is still absent or empty, and otherwise refuses and leaves it as it is.
  - Publication (`second_order/context_publish.py`) is two renames: the bundle moves
    aside into `.market-context-previous-<UTC time, microseconds>-<8 hex>-<bundle folder
    name>` (its name records its exact owner and time; nothing is written into it), the
    new folder moves in, and the moved-aside copy is removed. Every outcome is a stated
    result, never a traceback: not moved aside (nothing published, bundle unchanged);
    not moved in (original moved back, and the error says so; if that fails too, the
    original is preserved, never deleted, and the error names it and how to restore
    it); old copy not removable (published, with a warning naming what is left).
  - The renames are not crash-atomic: between them a reader finds no bundle. Ctrl-C in
    the main thread is held until they, or the restoration, finish. A hard kill, power
    loss or crash between them leaves the bundle path missing and the original intact
    in its moved-aside folder.
  - Recovery keeps ownership, order and integrity apart. Ownership: only folders whose
    names record this bundle's exact folder name are its copies; other bundles' are
    counted as unrelated, and folders recording no owner (earlier versions) are listed
    as of unknown origin, never as its own. Order: its copies by recorded time, newest
    first; the most recent is named only when it alone has the latest time, and equal
    times stay unordered. Integrity: each copy's runs, cases, acquisition methods and
    verification are reported, and never choose a copy; a most recent copy that does
    not verify is still the one named, marked not safe to restore as it is, and older
    copies are described as earlier states, not replacements.
  - Reads (served) say only that a publication may have been interrupted, and only when
    copies recorded as this bundle's exist; they name no folder. `check` prints the
    operator's report; `append` and `prepare` refuse with it only while such copies
    exist, so other bundles' folders and folders of unknown owner never block a new
    bundle or count as its predecessor. Nothing chooses, restores, deletes or
    overwrites a folder. Working and moved-aside folders under `content/` are
    git-ignored.
  - The manifest records the source and terms, the series metadata and citations, the
    acquisition (method, tool, the record's path and SHA-256, vintage null and a vintage
    note), the calendar identity and each view's SHA-256.
  - Each view records its window, publication, expected sessions, source (file,
    SHA-256, bytes, address, requested and returned ranges, rows and the download
    record's times, status and type) and every day.
- Reading: `GET /api/case-library/{case}/market-context` runs `load_context`, which
  verifies everything again on each read. It never fetches, writes or repairs. It
  answers:
  - 404 when the case is not declared or not in the bundle;
  - 503 when there is no index;
  - 500 when the index, a run's manifest or its hash, a case listed by two runs, the
    version, source, terms, series metadata, citations, calendar exceptions, the run's
    own acquisition record, any hash or size, the download record, the source's own
    header, the window, the publication or the re-derived days disagree.
- Vintage: none is requested, and the Data Download Program offers none ("Pre-revision
  or real time data are not available"). Values are the Board's as published at
  retrieval and are labelled that way, never as a historical vintage; whether any was
  revised is not known.
- Descriptive only: no horizon change, reaction measure, attribution, verdict or score.
  Context never touches the store, Dossiers, scoring, research summaries or intake. The
  module imports only the standard library, the case library and the market calendar,
  and a test checks that the scoreboards are unchanged.
- Page: declared cases get a "Market context" section after the channels, with an entry
  in the page's contents. It contains:
  - a two-series chart: a legend, a percent axis, a calendar-date axis, the publication
    date marked as a date, and labelled marks at gaps; phones get a compact drawing;
  - a table of all 29 dates, with each status in words;
  - the provenance (including the acquisition run and any discarded replies), the
    citations and the limits, including how many expected sessions lack a value.
  Dates are formatted from their own digits, never through the browser's time zone. When
  the context cannot be served, the section gives the reason and shows no substitute
  data. Other cases say they show no market data.
