## Case library (editorial)

A small, committed collection of retrospective editorial case studies of official
releases and news items (collection version case-library-0.3), in `content/case-library/`:
`collection.json` (introduction, labels, selection statement, declared sectors, the
sector membership rule and the cases in publication order) and one `<case id>.json` per
case. Twenty-seven cases:

- Twelve macro cases (case version case-library-0.1, unchanged): the first four
  scheduled FOMC statements of 2025 (01-29, 03-19, 05-07, 06-18), and the Employment
  Situation (released 04-04, 05-02, 06-06, 07-03) and CPI (released 04-10, 05-13, 06-11,
  07-15) for reference months March to June 2025.
- Twelve sector cases (case version case-library-0.2), the last three consecutive
  releases or announcements published on or before 2026-09-30 in each source family:
  EIA Today in Energy articles (2026-09-22, 09-25, 09-30; topic Energy analysis); BIS
  press releases with their own bis.gov text naming semiconductors, semiconductor
  manufacturing equipment, chips or advanced computing items (2026-02-12, 06-17, 07-10;
  topic Export controls); Federal Reserve G.17 releases (2026-07-17, 08-18, 09-18; topic
  Industrial production); and Federal Reserve H.8 releases (2026-09-11, 09-18, 09-25;
  topic Bank balance sheets).

- Three WTO entries (case version case-library-0.3, topic International trade, no
  sector), written only from WTO news pages retained under approval wto-trade-sources-01:
  the trade forecast update listed 2026-10-08 (entry kind forecast), the Committee on Trade
  and Environment meeting listed 2026-09-28 and the General Council meeting listed
  2026-10-05 (entry kind proceedings, no channels). 0.3 adds www.wto.org as a source host,
  entry_kind (release, forecast, proceedings; channels may be empty only for proceedings),
  source.date_basis and source.retained {approval_id, sha256, bytes, retrieved_at, charset}
  (the copy itself stays private and is never served). The pages state no publication
  date: published_at is WTO's own news-feed listing date (date only; the feed's 00:00:00
  GMT is a placeholder), and meeting days are recorded in reference_period. A 0.3 entry may
  belong to no sector. A collection lists no case of a later version than its own.

The rule is consecutive releases per category or source family, not interest or later
market outcomes; it is an editorial collection, not a preregistered research cohort. The
WTO entries are three of the ten WTO news items in the Event Inbox, chosen for what they
explain (a forecast, a named agreement, trade-related climate measures).
- Sectors: energy, technology-semiconductors, manufacturing-automotive, banking-credit and
  mining-materials, each declared with a label, its coverage (including what it does not
  cover) and its selection. A sector case lists one or more declared sectors, distinct;
  it is listed under a sector when at least one key fact and one channel concern it.
  Membership is additive and stored once per case (two cases are under two sectors and the
  three G.17 cases under three; counts 5, 4, 5, 3, 3). Sectors are separate from topics
  (`category`) and from the Event inbox's topics. Macro cases have no sectors.
- Mining & materials (mining-materials, 2026-10-14): no new release or case. It lists the
  three G.17 cases selected under manufacturing-automotive, in G.17's own categories (mining:
  all industries in NAICS sector 21, as the release defines it; materials: the release's
  market group, not defined further in the pages read), covering US reported output and
  capacity utilization only, with no prices, company results, returns or market reactions.
  The three files changed by addition only: mining-materials last in `sectors`, and items
  appended at the end of key_facts, channels (08-18 and 09-18), competing_explanations,
  assumptions and missing_information, from release pages each case already lists in
  sources_read; their source, provenance and every earlier item and value are unchanged.
  Taking the additions off restores the earlier content exactly; tests pin both hashes,
  and the 24 other case files and the rest of the collection (all but its introduction and
  the appended sector) are unchanged. Later revisions appear as revisions with their release
  dates. A private matrix ties each added figure to a cell or sentence of a retained copy
  (acquisition g17-release-tables-01). A sector adds no live ingestion and no
  research-analysis capability.
- Publication precision: a 0.2 source states `published_precision` "time" (an explicit
  UTC offset, as in 0.1) or "date" (`published_at` is a date). No sector source states a
  time with a zone, so all twelve are date-only and are displayed as a date, never a
  time. Collection order is by date, then a stated time before date-only, then instant,
  then ID.
