# IF1 - FOMC surprise size and KRE moves: results

Protocol `if1-v1`, frozen in `stats/IF1_FOMC_SURPRISE_KRE_PROTOCOL.md`. Verification gate: passed.

The study is descriptive. The permutation rate is a comparison check only.

The headline is the primary window with the raw surprise.

Primary window: from the close of the previous session to the close of the decision day; it also contains the decision day's trading hours before the announcement.
Inherited window (Mission I): from the anchor close to the next session's close; for 64 of the 65 decisions it starts after the announcement, so it measures the trading day after the announcement (only for 2020-03-15 does it contain the announcement).

## Results table

Statistics (KRE percentiles in percentile points):

| window | measure | role | n | years | n bottom | n top | median bottom | median top | gap | rho | permutations | rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary | raw | headline | 48 | 2018, 2019, 2020, 2021, 2022, 2023 | 16 | 16 | 43.72 | 75.19 | +31.47 | 0.207 | 106 / 2000 | 0.0530 |
| primary | orth | sub-check | 41 | 2018, 2019, 2020, 2021, 2022, 2023 | 13 | 13 | 30.01 | 75.61 | +45.59 | 0.385 | 11 / 2000 | 0.0055 |
| inherited | raw | sub-check | 49 | 2018, 2019, 2020, 2021, 2022, 2023 | 16 | 16 | 81.61 | 74.78 | -6.83 | 0.006 | 1380 / 2000 | 0.6900 |
| inherited | orth | sub-check | 41 | 2018, 2019, 2020, 2021, 2022, 2023 | 13 | 13 | 66.35 | 75.22 | +8.87 | -0.025 | 597 / 2000 | 0.2985 |

Labels under the pre-set thresholds:

| window | measure | coverage | H-A | H-B | combined |
|---|---|---|---|---|---|
| primary | raw | ok | support | inside | support |
| primary | orth | not met | not classified (descriptive only) | not classified (descriptive only) | not classified (descriptive only) |
| inherited | raw | ok | inconclusive | outside | inconclusive |
| inherited | orth | not met | not classified (descriptive only) | not classified (descriptive only) | not classified (descriptive only) |

Leave-outs (each run recomputes the terciles, the gap and rho):

| window | measure | leave-one-decision-out | leave-one-year-out | gap range | rho range |
|---|---|---|---|---|---|
| primary | raw | 48 runs, 48 with gap > 0 and rho > 0 | 6 runs, 6 with gap > 0 and rho > 0 | +21.70 to +38.88 | 0.115 to 0.411 |
| primary | orth | 41 runs, 41 with gap > 0 and rho > 0 | 6 runs, 6 with gap > 0 and rho > 0 | +30.18 to +55.78 | 0.268 to 0.466 |
| inherited | raw | 49 runs, 0 with gap > 0 and rho > 0 | 6 runs, 1 with gap > 0 and rho > 0 | -27.92 to +2.86 | -0.095 to 0.105 |
| inherited | orth | 41 runs, 6 with gap > 0 and rho > 0 | 6 runs, 2 with gap > 0 and rho > 0 | -19.33 to +10.96 | -0.157 to 0.047 |

Leave-one-year-out detail for the headline (primary window, raw surprise):

| dropped year | n | gap | rho |
|---|---|---|---|
| 2018 | 40 | +24.01 | 0.154 |
| 2019 | 40 | +35.08 | 0.193 |
| 2020 | 40 | +28.41 | 0.411 |
| 2021 | 40 | +24.89 | 0.214 |
| 2022 | 40 | +29.63 | 0.160 |
| 2023 | 40 | +21.70 | 0.115 |

## Matching and missing data

