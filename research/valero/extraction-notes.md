# Valero stage 2: how the records were made

## Who did what

- **Extraction (2026-11-16).** Four subagents extracted the five documents in parallel, each into its own fragment,
  and each ran `tools/check_facts.py --fragment` until it printed OK:
  - the Q3 2026 release;
  - the 10-Q;
  - the 10-K;
  - the full-year 2025 release together with the Houston release.

  Each wrote notes on definitions, settled items, its comparison with the design's preliminary figures, and
  surprises: `extraction-notes-release-2026q3.md`, `extraction-notes-10q-2026q3.md`, `extraction-notes-10k-2025.md`
  and `extraction-notes-release-2025q4.md` (which also covers the Houston release).
- **Table rows were pulled by script** from the page texts (`tools/source_text.py`). Every quote is a verbatim run of
  its page, and the checker confirms each one on its page.
- **The lead assistant** merged the fragments and wrote every computed record and cross-check. It reviewed the
  matches between documents, read the reconciliation pages itself and wrote the explanatory drafts.

## Rules applied at the merge

- **`non_gaap`, one rule for both releases.** Inside reconciliation tables, the GAAP lines and the adjustment amounts
  (operating income, D&A, operating expenses, LIFO, impairment, retention costs, working capital, capital expenditures
  and the like) carry no `non_gaap` flag. Only the company-defined results carry it: margins, adjusted measures and
  capital investments attributable to Valero, also per unit, as a change or as a ratio. 570 records were normalised
  this way; the extractors had flagged the reconciliation rows differently. (Until 2026-11-17 this rule read
  "per-unit statistics"; see below.)
  - **Checked since 2026-11-16 (the owner's review):** every pair of records stating the same figure must agree on
    `non_gaap`. That corrected 46 flags: the rebuilt refining margin (`c-bridge-a-margin-*`) and adjusted operating
    cash flow (`c-adj-ocf-*`) are non-GAAP; Bridge A's second step (`c-bridge-a-oi-*`) and the regional sum
    (`c-oi-regions-*`) give GAAP refining operating income; plain capital investments, the reconciliation's starting
    line, and the West Coast operating loss rows carry no flag.
  - **Closed 2026-11-17 by the documents' definitions (the owner's update 1).** A record carries the flag if and only
    if its metric names a measure the documents list as non-GAAP, also per unit, as a change or as a ratio
    (`NON_GAAP_MEASURES` in `tools/check_facts.py`, which checks it). The lists, at their printed pages: each release's
    "Use of Non-GAAP Financial Information" (Q3 2026 release pages 4-5, full-year 2025 release page 5) and note (h)
    (Table Pages 17-20); the 10-Q's section on non-GAAP financial measures (page 39) and note (d) (pages 56-59); the
    10-K's (page 42) and note (f) (pages 53-56); and the 10-Q's and 10-K's "Capital Investments Attributable to Valero".
    The note of 2026-11-16 counted 53 rows against the rule. Run on every record, the rule finds 131: 130 flags
    removed, 1 added, no other field changed.
    - **Adjustment amounts, 28 rows, no flag.** Employee retention and separation costs
      (`q3-recon-ref-retention-separation-*`, `q3-recon-opex-retention-adjustment-*`, `r3-note-adj-opex-retention-*`),
      the LIFO liquidation adjustment (`q3-recon-lifo-liquidation-adjustment-*`) and the second-generation biofuel tax
      credit (`r25-rc-biofuel-*`, `r25-rc-eps-biofuel-*`). Each is an adjustment line of a reconciliation to a listed
      measure (10-Q note (d); release Table Page 4) or of note (h)'s calculation of adjusted Refining operating
      expenses. The lists name the result, not its adjustments.
    - **DGD's operating cash flow data, 16 rows, no flag** (Q3 2026 release, note (h), Table Page 20): "Net cash
      provided by (used in) operating activities" (`r3-dgd-ocf-q3-*`, `r3-dgd-ocf-9m-*`), "Exclude: Changes in current
      assets and current liabilities" (`r3-dgd-ocf-working-capital-*`), "Other joint venture member's ownership
      interest" (`r3-dgd-partner-share-*`) and the other member's share it gives (`r3-dgd-ocf-partner-note-*`). Note
      (h) names that share among the items that adjusted net cash provided by operating activities excludes, and the
      reconciliation's own line for it carries no flag (`r3-ocf-dgd-partner-*`). DGD's "Adjusted net cash provided by
      (used in) operating activities" (`r3-dgd-adjusted-ocf-*`) keeps the flag: the listed measure's name and
      definition, applied to DGD.
    - **Segment notes, 22 rows, no flag.** Total assets for reportable segments, corporate assets, eliminations, total
      consolidated assets and expenditures for long-lived assets (`q3-assets-*`, `q3-lived-expenditures-*`: 10-Q
      Note 10, page 25; `k25-segnote-total-assets-*`: 10-K Note 17, page 130). No list names them.
    - **Operating statistics, 56 rows, no flag** (full-year 2025 release, Table Pages 8-12). "Renewable Diesel
      operating income (loss) (from Table Page 5)" (`r25-rd-opinc-opstat-*`) repeats the reconciliation's GAAP line.
      The rest are per-unit amounts of a GAAP figure: depreciation and amortization, operating expenses without
      adjustment and Renewable Diesel operating income (loss), per barrel or per gallon (`r25-da-per-bbl-*`,
      `r25-opex-per-bbl-gc-*`, `r25-opex-per-bbl-mc-*`, `r25-opex-per-bbl-na-*`, `r25-rd-da-per-gal-*`,
      `r25-rd-opex-per-gal-*`, `r25-rd-opinc-per-gal-*`, `r25-eth-da-per-gal-*`, `r25-eth-opex-per-gal-*`). The Q3
      2026 release's same rows already carried no flag.
      - Note (k) of both releases begins "We use certain operating statistics", says "Different companies may
        calculate them in different ways" and gives the per-unit formula. Note (h)'s list of non-GAAP measures does
        not name per-unit amounts. The heading "Operating statistics (h) (k)" cites both notes over a block that
        also holds a GAAP line and the daily volumes.
      - This replaces the merge rule's "per-unit statistics": only the per-unit amount of a listed measure (margin,
        adjusted operating income, adjusted operating expenses) carries the flag.
    - **Not in any list, 8 rows, no flag.** Dividends per common share (`r25-dividends-per-share-*`, Table Page 16,
      printed after the result line of the capital investments reconciliation); expected capital investments
      (`r25-capinv-expected-fy2026-outlook`), the starting line of "Reconciliation of expected capital investments to
      expected capital investments attributable to Valero" on the same page; the U.S. federal statutory income tax
      rate of the 10-K's tax note (`k25-tax-federal-statutory-fy2025`); and the debt to capitalization ratio, net of
      cash and cash equivalents (`r3-text-debt-to-cap-net-of-cash-2026-09-30`,
      `r25-debt-to-cap-net-of-cash-2025-12-31`), printed in each release's "Liquidity and Financial Position". No
      list, note or reconciliation heading names the debt ratio.
      - Basis (2026-11-18): the Q3 record's basis was aligned with the full-year record's, `company_definition`: the
        same measure printed by both releases, so one page row names one basis.
    - **Added, 1 row.** The 10-K's "Refining segment adjusted operating expenses (excluding depreciation and
      amortization expense) … increased by $430 million" (`k25-drv-opex-total-fy2025`), a change in a listed
      measure. Its drivers, like the margin drivers, carry no flag.
    - **Kept.** The payout ratios "of adjusted net cash provided by operating activities"
      (`r3-text-payout-ratio-q3-2026`, `r25-payout-ratio-*`), a ratio to a listed measure.
