## Israel historical data

### The CBS long history

The three monthly indices are the general CPI (120010), vehicle fuel (140690) and CPI excluding energy (110045).
This archive is separate from the monitor. The Israel overview shows local coverage and compares unambiguous months on matching bases.

- The owner runs `python -m second_order cbs-history refresh --series all` or requests one code. Each selected
  decade and each series' chain have separate requests. A narrower `--decade` still includes the chain.
  Each attempt appends a `cbs-history-retrieval-0.1` record under `data/cbs-history/<series>/retrievals`.
  Retain response bytes when available, including refused responses. No page or status read triggers a request.
- `python -m second_order cbs-history status` reads all three unless given `--series`. A series with no attempts
  is `never_refreshed`. A verification failure, including an empty successful window, makes that series
  `unreadable` and withholds its months. The last attempt and last success are distinct.
- The files in `content/israel-history/` are `cbs-history-rules.json` (accepted names, definitions, bases and
  exceptions), `cbs-cpi-releases.json` (release headers and printings), `cpi-weights.json` (basket weights) and
  `regimes.json` (regime intervals). New base identities and accepted names require reviewed additions. Series
  110045 accepts the CBS name 'The index, excluding energy'. Refused text is evidence for review, never an automatic alias.
- The `cbs-history-view-0.1` reader keeps versions of months and chains. A new base label on an existing period
  is a conflict. Do not use it to revise that period or to link its level. A date on a release, a retrieval time
  and the period described are separate. A printing without a dated release header supplies no release instant.
- Monthly conditions distinguish `never_requested`, `outside_window`, `refused`, `not_listed`,
  `missing_in_comparable`, `revised` and `held`. A missing printed percentage is a note, with the index level
  preserved. A count discrepancy is reported for its window. For example, a declared 120 and 119 returned months
  differ by one. The whole-series counts 238 and 237 cannot describe one decade. No gaps are filled.
- The newest chain and current versions give exact linked levels on the oldest base wherever factors exist.
  Check printed one-month and twelve-month changes to one decimal place. Exactly halfway, accept either adjacent
  tenth and list the tie. Report mismatches, unavailable checks and unlinked months separately. A result with
  zero comparisons provides no confirmation of coverage.
- Compare overlapping monitor observations on the same base, dated releases against recorded dates, and the
  latest served versions with retained printings. A difference is reported without changing either archive.
  A different series in the monitor folder makes comparison unavailable.