- primary window, raw surprise: 49 of 65 rows present, 48 usable; missing: 2020-03-15 (P1), 2024-01-31 (S1; outside the study period), 2024-03-20 (S1; outside the study period), 2024-05-01 (S1; outside the study period), 2024-06-12 (S1; outside the study period), 2024-07-31 (S1; outside the study period), 2024-09-18 (S1; outside the study period), 2024-11-07 (S1; outside the study period), 2024-12-18 (S1; outside the study period), 2025-01-29 (S1; outside the study period), 2025-03-19 (S1; outside the study period), 2025-05-07 (S1; outside the study period), 2025-06-18 (S1; outside the study period), 2025-07-30 (S1; outside the study period), 2025-09-17 (S1; outside the study period), 2025-10-29 (S1; outside the study period), 2025-12-10 (S1; outside the study period).
- primary window, orth surprise: 49 of 65 rows present, 41 usable; missing: 2020-03-03 (S2), 2020-03-15 (P1; S2), 2020-04-29 (S2), 2020-06-10 (S2), 2020-07-29 (S2), 2020-09-16 (S2), 2020-11-05 (S2), 2020-12-16 (S2), 2024-01-31 (S1; outside the study period), 2024-03-20 (S1; outside the study period), 2024-05-01 (S1; outside the study period), 2024-06-12 (S1; outside the study period), 2024-07-31 (S1; outside the study period), 2024-09-18 (S1; outside the study period), 2024-11-07 (S1; outside the study period), 2024-12-18 (S1; outside the study period), 2025-01-29 (S1; outside the study period), 2025-03-19 (S1; outside the study period), 2025-05-07 (S1; outside the study period), 2025-06-18 (S1; outside the study period), 2025-07-30 (S1; outside the study period), 2025-09-17 (S1; outside the study period), 2025-10-29 (S1; outside the study period), 2025-12-10 (S1; outside the study period).
- inherited window, raw surprise: 49 of 65 rows present, 49 usable; missing: 2024-01-31 (S1; outside the study period), 2024-03-20 (S1; outside the study period), 2024-05-01 (S1; outside the study period), 2024-06-12 (S1; outside the study period), 2024-07-31 (S1; outside the study period), 2024-09-18 (S1; outside the study period), 2024-11-07 (S1; outside the study period), 2024-12-18 (S1; outside the study period), 2025-01-29 (S1; outside the study period), 2025-03-19 (S1; outside the study period), 2025-05-07 (S1; outside the study period), 2025-06-18 (S1; outside the study period), 2025-07-30 (S1; outside the study period), 2025-09-17 (S1; outside the study period), 2025-10-29 (S1; outside the study period), 2025-12-10 (S1; outside the study period).
- inherited window, orth surprise: 49 of 65 rows present, 41 usable; missing: 2020-03-03 (S2), 2020-03-15 (S2), 2020-04-29 (S2), 2020-06-10 (S2), 2020-07-29 (S2), 2020-09-16 (S2), 2020-11-05 (S2), 2020-12-16 (S2), 2024-01-31 (S1; outside the study period), 2024-03-20 (S1; outside the study period), 2024-05-01 (S1; outside the study period), 2024-06-12 (S1; outside the study period), 2024-07-31 (S1; outside the study period), 2024-09-18 (S1; outside the study period), 2024-11-07 (S1; outside the study period), 2024-12-18 (S1; outside the study period), 2025-01-29 (S1; outside the study period), 2025-03-19 (S1; outside the study period), 2025-05-07 (S1; outside the study period), 2025-06-18 (S1; outside the study period), 2025-07-30 (S1; outside the study period), 2025-09-17 (S1; outside the study period), 2025-10-29 (S1; outside the study period), 2025-12-10 (S1; outside the study period).

The 16 decisions of 2024-2025 are outside the study period. Codes per window and measure:

