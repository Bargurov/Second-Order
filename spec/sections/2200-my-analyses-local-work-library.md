## My analyses (local work library)

`second_order/analysis_library.py` (view analysis-library-view-0.1), served read-only at
`GET /api/analyses` and shown at `/analyses`. It adds no records, schema or persistence.

- Entries: each capture from Analyze an event whose one attempt has a published review
  view in the Tracker's own folder. Each is read only through the verified readers:
  `event_intake.verified` (headline, source URL, publication time as supplied and in
  UTC), `analysis_flow.attempt_state` (the view rebuilt from the attempt's records and
  compared with the published bytes) and `human_review.history`. The recorded mode
  (reservation) must agree with the run the view records: the mock run and a synthetic
  case, or the paid run and a real one.
- Review state, against the fingerprint of the view served now: none; current (the
  latest version was saved against this exact view: its status or none, its notes'
  first 400 characters and how many fields it corrects); stale (the latest version was
  saved against another view, so this view has no current review); invalid (the history
  does not verify). An invalid history is never shown as unreviewed.
- Unreadable records (a capture that no longer verifies but has an attempt, an attempt
  state "invalid", a mode that contradicts the view, a Tracker view no verified capture
  and attempt produced) are listed with the reason, never dropped or repaired. Captures
  with no attempt, an unfinished attempt or a response awaiting publication, and the
  prepared pilot drafts, are only counted.
- The client re-checks every entry and moves one it cannot read to the unreadable
  records. Search (headline, source address, model output, latest current note) and the
  outcome, response-mode and review-status filters are kept in the address. "Open
  review" uses the Tracker's `/?draft=` link with a `from=` address of this page, which
  the review screen accepts only as `/analyses` or `/analyses?…` for its link back.
