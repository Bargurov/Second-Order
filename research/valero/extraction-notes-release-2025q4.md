# Extraction notes: Q4 and full-year 2025 release, and the Houston acquisition release

Two fragments, one notes file. Part A: `release-2025q4.json` (source `release-2025q4`, prefix `r25-`).
Part B: `news-2026-10-30.json` (source `news-2026-10-30`, prefix `nr-`).
Page numbers are file pages. For A, file page 6 is "Table Page 1" (table page = file page - 5).
The checker prints OK for both fragments, run separately.

## Part A. Release of 2026-01-29 (exhibit 99.01), source `release-2025q4`

### What is recorded

- Columns as printed: Q4 2025, Q4 2024, FY 2025, FY 2024 (suffixes `q4-2025`, `q4-2024`, `fy2025`, `fy2024`).
  Balance sheet: `2025-12-31`, `2024-12-31`.
- Pages 6 (income statement, all lines with EPS and shares), 7-8 (segments: Refining and Total columns for every row;
  Renewable Diesel, Ethanol and Corporate and Eliminations only for operating income and D&A; ids end `-ref-`, `-rd-`,
  `-eth-`, `-corp-`, `-tot-` before the period), 9-12 (reconciliations; regions `-gc-` `-mc-` `-na-` `-wc-`),
  13-17 (refining operating highlights, with throughput, yields, per-barrel lines; RD, ethanol; regions),
  18-19 (108 market-reference records with `reference: true`), 20-21 (balance sheet, adjusted operating cash flow,
  capital investments, dividends, expected 2026 capital investments), plus narrative figures.
- Rows that appear twice in a reconciliation (a starting GAAP line repeated, for example "Refining operating income" at
  the start of both the margin and the adjusted-income reconciliation) are recorded twice, the second with a `-2`
  slug, because each is its own printed row. Values are identical.

### Judgement calls to review

- `non_gaap: true` is set on adjustments, adjusted totals, margins, per-barrel statistics, adjusted cash flow and
  capital investments attributable to Valero. The GAAP starting lines of a reconciliation (net income, EPS, operating
  income, net cash provided by operating activities) are not marked.
- Basis: EPS and weighted shares use `attributable_to_stockholders`; the "Total" column of the segment table
  uses `consolidated`; the Corporate and Eliminations column uses `segment:corporate_and_other`.
- The release prints throughput under the Operating statistics block as well as under Throughput volumes; both
  are recorded (`thru-total` and `thru-opstat`).
- New unit strings (not on the brief's list): `USD billions` (narrative amounts printed as "$1.4 billion"; not
  converted), `million barrels per day`, `billion gallons per year`, `USD per RIN`, `USD per metric ton`,
  `USD per pound`, `USD per bushel`.
- Expected 2026 capital investments (page 21, a single column "Year Ending December 31, 2026") are `outlook` records,
  period label "year ending 31 Dec 2026 (stated 2026-01-29)", ids ending `-fy2026-outlook`.
- Narrative figures that carry no printed date use `as_of` 2026-01-29 (the release date).
- Not recorded: the DGD operating cash flow table in note (h) (page 25), and the 22.5 percent tax-effect rate (passage
  `r25-p-def-tax-rate-adjustments` only). Narrative amounts that tables repeat in thousands or millions
  (total debt $8.3 billion, finance leases $2.4 billion, cash $4.7 billion, Q4 capital investments) are in passages
  (`r25-p-liquidity`), not records.

### Definitions found (passages, topic `definitions` unless noted)

- Use of non-GAAP measures and why (note h, page 22): `r25-p-def-nongaap-use`, `r25-p-def-nongaap-not-alternatives`.
- Adjusted net income and adjusted EPS (22-23): `r25-p-def-adj-net-income`, `r25-p-def-tax-rate-adjustments`,
  `r25-p-def-adj-eps`; LIFO liquidation: `r25-p-def-lifo-liquidation` (23), note (a): `r25-p-benicia-lifo-a` (22).
- Refining margin (23): `r25-p-def-refining-margin`, `r25-p-def-refining-margin-use`. Renewable Diesel margin
  `r25-p-def-rd-margin`, Ethanol margin `r25-p-def-ethanol-margin`.
- Adjusted Refining operating income `r25-p-def-adj-refining-opinc`; adjusted Ethanol operating income
  `r25-p-def-adj-ethanol-opinc`; adjusted Refining operating expenses `r25-p-def-adj-refining-opex` (page 24).
- Adjusted net cash provided by operating activities (24): `r25-p-def-adj-cfo`, `r25-p-def-adj-cfo-working-capital`,
  `r25-p-def-adj-cfo-dgd`.
- Capital investments attributable to Valero (25): `r25-p-def-capinv-attrib`, `r25-p-def-capinv-attrib-excl`,
  `r25-p-def-capinv-dgd-share`.
- Regions, note (i) (25): `r25-p-def-regions-1`, `r25-p-def-regions-2`. Other products (j): `r25-p-def-other-products`.
  Per-unit statistics (k): `r25-p-def-per-unit`, `r25-p-def-volumes`. RVO (l): `r25-p-def-rvo`, `r25-p-def-rvo-method`.
