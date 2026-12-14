## Retained BIS snapshot (local records, explicit Inbox import)

- Source (`second_order/bis_snapshot.py`): the page https://www.bis.gov/news-updates retained under approval
  bis-semis-sources-01, located through its acquisition record (exactly one outcome for the address) and read only when
  the record describes a complete HTTP 200 `text/html; charset=utf-8` response without content encoding, retained at
  data/sector-sources/bis/news-updates/source.html, and the file's size and SHA-256 equal it (409 otherwise; 503 when
  absent). Release pages of the same acquisition are verified the same way before any comparison.
- Extraction (bis-snapshot-extract-0.1): exactly one `__NEXT_DATA__` script element, at most 4 MiB, strict JSON (no
  repeated key or non-standard constant; nesting errors refused), at most 1000 records under
  props.pageProps.pressReleaseTeasers. A usable record is a NodePressRelease marked published, with a title and a path
  matching /press-release/[a-z0-9][a-z0-9.-]* (no "..") on www.bis.gov; its identity is that address and its key the
  first 20 hex digits of the address's SHA-256. Text and summary are reduced to plain paragraphs by html.parser (block
  elements break; script, style, iframe, svg and similar elements and all markup dropped; entities decoded; at most 600
  paragraphs and 60,000 characters, cut flagged; a body over 200,000 characters is not read, and markup holding a marked
  section html_markup does not read is unreadable). An external link is kept only as a plain https address. Listing
  timestamps (publishedOn, created, changed) are listed (ISO time with offset, epoch seconds and zone agreeing, UTC),
  missing or ambiguous; created and changed are CMS metadata and never stand in for a publication time. Keyword filters
  use related_rules' semiconductors and export-controls word lists over title and text. An address listed twice is an
  identical copy (first kept) or, if the copies differ, withheld; the same title on different addresses is never merged.
  A record whose release page was retained is compared paragraph by paragraph (identical, differs or not compared), and
  that page's dateline is recorded apart. Text completeness: checked, checked_differs, listing_text, title_only or
  unreadable. record_sha256 covers identity, document UUID, publisher fields, text and the listing publication time (not
  CMS times, position or filters).
- Index (bis-snapshot-index-0.1): written once by the explicit open (POST /api/inbox/snapshots/bis/open, empty object)
  to data/bis-snapshot/index/<package sha256 prefix>-<extractor version>.json, read-only, with a content SHA-256; reused
  afterwards. GET routes never build or write; an index that does not verify is refused and left as it is.
- Imports (`second_order/inbox_imports.py`, inbox-import-0.1): under <inbox>/imports/bis-snapshot/,
  entries/<key>/<n>.json (inbox-import-entry-0.1: id bis-snapshot:<key>, version, import id and time, the Inbox content
  fields with content_sha256, the extracted record with record_sha256, the package, extractor and index versions and
  index SHA-256) and records/<import id>.json for each import that wrote anything. Writes are atomic creates that never
  overwrite, under one lock. A preview (POST .../preview, {keys}) classifies 1 to 25 distinct keys as new, existing
  (same record_sha256), changed (differs; the fields that differ are named) or unusable (with reasons) and writes
  nothing. An import (POST .../import, {keys, decisions}) needs a decision (keep or add_version) for every changed key or
  refuses (409) without writing; it adds new entries, adds a version for add_version, and otherwise writes nothing. Entry
  files that do not verify are reported and never overwritten.
- In the Inbox view, "imported" lists each entry's latest version (source bis-snapshot, kind Press release, category
  Export controls, position null, first_seen_at its first import), with its record and provenance, and "imports"
  summarizes the store. The excerpt is the first 1200 characters of the text; the feed timestamp is the listing's
  publishedOn (raw and instant) with no suggestion. Triage reads only "items" and "retained", so imported entries are
  never offered; event_key, the event overview (triage "not_offered", market "unsupported"), capture origins, Related
  research (date label "listing timestamp (retained snapshot)") and Related Cases accept them.
- The page /inbox/bis-snapshot opens, browses (search over title, opening text, topics and host; keyword filter,
  starting with semiconductors; BIS topic; text; import state), inspects (plain text; dates and their meanings;
  provenance), selects (at most 25), previews and imports; its client refuses replies whose counts do not reconcile or
  whose preview or import does not answer for exactly the selection.
