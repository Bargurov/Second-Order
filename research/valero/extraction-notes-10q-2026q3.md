# Extraction notes: Valero Form 10-Q, quarter ended 30 September 2026 (`10q-2026q3`)

Fragment: `research/valero/fragments/10q-2026q3.json`. Record prefix `q3-`. File page = printed page + 2 for the body. The checker prints OK.

## Counts

- 1,137 published records (none computed, none assumed), 149 passages. 108 of the records are company market references (`"reference": true`).
- Extra field on some driver records: `"direction"` (`favorable`, `unfavorable`, `increase`, `decrease`), because the printed figure is positive while the sentence says whether it helped or hurt.
- Units used beyond the brief's list: `USD billions` (values printed in billions, e.g. "$5.5 billion"), `thousand barrels` and `thousand bushels` (note 13 notional volumes), `USD per RIN`, `USD per metric ton`, `USD per pound`, `USD per bushel`.
- Outlook period labels use the signature date, "2026 (stated 2026-10-27)". The EDGAR filing date in `sources.json` is 2026-10-28.

## What the 10-Q does not contain (searched all 71 pages)

- No per-barrel table: no refining margin per barrel, operating expenses per barrel or D&A per barrel. No regional throughput, margin or operating income. No throughput by feedstock or yield table. No refinery or capacity table. Corpus Christi's row, the count of 15 and the region membership cannot be settled here.
- No "payout ratio", no "adjusted net cash provided by operating activities", no "debt to capitalization ratio", no effective tax rate. Capital allocation is described only in sentences (passages `q3-p-capital-allocation-acquisitions`, `q3-p-buybacks-no-obligation`); no payout target is printed.
- No Houston/LyondellBasell agreement and no subsequent-events note. The only post-period items are the 27 Oct 2026 buyback authorization and dividend (note 6).
- Item 3 has no commodity price sensitivity and no value-at-risk figure. It prints the interest-rate tables, one floating-rate sentence, and refers to note 13 for commodity, credit and currency risk.

## Definitions found

- Refining margin: `q3-p-def-refining-margin` (p.59). Adjusted Refining operating income: `q3-p-def-adjusted-refining-operating-income` (p.60). Adjusted Refining operating expenses: `q3-p-def-adjusted-refining-opex` (p.61). Throughput, sales and production volumes: `q3-p-def-volumes` (p.61). Non-GAAP caveat: `q3-p-def-non-gaap-use` (p.58).
- RVO cost: `q3-p-def-rvo-cost`, `q3-p-def-rvo-calculation-a`, `q3-p-def-rvo-calculation-b` (p.61, note (e)). It is the market RIN price times the EPA quota percentages, per barrel. It is a market reference, not the company's own cost. The company's own cost of meeting credit obligations is separate: `q3-credit-obligation-cost-q3-2026` and siblings (p.35).
- Capital investments attributable to Valero: `q3-p-capital-investments-attributable-definition` (p.64). It excludes DGD's other member's share and other consolidated VIEs. The DGD rationale is in `q3-p-capital-investments-dgd-cash` and `q3-p-capital-investments-dgd-half`.
- The 10-Q does not define "Brent" against "Dated Brent", nor the RVO adjustment of the product margins (it says only "RVO adjusted unless otherwise noted").

## Spec section 9 "to verify" items

- **MD&A drivers (settled, p.47-58).**
  - Q3 refining margin change against Q3 2025: distillate margins favorable about $5.5 billion (`q3-driver-ref-distillate-margin-chg-q3-2026`), gasoline margins favorable about $2.3 billion (`q3-driver-ref-gasoline-margin-chg-q3-2026`), lower throughput (down 115,000 barrels per day) unfavorable about $420 million (`q3-driver-ref-throughput-impact-chg-q3-2026`). The text ties the lower throughput to the Benicia idling (`q3-p-refining-q3-throughput-benicia`). The change in margin is 6,999 (`q3-mda-ref-margin-chg-q3-2026`).
  - 9M: distillate about $9.2 billion, gasoline about $2.8 billion, products other than gasoline and distillate unfavorable about $510 million (`q3-driver-ref-*-chg-9m-2026`). The change in margin is 11,475.
  - The listed drivers are only these three bullets for Q3 and these three for 9M. The MD&A quantifies no crude differential driver, no RVO or credit cost driver and no natural gas driver. The RVO per barrel (6.38 to 14.34) and crude differentials appear only in the reference table (`q3-ref-rvo-q3-2026`, `q3-ref-brent-less-*`).
  - No operating expense or D&A driver bullets exist. The change in operating expenses (Q3: (12); adjusted: 38) and D&A ((148)) is only in the table (`q3-mda-ref-operating-expenses-chg-q3-2026`, `q3-mda-ref-adj-operating-expenses-chg-q3-2026`, `q3-mda-ref-da-chg-q3-2026`).
  - Renewable Diesel Q3: product prices +$1.2 billion, feedstock cost −$750 million. 9M: +$2.6 billion and −$1.1 billion. Ethanol Q3: clean fuel production credits $92 million (including a catch-up for the first six months), ethanol prices +$55 million, co-products +$30 million, corn −$75 million. 9M: credits $211 million, ethanol +$150 million, co-products +$80 million.
