## Event chains (copper thesis)

One page, `/theses/copper/events` (admin only), shows three copper event chains: each is one possible path from a past
event on a retained official source to a reason or risk of the copper thesis, in three voices kept apart (the source's
words, a general conditional mechanism, the owner's reading). A chain is not evidence that the event caused anything and
is not a forecast; the owner's reading is the owner's own view. Chains and mechanisms are content written by the
assistant; the app reads them and writes only the owner's reviews and readings.
- Versions: event-chain-0.1 (a chain version), event-chain-index-0.1, event-mechanisms-0.1 and
  event-mechanisms-index-0.1 (the shared mechanism list), event-chain-review-0.1, event-chain-reading-0.1,
  event-chains-view-0.1 (the reply), metals-research-0.3 (the register accepts an `fcx:<passage id>` reference beside
  `copper:<passage id>`, verified through company_research_view on every read; the register gains one event, the
  Bagdad approval) and metals-view-0.5. research_use is "excluded" on every chain version, and nothing here enters the
  store, a score, readiness or a thesis status.
- Files: content/metals/mechanisms/index.json and v<n>.json (entries {id, text}; one line of at most 240 characters
  starting "When " or "If ", no digits, never a statement about one event); content/theses/copper/event-chains/<chain
  id>/index.json and v<n>.json (id, version, previous_version, title of at most 100 characters, event, target
  {kind reason|risk, id}, steps, evidence, change {answers_review, note} or null in version 1, provenance); a published
  version never changes. Steps in order: the event as a stated step, further stated steps (`copper:` or `fcx:`
  passages, each with a label of at most 80 characters), `not_stated` lines ("No retained source states ...", at most
  160 characters) and at least one mechanism. No measured or hypothesis steps. A label may hold a digit only if its
  quote holds it; titles, mechanisms, `not_stated` lines and change notes hold none. Modules: event_chain_schema.py,
  event_chain_evidence.py, event_chain_records.py, event_chain_price.py, event_chain_text.py, event_chain_view.py,
  event_chain_api.py, event_chain_cli.py. Records: data/event-chains/reviews/<chain id>/NNNNNN.json and
  data/event-chains/readings/<chain id>/NNNNNN.json, created exclusively and never rewritten; these are the only files
  the app writes. Reads never fetch, and GET routes and page loads write nothing.
- Evidence pin: `python -m second_order event-chains pin --chain ID --version N --published-on YYYY-MM-DD` (working
  session only; it fills a version's `evidence: null` from the live records, checks it as the app would load it, and
  appends the version to the index with its SHA-256; a version already indexed is refused). evidence is {event,
  passages, documents, thesis, mechanisms}: the register entry {passage, kind, when}; each cited passage once {ref,
  source, location, quote}; each retained document of the cited passages and of the target element {ref,
  acquisition} (the acquisition fields the verifier reads); the thesis {id, version, sha256}; the mechanism list
  {version, sha256}. Pinned and compared projections come from the raw files (thesis version file, facts.json, the
  register, sources.json), never from a served view that withholds, so a pin taken with a document missing equals one
  taken with it present. Only pinned items are compared, against the latest published thesis version (a draft is
  ignored; with none published the pin refuses and the target reads unavailable). An item is same, changed (any pinned
  field differs) or gone (the record or event is no longer there); an unreadable facts.json makes every `fcx:` item and
  document unreadable. A document is verified, changed, missing or superseded (the live source entry records another
  acquisition). A change to a record no chain cites affects no chain; a changed document affects every chain that
  cites it. A record's basis is verified through its pinned acquisition, never through the current source entry, so an
  older record stays readable while its old file and acquisition record remain.
- States. Chain (latest version), the first that applies in this order, every reason listed: unavailable (a document
  missing or unreadable, the target element unavailable, or no published thesis), needs_revalidation (a document
  changed or superseded, or a quote not found where cited), evidence_changed (documents verify but a pinned item
  changed or is gone), thesis_newer, else available. Invalid content (schema, index SHA-256, unknown event, mechanism or
  target, malformed evidence) refuses the whole read with 500; an invalid record history is shown on that chain only
  (history state "invalid", no approval state) and the page reads it as unverifiable. Approval: awaiting_review,
  needs_revision, approved, or approved_earlier_basis (names what differs). Reading: current, or earlier_basis (shown
  in the history with its basis and what differs now, never as current). The basis counts as current only while every
  item is same, every document is verified with the pinned SHA-256, the thesis version is the latest published and the
  target element is available; when a record changes back it is current again, with nothing written in between.
- Record bindings: a review {parent_review_id, chain_sha256, status approved|needs_revision, notes of at most 1,000
  characters} and a reading {parent_reading_id, chain_sha256, approval_id, short_term, long_term, line} (judgments
  supports, refutes, neither, not_sure, about the thesis read through the target reason or risk; short term is up to
  12 months after the event's date, long term more; the line is one line of 1 to 280 characters, Hebrew or English).
  The server copies into each record the `basis` of the version it verified ({chain {id, version, sha256},
  evidence_sha256, thesis, documents}), the reading's target (never from the request), the account ({user_id,
  username}, or `local-operator` without an accounts store) and its own clock. A review or reading is saved only on the
  latest version, with its evidence current and the chain available; a reading also only under the current approval
  and with content different from the latest current reading. A parent id must name the latest record of that kind
  (else 409 with the latest). Nothing counts, averages or scores readings.
