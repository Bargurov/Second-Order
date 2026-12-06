# IF1 - FOMC surprise size and KRE moves (Mission I post-outcome follow-up)

Protocol `if1-v1`, approved by the owner on 2026-12-05. It was amended before
the freeze twice: D1 on 2026-12-05 (section 6) and coverage on 2026-12-06
(section 5). It is frozen by the commit that adds it as
`stats/IF1_FOMC_SURPRISE_KRE_PROTOCOL.md`. That commit comes before any
surprise value is joined to a KRE response and before any follow-up return,
rank or statistic is computed.

## 0. Status and blinding

- This is a post-outcome follow-up to Mission I (`v1-archive`, I0-I2C). The
  Mission I KRE results, including the per-event FOMC 1d raw-return
  percentiles in `stats/I2B_MEMP_PRIMARY_COMPARISON.md`, were published before
  this protocol and were seen while it was drafted. No surprise value had
  been seen.
- The coverage amendment was made after the workbook's sheet names,
  headers and date coverage were inspected. No surprise value had been
  printed, seen or joined at that point.
- The study is descriptive only. It makes no causal claim, forecast,
  significance claim or trading conclusion. The permutation rate is a
  comparison check, not a p-value.
- The published Mission I files and the `v1-archive` tag stay unchanged. This
  work only adds files.

## 1. Questions

Both questions cover the FOMC decisions of 2018-2023: 49 of Mission I's 65,
after the coverage amendment of section 5.

- **H-A:** Do decisions with larger absolute surprises show larger absolute
  KRE moves? KRE moves are measured as percentiles within ordinary trading
  days.
- **H-B:** Does the median KRE percentile of the small-surprise tercile sit
  near the middle of ordinary days (40-60)?

## 2. Inputs

Marks: [v] verified on 2026-12-05; [ ] pending or assumed.

- **Decisions.** The 65 FOMC identities of `stats/G1A_FOMC_FRAME_INVENTORY.md`,
  in the order listed in I2B: 2018-2025, with 8/8/9/8/8/8/8/8 per year. Only
  `2020-03-15` has an anchor session that differs from its decision date (the
  anchor is `2020-03-13`). [v]
- **Prices.** `g_state_cache/g3_price_cache.db` (gitignored).
  - SHA-256 `a5bb09f87fa6566588baa6638119ce7b0b349d02143c72415b49d426b14c2754`.
  - Source: the Yahoo chart endpoint, fetched 2026-07-05T11:23Z.
  - 2,385 joint KRE/SPY/XLF adjusted sessions, 2,011 of them in 2018-2025.
    No close is null. [v]
- **Surprises.** San Francisco Fed, "Monetary Policy Surprises".
  - Page: `https://www.frbsf.org/research-and-insights/data-and-indicators/monetary-policy-surprises/`.
  - File: `https://www.frbsf.org/wp-content/uploads/monetary-policy-surprises-data.xlsx?2026-12-04`.
  - The page defines the two measures as follows [v]:
    - The raw surprise (primary) is the first principal component of
      30-minute changes in money-market futures rates covering the next four
      quarters.
    - The orthogonalized surprise (pre-specified secondary) is the residual
      of a regression of the raw surprise on six economic and financial
      variables.
    - Units are basis points.
  - The split of 10 minutes before and 20 minutes after the announcement
    comes from Bauer and Swanson (2023). The page does not state it. [ ]
  - **The file as downloaded** [v]:
    - `monetary-policy-surprises-data.xlsx`, 301,655 bytes.
    - SHA-256 `708606624de050cdaf6fd850a320b38d45099ab7c2398e01ba12dcece5743668`.
    - The owner downloaded it from the URL above on 2026-12-06 at 01:55
      Israel time (2026-12-05T23:55:56Z). The time comes from the file's
      timestamps. The URL comes from the Windows download record, and it
      matches the URL above exactly.
  - **Sheet and columns** [v]:
    - Sheet `FOMC (update 2023)`.
    - Date column `Date`. Raw surprise `MPS`. Orthogonalized surprise
      `MPS_ORTH`.
    - The sheet has 361 dated rows, from 1988-02-04 to 2023-12-13.
  - **What the workbook's own Description sheet says** [v]:
    - The updated data use "data up to December 2023".
    - `MPS` is the first principal component of the ED1-ED4 changes, scaled
      so that its impact on ED4 is unity. `MPS_ORTH` is the residual on six
      macro and financial variables.
    - `MPS_ORTH` is set to NA for March-December 2020, by design.
  - The full structure, coverage, terms and credit are recorded in
    `stats/IF1_FOMC_SURPRISE_KRE_SOURCE.md`. That file is committed with this
    freeze.
