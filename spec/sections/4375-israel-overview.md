## Israel overview

The administrator opens `/israel` to read `GET /api/israel` (`israel-view-0.1`). The local operator
can use the same page. A read or retry checks local records only. It never calls a provider or a model,
writes a file or starts a scheduled job. A damaged source leaves the other panels available.

### Observations, publication and retrieval

CBS supplies the general CPI (120010), vehicle fuel (140690) and CPI excluding energy (110045).
Each panel links to the corresponding Data Hub series. The Events home still reads 120010 alone.
Observation months and days, printed release dates and UTC retrieval instants have separate meanings.
A held release document can establish its printed date. An API retrieval cannot establish publication.
Both pages use the same printed CBS schedule, interpreted in Asia/Jerusalem and explicitly labelled as
a plan. There is no inferred monthly fallback after the last listed release.

### Representative rates and Brent

The Bank of Israel's terms require its prior written consent to copy or publish its content. Consent has not been sought or given. These rates are stored and shown for the owner's personal research use only, by the owner's decision; this is not the Bank of Israel's authorization.

The restriction covers USD/ILS, EUR/ILS and every derived figure. The Data Hub contains no Bank of
Israel rates. The public export excludes the private notes under `content/israel/private/` and their
private tests. The CBS calendar remains available. The page works when the notes are absent.

For each completed month use the month's average dollar price × the month's average rate. Both averages
use the same days with a verified EIA Brent value and USD/ILS rate. Require ten common days and coverage
from the first to the last weekday. Use exact fractions until display. Compare adjacent qualifying months
only, separating the dollar, currency and interaction terms. The ratio of the indexed lines measures the
cumulative currency move. Keep the arithmetic, regulated pricing rule, published estimates and hypotheses
separate. No estimate is applied to an observed move.

### History

When the local CBS history archive is present, show the held span, gaps, revisions and overlaps for each index. Omit ambiguous bases from comparisons and keep counts separate from the latest monitor. History does not establish publication time.

### Owner activation

Before integration, check a successful general CPI refresh and compare the existing view and Events rows
against the widened reader on a copy. After approval and integration, the owner may run
`python -m second_order cbs refresh --series all --last 24`, then
`python -m second_order boi refresh --series all --last 750`, then the usual EIA fuels refresh.
Each refresh is a separate explicit action. Nothing here authorizes publication.
