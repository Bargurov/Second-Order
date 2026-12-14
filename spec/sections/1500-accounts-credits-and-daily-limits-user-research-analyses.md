## Accounts, credits and daily limits (user research analyses)

`second_order/accounts.py`, `registration.py`, `entitlements.py`, `credit_terms.py`, `auth.py`, `user_research.py`,
`user_api.py`, `onboarding_api.py`, `admin_api.py`, `admin_views.py`; the API contracts are docs/admin-user-contract.md
(user-api-0.3 for the Client, admin-api-0.2 for the Admin screens at `/admin`), docs/onboarding-contract.md
(onboarding-api-0.1 for the public pages), docs/news-usage-contract.md (user-api-0.4 and admin-api-0.3: news,
interests, search, publication import and usage limits; `news_api.py`, `usage.py`) and
docs/account-binding-contract.md (every user and administrator write
names the account its page was opened for; a request bound to another account than the session's is refused, 401
account_changed, before any route runs, and an unbound write 428 account_binding_required). No payment, purchase, e-mail or hosting; the server applies no grant, limit
or rate by itself: the operator's selected pilot terms are presets an administrator chooses explicitly (below).

- Store (accounts-3): one SQLite file beside the research data, separate from the research store, created only by
  `python -m second_order accounts add-admin --username NAME` (password typed at a prompt); an accounts-1 or accounts-2
  store is upgraded only by `python -m second_order accounts upgrade`, which adds the registration tables (to an
  accounts-1 store) and the publications, usage policies, usage events and news interests (all empty), keeping every
  row. A credit-policy publication carries an idempotency key bound to the administrator and the canonical payload:
  repeating it publishes nothing more, and any other use of the key is refused (409 idempotency_conflict). Every write is one
  `BEGIN IMMEDIATE` transaction, so tabs, threads and server processes are serialized; triggers make ownership,
  settings, policies, limits, quotes, attempts, sends, outcomes, resolutions and the ledger append-only, refuse a
  resolution above the reserved credits and require a return to release the daily slot. `serve` refuses to start
  without the store and never creates it.
- Identity: scrypt password hashes; random session tokens stored only as SHA-256; an HttpOnly, SameSite=Strict cookie;
  sessions end at sign-out, deactivation or after 12 hours. The role always comes from the store. Every API route is
  admin-only unless it is a session route (public) or `/api/user/*` (user); refusals of the access check use the user
  contract's error shape. The local Host, same-origin and custom-header checks are unchanged. A server built in code
  without the store (unit tests, the existing browser checks' launcher) is the local operator's, as before.
- Registration: `POST /api/public/registrations` (exactly username, display name, password and note; this page's
  Origin and session header) makes an inactive `user` row and a registrations row, nothing else; forged fields refuse
  the body, every taken or reserved name gets one `username_unavailable`, and the same username and password again is
  a duplicate. Statuses: pending, rejected, active, disabled. A pending or rejected registration cannot sign in; the
  right password answers `registration_pending`/`registration_rejected` with its own status (never the admin's
  reason). One admin decision per registration (registration_decisions' primary key; a second, concurrent or not, is
  `already_decided`); approval sets the account active and nothing else. Triggers refuse activation without an
  approval, a role change, and any ledger entry, daily limit, record owner, quote or attempt for an unapproved
  registration; the status action on one is `not_approved`.
- Source: `POST /api/user/sources` takes exactly headline (1 to 1,500 characters), source URL (at most 2,083),
  publication time (explicit offset) and text (at most 50,000 characters in any script, never truncated). Limits count
  characters; the body is read up to 270,000 bytes, which every form within them fits as a browser sends it (four
  bytes for a character at most). An unpaired surrogate escape is refused, as on the Tracker form.
- Ownership: a capture a user adds is theirs (record_owners). Captures without an owner row, and every existing record,
  stay the operator's; an admin may assign one capture to one user, once, with a reason. A record of another account
  answers exactly like a missing one.
- Effort: claude-sonnet-5-5 accepts low, medium, high, xhigh and max (verified from the provider's documentation, no
  live request); an admin policy enables a subset. A user's request is research-request-0.2,
  `<capture>.<prompt version>.<effort>` (research-prompt-2 since 2026-10-26), prepared once and immutable, identical
  to the operator's request under the same prompt version except
  `output_config.effort`, its manifest naming the preparing account. Changing Effort prepares another request. There is
  no fallback level or model. Operator routes refuse to mock, send or review a user's request.
- Policy and quotes: an admin policy version (credit-policy-N) names the model, the enabled levels with whole-number
  extra credits, the rates `base` (at least 1), `per_1k_input_tokens`, `per_1k_output_tokens`, the admin's per-request
  planning-estimate limit and the quote validity; settlement is "quoted". `credits = base + ceil(input_tokens_assumed /
  1000) * per_1k_input_tokens + ceil(16000 / 1000) * per_1k_output_tokens + extra_credits`, with the existing planning
  estimate's input count for the exact saved bytes. A quote binds user, request and its SHA-256, Effort, policy
  version, credits and expiry; a new policy version supersedes every earlier quote.
- Run: the approval repeats the quote's ID, Effort and credits with `approve: true`. One transaction rechecks the quote,
  policy, Effort, account, daily limit (count of unreleased attempts on the quota day in the configured zone, initially
  Asia/Jerusalem; day boundaries from the time zone database) and balance, then inserts the attempt (unique per request
  and per quote) and a hold of the quoted credits. A repeated approval returns that attempt. The send is recorded in the
  store before the transport is called (an attempt resolved first is never sent), then the existing send core reserves
  the attempt folder and posts the exact saved bytes once, recording the account in the reservation and manifest.
- Settlement: a recorded response of any outcome charges the quoted credits once; a run its own worker sees as never
  sent returns its credits and daily slot once; a provider or transport error, or a send without a recorded outcome,
  keeps its hold until an admin charges 0 to the quoted credits or returns them, once, with a reason. Nothing is
  refunded, cleared or retried automatically, and a new day releases nothing. The ledger reconciles: granted +
  corrections - charged - held = available.
- Execution lock (attempt_locks): the worker holds an operating-system file lock per attempt from before its send is
  recorded until it is settled; a process that ends releases it. An admin resolution takes the same lock, then rechecks
  in one write transaction that the attempt is unresolved, in the state the admin saw (send start and outcome) and has
  an outcome or is at least 15 minutes old; refusals report the actual state (already_resolved, state_changed,
  in_flight). Age alone never authorizes a refund; a returned or charged attempt is never sent. Runs use their own
  threads, so long sends never hold the threads other requests need.
- Credit terms: one credit is one point of application usage, with no money value. `GET /api/public/credit-terms`
  gives the active policy's version, offered Effort, quote validity, a size note and three SYNTHETIC examples (2,000,
  12,000 and 48,000 characters of plain text) quoted at each offered Effort by the same event construction, request,
  planning-estimate input count and formula a real quote uses, or the state no_credit_policy / no_effort_enabled.
  Size is the saved request's UTF-8 bytes (2 per assumed token), so other scripts need more points per character.
  `POST /api/admin/policy/preview` checks a draft exactly as a new version and returns the same examples with the
  admin-only planning estimate and whether the per-request limit refuses each; it records nothing.
