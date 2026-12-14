## Evidence-first research analysis (saved events)

`second_order/research_analysis.py` and `research_analysis_api.py`; page `/events/capture/:id/research`. A second
analysis mode beside the market-hypothesis draft, chosen explicitly: the Tracker's saved-event preview offers an
"Analysis mode" (the hypothesis draft, unchanged, is the default; the research analysis links to its own page), and the
event overview links to it. Nothing is prepared, sent or saved on load.

- Request (research-request-0.1): `POST /api/research-analyses {"capture_id"}` prepares, once per capture and prompt
  version, `data/research-analyses/requests/<capture>.<prompt version>/` with `request.json` (canonical bytes) and
  `manifest.json`, staged and renamed into place, read-only, never overwritten; preparing again returns the saved one.
  The manifest binds the capture's own request and source SHA-256s and byte count, its event fields and its recorded
  Inbox origin (the link file's SHA-256, entry ID, version and fingerprint) or that it has none; an origin record that
  does not verify refuses preparation. Every read re-verifies the request's bytes, the capture, the read-back of its
  event and captured text from the user message, and the origin binding (a changed or newly appearing link refuses
  it). The capture and its saved hypothesis request are only read.
- Prompt: claude-sonnet-5-5, effort medium, max_tokens 16,000, the capture's framing (headline, source URL, UTC
  publication time, `<source_text>`). research-prompt-2 (since 2026-10-26, research_requests.py) asks for the analysis
  as the response itself in the JSON output format (`output_config.format`, type json_schema) and offers no tool; the
  reply must be exactly one JSON document in one text block beside thinking blocks, read with a strict parser and never
  extracted from prose, and a source that supports no analysis says so as no_additional_finding (no prose decline; a
  provider refusal stays a decline). Its manifest names `format: json_schema` where research-prompt-1's names the
  tool. research-prompt-1 (one strict tool submit_research_analysis, tool_choice auto) is kept byte for byte, and its
  saved requests and results read under it; both of its live replies of 2026-10-26 broke the strict schema in the
  tool-call layer (docs/news-mvp-closure.md (private; not in the public repository)). The schema is identical under both. The reply supplies: established
  statements (1–10; basis action, data, assessment or forecast; 1–2 exact quotes of 8–400 characters each); one
  interpretation (kind finding with the statements it relies on, or no_additional_finding, an acceptable result);
  assumptions, competing explanations, missing information and tests (up to 6 each). No direction, horizon, forecast,
  trade or observable field exists. The source is untrusted data; no memory of other documents or later events; no
  earlier baseline is supplied, so no comparison is made; the analysis is retrospective, not an out-of-sample test; a
  publisher's forecast stays an attributed forecast. Limits that structured outputs cannot carry are enforced on receipt.
- Cost: the Tracker's planning estimate for the saved bytes at max_tokens (under research-prompt-2 with an assumed
  1,000 tokens for the JSON output format's unpublished system prompt in place of the tool-use one), plus this mode's
  output-limit assumption
  (the reply's limits hold its text to at most 27,900 characters; the rest is thinking headroom). Not a billing ceiling.
- Sending: one attempt per research request, ever, mock or paid, reserved exclusively under
  `data/research-analyses/attempts/<request>/` (reservation, exact request copy, a "sending" record before contacting
  the provider, the response after the credential check, the manifest last). Mock (`POST …/{request}/mock`,
  research-mock-1): deterministic synthetic content quoting the captured text, $0, labelled synthetic. Paid
  (`POST …/{request}/paid`, research-live-1): only on a server started with `--enable-paid-drafts`; the approval names
  the request SHA-256, `approve_paid_request: true` and the previewed estimate; key shape, approval, verification and
  the key's absence from the request are checked before the reservation; exactly the saved bytes are posted once
  through the pilot client (no retry, redirect, fallback or regeneration). Nothing is frozen or evaluated.
- Result (research-result-view-0.1, built on every read from the attempt's files; never stored): outcomes analysis,
  no_additional_finding, declined (no tool call, or a refusal stop; its prose is shown as the model's own words),
  incomplete (max_tokens, context window, pause), invalid (any contract break: envelope, model, blocks, schema,
  numbering or an unresolved quote) or technical_failure (provider error, transport error that may have been billed,
  credential echo). Every quote is located in the captured text by code (exactly, or after making quotation marks,
  dashes and whitespace plain) with paragraph numbers and code-point offsets, and the source's own wording is shown; a
  single unresolved quote refuses the whole reply. The outcome is recomputed from the response bytes and must equal the
  recorded one. The client re-checks each locator against the captured text the request carries.
- Reviews (research-review-0.1): `POST …/{request}/reviews` appends `data/research-analyses/reviews/<request>/NNNNNN.json`
  (status null, needs_revision or human_reviewed; notes), following the latest version and bound to the result view's
  SHA-256, the request and response hashes; history verified by numbering, parent chain and content ID.
- Reads: `GET /api/research-analyses?capture_id=` and `GET /api/research-analyses/{request}` never send or write.
  The event history (event-history-0.1) adds research rows (prepared, outcome, uncertain or unverifiable attempts,
  review versions) and the summary counts research_requests, research_results and research_reviews; `reviews` and
  `drafts` still count hypothesis drafts only.
- Verification: automated tests use fake transports and synthetic records only; simulated replies verify the
  workflow, not the quality of a model's analysis. Separately, one approved retrospective pilot on a single saved event
  has sent a real research request through the paid path (one attempt, no retry) and recorded the response and a human
  review. The reply was accepted as an analysis: it met the contract (structure, and every quote located in the
  captured text). The latest review status is needs_revision. This is not evidence of general model quality,
  forecasting performance, mechanism confirmation or verified billing.
