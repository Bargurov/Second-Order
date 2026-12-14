## Model drafting adapter (offline)

`second_order/model_draft.py` turns an operator's event (headline, source URL,
publication time, story_id) and source text into a hypothesis draft for review.
- Request (Claude Opus 5.5 migration guide): forced tool choice is rejected, so the
  request offers one tool, `submit_hypothesis_draft`, with `strict: true` and
  tool_choice `auto`, and sets effort explicitly (`output_config.effort`, medium).
  Drafting is conditional (prompt draft-prompt-5): the model calls the tool once, with
  no other text, only when the source text is sufficient and the event has a defensible
  connection to the offered observables; otherwise it may decline in a few sentences
  without calling the tool. A decline is the existing no-draft outcome: nothing is read
  from its prose and no draft is produced. Since draft-prompt-4 the prompt also says that
  a yield responding to a channel is a proxy for it, not a direct measure; that legs may
  use different horizons but move sizes are not compared across legs without support;
  that a forecaster survey is not market pricing; that each competing influence needs its
  channel and direction; and that unrelated news in the scored window belongs among the
  uncertainties. Draft-prompt-5 adds that legs may point in different directions, which is
  not a size comparison, though each direction needs its own rationale; that uncertainty
  alone is no reason to decline, while a missing or invented connection is; that unknown
  market pricing stays unknown; and that influences said to push either way need each
  one's channel and direction explained. These are instructions reviewed by a person, not
  structural checks. It sends no thinking or sampling fields; thinking is
  always on, and max_tokens (16,000) covers thinking plus the call. The tool schema
  omits keywords strict tool use rejects (string lengths, maxItems, minItems above 1);
  the prompt states those limits and the adapter enforces them after receipt.
- Ownership: the model supplies only the summary, nodes, edges and legs. Code sets the
  evidence class and usage (prospective, showcase) and the engine record: provider,
  the model that answered (exactly the requested ID), and prompt_hash, the SHA-256 of
  the exact canonical request body. A draft carries no freeze time.
- Observables: only registry entries with a prospective data path (DGS2, DGS10) are
  offered, as an enum in the tool schema. Observable nodes are the measured
  implications; channel and explanatory nodes are unscored and never have legs.
- Strictness: the response must be valid JSON with no repeated keys or non-standard
  constants, and its envelope fields must have their documented types (id, model and
  stop_reason strings, content a list). It must stop for the tool call and hold exactly
  one call of the draft tool; documented thinking and redacted_thinking blocks may
  accompany it, and any other block, text included, refuses the draft: no JSON is read
  from prose. Horizons must be the JSON integers 1, 5 or 20 (true and 5.0 are
  refused). The call input is validated in strict mode (no coercion or case folding;
  fields such as event or frozen_at are refused), then the composed draft is validated
  as a hypothesis frozen now. Any failure, including a refusal stop reason or a
  provider error, refuses the draft; nothing is repaired, retried or substituted.
- Credentials: every provider response, success or error, is checked for the API key,
  raw or JSON-escaped, before any field is read or quoted.
- Operator input is checked before any request: a publication time in the future is
  refused, and source text over 50,000 characters is refused, never truncated.
- Offline: the `model-draft` command never creates an HTTP client. It prints the exact
  request (`--print-request`) or validates a saved response (`--response`), recorded
  with provider `offline-replay` because its origin and its pairing with the request
  cannot be verified. The send function itself is not intrinsically offline: given a
  real HTTP client and key it would make a billed request. Only the pilot below passes
  one, and tests pass mocked transports.
  The freeze helper (`freeze-draft`) accepts manual drafts only; the lower-level
  `freeze` command does not check the provider, so it is not a gate against freezing a
  model hypothesis by hand. The interface freeze (below) accepts only eligible reviewed
  model drafts.
- Contracts (CONTRACTS): a prompt version names the provider whose source-bound IDs the
  request offers. draft-prompt-5 offers the FRED IDs and remains the adapter's default and
  the pilot's contract. draft-prompt-6 has draft-prompt-5's instructions word for word and
  offers the Board's H.15 IDs; the Tracker builds new requests under it. A saved request
  keeps its contract: verification never compares it with today's, the mock and paid paths
  read the offered IDs from the saved request, and nothing is rebuilt or remapped.
- Live pilot (`second_order/draft_pilot.py`): the only command that can send a model
  request. It runs synthetic review cases on Claude Sonnet 5.5, named by the pilot; the
  adapter's default model is unchanged. Each run has its own identity, directory and
  cases and is bound to one prompt version: pilot-1 (draft-prompt-3) and pilot-2
  (draft-prompt-4) covered clear-policy and insufficient-source and are complete, their
  records and an archived 401 attempt kept unchanged; pilot-3 covered the six other
  cases under draft-prompt-4 and is complete; pilot-4 reruns conflicting-labor-inflation,
  ambiguous-wording and headline-reports-move under draft-prompt-5 and refuses any other
  prompt version. Its case texts and prompt both changed since pilot-3, so a comparison
  cannot isolate the prompt's effect.
  `preview` prints the exact request, its hash and a cost estimate and sends nothing.
  `send` needs the key in SECOND_ORDER_ANTHROPIC_API_KEY and the previewed prompt hash,
  the SHA-256 of the exact canonical request body. The hash does not cover the code; the
  code identity (file hashes, git commit) is captured once before sending and kept with
  the reservation, and the final manifest repeats that captured identity.
  Before sending, the case is reserved by an atomic exclusive directory create that code
  never releases, so each case is attempted at most once, also after a timeout or crash.
  One attempt (no retry, no fallback, a 10-minute timeout). The exact request bytes, the
  exact response bytes after the credential check and a provenance manifest are kept
  under `data/pilot/` (git-ignored); nothing is frozen and no database is opened. Two
  synthetic cases establish neither forecasting accuracy nor model performance.
