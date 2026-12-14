## Theses (copper: physical balance, status, exposure)

`second_order/thesis_schema.py` (thesis-0.1, index thesis-index-0.1, catalog thesis-catalog-0.1) and
`thesis_sections.py` load and check a thesis; `thesis_rules.py` holds its text rules, `thesis_arithmetic.py` its
decimal arithmetic and status rules, `thesis_sources.py` and `thesis_workbook.py` the checks and readers of retained
files, and `thesis_view.py` (thesis-view-0.1) builds the reply, served by `thesis_api.py` (GET only). A thesis is a
stated research view on one topic, kept in versions: the view, the balance in numbers, where it differs from what
others publish, reasons, risks, what would change the view, who is exposed, a view log, a price record, plain notes and
the claims not made. It is written in a working session and committed as content; the app never generates or edits
it. The first, copper, reads the physical copper balance from retained IEA, USGS, World Bank and company sources. It
is not a view on the price, not a monitor of current markets and not evidence of effects.
- Files and versions: content/theses/<id>/index.json (thesis-index-0.1) lists versions 1, 2, … in order, each
  {version, file v<n>.json, sha256 of the file's canonical JSON (a CRLF checkout still matches), published_on}.
  published_on is a date, or null for a draft, which only the last version may be; dates do not decrease, and a version
  is not published before its prepared_on. published_on lives only in the index, so publishing never changes a version
  file. Version n > 1 is valid only when version n-1 is: the same opened_on, n-1's log kept as an exact prefix, at
  least one new entry dated on or after n-1's publication, a new view entry when the view text changes and a new
  confidence entry when the confidence level changes. Files are strict UTF-8 JSON of at most 2,000,000 bytes; ids are
  lower-case ([a-z0-9]+ joined by hyphens).
- Current limits of the version chain, to be settled before version 2 is written: a log entry is required only when
  the view text or the confidence level changes, so a changed reason or risk status, a changed view status or view
  citations, or a changed confidence basis needs no entry; and every log entry's refs are checked against the current
  version's reasons and risks, so a reason or risk that a logged entry names cannot be retired in a later version (the
  kept entry would name an id the version no longer has, and the whole thesis would be refused). Copper version 2
  reaches neither: it changes no reason, risk, status, citation, condition, exposure entry or confidence basis, retires
  nothing, and its one new log entry names no id.
- Version file: exactly 24 fields, each required and none defaulted: thesis_version, id, version, previous_version,
  title, topic, opened_on, prepared_on, confidence {level low|medium|high, basis}, sources, figures, passages, view,
  balance, differs, reasons, risks, conditions, exposure, log, price_record, plain, not_claimed and provenance
  {prepared_by, method, and the fixed ai_assisted true, human_review not_reviewed, research_use excluded}. Every listed
  source, figure and passage is used by some element, and the ids of tables, differs entries, reasons, risks and
  conditions are distinct.
