## Event overview (private, local)

`second_order/event_overview.py` (overview event-overview-0.1) and `event_links.py` (links event-link-0.1), served
read-only at `GET /api/events/inbox/<item>` and `GET /api/events/capture/<capture>` and shown at
`/events/(inbox|capture)/:id`. Not the research Dossier: nothing is frozen, evaluated or scored, and nothing enters
research summaries.

- Anchors: an Inbox entry ID (its feed identity) or a capture ID. An entry version is its content fingerprint
  (`inbox_archive.content_sha256`, now also on every item of the inbox view).
- Links: `POST /api/intake` may carry `"origin": {"item_id", "content_sha256"}` beside the four form fields. It is
  checked before capturing (the entry must be held, current or archived, at that exact version; else 409 or 422 and
  nothing is captured), removed from the form, and recorded after the capture as `data/event-links/<capture>.json`
  (created exclusively, read-only): the capture, its request SHA-256, the entry ID, version number and fingerprint,
  its title, link and raw timestamp, and whether the captured headline and source URL still matched. The capture's
  request is built from the form alone. A link is verified on every read against the capture's request SHA-256 and
  located among the entry's versions; one that does not verify is reported and left unchanged.
- Joins: only by these IDs and links. No headline, date, similarity or retrieval-time matching; several captures of
  one entry are listed separately; shared retrievals link nothing.
- Sections: source (feed metadata with every archived version, or the capture's supplied time, captured text and
  origin); triage (results in `triage_plan.build_index` for the exact `headline_triage.fingerprint` of the entry
  version: current or earlier configuration, re-check provenance, claims, a count of other versions with results,
  and relations from responses whose scope included this version, labelled as suggestions); draft and review
  (`analysis_library.capture_analysis`, the reader My analyses uses; a review is current only against the exact
  draft-view fingerprint); market context (`event_context` and `market_store` as the market-context page reads them:
  unsupported, unreadable, needs_date, stale_confirmation, no_data, partial or complete).
- Context-date confirmations (event-market-context-0.2) keep the entry version's content fingerprint; when the entry
  changes, the latest confirmation is reported as being for an earlier version and no context date applies until a
  new version is confirmed (a repeat of the same date for the same version writes nothing).
- Processing history (`second_order/event_history.py`, event-history-0.1), in both overviews as `history`: dated rows
  in five steps, each with a state, tone (info, done, warn), label, detail, version, link to the existing record and,
  for sent work, a cost. source: each archived version (first and last seen, feed timestamp, text parts, the retrieval
  records that listed it and kept its response; versions first seen before any record are stated as a limitation) or
  each imported version; for a capture, its origin entry's versions. triage: every verified saved request whose
  entries or comparison context hold the entry, mapped to a held version by its exact input fingerprint, with one row
  per attempt (accepted, accepted on a local re-check, not accepted, provider error, no reply, uncertain for a paid
  send without a recorded reply, interrupted, invalid) or "prepared; nothing was sent", and the entry's result when
  accepted; snapshot records are not offered. analysis: each capture whose origin link verifies, its capture row and
  its attempt's row (none: nothing was sent; mock or paid draft outcome; invalid; uncertain). review: each human-review
  version, current only when bound to the view served now. use: freezes from verified freeze records whose capture is
  linked (`assessment_records.draft_links`, store read-only; none checked without a store); research intake is
  closed, so a freeze is never research use. Costs keep apart the planning estimate (whole request), the usage-derived
  cost and billing, which is never verified locally; unknown stays null. State: not_processed (no attempt and no
  capture; a valid state), processed, or needs_attention (an uncertain send or a failed or unreadable step). Limitations
  name captures without a recorded origin (counted, never attributed), unreadable requests, links and records, and
  that keyword matches, related-research links and opened pages are not processing steps.
- Processing index (`GET /api/events/processing`, event-processing-index-0.1): per entry ID, whether a verified saved
  request asked for its result, whether one was accepted (model or simulated) or attempted without a usable result, and
  how many captures' origin links verify for it. Reads only; for the Inbox list's chip.
- The review screen's way back accepts only `/analyses…` or `/events/(inbox|capture)/<id>`.
