## Market data (FRED)

One adapter: the FRED API, series DGS2 and DGS10 for the source-bound yield IDs.
`market import` is the only network path. It runs only when invoked and reads
FRED_API_KEY from the environment; the key is sent as a request parameter only and
is never stored, logged, printed or included in an error. A missing key is refused
before any request or file is created.

Each import requests one pinned vintage for both series (realtime_start =
realtime_end = vintage date, default today in New York) and appends one snapshot
atomically, or nothing. A snapshot keeps the request without the key, gzipped raw
responses and their hashes, series metadata, the calendar identity and exceptions
version, and every date's classification. Units must be Percent and frequency daily;
a "Copyright" marker in the series notes stops the import.

Three facts stay separate. The observation date is FRED's row date. The vintage
date is the FRED real-time period requested; it is not the issuer's first
publication date, a row's realtime_start/realtime_end describe FRED's real-time
period only, and FRED may not keep past vintages for a daily series. retrieved_at
is our clock after every response arrived; it shows we possessed the values by
then, not when they first became public.

A re-import is a new snapshot. `market diff` lists dates whose stored value or
status changed or disappeared; nothing is overwritten.

Pinning: freezing a hypothesis whose legs are source-bound binds an existing
baseline snapshot in the same transaction (`freeze --baseline`). Every leg must be
source-bound, the snapshot must contain each series, and it must have been
retrieved before the freeze. The binding is append-only and cannot be changed.
Evaluation names an outcome snapshot explicitly (`evaluate --outcome`); it must be
retrieved no earlier than the baseline and no later than the evaluation clock.
Every date before the publication date (reference windows, placebo controls) comes
only from the baseline. Every date from the publication date on comes from the
outcome, so later revisions of pre-event history cannot change an evaluation. The
record names both snapshot IDs, and re-evaluating the same pair reproduces it
exactly. A bound hypothesis is skipped, with a reason, when no outcome is named. An unbound
hypothesis is evaluated against the committed demo fixture only when every leg is a
demonstration series; every other unbound one is skipped, with a reason, and no evaluation is
appended for it.
Source-bound replays are refused: a replay scores from the last date before
publication, which a baseline snapshot does not guarantee to contain.

Freshness policy B (freshness-b-1, store.check_freshness), applied by every new
source-bound prospective freeze, the commands and the interface alike: for every leg, the
baseline must classify the last expected SIFMA session before the publication date (its
recorded classification range for that series, from the classification boundary to the
last classified date, must contain it). Coverage is never inferred from acquisition or
retrieval time. A session the source states without a value is covered: it stays missing
and the readiness check still applies; nothing is filled, and reference history never
comes from outcome data. The refusal names the series, its coverage and the required
session. An existing record is never re-checked: re-freezing an identical stored
hypothesis returns it, and evaluation and preparation read stored records as they are.

Freeze helper (`freeze-draft`): accepts only manual, prospective, showcase drafts,
meaning a hypothesis without frozen_at, replay_as_of or supersedes. It stamps the
current UTC time, validates strictly, and stores the hypothesis and its baseline
binding through the ordinary append-only freeze, with every readiness, possession
and backdating check. It returns the hypothesis ID with frozen, recorded and bound
times. It never writes to the draft, and refuses a draft whose request (event,
engine, class, usage) is already frozen instead of restamping it.
Provider `manual` means the hypothesis was submitted outside the project's model
adapter; it does not mean no AI was involved. A manual draft may be AI-assisted, so
its engine model must say how it was authored and its prompt_hash must identify the
exact authoring recipe or prompt file.

Coverage: each series is classified from the requested observation_start to its
last returned row, so expected sessions a response omits at its start are
recorded as absent, never left out. The snapshot stores that boundary
(classified_from) separately from its first observation and first classified
date: a weekend or holiday at the start has no session to classify. An outcome
snapshot whose classification boundary is after the publication date is refused,
because sessions between the two would be invisible and would move the scoring
anchor and shorten the horizon. fred-2 snapshots are classified from their
requested start, and older ones fall back to their first classified date.
Coverage checks read only stored classifications; they never fetch data or
recompute a calendar. Interior
missing sessions stay missing (the leg is unavailable). Sessions after the last
returned row are not yet imported, so the leg is pending.

Readiness: storing a snapshot is not the same as having enough history to
evaluate. `market import` reports the stored snapshot and its readiness
separately, and `market readiness` (read-only) reports it for any snapshot and
publication date. Readiness runs the scorer's own reference-window and placebo
selection, under the active rules, at the event anchor an evaluation would use:
usable reference windows against min_windows, and selected and eligible placebo
controls. Freeze refuses a baseline that cannot give every leg's horizon its
required reference windows; partial placebo coverage is reported, not required.
There is no fixed session threshold. With gap-free daily history under rules
0.5.0, a leg becomes scorable from 120 + h sessions and all 50 placebo controls
become eligible from 301 + h sessions; missing values raise both numbers.

`market snapshots`, `market diff` and `market readiness` are read-only. FRED's
terms require this attribution wherever the data appears: "This product uses the
FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis."