- Text rules: the assistant's text (titles, labels, mechanisms, not-stated lines, change notes) uses thesis_rules
  (claim words and price direction) and the Hebrew list, `second_order/thesis_rules_he.py` (niqqud and cantillation
  removed, the maqaf turned into a space; up to three of the prefixes ו ה ב כ ל מ ש before a listed form; whole words;
  the same groups as the English list, with the ordinary Hebrew words for approval, reasons, sales, buyers,
  cancellation, contract and "expects" left unrefused; the repeal group is not mirrored). The owner's own words, the
  reading line and the review notes, are held to no word list (the owner's decisions of 2026-11-10: personal
  expectations are allowed, a price's direction included, and the two lists were lifted from the reading line, which
  had refused ordinary sentences such as "the company's forecast moved later" and the Hebrew unit "גרם").
- Personal expectations (the owner's decision of 2026-11-10). The owner may record personal expectations, including a
  price's direction. They are kept apart from source wording, from the assistant's drafts and from research scores;
  each carries the time it was actually saved, saved records are never rewritten, and the assistant never words a
  view in the owner's name. The assistant's text keeps the claim-word and price-direction rules, and the project's own
  text still claims no causality and recommends no trade. The overlap rule and the masking of figures below stay on
  every owner text, because they protect sources and not opinions. The record built for expectations is the research
  note (section "Copper research"). See section 2 of docs/superpowers/specs/2026-11-09-copper-event-chains-design.md (private; not in the public repository).
- The withholding guarantee and its limit. Source quotes, live or pinned, are withheld whole while their document does
  not verify with the pinned SHA-256, and captions and labels holding a digit are withheld with their source; a pinned
  superseded wording shows only in the history, beside the current one, and only while its document verifies. The
  owner's words are never shown as source text. Two rules keep that consistent. At save time, text that repeats six or
  more consecutive words of any quote in the version's evidence (live or pinned) or of the target element's cited
  passages is refused (422; NFKC, niqqud removed and the maqaf turned into a space, casefolded, plain quotes and dashes,
  words as letter-and-digit runs). At read time, while any document of a record's basis does not verify with the pinned
  SHA-256, every figure in the owner's text (`[0-9]+(?:[.,][0-9]+)*%?`) is replaced by "[figure withheld]" with the
  reason beside it, in a line and in review notes. A step reference (a number right after "step", "steps", or "שלב" or
  "שלבים" with up to three of the prefixes ו ה ב כ ל מ ש, that names one of the steps of the version the record rests
  on) is never a figure and never masked. Only the digits 0 to 9 make a figure or a step number, for the server
  (event_chain_text.py) and for the page's reader (eventChains.ts) alike: the reader refuses a reply that still shows a
  figure it expects masked, so the two must agree on every text, and both test suites read one table of texts,
  frontend/tests/fixtures/event-chain-masking.json. A line or review notes holding a decimal digit of another script
  (as in "٠3") are refused at save time (422), so no number is written outside these rules; in a record that holds one
  anyway, both sides leave that digit and mask the digits 0 to 9 around it. Not detected: a paraphrase, or fewer than
  six words of a source; the page says so beside the history. A digit run in the line must appear in the version's
  verified quotes or in what the thesis lets its own text state about the target element (thesis_sections.py): each
  served figure's printed and plain value, year and period, and the measure's computed change, all of which the card
  shows; a step reference is exempt.
- Measured block, beside a chain and never inside it: the target's own measure as the thesis serves it ("The thesis's
  own measure of this reason. It does not measure this event.") and "what the price did after" (event_chain_price.py),
  the USGS annual average U.S. producer cathode price (COMEX + premium), US cents per pound, from the retained MCS 2026
  data release, read by header name and verified against its acquisition record on every read. From the event year
  (the year in the event's `when`) each later year gives the change, exact decimals, half to even, one decimal, beside
  the series' earlier year-on-year changes. With no later year: "Not yet measured: the retained series ends at {year}",
  plus " (estimate)" when that row's Notes reads "Estimated."; the short term always reads "Not measured: no monthly or
  daily price source is retained".
- Routes (beside the thesis routes, not under /api/admin/, whose replies are reshaped to a contract with no code for a
  409): GET /api/theses/copper/event-chains returns {view_version, provider_called false, ...} and writes nothing; POST
  /api/theses/copper/event-chains/{chain id}/reviews and .../readings take strict same-origin JSON with exactly the
  documented fields, the local-write checks and the header `x-second-order-event-chain: 1`, and answer 201
  {"record": ...}. Refusals: 409 flat {"detail", "latest"} (a stale parent, a stale chain_sha256 or approval, evidence
  not current; nothing written); 422 and 404 {"detail"}; 401 (`account_changed` or no session) and 403 (`forbidden`)
  from the access check in its contract shape {contract, code, detail}; 428 `account_binding_required` raised as
  auth.ContractError, the same shape, when an accounts store is on and the write names no account (with an accounts
  store every /api/ route is admin-only; without one there is no binding and the account is the local identity). A save
  without a readable reply is settled from the history and never sent again automatically (saved, superseded,
  conflict, not saved, or unverifiable when the history is invalid), following `reconcile` in frontend/src/review.ts.
- The page (frontend/src/eventChains.ts, eventChainText.ts, pages/EventChainsPage.tsx, components/EventChainCard.tsx,
  EventChainForms.tsx): the fixed sentence "Each chain shows one possible path from a past event to a reason or risk of
  the copper thesis. A chain is not evidence that the event caused anything and is not a forecast. Your reading is your
  own view."; one card per
  chain: what the source says (quotes with document, place and state; a changed record shows the pinned and current
  wording side by side), what no retained source states, a conditional mechanism marked "General economics, not stated
  by any source about this event. Drafted by the assistant;" and what the owner's latest review of this version is
  ("awaiting your review", "approved by the owner on {date}", "approved by the owner on {date} on an earlier basis, not
  on this one", "you asked for a revision on {date}", or "your review of it cannot be verified" when the record
  history is invalid), what it bears on, the measured block, the reading with its form, and the history (versions,
  change notes, reviews, earlier readings, each with its basis and its state now). Steps are joined by words, never
  arrowheads. Unsaved text is guarded in both forms; the page works by keyboard and at phone width. Links to it: the
  thesis page, the thesis's library entry and copper's Economic transmission fold on the metals page.
- Cases: grasberg-mud-rush (event copper:fcx-mud-rush-2025; mechanisms output-offset and restart-timing; reason
  world-mine-output; from version 3, seven stated steps, from the event to the targeted restart of Production
  Block 1S, and three not-stated lines: whether a share of mill capacity and a share of normal-rate output are one
  measure, the base of the capacity expectation, and whether more output elsewhere offset the loss), us-ore-grades
  (copper:usgs26-mine-events; ore-grade, output-offset; world-mine-output) and bagdad-expansion
  (fcx:q3-p-bagdad-approval; expansion-counting; mine-pipeline; one not-stated line on whether the IEA base case counts
  the expansion).
- Tests: tests/test_event_chain_schema.py, _evidence.py, _records.py, _text.py, _view.py, _api.py and _content.py
  (SYNTHETIC retained files, tests/event_chain_fakes.py; the committed content valid and every chain unavailable
  without the retained sources; opt-in against the real copper and FCX folders, read-only, with
  SECOND_ORDER_THESIS_SOURCES and SECOND_ORDER_FCX_SOURCES), frontend/tests/eventChains.test.ts and
  eventChainText.test.ts, and frontend/tests/browser/copper-events-check.mjs with tests/event_chain_browser_helpers.py
  (npm run test:browser:copper-events; the server option `--copper-events synthetic` of
  tests/review_browser_server.py): review then a new version, approval, a reading, an edited cited record, a flipped
  byte, restoring, keyboard and phone width.
- Current limits: three chains; every "what the price did after" reads "Not yet measured" because the retained USGS
  series ends at 2025 (an estimate) and no later edition is retained; the short term is never measured; the FCX
  documents are SEC EDGAR copies; the page stays administrators only; the chains, mechanisms and labels
  are AI-drafted and await the owner's review, and a chain's approval and readings are the owner's alone.
