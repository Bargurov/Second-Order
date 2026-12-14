## Headline triage (inbox discovery support)

The operator started this milestone on 2026-10-08. API efficiency is an acceptance requirement. It extends the
Event inbox; it is not another inbox. The request contract is in `second_order/headline_triage.py` (triage version
headline-triage-0.3, prompt triage-prompt-5, schema triage-schema-4, view headline-triage-view-0.4, validation
triage-validation-3). What to request
is in `second_order/triage_plan.py`. Records, claims, approval and sending are in `second_order/triage_flow.py`.

- Purpose: browse fewer repetitive headlines and choose which entry deserves a full analysis. Not hypothesis
  drafting, market-impact prediction, importance, scoring, ranking or trading guidance.
- No automatic processing: no timer, poll, schedule or model call on page load, navigation, feed refresh, restart or
  elapsed time. A refresh discovers entries only. Model work needs Preview triage, a visible plan and its own
  approval. No retry anywhere: the client has none, and code never re-sends.
- Selection: 1 to 25 entries, current or retained (archive). Entries are ordered by feed instant (newest first, none
  last), then source, then ID, so the order of a selection never changes a request.
- Inputs (recorded inbox data only): entry ID, source, publisher, feed category, title and whether it was shortened,
  official link, feed timestamp (raw, element, UTC instant when unambiguous), and excerpt and whether it was
  shortened. An excerpt that only repeats the title is sent as null. Retrieval times are not inputs.
- Per-entry reuse:
  - fingerprint: the SHA-256 of exactly the fields sent for the entry;
  - configuration: model, effort, thinking, prompt version and schema version, read at call time.
  A result is reused for the same fingerprint, configuration and mode (simulated results never count as paid ones),
  so reopening, restarting, reselecting in any order and unchanged refreshes request nothing. A changed entry is a
  new fingerprint; its earlier version and that version's result are kept. An identical title on another date is
  another fingerprint, and missing dates never merge anything.
- Statuses, resolved locally before anything is prepared:
  - reuse: a saved result for this configuration;
  - process: none yet, or explicitly re-requested;
  - earlier_version: a result only from another configuration. It is shown with provenance and regenerated only by
    explicit decision, so an upgrade never starts paid work on its own;
  - unresolved: an earlier request claimed it without an accepted result. It is never re-queued on its own.
- Comparisons are tracked apart from classification (`triage_plan.comparison_work`, shared by planning and dispatch).
  - Identity: both entries' fingerprints in canonical order, the mode and the configuration. Selection order and
    other selected entries never make a comparison new; a changed entry never reuses an older one. A relation keeps
    its own wording and member order.
  - Scope: the candidate pairs still needed are the request's comparison scope, canonical (each pair sorted, the list
    sorted; the order states no direction). It is saved in `selection.json` and `prepared.json`, carried in the
    request bytes as `comparison_pairs` (so it is part of the SHA-256), repeated by the approval and named by the
    prompt as the only pairs the model may relate.
  - A pair counts as compared only when it was in the scope of an accepted response under this configuration, with
    both versions. Entries merely appearing together in a request are not compared.
  - Candidate pairs: same publisher, and feed dates at most 10 days apart or either missing. Local metadata narrows;
    it never merges. A feed date without a usable instant counts as missing: the WTO's placeholder times, and EIA's
    stamps under daylight saving. Pairs across publishers are never compared, so duplicate coverage across
    publishers (an EIA article and a WTO item, or a Federal Reserve release and an EIA article, about one event) is
    not detected. That is a stated limit of this policy, not a finding of separate events.
  - A candidate pair not yet compared brings its earlier entry in as comparison context: ID, source, publisher,
    title, link and feed instant. No excerpt is sent and no new result is asked for it.
  - A pair claimed by an earlier request without an accepted result (in flight, failed or uncertain), or compared
    only under an earlier configuration, is not queued again unless one of its entries is explicitly re-requested.
