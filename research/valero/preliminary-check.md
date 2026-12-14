# Valero stage 2: the preliminary read against the retained documents

The design (`docs/superpowers/specs/2026-11-16-refiner-company-page-design.md` (private; not in the public repository),
section 3) was written from a web
reader that cut the 10-Q off before its MD&A, and the 10-K before Liquidity, Item 7A and the notes. This file compares
every preliminary figure and claim with the retained SEC copies.

Each extractor's own comparison is in `extraction-notes-<document>.md`. In short: **every preliminary figure that the
documents print agrees, except the items below.**

## A. Corrected or refined

1. **The per-barrel formula.**
   - The preliminary check wrote "10,730 ÷ (2,972 × 92) = 39.24", which drops the factor 1000. The owner corrected it
     to $/bbl = 1000 × margin_million / (throughput_thousand_bpd × days).
   - With that formula, exact agreement is still not guaranteed: throughput is printed to whole thousand barrels per
     day. The release gives the company's formula, the dollar amount divided by the period's throughput
     (`r3-p-per-barrel-note`, `r3-p-per-barrel-note-volumes`), but not its internal precision or rounding rules.
   - **59 published per-barrel figures** lie within the range the printed rounding allows
     (`cross_checks.within_rounding` in `facts.json`). Examples:
     - 9M 2025: the formula gives 11.81 against a printed 11.82 (`c-margin-per-bbl-9m-2025`,
       `r3-refining-margin-per-bbl-9m-2025`);
     - 2024: the formula gives 10.63 against a printed 10.62 (`c-margin-per-bbl-fy2024`, `r25-margin-per-bbl-fy2024`).
       The design's section 3.3 used the computed 10.63; the printed figure is 10.62.
   - **One printed figure lies outside that range:** D&A per barrel for 9M 2025, printed 2.53. D&A and throughput
     give 2.52 at most. It is recorded as a difference (`c-difference-da-per-bbl-9m-2025`). The company's per-barrel
     lines foot on their rounded values (`c-perbbl-foot-9m-2025`).
2. **The refinery count.**
   - The 10-K's table has 14 rows adding to 3,190,000 barrels per day (`k25-capacity-total-2025-12-31`). Corpus Christi
     is one row for two refineries, East and West (`k25-p-corpus-christi-note`). So the "15 refineries" of the 10-K
     and the January release hold.
   - **New:** the October 2026 releases say "14 petroleum refineries" and "approximately 3.0 million barrels per day"
     (`r3-text-refinery-count-2026-10-22`, `nr-refinery-count`). No document reconciles the two counts. *Reading
     (AI draft):* the change matches Benicia's end of refining.
3. **Region membership.** It is now settled from note (i) (`r3-p-region-membership-gulf-coast`,
   `r3-p-region-membership-other`), and it matches the expected list.
   - Corpus Christi East and West are listed separately.
   - Benicia is still named under West Coast, although its decommissioning sits in Corporate and Other from Q2 2026
     (`r3-p-region-benicia-corporate`).
4. **The $133 million incremental depreciation** belongs to the nine months of 2026, with no quarterly split
   (`q3-benicia-incr-depr-9m-2026`). For 2025 the 10-Q gives about 100 for Q3 (`q3-benicia-incr-depr-q3-2025`).
5. **"Total debt $8.6 billion"** is debt excluding finance lease obligations: 8,579 (`r3-debt-total-2026-09-30`).
   With finance leases of 2,422 the total is 11,001 (`r3-lease-total-2026-09-30`,
   `r3-debt-and-lease-total-2026-09-30`). The tile's label must say "excluding finance leases", as the sketch does.
6. **Shares of yields and feedstocks**, now computed records:
   - gasolines 46.8 percent, distillates 38.8 and other products 14.4 of total yields in Q3 2026
     (`c-yield-share-gas-q3-2026`, `c-yield-share-dist-q3-2026`, `c-yield-share-oth-q3-2026`);
   - heavy sour crude 19.6 percent of feedstocks (`c-heavy-sour-share-q3-2026`);
   - refining 93.4 percent of the three segments' operating income (`c-refining-share-segment-oi-q3-2026`).
7. **The Houston 8-K's dates.** The release's dateline is 30 Oct 2026 (`nr-p-dateline`). The Form 8-K's Date of
   Report is 29 Oct 2026, and it was filed on 30 Oct 2026 (`sources.md`).
   - The buyer is Valero Refining-Texas, L.P. The seller is a subsidiary of LyondellBasell Industries N.V.
   - The restart is what Valero "currently expects" (`nr-p-restart-plan`).
8. **The 10-Q's date.** It was filed on 2026-10-28, and its signature block reads 27 Oct 2026.

## B. New, from parts the preliminary read did not reach

1. **The company's own explanation of the margin jump** (10-Q MD&A).
   - Q3 drivers: distillate margins +5.5 billion, gasoline margins +2.3 billion, throughput −420 million
     (`q3-driver-ref-distillate-margin-chg-q3-2026`, `q3-driver-ref-gasoline-margin-chg-q3-2026`,
     `q3-driver-ref-throughput-impact-chg-q3-2026`).
   - Against the 6,999 change they leave a remainder of −381, an offset they do not account for
     (`c-margin-drivers-unexplained-q3-2026`).
   - The market context is in the company's words: geopolitical disruption, limited refining capacity, low
     inventories (`q3-p-overview-geopolitics-capacity`, `q3-p-outlook-inventories`).
2. **2025 drivers** (10-K MD&A). Product margins were up, while crude differentials (−1.1 billion) and other feedstock
   differentials (−600 million) were down (`k25-drv-ref-crude-diff-fy2025`, `k25-drv-ref-feedstock-diff-fy2025`).
3. **LIFO.** Replacement cost exceeded LIFO carrying amounts by 11.9 billion at 30 Sep 2026, against 2.6 billion at
   year-end (`q3-lifo-excess-2026-09-30`, `q3-lifo-excess-2025-12-31`).
4. **Item 7A.** There is no commodity sensitivity. The 10 percent tests on derivatives are "not material"
   (`k25-p-7a-commodity-sensitivity`).
5. **Working capital.** The 10-Q explains it line by line (`q3-p-wc-receivables-2026`, `q3-p-wc-payables-2026`).
6. **The 2026 capital outlook moved** from 1,700 attributable in February (`k25-ci-attributable-fy2026-outlook`) to
   "approximately $2.0 billion" in October, including 250 for Port Arthur (`q3-p-capital-investments-outlook-2026`).
7. **Buybacks.** The share counts agree: 9,056,938 in Q3 (`q3-shares-purchased-q3-2026`). The 10.0 billion
   authorization of 2026-10-27 is a subsequent event (`q3-authorization-new-2026-10-27`).
8. **Debt-to-capitalization, net of cash:** 4 percent at 30 Sep 2026 against 18 percent at 31 Dec 2025
   (`r3-text-debt-to-cap-net-of-cash-2026-09-30`, `r25-debt-to-cap-net-of-cash-2025-12-31`).

## C. Still open after reading every retained document

- What "Brent" means against "Dated Brent" (`r3-ref-brent-less-dated-brent-q3-2026`).
- How the "RVO adjusted" references apply the RVO cost (`r3-p-rvo-adjusted-label`).
- The payout ratio's exact definition. Only its sentence exists (`r3-p-payout-ratio`).
- The remainder of −381 against the Q3 margin drivers, and any 2026 crude differential effect.
- Gaps in `gaps.md`.
