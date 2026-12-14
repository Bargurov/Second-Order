## Copper tools (coverage calculator and producer comparison)

`second_order/copper_inputs.py` (copper-inputs-0.1) loads the committed inputs catalogue and checks it against the
retained copper folder; `copper_coverage.py` (copper-coverage-0.1) is the coverage calculator; `copper_producers.py`
(copper-producers-0.2) the published producer unit-cost comparison, the company-stated projects and the
capital-recovery panel; `copper_scenarios.py` (copper-scenario-0.1) the write-once scenario records;
`copper_linked.py` reads Bagdad's later company statement from the verified FCX research; `copper_tools_view.py`
(copper-tools-view-0.2) builds the read and `copper_tools_api.py` serves it. They are tools beside the copper thesis,
not part of it: thesis v1 is unchanged, nothing here writes a view, and every number is a published figure, a user's
assumption or a value fixed code computed. Nothing is a projection by this project, a view on a price, a balance of
supply and demand, a cost curve or an incentive price of the project's own.
- Catalogue: content/tools/copper-coverage/inputs.json, exactly {catalog_version, id, prepared_on, sources, figures,
  passages}. Its five sources are copper v1's entries for the IEA Critical Minerals Dataset 2026 and the fiscal 2025 and
  2024 annual reports of Freeport-McMoRan and Southern Copper, unchanged (a default-run test compares them). Figures are
  thesis figures without a period, plus checks; units kt, t, t_per_year, mlb, mlb_per_year, blb, usd_per_lb,
  usd_million, usd_billion and percent. An XLSX figure's checks name further cells of its sheet that must read as stated
  (the year and the scenario above its column, its block, the sheet title). An HTML figure sits in running text
  {paragraph, quote} or in a table {paragraph, label_paragraph, label, column, header_paragraph, header}: every table
  cell is its own paragraph, the cell reads exactly as printed (an amount in parentheses is negative), it is the
  column-th number cell after its row label and at most 40 paragraphs after it, and a column header before the label
  reads as stated. Passages quote an HTML paragraph or the whole text of one workbook cell. The catalogue holds exactly
  the figures and passages the tools read (199 and 24): anything else refuses the read (500); a missing catalogue is 503.
- On every read each source is checked against its acquisition record (thesis_sources.verify) and each item located:
  verified, not_found, unreadable, source_changed or source_missing. Only a verified figure has a value and only a
  verified passage has text; a problem names the place, never the value. An output that uses an item that is not
  verified is withheld and names it.
- Coverage (exact Decimals): for 2030, 2035 or 2040 and one IEA scenario (Current Policies, Stated Policies, High
  Demand), R = D - M_c, demand not covered by the counted mine pipeline: the IEA's total copper demand less its
  base-case "Copper - Mining" supply. Also R as a share of D (one decimal), R's change since the dataset's base year 2025,
  and its exact decomposition into each published demand row's change, the change in the published non-additivity
  epsilon (the printed energy-technology total minus its printed parts) and delta (the printed total minus energy and
  other uses), and the change in counted mine supply. R is a requirement on other sources (recycling, mines not yet
  counted, stocks or lower demand), never called a deficit; nothing computes a gap, a balance or weeks of consumption.
  The IEA base-case "Copper - Refining" series is shown apart under its source name, with the supply sheet's two notes
  and three things they leave unknown (an output or a capacity basis, scrap refining, a check against feed); it is
  never added to mining supply or set against demand.