- 2024-01-31: primary raw S1, primary orth S1, inherited raw S1, inherited orth S1
- 2024-03-20: primary raw S1, primary orth S1, inherited raw S1, inherited orth S1
- 2024-05-01: primary raw S1, primary orth S1, inherited raw S1, inherited orth S1
- 2024-06-12: primary raw S1, primary orth S1, inherited raw S1, inherited orth S1
- 2024-07-31: primary raw S1, primary orth S1, inherited raw S1, inherited orth S1
- 2024-09-18: primary raw S1, primary orth S1, inherited raw S1, inherited orth S1
- 2024-11-07: primary raw S1, primary orth S1, inherited raw S1, inherited orth S1
- 2024-12-18: primary raw S1, primary orth S1, inherited raw S1, inherited orth S1
- 2025-01-29: primary raw S1, primary orth S1, inherited raw S1, inherited orth S1
- 2025-03-19: primary raw S1, primary orth S1, inherited raw S1, inherited orth S1
- 2025-05-07: primary raw S1, primary orth S1, inherited raw S1, inherited orth S1
- 2025-06-18: primary raw S1, primary orth S1, inherited raw S1, inherited orth S1
- 2025-07-30: primary raw S1, primary orth S1, inherited raw S1, inherited orth S1
- 2025-09-17: primary raw S1, primary orth S1, inherited raw S1, inherited orth S1
- 2025-10-29: primary raw S1, primary orth S1, inherited raw S1, inherited orth S1
- 2025-12-10: primary raw S1, primary orth S1, inherited raw S1, inherited orth S1

Duplicate dates outside the decision dates, dropped: 7.

Five announcements in the source in 2018-2025 are not among the 65 decisions and are not used; all five are flagged unscheduled: 2019-10-11, 2020-03-19, 2020-03-23, 2020-03-31 and 2020-08-27.

2020-03-15 has no session (P1) and is missing from the primary window; its absence may affect the test of the hypothesis, and the direction of that effect is unknown.

The four 2020 announcements outside the decision frame (2020-03-19, 2020-03-23, 2020-03-31 and 2020-08-27) are not used; their absence may affect the test of the hypothesis, and the direction of that effect is unknown.

2020-03-03 and 2020-03-15 are unscheduled 2020 decisions without an orthogonalized value (S2); their absence may affect the test of the hypothesis, and the direction of that effect is unknown.

## Day of week

Primary window:

Reference intervals by ending weekday: Monday 372, Tuesday 412, Wednesday 350, Thursday 341, Friday 341.

| rows | n | median (full reference) | median (same weekday) | difference |
|---|---|---|---|---|
| all decisions | 64 | 61.18 | 63.86 | +2.68 |
| 2018-2023 with a raw surprise | 48 | 59.42 | 61.43 | +2.01 |

Most common ending weekday: Wednesday. Decisions ending on another weekday: 2018-11-08 ends 2018-11-08 (Thursday); 2020-03-03 ends 2020-03-03 (Tuesday); 2020-11-05 ends 2020-11-05 (Thursday); 2024-11-07 ends 2024-11-07 (Thursday).

Inherited window:

Reference intervals by ending weekday: Monday 372, Tuesday 412, Wednesday 350, Thursday 341, Friday 341.

| rows | n | median (full reference) | median (same weekday) | difference |
|---|---|---|---|---|
| all decisions | 65 | 67.46 | 67.74 | +0.29 |
| 2018-2023 with a raw surprise | 49 | 69.60 | 69.21 | -0.40 |

Most common ending weekday: Thursday. Decisions ending on another weekday: 2018-11-08 ends 2018-11-09 (Friday); 2020-03-03 ends 2020-03-04 (Wednesday); 2020-03-15 ends 2020-03-16 (Monday); 2020-11-05 ends 2020-11-06 (Friday); 2024-11-07 ends 2024-11-08 (Friday); 2025-06-18 ends 2025-06-20 (Friday).

Decisions whose decision date is not a Wednesday:

- 2018-11-08 (Thursday): primary window ending 2018-11-08, inherited window ending 2018-11-09
- 2020-03-03 (Tuesday): primary window ending 2020-03-03, inherited window ending 2020-03-04
- 2020-03-15 (Sunday): primary window not available (P1), inherited window ending 2020-03-16
- 2020-11-05 (Thursday): primary window ending 2020-11-05, inherited window ending 2020-11-06
- 2024-11-07 (Thursday): primary window ending 2024-11-07, inherited window ending 2024-11-08