- Not quoted in full: the long text of the reasons for each adjustment on page 23 (employee retention, impairment,
  project liability, biofuel credit).

### Spec section 9 "to verify" items this document settles

- Corpus Christi and the count of 15: the release says Valero "owns 15 petroleum refineries" with "approximately
  3.2 million barrels per day" (`r25-refinery-count`, `r25-refining-capacity-mbpd`, page 4). Note (i) names
  "Corpus Christi East, Corpus Christi West" as two refineries, which makes 8 + 3 + 2 + 2 = 15
  (`r25-p-def-regions-1`, `-2`, page 25).
- Region membership: note (i) agrees with the spec's expected membership: Gulf Coast (Corpus Christi East and West,
  Houston, Meraux, Port Arthur, St. Charles, Texas City, Three Rivers); Mid Continent (Ardmore, McKee, Memphis);
  North Atlantic (Pembroke, Quebec City); West Coast (Benicia and Wilmington).
- DGD ownership share: "We are a 50 percent joint venture member in DGD" (`r25-dgd-other-member-share`, page 24),
  and the other member's interest is printed as 50 percent (page 25, not recorded as a figure).
- "Brent" against "Dated Brent": the reference table prints "Brent crude oil" and a separate line "Brent less Dated
  Brent crude oil" (`r25-ref-brent-fy2025`, `r25-ref-brent-less-dated-brent-fy2025`, page 18). The release does not
  say what the Brent price series is.
- RVO method: note (l), `r25-p-def-rvo-method` (page 25). RVO cost per barrel: `r25-ref-rvo-*`.
- LIFO: a $37 million LIFO liquidation charge in Q4 and the year, attributed to the Refining segment (West Coast),
  `r25-rc-refining-lifo-*`, `r25-p-benicia-lifo-a` (page 22).
- Benicia: plan approved March 2025, refining to cease "by the end of April 2026" (`r25-p-benicia-plan-d`); impairment
  of Benicia and Wilmington `r25-p-benicia-impairment-d` and `r25-rc-impair-fy2025` (1,131); retention costs $50 million
  (`r25-p-benicia-retention-c`); incremental depreciation "approximately $100 million" for Q4 and "$300 million" for the
  year (`r25-benicia-incremental-da-q4-2025`, `-fy2025`, `r25-p-benicia-depreciation-g`).
- Not settled here: the quarter of the $133 million incremental depreciation (that is a Q3 2026 figure), exact segment
  operating income for Q3 2026, Item 7A, the MD&A drivers.

### Preliminary comparison (spec section 3.3, full years)

- Refining margin 2025 $13,403 million and 2024 $11,325 million: agrees (`r25-refining-margin-fy2025`, `-fy2024`).
- Throughput 2,988 and 2,912 thousand bpd: agrees (`r25-thru-total-fy2025`, `-fy2024`).
- Refining operating income 4,040 and 3,971: agrees (`r25-seg-opinc-ref-fy2025`, `-fy2024`).
- Adjusted Refining operating income 5,273 and 3,988: agrees (`r25-adj-refining-opinc-fy2025`, `-fy2024`).
- Per barrel, 2025: the spec's computed $12.29 agrees with the printed $12.29 (`r25-margin-per-bbl-fy2025`).
- Per barrel, 2024: **differs.** The spec computes $10.63 (1000 x 11,325 / (2,912 x 366)). The release prints
  **$10.62** (`r25-margin-per-bbl-fy2024`, page 13). A one-cent gap, consistent with the rounding of the printed
  inputs (`cross_checks.within_rounding`). The release gives the formula, the dollar amount divided by the period's
  throughput (`r25-p-def-per-unit`, `r25-p-def-volumes`); the company's internal precision and rounding rules remain
  unknown. The printed figure is the published one.
- Spec section 3.1: the release prints "15 petroleum refineries ... approximately 3.2 million barrels per day"
  (agrees with the spec's quotation). The spec's own 14-row table totalling 3,190 does not appear in this release.
  The spec's note that Benicia was approved in March 2025 agrees (note d).
- Preliminary figures the spec expects from this document and that are printed: all of the above. Nothing in section
  3.3 is missing. The Q3 2026 figures in the spec's tables are not in this document.

### Inconsistencies and surprises

- Q4 2024 basic EPS is $0.89 and diluted $0.88 (`r25-eps-q4-2024`, `r25-eps-diluted-q4-2024`); the narrative uses $0.88.
- The Q4 2024 adjusted net income of $207 million is below reported $281 million because the second-generation
  biofuel tax credit adjustment is negative (74) (`r25-rc-biofuel-q4-2024`).
- Narrative rounding: total debt "$8.3 billion" against table 8,261; cash "$4.7 billion" against 4,688; operating
  cash flow "$2.1 billion" against 2,057 and adjusted 2,137.
- The Refining segment's per-barrel operating expense line is labelled "Adjusted operating expenses" (Q4 2024
  4.67, year 4.93 for 2025), while the Gulf Coast, Mid-Continent and North Atlantic lines are labelled without
  "Adjusted". Only West Coast and the segment are "Adjusted". The retention costs of $50 million sit only in West Coast.
