## Draft review views (offline)

`prepare-drafts --attempt <dir>` is the explicit step that turns selected saved pilot
attempts into read-only review views (view version draft-review-view-0.1), written to
`data/prepared-drafts/` (git-ignored); `/api/drafts` and `/api/drafts/{id}` only read
them, whether or not Dossiers are prepared.
- Ownership: `prepare-drafts` owns `data/prepared-drafts/` and replaces its index with
  exactly the views it is given. The Tracker (mock and paid attempts) owns
  `data/tracker-drafts/` beside it: each view is one file, written under a unique
  temporary name and linked into place exclusively, never replaced; that folder has
  no index file. Reads list
  and serve both folders. An ID present in both is served only if the two files are
  byte-identical; otherwise it is reported as inconsistent. Both folders serialize a
  view identically, so its fingerprint and any review bound to it do not depend on
  where it is stored.
- Records: only the attempt's original request.json, response.json and manifest.json
  (with reservation.json). The request bytes must match the recorded prompt hash, the
  response bytes the recorded response hash, the reservation the manifest, and the
  outcome re-derived through the adapter's strict validation the recorded outcome. The
  source is read from the recorded request's single user message; an ambiguous
  extraction, a missing record or any mismatch refuses the whole preparation and
  writes nothing. Inputs are never rebuilt from current fixtures or the current prompt.
- Exposure: the source (untrusted, shown as plain text), the public draft or the
  model's public decline text, and selected provenance (run, case, model, effort,
  max_tokens, prompt version and hash, request ID, timestamps, HTTP status, response
  hash). Thinking and redacted thinking, the system prompt, headers, credentials and
  raw records are never included; a credential-like string refuses the view.
- Outcomes: draft, no draft (a decline or refusal), invalid response and technical
  failure are distinct. A view has no freeze time, evaluation, chart or ranking; its
  map is labelled as proposed. Every view is labelled "Not frozen · Requires human
  review" and comes with a generic review checklist; nothing is approved or scored, a
  structural check does not verify reasoning, and only an explicit human review save
  (below) records anything.
