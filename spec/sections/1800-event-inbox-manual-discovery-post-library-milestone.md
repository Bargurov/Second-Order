## Event inbox (manual discovery; post-library milestone)

The operator started this milestone on 2026-10-08: manual event discovery and intake
prefill. It narrowly extends the earlier scope. Scheduling, background polling,
clustering, automatic analysis, article downloading and research intake stay out of
scope, and every earlier safeguard stays. Inbox version event-inbox-0.1, served view
event-inbox-view-0.1, in `second_order/event_inbox.py`.

- Sources: exactly five fixed feeds, each listed in its publisher's catalogue, in this
  order:
  - the Federal Reserve Board's monetary-policy press releases (`press_monetary.xml`,
    RSS 2.0);
  - the BLS Employment Situation and Consumer Price Index feeds (`empsit.rss`,
    `cpi.rss`, served as Atom);
  - EIA's Today in Energy (`https://www.eia.gov/rss/todayinenergy.xml`, RSS 2.0);
  - the WTO's latest news (`https://www.wto.org/library/rss/latest_news_e.xml`, RSS 2.0;
    the catalogue gives the `http` address, and the same path is served over `https` on
    the same host without a redirect).

  No URL comes from a request or a feed entry, and no linked article is fetched. The WTO
  feed's full-article `content` element is never read.
- Kinds and credits: each source has a topic (its entries' category) and a kind. The
  Federal Reserve's is Policy announcement, the BLS sources' Statistical release, EIA's
  Analysis article and the WTO's News announcement; only Statistical release is a formal
  statistical release.
  - EIA and WTO carry the credit their reuse terms ask for: "Source: U.S. Energy
    Information Administration" (public domain) and "WTO news", neither with a logo.
    They were checked on 2026-10-08.
  - The view gives the kind and credit on each source and entry. No credit is stated for
    sources whose terms were not checked for one.
- Verification of the energy and trade feeds (2026-10-08): their documentation was read
  and one bounded preflight request per feed was made outside the app's data. The results
  are recorded in docs/DEVELOPMENT.md (Event inbox); they are a one-time observation. The tests use synthetic
  feeds and prove only the handling of those shapes.
- Access: BLS's robot policy reserves the right to block automated requests that carry
  no contact for their owner. The operator's contact, from `SECOND_ORDER_FEED_CONTACT` (one line of
  printable text, at most 200 characters), goes in an honest User-Agent; without it the
  BLS sources are not requested. On Windows the value may instead be the user's own environment variable, read when
  a refresh starts when the process has none (see "Desk"). The client never presents itself as a browser.
- Refresh: `POST /api/inbox/refresh` is the only network action. It takes exactly `{}`
  under the local-write checks with the `X-Second-Order-Inbox` header and, with accounts, the account binding of the
  page it came from (missing: 428, before the lock and the shared usage reservation; see "Desk"). Each source is
  requested once, sequentially, with no retry and no redirect. Limits: 10-second
  connect, 20-second read, 30-second whole response, 1 MB, 200 entries. A refresh while
  one runs is refused with 409.
- Reading: `GET /api/inbox`, startup and page loads read the local cache only. They
  make no network request and no write, create no folder and repair nothing.
- Parsing: the document must be UTF-8 (a BOM is allowed); any other declared encoding
  is refused, with one exception. The EIA source alone may declare ISO-8859-1, and it is
  then decoded as declared; nothing is guessed, and a BOM still means UTF-8. In that
  encoding, an entry whose title or excerpt holds bytes 0x80 to 0x9F (not printable in
  ISO-8859-1, often Windows-1252 punctuation) is skipped and counted. A DTD or entity, element or attribute-list declaration refuses the whole
  document before parsing, as does malformed XML or a root that is neither RSS 2.0 nor
  Atom.
  - Titles and excerpts become plain text (HTML stripped, control characters removed)
    and are cut at 300 and 1,200 characters, with a mark. An entry whose title or
    excerpt markup cannot be read is skipped and counted; the feed's other entries and
    the other sources are still read. Unreadable markup is a marked section other than
    those html_markup reads (CDATA, TEMP, IGNORE, INCLUDE, RCDATA, IF, ELSE, ENDIF), such
    as `<![bogus[` or `<![ x`, found in the text before the HTML parser reads it, so
    the verdict is the same on every Python version.
  - An entry needs an `https` link on its publisher's own host, with no user, no bare
    root and no port other than 443, the https default, which names the same
    destination; otherwise it is skipped and counted.
  - Identity is the GUID or Atom id, else the link, never the title. A repeat within a
    feed is dropped and counted.