- **Terms of use.** The FRBSF site policies allow reproduction if it is not
  for private gain and is credited to FRBSF. Third-party material needs its
  copyright owner's permission. [v]
  - **D4:** the public source file records the download URL, the download
    date, the SHA-256, the sheet name, the exact headers, the date coverage,
    and the credit to the Federal Reserve Bank of San Francisco (series
    updated from Bauer and Swanson 2023). The public repository contains
    neither the Excel file nor any surprise value, and no value derived in
    basis points (such as a tercile boundary). Both stay local. Tables and
    the chart show each decision's surprise rank and group only.

## 3. Windows

In both windows the surprise is a 30-minute intraday measure. The KRE response
is a close-to-close return on adjusted closes, `(P_end - P_start) / P_start`.

- **Primary window:** from the close of the previous joint session to the
  close of the decision date.
  - The window also includes the trading hours of the decision day before
    the announcement.
  - 2020-03-15 was a Sunday and has no session.
  - 64 of the 65 decision dates are sessions that have a previous session. [v]
  - After the coverage amendment, at most 48 observations fall in the study
    period.
- **Inherited window:** Mission I FOMC/1d/raw_return, from the anchor close to
  the next session's close. The abs mid-rank pct is taken as published in I2B.
  - For 64 of the 65 decisions the window starts after the announcement, so it
    measures the following trading day.
  - Only for 2020-03-15 (2020-03-13 to 2020-03-16) does it contain the
    announcement.
- **Reference set (both windows):** the 1,816 ordinary FOMC 1d close-to-close
  intervals of Mission I (I1/I2A).
  - Formula: abs mid-rank pct = `100 * (#{|r| < |y|} + 0.5 * #{|r| = |y|}) / 1816`.
  - Computed with `scripts.i2b_memp_primary.mid_rank_percentile`, unchanged.
  - A dates-only rebuild on 2026-12-05 gave 1,816 intervals, per-year counts
    227/228/226/228/227/226/228/226 and 927 disjoint windows, all identical to
    I1. [v]
  - Count by the weekday of each interval's ending close: Mon 372, Tue 412,
    Wed 350, Thu 341, Fri 341. [v]
  - The reference stays the 1,816 intervals of 2018-2025 after the coverage
    amendment. Percentiles keep their Mission I meaning, and the published
    inherited-window values still apply. The study decisions themselves are
    2018-2023.
- **Limitation:** the reference set was built around the inherited window: it
  excludes starts e-1, e and e+1. It therefore includes the interval that
  ends at the session before each decision. That interval shares one endpoint
  close with the primary window, but no return day.

## 4. Verification gate and fallback

The gate runs after this freeze and before any join. It runs the
`v1-archive` code, unchanged, on the cache and requires all of the following:

1. the cache SHA-256 above and the 2,385 / 2,011 session pins;
2. an FOMC 1d reference N of 1,816, with the per-year counts and the 927
   blocks above;
3. all 65 published inherited-window values reproduced at the published six
   decimals: the response, the abs pct and the signed pct; MEMP 0.674559; and
   a signed-percentile median of 0.339207.

- **If every check passes:** the primary window is available, and the
  inherited window becomes a sub-check.
