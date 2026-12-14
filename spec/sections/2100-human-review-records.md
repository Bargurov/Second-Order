## Human review records

A person may save a review of a prepared draft view: notes, an optional status
("needs_revision" or "human_reviewed") and, for a draft outcome only, corrections to
the summary and to each leg's rationale, falsifier and headline_reports_move flag. The
graph, observable IDs, directions, horizons and primary leg are not editable. A status
records human judgment; it does not verify reasoning, establish research eligibility,
freeze or evaluate anything. Declines and failures take notes and a status only, so no
draft is invented for them.
- Records (record version draft-human-review-0.1): each save appends one immutable
  version under `data/draft-reviews/<draft id>/` (git-ignored), numbered and created
  exclusively, never rewritten. A version holds a server-stamped time, its parent
  version's ID, the attribution "local human reviewer", and the SHA-256 of the
  prepared view with its prompt hash, response hash and request ID. Its ID is the hash
  of its content. Corrections must differ from the model's values and are stored apart
  from them; the model's proposal, pilot records and prepared views are only read.
- Saves: POST `/api/drafts/{id}/reviews` is the only write route. It accepts strict JSON
  with exactly the documented fields, from a local Host, with this server's Origin, a
  same-origin fetch and a custom header that cross-site pages cannot send without a CORS
  preflight (never granted). GET `/api/drafts/{id}` sends each view with the SHA-256 of
  its exact bytes in the `X-Draft-View-SHA256` header, and a save's binding must name
  that fingerprint with the prompt and response hashes. A fingerprint that is not the
  current view's (even when those hashes still match), a parent that is not the latest
  version, or a save identical to the latest version saved against the same view is
  refused, and nothing is appended.
- History (view version draft-review-history-0.2): GET `/api/drafts/{id}/reviews` reads
  the versions verified (numbering, content IDs and parent chain) with the current
  view's fingerprint; an inconsistent history is reported, never repaired. A version
  bound to another fingerprint was saved against an earlier prepared view: the page
  lists it as such and never applies its corrections or treats its judgment as current.
  If the history's fingerprint differs from the view the page loaded, the page refuses to
  save until both are reloaded.
- Page: unsaved edits are guarded when switching drafts, following in-app links, using
  Back or Forward, and unloading the page. A save never replaces the form: edits made
  while it is in flight stay unsaved. A save without a readable reply is "not
  confirmed"; the page keeps the edits, offers no further save until the saved versions
  are checked, and settles the outcome from them without sending the save again: saved;
  saved but followed by a newer version (reported as saved, not refused; the newer
  version is shown only after an explicit reload, and a save from the outdated page is
  refused as a conflict); not saved; or replaced by a different version.
