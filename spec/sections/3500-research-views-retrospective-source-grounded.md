## Research views (retrospective, source-grounded)

`second_order/policy_research.py` (policy-research-0.1, view policy-research-view-0.1, catalog
policy-research-catalog-0.1), served by `research_api.py` (GET only). One committed file per view,
content/research/<id>/research.json; the first, semiconductor-policy, compares ten BIS press releases (October 2022 to
February 2026) chosen by reading the records the snapshot's semiconductor keyword filter matched. It is a retrospective
comparison of selected retained publications: not a monitor of current policy, legal or compliance guidance, or
evidence of effects. Several releases of one publisher are not independent corroboration.
- Binding: the snapshot's approval, attempt, SHA-256, size, retrieval time and extractor version; per publication its
  address, record key (SHA-256 of the address, 20 hex), record SHA-256, paragraph count, title and listing times
  (published, CMS created, CMS changed); per release page its approval, attempt, folder, SHA-256, size, retrieval time
  and dateline.
- Seven dimensions per publication, none defaulted: instrument, stated relation to earlier publications, technology
  or product scope, jurisdictions/actors/end uses, supply-chain stages, announcement and effective dates, exceptions
  and conditions. Each holds a short label and statements with one status: stated (the publisher's words, at least
  one quote), interpretation (the curator's reading, at least one quote as its basis), not_stated (the retained text
  does not say it; no quote) or referenced_unread (the text names a document not retained; the reference is declared
  with the passage naming it). Supply-chain statements are always interpretation (or not_stated), each naming one stage
  of design_software, equipment, fabrication, memory, chips, computing_systems, ai_models.
- Quotes: {paragraph (1-based), quote}, 8–320 characters, one line, no markup, heading or table tokens. Every figure in
  a label, statement or observation must appear in the passages it cites (or, for labels and observations, in the
  compared publications' listing dates as a release prints them, UTC); "why this helps" states no figures. A fixed list
  of claim words (confirm, prove, cause, buy, sell, signal, recommend, repeal, forecast, mispricing, "does not exist")
  is refused anywhere in curator text except the list of claims not made; quotes are not scanned.
- Stated dates live only on stated timing statements: kind (effective, compliance, comment_deadline, license_deadline,
  issued, conduct, designation), precision day (YYYY-MM-DD equal to the quoted "Month D, YYYY"), year (a quoted year)
  or relative (no calendar value), and as_stated quoted from the statement's passages. A dateline is shown only from a
  release page that verifies; listing times are never presented as datelines.
- Comparisons: id, kind (stated_change, instrument, non_equivalent, different_subjects, dates), question, the compared
  publications in chronological order, observation, evidence (at least two items, every compared publication cited;
  each a quote, a listing field with its exact value, or a term reported absent from a publication's text), why,
  unknown and would_establish.
- On each read: the retained page is verified against its acquisition record (bis_snapshot.locate) and extracted in
  memory, memoized per verified SHA-256 (never written). A publication is verified when its record matches every bound
  field and every quote of its statements, references and comparison evidence lies in the stated paragraph; missing
  when the snapshot is not on the machine; changed otherwise (bytes differing from the acquisition record, another
  snapshot version or extractor, a differing record, a quote no longer found). A comparison is available only when all
  its publications verify and its absent terms are still absent; unavailable when one is missing; needs_revalidation
  otherwise. Unverified publications and comparisons that are not available withhold their statements, observation,
  evidence, why and unknowns, and list the problems. A release page (here the 2022 page retained under
  related-cases-sources-01 and the Applied Materials page under bis-semis-sources-01) is verified by size, SHA-256,
  acquisition record and dateline; the listing's paragraphs must then appear in order directly after the dateline
  (text status "checked"); a missing or changed page only withholds its dateline and check.
- Records considered and not included are listed with reasons and checked the same way (identity only); case links
  (library or historical) must name existing cases, or the view is refused.
- Routes: GET /api/research (the committed views, content only: no source is read) and GET /api/research/{id} (404
  for an unknown or malformed id; an invalid file or an unreadable case library refuses with 500). No POST.
- Verified with SYNTHETIC sources and a SYNTHETIC research file (tests/policy_research_fakes.py); the committed file is
  checked against the real retained sources only on explicit opt-in (SECOND_ORDER_POLICY_RESEARCH_SOURCES=<the
  retained data/sector-sources folder>). A private acceptance review of every comparison is kept under
  data/policy-research/ (not committed).
