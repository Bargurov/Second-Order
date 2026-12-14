## Interface freeze (Hypotheses)

`second_order/lifecycle.py` (version lifecycle-freeze-0.1) with `freeze_origins.py`,
served under `/api/lifecycle` for the one research store the server was started with
(`serve --store`, default `data/real/second-order.db`; `create_app` without a store
answers 503 on every lifecycle route). Reads: the store's state and frozen hypotheses,
baselines (the store's board-h15 snapshots and the kept packages), freezable drafts with
reasons, one frozen hypothesis, and one freeze action's outcome. Writes, each a same-origin
JSON POST with the lifecycle header: upgrade the store to schema 3, import a kept package
(package_snapshots; creating a schema-3 store when none exists), preview (writes nothing)
and approve one freeze.
- Manual origin: a strict form (headline, source URL, publication time with an explicit
  UTC offset, story ID, summary, authoring statement, and one leg per registered H.15
  observable with direction, horizon, link, channel, rationale, falsifier, headline flag
  and exactly one primary leg; no defaults). The map is built deterministically (event,
  one channel node per distinct channel, one observable node per leg). Engine: provider
  manual, model "Entered in the Second Order interface form; authoring as stated: …", and
  prompt_hash = SHA-256 of the exact submitted input (manual-hypothesis-input-0.1), which
  the freeze action keeps. Date-only publication times are refused (no time is invented).
- Model origin: a Tracker draft of the paid run (tracker-live-1), read through the
  verified readers (analysis_library), with a draft outcome, built under draft-prompt-6,
  whose latest review version is bound to the exact view fingerprint served now and has
  status human_reviewed. Mock drafts, declines, invalid responses, technical failures,
  draft-prompt-5 drafts and missing, stale, invalid or not-approved reviews are refused
  with their reasons. Only the review's permitted corrections are applied (summary; leg
  rationale, falsifier, headline_reports_move). The engine is the model's (provider
  anthropic, the answering model, prompt_hash = the saved request's SHA-256); the derivation
  (draft, capture, view fingerprint, prompt version, request/response hashes, model output
  SHA-256, review version and corrections) is recorded in the freeze action.
- Preview: validates the effective hypothesis as frozen now, requires every leg on the
  board-h15 provider and a baseline of that provider, then reports blockers rather than
  refusing: a schema-2 store, a baseline received after now, freshness policy B, readiness
  below min_windows, or the same request already frozen. Its binding (lifecycle version,
  freshness policy, effective hypothesis, origin, baseline, source bindings, New York
  freeze date) gives preview_sha256. It also shows the baseline's provenance, readiness,
  the expected scoring window from the SIFMA calendar (expected, not measured) and the
  classification.
- Freeze: the body names inputs, preview_sha256 and approve_freeze true (no freeze time
  field). A recorded action with that ID is returned as is. Otherwise the preview is
  recomputed at the server's clock; a different SHA-256 (review, content, baseline, policy
  or New York date) refuses with 409 and the new preview; a preview with blockers is
  refused unless this action was just recorded by another request. store.freeze_with_action
  then runs every freeze check inside BEGIN IMMEDIATE, refuses another approval of the same
  request (request_identity), and inserts the hypothesis, its binding and the freeze action
  together. Concurrent requests with one approval produce one freeze; the others return it.
- Lost reply: GET `/api/lifecycle/actions/<preview SHA-256>` reads whether that approval
  froze a hypothesis; the page never resends an approval by itself.
- Everything frozen here is a prospective showcase under the daily date convention:
  H.15 observations meet the research timestamp gate only under rule daily-h15-research-0.1,
  and research intake stays closed. A freeze evaluates nothing, prepares no Dossier, acquires no outcome data and
  calls no model (assessment: next section); GETs and page loads write nothing.
- Verified with temporary stores, SYNTHETIC packages and a fake provider only; no real
  freeze or live model draft has gone through it.
