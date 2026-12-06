# IF1 - Monetary policy surprise source record

This record describes the input file of the IF1 follow-up (protocol `if1-v1`,
`stats/IF1_FOMC_SURPRISE_KRE_PROTOCOL.md`). It was written before any surprise
value was joined to a KRE response. It holds no surprise value and nothing
derived from one in basis points.

Marks: [v] checked against the downloaded file or the source page on
2026-12-06.

## Source

- Publisher: Federal Reserve Bank of San Francisco (FRBSF), "Monetary Policy
  Surprises". [v]
- Page: `https://www.frbsf.org/research-and-insights/data-and-indicators/monetary-policy-surprises/` [v]
- File: `https://www.frbsf.org/wp-content/uploads/monetary-policy-surprises-data.xlsx?2026-12-04`.
  This is the page's "Download Data" link, labelled "Monetary Policy
  Surprises" (Excel, 295 kb). [v]
- The page also offers "Download Chart Data (CSV, 2 KB)" for its chart of
  the past 12 years. That CSV is not used here.
- **Credit.** Monetary policy surprise data from the Federal Reserve Bank of
  San Francisco. The series is the FRBSF update of Bauer, Michael D., and
  Eric T. Swanson (2023), "A Reassessment of Monetary Policy Surprises and
  High-Frequency Identification", *NBER Macroeconomics Annual*
  (`https://www.journals.uchicago.edu/doi/10.1086/723574`).

## Download

- **Download.** The project owner downloaded the file manually from the
  page. Its creation and modification time is 2026-12-05T23:55:56Z, which is
  2026-12-06 at 01:55 Israel time. [v]
- **Download URL.** The Windows download record of the file gives exactly the
  file URL above. [v]
- **Size and hash.** 301,655 bytes, SHA-256
  `708606624de050cdaf6fd850a320b38d45099ab7c2398e01ba12dcece5743668`. [v]
- **Where it is kept.** The file is kept locally at
  `g_state_cache/sffed/monetary-policy-surprises-data.xlsx`. That folder is
  gitignored, and the file is not committed.
  - No surprise value appears in any committed file, and neither does
    anything derived from one in basis points (such as a tercile boundary).
  - Tables and the chart show each decision's surprise rank and group only.

## Terms of use

The FRBSF Site Policies (`https://www.frbsf.org/site-policies`) cover this
under "Appropriate Use". [v]

- Reproduction "may be made without limitation as to number", "provided
  however" that "it is not distributed for the purpose of private gain" and
  that "it is appropriately credited to the Federal Reserve Bank of San
  Francisco".
- For material copyrighted by others, "permission to use such copyrighted
  materials must be obtained from the copyright owner".
- The workbook's Description says its intraday responses are calculated from
  Tickdata.com data. This follow-up commits none of the file's data. It
  publishes only ranks, groups and KRE percentiles, with the credit above.

## Workbook structure

The workbook does not use the 1904 date system. [v] It has five sheets:

| Sheet | Rows below the header |
|---|---|
| `Description` | 67 |
| `FOMC (update 2023)` | 361 |
| `Monthly (update 2023)` | 431 |
| `FOMC (original)` | 323 |
| `Monthly (original)` | 566 |

**Sheet used: `FOMC (update 2023)`.** [v]

- The exact header row:
  `Date`, `Time`, `Unscheduled`, `FF1`, `FF2`, `ED1`, `ED2`, `ED3`, `ED4`,
  `SP500`, `SP500 emini`, `TNOTE02`, `TNOTE05`, `TNOTE10`, `TBOND`, `MPS`,
  `MPS_ORTH`, `NFP_SURP`, `NFP_12M`, `SP500_3M`, `SLOPE_3M`, `BCOM_3M`,
  `TR_SKEW`.
- The columns used: `Date` (the decision date), `MPS` (the raw surprise, which
  is the headline) and `MPS_ORTH` (the orthogonalized surprise, a
  sub-check). [v]
- `FOMC (original)` ends at 2019-12-11 and is not used.

What the workbook's `Description` sheet states [v]:

- The "(update 2023)" sheets contain updated data "using data up to December
  2023". The last change-log entry reads "10/11/2024 update with data from
  2020 to 2023".
- `MPS` is the "first principal component of the changes in ED1-ED4, scaled
  so that the impact on ED4 is unity".
- `MPS_ORTH` is computed "as the residuals from regressing MPS on the six
  macro and financial variables".
- Observations from March to December 2020 are left out of that regression,
  so `MPS_ORTH` is set to "NA" there. The workbook recommends using `MPS`
  instead for them.
- The contracts are Eurodollar futures until the end of 2022 and SOFR futures
  from January 2023.

## Date coverage of the sheet used

- **Rows.** 361 dated rows, from 1988-02-04 to 2023-12-13. No row has an
  empty or unreadable date. [v]
- **Rows per year, 2018-2025:**

  | Year | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
  |---|---|---|---|---|---|---|---|---|
  | Rows | 8 | 9 | 13 | 8 | 8 | 8 | 0 | 0 |