- West Coast D&A per barrel includes Benicia's shortened life (note g), so West Coast per-barrel results are not comparable
  with 2024 (`r25-da-per-bbl-wc-q4-2025` 7.09 against 3.09).
- The FY 2025 net income attributable to NCI is a loss of (102) (`r25-ni-nci-fy2025`). The Renewable Diesel segment's FY 2025 operating loss is (156) (`r25-seg-opinc-rd-fy2025`).
- Page 25 prints the 2025 year ownership as "50 %" with a space, and the other columns "50%".
- The 2026 expected capital investments of $1,700 million attributable to Valero is the only quantified outlook figure
  in the tables (`r25-capinv-attrib-expected-fy2026-outlook`); the narrative has no other 2026 figure besides the
  St. Charles project ("second half of 2026", $230 million).

### Counts (A)

1,028 published records (108 market references), 47 passages.

## Part B. Houston acquisition release of 2026-10-30 (exhibit 99.01), source `news-2026-10-30`

### What it says

- Valero Refining-Texas, L.P. (a wholly owned subsidiary) agreed to buy all equity interests of LYB Houston Hub
  Holdings LLC from a subsidiary of LyondellBasell Industries N.V. for **$320.5 million**, subject to closing
  adjustments (`nr-purchase-price`, `nr-p-agreement-parties`, `nr-p-agreement-price`; page 1).
- Closing: subject to customary conditions including the Hart-Scott-Rodino waiting period; "expected to occur by the end
  of 2026" (`nr-closing-year`, `nr-p-closing-conditions`; page 1). The release names no other condition.
- Site: LYB Houston indirectly owns "an approximately 700-acre facility adjacent to Valero's Houston refinery on the Houston
  Ship Channel in Texas that operated as a petroleum refinery" (`nr-site-acreage`, `nr-p-site`).
- Restart: Valero "currently expects to initially restart 165,000 BPD of light sweet crude processing capacity by
  year-end 2027" (`nr-restart-capacity`, `nr-restart-year`, `nr-p-restart-plan`); both are `outlook` records stated 2026-10-30.
- Later: "the opportunity to later invest in high-complexity, heavy sour crude processing" (`nr-p-heavy-sour-opportunity`).
  No amount, date or capacity is given for it.
- One executive quote, Lane Riggs, Chairman, CEO and President, in three passages (`nr-p-quote-riggs-*`): "a fraction
  of replacement value", "a compelling financial return, consistent with Valero's disciplined capital allocation
  framework". The quote is split because it exceeds 40 words.
- Forward-looking caveat on page 2 (`nr-p-fls-*`). The release does not give any expected financial return as a number.
- "About Valero" figures (as of the release date): 14 refineries, about 3.0 million bpd, DGD about 1.2 billion gallons per
  year, 12 ethanol plants, about 1.7 billion gallons per year (`nr-refinery-count`, `nr-refining-capacity-mbpd`,
  `nr-dgd-capacity-gal`, `nr-ethanol-plant-count`, `nr-ethanol-capacity-gal`).
- The release says a presentation "will be posted ... and furnished as an exhibit in a Current Report on Form 8-K"; that
  exhibit (99.02) is not acquired and not used. The sentence itself is a passage since 2026-11-18
  (`nr-p-presentation`), so the page's Houston question names the document it rests on.

### Comparison with spec section 3.1

- Purchase price $320.5 million, about 700 acres, 165,000 BPD, year-end 2027, closing by end of 2026: all agree.
- Dateline: the release page 1 reads "SAN ANTONIO, October 30, 2026" (`nr-p-dateline`), which agrees with the spec's
  preliminary claim. Per `sources.json`, the Form 8-K's Date of Report is October 29, 2026 and the filing date
  2026-10-30; so the release is dated the same day as the filing, one day after the report date.
- Wording differences to know: the spec drops "currently" from "currently expects"; the spec says the facility "is
  adjacent" and that LYB Houston Hub Holdings LLC is bought "from LyondellBasell" (the release: from a subsidiary
  of LyondellBasell Industries N.V.; the buyer is Valero Refining-Texas, L.P.). The release says LYB Houston
  "indirectly owns" the facility.
- **Differs:** the spec (from the 10-K and Q4 release) uses "15 refineries" and "3.2 million bpd". This release
  says **14 refineries and approximately 3.0 million bpd** (`nr-refinery-count`, `nr-refining-capacity-mbpd`). The
  difference matches Benicia's end of refining (April 2026) but the release does not say so.
- The release gives no figure for heavy sour capacity, cost, or the date of the 165,000 BPD restart other than
  "by year-end 2027". The Houston refinery's own 255 thousand bpd capacity is not in this release.

### Counts (B)

10 published records, 15 passages (one added 2026-11-18). No computed records, no assumptions.
