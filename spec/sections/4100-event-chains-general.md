## Event chains (general)

The design is docs/superpowers/specs/2026-11-15-event-to-chain-design.md (private; not in the public repository);
this section holds what the code keeps. A
general chain starts from one event, an Inbox entry (fuels) or a register event of a retained document (metals), and
sets out, link by link, one possible path from it to the parties it may reach: the source's words, computed figures,
general conditional mechanisms, the parties that may be reached and the gaps. It is not evidence that the event caused
anything and is not a forecast; the owner's review and reading are the owner's own view. Chains are content written by
the assistant; the app reads them and writes only the owner's reviews and readings. Admin and local-operator builds
only; no route is readable under /api/user/. A page read never fetches, writes or calls a model. The copper chains
(section "Event chains (copper thesis)") are unchanged: their schema, loader, records, routes and page are as they were,
and they stay on `/theses/copper/events`.
- Versions: event-chain-0.3 (a chain version; its pin also holds `context`, what each link shows beside its cited
  words, under "The pin"), event-chain-0.2 (the versions published before it, the first chain included, kept as
  published and still loaded) and event-chain-index-0.2 (content/chains/<chain id>/index.json and v<n>.json, the index
  mechanics of the copper chains: versions 1 to n, each {version, file, sha256, published_on}, the
  SHA-256 over the file's canonical JSON, a published version never changing); event-chain-review-0.2 and
  event-chain-reading-0.2 (the owner's records); chain-view-0.1 (one chain's reply), chains-index-0.1 (the Chains
  index), entry-chains-0.1 (the event page's block) and chain-settle-0.1 (the lost-reply answer); desk-view-0.3 (the
  Desk, section "Desk"); follow-up-view-0.2 is unchanged. research_use is "excluded" on every version; nothing here
  enters the store, a score, readiness or a thesis status. AGENTS.md rule 6 lets a chain's computed link show the crack
  bound to a verified snapshot, and nowhere else outside the fuels page.
- Modules: chain_schema.py, chain_links.py, chain_refs.py, chain_pin.py, chain_copper.py, chain_figures.py,
  chain_compare.py, chain_basis.py, chain_served.py, chain_view.py, chain_records.py, chain_api.py, chain_cli.py and
  fuels_changes.py; the copper `event_chain_*` helpers they reuse are imported, never copied or changed. Page:
  frontend/src/chains.ts (the fail-closed reader), chainFetch.ts, chainSave.ts, chainWords.ts, deskChains.ts,
  pages/ChainsPage.tsx, pages/ChainPage.tsx and the components Chain*.tsx and EventChainBlock.tsx.
- A version holds chain_version, id, version, previous_version, title (at most 100 characters), domain (fuels or
  metals), links, horizon ({days}, 1 to 3650), watch (at most three Inbox sources, each once), pin, change ({answers_review,
  note}, null in version 1) and provenance (prepared_by, ai_assisted true, research_use "excluded").
- Loading against comparing. Loading (chain_schema) reads a chain's own files and its pin, never the fuels or metals
  content: the index (versions, SHA-256), each version's fields, its links' own rules (kinds, order, ids, roles,
  bears_on, Assumes lines, labels, computed and not-held text, the form of each reference; a fuels mechanism's line is
  text and a metals mechanism's is null; a sector claim is a `transmission:` reference and at least four words; its
  conditions are distinct lines), the text rules, the pin's shape, and that the pin agrees with the links: `pin.cited`
  holds exactly one item for each mechanism and sector exposure, with the words the link names (its line; one text for
  a metals mechanism; a sector claim's text and its conditions), and, in an event-chain-0.3 pin, `pin.context` holds
  exactly one item for each fuels driver's mechanism and each sector exposure, in the links' order, with exactly its
  fields, each copied text one line within the fuels file's limit for it (a "changes when" line and the lag 240
  characters, the sentence 600; the content's phrase and digit rules are not run again at load), each sentence holding
  its claim word for word; a 0.3 pin without `context`, or a 0.2 pin with it, is refused. A
  chain whose files fail is refused alone, with its message (500 on its own read; the index lists it under "Not read").
  Not every hand edit is refused: `pin.cited` holds words, not references, so a mechanism's `ref` or a sector claim's
  `ref` changed, or a line changed together with its pinned words, with the index SHA-256 recomputed, still loads; the
  comparison then shows Evidence changed wherever the content does not hold those words, and an approval never carries
  over, since a review names the version's SHA-256. Comparing (chain_compare, under States) checks
  each cited link against the content held now: the item is held and still has the line, the channel's effect text
  still holds the claim word for word and its `flips_when` each condition, a metals entry is held with its pinned text.
  A cited line, claim or condition the content no longer holds is Evidence changed, never a refusal: the chain loads,
  its approval shows as on an earlier basis and its history stays reachable. While the cited words are held, a value an
  event-chain-0.3 pin holds beside them (a driver's "changes when" lines; a sector claim's sentence, the channel's lag
  or whether it is sourced) that differs from the content now is Evidence changed too; a change in an item, or a field,
  the chain does not show changes nothing. A fuels or metals mechanism content file that cannot be read, or that is
  absent, makes each chain that cites it Cannot be verified, each link showing its item as pinned ("its content cannot
  be read now"). The fuels drivers and transmission files are read together, so either one invalid makes every fuels
  citation unreadable, while an absent file affects only the links that cite it. The index, the event page's block and
  the Desk still list every chain. The pin command checks the same content rules when it pins, so nothing is pinned
  that the content does not hold. The general chains are unreadable as a whole only when a read fails at the operating
  system's level (the chains folder, or a folder a comparison reads).
- The links. Each has an id, unique in the chain; its position is its step number, so "step 3" in the owner's text
  keeps working. They come in this order: one event (first), stated, computed, mechanism (main, then offsetting, then
  alternative), exposure, not held. event: `inbox:<item id>` (fuels; the entry's title and feed excerpt are the source's
  words) or a `copper:` register passage (metals), with a label of at most 80 characters. stated: a `copper:` or `fcx:`
  passage with a label. computed: prose with placeholders and no typed digit, filled by code from one verified fuels
  snapshot (fuels_notes.fill; the rules of the fuels analysis prose, at most 420 characters). mechanism: a fuels driver
  (one line of its `direction`), a fuels channel (one line of its `second_order`) or an entry of the metals mechanism
  list, with a role (main; offsetting, which works against the main effect; alternative, another explanation of the same
  computed figures or stated passages that does not run through the event), `bears_on` (the exposures a main or
  offsetting mechanism reaches; the computed or stated links an alternative explains) and its own Assumes lines.
  exposure: one party, a sector party (a fuels channel; its claim is at least four words of the channel's effect text,
  from word to word, and its conditions are lines of the channel's `flips_when`), a company (one of its own `fcx:` stated
  passages) or a thesis element (a copper reason or risk). not held: a line starting "Not held: " or "No retained source
  states " (at most 240 characters) that may name the link it belongs to. Parties are not merged: a content item that
  covers more than one party gives each party the chain judges its own exposure, and a party that no main mechanism
  reaches is a not-held line, not an exposure; every exposure has at least one main mechanism that bears on it. A
  register event or a stated link needs exactly one thesis_element exposure, because the copper projection that checks
  passages reads the thesis element. A direction of effect comes only from content (a claim cited word for word, or a
  quoted passage); the chain's author never types one.
- What every link shows, in this order and never left out: Rests on (the basis, with its state now), Assumes and
  Missing ("Nothing named" where nothing is). Assumes holds, for a fuels driver's mechanism, the driver's "changes
  when" lines as the version pinned them, each shown as "Changes when: <line>", then its own Assumes lines (each
  starting "Assumes "); for a channel's or a metals mechanism, its own lines; for a sector exposure, its chosen
  conditions, each shown as "Flips when: <line>", then "Lag, for the channel as a whole, sourced|not sourced: <lag>"
  from the pinned lag and attribution, then its own lines. Such a line is a condition under Assumes and is never a link
  of its own. What a link shows beside its cited words (those lines, the lag, and a sector party's sentence) comes from
  the pin of an event-chain-0.3 version, in every state and also while the item cannot be read now, never from the
  content held now. An event-chain-0.2 version pins none of it, so it shows none of it: no "Changes when:" or Lag line,
  a sector party's sentence and lag null, and Rests on adds "This version does not pin what changes the driver, so it is
  not shown." (a driver's mechanism) or "This version does not pin the channel's lag or the sentence that holds the
  claim, so they are not shown." (a sector exposure, whose Rests on then opens "The claim from a fuels channel's effect
  text and the lines chosen from what flips it, as pinned.", naming no lag; a 0.3 party's opens "The claim from a fuels
  channel's effect text, its lag and the lines chosen from what flips it, as pinned."), after the sentence on its cited
  words; the text whose figures the owner's line may state holds only what is shown. An event link assumes "That
  the excerpt represents the entry; an account of a cause in it is the source's, not the chain's." and "The feed's
  timestamp is not a verified publication time."; a register event, "Nothing beyond the document's own statement; the
  chain adds no account of a cause."; a stated link, "The passage is the document's own account; a plan it states is not
  an outcome."; a computed link, "An accounting split, not a cause.", "One chosen benchmark, gross of every cost." and
  "The window is the snapshot's, not the event's." A fuels mechanism's Rests on opens "One line of a fuels driver's
  direction, as pinned." or "One of a fuels channel's second-order lines, as pinned.", then "Its cited sources are not
  retained documents." Missing lists the not-held lines whose `for` names the link.
- Pinned and current (the owner's decision of 2026-11-16). From the pin, and under the evidence-change rules (States):
  the cited line or claim, the chosen conditions, what changes a driver, the lag and whether it is sourced, and the
  claim's sentence. Current, labelled as such, and never part of the basis or an approval: a fuels item's title, author,
  review state and sources, read from the content held now. They are served only under `current` ({title, author,
  review, sources}) on a mechanism and a sector exposure (null for a metals mechanism, an item that cannot be read now,
  and a company or thesis-element exposure); Rests on names them in its last sentence, "Shown as the content holds it
  now, outside the approved basis: "{title}", {author}, {review}." (the review state, with "on <day>" when it has one;
  left out while the item cannot be read), and the page in one line, "Now, outside the approved basis: {title} ·
  {author} · {review}". They never present the source's state when the version was approved, and a change in them
  changes no state, approval or basis. A mechanism's voice says where its text comes from ("conditional · from a fuels
  driver", "a fuels channel" or "the metals list"), never the live author or review. The reasons that name an item's
  title ("... no longer in {title}", "... no longer as pinned in {title}") are statements about now.
- Text rules. The assistant's text (title, labels, names, Assumes lines, not-held lines, change note) is one line with no
  digit, no claim word, no view on a price's direction (English and Hebrew) and no six consecutive words of a source
  (event_chain_text.rule_problem and overlap, as in the copper chains); a computed link's prose holds only the analysis
  placeholders of the fuels note and none of its refused causal or forecast phrases; a direction word ("rose", "fell")
  comes from the code. The owner's text follows the copper rules (event_chain_text.owner_line, 280 characters, and
  owner_notes, 1,000 characters; no word list; the overlap rule and the masking of figures stay).
- The pin: `python -m second_order chains pin --chain ID --version N --published-on YYYY-MM-DD` (working session only; it
  fills a version's `pin: null` from the local records, checks the whole chain as the app would load it, writes
  the version back and appends it to the index with its SHA-256 and day; a version already indexed is refused, and
  nothing is written when the check fails). The pin holds the event (an entry at its latest held version, as
  event_links.check_origin accounts for it, with its excerpt and the time its first archived version was first seen
  here; or the register event {passage, event_kind, when}), the snapshot when a link is computed (its id, retrieval day,
  the last observation its barrel is computed on, and the engine versions), the words each mechanism and sector exposure
  cites, the copper part ({passages, documents, thesis}) when a link is stated or a thesis element is an exposure, and,
  for each watched source, the ids of the entries its archive holds, and `context`, what each link shows beside its
  cited words, as the content holds it at the pin: for each fuels driver's mechanism {link, changes_when} (the driver's
  "changes when" lines, in order; one to twenty, as the fuels list rule allows), for each sector exposure {link,
  sentence, lag, lag_sourced} (the sentence of the channel's effect text that holds the claim, the channel's lag and
  whether it is sourced), in the links' order; a channel's or a metals mechanism and every other link has none, and a
  metals chain's context is empty. The command pins only a version written as event-chain-0.3; another is refused with
  422 "chain_version: a new version is written as event-chain-0.3, whose pin holds what each link shows beside its
  cited words". A register-event chain always pins its copper
  passage, so the register passage is verified whether or not another link is stated. An entry whose version the
  archive cannot number is not pinned; a watched source whose archive cannot be read is not pinned.
- The horizon is counted from the pin, so it never moves: for an entry, the UTC day of its first version's first_seen_at;
  for a register event, the first day of the period the register states ("September 2025" gives 2025-09-01). Its end is
  that day plus horizon.days (90 for the fuels chain, the owner's convention for this slice). The page states: "Short
  term: <days> days counted from <day>, the day this machine first saw the entry. That is not a verified publication
  date. The short term ends on <day>; the long term is after it. The check-by date of an expectation stays in your
  follow-up." (for a register event the basis reads "the start of the period the register states" and the sentence "That is not a
  verified publication date." is left out).
- States (chain_compare). The chain's state is the first that applies in this order, every reason listed in that order:
  cannot_verify (the pinned snapshot is not held or the snapshots do not verify; a pinned document is missing,
  unreadable or changed; the entry is not held, or is not in its feed while its archive cannot be read; a cited line's
  content file cannot be read; a quote is not found where cited; the thesis element is not in the latest thesis),
  evidence_changed (the entry's content SHA-256 differs; a
  cited line's words changed; what an event-chain-0.3 link shows beside its cited words is no longer as pinned; a cited
  passage's wording or place changed; the register event or a passage changed or is gone), newer_held (a snapshot with
  new or revised prices; a later acquisition of a document whose pinned copy still verifies; a newer thesis version that
  still holds the element), else available. The fixed reasons for the entry and the content: "This machine does not hold
  the entry this chain starts from; it is shown from the chain's own pin", "The entry is not in its feed now and this
  source's archive cannot be read; it is shown from the chain's own pin", "The entry has a later version ({version} of
  {versions}) than the one this chain was pinned on", "The entry held now differs from the version this chain was pinned
  on; this machine cannot number its versions", "The snapshot this version was pinned on is not on this machine, or the
  snapshots do not verify", "The words step {step} cites are no longer in {title}" ({title} is the title of the driver
  or channel while it is held, else its reference), "What step {step} shows beside the words it cites is no longer as
  pinned in {title}: {what}" (while the words are still held; {what} names each pinned field that differs, in this order
  and joined "a", "a and b", "a, b and c": "what changes the driver", "the channel's lag", "whether the lag is sourced",
  "the sentence that holds the claim"; a link whose words changed has only the words' reason), "The fuels
  mechanism content cannot be read" and "The metals mechanism list cannot be read". The entry's reason follows the
  content SHA-256: it equals the pin's, no reason, whatever the version number; it differs and the archive numbers it,
  the later-version reason; it differs and the archive cannot number it, the differs reason (evidence_changed). A
  change to a content line the chain does not cite, or to a field it does not show, affects nothing.
- Approval. The latest review is the approval when it names the latest version's SHA-256 and says approved while the
  state is available or newer_held: approved. A latest review of an earlier version, or none, is awaiting_review; needs
  revision is needs_revision; approved while the state is cannot_verify or evidence_changed is approved_earlier_basis.
  Additional data alone (newer_held) does not cancel an approval, because the pinned basis is on disk and verifies; this
  differs from the copper chains, where a later acquisition of a document asks for revalidation. A change to what the
  approval rests on (cannot_verify, evidence_changed) stops it showing as current. An approval is saved only on the
  latest version while the state is available or newer_held; needs revision in any state.
- What a refresh brought (fuels_changes.compare_snapshots). Two snapshots are compared by their observations of Brent,
  New York Harbor gasoline and diesel, never by their retrieval time. A date before the later snapshot's first
  observation is outside its window and is not compared; a series not stored in both is not compared, and a snapshot set
  that holds a FRED (0.1) snapshot, or a series refused in the latest snapshot, makes that series not compared and is
  never called revised. Cases: same (every date both hold has the same value and the later holds no later date), new,
  revised (a date both hold with another value, or a held value now missing), new_and_revised, and not_comparable (no
  series compared). The lines: "Requested again on <day>; the prices are the same as your reading's|the pinned
  snapshot's|the note's snapshot's, through <date>." (same data: not newer data, not counted, no Desk mark; "the prices
  it could compare are the same" instead of "the prices are the same" when a series was not compared); "New prices
  through <date> since your reading|this version was pinned|the note was written." ; "EIA revised <n> price|prices
  already held, from <date> to <date>." ("on <date>" when the first and the last revised date are one day); and "Not
  compared: <Brent|New York Harbor gasoline|New York Harbor diesel> is not stored in both snapshots." A snapshot no
  longer held, or a set that does not verify,
  makes the comparison unavailable and says so ("The snapshot your reading saw|this version was pinned on is not
  on this machine, so prices cannot be compared with it." or "No verified fuels snapshot is held now.").
- The three bases (chain_basis), each comparison saying which two it compares. Pinned: the version's pin, fixed (the
  approved basis while the current approval names the version, shown as "What you approved", else "What this version
  was pinned on"), with the computed links filled from its snapshot. Your reading: what the page showed when the latest
  reading was saved, fixed per reading ("What your reading saw"). Held now: what this machine holds at this read. The
  state and the approval compare pinned with held now. Since your reading and Then beside Now compare the reading with
  held now; before a first reading they compare pinned with held now and say so. A computed link shows Then (filled from
  the reading's snapshot, or the pinned one before a reading) and Now (from the latest verified snapshot), side by side
  and never subtracted, each with its own retrieval day and "through" date (the day its barrel is computed on); a snapshot
  no longer held withholds its own side and never moves it to another. The page shows one box, "Then and
  now · the same data", only when Then and Now are one snapshot (no server line: there is no change) or a later
  retrieval of the same prices (the served change's case "same") in which every series was compared and both sides are
  filled (with every line of the server's prices item). Otherwise it shows Then beside Now, each side with its own
  figure or its own withheld reason, and below them every "Not compared" line of the server (and, for case "same", the
  server's requested-again line), so a valid earlier basis is never hidden behind one box and no such line is dropped.
  The approved basis stays reachable after later readings and never moves to a newer snapshot. A basis holds the chain
  version and SHA-256, the approval, the entry's content SHA-256 and version, the snapshot id, each cited document's
  acquisition and state (the pinned documents with state "unreadable" when the copper records cannot be read), the
  thesis version, each cited link's state (same, changed, context_changed or unreadable: whether its words, and what it
  shows beside them, are held as pinned; the pinned basis holds every one as same), and, for each watched source, the
  entry ids it holds or null when its archive cannot be read; its digest is `basis_id`.
- Since your reading (chain_basis.since), in this order: prices (the lines above; counted only for new, revised and
  new_and_revised), the entry (from and to are version numbers, null for a version this machine cannot number; counted),
  watched sources, documents (another acquisition), the thesis (another version) and cited links ({link, step, state},
  counted: state "changed" for its words, "context_changed" for what it shows beside them, listed only while that state
  differs from the link's state in the earlier basis). A watched
  source lists its entries new since the earlier basis, counted, with the sentence "Listed because they come from a
  source this chain watches. Nothing matched them to it."; a source whose archive cannot be read is listed as such and is
  not counted; one whose archive could not be read when the reading was saved is compared with the pinned ids, so an
  entry held since is never recorded as seen unshown. A same-data refresh and a not-comparable one are listed and not
  counted. A recheck judges nothing: it never says whether an expectation came true.
- Served links (chain-view-0.1). Each link carries id, kind, step, label, rests_on {text, state}, assumes and missing.
  An inbox event: the entry's title, excerpt, link and feed timestamp, its version of versions, and a state (same,
  left_feed, later, differs, not_held, archive_unreadable: the last two shown from the pin) with, for later and
  differs, the pinned words beside the held ones. The rests-on sentence is "The Inbox entry, pinned at version
  {version} of {versions} and first seen here on {day}: feed metadata, bound by its content SHA-256." and then "The
  entry held now is that version." (or "...; it has left its feed and stays in the local archive.", and "This machine
  cannot number the entry's versions now." when the held version has no number). A register
  event: its passage, kind and date from the register, and the passage's own state. A stated link: its quote and place
  only while its document verifies against its pinned acquisition (a later acquisition whose pinned copy still verifies
  keeps it shown, with "A later acquisition of {ref} is held; the pinned copy still verifies.") and the passage is found
  where cited, unchanged; otherwise the quote is null with the reason ("Withheld: ..."). A passage a version does not pin
  is "Withheld: this version does not pin the passage {ref}, so its wording and place are not checked". A computed
  link: then and now sides, each {snapshot_id, retrieved_on, through, text, problem}; text is null with "Withheld: this
  snapshot is not on this machine, or the snapshots do not verify" or "Withheld: a series this sentence needs is not
  verified in this snapshot, or is behind the others", never left out. A mechanism: its cited words as pinned,
  `current` (under "Pinned and current"), and its state (same, changed, context_changed, unreadable; for
  context_changed Rests on carries the "What step ... shows beside the words it cites" reason in place of "Same as when
  pinned."). An exposure: its name, claim, conditions, and, for a sector party of an event-chain-0.3 version, the
  claim's sentence in the channel's effect text, the channel's lag and whether it is sourced, each as pinned (null for
  0.2), and the channel's `current`, with the same states; the thesis-element exposure shows the element's title and
  statement while it is available. A not-held
  link: its text and `for`. The `exposures` list is the reading form's input: for each party its claim and sentence, the
  main mechanisms that bear on it, only the offsetting mechanisms whose `bears_on` names it, its conditions and what is
  missing. The reply also carries the viewer (the account a save from the page would be recorded under), the chain, the
  approval, the latest reading, since, the three bases, history (versions with their pinned basis, reviews, readings;
  an invalid history is shown as invalid with its reason and no records, the read going on), basis, basis_id and the
  binding (chain_sha256, approval_id and the latest review and reading ids).
- Records (chain_records). data/chains/reviews/<chain id>/NNNNNN.json and data/chains/readings/<chain id>/NNNNNN.json,
  created exclusively and never rewritten; the id is the digest of the record without it; each record names the one
  before; the history is verified on every read and every save, a history that fails is not repaired, and a record that
  the history would refuse is never written (500, nothing written). These are the only files the app writes. A review is
  {request_id, parent_review_id, chain_sha256, status approved|needs_revision, notes}; the server adds the chain
  {id, version, sha256}, pin_sha256, the account ({user_id, username}, or `local-operator`) and its own clock. A reading
  is {request_id, parent_reading_id, chain_sha256, approval_id, basis_id, judgments, line}: judgments name exactly the
  chain's exposures, each with short_term and long_term set to one of holds, offset, neither or not_sure; the server
  adds the chain, the basis it recomputed as `seen`, the horizon and the account. The page shows each word with its
  meaning beside the claim: holds, "You judge that this claim applies to this party in this horizon: the main mechanism
  reaches it and outweighs the offsets listed"; offset, "You judge that the offsets listed outweigh the main mechanism
  for this party in this horizon"; neither, "You judge that neither reaches this party in this horizon"; not_sure, "You do
  not judge it now"; and under the choices "Your choice is your judgment. The project does not test it, and nothing here
  shows a cause." The line is one line of 1 to 280 characters, Hebrew or English; a figure in it must be one the page
  showed (the entry, a filled computed sentence, a quoted passage, a claim or the thesis element's figures), and it is
  masked while its basis does not verify.
- Writes and bindings. POST /api/chains/{chain id}/reviews and /readings take strict same-origin JSON of at most 16,384
  bytes with exactly the documented fields, the header `X-Second-Order-Chain: 1` and, with an accounts store, the
  account binding (428 `account_binding_required` otherwise); they answer 201 {"record": ...}. A reading is saved only
  on the latest version, under the current approval (409 "The chain has no current approval, or it is not this one;
  reload to see it"), with the `basis_id` of the page it was written on: the server recomputes the basis, and when they
  differ it answers 409 "What this page showed has changed since it was loaded. Your draft is kept: review the change,
  then save again." and writes nothing. A snapshot, an entry version, a document acquisition or a watched entry that
  arrived between loading and saving makes the save 409, so a reading never records what was not shown; it stays in
  Since your reading until a reading is saved with it on screen. A change in what a link shows beside its cited words
  makes the chain Evidence changed, so the approval is no longer current: a reading from a page loaded before it is
  refused with the no-approval 409 (the record code checks the approval before the basis, whose id has changed too)
  and nothing is written. After any 409 of a reading (a stale parent, a changed
  chain, an approval that changed or a changed basis) the page keeps the choices and the line and the view it showed,
  reloads, and, while the basis it now holds differs from the one it showed, lists above the form the server's sentence
  and, under "What changed since this page loaded:", what differs: "A fuels snapshot retrieved on <day>.", "The entry
  now has version <n> of <m>.", "The entry now differs from the version this page showed; this machine cannot number its
  versions.", "A document this chain cites has another acquisition: <ref>.", "The thesis has version <n>.", "The words
  step <n> cites changed.", "What step <n> shows beside the words it cites changed." (each of these two only when the
  link's state differs from the one the page showed), "<n> new entry|entries from <label>.", "The archive of <label>
  cannot be read now.", "The
  archive of <label> can be read again.", "The chain's approval changed.", "The chain has a new version." and, only when
  the basis ids differ and no line applies, "Something this page rests on changed; the page now shows what is held.";
  the list is never empty (with the same basis, the server's own message is shown). A form that the reload closes shows
  the kept choices and line read-only, so they can be copied. A stale parent id, a stale chain_sha256 or an approval
  that does not apply is 409 with the latest record id; an identical review or reading (the same status or judgments,
  notes or line, and chain or basis) is 422; 422 and 404 {"detail"}; 401 and 403 from the access check in its contract
  shape. Two saves racing on one parent: exclusive creation lets one record follow it and the other request gets 409.
  Each save carries a random request id, which the record keeps. GET /api/chains/{chain
  id}/after?kind=reviews|readings&parent=<id> (chain-settle-0.1) answers with the one record that follows the parent, or
  none, and the state of the history; a save whose reply was lost is never sent again automatically, and succeeded only
  if that record is the request sent (the same request id, account, chain version, approval, basis, judgments and line
  as the server stores them); anything else releases the form with the draft kept, and when the check cannot be made the
  page says the outcome is not confirmed and offers Check again, which repeats the check and never the save.
- Reads: GET /api/chains (the Chains index: `groups` by domain, each row {id, title, event_title, state, approval,
  reading, recheck, path}; `refused` chains with their message; `general` {state ready|unreadable, problem}, unreadable
  with "The general event chains could not be read on this machine ({error}), so they are not listed." when they cannot
  be read at all, listing no row; `copper`, the copper chains' rows from their own view, or "unreadable" with the
  reason, so one side never hides the other), GET /api/chains/{chain id} (404 for an unknown id, 500 with its message
  for a refused chain) and GET /api/events/inbox/{item id}/chains (`chains`, those whose first link is that entry,
  joined by the entry's identity alone; `refused`, every refused chain with its message, since whether it starts from
  that entry is not known; `problem`, null or the sentence above when the general chains cannot be read at all, with
  no chain listed). A reading saved under the current approval is "current"; the latest
  reading otherwise, and every earlier one, is "earlier_basis", shown in the history with its basis and never as current.
- Screens. `/events/chains` (the Chains item of the Events row, between My analyses and Market context): one list grouped
  by domain, each row with the title, the event, the state, the review state, whether a reading exists and how many items
  wait for a recheck; the copper chains are listed in their group (Metals › Copper) and open `/theses/copper/events`;
  "No chain is published yet." when empty. `/events/chains/:id`: one column in this order, title and marks, Rests on
  now (state and reasons), the horizon line, the links, Your review, Your reading, Your follow-up (the entry's own
  thread, saved by the existing follow-up route and ledger, format unchanged), Since your reading, Bases and History; the
  owner's blocks carry the personal mark. The event page (`/events/inbox/:id`) gains one block under Your follow-up,
  Chain analysis, with its own read: "No chain analysis starts from this entry." and "A chain is prepared as reviewed
  content in a work session; it will be listed here and on the Desk.", or each chain with its version, state, review and
  reading state and Open chain; when a chain could not be read, never the no-chain text but "A chain could not be read
  on this machine, so whether one starts from this entry is not known." (or, beside the chains listed, "Another chain
  could not be read on this machine, so whether it also starts from this entry is not known."), what was not read and
  a link to all chains; the Chains page shows a general part that cannot be read under General chains. The page's own
  sentence: "Each chain is an AI draft; your review and your reading are yours." The chain page's lede: "A conditional
  reading, link by link. It does not measure the event's effect and claims no cause." Then follows what Since
  compares against; a same-data refresh is one quiet line. Labels: Available, Newer data is held, Evidence changed,
  Cannot be verified; awaiting your review, needs revision, approved, approved on an earlier basis; "no reading yet",
  "reading saved", "reading saved on an earlier basis"; and "<n> to recheck". Every other code the reply serves on
  screen (a link's state and the state of what it rests on, a document's state, a review state, an exposure's kind) is
  shown in plain words through one map (chainWords CODE_WORDS: "left its feed; kept in the local archive", "not held
  on this machine", "its record changed", "changed beside its cited words", "thesis element" and so on), never raw.
  Follow on a watched entry links to the entry's follow-up section on its event page and writes nothing. The page works
  by keyboard, guards unsaved text in both forms and, at 375 pixels, scrolls nowhere sideways (Then and Now stack, and
  so do the bases).
- The first chain: content/chains/eia-refinery-runs (Refinery runs and the crack; fuels; 90 days; watching EIA: Today in
  Energy), versions 1 and 2, an AI draft awaiting the owner's review, pinned read-only on the retained Inbox entry and
  fuels snapshots. Version 1 is event-chain-0.2, kept as published (byte for byte): its page shows no "changes when"
  line, lag or claim sentence, and says so on each driver and sector party. Version 2 (2026-11-16) is the same chain as
  event-chain-0.3, pinned read-only from the main folder's inbox and snapshots with the conditions pinned: the page
  shows each driver's "changes when" lines and each sector party's lag, its sourcing and the claim sentence. Its 24 links are the 13 of the design (event; two
  computed links; one main, one offsetting and two alternative mechanisms; refiners, cargo owners, carriers on fixed
  rates and airlines as exposures; oil producers and the company documents as not-held parties) plus one not-held
  "Missing" line for each of links 1 to 11.
- Desk (desk-view-0.3; section "Desk"). Events rows gain `chain` (true when a general chain starts from the entry); a
  thread row gains `chain` ({id, title, path, lines} or null) for the first chain that starts from its entry. The
  chains group lists the copper chains waiting and the general chains with lines, read apart: one that cannot be read
  leaves the other's rows listed, with "The general event chains could not be read on this machine ({error}), so they
  are not listed." or "The copper event chains could not be read on this machine ({error}), so they are not listed.",
  and the group reads unreadable only when both fail. A general chain is a row of the group only when it has lines
  and no open thread already carries it; with two chains from one entry the thread carries one and the other keeps its
  own row. The lines: "chain awaiting your review", "the chain's evidence changed", "the chain cannot be verified now" (a
  refused chain is listed so, with "The chain's files cannot be read: {problem}"; a chain that cannot be verified and
  also has an evidence change carries both lines, the cannot-verify line first), "new prices since your reading|the
  chain was pinned", "revised prices since ...", "the entry changed since your reading|the chain was pinned" (a later
  or differing version of the entry, counted) and "<n> new entry|entries from <source> since your reading|the chain was
  pinned"; a same-data refresh adds nothing. Data status, Analyses, gains each general chain as a member of the family
  "General event chains" (`general-chain:<id>`), its reasons carried apart by the state each gives: cannot verify
  names its reasons (its note, file "changed"); a chain whose evidence changed was checked, and its evidence differs
  from what was approved, so it is a member in the Desk state Evidence changed (section "Desk"), its reasons in
  `evidence_changed` and its file "verified" ("Evidence changed: the entry has a later version ..."), never "Cannot be
  verified" and never "Newer data is held"; a chain that also cannot be verified is Cannot be verified, naming only its
  causes, with its evidence change carried apart; newer data held is carried apart in every state. The copper event
  chains follow the same three distinctions, by the copper engine's own reasons (section "Desk").
- Fuels note member (Desk). A later snapshot is newer data for the fuels note only when its observations differ from
  those of the note's snapshot, by the comparison above: "a fuels snapshot retrieved on <day> holds <lines>", the lines
  as clauses (no closing period, an ordinary first word in lower case, a name such as EIA kept; a general chain's
  reasons are embedded the same way); a later retrieval of the same data is no longer "newer data held". When the
  snapshots do not verify the member keeps the plain wording, "a fuels snapshot retrieved on <day> is newer than the one
  this note was written for".
- An entry's follow-up block (follow-up-view-0.2, unchanged) says why no version of an entry is on screen, beside "This
  machine does not hold this entry, so a note cannot be written about it.", with the state of the archive that numbers
  it: "Why: the inbox does not hold this entry now, and this source's local archive cannot be read ({problem}), so no
  earlier version of it can be shown."; "Why: the inbox does not hold this entry now, and no local archive of this
  source's versions is held on this machine."; "Why: the inbox does not hold this entry now, and the local archive can be
  read but holds no version of it."; or, for an imported record, "Why: the imported record's files hold no version of this
  entry."
- Tests: tests/test_chain_schema.py, _links.py, _pin.py, _compare.py, _basis.py, _view.py, _records.py, _api.py,
  _figures.py, _metals.py, _content.py, _fixtures.py and _guards.py (the copper chains and the follow-ups unchanged),
  tests/test_chain_conditions.py (the owner's reproductions), tests/test_desk_chains.py,
  tests/test_desk_freshness.py, tests/test_fuels_changes.py and tests/test_follow_up_not_held.py (SYNTHETIC records,
  tests/chain_fakes.py; the committed chain valid; opt-in against the retained folders, read-only);
  frontend/tests/chains.test.ts, chainWords.test.ts, chainSave.test.ts and deskChains.test.ts; and
  frontend/tests/browser/chains-check.mjs, with its steps 20 to 22 in chains-reproductions.mjs and its plumbing and
  page helpers in chains-kit.mjs, and tests/chains_browser_world.py (`npm run test:browser:chains`; the server option
  `--chains` of tests/review_browser_server.py, with `--copper-events synthetic`, `--simulated-feeds inbox`,
  `--company-fcx synthetic` and `--metals synthetic`): twenty-two steps from a followed entry to a reading and a
  recheck, a lost reply, an edited feed entry, a removed snapshot, a user session refused, a server without accounts
  and phone width, then, on a third server with a world of its own (the world's `edit-content` edits the synthetic
  mechanism content), the owner's reproduction 1 (a cited driver's "changes when" line changes under an open draft:
  the save is refused with 409, nothing is written, the draft is kept, what step 4 shows and the approval are listed
  as changed, and after reload the chain is Evidence changed, approved on an earlier basis and still shows the pinned
  line), the Desk's Evidence changed (the member, the Analyses family and the chain's row) and reproduction 2 (the
  line step 4 cites is reworded: the page loads, Evidence changed, step 4 changed, the history reachable). Every owner
  value in a test starts "TEST VALUE, not the owner's view: " and every synthetic title "Simulated: ".
- Current limits: one chain, from the fuels domain; a metals chain is built and tested on synthetic records but none is
  published; no routine authors a chain or proposes its links; the Follow link writes nothing; comparing expectations
  with outcomes is not built; the chain and its mechanisms are AI-drafted and await the owner's review, and a chain's
  approval and readings are the owner's alone.