- A case is not a hypothesis. It has a source (official https address, publisher,
  publication time with an explicit UTC offset or a stated date only, as stated,
  reference period, retrieval date), an overview, key facts with their basis, channels
  (to Treasury yields for a macro case, within its sectors for a sector case) that each
  pair a source fact with a conditional interpretation, competing explanations,
  assumptions, missing information, observations that would weaken it, an editorial
  critique and source notes (limits and later revisions, with official links). It has no
  map, legs, observables, freeze, evaluation or verdict, and no market data of its own:
  market context, where the collection declares it, is a separate bundle (below).
- Fixed labels: AI-assisted, retrospective, prepared after publication, human review
  "not_reviewed" and research use "excluded". `expectations_benchmark` must be null, so
  no case says whether a release was a surprise. A later human review would need a new
  library version, not an edited label. The critique is prepared text, distinct from
  human review records.
- `second_order/case_library.py` (standard library only) validates every file strictly:
  exact fields, strict JSON, official hosts (the Board, BLS, EIA and BIS; only an EIA
  Today in Energy address may carry a query, its numeric id), offsets, dates in order,
  minimum section sizes, every cited source listed as read, declared sectors, market
  context only for cases with a publication time, a 0.1 collection listing only 0.1
  cases, and the collection in publication order. Any problem refuses the whole library.
  Nothing is repaired or partly served. `GET /api/case-library` and
  `GET /api/case-library/{case}` only read; they need no prepared files or runtime records.
- Cases never touch the store, prepared Dossiers or scoring, so they cannot enter any
  research denominator; research intake stays closed. Library counts are editorial
  counts, not research denominators.
- Browsing (client only, view case-library-view-0.3): `/library?q=…&category=…&sector=…`.
  The search is case-insensitive and needs every word to appear in a case's title,
  summary, topic or publisher; case bodies are not searched. The topic is all,
  monetary-policy, employment, inflation, energy-analysis, export-controls,
  industrial-production or bank-balance-sheets; the sector is all or a declared sector
  (an unknown one is reported and ignored). All three combine; each topic and sector
  count follows the other choices, a chosen sector states its coverage and selection,
  and an empty result explains itself with each filter's own count and offers a reset.
  The address is replaced as the filters change, so a reload or Back restores them. The
  library is opened from the Library section of the top bar; the Tracker has no library
  section.
- Enrichments (case-enrichment-0.1; `second_order/case_enrichments.py`): an optional file
  `content/case-library/enrichments/<case>.json` beside a case, never inside it, bound by
  `case_file_sha256` to the case file's exact bytes (kept at LF on every checkout by
  `.gitattributes`). Present for bis-2026-07-10 and bis-2026-02-12. Fields: sources (`release`, required, whose address and stated date equal
  the case's, and optionally `listing`, BIS's News & Updates page; each with a retained record
  {approval_id bis-semis-sources-01, attempt, folder, sha256, bytes, retrieved_at, charset}),
  chain {placement, attribution "curator_interpretation", basis}, readout (statements with
  aspect instrument / scope / timing / conditions, each at least once, and status stated /
  not_stated / referenced_unread; at least one not_stated; a referenced_unread statement names
  a declared reference and no other status does), references (documents the source itself
  names or links, `read` false), claim_checks (target title, summary, key_facts[i],
  channels[i].source_fact, competing_explanations[i].detail or source_notes[i].detail, under
  the case's own label; status consistent / qualified / discrepancy / not_found, a note for
  every status but consistent; title, summary, every key fact and every channel's source
  statement are always checked), not_checked, examination (one entry per case channel, in
  order, by exact title, with the observations needed to examine it), comparison (null, or a
  historical case and ids of its facts) and provenance (AI-assisted, not_reviewed, excluded;
  prepared on or after its sources' retrieval). Any problem refuses that case's enrichment
  (500); the case itself is still served, unchanged.
- The enrichment view (`GET /api/case-library/{case}/enrichment`, read-only, 404 for an
  unknown case): state none, stale (the case file no longer has the bound bytes; nothing is
  shown and a note says why) or bound. A bound view adds counts derived from the checks, the
  historical comparison's facts and address, and one copy check per source against the
  retained folder (data/sector-sources/bis, git-ignored): verified (size and SHA-256 equal the
  record; the acquisition record matches or is absent), absent, or different (never trusted).
  The folder and attempt are never served. The case page shows a bound enrichment as one
  section, "Source check and reading aid", first in the case, lists each discrepancy at its
  top and flags the claim where it appears in the case; the client refuses a reply whose
  counts, statuses, references, sources or copies break this contract or whose checks do not
  address this case's claims under their own labels.