- Controls (three, all in kt, none with an invented default): copper used in electric vehicles and copper used in
  electricity networks, each a published scenario's value, the published "Wider direct current (DC) technology
  development" case (networks under Stated Policies and High Demand only) or an entered non-negative value; and a
  counted mine supply adjustment, a signed change in kt or a non-negative factor per country. A change is applied to the
  printed total, D' = D + the sum of (x' - x), never rebuilt from parts; M' = M + dM or M + the sum of (f - 1) M_c. A
  mine change may be tagged with one of two company reference magnitudes (Freeport-McMoRan's change in PTFI expected
  sales, 650 million pounds x 0.45359237 = 294.8350405 kt; Southern Copper's change in expected production, 54.4 kt) and
  must then equal it exactly. Flags: hybrid (a component from another scenario than the total), technology case, user
  value, outside all three IEA scenarios, reference magnitude. Inputs are plain decimals as text (at most 30
  characters and 10 decimals). Recycling is not an input in this version: a request naming recycling, scrap or
  secondary supply in any field is refused (422) before anything is read or written.
- Perturbations: one-at-a-time effects on R around the published baseline, in a fixed order (EV copper, networks, the
  networks technology case, the two reference magnitudes, an entered mine change when there is one, the joint
  published totals), each with its kind of range, never ranked and never given a probability.
- Display: a computed kt value is shown exactly up to five decimals, else to the tonne (three decimals,
  ROUND_HALF_EVEN) and marked rounded; the exact value is kept and feeds every later step.
- Producer comparison: Freeport-McMoRan's U.S., South America and Indonesia divisions and its consolidated figures, and
  Southern Copper's consolidated figures, for 2025, beside a fixed comparability matrix (period, unit, denominator,
  geography, by-product treatment, scope, integration, credits that move with other metals). A row with credits or
  charges is shown only when its figures before credits, its credits and its charges add exactly to its stated unit net
  cash cost; otherwise it is withheld. Cash margins (revenue per pound minus unit net cash cost) only for the three
  divisions whose own revenue per pound is retained; Southern Copper's is withheld. Fixed texts say what reported
  division averages can and cannot establish: they are not any mine's avoidable cost, so they say nothing about closure,
  new supply, the industry's marginal cost or an industry incentive price. Rows are not ranked or averaged.
- Projects: company-stated capacity, capital, timing passages and incentive prices for Bagdad, El Abra, Tia Maria, Los
  Chancas and Michiquillay, with capital per tonne of annual capacity (whole dollars) where both are stated; El Abra
  states no capital. Brownfield and greenfield values are not compared or averaged.
  - Bagdad is two rows, one per company statement, each computed on its own figures only (a pair never takes capital
    from one statement and capacity from the other; the reader refuses one that does). First, bagdad-2026-11-04, the
    company's estimates in its approval release, stamped "Company estimates · stated <date> · Freeport-McMoRan news
    release" with the documents' terms; second, bagdad, the 10-K statement as before, stamped "Earlier statement ·
    signed <date> · <the source's title>". Each stamp's date comes from its source's metadata.
  - The later row's records come from copper_linked's fixed table: nr-bagdad-capex-estimate (capital),
    nr-bagdad-cu-increment (the incremental long-term annual rate, labelled so; the total is not used because the
    capital is incremental), nr-bagdad-breakeven-cu with nr-bagdad-breakeven-mo as its condition (break-even
    economics), nr-bagdad-construction-years, and the passages nr-p-board-approval and q3-p-bagdad-approval (the
    approval, release and 10-Q), nr-p-schedule (the start of production, shown as words only) and the caveats
    nr-p-cost-risk and nr-p-estimates-change (under its capital). The reply's "linked" block holds them with the two
    sources' title, form and date. The reader refuses a linked figure whose printed figure does not read as its value,
    and a row that names a record outside its own statement or in another role: every id in a row's capital, capacity,
    incentive, break-even, construction, passages and caveats is a linked record with that field's role on the later
    row, and a catalogue figure or passage on any other row (break-even and construction only ever linked).
  - All or nothing: an unverified release or 10-Q, a table entry that differs in kind, unit, source or page, or an FCX
    package that cannot be read (CompanyRefused, OSError, KeyError, ValueError, TypeError or AttributeError, at that
    read only) withholds every linked entry with one reason; the later row then shows that reason and no value, and the
    earlier row, the other projects, the coverage view, the capital charge's other rows and the scenarios are served as
    usual (200). No 10-K figure is promoted to current.
  - Break-even economics is its own field and column ("Break-even economics, as stated"); incentive prices stay in
    theirs, and the reader refuses a break-even record among them. Two fixed notes follow the table: neither term is
    defined in these documents and neither is derived from the other; the company gives a first production target and
    a long-term annual rate but no year-by-year path, and nothing between them is shown or assumed. No Bagdad volume
    enters the coverage calculator.
  - Product code holds record ids, roles, unit codes and wording only: every number, date and quote of the later row
    comes from the records and the sources' metadata at read time (a default-run test scans the changed files). Until
    2026-11-11 the release and the 10-Q were retained from the company's investor-relations host for personal,
    non-commercial use, so no public output (the README, its images, a published screenshot or page) showed the later
    row. They are now read from their SEC EDGAR copies (exhibit 99.1 to a Form 8-K, and the 10-Q), and the row's
    stamp states its terms as "SEC EDGAR copy (exhibit 99.1 to Form 8-K); public filing". The earlier copies are
    kept privately and no longer read.