- **Ids.**
  - Prefixes: `r3-` (Q3 2026 release), `q3-` (10-Q), `k25-` (10-K), `r25-` (full-year 2025 release), `nr-` (Houston
    release), `c-` (computed).
  - A reconciliation row printed twice in one table keeps both copies, the second with a `-2` slug.
  - The release's operating statistics that repeat a reconciliation figure ("from Table Page N") are `-stat-` or
    `-opstat-` records. They are paired with the reconciliation record.
- **Driver records** (the MD&A's "favorable/unfavorable impact of approximately …") are published records:
  - The value is printed as a positive amount. An unfavorable driver carries `"direction": "unfavorable"` (58 records
    carry a direction since 2026-11-18, 46 before; see below).
  - **Completed 2026-11-18 (the owner's round).** Twelve 10-K driver records carried no direction although their own
    quote says "a favorable impact" or "an unfavorable impact". Each now carries that word, and nothing else changed:
    favorable for distillate, other products, gasoline and throughput (`k25-drv-ref-distillate-fy2025`,
    `k25-drv-ref-other-products-fy2025`, `k25-drv-ref-gasoline-fy2025`, `k25-drv-ref-throughput-fy2025`), Renewable
    Diesel product prices (`k25-drv-rd-prices-fy2025`) and ethanol prices and production volumes
    (`k25-drv-eth-prices-fy2025`, `k25-drv-eth-volume-fy2025`); unfavorable for crude oil and other feedstock
    differentials (`k25-drv-ref-crude-diff-fy2025`, `k25-drv-ref-feedstock-diff-fy2025`), Renewable Diesel feedstock
    costs and tax incentives (`k25-drv-rd-feedstock-fy2025`, `k25-drv-rd-incentives-fy2025`) and corn prices
    (`k25-drv-eth-corn-fy2025`). 58 records now carry a direction. A driver record whose quote states no such word
    keeps none: the throughput volume (`k25-drv-ref-throughput-volume-fy2025`) and the 10-K's operating expense and
    D&A changes ("increased by", "decreased by").
  - **Corrected 2026-11-19 (the owner's round).** The 10-Q's six net income drivers carried "favorable" (operating
    income) and "unfavorable" (income tax expense, net income attributable to noncontrolling interests), words their
    quote does not use. The 10-Q says "an increase in" for each: "The increase of $5.7 billion was primarily due to an
    increase in operating income of $7.6 billion, partially offset by an increase in income tax expense of $1.7 billion
    and an increase in net income attributable to noncontrolling interests of $190 million" (file page 42, printed 40)
    and the same sentence for the nine months with $10.6 billion, $14.4 billion, $3.2 billion and $710 million (file
    page 43, printed 41). Each now carries `"direction": "increase"`, checked against both pages of the retained 10-Q;
    the values, quotes, pages and every computation are unchanged (`q3-driver-ni-driver-operating-income-chg-q3-2026`,
    `-income-tax-chg-q3-2026`, `-nci-chg-q3-2026` and the three `-9m-2026`). Each change also agrees with the
    statement of income's two columns (USD millions): operating income 9,073 − 1,509 = 7,564 and 16,000 − 1,606 =
    14,394, income tax expense 2,067 − 390 = 1,677 and 3,562 − 404 = 3,158, noncontrolling interests 161 − (−29) = 190
    and 573 − (−137) = 710. "Partially offset by" says how the three changes bear on net income; the record's word is
    the change the 10-Q states. Still 58 records carry a direction.
  - The amounts are in the unit printed, USD billions or USD millions. Formulas that use them state the unit mix.
- **Units beyond the brief's list:**
  - narrative amounts in `USD billions`, not converted;
  - `million barrels per day` and `billion gallons per year`;
  - the market references in `USD per RIN`, `USD per metric ton`, `USD per pound` and `USD per bushel`;
  - `thousand barrels` and `thousand bushels`.

## Computed records (228) and cross-checks

- **Per barrel.** `c-margin-per-bbl-*`, `c-da-per-bbl-*`, `c-adj-oi-per-bbl-*`, `c-adj-opex-per-bbl-*` and regional
  `c-margin-per-bbl-<region>-*` use 1000 × USD millions / (thousand barrels per day × days). Days come from the
  record's own period: 92 for a third quarter, 273 for nine months of 2026, 365 for 2025, 366 for 2024.
- **Rounding.** The release gives the formula: per-barrel amounts are "calculated by dividing the associated dollar
  amount by the throughput volumes … for the period", the volumes being throughput volumes per day multiplied "by the
  number of days in the applicable period" (`r3-p-per-barrel-note`, `r3-p-per-barrel-note-volumes`,
  `r25-p-def-per-unit`). The company's internal precision and rounding rules remain unknown.
  - 59 published per-barrel figures are checked as consistent within the rounding of the printed inputs
    (`cross_checks.within_rounding`). Each input may lie within half a unit of its printed value, and the published
    figure must overlap the resulting range. That shows a possible agreement within printed rounding.
  - One does not agree this way: D&A per barrel for 9M 2025, kept as a documented difference
    (`c-difference-da-per-bbl-9m-2025`).
  - The per-barrel table foots on its rounded lines in every period (`c-perbbl-foot-*`).
- **Bridges.**
  - A: `c-bridge-a-margin-*`, `c-bridge-a-adj-oi-*` and `c-bridge-a-oi-*`.
  - B: `c-bridge-b-oi-*`, `c-bridge-b-pretax-*`, `c-bridge-b-net-*` and `c-bridge-b-att-*`.
  - C: `c-bridge-c-ocf-*` and `c-working-capital-*`.
  - The company's adjusted measures rebuilt: `c-adj-ocf-*`, `c-capinv-*` and `c-capinv-att-*`.
  - Each is paired with the company's printed figure, for every period its documents print.
- **Regions** add to the segment for throughput, margin and operating income: `c-throughput-regions-*`,
  `c-margin-regions-*` and `c-oi-regions-*`.
- **Drivers against the change.** `c-margin-change-*` and `c-margin-drivers-unexplained-*` compare the margin
  change with the company's quantified drivers.
- **Scope differences, made explicit.**
  - The 10-K's liquidity cash excludes VIE cash (`c-cash-ex-vie-2025-12-31`).
  - The 10-Q segment note's total covers three segments, without Corporate and Other (`c-segments-oi-three-*`).
  - The cash flow statement's D&A covers both income statement lines (`c-da-total-*`).
- **Same figure in two documents: 636 pairs.**
  - Candidates were matched by period, normalised row label, unit and basis. Zero values (dashes) and change
    figures were left out.
  - Every candidate with unequal values was reviewed. None was a real inconsistency. They were:
    - scope differences (above);
    - sign conventions: capital expenditures are positive in the release tables and negative in the cash flow
      statement;
    - label collisions: the same product label in two regions, or the contractual obligations table against the
      balance sheet.
- **No assumption records.** Days follow from the period's dates, and nothing else is assumed.

## Where documents differ (all explained)

- The 10-Q prints basic EPS of 23.90 and diluted of 23.89 for Q3 2026. The release's adjusted diluted EPS is 23.90.
  Same digits, different measures.
- The October 2026 releases say 14 refineries and 3.0 million barrels per day; the 10-K and the January release say 15
  and 3.2. Not reconciled in any document (`gaps.md`).
- Prior-year amounts in the 10-K were reclassified: taxes other than income taxes are now their own line
  (`extraction-notes-10k-2025.md`).

## Not recorded

- The DGD cash flow table in note (h) of the full-year 2025 release.
- Exhibit 99.02 of the Houston 8-K (not acquired).
- XBRL viewer pages and the filings' other exhibits.