- Timestamps: the raw value and its element (RSS `pubDate`, Atom `published`, or Atom
  `updated` when there is no `published`) are kept.
  - RSS: the date must have RFC 822 form. The zone must be a numeric offset other than
    `-0000`, or a name RFC 822 defines (UT, UTC, GMT, Z, and the US zones). Each of these
    gives no time:
    - any other name;
    - a weekday that contradicts the date;
    - an impossible date;
    - a US zone name whose offset is not its region's offset at that instant (by the
      IANA rules for New York, Chicago, Denver or Los Angeles). EST, EDT, CST, CDT, MDT,
      PST and PDT are checked; MST is not, because Arizona keeps it all year. EIA's fixed
      09:00:00 EST is therefore ambiguous under daylight saving.
  - Placeholder times: for a `date_only` source (the WTO alone), an exact 00:00:00 time
    gives no instant and no suggestion. The reason states the date.
  - Atom: RFC 3339 with an explicit offset.
  - A suggestion repeats the timestamp's own date, time and offset, only for an offset
    the intake form accepts. Fractional seconds are dropped and disclosed.
  - Otherwise the time stays unknown, with the reason. Nothing is filled from the
    retrieval time, the browser's zone or an assumed release time. A feed timestamp is
    never presented as a verified release time.
- Cache: `data/event-inbox/<source>.json` (ignored by git; `create_app(inbox=...)`
  overrides it for tests), one record per source.
  - Each record holds the last successful result (retrieval time, status, size,
    SHA-256, format, counts, items with their first-seen time) and the latest attempt
    (times, outcome `ok`, `failed` or `not_requested`, detail, status).
  - Writes are atomic: a temporary file is flushed and then replaces the record. A
    failure keeps the earlier result and never touches another source. A replace
    refused because another handle holds the file open (a page read, on Windows) is
    retried after 0.05, 0.1, 0.2 and 0.4 seconds, for the record and the archive alike;
    any other error is not retried.
  - A record that is not exactly the expected shape is reported as unreadable, is not
    shown, and is neither repaired nor refreshed over.
- Retention and order: at most 50 entries per source from its latest successful
  refresh, in feed order. The view orders entries with a known instant first (newest
  first), then those without; ties keep source order, then feed position.
- Archive (`second_order/inbox_archive.py`, version event-inbox-archive-0.1):
  `data/event-inbox/archive/<source>.json`, written atomically by a successful refresh
  before its record, never on a read or a failed refresh. The record moves to the new
  entries only once the archive is written, so a version the inbox shows is archived
  first, unless the archive is structurally unreadable at that refresh (below).
  - When the system cannot read the archive during a refresh (an error opening or
    reading the file, or finding out whether it exists, as distinct from a file that reads
    but does not verify), or cannot write it, the refresh fails and nothing changes: the
    record keeps its last successful result, and its attempt is `failed` with the HTTP
    status and "The publisher answered, but the local archive could not be read
    (<error type>), so nothing was changed: the entries shown are from the last
    successful refresh. Refresh again.", with "written" for a write. When the source holds
    no successful result yet, the sentence ends "so nothing was changed: nothing is held
    for this source yet. Refresh again." Nothing is kept raw, and the retrieval record is
    `refused`, with no entries. A record write that fails after the archive was written
    leaves the archive ahead of the record: it then holds a version retrieved but never
    shown.
  - Entries keep their stable identity (GUID or Atom id, else link). Unchanged meaningful
    content (title, link, excerpt, feed timestamp, truncation marks) only moves its
    last-seen time; changed content appends a version and keeps the earlier one.
    Retrieval time alone never makes a version.
  - A missing archive starts from the source's existing record on the next refresh. An
    unreadable archive (bad JSON, fields, IDs, links, or a version whose content no longer
    matches its hash) is reported and never written over; the entries are still
    refreshed, with a note. The versions shown while it is unreadable are not archived,
    and a note bound to one is shown from its own record. Page reads still report a file
    the system cannot read as unreadable.
  - The view lists `retained`: archived entries no longer in the latest retrieval, at their
    latest version, with when they were last seen. Nothing expires, is deleted or is
    fetched for the archive.
