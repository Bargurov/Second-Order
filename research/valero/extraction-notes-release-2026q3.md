# Extraction notes: release-2026q3 (Q3 2026 earnings release, EX-99.01)

Fragment: `research/valero/fragments/release-2026q3.json`. Checker: `OK`. Record prefix `r3-`. File page 6 is Table Page 1,
so file page N (6 to 26) is printed "Table Page N-5". File pages 1 to 5 are unnumbered narrative (page numbers sit
inside the running text, so `printed_page` is "unnumbered").

## Counts

- 1,059 published records (108 market references, `reference: true`), 51 passages, 1,110 quotes checked.
- By page: 6: 88; 7: 68; 8: 73; 9: 88; 10: 84; 11: 64; 12: 68; 13: 76; 14: 28; 15: 28; 16: 56; 17: 56; 18: 76; 19: 32;
  20: 54; 21: 44; narrative 1 to 3: 29; notes 22 to 25: 47.
- Rows were pulled by script from the page texts. Every quote is a verbatim run of its page text.

## Definitions found (passage ids)

- Refining margin: `r3-p-refining-margin-definition` (file p23, note (h)); its use: `r3-p-refining-margin-use`.
- Renewable Diesel and Ethanol margin: `r3-p-rd-margin-definition`, `r3-p-ethanol-margin-definition` (p23).
- Adjusted Refining operating income: `r3-p-adjusted-refining-oi-definition` (p23).
- Adjusted Refining operating expenses: `r3-p-adjusted-refining-opex-definition` (p24). The release gives the
  calculation for the Refining segment and the West Coast region only (records `r3-adj-opex-*`).
- Adjusted net cash provided by operating activities: `r3-p-adjusted-ocf-definition`, `-working-capital`,
  `-dgd-share` (p24).
- Capital investments attributable to Valero: `r3-p-capital-investments-attributable-definition` and `-exclusions` (p25).
- LIFO liquidation adjustment: `r3-p-lifo-liquidation-definition`, `r3-p-lifo-liquidation-exclusion` (p23); the $44 million
  and the Benicia cause in `r3-p-benicia-idling-lifo` (p22, note (a)).
- Retention and separation costs: `r3-p-benicia-retention-definition` (p23), `r3-p-benicia-retention` (p22, note (c)).
- Per-unit note (k): `r3-p-per-barrel-note`, `r3-p-per-barrel-note-volumes` (p25). Per barrel = dollars divided by
  volume per day times days in the period.
- Region membership, note (i): `r3-p-region-membership-gulf-coast`, `-other`, `r3-p-region-benicia-corporate` (p25).
- RVO cost, note (l): `r3-p-rvo-cost-definition`, `-calculation-prices`, `-calculation-quotas`, `-calculation-sum` (p26).
  The label "RVO adjusted unless otherwise noted": `r3-p-rvo-adjusted-label` (p18).
- Statutory rate for the tax effect of adjustments, 22.5 percent: `r3-p-adjusted-net-income-tax-rate` (p22);
  record `r3-note-adjustment-tax-rate-q3-2026`.
- Other products (yields), note (j): `r3-p-other-products-definition` (p25).
- Safe-harbor sentence naming the conference call: `r3-p-safe-harbor-conference-call` (p4); the call itself:
  `r3-p-conference-call` (p3).

## "To verify" items from spec section 9

- **Region membership (note (i), p25).** Settled. Gulf Coast: Corpus Christi East, Corpus Christi West, Houston, Meraux,
  Port Arthur, St. Charles, Texas City, Three Rivers. Mid-Continent: Ardmore, McKee, Memphis. North Atlantic: Pembroke,
  Quebec City. West Coast: Benicia, Wilmington. The spec's expected list agrees, except that the release lists Corpus
  Christi as two refineries (East and West). From Q2 2026 the decommissioning of Benicia is in Corporate and Other, but
  note (i) still names Benicia under West Coast. Passages above.
- **"Brent" against "Dated Brent".** Not settled. The release prints "Brent less Dated Brent crude oil" as its own
  differential, (5.75) in Q3 2026 (`r3-ref-brent-less-dated-brent-q3-2026`, p18), and defines neither term.
- **RVO adjustment method.** Not settled. Note (l) defines only the RVO cost (a per-barrel cost from RIN prices times
  EPA quotas). The release says product margins are "RVO adjusted unless otherwise noted" and marks only propylene as
  not RVO adjusted. It does not say how the RVO cost is applied to a margin. Records `r3-ref-rvo-*`, passages `r3-p-rvo-*`.
