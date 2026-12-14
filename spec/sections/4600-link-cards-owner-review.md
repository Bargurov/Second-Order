## Link cards (owner review)

A link card links one report anchor to what it may affect. It is the assistant's draft, committed under
content/link-cards/<anchor id>/ (index.json and <card id>/v<n>.json, checked by second_order/link_cards.py;
`python -m second_order.link_cards [anchor folder]` prints OK or Failed). The card and index schemas are hormuz-card-0.2
and hormuz-card-index-0.2: they keep the name of the first report because each card's SHA-256 covers its JSON, the
schema value included, so a changed value is a new card version, never an edit. A card is always proposed_by_ai and
labelled affected or may_be_affected; it never holds an owner decision. The anchor kind is report. The validator serves
any report (every id is lower-case words joined by single hyphens); a report's own naming rules are checked by its
content test, for UNCTAD's Hormuz report tests/test_hormuz_content.py (every id carries hormuz, every title Hormuz).
Link cards are not event chains (section "Event chains (general)"): a chain reads a past event's links; a card links one
report to what it may affect, for the owner's review. The owner's decisions live apart, in a review ledger that is
never committed; only the export below is meant for publication, and the owner commits it by hand.

- **Who may decide:** the owner, and nobody else. The owner writes data/link-cards/owner.json once, by hand:
  `{"user_id": "<the owner's account>", "public_name": "<the name approved for publication>"}`. A decision is saved
  only on a server with accounts, by the signed-in account that file names, from this server's own page
  (x-second-order-link-card-review) with the account binding. Without accounts every save is 503; without a valid owner
  file, 503; another administrator, 403; a user, 403 (the route is for administrators); signed out, 401; no binding,
  428. The read is for administrators, like every /api route.
- **Decisions:** `verified` only on a card the validator accepts as affected (direct evidence on every step of its
  path, each source checked at its locator); `evidence_checked` on a may_be_affected card: the owner has checked the
  cited evidence, and the card keeps its hypothesis label; `rejected` on either, with a reason (up to 1,000
  characters). The reason is optional for the other two. One decision is never identical to the card's latest one on
  the same revision.
- **The ledger:** data/link-cards/<anchor id>/decisions/000001.json, ... (link-card-review-decision-0.1), one sequence
  for all cards and revisions of the report. Each file is written exclusively and never rewritten. It holds the card
  revision (id, version and the SHA-256 the index lists), the evidence of that revision (every figure and passage, each
  by the SHA-256 of its canonical JSON, and their combined SHA-256), the label, the decision and reason, the record
  before it (previous_decision_id), the card's latest earlier decision (supersedes), the public reviewer name, the
  account (user id and username) and the time; its id is the digest of the record without the id. The history is
  verified on every read, save and export: consecutive numbers and no other file, content ids, the chain, each record's
  shape, a published revision with the same SHA-256, the same evidence and label, an allowed decision, and supersedes
  matching the card's latest earlier decision.
- **The ledger head:** data/link-cards/<anchor id>/head.json (link-card-review-head-0.1) names the sequence and id of
  the last committed decision. A save writes its decision file first, then replaces the head atomically (a complete
  file renamed over the old one); the decision counts only once the head names it. If the head cannot be written, the
  save takes its own decision file back and answers 500 with nothing saved. Since each id covers the one before it, the
  head pins the whole chain. The history must end exactly at the decision the head names: a lost last or only decision,
  a lost or unreadable head, a head naming another decision, and a decision written by a save that was stopped before
  its head are each a history that cannot be verified in full. Such a history is shown as an error on the page, without
  decisions, refuses saves (500) and fails the export; nothing is repaired. A save stopped before its decision file is
  complete leaves only a temporary file, which is never read, and saves nothing. A new ledger, with no decision file
  and no head, is valid and empty; decision files without a head are not. A ledger whose decisions and head are both
  removed reads as a new, empty one.
- **Stale revisions:** a save names the card version, its SHA-256, its evidence SHA-256 and the latest decision the
  page loaded. When any of them is no longer current, for example after a new card version was published, the save is
  409 with exactly {detail, latest} and nothing is written.
- **The read:** GET /api/link-cards/<anchor id> (link-card-review-view-0.1): the anchor; per card in index order, the
  current revision in full, its evidence, its revisions, the allowed decisions, its decisions (current, superseded, or
  on an earlier revision) and the binding a save names; whether the reader may save, with the public reviewer name and
  never an account id; and the history's state. It writes nothing.
