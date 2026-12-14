## Metals (stage 2: research layer)

Stage 2 adds three engines and three parts to the reply (metals-view-0.3; 0.4 for metals-research-0.2's dated events)
and, for each metal, a snapshot and five folds
to the page. Read-only like stage 1: nothing is acquired, fetched or sent to a model, nothing is written, every reply
carries provider_called false, and no figure here is estimated, projected, scored or combined across the two sources.
- Reply: GET /api/metals now returns {view_version "metals-view-0.4", provider_called, deep, sources, usgs, iea, risk,
  uses, research}. Each new part is {engine, state, problem, ...}: risk (chapters), uses (entries) and research
  (written_by, metals). risk is available exactly when usgs is, and withheld with the USGS problem when it is; uses is
  read from the IEA workbook apart from the iea part, so a layout refusal there (metals_view.USES_LAYOUT_PROBLEM) never
  withholds the iea part, and its problem is the workbook's when the file is missing or changed; research is available
  unless its notes are not the shape this version reads (RESEARCH_PROBLEM). A withheld part holds frames only. A
  changed USGS file therefore makes every risk figure and every research link on it unavailable; a changed workbook
  does the same for uses and the links on it; the other part stays.
- metals-risk-0.1 (metals_risk.py): reads no file; it takes the usgs chapters and the same raw rows. Per chapter: for
  each 2025 Production and Reserves series, named_share (the named countries' figures added, over the printed world
  total, percent to one decimal), over_total (the named figures exceed the printed total, which USGS rounds), and the
  HHI as two bounds, hhi_low and hhi_high (the sum of each named country's squared share times 10,000; the low bound
  treats the unnamed "Other countries" as spread so thin it adds nothing, the high bound as one holder of all that
  remains), or a reason when the series has no shares or a named country is printed other than as a number or exactly a
  dash (a dash counts as zero). Exact fractions, half to even. stages: each 2025 production series with a stage read
  from its printed detail (other if the detail names an export, as mercury's "Mine production: exports" does; else
  mining if it names "mine", refining if "refin" or "smelt", else other) and the
  series' own leader (CR1) and top3 (CR3); missing_stages, the names among mining and refining with no 2025 production
  series, said so and never filled from another stage; leaders_differ, whether the first mining and first refining
  leaders are different countries (null when either is not shown); most_concentrated, the stage whose leader holds the
  largest share; alternatives and reserves_only, named countries whose share of world reserves is larger than their
  share of world mine output in the paired 2025 tables (and those named only in the reserves table), a comparison of
  shares and not a capacity; us: the chapter's first 2025 net import reliance row as printed, {commodity, detail,
  value}, each import-source table's largest source,
  three largest, and HHI bounds with coverage against 100 (a reason when a named source is printed other than as a
  number), and the US secondary-production rows. There is no composite score.
- metals-iea-uses-0.1 (metals_iea_uses.py): reads sheets 3.2 (energy demand by mineral, kt) and 3.1 (by technology) of
  the retained IEA workbook, the layout checked cell by cell, any mismatch refusing the whole part. Each entry is one IEA
  name mapped by a fixed table to a USGS chapter, with a scope note where the IEA's scope differs (lithium content,
  iridium apart from other PGMs, rare earth elements as the IEA lists them); the total of 2025 and of each scenario and
  year (Current Policies, Stated Policies, High Demand; 2030 to 2050, IEA projections), and, where sheet 3.1 splits it,
  each technology's values and its share of the 2025 total to one decimal, half to even. A technology block must print
  the same total as the mineral's row on every key, else the part is refused. Sheet 3.2's Boron and Total rows are
  skipped by name; any other label the mapping does not hold refuses the part at its cell, so a renamed or added IEA
  mineral never drops out unseen. Only energy technologies are covered; a metal with no entry says so.
