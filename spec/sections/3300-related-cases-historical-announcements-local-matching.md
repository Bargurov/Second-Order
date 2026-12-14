## Related Cases (historical announcements, local matching)

`second_order/related_cases.py` (related-cases-0.1, view related-cases-view-0.1),
`related_rules.py` (related-match-rules-0.1), `related_matches.py` (related-match-0.1, view
related-match-view-0.1), served by `related_api.py`. Research navigation, not prediction,
scoring or research evidence. No model, provider, embedding or network is involved.
- Cases: content/related-cases/collection.json and one file per case, read strictly (exact
  fields, strict JSON, one-line NFC text) and refused whole on any problem. Each case cites
  one retained source (approval related-cases-sources-01: request number, folder,
  SHA-256, bytes, media type, request and receipt times; retrieval times are never the
  release date). Facts have IDs and verbatim quotes (single spaces, at most 600
  characters). The summary, dates, scope notes, actors, tags and comparison points cite
  facts by ID; every digit sequence the summary, fact texts, date labels, scope notes,
  actors and comparison points state must appear in the quotes of the facts they cite.
  Interpretation states no digits: channel titles and texts (each channel cites facts) and the
  reading note. Dates are
  kinds announcement (exactly one), action, effective, publication or deadline; a stated
  date must appear in the source's own wording ("October 7, 2022") within a cited quote; an
  unstated date is null with a note. Provenance is fixed: ai_assisted true, human_review
  not_reviewed, research_use excluded, currency historical; prepared after the announcement;
  sources_read is exactly the case's source. Tags name values of the rules' vocabulary; a
  case needs an instrument, an agency, and a sector or a country. Cases are listed in
  announcement order; the collection lists the coverage not built.
- Source check (on every case read): when the retained page is on the machine, its size and
  SHA-256 must equal the record, every quoted passage (facts, title, dateline) must appear
  within one text block (stdlib HTML parser; script, style, noscript, svg, template and
  title skipped; whitespace collapsed; NFC; nothing executed), and the acquisition record,
  when present, must agree (outcome complete, HTTP 200, URL, hash, bytes, retained path,
  times, content type). States: verified, absent (served, saying the copy is not here),
  different (the size or hash differs, so quotes are not checked; or the quotes are found but
  the acquisition record disagrees). Missing quotes in a page with the recorded hash refuse
  the case (500), as does a page that cannot be read (not UTF-8, or holding a marked
  section html_markup does not read). The page is never served.
- Inputs: an Inbox entry's current version (or latest archived one): title and feed
  excerpt (none when the excerpt repeats the title); a capture: headline, supplied source
  text and the host of its source address. Hint: the accepted paid headline-triage result
  for exactly that entry version's fingerprint (for a capture, its verified origin entry
  version), current configuration first; its event type and summary are scanned as hint
  fields. Simulated results are never hints.
- Rule (related-match-rules-0.1), pure:
  ```
  tag(fields): for each dimension d in (instrument, sector, geography, agency) and each value v
      of the fixed vocabulary, the whole-word, case-insensitive matches of v's patterns in each
      field (acronyms such as PRC, OFAC, DPRK, UAE and "Entity List" keep their case; a source
      host names an agency only through the fixed host list); each occurrence keeps its term,
      field and whether the field is a hint.
  for each case c in collection order:
      shared[d] = values of d in the event  intersect  c.tags[d]
      if shared[instrument] and (shared[sector] or shared[geography]):  related
      elif shared[instrument] or shared[sector] or shared[geography]:     overlap (listed, not related)
      else:                                                              not listed
  related order: number of non-empty shared[d] (agency included), descending; then collection order
  rests_on_hint(c) = every shared instrument occurrence is a hint, or every shared sector and
      country occurrence is a hint
  differs(c, d) for d with case values: "different" when the event names values of d and none
      is shared; "also_names" when it names others besides shared ones; unknown when it names none
  ```
  There is no score, threshold, probability or ranking beyond that order. "What differs" is
  stated only from values the event names; the case's comparison points are listed as not
  compared.
- Record (write-once, data/related-cases/matches/<id>.json): id = SHA-256 of the match,
  rules and collection versions, the collection content digest, the subject (inbox: entry ID
  and content SHA-256; capture: capture ID, request and source SHA-256) and the hint's
  identity (entry, fingerprint, mode, triage ID, configuration key, event type, summary).
  Stored: the inputs present, the tags with occurrences and the rule's result, plus
  computed_at. Reused when it verifies, never overwritten; a read recomputes and shows the
  stored record only when equal apart from computed_at; records under other bindings are
  counted and not shown. Headline-triage records are only read.
- Routes: GET /api/related-cases (collection), GET /api/related-cases/:id (case with source
  check), GET /api/related-cases/events/:kind/:id (stored match or not_checked) read only;
  POST /api/related-cases/events/:kind/:id/matches with exactly {"find_related_cases": true},
  from this origin with the x-second-order-related header; 201 when written, 200 when
  reused; a stored match that does not verify is a 409.
- Verified with SYNTHETIC events and stand-in pages; the committed cases against the
  retained pages on explicit opt-in (SECOND_ORDER_RELATED_SOURCES) and once in a private
  local acceptance run (not committed).