- **If any check fails:**
  - only the inherited window is used, from the published percentiles;
  - the hypothesis is phrased about "the trading day after the
    announcement";
  - the day-of-week check is marked not applicable for that window;
  - there is no primary window.

The gate's outcome is committed before the join.

## 5. Matching and missing data

- Match on the exact decision date, which is the date in the identity. This
  applies also where the decision date differs from the anchor. There is no
  plus-or-minus-one-day tolerance and no imputation.
- For each window and surprise measure, report how many of the 65 matched,
  how many were usable, and every missing date with its reason:
  - S1: no row for the date;
  - S2: a row whose value is empty or not numeric (the source writes NA);
  - P1: no session on the decision date;
  - P2: a missing price.
- **Duplicate dates.** If a decision date has more than one row in the
  source, the load is refused. Other dates with more than one row are
  dropped and counted, and never resolved to a single row. The source has
  seven, all in 1988-1991. Its Description explains them as two
  announcements on one day.
- **Coverage amendment** (owner, 2026-12-06, before the freeze):
  - The source ends at 2023-12-13, so the study period is 2018-2023. It holds
    49 decisions.
  - A summary classification requires at least 46 usable observations and
    at least one usable observation in each year 2018-2023. 46 is 60/65 of 49,
    rounded up. Otherwise the results are descriptive only.
  - The approved rule had been at least 60 usable observations and every year
    2018-2025.
  - The 16 decisions of 2024-2025 have no row in the source (S1). They are
    listed as outside the study period.
- The source lists five announcements in 2018-2025 that are not among
  Mission I's 65 decisions: 2019-10-11, 2020-03-19, 2020-03-23, 2020-03-31
  and 2020-08-27. All five are flagged unscheduled. They are not used, because
  the decision frame stays Mission I's.
- 2020-03-15 is always missing from the primary window (P1). The report states
  that its absence may affect the test of the hypothesis and that the
  direction of that effect is unknown. The same applies to any missing 2020
  unscheduled decision, including the four 2020 announcements above that are
  outside the frame.

## 6. Computation

- **Terciles.** Rank the usable decisions by |surprise|, with k = floor(n/3).
  - The bottom tercile holds every decision with |s| at or below the k-th
    smallest |s|.
  - The top tercile holds every decision with |s| at or above the k-th
    largest |s|.
  - Ties at a boundary enter the group together (D1), so a group can be larger
    than k. Group sizes are reported.
  - **D1 amendment** (owner, 2026-12-05, before the freeze): if the two groups
    overlap, or n < 3, the tercile split is not defined. The group sizes, the
    group medians and the gap are then reported as *not available*. Spearman
    rho is still reported if it is defined. It is undefined when either |s| or
    the KRE pct has no variation.
- **Statistics reported:**
  - group sizes;
  - the median KRE pct of each group;
  - the gap, median(top) - median(bottom), in percentile points;
  - Spearman rho between |s| and KRE pct over all usable decisions, using
    average ranks for ties.
- **Leave-outs.** Leave-one-decision-out runs n times. Leave-one-year-out
  runs once for each year present, which is 6 times for 2018-2023. Each run recomputes the terciles, the gap and rho on the
  remaining decisions. The 1,816-interval reference stays fixed, unlike in
  Mission I's F1.
- **Permutations.** 2,000 runs using `random.Random(20261205)`.
  - Each run shuffles the list of surprise values, with decisions in date
    order, across all usable decisions and without any year restriction (D3).
    It then recomputes the terciles and the gap.
  - Report the count of runs with a gap at least as large as the observed gap
    (one-sided, compared with a 1e-9 tolerance), and the rate, count/2000.
  - If the observed gap is not available, the permutations are not run and are
    reported as not available. Whether the groups overlap depends only on the
    set of |s| values, so a shuffle cannot change it.

## 7. Decision rule

The rule applies to the headline: the primary window with the raw surprise.