- thesis-0.2 (`thesis_chain.py`, served by `thesis_chain_view.py` as thesis-view-0.2; copper from version 2): the 24
  fields and four more, chain, readings, observations and references, each required. A thesis-0.1 file carrying them,
  or a thesis-0.2 file lacking one, is refused, and a later version does not go back to thesis-0.1. chain {plain,
  cells}: exactly 25 cells, stage by stage (mining, concentrate market, smelting and refining, semi-finished products,
  end use) and question (quantity, price at this stage, who controls it, short-run rigidity, inventories), each asked
  of the whole stage, worldwide. A covered cell answers it for the stage; a partial cell only for one company, one
  country or part of the question. Both carry a statement (stated or interpretation, citing at least one item), a
  period and a scope (for a partial cell, what was measured), held to the cited items and their sources' edition text;
  a partial cell also says what is missing, and a cell not covered gives only its reason, both without figures. Pricing
  terms are not counted as a price where the source gives none (an authoring rule, tested on copper). readings: exactly
  two interpretations side by side, each with its economic logic (supply rigidity, scarcity rent, shutdown conditions:
  reasoning that cites nothing and states no figures; each topic in at least one reading) and what would weaken it
  (optionally naming the version's reasons, risks or conditions), and one interpretation of how they relate.
  observations: at least one dated source statement (as_of held like a period); through, an interpretation citing only
  items the observations cite, held to those items, their editions and their edition dates, that must name the latest
  edition date the observations cite, written "2 March 2026"; and separate, the links shown apart from them.
  references: sources outside the retained set, never read: use link, with a note only beside a recorded check of the
  original (its day, what was read and its SHA-256), the note and the scope stating no figure but the listed years so
  no quantity enters, and an optional contrast citing retained items; or not_used, carrying its reason only. In the
  reply, covered and partial cells, readings, the together statement, observations, the line and contrasts are
  elements with states like any other; a partial cell's missing text is part of its frame and stays when it is
  withheld, and a cell not covered always shows its reason. The page's reader (`frontend/src/thesisChain.ts`) is
  fail-closed like the rest.
- Sources: {id, kind (html, xlsx, csv, pdf), origin (get, owner_download, or in a thesis-0.2 version selection),
  publisher, title, series, edition, edition_date, url (https, without credentials or a port), approval_id, attempt,
  folder, name (one file name), sha256, bytes, retrieved_at (an ISO time with an offset, not after prepared_on), terms
  {licence, note}, transcription, encoding}; no two entries name one retained file or one acquisition attempt. A
  selection keeps sentences of an HTML page that was acquired by a GET and verified, made on this machine without
  another request, so the page itself need not be kept: its sha256 and bytes are the kept file's, and it adds
  selection {record (its selection record's number), page_sha256 and page_bytes (the page as received, never the kept
  file's hash), paragraphs (the kept paragraphs in page order, each {paragraph, heading}: its number as the HTML reader
  numbers the page and the page's section heading above it, or null)}; its figures and passages keep HTML locators,
  each naming a kept paragraph. The kept file is strict UTF-8 JSON (thesis-selection-0.1): what it is, the source's
  publisher, title, authors, date printed, address, licence, citation and the page paragraphs they are copied from,
  the page's size and SHA-256, and each kept paragraph with its heading and sentences as printed, without markup. A
  PDF's transcription is
  {pages, method}: exactly the pages its figures and passages cite, ascending, each once, and one of two methods,
  "transcribed from the page image" or "transcribed from the PDF's text layer", as used; no other kind has one. Only a
  CSV declares an encoding, utf-8 or windows-1252, read strictly and never guessed. edition_date is an ordering key
  only: the day the publisher states for that edition (on the retained file or in a publisher record kept in the
  acquisition folder), or the first day of a stated month or year, never an HTTP Last-Modified, upload or file-metadata
  date. The schema checks only that it is a date (a default-run test pins each copper date). The reply carries it;
  the page shows the edition text, never the date. Figure and passage lines, problems and balance-table bases name a
  source by publisher and edition text, adding its title where another listed source has the same publisher and
  edition (in copper v1, the MCS 2026 data release and the MCS 2026 copper chapter).
- Figures: {id, source, measure, unit, value (a plain decimal as text), as_shown, year (four ASCII digits, or null),
  period (null, a month YYYYMmm, a quarter YYYYQn or a day, within the year), basis, scenario (the publisher's name, as
  printed), locator}. as_shown is the value as printed (an optional $ or %; one grouping character used for every
  group: comma, space, no-break, narrow no-break or thin space) and must equal the value exactly. Units: kt,
  million_t, t, kg, kg_per_unit, usd_per_tonne, usd_per_lb, usd_cents_per_lb, usd, usd_million, percent and count,
  each shown with a label. Locators by kind: html {paragraph, quote} and pdf {page, quote} (a figure's quote holds its
  as_shown), xlsx {sheet, cell, label_cell, label}, csv {row (2 or more), column, label_column, label}. Quotes are 8–320
  characters, one line, not starting with #, without | or <. Passages {id, source, locator} quote an HTML page or a
  PDF only.
- Author text (the title and topic, statements, labels, a figure's measure and basis, why_not, through, the price
  record's series, plain notes, log entries, the confidence basis and the provenance's prepared_by and method) is one
  line within its limit, and is refused when it uses a claim word of Research views (above) or matches
  thesis_rules.PRICE_DIRECTION: a fixed set of market-view and valuation terms, and "price", "prices" or "pricing" with
  a word of movement, direction, pressure, tightness or support among the five words after it, or a word of direction
  or pressure (higher, lower, rising, falling, tighter, weaker, stronger and similar) among the five words before it.
  Neutral wording ("a change in the price") passes. Not scanned: not_claimed (where claim words and these phrasings
  belong), quotes, scenario names as printed, the source entries' fields and company names. A label of what others
  expect may name another institution's published expectation with the one claim word kept for that
  (thesis_sections.ATTRIBUTION_WORDS, singular or plural) and no other. A figure (digit run) in author text must appear
  in what the text cites (a figure's printed and plain value, year and period; a passage's whole quote; for the price
  record's series, its opening and latest figures) or among its element's computed outputs; text that cites nothing
  states none, and the thesis's own title and topic, the confidence basis, provenance, plain notes and log entries state
  no figures at all.
- Statements: {status, text, cites}: stated (a source statement), interpretation (the author's reading) or not_stated
  (not stated in the sources). not_stated cites nothing; the others cite at least one figure or passage, none twice.
- Sections. view: one statement. balance.tables (at least one): {id, title, gap computed|not_computed, why_not, rows};
  rows (at least one, years increasing) {year, kind historical|projection, demand_total (above 0), supply_total, lines
  [{label, figure}]}, every figure of the row's year and named once, a projection row's figures each with a scenario; a
  computed table draws every figure from one source, basis, scenario and unit and has no why_not, and a not_computed
  table says why not. differs (at least one): {id, about (a statement), others (at least one {cite, label}), differs
  (true or false)}. reasons (3 to 5) and risks (at least one): {id, title, statement, plain, measure}; only a risk's
  measure may be null (not tracked). conditions (at least one): {id, text, figure, comparator below|above, threshold
  (a plain decimal)}. exposure: movers (at least one) {company, moves (a reason's id), through, cites (at least one)};
  moved (at least one) {company, side producer|consumer, how (a statement), amount}, the amount stated {kind, figure}
  or computed {kind, per_unit (kg_per_unit), price (usd_per_tonne), unit_price (usd, or null)}, a computed amount's
  per_unit, price and unit_price (when given) each above 0. log (at least one): {date, kind
  opened|status|view|confidence|note, text, refs}; the first entry, and only it, is the opening, dated opened_on; dates
  do not decrease and are not after prepared_on; refs are distinct reason or risk ids, at least one for a status entry.
  price_record {series, opening, latest}: two figures (they may be one) from one source, in one unit, usd_per_tonne or
  usd_cents_per_lb (nothing is converted), each with a year and periods of one kind, the opening's not after the
  latest's. plain: nine notes (view, balance, differs, reasons, risks, conditions, exposure, log, price), beside each
  reason's and risk's own. not_claimed: at least one line. An element that cites no figure or passage is refused
  (ruling R15): the view through its statement (so a not_stated view, which cites nothing, is refused), a reason or
  risk through its statement or measure; every other kind is given its figures or passages by the fields its shape
  requires, and the page's reader refuses any element, of any kind, that lists no item.
- Comparisons: a reason's or risk's measure is {latest, previous, compare (revision or period), supports_when (a
  reason) or grows_when (a risk), each higher or lower, material_change_pct (above 0)}. Its two figures are distinct,
  of one measure, unit, basis and scenario, each with a year; years are compared as integers. From one source, that is
  one retained edition, compare must be period and the latest year after the previous one: a revision within one
  source (the same year) is refused. From two sources: one series and two editions, so the two sources' edition text
  differs (two files of one edition, such as a data release and a chapter of the same edition, are refused), the latest
  from a strictly later edition_date; revision compares the same year and the same period within it (both null, or the
  same month, quarter or day), period a later year. A period comparison, from one source or two, compares periods of
  one kind (years, quarters, months or days). A previous value of 0 is refused. The page states which comparison each
  status makes: two years within the same edition, or two editions, and the rule its status is read by, adding that
  the change is shown rounded to one decimal while the status is read from the exact figures. Preferring a previous
  edition when one is retained, and using one vintage where the latest edition restates the earlier year, are
  authoring practice, not schema rules.
- Statuses are computed on every read from the exact figures and never stored. change = (latest - previous) /
  |previous| x 100, in exact decimals. A reason is unchanged when the change is smaller than material_change_pct in
  either direction; otherwise it is strengthening when the latest figure is higher (or lower) than the previous one as
  supports_when names, and weakening when it moved the other way; a change equal to the threshold counts. A risk is
  likewise unchanged, materialising (the grows_when direction) or receding, and not_tracked without a measure. A
  condition has happened when its figure is strictly below (below) or strictly above (above) its threshold; a figure
  equal to the threshold has not.
- Computed values, by fixed code, ROUND_HALF_EVEN and comma-grouped, displayed exactly as author text is held to them:
  in a computed table, each row's gap = supply_total - demand_total at the precision of its figures, labelled surplus,
  deficit or balanced, and its weeks of demand = |gap| x 52 / demand_total, multiplied before dividing, to one decimal;
  a change in percent to one decimal; a condition's threshold at the precision written (threshold_value is the plain
  decimal; both are withheld with the condition); a computed amount's cost per unit = kg per unit x USD per tonne /
  1,000, in whole dollars, and, with a unit price, its share of that price from the whole-dollar cost, to one decimal.
  A not_computed table only sets published figures side by side; a stated amount computes nothing, and a computed one
  without a unit price computes no share.
  The page shows the served numbers; its fail-closed reader (frontend/src/thesis.ts) refuses a reply whose states,
  statuses, gaps, weeks, costs, shares or counts do not follow from its figures in exact decimals. It names a table's
  demand row and supply row by the measure every figure of the row states (their common leading comma-separated parts,
  so a qualifier only some add, such as ", estimated", stays on those figures; frontend/src/thesisTotals.ts), or by
  its side alone when they share none; a row is never called a total that its figures are not.
- Exposure map (presentation only; thesis-view-0.1 and the reply are unchanged; frontend/src/thesisExposureMap.ts,
  components/ThesisExposureMap.tsx and ThesisExposure.tsx; docs/copper-exposure-map.md): the "Who is exposed" section
  opens with a map ahead of its two exposure tables, which are unchanged. It gives plain notes on incidence,
  pass-through and operating exposure; one lane per company the thesis moves, on its served side, starting from a
  change in the copper price whatever its cause, with that side's stages kept apart (producer: revenue, margin,
  operating cash flow; user: input cost, its own selling prices, margin, operating cash flow) and, under them, the
  filing's statement with its served status, a stated figure's metric exactly as served, a computed amount as served,
  and the cited figures and passages to inspect; and one line per company that moves a reason, read only when the
  company and the reason are both available: the reason's measure (a stated line) when the ids it cites include the
  reason's latest measured figure, related to it (a not-measured line) otherwise. A legend names the three kinds of
  line in words (stated in a source, conditional mechanism, not measured); lines carry no arrowheads. The map reads
  only the reply's structured fields, names no company, reads no wording to decide a link and computes no number; no
  figure is placed on a stage, because thesis-0.1 does not say where a figure sits in the accounts. A withheld part
  gives the map its frame only (company, side and stages, or the reason it names with that reason's title as served,
  null when the title states a figure), never its statement, figure, metric, status or anything to inspect.
- On each read: each source is checked against data/sector-sources/copper/acquisitions/<approval_id>/
  outcome-<attempt>.json and its file <folder>/<name>. The record must state a complete acquisition with the entry's
  approval, attempt (the record's n), address, SHA-256, size and retained path; for a GET, HTTP 200, a
  complete-response hash, no other origin and body_completed_at equal to retrieved_at; for an owner download, origin
  owner_download, no HTTP status, an owner-file hash and recorded_at equal to retrieved_at. Then the file's size and
  SHA-256 must match. A selection is checked against the page's record outcome-<attempt>.json (a complete GET of the
  page: HTTP 200, a complete-response hash, the entry's address and retrieval time, and the page's size and SHA-256 as
  the entry's selection states them), its selection record selection-<record>.json beside it
  (thesis-selection-record-0.1, origin selection: the same page, the retained path, the kept file's size and SHA-256
  with hash_kind selection_file, and the kept paragraphs) and the kept file; the page itself is never read. The source
  is verified, changed (anything differs, or a record is not one strict JSON object) or missing (a record or the file is
  absent). A selection is read only when it names the page and the paragraphs its entry names; a quote is located in
  its kept paragraph. A verified file is read once, in memory, memoized per retained file
  and SHA-256 and never written: HTML as plain-text paragraphs (strict UTF-8; at most 60,000 paragraphs and 8,000,000
  characters; a marked section html_markup does not read, such as `<![bogus[`, makes the page unreadable), CSV as rows
  (strict quoting, in its declared encoding), XLSX one named sheet at a time without trusting the archive
  (thesis_workbook). A reader that meets a limit refuses the whole file, never reading part of it; only a
  workbook sheet whose own part fails is refused alone, leaving the other sheets usable. Each item is then located: an
  HTML item's quote in its paragraph (and a figure's as_shown in that quote); an XLSX figure's label cell reading its
  label and its cell holding the value (a text cell printing it exactly; a number cell storing a number that, rounded
  half-even to the value's precision, equals it); a CSV figure's label column reading its label and its column holding
  the value, in its row, under a header that names each of the two columns exactly once. Labels compare with
  whitespace collapsed. A PDF is never read: its figures and passages are transcriptions bound to the PDF by its
  verified SHA-256 only. A verified file that cannot be read keeps its state, and each item from it gets a problem
  naming the refusal. An item not found gets one problem naming its place ("not found where cited (sheet …, cell …)"),
  never the value or quote.
- Elements: the view; each balance table, differs entry, reason, risk and condition; each company that moves the thesis
  (mover-<n>) and each company it moves (moved-<n>), numbered from 1 in file order; and the price record. Each lists
  its items ({id, source}), its sources and not_found. It is unavailable when any of its sources is missing; it needs
  revalidation when any is changed or an item is not found or cannot be read; otherwise it is available, with no
  problems. An element that is not available shows its frame only (id, title, plain note, the table's gap mode,
  company, side, the reason it moves, the price series, its items); a title or series that contains a digit is
  withheld too, and every other field (texts, figures, a condition's threshold as written and as shown, computed
  values, statuses) is null, with its problems saying why. The reply counts sources and elements by state and
  carries "provider_called": false.
- Routes: GET /api/theses (each committed thesis's latest version, strictly loaded as content only: id, title, topic,
  latest_version, published_on and href /theses/<id>; no source is read), GET /api/theses/{id} (the latest version)
  and GET /api/theses/{id}/versions/{n}. 404 "No thesis has this id" for an unknown or malformed id; 404 "This thesis
  has no such version" for a version that is not 1 to 9999 in ASCII digits without a leading zero, or is not in the
  index. An invalid index, version file or chain refuses with 500, in the list too; a local read error is a 500
  naming only the error's type. No POST, PUT, PATCH or DELETE (405). Nothing is written, fetched or sent.
- Verified with SYNTHETIC retained files and two SYNTHETIC versions (tests/thesis_fakes.py: version 1 with a computed
  balance table and a computed exposure row, version 2 extending its log) in tests/test_thesis_*.py; the served
  replies are captured into frontend/tests/fixtures/thesis-*.json (available, version 1, catalog, draft, revalidation,
  unavailable) and read by the frontend's reader (frontend/tests/thesis.test.ts, thesisRulings.test.ts); `npm run
  test:browser:thesis` drives the page. The committed copper thesis is checked as content in the default run (valid
  and matching its index, published 2026-11-03, its edition dates, no contact address, every part unavailable without
  the retained sources). It is checked against the real retained sources only on explicit opt-in
  (SECOND_ORDER_THESIS_SOURCES=<the retained data/sector-sources/copper folder>, which the browser check also reads):
  every source verified and every element available, with the expected statuses; each figure from the MCS 2026 data
  release on a row whose Country, Statistics_detail, Year and Unit match it and whose Notes mark exactly the estimates,
  each described as an estimate; each IEA figure's cell under its year and scenario, inside the copper block; and
  reading changes nothing. thesis-0.2 and thesis-view-0.2 run on a SYNTHETIC version 2 (tests/thesis_chain_fakes.py:
  five covered cells, one partial, one observation with its line and a link shown apart) in
  tests/test_thesis_chain.py and test_thesis_chain_view.py, captured into frontend/tests/fixtures/thesis-v2-*.json and
  read by frontend/tests/thesisChain.test.ts. Copper version 2 is checked as content (its coverage map, the counts 8,
  13 and 4 adding to 25, the passages it adds, the line naming 2 March 2026, the ICSG link apart, version 1 unchanged)
  and, on opt-in, against the retained sources (all 14 verified and all 54 parts available, also on a copy without the
  IEA page; the selection, its record or the page's record removed or changed withholds exactly its 15 parts; the kept
  selection holds every quote and no chart data, markup or third-party name). A selection's verification, reader and
  schema rules run on a SYNTHETIC selection in tests/test_thesis_sources.py. `node tests/browser/thesis-v2-check.mjs`
  drives version 2 at 1280 and 390 px over a copy of the retained sources without the IEA page, the selection removed
  and then altered in the copy, and checks what the Sources footer says of it.
- Acquisitions, with records under data/sector-sources/copper/acquisitions/ and the retained files beside them (not
  committed): copper-worldbank-01 (three GETs: the Pink Sheet monthly workbook, the World Bank summary terms of use and
  the Commodity Markets Outlook of October 2026, PDF), copper-usgs-01 (two GETs: the Mineral Commodity Summaries 2026
  and 2025 copper chapters, PDF), copper-iea-2021-01 (one GET: the IEA's 2021 report on critical minerals, PDF),
  copper-sec-01 (eight GETs: the fiscal 2025 and 2024 10-Ks of Freeport-McMoRan, Southern Copper, Mueller Industries
  and Tesla, each request declaring a contact that the records note only as declared, never as an address),
  copper-usgs-csv-01 (two owner downloads, each recorded only on a size and MD5 match with its published item record:
  the MCS 2026 data release's commodities CSV and the MCS 2025 copper salient CSV) and copper-iea-dataset-01 (one owner
  download: the IEA Critical Minerals Dataset 2026; the 2025 edition is not offered), and for version 2
  copper-iea-commentary-01 (one GET: the IEA commentary of 2 March 2026; the page stays in the branch's worktree, and
  what is retained is selection 1, the IEA's own sentences; see Copper version 2). Version 1 cites 13 of the 17
  retained files. Not cited: the Pink Sheet's copper series (its Description sheet names third-party sources for it,
  and the retained World Bank terms say third-party data may not be reused without the provider's consent); the terms
  page itself, read for that decision; the IEA 2021 report (it states all rights reserved and restrictions on use and
  distribution, and its per-vehicle copper amounts are chart bars with no printed values); and the MCS 2025 salient
  CSV, which no measure needs once the latest release gives both years. docs/copper-thesis-sources.md records the
  terms read and each decision.

Copper version 1 (opened, prepared and published 2026-11-03; confidence medium) cites 13 sources (the IEA Critical
Minerals Dataset 2026; the USGS MCS 2026 data release and its 2026 and 2025 copper chapters; the World Bank's October
2026 Commodity Markets Outlook table; eight 10-Ks), 63 figures and 21 passages, in 23 elements. With the retained
sources, all 13 verify and all 23 elements are available; with none, all 23 are unavailable. The view (interpretation)
reads the IEA dataset: under Stated Policies, demand grows from 2030 to 2035 while the base case for mine supply falls,
base-case refined supply stays above demand, and the distance between demand and counted mine supply, already there
in the base year, widens after 2030, so the constraint the dataset shows is at the mine, not the refinery. Neither
differs entry departs from what others publish: one sets the dataset's other two scenarios beside Stated Policies, the
other quotes the World Bank's 2026 copper expectation with its label, as an expectation about the price and not about
the balance. Reasons: electricity networks +12.9%, electric vehicles +45.3% and the counted mine pipeline -15.6% (IEA
2035 against 2030, within one edition) and Southern Copper's expected production -5.6% (its fiscal 2025 and 2024
10-Ks) read strengthening; world mine output 0.0% (2025 against 2024 within the MCS 2026 data release) reads
unchanged. Risks: US copper recovered from old scrap +14.3% (the same release) reads materialising; demand outside
energy technologies +2.7% (IEA 2035 against 2030) reads unchanged; aluminium substitution and building in China are
not tracked. Neither condition (a later IEA edition putting 2035 base-case mine supply above, or refined supply below,
this edition's 2035 Stated Policies demand) has happened. Freeport-McMoRan, Southern Copper and Tesla move reasons;
Freeport-McMoRan and Southern Copper (producers) and Mueller Industries (consumer) are moved, each by an amount its
own filing states. The price record is the USGS U.S. producer cathode annual average (COMEX + premium) for 2025, 490 US
cents per pound, an estimate, as both opening and latest. The log holds the opening entry. Its stated limits: no table
computes a gap (the IEA table sets demand per scenario beside one base case for supply, with no figure for recycled
supply, and the United States refined table is one importing country's context, met by trade and stocks); no cost
per electric vehicle is computed, because no retained source prints a per-vehicle copper amount the thesis may use;
four IEA measures (three reasons and the other-uses risk) compare projection years within one edition, so their
statuses show the shape of one projection;
one material change, 5%, serves every measure and was set after the figures were read, and two statuses sit near it
(Southern Copper's -5.6% just past it; other uses' +2.7%, which half of it would read as receding); every PDF figure
and passage was read from the PDF's text layer, with no page image rendered (the one PDF figure is the World Bank's
expectation; the chapters supply passages only); and the price record is one USGS annual estimate, a record beside
the view, not evidence for it. Because no table computes a gap, the slice's planned minimum of one computed balance
table is not met; computed tables and computed exposure rows are tested only on the synthetic versions.

Copper version 2 (thesis-0.2, a draft prepared 2026-12-06, not published) keeps version 1's sources, figures and
passages, its view, confidence, balance, differs, reasons, risks, conditions, exposure, price record and plain notes,
adds the IEA commentary of 2 March 2026 and one log note (14 sources, 71 figures, 44 passages, 54 elements). Its table
has 8 cells covered (mine and refinery output, mining and smelting rigidity, the concentrate market's charges, control
and rigidity, and world demand), 13 partial (one producer's terms and price, stockpiles and share sold as concentrate;
mine output by country; a U.S. price, U.S. stocks, U.S. plants and U.S. end uses; one fabricator's pricing terms and
hedged inventory; smelter owners named for China only; China named the largest consumer without a share; where
aluminum substitutes, not how fast) and 4 not covered (concentrate stocks, how fast fabricators' output can change,
what end users pay for the copper in goods, copper held in goods). Exchange prices stay excluded. ICSG's forecast is a
link with its checked, attributed direction and no quantity, beside smelting and refining quantity and apart from the
observations; BHP's estimate is a link without its figure; S&P Global is not used. The commentary is kept as a
selection: 17 IEA sentence entries from paragraphs 154, 155, 159, 173, 174, 175, 181, 185 and 186, under the page's
section headings (5,459 bytes, SHA-256 `d7a43aa7…`; the page as received was 296,395 bytes, `6c510452…`, and is not
kept). With the retained sources all 14 verify and all 54 elements are available, the page absent. With the selection
or a record it needs missing or changed, its 15 elements read not verified on this read; the classes still read 8, 13
and 4.
