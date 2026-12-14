## Copper research (the desk, publication comparisons and the owner's notes)

Two pages, admin only: `/copper` (the copper desk, opened from the Metals page) and `/copper/comparisons/<id>`. They join
what exists and add the owner's own record: from two retained publications to what changed between them, to the
owner's dated note, an expectation and a question for the next check. Nothing here is a research score, a forecast by
the project or a recommendation; research_use is "excluded" on every comparison version.
- Versions: publication-comparison-0.1 and publication-comparison-index-0.1 (content), research-note-0.1 (the owner's
  record), copper-research-view-0.2 (the reply; 0.1 until each comparison carried basis_documents, in 0.5.56).
  Modules: publication_comparison.py, publication_comparison_cli.py, research_notes.py, copper_research_view.py,
  copper_research_api.py. Records: data/research-notes/copper/NNNNNN.json,
  created exclusively and never rewritten; these are the only files these routes write. Reads never fetch, and GET
  routes and page loads write nothing.
- A comparison (content/theses/copper/comparisons/<id>/index.json and v<n>.json, written by the assistant, indexed as
  the chains are; a published version never changes): {id, version, previous_version, title, earlier {document}, later
  {document}, historical, rows, prices, evidence, change, provenance}. The two documents are `fcx:` documents of the FCX
  research. A row is exactly {id, label, earlier, later, same_measure, note}: one `fcx:` passage of the earlier
  document, one of the later, a label of at most 80 characters without a figure, same_measure (not_applicable for two
  statements with nothing to measure, not_established, or no) and, unless not applicable, the assistant's note of at
  most 300 characters on what each line measures and when. The assistant's text keeps the claim-word and price-direction
  rules; a title or note holds only figures of the publications' titles or of the row's two quotes, and repeats no six
  words of them.
- The assistant's words state no change either. A title, a label or a note holds no arrow and no word of a rise or a
  fall (fell, rose, drop, decline, decrease, increase, lower, higher, cut, reduce, shrink, grow, slip, gain, points, and
  "up" or "down" as words of their own, so a name such as "ramp-up" passes). The loader refuses one, so the pin command
  cannot publish it.
- No change between two lines. Comparing numbers needs matching units and a matching basis of measurement (the owner's
  clarification of 2026-11-10: the 85% and the 80% in the two descriptions of the return to operation are not
  necessarily one measure). A row therefore shows each line's own wording, place and date, and never an arithmetic fall
  or rise between them: a row has no field for one, and the page's reader refuses a reply that carries one. The page
  shows one fixed sentence per row: "Two statements, each shown as written.", "No retained source establishes that the
  two lines measure the same thing. No change is computed between them." or "The two lines are not the same measure. No
  change is computed between them."
- Evidence pin: `python -m second_order comparisons pin --comparison ID --version N --published-on YYYY-MM-DD` (working
  session only; it fills a version's `evidence: null` from the research files, checks it as the app would load it and
  appends the version to the index with its SHA-256; a version already indexed is refused; a row's line that is not a
  passage of the publication it is filed under is refused). evidence is {publications, passages, documents}: the two
  publications as the research lists them {ref, title, form, date, date_kind}, each cited passage once {ref, source,
  location, quote}, and each document's acquisition record. On every read each pinned item is same, changed, gone or
  unreadable and each document verified, changed, missing, superseded or unreadable (event_chain_evidence); the state is
  the first of unavailable, needs_revalidation and evidence_changed that applies, else available. A line is shown only
  while its document verifies and its record is unchanged; the assistant's note on a row says what each line states, so
  it is withheld with any withheld line of that row.
- Historical. A comparison prepared from publications already retained carries "Historical: both publications were
  already retained when this comparison was prepared."; a note saved on it on or after the later publication's date says
  "Written after both publications were known: saved on {day}, the later publication is dated {day}.", so hindsight is
  visible. An expectation reads "Not yet checked: nothing retained after this note was saved has been compared with it."
  (and that its check-by date has passed, when it has): nothing here settles or scores one.
- Retained prices, beside a comparison and never inside a row: the FCX records the version lists, read live through
  company_research_view.resolved() (a record whose document does not verify is withheld), and the last two years of the
  USGS annual average (event_chain_price.series), each with the period it covers; then "Retained prices cover up to
  {day}. No retained price covers a later date.", or "No retained price can be shown on this machine." when none is
  available. A listed price is a published figure of one of the two publications that names its measure and a period of
  real days in order (the pin refuses any other, and the view withholds one). Only retained sources are read; the
  retained World Bank monthly workbook stays unused (docs/copper-thesis-sources.md).