The 2025-06-18 decision was a Wednesday. Its inherited window ended on Friday 2025-06-20, because 2025-06-19 (Juneteenth) was not a session.

The day-of-week check reports medians only; it carries no label and never changes the headline.

Weekday matching does not match interval length: the 2025-06-18 inherited window spans two calendar days, while most Friday-ending reference intervals span one.

## Research note

Headline (primary window, raw surprise, n = 48): the median KRE percentile is 43.72 in the small-surprise tercile (n = 16) and 75.19 in the large-surprise tercile (n = 16), a gap of +31.47 percentile points. Spearman rho between the absolute surprise and the KRE percentile is 0.207. 54 of 54 leave-out runs keep both a positive gap and a positive rho. In 106 of 2,000 shuffles the gap was at least as large as observed (rate 0.0530). Labels under the pre-set thresholds: H-A support, H-B inside, combined support.

Sub-check (primary window, orth surprise, n = 41): 41 usable observations, below the 46 the protocol requires, so it is reported descriptively and not classified. The source sets the orthogonalized surprise to NA for March-December 2020 by design.

Sub-check (inherited window, the trading day after the announcement, raw surprise, n = 49): gap -6.83, rho 0.006, permutation rate 0.6900; H-A inconclusive, H-B outside, combined inconclusive.

Sub-check (inherited window, the trading day after the announcement, orth surprise, n = 41): 41 usable observations, below the 46 the protocol requires, so it is reported descriptively and not classified. The source sets the orthogonalized surprise to NA for March-December 2020 by design.

The labels describe co-movement in this sample under thresholds fixed before the join; they make no causal or trading claim.

## Limitations

- 2020-03-15 is missing from the primary window (P1).
- The reference was built around the inherited window. It excludes starts e-1, e and e+1, so it holds the interval ending at the session before each decision. That interval shares one endpoint close with the primary window but no return day.
- The reference holds 2018-2025 ordinary days, while the study decisions are 2018-2023.
- The primary window also contains the decision day's trading hours before the announcement, while the surprise is a 30-minute intraday measure.
- The orthogonalized surprise has partial coverage.
- The coverage rule was amended before the freeze, after the workbook's sheet names, headers and date coverage were seen and before any surprise value was seen: the source ends in December 2023, so the study period became 2018-2023 with at least 46 usable observations (60/65 of 49, rounded up) and every year 2018-2023, replacing at least 60 and every year 2018-2025. Under the original rule every cell would be not classified.
- The sample is small (n in the 40s).
- The source switched from Eurodollar to SOFR futures in January 2023.
- This is a post-outcome follow-up: the Mission I KRE results were seen before the protocol was written, but no surprise value was.
- Weekday matching does not match interval length.

## Verified vs assumed

- [v] The source SHA-256 matched before the run: `708606624de050cdaf6fd850a320b38d45099ab7c2398e01ba12dcece5743668`.
- [v] The cache SHA-256: `a5bb09f87fa6566588baa6638119ce7b0b349d02143c72415b49d426b14c2754`.
- [v] Gate check `cache_sha256`: passed (a5bb09f87fa6566588baa6638119ce7b0b349d02143c72415b49d426b14c2754).
- [v] Gate check `pins_2385_2011`: passed (2385 joint, 2011 era).
- [v] Gate check `fomc_1d_reference`: passed (N=1816, per_year={2018: 227, 2019: 228, 2020: 226, 2021: 228, 2022: 227, 2023: 226, 2024: 228, 2025: 226}, blocks=927).
- [v] Gate check `i2b_reproduction`: passed (65 rows, MEMP and signed median reproduced).
- [v] The matching counts come from the same run.
- [ ] The split of 10 minutes before and 20 minutes after the announcement (from Bauer and Swanson 2023; the page does not state it).
- [ ] The SF Fed's construction of MPS and MPS_ORTH as described in the workbook.
- [ ] The Yahoo adjusted closes in the cache.

