## Screens

- / Desk (below, section "Desk"): Latest news, My tracking and, folded, Sources and data status from one read, with one
  Refresh for every connected feed; `/?draft=<id>` is forwarded to
  `/events/analyze?draft=<id>`.
- /events Inbox and analysis: the Event inbox alone, as described under /tracker below; /events/analyze: Analyze an
  event and Drafts for review, with a link back to the Event inbox (`/events?draft=<id>` forwards there). /sectors: the sector catalogue, one card per item of the Sectors row (name, one sentence, one
  link). /fuels Fuels, /copper the copper desk,
  /copper/comparisons/:id a publication comparison, /theses/copper/events the copper event chains, /companies the
  company index, /companies/fcx the FCX company page and /companies/valero the Valero company page: operator build
  only, each described in its own section above.
- /events/chains Chains: the general event chains by domain, with the copper chains listed and opening
  `/theses/copper/events`; /events/chains/:id one general chain (links, review, reading, follow-up, since, bases, history):
  operator build only, described in "Event chains (general)" above.
- /link-cards/:anchor Link cards: the owner's review of one report's link cards, one card at a time, in the Events
  section without an item of its own in the bar: operator build only, described in "Link cards (owner review)" above.
- /tracker Tracker (this paragraph describes it; the Event inbox, Analyze an event and Drafts for review it lists now
  stand at /events, and the frozen cases at /tracker): headline action, pending/evaluated hypotheses and separate research tabs.
  Built so far (read-only, from the prepared index): prospective cases and
  retrospective replays in separate sections, each case's usage, publication date and
  recorded evaluation status, where "Not yet evaluated" (no stored evaluation) is
  distinct from a recorded "Pending" result. Research intake is shown as closed, no
  rates are computed from showcase cases, and every row links to its Dossier. The
  headline action and research tabs are not built. A separate "Drafts for review"
  section lists prepared draft review views (below) with a selectable panel; it loads
  independently of the Dossier index. Its "Your review" form saves human review
  versions explicitly, marks unsaved changes and asks before leaving them, and keeps
  edits when a save is refused, unconfirmed or still in flight. An "Analyze an event"
  panel captures an event, shows the exact saved request and the cost decision, and
  records one local mock or (on a server started for it) one paid attempt, which opens
  in that review panel. Its "Saved events" list reopens a capture after a reload, and
  "Refresh saved preview" re-reads the one shown, both with reads only. An
  "Event inbox" section (above) lists cached official releases, energy articles and trade
  news with each source's state, topic, kind and credit, filterable by topic and source; "Refresh events" is its one network action, and "Analyze this event"
  opens the Analyze an event form with that entry, on its own page (/events/analyze). Its "Headline
  triage" panel (above) previews up to 25 selected entries, reusing saved results and
  planning only missing work for an explicit approval, and shows categories,
  summaries and possible same-event groups. "Show retained headlines" lists archived
  entries no longer in their feeds. Each source card states its latest retrieval record (status, complete or partial
  body, SHA-256, kept copy, cache validators, parser, new, unchanged, changed and refused counts); a refresh lists those
  counts per source and says nothing was triaged or analyzed; each entry states its held texts, when the inbox first
  retrieved it (never a publication time), and a processing chip from the processing index ("Not processed" is a
  state).
- /analyses My analyses: the Tracker's published analyses (above) newest first, each with
  its headline and source link, publication time in its offset and in UTC, outcome,
  response mode and model provenance, review status and short previews of the model's
  words and the latest note as separate layers; search and filters in the address; empty,
  loading, failed and unreadable-record states; "Open review" into the Drafts for review
  panel, which a link brings into view, and a link back. Read-only. Not built: sorting
  other than newest sent first, paging for large collections (every load re-verifies each
  record), prepared pilot drafts (they stay in Drafts for review), and any export.
- /market-context and /market-context/(inbox|capture)/:id Market context (above): saved events with their
  context date, completeness and changes; local retrievals with their origin; every attempt. An event page has the
  date (supplied, or suggested and confirmed with the convention), the plan with its one approval, the attempts,
  then the descriptive changes, chart, table, provenance and limits. The Event inbox's Federal Reserve and BLS
  entries link to it; energy and trade entries say they are outside it. Not built: other series or sources,
  intraday data, exports, and any use in research summaries.