- Plan: at most one request, holding every entry to process and the context its needed pairs require. With nothing
  to process and no needed pair, nothing is requested and saved results are shown. The plan reports the reused,
  processed, context, unresolved and earlier-version counts, the request count and the estimate. The estimate states
  the comparison context's share of input tokens.
- Output, validated whole after receipt:
  - exactly one result per entry, none for context, none missing, repeated or unknown;
  - a category from the documented taxonomy: Policy decision, Meeting minutes or record, Data release (formal
    statistical releases only), Forecast or projection, Analysis or report, Update or correction, Announcement or
    notice, Other, Insufficient information. Categories are only ever added, so earlier results stay valid;
  - an event type of at most 8 words, or null (always null when information is insufficient);
  - a summary aimed at about 25 words, grounded in the title, excerpt and metadata. Under triage-validation-2 and -3
    only one past 60 words or 600 characters is refused; triage-validation-1 refused anything past 25 words. Every
    attempt's manifest names the policy it was checked under.
  - Local re-check (`second_order/triage_recheck.py`, `POST /api/triage/<id>/<attempt>/revalidate` with the saved
    response's SHA-256): an explicit action that parses a not-accepted response again under the current policy, with
    its request's own entries, scope and model. Nothing is sent or regenerated. The outcome is written once to
    `<attempt>/revalidations/<policy>.json`, beside the unchanged original. A response accepted on a re-check is a
    usable result labelled as such, and blocks re-sending that request. 0.2 requests are not re-checked.
  Optional relations (`possibly_same_event`, `update_or_correction`, `separate_releases`) name two or more distinct
  supplied IDs (entries or context) and give a reason aimed at about 30 words: under triage-validation-3 only one past
  60 words or 600 characters is refused (triage-validation-1 and -2 refused anything past 30). Every two members of a
  relation must form one of the request's scope pairs (A-B and B-C never allow A-C), and an empty scope allows no
  relation; this is checked on receipt, not left to the prompt or schema. Within one response, an ID is in at most one
  same-event group. The same IDs may not be both one event and separate releases, and no relation may repeat.
- Refused whole, with nothing shown:
  - any content block other than thinking and exactly one structured text reply;
  - a stop reason other than `end_turn` (`max_tokens`; `refusal` with its category);
  - another model than the saved request named;
  - invalid or repeated-key JSON;
  - any rule above.
  Nothing is repaired, coerced, completed, merged or chained.
- Request:
  - `claude-haiku-5-5`; `output_config.effort` low; `thinking` adaptive, stated;
  - `max_tokens` 4,000 + 320 per entry (12,000 at 25), for thinking and the reply together;
  - `output_config.format`: a JSON schema whose result IDs are an enum of the entry IDs (no enum when there are no
    entries, and then no result is accepted) and whose relation IDs are an enum of the IDs in the scope (all supplied
    IDs when the scope is empty, since an empty enum is unusable; the check on receipt decides).
  The system prompt states its prompt and schema versions. No tools, sampling parameters, prefill or fallback models.
  Checked against Anthropic's documentation on 2026-10-08.
- Display: a relation is shown only for a selection holding every entry it names, with the fingerprints it had then,
  labelled with its request. Same-event groups are placed newest response first. One from another response that
  shares an entry is never merged or chained into a group; it stays a note. Updates, corrections and look-alike
  releases stay separate entries with notes. An ungrouped view lists every entry once. No entry or source is hidden,
  merged or deleted. A summary or event type stating a number absent from its entry's own title and excerpt is
  flagged, not refused.
- Records, under `data/headline-triage/` (ignored by git; `create_app(triage=...)` overrides it), apart from
  captures, attempts, drafts and reviews:
  - `requests/<triage-id>/`: the ID is `triage-` plus 24 hex digits of the request bytes' SHA-256. It holds
    `selection.json` (entry and context snapshots) and `request.json` (exact bytes), then `prepared.json` last
    (configuration, hashes, max_tokens, estimate). Files are written whole and never replaced; a different existing
    file is refused, and an identical plan reuses the record.
  - Attempt folders per mode: `simulated` or `paid`, then `paid-2` and so on. Each is created exclusively and holds
    `reservation.json`, `attempt.json` (sending), `response.json` (exact bytes; not kept for a paid reply that echoes
    the key) and `manifest.json` last (outcome, provenance, configuration, usage and cost when reported, attempts 1,
    retries 0, no fallback).
  - `claims/<mode>/<fingerprint>-<configuration key>/<n>.json` and
    `claims/<mode>/pairs/<hash of both fingerprints in canonical order>-<configuration key>/<n>.json`, each created
    exclusively before anything is reserved, name the request and attempt that claimed an entry or a comparison.
  Results and comparisons are read from the accepted responses and re-verified on every read; nothing is copied twice.
  A record that does not verify is listed and left alone.
- Approval and sending: `POST /api/triage` (`item_ids`, `mode`, `reprocess_ids`) plans and saves a request only when
  one is planned. `POST /api/triage/<id>/simulated` and `/paid` need the exact `request_sha256`, an explicit true,
  `reprocess_ids` and `comparison_pairs` (exactly the request's saved scope, in any order; anything else is refused);
  paid also repeats the planning estimate, which the server recomputes. All need the local-write checks with the
  `X-Second-Order-Triage` header.
  - Dispatch recomputes the request's comparison work as it stands. If it is no longer exactly the saved scope (work
    done, reserved or left unresolved by another request since the preview), or nothing at all remains, the approval
    is refused before anything is reserved and a fresh preview is needed; the remaining work is a new request with
    its own scope. Bytes and scope are never rewritten.
  - Claims cover exactly the saved scope's pairs, besides the entries.
  - Requests saved under headline-triage-0.2 have no scope. They are read as saved (their replies' relations
    unchecked, labelled as such) and never sent in either mode; their results are earlier-version results, and only
    the pairs their approval named count as compared under their own configuration. Nothing is regenerated on its
    own.
  - Every entry and every comparison is claimed before anything is reserved. Work with an accepted result is
    refused; work claimed before is refused unless one of its entries is re-requested. A concurrent claim fails
    exclusively, in this or another process, and a refusal removes only that call's own claims. Claims are never
    released once the attempt folder exists.
  - A second attempt of one request in one mode needs no accepted attempt and a re-request of every entry.
  - The saved bytes are posted once per attempt, never rebuilt. Simulated: an in-process transport with no network,
    whose placeholder results say no model read the entries, $0. Paid: only on `serve --enable-paid-triage` with the
    key in `SECOND_ORDER_ANTHROPIC_API_KEY` (a separate opt-in). A lost paid reply is recorded as an unknown outcome
    that may have been billed.
  Triage never consumes a capture's attempt and leaves the Sonnet drafting path unchanged.
- Estimate (planning only, not a billing ceiling): input is request bytes ÷ 2 + 1,000 tokens for the API's added
  prompts, output is `max_tokens`. Rates are $0.10/$0.50 per million input/output tokens, or $0.50/$2.50 above 100,000
  prompt tokens; no caching, batch or data-residency multiplier. Usage cost, when reported, uses the same rates.
- Reads: `GET /api/triage/selection` (plan and saved results), `GET /api/triage` (saved requests, newest first, failed
  and unreadable ones included) and `GET /api/triage/<id>` read only. They make no model call, network request or
  write, and create no folder.
- Client: an entry's "Select for triage" (at most 25, current or retained); the response mode; "Preview triage"; the
  plan; the entries and context exactly as sent; the exact request and hash; settings; the estimate with its
  assumptions; and an approval per planned request. Per entry, the results show its status, result, provenance,
  official link and "Analyze this event", which uses the held entry as it is now. They also offer "Request again" and
  "Regenerate with the current version" checkboxes, which need a new preview. A preview of another selection, mode or
  set of choices cannot be approved. Every server reply is verified before it is shown.
- Not yet done: no real provider request has been made with this path.