## Reproduction

Command: `python -E -s -m scripts.if1_fomc_surprise_kre --emit --surprises <local path to monetary-policy-surprises-data.xlsx>`

- Expected source SHA-256: `708606624de050cdaf6fd850a320b38d45099ab7c2398e01ba12dcece5743668`.
- File URL: https://www.frbsf.org/wp-content/uploads/monetary-policy-surprises-data.xlsx?2026-12-04
- The workbook is not in the repository (D4).
- Seed 20261205 and 2,000 permutations; this file was written by Python 3.12.8.
- CSV columns: identity, decision_date, window, kre_pct, kre_pct_weekday, surprise_rank_raw, group_raw, surprise_rank_orth, group_orth, status.
- `status` is `usable` when the decision is usable in both the raw and the orthogonalized cell of its window. Otherwise it lists the codes joined by `;`: the window code (P1 no session, P2 missing price), S1 (no source row), then `raw:S2` and `orth:S2` (empty source value), then OUT (a source value exists but the year is outside 2018-2023).
- The headline set is the rows of the headline window with a non-empty surprise_rank_raw; status reads usable only when both measures are usable.
- kre_pct is rounded to 6 decimals. The full-reference percentiles lie on the grid 100*j/3632 (j an integer), and some permutation shuffles tie exactly with the observed gap, so a recomputation from the CSV should first snap each kre_pct to that grid: j = round(kre_pct x 36.32), pct = j / 36.32.
- Permutation counts from the CSV, one cell (window and measure) at a time: take the rows of the window with a non-empty surprise rank for the measure and sort them by decision_date, oldest first. Put their surprise ranks, in that date order, into one list, and create a new `random.Random(20261205)` for the cell (Python's `random` module). Then call the generator's `shuffle` on that same list 2,000 times. `shuffle` works in place, so each shuffle starts from the order the previous one left; the list is never reset to date order or copied. After each shuffle, give the i-th rank to the i-th date, form the terciles (k = n // 3; a tie at a boundary joins the group) and take the gap: the median snapped kre_pct of the top tercile minus that of the bottom tercile. A shuffle counts when its gap is at least the observed gap minus 1e-9; the observed gap is the same calculation on the ranks in date order. These steps reproduce the exact counts with the fixed seed. Copying the date-ordered list afresh before each shuffle, or sharing one generator across the cells, gives other counts. Shuffling the ranks gives the same groups as shuffling the absolute surprises: `shuffle` moves positions without reading the values, and the ranks keep the order and the ties of the absolute surprises.

Provenance: the code was reviewed before the first emit, which ran at commit e44ede1. Two later commits changed code after the outputs had been seen. Neither changed a number, label, rank, group or CSV value of this run:

- Commit 3152363 changed the chart only. It moved the 40-60 band label into the legend, because the label overlapped a data point. On the next emit this file and the CSV were byte-identical.
- Commit 1bb4ea6 added the window definitions, the coverage-amendment limitation, every missing-data reason per date, a corrected sentence on the announcements outside the decision frame and other wording; its renderer changes compose wording only. It also changed the computation code in two places. First, the run stops if a primary-window return is not on adjusted prices. A check of this kind can only stop a run; this emit completed, so every primary-window return was already on adjusted prices and no input changed. Second, on the fallback path, each published six-decimal percentile is snapped to the grid 100*j/3632 before use. The fallback path runs only when the verification gate fails; this emit passed the gate (see Verified vs assumed), so the inherited percentiles were recomputed from the reference intervals and the snap did not run. On the next emit the CSV and the chart were byte-identical, and no number in this file was removed or changed; the numbers added belong to the new wording.
- A later documentation commit rewrote this paragraph and the reproduction notes above, and added the Python version. The CSV, the chart and every number in this file are unchanged.
