## Metals (comparison, stage 1)

`second_order/metals_usgs.py` (metals-usgs-0.2 at stage 1, 0.3 with stage 2) reads the retained USGS data-release
CSV; `metals_iea.py`
(metals-iea-0.1) reads two sheets of the retained IEA workbook; `metals_view.py` (metals-view-0.2 at stage 1, 0.3 with
stage 2, below) verifies both files and builds the read, and `metals_api.py` serves it. The engines read no file: the view verifies each file against its
acquisition record (thesis_sources.verify) and passes the rows or cells in. Every figure is the file's own number, or a
share, rank or ratio computed from the file's own stated total; nothing is curated, estimated, projected or compared
across the two sources. USGS and IEA scopes differ (the IEA's magnet rare earths against USGS's all rare earths, the
IEA's lithium content, graphite by grade) and are shown apart, never compared. The reply carries provider_called false.
- Sources: content/metals/sources.json, exactly {sources_version "metals-sources-0.1", sources}, two entries with a
  source entry's fields and these ids in this order: usgs-csv-2026 (the commodities data file, CC0 1.0, edition date
  2026-02-06, windows-1252) and iea-dataset-2026 (CC BY 4.0, edition 2026). Both are the copper folder's retained files,
  looked up by the same acquisition records. A missing sources file is 503, an unreadable or differently shaped one 500.
- USGS reader: the header must be exactly the twelve columns and every row must have twelve, else the part is refused.
  The reply holds one chapter per name in a fixed list of 45, in that order, each with its id (the name lowercased,
  runs of other characters one hyphen), the display name, whether rows are present, the critical-mineral mark
  (Yes, No, or null when mixed), whether a world table exists, the distinct other notes, its series, its
  years-of-reserves entries, its import-source groups and its net import reliance rows ({commodity, detail, year,
  value} as printed; the commodity since metals-usgs-0.3). A world table is the rows whose
  section starts with "World". A series is one (commodity, statistic, detail without a trailing ", rounded", unit,
  year) of the world table, in file order, with its world and other-countries cells and its named countries; a series
  id is the chapter, statistic, detail, unit and year ids joined by "/", and two series sharing an id refuse the part.
  A cell is {value (as printed), number (the plain decimal when the print is a plain number with optional thousands
  commas and decimal part, else null), notes}; the world cell also carries rounded, true when the world row's detail
  ends in ": rounded" or ", rounded" (USGS rounds that total), and the page labels it "World total (rounded by USGS)".
  Each series also carries unit_issue: null, or the fixed words of metals_usgs.UNIT_ISSUES for its id.
- Unit issues: UNIT_ISSUES names, by series id, a series whose unit the data file states in conflict with the printed
  USGS chapter. One today: vanadium/reserves/reserves/metric-tons/2025, which the file gives in "metric tons" (world
  21,000) while the vanadium chapter of Mineral Commodity Summaries 2026, page 2, heads the same column "thousand
  metric tons" (a factor of 1,000). The chapter is not a retained, verified source, so nothing is converted and the CSV
  is unchanged: the series' words begin "Unit in doubt:", name the chapter and page, and say that the quantities and
  the years of reserves are not shown and that the shares do not depend on the unit. The page shows those words above
  the table, "unit not shown" in place of the unit and "Not shown: unit in doubt" in place of every printed quantity
  (the reply keeps the printed values so the reader can recompute the shares), and keeps every share and the ranking,
  since a share divides two figures of the same column. An issue applies to its exact id only: printed in another unit,
  the series has another id and no issue. A conversion needs the chapter retained with an acquisition record first.
