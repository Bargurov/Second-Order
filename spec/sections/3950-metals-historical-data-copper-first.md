## Metals historical data (copper first)

This offline tool reads annual U.S. copper history and checks the coverage of monthly USGS documents. The owner downloads monthly documents by hand into an inbox. Only the explicit retain command writes. Reads never fetch.

### Annual reference history

Run `python -B -m second_order.metals_history_cli long-history --root data/metals-history/copper-long` for the separate [USGS Data Series 140 copper workbook](https://www.usgs.gov/media/files/copper-historical-statistics-data-series-140). The `metals-history-ds140-copper-0.1` report reads only the pinned public-domain workbook and its local receipt. The reader checks the receipt, file length, local SHA-256 and S3 ETag before opening worksheet XML. It reads years from Copper!A6:A126, U.S. primary refined output from B and world mine production from M. Each row carries the source row number. Units are metric tons of copper content.

This is a single revised annual series for 1900–2020. The worksheet gives June 27, 2023 as its modification date. USGS posted the file June 4, 2024. The embedded notes explain that domestic refining includes imported feed and that world mine production uses country-specific definitions. Some country figures for 1940–1985 may have been revised. Values may be reported, estimated or calculated. No earlier vintages, cross-series shares, monthly values or extensions into MCS releases are inferred.

Run `python -B -m second_order.metals_history_cli annual --root data/sector-sources/copper` from the checkout holding the owner's files. The JSON report (`metals-history-mcs-annual-0.1`) reads both CSVs in place. It checks the pinned acquisition outcomes from `copper-usgs-csv-01` and verifies each file against local SHA-256 and published size and MD5. Missing or changed inputs refuse the entire report.

MCS 2025 covers 2020–2024 and MCS 2026 covers 2021–2025. Each edition retains its own figures in thousand metric tons. Each cell gives its edition, year, series, one-based CSV record including the header, column, raw text, numeric value when available, notes and estimate flag. The latest year in each edition is estimated. Additional publisher estimate flags also apply. A cell below half a unit keeps the printed qualification and a null numeric value. Revisions show changes between comparable numeric cells, later edition minus earlier.

The nine U.S. series cover mine production, primary and secondary refinery production, post-consumer scrap recovery, imports and exports of ores and refined copper, and reported consumption. Prices, stocks that include exchange warehouses, apparent consumption and net import reliance stay out. Annual context never fills a monthly gap or enters CU-1 eligibility or research scores.

Outcome windows and the CU-1 method are not part of this stage; the open outcome-window question is recorded in the design's section 11.8.

### Record kinds and versions
- Committed records (`content/metals-history/`, strict JSON, UTF-8, LF, one trailing newline), loaded by `second_order/metals_history_content.py`:
  - `metals-history-sources-0.1`: publishers, their terms (statement, address, date read), the credit line, and the excluded tables and columns.
  - `metals-history-checklist-0.1`: the owner's download checklist: an approval id, an inbox folder, and ordered items (issue or listing, file name, format, original address, one primary and at most one fallback route, each route with its host and its check).
  - `metals-history-inventory-0.1`: the issue inventory of one series family: each issue's months, files and hosts with their evidence level, the printed windows (null until they are read from the documents), and whether a combined issue prints months or totals.
  - `metals-history-layout-0.1`: the table layout of one era of documents: each table's number, title and locator as printed, its owner, and each column's series id, basis and whether it is extracted.
- Registry records (`data/metals-history/`), written by `second_order/metals_history_registry.py`: `metals-history-retrieval-0.1` (one per document, approval and item) and `metals-history-acquisition-0.1` (one report per run).
- Hosts: `usgs-s3`, `usgs-apps-archive`, `web-archive`, `sciencebase`, `usgs-page`; the first, second, fourth and fifth are the USGS hosts. Formats: `pdf`, `xls`, `xlsx`, `html`.
- Loading refuses an unknown key, a missing key, a duplicate key, `NaN`, `Infinity`, a byte order mark, any CR byte, a missing or doubled trailing newline, and a file name that is not a plain name (`^[A-Za-z0-9][A-Za-z0-9._-]{0,118}\.(pdf|xls|xlsx|html)$`, so no separator, leading dot or `..`). Series ids look like `usgs-mis:cu:us:stocks:refineries`. A content refusal names the path inside the record and the rule. A route's host label must match its address: `usgs-apps-archive` is `https://apps.usgs.gov/`, `sciencebase` is `https://www.sciencebase.gov/`, `usgs-page` is `https://www.usgs.gov/` (as `usgs-s3` and `web-archive` already were); an approval id is a plain id (`^[a-z0-9]+(-[a-z0-9]+)*$`); in an `md5_s3` check the observed ETag is null or equal to the value; a combined issue with a window read says what it prints.
- Hashes of committed records (`checklist_sha256`) are taken over canonical JSON (sorted keys, no spaces), so a CRLF checkout still matches.
- Committed in this stage: the sources record, the pilot download checklist and the copper issue inventory (with the script that builds it). No file under `content/` or `tests/` holds a survey value.

### Checks and grades
Each route carries at most one check. A check records its kind, digest type, reference source and scope; the local SHA-256 is always kept beside it.
- `md5_s3` (a `usgs-s3` route): the MD5 against the ETag of a single-part S3 object, read by HEAD and recorded with its encryption header, Last-Modified and read date. An ETag with `-` is not an MD5 and is refused at load. The size must match too. Match: `s3_etag`; mismatch: refused.
- `sha1_ia` (a route the Internet Archive serves): the base32 SHA-1 against the archive's capture index. Match: `archive_capture`; mismatch: refused.
- `sha1_ia_cross` (a USGS-host route): the capture digest of the same file name at its old address. Match: `archive_capture`; mismatch: recorded with `match: false`, graded `owner_only`, and counted as a disclosed mismatch.
- `bytes_listing`: the byte count against the archive listing the owner saved. Match: `listing_size`; mismatch: refused.
- No check: `owner_only`.
- Before any check, the file's first bytes must match its format (an HTML page must hold `<html` near its start). An error page saved under a document name is refused and the inbox is left as it was.

The five grades and their texts, strongest first:
- `s3_etag`: "matches the MD5 that the USGS S3 host's ETag reports for this single-part object; a value the host reports, not a checksum USGS publishes".
- `archive_capture`: "identical to the Internet Archive's capture of the original USGS address; a match to the archive's copy".
- `twin`: "identical bytes retrieved by two distinct routes, one of them a USGS host; the routes are not independent sources".
- `listing_size`: "the size matches the archive listing the owner saved; no hash was available".
- `owner_only`: "retained on the owner's download alone; not independently authenticated".

A hash that USGS itself states (`published_hash`) is reserved and not built; none exists for these files today. No text calls a file authenticated without "not independently".

Nothing is upgraded silently. A retrieval's grade is written once and never changed. A document's grade is derived on read as the strongest of its retrievals' grades and its twin status, in the order above, and is never stored. It is always reported with the retrievals that give it and the number of recorded mismatches. Twin is address-based: two records of one document with distinct `retrieved_from` addresses, one of them on a USGS host.

### Write-once
- The registry holds `documents/<sha256>.<ext>` (the bytes, once per distinct content), `retrievals/<sha256>/<approval>-<item>.json` (one per document, approval and item, where the item is the checklist's `n`, for example `copper-mis-pilot-01-P4.json`) and `acquisitions/<approval>/retain-<stamp>.json` (one report per run).
- Every write opens a new file in exclusive mode (bytes, so no CRLF), or writes a temporary file (its name unique to the call) and renames it onto an absent name. A temporary file is deleted only if the same call created it; an earlier run's leftover is refused for that item, left in place and reported. An existing file is never overwritten, truncated, moved or deleted, and the inbox is never modified.
- A rerun whose record already exists for that document, approval and item writes nothing for it and reports it as already recorded. The report and command output give the existing record's route, grade and check even when a different route was requested. The same bytes retained under a different approval add a second record and no second document. The same bytes under a different issue are refused. A document whose retrieval records are missing is completed after its bytes are verified against its name; a retrieval record without its document is refused, never repaired silently.
- Inbox matching ignores case and accepts a browser's ` (k)` or `(k)` suffix before the extension. If two files match one item, both are left and reported.

### Commands
All run as `python -m second_order.metals_history_cli`, offline.
- `retain --checklist F --inbox DIR --root DIR --downloaded-on YYYY-MM-DD [--route N=primary|fallback] [--downloaded N=YYYY-MM-DD]`: matches the inbox to the checklist, checks and grades each file, writes the registry and prints what was retained, already recorded, refused, unmatched and missing, with the report path. Each retained or already recorded line gives the grade with what its check said (for example `owner_only (sha1_ia_cross did not match; recorded)`, or `no check was available`), and the report entry carries the check's kind and match. It refuses a root that is the inbox or inside it, and an unreadable inbox file refuses that item only, so every run writes its report. Exit 1 when anything is refused or missing.
- `status --root DIR`: the documents held, their derived grades, hosts and approvals, each document's retrievals and any mismatches, then a "needs attention" list of documents without a retrieval record, retrieval records without their document and leftover temporary files (listed only, never changed).
- `coverage --inventory F [--root DIR] [--last YYYY-MM] [--break YYYY-MM] [--assume-combined months|totals]` reports potential coverage. Without a registry root it uses route evidence. With an existing registry root it counts only retained issues, once each, listing all grades and mismatches. A missing document invalidates the coverage run. Listings never count as issues. Both modes estimate printing windows. Neither establishes usable observations or decides feasibility.
- `--root` has no default anywhere. A malformed argument exits 2, and so does a refused checklist or inventory (printed as "refused: <reason>").

Status and coverage verify document hashes and recompute every retrieval from the corresponding committed checklist item, recorded dates and bytes. Missing documents appear separately in status. The copper pilot checklist and inventory are pinned to their reviewed canonical hashes. Retention accepts a matching committed checklist only. The 2026-12-13 inventory has 303 issues, 262 with route evidence and 41 unresolved. Its 29 unestablished months and 3 months marked unpublished are separate.

### Coverage rule and verdicts
The norm is five years, same calendar month, all five required. Constants: `FULL_MINIMUM = 15`, `ISOLATED_MINIMUM = 10`, `NORM_YEARS = 5`, `HORIZON_MONTHS = 12`, `SEASON_WINDOW_MONTHS = 1` (`second_order/metals_history_coverage.py`, pure functions).
- Each calendar month m is judged at its own latest target, the latest month at or before the newest month whose calendar month is m. A target without a computable state counts 0, and so does one whose state becomes available only after the state at the newest month (the report's own target). Coverage never looks ahead and never falls back to an earlier year.
- A candidate month c is eligible when c + 12 is not after the target and its state is computable, and, where the state at c + 12 exists, it is available by the target's. Outcome months and their availability are never required.
- A month no issue prints is never filled: it removes every state whose input set holds it. A declared break removes the states whose span crosses it.
- The season window is plus or minus one calendar month, and the pool counts distinct season years. The smallest pool over the twelve months decides, and the limiting month is reported.
- Verdicts:
  - `full`: "At least 15 eligible years at every target month: the full analogue method may run; an analogue-set summary still needs five distinct qualifying episodes."
  - `isolated_parallels_only`: "10 to 14 eligible years at the limiting target month: isolated parallels only, without aggregate summaries."
  - `stop`: "Fewer than 10 eligible years at a target month: the monthly case stops; annual context only."
- Lanes: `latest` is the reference lane, and only its established months enter the verdict. `first_published` is computed separately and never matched on. A month whose later printing is missing, or whose newest possible printer has unknown windows, is not established in `latest`; it is never taken from an earlier issue. The January-reprint subset is computed for feasibility only, as no engine lane. Nothing here approves acquiring the archive.

### Exclusions
Third-party and mixed tables and columns are recorded and never extracted. A layout column is extracted only when its table and the column are the publisher's own and it has a series id; the loader refuses any other extract. A modelled or estimated column of the publisher may be marked for extraction: the series catalogue of stage 2 decides which series are used, and the inputs of CU-1 stay surveyed only. The sources record lists each excluded table or column with its owner, the source as printed and the reason.

### No fetching, no survey values
No module of this track imports `httpx`, `urllib.request`, `http.client`, `socket` or `ssl`; a test proves it. Tests use synthetic data only. No survey value appears in any committed file of this stage; real files are read only after the owner's checkpoint, into `data/metals-history/`.