- **Quarter of the $133 million incremental depreciation.** Settled as far as the document goes: note (g) (p22) ties
  approximately $133 million to the nine months ended September 30, 2026 (`r3-note-benicia-incremental-depreciation-9m-2026`).
  No quarterly split for 2026 is given. For 2025 it prints about $100 million for Q3 and $200 million for nine months
  (`...-q3-2025`, `...-9m-2025`). The West Coast D&A row carries the footnote (g) (`r3-rec-wc-da-*`,
  `r3-da-per-bbl-wc-*`).
- **Exact refining segment operating income.** 8,782 in Q3 2026; 1,610 in Q3 2025; 15,058 in 9M 2026; 2,346 in 9M 2025
  (`r3-seg-op-income-ref-q3-2026` etc., p7 and p8; `r3-rec-refining-oi-*`, p10). The four regions printed on p11 and p12
  (5,246, 1,394, 1,837, 305) sum to 8,782.
- **Payout ratio.** Only partly settled. The sentence gives 52 percent of adjusted net cash provided by operating
  activities (`r3-text-payout-ratio-q3-2026`, `r3-p-payout-ratio`, p2). The notes define no payout ratio and the tables
  print no stockholder cash return amount. The numerator is described only as "Valero stockholder cash returns".
- **Buyback authorizations.** The release holds none (no mention of an authorization or purchases of common stock).
  Dividends per common share are in the tables (`r3-dividends-per-share-*`).
- **Item 7A hedging, sensitivity, DGD ownership share.** DGD: "We are a 50 percent joint venture member in DGD"
  (`r3-p-dgd-membership`, `r3-note-dgd-ownership-2026-09-30`, p24; ownership printed 50% in p25 table:
  `r3-dgd-partner-share-*`). Hedging and sensitivity: none in this document.
- **LIFO.** Q3 2026 has no LIFO effect; 9M 2026 has a $44 million benefit in cost of materials, Refining and West Coast
  (`r3-note-lifo-benefit-9m-2026`, `r3-rec-lifo-*`); inventories expected to stay below year-end 2025 levels
  (`r3-p-benicia-inventory-outlook`).

## Preliminary comparison (spec section 3)

Agrees (record ids use the pattern shown; all four periods exist unless stated):
- Throughput by feedstock and total, yields: `r3-throughput-*`, `r3-yield-*` (p13). All printed values equal the spec table.
- Regions Q3 2026 and Q3 2025: throughput, margin per barrel, operating income: `r3-stat-throughput-gc-*` etc. (p16, p17),
  `r3-rec-gc-oi-*` etc. (p11, p12). Agree.
- Profitability table: refining margin 10,730 and 3,731, per barrel 39.24 and 13.14, adjusted opex 5.03 and 4.71, D&A 2.12
  and 2.57, adjusted operating income per barrel 32.09 and 5.86: `r3-refining-margin-q3-*`, `r3-refining-margin-per-bbl-*`,
  `r3-adj-opex-per-bbl-*`, `r3-da-per-bbl-*`, `r3-adjusted-refining-oi-per-bbl-*`. Agree.
- Net income $6.8 billion, $23.89 per share, adjusted $23.90, tax rate 23 percent, G&A $308 million: `r3-net-income-att-*`,
  `r3-eps-diluted-*`, `r3-adjusted-eps-diluted-*`, `r3-text-effective-tax-rate-q3-2026`, `r3-ga-q3-2026`. Agree.
- Adjusted cash flow 7,253 from 6,932 (working capital (526), partner share 205); 9M 13,329: `r3-adjusted-ocf-*`,
  `r3-ocf-*`. Capital investments attributable 429 (9M 1,205), sustaining 371 (`r3-text-sustaining-capital-q3-2026`). Agree.
  Also 9M net cash provided by operating activities 13,902 and 3,769, capital expenditures 654 and 504, turnarounds 529
  and 808 (`r3-ocf-9m-*`, `r3-capex-ex-vie-9m-*`, `r3-turnaround-ex-vie-9m-*`): agree with the spec's cash flow table.
- Debt $8.6 billion, finance leases $2.4 billion, cash $9.8 billion, net ratio 4 percent: `r3-text-*-2026-09-30`
  (table values 8,579, 2,422, 9,840: `r3-debt-total-2026-09-30` etc.). Agree.