- **Support:** gap >= +10, rho > 0, a bottom-tercile median in [40, 60], and
  gap > 0 and rho > 0 in every leave-one-decision-out and leave-one-year-out
  run (D2).
- **Contradiction:** gap <= -10, rho < 0, and gap < 0 and rho < 0 in every
  leave-out run.
- **Otherwise:** inconclusive for the combined hypothesis.
- **Overlapping terciles** (D1 amendment): if the full-sample terciles overlap,
  the gap is not available, and H-A, H-B and the combined result are all
  inconclusive. A leave-out run without an available gap or a defined rho
  does not satisfy "every leave-out run".
- If the coverage condition of section 5 fails, the labels are "not
  classified". This takes precedence over all of the above.
- H-A and H-B are also reported separately. H-A covers the gap and rho
  conditions, including the leave-outs. H-B covers the bottom-tercile median
  being in [40, 60].

## 8. Sub-checks

Sub-checks are reported separately and never change the headline. The same
computation and the same mechanical labels apply to each of them:

1. the primary window with the orthogonalized surprise;
2. the inherited window with the raw surprise and with the orthogonalized
   surprise (the inherited window becomes the headline only under the
   fallback of section 4);
3. permutations for every cell above;
4. **Day of week.**
   - **What changes:** for each decision and each available window, the abs
     pct is recomputed against only those reference intervals whose ending
     close falls on the same weekday as the observation's ending close.
   - **Which close ends the observation:** in the primary window, the
     decision day. In the inherited window, the actual next session after the
     anchor, including holiday and weekend exceptions.
   - **What is reported per window:** reference counts per weekday; the median
     pct against the full reference; the median after weekday matching; and
     their difference in percentile points. Both medians are taken over the
     same decisions: every decision for which that window is available (64
     in the primary window, 65 in the inherited one). The two medians are
     also reported over the 2018-2023 decisions that have a raw surprise (48
     and 49).
   - **When it applies:** the check needs per-date KRE and reference returns.
     It is not applicable if only the published percentiles are available.
   - **Ending weekdays [v]:**
     - Primary window: Wed 60; Thu 3 (2018-11-08, 2020-11-05, 2024-11-07);
       Tue 1 (2020-03-03); 2020-03-15 missing.
     - Inherited window: Thu 59; Fri 4 (2018-11-09, 2020-11-06, 2024-11-08,
       2025-06-20); Wed 1 (2020-03-04); Mon 1 (2020-03-16).
     - The same lists without 2024-2025 (the study decisions): primary Wed
       45, Thu 2, Tue 1; inherited Thu 45, Fri 2, Wed 1, Mon 1.
   - **The 2025-06-18 decision:** it was a Wednesday. Its inherited window
     ended on Friday 2025-06-20, because 2025-06-19 (Juneteenth) was not a
     session.
   - **Limitation:** weekday matching does not match interval length. That
     window spans two calendar days, while most Friday-ending reference
     intervals span one.

## 9. Outputs

- `stats/IF1_FOMC_SURPRISE_KRE_SOURCE.md`: provenance and coverage.
- `stats/IF1_FOMC_SURPRISE_KRE_RESULTS.md`: the results table, a short
  research note, limitations, and verified-versus-assumed marks.
- `stats/IF1_FOMC_SURPRISE_KRE_RESULTS.csv`: one row per decision and window,
  with the identity, the decision date, the window, the KRE pct, the
  weekday-matched pct, the surprise rank and group, and the usable flag or
  missing reason. It contains no surprise values. All 65 decisions appear,
  and the 2024-2025 rows carry S1.
- `stats/IF1_FOMC_SURPRISE_KRE_CHART.svg`: one chart of surprise rank against
  KRE pct, with the tercile boundaries and the 40-60 band. It shows the
  headline window.
- Code lives in `scripts/if1_*.py` and tests in `tests/test_if1_*.py`. Only
  the standard library is used, plus the unchanged v1 modules.