- **The page:** /link-cards/<anchor id> in the administrator build (users are never served it), in the Events section
  of the bar without an item of its own: one continuous research page, one card at a time, chosen with a text tab for
  each card. One template serves every card and reads only the card's fields (frontend/src/linkCardLayout.ts), so a
  card the assistant writes later lays out without being drawn by hand; nothing on the page adds a fact. In order:
  1. a short header: the crumbs Events › Link cards; a title from the prefix the card titles share and their number
     ("Hormuz: two possible links"); one line with the report's publisher, its title linked to the report and its
     date; and "Read only" when the reader cannot save, pointing to the review. Each tab shows the card's title less
     that prefix and the card's decision state;
  2. the hypothesis: "AI draft" (from proposed_by_ai) and the label right above the claim as written, then who prepared
     it, when, the revision and a link to the history (on a phone, after the reading layer);
  3. the mechanism: where a drawing was made for the card version (frontend/src/linkCardDrawings.ts, outside the card
     file, so its bytes stay), the names of what the first run of two or more passage-only steps connects, in one row
     with an arrow per step (fertilizer: Natural gas → Ammonia → Urea), only on the version whose SHA-256 the drawing
     names, as the review read serves it (binding.card_sha256); any other version, even one that keeps the names, shows
     no drawing. Then every path step as the card words it, each with a link to the evidence rows that show the figures
     it cites, a Source for the passages and figures no row shows, or, for a step that cites nothing, "Open · no
     evidence" pointing to what remains uncertain;
  4. the key evidence, in the order the path cites it: up to two shares the path cites (a percent up to 100 or a
     fraction; a share computed by this project counts at the step that cites its numerator), each a row with the
     figure, its caption (the card's label for it and its period, a closing word of the label that the period gives in
     brackets said once), whether it is reported or calculated and the step that cites it, a thin bar whose length is
     the share alone with no number inside it (the rest drawn dashed when the source gives no figure for the whole),
     and under it what it is a share of (the denominator's label, with the whole's figure unless the share is computed,
     whose two parts are named above the bar instead), its period when the source states none, and its scope; a
     computed share tied to a question about a step without evidence says that the bar's length shows the share alone.
     Two shares with different wholes are never added, multiplied or joined, and a note says that each is a share of
     the whole named under it and that the wholes differ. A figure that is not a share is never charted. With no share,
     as when a card's path rests on text alone, the passage the path cites first leads, with its publisher, title, date
     and exact locator, and a line says that no chart is drawn;
  5. what remains uncertain: each open question that names a path step or a figure the key evidence shows (the share,
     its whole or its parts), its question and its explanation apart, with fixed words on what it is about (the steps
     it leaves without evidence, the share with its whole or the figures it is computed from, other steps and
     figures); helium: what share of Qatar's shipments passes the strait, right after the production share;
  6. what would weaken it: the falsifier; then the page sentence;
  7. the details in closed ruled rows, none drawn for a part the card leaves empty: the conditional reasoning; the
     exposures with type, role, direction, reason, flip condition and exposure figure; every figure with its unit,
     period, scope, denominator, calculation and source, and every passage with its source, locator and check date; and
     the open questions the reading layer does not show (those about single exposures). A link to an item in a closed
     row opens the row;
  8. the review, beside the research behind a fine rule on a wide screen and after it on a narrower one: the card's
     decision state, said once; then, when the reader cannot save, the first sentence of the server's reason in one
     line, any setup steps it gives behind "How to enable reviews", and no form; otherwise the form; then the history.
  On a phone a card version that shows no drawn flow shows its key evidence and what remains uncertain before its
  mechanism, so its first key item comes right after the claim.
  Every path step with a passage or an unshown figure, every share and the key passage has a discreet Source control
  in its row. It opens the source in place, under the row: for each figure or passage its publisher, title and date,
  the exact locator, the date it was checked and a link to that place in a new tab (for a computed share both sources
  and how it is computed), and Close returns the focus to the control once the place has closed. A passage is shown as
  the card's summary of what its source states (passages[].states), attributed to the source and never set in
  quotation marks; quotation marks appear only where a locator records the source's own words. A control's short name
  follows fixed rules: a publisher's own bracketed abbreviation, an agency's initials (three or more capitalised
  words) or a company's name, then the printed page, or else the year. On a phone of 375 × 667 or 375 × 812, inside the
  site's navigation (244 px with the operator bar), the AI-draft mark, the label and the claim, then the first key item
  (the chain's names, or the share with the caption that says what it is) are on the first screen, also when a long
  account name puts the operator bar's Sign out on a line of its own. There each step's link to its evidence rows reads
  Evidence, the figure and ↓ a space apart, under one underline. The decision form offers only the decisions the
  label allows; a rejection cannot be sent without a reason. The history lists every decision, rejections included and
  with their reasons, each with its revision and the SHA-256s it is bound to. Each tab, and the review above the
  history, give the card's decision state: the latest decision only when it is on the current revision; "No decision
  on revision N" when the only decisions are on earlier revisions, which stay in the history with their revision
  numbers; "No decision yet" only when the ledger was verified and holds nothing for the card; and "Decision history
  unavailable" when the ledger cannot be verified, with no form. A 409 keeps the typed reason and says to reload; a
  lost reply is settled from the saved history, never by sending again.
- **Export:** `python -m second_order link-cards export-reviews --anchor <anchor id> [--out PATH]`
  (link-card-review-export-0.1). Every decision of the report, across all its cards and revisions, rejections and
  superseded decisions included, in the ledger's order, each with its card revision and title, label, evidence,
  decision, reason, supersedes and superseded_by, the public reviewer name and the time; no account details. There is
  no filter. An unreadable history fails the export and nothing is written. The bytes are UTF-8 JSON with two-space
  indentation, a fixed key order, LF line ends and one final newline, and depend on nothing but the history and the
  published cards: the same history gives the same bytes. With --out the file is replaced only after the whole export
  succeeded; a shell redirect may re-encode the bytes (Windows PowerShell does). The owner reviews the export and
  publishes it separately.
- **Tests:** tests/test_link_cards.py, tests/test_hormuz_content.py, tests/test_link_card_reviews.py and
  tests/test_link_card_review_api.py (SYNTHETIC cards, decisions and accounts from tests/link_card_fakes.py),
  frontend/tests/linkCardReviews.test.ts, linkCardRoutes.test.ts and linkCardLayout.test.ts (the template's choices
  on both committed cards and on SYNTHETIC ones, a text-only card among them), and the browser check
  `node frontend/tests/browser/link-card-review-check.mjs` (on tests/link_card_browser_server.py, which also serves a
  SYNTHETIC report whose card's path rests on text alone; inside the site's navigation at 1280 × 900, 375 × 812,
  375 × 667 and 390 px, read only, with an account name that wraps the operator bar, with the owner file removed for a
  moment and put back, and as the owner, with each source opened and closed).
- **Not here:** decisions on single exposures, editing a card from the page, and publishing a card version (the
  assistant writes it, and the validator checks it).