- Raw copies (`second_order/inbox_raw.py`), for every source (keep_raw, on by default): after a
  successful refresh, the complete response bytes as received (within the fetch's own limits, after any content
  encoding the client undid) under `data/event-inbox/raw/<source>/<sha256>.xml`, written once and read-only and shared
  by identical retrievals; the retrieval record names the file. Storage only: nothing reads them to build the inbox;
  items, fingerprints and triage inputs are unchanged; no article is fetched; the WTO feed's full-article element
  stays in its copy, unread; a failure to keep a copy is a note, not a failed refresh; earlier retrievals have no copy
  and none is reconstructed. Records written under inbox-raw-0.1 (WTO only) are still read; none are written.
- Retrieval records (`second_order/inbox_acquisitions.py`, inbox-acquisition-0.1): one per request a refresh makes,
  accepted, refused (a response that was not a usable feed, or whose entries could not be archived) or failed (no
  usable response), under `data/event-inbox/acquisitions/<source>/<n>.json`, numbered, created exclusively and
  read-only. A source that is not requested gets none. Fields: the exact endpoint; the request (GET, no validators
  sent, no redirect followed, no retry,
  whether the contact was sent); start and finish times; the HTTP status and version, the headers age, cache-control,
  content-encoding, content-length, content-type, date, etag, expires, last-modified, location, retry-after and vary
  (one line of at most 300 characters each), the other header names without values and the Set-Cookie count (never a
  value); the body's state (complete when the HTTP message ended as framed; partial with the count and SHA-256 of what
  arrived; not_read for an error status or redirect; none), its bytes, SHA-256, declared length, content encoding and
  kept file; for an accepted response the parser version (event-inbox-parser-0.1) and counts (listed, retained,
  beyond retention, repeated, skipped with reasons), each retained entry's ID, content fingerprint, feed position and
  text parts (title as_supplied or shortened; excerpt none, repeats_title, as_supplied or shortened), and changes: new,
  changed or unchanged by stable identity and then content fingerprint against the archive's latest versions (the
  previous retrieval when the archive is missing or unreadable), and the previous retrieval's entries no longer listed.
  A record that does not verify (fields, version, number, source, endpoint, outcome, body state, entries) is reported
  and never used or rewritten; a later request takes the next number. A failure to write one is a note, not a failed
  refresh. The view adds per source `full_text_element` and `acquisitions` (count, the newest readable record
  summarised with its counts and its kept copy checked against its SHA-256, and unreadable newer ones), per current or
  retained entry its `text` parts, and per refreshed source its record's summary. Retrieval time, display order and
  last-seen time are in no fingerprint; the first-seen time is shown as when the inbox first retrieved an entry, never
  as a publication time.
- View: per source, the state (never refreshed, ok, failed, not requested, unreadable),
  its topic, kind and credit, the last successful retrieval and the latest attempt with
  any error. Per entry, the title, topic (category), kind, publisher, credit, link,
  excerpt, feed timestamp, retrieval time and whether it comes from an earlier retrieval
  because the source's latest attempt did not succeed. Nothing is called live.
- Filters (client): topic and source narrow the current and retained entries the page
  already holds. They request nothing and write nothing, and a filtered-out selected
  entry stays selected.
- Intake prefill (client): "Analyze this event" fills only the headline and official
  link of the existing Analyze an event form; date, time, offset and published text
  stay empty.
  - The suggestion fills the time fields only on request. A filled-in suggestion must
    be confirmed as checked against the release before the existing preview.
  - The excerpt is shown apart from the form and never fills the published text.
  - Unsaved edits or a loaded preview are replaced only after the operator confirms.
    Replacing clears approvals, closes the preview (its capture stays in Saved events)
    and drops late replies to an earlier selection. Choosing is disabled while an
    action is in flight.
  - The rest is the existing workflow unchanged: exact saved request, explicit
    approval, one attempt, no retry, human review. A saved capture never changes when a
    feed does.
- Discovery is not analysis or research: the inbox never captures, drafts, sends,
  freezes, evaluates or scores, and never touches the store, research summaries or
  intake.