- metals-research-0.2 (metals_research.py; 0.1 had no event dates and no IEA base): content/metals/research.json, exactly {research_version, written_by,
  metals}, per chapter id {thesis, uses, substitution, recycling, events, chains}, any other key or kind refusing the
  whole file (the research part is then withheld). Written by the assistant from the figures and retained sources, not
  reviewed by the owner (WRITTEN_BY, shown on every chain). A chain has a title, an assumed starting disruption, links,
  who is directly and indirectly exposed, who may gain or lose and through what, what could soften it, and what the data
  shows against what is assumed. Every link is one of three kinds, labelled on the page: measured (a ref naming a
  stage and figure, a reliance year, or an IEA name and technology: a figure the page already shows, or unavailable
  with that part's own reason, never a new number), stated by a source (a passage of the copper thesis, the only
  thesis cited, which thesis_view checks against its retained source on every read; each cited passage carries its
  source entry's title, publisher, edition and edition date, null only when the thesis cannot be read; shown as
  "Title · Publisher, edition · place" when verified, else withheld with the reason) or hypothesis (neither, labelled
  "Hypothesis — not measured or stated by a retained source"). An IEA link over an entry with no technology split says
  "The IEA's table gives no technology split for <name>"; an IEA link that is shown reads "<share>% of 2025
  energy-technology demand (<technology's kt> kt of <entry's total> kt)". Events are cited passages, each {passage,
  kind, when}: `when` is the event's date as its quote gives it (4 to 40 characters with a four-digit year), and once the
  quote is verified it must contain `when` exactly, else the file is refused; only an event whose quote is verified on
  this read is shown as an event.
  Today the notes hold chains for copper, cobalt, lithium, rare earths, nickel and aluminum, and copper's uses,
  substitution, recycling and two events.
- Reader (metalsStage2.ts, called by metalsRefusal after the usgs and iea parts pass): holds each event's `when` to the
  same rules (in its quote once verified); recomputes each risk figure from
  the series cells and import rows (exact fractions), each uses share from the entry's numbers, and each measured link
  from the reply in the server's own words; holds each cited passage's fields to its state (a verified passage has
  its quote, source, title, publisher, edition, edition date and place; one changed, missing or not found has all but
  its quote; one the unreadable thesis leaves unavailable has none); checks the frames of a withheld part. A mismatch
  refuses the whole
  read, naming a place and a rule, never a value.