- Capital-recovery panel: no defaults. For an entered rate in percent (0 to 100, at most four decimals) and a whole
  number of years (1 to 100), CRF = r(1 + r)^n / ((1 + r)^n - 1) for r > 0 and 1/n at r = 0 (the capital recovered
  evenly, with no return), and each project's capital charge per pound of stated capacity, exact fractions until shown
  (CRF to six decimals, charges to three). It ignores construction-period interest, ramp-up, sustaining capital, taxes
  and royalties, and closure; it never solves for a price; its inputs are never stored. Each Bagdad row has its own
  charge, on its own statement's capital and capacity; the reader refuses a reply that withholds a row the loaded view
  shows ("reload the page").
- Records: copper-scenario-0.1 {record_version, engine_version, definitions_sha256, catalog {version, sha256}, label
  (1 to 80 characters, refused with a claim word or a view on a price's direction), baseline, assumptions, figures [{id,
  value, source, source_sha256}], result}, with no commentary field; its id is the SHA-256 of its canonical JSON. The
  file data/scenarios/copper/<id>.json, {id, created_at, record}, is written once with exclusive creation: 201 when
  new, 200 with nothing written when it exists, 409 when an existing file does not match its id (never overwritten) or
  the result has a withheld output. On read each record is verified (its figures unchanged and the engine reproducing its
  result exactly), unavailable (a source missing), needs revalidation (with its reasons) or invalid (kept, never used);
  records of another version are counted only. A future authored thesis version may cite a record's id.
- Routes (operator API): GET /api/tools/copper (the whole read) and GET /api/tools/copper/scenarios; POST
  /api/tools/copper/preview (a scenario and the record it would save; writes nothing), POST /api/tools/copper/scenarios
  (saves once) and POST /api/tools/copper/capital-charge (writes nothing). The POSTs accept only same-origin JSON with
  the header x-second-order-scenario: 1. Every reply carries provider_called false. create_app takes copper_inputs_dir,
  copper_sources_dir (default: the thesis's copper folder) and copper_scenarios_dir; the whole read and the capital
  charge also read company_research_dir and company_sources_dir (the FCX page's folders), and the preview, the save and
  the scenarios list never do.
- Tests: the default suite reads SYNTHETIC files whose numbers copy the published values (tests/copper_fakes.py), so the
  design's worked example reproduces; one opt-in class (SECOND_ORDER_THESIS_SOURCES=<the retained copper folder>)
  verifies the committed catalogue against the real sources, read-only, and proves the folder unchanged. The frontend
  reader is tested against replies captured from the server (frontend/tests/fixtures/copper-*.json), and
  copper-tools-check.mjs drives the page, with the same opt-in. Bagdad's later statement is read from a SYNTHETIC FCX
  package by default (tests/fcx_fakes.py: the committed research with made-up documents, and variants that change,
  remove or break one thing each, among them an unrelated record without a value); one opt-in class reads the retained
  FCX documents read-only, and the page check serves them with the review server's --company-fcx synthetic or
  retained. A record saved before this change (tests/fixtures/copper-record-87425ba.json) must still verify, and the
  catalogue's file hash and digest are pinned.
- Current limits: world recycling, stocks and the IEA's demand basis are not retained, so no balance is computed; the
  AI part of the question is named and not measured; two producers are not a cost curve; the reference magnitudes are
  company guidance, not projections; the IEA "Copper - Refining" series' basis is unknown.
