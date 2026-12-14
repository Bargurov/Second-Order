## Interface assessment (Hypotheses)

`second_order/assessment.py` (lifecycle-assessment-0.1), `assessment_records.py` and
`outcome_retrieval.py`, served by `assessment_api.py` for the server's one store.
- Readiness (GET, reads only): the expected scoring window from the SIFMA calendar and
  the New York freeze date; for each candidate outcome, the dates the engine would
  measure, from evaluation.scored_window on the series pinned from the baseline and that
  outcome (history before the publication date from the baseline only). States:
  horizon_not_elapsed (a target date has not ended in New York; a date-only observation
  counts only after its date ends, and no publication time is promised), outcome_missing,
  missing_values (a source-stated gap in a leg's window, or another stated reason, will
  make that leg unavailable; nothing is filled), ready, recorded. The journal's own state
  comes from recorded metadata only (outcome_held, outcome_in_package for a kept package
  that needs only an import).
- Compatible outcome: a snapshot of the hypothesis's own provider that verifies (its ID is
  the SHA-256 of its payload; its copied source bytes match their recorded SHA-256; its
  classified rows match the recorded statuses, last date, source text and values), other
  than the baseline, received at or after the baseline and before now, classifying every
  leg's series from on or before the publication date. A FRED-bound hypothesis is offered
  only local FRED snapshots: nothing fetches FRED data or substitutes H.15.
- Outcome import (POST): one kept, accepted package, received after the baseline and
  covering the publication date, imported by package_snapshots from the publication date;
  an existing snapshot of that package that already serves is reused, and a repeat reuses
  its snapshot. A package that does not verify is refused with its problem.
- Preview (POST, writes and evaluates nothing): binds the assessment version, the
  hypothesis ID and the SHA-256 of its stored record, its request identity, provider,
  baseline and outcome IDs, the active rules and their hash, the cutoff and its rule, the
  readiness state, each leg's event anchor, scoring anchor, target, state and gaps, the
  stored evaluations of the hypothesis and whether this is a reassessment, giving
  preview_sha256. The cutoff is the latest of the outcome's receipt time, the effective
  freeze and the end (23:59:59 New York) of each leg's measured target date; it contains
  no clock reading, so a preview has no time-based expiry, and it must not be later than
  the server's clock. Blockers: a store below schema 4, readiness other than ready or
  missing_values, outcome problems, or an identical assessment already stored (same
  outcome, rules hash and cutoff). The freeze record pins no rules; the preview names the
  rules its freeze-time readiness check used, if recorded, and the active ones applied.
  The verdict and measured values are not computed or shown before approval.
- Assess (POST, "Evaluate and prepare Dossier"): the body names inputs, preview_sha256,
  approve_assessment true, reassessment (must equal whether evaluations are stored) and
  the previewed binding. A recorded action with that ID is returned as is; otherwise the
  preview is recomputed and any difference refuses with 409 and the new preview (unless
  this approval was just recorded elsewhere). evaluate_bound then evaluates only that
  hypothesis on the bound outcome, rules and cutoff; a pending leg or a date differing from
  the preview refuses with nothing recorded. store.record_assessment, in BEGIN IMMEDIATE,
  looks up the action, requires the stored evaluations to equal those the approval bound,
  refuses an identical evaluation, and inserts the evaluation and its action together.
  Then prepare_dossier prepares that assessment's Dossier; if it fails, the evaluation
  stays saved and the reply says "Evaluation saved; Dossier not prepared".
- Prepare (POST): prepares one stored evaluation's Dossier (from the interface or an
  offline command) without recording anything; an existing file that verifies is
  returned, one that does not is left alone and reported.
- Lost replies: GET `/api/lifecycle/assessment-actions/<preview SHA-256>` and
  `/api/lifecycle/retrievals/<plan SHA-256>/<attempt>` read what an approval recorded; the
  page never resends.
- Outcome retrieval (lifecycle-outcome-plan-0.2, its own approval scope): for 1 to 20
  selected H.15-bound frozen hypotheses, every expected session from each publication date
  to its latest expected target; sessions on or after today's New York date are listed and
  never requested; past sessions are held when a serving snapshot classifies them or an
  accepted kept package received after the hypothesis's baseline states them; past sessions
  not held that the Board's release cannot state yet (before 4:15 p.m. New York time on the
  weekday after them, h15_release) are listed as awaiting release, with the moment from
  which they can be obtained, and never requested; the other missing past sessions need one
  request for the whole release package, shared by every selected hypothesis. Dispatch
  reuses market_retrieval's fetcher and keep-and-validate path
  (`_send`) under the market store's write lock, on a server started with
  `--enable-market-retrieval`, with the plan recomputed before sending, an attempt record
  written before the request (market-context/lifecycle-attempts/, attempt version
  lifecycle-retrieval-attempt-0.1) and its outcome after, no redirect, retry or fallback,
  and the transfer and archive limits. The kept package records the lifecycle approval. A
  FRED-bound hypothesis is refused. Nothing is imported or assessed by a retrieval.
- Journal and reads: `/api/lifecycle` lists every frozen hypothesis with its lifecycle
  state, origin, provider, expected target and every stored evaluation by record time
  (none selected by result), with how it was recorded and its Dossier's state; GET routes
  serve one assessment exactly as stored and one prepared Dossier, verified.
- Draft links (GET `/api/lifecycle/draft-links`): from freeze actions whose identity is the
  SHA-256 of their binding, whose stored hypothesis rebuilds from the approved content at
  the recorded freeze time, and whose effective content matches its SHA-256; joined by the
  draft ID they recorded, with the review version used at freeze. Records that do not
  verify are reported, never linked. No draft, view, request or review is rewritten.
- Everything assessed here is a prospective showcase: no success rates, research
  denominators or claims of validated forecasting performance.
- Verified with temporary stores, SYNTHETIC packages and fake transports only; no real
  outcome download, evaluation or Dossier preparation has gone through it.