- **LIFO (settled, p.10-11, 58).**
  - Cost of materials and other includes a $44 million benefit from liquidating LIFO layers in 9M 2026 (`q3-lifo-liquidation-benefit-9m-2026`; Q2 2026 reduction of California inventories). This is excluded from refining margin (`q3-recon-lifo-liquidation-adjustment-9m-2026`). A similar reduction in Q4 2025 increased cost of materials by $37 million (`q3-lifo-liquidation-cost-fy2025`).
  - Replacement cost exceeded LIFO carrying amount by $11.9 billion at 30 Sep 2026 and $2.6 billion at 31 Dec 2025 (`q3-lifo-excess-2026-09-30`, `q3-lifo-excess-2025-12-31`). Non-LIFO inventories were $1.5 billion and $1.2 billion.
  - The company expects inventory at year-end 2026 to stay below year-end 2025 (`q3-p-lifo-year-end-expectation`).
- **Item 7A hedging and sensitivity (settled, p.33-36, 67-68).**
  - No commodity sensitivity is printed.
  - Notional positions at 30 Sep 2026 (`q3-notional-*`): cash flow hedges are refined-product futures short 1,800 thousand barrels (2026) and 1,544 (2027), hedging forecast renewable diesel and neat SAF sales (`q3-p-hedging-cash-flow-hedged-items`). Economic hedges in crude and refined products are 129,486 long and 130,678 short (2026). Corn futures and physical contracts are in thousand bushels.
  - Derivative fair values and gains and losses are in `q3-fv-*`, `q3-deriv-*`, `q3-hedge-*`, `q3-econ-*`. The loss recognized in other comprehensive income was (265) in Q3 2026 and (418) in 9M 2026. Foreign currency contracts to purchase $675 million of U.S. dollars matured by 27 Oct 2026 (`q3-fx-contracts-usd-purchase-2026-09-30`).
  - The interest-rate tables are `q3-item3-*`. The only sensitivity is the 10 percent floating-rate sentence (`q3-p-item3-interest-rate`, `q3-item3-floating-rate-test-percent`).
- **DGD ownership share (settled).** "We are a 50 percent joint venture member in DGD" (`q3-dgd-ownership-share`, p.64). DGD's balance sheet items are in `q3-vie-dgd-*` (p.17-18). The partner is a subsidiary of Darling Ingredients (`q3-p-dgd-description`).
- **Quarter of the $133 million incremental depreciation (not settled).** Note 2 states about $133 million "in the nine months ended September 30, 2026" and about $100 million (Q3 2025) and $200 million (9M 2025) (`q3-benicia-incr-depr-9m-2026`, `q3-benicia-incr-depr-q3-2025`, `q3-benicia-incr-depr-9m-2025`). No quarter is given for 2026.
- **Benicia facts (settled, p.10-11, 41, 58).**
  - Plan approved March 2025 to idle by the end of April 2026. Combined Benicia and Wilmington impairment loss of $1.1 billion in Q1 2025 (`q3-benicia-impairment-q1-2025`; 1,131 on the income statement). Expected asset retirement obligations $337 million; settled $19 million in Q3 and $189 million in 9M 2026.
  - $50 million retention and separation liability in Q3 2025. Phased idling began in Q1 2026 and full idling was completed in April 2026. From Q2 2026 decommissioning and redevelopment costs are in other corporate expenses. California customers are to be served by imports or alternative supply.
- **Debt changes and buybacks (settled, spec 3.4).**
  - Issued $850 million of 5.150 percent notes due 10 Mar 2036 (`q3-debt-issued-5150-2036-q1-2026`). Repaid $100 million (7.65 percent Debentures, 1 Jul 2026) and $426 million (3.400 percent Senior Notes, 15 Sep 2026). A $146 million 4.375 percent note due 15 Dec 2026 is expected to be repaid from the proceeds (`q3-notes-4375-due-2026-12-15`). Credit facilities: `q3-fac-*` (Valero Revolver $4,000 million, available 3,998; accounts receivable facility 1,300; liquidity 14,739 in `q3-liquidity-total-2026-09-30`).
  - 9,056,938 shares bought in Q3 at an average $371.20; 20,395,132 shares in 9M for $6.2 billion (cash flow line 6,198). $3,029 million remains under the July 2026 Program. A further $10.0 billion was authorized on 27 Oct 2026 (`q3-authorization-new-2026-10-27`). Dividend declared 27 Oct 2026: $1.20 per share, payable 21 Dec 2026.
- **The exact segment operating income in millions (settled).** Refining 8,782 / 1,610 (Q3 2026 / 2025) and 15,058 / 2,346 (9M); Renewable Diesel 353 / (28), 1,209 / (248); Ethanol 272 / 183, 680 / 257 (`q3-seg-operating-income-*`).
- **Not settled by this document:** Corpus Christi and the count of 15, region membership, Brent against Dated Brent definitions.

