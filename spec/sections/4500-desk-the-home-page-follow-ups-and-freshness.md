## Desk (the home page, follow-ups and freshness)

The design is docs/superpowers/specs/2026-11-11-desk-and-navigation-design.md (private; not in the public repository);
this section holds what the code keeps.
Admin and local-operator builds only; no route is readable under /api/user/. A page read never fetches, writes or calls a
model; the only requests are the existing explicit refreshes.
- The current read is desk-view-0.8. Rounds (the weekly stocks expectation trial): desk-view-0.7 added
  `follow_ups.rounds`, the rounds' lines read from their own ledger, not from the follow-up ledger; see the entry in
  Changes 0.5.68 above. Event follow-ups (the manual event's Follow and Reopen): desk-view-0.8 adds `follow_ups.events`,
  the event threads' lines and closings read from the event ledger, with "Updated after you closed it" above Due; see
  the entry in Changes 0.5.76 above.
- Versions: desk-view-0.4 (from 0.3: `news` replaces `events`, every other field stays; section "Desk, news first"
  below), desk-view-0.3 (from 0.2: every 0.2 field stays; GET /api/desk, areas and rows each with their own state, so a
  reader that fails withholds only its own lines; general chains: section "Event chains (general)"), follow-up-0.1 (the
  record), follow-up-view-0.2 (an entry's follow-up reply, with the state of the archive that numbers the entry's
  versions), follow-up-settle-0.1 (the lost-reply answer), desk-freshness-0.1 (the rules). Modules: desk_view.py,
  desk_collect.py, desk_freshness.py, desk_api.py, follow_ups.py, feed_contact.py, desk_news.py, desk_refresh.py.
- General chains: an entry a chain starts from carries `chain`; a followed entry's thread carries the chain's title, page and
  lines (`chain`), and the chains group lists the copper and the general chains read apart. See "Event chains (general)".
- Navigation: five sections (Desk /, Events /events, Sectors /sectors, Hypotheses /hypotheses, Library /library), each
  with a second row of links; the strip of showcase cases is on /tracker and on a Dossier only. The Sectors row is
  Metals, Fuels, Companies (Companies opens /companies); the copper pages mark Metals (section "Copper research",
  Navigation).
- The ledger: data/research-notes/follow-ups/NNNNNN.json, created exclusively and never rewritten; the id is the digest
  of the record; each record names the one before it; the history is verified on every read and every save, and an
  inconsistent history refuses saves (nothing is repaired). Two kinds: an event note (about an Inbox entry, with text,
  question, expectation, check_by and the basis copied from the entry version it names) and a closing (about an entry or
  a copper comparison, chain or the thesis, naming the note it closes). saved_at is the server's clock; check_by may not
  be before the saving day; limits: note 2,000 characters, expectation 500, question 280; the owner's text rules only,
  with no word list and digits kept. The copper ledger (data/research-notes/copper/) is read and never written.
- Routes: POST /api/events/inbox/{item_id}/notes (the version named must be the entry's latest held; 409 otherwise),
  GET /api/events/inbox/{item_id}/follow-up, POST /api/desk/follow-ups/closings (refused 409 when a newer note exists)
  and GET /api/desk/follow-ups/after?parent=<id> (the one record saved right after the parent, or none; reads only).
  Both writes need the local-write header and, in accounts mode, the account binding.
- An entry's follow-up block numbers the version on screen from its source's archive; when it cannot, it says why
  (the archive cannot be read, with its fixed sentence; no archive is held; or the archive does not hold that version)
  and what can still be verified: the version's content SHA-256, which a note saved there binds.
- Closing is an explicit record. A note saved after a closing opens the thread again, and its standing question,
  expectation and date are taken from the notes after that closing. Every closing is listed, a copper one included.
- Lost reply: the page sends a save once; if no answer comes it asks the ledger and either shows the record found,
  releases the form (nothing was saved) or says the outcome is not confirmed and offers Check again, which never repeats
  the save. A record is the save, on a 201 and on that check alike, only when it holds the whole request as the server
  stores it; a note with the same parent and words but another question, expectation, date, followed note or version is
  another record, and the draft is kept.
- Freshness: content/desk/freshness.json, read strictly, holds per family and per member "check again after", "data
  expected within" and the schedule for "expected next". The file, the requested time and the data-through period are
  separate facts; a member's state is the first that applies of cannot be verified, never requested, not requested (no
  contact at its last attempt), evidence changed (a general chain's; below), newer data held, no newer data returned,
  refresh due, newer publication expected (not confirmed), current. A family with a member not held reads Partial
  coverage, or Nothing retrieved, never Current.
  A feed whose last attempt was not sent for want of the contact says so of that attempt, dated, and the family
  row in Sources and data (folded) says beside it whether the contact is set now, and a fault line above Latest states
  the unsent attempt. A feed's archive (its version history) is a fact apart
  from its record: one that cannot be read is named with its fixed sentence on its family row and its member, beside
  whether the record itself reads, cannot be read either or is not held, and changes neither state.
  A member's tag follows its facts: "Not held: last request failed" for a failed request and "Request time not
  recorded" for a held member without one, never "Never requested". An analysis that cannot be verified names only
  its causes, on its line and on the family row; the newer data it also holds (a later acquisition, a comparison's
  changed record, a newer thesis version) is shown apart, as such, never as a cause. Only Refresh events is a button;
  every other row names its existing explicit action.
- Evidence changed (desk-view-0.3, the owner's decision of 2026-11-16; the rules stay desk-freshness-0.1): a general
  chain that was checked and whose evidence differs from what was approved is a member state of its own, apart from
  Cannot be verified (evidence that cannot be checked) and Newer data is held (a retained later basis). Every member
  carries `evidence_changed`, null but for such a chain, whose comparison's evidence_changed reasons it holds as one
  sentence of clauses. Order of the states, most severe first (desk_freshness.STATES, which gives a family its held
  members' worst): cannot_verify, evidence_changed, never_requested, not_requested_contact, newer_held, no_newer_data,
  refresh_due, newer_expected, current. Precedence: a file that does not verify is Cannot be verified, then a member
  not held takes its not-held state, then a set evidence_changed is Evidence changed, then newer data held and the
  rest as above. Its sentence: "Evidence changed: <what changed>." (its tag and the family's word "Evidence changed").
  A chain that also cannot be verified is Cannot be verified, its note naming only the causes, and its evidence change
  is shown apart on its line, "The evidence also changed: <what changed>.", before newer data held, which is shown
  apart in both states ("Newer data is also held: ..."). The page's reader refuses `evidence_changed` unless it is
  text in Evidence changed, text or null in Cannot be verified, and null in every other state, and unless a member
  that holds it is a general or a copper chain's (`general-chain:<id>` or `chain:<id>`). The field and its reading
  persist unchanged in desk-view-0.4.
- The copper event chains follow the same three distinctions (the owner's decision of round 3, 2026-11-16, inside
  desk-view-0.3), by the copper engine's own reasons (event_chain_evidence), which desk_collect.reasons_by_state sorts
  for the chain's Analyses member and its row in the chains group alike, so the two never disagree. A register event or
  passage the chain pinned that now holds other content ("The register event ... differs from the pinned one", "The
  passage ... differs from its pinned wording or location") is Evidence changed: file verified, no note, the reasons in
  `evidence_changed` as clauses. A record gone, the thesis version differing from its index, a document changed,
  missing or unreadable, a passage not found where it is cited, the target element to revalidate or not available, and
  a thesis with no published version stay Cannot be verified, naming only those causes, with an evidence change
  carried apart. A later acquisition (the engine's superseded) is Newer data is held only while the pinned copy still
  verifies, by the latest version's own verification: the copper page's `history.versions[].basis_documents` of the
  version in state "latest" (verify_pinned through the pinned acquisition), which the Desk reads (round 4, 2026-11-16).
  A pinned copy missing or changed there is a cause: the member is Cannot be verified, file "changed", its note "The
  pinned copy of the document {ref} is not on this machine, or its pinned acquisition record is not" or "The pinned
  copy of the document {ref} differs from its pinned acquisition record", and the engine's superseded reason stays in
  `newer_held`, so the later acquisition is carried apart ("Newer data is also held: ..."). A pinned copy the history
  does not give (no version served, or no state for that document) is not taken as verified: "The pinned copy of the
  document {ref} could not be checked". An invalid record history concerns the owner's records only and still serves
  its versions, so it is read as any other. While the pinned copy still verifies, a later acquisition and a newer
  published thesis version stay Newer data is held, carried apart in the other two states; a revalidation explained by
  a later acquisition alone is still newer data held. The row says what the member says: the state's own lines, then
  every later basis the member carries in `newer_held`, in the member's order, each once (round 5, 2026-11-16): "A
  later acquisition of a document it rests on is held; the pinned copy still verifies" for a later acquisition while
  every pinned copy verifies, else only "A later acquisition of a document it rests on is held" (a document changed,
  missing or unreadable, or a pinned copy that does not verify), and "The thesis has a newer version than the one it
  was pinned on" for a newer thesis version. A chain whose evidence changed: "Its evidence changed since it was
  pinned", then its later bases. One that cannot be verified says so first: when its engine state is unavailable, by
  the actual reason, "Not available: a document it rests on is not on this machine" for a document not on this machine
  or not checked (a source of the target element included), and its own line for any other ("Not available: the
  target element is not in the thesis's latest published version", "Not available: the thesis has no published
  version"); when the engine needs revalidation, "Needs revalidation: ...", unless a pinned copy that does not verify
  is the only cause; otherwise "The chain cannot be verified now" (a record gone or the index differing). Each pinned
  copy that does not verify follows as "Cannot be verified: the pinned copy of the document {ref} ...", then "Its
  evidence changed since it was pinned" when its evidence also changed (never that line alone), then its later bases,
  whatever the cause. One that holds newer data only says its later bases (a later acquisition: the engine's
  needs_revalidation explained by it alone, never "Needs revalidation"; or the thesis line alone). These lines and
  the field persist unchanged in desk-view-0.4.
- A publication comparison (`comparison:<id>`) follows the same rule for a later acquisition (round 5, 2026-11-16), by
  the copper research reply's own verification of its pinned copies, copper-research-view-0.2's
  `comparisons[].basis_documents` (section "Copper research"). A document the comparison calls superseded whose pinned
  copy is "verified" there is a later acquisition only: Newer data is held. One whose pinned copy is "changed" or
  "missing" is a cause: Cannot be verified, file "changed", its note the same pinned-copy sentence as a copper chain's,
  and the comparison's superseded reason stays in `newer_held`, the later acquisition carried apart. A missing
  verification counts as not verified: a reply without basis_documents, without that document or with any other state
  gives "The pinned copy of the document {ref} could not be checked". A comparison's changed record stays newer data
  held (desk_collect.LATER_STATES). A thesis with no published version is a cause for a comparison and the thesis
  member too, though neither is given that reason today (the copper research refuses to be served without a published
  thesis). The copper chain engine, the comparison engine (publication_comparison.py), their records, pages and routes
  are unchanged. Tests: tests/test_desk_copper_chains.py, on the synthetic copper world, each copper chain case for the
  member and the row together, each comparison case for its member and its reply; tests/test_copper_research_api.py
  for basis_documents; the Desk whose copper chain's evidence changed is captured as
  desk-copper-chain-evidence-changed.json (tests/test_chain_fixtures.py), which the page's reader tests read.
- The feed contact: feed_contact.operator_contact returns the value and where it came from (the process or the Windows
  user); the three readers (the inbox fetcher, news_feeds and the update planner) use it. It is read when a refresh
  starts. The Desk shows only "Feed contact: set, found in ..." (the process environment or the Windows user's
  environment), "Feed contact: not set" or "Feed contact: set in ..., but not usable: <reason>" (a value every
  refresh would refuse by the Event Inbox's rule: several lines, over 200 characters or not printable ASCII; until it
  is corrected every feed refresh is refused and no feed is requested), never the value.
- Tests pass the contact reader and the folders in; no test reads the real environment or the registry. The browser
  check is `npm run test:browser:desk`. Not in this slice: the copper desk reading closings, following a publisher-feed
  report, a refresh button for fuels, scheduling and scoring of expectations.

- Desk, news first (0.5.59; desk-view-0.4, desk-news-0.1, desk-refresh-0.1). `news` holds state, problem, window_days,
  first_view, per_publisher, recent_days, publishers_read, rules, listed_only_when_chosen, items, older, facets, faults
  and sources. Pool: news_reports.assemble over the Event Inbox and publisher-feed views the Desk has already read; the
  newsroom supplies only the story groups (news_views.story_index). Window: 14 days by publication time; a time later
  than the entry's first sighting is not used: the item is placed by its first sighting, `at_basis` is `first_seen`,
  Details says the stated time is later and `details.stated_later` is true, so the card reads "found <day> · stated time
  later", never "date not stated" (a stated date later than the sighting is flagged the same way). An empty date element
  (`<pubDate/>`) serves `details.raw` as null, never "". Recent arrival: first seen, or the current version first seen,
  within 7 days; an item published before the window that arrived recently is listed in the older-items fold, never in
  Latest. A story (newsroom group) is placed by its earliest report; one whose earliest report is older than the window
  but which has a member that arrived recently is listed in the older-items fold. Ungrouped reports with the same
  headline collapse into one item naming each publisher. Summary: the publisher's excerpt only, at most two sentences
  and 240 characters ("U.S." and similar abbreviations do not end a sentence; a longer sentence is cut at a word
  boundary with an ellipsis); none when the publisher gave none. Credit is null when a publisher has none. First view:
  eight items, at most two per publisher (the registry's publisher name) in the unfiltered view only. Filters (type,
  topic, publisher) are in the address and unknown values are ignored. Hidden by default: the publishers listed in
  content/desk/news.json (PR Newswire, TechCrunch; the file lists publishers only), counted and shown once their type or
  publisher is chosen. The type switch counts what each choice lists, so in the default view All leaves them out, as the
  count beside Latest does. Faults are by feed family and show above the list, including with an empty window. The UTC
  time is shown only within 48 hours. An Inbox entry reads Following while an open follow-up exists; after a closing,
  Follow is offered again. My tracking shows at most five rows. Sources and data status stay as before, closed on
  arrival.
- The one refresh: POST /api/desk/refresh (desk_refresh.py; admin and local-operator builds; header
  X-Second-Order-Desk-Refresh and, in accounts mode, an administrator's session). In accounts mode it must name the
  account its page was opened for (X-Second-Order-Account, as the owner's saves do): one that names another account is
  refused before any route runs (401 account_changed) and one that names none by the route (428
  account_binding_required), so neither takes a lock or a reservation or requests anything; a server without accounts
  needs no binding. It takes both existing refresh locks without waiting, reserves one usage refresh, builds the
  fetchers then (the contact is read then and never stored or shown), and requests each Inbox feed, then each connected
  publisher feed, once with no retry. Either lock held: 409, nothing requested. A refusal before the first request
  releases what was taken. The reply's `finished_at` is the server's clock after the last feed answered, and the outcome
  line opens with it ("Refresh finished 17 Nov, 09:42 UTC."). Without accounts it refreshes the inbox feeds and says the
  publisher feeds need a server with accounts. POST /api/inbox/refresh is bound the same way (the Events page sends
  the binding; with accounts a missing one is 428 and another account's 401, before its lock, the reservation it shares
  with this refresh, or any feed request; without accounts none is needed); otherwise it and the News desk's refresh
  are unchanged.
- Tests: tests/test_desk_news.py, tests/test_desk_refresh.py, tests/test_desk_view.py, tests/test_desk_api.py (SYNTHETIC
  publishers from tests/news_desk_fakes.py), frontend/tests/deskNews.test.ts, deskTracking.test.ts, deskRefresh.test.ts,
  deskSources.test.ts and desk-check.mjs (`npm run test:browser:desk`).