- Page, per metal (By metal): a Snapshot, always open, whose items each name their source (largest named producer by
  stage; largest single-country share, by stage; largest named reserves holder with years of reserves; US net import
  reliance (the first 2025 row; where the chapter prints more than one, named by its commodity, "One of N 2025 figures
  USGS prints for this chapter" beside it, as in Supply chain and the Overview, which then also names its basis); the
  critical-minerals mark; a unit issue where there is one; the IEA's energy-technology demand for 2025), then folds
  closed on arrival, each with a line on what it holds and opened and closed with Enter or Space: Production and
  Reserves (stage 1), Supply chain, Concentration & risk, Industrial uses, Geopolitical exposure, Economic
  transmission, US imports, USGS notes and the IEA part. A fold's blocks are named by their source and set apart (USGS,
  IEA, quoted from retained sources) and never joined by country.
  - Supply chain: the printed 2025 stages, mining then refining then any other, each with its largest and three largest
    named countries; a missing stage reads exactly "USGS's file has no <mining|refining> table for this metal"; final
    products always read "Final products: no retained source covers this stage."; US import dependence and secondary
    production; possible alternative sources (a share comparison, not a capacity); the IEA's mining and refining by
    country in a block of its own, labelled a separate source and not re-ranked; recycling and substitution as quoted.
  - Concentration & risk: per 2025 production and reserves table, CR1 (the largest named country's share), CR3 (the three
    largest named, combined) and the HHI as its low-high range with the named countries' coverage beside it ("named
    countries 37.4% of the world total", or "..., over the printed total"), then the same for each US import-source
    table (coverage of US imports). Each indicator's heading has an About note (a button; its formula, source and
    data year). No score combines them.
  - Industrial uses: under the note "Demand from energy technologies only, as the IEA scopes them; other industrial
    uses of this metal are not in this table.", the IEA's energy-technology demand by technology for 2025, each technology's share of it and a
    chosen scenario and year (its own two selects), the share of energy technologies in the IEA's total demand for
    the six IEA minerals, end uses quoted from retained sources (copper only), and a note that industrial importance,
    strategic criticality and supply risk are different things.
  - Geopolitical exposure: structural indicators only (the largest named country at each stage and in reserves, whether
    one country is largest at several stages, the largest US import source of each table), and events only from a
    cited passage verified on this read, each quoted with its source's title, publisher and edition and its place,
    its caption giving its kind and date ("Supply disruption · September 2025"), under the note that each event is a
    past one, dated as its source dates it, and that this is not a news feed;
    otherwise exactly "No verified event is retained for this metal. Events appear here only from a retained primary
    source (an official publication or a filing), dated." A cited passage that is not verified is listed apart under
    "Cited, not verified on this read" with its reason and no kind or date. A value the source holds but that cannot be ranked
    or compared reads "Not shown" with its reason; "Not in the retained sources" is kept for data that is absent.
  - Economic transmission: the written-by sentence, then each chain with its links in order, each labelled Measured
    (its value, with the coverage beside an HHI; or why it is not shown), Stated by a source (the quote, source and
    place, or why it is withheld) or Hypothesis, then, under "The assistant's reading" ("Who is exposed, who may gain
    or lose and what could soften it: not measured, and not stated by a retained source."), the exposed, the
    may-gain-or-lose lists and what could soften it, then what the data shows and what is assumed. Copper's links to the copper thesis for company exposure.
  - Overview: a Leaders | Concentration switch (two buttons, aria-pressed): Concentration shows, per picked metal and 2025
    production stage, CR3, the HHI range with its coverage and US net import reliance as printed.
- Withholding (additional): with the USGS file changed, the snapshot, supply chain, concentration, exposure and every
  USGS link of research show the risk part's problem (in each block that holds USGS figures) and none of its values, words or reasons; with the IEA
  workbook changed, the same for uses and the IEA links; the other part stays. The browser check proves it by changing
  one byte of each synthetic retained file and scanning every metal, with every fold open, in every tab. The scan leaves
  out the page's own fixed words, each checked apart: the link badges, the About notes, the selects' options, each chain's
  link count, the five new folds' teasers, the Concentration view's scope words, the page's own IEA year labels where
  they stand (year headings, marked year labels, year-keyed attributes and the year a table frame's name ends with; a
  year printed anywhere else is scanned, which a negative control proves) and one-character values.
- Tests: tests/test_metals_risk.py, test_metals_iea_uses.py, test_metals_research.py and test_metals_api.py (synthetic
  files, tests/metals_fakes.py; the committed research.json against them); the frontend reader against captured
  replies (tests/fixtures); and frontend/tests/browser/metals-check.mjs with metals-kit.mjs (plumbing and the value
  lists of each part), metals-stage2.mjs (each part read off the page and compared with the reply, in any state of
  the sources), metals-controls.mjs (Enter and Space on each new fold, on copper and cobalt; six About notes driven from the keyboard on two metals; the uses
  selects set in code; the Overview switch with Tab, Enter and Space,
  and phone width) and metals-shots.mjs (screenshots): npm run test:browser:metals, synthetic (the server copies the
  committed research.json beside the synthetic sources, so copper's cited events stay unverified) or, opt-in,
  SECOND_ORDER_THESIS_SOURCES=<the retained copper folder> (copper's two events verified and quoted).
- Current limits: no retained source covers final products; the IEA's uses are energy technologies only, so uses
  outside them are quoted for copper alone; no official export-control or sanctions source is retained, so none is
  shown; events are copper's two cited passages only; the HHI is two bounds because "Other countries" is unsplit, not
  a point estimate; there is no composite score, ranking of metals or price view; the research notes are
  assistant-written and unreviewed by the owner, and their stated links rest on the copper thesis's retained sources
  alone (a passage not verified on this read is withheld). See docs/metals-comparison.md.