## Preliminary comparison (spec section 3)

Agrees unless stated.

- Cash flow, 9M (spec 3.4 table): operating 13,902 / 3,769 (`q3-cf-operating-9m-2026`, `-9m-2025`); capital expenditures excluding VIEs (654) / (504); deferred turnaround excluding VIEs (529) / (808); buybacks (6,198) / (1,534); dividends (1,059) / (1,061); distributions to noncontrolling interests (452) / (131); cash at end 10,021 / 4,941. All agree (`q3-cf-*`).
- Q3 refining: operating income 8,782 / 1,610; refining margin 10,730 / 3,731; throughput 2,972 / 3,087 (`q3-mda-ref-operating-income-q3-2026`, `q3-mda-ref-margin-q3-2026`, `q3-mda-ref-throughput-q3-2026`). Agree.
- Group Q3: net income attributable 6,828; basic EPS 23.90; diluted EPS 23.89 (`q3-net-income-stockholders-q3-2026`, `q3-eps-basic-q3-2026`, `q3-eps-diluted-q3-2026`); G&A 308 (`q3-ga-expenses-q3-2026`). Agree. The spec's "adjusted $23.90 per share" matches the 10-Q's basic EPS; the 10-Q prints no adjusted EPS.
- Market references (spec 3.5), Q3 2026 / Q3 2025: all 17 rows agree (`q3-ref-*-q3-2026`, `-q3-2025`). The 10-Q adds Brent less WTI Houston 4.29 / 2.09 and WTI 86.24 / 65.03, and the 9M table (`q3-ref-*-9m-*`).
- Debt (spec 3.4): $850 million issue and $100 / $426 million repayments agree. Cash 9,840 agrees with "$9.8 billion". Total debt "$8.6 billion" matches debt excluding finance leases 8,579 carrying amount (`q3-debt-carrying-2026-09-30`).
- Buybacks and shares: 9,056,938; $3,029 million; $10.0 billion on 27 Oct 2026; 278,884,400 shares on 23 Oct 2026 (`q3-shares-outstanding-2026-10-23`). Agree.
- Capital investments attributable to Valero, 9M 2026: 1,205 (`q3-cap-attributable-to-valero-9m-2026`). Agrees.
- Port Arthur repair costs $4 million (Q3) and $19 million (9M): agree (`q3-pa-repair-costs-*`).
- Spec figures this document should hold but does not: refining margin per barrel (39.24 / 13.14), adjusted opex per barrel (5.03 / 4.71), D&A per barrel, adjusted operating income per barrel, regional table, yield and feedstock throughput table, adjusted net cash provided by operating activities (7,253 Q3; 13,329 9M), Q3 capital investments attributable (429) and sustaining (371), payout ratio 52 percent, debt to capitalization 4 percent, finance lease obligations $2.4 billion, effective tax rate 23 percent, Houston purchase terms. These are release or other-source figures.

## Inconsistencies and surprises

- Prior-year presentation changed (note 1): taxes other than income taxes are now a separate line, taken out of cost of materials and other. Two cash flow lines (deferred charges and other assets; long-term liabilities) were split out of "changes in deferred charges and credits and other operating activities, net". Comparatives against the 10-K or release should use the 10-Q's reclassified lines.
- The 10-Q's Q3 2025 operating expenses of 1,614 and refining operating expenses of 1,388 include $50 million of Benicia retention and separation costs (note (c)); adjusted refining opex is 1,338.
- Cash flow uses "cash, cash equivalents and restricted cash" (10,021 at end), against balance sheet cash 9,840. Restricted cash is in prepaid expenses and other.
- Distributions to noncontrolling interests are 452 on the cash flow statement and 454 on the equity statement (9M 2026): both printed (`q3-cf-nci-distributions-9m-2026`, `q3-nci-distributions-9m-2026`).
- Buybacks are 6,198 on the cash flow statement (9M 2026) and 6,245 on the equity statement. The equity statement also includes the 25 excise tax and other items; no reconciliation is printed.
- Segment assets for 9M 2025 (52,105) sit in the 9M 2025 table without a stated date; not recorded because the as-of date is not printed. 31 Dec 2025 reportable segment assets are 51,316 (`q3-assets-total-reportable-2025-12-31`).
- The ethanol segment's Q3 clean fuel production credit includes an amount for qualifying sales in the first six months of 2026 (`q3-p-eth-q3-catch-up`).
- The 10-Q's IEEPA tariff refund claim of $51 million (DGD) lowered Renewable Diesel cost of materials (`q3-ieepa-refund-claim-q2-2026`).
- Note 2 says the incremental Benicia depreciation was about $100 million in Q3 2025 alone, yet no 2026 quarterly split is given. Refining D&A fell by 148 in Q3 (580 against 728) (`q3-mda-ref-da-chg-q3-2026`).