- **Duplicate dates.** Seven dates have two rows each: 1988-08-09,
  1989-02-24, 1991-02-01, 1991-04-30, 1991-09-13, 1991-11-06 and 1991-12-20.
  - The Description explains that before 1992 there can be two announcements
    on one day.
  - None is a decision date of this study. Following protocol section 5, they
    are dropped and counted, and never resolved to one row. [v]
  - After their 14 rows are dropped, the sheet loads 347 unique dates. [v]

## Matching to the 65 Mission I decisions

Matching is on the exact decision date in each identity, with no tolerance
(protocol section 5). [v]

| Measure | Row present | Usable | S1 (no row) | S2 (empty or not numeric) |
|---|---|---|---|---|
| `MPS` (raw) | 49 | 49 | 16 | 0 |
| `MPS_ORTH` (orthogonalized) | 49 | 41 | 16 | 8 |

- **S1, both measures.** These are the 16 decisions of 2024-2025, which are
  outside the source's coverage and therefore outside the study period
  (coverage amendment, protocol section 5):
  - 2024-01-31, 2024-03-20, 2024-05-01, 2024-06-12, 2024-07-31, 2024-09-18,
    2024-11-07, 2024-12-18;
  - 2025-01-29, 2025-03-19, 2025-05-07, 2025-06-18, 2025-07-30, 2025-09-17,
    2025-10-29, 2025-12-10.
- **S2, `MPS_ORTH` only.** These 8 decisions carry the source's "NA" by
  design (March-December 2020): 2020-03-03, 2020-03-15, 2020-04-29,
  2020-06-10, 2020-07-29, 2020-09-16, 2020-11-05 and 2020-12-16.

### Usable observations by window, 2018-2023

| Window | `MPS` usable | `MPS_ORTH` usable | Years present | Classification possible (at least 46 and every year 2018-2023) |
|---|---|---|---|---|
| Primary (previous close to decision-day close) | 48 | 41 | 2018-2023 | `MPS` yes; `MPS_ORTH` no |
| Inherited (Mission I, anchor close to next close) | 49 | 41 | 2018-2023 | `MPS` yes; `MPS_ORTH` no |

- **2020-03-15.** The decision was announced on a Sunday. The source lists it
  at 5:00pm with `Unscheduled` = 1.
  - It is P1 in the primary window, because there is no session that day. It
    is usable in the inherited window.
  - As protocol section 5 states, its absence from the primary window may
    affect the test, and the direction of that effect is unknown.
- **Unscheduled decisions.** Two of the 65 are unscheduled: 2020-03-03 and
  2020-03-15. [v]
- **Price data.** These counts assume no P2 (missing price). The verification
  gate checks the price inputs.

### Announcements in the source that are outside the frame

The source lists five announcements in 2018-2025 that are not among Mission
I's 65 decisions: 2019-10-11, 2020-03-19, 2020-03-23, 2020-03-31 and
2020-08-27. All five have `Unscheduled` = 1. [v]

- The decision frame stays Mission I's, so they are not used.
- Their absence may affect the comparison, and the direction of that effect
  is unknown.

## Headline window

The headline window is set by the verification gate (protocol section 4).
The gate runs after this record and the protocol are frozen, and before any
join. Its outcome and the window it fixes are appended below in a separate
commit.

## Verification gate outcome

The gate was run on 2026-12-06, after the freeze commit and before any
surprise value was joined to a KRE response. It used the unchanged
`v1-archive` modules (`i1_candidate_universe`, `i2a_response_substrate`,
`i2b_memp_primary`) on `g_state_cache/g3_price_cache.db`.

Commands:

- `IF1_LIVE=1 python -m unittest tests.test_if1_fomc_surprise_kre.TestLive -v`:
  1 test, OK.
- `python -m scripts.if1_fomc_surprise_kre --gate`: PASSED.

| Check | Result | Detail |
|---|---|---|
| Cache SHA-256 | OK | `a5bb09f87fa6566588baa6638119ce7b0b349d02143c72415b49d426b14c2754` |
| Session pins | OK | 2,385 joint sessions, 2,011 in 2018-2025 |
| FOMC 1d reference | OK | N = 1,816; per year 227/228/226/228/227/226/228/226 (2018-2025); 927 blocks |
| I2B reproduction | OK | All 65 published FOMC/1d/raw_return rows (response, abs pct, signed pct) at six decimals; MEMP 0.674559; signed-percentile median 0.339207 |

**Window fixed before the join.** Every check passed. Under protocol
section 4, this fixes the following:

- **Headline:** the primary window, from the previous joint session's close
  to the decision-day close, with the raw surprise `MPS`.
- **Sub-check:** the inherited window (Mission I FOMC/1d, anchor close to
  the next close), with `MPS` and with `MPS_ORTH`.
- **Sub-check:** the primary window with `MPS_ORTH`.
- **Day of week:** applies to both windows, because per-date KRE and
  reference returns are available.
- **Counts:** the headline has 48 usable decisions in 2018-2023 and the
  inherited window has 49. 2020-03-15 is P1 in the primary window. No P2 is
  expected, because the cache has no null close and every one of the 64
  session decision dates has a previous session.