- Repaid $100 million (7.65%) and $426 million (3.400%): `r3-text-repaid-*`. Agree.
- Port Arthur $4 million and $19 million: `r3-note-portarthur-repair-*`. Agree.
- Market references, every Q3 line in spec 3.5: all agree (`r3-ref-*`). Label differences: the spec's "Brent less WTI" is
  printed "Brent less West Texas Intermediate (WTI) crude oil"; "CARBOB 87" is printed "California Reformulated Gasoline
  Blendstock for Oxygenate Blending 87".

Differs:
- Refinery count and capacity. Spec (10-K read): 15 refineries, about 3.2 million barrels per day. This release:
  "14 petroleum refineries" and "approximately 3.0 million barrels per day" (`r3-text-refinery-count-2026-10-22`,
  `r3-text-refining-capacity-2026-10-22`, p3). Note (i) lists 15 names (Corpus Christi East and West separately,
  Benicia included). The release does not reconcile the two counts.

Held by the spec but not printed here (come from other documents): purchases of common stock, dividends paid,
distributions to noncontrolling interests, cash including restricted cash, the buyback share counts and
authorizations, the 5.150% notes, the Houston acquisition, the full-year 2025 and 2024 figures, the 10-K refinery table,
and the 10-K 2025 and 2024 market references.

## Inconsistencies and surprises

- The narrative gives "$6.8 billion" for both net income attributable (6,828) and adjusted (6,831); the tables
  carry the exact millions. Billions-form records are `r3-text-*`.
- Q3 2025 West Coast adjusted Refining operating income prints as a dash (`r3-adjusted-refining-oi-wc-q3-2025`, value 0)
  while its per-barrel line prints (0.01) (`r3-adjusted-refining-oi-per-bbl-wc-q3-2025`).
- Labels vary in case: the Mid-Continent lines on p16 say "Adjusted refining operating income" (lower case r); the
  North Atlantic block on p17 has no adjusted lines (reported Refining operating income).
- Renewable Diesel sales volume is printed in thousand gallons per day in the table (3,423) and as 3.4 million gallons
  per day in the narrative (`r3-text-rd-sales-volume-q3-2026`); ethanol 4,799 thousand against 4.8 million.
- Corporate and Other intersegment revenues are the negative eliminations (2,084). Segment columns sum to the Total
  column on every row where all four are printed (checked by script).
- Q3 2025 comparative columns carry the Benicia retention costs (50) in Refining operating expenses; adjusted opex per
  barrel is therefore the only line that differs from reported opex in 2025 (p24 table).
- The "(from Table Page N)" cross-references on p13 to p17 point to the printed table page numbers (5, 6, 7), which
  match file pages 10, 11, 12.

## Choices made (flag for the lead)

- Non-GAAP flag: every row of the reconciliation tables (p9 to p12, p20 recon, p21 recon, p24 and p25 note tables) carries
  `non_gaap: true`, including the GAAP starting line of each reconciliation. On p13 to p17 the flag is on refining
  margin, adjusted operating income, margin per unit, adjusted opex per barrel and adjusted operating income per barrel.
  D&A per barrel, throughput, yields and opex per gallon are not flagged.
- Segment pages (p7 and p8): Refining and Total columns, every row (dashes included, value 0). Renewable Diesel,
  Ethanol, Corporate and Other columns: operating income, both D&A rows, asset impairment, other operating expenses. The
  second D&A row (Corporate and Other only) is taken for Corporate and Other only, as a dash in the other two columns is
  not a figure. Total column basis is `consolidated`.
- Page 13 to 17 lines that repeat a reconciliation (refining margin, adjusted operating income "from Table Page N") are
  kept as `stat-` records, separate from the p10 to p12 records.
- Period for the narrative capacity and count figures: `as_of` 22 Oct 2026 (the release date).
- Page for narrative records is where the quote sits (the pages 1, 2 and 3 text splits differently from the
  printed numbering): headline and Refining in file p1; everything from Renewable Diesel through Liquidity in p2; About
  Valero, strategic update and conference call in p3.
- Units not on the brief's list: `USD billions` (narrative amounts), `million barrels per day`, `billion gallons per
  year`, `USD per RIN`, `USD per metric ton`, `USD per pound`, `USD per bushel`.
- Debenture and note rates (7.65, 3.400) are records of unit `percent`; the metric names say "rate", not the digit.
- No computed records, no assumptions.