- Presets: `GET /api/admin/policy` lists `presets` (the selected pilot terms: credits base 10, per_1k_input_tokens 0,
  per_1k_output_tokens 0, Effort extras 0/5/10/15/20) and `GET /api/admin/users` lists `allocation_presets` (100 credits,
  daily limit 3) and each user's `allocated`. A preset carries no model, quote validity or `max_request_usd` (none was
  selected; the field stays required). The Policy screen fills a draft from it, keeping the active version's limit and
  validity or leaving them empty; Users fills the credit and limit forms of an approved account with nothing allocated;
  each form is still its own POST, and a saved one is not filled again. Reads, startup, registration and approval apply
  nothing; nothing refills.
- Account: `analysis.reason` is the first applicable of sending_disabled, no_credit_policy, no_effort_enabled,
  no_daily_limit, no_credits_allocated (no grant or correction ever recorded) and no_credits_available, and
  `analysis.reasons` lists them all.
- Usage limits (usage-policy-N, `usage.py`): one server-wide, append-only policy of whole numbers the administrator
  types (per account: searches, imports, new sources and preparations per quota day, sources and source bytes held,
  requests per minute and in progress; per server: publication fetches and feed refreshes per quota day, refresh
  cooldown seconds), published once per idempotency key. Without one, news, interests, searches, imports, new sources
  and preparations are refused (no_usage_policy) and the feed refresh is refused. Each counted request reserves its
  usage event (and storage check, under a per-account lock) in one write transaction before it writes or requests
  anything and records a release row if it then writes nothing new, so concurrent requests at a limit never both pass;
  reopening an analysis is free. The protective limits live in the process's memory and answer 429 with a wait.
  Admin: `GET`/`POST /api/admin/usage-policy`, `GET /api/admin/usage` (today's counts per account and the server's
  budgets; local counts, not billing).
- News and research checks (the data owner's modules, `user_news.py`, `publication_import.py`, `research_quality.py`):
  user news (user-news-view-0.1) is a read-only projection of the operator's Event Inbox cache for approved users, with
  deterministic interests (news-interests-0.1) and a cache-only search; nothing on read or search contacts a publisher.
  Publication import (publication-import-0.1, publication-retrieval-0.1) reads one allowlisted Federal Reserve
  press-release page per explicit import, at most once per server, keeps its bytes, extracts the release's words
  (fed-press-release-extract-0.1) and saves them as the user's source only on confirmation of that exact text, with the
  entry version as its Inbox origin. The research-quality rubric (research-quality-0.3, computed on read) flags lexical
  mismatches between statements and their quotes for a person to look at; it rejects nothing, gives no score and is
  separate from results, reviews and evaluations.
- Quota zone: each run keeps its recorded quota day and zone; the zone may change only before the first run or usage
  event (a later change is refused in the reservations' transaction). User credit text follows the recorded resolution, and
  "sending disabled" means only the server's sending configuration.
- Projections: user payloads carry no model or provider name, money, token count, provider ID, request or response
  bytes, provider HTTP status or log; the Client's readers refuse any payload that does. Admin payloads add the actions
  view: per research request (operator and user) its type (local preparation, $0 mock, provider call), account, model,
  Effort, state, locally measured times with unavailable components named, reported usage, the planning estimate and
  the usage-derived cost (a local calculation, never verified billing; missing stays null). Reads, reviews and exports
  consume nothing. These limits govern this application, not a verified billing ceiling.
- Verification: unittest with synthetic accounts and a fake provider (roles on every route, ownership, projections,
  tampering, expiry, policy changes, thread and process races at the credit and daily boundaries, restarts, unsent and
  uncertain sends, idempotent resolutions, DST days), a check that real server payloads match the published contract
  fixtures and pass the Client's readers, and the admin browser check. No real request was sent. Registration
  (unittest): lifecycle, forged fields, duplicate and concurrent signups and decisions, restart, the upgrade, allocation
  reasons, an approved registrant's run, examples equal to real quotes, non-English sizes, the preview, real payloads
  against the onboarding fixtures and readers; the admin browser check decides registrations on the screen.