- /events/capture/:id/research Evidence-first research analysis (above): the separate request with its cost decision
  and exact bytes, one explicit mock or paid send, the result with the source's quoted words, the interpretation and
  the unknowns as separate sections and the quoted passages marked in the captured text, and the reviewer's versions;
  then the market-implied rate path panel (above), which says the analysis's request did not carry it.
- /events/inbox/:id and /events/capture/:id Event overview (above): a processing history (dated steps from retrieval
  to triage, analysis, review and freeze, with costs kept apart and what cannot be shown), then source (with the
  entry's held texts), saved headline triage, draft and human
  review, and market context of one entry or saved event (for a saved FOMC statement also the market-implied rate
  path, above), with an empty section's reason and a link to the existing
  workflow; "Open review" into the existing review screen and back. Linked from Event inbox entries, My analyses
  cards and market-context entries. Read-only, except the Related cases section's one explicit local check; a Related
  research section below it links to existing library cases (above). An Inbox entry's page also shows a Chain analysis
  block under Your follow-up ("Event chains (general)"). Not built: editing anything from it, and a list of
  all overviews.
- /library and /library/:id Case library: the collection's introduction, labels and
  selection rule, search, topic and sector filters kept in the address, and each case
  read in full, with previous/next navigation in publication order, a link to its topic
  and to each of its sectors, official source links and its provenance. Read-only; works
  without prepared files or runtime records. Every macro case adds a Market context
  section (above), or the reason it cannot be shown; a sector case states that no market
  series is attached. Below the release cases, the historical cases of Related Cases with the
  coverage not built yet; /library/historical/:id reads one, with its source facts and quotes,
  dates, scope, tags, labelled interpretation, unknowns, review status and source check.
  Below them, the theses (content only: each latest version's title, topic, version and publication date or draft,
  linking to /theses/:id; the list is hidden when there is none), then the research views
  (content only); /library/research/:id reads one (Research
  views, above): the question, scope and corpus limits, a legend of the statuses, the source
  check, a chronology keeping listing times, datelines and stated dates apart with their
  precision, a compact matrix (instrument, stated relation, jurisdictions/actors/end uses,
  scope), a stage grid, comparison cards with expandable evidence and paragraph locators,
  each release's statements and linked documents not retained, the records considered but
  not included, the claims not made and the sources and review status.
- /theses/:id and /theses/:id/versions/:n Thesis (Theses, above), in the operator build only: twelve numbered
  sections in order. The header gives the topic, opening date, last update (or the draft's preparation day and a draft
  banner), confidence and its basis, the versions and what this read found (parts available, sources matching their
  records). Then the view; the balance in numbers (years across, lines down, each figure's publication, scenario,
  basis and unit, a computed gap with weeks of demand or the reason none is computed, and where each figure is cited);
  where the view differs from what others expect; reasons and risks (status and change, the two figures, which
  comparison it makes, the exact rule it is read by and what moved it last); what would change the view; who is
  exposed (companies that move the thesis, and companies it moves with their side and a stated or computed amount);
  the view log; the price record, as a record with no score or verdict; the plain-language notes gathered; and the
  claims not made. A Sources footer gives each source's state on this read, edition, terms, retrieval and, for a PDF,
  the pages transcribed and the method; for a selection, what was kept (a selection, not the whole page, from the
  paragraphs named) and what was not, the page's SHA-256 and size as received apart from the kept selection's SHA-256,
  and how to find each sentence in the page (each paragraph under the page's section heading, to search for the quoted
  words). A part that is not available shows its problems in place of its content.
  A thesis-0.2 version adds four unnumbered sections, marked + in the contents: the supply chain (a 5 x 5 coverage map
  whose caption counts the three classes from the cells shown and, apart from them, the covered and partial cells not
  verified on this read; then each stage's cells with statement, period, scope or what was measured, what is missing,
  source and the links beside it; a cell not verified on this read keeps its class beside "Not verified on this
  read"), the two readings side by side (stacked on a phone) with how they relate, the observations with the line on
  how far they reach and the links shown apart, and the sources outside the retained set.
  Read-only; the page computes nothing. There is no /theses index page; the case library lists the theses.
- /metals Metals (above), in the operator build only, linked from the case library's copper entry and the copper
  thesis page: a picker of the 45 chapters (the six defaults, or ?m=), the comparison (one row per picked metal and
  2025 production stage, as printed; a pick with none gets one row saying so), a details block per pick (USGS series,
  import sources and reliance, the IEA demand by scenario and supply by country for the six minerals) and a Sources
  footer giving each file's publisher and title, edition, terms (licence and note), state on this read with its detail,
  and its address. A withheld part shows frames and its problem. Read-only; the page computes nothing.
- /theses/copper/tools Copper tools (above), in the operator build only, linked from the copper thesis's header and
  its library entry: the header with what this read found and a legend (published, assumption, computed, missing);
  the Part 0 box (eight links of the AI and electrification question, each with an evidence status, linking only to
  the semiconductor research view, the findings, the industry findings and the copper thesis); the accounting
  boundary; the published baseline for a chosen year and scenario (demand rows with epsilon and delta, counted
  mine supply by country, the refining series apart); the three controls; results (R, its share, its change and
  the decomposition, and with entered inputs R' with its flags, after an explicit Compute that writes nothing);
  perturbations; Save this scenario (an explicit action) and the records checked again; the producer comparison,
  margins, projects and the capital-recovery panel (empty inputs, an explicit Compute); what is not claimed; and
  the Sources. The page computes nothing itself; every reply passes the fail-closed reader first.
- /hypotheses and /hypotheses/:id Hypotheses (Interface freeze, above): the store's state and
  frozen hypotheses with their status, the four-step freeze (origin, baseline, preview,
  approval) and each frozen record read-only, with its content, fingerprints, origin,
  baseline, freshness check, scoring window, classification and limitations. The list is
  the lifecycle journal, with an Outcome data card for one approved retrieval, and a "Before a
  freeze: readiness" card for a chosen publication date (Research readiness, above); each record
  adds outcome readiness, explicit outcome import, the assessment preview and the one
  "Evaluate and prepare Dossier" approval (Interface assessment, above).
- /hypotheses/:id/assessments/:evaluation one recorded assessment as stored, with an
  explicit Prepare Dossier when it has none; /hypotheses/:id/dossiers/:evaluation its
  prepared Dossier, with snapshot reproducibility and raw-source availability.
- /findings and /findings/:date Treasury findings (above): the evidence read, the one
  check, dated occasions with their status, entries not measured with their reasons and
  the method; an occasion page with its releases and records, findings, measured changes,
  context in the same evidence, other checks, provenance and limitations. Each event
  overview adds a Treasury findings band. Not built: other markets, sources or
  frequencies, intraday data, exports, and any use in research summaries.
- /findings/g17 Industry comparisons (above): every release's comparisons by row and month,
  every industry row's estimates release by release with each change's kind, the sources
  with their hashes and retrieval times, and the case-library links. The Findings page has
  three labelled parts: Treasury yields (H.15), Industries and revisions (G.17), the
  second with its own check, a manufacturing breadth summary (latest retained release,
  legend, counts table, breadth cards), divergence and revision cards, totals and method;
  /findings/g17 adds breadth by release and revised breadth for the same month; and
  Electricity by sector (EIA Table 7.6), with its own action, coverage and sources,
  the twelve-month table with a one-axis picture, finding cards, the January-June table,
  the reconciliation and the method. A last part, Cross-source comparisons, has its own
  action, coverage, two comparison tables with sources and limits.
- /h/:id Dossier: event/freeze/provenance, hypothesis map, per-leg chart and reference histogram.
- /method: scoring rules, limitations, results and a v1 Research Lab link.
  Built (read-only, static text plus the active rules version from the prepared index):
  the question and why consistency is not causal proof; evidence classes and usage;
  primary and secondary legs, measured and explanatory nodes; anchors, horizons and the
  unscored initial reaction; every label and its exact conditions; "Not yet evaluated"
  versus a recorded "Pending"; snapshot pinning, overlapping windows and daily-date
  limits; the offline drafting adapter and the absence of a validated model track
  record; the Treasury findings pilot; the industry findings; the electricity findings; the
  cross-source comparisons. The documented rules are tested against rules recorded in real
  evaluations, and the findings section against the pilot's constants.
  There are no research results to show, and the v1 Research Lab is named as a local
  repository without a link, because no public URL exists.