- A research note (research-note-0.1): {record_version, note_id, parent_note_id, sequence, about {kind
  comparison|chain|thesis, id}, follows, text, expectation, question, basis, account, saved_at}. The request is exactly
  {parent_note_id, about, subject_sha256, follows, text, expectation, question}: the note of 1 to 2,000 characters; an
  optional expectation {text of 1 to 500 characters, check_by YYYY-MM-DD or null, never before the saving day}; an
  optional question of 1 to 280 characters; optionally the id of an earlier note about the same subject that it follows.
  The server adds the basis of the subject it verified (the comparison, chain or thesis version with its SHA-256, the
  evidence digest, and each document with its pinned acquisition; a thesis note binds every source of the latest
  published version), the account and its own clock: a saving time is never taken from the request. Text rules: no
  control character but a line break, the digits 0 to 9, and no six consecutive words of the subject's quotes (for a
  comparison, of every recorded passage of its two publications, cited by a row or not); no word list. Text that could
  not be stored as it was sent (a lone surrogate, or U+001C to U+001F or U+0085, which Python strips and a browser
  keeps) is refused, never changed silently; the same holds for the event chains' line and notes. A note is saved only
  while the subject is available (every document of its basis verifies and no pinned item changed), on the subject
  version the page showed and after the latest note (else 409 with the latest note's id). A change of mind is a new
  note; nothing is edited or deleted, and the history is verified on every read and save (numbering, ids, the parent
  chain, each record's shape and form, a followed note being an earlier one about the same subject). A file edited by
  hand into an empty text or an unreadable saving time makes the history unverifiable; a stray file is reported without
  its name.
- The view, GET /api/theses/copper/research: {view_version, provider_called false, desk {pages}, comparisons, subjects,
  notes}. desk.pages are the five copper pages (thesis, tools, fcx, metals, events) with what each is and one status
  line from the view that page already serves (the thesis's published version, the FCX documents verified on this
  machine, the chains counted by review state: approved, approved on an earlier basis, with a revision asked, awaiting
  review, or with records that cannot be verified), or a fixed problem when a line cannot be read. Each comparison is
  served with its rows, prices and documents (each document's state by the comparison, where a later acquisition is
  "superseded") and, from copper-research-view-0.2, basis_documents: each document of its latest version verified
  through its pinned acquisition, {ref, name, state verified|changed|missing, detail}, as a note's basis documents are,
  so a later acquisition is told apart from a pinned copy that is changed or missing. The page's reader requires it,
  in the comparison's document order, and shows nothing new; the Desk reads it (section "Desk"). The comparison
  engine and its records are unchanged. subjects are what a note can be about now, each with the version, SHA-256 and
  state a save binds. notes is {state valid|invalid, problem, latest, items}; each note is served with its state now
  (current, or earlier_basis with what differs), its basis documents verified through their pinned acquisitions, and
  its figures masked while one of them does not verify (a chain note's step references are exempt, by the step count
  of the version it names). An invalid history is shown as such, with no notes, and the rest of the read goes on.
- Routes (beside the thesis routes): the GET above; POST /api/theses/copper/research/notes takes strict same-origin
  JSON, the local-write checks and the header `x-second-order-research-note: 1`, and answers 201 {"record": ...}.
  Refusals as for the event chains: 409 flat {"detail", "latest"}; 422, 404 and 500 {"detail"}; the local-write checks'
  403, 413 and 415 as plain {"detail"}; and, with an accounts store, 401 (`account_changed` or no session), 403
  (`forbidden`) and 428 `account_binding_required` in the access contract's shape.
- The pages (frontend/src/copperResearch.ts, pages/CopperDeskPage.tsx, pages/ComparisonPage.tsx,
  components/ResearchNotes.tsx): the Copper overview opens with an illustrated route from mine to wire,
  five short economic summaries linking directly to their pages, the comparisons and the open questions (a
  note's question until a later note about the same subject follows it, or follows a note saved after it: the form
  follows the latest note on a subject, so no question can be stranded), the notes and a note form with a subject
  selector; the comparison page shows both publications, each row's two lines side by side, the row's fixed sentence,
  the assistant's note, the retained prices, and the notes on it with their form. A note is shown under "Personal note:
  the owner's view. Not a source, not an AI draft, not part of any research score." Only the save button sends the form
  (Enter in the date field, the follows box or the selector does not), because a saved note cannot be changed.
- Navigation (2026-11-16): the copper pages (the desk, a comparison, the copper thesis and its versions, the tools, the
  event chains; components/CopperCrumbs.tsx) carry the crumbs Metals › Copper › the page's own name, the desk's ending
  with Copper, and the Sectors row marks Metals on each. The desk is opened from the Metals page's deep research entry,
  not from the row. The FCX page stays under Companies with its own link to the desk. Every address is unchanged.
- The first comparison, fcx-annual-2025-to-q3-2026, historical: the annual report for fiscal 2025 (signed 2026-02-13)
  against the quarterly report for the third quarter of 2026 (signed 2026-11-06), seven rows (the return of Grasberg to
  operation, the production blocks, the smelters, the insurance claim, the Bagdad decision, the mining licence and the
  outlook's price assumptions) and six realized-price records.
- Tests: tests/test_publication_comparison.py, test_research_notes.py and test_copper_research_api.py (the SYNTHETIC
  world of tests/event_chain_fakes.py with one comparison; the committed comparison valid and unavailable without the
  retained documents; opt-in against the real FCX folder, read-only, with SECOND_ORDER_FCX_SOURCES),
  frontend/tests/copperResearch.test.ts, and frontend/tests/browser/copper-desk-check.mjs (npm run
  test:browser:copper-desk, on `--copper-events synthetic`).
- Current limits: one comparison, of FCX passages only; no row computes a change, also where two lines are the same
  measure; expectations are recorded and never settled; no monthly or daily price is retained; a listed price is a
  figure of one of the two publications (the pin refuses any other and the view withholds one), while the USGS annual
  series shown beside them is not part of a comparison note's basis, so a figure of it typed into a note is not masked
  when that file fails; a question on a note whose subject is no longer published cannot be closed; the comparison's
  rows and notes are AI-drafted and unreviewed by the owner; the FCX documents are SEC EDGAR copies; the pages stay
  administrators only.
