## Market data (Board H.15 release package)

`market import-package --db --package <id> --start <date>`
(`second_order/package_snapshots.py`, adapter board-h15-package-import-0.1) copies the
two series of a kept package (see Release packages under Market context for selected
events) into one append-only store snapshot of provider `board-h15`. It reads the
package folder and writes only the store; it never fetches, validates or changes a
package, and reads (`market snapshots`, `market readiness`) never import.
- Checked first, as every read of a package is: the acquisition record against the
  folder, the package's size and SHA-256, and the validation record of the current parser
  version, which must have accepted the package and must recompute exactly; no
  observation may be dated after the day the package was requested. The start must not
  precede either series' first observation (so every expected session from it is stated)
  and must not follow their common coverage. Any refusal writes nothing; the snapshot,
  both series and every classified date are written in one transaction.
- Recorded apart: `retrieved_at` is the package's receipt time (possession, not first
  publication); `vintage_date` is null in the payload, because the package holds the
  Board's values as published when received and is not a historical vintage (the store's
  NOT NULL column holds the token `none`, never a date); `created_at` is when the
  snapshot was built; the data entry header's prepared time is kept exactly as stated
  (`prepared_as_stated`), names no time zone and is neither an observation nor a
  possession time. The payload also holds the package's ID, address, request time, size
  and SHA-256, the acquisition record's SHA-256, the validation record's version,
  parser, time, SHA-256 and rows SHA-256, the series' identifiers, attributes,
  descriptions and units, each series' package coverage and copied range, the calendar
  identity and the status counts.
- Observations are TIME_PERIOD dates (daily date convention, as for FRED). Each row keeps
  its exact decimal text or ND (`raw_value`); FRED's real-time columns stay null. Every
  date from the start to each series' last row is classified by `market_calendar`, with
  the calendar exceptions matched through the series' FRED crosswalk IDs as
  `event_context` matches them. Nothing is interpolated or filled. Each series' copied
  rows are also stored gzipped with their SHA-256, so the snapshot stands without the
  package folder.
- An import key (adapter, package ID and SHA-256, validation record SHA-256, parser
  version, start and calendar identity) is stored in the payload: repeating the same
  import returns the stored snapshot and writes nothing. Another package, even with
  identical bytes, is another acquisition and a separate snapshot.
- Store Dossiers of a `board-h15` case name the Board as provider and source, show no
  vintage ("None: no historical vintage") and caption each chart with the package's
  receipt date. FRED's views are unchanged.
