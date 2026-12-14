## Fuels page (reference, personal use)

`second_order/fuels_sources.py` (fuels-sources-0.2) checks the committed source-terms record;
`fuels_snapshots.py` (fuels-snapshot-0.2) writes and verifies the snapshot files; `fuels_eia.py` (fuels-eia-0.1) is the
only fuels module that touches the network; `fuels_crack.py` (fuels-crack-0.1) is the exact arithmetic;
`fuels_notes.py` (fuels-note-0.1 and 0.2) checks and fills the committed notes; `fuels_view.py` (fuels-view-0.7; 0.6 adds the manual events' part, 0.7 `rounds`: the weekly
expectation trial's rounds on WDISTUS1) joins them into
one read, `fuels_api.py` serves it and `fuels_cli.py` holds the two commands. Stage 2 adds `fuels_situation.py`
(fuels-situation-0.1, the windows and the split) and `fuels_mechanisms.py` (fuels-mechanisms-0.1, the checked
mechanism files). It is a reference page: the prices are published figures read from EIA's open data API (until
0.5.39, from FRED), the crack is computed and labelled so, and nothing here enters a research score, a freeze or an
assessment.
- Series and terms: content/fuels/sources.json, exactly {sources_version, prepared_on, page_label, credit, terms,
  series}, is checked strictly on every read (an unexpected or missing field refuses with 500 naming the field, never a
  value; a missing file is 503). Its five series are fixed in order, each with its EIA series id, API route and EIA
  page fixed in code, so no role can name a futures contract or a series of another definition: Brent RBRTE
  ("Europe Brent Spot Price FOB", usd_per_bbl), WTI RWTC ("Cushing, OK WTI Spot Price FOB", usd_per_bbl), New York
  Harbor gasoline EER_EPMRU_PF4_Y35NY_DPG ("New York Harbor Conventional Gasoline Regular Spot Price FOB") and diesel
  EER_EPD2DXL0_PF4_Y35NY_DPG ("New York Harbor Ultra-Low Sulfur No 2 Diesel Spot Price", usd_per_gal), all on the
  route petroleum/pri/spt, and Henry Hub RNGWHHD ("Henry Hub Natural Gas Spot Price", usd_per_mmbtu) on
  natural-gas/pri/fut. Each carries the description and units text EIA must give it, daily cadence, weekly
  publication, publisher, EIA's page, the data vendor where EIA names one (Henry Hub: "Refinitiv, an LSEG business", from
  EIA's natural gas price notes, which must be one of the series' listed terms; EIA's petroleum spot notes name none,
  so the four others carry none), the scope personal_and_private_demo, the basis of the use (it records that EIA calls
  government publications public domain and material licensed by others possibly protected, and does not call these
  series public domain), `public: not_assessed` and the ids of the listed terms (each with a title, URL and the date
  it was read: EIA's Copyrights and Reuse, its API Terms of Service Agreement and its two notes pages). The fixed
  credit reads "Spot prices from the U.S. Energy Information Administration (EIA), retrieved through its open data API.
  EIA does not endorse this page." Displayed values are rounded half-even to 2 places (per barrel and per mmbtu) or 3
  (per gallon).
- Refresh: `python -m second_order fuels refresh [--start YYYY-MM-DD]` is the only way a price enters
  (`--weekly-only` requests no price, and `--weekly-only --series ID` one weekly series; see the weekly supply
  section). It uses
  EIA_API_KEY when set, else the stored key (below), and asks, per series, GET https://api.eia.gov/v2/<route>/data/
  with its series facet, frequency daily, data[0]=value, start (400 days before today's New York date unless
  `--start` is given) and end (that date), period ascending, length 5000 (EIA's maximum) and offset, paging until the
  reply's stated total is reached. It appends one
  snapshot file data/fuels/snapshots/<sha256 of its canonical JSON>.json, written by a temporary file and a rename
  (write-once; an identical refresh is not duplicated; reads ignore a `*.tmp` file). A series is kept only when it came
  back whole and is the series the record names; otherwise it is stored as `refused` with its problem and no
  observations, the other series still stored: a row of another series; another description or units (the problem
  names both); a reply that is not daily; a period that is not a day, lies outside the window or does not strictly
  increase; pages that overlap; a value that is neither a plain decimal in ASCII digits (kept as the exact text EIA
  sent, never passed through a binary float) nor null (a missing day, kept); a warning in the reply; a total that is
  missing, unreadable, more than the window's days or changes between pages; rows that end before the total or exceed it; no
  rows; a reply that is not JSON; or an HTTP error other than those that abort. A network error or HTTP 401, 403, 429 or
  5xx aborts the refresh with nothing written.
- The key: it is sent as the api_key parameter EIA requires and is never stored, logged, printed or put in an error
  message. EIA echoes it in `request.params`: that field is dropped before a reply is hashed or read, and a reply that
  holds the key anywhere else (or a reply that is not JSON and holds it) aborts the refresh with nothing written. A
  failed request is reported by its HTTP status and EIA's error code only when that code is a plain code that does not
  hold the key; a network error by its type only (httpx's text holds the URL, which holds the key).
- The stored key (0.5.40): `fuels key set` keeps the key as one entry, "second-order-v2 EIA API key" (user
  EIA_API_KEY), in Windows Credential Manager through keyring, never in a file of this program's own or under a key
  written in its code. It asks for the key twice at a hidden prompt, and only when stdin is a real console (on Windows,
  NUL also passes isatty() and would leave the prompt waiting, so the handle must answer GetConsoleMode); there is no
  argument that takes the key. It refuses, before asking, when a key is already stored (`fuels key replace` overwrites;
  `fuels key delete` removes); it refuses an empty entry, two entries that differ, one longer than 256 characters and
  one with a space or a character outside printable ASCII, and stores nothing then. Reading, storing and removing all
  pass one check first: a keyring backend other than Windows Credential Manager's is refused before any call on it (no
  plain-text fallback), so `fuels key status`, `set`, `replace` and `delete`, and a refresh without EIA_API_KEY, refuse
  it too; a refresh with EIA_API_KEY set never reaches the store. The stored key is read back to confirm it.
  `fuels key status` prints `stored`, `store`, `EIA_API_KEY_set`, `refresh_reads` and `next`, never the key. Saving
  requests nothing and refreshes nothing. `fuels refresh` takes EIA_API_KEY first, else the stored key, and adds
  `key_from` (EIA_API_KEY or Windows Credential Manager) to its report; without either it refuses, naming both. A
  credential store error is reported by its type only. Only the fuels commands import fuels_key; the server, the view,
  the snapshots and the sources never read the key.
- Dates: each stored series keeps the observation date (the trading day the price describes) apart from EIA's
  publication date, which EIA's API does not give, so it is stored as unknown (no release, no release dates) and shown
  as "not given by EIA", never inferred from the observation date or the retrieval; and from retrieved_at, our clock
  after the last reply (possession, not first public availability). The snapshot records retrieved_on (the New York
  date that ends the window), the window, the request's fixed parameters, per series EIA's route, series,
  description, units, frequency, total, page count and API version, the SHA-256 of each reply without its key, and
  the SHA-256 of the source record it was read under. A history is what EIA's file held when it was retrieved, not a
  record of what was known on the days it covers; the page says so under Situation Now. The report prints identities,
  dates, states and counts, never a price.
- Reads: `load_all` verifies every file (name equals content hash, strict JSON, a readable version:
  fuels-snapshot-0.2, or 0.1 as the FRED importer wrote it); one that fails makes the state `changed` and withholds
  every price, and no snapshot at all is `missing`. The latest snapshot is chosen by (retrieved_at, snapshot_id). A
  snapshot whose provider is not EIA (a 0.1 file) is kept as it is, verified and listed in the refresh log as "FRED
  (kept; prices withheld)", and every series of it is withheld as terms_changed with the reason that it came from FRED,
  which the page no longer reads; it is never rewritten or deleted. A series whose stored terms differ from the
  committed record is withheld as terms_changed; a refused series as refused. Reads never fetch.
- The crack: the 3-2-1 basket value is (2 × gasoline × 42 + 1 × diesel × 42) / 3 dollars per barrel of crude input; the
  crack is that value minus Brent spot. It is a chosen benchmark, not a measured refinery result: the 2:1 mix is not any
  refinery's yield, New York Harbor products against Brent is one choice among others, and it is gross, before every
  refining cost, so it is not a margin or profit and not a research observable. Arithmetic is exact (Fraction); display
  rounding is half-even and never feeds later arithmetic. The barrel is computed on the latest date on which all three
  inputs have a value, with the change since the previous such date; with no common date, an input that is not
  verified, or an input that is behind (below), it is withheld with a stated problem. `crack_history` covers exactly
  the dates the three shown input histories cover (the last 365 days of each snapshot's own coverage, never padded; a
  gap stays a gap).
- Kinds and withholding: a row is `published` (a verified value from the source) or `missing`; no value is estimated or
  carried forward. A missing input withholds every output that depends on it. A verified series whose latest
  observation is more than 10 days (one EIA weekly cycle plus the usual publication lag) older than the newest latest
  observation on the page is behind: an old price is still a verified price, so it keeps its value, its own date and
  its history, and the reply says how many days behind it is and the newest date (`behind`); every output computed
  from it is withheld, never computed on an older common date beside newer prices and never combined across dates.
  WTI and Henry Hub are retained and shown as their own rows; nothing on the page is computed from them. Europe
  natural gas, urea and helium are listed as not yet retained, each with its reason.
- Notes: content/fuels/notes/situation-NNNN.json (four ASCII digits; any other situation-* file there is refused with
  500 naming it, and other files are ignored), numbered from 1 with no gaps, each exactly {note_version, number,
  written_on, covers_through, snapshot_id, observation_date, author, review, headline, lede, columns {supply, demand,
  stocks}, sources}. A note is bound to the snapshot and observation date it was written for. Its prose never holds a
  price: the four placeholders {brent}, {basket}, {crack} and {brent_change} are filled by code from the bound barrel,
  and a digit rule refuses any digit in the prose other than inside a year (braces only form a listed placeholder).
  The refused phrases of the mechanism files (Text rules, below) are refused in the headline, lede and columns too,
  even inside an attribution (one shared rule, `fuels_notes.refused_phrase`). Every source carries a title, publisher, date, https URL and locator, and covers_through is the latest source date.
  The author is "Claude (AI-drafted)" or "Owner"; review is unreviewed or reviewed (with its date). A note is
  `current` when its snapshot is the latest, `earlier` when it is not (it then shows its prices then and now, or says why
  the latest barrel is withheld) and `unbound` when its snapshot is not verified, has no complete barrel or does not hold
  its observation date. Earlier notes are never edited; a revision is the next number (docs/fuels-situation-note.md).
  A fuels-note-0.2 (since 0.5.41) holds `analysis` {what_happened (one to four statements), meaning (one to six),
  relevance (one or two), watch (two or three), caveats (one to six texts, at most 300 characters, no placeholders)} in
  place of `columns`, and its lede is the visible summary (twenty-five to seventy words as written). Each statement is
  exactly {kind, text (at most 420 characters), sources (distinct indexes into the note's sources), mechanism}: kind
  is observation or computed (no sources: the figure comes from the snapshot or the engine), hypothesis (a reading or
  a general mechanism) or sourced or source_projection (at least one source); every source is cited at least once;
  mechanism is null, drivers:<id> or transmission:<id>, and a relevance statement names a transmission mechanism.
  The same phrase, digit and brace rules apply to every text. Its placeholders add, for the week and month windows of
  Situation Now computed from the bound snapshot, the two dates ({week_from}, {week_to}), the split's words
  ({week_split}), each product's part per barrel of crude ({week_gasoline_part}, {week_diesel_part}) and, for Brent,
  gasoline, diesel, the basket and the crack, the direction word, the change with its unit and (all but the crack)
  the percentage ({week_brent_move}, {week_brent_change}, {week_brent_pct}); likewise month_. A 0.2 note whose bound
  snapshot does not compute a window it names is `unbound`, and the page says why. The page shows the headline and
  summary and, under them, one button ("Read the analysis"; "Read the earlier analysis" when the note is
  earlier; aria-expanded, aria-controls) that opens the analysis in its own row of the barrel section, under the
  summary and the barrel and at most 760 px wide, so opening it never stretches the barrel's row: the four sections,
  each statement with its kind's badge and words, its sources by number and the mechanism it names (a link to the
  section), then "What this cannot tell" and the sources with their dates and locators. An unbound note shows no
  prose, as before.
- Situation Now (Stage 2, fuels-situation-0.1): computed (kind C) on the dates on which Brent, gasoline and diesel all
  have a value, from the same verified inputs as the barrel; it reads no file and fetches nothing. Three windows end on
  the latest common date D. `previous` compares with the previous common date. `week` compares with the latest common
  date on or before D minus 7 days and is valid only when that date is within 3 days of the target. `month` compares
  with the latest common date on or before D minus one calendar month (same day of the previous month, clamped to its
  length) and is valid only within 5 days of that target. A window without such a date is `unavailable` with its
  reason, naming the target date; it never falls back to an older date. With one common date every window is
  unavailable; when the barrel is withheld, or no common date exists, Situation Now is withheld with the problem. Each
  computed window gives Brent, gasoline, diesel, the basket and the crack, each from, to and change (with the percentage
  change for all but the crack); arithmetic is exact (Fraction) and display rounding is half-even and never feeds later
  arithmetic.
- The split: the basket's change equals the change in Brent plus the change in the crack, and equals 28 x the change in
  gasoline plus 14 x the change in diesel (the 2:1 weights per barrel of crude input). This is an accounting identity,
  not a cause: it shows where the arithmetic moved, not why. The label is `unchanged` (both parts zero), `offsetting`
  (the parts have opposite signs), `mostly_crude` (the crude part's share of the two absolute parts is at least 2/3),
  `mostly_crack` (at most 1/3) or `both`. The page gives every split amount in dollars per barrel of crude ("/bbl" in
  the text, "in $/bbl" over the bars, "in dollars per barrel" in the bars' accessible names), so the product parts (28
  and 14 times the per-gallon changes) are never read as $/gal; when the two shown product parts do not add up to the
  shown basket change, the line says they differ by a cent through rounding. A change that is not zero but shows as
  zero at its places is shown as its direction and "<" the last shown place (−<0.01 in the table, −<$0.01/bbl in the
  split, +<0.1% for a percentage), with a key under the table; the summary names a split part so shown ("the crack fell
  by less than $0.01"), and 0.00 is only a true zero. Levels and badge names use the true minus.
  In "What it shows", the lines with figures and the unchanged or offsetting label line are C; the line that points to
  the Market Drivers is E.
- Staleness: `age_days` is the days from the latest common date to the snapshot's retrieval date; above 10 days
  Situation Now still shows its windows and adds a plain note with the day count. A role (Brent, WTI, gasoline, diesel,
  Henry Hub) whose latest observation is newer than D is named with its date, because the comparison uses the common
  date only.
- Kinds on the page: P measured (a verified published value), C computed (fixed arithmetic on measured values), E
  possible explanation (a general mechanism, stated conditionally, not a finding about the current move), S sourced
  claim (attributed to a named external source with its date), A assumption and M missing. E marks the committed
  mechanism content and the Situation Now line that points to the Market Drivers. Only the situation note at the top
  carries sourced claims, attributed in its text; a fuels-note-0.1 keeps its Stage 1 labels, so no badge is drawn
  there, while a fuels-note-0.2's analysis badges each statement (observation P, computed C, hypothesis E, sourced
  claim and attributed projection S, each with its words); none of the sections below does. The Method legend lists all six and says so. Situation Now also shows each computed
  window's from and to values as text under a "Levels at both dates" disclosure, so they need no hover. There the
  Brent, gasoline and diesel levels are P (the published spot prices on those dates) and the basket and crack levels
  C; every change over a window is C. A badge's hover text is also its accessible name, so each says which it is.
- Synthetic mark: the reply carries `"synthetic": true` when the review server (tests/review_browser_server.py
  `--fuels synthetic`, which passes `create_app(fuels_synthetic=True)`; `serve` never does) says its world is
  SYNTHETIC, or when the shown snapshot came from the test fake (tests/fuels_fakes.py answers as API version
  "SYNTHETIC-…", which EIA's numbered versions never are; its FRED-era fake titled every series "SYNTHETIC …"), so a fake
  snapshot is marked wherever it is served. Otherwise the key is absent,
  and the reader refuses any other value. The page then shows a "Synthetic test data" banner above the barrel and a
  "Synthetic prices" stamp in the sticky section nav, so a screenshot of any section says so.
- Mechanism files: content/fuels/drivers.json and content/fuels/transmission.json, each exactly {mechanisms_version
  "fuels-mechanisms-0.1", kind, prepared_on, author, review {state, reviewed_on}, items}, are checked strictly on every
  read by `fuels_mechanisms.py`; a refusal names the file, item and field, never the text. drivers.json holds exactly
  eight items in this order: opec_supply, global_demand, inventories, refining, geopolitics, shipping,
  dollar_rates_growth, seasonality; each is {id, title, mechanism, acts_on (crude, crack or both), direction,
  changes_when, watch, sources}, where the three lists hold conditional statements, conditions and the names of
  publications or indicators (never values). transmission.json holds exactly seven in this order: aviation,
  shipping_logistics, refiners_energy, chemicals, agriculture, consumer_retail, inflation_policy; each is {id, sector,
  trigger (the price that starts the chain, named precisely), chain (at least three short steps), effect (negative,
  positive or mixed), effect_text, second_order, flips_when, lag, lag_sourced, sources}; `lag_sourced` is true only
  when a source is listed. An absent file reads as absent. Limits: title, sector and trigger at most 80 characters;
  mechanism and effect_text at most 600; each list entry and the lag at most 240; a chain step at most 60; a source's
  title, publisher and locator at most 200; at most 10 sources and at most 20 entries in a list; the file at most
  200,000 bytes.
- Text rules: in the project's own prose (everything but the source fields below) no digit other than a four-digit year
  (19xx or 20xx) and the token "3-2-1"; and none of these phrases, case-insensitive and word-bounded: caused, causes,
  drove, driven by, due to, because of, as a result of, led to, triggered, will rise, will fall, will increase, will
  decrease, forecast, expect, expects, expected. A source's title and locator quote the source verbatim, so they are
  exempt from the phrases and the digit rule; its publisher is exempt from the digit rule only. The digit rule lets any
  four-digit token from 1900 to 2099 through, even one that is a quantity rather than a year; review catches that
  misuse, and the rule is not narrowed. Numbers belong to code and retained sources. Mechanism prose (not the situation
  note, which describes the current prices by design) must also never read as the account of the current move, so it
  may not point at a time (recent, recently, currently, now, lately, latest, so far, amid, today, this week, this
  month, this quarter, this year, last week, last month, last quarter, last year, current move, current rise, current
  fall, current rally, current decline, current spike), narrate a price move in the past tense (rose, risen, fell,
  fallen, jumped, surged, plunged, slumped, soared, widened, narrowed, climbed, dropped, tumbled, spiked, rallied,
  lifted, pushed, spurred, sparked, fuelled, fueled, boosted) or attribute and forecast (on the back of, thanks to,
  owing to, resulted in, drives, will, likely to, set to, poised to). EIA's publication "This Week in Petroleum" is a
  name and passes.
- Drafting rules, checked in review and not enforced by the loader: mechanisms are written conditionally ("can", "tends
  to", "when", "if"), and E prose states a mechanism without attributing a finding to a named source or to "research";
  the item's sources carry the evidence.
- Sources of mechanism items: each is {title, publisher, date or null, url (https), checked_on, locator or null}. A
  source is listed only after its URL was opened and found to support the statement, and `checked_on` is that day (not
  after prepared_on). Sources are cited, not retained. An item may have none, and the page then says "No source
  attached yet". An invalid committed file makes GET /api/fuels answer 500 naming the file, item and field, and the page
  shows its error panel, never half-checked prose. A test scans the committed content with the page's phrase check.
- Review: the mechanism prose is "Claude (AI-drafted)" with review `unreviewed`, and the page says it is AI-drafted and
  not reviewed by the owner. The prose is reviewed and revised in place. To mark a file reviewed the owner sets
  `review.state` to "reviewed" and `review.reviewed_on` to the review date, which must be on or after `prepared_on`
  (the loader refuses an earlier date, a missing one when reviewed and any date while unreviewed); sets `author` to
  "Owner" if the owner rewrote the prose; and commits. Git history is the version record for this prose: AGENTS rule 3
  (new versions append) governs frozen research inputs, not explanatory content.
- Events (fuels-event-0.1, designed and not connected): the newsroom is not connected to the fuels page, so no event
  content exists, and the view carries events {state "not_connected", schema "fuels-event-0.1", text}. Market Drivers
  says that no verified current events are connected yet and that a driver's explanation is not a statement about
  current events. The future record is {id, date, headline, summary (attributed to its source), source {publisher,
  title, url, published_at, retained_sha256}, acts_on, drivers (driver ids), status}; only an event whose source is
  retained and verified may ever be shown, and then as kind S.
- Route and access: GET /api/fuels returns the whole view (view_version, provider_called false, the source record, the
  snapshot, the snapshot log, the five series with their history, the barrel and its crack history, the note and the
  note rows, the coverage list, a synthetic unit example, and since fuels-view-0.2 the situation, the drivers, the
  transmission and the events; since fuels-view-0.3 EIA's credit in place of FRED's notice, each series' data vendor,
  and each snapshot's retrieved_on and provider; since fuels-view-0.4 each fuels-note-0.2's filled analysis, each
  statement's mechanism with its title as mechanism_title, a note naming no committed mechanism refusing with 500;
  since fuels-view-0.5 each series' behind, null or its days behind and the newest date).
  The page /fuels, "Fuels" in the navigation between Market
  context and Library, is part of the admin build only. A refusal keeps its status; a local read error, or a malformed
  record that fails while the view is built (ValueError, KeyError or TypeError), is a 500 naming only the exception
  type. `create_app` reads no snapshot unless it is given `fuels_snapshots`; only `serve` passes a folder: this
  checkout's data/fuels/snapshots, which `.gitignore` excludes with data/, or the folder named by `--fuels-snapshots`
  (snapshots are per checkout, so a worktree's server can read the main checkout's folder). A refusal in `fuels
  status`, `fuels refresh` or `fuels key` prints "Failed: <message>".
- Wording: the page carries "Personal and educational use. Not for redistribution." and EIA's credit line, and each
  price its acknowledgment: "Source: U.S. Energy Information Administration, <EIA's description> [<series id>],
  retrieved <date>; <EIA's page>." with "Data: Refinitiv, an LSEG business, as EIA states." for Henry Hub. It says
  "since <date>" and never "today".
- Terms (read 2026-11-07): EIA's Copyrights and Reuse page says U.S. government publications are in the public domain,
  asks for an acknowledgment, and says material contributed or licensed by others may be protected; its API Terms of
  Service allow a service that searches, displays, analyzes and retrieves EIA data, with EIA named as the source and
  no implied endorsement; neither has an AI or a storage clause. The page no longer reads FRED: FRED's API terms
  (fred.stlouisfed.org/legal/terms/, "Prohibitions for FRED® API" (k) and (l)) bar using the API in connection with
  software development or storing, caching or archiving FRED content. Every test, fixture and browser check still uses
  synthetic values (tests/fuels_fakes.py); `fuels refresh` and `fuels status` print no price values; `create_app`
  reads no snapshot by default. The committed analysis note was drafted from the verified EIA snapshot (read through
  the review server; no key read, no refresh), and its figures are placeholders filled from that snapshot. The owner runs `fuels refresh` with their own key.
- Not assessed: use beyond personal and private demonstration. Whether the page may be public is not decided (design
  section 15); every series record states `public: not_assessed`.
- Tests: tests/test_fuels_sources.py, _snapshots.py, _eia.py (over a fake EIA transport: the key in replies and
  errors, paging and truncation, identity, values, dates and provider errors), _crack.py, _notes.py, _cli.py and _api.py,
  _key.py (the stored key over an in-memory store and a fake vault; keyring's own backend there is its fail backend,
  and CLI subprocesses run with its null backend, both refused by type before use, so no test reaches the real
  Credential Manager; a backend that records each call shows another store is refused with no call made on it),
  _situation.py, _mechanisms.py, _edges.py (a change under the last shown place: small rises and falls, true zero and
  the half-even boundaries, the exact values and labels kept; WTI or Henry Hub a year behind, each barrel input a year
  behind, a week behind, an equally old snapshot, and the binding refusals beside a series behind), and the frontend's
  fuels reader, edge-case and geometry tests; fuels-check.mjs (`npm run test:browser:fuels`, 86 checks) drives the
  page on synthetic snapshots, with no snapshot, a stale one, one with a refused series and a FRED-era one, and a
  fuels-note-0.2 analysis: current (closed, then open by click and by Enter, the barrel and summary not moving and the
  analysis below them, at 1280 and 375 px), earlier after a refresh and unbound without its snapshot, then a crack
  change under a cent, diesel a year behind and WTI a year behind. The Python and
  frontend phrase scans read the page check's AFFIRMATIVE list from fuels-check.mjs itself, so they cannot drift.
- Known gaps: (a) and (b), recorded at the stage 2 closeout (0.5.38), are closed in 0.5.47. (a) A crack change under
  a cent beside the `offsetting` label now shows its direction and "<$0.01" instead of $0.00; the label is still read
  from the exact parts. (b) A series about a year behind the others no longer makes the reader refuse the whole
  reply: its price stays with its date, and what is computed from it is withheld. The page has been checked on
  synthetic snapshots (marked as test data) and with no snapshot; since the owner's first refresh it has also been
  checked on the real EIA snapshot 9c94687f… (2026-11-07, at the activation of 0.5.39, and with the analysis at
  0.5.41). (c) Not yet seen
  in a real EIA reply, so built to refuse rather than guess: the exact description and units texts (checked against the record, so a difference refuses that series and names both), whether `total` and
  `value` come as numbers or text (both are accepted), the route of the Henry Hub spot series (natural-gas/pri/fut; a
  wrong route refuses that series), where EIA echoes the key (anywhere but `request.params` aborts the refresh), and
  how EIA states a warning.
- Weekly figures (0.5.58): a second, separate path beside the prices. `fuels_weekly_sources.py`
  (fuels-weekly-sources-0.2) checks `content/fuels/weekly-sources.json` (fifteen EIA weekly series: the eleven the page shows and the four distillate flows the physical balance reads, which the page does not show, with their routes
  petroleum/pnp/wiup, petroleum/stoc/wstk, petroleum/pnp/wprodrb, petroleum/move/wkly and petroleum/cons/wpsup,
  descriptions and units); `fuels_weekly_snapshots.py`
  (fuels-weekly-snapshot-0.1; 0.2 for a one-series file since 0.5.72; 0.3 for one read from EIA's history file since
  0.5.75) reads and verifies the write-once files in
  `data/fuels/weekly/` and imports no network module; `fuels_weekly_eia.py` (fuels-eia-weekly-0.1) is reached only by `fuels refresh`, after the price half;
  `fuels_weekly_file.py` (fuels-eia-history-file-0.1, 0.5.75) serves `fuels refresh --history-file` and
  local reading of retained files by `fuels long-history`. It
  alone imports xlrd; `fuels_weekly_view.py` (fuels-weekly-view-0.1; 0.2 since 0.5.72; 0.3 since 0.5.75) serves `GET /api/fuels/weekly`. A weekly series is kept only when it
  came back whole and is the series the record names, else stored as `refused` with EIA's words. The five-year range
  for the two stock totals is computed here (Y-1 to Y-5, the Friday nearest the same month and day, exact date only,
  never from fewer than five years). A missing week breaks the 52-week line and is never padded. EIA gives no
  publication date for these figures either, so none is shown or inferred. Prices and fuels-view-0.5 are unchanged.
  A full weekly file covers the series in its source record at retrieval. The two original source digests
  cover eleven series. A missing requested entry still blocks fallback for that series. The four additional
  distillate flows are used by the physical balance and Data Hub and do not appear on the weekly page.
- Freshness (0.5.62): the barrel card opens with "Prices as of <barrel date> · retrieved <retrieval day>", two
  `<time>` elements, and from seven UTC calendar days after the retrieval a note (role note) that the page shows the
  saved figures from that refresh, how many days ago, and the refresh command with one "Copy command" button.
  `frontend/src/fuelsFreshness.ts` counts the days from snapshot.retrieved_at and the page clock (0 when the retrieval
  is in the clock's future, no line for an unreadable timestamp or without a snapshot); display only, nothing stored or
  scored, nothing fetched. Tests: frontend/tests/fuelsFreshness.test.ts and fuels-freshness-check.mjs
  (`npm run test:browser:fuels-freshness`).
- The weekly stocks expectation trial's rounds (0.5.68; the standing round 0.5.84; the EIA round improvements, the call
  record's slice 2, in the changes above): a round page (/events/watch/<round id>, fuels-round-view-0.4) shows, above
  every note form, what is held here now (the last held week, its change and five-year range, and the snapshot it comes
  from), and each save, with or without an expectation, is bound to that evidence by the digest the server gave with it:
  a refresh between loading and saving refuses the save with every typed word kept. The round ledger
  (`release-note-0.2`, still reading 0.1) keeps the panel and the snapshot ids with the note, so part 1 "Held when you
  saved" shows what the owner saw, the held set is checked against the store, and the weeks first loaded after the
  saving time are marked. Times stay in three lanes (published by EIA, retrieved here, yours), scheduled and date-only
  times labelled as such. A closing carries the owner's words and, once a figure can be judged, a verdict bound to that
  observation; the first is the verdict of record and nothing counts them. Nothing fetches: the figure appears after the
  owner's refresh, for which the page recommends the history-file command.