- Shares: a share exists only when the series prints exactly one world total and it is a positive number; it is the
  cell's number over that total as a percent to one decimal, half to even, computed with exact fractions. A cell
  printed in any other way ("W", "NA", ">2,000,000") is shown as printed and its share is its reason, "Printed as
  “W”". When a share cannot exist, every cell's share (the countries' and the other-countries cell's) carries the
  series' no_shares reason: more than one world total, no world total, a world total printed other than as a number
  ("The world total is printed as “>2,000,000”, not as a number"), a world total printed as zero ("The world total is
  printed as “0”, so no share can be computed"), or, for a series with no country rows and no other-countries row,
  "USGS prints no country for this series". A share is of the world total as printed; USGS rounds most world totals,
  so the shares of one series may add up to more or less than 100.
- Concentration: leader (the largest named country) and top3 (the three largest named countries and their combined
  share) rank only the countries USGS names; the page says so in its headings ("Largest named producer", "Three
  largest named producers", "Largest named reserves holder"), in a line above the comparison, under each table
  ("Ranked among the countries USGS names", with the other-countries group's own share where it has one) and in the
  concentration note. "Other countries" is one group USGS does not split ("Other countries (one group, not split by
  USGS)" in each table): it is never ranked and can hold more than a named country, so the combined share is not a
  complete ranking of the world. They are shown only when shares exist, every named country is printed as a number or
  exactly as a dash ("—" after trimming, which the design reads as zero), and at least 1 country is named for the
  leader, at least 3 for the top3 ("No countries
  are named", "Fewer than three countries are named"). A dash counts as zero in the order and the combined share: it
  never outranks a positive value, ties at zero go by name, and its own share stays withheld ("Printed as “—”"). Any
  other print (W, NA, XX, s, a range, a bound or a word) withholds both with the reason in words (a country printed "W"
  is named with its print: that country's size is unknown, so the order is too). Countries are ordered by size, ties
  by name. The other-countries cell never enters a ranking.
- Years of reserves: for each 2025 reserves series paired with the 2025 mine-production series of the same commodity
  and unit whose detail names "mine production" with the same qualifier, reserves over production, world totals, to the
  nearest whole year, half to even, labelled "at the 2025 rate; not a depletion date"; an exact ratio below 1 is shown
  as "less than 1" (the page: "less than 1 year"), never withheld for its size. The reason, when no figure is shown,
  comes from each series in turn, the reserves first: its own world problem, then its unit issue ("Reserves: Unit in
  doubt: ..."; vanadium). It is not a depletion date, and no price, technology or discovery is assumed.
- IEA reader: the workbook's layout is checked cell by cell (the sheet titles, the 2025 and forecast-year headers, the
  three scenario names, the supply year headers, each mineral's block labels, "Total demand" and the share row, the
  "Top 3 share" row, a positive total); any mismatch refuses the whole IEA part with its sheet, cell and rule (no
  value). Six minerals in a fixed order: copper, cobalt, lithium, nickel, magnet rare earth elements (mapped to the
  USGS rare earths chapter, with a scope note), graphite (all grades; natural mining and battery-grade supply blocks).
  Demand: rows by technology for 2025 and 2030-2050 in the Current Policies, Stated Policies and High Demand scenarios
  (IEA projections, marked), and energy_share, the workbook's stored share x 100. Supply, base case, mining and refining
  apart, 2025-2040: each country's value and its share of the printed total to one decimal, half to even; the rest of
  world; the printed total; top3_published, the stored value x 100, the IEA's own figure. Numbers are the shortest
  decimal that round-trips the stored number. The notes under each sheet are carried with each mineral.
- View: GET /api/metals returns {view_version, provider_called, deep (the default picks: copper, lithium, cobalt,
  rare-earths, nickel, aluminum), sources (each with its shown source fields and its verified, changed or missing
  state and detail), usgs, iea}. Each part is {engine, state, problem, chapters (usgs) or minerals (iea)}: available
  with its list and no problem, or withheld when its file is missing or changed (the verification's detail), cannot be
  read, or has a layout the reader refuses, with its list holding frames only (id, name and chapter from this code's
  constants, never from the file) and its problem in words. A USGS layout refusal gives the fixed problem text
  USGS_LAYOUT_PROBLEM, because a refusal message may carry file labels. A withheld part leaves the other unaffected.
  There is no write route; no route fetches.
- Frontend: metals.ts reads the reply fail-closed. A part is available only over a verified source; a withheld part
  holds frames only; every share, ranking, top-3, years figure, IEA supply share and stored x 100 figure is recomputed
  with exact fractions by the engines' own rules and must equal what the server shows, else the whole read is refused
  naming the place and the rule, never a value. It also checks each series id against the series' own chapter,
  statistic, detail, unit and year (made the server's way), each series' unit_issue against its own copy of
  UNIT_ISSUES (so a flag can be neither dropped nor added), and each years entry's pair: a 2025 Reserves series and a
  2025 Production series whose detail names "mine production", of the same commodity and unit, with the same
  qualifier (stage), else the read is refused even when the division would give the same figure; a flagged pair must
  be withheld with the unit issue's words, and an unflagged ratio under one must read "less than 1". It also checks
  the world cell's rounded flag (true or false), the reason for a world total printed as zero, each IEA mineral's
  chapter against the fixed
  mapping (copper, cobalt, lithium, nickel, rare-earths, graphite-natural) the page joins on, and each withheld frame's
  name and chapter against the constants (the chapter's display name and name; the IEA demand title and the mapped
  chapter). The page (pages/MetalsPage.tsx; components/MetalPicker.tsx, MetalsCompare.tsx, MetalDetail.tsx,
  MetalsMethod.tsx and MetalsBits.tsx; metalsPicks.ts, metalsWords.ts; metals.css) computes nothing. It keeps the
  reader's picks in the address as ?m=a,b (known chapter ids only, the first occurrence of each, ignored ids counted;
  the six defaults when none is valid) and its tab in the hash (#by-metal, #by-metal:<picked id>, #method; none for
  the overview; anything else is the overview, and a hash never adds a pick). It opens on a short header (one line
  on the sources' state; the full sentences when a part is withheld), the deep research entry, a closed picker and the
  Overview tab:
  - Deep research (components/MetalsDeepResearch.tsx, metalsResearch.ts; 2026-11-16): a strip under the header with
    one entry, Copper, which opens the copper desk, and one line on what it holds. The copper pages and the sentence
    that only copper has deep research wait behind a fold closed on arrival, rendered only while it is open. Fixed
    words; nothing is read, so the strip also stands under the error panel when the comparison cannot be read.
    Another metal is listed only once its research pages exist.
  - Picker: one button, closed by default, giving "<n> of 45" and the picked names; it opens a panel with a search
    box (name or id, ignoring case and punctuation), a checkbox per chapter in USGS order, Defaults, Clear and Done.
    Escape and Done close it and return focus to the button; a click outside or focus leaving it closes it; arrow keys
    move from the search box through the visible checkboxes, which stand in one column (0.5.34), so the list reads top
    to bottom in that order. The panel stays inside the screen at phone width.
  - Tabs (the ARIA tabs pattern: arrows, Home and End): Overview, By metal, Method & sources; only the selected
    tab's panel is rendered.
  - Overview: one row per picked metal and 2025 production stage (mine, smelter, refinery and the like, as printed),
    a pick with none getting one row that says so (stage, top named producer, three largest named, top named reserves
    holder, years of reserves). A figure that is not shown gives a short label (metalsWords.shortReason: "Order
    unknown", "World total not a number", "No matching series", "Unit in doubt" and the like, never a claim its reason
    does not make) and a "Why?" button that opens the full reason in place. Each years figure has the caveat "at the
    2025 rate; not a depletion date" in its heading and one click away beside it. A line under the title says the
    ranking is among the countries USGS names, with "Other countries" one unsplit group; "How to read this table"
    opens the longer words. A metal's name opens it under By metal. A withheld USGS part gives a banner and rows saying
    "Withheld", with the problem behind "Why?". Its reserves column uses the reserves series paired with the row's
    production by the years-of-reserves rule (reservesFor in metals.ts, from the years entries), else the chapter's
    only 2025 Reserves series, named by its printed detail, else "No matching 2025 reserves series".
  - By metal: the picked metals as tabs, one metal open at a time. Its USGS tables sit in parts closed on arrival
    (Production, Reserves, US imports and reliance, Notes in the USGS file; a part with a unit issue is flagged "Unit
    in doubt" before it is opened), and, for the six IEA minerals, the IEA part apart (its scope note, then Demand by
    technology, Supply by country and the workbook's notes, each closed).
  - Method & sources: this read's source sentences, the plain notes (metalsNotes.ts: they name no metal, company or
    country and state no price direction, forecast, recommendation or cause) and the Sources list with each file's
    terms. A chapter without a world table (germanium, rare earths (heavy), thallium) says so.
- Withholding: when a part is withheld, its regions of the page hold no value, share, country, detail, note or reason
  that only its file holds (not in rendered text, hidden or collapsed text, or any attribute); only frames (names) are
  shown, the other part's values stay, and the page's own words are the same as with both parts available.
- Tests: the default suite reads SYNTHETIC files (tests/metals_fakes.py) through test_metals_usgs.py,
  test_metals_iea.py and test_metals_api.py, which cover the shares, withheld prints, the reasons above, the layout
  refusals and the withheld parts; the frontend reader is tested against captured replies; and
  frontend/tests/browser/metals-check.mjs (with its plumbing in metals-kit.mjs) drives the page: the picker opened and
  closed by keyboard, click and focus, several picks, picks kept through a reload and a change of tab, the tabs and
  hash, each "Why?", one metal at a time, every metal visited with its parts open for the withholding checks (in every
  tab, hidden text and attributes included), accessible names, and phone width (npm run test:browser:metals; served
  by tests/review_browser_server.py --metals synthetic, or, as an opt-in, SECOND_ORDER_THESIS_SOURCES=<the retained
  copper folder> against the real files, read-only, proving the folder unchanged; SECOND_ORDER_SCREENSHOTS=<folder>
  saves desktop and phone screenshots).
- Current limits: the USGS code key (W, NA, E, XX, s and the like) is not retained, so a print is shown but not
  explained; only the dash is read, as zero, and only to order countries (the design's "a dash for zero"); no stocks,
  owners or by-products are shown (stage 3 of the design; stage 2, below, adds indicators, uses and cited events); a leader or top 3 is withheld where a named
  country is printed W or another non-number (NA, XX, s, a range, a bound or a word), for example lithium's 2025 mine
  production (United States, W), while a dash no longer withholds one (copper's 2025 mine production, Germany "—", now
  has its leader and top 3); vanadium's 2025 reserves carry a unit issue, so their quantities and years of reserves
  are not shown until the printed chapter is retained and verified; rankings cover named countries only, "Other
  countries" being unsplit; three chapters have no world table;
  the IEA covers six minerals; USGS and IEA scopes are never compared. See docs/metals-comparison.md.
